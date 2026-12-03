// 발표 자료 생성기. docs/paper.md(감사와 수정, 재측정을 반영한 판)의 내용을 도해로 옮긴다.
// 도해 전용 덱이다(2026-12-03 사용자 지시): 슬라이드에는 이름표만 쓰고 설명 문장은 발표자 노트(addNotes)에 둔다.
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
// 복구 검증 횟수의 기준: run_id가 RESTORE_CUTOFF 이하인 정상 실행(주입 시험 제외). 보고서(docs/paper.md)와 같은 집합을 쓴다.
// 그 뒤의 야간 실행이 늘어도 발표와 보고서의 횟수가 어긋나지 않게 고정한다.
const RESTORE_CUTOFF = "20261203-000936";
const RESTORE_CUTOFF_LABEL = "12/3 00:09";
function loadRestore() {
  const dir = path.join(REPORTS, "restore-verify");
  const t0 = fs.readdirSync(dir).filter((f) => /^\d{8}-\d{6}\.json$/.test(f) && f.slice(0, 15) <= RESTORE_CUTOFF)
    .map((f) => readJson(`restore-verify/${f}`)).filter((r) => !r.injected_fault);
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
// 알림 한 건의 시간축(기준선 훈련의 앱 정지 1건): 장애 → 알림 발생 시각(startsAt) → 통지 도착
function loadAlertTimeline() {
  const d = "alerts/20261201-120034-baseline";
  const sc = readLines(`${d}/scenarios.jsonl`).find((s) => s.name === "app-down");
  const n = readLines(`${d}/notifications.jsonl`).find((x) => x.status === "firing" && x.group_labels.alertname === "ServiceProbeFailed");
  const starts = Date.parse(n.alerts[0].starts_at) / 1000;
  const r1 = (v) => Math.round(v * 10) / 10;
  return { startsAt: r1(starts - sc.t_inject), notified: r1(n.received_at - sc.t_inject) };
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
const alertTl = loadAlertTimeline();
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
    { text: { text: "Infra Failure Drill · 2026-12-03", options: { x: M, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: C.accent3, margin: 0 } } },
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
    flipH: x2 < x1, flipV: y2 < y1, line: { color: o.color || (o.conn ? THEME.colors.accent3 : THEME.colors.dk2), width: o.width || 1.5,
      endArrowType: o.conn ? "arrow" : "triangle", dashType: "solid" }, objectName: `arrow-${++seq}` });
  if (label) {
    const lx = o.lx !== undefined ? o.lx : Math.min(x1, x2), lw = o.lw || Math.abs(x2 - x1);
    if (horiz) txt(label, { x: lx, y: o.below ? y1 + 0.04 : y1 - 0.3, w: lw, h: 0.26, fontSize: 12, align: "center", color: C.accent3 });
    else txt(label, { x: o.left ? x1 - 0.12 - (o.labelW || 2.2) : x1 + 0.12, y: (y1 + y2) / 2 - 0.13, w: o.labelW || 2.2, h: 0.26, fontSize: 12,
      align: o.left ? "right" : "left", color: C.accent3 });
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
    // 속 빈 막대(비교하지 않는 값). 점선은 막힌 길에만 쓰므로 실선 테두리로 그린다.
    if (it.outline) cur.addShape(pres.ShapeType.rect, { x: x + lw, y: yy + rh * 0.18, w: len, h: rh * 0.64, fill: { type: "none" }, line: { color: THEME.colors.accent3, width: 2 }, objectName: `bar-${++seq}` });
    if (it.inside) txt(it.text, { x: x + lw + 0.1, y: yy, w: len - 0.2, h: rh, fontSize: pt, bold: true, align: "right", valign: "middle", color: C.background1 });
    else if (o.fixedValue) txt(it.text, { x: x + lw + bw + 0.1, y: yy, w: vw, h: rh, fontSize: pt, bold: true, valign: "middle", color: it.textColor || C.text1 });
    else txt(it.text, { x: x + lw + len + 0.1, y: yy, w: vw + bw - len, h: rh, fontSize: pt, bold: true, valign: "middle", color: it.textColor || C.text1 });
    it._y = yy;
    yy += rh;
  });
  cur.addShape(pres.ShapeType.line, { x: x + lw, y: y0, w: 0, h: yy - y0, line: { color: THEME.colors.dk2, width: 1 }, objectName: `axis-${++seq}` });
  // 기준선(설정값 등)을 그릴 수 있게 값 → x 좌표 변환을 남긴다
  bars.last = { xOf: (v) => x + lw + (v / max) * bw, y0, rh, bottom: yy };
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
// 발표자 노트는 모든 장을 만든 뒤에 단다. 앞쪽 장의 노트가 뒤쪽 "복구 흐름" 장의 번호(flowRef)를 가리킬 수 있게 하려는 것이다.
let slideNo = 0;
const noteQueue = [];
function content(title, notes) {
  cur = pres.addSlide({ masterName: "CONTENT", sectionTitle: section }); curDark = false; curTitle = title; slideNo++;
  if (need(title, CW, 28) > 0.6) fail(`제목이 한 줄을 넘는다: ${title}`);
  cur.addText(title, { placeholder: "title" });
  noteQueue.push([cur, notes]);
}
function dark(master, title, bodyText, notes) {
  cur = pres.addSlide({ masterName: master, sectionTitle: section }); curDark = true; curTitle = title; slideNo++;
  cur.addText(title, { placeholder: "title" });
  if (bodyText) cur.addText(bodyText, { placeholder: "body" });
  noteQueue.push([cur, notes]);
}
// 복구 흐름 장의 번호. flowRef("a")를 노트에 쓰면 다 만든 뒤 "N장"으로 바뀐다.
const FLOWNO = {};
const flowRef = (...ks) => ` 복구 흐름은 ${ks.length === 1 ? `⟦flow:${ks[0]}⟧` : ks.map((k) => `⟦flow:${k}⟧(${k})`).join(", ")}.`;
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

// ── 도해 전용 공통 도우미 ─────────────────────────────────────────────
// 덱 전체가 도해 전용이다(2026-12-03 사용자 지시). 슬라이드에는 이름표만 쓰고 설명 문장은 발표자 노트에 둔다.
const KIND = { ok: () => [C.accent6, THEME.colors.accent2], ng: () => [C.accent5, THEME.colors.accent1] };
function chip(x, y, w, h, label, kind, o = {}) {
  const [fill, line] = KIND[kind] ? KIND[kind]() : [C.background1, THEME.colors.dk2];
  node(x, y, w, h, label, o.sub || null, { fill, line, titlePt: o.pt || 15, subPt: o.subPt || 13, lineW: o.lineW, dash: o.dash, align: o.align });
}
function head(x, y, w, label, color) {
  txt(label, { x, y, w, h: 0.32, fontSize: 15, bold: true, color: color || C.accent3 });
}
function laneLabel(x, y, w, h, label) {
  box(x, y, w, h, C.text2);
  txt(label, { x, y, w, h, fontSize: 17, bold: true, align: "center", valign: "middle", color: C.background1 });
}
// 큰 숫자 타일: 위에 이름표, 가운데 값, 아래 작은 이름표
function stat(x, y, w, h, label, value, unit, sub, kind) {
  const [fill] = KIND[kind] ? KIND[kind]() : [C.background2];
  box(x, y, w, h, fill);
  txt(label, { x: x + 0.2, y: y + 0.12, w: w - 0.4, h: 0.32, fontSize: 15, bold: true, color: C.accent3 });
  big(x + 0.2, y + 0.45, w - 0.4, h - 0.45 - (sub ? 0.42 : 0.1), value, unit, { pt: o_pt(h) });
  if (sub) txt(sub, { x: x + 0.2, y: y + h - 0.42, w: w - 0.4, h: 0.32, fontSize: 14, color: C.text1 });
}
function o_pt(h) { return h >= 1.9 ? 40 : h >= 1.4 ? 32 : 26; }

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
// 선의 약속(덱 앞쪽 "그림 읽는 법" 장에서 정한다. 보고서 그림과 같다):
//   진한 실선 + 채운 화살촉(triangle) = 데이터·요청·차례가 가는 쪽
//   회색 실선 + 속 빈 화살촉(arrow)  = 연결을 거는 쪽(필요한 장에만)
//   점선 + ✕ = 막힌 길(점선 선은 이 뜻으로만 쓴다)
// 화살표 종류가 둘 다 나오는 장에는 작은 범례를 단다.
function arrowKey(x, y, vertical) {
  const dx = vertical ? 0 : 1.5, dy = vertical ? 0.38 : 0;
  arrow(x, y + 0.15, x + 0.5, y + 0.15); txt("데이터", { x: x + 0.6, y, w: 0.8, h: 0.3, fontSize: 12, valign: "middle", color: C.accent3 });
  arrow(x + dx, y + dy + 0.15, x + dx + 0.5, y + dy + 0.15, null, { conn: true });
  txt(vertical ? "연결" : "연결 거는 쪽", { x: x + dx + 0.6, y: y + dy, w: vertical ? 0.7 : 1.5, h: 0.3, fontSize: 12, valign: "middle", color: C.accent3 });
}

// ══ 1. 개요와 배경 ════════════════════════════════════════════════════
pres.addSection({ title: "개요와 배경" }); section = "개요와 배경";
dark("DARK", "설정했다와 동작한다 사이",
  `KVM 호스트 1대 · VM 6대\n프로비저닝 · 백업 · 복구 검증 · 관측 · 하드닝 · 롤링 패치\n복구 검증 ${restore.n}/${restore.n} 통과 · 측정 RPO(잃은 데이터의 시간 폭) ${range(rpo(chaos.s10))}초 · 10초 주기 ${chaos.s10.length}회\n\nInfra Failure Drill · 2026-12`,
  "토스뱅크 Infrastructure Operations Engineer 공고를 겨냥한 실습 프로젝트다. 가상 서버 6대의 구축, 백업, 복구, 감시, 패치를 자동화하고 일부러 고장 내서 실제로 되는지 쟀다. "
  + "서버 생성(프로비저닝), 백업과 복구 검증, 감시(관측), 보안 설정 강화(하드닝), 무중단 패치를 한 사이클로 다뤘다. 전체 내용은 docs/paper.md에 있다. 호스트 한 대의 실습 환경이며 실서비스가 아니다. "
  + `표지의 숫자: 최신 백업을 격리 VM에 복원한 자동 검증이 정상 실행 ${restore.n}회 모두 통과했다(${RESTORE_CUTOFF_LABEL} 실행까지). 데이터 디스크를 잃었을 때 잃은 데이터의 시간 폭(측정 RPO, Recovery Point Objective)은 WAL 보관 주기 10초에서 ${chaos.s10.length}회 재어 ${range(rpo(chaos.s10))}초였다. `
  + "이 덱은 도해 전용이다. 슬라이드에는 이름표만 있고, 설명은 각 장의 발표자 노트에 있다.");

content("배경: 있다 ≠ 된다",
  "백업이 있다는 것과 복구된다는 것, 알림 규칙이 있다는 것과 장애 때 알림이 온다는 것, 설정 파일이 있다는 것과 실제로 적용돼 있다는 것은 다른 사실이다. 이 차이를 실험으로 메우는 것이 목표였다. "
  + "세 가지 원칙: ① 전부 코드로 만든다. 명령 한 줄(make up)로 전체가 올라오고, 다시 실행해도 바뀌는 것이 없다. ② 일부러 고장 낸다. 핵심 주장마다 그것을 깨뜨리는 실험을 만들고 결과를 파일로 남긴다. "
  + "③ 잰 것만 쓴다. 추정은 추정이라고 쓰고, 확인하지 않은 것은 한계에 적는다. 운영 사이클: 서버를 만들고, 데이터를 지키고, 감시하고, 고쳐 가는 한 바퀴.");
{
  const rh = 1.2, step = 1.6, ty = Y0 + 0.5;
  head(M, Y0, 6, "서로 다른 사실");
  [["백업이 있다", "복구된다"], ["알림 규칙이 있다", "알림이 온다"], ["설정 파일이 있다", "적용돼 있다"]].forEach(([a, b], i) => {
    const y = ty + i * step;
    node(M, y, 2.75, rh, a, null, { titlePt: 18 });
    txt("≠", { x: M + 2.75, y, w: 0.7, h: rh, fontSize: 30, bold: true, align: "center", valign: "middle", color: C.accent1 });
    node(M + 3.45, y, 2.75, rh, b, null, { titlePt: 18 });
  });
  const x = 7.4, w = W - M - x;
  head(x, Y0, w, "원칙");
  [["코드로 만든다", "make up 한 줄"], ["일부러 고장 낸다", "실험마다 결과 파일"], ["잰 것만 쓴다", "추정은 추정으로"]].forEach(([h, d], i) => {
    const y = ty + i * step;
    box(x, y, w, rh, C.background1, { line: THEME.colors.dk2 });
    badge(x + 0.3, y + (rh - 0.42) / 2, i + 1);
    cur.addText([{ text: h, options: { fontSize: 19, bold: true, color: C.text1, breakLine: true } }, { text: d, options: { fontSize: 14, color: C.text2 } }],
      { isTextBox: true, x: x + 0.95, y, w: w - 1.1, h: rh, margin: 0, valign: "middle", align: "left", objectName: `principle-${++seq}` });
  });
}

content("운영 사이클",
  "docs/paper.md 1장의 운영 사이클 그림. 일곱 영역을 순서대로 다뤘고, 각 영역은 앞 영역이 남긴 한계에서 출발했다. 영역을 따로 만든 것이 아니라 앞에서 드러난 한계가 다음 영역의 과제가 됐다. "
  + "① 프로비저닝이 남긴 것: 다시 만들 수 없는 DB 데이터. ② 백업이 남긴 것: 복원해 본 적 없는 백업. "
  + "③ 복구 검증이 남긴 것: 사람이 늘 지켜봐야 할 사실 3가지. 멈춘 백업은 실패로 기록되지 않는다, DB를 재시작하면 한동안 WAL이 저장소로 올라가지 않는다, 내려간 저장 디스크(OSD)는 스스로 돌아오지 않는다. 그래서 관측(④)이 필요했다. "
  + "④ 관측이 남긴 것: 장애 하나에 통지 5건. ⑥ 하드닝이 남긴 것: 밀린 보안 업데이트. 알림 개선(⑤)과 하드닝(⑥) 사이에는 그런 연결이 없다.");
{
  const nw = 1.5, g = (CW - 7 * nw) / 6, nh = 1.45, y0 = Y0 + 0.3;
  [["① 프로비저닝", null], ["② 백업", null], ["③ 복구 검증", "장애 주입"], ["④ 관측", null], ["⑤ 알림 개선", null], ["⑥ 하드닝", "드리프트 점검"], ["⑦ 롤링 패치", null]].forEach(([t, sub], i) => {
    const x = M + i * (nw + g);
    node(x, y0, nw, nh, t, sub, { titlePt: 15, subPt: 13 });
    if (i < 6) arrow(x + nw, y0 + nh / 2, x + nw + g, y0 + nh / 2);
  });
  const cy = y0 + nh + 0.95, cw = (CW - 4 * 0.25) / 5, ch = 1.9;
  head(M, cy - 0.45, CW, "다음 영역에 넘긴 과제");
  [["① → ②", "DB 데이터"], ["② → ③", "복원해 본 적 없는 백업"], ["③ → ④", "감시할 사실 3\n백업이 멈춤\nWAL이 안 올라감\n디스크가 안 돌아옴"], ["④ → ⑤", "장애 1 = 통지 5"], ["⑥ → ⑦", "밀린 보안 업데이트"]].forEach(([h, d], i) => {
    chip(M + i * (cw + 0.25), cy, cw, ch, h, null, { sub: d, pt: 19, subPt: i === 2 ? 14 : 15 });
  });
}

content("그림 읽는 법",
  "이 덱의 모든 그림이 지키는 약속이다. 보고서(docs/paper.md)의 그림도 같은 약속을 쓴다. 둥근 알약 모양은 이벤트(일을 일으키는 계기: 시각, 명령, 장애)이고 네모는 그 이벤트가 부르는 처리다. 처리 상자는 위에 하는 일(일반 이름)을, 아래에 제품 이름을 쓴다. 제품 이름을 몰라도 위 줄만 읽으면 흐름이 이어진다. "
  + "선은 세 가지다. 진한 실선에 꽉 찬 화살촉은 데이터나 요청이 가는 쪽이고, 차례(①→②)도 이것으로 잇는다. 회색 실선에 속 빈 화살촉은 연결을 거는 쪽(누가 먼저 접속하는가)이며 꼭 필요한 장에만 쓴다. 예를 들어 지표 저장소는 각 서버에 접속해(연결: 저장소 → 서버) 지표를 가져온다(데이터: 서버 → 저장소). 둘의 방향이 같으면 데이터 화살표 하나만 그린다. "
  + "점선은 막힌 길 하나의 뜻으로만 쓰고 끝에 ✕를 단다. 굵은 테두리는 다시 만들 수 없는 상태(운영 DB의 데이터)에만 쓴다. 강조하려고 굵게 그리지 않는다. 점선 테두리 상자는 필요할 때만 있는 것(복구 검증 때만 만드는 VM, 검증 중에만 여는 통로)이다. "
  + "색도 세 가지다. 청록은 통과, 해 본 것, 해결이다. 주황은 문제, 해 보지 않은 것, 한계다. 회색·흰색은 중립(설명, 다음 단계)이다.");
{
  const cw = (CW - 0.6) / 2, sw = 2.5, rh = 0.7, n = 6, g = (YB - Y0 - n * rh) / (n - 1);
  const items = [
    [(x, y) => evt(x, y, sw, rh, "이벤트"), "둥근 = 계기 (시각 · 명령 · 장애)"],
    [(x, y) => node(x, y, sw, rh, "하는 일", "제품 이름", { titlePt: 15, subPt: 12 }), "네모 = 처리 · 위 일반 이름 / 아래 제품"],
    [(x, y) => arrow(x + 0.1, y + rh / 2, x + sw - 0.1, y + rh / 2, null, { width: 2.25 }), "진한 실선 ▶ = 데이터 · 요청 · 차례"],
    [(x, y) => arrow(x + 0.1, y + rh / 2, x + sw - 0.1, y + rh / 2, null, { conn: true, width: 2.25 }), "회색 실선 > = 연결을 거는 쪽"],
    [(x, y) => { seg(x + 0.1, y + rh / 2, x + sw - 0.5, y + rh / 2, { dash: true, color: THEME.colors.accent1 }); blocked(x + sw - 0.3, y + rh / 2); }, "점선 ✕ = 막힌 길 (점선은 이 뜻만)"],
    [(x, y) => [1, 2, 3].forEach((k, j) => badge(x + 0.3 + j * 0.7, y + (rh - 0.42) / 2, k)), "① ② ③ = 일어나는 차례"],
    [(x, y) => node(x, y, sw, rh, "운영 DB", null, { titlePt: 16, lineW: 3 }), "굵은 테두리 = 다시 못 만드는 상태만"],
    [(x, y) => node(x, y, sw, rh, "복원 VM", null, { titlePt: 16, dash: true }), "점선 테두리 = 필요할 때만 있음"],
    [(x, y) => chip(x, y, sw, rh, "통과 · 해결", "ok", { pt: 16 }), "청록 = 통과 · 해 본 것 · 해결"],
    [(x, y) => chip(x, y, sw, rh, "문제 · 한계", "ng", { pt: 16 }), "주황 = 문제 · 안 해 본 것 · 한계"],
    [(x, y) => chip(x, y, sw, rh, "설명 · 다음 단계", null, { pt: 15 }), "회색 · 흰색 = 중립"],
    [(x, y) => { node(x, y, sw * 0.42, rh, "A", null, { titlePt: 15 }); node(x + sw * 0.58, y, sw * 0.42, rh, "B", null, { titlePt: 15 }); arrow(x + sw * 0.42, y + rh / 2, x + sw * 0.58, y + rh / 2); }, "같은 길이면 데이터 화살표 하나"],
  ];
  items.forEach(([draw, label], i) => {
    const x = M + Math.floor(i / n) * (cw + 0.6), y = Y0 + (i % n) * (rh + g);
    draw(x, y);
    txt(label, { x: x + sw + 0.3, y, w: cw - sw - 0.3, h: rh, fontSize: 16, bold: true, valign: "middle", color: C.text1 });
  });
}

content("네트워크 기초: 주소 · 포트 · NAT · 터널",
  "뒤의 망 그림을 읽는 데 필요한 말이다. IP 주소는 컴퓨터의 건물 주소다(192.168.80.21은 DB 서버). 192.168.80.0/24는 앞 세 칸이 같은 주소 256개를 한 동네로 묶은 것이다. "
  + "포트는 그 건물 안의 방 번호다. 한 서버에서 여러 프로그램이 각자 다른 번호로 요청을 받는다(DB는 5432, 백업 저장소는 8080). 127.0.0.1은 '나 자신'을 가리키는 특별한 주소로, 그 컴퓨터 안의 프로그램끼리만 닿는다. "
  + "NAT 망은 안에서 바깥으로 나갈 수는 있지만 바깥에서 먼저 들어올 수는 없는 정문이다. 서비스망 ti-svc가 이렇다(패키지 내려받기 가능). 격리망 ti-restore는 libvirt의 mode=none 망(호스트 밖으로 전달하지 않는 망)으로, 출입구를 하나만 남긴 연습실이다. 운영 금고와 떨어진 연습실에서 복원을 연습하는 셈이다. "
  + "다만 문이 전혀 없지는 않다. 격리망에서 호스트 자신으로 들어오는 길은 DNS(53)·DHCP(67)·ping·Samba(137~139, 445)가 열려 있고 호스트 SSH(22)를 포함한 나머지는 막혀 있다(12/3 호스트에서 읽기 전용 조회. 막는 것은 호스트에 원래 있던 ufw이고 이 프로젝트의 코드가 아니다. 격리 VM에서 실제로 접속해 보지는 않았다). "
  + "터널은 이미 맺은 연결(여기서는 SSH) 안에 낸 전용 통로다. 복원 VM이 백업 저장소 한 곳에만 닿게 하는 데 쓴다(다음 두 장).");
{
  const data = [["IP 주소", "건물 주소", "192.168.80.21 = DB 서버"], ["/24 망", "같은 동네", "192.168.80.x 끼리"], ["포트", "방 번호", ":5432 DB · :8080 백업 저장소"],
                ["127.0.0.1", "나 자신", "그 컴퓨터 안에서만"], ["NAT 망", "나가기만 하는 정문", "서비스망 ti-svc"], ["격리망", "출입구 하나만 남긴 연습실", "ti-restore · 호스트 쪽 예외 있음"], ["터널", "연결 안의 전용 통로", "SSH 연결 안의 길"]];
  const w1 = 2.6, w2 = 3.6, x2 = M + w1 + 0.5, x3 = x2 + w2 + 0.5, w3 = W - M - x3, g = 0.1;
  head(M, Y0, w1, "개념"); head(x2, Y0, w2, "비유"); head(x3, Y0, w3, "이 프로젝트");
  const rh = (YB - Y0 - 0.42 - g * (data.length - 1)) / data.length;
  data.forEach(([a, b, c], i) => {
    const y = Y0 + 0.42 + i * (rh + g);
    node(M, y, w1, rh, a, null, { titlePt: 16 });
    txt("=", { x: M + w1, y, w: 0.5, h: rh, fontSize: 18, bold: true, align: "center", valign: "middle", color: C.accent3 });
    chip(x2, y, w2, rh, b, "ok", { pt: 16 });
    txt("·", { x: x2 + w2, y, w: 0.5, h: rh, fontSize: 18, bold: true, align: "center", valign: "middle", color: C.accent3 });
    chip(x3, y, w3, rh, c, null, { pt: 15 });
  });
}

content("환경: 서비스망과 격리망",
  "호스트 한 대(i5-8500 6코어, RAM 31GB, Ubuntu 24.04, KVM + libvirt) 안에 네트워크가 두 개다. 상자 위 줄은 하는 일, 아래 줄은 서버 이름과 제품이다. "
  + "서비스망(ti-svc, 192.168.80.0/24)은 NAT 모드로, VM 6대가 여기에 있고 바깥(패키지 저장소 등)으로 나갈 수 있다. NAT는 나가기만 하는 정문이라 바깥 사용자가 먼저 들어올 수는 없다. 그래서 시험할 때는 호스트가 사용자 자리에 서서 요청을 보낸다(왼쪽 위 상자). "
  + "요청은 부하 분산(ti-lb-1, .51) → 웹 서버 2대(.11, .12) → 운영 DB(ti-db-1, .21)로 가고, 운영 DB는 백업 저장소(ti-backup-1, .31)로 백업을 보낸다. 관측 서버(ti-obs-1, .41)는 모든 VM에서 지표와 로그를 모은다. "
  + "격리망(ti-restore, 192.168.81.0/24)은 libvirt의 mode=none 네트워크로, 호스트가 바깥으로 전달하지 않아 서비스망과 인터넷 어디에도 닿지 않는다. 복원 DB(ti-restore-*, 192.168.81.10)는 복구 검증 때만 만들고 끝나면 지운다(점선 테두리). "
  + "격리망에서 호스트 자신으로 들어오는 길은 DNS(53)·DHCP(67)·ping·Samba(137~139, 445)만 열려 있고 호스트 SSH(22)를 포함한 나머지는 막혀 있다. 12/3에 호스트에서 읽기 전용으로 조회한 결과이고(iptables -S INPUT, ufw status), 막는 것은 호스트에 원래 있던 ufw다. 격리 VM에서 실제로 접속해 보지는 않았다. "
  + "각 VM의 네트워크 장치는 하나씩이라 두 망을 잇는 길은 없다. 복구 검증이 도는 동안에만 호스트가 SSH 통로를 열어, 백업 파일이 백업 저장소 → 호스트 → 복원 DB로 내려간다. 통로를 거는 쪽은 호스트다(회색 속 빈 화살표: 호스트 → 복원 DB). 자세한 순서는 다음 장. "
  + "그래서 복원한 DB가 잘못된 설정으로 운영 DB에 접속하거나 운영 백업을 덮어쓸 길이 없다.");
{
  const fx = M, fy = Y0 - 0.05, fw = W - M - fx, fh = 5.35;
  zone(fx, fy, fw, fh, "호스트 · KVM", { lineW: 2, pt: 14 });
  const hx = 10.95, hw = 1.65;
  const ax = 2.15, ay = fy + 0.45, aw = hx - 0.6 - ax, ah = 2.85;
  zone(ax, ay, aw, ah, "서비스망 ti-svc · 192.168.80.0/24 · NAT");
  const ry = ay + 0.5, rh = 1.25, nw = 1.6, xs = [2.35, 4.35, 6.35, 8.45];
  // 시험 요청은 호스트가 사용자 자리에서 보낸다(NAT는 나가기만 하므로 바깥 사용자는 들어오지 못한다)
  node(M + 0.12, ry, 1.33, rh, "시험 요청", "호스트 =\n사용자 자리", { titlePt: 14, subPt: 12 });
  arrow(M + 1.45, ry + rh / 2, xs[0], ry + rh / 2);
  node(xs[0], ry, nw, rh, "부하 분산", "ti-lb-1\nHAProxy", { titlePt: 15, subPt: 13 });
  node(xs[1], ry, nw, rh, "웹 서버 ×2", "ti-web-1 · 2\nNginx + 앱", { titlePt: 15, subPt: 13 });
  node(xs[2], ry, nw, rh, "운영 DB", "ti-db-1\nPostgreSQL", { titlePt: 15, subPt: 13, lineW: 3 });
  node(xs[3], ry, 1.75, rh, "백업 저장소", "ti-backup-1\nCeph S3 :8080", { titlePt: 15, subPt: 13 });
  arrow(xs[0] + nw, ry + rh / 2, xs[1], ry + rh / 2);
  arrow(xs[1] + nw, ry + rh / 2, xs[2], ry + rh / 2);
  arrow(xs[2] + nw, ry + rh / 2, xs[3], ry + rh / 2, "백업", { width: 2.25 });
  node(xs[1], ry + rh + 0.35, xs[3] + 1.75 - xs[1], 0.6, "관측 · ti-obs-1  ←  모든 VM의 지표 · 로그", null, { titlePt: 15 });
  // 격리망
  const by = fy + 3.55, bh = 1.6;
  zone(ax, by, aw, bh, "격리망 ti-restore · 192.168.81.0/24 · mode=none (밖으로 전달 안 함)");
  const rx = xs[3], rvy = by + 0.45, rvh = 0.95;
  node(rx, rvy, 1.75, rvh, "복원 DB", "ti-restore-*", { titlePt: 15, subPt: 13, dash: true });
  seg(rx, rvy + 0.3, 6.55, rvy + 0.3, { dash: true, color: THEME.colors.accent1 });
  blocked(6.35, rvy + 0.3);
  txt("서비스망 · 인터넷", { x: 3.3, y: rvy + 0.14, w: 2.8, h: 0.32, fontSize: 15, bold: true, align: "right", color: C.accent1 });
  txt("→ 호스트 자신: DNS · DHCP · ping · Samba만 · SSH 22 ✕", { x: ax + 0.15, y: rvy + 0.62, w: rx - ax - 0.3, h: 0.3, fontSize: 13, bold: true, align: "right", color: C.text2 });
  // 호스트의 SSH 통로(검증 중에만)
  node(hx, ry, hw, rvy + rvh - ry, "SSH 통로", "호스트가 엶\n검증 중에만", { titlePt: 15, subPt: 13, dash: true });
  const bx = xs[3] + 1.75;
  arrow(bx, ry + rh / 2, hx, ry + rh / 2, "백업", { width: 2.25 });
  arrow(hx, rvy + 0.25, bx, rvy + 0.25, "SSH 접속", { conn: true });
  arrow(hx, rvy + rvh - 0.2, bx, rvy + rvh - 0.2, "백업", { width: 2.25, below: true });
  arrowKey(M + 0.12, 5.6, true); // 왼쪽 아래 빈자리(서비스망 · 격리망 테두리 밖, 호스트 안)
}

content("SSH 역방향 포트 전달: ① ② ③ ④",
  "복원 VM이 격리망에 있으면서도 백업 저장소 한 곳에서만 백업을 내려받는 방법이다(ansible/restore-verify.yml의 ansible_ssh_extra_args: -R 18080:<백업 저장소>:8080). "
  + "① 호스트의 Ansible이 복원 VM에 SSH로 접속한다. 연결을 거는 쪽은 호스트다. 격리 VM이 호스트로 SSH를 거는 것이 아니다. "
  + "② 그 SSH 연결에 '역방향 포트 전달(-R)'을 걸어 두었기 때문에, 복원 VM 안에서 127.0.0.1:18080(VM 자기 자신의 18080번 방)에 접속하면 그 요청이 SSH 연결을 거꾸로 타고 호스트로 나온다. "
  + "③ 호스트가 그 요청을 받아 백업 저장소(192.168.80.31:8080)에 대신 접속한다. ④ 백업 파일은 같은 길을 되돌아 백업 저장소 → 호스트 → 복원 VM으로 내려간다. "
  + "-L(로컬 전달)은 내 쪽에 입구를 열고 상대 쪽에서 나가는 통로, -R(역방향 전달)은 상대 쪽(복원 VM)에 입구를 열고 내 쪽(호스트)에서 나가는 통로다. "
  + "복호화 키와 복원용 S3 계정(읽기 전용)은 Ansible이 같은 SSH 연결로 복원 VM의 WAL-G 설정 파일에 써 넣는다. 검증이 끝나면 VM을 통째로 지우므로 통로와 키도 함께 사라진다. "
  + "선: ①은 연결을 거는 쪽(회색 속 빈 화살표), ②③은 그 연결을 타고 가는 요청, ④는 내려오는 백업 파일이다(진한 실선). 아래 -L 상자는 비교용이고 이 프로젝트는 쓰지 않는다. "
  + "격리망에서 호스트 자신(192.168.81.1)으로 들어오는 길: 12/3에 호스트에서 읽기 전용으로 조회(iptables -S INPUT, ufw status, ss -ltn)한 결과 DNS(53)·DHCP(67)·ping·Samba(137~139, 445)만 받고 호스트 SSH(22)를 포함한 나머지는 버린다. 막는 것은 호스트에 원래 있던 ufw이며 이 프로젝트의 코드가 아니다. 격리 VM에서 실제로 접속해 보지는 않았다. "
  + "한계: 통로가 열린 동안 VM 안의 어떤 프로세스든 127.0.0.1:18080을 쓸 수 있다. Samba 포트는 격리 VM에서도 닿을 수 있고, 호스트 ufw가 바뀌면 격리가 약해지는데 드리프트 점검(make drift)은 호스트를 보지 않는다.");
{
  const top = Y0 + 0.45, nh = 3.0, vw = 3.0, hx = 5.1, hw = 3.0, sx = 9.73, sw = W - M - sx;
  head(M, Y0, vw, "격리망");
  head(sx, Y0, sw, "서비스망");
  node(M, top, vw, nh, "복원 VM", "ti-restore-*\n입구 127.0.0.1:18080\nWAL-G가 여기에 접속", { titlePt: 18, subPt: 14, dash: true });
  node(hx, top, hw, nh, "호스트", "Ansible의 SSH\nssh -R 18080:\n백업 저장소:8080", { titlePt: 18, subPt: 14 });
  node(sx, top, sw, nh, "백업 저장소", "ti-backup-1\nCeph S3 :8080", { titlePt: 18, subPt: 14 });
  const ys = [top + 0.5, top + 1.25, top + 2.35];
  arrow(hx, ys[0], M + vw, ys[0], "① SSH 접속", { conn: true, width: 2 });
  arrow(M + vw, ys[1], hx, ys[1], "② :18080 요청", { width: 2 });
  arrow(hx + hw, ys[1], sx, ys[1], "③ :8080 요청", { width: 2 });
  arrow(sx, ys[2], hx + hw, ys[2], "④ 백업 파일", { width: 2.5 });
  arrow(hx, ys[2], M + vw, ys[2], "④ 백업 파일", { width: 2.5 });
  const cy = top + nh + 0.35, cg = 0.2, cw = (CW - 3 * cg) / 4, chh = YB - cy - 0.4;
  [["-L 로컬 전달 · 비교용", "내 쪽 입구 → 상대 쪽 출구 · 안 씀", null], ["-R 역방향 전달", "상대 쪽 입구 → 내 쪽 출구", "ok"],
   ["격리망 → 호스트 입력", "DNS · DHCP · ping · Samba만\nSSH 22 막힘 (12/3 조회)", null], ["검증 끝", "VM 삭제 · 통로 · 키 사라짐", "ok"]].forEach(([t, s, k], i) => chip(M + i * (cw + cg), cy, cw, chh, t, k, { sub: s, pt: 15, subPt: 13 }));
  arrowKey(W - M - 3.6, YB - 0.3);
}

// 흐름 장. 각 장은 이벤트(알약) → 처리(사각형)의 차례만 그린다. 처리 상자는 위에 하는 일, 아래에 제품 이름.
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
  row(y1, [["e", "make up"], ["r", "VM · 망 만들기", "Terraform\n네트워크 · 디스크 · VM"], ["e", "VM 첫 부팅"], ["r", "첫 부팅 설정", "cloud-init\n계정 · SSH 키 · 고정 IP"]]);
  row(y2, [["e", "첫 설정 끝"], ["r", "서버 안 구성", "Ansible\n하드닝 · 서비스 · 백업 · 관측"], ["e", "구성 끝"], ["r", "동작 확인", "smoke 점검\n서비스 · 백업 · 관측"]]);
  const cx = xs[3] + rw / 2, mid = (y1 + h + y2) / 2;
  elbow([[cx, y1 + h], [cx, mid], [M + EW / 2, mid], [M + EW / 2, y2]]);
}

content("흐름 ② 요청",
  "사용자 요청은 부하 분산기(ti-lb-1, HAProxy :80)로 들어와 웹 서버 두 대의 Nginx(:80)로 나뉘고, Nginx는 같은 VM의 Flask 앱(gunicorn, 127.0.0.1:8000)에 넘기며, 앱은 PostgreSQL(ti-db-1 :5432)을 읽고 쓴다. "
  + "셋이 하는 일이 다르다. HAProxy는 여러 웹 서버에 요청을 나누고 죽은 서버를 뺀다. Nginx는 웹 서버의 앞문으로 요청을 받아 앱에 넘기고 접근 로그를 남긴다. gunicorn은 파이썬 앱(Flask)을 실제로 실행하는 프로그램이다. "
  + "아래 두 줄은 같은 HAProxy가 하는 상태 점검이다. 점검하는 쪽은 HAProxy이고, 점검 대상은 각 웹 서버의 상태 확인 주소 /healthz(앱이 DB까지 닿는지 보고 답한다)다. HAProxy는 2초마다 웹 서버를 점검한다. 두 번 연속 실패하면 그 서버를 빼고 남은 서버로만 보낸다(fall 2). 두 번 연속 성공하면 다시 넣는다(rise 2). "
  + "롤링 패치는 이 점검을 기다리지 않고 미리 서버를 비운다(흐름과 별개, 7단계)."
  + flowRef("e"));
{
  const h = 1.15, g = 0.45, rw = (CW - EW - 4 * g) / 4, ys = [Y0 + 0.2, Y0 + 2.15, Y0 + 3.7];
  const col = (k) => M + EW + g + k * (rw + g);
  evt(M, ys[0], EW, h, "HTTP 요청");
  [["부하 분산", "HAProxy :80"], ["웹 서버 ×2", "Nginx :80"], ["앱", "Flask · gunicorn"], ["DB", "PostgreSQL :5432"]].forEach(([t, s], k) => {
    node(col(k), ys[0], rw, h, t, s, { titlePt: 18, subPt: 14, lineW: k === 3 ? 3 : 1.25 });
    arrow(k === 0 ? M + EW : col(k - 1) + rw, ys[0] + h / 2, col(k), ys[0] + h / 2);
  });
  head(M, ys[1] - 0.45, CW, "부하 분산기가 웹 서버의 /healthz를 점검 · 2초마다");
  evt(M, ys[1], EW, h, "점검 실패", "2번 연속");
  node(col(0), ys[1], rw, h, "부하 분산", "그 서버 빼기", { titlePt: 18, subPt: 14 });
  node(col(1), ys[1], rw, h, "남은 1대로", null, { titlePt: 18 });
  arrow(M + EW, ys[1] + h / 2, col(0), ys[1] + h / 2);
  arrow(col(0) + rw, ys[1] + h / 2, col(1), ys[1] + h / 2);
  evt(M, ys[2], EW, h, "점검 성공", "2번 연속");
  node(col(0), ys[2], rw, h, "부하 분산", "다시 넣기", { titlePt: 18, subPt: 14 });
  node(col(1), ys[2], rw, h, "2대로", null, { titlePt: 18 });
  arrow(M + EW, ys[2] + h / 2, col(0), ys[2] + h / 2);
  arrow(col(0) + rw, ys[2] + h / 2, col(1), ys[2] + h / 2);
}

content("WAL의 일생",
  "WAL(Write-Ahead Log, 먼저 쓰는 기록)은 DB가 모든 변경을 데이터 파일보다 먼저 한 줄씩 적는 기록이다. 가계부에 거래를 먼저 적고 장부 정리는 나중에 하는 것과 같다. 장부 정리에 해당하는 것이 체크포인트(메모리의 변경을 데이터 파일에 확정하는 작업)다. "
  + "WAL은 파일 단위로 쌓인다. 파일이 가득 차거나, 설정한 주기(archive_timeout, 이 프로젝트는 10초)가 지나면 그 파일을 닫고 다음 파일로 넘어간다(전환). 닫힌 파일만 백업 저장소로 보낼 수 있다(보관, WAL-G wal-push). 10초는 전환을 강제하는 상한이다. "
  + "복구는 월말 잔고(전체 백업)에 그 뒤의 거래 내역(WAL)을 차례로 다시 적용하는 것이다. 원하는 시각에서 멈추면 그 시각의 상태가 된다(시점 복구, Point-In-Time Recovery, PITR). 예: 실수로 주문을 지우기 직전. "
  + "타임라인(PostgreSQL의 용어): 시점 복구를 하면 DB는 그 시각부터 새 번호의 가지(타임라인)에 기록을 이어 간다. 원래 가지의 그 뒤 기록은 저장소에 남아 있지만 새 가지와는 다른 길이다. 같은 백업에서 다시 복구할 때는 어느 가지를 따라갈지 정해야 한다(추가 시나리오 A). "
  + "오른쪽 아래: 사용자에게 '저장됨'이라고 응답한(커밋된) 주문도, 그 WAL이 아직 보관되기 전에 DB 디스크를 잃으면 사라진다. 그래서 보관 주기가 잃을 수 있는 데이터의 대략적인 상한이 된다(보내는 데 걸리는 시간이 더해진다). 대기 서버에 동시에 쓰는 동기 복제를 쓰면 0에 가깝게 줄일 수 있지만 이 프로젝트에는 없다."
  + flowRef("i"));
{
  const y1 = Y0 + 0.1, h = 1.2, g = 0.38, ew = 2.0, nw = (CW - 2 * ew - 4 * g) / 3;
  const xs = [M, M + ew + g, M + ew + g + nw + g, M + 2 * ew + 2 * g + nw + g];
  evt(xs[0], y1, ew, h, "주문 저장", "커밋");
  node(xs[1], y1, nw, h, "WAL에 한 줄", "가계부에 먼저 적기", { titlePt: 17, subPt: 14 });
  evt(xs[2], y1, ew, h, "가득 참", "또는 10초 경과");
  node(xs[3], y1, nw, h, "파일 닫기 (전환)", "보낼 수 있게 됨", { titlePt: 17, subPt: 14 });
  const x5 = xs[3] + nw + g;
  node(x5, y1, W - M - x5, h, "보관", "WAL-G → 백업 저장소", { titlePt: 17, subPt: 14 });
  arrow(xs[0] + ew, y1 + h / 2, xs[1], y1 + h / 2);
  arrow(xs[1] + nw, y1 + h / 2, xs[2], y1 + h / 2);
  arrow(xs[2] + ew, y1 + h / 2, xs[3], y1 + h / 2);
  arrow(xs[3] + nw, y1 + h / 2, x5, y1 + h / 2);
  const cy = y1 + h + 0.45, ch = 0.95;
  node(xs[1], cy, nw, ch, "체크포인트", "장부 정리는 나중에", { titlePt: 16, subPt: 13 });
  arrow(xs[1] + nw / 2, y1 + h, xs[1] + nw / 2, cy, "나중에", { labelW: 0.8 });
  // 타임라인: 시점 복구를 할 때마다 그 지점에서 새 가지(번호 +1)가 갈라진다
  const tx = xs[2], tl = 1.75, t0 = tx + tl, t1 = W - M - 0.1, ty1 = cy + 0.32, ty2 = cy + ch - 0.32, bxp = t0 + (t1 - t0) * 0.42;
  txt("타임라인", { x: tx, y: cy, w: tl - 0.1, h: 0.45, fontSize: 16, bold: true, valign: "middle", color: C.text1 });
  txt("복구할 때마다 갈라지는 가지", { x: tx, y: cy + 0.45, w: tl - 0.1, h: 0.5, fontSize: 12, valign: "middle", color: C.accent3 });
  arrow(t0, ty1, t1, ty1); txt("가지 1 · 원래 기록", { x: bxp + 0.35, y: ty1 - 0.32, w: t1 - bxp - 0.35, h: 0.28, fontSize: 12, bold: true, color: C.text1 });
  dotAt(bxp, ty1, 0.16, THEME.colors.lt1);
  elbow([[bxp, ty1], [bxp, ty2], [t1, ty2]]); txt("가지 2 · 복구 뒤 새 기록", { x: bxp + 0.35, y: ty2 + 0.04, w: t1 - bxp - 0.35, h: 0.28, fontSize: 12, bold: true, color: C.text1 });
  txt("시점 복구", { x: t0, y: ty1 + 0.08, w: bxp - t0 - 0.12, h: 0.28, fontSize: 12, bold: true, align: "right", color: C.accent3 });
  // 아래 왼쪽: 복구 = 잔고 + 내역
  const by = cy + ch + 0.55, bh = YB - by, pw = 5.7;
  head(M, by - 0.4, pw, "복구 = 잔고 + 내역");
  const bw = 1.65;
  node(M, by, bw, bh, "전체 백업", "월말 잔고", { titlePt: 16, subPt: 14 });
  txt("+", { x: M + bw, y: by, w: 0.35, h: bh, fontSize: 22, bold: true, align: "center", valign: "middle" });
  node(M + bw + 0.35, by, bw, bh, "WAL", "거래 내역서", { titlePt: 16, subPt: 14 });
  arrow(M + 2 * bw + 0.35, by + bh / 2, M + 2 * bw + 0.7, by + bh / 2);
  chip(M + 2 * bw + 0.7, by, pw - 2 * bw - 0.7, bh, "원하는 시각", "ok", { sub: "시점 복구 (PITR)", pt: 16, subPt: 13 });
  // 아래 오른쪽: 보관 전에 잃으면
  const rx = M + pw + 0.55, rw = W - M - rx, kw = (rw - 2 * 0.35) / 3;
  head(rx, by - 0.4, rw, "보관 전에 디스크를 잃으면", C.accent1);
  const kh = (bh - 0.2) / 2;
  [["커밋 · 응답함", null], ["아직 보관 전", "ng"], ["디스크 손실", "ng"]].forEach(([t, k], i) => {
    chip(rx + i * (kw + 0.35), by, kw, kh, t, k, { pt: 15 });
    if (i < 2) arrow(rx + i * (kw + 0.35) + kw, by + kh / 2, rx + (i + 1) * (kw + 0.35), by + kh / 2);
  });
  chip(rx, by + kh + 0.2, rw, kh, "응답한 주문도 손실 · 상한 ≈ 보관 주기", "ng", { pt: 15 });
}

content("흐름 ③ 백업",
  "백업은 시각이나 데이터 변화가 이벤트다. WAL 파일이 닫히면(가득 차거나 10초, 앞 장) WAL-G wal-push로, DB 전체 백업은 매일 02:00, 변경분(마지막 백업 뒤 바뀐 부분만)은 08·14·20시에 WAL-G backup-push로, "
  + "각 VM의 /etc(설정 파일)는 매일 03:00 Restic으로 올라간다. 모두 보내기 전에 암호화하고, ti-backup-1의 Ceph RGW(S3 입구, :8080)를 거쳐 저장 디스크(OSD) 3개에 3중 복제로 저장된다. "
  + "복구 검증이 백업 흐름에 있는 까닭: 백업을 꺼내 보는 것까지가 백업이라서다. 매일 04:30에 격리 VM을 새로 만들고, 호스트의 SSH 통로로 같은 저장소에서 최신 백업을 내려받아(아래로 내려가는 화살표, 데이터 방향) 복원한 뒤 운영 DB와 대조하고 VM을 지운다. "
  + "S3 계정은 용도 사이(DB 백업 walg ↔ 설정 파일 백업 restic)에서 나뉘어 서로의 버킷에 닿지 못한다. 그러나 VM 사이는 나뉘지 않는다. 모든 VM이 Restic 계정과 암호 하나를 함께 써서, 한 VM을 빼앗기면 다른 VM의 /etc 백업도 읽고 지울 수 있다(주황). "
  + "대신 비밀 파일(/etc/wal-g, /etc/restic, /etc/tiapp/env, /etc/shadow, SSH 호스트 키)은 스냅샷에서 뺀다(restic_excludes). 그래서 웹 VM을 빼앗겨도 DB 백업 키로는 번지지 않는다. "
  + "백업과 검증의 결과는 JSON으로 남아 관측으로 넘어간다(흐름 ④)."
  + flowRef("g", "h"));
{
  const h = 0.95, gy = 0.3, ys = [0, 1, 2, 3].map((i) => Y0 + 0.15 + i * (h + gy));
  const c1 = M + EW + 0.5, w1 = 2.75, c2 = c1 + w1 + 0.55, w2 = 2.55, c3 = c2 + w2 + 0.55, w3 = W - M - c3;
  [["WAL 파일 닫힘", "가득 참 · 10초", "WAL 보내기", "WAL-G wal-push"], ["정해진 시각", "02 · 08 · 14 · 20시", "DB 백업", "WAL-G 전체 · 변경분"], ["03:00", null, "설정 파일 백업", "Restic · 각 VM /etc"]].forEach(([e, es, t, s], i) => {
    evt(M, ys[i], EW, h, e, es);
    node(c1, ys[i], w1, h, t, s, { titlePt: 17, subPt: 13 });
    arrow(M + EW, ys[i] + h / 2, c1, ys[i] + h / 2);
    arrow(c1 + w1, ys[i] + h / 2, c2, ys[i] + h / 2);
  });
  const gh = ys[2] + h - ys[0];
  node(c2, ys[0], w2, gh, "S3 입구", "Ceph RGW :8080", { titlePt: 18, subPt: 14 });
  node(c3, ys[1], w3, h, "저장 디스크 × 3", "Ceph OSD · 3중 복제", { titlePt: 17, subPt: 13 });
  arrow(c2 + w2, ys[1] + h / 2, c3, ys[1] + h / 2);
  evt(M, ys[3], EW, h, "04:30");
  node(c1, ys[3], w1, h, "꺼내 보기", "복구 검증", { titlePt: 17, subPt: 13 });
  node(c2, ys[3], w2, h, "복원 DB", "복원 · 대조 · 삭제", { titlePt: 17, subPt: 13, dash: true });
  arrow(M + EW, ys[3] + h / 2, c1, ys[3] + h / 2);
  arrow(c1 + w1, ys[3] + h / 2, c2, ys[3] + h / 2);
  arrow(c2 + w2 / 2, ys[0] + gh, c2 + w2 / 2, ys[3], "내려받기 · 호스트 통로", { labelW: 2.4, width: 2.25 });
  // 계정 분리의 범위: 용도 사이(walg ↔ restic)는 나뉘지만 VM 사이는 Restic 계정 · 암호 하나를 함께 쓴다
  chip(c3, ys[2], w3, h, "Restic 계정 · 암호 1개", "ng", { sub: "VM 6대 공유 · 비밀 파일은 제외", pt: 15, subPt: 12 });
}

content("알림 한 건의 시간축",
  "지표는 시각마다 찍히는 숫자 하나다. 예를 들어 ti_pg_up은 DB가 살아 있으면 1, 죽으면 0이다. 알림은 이 숫자에 대한 규칙이다. "
  + "장애가 나도 알림은 바로 오지 않는다. 단계 번호는 덱과 보고서의 모든 알림 그림이 같다. ① 지표 갱신: 장애가 다음 갱신 때 값에 반영된다. ② 수집: 지표 저장소가 15초마다 가져간다. ③ 평가: 규칙 평가기가 15초마다 규칙을 확인한다. "
  + "④ 질의 지연: 평가기가 지금이 아니라 몇 초 전 시각의 데이터를 읽는다(늦게 도착한 값을 기다리려는 설정). ⑤ for 대기(pending): 조건이 참이 되면 규칙마다 정한 시간(for)만큼 계속 참인지 기다린다. 잠깐 튄 값에 울리지 않게 하려는 것이다. "
  + "⑥ 발생(firing): 그 시간을 넘기면 알림이 발생한다. 이 시각이 startsAt이다. ⑦ 묶음 대기(group_wait): Alertmanager가 같은 무리의 알림을 모으려고 잠시 기다린다. ⑧ 통지: 이 프로젝트는 파일에 기록한다. "
  + "상자 안의 '기준선 X → 지금 Y'는 5단계 알림 개선 전(기준선)과 지금의 설정값이다: 질의 지연 30초 → 5초, 묶음 대기 10초 → 20초(observability/baseline/alertmanager.yml, observability/alertmanager.yml). "
  + `가운데 막대는 기준선 훈련의 앱 정지 한 건(for 30초 규칙)이다. 장애 ${alertTl.startsAt}초 뒤에 startsAt이 찍혔고 통지는 ${alertTl.notified}초에 도착했다. 규칙만 보면 30초지만 실제로는 세 배가 넘었다. `
  + "앞 구간에는 ①②③⑤가, 뒤 구간에는 ④ 질의 지연 30초와 ⑦ 묶음 대기 10초가 들어 있다. 질의 지연이 startsAt 뒤에 드러나는 것은 startsAt이 질의가 가리킨 과거 시각으로 찍히기 때문으로 보인다(통지 기록에서 도출, 소스로 확인하지 않음. 보고서 부록 E.2). 구간 안의 번호는 들어 있는 요소이고 길이의 내역이 아니다. "
  + "억제는 원인 알림(예: DB 정지)이 울리는 동안 그 결과인 증상 알림(예: 오류율 상승)을 보내지 않는 것이다. 불이 났다는 경보가 울리는 동안 연기 감지 경보는 따로 울리지 않게 묶어 두는 것과 같다.");
{
  const y1 = Y0 + 0.05, h = 1.3, g = 0.18, n = 8, bw = (CW - g * (n - 1)) / n;
  const steps = [["① 지표 갱신", "장애가 값에"], ["② 수집", "15초마다"], ["③ 평가", "15초마다"], ["④ 질의 지연", "기준선 30 → 지금 5초"],
                 ["⑤ for 대기", "pending · 규칙별"], ["⑥ 발생", "firing · startsAt"], ["⑦ 묶음 대기", "기준선 10 → 지금 20초"], ["⑧ 통지", "파일 기록"]];
  steps.forEach(([t, sub], i) => {
    const x = M + i * (bw + g);
    node(x, y1, bw, h, t, sub, { titlePt: 14, subPt: 12 });
    if (i < n - 1) arrow(x + bw, y1 + h / 2, x + bw + g, y1 + h / 2);
  });
  // 기준선 훈련 한 건의 시간축
  const ty = y1 + h + 0.5, ax0 = M + 2.6, ax1 = W - M - 0.3, sc = (ax1 - ax0) / 110, X = (v) => ax0 + v * sc, by = ty + 0.35;
  txt("기준선 · 앱 정지 1건", { x: M, y: by - 0.05, w: 2.4, h: 0.5, fontSize: 15, bold: true, valign: "middle", color: C.text1 });
  bar(X(0), by, X(alertTl.startsAt) - X(0), 0.4, THEME.colors.lt2);
  bar(X(alertTl.startsAt), by, X(alertTl.notified) - X(alertTl.startsAt), 0.4, THEME.colors.lt2);
  txt("① ② ③ ⑤", { x: X(30) + 0.1, y: by, w: X(alertTl.startsAt) - X(30) - 0.2, h: 0.4, fontSize: 13, bold: true, align: "center", valign: "middle", color: C.text1 });
  txt("④ 질의 지연 30 + ⑦ 묶음 10", { x: X(alertTl.startsAt), y: by, w: X(alertTl.notified) - X(alertTl.startsAt), h: 0.4, fontSize: 13, bold: true, align: "center", valign: "middle", color: C.text1 });
  const ay = by + 0.6;
  arrow(X(0), ay, ax1, ay); txt("초", { x: ax1 - 0.3, y: ay + 0.05, w: 0.3, h: 0.28, fontSize: 12, color: C.accent3 });
  seg(X(30), by - 0.17, X(30), by, { color: THEME.colors.accent3, width: 1.5 });
  seg(X(30), ay - 0.12, X(30), ay + 0.12, { color: THEME.colors.accent3, width: 2 });
  txt("규칙만 보면 30초", { x: X(30) - 1.2, y: by - 0.45, w: 2.4, h: 0.28, fontSize: 12, bold: true, align: "center", color: C.accent3 });
  [[0, "장애 0"], [alertTl.startsAt, `⑥ startsAt ${alertTl.startsAt}`], [alertTl.notified, `⑧ 통지 ${alertTl.notified}`]].forEach(([v, t]) => {
    dotAt(X(v), ay, 0.14, THEME.colors.dk2);
    txt(t, { x: X(v) - 1.1, y: ay + 0.1, w: 2.2, h: 0.3, fontSize: 13, bold: true, align: "center", color: C.text1 });
  });
  // 억제
  const ry = ay + 0.6, rh = YB - ry, cw = 2.3;
  chip(M, ry, 3.3, rh, "지표 = 시각마다 숫자", null, { sub: "ti_pg_up: 1 살아 있음 · 0 죽음", pt: 15, subPt: 13 });
  const ix = M + 3.7;
  chip(ix, ry, cw, rh, "원인 알림", null, { sub: "DB 정지 · 보냄", pt: 15, subPt: 13 });
  chip(ix + cw + 1.0, ry, cw, rh, "증상 알림", null, { sub: "오류율 상승 · 안 보냄", pt: 15, subPt: 13 });
  arrow(ix + cw, ry + rh / 2, ix + cw + 1.0, ry + rh / 2, "억제");
  const ax = ix + 2 * cw + 1.3;
  chip(ax, ry, W - M - ax, rh, "비유", null, { sub: "불 경보가 울리는 동안\n연기 경보는 묶어 둠", pt: 15, subPt: 13 });
}

content("흐름 ④ 관측: 지표와 알림",
  "백업과 복구 검증이 끝나면 결과를 /var/lib/ti-backup/*.json에 남기고(성공·실패 모두), textfile 수집기가 이를 node exporter가 읽는 형식(ti.prom)으로 바꾼다. "
  + "VictoriaMetrics(ti-obs-1 :8428)가 15초마다 각 VM의 node exporter(:9100)에 접속해 지표를 가져온다(pull). 연결은 저장소가 걸지만 화면에는 데이터가 가는 쪽(각 VM → 저장소) 화살표 하나만 그리고 이름표에 '저장소가 가져감'이라고 적었다. "
  + "vmalert가 15초마다 VictoriaMetrics를 조회해 규칙(observability/rules/ti.yml)을 평가한다. 여기도 조회 결과가 오는 쪽(저장소 → 평가) 화살표 하나다. 조건이 맞으면 Alertmanager(:9093)로 보낸다. Alertmanager는 묶고 거른 통지를 수신기(:9099)로 보낸다. "
  + "수신기는 notifications.jsonl과 alerts.log 파일에 적는다. 사람에게 보내지는 않는다(12/3 사용자 결정).");
{
  const h = 1.05, ys = [Y0 + 0.15, Y0 + 1.9, Y0 + 3.65];
  const cw = (CW - EW - 4 * 0.45) / 4, col = (k) => M + EW + 0.45 + k * (cw + 0.45);
  evt(M, ys[0], EW, h, "백업 · 검증 끝");
  node(col(1), ys[0], cw, h, "결과 파일", "ti-backup/*.json", { titlePt: 16, subPt: 13 });
  arrow(M + EW, ys[0] + h / 2, col(1), ys[0] + h / 2);
  evt(M, ys[1], EW, h, "15초마다", "수집");
  node(col(0), ys[1], cw, h, "지표 저장소", "VictoriaMetrics\n저장소가 가져감", { titlePt: 16, subPt: 13 });
  node(col(1), ys[1], cw, h, "지표 내보내기", "node exporter · 각 VM", { titlePt: 16, subPt: 13 });
  arrow(col(1) + cw / 2, ys[0] + h, col(1) + cw / 2, ys[1], "숫자로 바꿔 내보냄", { labelW: 2.0 });
  arrow(M + EW, ys[1] + h / 2, col(0), ys[1] + h / 2);
  arrow(col(1), ys[1] + h / 2, col(0) + cw, ys[1] + h / 2);
  evt(M, ys[2], EW, h, "15초마다", "평가");
  node(col(0), ys[2], cw, h, "규칙 평가", "vmalert", { titlePt: 16, subPt: 13 });
  node(col(1), ys[2], cw, h, "묶기 · 거르기", "Alertmanager", { titlePt: 16, subPt: 13 });
  node(col(2), ys[2], cw, h, "수신기", "파일에 기록", { titlePt: 16, subPt: 13 });
  chip(col(3), ys[2], cw, h, "사람", "ng", { sub: "보내지 않음", pt: 16, subPt: 13 });
  arrow(M + EW, ys[2] + h / 2, col(0), ys[2] + h / 2);
  arrow(col(0) + cw / 2, ys[1] + h, col(0) + cw / 2, ys[2], "조회 결과", { labelW: 1.2 });
  arrow(col(0) + cw, ys[2] + h / 2, col(1), ys[2] + h / 2);
  arrow(col(1) + cw, ys[2] + h / 2, col(2), ys[2] + h / 2);
  seg(col(2) + cw, ys[2] + h / 2, col(3), ys[2] + h / 2, { dash: true, color: THEME.colors.accent1 });
  blocked(col(2) + cw + 0.225, ys[2] + h / 2);
}

content("흐름 ⑤ 관측: 로그와 화면",
  "로그는 일어난 일을 적은 문장 한 줄이고, 지표는 시각마다 찍히는 숫자다. 로그는 '무슨 일이 있었나', 지표는 '얼마나, 언제부터'에 답한다. "
  + "로그는 한 줄이 생길 때마다가 이벤트다. 각 VM의 Fluent Bit이 journald, auditd(/var/log/audit/audit.log), Nginx 접근 로그, PostgreSQL 로그를 읽어 "
  + "OpenSearch(ti-obs-1 :9200)의 인덱스 ti-journal, ti-audit, ti-nginx, ti-postgres로 보낸다. 14일이 지난 로그는 지운다(보관 기간). "
  + "사람이 화면을 열면 Grafana(:3000)가 그때 VictoriaMetrics(지표)와 OpenSearch(로그)에 질의해 대시보드를 그린다. 대시보드는 observability/gen_dashboards.py가 만든다.");
{
  const h = 1.15, ys = [Y0 + 0.3, Y0 + 2.05, Y0 + 3.8];
  const cw = (CW - EW - 3 * 0.5) / 3, col = (k) => M + EW + 0.5 + k * (cw + 0.5);
  evt(M, ys[0], EW, h, "로그 한 줄");
  node(col(0), ys[0], cw, h, "로그 수집기", "Fluent Bit · 각 VM", { titlePt: 18, subPt: 14 });
  node(col(1), ys[0], cw, h, "로그 저장소", "OpenSearch · 14일 보관", { titlePt: 18, subPt: 14 });
  arrow(M + EW, ys[0] + h / 2, col(0), ys[0] + h / 2);
  arrow(col(0) + cw, ys[0] + h / 2, col(1), ys[0] + h / 2);
  evt(M, ys[1], EW, h, "화면 열기");
  node(col(2), ys[1], cw, h, "화면", "Grafana", { titlePt: 18, subPt: 14 });
  arrow(M + EW, ys[1] + h / 2, col(2), ys[1] + h / 2);
  node(col(1), ys[2], cw, h, "지표 저장소", "VictoriaMetrics", { titlePt: 18, subPt: 14 });
  const gx = col(2) + cw / 2;
  elbow([[col(1) + cw, ys[0] + h / 2], [gx, ys[0] + h / 2], [gx, ys[1]]]);
  elbow([[col(1) + cw, ys[2] + h / 2], [gx, ys[2] + h / 2], [gx, ys[1] + h]]);
  const lw = col(1) - M - 0.5, lh = (h - 0.12) / 2;
  chip(M, ys[2], lw, lh, "로그 = 일어난 일의 문장", null, { pt: 15 });
  chip(M, ys[2] + lh + 0.12, lw, lh, "지표 = 시각마다 숫자", null, { pt: 15 });
}

// 기술 스택: 영역마다 한 줄, 도구마다 상자 하나(위: 하는 일, 아래: 제품 이름)
function stackLanes(lanes) {
  const gap = 0.3, lh = (YB - Y0 - gap * (lanes.length - 1)) / lanes.length, lw = 1.9, ng = 0.22;
  const maxN = Math.max(...lanes.map((l) => l[1].length)), nw = (CW - lw - 0.3 - (maxN - 1) * ng) / maxN;
  lanes.forEach(([name, tools], i) => {
    const y = Y0 + i * (lh + gap);
    laneLabel(M, y, lw, lh, name);
    tools.forEach(([role, product], k) => node(M + lw + 0.3 + k * (nw + ng), y, nw, lh, role, product, { titlePt: 16, subPt: 14 }));
  });
}
content("기술 스택 ① 만들기 · 서비스 · 데이터 보호",
  "상자 위 줄은 하는 일, 아래 줄은 그 일을 맡은 제품이다. 모두 오픈소스다. KVM은 리눅스에 들어 있는 가상화 기능이고, QEMU는 KVM을 써서 VM 한 대를 실제로 실행하는 프로그램이다. libvirt는 KVM을 다루는 관리 프로그램으로 VM, 가상 네트워크, 스토리지 풀(VM 디스크를 모아 두는 폴더)을 만든다. 여기서는 네트워크 2개와 풀 1개를 관리한다. "
  + "Terraform은 원하는 인프라를 파일에 적어 두면 지금 상태와 비교해 모자란 것은 만들고 남는 것은 지운다(무엇이 있어야 하는가). 이렇게 인프라를 코드로 관리하는 것을 IaC(Infrastructure as Code)라고 한다. cloud-init은 새 VM이 처음 켜질 때 한 번 실행되는 초기 설정 도구다(계정, SSH 키, 호스트 이름, 패키지 서버 주소). "
  + "Ansible은 SSH로 들어가 적어 둔 상태대로 맞춘다(그 안이 어떤 상태여야 하는가). 다시 실행해도 결과가 같게 쓰는 것이 원칙이다(멱등성). 바꾸지 않고 비교만 하는 점검 모드로 드리프트(코드와 실제 설정의 어긋남)를 찾는다. "
  + "HAProxy는 요청을 여러 서버에 나눠 보내는 로드밸런서로 뒤 서버를 상태 점검하고, 서버를 비우면(drain) 새 요청은 보내지 않고 처리 중인 요청만 끝낸다. Nginx는 받은 요청을 같은 VM의 앱으로 넘기는 리버스 프록시이고 접근 로그를 남긴다. "
  + "Flask는 파이썬 웹 틀, Gunicorn은 그것을 실행하는 서버다. 주문 API이며 /healthz는 DB까지 닿는지 본다. PostgreSQL 16은 모든 변경을 먼저 WAL(변경 기록)에 쓴다. 전체 백업에 WAL을 이어 재생하면 원하는 시각으로 되돌릴 수 있다(시점 복구, PITR). "
  + "WAL-G는 전체 백업(매일), 변경분 백업(하루 3번), WAL(10초 주기)을 압축·암호화해 S3로 보낸다. Restic은 각 VM의 /etc를 조각 단위로 중복 없이 암호화해 매일 백업한다. Ceph(MicroCeph)는 OSD(저장 디스크 하나를 맡는 프로세스) 3개에 같은 데이터를 3벌 둔다. "
  + "Ceph RGW는 Ceph 위의 S3 호환 게이트웨이다. S3는 파일을 '버킷'에 넣고 꺼내는, 사실상 표준인 저장 방식이다. S3 계정은 용도별로 나뉘어 서로의 버킷에 접근할 수 없다.");
stackLanes([
  ["기반", [["가상화", "KVM · QEMU"], ["VM · 망 관리", "libvirt"], ["VM 만들기", "Terraform"], ["첫 부팅 설정", "cloud-init"], ["서버 안 구성", "Ansible"]]],
  ["서비스", [["부하 분산", "HAProxy"], ["웹 앞문", "Nginx"], ["주문 API", "Flask + Gunicorn"], ["주문 DB", "PostgreSQL 16"]]],
  ["데이터 보호", [["DB 백업 · 시점 복구", "WAL-G"], ["설정 파일 백업", "Restic"], ["S3 입구", "Ceph RGW"], ["저장 디스크 × 3", "Ceph OSD"]]],
]);

content("기술 스택 ② 관측 · 보안 · 운영",
  "상자 위 줄은 하는 일, 아래 줄은 제품이다. node exporter는 서버의 CPU, 메모리, 디스크 지표와 백업 결과 파일에 적힌 값을 내보낸다. VictoriaMetrics는 지표(시간에 따라 변하는 숫자)를 모으는 데이터베이스로 Prometheus와 같은 형식을 쓰며, 15초마다 6대의 지표를 가져와 30일 둔다. "
  + "vmalert는 알림 규칙 17개를 주기적으로 평가한다. Alertmanager는 알림을 묶어 수신처로 보내고, 원인 알림(고장 난 것 자체, 예: DB 정지)이 울리는 동안 그 결과인 증상 알림(예: 오류율 상승)은 보내지 않는다(억제 규칙 3개). 통지는 파일 수신기에 기록되고 사람에게 가지 않는다. "
  + "Fluent Bit은 각 서버의 로그를 읽어 보내는 수집기, OpenSearch는 로그를 검색할 수 있게 정리해 두는 저장소다(시스템, 감사, Nginx, PostgreSQL 로그 14일). Grafana는 지표와 로그를 화면으로 보여 주며 대시보드 2개를 코드로 만들어 배포한다. "
  + "auditd는 권한 명령 실행과 백업 키 파일 접근을 기록하는 커널 감사 기록이다. ufw는 서버마다 필요한 포트만 연다. Lynis는 보안 설정을 점검해 점수를 낸다(하드닝 전후 비교용, CIS 준수율이 아니다). "
  + "AppArmor는 프로그램마다 열 수 있는 파일을 제한한다. VM을 실행하는 QEMU가 열 수 있는 파일을 제한하며 트러블슈팅 001의 주인공이다. 이 프로젝트의 디스크 폴더는 통째로 허용했으므로 그 폴더 안에서 VM끼리의 디스크 격리는 없다. "
  + "systemd 타이머가 백업, 복구 검증(04:30), 드리프트 점검(05:30)을 정해진 시각에 돌린다. 야간 타이머가 예정 시각에 스스로 도는 것은 12/3에 확인했다. make는 여러 명령을 이름 하나로 묶는다(make up 한 줄로 Terraform, Ansible, 동작 확인).");
stackLanes([
  ["지표 · 알림", [["지표 내보내기", "node exporter"], ["지표 저장 · 30일", "VictoriaMetrics"], ["규칙 평가 · 17개", "vmalert"], ["묶기 · 억제 3", "Alertmanager"]]],
  ["로그 · 화면", [["로그 수집", "Fluent Bit"], ["로그 저장 · 14일", "OpenSearch"], ["화면 · 대시보드 2", "Grafana"]]],
  ["보안", [["감사 기록", "auditd"], ["방화벽", "ufw"], ["보안 점수", "Lynis"], ["프로그램별 파일 제한", "AppArmor"]]],
  ["운영", [["예약 실행", "systemd 타이머"], ["명령 묶음", "make"]]],
]);

content("도구별 해 본 것 · 안 해 본 것",
  "공고의 이력서 안내는 도구 나열보다 각 도구로 무엇을 해결했고 어느 수준까지 다뤘는지를 쓰라고 한다. 왼쪽 청록은 이 환경에서 실제로 해 본 것이고 근거는 docs/paper.md의 각 장과 docs/troubleshooting/에 있다. 오른쪽 주황은 해 보지 않은 것이다. "
  + "KVM·libvirt: VM 6대, 네트워크 2개, 풀 1개를 코드로 정의했고, VM이 뜨지 않는 원인을 AppArmor 프로필까지 내려가 찾았다. 여러 호스트, VM을 켠 채 옮기기(라이브 마이그레이션), 물리 서버 하드웨어는 해 보지 않았다. "
  + "Terraform·Ansible: 빈 상태에서 전체 재생성 약 10분, 멱등성 검사와 드리프트 점검, 빠진 규칙 적재를 찾아 상태 조회로 바꿈. 수십 대 이상 규모와 여러 사람이 함께 쓰는 구성은 해 보지 않았다. "
  + "PostgreSQL·WAL-G: 전체·변경분 백업, WAL 전송, 시점 복구. 디스크 손실과 삭제 사고를 내서 손실과 복구 시간을 측정. 복제(대기 서버)와 큰 데이터의 복구 시간은 해 보지 않았다. "
  + "Ceph: VM 한 대에 OSD 3개와 S3 게이트웨이. OSD 1개를 내린 상태에서 백업과 복구 검증 통과. 여러 노드, 블록 저장소, 실제 디스크 고장은 해 보지 않았다. "
  + `관측·알림: 규칙 17개, 억제 규칙 3개. 7종은 장애를 내서 확인(각 1회), 7개는 울려 본 적 없음. 통지 ${alerts.totalBefore}건 → ${alerts.totalAfter}건. 사람에게 가는 통지와 대시보드 화면 검수는 하지 않았다. HAProxy: 서버를 비우고 되돌리는 롤링 패치를 실제 보안 패치에 적용. 로드밸런서 자체의 이중화는 없다.`);
{
  const rows6 = [
    ["KVM · libvirt", ["VM 6 · 망 2 · 풀 1", "AppArmor 원인 추적"], ["다중 호스트", "라이브 마이그레이션"]],
    ["Terraform · Ansible", ["재생성 약 10분", "멱등성 · 드리프트"], ["대규모", "협업 구성"]],
    ["PostgreSQL · WAL-G", ["시점 복구", "손실 · 삭제 복구 측정"], ["대기 서버 복제", "대용량 복구"]],
    ["Ceph", ["OSD 3 + RGW", "OSD 정지 시험"], ["다중 노드", "실제 디스크 고장"]],
    ["관측 · 알림", ["규칙 17 · 억제 3", `통지 ${alerts.totalBefore} → ${alerts.totalAfter}`], ["사람에게 통지", "화면 검수"]],
    ["HAProxy", ["비우기 · 롤링 패치"], ["LB 이중화"]],
  ];
  const tw = 2.6, okx = M + tw + 0.3, okw = 5.2, ngx = okx + okw + 0.4, ngw = W - M - ngx, g = 0.12, cg = 0.15;
  head(okx, Y0, okw, "해 봄", C.accent2); head(ngx, Y0, ngw, "안 해 봄", C.accent1);
  const rh = (YB - Y0 - 0.45 - g * 5) / 6;
  rows6.forEach(([t, oks, ngs], i) => {
    const y = Y0 + 0.45 + i * (rh + g);
    node(M, y, tw, rh, t, null, { titlePt: 16 });
    const put = (x0, w0, items, kind) => { const cw = (w0 - cg * (items.length - 1)) / items.length; items.forEach((s, k) => chip(x0 + k * (cw + cg), y, cw, rh, s, kind, { pt: 14 })); };
    put(okx, okw, oks, "ok"); put(ngx, ngw, ngs, "ng");
  });
}

// ══ 2. 결과 요약 ══════════════════════════════════════════════════════
// 측정값을 보이기 전에 RPO·RTO가 무엇을 재는지 먼저 그린다(1회차 페르소나 검토).
pres.addSection({ title: "결과 요약" }); section = "결과 요약";
content("재해 복구와 복구 훈련",
  "docs/paper.md 2.1절의 재해 복구 개념 그림. 재해 복구(Disaster Recovery, DR)는 큰 사고 뒤에 서비스와 데이터를 되살리는 일이다. 묻는 것은 둘이다. RPO(Recovery Point Objective, 얼마나 잃는가): 복구 뒤에 사라진 데이터의 시간 폭. RTO(Recovery Time Objective, 얼마나 멈추는가): 다시 쓸 수 있을 때까지의 시간. "
  + "두 질문 모두 같은 수단(DB 서버 밖에 둔 전체 백업과 WAL)으로 답하고, 그 수단이 되는지는 두 방법으로 확인한다. 화살표가 모였다가 다시 갈라지는 것은 RPO와 RTO가 두 방법 모두에서 재진다는 뜻이다. "
  + "복구 훈련(drill)은 운영은 그대로 두고 다른 곳에 복원해 보는 것, 장애 주입은 실제로 망가뜨리고 복구하는 것이다. 백업 파일이 쌓여 있다는 것과 복구된다는 것은 다르다. 이 프로젝트는 두 방법을 모두 실행했다(청록).");
{
  const lx = 1.75, rx = 7.2, nw = 4.4, cx = (W - nw) / 2, a1 = lx + nw / 2, a2 = rx + nw / 2, am = W / 2, h = 0.95, st = 1.43;
  const lab = (t, i) => txt(t, { x: M, y: Y0 + i * st, w: 1.1, h, fontSize: 15, bold: true, valign: "middle", color: C.accent3 });
  ["목적", "묻는 것", "수단", "확인"].forEach(lab);
  node(cx, Y0, nw, h, "재해 복구 (DR)", null, { titlePt: 19 });
  node(lx, Y0 + st, nw, h, "RPO", "얼마나 잃는가", { titlePt: 19, subPt: 14 });
  node(rx, Y0 + st, nw, h, "RTO", "얼마나 멈추는가", { titlePt: 19, subPt: 14 });
  node(cx, Y0 + 2 * st, nw, h, "전체 백업 + WAL", "DB 서버 밖에 보관", { titlePt: 19, subPt: 14 });
  chip(lx, Y0 + 3 * st, nw, h, "복구 훈련", "ok", { sub: "격리 VM에 복원", pt: 19, subPt: 14 });
  chip(rx, Y0 + 3 * st, nw, h, "장애 주입", "ok", { sub: "실제로 망가뜨림", pt: 19, subPt: 14 });
  const split = (i) => { const y1 = Y0 + i * st + h, y2 = Y0 + (i + 1) * st, mid = (y1 + y2) / 2; seg(am, y1, am, mid); elbow([[am, mid], [a1, mid], [a1, y2]]); elbow([[am, mid], [a2, mid], [a2, y2]]); };
  const join = (i) => { const y1 = Y0 + i * st + h, y2 = Y0 + (i + 1) * st, mid = (y1 + y2) / 2; seg(a1, y1, a1, mid); seg(a2, y1, a2, mid); seg(a1, mid, a2, mid); arrow(am, mid, am, y2); };
  split(0); join(1); split(2);
}

content("RPO · RTO: 시간축",
  "측정값을 읽기 전에 무엇을 쟀는지부터. RPO는 마지막으로 보관된 데이터와 장애 사이의 폭이다. 측정 RPO는 '응답받았는데 복구 뒤에 없는 주문' 가운데 가장 이른 것부터 장애 시각까지의 시간이다(chaos/analyze.py). "
  + `기준은 설정한 보관 주기다. 10초 주기에서 측정 RPO ${range(rpo(chaos.s10))}초(${chaos.s10.length}회)는 주기 안에 있다. `
  + "RTO는 장애부터 다시 쓸 수 있을 때까지다. 실제 운영에서는 사람이 장애를 알아채고 복구를 결정하는 시간(감지·판단)이 앞에 붙는다. 이 프로젝트의 측정 RTO는 장애를 낸 스크립트가 곧바로 복구를 시작한 값이라 감지·판단 시간이 들어 있지 않다(미측정). "
  + `측정 RTO는 장애 시각부터 복구 뒤 첫 주문이 성공하기까지이며, 대표값은 10초 주기 ${chaos.s10.length}회의 ${range(chaos.s10.map((r) => r.measured_rto_seconds))}초다(두 주기 ${chaos.s60.length + chaos.s10.length}회를 모두 세면 ${range([...chaos.s60, ...chaos.s10].map((r) => r.measured_rto_seconds))}초). RPO와 RTO 모두 같은 10초 주기 ${chaos.s10.length}회에서 잰 값이다. 간격은 개념도이고 실제 비율이 아니다.`
  + flowRef("a", "b"));
{
  const lw = 2.7, x0 = M + lw + 0.3, x1 = W - M - 2.9, fx = x0 + 2.6, rows = [Y0 + 0.2, Y0 + 2.0, Y0 + 3.45], bh = 0.5;
  const axis = (y, marks) => { arrow(x0, y, x1 + 0.3, y); marks.forEach(([x, t, k]) => { if (k === "x") blocked(x, y); else dotAt(x, y, 0.16, THEME.colors.dk2);
    txt(t, { x: x - 1.0, y: y + 0.18, w: 2.0, h: 0.3, fontSize: 13, bold: true, align: "center", color: k === "x" ? C.accent1 : C.text1 }); }); };
  // RPO
  txt("RPO · 잃는 폭", { x: M, y: rows[0], w: lw, h: 1.0, fontSize: 18, bold: true, valign: "middle", color: C.text1 });
  bar(x0 + 0.6, rows[0] + 0.1, fx - x0 - 0.6, bh, C.accent5);
  txt("잃음", { x: x0 + 0.6, y: rows[0] + 0.1, w: fx - x0 - 0.6, h: bh, fontSize: 14, bold: true, align: "center", valign: "middle", color: C.text1 });
  axis(rows[0] + bh + 0.3, [[x0 + 0.6, "마지막 보관", "d"], [fx, "장애", "x"]]);
  chip(x1 + 0.5, rows[0], W - M - x1 - 0.5, 1.2, `측정 ${range(rpo(chaos.s10))}초`, "ok", { sub: `10초 주기 ${chaos.s10.length}회 · 주기 안`, pt: 16, subPt: 13 });
  // RTO 실제 운영
  const ex = fx + 1.6, rx = x1 - 0.1;
  txt("RTO · 실제 운영", { x: M, y: rows[1], w: lw, h: 1.0, fontSize: 18, bold: true, valign: "middle", color: C.text1 });
  // 하지 않은 것(미측정)은 주황 테두리. 점선은 막힌 길에만 쓴다.
  cur.addShape(pres.ShapeType.rect, { x: fx, y: rows[1] + 0.1, w: ex - fx, h: bh, fill: { type: "none" }, line: { color: THEME.colors.accent1, width: 2 }, objectName: `bar-${++seq}` });
  txt("감지 · 판단", { x: fx, y: rows[1] + 0.1, w: ex - fx, h: bh, fontSize: 14, bold: true, align: "center", valign: "middle", color: C.accent1 });
  bar(ex, rows[1] + 0.1, rx - ex, bh, C.accent6);
  txt("복구", { x: ex, y: rows[1] + 0.1, w: rx - ex, h: bh, fontSize: 14, bold: true, align: "center", valign: "middle", color: C.text1 });
  axis(rows[1] + bh + 0.3, [[fx, "장애", "x"], [rx, "다시 쓰기 가능", "d"]]);
  chip(x1 + 0.5, rows[1], W - M - x1 - 0.5, 1.2, "감지 · 판단", "ng", { sub: "미측정", pt: 16, subPt: 13 });
  // RTO 이 프로젝트
  const px = fx + (rx - ex);
  txt("RTO · 이 측정", { x: M, y: rows[2], w: lw, h: 1.0, fontSize: 18, bold: true, valign: "middle", color: C.text1 });
  bar(fx, rows[2] + 0.1, px - fx, bh, C.accent6);
  txt("복구 · 바로 시작", { x: fx, y: rows[2] + 0.1, w: px - fx, h: bh, fontSize: 14, bold: true, align: "center", valign: "middle", color: C.text1 });
  axis(rows[2] + bh + 0.3, [[fx, "장애", "x"], [px, "다시 쓰기 가능", "d"]]);
  chip(x1 + 0.5, rows[2], W - M - x1 - 0.5, 1.2, `측정 ${range(chaos.s10.map((r) => r.measured_rto_seconds))}초`, "ok", { sub: `10초 주기 ${chaos.s10.length}회 · 바로 복구`, pt: 16, subPt: 13 });
  const fy = rows[2] + 1.45;
  chip(M, fy, CW, YB - fy, "측정 RTO에 사람의 감지 · 판단 시간 없음", "ng", { pt: 16 });
}

content("측정값 여섯",
  "수치의 출처는 docs/paper.md 부록 C에 있다. 12/2 교차 검토(AI 검토 세션 4개)에서 원자료로 다시 계산해 일치를 확인했다. 실습 규모(초당 5~10건)에서 조건당 1~6회 잰 값이라 분포가 아니라 범위로 읽어야 한다. 타일 위의 질문이 각 숫자가 답하는 것이다. 청록 타일은 미리 정한 기준(전부 통과, 설정 주기 안, 기대 알림 전부, 실패 0)을 통과한 값이고, 회색 타일은 기준 없이 전후를 비교하거나 놓친 것이 있는 값이다. "
  + `① 백업으로 정말 복구되는가: 최신 백업을 격리 VM에 복원해 대조, 정상 실행 ${restore.n}회 모두 통과(${RESTORE_CUTOFF_LABEL} 실행까지, run_id ${RESTORE_CUTOFF} 이하. 보고서와 같은 집합), 쓰기 가능까지 ${restore.min}~${restore.max}초. `
  + `② 디스크를 잃으면 얼마나 잃는가: WAL 보관 주기 10초에서 ${chaos.s10.length}회 잰 측정 RPO(잃은 데이터의 시간 폭). 기준은 설정 주기 10초이고 모두 그 안이다. `
  + `③ 장애를 알아채는가: 직접 정한 장애 5종(각 1회)의 기대 알림 ${alerts.expected}건(7종)이 모두 도착. 분모 ${alerts.expected}는 시나리오마다 기대한 알림 수의 합이다. 그 밖의 장애(DB 서버 자체의 정지)에서 누락이 하나 발견돼 고쳤다. ④ 알림이 과하지 않은가: 같은 장애에서 나간 통지 수, 원인 알림 누락 ${alerts.missed}건. `
  + "⑤ 설정이 몰래 바뀌면 아는가: 손으로 바꾼 설정 중 점검이 잡은 것. 코드에 없는 것이 새로 생긴 1건은 못 봄. ⑥ 패치할 때 서비스가 끊기는가: 웹 서버를 미리 비우고 실제 보안 패치를 올렸을 때 실패한 요청(1회).");
{
  const tiles = [
    ["① 복구되는가", `${restore.n} / ${restore.n}`, "회", `~${RESTORE_CUTOFF_LABEL} · ${restore.min}~${restore.max}초에 복원`, "ok"],
    ["② 얼마나 잃는가 · RPO", range(rpo(chaos.s10)), "초", `10초 주기 ${chaos.s10.length}회 · 주기 안`, "ok"],
    ["③ 알아채는가", `${alerts.expected} / ${alerts.expected}`, "건", "기대 알림 · 장애 5종", "ok"],
    ["④ 알림이 과하지 않은가", `${alerts.totalBefore} → ${alerts.totalAfter}`, "건", `통지 수 · 원인 누락 ${alerts.missed}`, null],
    ["⑤ 바뀐 설정을 아는가", `${drift.hostsFound} / ${drift.injected}`, "건", "놓침: 코드 밖 추가", null],
    ["⑥ 패치 중 끊기는가", `${realRolling.failed} / ${num(realRolling.total)}`, "건", "실제 보안 패치 · 1회", "ok"],
  ];
  // 타일 색의 뜻: 청록 = 정한 기준을 통과한 값, 회색 = 기준 없이 비교·참고하는 값
  const ky = Y0 - 0.12;
  bar(M, ky + 0.07, 0.4, 0.2, C.accent6, null); txt("기준 통과", { x: M + 0.5, y: ky, w: 1.4, h: 0.34, fontSize: 13, bold: true, valign: "middle", color: C.text1 });
  bar(M + 2.0, ky + 0.07, 0.4, 0.2, C.background2, null); txt("비교 · 참고 값 (기준 없음)", { x: M + 2.5, y: ky, w: 3.4, h: 0.34, fontSize: 13, bold: true, valign: "middle", color: C.text1 });
  const ty0 = ky + 0.45, cw = (CW - 0.6) / 3, ch = (YB - ty0 - 0.3) / 2;
  tiles.forEach(([l, v, u, s, k], i) => stat(M + (i % 3) * (cw + 0.3), ty0 + Math.floor(i / 3) * (ch + 0.3), cw, ch, l, v, u, s, k));
}

// ══ 2-1. 복구 흐름 ════════════════════════════════════════════════════
// 시나리오마다 구성 요소가 무엇을 누구에게 넘겨 복구가 이뤄지는지 스윔레인으로 그린다(2026-12-03 사용자 지적: 측정값만 있고 흐름이 없다).
// 근거 정리: docs/paper.md 4.10절, 보고서 그림 docs/figures/paper_parts/part_z.py(cz-*). 시각은 모두 UTC(KST = UTC + 9).
// 모든 시나리오를 swim() 하나로 그린다. 가로줄 순서, 단계 번호(①~⑨), 범례가 모든 장에서 같다.
//   칸: [id, 줄, 열, 이름표, 색(null | "ok" | "ng"), { db: 굵은 테두리(DB 데이터), dash: 점선 테두리(필요할 때만), n: false(차례 번호 없음),
//         span: 열 수, xo · w: 열 안에서 칸의 시작 · 폭 비율(세로 화살표가 옆을 지나가게 할 때) }]
//   화살표: [시작 칸, 끝 칸, { un: 주황(이 실행에 없음), conn: 연결을 거는 쪽, blocked: 막힌 길, ax: 세로 화살표의 가로 위치 비율, via: "src" }]
const LANES = ["사용자", "로드밸런서", "웹", "DB", "백업 도구", "백업 저장소", "관측 · 알림", "운영\n스크립트·사람"];
const SW = { lw: 1.36, hy: 1.28, hh: 0.3, ly: 1.62, ty: 6.28, th: 0.52, gc: 0.26, ch: 0.42 };
SW.cx0 = M + SW.lw + 0.1; SW.p = (SW.ty - 0.04 - SW.ly) / LANES.length;
// 차례 번호: 진회색 원 안의 숫자(14pt). 위의 ①~⑨(공통 단계)와 구별한다.
function orderBadge(cx, cy, n) {
  const d = 0.3;
  cur.addShape(pres.ShapeType.ellipse, { x: cx - d / 2, y: cy - d / 2, w: d, h: d, fill: { color: THEME.colors.dk2 }, line: { type: "none" }, objectName: `order-${++seq}` });
  cur.addText(String(n), { isTextBox: true, x: cx - d / 2 - 0.05, y: cy - d / 2, w: d + 0.1, h: d, margin: 0, align: "center", valign: "middle", fontSize: 14, bold: true, color: C.background1, objectName: `order-text-${seq}` });
}
const FLOW_LEGEND_W = 2.9;
function flowLegend() {
  const x0 = W - M - FLOW_LEGEND_W, h = 0.34, y1 = 0.42, y2 = 0.84;
  chip(x0, y1, 0.8, h, "해결", "ok", { pt: 14 });
  chip(x0 + 0.9, y1, FLOW_LEGEND_W - 0.9, h, "문제 · 재지 않음", "ng", { pt: 14 });
  node(x0, y2, 1.3, h, "DB 데이터", null, { titlePt: 14, lineW: 3 });
  orderBadge(x0 + 1.6, y2 + h / 2, 1);
  txt("일어난 차례", { x: x0 + 1.8, y: y2, w: FLOW_LEGEND_W - 1.8, h, fontSize: 14, bold: true, valign: "middle", color: C.text1 });
}
function flowSlide(key, title, o, notes) {
  content(title, notes);
  if (need(title, W - 2 * M - FLOW_LEGEND_W - 0.15, 28) > 0.6) fail(`흐름 장 제목이 범례와 겹친다: ${title}`);
  if (key) { FLOWNO[key] = FLOWNO[key] || { at: slideNo, n: 0 }; FLOWNO[key].n++; }
  flowLegend();
  swim(o);
}
function swim(o) {
  const n = o.cols.length, cw = (W - M - SW.cx0 - SW.gc * (n - 1)) / n;
  const colX = (c) => SW.cx0 + c * (cw + SW.gc), laneY = (l) => SW.ly + l * SW.p;
  const orange = (t) => t.startsWith("!");
  const plain = (t) => (orange(t) ? t.slice(1) : t);
  // 왼쪽: 시나리오 표시, 줄 이름, 시각 줄 이름
  txt(o.tag, { x: M, y: SW.hy, w: SW.lw, h: SW.hh, fontSize: 14, bold: true, align: "center", valign: "middle", color: C.text1 });
  LANES.forEach((name, i) => {
    const y = laneY(i);
    box(M, y + 0.02, SW.lw, SW.p - 0.04, C.text2);
    txt(name, { x: M, y: y + 0.02, w: SW.lw, h: SW.p - 0.04, fontSize: 14, bold: true, align: "center", valign: "middle", color: C.background1 });
    if (i > 0) seg(SW.cx0 - 0.05, y, W - M, y, { color: "E5E7EB", width: 0.75 });
  });
  txt("시각 · UTC", { x: M, y: SW.ty, w: SW.lw, h: 0.26, fontSize: 14, bold: true, align: "center", color: C.accent3 });
  txt("걸린 시간", { x: M, y: SW.ty + 0.26, w: SW.lw, h: 0.26, fontSize: 14, bold: true, align: "center", color: C.accent3 });
  seg(SW.cx0 - 0.05, SW.ty - 0.02, W - M, SW.ty - 0.02, { color: THEME.colors.dk2, width: 1 });
  // 위: 단계(①~⑨), 아래: 실측 시각 두 줄. "!"로 시작하면 주황(이 실행에서 재지 않음 · 다른 실행의 값)
  o.cols.forEach(([h, t1, t2, un], c) => {
    const x = colX(c);
    txt(h, { x, y: SW.hy, w: cw, h: SW.hh, fontSize: 14, bold: true, align: "center", valign: "middle", color: un ? C.accent1 : C.text1 });
    [t1, t2].forEach((t, k) => t && txt(plain(t), { x, y: SW.ty + k * 0.26, w: cw, h: 0.26, fontSize: 14, bold: k === 0, align: "center",
      color: orange(t) || (un && k === 0) ? C.accent1 : C.text1 }));
  });
  // 칸
  const cells = {};
  let k = o.start || 1;
  o.cells.forEach(([id, l, c, t, kind, op = {}]) => {
    const span = op.span || 1, full = span * cw + (span - 1) * SW.gc;
    const x = colX(c) + (op.xo || 0) * full, w = full * (op.w || 1), y = laneY(l) + (SW.p - SW.ch) / 2;
    const num = op.n === false ? null : k++;
    const [fill, line] = kind === "ok" ? [C.accent6, THEME.colors.accent2] : kind === "ng" ? [C.accent5, THEME.colors.accent1] : [C.background1, THEME.colors.dk2];
    box(x, y, w, SW.ch, fill, { line, lineW: op.db ? 3 : 1.25, dash: op.dash });
    const tx = x + (num ? 0.22 : 0.06);
    txt(t, { x: tx, y, w: x + w - 0.06 - tx, h: SW.ch, fontSize: 14, bold: true, align: "center", valign: "middle", color: C.text1 });
    if (num) orderBadge(x + 0.06, y + 0.01, num);
    if (cells[id]) throw new Error(`흐름 칸 이름이 겹친다: ${id}`);
    cells[id] = { x, y, w, l };
  });
  // 화살표: 같은 열이면 세로, 같은 줄이면 가로, 그 밖에는 열 사이 틈으로 꺾는다
  const mid = (b) => b.y + SW.ch / 2;
  (o.arrows || []).forEach(([a0, b0, op = {}]) => {
    const a = cells[a0], b = cells[b0];
    if (!a || !b) throw new Error(`흐름 화살표의 칸이 없다: ${a0} → ${b0}`);
    const style = { color: op.un ? THEME.colors.accent1 : undefined, conn: op.conn };
    const lo = Math.max(a.x, b.x), hi = Math.min(a.x + a.w, b.x + b.w);
    if (a.l !== b.l && hi > lo) {
      // 막힌 길은 칸 오른쪽 끝 가까이에 긋고 ✕는 열 사이 틈에 둔다(칸 사이가 좁아 ✕가 칸에 가리지 않게)
      const x = lo + (hi - lo) * (op.ax === undefined ? (op.blocked ? 0.92 : 0.5) : op.ax);
      const [y1, y2] = a.l < b.l ? [a.y + SW.ch, b.y] : [a.y, b.y + SW.ch];
      if (op.blocked) {
        seg(x, y1, x, y2, { dash: true, color: THEME.colors.accent1 });
        txt("✕", { x: x + 0.04, y: (y1 + y2) / 2 - 0.15, w: 0.3, h: 0.3, fontSize: 16, bold: true, align: "center", valign: "middle", color: C.accent1 });
      } else arrow(x, y1, x, y2, null, style);
    } else if (a.l === b.l) arrow(a.x + a.w, mid(a), b.x, mid(b), null, style);
    else {
      const gx = op.via === "src" ? a.x + a.w + SW.gc / 2 : b.x - SW.gc / 2;
      elbow([[a.x + a.w, mid(a)], [gx, mid(a)], [gx, mid(b)], [b.x, mid(b)]], style);
    }
  });
}
// 줄 번호(LANES의 차례)
const U = 0, LB = 1, WB = 2, DB = 3, BT = 4, BS = 5, OB = 6, OP = 7;

pres.addSection({ title: "복구 흐름" }); section = "복구 흐름";
content("복구 흐름: 공통 아홉 단계",
  "측정값(RPO, RTO)만으로는 복구 때 무엇이 무엇에게 넘어가는지 보이지 않는다. 그래서 장애 시나리오마다 구성 요소가 차례로 일을 넘기는 흐름을 같은 틀로 그렸다(docs/paper.md 4.10절, 보고서 그림 cz-*). 이 장은 그 틀이다. "
  + "가로는 공통 단계 아홉 개다. ① 장애 → ② 감지 → ③ 판단 → ④ 중지·격리 → ⑤ 복원(백업 가져오기) → ⑥ 재생·재기동 → ⑦ 검증 → ⑧ 서비스 복귀 → ⑨ 사후 조치(새 전체 백업 등). 뒤의 모든 흐름 장이 같은 번호를 쓴다. "
  + "세로는 구성 요소 여덟 줄이다. 사용자(부하 생성기), 로드밸런서(HAProxy), 웹(Nginx·Flask 2대), DB(PostgreSQL), 백업 도구(WAL-G·Restic), 백업 저장소(Ceph RGW·OSD), 관측·알림(node exporter·VictoriaMetrics·vmalert·Alertmanager), 운영(Ansible 플레이북·장애 주입 스크립트·systemd 타이머·smoke, 그리고 사람의 자리). "
  + "칸 윗줄은 그 단계에서 그 구성 요소가 하는 일, 아랫줄은 그 일을 한 시나리오 글자다. a 데이터 디스크 손실, b 주문 전부 삭제, c 저장 디스크(OSD) 1개 장애, d 백업 저장소 차단, e 웹 앱 정지, f DB 서버 정지, g 매일 복구 검증, h 추가 시나리오 D(설정 파일 파손 → Restic 복원), i 추가 시나리오 A(타임라인 분기 재복구). "
  + "모든 시나리오가 이 표의 일부 칸만 지난다. 예를 들어 a는 ①④⑤⑥⑧⑦⑨를, e는 ①②④⑥⑧을 지난다. 칸은 실제로 일어난 순서로 놓았으므로 시나리오에 따라 ⑧이 ⑦보다 먼저 온다(자동 복구에서는 DB가 쓰기 가능해지는 순간 주문이 먼저 돌아온다). "
  + "③ 판단 칸은 모든 시나리오에서 주황이다. 장애 주입 스크립트는 장애를 낸 직후 곧바로 복구를 시작했기 때문에 사람이 알림을 받고 판단하는 시간은 어느 실행에도 들어 있지 않다(재지 않음). ② 감지의 알림 시간은 같은 장애를 낸 별도의 알림 훈련(docs/reports/alerts/)에서 잰 값이다. "
  + "칸 색: 주황 = 장애·문제·재지 않음, 청록 = 복귀·해결, 굵은 테두리 = DB 데이터, 점선 테두리 = 필요할 때만 있는 것(복구 검증의 격리 VM).");
{
  flowLegend();
  const n = 9, gap = 0.04, cw = (W - M - SW.cx0 - gap * (n - 1)) / n, hy = 1.28, hh = 0.56, ly = hy + hh + 0.06, p = (YB - ly) / LANES.length;
  const colX = (c) => SW.cx0 + c * (cw + gap);
  ["①\n장애", "②\n감지", "③\n판단", "④\n중지·격리", "⑤\n복원", "⑥\n재생·재기동", "⑦\n검증", "⑧\n서비스 복귀", "⑨\n사후 조치"].forEach((t, c) =>
    txt(t, { x: colX(c), y: hy, w: cw, h: hh, fontSize: 14, bold: true, align: "center", valign: "middle", color: c === 2 ? C.accent1 : C.text1 }));
  LANES.forEach((name, i) => {
    const y = ly + i * p;
    box(M, y + 0.02, SW.lw, p - 0.04, C.text2);
    txt(name, { x: M, y: y + 0.02, w: SW.lw, h: p - 0.04, fontSize: 14, bold: true, align: "center", valign: "middle", color: C.background1 });
  });
  // [단계, 줄, 하는 일, 시나리오, 색, 테두리]
  const cyc = [
    [0, U, "주문 실패", "a h", "ng"], [0, WB, "앱 정지", "e", "ng"], [0, DB, "DB 장애", "a b f h i", "ng", "db"], [0, BS, "OSD · 차단", "c d", "ng"], [0, OP, "장애 주입", "모두", "ng"],
    [1, LB, "점검 실패", "e h"], [1, WB, "/healthz", "e f h"], [1, BS, "down 표시", "c"], [1, OB, "알림", "c d e f"],
    [2, OP, "사람 판단", "재지 않음", "ng"],
    [3, LB, "서버 빼기", "e"], [3, DB, "DB 중지", "a b i", null, "db"], [3, BT, "삭제 멈춤", "d"], [3, BS, "사본 2개로", "c"], [3, OP, "격리 VM", "g", null, "dash"],
    [4, BT, "백업 받기", "a b g h i"], [4, BS, "백업 내줌", "a b g h i"], [4, OP, "복원 실행", "a b g h i"],
    [5, WB, "앱 시작", "e"], [5, DB, "재생 · 기동", "a b f g h i", null, "db"], [5, BT, "밀린 WAL", "d"], [5, BS, "OSD 기동", "c"],
    [6, BT, "2/3 백업", "c"], [6, OP, "조회 · 대조", "a b d g h i"],
    [7, U, "주문 성공", "a b h i", "ok"], [7, LB, "다시 넣기", "e h", "ok"], [7, BS, "정상 복귀", "c", "ok"], [7, OB, "알림 해소", "e f", "ok"],
    [8, BT, "새 백업", "a b d i"], [8, OB, "판정 지표", "g"], [8, OP, "점검 · 삭제", "g h"],
  ];
  cyc.forEach(([c, l, t, who, kind, border]) => {
    const x = colX(c), y = ly + l * p + 0.02, h = p - 0.04;
    const [fill, line] = kind === "ok" ? [C.accent6, THEME.colors.accent2] : kind === "ng" ? [C.accent5, THEME.colors.accent1] : [C.background1, THEME.colors.dk2];
    box(x, y, cw, h, fill, { line, lineW: border === "db" ? 3 : 1.25, dash: border === "dash" });
    const tw = cw - 0.06;
    if (need(t, tw, 14) + need(who, tw, 14) > h + 0.03) fail(`단계 표 칸에 글자가 넘친다: ${t}`);
    cur.addText([{ text: t, options: { fontSize: 14, bold: true, color: C.text1, breakLine: true } }, { text: who, options: { fontSize: 14, color: kind === "ng" && c === 2 ? C.accent1 : C.accent3 } }],
      { isTextBox: true, x: x + 0.03, y, w: tw, h, margin: 0, align: "center", valign: "middle", objectName: `cycle-${++seq}` });
  });
}

const a10 = chaos.s10.find((r) => r.id === "20261201-113422-disk-loss");
if (!a10) throw new Error("복구 흐름 a의 실행(20261201-113422-disk-loss)이 없다");
flowSlide("a", "복구 흐름 a · 디스크 손실 → 최신 시점 복구", {
  tag: "시나리오 a",
  cols: [["평상시", "부하 11:34:24", "초당 5건"], ["① 장애", "11:35:21.7", "실패 +0.2초"], ["②③ 감지·판단", "재지 않음", "!이 실행에 없음", true],
         ["④ 중지", "+0.3초 시작", "3.5초"], ["⑤⑥ 복원·재생", "6.7 + 4.2초", "타임라인 16"], ["⑧ 복귀 → ⑦⑨", "11:35:35.4", `RTO ${a10.measured_rto_seconds}초`]],
  cells: [["u1", U, 0, "주문 5건/초"], ["w1", WB, 0, "주문 저장"], ["d1", DB, 0, "WAL 기록", null, { db: 1 }], ["t1", BT, 0, "wal-push"], ["s1", BS, 0, "pg-backups"],
          ["o1", OP, 1, "디스크 지움", "ng"], ["d2", DB, 1, "데이터 없음", "ng", { db: 1 }], ["w2", WB, 1, "주문 실패", "ng"],
          ["m1", OB, 2, "알림 자리", "ng", { n: false }], ["m2", OP, 2, "사람 판단", "ng", { n: false }],
          ["o2", OP, 3, "플레이북"], ["d3", DB, 3, "중지 · 준비", null, { db: 1 }],
          ["t2", BT, 4, "WAL-G 받기"], ["s2", BS, 4, "백업 · WAL", null, { n: false }], ["d4", DB, 4, "재생 · 승격", "ok", { db: 1 }],
          ["u2", U, 5, "주문 재성공", "ok"], ["o3", OP, 5, "상태 조회"], ["t3", BT, 5, "전체 백업"], ["s3", BS, 5, "새 백업", null, { n: false, w: 0.62 }]],
  arrows: [["u1", "w1"], ["w1", "d1"], ["d1", "t1"], ["t1", "s1"], ["o1", "d2"], ["w2", "d2", { blocked: 1 }], ["d2", "m1", { un: 1 }], ["m1", "m2", { un: 1 }],
           ["m2", "o2"], ["o2", "d3"], ["d3", "t2"], ["t2", "s2", { conn: 1, ax: 0.25 }], ["s2", "t2", { ax: 0.75 }], ["t2", "d4"], ["d4", "u2"],
           ["o2", "o3"], ["o3", "t3", { ax: 0.85 }], ["t3", "s3"]],
},
  "처음 시나리오 a: DB 데이터 디스크를 잃고 최신 시점으로 복구한다. 실행 docs/reports/chaos/20261201-113422-disk-loss(WAL 보관 주기 10초 6회 중 측정 RTO가 가장 긴 마지막 실행). 스크립트 chaos/run-scenario.sh disk-loss, 플레이북 ansible/pitr-restore.yml. "
  + "칸 폭은 시간 비율이 아니고 아래 줄의 시각만 실측이다. 시각은 UTC(KST = UTC + 9). 칸 왼쪽 위의 숫자가 일어난 차례다. "
  + "1~5 평상시: 부하 생성기가 초당 5건 주문을 웹 서버 두 대에 바로 보낸다(로드밸런서를 거치지 않는다. chaos/loadgen.py 기본 대상이 웹 두 대). 웹이 주문을 저장하면 PostgreSQL이 WAL에 적고, WAL-G wal-push가 닫힌 WAL을 Ceph RGW의 pg-backups 버킷으로 보낸다(archive_timeout 10초). 부하 시작 11:34:24.1, 장애 57.6초 전. "
  + "6~8 장애: 스크립트가 PostgreSQL을 KILL로 멈추고 데이터 디스크를 umount, wipefs, dd로 지운다(11:35:21.741, run-scenario.sh [3/7]). 주문은 0.2초 뒤(11:35:21.897)부터 실패한다. 점선 ✕는 웹이 DB에 닿지 못하는 막힌 길이다. "
  + "②③ 감지·판단(주황): 이 실행에는 없다. 스크립트가 장애 직후 곧바로 복구를 시작했기 때문이다. 운영이라면 PostgresDown 알림이 울리고 사람이 복구를 결정하는 자리이고, 그 시간은 재지 않았다. "
  + "9~10 중지: Ansible 플레이북이 0.3초 뒤(11:35:21.993) 시작해 작업 'PostgreSQL 중지', '데이터 디스크 준비', '현재 데이터 디렉터리를 옆으로 옮김', '새 데이터 디렉터리 생성'을 한다(3.5초, restore.json stop_and_prepare). "
  + "11~12 복원·재생: WAL-G가 RGW에 접속해(회색 속 빈 화살표가 연결을 거는 쪽) 전체 백업을 내려받는다(작업 '백업 내려받기' = walg backup-fetch, 6.7초). PostgreSQL이 restore_command = walg wal-fetch로 WAL을 받아 재생하고 승격한다(4.2초, 타임라인 16). "
  + `13 복귀: 주문이 11:35:35.378에 다시 성공한다. 웹은 DB에 저절로 다시 붙는다. 측정 RTO ${a10.measured_rto_seconds}초. 14~15 확인·사후: 플레이북이 '복구 후 상태 조회'(주문 6119건, 타임라인 16)를 하고 '새 타임라인에서 전체 백업 실행'(ti-pg-backup@full, 5.7초)으로 끝난다(11:35:43.108). 자동 복구라 ⑧이 ⑦보다 먼저 온다. `
  + `결과: 응답받은 주문 중 ${a10.lost_acked_orders}건 손실, 측정 RPO ${a10.measured_rpo_seconds}초(report.md). 10초 주기 ${chaos.s10.length}회의 범위는 RPO ${range(rpo(chaos.s10))}초, RTO ${range(chaos.s10.map((r) => r.measured_rto_seconds))}초. `
  + "재지 않은 것: 감지·판단 시간, 이 실행에서의 알림, 로드밸런서를 거칠 때의 동작. 플레이북이 기록한 '복구 시작부터 쓰기 가능까지' 14.4초가 측정 RTO보다 긴 까닭은 확인하지 않았다(1초 간격으로 확인한 뒤 시각을 찍기 때문으로 추정).");

flowSlide("b", "복구 흐름 b · 주문 전부 삭제 → 직전 시점 복구", {
  tag: "시나리오 b",
  cols: [["평상시", "부하", "초당 5건"], ["① 삭제", "02:14:05.6", "서비스 계속"], ["②③ 감지·판단", "재지 않음", "!맞는 규칙 없음", true],
         ["④ 중지", "02:14:05.7", "3.5초"], ["⑤⑥ 복원·재생", "5.3 + 5.4초", "목표 T까지"], ["⑧ 복귀 → ⑦⑨", "02:14:20.0", `RTO ${del2.measured_rto_seconds}초`]],
  cells: [["u1", U, 0, "주문 5건/초"], ["w1", WB, 0, "주문 저장"], ["d1", DB, 0, "WAL 기록", null, { db: 1 }], ["t1", BT, 0, "wal-push"], ["s1", BS, 0, "pg-backups"],
          ["o1", OP, 1, "주문 삭제", "ng"], ["d2", DB, 1, "주문 0건", "ng", { db: 1 }], ["u2", U, 1, "계속 성공"],
          ["m1", OB, 2, "규칙 없음", "ng", { n: false }], ["m2", OP, 2, "T 찾기", "ng", { n: false }],
          ["o2", OP, 3, "플레이북 · T"], ["d3", DB, 3, "중지 · 보존", null, { db: 1 }], ["u3", U, 3, "주문 실패", "ng"],
          ["t2", BT, 4, "WAL-G 받기"], ["s2", BS, 4, "백업 · WAL", null, { n: false }], ["d4", DB, 4, "T까지 재생", "ok", { db: 1 }],
          ["u4", U, 5, "주문 재성공", "ok"], ["o3", OP, 5, "상태 조회"], ["t3", BT, 5, "전체 백업"], ["s3", BS, 5, "새 백업", null, { n: false, w: 0.62 }]],
  arrows: [["u1", "w1"], ["w1", "d1"], ["d1", "t1"], ["t1", "s1"], ["o1", "d2"], ["u2", "d2"], ["m1", "m2", { un: 1 }], ["m2", "o2"], ["o2", "d3"],
           ["u3", "d3", { blocked: 1 }], ["d3", "t2"], ["t2", "s2", { conn: 1, ax: 0.25 }], ["s2", "t2", { ax: 0.75 }], ["t2", "d4"], ["d4", "u4"],
           ["o2", "o3"], ["o3", "t3", { ax: 0.85 }], ["t3", "s3"]],
},
  "처음 시나리오 b: 사람이 주문을 전부 지운 사고를 지우기 직전 시점으로 되돌린다. 실행 docs/reports/chaos/20261202-021248-accidental-delete(10초 주기). 스크립트 chaos/run-scenario.sh accidental-delete, 플레이북 ansible/pitr-restore.yml(-e target_time=T). a와 같은 플레이북이고 목표 시각만 다르다. "
  + "1~5 평상시는 a와 같다(부하는 웹 두 대에 바로). "
  + "6~8 장애: 사람 실수를 대신하는 스크립트가 한 접속에서 목표 시각 T(02:14:05.672512Z)를 기록한 직후 DELETE FROM orders를 실행한다(02:14:05.621). a와 달리 서비스는 멈추지 않는다. 주문은 빈 표에 계속 성공한다(8). "
  + "②③ 감지·판단(주황): 주문 수를 보는 알림 규칙이 없어(observability/rules/ti.yml) 맞는 알림이 없다. 실제로는 사람이 알아채고 로그와 감사 기록에서 T를 찾아야 한다. 이 시간은 재지 않았다. "
  + "9~11 중지: 플레이북이 target_time=T로 시작해 'PostgreSQL 중지', '현재 데이터 디렉터리를 옆으로 옮김'을 한다(지우지 않고 남긴다. previous_data_kept: true, 3.5초). DB를 멈춘 때(02:14:07.625)부터 주문이 실패한다(11, 점선 ✕). "
  + "12~13 복원·재생: '사용할 백업 선택'(T 전에 시작한 백업 중 최신) 뒤 backup-fetch(5.3초), recovery_target_time = T까지 WAL을 재생하고 승격(5.4초, 타임라인 2). "
  + `14 복귀: 02:14:20.043에 주문 다시 성공, 측정 RTO ${del2.measured_rto_seconds}초, 중단 12.4초. 15~16: 복구 후 상태 조회(3738건)와 새 타임라인 전체 백업(3.2초, 끝 02:14:24.103). `
  + "결과: T 전에 응답받은 380건 중 손실 0건. 복구를 시작한 뒤(DB 중지 전)에 응답받은 9건은 T 뒤의 주문이라 되돌리면서 사라졌다(설계상). "
  + "재지 않은 것: 삭제를 알아채는 시간, T를 찾는 시간.");

flowSlide("c", "복구 흐름 c · 저장 디스크 1개 장애 → 사본 2개로", {
  tag: "시나리오 c",
  cols: [["평상시", "3중 복제", "size 3 · min 2"], ["① 장애", "02:25:21.8", "osd.1 KILL"], ["② 감지", "+0.8초 down", "!알림 81.2초"],
         ["③④ 판단·격리", "자동 격리", "!판단 재지 않음"], ["⑦ 2/3 검증", "02:26:37 시작", "02:27:47 끝"], ["⑥ 재기동 → ⑧", "02:27:49.1", "OK +12.3초"]],
  cells: [["u0", U, 0, "부하 없음", null, { n: false }], ["t1", BT, 0, "백업 보냄"], ["s1", BS, 0, "OSD 3개"],
          ["o1", OP, 1, "osd.1 KILL", "ng"], ["s2", BS, 1, "osd.1 정지", "ng"],
          ["s3", BS, 2, "down 표시"], ["m1", OB, 2, "OSD 알림", "ng"],
          ["m2", OP, 3, "사람 판단", "ng", { n: false }], ["s4", BS, 3, "사본 2개로"],
          ["o2", OP, 4, "백업 · 검증"], ["t2", BT, 4, "백업 성공", "ok"],
          ["o3", OP, 5, "osd.1 기동"], ["s5", BS, 5, "HEALTH_OK", "ok"]],
  arrows: [["t1", "s1"], ["o1", "s2"], ["s1", "s2"], ["s2", "s3"], ["s3", "m1"], ["m1", "m2", { un: 1 }], ["s3", "s4"], ["m2", "o2"], ["o2", "t2"],
           ["s4", "s5"], ["o2", "o3"], ["o3", "s5"]],
},
  "처음 시나리오 c: 백업 저장소의 저장 디스크(OSD) 3개 중 1개가 죽어도 백업과 복구 검증이 계속되는가. 실행 docs/reports/storage/20261202-022518-osd-failure(12/2 재실행. 같은 날 20261202-021459는 INVALID.md로 무효). 스크립트 chaos/osd-failure.sh. 시각은 events.jsonl을 UTC로 바꾼 값. "
  + "1~2 평상시: WAL-G와 Restic이 RGW로 보낸 객체를 Ceph가 OSD 3개에 3벌 둔다(풀 size 3, min_size 2). 이 훈련에는 부하가 없다(사용자 줄 '부하 없음'). "
  + "3~4 장애: 스크립트가 osd.1을 kill -KILL로 죽인다(02:25:21.817). 5 감지: Ceph 모니터가 0.84초 뒤 osd.1을 down으로 표시한다(02:25:22.654). "
  + "6 알림(그림의 'OSD 알림' = CephOsdDown): VictoriaMetrics가 Ceph 지표를 가져가고(연결은 관측 서버가 건다) vmalert가 CephOsdDown(for 30초)을 평가해 Alertmanager로 보낸다. 이 실행에서는 재지 않았고, 81.2초는 같은 장애를 낸 다른 실행(docs/reports/alerts/20261201-124909-tuned의 osd-down, 질의 지연이 지금과 다를 수 있는 12/1 설정)의 값이다(주황). CephNotHealthy는 억제된다. "
  + "③ 판단은 재지 않음. 7 격리: Ceph가 스스로 osd.1을 빼고 사본 2개로 계속한다(HEALTH_WARN, 객체 33.3% degraded, ceph-degraded.txt). "
  + "8~9 2/3 상태 검증: 스크립트가 변경분 백업(02:26:37~39)과 파일 백업(02:26:40~42)을 돌려 종료 코드 0, 이어서 복구 검증 20261202-022643이 6항목 통과(끝 02:27:47.3). "
  + "10~11 재기동·복귀: osd.1은 스스로 다시 뜨지 않았다(respawned_by_itself false). 스크립트가 systemctl reload snap.microceph.osd로 다시 띄웠고(02:27:49.1, 2/3 상태 147.3초) 12.3초 뒤 HEALTH_OK(약 02:28:01.4, t_revive + 12.3초로 계산). "
  + "재지 않은 것: 사용자 영향(부하 없음), 이 실행에서의 알림, 사람 판단, 실제 디스크 고장.");

flowSlide("d", "복구 흐름 d · 저장소 차단 → 밀린 WAL 업로드", {
  tag: "시나리오 d",
  cols: [["평상시", "WAL 10초마다", ""], ["① 차단", "11:13:42 직전", "대기 0 → 2개"], ["② 감지", "!알림 180.4초", "!415.3초"],
         ["③④ 판단·보호", "!판단 재지 않음", "목록 그대로"], ["⑥ 해제·재전송", "약 11:19:51", "차단 369초"], ["⑦⑨ 확인", "약 11:21:31", "해제 +99.8초"]],
  cells: [["u0", U, 0, "부하 없음", null, { n: false }], ["d1", DB, 0, "WAL 생성", null, { db: 1 }], ["t1", BT, 0, "wal-push"], ["s1", BS, 0, "pg-backups"],
          ["o1", OP, 1, "8080 차단", "ng"], ["s2", BS, 1, "연결 거부", "ng"], ["t2", BT, 1, "WAL 2개 대기", "ng"],
          ["t3", BT, 2, "실패 기록", "ng"], ["m1", OB, 2, "알림 2종", "ng"],
          ["m2", OP, 3, "사람 판단", "ng", { n: false }], ["t4", BT, 3, "목록 보존", "ok"],
          ["o2", OP, 4, "ufw 해제"], ["s3", BS, 4, "8080 열림", "ok"], ["t5", BT, 4, "밀린 WAL"],
          ["d2", DB, 5, "대기 0개", "ok", { db: 1 }], ["o3", OP, 5, "백업 재실행"], ["t6", BT, 5, "종료 코드 0", "ok"]],
  arrows: [["d1", "t1"], ["t1", "s1"], ["o1", "s2"], ["t2", "s2", { blocked: 1 }], ["t2", "t3"], ["t3", "m1"], ["m1", "m2", { un: 1 }], ["t3", "t4"],
           ["m2", "o2"], ["o2", "s3"], ["t4", "t5"], ["t5", "s3"], ["t5", "d2"], ["o2", "o3"], ["o3", "t6"]],
},
  "처음 시나리오 d: DB 서버에서 백업 저장소로 가는 길을 막았을 때 백업 실패가 조용히 멈추지 않고 기록되는가, 길이 열리면 밀린 WAL이 스스로 올라가는가. 실행 docs/reports/storage/20261201-111340-backup-failure. 스크립트 chaos/backup-failure.sh. 결과 파일에는 경과 초만 있어 차단과 해제의 시각은 역산한 값이다(약). "
  + "1~3 평상시: PostgreSQL이 WAL을 만들고 WAL-G wal-push가 pg-backups로 보낸다. 부하는 없고 차단 중에 주문 1건으로 WAL을 만들었다. "
  + "4~6 차단: 스크립트가 ti-backup-1의 ufw에 'reject from 192.168.80.21 to any port 8080'을 넣는다(호스트 방화벽이 아니다). WAL-G가 닿지 못해 보관 대기 파일이 0개에서 2개로 쌓인다(archiver-blocked.json). 점선 ✕가 막힌 길이다. "
  + "7 실패 기록: 동시에 시작한 파일 백업은 13초 만에 종료 코드 1(11:13:55), 변경분 백업은 300초 제한에 걸려 124(11:18:42). 트러블슈팅 006 이후 끝나지 않는 백업도 실패로 남는다. "
  + "8 알림: 결과 JSON → node exporter textfile → VictoriaMetrics → vmalert → Alertmanager로 BackupFailed(for 0초)와 WalArchiveStuck(대기 파일 수, for 2분)이 난다. 이 실행에서는 재지 않았고, WalArchiveStuck 180.4초와 BackupFailed 415.3초는 다른 실행(alerts/20261201-124909-tuned의 s3-block, 12/1 설정)의 값이다(주황). "
  + "③ 판단은 재지 않음. 9 보호: ti-pg-backup.sh는 백업이 실패한 날 오래된 백업 삭제(wal-g delete retain)를 건너뛴다. 목록이 그대로 남았다(backup_list_unchanged_after_failure: true). "
  + "10~12 해제·재전송: 스크립트가 규칙을 지운다(차단 369초). PostgreSQL 보관기는 실패 뒤 최대 60초 쉬고 다시 시도하므로 밀린 WAL이 스스로 올라간다. "
  + "13 확인: pg_stat_archiver의 대기 파일이 해제 99.8초 뒤 0개. 14~15 재실행: 변경분·파일 백업을 다시 돌려 종료 코드 0(11:21:31~36). "
  + "재지 않은 것: 서비스 영향(부하 없음), 이 실행에서의 알림, 사람 판단, 차단과 해제의 정확한 시각.");

flowSlide("e", "복구 흐름 e · 웹 앱 정지 → 빼고 → 복귀", {
  tag: "시나리오 e",
  cols: [["평상시", "LB 점검 2초", ""], ["① 장애", "02:17:11.1", "web-1 tiapp"], ["② LB 감지", "!재지 않음", "설정상 ≤ 4초"],
         ["④ 빼기", "!재지 않음", "!18건 다른 실행"], ["②③ 알림·판단", "02:18:28.3", "+77.2초"], ["⑥ 재기동 → ⑧", "02:19:12.3", "해소 +197.2초"]],
  cells: [["u0", U, 0, "부하 없음", null, { n: false }], ["l1", LB, 0, "2대로 나눔"], ["w1", WB, 0, "web-1 · 2"],
          ["o1", OP, 1, "tiapp 정지", "ng"], ["w2", WB, 1, "앱 정지", "ng"],
          ["l2", LB, 2, "점검 실패", "ng"],
          ["l3", LB, 3, "web-1 빼기"], ["w3", WB, 3, "web-2만"], ["u1", U, 3, "일부 실패", "ng"],
          ["m1", OB, 4, "탐침 알림"], ["m2", OP, 4, "사람 판단", "ng", { n: false }],
          ["o2", OP, 5, "tiapp 시작"], ["w4", WB, 5, "web-1 복귀", "ok"], ["l4", LB, 5, "다시 넣기", "ok"]],
  arrows: [["l1", "w1"], ["o1", "w2"], ["w2", "l2"], ["w2", "m1", { via: "src" }], ["l2", "l3"], ["l3", "w3"], ["m1", "m2", { un: 1 }],
           ["m2", "o2"], ["o2", "w4"], ["w4", "l4"]],
},
  "처음 시나리오 e: 웹 서버 한 대의 앱이 멈추면 로드밸런서가 그 서버를 빼고 남은 서버로 보내고, 앱이 돌아오면 다시 넣는다. 실행 docs/reports/alerts/20261202-021711-after-fixes의 app-down(지금 알림 설정). HAProxy 설정 ansible/roles/haproxy/templates/(option httpchk GET /healthz, inter 2s fall 2 rise 2). 이 장의 요점: 로드밸런서는 설정상 4초 안에 빼고, 알림은 77초 뒤에 온다. "
  + "1~2 평상시: HAProxy가 요청을 웹 두 대에 번갈아 보낸다(roundrobin). 이 알림 훈련에는 부하가 없다. "
  + "3~4 장애: 스크립트가 web-1에서 systemctl stop tiapp으로 Flask 앱만 멈춘다(Nginx는 살아 있다. 02:17:11.130, alert-drill.sh inject_app_down). "
  + "5 LB 감지: HAProxy가 2초마다 web-1의 /healthz를 부르고 2번 연속 실패하면 DOWN으로 본다. 설정상 4초 이내이고, 이 실행에서는 재지 않았다(HAProxy 상태 로그를 남기지 않음). "
  + "6~7 빼기: web-1을 빼고 web-2로만 보낸다. 간접 근거는 유지 끝 조회에 로드밸런서 탐침 실패가 없는 것(alerts-at-hold-end-app-down.json). 8: 빠지기 전 요청은 실패할 수 있다. 실패 18건은 다른 실행(docs/reports/patch/20261202-021043-naive, 비우지 않고 재부팅, 초당 10건)의 web-1 값이다(주황). "
  + "9 알림: 관측 서버의 탐침(blackbox)이 web-1 /healthz 실패를 보고 vmalert가 ServiceProbeFailed(for 30초)를 내 Alertmanager가 통지한다. 02:18:28.29, 장애 77.2초 뒤(notifications.jsonl). TargetDown(web-1)은 억제. 사람 판단은 재지 않음. "
  + "10~12 복귀: 유지 120초 뒤 스크립트가 tiapp을 다시 시작하고(02:19:12.28), HAProxy가 점검 2회 성공 뒤 다시 넣는다(rise 2, 시각은 재지 않음). 해소 통지 02:20:28.30(+197.2초). "
  + "재지 않은 것: HAProxy가 실제로 뺀 시각과 넣은 시각, 앱 정지 때의 사용자 실패(부하 없음), 앱만 멈췄을 때 Nginx가 /healthz에 502를 주는지.");

flowSlide("f", "복구 흐름 f · DB 서버 정지 → 알림 → 재기동", {
  tag: "시나리오 f",
  cols: [["평상시", "15초마다 수집", ""], ["① 장애", "02:00:41.8", "virsh destroy"], ["② 감지", "02:01:39.4", "+57.6초"],
         ["③ 판단", "재지 않음", "", true], ["⑥ 재기동", "02:03:12.2", "유지 150초 뒤"], ["⑦⑧ 확인·해소", "!확인 시각 없음", "해소 +237.6초"]],
  cells: [["u0", U, 0, "부하 없음", null, { n: false }], ["d1", DB, 0, "지표 내보냄"], ["m1", OB, 0, "15초 수집"],
          ["o1", OP, 1, "VM 끄기", "ng"], ["d2", DB, 1, "VM 꺼짐", "ng"], ["w1", WB, 1, "점검 실패", "ng"],
          ["m2", OB, 2, "DB 정지 알림", "ok"],
          ["m3", OP, 3, "사람 판단", "ng", { n: false }],
          ["o2", OP, 4, "VM 켜기"], ["d3", DB, 4, "DB 기동"],
          ["w2", WB, 5, "점검 200", "ok"], ["o3", OP, 5, "확인 끝"], ["m4", OB, 5, "알림 해소", "ok"]],
  arrows: [["d1", "m1"], ["o1", "d2"], ["w1", "d2", { blocked: 1 }], ["d2", "m2"], ["m2", "m3", { un: 1 }], ["m3", "o2"], ["o2", "d3"],
           ["d3", "w2"], ["d3", "m4"], ["o2", "o3"]],
},
  `처음 시나리오 f: DB 서버(VM) 전체가 꺼지면 원인 알림 PostgresDown이 오는가. 실행 docs/reports/alerts/20261202-020041-dbvm-after-2(규칙을 고친 뒤 두 번째). 고치기 전 20261202-014259-dbvm-before에서는 PostgresDown이 오지 않았다. 지표가 0이 되지 않고 사라졌기 때문이고, 규칙이 ti_pg_up == 0 or up{job="node", role="db"} == 0으로 바뀌었다('지표: 0 ≠ 사라짐' 장). `
  + "1~2 평상시: VictoriaMetrics가 15초마다 DB 서버의 node exporter에 접속해 지표를 가져간다(연결은 관측 서버가 걸고 데이터는 DB → 관측). 이 훈련에는 부하가 없다. "
  + "3~5 장애: 스크립트가 virsh destroy ti-db-1로 VM을 끈다(전원을 뽑은 것과 같다. 02:00:41.780). 수집기도 함께 꺼진다. 웹 두 대와 로드밸런서의 탐침이 실패한다(ServiceProbeFailed 3건은 억제, alerts-at-hold-end-db-vm-down.json). 점선 ✕는 웹이 DB에 닿지 못하는 길. "
  + `6 감지: 수집 실패로 up == 0 → vmalert PostgresDown(for 15초) → Alertmanager 통지 02:01:39.37, 장애 ${vmAfter.latency}초 뒤(notifications.jsonl). 같은 길로 TargetDown(Fluent Bit 수집 대상)이 02:02:28.30(+106.5초). `
  + "③ 판단은 재지 않음. 7~8 재기동: 유지 150초 뒤 스크립트가 virsh start ti-db-1(02:03:12.18). PostgreSQL은 충돌 복구를 거쳐 기동한다(스크립트 주석. 로그로 확인하지 않음). "
  + "9~11 확인·해소: 스크립트가 web-1 /healthz를 2초마다 불러 200이면 끝낸다(시각은 기록하지 않음, alert-drill.sh restore_db_vm_down). TargetDown 해소 02:04:28.31, PostgresDown 해소 02:04:39.37(+237.6초). "
  + "재지 않은 것: 서비스가 돌아온 시각, 잃은 데이터(부하 없음), 사람 판단.");

flowSlide("g", "복구 흐름 g · 매일 복구 검증", {
  tag: "시나리오 g",
  cols: [["평상시", "19:30:44", "KST 04:30:44"], ["④ 격리", "+1.2초 생성", "SSH까지 46.1초"], ["⑦ 기준점", "0.6초", "VM 부팅 중"],
         ["⑤⑥ 복원·재생", "4.4 + 4.2초", "쓰기까지 8.6초"], ["⑦ 대조", "1.5초", "전체 61.4초"], ["⑨ 판정·삭제", "성공·실패 무관", "VM 삭제"]],
  cells: [["u0", U, 0, "서비스 계속", null, { n: false }], ["o1", OP, 0, "타이머"],
          ["o2", OP, 1, "Terraform"], ["d1", DB, 1, "격리 VM", null, { dash: 1 }],
          ["d2", DB, 2, "표식 · 기준값", null, { db: 1 }], ["t1", BT, 2, "WAL 올림"], ["s1", BS, 2, "pg-backups"],
          ["o3", OP, 3, "SSH -R 터널"], ["s2", BS, 3, "읽기 전용", null, { n: false, w: 0.66 }], ["t2", BT, 3, "WAL-G 받기", null, { dash: 1 }], ["d3", DB, 3, "복원 · 재생", null, { dash: 1 }],
          ["o4", OP, 4, "6항목 대조"], ["d4", DB, 4, "6항목 통과", "ok", { dash: 1 }],
          ["o5", OP, 5, "VM 삭제"], ["m1", OB, 5, "통과 1 기록", "ok"]],
  arrows: [["o1", "o2"], ["o2", "d1"], ["o2", "d2"], ["d2", "t1"], ["t1", "s1"], ["o2", "o3"], ["s2", "o3"], ["o3", "t2", { ax: 0.85 }], ["t2", "d3"],
           ["o3", "o4"], ["o4", "d4"], ["o4", "o5"], ["o5", "m1"]],
},
  "처음 시나리오 g: 매일 최신 백업을 격리 VM에 복원해 운영 DB와 대조한다. 실행 docs/reports/restore-verify/20261202-193044(UTC 19:30:44 = KST 04:30:44, 호스트의 systemd 타이머가 스스로 시작한 첫 실행). 타이머 backup/systemd/ti-restore-verify.timer(OnCalendar 04:30 Asia/Seoul), 서비스는 sg libvirt -c backup/restore-verify.sh, 플레이북 ansible/restore-verify.yml. 장애와 감지 칸이 없고 운영 서비스는 멈추지 않는다. "
  + "1 평상시: 호스트의 타이머가 restore-verify.sh를 부른다. "
  + "2~3 격리: 스크립트가 Terraform으로 격리 VM ti-restore-1(192.168.81.10, 격리망)을 만든다(1.2초). 부팅 뒤 SSH가 열리기까지 46.1초. 점선 테두리는 검증 때만 있는 것이다. DB 줄에는 운영 DB(굵은 테두리)와 격리 VM의 DB(점선 테두리)가 함께 있다. "
  + "4~6 기준점: VM이 부팅하는 동안 Ansible이 운영 DB에 '표식 삽입과 기준값 계산'(건수, 요약값), 'WAL 세그먼트 전환', '해당 WAL이 저장소에 올라갈 때까지 대기'를 한다(0.6초). "
  + "7~9 복원·재생: 호스트가 격리 VM에 SSH로 접속하며 -R 18080:192.168.80.31:8080을 건다(ansible_ssh_extra_args). 격리 VM의 WAL-G가 127.0.0.1:18080으로 요청하면 SSH 통로를 거쳐 호스트가 RGW에 대신 접속하고, 백업은 RGW → 호스트 → 격리 VM으로 내려온다. 계정은 읽기 전용 restore다. "
  + "작업: '터널을 통해 S3 게이트웨이에 닿는지 확인', 'WAL-G 환경 파일 배포(읽기 전용 계정)', '최신 백업 내려받기'(4.4초), 'PostgreSQL 시작(WAL 재생 시작)'과 쓰기 가능까지(4.2초, 복원 시작부터 쓰기 가능까지 8.6초). "
  + "10~11 대조: 검증 1~5와 운영 백업 보호(6항목) 모두 통과(1.5초). 파이프라인 전체 61.4초. "
  + "12~13 판정·삭제: 성공·실패와 무관하게 Terraform destroy로 VM을 지우고(restore-verify.sh cleanup), VictoriaMetrics import API로 ti_restore_verify_passed 1과 마지막 실행 시각을 넣는다(push_metrics). 실패면 RestoreVerifyFailed(for 0초), 하루 넘게 안 돌면 RestoreVerifyStale. "
  + "실패를 잡는지: 검증기를 일부러 속인 실행(INJECT_FAULT=tamper_row)에서 RestoreVerifyFailed 통지까지 100.3초(다른 실행, alerts/20261201-124909-tuned verify-fail). "
  + "재지 않은 것: 격리 VM 안 단계별 정확한 시각(구간 초만 있다).");

flowSlide("h", "h · 추가 시나리오 D: 설정 파일 → Restic 복원", {
  tag: "추가 시나리오",
  cols: [["평상시", "Restic 스냅샷", "KST 03:07"], ["① 파손", "02:30:42.2", "재시작 +5.7초"], ["②③ 감지·판단", "02:30:48.1", "+0.2초 · 알림 0"],
         ["⑤ 복원", "02:30:49.1", "1.3초"], ["⑦ 대조 → ⑥", "대조 0.6초", "재시작 2.6초"], ["⑧⑨ 정상화", "02:30:54.5", "RTO 12.2초"]],
  cells: [["u1", U, 0, "요청"], ["l1", LB, 0, "HAProxy"], ["w1", WB, 0, "웹 2대"], ["d1", DB, 0, "PostgreSQL", null, { db: 1 }], ["t1", BT, 0, "Restic /etc"],
          ["s1", BS, 0, "file-backups", null, { n: false }],
          ["o1", OP, 1, "pg_hba 파손", "ng"], ["d2", DB, 1, "재시작 실패", "ng", { db: 1 }],
          ["w2", WB, 2, "점검 503", "ng"], ["l2", LB, 2, "2대 DOWN", "ng"], ["u2", U, 2, "503 응답", "ng"], ["m1", OB, 2, "알림 0건", "ng"],
          ["m2", OP, 2, "사람 판단", "ng", { n: false }],
          ["o2", OP, 3, "Restic 복원"], ["s2", BS, 3, "스냅샷", null, { n: false, w: 0.66 }], ["t2", BT, 3, "파일 받기"], ["d3", DB, 3, "파일 되돌림"],
          ["o3", OP, 4, "sha256 대조", "ok"], ["d4", DB, 4, "재시작 성공", "ok", { db: 1 }],
          ["w3", WB, 5, "점검 200", "ok"], ["l3", LB, 5, "2대 복귀", "ok"], ["u3", U, 5, "주문 성공", "ok"], ["o4", OP, 5, "smoke 21개", "ok"]],
  arrows: [["u1", "l1"], ["l1", "w1"], ["w1", "d1"], ["d1", "t1"], ["t1", "s1"], ["o1", "d2"], ["d2", "w2"], ["w2", "l2"], ["l2", "u2"], ["m2", "o2"],
           ["o2", "t2", { ax: 0.85 }], ["s2", "t2"], ["t2", "d3"], ["o2", "o3"], ["o3", "d4"], ["d4", "w3"], ["w3", "l3"], ["l3", "u3"], ["o3", "o4"]],
},
  "추가 시나리오 D(처음 시나리오 a~g 뒤에 더한 것): DB 서버의 설정 파일 pg_hba.conf가 망가져 PostgreSQL이 다시 뜨지 못할 때 Restic 백업에서 그 파일만 되돌린다. 실행 docs/reports/config-restore/20261203-023014-db(db 대상 2회 중 첫 번째. 두 번째 023306-db는 Config RTO 12.1초). "
  + "로드밸런서 대상(haproxy.cfg 삭제, 022436-lb·022724-lb, 9.6초)은 그림에 없다. 스크립트 chaos/etc-config-restore.sh db, 정리 docs/reports/config-restore/README.md. 부하는 로드밸런서(192.168.80.51)로 넣었다. "
  + "1~5 평상시: 사용자 요청이 HAProxy → 웹 두 대 → PostgreSQL로 간다. 각 VM의 /etc는 매일 03:00 KST Restic이 RGW의 file-backups로 올린다(이 실행이 쓴 스냅샷 e9b65ab8, 12/3 03:07 KST). "
  + "6~7 파손: 스크립트가 pg_hba.conf 끝에 잘못된 줄(hostbroken ...)을 붙인다(02:30:42.242). 이때는 영향이 없다. 파일만 바뀌고 실행 중인 상태는 그대로다. 5.7초 뒤 운영자 실수를 대신해 systemctl restart를 하면 시작에 실패한다(could not load pg_hba.conf, journal-broken.txt). "
  + "8~11 감지: 웹의 /healthz가 503을 내고 HAProxy가 웹 두 대를 모두 DOWN으로 보고 사용자는 503을 받는다. 스크립트의 로드밸런서 탐침이 0.2초 뒤 실패를 관측했다(02:30:48.082). 알림은 0건이다. 중단이 4~7초라 for 대기와 수집 주기보다 짧았다(alerts-tail.txt). "
  + "사람 판단(주황)은 재지 않았다. 스크립트가 1.0초 뒤 바로 복원을 시작했다. "
  + "12~14 복원: DB 서버의 Restic이 ti-restic restore latest --host ti-db-1 --include <파일> --target /로 그 파일 하나만 받아 되돌린다(02:30:49.099~50.419, 1.3초). "
  + "15~16 대조 → 재기동: 복원한 파일의 sha256, 소유자, 권한이 원본과 같아야 재기동한다(0.6초). 같지 않으면 멈춘다. 그래서 ⑦이 ⑥보다 먼저다. systemctl restart 성공(02:30:51.036~53.663, 2.6초). "
  + "17~20 정상화: HAProxy가 점검 2회 성공 뒤 웹 두 대를 다시 넣고, 로드밸런서 /healthz가 5회 연속 200인 첫 시각(02:30:54.468)을 정상화로 본다. Config RTO 12.2초(그중 5.7초는 운영자 지연으로 넣은 값). 뒤처리로 WAL 보관 재개(0.4초), smoke 21개 통과, drift 어긋남 0. "
  + "결과: 부하 196건 중 503 32건, 실패 구간 6.2초. 재지 않은 것: 사람이 알아채고 복원 명령을 치기까지(Config RTO의 대부분이 될 것), 망가진 파일을 찾는 시간(미리 알고 있었다), make config(Ansible)로 다시 만드는 길.");

flowSlide("i", "i · 추가 시나리오 A: 타임라인 분기 (1/2)", {
  tag: "추가 시나리오",
  cols: [["평상시", "02:42:01.9", "부하 시작"], ["① 삭제", "02:42:42.4", "T1 · 5214건"], ["③ 잘못된 판단", "02:42:58.1", "!T1 뒤 15.6초", true],
         ["④⑤⑥ 1차", "중단 12.0초", "!타임라인 3"], ["⑦ 1차 확인", "!T1 전 0건", "!틀린 복구"], ["갈래 3에 씀", "25초", "!버려질 주문"]],
  cells: [["u1", U, 0, "주문 5건/초"], ["l1", LB, 0, "HAProxy"], ["w1", WB, 0, "웹 2대"], ["d1", DB, 0, "타임라인 2", null, { db: 1 }], ["t1", BT, 0, "wal-push"],
          ["s1", BS, 0, "pg-backups", null, { n: false }],
          ["o1", OP, 1, "T1 · 삭제", "ng"], ["d2", DB, 1, "주문 0건", "ng", { db: 1 }],
          ["o2", OP, 2, "목표 T2", "ng"],
          ["o3", OP, 3, "1차 PITR"], ["s2", BS, 3, "백업 · WAL", null, { n: false, w: 0.78 }], ["t2", BT, 3, "WAL-G 받기"], ["d3", DB, 3, "타임라인 3", "ng", { db: 1 }],
          ["o4", OP, 4, "T1 전 0건", "ng"],
          ["u2", U, 5, "새 주문"], ["d4", DB, 5, "TL3에 씀", null, { db: 1 }]],
  arrows: [["u1", "l1"], ["l1", "w1"], ["w1", "d1"], ["d1", "t1"], ["t1", "s1"], ["o1", "d2"], ["o1", "o2"], ["o2", "o3"], ["o3", "t2", { ax: 0.9 }], ["s2", "t2"], ["t2", "d3"],
           ["o3", "o4"], ["u2", "d4"]],
},
  "추가 시나리오 A(처음 시나리오 a~g 뒤에 더한 것): 시점 복구의 목표 시각을 잘못 골라 한 번 복구한 뒤, 올바른 시각과 원래 타임라인을 지정해 다시 복구한다. 실행 docs/reports/chaos/20261203-024158-timeline-branch(2차 복구에 타임라인 2를 명시). 스크립트 chaos/timeline-branch-drill.sh, 플레이북 ansible/pitr-restore.yml(-e target_time=... -e target_timeline=2). 이 장은 1차까지, 다음 장이 2차다. "
  + "타임라인은 시점 복구를 할 때마다 갈라지는 가지다('WAL의 일생' 장). 그림의 TL3은 타임라인 3의 줄임이다. "
  + "1~5 평상시: 부하가 로드밸런서를 거쳐 초당 5건 들어오고(부하 시작 02:42:01.9), DB는 타임라인 2에 쓰며 WAL은 pg-backups로 간다. "
  + "6~7 삭제: 스크립트가 T1을 기록한 직후 DELETE FROM orders(5214건)를 한다(02:42:42.447). "
  + "8 잘못된 판단(주황): 사람 대신 스크립트가 사고 뒤의 시각 T2(T1 + 15.6초, 02:42:58.054)를 목표로 고른다. 일부러 틀린 판단을 넣은 것이고 사람의 판단 시간은 재지 않았다. "
  + "9~11 1차 복구: 목표 T2, 타임라인 지정 없음. 같은 백업(..6A_D_..5A, 타임라인 2)에서 복원하고 T2까지 재생하니 주문이 빈 채로 타임라인 3이 된다. 시작 02:42:58.055, 주문 재성공 02:43:12.394, 플레이북 끝 02:43:18.476, 중단 12.0초(summary.md, restore-1.json). "
  + "12 1차 확인: T1 전에 만든 주문이 0건이다(orders-before-t1-after-first.txt). 틀린 복구다. "
  + "13~14 사이: 사용자 주문이 새 갈래(타임라인 3)에 25초 동안 쓰인다(BRANCH_WRITE 기본 25초). 이 주문은 2차 복구에서 버려진다(설계상, 구간 C 196건 중 2차 뒤 0건). "
  + "재지 않은 것: 사람이 틀린 것을 알아채는 시간(스크립트가 바로 조회했다).");

flowSlide("i", "i · 추가 시나리오 A: 타임라인 분기 (2/2)", {
  tag: "추가 시나리오",
  start: 15,
  cols: [["④ 2차 중지", "02:43:47.3", "T1 · 타임라인 2 지정"], ["⑤⑥ 2차 복원·재생", "타임라인 2를 따라 T1까지", "타임라인 4"],
         ["⑧⑨ 복귀·백업", "02:44:00.6", "중단 11.2초"], ["⑦ 2차 확인", "손실 0 / 203건", "5214건 복귀"]],
  cells: [["o1", OP, 0, "2차 PITR · T1 · TL2"], ["d1", DB, 0, "중지 · 보존", null, { db: 1 }],
          ["s1", BS, 1, "타임라인 2의 WAL", null, { n: false }], ["t1", BT, 1, "WAL-G 받기"], ["d2", DB, 1, "T1까지 → TL4", "ok", { db: 1 }],
          ["u1", U, 2, "주문 재성공", "ok"], ["t2", BT, 2, "새 전체 백업"], ["s2", BS, 2, "이력 00000004", null, { n: false }],
          ["o2", OP, 3, "대조 · wal-verify", "ok"], ["d3", DB, 3, "5214건 복귀", "ok", { db: 1 }]],
  arrows: [["o1", "d1"], ["d1", "t1"], ["t1", "s1", { conn: 1, ax: 0.25 }], ["s1", "t1", { ax: 0.75 }], ["t1", "d2"], ["d2", "u1"], ["d2", "t2"], ["t2", "s2"],
           ["o1", "o2"], ["o2", "d3"]],
},
  "추가 시나리오 A의 2차 복구(앞 장에서 이어짐, 차례 번호도 15부터 이어진다). 실행 docs/reports/chaos/20261203-024158-timeline-branch. "
  + "15~16 2차 중지: 플레이북을 목표 T1, target_timeline=2로 시작한다(02:43:47.316). PostgreSQL을 멈추고 현재 데이터(타임라인 3)를 옆으로 옮긴다(지우지 않는다). "
  + "17~18 2차 복원·재생: WAL-G가 같은 백업을 내려받고, 타임라인 2의 WAL을 따라 T1까지 재생한다. 승격하면 타임라인 4가 된다. 타임라인을 지정하지 않으면 PostgreSQL은 가장 최근 가지(latest)를 따른다. 대조 실행 20261203-024519-timeline-branch-latest(타임라인 지정 없음)도 성공했다(손실 0, 5519건 복귀). "
  + "19 복귀: 주문 재성공 02:44:00.592, 2차 중단 11.2초. 20 사후: 각 복구 뒤 새 타임라인에서 전체 백업(1차 4.4초, 2차 4.8초). 저장소에 이력 파일 00000003.history, 00000004.history가 남는다(history-2-after-second.txt). 플레이북 끝 02:44:05.773. "
  + "21~22 2차 확인: T1 전에 응답받은 203건 중 사라진 것 0건, 지운 5214건 복귀(summary.md). WAL-G wal-verify의 integrity·timeline 검사 OK(wal-verify-2-after-second.txt). 플레이북 직후 조회의 전체 주문 수는 5220건이다(restore-2.json). "
  + "칸은 일어난 순서대로 놓았다. 주문이 먼저 돌아오고(⑧) 스크립트의 대조(⑦)가 뒤에 온다. "
  + "재지 않은 것: 사람이 틀린 복구를 알아채는 시간, 버려진 갈래(타임라인 3)에 쓴 주문을 어떻게 처리할지(설계상 사라진다).");

// ══ 3. 문제와 해결 ════════════════════════════════════════════════════
pres.addSection({ title: "문제와 해결" }); section = "문제와 해결";
content("프로비저닝: Permission denied의 층",
  "트러블슈팅 001. 프로비저닝은 VM을 만들고 쓸 수 있게 준비하는 일이다. 뒤의 모든 실험은 VM을 지우고 다시 만들 수 있다는 전제 위에 선다. 현상: VM이 '권한 없음(Permission denied)'으로 시작하지 못했다. "
  + "파일 권한은 정상이었고, VM 실행 계정으로 읽어도 읽혔고, 하나씩 켜도 실패해 동시 시작 경합도 아니었다. 차단 로그도 남지 않아 권한 쪽만 보면 원인이 나오지 않는다. "
  + "결정적 확인은 libvirt의 도우미(virt-aa-helper)가 만드는 AppArmor 프로필(프로그램마다 열 수 있는 파일 목록)을 직접 출력한 것이다. VM 디스크의 경로가 허용 목록에 빠져 있었다. "
  + "해결: 이 프로젝트의 디스크 폴더만 허용 목록에 추가했다. 보안 기능 전체를 끄는 흔한 해결책(security_driver 끄기)은 모든 VM의 격리를 끄므로 택하지 않았다. 증상이 난 층(파일 권한)이 아니라 그 아래층(AppArmor)을 확인한 것이 핵심이다. "
  + "결과: VM 정상 시작(당시 5대, 지금 6대). 12/2 재현: make down 뒤 make up 약 10분(1회, 작업 기록), make check 6대 changed=0(다시 적용해도 바뀐 것 0건).");
{
  const lw = 7.4, g = 0.32, h1 = 0.85, h2 = 1.05;
  let y = Y0;
  chip(M, y, lw, h1, "VM 시작 실패 · Permission denied", "ng", { pt: 17 });
  arrow(M + lw / 2, y + h1, M + lw / 2, y + h1 + g); y += h1 + g;
  const hw = (lw - 0.4) / 3;
  [["파일 권한", "정상"], ["실행 계정 읽기", "정상"], ["동시 시작 경합", "아님"]].forEach(([a, b], i) => {
    chip(M + i * (hw + 0.2), y, hw, h2, a, null, { sub: b, pt: 16, subPt: 14 });
    txt("✕", { x: M + i * (hw + 0.2) + hw - 0.42, y: y + 0.06, w: 0.36, h: 0.36, fontSize: 18, bold: true, align: "center", valign: "middle", color: C.accent1 });
  });
  arrow(M + lw / 2, y + h2, M + lw / 2, y + h2 + g); y += h2 + g;
  chip(M, y, lw, h2, "AppArmor 프로필 (virt-aa-helper)", "ng", { sub: "디스크 경로 누락 · 차단 로그 없음", pt: 17, subPt: 14 });
  arrow(M + lw / 2, y + h2, M + lw / 2, y + h2 + g); y += h2 + g;
  chip(M, y, lw, YB - y, "디스크 폴더만 허용", "ok", { sub: "보안 기능 유지", pt: 17, subPt: 14 });
  const x = M + lw + 0.5, w = W - M - x, sh = (YB - Y0 - 0.5) / 3;
  stat(x, Y0, w, sh, "재생성", "약 10", "분", "make down → make up", null);
  stat(x, Y0 + sh + 0.25, w, sh, "make check", "changed=0", "", "6대", "ok");
  stat(x, Y0 + 2 * (sh + 0.25), w, sh, "VM 시작", "6 / 6", "대", "보안 기능 끄지 않음", "ok");
}

content("백업 저장소: MinIO → Ceph",
  "트러블슈팅 002. S3는 파일을 '버킷'에 넣고 꺼내는, 사실상 표준인 저장 방식이고 MinIO는 처음 계획한 S3 호환 저장소다. MinIO의 공식 다운로드가 410 Gone('영구히 없어졌다')을 돌려줬고 그 응답 본문이 오픈소스판의 보안 업데이트 중단을 안내했다(12/1 확인). "
  + "백업 도구와 저장소가 S3 API라는 약속된 접점으로만 만나게 해 두었기 때문에(바꿔 끼우는 플러그 모양) 그 뒤의 저장소만 Ceph로 바꿨고 WAL-G와 Restic 쪽 설계는 바뀌지 않았다. Garage와 SeaweedFS의 특성은 문서 지식에 근거하며 이 환경에서 돌려 비교하지 않았다. "
  + "결과: 백업과 복원이 동작한다. 용도가 다른 계정(walg ↔ restic)의 버킷 접근은 거부된다(작업 기록). 그러나 VM 사이는 나뉘지 않는다. 모든 VM이 Restic 계정과 암호 하나를 함께 써서, 한 VM을 빼앗기면 다른 VM의 /etc 백업을 읽고 지울 수 있다(주황, 한계). 비밀 파일은 스냅샷에서 빼므로 DB 백업 키로는 번지지 않는다. 12/2 조회: HEALTH_OK(Ceph가 스스로 보고한 정상 상태), 풀 7개 모두 size 3 min_size 2. 한계: 저장소와의 통신에 TLS가 없고 백업 사본은 Ceph 한 곳뿐이다.");
{
  const y = Y0 + 1.5, h = 0.95, g = 0.25, H = 2 * h + g, a = 0.6;
  node(M, y, 2.3, h, "운영 DB", "전체 백업 + WAL", { titlePt: 16, subPt: 13 });
  arrow(M + 2.3, y + h / 2, M + 2.3 + a, y + h / 2);
  node(M + 2.3 + a, y, 2.2, h, "DB 백업", "WAL-G · 암호화", { titlePt: 16, subPt: 13 });
  node(M, y + h + g, 2.3, h, "설정 파일", "각 VM /etc", { titlePt: 16, subPt: 13 });
  arrow(M + 2.3, y + h + g + h / 2, M + 2.3 + a, y + h + g + h / 2);
  node(M + 2.3 + a, y + h + g, 2.2, h, "파일 백업", "Restic · 암호화", { titlePt: 16, subPt: 13 });
  const sx = M + 4.5 + 2 * a;
  arrow(M + 4.5 + a, y + h / 2, sx, y + h / 2);
  arrow(M + 4.5 + a, y + h + g + h / 2, sx, y + h + g + h / 2);
  node(sx, y, 2.4, H, "S3 API", "바꿔 끼우는 접점", { titlePt: 20, subPt: 14 });
  head(sx, y - 0.4, 2.4, "접점은 그대로", C.accent2);
  const cx = sx + 2.4 + a, cw = W - M - cx;
  arrow(sx + 2.4, y + H / 2, cx, y + H / 2);
  chip(cx, y, cw, H, "Ceph", "ok", { sub: "S3 입구 + 저장 디스크 × 3", pt: 20, subPt: 15 });
  chip(cx, Y0, cw, 1.0, "MinIO ✕", "ng", { sub: "배포 중단 (410 Gone)", pt: 18, subPt: 14 });
  arrow(cx + cw / 2, Y0 + 1.0, cx + cw / 2, y, "교체", { labelW: 0.8 });
  const by = y + H + 0.45, bw = (CW - 0.75) / 4, bh = YB - by;
  [["자체 점검 정상", "HEALTH_OK", "ok"], ["저장 영역 7개 모두 3벌", "풀 7 · size 3", "ok"], ["용도 사이 계정 분리", "walg ↔ restic 서로 거부", "ok"], ["VM 사이 분리 없음", "Restic 계정 · 암호 공유", "ng"]]
    .forEach(([t, d, k], i) => chip(M + i * (bw + 0.25), by, bw, bh, t, k, { sub: d, pt: 16, subPt: 13 }));
}

content("장애 범위 일곱",
  `docs/paper.md 4.5절의 표와 그림. 확인 칸의 단위가 다르다: ①은 다시 쓸 수 있기까지의 시간, ②는 잃은 데이터의 시간 폭(RPO)이다. 백업 저장소는 DB와 다른 VM에 있어 DB 쪽의 일(①②③⑤)에서는 함께 죽지 않는다. 호스트를 잃으면(⑦) 함께 죽는다. ① DB 프로세스 정지: 데이터 디스크와 백업이 남는다. 직접 멈춰 봤고 다시 쓸 수 있기까지 57초. `
  + `② 데이터 디스크 손실: 저장소의 전체 백업과 WAL이 남는다. 10회 실행, 10초 주기 ${chaos.s10.length}회의 측정 RPO ${range(rpo(chaos.s10))}초. ③ 사람이 주문을 모두 삭제: ②와 같다. 1회 실행, 지우기 직전 시각까지 복구. `
  + "④ 저장 디스크(OSD, Ceph에서 디스크 하나를 맡는 프로세스) 1개 고장: 나머지 2개의 사본. 1개를 죽인 채 백업과 복구 검증 통과. ⑤ DB VM 전체 손실: 알림이 오는 것만 확인, 복구는 해 보지 않았다. ⑥ 백업 VM 전체 손실: 운영 DB와 서비스는 계속되지만 그 전의 백업은 돌아오지 않는다. 해 보지 않았다. "
  + "⑦ 호스트 손실: 남는 것이 없다. 백업 사본이 호스트 밖에 없는 것이 한계다. 맨 아래 줄: DB 서버가 가진 키는 둘이다. 백업 계정(오래된 백업을 정리하느라 삭제 권한이 있다)과 백업 복호화 키(/etc/wal-g/env). 그래서 DB 서버가 탈취되면 백업을 지울 수도 읽을 수도 있다. Ceph에는 지우지 못하게 잠그는 기능(객체 잠금)이 있지만 이 프로젝트에서는 쓰지 않았다(한계)."
  + flowRef("a", "b", "c", "f"));
{
  const data = [
    ["① DB 프로세스 정지", "디스크 · 백업", "다시 쓰기까지 57초", "ok"],
    ["② 데이터 디스크 손실", "백업 + WAL", `잃은 폭 ${range(rpo(chaos.s10))}초 · 10초 주기`, "ok"],
    ["③ 주문 전부 삭제", "백업 + WAL", "직전까지 복구", "ok"],
    ["④ 저장 디스크 1개 고장", "사본 2개", "백업 · 검증 통과", "ok"],
    ["⑤ DB VM 전체 손실", "백업 + WAL", "알림만 확인", null],
    ["⑥ 백업 VM 전체 손실", "운영 DB", "미시험", "ng"],
    ["⑦ 호스트 손실", "없음", "한계", "ng"],
  ];
  const w1 = 4.2, w2 = 3.2, x2 = M + w1 + 0.55, x3 = x2 + w2 + 0.55, w3 = W - M - x3, g = 0.1;
  head(M, Y0, w1, "망가지는 것"); head(x2, Y0, w2, "남는 것"); head(x3, Y0, w3, "확인");
  const th = 0.62, rh = (YB - Y0 - 0.42 - g * 6 - th - 0.2) / 7;
  data.forEach(([a, b, c, k], i) => {
    const y = Y0 + 0.42 + i * (rh + g);
    node(M, y, w1, rh, a, null, { titlePt: 15, align: "left" });
    arrow(M + w1, y + rh / 2, x2, y + rh / 2);
    node(x2, y, w2, rh, b, null, { titlePt: 15 });
    chip(x3, y, w3, rh, c, k, { pt: 15 });
  });
  chip(M, YB - th, CW, th, "DB 서버 탈취 → 가진 키: 백업 삭제 권한 · 복호화 키 → 백업 삭제 · 읽기 가능", "ng", { pt: 16 });
}

content("복구 검증 파이프라인",
  `make restore-verify. 격리 VM은 운영 서버와 통하지 않는 별도 네트워크에 잠깐 만드는 VM이고, 표식은 복원 직전에 운영 DB에 넣는 확인용 한 줄이다. 표식이 복원본에 있으면 최신 변경까지 복원된 것이다. `
  + `검증 6개 항목: 앞의 3개(표식 복원, 건수 일치, 내용 요약값 일치)는 운영 DB와 대조, 뒤의 3개(행마다 확인값, 테이블·인덱스 물리 구조 검사, 복원본의 WAL 전송이 꺼져 운영 백업을 덮어쓰지 않음)는 복원본 자체 검사다. `
  + `정상 실행 ${restore.n}회(${RESTORE_CUTOFF_LABEL} 실행까지, run_id ${RESTORE_CUTOFF} 이하인 결과 파일 중 주입 시험 제외. 보고서와 같은 집합. 주문 ${num(restore.cmin)}건~${num(restore.cmax)}건 규모, ${restore.small}회는 10건 미만) 모두 통과, 복원 시작부터 쓰기 가능까지 ${restore.min}~${restore.max}초. 권한 오류로 시작하지 못한 1회는 무효 처리했다. `
  + "검증기 자신도 시험했다: 복원본 한 줄을 바꾸면 실패(종료 코드 1)로 판정한다. 한계: 주문이 0건이면 건수·내용·행 무결성 항목은 따질 것이 없어 그냥 통과한다(12/2부터 리포트가 경고). 백업 사본이 같은 호스트에 있으므로 재해 복구(DR) 훈련은 아니다. "
  + "자주 받는 질문: 복구 검증을 돌리면 운영 DB가 멈추는가 → 멈추지 않는다, 복원은 격리 VM에서 한다. 실제로 망가뜨려 본 적은 없는가 → 장애 주입에서 데이터 디스크와 주문을 실제로 지운 뒤 복구했다. "
  + "백업 서버도 같은 네트워크인데 함께 망가지지 않는가 → DB 쪽의 일이면 백업은 남고, 호스트를 잃으면 함께 잃는다. 백업 서버는 두 네트워크에 걸쳐 있는가 → 아니다. 서비스 네트워크(192.168.80.31) 하나뿐이고 격리 VM(192.168.81.10)은 호스트를 거치는 SSH 역방향 포트 전달 하나로만 접근한다. "
  + "DB 서버가 탈취되면 백업은 안전한가 → 아니다. DB 서버의 백업 계정에는 오래된 백업을 정리하느라 삭제 권한이 있다(복구 검증용 계정만 읽기 전용). '운영과 같다'는 어디까지인가 → 주문 테이블의 건수, 내용 요약값, 줄별 체크섬, 구조 검사이며 바이트 단위 비교는 아니다."
  + flowRef("g"));
{
  const steps = [["격리 VM 생성", ".81.10"], ["표식 기록", "운영 DB"], ["백업 복원", "백업 + WAL"], ["6개 항목 검증", null], ["판정 기록", "리포트 · 지표"], ["VM 삭제", null]];
  const sw = (CW - 5 * 0.35) / 6, sy = Y0 + 0.25, sh = 1.05;
  steps.forEach(([a, b], i) => {
    const x = M + i * (sw + 0.35);
    node(x, sy, sw, sh, a, b, { titlePt: 15, subPt: 13 });
    badge(x + sw / 2 - 0.19, sy - 0.22, i + 1, C.text2, 0.38);
    if (i < 5) arrow(x + sw, sy + sh / 2, x + sw + 0.35, sy + sh / 2);
  });
  const cy = sy + sh + 0.75, cw = (CW - 5 * 0.15) / 6, chh = 1.0, half = 3 * cw + 2 * 0.15;
  head(M, cy - 0.4, half, "운영 DB와 대조"); head(M + half + 0.15, cy - 0.4, half, "복원본 자체 검사");
  ["표식", "건수", "내용 요약값", "행 체크섬", "물리 구조", "WAL 전송 꺼짐"].forEach((t, i) => chip(M + i * (cw + 0.15), cy, cw, chh, t, null, { pt: 15 }));
  const ty = cy + chh + 0.35, th = YB - ty, tw = (CW - 0.6) / 3;
  stat(M, ty, tw, th, `정상 실행 · ${RESTORE_CUTOFF_LABEL}까지`, `${restore.n} / ${restore.n}`, "회 통과", null, "ok");
  stat(M + tw + 0.3, ty, tw, th, "쓰기 가능까지", `${restore.min}~${restore.max}`, "초", null, "ok");
  stat(M + 2 * (tw + 0.3), ty, tw, th, "복원본 1줄 변조 시험", "실패 판정", "", null, "ok");
}

content("RPO: 주기 단축 직후의 손실",
  `트러블슈팅 005. WAL은 DB가 모든 변경을 먼저 적는 기록이고, 이것을 백업 저장소로 올리는 간격이 전송 주기(archive_timeout)다. 측정 RPO는 장애로 잃은 데이터가 몇 초 분량인가다. `
  + `주기를 60초에서 10초로 줄인 직후, 장애 전에 응답받은 ${chaos.broken.acked_before_boundary}건 가운데 ${chaos.broken.lost_acked_orders}건이 사라졌다. DB가 재시작된 지 87초 뒤였다. 주기를 바꾸느라 DB를 재시작했는데 이후 약 5분 동안 WAL이 저장소로 올라가지 않았다. `
  + "수동 전환은 동작했고 첫 자동 전환은 재시작 5분 1초 뒤였다(작업 기록). 체크포인트 프로세스가 처음 깨어날 때까지 검사가 돌지 않는다는 것은 추정이고, 확인하지 못했다. "
  + `우회: DB가 시작될 때마다 체크포인트(메모리의 변경을 디스크에 확정하는 작업)를 한 번 일으킨다(ti-pg-wake-checkpointer). 그 뒤 10초 주기 ${chaos.s10.length}회의 측정 RPO는 ${range(rpo(chaos.s10))}초. 60초 주기 ${chaos.s60.length}회: ${range(rpo(chaos.s60))}초. `
  + `측정 RTO(장애가 난 때부터 다시 쓸 수 있을 때까지)는 10초 주기 ${chaos.s10.length}회에서 ${range(chaos.s10.map((r) => r.measured_rto_seconds))}초, 두 주기 ${chaos.s60.length + chaos.s10.length}회를 모두 세면 ${range([...chaos.s60, ...chaos.s10].map((r) => r.measured_rto_seconds))}초다. 측정 조건이 달랐던 실행 2회는 그래프와 범위에서 뺐다: 범위에서 뺀 첫 측정 53.1초(60초 주기, 측정 방법을 고치기 전)와 0.0초(장애 시각을 호스트에서 기록한 실행). 그래프의 회색 세로선은 설정한 보관 주기(60초 묶음은 60초, 10초 묶음은 10초)이고, 막대가 세로선 안에 있으면 설정한 주기 안에서 잃은 것이다. 우회 전 막대(${chaos.broken.measured_rpo_seconds}초)는 10초 주기인데 세로선을 훨씬 넘었다. 60초 주기의 ${Math.min(...rpo(chaos.s60))}초는 장애가 WAL 전환 직후에 걸린 우연이다. 손실 건수(${chaos.broken.lost_acked_orders}건)는 오른쪽 흐름에만 적었다. 문서에서는 이 전송을 'WAL 보관'이라고 부른다.`
  + flowRef("a"));
{
  const items = [...chaos.s60.map((r, i) => ({ label: `60초 주기 ${i + 1}`, value: r.measured_rpo_seconds, color: C.accent4, text: `${r.measured_rpo_seconds.toFixed(1)}초` })),
    { label: "10초 · 우회 전", value: chaos.broken.measured_rpo_seconds, color: C.accent1, text: `${chaos.broken.measured_rpo_seconds.toFixed(1)}초`, textColor: C.accent1, gap: 0.14 },
    ...chaos.s10.map((r, i) => ({ label: `10초 주기 ${i + 1}`, value: r.measured_rpo_seconds, color: C.accent2, text: `${r.measured_rpo_seconds.toFixed(1)}초`, gap: i === 0 ? 0.14 : 0 }))];
  const av = YB - Y0;
  bars(M, Y0, 7.3, items, { title: "디스크 손실 실험별 측정 RPO (초)", labelW: 2.1, rowH: (av - 0.45 - 0.28) / items.length, valueW: 0.9, max: 80, fixedValue: true });
  // 설정한 보관 주기를 같은 축에 점선으로 둔다(기준선). 60초 묶음에는 60, 10초 묶음에는 10.
  const bl = bars.last, top = (it) => it._y, n60 = chaos.s60.length;
  const vline = (v, a, b) => seg(bl.xOf(v), top(items[a]) + 0.02, bl.xOf(v), top(items[b]) + bl.rh - 0.02, { color: THEME.colors.accent3, width: 2.25 });
  vline(60, 0, n60 - 1); vline(10, n60, items.length - 1);
  txt("세로선 = 설정한 보관 주기", { x: M + 4.4, y: Y0, w: 2.9, h: 0.3, fontSize: 13, bold: true, align: "right", color: C.accent3 });
  const x = 8.35, w = W - M - x, n = 6, g = 0.2, h = (av - g * (n - 1)) / n;
  [["주기 60 → 10초", null], ["DB 재시작", null], ["WAL 약 5분 미전송", "ng"], [`응답받은 주문 ${chaos.broken.lost_acked_orders}건 손실`, "ng"], ["시작 시 체크포인트", "ok"], [`RPO ${range(rpo(chaos.s10))}초 · 주기 안`, "ok"]].forEach(([t, k], i) => {
    const y = Y0 + i * (h + g);
    chip(x, y, w, h, t, k, { pt: 16 });
    if (i < n - 1) arrow(x + w / 2, y + h, x + w / 2, y + h + g);
  });
}

content("멈춘 백업 = 실패 기록 없음",
  `트러블슈팅 006. 실험: DB에서 백업 저장소로 가는 연결을 일부러 막고 백업을 실행했다. 유닛은 리눅스(systemd)가 관리하는 서비스나 예약 작업 하나이고, activating은 '아직 실행 중'이라는 상태다. 고치기 전: hang-observed.txt에 유닛 activating, backup-push 630초, wal-push 426초. `
  + "결과 파일에는 직전의 성공 기록이 그대로 남았고 WAL 전송 오류 횟수는 0이었다. 틀린 암호화 키로 복원해도 9분 넘게 재시도했다. "
  + `고친 뒤(result.json): 아래 두 갈래는 같은 차단에서 따로 일어나는 일이고 차례가 아니다. 위 갈래: 제한 시간 300초를 넘기면 작업을 끊고 실패로 기록한다(종료 코드 124 = 시간 초과로 끊김). 아래 갈래: 올라가지 못하고 쌓인 WAL 파일 수를 감시해 알림을 낸다. 결과 파일 값: exit_code 124와 1, 유닛 failed, 대기 파일 2개, failed_count 0, 차단 해제 99.8초 뒤 회복. 동작 확인이 '마지막 성공이 언제였는가'도 보고, 올라가지 못하고 쌓인 WAL 파일 수를 감시한다. WalArchiveStuck은 기준선 훈련에서 ${alerts.wal}초에 도착했다. `
  + "종료 코드(프로그램이 끝나며 남기는 숫자, 0이면 성공)만으로 실패를 감지하면 끝나지 않는 작업을 놓친다. 교차 검토: 당시 전체 백업이 7개였으므로 이 시험은 오래된 백업 삭제를 건너뛰는 것까지 증명하지는 못한다. 틀린 키로 복원할 때 300초에 끊기는지는 고친 뒤 다시 확인하지 않았다."
  + flowRef("d"));
{
  const lw = 1.7, ew = 2.0, g = 0.4, nw = (CW - lw - 0.3 - ew - 3 * g) / 3, lh = 1.75, y1 = Y0 + 0.3, y2 = y1 + lh + 0.8;
  const lane = (y, name, items) => {
    laneLabel(M, y, lw, lh, name);
    const ex = M + lw + 0.3;
    evt(ex, y + (lh - 1.15) / 2, ew, 1.15, "저장소 차단");
    items.forEach(([t, s, k], i) => {
      const x = ex + ew + g + i * (nw + g);
      chip(x, y, nw, lh, t, k, { sub: s, pt: 17, subPt: 15 });
      arrow(i === 0 ? ex + ew : x - g, y + lh / 2, x, y + lh / 2);
    });
  };
  lane(y1, "고치기 전", [["백업 작업", "630초째 실행 중 (activating)", "ng"], ["결과 파일", "직전 성공 그대로", "ng"], ["오류 횟수", "0", "ng"]]);
  // 고친 뒤: 저장소 차단 하나에서 두 갈래가 따로 나온다(백업 작업의 시간 초과, 쌓이는 WAL 감시). 둘은 차례가 아니다.
  laneLabel(M, y2, lw, lh, "고친 뒤");
  const ex = M + lw + 0.3, sh = (lh - 0.15) / 2, x0 = ex + ew + g, xa = (i) => x0 + i * (nw + g);
  evt(ex, y2 + (lh - 1.15) / 2, ew, 1.15, "저장소 차단");
  const ya = y2, yb = y2 + sh + 0.15;
  chip(xa(0), ya, nw, sh, "백업 작업", null, { sub: "300초 넘김", pt: 16, subPt: 13 });
  chip(xa(1), ya, 2 * nw + g, sh, "시간 초과 → 실패로 기록", "ok", { sub: "종료 코드 124 · 작업 상태 failed", pt: 16, subPt: 13 });
  chip(xa(0), yb, nw, sh, "WAL 보관", null, { sub: "못 올린 WAL 쌓임", pt: 16, subPt: 13 });
  chip(xa(1), yb, 2 * nw + g, sh, "쌓인 WAL 수 감시 → 알림", "ok", { sub: `WalArchiveStuck · ${alerts.wal}초에 도착`, pt: 16, subPt: 13 });
  [ya, yb].forEach((y) => { arrow(ex + ew, y + sh / 2, xa(0), y + sh / 2); arrow(xa(0) + nw, y + sh / 2, xa(1), y + sh / 2); });
}

// 감사 규칙 장과 하드닝 장 앞에 "파일에 적은 설정 ≠ 실행 중인 상태" 개념을 먼저 그린다(2회차 페르소나 검토).
// 비유는 "선언 · 상태 · 동작" 장(뒤쪽)과 같은 레시피 · 냉장고를 쓴다.
content("설정 파일 ≠ 실행 중인 상태",
  "뒤의 두 장(감사 규칙, 하드닝)과 검토 뒤 수정의 eth0 건이 모두 이 그림에 기댄다. 설정 파일은 디스크에 적힌 글이고, 프로그램이나 커널(운영체제의 핵심부)이 실제로 따르는 것은 메모리에 올라가 있는 값이다. 파일을 실행 중인 상태로 올리는 일을 적재(불러오기)라고 한다. "
  + "비유: 파일은 레시피, 적재는 레시피대로 장을 봐서 냉장고에 넣는 일, 실행 중인 상태는 냉장고 안에 실제로 있는 재료다. 레시피를 고쳐도 장을 보지 않으면 냉장고는 그대로다. 요리의 맛(동작)은 뒤쪽 '선언 · 상태 · 동작' 장에서 다룬다. "
  + "예 셋: ① 감사 규칙: /etc/audit/rules.d의 파일에 14줄을 적었지만 augenrules --load가 중간에 멈춰 커널에는 12줄만 올라갔다(트러블슈팅 007). 커널에 올라간 규칙은 auditctl -l로 본다. "
  + "② 커널 값: 하드닝이 /etc/sysctl.d에 적고 적용했지만 ufw가 방화벽을 다시 읽을 때마다 자기 파일(/etc/ufw/sysctl.conf)의 값으로 다시 썼다. 실행 중 값은 sysctl -n으로 본다. "
  + "③ 네트워크 장치 값: conf.all·conf.default에 적은 값이 이미 있는 장치(eth0)에는 다 걸리지 않았다. 장치 이름으로 조회해서야 보였다. "
  + "그래서 파일이 맞는지만 보지 않고 실행 중인 상태를 직접 조회해 확인한다(오른쪽 열).");
{
  const lw = 1.75, ag = 0.4, x0 = M + lw + 0.1, cw = (W - M - x0 - 3 * ag) / 4, X = (k) => x0 + k * (cw + ag);
  ["파일에 적은 설정", "적재 (불러오기)", "실행 중인 상태", "확인"].forEach((t, k) => head(X(k), Y0, cw, t, k === 3 ? C.accent2 : C.accent3));
  const rowsC = [
    ["비유", [["레시피", null], ["장 봐서 넣기", null], ["냉장고 안의 재료", null], ["냉장고를 열어 봄", "ok"]]],
    ["감사 규칙", [["규칙 파일 14줄", null], ["augenrules --load", null], ["커널에 12줄", "ng"], ["auditctl -l", "ok"]]],
    ["커널 값", [["/etc/sysctl.d", null], ["적용 뒤 ufw가 다시 씀", null], ["다른 값", "ng"], ["sysctl -n", "ok"]]],
    ["장치 값", [["conf.all · default", null], ["이미 있는 장치엔 일부만", null], ["eth0 값 다름", "ng"], ["장치 이름으로 조회", "ok"]]],
  ];
  const rh = 0.82, g = 0.16, ry0 = Y0 + 0.45;
  rowsC.forEach(([name, cells], i) => {
    const y = ry0 + i * (rh + g) + (i > 0 ? 0.15 : 0);
    txt(name, { x: M, y, w: lw, h: rh, fontSize: 17, bold: true, valign: "middle", color: i === 0 ? C.accent3 : C.text1 });
    cells.forEach(([t, k], j) => {
      chip(X(j), y, cw, rh, t, k, { pt: 15 });
      if (j < 3) arrow(X(j) + cw, y + rh / 2, X(j + 1), y + rh / 2);
    });
  });
  const fy = ry0 + 4 * (rh + g) + 0.15 + 0.1;
  chip(M, fy, CW, YB - fy, "파일이 맞아도 실행 중인 상태는 다를 수 있다 → 상태를 직접 조회", null, { pt: 17 });
}

content("감사 규칙: 적힌 14 ≠ 올라간 12",
  "트러블슈팅 007. 앞 장 그림의 첫 예다. 감사 규칙은 누가 어떤 파일을 열고 어떤 명령을 실행했는지 남기게 하는 설정이다. 파일에 적고 커널에 올려야(적재) 동작한다. '백업 키를 사람이 읽으면 기록이 남는가'를 확인하려고 DB 서버에서 키 파일을 읽었는데 기록이 남지 않았다. "
  + "Ansible은 failed=0, auditd는 active, make check는 changed=0이었고 감사 로그도 쌓이고 있었다(규칙과 무관하게 기본으로 남는 기록이었다). auditctl -l로 커널을 보니 규칙이 12개였다(파일에는 14개). 14와 12는 감사 규칙의 줄 수다. 커널은 운영체제의 핵심부로, 감사 규칙은 파일에 적는 것만으로는 동작하지 않고 커널에 올려야(적재) 동작한다. "
  + "경과: 첫 실행에서 없는 폴더를 가리키는 규칙에서 적재가 멈춰 앞부분만 올라갔다. 규칙을 고친 실행에서 파일이 바뀌어 적재 후속 작업(핸들러)이 예약됐지만 뒤의 다른 작업이 실패했고, Ansible은 플레이가 실패하면 예약된 핸들러를 실행하지 않는다. "
  + "그다음 실행은 파일이 이미 맞으므로 '변경 없음'이라 적재가 다시 예약되지 않았다. '파일이 바뀌면 적재한다'는 구조는 한 번 어긋나면 다시 맞출 계기가 없다. "
  + "해결: 후속 작업에 맡기지 않고, 실행할 때마다 커널에 올라간 규칙 수를 세어 파일과 다르면 실패시킨다(내용 비교는 아니다).");
{
  const lw = 6.6, g = 0.25, n = 4, h = (YB - Y0 - g * (n - 1)) / n;
  [["첫 실행", "커널에 올리다 중간에 멈춤", null], ["규칙 고친 실행", "뒤처리(핸들러) 예약 → 다른 작업 실패", "ng"], ["다음 실행", "파일 변경 없음 → 다시 안 올림", null], ["남은 상태", "오류 없이 어긋남", "ng"]].forEach(([t, s, k], i) => {
    const y = Y0 + i * (h + g);
    chip(M, y, lw, h, t, k, { sub: s, pt: 17, subPt: 15 });
    if (i < n - 1) arrow(M + lw / 2, y + h, M + lw / 2, y + h + g);
  });
  const x = M + lw + 0.6, w = W - M - x, bw = (w - 0.7) / 2, bh = 1.6;
  stat(x, Y0, bw, bh, "규칙 파일", "14", "개", "적힌 규칙", null);
  txt("≠", { x: x + bw, y: Y0, w: 0.7, h: bh, fontSize: 32, bold: true, align: "center", valign: "middle", color: C.accent1 });
  stat(x + bw + 0.7, Y0, bw, bh, "커널", "12", "개", "올라간 규칙", "ng");
  arrow(x + w / 2, Y0 + bh, x + w / 2, Y0 + bh + 0.6, "해결", { labelW: 0.8 });
  chip(x, Y0 + bh + 0.6, w, YB - Y0 - bh - 0.6, "실행마다 커널 규칙 수 대조", "ok", { sub: "auditctl -l · 다르면 실패", pt: 18, subPt: 15 });
}

content("관측: 놓친 실패 → 신호",
  `신호는 장애인지 판단하려고 지켜보는 값이다. 끝나지 않는 백업은 실패로 기록되지 않으므로 종료 코드와 마지막으로 끝난 시각을 본다. 저장소에 닿지 못하면 오류 횟수가 오르지 않으므로 올라가지 못하고 쌓인 WAL 파일 수를 본다. `
  + "프로세스가 떠 있어도 DB에 닿지 못하면 장애이므로 바깥에서 상태 확인 주소(/healthz)를 부르는 탐침을 둔다. 부르는 쪽은 관측 서버(ti-obs-1)의 탐침(blackbox exporter)이고, 대상은 웹 서버 2대와 로드밸런서의 /healthz다(부하 분산기 HAProxy도 2초마다 같은 주소를 점검하지만 그것은 서버를 빼고 넣는 용도다). 백업이 있어도 복구가 안 될 수 있으므로 복구 검증의 판정을 지표로 만든다. "
  + `기준선 알림 훈련: 직접 정한 장애 5종(앱 정지, DB 정지, 저장 프로세스 정지, 저장소 차단, 복구 검증 실패)을 각 1회 내서 기대한 알림 ${alerts.expected}건(7종)이 모두 도착, 놓친 알림 ${alerts.baseMissed}건. `
  + "그 밖의 장애에서 결함이 나왔다: DB 서버 자체가 죽으면 지표가 사라져 원인 알림이 울리지 않았다(다음 장). 교차 검토가 찾아 고쳤다. 대시보드는 코드로 생성해 배포했지만 화면으로 검수하지는 않았다.");
{
  const data = [["끝나지 않는 백업", "종료 코드 + 마지막으로 끝난 시각"], ["저장소 차단", "올라가지 못한 WAL 파일 수"], ["DB에 닿지 못함", "관측 서버의 탐침이 /healthz 호출"], ["복구 안 되는 백업", "복구 검증 판정 (통과 1 · 실패 0)"]];
  const lw = 5.2, x2 = M + lw + 0.8, w2 = W - M - x2, g = 0.2, sh = 1.15, rh = (YB - Y0 - 0.45 - sh - 0.35 - g * 3) / 4;
  head(M, Y0, lw, "놓쳤던 실패", C.accent1); head(x2, Y0, w2, "택한 신호", C.accent2);
  data.forEach(([a, b], i) => {
    const y = Y0 + 0.45 + i * (rh + g);
    chip(M, y, lw, rh, a, "ng", { pt: 17 });
    arrow(M + lw, y + rh / 2, x2, y + rh / 2, null, { width: 2 });
    chip(x2, y, w2, rh, b, "ok", { pt: 17 });
  });
  const sy = YB - sh, sw = (CW - 0.3) / 2;
  stat(M, sy, sw, sh, "기대 알림 도착 · 장애 5종", `${alerts.expected} / ${alerts.expected}`, "", null, "ok");
  stat(M + sw + 0.3, sy, sw, sh, "DB 서버 자체 정지 (다음 장)", "누락 → 수정", "", null, null);
}

content("지표: 0 ≠ 사라짐",
  `docs/paper.md 4.6절의 그림. 지표 ti_pg_up은 DB가 살아 있으면 1, 죽으면 0을 낸다. DB 프로세스가 죽으면 DB 서버 안의 수집기가 값 0을 낸다. DB 서버 자체가 죽으면 수집기도 죽어 값이 사라진다. `
  + `'값이 0이면 알림' 규칙은 사라진 값에 반응하지 않는다. 12/2 훈련에서 원인 알림이 오지 않아 드러났고, 규칙이 DB 서버의 수집 상태(up)도 보게 고쳤다(PostgresDown). 고친 뒤 ${vmAfter.latency}초에 도착.`
  + flowRef("f"));
{
  const y0 = Y0, pw = (CW - 0.5) / 2, ph = 3.2;
  [["DB 프로세스만 정지", "값 0", true], ["DB 서버 전체 정지", "값 없음", false]].forEach(([t, d, zero], i) => {
    const x = M + i * (pw + 0.5), ax = x + 0.9, ay = y0 + ph - 0.75, top = y0 + 1.05, fx = ax + (pw - 1.4) * 0.5, ex = x + pw - 0.5;
    box(x, y0, pw, ph, C.background1, { line: "E5E7EB", lineW: 1 });
    txt(t, { x: x + 0.25, y: y0 + 0.15, w: pw - 0.5, h: 0.42, fontSize: 19, bold: true, color: C.text1 });
    seg(ax, top - 0.25, ax, ay); arrow(ax, ay, ex, ay);
    txt("1", { x: ax - 0.4, y: top - 0.15, w: 0.3, h: 0.3, fontSize: 14, align: "right" });
    txt("0", { x: ax - 0.4, y: ay - 0.15, w: 0.3, h: 0.3, fontSize: 14, align: "right" });
    seg(fx, top - 0.25, fx, ay + 0.08, { color: THEME.colors.accent4, width: 1 });
    txt("장애", { x: fx - 0.5, y: ay + 0.12, w: 1.0, h: 0.3, fontSize: 14, align: "center", color: C.accent3 });
    seg(ax, top, fx, top, { width: 3.5 });
    if (zero) { seg(fx, top, fx, ay - 0.04, { width: 3.5 }); seg(fx, ay - 0.04, ex - 0.3, ay - 0.04, { width: 3.5 }); }
    else dotAt(fx, top, 0.16, THEME.colors.dk2);
    txt(d, { x: fx + 0.2, y: top + (zero ? 0.5 : -0.17), w: ex - fx - 0.2, h: 0.34, fontSize: 16, bold: true, color: zero ? C.accent2 : C.accent1 });
  });
  const ty = y0 + ph + 0.35, th = YB - ty;
  chip(M, ty, pw, th, "'0이면 알림' → 울림", "ok", { pt: 18 });
  const hw = (pw - 0.45) / 2, x2 = M + pw + 0.5;
  chip(x2, ty, hw, th, "'0이면 알림' → 침묵", "ng", { pt: 16 });
  arrow(x2 + hw, ty + th / 2, x2 + hw + 0.45, ty + th / 2);
  chip(x2 + hw + 0.45, ty, hw, th, "+ 수집 상태(up)", "ok", { sub: `${vmAfter.latency}초에 도착`, pt: 16, subPt: 14 });
}

content(`알림 개선: 통지 ${alerts.totalBefore} → ${alerts.totalAfter}`,
  `comparison.json. 알림은 규칙의 조건이 만족된 상태이고, 통지는 그 알림이 전달된 한 건이다. 원인 알림은 고장 난 것 자체(예: DB 정지), 증상 알림은 그 결과(예: 오류율 상승)다. 직접 정한 장애에서 통지 ${alerts.totalBefore}건에서 ${alerts.totalAfter}건, 원인 누락 ${alerts.missed}건. `
  + "앱 재시작 시나리오는 전후 모두 0건이라 그래프에서 뺐다. 바꾼 것: 억제 규칙 3개(원인 알림이 울리는 동안 증상 알림은 보내지 않는다), 묶는 기준을 알림 이름으로, 질의 지연(지표가 저장된 뒤 규칙이 읽기까지 기다리는 시간) 30초에서 5초로. "
  + "증상 알림을 지우지는 않았다. 원인 없이 증상만 나는 장애가 있다. 감지 시간은 같은 설정에서 앱 정지를 두 번 잰 값이 78.3초와 92.7초로 14초 벌어져, 줄었다고는 말하지 않는다. "
  + "④ ⑦은 알림 한 건의 시간축 장의 단계 번호다. 묶음 대기(첫 통지 전 대기)는 10초에서 20초로 늘렸다. 원인 알림이 증상 통지보다 먼저 도착할 시간을 주려는 것이다(보고서 부록의 설정 표). "
  + "통지는 파일에 기록되며 사람에게 가지 않는다. '후 · 규칙 보정 뒤'의 앱 정지와 DB 정지는 개선 뒤 훈련을 한 번 돌리고(1차), 거기서 드러난 규칙 문제를 보정한 다음 그 두 장애만 다시 돌린(2차) 값이다. 1차 실행만 세면 7건이다."
  + flowRef("c", "d", "e", "f"));
{
  const ko = { "app-down": "앱 정지", "db-down": "DB 정지", "osd-down": "OSD 정지", "s3-block": "저장소 차단", "verify-fail": "복구 검증 실패" };
  const items = [];
  alerts.names.forEach((n, i) => {
    items.push({ label: `${ko[n]} · 전`, value: alerts.before[i], color: C.accent4, text: `${alerts.before[i]}건`, gap: i === 0 ? 0 : 0.16 });
    items.push({ label: n === "app-down" || n === "db-down" ? "후 · 규칙 보정 뒤" : "후", value: alerts.after[i], color: C.accent2, text: `${alerts.after[i]}건` });
  });
  const av = YB - Y0;
  bars(M, Y0, 6.6, items, { title: "장애별 통지 수", labelW: 2.6, rowH: (av - 0.45 - 0.64) / items.length, valueW: 0.9 });
  const x = 7.7, w = W - M - x;
  stat(x, Y0, w, 1.55, "통지", `${alerts.totalBefore} → ${alerts.totalAfter}`, "건", `원인 누락 ${alerts.missed}`, "ok");
  const my = Y0 + 1.9, mh = 1.0;
  chip(x, my, 2.0, mh, "원인 알림", null, { sub: "DB 정지 · 보냄", pt: 16, subPt: 13 });
  chip(x + w - 2.0, my, 2.0, mh, "증상 알림", null, { sub: "오류율 · 안 보냄", pt: 16, subPt: 13 });
  arrow(x + 2.0, my + mh / 2, x + w - 2.0, my + mh / 2, "억제");
  const cy = my + mh + 0.3, cg = 0.12, chh = (YB - cy - 3 * cg) / 4;
  ["억제 규칙 3", "묶음 기준: 알림 이름", "④ 질의 지연: 기준선 30 → 지금 5초", "⑦ 묶음 대기: 기준선 10 → 지금 20초"].forEach((t, i) => chip(x, cy + i * (chh + cg), w, chh, t, null, { pt: 14 }));
}

content("하드닝: 값을 되돌린 충돌",
  "하드닝은 서버의 보안 설정을 기준에 맞춰 강화하는 일이다. CIS Ubuntu Linux 24.04 벤치마크(운영체제별 보안 설정 권고 목록)에서 이 환경에 뜻이 있는 항목만 골랐다. 항목마다 이 환경에서 막는 위험이 무엇인지 설명할 수 있어야 하기 때문이다. 예: 비밀번호 복잡도 규칙은 넣지 않았다(모든 계정이 키 인증만 쓴다). "
  + "적용 직후 멱등성 검사가 실패했다. 커널 설정값 하나가 매번 '변경'으로 나왔다. 방화벽 도구 ufw가 자기 설정 파일(/etc/ufw/sysctl.conf)의 값을 방화벽을 다시 읽을 때마다 덮어썼다. 같은 값을 두 곳이 다르게 관리했다. 해결: 덮어쓰는 쪽의 값을 하드닝 값과 같게 고쳤다. 앞의 '설정 파일 ≠ 실행 중인 상태' 장의 둘째 예다(가운데 '커널 값' 상자가 실행 중인 상태). "
  + "왼쪽 항목의 원래 이름: 코어 덤프(프로그램이 죽을 때 메모리 내용을 파일로 남기는 것) 막기, umask(새 파일의 기본 권한), 공유 메모리 noexec(공유 메모리 영역에서 프로그램 실행 금지). 가운데 화살표 중 '설정'과 '덮어씀'은 값을 쓰는 쪽, 아래 '해결'은 고친 결과다. Lynis 지수는 Lynis가 자기 시험 항목으로 매긴 100점 만점 점수이며 CIS 준수율이 아니다(준수율은 계산하지 않았다). 63에서 70~71은 12/1의 VM 5대 값이고 지금의 6대에서는 다시 재지 않았다. "
  + "교차 검토에서 찾아 12/2에 고친 것: 실제 네트워크 장치(eth0)에 커널 보안 설정이 일부만 걸려 있었다(conf.all·conf.default만으로는 이미 있는 인터페이스에 다 걸리지 않는다). 웹 서버 2대는 자동 보안 업데이트를 끄고 롤링 패치로 올린다.");
{
  const lw = 4.6, g = 0.14, items = ["네트워크 커널 설정", "메모리 내용 파일로 안 남김", "안 쓰는 커널 모듈 차단", "SSH 강화", "새 파일 기본 권한 좁힘", "공유 메모리에서 실행 금지", "자동 보안 업데이트"];
  head(M, Y0, lw, "적용 항목 (CIS에서 고름)");
  const ih = (YB - Y0 - 0.45 - g * (items.length - 1)) / items.length;
  items.forEach((t, i) => chip(M, Y0 + 0.45 + i * (ih + g), lw, ih, t, null, { pt: 15 }));
  const x = M + lw + 0.6, w = W - M - x, nw = 2.0, vh = 1.15, vy = Y0 + 0.45;
  head(x, Y0, w, "충돌");
  node(x, vy, nw, vh, "hardening", "Ansible 역할", { titlePt: 16, subPt: 13 });
  chip(x + w - nw, vy, nw, vh, "ufw", "ng", { sub: "sysctl.conf", pt: 16, subPt: 13 });
  const cx = x + nw + 0.75, cw = w - 2 * nw - 1.5;
  node(cx, vy, cw, vh, "커널 값", "실행 중인 상태", { titlePt: 17, subPt: 13 });
  arrow(x + nw, vy + vh / 2, cx, vy + vh / 2, "설정");
  arrow(x + w - nw, vy + vh / 2, cx + cw, vy + vh / 2, "덮어씀");
  arrow(cx + cw / 2, vy + vh, cx + cw / 2, vy + vh + 0.45, "해결", { labelW: 0.8 });
  chip(x, vy + vh + 0.45, w, 1.0, "ufw 값도 같게", "ok", { pt: 17 });
  const sy = vy + vh + 1.8;
  stat(x, sy, w, YB - sy, "Lynis 지수 · 100점 만점", "63 → 70~71", "점", "12/1 · VM 5대 · CIS 준수율 아님", null);
}

content(`드리프트 점검: ${drift.hostsFound} / ${drift.injected} 탐지`,
  "drill-20261201-140921.json. 드리프트는 코드에 적은 설정과 서버의 실제 설정이 어긋난 것이다. 실험: 서버 5대의 설정 6곳을 일부러 손으로 바꾸고 Ansible 점검 모드(바꾸지 않고 비교만)가 잡는지 봤다. "
  + "놓친 것은 코드에 없는 방화벽 규칙 추가다. Ansible의 방화벽 작업은 있어야 할 규칙이 있는지만 본다. make config 뒤에도 규칙이 남아 있었다. 코드에 없는 것이 새로 생기는 부류(새 계정, 패키지, 예약 작업)는 이 점검이 구조적으로 보지 못한다. "
  + "놓친 1건은 동작 확인(smoke)이 잡았다. 주입한 규칙은 ufw allow 5432/tcp로, DB 포트 5432를 누구에게나 연 것이다. smoke는 평소 '호스트에서 DB 5432로는 닿지 않아야 한다(막힘)'를 기대한다. 주입 뒤에는 열려서 이 항목이 실패했다(smoke_while_drifted: '호스트에서 DB 5432 차단' 실패). 동작 확인이 마침 그 포트를 보고 있었기 때문에 잡힌 것이다.");
{
  const tiles = [["파일에 줄 추가", "ti-web-1", true], ["파일 권한 변경", "ti-web-2", true], ["백업 타이머 중지", "ti-db-1", true],
                 ["감사 규칙 삭제", "ti-obs-1", true], ["커널 값 실행 중 변경", "ti-backup-1", true], ["코드 밖 방화벽 규칙", "ti-db-1", false]];
  const cw = (CW - 0.6) / 3, fh = 1.0, ch = (YB - Y0 - fh - 0.35 - 0.25) / 2;
  tiles.forEach(([s, host, ok], i) => {
    const x = M + (i % 3) * (cw + 0.3), y = Y0 + Math.floor(i / 3) * (ch + 0.25);
    box(x, y, cw, ch, ok ? C.accent6 : C.accent5);
    txt(ok ? "잡음" : "놓침", { x: x + 0.25, y: y + 0.18, w: 1.5, h: 0.38, fontSize: 19, bold: true, valign: "middle", color: ok ? C.accent2 : C.accent1 });
    txt(host, { x: x + cw - 1.85, y: y + 0.18, w: 1.6, h: 0.38, fontSize: 14, align: "right", valign: "middle", color: C.accent3 });
    txt(s, { x: x + 0.25, y: y + 0.6, w: cw - 0.5, h: ch - 0.75, fontSize: 19, bold: true, valign: "middle", color: C.text1 });
  });
  // 놓친 1건을 smoke가 잡은 까닭: 평소 막혀 있어야 할 길이 주입 뒤 열렸다
  const fy = YB - fh, fw = (CW - 2 * 0.5) / 3;
  chip(M, fy, fw, fh, "평소: 호스트 → DB :5432 막힘", null, { sub: "smoke가 막힘을 기대", pt: 15, subPt: 13 });
  arrow(M + fw, fy + fh / 2, M + fw + 0.5, fy + fh / 2);
  chip(M + fw + 0.5, fy, fw, fh, "주입: ufw allow 5432", "ng", { sub: "누구에게나 열림", pt: 15, subPt: 13 });
  arrow(M + 2 * fw + 0.5, fy + fh / 2, M + 2 * fw + 1.0, fy + fh / 2);
  chip(M + 2 * fw + 1.0, fy, fw, fh, "smoke 실패 → 잡음", "ok", { sub: "'5432 막힘' 항목 실패", pt: 15, subPt: 13 });
}

content("상태 점검 vs 미리 비움",
  "docs/paper.md 4.9절의 그림. 상태 점검은 로드밸런서가 서버에 주기적으로 물어 살아 있는지 확인하는 것이고, 비운다(drain)는 새 요청을 보내지 않는 것이다. 로드밸런서는 2초마다 점검하고 2번 연속 실패해야 서버를 뺀다. "
  + "서버가 멈춘 순간부터 빠질 때까지 최대 4초(2초 간격 × 2회)이고, 그동안 그 서버로 간 요청과 처리 중이던 요청은 실패할 수 있다(주황 구간). 미리 비우면 순서가 뒤집혀 새 요청만 먼저 멈춘다(청록 구간). 비우기는 로드밸런서(LB)에서 그 서버를 '점검 중'으로 돌려 새 요청을 보내지 않는 것이고, 처리 중 요청 0은 이미 보낸 요청이 다 끝났다는 뜻이다. 개념도이고 간격은 설정값이다."
  + flowRef("e"));
{
  const ph = 2.15, ax = M + 3.0, ex = W - M - 0.3, y0 = Y0;
  const panel = (y, title, sub, events, bx, bw, fill) => {
    txt(title, { x: M, y: y + 0.55, w: 2.8, h: 0.42, fontSize: 19, bold: true, color: C.text1 });
    txt(sub, { x: M, y: y + 1.0, w: 2.8, h: 0.34, fontSize: 15 });
    const ay = y + 1.45;
    bar(bx, ay - 0.16, bw, 0.32, fill);
    arrow(ax, ay, ex, ay);
    events.forEach(([x, t]) => { seg(x, y + 0.7, x, ay, { width: 1 }); dotAt(x, ay, 0.14, THEME.colors.dk2);
      txt(t, { x: x - 1.2, y: y + 0.08, w: 2.4, h: 0.58, fontSize: 15, align: "center", valign: "bottom", color: C.text1 }); });
  };
  panel(y0, "상태 점검만", "멈춘 뒤 안다", [[ax + 1.6, "① 서버 정지"], [ax + 4.1, "② 점검 실패 · 2초 간격"], [ax + 6.6, "③ 2회 실패 · 제외"]], ax + 1.6, 5.0, THEME.colors.accent5);
  panel(y0 + ph + 0.2, "미리 비움", "먼저 끊는다", [[ax + 0.8, "④ LB에서 비우기"], [ax + 3.6, "⑤ 처리 중 요청 0"], [ax + 6.0, "⑥ 서버 정지"]], ax + 0.8, 2.8, THEME.colors.accent6);
  [y0, y0 + ph + 0.2].forEach((y) => txt("시간 →", { x: ex - 0.9, y: y + 1.5, w: 0.9, h: 0.28, fontSize: 12, align: "right", color: C.accent3 }));
  const ly = y0 + 2 * ph + 0.45;
  bar(M, ly + 0.06, 0.4, 0.24, THEME.colors.accent5); txt("실패 가능 · 최대 4초", { x: M + 0.5, y: ly, w: 3.6, h: 0.36, fontSize: 15, valign: "middle" });
  bar(M + 4.6, ly + 0.06, 0.4, 0.24, THEME.colors.accent6); txt("새 요청만 멈춤", { x: M + 5.1, y: ly, w: 3.0, h: 0.36, fontSize: 15, valign: "middle" });
}

content(`롤링 패치: 실패 ${realRolling.failed} / ${num(realRolling.total)}`,
  `patch/*/result.json. 롤링 패치는 서버를 한 대씩 패치해 서비스를 멈추지 않는 방법이다. 초당 10건, 로드밸런서 경유. 12/2에 쌓여 있던 보안 패치를 미리 비운 절차로 올렸다: 커널 6.8.0-147에서 151, 밀린 보안 업데이트 69개에서 0개, ${num(realRolling.total)}건 중 실패 ${realRolling.failed}건. `
  + "서버 한 대마다: ① 다른 서버가 요청을 받을 수 있는지 확인 ② 로드밸런서에서 이 서버를 비운다 ③ 처리 중인 요청이 끝나기를 기다린다 ④ 패치하고 필요하면 재부팅 ⑤ 상태 점검이 통과할 때까지 대기 ⑥ 되돌리고 확인한 뒤 다음 서버. "
  + "나머지 미리 비움 실행은 서비스 재시작과 재부팅의 재현이다. 12/1에는 부하 도구가 응답을 기다렸다가 다음 요청을 보내 서버가 죽은 동안 보낸 요청 자체가 적었다. 12/2에 일정한 간격으로 보내게 고쳤다. 그래서 12/1과 12/2의 실패 수는 서로 비교할 수 없다. "
  + `그래프는 실행마다 요청 수(분모)가 달라 실패율로 그렸다. 비교할 것은 칠한 두 막대다: 12/2 미리 비우고 올린 실제 패치(${(100 * realRolling.failed / realRolling.total).toFixed(1)}%)와 같은 날 같은 부하 도구로 비우지 않고 재부팅한 재현(${(100 * naiveNew.failed / naiveNew.total).toFixed(1)}%, 요청 약 ${Math.round(naiveNew.total / naiveNew.failed)}건에 1건 실패). 속 빈 막대(회색 테두리)는 12/1의 옛 부하 도구 값이라 나란히 비교하지 않는다. 남은 한계: 실제 패치의 롤링 측정은 한 번이고(0건은 실패율이 0이라는 뜻이 아니다), 대신할 서버가 없는 4대의 패치 계획은 없다.`);
{
  const seen = {};
  const lab = (p) => {
    const base = `${p.id.slice(4, 6)}/${Number(p.id.slice(6, 8))} ${p.mode === "rolling" ? "미리 비움" : "비우지 않음"}${p.real ? " · 실제 패치" : " · 재현"}`;
    seen[base] = (seen[base] || 0) + 1;
    return patch.filter((q) => q !== p && `${q.id.slice(4, 6)}/${Number(q.id.slice(6, 8))} ${q.mode}${q.real}` === `${p.id.slice(4, 6)}/${Number(p.id.slice(6, 8))} ${p.mode}${p.real}`).length ? `${base} ${"①②③"[seen[base] - 1]}` : base;
  };
  // 건수는 실행마다 분모가 달라 실패율(%)로 그린다. 비교 대상(12/2의 두 실행)만 색을 칠하고, 12/1 실행은 속 빈 막대(비교 불가)로 낮춘다.
  const pct = (p) => (100 * p.failed) / p.total;
  const items = patch.map((p) => {
    const cmp = p === realRolling || p === naiveNew;
    return { label: lab(p), value: pct(p), color: cmp ? (p.mode === "rolling" ? C.accent2 : C.accent1) : THEME.colors.lt1, outline: !cmp,
      text: `${pct(p).toFixed(1)}% · ${p.failed}/${num(p.total)}`, textColor: cmp ? C.text1 : C.accent3 };
  });
  const av = YB - Y0, bh = av - 1.35;
  bars(M, Y0, 7.6, items, { title: "실행별 실패율 (%) · 실패/전체", labelW: 3.3, rowH: (bh - 0.45) / items.length, valueW: 1.9, fixedValue: true });
  chip(M, YB - 1.05, 3.6, 1.05, "속 빈 막대 = 12/1 · 비교 불가", null, { sub: "부하 도구 방식 다름", pt: 15, subPt: 13 });
  chip(M + 3.9, YB - 1.05, 3.7, 1.05, `실제 패치 ${realRolling.failed} / ${num(realRolling.total)}`, "ok", { sub: "밀린 69 → 0", pt: 16, subPt: 13 });
  const x = 8.7, w = W - M - x, n = 6, g = 0.16, h = (av - 0.45 - g * (n - 1)) / n;
  head(x, Y0, w, "서버 한 대마다");
  ["대체 서버 확인", "비우기", "처리 중 요청 0 대기", "패치 · 재부팅", "점검 통과 대기", "복귀 → 다음"].forEach((t, i) => {
    const y = Y0 + 0.45 + i * (h + g);
    chip(x, y, w, h, t, i === 1 ? "ok" : null, { pt: 15 });
    if (i < n - 1) arrow(x + w / 2, y + h, x + w / 2, y + h + g);
  });
}

// ══ 4. 검증과 결론 ════════════════════════════════════════════════════
content("부하 도구: 기다리면 덜 센다",
  `docs/paper.md 5.9절의 그림. 부하 도구는 시험하는 동안 사용자 대신 요청을 계속 보내고 성공과 실패를 세는 프로그램이다. 옛 부하 도구는 응답이 와야 다음 요청을 보냈다. 서버가 응답하지 않으면 제한 시간 2초를 다 기다리고, 그동안 보냈어야 할 요청이 나가지 않는다. `
  + `12/2에 정해진 시각에 보내도록 고쳤다. 비우지 않은 재부팅의 재현: ${naiveReplay.failed}건/${num(naiveReplay.total)}건에서 ${naiveNew.failed}건/${num(naiveNew.total)}건. 측정 도구도 의심해야 한다. 도구를 고치자 같은 실험의 실패 수가 달라졌다. 개념도이고 간격은 실제 비율이 아니다.`);
{
  const ph = 2.05, ax = M + 3.4, ex = W - M - 0.3, a = ax + 2.6, b = ax + 5.6, y0 = Y0 + 0.2;
  const panel = (y, title, sub, gapIn) => {
    txt(title, { x: M, y: y + 0.45, w: 3.2, h: 0.42, fontSize: 19, bold: true, color: C.text1 });
    txt(sub, { x: M, y: y + 0.92, w: 3.2, h: 0.36, fontSize: 16, bold: true, color: C.accent1 });
    const ay = y + 1.3;
    bar(a, ay - 0.65, b - a, 0.65, THEME.colors.lt2, null);
    arrow(ax, ay, ex, ay);
    for (let x = ax + 0.2; x < ex - 0.3;) {
      if (x >= a && x < b) { txt("✕", { x: x - 0.17, y: ay - 0.55, w: 0.34, h: 0.34, fontSize: 16, bold: true, align: "center", color: C.accent1 }); x += gapIn; }
      else { seg(x, ay - 0.35, x, ay, { width: 1.5 }); x += 0.3; }
    }
  };
  panel(y0, "응답 뒤에 보냄", `${naiveReplay.failed} / ${num(naiveReplay.total)}`, 1.0);
  panel(y0 + ph + 0.15, "정해진 시각에 보냄", `${naiveNew.failed} / ${num(naiveNew.total)}`, 0.3);
  const ly = y0 + 2 * ph + 0.45;
  seg(M + 0.1, ly + 0.02, M + 0.1, ly + 0.34); txt("성공", { x: M + 0.3, y: ly, w: 1.2, h: 0.36, fontSize: 15, valign: "middle" });
  txt("✕", { x: M + 1.8, y: ly, w: 0.34, h: 0.36, fontSize: 16, bold: true, align: "center", valign: "middle", color: C.accent1 }); txt("실패", { x: M + 2.2, y: ly, w: 1.2, h: 0.36, fontSize: 15, valign: "middle" });
  bar(M + 3.7, ly + 0.06, 0.4, 0.24, THEME.colors.lt2, null); txt("서버 무응답", { x: M + 4.2, y: ly, w: 2.4, h: 0.36, fontSize: 15, valign: "middle" });
}

pres.addSection({ title: "검증과 결론" }); section = "검증과 결론";
content("교차 검토 (AI 검토 세션 4개): 일치 · 결함",
  "12/2에 영역을 넷으로 나눠(프로비저닝·패치, 백업·복구, 관측성·알림, 하드닝·보안) 코드, 문서, 결과 파일, 실행 중인 시스템을 읽기 전용으로 대조했다. 검토자는 작업 과정과 결론을 모르는 별도의 AI 세션 넷이다(교차 검토, AI 검토 세션 4개). 사람인 제3자의 감사가 아니다. "
  + "스스로 한 검증은 자기 가정을 의심하지 못해서 따로 맡겼다. 높음 등급은 없었다. 일치한 것(검토 시점): 장애 주입 14개 실행의 손실·RPO·RTO, 알림 훈련 4개 실행의 통지 수와 감지 시간, 패치 훈련 4개 실행의 요청과 실패 건수, 배포된 상태와 Git 코드, 비밀값 없음. "
  + "찾은 결함: DB 서버가 죽으면 원인 알림이 울리지 않았다, 패치 사전 점검이 비워진 서버를 정상으로 셌다, 실제 패치를 미리 비우고 올린 측정이 없었다, 부하 도구가 장애 중 실패를 적게 잡았다, 복구 절차가 DB를 멈춘 뒤에야 입력을 검사했다, 네트워크 장치에 보안 설정이 일부만 걸려 있었다. "
  + "문서의 틀린 서술도 여럿 나왔고, 초기 결과 파일 4개에는 손으로 고친 이력이 있어 기록으로 남겼다(docs/paper.md 5.10·5.11절). 조치는 다음 장에 있다.");
{
  const tw = 3.0, th = YB - Y0;
  evt(M, Y0 + th / 2 - 0.85, tw, 1.7, "AI 검토 세션 4", "결론을 모르는 별도 세션");
  const cx = M + tw + 0.7, cw = (W - M - cx - 0.4) / 2, g = 0.14;
  const col = (x, title, color, kind, items) => {
    head(x, Y0, cw, title, color);
    const h = (th - 0.45 - g * (items.length - 1)) / items.length;
    items.forEach((t, i) => chip(x, Y0 + 0.45 + i * (h + g), cw, h, t, kind, { pt: 15 }));
  };
  arrow(M + tw, Y0 + th / 2, cx, Y0 + th / 2);
  col(cx, "원자료와 일치", C.accent2, "ok", ["장애 주입 14회", "알림 훈련 4회", "패치 훈련 4회", "배포 상태 = Git", "비밀값 없음"]);
  col(cx + cw + 0.4, "결함", C.accent1, "ng", ["DB 서버 정지 → 원인 알림 없음", "비워 둔 서버를 정상으로 셈", "실제 패치를 롤링으로 잰 적 없음", "부하 도구가 실패를 적게 셈", "DB를 멈춘 뒤에야 입력 검사", "네트워크 장치(eth0)에 설정 일부만"]);
}

content("검토 뒤 수정과 재확인",
  `근거는 docs/reports/audit/20261202-fixes/와 docs/paper.md 5.11절. 대부분은 다시 고장 내서 확인했다. DB 서버 정지 훈련: 전에는 원인 알림(PostgresDown)이 오지 않고 통지 ${vmBefore.firing}건, 후에는 ${vmAfter.latency}초에 도착하고 통지 ${vmAfter.firing}건. `
  + `사전 점검은 살아 있는지와 비워져 있는지를 함께 본다. 한 대를 비운 채 실행하면 첫 작업에서 멈춘다. 밀린 보안 패치를 롤링으로 적용했다(69개 → 0개). 부하 도구는 일정한 간격으로 보내게 했다. 그래서 같은 재현 실험의 실패 수가 ${naiveReplay.failed}건에서 ${naiveNew.failed}건으로 늘었는데, 이것은 나빠진 것이 아니라 측정 도구가 실패를 제대로 세게 된 것이다. 복구 절차는 DB를 멈추기 전에 형식과 백업을 검사하며 잘못된 입력 5가지 모두 멈추기 전에 실패했다. `
  + `네트워크 장치마다 값을 직접 넣어 6대에서 확인했고 웹 2대는 재부팅 뒤에도 유지된다. 삭제 시나리오: 12/1 실행에서 응답받고 사라진 주문은 ${deleteLost}건이었고 그중 5건은 삭제 전 주문이었다. 고친 뒤에는 목표 시각 전 ${del2.acked_before_boundary}건 중 손실 ${del2.lost_acked_orders}건, 사라진 ${del2.acked_missing_total}건은 모두 복구 시작 뒤의 주문이다. `
  + "확인하지 않은 것: 새 규칙 셋이 실제로 울리는지, 로그 중복 문서 수의 전후, 드리프트 훈련을 중간에 죽였을 때의 복구."
  + flowRef("b", "f"));
{
  const data = [
    ["DB 서버 정지 → 원인 알림 없음", "수집 끊김도 조건에", `${vmAfter.latency}초에 도착`],
    ["비워 둔 서버를 정상으로 셈", "살아 있음 + 비움 확인", "첫 작업에서 멈춤"],
    ["실제 패치를 롤링으로 잰 적 없음", "밀린 패치 롤링 적용", `실패 ${realRolling.failed} / ${num(realRolling.total)} · 밀린 69 → 0`],
    ["부하 도구가 실패를 적게 셈", "정해진 시각에 보냄", `제대로 셈: ${naiveReplay.failed} → ${naiveNew.failed}건`],
    ["DB를 멈춘 뒤에야 입력 검사", "멈추기 전에 검사", "잘못된 입력 5 / 5 차단"],
    ["네트워크 장치(eth0)에 설정 일부만", "장치마다 직접", "6대 확인"],
  ];
  const w1 = 4.1, w2 = 3.6, x2 = M + w1 + 0.5, x3 = x2 + w2 + 0.5, w3 = W - M - x3, g = 0.12;
  head(M, Y0, w1, "결함", C.accent1); head(x2, Y0, w2, "수정"); head(x3, Y0, w3, "재확인", C.accent2);
  const rh = (YB - Y0 - 0.45 - g * 5) / 6;
  data.forEach(([a, b, c], i) => {
    const y = Y0 + 0.45 + i * (rh + g);
    chip(M, y, w1, rh, a, "ng", { pt: 15 });
    arrow(M + w1, y + rh / 2, x2, y + rh / 2);
    chip(x2, y, w2, rh, b, null, { pt: 15 });
    arrow(x2 + w2, y + rh / 2, x3, y + rh / 2);
    chip(x3, y, w3, rh, c, "ok", { pt: 15 });
  });
}

content("되풀이된 문제 모양 여섯",
  "docs/paper.md 6.2절. 칸 아래의 사건 이름표 옆 괄호가 트러블슈팅 기록 번호다(docs/troubleshooting/). 001 AppArmor 경로, 002 MinIO 중단, 003 이미지 빌드 중 네트워크 꺼짐, 004 시각 형식, 005 재시작 뒤 WAL 미전송, 006 멈춘 백업, 007 감사 규칙 미적재, 008 패키지 저장소 장애. ① 설정했다와 동작한다는 다르다: WAL 전송 주기(005), 감사 규칙(007), ufw 충돌, eth0 하드닝 모두 파일은 맞았지만 동작은 달랐다. ② 끝나지 않는 작업이 실패보다 어렵다: 멈춘 백업(006), 패키지 서버 장애로 멈춘 첫 부팅(008). 기다리는 쪽이 제한 시간을 정해야 한다. "
  + "③ 실패 경로는 실패시켜 봐야 안다: 시점 복구의 시각 형식(004), 백업 실패 처리(006), 검증기 시험, 드리프트 훈련. ④ 한 번의 측정은 우연이다: 손실 0건이 나온 우연, 같은 설정의 감지 시간 14초 차. "
  + "⑤ 증상이 난 층이 아니라 아래층부터: 권한 없음의 원인은 AppArmor(001), DNS가 아니라 꺼진 네트워크 장치(003), 패키지 서버(008). ⑥ 측정 도구도 의심한다: 부하 도구를 고치자 같은 실험의 실패율이 약 1%에서 약 6%로 올랐다.");
{
  // 사건 이름표 옆 괄호가 트러블슈팅 번호(docs/troubleshooting/NNN)
  const cards = [["설정 ≠ 동작", "재시작 뒤 WAL 미전송 (005)\n감사 규칙 미적재 (007)\nufw 덮어쓰기"], ["끝나지 않는 작업", "멈춘 백업 (006)\n저장소 장애로 멈춘 첫 부팅 (008)"], ["실패 경로는 실패시켜야", "시각 형식 오류 (004)\n백업 실패 처리 (006)\n검증기 시험"],
                 ["한 번은 우연", "손실 0건이 나온 우연\n감지 시간 14초 차"], ["아래층부터", "AppArmor 경로 (001)\n꺼진 네트워크 장치 (003)\n패키지 저장소 (008)"], ["측정 도구도 의심", "부하 도구 고침\n실패율 약 1% → 약 6%"]];
  const cw = (CW - 0.6) / 3, ch = (YB - Y0 - 0.3) / 2;
  cards.forEach(([h, d], i) => {
    const x = M + (i % 3) * (cw + 0.3), y = Y0 + Math.floor(i / 3) * (ch + 0.3);
    box(x, y, cw, ch, C.background1, { line: THEME.colors.dk2 });
    badge(x + 0.25, y + 0.25, i + 1);
    txt(h, { x: x + 0.25, y: y + 0.8, w: cw - 0.5, h: 0.5, fontSize: 21, bold: true, color: C.text1 });
    chip(x + 0.25, y + 1.4, cw - 0.5, ch - 1.6, d, null, { pt: 15 });
  });
}

content("선언 · 상태 · 동작",
  "docs/paper.md 6.2절의 그림. 레시피 · 냉장고 비유는 앞의 '설정 파일 ≠ 실행 중인 상태' 장과 같고, 여기에 맛(동작) 층을 더했다. 멱등성 검사와 드리프트 점검은 선언(코드와 설정 파일)과 상태(서버의 실제 값)를 비교한다. 코드에 없는 것이 새로 생기면 보지 못한다. 동작(장애 때의 결과)은 동작 확인과 장애 훈련으로만 드러난다. "
  + "비유: 선언은 레시피, 상태는 냉장고 안에 실제로 있는 재료, 동작은 요리의 맛이다. 레시피대로 재료가 다 있어도 맛은 먹어 봐야 안다. 오른쪽 점검에서 나온 화살표는 그 점검이 왼쪽 어느 층을 보는지 가리킨다. 덱 앞쪽 '배경: 있다 ≠ 된다' 장을 층으로 나눈 그림이다. WAL 보관 주기 문제(005)는 선언과 상태가 맞는데 동작이 달랐던 경우다. 설정 파일과 서버의 값이 맞아도 동작은 다를 수 있어서 점검을 겹쳐 뒀다.");
{
  const nx = M + 1.5, nw = 4.2, nh = 1.05, g = 0.45, rx = nx + nw + 1.3, rw = W - M - rx;
  // 비유: 레시피(선언) · 냉장고 안(상태) · 맛(동작). 오른쪽 점검이 왼쪽 어느 층을 보는지 화살표로 잇는다.
  [["선언", "코드 · 설정 파일", "레시피", false], ["상태", "서버의 실제 값", "냉장고 안", false], ["동작", "장애 때의 결과", "맛", true]].forEach(([n, t, a, hl], i) => {
    const y = Y0 + i * (nh + g);
    txt(n, { x: M, y, w: 1.3, h: nh, fontSize: 22, bold: true, valign: "middle", color: C.text1 });
    chip(nx, y, nw, nh, t, hl ? "ok" : null, { sub: `비유: ${a}`, pt: 18, subPt: 14 });
    if (i < 2) arrow(nx + nw / 2, y + nh, nx + nw / 2, y + nh + g, i === 0 ? "적용" : "실행", { labelW: 0.8 });
  });
  chip(rx, Y0, rw, 2 * nh + g, "멱등성 검사 · 드리프트 점검", null, { sub: "선언과 상태를 비교\n코드 밖 추가는 못 봄", pt: 18, subPt: 15 });
  chip(rx, Y0 + 2 * (nh + g), rw, nh, "smoke · 장애 훈련", "ok", { sub: "동작을 직접 봄", pt: 18, subPt: 14 });
  arrow(rx, Y0 + nh / 2, nx + nw, Y0 + nh / 2, "비교", { conn: false });
  arrow(rx, Y0 + nh + g + nh / 2, nx + nw, Y0 + nh + g + nh / 2, "비교");
  arrow(rx, Y0 + 2 * (nh + g) + nh / 2, nx + nw, Y0 + 2 * (nh + g) + nh / 2, "확인");
  const ey = Y0 + 3 * nh + 2 * g + 0.35;
  chip(M, ey, CW, YB - ey, "재시작 뒤 WAL 미전송 (005): 선언 = 상태, 동작 ≠  →  배경의 '있다 ≠ 된다'", "ng", { pt: 17 });
}

content("공고 업무 ↔ 이 프로젝트",
  "토스뱅크 Infrastructure Operations Engineer 공식 공고(신입 또는 경력 3년 이하, 2026-12-02 확인)의 업무를 요약한 것이다. 원문은 toss.im 채용 페이지. 오른쪽은 이 환경에서 실제로 해 본 것이고 근거는 docs/paper.md 1.1절의 표에 장 번호로 적었다. "
  + `서버·가상화 점검, 패치, 보안 설정, 장애 대응: VM 6대를 코드로 만들고 보안 설정을 강화, 실제 보안 패치를 한 대씩 비우고 올려 ${num(realRolling.total)}건 중 실패 ${realRolling.failed}건(1회). 백업·복구 운영과 복구 테스트: 최신 백업을 격리 VM에 복원해 6개 항목 자동 검증(${restore.n}회 통과), 측정 RPO ${range(rpo(chaos.s10))}초. `
  + `지표·로그로 이상 징후 파악과 재발 방지: 정한 장애 5종에서 기대 알림 ${alerts.expected}건 도착, 문제 기록은 확인한 것, 원인, 배운 점까지. 반복 업무 자동화: 명령 한 줄로 전체 생성, 복구 검증·장애 주입·드리프트 점검·롤링 패치를 스크립트와 플레이북으로. `
  + `지표·알림 개선: 같은 장애의 통지 ${alerts.totalBefore}건 → ${alerts.totalAfter}건, 원인 누락 ${alerts.missed}건. 프라이빗 클라우드 전환 검증: 오픈소스만으로 한 호스트에 구성하고 새 환경의 절차를 고장 실험으로 검증하는 연습. 전환 작업 자체는 해 보지 않았다.`);
{
  const data = [
    ["점검 · 패치 · 장애 대응", `롤링 패치 실패 ${realRolling.failed} / ${num(realRolling.total)}`, "ok"],
    ["백업 · 복구 테스트", `격리 복원 ${restore.n} / ${restore.n} · RPO ${range(rpo(chaos.s10))}초 (10초 주기)`, "ok"],
    ["지표 · 로그 · 재발 방지", `기대 알림 ${alerts.expected} / ${alerts.expected} · 문제 기록`, "ok"],
    ["자동화 · 표준화", "make up · 플레이북 · 스크립트", "ok"],
    ["알림 개선", `통지 ${alerts.totalBefore} → ${alerts.totalAfter} · 원인 누락 ${alerts.missed}`, "ok"],
    ["프라이빗 클라우드 전환", "1호스트 구성 · 전환 작업 없음", null],
  ];
  const w1 = 4.4, x2 = M + w1 + 0.7, w2 = W - M - x2, g = 0.14;
  head(M, Y0, w1, "공고 업무"); head(x2, Y0, w2, "이 프로젝트", C.accent2);
  const rh = (YB - Y0 - 0.45 - g * 5) / 6;
  data.forEach(([a, b, k], i) => {
    const y = Y0 + 0.45 + i * (rh + g);
    node(M, y, w1, rh, a, null, { titlePt: 16 });
    arrow(M + w1, y + rh / 2, x2, y + rh / 2);
    chip(x2, y, w2, rh, b, k, { pt: 16 });
  });
}

content("자격 · 우대 근거와 빈칸",
  "자격 요건과 우대 사항은 공식 공고를 요약한 것이다. Linux 상태 파악은 문제 기록의 '확인한 것' 절, 가상화·스토리지·데이터 보호는 직접 구성하고 고장 내 본 것, 원인 분석은 현상 → 확인 → 원인 → 해결 → 배운 점 형식의 기록이 근거다. "
  + "코드로 인프라 관리(Infrastructure as Code, IaC, 우대)는 멱등성 검사와 드리프트 점검까지, 모니터링·로그 개선(우대)은 알림 개선의 전후를 같은 훈련으로 측정한 것, 복구 검증(우대)은 격리 복원 검증과 장애 주입 실험이다. 운영 기록은 실험마다 원자료와 리포트를 파일로 남겼고, 새 도구 검토는 저장소 대안을 비교해 Ceph로 교체한 것이다. "
  + "AI 항목: 구현과 문서 작성에 AI 코딩 도구를 썼고, 그 결과를 결론을 모르는 별도의 AI 검토 세션에게 다시 따지게 해 결함을 고치고 다시 쟀다. 서비스 자체에는 AI 기능이 없다. "
  + "보여 주지 못하는 것: 실서비스 운영이 아니다(초당 5~10건, 호스트 1대). 물리 서버 하드웨어, 금융권 운영과 규제에 따른 감사 대응, 변경 승인 절차는 다루지 않았다. 상용 장비에서 오픈소스로 옮기는 전환 작업과 재해 복구(DR) 훈련은 해 보지 않았다. 며칠 이상의 지속 운영과 여러 사람의 협업은 이 자료로 보일 수 없다.");
{
  const items = [["Linux 상태 파악", "문제 기록 · 확인한 것"], ["가상화 · 스토리지 · 보호", "구성 + 고장 실험"], ["원인 분석 · 설명", "현상 → 원인 → 배운 점"],
                 ["코드로 인프라 관리 (우대)", "멱등성 · 드리프트"], ["모니터링 개선 (우대)", "알림 전후 측정"], ["복구 검증 (우대)", "격리 복원 · 장애 주입"],
                 ["운영 기록 관리", "원자료 · 리포트 파일"], ["새 도구 검토", "MinIO → Ceph"], ["AI 활용 · 검토 (우대)", "교차 검토 (AI 세션 4개)"]];
  const lw = 7.6, aw = 3.3, g = 0.1, rh = (YB - Y0 - 0.45 - g * (items.length - 1)) / items.length;
  head(M, Y0, lw, "공고 항목 → 근거", C.accent2);
  items.forEach(([a, b], i) => {
    const y = Y0 + 0.45 + i * (rh + g);
    node(M, y, aw, rh, a, null, { titlePt: 14 });
    arrow(M + aw, y + rh / 2, M + aw + 0.35, y + rh / 2);
    chip(M + aw + 0.35, y, lw - aw - 0.35, rh, b, "ok", { pt: 14 });
  });
  const x = M + lw + 0.4, w = W - M - x, gaps = ["실서비스 아님 · 5~10건/초", "물리 HW · 규제 감사 없음", "전환 작업 · 재해 복구 훈련 없음", "장기 운영 · 협업 없음"], gg = 0.2;
  head(x, Y0, w, "보여 주지 못하는 것", C.accent1);
  const gh = (YB - Y0 - 0.45 - gg * 3) / 4;
  gaps.forEach((t, i) => chip(x, Y0 + 0.45 + i * (gh + gg), w, gh, t, "ng", { pt: 16 }));
}

content("한계와 다음 단계",
  "docs/paper.md 6.3절과 7장. 한계: 호스트가 한 대라 죽으면 전부 함께 죽는다. 백업 사본이 한 곳뿐이고 저장소와의 통신이 암호화되지 않는다(TLS 없음). 알림은 파일에 기록될 뿐 사람에게 가지 않는다(12/3 사용자 결정으로 외부 전송은 붙이지 않는다). 모든 VM이 Restic 계정과 암호 하나를 함께 써서 VM 사이의 백업은 나뉘지 않는다. 격리망에서 호스트로 들어오는 길 중 Samba는 열려 있다(12/3 조회). "
  + "부하는 초당 5~10건, 장애 실험은 조건마다 1~6회다. 근본 원인을 확인하지 못하고 우회한 문제가 둘이다: 트러블슈팅 005(재시작 뒤 WAL 미전송)와 003(이미지 빌드 중 네트워크 꺼짐). 웹 서버의 자동 보안 업데이트는 껐다. 대가: 웹 서버의 패치는 사람이 롤링 절차를 돌려야 올라간다. "
  + "야간 자동 실행(복구 검증 04:30, 드리프트 점검 05:30 KST)은 12/3에 예정 시각에 스스로 도는 것을 확인했다. 다음 단계(회색, 아직 하지 않은 계획): 백업 사본을 호스트 밖에 하나 더 둔다, 새로 넣은 알림 규칙 셋을 실제로 울려 본다, 대신할 서버가 없는 4대의 패치 절차를 만든다, 알림 훈련을 반복해 감지 시간의 범위를 잰다, 우회한 두 문제의 근본 원인을 찾는다.");
{
  const cw = (CW - 0.6) / 2, g = 0.18;
  const cols = [["한계", C.accent1, "ng", ["호스트 1대", "백업 사본 1곳 · TLS 없음", "알림은 파일에만", "부하 5~10건/초 · 1~6회", "원인 못 찾고 우회: WAL 미전송 · 빌드 중 망 꺼짐"]],
                ["다음 단계", C.accent3, null, ["호스트 밖 백업 사본", "새 규칙 셋 실제 발화", "대체 서버 없는 4대 패치", "알림 훈련 반복", "우회한 2건의 원인 찾기"]]];
  cols.forEach(([h, color, kind, items], i) => {
    const x = M + i * (cw + 0.6);
    txt(h, { x, y: Y0, w: cw, h: 0.48, fontSize: 22, bold: true, color });
    const ih = (YB - Y0 - 0.65 - g * 4) / 5;
    items.forEach((t, k) => chip(x, Y0 + 0.65 + k * (ih + g), cw, ih, t, kind, { pt: 18 }));
  });
}

noteQueue.forEach(([slide, notes]) => slide.addNotes(notes.replace(/⟦flow:([a-z]+)⟧/g, (_, k) => {
  const f = FLOWNO[k];
  if (!f) throw new Error(`복구 흐름 장이 없다: ${k}`);
  return f.n > 1 ? `${f.at}~${f.at + f.n - 1}장` : `${f.at}장`;
})));
if (problems.length) { console.error(problems.join("\n")); process.exit(1); }
pres.writeFile({ fileName: OUT }).then(async () => {
  if (process.env.APPLY_THEME) await require(process.env.APPLY_THEME).applyTheme(OUT, THEME);
  console.log(`생성: ${path.relative(ROOT, OUT)}${process.env.APPLY_THEME ? "" : " (테마 색 미적용: APPLY_THEME 없음)"}`);
});
