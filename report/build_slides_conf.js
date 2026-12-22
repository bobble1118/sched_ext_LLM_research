// 15-minute English conference deck, styled after "Workload-Aware Scheduling for Local LLMs.pptx".
// node build_slides_conf.js  -> ../final_slides_conf_en.pptx   (NODE_PATH must point at pptxgenjs)
// Data: build/chartdata.json. Every chart is a native, editable PowerPoint chart or shape group (no images).
// Notes are written in short, plain sentences for speaking (~1,600 words, ~15 min).
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const HERE = __dirname;
const RAW = JSON.parse(fs.readFileSync(path.join(HERE, "build", "chartdata.json"), "utf8"));
const D = RAW.cells, CDF = RAW.cdf;
const OUT = path.join(HERE, "..", "final_slides_conf_en.pptx");
const cell = (ds, sc, s) => {
  const c = D[`${ds}|${sc}|${s}`];
  if (!c) throw new Error(`missing ${ds}|${sc}|${s}`);
  return c;
};
const x9 = (m, sc, s) => cell(
  sc.startsWith("interference") ? ((s === "eevdf" || s === "scx_fifo") ? `exp9_collapse_${m}` : `exp9_intf_${m}`) : `exp9_base_${m}`, sc, s);
const r1 = (v) => Math.round(v * 10) / 10;
const fmt = (v) => (v >= 100 ? Math.round(v).toLocaleString("en-US") : v >= 1 ? v.toFixed(1) : v.toFixed(2));

// ---------------------------------------------------------------- style (from the reference deck)
const FONT = "Arial";
const BG = "FAFAF8", TITLE = "1A1A1A", BODY = "333333", MUTED = "6B6B6B", RULE = "1F3A5F";
const ACCENT = "257DE0", WARN = "F47230", HEAD_FILL = "1F3A5F", ROW_ALT = "F0F1F3", WAIT = "D9DCE1";
const COL = {
  eevdf: "8C8C8C", eevdf_nice: "6A4CE2", eevdf_rt: "F47230", scx_fifo: "EE7FAC", scx_prio: "00B894", scx_llm: "257DE0",
  scx_llm_noloc: "9DC8F7", scx_llm_nopreempt: "0E3D7E", scx_llm_gang18: "008A17", scx_llm_spread: "F2A600",
};
const NAME = {
  eevdf: "EEVDF", eevdf_nice: "EEVDF nice −10", eevdf_rt: "SCHED_RR", scx_fifo: "scx_fifo", scx_prio: "scx_prio",
  scx_llm: "scx_llm", scx_llm_noloc: "scx_llm −L", scx_llm_nopreempt: "scx_llm −P", scx_llm_gang18: "gang 18%",
  scx_llm_spread: "scx_llm −R",
};
const W = 13.333, MX = 0.889, CW = 11.556, TOP = 1.95; // content starts below the rule

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.author = "611415004 黃至鵬、615415131 蘇家億";
pres.title = "Workload-Aware CPU Scheduling for Local LLMs Using sched_ext";
pres.theme = { headFontFace: FONT, bodyFontFace: FONT };

let NUM = 0;
function slide(t) {
  const s = pres.addSlide();
  NUM += 1;
  s.background = { color: BG };
  s.addText(t, { x: MX, y: 0.889, w: 11.9, h: 0.52, fontFace: FONT, fontSize: 32, bold: true, color: TITLE, margin: 0, valign: "top", isTextBox: true });
  s.addShape(pres.shapes.LINE, { x: MX, y: 1.553, w: CW, h: 0, line: { color: RULE, width: 1.5 } });
  s.addText(String(NUM), { x: MX, y: 6.95, w: 0.6, h: 0.25, fontFace: FONT, fontSize: 10, color: MUTED, margin: 0, isTextBox: true });
  return s;
}
// items: "text" or {b: "bold lead", t: "rest"}
function bullets(s, items, x, y, w, h, size = 18) {
  const runs = [];
  items.forEach((it, i) => {
    const o = { bullet: { indent: 18 }, breakLine: false, fontSize: size, color: BODY };
    const last = i === items.length - 1;
    if (typeof it === "string") runs.push({ text: it, options: Object.assign(o, { breakLine: !last }) });
    else {
      runs.push({ text: it.b, options: Object.assign(o, { bold: true }) });
      runs.push({ text: it.t, options: { breakLine: !last, fontSize: size, color: BODY } });
    }
  });
  s.addText(runs, { x, y, w, h, fontFace: FONT, margin: 0, valign: "top", paraSpaceBefore: size * 0.75, lineSpacingMultiple: 1.15, isTextBox: true });
}
// numbered label under a figure or table: "Fig. N  text" / "Table N  text"
const LABEL_N = { Fig: 0, Table: 0 };
function figCap(s, t, x, y, w, kind = "Fig") {
  LABEL_N[kind] += 1;
  s.addText([{ text: `${kind === "Fig" ? "Fig." : kind} ${LABEL_N[kind]}  `, options: { bold: true } }, { text: t }],
    { x, y, w, h: 0.3, fontFace: FONT, fontSize: 12, color: BODY, align: "center", valign: "top", margin: 0, isTextBox: true });
}
function bars(s, cats, scheds, getter, x, y, w, h, o = {}) {
  const data = scheds.map((k) => ({ name: NAME[k], labels: cats.map((c) => c.label), values: cats.map((c) => getter(c, k)) }));
  s.addChart(pres.charts.BAR, data, Object.assign({
    x, y, w, h, chartColors: scheds.map((k) => COL[k]),
    barDir: "col", barGrouping: "clustered", barGapWidthPct: 60,
    catAxisLabelFontFace: FONT, valAxisLabelFontFace: FONT, legendFontFace: FONT, dataLabelFontFace: FONT, valAxisTitleFontFace: FONT,
    catAxisLabelColor: BODY, valAxisLabelColor: MUTED, catAxisLabelFontSize: 12, valAxisLabelFontSize: 11,
    valGridLine: { color: "E3E3E3", size: 0.5 }, catGridLine: { style: "none" },
    showLegend: true, legendPos: "t", legendFontSize: 12, legendColor: BODY,
    showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 9, dataLabelColor: BODY, dataLabelFormatCode: "0",
    valAxisLabelFormatCode: "0", showValAxisTitle: true, valAxisTitleColor: MUTED, valAxisTitleFontSize: 11,
  }, o));
}
function table(s, rows, x, y, w, colW, size = 14, rowH = 0.42) {
  const data = rows.map((r, i) => r.map((v, j) => ({ text: String(v), options: {
    bold: i === 0 || j === 0, color: i === 0 ? "FFFFFF" : BODY, fill: { color: i === 0 ? HEAD_FILL : (i % 2 ? "FFFFFF" : ROW_ALT) },
    align: j === 0 ? "left" : "center", valign: "middle", fontFace: FONT, fontSize: size } })));
  s.addTable(data, { x, y, w, colW, rowH, border: { type: "solid", pt: 0.5, color: "D5D8DD" }, margin: [3, 8, 3, 8] });
}
// shared look for native line / scatter charts (fresh object per call: pptxgenjs mutates options)
const chartStyle = (o) => Object.assign({
  catAxisLabelFontFace: FONT, valAxisLabelFontFace: FONT, legendFontFace: FONT, titleFontFace: FONT,
  catAxisTitleFontFace: FONT, valAxisTitleFontFace: FONT, dataLabelFontFace: FONT,
  catAxisLabelColor: BODY, valAxisLabelColor: MUTED, catAxisLabelFontSize: 11, valAxisLabelFontSize: 11,
  valGridLine: { color: "E3E3E3", size: 0.5 }, catGridLine: { style: "none" },
  showValAxisTitle: true, showCatAxisTitle: true, valAxisTitleColor: MUTED, catAxisTitleColor: MUTED,
  valAxisTitleFontSize: 11, catAxisTitleFontSize: 11, legendFontSize: 11, legendColor: BODY,
  titleColor: TITLE, titleFontSize: 13,
}, o);
// a rounded box with centred text, editable in PowerPoint
function box(s, x, y, w, h, text, fill, line, o = {}) {
  s.addText(text, Object.assign({ x, y, w, h, shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.08,
    fill: { color: fill }, line: { color: line, width: 1 }, fontFace: FONT, fontSize: 12, color: BODY,
    align: "center", valign: "middle", margin: 4 }, o));
}
function arrow(s, x1, y1, x2, y2, color = MUTED) {
  s.addShape(pres.shapes.LINE, { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1),
    flipH: x2 < x1, flipV: y2 < y1, line: { color, width: 1.25, endArrowType: "triangle" } });
}

// ================================================================ 1 Title
{
  const s = pres.addSlide();
  NUM += 1;
  s.background = { color: BG };
  s.addText("Workload-Aware CPU Scheduling for\nLocal LLMs Using sched_ext", { x: MX, y: 2.2, w: 11.9, h: 1.6, fontFace: FONT, fontSize: 40, bold: true, color: TITLE, margin: 0, valign: "bottom", isTextBox: true });
  s.addShape(pres.shapes.LINE, { x: MX, y: 4.0, w: CW, h: 0, line: { color: RULE, width: 1.5 } });
  s.addText("Operating Systems Final Project — Results", { x: MX, y: 4.35, w: 10, h: 0.35, fontFace: FONT, fontSize: 18, color: BODY, margin: 0, isTextBox: true });
  s.addText("611415004 黃至鵬、615415131 蘇家億", { x: MX, y: 4.95, w: 10, h: 0.35, fontFace: FONT, fontSize: 16, color: BODY, margin: 0, isTextBox: true });
  s.addNotes(`Hi everyone. Our question is simple. When a local LLM shares the CPU with other programs, does the Linux scheduler change how fast it answers? And can a scheduler made for this job do better?

We ran about 1,200 tests on one Intel i9-14900K, with llama.cpp and a small model.

The short answer: with background load, the scheduler matters a lot, often ten to a hundred times. Without load, it barely matters. And one idea explains most of what we found: the barrier.`);
}

// ================================================================ 2 Motivation
{
  const s = slide("Motivation and Research Question");
  bullets(s, [
    { b: "A local LLM rarely has the machine to itself: ", t: "builds, browsers and other services use the same cores" },
    { b: "Linux's default scheduler (EEVDF) is fair: ", t: "it does not know which threads serve a waiting user" },
    { b: "sched_ext (Linux 6.12+): ", t: "write a scheduler in BPF, load it at run time; if it fails, Linux goes back to EEVDF" },
    { b: "Question: ", t: "does the scheduler change LLM speed, and can an LLM-aware scheduler do better?" },
    "We did not assume our scheduler would win",
  ], MX, TOP, CW, 4.7);
  s.addNotes(`A local LLM rarely has the machine to itself. A build, a browser, and other services all use the same cores.

Linux's default scheduler is called EEVDF. It shares CPU time fairly. It does not know which threads are serving a user who is waiting.

sched_ext lets us write our own scheduler in BPF and load it at run time. If it breaks, Linux goes back to the default, so it is safe to try ideas.

We did not assume our scheduler would win. In fact, one simple command, SCHED_RR, was very hard to beat.`);
}

// ================================================================ 3 What is a barrier
{
  const s = slide("What Is a Barrier?");
  const xs = MX + 0.55, step1 = 4.0, step2 = 1.5, rowH = 0.3, gap = 0.14, y0 = TOP + 0.5;
  const bx = xs + step1 + 0.05;
  const work = [3.1, 2.4, 3.6, 2.8, 3.95, 2.2, 3.3];
  s.addText("Step 1", { x: xs, y: TOP, w: step1, h: 0.3, fontFace: FONT, fontSize: 14, bold: true, color: MUTED, align: "center", margin: 0, isTextBox: true });
  s.addText("Step 2", { x: bx + 0.1, y: TOP, w: step2, h: 0.3, fontFace: FONT, fontSize: 14, bold: true, color: MUTED, align: "center", margin: 0, isTextBox: true });
  work.forEach((L, i) => {
    const y = y0 + i * (rowH + gap);
    s.addText(`W${i + 1}`, { x: MX, y, w: 0.5, h: rowH, fontFace: FONT, fontSize: 12, color: BODY, valign: "middle", margin: 0, isTextBox: true });
    s.addShape(pres.shapes.RECTANGLE, { x: xs, y, w: L, h: rowH, fill: { color: ACCENT }, line: { color: ACCENT } });
    if (L < step1) s.addShape(pres.shapes.RECTANGLE, { x: xs + L, y, w: step1 - L, h: rowH, fill: { color: WAIT }, line: { color: WAIT } });
    s.addShape(pres.shapes.RECTANGLE, { x: bx + 0.1, y, w: step2, h: rowH, fill: { color: ACCENT }, line: { color: ACCENT } });
  });
  const yEnd = y0 + 7 * (rowH + gap);
  s.addShape(pres.shapes.LINE, { x: bx, y: y0 - 0.12, w: 0, h: yEnd - y0 + 0.05, line: { color: TITLE, width: 2, dashType: "dash" } });
  s.addText("barrier", { x: bx - 0.6, y: yEnd, w: 1.2, h: 0.3, fontFace: FONT, fontSize: 14, bold: true, color: TITLE, align: "center", margin: 0, isTextBox: true });
  s.addShape(pres.shapes.RECTANGLE, { x: xs, y: yEnd + 0.48, w: 0.25, h: 0.2, fill: { color: ACCENT }, line: { color: ACCENT } });
  s.addText("working", { x: xs + 0.35, y: yEnd + 0.43, w: 1.0, h: 0.3, fontFace: FONT, fontSize: 12, color: BODY, margin: 0, isTextBox: true });
  s.addShape(pres.shapes.RECTANGLE, { x: xs + 1.5, y: yEnd + 0.48, w: 0.25, h: 0.2, fill: { color: WAIT }, line: { color: WAIT } });
  s.addText("waiting", { x: xs + 1.85, y: yEnd + 0.43, w: 1.0, h: 0.3, fontFace: FONT, fontSize: 12, color: BODY, margin: 0, isTextBox: true });
  figCap(s, "A barrier: each worker waits until all 7 finish the step", MX, 6.4, bx + 0.1 + step2 - MX);
  bullets(s, [
    "llama.cpp splits each step of the model across a team of 7 worker threads (OpenMP)",
    { b: "Barrier = a meeting point: ", t: "no one starts the next step until everyone has finished this one" },
    { b: "Like a group trip: ", t: "the bus leaves only when the last person is on" },
    { b: "Very often: ", t: "tens of thousands of barriers per second" },
  ], 7.6, TOP, 4.85, 4.7, 16);
  s.addNotes(`Before the results, I need one idea: the barrier. It explains almost everything in this talk.

llama.cpp splits each step of the model, for example one matrix multiply, across a team of worker threads. Here we have seven, one per core.

Look at the blue bars. Each worker does its part, and they finish at different times. Then they wait, the gray part, at this dashed line. That line is the barrier. Nobody can start the next step until everyone has finished this one.

Think of a group trip. The bus leaves only when the last person gets on.

And this is not rare. The workers meet at a barrier tens of thousands of times per second.`);
}

// ================================================================ 4 Why the barrier is the bottleneck
{
  const s = slide("Why the Barrier Is Our Bottleneck");
  const sz = 0.5, gap = 0.16, x0 = MX, step = sz + gap, bx = x0 + 7 * step + 0.05;
  const row = (y, lag, label, note) => {
    s.addText(label, { x: x0, y, w: 6.2, h: 0.35, fontFace: FONT, fontSize: 15, bold: true, color: BODY, margin: 0, isTextBox: true });
    for (let i = 0; i < 7; i++) {
      const late = i === lag;
      s.addShape(pres.shapes.RECTANGLE, { x: x0 + i * step, y: y + 0.55 + (late ? 0.3 : 0), w: sz, h: sz,
        fill: { color: late ? WARN : ACCENT }, line: { color: late ? WARN : ACCENT } });
    }
    s.addShape(pres.shapes.LINE, { x: bx, y: y + 0.45, w: 0, h: 1.0, line: { color: TITLE, width: 1.5, dashType: "dash" } });
    s.addText(note, { x: bx + 0.15, y: y + 0.6, w: 1.6, h: 0.6, fontFace: FONT, fontSize: 12, color: lag >= 0 ? WARN : MUTED, margin: 0, isTextBox: true });
  };
  row(TOP + 0.1, -1, "Good: all 7 workers arrive together", "barrier");
  row(TOP + 2.0, 4, "Bad: one worker is late", "6 others wait\n(sleep or spin)");
  figCap(s, "One late worker makes the other six wait", MX, 5.6, bx + 1.75 - MX);
  bullets(s, [
    { b: "The team is only as fast as its slowest worker", t: "" },
    { b: "A worker is late when it is ", t: "stopped by a background task, moved to another CPU, or sharing a core with another worker" },
    { b: "Small delay, big loss: ", t: "one worker 5 ms late → all 7 lose 5 ms, at every barrier" },
    { b: "So: ", t: "the scheduler must protect the whole team, not one thread" },
  ], 7.3, TOP, 5.15, 4.7, 16);
  s.addNotes(`So why is the barrier our bottleneck? Because the team is only as fast as its slowest worker.

Top row: all seven workers arrive together. No time is lost.

Bottom row: one worker is late. Maybe a background task took its CPU. Maybe it was moved to another CPU. Maybe it shares a physical core with another worker. Now the other six can only wait.

So a small delay becomes a big loss. If one worker is 5 milliseconds late, all seven lose 5 milliseconds. And this repeats at every barrier.

A normal fair scheduler looks at one thread at a time, so it makes the wrong choices here. A good policy must protect the whole team.

How do the six workers wait? That is the next slide.`);
}

// ================================================================ 5 libgomp
{
  const s = slide("Two Ways to Wait: Sleep or Spin");
  // same sweep as make_figures.py fig_spin (EEVDF, no load)
  s.addChart(pres.charts.LINE, [{ name: "Sleeps per second", labels: ["1", "1,000", "30,000", "300,000", "3,000,000"],
    values: [428000, 59000, 1868, 29, 4] }], chartStyle({
    x: MX - 0.1, y: TOP, w: 6.5, h: 4.4, chartColors: [ACCENT], lineSize: 2.5, lineDataSymbol: "circle", lineDataSymbolSize: 9,
    valAxisLogScaleBase: 10, valAxisMinVal: 1, valAxisMaxVal: 1000000, valAxisLabelFormatCode: "#,##0",
    valAxisTitle: "Times workers sleep per second (log)", catAxisTitle: "GOMP_SPINCOUNT",
    showValue: true, dataLabelPosition: "r", dataLabelFormatCode: "#,##0", dataLabelFontSize: 11, dataLabelColor: BODY,
    showLegend: false,
  }));
  figCap(s, "Worker sleeps vs. GOMP_SPINCOUNT (EEVDF, no load)", MX, 6.45, 6.3);
  bullets(s, [
    { b: "Sleep: ", t: "give up the CPU; someone must wake the worker up" },
    { b: "Spin: ", t: "keep checking in a loop; the CPU stays busy" },
    { b: "libgomp picks this for you: ", t: "sleep on CPUs with big + small cores (our i9-14900K), spin elsewhere (Ryzen)" },
    { b: "So we set it by hand: ", t: "GOMP_SPINCOUNT = 1 (sleeping) or 300000 (spinning)" },
  ], 7.55, TOP, 4.9, 4.7, 16);
  s.addNotes(`A waiting worker can do one of two things. It can sleep: it gives up the CPU, and someone must wake it up later. Or it can spin: it keeps checking in a loop, and the CPU stays busy.

libgomp, the OpenMP library in GCC, makes this choice. On CPUs with big and small cores, like our Intel chip, workers sleep almost at once. On my teammate's Ryzen, they spin for a long time. So at first, our two machines gave opposite results.

The chart shows workers sleep less as the spin count goes up.

From then on, we set this by hand. Every result has two versions: sleeping workers and spinning workers.`);
}

// ================================================================ 6 Design
{
  const s = slide("scx_llm: Our sched_ext Scheduler");
  // architecture as native shapes (was figs/en/f01_arch.png)
  const LB = "E6F0FC", GF = "F2F2F2", GL = "8C8C8C";
  const rA = 3.5, rB = 4.6, rh = 0.75, span = rB + rh - rA;
  s.addText([
    { text: "LLM fast paths (soft locality, scx_llm only)", options: { bold: true, color: ACCENT, breakLine: true } },
    { text: "① Wake up: own CPU is idle → run there", options: { breakLine: true } },
    { text: "② Own CPU runs a background task → stop it right there", options: { breakLine: true } },
    { text: "③ Slice ends, nobody else waiting → keep the CPU" },
  ], { x: 3.15, y: 1.95, w: 7.4, h: 1.3, shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.08,
    fill: { color: LB }, line: { color: ACCENT, width: 1 }, fontFace: FONT, fontSize: 12, color: BODY, valign: "middle", margin: 8,
    lineSpacingMultiple: 1.1 });
  box(s, MX, rA, 1.95, span, "Mark LLM threads\n\nPID / name /\ncgroup\n→ BPF map", "FFFFFF", GL, { fontSize: 11 });
  box(s, 3.15, rA, 1.9, rh, "llama-server\n(LLM)", LB, ACCENT, { bold: true });
  box(s, 3.15, rB, 1.9, rh, "Everything else\n(background)", GF, GL, { bold: true });
  box(s, 5.4, rA, 2.55, rh, "LLM queue\n(ordered by deadline)", LB, ACCENT);
  box(s, 5.4, rB, 2.55, rh, "Background queue\n(deadline + bg_lag)", GF, GL);
  s.addText([
    { text: "dispatch", options: { bold: true, breakLine: true } },
    { text: "Earlier deadline runs first. A background task that waited bg_lag wins → no starvation", options: { fontSize: 11, color: MUTED } },
  ], { x: 8.3, y: rA, w: 2.25, h: span, shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.08, fill: { color: "FFFFFF" },
    line: { color: GL, width: 1 }, fontFace: FONT, fontSize: 12, color: BODY, align: "center", valign: "middle", margin: 6, paraSpaceAfter: 6 });
  box(s, 10.9, rA, 1.5, span, "CPU 0 … N", "FFFFFF", GL, { bold: true });
  for (const y of [rA + rh / 2, rB + rh / 2]) {
    arrow(s, MX + 1.95, y, 3.15, y);
    arrow(s, 5.05, y, 5.4, y);
    arrow(s, 7.95, y, 8.3, y);
  }
  arrow(s, 10.55, rA + span / 2, 10.9, rA + span / 2);
  arrow(s, 4.1, rA, 4.1, 3.25, ACCENT);
  arrow(s, 10.55, 2.6, 11.65, rA, ACCENT);
  figCap(s, "scx_llm design", MX, 5.5, CW);
  bullets(s, [
    { b: "From the proposal: ", t: "LLM first + stop background right away, on the same CPU (soft locality), aging (bg_lag)" },
    { b: "Added because of the barrier: ", t: "gang aging (-G) and SMT spread (-R)" },
  ], MX, 5.85, CW, 0.8, 15);
  s.addNotes(`This is our scheduler, scx_llm. It is about 580 lines of BPF.

A small program marks the threads of the LLM server. LLM threads and all other threads go into two queues, and LLM threads go first.

Two more ideas come from our proposal. Soft locality: a woken LLM thread goes back to its own CPU, and if a background task runs there, we stop it right away. And aging: a background task that waits too long gets a turn, so it never starves.

The barrier taught us two more ideas, gang aging and SMT spread.`);
}

// ================================================================ 7 Setup (brief; full table in Appendix A)
{
  const s = slide("Experimental Setup (in Brief)");
  bullets(s, [
    { b: "Machine: ", t: "Intel i9-14900K, 7 performance cores (RTX 5080 for the GPU test)" },
    { b: "Model: ", t: "Qwen2.5-0.5B, 4-bit, on llama.cpp; 128 tokens in, 64 tokens out" },
    { b: "Requests: ", t: "1 request, or 4 at the same time" },
    { b: "Background load: ", t: "none, or stress-ng on every CPU" },
    { b: "Worker wait mode: ", t: "sleeping (GOMP_SPINCOUNT = 1) or spinning (300000)" },
    { b: "Schedulers: ", t: "Linux: EEVDF, nice −10, SCHED_RR; sched_ext: scx_fifo, scx_prio, scx_llm" },
    { b: "Runs: ", t: "3 per test, random order; we show the median (details: Appendix A)" },
  ], MX, TOP, CW, 4.9, 18);
  s.addNotes(`Our setup, one line each. One Intel i9-14900K with seven performance cores, and a small model on llama.cpp.

We change three things. One or four requests at once. No background load, or stress-ng on every CPU. And the worker wait mode, sleeping or spinning. You will see these three in every result.

We compare three normal Linux options with three sched_ext schedulers. scx_fifo has no policy, scx_prio has priority only, and scx_llm has our full policy.

Each test runs three times, and we show the median.`);
}

// ================================================================ 8 No contention
{
  const s = slide("Result 1: No Load, a Small sched_ext Cost");
  const groups = [["spin1", "single", "Sleeping · 1 req"], ["spin1", "multi", "Sleeping · 4 req"], ["spin300000", "single", "Spinning · 1 req"], ["spin300000", "multi", "Spinning · 4 req"]];
  const cats = groups.map((g) => ({ label: g[2], m: g[0], sc: g[1] }));
  bars(s, cats, ["eevdf_rt", "scx_fifo", "scx_prio", "scx_llm"],
    (c, k) => r1(100 * (x9(c.m, c.sc, k).t / x9(c.m, c.sc, "eevdf").t - 1)), MX - 0.1, TOP, 7.4, 4.45,
    { valAxisMinVal: -20, valAxisMaxVal: 10, valAxisMajorUnit: 5, valAxisTitle: "Speed vs. EEVDF (%)" });
  figCap(s, "Speed vs. EEVDF with no background load", MX, 6.45, 7.2);
  bullets(s, [
    { b: "Sleeping workers: ", t: "every sched_ext scheduler is 4% to 17% slower than EEVDF" },
    { b: "scx_fifo loses the same: ", t: "the cost is in sched_ext's wake-up path, not in our policy" },
    { b: "Spinning workers: ", t: "all within ±2%" },
  ], 8.1, TOP, 4.35, 4.7, 16);
  s.addNotes(`First, no background load. How to read it: each bar is speed compared with EEVDF. Zero means the same speed. Below zero means slower.

On the right, with spinning workers, every bar is near zero. No difference.

On the left, with sleeping workers, every sched_ext scheduler is 4 to 17 percent slower. Now look at scx_fifo. It has no policy at all, and it loses the same amount. So this is the cost of sched_ext itself: every wake-up goes through it, and sleeping workers wake up very often.

With no load, a new scheduler gives nothing and costs a little.`);
}

// ================================================================ 9 Interference
{
  const s = slide("Result 2: With Background Load, Priority Is a Must");
  const groups = [["spin1", "interference", "Sleeping · 1 req"], ["spin1", "interference_multi", "Sleeping · 4 req"],
    ["spin300000", "interference", "Spinning · 1 req"], ["spin300000", "interference_multi", "Spinning · 4 req"]];
  const sig2 = (v) => Number(v.toPrecision(v >= 100 ? 3 : 2));
  bars(s, groups.map((g) => ({ label: g[2], m: g[0], sc: g[1] })), ["eevdf", "eevdf_nice", "eevdf_rt", "scx_fifo", "scx_prio", "scx_llm"],
    (c, k) => sig2(x9(c.m, c.sc, k).t), MX - 0.1, TOP - 0.1, 7.9, 4.55,
    { valAxisLogScaleBase: 10, valAxisMinVal: 0.1, valAxisMaxVal: 1000, valAxisLabelFormatCode: "General",
      dataLabelFormatCode: "General", dataLabelFontSize: 8, valAxisTitle: "Speed (tok/s, log scale)", barGapWidthPct: 40 });
  figCap(s, "Speed with background load (log scale); EEVDF / scx_fifo: 5 requests per run, not 12", MX, 6.45, 7.8);
  const e1 = x9("spin1", "interference", "eevdf"), e3 = x9("spin300000", "interference", "eevdf");
  bullets(s, [
    { b: "EEVDF falls apart: ", t: `${fmt(e1.t)} / ${fmt(e3.t)} tok/s (sleeping / spinning)` },
    { b: "scx_fifo falls apart too: ", t: "sched_ext alone does not help" },
    { b: "nice −10 is not enough: ", t: "more CPU share, but a woken worker still waits" },
    { b: "Stop background right away ", t: "(SCHED_RR, scx_prio, scx_llm): 20× to 300× faster" },
  ], 8.95, TOP, 3.5, 4.7, 15);
  s.addNotes(`Now we add background load on every CPU. This is our main result. How to read it: the y-axis is speed, and it is a log scale, so each line up is ten times faster. Look at the gray bars first.

EEVDF falls apart: 6 tokens per second with sleeping workers, and about half a token with spinning workers. scx_fifo falls apart too. So sched_ext alone does not help.

Nice minus ten is not enough. A woken worker still waits in line, and one late worker stops the whole team.

Now look at SCHED_RR, scx_prio and scx_llm. All three stop the background task right away, and all three get back to about 100 tokens per second or more. That is 20 to 300 times faster. Priority is the must-have.`);
}

// ================================================================ 10 ITL CDF
{
  const s = slide("Result 3: SCHED_RR Sends Tokens in 100 ms Bursts");
  // CDFs sampled on a log grid (8 points per decade), so evenly spaced categories read as a log axis
  const grid = Array.from({ length: 47 }, (_, k) => Math.pow(10, (k - 16) / 8));
  const glab = grid.map((g, k) => ((k % 8) ? "" : String(Number(g.toPrecision(1)))));  // label decades only
  const cdfAt = (key) => {
    const c = CDF[key];
    if (!c) throw new Error(`missing cdf ${key}`);
    return grid.map((g) => { let q = 0; c.ms.forEach((m, i) => { if (Math.max(m, 0.01) <= g * 1.0001) q = c.q[i]; }); return Math.round(q * 1000) / 1000; });
  };
  const order = ["eevdf", "eevdf_nice", "eevdf_rt", "scx_prio", "scx_llm"];
  [["spin1", "Sleeping workers"], ["spin300000", "Spinning workers"]].forEach(([m, title], j) => {
    s.addChart(pres.charts.LINE, order.map((k) => ({ name: NAME[k], labels: glab,
      values: cdfAt(`${k === "eevdf" ? "exp9_collapse" : "exp9_intf"}_${m}|interference|${k}`) })), chartStyle({
      x: MX - 0.1 + j * 5.85, y: TOP - 0.1, w: 5.75, h: 3.6, chartColors: order.map((k) => COL[k]), lineSize: 2, lineDataSymbol: "none",
      showTitle: true, title, valAxisMinVal: 0, valAxisMaxVal: 1, valAxisMajorUnit: 0.25, valAxisLabelFormatCode: "0%",
      valAxisTitle: "Share of gaps", catAxisTitle: "Time between tokens (ms, log)", catAxisLabelFrequency: 1,
      showLegend: true, legendPos: "t",
    }));
  });
  figCap(s, "Time between tokens, background load + 1 request (SCHED_RR slice = 100 ms)", MX, 5.5, CW);
  bullets(s, [
    { b: "Spinning workers under SCHED_RR: ", t: "they hold the CPU for the full 100 ms slice; then the server thread sends tokens in a burst → P99 = 99.9 ms" },
    { b: "scx_prio / scx_llm ", t: "use 5 ms slices and keep a steady pace" },
  ], MX, 5.8, CW, 1.0, 14);
  s.addNotes(`Speed is not the whole story. This chart shows how evenly tokens arrive. How to read it: each line is one scheduler. The x-axis is the time between two tokens, on a log scale. The y-axis is the share of gaps. Far left means fast. Straight up means a steady pace. Stretched right means the user sometimes waits.

On the left, sleeping workers: our schedulers and SCHED_RR are steep near ten milliseconds. EEVDF stretches to hundreds. That is the collapse.

On the right, spinning workers. Look at the orange line, SCHED_RR. About 70 percent of the gaps are almost zero, and the rest end near the dashed line, 100 milliseconds. Spinning workers never give up the CPU, so the thread that sends tokens runs only when the 100 millisecond slice ends. Then it sends a batch. The user sees text arrive in chunks. Our schedulers use 5 millisecond slices, so tokens come steadily.`);
}

// ================================================================ 11 Locality
{
  const s = slide("Result 4: Soft Locality Gives scx_llm Its Edge");
  const sch = ["scx_llm_nopreempt", "scx_prio", "scx_llm_noloc", "scx_llm", "eevdf_rt"];
  const cats = [{ label: "With load · 1 req", sc: "interference" }, { label: "With load · 4 req", sc: "interference_multi" }];
  bars(s, cats, sch, (c, k) => r1(cell("exp2_stress", c.sc, k).t), MX - 0.1, TOP, 7.4, 4.45,
    { valAxisMinVal: 0, valAxisMaxVal: 350, valAxisMajorUnit: 50, valAxisTitle: "Speed (tok/s)" });
  const L = cell("exp2_stress", "interference", "scx_llm");
  bullets(s, [
    { b: "+32% / +41% ", t: "over scx_prio (sleeping workers)" },
    { b: "Turn locality off (−L): ", t: "scx_llm = scx_prio" },
    { b: "Why: ", t: `stop the background task on the worker's own CPU (~${Math.round(L.c_preempt_local_s / 1000)}k times/s) instead of waking another CPU` },
    { b: "So: ", t: "workers are late less often" },
  ], 8.1, TOP, 4.35, 4.7, 15);
  figCap(s, "Turning features off one at a time (8 P-cores, sleeping workers)", MX, 6.45, 7.2);
  s.addNotes(`Why is scx_llm faster than plain priority with sleeping workers? We turned features off one at a time. How to read it: each color is one scheduler, and taller is faster. Minus P means no preemption. Minus L means no soft locality.

Compare three bars. scx_prio, in green, is 79 tokens per second. scx_llm, in blue, is 104: 32 percent faster, and 41 percent with four requests.

Now the light blue bar, scx_llm without locality. It is exactly as tall as scx_prio, in both groups. So the whole gap comes from soft locality.

Why? When a worker wakes up and a background task is on its CPU, scx_llm stops that task right there. scx_prio wakes up a different CPU, so the worker waits longer. And a late worker slows down the team.

SCHED_RR is still a little faster, but remember its bursty tokens.`);
}

// ================================================================ 12 Gang aging
{
  const s = slide("Result 5: Gang Aging — Stop the Whole Team Together");
  // scatter: one series per scheduler; points of other series are left empty (stripped after write)
  const pts = ["eevdf", "eevdf_nice", "scx_llm", "scx_llm_gang18", "eevdf_rt", "scx_prio"];
  const ag = (sc, k) => (k === "eevdf" ? cell("exp9_collapse_spin300000", sc, k) : cell("exp7_aging_spin300000", sc, k));
  [["interference", "1 request", 160], ["interference_multi", "4 requests", 350]].forEach(([sc, title, ymax], j) => {
    const xs = pts.map((k) => Math.round(ag(sc, k).bg_cpus * 100) / 100);
    const data = [{ name: "X", values: xs }].concat(pts.map((k, i) => ({
      name: k === "scx_llm" ? "scx_llm (per-task aging)" : NAME[k], values: pts.map((_, n) => (n === i ? Math.round(ag(sc, k).t) : null)) })));
    s.addChart(pres.charts.SCATTER, data, chartStyle({
      x: MX - 0.1 + j * 3.85, y: TOP - 0.1, w: 3.85, h: 3.75, chartColors: pts.map((k) => COL[k]),
      lineSize: 0, lineDataSymbol: "circle", lineDataSymbolSize: 11, showTitle: true, title: title,
      catAxisMinVal: 0, catAxisMaxVal: 4, catAxisMajorUnit: 1, catAxisLabelFormatCode: "0", valAxisMinVal: 0, valAxisMaxVal: ymax,
      valAxisTitle: "LLM speed (tok/s)", catAxisTitle: "CPUs given to background", showLegend: false,
      catGridLine: { color: "E3E3E3", size: 0.5 },
    }));
  });
  // shared legend, native shapes
  pts.forEach((k, i) => {
    const lx = MX + (i % 3) * 2.55, ly = 5.8 + Math.floor(i / 3) * 0.3;
    s.addShape(pres.shapes.OVAL, { x: lx, y: ly + 0.05, w: 0.15, h: 0.15, fill: { color: COL[k] }, line: { color: COL[k] } });
    s.addText(k === "scx_llm" ? "scx_llm (per-task aging)" : NAME[k], { x: lx + 0.22, y: ly, w: 2.3, h: 0.25, fontFace: FONT, fontSize: 11,
      color: BODY, margin: 0, isTextBox: true });
  });
  figCap(s, "LLM speed vs. CPU given to background (spinning, with load); up-right is better", MX, 6.45, 7.6);
  const g = (sc, k) => cell("exp7_aging_spin300000", sc, k);
  bullets(s, [
    { b: "Normal aging is costly: ", t: `a background task takes one worker's CPU, six others spin → ${fmt(g("interference", "scx_llm").t)} vs ${fmt(g("interference", "scx_prio").t)} tok/s` },
    { b: "Gang aging: ", t: "the first 9 ms of every 50 ms go to background on all CPUs at once" },
    { b: "+72% / +84% ", t: "with the same background share" },
    { b: "Only when the LLM uses every CPU; ", t: "otherwise it costs 13–17%" },
  ], 8.75, TOP, 3.7, 4.7, 14);
  s.addNotes(`Next, aging. Aging gives the background some CPU, so it is not starved. How to read it: the x-axis is the CPU given to the background. The y-axis is LLM speed. Top left: LLM fast, background starved. Bottom right: the opposite.

Look at the blue dot, normal aging: only 59 tokens per second, against 143 for plain priority. Why? Aging gives one background task one worker's CPU. The other six workers spin at the barrier, waiting. We lose seven CPUs to give away one.

Our fix is gang aging, the green dot. In the first 9 milliseconds of every 50, all CPUs go to the background at the same time. The team stops together, so nobody waits.

The background share is about the same, but the LLM is 72 to 84 percent faster. It only helps when the LLM uses every CPU. Otherwise it just costs time.`);
}

// ================================================================ 13 SMT
{
  const s = slide("Result 6: SMT Spread — One Worker per Core");
  const groups = [["spin1", "single", "Sleeping · 1 req"], ["spin1", "multi", "Sleeping · 4 req"], ["spin300000", "single", "Spinning · 1 req"], ["spin300000", "multi", "Spinning · 4 req"]];
  const cats = groups.map((g) => ({ label: g[2], m: g[0], sc: g[1] }));
  bars(s, cats, ["eevdf", "eevdf_rt", "scx_llm", "scx_llm_spread"], (c, k) => r1(cell(`exp7_smt_${c.m}`, c.sc, k).t), MX - 0.1, TOP, 7.4, 4.45,
    { valAxisMinVal: 0, valAxisMaxVal: 400, valAxisMajorUnit: 100, valAxisTitle: "Speed (tok/s)" });
  figCap(s, "SMT placement: 7 cores / 14 hardware threads, no background load", MX, 6.45, 7.2);
  const sm = (k) => cell("exp7_smt_spin300000", "multi", k);
  bullets(s, [
    { b: "SMT: ", t: "two hardware threads share one core; two workers there both run slower" },
    { b: "Problem: ", t: "spinning workers never sleep, so they never move; two can stay on one core" },
    { b: "-R: ", t: "when a slice ends, move to a free core" },
    { b: `${fmt(sm("scx_llm").t)} → ${fmt(sm("scx_llm_spread").t)} tok/s; `, t: "gap to EEVDF 23% → 6%" },
  ], 8.1, TOP, 4.35, 4.7, 15);
  s.addNotes(`Now SMT. Each physical core has two hardware threads. If two workers share one core, both run slower. How to read it: taller is faster. Look at the right group, spinning workers with four requests.

EEVDF spreads the seven workers, one per core: 353 tokens per second. But spinning workers never sleep, so sched_ext never moves them, and two can get stuck on one core. That slow pair slows the whole team. Blue scx_llm is 271, which is 23 percent behind.

Our minus R option fixes this. When a time slice ends, if a worker shares a core and a free core exists, we move it. That is the yellow bar: 333, only 6 percent behind.

With sleeping workers, minus R does nothing, because slices never end. And it only works when free cores exist.`);
}

// ================================================================ 14 GPU
{
  const s = slide("Result 7: GPU Offload");
  const cats = [{ label: "No load · 1 req", sc: "single" }, { label: "With load · 1 req", sc: "interference" }, { label: "With load · 4 req", sc: "interference_multi" }];
  bars(s, cats, ["eevdf", "eevdf_rt", "scx_prio", "scx_llm", "scx_llm_gang18"], (c, k) => Math.round(cell("exp6_gpu_spin1", c.sc, k).t),
    MX - 0.1, TOP, 7.4, 4.45, { valAxisMinVal: 0, valAxisMaxVal: 2000, valAxisMajorUnit: 500, valAxisTitle: "Speed (tok/s)", dataLabelFontSize: 8 });
  figCap(s, "GPU offload: whole model on RTX 5080 (-ngl 99)", MX, 6.45, 7.2);
  const g = (sc, k) => cell("exp6_gpu_spin1", sc, k);
  bullets(s, [
    { b: "One CPU thread feeds the GPU: ", t: "no worker team, so wait mode does not matter" },
    { b: "EEVDF −23% ", t: `with background load; GPU busy 68% → ${Math.round(g("interference", "eevdf").gpu_util)}%` },
    { b: "Priority brings full speed back: ", t: `+39% with 4 requests; background still gets ${g("interference", "scx_llm").bg_cpus.toFixed(1)} of 7 CPUs` },
    { b: "Gang aging hurts here ", t: "(−14%)" },
  ], 8.1, TOP, 4.35, 4.7, 15);
  s.addNotes(`What if the whole model runs on the GPU? Now only one CPU thread feeds the GPU. There is no team, so the wait mode does not matter. How to read it: taller is faster. Compare each scheduler with EEVDF in the gray bar.

With background load, EEVDF loses 23 percent. That one thread is late to feed the GPU, and the GPU sits idle.

Any priority scheduler fixes it. With four requests, scx_llm is 39 percent faster than EEVDF. And it is almost free: the background still gets about six and a half of seven CPUs.

The green gang bar is lower. Gang aging hurts here, because the background already has free CPUs.`);
}

// ================================================================ 15 Matrix
{
  const s = slide("Which Mechanism Helps When");
  table(s, [
    ["Mechanism", "Sleeping workers", "Spinning workers", "GPU offload"],
    ["Priority + stop background now", "✓ 20–50×", "✓ 150–300×", "✓ +31–39%"],
    ["Higher weight (nice)", "— (= EEVDF)", "✓ unstable", "✓ unstable"],
    ["Soft locality", "✓ +32–41%", "—", "—"],
    ["Normal (per-task) aging", "— (never fires)", "✗ −60%", "—"],
    ["Gang aging (vs. per-task)", "✗ −17%", "✓ +72–84%", "✗ −14%"],
    ["SMT spread (-R)", "—", "✓ +23% (free cores)", "n/a"],
    ["sched_ext alone (scx_fifo)", "✗ −4 to −17%", "≈ 0; falls apart under load", "—"],
  ], MX, TOP, CW, [3.8, 2.4, 3.0, 2.356], 15, 0.46);
  figCap(s, "Which mechanism helps when", MX, 5.72, CW, "Table");
  s.addText("What works protects the team: stop background now, on the same CPU, all together, one worker per core.",
    { x: MX, y: 6.2, w: CW, h: 0.4, fontFace: FONT, fontSize: 16, bold: true, color: RULE, margin: 0, isTextBox: true });
  s.addNotes(`Here is everything in one table.

Only one thing helps everywhere: priority, and stopping the background task right away. Nice is not the same thing.

The rest depends on how the workers wait. Soft locality helps sleeping workers. Gang aging and SMT spread help spinning workers.

Now look at the bottom line. Everything that works does the same thing: it protects the team. Stop the background right away. Stop it on the same CPU. Stop the whole team together. Keep one worker per core. That is exactly what the barrier tells us.`);
}

// ================================================================ 16 Summary
{
  const s = slide("Summary");
  bullets(s, [
    { b: "LLM inference on the CPU is team work tied by barriers: ", t: "the slowest worker sets the speed; under load the scheduler changes speed 10–100×" },
    { b: "Priority + stopping background right away is the one must-have; ", t: "the rest depends on whether workers sleep or spin (set quietly by libgomp)" },
    { b: "scx_llm adds: ", t: "soft locality +32–41% (sleeping); gang aging +72–84% and SMT spread +23% (spinning)" },
    { b: "vs. one-line SCHED_RR: ", t: "RR is still fastest with sleeping workers; we add steady token timing, a tunable background share and better core placement" },
    { b: "Future work: ", t: "detect wait mode at run time, cut the wake-up cost, bigger models and real background apps" },
  ], MX, TOP, CW, 4.7, 17);
  s.addNotes(`To sum up.

LLM inference on the CPU is team work, tied together by barriers. The slowest worker sets the speed. So under background load, the scheduler can change the speed by ten to a hundred times.

Stopping the background right away is the one must-have. The rest depends on whether workers sleep or spin.

To be fair, one simple command, SCHED_RR, is still the fastest with sleeping workers. What we add is steady token timing, a background share you can tune, and better core placement.

Our limits: one machine, one small model, and a test load. Next, we want to detect the wait mode at run time.

Thank you. I am happy to take questions.`);
}

// ================================================================ 17 References (same list as final_report.docx)
{
  const s = slide("References");
  const refs = [
    "Linux kernel documentation, \"Extensible Scheduler Class,\" Documentation/scheduler/sched-ext.rst.",
    "I. Stoica and H. Abdel-Wahab, \"Earliest Eligible Virtual Deadline First: A Flexible and Accurate Mechanism for Proportional Share Resource Allocation,\" Tech. Rep. TR-95-22, Old Dominion University, 1995.",
    "sched-ext/scx: sched_ext schedulers and tools, https://github.com/sched-ext/scx.",
    "ggml-org/llama.cpp: LLM inference in C/C++, https://github.com/ggml-org/llama.cpp.",
    "GNU Offloading and Multi Processing Runtime Library (libgomp), GCC 14 source, libgomp/config/linux/x86/spincount.h.",
    "Qwen Team, \"Qwen2.5 Technical Report,\" arXiv:2412.15115, 2024.",
    "C. I. King, stress-ng, https://github.com/ColinIanKing/stress-ng.",
    "Meta, report on applying sched_ext to an AI training GPU fleet, Linux Plumbers Conference 2025 (as cited in the project proposal).",
  ];
  s.addText(refs.map((r, i) => ({ text: `[${i + 1}]  ${r}`, options: { breakLine: i < refs.length - 1 } })),
    { x: MX, y: TOP, w: CW, h: 4.8, fontFace: FONT, fontSize: 13, color: BODY, margin: 0, valign: "top", paraSpaceAfter: 8,
      indent: 0, isTextBox: true });
  s.addNotes("References. Not presented; shown if asked.");
}

// ================================================================ Appendix (backup for Q&A, not presented)
{
  const s = slide("Appendix A: Detailed Setup");
  table(s, [
    ["Item", "Setting"],
    ["Platform", "Intel i9-14900K, Linux 7.0, 7 P-cores (one hardware thread each); RTX 5080 for GPU runs"],
    ["Model", "Qwen2.5-0.5B-Instruct Q4_K_M on llama.cpp (OpenMP); prompt 128, output 64 tokens"],
    ["Scenarios", "1 request · 4 requests at once · each with and without stress-ng on all CPUs"],
    ["Wait mode", "GOMP_SPINCOUNT = 1 (sleeping) or 300000 (spinning)"],
    ["Baselines", "EEVDF, EEVDF nice −10, SCHED_RR (chrt -r 50)"],
    ["sched_ext", "scx_fifo (no policy), scx_prio (priority only), scx_llm (full policy)"],
    ["Metrics", "tok/s, time between tokens (ITL) P50–P99, CPU time given to background"],
    ["Runs", "3 runs per test, random order; median shown"],
  ], MX, TOP, CW, [2.2, 9.356], 14, 0.48);
  figCap(s, "Detailed experimental setup", MX, 6.42, CW, "Table");
  s.addNotes("Backup for questions: full experimental setup.");
}
{
  const s = slide("Appendix B: scx_llm Options and What We Found");
  table(s, [
    ["Option", "What it does", "Finding"],
    ["-m llm | prio | fifo", "full policy | priority only | one global FIFO", "fifo = cost of sched_ext itself"],
    ["-l US", "background aging lag (default 20 ms)", "larger lag: faster LLM, less background"],
    ["-G PCT[:MS]", "gang aging: first PCT% of every MS ms to background", "+72–84% (spinning); −17% sleeping, −14% GPU"],
    ["-R", "SMT spread at slice end", "+23% spinning, free cores; −9% sleeping under load"],
    ["-S", "on wake-up, stay on the previous CPU", "+3–6% sleeping (SMT); −3 to −4% spinning"],
    ["-C", "prefer fully idle cores when kicking", "did not reduce SMT stacking"],
    ["-L / -P", "turn off soft locality / preemption", "−L = scx_prio; −P collapses"],
  ], MX, TOP, CW, [2.4, 4.6, 4.556], 13, 0.5);
  figCap(s, "scx_llm options and findings", MX, 6.05, CW, "Table");
  s.addNotes("Backup for questions: every scx_llm option and its result.");
}
{
  const s = slide("Appendix C: Limitations");
  bullets(s, [
    { b: "One machine, one small model: ", t: "larger models change the balance between compute and barrier waits" },
    { b: "Test load: ", t: "stress-ng never sleeps; a parallel compile gave the same order, but real apps were not tested; background measured as CPU share" },
    { b: "3 runs per test: ", t: "speed ranges are mostly < 3%, so the order is reliable; small tail-latency gaps are not" },
    { b: "7 CPUs from exp5 on: ", t: "one P-core was taken offline, so exp1–exp4 numbers are not directly comparable" },
    { b: "Not yet explained: ", t: "the per-wake-up cost of sched_ext, and the cost of SCX_OPS_ENQ_LAST under load" },
    { b: "Reproducible: ", t: "36 shared tests, exp7 vs. exp9 differ by 0.6% (median)" },
  ], MX, TOP, CW, 4.8, 16);
  s.addNotes("Backup for questions: limitations and reproducibility.");
}

// pptxgenjs writes a <a:pPr> before every run, which drops the bullet after a bold lead-in; keep only the first per paragraph.
// It also writes folder entries into the ZIP, which some cloud viewers reject.
const JSZip = require("jszip");
pres.write({ outputType: "nodebuffer" }).then(async (buf) => {
  const zip = await JSZip.loadAsync(buf);
  for (const name of Object.keys(zip.files)) {
    if (zip.files[name].dir) { delete zip.files[name]; continue; }
    if (/^ppt\/slides\/slide\d+\.xml$/.test(name)) {
      const xml = await zip.file(name).async("string");
      zip.file(name, xml.replace(/(<\/a:r>)<a:pPr\b[^>]*>.*?<\/a:pPr>/g, "$1"), { createFolders: false });
    }
    // scatter series leave other series' points empty; an empty <c:v> is invalid, a missing point is a gap
    if (/^ppt\/charts\/chart\d+\.xml$/.test(name)) {
      const xml = await zip.file(name).async("string");
      zip.file(name, xml.replace(/<c:pt idx="\d+"><c:v><\/c:v><\/c:pt>/g, ""), { createFolders: false });
    }
  }
  fs.writeFileSync(OUT, await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
  console.log("wrote", OUT, NUM, "slides");
});
