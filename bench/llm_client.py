#!/usr/bin/env python3
"""Load generator for llama-server that measures LLM-side latency.

Per request it records the time to first token (TTFT), every inter-token
latency (ITL), the end-to-end latency and the server's own timings. Requests
are streamed (SSE) from llama-server's native /completion endpoint.

Two arrival models:
  closed loop  (default) C clients, each sends its next request as soon as
               the previous one finished.
  open loop    (--rate R) Poisson arrivals at R requests/s, independent of
               completions. Latency is measured from the *scheduled* arrival
               time, so queueing delay is not hidden (no coordinated omission).

Prompts are random token-id sequences of a fixed length so that prefill work
is identical across runs and models; `ignore_eos` fixes the output length.

Usage as a script:
  python3 bench/llm_client.py --url http://127.0.0.1:8080 -c 4 -n 32
"""
import argparse
import http.client
import json
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse


def percentile(values, pct):
    if not values:
        return None
    s = sorted(values)
    k = (len(s) - 1) * pct / 100.0
    lo = int(k)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def dist(values):
    return {"n": len(values),
            "mean": sum(values) / len(values) if values else None,
            "p50": percentile(values, 50), "p95": percentile(values, 95),
            "p99": percentile(values, 99),
            "max": max(values) if values else None}


def make_prompt(rng, n_tokens, vocab_lo=1000, vocab_hi=20000):
    return [rng.randrange(vocab_lo, vocab_hi) for _ in range(n_tokens)]


def one_request(url, prompt, max_tokens, t_sched, timeout=600):
    """Send one streaming completion. Times are relative to @t_sched."""
    u = urlparse(url)
    body = json.dumps({
        "prompt": prompt, "n_predict": max_tokens, "stream": True,
        "ignore_eos": True, "cache_prompt": False, "temperature": 0.0,
        "seed": 0, "return_tokens": True,
    })
    rec = {"t_sched": t_sched, "ok": False, "token_times": [], "n_gen": 0}
    conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=timeout)
    try:
        t_send = time.monotonic()
        rec["queue_delay"] = t_send - t_sched
        conn.request("POST", "/completion", body,
                     {"Content-Type": "application/json"})
        resp = conn.getresponse()
        if resp.status != 200:
            rec["error"] = f"HTTP {resp.status}: {resp.read()[:200]!r}"
            return rec
        while True:
            line = resp.readline()
            if not line:
                break
            if not line.startswith(b"data: "):
                continue
            now = time.monotonic()
            ev = json.loads(line[6:])
            if ev.get("stop"):
                rec["timings"] = ev.get("timings")
                break
            n = len(ev.get("tokens") or []) or 1
            rec["token_times"].extend([now - t_sched] * n)
            rec["n_gen"] += n
        t_end = time.monotonic()
        rec["e2e"] = t_end - t_sched
        tt = rec["token_times"]
        if tt:
            rec["ttft"] = tt[0]
            rec["itl"] = [b - a for a, b in zip(tt, tt[1:]) if b > a]
            if len(tt) > 1:
                rec["decode_tps"] = (len(tt) - 1) / (tt[-1] - tt[0])
        rec["ok"] = rec["n_gen"] > 0
    except (OSError, http.client.HTTPException, json.JSONDecodeError) as e:
        rec["error"] = repr(e)
    finally:
        conn.close()
    return rec


def run_load(url, n_requests, concurrency=1, rate=None, prompt_tokens=128,
             max_tokens=64, seed=0):
    """Run a workload and return {"summary": ..., "requests": [...]}."""
    rng = random.Random(seed)
    prompts = [make_prompt(rng, prompt_tokens) for _ in range(n_requests)]
    results = [None] * n_requests
    t0 = time.monotonic()

    if rate:
        # open loop: pre-computed Poisson arrival schedule
        arrivals, t = [], 0.0
        for _ in range(n_requests):
            t += rng.expovariate(rate)
            arrivals.append(t)
        workers = max(concurrency, 64)

        def task(i):
            delay = t0 + arrivals[i] - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            results[i] = one_request(url, prompts[i], max_tokens, t0 + arrivals[i])

        with ThreadPoolExecutor(workers) as ex:
            list(ex.map(task, range(n_requests)))
    else:
        nxt = iter(range(n_requests))
        lock = threading.Lock()

        def client():
            while True:
                with lock:
                    i = next(nxt, None)
                if i is None:
                    return
                results[i] = one_request(url, prompts[i], max_tokens,
                                         time.monotonic())

        threads = [threading.Thread(target=client) for _ in range(concurrency)]
        for th in threads:
            th.start()
        for th in threads:
            th.join()

    wall = time.monotonic() - t0
    ok = [r for r in results if r["ok"]]
    # store absolute offsets from run start for timeline plots
    for r in results:
        r["t_start"] = r["t_sched"] - t0
        del r["t_sched"]
    itl = [x for r in ok for x in r["itl"]]
    gen = sum(r["n_gen"] for r in ok)
    summary = {
        "requests": n_requests, "ok": len(ok),
        "errors": n_requests - len(ok),
        "concurrency": concurrency, "rate": rate,
        "prompt_tokens": prompt_tokens, "max_tokens": max_tokens,
        "wall_s": wall,
        "throughput_tok_s": gen / wall if wall else None,
        "ttft_s": dist([r["ttft"] for r in ok]),
        "itl_s": dist(itl),
        "e2e_s": dist([r["e2e"] for r in ok]),
        "decode_tps": dist([r["decode_tps"] for r in ok if "decode_tps" in r]),
    }
    return {"summary": summary, "requests": results}


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://127.0.0.1:8080")
    ap.add_argument("-n", "--requests", type=int, default=16)
    ap.add_argument("-c", "--concurrency", type=int, default=1)
    ap.add_argument("--rate", type=float, default=None,
                    help="open-loop Poisson arrival rate (req/s)")
    ap.add_argument("--prompt-tokens", type=int, default=128)
    ap.add_argument("--max-tokens", type=int, default=64)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("-o", "--out", help="write full results as JSON")
    args = ap.parse_args()

    res = run_load(args.url, args.requests, args.concurrency, args.rate,
                   args.prompt_tokens, args.max_tokens, args.seed)
    s = res["summary"]
    ms = lambda d, k: f"{d[k] * 1000:8.1f}" if d[k] is not None else "     n/a"
    print(f"ok={s['ok']}/{s['requests']} wall={s['wall_s']:.2f}s "
          f"throughput={s['throughput_tok_s']:.1f} tok/s")
    for name in ("ttft_s", "itl_s", "e2e_s"):
        d = s[name]
        print(f"  {name[:-2]:5s} ms  p50={ms(d, 'p50')} p95={ms(d, 'p95')} "
              f"p99={ms(d, 'p99')} max={ms(d, 'max')}")
    if args.out:
        with open(args.out, "w") as f:
            json.dump(res, f, indent=1)


if __name__ == "__main__":
    main()
