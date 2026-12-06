#!/bin/bash
# exp9: the final headline table, one configuration for every cell (current kernel, 7 P-cores,
#       pinned GOMP_SPINCOUNT, scx_llm after the bg_overdue fix). exp1 is the only run with the
#       scx_fifo control, but on 8 cores, kernel -38, unpinned wait mode and pre-fix code.
#   --cpus pcores, both wait modes (spin300000, spin1), 3 reps:
#   (1) eevdf eevdf_nice eevdf_rt scx_fifo scx_prio scx_llm x single multi
#   (2) eevdf_nice eevdf_rt scx_prio scx_llm x interference interference_multi
#   (3) eevdf scx_fifo x interference interference_multi with 1/4 of the requests (5 / 12):
#       these cells collapse (exp4: eevdf interference spinning = 7855 s for 3 reps; exp1:
#       scx_fifo 4276 s). Last on purpose: (1)+(2) hold the table; (3) may be stopped if slow.
#   GPU offload is not repeated: exp6 ran on the same kernel and cores (exp7: the bg_overdue
#   fix does not change scx_llm numbers).
#   run_exp9.sh        builds scx_llm, asks for sudo once, then runs everything in the background
#   run_exp9.sh job    (internal) the actual work, run as root
# Progress: results/exp9_status.log; finished: results/exp9_DONE (or exp9_FAILED).
# Stop with: sudo pkill -f 'run_exp9.sh job'; sudo pkill -f bench/run_matrix.py; sudo pkill -f stress-ng
cd "$(dirname "$0")" || exit 1
ST=results/exp9_status.log

if [ "${1:-}" != job ]; then
	make -C scheds > /dev/null || { echo "FAILED: make -C scheds"; exit 1; }
	sudo -v || exit 1
	mkdir -p results
	rm -f results/exp9_DONE results/exp9_FAILED
	: > "$ST"
	nohup sudo "$(pwd)/run_exp9.sh" job >/dev/null 2>&1 &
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
fail() { say "FAILED: $*"; echo "$*" > results/exp9_FAILED; exit 1; }

# 0) smoke: scx_fifo and scx_llm load in the right mode, fixed binary (keep_local > 0)
say "smoke start"
out=results/exp9_smoke
$PY --omp-spin 300000 --schedulers scx_fifo scx_llm --scenarios single \
	--reps 1 --requests 3 --max-tokens 16 --out $out > $out.log 2>&1 || fail "smoke run ($out.log)"
.venv/bin/python -c "
import json, glob, sys
f = {json.load(open(x))['scheduler']: json.load(open(x)) for x in glob.glob('$out/raw/*.json')}
ok = len(f) == 2 and all(r['client']['summary']['errors'] == 0 for r in f.values())
ok = ok and f['scx_fifo']['scx']['mode'] == 'fifo' and f['scx_llm']['scx']['mode'] == 'llm'
ok = ok and f['scx_llm']['scx']['counters']['keep_local'] > 0
sys.exit(0 if ok else 1)" || fail "smoke: errors, wrong mode or old binary ($out)"

for S in 300000 1; do
	say "spin$S base start"
	$PY --omp-spin $S --schedulers eevdf eevdf_nice eevdf_rt scx_fifo scx_prio scx_llm \
		--scenarios single multi --reps 3 \
		--out results/exp9_base_spin$S > results/exp9_base_spin$S.log 2>&1 || fail "spin$S base (results/exp9_base_spin$S.log)"
	say "spin$S intf start"
	$PY --omp-spin $S --schedulers eevdf_nice eevdf_rt scx_prio scx_llm \
		--scenarios interference interference_multi --reps 3 \
		--out results/exp9_intf_spin$S > results/exp9_intf_spin$S.log 2>&1 || fail "spin$S intf (results/exp9_intf_spin$S.log)"
done

for S in 300000 1; do
	say "spin$S collapse start (requests 5 / 12)"
	$PY --omp-spin $S --schedulers eevdf scx_fifo --scenarios interference interference_multi --reps 3 \
		--requests 5 --requests-multi 12 \
		--out results/exp9_collapse_spin$S > results/exp9_collapse_spin$S.log 2>&1 \
		|| fail "spin$S collapse (results/exp9_collapse_spin$S.log)"
done

say "DONE"
echo "exit=0 $(date -u +%FT%TZ)" > results/exp9_DONE
