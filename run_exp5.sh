#!/bin/bash
# exp5: (1) the aging trade-off under spinning workers: per-task aging (bg_lag 5/20/80 ms)
#       vs. gang time-division (-G 10/18 %), against SCHED_RR and strict priority;
#       (2) SMT: are spinning workers stacked on sibling CPUs (placement sampler)?
#   run_exp5.sh        builds scx_llm, asks for sudo once, then runs everything in the background
#   run_exp5.sh job    (internal) the actual work, run as root
# Progress: results/exp5_status.log; finished: results/exp5_DONE (or exp5_FAILED).
# Stop with: sudo pkill -f 'run_exp5.sh job'; sudo pkill -f bench/run_matrix.py; sudo pkill -f stress-ng
cd "$(dirname "$0")" || exit 1
ST=results/exp5_status.log

if [ "${1:-}" != job ]; then
	make -C scheds > /dev/null || { echo "FAILED: make -C scheds"; exit 1; }
	sudo -v || exit 1
	mkdir -p results
	rm -f results/exp5_DONE results/exp5_FAILED
	: > "$ST"
	nohup sudo "$(pwd)/run_exp5.sh" job >/dev/null 2>&1 &
	# wait until the background sudo really launched (needs the tty alive), else fail loudly
	for i in $(seq 1 20); do [ -s "$ST" ] && break; sleep 0.5; done
	if [ -s "$ST" ]; then echo "started $(date -u +%FT%TZ); status: $ST"
	else echo "FAILED to start (no $ST)"; exit 1; fi
	exit 0
fi

PY=".venv/bin/python bench/run_matrix.py --model models/qwen2.5-0.5b-instruct-q4_k_m.gguf --cpus pcores"
AG=$(cat /proc/sys/kernel/sched_autogroup_enabled)
trap 'echo "$AG" > /proc/sys/kernel/sched_autogroup_enabled' EXIT
say()  { echo "$(date -u +%FT%TZ) $*" >> "$ST"; }
fail() { say "FAILED: $*"; echo "$*" > results/exp5_FAILED; exit 1; }

# 0) smoke: -G and -l load, the gang setting reaches the scheduler, placement is sampled
say "smoke start"
out=results/exp5_smoke
$PY --omp-spin 300000 --schedulers scx_llm_gang18 scx_llm_lag5 --scenarios interference --reps 1 \
	--requests 3 --max-tokens 16 --out $out > $out.log 2>&1 || fail "smoke run ($out.log)"
.venv/bin/python -c "
import json, glob, sys
f = {json.load(open(x))['scheduler']: json.load(open(x)) for x in glob.glob('$out/raw/*.json')}
ok = len(f) == 2 and all(r['client']['summary']['errors'] == 0 and r['placement'] for r in f.values())
ok = ok and f['scx_llm_gang18']['scx']['gang_bg_ns'] == 9000000 and f['scx_llm_lag5']['scx']['bg_lag_ns'] == 5000000
sys.exit(0 if ok else 1)" || fail "smoke cells missing/with errors, or settings not applied ($out)"

# 1) aging trade-off. Spinning workers: background tasks only run through aging.
#    Equal BG share is the fair comparison: exp4's scx_llm gave BG ~1.4 of 8 CPUs (~18%).
say "aging spin300000 start"
$PY --omp-spin 300000 --schedulers eevdf_nice eevdf_rt scx_prio scx_llm scx_llm_lag5 scx_llm_lag80 \
	scx_llm_gang10 scx_llm_gang18 --scenarios interference interference_multi --reps 3 \
	--out results/exp5_aging_spin300000 > results/exp5_aging_spin300000.log 2>&1 \
	|| fail "aging spin300000 (results/exp5_aging_spin300000.log)"
#    sleeping workers leave idle gaps, so gang windows are a pure cost here: how much?
say "aging spin1 start"
$PY --omp-spin 1 --schedulers eevdf_rt scx_prio scx_llm scx_llm_gang10 scx_llm_gang18 \
	--scenarios interference interference_multi --reps 3 \
	--out results/exp5_aging_spin1 > results/exp5_aging_spin1.log 2>&1 \
	|| fail "aging spin1 (results/exp5_aging_spin1.log)"

# 2) SMT: one worker per online physical core, with the siblings available (P-cores on
#    hybrid CPUs; 7 cores since desktop-linux took CPU 4/5 offline on 2026-11-07).
#    exp4: scx and SCHED_RR lose 9-21% to EEVDF with spinning workers. Hypothesis: without
#    EEVDF's load balancing, spinning workers stay stacked on SMT siblings (llm_stacked > 0).
SMT=all
[ -e /sys/devices/cpu_core/cpus ] && SMT=$(cat /sys/devices/cpu_core/cpus)
NCORE=$(.venv/bin/python -c 'import sys; sys.path.insert(0, "bench"); import run_matrix as r; print(len(r.parse_cpus("pcores")))') \
	|| fail "count physical cores"
for S in 1 300000; do
	say "spin$S smt start (cpus $SMT, threads $NCORE)"
	$PY --cpus "$SMT" --threads $NCORE --omp-spin $S --schedulers eevdf eevdf_rt scx_llm scx_llm_core \
		--scenarios single multi --reps 3 \
		--out results/exp5_smt_spin$S > results/exp5_smt_spin$S.log 2>&1 || fail "spin$S smt (results/exp5_smt_spin$S.log)"
done

say "DONE"
echo "exit=0 $(date -u +%FT%TZ)" > results/exp5_DONE
