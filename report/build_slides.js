// 中文簡報：node build_slides.js  -> ../final_slides_zh.pptx
// 需要 pptxgenjs（NODE_PATH 指到安裝位置）；資料來自 build/chartdata.json，圖片來自 figs/zh/
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const HERE = __dirname;
const D = JSON.parse(fs.readFileSync(path.join(HERE, "build", "chartdata.json"), "utf8")).cells;
const FIG = (n) => path.join(HERE, "figs", "zh", n + ".png");
const OUT = path.join(HERE, "..", "final_slides_zh.pptx");
const cell = (ds, sc, s) => {
  const c = D[`${ds}|${sc}|${s}`];
  if (!c) throw new Error(`missing ${ds}|${sc}|${s}`);
  return c;
};
const x9 = (m, sc, s) => cell(
  sc.startsWith("interference") ? ((s === "eevdf" || s === "scx_fifo") ? `exp9_collapse_${m}` : `exp9_intf_${m}`) : `exp9_base_${m}`, sc, s);
const r1 = (v) => Math.round(v * 10) / 10;
const fmt = (v) => (v >= 100 ? Math.round(v).toLocaleString("en-US") : v >= 1 ? v.toFixed(1) : v.toFixed(2));
const pngSize = (f) => { const b = fs.readFileSync(f); return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) }; };

// ---------------------------------------------------------------- 視覺設定
const FONT = "Microsoft JhengHei";
const INK = "1F2430", MUTED = "5F6B7A", DARK = "14213D", ACCENT = "257DE0", TINT = "EEF3FA", TINT2 = "F4F5F7", WHITE = "FFFFFF";
const GOOD = "008A17", BAD = "D9480F";
const COL = {
  eevdf: "8C8C8C", eevdf_nice: "6A4CE2", eevdf_rt: "F47230", scx_fifo: "EE7FAC", scx_prio: "00B894", scx_llm: "257DE0",
  scx_llm_noloc: "9DC8F7", scx_llm_nopreempt: "0E3D7E", scx_llm_gang18: "008A17", scx_llm_spread: "F2A600",
};
const NAME = {
  eevdf: "EEVDF", eevdf_nice: "EEVDF nice −10", eevdf_rt: "SCHED_RR", scx_fifo: "scx_fifo", scx_prio: "scx_prio",
  scx_llm: "scx_llm", scx_llm_noloc: "scx_llm −L", scx_llm_nopreempt: "scx_llm −P", scx_llm_gang18: "gang 18%",
  scx_llm_spread: "scx_llm −R",
};
const W = 13.333, H = 7.5, MX = 0.6;

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.author = "611415004 黃至鵬、615415131 蘇家億";
pres.title = "以 sched_ext 實作本地 LLM 推論的工作負載感知 CPU 排程";
pres.theme = { headFontFace: FONT, bodyFontFace: FONT };

let NUM = 0;
function base(opts = {}) {
  const s = pres.addSlide();
  NUM += 1;
  s.background = { color: opts.dark ? DARK : WHITE };
  if (!opts.noNum) {
    s.addText(String(NUM), { x: W - 1.0, y: H - 0.45, w: 0.5, h: 0.3, fontFace: FONT, fontSize: 10,
      color: opts.dark ? "9FB0C8" : MUTED, align: "right", margin: 0 });
  }
  return s;
}
function emWidth(t) { let e = 0; for (const ch of t) e += ch.charCodeAt(0) > 0x2e80 ? 1.0 : 0.62; return e; }
function title(s, t, sub) {
  const size = Math.min(28, Math.floor((W - 2 * MX) * 72 / emWidth(t) * 0.9));
  s.addText(t, { x: MX, y: 0.32, w: W - 2 * MX, h: 0.7, fontFace: FONT, fontSize: size, bold: true, color: INK, margin: 0, valign: "middle", fit: "none" });
  if (sub) s.addText(sub, { x: MX, y: 1.0, w: W - 2 * MX, h: 0.4, fontFace: FONT, fontSize: 14, color: MUTED, margin: 0, valign: "top" });
}
function text(s, t, x, y, w, h, o = {}) {
  s.addText(t, Object.assign({ x, y, w, h, fontFace: FONT, fontSize: 14, color: INK, margin: 0, valign: "top",
    paraSpaceAfter: 4 }, o));
}
// 條列：items = ["文字", {t:"文字", b:"粗體前導"}]
function bullets(s, items, x, y, w, h, o = {}) {
  const runs = [];
  items.forEach((it, i) => {
    const last = i === items.length - 1;
    const sz = o.fontSize || 15;
    if (typeof it === "string") {
      runs.push({ text: it, options: { bullet: { indent: 16 }, breakLine: !last, fontSize: sz } });
    } else {
      runs.push({ text: it.b, options: { bullet: { indent: 16 }, bold: true, color: it.c || INK, fontSize: sz } });
      runs.push({ text: it.t, options: { breakLine: !last, fontSize: sz } });
    }
  });
  s.addText(runs, Object.assign({ x, y, w, h, fontFace: FONT, color: INK, margin: 0, valign: "top", paraSpaceAfter: 8 }, o));
}
function card(s, x, y, w, h, head, body, o = {}) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: o.fill || TINT }, line: { color: o.fill || TINT } });
  if (o.icon) {
    s.addShape(pres.shapes.OVAL, { x: x + 0.25, y: y + 0.25, w: 0.5, h: 0.5, fill: { color: o.iconColor || ACCENT }, line: { color: o.iconColor || ACCENT } });
    s.addText(o.icon, { x: x + 0.25, y: y + 0.25, w: 0.5, h: 0.5, fontFace: FONT, fontSize: 16, bold: true, color: WHITE, align: "center", valign: "middle", margin: 0 });
  }
  const hx = o.icon ? x + 0.9 : x + 0.25;
  s.addText(head, { x: hx, y: y + 0.22, w: w - (hx - x) - 0.2, h: 0.55, fontFace: FONT, fontSize: o.headSize || 17, bold: true, color: o.headColor || INK, margin: 0, valign: "middle" });
  if (body) {
    const by = y + 0.85;
    if (Array.isArray(body)) bullets(s, body, x + 0.25, by, w - 0.45, h - 1.0, { fontSize: o.bodySize || 13 });
    else text(s, body, x + 0.25, by, w - 0.45, h - 1.0, { fontSize: o.bodySize || 13, color: o.bodyColor || INK });
  }
}
function stat(s, x, y, w, big, label, color = ACCENT, o = {}) {
  s.addText(big, { x, y, w, h: 0.9, fontFace: FONT, fontSize: o.bigSize || 40, bold: true, color, margin: 0, valign: "bottom" });
  s.addText(label, { x, y: y + 0.95, w, h: o.lh || 0.8, fontFace: FONT, fontSize: o.labelSize || 12.5, color: o.labelColor || MUTED, margin: 0, valign: "top" });
}
function image(s, name, x, y, w, maxH) {
  const f = FIG(name), d = pngSize(f);
  let iw = w, ih = (w * d.h) / d.w;
  if (maxH && ih > maxH) { ih = maxH; iw = (maxH * d.w) / d.h; x = x + (w - iw) / 2; }
  s.addImage({ path: f, x, y, w: iw, h: ih });
  return { x, y, w: iw, h: ih };
}
function src(s, t, dark) {
  s.addText(t, { x: MX, y: H - 0.48, w: W - 2 * MX - 1.0, h: 0.32, fontFace: FONT, fontSize: 10, color: dark ? "9FB0C8" : MUTED, margin: 0, valign: "middle" });
}
// 工人方塊（barrier 意象）：7 個 worker，其中一個落後
function workers(s, x, y, size, gap, lagIdx, colorOn, colorLag) {
  for (let i = 0; i < 7; i++) {
    const lag = i === lagIdx;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x + i * (size + gap), y: y + (lag ? size * 0.55 : 0), w: size, h: size, rectRadius: 0.06,
      fill: { color: lag ? colorLag : colorOn }, line: { color: lag ? colorLag : colorOn } });
  }
}
function table(s, rows, x, y, w, colW, o = {}) {
  const fs_ = o.fontSize || 12;
  const data = rows.map((r, i) => r.map((v, j) => {
    const isHead = i === 0;
    const hl = (o.highlight || []).includes(i);
    return { text: String(v), options: {
      bold: isHead || hl, color: isHead ? WHITE : INK, fill: { color: isHead ? DARK : (hl ? TINT : (i % 2 ? WHITE : "F7F8FA")) },
      align: j === 0 ? "left" : (o.align || "center"), valign: "middle", fontFace: FONT, fontSize: isHead ? fs_ - 0.5 : fs_ } };
  }));
  s.addTable(data, { x, y, w, colW, border: { type: "solid", pt: 0.5, color: "D9DEE5" }, rowH: o.rowH || 0.36, margin: [2, 6, 2, 6] });
}
function chartOpts(o) {
  return Object.assign({
    barDir: "col", barGrouping: "clustered", barGapWidthPct: 60,
    catAxisLabelFontFace: FONT, valAxisLabelFontFace: FONT, legendFontFace: FONT, dataLabelFontFace: FONT,
    catAxisLabelColor: MUTED, valAxisLabelColor: MUTED, catAxisLabelFontSize: 12, valAxisLabelFontSize: 11,
    valGridLine: { color: "E7E7E7", size: 0.5 }, catGridLine: { style: "none" },
    showLegend: true, legendPos: "t", legendFontSize: 12, legendColor: INK,
    showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 9, dataLabelColor: INK,
    valAxisTitleFontFace: FONT, valAxisTitleColor: MUTED, valAxisTitleFontSize: 11,
  }, o);
}
function bars(s, cats, scheds, getter, x, y, w, h, o = {}) {
  const data = scheds.map((k) => ({ name: NAME[k], labels: cats.map((c) => c.label), values: cats.map((c) => getter(c, k)) }));
  s.addChart(pres.charts.BAR, data, chartOpts(Object.assign({ x, y, w, h, chartColors: scheds.map((k) => COL[k]) }, o)));
}

// ================================================================ 1 封面
{
  const s = base({ dark: true, noNum: true });
  workers(s, MX, 1.05, 0.38, 0.14, 4, ACCENT, "F47230");
  s.addText("以 sched_ext 實作本地 LLM 推論的\n工作負載感知 CPU 排程", { x: MX, y: 2.05, w: 11.5, h: 1.8, fontFace: FONT, fontSize: 40, bold: true, color: WHITE, margin: 0, valign: "top" });
  s.addText("Workload-Aware CPU Scheduling for Local LLM Inference Using sched_ext", { x: MX, y: 3.95, w: 11.5, h: 0.45, fontFace: FONT, fontSize: 17, italic: true, color: "C9D6EA", margin: 0 });
  s.addText("作業系統期末專題 — 期末報告", { x: MX, y: 4.9, w: 8, h: 0.4, fontFace: FONT, fontSize: 17, color: WHITE, margin: 0 });
  s.addText("611415004 黃至鵬　615415131 蘇家億", { x: MX, y: 5.35, w: 8, h: 0.4, fontFace: FONT, fontSize: 17, color: WHITE, margin: 0 });
  s.addText("2026 年 12 月", { x: MX, y: 5.8, w: 8, h: 0.4, fontFace: FONT, fontSize: 14, color: "9FB0C8", margin: 0 });
  s.addText("7 個 worker 在 barrier 會合，最慢的那一個決定整體速度", { x: 4.3, y: 1.12, w: 7.5, h: 0.4, fontFace: FONT, fontSize: 13, color: "9FB0C8", margin: 0, valign: "middle" });
  s.addNotes("開場：這份報告回答提案裡的研究問題——本地 LLM 推論對 CPU 排程是否敏感，以及為 LLM 特性設計的排程政策能不能比 Linux 預設做得更好。左上角的 7 個方塊是整份簡報的意象：llama.cpp 的 worker 在 barrier 會合，只要有一個被延遲（橘色），其餘全部都要等。");
}

// ================================================================ 2 一頁看完結論
{
  const s = base();
  title(s, "一頁看完：研究問題與答案", "1,167 次實驗、9 輪（exp1–exp9），Intel i9-14900K，Qwen2.5-0.5B，llama.cpp");
  const sl = x9("spin1", "interference", "eevdf").t, sp = x9("spin300000", "interference", "eevdf").t;
  const rt1 = x9("spin1", "interference", "eevdf_rt").t, rt3 = x9("spin300000", "interference", "eevdf_rt").t;
  const cols = [
    [`${fmt(sp)} → ${fmt(rt3)}`, `有背景干擾時，排程器決定一切：EEVDF 只剩 ${fmt(sl)}／${fmt(sp)} tok/s，SCHED_RR 有 ${fmt(rt1)}／${fmt(rt3)} tok/s（睡眠型／自旋型）`, BAD],
    ["+32–41%", "soft locality（原 CPU 就地搶占）相對單純優先權的提升（睡眠型 worker）", ACCENT],
    ["+72–84%", "gang aging 相對逐任務 aging 的提升，背景負載拿到的 CPU 相同（自旋型 worker）", GOOD],
    ["+23%", "SMT spread（-R）讓自旋型 worker 不再擠在同一個實體核心", "F2A600"],
  ];
  cols.forEach((c, i) => {
    const x = MX + i * 3.08;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.75, w: 2.85, h: 2.75, rectRadius: 0.08, fill: { color: TINT2 }, line: { color: TINT2 } });
    stat(s, x + 0.2, 1.85, 2.5, c[0], c[1], c[2], { bigSize: i === 0 ? 30 : 38, lh: 1.5, labelSize: 12.5 });
  });
  card(s, MX, 4.8, 5.95, 1.95, "研究問題", "本地 LLM 推論的效能對 CPU 排程政策敏感嗎？針對 LLM 工作負載特性設計的政策，能否降低推論延遲與尾端延遲？", { bodySize: 14 });
  card(s, MX + 6.2, 4.8, 5.93, 1.95, "答案（一句話）", "有競爭時極度敏感、沒競爭時幾乎無關；「優先權＋立即搶占」是必要條件；專屬政策勝過一行 chrt 的地方在自旋型 worker 的延遲節奏、背景飢餓控制與 SMT 擺放。", { bodySize: 14, fill: "E6F0FC" });
  s.addNotes("先講結論。四個數字分別對應四個發現：(1) 有干擾時 EEVDF 幾乎讓 LLM 停擺，SCHED_RR 等有立即搶占的排程器恢復到 100 tok/s 以上；(2) soft locality 是 scx_llm 在睡眠型 worker 下勝過單純優先權的原因；(3) 自旋型 worker 下，我們的 gang aging 解決了逐任務 aging 的代價；(4) -R 解決 SMT 上自旋 worker 擠在同一核心。下面的答案框是整份研究的一句話結論，後面每一段都在支持它。");
}

// ================================================================ 3 動機
{
  const s = base();
  title(s, "動機：本地 LLM 依然仰賴 CPU 排程", "提案的系統模型：Local LLM → CPU 端任務 → CPU 排程器 → GPU 執行");
  const boxes = [["本地 LLM\n（llama.cpp）", TINT], ["CPU 端任務\nworker、HTTP、tokenize", TINT], ["CPU 排程器\nEEVDF／sched_ext", "E6F0FC"], ["GPU 或 CPU\n實際運算", TINT]];
  boxes.forEach((b, i) => {
    const x = MX + i * 3.15;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.75, w: 2.6, h: 1.3, rectRadius: 0.08, fill: { color: b[1] }, line: { color: i === 2 ? ACCENT : "C9D3E0", width: i === 2 ? 2 : 1 } });
    s.addText(b[0], { x, y: 1.75, w: 2.6, h: 1.3, fontFace: FONT, fontSize: 15, bold: i === 2, color: INK, align: "center", valign: "middle", margin: 0 });
    if (i < 3) s.addShape(pres.shapes.RIGHT_ARROW, { x: x + 2.68, y: 2.22, w: 0.4, h: 0.36, fill: { color: "9FB0C8" }, line: { color: "9FB0C8" } });
  });
  bullets(s, [
    { b: "LLM 很少獨占機器：", t: "編譯、瀏覽器、其他服務都在搶同一批 CPU 核心。" },
    { b: "Linux 預設排程器（EEVDF）是通用的公平分享排程器，", t: "它不知道哪些執行緒正在服務互動式的 LLM 請求。" },
    { b: "sched_ext（Linux 6.12+）", t: "讓排程器以 BPF 撰寫、執行期載入，出錯會自動卸載回到 EEVDF，適合實驗專屬政策。" },
    { b: "產業動機：", t: "Meta 在 LPC 2025 報告把 sched_ext 用在 AI 訓練叢集，CPU 排程延遲會讓工作無法及時送進 GPU。" },
  ], MX, 3.45, 7.4, 3.3, { fontSize: 15 });
  card(s, 8.45, 3.45, 4.28, 3.15, "本研究不預設結論", "提案明訂以實驗驗證為主：如果自製排程器沒有比較好，也要找出原因（GPU 瓶頸、排程器開銷，或 CPU 排程影響有限）。負面或有條件的答案同樣是答案。", { bodySize: 14, icon: "!", iconColor: "F47230" });
  s.addNotes("說明為什麼要研究 CPU 排程：即使 GPU 做大部分運算，推論管線仍然有很多 CPU 任務；在 CPU-only 部署時更是全部都在 CPU。重點是 EEVDF 不知道誰是 LLM。sched_ext 讓我們可以不改核心就試新政策。右邊強調：我們沒有預設自己會贏，這點在後面 SCHED_RR 的比較很重要。");
}

// ================================================================ 4 背景：排程器
{
  const s = base();
  title(s, "背景：比較的排程機制", "權重（份額）與立即搶占是兩件不同的事");
  const cards = [
    ["EEVDF（預設）", "依權重分配 CPU 時間，挑「合格且虛擬截止時間最早」者。nice／cgroup 權重改的是份額，不保證喚醒後立刻執行。", "8C8C8C"],
    ["SCHED_RR", "即時排程類別（chrt -r 50）：立即搶占所有一般任務，直到自己阻塞或用完 100 ms 時間片。設定只要一行指令。", "F47230"],
    ["sched_ext", "以 BPF 回呼（select_cpu、enqueue、dispatch…）和 dispatch queue（DSQ）實作排程；錯誤時自動卸載回 EEVDF。", ACCENT],
  ];
  cards.forEach((c, i) => card(s, MX + i * 4.1, 1.7, 3.85, 2.6, c[0], c[1], { bodySize: 15, icon: String(i + 1), iconColor: c[2] }));
  card(s, MX, 4.6, 12.13, 2.1, "對照組設計（提案要求：區分「用了 sched_ext」與「特定政策」的效果）", [
    { b: "scx_fifo：", t: "單一全域 FIFO，沒有任何政策 → 量出 sched_ext 框架本身的成本。" },
    { b: "scx_prio：", t: "嚴格兩類優先權＋搶占，但沒有 locality 與 aging → 量出優先權本身的效果。" },
    { b: "scx_llm：", t: "完整政策（優先權＋soft locality＋aging，加上後來新增的 gang aging 與 SMT spread）。" },
  ], { bodySize: 14 });
  s.addNotes("這頁是後面所有結果的基礎。EEVDF 的權重只改份額；SCHED_RR 則是立即搶占。sched_ext 的對照組設計是提案就要求的：scx_fifo 代表沒有政策的 sched_ext，可以把框架成本和政策效果分開；scx_prio 代表只有優先權。");
}

// ================================================================ 5 barrier
{
  const s = base();
  title(s, "關鍵工作負載特性：OpenMP barrier 與 straggler 放大", "llama.cpp 用一組 worker 計算每個運算，算完在 barrier 會合，每秒數萬次");
  // 示意：兩列 worker
  text(s, "正常：7 個 worker 同時到達 barrier", MX, 1.65, 6, 0.4, { fontSize: 14, bold: true });
  workers(s, MX, 2.15, 0.55, 0.18, -1, ACCENT, ACCENT);
  s.addShape(pres.shapes.LINE, { x: MX + 7 * 0.73 + 0.1, y: 2.0, w: 0, h: 0.85, line: { color: INK, width: 2, dashType: "dash" } });
  text(s, "barrier", MX + 7 * 0.73 + 0.2, 2.25, 1.2, 0.4, { fontSize: 12, color: MUTED });
  text(s, "一個 worker 被背景任務搶走 CPU、被遷移或與另一個 worker 共用實體核心", MX, 3.25, 6.6, 0.45, { fontSize: 14, bold: true });
  workers(s, MX, 3.8, 0.55, 0.18, 4, ACCENT, "F47230");
  s.addShape(pres.shapes.LINE, { x: MX + 7 * 0.73 + 0.1, y: 3.65, w: 0, h: 1.25, line: { color: INK, width: 2, dashType: "dash" } });
  text(s, "其餘 6 個都在等它\n（睡眠或空轉）", MX + 7 * 0.73 + 0.2, 3.85, 2.1, 0.8, { fontSize: 12, color: BAD });
  card(s, 7.95, 1.65, 4.78, 3.3, "為什麼排程對 LLM 特別重要", [
    "整個請求的速度 = 最慢 worker 的速度",
    "延遲一個執行緒 → 整組一起等：straggler 放大",
    "因此「保護整組 worker」比「保護單一執行緒」重要",
  ], { bodySize: 14 });
  card(s, MX, 5.25, 12.13, 1.5, "worker 在 barrier 怎麼等，是下一頁的隱藏變數", "libgomp 先自旋（spin）GOMP_SPINCOUNT 次，再用 futex 睡眠（sleep）。睡眠型：瓶頸是喚醒延遲；自旋型：瓶頸是 CPU 份額與誰被搶占。", { bodySize: 14, fill: "E6F0FC" });
  s.addNotes("這是整份研究最重要的觀念。llama.cpp 每個運算後所有 worker 要在 barrier 會合，一秒幾萬次。只要一個 worker 被延遲，例如被背景任務搶走、被遷移到冷的 CPU，或和另一個 worker 擠在同一個實體核心，其他 worker 全部要等。所以排程政策要保護的是整組 worker。worker 等待的方式有兩種：自旋或睡眠，下一頁說明這是誰決定的。");
}

// ================================================================ 6 libgomp
{
  const s = base();
  title(s, "隱藏變數：libgomp 依 CPU 型號決定 worker 睡眠或自旋", "同一個 binary，在 i9-14900K 上睡眠、在 Ryzen 7 7700 上自旋");
  image(s, "f02_spin_sweep", MX, 1.6, 6.6, 4.6);
  bullets(s, [
    { b: "原因：", t: "GCC ≥ 14 的 libgomp（config/linux/x86/spincount.h）偵測到混合架構 CPU（CPUID.7.0:EDX[15]）且未設定 OMP_WAIT_POLICY／GOMP_SPINCOUNT 時，把 spin count 從 300,000 降到 1。" },
    { b: "驗證：", t: "OMP_DISPLAY_ENV 顯示 i9 為 '1'、Ryzen 為 '300000'，函式庫版本完全相同（libgomp1 14.2.0）。" },
    { b: "後果：", t: "隊友機器上 nice −10 有效、scx_llm ≈ scx_prio；我們的機器正好相反。兩份資料都對，只是落在兩種 regime。" },
    { b: "對策：", t: "exp4 起每個實驗都明確設定 GOMP_SPINCOUNT=1（睡眠型）或 300000（自旋型），並記錄在 meta.json。" },
  ], 7.5, 1.65, 5.25, 5.1, { fontSize: 14 });
  src(s, "圖：EEVDF、無負載下 8 個 worker 的自願 context switch 次數對 GOMP_SPINCOUNT（對數座標）");
  s.addNotes("這是研究中途最大的發現。我們和隊友在不同機器上得到相反的結論，追查後發現是 libgomp 的一個預設值：在混合架構 x86（P-core＋E-core）上，spin count 被設成 1，所以 worker 每次 barrier 都睡眠，每秒約 43 萬次自願 context switch；在非混合架構的 Ryzen 上是 30 萬，所以 worker 自旋。左圖是掃描 GOMP_SPINCOUNT 的結果，曲線是連續的。從 exp4 開始，等待模式成為明確的實驗變因。");
}

// ================================================================ 7 實驗平台
{
  const s = base();
  title(s, "實驗方法：平台與工作負載");
  table(s, [
    ["項目", "設定"],
    ["CPU", "Intel Core i9-14900K（8 P-core＋16 E-core，32 執行緒，混合架構），governor = performance"],
    ["GPU／記憶體", "NVIDIA RTX 5080（只在 exp6 GPU offload 使用）／62 GB"],
    ["核心", "Linux 7.0.0-38（exp1–4）、7.0.0-42（exp5–9），CONFIG_SCHED_CLASS_EXT=y"],
    ["模型／執行環境", "Qwen2.5-0.5B-Instruct Q4_K_M；llama.cpp cdc0642（OpenMP）；-t = CPU 數，-np 4"],
    ["CPU 範圍", "每個 P-core 一條硬體執行緒：exp1–4 為 8 個，exp5 起 7 個（一顆核心不穩定已下線）；SMT 實驗用兩條兄弟執行緒"],
    ["請求", "prompt 128 tokens、輸出 64 tokens；單一請求 20 個（並行度 1）；多請求 48 個（並行度 4）；預熱 2 個"],
    ["背景干擾", "stress-ng --cpu N --cpu-method matrixprod（N = CPU 數）；exp2 另測平行編譯 llama.cpp"],
    ["等待模式", "GOMP_SPINCOUNT = 1（睡眠型）或 300000（自旋型），exp4 起明確設定"],
    ["重複", "每格 3 次、排程器順序以固定種子隨機化；報告中位數與最小–最大範圍"],
  ], MX, 1.4, 12.13, [2.3, 9.83], { fontSize: 13, rowH: 0.52, align: "left" });
  src(s, "原始資料：desktop-linux:~/workspace/sched_ext_LLM_research/results/（每次執行一個 raw JSON＋meta.json）");
  s.addNotes("實驗平台。注意兩點：一是 exp5 以後只用 7 個 P-core，因為一顆核心不穩定被下線，所以 exp1–4 和 exp5–9 的絕對數字不能直接比較；二是每格重複 3 次、順序隨機，報告中位數和範圍。");
}

// ================================================================ 8 情境與指標
{
  const s = base();
  title(s, "四種情境與量測指標");
  const sc = [["single", "單一請求", "1 個 client，無背景", "基準；檢查排程器本身的開銷"],
    ["multi", "多請求", "4 個並行 client，無背景", "多使用者同時推論"],
    ["interference", "干擾＋單一請求", "1 個 client＋stress-ng", "放大排程政策的差異"],
    ["interference_multi", "干擾＋多請求", "4 個 client＋stress-ng", "最嚴苛的情境"]];
  sc.forEach((c, i) => {
    const x = MX + i * 3.08;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.5, w: 2.85, h: 2.1, rectRadius: 0.08, fill: { color: i >= 2 ? "FDEBDD" : TINT }, line: { color: i >= 2 ? "FDEBDD" : TINT } });
    s.addText(c[1], { x: x + 0.2, y: 1.62, w: 2.5, h: 0.45, fontFace: FONT, fontSize: 18, bold: true, color: INK, margin: 0 });
    s.addText(c[0], { x: x + 0.2, y: 2.07, w: 2.5, h: 0.3, fontFace: "Consolas", fontSize: 11, color: MUTED, margin: 0 });
    s.addText(c[2] + "\n" + c[3], { x: x + 0.2, y: 2.45, w: 2.5, h: 1.05, fontFace: FONT, fontSize: 13, color: INK, margin: 0, valign: "top" });
  });
  card(s, MX, 3.9, 5.95, 2.85, "LLM 端指標", [
    "吞吐量（tok/s，生成 token 數／牆鐘時間）",
    "TTFT（第一個 token 的時間）",
    "ITL（token 間隔延遲）與端到端延遲",
    "P50／P95／P99",
  ], { bodySize: 14 });
  card(s, MX + 6.2, 3.9, 5.93, 2.85, "排程器端指標", [
    "自願／非自願 context switch、遷移次數（/proc）",
    "背景負載取得的 CPU 數（CPU 時間 ÷ 牆鐘時間）",
    "每 20 ms 取樣：LLM 執行緒是否共用 CPU 佇列或實體核心",
    "scx_llm 計數器與等待時間直方圖、GPU 使用率",
  ], { bodySize: 14 });
  s.addNotes("四個情境對應提案的三種工作負載，再加上干擾＋多請求這個最嚴苛的組合。指標分 LLM 端和排程器端。特別說明「背景 CPU 數」：保護 LLM 的代價是背景負載拿到的 CPU 變少，這個取捨必須和 LLM 指標一起報告。");
}

// ================================================================ 9 排程器一覽
{
  const s = base();
  title(s, "比較的排程器與設定");
  table(s, [
    ["名稱", "類別", "LLM 優先權", "搶占", "Locality", "飢餓控制"],
    ["eevdf", "EEVDF（預設）", "無（公平份額）", "一般喚醒搶占", "核心預設", "公平份額"],
    ["eevdf_nice", "EEVDF", "nice −10（含 autogroup）", "一般", "核心預設", "公平份額"],
    ["eevdf_rt", "SCHED_RR", "即時，chrt -r 50", "立即", "核心預設", "只有 RT throttling"],
    ["scx_fifo", "sched_ext", "無（單一 FIFO）", "無", "無", "FIFO"],
    ["scx_prio", "sched_ext", "嚴格兩類", "踢遠端 CPU", "無", "背景延遲 1 s"],
    ["scx_llm", "sched_ext", "兩類 EDF", "在原 CPU 就地搶占", "soft", "aging，bg_lag 20 ms"],
    ["scx_llm -l 5 / 80", "sched_ext", "兩類 EDF", "就地", "soft", "aging，bg_lag 5／80 ms"],
    ["scx_llm -G 10 / 18", "sched_ext", "時間窗兩類", "就地", "soft", "gang 時間窗 10%／18%"],
    ["scx_llm -R／-S／-C", "sched_ext", "兩類 EDF", "就地", "soft＋SMT spread／sticky／idle core", "aging"],
    ["scx_llm -L／-P", "sched_ext", "兩類 EDF", "就地／無", "無／soft", "aging（消融用）"],
  ], MX, 1.35, 12.13, [2.35, 1.75, 2.0, 2.1, 2.3, 1.63], { fontSize: 12, rowH: 0.45, highlight: [6] });
  src(s, "exp2 另測 eevdf_nice_noag（關閉 autogroup）與 eevdf_cgw（cgroup cpu.weight 10000 vs 100），結果與 EEVDF 無差別");
  s.addNotes("這是所有比較對象。EEVDF 這邊從只用 nice，加強到 cgroup 權重和 SCHED_RR，回應 exp1 報告指出對照組太弱的問題。sched_ext 這邊有兩個對照組和 scx_llm 的各種變體。");
}

// ================================================================ 10 實驗歷程
{
  const s = base();
  title(s, "實驗歷程：九輪實驗，每輪回答上一輪留下的問題");
  const steps = [
    ["exp1", "10-12", "排程有影響嗎？", "EEVDF 4.6 vs scx_llm 102 tok/s"],
    ["exp2", "10-23", "強化基準、消融", "SCHED_RR 最強；locality 解釋差距"],
    ["exp3", "10-24", "SMT、aging", "aging 從未觸發"],
    ["分析", "10-26", "兩台機器為何矛盾？", "libgomp spin count"],
    ["exp4", "11-01", "兩種等待模式", "aging 只在自旋時觸發，代價 60%"],
    ["exp5", "12-03", "gang aging", "比逐任務 aging 好 71%"],
    ["exp6", "12-04", "SMT spread、GPU", "-R 幾乎沒觸發（bug）"],
    ["exp7", "12-05", "修好的 -R", "SMT 差距 22% → 6%"],
    ["exp8", "12-06", "SMT 全滿干擾", "-R 無效；gang 有空閒 CPU 時有害"],
    ["exp9", "12-06", "最終總表＋scx_fifo", "固定成本與 collapse 歸因"],
  ];
  const y0 = 2.55, x0 = MX + 0.1, dx = 1.22;
  s.addShape(pres.shapes.LINE, { x: x0, y: y0, w: dx * 9 + 0.2, h: 0, line: { color: "C9D3E0", width: 2 } });
  steps.forEach((st, i) => {
    const x = x0 + i * dx;
    const hi = ["分析", "exp5", "exp7", "exp9"].includes(st[0]);
    s.addShape(pres.shapes.OVAL, { x: x - 0.14 + 0.1, y: y0 - 0.14, w: 0.28, h: 0.28, fill: { color: hi ? ACCENT : "9FB0C8" }, line: { color: WHITE, width: 1.5 } });
    s.addText(st[0], { x: x - 0.4 + 0.1, y: 1.55, w: 0.8, h: 0.4, fontFace: FONT, fontSize: 15, bold: true, color: hi ? ACCENT : INK, align: "center", margin: 0 });
    s.addText(st[1], { x: x - 0.4 + 0.1, y: 1.95, w: 0.8, h: 0.3, fontFace: FONT, fontSize: 10.5, color: MUTED, align: "center", margin: 0 });
    s.addText(st[2], { x: x - 0.55 + 0.1, y: 2.85, w: 1.1, h: 0.95, fontFace: FONT, fontSize: 11.5, bold: true, color: INK, align: "center", margin: 0, valign: "top" });
    s.addText(st[3], { x: x - 0.55 + 0.1, y: 3.8, w: 1.1, h: 1.3, fontFace: FONT, fontSize: 10.5, color: MUTED, align: "center", margin: 0, valign: "top" });
  });
  card(s, MX, 5.35, 12.13, 1.4, "閱讀方式", "後面的結果依「發現」而不是依實驗輪次組織；主表數字來自 exp9（同一設定、7 P-core、兩種等待模式），aging 變體來自 exp7、GPU 來自 exp6，exp7 與 exp9 的相同格子差異在 2% 以內。", { bodySize: 14 });
  s.addNotes("研究是逐步推進的，每輪都回答上一輪留下的問題。藍色是轉折點：10-26 發現 libgomp 的預設值；exp5 提出 gang aging；exp7 修好 SMT spread；exp9 做最終總表並加入 scx_fifo 對照組。");
}

// ================================================================ 11 section
function section(n, t, sub, notes) {
  const s = base({ dark: true });
  s.addText(n, { x: MX, y: 1.9, w: 3, h: 1.5, fontFace: FONT, fontSize: 80, bold: true, color: ACCENT, margin: 0 });
  s.addText(t, { x: MX, y: 3.45, w: 11, h: 0.9, fontFace: FONT, fontSize: 36, bold: true, color: WHITE, margin: 0 });
  s.addText(sub, { x: MX, y: 4.4, w: 11, h: 0.8, fontFace: FONT, fontSize: 17, color: "C9D6EA", margin: 0, valign: "top" });
  workers(s, MX, 5.75, 0.3, 0.12, 4, "2E4A7A", "F47230");
  s.addNotes(notes);
}
section("01", "scx_llm 的設計", "以 BPF 實作的 sched_ext 排程器：分類、優先權、soft locality、aging，以及研究中新增的 gang aging 與 SMT spread",
  "接下來介紹我們的排程器 scx_llm。");

// ================================================================ 12 架構
{
  const s = base();
  title(s, "scx_llm 架構", "584 行 BPF C＋579 行使用者空間載入器；LLM 執行緒以 PID／TID／名稱／cgroup 登記到 BPF hash map");
  image(s, "f01_arch", MX + 0.6, 1.55, 10.9, 5.2);
  s.addNotes("左邊是任務分類：使用者空間程式每 200 ms 掃描一次，把 llama-server 的執行緒登記到 BPF map。兩類任務各有一個依 deadline 排序的佇列；deadline 包含等待開始時間，背景任務多加 bg_lag，所以背景任務等得夠久就會勝過新來的 LLM 任務，這就是 aging。上方藍框是 LLM 的捷徑，也就是 soft locality：喚醒時回到原 CPU、原 CPU 在跑背景任務就地搶占、slice 用完沒人等就留在原 CPU。");
}

// ================================================================ 13 機制
{
  const s = base();
  title(s, "五個機制：提案的三個＋研究中新增的兩個");
  const m = [
    ["優先權＋立即搶占", "deadline = wait_start + class_lag + slice·100/w，LLM 的 class_lag = 0；LLM 入隊時用 SCX_ENQ_PREEMPT／SCX_KICK_PREEMPT 立刻搶占跑背景任務的 CPU。", "1", ACCENT],
    ["Soft locality", "喚醒時優先回到原 CPU；原 CPU 在跑背景任務就插入該 CPU 的本地佇列就地搶占（preempt_local）；slice 用完且沒人等就留在原 CPU（keep_local）。", "2", ACCENT],
    ["Aging（等待補償）", "背景任務的 class_lag = bg_lag（預設 20 ms）：等滿 bg_lag 就勝過新到的 LLM 任務，並獲得一個 slice 的保護（starve_guard 計數）。", "3", ACCENT],
    ["Gang aging（-G，exp5 新增）", "不讓單一背景任務搶走單一 worker，而是每 50 ms 的前 p%（gang18 = 9 ms）把所有 CPU 一起讓給背景；slice 在時間窗邊界切齊。", "4", GOOD],
    ["SMT spread（-R，exp6 新增、exp7 修正）", "slice 用完時，若同一實體核心的兄弟執行緒也在跑 LLM，且有完全閒置的核心，就搬過去。需要 SCX_OPS_ENQ_LAST，並且要踢自己的 CPU。", "5", "F2A600"],
  ];
  m.forEach((c, i) => {
    const col = i % 3, row = Math.floor(i / 3);
    const w = row === 0 ? 3.9 : 5.95, x = row === 0 ? MX + col * 4.115 : MX + col * 6.18, y = row === 0 ? 1.4 : 4.2;
    card(s, x, y, w, 2.55, c[0], c[1], { icon: c[2], iconColor: c[3], bodySize: 14.5, headSize: 16 });
  });
  s.addNotes("五個機制。前三個是提案就有的：優先權加立即搶占、soft locality、aging。後兩個是研究過程中發現有必要才加的：gang aging 解決自旋型 worker 下 aging 造成整組等待的問題；SMT spread 解決自旋型 worker 擠在同一實體核心的問題。另外有 -L、-P 兩個消融開關，以及 -S、-C 兩個實驗性選項。開發中還修了一個 bug：背景佇列空的時候 bg_overdue() 會誤判成逾期，exp7 驗證修正前後數字沒有可量測的差別。");
}

section("02", "實驗結果", "無干擾 → 有干擾 → 延遲節奏 → locality → aging 與 gang → SMT → GPU → 再現性", "接下來是結果，依發現組織。");

// ================================================================ 15 無干擾
{
  const s = base();
  title(s, "結果 1：無干擾時，sched_ext 有固定成本（僅睡眠型）", "exp9，7 P-core；相對 EEVDF 的吞吐量變化（%），3 次中位數");
  const groups = [["spin1", "single", "睡眠型・單一"], ["spin1", "multi", "睡眠型・多請求"], ["spin300000", "single", "自旋型・單一"], ["spin300000", "multi", "自旋型・多請求"]];
  const cats = groups.map((g) => ({ label: g[2], m: g[0], sc: g[1] }));
  bars(s, cats, ["eevdf_nice", "eevdf_rt", "scx_fifo", "scx_prio", "scx_llm"],
    (c, k) => r1(100 * (x9(c.m, c.sc, k).t / x9(c.m, c.sc, "eevdf").t - 1)), MX, 1.45, 7.7, 5.3,
    { valAxisMinVal: -20, valAxisMaxVal: 15, valAxisMajorUnit: 5, dataLabelFormatCode: "0", valAxisLabelFormatCode: "0",
      valAxisTitle: "相對 EEVDF（%）", showValAxisTitle: true, dataLabelFontSize: 8 });
  stat(s, 8.6, 1.5, 4.1, "−4% ／ −17%", "睡眠型 worker：單一請求／多請求，所有 sched_ext 變體（含沒有政策的 scx_fifo）都一樣", BAD, { bigSize: 30, lh: 0.9 });
  stat(s, 8.6, 3.35, 4.1, "≈ 0", "自旋型 worker：所有排程器在 ±2% 內（多請求時 EEVDF 本身變異 284–313）", GOOD, { bigSize: 30, lh: 0.9 });
  text(s, "scx_fifo 和完整政策損失一樣多 → 成本來自 sched_ext 的喚醒路徑，不是任何政策決策。", 8.6, 5.25, 4.1, 1.4, { fontSize: 14, bold: true });
  s.addNotes("沒有背景負載時，政策幾乎沒有決策空間：每次喚醒都有閒置 CPU。睡眠型 worker 下，所有 sched_ext 排程器都比 EEVDF 慢：單一請求約 4%、多請求 14 到 17%，而且沒有政策的 scx_fifo 也一樣，所以這是框架的固定成本。自旋型 worker 下幾乎沒有喚醒，成本消失。");
}

// ================================================================ 16 固定成本的原因
{
  const s = base();
  title(s, "固定成本從哪裡來：喚醒路徑，而不是遷移本身", "右圖：單一請求吞吐量對 LLM 遷移次數（● 睡眠型　■ 自旋型）");
  image(s, "f05_no_interference", MX, 1.45, 12.13, 3.9);
  bullets(s, [
    { b: "症狀：", t: `睡眠型 worker 下 sched_ext 每秒遷移 LLM 執行緒 ${fmt(x9("spin1", "single", "scx_fifo").mig_s)}–${fmt(x9("spin1", "single", "scx_prio").mig_s)} 次，EEVDF ${fmt(x9("spin1", "single", "eevdf").mig_s)} 次；SMT 上是約 16–21 萬次對 60–80 次。` },
    { b: "實驗：", t: "exp4 的 -S（sticky）把 SMT 上的遷移從 209,610 降到 29 次／秒，但吞吐量只回來 3–6%。" },
    { b: "結論：", t: "成本跟著喚醒率（約每秒 45 萬次）走，不是跟著遷移次數；要再細分需要核心層級的 profiling（未完成）。" },
  ], MX, 5.45, 12.13, 1.6, { fontSize: 14 });
  s.addNotes("固定成本的症狀是大量遷移：預設的 idle CPU 選擇偏好完全閒置的核心，所以會把喚醒的 worker 搬離原 CPU。但 -S 把遷移幾乎歸零，吞吐量只回來 3 到 6%，所以真正的成本是每次喚醒走 sched_ext 路徑的開銷。這一點我們量到了但沒有在指令層級解釋。");
}

// ================================================================ 17 干擾
{
  const s = base();
  title(s, "結果 2：有干擾時，優先權是必要條件；只換成 sched_ext 沒有用", "exp9，stress-ng 佔滿 7 個 CPU；吞吐量 tok/s（對數座標，誤差線為 3 次的最小–最大，斜線格只跑 5／12 個請求）");
  image(s, "f03_interference", MX + 1.2, 1.4, 9.7, 4.65);
  bullets(s, [
    { b: "EEVDF 與 scx_fifo 都 collapse：", t: "loading 一個 sched_ext 排程器本身沒有幫助，所有改善都來自政策。" },
    { b: "權重不夠：", t: "nice −10 在睡眠型下和 EEVDF 一樣差，在自旋型下忽高忽低（各輪 26–144 tok/s）。" },
  ], MX, 6.1, 12.13, 0.95, { fontSize: 13.5 });
  s.addNotes("這是核心結果。左邊睡眠型、右邊自旋型。EEVDF 只剩 6 和 0.5 tok/s，scx_fifo 一樣 collapse，表示換成 sched_ext 本身沒有用。所有有立即搶占的排程器——SCHED_RR、scx_prio、scx_llm——都恢復到幾十到一百多 tok/s。scx_llm 在自旋型下比較低（58），那是 aging 給背景時間的代價，後面會講。EEVDF 和 scx_fifo 的干擾格只跑 5／12 個請求，因為一次重複要超過一小時。");
}

// ================================================================ 18 兩種 regime 為什麼失敗
{
  const s = base();
  title(s, "兩種 regime 失敗的原因不同", "exp9 干擾＋單一請求：ITL P99 與背景負載取得的 CPU");
  const sch = ["eevdf", "eevdf_nice", "eevdf_rt", "scx_fifo", "scx_prio", "scx_llm"];
  const rows = [["排程器", "睡眠型 tok/s", "ITL P99 (ms)", "背景 CPU", "自旋型 tok/s", "ITL P99 (ms)", "背景 CPU"]];
  sch.forEach((k) => {
    const a = x9("spin1", "interference", k), b = x9("spin300000", "interference", k);
    rows.push([NAME[k], fmt(a.t), fmt(a.itl99), a.bg_cpus.toFixed(2), fmt(b.t), fmt(b.itl99), b.bg_cpus.toFixed(2)]);
  });
  table(s, rows, MX, 1.4, 12.13, [2.4, 1.6, 1.65, 1.5, 1.6, 1.78, 1.6], { fontSize: 13, rowH: 0.42, highlight: [6] });
  card(s, MX, 4.6, 5.95, 2.15, "睡眠型：瓶頸是喚醒延遲", "每次 barrier 喚醒 7 個 worker，被喚醒的 worker 排在 CPU 密集任務後面；權重不會縮短這段等待 → ITL 卡在約 690 ms（exp1 起每一輪都一樣）。", { bodySize: 13.5 });
  card(s, MX + 6.2, 4.6, 5.93, 2.15, "自旋型：瓶頸是被搶占的 straggler", `EEVDF 其實給了 LLM 一半的 CPU（背景只拿到 ${x9("spin300000", "interference", "eevdf").bg_cpus.toFixed(1)}／7），但 worker 把時間花在 barrier 空轉，等那個被搶走的 worker → ITL 超過 2 s。`, { bodySize: 13.5, fill: "FDEBDD" });
  s.addNotes("同樣是 collapse，原因不同。睡眠型下 worker 每次都要被喚醒，在 EEVDF 下要排在 stress-ng 後面，nice 只改份額不改喚醒延遲。自旋型下 LLM 拿到很多 CPU 時間，但都浪費在空轉。表格裡也看到背景 CPU 的代價：SCHED_RR 和 scx_llm 只留給背景 1.5 個 CPU 左右。");
}

// ================================================================ 19 ITL CDF
{
  const s = base();
  title(s, "結果 3：SCHED_RR 在自旋型下每 100 ms 爆發一次", "exp9 干擾＋單一請求，token 間隔的累積分布（虛線：RR 時間片 100 ms）");
  image(s, "f06_itl_cdf", MX, 1.45, 12.13, 4.3);
  bullets(s, [
    { b: "自旋型＋SCHED_RR：", t: "約 70% 的間隔小於 0.1 ms，其餘落在 100 ms 的倍數——worker 一直跑到時間片用完，負責串流 token 的 HTTP 執行緒才輪到，一次吐出一批 token。" },
    { b: "ITL P99 = 99.9 ms：", t: "只要自旋 worker 佔滿所有 P-core，單一請求時即使沒有背景負載也一樣；scx_prio／scx_llm 以 5 ms slice 排程，維持 6–15 ms 的穩定節奏。" },
  ], MX, 5.85, 12.13, 1.2, { fontSize: 13.5 });
  s.addNotes("吞吐量看不出 token 怎麼送達。右圖自旋型下，SCHED_RR 的曲線是兩段式：大部分間隔幾乎是零，其餘是 100 ms 的倍數，因為 HTTP 串流執行緒要等 RR 時間片用完才能跑，使用者看到的就是每 100 ms 跳一批字。這是專屬政策相對 SCHED_RR 的第一個質性優勢。");
}

// ================================================================ 20 locality 消融
{
  const s = base();
  title(s, "結果 4：scx_llm 勝過單純優先權的原因是 soft locality", "exp2 消融，8 P-core，睡眠型 worker，stress-ng 干擾");
  const sch = ["eevdf", "scx_llm_nopreempt", "scx_prio", "scx_llm_noloc", "scx_llm", "eevdf_rt"];
  const cats = [{ label: "干擾＋單一請求", sc: "interference" }, { label: "干擾＋多請求", sc: "interference_multi" }];
  bars(s, cats, sch, (c, k) => r1(cell("exp2_stress", c.sc, k).t), MX, 1.45, 7.3, 5.3,
    { valAxisMinVal: 0, valAxisMaxVal: 350, valAxisMajorUnit: 50, dataLabelFormatCode: "0", valAxisTitle: "吞吐量（tok/s）", showValAxisTitle: true, legendFontSize: 11 });
  const L = cell("exp2_stress", "interference", "scx_llm"), P = cell("exp2_stress", "interference", "scx_prio");
  stat(s, 8.25, 1.45, 4.5, "+32% ／ +41%", "scx_llm 相對 scx_prio（單一／多請求）；關掉 locality（-L）就和 scx_prio 完全一樣（差 < 0.3%）", ACCENT, { bigSize: 30, lh: 0.95 });
  stat(s, 8.25, 3.2, 4.5, `${fmt(L.c_preempt_local_s)}／s`, `scx_llm 在原 CPU 就地搶占的次數；scx_prio 改為踢遠端 CPU ${fmt(P.c_preempt_remote_s)}／s，LLM 遷移 ${fmt(P.mig_s)}／s（scx_llm：${fmt(L.mig_s)}）`, INK, { bigSize: 26, lh: 1.0 });
  text(s, `locality 沒有讓運算更有效率（每 CPU 秒 16.7 vs 18.6 tokens），而是幫 LLM 搶到更多 CPU：背景從 ${P.bg_cpus.toFixed(2)} 降到 ${L.bg_cpus.toFixed(2)} 個 CPU。`, 8.25, 5.3, 4.5, 1.45, { fontSize: 13.5, bold: true });
  s.addNotes("消融實驗。關掉 locality 的 scx_llm 和 scx_prio 在每一格都相同，所以差距完全來自 locality；關掉搶占則只剩 39.9 tok/s。機制是：scx_llm 在 worker 原本的 CPU 上就地搶占背景任務，每秒 47 萬次；scx_prio 則踢遠端 CPU，中間留了一段背景任務還在跑的空窗。locality 沒有讓每個 CPU 秒產生更多 token，而是讓 LLM 拿到更多 CPU。自旋型 worker 下沒有喚醒，locality 就沒有作用。");
}

// ================================================================ 21 aging 代價
{
  const s = base();
  title(s, "結果 5：逐任務 aging 在自旋型下觸發，代價很高", "exp7，7 P-core，自旋型 worker，干擾；調整 bg_lag");
  image(s, "f09_bg_lag", MX, 1.45, 12.13, 3.65);
  const a = cell("exp7_aging_spin300000", "interference", "scx_llm"), p = cell("exp7_aging_spin300000", "interference", "scx_prio");
  stat(s, MX, 5.15, 3.6, `${fmt(a.t)} vs ${fmt(p.t)}`, `scx_llm（bg_lag 20 ms）vs scx_prio tok/s；背景 CPU ${a.bg_cpus.toFixed(2)} vs ${p.bg_cpus.toFixed(2)}`, BAD, { bigSize: 28, lh: 0.8 });
  text(s, "exp1–exp3 中 starve_guard 從沒觸發：睡眠型 worker 會留下空檔，背景總有 CPU 可用。自旋型 worker 不會主動讓出 CPU，aging 終於觸發（每秒約 890 次）——但每次只搶走一個 worker 一整個 slice，其他 6 個在下一個 barrier 空轉等它，背景每拿到 1 ms，LLM 就損失好幾 ms。", 4.6, 5.2, 8.13, 1.6, { fontSize: 14 });
  s.addNotes("提案的等待時間補償在前三輪實驗完全沒有被測到，因為睡眠型 worker 會讓出 CPU。自旋型下它終於觸發了，結果很貴：吞吐量從 143 掉到 59。bg_lag 的掃描顯示這是一個單調的取捨旋鈕，但交換比率很差，原因就是 straggler 放大。");
}

// ================================================================ 22 gang pareto
{
  const s = base();
  title(s, "結果 6：gang aging 改變的是「怎麼給」背景時間", "LLM 吞吐量 vs 背景取得的 CPU（exp7，自旋型，7 P-core；EEVDF 取自 exp9）");
  image(s, "f08_aging_pareto", MX, 1.45, 8.4, 5.3);
  const g = (sc, k) => cell("exp7_aging_spin300000", sc, k);
  stat(s, 9.3, 1.5, 3.45, "+72%", `單一請求：${fmt(g("interference", "scx_llm").t)} → ${fmt(g("interference", "scx_llm_gang18").t)} tok/s（背景 ${g("interference", "scx_llm").bg_cpus.toFixed(2)} → ${g("interference", "scx_llm_gang18").bg_cpus.toFixed(2)}）`, GOOD, { bigSize: 40, lh: 0.8 });
  stat(s, 9.3, 3.25, 3.45, "+84%", `多請求：${fmt(g("interference_multi", "scx_llm").t)} → ${fmt(g("interference_multi", "scx_llm_gang18").t)} tok/s（背景 ${g("interference_multi", "scx_llm").bg_cpus.toFixed(2)} → ${g("interference_multi", "scx_llm_gang18").bg_cpus.toFixed(2)}）`, GOOD, { bigSize: 40, lh: 0.8 });
  text(s, "每 50 ms 的前 9 ms 所有 CPU 一起給背景：worker 同時停下，沒有人為缺席的同伴空轉。gang aging 落在 Pareto 前緣上，支配所有給背景相近份額的逐任務 aging。", 9.3, 5.0, 3.45, 1.8, { fontSize: 13 });
  s.addNotes("gang aging 是本研究最重要的新機制。在背景拿到幾乎相同 CPU 的情況下，吞吐量從 59 提高到 102，多請求從 132 到 243。原理是讓所有 worker 一起停，而不是一次停一個。圖上 SCHED_RR 和 scx_prio 在前緣的另一端：LLM 最快，但背景只拿到 0.4 到 0.6 個 CPU，而且沒有旋鈕可以調。");
}

// ================================================================ 23 gang 何時有效
{
  const s = base();
  title(s, "gang aging 不是預設值：只有在 LLM 佔滿所有 CPU 時才有效", "gang 18% 相對逐任務 aging（scx_llm）的吞吐量變化；標籤為 scx_llm → gang 的 tok/s");
  image(s, "f10_gang_regimes", MX, 1.45, 8.0, 5.3);
  card(s, 8.85, 1.5, 3.88, 2.4, "有效（+72% ～ +84%）", "自旋型 worker 佔滿 7 個 CPU：逐任務 aging 會觸發並造成 straggler 放大，gang 把損失收回來。", { fill: "E3F4E6", bodySize: 13.5 });
  card(s, 8.85, 4.15, 3.88, 2.6, "有害（−13% ～ −17%）", "睡眠型 worker 已留空檔給背景；SMT 全滿（14 CPU／7 執行緒）或 GPU offload 時背景本來就有空閒 CPU。gang 時間窗只是額外拿走 LLM 18% 的時間，GPU 上 ITL P99 還從 1.7 升到 8.7 ms。", { fill: "FDEBDD", bodySize: 13 });
  s.addNotes("gang aging 只在一種情況有效：自旋型 worker 把所有 CPU 佔滿，逐任務 aging 會觸發的時候。其他情況下背景本來就拿得到 CPU，gang 時間窗只是白白拿走 LLM 的時間。所以它應該是偵測到自旋並且 CPU 飽和時才開的模式，不是預設值。");
}

// ================================================================ 24 SMT
{
  const s = base();
  title(s, "結果 7：SMT 擺放——自旋型 worker 擠在同一實體核心", "exp7，7 核心／14 個邏輯 CPU，無背景；吞吐量（tok/s）");
  const groups = [["spin1", "single", "睡眠型・單一"], ["spin1", "multi", "睡眠型・多請求"], ["spin300000", "single", "自旋型・單一"], ["spin300000", "multi", "自旋型・多請求"]];
  const cats = groups.map((g) => ({ label: g[2], m: g[0], sc: g[1] }));
  bars(s, cats, ["eevdf", "eevdf_rt", "scx_llm", "scx_llm_spread"], (c, k) => r1(cell(`exp7_smt_${c.m}`, c.sc, k).t), MX, 1.45, 7.6, 5.3,
    { valAxisMinVal: 0, valAxisMaxVal: 400, valAxisMajorUnit: 50, dataLabelFormatCode: "0", valAxisTitle: "吞吐量（tok/s）", showValAxisTitle: true });
  const sm = (k) => cell("exp7_smt_spin300000", "multi", k);
  stat(s, 8.5, 1.5, 4.25, "+23%", `scx_llm -R 自旋型多請求：${fmt(sm("scx_llm").t)} → ${fmt(sm("scx_llm_spread").t)} tok/s（EEVDF ${fmt(sm("eevdf").t)}），差距 23% → 6%`, "C88A00", { bigSize: 40, lh: 0.95 });
  stat(s, 8.5, 3.35, 4.25, `${sm("scx_llm").smt_shared.toFixed(2)} → ${sm("scx_llm_spread").smt_shared.toFixed(2)}`, `平均有幾個 LLM 執行緒與另一個 LLM 執行緒共用實體核心（EEVDF ${sm("eevdf").smt_shared.toFixed(2)}、SCHED_RR ${sm("eevdf_rt").smt_shared.toFixed(2)}）；每次執行只需約 100 次搬移`, INK, { bigSize: 30, lh: 1.1 });
  text(s, "共用核心的程度與吞吐量順序完全一致。睡眠型下 slice 不會用完，-R 不觸發，剩下的 17–23% 是喚醒路徑成本。", 8.5, 5.55, 4.25, 1.2, { fontSize: 13.5, bold: true });
  s.addNotes("SMT 實驗：7 個 worker 可以用 14 個邏輯 CPU。EEVDF 的 load balancer 會把它們一個核心放一個；sched_ext 的預設選擇對不睡眠的執行緒不會重新分散，所以自旋型下平均有一個 worker 和另一個 worker 擠在同一個實體核心，多請求慢了 23%。-R 在 slice 用完時把它搬走，每次執行只要約 100 次搬移，就把差距縮到 6%。SCHED_RR 擠得最嚴重，也最慢。");
}

// ================================================================ 25 SMT 全滿
{
  const s = base();
  title(s, "SMT 全滿干擾（exp8）：-R 只適用於有閒置核心的情況", "7 個 LLM 執行緒＋14 個 stress-ng 工作，14 個邏輯 CPU");
  image(s, "f12_smt_full", MX, 1.45, 12.13, 4.25);
  bullets(s, [
    { b: "-R：", t: "沒有完全閒置的核心，每次執行只觸發 0–10 次；自旋型無差別（124 vs 124），睡眠型反而 −9%、ITL P99 加倍——成本來自 -R 需要的 SCX_OPS_ENQ_LAST，機制未拆解。" },
    { b: "其他：", t: "EEVDF 再次 collapse（1.4–7.4 tok/s）；自旋型下 scx_llm ≈ scx_prio 勝過 SCHED_RR（多請求 241 vs 219，ITL P99 18 vs 71 ms）；背景有空閒 CPU，gang 18% 損失 15–17%。" },
  ], MX, 5.8, 12.13, 1.3, { fontSize: 13 });
  s.addNotes("這輪測 -R 和 gang 在 SMT 全滿干擾下的表現。-R 是無背景負載時的功能，有負載時沒有閒置核心可搬，還因為 ENQ_LAST 帶來成本。值得一提的是這裡自旋型下 scx_llm 和 scx_prio 都贏過 SCHED_RR，而且 ITL 好很多。");
}

// ================================================================ 26 GPU
{
  const s = base();
  title(s, "結果 8：GPU offload——最接近提案動機的情境", "exp6，整個模型放在 RTX 5080（-ngl 99），睡眠型 worker（自旋型差異 < 2%）");
  const cats = [{ label: "單一請求", sc: "single" }, { label: "干擾＋單一請求", sc: "interference" }, { label: "干擾＋多請求", sc: "interference_multi" }];
  bars(s, cats, ["eevdf", "eevdf_nice", "eevdf_rt", "scx_prio", "scx_llm", "scx_llm_gang18"], (c, k) => Math.round(cell("exp6_gpu_spin1", c.sc, k).t),
    MX, 1.45, 7.9, 5.3, { valAxisMinVal: 0, valAxisMaxVal: 2000, valAxisMajorUnit: 250, dataLabelFormatCode: "0", valAxisTitle: "吞吐量（tok/s）", showValAxisTitle: true, dataLabelFontSize: 8, legendFontSize: 11 });
  const g = (sc, k) => cell("exp6_gpu_spin1", sc, k);
  stat(s, 8.8, 1.5, 3.95, "−23%", `EEVDF 受干擾：${fmt(g("single", "eevdf").t)} → ${fmt(g("interference", "eevdf").t)} tok/s，GPU 使用率 68% → ${Math.round(g("interference", "eevdf").gpu_util)}%，ITL P99 ${g("interference", "eevdf").itl99.toFixed(1)} ms`, BAD, { bigSize: 36, lh: 1.0 });
  stat(s, 8.8, 3.45, 3.95, "+39%", `干擾＋多請求：scx_llm ${fmt(g("interference_multi", "scx_llm").t)} vs EEVDF ${fmt(g("interference_multi", "eevdf").t)} tok/s`, GOOD, { bigSize: 36, lh: 0.8 });
  text(s, `一條 CPU 執行緒餵 GPU：優先權讓它恢復全速，背景仍有 ${g("interference", "scx_llm").bg_cpus.toFixed(1)}／7 個 CPU，幾乎沒有代價。`, 8.8, 5.25, 3.95, 1.5, { fontSize: 14, bold: true });
  s.addNotes("GPU offload 時只有一條 CPU 執行緒在驅動 GPU，等待模式無關。干擾仍然讓 EEVDF 掉 23%，GPU 使用率也下降，這正是提案引用的 Meta 案例描述的現象：CPU 延遲讓工作沒辦法及時送進 GPU。優先權排程把吞吐量完全恢復，而背景還有 6.6 個 CPU，所以幾乎是免費的。gang aging 在這裡有害。");
}

// ================================================================ 27 驗證
{
  const s = base();
  title(s, "跨機器驗證與再現性");
  table(s, [
    ["排程器（干擾）", "i9-14900K（exp2，睡眠型）", "Ryzen 7 7700（隊友，自旋型）"],
    ["eevdf", "2.4", "1.1"], ["eevdf_nice", "2.7（exp1）", "73.2"], ["scx_prio", "79.0", "83.1"], ["scx_llm", "103.7", "83.2"],
    ["EEVDF ITL P99", "690 ms", "2,185 ms"],
  ], MX, 1.45, 6.3, [2.1, 2.1, 2.1], { fontSize: 13, rowH: 0.45 });
  text(s, "隊友的機器上 nice 有效、scx_llm ≈ scx_prio——正好是自旋型 regime。我們設定 GOMP_SPINCOUNT=300000 後在同一台機器上重現（exp4：EEVDF 0.5 tok/s、ITL P99 2.3 s；-L 與 scx_llm 相同）。差異來自等待模式，不是 CPU 廠牌。", MX, 4.35, 6.3, 2.4, { fontSize: 14 });
  image(s, "f14_repro", 7.3, 1.4, 5.4, 4.9);
  src(s, "右：同一格在不同日期的兩輪實驗（36 格，|Δ| 中位數 0.6%；最大 11% 出現在只有 5–6 tok/s 的格子）；灰帶 ±5%");
  s.addNotes("左邊是當初矛盾的兩份資料，已經用等待模式解釋。右邊是再現性：exp7 對 exp9、exp5 對 exp7 相同設定的 36 格，差異中位數 0.6%。所以 exp7 的 gang 和 bg_lag 結果可以和 exp9 放在同一張表。唯一不穩定的設定是 EEVDF nice −10，它在自旋型下是雙峰分布。");
}

section("03", "討論與結論", "哪個機制在哪裡有效、scx_llm 與 SCHED_RR 的比較、研究限制", "最後是討論。");

// ================================================================ 29 機制矩陣
{
  const s = base();
  title(s, "討論：哪個機制在什麼條件下有效");
  table(s, [
    ["機制", "睡眠型 worker", "自旋型 worker", "GPU offload", "證據"],
    ["優先權＋立即搶占", "✓ 20–50 倍", "✓ 150–300 倍", "✓ +31–39%", "exp1–exp9"],
    ["提高權重（nice、cpu.weight）", "—（= EEVDF）", "✓ 但不穩定", "✓ 不穩定", "exp2、exp4、exp9"],
    ["Soft locality（就地搶占）", "✓ +32–41%", "—", "—", "exp2 消融、exp4"],
    ["逐任務 aging（bg_lag）", "—（不會觸發）", "✗ −60%（會觸發）", "—", "exp3–exp5、exp7"],
    ["Gang aging", "✗ −17%", "✓ 比逐任務 aging +72–84%", "✗ −14%", "exp5–exp8"],
    ["SMT spread（-R）", "—／有負載時 ✗ −9%", "✓ +23%（無負載）", "不適用", "exp7、exp8"],
    ["Sticky 喚醒（-S）", "✓ +3–6%（SMT）", "✗ −3～−4%（SMT）", "不適用", "exp4"],
    ["sched_ext 本身（scx_fifo）", "✗ −4～−17%", "—（無負載）；有負載 collapse", "—", "exp1、exp9"],
  ], MX, 1.35, 12.13, [3.3, 2.3, 2.95, 1.6, 1.98], { fontSize: 13, rowH: 0.5 });
  text(s, "共同點：有效的機制都在保護「整組 worker」——立即搶占、在原 CPU 就地搶占、整組一起讓出 CPU、一個實體核心只放一個 worker。", MX, 6.05, 12.13, 0.8, { fontSize: 15, bold: true, color: ACCENT });
  s.addNotes("這張表是整個研究的總結：每個機制在什麼條件下有效。唯一在所有條件下都必要的是優先權加立即搶占。其他機制都和等待模式有關。共同點是保護整組 worker，這呼應 barrier 的特性。");
}

// ================================================================ 30 vs RR
{
  const s = base();
  title(s, "scx_llm vs 一行 chrt -r 50（SCHED_RR）", "SCHED_RR 是我們找到最強的基準：睡眠型 worker 下每個干擾格都比 scx_llm 快 6–19%");
  card(s, MX, 1.6, 5.95, 5.15, "SCHED_RR 的優勢", [
    "一行指令，不需要寫排程器",
    "沒有 sched_ext 喚醒路徑成本",
    "沒有 aging 的代價",
    "若唯一目標是單一模型、睡眠型 worker 的吞吐量 → SCHED_RR 就夠了",
  ], { bodySize: 15, fill: "FDEBDD", icon: "RR", iconColor: "F47230" });
  card(s, MX + 6.2, 1.6, 5.93, 5.15, "專屬政策才做得到的", [
    { b: "延遲節奏：", t: "自旋型下 RR 以 100 ms 爆發（ITL P99 99.9 ms），scx_prio／scx_llm 為 18–24 ms" },
    { b: "背景飢餓控制：", t: "RR 只留給背景 0.4–0.6 個 CPU，且只有系統層級的 RT throttling；scx_llm 有 bg_lag 與 gang 時間窗可選 Pareto 前緣上的點" },
    { b: "SMT 擺放：", t: "RR 把自旋 worker 疊在兄弟執行緒（1.9），比 EEVDF 慢 25%；-R 把它們分開" },
    { b: "安全性：", t: "失控的 RT 程序可能卡住系統；sched_ext 出錯會自動卸載" },
  ], { bodySize: 14, fill: "E6F0FC", icon: "scx", iconColor: ACCENT });
  s.addNotes("這頁誠實比較。SCHED_RR 在睡眠型 worker 的吞吐量上贏過 scx_llm，因為它沒有 sched_ext 的喚醒成本也沒有 aging。專屬政策的價值在 SCHED_RR 做不到的四件事：穩定的 token 節奏、可調的背景飢餓控制、SMT 擺放，以及安全性。");
}

// ================================================================ 31 限制
{
  const s = base();
  title(s, "研究限制（threats to validity）");
  const t = [
    ["一台機器、一個模型", "主要數字來自 i9-14900K＋0.5B 模型；大模型會改變運算與同步的比例。Ryzen 結果支持 regime 解釋，不支持絕對數字。"],
    ["人工背景負載", "stress-ng 從不睡眠；編譯負載排序相同，但沒有測真實的混合負載，背景「進度」以 CPU 份額衡量，不是完成的工作量。"],
    ["樣本數", "每格 3 次；TTFT 與端到端 P99 只來自每次 20 個（collapse 格 5 個）請求，ITL P99 約 1,200 個間隔。吞吐量範圍窄（多數 < 3%），排序可靠。"],
    ["CPU 數改變", "exp4 之後一顆 P-core 因不穩定下線：exp5–exp9 用 7 個 CPU，不能和 exp1–exp4 直接比較。"],
    ["未解釋的成本", "睡眠型下 sched_ext 的每次喚醒成本、有負載時 SCX_OPS_ENQ_LAST 的成本：量到了，但沒有在指令層級解釋。"],
  ];
  t.forEach((c, i) => {
    const col = i % 3, row = Math.floor(i / 3);
    const w = row === 0 ? 3.9 : 5.95, x = row === 0 ? MX + col * 4.115 : MX + col * 6.18, y = row === 0 ? 1.4 : 4.2;
    card(s, x, y, w, 2.55, c[0], c[1], { bodySize: 14.5, icon: String(i + 1), iconColor: "8C8C8C" });
  });
  s.addNotes("五個主要限制。最需要注意的是只有一台機器和一個小模型，以及背景負載是人工的 stress-ng。樣本數方面，吞吐量的排序可靠，但尾端延遲的小差異不要過度解讀。");
}

// ================================================================ 32 結論
{
  const s = base({ dark: true });
  s.addText("結論", { x: MX, y: 0.5, w: 6, h: 0.8, fontFace: FONT, fontSize: 34, bold: true, color: WHITE, margin: 0 });
  const items = [
    ["本地 LLM 推論是 barrier 同步的團隊工作負載", "有競爭時 CPU 排程決定一切（差 1–2 個數量級），沒競爭時幾乎無關。"],
    ["優先權＋立即搶占是不可或缺的機制", "其餘機制取決於 worker 睡眠或自旋——由 libgomp 依 CPU 型號暗中決定。"],
    ["scx_llm 的三個政策貢獻", "睡眠型：就地搶占 +32–41%；自旋型：gang aging +72–84%、SMT spread +23%。"],
    ["專屬政策的價值在延遲節奏、飢餓控制與擺放", "單純吞吐量上，一行 SCHED_RR 仍有競爭力。"],
  ];
  items.forEach((it, i) => {
    const y = 1.55 + i * 1.08;
    s.addShape(pres.shapes.OVAL, { x: MX, y: y + 0.08, w: 0.45, h: 0.45, fill: { color: ACCENT }, line: { color: ACCENT } });
    s.addText(String(i + 1), { x: MX, y: y + 0.08, w: 0.45, h: 0.45, fontFace: FONT, fontSize: 15, bold: true, color: WHITE, align: "center", valign: "middle", margin: 0 });
    s.addText(it[0], { x: MX + 0.7, y, w: 11.3, h: 0.45, fontFace: FONT, fontSize: 18, bold: true, color: WHITE, margin: 0, valign: "middle" });
    s.addText(it[1], { x: MX + 0.7, y: y + 0.46, w: 11.3, h: 0.45, fontFace: FONT, fontSize: 14, color: "C9D6EA", margin: 0, valign: "top" });
  });
  s.addText("未來工作", { x: MX, y: 5.95, w: 3, h: 0.4, fontFace: FONT, fontSize: 16, bold: true, color: ACCENT, margin: 0 });
  s.addText("① 執行期以自願 context switch 率偵測等待模式，自動切換 locality／gang／spread　② 去除睡眠型下 sched_ext 喚醒路徑成本　③ 更大模型、CPU-GPU 混合推論與真實背景服務", { x: MX, y: 6.35, w: 12.1, h: 0.7, fontFace: FONT, fontSize: 13, color: WHITE, margin: 0, valign: "top" });
  s.addNotes("總結四點，以及三個直接的延伸：自動偵測等待模式並切換機制、解決喚醒路徑成本、擴大到更大的模型和真實的背景負載。");
}

// ================================================================ 33–34 附錄
function appendix(mode, label) {
  const s = base();
  title(s, `附錄：exp9 完整數據（${label.split("，")[0]}）`, `${label.split("，")[1]}；7 P-core；tok/s 為中位數（最小–最大）；ITL／TTFT 單位 ms；背景 = 背景負載的 CPU`);
  const rows = [["情境", "排程器", "tok/s", "ITL P50", "ITL P99", "TTFT P99", "背景", "遷移／s"]];
  const scn = { single: "單一請求", multi: "多請求", interference: "干擾＋單一", interference_multi: "干擾＋多請求" };
  ["single", "multi", "interference", "interference_multi"].forEach((sc) => {
    ["eevdf", "eevdf_nice", "eevdf_rt", "scx_fifo", "scx_prio", "scx_llm"].forEach((k, j) => {
      const c = x9(mode, sc, k);
      rows.push([j === 0 ? scn[sc] : "", NAME[k], `${fmt(c.t)} (${fmt(c.lo)}–${fmt(c.hi)})`, fmt(c.itl50), fmt(c.itl99), fmt(c.ttft99), c.bg_cpus.toFixed(2), fmt(c.mig_s)]);
    });
  });
  table(s, rows, MX, 1.4, 12.13, [1.8, 1.9, 2.4, 1.1, 1.2, 1.3, 1.0, 1.43], { fontSize: 9.5, rowH: 0.218 });
  src(s, "eevdf 與 scx_fifo 的干擾格每次重複只跑 5（單一）／12（多請求）個請求");
  s.addNotes(`附錄：exp9 ${label} 的完整數據，供問答時查詢。`);
}
appendix("spin1", "睡眠型 worker，GOMP_SPINCOUNT=1");
appendix("spin300000", "自旋型 worker，GOMP_SPINCOUNT=300000");

// ================================================================ 謝謝
{
  const s = base({ dark: true, noNum: true });
  workers(s, MX, 2.2, 0.45, 0.16, -1, ACCENT, ACCENT);
  s.addText("謝謝聆聽　Q & A", { x: MX, y: 3.0, w: 12, h: 1.2, fontFace: FONT, fontSize: 44, bold: true, color: WHITE, margin: 0 });
  s.addText("程式碼：scheds/（scx_llm）、bench/（量測工具）、run_exp4.sh … run_exp9.sh\n報告與圖表產生：report/（extract_results.py → prep_data.py → make_figures.py → build_report.py／build_slides.js）",
    { x: MX, y: 4.5, w: 12, h: 1.0, fontFace: FONT, fontSize: 14, color: "C9D6EA", margin: 0, valign: "top" });
  s.addNotes("謝謝。附錄有 exp9 的完整數據表可以回答細節問題。");
}

pres.writeFile({ fileName: OUT }).then((f) => console.log("wrote", f, NUM, "slides"));
