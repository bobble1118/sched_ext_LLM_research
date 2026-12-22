#!/usr/bin/env python3
"""Flatten every results/exp*/raw/*.json into one CSV + ITL samples for plots."""
import json, glob, os, sys, csv

base = sys.argv[1]
out_csv, out_itl = sys.argv[2], sys.argv[3]
SKIP = ("smoke", "failed", "vm_", "host_")
rows, itl = [], {}
for d in sorted(glob.glob(f"{base}/exp*/")):
    ds = os.path.basename(d.rstrip("/"))
    if any(s in ds for s in SKIP):
        continue
    meta = json.load(open(f"{d}/meta.json")) if os.path.exists(f"{d}/meta.json") else {}
    a = meta.get("args", {})
    for f in sorted(glob.glob(f"{d}/raw/*.json")):
        r = json.load(open(f))
        s = r["client"]["summary"]; w = s["wall_s"]
        tot = (r.get("llm_proc") or {}).get("total", {})
        scx = r.get("scx") or {}; c = scx.get("counters") or {}
        wt = scx.get("wait") or {}
        pl = r.get("placement") or {}
        sysm = r.get("system") or {}
        g = r.get("gpu") or {}
        row = dict(
            dataset=ds, scenario=r["scenario"], scheduler=r["scheduler"], rep=r.get("rep"),
            ncpus=len(a.get("cpus") or []) or None, threads=a.get("threads"), omp_spin=a.get("omp_spin"),
            ngl=a.get("ngl"), bg=r.get("background"), concurrency=r.get("concurrency"),
            requests=s["requests"], errors=s["errors"], wall_s=w,
            tok_s=s["throughput_tok_s"],
            ttft50=s["ttft_s"]["p50"]*1e3, ttft95=s["ttft_s"]["p95"]*1e3, ttft99=s["ttft_s"]["p99"]*1e3,
            itl_mean=s["itl_s"]["mean"]*1e3, itl50=s["itl_s"]["p50"]*1e3, itl95=s["itl_s"]["p95"]*1e3,
            itl99=s["itl_s"]["p99"]*1e3, itl_max=s["itl_s"]["max"]*1e3,
            e2e50=s["e2e_s"]["p50"], e2e95=s["e2e_s"]["p95"], e2e99=s["e2e_s"]["p99"],
            bg_cpus=(r.get("bg_cpu_s") or 0)/w,
            llm_cpus=tot.get("run_ns", 0)/1e9/w, llm_wait_ms_per_s=tot.get("wait_ns", 0)/1e6/w,
            vol_cs_s=tot.get("vol_cs", 0)/w, invol_cs_s=tot.get("invol_cs", 0)/w,
            mig_s=tot.get("migrations", 0)/w,
            sys_ctx_s=sysm.get("ctx_switches_per_s"), sys_util=sysm.get("cpu_util_pct"),
            gpu_util=g.get("gpu_util_mean_pct"),
            running=pl.get("running_mean"), cpu_stacked=pl.get("cpu_stacked_mean", pl.get("stacked_mean")),
            smt_shared=pl.get("smt_shared_mean"),
            scx_lag_ms=(scx.get("bg_lag_ns") or 0)/1e6 if scx else None,
            scx_spread=scx.get("spread"), scx_gang_bg_ms=(scx.get("gang_bg_ns") or 0)/1e6 if scx else None,
            wait_llm_avg_us=(wt.get("llm") or {}).get("avg_ns", 0)/1e3 if wt else None,
            wait_llm_p99_us=(wt.get("llm") or {}).get("p99_ns", 0)/1e3 if wt else None,
            wait_bg_avg_us=(wt.get("bg") or {}).get("avg_ns", 0)/1e3 if wt else None,
            wait_bg_p99_us=(wt.get("bg") or {}).get("p99_ns", 0)/1e3 if wt else None,
        )
        for k, v in c.items():
            row["c_" + k + "_s"] = v / w
        rows.append(row)
        # ITL samples (ms) for distribution plots
        key = f"{ds}|{r['scenario']}|{r['scheduler']}"
        lst = itl.setdefault(key, [])
        for q in r["client"].get("requests", []):
            tt = q.get("token_times") or []
            lst += [round((b - a_) * 1e3, 3) for a_, b in zip(tt, tt[1:])]
        if wt:
            itl.setdefault("waithist|" + key, []).append(
                {k: (wt.get(k) or {}).get("log2_hist") for k in ("llm", "bg")})

keys = sorted({k for r in rows for k in r}, key=lambda k: (k.startswith("c_"), k))
first = ["dataset", "scenario", "scheduler", "rep"]
keys = first + [k for k in keys if k not in first]
with open(out_csv, "w", newline="") as fh:
    wr = csv.DictWriter(fh, fieldnames=keys); wr.writeheader(); wr.writerows(rows)
json.dump(itl, open(out_itl, "w"))
print(len(rows), "rows", len(itl), "itl keys")
