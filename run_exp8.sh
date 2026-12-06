#!/bin/bash
# exp8: SMT spread (-R) under interference. exp7: -R closes the SMT gap without background
#       load (spinning multi 271 -> 333 tok/s). With stress-ng on every SMT CPU there is no
#       fully idle core, so -R (which only moves to an idle core) may never fire: the smoke
#       records the spread count; smt_shared under load tells whether -R needs to target
#       cores whose sibling runs BG.
#   P-cores with siblings, one LLM worker per physical core, stress-ng on every CPU;
#   eevdf eevdf_rt scx_prio scx_llm scx_llm_spread scx_llm_gang18 scx_llm_gang18_spread
#   x interference interference_multi x spin300000, spin1 x 3 reps.
#   run_exp8.sh        builds scx_llm, asks for sudo once, then runs everything in the background
#   run_exp8.sh job    (internal) the actual work, run as root
# Progress: results/exp8_status.log; finished: results/exp8_DONE (or exp8_FAILED).
# Stop with: sudo pkill -f 'run_exp8.sh job'; sudo pkill -f bench/run_matrix.py; sudo pkill -f stress-ng
cd "$(dirname "$0")" || exit 1
ST=results/exp8_status.log

if [ "${1:-}" != job ]; then
	make -C scheds > /dev/null || { echo "FAILED: make -C scheds"; exit 1; }
	sudo -v || exit 1
	mkdir -p results
	rm -f results/exp8_DONE results/exp8_FAILED
	: > "$ST"
	nohup sudo "$(pwd)/run_exp8.sh" job >/dev/null 2>&1 &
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
fail() { say "FAILED: $*"; echo "$*" > results/exp8_FAILED; exit 1; }

# one worker per online physical core, with the SMT siblings available (P-cores on hybrid CPUs)
SMT=all
[ -e /sys/devices/cpu_core/cpus ] && SMT=$(cat /sys/devices/cpu_core/cpus)
NCORE=$(.venv/bin/python -c 'import sys; sys.path.insert(0, "bench"); import run_matrix as r; print(len(r.parse_cpus("pcores")))') \
	|| fail "count physical cores"

# 0) smoke: fixed binary (keep_local > 0), both -R variants load with -R applied, no errors.
#    The spread count is logged, not required: it may legitimately be 0 under full load.
say "smoke start"
out=results/exp8_smoke
$PY --cpus "$SMT" --threads $NCORE --omp-spin 300000 --schedulers scx_llm_spread scx_llm_gang18_spread \
	--scenarios interference --reps 1 --requests 8 --max-tokens 64 --out $out > $out.log 2>&1 \
	|| fail "smoke run ($out.log)"
.venv/bin/python -c "
import json, glob, sys
f = {json.load(open(x))['scheduler']: json.load(open(x)) for x in glob.glob('$out/raw/*.json')}
ok = len(f) == 2 and all(r['client']['summary']['errors'] == 0 and r['scx']['spread'] is True
                         and r['scx']['counters']['keep_local'] > 0 for r in f.values())
ok = ok and f['scx_llm_gang18_spread']['scx']['gang_bg_ns'] == 9000000
for k, r in sorted(f.items()):
    print(k, 'spread', r['scx']['counters']['spread'], 'smt_shared %.2f' % r['placement']['smt_shared_mean'],
          'tok/s %.1f' % r['client']['summary']['throughput_tok_s'])
sys.exit(0 if ok else 1)" >> "$ST" || fail "smoke: errors, old binary, or -R/-G not applied ($out)"

for S in 300000 1; do
	say "spin$S start (cpus $SMT, threads $NCORE)"
	$PY --cpus "$SMT" --threads $NCORE --omp-spin $S \
		--schedulers eevdf eevdf_rt scx_prio scx_llm scx_llm_spread scx_llm_gang18 scx_llm_gang18_spread \
		--scenarios interference interference_multi --reps 3 \
		--out results/exp8_spin$S > results/exp8_spin$S.log 2>&1 || fail "spin$S (results/exp8_spin$S.log)"
done

say "DONE"
echo "exit=0 $(date -u +%FT%TZ)" > results/exp8_DONE
