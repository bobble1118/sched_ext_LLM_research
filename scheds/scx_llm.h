/* SPDX-License-Identifier: GPL-2.0 */
/* Types shared between scx_llm.bpf.c and the scx_llm userspace loader. */
#ifndef __SCX_LLM_H
#define __SCX_LLM_H

#define SCX_LLM_MAX_CPUS	1024
#define SCX_LLM_NR_HIST		48	/* log2(ns) buckets, 2^47 ns ~= 39 h */

enum scx_llm_mode {
	LLM_MODE_FIFO	= 0,	/* control: one global FIFO, no task classes */
	LLM_MODE_PRIO	= 1,	/* control: strict class priority + preemption */
	LLM_MODE_LLM	= 2,	/* full policy: priority + aging + soft affinity */
};

enum scx_llm_class {
	LLM_CLS_BG		= 0,	/* everything that is not the LLM */
	LLM_CLS_LLM		= 1,	/* threads of a registered LLM process / cgroup */
	LLM_NR_CLS		= 2,
	LLM_CLS_NONE	= 0xff,	/* cpu_ctx: CPU not running an scx task */
};

enum scx_llm_stat {
	LLM_STAT_DIRECT_IDLE,	/* woken task placed straight on an idle CPU */
	LLM_STAT_KEEP_LOCAL,	/* LLM task kept on its CPU after its slice */
	LLM_STAT_ENQ_LLM,		/* LLM task inserted into the shared DSQ */
	LLM_STAT_ENQ_BG,		/* BG task inserted into the shared DSQ */
	LLM_STAT_PREEMPT_LOCAL,	/* LLM task put on its prev CPU, preempting BG */
	LLM_STAT_PREEMPT_REMOTE,	/* BG task on another CPU kicked for an LLM task */
	LLM_STAT_KICK_IDLE,		/* idle CPU kicked to keep the system work-conserving */
	LLM_STAT_STARVE_GUARD,	/* candidate CPU skipped: its BG task is protected after aging */
	LLM_STAT_RUN_LLM,		/* LLM task started running */
	LLM_STAT_RUN_BG,		/* BG task started running */
	LLM_STAT_MIGRATE_LLM,	/* LLM task ran on a different CPU than last time */
	LLM_STAT_MIGRATE_BG,	/* BG task ran on a different CPU than last time */
	LLM_STAT_SPREAD,		/* -R: LLM task moved off a core shared with another LLM task */
	LLM_NR_STATS,
};

struct scx_llm_stats {
	unsigned long long cnt[LLM_NR_STATS];
	/* runnable -> running delay, per class, log2(ns) histogram */
	unsigned long long wait_hist[LLM_NR_CLS][SCX_LLM_NR_HIST];
	unsigned long long wait_sum_ns[LLM_NR_CLS];
	unsigned long long run_ns[LLM_NR_CLS];	/* CPU time consumed per class */
};

#endif /* __SCX_LLM_H */
