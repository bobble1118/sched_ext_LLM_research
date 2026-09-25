#!/usr/bin/env bash
# Functional self-test of scx_llm's policy properties (needs root + sched_ext).
#
# Runs nproc "LLM" CPU hogs (busy loops in a copy of bash named llmhog,
# registered with -c llmhog) against nproc identical background hogs (a copy
# named bghog) under each mode, and
# checks the CPU split measured from /proc/<pid>/stat over a steady-state
# window, independently of the scheduler's own statistics:
#   fifo  classes are ignored          -> LLM share within 40..60 %
#   prio  near-strict priority         -> LLM share >= 90 %
#   llm   priority + aging             -> LLM share >= 60 %, BG share >= 3 %
# and that the scheduler attaches and detaches cleanly every time.
#
# The test shell registers itself as an LLM task (-p $$) and uses only bash
# builtins while the hogs run: under prio/llm every background process is
# starved by design, so forking helpers (sleep, python, pkill) would stall.
set -uo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
SCX=${SCX:-$ROOT/scheds/build/scx_llm}
DUR=${DUR:-8}
N=$(nproc)
TMP=$(mktemp -d)
trap 'kill $(jobs -p) 2>/dev/null; rm -rf "$TMP"' EXIT

[ "$(id -u)" = 0 ] || { echo "run as root"; exit 1; }
[ -d /sys/kernel/sched_ext ] || { echo "kernel has no sched_ext"; exit 1; }
[ "$(cat /sys/kernel/sched_ext/state)" = disabled ] || { echo "sched_ext busy"; exit 1; }
cp "$(command -v bash)" "$TMP/llmhog"
cp "$(command -v bash)" "$TMP/bghog"
mkfifo "$TMP/fifo"
exec 3<>"$TMP/fifo"
nap() { read -rt "$1" -u 3 || true; }		# builtin sleep
state() { local s; read -r s < /sys/kernel/sched_ext/state; echo "$s"; }

# "<llmhog ticks> <bghog ticks>" summed over all processes
cpu_by_comm() {
	local f line comm llm=0 bg=0
	for f in /proc/[0-9]*/stat; do
		read -r line < "$f" 2>/dev/null || continue
		comm=${line#*(}; comm=${comm%)*}
		case $comm in llmhog|bghog) ;; *) continue ;; esac
		set -- ${line##*) }		# $12 utime, $13 stime
		if [ "$comm" = llmhog ]; then llm=$((llm + ${12} + ${13}))
		else bg=$((bg + ${12} + ${13})); fi
	done
	echo "$llm $bg"
}

fails=0
check() {	# name, condition (shell code, evaluated)
	if eval "$2"; then echo "  [ok]   $1"; else echo "  [FAIL] $1"; fails=$((fails + 1)); fi
}

for mode in fifo prio llm; do
	echo "mode=$mode"
	"$SCX" -m "$mode" -c llmhog -p $$ -i 0 > "$TMP/$mode.log" 2>&1 &
	scx=$!
	for _ in $(seq 100); do [ "$(state)" = enabled ] && break; nap 0.1; done
	check "attached" '[ "$(state)" = enabled ]'

	hogs=()
	for _ in $(seq "$N"); do
		"$TMP/llmhog" -c 'while :; do :; done' & hogs+=($!)
		"$TMP/bghog" -c 'while :; do :; done' & hogs+=($!)
	done
	nap 1					# let classification settle
	read -r l0 b0 <<< "$(cpu_by_comm)"
	nap "$DUR"
	read -r l1 b1 <<< "$(cpu_by_comm)"
	kill "${hogs[@]}" 2>/dev/null; wait "${hogs[@]}" 2>/dev/null

	kill -INT $scx; wait $scx
	nap 0.5
	check "detached" '[ "$(state)" = disabled ]'
	llm=$((l1 - l0)); bg=$((b1 - b0)); tot=$((llm + bg > 0 ? llm + bg : 1))
	share=$((1000 * llm / tot)); bgshare=$((1000 - share))
	echo "  LLM CPU share $((share / 10)).$((share % 10))%  BG $((bgshare / 10)).$((bgshare % 10))%"
	case $mode in
	fifo) check "fifo ignores classes (40..60%)" "[ $share -ge 400 ] && [ $share -le 600 ]" ;;
	prio) check "prio favours LLM (>=90%)" "[ $share -ge 900 ]" ;;
	llm)  check "llm favours LLM (>=60%)" "[ $share -ge 600 ]"
	      check "aging keeps BG alive (>=3%)" "[ $bgshare -ge 30 ]" ;;
	esac
done

[ $fails = 0 ] && echo "selftest PASSED" || { echo "selftest FAILED ($fails)"; exit 1; }
