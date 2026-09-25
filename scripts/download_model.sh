#!/usr/bin/env bash
# Fetch the benchmark model into models/.
#
#   scripts/download_model.sh              # Qwen2.5-0.5B-Instruct Q4_K_M (~400 MB)
#   scripts/download_model.sh --synthetic  # same shapes, random weights, offline
#   scripts/download_model.sh --tiny       # ~10M-param synthetic model (emulators)
#
# Qwen2.5-0.5B-Instruct was chosen as the lightest mainstream instruct model
# with an official GGUF release: it loads in about a second, runs on any CPU,
# and still exercises the full llama.cpp pipeline (tokenizer, KV cache,
# multi-slot batching, threaded matmuls).
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
MODELS=$ROOT/models
LLAMA=$ROOT/third_party/llama.cpp
PY=$ROOT/.venv/bin/python
[ -x "$PY" ] || PY=python3
mkdir -p "$MODELS"

synthetic() {
	local preset=$1 name=$2
	"$PY" "$ROOT/scripts/make_synthetic_model.py" --preset "$preset" \
		--out "$MODELS/$name-f16.gguf" --gguf-py "$LLAMA/gguf-py"
	"$LLAMA/build/bin/llama-quantize" "$MODELS/$name-f16.gguf" \
		"$MODELS/$name-q4_k_m.gguf" Q4_K_M
	rm -f "$MODELS/$name-f16.gguf"
	echo "model: $MODELS/$name-q4_k_m.gguf"
}

case ${1:-} in
--synthetic) synthetic qwen2.5-0.5b synthetic-qwen2.5-0.5b ;;
--tiny) synthetic tiny synthetic-tiny ;;
"")
	URL=https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf
	OUT=$MODELS/qwen2.5-0.5b-instruct-q4_k_m.gguf
	if [ ! -f "$OUT" ]; then
		curl -L --fail -o "$OUT.part" "$URL" || { rm -f "$OUT.part";
			echo "download failed; try --synthetic" >&2; exit 1; }
		mv "$OUT.part" "$OUT"
	fi
	echo "model: $OUT"
	;;
*) echo "usage: $0 [--synthetic|--tiny]" >&2; exit 1 ;;
esac
