/* SPDX-License-Identifier: GPL-2.0 */
/*
 * scx_llm - a workload-aware sched_ext scheduler for local LLM inference.
 *
 * Tasks are split into two classes:
 *
 *   LLM_CLS_LLM  threads whose TID or thread-group (TGID) was registered by the
 *            userspace loader (by PID, process name or cgroup membership).
 *   LLM_CLS_BG   everything else.
 *
 * Runnable tasks wait in two deadline-ordered DSQs, one per class:
 *
 *   deadline = wait_start + class_lag + slice * 100 / weight
 *
 * class_lag is 0 for LLM tasks and bg_lag_ns for background tasks. A CPU
 * that needs work takes the earlier of the two queue heads, so an LLM task
 * is served ahead of every background task that became runnable less than
 * bg_lag_ns before it, while a background task that has waited bg_lag_ns
 * wins against any newly arriving LLM task: waiting time raises its
 * effective priority and starvation is bounded (waiting-time compensation).
 * A background task admitted this way is protected from preemption for one
 * slice, otherwise the compensation would be undone immediately.
 *
 * Soft CPU affinity for LLM tasks (llama.cpp's workers synchronise on
 * barriers, so a migrated or delayed worker stalls all of them):
 *   - wakeup: scx_bpf_select_cpu_dfl() prefers the previous CPU if idle;
 *   - slice expiry: if no other LLM task is waiting and no background task
 *     is overdue, the task keeps its CPU (decided in ops.dispatch);
 *   - contention: if its previous CPU runs a background task, the LLM task
 *     is inserted into that CPU's local DSQ and preempts it. Otherwise it is
 *     queued and one CPU that runs a background task is kicked.
 *
 * Idle CPUs are always kicked when work is queued (work-conserving).
 *
 * Two control policies are compiled in for the experiments:
 *   LLM_MODE_FIFO  a single global FIFO, i.e. "sched_ext without any policy".
 *   LLM_MODE_PRIO  strict class priority with preemption, no aging and no
 *              locality preference.
 */
#include <scx/common.bpf.h>
#include "scx_llm.h"

char _license[] SEC("license") = "GPL";

const volatile u32 mode = LLM_MODE_LLM;
const volatile u32 nr_cpus = 1;
const volatile u64 slice_ns = 5ULL * 1000 * 1000;
const volatile u64 bg_lag_ns = 20ULL * 1000 * 1000;
const volatile bool locality = true;
const volatile bool preempt = true;
const volatile bool idle_core = false;	/* prefer CPUs whose SMT siblings are idle */
const volatile bool sticky = false;	/* wakeup: keep an idle prev_cpu, even if its sibling is busy */
/*
 * SMT spread (-R): spinning workers rarely sleep, so wakeup placement never
 * gets a chance to separate two of them stacked on SMT siblings. At slice
 * expiry, an LLM task whose sibling CPU also runs an LLM task moves to a
 * fully idle core if there is one (EEVDF's load balancer does the same).
 * smt_sibling[] is filled by the loader; -1 = no sibling.
 */
const volatile bool spread = false;
const volatile s32 smt_sibling[SCX_LLM_MAX_CPUS];
/*
 * Gang aging (-G): instead of letting overdue BG tasks preempt single LLM
 * workers (which stalls every worker at the next barrier), the first
 * gang_bg_ns of every gang_period_ns belong to BG tasks on all CPUs at once;
 * the rest of the period is strict LLM priority. 0 = per-task aging.
 */
const volatile u64 gang_period_ns = 50ULL * 1000 * 1000;
const volatile u64 gang_bg_ns = 0;

/*
 * LLM_MODE_PRIO lag: 50x the default bg lag, i.e. strict priority for any
 * realistic LLM burst, while background tasks still run at least about once
 * per second and the 30 s sched_ext watchdog can never fire.
 */
#define STRICT_LAG_NS	(1000ULL * 1000 * 1000)

#define FIFO_DSQ	0	/* LLM_MODE_FIFO: everything, FIFO order */
#define LLM_DSQ		1
#define BG_DSQ		2

/* bumped by userspace whenever llm_tgids/llm_tids change */
volatile u64 cls_gen;

UEI_DEFINE(uei);

struct {
	__uint(type, BPF_MAP_TYPE_HASH);
	__uint(max_entries, 4096);
	__type(key, u32);
	__type(value, u8);
} llm_tgids SEC(".maps");

struct {
	__uint(type, BPF_MAP_TYPE_HASH);
	__uint(max_entries, 16384);
	__type(key, u32);
	__type(value, u8);
} llm_tids SEC(".maps");

struct task_ctx {
	u64	wait_start;	/* when the task last became runnable */
	u64	run_start;	/* when the task last started running */
	u64	gen;		/* cls_gen the class was computed for */
	s32	last_cpu;
	u8	cls;
};

struct {
	__uint(type, BPF_MAP_TYPE_TASK_STORAGE);
	__uint(map_flags, BPF_F_NO_PREALLOC);
	__type(key, int);
	__type(value, struct task_ctx);
} task_ctxs SEC(".maps");

struct cpu_ctx {
	u64	protect_until;	/* running BG task may not be preempted before */
	u8	cls;		/* class of the running task or LLM_CLS_NONE */
};

struct {
	__uint(type, BPF_MAP_TYPE_ARRAY);
	__uint(max_entries, SCX_LLM_MAX_CPUS);
	__type(key, u32);
	__type(value, struct cpu_ctx);
} cpu_ctxs SEC(".maps");

struct {
	__uint(type, BPF_MAP_TYPE_PERCPU_ARRAY);
	__uint(max_entries, 1);
	__type(key, u32);
	__type(value, struct scx_llm_stats);
} stats SEC(".maps");

static struct scx_llm_stats *get_stats(void)
{
	u32 zero = 0;

	return bpf_map_lookup_elem(&stats, &zero);
}

static void stat_inc(u32 idx)
{
	struct scx_llm_stats *s = get_stats();

	if (s && idx < LLM_NR_STATS)
		s->cnt[idx]++;
}

static struct task_ctx *lookup_task_ctx(struct task_struct *p)
{
	return bpf_task_storage_get(&task_ctxs, p, 0, 0);
}

static struct cpu_ctx *lookup_cpu_ctx(s32 cpu)
{
	u32 idx = cpu;

	return bpf_map_lookup_elem(&cpu_ctxs, &idx);
}

static u8 classify(struct task_struct *p)
{
	u32 tid = p->pid, tgid = p->tgid;

	if (bpf_map_lookup_elem(&llm_tids, &tid) ||
	    bpf_map_lookup_elem(&llm_tgids, &tgid))
		return LLM_CLS_LLM;
	return LLM_CLS_BG;
}

/*
 * Re-evaluate the class if the maps changed since it was computed. CPU hogs
 * never sleep, so doing this only on wakeup would miss them; enqueue runs at
 * least once per slice.
 */
static u8 task_class(struct task_struct *p, struct task_ctx *tctx)
{
	u64 gen = cls_gen;

	if (!tctx)
		return LLM_CLS_BG;
	if (tctx->gen != gen) {
		tctx->cls = classify(p);
		tctx->gen = gen;
	}
	return tctx->cls;
}

static bool in_bg_window(u64 now)
{
	return gang_bg_ns && now % gang_period_ns < gang_bg_ns;
}

/* Slices end at window edges, so all CPUs switch class together. */
static u64 task_slice(bool llm, u64 now)
{
	u64 pos, left;

	if (!gang_bg_ns)
		return slice_ns;
	pos = now % gang_period_ns;
	if (pos < gang_bg_ns)
		left = llm ? slice_ns : gang_bg_ns - pos;
	else
		left = llm ? gang_period_ns - pos : slice_ns;
	return left < slice_ns ? left : slice_ns;
}

static s32 pick_idle(struct task_struct *p)
{
	s32 cpu = -1;

	if (idle_core)
		cpu = scx_bpf_pick_idle_cpu(p->cpus_ptr, SCX_PICK_IDLE_CORE);
	return cpu >= 0 ? cpu : scx_bpf_pick_idle_cpu(p->cpus_ptr, 0);
}

static void kick_idle_cpu(struct task_struct *p)
{
	s32 cpu = pick_idle(p);

	if (cpu >= 0) {
		scx_bpf_kick_cpu(cpu, SCX_KICK_IDLE);
		stat_inc(LLM_STAT_KICK_IDLE);
	}
}

/* Can @cpu's currently running task be preempted for an LLM task @p? */
static bool cpu_preemptible(struct task_struct *p, s32 cpu, u64 now)
{
	struct cpu_ctx *cctx;

	if (cpu < 0 || !bpf_cpumask_test_cpu(cpu, p->cpus_ptr) ||
	    in_bg_window(now))
		return false;
	cctx = lookup_cpu_ctx(cpu);
	if (!cctx || cctx->cls != LLM_CLS_BG)
		return false;
	if (mode == LLM_MODE_LLM && time_before(now, cctx->protect_until)) {
		stat_inc(LLM_STAT_STARVE_GUARD);
		return false;
	}
	return true;
}

/* -R: does the LLM task @p on @cpu share its core with another LLM task, while a whole core is idle? */
static bool should_spread(struct task_struct *p, s32 cpu)
{
	const struct cpumask *idle_smt;
	struct cpu_ctx *sctx;
	s32 sib;
	bool any;

	if (!spread || cpu < 0 || cpu >= SCX_LLM_MAX_CPUS)
		return false;
	sib = smt_sibling[cpu];
	if (sib < 0 || !(sctx = lookup_cpu_ctx(sib)) || sctx->cls != LLM_CLS_LLM)
		return false;
	idle_smt = scx_bpf_get_idle_smtmask();
	any = bpf_cpumask_intersects(idle_smt, p->cpus_ptr);
	scx_bpf_put_idle_cpumask(idle_smt);
	return any;
}

static s32 find_preemptible_cpu(struct task_struct *p, u64 now)
{
	s32 start = scx_bpf_task_cpu(p);
	u32 i;

	bpf_for(i, 0, nr_cpus) {
		s32 cpu = (start + i) % nr_cpus;

		if (cpu_preemptible(p, cpu, now))
			return cpu;
	}
	return -1;
}

static u64 select_slice(struct task_struct *p)
{
	struct task_ctx *tctx = lookup_task_ctx(p);

	return task_slice(tctx && tctx->cls == LLM_CLS_LLM, bpf_ktime_get_ns());
}

s32 BPF_STRUCT_OPS(llm_select_cpu, struct task_struct *p, s32 prev_cpu,
		   u64 wake_flags)
{
	bool is_idle = false;
	s32 cpu;

	/*
	 * scx_bpf_select_cpu_dfl() moves the task to a fully idle core when
	 * prev_cpu's SMT sibling is busy; -S stays on an idle prev_cpu instead.
	 */
	if (sticky && bpf_cpumask_test_cpu(prev_cpu, p->cpus_ptr) &&
	    scx_bpf_test_and_clear_cpu_idle(prev_cpu)) {
		stat_inc(LLM_STAT_DIRECT_IDLE);
		scx_bpf_dsq_insert(p, SCX_DSQ_LOCAL, select_slice(p), 0);
		return prev_cpu;
	}

	/* prefers prev_cpu, then an idle core/CPU sharing its LLC */
	cpu = scx_bpf_select_cpu_dfl(p, prev_cpu, wake_flags, &is_idle);
	if (is_idle) {
		stat_inc(LLM_STAT_DIRECT_IDLE);
		scx_bpf_dsq_insert(p, SCX_DSQ_LOCAL, select_slice(p), 0);
	}
	return cpu;
}

static u64 dsq_head_deadline(u64 dsq_id)
{
	struct task_struct *p;

	bpf_for_each(scx_dsq, p, dsq_id, 0)
		return p->scx.dsq_vtime;
	return (u64)-1;
}

/* Would a background task win against an LLM task enqueued @now? */
static bool bg_overdue(u64 now)
{
	u64 d = dsq_head_deadline(BG_DSQ);

	/* empty queue: (u64)-1 would compare as "before" in time_before() */
	return d != (u64)-1 && time_before(d, now + slice_ns);
}

void BPF_STRUCT_OPS(llm_enqueue, struct task_struct *p, u64 enq_flags)
{
	struct task_ctx *tctx = lookup_task_ctx(p);
	u64 now = bpf_ktime_get_ns();
	u64 wait_start, lag, deadline;
	u8 cls = task_class(p, tctx);
	s32 cpu;

	/* per-CPU kthreads can only run in one place; never hold them back */
	if ((p->flags & PF_KTHREAD) && p->nr_cpus_allowed == 1) {
		scx_bpf_dsq_insert(p, SCX_DSQ_LOCAL, slice_ns, enq_flags);
		return;
	}

	stat_inc(cls == LLM_CLS_LLM ? LLM_STAT_ENQ_LLM : LLM_STAT_ENQ_BG);

	if (mode == LLM_MODE_FIFO) {
		scx_bpf_dsq_insert(p, FIFO_DSQ, slice_ns, enq_flags);
		kick_idle_cpu(p);
		return;
	}

	if (cls == LLM_CLS_LLM && mode == LLM_MODE_LLM && spread) {
		cpu = scx_bpf_task_cpu(p);
		if (should_spread(p, cpu) &&
		    (cpu = scx_bpf_pick_idle_cpu(p->cpus_ptr, SCX_PICK_IDLE_CORE)) >= 0) {
			stat_inc(LLM_STAT_SPREAD);
			scx_bpf_dsq_insert(p, SCX_DSQ_LOCAL_ON | cpu,
					   task_slice(true, now), enq_flags);
			scx_bpf_kick_cpu(cpu, SCX_KICK_IDLE);
			return;
		}
	}

	/*
	 * -R sets SCX_OPS_ENQ_LAST: a task whose slice ran out with nothing
	 * else to run comes here instead of being kept by the core. Not
	 * spread above: keep running it here. The CPU has already picked the
	 * idle task, so kick it or @p waits in the local DSQ until the next
	 * unrelated event (seen: 1-2 s with NOHZ idle).
	 */
	if (enq_flags & SCX_ENQ_LAST) {
		scx_bpf_dsq_insert(p, SCX_DSQ_LOCAL,
				   task_slice(cls == LLM_CLS_LLM, now), enq_flags);
		scx_bpf_kick_cpu(scx_bpf_task_cpu(p), 0);
		return;
	}

	if (cls == LLM_CLS_LLM && mode == LLM_MODE_LLM && locality) {
		cpu = scx_bpf_task_cpu(p);
		if (preempt && cpu_preemptible(p, cpu, now)) {
			stat_inc(LLM_STAT_PREEMPT_LOCAL);
			scx_bpf_dsq_insert(p, SCX_DSQ_LOCAL_ON | cpu,
					   task_slice(true, now),
					   enq_flags | SCX_ENQ_PREEMPT);
			return;
		}
	}

	if (cls == LLM_CLS_LLM)
		lag = 0;
	else if (mode == LLM_MODE_PRIO || gang_bg_ns)
		lag = STRICT_LAG_NS;
	else
		lag = bg_lag_ns;

	wait_start = (tctx && tctx->wait_start) ? tctx->wait_start : now;
	deadline = wait_start + lag + slice_ns * 100 / p->scx.weight;
	scx_bpf_dsq_insert_vtime(p, cls == LLM_CLS_LLM ? LLM_DSQ : BG_DSQ,
				 task_slice(cls == LLM_CLS_LLM, now), deadline,
				 enq_flags);

	if (cls == LLM_CLS_LLM && preempt) {
		cpu = pick_idle(p);
		if (cpu >= 0) {
			scx_bpf_kick_cpu(cpu, SCX_KICK_IDLE);
			stat_inc(LLM_STAT_KICK_IDLE);
			return;
		}
		cpu = find_preemptible_cpu(p, now);
		if (cpu >= 0) {
			scx_bpf_kick_cpu(cpu, SCX_KICK_PREEMPT);
			stat_inc(LLM_STAT_PREEMPT_REMOTE);
		}
		return;
	}

	kick_idle_cpu(p);
}

void BPF_STRUCT_OPS(llm_dispatch, s32 cpu, struct task_struct *prev)
{
	struct task_ctx *tctx;
	u64 now = bpf_ktime_get_ns();
	bool bg_turn = in_bg_window(now) && scx_bpf_dsq_nr_queued(BG_DSQ);

	if (mode == LLM_MODE_FIFO) {
		scx_bpf_dsq_move_to_local(FIFO_DSQ);
		return;
	}

	/*
	 * dispatch() runs while @prev is still on the CPU and *before* it is
	 * re-enqueued, so the queues do not contain it yet. An LLM task whose
	 * slice ran out keeps its CPU (refilled slice, no migration, no
	 * preemption round trip) unless another LLM task is waiting or a
	 * background task is overdue (after bg_lag_ns, or STRICT_LAG_NS in prio
	 * mode). Skipping the overdue check would starve background tasks
	 * completely whenever the LLM keeps every CPU busy.
	 */
	if (prev && (prev->scx.flags & SCX_TASK_QUEUED) &&
	    (tctx = lookup_task_ctx(prev)) && tctx->cls == LLM_CLS_LLM &&
	    !scx_bpf_dsq_nr_queued(LLM_DSQ) && !bg_overdue(now) && !bg_turn &&
	    !should_spread(prev, cpu)) {
		prev->scx.slice = task_slice(true, now);
		stat_inc(LLM_STAT_KEEP_LOCAL);
		return;
	}

	/* earliest deadline first across the two class queues (gang: BG window first) */
	if (bg_turn ||
	    time_before(dsq_head_deadline(BG_DSQ), dsq_head_deadline(LLM_DSQ))) {
		if (!scx_bpf_dsq_move_to_local(BG_DSQ))
			scx_bpf_dsq_move_to_local(LLM_DSQ);
	} else {
		if (!scx_bpf_dsq_move_to_local(LLM_DSQ))
			scx_bpf_dsq_move_to_local(BG_DSQ);
	}
}

void BPF_STRUCT_OPS(llm_runnable, struct task_struct *p, u64 enq_flags)
{
	struct task_ctx *tctx = lookup_task_ctx(p);

	if (!tctx)
		return;
	task_class(p, tctx);
	tctx->wait_start = bpf_ktime_get_ns();
}

void BPF_STRUCT_OPS(llm_running, struct task_struct *p)
{
	struct task_ctx *tctx = lookup_task_ctx(p);
	struct scx_llm_stats *s;
	struct cpu_ctx *cctx;
	s32 cpu = scx_bpf_task_cpu(p);
	u64 now = bpf_ktime_get_ns();
	u64 wait = 0;
	u32 bucket;
	u8 cls;

	if (!tctx)
		return;

	cls = tctx->cls == LLM_CLS_LLM ? LLM_CLS_LLM : LLM_CLS_BG;
	if (tctx->wait_start && time_after(now, tctx->wait_start))
		wait = now - tctx->wait_start;

	s = get_stats();
	if (s) {
		bucket = log2_u64(wait);
		if (bucket >= SCX_LLM_NR_HIST)
			bucket = SCX_LLM_NR_HIST - 1;
		s->wait_hist[cls][bucket]++;
		s->wait_sum_ns[cls] += wait;
		s->cnt[cls == LLM_CLS_LLM ? LLM_STAT_RUN_LLM : LLM_STAT_RUN_BG]++;
		if (tctx->last_cpu >= 0 && tctx->last_cpu != cpu)
			s->cnt[cls == LLM_CLS_LLM ? LLM_STAT_MIGRATE_LLM : LLM_STAT_MIGRATE_BG]++;
	}
	tctx->last_cpu = cpu;
	tctx->run_start = now;
	/* the slice was fixed when queued; end it at the next window edge */
	if (gang_bg_ns)
		p->scx.slice = task_slice(cls == LLM_CLS_LLM, now);

	cctx = lookup_cpu_ctx(cpu);
	if (cctx) {
		cctx->cls = cls;
		/* a BG task that got in through aging keeps the CPU for a slice */
		if (mode == LLM_MODE_LLM && !gang_bg_ns && cls == LLM_CLS_BG &&
		    wait >= bg_lag_ns)
			cctx->protect_until = now + slice_ns;
		else
			cctx->protect_until = 0;
	}
}

void BPF_STRUCT_OPS(llm_stopping, struct task_struct *p, bool runnable)
{
	struct task_ctx *tctx = lookup_task_ctx(p);
	struct cpu_ctx *cctx = lookup_cpu_ctx(scx_bpf_task_cpu(p));
	struct scx_llm_stats *s;
	u64 now = bpf_ktime_get_ns();

	if (cctx) {
		cctx->cls = LLM_CLS_NONE;
		cctx->protect_until = 0;
	}
	if (!tctx)
		return;
	s = get_stats();
	if (s && tctx->run_start && time_after(now, tctx->run_start))
		s->run_ns[tctx->cls == LLM_CLS_LLM ? LLM_CLS_LLM : LLM_CLS_BG] +=
			now - tctx->run_start;
	/* preempted or slice expired: the task starts waiting again */
	if (runnable)
		tctx->wait_start = now;
}

s32 BPF_STRUCT_OPS(llm_init_task, struct task_struct *p,
		   struct scx_init_task_args *args)
{
	struct task_ctx *tctx;

	tctx = bpf_task_storage_get(&task_ctxs, p, 0,
				    BPF_LOCAL_STORAGE_GET_F_CREATE);
	if (!tctx)
		return -ENOMEM;
	tctx->last_cpu = -1;
	tctx->cls = classify(p);
	tctx->gen = cls_gen;
	tctx->wait_start = 0;
	tctx->run_start = 0;
	return 0;
}

s32 BPF_STRUCT_OPS_SLEEPABLE(llm_init)
{
	s32 ret;

	ret = scx_bpf_create_dsq(FIFO_DSQ, -1);
	if (!ret)
		ret = scx_bpf_create_dsq(LLM_DSQ, -1);
	if (!ret)
		ret = scx_bpf_create_dsq(BG_DSQ, -1);
	return ret;
}

void BPF_STRUCT_OPS(llm_exit, struct scx_exit_info *ei)
{
	UEI_RECORD(uei, ei);
}

SCX_OPS_DEFINE(llm_ops,
	       .select_cpu		= (void *)llm_select_cpu,
	       .enqueue			= (void *)llm_enqueue,
	       .dispatch		= (void *)llm_dispatch,
	       .runnable		= (void *)llm_runnable,
	       .running			= (void *)llm_running,
	       .stopping		= (void *)llm_stopping,
	       .init_task		= (void *)llm_init_task,
	       .init			= (void *)llm_init,
	       .exit			= (void *)llm_exit,
	       .name			= "llm");
