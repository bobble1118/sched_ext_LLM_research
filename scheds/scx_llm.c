/* SPDX-License-Identifier: GPL-2.0 */
/*
 * Userspace loader for scx_llm.
 *
 * Loads the BPF scheduler, keeps the LLM task maps in sync with the
 * processes selected on the command line (PID / TID / process name /
 * cgroup), prints per-interval statistics and writes a JSON summary on exit.
 */
#include <ctype.h>
#include <dirent.h>
#include <errno.h>
#include <libgen.h>
#include <limits.h>
#include <signal.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <bpf/bpf.h>
#include <scx/common.h>
#include "scx_llm.h"
#include "scx_llm.bpf.skel.h"

#define MAX_SEL		64
#define MAX_IDS		4096
#define COMM_LEN	16

const char help_fmt[] =
"scx_llm: workload-aware sched_ext scheduler for local LLM inference.\n"
"\n"
"Usage: %s [options]\n"
"\n"
"  -m MODE    llm (default) | prio | fifo\n"
"  -p PID     treat all threads of process PID as LLM tasks (repeatable)\n"
"  -t TID     treat thread TID as an LLM task (repeatable)\n"
"  -c COMM    treat processes named COMM as LLM tasks, e.g. llama-server\n"
"             (repeatable, matched against the first 15 chars)\n"
"  -g CGROUP  treat processes in cgroup v2 directory CGROUP as LLM tasks\n"
"  -s US      time slice in microseconds (default 5000)\n"
"  -l US      background waiting-time compensation lag in us (default 20000)\n"
"  -L         disable soft CPU affinity (llm mode)\n"
"  -P         disable preemption of background tasks\n"
"  -C         prefer idle SMT cores when kicking idle CPUs\n"
"  -S         on wakeup, stay on the previous CPU whenever it is idle\n"
"  -R         at slice expiry, move an LLM task off a core shared with another\n"
"             LLM task to a fully idle core (SMT spread)\n"
"  -G PCT[:MS] gang aging: the first PCT%% of every MS ms period (default 50)\n"
"             runs background tasks on all CPUs at once, instead of -l\n"
"  -r MS      rescan interval for -c/-g/-p in milliseconds (default 200)\n"
"  -i MS      statistics print interval in milliseconds (default 1000, 0=off)\n"
"  -o FILE    write a JSON summary to FILE on exit\n"
"  -v         print libbpf debug messages\n"
"  -h         display this help and exit\n";

static const char *stat_names[LLM_NR_STATS] = {
	[LLM_STAT_DIRECT_IDLE]	= "direct_idle",
	[LLM_STAT_KEEP_LOCAL]	= "keep_local",
	[LLM_STAT_ENQ_LLM]		= "enq_llm",
	[LLM_STAT_ENQ_BG]		= "enq_bg",
	[LLM_STAT_PREEMPT_LOCAL]	= "preempt_local",
	[LLM_STAT_PREEMPT_REMOTE]	= "preempt_remote",
	[LLM_STAT_KICK_IDLE]	= "kick_idle",
	[LLM_STAT_STARVE_GUARD]	= "starve_guard",
	[LLM_STAT_RUN_LLM]		= "run_llm",
	[LLM_STAT_RUN_BG]		= "run_bg",
	[LLM_STAT_MIGRATE_LLM]	= "migrate_llm",
	[LLM_STAT_MIGRATE_BG]	= "migrate_bg",
	[LLM_STAT_SPREAD]		= "spread",
};

/* the other hardware thread of each CPU's core, -1 if none (or offline) */
static void set_smt_siblings(struct scx_llm *skel)
{
	char path[96];
	unsigned int cpu;
	int a, b;
	FILE *f;

	for (cpu = 0; cpu < skel->rodata->nr_cpus; cpu++) {
		skel->rodata->smt_sibling[cpu] = -1;
		snprintf(path, sizeof(path),
			 "/sys/devices/system/cpu/cpu%u/topology/thread_siblings_list", cpu);
		f = fopen(path, "r");
		if (!f)
			continue;
		if (fscanf(f, "%d%*[-,]%d", &a, &b) == 2)
			skel->rodata->smt_sibling[cpu] = a == (int)cpu ? b : a;
		fclose(f);
	}
}

static const char *mode_names[] = {
	[LLM_MODE_FIFO] = "fifo", [LLM_MODE_PRIO] = "prio", [LLM_MODE_LLM] = "llm",
};

static bool verbose;
static volatile int exit_req;

static __u32 sel_pids[MAX_SEL], sel_tids[MAX_SEL];
static char sel_comms[MAX_SEL][COMM_LEN];
static char *sel_cgroups[MAX_SEL];
static int nr_sel_pids, nr_sel_tids, nr_sel_comms, nr_sel_cgroups;

static int libbpf_print_fn(enum libbpf_print_level level, const char *format,
			   va_list args)
{
	if (level == LIBBPF_DEBUG && !verbose)
		return 0;
	return vfprintf(stderr, format, args);
}

static void sigint_handler(int sig)
{
	exit_req = 1;
}

static __u64 now_ms(void)
{
	struct timespec ts;

	clock_gettime(CLOCK_MONOTONIC, &ts);
	return ts.tv_sec * 1000ULL + ts.tv_nsec / 1000000;
}

struct id_set {
	__u32 ids[MAX_IDS];
	int nr;
};

static void id_set_add(struct id_set *s, __u32 id)
{
	int i;

	for (i = 0; i < s->nr; i++)
		if (s->ids[i] == id)
			return;
	if (s->nr < MAX_IDS)
		s->ids[s->nr++] = id;
}

static bool id_set_has(const struct id_set *s, __u32 id)
{
	int i;

	for (i = 0; i < s->nr; i++)
		if (s->ids[i] == id)
			return true;
	return false;
}

static bool pid_alive(__u32 pid)
{
	char path[64];

	snprintf(path, sizeof(path), "/proc/%u", pid);
	return access(path, F_OK) == 0;
}

static void read_comm(__u32 pid, char *buf)
{
	char path[64];
	FILE *f;

	buf[0] = '\0';
	snprintf(path, sizeof(path), "/proc/%u/comm", pid);
	f = fopen(path, "r");
	if (!f)
		return;
	if (fgets(buf, COMM_LEN, f))
		buf[strcspn(buf, "\n")] = '\0';
	fclose(f);
}

static void collect_comm_matches(struct id_set *tgids)
{
	char comm[COMM_LEN];
	struct dirent *de;
	DIR *dir;
	int i;

	if (!nr_sel_comms)
		return;
	dir = opendir("/proc");
	if (!dir)
		return;
	while ((de = readdir(dir))) {
		if (!isdigit((unsigned char)de->d_name[0]))
			continue;
		read_comm(strtoul(de->d_name, NULL, 10), comm);
		for (i = 0; i < nr_sel_comms; i++)
			if (!strncmp(comm, sel_comms[i], COMM_LEN - 1))
				id_set_add(tgids, strtoul(de->d_name, NULL, 10));
	}
	closedir(dir);
}

static void collect_cgroup_members(struct id_set *tgids)
{
	char path[PATH_MAX], line[32];
	FILE *f;
	int i;

	for (i = 0; i < nr_sel_cgroups; i++) {
		snprintf(path, sizeof(path), "%s/cgroup.procs", sel_cgroups[i]);
		f = fopen(path, "r");
		if (!f)
			continue;
		while (fgets(line, sizeof(line), f))
			id_set_add(tgids, strtoul(line, NULL, 10));
		fclose(f);
	}
}

/* Make @map_fd contain exactly the ids in @want; returns true if changed. */
static bool sync_map(int map_fd, const struct id_set *want, const char *what)
{
	bool changed = false;
	struct id_set have = { .nr = 0 };
	__u32 key, next, *prev = NULL;
	char comm[COMM_LEN];
	__u8 one = 1;
	int i;

	while (!bpf_map_get_next_key(map_fd, prev, &next)) {
		id_set_add(&have, next);
		key = next;
		prev = &key;
	}
	for (i = 0; i < have.nr; i++) {
		if (!id_set_has(want, have.ids[i])) {
			bpf_map_delete_elem(map_fd, &have.ids[i]);
			changed = true;
			printf("[scx_llm] - %s %u\n", what, have.ids[i]);
		}
	}
	for (i = 0; i < want->nr; i++) {
		if (!id_set_has(&have, want->ids[i])) {
			bpf_map_update_elem(map_fd, &want->ids[i], &one, BPF_ANY);
			changed = true;
			read_comm(want->ids[i], comm);
			printf("[scx_llm] + %s %u (%s)\n", what, want->ids[i], comm);
		}
	}
	fflush(stdout);
	return changed;
}

static void sync_classes(struct scx_llm *skel)
{
	static struct id_set tgids, tids;
	bool changed;
	int i;

	tgids.nr = 0;
	tids.nr = 0;
	/* the control plane (rescans, stats) must not be starved by the LLM */
	id_set_add(&tgids, getpid());
	for (i = 0; i < nr_sel_pids; i++)
		if (pid_alive(sel_pids[i]))
			id_set_add(&tgids, sel_pids[i]);
	for (i = 0; i < nr_sel_tids; i++)
		id_set_add(&tids, sel_tids[i]);
	collect_comm_matches(&tgids);
	collect_cgroup_members(&tgids);

	changed = sync_map(bpf_map__fd(skel->maps.llm_tgids), &tgids, "tgid");
	changed |= sync_map(bpf_map__fd(skel->maps.llm_tids), &tids, "tid");
	if (changed)
		__atomic_add_fetch(&skel->bss->cls_gen, 1, __ATOMIC_RELAXED);
}

static void read_stats(struct scx_llm *skel, struct scx_llm_stats *out)
{
	int nr_cpus = libbpf_num_possible_cpus();
	struct scx_llm_stats percpu[nr_cpus];
	__u32 zero = 0;
	int cpu, i, c;

	memset(out, 0, sizeof(*out));
	if (bpf_map_lookup_elem(bpf_map__fd(skel->maps.stats), &zero, percpu))
		return;
	for (cpu = 0; cpu < nr_cpus; cpu++) {
		for (i = 0; i < LLM_NR_STATS; i++)
			out->cnt[i] += percpu[cpu].cnt[i];
		for (c = 0; c < LLM_NR_CLS; c++) {
			out->wait_sum_ns[c] += percpu[cpu].wait_sum_ns[c];
			out->run_ns[c] += percpu[cpu].run_ns[c];
			for (i = 0; i < SCX_LLM_NR_HIST; i++)
				out->wait_hist[c][i] += percpu[cpu].wait_hist[c][i];
		}
	}
}

static void stats_sub(struct scx_llm_stats *d, const struct scx_llm_stats *a,
		      const struct scx_llm_stats *b)
{
	int i, c;

	for (i = 0; i < LLM_NR_STATS; i++)
		d->cnt[i] = a->cnt[i] - b->cnt[i];
	for (c = 0; c < LLM_NR_CLS; c++) {
		d->wait_sum_ns[c] = a->wait_sum_ns[c] - b->wait_sum_ns[c];
		d->run_ns[c] = a->run_ns[c] - b->run_ns[c];
		for (i = 0; i < SCX_LLM_NR_HIST; i++)
			d->wait_hist[c][i] = a->wait_hist[c][i] - b->wait_hist[c][i];
	}
}

/*
 * Bucket b holds delays in [2^(b-1), 2^b) ns. Percentiles are reported as the
 * bucket's upper bound, i.e. they are conservative to within a factor of 2.
 */
static __u64 hist_pct(const unsigned long long *hist, double pct)
{
	unsigned long long total = 0, acc = 0;
	int i;

	for (i = 0; i < SCX_LLM_NR_HIST; i++)
		total += hist[i];
	if (!total)
		return 0;
	for (i = 0; i < SCX_LLM_NR_HIST; i++) {
		acc += hist[i];
		if (acc * 100.0 >= pct * total)
			return 1ULL << i;
	}
	return 1ULL << (SCX_LLM_NR_HIST - 1);
}

static unsigned long long hist_total(const unsigned long long *hist)
{
	unsigned long long t = 0;
	int i;

	for (i = 0; i < SCX_LLM_NR_HIST; i++)
		t += hist[i];
	return t;
}

static void print_interval(const struct scx_llm_stats *d, double secs)
{
	static const char *cls_names[LLM_NR_CLS] = { "bg", "llm" };
	int c;

	printf("[scx_llm] runs llm=%llu bg=%llu | keep=%llu preempt local=%llu "
	       "remote=%llu guard=%llu | migr llm=%llu bg=%llu | kick_idle=%llu\n",
	       d->cnt[LLM_STAT_RUN_LLM], d->cnt[LLM_STAT_RUN_BG],
	       d->cnt[LLM_STAT_KEEP_LOCAL],
	       d->cnt[LLM_STAT_PREEMPT_LOCAL], d->cnt[LLM_STAT_PREEMPT_REMOTE],
	       d->cnt[LLM_STAT_STARVE_GUARD], d->cnt[LLM_STAT_MIGRATE_LLM],
	       d->cnt[LLM_STAT_MIGRATE_BG], d->cnt[LLM_STAT_KICK_IDLE]);
	for (c = LLM_CLS_LLM; c >= LLM_CLS_BG; c--) {
		unsigned long long n = hist_total(d->wait_hist[c]);

		printf("[scx_llm]   %-3s cpu=%6.1f%% wait n=%-8llu avg=%8.1fus "
		       "p50<=%8.1fus p99<=%9.1fus\n", cls_names[c],
		       secs > 0 ? d->run_ns[c] / 1e7 / secs : 0.0, n,
		       n ? d->wait_sum_ns[c] / 1000.0 / n : 0.0,
		       hist_pct(d->wait_hist[c], 50) / 1000.0,
		       hist_pct(d->wait_hist[c], 99) / 1000.0);
	}
	fflush(stdout);
}

static void write_json(const char *path, struct scx_llm *skel,
		       const struct scx_llm_stats *d, double secs)
{
	static const char *cls_names[LLM_NR_CLS] = { "bg", "llm" };
	FILE *f = fopen(path, "w");
	int i, c;

	if (!f) {
		fprintf(stderr, "[scx_llm] cannot write %s: %s\n", path,
			strerror(errno));
		return;
	}
	fprintf(f, "{\n  \"scheduler\": \"scx_llm\",\n");
	fprintf(f, "  \"mode\": \"%s\",\n", mode_names[skel->rodata->mode]);
	fprintf(f, "  \"slice_ns\": %llu,\n  \"bg_lag_ns\": %llu,\n",
		(unsigned long long)skel->rodata->slice_ns,
		(unsigned long long)skel->rodata->bg_lag_ns);
	fprintf(f, "  \"locality\": %s,\n  \"preempt\": %s,\n",
		skel->rodata->locality ? "true" : "false",
		skel->rodata->preempt ? "true" : "false");
	fprintf(f, "  \"spread\": %s,\n", skel->rodata->spread ? "true" : "false");
	fprintf(f, "  \"gang_period_ns\": %llu,\n  \"gang_bg_ns\": %llu,\n",
		(unsigned long long)skel->rodata->gang_period_ns,
		(unsigned long long)skel->rodata->gang_bg_ns);
	fprintf(f, "  \"duration_s\": %.3f,\n  \"counters\": {", secs);
	for (i = 0; i < LLM_NR_STATS; i++)
		fprintf(f, "%s\n    \"%s\": %llu", i ? "," : "", stat_names[i],
			d->cnt[i]);
	fprintf(f, "\n  },\n  \"wait\": {");
	for (c = 0; c < LLM_NR_CLS; c++) {
		unsigned long long n = hist_total(d->wait_hist[c]);

		fprintf(f, "%s\n    \"%s\": {\"run_ns\": %llu, \"n\": %llu, \"avg_ns\": %.1f, "
			"\"p50_ns\": %llu, \"p95_ns\": %llu, \"p99_ns\": %llu, "
			"\"log2_hist\": [", c ? "," : "", cls_names[c], d->run_ns[c], n,
			n ? (double)d->wait_sum_ns[c] / n : 0.0,
			(unsigned long long)hist_pct(d->wait_hist[c], 50),
			(unsigned long long)hist_pct(d->wait_hist[c], 95),
			(unsigned long long)hist_pct(d->wait_hist[c], 99));
		for (i = 0; i < SCX_LLM_NR_HIST; i++)
			fprintf(f, "%s%llu", i ? ", " : "", d->wait_hist[c][i]);
		fprintf(f, "]}");
	}
	fprintf(f, "\n  }\n}\n");
	fclose(f);
}

static int parse_mode(const char *s)
{
	if (!strcmp(s, "fifo"))
		return LLM_MODE_FIFO;
	if (!strcmp(s, "prio"))
		return LLM_MODE_PRIO;
	if (!strcmp(s, "llm"))
		return LLM_MODE_LLM;
	fprintf(stderr, "unknown mode '%s'\n", s);
	exit(1);
}

int main(int argc, char **argv)
{
	struct scx_llm_stats first, last, cur, delta;
	__u64 rescan_ms = 200, interval_ms = 1000;
	__u64 t_start, t_rescan, t_print;
	const char *json_path = NULL;
	struct scx_llm *skel;
	struct bpf_link *link;
	__u64 ecode;
	int opt;

	libbpf_set_print(libbpf_print_fn);
	signal(SIGINT, sigint_handler);
	signal(SIGTERM, sigint_handler);
restart:
	optind = 1;
	nr_sel_pids = nr_sel_tids = nr_sel_comms = nr_sel_cgroups = 0;
	skel = SCX_OPS_OPEN(llm_ops, scx_llm);
	skel->rodata->nr_cpus = libbpf_num_possible_cpus();
	if (skel->rodata->nr_cpus > SCX_LLM_MAX_CPUS) {
		fprintf(stderr, "too many CPUs (%u > %d)\n",
			skel->rodata->nr_cpus, SCX_LLM_MAX_CPUS);
		return 1;
	}
	set_smt_siblings(skel);

	while ((opt = getopt(argc, argv, "m:p:t:c:g:s:l:LPCSRG:r:i:o:vh")) != -1) {
		switch (opt) {
		case 'm':
			skel->rodata->mode = parse_mode(optarg);
			break;
		case 'p':
			if (nr_sel_pids < MAX_SEL)
				sel_pids[nr_sel_pids++] = strtoul(optarg, NULL, 10);
			break;
		case 't':
			if (nr_sel_tids < MAX_SEL)
				sel_tids[nr_sel_tids++] = strtoul(optarg, NULL, 10);
			break;
		case 'c':
			if (nr_sel_comms < MAX_SEL)
				snprintf(sel_comms[nr_sel_comms++], COMM_LEN, "%s",
					 optarg);
			break;
		case 'g':
			if (nr_sel_cgroups < MAX_SEL)
				sel_cgroups[nr_sel_cgroups++] = optarg;
			break;
		case 's':
			skel->rodata->slice_ns = strtoull(optarg, NULL, 10) * 1000;
			break;
		case 'l':
			skel->rodata->bg_lag_ns = strtoull(optarg, NULL, 10) * 1000;
			break;
		case 'L':
			skel->rodata->locality = false;
			break;
		case 'P':
			skel->rodata->preempt = false;
			break;
		case 'C':
			skel->rodata->idle_core = true;
			break;
		case 'S':
			skel->rodata->sticky = true;
			break;
		case 'R':
			skel->rodata->spread = true;
			break;
		case 'G': {
			unsigned int pct = 0, period_ms = 50;

			if (sscanf(optarg, "%u:%u", &pct, &period_ms) < 1 ||
			    !pct || pct >= 100 || !period_ms) {
				fprintf(stderr, "invalid -G %s\n", optarg);
				return 1;
			}
			skel->rodata->gang_period_ns = period_ms * 1000000ULL;
			skel->rodata->gang_bg_ns = period_ms * 10000ULL * pct;
			break;
		}
		case 'r':
			rescan_ms = strtoull(optarg, NULL, 10);
			break;
		case 'i':
			interval_ms = strtoull(optarg, NULL, 10);
			break;
		case 'o':
			json_path = optarg;
			break;
		case 'v':
			verbose = true;
			break;
		default:
			fprintf(stderr, help_fmt, basename(argv[0]));
			return opt != 'h';
		}
	}
	if (!skel->rodata->slice_ns) {
		fprintf(stderr, "slice must be > 0\n");
		return 1;
	}

	/*
	 * Without ENQ_LAST the core keeps a task whose slice expired when
	 * nothing else is queued, so -R never gets to move it.
	 */
	if (skel->rodata->spread)
		skel->struct_ops.llm_ops->flags |= SCX_OPS_ENQ_LAST;

	SCX_OPS_LOAD(skel, llm_ops, scx_llm, uei);
	/* populate the class maps before any task is handed to us */
	sync_classes(skel);
	link = SCX_OPS_ATTACH(skel, llm_ops, scx_llm);

	printf("[scx_llm] attached: mode=%s slice=%lluus lag=%lluus locality=%d "
	       "preempt=%d cpus=%u\n", mode_names[skel->rodata->mode],
	       (unsigned long long)skel->rodata->slice_ns / 1000,
	       (unsigned long long)skel->rodata->bg_lag_ns / 1000,
	       skel->rodata->locality, skel->rodata->preempt,
	       skel->rodata->nr_cpus);
	fflush(stdout);

	read_stats(skel, &first);
	last = first;
	t_start = t_rescan = t_print = now_ms();
	while (!exit_req && !UEI_EXITED(skel, uei)) {
		__u64 t = now_ms();

		if (rescan_ms && t - t_rescan >= rescan_ms) {
			sync_classes(skel);
			t_rescan = t;
		}
		if (interval_ms && t - t_print >= interval_ms) {
			read_stats(skel, &cur);
			stats_sub(&delta, &cur, &last);
			print_interval(&delta, (t - t_print) / 1000.0);
			last = cur;
			t_print = t;
		}
		usleep(20 * 1000);
	}

	read_stats(skel, &cur);
	stats_sub(&delta, &cur, &first);
	if (json_path)
		write_json(json_path, skel, &delta, (now_ms() - t_start) / 1000.0);

	bpf_link__destroy(link);
	ecode = UEI_REPORT(skel, uei);
	scx_llm__destroy(skel);

	if (UEI_ECODE_RESTART(ecode))
		goto restart;
	return 0;
}
