#!/usr/bin/env bash
# Run a command inside a throw-away VM that boots a sched_ext-enabled kernel.
#
# For hosts whose kernel lacks CONFIG_SCHED_CLASS_EXT (e.g. Ubuntu 24.04 GA
# kernel, WSL2, CI containers). virtme-ng boots the kernel with the *host's*
# root filesystem shared read-only (9p), so every tool built on the host is
# available in the guest. Only the repository's results/ directory is
# writable from the guest.
#
#   sudo vm/run_in_vm.sh 'cat /sys/kernel/sched_ext/state'
#   sudo vm/run_in_vm.sh 'python3 bench/run_matrix.py --model ... --out results/vm'
#
# Environment:
#   KVER    Ubuntu kernel ABI to use (default: 6.17.0-42-generic, needs apt
#           access to an Ubuntu 24.04 archive; any kernel >= 6.12 with
#           CONFIG_SCHED_CLASS_EXT=y works via KERNEL_IMAGE)
#   KERNEL_IMAGE  use this vmlinuz instead of downloading one; its modules
#           must be installed under /lib/modules/<version>
#   VM_CPUS / VM_MEM  guest size (default: all host CPUs / 8G)
#
# Without /dev/kvm the guest runs under QEMU TCG emulation: correct but
# 10-50x slower, so use it for functional testing, not for final numbers.
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
KVER=${KVER:-6.17.0-42-generic}
CACHE=${CACHE:-/var/cache/scx_llm_vm}
VM_CPUS=${VM_CPUS:-$(nproc)}
VM_MEM=${VM_MEM:-8G}

[ $# -ge 1 ] || { echo "usage: $0 '<command>'" >&2; exit 1; }
[ "$(id -u)" = 0 ] || { echo "run as root (needs /lib/modules and qemu)" >&2; exit 1; }
command -v vng >/dev/null || { echo "virtme-ng missing: pip install virtme-ng" >&2; exit 1; }
command -v qemu-system-x86_64 >/dev/null || { echo "qemu missing: apt install qemu-system-x86" >&2; exit 1; }

if [ -z "${KERNEL_IMAGE:-}" ]; then
	KERNEL_IMAGE=$CACHE/root/boot/vmlinuz-$KVER
	if [ ! -f "$KERNEL_IMAGE" ]; then
		mkdir -p "$CACHE" && cd "$CACHE"
		apt-get download "linux-image-unsigned-$KVER" "linux-modules-$KVER"
		for f in ./*.deb; do dpkg -x "$f" root; done
		cd - >/dev/null
	fi
	grep -q '^CONFIG_SCHED_CLASS_EXT=y' "$CACHE/root/boot/config-$KVER" ||
		{ echo "kernel $KVER has no sched_ext" >&2; exit 1; }
	if [ ! -d "/lib/modules/$KVER" ]; then
		mkdir -p /lib/modules
		cp -a "$CACHE/root/lib/modules/$KVER" /lib/modules/
		depmod "$KVER"
	fi
fi

KVM_OPT=--disable-kvm
[ -w /dev/kvm ] && KVM_OPT=

mkdir -p "$ROOT/results"
# The command goes through a file (vng passes --exec through several shells)
# and its output through another file: guest stdout is not reliably
# forwarded when the host side has no terminal.
CMD_FILE=$(mktemp "$ROOT/results/.vmcmd.XXXXXX")
LOG=$CMD_FILE.log
trap 'rm -f "$CMD_FILE" "$LOG" "$LOG.rc"' EXIT
{
	printf 'cd %q\n' "$ROOT"
	printf 'ip link set lo up 2>/dev/null || true\n'
	printf '{\n%s\n} > %q 2>&1\n' "$*" "$LOG"
	printf 'echo $? > %q\n' "$LOG.rc"
} > "$CMD_FILE"

VNG="vng --run $KERNEL_IMAGE $KVM_OPT --force-9p --cpus $VM_CPUS --memory $VM_MEM"
VNG="$VNG --rwdir=$ROOT/results --exec 'bash $CMD_FILE'"
# vng wants a terminal; `script` provides one
script -qec "$VNG" /dev/null >/dev/null 2>&1 || true
cat "$LOG" 2>/dev/null || true
[ -f "$LOG.rc" ] || { echo "VM did not complete (boot failure?)" >&2; exit 1; }
exit "$(cat "$LOG.rc")"
