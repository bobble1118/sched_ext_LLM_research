#!/usr/bin/env python3
"""Aggregate a run_matrix.py result directory into a report.

  python3 bench/analyze.py results/run1 [--baseline eevdf]

Writes <dir>/report.md, <dir>/summary.csv and figures into <dir>/fig/.

Statistics
  * Per repetition, each metric is computed from that repetition's requests
    (e.g. the P99 of all its inter-token latencies). Across repetitions we
    report mean and a 95% t-interval, so the repetition is the unit of
    replication.
  * Against the baseline scheduler we additionally report a Mann-Whitney U
    test on the pooled per-request end-to-end latencies and per-token ITLs,
    and a bootstrap 95% CI of the P99 ratio (scheduler / baseline).
"""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy import stats

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

# (key, label, scale, lower_is_better)
METRICS = [
    ("tput", "throughput tok/s", 1, False),
    ("ttft_p50", "TTFT p50 ms", 1e3, True),
    ("ttft_p99", "TTFT p99 ms", 1e3, True),
    ("itl_p50", "ITL p50 ms", 1e3, True),
    ("itl_p95", "ITL p95 ms", 1e3, True),
    ("itl_p99", "ITL p99 ms", 1e3, True),
    ("e2e_p50", "E2E p50 ms", 1e3, True),
    ("e2e_p99", "E2E p99 ms", 1e3, True),
    ("llm_wait_per_slice_us", "LLM wait/slice us", 1e-3, True),
    ("llm_migr_per_s", "LLM migrations/s", 1, True),
    ("llm_invol_cs_per_s", "LLM invol. cs/s", 1, True),
    ("sys_cs_per_s", "system cs/s", 1, True),
    ("cpu_util", "CPU util %", 1, None),
    ("bg_cpus", "BG CPUs used", 1, False),
    ("llm_stacked", "LLM threads stacked on a core", 1, True),
    ("llm_cpu_stacked", "  of which queued on one CPU", 1, True),
    ("llm_smt_shared", "  of which on SMT siblings", 1, True),
]


def rep_metrics(r):
    s = r["client"]["summary"]
    wall = s["wall_s"]
    p = r["llm_proc"]["total"]
    m = {
        "tput": s["throughput_tok_s"],
        "ttft_p50": s["ttft_s"]["p50"], "ttft_p99": s["ttft_s"]["p99"],
        "itl_p50": s["itl_s"]["p50"], "itl_p95": s["itl_s"]["p95"],
        "itl_p99": s["itl_s"]["p99"],
        "e2e_p50": s["e2e_s"]["p50"], "e2e_p99": s["e2e_s"]["p99"],
        "llm_wait_per_slice_us": p["avg_wait_per_slice_ns"],
        "llm_migr_per_s": p["migrations"] / wall,
        "llm_invol_cs_per_s": p["invol_cs"] / wall,
        "sys_cs_per_s": r["system"]["ctx_switches_per_s"],
        "cpu_util": r["system"]["cpu_util_pct"],
        "bg_cpus": r["bg_cpu_s"] / wall if "bg_cpu_s" in r else None,
        "llm_stacked": (r.get("placement") or {}).get("stacked_mean"),
        "llm_cpu_stacked": (r.get("placement") or {}).get("cpu_stacked_mean"),
        "llm_smt_shared": (r.get("placement") or {}).get("smt_shared_mean"),
    }
    return m


def mean_ci(xs):
    xs = np.array([x for x in xs if x is not None], dtype=float)
    if len(xs) == 0:
        return None, None
    if len(xs) == 1:
        return xs[0], None
    half = stats.t.ppf(0.975, len(xs) - 1) * xs.std(ddof=1) / np.sqrt(len(xs))
    return xs.mean(), half


def boot_p99_ratio(a, b, n=2000, seed=0):
    """Bootstrap 95% CI of p99(a)/p99(b)."""
    rng = np.random.default_rng(seed)
    a, b = np.asarray(a), np.asarray(b)
    ra = np.percentile(rng.choice(a, (n, len(a))), 99, axis=1)
    rb = np.percentile(rng.choice(b, (n, len(b))), 99, axis=1)
    ratio = ra / rb
    return (np.percentile(a, 99) / np.percentile(b, 99),
            np.percentile(ratio, 2.5), np.percentile(ratio, 97.5))


def pooled(runs, what):
    out = []
    for r in runs:
        for q in r["client"]["requests"]:
            if not q["ok"]:
                continue
            if what == "itl":
                out.extend(q["itl"])
            else:
                out.append(q[what])
    return out


def fmt(v, scale):
    if v is None:
        return "n/a"
    v = v * scale
    return f"{v:.1f}" if abs(v) >= 10 else f"{v:.2f}"


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dir")
    ap.add_argument("--baseline", default="eevdf")
    args = ap.parse_args()
    d = Path(args.dir)
    (d / "fig").mkdir(exist_ok=True)
    meta = json.loads((d / "meta.json").read_text())

    cells = defaultdict(list)            # (scenario, sched) -> [run]
    for f in sorted((d / "raw").glob("*.json")):
        r = json.loads(f.read_text())
        cells[(r["scenario"], r["scheduler"])].append(r)
    scenarios = [s for s in meta["args"]["scenarios"] if any(k[0] == s for k in cells)]
    scheds = [s for s in meta["args"]["schedulers"] if any(k[1] == s for k in cells)]

    lines = [f"# Results: {d.name}", "",
             f"- kernel `{meta['kernel']}`, CPU `{meta['cpu_model']}` x{meta['nproc']}",
             f"- model `{Path(meta['args']['model']).name}`, llama.cpp "
             f"`{next((l for l in (meta['llama_server_version'] or '').splitlines() if l.startswith('version')), '?')}`",
             f"- threads={meta['args']['threads']} parallel={meta['args']['parallel']} "
             f"prompt={meta['args']['prompt_tokens']} gen={meta['args']['max_tokens']} "
             f"reps={meta['args']['reps']} bg={meta['args']['bg']} "
             f"cpus={meta['args'].get('cpus', 'all')}",
             f"- GPU: {meta['gpu'] or 'none'}", "",
             "Values are mean ± 95% CI over repetitions. ITL = inter-token "
             "latency, E2E = end-to-end request latency.", ""]
    rows = []

    for sc in scenarios:
        lines += [f"## Scenario `{sc}`", ""]
        present = [s for s in scheds if (sc, s) in cells]
        hdr = "| metric | " + " | ".join(present) + " |"
        lines += [hdr, "|" + "---|" * (len(present) + 1)]
        per = {s: [rep_metrics(r) for r in cells[(sc, s)]] for s in present}
        for key, label, scale, _ in METRICS:
            vals = []
            for s in present:
                m, h = mean_ci([x[key] for x in per[s]])
                if m is None:
                    vals.append("n/a")
                else:
                    vals.append(fmt(m, scale) + ("" if h is None else f" ± {fmt(h, scale)}"))
                rows.append({"scenario": sc, "scheduler": s, "metric": key,
                             "mean": m, "ci95": h, "n": len(per[s])})
            if any(v != "n/a" for v in vals):
                lines.append(f"| {label} | " + " | ".join(vals) + " |")
        lines.append("")

        # scx_llm's own view: runnable->running delay per class
        scx_rows = []
        for s in present:
            w = [r["scx"]["wait"] for r in cells[(sc, s)] if r.get("scx")]
            if w:
                llm99 = np.mean([x["llm"]["p99_ns"] for x in w]) / 1e3
                bg99 = np.mean([x["bg"]["p99_ns"] for x in w]) / 1e3
                llm_cpu = np.mean([x["llm"]["run_ns"] for x in w]) / 1e9
                bg_cpu = np.mean([x["bg"]["run_ns"] for x in w]) / 1e9
                scx_rows.append(f"| {s} | {llm99:.0f} | {bg99:.0f} | "
                                f"{llm_cpu:.1f} | {bg_cpu:.1f} |")
        if scx_rows:
            lines += ["sched_ext view (from scx_llm, bucket upper bounds):", "",
                      "| scheduler | LLM wait p99 us | BG wait p99 us | "
                      "LLM CPU s | BG CPU s |", "|---|---|---|---|---|",
                      *scx_rows, ""]

        # comparisons against the baseline
        if (sc, args.baseline) in cells:
            base = cells[(sc, args.baseline)]
            b_itl, b_e2e = pooled(base, "itl"), pooled(base, "e2e")
            lines += [f"Against `{args.baseline}` (pooled requests; tokens of one "
                      "request are not independent, so treat p-values as descriptive "
                      "and rely on the per-repetition CIs above):", "",
                      "| scheduler | ITL p99 ratio [95% CI] | ITL MWU p | "
                      "E2E p99 ratio [95% CI] | E2E MWU p |",
                      "|---|---|---|---|---|"]
            for s in present:
                if s == args.baseline:
                    continue
                itl, e2e = pooled(cells[(sc, s)], "itl"), pooled(cells[(sc, s)], "e2e")
                if len(itl) < 2 or len(e2e) < 2:
                    continue
                ri = boot_p99_ratio(itl, b_itl)
                re_ = boot_p99_ratio(e2e, b_e2e)
                pi = stats.mannwhitneyu(itl, b_itl).pvalue
                pe = stats.mannwhitneyu(e2e, b_e2e).pvalue
                lines.append(f"| {s} | {ri[0]:.2f} [{ri[1]:.2f}, {ri[2]:.2f}] | "
                             f"{pi:.2g} | {re_[0]:.2f} [{re_[1]:.2f}, {re_[2]:.2f}] | "
                             f"{pe:.2g} |")
            lines.append("")

        # ITL CDF
        fig, ax = plt.subplots(figsize=(6, 4))
        for s in present:
            x = np.sort(np.array(pooled(cells[(sc, s)], "itl")) * 1e3)
            if len(x):
                ax.plot(x, np.arange(1, len(x) + 1) / len(x), label=s)
        ax.set_xscale("log")
        ax.set_xlabel("inter-token latency (ms)")
        ax.set_ylabel("CDF")
        ax.set_title(f"ITL CDF - {sc}")
        ax.grid(True, which="both", alpha=0.3)
        ax.legend()
        fig.tight_layout()
        fig.savefig(d / "fig" / f"itl_cdf_{sc}.png", dpi=120)
        plt.close(fig)
        lines += [f"![ITL CDF {sc}](fig/itl_cdf_{sc}.png)", ""]

    # P99 bar chart across scenarios
    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    width = 0.8 / max(len(scheds), 1)
    for ax, (key, label) in zip(axes, [("ttft_p99", "TTFT p99 (ms)"),
                                        ("itl_p99", "ITL p99 (ms)"),
                                        ("tput", "throughput (tok/s)")]):
        for i, s in enumerate(scheds):
            ms, hs = [], []
            for sc in scenarios:
                m, h = mean_ci([rep_metrics(r)[key] for r in cells.get((sc, s), [])])
                scale = 1 if key == "tput" else 1e3
                ms.append((m or 0) * scale)
                hs.append((h or 0) * scale)
            ax.bar(np.arange(len(scenarios)) + i * width, ms, width, yerr=hs,
                   label=s, capsize=2)
        ax.set_xticks(np.arange(len(scenarios)) + width * (len(scheds) - 1) / 2)
        ax.set_xticklabels(scenarios)
        ax.set_title(label)
        if key != "tput":
            ax.set_yscale("log")
    axes[0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(d / "fig" / "summary.png", dpi=120)
    plt.close(fig)
    lines += ["## Overview", "", "![summary](fig/summary.png)", ""]

    # thread-level characterisation of the LLM process under the baseline
    lines += ["## Thread-level characterisation (baseline)", "",
              "Top threads of llama-server by CPU time, summed over repetitions.", ""]
    for sc in scenarios:
        runs = cells.get((sc, args.baseline), [])
        if not runs:
            continue
        agg = defaultdict(lambda: defaultdict(float))
        for r in runs:
            ts = sorted(r["llm_proc"]["threads"].values(), key=lambda t: -t["run_ns"])
            for rank, t in enumerate(ts):   # threads are matched by CPU-time rank
                a = agg[rank]
                a["comm"] = t["comm"]
                for k in ("run_ns", "wait_ns", "timeslices", "migrations",
                          "vol_cs", "invol_cs"):
                    a[k] += t[k]
        lines += [f"`{sc}`:", "", "| rank | comm | CPU s | wait s | wait/slice us | "
                  "migrations | vol cs | invol cs |", "|---|---|---|---|---|---|---|---|"]
        for rank in sorted(agg)[:8]:
            a = agg[rank]
            wps = a["wait_ns"] / a["timeslices"] / 1e3 if a["timeslices"] else 0
            lines.append(f"| {rank} | {a['comm']} | {a['run_ns'] / 1e9:.1f} | "
                         f"{a['wait_ns'] / 1e9:.1f} | {wps:.0f} | {int(a['migrations'])} | "
                         f"{int(a['vol_cs'])} | {int(a['invol_cs'])} |")
        lines.append("")

    (d / "report.md").write_text("\n".join(lines))
    with open(d / "summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["scenario", "scheduler", "metric",
                                          "mean", "ci95", "n"])
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {d / 'report.md'}")


if __name__ == "__main__":
    main()
