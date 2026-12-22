#!/usr/bin/env python3
"""All report/slide figures from build/chartdata.json.  usage: make_figures.py [en|zh ...]"""
import json, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(f"{HERE}/build/chartdata.json"))
C, CDF = D["cells"], D["cdf"]

INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
COL = {
    "eevdf": "#8c8c8c", "eevdf_nice": "#6a4ce2", "eevdf_rt": "#f47230", "scx_fifo": "#ee7fac",
    "scx_prio": "#00b894", "scx_llm": "#257de0", "scx_llm_noloc": "#9dc8f7", "scx_llm_nopreempt": "#0e3d7e",
    "scx_llm_gang10": "#6cc27a", "scx_llm_gang18": "#008a17", "scx_llm_spread": "#f2a600",
    "scx_llm_gang18_spread": "#8a6a00", "scx_llm_lag5": "#9dc8f7", "scx_llm_lag80": "#0f4a96",
    "scx_llm_sticky": "#519ced", "scx_llm_core": "#519ced",
}
NAMES = {
    "en": {"eevdf": "EEVDF", "eevdf_nice": "EEVDF nice −10", "eevdf_rt": "SCHED_RR", "scx_fifo": "scx_fifo",
           "scx_prio": "scx_prio", "scx_llm": "scx_llm", "scx_llm_noloc": "scx_llm −L", "scx_llm_nopreempt": "scx_llm −P",
           "scx_llm_gang10": "gang 10%", "scx_llm_gang18": "gang 18%", "scx_llm_spread": "scx_llm −R",
           "scx_llm_gang18_spread": "gang 18% −R", "scx_llm_lag5": "lag 5 ms", "scx_llm_lag80": "lag 80 ms"},
    "zh": {"eevdf": "EEVDF", "eevdf_nice": "EEVDF nice −10", "eevdf_rt": "SCHED_RR", "scx_fifo": "scx_fifo",
           "scx_prio": "scx_prio", "scx_llm": "scx_llm", "scx_llm_noloc": "scx_llm −L", "scx_llm_nopreempt": "scx_llm −P",
           "scx_llm_gang10": "gang 10%", "scx_llm_gang18": "gang 18%", "scx_llm_spread": "scx_llm −R",
           "scx_llm_gang18_spread": "gang 18% −R", "scx_llm_lag5": "lag 5 ms", "scx_llm_lag80": "lag 80 ms"},
}
T = {  # every other string, per language
    "en": dict(sleep="Sleeping workers (GOMP_SPINCOUNT=1)", spin="Spinning workers (GOMP_SPINCOUNT=300000)",
               sleep_s="sleeping", spin_s="spinning", toks="Throughput (tok/s)", toks_log="Throughput (tok/s, log)",
               itl99="ITL P99 (ms, log)", bgcpu="CPUs obtained by background load", single="single", multi="multi",
               intf="interference", intfm="interference_multi", rel="Throughput vs. EEVDF (%)",
               mig="LLM migrations / s (log)", collapse="5 / 12 requests (collapse cells)",
               cdf="Fraction of inter-token gaps", itl_ms="Inter-token latency (ms, log)", rr_q="RR quantum 100 ms",
               volcs="Voluntary context switches / s (log)", spincount="GOMP_SPINCOUNT (log)",
               hybrid="libgomp default on hybrid x86\n(i9-14900K): 1 → workers sleep",
               nonhyb="libgomp default on non-hybrid\n(Ryzen 7 7700): 300000 → workers spin",
               pareto_t1="Interference, 1 client", pareto_t2="Interference, 4 clients", frontier="Pareto frontier",
               lag="bg_lag (ms, log)", starve="starve_guard events / s", gangd="gang 18% vs. per-task aging (scx_llm), Δ throughput",
               smt_sh="LLM threads sharing a core with another LLM thread", smt_t="SMT placement, no background",
               gpu_t="GPU offload (-ngl 99), sleeping workers", exp7="exp7 (2026-12-05)", exp9="exp9 (2026-12-06)",
               repro="tok/s, exp9 (2026-12-06)", repro_x="tok/s, earlier run of the same cell", within="±5%",
               ab_t1="Throughput", ab_t2="Background CPUs", ab_t3="LLM migrations / s (log)",
               g_sp7="spinning, 7 cores, 1 client", g_sp7m="spinning, 7 cores, 4 clients",
               g_sl7="sleeping, 7 cores, 1 client", g_sl7m="sleeping, 7 cores, 4 clients",
               g_smt_sp="SMT-full, spinning", g_smt_sl="SMT-full, sleeping", g_gpu="GPU offload, 1 client",
               g_gpum="GPU offload, 4 clients", llm_sat="LLM saturates every CPU", bg_spare="background has spare CPUs",
               smt_full="SMT-full interference (14 logical CPUs, 7 LLM threads)",
               ),
    "zh": dict(sleep="睡眠型 worker（GOMP_SPINCOUNT=1）", spin="自旋型 worker（GOMP_SPINCOUNT=300000）",
               sleep_s="睡眠型", spin_s="自旋型", toks="吞吐量（tok/s）", toks_log="吞吐量（tok/s，對數）",
               itl99="ITL P99（ms，對數）", bgcpu="背景負載取得的 CPU 數", single="單一請求", multi="多請求",
               intf="干擾＋單一請求", intfm="干擾＋多請求", rel="相對 EEVDF 的吞吐量（%）",
               mig="LLM 執行緒遷移次數／秒（對數）", collapse="5／12 個請求（collapse 格）",
               cdf="token 間隔的累積比例", itl_ms="token 間隔延遲 ITL（ms，對數）", rr_q="RR 時間片 100 ms",
               volcs="自願 context switch／秒（對數）", spincount="GOMP_SPINCOUNT（對數）",
               hybrid="混合架構 x86 的 libgomp 預設\n（i9-14900K）：1 → worker 睡眠",
               nonhyb="非混合架構的 libgomp 預設\n（Ryzen 7 7700）：300000 → worker 自旋",
               pareto_t1="干擾＋單一請求", pareto_t2="干擾＋4 個並行請求", frontier="Pareto 前緣",
               lag="bg_lag（ms，對數）", starve="starve_guard 觸發次數／秒", gangd="gang 18% 相對逐任務 aging（scx_llm）的吞吐量變化",
               smt_sh="與另一個 LLM 執行緒共用實體核心的 LLM 執行緒數", smt_t="SMT 擺放（無背景負載）",
               gpu_t="GPU offload（-ngl 99），睡眠型 worker", exp7="exp7（2026-12-05）", exp9="exp9（2026-12-06）",
               repro="exp9 的 tok/s（2026-12-06）", repro_x="同一格在較早實驗的 tok/s", within="±5%",
               ab_t1="吞吐量", ab_t2="背景負載取得的 CPU", ab_t3="LLM 遷移次數／秒（對數）",
               g_sp7="自旋型，7 核，單一請求", g_sp7m="自旋型，7 核，4 個請求",
               g_sl7="睡眠型，7 核，單一請求", g_sl7m="睡眠型，7 核，4 個請求",
               g_smt_sp="SMT 全滿，自旋型", g_smt_sl="SMT 全滿，睡眠型", g_gpu="GPU offload，單一請求",
               g_gpum="GPU offload，4 個請求", llm_sat="LLM 佔滿所有 CPU", bg_spare="背景負載有空閒 CPU",
               smt_full="SMT 全滿干擾（14 個邏輯 CPU，7 個 LLM 執行緒）",
               ),
}


def setup(lang):
    plt.rcParams.update({
        "font.family": ["Microsoft JhengHei" if lang == "zh" else "Arial", "Segoe UI Symbol"],
        "axes.unicode_minus": False, "font.size": 9, "axes.titlesize": 10, "axes.titleweight": "bold",
        "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
        "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
        "savefig.dpi": 220, "figure.dpi": 100, "text.color": INK,
    })


def cell(ds, sc, s):
    return C.get(f"{ds}|{sc}|{s}")


def fmt(v):
    return f"{v:.0f}" if v >= 100 else (f"{v:.1f}" if v >= 1 else f"{v:.2f}")


def bars(ax, xs, vals, cols, lo=None, hi=None, labels=True, log=False, width=0.8, hatch=None, fs=7):
    b = ax.bar(xs, vals, width=width, color=cols, edgecolor="white", linewidth=1.0, hatch=hatch)
    if lo is not None:
        err = np.array([np.array(vals) - np.array(lo), np.array(hi) - np.array(vals)])
        ax.errorbar(xs, vals, yerr=err, fmt="none", ecolor=INK, elinewidth=0.7, capsize=2)
    if labels:
        for x, v, h in zip(xs, vals, hi if hi is not None else vals):
            ax.annotate(fmt(v), (x, h), xytext=(0, 2), textcoords="offset points", ha="center", va="bottom",
                        fontsize=fs, color=INK)
    if log:
        ax.set_yscale("log")
    return b


def save(fig, name, lang):
    out = f"{HERE}/figs/{lang}/{name}.png"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    fig.savefig(out, bbox_inches="tight", facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------- figures
def fig_arch(L, t):
    zh = L == "zh"
    fig, ax = plt.subplots(figsize=(9.6, 4.6))
    ax.set_xlim(0, 100); ax.set_ylim(-3, 48); ax.axis("off")

    def box(x, y, w, h, txt, fc, ec, fs=8.5, bold=False, color=INK):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2", fc=fc, ec=ec, lw=1.1))
        if txt:
            ax.text(x + w / 2, y + h / 2, txt, ha="center", va="center", fontsize=fs, color=color,
                    fontweight="bold" if bold else "normal", linespacing=1.35)

    def arrow(x1, y1, x2, y2, col=INK2, rad=0.0):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=11, color=col, lw=1.2,
                                     connectionstyle=f"arc3,rad={rad}"))

    blue, bluef, grey, greyf = "#257de0", "#e6f0fc", "#8c8c8c", "#f2f2f2"
    box(1, 3, 13, 23, ("任務分類\n\nPID / TID /\ncomm / cgroup\n→ BPF\nhash map" if zh else
                       "Task\nclassification\n\nPID / TID /\ncomm / cgroup\n→ BPF\nhash maps"), "#ffffff", INK2, fs=8)
    box(19, 17, 16, 9, "llama-server\n（LLM 類別）" if zh else "llama-server\n(LLM class)", bluef, blue, bold=True)
    box(19, 3, 16, 9, "其他所有任務\n（背景類別）" if zh else "everything else\n(background)", greyf, grey, bold=True)
    arrow(14.8, 21.5, 18.2, 21.5); arrow(14.8, 7.5, 18.2, 7.5)

    box(40.5, 17, 23, 9, ("LLM_DSQ（依 deadline 排序）\nd = wait_start + slice·100/w" if zh else
                          "LLM_DSQ (deadline-ordered)\nd = wait_start + slice·100/w"), bluef, blue, fs=8)
    box(40.5, 3, 23, 9, ("BG_DSQ（依 deadline 排序）\nd = wait_start + bg_lag\n+ slice·100/w" if zh else
                         "BG_DSQ (deadline-ordered)\nd = wait_start + bg_lag\n+ slice·100/w"), greyf, grey, fs=8)
    arrow(35.8, 21.5, 39.7, 21.5); arrow(35.8, 7.5, 39.7, 7.5)

    box(68.5, 3, 15, 23, "", "#ffffff", INK2)
    ax.text(76, 23.2, "dispatch()", ha="center", fontsize=8.5, fontweight="bold")
    ax.text(76, 12.6, ("取兩個佇列隊首中\ndeadline 較早者（EDF）\n\n背景任務等滿 bg_lag\n就勝過新到的 LLM 任務\n→ aging：飢餓有上限" if zh else
                       "earliest deadline of\nthe two queue heads\n(EDF)\n\na BG task that waited\nbg_lag beats a newly\narriving LLM task\n→ bounded starvation"),
            ha="center", va="center", fontsize=7.3, color=INK2, linespacing=1.35)
    arrow(64.3, 21.5, 67.7, 19); arrow(64.3, 7.5, 67.7, 10)
    box(88.5, 3, 10, 23, "CPU\n0 … N", "#ffffff", INK2, bold=True)
    arrow(84.3, 14.5, 87.7, 14.5)

    box(19, 31, 64.5, 16, "", bluef, blue)
    ax.text(21, 44.6, "LLM 任務的捷徑（soft locality；只有 scx_llm 有，scx_prio 沒有）" if zh else
            "LLM fast paths (soft locality; scx_llm only, not scx_prio)",
            ha="left", va="center", fontsize=8.5, fontweight="bold", color=blue)
    items = (["① 喚醒：prev CPU 閒置 → 直接派發到 prev CPU",
              "② prev CPU 在跑背景任務 → 插入該 CPU 本地佇列並搶占（preempt_local）",
              "③ slice 用完、沒有其他任務在等 → 留在原 CPU（keep_local）",
              "④ 否則排入 LLM_DSQ，踢一顆跑背景任務的 CPU（preempt_remote）"] if zh else
             ["① wakeup: prev CPU idle → dispatch there directly",
              "② prev CPU runs a BG task → insert into its local DSQ and preempt (preempt_local)",
              "③ slice expiry, nothing else waiting → keep the CPU (keep_local)",
              "④ otherwise queue in LLM_DSQ and kick a CPU running BG work (preempt_remote)"])
    for s_, y in zip(items, [41.2, 38.2, 35.2, 32.2]):
        ax.text(21, y, s_, fontsize=7.6, color=INK, va="center")
    arrow(27, 26.6, 27, 30.4, col=blue)
    arrow(84.3, 39, 93.5, 26.6, col=blue, rad=-0.25)
    ax.text(50, -1.6, ("選項：-G gang aging（每 50 ms 的前 9 ms 所有 CPU 一起讓給背景）、-R SMT spread、-S sticky、-L／-P 消融" if zh else
                       "Options: -G gang aging (first 9 ms of every 50 ms go to BG on all CPUs at once), -R SMT spread, -S sticky, -L / -P ablation"),
            fontsize=7.4, color=INK2, ha="center", style="italic")
    save(fig, "f01_arch", L)


def fig_spin(L, t):
    x = [1, 1e3, 3e4, 3e5, 3e6]; y = [428000, 59000, 1868, 29, 4]
    fig, ax = plt.subplots(figsize=(6.2, 3.2))
    ax.plot(x, y, color=COL["scx_llm"], lw=2, marker="o", ms=7, mec="white", mew=1.5)
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel(t["spincount"]); ax.set_ylabel(t["volcs"])
    for xi, yi in zip(x, y):
        ax.annotate(f"{yi:,}", (xi, yi), xytext=(6, 4), textcoords="offset points", fontsize=7.5)
    ax.annotate(t["hybrid"], (1, 428000), xytext=(3, 400), textcoords="data", fontsize=7.5, color=INK2,
                arrowprops=dict(arrowstyle="->", color=INK2, lw=0.8))
    ax.annotate(t["nonhyb"], (3e5, 29), xytext=(2.5e3, 2.0), textcoords="data", fontsize=7.5, color=INK2,
                arrowprops=dict(arrowstyle="->", color=INK2, lw=0.8))
    ax.set_ylim(1, 2e6); ax.set_xlim(0.4, 1e7)
    save(fig, "f02_spin_sweep", L)


INTF_ORDER = ["eevdf", "eevdf_nice", "eevdf_rt", "scx_fifo", "scx_prio", "scx_llm"]


def intf_cell(mode, sc, s):
    if s in ("eevdf", "scx_fifo"):
        return cell(f"exp9_collapse_{mode}", sc, s)
    return cell(f"exp9_intf_{mode}", sc, s)


def fig_regime(L, t, metric="t"):
    N = NAMES[L]
    fig, axs = plt.subplots(2, 2, figsize=(9.6, 5.6), sharey="row")
    for j, (mode, title) in enumerate([("spin1", t["sleep"]), ("spin300000", t["spin"])]):
        for i, sc in enumerate(["interference", "interference_multi"]):
            ax = axs[i, j]
            cs = [intf_cell(mode, sc, s) for s in INTF_ORDER]
            xs = np.arange(len(cs))
            if metric == "t":
                bars(ax, xs, [c["t"] for c in cs], [COL[s] for s in INTF_ORDER], [c["lo"] for c in cs],
                     [c["hi"] for c in cs], log=True)
                ax.set_ylim(0.1, 1500)
            else:
                bars(ax, xs, [c["itl99"] for c in cs], [COL[s] for s in INTF_ORDER], log=True)
                ax.set_ylim(1, 30000)
            for k, s in enumerate(INTF_ORDER):
                if s in ("eevdf", "scx_fifo"):
                    ax.patches[k].set_hatch("////"); ax.patches[k].set_edgecolor("white")
            ax.set_xticks(xs, [N[s] for s in INTF_ORDER], rotation=30, ha="right")
            if i == 0:
                ax.set_title(title)
            if j == 0:
                ax.set_ylabel((t["toks_log"] if metric == "t" else t["itl99"]) + "\n" + (t["intf"] if i == 0 else t["intfm"]))
    fig.text(0.99, 0.005, ("hatched: " if L == "en" else "斜線：") + t["collapse"], ha="right", fontsize=7, color=INK2)
    fig.tight_layout()
    save(fig, "f03_interference" if metric == "t" else "f04_interference_itl", L)


def fig_nobg(L, t):
    N = NAMES[L]; order = ["eevdf_nice", "eevdf_rt", "scx_fifo", "scx_prio", "scx_llm"]
    groups = [("spin1", "single"), ("spin1", "multi"), ("spin300000", "single"), ("spin300000", "multi")]
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(9.6, 3.6), gridspec_kw={"width_ratios": [1.7, 1]})
    w = 0.16
    for k, s in enumerate(order):
        vals, lo, hi = [], [], []
        for mode, sc in groups:
            base = cell(f"exp9_base_{mode}", sc, "eevdf")["t"]; c = cell(f"exp9_base_{mode}", sc, s)
            vals.append(100 * (c["t"] / base - 1)); lo.append(100 * (c["lo"] / base - 1)); hi.append(100 * (c["hi"] / base - 1))
        xs = np.arange(len(groups)) + (k - 2) * w
        ax.bar(xs, vals, w, color=COL[s], edgecolor="white", label=N[s])
        ax.errorbar(xs, vals, yerr=[np.array(vals) - lo, np.array(hi) - vals], fmt="none", ecolor=INK, elinewidth=0.6, capsize=1.5)
    ax.axhline(0, color=INK2, lw=0.8)
    ax.set_xticks(range(4), [f"{t['sleep_s']}\n{t[sc]}" if mode == "spin1" else f"{t['spin_s']}\n{t[sc]}" for mode, sc in groups])
    ax.set_ylabel(t["rel"]); ax.set_ylim(-25, 18); ax.legend(ncol=3, fontsize=7, loc="upper left")
    # migrations vs throughput, sleeping single
    for s in ["eevdf", "eevdf_nice", "eevdf_rt", "scx_fifo", "scx_prio", "scx_llm"]:
        for mode, mk in [("spin1", "o"), ("spin300000", "s")]:
            c = cell(f"exp9_base_{mode}", "single", s)
            ax2.scatter(c["mig_s"], c["t"], s=46, color=COL[s], marker=mk, edgecolor="white", lw=1.2, zorder=3)
    ax2.set_xscale("log"); ax2.set_xlabel(t["mig"].replace("（對數）", "").replace(" (log)", "") + (" (log)" if L == "en" else "（對數）"))
    ax2.set_ylabel(t["toks"] + (" — single" if L == "en" else "：單一請求"))
    ax2.text(12, 127, "● " + t["sleep_s"] + "   ■ " + t["spin_s"], fontsize=7.5, color=INK2)
    ax2.set_ylim(112, 144)
    ax2.annotate("scx_fifo / prio / llm", (2.0e4, 115.2), xytext=(1.2e2, 114), fontsize=7, color=INK2,
                 arrowprops=dict(arrowstyle="->", color=INK2, lw=0.7))
    fig.tight_layout()
    save(fig, "f05_no_interference", L)


def fig_cdf(L, t):
    N = NAMES[L]
    fig, axs = plt.subplots(1, 2, figsize=(9.6, 3.4), sharey=True)
    for ax, mode, title in [(axs[0], "spin1", t["sleep"]), (axs[1], "spin300000", t["spin"])]:
        for s in ["eevdf_nice", "eevdf_rt", "scx_prio", "scx_llm", "eevdf"]:
            ds = f"exp9_collapse_{mode}" if s == "eevdf" else f"exp9_intf_{mode}"
            k = f"{ds}|interference|{s}"
            if k not in CDF:
                continue
            ms = np.maximum(np.array(CDF[k]["ms"]), 0.01)
            ax.plot(ms, CDF[k]["q"], color=COL[s], lw=2, label=N[s], drawstyle="steps-post")
        ax.set_xscale("log"); ax.set_xlim(0.01, 5000); ax.set_title(title); ax.set_xlabel(t["itl_ms"])
        ax.axvline(100, color=COL["eevdf_rt"], lw=0.8, ls="--"); ax.text(110, 0.45, t["rr_q"], fontsize=7, color=INK2)
    axs[0].set_ylabel(t["cdf"]); axs[0].legend(fontsize=7, loc="upper left")
    fig.tight_layout()
    save(fig, "f06_itl_cdf", L)


def fig_ablation(L, t):
    N = NAMES[L]; order = ["eevdf", "scx_llm_nopreempt", "scx_prio", "scx_llm_noloc", "scx_llm", "eevdf_rt"]
    fig, axs = plt.subplots(1, 3, figsize=(9.8, 3.5))
    w = 0.38
    for i, (sc, lab) in enumerate([("interference", t["intf"]), ("interference_multi", t["intfm"])]):
        cs = [cell("exp2_stress", sc, s) for s in order]
        xs = np.arange(len(order)) + (i - 0.5) * w
        b = axs[0].bar(xs, [c["t"] for c in cs], w, color=[COL[s] for s in order], edgecolor="white",
                       hatch=None if i == 0 else "////", label=lab)
        for x, c in zip(xs, cs):
            axs[0].annotate(fmt(c["t"]), (x, c["t"]), xytext=(0, 2), textcoords="offset points", ha="center", fontsize=6)
    axs[0].set_title(t["ab_t1"]); axs[0].set_ylabel(t["toks"])
    from matplotlib.patches import Patch
    axs[0].legend(handles=[Patch(fc="#bbbbbb", label=t["intf"]), Patch(fc="#bbbbbb", hatch="////", ec="white", label=t["intfm"])],
                  fontsize=7, loc="upper left")
    cs = [cell("exp2_stress", "interference", s) for s in order]
    bars(axs[1], np.arange(len(order)), [c["bg_cpus"] for c in cs], [COL[s] for s in order])
    axs[1].set_title(t["ab_t2"]); axs[1].set_ylabel(t["bgcpu"] + " (/8)")
    bars(axs[2], np.arange(len(order)), [c["mig_s"] for c in cs], [COL[s] for s in order], log=True)
    axs[2].set_title(t["ab_t3"]); axs[2].set_ylim(10, 2e6)
    for ax in axs:
        ax.set_xticks(range(len(order)), [N[s] for s in order], rotation=35, ha="right")
    fig.tight_layout()
    save(fig, "f07_ablation", L)


AGING = ["eevdf", "eevdf_nice", "scx_llm_lag5", "scx_llm", "scx_llm_lag80", "scx_llm_gang10", "scx_llm_gang18",
         "eevdf_rt", "scx_prio"]


def aging_cell(sc, s):
    if s == "eevdf":
        return cell("exp9_collapse_spin300000", sc, s)
    return cell("exp7_aging_spin300000", sc, s)


def fig_pareto(L, t):
    N = dict(NAMES[L]); N["scx_llm"] = "scx_llm (lag 20 ms)" if L == "en" else "scx_llm（lag 20 ms）"
    fig, axs = plt.subplots(1, 2, figsize=(9.6, 4.0))
    off = {"eevdf": (-8, 6), "eevdf_nice": (6, 4), "scx_llm_lag5": (-10, 7), "scx_llm": (6, -10),
           "scx_llm_lag80": (6, -10), "scx_llm_gang10": (-48, 4), "scx_llm_gang18": (6, 4), "eevdf_rt": (6, 3),
           "scx_prio": (6, -11)}
    for ax, sc, title in [(axs[0], "interference", t["pareto_t1"]), (axs[1], "interference_multi", t["pareto_t2"])]:
        pts = {s: aging_cell(sc, s) for s in AGING}
        for s, c in pts.items():
            ax.scatter(c["bg_cpus"], c["t"], s=70, color=COL[s], edgecolor="white", lw=1.5, zorder=4,
                       marker="D" if s.startswith("scx_llm_gang") else "o")
            if s == "eevdf_nice":
                ax.plot([c["bg_cpus"]] * 2, [c["lo"], c["hi"]], color=COL[s], lw=1, zorder=3)
            lab = N[s]
            if sc == "interference" and s == "scx_llm_gang10":
                continue
            if sc == "interference" and s == "scx_llm_gang18":
                lab = "gang 18% / 10%"
            ax.annotate(lab, (c["bg_cpus"], c["t"]), xytext=off[s], textcoords="offset points", fontsize=7.2)
        # Pareto frontier (maximize both)
        P = sorted(((c["bg_cpus"], c["t"]) for c in pts.values()), key=lambda p: -p[0])
        front, best = [], -1
        for bx, ty in P:
            if ty > best:
                front.append((bx, ty)); best = ty
        fx, fy = zip(*front)
        ax.plot(fx, fy, ls="--", color=INK2, lw=0.9, zorder=2, label=t["frontier"])
        ax.set_title(title + (" — spinning, 7 cores" if L == "en" else "（自旋型，7 核）"))
        ax.set_xlabel(t["bgcpu"] + " (/7)"); ax.set_ylabel(t["toks"])
        ax.annotate("", xy=(pts["scx_llm_gang18"]["bg_cpus"], pts["scx_llm_gang18"]["t"] - 4),
                    xytext=(pts["scx_llm"]["bg_cpus"], pts["scx_llm"]["t"] + 4),
                    arrowprops=dict(arrowstyle="-|>", color=COL["scx_llm_gang18"], lw=1.3))
        ax.legend(fontsize=7, loc="upper right")
        ax.set_xlim(0, 3.9)
    fig.tight_layout()
    save(fig, "f08_aging_pareto", L)


def fig_lag(L, t):
    lags = [5, 20, 80]; keys = ["scx_llm_lag5", "scx_llm", "scx_llm_lag80"]
    fig, axs = plt.subplots(1, 3, figsize=(9.6, 2.9))
    for sc, mk, ls in [("interference", "o", "-"), ("interference_multi", "s", "--")]:
        cs = [cell("exp7_aging_spin300000", sc, k) for k in keys]
        lab = t["intf"] if sc == "interference" else t["intfm"]
        axs[0].plot(lags, [c["t"] for c in cs], marker=mk, ls=ls, color=COL["scx_llm"], lw=2, ms=7, mec="white", label=lab)
        axs[1].plot(lags, [c["bg_cpus"] for c in cs], marker=mk, ls=ls, color=COL["scx_llm"], lw=2, ms=7, mec="white", label=lab)
        axs[2].plot(lags, [c["starve_s"] for c in cs], marker=mk, ls=ls, color=COL["scx_llm"], lw=2, ms=7, mec="white", label=lab)
        for i in range(3):
            for x, c in zip(lags, cs):
                v = [c["t"], c["bg_cpus"], c["starve_s"]][i]
                if sc == "interference":
                    axs[i].annotate(fmt(v) if i != 1 else f"{v:.2f}", (x, v), xytext=(5, 3), textcoords="offset points", fontsize=7)
    pr = cell("exp7_aging_spin300000", "interference", "scx_prio")
    axs[0].axhline(pr["t"], color=COL["scx_prio"], lw=1, ls=":"); axs[0].text(5.2, pr["t"] + 5, "scx_prio", fontsize=7, color=INK2)
    axs[1].axhline(pr["bg_cpus"], color=COL["scx_prio"], lw=1, ls=":"); axs[1].text(5.2, pr["bg_cpus"] + 0.08, "scx_prio", fontsize=7, color=INK2)
    for ax, yl in zip(axs, [t["toks"], t["bgcpu"], t["starve"]]):
        ax.set_xscale("log"); ax.set_xticks(lags, ["5", "20", "80"]); ax.set_xlabel(t["lag"]); ax.set_ylabel(yl)
    axs[0].legend(fontsize=7)
    axs[0].set_ylim(0, 340)
    fig.tight_layout()
    save(fig, "f09_bg_lag", L)


def gang_rows(t):
    R = [("exp7_aging_spin300000", "interference", t["g_sp7"]), ("exp7_aging_spin300000", "interference_multi", t["g_sp7m"]),
         ("exp7_aging_spin1", "interference", t["g_sl7"]), ("exp7_aging_spin1", "interference_multi", t["g_sl7m"]),
         ("exp8_spin300000", "interference", t["g_smt_sp"]), ("exp8_spin1", "interference", t["g_smt_sl"]),
         ("exp6_gpu_spin1", "interference", t["g_gpu"]), ("exp6_gpu_spin1", "interference_multi", t["g_gpum"])]
    out = []
    for ds, sc, lab in R:
        a, b = cell(ds, sc, "scx_llm_gang18"), cell(ds, sc, "scx_llm")
        out.append((lab, 100 * (a["t"] / b["t"] - 1), a["t"], b["t"]))
    return out


def fig_gang(L, t):
    rows = gang_rows(t)
    fig, ax = plt.subplots(figsize=(8.2, 3.6))
    ys = np.arange(len(rows))[::-1]
    for y, (lab, d, a, b) in zip(ys, rows):
        ax.barh(y, d, color=COL["scx_llm"] if d > 0 else COL["eevdf_rt"], height=0.62, edgecolor="white")
        ax.annotate(f"{d:+.0f}%  ({fmt(b)} → {fmt(a)})", (d, y), xytext=(4 if d > 0 else -4, 0), textcoords="offset points",
                    ha="left" if d > 0 else "right", va="center", fontsize=7.5)
    ax.set_yticks(ys, [r[0] for r in rows]); ax.axvline(0, color=INK2, lw=0.8)
    ax.set_xlim(-60, 125); ax.set_xlabel(t["gangd"] + " (%)")
    ax.grid(axis="y", visible=False)
    ax.axhspan(ys[1] - 0.5, ys[0] + 0.5, color="#e6f0fc", zorder=0)
    ax.text(-58, ys[0] + 0.5 - 0.5, t["llm_sat"], ha="left", fontsize=7.5, color=COL["scx_llm"], va="center")
    ax.text(122, ys[4], t["bg_spare"] + " ↓", ha="right", fontsize=7.5, color=INK2, va="center")
    fig.tight_layout()
    save(fig, "f10_gang_regimes", L)


def fig_smt(L, t):
    N = NAMES[L]; order = ["eevdf", "eevdf_rt", "scx_llm", "scx_llm_spread"]
    groups = [("spin1", "single"), ("spin1", "multi"), ("spin300000", "single"), ("spin300000", "multi")]
    fig, axs = plt.subplots(1, 2, figsize=(9.6, 3.4))
    w = 0.2
    for k, s in enumerate(order):
        cs = [cell(f"exp7_smt_{m}", sc, s) for m, sc in groups]
        xs = np.arange(4) + (k - 1.5) * w
        axs[0].bar(xs, [c["t"] for c in cs], w, color=COL[s], edgecolor="white", label=N[s])
        axs[1].bar(xs, [c["smt_shared"] for c in cs], w, color=COL[s], edgecolor="white", label=N[s])
        for x, c in zip(xs, cs):
            axs[0].annotate(fmt(c["t"]), (x, c["t"]), xytext=(0, 2), textcoords="offset points", ha="center", fontsize=6, rotation=90)
            axs[1].annotate(f"{c['smt_shared']:.2f}", (x, c["smt_shared"]), xytext=(0, 2), textcoords="offset points", ha="center", fontsize=6, rotation=90)
    lab = [f"{t['sleep_s'] if m == 'spin1' else t['spin_s']}\n{t[sc]}" for m, sc in groups]
    for ax in axs:
        ax.set_xticks(range(4), lab)
    axs[0].set_ylabel(t["toks"]); axs[0].set_ylim(0, 420); axs[0].legend(fontsize=7, ncol=2, loc="upper left")
    axs[1].set_ylabel(t["smt_sh"], fontsize=8); axs[1].set_ylim(0, 2.4)
    axs[0].set_title(t["smt_t"] + (" — 14 logical CPUs, 7 threads" if L == "en" else "：14 個邏輯 CPU，7 個執行緒"))
    fig.tight_layout()
    save(fig, "f11_smt_spread", L)


def fig_exp8(L, t):
    N = NAMES[L]; order = ["eevdf", "eevdf_rt", "scx_prio", "scx_llm", "scx_llm_spread", "scx_llm_gang18"]
    groups = [("spin1", "interference"), ("spin1", "interference_multi"), ("spin300000", "interference"), ("spin300000", "interference_multi")]
    fig, ax = plt.subplots(figsize=(9.6, 3.4))
    w = 0.13
    for k, s in enumerate(order):
        cs = [cell(f"exp8_{m}", sc, s) for m, sc in groups]
        xs = np.arange(4) + (k - 2.5) * w
        ax.bar(xs, [c["t"] for c in cs], w, color=COL[s], edgecolor="white", label=N[s])
        for x, c in zip(xs, cs):
            ax.annotate(fmt(c["t"]), (x, c["t"]), xytext=(0, 2), textcoords="offset points", ha="center", fontsize=6, rotation=90)
    ax.set_xticks(range(4), [f"{t['sleep_s'] if m == 'spin1' else t['spin_s']}\n{t['intf'] if sc == 'interference' else t['intfm']}" for m, sc in groups])
    ax.set_ylabel(t["toks"]); ax.set_ylim(0, 300); ax.legend(fontsize=7, ncol=6, loc="upper left")
    ax.set_title(t["smt_full"])
    fig.tight_layout()
    save(fig, "f12_smt_full", L)


def fig_gpu(L, t):
    N = NAMES[L]; order = ["eevdf", "eevdf_nice", "eevdf_rt", "scx_prio", "scx_llm", "scx_llm_gang18"]
    scs = ["single", "interference", "interference_multi"]
    fig, axs = plt.subplots(1, 2, figsize=(9.6, 3.4), gridspec_kw={"width_ratios": [1.5, 1]})
    w = 0.13
    for k, s in enumerate(order):
        cs = [cell("exp6_gpu_spin1", sc, s) for sc in scs]
        xs = np.arange(3) + (k - 2.5) * w
        axs[0].bar(xs, [c["t"] for c in cs], w, color=COL[s], edgecolor="white", label=N[s])
        axs[0].errorbar(xs, [c["t"] for c in cs], yerr=[[c["t"] - c["lo"] for c in cs], [c["hi"] - c["t"] for c in cs]],
                        fmt="none", ecolor=INK, elinewidth=0.6, capsize=1.5)
        for x, c in zip(xs, cs):
            axs[0].annotate(fmt(c["t"]), (x, c["hi"]), xytext=(0, 2), textcoords="offset points", ha="center", fontsize=6, rotation=90)
        cs2 = [cell("exp6_gpu_spin1", sc, s) for sc in scs[1:]]
        xs2 = np.arange(2) + (k - 2.5) * w
        axs[1].bar(xs2, [c["itl99"] for c in cs2], w, color=COL[s], edgecolor="white")
    axs[0].set_xticks(range(3), [t["single"], t["intf"], t["intfm"]]); axs[0].set_ylabel(t["toks"]); axs[0].set_ylim(0, 2200)
    axs[0].legend(fontsize=7, ncol=3, loc="upper left"); axs[0].set_title(t["gpu_t"])
    axs[1].set_xticks(range(2), [t["intf"], t["intfm"]]); axs[1].set_ylabel("ITL P99 (ms)")
    fig.tight_layout()
    save(fig, "f13_gpu", L)


def fig_repro(L, t):
    N = NAMES[L]
    pairs = []
    for m in ["spin1", "spin300000"]:
        for sc in ["interference", "interference_multi"]:
            for s in ["eevdf_rt", "scx_prio", "scx_llm"]:
                a, b = cell(f"exp7_aging_{m}", sc, s), cell(f"exp9_intf_{m}", sc, s)
                pairs.append((s, a["t"], b["t"], "exp7→exp9"))
            for s in ["eevdf_rt", "scx_prio", "scx_llm", "scx_llm_gang10", "scx_llm_gang18"] + (["scx_llm_lag5", "scx_llm_lag80"] if m == "spin300000" else []):
                a, b = cell(f"exp5_aging_{m}", sc, s), cell(f"exp7_aging_{m}", sc, s)
                pairs.append((s, a["t"], b["t"], "exp5→exp7"))
    fig, ax = plt.subplots(figsize=(5.0, 4.4))
    for s, x, y, kind in pairs:
        ax.scatter(x, y, s=40, color=COL[s], marker="o" if kind == "exp7→exp9" else "^", edgecolor="white", lw=1, zorder=3)
    lim = np.array([1.5, 450])
    ax.plot(lim, lim, color=INK2, lw=0.8); ax.fill_between(lim, lim * 0.95, lim * 1.05, color=GRID, zorder=0)
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(*lim); ax.set_ylim(*lim)
    ax.set_xlabel(t["repro_x"]); ax.set_ylabel(t["repro"].replace("exp9 的 ", "後一次實驗的 ").replace(", exp9 (2026-12-06)", ", later run"))
    dev = [abs(y / x - 1) for _, x, y, _ in pairs]
    ax.text(1.8, 300, (f"{len(pairs)} cells, median |Δ| = {100*np.median(dev):.1f}%, max {100*max(dev):.1f}%\n○ exp7 → exp9   △ exp5 → exp7"
                       if L == "en" else f"{len(pairs)} 格，|Δ| 中位數 {100*np.median(dev):.1f}%，最大 {100*max(dev):.1f}%\n○ exp7 → exp9   △ exp5 → exp7"),
            fontsize=7.5, color=INK2, va="top")
    fig.tight_layout()
    save(fig, "f14_repro", L)
    return pairs


FIGS = [fig_arch, fig_spin, lambda L, t: fig_regime(L, t, "t"), lambda L, t: fig_regime(L, t, "itl"), fig_nobg, fig_cdf,
        fig_ablation, fig_pareto, fig_lag, fig_gang, fig_smt, fig_exp8, fig_gpu, fig_repro]

if __name__ == "__main__":
    for L in (sys.argv[1:] or ["en", "zh"]):
        setup(L)
        for f in FIGS:
            f(L, T[L])
        print(L, "done")
