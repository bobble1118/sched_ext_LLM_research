#!/usr/bin/env bash
# Install build dependencies, fetch pinned third-party sources and build
# llama.cpp, the Python environment and (if the kernel supports it) scx_llm.
#
#   scripts/setup_deps.sh            # everything
#   scripts/setup_deps.sh --no-pkgs  # skip distro packages (no sudo)
#   scripts/setup_deps.sh --cuda     # build llama.cpp with CUDA
#   scripts/setup_deps.sh --portable # llama.cpp picks CPU features at run
#                                    # time (needed when it will run in a VM
#                                    # whose CPU differs from the host's)
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
TP=$ROOT/third_party
BPFTOOL_REF=${BPFTOOL_REF:-v7.6.0}	# bundles libbpf 1.6
LLAMA_REF=${LLAMA_REF:-b11172}
PKGS=1
CUDA=auto
PORTABLE=0

for a in "$@"; do
	case $a in
	--no-pkgs) PKGS=0 ;;
	--cuda) CUDA=on ;;
	--no-cuda) CUDA=off ;;
	--portable) PORTABLE=1 ;;
	*) echo "unknown option $a" >&2; exit 1 ;;
	esac
done

SUDO=
[ "$(id -u)" = 0 ] || SUDO=sudo

step() { printf '\n==> %s\n' "$*"; }

if [ $PKGS = 1 ]; then
	step "installing distribution packages"
	if command -v apt-get >/dev/null; then
		$SUDO apt-get update
		$SUDO apt-get install -y clang llvm libelf-dev zlib1g-dev make cmake \
			gcc g++ git pkg-config python3 python3-venv python3-pip \
			stress-ng curl kmod iproute2
	elif command -v dnf >/dev/null; then
		$SUDO dnf install -y clang llvm elfutils-libelf-devel zlib-devel make \
			cmake gcc gcc-c++ git pkgconf python3 python3-pip stress-ng curl
	elif command -v pacman >/dev/null; then
		$SUDO pacman -S --needed --noconfirm clang llvm libelf zlib make cmake \
			gcc git pkgconf python python-pip stress-ng curl
	else
		echo "unknown package manager; install clang, libelf, zlib, cmake," \
		     "python3-venv and stress-ng manually" >&2
	fi
fi

mkdir -p "$TP"

step "bpftool $BPFTOOL_REF (with libbpf)"
if [ ! -f "$TP/bpftool/libbpf/src/Makefile" ]; then
	git clone --depth 1 --branch "$BPFTOOL_REF" --recurse-submodules \
		--shallow-submodules https://github.com/libbpf/bpftool "$TP/bpftool"
fi

step "llama.cpp $LLAMA_REF"
if [ ! -d "$TP/llama.cpp" ]; then
	git clone --depth 1 --branch "$LLAMA_REF" \
		https://github.com/ggml-org/llama.cpp "$TP/llama.cpp"
fi
CMAKE_OPTS=(-DCMAKE_BUILD_TYPE=Release -DLLAMA_CURL=OFF -DLLAMA_BUILD_TESTS=OFF)
if [ $PORTABLE = 1 ]; then
	CMAKE_OPTS+=(-DGGML_NATIVE=OFF -DGGML_BACKEND_DL=ON -DGGML_CPU_ALL_VARIANTS=ON)
else
	CMAKE_OPTS+=(-DGGML_NATIVE=ON)
fi
# NVIDIA's CUDA packages install here without touching PATH; the distro's
# nvidia-cuda-toolkit is too old for RTX 50xx (Blackwell needs CUDA >= 12.8)
[ -x /usr/local/cuda/bin/nvcc ] && export PATH=$PATH:/usr/local/cuda/bin
if [ $CUDA = on ] || { [ $CUDA = auto ] && command -v nvcc >/dev/null; }; then
	CMAKE_OPTS+=(-DGGML_CUDA=ON)
	echo "building with CUDA"
fi
cmake -S "$TP/llama.cpp" -B "$TP/llama.cpp/build" "${CMAKE_OPTS[@]}"
cmake --build "$TP/llama.cpp/build" -j "$(nproc)" \
	--target llama-server llama-bench llama-quantize

step "python environment (.venv)"
python3 -m venv "$ROOT/.venv"
"$ROOT/.venv/bin/pip" install -q -r "$ROOT/requirements.txt"
"$ROOT/.venv/bin/pip" install -q "$TP/llama.cpp/gguf-py"

step "scx_llm"
if [ -d /sys/kernel/sched_ext ] ||
   [ -n "${VMLINUX_BTF:-}" ]; then
	make -C "$ROOT/scheds" -j "$(nproc)"
	echo "built $ROOT/scheds/build/scx_llm"
else
	echo "the running kernel has no sched_ext; skipping scx_llm."
	echo "build against another kernel with: make -C scheds VMLINUX_BTF=/path/to/vmlinux"
	echo "or use vm/run_in_vm.sh (see procedure.md)"
fi

step "done - next: scripts/check_env.sh and scripts/download_model.sh"
