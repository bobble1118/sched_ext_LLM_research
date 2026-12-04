#!/bin/bash
# exp7: re-run after two scx_llm fixes (2026-12-04):
#   - bg_overdue() returned true on an empty BG queue, so the keep-local/spread checks in
#     ops.dispatch never ran without queued BG tasks and the core refilled 20 ms slices.
#     This changes every scx_llm variant: exp1-6 scx_llm numbers need a new baseline.
#   - -R now sets SCX_OPS_ENQ_LAST, so a slice expiry reaches the spread check in enqueue
#     (exp6's -R fired ~40 times per run and was effectively off).
#   (1) SMT spread, both wait modes (repeats exp6 part 1);
#   (2) the aging trade-off (repeats exp5 part 1: per-task aging vs gang vs RR/prio).
#   run_exp7.sh        builds scx_llm, asks for sudo once, then runs everything in the background
#   run_exp7.sh job    (internal) the actual work, run as root
# Progress: results/exp7_status.log; finished: results/exp7_DONE (or exp7_FAILED).
# Stop with: sudo pkill -f 'run_exp7.sh job'; sudo pkill -f bench/run_matrix.py; sudo pkill -f stress-ng
cd "$(dirname "$0")" || exit 1
ST=results/exp7_status.log

if [ "${1:-}" != job ]; then
	make -C scheds > /dev/null || { echo "FAILED: make -C scheds"; exit 1; }
	sudo -v || exit 1
	mkdir -p results
	rm -f results/exp7_DONE results/exp7_FAILED
	: > "$ST"
	nohup sudo "$(pwd)/run_exp7.sh" job >/dev/null 2>&1 &
	# wait until the background sudo really launched (needs the tty alive), else fail loudly
	for i in $(seq 1 20); do [ -s "$ST" ] && break; sleep 0.5; done
	if [ -s "$ST" ]; then echo "started $(date -u +%FT%TZ); status: $ST"
	else echo "FAILED to start (no $ST)"; exit 1; fi
	exit 0
fi

PY=".venv/bin/python bench/run_matrix.py --model models/qwen2.5-0.5b-instruct-q4_k_m.gguf"
AG=$(cat /proc/sys/kernel/sched_autogroup_enabled)
trap 'echo "$AG" > /proc/sys/kernel/sched_autogroup_enabled' EXIT
say()  { echo "$(date -u +%FT%TZ) $*" >> "$ST"; }
fail() { say "FAILED: $*"; echo "$*" > results/exp7_FAILED; exit 1; }

# one worker per online physical core, with the SMT siblings available (P-cores on hybrid CPUs)
SMT=all
[ -e /sys/devices/cpu_core/cpus ] && SMT=$(cat /sys/devices/cpu_core/cpus)
NCORE=$(.venv/bin/python -c 'import sys; sys.path.insert(0, "bench"); import run_matrix as r; print(len(r.parse_cpus("pcores")))') \
	|| fail "count physical cores"

# 0) smoke: the fixed binary is loaded (keep_local fires without BG), -R really spreads
#    and does not stall (exp7_smoke2: missing self-kick on ENQ_LAST -> 1-2 s waits, 75 tok/s)
say "smoke start"
out=results/exp7_smoke_run
$PY --cpus "$SMT" --threads $NCORE --omp-spin 300000 --schedulers scx_llm scx_llm_spread --scenarios multi \
	--reps 1 --requests 8 --max-tokens 64 --out $out > $out.log 2>&1 || fail "smoke run ($out.log)"
.venv/bin/python -c "
import json, glob, sys
f = {json.load(open(x))['scheduler']: json.load(open(x)) for x in glob.glob('$out/raw/*.json')}
ok = len(f) == 2 and all(r['client']['summary']['errors'] == 0 and r['scx']['counters']['keep_local'] > 0 for r in f.values())
s = f.get('scx_llm_spread')
ok = ok and s['scx']['spread'] is True and s['scx']['counters']['spread'] > 0
# no stall: spread may not be much slower than plain scx_llm
ok = ok and s['client']['summary']['throughput_tok_s'] > 0.8 * f['scx_llm']['client']['summary']['throughput_tok_s']
sys.exit(0 if ok else 1)" || fail "smoke: errors, old binary (keep_local 0), -R not spreading, or stalled ($out)"

# 1) SMT spread, both wait modes. exp7_smoke3 (1 rep): spread 330 vs scx_llm 275 vs eevdf ~351.
for S in 1 300000; do
	say "spin$S smt start (cpus $SMT, threads $NCORE)"
	$PY --cpus "$SMT" --threads $NCORE --omp-spin $S --schedulers eevdf eevdf_rt scx_llm scx_llm_spread \
		--scenarios single multi --reps 3 \
		--out results/exp7_smt_spin$S > results/exp7_smt_spin$S.log 2>&1 || fail "spin$S smt (results/exp7_smt_spin$S.log)"
done

# 2) aging trade-off, same cells as exp5 part 1 (slices are now really 5 ms between BG arrivals)
say "aging spin300000 start"
$PY --cpus pcores --omp-spin 300000 --schedulers eevdf_nice eevdf_rt scx_prio scx_llm scx_llm_lag5 scx_llm_lag80 \
	scx_llm_gang10 scx_llm_gang18 --scenarios interference interference_multi --reps 3 \
	--out results/exp7_aging_spin300000 > results/exp7_aging_spin300000.log 2>&1 \
	|| fail "aging spin300000 (results/exp7_aging_spin300000.log)"
say "aging spin1 start"
$PY --cpus pcores --omp-spin 1 --schedulers eevdf_rt scx_prio scx_llm scx_llm_gang10 scx_llm_gang18 \
	--scenarios interference interference_multi --reps 3 \
	--out results/exp7_aging_spin1 > results/exp7_aging_spin1.log 2>&1 \
	|| fail "aging spin1 (results/exp7_aging_spin1.log)"

say "DONE"
echo "exit=0 $(date -u +%FT%TZ)" > results/exp7_DONE
