#!/bin/bash
# exp6: (1) SMT: does spreading LLM workers off shared cores (scx_llm -R) close the gap
#       to EEVDF? The placement sampler now separates "queued on one CPU" from "on SMT
#       siblings" (exp5's stacked metric mixed both);
#       (2) GPU offload (-ngl 99): does CPU scheduling still matter when the GPU does the math?
#   run_exp6.sh        builds scx_llm, asks for sudo once, then runs everything in the background
#   run_exp6.sh job    (internal) the actual work, run as root
# Progress: results/exp6_status.log; finished: results/exp6_DONE (or exp6_FAILED).
# Stop with: sudo pkill -f 'run_exp6.sh job'; sudo pkill -f bench/run_matrix.py; sudo pkill -f stress-ng
cd "$(dirname "$0")" || exit 1
ST=results/exp6_status.log

if [ "${1:-}" != job ]; then
	make -C scheds > /dev/null || { echo "FAILED: make -C scheds"; exit 1; }
	sudo -v || exit 1
	mkdir -p results
	rm -f results/exp6_DONE results/exp6_FAILED
	: > "$ST"
	nohup sudo "$(pwd)/run_exp6.sh" job >/dev/null 2>&1 &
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
fail() { say "FAILED: $*"; echo "$*" > results/exp6_FAILED; exit 1; }

# one worker per online physical core, with the SMT siblings available (P-cores on hybrid CPUs)
SMT=all
[ -e /sys/devices/cpu_core/cpus ] && SMT=$(cat /sys/devices/cpu_core/cpus)
NCORE=$(.venv/bin/python -c 'import sys; sys.path.insert(0, "bench"); import run_matrix as r; print(len(r.parse_cpus("pcores")))') \
	|| fail "count physical cores"

# 0) smoke: -R loads and is recorded, the split placement metric is there, -ngl 99 serves
say "smoke start"
out=results/exp6_smoke
$PY --cpus "$SMT" --threads $NCORE --omp-spin 300000 --schedulers scx_llm_spread --scenarios single \
	--reps 1 --requests 3 --max-tokens 16 --out $out > $out.log 2>&1 || fail "smoke smt ($out.log)"
$PY --cpus pcores --ngl 99 --omp-spin 1 --schedulers eevdf --scenarios interference \
	--reps 1 --requests 3 --max-tokens 16 --out ${out}_gpu > ${out}_gpu.log 2>&1 || fail "smoke gpu (${out}_gpu.log)"
.venv/bin/python -c "
import json, glob, sys
r = json.load(open(glob.glob('$out/raw/*.json')[0]))
g = json.load(open(glob.glob('${out}_gpu/raw/*.json')[0]))
ok = r['client']['summary']['errors'] == 0 and r['scx']['spread'] is True
ok = ok and 'smt_shared_mean' in r['placement'] and 'cpu_stacked_mean' in r['placement']
# offload check by throughput: the smoke cell lasts ~0.3 s, too short for the 200 ms GPU
# sampler; CPU-only inference under EEVDF + stress gets < 10 tok/s
ok = ok and g['client']['summary']['errors'] == 0 and g['client']['summary']['throughput_tok_s'] > 50
sys.exit(0 if ok else 1)" || fail "smoke: errors, -R not applied, placement split missing or GPU idle ($out*)"

# 1) SMT spread, both wait modes. exp5: scx_llm 6-20% behind EEVDF with siblings available.
for S in 1 300000; do
	say "spin$S smt start (cpus $SMT, threads $NCORE)"
	$PY --cpus "$SMT" --threads $NCORE --omp-spin $S --schedulers eevdf eevdf_rt scx_llm scx_llm_spread \
		--scenarios single multi --reps 3 \
		--out results/exp6_smt_spin$S > results/exp6_smt_spin$S.log 2>&1 || fail "spin$S smt (results/exp6_smt_spin$S.log)"
done

# 2) GPU offload: same schedulers and interference as the CPU runs, all layers on the GPU.
for S in 1 300000; do
	say "spin$S gpu start"
	$PY --cpus pcores --ngl 99 --omp-spin $S \
		--schedulers eevdf eevdf_nice eevdf_rt scx_prio scx_llm scx_llm_gang18 \
		--scenarios single interference interference_multi --reps 3 \
		--out results/exp6_gpu_spin$S > results/exp6_gpu_spin$S.log 2>&1 || fail "spin$S gpu (results/exp6_gpu_spin$S.log)"
done

say "DONE"
echo "exit=0 $(date -u +%FT%TZ)" > results/exp6_DONE
