#!/usr/bin/env python3
"""Per-cell medians/ranges + ITL quantile curves -> build/chartdata.json (shared by figures and slides)."""
import gzip, json, os
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
df = pd.read_csv(f"{HERE}/data/allruns.csv")
df["starve_s"] = df.get("c_starve_guard_s")
df["spread_s"] = df.get("c_spread_s")

agg = {"tok_s": ["median", "min", "max"]}
med = ["itl50", "itl95", "itl99", "ttft50", "ttft99", "e2e50", "e2e99", "bg_cpus", "llm_cpus", "mig_s", "vol_cs_s",
       "smt_shared", "cpu_stacked", "starve_s", "spread_s", "gpu_util", "wait_llm_avg_us", "wait_bg_avg_us",
       "c_preempt_local_s", "c_preempt_remote_s", "c_keep_local_s", "c_direct_idle_s", "c_migrate_llm_s"]
g = df.groupby(["dataset", "scenario", "scheduler"])
cells = {}
for k, sub in g:
    d = {"n": int(len(sub)), "t": float(sub.tok_s.median()), "lo": float(sub.tok_s.min()), "hi": float(sub.tok_s.max())}
    for c in med:
        if c in sub and sub[c].notna().any():
            d[c] = float(sub[c].median())
    cells["|".join(k)] = d

# ITL quantile curves (ms) for CDF plots
itl = json.load(gzip.open(f"{HERE}/data/allitl.json.gz", "rt"))
qs = np.concatenate([np.linspace(0, 0.9, 46), np.linspace(0.9, 0.99, 30)[1:], np.linspace(0.99, 1.0, 21)[1:]])
cdf = {}
for k, v in itl.items():
    if k.startswith("waithist") or not k.startswith(("exp9_", "exp6_gpu", "exp2_stress")):
        continue
    a = np.asarray(v, float)
    if len(a) < 20:
        continue
    cdf[k] = {"q": qs.round(4).tolist(), "ms": np.quantile(a, qs).round(3).tolist(), "n": int(len(a))}

os.makedirs(f"{HERE}/build", exist_ok=True)
json.dump({"cells": cells, "cdf": cdf}, open(f"{HERE}/build/chartdata.json", "w"), indent=0)
print(len(cells), "cells", len(cdf), "cdf curves")
