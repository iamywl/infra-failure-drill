// 발표 자료 생성기. docs/paper.md(감사와 수정, 재측정을 반영한 판)의 내용을 슬라이드로 옮긴다.
//
//   NODE_PATH=<pptxgenjs가 설치된 node_modules> node docs/slides/gen_slides.js
//
// - 수치는 docs/reports/ 아래 결과 파일에서 읽는다(load* 함수). 파일이 바뀌면 다시 생성한다.
// - 도해는 논문용 PNG를 줄여 넣지 않고 슬라이드 크기에 맞춰 도형으로 직접 그린다(글자 12pt 이상).
// - 막대 그래프도 도형으로 그린다. 값은 막대 옆에 숫자로 적는다.
// - 글자가 상자를 넘치는지는 txt()가 대략 계산해 넘치면 문제 목록을 내고 멈춘다. 만든 뒤에는 반드시 그려서 본다:
//     deckcraft-cli render deliverables/infra-failure-drill-slides.pptx --all <폴더>
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "../..");
const REPORTS = path.join(ROOT, "docs/reports");
const FIG = path.join(ROOT, "docs/figures");
const OUT = process.env.TI_OUT || path.join(__dirname, "..", "..", "deliverables", "infra-failure-drill-slides.pptx");
const readJson = (p) => JSON.parse(fs.readFileSync(path.join(REPORTS, p), "utf8"));
const readLines = (p) => fs.readFileSync(path.join(REPORTS, p), "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));

// ── 결과 파일에서 읽는 값 ─────────────────────────────────────────────
function loadChaos() {
  const dir = path.join(REPORTS, "chaos");
  const runs = fs.readdirSync(dir).filter((d) => d.endsWith("-disk-loss") && fs.existsSync(path.join(dir, d, "result.json")))
    .sort().map((d) => ({ id: d, ...readJson(`chaos/${d}/result.json`) }));
  // 조건이 붙지 않은 실행만 범위에 넣는다. 보관 주기는 summary.md가 쓰는 것과 같은 필드를 읽는다.
  const timeoutOf = (r) => r.archive_timeout || (r.settings && r.settings.archive_timeout) || "";
  const cond = (r) => r.condition || "";
  const clean = runs.filter((r) => !cond(r));
  const s60 = clean.filter((r) => timeoutOf(r) === "1min");
  const s10 = clean.filter((r) => timeoutOf(r) === "10s");
  const broken = runs.find((r) => cond(r).startsWith("수정 전, DB 재시작"));
  if (s60.length !== 4 || s10.length !== 6 || !broken) throw new Error(`chaos 실행 분류가 예상과 다르다: 60초 ${s60.length}, 10초 ${s10.length}`);
  return { s60, s10, broken };
}
function loadRestore() {
  const dir = path.join(REPORTS, "restore-verify");
  const t0 = fs.readdirSync(dir).filter((f) => /^\d{8}-\d{6}\.json$/.test(f)).map((f) => readJson(`restore-verify/${f}`))
    .filter((r) => !r.injected_fault);
  const c = t0.map((r) => Number(r.reference.count));
  const t = t0.map((r) => Number(r.timings_seconds.restore_start_to_writable));
  return { n: t.length, min: Math.min(...t), max: Math.max(...t), cmin: Math.min(...c), cmax: Math.max(...c), small: c.filter((x) => x < 10).length };
}
function loadAlerts() {
  const comp = readJson("alerts/comparison.json");
  const names = ["app-down", "db-down", "osd-down", "s3-block", "verify-fail"];
  const before = names.map((n) => comp.scenarios[n].before.firing_notifications);
  const after = names.map((n) => comp.scenarios[n].after.firing_notifications);
  const all = Object.values(comp.scenarios);
  const sum = (k) => all.reduce((a, s) => a + s[k].firing_notifications, 0);
  const missed = all.reduce((a, s) => a + s.after.cause_missed.length + s.before.cause_missed.length, 0);
  const base = readJson("alerts/20261201-120034-baseline/result.json");
  const expected = base.scenarios.reduce((a, s) => a + Object.keys(s.expected_alert_latency_seconds).length, 0);
  const wal = base.scenarios.find((s) => s.scenario === "s3-block").expected_alert_latency_seconds.WalArchiveStuck;
  return { names, before, after, totalBefore: sum("before"), totalAfter: sum("after"), missed, expected, baseMissed: base.missed_total, wal };
}
function loadPatch() {
  const dir = path.join(REPORTS, "patch");
  return fs.readdirSync(dir).filter((d) => fs.existsSync(path.join(dir, d, "result.json"))).sort()
    .map((d) => {
      const r = readJson(`patch/${d}/result.json`);
      const real = Object.values(r.servers).some((s) => s.packages_changed);
      return { id: d, mode: r.mode, total: r.requests_total, failed: r.requests_failed, real };
    });
}
function loadDrift() {
  const d = readJson("drift/drill-20261201-140921.json");
  const hostsFound = d.first_check.found.filter((h) => h.changed.length + h.failed.length > 0).length;
  return { injected: d.injected.length, hostsFound, stillThere: d.after_make_config.extra_firewall_rule_still_present };
}
function loadDelete() {
  const d = "chaos/20261201-102059-accidental-delete";
  const present = new Set(fs.readFileSync(path.join(REPORTS, d, "present-items.txt"), "utf8").split(/\s+/).filter(Boolean));
  return readLines(`${d}/loadgen.jsonl`).filter((r) => r.ok && !present.has(r.item)).length;
}

const chaos = loadChaos(), restore = loadRestore(), alerts = loadAlerts(), patch = loadPatch(), drift = loadDrift(), deleteLost = loadDelete();
const rpo = (rs) => rs.map((r) => r.measured_rpo_seconds);
const range = (v) => `${Math.min(...v).toFixed(1)}~${Math.max(...v).toFixed(1)}`;
const rolling = patch.filter((p) => p.mode === "rolling");
const naiveReplay = patch.find((p) => p.mode === "naive" && !p.real);
// 12/2부터 부하 생성기가 정해진 시각에 보낸다. 그 전의 실행은 장애 중 실패 수가 적게 잡혔다.
const realRolling = patch.find((p) => p.mode === "rolling" && p.real);
const naiveNew = patch.find((p) => p.mode === "naive" && !p.real && p.id >= "20261202");
if (rolling.some((p) => p.failed !== 0) || !naiveReplay || !realRolling || !naiveNew) throw new Error("패치 훈련 결과가 예상과 다르다");
// 12/2에 고친 것의 확인 결과
const alertRun = (label) => {
  const d = fs.readdirSync(path.join(REPORTS, "alerts")).filter((x) => x.endsWith("-" + label)).sort().pop();
  const r = readJson(`alerts/${d}/result.json`).scenarios[0];
  const firing = readLines(`alerts/${d}/notifications.jsonl`).filter((n) => n.status === "firing").length;
  return { latency: r.expected_alert_latency_seconds.PostgresDown, firing };
};
const vmBefore = alertRun("dbvm-before"), vmAfter = alertRun("dbvm-after-2");
if (vmBefore.latency !== null || vmAfter.latency === null) throw new Error("DB 서버 정지 훈련 결과가 예상과 다르다");
const del2 = readJson("chaos/20261202-021248-accidental-delete/result.json");
if (drift.injected !== 6 || drift.hostsFound !== 5) throw new Error("드리프트 훈련 결과가 예상과 다르다");
const num = (n) => n.toLocaleString("en-US");

// ── 덱 설정 ───────────────────────────────────────────────────────────
const THEME = {
  name: "TI Ops",
  headFontFace: process.env.TI_FONT || "Malgun Gothic",
  bodyFontFace: process.env.TI_FONT || "Malgun Gothic",
  colors: { dk1: "111827", lt1: "FFFFFF", dk2: "374151", lt2: "F1F3F5", accent1: "D9480F", accent2: "0F766E",
            accent3: "6B7280", accent4: "9CA3AF", accent5: "FDE8DC", accent6: "D5EFEA", hlink: "0F766E", folHlink: "6B7280" },
};
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "설정했다와 동작한다 사이";
const C = pres.SchemeColor;
const W = 13.33, M = 0.6, CW = W - 2 * M;
const Y0 = 1.5, YB = 6.8; // 본문 영역의 위와 아래. 아래로는 바닥글이 있다.

pres.defineSlideMaster({
  title: "DARK", background: { color: THEME.colors.lt1 }, // 이름만 DARK다. 바탕은 모든 장이 흰색이다(사용자 지시)
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 2.2, w: CW, h: 1.3, fontSize: 44, bold: true, color: C.text1, align: "left", valign: "top", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: M, y: 3.7, w: CW, h: 2.0, fontSize: 20, color: C.text2, align: "left", valign: "top", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT", background: { color: THEME.colors.lt1 }, margin: [0.5, M, 0.6, M],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.4, w: CW, h: 0.9, fontSize: 28, bold: true, color: C.text1, align: "left", valign: "middle", margin: 0 }, text: "" } },
    { text: { text: "Infra Failure Drill · 2026-12-02", options: { x: M, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: C.accent3, margin: 0 } } },
  ],
  slideNumber: { x: W - M - 0.6, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: THEME.colors.accent3, align: "right" },
});
pres.defineSlideMaster({
  title: "DARK_CONTENT", background: { color: THEME.colors.lt1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.4, w: CW, h: 0.9, fontSize: 28, bold: true, color: C.text1, align: "left", valign: "middle", margin: 0 }, text: "" } },
  ],
});

// ── 도우미 ────────────────────────────────────────────────────────────
// 글자 폭을 대략 잰다(한글 1em, 공백 0.3em, 영문·숫자 0.55em 안팎). 줄 수와 필요한 높이를 돌려준다.
// 추정이 조금 틀려도 보이는 모양이 흔들리지 않게, 상자 안의 글은 모두 세로 가운데에 둔다.
const em = (pt) => pt / 72;
const chW = (ch) => (/[ᄀ-ᇿ　-鿿가-힯＀-￯①-⑳]/.test(ch) ? 1 : ch === " " ? 0.3 : /[A-Z0-9→≠~]/.test(ch) ? 0.63 : 0.53);
function lineCount(text, w, pt) {
  const lw = (t) => [...t].reduce((a, ch) => a + chW(ch), 0) * em(pt);
  return String(text).split("\n").reduce((a, l) => a + Math.max(1, Math.ceil(lw(l) / (w * 0.95))), 0);
}
const need = (text, w, pt) => lineCount(text, w, pt) * em(pt) * 1.3;
let seq = 0, cur = null, curDark = false, curTitle = "";
const problems = [];
const fail = (m) => problems.push(`[${curTitle}] ${m}`);
function guard(y, h, what) {
  if (!curDark && y + h > YB + 0.01) fail(`바닥글과 겹친다(${what}): ${(y + h).toFixed(2)} > ${YB}`);
  if (y < 0 || h <= 0) throw new Error(`자리가 잘못됐다(${what})`);
}
function txt(text, o) {
  const opt = { isTextBox: true, margin: 0, valign: "top", align: "left", fontSize: 14, color: C.text2, objectName: `text-${++seq}`, ...o };
  if (opt.fontSize < 12) throw new Error(`글자가 너무 작다: ${opt.fontSize}pt "${String(text).slice(0, 20)}"`);
  const n = need(text, opt.w, opt.fontSize);
  if (n > opt.h + 0.03) fail(`글자가 넘친다: ${n.toFixed(2)}in > ${opt.h.toFixed(2)}in · "${String(text).slice(0, 30)}"`);
  guard(opt.y, opt.h, String(text).slice(0, 20));
  cur.addText(text, opt);
}
// 큰 숫자와 작은 단위를 한 줄에 놓는다. 단위는 굵기가 달라 보여도 어색하지 않게 작게 쓴다.
function big(x, y, w, h, value, unit, o = {}) {
  const pt = o.pt || 36;
  guard(y, h, value);
  cur.addText([{ text: value, options: { fontSize: pt, bold: true, color: o.color || C.text1 } },
               ...(unit ? [{ text: " " + unit, options: { fontSize: Math.round(pt * 0.5), bold: true, color: o.color || C.text1 } }] : [])],
    { isTextBox: true, x, y, w, h, margin: 0, valign: "middle", align: "left", objectName: `big-${++seq}` });
}
function box(x, y, w, h, color, o = {}) {
  guard(y, h, "상자");
  cur.addShape(pres.ShapeType.roundRect, { x, y, w, h, rectRadius: 0.07, fill: { color: color || C.background2 },
    line: o.line ? { color: o.line, width: o.lineW || 1.25, dashType: o.dash ? "dash" : "solid" } : { type: "none" }, objectName: `card-${++seq}` });
}
// 순번 표시는 진회색, 통과는 청록, 문제는 주황으로 쓴다.
function badge(x, y, n, color, d = 0.42) {
  cur.addShape(pres.ShapeType.ellipse, { x, y, w: d, h: d, fill: { color: color || C.text2 }, line: { type: "none" }, objectName: `badge-${++seq}` });
  cur.addText(String(n), { isTextBox: true, x, y, w: d, h: d, margin: 0, align: "center", valign: "middle", fontSize: 13, bold: true, color: C.background1, objectName: `badge-text-${seq}` });
}
// 도해의 상자: 제목과 설명을 한 글상자에 넣어 상자 한가운데에 둔다.
function node(x, y, w, h, title, sub, o = {}) {
  box(x, y, w, h, o.fill || C.background1, { line: o.line || THEME.colors.dk2, lineW: o.lineW || 1.25, dash: o.dash });
  const tp = o.titlePt || 15, sp = o.subPt || 12;
  if (sp < 12 || tp < 12) throw new Error("도해 글자가 너무 작다");
  const th = need(title, w - 0.2, tp), sh = sub ? need(sub, w - 0.2, sp) : 0;
  if (th + sh > h - 0.06) fail(`도해 상자에 글자가 넘친다: "${title}" ${(th + sh).toFixed(2)} > ${h}`);
  const runs = [{ text: title, options: { fontSize: tp, bold: true, color: o.color || C.text1, breakLine: !!sub } }];
  if (sub) runs.push({ text: sub, options: { fontSize: sp, color: o.subColor || C.text2 } });
  cur.addText(runs, { isTextBox: true, x: x + 0.1, y, w: w - 0.2, h, margin: 0, align: o.align || "center", valign: "middle", objectName: `node-${++seq}` });
}
// 가로 또는 세로 화살표. 이름표는 선 위(가로)나 오른쪽(세로)에 둔다.
function arrow(x1, y1, x2, y2, label, o = {}) {
  const horiz = Math.abs(y2 - y1) < 0.001;
  if (!horiz && Math.abs(x2 - x1) > 0.001) throw new Error("화살표는 가로나 세로만 그린다");
  cur.addShape(pres.ShapeType.line, { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1),
    flipH: x2 < x1, flipV: y2 < y1, line: { color: o.color || THEME.colors.dk2, width: o.width || 1.5, endArrowType: "triangle", dashType: o.dash ? "dash" : "solid" }, objectName: `arrow-${++seq}` });
  if (label) {
    if (horiz) txt(label, { x: Math.min(x1, x2), y: y1 - 0.3, w: Math.abs(x2 - x1), h: 0.26, fontSize: 12, align: "center", color: C.accent3 });
    else txt(label, { x: x1 + 0.12, y: (y1 + y2) / 2 - 0.13, w: o.labelW || 2.2, h: 0.26, fontSize: 12, color: C.accent3 });
  }
}
// 제목과 본문이 있는 카드. 높이를 주지 않으면 글에 맞춘다. 쓴 높이를 돌려준다.
function card(x, y, w, title, bodyText, o = {}) {
  const tp = o.titlePt || 16, bp = o.bodyPt || 14, pad = 0.2;
  const th = title ? need(title, w - 2 * pad, tp) : 0, bh = bodyText ? need(bodyText, w - 2 * pad, bp) : 0;
  const nat = pad + th + (title && bodyText ? 0.08 : 0) + bh + pad;
  const h = o.h || nat;
  if (nat > h + 0.05) fail(`카드에 글자가 넘친다: "${String(title || bodyText).slice(0, 20)}" ${nat.toFixed(2)} > ${h}`);
  box(x, y, w, h, o.fill || C.background2);
  const runs = [];
  if (title) runs.push({ text: title, options: { fontSize: tp, bold: true, color: o.titleColor || C.text1, breakLine: !!bodyText } });
  if (bodyText) runs.push({ text: bodyText, options: { fontSize: bp, color: o.bodyColor || C.text2 } });
  cur.addText(runs, { isTextBox: true, x: x + pad, y, w: w - 2 * pad, h, margin: 0, align: "left", valign: "middle", objectName: `cardtext-${++seq}` });
  return h;
}
// 남는 높이를 줄마다 고르게 나눈다. 한 줄에 더해 줄 높이를 돌려준다.
// 가장 키 큰 줄이 고른 높이 안에 들어가면 모든 줄을 같은 높이로 맞춘다. 줄마다의 높이를 돌려준다.
function spread(nat, avail, gap, cap, what) {
  const n = nat.length, sum = nat.reduce((a, b) => a + b, 0) + gap * (n - 1);
  if (sum > avail + 0.01) fail(`${what}이(가) 자리를 넘는다: ${sum.toFixed(2)} > ${avail.toFixed(2)}`);
  const even = (avail - gap * (n - 1)) / n;
  if (Math.max(...nat) <= even + 0.001) return nat.map(() => Math.min(even, cap));
  const extra = Math.max(0, (avail - sum) / n);
  return nat.map((h) => h + extra);
}
// 이름표와 내용이 나란한 줄(배경·문제·해결·결과). o.h를 주면 그 높이에 고르게 채운다.
const TONE = { 문제: [C.accent5, C.accent1], 현상: [C.accent5, C.accent1], 결과: [C.accent6, C.accent2] };
function rows(x, y, w, items, o = {}) {
  const pt = o.pt || 14, gap = 0.12, lw = 0.9;
  const nat = items.map(([, t]) => Math.max(0.6, need(t, w - lw - 0.4, pt) + 0.3));
  const hs = o.h ? spread(nat, o.h, gap, 1.6, "줄 상자") : nat;
  let yy = y;
  items.forEach(([label, t], i) => {
    const h = hs[i];
    const [bg, fg] = TONE[label] || [C.background2, C.accent3];
    box(x, yy, w, h, bg);
    txt(label, { x: x + 0.2, y: yy, w: lw, h, fontSize: pt, bold: true, color: fg, valign: "middle" });
    txt(t, { x: x + 0.2 + lw, y: yy, w: w - lw - 0.4, h, fontSize: pt, color: C.text1, valign: "middle" });
    yy += h + gap;
  });
  return yy - gap - y;
}
// 가로 막대 그래프(도형). items: [{label, value, color, text, gap(앞에 띄울 간격), inside(값을 막대 안에)}]
function bars(x, y, w, items, o = {}) {
  const lw = o.labelW || 2.6, rh = o.rowH || 0.42, vw = o.valueW || 1.6, max = o.max || Math.max(...items.map((i) => i.value));
  const bw = w - lw - vw - 0.1, pt = o.pt || 13;
  if (o.title) txt(o.title, { x, y, w, h: 0.3, fontSize: 14, bold: true, color: C.text1 });
  const y0 = y + (o.title ? 0.45 : 0);
  let yy = y0;
  items.forEach((it) => {
    yy += it.gap || 0;
    txt(it.label, { x, y: yy, w: lw - 0.15, h: rh, fontSize: pt, align: "right", valign: "middle", color: C.text1 });
    const len = Math.max(0.03, (it.value / max) * bw);
    guard(yy, rh, "막대");
    cur.addShape(pres.ShapeType.rect, { x: x + lw, y: yy + rh * 0.18, w: len, h: rh * 0.64, fill: { color: it.color || C.accent3 }, line: { type: "none" }, objectName: `bar-${++seq}` });
    if (it.inside) txt(it.text, { x: x + lw + 0.1, y: yy, w: len - 0.2, h: rh, fontSize: pt, bold: true, align: "right", valign: "middle", color: C.background1 });
    else txt(it.text, { x: x + lw + len + 0.1, y: yy, w: vw + bw - len, h: rh, fontSize: pt, bold: true, valign: "middle", color: C.text1 });
    yy += rh;
  });
  cur.addShape(pres.ShapeType.line, { x: x + lw, y: y0, w: 0, h: yy - y0, line: { color: THEME.colors.dk2, width: 1 }, objectName: `axis-${++seq}` });
  return yy - y;
}
// 열이 있는 표(도형과 글자). 남는 높이는 줄마다 고르게 나눈다.
function table(x, y, w, cols, data, o = {}) {
  const pt = o.pt || 14, widths = cols.map((c) => c.w * w), pad = 0.16, gap = 0.08, head = 0.38;
  let xx = x;
  cols.forEach((c, i) => { txt(c.title, { x: xx + pad, y, w: widths[i] - 2 * pad, h: 0.28, fontSize: 13, bold: true, color: C.accent3 }); xx += widths[i]; });
  const nat = data.map((r) => Math.max(0.56, Math.max(...r.map((t, i) => need(t, widths[i] - 2 * pad, i === 0 ? pt + 1 : pt))) + 0.24));
  const hs = spread(nat, (o.h || YB - y) - head, gap, o.maxH || 1.3, "표");
  let yy = y + head;
  data.forEach((r, k) => {
    const h = hs[k];
    box(x, yy, w, h, k % 2 === 0 ? C.background2 : C.background1, k % 2 === 0 ? {} : { line: "E5E7EB", lineW: 0.75 });
    xx = x;
    r.forEach((t, i) => { txt(t, { x: xx + pad, y: yy, w: widths[i] - 2 * pad, h, fontSize: i === 0 ? pt + 1 : pt, bold: i === 0, valign: "middle", color: i === 0 ? C.text1 : C.text2 }); xx += widths[i]; });
    yy += h + gap;
  });
  return yy - gap - y;
}
let section = "";
function content(title, notes) {
  cur = pres.addSlide({ masterName: "CONTENT", sectionTitle: section }); curDark = false; curTitle = title;
  if (need(title, CW, 28) > 0.6) fail(`제목이 한 줄을 넘는다: ${title}`);
  cur.addText(title, { placeholder: "title" });
  cur.addNotes(notes);
}
function dark(master, title, bodyText, notes) {
  cur = pres.addSlide({ masterName: master, sectionTitle: section }); curDark = true; curTitle = title;
  cur.addText(title, { placeholder: "title" });
  if (bodyText) cur.addText(bodyText, { placeholder: "body" });
  cur.addNotes(notes);
}
// 제목 아래의 용어 풀이 한두 줄. 본문이 시작할 y를 돌려준다.
function lead(t, lines = 1) {
  const h = lines * em(13) * 1.3 + 0.02;
  if (lineCount(t, CW * 1.12, 13) > lines) fail(`용어 풀이가 ${lines}줄을 넘는다: ${t.slice(0, 20)}`);
  cur.addText(t, { isTextBox: true, margin: 0, valign: "top", align: "left", x: M, y: 1.36, w: CW, h, fontSize: 13, color: C.accent3, objectName: `lead-${++seq}` });
  return 1.36 + h + 0.2;
}
// 그 장의 결론 한 문장. 크기와 굵기를 덱 전체에서 같게 둔다.
function takeaway(t, y) {
  txt(t, { x: M, y, w: CW, h: Math.max(0.36, need(t, CW, 18) + 0.02), fontSize: 18, bold: true, color: C.text1 });
}
// 두 칸 비교(왼쪽·오른쪽 상자에 항목을 나열한다)
function twoCols(y, h, cols, o = {}) {
  const cw = (CW - 0.4) / 2, pt = o.pt || 15;
  cols.forEach(([head, bg, fg, items], i) => {
    const x = M + i * (cw + 0.4);
    box(x, y, cw, h, bg);
    txt(head, { x: x + 0.3, y: y + 0.2, w: cw - 0.6, h: 0.4, fontSize: 19, bold: true, color: fg });
    const step = (h - 0.85) / Math.max(...cols.map((c) => c[3].length));
    items.forEach((t, k) => txt(t, { x: x + 0.3, y: y + 0.75 + k * step, w: cw - 0.6, h: step - 0.04, fontSize: pt, valign: "middle", color: C.text1 }));
  });
}

// 화살표 없는 선과 작은 원. 시간 축이 있는 개념도에 쓴다.
function seg(x1, y1, x2, y2, o = {}) {
  cur.addShape(pres.ShapeType.line, { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1),
    line: { color: o.color || THEME.colors.dk2, width: o.width || 1.5, dashType: o.dash ? "dash" : "solid" }, objectName: `seg-${++seq}` });
}
function dotAt(x, y, d, fill, line) {
  cur.addShape(pres.ShapeType.ellipse, { x: x - d / 2, y: y - d / 2, w: d, h: d, fill: { color: fill }, line: { color: line || THEME.colors.dk2, width: 1.5 }, objectName: `dot-${++seq}` });
}
function bar(x, y, w, h, fill, line) {
  guard(y, h, "막대");
  cur.addShape(pres.ShapeType.rect, { x, y, w, h, fill: { color: fill }, line: line === null ? { type: "none" } : { color: line || THEME.colors.dk2, width: 1.25 }, objectName: `bar-${++seq}` });
}
// 질문과 답이 나란한 줄. 질문은 굵게, 답은 명사로 끝낸다.
function qa(y, items, o = {}) {
  const qw = CW * (o.qw || 0.36), gap = 0.1, h = ((o.h || YB - y) - gap * (items.length - 1)) / items.length;
  items.forEach(([q, a], i) => {
    const yy = y + i * (h + gap);
    box(M, yy, CW, h, i % 2 === 0 ? C.background2 : C.background1, i % 2 === 0 ? {} : { line: "E5E7EB", lineW: 0.75 });
    txt(q, { x: M + 0.25, y: yy, w: qw - 0.4, h, fontSize: 16, bold: true, valign: "middle", color: C.text1 });
    txt(a, { x: M + qw, y: yy, w: CW - qw - 0.25, h, fontSize: 15, valign: "middle" });
  });
}

// ══ 1. 개요와 배경 ════════════════════════════════════════════════════
pres.addSection({ title: "개요와 배경" }); section = "개요와 배경";
dark("DARK", "설정했다와 동작한다 사이",
  "가상 서버 6대의 구축·백업·복구·감시·패치를 자동화하고,\n일부러 고장 내서 실제로 되는지 잰 기록\n\n단일 호스트 KVM 가상화 실습 환경 · 2026-12-02",
  "토스뱅크 Infrastructure Operations Engineer 공고를 겨냥한 실습 프로젝트다. 서버 생성(프로비저닝), 백업과 복구 검증, 감시(관측), 보안 설정 강화(하드닝), 무중단 패치를 한 사이클로 자동화하고 장애를 일부러 내서 쟀다. 전체 내용은 docs/paper.md에 있다. 호스트 한 대의 실습 환경이며 실서비스가 아니다.");

content("배경: 구성이 성공으로 끝나도 동작하는지는 모른다",
  "백업이 있다는 것과 복구된다는 것, 알림 규칙이 있다는 것과 장애 때 알림이 온다는 것은 다른 사실이다. 이 차이를 메우는 것이 목표였다. 운영 사이클: 서버를 만들고, 데이터를 지키고, 감시하고, 고쳐 가는 한 바퀴.");
{
  const rh = 1.2, step = 1.38, ty = Y0 + 0.45;
  txt("서로 다른 사실", { x: M, y: Y0, w: 5.9, h: 0.3, fontSize: 14, bold: true, color: C.accent3 });
  [["백업이 있다", "복구된다"], ["알림 규칙이 있다", "알림이 온다"], ["설정 파일이 있다", "적용돼 있다"]].forEach(([a, b], i) => {
    const y = ty + i * step;
    node(M, y, 2.6, rh, a, null, { fill: C.background2, line: "E5E7EB", titlePt: 17 });
    txt("≠", { x: M + 2.6, y, w: 0.7, h: rh, fontSize: 28, bold: true, align: "center", valign: "middle", color: C.accent1 });
    node(M + 3.3, y, 2.6, rh, b, null, { lineW: 2.25, titlePt: 17 });
  });
  const x = 7.0, w = W - M - x;
  txt("세 가지 원칙", { x, y: Y0, w, h: 0.3, fontSize: 14, bold: true, color: C.accent3 });
  [["전부 코드로 만든다", "명령 한 줄(make up)로 전체가 올라오고, 다시 실행해도 바뀌는 것이 없다"],
   ["일부러 고장 낸다", "핵심 주장마다 그것을 깨뜨리는 실험을 만들고 결과를 파일로 남긴다"],
   ["잰 것만 쓴다", "추정은 추정이라고 쓰고, 확인하지 않은 것은 한계에 적는다"]].forEach(([h, d], i) => {
    const y = ty + i * step;
    box(x, y, w, rh);
    badge(x + 0.25, y + (rh - 0.42) / 2, i + 1);
    cur.addText([{ text: h, options: { fontSize: 18, bold: true, color: C.text1, breakLine: true } }, { text: d, options: { fontSize: 13, color: C.text2 } }],
      { isTextBox: true, x: x + 0.9, y, w: w - 1.1, h: rh, margin: 0, valign: "middle", align: "left", objectName: `principle-${++seq}` });
  });
  takeaway("이 차이를 실험으로 메우는 것이 목표다. 만들고, 지키고, 감시하고, 고치는 한 바퀴를 코드로 만들고 고장 내서 쟀다.", Y0 + 4.62);
}

content("운영 사이클: 일곱 영역은 앞 영역이 남긴 것에서 출발한다",
  "docs/paper.md 1장의 그림 2. 일곱 영역을 순서대로 다뤘고, 각 영역은 앞 영역이 남긴 한계에서 출발했다. 알림 개선과 하드닝 사이에는 그런 연결이 없다.");
{
  const y0 = lead("운영 사이클 = 서버를 만들고, 데이터를 지키고, 감시하고, 고쳐 가는 한 바퀴.");
  const nw = 1.5, g = (CW - 7 * nw) / 6, nh = 1.4;
  [["① 프로비저닝", null], ["② 백업", null], ["③ 복구 검증", "장애 주입"], ["④ 관측", null], ["⑤ 알림 개선", null], ["⑥ 하드닝", "드리프트 점검"], ["⑦ 롤링 패치", null]].forEach(([t, sub], i) => {
    const x = M + i * (nw + g);
    node(x, y0, nw, nh, t, sub, { titlePt: 14, subPt: 12 });
    if (i < 6) arrow(x + nw, y0 + nh / 2, x + nw + g, y0 + nh / 2);
  });
  const cy = y0 + nh + 0.75, cw = (CW - 4 * 0.2) / 5, ch = 1.95;
  txt("앞 영역이 뒤 영역에 남긴 것", { x: M, y: cy - 0.36, w: CW, h: 0.3, fontSize: 14, bold: true, color: C.accent3 });
  [["① → ②", "다시 만들 수 없는\nDB 데이터"], ["② → ③", "복원해 본 적 없는\n백업"], ["③ → ④", "사람이 기억해야 할\n사실 3가지"],
   ["④ → ⑤", "장애 하나에\n통지 5건"], ["⑥ → ⑦", "밀린 보안 업데이트"]].forEach(([h, d], i) => {
    card(M + i * (cw + 0.2), cy, cw, h, d, { h: ch, titlePt: 18, bodyPt: 14 });
  });
  takeaway("영역을 따로 만든 것이 아니다. 앞에서 드러난 한계가 다음 영역의 과제가 됐다.", cy + ch + 0.25);
}

// ── 도해 전용 도우미(글은 이름표만 쓴다. 설명은 발표자 노트로 보낸다) ──────────
// 이벤트: 일을 일으키는 계기. 양 끝이 둥근 알약 모양으로 처리(사각형)와 구별한다.
function evt(x, y, w, h, label, sub) {
  guard(y, h, `이벤트 ${label}`);
  cur.addShape(pres.ShapeType.flowChartTerminator, { x, y, w, h, fill: { color: THEME.colors.lt1 },
    line: { color: THEME.colors.dk1, width: 2.5 }, objectName: `event-${++seq}` });
  const runs = [{ text: label, options: { fontSize: 16, bold: true, color: C.text1, breakLine: !!sub } }];
  if (sub) runs.push({ text: sub, options: { fontSize: 13, color: C.text2 } });
  if (need(label, w - 0.5, 16) + (sub ? need(sub, w - 0.5, 13) : 0) > h - 0.06) fail(`이벤트에 글자가 넘친다: ${label}`);
  cur.addText(runs, { isTextBox: true, x: x + 0.25, y, w: w - 0.5, h, margin: 0, align: "center", valign: "middle", objectName: `event-text-${seq}` });
}
// 영역(네트워크, 호스트): 바탕을 칠하지 않은 테두리와 왼쪽 위 이름표.
function zone(x, y, w, h, label, o = {}) {
  guard(y, h, `영역 ${label}`);
  cur.addShape(pres.ShapeType.rect, { x, y, w, h, fill: { type: "none" },
    line: { color: o.color || THEME.colors.dk2, width: o.lineW || 1.5, dashType: o.dash ? "dash" : "solid" }, objectName: `zone-${++seq}` });
  txt(label, { x: x + 0.15, y: y + 0.08, w: w - 0.3, h: 0.32, fontSize: o.pt || 14, bold: true, color: o.labelColor || C.text1 });
}
// 꺾인 연결선: 점들을 잇고 마지막 구간에만 화살촉을 단다(구간은 가로나 세로).
function elbow(pts, o = {}) {
  for (let i = 0; i < pts.length - 2; i++) seg(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], o);
  const [a, b] = pts.slice(-2);
  arrow(a[0], a[1], b[0], b[1], null, o);
}
// 막힌 길: 끊긴 선 끝의 ✕
function blocked(x, y) {
  txt("✕", { x: x - 0.2, y: y - 0.22, w: 0.4, h: 0.44, fontSize: 24, bold: true, align: "center", valign: "middle", color: C.accent1 });
}

content("환경: 서비스망과 격리망",
  "호스트 한 대(i5-8500 6코어, RAM 31GB, Ubuntu 24.04, KVM + libvirt) 안에 네트워크가 두 개다. "
  + "ti-svc 192.168.80.0/24는 NAT 모드로, VM 6대가 여기에 있고 바깥(패키지 저장소 등)으로 나갈 수 있다. "
  + "ti-restore 192.168.81.0/24는 libvirt의 mode=none 네트워크로, 호스트 밖으로 라우팅되지 않아 운영망과 인터넷 어디에도 닿지 않는다. "
  + "DB는 두 곳에 있다. 운영 DB(ti-db-1, 192.168.80.21)는 서비스망에, 복원 DB(ti-restore-*, 192.168.81.10)는 격리망에 있다. 복원 DB는 복구 검증 때만 만들고 끝나면 지운다. "
  + "각 VM의 NIC는 하나씩이다. 두 망을 잇는 길은 없고, 복구 검증이 도는 동안에만 호스트의 SSH 역방향 포트 전달(-R 18080)이 복원 VM의 127.0.0.1:18080을 백업 저장소의 S3 게이트웨이(:8080) 한 곳으로 이어 준다. "
  + "그래서 복원한 DB가 잘못된 설정으로 운영 DB에 접속하거나 운영 백업을 덮어쓸 길이 없다. 굵은 테두리는 다시 만들 수 없는 상태(DB), 점선은 필요할 때만 있는 것이다.");
{
  const fx = 2.0, fy = Y0 - 0.05, fw = W - M - fx, fh = 5.3;
  zone(fx, fy, fw, fh, "호스트 · KVM", { lineW: 2, pt: 14 });
  // 서비스망
  const ax = fx + 0.2, ay = fy + 0.45, aw = fw - 0.4, ah = 2.85;
  zone(ax, ay, aw, ah, "ti-svc · 192.168.80.0/24 · NAT", { color: THEME.colors.dk2 });
  const ry = ay + 0.55, rh = 1.25, hw = 0.58;
  node(M, ry, 1.2, rh, "사용자", null, { titlePt: 15, line: THEME.colors.accent3 });
  arrow(M + 1.2, ry + rh / 2, 2.45, ry + rh / 2);
  node(2.45, ry, 1.75, rh, "ti-lb-1", ".51\nHAProxy", { titlePt: 16, subPt: 13 });
  node(4.7, ry, 1.85, hw, "ti-web-1  .11", null, { titlePt: 15 });
  node(4.7, ry + rh - hw, 1.85, hw, "ti-web-2  .12", null, { titlePt: 15 });
  arrow(4.2, ry + hw / 2, 4.7, ry + hw / 2);
  arrow(4.2, ry + rh - hw / 2, 4.7, ry + rh - hw / 2);
  node(7.05, ry, 1.85, rh, "ti-db-1", ".21\n운영 DB", { titlePt: 16, subPt: 13, lineW: 3 });
  arrow(6.55, ry + hw / 2, 7.05, ry + hw / 2);
  arrow(6.55, ry + rh - hw / 2, 7.05, ry + rh - hw / 2);
  node(9.4, ry, 1.95, rh, "ti-backup-1", ".31\nCeph S3 :8080", { titlePt: 16, subPt: 13 });
  arrow(8.9, ry + rh / 2, 9.4, ry + rh / 2, "백업");
  node(4.7, ry + rh + 0.3, 4.2, 0.6, "ti-obs-1  .41  관측", null, { titlePt: 15 });
  // 격리망
  const by = fy + 3.6, bh = 1.55;
  zone(ax, by, aw, bh, "ti-restore · 192.168.81.0/24 · 격리", { color: THEME.colors.dk2, dash: true });
  const rx = 9.4, rvy = by + 0.45, rvh = 0.95;
  node(rx, rvy, 1.95, rvh, "ti-restore-*", ".81.10  복원 DB", { titlePt: 16, subPt: 13, lineW: 3, dash: true });
  arrow(rx + 0.975, ry + rh, rx + 0.975, rvy, "호스트 SSH 터널", { dash: true, labelW: 1.75 });
  seg(rx, rvy + rvh / 2, 7.65, rvy + rvh / 2, { dash: true, color: THEME.colors.accent1 });
  blocked(7.45, rvy + rvh / 2);
  txt("ti-svc · 인터넷", { x: 4.6, y: rvy + rvh / 2 - 0.16, w: 2.6, h: 0.32, fontSize: 15, bold: true, align: "right", color: C.accent1 });
}

// 흐름 다섯 장. 각 장은 이벤트(알약) → 처리(사각형)의 차례만 그린다.
const EW = 2.15; // 이벤트 폭
content("흐름 ① 만들기",
  "make up 한 줄이 시작이다. 각 단계가 끝나는 것이 다음 단계를 부르는 이벤트다. "
  + "Terraform이 네트워크, 디스크, VM을 만들고, VM이 처음 켜지면 cloud-init이 계정, SSH 키, 고정 IP, 패키지 미러를 넣는다. "
  + "Ansible은 SSH가 열리고 cloud-init이 끝나기를 기다린 뒤(wait_for_connection, cloud-init status --wait) 하드닝과 서비스, 백업, 관측을 구성한다. "
  + "마지막으로 smoke 점검이 서비스, 백업, 관측 상태를 확인한다. 12/2에 빈 상태에서 약 10분 걸렸다(인계 문서).");
{
  const h = 1.3, rw = 2.9, g = (CW - 2 * EW - 2 * rw) / 3, y1 = Y0 + 0.35, y2 = Y0 + 3.2;
  const xs = [M, M + EW + g, M + EW + g + rw + g, M + 2 * EW + 2 * g + rw];
  const row = (y, items) => items.forEach(([kind, t, s], i) => {
    const w = kind === "e" ? EW : rw;
    if (kind === "e") evt(xs[i], y, w, h, t, s); else node(xs[i], y, w, h, t, s, { titlePt: 18, subPt: 14 });
    if (i < 3) arrow(xs[i] + w, y + h / 2, xs[i + 1], y + h / 2);
  });
  row(y1, [["e", "make up"], ["r", "Terraform", "네트워크 · 디스크 · VM"], ["e", "VM 첫 부팅"], ["r", "cloud-init", "계정 · SSH 키 · 고정 IP"]]);
  row(y2, [["e", "cloud-init 끝"], ["r", "Ansible", "하드닝 · 서비스 · 백업 · 관측"], ["e", "구성 끝"], ["r", "smoke 점검", "서비스 · 백업 · 관측"]]);
  const cx = xs[3] + rw / 2, mid = (y1 + h + y2) / 2;
  elbow([[cx, y1 + h], [cx, mid], [M + EW / 2, mid], [M + EW / 2, y2]]);
}

content("흐름 ② 요청",
  "사용자 요청은 로드밸런서(ti-lb-1, HAProxy :80)로 들어와 웹 서버 두 대의 Nginx(:80)로 나뉘고, Nginx는 같은 VM의 Flask 앱(gunicorn, 127.0.0.1:8000)에 넘기며, 앱은 PostgreSQL(ti-db-1 :5432)을 읽고 쓴다. "
  + "HAProxy는 2초마다 웹 서버를 점검한다. 두 번 연속 실패하면 그 서버를 빼고 남은 서버로만 보낸다(fall 2). 두 번 연속 성공하면 다시 넣는다(rise 2). "
  + "롤링 패치는 이 점검을 기다리지 않고 미리 서버를 비운다(흐름과 별개, 7단계).");
{
  const h = 1.15, g = 0.45, rw = (CW - EW - 4 * g) / 4, ys = [Y0 + 0.25, Y0 + 2.05, Y0 + 3.6];
  const col = (k) => M + EW + g + k * (rw + g);
  evt(M, ys[0], EW, h, "HTTP 요청");
  [["HAProxy", ":80"], ["Nginx ×2", ":80"], ["Flask 앱", "gunicorn :8000"], ["PostgreSQL", ":5432"]].forEach(([t, s], k) => {
    node(col(k), ys[0], rw, h, t, s, { titlePt: 18, subPt: 14, lineW: k === 3 ? 3 : 1.25 });
    arrow(k === 0 ? M + EW : col(k - 1) + rw, ys[0] + h / 2, col(k), ys[0] + h / 2);
  });
  evt(M, ys[1], EW, h, "점검 실패", "2초 간격 × 2");
  node(col(0), ys[1], rw, h, "HAProxy", "서버 제외", { titlePt: 18, subPt: 14 });
  node(col(1), ys[1], rw, h, "남은 1대", null, { titlePt: 18 });
  arrow(M + EW, ys[1] + h / 2, col(0), ys[1] + h / 2);
  arrow(col(0) + rw, ys[1] + h / 2, col(1), ys[1] + h / 2);
  evt(M, ys[2], EW, h, "점검 성공", "2초 간격 × 2");
  node(col(0), ys[2], rw, h, "HAProxy", "서버 복귀", { titlePt: 18, subPt: 14 });
  node(col(1), ys[2], rw, h, "2대", null, { titlePt: 18 });
  arrow(M + EW, ys[2] + h / 2, col(0), ys[2] + h / 2);
  arrow(col(0) + rw, ys[2] + h / 2, col(1), ys[2] + h / 2);
}

content("흐름 ③ 백업",
  "백업은 시각이나 데이터 변화가 이벤트다. WAL은 최소 10초마다(archive_timeout) WAL-G wal-push로, DB 전체 백업은 매일 02:00, 변경분은 08·14·20시에 WAL-G backup-push로, "
  + "각 VM의 /etc는 매일 03:00 Restic으로 올라간다. 모두 보내기 전에 암호화하고, ti-backup-1의 Ceph RGW(S3 호환 게이트웨이, :8080)를 거쳐 OSD 3개에 3중 복제로 저장된다. "
  + "매일 04:30에는 복구 검증이 격리 VM을 새로 만들고, SSH 터널로 같은 저장소에서 최신 백업을 내려받아 복원한 뒤 운영 DB와 대조하고 VM을 지운다. "
  + "백업과 검증의 결과는 JSON으로 남아 관측으로 넘어간다(흐름 ④).");
{
  const h = 0.95, gy = 0.28, ys = [0, 1, 2, 3].map((i) => Y0 + 0.2 + i * (h + gy));
  const c1 = M + EW + 0.5, w1 = 2.75, c2 = c1 + w1 + 0.55, w2 = 2.55, c3 = c2 + w2 + 0.55, w3 = W - M - c3;
  [["WAL", "10초마다", "WAL-G", "wal-push"], ["정해진 시각", "02 · 08 · 14 · 20시", "WAL-G", "전체 · 변경분"], ["03:00", null, "Restic", "각 VM /etc"]].forEach(([e, es, t, s], i) => {
    evt(M, ys[i], EW, h, e, es);
    node(c1, ys[i], w1, h, t, s, { titlePt: 17, subPt: 14 });
    arrow(M + EW, ys[i] + h / 2, c1, ys[i] + h / 2);
    arrow(c1 + w1, ys[i] + h / 2, c2, ys[i] + h / 2);
  });
  const gh = ys[2] + h - ys[0];
  node(c2, ys[0], w2, gh, "Ceph RGW", "S3 :8080", { titlePt: 18, subPt: 14 });
  node(c3, ys[1], w3, h, "OSD × 3", "3중 복제", { titlePt: 18, subPt: 14 });
  arrow(c2 + w2, ys[1] + h / 2, c3, ys[1] + h / 2);
  evt(M, ys[3], EW, h, "04:30");
  node(c1, ys[3], w1, h, "복구 검증", "restore-verify", { titlePt: 17, subPt: 14 });
  node(c2, ys[3], w2, h, "ti-restore-*", "복원 · 대조 · 삭제", { titlePt: 17, subPt: 14, dash: true, lineW: 3 });
  arrow(M + EW, ys[3] + h / 2, c1, ys[3] + h / 2);
  arrow(c1 + w1, ys[3] + h / 2, c2, ys[3] + h / 2);
  arrow(c2 + w2 / 2, ys[0] + gh, c2 + w2 / 2, ys[3], "SSH 터널", { dash: true, labelW: 1.3 });
}

content("흐름 ④ 관측: 지표와 알림",
  "백업과 복구 검증이 끝나면 결과를 /var/lib/ti-backup/*.json에 남기고(성공·실패 모두), textfile 수집기가 이를 node exporter가 읽는 형식(ti.prom)으로 바꾼다. "
  + "VictoriaMetrics(ti-obs-1 :8428)는 15초마다 각 VM의 node exporter(:9100)에서 지표를 가져온다. "
  + "vmalert가 15초마다 규칙(observability/rules/ti.yml)을 평가해 조건이 맞으면 Alertmanager(:9093)로 보내고, Alertmanager는 묶고 거른 통지를 수신기(:9099)로 보낸다. "
  + "수신기는 notifications.jsonl과 alerts.log 파일에 적는다. 사람에게 보내지는 않는다(12/3 사용자 결정).");
{
  const h = 1.05, ys = [Y0 + 0.2, Y0 + 1.95, Y0 + 3.7];
  const cw = (CW - EW - 4 * 0.4) / 4, col = (k) => M + EW + 0.4 + k * (cw + 0.4);
  evt(M, ys[0], EW, h, "백업 · 검증 끝");
  node(col(0), ys[0], cw, h, "결과 JSON", "ti-backup/*.json", { titlePt: 17, subPt: 13 });
  arrow(M + EW, ys[0] + h / 2, col(0), ys[0] + h / 2);
  evt(M, ys[1], EW, h, "15초마다", "수집");
  node(col(0), ys[1], cw, h, "node exporter", "각 VM :9100", { titlePt: 17, subPt: 13 });
  node(col(1), ys[1], cw, h, "VictoriaMetrics", ":8428", { titlePt: 17, subPt: 13 });
  arrow(col(0) + cw / 2, ys[0] + h, col(0) + cw / 2, ys[1], "textfile", { labelW: 1.2 });
  arrow(M + EW, ys[1] + h / 2, col(0), ys[1] + h / 2);
  arrow(col(0) + cw, ys[1] + h / 2, col(1), ys[1] + h / 2);
  evt(M, ys[2], EW, h, "15초마다", "평가");
  node(col(1), ys[2], cw, h, "vmalert", "규칙", { titlePt: 17, subPt: 13 });
  node(col(2), ys[2], cw, h, "Alertmanager", ":9093", { titlePt: 17, subPt: 13 });
  node(col(3), ys[2], cw, h, "수신기", "alerts.log", { titlePt: 17, subPt: 13 });
  arrow(M + EW, ys[2] + h / 2, col(1), ys[2] + h / 2);
  arrow(col(1) + cw / 2, ys[1] + h, col(1) + cw / 2, ys[2], "조회", { labelW: 0.8 });
  arrow(col(1) + cw, ys[2] + h / 2, col(2), ys[2] + h / 2);
  arrow(col(2) + cw, ys[2] + h / 2, col(3), ys[2] + h / 2);
}

content("흐름 ⑤ 관측: 로그와 화면",
  "로그는 한 줄이 생길 때마다가 이벤트다. 각 VM의 Fluent Bit이 journald, auditd(/var/log/audit/audit.log), Nginx 접근 로그, PostgreSQL 로그를 읽어 "
  + "OpenSearch(ti-obs-1 :9200)의 인덱스 ti-journal, ti-audit, ti-nginx, ti-postgres로 보낸다. 보관은 14일이다. "
  + "사람이 화면을 열면 Grafana(:3000)가 그때 VictoriaMetrics(지표)와 OpenSearch(로그)에 질의해 대시보드를 그린다. 대시보드는 observability/gen_dashboards.py가 만든다.");
{
  const h = 1.15, ys = [Y0 + 0.3, Y0 + 2.05, Y0 + 3.8];
  const cw = (CW - EW - 3 * 0.5) / 3, col = (k) => M + EW + 0.5 + k * (cw + 0.5);
  evt(M, ys[0], EW, h, "로그 한 줄");
  node(col(0), ys[0], cw, h, "Fluent Bit", "각 VM", { titlePt: 18, subPt: 14 });
  node(col(1), ys[0], cw, h, "OpenSearch", ":9200 · 14일", { titlePt: 18, subPt: 14 });
  arrow(M + EW, ys[0] + h / 2, col(0), ys[0] + h / 2);
  arrow(col(0) + cw, ys[0] + h / 2, col(1), ys[0] + h / 2);
  evt(M, ys[1], EW, h, "화면 열기");
  node(col(2), ys[1], cw, h, "Grafana", ":3000", { titlePt: 18, subPt: 14 });
  arrow(M + EW, ys[1] + h / 2, col(2), ys[1] + h / 2);
  node(col(1), ys[2], cw, h, "VictoriaMetrics", ":8428", { titlePt: 18, subPt: 14 });
  const gx = col(2) + cw / 2;
  elbow([[col(1) + cw, ys[0] + h / 2], [gx, ys[0] + h / 2], [gx, ys[1]]]);
  elbow([[col(1) + cw, ys[2] + h / 2], [gx, ys[2] + h / 2], [gx, ys[1] + h]]);
}

const STACK_COLS = [{ title: "도구", w: 0.18 }, { title: "무엇인가", w: 0.44 }, { title: "여기서 맡은 일", w: 0.38 }];
content("기술 스택 ① 기반: VM을 만들고 구성하는 도구",
  "모두 오픈소스다. Terraform은 무엇이 있어야 하는지를, Ansible은 그 안이 어떤 상태여야 하는지를 적는다. 멱등성: 같은 작업을 다시 실행해도 결과가 달라지지 않는 성질. 드리프트: 코드에 적은 설정과 서버의 실제 설정이 어긋난 것. 스토리지 풀: VM 디스크 파일을 모아 두는 폴더.");
table(M, Y0, CW, STACK_COLS, [
  ["KVM · QEMU", "KVM은 리눅스에 들어 있는 가상화 기능이다. 컴퓨터 한 대(호스트) 안에서 가상 서버(VM)를 여러 대 돌린다. QEMU는 KVM을 써서 VM 한 대를 실제로 실행하는 프로그램이다", "호스트 1대에서 VM 6대를 돌린다"],
  ["libvirt", "KVM을 다루는 관리 프로그램. VM, 가상 네트워크, VM 디스크를 두는 폴더(스토리지 풀)를 만들고 켜고 끈다", "네트워크 2개와 스토리지 풀 1개를 관리한다"],
  ["Terraform", "원하는 인프라를 파일에 적어 두면, 지금 상태와 비교해 모자란 것은 만들고 남는 것은 지우는 도구", "VM, 네트워크, 디스크를 만들고 지운다"],
  ["cloud-init", "새 VM이 처음 켜질 때 한 번 실행되는 초기 설정 도구", "접속 계정, SSH 키, 호스트 이름, 패키지 서버 주소"],
  ["Ansible", "서버에 SSH(원격 접속)로 들어가 파일에 적어 둔 상태대로 맞추는 도구. 서버 쪽에 따로 깔 프로그램이 없고, 다시 실행해도 결과가 같게 쓰는 것이 원칙이다(멱등성)", "VM 안의 모든 설정과 서비스 배포. 바꾸지 않고 비교만 하는 점검 모드로 돌려, 손으로 바뀐 설정(드리프트)을 찾는다"],
], { pt: 13 });

content("기술 스택 ② 서비스: 사용자 요청이 지나가는 길",
  "HAProxy → Nginx → Flask(Gunicorn) → PostgreSQL 순서로 요청이 지나간다. WAL: PostgreSQL이 모든 변경을 먼저 적는 변경 기록. 시점 복구(PITR): 전체 백업에 WAL을 이어 재생해 원하는 시각의 상태를 다시 만드는 것. 비운다(drain): 로드밸런서가 그 서버로 새 요청을 보내지 않게 하고 처리 중인 요청은 끝내게 하는 것.");
table(M, Y0, CW, STACK_COLS, [
  ["HAProxy", "요청을 여러 서버에 나눠 보내는 로드밸런서. 뒤 서버가 살아 있는지 확인한다(상태 점검). 서버를 비우면 새 요청은 보내지 않고 처리 중인 요청만 끝낸다", "웹 서버 2대 앞에 선다. 롤링 패치 때 서버를 비운다"],
  ["Nginx", "웹 서버. 여기서는 받은 요청을 뒤의 앱으로 넘기는 중계 역할(리버스 프록시)을 한다", "요청을 같은 VM의 앱으로 넘기고 접근 로그를 남긴다"],
  ["Flask + Gunicorn", "Flask는 파이썬으로 웹 서비스를 만드는 틀이고, Gunicorn은 그것을 실제로 실행하는 서버다", "주문을 받고 조회하는 샘플 API. 상태 확인 주소(/healthz)는 DB까지 닿는지 본다"],
  ["PostgreSQL 16", "관계형 데이터베이스. 모든 변경을 먼저 WAL(변경 기록)에 쓴다. 백업에 WAL을 이어 재생하면 원하는 시각의 상태로 되돌릴 수 있다(시점 복구)", "주문 데이터. 서비스 쪽에서 다시 만들 수 없는 상태"],
]);

content("기술 스택 ③ 데이터 보호: 백업 도구와 백업 저장소",
  "S3: 파일을 '버킷'이라는 통에 넣고 꺼내는, 사실상 표준이 된 저장 방식. OSD: Ceph에서 디스크 하나를 맡는 저장 프로세스. WAL-G와 Restic 모두 보내기 전에 암호화한다. S3 계정은 용도별로 나뉘어 서로의 버킷에 접근할 수 없다. 전체 백업은 DB 통째, 변경분 백업은 지난 백업 뒤 바뀐 부분만이다.");
table(M, Y0, CW, STACK_COLS, [
  ["WAL-G", "PostgreSQL의 전체 백업과 WAL을 압축하고 암호화해 백업 저장소(S3)로 보내고 되가져오는 도구", "전체 백업(매일), 변경분 백업(바뀐 부분만, 하루 3번), WAL 전송(설정 주기 10초)"],
  ["Restic", "파일을 조각으로 나눠, 이미 저장된 조각은 다시 올리지 않고 암호화해 저장하는 백업 도구", "각 VM의 설정 폴더(/etc)를 매일 백업한다"],
  ["Ceph (MicroCeph)", "여러 디스크에 같은 데이터를 나눠 복제해 두는 분산 저장소. 디스크 하나를 맡는 프로세스를 OSD라 한다.\nMicroCeph는 Ceph를 간단히 설치하는 배포판이다", "OSD 3개에 같은 데이터를 3벌씩 둔다(3중 복제)"],
  ["Ceph RGW", "Ceph 위에서 S3 호환 주소를 내주는 게이트웨이. S3는 파일을 '버킷'에 넣고 꺼내는, 사실상 표준인 저장 방식이다", "WAL-G와 Restic이 백업을 올리는 주소. 계정과 버킷을 용도별로 나눴다"],
]);

content("기술 스택 ④ 관측: 무슨 일이 일어나는지 아는 도구",
  "지표는 VictoriaMetrics로, 로그는 OpenSearch로 모인다. vmalert가 규칙을 평가하고 Alertmanager가 묶고 억제해 보낸다. 통지는 파일 수신기에 기록된다(사람에게 가지 않는다). 원인 알림: 고장 난 것 자체(예: DB 정지). 증상 알림: 그 결과(예: 오류율 상승).");
table(M, Y0, CW, STACK_COLS, [
  ["node exporter", "서버의 CPU, 메모리, 디스크 같은 수치(지표)를 내보내는 프로그램", "시스템 지표와, 백업 결과 파일에 적힌 값을 내보낸다"],
  ["VictoriaMetrics", "지표(시간에 따라 변하는 숫자)를 모아 저장하는 데이터베이스. 널리 쓰이는 Prometheus와 같은 형식을 쓴다", "15초마다 6대의 지표를 가져와 30일 동안 둔다"],
  ["vmalert", "알림 규칙(지표에 대한 조건식)을 주기적으로 평가하는 프로그램", "규칙 17개를 평가한다"],
  ["Alertmanager", "알림을 묶어 수신처로 보낸다. 원인 알림이 울리는 동안 그 결과인 증상 알림은 보내지 않는다(억제)", "억제 규칙 3개. 통지를 파일에 기록한다"],
  ["OpenSearch + Fluent Bit", "OpenSearch는 로그를 검색할 수 있게 정리해 두는 저장소, Fluent Bit는 각 서버의 로그를 읽어 보내는 수집기다", "시스템, 감사, Nginx, PostgreSQL 로그를 14일 동안 둔다"],
  ["Grafana", "지표와 로그를 그래프로 보여 주는 화면(대시보드)", "대시보드 2개를 코드로 만들어 배포한다"],
], { pt: 13 });

content("기술 스택 ⑤ 보안과 운영: 지키고 예약하고 묶는 도구",
  "auditd는 권한 명령 실행과 백업 키 접근을 기록한다. ufw는 필요한 포트만 연다. Lynis 지수는 Lynis가 자기 시험 항목으로 매긴 점수이며 CIS 준수율이 아니다. AppArmor는 VM을 실행하는 프로그램(QEMU)이 열 수 있는 파일을 제한한다(트러블슈팅 001의 주인공). 이 프로젝트의 디스크 폴더는 통째로 허용했으므로 그 폴더 안에서 VM끼리의 디스크 격리는 없다. 야간 타이머(복구 검증, 드리프트 점검)는 12/2에 켰고 예정 시각에 스스로 도는 것은 아직 보지 못했다. systemd 타이머가 백업, 복구 검증, 드리프트 점검을 정해진 시각에 돌린다.");
table(M, Y0, CW, STACK_COLS, [
  ["auditd", "누가 어떤 파일을 열고 어떤 명령을 실행했는지 남기는 리눅스 커널의 감사 기록", "권한 명령 실행과 백업 키 파일 접근을 기록한다"],
  ["ufw", "리눅스 방화벽을 쉽게 다루는 도구", "서버마다 필요한 포트만 연다"],
  ["Lynis", "서버의 보안 설정을 점검해 점수와 지적 항목을 내는 도구", "하드닝(보안 설정 강화) 전후를 비교하는 측정 도구"],
  ["AppArmor", "프로그램마다 열 수 있는 파일을 제한하는 리눅스 보안 기능", "VM 실행 프로그램이 열 수 있는 파일을 제한한다.\n이 프로젝트의 디스크 폴더는 통째로 허용했다"],
  ["systemd", "리눅스에서 서비스와 예약 작업을 관리하는 기본 장치. 관리 단위를 유닛, 예약을 타이머라 한다", "백업과 점검을 정해진 시각에 실행하고 결과를 남긴다"],
  ["make", "여러 명령을 이름 하나로 묶어 실행하는 도구", "make up 한 줄로 Terraform, Ansible, 동작 확인을 차례로 실행"],
], { pt: 13 });

content("도구마다 어디까지 다뤄 봤고, 무엇은 해 보지 않았나",
  "공고의 이력서 안내는 도구 나열보다 각 도구로 무엇을 해결했고 어느 수준까지 다뤘는지를 쓰라고 한다. 왼쪽은 이 환경에서 실제로 해 본 것이고 근거는 docs/paper.md의 각 장과 docs/troubleshooting/에 있다. 오른쪽은 해 보지 않은 것이다.");
table(M, Y0, CW, [{ title: "도구", w: 0.2 }, { title: "직접 해 본 것", w: 0.46 }, { title: "해 보지 않은 것", w: 0.34 }], [
  ["KVM · libvirt", "VM 6대, 네트워크 2개, 풀 1개를 코드로 정의. VM이 뜨지 않는 원인을 AppArmor 프로필까지 내려가 찾음", "여러 호스트, VM을 켠 채 옮기기,\n물리 서버 하드웨어"],
  ["Terraform · Ansible", "빈 상태에서 전체 재생성 약 10분. 멱등성 검사와 드리프트 점검. 빠진 규칙 적재를 찾아 상태 조회로 바꿈", "수십 대 이상의 규모, 여러 사람이 함께 쓰는 구성"],
  ["PostgreSQL · WAL-G", "전체·변경분 백업, WAL 전송, 시점 복구. 디스크 손실과 삭제 사고를 내서 손실과 복구 시간을 측정", "복제(대기 서버), 큰 데이터의 복구 시간"],
  ["Ceph", "VM 한 대에 OSD 3개와 S3 게이트웨이. OSD 1개를 내린 상태에서 백업과 복구 검증 통과를 확인", "여러 노드, 블록 저장소, 실제 디스크 고장"],
  ["VictoriaMetrics 등 알림", `규칙 17개, 억제 규칙 3개. 7종은 장애를 내서 확인(각 1회), 7개는 울려 본 적 없음. 통지 12건 → 6건`, "사람에게 가는 통지, 대시보드의 화면 검수"],
  ["HAProxy", "서버를 비우고 되돌리는 롤링 패치. 실제 보안 패치에 적용", "로드밸런서 자체의 이중화"],
], { pt: 13 });

// ══ 2. 결과 요약 ══════════════════════════════════════════════════════
pres.addSection({ title: "결과 요약" }); section = "결과 요약";
content("여섯 가지 질문에 측정값으로 답했다",
  "수치의 출처는 docs/paper.md 부록 C에 있다. 12/2 교차 검토에서 원자료로 다시 계산해 일치를 확인했다. 실습 규모(초당 5~10건)에서 조건당 1~6회 잰 값이라 분포가 아니라 범위로 읽어야 한다. 측정 RPO: 장애로 잃은 데이터가 몇 초 분량인가. 통지: 알림이 전달된 한 건. 비운다: 로드밸런서가 그 서버로 새 요청을 보내지 않게 하는 것. 알림의 8/8은 장애와 기대 알림을 직접 정한 훈련의 결과이고, 그 밖의 장애(DB 서버 자체의 정지)에서 누락이 하나 발견돼 고쳤다.");
{
  const cards = [
    ["백업으로 정말 복구되는가", `${restore.n} / ${restore.n}`, "회", `최신 백업을 격리 VM에 복원해 대조, 모두 통과. 쓰기 가능까지 ${restore.min}~${restore.max}초`],
    ["디스크를 잃으면 얼마나 잃는가", `${range(rpo(chaos.s10))}`, "초", `잃은 데이터의 시간 폭(측정 RPO).\nWAL 전송 주기 10초에서 ${chaos.s10.length}회`],
    ["장애를 알아채는가", `${alerts.expected} / ${alerts.expected}`, "", `정한 장애 5종(각 1회)의 기대 알림이 도착. 그 밖의 장애 하나에서 누락을 찾아 고침`],
    ["알림이 과하지 않은가", `${alerts.totalBefore} → ${alerts.totalAfter}`, "건", `같은 장애에서 나간 통지 수. 원인을 알리는 알림의 누락은 ${alerts.missed}건`],
    ["설정이 몰래 바뀌면 아는가", `${drift.hostsFound} / ${drift.injected}`, "건", "손으로 바꾼 설정 중 점검이 잡은 것. 코드에 없는 것이 새로 생긴 1건은 못 봄"],
    ["패치할 때 서비스가 끊기는가", `${realRolling.failed} / ${num(realRolling.total)}`, "건", "웹 서버를 미리 비우고 실제 보안 패치를 올렸을 때 실패한 요청(1회)"],
  ];
  const cw = (CW - 0.6) / 3, ch = 2.2;
  cards.forEach(([q, v, unit, note], i) => {
    const x = M + (i % 3) * (cw + 0.3), y = Y0 + Math.floor(i / 3) * (ch + 0.25);
    box(x, y, cw, ch);
    txt(q, { x: x + 0.25, y: y + 0.2, w: cw - 0.5, h: 0.3, fontSize: 14, bold: true, color: C.accent3 });
    big(x + 0.25, y + 0.52, cw - 0.5, 0.72, v, unit);
    txt(note, { x: x + 0.25, y: y + 1.3, w: cw - 0.5, h: 0.78, fontSize: 13 });
  });
  txt(`실습 규모(초당 5~10건)의 값이다. 장애 실험과 훈련은 조건마다 1~6회, 복구 검증은 ${restore.n}회. 분포가 아니라 범위로 읽는다.`, { x: M, y: Y0 + 2 * ch + 0.45, w: CW, h: 0.3, fontSize: 14, color: C.text1 });
}

// ══ 3. 문제와 해결 ════════════════════════════════════════════════════
pres.addSection({ title: "문제와 해결" }); section = "문제와 해결";
content("프로비저닝: '권한 없음'의 원인은 파일 권한이 아니었다",
  "트러블슈팅 001. 파일 권한, VM 실행 계정으로 읽기, 동시 시작 경합을 차례로 기각했다. 결정적 확인은 libvirt의 도우미(virt-aa-helper)가 만드는 AppArmor 프로필을 직접 출력한 것이다. 보안 기능 전체를 끄는 흔한 해결책(security_driver 끄기)은 모든 VM의 격리를 끄므로 택하지 않았다. 12/2 재현: make down 뒤 make up 약 10분, make check 6대 changed=0(다시 적용해도 바뀐 것 0건).");
{
  const y0 = lead("프로비저닝 = VM을 만들고 쓸 수 있게 준비하는 일. AppArmor = 프로그램마다 열 수 있는 파일 목록(프로필)을 따로 제한하는 리눅스 보안 기능.");
  const lx = M, lw = 6.3, av = YB - y0, ag = 0.26, gh = 1.3, nh = (av - 3 * ag - gh - 0.72) / 2;
  node(lx, y0, lw, 0.72, "현상: VM이 '권한 없음(Permission denied)'으로 시작하지 못한다", null, { fill: C.accent5, line: THEME.colors.accent1, titlePt: 14 });
  arrow(lx + lw / 2, y0 + 0.72, lx + lw / 2, y0 + 0.72 + ag);
  const hy = y0 + 0.72 + ag, hw = (lw - 0.6) / 3;
  box(lx, hy, lw, gh, C.background2);
  txt("차례로 확인해 기각한 가설", { x: lx + 0.15, y: hy + 0.08, w: lw - 0.3, h: 0.26, fontSize: 12, bold: true, color: C.accent3 });
  [["파일 권한", "정상이었다"], ["실행 계정으로 읽기", "읽혔다"], ["동시 시작 경합", "하나씩 켜도 실패"]].forEach(([a, b], i) =>
    node(lx + 0.15 + i * (hw + 0.15), hy + 0.4, hw, gh - 0.52, a, b, { titlePt: 13 }));
  arrow(lx + lw / 2, hy + gh, lx + lw / 2, hy + gh + ag);
  node(lx, hy + gh + ag, lw, nh, "결정적 확인: 만들어지는 AppArmor 프로필을 직접 출력", "VM 디스크의 경로가 허용 목록에 빠져 있었다. 차단 로그는 남지 않았다", { titlePt: 14, lineW: 2 });
  arrow(lx + lw / 2, hy + gh + ag + nh, lx + lw / 2, hy + gh + 2 * ag + nh);
  node(lx, hy + gh + 2 * ag + nh, lw, nh, "해결: 이 프로젝트의 디스크 폴더만 허용 목록에 추가", "보안 기능을 끄지 않았다. 끄면 모든 VM의 격리가 사라진다", { titlePt: 14 });
  rows(7.3, y0, W - M - 7.3, [
    ["배경", "뒤의 모든 실험은 VM을 지우고 다시 만들 수 있다는 전제 위에 선다"],
    ["문제", "파일 권한은 정상이고 차단 로그도 없어, 권한 쪽만 보면 원인이 나오지 않는다"],
    ["해결", "증상이 난 층(파일 권한)이 아니라 그 아래층(AppArmor의 허용 목록)을 직접 확인했다"],
    ["결과", "VM이 정상 시작(당시 5대, 지금 6대).\n다시 만드는 데 약 10분(12/2 1회, 작업 기록).\n다시 적용해도 변경 0건"],
  ], { h: av });
}

content("백업: 계획한 저장소가 사라져 한 계층만 바꿨다",
  "트러블슈팅 002. MinIO(처음 계획한 S3 호환 저장소)의 공식 다운로드가 410 Gone('영구히 없어졌다'는 응답)을 돌려줬고 그 응답 본문이 보안 업데이트 중단을 안내했다(12/1 확인). S3 API라는 경계를 두었기 때문에 WAL-G와 Restic 쪽은 바꾸지 않았다. Garage와 SeaweedFS의 특성은 문서 지식에 근거하며 이 환경에서 돌려 비교하지 않았다. 12/2 조회: HEALTH_OK(Ceph가 스스로 보고한 정상 상태), 풀 7개 모두 size 3 min_size 2. 한계: 저장소와의 통신에 TLS가 없고 백업 사본은 Ceph 한 곳뿐이다.");
{
  const y = lead("S3 = 파일을 '버킷'이라는 통에 넣고 꺼내는, 사실상 표준이 된 저장 방식. MinIO = 처음 계획했던 S3 호환 저장소.") + 0.36, h = 0.9, g = 0.2, H = 2 * h + g, a = 0.65;
  node(M, y, 2.3, h, "PostgreSQL", "전체 백업 + WAL");
  arrow(M + 2.3, y + h / 2, M + 2.3 + a, y + h / 2);
  node(M + 2.3 + a, y, 2.2, h, "WAL-G", "압축 · 암호화");
  node(M, y + h + g, 2.3, h, "각 VM의 /etc", "설정 파일");
  arrow(M + 2.3, y + h + g + h / 2, M + 2.3 + a, y + h + g + h / 2);
  node(M + 2.3 + a, y + h + g, 2.2, h, "Restic", "중복 제거 · 암호화");
  const sx = M + 4.5 + 2 * a;
  arrow(M + 4.5 + a, y + h / 2, sx, y + h / 2);
  arrow(M + 4.5 + a, y + h + g + h / 2, sx, y + h + g + h / 2);
  node(sx, y, 2.5, H, "S3 호환 API", "백업 도구가 아는 것은\n이 주소뿐이다", { lineW: 2, titlePt: 19, subPt: 14 });
  const cx = sx + 2.5 + a, cw = W - M - cx;
  arrow(sx + 2.5, y + H / 2, cx, y + H / 2);
  node(cx, y, cw, H, "Ceph", "S3 게이트웨이(RGW) + OSD 3개\n3중 복제. 하나가 죽어도 읽고 쓴다", { titlePt: 19, subPt: 14, lineW: 2 });
  txt("이 경계는 그대로 두었다", { x: sx, y: y - 0.34, w: 2.5, h: 0.28, fontSize: 13, bold: true, align: "center", color: C.accent2 });
  txt("MinIO 대신 넣은 부분", { x: cx, y: y - 0.34, w: cw, h: 0.28, fontSize: 13, bold: true, align: "center", color: C.accent3 });
  const ry = y + H + 0.3;
  rows(M, ry, CW, [
    ["문제", "계획한 저장소 MinIO의 공식 다운로드가 '영구히 없어졌다'(410 Gone)를 돌려줬다. 오픈소스판의 보안 업데이트가 끊겼다"],
    ["해결", "S3 API는 그대로 두고 그 뒤의 저장소만 Ceph로 바꿨다. WAL-G와 Restic 쪽 설계는 바뀌지 않았다"],
    ["결과", "백업과 복원이 동작한다. 다른 계정의 버킷 접근은 거부된다(작업 기록). 12/2 조회에서 Ceph 상태 정상"],
  ], { h: YB - ry });
}

content("재해 복구와 복구 훈련: 뜻부터 위에서 아래로",
  "docs/paper.md 2.1절의 그림 5. 재해 복구(Disaster Recovery, DR)는 큰 사고 뒤에 서비스와 데이터를 되살리는 일이다. 묻는 것은 둘(RPO, RTO), 수단은 전체 백업과 WAL 보관, 확인하는 방법은 복구 훈련과 장애 주입이다. 이 프로젝트는 둘 다 실행했다.");
{
  const lx = 1.6, rx = 7.13, nw = 4.6, cx = (W - nw) / 2, a1 = 5.0, a2 = 8.33;
  const lab = (t, y) => txt(t, { x: M, y, w: 0.95, h: 0.3, fontSize: 13, bold: true, color: C.accent3 });
  lab("목적", Y0 + 0.2); lab("묻는 것", Y0 + 1.45); lab("수단", Y0 + 2.65); lab("확인", Y0 + 3.85);
  node(cx, Y0, nw, 0.75, "재해 복구(DR)", "큰 사고 뒤에 서비스와 데이터를 되살리는 일");
  arrow(a1, Y0 + 0.75, a1, Y0 + 1.2); arrow(a2, Y0 + 0.75, a2, Y0 + 1.2);
  node(lx, Y0 + 1.2, nw, 0.8, "얼마나 잃는가 (RPO)", "복구 뒤에 사라진 데이터의 시간 폭");
  node(rx, Y0 + 1.2, nw, 0.8, "얼마나 멈추는가 (RTO)", "다시 쓸 수 있을 때까지의 시간");
  arrow(a1, Y0 + 2.0, a1, Y0 + 2.45); arrow(a2, Y0 + 2.0, a2, Y0 + 2.45);
  node(cx, Y0 + 2.45, nw, 0.7, "전체 백업 + WAL 보관", "WAL = 변경을 순서대로 적은 기록");
  arrow(a1, Y0 + 3.15, a1, Y0 + 3.6); arrow(a2, Y0 + 3.15, a2, Y0 + 3.6);
  node(lx, Y0 + 3.6, nw, 0.8, "복구 훈련(drill)", "운영은 그대로 두고 다른 곳에 복원", { fill: C.accent6, line: THEME.colors.accent2 });
  node(rx, Y0 + 3.6, nw, 0.8, "장애 주입", "실제로 망가뜨리고 복구", { fill: C.accent6, line: THEME.colors.accent2 });
  takeaway("백업 파일이 쌓여 있다는 것과 복구된다는 것은 다르다. 확인하는 두 방법을 모두 실행했다.", Y0 + 4.65);
}

content("무엇이 망가지면 무엇이 남는가: 범위 일곱 가지",
  `docs/paper.md 4.5절의 표와 그림. 백업 저장소는 DB와 다른 VM에 있어 DB 쪽의 일(①②③⑤)에서는 함께 죽지 않는다. 호스트를 잃으면(⑦) 함께 죽는다. DB VM 전체를 잃은 뒤의 복구(⑤)와 백업 VM을 잃은 경우(⑥)는 해 보지 않았다. DB 서버의 백업 계정에는 삭제 권한이 있어, DB 서버가 탈취되면 백업을 지울 수 있다.`);
table(M, Y0, CW, [{ title: "망가지는 것", w: 0.27 }, { title: "남는 것", w: 0.28 }, { title: "확인한 것", w: 0.45 }], [
  ["① DB 프로세스 정지", "데이터 디스크, 백업", "직접 멈춰 봄. 중단 57초"],
  ["② DB의 데이터 디스크 손실", "저장소의 전체 백업과 WAL", `10회 실행. 10초 주기 ${chaos.s10.length}회의 측정 RPO ${range(rpo(chaos.s10))}초`],
  ["③ 사람이 주문을 모두 삭제", "②와 같음", "1회 실행. 지우기 직전 시각까지 복구"],
  ["④ 저장 디스크 1개 고장", "나머지 2개의 사본", "1개를 죽인 채 백업과 복구 검증 통과"],
  ["⑤ DB VM 전체 손실", "저장소의 전체 백업과 WAL", "알림이 오는 것만 확인. 복구는 해 보지 않음"],
  ["⑥ 백업 VM 전체 손실", "운영 DB. 서비스는 계속", "해 보지 않음. 그 전의 백업은 돌아오지 않음"],
  ["⑦ 호스트 손실", "없음", "한계. 백업 사본이 호스트 밖에 없음"],
], { pt: 14 });

content("복구 검증: 매번 새 격리 VM에 복원해 운영 DB와 대조한다",
  `make restore-verify. 표식이 복원본에 있으면 최신 변경까지 복원된 것이다. 격리 VM은 역방향 포트 전달과 읽기 전용 계정으로만 저장소에 닿는다. 정상 실행 ${restore.n}회(주문 ${num(restore.cmin)}건~${num(restore.cmax)}건 규모)의 복원 시작부터 쓰기 가능까지 ${restore.min}~${restore.max}초. 결과 파일이 남은 정상 실행 기준이다(권한 오류로 시작하지 못한 1회는 무효 처리). 검증기 자신도 시험했다: 복원본 한 줄을 바꾸면 실패(종료 코드 1)로 판정한다. 교차 검토에서 확인한 한계: 주문이 0건이면 건수·내용·행 무결성 항목은 따질 것이 없어 그냥 통과한다(12/2부터 리포트가 경고를 낸다). 백업 사본이 같은 호스트에 있으므로 재해 복구(DR) 훈련은 아니다.`);
{
  const y0 = lead("격리 VM = 운영 서버와 통하지 않는 별도 네트워크에 잠깐 만드는 VM. 표식 = 복원 직전에 운영 DB에 넣는 확인용 한 줄.");
  const steps = [["격리 VM 생성", "바깥과 통신 불가"], ["표식 기록", "운영 DB에 한 줄"], ["백업 복원", "최신 백업 + WAL"], ["6개 항목 검증", "대조 3 + 자체 검사 3"], ["판정 기록", "리포트와 지표"], ["VM 삭제", "매번 새로 만든다"]];
  const sw = (CW - 5 * 0.35) / 6, sy = y0 + 0.24, sh = 0.95;
  steps.forEach(([a, b], i) => {
    const x = M + i * (sw + 0.35);
    node(x, sy, sw, sh, a, b, { titlePt: 14, lineW: i === 3 ? 2 : 1.25 });
    badge(x + sw / 2 - 0.19, sy - 0.2, i + 1, C.text2, 0.38);
    if (i < 5) arrow(x + sw, sy + sh / 2, x + sw + 0.35, sy + sh / 2);
  });
  const ly = sy + sh + 0.22;
  txt("검증하는 6개 항목 (앞의 3개는 운영 DB와 대조, 뒤의 3개는 복원본 자체 검사)", { x: M, y: ly, w: CW, h: 0.28, fontSize: 13, bold: true, color: C.accent3 });
  const checks = [["표식 복원", "방금 넣은 줄이\n복원본에 있다"], ["건수 일치", "주문 건수가 같다"], ["내용 일치", "내용 전체의\n요약값이 같다"], ["행 무결성", "행마다\n확인값이 맞다"], ["물리 구조", "테이블과 인덱스\n구조 검사"], ["운영 백업 보호", "복원본의 WAL\n전송이 꺼져 있다"]];
  const cw = (CW - 5 * 0.15) / 6, cy = ly + 0.36, chh = 1.12;
  checks.forEach(([a, b], i) => card(M + i * (cw + 0.15), cy, cw, a, b, { titlePt: 14, bodyPt: 12, h: chh }));
  const ty = cy + chh + 0.22, th = YB - ty, tw = (CW - 0.6) / 3;
  [[`${restore.n} / ${restore.n}`, "회", `정상 실행이 모두 통과\n(${restore.small}회는 주문 10건 미만)`], [`${restore.min}~${restore.max}`, "초", "복원 시작부터 쓰기 가능까지"], ["변조를 잡아냄", "", "복원본 한 줄을 바꾼 검증기 시험\n(실패로 판정)"]].forEach(([v, u, lab], i) => {
    const x = M + i * (tw + 0.3);
    box(x, ty, tw, th, C.accent6);
    big(x + 0.25, ty + 0.08, tw - 0.5, th * 0.55, v, u, { pt: 28 });
    txt(lab, { x: x + 0.25, y: ty + th * 0.6, w: tw - 0.5, h: th * 0.34, fontSize: 13, color: C.text1 });
  });
}

content("복구 검증을 처음 들으면 나오는 질문과 답",
  "docs/paper.md 4.5절의 질문·답 표. 백업 서버(ti-backup-1)의 주소는 192.168.80.31 하나다. 격리 VM(192.168.81.10)은 호스트를 거치는 SSH 연결 안의 길 하나로만 백업을 받는다(SSH 역방향 포트 전달). 복구 검증용 계정만 읽기 전용이고, DB 서버의 백업 계정은 오래된 백업을 정리해야 해서 삭제 권한이 있다. 내용 대조는 주문 테이블의 건수, 요약값, 줄별 체크섬, 구조 검사다.");
qa(Y0, [
  ["복구 검증을 돌리면 운영 DB가 멈추는가", "멈추지 않음. 복원은 격리 VM에서 실행"],
  ["실제로 망가뜨려 본 적은 없는가", "있음. 장애 주입에서 데이터 디스크와 주문을 실제로 삭제한 뒤 복구"],
  ["백업 서버도 같은 네트워크인데\n함께 망가지지 않는가", "범위에 따라 다름. DB 서버 쪽의 일이면 백업은 남음. 호스트를 잃으면 함께 손실"],
  ["백업 서버는 두 네트워크에 걸쳐 있는가", "아님. 서비스 네트워크 하나뿐. 격리 VM은 호스트를 거치는 길 하나로만 접근"],
  ["DB 서버가 탈취되면 백업은 안전한가", "안전하지 않음. DB 서버의 백업 계정에 삭제 권한 있음. 한계"],
  ["'운영과 같다'는 어디까지 확인한 것인가", "주문 테이블의 건수, 내용 요약값, 줄별 체크섬, 구조 검사. 바이트 단위 비교는 아님"],
]);

content("가장 중요한 발견: 주기를 줄인 직후 손실이 오히려 늘었다",
  `트러블슈팅 005. WAL 전송 주기(archive_timeout)를 60초에서 10초로 줄인 직후, 장애 전에 응답받은 ${chaos.broken.acked_before_boundary}건 가운데 ${chaos.broken.lost_acked_orders}건이 사라졌다. DB가 재시작된 지 87초 뒤였다. 수동 전환은 동작했고 첫 자동 전환은 재시작 5분 1초 뒤였다(작업 기록). 체크포인트 프로세스가 처음 깨어날 때까지 검사가 돌지 않는다는 것은 추정이고, 확인하지 못했다. 60초 주기 ${chaos.s60.length}회: ${range(rpo(chaos.s60))}초. 측정 RTO(장애가 난 때부터 다시 쓸 수 있을 때까지) ${range([...chaos.s60, ...chaos.s10].map((r) => r.measured_rto_seconds))}초. 측정 조건이 달랐던 실행 2회(53.1초, 0.0초)는 그래프에서 뺐다. 문서에서는 이 전송을 'WAL 보관'이라고 부른다.`);
{
  const y0 = lead("WAL = DB가 모든 변경을 먼저 적는 기록. 이것을 백업 저장소로 올리는 간격이 전송 주기다. 측정 RPO = 장애로 잃은 데이터가 몇 초 분량인가.");
  const items = [...chaos.s60.map((r, i) => ({ label: `60초 주기 ${i + 1}`, value: r.measured_rpo_seconds, color: C.accent4, text: `${r.measured_rpo_seconds.toFixed(1)}초` })),
    { label: "10초, 우회 넣기 전", value: chaos.broken.measured_rpo_seconds, color: C.accent1, text: `${chaos.broken.measured_rpo_seconds.toFixed(1)}초 · ${chaos.broken.lost_acked_orders}건 전부 손실`, gap: 0.14, inside: true },
    ...chaos.s10.map((r, i) => ({ label: `10초 주기 ${i + 1}`, value: r.measured_rpo_seconds, color: C.accent2, text: `${r.measured_rpo_seconds.toFixed(1)}초`, gap: i === 0 ? 0.14 : 0 }))];
  const av = YB - y0;
  bars(M, y0, 7.3, items, { title: "디스크를 잃는 실험마다 잰 RPO", labelW: 2.1, rowH: (av - 0.45 - 0.28) / items.length, valueW: 0.9 });
  rows(8.2, y0, W - M - 8.2, [
    ["문제", `주기를 10초로 줄인 직후의 실험에서\n접수 응답을 받은 주문 ${chaos.broken.lost_acked_orders}건이\n전부 사라졌다`],
    ["원인", "주기를 바꾸느라 DB를 재시작했는데, 이후 약 5분 동안 WAL이 저장소로 올라가지 않았다. 근본 원인은 추정이다"],
    ["해결", "DB가 시작될 때마다 체크포인트(메모리의 변경을 디스크에 확정하는 작업)를 한 번 일으켜 우회했다"],
    ["결과", `그 뒤 10초 주기 ${chaos.s10.length}회의\n측정 RPO는 ${range(rpo(chaos.s10))}초`],
  ], { h: av });
}

content("멈춘 백업은 실패로 기록되지 않았다",
  `트러블슈팅 006. DB에서 저장소로 가는 연결을 막고 백업을 실행했다. hang-observed.txt: 유닛 activating, backup-push 630초, wal-push 426초. 수정 뒤 재시험(result.json): exit_code 124와 1, 유닛 failed, 대기 파일 2개, failed_count 0, 차단 해제 99.8초 뒤 회복. WalArchiveStuck은 기준선 훈련에서 ${alerts.wal}초에 도착했다. 교차 검토: 당시 전체 백업이 7개였으므로 이 시험은 오래된 백업 삭제를 건너뛰는 것까지 증명하지는 못한다. 틀린 키로 복원할 때 300초에 끊기는지는 고친 뒤 다시 확인하지 않았다. 종료 코드: 프로그램이 끝나며 남기는 숫자. 0이면 성공.`);
{
  const y0 = lead("실험: DB에서 백업 저장소로 가는 연결을 일부러 막고 백업을 실행했다. 유닛 = 리눅스(systemd)가 관리하는 서비스나 예약 작업 하나.");
  const h = YB - y0 - 0.68;
  twoCols(y0, h, [
    ["고치기 전", C.accent5, C.accent1, ["10분 30초가 지나도 백업 유닛은 '실행 중'이었다", "결과 파일에는 직전의 성공 기록이 그대로 남았다", "WAL 전송 오류 횟수는 0이었다", "틀린 암호화 키로 복원해도 9분 넘게 재시도했다"]],
    ["고친 뒤", C.accent6, C.accent2, ["제한 시간 300초를 넘기면 실패(종료 코드 124)로 기록한다", "유닛이 실패 상태가 되고 결과 파일에 실패가 남는다", "동작 확인이 '마지막 성공이 언제였는가'도 본다", `올라가지 못하고 쌓인 WAL 파일 수를 감시한다. 기준선 훈련에서 ${alerts.wal}초에 알림`]],
  ], { pt: 15 });
  takeaway("종료 코드만으로 실패를 감지하면 끝나지 않는 작업을 놓친다. 마지막으로 성공한 시각을 함께 본다.", y0 + h + 0.2);
}

content("감사 규칙: 설정 파일은 맞는데 커널에는 옛 규칙이 있었다",
  "트러블슈팅 007. '백업 키를 사람이 읽으면 기록이 남는가'를 확인하려고 DB 서버에서 키 파일을 읽었는데 기록이 남지 않았다. Ansible은 failed=0, auditd는 active, make check는 changed=0이었고 감사 로그도 쌓이고 있었다(규칙과 무관하게 기본으로 남는 기록이었다). auditctl -l로 커널을 보니 규칙이 12개였다(파일에는 14개). Ansible은 플레이가 실패하면 예약된 핸들러(변경이 있을 때 실행되는 후속 작업)를 실행하지 않는다. 고친 뒤에는 커널에 올라간 규칙 수를 세어 파일과 비교한다(내용 비교는 아니다).");
{
  const y0 = lead("감사 규칙 = 누가 어떤 파일을 열고 어떤 명령을 실행했는지 남기게 하는 설정. 파일에 적고 커널에 올려야(적재) 동작한다.");
  const av = YB - y0, lw = 6.3, ag = 0.2, nh = (av - 0.34 - 3 * ag) / 4;
  txt("어긋난 경과", { x: M, y: y0, w: lw, h: 0.28, fontSize: 13, bold: true, color: C.accent3 });
  [["첫 실행", "없는 폴더를 가리키는 규칙에서 적재가 멈췄다. 앞부분만 올라갔다"],
   ["규칙을 고친 실행", "파일이 바뀌어 '적재' 후속 작업이 예약됐다. 그런데 뒤의 다른 작업이 실패했고, 예약된 적재는 실행되지 않았다"],
   ["그다음 실행", "파일이 이미 맞으므로 '변경 없음'. 적재가 다시 예약되지 않았고 성공으로 끝났다"],
   ["남은 상태", "파일에는 규칙 14개, 커널에는 12개. 그 뒤로는 어디에도 오류가 보이지 않았다"]].forEach(([a, b], i) => {
    const y = y0 + 0.34 + i * (nh + ag);
    node(M, y, lw, nh, a, b, { titlePt: 14, subPt: 13, align: "left", ...(i === 3 ? { fill: C.accent5, line: THEME.colors.accent1 } : {}) });
    if (i < 3) arrow(M + lw / 2, y + nh, M + lw / 2, y + nh + ag);
  });
  rows(7.3, y0, W - M - 7.3, [
    ["현상", "백업 암호화 키 파일을 읽었는데 감사 기록이\n남지 않았다. 구성 도구는 실패 0건,\n감사 서비스는 실행 중이었다"],
    ["확인", "설정 파일이 아니라 커널에 올라가 있는 규칙을 직접 조회했다. 파일과 개수가 달랐다"],
    ["원인", "'파일이 바뀌면 적재한다'는 구조는 한 번 어긋나면 다시 맞출 계기가 없다"],
    ["해결", "후속 작업에 맡기지 않고, 실행할 때마다 커널에 올라간 규칙 수를 세어 파일과 다르면 실패시킨다"],
  ], { h: av });
}

content("관측: 놓쳤던 실패마다 그것을 잡는 신호를 골랐다",
  `기준선 알림 훈련: 장애 5종(앱 정지, DB 정지, 저장 프로세스 정지, 저장소 차단, 복구 검증 실패)을 각 1회 내서 기대한 알림 ${alerts.expected}건(7종)이 모두 도착, 놓친 알림 ${alerts.baseMissed}건. 장애와 기대 알림은 직접 정한 것이다. 교차 검토가 그 밖의 장애에서 결함을 찾았다: DB 서버 자체가 죽으면 지표가 사라져 원인 알림이 울리지 않았다(뒤의 교차 검토 슬라이드). 대시보드는 코드로 생성해 배포했지만 화면으로 검수하지는 않았다.`);
{
  const y0 = lead("신호 = 장애인지 판단하려고 지켜보는 값. 탐침 = 바깥에서 서비스를 주기적으로 불러 보는 점검.");
  const data = [["끝나지 않는 백업은 실패로 기록되지 않는다", "종료 코드 + 마지막으로 끝난 시각"],
                ["저장소에 닿지 못하면 오류 횟수가 오르지 않는다", "올라가지 못하고 쌓인 WAL 파일 수"],
                ["프로세스가 떠 있어도 DB에 닿지 못하면 장애다", "바깥에서 상태 확인 주소를 부르는 탐침"],
                ["백업이 있어도 복구가 안 될 수 있다", "복구 검증의 판정을 지표로"]];
  txt("놓쳤던 실패", { x: M + 0.3, y: y0, w: 5, h: 0.3, bold: true, color: C.accent1 });
  txt("택한 신호", { x: 7.6, y: y0, w: 4, h: 0.3, bold: true, color: C.accent2 });
  const av = YB - y0 - 0.4 - 0.85, rh = av / 4 - 0.14;
  data.forEach(([a, b], i) => {
    const y = y0 + 0.4 + i * (rh + 0.14);
    box(M, y, 6.1, rh, C.accent5);
    txt(a, { x: M + 0.3, y, w: 5.5, h: rh, fontSize: 15, color: C.text1, valign: "middle" });
    arrow(6.7, y + rh / 2, 7.3, y + rh / 2, null, { width: 2 });
    box(7.3, y, W - M - 7.3, rh, C.accent6);
    txt(b, { x: 7.6, y, w: W - M - 7.9, h: rh, fontSize: 15, bold: true, color: C.text1, valign: "middle" });
  });
  takeaway(`직접 정한 장애 5종을 각 1회 실제로 냈다. 기대한 알림 ${alerts.expected}건(7종)이 모두 도착했다.\n그 밖의 장애(DB 서버 자체의 정지)에서는 누락이 있었고, 교차 검토가 찾아 고쳤다.`, YB - 0.72);
}

content("지표가 0이 되는 것과 사라지는 것은 다르다",
  `docs/paper.md 4.6절의 그림. DB 프로세스가 죽으면 DB 서버 안의 수집기가 값 0을 낸다. DB 서버 자체가 죽으면 수집기도 죽어 값이 사라진다. '값이 0이면 알림' 규칙은 사라진 값에 반응하지 않는다. 12/2 훈련에서 원인 알림이 오지 않아 드러났고, 규칙이 DB 서버의 수집 상태도 보게 고쳤다. 고친 뒤 ${vmAfter.latency}초에 도착.`);
{
  const y0 = lead("지표 = 시간에 따라 모은 수치. 여기서는 DB가 살아 있으면 1, 죽으면 0을 내는 값(ti_pg_up).");
  const pw = (CW - 0.5) / 2, ph = 2.9;
  [["DB 프로세스만 정지", "값 0이 들어온다", true], ["DB 서버 전체 정지", "값이 사라진다", false]].forEach(([t, d, zero], i) => {
    const x = M + i * (pw + 0.5), ax = x + 0.9, ay = y0 + ph - 0.75, top = y0 + 0.95, fx = ax + (pw - 1.4) * 0.5, ex = x + pw - 0.5;
    box(x, y0, pw, ph, C.background1, { line: "E5E7EB", lineW: 1 });
    txt(t, { x: x + 0.25, y: y0 + 0.15, w: pw - 0.5, h: 0.4, fontSize: 18, bold: true, color: C.text1 });
    seg(ax, top - 0.25, ax, ay); arrow(ax, ay, ex, ay);
    txt("1", { x: ax - 0.4, y: top - 0.15, w: 0.3, h: 0.3, fontSize: 13, align: "right" });
    txt("0", { x: ax - 0.4, y: ay - 0.15, w: 0.3, h: 0.3, fontSize: 13, align: "right" });
    seg(fx, top - 0.25, fx, ay + 0.08, { dash: true, color: THEME.colors.accent3, width: 1 });
    txt("장애", { x: fx - 0.5, y: ay + 0.12, w: 1.0, h: 0.28, fontSize: 13, align: "center", color: C.accent3 });
    seg(ax, top, fx, top, { width: 3.5 });
    if (zero) { seg(fx, top, fx, ay - 0.04, { width: 3.5 }); seg(fx, ay - 0.04, ex - 0.3, ay - 0.04, { width: 3.5 }); }
    else dotAt(fx, top, 0.16, THEME.colors.dk2);
    txt(d, { x: fx + 0.2, y: top + (zero ? 0.5 : -0.16), w: ex - fx - 0.2, h: 0.32, fontSize: 14, bold: true, color: zero ? C.accent2 : C.accent1 });
  });
  const ty = y0 + ph + 0.2;
  card(M, ty, pw, "'값이 0이면 알림' 규칙", "울린다", { fill: C.accent6, h: 1.3, titlePt: 14, bodyPt: 15, bodyColor: C.text1 });
  card(M + pw + 0.5, ty, pw, "'값이 0이면 알림' 규칙", `울리지 않는다. 수집 상태도 보게 고쳤다(${vmAfter.latency}초에 도착)`, { fill: C.accent5, h: 1.3, titlePt: 14, bodyPt: 15, bodyColor: C.text1 });
}

content("알림 개선: 직접 정한 장애에서 통지 12건 → 6건, 원인 누락 0건",
  `comparison.json. 통지 ${alerts.totalBefore}건에서 ${alerts.totalAfter}건(앱 재시작 시나리오는 전후 모두 0건이라 그래프에서 뺐다). 억제 규칙 3개, 묶는 기준을 알림 이름으로, 질의 지연(지표가 저장된 뒤 규칙이 읽기까지 기다리는 시간) 30초에서 5초로. 감지 시간은 같은 설정에서 앱 정지를 두 번 잰 값이 78.3초와 92.7초로 14초 벌어져, 줄었다고는 말하지 않는다. 통지는 파일에 기록되며 사람에게 가지 않는다. '후'의 앱 정지와 DB 정지는 규칙을 보정한 2차 실행의 값이다. 1차 실행만 세면 7건이다.`);
{
  const y0 = lead("알림 = 규칙의 조건이 만족된 상태. 통지 = 그 알림이 전달된 한 건. 원인 알림 = 고장 난 것 자체(예: DB 정지). 증상 알림 = 그 결과(예: 오류율 상승).");
  const ko = { "app-down": "앱 정지", "db-down": "DB 정지", "osd-down": "저장 프로세스(OSD) 정지", "s3-block": "저장소 차단", "verify-fail": "복구 검증 실패" };
  const items = [];
  alerts.names.forEach((n, i) => {
    items.push({ label: `${ko[n]} · 전`, value: alerts.before[i], color: C.accent4, text: `${alerts.before[i]}건`, gap: i === 0 ? 0 : 0.16 });
    items.push({ label: "후", value: alerts.after[i], color: C.accent2, text: `${alerts.after[i]}건` });
  });
  const av = YB - y0;
  bars(M, y0, 6.9, items, { title: "장애 종류별 통지 수(전 → 후)", labelW: 3.0, rowH: (av - 0.45 - 0.64) / items.length, valueW: 0.9 });
  const x = 8.0, w = W - M - x;
  box(x, y0, w, 1.4);
  big(x + 0.25, y0 + 0.1, w - 0.5, 0.75, `${alerts.totalBefore} → ${alerts.totalAfter}`, "건");
  txt("원인을 알리는 알림은 빠지지 않았다", { x: x + 0.25, y: y0 + 0.9, w: w - 0.5, h: 0.4, fontSize: 13, valign: "middle" });
  const list = ["원인 알림이 울리는 동안 증상 알림은 보내지 않는다(억제)", "증상 알림을 지우지는 않는다. 원인 없이 증상만 나는 장애가 있다", "규칙이 지표를 읽기까지의 대기를\n30초에서 5초로 줄였다", "감지 시간은 설정을 그대로 두고 다시 재도\n14초 차이가 났다. 빨라졌다고 주장하지 않는다"];
  const ly = y0 + 1.55, step = (YB - ly) / 4;
  list.forEach((t, i) => {
    const y = ly + i * step;
    badge(x, y + (step - 0.42) / 2, i + 1);
    txt(t, { x: x + 0.6, y, w: w - 0.6, h: step - 0.04, valign: "middle", color: C.text1 });
  });
}

content("하드닝: 고른 항목만 적용했고, 값이 되돌아가는 충돌을 찾았다",
  "CIS Ubuntu Linux 24.04 벤치마크에서 이 환경에 뜻이 있는 항목을 골랐다. 전체를 자동 적용하지 않은 이유: 항목마다 이 환경에서 막는 위험이 무엇인지 설명할 수 있어야 한다. 예: 비밀번호 복잡도 규칙은 넣지 않았다(모든 계정이 키 인증만 쓴다). Lynis 지수는 Lynis가 자기 시험 항목으로 매긴 점수이며 CIS 준수율이 아니다(준수율은 계산하지 않았다). 63에서 70~71은 12/1의 VM 5대 값이고 지금의 6대에서는 다시 재지 않았다. 교차 검토에서 찾아 12/2에 고친 것: 실제 네트워크 장치(eth0)에 커널 보안 설정이 일부만 걸려 있었다.");
{
  const y0 = lead("하드닝 = 서버의 보안 설정을 기준에 맞춰 강화하는 일. CIS 벤치마크 = 운영체제별 보안 설정 권고 목록.");
  const lw = 5.6, av = YB - y0;
  box(M, y0, lw, av);
  txt("적용한 항목(CIS 벤치마크의 절을 참고해 고름)", { x: M + 0.3, y: y0 + 0.2, w: lw - 0.6, h: 0.3, fontSize: 14, bold: true, color: C.accent3 });
  const items = ["네트워크 관련 커널 설정", "프로세스 보호와 코어 덤프 금지", "쓰지 않는 커널 모듈 차단", "SSH 강화(전달 금지, 약한 암호 방식 제외)", "파일 권한과 기본 권한(umask)", "공유 메모리 영역의 실행 금지", "보안 업데이트 자동 적용(웹 2대는 끄고 롤링 패치로)"];
  const step = (av - 0.75) / items.length;
  items.forEach((s, k) => txt(s, { x: M + 0.3, y: y0 + 0.62 + k * step, w: lw - 0.6, h: step - 0.04, fontSize: 15, valign: "middle", color: C.text1 }));
  rows(M + lw + 0.4, y0, CW - lw - 0.4, [
    ["문제", "적용 직후, 다시 적용해도 바뀌는 것이 없는지 보는 검사가 실패했다. 커널 설정값 하나가 매번 '변경'으로 나왔다"],
    ["원인", "방화벽 도구(ufw)가 자기 설정 파일의 값을 방화벽을 다시 읽을 때마다 덮어썼다. 같은 값을 두 곳이 다르게 관리했다"],
    ["해결", "덮어쓰는 쪽의 값을 하드닝 값과 같게 고쳤다. 벤치마크 전체가 아니라 막는 위험을 설명할 수 있는 항목만 넣었다"],
    ["결과", "보안 점검 점수(Lynis) 63 → 70~71.\n12/1의 VM 5대 값이고 CIS 준수율이 아니다"],
  ], { h: av });
}

content("드리프트 점검: 6건 중 5건 탐지, 놓친 1건의 이유",
  "drill-20261201-140921.json. Ansible 점검 모드로 실제 설정을 코드와 대조한다. 놓친 것은 코드에 없는 방화벽 규칙 추가다. Ansible의 방화벽 작업은 있어야 할 규칙이 있는지만 본다. make config 뒤에도 규칙이 남아 있었다. 코드에 없는 것이 새로 생기는 부류(새 계정, 패키지, 예약 작업)는 이 점검이 구조적으로 보지 못한다. 동작 확인이 잡은 것은 주입한 규칙이 마침 동작 확인이 보는 포트(호스트에서 DB 5432 차단)였기 때문이다.");
{
  const y0 = lead("드리프트 = 코드에 적은 설정과 서버의 실제 설정이 어긋난 것. 실험: 서버 5대의 설정 6곳을 일부러 손으로 바꾸고 점검이 잡는지 봤다.");
  const tiles = [["관리하는 파일에 줄 추가", "ti-web-1", true], ["파일 권한 변경", "ti-web-2", true], ["백업 타이머 중지", "ti-db-1", true],
                 ["감사 규칙 전부 삭제", "ti-obs-1", true], ["커널 설정값을 실행 중에만 변경", "ti-backup-1", true], ["코드에 없는 방화벽 규칙 추가", "ti-db-1", false]];
  const cw = (CW - 0.6) / 3, ch = (YB - y0 - 1.2 - 0.2) / 2;
  tiles.forEach(([s, host, ok], i) => {
    const x = M + (i % 3) * (cw + 0.3), y = y0 + Math.floor(i / 3) * (ch + 0.2);
    box(x, y, cw, ch, ok ? C.accent6 : C.accent5);
    txt(ok ? "잡음" : "놓침", { x: x + 0.25, y: y + 0.18, w: 1.5, h: 0.36, fontSize: 18, bold: true, valign: "middle", color: ok ? C.accent2 : C.accent1 });
    txt(host, { x: x + cw - 1.85, y: y + 0.18, w: 1.6, h: 0.36, fontSize: 12, align: "right", valign: "middle", color: C.accent3 });
    txt(s, { x: x + 0.25, y: y + 0.6, w: cw - 0.5, h: ch - 0.75, fontSize: 16, valign: "middle", color: C.text1 });
  });
  takeaway("드리프트 점검은 코드에 적힌 것이 그대로 있는지만 본다. 코드에 없는 것이 새로 생긴 경우는 보지 못한다.\n놓친 1건은 동작 확인이 잡았다. 마침 그 점검이 보는 포트였기 때문이다.", YB - 1.0);
}

content("상태 점검에만 맡기면 왜 부족한가",
  "docs/paper.md 4.9절의 그림. 로드밸런서는 2초마다 점검하고 2번 연속 실패해야 서버를 뺀다. 서버가 멈춘 순간부터 빠질 때까지 최대 4초이고, 그동안 그 서버로 간 요청과 처리 중이던 요청은 실패할 수 있다. 미리 비우면 순서가 뒤집힌다. 개념도이고 간격은 설정값이다.");
{
  const y0 = lead("상태 점검 = 로드밸런서가 서버에 주기적으로 물어 살아 있는지 확인하는 것. 비운다 = 새 요청을 보내지 않는 것.");
  const ph = 2.0, ax = M + 3.0, ex = W - M - 0.3;
  const panel = (y, title, sub, events, bx, bw, fill) => {
    txt(title, { x: M, y: y + 0.55, w: 2.8, h: 0.4, fontSize: 18, bold: true, color: C.text1 });
    txt(sub, { x: M, y: y + 0.98, w: 2.8, h: 0.6, fontSize: 13 });
    const ay = y + 1.35;
    bar(bx, ay - 0.16, bw, 0.32, fill);
    arrow(ax, ay, ex, ay);
    events.forEach(([x, t]) => { seg(x, y + 0.62, x, ay, { width: 1 }); dotAt(x, ay, 0.14, THEME.colors.dk2);
      txt(t, { x: x - 1.2, y: y + 0.08, w: 2.4, h: 0.5, fontSize: 13, align: "center", valign: "bottom", color: C.text1 }); });
  };
  panel(y0, "상태 점검에만 맡김", "서버가 멈춘 뒤에야 안다", [[ax + 1.6, "① 서버 정지"], [ax + 4.1, "② 점검 실패"], [ax + 6.6, "③ 두 번째 실패\n분배에서 제외"]], ax + 1.6, 5.0, THEME.colors.accent5);
  panel(y0 + ph + 0.15, "미리 비움", "새 요청을 먼저 끊는다", [[ax + 0.8, "④ 비우기"], [ax + 3.6, "⑤ 처리 중인 요청 0"], [ax + 6.0, "⑥ 서버 정지"]], ax + 0.8, 2.8, THEME.colors.accent6);
  const ly = y0 + 2 * ph + 0.3;
  bar(M, ly + 0.06, 0.4, 0.22, THEME.colors.accent5); txt("요청이 실패할 수 있는 구간(최대 4초)", { x: M + 0.5, y: ly, w: 4.2, h: 0.34, fontSize: 13, valign: "middle" });
  bar(M + 5.0, ly + 0.06, 0.4, 0.22, THEME.colors.accent6); txt("새 요청만 멈춘 구간", { x: M + 5.5, y: ly, w: 3.0, h: 0.34, fontSize: 13, valign: "middle" });
}

content(`롤링 패치: 미리 비우고 올린 실제 패치에서 실패 0건`,
  `patch/*/result.json. 초당 10건, 로드밸런서 경유. 12/2에 쌓여 있던 보안 패치를 미리 비운 절차로 올렸다: 커널 6.8.0-147에서 151, 밀린 보안 업데이트 69개에서 0개, ${num(realRolling.total)}건 중 실패 ${realRolling.failed}건. 나머지 미리 비움 실행은 서비스 재시작과 재부팅의 재현이다. 12/1에는 부하 도구가 응답을 기다렸다가 다음 요청을 보내, 서버가 죽은 동안 보낸 요청 자체가 적었다. 12/2에 일정한 간격으로 보내게 고쳤다. 그래서 12/1과 12/2의 실패 수는 서로 비교할 수 없다. 남은 한계: 실제 패치의 롤링 측정은 한 번이고(0건은 실패율이 0이라는 뜻이 아니다), 대신할 서버가 없는 4대의 패치 계획은 없다.`);
{
  const y0 = lead("롤링 패치 = 서버를 한 대씩 패치해 서비스를 멈추지 않는 방법. 비운다 = 로드밸런서가 그 서버로 새 요청을 보내지 않는 것.");
  const seen = {};
  const lab = (p) => {
    const base = `${p.id.slice(4, 6)}/${Number(p.id.slice(6, 8))} ${p.mode === "rolling" ? "미리 비움" : "비우지 않음"}${p.real ? " · 실제 패치" : " · 재현"}`;
    seen[base] = (seen[base] || 0) + 1;
    return patch.filter((q) => q !== p && `${q.id.slice(4, 6)}/${Number(q.id.slice(6, 8))} ${q.mode}${q.real}` === `${p.id.slice(4, 6)}/${Number(p.id.slice(6, 8))} ${p.mode}${p.real}`).length ? `${base} ${"①②③"[seen[base] - 1]}` : base;
  };
  const items = patch.map((p) => ({ label: lab(p), value: p.failed, color: p.mode === "rolling" ? C.accent2 : C.accent1, text: `${p.failed}건 / ${num(p.total)}건` }));
  const av = YB - y0, bh = av - 1.7;
  bars(M, y0, 7.5, items, { title: "실행마다 실패한 요청 수(초당 10건, 로드밸런서를 거쳐 보냄)", labelW: 3.3, rowH: (bh - 0.45) / items.length, valueW: 1.9 });
  txt("12/1에는 부하 도구가 응답을 기다렸다 다음 요청을 보내 실패가 적게 잡혔다. 12/2에 고쳤다.\n두 날의 실패 수는 서로 비교할 수 없다.", { x: M, y: y0 + bh + 0.08, w: 7.5, h: 0.7, fontSize: 13 });
  card(M, YB - 0.8, 7.5, null, `실제 보안 패치를 미리 비우고 적용: ${num(realRolling.total)}건 중 실패 ${realRolling.failed}건(1회)`, { fill: C.accent6, bodyPt: 15, bodyColor: C.text1, h: 0.8 });
  const x = 8.6, w = W - M - x;
  txt("서버 한 대마다 하는 일", { x, y: y0, w, h: 0.3, fontSize: 14, bold: true, color: C.accent3 });
  const steps = ["다른 서버가 요청을 받을 수 있는지 확인", "로드밸런서에서 이 서버를 비운다", "처리 중인 요청이 끝나기를 기다린다", "패치하고 필요하면 재부팅", "상태 점검이 통과할 때까지 대기", "되돌리고 확인한 뒤 다음 서버"];
  const step = (av - 0.4) / steps.length;
  steps.forEach((t, i) => {
    const y = y0 + 0.4 + i * step;
    badge(x, y + (step - 0.42) / 2, i + 1);
    txt(t, { x: x + 0.6, y, w: w - 0.6, h: step - 0.04, fontSize: 14, valign: "middle", color: C.text1 });
  });
}

// ══ 4. 검증과 결론 ════════════════════════════════════════════════════
content("부하 도구가 실패를 적게 센 이유",
  `docs/paper.md 5.9절의 그림. 옛 부하 도구는 응답이 와야 다음 요청을 보냈다. 서버가 응답하지 않으면 제한 시간 2초를 다 기다리고, 그동안 보냈어야 할 요청이 나가지 않는다. 12/2에 정해진 시각에 보내도록 고쳤다. 비우지 않은 재부팅의 재현: ${naiveReplay.failed}건/${num(naiveReplay.total)}건에서 ${naiveNew.failed}건/${num(naiveNew.total)}건. 개념도이고 간격은 실제 비율이 아니다.`);
{
  const y0 = lead("부하 도구 = 시험하는 동안 사용자 대신 요청을 계속 보내고 성공과 실패를 세는 프로그램.");
  const ph = 1.75, ax = M + 3.4, ex = W - M - 0.3, a = ax + 2.6, b = ax + 5.6;
  const panel = (y, title, sub, gapIn) => {
    txt(title, { x: M, y: y + 0.35, w: 3.2, h: 0.4, fontSize: 18, bold: true, color: C.text1 });
    txt(sub, { x: M, y: y + 0.78, w: 3.2, h: 0.6, fontSize: 13 });
    const ay = y + 1.1;
    bar(a, ay - 0.6, b - a, 0.6, THEME.colors.lt2, null);
    arrow(ax, ay, ex, ay);
    for (let x = ax + 0.2; x < ex - 0.3;) {
      if (x >= a && x < b) { txt("✕", { x: x - 0.15, y: ay - 0.5, w: 0.3, h: 0.3, fontSize: 14, bold: true, align: "center", color: C.accent1 }); x += gapIn; }
      else { seg(x, ay - 0.32, x, ay, { width: 1.5 }); x += 0.3; }
    }
  };
  panel(y0, "앞 요청이 끝난 뒤에 보냄", `고치기 전. 실패 ${naiveReplay.failed}건 / ${num(naiveReplay.total)}건`, 1.0);
  panel(y0 + ph + 0.1, "정해진 시각에 보냄", `고친 뒤. 실패 ${naiveNew.failed}건 / ${num(naiveNew.total)}건`, 0.3);
  const ly = y0 + 2 * ph + 0.25;
  seg(M + 0.1, ly + 0.02, M + 0.1, ly + 0.32); txt("성공한 요청", { x: M + 0.3, y: ly, w: 1.6, h: 0.34, fontSize: 13, valign: "middle" });
  txt("✕", { x: M + 2.2, y: ly, w: 0.3, h: 0.34, fontSize: 14, bold: true, align: "center", valign: "middle", color: C.accent1 }); txt("실패한 요청", { x: M + 2.6, y: ly, w: 1.6, h: 0.34, fontSize: 13, valign: "middle" });
  bar(M + 4.6, ly + 0.06, 0.4, 0.22, THEME.colors.lt2, null); txt("서버가 응답하지 않는 구간", { x: M + 5.1, y: ly, w: 3.4, h: 0.34, fontSize: 13, valign: "middle" });
  takeaway("측정 도구도 의심해야 한다. 도구를 고치자 같은 실험의 실패 수가 달라졌다.", ly + 0.5);
}

pres.addSection({ title: "검증과 결론" }); section = "검증과 결론";
content("교차 검토: 숫자는 맞았고, 결함은 더 있었다",
  "12/2에 영역을 넷으로 나눠(프로비저닝·패치, 백업·복구, 관측성·알림, 하드닝·보안) 코드, 문서, 결과 파일, 실행 중인 시스템을 읽기 전용으로 대조했다. 검토자는 작업 과정을 모르는 별도의 AI 세션이고 문서의 결론을 주지 않았다. 제3자 감사가 아니다(문서에서는 '독립 감사'라고 불렀다). 높음 등급은 없었다. 문서의 틀린 서술도 여럿 나왔고, 초기 결과 파일 4개에는 손으로 고친 이력이 있어 기록으로 남겼다(docs/paper.md 10.4·10.5절). 실행 수(14, 4, 4)는 검토 시점의 값이다. 영향이 큰 발견은 원자료와 시스템에서 한 번 더 확인했다. 전체 목록은 docs/paper.md 10.4절. 오른쪽은 발견 당시의 상태이고 조치는 다음 장에 있다.");
{
  const y0 = lead("교차 검토 = 작업 과정과 결론을 모르는 별도의 AI 검토 세션 넷에게 코드, 문서, 원자료만 주고 다시 따지게 한 것. 제3자 감사는 아니다.");
  const h = YB - y0 - 0.68;
  twoCols(y0, h, [
    ["원자료와 일치한 것(검토 시점)", C.accent6, C.accent2, ["장애 주입 14개 실행의 손실, RPO, 복구 시간(RTO)", "알림 훈련 4개 실행의 통지 수와 감지 시간", "패치 훈련 4개 실행의 요청과 실패 건수", "배포된 상태가 Git에 있는 코드와 같다", "코드와 결과 파일에서 비밀값을 찾지 못했다"]],
    ["검토와 재측정에서 찾은 결함", C.accent5, C.accent1, ["DB 서버가 죽으면 원인 알림이 울리지 않았다", "패치 사전 점검이 비워진 서버를 정상으로 셌다", "실제 패치를 미리 비우고 올린 측정이 없었다", "부하 도구가 장애 중 실패를 적게 잡았다", "복구 절차가 DB를 멈춘 뒤에야 입력을 검사했다", "네트워크 장치에 보안 설정이 일부만 걸려 있었다"]],
  ], { pt: 14 });
  takeaway("스스로 한 검증은 자기 가정을 의심하지 못한다. 그래서 결론을 모르는 AI 검토 세션에 따로 맡겼다.", y0 + h + 0.2);
}

content("검토 뒤 수정: 대부분은 다시 고장 내서 확인했다",
  `근거는 docs/reports/audit/20261202-fixes/와 docs/paper.md 5.11절. DB 서버 정지 훈련: 전에는 원인 알림(PostgresDown)이 오지 않고 통지 ${vmBefore.firing}건, 후에는 ${vmAfter.latency}초에 도착하고 통지 ${vmAfter.firing}건. 삭제 시나리오: 12/1 실행에서 응답받고 사라진 주문은 ${deleteLost}건이었고 그중 5건은 삭제 전 주문이었다. 고친 뒤에는 목표 시각 전 ${del2.acked_before_boundary}건 중 손실 ${del2.lost_acked_orders}건, 사라진 ${del2.acked_missing_total}건은 모두 복구 시작 뒤의 주문이다. 모든 수정을 그렇게 확인한 것은 아니다. 확인하지 않은 것: 새 규칙 셋이 실제로 울리는지, 로그 중복 문서 수의 전후, 드리프트 훈련을 중간에 죽였을 때의 복구.`);
table(M, Y0, CW, [{ title: "결함", w: 0.34 }, { title: "고친 것", w: 0.32 }, { title: "고친 뒤 확인한 결과", w: 0.34 }], [
  ["DB 서버가 죽으면 원인 알림이 없다", "지표 수집이 끊긴 것도 알림 조건에 넣었다", `전: 알림 없음 → 후: ${vmAfter.latency}초에 도착`],
  ["사전 점검이 비워진 서버를 정상으로 센다", "살아 있는지와 비워져 있는지를 함께 본다", "한 대를 비운 채 실행하면 첫 작업에서 멈춘다"],
  ["실제 패치의 롤링 측정이 없다", "밀린 보안 패치를 롤링으로 적용했다", `${num(realRolling.total)}건 중 실패 ${realRolling.failed}건. 밀린 69개 → 0개`],
  ["부하 도구가 실패를 적게 잡는다", "일정한 간격으로 요청을 보내게 했다", `비우지 않은 재부팅: ${naiveReplay.failed}건/${num(naiveReplay.total)}건 → ${naiveNew.failed}건/${num(naiveNew.total)}건`],
  ["복구가 DB를 멈춘 뒤 입력을 검사한다", "멈추기 전에 형식과 백업을 검사한다", "잘못된 입력 5가지 모두 DB를 멈추기 전에 실패"],
  ["네트워크 장치에 보안 설정이 일부만 걸렸다", "네트워크 장치마다 값을 직접 넣는다", "6대에서 값 확인. 웹 2대는 재부팅 뒤에도 유지"],
], { pt: 12, h: YB - Y0 - 0.5 });
txt("확인하지 못한 것: 새로 넣은 알림 규칙 셋이 실제로 울리는지, 로그 중복 건수의 전후, 드리프트 훈련을 중간에 멈췄을 때의 복구.", { x: M, y: YB - 0.34, w: CW, h: 0.3, fontSize: 14, color: C.text1 });

content("서로 다른 도구에서 같은 모양의 문제가 되풀이됐다",
  "docs/paper.md 6.2절. 설정과 동작의 차이: 005, 007, ufw 충돌, eth0 하드닝. 끝나지 않는 작업: 006, 008(패키지 서버 장애로 멈춘 첫 부팅). 실패 경로: 004(시점 복구의 시각 형식), 006, 검증기 시험, 드리프트 훈련. 한 번의 측정: 손실 0건이 나온 우연, 감지 시간 14초 변동. 아래층부터: 001, 003(DNS가 아니라 꺼진 네트워크 장치), 008. 재측정에서 하나 더: 측정 도구도 의심한다(부하 도구를 고치자 같은 실험의 실패율이 약 1%에서 약 6%로 올랐다).");
{
  const cards = [["설정했다와 동작한다는 다르다", "WAL 전송 주기, 감사 규칙, 보안 설정값 모두\n파일은 맞았지만 실제 동작은 달랐다"],
                 ["끝나지 않는 작업이 실패보다 어렵다", "멈춘 백업은 실패로 기록되지 않았다. 기다리는 쪽이 제한 시간을 정해야 한다"],
                 ["실패 경로는 실패시켜 봐야 안다", "백업 실패 처리, 복구 절차의 입력 검사, 검증기 자신까지 일부러 실패시켰다"],
                 ["한 번의 측정은 우연이다", "손실 0건은 우연이었고, 같은 설정의 감지 시간도 다시 재면 14초 달랐다"],
                 ["증상이 난 층이 아니라 아래층부터", "'권한 없음'의 원인은 파일 권한이 아니라\n그 아래의 AppArmor였다"],
                 ["측정 도구도 의심한다", "부하 도구를 고치자 같은 실험의 실패율이\n약 1%에서 약 6%로 올랐다"]];
  const cw = (CW - 0.6) / 3, ch = (YB - Y0 - 0.3) / 2;
  cards.forEach(([h, d], i) => {
    const x = M + (i % 3) * (cw + 0.3), y = Y0 + Math.floor(i / 3) * (ch + 0.3);
    box(x, y, cw, ch);
    badge(x + 0.25, y + 0.25, i + 1);
    txt(h, { x: x + 0.25, y: y + 0.8, w: cw - 0.5, h: 0.62, fontSize: 16, bold: true, color: C.text1 });
    txt(d, { x: x + 0.25, y: y + 1.45, w: cw - 0.5, h: ch - 1.6, fontSize: 13 });
  });
}

content("선언, 상태, 동작: 점검마다 보는 층이 다르다",
  "docs/paper.md 6.2절의 그림. 멱등성 검사와 드리프트 점검은 선언(코드와 설정 파일)과 상태(서버의 실제 값)를 비교한다. 동작(장애 때의 결과)은 동작 확인과 장애 훈련으로만 드러난다. WAL 보관 주기 문제(005)는 선언과 상태가 맞는데 동작이 달랐던 경우다. 드리프트 점검은 코드에 없는 추가를 보지 못한다.");
{
  const nx = M + 1.4, nw = 4.4, nh = 1.15, g = 0.45, rx = nx + nw + 0.5, rw = W - M - rx;
  [["선언", "코드 · 설정 파일", "무엇이어야 하는가", false], ["상태", "서버의 실제 값", "지금 무엇인가", false], ["동작", "장애 때의 결과", "고장 나면 어떻게 되는가", true]].forEach(([n, t, sub, hl], i) => {
    const y = Y0 + i * (nh + g);
    txt(n, { x: M, y, w: 1.2, h: nh, fontSize: 20, bold: true, valign: "middle", color: C.text1 });
    node(nx, y, nw, nh, t, sub, hl ? { fill: C.accent6, line: THEME.colors.accent2, titlePt: 17, subPt: 13 } : { titlePt: 17, subPt: 13 });
    if (i < 2) seg(nx + nw / 2, y + nh, nx + nw / 2, y + nh + g);
  });
  card(rx, Y0, rw, "멱등성 검사 · 드리프트 점검", "선언과 상태를 비교한다.\n코드에 없는 것이 새로 생기면 보지 못한다", { h: 2 * nh + g, titlePt: 17, bodyPt: 15 });
  card(rx, Y0 + 2 * (nh + g), rw, "동작 확인 · 장애 훈련", "실제로 요청을 보내고 고장을 낸다", { h: nh, bodyPt: 14, titlePt: 16, fill: C.accent6, titlePt: 17, bodyPt: 15, bodyColor: C.text1 });
  takeaway("설정 파일과 서버의 값이 맞아도 동작은 다를 수 있다. 그래서 점검을 겹쳐 뒀다.", Y0 + 3 * nh + 2 * g + 0.3);
}

content("공고가 요구하는 업무와 이 프로젝트의 대응",
  "토스뱅크 Infrastructure Operations Engineer 공식 공고(신입 또는 경력 3년 이하, 2026-12-02 확인)의 업무 세 묶음을 요약한 것이다. 원문은 toss.im 채용 페이지. 오른쪽은 이 환경에서 실제로 해 본 것이고 근거는 docs/paper.md 1.1절의 표에 장 번호로 적었다. 호스트 한 대의 실습 환경이며, 프라이빗 클라우드의 구성 요소 가운데 가상화·저장소·코드 관리 계층을 다뤄 본 것이다.");
table(M, Y0, CW, [{ title: "공고의 업무(요약)", w: 0.42 }, { title: "이 프로젝트에서 한 것", w: 0.58 }], [
  ["서버·가상화 환경의 점검, 패치, 보안 설정, 장애 대응", `VM 6대를 코드로 만들고 보안 설정을 강화.\n실제 보안 패치를 한 대씩 비우고 올려 ${num(realRolling.total)}건 중 실패 ${realRolling.failed}건(1회)`],
  ["백업·복구 운영, 복구 테스트로 복원 검증,\n실패 원인 분석", `최신 백업을 격리 VM에 복원해 6개 항목을 자동 검증(${restore.n}회 통과).\n장애를 내서 잃는 데이터의 시간 폭을 측정(${range(rpo(chaos.s10))}초)`],
  ["지표·로그로 이상 징후 파악,\n원인 분석과 재발 방지", `정한 장애 5종에서 기대한 알림 ${alerts.expected}건(7종)이 모두 도착.\n문제 8건을 확인한 것, 원인, 배운 점까지 기록`],
  ["Python·Shell·Ansible로 반복 업무 자동화,\n절차 표준화", "명령 한 줄로 전체 생성. 복구 검증, 장애 주입, 드리프트 점검,\n롤링 패치를 스크립트와 플레이북으로 만듦"],
  ["모니터링 지표·알림 개선,\n불필요한 알림 축소", `같은 장애에서 나간 통지 ${alerts.totalBefore}건 → ${alerts.totalAfter}건.\n원인을 알리는 알림은 빠지지 않음(누락 ${alerts.missed}건)`],
  ["프라이빗 클라우드 전환 중 새 환경의\n운영 절차와 복구 방식 검증", "오픈소스만으로 한 호스트에 구성하고, 새 환경의 절차를 고장 실험으로\n검증하는 방법을 연습함. 전환 작업 자체는 해 보지 않음"],
], { pt: 13 });

content("자격·우대 항목의 근거와, 보여 주지 못하는 것",
  "자격 요건과 우대 사항은 공식 공고를 요약한 것이다. AI 항목: 구현과 문서 작성에 AI 코딩 도구를 썼고, 그 결과를 결론을 모르는 별도의 AI 검토 세션에게 다시 따지게 해 결함을 고치고 다시 쟀다. 서비스 자체에는 AI 기능이 없다. 복구 검증은 백업 사본이 같은 호스트에 있어 재해 복구(DR) 훈련은 아니다. 보여 주지 못하는 것은 숨기지 않고 적었다.");
{
  const lw = 7.4, av = YB - Y0 - 0.42 + 0.1;
  txt("공고의 항목 → 근거", { x: M, y: Y0, w: lw, h: 0.3, fontSize: 14, bold: true, color: C.accent2 });
  const items = [["Linux에서 시스템 상태 파악", "문제 8건 기록의 '확인한 것' 절"], ["가상화·스토리지·데이터 보호", "직접 구성하고 고장 내 봄"], ["원인을 찾고 해결 과정을 설명", "현상 → 확인 → 원인 → 해결 → 배운 점"],
                 ["코드로 인프라 관리(우대)", "멱등성 검사와 드리프트 점검까지"], ["모니터링·로그 환경 개선(우대)", "알림 개선의 전후를 같은 훈련으로 측정"], ["복구 검증(우대)", "격리 복원 검증과 장애 주입 실험"],
                 ["운영 기록과 검증 결과 관리", "실험마다 원자료와 리포트를 파일로 남김"], ["새 도구의 적용 가능성 검토", "저장소 대안을 비교해 Ceph로 교체"],
                 ["AI 도구 활용과 결과 검토(우대)", "AI로 만든 것을 교차 검토로 다시 따짐"]];
  const step = av / items.length;
  items.forEach(([a, b], i) => {
    const y = Y0 + 0.42 + i * step;
    box(M, y, lw, step - 0.1, C.accent6);
    txt(a, { x: M + 0.2, y, w: 3.2, h: step - 0.1, fontSize: 13, bold: true, valign: "middle", color: C.text1 });
    txt(b, { x: M + 3.5, y, w: lw - 3.7, h: step - 0.1, fontSize: 13, valign: "middle", color: C.text1 });
  });
  const x = M + lw + 0.4, w = W - M - x;
  txt("보여 주지 못하는 것", { x, y: Y0, w, h: 0.3, fontSize: 14, bold: true, color: C.accent1 });
  const gaps = ["실서비스 운영이 아니다. 부하가 초당 5~10건인\n호스트 1대의 실습 환경이다", "물리 서버 하드웨어, 금융권 운영과 규제에 따른\n감사 대응, 변경 승인 절차는 다루지 않았다", "상용 장비에서 오픈소스로 옮기는 전환 작업과\n재해 복구(DR) 훈련은 해 보지 않았다", "며칠 이상의 지속 운영과, 여러 사람이\n함께 운영하는 협업은 이 자료로 보일 수 없다"];
  const gs = av / gaps.length;
  gaps.forEach((t, i) => card(x, Y0 + 0.42 + i * gs, w, null, t, { fill: C.accent5, bodyPt: 13, bodyColor: C.text1, h: gs - 0.1 }));
}

dark("DARK_CONTENT", "한계: 호스트 한 대, 적은 측정 횟수, 사람에게 가지 않는 알림", null,
  "docs/paper.md 6.3절과 7장. 야간 자동 실행(복구 검증 04:30, 드리프트 점검 05:30 KST)은 12/2에 켰고 예정 시각에 스스로 도는 것은 아직 보지 못했다. 웹 서버의 자동 보안 업데이트는 껐다. 대가: 웹 서버의 패치는 사람이 롤링 절차를 돌려야 올라간다. 근본 원인을 확인하지 못한 두 문제는 트러블슈팅 005(재시작 뒤 WAL 미전송)와 003(이미지 빌드 중 네트워크 꺼짐)이다.");
{
  const cw = (CW - 0.6) / 2;
  const cols = [["한계", ["호스트가 한 대다. 죽으면 전부 함께 죽는다", "백업 사본이 한 곳뿐이고 통신이 암호화되지 않는다", "알림은 파일에 기록될 뿐 사람에게 가지 않는다", "초당 5~10건의 부하, 조건마다 1~6회의 장애 실험이다", "두 문제는 근본 원인을 확인하지 못하고 우회했다"]],
                ["다음 단계", ["백업 사본을 호스트 밖에 하나 더 둔다", "알림을 사람에게 보내는 경로를 붙인다", "새로 넣은 알림 규칙 셋을 실제로 울려 본다", "대신할 서버가 없는 4대의 패치 절차를 만든다", "알림 훈련을 반복해 감지 시간의 범위를 잰다"]]];
  cols.forEach(([h, items], i) => {
    const x = M + i * (cw + 0.6);
    txt(h, { x, y: Y0, w: cw, h: 0.45, fontSize: 22, bold: true, color: i === 0 ? C.accent3 : C.text1 });
    items.forEach((t, k) => {
      const y = Y0 + 0.9 + k * 1.0;
      badge(x, y + 0.04, k + 1, C.accent3);
      txt(t, { x: x + 0.65, y: y - 0.1, w: cw - 0.65, h: 0.7, fontSize: 16, valign: "middle", color: C.text1 });
    });
  });
}

if (problems.length) { console.error(problems.join("\n")); process.exit(1); }
pres.writeFile({ fileName: OUT }).then(async () => {
  if (process.env.APPLY_THEME) await require(process.env.APPLY_THEME).applyTheme(OUT, THEME);
  console.log(`생성: ${path.relative(ROOT, OUT)}${process.env.APPLY_THEME ? "" : " (테마 색 미적용: APPLY_THEME 없음)"}`);
});
