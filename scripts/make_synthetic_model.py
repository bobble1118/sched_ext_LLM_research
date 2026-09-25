#!/usr/bin/env python3
"""Write a random-weight GGUF model with the exact shapes of a real model.

A scheduling study only depends on the *compute pattern* of inference
(matrix shapes, thread count, synchronisation), not on the quality of the
generated text. When the real weights cannot be downloaded (offline
machines, CI, restricted networks), this produces a drop-in replacement:
same architecture, same tensor shapes, same FLOPs per token, gibberish
output.

Use `ignore_eos` in the benchmark so that every request generates the same
number of tokens regardless of what the random model samples.

Requires the gguf package that ships with llama.cpp (llama.cpp/gguf-py) and
numpy.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

PRESETS = {
    # Qwen2.5-0.5B-Instruct (config.json of the released model)
    "qwen2.5-0.5b": dict(n_embd=896, n_layer=24, n_head=14, n_head_kv=2,
                         n_ff=4864, n_vocab=151936, rope_base=1e6,
                         ctx=32768, rms_eps=1e-6),
    # ~10M parameters: useful under emulation (QEMU TCG) and for quick tests
    "tiny": dict(n_embd=256, n_layer=4, n_head=4, n_head_kv=2, n_ff=768,
                 n_vocab=32000, rope_base=1e6, ctx=4096, rms_eps=1e-6),
}


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--preset", choices=PRESETS, default="qwen2.5-0.5b")
    ap.add_argument("--out", required=True, help="output .gguf (F16)")
    ap.add_argument("--gguf-py", default=None,
                    help="path to llama.cpp/gguf-py if gguf is not installed")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    if args.gguf_py:
        sys.path.insert(0, args.gguf_py)
    import gguf

    cfg = PRESETS[args.preset]
    rng = np.random.default_rng(args.seed)
    n_embd, n_ff, n_vocab = cfg["n_embd"], cfg["n_ff"], cfg["n_vocab"]
    head_dim = n_embd // cfg["n_head"]
    n_embd_kv = head_dim * cfg["n_head_kv"]

    w = gguf.GGUFWriter(args.out, "qwen2")
    w.add_name(f"synthetic-{args.preset}")
    w.add_block_count(cfg["n_layer"])
    w.add_context_length(cfg["ctx"])
    w.add_embedding_length(n_embd)
    w.add_feed_forward_length(n_ff)
    w.add_head_count(cfg["n_head"])
    w.add_head_count_kv(cfg["n_head_kv"])
    w.add_rope_freq_base(cfg["rope_base"])
    w.add_layer_norm_rms_eps(cfg["rms_eps"])
    w.add_file_type(gguf.LlamaFileType.MOSTLY_F16)

    # SentencePiece-style vocab: <unk>,<s>,</s>, 256 byte-fallback tokens,
    # then filler tokens so that the vocab (and the output layer) has the
    # size of the real model.
    tokens = [b"<unk>", b"<s>", b"</s>"]
    types = [gguf.TokenType.UNKNOWN, gguf.TokenType.CONTROL, gguf.TokenType.CONTROL]
    tokens += [f"<0x{i:02X}>".encode() for i in range(256)]
    types += [gguf.TokenType.BYTE] * 256
    n_fill = n_vocab - len(tokens)
    tokens += [f"▁t{i}".encode() for i in range(n_fill)]
    types += [gguf.TokenType.NORMAL] * n_fill
    w.add_tokenizer_model("llama")
    w.add_token_list(tokens)
    w.add_token_scores([0.0] * 259 + [-float(i) for i in range(n_fill)])
    w.add_token_types(types)
    w.add_unk_token_id(0)
    w.add_bos_token_id(1)
    w.add_eos_token_id(2)
    w.add_add_bos_token(False)

    def rand(*shape):
        return (rng.standard_normal(shape, dtype=np.float32) * 0.02).astype(np.float16)

    def ones(n):
        return np.ones(n, dtype=np.float32)

    # numpy shape is (rows, cols) = (out_features, in_features)
    w.add_tensor("token_embd.weight", rand(n_vocab, n_embd))
    w.add_tensor("output_norm.weight", ones(n_embd))
    for i in range(cfg["n_layer"]):
        p = f"blk.{i}."
        w.add_tensor(p + "attn_norm.weight", ones(n_embd))
        w.add_tensor(p + "attn_q.weight", rand(n_embd, n_embd))
        w.add_tensor(p + "attn_q.bias", np.zeros(n_embd, dtype=np.float32))
        w.add_tensor(p + "attn_k.weight", rand(n_embd_kv, n_embd))
        w.add_tensor(p + "attn_k.bias", np.zeros(n_embd_kv, dtype=np.float32))
        w.add_tensor(p + "attn_v.weight", rand(n_embd_kv, n_embd))
        w.add_tensor(p + "attn_v.bias", np.zeros(n_embd_kv, dtype=np.float32))
        w.add_tensor(p + "attn_output.weight", rand(n_embd, n_embd))
        w.add_tensor(p + "ffn_norm.weight", ones(n_embd))
        w.add_tensor(p + "ffn_gate.weight", rand(n_ff, n_embd))
        w.add_tensor(p + "ffn_up.weight", rand(n_ff, n_embd))
        w.add_tensor(p + "ffn_down.weight", rand(n_embd, n_ff))
    # like the real Qwen2.5-0.5B, the output layer is tied to token_embd

    w.write_header_to_file()
    w.write_kv_data_to_file()
    w.write_tensors_to_file()
    w.close()
    print(f"wrote {args.out} ({Path(args.out).stat().st_size / 2**20:.0f} MiB)")


if __name__ == "__main__":
    main()
