#!/bin/bash
# exp4: the barrier wait mode of llama.cpp's OpenMP workers as an experimental variable.
# libgomp sets GOMP_SPINCOUNT=1 on hybrid x86 CPUs (workers sleep at every barrier) and
# 300000 elsewhere (workers spin), which flips which scheduling mechanism helps. Both
# regimes are run on the same machine, with the same 8 CPUs (one thread per core).
#   run_exp4.sh        builds scx_llm, asks for sudo once, then runs everything in the background
#   run_exp4.sh job    (internal) the actual work, run as root
# Progress: results/exp4_status.log; finished: results/exp4_DONE (or exp4_FAILED).
# Stop with: sudo pkill -f 'run_exp4.sh job'; sudo pkill -f bench/run_matrix.py; sudo pkill -f stress-ng
cd "$(dirname "$0")" || exit 1
ST=results/exp4_status.log

if [ "${1:-}" != job ]; then
	make -C scheds > /dev/null || { echo "FAILED: make -C scheds"; exit 1; }
	sudo -v || exit 1
	mkdir -p results
	rm -f results/exp4_DONE results/exp4_FAILED
	: > "$ST"
	nohup sudo "$(pwd)/run_exp4.sh" job >/dev/null 2>&1 &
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
fail() { say "FAILED: $*"; echo "$*" > results/exp4_FAILED; exit 1; }

# 0) smoke: -S loads, --omp-spin reaches llama-server (libgomp reports the value we set)
say "smoke start"
for S in 1 300000; do
	out=results/exp4_smoke_spin$S
	$PY --omp-spin $S --schedulers scx_llm_sticky eevdf_rt --scenarios interference --reps 1 \
		--requests 3 --max-tokens 16 --out $out > $out.log 2>&1 || fail "smoke run ($out.log)"
	.venv/bin/python -c "
import json, glob, sys
f = glob.glob('$out/raw/*.json')
ok = len(f) == 2 and all(json.load(open(x))['client']['summary']['errors'] == 0 for x in f)
omp = json.load(open('$out/meta.json'))['omp_env']
sys.exit(0 if ok and any(\"GOMP_SPINCOUNT = '$S'\" in l for l in omp) else 1)" \
		|| fail "smoke cells missing/with errors, or GOMP_SPINCOUNT not applied ($out)"
done

# 1) both regimes: S=1 sleeping workers, S=300000 spinning workers.
#    Under spinning workers the LLM never yields the CPU, so background starvation
#    (SCHED_RR) vs. bounded waiting (scx_llm aging, starve_guard) becomes visible.
for S in 1 300000; do
	say "spin$S main start"
	$PY --omp-spin $S --schedulers eevdf eevdf_nice eevdf_rt scx_prio scx_llm scx_llm_noloc scx_llm_sticky \
		--scenarios single multi interference --reps 3 \
		--out results/exp4_spin$S > results/exp4_spin$S.log 2>&1 || fail "spin$S main (results/exp4_spin$S.log)"
	# plain eevdf left out: it adds hours per cell and only shows the collapse already seen above
	say "spin$S imulti start"
	$PY --omp-spin $S --schedulers eevdf_nice eevdf_rt scx_prio scx_llm scx_llm_noloc scx_llm_sticky \
		--scenarios interference_multi --reps 3 \
		--out results/exp4_spin${S}_imulti > results/exp4_spin${S}_imulti.log 2>&1 \
		|| fail "spin$S imulti (results/exp4_spin${S}_imulti.log)"
done

# 2) 8 workers on 8 cores *with* their SMT siblings (16 CPUs; on hybrid CPUs the P-cores):
#    sched_ext's fixed cost was 18-22% here (~215k LLM migrations/s). Does -S remove it?
SMT=all
[ -e /sys/devices/cpu_core/cpus ] && SMT=$(cat /sys/devices/cpu_core/cpus)
for S in 1 300000; do
	say "spin$S smt start (cpus $SMT)"
	$PY --cpus "$SMT" --threads 8 --omp-spin $S --schedulers eevdf eevdf_rt scx_llm scx_llm_sticky \
		--scenarios single multi --reps 3 \
		--out results/exp4_smt_spin$S > results/exp4_smt_spin$S.log 2>&1 || fail "spin$S smt (results/exp4_smt_spin$S.log)"
done

say "DONE"
echo "exit=0 $(date -u +%FT%TZ)" > results/exp4_DONE
