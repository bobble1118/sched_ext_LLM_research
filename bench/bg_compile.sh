#!/usr/bin/env bash
# Endless compiler workload for the background-interference scenario:
# rebuilds llama.cpp's libllama from scratch in a loop.
#   bg_compile.sh <llama.cpp source dir> [jobs] [build dir]
set -euo pipefail
SRC=${1:?usage: bg_compile.sh <llama.cpp source dir> [jobs] [build dir]}
JOBS=${2:-$(nproc)}
DIR=${3:-/tmp/scx_llm_bgbuild}

cmake -S "$SRC" -B "$DIR" -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=OFF \
	-DLLAMA_CURL=OFF -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_TOOLS=OFF \
	-DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_SERVER=OFF >/dev/null
while :; do
	cmake --build "$DIR" -j "$JOBS" --target llama --clean-first >/dev/null
done
