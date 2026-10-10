#!/usr/bin/env bash
# Check that this machine can run the experiments and print the facts that
# must be reported with the results. Exit status 1 if sched_ext is unusable.
ROOT=$(cd "$(dirname "$0")/.." && pwd)
ok=1
pass() { printf '  [ok]   %s\n' "$*"; }
warn() { printf '  [warn] %s\n' "$*"; }
fail() { printf '  [FAIL] %s\n' "$*"; ok=0; }

echo "kernel:  $(uname -r)"
echo "cpu:     $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2- | sed 's/^ //') x$(nproc)"
command -v nvidia-smi >/dev/null && echo "gpu:     $(nvidia-smi -L | head -1)"
echo

echo "sched_ext"
kv=$(uname -r | cut -d. -f1-2)
if [ "$(printf '%s\n6.12\n' "$kv" | sort -V | head -1)" = 6.12 ]; then
	pass "kernel >= 6.12"
else
	fail "kernel $kv < 6.12 (sched_ext was merged in 6.12)"
fi
if [ -d /sys/kernel/sched_ext ]; then
	pass "CONFIG_SCHED_CLASS_EXT (state: $(cat /sys/kernel/sched_ext/state))"
	[ "$(cat /sys/kernel/sched_ext/state)" = disabled ] ||
		warn "another sched_ext scheduler is loaded: $(cat /sys/kernel/sched_ext/root/ops 2>/dev/null)"
else
	fail "no /sys/kernel/sched_ext: kernel built without CONFIG_SCHED_CLASS_EXT (see vm/run_in_vm.sh)"
fi
if [ -r /sys/kernel/btf/vmlinux ]; then
	pass "BTF available (/sys/kernel/btf/vmlinux)"
else
	fail "no kernel BTF (CONFIG_DEBUG_INFO_BTF)"
fi
grep -qi microsoft /proc/version && warn "WSL detected: the stock WSL2 kernel has no sched_ext"
[ "$(id -u)" = 0 ] && pass "running as root" || warn "not root: loading schedulers needs sudo"

echo
echo "tools / builds"
for t in clang cmake stress-ng python3; do
	command -v $t >/dev/null && pass "$t" || fail "$t missing (scripts/setup_deps.sh)"
done
[ -x "$ROOT/third_party/llama.cpp/build/bin/llama-server" ] && pass "llama-server built" ||
	warn "llama-server not built (scripts/setup_deps.sh)"
[ -x "$ROOT/scheds/build/scx_llm" ] && pass "scx_llm built" ||
	warn "scx_llm not built (make -C scheds)"
ls "$ROOT"/models/*.gguf >/dev/null 2>&1 && pass "model(s): $(ls "$ROOT"/models/*.gguf | xargs -n1 basename | tr '\n' ' ')" ||
	warn "no model in models/ (scripts/download_model.sh)"

echo
echo "measurement hygiene (affects variance, not correctness)"
gov=$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null)
[ -z "$gov" ] && warn "cpufreq governor unknown (VM?)" ||
	{ [ "$gov" = performance ] && pass "governor=performance" ||
	  warn "governor=$gov; consider: sudo cpupower frequency-set -g performance"; }
[ "$(cat /sys/devices/system/cpu/smt/active 2>/dev/null)" = 1 ] &&
	warn "SMT active: use --threads = physical cores and report it"
[ -d /sys/devices/cpu_atom ] &&
	warn "hybrid CPU (P-cores: $(cat /sys/devices/cpu_core/cpus), E-cores: $(cat /sys/devices/cpu_atom/cpus)): pin llama.cpp to P-cores and report it"
ag=$(cat /proc/sys/kernel/sched_autogroup_enabled 2>/dev/null)
[ "$ag" = 1 ] && warn "autogroup enabled: EEVDF splits CPU per session first (reported in meta.json)"

[ $ok = 1 ] || exit 1
