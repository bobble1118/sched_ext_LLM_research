#!/usr/bin/env python3
"""Final report (English) in the format of OS_Project_Abstract_EN.docx -> ../final_report.docx"""
import copy, json, os, re, sys
import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, Cm, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\woeyd\workspace\OS_Project_Abstract_EN.docx"
OUT = os.path.join(HERE, "..", "final_report.docx")
C = json.load(open(f"{HERE}/build/chartdata.json"))["cells"]
FIG = f"{HERE}/figs/en"


def cell(ds, sc, s):
    return C[f"{ds}|{sc}|{s}"]


def f1(v):
    return f"{v:,.0f}" if v >= 100 else (f"{v:.1f}" if v >= 1 else f"{v:.2f}")


# ------------------------------------------------------------------ document scaffolding
doc = docx.Document(TEMPLATE)
body = doc.element.body
for el in list(body):
    if el.tag != qn("w:sectPr"):
        body.remove(el)
sec = doc.sections[0]
LIST_STYLE = next(s for s in doc.styles if s.name == "List Paragraph")

# footer with a centred page number
fp = sec.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
for kind, txt in (("begin", None), (None, "PAGE"), ("end", None)):
    r = fp.add_run()
    r.font.size = Pt(9)
    if kind:
        e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), kind); r._r.append(e)
    else:
        e = OxmlElement("w:instrText"); e.set(qn("xml:space"), "preserve"); e.text = txt; r._r.append(e)


def spacing(p, before=None, after=None, line=None):
    pf = p.paragraph_format
    if before is not None:
        pf.space_before = Pt(before / 20)
    if after is not None:
        pf.space_after = Pt(after / 20)
    if line:
        pf.line_spacing = line / 240


TOKEN = re.compile(r"(`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*)")


def runs(p, text, size=None, bold=False, italic=False, color=None):
    for part in TOKEN.split(text):
        if not part:
            continue
        b, i, code = bold, italic, False
        if part.startswith("`"):
            part, code = part[1:-1], True
        elif part.startswith("**"):
            part, b = part[2:-2], True
        elif part.startswith("*"):
            part, i = part[1:-1], True
        r = p.add_run(part)
        r.bold, r.italic = b or None, i or None
        if code:
            r.font.name = "Consolas"
            r._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "Consolas")
            r.font.size = Pt((size or 11) - 1.5)
        elif size:
            r.font.size = Pt(size)
        if color:
            r.font.color.rgb = RGBColor.from_string(color)
    return p


def para(text, align="both", after=100, before=None, size=None, italic=False, keep=False):
    p = doc.add_paragraph()
    spacing(p, before, after, 264)
    p.alignment = {"both": WD_ALIGN_PARAGRAPH.JUSTIFY, "center": WD_ALIGN_PARAGRAPH.CENTER,
                   "left": WD_ALIGN_PARAGRAPH.LEFT}[align]
    if keep:
        p.paragraph_format.keep_with_next = True
    return runs(p, text, size=size, italic=italic)


def h1(text):
    p = doc.add_paragraph(); spacing(p, 160, 80)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text); r.bold = True; r.font.size = Pt(12)


def h2(text):
    p = doc.add_paragraph(); spacing(p, 140, 60)
    p.paragraph_format.keep_with_next = True
    runs(p, text, bold=True, italic=True)


def bullet(lead, text=""):
    p = doc.add_paragraph(style=LIST_STYLE)
    spacing(p, None, 60, 264)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    numpr = OxmlElement("w:numPr")
    il = OxmlElement("w:ilvl"); il.set(qn("w:val"), "0")
    ni = OxmlElement("w:numId"); ni.set(qn("w:val"), "2")
    numpr.append(il); numpr.append(ni)
    pPr = p._p.get_or_add_pPr()
    ps = pPr.find(qn("w:pStyle"))
    pPr.insert(list(pPr).index(ps) + 1 if ps is not None else 0, numpr)
    if lead:
        runs(p, lead, bold=True)
        runs(p, " " + text if text else "")
    else:
        runs(p, text)
    return p


def caption(kind, n, text):
    p = doc.add_paragraph(); spacing(p, 120 if kind == "Table" else 40, 60 if kind == "Table" else 140)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if kind == "Table":
        p.paragraph_format.keep_with_next = True
    r = p.add_run(f"{kind} {n}."); r.bold = True; r.font.size = Pt(10)
    runs(p, " " + text, size=10)


def note(text):
    p = doc.add_paragraph(); spacing(p, 40, 120)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    runs(p, text, size=9, color="404040")


FIGN = [0]


def figure(name, text, width=16.0):
    FIGN[0] += 1
    p = doc.add_paragraph(); spacing(p, 100, 0); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(f"{FIG}/{name}.png", width=Cm(width))
    caption("Figure", FIGN[0], text)
    return FIGN[0]


TABN = [0]


def border(tc, **edges):
    tcPr = tc._tc.get_or_add_tcPr()
    b = OxmlElement("w:tcBorders")
    for side in ("top", "left", "bottom", "right"):
        e = OxmlElement(f"w:{side}")
        sz = edges.get(side)
        if sz:
            e.set(qn("w:val"), "single"); e.set(qn("w:sz"), str(sz)); e.set(qn("w:space"), "0"); e.set(qn("w:color"), "000000")
        else:
            e.set(qn("w:val"), "nil")
        b.append(e)
    tcPr.append(b)
    m = OxmlElement("w:tcMar")
    for side, w in (("top", 30), ("left", 70), ("bottom", 30), ("right", 70)):
        e = OxmlElement(f"w:{side}"); e.set(qn("w:w"), str(w)); e.set(qn("w:type"), "dxa"); m.append(e)
    tcPr.append(m)


def table(title, header, rows, widths, notes=None, bold_rows=(), align=None, mid_rules=()):
    """Three-line (booktabs) table as in the progress report. widths in cm, sum <= 16.6."""
    TABN[0] += 1
    caption("Table", TABN[0], title)
    t = doc.add_table(rows=len(rows) + 1, cols=len(header))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    tw = sum(widths)
    tblW = t._tbl.tblPr.find(qn("w:tblW"))
    if tblW is None:
        tblW = OxmlElement("w:tblW"); t._tbl.tblPr.append(tblW)
    tblW.set(qn("w:w"), str(int(tw / 2.54 * 1440))); tblW.set(qn("w:type"), "dxa")
    grid = t._tbl.tblGrid
    for gc, w in zip(grid.findall(qn("w:gridCol")), widths):
        gc.set(qn("w:w"), str(int(w / 2.54 * 1440)))
    align = align or (["left"] + ["center"] * (len(header) - 1))
    for i, row in enumerate([header] + rows):
        tr = t.rows[i]
        trPr = tr._tr.get_or_add_trPr()
        if i == 0:
            h = OxmlElement("w:tblHeader"); trPr.append(h)
        cs = OxmlElement("w:cantSplit"); trPr.append(cs)
        for j, val in enumerate(row):
            c = tr.cells[j]
            c.width = Cm(widths[j])
            last = i == len(rows)
            edges = {}
            if i == 0:
                edges = {"top": 12, "bottom": 6}
            elif last:
                edges = {"bottom": 12}
            if i in mid_rules:
                edges["top"] = 4
            border(c, **edges)
            p = c.paragraphs[0]
            p.alignment = {"left": WD_ALIGN_PARAGRAPH.LEFT, "center": WD_ALIGN_PARAGRAPH.CENTER,
                           "right": WD_ALIGN_PARAGRAPH.RIGHT}[align[j] if i else ("left" if j == 0 else "center")]
            spacing(p, 0, 0)
            if len(rows) <= 16 and not last:
                p.paragraph_format.keep_with_next = True
            runs(p, str(val), size=9, bold=(i == 0 or i in bold_rows))
    if notes:
        note(notes)
    else:
        p = doc.add_paragraph(); spacing(p, 0, 80)
    return TABN[0]


# ------------------------------------------------------------------ numbers used in the text
x9 = lambda m, sc, s: cell(f"exp9_collapse_{m}" if s in ("eevdf", "scx_fifo") and sc.startswith("interference")
                           else (f"exp9_intf_{m}" if sc.startswith("interference") else f"exp9_base_{m}"), sc, s)
a7 = lambda m, sc, s: cell(f"exp7_aging_{m}", sc, s)

# ------------------------------------------------------------------ title block (as the template)
p = doc.add_paragraph(); spacing(p, None, 60); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("Workload-Aware CPU Scheduling for Local LLM Inference Using sched_ext"); r.bold = True; r.font.size = Pt(15)


def ruled(text, italic=False, east=False):
    p = doc.add_paragraph(); spacing(p, None, 120); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pPr = p._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr"); b = OxmlElement("w:bottom")
    for k, v in (("val", "single"), ("sz", "6"), ("space", "6"), ("color", "808080")):
        b.set(qn(f"w:{k}"), v)
    bdr.append(b); pPr.insert(0, bdr)
    r = p.add_run(text); r.italic = italic or None
    if east:
        r._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "DFKai-SB")


ruled("Operating Systems Final Project — Final Report", italic=True)
ruled("611415004 黃至鵬、615415131 蘇家億", east=True)
p = doc.add_paragraph(); spacing(p, None, 120); p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
r = p.add_run("Keywords: "); r.bold = True
r = p.add_run("sched_ext, BPF, CPU scheduling, Local LLM, llama.cpp, OpenMP barrier, tail latency, CPU locality, "
              "starvation, gang scheduling, SMT"); r.italic = True

# ------------------------------------------------------------------ Abstract
h1("Abstract")
para("Local large language model (LLM) inference on a CPU runs as a team of worker threads that meet at a barrier "
     "after every operation, so the slowest worker sets the pace. We asked whether this workload is sensitive to the "
     "CPU scheduling policy and whether a policy built for it can do better than the Linux default. We implemented "
     "`scx_llm`, a BPF scheduler on sched_ext that classifies LLM threads, gives them priority with immediate "
     "preemption, keeps them on their previous CPU (soft locality), bounds the starvation of background work by "
     "waiting-time compensation (aging), and adds two mechanisms found necessary during the study: gang aging and "
     "SMT spreading. Nine rounds of experiments (1,167 runs) on an Intel i9-14900K compare it with EEVDF, nice, "
     "SCHED_RR and two sched_ext controls (a FIFO with no policy and a strict-priority scheduler).")
para(f"Under CPU-bound background load, EEVDF leaves llama.cpp with {f1(x9('spin1','interference','eevdf')['t'])} tok/s "
     f"when workers sleep at barriers and {f1(x9('spin300000','interference','eevdf')['t'])} tok/s when they spin, "
     f"whereas SCHED_RR reaches {f1(x9('spin1','interference','eevdf_rt')['t'])} and {f1(x9('spin300000','interference','eevdf_rt')['t'])} tok/s; "
     "a sched_ext FIFO collapses just as EEVDF does, so the gain comes "
     "from policy, not from the framework. Which mechanism matters depends on one hidden variable: libgomp lowers its "
     "barrier spin count to 1 on hybrid x86 CPUs, so the same binary sleeps at barriers on our desktop and spins on a "
     "non-hybrid Ryzen. With sleeping workers, soft locality adds 32–41% over plain priority; with spinning workers, "
     "per-task aging costs 60% of throughput, and our gang aging recovers it (+72% to +84% at the same background "
     "share). On SMT siblings, spreading at slice expiry raises spinning-worker throughput by 23%. The price of "
     "sched_ext is a per-wakeup cost of 4% (one client) to 17% (four clients) when workers sleep and none when they "
     "spin. A one-line SCHED_RR setting remains a strong baseline, but it delivers tokens in 100 ms bursts when "
     "workers spin and offers no control over background starvation; these are the cases where a dedicated policy "
     "pays off.")

# ------------------------------------------------------------------ 1 Introduction
h1("1. Introduction")
para("Large language models are moving from cloud services onto personal computers. Even when a GPU does most of "
     "the arithmetic, the inference pipeline depends on CPU-side threads, and in a CPU-only deployment the CPU does "
     "everything. A local model rarely has the machine to itself: compilers, browsers and other services compete "
     "for the same cores. The default Linux scheduler (EEVDF since Linux 6.6) is a general-purpose proportional-share "
     "scheduler and knows nothing about which threads serve an interactive LLM request. Since Linux 6.12, sched_ext "
     "lets a scheduler be written in BPF and loaded at run time, which makes a workload-specific policy practical to "
     "build and test.")
para("**Research question.** Is local LLM inference sensitive to the CPU scheduling policy, and can a policy designed "
     "around LLM workload characteristics reduce inference latency and tail latency? As stated in the proposal, we "
     "did not assume that a custom scheduler would win; the project is driven by experiment, and a negative or "
     "conditional answer counts as an answer.")
para("**Contributions.** This report delivers the four outcomes promised in the proposal:")
bullet("A reproducible benchmark", "covering single-request, multi-request and background-interference scenarios, "
       "with LLM-side metrics (throughput, TTFT, inter-token latency (ITL), end-to-end latency, P50/P95/P99) and "
       "scheduler-side metrics (context switches, migrations, CPU shares, placement samples, GPU utilization).")
bullet("A working sched_ext scheduler, scx_llm,", "with ablation switches and two control schedulers in the same "
       "code base.")
bullet("An explanatory analysis.", "The decisive workload property is the OpenMP barrier: the whole worker team "
       "waits for its slowest member. Whether the workers *sleep* or *spin* at that barrier is chosen silently by "
       "libgomp according to the CPU model, and it decides which scheduling mechanism helps.")
bullet("An answer to the research question:", "scheduling matters enormously under contention (one to two orders "
       "of magnitude), little without it; priority with immediate preemption is necessary; and the cases where a "
       "dedicated policy beats a one-line SCHED_RR setting are spinning workers (latency bursts, starvation control "
       "and SMT placement), not throughput with sleeping workers.")

# ------------------------------------------------------------------ 2 Background
h1("2. Background")
h2("2.1 EEVDF, nice, SCHED_RR and sched_ext")
para("EEVDF divides CPU time among runnable tasks in proportion to their weights (derived from nice values or cgroup "
     "`cpu.weight`) and picks the eligible task with the earliest virtual deadline. Raising an LLM's weight raises "
     "its *share* of CPU time, but does not by itself make a waking thread run immediately. The real-time class "
     "SCHED_RR (`chrt -r`) does: an RR task preempts every normal task at once and runs until it blocks or its 100 ms "
     "round-robin quantum expires. sched_ext adds a scheduling class whose decisions are made by BPF callbacks "
     "(`select_cpu`, `enqueue`, `dispatch`, `running`, `stopping`) and dispatch queues (DSQs); a faulty scheduler is "
     "unloaded automatically and the system falls back to EEVDF.")
h2("2.2 llama.cpp threading and the OpenMP barrier")
para("llama.cpp evaluates a model graph with a team of worker threads (one per CPU in our runs). After each "
     "operation the team meets at a barrier—a few dozen times per layer, i.e. tens of thousands of times per "
     "second. If one worker is delayed—because it was preempted by a background task, migrated to a cold CPU, "
     "or shares a physical core with another worker—all other workers wait. This *straggler amplification* is why "
     "a small scheduling delay to one thread becomes a large delay for the request.")
para("In an OpenMP build the barrier is implemented by libgomp, which first spins for `GOMP_SPINCOUNT` iterations and "
     "then sleeps on a futex. libgomp (GCC ≥ 14, `config/linux/x86/spincount.h`) lowers the default spin count from "
     "300,000 to 1 when neither `OMP_WAIT_POLICY` nor `GOMP_SPINCOUNT` is set and CPUID reports a hybrid processor. "
     "On the i9-14900K the workers therefore *sleep* at every barrier (about 430,000 voluntary context switches per "
     "second); on a non-hybrid Ryzen 7 7700 with the identical library version they *spin*. Figure 1 shows the "
     "transition measured on our desktop. We call the two cases the **sleeping** and **spinning** regimes, and from "
     "exp4 on we set `GOMP_SPINCOUNT` explicitly (1 or 300,000) and record it.")
figure("f02_spin_sweep", "Voluntary context switches of the eight llama.cpp workers versus GOMP_SPINCOUNT "
       "(EEVDF, no load). The libgomp default is 1 on hybrid x86 CPUs and 300,000 otherwise.", 11.5)

# ------------------------------------------------------------------ 3 Design
h1("3. Design and Implementation of scx_llm")
para("Figure 2 summarizes the scheduler (584 lines of BPF C plus a 579-line loader). The user-space loader "
     "registers LLM threads in two BPF hash maps (by PID, TID, process name or cgroup, rescanned every 200 ms); "
     "every other task is background.")
figure("f01_arch", "Structure of scx_llm. Two deadline-ordered dispatch queues implement priority plus aging; "
       "the LLM fast paths implement soft locality.")
bullet("Priority with immediate preemption.", "Each class has its own DSQ ordered by a virtual deadline, "
       "`deadline = wait_start + class_lag + slice·100/weight`, with `class_lag` = 0 for LLM tasks. An enqueued LLM "
       "task preempts a CPU that runs background work (`SCX_ENQ_PREEMPT` or `SCX_KICK_PREEMPT`).")
bullet("Soft locality.", "A waking LLM thread is dispatched to its previous CPU if that CPU is idle; if it is running "
       "a background task, the LLM thread is inserted into that CPU's local DSQ and preempts it in place "
       "(`preempt_local`). At slice expiry an LLM thread keeps its CPU when no other LLM task waits and no "
       "background task is overdue (`keep_local`). Only otherwise is it queued globally and a remote CPU kicked.")
bullet("Waiting-time compensation (aging).", "A background task's `class_lag` is `bg_lag` (20 ms by default). "
       "`dispatch()` takes the earlier deadline of the two queue heads, so a background task that has waited "
       "`bg_lag` overtakes newly arriving LLM work; it is then protected from preemption for one slice "
       "(the `starve_guard` counter records each protection). The design stays work-conserving: an idle CPU is "
       "always kicked when work is queued.")
bullet("Gang aging (-G, added in exp5).", "Instead of letting single background tasks preempt single workers, the "
       "first *p*% of every 50 ms period belongs to background tasks on *all* CPUs at once (slices are cut at the "
       "window edges so all CPUs switch together); the rest of the period is strict LLM priority. "
       "`gang18` gives the background 9 ms of every 50 ms.")
bullet("SMT spread (-R, added in exp6, fixed in exp7).", "At slice expiry, an LLM thread whose SMT sibling also "
       "runs an LLM thread moves to a fully idle core if one exists. This path needs `SCX_OPS_ENQ_LAST`; a CPU "
       "that re-enqueues its last task must kick itself, otherwise the task can wait 1–2 s in NOHZ idle.")
para("Ablation and control variants share the code: `-L` disables locality, `-P` disables preemption, `-S` "
     "keeps a waking thread on an idle previous CPU even if its SMT sibling is busy, and `-C` prefers fully idle "
     "cores. `scx_prio` is strict two-class priority with preemption but without locality or aging (background "
     "lag 1 s), and `scx_fifo` is a single global FIFO—sched_ext with no policy at all. During exp6 we found that "
     "an empty background queue made `bg_overdue()` return true ((u64)−1 compared as \"before\"), which disabled "
     "`keep_local`; exp7 re-ran the affected cells after the fix and found no measurable change (§5.10).")
table("Schedulers and configurations compared.",
      ["Name", "Class", "Priority for LLM", "Preemption", "Locality", "Starvation control"],
      [["eevdf", "EEVDF (default)", "none (fair share)", "normal wakeup preemption", "kernel default", "fair share"],
       ["eevdf_nice", "EEVDF", "nice −10 (+ autogroup)", "normal", "kernel default", "fair share"],
       ["eevdf_rt", "SCHED_RR", "real-time, chrt -r 50", "immediate", "kernel default", "RT throttling only"],
       ["scx_fifo", "sched_ext", "none (one FIFO)", "none", "none", "FIFO"],
       ["scx_prio", "sched_ext", "strict two-class", "kick remote CPU", "none", "background lag 1 s"],
       ["scx_llm", "sched_ext", "two-class EDF", "in place on prev CPU", "soft", "aging, bg_lag 20 ms"],
       ["scx_llm -l 5/80", "sched_ext", "two-class EDF", "in place", "soft", "aging, bg_lag 5 / 80 ms"],
       ["scx_llm -G 10/18", "sched_ext", "two-class, time windows", "in place", "soft", "gang windows 10% / 18%"],
       ["scx_llm -R / -S / -C", "sched_ext", "two-class EDF", "in place", "soft + SMT spread / sticky / idle core",
        "aging"],
       ["scx_llm -L / -P", "sched_ext", "two-class EDF", "in place / none", "none / soft", "aging"]],
      [2.6, 2.0, 2.9, 2.8, 2.9, 3.0],
      notes="Additional EEVDF baselines in exp2: eevdf_nice_noag (nice −10 with autogroup disabled) and eevdf_cgw "
            "(cgroup cpu.weight 10000 vs. 100). Neither differed from plain EEVDF.",
      bold_rows=(6,))

# ------------------------------------------------------------------ 4 Methodology
h1("4. Experimental Methodology")
h2("4.1 Testbed and workload")
table("Experimental configuration.",
      ["Item", "Setting"],
      [["CPU", "Intel Core i9-14900K (8 P-cores with SMT + 16 E-cores, 32 threads, hybrid); governor performance"],
       ["GPU / memory", "NVIDIA RTX 5080 (used only in exp6, -ngl 99) / 62 GB"],
       ["Kernel", "Linux 7.0.0-38 (exp1–exp4), 7.0.0-42 (exp5–exp9), CONFIG_SCHED_CLASS_EXT=y, autogroup on"],
       ["Model / runtime", "Qwen2.5-0.5B-Instruct Q4_K_M; llama.cpp build cdc0642 (OpenMP, libgomp 14.2.0); "
                           "llama-server -t = #CPUs, -np 4, ctx 4096"],
       ["CPU set", "P-cores, one hardware thread each: 8 CPUs (exp1–exp4), 7 CPUs from exp5 (CPU 4/5 taken offline "
                   "after instability); SMT runs use both siblings (14–16 logical CPUs)"],
       ["Requests", "prompt 128 tokens, 64 output tokens; single: 20 requests at concurrency 1; multi: 48 requests "
                    "at concurrency 4; 2 warm-up requests"],
       ["Interference", "stress-ng --cpu N --cpu-method matrixprod with N = #CPUs (exp2 also: parallel build of "
                        "llama.cpp); started in its own session at nice 0"],
       ["Wait mode", "GOMP_SPINCOUNT = 1 (sleeping) or 300000 (spinning), set explicitly from exp4 on"],
       ["Repetitions", "3 per cell, scheduler order randomized with a fixed seed; values are medians, "
                       "ranges are min–max over repetitions"]],
      [3.2, 13.2])
para("Four scenarios are used throughout: **single** (one client), **multi** (four concurrent clients), "
     "**interference** (one client plus background load) and **interference_multi** (four clients plus "
     "background load). Collapsing cells (EEVDF and scx_fifo under interference in exp9) ran with 5 and 12 "
     "requests instead of 20 and 48, because one repetition otherwise takes more than an hour.")
h2("4.2 Metrics")
para("LLM-side metrics come from a streaming client: throughput (generated tokens per wall-clock second), TTFT, ITL "
     "and end-to-end latency with P50/P95/P99. Scheduler-side metrics come from `/proc` (per-thread run time, "
     "voluntary and involuntary context switches, migrations), from the CPU time obtained by the background load "
     "normalized by wall time (\"background CPUs\"), from a 20 ms sampler of where LLM threads run (how many share "
     "a CPU queue, `cpu_stacked`, or a physical core, `smt_shared`), from `nvidia-smi` and from scx_llm's own "
     "counters and wait-time histograms. Every run stores its raw JSON and a `meta.json` with kernel, library "
     "versions, `OMP_*` settings and all arguments.")
h2("4.3 Experiment history")
para("The study proceeded in nine rounds; each answered a question raised by the previous one (Table 3). Section 5 "
     "is organized by finding rather than by round; exp9 provides the final headline numbers in one configuration.")
table("Experiment rounds (1,167 runs in total, excluding smoke tests).",
      ["Round", "Date (2026)", "Question", "Main outcome"],
      [["exp1", "10-12", "Does scheduling matter at all?", "EEVDF 4.6 vs scx_llm 102 tok/s under stress; sched_ext costs 7% without load"],
       ["exp2", "10-23", "Stronger baselines, ablation, compile load", "SCHED_RR wins; locality explains scx_llm > scx_prio"],
       ["exp3", "10-24", "SMT, aging, polling", "aging never fires; locality gain holds on SMT"],
       ["(analysis)", "10-26", "Why do two machines disagree?", "libgomp hybrid spin count → sleeping vs spinning"],
       ["exp4", "11-01", "Both wait modes on one host; -S", "regimes reproduced; aging fires only when spinning, costs 60%"],
       ["exp5", "12-03", "Gang aging, bg_lag sweep, SMT sampling", "gang +71% over per-task aging; SMT stacking"],
       ["exp6", "12-04", "SMT spread, GPU offload", "-R barely fired (bug); GPU: priority +30–39%, gang hurts"],
       ["exp7", "12-05", "Fixed -R, bg_overdue fix", "SMT gap 22% → 6% with spinning workers; baselines unchanged"],
       ["exp8", "12-06", "-R and gang under SMT-full load", "-R no gain, −6 to −9% sleeping; gang hurts with spare CPUs"],
       ["exp9", "12-06", "Final table incl. scx_fifo control", "fixed cost and collapse attributed; exp7 reproduced within 2%"]],
      [1.6, 1.8, 5.3, 7.9])

# ------------------------------------------------------------------ 5 Results
h1("5. Results")
h2("5.1 Without interference: the cost of sched_ext")
b1, b3 = x9("spin1", "single", "eevdf")["t"], x9("spin1", "multi", "eevdf")["t"]
para("Without background load there is little for a policy to decide: almost every LLM wakeup finds an idle CPU. "
     "Figure 3 compares each scheduler with EEVDF in exp9. With *spinning* workers all schedulers are within "
     "about 2% on one client, and with four clients every scheduler is at or above EEVDF, whose own repetitions "
     "vary between 284 and 313 tok/s. With *sleeping* workers every sched_ext variant—including the policy-free "
     "`scx_fifo`—loses 4–5% on one client and 14–17% on four clients. Because the FIFO control loses as much as the "
     "full policy, this is a fixed cost of the sched_ext wakeup path and not of any policy decision.")
figure("f05_no_interference", "No interference (exp9, 7 P-cores). Left: throughput relative to EEVDF; bars show "
       "medians, whiskers min–max of three repetitions. Right: single-client throughput versus LLM thread "
       "migrations per second (circles: sleeping; squares: spinning).")
para("The right panel shows the symptom. With sleeping workers, the three sched_ext schedulers migrate LLM threads "
     f"{f1(x9('spin1','single','scx_fifo')['mig_s'])}–{f1(x9('spin1','single','scx_prio')['mig_s'])} times per second, "
     f"EEVDF {f1(x9('spin1','single','eevdf')['mig_s'])} times. On SMT runs (exp3–exp7) the contrast is larger: about "
     "160,000–215,000 migrations per second against 60–80 for EEVDF, and a 17–23% loss. We attribute this to the "
     "default idle-CPU selection, which prefers a fully idle core and therefore moves a waking worker away from its "
     "previous CPU. The `-S` (sticky) variant of exp4 tested this directly: it reduced migrations on SMT from "
     "209,610 to 29 per second but recovered only 3–6% of throughput. The remaining cost therefore scales with the "
     "wakeup rate (about 450,000 per second), not with the migrations themselves; we could not isolate it further "
     "without kernel-level profiling. With spinning workers there are few wakeups and the cost disappears.")
table("Throughput (tok/s) without interference (exp9, 7 P-cores; median of 3, range in parentheses).",
      ["Scheduler", "sleeping, single", "sleeping, multi", "spinning, single", "spinning, multi", "ITL P99 (ms), spinning single"],
      [[s] + [f"{f1(x9(m, sc, s)['t'])} ({f1(x9(m, sc, s)['lo'])}–{f1(x9(m, sc, s)['hi'])})"
              for m, sc in (("spin1", "single"), ("spin1", "multi"), ("spin300000", "single"), ("spin300000", "multi"))]
       + [f1(x9("spin300000", "single", s)["itl99"])]
       for s in ["eevdf", "eevdf_nice", "eevdf_rt", "scx_fifo", "scx_prio", "scx_llm"]],
      [2.3, 2.8, 2.8, 2.8, 2.8, 2.9],
      notes="SCHED_RR's ITL P99 of 99.9 ms with spinning workers is its 100 ms round-robin quantum (§5.3).")

h2("5.2 Under interference: priority is necessary, and sched_ext alone is not enough")
para("Figure 4 is the central result. With a CPU-bound background job on every CPU, EEVDF gives the LLM almost "
     f"nothing: {f1(x9('spin1','interference','eevdf')['t'])} tok/s with sleeping workers and "
     f"{f1(x9('spin300000','interference','eevdf')['t'])} tok/s with spinning workers, with an ITL P99 of "
     f"{f1(x9('spin1','interference','eevdf')['itl99'])} ms and {f1(x9('spin300000','interference','eevdf')['itl99'])} ms. "
     f"`scx_fifo` collapses as well ({f1(x9('spin1','interference','scx_fifo')['t'])} and "
     f"{f1(x9('spin300000','interference','scx_fifo')['t'])} tok/s), so loading a sched_ext scheduler does not help by "
     "itself; every gain below comes from the policy. Every scheduler that gives the LLM priority with immediate "
     f"preemption restores most of the uncontended throughput: SCHED_RR "
     f"{f1(x9('spin1','interference','eevdf_rt')['t'])}/{f1(x9('spin300000','interference','eevdf_rt')['t'])} tok/s, "
     f"scx_prio {f1(x9('spin1','interference','scx_prio')['t'])}/{f1(x9('spin300000','interference','scx_prio')['t'])} and "
     f"scx_llm {f1(x9('spin1','interference','scx_llm')['t'])}/{f1(x9('spin300000','interference','scx_llm')['t'])} "
     "(sleeping/spinning; scx_llm's lower spinning value is the price of its aging, §5.5). Weights are not enough: nice −10 is no better than EEVDF when workers sleep "
     f"({f1(x9('spin1','interference','eevdf_nice')['t'])} tok/s) and erratic when they spin "
     f"({f1(x9('spin300000','interference','eevdf_nice')['lo'])}–{f1(x9('spin300000','interference','eevdf_nice')['hi'])} tok/s "
     "across repetitions; 26–144 tok/s across exp4–exp9).")
figure("f03_interference", "Throughput under stress-ng interference (exp9; log scale; whiskers min–max). Hatched "
       "cells ran with fewer requests because they collapse.")
para("The two regimes fail for different reasons. With sleeping workers each barrier wakes seven threads; under "
     "EEVDF a woken worker joins a run queue behind a CPU-bound task and waits for its turn, and a higher weight does "
     "not shorten that wait, so ITL plateaus at about 690 ms in every run since exp1. With spinning workers the "
     "LLM does receive half the CPU time (the background obtains only "
     f"{f1(x9('spin300000','interference','eevdf')['bg_cpus'])} of 7 CPUs), but the workers burn it spinning at the "
     "barrier while one preempted straggler holds everyone back; ITL rises to more than 2 s.")
mk = lambda m, s: x9(m, "interference", s)
table("LLM performance and background share under interference (exp9, 7 P-cores, one client).",
      ["Scheduler", "tok/s", "ITL P99 (ms)", "TTFT P99 (ms)", "BG CPUs", "tok/s", "ITL P99 (ms)", "TTFT P99 (ms)", "BG CPUs"],
      [["", "sleeping", "", "", "", "spinning", "", "", ""]] +
      [[s] + sum(([f1(mk(m, s)["t"]), f1(mk(m, s)["itl99"]), f1(mk(m, s)["ttft99"]), f"{mk(m, s)['bg_cpus']:.2f}"]
                  for m in ("spin1", "spin300000")), [])
       for s in ["eevdf", "eevdf_nice", "eevdf_rt", "scx_fifo", "scx_prio", "scx_llm"]],
      [2.2, 1.5, 1.8, 1.9, 1.4, 1.5, 1.8, 1.9, 1.4],
      notes="BG CPUs: CPU time obtained by stress-ng divided by wall time (7 CPUs available). eevdf and scx_fifo: "
            "5 requests per repetition. Four-client results (interference_multi) follow the same order; see Figure 4 "
            "and Appendix A.",
      bold_rows=(1,))

h2("5.3 Tail latency and token delivery")
para("Throughput hides how tokens arrive. Figure 5 shows the distribution of inter-token gaps. With sleeping "
     "workers, SCHED_RR, scx_llm and scx_prio all deliver tokens at a steady 8–14 ms. With spinning workers, "
     "SCHED_RR produces a bimodal stream: about 70% of gaps are below 0.1 ms and the rest cluster at multiples of the "
     "100 ms round-robin quantum. The worker team runs until the quantum expires while the HTTP thread that streams "
     "tokens waits, then a burst of buffered tokens is flushed. The ITL P99 of SCHED_RR is therefore 99.9 ms in every "
     "single-client cell in which spinning workers fill all P-cores, with or without background load (Table 4), and "
     "43–100 ms with four clients; with spare logical CPUs (exp8) the effect disappears. scx_prio keeps a regular 6–15 ms cadence "
     f"(ITL P99 {f1(x9('spin300000','interference','scx_prio')['itl99'])} ms under interference, "
     f"{f1(x9('spin300000','interference_multi','scx_prio')['itl99'])} ms with four clients versus "
     f"{f1(x9('spin300000','interference_multi','eevdf_rt')['itl99'])} ms for SCHED_RR). For an interactive chat, "
     "a 100 ms stutter is visible, so this is a qualitative advantage of a policy that schedules in 5 ms slices.")
figure("f06_itl_cdf", "Distribution of inter-token gaps under interference, one client (exp9). Dashed line: "
       "SCHED_RR's 100 ms quantum.")

h2("5.4 Where the advantage of scx_llm over plain priority comes from")
ab = lambda s, sc="interference": cell("exp2_stress", sc, s)
para("With sleeping workers, scx_llm beats scx_prio by 32% with one client and 41% with four (exp2, Figure 6). "
     "Disabling locality (`-L`) makes scx_llm identical to scx_prio within 0.3% in every cell, so locality explains "
     "the whole gap; disabling preemption (`-P`) leaves 39.9 tok/s, half of scx_prio. The scheduler's counters show the "
     f"mechanism: in scx_llm {f1(ab('scx_llm')['c_preempt_local_s'])} LLM enqueues per second preempt the "
     f"background task on the thread's own previous CPU and only {f1(ab('scx_llm')['c_preempt_remote_s'])} kick a "
     f"remote CPU, whereas scx_prio kicks a remote CPU {f1(ab('scx_prio')['c_preempt_remote_s'])} times per second "
     f"and migrates LLM threads {f1(ab('scx_prio')['mig_s'])} times per second (scx_llm: {f1(ab('scx_llm')['mig_s'])}).")
para("Locality does not make the computation more efficient—tokens per CPU-second granted to the LLM are 16.7 for "
     "scx_llm, 18.6 for scx_prio and 20.3 for SCHED_RR. It wins *more CPU* for the LLM: preempting in place "
     "completes the handover on the CPU where the wakeup happens, while a remote kick leaves a window in which the "
     f"background task runs on. The background therefore keeps {ab('scx_prio')['bg_cpus']:.2f} of 8 CPUs under "
     f"scx_prio but only {ab('scx_llm')['bg_cpus']:.2f} under scx_llm. The same holds on 16 SMT CPUs (exp3: 88.6 vs. "
     "64.0 tok/s) and under a compile workload (exp2_compile: 103.2 vs. 94.2 tok/s). With spinning workers there "
     "are no wakeups to place, and locality has no effect (exp4: scx_llm 59.1 vs. -L 59.6 tok/s under interference, "
     "148.5 vs. 148.8 without).")
figure("f07_ablation", "Ablation under stress-ng (exp2, 8 P-cores, sleeping workers). Solid: one client; hatched: "
       "four clients.")
table("Ablation and scheduler internals (exp2, stress-ng, 8 P-cores, one client).",
      ["Scheduler", "tok/s", "tok/s (4 clients)", "ITL P99 (ms)", "BG CPUs", "LLM migr./s", "preempt local/s", "preempt remote/s"],
      [[s, f1(ab(s)["t"]), f1(ab(s, "interference_multi")["t"]), f1(ab(s)["itl99"]), f"{ab(s)['bg_cpus']:.2f}",
        f1(ab(s)["mig_s"]), f1(ab(s).get("c_preempt_local_s", 0)) if "c_preempt_local_s" in ab(s) else "—",
        f1(ab(s).get("c_preempt_remote_s", 0)) if "c_preempt_remote_s" in ab(s) else "—"]
       for s in ["eevdf", "eevdf_rt", "scx_prio", "scx_llm_noloc", "scx_llm_nopreempt", "scx_llm"]],
      [2.9, 1.4, 2.0, 1.8, 1.5, 2.1, 2.3, 2.4], bold_rows=(6,))

h2("5.5 Starvation and aging: per-task aging fails, gang aging works")
para("In exp1–exp3 the `starve_guard` counter never moved: sleeping workers leave idle gaps, so the background "
     "always finds CPU time. Spinning workers never leave the CPU voluntarily, and here aging fires "
     f"({f1(a7('spin300000','interference','scx_llm')['starve_s'])} protections per second). The result is expensive: "
     f"scx_llm with the default `bg_lag` of 20 ms reaches {f1(a7('spin300000','interference','scx_llm')['t'])} tok/s "
     f"against {f1(a7('spin300000','interference','scx_prio')['t'])} for scx_prio, while giving the background "
     f"{a7('spin300000','interference','scx_llm')['bg_cpus']:.2f} instead of "
     f"{a7('spin300000','interference','scx_prio')['bg_cpus']:.2f} CPUs. Aging preempts one worker at a time for a "
     "full slice; the other six spin at the next barrier until it returns, so every CPU-millisecond given to the "
     "background costs the LLM several. Figure 7 shows the dose-response: the knob trades LLM throughput for "
     "background share monotonically, but at a poor exchange rate.")
figure("f09_bg_lag", "Per-task aging with spinning workers (exp7, interference): bg_lag sweep. Dotted: scx_prio.")
para("Gang aging changes how the background's time is given, not how much. When the background gets the first 9 ms "
     "of every 50 ms on all CPUs at once, all workers stop together and nobody spins for a missing peer. At "
     f"essentially the same background share ({a7('spin300000','interference','scx_llm_gang18')['bg_cpus']:.2f} vs. "
     f"{a7('spin300000','interference','scx_llm')['bg_cpus']:.2f} CPUs), gang aging delivers "
     f"{f1(a7('spin300000','interference','scx_llm_gang18')['t'])} instead of "
     f"{f1(a7('spin300000','interference','scx_llm')['t'])} tok/s (+72%) with one client and "
     f"{f1(a7('spin300000','interference_multi','scx_llm_gang18')['t'])} instead of "
     f"{f1(a7('spin300000','interference_multi','scx_llm')['t'])} (+84%) with four. In Figure 8 it lies on the "
     "Pareto frontier between strict priority (scx_prio, SCHED_RR) and starvation-free sharing, and it dominates "
     "every per-task aging setting that gives the background a comparable share. SCHED_RR and scx_prio sit at the "
     "other end of the frontier: they maximize LLM throughput and leave the background 0.4–0.6 CPUs, with no knob "
     "to change that other than the kernel's RT throttling.")
figure("f08_aging_pareto", "LLM throughput versus CPU obtained by the background (exp7, spinning workers, 7 P-cores; "
       "EEVDF from exp9). The arrow marks the move from per-task aging to gang aging. The vertical bar on "
       "EEVDF nice −10 is its range over repetitions.")
table("Aging variants with spinning workers under interference (exp7, 7 P-cores).",
      ["Scheduler", "tok/s", "ITL P99 (ms)", "BG CPUs", "starve_guard/s", "tok/s", "BG CPUs"],
      [["", "one client", "", "", "", "four clients", ""]] +
      [[s, f1(a7("spin300000", "interference", s)["t"]), f1(a7("spin300000", "interference", s)["itl99"]),
        f"{a7('spin300000','interference',s)['bg_cpus']:.2f}",
        f1(a7("spin300000", "interference", s).get("starve_s", 0)) if "starve_s" in a7("spin300000", "interference", s) else "—",
        f1(a7("spin300000", "interference_multi", s)["t"]), f"{a7('spin300000','interference_multi',s)['bg_cpus']:.2f}"]
       for s in ["eevdf_nice", "eevdf_rt", "scx_prio", "scx_llm_lag80", "scx_llm", "scx_llm_lag5", "scx_llm_gang10",
                 "scx_llm_gang18"]],
      [3.0, 1.6, 2.1, 1.7, 2.4, 1.8, 1.7],
      notes="scx_llm = bg_lag 20 ms. eevdf_nice ranges 29.7–40.5 (one client) and 58.4–89.3 tok/s (four clients).",
      bold_rows=(1, 9))
para("Gang aging is not universally better. Figure 9 compares it with per-task aging in every configuration where "
     "both ran. It wins only when the LLM saturates every CPU with spinning workers—the case where per-task aging "
     "fires and triggers straggler amplification. With sleeping workers the background already gets time through "
     "idle gaps, so the gang window is an extra 18% taken from the LLM (−17%); with 14 logical CPUs for 7 LLM "
     "threads (exp8) or with GPU offload (exp6) the background already has spare CPUs, and the gang window only "
     "costs throughput (−13% to −17%) and latency (ITL P99 8.7 vs. 1.7 ms on the GPU). Gang aging is therefore a "
     "mode to switch on when spinning workers saturate the CPUs, not a default.")
figure("f10_gang_regimes", "Gang aging (18%) relative to per-task aging (scx_llm) across configurations; "
       "labels give scx_llm → gang tok/s.", 14.0)

h2("5.6 SMT placement")
sm = lambda m, sc, s: cell(f"exp7_smt_{m}", sc, s)
para("When the seven workers may use both SMT siblings of seven cores (14 logical CPUs, no background), EEVDF's "
     "load balancer spreads them one per core. sched_ext's default selection does not undo stacking for "
     "threads that never sleep, and with spinning workers about one LLM thread on average shared its core with "
     f"another ({sm('spin300000','multi','scx_llm')['smt_shared']:.2f}), costing 23% against EEVDF with four clients. "
     f"The `-R` spread moves such a thread at slice expiry; it needs only about 100 moves per run, lowers sharing "
     f"to {sm('spin300000','multi','scx_llm_spread')['smt_shared']:.2f} and raises throughput from "
     f"{f1(sm('spin300000','multi','scx_llm')['t'])} to {f1(sm('spin300000','multi','scx_llm_spread')['t'])} tok/s "
     f"(+23%; EEVDF {f1(sm('spin300000','multi','eevdf')['t'])}). Figure 10 shows that core sharing orders "
     "throughput across all schedulers, including SCHED_RR, which stacks the most (1.9) and is the slowest with "
     "spinning workers on SMT. With sleeping workers `-R` never fires (no slice expires) and the remaining 17–23% gap "
     "is the wakeup cost of §5.1.")
figure("f11_smt_spread", "SMT placement without background (exp7, 7 cores / 14 logical CPUs). Right: mean number of "
       "LLM threads that share a physical core with another LLM thread (20 ms samples).")
para(f"`-R` is a no-background feature. Under SMT-full interference (exp8, 14 stress-ng jobs) no core is ever idle, "
     f"the spread path fires 0–10 times per run, and it brings no gain with spinning workers "
     f"({f1(cell('exp8_spin300000','interference','scx_llm_spread')['t'])} vs. "
     f"{f1(cell('exp8_spin300000','interference','scx_llm')['t'])} tok/s). With sleeping workers it costs 9% "
     f"({f1(cell('exp8_spin1','interference','scx_llm_spread')['t'])} vs. {f1(cell('exp8_spin1','interference','scx_llm')['t'])}) "
     "and doubles ITL P99 although it does not spread at all, so the cost comes from `SCX_OPS_ENQ_LAST`, which -R "
     "requires; we did not isolate the mechanism. Figure 11 also shows that EEVDF collapses again "
     f"({f1(cell('exp8_spin1','interference','eevdf')['t'])}–{f1(cell('exp8_spin300000','interference_multi','eevdf')['t'])} tok/s), "
     "and that with spinning workers scx_llm and scx_prio beat SCHED_RR here (124 vs. 118 tok/s; with four clients "
     "241 vs. 219 tok/s and ITL P99 18 vs. 71 ms).")
figure("f12_smt_full", "SMT-full interference (exp8): 7 LLM threads and 14 stress-ng jobs on 14 logical CPUs.")

h2("5.7 GPU offload")
gp = lambda sc, s: cell("exp6_gpu_spin1", sc, s)
para("With the whole model on the RTX 5080 (`-ngl 99`) a single CPU thread drives the GPU, so the wait mode is "
     "irrelevant and every scheduler reaches 672–683 tok/s without load (Figure 12). Interference still hurts: "
     f"under EEVDF throughput drops to {f1(gp('interference','eevdf')['t'])} tok/s (−23%), GPU utilization from 68% "
     f"to {gp('interference','eevdf')['gpu_util']:.0f}%, and ITL P99 rises to {gp('interference','eevdf')['itl99']:.1f} ms. "
     f"Priority scheduling restores full speed ({f1(gp('interference','scx_llm')['t'])} tok/s for scx_llm, "
     f"{f1(gp('interference','eevdf_rt')['t'])} for SCHED_RR) at almost no cost to the background, which still "
     f"receives {gp('interference','scx_llm')['bg_cpus']:.1f} of 7 CPUs. With four clients scx_llm reaches "
     f"{f1(gp('interference_multi','scx_llm')['t'])} tok/s against {f1(gp('interference_multi','eevdf')['t'])} for EEVDF "
     "(+39%). This is the setting closest to the proposal's motivation (CPU delays starving a GPU): one latency-"
     "critical feeder thread, a mostly idle CPU budget, and priority that is nearly free.")
figure("f13_gpu", "GPU offload (exp6, -ngl 99, sleeping workers; the spinning case is within 2%). Right: ITL P99 "
       "under interference.")

h2("5.8 Cross-machine validation")
para("An independent run on our second machine, an AMD Ryzen 7 7700 (16 threads, same software), initially contradicted the "
     "desktop (Table 8): nice −10 worked there and scx_llm was no better than scx_prio. Both observations are "
     "exactly the spinning regime of §5.2–§5.5, which the desktop reproduces once `GOMP_SPINCOUNT=300000` is set "
     "(exp4: EEVDF 0.5 tok/s and ITL P99 2.3 s; scx_llm with -L equal to scx_llm). The discrepancy is therefore "
     "explained by the wait mode, not by the hardware vendor.")
table("Interference throughput (tok/s) on both machines before the wait mode was controlled.",
      ["Scheduler", "i9-14900K (exp2, sleeping)", "Ryzen 7 7700 (second machine, spinning)"],
      [["eevdf", "2.4", "1.1"], ["eevdf_nice", "2.7 (exp1)", "73.2"], ["scx_prio", "79.0", "83.1"],
       ["scx_llm", "103.7", "83.2"], ["EEVDF ITL P99", "690 ms", "2,185 ms"]],
      [4.0, 5.0, 5.4])
para("We then repeated exp4 on the Ryzen with the wait mode set explicitly (8 CPUs, one per core; means of three "
     "repetitions). With sleeping workers, scx_llm beats scx_prio by 36% with one client (67.4 vs. 49.5 tok/s) and "
     "39% with four (182 vs. 131), and -L removes the gain (49.4 and 131), matching the 32–41% of §5.4. With "
     "spinning workers, locality has no clear effect (38.9 vs. 39.2 tok/s with -L, one client) and per-task aging "
     "costs 62% against scx_prio (38.9 vs. 101.5), matching the 60% of §5.5. Both mechanisms thus follow the wait "
     "mode on both machines.")

h2("5.9 Background workload realism")
para("stress-ng is a worst case: it never sleeps. With a parallel compile of llama.cpp as background (exp2_compile), "
     "EEVDF keeps 59.9 tok/s because the build leaves idle gaps, but the ordering is unchanged: SCHED_RR 122.9, "
     "scx_llm 103.2, scx_prio 94.2, and nice/cgroup weights indistinguishable from EEVDF (58.9–59.8).")

h2("5.10 Reproducibility")
para("Configurations repeated in later rounds agree closely (Figure 13): across 36 shared cells, exp7 versus exp9 "
     "and exp5 versus exp7 differ by a median of 0.6%; the largest deviation (11%) is in a cell running at 5–6 tok/s. "
     "The bg_overdue fix between exp6 and exp7 therefore changed no baseline, and the gang and bg_lag cells of exp7 "
     "can be combined with exp9 in one table. Earlier rounds (exp1–exp4, 8 CPUs, kernel 7.0.0-38) are not "
     "numerically comparable with exp5–exp9 (7 CPUs) but show the same orderings. EEVDF with nice −10 is the one "
     "unstable configuration; it is bimodal with spinning workers and is reported with ranges.")
figure("f14_repro", "Throughput of the same cell in two rounds run on different days (log–log). Grey band: ±5%.", 9.0)

# ------------------------------------------------------------------ 6 Discussion
h1("6. Discussion")
h2("6.1 Answer to the research question")
para("**Is local LLM inference sensitive to the CPU scheduling policy?** Under contention, extremely: the same "
     "request stream runs at 0.5–6 tok/s or at 100–150 tok/s depending only on the scheduler, and ITL P99 differs "
     "by two orders of magnitude. Without contention, hardly: spinning workers run equally fast under every "
     "scheduler, and the only difference with sleeping workers is a 4–17% cost of the sched_ext path.")
para("**Can a policy designed around LLM characteristics do better?** The decisive characteristic is the barrier: "
     "the request runs at the speed of the slowest worker. Every mechanism that helps does so by protecting the "
     "worker team as a whole: immediate preemption (necessary in every configuration), in-place preemption on the "
     "previous CPU (sleeping workers), gang-wise rather than task-wise sharing with the background (spinning "
     "workers that saturate the CPUs), and one worker per physical core (spinning workers on SMT). Table 9 maps "
     "these mechanisms to the conditions under which they pay off.")
table("Which mechanism helps where (✓ = gain, ✗ = loss, — = no effect).",
      ["Mechanism", "Sleeping workers", "Spinning workers", "GPU offload", "Evidence"],
      [["Priority + immediate preemption", "✓ 13–50×", "✓ 150–300×", "✓ +31–39%", "exp1–exp9"],
       ["Higher weight (nice, cpu.weight)", "— (= EEVDF)", "✓ but unstable", "✓ unstable", "exp2, exp4, exp9"],
       ["Soft locality (in-place preemption)", "✓ +32–41%", "—", "—", "exp2 ablation, exp4"],
       ["Per-task aging (bg_lag)", "— (never fires)", "✗ −60% (fires)", "—", "exp3–exp5, exp7"],
       ["Gang aging", "✗ −17%", "✓ +72–84% vs. aging", "✗ −14%", "exp5–exp8"],
       ["SMT spread (-R)", "— / ✗ −9% under load", "✓ +23% (no load)", "n/a", "exp7, exp8"],
       ["Sticky wakeup (-S)", "✓ +3–6% (SMT)", "✗ −3 to −4% (SMT)", "n/a", "exp4"],
       ["sched_ext itself (scx_fifo)", "✗ −4 to −17%", "— (no load); collapse under load", "—", "exp1, exp9"]],
      [4.6, 2.9, 3.6, 2.3, 3.0])
h2("6.2 scx_llm versus SCHED_RR")
para("A one-line `chrt -r 50` is the strongest baseline we found. With sleeping workers it beats scx_llm by "
     "6–19% in every interference cell, because it pays neither the sched_ext wakeup cost nor any aging. The case "
     "for a dedicated policy rests on what SCHED_RR cannot do: (1) with spinning workers its 100 ms quantum turns "
     "the token stream into bursts (ITL P99 99.9 ms with one client even without load, 71–100 ms with four clients "
     "under load versus 18–24 ms for scx_prio/scx_llm); (2) it gives the background only what the LLM leaves and has no knob other than the "
     "system-wide RT throttling, whereas scx_llm offers bg_lag and gang windows to choose a point on the Pareto "
     "frontier; (3) it stacks spinning workers on SMT siblings (1.9 shared, −25% against EEVDF) where -R spreads "
     "them; and (4) it runs the LLM at real-time priority, so a runaway LLM process can stall the system, while a "
     "faulty sched_ext scheduler is unloaded automatically. If the only goal is throughput of one model with "
     "sleeping workers, SCHED_RR is enough; a dedicated policy is justified when latency regularity, background "
     "progress or SMT placement matter.")
h2("6.3 Threats to validity")
bullet("One machine and one model.", "All headline numbers come from an i9-14900K with a 0.5B-parameter model; "
       "larger models shift the balance between compute and synchronization. The Ryzen runs support the regime "
       "explanation, not the absolute numbers.")
bullet("Synthetic background.", "stress-ng never sleeps and has no cache footprint of interest. The compile "
       "workload gives the same ordering, but real mixed workloads were not tested, and background *progress* was "
       "measured as CPU share, not as completed work.")
bullet("Sample size.", "Three repetitions per cell; TTFT and end-to-end P99 rest on 20 (or 5 in collapse cells) "
       "requests per run, ITL P99 on about 1,200 gaps. Throughput ranges are narrow (mostly < 3%), so orderings are "
       "reliable, but small differences in tail latency should not be over-interpreted.")
bullet("Changing CPU count.", "One P-core was taken offline after exp4 because of instability, so exp5–exp9 use 7 "
       "CPUs and are not directly comparable with exp1–exp4.")
bullet("Unexplained costs.", "The per-wakeup cost of sched_ext with sleeping workers and the cost of "
       "SCX_OPS_ENQ_LAST under load were measured but not explained at the instruction level.")

# ------------------------------------------------------------------ 7 Conclusion
h1("7. Conclusion and Future Work")
para("Local LLM inference on a CPU is a barrier-synchronized team workload, and CPU scheduling decides its "
     "performance under contention. Priority with immediate preemption is the indispensable mechanism; beyond it, the "
     "right additional mechanism depends on whether workers sleep or spin at barriers—a choice made implicitly by "
     "libgomp from the CPU model. scx_llm demonstrates three policy contributions that a generic scheduler lacks: "
     "in-place preemption for sleeping workers (+32–41% over priority alone), gang aging that bounds starvation "
     "without straggler amplification (+72–84% over per-task aging), and SMT spreading for spinning workers (+23%). "
     "A plain SCHED_RR remains competitive for raw throughput, so the case for a dedicated policy is about tail "
     "latency, starvation control and placement rather than peak tokens per second.")
para("Three extensions follow directly: (1) detect the wait mode at run time from the workers' voluntary "
     "context-switch rate and switch between locality, gang aging and spreading automatically; (2) remove the "
     "per-wakeup cost of the sched_ext path for sleeping workers, for example with a custom idle-CPU selection "
     "that does not migrate; and (3) evaluate larger models, GPU-CPU split inference and realistic background "
     "services, measuring background progress rather than CPU share.")

# ------------------------------------------------------------------ References
h1("References")
refs = [
    "Linux kernel documentation, \"Extensible Scheduler Class,\" Documentation/scheduler/sched-ext.rst.",
    "I. Stoica and H. Abdel-Wahab, \"Earliest Eligible Virtual Deadline First: A Flexible and Accurate Mechanism "
    "for Proportional Share Resource Allocation,\" Technical Report TR-95-22, Old Dominion University, 1995.",
    "sched-ext/scx: sched_ext schedulers and tools, https://github.com/sched-ext/scx.",
    "ggml-org/llama.cpp: LLM inference in C/C++, https://github.com/ggml-org/llama.cpp.",
    "GNU Offloading and Multi Processing Runtime Library (libgomp), GCC 14 source, "
    "libgomp/config/linux/x86/spincount.h.",
    "Qwen Team, \"Qwen2.5 Technical Report,\" arXiv:2412.15115, 2024.",
    "C. I. King, stress-ng, https://github.com/ColinIanKing/stress-ng.",
    "Meta, report on applying sched_ext to an AI training GPU fleet, Linux Plumbers Conference 2025 (as cited "
    "in the project proposal).",
]
for i, r_ in enumerate(refs, 1):
    p = doc.add_paragraph(); spacing(p, None, 40, 252); p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.left_indent = Cm(0.7); p.paragraph_format.first_line_indent = Cm(-0.7)
    runs(p, f"[{i}] " + r_, size=10)

# ------------------------------------------------------------------ Appendix A: full exp9
p = doc.add_paragraph(); p.add_run().add_break(WD_BREAK.PAGE)
h1("Appendix A. Full exp9 Results")
para("Medians of three repetitions with min–max ranges; ITL and TTFT in milliseconds; BG = background CPUs; "
     "migr. = LLM migrations per second. Spinning: GOMP_SPINCOUNT=300000; sleeping: 1.")
rows, mids = [], []
for m, ml in (("spin1", "sleeping"), ("spin300000", "spinning")):
    for sc in ("single", "multi", "interference", "interference_multi"):
        mids.append(len(rows) + 1)
        for s in ["eevdf", "eevdf_nice", "eevdf_rt", "scx_fifo", "scx_prio", "scx_llm"]:
            c = x9(m, sc, s)
            rows.append([f"{ml}, {sc}" if s == "eevdf" else "", s, f"{f1(c['t'])} ({f1(c['lo'])}–{f1(c['hi'])})",
                         f1(c["itl50"]), f1(c["itl99"]), f1(c["ttft99"]), f"{c['bg_cpus']:.2f}", f1(c["mig_s"])])
table("All exp9 cells (7 P-cores).", ["Mode, scenario", "Scheduler", "tok/s", "ITL P50", "ITL P99", "TTFT P99", "BG", "migr./s"],
      rows, [3.6, 2.1, 3.4, 1.4, 1.5, 1.6, 1.1, 1.8], mid_rules=tuple(mids[1:]),
      notes="eevdf and scx_fifo under interference: 5 (one client) or 12 (four clients) requests per repetition.")

# ------------------------------------------------------------------ Appendix B: reproduction
h1("Appendix B. Data and Reproduction")
para("Code: https://github.com/bobble1118/sched_ext_LLM_research, commit 74cdd7e (scheduler in `scheds/`, harness in `bench/`, one launcher per round "
     "`run_exp4.sh` … `run_exp9.sh`). Raw data: `~/workspace/sched_ext_LLM_research/results/` on the test machine "
     "(`raw/*.json`, `logs/`, `meta.json` per dataset). This report's tables and figures are generated from those "
     "files by `report/extract_results.py` (flattens all runs into `report/data/allruns.csv`), "
     "`report/prep_data.py`, `report/make_figures.py` and `report/build_report.py` (added in a later commit). A typical cell is reproduced by:")
para("`sudo .venv/bin/python bench/run_matrix.py --model models/qwen2.5-0.5b-instruct-q4_k_m.gguf --cpus pcores "
     "--omp-spin 300000 --schedulers eevdf_rt scx_prio scx_llm scx_llm_gang18 --scenarios interference "
     "interference_multi --reps 3 --out results/example`", align="left", size=9.5)

# ------------------------------------------------------------------ Appendix C: team roles
h1("Appendix C. Team Roles")
table("Role and share of work of each team member.",
      ["Member", "Role", "Share"],
      [["611415004 黃至鵬", "Research idea, experiment design and validation", "60%"],
       ["615415131 蘇家億", "Experiment execution, report preparation", "40%"]],
      [4.5, 9.0, 2.0])

doc.save(OUT)
print("wrote", os.path.abspath(OUT), "figures", FIGN[0], "tables", TABN[0])
