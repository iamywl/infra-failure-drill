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
  const afterRun = names.map((n) => comp.scenarios[n].after.run);
  const all = Object.values(comp.scenarios);
  const sum = (k) => all.reduce((a, s) => a + s[k].firing_notifications, 0);
  const missed = all.reduce((a, s) => a + s.after.cause_missed.length + s.before.cause_missed.length, 0);
  const base = readJson("alerts/20261201-120034-baseline/result.json");
  const expected = base.scenarios.reduce((a, s) => a + Object.keys(s.expected_alert_latency_seconds).length, 0);
  const wal = base.scenarios.find((s) => s.scenario === "s3-block").expected_alert_latency_seconds.WalArchiveStuck;
  return { names, before, after, afterRun, totalBefore: sum("before"), totalAfter: sum("after"), missed, expected, baseMissed: base.missed_total, wal };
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

// 추가 복구 시나리오 A~D(12/3)의 결과 파일. 실행 이름은 각 README·summary.md가 정리에 쓴 것과 같다.
function loadExtra() {
  const cfgRuns = ["20261203-022436-lb", "20261203-022724-lb", "20261203-023014-db", "20261203-023306-db"]; // 상태 점검을 계속 돌린 판(첫 판 3회는 뺀다, 트러블슈팅 011)
  const cutRuns = { beforeHold: "20261203-030304-mid-restore-cut-replay", beforeKill: "20261203-032636-mid-restore-cut-replay-kill", beforeAuto: "20261203-034022-mid-restore-cut-replay-kill",
                    afterHold: "20261203-035439-mid-restore-cut-replay", afterKill: "20261203-035844-mid-restore-cut-replay-kill",
                    fetchBefore: "20261203-040147-mid-restore-cut-fetch", fetchAfter: "20261203-040810-mid-restore-cut-fetch" };
  const cut = {};
  Object.entries(cutRuns).forEach(([k, id]) => { cut[k] = { id, ...readJson(`chaos/${id}/result.json`) }; });
  const key = readJson("key-rotation/20261203-050413/result.json"), keyRe = readJson("key-rotation/20261203-053105-recheck/result.json");
  return {
    cfg: cfgRuns.map((id) => ({ id, ...readJson(`config-restore/${id}/result.json`) })),
    tl: readJson("chaos/20261203-024158-timeline-branch/result.json"),
    tlLatest: readJson("chaos/20261203-024519-timeline-branch-latest/result.json"),
    cut, key, keyCases: [...key.cases, ...keyRe.cases],
  };
}
const chaos = loadChaos(), restore = loadRestore(), alerts = loadAlerts(), patch = loadPatch(), drift = loadDrift(), deleteLost = loadDelete();
const alertTl = loadAlertTimeline();
const X = loadExtra();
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
// 5회차 약속: 9단계 값은 그림 생성기(파이썬 f"{x:.1f}")와 같은 반올림으로 적는다. 2진수로 딱 떨어지는 x.x5(24.25, 34.75)는 짝수 쪽으로 간다.
const f1 = (v) => { v = Number(v); if (Number.isInteger(v * 4) && !Number.isInteger(v * 2)) { const t = Math.floor(v * 10); return ((t % 2 === 0 ? t : t + 1) / 10).toFixed(1); } return v.toFixed(1); };

// ── 9단계(12/4) 결과 파일 ──
const R9 = (id) => readJson(`replication/20261204-${id}/result.json`);
const wc9 = readLines("replication/20261204-042934-write-cost/results.jsonl");
const f9 = { crashA: R9("050827-primary-crash"), crashS: R9("051148-primary-crash"), crash10: R9("051458-primary-crash"),
  repS: R9("051806-replica-crash"), repStrict: R9("052117-replica-crash"), partA: R9("052428-partition"), partS: R9("060535-partition"),
  freeze: R9("052731-patroni-freeze"), flaky10: R9("054557-flaky"), flaky30: R9("054854-flaky") };
if (f9.partA.lost !== 83 || f9.partS.lost !== 0) throw new Error("고립 실험 결과가 예상과 다르다");
const sec1 = (v) => `${f1(v)}초`;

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
    { text: { text: "Infra Failure Drill · 2026-12-04", options: { x: M, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: C.accent3, margin: 0 } } },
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
const chW = (ch) => (/[ᄀ-ᇿ　-鿿가-힯＀-￯①-⑳→≠]/.test(ch) ? 1 : ch === " " ? 0.3 : /[A-Z0-9~]/.test(ch) ? 0.63 : 0.53);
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
// 목록 번호(①②③, 4회차 결정 1): 차례가 아닌 목록에만 쓴다. 원을 그리지 않고 글자로 둔다.
const LIST_NO = "①②③④⑤⑥⑦⑧⑨";
function listNo(x, y, i, d = 0.42) {
  txt(LIST_NO[i], { x, y, w: d, h: d, fontSize: 20, bold: true, align: "center", valign: "middle", color: C.text1 });
}
// 종료 코드 범례 띠(4회차 결정 6). j · k 장과 래퍼 판단도 장에 같은 띠를 붙인다.
const EXIT_CODES = [["0", "받음"], ["1", "없음 · 원인 불명"], ["74", "정말 없음"], ["124", "시간 초과"], ["126", "복구 중단"], ["137", "강제 종료"]];
function exitBand(y, x = M, w = CW) {
  const h = 0.32;
  box(x, y, w, h, C.background2);
  txt("종료 코드", { x: x + 0.12, y, w: 1.0, h, fontSize: 12, bold: true, valign: "middle", color: C.accent3 });
  const runs = [];
  EXIT_CODES.forEach(([c, t], i) => {
    runs.push({ text: c, options: { bold: true, color: c === "126" ? C.accent2 : C.text1 } });
    runs.push({ text: ` ${t}${i < EXIT_CODES.length - 1 ? "  ·  " : ""}`, options: { color: C.text1 } });
  });
  guard(y, h, "종료 코드 띠");
  cur.addText(runs, { isTextBox: true, x: x + 1.1, y, w: w - 1.2, h, margin: 0, fontSize: 12, valign: "middle", objectName: `exitband-${++seq}` });
}
// 한계 상자(4회차 결정 7): 주황 테두리, 글자는 검정. 주황 글씨는 "재지 않음" 전용이다.
function limBox(x, y, w, h, text, pt = 12, o = {}) {
  box(x, y, w, h, C.background1, { line: THEME.colors.accent1, lineW: 1.5 });
  txt(text, { x: x + 0.08, y, w: w - 0.16, h, fontSize: pt, bold: o.bold !== false, align: o.align || "left", valign: "middle", color: C.text1 });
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
    if (it.sub) { // 이름표 아래 작은 회색 꼬리표(실행 이름 등)
      txt(it.label, { x, y: yy, w: lw - 0.15, h: rh * 0.55, fontSize: pt, align: "right", valign: "bottom", color: C.text1 });
      txt(it.sub, { x, y: yy + rh * 0.55, w: lw - 0.15, h: rh * 0.45, fontSize: 12, align: "right", valign: "top", color: C.accent3 });
    } else txt(it.label, { x, y: yy, w: lw - 0.15, h: rh, fontSize: pt, align: "right", valign: "middle", color: C.text1 });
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
// 화면에 다른 장의 번호를 쓸 때(예: "→ 42장")는 sref(이름)를 쓴다. 장을 만들 때 content(..., 이름)으로 등록하고,
// 다 만든 뒤 SREF의 번호와 실제 번호가 다르면 멈춘다(장을 넣거나 빼면 SREF를 고친다).
// 4회차: 응급실 비유(22장 앞), 래퍼 판단도(j 흐름 뒤), k 흐름 두 장으로 나눔 → 63장에서 66장
// 12/4: "복제와 자동 전환" 구획 5장을 "검증과 결론" 앞에 넣음 → 71장, 검토 뒤 수정의 번호 +5
// 5회차: 공통 표 앞에 "읽는 예" 1장(22장 뒤 +1), 9단계 구획 5 → 9장(검증과 결론 +4) → 76장
const SREF = { extra: 32, eFlow: 29, cut: 38, cutFlow: 39, wrapper: 41, scope: 47,
               provision: 45, minio: 46, restoreVerify: 48, rpo: 49, stuck: 50, audit: 52, zeroGone: 54, alertTune: 55,
               configState: 51, hardening: 56, drift: 57, loadgen: 60, fixes: 71, rewind: 69, failover: 63 };
const SREF_SEEN = {};
const sref = (k) => { if (!SREF[k]) throw new Error(`장 이름이 없다: ${k}`); return `${SREF[k]}장`; };
const mark = (key) => { SREF_SEEN[key] = slideNo; };
function content(title, notes, key) {
  cur = pres.addSlide({ masterName: "CONTENT", sectionTitle: section }); curDark = false; curTitle = title; slideNo++;
  if (need(title, CW, 28) > 0.6) fail(`제목이 한 줄을 넘는다: ${title}`);
  cur.addText(title, { placeholder: "title" });
  noteQueue.push([cur, notes]);
  if (key) SREF_SEEN[key] = slideNo;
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
  // 이름표와 아래 글이 두 줄이면 그만큼 높이를 쓴다(타일이 높을 때만)
  const lh = Math.max(0.32, need(label, w - 0.4, 15)), sh = sub ? Math.max(0.32, need(sub, w - 0.4, 14)) : 0;
  txt(label, { x: x + 0.2, y: y + 0.12, w: w - 0.4, h: lh, fontSize: 15, bold: true, color: C.accent3 });
  big(x + 0.2, y + 0.13 + lh, w - 0.4, h - 0.13 - lh - (sub ? sh + 0.1 : 0.1), value, unit, { pt: Math.min(o_pt(h), [...String(value)].length > 7 && w < 3 ? 32 : 99) }); // 좁은 타일의 긴 값은 한 줄에 들게 줄인다
  if (sub) txt(sub, { x: x + 0.2, y: y + h - sh - 0.1, w: w - 0.4, h: sh, fontSize: 14, color: C.text1 });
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
// 복구 흐름의 공통 단계(3회차 약속: 번호를 붙이지 않고 낱말로만 쓴다)
const STEP_WORDS = ["장애", "감지", "판단", "격리", "복원", "재생", "검증", "복귀", "사후"];
// 값의 출처 표식(3회차 약속. "그림 읽는 법" 장과 보고서 그림 1이 같다). 점선 테두리는 "필요할 때만"의 뜻이라 여기에 쓰지 않는다.
//   이 실행에서 잰 값       = 보통 상자
//   다른 실행의 값          = 회색 글씨 "참고" 상자, 앞에 †, 실행 이름을 붙이고 흐름 화살표를 잇지 않는다(시간 줄 밖 오른쪽 여백)
//   재지 않음 · 이 실행에 없음 = 주황 글씨 상자, 화살표를 잇지 않는다
function unBox(x, y, w, h, text, pt = 14, o = {}) {
  box(x, y, w, h, C.background1, { line: THEME.colors.accent4, lineW: 1 });
  txt(text, { x: x + 0.05, y, w: w - 0.1, h, fontSize: pt, bold: o.bold !== false, align: o.align || "center", valign: "middle", color: C.accent1 });
}
function refBox(x, y, w, h, text, pt = 12, o = {}) {
  box(x, y, w, h, C.background1, { line: THEME.colors.accent4, lineW: 1 });
  txt(text, { x: x + 0.08, y, w: w - 0.16, h, fontSize: pt, align: o.align || "left", valign: "middle", color: C.accent3 });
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
  `KVM 호스트 1대 · VM 7대\n프로비저닝 · 백업 · 복구 검증 · 관측 · 하드닝 · 롤링 패치 · 복제와 자동 전환\n복구 검증 ${restore.n}/${restore.n} = 복구 검증(매일 도는 작업) 정상 실행 ${restore.n}회 모두 통과\n측정 RPO(잃은 데이터의 시간 폭) ${range(rpo(chaos.s10))}초 = WAL 보관 주기 10초로 ${chaos.s10.length}번 잰 범위\n\nInfra Failure Drill · 2026-12`,
  "토스뱅크 Infrastructure Operations Engineer 공고를 겨냥한 실습 프로젝트다. 가상 서버 7대(12/4에 DB 대기 서버를 더해 6 → 7)의 구축, 백업, 복구, 감시, 패치, 복제와 자동 전환을 자동화하고 일부러 고장 내서 실제로 되는지 쟀다. "
  + "서버 생성(프로비저닝), 백업과 복구 검증, 감시(관측), 보안 설정 강화(하드닝), 무중단 패치, DB 복제와 자동 전환(9단계)을 한 사이클로 다뤘다. 전체 내용은 docs/paper.md에 있다. 호스트 한 대의 실습 환경이며 실서비스가 아니다. "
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
    listNo(x + 0.3, y + (rh - 0.42) / 2, i);
    cur.addText([{ text: h, options: { fontSize: 19, bold: true, color: C.text1, breakLine: true } }, { text: d, options: { fontSize: 14, color: C.text2 } }],
      { isTextBox: true, x: x + 0.95, y, w: w - 1.1, h: rh, margin: 0, valign: "middle", align: "left", objectName: `principle-${++seq}` });
  });
}

content("운영 사이클",
  "docs/paper.md 1장의 운영 사이클 그림. 여덟 영역을 순서대로 다뤘고(⑧ 복제와 자동 전환은 12/4, 9단계에 더함), 각 영역은 앞 영역이 남긴 한계에서 출발했다. 영역을 따로 만든 것이 아니라 앞에서 드러난 한계가 다음 영역의 과제가 됐다. "
  + "① 프로비저닝이 남긴 것: 다시 만들 수 없는 DB 데이터. ② 백업이 남긴 것: 복원해 본 적 없는 백업. "
  + "③ 복구 검증이 남긴 것: 사람이 늘 지켜봐야 할 사실 3가지. 멈춘 백업은 실패로 기록되지 않는다, DB를 재시작하면 한동안 WAL이 저장소로 올라가지 않는다, 내려간 저장 디스크(OSD)는 스스로 돌아오지 않는다. 그래서 관측(④)이 필요했다. "
  + "④ 관측이 남긴 것: 장애 하나에 통지 5건. ⑥ 하드닝이 남긴 것: 밀린 보안 업데이트. 알림 개선(⑤)과 하드닝(⑥) 사이에는 그런 연결이 없다. "
  + "③ 복구 검증이 남긴 또 하나: DB가 한 대라 DB 서버가 죽으면 사람이 백업에서 되살리는 길밖에 없었다. 그래서 ⑧에서 대기 서버와 자동 전환을 붙였다(docs/stages/09-replication-failover.md 1절).");
{
  const nw = 1.32, g = (CW - 8 * nw) / 7, nh = 1.45, y0 = Y0 + 0.3;
  [["① 프로비저닝", null], ["② 백업", null], ["③ 복구 검증", "장애 주입"], ["④ 관측", null], ["⑤ 알림 개선", null], ["⑥ 하드닝", "드리프트 점검"], ["⑦ 롤링 패치", null], ["⑧ 복제", "자동 전환"]].forEach(([t, sub], i) => {
    const x = M + i * (nw + g);
    node(x, y0, nw, nh, t, sub, { titlePt: 15, subPt: 13 });
    if (i < 7) arrow(x + nw, y0 + nh / 2, x + nw + g, y0 + nh / 2);
  });
  txt("12/4 더함", { x: M + 7 * (nw + g), y: y0 + nh + 0.05, w: nw, h: 0.28, fontSize: 12, align: "center", color: C.accent3 });
  const cy = y0 + nh + 0.95, cw = (CW - 5 * 0.22) / 6, ch = 1.9;
  head(M, cy - 0.45, CW, "다음 영역에 넘긴 과제");
  [["① → ②", "DB 데이터"], ["② → ③", "복원해 본 적 없는 백업"], ["③ → ④", "감시할 사실 3\n백업이 멈춤\nWAL이 안 올라감\n디스크가 안 돌아옴"], ["④ → ⑤", "장애 1 = 통지 5"], ["⑥ → ⑦", "밀린 보안 업데이트"], ["③ → ⑧", "DB 1대\n= 사람이 되살림"]].forEach(([h, d], i) => {
    chip(M + i * (cw + 0.22), cy, cw, ch, h, null, { sub: d, pt: 19, subPt: i === 2 ? 13 : 14 });
  });
}

content("그림 읽는 법",
  "이 덱의 모든 그림이 지키는 약속이다. 보고서(docs/paper.md) 그림 1과 문구가 같다. 왼쪽 칸은 선과 번호, 가운데 칸은 모양·테두리·색, 오른쪽 칸은 값의 출처다. "
  + "선은 세 가지뿐이다. 진한 실선에 꽉 찬 화살촉은 데이터나 요청이 가는 쪽이다(예: 주문, INSERT, 백업, 조회 결과). 회색 실선에 속 빈 화살촉은 연결을 거는 쪽(누가 먼저 접속하는가)이며 꼭 필요한 장에만 쓴다. 예를 들어 지표 저장소는 각 서버에 접속해(연결: 저장소 → 서버) 지표를 가져온다(데이터: 서버 → 저장소). 둘의 방향이 같으면 데이터 화살표 하나만 그린다. "
  + "점선은 막힌 길 하나의 뜻으로만 쓰고 끝에 ✕를 단다. 응답만 따로 그리는 선은 없다. 응답은 진한 실선에 '결과'·'조회 결과' 이름표를 단다. 조작·명령 화살표에는 동사 이름표(지움, 멈춤, 띄움, 넣음)를 단다. 같은 것의 상태가 바뀌는 것은 화살표 대신 상자 안 글자 'A → B'로 쓴다. "
  + "번호는 세 가지다(4회차 결정). 흰 원 숫자 ①②③은 그 그림 안 목록의 번호이고 그림마다 따로 센다(차례가 아니다). 검은 원 안의 숫자 1, 2, 3은 그림 안의 상자에서 일이 일어난 차례다(복구 흐름 장, 터널 장, 알림 시간축 장 등). "
  + "복구 흐름 장의 제목 아래 '이 시나리오의 차례' 미니 지도에서는 칸 아래의 원 없는 작은 회색 숫자가 그 시나리오가 단계를 지난 차례이고, 칸 사이 화살표가 그 차례를 잇는다. 거꾸로 가는 칸(예: 복귀가 검증보다 먼저)은 아래로 돌아가는 화살표로 그린다. 오른쪽 아래 예시가 둘을 나란히 보인다. "
  + "주황 원 안의 글자(h~k)는 '추가 시나리오' 장에서 그 시나리오가 흔든 자리다. 복구 흐름의 단계에는 번호를 붙이지 않고 낱말 아홉 개(장애, 감지, 판단, 격리, 복원, 재생, 검증, 복귀, 사후)로만 쓴다. "
  + "굵은 테두리는 다시 만들 수 없는 상태(운영 DB의 데이터)에만 쓴다. 점선 테두리 상자는 필요할 때만 있는 것(복구 검증 때만 만드는 VM, 검증 중에만 여는 통로)이다. 색은 세 가지다. 청록은 통과, 해 본 것, 해결이다. 주황은 문제, 해 보지 않은 것, 한계다. 회색·흰색은 중립이다. 보안 한계처럼 흐름 옆에 따로 짚는 한계는 흰 바탕에 주황 테두리 상자(글자는 검정)로 그린다. 주황 글씨는 '재지 않음' 하나의 뜻으로만 쓴다. "
  + "값의 출처 표식은 세 가지다. 보통 상자의 값은 그 실행에서 잰 값이다. 회색 글씨에 † 기호가 붙은 '참고' 상자는 다른 실행에서 잰 값이고 실행 이름을 함께 적으며, 흐름 화살표를 잇지 않고 시간 줄 밖 오른쪽에 둔다. 주황 글씨 상자는 재지 않았거나 그 실행에 없는 것이고, 역시 화살표를 잇지 않는다. 점선 테두리는 출처 표식에 쓰지 않는다.");
{
  const gx = 0.35, cw = (CW - 2 * gx) / 3, sw = 1.45, rh = 0.6, n = 7, g = (YB - Y0 - 0.42 - n * rh) / (n - 1);
  const cols = [
    ["선 · 번호", [
      [(x, y) => arrow(x + 0.05, y + rh / 2, x + sw - 0.05, y + rh / 2, null, { width: 2.25 }), "진한 실선 ▶ = 데이터 · 요청 (결과도 이 선)"],
      [(x, y) => arrow(x + 0.05, y + rh / 2, x + sw - 0.05, y + rh / 2, null, { conn: true, width: 2.25 }), "회색 실선 > = 연결을 거는 쪽"],
      [(x, y) => { seg(x + 0.05, y + rh / 2, x + sw - 0.4, y + rh / 2, { dash: true, color: THEME.colors.accent1 }); blocked(x + sw - 0.22, y + rh / 2); }, "점선 ✕ = 막힌 길 (점선은 이 뜻만)"],
      [(x, y) => { arrow(x + 0.05, y + rh / 2, x + sw - 0.05, y + rh / 2, null); txt("지움", { x, y: y + 0.02, w: sw, h: 0.26, fontSize: 12, align: "center", color: C.accent3 }); }, "화살표 위 동사 = 조작 · 명령"],
      [(x, y) => node(x, y + 0.06, sw, rh - 0.12, "A → B", null, { titlePt: 15 }), "상자 안 A → B = 같은 것의 상태 변화"],
      [(x, y) => txt("① ② ③", { x, y, w: sw, h: rh, fontSize: 18, bold: true, align: "center", valign: "middle", color: C.text1 }), "흰 원 ①②③ = 목록 번호 (차례 아님)"],
      [(x, y) => [1, 2, 3].forEach((k, j) => orderBadge(x + 0.25 + j * 0.45, y + rh / 2, k)), "검은 원 1 2 3 = 상자에서 일이 일어난 차례"],
    ]],
    ["모양 · 테두리 · 색", [
      [(x, y) => evt(x, y + 0.04, sw, rh - 0.08, "이벤트"), "둥근 = 계기 (시각 · 명령 · 장애)"],
      [(x, y) => node(x, y, sw, rh, "하는 일", "제품 이름", { titlePt: 14, subPt: 12 }), "네모 = 처리 · 위 일반 이름 / 아래 제품"],
      [(x, y) => node(x, y + 0.04, sw, rh - 0.08, "운영 DB", null, { titlePt: 15, lineW: 3 }), "굵은 테두리 = 다시 못 만드는 상태만"],
      [(x, y) => node(x, y + 0.04, sw, rh - 0.08, "복원 VM", null, { titlePt: 15, dash: true }), "점선 테두리 = 필요할 때만 있음"],
      [(x, y) => chip(x, y + 0.04, sw, rh - 0.08, "통과 · 해결", "ok", { pt: 14 }), "청록 = 통과 · 해 본 것 · 해결"],
      [(x, y) => chip(x, y + 0.04, sw, rh - 0.08, "문제 · 한계", "ng", { pt: 14 }), "주황 = 문제 · 안 해 본 것 · 한계"],
      [(x, y) => chip(x, y + 0.04, sw, rh - 0.08, "설명", null, { pt: 14 }), "회색 · 흰색 = 중립"],
    ]],
    ["값의 출처", [
      [(x, y) => node(x, y + 0.04, sw, rh - 0.08, "12.3초", null, { titlePt: 15 }), "보통 상자 = 이 실행에서 잰 값"],
      [(x, y) => refBox(x, y + 0.04, sw, rh - 0.08, "† 81.2초", 14, { align: "center" }), "회색 † 참고 = 다른 실행의 값 (실행 이름)"],
      [(x, y) => unBox(x, y + 0.04, sw, rh - 0.08, "재지 않음", 14), "주황 글씨 상자 = 재지 않음 · 이 실행에 없음"],
    ]],
  ];
  cols.forEach(([h, items], c) => {
    const x = M + c * (cw + gx);
    head(x, Y0, cw, h);
    items.forEach(([draw, label], i) => {
      const y = Y0 + 0.42 + i * (rh + g);
      draw(x, y);
      txt(label, { x: x + sw + 0.15, y, w: cw - sw - 0.15, h: rh, fontSize: 14, bold: true, valign: "middle", color: C.text1 });
    });
  });
  // 차례 두 가지(4회차 결정 1): 미니 지도 칸 아래 회색 숫자 = 단계 차례, 상자 옆 검은 원 = 일 차례. 나란히 보인다.
  const x = M + 2 * (cw + gx), y0 = Y0 + 0.42 + 3 * (rh + g) + 0.05;
  head(x, y0, cw, "차례 두 가지");
  const ey = y0 + 0.4, mw = 0.5, mh = 0.26, mg = 0.2, hw = 1.85;
  ["장애", "격리", "복원"].forEach((t, k) => {
    const bx = x + k * (mw + mg);
    box(bx, ey, mw, mh, C.text2);
    txt(t, { x: bx, y: ey, w: mw, h: mh, fontSize: 12, bold: true, align: "center", valign: "middle", color: C.background1 });
    txt(String(k + 1), { x: bx, y: ey + mh, w: mw, h: 0.2, fontSize: 12, align: "center", valign: "top", color: C.accent3 });
    if (k < 2) arrow(bx + mw, ey + mh / 2, bx + mw + mg, ey + mh / 2, null, { width: 1 });
  });
  txt("미니 지도 칸 아래 숫자\n= 단계 차례", { x, y: ey + 0.5, w: hw, h: 0.44, fontSize: 12, bold: true, color: C.text1 });
  const nx = x + hw + 0.15, nw2 = cw - hw - 0.15;
  box(nx + 0.12, ey, nw2 - 0.12, mh + 0.06, C.background1, { line: THEME.colors.dk2, lineW: 1.25 });
  txt("DB 중지", { x: nx + 0.4, y: ey, w: nw2 - 0.45, h: mh + 0.06, fontSize: 12, bold: true, align: "center", valign: "middle", color: C.text1 });
  orderBadge(nx + 0.2, ey + 0.02 + 0.13, 4);
  txt("상자 옆 검은 원\n= 일 차례", { x: nx, y: ey + 0.5, w: nw2, h: 0.44, fontSize: 12, bold: true, color: C.text1 });
  // 추가 시나리오 장의 주황 원 글자
  const oy = ey + 1.0;
  badge(x, oy, "j", C.accent1, 0.34);
  txt(`주황 원 글자 h~k = 추가 시나리오가\n흔든 곳 (${sref("extra")})`, { x: x + 0.42, y: oy - 0.05, w: cw - 0.42, h: 0.44, fontSize: 12, bold: true, valign: "middle", color: C.text1 });
  // 복구 흐름의 단계: 번호 없이 낱말 아홉 개(3회차 약속)
  const wy = oy + 0.45;
  txt("단계 낱말 아홉 · 번호 없음", { x, y: wy, w: cw, h: 0.26, fontSize: 12, bold: true, color: C.accent3 });
  const ww = (cw - 8 * 0.03) / 9, wh = 0.28;
  STEP_WORDS.forEach((t, k) => {
    const bx = x + k * (ww + 0.03);
    box(bx, wy + 0.28, ww, wh, C.background1, { line: THEME.colors.dk2, lineW: 1 });
    txt(t, { x: bx, y: wy + 0.28, w: ww, h: wh, fontSize: 12, bold: true, align: "center", valign: "middle", color: C.text1 });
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
  + "서비스망(ti-svc, 192.168.80.0/24)은 NAT 모드로, VM 7대가 여기에 있고 바깥(패키지 저장소 등)으로 나갈 수 있다. NAT는 나가기만 하는 정문이라 바깥 사용자가 먼저 들어올 수는 없다. 그래서 시험할 때는 호스트가 사용자 자리에 서서 요청을 보낸다(왼쪽 위 상자). "
  + "요청은 요청 나눔(ti-lb-1의 HAProxy :80, .51) → 웹 서버 2대(.11, .12) → DB 입구(같은 ti-lb-1의 HAProxy :5432) → 그때의 주 DB로 간다. 두 상자는 같은 VM(ti-lb-1) 위의 HAProxy 두 쪽이다. 12/4(9단계)부터 DB가 두 대(ti-db-1 .21, ti-db-2 .22)이고, 둘 중 주 서버 한 대만 쓰기를 받는다. 지금 주 서버는 ti-db-1이지만 장애 전환 뒤에는 바뀔 수 있다. "
  + "주 서버를 정하는 임대 장부(etcd)는 DB 두 대와 관측 서버에 한 벌씩, 모두 3대다(→ 9단계 구획). 주 DB는 백업 저장소(ti-backup-1, .31)로 백업을 보낸다. 관측 서버(ti-obs-1, .41)는 모든 VM에서 지표와 로그를 모은다. 보고서 그림 architecture와 같은 구성이다. "
  + "격리망(ti-restore, 192.168.81.0/24)은 libvirt의 mode=none 네트워크로, 호스트가 바깥으로 전달하지 않아 서비스망과 인터넷 어디에도 닿지 않는다. 복원 DB(ti-restore-*, 192.168.81.10)는 복구 검증 때만 만들고 끝나면 지운다(점선 테두리). "
  + "격리망에서 호스트 자신으로 들어오는 길은 DNS(53)·DHCP(67)·ping·Samba(137~139, 445)만 열려 있고 호스트 SSH(22)를 포함한 나머지는 막혀 있다. 12/3에 호스트에서 읽기 전용으로 조회한 결과이고(iptables -S INPUT, ufw status), 막는 것은 호스트에 원래 있던 ufw다. 격리 VM에서 실제로 접속해 보지는 않았다. "
  + "각 VM의 네트워크 장치는 하나씩이라 두 망을 잇는 길은 없다. 복구 검증이 도는 동안에만 호스트가 SSH 통로를 열어, 백업 파일이 백업 저장소 → 호스트 → 복원 DB로 내려간다. 통로를 거는 쪽은 호스트다(회색 속 빈 화살표: 호스트 → 복원 DB). 자세한 순서는 다음 장. "
  + "그래서 복원한 DB가 잘못된 설정으로 운영 DB에 접속하거나 운영 백업을 덮어쓸 길이 없다.");
{
  const fx = M, fy = Y0 - 0.05, fw = W - M - fx, fh = 5.35;
  zone(fx, fy, fw, fh, "호스트 · KVM", { lineW: 2, pt: 14 });
  const hx = 10.95, hw = 1.65;
  const ax = 2.15, ay = fy + 0.45, aw = hx - 0.6 - ax, ah = 3.02;
  zone(ax, ay, aw, ah, "서비스망 ti-svc · 192.168.80.0/24 · NAT");
  // 12/4(9단계): 앱 → 로드밸런서의 DB 입구 :5432 → 주 DB. DB 두 대, etcd 3대(db-1 · db-2 · obs). 보고서 그림 architecture와 같다.
  const ry = ay + 0.5, rh = 1.25, ws = [1.42, 1.38, 1.3, 1.5, 1.4], xs = [2.3, 3.92, 5.5, 7.0, 8.8];
  // 시험 요청은 호스트가 사용자 자리에서 보낸다(NAT는 나가기만 하므로 바깥 사용자는 들어오지 못한다)
  node(M + 0.12, ry, 1.33, rh, "시험 요청", "호스트 =\n사용자 자리", { titlePt: 14, subPt: 12 });
  arrow(M + 1.45, ry + rh / 2, xs[0], ry + rh / 2);
  node(xs[0], ry, ws[0], rh, "요청 나눔", "ti-lb-1\nHAProxy :80", { titlePt: 15, subPt: 12 });
  node(xs[1], ry, ws[1], rh, "웹 서버 ×2", "ti-web-1 · 2\nNginx + 앱", { titlePt: 15, subPt: 12 });
  node(xs[2], ry, ws[2], rh, "DB 입구", "HAProxy\n:5432", { titlePt: 15, subPt: 12 });
  node(xs[3], ry, ws[3], rh, "주 DB", "ti-db-1\nPatroni · etcd", { titlePt: 15, subPt: 12, lineW: 3 });
  node(xs[3], ry + rh + 0.4, ws[3], 0.8, "대기 DB", "ti-db-2 · etcd", { titlePt: 14, subPt: 12 });
  node(xs[4], ry, ws[4], rh, "백업 저장소", "ti-backup-1\nCeph S3 :8080", { titlePt: 15, subPt: 12 });
  for (let k = 0; k < 4; k++) arrow(xs[k] + ws[k], ry + rh / 2, xs[k + 1], ry + rh / 2, null, k === 3 ? { width: 2.25 } : {});
  arrow(xs[3] + ws[3] / 2, ry + rh, xs[3] + ws[3] / 2, ry + rh + 0.4, "복제", { labelW: 0.6 });
  node(xs[1], ry + rh + 0.4, xs[2] + ws[2] - xs[1], 0.8, "관측 · ti-obs-1 · etcd", "← 모든 VM의 지표 · 로그", { titlePt: 14, subPt: 12 });
  // 격리망
  const by = fy + 3.55, bh = 1.6;
  zone(ax, by, aw, bh, "격리망 ti-restore · 192.168.81.0/24 · mode=none (밖으로 전달 안 함)");
  const rx = 8.5, rvy = by + 0.45, rvh = 0.95;
  node(rx, rvy, 1.75, rvh, "복원 DB", "ti-restore-*", { titlePt: 15, subPt: 13, dash: true });
  seg(rx, rvy + 0.3, 6.55, rvy + 0.3, { dash: true, color: THEME.colors.accent1 });
  blocked(6.35, rvy + 0.3);
  txt("서비스망 · 인터넷", { x: 3.3, y: rvy + 0.14, w: 2.8, h: 0.32, fontSize: 15, bold: true, align: "right", color: C.text1 });
  txt("→ 호스트 자신: DNS · DHCP · ping · Samba만 · SSH 22 ✕", { x: ax + 0.15, y: rvy + 0.62, w: rx - ax - 0.3, h: 0.3, fontSize: 13, bold: true, align: "right", color: C.text2 });
  // 호스트의 SSH 통로(검증 중에만)
  node(hx, ry, hw, rvy + rvh - ry, "SSH 통로", "호스트가 엶\n검증 중에만", { titlePt: 15, subPt: 13, dash: true });
  const bx = xs[4] + ws[4];
  arrow(bx, ry + rh / 2, hx, ry + rh / 2, "백업", { width: 2.25 });
  arrow(hx, rvy + 0.25, bx, rvy + 0.25, "SSH 접속", { conn: true });
  arrow(hx, rvy + rvh - 0.2, bx, rvy + rvh - 0.2, "백업", { width: 2.25, below: true });
  arrowKey(M + 0.12, 5.6, true); // 왼쪽 아래 빈자리(서비스망 · 격리망 테두리 밖, 호스트 안)
}

content("SSH 역방향 포트 전달: 차례 1 → 4",
  "복원 VM이 격리망에 있으면서도 백업 저장소 한 곳에서만 백업을 내려받는 방법이다(ansible/restore-verify.yml의 ansible_ssh_extra_args: -R 18080:<백업 저장소>:8080). "
  + "차례는 화살표 위 검은 원 숫자다(4회차: 차례 = 검은 원). 1 호스트의 Ansible이 복원 VM에 SSH로 접속한다. 연결을 거는 쪽은 호스트다. 격리 VM이 호스트로 SSH를 거는 것이 아니다. "
  + "2 그 SSH 연결에 '역방향 포트 전달(-R)'을 걸어 두었기 때문에, 복원 VM 안에서 127.0.0.1:18080(VM 자기 자신의 18080번 방)에 접속하면 그 요청이 SSH 연결을 거꾸로 타고 호스트로 나온다. "
  + "3 호스트가 그 요청을 받아 백업 저장소(192.168.80.31:8080)에 대신 접속한다. 4 백업 파일은 같은 길을 되돌아 백업 저장소 → 호스트 → 복원 VM으로 내려간다. "
  + "-L(로컬 전달)은 내 쪽에 입구를 열고 상대 쪽에서 나가는 통로, -R(역방향 전달)은 상대 쪽(복원 VM)에 입구를 열고 내 쪽(호스트)에서 나가는 통로다. "
  + "복호화 키와 복원용 S3 계정(읽기 전용)은 Ansible이 같은 SSH 연결로 복원 VM의 WAL-G 설정 파일에 써 넣는다. 검증이 끝나면 VM을 통째로 지우므로 통로와 키도 함께 사라진다. "
  + "선: 1은 연결을 거는 쪽(회색 속 빈 화살표), 2·3은 그 연결을 타고 가는 요청, 4는 내려오는 백업 파일이다(진한 실선). 아래 -L 상자는 비교용이고 이 프로젝트는 쓰지 않는다. "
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
  // 차례(4회차 결정 1): 검은 원 숫자 + 이름표. 원은 이름표 왼쪽에 둔다.
  const step = (x1, x2, y, n, t, o) => {
    arrow(x1, y, x2, y, null, o);
    const lw = [...t].reduce((a, ch) => a + chW(ch), 0) * em(12) / 0.95 + 0.05, cx = (x1 + x2) / 2;
    orderBadge(cx - lw / 2 - 0.2, y - 0.17, n);
    txt(t, { x: cx - lw / 2, y: y - 0.3, w: lw, h: 0.26, fontSize: 12, align: "center", color: C.accent3 });
  };
  step(hx, M + vw, ys[0], 1, "SSH 접속", { conn: true, width: 2 });
  step(M + vw, hx, ys[1], 2, ":18080 요청", { width: 2 });
  step(hx + hw, sx, ys[1], 3, ":8080 요청", { width: 2 });
  step(sx, hx + hw, ys[2], 4, "백업 파일", { width: 2.5 });
  step(hx, M + vw, ys[2], 4, "백업 파일", { width: 2.5 });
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
  "사용자 요청은 요청 나눔(ti-lb-1, HAProxy :80)으로 들어와 웹 서버 두 대의 Nginx(:80)로 나뉘고, Nginx는 같은 VM의 Flask 앱(gunicorn, 127.0.0.1:8000)에 넘기며, 앱은 DB를 읽고 쓴다. 12/4(9단계)부터 앱은 DB에 바로 붙지 않고 DB 입구(같은 ti-lb-1의 HAProxy :5432)로 붙고, HAProxy가 1초마다 두 DB의 Patroni에 /primary를 물어 200을 준 주 서버로만 보낸다(→ 9단계 구획). "
  + "셋이 하는 일이 다르다. HAProxy는 여러 웹 서버에 요청을 나누고 죽은 서버를 뺀다. Nginx는 웹 서버의 앞문으로 요청을 받아 앱에 넘기고 접근 로그를 남긴다. gunicorn은 파이썬 앱(Flask)을 실제로 실행하는 프로그램이다. "
  + "아래 두 줄은 같은 HAProxy가 하는 상태 점검이다. 점검하는 쪽은 HAProxy이고, 점검 대상은 각 웹 서버의 상태 확인 주소 /healthz(앱이 DB까지 닿는지 보고 답한다)다. HAProxy는 2초마다 웹 서버를 점검한다. 두 번 연속 실패하면 그 서버를 빼고 남은 서버로만 보낸다(fall 2). 두 번 연속 성공하면 다시 넣는다(rise 2). "
  + "롤링 패치는 이 점검을 기다리지 않고 미리 서버를 비운다(흐름과 별개, 7단계)."
  + flowRef("e"));
{
  const h = 1.15, g = 0.45, rw = (CW - EW - 4 * g) / 4, ys = [Y0 + 0.2, Y0 + 2.15, Y0 + 3.7];
  const col = (k) => M + EW + g + k * (rw + g);
  // 첫 줄은 다섯 칸(12/4부터 앱 → DB 입구 :5432 → 주 DB)이라 칸을 좁힌다. 아래 두 줄은 그대로 둔다.
  const g0 = 0.3, rw0 = (CW - EW - 5 * g0) / 5, col0 = (k) => M + EW + g0 + k * (rw0 + g0);
  evt(M, ys[0], EW, h, "HTTP 요청");
  [["요청 나눔", "HAProxy :80"], ["웹 서버 ×2", "Nginx :80"], ["앱", "Flask · gunicorn"], ["DB 입구", "HAProxy :5432"], ["주 DB", "PostgreSQL"]].forEach(([t, s], k) => {
    node(col0(k), ys[0], rw0, h, t, s, { titlePt: 18, subPt: 13, lineW: k === 4 ? 3 : 1.25 });
    arrow(k === 0 ? M + EW : col0(k - 1) + rw0, ys[0] + h / 2, col0(k), ys[0] + h / 2);
  });
  txt("주 서버만 · /primary = 200", { x: col0(3), y: ys[0] + h + 0.05, w: 2 * rw0 + g0, h: 0.28, fontSize: 12, align: "center", color: C.accent3 });
  head(M, ys[1] - 0.45, CW, "요청 나눔(HAProxy :80)이 웹 서버의 /healthz를 점검 · 2초마다 · /healthz = 앱이 DB까지 닿는지 보는 주소");
  evt(M, ys[1], EW, h, "점검 실패", "2번 연속");
  node(col(0), ys[1], rw, h, "요청 나눔", "그 서버 빼기", { titlePt: 18, subPt: 14 });
  node(col(1), ys[1], rw, h, "남은 1대로", null, { titlePt: 18 });
  arrow(M + EW, ys[1] + h / 2, col(0), ys[1] + h / 2);
  arrow(col(0) + rw, ys[1] + h / 2, col(1), ys[1] + h / 2);
  evt(M, ys[2], EW, h, "점검 성공", "2번 연속");
  node(col(0), ys[2], rw, h, "요청 나눔", "다시 넣기", { titlePt: 18, subPt: 14 });
  node(col(1), ys[2], rw, h, "2대로", null, { titlePt: 18 });
  arrow(M + EW, ys[2] + h / 2, col(0), ys[2] + h / 2);
  arrow(col(0) + rw, ys[2] + h / 2, col(1), ys[2] + h / 2);
}

const tl9After = readJson("replication/20261204-060535-partition/patroni-after.json")[0].TL; // 9단계 마지막 실험 뒤 TL(32)
content("WAL의 일생",
  "WAL(Write-Ahead Log, 먼저 쓰는 기록)은 DB가 모든 변경을 데이터 파일보다 먼저 한 줄씩 적는 기록이다. 가계부에 거래를 먼저 적고 장부 정리는 나중에 하는 것과 같다. 장부 정리에 해당하는 것이 체크포인트(메모리의 변경을 데이터 파일에 확정하는 작업)다. "
  + "WAL은 파일 단위로 쌓인다. 파일이 가득 차거나, 설정한 주기(archive_timeout, 이 프로젝트는 10초)가 지나면 그 파일을 닫고 다음 파일로 넘어간다(전환). 닫힌 파일만 백업 저장소로 보낼 수 있다(보관, WAL-G wal-push). 10초는 전환을 강제하는 상한이다. "
  + "복구는 월말 잔고(전체 백업)에 그 뒤의 거래 내역(WAL)을 차례로 다시 적용하는 것이다. 원하는 시각에서 멈추면 그 시각의 상태가 된다(시점 복구, Point-In-Time Recovery, PITR). 예: 실수로 주문을 지우기 직전. "
  + "타임라인(TL, PostgreSQL의 용어)은 가계부가 갈라진 가지에 비유할 수 있다(가지라는 말은 이 장에서만 쓰고, 뒤로는 TL만 쓴다). 시점 복구를 하고 승격하면 DB는 그 시각부터 번호가 1 큰 새 TL에 기록을 이어 간다. 원래 TL의 그 뒤 기록은 저장소에 남아 있지만 새 TL과는 다른 길이다. 같은 백업에서 다시 복구할 때는 어느 TL을 따라갈지 정해야 한다(복구 흐름 i, 추가). "
  + `TL 번호는 이 DB가 복구·승격할 때마다 1씩 늘어서 실험을 거듭하면 커진다. 그래서 장마다 TL 숫자가 다르다. 가운데 작은 막대는 12/3 결과 파일의 TL이다: i(timeline-branch) 2 → 4, i 대조(timeline-branch-latest) 4 → 6, j(mid-restore-cut 7회) 6 → 15, k 때 이력 파일 0000000F.history = TL 15. 막대 아래 줄은 그 앞뒤다: 12/2에 DB를 새로 만들어 TL 1부터 다시 셌고, 12/4 9단계에서 Patroni가 기존 DB를 넘겨받으며 16(023804-switchover/patroni-before.json, 트러블슈팅 016), 9단계 실험을 마친 뒤 ${tl9After}(060535-partition/patroni-after.json)이 됐다. `
  + "오른쪽 아래: 사용자에게 '저장됨'이라고 응답한(커밋된) 주문도, 그 WAL이 아직 보관되기 전에 DB 디스크를 잃으면 사라진다. 그래서 보관 주기가 잃을 수 있는 데이터의 대략적인 상한이 된다(보내는 데 걸리는 시간이 더해진다). 대기 서버에 동시에 쓰는 동기 복제를 쓰면 0에 가깝게 줄일 수 있다. 12/4(9단계)부터 운영은 동기 복제 + 강등 허용이다(→ 9단계 구획, 쓰기 비용·고립 장). 단, 디스크 손실 실험(이 장의 상한)은 동기 복제 전의 DB 한 대에서 잰 값이다."
  + flowRef("i"));
{
  const y1 = Y0 + 0.05, h = 1.05, g = 0.38, ew = 2.0, nw = (CW - 2 * ew - 4 * g) / 3;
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
  const cy = y1 + h + 0.4, ch = 0.95;
  node(xs[1], cy, nw, ch, "체크포인트", "장부 정리는 나중에", { titlePt: 16, subPt: 13 });
  arrow(xs[1] + nw / 2, y1 + h, xs[1] + nw / 2, cy, "나중에", { labelW: 0.8 });
  // 타임라인: 시점 복구를 할 때마다 그 지점에서 새 가지(번호 +1)가 갈라진다
  const tx = xs[2], tl = 1.75, t0 = tx + tl, t1 = W - M - 0.1, ty1 = cy + 0.32, ty2 = cy + ch - 0.32, bxp = t0 + (t1 - t0) * 0.42;
  // 4회차 결정 4: "가지"는 여기서 비유로 한 번만 쓰고 그 뒤로는 TL만 쓴다.
  txt("타임라인(TL)", { x: tx, y: cy, w: tl - 0.1, h: 0.45, fontSize: 16, bold: true, valign: "middle", color: C.text1 });
  txt("= 가계부가 갈라진 가지", { x: tx, y: cy + 0.45, w: tl - 0.1, h: 0.5, fontSize: 12, valign: "middle", color: C.accent3 });
  arrow(t0, ty1, t1, ty1); txt("TL 1 · 원래 기록", { x: bxp + 0.35, y: ty1 - 0.32, w: t1 - bxp - 0.35, h: 0.28, fontSize: 12, bold: true, color: C.text1 });
  dotAt(bxp, ty1, 0.16, THEME.colors.lt1);
  elbow([[bxp, ty1], [bxp, ty2], [t1, ty2]]); txt("TL 2 · 승격 뒤 새 기록 (+1)", { x: bxp + 0.35, y: ty2 + 0.04, w: t1 - bxp - 0.35, h: 0.28, fontSize: 12, bold: true, color: C.text1 });
  txt("시점 복구", { x: t0, y: ty1 + 0.08, w: bxp - t0 - 0.12, h: 0.28, fontSize: 12, bold: true, align: "right", color: C.accent3 });
  // 실험을 거듭하면 TL 번호가 커진다(4회차 결정 4). 12/3 결과 파일의 TL: i 2 → 4, i 대조 4 → 6, j 6 → 15, k 때 15(0000000F.history)
  {
    const ry = cy + ch + 0.08, lx0 = tx + tl, lx1 = W - M - 0.1, sc = (lx1 - lx0) / 16, X = (v) => lx0 + v * sc;
    txt("TL · 실험마다 +1\n(12/3 결과 파일)", { x: tx, y: ry - 0.04, w: tl - 0.1, h: 0.46, fontSize: 12, bold: true, valign: "middle", color: C.accent3 });
    seg(lx0, ry + 0.34, lx1, ry + 0.34, { color: THEME.colors.accent4, width: 1 });
    [["i: 2→4", 2, 4, "right"], ["대조: 4→6", 4, 6, "left"], ["j: 6→15", 6, 15, "center"]].forEach(([t, a0, b0, al]) => {
      bar(X(a0) + 0.02, ry + 0.26, X(b0) - X(a0) - 0.04, 0.16, THEME.colors.lt2);
      const lx = al === "right" ? X(b0) - 0.03 - 0.9 : al === "left" ? X(a0) + 0.03 : X(a0), lw = al === "center" ? X(b0) - X(a0) : 0.9;
      txt(t, { x: lx, y: ry - 0.02, w: lw, h: 0.26, fontSize: 12, align: al, color: C.text1 });
    });
    dotAt(X(15.5), ry + 0.34, 0.14, THEME.colors.dk2);
    txt("k: 15", { x: X(15.5) - 0.6, y: ry - 0.02, w: 0.7, h: 0.26, fontSize: 12, align: "right", color: C.text1 });
    // 6회차: 막대 앞뒤를 잇는다(12/2 새로 만듦 1부터 … 9단계 넘겨받기 16 → 실험 뒤 32)
    txt(`12/2 DB 새로 만듦 (1부터) … k 15 → 9단계 넘겨받기 16 → 실험 뒤 ${tl9After}`, { x: tx, y: ry + 0.46, w: W - M - tx, h: 0.26, fontSize: 12, bold: true, color: C.text1 });
  }
  // 아래 왼쪽: 복구 = 잔고 + 내역
  const by = cy + ch + 1.2, bh = YB - by, pw = 5.7;
  head(M, by - 0.4, pw, "복구 = 잔고 + 내역");
  const bw = 1.65;
  node(M, by, bw, bh, "전체 백업", "월말 잔고", { titlePt: 16, subPt: 14 });
  txt("+", { x: M + bw, y: by, w: 0.35, h: bh, fontSize: 22, bold: true, align: "center", valign: "middle" });
  node(M + bw + 0.35, by, bw, bh, "WAL", "거래 내역서", { titlePt: 16, subPt: 14 });
  arrow(M + 2 * bw + 0.35, by + bh / 2, M + 2 * bw + 0.7, by + bh / 2);
  chip(M + 2 * bw + 0.7, by, pw - 2 * bw - 0.7, bh, "원하는 시각", "ok", { sub: "시점 복구 (PITR)", pt: 16, subPt: 13 });
  // 아래 오른쪽: 보관 전에 잃으면
  const rx = M + pw + 0.55, rw = W - M - rx, kw = (rw - 2 * 0.35) / 3;
  head(rx, by - 0.4, rw, "보관 전에 디스크를 잃으면", C.text1);
  const kh = (bh - 0.2) / 2;
  [["커밋 · 응답함", null], ["아직 보관 전", "ng"], ["디스크 손실", "ng"]].forEach(([t, k], i) => {
    chip(rx + i * (kw + 0.35), by, kw, kh, t, k, { pt: 15 });
    if (i < 2) arrow(rx + i * (kw + 0.35) + kw, by + kh / 2, rx + (i + 1) * (kw + 0.35), by + kh / 2);
  });
  chip(rx, by + kh + 0.2, rw, kh, "응답한 주문도 손실 · 상한 ≈ 보관 주기", "ng", { pt: 15 });
}

content("흐름 ③ 백업",
  "백업은 시각이나 데이터 변화가 이벤트다. WAL 파일이 닫히면(가득 차거나 10초, 앞 장) WAL-G wal-push로, DB 전체 백업은 일요일 02:00, 변경분(마지막 백업 뒤 바뀐 부분만)은 월~토 02:00에 WAL-G backup-push로 올리고 전체 백업은 2개만 보관한다. "
  + "12/4(9단계)에 바꾼 정책이다(ansible/group_vars/all/main.yml의 walg_full_schedule · walg_delta_schedule · walg_retain_full). 그 전에는 매일 전체 · 하루 세 번 변경분 · 전체 7개였는데, 데이터를 키우자 Ceph 3중 복제로 호스트 디스크를 넘을 것으로 보였다(docs/stages/09-replication-failover.md). 앞 장들의 측정은 옛 정책 때 값이다. "
  + "주 서버가 바뀌어도 백업 위치는 하나라 이력이 이어진다. "
  + "각 VM의 /etc(설정 파일)는 매일 03:00 Restic으로 올라간다. 모두 보내기 전에 암호화하고, ti-backup-1의 Ceph RGW(S3 입구, :8080)를 거쳐 저장 디스크(OSD) 3개에 3중 복제로 저장된다. "
  + "복구 검증이 백업 흐름에 있는 까닭: 백업을 꺼내 보는 것까지가 백업이라서다. 매일 04:30에 격리 VM을 새로 만들고, 호스트의 SSH 통로로 같은 저장소에서 최신 백업을 내려받아(아래로 내려가는 화살표, 데이터 방향) 복원한 뒤 운영 DB와 대조하고 VM을 지운다. "
  + "S3 계정은 용도 사이(DB 백업 walg ↔ 설정 파일 백업 restic)에서 나뉘어 서로의 버킷에 닿지 못한다. 그러나 VM 사이는 나뉘지 않는다. 모든 VM(12/4부터 7대, 대기 DB 포함)이 Restic 계정과 암호 하나를 함께 써서, 한 VM을 빼앗기면 다른 VM의 /etc 백업도 읽고 지울 수 있다(주황). "
  + "대신 비밀 파일(/etc/wal-g, /etc/restic, /etc/tiapp/env, /etc/shadow, SSH 호스트 키)은 스냅샷에서 뺀다(restic_excludes). 그래서 웹 VM을 빼앗겨도 DB 백업 키로는 번지지 않는다. "
  + "백업과 검증의 결과는 JSON으로 남아 관측으로 넘어간다(흐름 ④)."
  + flowRef("g", "h"));
{
  const h = 0.95, gy = 0.3, ys = [0, 1, 2, 3].map((i) => Y0 + 0.15 + i * (h + gy));
  const c1 = M + EW + 0.5, w1 = 2.75, c2 = c1 + w1 + 0.55, w2 = 2.55, c3 = c2 + w2 + 0.55, w3 = W - M - c3;
  [["WAL 파일 닫힘", "가득 참 · 10초", "WAL 보내기", "WAL-G wal-push"], ["02:00", "일요일 전체\n월~토 변경분", "DB 백업", "WAL-G\n전체 2개 보관 (12/4)"], ["03:00", null, "설정 파일 백업", "Restic · 각 VM /etc"]].forEach(([e, es, t, s], i) => {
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
  chip(c3, ys[2], w3, h, "Restic 계정 · 암호 1개", "ng", { sub: "VM 7대 공유 · 비밀 파일은 제외", pt: 15, subPt: 12 });
}

content("알림 한 건의 시간축",
  "지표는 시각마다 찍히는 숫자 하나다. 예를 들어 ti_pg_up은 DB가 살아 있으면 1, 죽으면 0이다. 알림은 이 숫자에 대한 규칙이다. "
  + "장애가 나도 알림은 바로 오지 않는다. 단계 번호(검은 원 1~8, 일어나는 차례라 4회차부터 검은 원)는 덱과 보고서의 모든 알림 그림이 같다. 1 지표 갱신: 장애가 다음 갱신 때 값에 반영된다. 2 수집: 지표 저장소가 15초마다 가져간다. 3 평가: 규칙 평가기가 15초마다 규칙을 확인한다. "
  + "4 질의 지연: 평가기가 지금이 아니라 몇 초 전 시각의 데이터를 읽는다(늦게 도착한 값을 기다리려는 설정). 5 for 대기(pending): 조건이 참이 되면 규칙마다 정한 시간(for)만큼 계속 참인지 기다린다. 잠깐 튄 값에 울리지 않게 하려는 것이다. "
  + "6 발생(firing): 그 시간을 넘기면 알림이 발생한다. 이 시각이 startsAt이다. 7 묶음 대기(group_wait): Alertmanager가 같은 무리의 알림을 모으려고 잠시 기다린다. 8 통지: 이 프로젝트는 파일에 기록한다. "
  + "상자 안의 '지금 Y / 기준선 X' 두 줄은 5단계 알림 개선 전(기준선)과 지금의 설정값이다: 질의 지연 30초 → 5초, 묶음 대기 10초 → 20초(observability/baseline/alertmanager.yml, observability/alertmanager.yml). "
  + `가운데 막대는 기준선 훈련의 앱 정지 한 건(for 30초 규칙)이다. 장애 ${alertTl.startsAt}초 뒤에 startsAt이 찍혔고 통지는 ${alertTl.notified}초에 도착했다. 규칙만 보면 30초지만 실제로는 세 배가 넘었다. `
  + "앞 구간에는 1·2·3·5가, 뒤 구간에는 4 질의 지연 30초와 7 묶음 대기 10초가 들어 있다. 6 발생 시각은 Alertmanager 기록의 startsAt 값이다. 질의 지연이 발생 시각 뒤에 드러나는 것은(화면의 주황 꼬리표 '추정') startsAt이 질의가 가리킨 과거 시각으로 찍히기 때문으로 보인다(통지 기록에서 도출, 보고서 부록 E.2). 확인하지 못한 것은 vmalert가 startsAt을 질의한 과거 시각으로 찍는지다(소스를 읽지 않았다). 구간 안의 번호는 들어 있는 요소이고 길이의 내역이 아니다. "
  + "왼쪽 아래 상자는 억제다. 억제는 원인 알림(예: DB 정지)이 울리는 동안 그 결과인 증상 알림(예: 오류율 상승)을 보내지 않는 것이다. 불이 났다는 경보가 울리는 동안 연기 감지 경보는 따로 울리지 않게 묶어 두는 것과 같다.");
{
  const y1 = Y0 + 0.05, h = 1.3, g = 0.18, n = 8, bw = (CW - g * (n - 1)) / n;
  // 단계 번호는 차례라 검은 원으로 쓴다(4회차 결정 1). 번호 값(1~8)은 보고서 알림 그림과 같다.
  const steps = [["지표 갱신", "장애가 값에"], ["수집", "15초마다"], ["평가", "15초마다"], ["질의 지연", "지금 5초\n기준선 30초"],
                 ["for 대기", "규칙마다 정한 시간"], ["발생", "알림이 생김"], ["묶음 대기", "지금 20초\n기준선 10초"], ["통지", "파일 기록"]];
  steps.forEach(([t, sub], i) => {
    const x = M + i * (bw + g);
    node(x, y1, bw, h, t, sub, { titlePt: 14, subPt: 12 });
    orderBadge(x + 0.2, y1 + 0.2, i + 1);
    if (i < n - 1) arrow(x + bw, y1 + h / 2, x + bw + g, y1 + h / 2);
  });
  // 글 사이에 검은 원 번호를 끼워 넣는 이름표(가운데 정렬)
  const tw12 = (t, pt = 13) => [...t].reduce((a, ch) => a + chW(ch), 0) * em(pt) / 0.95;
  const badgeLine = (cx, y, parts, pt = 13) => { // parts: [번호 또는 글]
    const ws = parts.map((p) => (typeof p === "number" ? 0.36 : tw12(p, pt) + 0.04)), tot = ws.reduce((a, b) => a + b, 0);
    let x = cx - tot / 2;
    parts.forEach((p, k) => {
      if (typeof p === "number") orderBadge(x + 0.17, y + 0.2, p);
      else txt(p, { x, y, w: ws[k], h: 0.4, fontSize: pt, bold: true, align: "center", valign: "middle", color: C.text1 });
      x += ws[k];
    });
  };
  // 기준선 훈련 한 건의 시간축
  const ty = y1 + h + 0.5, ax0 = M + 2.6, ax1 = W - M - 0.3, sc = (ax1 - ax0) / 110, X = (v) => ax0 + v * sc, by = ty + 0.35;
  txt("기준선 · 앱 정지 1건", { x: M, y: by - 0.05, w: 2.4, h: 0.5, fontSize: 15, bold: true, valign: "middle", color: C.text1 });
  bar(X(0), by, X(alertTl.startsAt) - X(0), 0.4, THEME.colors.lt2);
  bar(X(alertTl.startsAt), by, X(alertTl.notified) - X(alertTl.startsAt), 0.4, THEME.colors.lt2);
  badgeLine((X(30) + X(alertTl.startsAt)) / 2, by, [1, 2, 3, 5]);
  badgeLine((X(alertTl.startsAt) + X(alertTl.notified)) / 2, by, [4, "질의 지연 30 +", 7, "묶음 10"]);
  // 4가 뒤 구간에 있다는 것은 추정이다. 무엇을 확인하지 못했는지 한 줄로 적는다.
  txt("4가 이 구간 = 추정 · 확인 못 함: startsAt이\n질의한 과거 시각으로 찍히는지 (vmalert 소스)", { x: X(alertTl.startsAt) - 0.3, y: by - 0.5, w: X(alertTl.notified) - X(alertTl.startsAt) + 0.6, h: 0.46, fontSize: 12, bold: true, align: "center", color: C.accent1 });
  const ay = by + 0.6;
  arrow(X(0), ay, ax1, ay); txt("초", { x: ax1 - 0.3, y: ay + 0.05, w: 0.3, h: 0.28, fontSize: 12, color: C.accent3 });
  seg(X(30), by - 0.17, X(30), by, { color: THEME.colors.accent3, width: 1.5 });
  seg(X(30), ay - 0.12, X(30), ay + 0.12, { color: THEME.colors.accent3, width: 2 });
  txt("규칙만 보면 30초", { x: X(30) - 1.2, y: by - 0.45, w: 2.4, h: 0.28, fontSize: 12, bold: true, align: "center", color: C.accent3 });
  [[0, "장애 0", 0], [alertTl.startsAt, `발생 ${alertTl.startsAt}`, 6], [alertTl.notified, `통지 ${alertTl.notified}`, 8]].forEach(([v, t, k]) => {
    dotAt(X(v), ay, 0.14, THEME.colors.dk2);
    if (k) badgeLine(X(v), ay + 0.06, [k, t]);
    else txt(t, { x: X(v) - 1.1, y: ay + 0.1, w: 2.2, h: 0.3, fontSize: 13, bold: true, align: "center", color: C.text1 });
  });
  // 억제
  const ry = ay + 0.6, rh = YB - ry, cw = 2.0, ig = 1.6;
  chip(M, ry, 3.3, rh, "지표 = 시각마다 숫자", null, { sub: "ti_pg_up: 1 살아 있음 · 0 죽음", pt: 15, subPt: 13 });
  const ix = M + 3.7;
  chip(ix, ry, cw, rh, "원인 알림", null, { sub: "DB 정지 · 보냄", pt: 15, subPt: 13 });
  chip(ix + cw + ig, ry, cw, rh, "증상 알림", null, { sub: "오류율 상승 · 안 보냄", pt: 15, subPt: 13 });
  // 억제는 데이터가 가는 길이 아니라 규칙이다. 화살표 대신 회색 꼬리표로 쓴다(3회차).
  txt("억제\n원인이 울리면\n증상은 안 보냄", { x: ix + cw + 0.05, y: ry, w: ig - 0.1, h: rh, fontSize: 13, bold: true, align: "center", valign: "middle", color: C.accent3 });
  const ax = ix + 2 * cw + ig + 0.3;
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
function stackLanes(lanes, y0 = Y0) {
  const gap = 0.3, lh = (YB - y0 - gap * (lanes.length - 1)) / lanes.length, lw = 1.9, ng = 0.22;
  const maxN = Math.max(...lanes.map((l) => l[1].length)), nw = (CW - lw - 0.3 - (maxN - 1) * ng) / maxN;
  lanes.forEach(([name, tools], i) => {
    const y = y0 + i * (lh + gap);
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
  + "WAL-G는 전체 백업(일요일, 12/4부터), 변경분 백업(월~토), WAL(10초 주기)을 압축·암호화해 S3로 보낸다. Restic은 각 VM의 /etc를 조각 단위로 중복 없이 암호화해 매일 백업한다. Ceph(MicroCeph)는 OSD(저장 디스크 하나를 맡는 프로세스) 3개에 같은 데이터를 3벌 둔다. "
  + "Ceph RGW는 Ceph 위의 S3 호환 게이트웨이다. S3는 파일을 '버킷'에 넣고 꺼내는, 사실상 표준인 저장 방식이다. S3 계정은 용도별로 나뉘어 서로의 버킷에 접근할 수 없다. "
  + "자동 전환(12/4, 9단계): Patroni는 DB 서버마다 붙는 관리자로, 누가 주 서버인지를 etcd에 '임대'로 적고 10초마다 연장한다. etcd는 그 임대를 적어 두는 작은 저장소(열쇠 장부)이고 3대(DB 두 대와 관측 서버) 중 2대가 같다고 해야 값이 바뀐다(과반수). 비유와 순서는 9단계 구획 첫 장.");
stackLanes([
  ["기반", [["가상화", "KVM · QEMU"], ["VM · 망 관리", "libvirt"], ["VM 만들기", "Terraform"], ["첫 부팅 설정", "cloud-init"], ["서버 안 구성", "Ansible"]]],
  ["서비스", [["부하 분산", "HAProxy"], ["웹 앞문", "Nginx"], ["주문 API", "Flask + Gunicorn"], ["주문 DB", "PostgreSQL 16"]]],
  ["데이터 보호", [["DB 백업 · 시점 복구", "WAL-G"], ["설정 파일 백업", "Restic"], ["S3 입구", "Ceph RGW"], ["저장 디스크 × 3", "Ceph OSD"]]],
  ["자동 전환", [["주 서버 정하기", "Patroni"], ["임대 장부", "etcd ×3"]]],
]);

content("기술 스택 ② 관측 · 보안 · 운영",
  "상자 위 줄은 하는 일, 아래 줄은 제품이다. node exporter는 서버의 CPU, 메모리, 디스크 지표와 백업 결과 파일에 적힌 값을 내보낸다. VictoriaMetrics는 지표(시간에 따라 변하는 숫자)를 모으는 데이터베이스로 Prometheus와 같은 형식을 쓰며, 15초마다 VM 7대(12/4부터, 그 전 6대)의 지표를 가져와 30일 둔다. "
  + "vmalert는 알림 규칙 17개를 주기적으로 평가한다. Alertmanager는 알림을 묶어 수신처로 보내고, 원인 알림(고장 난 것 자체, 예: DB 정지)이 울리는 동안 그 결과인 증상 알림(예: 오류율 상승)은 보내지 않는다. 화면의 '억제 규칙 3개'는 observability/alertmanager.yml의 inhibit_rules 항목 3개다. 통지는 파일 수신기에 기록되고 사람에게 가지 않는다. "
  + "Fluent Bit은 각 서버의 로그를 읽어 보내는 수집기, OpenSearch는 로그를 검색할 수 있게 정리해 두는 저장소다(시스템, 감사, Nginx, PostgreSQL 로그 14일). Grafana는 지표와 로그를 화면으로 보여 주며 대시보드 2개(observability/dashboards/의 ti-overview, ti-logs)를 코드로 만들어 배포한다. "
  + "auditd는 권한 명령 실행과 백업 키 파일 접근을 기록하는 커널 감사 기록이다. ufw는 서버마다 필요한 포트만 연다. Lynis는 보안 설정을 점검해 점수를 낸다(하드닝 전후 비교용, CIS 준수율이 아니다). "
  + "AppArmor는 프로그램마다 열 수 있는 파일을 제한한다. VM을 실행하는 QEMU가 열 수 있는 파일을 제한하며 트러블슈팅 001의 주인공이다. 이 프로젝트의 디스크 폴더는 통째로 허용했으므로 그 폴더 안에서 VM끼리의 디스크 격리는 없다. "
  + "systemd 타이머가 백업, 복구 검증(04:30), 드리프트 점검(05:30)을 정해진 시각에 돌린다. 야간 타이머가 예정 시각에 스스로 도는 것은 12/3에 확인했다. make는 여러 명령을 이름 하나로 묶는다(make up 한 줄로 Terraform, Ansible, 동작 확인).");
// 억제 규칙 한 줄 풀이(4회차): 제목 아래 회색 줄
const stack2Y = lead("억제 규칙 = 원인 알림(예: DB 정지)이 울리는 동안 그 결과인 증상 알림(예: 오류율 상승)은 보내지 않는 규칙 (alertmanager.yml inhibit_rules 3개)");
stackLanes([
  ["지표 · 알림", [["지표 내보내기", "node exporter"], ["지표 저장 · 30일", "VictoriaMetrics"], ["규칙 평가 · 17개", "vmalert"], ["묶기 · 억제 규칙 3개", "Alertmanager"]]],
  ["로그 · 화면", [["로그 수집", "Fluent Bit"], ["로그 저장 · 14일", "OpenSearch"], ["화면 · 대시보드 2개", "Grafana"]]],
  ["보안", [["감사 기록", "auditd"], ["방화벽", "ufw"], ["보안 점수", "Lynis"], ["프로그램별 파일 제한", "AppArmor"]]],
  ["운영", [["예약 실행", "systemd 타이머"], ["명령 묶음", "make"]]],
], stack2Y);

content("도구별 해 본 것 · 안 해 본 것",
  "공고의 이력서 안내는 도구 나열보다 각 도구로 무엇을 해결했고 어느 수준까지 다뤘는지를 쓰라고 한다. 왼쪽 청록은 이 환경에서 실제로 해 본 것이고 근거는 docs/paper.md의 각 장과 docs/troubleshooting/에 있다. 오른쪽 주황은 해 보지 않은 것이다. "
  + "KVM·libvirt: VM 7대(12/4에 대기 DB 추가), 네트워크 2개, 풀 1개를 코드로 정의했고, VM이 뜨지 않는 원인을 AppArmor 프로필까지 내려가 찾았다. 여러 호스트, VM을 켠 채 옮기기(라이브 마이그레이션), 물리 서버 하드웨어는 해 보지 않았다. "
  + "Terraform·Ansible: 빈 상태에서 전체 재생성 약 10분, 멱등성 검사와 드리프트 점검, 빠진 규칙 적재를 찾아 상태 조회로 바꿈. 수십 대 이상 규모와 여러 사람이 함께 쓰는 구성은 해 보지 않았다. "
  + "PostgreSQL·WAL-G: 전체·변경분 백업, WAL 전송, 시점 복구. 디스크 손실과 삭제 사고를 내서 손실과 복구 시간을 측정. 12/4(9단계)에 대기 서버 복제와 자동 전환(Patroni·etcd), 5GB(2,600만 행)까지의 백업·복구 시간도 해 봤다. 다른 건물 사이 복제는 지연을 흉내만 냈고(netem), 20GB 이상은 디스크 때문에 멈췄다. "
  + "Ceph: VM 한 대에 OSD 3개와 S3 게이트웨이. OSD 1개를 내린 상태에서 백업과 복구 검증 통과. 여러 노드, 블록 저장소, 실제 디스크 고장은 해 보지 않았다. "
  + `관측·알림: 규칙 17개, 억제 규칙 3개. 7종은 장애를 내서 확인(각 1회), 7개는 울려 본 적 없음. 통지 ${alerts.totalBefore}건 → ${alerts.totalAfter}건. 사람에게 가는 통지와 대시보드 화면 검수는 하지 않았다. HAProxy: 서버를 비우고 되돌리는 롤링 패치를 실제 보안 패치에 적용. 로드밸런서 자체의 이중화는 없다.`);
{
  const rows6 = [
    ["KVM · libvirt", ["VM 7 · 망 2 · 풀 1", "AppArmor 원인 추적"], ["다중 호스트", "라이브 마이그레이션"]],
    ["Terraform · Ansible", ["재생성 약 10분", "멱등성 · 드리프트"], ["대규모", "협업 구성"]],
    ["PostgreSQL · WAL-G", ["시점 복구 · 손실 측정", "대기 서버 복제 · 전환", "5GB 복구"], ["다른 건물 복제", "20GB 이상"]],
    ["Ceph", ["OSD 3 + RGW", "OSD 정지 시험"], ["다중 노드", "실제 디스크 고장"]],
    ["관측 · 알림", ["규칙 17개 · 억제 규칙 3개", `통지 ${alerts.totalBefore} → ${alerts.totalAfter}`], ["사람에게 통지", "화면 검수"]],
    ["HAProxy", ["비우기 · 롤링 패치"], ["LB 이중화"]],
  ];
  const tw = 2.6, okx = M + tw + 0.3, okw = 5.2, ngx = okx + okw + 0.4, ngw = W - M - ngx, g = 0.12, cg = 0.15;
  head(okx, Y0, okw, "해 봄", C.accent2); head(ngx, Y0, ngw, "안 해 봄", C.text1);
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

content("측정값 아홉",
  "수치의 출처는 docs/paper.md 부록 C에 있다. 12/2 교차 검토(AI 검토 세션 4개)에서 원자료로 다시 계산해 일치를 확인했다. 실습 규모(초당 5~20건, 복제 실험은 20건)에서 조건당 1~6회 잰 값이라 분포가 아니라 범위로 읽어야 한다. 타일 위의 질문이 각 숫자가 답하는 것이다. 청록 타일은 미리 정한 기준(전부 통과, 설정 주기 안, 기대 알림 전부, 실패 0)을 통과한 값이고, 회색 타일은 기준 없이 전후를 비교하거나 놓친 것이 있는 값이다. "
  + `① 백업으로 정말 복구되는가: 최신 백업을 격리 VM에 복원해 대조, 정상 실행 ${restore.n}회 모두 통과(${RESTORE_CUTOFF_LABEL} 실행까지, run_id ${RESTORE_CUTOFF} 이하. 보고서와 같은 집합), 쓰기 가능까지 ${restore.min}~${restore.max}초. `
  + `② 디스크를 잃으면 얼마나 잃는가: WAL 보관 주기 10초에서 ${chaos.s10.length}회 잰 측정 RPO(잃은 데이터의 시간 폭). 기준은 설정 주기 10초이고 모두 그 안이다. `
  + `③ 장애를 알아채는가: 직접 정한 장애 5종(각 1회)의 기대 알림 ${alerts.expected}건(7종)이 모두 도착. 분모 ${alerts.expected}는 시나리오마다 기대한 알림 수의 합이다. 그 밖의 장애(DB 서버 자체의 정지)에서 누락이 하나 발견돼 고쳤다. ④ 알림이 과하지 않은가: 같은 장애에서 나간 통지 수, 원인 알림 누락 ${alerts.missed}건. `
  + "⑤ 설정이 몰래 바뀌면 아는가: 손으로 바꾼 설정 중 점검이 잡은 것. 코드에 없는 것이 새로 생긴 1건은 못 봄. ⑥ 패치할 때 서비스가 끊기는가: 웹 서버를 미리 비우고 실제 보안 패치를 올렸을 때 실패한 요청(1회). "
  + `⑦ 복구가 실패할 때 안전하게 멈추는가(추가 j, 12/3): 복원 도중 저장소를 끊은 자동 실행 중 고친 뒤 3회에서 반쪽 데이터로 승격한 횟수 0(고치기 전 3회 중 1회는 반쪽 승격). 같은 조건(차단 20초 뒤 SIGTERM)에서 고친 뒤 PostgreSQL이 차단 ${X.cut.afterKill.attempt1.seconds_cut_to_postmaster_gone}초에 내려가 복구를 멈췄다(실행 ${X.cut.afterKill.id}). `
  + "⑧ 키를 바꾼 뒤에도 복원되는가(추가 k, 12/3): 키 교체 뒤 옛 키 목록을 넣고 격리 VM에 복원해 쓰기 가능까지 9.6초, 주문 9,109건이 기준과 일치(key-rotation/20261203-053105-recheck의 r1, 1회). 보고서 5.12절. ⑦⑧은 각 1~3회라 범위가 아니라 한 번의 값이다. "
  + `⑨ 주 서버가 고립돼도 응답한 주문을 잃지 않는가(9단계, 12/4): 주 서버를 대기 서버·etcd에서만 끊은 실험에서 비동기 복제는 응답받은 주문 ${f9.partA.lost}건을 잃었고, 운영을 동기 복제 + 강등 허용으로 바꾼 뒤 같은 실험에서 ${f9.partS.lost}건이었다(각 1회, replication/20261204-052428-partition → 060535-partition). 대가로 같은 고립에서 쓰기 중단(첫 실패 → 다시 성공)은 ${f1(f9.partA.write_outage_seconds)} → ${f1(f9.partS.write_outage_seconds)}초로 길어졌다. 기준을 미리 정한 값이 아니라 전후 비교라 회색이다. 자세한 것은 9단계 구획.`);
{
  const tiles = [
    ["① 복구되는가", `${restore.n} / ${restore.n}`, "회", `~${RESTORE_CUTOFF_LABEL} · ${restore.min}~${restore.max}초에 복원`, "ok"],
    ["② 얼마나 잃는가 · RPO", range(rpo(chaos.s10)), "초", `10초 주기 ${chaos.s10.length}회 · 주기 안`, "ok"],
    ["③ 알아채는가", `${alerts.expected} / ${alerts.expected}`, "건", "기대 알림 · 장애 5종", "ok"],
    ["④ 알림이 과하지 않은가", `${alerts.totalBefore} → ${alerts.totalAfter}`, "건", `통지 수 · 원인 누락 ${alerts.missed}`, null],
    ["⑤ 바뀐 설정을 아는가", `${drift.hostsFound} / ${drift.injected}`, "건", `분모 = 손으로 바꾼 설정 ${drift.injected}곳`, null],
    ["⑥ 패치 중 끊기는가", `${realRolling.failed} / ${num(realRolling.total)}`, "건", "실제 보안 패치 · 1회", "ok"],
    ["⑦ 끊긴 복구가 멈추는가 · j", `0 / ${[X.cut.afterHold, X.cut.afterKill, X.cut.fetchAfter].length}`, "회", `고친 뒤 반쪽 승격 · ${X.cut.afterKill.attempt1.seconds_cut_to_postmaster_gone}초에 멈춤`, "ok"],
    ["⑧ 키 교체 뒤 복원 · k", `${X.keyCases.find((c) => c.case.startsWith("r1")).restore_seconds}`, "초", `옛 키 목록 · ${num(X.keyCases.find((c) => c.case.startsWith("r1")).restored.total_rows)}건 일치`, "ok"],
    ["⑨ 고립돼도 안 잃는가 · 9단계", `${f9.partA.lost} → ${f9.partS.lost}`, "건", `같은 고립 · 각 1회 · 비동기 → 동기\n대가: 고립 때 중단 ${f1(f9.partA.write_outage_seconds)} → ${f1(f9.partS.write_outage_seconds)}초`, null],
  ];
  if ([X.cut.afterHold, X.cut.afterKill, X.cut.fetchAfter].some((r) => r.attempt1.became_writable_after_cut)) throw new Error("j 고친 뒤 실행에 반쪽 승격이 있다");
  // 타일 색의 뜻: 청록 = 정한 기준을 통과한 값, 회색 = 기준 없이 비교·참고하는 값
  const ky = Y0 - 0.12;
  bar(M, ky + 0.07, 0.4, 0.2, C.accent6, null); txt("기준 통과", { x: M + 0.5, y: ky, w: 1.4, h: 0.34, fontSize: 13, bold: true, valign: "middle", color: C.text1 });
  bar(M + 2.0, ky + 0.07, 0.4, 0.2, C.background2, null); txt("비교 · 참고 값 (기준 없음)", { x: M + 2.5, y: ky, w: 3.4, h: 0.34, fontSize: 13, bold: true, valign: "middle", color: C.text1 });
  const ty0 = ky + 0.45, cw = (CW - 0.5) / 3, ch = (YB - ty0 - 0.4) / 3;
  tiles.forEach(([l, v, u, s, k], i) => stat(M + (i % 3) * (cw + 0.25), ty0 + Math.floor(i / 3) * (ch + 0.2), cw, ch, l, v, u, s, k));
}

// ══ 2-1. 복구 흐름 ════════════════════════════════════════════════════
// 시나리오마다 구성 요소가 무엇을 누구에게 넘겨 복구가 이뤄지는지 스윔레인으로 그린다(2026-12-03 사용자 지적: 측정값만 있고 흐름이 없다).
// 근거 정리: docs/paper.md 4.10절, 보고서 그림 docs/figures/paper_parts/part_z.py(cz-*). 시각은 모두 UTC(KST = UTC + 9).
// 3회차 약속: 복구 단계에는 번호를 붙이지 않는다(칸 머리는 STEP_WORDS의 낱말). 검은 원 숫자는 일어난 차례만 뜻한다.
// 시나리오 이름은 흐름 글자 a~k 하나로 쓴다(처음 a~g, 추가 h·i·j·k). 작업 이름(시나리오 A~D)은 대응표 장에만 둔다.
// 모든 시나리오를 swim() 하나로 그린다. 가로줄 순서, 범례가 모든 장에서 같다.
//   칸: [id, 줄, 열, 이름표, 색(null | "ok" | "ng" | "un"), { db: 굵은 테두리(DB 데이터), dash: 점선 테두리(필요할 때만), n: false(차례 번호 없음),
//         span: 열 수, xo · w: 열 안에서 칸의 시작 · 폭 비율(세로 화살표나 이름표가 옆을 지나가게 할 때), pt: 글자 크기 }]
//       "un" = 주황 글씨 상자(재지 않음 · 이 실행에 없음). 차례 번호를 달지 않고 화살표도 잇지 않는다.
//   화살표: [시작 칸, 끝 칸, { label: 이름표, conn: 연결을 거는 쪽, blocked: 막힌 길, ax: 세로 화살표의 가로 위치 비율,
//            via: "src", under: 운영 줄 아래로 돌아가는 길(스크립트 → 플레이북처럼 같은 줄에서 사이 칸을 건너뛸 때) }]
//   오른쪽 여백(side): 다른 실행의 값(† 참고 상자, kind "ref")과 이 실행에 없는 것(kind "un"). 흐름 화살표를 잇지 않는다.
const LANES = ["사용자", "로드밸런서", "웹", "DB", "백업 도구", "백업 저장소", "관측 · 알림", "운영\n스크립트·사람"];
const SW = { lw: 1.25, hy: 2.0, hh: 0.3, ly: 2.33, ty: 5.78, gc: 0.18, ch: 0.32, opx: 0.12, ky1: 6.32, ky2: 6.56 }; // 4회차: 미니 지도에 차례 숫자 줄을 넣어 아래로 내렸다
SW.cx0 = M + SW.lw + 0.1; SW.p = (SW.ty - 0.04 - SW.opx - SW.ly) / LANES.length;
// 차례 번호: 진회색 원 안의 숫자(14pt)
function orderBadge(cx, cy, n, fill) {
  const d = 0.3;
  cur.addShape(pres.ShapeType.ellipse, { x: cx - d / 2, y: cy - d / 2, w: d, h: d, fill: { color: fill || THEME.colors.dk2 }, line: { type: "none" }, objectName: `order-${++seq}` });
  cur.addText(String(n), { isTextBox: true, x: cx - d / 2 - 0.05, y: cy - d / 2, w: d + 0.1, h: d, margin: 0, align: "center", valign: "middle", fontSize: 14, bold: true, color: C.background1, objectName: `order-text-${seq}` });
}
// 오른쪽 위 범례: 칸 색과 차례 번호. order: false면 차례 번호를 뺀다(차례가 없는 장).
const FLOW_LEGEND_W = 2.9;
function flowLegend(order = true) {
  const x0 = W - M - FLOW_LEGEND_W, h = 0.32, y1 = 0.3, y2 = 0.68;
  chip(x0, y1, 0.8, h, "해결", "ok", { pt: 13 });
  chip(x0 + 0.9, y1, FLOW_LEGEND_W - 0.9, h, "문제 · 장애", "ng", { pt: 13 });
  node(x0, y2, 1.3, h, "DB 데이터", null, { titlePt: 13, lineW: 3 });
  if (order) {
    orderBadge(x0 + 1.6, y2 + h / 2, 1);
    txt("일어난 차례", { x: x0 + 1.8, y: y2, w: FLOW_LEGEND_W - 1.8, h, fontSize: 13, bold: true, valign: "middle", color: C.text1 });
  } else unBox(x0 + 1.4, y2, FLOW_LEGEND_W - 1.4, h, "재지 않음", 13);
}
// 제목 아래 "이 시나리오의 차례" 미니 지도(4회차 결정 1). steps는 지난 차례대로 쓴 단계 낱말 목록이다(같은 낱말이 두 번 나올 수 있다).
// 지난 칸은 진회색으로 칠하고 칸 아래에 원 없는 작은 회색 숫자(지난 차례)를 단다. 칸 사이 화살표가 차례를 잇는다:
// 바로 옆 칸은 틈에, 건너뛰면 위로, 거꾸로 가면 아래로 돌아간다(보고서 part_z.py Swim._map과 같은 방식). 재지 않은 칸은 주황 글씨.
const MAP = { y: 1.44, h: 0.24, lw: 1.6, ww: 0.5, g: 0.16 };
function miniMap(steps, unmeasured, gloss) {
  const { y, h, lw, ww, g } = MAP;
  txt("이 시나리오의\n차례", { x: M, y: y - 0.06, w: lw - 0.1, h: 0.46, fontSize: 12, bold: true, valign: "middle", color: C.accent3 });
  const order = steps.split(" ").filter(Boolean), un = new Set((unmeasured || "").split(" ").filter(Boolean));
  [...order, ...un].forEach((t) => { if (!STEP_WORDS.includes(t)) throw new Error(`단계 낱말이 아니다: ${t}`); });
  const visits = {};
  order.forEach((t, k) => (visits[t] = visits[t] || []).push(k + 1));
  const bx = (t) => M + lw + STEP_WORDS.indexOf(t) * (ww + g);
  STEP_WORDS.forEach((t) => {
    const x = bx(t);
    if (visits[t]) {
      box(x, y, ww, h, C.text2);
      txt(t, { x, y, w: ww, h, fontSize: 12, bold: true, align: "center", valign: "middle", color: C.background1 });
      txt(visits[t].join("·"), { x: x - 0.05, y: y + h, w: ww + 0.1, h: 0.19, fontSize: 12, align: "center", valign: "top", color: C.accent3 });
    } else if (un.has(t)) unBox(x, y, ww, h, t, 12);
    else {
      box(x, y, ww, h, C.background1, { line: "E5E7EB", lineW: 0.75 });
      txt(t, { x, y, w: ww, h, fontSize: 12, align: "center", valign: "middle", color: C.accent4 });
    }
  });
  const above = [], below = [], st = { width: 1 };
  for (let k = 0; k < order.length - 1; k++) {
    const a = STEP_WORDS.indexOf(order[k]), b = STEP_WORDS.indexOf(order[k + 1]), xa = bx(order[k]), xb = bx(order[k + 1]);
    if (b === a) continue;
    if (b === a + 1) arrow(xa + ww, y + h / 2, xb, y + h / 2, null, st);
    else if (b > a) {
      const lvl = above.filter(([p, q]) => p < b && a < q).length; above.push([a, b]);
      const yy = y - 0.08 - lvl * 0.04;
      elbow([[xa + ww * 0.7, y], [xa + ww * 0.7, yy], [xb + ww * 0.3, yy], [xb + ww * 0.3, y]], st);
    } else {
      const lvl = below.filter(([p, q]) => p < a && b < q).length; below.push([b, a]);
      const yy = y + h + 0.24 + lvl * 0.05;
      elbow([[xa + ww * 0.12, y + h], [xa + ww * 0.12, yy], [xb + ww * 0.88, yy], [xb + ww * 0.88, y + h]], st);
    }
  }
  if (gloss) {
    const gx = M + lw + 9 * ww + 8 * g + 0.15;
    txt(gloss, { x: gx, y: y - 0.08, w: W - M - gx, h: 0.5, fontSize: 12, valign: "middle", color: C.accent3 });
  }
}
// 아래 범례 두 줄: 선 세 가지, 값의 출처 세 가지
function flowKeys() {
  const kx = M + SW.lw + 0.1, h = 0.24;
  const lab = (t, x, y, w) => txt(t, { x, y, w, h, fontSize: 12, valign: "middle", color: C.text1 });
  txt("선", { x: M, y: SW.ky1, w: SW.lw, h, fontSize: 12, bold: true, align: "center", valign: "middle", color: C.accent3 });
  let x = kx;
  arrow(x, SW.ky1 + h / 2, x + 0.45, SW.ky1 + h / 2); lab("데이터 · 요청 · 결과", x + 0.52, SW.ky1, 1.75); x += 2.4;
  arrow(x, SW.ky1 + h / 2, x + 0.45, SW.ky1 + h / 2, null, { conn: true }); lab("연결을 거는 쪽", x + 0.52, SW.ky1, 1.3); x += 2.0;
  seg(x, SW.ky1 + h / 2, x + 0.3, SW.ky1 + h / 2, { dash: true, color: THEME.colors.accent1 });
  txt("✕", { x: x + 0.3, y: SW.ky1, w: 0.2, h, fontSize: 13, bold: true, align: "center", valign: "middle", color: C.accent1 }); lab("막힌 길", x + 0.55, SW.ky1, 0.8); x += 1.5;
  lab("화살표 위 동사 = 조작 · 명령 · 시각 UTC = KST − 9시간", x, SW.ky1, W - M - x);
  txt("값", { x: M, y: SW.ky2, w: SW.lw, h, fontSize: 12, bold: true, align: "center", valign: "middle", color: C.accent3 });
  x = kx;
  const sample = (line, mark, color) => {
    box(x, SW.ky2 + 0.02, 0.4, h - 0.04, C.background1, { line, lineW: 1 });
    if (mark) txt(mark, { x, y: SW.ky2, w: 0.4, h, fontSize: 12, bold: true, align: "center", valign: "middle", color });
    x += 0.47;
  };
  const say = (t, color) => { const w = [...t].reduce((a, ch) => a + chW(ch), 0) * em(12) / 0.95 + 0.05; txt(t, { x, y: SW.ky2, w, h, fontSize: 12, valign: "middle", color: color || C.text1 }); x += w + 0.25; };
  sample(THEME.colors.dk2); say("보통 = 이 실행에서 잰 값");
  sample(THEME.colors.accent4, "†", C.accent3); say("회색 † 참고 = 다른 실행의 값");
  sample(THEME.colors.accent4, "!", C.accent1); say("주황 글씨 = 재지 않음 · 이 실행에 없음", C.accent1);
  if (x - 0.25 > W - M + 0.02) fail(`흐름 범례 줄이 넘친다: ${(x - 0.25).toFixed(2)}`);
}
// 노트의 ⟦n:칸⟧, ⟦n:칸1~칸2⟧를 그 장의 차례 번호로 바꾼다. 차례 번호가 없는 칸(평상시 열 등)만 가리키면 지운다.
function resolveOrder(notes, nums, all) {
  return notes.replace(/⟦n:([a-z0-9]+)(?:~([a-z0-9]+))?⟧ ?/g, (_, a, b) => {
    [a, b].forEach((k) => { if (k && !all[k]) throw new Error(`노트의 차례 칸이 없다: ${k}`); });
    const xs = [a, b].filter((k) => k && nums[k]).map((k) => nums[k]);
    if (!xs.length) return "";
    return (xs.length === 2 && xs[0] !== xs[1] ? `${xs[0]}~${xs[1]}` : String(xs[0])) + " ";
  });
}
// 흐름 장 맨 위의 한 줄 요약: 무엇이 망가지고(주황) → 무엇이 무엇으로 되살리나(청록)
function summaryRow(broken, fixed) {
  const y = 1.04, h = 0.3, pt = 13, lw = 0.95;
  const tw = (t) => [...t].reduce((a, ch) => a + chW(ch), 0) * em(pt) / 0.95 + 0.3;
  txt("한 줄 요약", { x: M, y, w: lw, h, fontSize: 12, bold: true, valign: "middle", color: C.accent3 });
  const w1 = tw(broken), w2 = tw(fixed), x1 = M + lw, x2 = x1 + w1 + 0.45;
  if (x2 + w2 > W - M + 0.01) fail(`한 줄 요약이 넘친다: ${broken} → ${fixed}`);
  chip(x1, y, w1, h, broken, "ng", { pt });
  arrow(x1 + w1 + 0.05, y + h / 2, x2 - 0.05, y + h / 2);
  chip(x2, y, w2, h, fixed, "ok", { pt });
}
function flowSlide(key, title, o, notes) {
  content(title, "");
  if (need(title, W - 2 * M - FLOW_LEGEND_W - 0.15, 28) > 0.6) fail(`흐름 장 제목이 범례와 겹친다: ${title}`);
  if (key) { FLOWNO[key] = FLOWNO[key] || { at: slideNo, n: 0 }; FLOWNO[key].n++; }
  flowLegend();
  if (!o.sum) throw new Error(`흐름 장에 한 줄 요약이 없다: ${title}`);
  summaryRow(...o.sum);
  miniMap(o.steps, o.unSteps, o.gloss);
  const nums = swim(o);
  flowKeys();
  noteQueue[noteQueue.length - 1][1] = resolveOrder(notes, nums, swim.last.cells);
  return nums;
}
// 글자가 들어가는 가장 큰 크기(14 → 12)
function fitPt(text, w, h, pts = [14, 13, 12]) {
  for (const pt of pts) if (need(text, w, pt) <= h + 0.02) return pt;
  return null;
}
function swim(o) {
  const side = o.side ? o.side.w : 0, XR = W - M - (side ? side + 0.15 : 0);
  const wts = o.cw || o.cols.map(() => 1), sum = wts.reduce((a, b) => a + b, 0);
  const unit = (XR - SW.cx0 - SW.gc * (o.cols.length - 1)) / sum;
  const colW = (c) => wts[c] * unit;
  const colX = (c) => SW.cx0 + wts.slice(0, c).reduce((a, b) => a + b, 0) * unit + c * SW.gc;
  const laneY = (l) => SW.ly + l * SW.p;
  const orange = (t) => t.startsWith("!");
  const plain = (t) => (orange(t) ? t.slice(1) : t);
  const rects = [], labels = [];
  const hit = (a, b) => a.x < b.x + b.w - 0.01 && b.x < a.x + a.w - 0.01 && a.y < b.y + b.h - 0.01 && b.y < a.y + a.h - 0.01;
  // 왼쪽: 시나리오 표시, 줄 이름, 시각 줄 이름
  txt(o.tag, { x: M, y: SW.hy, w: SW.lw, h: SW.hh, fontSize: 13, bold: true, align: "center", valign: "middle", color: C.text1 });
  LANES.forEach((name, i) => {
    const y = laneY(i), h = SW.p + (i === LANES.length - 1 ? SW.opx : 0);
    box(M, y + 0.02, SW.lw, h - 0.04, C.text2);
    txt(name, { x: M, y: y + 0.02, w: SW.lw, h: h - 0.04, fontSize: fitPt(name, SW.lw, h - 0.04) || 12, bold: true, align: "center", valign: "middle", color: C.background1 });
    if (i > 0) seg(SW.cx0 - 0.05, y, XR, y, { color: "E5E7EB", width: 0.75 });
  });
  txt("시각 · UTC", { x: M, y: SW.ty, w: SW.lw, h: 0.26, fontSize: 13, bold: true, align: "center", color: C.accent3 });
  txt("걸린 시간", { x: M, y: SW.ty + 0.26, w: SW.lw, h: 0.26, fontSize: 13, bold: true, align: "center", color: C.accent3 });
  seg(SW.cx0 - 0.05, SW.ty - 0.02, XR, SW.ty - 0.02, { color: THEME.colors.dk2, width: 1 });
  // 위: 단계 낱말(재지 않은 단계는 주황), 아래: 실측 시각 두 줄. "!"로 시작하면 주황(재지 않음 · 이 실행에 없음)
  o.cols.forEach(([h, t1, t2, un], c) => {
    const x = colX(c), w = colW(c);
    const hp = fitPt(h, w, SW.hh);
    if (!hp) fail(`흐름 칸 머리가 넘친다: ${h}`);
    txt(h, { x, y: SW.hy, w, h: SW.hh, fontSize: hp || 12, bold: true, align: "center", valign: "middle", color: un ? C.accent1 : C.text1 });
    [t1, t2].forEach((t, k) => {
      if (!t) return;
      const tp = fitPt(plain(t), w, 0.26);
      if (!tp) fail(`흐름 시각 줄이 넘친다: ${t}`);
      txt(plain(t), { x, y: SW.ty + k * 0.26, w, h: 0.26, fontSize: tp || 12, bold: k === 0, align: "center", color: orange(t) ? C.accent1 : C.text1 });
    });
  });
  // 회색 영역(격리망 등): 칸보다 먼저 깐다
  (o.zones || []).forEach((z) => {
    const x = colX(z.c0) - 0.08, x2 = colX(z.c1) + colW(z.c1) + 0.08, y = laneY(z.l0) + 0.01, y2 = laneY(z.l1) + SW.p - 0.01;
    cur.addShape(pres.ShapeType.rect, { x, y, w: x2 - x, h: y2 - y, fill: { color: "ECEEF1" }, line: { color: THEME.colors.accent4, width: 1 }, objectName: `zone-${++seq}` });
    const lw = z.lw || 1.6, lx = z.lx !== undefined ? colX(z.lc) + z.lx * colW(z.lc) : x + 0.06, ly = z.ly !== undefined ? laneY(z.ll) + z.ly : y + 0.02;
    labels.push({ x: lx, y: ly, w: lw, h: 0.24, text: z.label, color: C.text2, bold: true, align: "left" });
  });
  // 칸
  const cells = {}, nums = {};
  let k = o.start || 1;
  o.cells.forEach(([id, l, c, t, kind, op = {}]) => {
    const span = op.span || 1, full = span * colW(c) + (span - 1) * SW.gc;
    const x = colX(c) + (op.xo || 0) * full, w = full * (op.w || 1), y = laneY(l) + (SW.p - SW.ch) / 2;
    if (cells[id]) throw new Error(`흐름 칸 이름이 겹친다: ${id}`);
    cells[id] = { x, y, w, h: SW.ch, l, un: kind === "un" };
    rects.push({ x, y, w, h: SW.ch, id });
    if (kind === "un") {
      const pt = fitPt(t, w - 0.1, SW.ch);
      if (!pt) fail(`흐름 칸에 글자가 넘친다: ${t}`);
      unBox(x, y, w, SW.ch, t, pt || 12);
      return;
    }
    const num = op.n === false || o.cols[c][0] === "평상시" ? null : op.nAs ? nums[op.nAs] : k++; // nAs: 따로 재지 않아 차례를 가를 수 없는 칸은 같은 번호 // 평상시 열은 일이 아니라 바탕 상태라 차례 번호를 달지 않는다
    if (num) nums[id] = num;
    const [fill, line] = kind === "ok" ? [C.accent6, THEME.colors.accent2] : kind === "ng" ? [C.accent5, THEME.colors.accent1] : [C.background1, THEME.colors.dk2];
    box(x, y, w, SW.ch, fill, { line, lineW: op.db ? 3 : 1.25, dash: op.dash });
    const tx = x + (num ? 0.25 : 0.06), tw = x + w - 0.06 - tx;
    const pt = op.pt || fitPt(t, /-/.test(t) ? tw * 0.93 : tw, SW.ch); // 렌더러가 붙임표에서 줄을 바꾸기 쉬워 여유를 둔다
    if (!pt) fail(`흐름 칸에 글자가 넘친다: ${t} (${tw.toFixed(2)}in)`);
    txt(t, { x: tx, y, w: tw, h: SW.ch, fontSize: pt || 12, bold: true, align: "center", valign: "middle", color: C.text1 });
    if (num) orderBadge(x + 0.06, y + 0.01, num);
  });
  // 오른쪽 여백: † 참고 상자와 주황 글씨 상자
  if (o.side) o.side.items.forEach(({ l0, l1, text, kind }) => {
    const x = W - M - side, y = laneY(l0) + 0.03, h = (l1 - l0 + 1) * SW.p - 0.06;
    if (need(text, side - 0.16, 12) > h + 0.03) fail(`오른쪽 상자에 글자가 넘친다: ${text.slice(0, 20)}`);
    if (kind === "un") unBox(x, y, side, h, text, 12, { bold: false, align: "left" });
    else if (kind === "lim") limBox(x, y, side, h, text, 12);
    else if (kind === "blank") box(x, y, side, h, C.background1, { line: THEME.colors.dk2, lineW: 1 });
    else if (kind === "note") { box(x, y, side, h, C.background1, { line: THEME.colors.dk2, lineW: 1 }); txt(text, { x: x + 0.08, y, w: side - 0.16, h, fontSize: 12, bold: true, valign: "middle", color: C.text1 }); }
    else refBox(x, y, side, h, text, 12);
  });
  // 칸 밖 회색 꼬리표(설명이 아니라 이름표 한두 개)
  (o.tags || []).forEach(({ c, xo = 0, l, dy = 0, w, text, color }) => {
    const x = colX(c) + xo * colW(c), ww = w || colW(c) * (1 - xo), lines = text.split("\n").length;
    labels.push({ x, y: laneY(l) + dy, w: ww, h: lines * 0.21 + 0.03, text, color: color || C.accent3, align: "left" });
  });
  // 화살표: 같은 열이면 세로, 같은 줄이면 가로, 그 밖에는 열 사이 틈으로 꺾는다
  const mid = (b) => b.y + SW.ch / 2;
  const lineW = (t) => Math.max(...t.split("\n").map((s) => [...s].reduce((a, ch) => a + chW(ch), 0))) * em(12) / 0.95 + 0.04;
  const vLabel = (text, x, y1, y2, op, avoid) => {
    const n = text.split("\n").length, h = n * 0.21 + 0.03, w = lineW(text);
    let lx = op.left ? x - 0.07 - w : x + 0.07;
    const ly = (y1 + y2) / 2 - h / 2 + (op.ldy || 0);
    const lab = { x: lx, y: ly, w, h, text, align: op.left ? "right" : "left" };
    // 칸과 겹치면 겹친 칸의 오른쪽(왼쪽) 끝 밖으로 민다
    const over = rects.filter((r) => hit(lab, r));
    if (over.length && !op.left) lab.x = Math.max(...over.map((r) => r.x + r.w)) + 0.05;
    if (over.length && op.left) lab.x = Math.min(...over.map((r) => r.x)) - 0.05 - w;
    labels.push(lab);
  };
  (o.arrows || []).forEach(([a0, b0, op = {}]) => {
    const a = cells[a0], b = cells[b0];
    if (!a || !b) throw new Error(`흐름 화살표의 칸이 없다: ${a0} → ${b0}`);
    if ((a.un || b.un) && !op.blocked) throw new Error(`주황 글씨 칸(재지 않음)에는 화살표를 잇지 않는다: ${a0} → ${b0}`);
    const style = { conn: op.conn };
    const lo = Math.max(a.x, b.x), hi = Math.min(a.x + a.w, b.x + b.w);
    if (op.hv) {
      // 가로로 간 뒤 세로로 꺾어 b의 위(아래) 변으로 들어간다
      const xb = b.x + b.w * op.hv, xa = xb < a.x ? a.x : a.x + a.w, yb = b.l > a.l ? b.y : b.y + SW.ch;
      elbow([[xa, mid(a)], [xb, mid(a)], [xb, yb]], style);
    } else if (op.under) {
      // 운영 줄 아래로 돌아간다: a 아래 → 줄 아래 → b 왼쪽 틈 → b 왼쪽 가운데
      const x0 = a.x + a.w * (op.ax === undefined ? 0.5 : op.ax), ry = a.y + SW.ch + 0.075, gx = b.x - SW.gc / 2;
      elbow([[x0, a.y + SW.ch], [x0, ry], [gx, ry], [gx, mid(b)], [b.x, mid(b)]], style);
    } else if (a.l !== b.l && hi > lo) {
      // 막힌 길은 칸 오른쪽 끝 가까이에 긋고 ✕는 선 오른쪽에 둔다
      const x = lo + (hi - lo) * (op.ax === undefined ? (op.blocked ? 0.92 : 0.5) : op.ax);
      const [y1, y2] = a.l < b.l ? [a.y + SW.ch, b.y] : [a.y, b.y + SW.ch];
      if (op.blocked) {
        seg(x, y1, x, y2, { dash: true, color: THEME.colors.accent1, width: 2 });
        txt("✕", { x: x + 0.03, y: (y1 + y2) / 2 - 0.15, w: 0.3, h: 0.3, fontSize: 16, bold: true, align: "center", valign: "middle", color: C.accent1 });
        if (op.label) labels.push({ x: x + 0.33, y: (y1 + y2) / 2 - 0.12 + (op.ldy || 0), w: lineW(op.label), h: 0.24, text: op.label, color: C.accent1, align: "left" });
      } else {
        arrow(x, y1, x, y2, null, style);
        if (op.label) vLabel(op.label, x, y1, y2, op);
      }
    } else if (a.l === b.l) {
      const [x1, x2] = b.x >= a.x + a.w ? [a.x + a.w, b.x] : [a.x, b.x + b.w];
      arrow(x1, mid(a), x2, mid(b), null, style);
      if (op.label) { const w = Math.max(Math.abs(x2 - x1), lineW(op.label)); labels.push({ x: (x1 + x2) / 2 - w / 2, y: mid(a) - 0.27, w, h: 0.24, text: op.label, align: "center" }); }
    } else {
      let pts;
      if (b.x >= a.x + a.w) {
        const gx = op.via === "src" ? a.x + a.w + SW.gc / 2 : b.x - SW.gc / 2;
        pts = [[a.x + a.w, mid(a)], [gx, mid(a)], [gx, mid(b)], [b.x, mid(b)]];
      } else {
        const gx = a.x - SW.gc / 2;
        pts = [[a.x, mid(a)], [gx, mid(a)], [gx, mid(b)], [b.x + b.w, mid(b)]];
      }
      elbow(pts, style);
      if (op.label) vLabel(op.label, pts[1][0], mid(a), mid(b), op);
    }
  });
  // 이름표: 칸 · 서로 겹치지 않는지 본다
  labels.forEach((lab, i) => {
    rects.forEach((r) => { if (hit(lab, r)) fail(`흐름 이름표가 칸과 겹친다: "${lab.text}" ↔ ${r.id}`); });
    labels.slice(0, i).forEach((m) => { if (hit(lab, m)) fail(`흐름 이름표끼리 겹친다: "${lab.text}" ↔ "${m.text}"`); });
    if (lab.x + lab.w > XR + 0.02 && !o.side) fail(`흐름 이름표가 오른쪽 끝을 넘는다: ${lab.text}`);
    txt(lab.text, { x: lab.x, y: lab.y, w: lab.w, h: lab.h, fontSize: 12, bold: !!lab.bold, align: lab.align || "left", valign: "middle", color: lab.color || C.accent3 });
  });
  swim.last = { colX, colW, laneY, cells, XR };
  return nums;
}
// 줄 번호(LANES의 차례)
const U = 0, LB = 1, WB = 2, DB = 3, BT = 4, BS = 5, OB = 6, OP = 7;

pres.addSection({ title: "복구 흐름" }); section = "복구 흐름";
// 공통 사이클: 보고서 ad-cycle(docs/figures/paper_parts/part_ad.py _cells(), cz-cycle에 j·k를 더한 것)과 같은 칸 내용. 보고서 쪽이 바뀌면 함께 고친다.
const CYCLE_GROUPS = [["장애", 0, 0], ["감지", 1, 2], ["복구", 3, 5], ["검증", 6, 6], ["정상화", 7, 8]];
const CYCLE = [ // [단계 낱말, 줄, 하는 일, 시나리오 글자, 색(null | ok | ng | un), 굵은 테두리]. † = 알림 값은 다른 실행
  ["장애", U, "주문 실패", "a h", "ng"], ["격리", U, "주문 중단", "b i", "ng"], ["복귀", U, "주문 성공", "a b h i", "ok"],
  ["감지", LB, "상태 점검", "e h"], ["격리", LB, "서버 빼기", "e h"], ["복귀", LB, "서버 넣기", "e h", "ok"],
  ["장애", WB, "앱 정지", "e", "ng"], ["재생", WB, "앱 재기동", "e"], ["복귀", WB, "응답 재개", "a b h i", "ok"],
  ["장애", DB, "멈춤 · 삭제", "a b f h i", "ng", 1], ["격리", DB, "중지 · 옮김", "a b g i j", null, 1], ["재생", DB, "재생 · 기동", "a b f g h i j k", null, 1], ["검증", DB, "대조 · 조회", "a b d g h i j k"],
  ["격리", BT, "삭제 건너뜀", "d"], ["복원", BT, "내려받기", "a b g h i j k"], ["재생", BT, "WAL 오감", "a b d g i j k"], ["사후", BT, "전체 백업", "a b d i"],
  ["장애", BS, "OSD · 차단", "c d j", "ng"], ["감지", BS, "down 표시", "c"], ["격리", BS, "사본 2개로", "c"], ["복원", BS, "백업 내줌", "a b g h i j k"], ["재생", BS, "되살림", "c d"], ["복귀", BS, "사본 3개로", "c", "ok"],
  ["감지", OB, "발생 · 통지", "c† d† e f"], ["복귀", OB, "해소 통지", "e f", "ok"], ["사후", OB, "판정 지표", "g"],
  ["장애", OP, "실수 · 교체", "b h i k", "ng"], ["감지", OP, "실패 관측", "h"], ["판단", OP, "사람 판단", "재지 않음", "un"], ["격리", OP, "자동 실행", "a b g i j k"],
  ["재생", OP, "재기동 명령", "c d e f h"], ["검증", OP, "조회 · 대조", "a b c d g h i j k"], ["사후", OP, "결과 기록", "a~k"],
];
// 시나리오 글자의 이름(처음 a~g, 추가 h~k). 보고서 part_ad.py LETTERS와 같다.
const FLOW_NAMES = { a: "디스크 손실", b: "주문 전체 삭제", c: "저장 디스크 1개", d: "저장소 차단", e: "웹 앱 정지", f: "DB 서버 정지", g: "매일 복구 검증",
                     h: "설정 파일", i: "타임라인 분기", j: "복원 도중 S3 단절", k: "키 교체 뒤 복구" };
// 시나리오 글자 줄: 추가 h~k에는 밑줄을 긋는다
function letterRuns(who, pt, color) {
  return who.split(/(\s+)/).filter((s) => s.length).map((s) => ({ text: s, options: { fontSize: pt, color, underline: /^[h-k]†?$/.test(s) ? { style: "sng" } : undefined } }));
}

// 복구 단계의 비유(4회차 결정 3, 3회차에서 넘긴 P3 제안): 응급실의 아홉 단계와 복구 흐름의 아홉 낱말을 나란히 둔다.
content("복구 단계 비유: 응급실",
  "뒤의 공통 아홉 단계(읽는 예 다음 장)를 처음 보는 사람을 위한 비유다. 응급실에 환자가 들어와 나가기까지의 차례를 복구 단계의 낱말 아홉 개에 맞췄다. "
  + "사고(장애) → 발견(감지: 누군가 알아챔) → 진단(판단: 무엇을 할지 정함) → 격리 병상(격리: 다른 환자에게 번지지 않게 떼어 둠) → 혈액 가져오기(복원: 보관해 둔 백업을 꺼내 옴) → 수혈(재생: 꺼내 온 것을 몸에 다시 넣음, WAL 재생) → 검사(검증: 정말 나았는지 확인) → 퇴원(복귀: 서비스로 돌아감) → 사후 기록(사후: 새 전체 백업, 결과 기록). "
  + "맨 아래 줄은 처음 시나리오 a(데이터 디스크 손실)가 실제로 한 일이다(결과 docs/reports/chaos/20261201-113422-disk-loss). a에는 감지와 판단이 없다. 장애 주입 스크립트가 장애를 낸 직후 바로 복구를 시작했기 때문이고, 그 칸은 주황 글씨(재지 않음)로 두었다. "
  + "또 a에서는 복귀가 검증보다 먼저 왔다. 자동 복구에서는 DB가 쓰기 가능해지는 순간 주문이 먼저 돌아오고, 플레이북의 상태 조회는 그 뒤다. 응급실 비유는 차례를 기억하기 위한 것이고 실제 차례는 흐름 장의 미니 지도가 보인다. "
  + "위 줄의 화살표는 차례이고, 세 줄은 같은 칸끼리 같은 단계다.");
{
  const lw = 1.5, x0 = M + lw + 0.1, n = 9, g = 0.22, cw = (W - M - x0 - g * (n - 1)) / n, rh = 1.05, ys = [Y0 + 0.25, Y0 + 1.75, Y0 + 3.15];
  const ER = ["사고", "발견", "진단", "격리 병상", "혈액\n가져오기", "수혈", "검사", "퇴원", "사후 기록"];
  const A = [["디스크 지움"], ["재지 않음", "un"], ["재지 않음", "un"], ["DB 중지 · 옮김"], ["백업 내려받기"], ["WAL 재생 · 승격"], ["상태 조회"], ["주문 재성공"], ["새 전체 백업"]];
  [["응급실", ys[0]], ["복구 단계", ys[1]], ["흐름 a 예", ys[2]]].forEach(([t, y]) => laneLabel(M, y, lw, rh, t));
  for (let k = 0; k < n; k++) {
    const x = x0 + k * (cw + g);
    node(x, ys[0], cw, rh, ER[k], null, { titlePt: 15 });
    if (k < n - 1) arrow(x + cw, ys[0] + rh / 2, x + cw + g, ys[0] + rh / 2);
    node(x, ys[1], cw, rh, STEP_WORDS[k], null, { titlePt: 17 });
    const [t, kind] = A[k];
    if (kind === "un") unBox(x, ys[2], cw, rh, t, 13);
    else node(x, ys[2], cw, rh, t, null, { titlePt: 13 });
  }
  txt("= 같은 칸끼리 같은 단계", { x: x0, y: ys[0] + rh + 0.08, w: 4, h: 0.3, fontSize: 13, bold: true, color: C.accent3 });
  txt("a는 실제로 복귀 → 검증 차례 (자동 복구)", { x: x0, y: ys[2] + rh + 0.12, w: 6, h: 0.3, fontSize: 13, bold: true, color: C.accent3 });
}

function cycleTable(hl) {
  if (!hl) flowLegend(false); // 읽는 예(hl)에는 범례 대신 위쪽에 차례 화살표를 둔다
  // 칸 폭: 판단은 좁게, 재생 · 검증은 넓게(글자 수에 맞춘 것, 폭에 뜻은 없다)
  const n = 9, gap = 0.04, wts = [1, 1, 0.7, 1, 1, 1.15, 1.15, 1, 1], wsum = wts.reduce((a, b) => a + b, 0);
  const unit = (W - M - SW.cx0 - gap * (n - 1)) / wsum, cwOf = (c) => wts[c] * unit;
  const gy = 1.22, hy = 1.5, hh = 0.28, ly = hy + hh + 0.06, by = 6.22, p = (by - 0.06 - ly) / LANES.length;
  const colX = (c) => SW.cx0 + wts.slice(0, c).reduce((a, b) => a + b, 0) * unit + c * gap;
  // 구간 이름 줄(회색 꺾쇠 괄호)과 단계 낱말 줄
  if (!hl) CYCLE_GROUPS.forEach(([name, a, b]) => {
    const xa = colX(a) + 0.04, xb = colX(b) + cwOf(b) - 0.04;
    seg(xa, gy + 0.2, xb, gy + 0.2, { color: THEME.colors.accent4, width: 1 });
    seg(xa, gy + 0.2, xa, gy + 0.27, { color: THEME.colors.accent4, width: 1 }); seg(xb, gy + 0.2, xb, gy + 0.27, { color: THEME.colors.accent4, width: 1 });
    txt(name, { x: (xa + xb) / 2 - 0.6, y: gy - 0.05, w: 1.2, h: 0.24, fontSize: 12, bold: true, align: "center", valign: "middle", color: C.accent3 });
  });
  STEP_WORDS.forEach((t, c) => txt(t, { x: colX(c), y: hy, w: cwOf(c), h: hh, fontSize: 15, bold: true, align: "center", valign: "middle", color: C.text1 }));
  LANES.forEach((name, i) => {
    const y = ly + i * p;
    box(M, y + 0.02, SW.lw, p - 0.04, C.text2);
    txt(name, { x: M, y: y + 0.02, w: SW.lw, h: p - 0.04, fontSize: fitPt(name, SW.lw, p - 0.04) || 12, bold: true, align: "center", valign: "middle", color: C.background1 });
  });
  CYCLE.forEach(([step, l, t, who, kind, bold]) => {
    const c = STEP_WORDS.indexOf(step);
    if (c < 0) throw new Error(`단계 낱말이 아니다: ${step}`);
    const cw = cwOf(c), x = colX(c), y = ly + l * p + 0.02, h = p - 0.04, tw = cw - 0.06;
    if (kind === "un" && hl) { box(x, y, cw, h, C.background1, { line: "E5E7EB", lineW: 0.75 }); txt(t, { x: x + 0.03, y, w: tw, h, fontSize: 12, align: "center", valign: "middle", color: C.accent4 }); return; }
    if (kind === "un") {
      box(x, y, cw, h, C.background1, { line: THEME.colors.accent4, lineW: 1 });
      cur.addText([{ text: t, options: { fontSize: 13, bold: true, color: C.accent1, breakLine: true } }, { text: who, options: { fontSize: 13, color: C.accent1 } }],
        { isTextBox: true, x: x + 0.03, y, w: tw, h, margin: 0, align: "center", valign: "middle", objectName: `cycle-${++seq}` });
      return;
    }
    const on = hl && (who === "a~k" || who.split(/\s+/).map((w) => w.replace("†", "")).includes(hl));
    if (hl && !on) { // 읽는 예: 이 시나리오가 지나지 않는 칸은 흐리게
      box(x, y, cw, h, C.background1, { line: "E5E7EB", lineW: 0.75 });
      txt(t, { x: x + 0.03, y, w: tw, h, fontSize: 12, align: "center", valign: "middle", color: C.accent4 });
      return;
    }
    const [fill, line] = kind === "ok" ? [C.accent6, THEME.colors.accent2] : kind === "ng" ? [C.accent5, THEME.colors.accent1] : [C.background1, THEME.colors.dk2];
    box(x, y, cw, h, fill, { line: hl ? THEME.colors.dk1 : line, lineW: hl ? 3 : bold ? 3 : 1.25 });
    const wp = need(t, tw, 13) + need(who, tw, 13) <= h + 0.03 ? 13 : 12; // 글자가 많은 칸은 12pt
    if (need(t, tw, 13) + need(who, tw, wp) > h + 0.03) fail(`단계 표 칸에 글자가 넘친다: ${t} / ${who}`);
    cur.addText([{ text: t, options: { fontSize: 13, bold: true, color: C.text1, breakLine: true } }, ...letterRuns(who, wp, C.accent3)],
      { isTextBox: true, x: x + 0.03, y, w: tw, h, margin: 0, align: "center", valign: "middle", objectName: `cycle-${++seq}` });
  });
  // 글자 범례 띠: 처음 a~g / 추가 h~k(밑줄) / † 뜻
  const ky = by + 0.04;
  box(M, ky, CW, YB - ky, C.background2);
  const first = "abcdefg".split("").map((k) => `${k} ${FLOW_NAMES[k]}`).join(" · ");
  txt("처음", { x: M + 0.15, y: ky + 0.03, w: 0.6, h: 0.25, fontSize: 13, bold: true, valign: "middle", color: C.text1 });
  txt(first, { x: M + 0.8, y: ky + 0.03, w: CW - 0.95, h: 0.25, fontSize: 13, valign: "middle", color: C.text1 });
  txt("추가", { x: M + 0.15, y: ky + 0.29, w: 0.6, h: 0.25, fontSize: 13, bold: true, valign: "middle", color: C.text1 });
  const runs = [];
  "hijk".split("").forEach((k, i) => { runs.push({ text: k, options: { underline: { style: "sng" }, bold: true } }); runs.push({ text: ` ${FLOW_NAMES[k]}${i < 3 ? " · " : " (밑줄)   "}` }); });
  runs.push({ text: "† = 알림 값은 다른 실행", options: { bold: true, color: C.accent3 } });
  guard(ky + 0.29, 0.25, "글자 범례");
  cur.addText(runs, { isTextBox: true, x: M + 0.8, y: ky + 0.29, w: CW - 0.95, h: 0.25, margin: 0, fontSize: 13, valign: "middle", color: C.text1, objectName: `letters-${++seq}` });
  return { colX, cwOf, hy, hh };
}

// 5회차: 두 회차 넘게 2점이던 공통 표 앞에 '읽는 예' 장을 둔다(README 절차: 연속 2점 이하는 구성을 다시 짠다).
// 같은 표에서 시나리오 a가 지나는 칸만 굵게 남기고, 단계 낱말 위에 a의 차례(검은 원)와 굵은 화살표를 잇는다.
content("공통 표 읽는 예: 흐름 a만 따라가기",
  "다음 장의 공통 아홉 단계 표를 읽는 법을 시나리오 a(데이터 디스크 손실) 하나로 보인다. 표는 같고, a가 지나는 칸만 굵은 테두리로 남기고 나머지는 흐리게 했다. "
  + "가로는 단계(장애 → … → 사후), 세로는 구성 요소다. 칸 윗줄은 그 구성 요소가 그 단계에서 하는 일이다. 예: 장애 단계에서 DB는 '멈춤 · 삭제'(디스크가 지워짐), 사용자는 '주문 실패'. "
  + "단계 낱말 위의 검은 원과 굵은 화살표가 a가 지난 차례다: 1 장애 → 2 격리(DB 중지 · 옮김) → 3 복원(백업 저장소가 내주고 WAL-G가 내려받음) → 4 재생(WAL 재생 · 기동) → 5 복귀(주문 성공) → 6 검증(상태 조회) → 7 사후(새 전체 백업, 결과 기록). "
  + "a는 복귀가 검증보다 먼저 와서 화살표가 한 번 왼쪽으로 돌아간다. 감지 · 판단 칸은 a가 지나지 않는다(장애 주입 스크립트가 곧바로 복구를 시작했다). 각 흐름 장 제목 아래의 미니 지도가 이 차례를 줄인 것이다(흐름 a 장).");
{
  const T = cycleTable("a");
  const order = ["장애", "격리", "복원", "재생", "복귀", "검증", "사후"];
  const cx = (w) => { const c = STEP_WORDS.indexOf(w); return T.colX(c) + T.cwOf(c) / 2; };
  const yA = T.hy - 0.18, lift = { "재생": 0.2, "검증": 0.38 }; // 칸을 건너뛰는 화살표는 위로 돌아간다(높이를 달리해 겹치지 않게)
  for (let i = 0; i < order.length - 1; i++) {
    const a = cx(order[i]), b = cx(order[i + 1]);
    const adj = !order.some((w) => { const x = cx(w); return x > Math.min(a, b) + 0.01 && x < Math.max(a, b) - 0.01; }); // 사이에 다른 차례 원이 없으면 곧게
    if (adj) arrow(a + (b > a ? 0.18 : -0.18), yA, b + (b > a ? -0.18 : 0.18), yA, null, { width: 3 });
    else { const up = yA - (lift[order[i]] || 0.2); elbow([[a, yA - 0.15], [a, up], [b, up], [b, yA - 0.15]], { width: 3 }); }
  }
  order.forEach((w, i) => orderBadge(cx(w), yA, i + 1));
}

content("복구 흐름: 공통 아홉 단계",
  "측정값(RPO, RTO)만으로는 복구 때 무엇이 무엇에게 넘어가는지 보이지 않는다. 그래서 장애 시나리오마다 구성 요소가 차례로 일을 넘기는 흐름을 같은 틀로 그렸다(docs/paper.md 4.10절, 보고서 그림 ad-cycle). 이 장은 그 틀이고, 칸의 내용은 보고서의 공통 사이클 그림(ad-cycle, 결과 기록 a~k)과 같다. 앞의 응급실 비유와 같은 차례이고, 바로 앞 장이 이 표를 흐름 a 하나로 읽은 예다. "
  + "가로는 공통 단계 아홉 개이고 번호를 붙이지 않는다: 장애, 감지, 판단, 격리(중지·격리), 복원(백업 가져오기), 재생(재생·재기동), 검증, 복귀(서비스 복귀), 사후(새 전체 백업 등). 위 회색 줄은 단계를 묶은 구간 이름(장애·감지·복구·검증·정상화)이다. 뒤의 흐름 장도 칸 머리에 같은 낱말을 쓴다. 판단 칸은 내용이 하나뿐이라 좁게, 재생·검증 칸은 글자가 많아 넓게 그렸다(폭은 뜻이 없다). "
  + "세로는 구성 요소 여덟 줄이다. 사용자(부하 생성기), 로드밸런서(HAProxy), 웹(Nginx·Flask 2대), DB(PostgreSQL), 백업 도구(WAL-G·Restic), 백업 저장소(Ceph RGW·OSD), 관측·알림(node exporter·VictoriaMetrics·vmalert·Alertmanager), 운영(Ansible 플레이북·장애 주입 스크립트·systemd 타이머·smoke, 그리고 사람의 자리). "
  + "칸 윗줄은 그 단계에서 그 구성 요소가 하는 일, 아랫줄은 그 일을 한 시나리오 글자다. 처음 시나리오 a~g: a 데이터 디스크 손실, b 주문 전부 삭제, c 저장 디스크(OSD) 1개 장애, d 백업 저장소 차단, e 웹 앱 정지, f DB 서버 정지, g 매일 복구 검증. 추가 시나리오(12/3에 더함, 밑줄) h 설정 파일 파손 → Restic 복원, i 타임라인 분기 재복구, j 복원 도중 S3 단절, k 키 교체 뒤 복구. 운영 줄 장애 칸의 '실수 · 교체'는 b·h·i의 사람 실수 대신과 k의 키 교체(계획 작업)다. 글자와 이름, 보고서 5.2절 코드의 대응은 다음 장의 표다. "
  + "모든 시나리오가 이 표의 일부 칸만 지난다. 흐름 장마다 제목 아래에 그 시나리오가 지난 칸을 칠하고 칸 아래에 지난 차례를 적은 미니 지도가 있다. 칸은 실제로 일어난 순서로 놓았으므로 시나리오에 따라 복귀가 검증보다 먼저 온다(자동 복구에서는 DB가 쓰기 가능해지는 순간 주문이 먼저 돌아온다). "
  + "판단 칸의 '사람 판단'은 주황 글씨(재지 않음)다. 장애 주입 스크립트는 장애를 낸 직후 곧바로 복구를 시작했기 때문에 사람이 알림을 받고 판단하는 시간은 어느 실행에도 들어 있지 않다. 관측 줄 감지 칸의 c†·d†는 그 시나리오의 알림 값이 다른 실행(같은 장애를 낸 별도의 알림 훈련, docs/reports/alerts/)에서 잰 것이라는 뜻이다. "
  + "칸 색: 주황 채움 = 장애·문제, 청록 = 복귀·해결, 굵은 테두리 = DB 데이터, 주황 글씨 = 재지 않음. 이 장에는 차례 번호가 없다.");
cycleTable();

const a10 = chaos.s10.find((r) => r.id === "20261201-113422-disk-loss");
if (!a10) throw new Error("복구 흐름 a의 실행(20261201-113422-disk-loss)이 없다");
// 시나리오 대응표: 보고서 r3b-scenario-index와 같은 내용(글자 | 이름 | 처음/추가 | 작업 이름 | 5.2 코드 | 장애 범위 | 증명한 것 | 핵심 숫자)
content("시나리오 대응표: 흐름 글자 a~k",
  `흐름 장의 글자(a~k)와 다른 곳의 이름을 잇는 표다. 처음 시나리오 a~g는 12/1~12/2의 실험이고, 추가 h·i·j·k는 12/3에 더한 것이다(밑줄). 흐름과 결과는 '추가 복구 시나리오' 묶음에 있다. 제목 아래 회색 줄이 '5.2 코드'와 '장애 범위' 열의 뜻이다. "
  + "'5.2 코드'는 보고서 5.2절 실험 시나리오 18개의 코드다(R 복구, A 알림, D 설정, P 패치). 추가 h~k는 그 18개 밖이라 새 코드를 만들지 않았다(18개 집계가 바뀌기 때문). '장애 범위'는 '장애 범위 일곱' 장(${sref("scope")})의 원 숫자 목록 번호이고, 범위 목록에 없는 장애는 '—'다. j·k는 서비스가 아니라 복구 경로 자체를 흔든 것이라 '복구 경로'로 적었다. 맨 오른쪽 회색 작은 글씨가 작업 이름이다. j의 '증명한 것'은 고친 뒤의 결과다(고치기 전에는 반쪽 승격). `
  + "'작업 이름'은 12/3에 추가 시나리오를 만들 때 쓴 이름이다. A = 타임라인 분기(i), B = 복원 도중 S3 단절(j, 트러블슈팅 012), C = 키 교체 뒤 복구(k, 트러블슈팅 013), D = 설정 파일 복원(h). 결과 파일과 스크립트의 제목에는 이 작업 이름이 그대로 남아 있다. "
  + `핵심 숫자는 각 흐름 장이 쓴 실행의 값이다. a ${a10.id}, b 20261202-021248-accidental-delete, c storage/20261202-022518-osd-failure, d storage/20261201-111340-backup-failure, e alerts/20261202-021711-after-fixes, f alerts/20261202-020041-dbvm-after-2, g restore-verify/20261202-193044(13회는 ${RESTORE_CUTOFF_LABEL}까지의 정상 실행 수), h config-restore/20261203-023014-db, i chaos/20261203-024158-timeline-branch, j chaos/${X.cut.afterKill.id}(고친 뒤), k key-rotation/20261203-053105-recheck(r1).`);
{
  // 보고서 r3b-scenario-index(docs/figures/paper_parts/part_r3b.py ROWS)와 같은 내용. 숫자는 결과 파일에서 읽은 값으로 다시 맞춘다.
  const cols = [["글자", 0.05], ["이름", 0.15], ["처음 · 추가", 0.07], ["5.2 코드", 0.09], ["장애 범위", 0.075], ["증명한 것", 0.27], ["핵심 숫자 (이 실행)", 0.235], ["작업 이름", 0.06]];
  const ly0 = lead(`5.2 코드 = 보고서 5.2절 실험 18개의 번호 (R 복구 · A 알림 · D 설정 · P 패치) · 장애 범위 = ${sref("scope")} 목록 번호(①~⑦)`);
  const rowsData = [
    ["a", "데이터 디스크 손실", "처음", "R4", "②", "디스크를 잃어도 백업 · WAL로 최신 시점까지 복구", `손실 ${a10.lost_acked_orders}건 · RPO ${a10.measured_rpo_seconds.toFixed(1)}초 · RTO ${a10.measured_rto_seconds}초`, "—"],
    ["b", "주문 전체 삭제", "처음", "R5", "③", "삭제 직전 시각 T까지만 되돌려 삭제 전 주문을 지킴", `손실 ${del2.lost_acked_orders}건 (${del2.acked_before_boundary}건 중) · RTO ${del2.measured_rto_seconds}초`, "—"],
    ["c", "저장 디스크 1개 장애", "처음", "R6 · 알림 A3", "④", "사본 2개로 백업 · 복구 검증 통과", "down 0.8초 · 2/3 상태 147.3초", "—"],
    ["d", "저장소 연결 차단", "처음", "R7 · 알림 A4", "—", "실패가 종료 코드로 남고, 풀면 밀린 WAL이 올라감", "종료 코드 124 · 1 · 대기 2 → 0개", "—"],
    ["e", "웹 서버 한 대의 앱 정지", "처음", "A1", "—", "로드밸런서가 먼저 빼고, 알림은 고칠 일을 알림", "알림 77.2초 · 해소 197.2초", "—"],
    ["f", "DB 서버(VM) 정지", "처음", "A7", "⑤", "지표가 사라져도 수집 상태(up) 조건으로 원인 알림", `알림 ${vmAfter.latency}초 · 해소 237.6초`, "—"],
    ["g", "매일 복구 검증", "처음", "R1 · 알림 A5", "—", "장애가 없어도 매일 백업으로 실제 복구되는지 확인", "VM 생성부터 61.4초 · 6항목 통과", "—"],
    ["h", "설정 파일 파손", "추가", "18개 밖", "—", "Restic으로 파일 하나를 되돌려 정상화", "Config RTO 12.2초 · 실패 32/196건", "D"],
    ["i", "타임라인 분기 재복구", "추가", "18개 밖", "③", "잘못 복구한 뒤에도 원래 TL로 다시 복구", `손실 ${X.tl.lost_acked_before_t1}건 (${X.tl.loadgen.zones.A_before_t1.acked}건 중) · ${X.tl.orders_deleted_at_fault}건 복귀`, "A"],
    ["j", "복원 도중 S3 단절", "추가", "18개 밖", "복구 경로", "고친 뒤: 끊겨도 반쪽 데이터로 승격하지 않음", `차단 → PG 내려감 ${X.cut.afterKill.attempt1.seconds_cut_to_postmaster_gone}초 · 재시도 ${X.cut.afterKill.attempt2.seconds_start_to_writable}초 · 손실 0`, "B"],
    ["k", "키 교체 뒤 복구", "추가", "18개 밖", "복구 경로", "키를 바꾼 뒤에도 최신 시점까지 복원", `옛 키 목록 · ${X.keyCases.find((c) => c.case.startsWith("r1")).restore_seconds}초 · 기준과 일치`, "C"],
  ];
  const ws = cols.map(([, f]) => f * CW), pad = 0.1, rh = 0.42, g = 0.005, y0 = ly0 + 0.3;
  let xx = M;
  cols.forEach(([t], i) => { txt(t, { x: xx + pad, y: ly0 - 0.16, w: ws[i] - 2 * pad, h: 0.44, fontSize: 13, bold: true, valign: "bottom", color: C.accent3 }); xx += ws[i]; });
  rowsData.forEach((r, k) => {
    const y = y0 + k * (rh + g), extra = r[2] === "추가";
    box(M, y, CW, rh, k % 2 === 0 ? C.background2 : C.background1, k % 2 === 0 ? {} : { line: "E5E7EB", lineW: 0.75 });
    xx = M;
    r.forEach((t, i) => {
      const o = { x: xx + pad, y, w: ws[i] - 2 * pad, h: rh, fontSize: i === 0 ? 16 : 12, bold: i === 0 || i === 5, valign: "middle", color: i === 0 || i === 5 ? C.text1 : i === 7 ? C.accent3 : C.text2 };
      if (i === 0 && extra) { guard(y, rh, t); cur.addText([{ text: t, options: { underline: { style: "sng" } } }], { isTextBox: true, margin: 0, ...o, objectName: `idx-${++seq}` }); }
      else txt(t, o);
      xx += ws[i];
    });
  });
  // 작업 이름의 설명(결과 파일 · 스크립트 제목에 남은 이름)은 노트에 둔다
}

// 공통 노트 문장
const NOTE_LEGEND = "칸 폭은 시간 비율이 아니고 아래 줄의 시각만 실측이다(UTC, KST = UTC + 9). 칸 머리는 단계 낱말이고 번호가 없다. 칸 왼쪽 위의 검은 원 숫자가 일어난 차례다. 평상시 열은 바탕 상태라 차례 번호가 없다. 맨 위 '한 줄 요약'은 무엇이 망가지고(주황) 무엇이 무엇으로 되살리는지(청록)다. 그 아래 '이 시나리오의 차례' 미니 지도는 이 시나리오가 지난 단계(진회색)와 재지 않은 단계(주황 글씨)이고, 칸 아래 원 없는 회색 숫자가 단계를 지난 차례다(칸 사이 화살표가 그 차례를 잇고, 거꾸로 가면 아래로, 건너뛰면 위로 돈다). 상자 옆 검은 원(일 차례)과 다른 번호다. 회색 화살표 옆 '연결'은 연결을 거는 쪽이다. 아래 두 줄은 선 범례와 값 출처 범례다. ";
const NOTE_JUDGE = "주황 글씨 상자(알림 자리·사람 판단)는 이 실행에 없거나 재지 않은 것이라 화살표를 잇지 않는다. 스크립트는 장애를 낸 뒤 사람의 판단 없이 바로 다음 명령을 실행했고, 그 실제 경로가 운영 줄 아래로 돌아가는 진한 실선이다. ";

flowSlide("a", "복구 흐름 a · 디스크 손실 → 최신 시점 복구", {
  tag: "흐름 a · 처음", sum: ["DB 데이터 디스크 지워짐", "WAL-G가 백업 + WAL로 DB를 최신 시점까지 되살림"], steps: "장애 격리 복원 재생 복귀 검증 사후", unSteps: "감지 판단",
  gloss: "승격 = 쓰기 가능해짐\nTL 16 = 이 DB가 복구·승격할 때마다 +1 (실행마다 다름)",
  cw: [1.45, 1, 0.95, 0.9, 1.1, 1.2],
  cols: [["평상시", "부하 11:34:24", "초당 5건"], ["장애", "11:35:21.7", "실패 +0.2초"], ["감지 · 판단", "!재지 않음", "!이 실행에 없음", true],
         ["격리", "+0.3초 시작", "3.5초"], ["복원 · 재생", "6.7 + 4.2초", "TL 16"], ["복귀 → 검증 · 사후", "11:35:35.4", `RTO ${a10.measured_rto_seconds}초`]],
  cells: [["u1", U, 0, "주문 5건/초", null, { w: 0.62 }], ["w1", WB, 0, "주문 저장", null, { w: 0.62 }], ["d1", DB, 0, "WAL 기록", null, { db: 1, w: 0.62 }],
          ["t1", BT, 0, "wal-push", null, { w: 0.62 }], ["s1", BS, 0, "pg-backups", null, { w: 0.62 }],
          ["o1", OP, 1, "디스크 지움", "ng"], ["d2", DB, 1, "데이터 없음", "ng", { db: 1 }], ["w2", WB, 1, "주문 실패", "ng"],
          ["m1", OB, 2, "알림 자리", "un"], ["m2", OP, 2, "사람 판단", "un"],
          ["o2", OP, 3, "플레이북"], ["d3", DB, 3, "중지 · 준비", null, { db: 1 }],
          ["t2", BT, 4, "WAL-G 받기"], ["s2", BS, 4, "백업 · WAL", null, { n: false, w: 0.62 }], ["d4", DB, 4, "재생 · 승격", "ok", { db: 1 }],
          ["u2", U, 5, "주문 재성공", "ok"], ["w3", WB, 5, "주문 저장", "ok"], ["o3", OP, 5, "상태 조회"], ["t3", BT, 5, "전체 백업"], ["s3", BS, 5, "새 백업", null, { n: false, w: 0.62 }]],
  arrows: [["u1", "w1", { label: "주문\nLB 안 거침" }], ["w1", "d1", { label: "INSERT\n:5432" }], ["d1", "t1", { label: "WAL" }], ["t1", "s1", { label: "백업\nS3 :8080" }],
           ["o1", "d2", { label: "지움" }], ["w2", "d2", { blocked: 1 }], ["o1", "o2", { under: 1 }], ["o2", "d3", { label: "멈춤" }],
           ["d3", "t2"], ["t2", "s2", { conn: 1, ax: 0.25 }], ["s2", "t2", { ax: 0.75 }], ["t2", "d4"],
           ["u2", "w3", { label: "주문" }], ["w3", "d4", { hv: 0.85 }], ["o2", "o3"], ["o3", "t3", { ax: 0.85 }], ["t3", "s3"]],
},
  "처음 시나리오 a: DB 데이터 디스크를 잃고 최신 시점으로 복구한다. 실행 docs/reports/chaos/20261201-113422-disk-loss(WAL 보관 주기 10초 6회 중 측정 RTO가 가장 긴 마지막 실행). 스크립트 chaos/run-scenario.sh disk-loss, 플레이북 ansible/pitr-restore.yml. " + NOTE_LEGEND
  + "⟦n:u1~s1⟧ 평상시: 부하 생성기가 초당 5건 주문을 웹 서버 두 대에 바로 보낸다(로드밸런서를 거치지 않는다. chaos/loadgen.py 기본 대상이 웹 두 대). 웹이 주문을 저장하면(INSERT, DB 포트 5432) PostgreSQL이 WAL에 적고, WAL-G wal-push가 닫힌 WAL을 Ceph RGW(S3, 포트 8080)의 pg-backups 버킷으로 보낸다(archive_timeout 10초). 부하 시작 11:34:24.1, 장애 57.6초 전. "
  + "⟦n:o1~w2⟧ 장애: 스크립트가 PostgreSQL을 KILL로 멈추고 데이터 디스크를 umount, wipefs, dd로 지운다(11:35:21.741, run-scenario.sh [3/7]). 주문은 0.2초 뒤(11:35:21.897)부터 실패한다. 점선 ✕는 웹이 DB에 닿지 못하는 막힌 길이다. "
  + "감지·판단(주황 글씨): 이 실행에는 없다. 운영이라면 PostgresDown 알림이 울리고 사람이 복구를 결정하는 자리이고, 그 시간은 재지 않았다. " + NOTE_JUDGE
  + "⟦n:o2~d3⟧ 격리: Ansible 플레이북이 0.3초 뒤(11:35:21.993) 시작해 'PostgreSQL 중지', '데이터 디스크 준비', '현재 데이터 디렉터리를 옆으로 옮김', '새 데이터 디렉터리 생성'을 한다(3.5초, restore.json stop_and_prepare). "
  + "⟦n:t2~d4⟧ 복원·재생: WAL-G가 RGW에 접속해(회색 속 빈 화살표가 연결을 거는 쪽) 전체 백업을 내려받는다(작업 '백업 내려받기' = walg backup-fetch, 6.7초). PostgreSQL이 restore_command = walg wal-fetch로 WAL을 받아 재생하고 승격한다(쓰기 가능해짐, 4.2초). 승격하면 타임라인 번호가 하나 오른다. 이 DB는 그동안 복구를 거듭해 16이 됐다. "
  + `⟦n:u2~w3⟧ 복귀: 사용자의 주문이 웹을 거쳐 11:35:35.378에 다시 저장된다. 웹은 DB에 저절로 다시 붙는다. 측정 RTO ${a10.measured_rto_seconds}초. ⟦n:o3~t3⟧ 검증·사후: 플레이북이 '복구 후 상태 조회'(주문 6119건, 타임라인 16)를 하고 '새 타임라인에서 전체 백업 실행'(ti-pg-backup@full, 5.7초)으로 끝난다(11:35:43.108). 자동 복구라 복귀가 검증보다 먼저 온다. `
  + `결과: 응답받은 주문 중 ${a10.lost_acked_orders}건 손실, 측정 RPO ${a10.measured_rpo_seconds}초(report.md). 10초 주기 ${chaos.s10.length}회의 범위는 RPO ${range(rpo(chaos.s10))}초, RTO ${range(chaos.s10.map((r) => r.measured_rto_seconds))}초. `
  + "재지 않은 것: 감지·판단 시간, 이 실행에서의 알림, 로드밸런서를 거칠 때의 동작. 플레이북이 기록한 '복구 시작부터 쓰기 가능까지' 14.4초가 측정 RTO보다 긴 까닭은 확인하지 않았다(1초 간격으로 확인한 뒤 시각을 찍기 때문으로 추정).");

flowSlide("b", "복구 흐름 b · 주문 전체 삭제 → 직전 시점 복구", {
  tag: "흐름 b · 처음", sum: ["주문 전부 DELETE", "WAL-G가 백업 + WAL로 삭제 직전 T까지 되살림"], steps: "장애 격리 복원 재생 복귀 검증 사후", unSteps: "감지 판단",
  gloss: "T = 목표 시각(되돌릴 시점) · 시점 복구 = 백업 + WAL을 T까지 재생",
  cw: [1.45, 1.15, 0.95, 0.95, 1.05, 1.15],
  cols: [["평상시", "부하", "초당 5건"], ["장애", "02:14:05.6", "서비스 계속"], ["감지 · 판단", "!재지 않음", "!맞는 규칙 없음", true],
         ["격리", "02:14:07.6", "중지 3.5초"], ["복원 · 재생", "5.3 + 5.4초", "목표 T까지"], ["복귀 → 검증 · 사후", "02:14:20.0", `RTO ${del2.measured_rto_seconds}초`]],
  cells: [["u1", U, 0, "주문 5건/초", null, { w: 0.66 }], ["w1", WB, 0, "주문 저장", null, { w: 0.66 }], ["d1", DB, 0, "WAL 기록", null, { db: 1, w: 0.66 }],
          ["t1", BT, 0, "wal-push", null, { w: 0.66 }], ["s1", BS, 0, "pg-backups", null, { w: 0.66 }],
          ["o1", OP, 1, "주문 삭제", "ng"], ["d2", DB, 1, "주문 0건", "ng", { db: 1 }], ["u2", U, 1, "계속 성공"],
          ["m1", OB, 2, "맞는 규칙 없음", "un"], ["m2", OP, 2, "T 찾기", "un"],
          ["o2", OP, 3, "플레이북 · T"], ["d3", DB, 3, "중지 · 보존", null, { db: 1 }], ["u3", U, 3, "주문 실패", "ng"],
          ["t2", BT, 4, "WAL-G 받기"], ["s2", BS, 4, "백업 · WAL", null, { n: false, w: 0.7 }], ["d4", DB, 4, "T까지 재생", "ok", { db: 1 }],
          ["u4", U, 5, "주문 재성공", "ok"], ["w4", WB, 5, "주문 저장", "ok"], ["o3", OP, 5, "상태 조회"], ["t3", BT, 5, "전체 백업"], ["s3", BS, 5, "새 백업", null, { n: false, w: 0.62 }]],
  tags: [{ c: 1, xo: 0.04, l: BT, dy: 0.0, w: 2.7, text: "T 05.672 = DELETE 바로 앞\n시계 ① DB 서버 date 05.621\n시계 ② 호스트 플레이북 05.672", color: C.text2 }],
  arrows: [["u1", "w1", { label: "주문" }], ["w1", "d1", { label: "INSERT\n:5432" }], ["d1", "t1", { label: "WAL" }], ["t1", "s1", { label: "백업\nS3 :8080" }],
           ["o1", "d2", { label: "지움", ax: 0.1, ldy: 0.42 }], ["u2", "d2", { label: "주문" }], ["o1", "o2", { under: 1 }], ["o2", "d3", { label: "멈춤" }],
           ["u3", "d3", { blocked: 1 }], ["d3", "t2"], ["t2", "s2", { conn: 1, ax: 0.25 }], ["s2", "t2", { ax: 0.75 }], ["t2", "d4"],
           ["u4", "w4", { label: "주문" }], ["w4", "d4", { hv: 0.85 }], ["o2", "o3"], ["o3", "t3", { ax: 0.85 }], ["t3", "s3"]],
},
  "처음 시나리오 b: 사람이 주문을 전부 지운 사고를 지우기 직전 시점으로 되돌린다. 실행 docs/reports/chaos/20261202-021248-accidental-delete(10초 주기). 스크립트 chaos/run-scenario.sh accidental-delete, 플레이북 ansible/pitr-restore.yml(-e target_time=T). a와 같은 플레이북이고 목표 시각만 다르다. " + NOTE_LEGEND
  + "⟦n:u1~s1⟧ 평상시는 a와 같다(부하는 웹 두 대에 바로). "
  + "⟦n:o1~u2⟧ 장애: 사람 실수를 대신하는 스크립트가 DB 서버에 한 번 접속해 먼저 date(02:14:05.621, 주입 명령 시작)를 찍고, 같은 psql 접속에서 clock_timestamp()로 목표 시각 T(02:14:05.672512Z)를 기록한 바로 다음에 DELETE FROM orders를 실행한다(chaos/run-scenario.sh 59~68행). 그러므로 T는 DELETE 바로 앞이고 DELETE의 커밋은 T 뒤다. a와 달리 서비스는 멈추지 않는다. 주문은 빈 표에 계속 성공한다. "
  + "결과 파일의 시간 순서 표(report.md)가 05.672를 '복구 플레이북 시작'이라고 적은 것은 이름이 맞다. chaos/run-scenario.sh 74행의 t_recover_start=$(now)는 SSH가 돌아온 뒤 호스트 시계로 찍은 값이고, chaos/analyze.py 141행이 이것을 '복구 플레이북 시작'으로 적는다(보고서 캡션과 같은 결론). 밀리초까지 T(DB 서버 시계의 clock_timestamp)와 같은 것은 우연이다. 두 시계의 차이는 재지 않았다. 화면의 꼬리표가 시계 두 개를 구분한다: ① DB 서버의 date(주입 명령 시작 05.621)와 clock_timestamp(T), ② 호스트(플레이북 시작 05.672). 그림의 격리 칸 시각에는 DB를 멈춘 뒤 주문이 처음 실패한 시각을 썼다. "
  + "감지·판단(주황 글씨): 주문 수를 보는 알림 규칙이 없어(observability/rules/ti.yml) 맞는 알림이 없다. 실제로는 사람이 알아채고 로그와 감사 기록에서 T를 찾아야 한다. 이 시간은 재지 않았다. " + NOTE_JUDGE
  + "⟦n:o2~u3⟧ 격리: 플레이북이 target_time=T로 'PostgreSQL 중지', '현재 데이터 디렉터리를 옆으로 옮김'을 한다(지우지 않고 남긴다. previous_data_kept: true, 3.5초). DB를 멈춘 때(02:14:07.625)부터 주문이 실패한다(점선 ✕). "
  + "⟦n:t2~d4⟧ 복원·재생: '사용할 백업 선택'(T 전에 시작한 백업 중 최신) 뒤 backup-fetch(5.3초), recovery_target_time = T까지 WAL을 재생하고 승격(쓰기 가능해짐, 5.4초, 타임라인 2). "
  + `⟦n:u4~w4⟧ 복귀: 02:14:20.043에 주문이 웹을 거쳐 다시 저장된다. 측정 RTO ${del2.measured_rto_seconds}초, 중단 12.4초. ⟦n:o3~t3⟧ 검증·사후: 복구 후 상태 조회(3738건)와 새 타임라인 전체 백업(3.2초, 끝 02:14:24.103). `
  + "결과: T 전에 응답받은 380건 중 손실 0건. 복구를 시작한 뒤(DB 중지 전)에 응답받은 9건은 T 뒤의 주문이라 되돌리면서 사라졌다(설계상). "
  + "재지 않은 것: 삭제를 알아채는 시간, T를 찾는 시간.");

flowSlide("c", "복구 흐름 c · 저장 디스크 장애 → 사본 2개로", {
  tag: "흐름 c · 처음", sum: ["Ceph 저장 디스크(OSD) 1개 죽음", "Ceph가 사본 2개로 버팀 → OSD 다시 띄움"], steps: "장애 감지 격리 검증 재생 복귀", unSteps: "판단",
  gloss: "size 3 · min 2 = 사본 3개, 2개만 남아도 읽기·쓰기 계속\nHEALTH_WARN = 사본 부족 경고 · HEALTH_OK = 정상",
  cw: [1.2, 1, 1, 1.15, 1, 1.1],
  side: { w: 1.6, items: [{ l0: BS, l1: OP, kind: "ref", text: "† CephOsdDown\n81.2초 (튜닝 뒤)\n실행 20261201-\n124909-tuned" }] },
  cols: [["평상시", "3중 복제", "size 3 · min 2"], ["장애", "02:25:21.8", "osd.1 KILL"], ["감지", "+0.8초 down", "!알림 재지 않음"],
         ["판단 · 격리", "!판단 재지 않음", "격리 자동"], ["검증", "02:26:37 시작", "02:27:47 끝"], ["재생 · 복귀", "02:27:49.1", "OK +12.3초"]],
  cells: [["u0", U, 0, "부하 없음", null, { n: false, w: 0.75 }], ["t1", BT, 0, "백업 보냄", null, { w: 0.75 }], ["s1", BS, 0, "OSD 3개", null, { w: 0.75 }],
          ["o1", OP, 1, "osd.1 죽임", "ng"], ["s2", BS, 1, "osd.1 정지", "ng"],
          ["s3", BS, 2, "down 표시"], ["m1", OB, 2, "알림 재지 않음", "un"],
          ["m2", OP, 3, "사람 판단", "un"], ["s4", BS, 3, "사본 3 → 2개"],
          ["o2", OP, 4, "백업 · 검증"], ["t2", BT, 4, "백업 성공", "ok"],
          ["o3", OP, 5, "osd.1 기동"], ["s5", BS, 5, "WARN → OK", "ok"]],
  arrows: [["t1", "s1", { label: "백업" }], ["o1", "s2", { label: "멈춤" }], ["o1", "o2", { under: 1 }], ["o2", "t2", { label: "실행" }],
           ["o2", "o3"], ["o3", "s5", { label: "띄움" }]],
  tags: [{ c: 3, xo: 0.03, l: OB, dy: -0.02, w: 1.5, text: "격리 = osd.1 빼고\n2개로만 씀", color: C.text2 }],
},
  "처음 시나리오 c: 백업 저장소의 저장 디스크(OSD, Ceph에서 디스크 하나를 맡는 프로세스) 3개 중 1개가 죽어도 백업과 복구 검증이 계속되는가. 실행 docs/reports/storage/20261202-022518-osd-failure(12/2 재실행. 같은 날 20261202-021459는 INVALID.md로 무효). 스크립트 chaos/osd-failure.sh. 시각은 events.jsonl을 UTC로 바꾼 값. " + NOTE_LEGEND
  + "⟦n:t1~s1⟧ 평상시: WAL-G와 Restic이 RGW로 보낸 객체를 Ceph가 OSD 3개에 3벌 둔다(풀 size 3 = 사본 3개, min_size 2 = 2개가 남아 있으면 읽기·쓰기를 계속). 이 훈련에는 부하가 없다(사용자 줄 '부하 없음'). "
  + "⟦n:o1~s2⟧ 장애: 스크립트가 osd.1을 kill -KILL로 죽인다(02:25:21.817). ⟦n:s3⟧ 감지: Ceph 모니터가 0.84초 뒤 osd.1을 down으로 표시한다(02:25:22.654). 저장소 줄의 칸들은 같은 저장소의 상태가 바뀌는 것이라 화살표 대신 칸 안 글자(사본 3 → 2개, WARN → OK)로 썼다. "
  + "알림(주황 글씨 '알림 재지 않음'): VictoriaMetrics가 Ceph 지표를 가져가고 vmalert가 CephOsdDown(for 30초)을 평가해 Alertmanager로 보낸다. 이 실행에서는 재지 않았다. 오른쪽 † 참고 상자의 81.2초는 같은 장애를 낸 다른 실행(docs/reports/alerts/20261201-124909-tuned의 osd-down, 질의 지연이 지금과 다를 수 있는 12/1 설정)의 값이라 흐름 화살표를 잇지 않았다. CephNotHealthy는 억제된다. "
  + "판단은 재지 않음(주황 글씨). " + NOTE_JUDGE + "⟦n:s4⟧ 격리: Ceph가 스스로 osd.1을 빼고 사본 2개로 계속한다(HEALTH_WARN, 객체 33.3% degraded, ceph-degraded.txt). "
  + "⟦n:o2~t2⟧ 2개 상태 검증: 스크립트가 변경분 백업(02:26:37~39)과 파일 백업(02:26:40~42)을 돌려 종료 코드 0, 이어서 복구 검증 20261202-022643이 6항목 통과(끝 02:27:47.3). "
  + "⟦n:o3~s5⟧ 재기동·복귀: osd.1은 스스로 다시 뜨지 않았다(respawned_by_itself false). 스크립트가 systemctl reload snap.microceph.osd로 다시 띄웠고(02:27:49.1, 2개 상태 147.3초) 12.3초 뒤 HEALTH_OK(약 02:28:01.4, t_revive + 12.3초로 계산). "
  + "재지 않은 것: 사용자 영향(부하 없음), 이 실행에서의 알림, 사람 판단, 실제 디스크 고장.");

flowSlide("d", "복구 흐름 d · 저장소 차단 → 밀린 WAL 업로드", {
  tag: "흐름 d · 처음", sum: ["DB → 백업 저장소 :8080 막힘", "실패가 기록됨 → 길이 열리면 WAL-G가 밀린 WAL 올림"], steps: "장애 감지 격리 재생 검증 사후", unSteps: "판단",
  gloss: "격리 = 피해가 퍼지지 않게 묶음: 새 백업이 실패하는\n동안 옛 백업을 지우지 않음 (목록 보존)",
  cw: [1.2, 1.1, 1.15, 1.05, 1.15, 1.05],
  side: { w: 1.75, items: [{ l0: BT, l1: OP, kind: "ref", text: "† 다른 실행 값\nWalArchive-\nStuck 180.4초\nBackupFailed\n415.3초\n실행 20261201-\n124909-tuned" }] },
  cols: [["평상시", "WAL 10초마다", ""], ["장애", "11:13:42 직전", "대기 0 → 2개"], ["감지", "13초 종료 1", "300초 종료 124"],
         ["판단 · 격리", "!판단 재지 않음", "목록 그대로"], ["재생", "약 11:19:51", "대기 0: +99.8초"], ["검증 · 사후", "11:21:31~36", "재실행 종료 0"]],
  cells: [["u0", U, 0, "부하 없음", null, { n: false, w: 0.82 }], ["d1", DB, 0, "WAL 생성", null, { db: 1, w: 0.82 }], ["t1", BT, 0, "wal-push", null, { w: 0.82 }], ["s1", BS, 0, "pg-backups", null, { w: 0.86 }],
          ["o1", OP, 1, "8080 차단", "ng"], ["s2", BS, 1, ":8080 거부", "ng"], ["t2", DB, 1, "대기 0→2개", "ng", { db: 1 }],
          ["t3", BT, 2, "실패 기록", "ng"], ["m1", OB, 2, "알림 재지 않음", "un"],
          ["m2", OP, 3, "사람 판단", "un"], ["t4", BS, 3, "목록 보존", "ok"],
          ["o2", OP, 4, "ufw 해제"], ["s3", BS, 4, "8080 열림", "ok"], ["t5", BT, 4, "밀린 WAL"], ["d2", DB, 4, "대기 2→0개", "ok", { db: 1 }],
          ["o3", OP, 5, "백업 재실행"], ["t6", BT, 5, "종료 코드 0", "ok"]],
  tags: [{ c: 1, xo: 0.03, l: WB, dy: 0.0, w: 2.6, text: "대기 = 저장소로 못 올라간\nWAL 파일 수", color: C.text2 }],
  arrows: [["d1", "t1", { label: "WAL" }], ["t1", "s1"], ["o1", "s2", { label: "규칙 넣음" }], ["t2", "s2", { blocked: 1, ax: 0.08, label: ":8080 막힘" }], ["t2", "t3"], ["t3", "t4"],
           ["o1", "o2", { under: 1 }], ["o2", "s3", { label: "규칙 지움" }], ["t5", "s3"], ["t5", "d2"], ["o2", "o3"], ["o3", "t6", { label: "실행" }]],
},
  "처음 시나리오 d: DB 서버에서 백업 저장소(:8080)로 가는 길을 막았을 때 백업 실패가 조용히 멈추지 않고 기록되는가, 길이 열리면 밀린 WAL이 스스로 올라가는가. 실행 docs/reports/storage/20261201-111340-backup-failure. 스크립트 chaos/backup-failure.sh. 결과 파일에는 경과 초만 있어 차단과 해제의 시각은 역산한 값이다(약). " + NOTE_LEGEND
  + "⟦n:d1~s1⟧ 평상시: PostgreSQL이 WAL을 만들고 WAL-G wal-push가 pg-backups로 보낸다. 부하는 없고 차단 중에 주문 1건으로 WAL을 만들었다. "
  + "⟦n:o1~t2⟧ 장애: 스크립트가 ti-backup-1의 ufw에 'reject from 192.168.80.21 to any port 8080'을 넣는다(호스트 방화벽이 아니다). DB 서버의 WAL-G가 저장소 :8080에 닿지 못해(점선 ✕) 보관 대기 파일(저장소로 못 올라간 WAL 파일 수)이 0개에서 2개로 쌓인다(archiver-blocked.json). "
  + "⟦n:t3⟧ 감지(실패 기록): 동시에 시작한 파일 백업은 13초 만에 종료 코드 1(11:13:55), 변경분 백업은 300초 제한에 걸려 124(11:18:42). 트러블슈팅 006 이후 끝나지 않는 백업도 실패로 남는다. "
  + "알림(주황 글씨 '알림 재지 않음'): 결과 JSON → node exporter textfile → VictoriaMetrics → vmalert → Alertmanager로 BackupFailed(for 0초)와 WalArchiveStuck(대기 파일 수, for 2분)이 난다. 이 실행에서는 재지 않았다. 오른쪽 † 참고 상자의 값 두 개는 다른 실행 alerts/20261201-124909-tuned(튜닝 뒤)의 WalArchiveStuck 180.4초, BackupFailed 415.3초다. 기준선 실행 alerts/20261201-120034-baseline의 값(195.7초, 430.6초)은 화면에서 빼고 여기에만 적는다. 같은 알림의 값이 둘이라 실행 꼬리표를 함께 단다('멈춘 백업' 장의 195.7초는 기준선 값). "
  + "판단은 재지 않음. " + NOTE_JUDGE + "⟦n:t4⟧ 격리(보호): 격리는 피해가 퍼지지 않게 묶는 단계이고, d에서는 새 백업이 실패하는 동안 옛 백업을 지우지 않는 것이다. 원인(실패 기록, 백업 도구 줄)과 조치(목록 보존, 저장소 줄)를 다른 줄에 두고 화살표로 이었다. ti-pg-backup.sh는 백업이 실패한 날 오래된 백업 삭제(wal-g delete retain)를 건너뛴다. 새 백업이 없는 날 옛 백업까지 지우면 남는 것이 줄기 때문이다. 목록이 그대로 남았다(backup_list_unchanged_after_failure: true). "
  + "⟦n:o2~t5⟧ 해제·재전송: 스크립트가 규칙을 지운다(차단 369초). PostgreSQL 보관기는 실패 뒤 최대 60초 쉬고 다시 시도하므로 밀린 WAL이 스스로 올라간다. "
  + "⟦n:d2⟧ 확인: pg_stat_archiver의 대기 파일이 해제 99.8초 뒤 0개. ⟦n:o3~t6⟧ 재실행: 변경분·파일 백업을 다시 돌려 종료 코드 0(11:21:31~36). "
  + "재지 않은 것: 서비스 영향(부하 없음), 이 실행에서의 알림, 사람 판단, 차단과 해제의 정확한 시각.");

flowSlide("e", "복구 흐름 e · 웹 앱 정지 → 빼고 → 복귀", {
  tag: "흐름 e · 처음", sum: ["web-1 앱 정지", "HAProxy가 빼고 → 앱 재시작 → 다시 넣음"], steps: "장애 감지 격리 감지 재생 복귀", unSteps: "판단",
  gloss: "LB = 로드밸런서 · /healthz = DB까지 닿는지 보는 주소\n탐침(blackbox) = 밖에서 주기적으로 찔러 보는 점검",
  cw: [0.95, 0.9, 1.25, 1.1, 1.2, 1.1],
  side: { w: 1.6, items: [{ l0: U, l1: DB, kind: "ref", text: "† 빠지기 전 실패\n18건 (web-1)\n비우지 않고 재부팅한\n실행 20261202-\n021043-naive" }] },
  cols: [["평상시", "LB 점검 2초", ""], ["장애", "02:17:11.1", "web-1 앱"], ["감지(로드밸런서)", "!설정상 ≤ 4초", "!(2초 × 2회)"],
         ["격리", "!재지 않음", ""], ["감지(알림) · 판단", "02:18:28.3", "+77.2초"], ["재생 · 복귀", "02:19:12.3", "해소 +197.2초"]],
  cells: [["u0", U, 0, "부하 없음", null, { n: false }], ["l1", LB, 0, "2대로 나눔"], ["w1", WB, 0, "web-1 · 2"],
          ["o1", OP, 1, "스크립트", "ng"], ["w2", WB, 1, "앱 정지", "ng"],
          ["l2", LB, 2, "점검 실패", "ng"],
          ["l3", LB, 3, "web-1 빼기"], ["w3", WB, 3, "web-2만"],
          ["m1", OB, 4, "탐침 알림"], ["m2", OP, 4, "사람 판단", "un"],
          ["o2", OP, 5, "앱 시작"], ["w4", WB, 5, "web-1 복귀", "ok"], ["l4", LB, 5, "다시 넣기", "ok"]],
  arrows: [["l1", "w1"], ["o1", "w2", { label: "멈춤" }], ["w2", "l2", { label: "점검 결과", left: 1, ldy: -0.17 }], ["w2", "m1", { via: "src", label: "탐침 결과" }],
           ["l2", "l3"], ["l3", "w3", { label: "요청" }], ["o1", "o2", { under: 1 }], ["o2", "w4", { label: "띄움" }], ["w4", "l4"]],
  tags: [{ c: 2, xo: 0.08, l: DB, dy: 0.0, w: 5.0, text: `LB ≤ 4초 (설정상) · 알림 77.2초 = 이 실행 021711\n${sref("alertTune")}의 78.3 · 92.7초 = 다른 실행 (12/1)`, color: C.text1 }],
},
  "처음 시나리오 e: 웹 서버 한 대의 앱이 멈추면 로드밸런서가 그 서버를 빼고 남은 서버로 보내고, 앱이 돌아오면 다시 넣는다. 실행 docs/reports/alerts/20261202-021711-after-fixes의 app-down(지금 알림 설정). HAProxy 설정 ansible/roles/haproxy/templates/(option httpchk GET /healthz, inter 2s fall 2 rise 2). 이 장의 요점: 로드밸런서는 설정상 4초 안에 빼고, 알림은 77초 뒤에 온다. 감지가 두 번 나오므로 괄호로 구분했다: 감지(로드밸런서)와 감지(알림). " + NOTE_LEGEND
  + "⟦n:l1~w1⟧ 평상시: HAProxy가 요청을 웹 두 대에 번갈아 보낸다(roundrobin). 이 알림 훈련에는 부하가 없어 사용자 줄은 '부하 없음'뿐이다. "
  + "⟦n:o1~w2⟧ 장애: 스크립트(alert-drill.sh inject_app_down)가 web-1에서 systemctl stop tiapp으로 Flask 앱만 멈춘다(Nginx는 살아 있다. 02:17:11.130). "
  + "⟦n:l2⟧ 감지(로드밸런서): HAProxy가 2초마다 web-1의 /healthz(앱이 DB까지 닿는지 보는 주소)를 부르고 2번 연속 실패하면 DOWN으로 본다. 설정상 4초 이내(2초 × 2회)이고, 이 실행에서는 재지 않았다(HAProxy 상태 로그를 남기지 않음. 주황 글씨). "
  + "⟦n:l3~w3⟧ 격리: web-1을 빼고 web-2로만 보낸다. 간접 근거는 유지 끝 조회에 로드밸런서 탐침 실패가 없는 것(alerts-at-hold-end-app-down.json). 빠지기 전 요청은 실패할 수 있다. 오른쪽 † 참고 상자의 18건은 다른 실행(docs/reports/patch/20261202-021043-naive, 비우지 않고 재부팅, 초당 10건)의 web-1 값이라 사용자 줄에 넣지 않았다. "
  + "⟦n:m1⟧ 감지(알림): 관측 서버의 탐침(blackbox)이 web-1 /healthz 실패를 보고 vmalert가 ServiceProbeFailed(for 30초)를 내 Alertmanager가 통지한다. 02:18:28.29, 장애 77.2초 뒤(notifications.jsonl). TargetDown(web-1)은 억제. 사람 판단은 재지 않음(주황 글씨). " + NOTE_JUDGE
  + "⟦n:o2~l4⟧ 재생·복귀: 유지 120초 뒤 스크립트가 tiapp을 다시 시작하고(02:19:12.28), HAProxy가 점검 2회 성공 뒤 다시 넣는다(rise 2, 시각은 재지 않음). 해소 통지 02:20:28.30(+197.2초). "
  + "재지 않은 것: HAProxy가 실제로 뺀 시각과 넣은 시각, 앱 정지 때의 사용자 실패(부하 없음), 앱만 멈췄을 때 Nginx가 /healthz에 502를 주는지.");

mark("eFlow");
flowSlide("f", "복구 흐름 f · DB 서버 정지 → 알림 → 재기동", {
  tag: "흐름 f · 처음", sum: ["DB 서버(VM) 꺼짐", "PostgresDown 알림 → VM 다시 켬 → DB 기동"], steps: "장애 감지 재생 검증 복귀", unSteps: "판단",
  gloss: "virsh destroy = VM 전원 강제 끄기",
  cw: [1.1, 1, 1.15, 0.85, 1.05, 1.1],
  cols: [["평상시", "15초마다 수집", ""], ["장애", "02:00:41.8", "VM 끄기"], ["감지", "02:01:39.4", `+${vmAfter.latency}초`],
         ["판단", "!재지 않음", "", true], ["재생", "02:03:12.2", "유지 150초 뒤"], ["검증 · 복귀", "!확인 시각 없음", "해소 +237.6초"]],
  cells: [["u0", U, 0, "부하 없음", null, { n: false }], ["d1", DB, 0, "지표 내보냄"], ["m1", OB, 0, "15초 수집"],
          ["o1", OP, 1, "virsh destroy", "ng"], ["d2", DB, 1, "VM 꺼짐", "ng"], ["w1", WB, 1, "점검 실패", "ng"],
          ["m2", OB, 2, "DB 정지 알림", "ok"],
          ["m3", OP, 3, "사람 판단", "un"],
          ["o2", OP, 4, "VM 켜기"], ["d3", DB, 4, "DB 기동"],
          ["w2", WB, 5, "점검 200", "ok"], ["o3", OP, 5, "확인 끝"], ["m4", OB, 5, "알림 해소", "ok"]],
  tags: [{ c: 2, xo: 0.04, l: OP, dy: 0.01, text: `→ ${sref("zeroGone")}\n(0 ≠ 사라짐)`, color: C.text2 }],
  arrows: [["d1", "m1", { label: "지표" }], ["o1", "d2", { label: "끔" }], ["w1", "d2", { blocked: 1 }], ["d2", "m2", { label: "수집 끊김" }],
           ["o1", "o2", { under: 1 }], ["o2", "d3", { label: "띄움" }], ["d3", "w2", { label: "웹 점검 /healthz", left: 1, ldy: -0.2 }], ["d3", "m4", { label: "수집 재개" }], ["o2", "o3"]],
},
  `처음 시나리오 f: DB 서버(VM) 전체가 꺼지면 원인 알림 PostgresDown이 오는가. 실행 docs/reports/alerts/20261202-020041-dbvm-after-2(규칙을 고친 뒤 두 번째). 고치기 전 20261202-014259-dbvm-before에서는 PostgresDown이 오지 않았다. 지표가 0이 되지 않고 사라졌기 때문이고, 규칙이 ti_pg_up == 0 or up{job="node", role="db"} == 0으로 바뀌었다(${sref("zeroGone")} '지표: 0 ≠ 사라짐'. 알림 칸 아래 꼬리표). ` + NOTE_LEGEND
  + "⟦n:d1~m1⟧ 평상시: VictoriaMetrics가 15초마다 DB 서버의 node exporter에 접속해 지표를 가져간다(연결은 관측 서버가 걸고 데이터는 DB → 관측). 이 훈련에는 부하가 없다. "
  + "⟦n:o1~w1⟧ 장애: 스크립트가 virsh destroy ti-db-1로 VM을 끈다(VM 전원을 강제로 끄는 명령. 전원을 뽑은 것과 같다. 02:00:41.780). 수집기도 함께 꺼진다. 웹 두 대와 로드밸런서의 탐침이 실패한다(ServiceProbeFailed 3건은 억제, alerts-at-hold-end-db-vm-down.json). 점선 ✕는 웹이 DB에 닿지 못하는 길. "
  + `⟦n:m2⟧ 감지: 수집이 끊겨 up == 0 → vmalert PostgresDown(for 15초) → Alertmanager 통지 02:01:39.37, 장애 ${vmAfter.latency}초 뒤(notifications.jsonl). 같은 길로 TargetDown(Fluent Bit 수집 대상)이 02:02:28.30(+106.5초). `
  + "판단은 재지 않음(주황 글씨). " + NOTE_JUDGE + "⟦n:o2~d3⟧ 재생(재기동): 유지 150초 뒤 스크립트가 virsh start ti-db-1(02:03:12.18). PostgreSQL은 충돌 복구를 거쳐 기동한다(스크립트 주석. 로그로 확인하지 않음). "
  + "⟦n:w2~m4⟧ 검증·복귀: DB 기동 뒤 두 갈래가 따로 일어난다. 웹 점검: 스크립트가 web-1 /healthz를 2초마다 불러 200이면 끝낸다(시각은 기록하지 않음, alert-drill.sh restore_db_vm_down). 수집 재개: 관측 서버가 다시 지표를 가져가 TargetDown 해소 02:04:28.31, PostgresDown 해소 02:04:39.37(+237.6초). "
  + "재지 않은 것: 서비스가 돌아온 시각, 잃은 데이터(부하 없음), 사람 판단.");

flowSlide("g", "복구 흐름 g · 매일 복구 검증", {
  tag: "흐름 g · 처음", sum: ["장애 없음 (매일 시험)", "격리 VM에 백업 복원 → 운영 DB와 6항목 대조"], steps: "격리 검증 복원 재생 검증 사후",
  gloss: "키 = 복호화 키 · 계정 = 읽기 전용 · -R(7장)\n표식(canary) = 확인용 한 줄 (backup_canary 표)",
  cw: [0.9, 1.0, 1.1, 1.05, 1.2, 0.95, 1.5],
  // 격리망은 한 영역(4회차): 격리 VM 안의 일(키 설정 · 내려받기 · 복원 · 대조)만 감싼다. 운영 DB(굵은 테두리)는 밖에 있다.
  zones: [{ c0: 3, c1: 5, l0: DB, l1: BT, label: "격리망", lw: 0.8 }],
  cols: [["평상시", "19:30:44", "KST 04:30"], ["격리", "+1.2초 생성", "SSH 46.1초"], ["검증(준비)", "0.6초", "VM 부팅 중"],
         ["복원(키 주입)", "!따로 재지 않음", ""], ["복원 · 재생", "4.4 + 4.2초", "쓰기까지 8.6초"], ["검증(대조)", "1.5초", "전체 61.4초"], ["사후", "판정 → 지표", "마지막에 VM 삭제"]],
  cells: [["u0", U, 0, "서비스 계속", null, { n: false }], ["o1", OP, 0, "타이머"],
          ["o2", OP, 1, "Terraform"], ["m0", OB, 1, "격리 VM", null, { dash: 1 }],
          ["o3", OP, 2, "Ansible"], ["d2", DB, 2, "표식·기준값", null, { db: 1 }], ["t1", BT, 2, "WAL 올림", null, { n: false, xo: 0.3, w: 0.7 }],
          ["s1", BS, 2, "S3 저장소 (pg-backups)", null, { n: false, xo: 0.3, span: 3, w: 0.62 }],
          ["o4", OP, 3, "키 주입"], ["t2", BT, 3, "WAL-G 설정", null, { dash: 1 }],
          ["o5", OP, 4, "SSH -R 터널"], ["t3", BT, 4, "WAL-G 받기", null, { dash: 1 }], ["d3", DB, 4, "복원·재생", null, { dash: 1 }],
          ["o6", OP, 5, "6항목 대조"], ["d4", DB, 5, "6항목 통과", "ok", { dash: 1 }],
          ["o7", OP, 6, "판정", null, { w: 0.42 }], ["m1", OB, 6, "판정 지표", "ok"], ["o8", OP, 6, "VM 삭제", null, { xo: 0.48, w: 0.52 }]],
  tags: [{ c: 3, xo: 0.05, l: WB, dy: 0.08, w: 3.6, text: "키: SSH로 넣음 → /etc/wal-g/env (0640)", color: C.text2 }],
  arrows: [["o1", "o2"], ["o2", "m0"], ["o2", "o3"], ["o3", "d2", { ax: 0.12, label: "넣음", ldy: 0.45 }], ["d2", "t1"], ["t1", "s1"],
           ["o3", "o4"], ["o4", "t2", { ax: 0.75 }], ["o4", "o5"],
           ["o5", "s1", { conn: 1, ax: 0.08 }], ["s1", "o5", { ax: 0.5, label: "백업\n:8080" }], ["o5", "t3", { ax: 0.9, label: "백업\n:18080" }], ["t3", "d3"],
           ["o5", "o6"], ["o6", "d4", { label: "조회", ldy: -0.12 }], ["o6", "o7"], ["o7", "m1", { ax: 0.2 }], ["o7", "o8"]],
},
  "처음 시나리오 g: 매일 최신 백업을 격리 VM에 복원해 운영 DB와 대조한다. 실행 docs/reports/restore-verify/20261202-193044(UTC 19:30:44 = KST 04:30:44, 호스트의 systemd 타이머가 스스로 시작한 첫 실행). 타이머 backup/systemd/ti-restore-verify.timer(OnCalendar 04:30 Asia/Seoul), 서비스는 sg libvirt -c backup/restore-verify.sh, 플레이북 ansible/restore-verify.yml. 장애와 감지 칸이 없고 운영 서비스는 멈추지 않는다. 검증과 복원이 두 번씩 나오므로 괄호로 구분했다. " + NOTE_LEGEND
  + "⟦n:o1⟧ 평상시: 호스트의 타이머가 restore-verify.sh를 부른다. "
  + "⟦n:o2~m0⟧ 격리: 스크립트가 Terraform으로 격리 VM ti-restore-1(192.168.81.10)을 격리망(192.168.81.0/24, 외부 통신 불가)에 만든다(1.2초). 부팅 뒤 SSH가 열리기까지 46.1초. 새 VM은 관측 줄의 점선 상자 '격리 VM 띄움'으로만 표시했다. 회색 영역 하나가 격리망(격리 VM 안의 일)이고, 점선 테두리는 검증 때만 있는 것이다. DB 줄에는 운영 DB(굵은 테두리, 격리망 밖)와 격리 VM의 DB(점선 테두리, 격리망 안)가 함께 있다. 저장소 상자는 하나다(올림과 내려받기가 같은 pg-backups 버킷). "
  + "⟦n:o3~d2⟧ 검증(준비): VM이 부팅하는 동안 Ansible(restore-verify.sh가 부르는 ansible-playbook restore-verify.yml의 첫 플레이)이 운영 DB에 '표식 삽입과 기준값 계산'(건수, 요약값), 'WAL 세그먼트 전환', '해당 WAL이 저장소에 올라갈 때까지 대기'를 한다(0.6초). 표식을 넣는 것은 Terraform이 아니라 Ansible이다. 표식(canary)은 확인용으로 넣는 한 줄이다(주문이 아니라 backup_canary 표에 실행 이름 한 줄). "
  + "⟦n:o4~t2⟧ 복원(키 주입): Ansible이 SSH로 격리 VM에 'WAL-G 환경 파일 배포(읽기 전용 계정)'를 한다. 이 파일에 저장소의 읽기 전용 restore 계정과 백업 복호화 키(WALG_LIBSODIUM_KEY)가 들어간다. 키는 SSH 연결로 격리 VM의 /etc/wal-g/env(권한 0640, ansible/restore-verify.yml)에 들어간다. 이 단계의 시각은 따로 재지 않았다. "
  + "⟦n:o5~d3⟧ 복원·재생: 호스트가 격리 VM에 SSH로 접속하며 -R 18080:192.168.80.31:8080을 건다(ansible_ssh_extra_args, 7장과 같은 방향). 연결은 호스트가 건다: 호스트 → 저장소(회색 꺾쇠), 호스트 → 격리 VM(데이터와 방향이 같아 진한 실선 하나). 격리 VM의 WAL-G가 127.0.0.1:18080으로 요청하면 백업은 저장소(:8080) → 호스트 터널 → 격리 VM(:18080)으로 내려온다. 격리 VM이 저장소에 직접 닿는 길은 없다. "
  + "작업: '터널을 통해 S3 게이트웨이에 닿는지 확인', '최신 백업 내려받기'(4.4초), 'PostgreSQL 시작(WAL 재생 시작)'과 쓰기 가능까지(4.2초, 복원 시작부터 쓰기 가능까지 8.6초). "
  + "⟦n:o6~d4⟧ 검증(대조): Ansible이 격리 VM의 DB를 조회해 검증 1~5와 운영 백업 보호(6항목)를 확인, 모두 통과(1.5초). 파이프라인 전체 61.4초. "
  + "⟦n:o7~o8⟧ 사후: 순서는 판정 → 지표 → VM 삭제다(backup/restore-verify.sh). 스크립트가 리포트 생성기로 판정을 내리고(render_report.py --check), VictoriaMetrics import API로 ti_restore_verify_passed(통과 1, 실패 0)와 마지막 실행 시각을 넣은 뒤(push_metrics) 끝난다. 스크립트가 끝날 때(trap EXIT) 성공·실패와 무관하게 Terraform destroy로 격리 VM을 지운다(cleanup). 실패면 RestoreVerifyFailed(for 0초), 하루 넘게 안 돌면 RestoreVerifyStale. "
  + "실패를 잡는지: 검증기를 일부러 속인 실행(INJECT_FAULT=tamper_row)에서 RestoreVerifyFailed 통지까지 100.3초(다른 실행, alerts/20261201-124909-tuned verify-fail). "
  + "재지 않은 것: 격리 VM 안 단계별 정확한 시각(구간 초만 있다), 키 주입 단계의 시간.");

// ══ 2-2. 추가 복구 시나리오 h~k ═══════════════════════════════════════
// 12/3에 더한 시나리오 넷을 처음 시나리오(a~g)와 따로 묶는다(사용자 요청 12/3). 3회차 약속대로 이름은 흐름 글자 h·i·j·k에 "(추가)"를 붙이고,
// 작업 이름(A~D)은 대응표 장에만 쓴다(h = D, i = A, j = B, k = C). 시나리오마다 결과 장(결과 파일에서 읽은 값, 1회 표시)과 흐름 장(swim)을 둔다.
pres.addSection({ title: "추가 복구 시나리오" }); section = "추가 복구 시나리오";
const tlA = X.tl, tlL = X.tlLatest, zA = tlA.loadgen.zones;
const cutB = X.cut, killB = cutB.beforeKill, fixB = cutB.afterKill;
const tlOf = (wal) => parseInt(wal.slice(0, 8), 16); // WAL 파일 이름의 앞 8자리 = 타임라인
const caseC = Object.fromEntries(X.keyCases.map((c) => [c.case.split("-")[0], c]));
const cfgDb = X.cfg.find((r) => r.target === "db"), cfgLb = X.cfg.find((r) => r.target === "lb");

content("추가 시나리오 h~k: 처음과 무엇이 다른가",
  "처음 시나리오 a~g(12/1~12/2)는 서비스 쪽을 망가뜨리고 복구 도구가 정상으로 일하는지 봤다. 장애는 한 번, 복구도 한 번이었다. 12/3에 더한 추가 시나리오 h~k는 복구하는 쪽 자체를 흔든다. "
  + "그림의 두 줄은 복구 경로다. 위 줄은 DB 복구(Ceph RGW의 백업 → WAL-G가 키로 풀어 내려받음 → PostgreSQL이 재생·승격 → 주문), 아래 줄은 설정 파일 복구(file-backups → Restic → /etc 파일 → 서비스 재시작). 주황 원 글자는 각 시나리오가 흔든 자리다. "
  + "h 설정 파일 파손: DB가 아니라 /etc의 설정 파일 하나가 망가져 Restic으로 되돌린다. i 타임라인 분기 재복구: 복구를 틀린 시각으로 한 뒤 다시 복구한다(복구 결과가 틀린 경우). j 복원 도중 S3 단절: 복구하는 도중에 저장소 길이 끊긴다. k 키 교체 뒤 복구: 백업 암호화 키를 바꾼 뒤 옛 백업과 새 백업을 복원한다. "
  + "아래 칸은 시나리오마다 드러낸 문제(주황)와 고친 것(청록), 실행 횟수다. i는 고친 것이 아니라 새로 넣은 선택지(target_timeline)다. h는 트러블슈팅 010·011, j는 012, k는 013. 모두 1~2회 실행이라 수치는 범위가 아니라 한 번의 값이다. "
  + "작업 이름과의 대응은 대응표 장에 있다(h = D, i = A, j = B, k = C). j·k도 앞의 '공통 아홉 단계' 표에 들어 있다(4회차). j의 실행 수는 자동 6회(고치기 전 3 · 고친 뒤 3) + 수동 1회(†, 시각 자동 기록 없음)다. 래퍼는 restore_command를 감싼 판단 스크립트이고 판단 흐름은 래퍼 판단도 장에 있다. 이 묶음의 흐름 장도 같은 swim 틀과 같은 약속(칸 머리 = 단계 낱말, 검은 원 = 일어난 차례)을 쓴다.");
{ mark("extra");
  const hh = 0.42, cw2 = (CW - 0.3) / 2;
  chip(M, Y0, cw2, hh, "처음 a~g · 서비스 쪽 장애 · 복구 도구는 정상", null, { pt: 15 });
  chip(M + cw2 + 0.3, Y0, cw2, hh, "추가 h~k · 복구하는 쪽을 흔듦", "ng", { pt: 15 });
  const lw = 1.3, aw = 0.55, x0 = M + lw + 0.1, nw = (W - M - x0 - 3 * aw) / 4, nh = 0.62, y1 = 2.62, y2 = 3.84;
  const nx = (k) => x0 + k * (nw + aw);
  [[y1, "DB 복구", [["백업 저장소", "Ceph RGW"], ["백업 도구", "WAL-G · 키로 풂"], ["DB", "PostgreSQL 재생 · 승격"], ["서비스", "주문"]]],
   [y2, "설정 복구", [["백업 저장소", "file-backups"], ["백업 도구", "Restic"], ["설정 파일", "/etc"], ["서비스", "재시작"]]]].forEach(([y, name, ns]) => {
    laneLabel(M, y, lw, nh, name);
    ns.forEach(([t, sub], k) => {
      node(nx(k), y, nw, nh, t, sub, { titlePt: 14, subPt: 12, lineW: k === 2 && y === y1 ? 3 : 1.25 });
      if (k < 3) arrow(nx(k) + nw, y + nh / 2, nx(k + 1), y + nh / 2);
    });
  });
  // 흔든 자리: 주황 원 글자 + 이름표 한 낱말
  const mark1 = (cx, y, letter, label, left) => {
    badge(cx - 0.21, y, letter, C.accent1);
    txt(label, { x: left ? cx - 0.3 - 1.75 : cx + 0.3, y, w: 1.75, h: 0.42, fontSize: 13, bold: true, align: left ? "right" : "left", valign: "middle", color: C.accent1 });
  };
  mark1(nx(0) + nw + aw / 2, y1 - 0.52, "j", "복원 도중 끊김", true);
  mark1(nx(1) + nw / 2, y1 - 0.52, "k", "키 교체 뒤");
  mark1(nx(2) + nw / 2, y1 - 0.52, "i", "틀린 시점 → 다시");
  mark1(nx(2) + nw / 2, y2 - 0.52, "h", "파일 파손");
  // 시나리오마다: 드러낸 것(주황) · 고친 것(청록) · 실행 횟수
  const cards = [
    ["h", "설정 파일 파손", "설정 파일 하나로 서비스 시작 실패", "Restic으로 그 파일만 복원", "대상마다 2회 (lb · db)"],
    ["i", "타임라인 분기 재복구", "틀린 시각으로 복구 → 틀린 TL", "원래 TL을 지정해 다시 복구", "1회 + latest 대조 1회"],
    ["j", "복원 도중 S3 단절", "멈춘 내려받기를 끊으면 반쪽 승격", "래퍼가 복구를 멈춤 → 재시도", `자동 6회(전 3 · 후 3) + 수동 1(†)\n래퍼 = restore_command를 감싼\n판단 스크립트 (→ ${sref("wrapper")})`],
    ["k", "키 교체 뒤 복구", "이력 파일이 옛 키 → 새 키로 시작 못 함", "옛 키 목록으로 다시 시도", "경우마다 1회 (8가지)"],
  ];
  const g = 0.25, cw = (CW - 3 * g) / 4, cy = 4.48;
  cards.forEach(([l, name, ng, ok, n], i) => {
    const x = M + i * (cw + g);
    badge(x, cy, l, C.accent1, 0.38);
    txt(name, { x: x + 0.48, y: cy, w: cw - 0.48, h: 0.38, fontSize: 15, bold: true, valign: "middle", color: C.text1 });
    chip(x, cy + 0.44, cw, 0.56, ng, "ng", { pt: 13 });
    chip(x, cy + 1.06, cw, 0.56, ok, "ok", { pt: 13 });
    txt(n, { x, y: cy + 1.66, w: cw, h: YB - cy - 1.66, fontSize: 12, align: "center", color: C.accent3 });
  });
}

// ── h(추가): 설정 파일 파손 → Restic 복원 ─────────────────────
content("h(추가) · 결과: 설정 파일 복원",
  "추가 시나리오 h(작업 이름 D), 트러블슈팅 010·011. 대상 두 가지: lb = ti-lb-1의 /etc/haproxy/haproxy.cfg 삭제, db = ti-db-1의 /etc/postgresql/16/main/pg_hba.conf 끝에 잘못된 줄. 운영자 실수를 대신해 5초 뒤 서비스를 재시작하면 시작에 실패하고, Restic으로 그 파일 하나만 되돌린 뒤 다시 시작한다. 스크립트 chaos/etc-config-restore.sh lb|db, 정리 docs/reports/config-restore/README.md. 대상마다 2회(상태 점검을 뒤에서 계속 돌린 판. 정상화를 늦게 잡은 첫 판 3회는 뺐다, 트러블슈팅 011). "
  + "막대: Config RTO(파손 → 로드밸런서 /healthz가 5번 연달아 200인 첫 시각)를 구간으로 나눴다(result.json segments_s). 가장 긴 회색 구간 5.7초는 스크립트가 넣은 운영자 지연(OPERATOR_DELAY 5초 + SSH)이다. Restic 복원 자체는 1.3~1.4초다. "
  + `db가 긴 까닭: PostgreSQL이 다시 뜬 뒤에도 로드밸런서가 웹 두 대를 이미 뺐다면 점검 2회 성공(inter 2s rise 2)까지 약 3초를 더 기다린다. lb는 복원 뒤 첫 재시작이 실패했다. haproxy 유닛의 Restart=always가 실패 중 재시작을 거듭해 systemd 시작 횟수 제한에 걸린 것이라, reset-failed 뒤 다시 시작하게 고쳤다(트러블슈팅 010). `
  + `오른쪽: 실패 요청(부하 생성기, 로드밸런서로 초당 5건): lb ${X.cfg.filter((r) => r.target === "lb").map((r) => `${r.load.failed}/${r.load.sent}`).join(", ")}(연결 거부), db ${X.cfg.filter((r) => r.target === "db").map((r) => `${r.load.failed}/${r.load.sent}`).join(", ")}(503). 복원 파일 sha256·소유자·권한 모두 일치, 실행 뒤 smoke ${cfgDb.smoke_after.passed}개 전부 통과, drift 어긋남 0. 알림은 0건이다. 중단이 4~7초라 알림 대기(15·30초)와 수집 주기(15초)보다 짧았다. `
  + "한계: 망가진 파일을 미리 알았다. 사람이 알아채고 복원 명령을 치기까지는 재지 않았다(Config RTO의 대부분이 될 것). 스냅샷 뒤 바뀐 설정은 잃는다(make config로 다시 만드는 길은 재지 않음). restic --include가 상위 디렉터리의 수정 시각도 되돌린다.");
{
  const SEG = [["운영자 지연 (파손 → 재시작)", (s) => s.break_to_restart, "E5E7EB", C.text1], ["감지 → 복원 (재시작 → 복원 시작)", (s) => s.restart_to_detected + s.detected_to_restore_start, THEME.colors.accent4, C.text1],
               ["Restic 복원", (s) => s.restore, THEME.colors.accent2, C.background1], ["재시작", (s) => s.restore_end_to_service_start + s.service_restart_command, THEME.colors.dk2, C.background1],
               ["정상화 (→ 5회 연속 200)", (s) => s.service_end_to_normal, THEME.colors.accent3, C.background1]];
  const lw = 1.9, x0 = M + lw, bw = 4.5, vmax = Math.max(...X.cfg.map((r) => r.config_rto_s)), k = bw / vmax, rh = 0.62, g = 0.22;
  txt("Config RTO 구간 (초, 대상마다 2회)", { x: M, y: Y0 - 0.1, w: 7.5, h: 0.3, fontSize: 14, bold: true, color: C.text1 });
  txt("Config RTO = 파손 → 로드밸런서 /healthz 5회 연속 200", { x: M, y: Y0 + 0.2, w: 7.9, h: 0.28, fontSize: 13, color: C.accent3 });
  X.cfg.forEach((r, i) => {
    const y = Y0 + 0.5 + i * (rh + g);
    txt(`${r.target} · ${r.id.slice(9, 15)}`, { x: M, y, w: lw - 0.15, h: rh, fontSize: 13, bold: true, align: "right", valign: "middle", color: C.text1 });
    let x = x0, sum = 0;
    SEG.forEach(([name, f, fill, tc]) => {
      const v = f(r.segments_s), w = v * k; sum += v;
      cur.addShape(pres.ShapeType.rect, { x, y: y + 0.08, w, h: rh - 0.16, fill: { color: fill }, line: { color: THEME.colors.lt1, width: 0.75 }, objectName: `seg-${++seq}` });
      if (w >= 0.3) txt(v.toFixed(1), { x: x - 0.04, y, w: w + 0.08, h: rh, fontSize: 12, bold: true, align: "center", valign: "middle", color: tc });
      x += w;
    });
    if (Math.abs(sum - r.config_rto_s) > 0.25) // 구간 값이 0.1초 단위로 반올림돼 있어 합이 조금 어긋난다
       fail(`D 구간 합 ${sum.toFixed(1)} ≠ Config RTO ${r.config_rto_s} (${r.id})`);
    // 아래 줄: 실제 중단 = 재시작 → 정상화(운영자 지연을 뺀 값)
    guard(y, rh, "Config RTO 값");
    cur.addText([{ text: `${r.config_rto_s}초`, options: { fontSize: 15, bold: true, color: C.text1, breakLine: true } },
                 { text: `실제 중단 ${(r.config_rto_s - r.segments_s.break_to_restart).toFixed(1)}초`, options: { fontSize: 12, bold: true, color: C.accent3 } }],
      { isTextBox: true, x: x + 0.1, y, w: 1.5, h: rh, margin: 0, valign: "middle", objectName: `rto-${++seq}` });
  });
  // 구간 범례
  const ly = Y0 + 0.5 + 4 * (rh + g) + 0.05;
  let lx = M + 0.2, lyy = ly;
  SEG.forEach(([name, , fill]) => {
    const iw = 0.36 + [...name].reduce((a, ch) => a + chW(ch), 0) * em(12) / 0.95 + 0.1;
    if (lx + iw > 8.5) { lx = M + 0.2; lyy += 0.34; }
    const ly = lyy;
    cur.addShape(pres.ShapeType.rect, { x: lx, y: ly + 0.06, w: 0.3, h: 0.2, fill: { color: fill }, line: { color: THEME.colors.accent4, width: 0.5 }, objectName: `segkey-${++seq}` });
    const w = [...name].reduce((a, ch) => a + chW(ch), 0) * em(12) / 0.95 + 0.1;
    txt(name, { x: lx + 0.36, y: ly, w, h: 0.32, fontSize: 12, valign: "middle", color: C.text1 }); lx += 0.36 + w + 0.18;
  });
  const x = 8.75, w = W - M - x, sh = 1.2, sg = 0.14;
  stat(x, Y0, w, sh, "실패 요청 · lb (연결 거부)", X.cfg.filter((r) => r.target === "lb").map((r) => r.load.failed).join(" · "), "건", `보낸 ${X.cfg.filter((r) => r.target === "lb").map((r) => r.load.sent).join(" · ")}건 중`, null);
  stat(x, Y0 + sh + sg, w, sh, "실패 요청 · db (503)", X.cfg.filter((r) => r.target === "db").map((r) => r.load.failed).join(" · "), "건", `보낸 ${X.cfg.filter((r) => r.target === "db").map((r) => r.load.sent).join(" · ")}건 중`, null);
  stat(x, Y0 + 2 * (sh + sg), w, sh, "파일 sha256 · 권한 일치", `${X.cfg.filter((r) => r.file_check.sha256_match && r.file_check.stat_match).length} / ${X.cfg.length}`, "회", `smoke ${cfgDb.smoke_after.passed}개 통과 · drift 0`, "ok");
  chip(x, Y0 + 3 * (sh + sg), w, YB - Y0 - 3 * (sh + sg), "알림 0건 · 중단 4~7초 < 대기 15 · 30초", null, { pt: 13 }); // 5회차: 잰 값이라 주황 글씨(재지 않음)가 아니다
}

flowSlide("h", "h(추가) · 설정 파일 → Restic 복원", {
  tag: "흐름 h · 추가", sum: ["pg_hba.conf 파손 → DB 재시작 실패", "Restic이 그 파일 하나만 복원 → 재시작"],
  steps: "장애 감지 복원 검증 재생 복귀 사후", unSteps: "판단",
  gloss: "pg_hba.conf = 접속 허용 규칙 파일 · smoke = 상태 확인 21항목",
  cw: [1.1, 1.1, 1.05, 1.05, 1.15, 1.05],
  side: { w: 1.55, items: [{ l0: U, l1: WB, kind: "lim", text: "한계 · --host는\n출처를 보증\n하지 않음" },
                           { l0: DB, l1: BT, kind: "lim", text: "한계 · Restic 계정\n암호 7대 공유" },
                           { l0: BS, l1: OP, kind: "lim", text: "한계 · 기준\nsha256은 파손 전\n기록 · 사고 땐 없음" }] },
  cols: [["평상시", "Restic 스냅샷", "KST 03:07"], ["장애", "02:30:42.2", `재시작 +${cfgDb.segments_s.break_to_restart}초`], ["감지 · 판단", "02:30:48.1", `+${cfgDb.segments_s.restart_to_detected}초`],
         ["복원", "02:30:49.1", `${cfgDb.segments_s.restore}초`], ["검증 → 재생", `대조 ${cfgDb.segments_s.restore_end_to_service_start}초`, `재시작 ${cfgDb.segments_s.service_restart_command}초`], ["복귀 · 사후", "02:30:54.5", `RTO ${cfgDb.config_rto_s}초`]],
  cells: [["u1", U, 0, "요청"], ["l1", LB, 0, "HAProxy"], ["w1", WB, 0, "웹 2대"], ["d1", DB, 0, "PostgreSQL", null, { db: 1 }], ["t1", BT, 0, "Restic /etc"],
          ["s1", BS, 0, "file-backups", null, { n: false }],
          ["o1", OP, 1, "pg_hba 파손", "ng"], ["d2", DB, 1, "재시작 실패", "ng", { db: 1, span: 2 }],
          ["w2", WB, 2, "점검 503", "ng"], ["l2", LB, 2, "2대 DOWN", "ng", { nAs: "w2" }], ["u2", U, 2, "503 응답", "ng", { nAs: "w2" }], ["m1", OB, 2, "알림 0건", "ng"], ["m2", OP, 2, "사람 판단", "un"],
          ["o2", OP, 3, "Restic 복원"], ["s2", BS, 3, "스냅샷", null, { n: false, w: 0.6 }], ["t2", BT, 3, "파일 받기"], ["d3", DB, 3, "파일 되돌림"],
          ["o3", OP, 4, "sha256 대조", "ok"], ["d4", DB, 4, "재시작 성공", "ok", { db: 1 }],
          ["w3", WB, 5, "점검 200", "ok"], ["l3", LB, 5, "2대 복귀", "ok"], ["u3", U, 5, "주문 성공", "ok"], ["o4", OP, 5, "smoke 21개", "ok"]],
  arrows: [["u1", "l1"], ["l1", "w1"], ["w1", "d1"], ["d1", "t1"], ["t1", "s1"], ["o1", "d2", { label: "줄 넣음" }],
           ["w2", "d2", { blocked: 1, ax: 0.5 }], ["w2", "l2", { label: "점검 결과" }], ["l2", "u2", { label: "503" }], ["o1", "o2", { under: 1 }],
           ["o2", "t2", { ax: 0.85, label: "복원 명령" }], ["s2", "t2"], ["t2", "d3"], ["o2", "o3"], ["o3", "d4", { label: "띄움" }],
           ["w3", "d4", { label: "조회", left: 1, ldy: -0.2 }], ["w3", "l3"], ["l3", "u3"], ["o3", "o4"]],
},
  `추가 시나리오 h(처음 시나리오 a~g 뒤 12/3에 더한 것, 작업 이름 D): DB 서버의 설정 파일 pg_hba.conf(누가 DB에 접속할 수 있는지 적은 규칙 파일)가 망가져 PostgreSQL이 다시 뜨지 못할 때 Restic 백업에서 그 파일만 되돌린다. 실행 docs/reports/config-restore/${cfgDb.id}(db 대상 2회 중 첫 번째. 두 번째 20261203-023306-db는 Config RTO 12.1초). `
  + `로드밸런서 대상(haproxy.cfg 삭제, 022436-lb·022724-lb, ${cfgLb.config_rto_s}초)은 그림에 없다(결과 장의 막대). 스크립트 chaos/etc-config-restore.sh db, 정리 docs/reports/config-restore/README.md. 부하는 로드밸런서(192.168.80.51)로 넣었다. ` + NOTE_LEGEND
  + `평상시: 사용자 요청이 HAProxy → 웹 두 대 → PostgreSQL로 간다. 각 VM의 /etc는 매일 03:00 KST Restic이 RGW의 file-backups로 올린다(이 실행이 쓴 스냅샷 ${cfgDb.snapshot.short_id}, 12/3 03:07 KST). 오른쪽 주황 테두리 상자 셋은 한계다(주황 글씨는 '재지 않음' 전용이라 쓰지 않는다): Restic 계정과 암호는 VM 7대(12/3 실행 때는 6대)가 함께 쓴다(VM 사이 분리 없음). restore의 --host ti-db-1은 스냅샷을 고르는 조건일 뿐 그 스냅샷이 정말 그 VM에서 왔다는 것을 보증하지 않는다(같은 계정을 쓰는 다른 VM이 같은 이름으로 올릴 수 있다). 비교 기준 sha256은 실제 사고 때는 없다. `
  + `⟦n:o1~d2⟧ 장애: 스크립트가 pg_hba.conf 끝에 잘못된 줄(hostbroken ...)을 붙인다(02:30:42.242). 이때는 영향이 없다. 파일만 바뀌고 실행 중인 상태는 그대로다. ${cfgDb.segments_s.break_to_restart}초 뒤 운영자 실수를 대신해 systemctl restart를 하면 시작에 실패한다(could not load pg_hba.conf, journal-broken.txt). DB는 감지 칸 동안에도 내려가 있다. `
  + `⟦n:w2~m1⟧ 감지(웹 점검 503 · 로드밸런서 2대 DOWN · 사용자 503은 따로 시각을 재지 않아 차례를 가를 수 없어 같은 번호를 달았다): 웹의 /healthz가 DB에 닿지 못해(점선 ✕) 503을 내고 HAProxy가 웹 두 대를 모두 DOWN으로 보고 사용자는 503을 받는다. 스크립트의 로드밸런서 탐침이 ${cfgDb.segments_s.restart_to_detected}초 뒤 실패를 관측했다(02:30:48.082). 알림은 0건이다. 중단이 4~7초라 for 대기와 수집 주기보다 짧았다(alerts-tail.txt). `
  + `사람 판단(주황 글씨)은 재지 않았다. 스크립트가 ${cfgDb.segments_s.detected_to_restore_start}초 뒤 바로 복원을 시작했다. ` + NOTE_JUDGE
  + `⟦n:o2~d3⟧ 복원: DB 서버의 Restic이 ti-restic restore latest --host ti-db-1 --include <파일> --target /로 그 파일 하나만 받아 되돌린다(02:30:49.099~50.419, ${cfgDb.segments_s.restore}초). `
  + `⟦n:o3~d4⟧ 검증 → 재생: 복원한 파일의 sha256, 소유자, 권한이 원본과 같아야 재기동한다(${cfgDb.segments_s.restore_end_to_service_start}초). 같지 않으면 멈춘다. 그래서 검증이 재생(재기동)보다 먼저다. 비교 기준 sha256은 스크립트가 파손 전에 기록한 값이다(chaos/etc-config-restore.sh 114행 sha_before). 실제 사고 때는 이 값이 없다(오른쪽 한계 상자). systemctl restart 성공(02:30:51.036~53.663, ${cfgDb.segments_s.service_restart_command}초). 실제 중단(재시작 → 정상화)은 lb 3.9초, db 6.4~6.5초(Config RTO에서 운영자 지연 5.7초를 뺀 값, 결과 장의 회색 글씨). `
  + `⟦n:w3~o4⟧ 복귀·사후: 웹이 다시 DB를 조회하고, HAProxy가 점검 2회 성공 뒤 웹 두 대를 다시 넣고, 로드밸런서 /healthz가 5회 연속 200인 첫 시각(02:30:54.468)을 정상화로 본다. Config RTO ${cfgDb.config_rto_s}초(그중 ${cfgDb.segments_s.break_to_restart}초는 운영자 지연으로 넣은 값). 뒤처리로 WAL 보관 재개(${cfgDb.wal_resume.seconds_switch_to_archived}초), smoke(상태 확인 ${cfgDb.smoke_after.passed}항목) 통과, drift 어긋남 0. `
  + `결과: 부하 ${cfgDb.load.sent}건 중 503 ${cfgDb.load.failed}건, 실패 구간 ${cfgDb.load.failure_window_s}초. 재지 않은 것: 사람이 알아채고 복원 명령을 치기까지(Config RTO의 대부분이 될 것), 망가진 파일을 찾는 시간(미리 알고 있었다), make config(Ansible)로 다시 만드는 길.`);

// ── i(추가): 타임라인 분기 재복구 ─────────────────────────────
content("i(추가) · 결과: 타임라인 분기",
  `실행 docs/reports/chaos/20261203-024158-timeline-branch(1회, 2차 복구에 타임라인 ${tlA.second_restore.target_timeline}을 지정). 스크립트 chaos/timeline-branch-drill.sh explicit, 계산 chaos/timeline_report.py, 플레이북 ansible/pitr-restore.yml(-e target_timeline). 작업 이름 A. `
  + `무엇을 했나: 주문 ${num(tlA.orders_deleted_at_fault)}건을 지운 사고(T1 직후 DELETE) 뒤, 일부러 사고 뒤의 시각 T2(T1 + ${tlA.t2_minus_t1_seconds}초)로 1차 복구했다. 틀린 복구다. 그다음 올바른 T1과 원래 타임라인 ${tlA.second_restore.target_timeline}을 지정해 2차 복구했다. 타임라인은 ${tlA.timeline.start} → ${tlA.timeline.after_first}(1차) → ${tlA.timeline.after_second}(2차). `
  + `왼쪽 막대: 부하 생성기가 응답받은 주문을 시각으로 네 구간에 나누고, 2차 복구 뒤 DB에 남은 수를 셌다. T1 전 ${zA.A_before_t1.acked}건은 모두 남았다(손실 ${tlA.lost_acked_before_t1}건). T1 → 1차 복구 사이 ${zA.B_after_t1_before_first_restore.acked}건과 1차 → 2차 정지 사이 ${zA.C_first_restore_to_second_stop.acked}건(틀린 갈래 TL ${tlA.timeline.after_first}에 쓴 주문)은 2차가 T1로 되돌리면서 버려졌다. 설계상 사라지는 것이라 회색이다. 2차 정지 뒤 ${zA.D_after_second_stop.acked}건은 모두 남았다. 지운 ${num(tlA.orders_deleted_at_fault)}건은 모두 돌아왔다. `
  + `오른쪽: 멈춤 → 쓰기 가능 1차 ${tlA.first_restore.timings_seconds.total_until_writable}초, 2차 ${tlA.second_restore.timings_seconds.total_until_writable}초. 서비스 중단 ${tlA.first_restore.service_outage_seconds}초, ${tlA.second_restore.service_outage_seconds}초. `
  + `† 대조 실행 20261203-024519-timeline-branch-latest(다른 실행, 1회): 2차에 타임라인을 지정하지 않았는데도 성공했다(타임라인 ${tlL.timeline.start} → ${tlL.timeline.after_first} → ${tlL.timeline.after_second}, 손실 ${tlL.lost_acked_before_t1}건, ${num(tlL.orders_deleted_at_fault)}건 복귀, 쓰기 가능까지 ${tlL.second_restore.timings_seconds.total_until_writable}초). 틀린 갈래가 T1 뒤(T2)에서 갈라졌기 때문이다(흐름 2/2 장의 결론 상자). `
  + "드러난 것: 1차 복구 뒤 받은 전체 백업이 버려진 갈래의 백업으로 남아 보관 개수(7)를 차지할 수 있다(조치 안 함). 처음 집계가 경계를 플레이북 시작으로 잡아 손실 10건으로 잘못 셌고, DB 정지 시각으로 고쳐 0건이 됐다. 플레이북은 백업의 타임라인을 보지 않고 고른다(미시험 한계).");
{
  const zs = [["T1 전", zA.A_before_t1], ["T1 → 1차 복구", zA.B_after_t1_before_first_restore], [`1차 → 2차 정지 (TL ${tlA.timeline.after_first})`, zA.C_first_restore_to_second_stop], ["2차 정지 뒤", zA.D_after_second_stop]];
  const items = [];
  zs.forEach(([l, z], i) => {
    items.push({ label: `${l} · 응답`, value: z.acked, color: C.accent4, text: `${z.acked}건`, gap: i ? 0.14 : 0 });
    const kept = z.present_after_second === z.acked;
    items.push({ label: "2차 뒤 남음", value: z.present_after_second, color: kept ? C.accent2 : C.accent3, text: kept ? `${z.present_after_second}건 · 손실 0` : `${z.present_after_second}건 · 버림 (설계상)`, textColor: kept ? C.text1 : C.accent3 });
  });
  bars(M, Y0, 7.3, items, { title: "응답받은 주문 → 2차 복구 뒤 남은 수 (1회)", labelW: 3.0, valueW: 2.0, rowH: 0.5 });
  const x = 8.25, w = W - M - x;
  stat(x, Y0, w, 1.2, "T1 전 응답 손실", `${tlA.lost_acked_before_t1} / ${zA.A_before_t1.acked}`, "건", `지운 ${num(tlA.orders_deleted_at_fault)}건 복귀`, "ok");
  // 시간 값마다 기준 꼬리표(4회차 결정 4)
  stat(x, Y0 + 1.3, w, 1.2, "멈춤 → 쓰기 가능", `${tlA.first_restore.timings_seconds.total_until_writable} · ${tlA.second_restore.timings_seconds.total_until_writable}`, "초", "1차 · 2차", null);
  chip(x, Y0 + 2.6, w, 0.62, `서비스 중단 ${tlA.first_restore.service_outage_seconds.toFixed(1)} · ${tlA.second_restore.service_outage_seconds.toFixed(1)}초`, null, { pt: 14, sub: "첫 실패 → 다시 성공 · 1차 · 2차", subPt: 12 });
  chip(x, Y0 + 3.32, w, 0.86, `TL ${tlA.timeline.start} → ${tlA.timeline.after_first} → ${tlA.timeline.after_second}`, null, { pt: 15, sub: `2차 재생한 길: TL ${tlA.second_restore.target_timeline}\nTL = 승격할 때마다 +1, 실행마다 다름`, subPt: 12 });
  refBox(x, Y0 + 4.28, w, YB - Y0 - 4.28, `† latest 대조 (20261203-024519)\n손실 ${tlL.lost_acked_before_t1}건 · ${num(tlL.orders_deleted_at_fault)}건 복귀 · ${tlL.second_restore.timings_seconds.total_until_writable}초`, 13);
}

const i1 = flowSlide("i", "i(추가) · 타임라인 분기 (1/2): 틀린 복구", {
  tag: "흐름 i · 추가", sum: ["주문 전부 DELETE + 틀린 시각 T2로 복구", `TL ${tlA.timeline.after_first}에 틀린 갈래 → 2/2에서 다시 복구`],
  steps: "장애 판단 격리 복원 재생 검증 복귀", unSteps: "감지",
  gloss: "T1 = 삭제 직전 · T2 = 잘못 고른 시각\nTL = 승격마다 +1 (실행마다 다름) · 중단 = 첫 실패→성공",
  cw: [1.5, 0.95, 0.9, 0.85, 1.2, 0.95, 1.1],
  cols: [["평상시", "02:42:01.9", "부하 시작"], ["장애", "02:42:42.4", `T1 · ${tlA.orders_deleted_at_fault}건`], ["판단", "02:42:58.1", `T1 뒤 ${tlA.t2_minus_t1_seconds}초`],
         ["격리", "02:42:58.1", "1차 시작"], ["복원 · 재생", `중단 ${tlA.first_restore.service_outage_seconds.toFixed(1)}초`, `TL ${tlA.timeline.start} → ${tlA.timeline.after_first}`], ["검증", "T1 전 0건", "틀린 복구"], ["복귀", "25초", "버려질 주문"]],
  cells: [["u1", U, 0, "주문 5건/초", null, { w: 0.72 }], ["d1", DB, 0, `TL ${tlA.timeline.start}`, null, { db: 1, w: 0.72 }],
          ["t1", BT, 0, "wal-push", null, { w: 0.72 }], ["s1", BS, 0, "pg-backups", null, { w: 0.72 }],
          ["o1", OP, 1, "T1 · 삭제", "ng"], ["d2", DB, 1, "주문 0건", "ng", { db: 1 }],
          ["o2", OP, 2, "목표 T2", "ng"],
          ["o3", OP, 3, "1차 복구"], ["d3", DB, 3, "중지", null, { db: 1 }],
          ["t2", BT, 4, "WAL-G 받기"], ["s2", BS, 4, "백업 · WAL", null, { n: false, w: 0.72 }], ["d4", DB, 4, `TL ${tlA.timeline.start} → ${tlA.timeline.after_first}`, "ng", { db: 1 }],
          ["o4", OP, 5, "T1 전 0건", "ng"],
          ["u2", U, 6, "새 주문"], ["d5", DB, 6, `TL ${tlA.timeline.after_first}에 씀`, null, { db: 1 }]],
  arrows: [["u1", "d1", { label: "주문 · LB · 웹", ax: 0.5 }], ["d1", "t1", { label: "WAL" }], ["t1", "s1", { label: "백업" }],
           ["o1", "d2", { label: "지움" }], ["o1", "o2"], ["o2", "o3"], ["o3", "d3", { label: "멈춤" }], ["d3", "t2"], ["t2", "s2", { conn: 1, ax: 0.25 }], ["s2", "t2", { ax: 0.75 }], ["t2", "d4"],
           ["o3", "o4"], ["u2", "d5", { label: "LB · 웹 경유", left: 1 }]],
  tags: [{ c: 2, xo: 0.02, l: OB, dy: -0.1, w: 1.85, text: "스크립트가 틀린\n판단(T2)을 대신함", color: C.text2 }],
},
  `추가 시나리오 i(작업 이름 A): 시점 복구(PITR)의 목표 시각을 잘못 골라 한 번 복구한 뒤, 올바른 시각과 원래 타임라인을 지정해 다시 복구한다. 실행 docs/reports/chaos/20261203-024158-timeline-branch(2차 복구에 타임라인 ${tlA.second_restore.target_timeline}을 지정, 1회). 스크립트 chaos/timeline-branch-drill.sh, 플레이북 ansible/pitr-restore.yml(-e target_time=... -e target_timeline=${tlA.second_restore.target_timeline}). 이 장은 1차까지, 다음 장이 2차다. ` + NOTE_LEGEND
  + `타임라인(TL)은 이 DB가 복구·승격할 때마다 1씩 는 번호다('WAL의 일생' 장, 실험을 거듭해 실행마다 다르다). 위쪽 빈 줄의 '타임라인 나무'가 이 훈련의 TL이다: TL ${tlA.timeline.start}에서 T2에 TL ${tlA.timeline.after_first}(1차, 틀림)이, T1에 TL ${tlA.timeline.after_second}(2차, 다음 장)가 갈라진다. 번호는 결과 파일(result.json timeline: start ${tlA.timeline.start}, after_first ${tlA.timeline.after_first}, after_second ${tlA.timeline.after_second})과 같다. `
  + `평상시: 부하가 로드밸런서와 웹을 거쳐 초당 5건 들어오고(부하 시작 02:42:01.9, 화살표 이름표 'LB · 웹'), DB는 타임라인 ${tlA.timeline.start}에 쓰며 WAL은 pg-backups로 간다. `
  + `⟦n:o1~d2⟧ 장애: 스크립트가 T1(삭제 직전 시각)을 기록한 직후 DELETE FROM orders(${tlA.orders_deleted_at_fault}건)를 한다(02:42:42.447). `
  + `⟦n:o2⟧ 판단(잘못된 판단): 사람 대신 스크립트가 사고 뒤의 시각 T2(T1 + ${tlA.t2_minus_t1_seconds}초, 02:42:58.054)를 목표로 고른다. 일부러 틀린 판단을 넣은 것이고 사람의 판단 시간은 재지 않았다. 감지(알림)는 이 훈련에 없다(지난 단계 줄의 주황 글씨). `
  + `⟦n:o3~d3⟧ 격리: 1차 복구(목표 T2, 타임라인 지정 없음)가 DB를 멈추고 현재 데이터를 옆으로 옮긴다. ⟦n:t2~d4⟧ 복원·재생: 같은 백업(..6A_D_..5A, 타임라인 ${tlA.first_restore.backup_timeline})에서 복원하고 T2까지 재생하니 주문이 빈 채로 타임라인 ${tlA.timeline.after_first}이 된다. 시작 02:42:58.055, 주문 재성공 02:43:12.394, 플레이북 끝 02:43:18.476, 중단 ${tlA.first_restore.service_outage_seconds}초(summary.md, restore-1.json). `
  + "⟦n:o4⟧ 검증: T1 전에 만든 주문이 0건이다(orders-before-t1-after-first.txt). 틀린 복구다. "
  + `⟦n:u2~d5⟧ 복귀: 사용자 주문이 로드밸런서와 웹을 거쳐 새 갈래(타임라인 ${tlA.timeline.after_first})에 25초 동안 쓰인다(BRANCH_WRITE 기본 25초). 이 주문은 2차 복구에서 버려진다(설계상, 구간 C ${zA.C_first_restore_to_second_stop.acked}건 중 2차 뒤 0건). `
  + "재지 않은 것: 사람이 틀린 것을 알아채는 시간(스크립트가 바로 조회했다).");
{
  // 타임라인 나무(미니 그림): 위쪽 빈 칸(사용자 · 로드밸런서 · 웹 줄의 2~6열)에 둔다. 선은 가지를 뜻하고 화살촉이 없다.
  const { colX, colW, laneY } = swim.last;
  const x0 = colX(1) + 0.05, x1 = colX(5) + colW(5) - 0.05, y0 = laneY(U) + 0.05, y1 = laneY(WB) + SW.p - 0.06;
  box(x0, y0, x1 - x0, y1 - y0, C.background1, { line: "E5E7EB", lineW: 1 });
  txt("타임라인 나무", { x: x0 + 0.1, y: y0 + 0.04, w: 1.6, h: 0.26, fontSize: 12, bold: true, color: C.accent3 });
  const ym = y0 + (y1 - y0) * 0.55, lx = x0 + 1.75, tx1 = lx + 1.3, tx2 = lx + 2.2, ex = x1 - 2.35;
  const [t0, t1n, t2n] = [tlA.timeline.start, tlA.timeline.after_first, tlA.timeline.after_second];
  txt(`TL ${t0}`, { x: lx - 0.6, y: ym - 0.13, w: 0.55, h: 0.26, fontSize: 13, bold: true, align: "right", color: C.text1 });
  seg(lx, ym, ex, ym, { width: 2.25 });
  txt(`TL ${t0} (원래 · T1 뒤 삭제)`, { x: ex + 0.08, y: ym - 0.13, w: x1 - ex - 0.12, h: 0.26, fontSize: 12, color: C.text2 });
  const up = y0 + 0.34, dn = y1 - 0.2;
  seg(tx2, ym, tx2, up, { width: 2.25, color: THEME.colors.accent1 }); seg(tx2, up, ex, up, { width: 2.25, color: THEME.colors.accent1 });
  txt(`TL ${t1n} · 1차 (T2, 틀림)`, { x: ex + 0.08, y: up - 0.13, w: x1 - ex - 0.12, h: 0.26, fontSize: 12, bold: true, color: C.accent1 });
  // 2차(TL 4)는 다음 장의 일이라 흐리게 그린다(1차와 섞이지 않게)
  seg(tx1, ym, tx1, dn, { width: 1.5, color: THEME.colors.accent4 }); seg(tx1, dn, ex, dn, { width: 1.5, color: THEME.colors.accent4 });
  txt(`TL ${t2n} · 2차 (T1) → 다음 장`, { x: ex + 0.08, y: dn - 0.13, w: x1 - ex - 0.12, h: 0.26, fontSize: 12, color: C.accent4 });
  [[tx1, "T1"], [tx2, "T2"]].forEach(([x, t]) => { dotAt(x, ym, 0.14, THEME.colors.dk2); txt(t, { x: x - 0.45, y: ym - 0.28, w: 0.4, h: 0.24, fontSize: 12, bold: true, align: "right", color: C.text1 }); });
}


flowSlide("i", "i(추가) · 타임라인 분기 (2/2): 다시 복구", {
  tag: "흐름 i · 추가", sum: [`틀린 갈래 TL ${tlA.timeline.after_first}`, `WAL-G + TL ${tlA.second_restore.target_timeline} 지정 → T1 시점의 TL ${tlA.timeline.after_second}`],
  steps: "격리 복원 재생 복귀 사후 검증", // 5회차: 검은 원은 그림마다 1부터 센다(앞 장에서 잇지 않는다)
  gloss: `1/2의 다음 일 · 이력 파일 = 갈라진 곳 기록\nrecovery_target_timeline = 따라갈 TL 지정`,
  cw: [0.9, 1.45, 0.9, 0.9],
  tags: [{ c: 1, xo: 0.03, l: OB, dy: 0.08, w: 4.2, text: "TL = 이 DB가 승격할 때마다 +1 (실행마다 다름)", color: C.text2 }],
  side: { w: 3.4, items: [
    { l0: U, l1: DB, kind: "blank", text: "" },
    { l0: BT, l1: BS, kind: "ref", text: `† 대조 20261203-024519-latest\nTL ${tlL.timeline.start} → ${tlL.timeline.after_first} → ${tlL.timeline.after_second} · 손실 ${tlL.lost_acked_before_t1} · ${tlL.orders_deleted_at_fault}건 복귀` },
    { l0: OB, l1: OP, kind: "un", text: "아래 나무(T1 앞에서 갈라짐)는\n안 해 봄 · 근거: PG 16 문서의\nrecovery_target_timeline" }] },
  cols: [["격리", "02:43:47.3", `T1 · TL ${tlA.second_restore.target_timeline} 지정`], ["복원 · 재생", `TL ${tlA.second_restore.target_timeline}을 따라 T1까지`, `TL ${tlA.timeline.after_first} → ${tlA.timeline.after_second}`],
         ["복귀 · 사후", "02:44:00.6", `중단 ${tlA.second_restore.service_outage_seconds.toFixed(1)}초`], ["검증", `손실 ${tlA.lost_acked_before_t1} / ${zA.A_before_t1.acked}건`, `${tlA.second_restore.orders_created_before_t1_after}건 복귀`]],
  cells: [["o1", OP, 0, "2차 복구 · T1"], ["d1", DB, 0, `TL ${tlA.timeline.after_first} 중지`, null, { db: 1 }],
          ["s1", BS, 1, `재생한 길: TL ${tlA.second_restore.target_timeline}`, null, { n: false }], ["t1", BT, 1, "WAL-G 받기"], ["d2", DB, 1, `DB 상태: TL ${tlA.timeline.after_first} → ${tlA.timeline.after_second}`, "ok", { db: 1 }],
          ["u1", U, 2, "주문 재성공", "ok"], ["t2", BT, 2, "새 전체 백업"], ["s2", BS, 2, `이력 파일 ${tlA.timeline.after_second}`, null, { n: false }],
          ["o2", OP, 3, "대조 · 검사", "ok"], ["d3", DB, 3, `${tlA.second_restore.orders_created_before_t1_after}건 복귀`, "ok", { db: 1 }]],
  arrows: [["o1", "d1", { label: "멈춤" }], ["d1", "t1"], ["t1", "s1", { conn: 1, ax: 0.25 }], ["s1", "t1", { ax: 0.75 }], ["t1", "d2"],
           ["u1", "d2", { hv: 0.85, label: "주문 · 웹" }], ["d2", "t2"], ["t2", "s2"], ["o1", "o2"], ["o2", "d3", { label: "조회" }]],
},
  `추가 시나리오 i의 2차 복구(앞 장에서 이어짐. 차례 번호는 5회차 약속대로 이 그림에서 1부터 다시 센다). 실행 docs/reports/chaos/20261203-024158-timeline-branch. ` + NOTE_LEGEND
  + `타임라인 번호는 결과 파일과 같다: 2차 직전 DB는 TL ${tlA.timeline.after_first}(1차가 만든 틀린 갈래)이고, 2차는 TL ${tlA.second_restore.target_timeline}의 WAL을 따라 T1까지 재생한 뒤 승격해 TL ${tlA.timeline.after_second}가 된다. 그래서 'TL ${tlA.timeline.after_first} → ${tlA.timeline.after_second}'(DB 상태의 변화)와 'TL ${tlA.second_restore.target_timeline}을 따라'(재생한 길)를 따로 적었다. `
  + `⟦n:o1~d1⟧ 격리: 플레이북을 목표 T1, target_timeline=${tlA.second_restore.target_timeline}로 시작한다(02:43:47.316). PostgreSQL을 멈추고 현재 데이터(TL ${tlA.timeline.after_first})를 옆으로 옮긴다(지우지 않는다). `
  + `⟦n:t1~d2⟧ 복원·재생: WAL-G가 같은 백업을 내려받고, TL ${tlA.second_restore.target_timeline}의 WAL을 따라 T1까지 재생한다. 승격하면 TL ${tlA.timeline.after_second}가 된다. `
  + `⟦n:u1⟧ 복귀: 주문이 웹을 거쳐 다시 저장된다(02:44:00.592, 2차 중단 ${tlA.second_restore.service_outage_seconds}초). ⟦n:t2⟧ 사후: 각 복구 뒤 새 타임라인에서 전체 백업(1차 ${tlA.first_restore.timings_seconds.follow_up_full_backup}초, 2차 ${tlA.second_restore.timings_seconds.follow_up_full_backup}초). 저장소에 이력 파일 00000003.history, 00000004.history가 남는다(history-2-after-second.txt). 이력 파일(.history)은 TL이 어디서 갈라졌는지 적은 파일이다. 플레이북 끝 02:44:05.773. `
  + `⟦n:o2~d3⟧ 검증: 스크립트가 DB를 조회해 대조한다. T1 전에 응답받은 ${zA.A_before_t1.acked}건 중 사라진 것 ${tlA.lost_acked_before_t1}건, 지운 ${tlA.orders_deleted_at_fault}건 복귀(summary.md). WAL-G wal-verify의 integrity·timeline 검사 OK(wal-verify-2-after-second.txt). `
  + "칸은 일어난 순서대로 놓았다. 주문이 먼저 돌아오고(복귀) 스크립트의 대조(검증)가 뒤에 온다. "
  + `오른쪽 위 작은 나무 두 개가 결론이다(가로선 = 원래 TL, 주황 꺾은선 = 틀린 갈래, 점 = T1). 타임라인을 지정하지 않으면 PostgreSQL은 가장 최근 타임라인(latest)을 따른다. 대조 실행 20261203-024519-timeline-branch-latest(다른 실행, † 참고)도 성공했다(TL ${tlL.timeline.start} → ${tlL.timeline.after_first} → ${tlL.timeline.after_second}, 손실 ${tlL.lost_acked_before_t1}건, ${tlL.orders_deleted_at_fault}건 복귀). 이번에 latest로도 된 까닭은 1차의 틀린 갈래가 T1보다 뒤(T2)에서 갈라졌기 때문이다. T1까지의 기록은 원래 TL과 틀린 TL이 같은 WAL을 공유한다. `
  + "틀린 갈래가 T1보다 앞에서 갈라졌다면 latest는 그 갈래를 따라가 갈라진 곳부터 T1 사이의 원래 기록을 건너뛸 것이고, 그때는 원래 타임라인을 지정해야 한다. 이 경우는 해 보지 않았다(주황 글씨). "
  + "재지 않은 것: 사람이 틀린 복구를 알아채는 시간, 버려진 갈래에 쓴 주문을 어떻게 처리할지(설계상 사라진다).");

{
  // latest 결론을 글 대신 작은 나무 두 개로(4회차): 틀린 갈래가 T1 뒤에서 갈라짐(이번) / T1 앞에서 갈라짐(가정)
  const { laneY, XR } = swim.last, x0 = XR + 0.15 + 0.1, w = W - M - x0 - 0.1, y0 = laneY(U) + 0.06;
  const row = (y, title, branchAt, res, color, un) => {
    txt(title, { x: x0, y, w, h: 0.24, fontSize: 12, bold: true, color: un ? C.accent1 : C.text1 });
    const lx0 = x0 + 0.1, lx1 = x0 + 1.9, ly = y + 0.52, bx = lx0 + (lx1 - lx0) * branchAt, t1x = lx0 + (lx1 - lx0) * 0.5;
    seg(lx0, ly, lx1, ly, { width: 2 });
    seg(bx, ly, bx, ly - 0.18, { width: 2, color: THEME.colors.accent1 }); seg(bx, ly - 0.18, lx1, ly - 0.18, { width: 2, color: THEME.colors.accent1 });
    dotAt(t1x, ly, 0.12, THEME.colors.dk2);
    txt("T1", { x: t1x - 0.2, y: ly + 0.02, w: 0.4, h: 0.2, fontSize: 12, bold: true, align: "center", color: C.text1 });
    txt(res, { x: lx1 + 0.15, y: ly - 0.3, w: x0 + w - lx1 - 0.15, h: 0.44, fontSize: 12, bold: true, valign: "middle", color });
  };
  row(y0, "이번: 틀린 TL이 T1 뒤에서 갈라짐", 0.75, "latest로도\n같은 길", C.accent2);
  row(y0 + 0.82, "가정: T1 앞에서 갈라짐 (안 해 봄)", 0.25, "TL 지정\n필요", C.accent1, true);
}

// ── j(추가): 복원 도중 S3 단절 ───────────────────────────────
// 4회차 결정 2: 실행 수 = 자동 6회(고치기 전 3 · 고친 뒤 3) + 수동 1회(†, 032636). 대표 흐름도 한 쌍 = 034022(고치기 전) → 035844(고친 뒤).
// 멈춤 기준점 = 차단 → PostgreSQL 내려감. 플레이북 끝을 쓰면 "플레이북 끝 기준" 꼬리표를 단다.
const autoB = [cutB.beforeHold, cutB.beforeAuto, cutB.fetchBefore, cutB.afterHold, cutB.afterKill, cutB.fetchAfter];
const retryB = autoB.map((r) => r.attempt2.seconds_start_to_writable);
if (retryB.some((v) => typeof v !== "number")) throw new Error("j 자동 실행의 재시도 값이 없다");
const autoKill = cutB.beforeAuto; // 034022
const bandJ = (y) => { // "이 그림 = 실행 034022 → 035844" 띠
  txt("이 그림 = 실행 034022 → 035844 (같은 조건: 차단 20.1초 뒤 SIGTERM)", { x: W - M - 6.2, y, w: 6.2, h: 0.26, fontSize: 12, bold: true, align: "right", color: C.text1 });
};
content("j(추가) · 결과: 복원 도중 S3 단절",
  "추가 시나리오 j(작업 이름 B), 트러블슈팅 012. 시점 복구(최신 시점)를 하는 도중에 DB 서버(ti-db-1)의 iptables에 백업 저장소(S3 :8080)로 가는 패킷을 버리는 규칙(DROP)을 넣었다(chaos/mid-restore-cut.sh). 실행 이름의 replay = WAL 재생 중 단절, fetch = 백업 내려받기 중 단절, kill = 멈춘 wal-fetch에 SIGTERM. "
  + "실행 수는 자동 6회(고치기 전 3 · 고친 뒤 3) + 수동 1회(†)다. 고치기 전 030304(그대로 둠), 034022(20초 뒤 SIGTERM), 040147(내려받기 중). 고친 뒤 035439(그대로 둠), 035844(20초 뒤 SIGTERM), 040810(내려받기 중). 수동 032636은 고치기 전에 스크립트 1번 + 손 4번으로 SIGTERM을 보낸 실행이고 시각을 자동으로 기록하지 않아 막대에 넣지 않았다(오른쪽 † 상자). 조건마다 1회다. "
  + "사전 확인(docs/reports/chaos/20261203-mid-restore-cut-probe): wal-g wal-fetch는 저장소에 닿지 못하면 스스로 끝나지 않는다(관찰한 최장 418초). SIGTERM을 받으면 종료 코드 1로 끝나는데, PostgreSQL은 restore_command가 0이 아닌 값으로 끝나면 '그 WAL은 없다'로 보고 복구를 끝내 승격한다. "
  + `막대의 기준점(4회차): 차단 → PostgreSQL 내려감(복구 멈춤). 고친 뒤 그대로 둔 실행 ${cutB.afterHold.attempt1.seconds_cut_to_postmaster_gone}초, 20초 뒤 끊은 실행 ${fixB.attempt1.seconds_cut_to_postmaster_gone}초. PostgreSQL이 내려가지 않은 실행은 다른 기준점을 꼬리표로 달았다: 고치기 전 20초 뒤 끊은 034022는 '차단 → 반쪽 쓰기 가능' ${autoKill.attempt1.seconds_cut_to_writable}초(손실 0건이었지만 반쪽 승격), 그대로 둔 030304는 '플레이북 끝 기준' ${cutB.beforeHold.attempt1.seconds_cut_to_attempt_end}초(그동안 DB는 복구 중으로 멈춰 안전), 내려받기 중 단절 두 실행은 300초 제한으로 '플레이북 끝 기준' ${cutB.fetchBefore.attempt1.seconds_cut_to_attempt_end}초에 실패(남은 한계). 막대는 400초에서 잘랐다. `
  + `오른쪽 위: 차단을 푼 뒤 같은 플레이북의 재시도(2차 시작 → 쓰기 가능) ${Math.min(...retryB)}~${Math.max(...retryB)}초, 자동 6회(${retryB.join(", ")}). 최종 손실은 자동 6회 모두 0건. † 032636(수동): 차단 ${killB.seconds_cut_to_writable}초 뒤 반쪽 승격(TL ${killB.attempt1.after.timeline}), 응답받은 주문 ${killB.attempt1.after.lost_acked.length}건 손실, 스크립트의 되돌리기가 실패해 target_timeline=${killB.start_timeline}로 손으로 다시 복구해 ${killB.attempt3_manual.total_until_writable}초 만에 쓰기 가능(TL ${killB.attempt3_manual.timeline}), 손실 ${killB.attempt3_manual.lost_acked}건. SIGTERM 다섯 번은 이 실행에서 스크립트 1번 + 손 4번이었다(034022의 다섯 번은 감시 루프가 자동으로 보냈다). `
  + `아래 띠는 종료 코드의 뜻이다. 래퍼가 받은 값을 어떻게 바꾸는지는 ${sref("wrapper")}의 판단도.`);
{ mark("cut");
  const CAP = 400;
  const runs = [
    ["전 · 그대로", "030304", cutB.beforeHold.attempt1.seconds_cut_to_attempt_end, "플레이북 끝 기준\nDB는 복구 중으로 멈춤 (안전)", C.accent4],
    ["전 · 20초 뒤 끊음", "034022", autoKill.attempt1.seconds_cut_to_writable, "차단 → 반쪽 쓰기 가능\n반쪽 승격 · 손실 0", C.accent1],
    ["전 · 내려받기 중", "040147", cutB.fetchBefore.attempt1.seconds_cut_to_attempt_end, "플레이북 끝 기준\n300초 제한 실패", C.accent4],
    ["후 · 그대로", "035439", cutB.afterHold.attempt1.seconds_cut_to_postmaster_gone, "PG 내려감 · 원본 보존", C.accent2],
    ["후 · 20초 뒤 끊음", "035844", fixB.attempt1.seconds_cut_to_postmaster_gone, "PG 내려감 · 원본 보존", C.accent2],
    ["후 · 내려받기 중", "040810", cutB.fetchAfter.attempt1.seconds_cut_to_attempt_end, "플레이북 끝 기준\n300초 제한 실패", C.accent4],
  ];
  const items = runs.map(([l, id, v, t, color], i) => ({ label: l, sub: id, value: Math.min(v, CAP), color, text: `${v}초${v > CAP ? " (잘림)" : ""} · ${t}`, gap: i === 3 ? 0.16 : 0, textColor: color === C.accent1 ? C.accent1 : C.text1 }));
  bars(M, Y0, 8.1, items, { title: "차단 → PG 내려감 (초) · 자동 6회 (전 3 · 후 3)", labelW: 1.9, valueW: 3.3, rowH: 0.6, max: CAP, fixedValue: true });
  const x = 8.95, w = W - M - x;
  stat(x, Y0, w, 1.35, "해제 뒤 재시도", `${Math.min(...retryB)}~${Math.max(...retryB)}`, "초", "자동 6회 · 2차 시작 → 쓰기 가능", "ok");
  stat(x, Y0 + 1.45, w, 1.1, "최종 손실 · 자동 6회", "0", "건", null, "ok");
  refBox(x, Y0 + 2.65, w, YB - 0.45 - Y0 - 2.65, `† 수동 1회 032636 (시각 자동 기록 없음)\n차단 → 반쪽 승격 ${killB.seconds_cut_to_writable}초 · 주문 ${killB.attempt1.after.lost_acked.length}건 손실\nSIGTERM 5번 = 스크립트 1 + 손 4\ntarget_timeline=${killB.start_timeline} 재복구 ${killB.attempt3_manual.total_until_writable}초\n→ TL ${killB.attempt3_manual.timeline} · 손실 ${killB.attempt3_manual.lost_acked}`, 12);
  exitBand(YB - 0.34);
}

flowSlide("j", "j(추가) · S3 단절 (1/2): 고치기 전 · 034022", {
  tag: "흐름 j · 추가", sum: ["복원 도중 DB 서버 → S3 차단 + 멈춘 내려받기를 끊음", `반쪽 승격 TL ${autoKill.start_timeline + 1} → 해제 뒤 TL ${autoKill.attempt2.target_timeline} 지정해 다시 복구`],
  steps: "장애 판단 재생 복원 재생 검증", unSteps: "감지",
  gloss: "이 그림 = 실행 034022 → 035844\nSIGTERM = 끝내라는 신호 · 승격 = 쓰기 가능해짐",
  cw: [0.92, 0.95, 1.15, 1.4, 1.2, 0.8],
  side: { w: 1.3, items: [{ l0: U, l1: OP, kind: "ref", text: `† 수동 032636\n시각 기록 없음\n반쪽 승격\n${killB.seconds_cut_to_writable}초\n주문 ${killB.attempt1.after.lost_acked.length}건 손실\nSIGTERM 5번\n= 스크립트 1\n+ 손 4\nTL ${killB.start_timeline} 지정\n재복구 ${killB.attempt3_manual.total_until_writable}초\nTL ${killB.attempt3_manual.timeline} · 손실 0` }] },
  tags: [{ c: 2, xo: 0.03, l: WB, dy: 0.08, w: 5.0, text: "SIGTERM 5번 = 감시 루프가 자동으로 (이 실행 034022)", color: C.text2 },
         { c: 3, xo: 0.03, l: OB, dy: 0.08, w: 3.7, text: `플레이북 끝 기준 ${autoKill.attempt1.seconds_cut_to_attempt_end}초 (전체 백업 실패)`, color: C.text2 }],
  cols: [["평상시", `TL ${autoKill.start_timeline}`, "복구 중"], ["장애", "03:42:07.7", "+0초 DROP"], ["판단", `+${autoKill.attempt1.seconds_cut_to_sigterm}초~`, `SIGTERM ×${autoKill.attempt1.sigterm_count} 자동`],
         ["재생", `+${autoKill.attempt1.seconds_cut_to_writable}초 반쪽 승격`, `TL ${autoKill.start_timeline} → ${autoKill.start_timeline + 1}`], ["복원 · 재생", `재시도 ${autoKill.attempt2.seconds_start_to_writable}초`, `TL ${autoKill.attempt2.target_timeline} 지정`],
         ["검증", `손실 ${autoKill.orders.lost_after_final}건`, `${autoKill.orders.acked_by_loadgen}건 중`]],
  cells: [["d0", DB, 0, "재생 중", null, { db: 1 }], ["t0", BT, 0, "wal-fetch"], ["s0", BS, 0, "pg-backups"], ["o0", OP, 0, "복구 중"],
          ["o1", OP, 1, "DROP 규칙", "ng"], ["d1", DB, 1, "DROP · 멈춤", "ng", { n: false }], ["s1", BS, 1, "무응답", "ng", { n: false, xo: 0.42, w: 0.58 }],
          ["o2", OP, 2, `SIGTERM ×${autoKill.attempt1.sigterm_count}`, "ng"], ["t2", BT, 2, "종료 1 = 없음", "ng"],
          ["d3", DB, 3, `반쪽 승격 TL ${autoKill.start_timeline + 1}`, "ng", { db: 1 }], ["o3", OP, 3, "성공 처리 · 지움", "ng"],
          ["o4", OP, 4, "해제 · 재복구"], ["s4", BS, 4, "백업 · WAL", null, { n: false, w: 0.7 }], ["t4", BT, 4, "WAL-G 받기"], ["d4", DB, 4, `TL ${autoKill.start_timeline + 1} → ${tlOf(autoKill.orders.after_final.walfile)}`, "ok", { db: 1 }],
          ["o5", OP, 5, "대조", "ok"], ["u5", U, 5, "손실 0건", "ok"]],
  arrows: [["s0", "t0", { ax: 0.5 }], ["t0", "d0"],
           ["o1", "d1", { label: "규칙 넣음", ax: 0.2 }], ["d1", "s1", { blocked: 1, ax: 0.1 }], ["o1", "o2"],
           ["o2", "t2", { label: "끊음" }], ["t2", "d3", { hv: 0.3 }], ["d3", "o3", { ax: 0.85 }], ["o3", "o4"],
           ["o4", "t4", { ax: 0.85 }], ["s4", "t4", { ax: 0.5 }], ["t4", "d4"], ["o4", "o5"], ["o5", "u5", { label: "조회" }]],
},
  `추가 시나리오 j(작업 이름 B)의 고치기 전 판. 대표 흐름도 한 쌍(4회차 결정)은 고치기 전 034022와 고친 뒤 035844이고 둘 다 같은 조건(차단 20.1초 뒤 SIGTERM)이다. 이 장은 docs/reports/chaos/${autoKill.id}(자동 실행 1회, summary.md · result.json). 플레이북은 고치기 전 판(restore_command = walg wal-fetch "%f" "%p"). ` + NOTE_LEGEND
  + `평상시: 최신 시점 복구 플레이북(pitr-restore)이 DB를 멈추고 백업을 받은 뒤 PostgreSQL이 restore_command(wal-fetch)로 WAL을 받아 재생하는 중이다. 시작 TL ${autoKill.start_timeline}, 기준점 주문 ${num(autoKill.orders.reference.orders)}건, 부하가 응답받은 주문 ${autoKill.orders.acked_by_loadgen}건(부하는 복구 전에 멈췄다). `
  + "⟦n:o1~s1⟧ 장애: 스크립트가 DB 서버(ti-db-1)의 iptables OUTPUT에 'S3 게이트웨이 :8080으로 가는 패킷 DROP' 규칙을 넣는다(03:42:07.7). 그래서 막힌 길(점선 ✕)은 DB 서버 → 저장소이고, DB 서버 안의 wal-fetch가 마지막 세그먼트에서 멈춘다. wal-g는 스스로 끝나지 않는다. "
  + `⟦n:o2~t2⟧ 판단: 사람 대신 스크립트의 감시 루프가 차단 ${autoKill.attempt1.seconds_cut_to_sigterm}초 뒤부터 멈춘 wal-fetch에 SIGTERM을 자동으로 ${autoKill.attempt1.sigterm_count}번 보냈다(...E3, ...E3, ...E2, 0000000A.history, 00000009.history. 끝 처리 단계마다 다시 멈췄다). wal-g는 종료 코드 1로 끝나고 PostgreSQL은 이를 '그 WAL은 없다'로 받는다. `
  + `⟦n:d3~o3⟧ 재생(반쪽 승격): 차단 ${autoKill.attempt1.seconds_cut_to_writable}초 뒤 반쪽 데이터로 승격해 TL ${autoKill.start_timeline + 1}이 된다(state-1-after-first.json의 WAL 파일 0000000A...). 고치기 전 플레이북은 이를 성공으로 보고 이전 복구 때 옮겨 둔 디렉터리(main.before-restore-20261203-033846)를 지웠고, 이어서 '새 타임라인에서 전체 백업 실행'이 차단 때문에 실패해 플레이북은 차단 ${autoKill.attempt1.seconds_cut_to_attempt_end}초 뒤 실패로 끝났다(restore-1.log). 이 실행은 마지막 세그먼트에 표식만 있어 반쪽 DB에서도 응답받은 주문이 빠지지 않았다(손실 0, 운). `
  + `⟦n:o4~d4⟧ 복원·재생(재시도): 차단을 풀고 기준점 시각과 target_timeline=${autoKill.attempt2.target_timeline}을 주어 다시 복구했다. 2차 시작 → 쓰기 가능 ${autoKill.attempt2.seconds_start_to_writable}초, TL ${autoKill.start_timeline + 1} → ${tlOf(autoKill.orders.after_final.walfile)}(DB 상태), 재생한 길은 TL ${autoKill.attempt2.target_timeline}. ⟦n:o5~u5⟧ 검증: 응답받은 ${autoKill.orders.acked_by_loadgen}건 중 손실 ${autoKill.orders.lost_after_final}건, 주문 ${num(autoKill.orders.after_final.orders)}건(기준점과 같음). `
  + `오른쪽 † 참고: 수동 실행 032636(같은 고치기 전 판, 시각을 자동으로 기록하지 않음). 차단 ${killB.seconds_cut_to_writable}초 뒤 반쪽 승격, 응답받은 주문 ${killB.attempt1.after.lost_acked.length}건(${killB.attempt1.after.lost_acked.join(", ")}) 손실, 반쪽 갈래의 이력 파일(00000008.history)이 저장소에 올라갔다. 스크립트의 되돌리기(기준점 시각 지정)는 실패했고 손으로 target_timeline=${killB.start_timeline}을 주어 다시 복구해 ${killB.attempt3_manual.total_until_writable}초에 쓰기 가능, TL ${killB.attempt3_manual.timeline}, 손실 ${killB.attempt3_manual.lost_acked}건. 그 실행의 SIGTERM 다섯 번은 스크립트 1번 + 손 4번이다. `
  + "재지 않은 것: 사람이 알림을 받고 끊기로 판단하는 시간(감지), 차단을 REJECT로 했을 때(DROP만 해 봄).");
mark("cutFlow");

const b2tl = tlOf(fixB.orders.after_final.walfile);
flowSlide("j", "j(추가) · S3 단절 (2/2): 고친 뒤 · 035844", {
  tag: "흐름 j · 추가", sum: ["복원 도중 DB 서버 → S3 차단 + 멈춘 내려받기를 끊음", "래퍼가 126 → PG가 복구를 멈춤 → 해제 뒤 재시도"],
  steps: "장애 판단 격리 복원 재생 검증", unSteps: "감지",
  gloss: `이 그림 = 실행 034022 → 035844\n래퍼 = restore_command 감싼 판단 (→ ${sref("wrapper")})`,
  cw: [0.82, 1.0, 1.1, 1.7, 1.2, 0.9],
  cols: [["평상시", `TL ${fixB.start_timeline}`, "복구 중"], ["장애", "04:00:30.5", "+0초 DROP"], ["판단", `+${fixB.attempt1.seconds_cut_to_sigterm}초`, `SIGTERM ${fixB.attempt1.sigterm_count}번`],
         ["격리", `PG 내려감 +${fixB.attempt1.seconds_cut_to_postmaster_gone}초`, `플레이북 끝 기준 ${fixB.attempt1.seconds_cut_to_attempt_end}초`],
         ["복원 · 재생", "해제 뒤 재시도", `${fixB.attempt2.seconds_start_to_writable}초 · latest`], ["검증", `손실 ${fixB.orders.lost_after_final}건`, `전체 ${fixB.seconds_attempt1_start_to_final_writable}초`]],
  cells: [["d0", DB, 0, "재생 중", null, { db: 1 }], ["t0", BT, 0, "래퍼"], ["s0", BS, 0, "pg-backups"], ["o0", OP, 0, "복구 중"],
          ["o1", OP, 1, "DROP 규칙", "ng"], ["d1", DB, 1, "DROP · 멈춤", "ng", { n: false }], ["s1", BS, 1, "무응답", "ng", { n: false, xo: 0.42, w: 0.58 }],
          ["o2", OP, 2, "SIGTERM ×1", "ng"], ["t2", BT, 2, "래퍼 1 → 126", "ok"],
          ["d3", DB, 3, "복구 중단 · 승격 없음", "ok", { db: 1 }], ["o3", OP, 3, "실패 · 원본 보존", "ok"],
          ["o4", OP, 4, "해제 · 재시도"], ["s4", BS, 4, "백업 · WAL", null, { n: false, w: 0.6 }], ["t4", BT, 4, "WAL-G 받기"], ["d4", DB, 4, `TL ${fixB.start_timeline} → ${b2tl}`, "ok", { db: 1 }],
          ["o5", OP, 5, "대조", "ok"], ["u5", U, 5, "손실 0건", "ok"]],
  arrows: [["s0", "t0", { ax: 0.5 }], ["t0", "d0"],
           ["o1", "d1", { label: "규칙 넣음", ax: 0.2 }], ["d1", "s1", { blocked: 1, ax: 0.1 }], ["o1", "o2"],
           ["o2", "t2", { label: "끊음" }], ["t2", "d3", { hv: 0.3 }], ["d3", "o3", { ax: 0.85 }], ["o3", "o4"],
           ["o4", "t4", { ax: 0.85 }], ["s4", "t4", { ax: 0.5 }], ["t4", "d4"], ["o4", "o5"], ["o5", "u5", { label: "조회" }]],
},
  `추가 시나리오 j의 고친 뒤 판. 실행 docs/reports/chaos/${fixB.id}(자동 1회, 앞 장 034022와 같은 조건: 재생 중 단절 + 차단 20.1초 뒤 SIGTERM). ` + NOTE_LEGEND
  + "고친 것(트러블슈팅 012): restore_command를 래퍼 /usr/local/bin/ti-wal-restore로 감쌌다(ansible/roles/walg/files/ti-wal-restore, 제한 walg_wal_fetch_timeout 60초). 받은 값 → 돌려준 값은 다음 장의 판단도. PostgreSQL은 125보다 큰 값을 받으면 복구를 중단한다. 플레이북(ansible/pitr-restore.yml)도 PostgreSQL이 내려가면 바로 실패하고, 최신 시점 복구면 저장소의 마지막 WAL을 미리 적어 두고 승격 위치가 그보다 앞이면 실패한다. "
  + `평상시: TL ${fixB.start_timeline}, 기준점 주문 ${num(fixB.orders.reference.orders)}건, 복구 중. ⟦n:o1~s1⟧ 장애: 앞 장과 같이 DB 서버의 iptables에 DROP 규칙을 넣고(04:00:30.5), 막힌 길은 DB 서버 → 저장소다. `
  + `⟦n:o2~t2⟧ 판단: 차단 ${fixB.attempt1.seconds_cut_to_sigterm}초 뒤 스크립트가 SIGTERM을 1번 보낸다. wal-g는 1로 끝나고, 이때는 옛 키 목록이 없어(k 때 더함) 래퍼가 1을 곧바로 126으로 바꾼다. `
  + `⟦n:d3~o3⟧ 격리(복구 멈춤): 끊은 지 ${fixB.attempt1.seconds_sigterm_to_postmaster_gone}초 뒤, 차단부터 ${fixB.attempt1.seconds_cut_to_postmaster_gone}초에 PostgreSQL이 복구를 멈추고 내려간다(이 값이 4회차의 멈춤 기준점). 반쪽 데이터로 승격하지 않는다. 플레이북은 차단 ${fixB.attempt1.seconds_cut_to_attempt_end}초에 실패로 끝나고(플레이북 끝 기준) 원래 데이터 디렉터리는 남는다. PostgreSQL 로그는 126을 'command not executable'로 적는다(이름이 오해를 부름). `
  + `⟦n:o4~d4⟧ 복원·재생(재시도): 차단을 풀고 같은 플레이북을 다시 돌리면 ${fixB.attempt2.seconds_start_to_writable}초에 쓰기 가능(TL ${fixB.start_timeline} → ${b2tl}, 타임라인 지정 없이 latest). 1차 시작부터 ${fixB.seconds_attempt1_start_to_final_writable}초. ⟦n:o5~u5⟧ 검증: 응답받은 ${fixB.orders.acked_by_loadgen}건 중 손실 ${fixB.orders.lost_after_final}건, 표식(canary) 있음. `
  + `다른 조건(결과 장의 막대): 그대로 둔 단절 ${cutB.afterHold.id}는 60초 제한에 걸려 차단 ${cutB.afterHold.attempt1.seconds_cut_to_postmaster_gone}초에 PG가 내려감(플레이북 끝 기준 ${cutB.afterHold.attempt1.seconds_cut_to_attempt_end}초), 재시도 ${cutB.afterHold.attempt2.seconds_start_to_writable}초. 내려받기 중 단절 ${cutB.fetchAfter.id}는 300초 제한(플레이북 끝 기준 ${cutB.fetchAfter.attempt1.seconds_cut_to_attempt_end}초) 뒤 실패, 재시도 ${cutB.fetchAfter.attempt2.seconds_start_to_writable}초. 로드밸런서 줄의 띠는 종료 코드 범례다(이 시나리오는 로드밸런서를 쓰지 않아 빈 줄). `
  + "재지 않은 것·한계: 각 1회, DROP만. 마지막 WAL 확인은 승격 뒤라 그사이 이력 파일이 올라갈 수 있다(미시험). 내려받기 중 단절은 여전히 300초를 기다린다. 60초는 지금 WAL 크기 기준. 버려진 갈래의 백업·이력 파일은 정리하지 않았다.");

{ // j 2/2: 종료 코드 범례 띠를 빈 줄(로드밸런서)에 둔다
  const { colX, colW, laneY } = swim.last;
  exitBand(laneY(LB) + 0.05, colX(0), colX(4) + colW(4) - colX(0));
  txt("이 실행: wal-g 1 → 래퍼 126 (옛 키 목록 없음)", { x: colX(0), y: laneY(WB) + 0.08, w: 5, h: 0.26, fontSize: 12, bold: true, color: C.accent3 });
}

// 래퍼 판단도(4회차 결정 6): 받은 값(wal-g 종료 코드) → 돌려준 값(PostgreSQL에게). 코드 ansible/roles/walg/files/ti-wal-restore.
content("restore_command 래퍼: 받은 값 → 돌려준 값",
  "래퍼 ti-wal-restore는 PostgreSQL의 restore_command를 감싼 판단 스크립트다(ansible/roles/walg/files/ti-wal-restore). PostgreSQL은 restore_command가 0이 아닌 값으로 끝나면 '그 WAL은 없다'로 보고 최신 시점 복구라면 그 자리에서 복구를 마치고 승격한다. 저장소에 닿지 못한 것도 똑같이 받아들여 반쪽 데이터로 조용히 성공할 수 있어서, 받은 값을 나눠 돌려준다. "
  + "왼쪽 칸은 래퍼가 받은 값(wal-g wal-fetch의 종료 코드), 오른쪽 칸은 PostgreSQL에게 돌려준 값과 PostgreSQL이 하는 일이다. 0(받음) → 0. 74(저장소에 그 파일이 없음) → 1: WAL의 정상적인 끝이라 PostgreSQL이 복구를 마친다. "
  + "1(키가 다름, SIGTERM으로 끊김 등 원인을 알 수 없음) → 옛 키 목록(/etc/wal-g/keyring)이 있으면 그 안의 키로 한 번씩 다시 해 본다. 하나라도 되면 0, 모두 실패하면 126. 그 밖의 값(124 = 제한 시간 초과로 timeout이 끊음, 137 = 128 + 9 = 10초 뒤 강제 종료 등) → 126. PostgreSQL은 125보다 큰 값을 받으면 복구를 중단한다. 그래서 126은 청록(안전한 중단)으로 칠했다. "
  + "옛 키로 다시 해 보는 갈래는 k(키 교체, 트러블슈팅 013, 커밋 0a45fe1) 때 더한 것이다. j 실행 때는 이 갈래가 없어서 1이 곧바로 126이 됐다. 제한 시간은 walg_wal_fetch_timeout(60초). 아래 띠는 종료 코드 범례이고 j·k 장과 같다.");
{ mark("wrapper");
  const lx = M, lw = 3.3, mx = lx + lw + 0.7, mw = 3.4, rx = mx + mw + 0.7, rw = W - M - rx, rh = 0.85, g = 0.17, y0 = Y0 + 0.42;
  head(lx, Y0, lw, "받은 값 · wal-g 종료 코드"); head(rx, Y0, rw, "돌려준 값 · PostgreSQL이 하는 일");
  const ys = [0, 1, 2, 3].map((i) => y0 + i * (rh + g)), cy = (k) => ys[k] + rh / 2;
  node(lx, ys[0], lw, rh, "0", "받음", { titlePt: 18, subPt: 13 });
  node(lx, ys[1], lw, rh, "1", "키 다름 · 끊김 등 원인 불명", { titlePt: 18, subPt: 13 });
  node(lx, ys[2], lw, rh, "그 밖 (124 · 137 등)", "124 시간 초과 · 137 강제 종료", { titlePt: 17, subPt: 13 });
  node(lx, ys[3], lw, rh, "74", "저장소에 그 파일이 없음", { titlePt: 18, subPt: 13 });
  node(rx, ys[0], rw, rh, "0", "그 WAL을 재생", { titlePt: 18, subPt: 13 });
  chip(rx, ys[1], rw, ys[2] - ys[1] + rh, "126 · 안전한 중단", "ok", { sub: "125보다 큼 → PostgreSQL이 복구를 중단\n반쪽 데이터로 승격하지 않음", pt: 18, subPt: 13 });
  node(rx, ys[3], rw, rh, "1", "WAL의 정상적인 끝 → 복구를 마침", { titlePt: 18, subPt: 13 });
  // 가운데: 옛 키 목록 갈래(k 때 더함, 점선 테두리 = 있을 때만)
  const aw = 1.45, bxx = mx + mw - aw;
  node(mx, ys[1], aw, rh, "옛 키 목록?", "keyring · k 때 더함", { titlePt: 14, subPt: 12, dash: true });
  node(bxx, ys[1], aw, rh, "키마다 다시", "하나라도 되면", { titlePt: 14, subPt: 12, dash: true });
  arrow(lx + lw, cy(0), rx, cy(0));
  arrow(lx + lw, cy(1), mx, cy(1));
  arrow(mx + aw, cy(1), bxx, cy(1), "있음");
  elbow([[bxx + aw / 2, ys[1]], [bxx + aw / 2, cy(0) + 0.18], [rx, cy(0) + 0.18]]);
  txt("되면 0", { x: bxx + aw / 2 + 0.08, y: ys[1] - 0.3, w: 1.0, h: 0.26, fontSize: 12, color: C.accent3 });
  arrow(bxx + aw, cy(1), rx, cy(1), "모두 실패", { lx: bxx + aw - 0.1, lw: rx - bxx - aw + 0.2 });
  elbow([[mx + aw / 2, ys[1] + rh], [mx + aw / 2, ys[2] + 0.18], [rx, ys[2] + 0.18]]);
  txt("없음", { x: mx + aw / 2 + 0.08, y: ys[1] + rh + 0.0, w: 0.6, h: 0.22, fontSize: 12, color: C.accent3 });
  arrow(lx + lw, cy(2), rx, cy(2));
  txt("j 실행 땐 옛 키 목록 없음 → 1이 바로 126", { x: mx, y: cy(2) + 0.04, w: mw, h: 0.28, fontSize: 12, bold: true, align: "center", color: C.accent3 });
  arrow(lx + lw, cy(3), rx, cy(3));
  exitBand(YB - 0.34);
}

// ── k(추가): 키 교체 뒤 복구 ─────────────────────────────────
const C_LABEL = { c1: ["V1", "V1 전체", "교체 전"], c2: ["V2", "V1 전체 + V2 변경분", "최신"], c3: ["V1", "V1 전체 + V2 변경분", "최신"], c4: ["V1", "V1 전체", "최신"],
                  c5: ["V2", "V2 전체", "최신"], c6: ["틀린 키", "최신", "최신"], r1: ["V2 + 옛 키 목록", "V2 전체", "최신"], r2: ["V2 + 옛 키 목록", "V1 전체", "교체 전"] };
const C_ABORT = { c4: "교체 뒤 첫 WAL에서 중단", c5: "복구 시작 전 중단" };
const cResult = (c) => c.outcome === "restored" ? [`복원 · ${num(c.restored.total_rows)}건 일치`, "ok"]
  : c.outcome === "fetch_failed" ? [`내려받기 실패 · 종료 ${c.fetch_exit_code}`, "ng"] : [C_ABORT[c.case.split("-")[0]] || "재생 중단", "ng"];
content("k(추가) · 결과: 키 교체 뒤 복구",
  `추가 시나리오 k(작업 이름 C). 운영 WAL-G 암호화 키를 12/3 05:05:16~05:06:14 UTC에 V1에서 V2로 실제로 바꿨다(되돌리지 않음, 반영 ${X.key.rotation.apply_seconds}초). 지문 V1 ${X.key.rotation.old_fingerprint}, V2 ${X.key.rotation.new_fingerprint}. 교체 중 로드밸런서로 넣은 주문 ${X.key.loadgen.a.sent + X.key.loadgen.b.sent}건 실패 ${X.key.loadgen.a.failed + X.key.loadgen.b.failed}건, WAL 보관 실패 ${X.key.archiver.failed_before} → ${X.key.archiver.failed_after}. `
  + "그 뒤 교체 전후 백업을 격리 VM에서 키·백업·목표 시점을 바꿔 가며 복원했다(ansible/key-restore-check.yml, 운영 DB는 멈추지 않음). 결과 docs/reports/key-rotation/20261203-050413(c1~c6), 20261203-053105-recheck(고친 뒤 r1, r2), 정리 README.md. 경우마다 1회. 화면의 경우 이름 k1~k6은 흐름 글자 c와 겹치지 않게 바꾼 이름이고, 결과 파일 이름과의 대응은 k1 = 결과 파일 c1, k2 = c2, …, k6 = c6이다(r1, r2는 그대로). 오른쪽 열은 그 경우가 보여 준 것 한 마디, 아래 띠는 종료 코드 범례다. "
  + "초는 백업 내려받기 시작부터 쓰기 가능 또는 실패 확정까지다. 종료 137은 제한 300초의 SIGTERM에도 WAL-G가 끝나지 않아 30초 뒤 강제 종료한 것이다. 틀린 키는 어디서도 '키가 틀렸다'고 나오지 않고 corrupted chunk로만 나온다. "
  + "읽는 법: k2·k3(c2·c3) 교체 직후의 변경분 백업(V1 전체 위에 V2로 쓴 변경분)은 어느 한 키로도 복원되지 않는다 → 교체 절차에 바로 전체 백업을 넣었다(scripts/rotate-walg-key.sh 기본 동작). k4(c4): V1 키로는 교체 뒤 첫 WAL에서 멈췄다. 트러블슈팅 012의 래퍼 덕에 반쪽 승격 없이 중단됐다. "
  + "k5(c5, 가설과 다름): V2 전체 백업과 V2 키만으로도 복구를 시작하지 못했다. 백업의 타임라인 이력 파일 0000000F.history가 교체 전에 V1으로 올라가 있었고, PostgreSQL은 복구를 시작할 때 이 파일을 먼저 받는다(트러블슈팅 013). 고친 것: 래퍼가 지금 키로 실패하면 옛 키 목록(/etc/wal-g/keyring)으로 다시 시도한다. r1 통과. "
  + "r2(남은 한계): 옛 키 목록은 WAL에만 쓰인다. 교체 전 백업으로 운영 시점 복구를 하려면 백업 내려받기에 V1을 직접 줘야 하는데 pitr-restore.yml에는 그 선택지가 없다. V1은 교체 전 백업이 지워질 때까지(약 7일) 보관한다.");
{
  // 경우 이름은 k1~k6(4회차 결정 5: 흐름 c와 겹치지 않게). 결과 파일 이름은 c1~c6 그대로다(k1 = 결과 파일 c1).
  const PROVED = { c1: "옛 백업은 옛 키로", c2: "섞인 백업은 불가", c3: "섞인 백업은 불가", c4: "래퍼가 멈춤", c5: "이력 파일은 옛 키", c6: "틀린 키 = 실패만", r1: "옛 키 목록이 해결", r2: "남은 한계" };
  const cols = [["경우", 0.06], ["키", 0.13], ["백업", 0.18], ["목표", 0.08], ["결과", 0.25], ["초", 0.07], ["가설", 0.08], ["증명한 것", 0.15]];
  const ws = cols.map(([, f]) => f * CW), rh = 0.47, g = 0.06, pad = 0.1;
  let xx = M;
  cols.forEach(([t], i) => { txt(t, { x: xx + pad, y: Y0 - 0.05, w: ws[i] - 2 * pad, h: 0.32, fontSize: 13, bold: true, valign: "bottom", color: C.accent3 }); xx += ws[i]; });
  let y = Y0 + 0.36;
  ["c1", "c2", "c3", "c4", "c5", "c6", "r1", "r2"].forEach((k, i) => {
    const c = caseC[k];
    if (!c) throw new Error(`키 교체 결과에 경우가 없다: ${k}`);
    if (k === "r1") { txt("고친 뒤 · 옛 키 목록", { x: M, y, w: CW, h: 0.26, fontSize: 12, bold: true, color: C.accent3 }); y += 0.28; }
    box(M, y, CW, rh, i % 2 === 0 ? C.background2 : C.background1, i % 2 === 0 ? {} : { line: "E5E7EB", lineW: 0.75 });
    const [res, kind] = cResult(c);
    const cells = [k.replace(/^c/, "k"), ...C_LABEL[k], null, `${c.restore_seconds}`, c.hypothesis_held ? "맞음" : "다름", PROVED[k]];
    xx = M;
    cells.forEach((t, j) => {
      if (j === 4) chip(xx + 0.05, y + 0.04, ws[j] - 0.1, rh - 0.08, res, kind, { pt: 13 });
      else txt(t, { x: xx + pad, y, w: ws[j] - 2 * pad, h: rh, fontSize: j === 0 ? 15 : 13, bold: j === 0 || j === 7 || (j === 6 && !c.hypothesis_held), valign: "middle", color: C.text1 }); // 주황 글씨는 "재지 않음" 전용이라 "다름"은 굵게만
      xx += ws[j];
    });
    y += rh + g;
  });
  exitBand(YB - 0.34);
}

const c5 = caseC.c5, r1 = caseC.r1;
// 4회차 결정 5: 키 교체는 "장애(키 교체 · 계획 작업)" 칸. 단계 순서는 보고서 ad-k(K_STEPS)와 같다: 장애 복원 재생 감지 판단 | 복원 재생 검증 사후.
// 두 실행(050413의 k5, 053105-recheck의 r1)을 한 장에 섞지 않으려고 두 장으로 나눴다(j의 고치기 전 · 뒤와 같은 방식).
const k1 = flowSlide("k", "k(추가) · 키 교체 (1/2): V2 키만 · 050413", {
  tag: "흐름 k · 추가", sum: ["키 V1 → V2 교체 뒤 V2 키만으로 복원", "이력 파일(V1)을 못 풀어 복구 시작 전 중단 → 원인 찾아 고침"],
  steps: "장애 복원 재생 감지 판단",
  gloss: "V1 = 옛 키 · V2 = 새 키 · 이력 F = TL 15 이력 파일\ncorrupted chunk = 키가 틀리면 나는 메시지",
  cw: [1.0, 1.55, 1.15, 1.15, 1.5],
  zones: [{ c0: 2, c1: 3, l0: WB, l1: BT, label: "격리 VM", lw: 0.9 }],
  side: { w: 1.75, items: [{ l0: U, l1: DB, kind: "note", text: "이력 F =\n0000000F.history\n= TL 15의 이력 파일\n교체 전 V1로 암호화" }] },
  cols: [["평상시", "V1 키", "TL 15"], ["장애(키 교체·계획 작업)", "05:05~05:06", `반영 ${X.key.rotation.apply_seconds}초`], ["복원", "05:20:11 · k5", "V2 키만"],
         ["재생", "05:20:19", `${c5.restore_seconds}초에 중단`], ["감지 · 판단", "!재지 않음", "트러블슈팅 013"]],
  cells: [["d0", DB, 0, "운영 DB", null, { db: 1 }], ["t0", BT, 0, "V1로 암호화"], ["s0", BS, 0, "이력 F · V1"],
          ["o1", OP, 1, "교체 스크립트"], ["t1", BT, 1, "키 V1 → V2"], ["s1", BS, 1, "V2 전체 백업", null, { n: false }], ["u1", U, 1, "주문 실패 0", "ok"],
          ["o2", OP, 2, "격리 VM 복원"], ["t2", BT, 2, "백업 받기", "ok", { dash: 1 }], ["d2", DB, 2, "V2 키만", null, { dash: 1 }],
          ["t3", BT, 3, "이력 F 못 풂", "ng", { dash: 1 }], ["s3", BS, 3, "이력 F · V1", null, { n: false, xo: 0.2, w: 0.8 }], ["d3", DB, 3, "시작 전 중단", "ng", { dash: 1 }],
          ["m4", OB, 4, "corrupted chunk"], ["o4", OP, 4, "고침: 옛 키 목록"]],
  arrows: [["d0", "t0"], ["t0", "s0"],
           ["o1", "t1", { label: "넣음 (V2)", ax: 0.3 }], ["t1", "s1"],
           ["o1", "o2"], ["o2", "t2", { ax: 0.2 }], ["t2", "d2"],
           ["s3", "t3", { ax: 0.7, label: "V1 암호문" }], ["t3", "d3", { label: "126" }], ["d3", "m4", { hv: 0.3 }], ["m4", "o4", { label: "원인" }]],
},
  "추가 시나리오 k(작업 이름 C)의 첫 장: 운영 WAL-G 키를 V1에서 V2로 바꾼 뒤 V2 키만으로 복원이 되는가. 실행 docs/reports/key-rotation/20261203-050413(교체와 k5 = 결과 파일 c5), 1회. 스크립트 scripts/rotate-walg-key.sh, chaos/key-rotation-restore.sh, 플레이북 ansible/key-restore-check.yml. 회색 영역은 격리 VM(점선 테두리 = 검증 때만 있음)이다. 복원은 g처럼 격리 VM에서 했고 터널은 그리지 않았다. 두 실행(050413, 053105-recheck)을 섞지 않으려고 두 장으로 나눴다. " + NOTE_LEGEND
  + "평상시: 운영 DB의 WAL-G가 V1 키로 암호화해 저장소에 올린다. 이때 TL 15의 이력 파일 0000000F.history(이력 F)도 V1으로 올라가 있었다. "
  + `⟦n:o1~u1⟧ 장애(키 교체 · 계획 작업): 키 교체는 사고가 아니라 계획한 운영 작업이지만 복구 경로를 흔드는 변경이라 공통 표의 장애 칸에 둔다(4회차, 보고서 ad-k와 같다). scripts/rotate-walg-key.sh가 V1을 ansible/.secrets/walg_encryption_key.v1에 보관하고 V2를 반영했다(${X.key.rotation.apply_seconds}초). 이후 WAL과 백업은 V2로 암호화된다. V2 전체 백업 종료 코드 0. 교체 중 로드밸런서로 넣은 주문 ${num(X.key.loadgen.a.sent + X.key.loadgen.b.sent)}건 실패 ${X.key.loadgen.a.failed + X.key.loadgen.b.failed}건. `
  + `⟦n:o2~d2⟧ 복원(k5): 격리 VM에 V2 키만 주고 V2 전체 백업에서 최신 시점으로 복원했다. 백업 내려받기는 성공했다. ⟦n:t3~d3⟧ 재생: 가설은 '복원된다'였는데 ${c5.restore_seconds}초 만에 복구 시작 전에 중단됐다. PostgreSQL이 복구를 시작할 때 이력 파일을 먼저 받는데 그 파일이 V1이라 V2로 풀 수 없었다(wal-g는 corrupted chunk를 내고 1로 끝남 → 래퍼가 126). 래퍼(트러블슈팅 012) 덕에 반쪽 데이터로 올라오지 않았다. 이대로면 야간 복구 검증과 운영 시점 복구가 막힌다. `
  + "⟦n:m4~o4⟧ 감지·판단: 결과 파일에 '재생 시작 전 중단'이 남았고 PostgreSQL 로그의 corrupted chunk에서 원인(이력 파일이 V1)을 찾았다. 감지를 지난 것은 결과 파일과 로그로 확인했지만 그 시간은 재지 않았다(칸 머리 주황 글씨, 보고서 ad-k의 'PG 로그 · 재지 않음'과 같다). 판단(트러블슈팅 013): 래퍼 ti-wal-restore가 지금 키로 실패하면 옛 키 목록 /etc/wal-g/keyring의 키로 다시 시도하게 고쳤다. 옛 키 목록은 .secrets/walg_encryption_key.v*에서 만들어 DB 서버와 격리 VM에 배포한다(make config). "
  + "오른쪽 상자: 이력 F가 무엇인지. 다음 장이 고친 뒤의 복원(r1)이다.");

flowSlide("k", "k(추가) · 키 교체 (2/2): 옛 키 목록 · r1", {
  tag: "흐름 k · 추가", sum: ["같은 조건(V2 키) + 옛 키 목록", "래퍼가 이력 F를 V1로 다시 받음 → 최신까지 복원 · 일치"],
  steps: "복원 재생 검증 사후", // 5회차: 검은 원은 그림마다 1부터 센다
  gloss: `1/2의 다음 일 · 실행 053105-recheck의 r1\nkeyring = 옛 키 목록 (/etc/wal-g/keyring)`,
  cw: [1.25, 1.35, 1.0, 1.2],
  zones: [{ c0: 0, c1: 2, l0: WB, l1: BT, label: "격리 VM", lw: 0.9 }],
  side: { w: 2.3, items: [
    { l0: U, l1: WB, kind: "note", text: "교체 직후 변경분은 어느\n키로도 실패 (k2 · k3)\n→ 교체 뒤 바로 전체 백업" },
    { l0: DB, l1: BS, kind: "ref", text: "† r2 (같은 recheck 실행):\nV1 전체 백업은 V2 + 옛 키\n목록으로도 받기 실패\n(종료 137 · 남은 한계)" },
    { l0: OB, l1: OP, kind: "un", text: "교체 스크립트의 기본 동작\n(바로 전체 백업)은\n한 번에 안 돌려 봄" }] },
  cols: [["복원", "05:31:10 · r1", "V2 + 옛 키 목록"], ["재생", "이력 F: V2 → V1", `${r1.restore_seconds}초 쓰기 가능`], ["검증", `${num(r1.restored.total_rows)}건`, "기준과 같음"], ["사후", "05:38:07", "복구 검증 8.4초"]],
  cells: [["o1", OP, 0, "다시 복원 (r1)"], ["t1", BT, 0, "keyring 넣음", null, { dash: 1 }], ["d1", DB, 0, "V2 + 옛 키", null, { dash: 1 }],
          ["t2", BT, 1, "V2 실패 → V1", "ok", { dash: 1 }], ["s2", BS, 1, "이력 F · V1", null, { n: false, xo: 0.4, w: 0.6 }], ["d2", DB, 1, "최신까지 재생", "ok", { dash: 1 }],
          ["o3", OP, 2, "대조", "ok"], ["d3", DB, 2, "일치", "ok", { dash: 1 }],
          ["o4", OP, 3, "복구 검증 통과", "ok"], ["m4", OB, 3, "V2 유지 · V1 보관"]],
  arrows: [["o1", "t1", { ax: 0.2, label: "넣음" }], ["t1", "d1"],
           ["s2", "t2", { ax: 0.8 }], ["t2", "s2", { conn: 1, ax: 0.5 }], ["t2", "d2"],
           ["o1", "o3"], ["o3", "d3", { label: "조회" }], ["o3", "o4"]],
},
  `추가 시나리오 k의 둘째 장: 고친 뒤 같은 조건(V2 키 + 옛 키 목록)으로 다시 복원(r1). 실행 docs/reports/key-rotation/20261203-053105-recheck의 r1, 1회. 차례 번호는 앞 장에서 이어진다. ` + NOTE_LEGEND
  + `⟦n:o1~d1⟧ 복원(r1): Ansible이 격리 VM에 V2 키와 옛 키 목록(keyring = /etc/wal-g/keyring, 한 줄에 옛 키 하나)을 넣고 같은 V2 전체 백업에서 최신 시점으로 복원한다. `
  + `⟦n:t2~d2⟧ 재생: 이력 F는 V2로 실패한 뒤 래퍼가 옛 키 V1으로 다시 받았고('보관된 옛 키로 내려받았다' 로그), 최신까지 재생해 ${r1.restore_seconds}초에 쓰기 가능. ⟦n:o3~d3⟧ 검증: 주문 ${num(r1.restored.total_rows)}건, 요약값이 기준과 같다. ⟦n:o4~m4⟧ 사후: 이어서 make restore-verify도 통과(docs/reports/restore-verify/20261203-053807.md, 복원 8.4초). 운영 키는 V2를 유지하고 V1은 교체 전 백업이 지워질 때까지(약 7일) 보관한다. `
  + "오른쪽: 교체 직후 변경분(k2·k3 = 결과 파일 c2·c3)은 어느 키로도 330초 끝에 실패해(종료 137), 교체 절차에 바로 전체 백업을 넣었다. † r2는 같은 recheck 실행의 다른 경우로, 옛 키 목록은 WAL에만 쓰여 V1 전체 백업 내려받기는 여전히 실패한다(남은 한계). 주황 글씨: 교체 스크립트를 기본 동작(교체 뒤 바로 전체 백업)으로 한 번에 돌려 보지는 않았다(1차는 --skip-full-backup). "
  + "운영 DB 자체의 시점 복구(pitr-restore.yml)를 고친 래퍼로 돌려 보지는 않았다.");

// ══ 3. 문제와 해결 ════════════════════════════════════════════════════
pres.addSection({ title: "문제와 해결" }); section = "문제와 해결";
content("프로비저닝: Permission denied의 층",
  "트러블슈팅 001. 프로비저닝은 VM을 만들고 쓸 수 있게 준비하는 일이다. 뒤의 모든 실험은 VM을 지우고 다시 만들 수 있다는 전제 위에 선다. 현상: VM이 '권한 없음(Permission denied)'으로 시작하지 못했다. "
  + "파일 권한은 정상이었고, VM 실행 계정으로 읽어도 읽혔고, 하나씩 켜도 실패해 동시 시작 경합도 아니었다. 차단 로그도 남지 않아 권한 쪽만 보면 원인이 나오지 않는다. "
  + "결정적 확인은 libvirt의 도우미(virt-aa-helper)가 만드는 AppArmor 프로필(프로그램마다 열 수 있는 파일 목록)을 직접 출력한 것이다. VM 디스크의 경로가 허용 목록에 빠져 있었다. "
  + "해결: 이 프로젝트의 디스크 폴더만 허용 목록에 추가했다. 보안 기능 전체를 끄는 흔한 해결책(security_driver 끄기)은 모든 VM의 격리를 끄므로 택하지 않았다. 증상이 난 층(파일 권한)이 아니라 그 아래층(AppArmor)을 확인한 것이 핵심이다. "
  + "결과: VM 정상 시작(당시 5대, 9단계 전 6대, 지금 7대). 12/2 재현: make down 뒤 make up 약 10분(1회, 작업 기록), make check 6대 changed=0(다시 적용해도 바뀐 것 0건). 6대는 9단계(DB 두 대) 전의 확인이고, 7대로 다시 확인한 기록은 없다. 그래서 화면에 '9단계 전(6대) 확인' 꼬리표를 달았다.");
{ mark("provision");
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
  stat(x, Y0 + sh + 0.25, w, sh, "make check", "changed=0", "", "9단계 전(6대) 확인", "ok");
  stat(x, Y0 + 2 * (sh + 0.25), w, sh, "VM 시작", "6 / 6", "대", "보안 기능 끄지 않음 · 9단계 전(6대) 확인", "ok");
}

content("백업 저장소: MinIO → Ceph",
  "트러블슈팅 002. S3는 파일을 '버킷'에 넣고 꺼내는, 사실상 표준인 저장 방식이고 MinIO는 처음 계획한 S3 호환 저장소다. MinIO의 공식 다운로드가 410 Gone('영구히 없어졌다')을 돌려줬고 그 응답 본문이 오픈소스판의 보안 업데이트 중단을 안내했다(12/1 확인). "
  + "백업 도구와 저장소가 S3 API라는 약속된 접점으로만 만나게 해 두었기 때문에(바꿔 끼우는 플러그 모양) 그 뒤의 저장소만 Ceph로 바꿨고 WAL-G와 Restic 쪽 설계는 바뀌지 않았다. Garage와 SeaweedFS의 특성은 문서 지식에 근거하며 이 환경에서 돌려 비교하지 않았다. "
  + "결과: 백업과 복원이 동작한다. 용도가 다른 계정(walg ↔ restic)의 버킷 접근은 거부된다(작업 기록). 그러나 VM 사이는 나뉘지 않는다. 모든 VM(12/4부터 7대, 대기 DB 포함)이 Restic 계정과 암호 하나를 함께 써서, 한 VM을 빼앗기면 다른 VM의 /etc 백업을 읽고 지울 수 있다(주황, 한계). 비밀 파일은 스냅샷에서 빼므로 DB 백업 키로는 번지지 않는다. 12/2 조회: HEALTH_OK(Ceph가 스스로 보고한 정상 상태), 풀 7개 모두 size 3 min_size 2. 한계: 저장소와의 통신에 TLS가 없고 백업 사본은 Ceph 한 곳뿐이다.");
{ mark("minio");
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
  `docs/paper.md 4.5절의 표와 그림. 확인 칸의 단위가 다르다: ①은 다시 쓸 수 있기까지의 시간, ②는 잃은 데이터의 시간 폭(RPO)이다. 백업 저장소는 DB와 다른 VM에 있어 DB 쪽의 일(①②③⑤)에서는 함께 죽지 않는다. 호스트를 잃으면(⑦) 함께 죽는다. ① DB 프로세스 정지: 데이터 디스크와 백업이 남는다. 직접 멈춰 봤고 다시 쓸 수 있기까지 57초(1단계 손 실습, docs/stages/01-provisioning.md. 결과 파일의 실행 이름은 없다). 복구 흐름 f의 57.6초는 DB 서버 전체를 끈 다른 훈련(alerts/20261202-020041-dbvm-after-2)에서 원인 알림이 오기까지의 시간이라 이 57초와 다른 값이다. 오른쪽 끝 칸은 그 장애를 그린 복구 흐름 글자다(i는 삭제 사고의 변형). `
  + `② 데이터 디스크 손실: 저장소의 전체 백업과 WAL이 남는다. 10회 실행, 10초 주기 ${chaos.s10.length}회의 측정 RPO ${range(rpo(chaos.s10))}초. ③ 사람이 주문을 모두 삭제: ②와 같다. 1회 실행, 지우기 직전 시각까지 복구. `
  + `④ 저장 디스크(OSD, Ceph에서 디스크 하나를 맡는 프로세스) 1개 고장: 나머지 2개의 사본. 1개를 죽인 채 백업과 복구 검증 통과. ⑤ DB VM 전체 손실: 12/4(9단계)부터 대기 서버가 있어 Patroni가 자동으로 넘겨받는다. 확인한 것은 VM 전원을 끈 경우(virsh destroy)뿐이고(청록), 디스크까지 잃은 경우(옛 주 서버를 되붙이지 못하고 새로 만들어야 하는 경우)는 해 보지 않았다(주황 글씨). 흐름 칸은 그 장(9단계 주 서버 꺼짐)의 번호다. 주 서버를 강제로 끈 실험에서 쓰기 중단(첫 실패 → 다시 성공)은 비동기 ${sec1(f9.crashA.write_outage_seconds)}, 동기 ${sec1(f9.crashS.write_outage_seconds)}, 손실 0건(각 1회, → 9단계 구획). 그 전(DB 한 대)에는 알림이 오는 것만 확인했다. ⑥ 백업 VM 전체 손실: 운영 DB와 서비스는 계속되지만 그 전의 백업은 돌아오지 않는다. 해 보지 않았다. `
  + "⑦ 호스트 손실: 남는 것이 없다. 백업 사본이 호스트 밖에 없는 것이 한계다. 맨 아래 줄: DB 서버가 가진 키는 둘이다. 백업 계정(오래된 백업을 정리하느라 삭제 권한이 있다)과 백업 복호화 키(/etc/wal-g/env). 여기에 키 교체(k) 뒤로는 옛 키 목록(/etc/wal-g/keyring)도 있다. 그래서 DB 서버가 탈취되면 교체 전 백업까지 지울 수도 읽을 수도 있다. 또 Restic 계정과 암호는 VM 7대가 함께 써서, 어느 VM을 빼앗겨도 다른 VM의 /etc 백업을 읽고 지울 수 있다. Ceph에는 지우지 못하게 잠그는 기능(객체 잠금)이 있지만 이 프로젝트에서는 쓰지 않았다(한계)."
  + flowRef("a", "b", "c", "f"));
{ mark("scope");
  // 마지막 칸: 그 장애를 그린 복구 흐름 글자(없으면 —)
  const data = [
    ["① DB 프로세스 정지", "디스크 · 백업", "다시 쓰기까지 57초 · 1단계 실습", "ok", "—"],
    ["② 데이터 디스크 손실", "백업 + WAL", `잃은 폭 ${range(rpo(chaos.s10))}초 · 10초 주기`, "ok", "a"],
    ["③ 주문 전부 삭제", "백업 + WAL", "직전까지 복구", "ok", "b · i"],
    ["④ 저장 디스크 1개 고장", "사본 2개", "백업 · 검증 통과", "ok", "c"],
    ["⑤ DB VM 전체 손실", "대기 서버 · 백업", "split5", null, sref("failover")],
    ["⑥ 백업 VM 전체 손실", "운영 DB", "미시험", "ng", "—"],
    ["⑦ 호스트 손실", "없음", "한계", "ng", "—"],
  ];
  const fw = 0.9, w1 = 3.0, w2 = 2.3, x2 = M + w1 + 0.45, x3 = x2 + w2 + 0.45, w3 = W - M - x3 - fw - 0.15, g = 0.1;
  head(M, Y0, w1, "망가지는 것"); head(x2, Y0, w2, "남는 것"); head(x3, Y0, w3, "확인"); head(x3 + w3 + 0.15, Y0, fw, "흐름");
  const th = 0.82, rh = (YB - Y0 - 0.42 - g * 6 - th - 0.2) / 7;
  data.forEach(([a, b, c, k, f], i) => {
    const y = Y0 + 0.42 + i * (rh + g);
    node(M, y, w1, rh, a, null, { titlePt: 15, align: "left" });
    arrow(M + w1, y + rh / 2, x2, y + rh / 2);
    node(x2, y, w2, rh, b, null, { titlePt: 15 });
    if (c === "split5") { // 6회차: 전원 꺼짐은 확인(청록), 디스크까지 잃는 경우는 안 해 봄(주황 글씨)
      const hw = 2.9;
      chip(x3, y, hw, rh, `전원 꺼짐 → 자동 전환 ${f1(f9.crashA.write_outage_seconds).split(".")[0]}~${f1(f9.crashS.write_outage_seconds).split(".")[0]}초`, "ok", { pt: 12 });
      unBox(x3 + hw + 0.1, y, w3 - hw - 0.1, rh, "디스크까지 잃음\n→ 안 해 봄", 12);
    } else chip(x3, y, w3, rh, c, k, { pt: 15 });
    txt(f, { x: x3 + w3 + 0.15, y, w: fw, h: rh, fontSize: f.length > 3 ? 13 : 16, bold: true, align: "center", valign: "middle", color: C.text1 });
  });
  chip(M, YB - th, CW, th, "DB 서버 탈취 → 가진 키: 백업 삭제 권한 · 복호화 키 · 옛 키 목록 → 백업 삭제 · 읽기 가능", "ng", { sub: "Restic 계정 · 암호는 VM 7대 공유 → 어느 VM을 빼앗겨도 다른 VM의 /etc 백업을 읽고 지울 수 있음", pt: 15, subPt: 13 });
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
{ mark("restoreVerify");
  const steps = [["격리 VM 생성", ".81.10"], ["표식 기록", "운영 DB"], ["백업 복원", "백업 + WAL"], ["6개 항목 검증", null], ["판정 기록", "리포트 · 지표"], ["VM 삭제", null]];
  const sw = (CW - 5 * 0.35) / 6, sy = Y0 + 0.4, sh = 1.0;
  steps.forEach(([a, b], i) => {
    const x = M + i * (sw + 0.35);
    node(x, sy, sw, sh, a, b, { titlePt: 15, subPt: 13 });
    orderBadge(x + sw / 2, sy - 0.22, i + 1); // 5회차: 차례라 검은 원(①②③은 목록에만)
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
{ mark("rpo");
  const items = [...chaos.s60.map((r, i) => ({ label: `60초 주기 ${i + 1}`, value: r.measured_rpo_seconds, color: C.accent4, text: `${r.measured_rpo_seconds.toFixed(1)}초` })),
    { label: "10초 · 우회 전", value: chaos.broken.measured_rpo_seconds, color: C.accent1, text: `${chaos.broken.measured_rpo_seconds.toFixed(1)}초`, gap: 0.14 },
    ...chaos.s10.map((r, i) => ({ label: `10초 주기 ${i + 1}`, value: r.measured_rpo_seconds, color: C.accent2, text: `${r.measured_rpo_seconds.toFixed(1)}초`, gap: i === 0 ? 0.14 : 0 }))];
  const av = YB - Y0;
  bars(M, Y0, 7.3, items, { title: "디스크 손실 실험별 측정 RPO (초)", labelW: 2.1, rowH: (av - 0.45 - 0.28 - 0.32) / items.length, valueW: 0.9, max: 80, fixedValue: true });
  // 설정한 보관 주기를 같은 축에 점선으로 둔다(기준선). 60초 묶음에는 60, 10초 묶음에는 10.
  const bl = bars.last, top = (it) => it._y, n60 = chaos.s60.length;
  const vline = (v, a, b) => seg(bl.xOf(v), top(items[a]) + 0.02, bl.xOf(v), top(items[b]) + bl.rh - 0.02, { color: THEME.colors.accent3, width: 2.25 });
  vline(60, 0, n60 - 1); vline(10, n60, items.length - 1);
  txt("세로선 = 설정한 보관 주기", { x: M + 4.4, y: Y0, w: 2.9, h: 0.3, fontSize: 13, bold: true, align: "right", color: C.accent3 });
  txt("우회 전 = 체크포인트를 깨우는 서비스를 넣기 전", { x: M, y: YB - 0.27, w: 7.3, h: 0.27, fontSize: 12, bold: true, color: C.text1 });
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
  + `고친 뒤(result.json): 아래 두 갈래는 같은 차단에서 따로 일어나는 일이고 차례가 아니다. 위 갈래: 제한 시간(당시 300초, 9단계에서 데이터를 키우며 3600초로 늘림: ansible/group_vars/all/main.yml 120행 walg_backup_timeout)을 넘기면 작업을 끊고 실패로 기록한다(종료 코드 124 = 시간 초과로 끊김). 아래 갈래: 올라가지 못하고 쌓인 WAL 파일 수를 감시해 알림을 낸다. 결과 파일 값: exit_code 124와 1, 유닛 failed, 대기 파일 2개, failed_count 0, 차단 해제 99.8초 뒤 회복. 동작 확인이 '마지막 성공이 언제였는가'도 보고, 올라가지 못하고 쌓인 WAL 파일 수를 감시한다. WalArchiveStuck은 기준선 훈련에서 ${alerts.wal}초에 도착했다. `
  + "종료 코드(프로그램이 끝나며 남기는 숫자, 0이면 성공)만으로 실패를 감지하면 끝나지 않는 작업을 놓친다. 교차 검토: 당시 전체 백업이 7개였으므로 이 시험은 오래된 백업 삭제를 건너뛰는 것까지 증명하지는 못한다. 틀린 키로 복원할 때 300초에 끊기는지는 고친 뒤 다시 확인하지 않았다."
  + flowRef("d"));
{ mark("stuck");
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
  chip(xa(0), ya, nw, sh, "백업 작업", null, { sub: "300초 넘김\n(당시 제한 시간)", pt: 15, subPt: 12 });
  chip(xa(1), ya, 2 * nw + g, sh, "시간 초과 → 실패로 기록", "ok", { sub: "종료 코드 124 · 작업 상태 failed", pt: 16, subPt: 13 });
  chip(xa(0), yb, nw, sh, "WAL 보관", null, { sub: "못 올린 WAL 쌓임", pt: 16, subPt: 13 });
  chip(xa(1), yb, 2 * nw + g, sh, "쌓인 WAL 수 감시 → 알림", "ok", { sub: `WalArchiveStuck · 기준선 ${alerts.wal}초에 도착`, pt: 16, subPt: 13 });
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
{ mark("configState");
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
  + "핸들러는 Ansible에서 '파일이 바뀌었을 때만' 예약돼 플레이 끝에 한 번 도는 작업이다(여기서는 규칙 적재). 경과(화면의 세 칸): 첫 실행에서 파일이 바뀌어 핸들러가 예약되고 끝에서 적재했지만, 없는 폴더를 가리키는 규칙에서 적재가 멈춰 앞부분만 올라갔다. 규칙을 고친 실행에서 파일이 바뀌어 핸들러가 다시 예약됐지만, 핸들러가 돌 차례(플레이 끝) 전에 다른 작업이 실패했고 Ansible은 플레이가 실패하면 예약된 핸들러를 실행하지 않는다. "
  + "그다음 실행은 파일이 이미 맞으므로 '변경 없음'이라 적재가 다시 예약되지 않았다. '파일이 바뀌면 적재한다'는 구조는 한 번 어긋나면 다시 맞출 계기가 없다. "
  + "해결: 후속 작업에 맡기지 않고, 실행할 때마다 커널에 올라간 규칙 수를 세어 파일과 다르면 실패시킨다(내용 비교는 아니다).");
{ mark("audit");
  // 핸들러 정의와 세 실행(3회차: 두 회차 연속 2점 이하라 구성을 다시 짰다)
  const lw = 8.1, dh = 0.62;
  chip(M, Y0, lw, dh, "핸들러 = 파일이 바뀌었을 때만 플레이 끝에 한 번 도는 예약 작업", null, { pt: 16 });
  const cols3 = [
    ["첫 실행", [["규칙 파일 바뀜", null], ["핸들러 예약됨", null], ["끝에서 적재 실행", null], ["중간에 멈춤 → 12줄", "ng"]]],
    ["규칙 고친 실행", [["규칙 파일 바뀜", null], ["핸들러 예약됨", null], ["앞 작업 실패로\n끝까지 못 감", "ng"], ["적재 안 함 → 12줄", "ng"]]],
    ["다음 실행", [["파일 그대로", null], ["다시 안 바뀌어\n예약 없음", "ng"], ["적재 안 함", null], ["오류 없이 12줄", "ng"]]],
  ];
  const cg = 0.3, cw3 = (lw - 2 * cg) / 3, y1 = Y0 + dh + 0.3, n = 4, g = 0.28, bh = (YB - y1 - 0.4 - g * (n - 1)) / n;
  cols3.forEach(([h, items], c) => {
    const x = M + c * (cw3 + cg);
    head(x, y1, cw3, h, C.text1);
    items.forEach(([t, k], i) => {
      const y = y1 + 0.4 + i * (bh + g);
      chip(x, y, cw3, bh, t, k, { pt: 15 });
      if (i < n - 1) arrow(x + cw3 / 2, y + bh, x + cw3 / 2, y + bh + g);
    });
  });
  const x = M + lw + 0.5, w = W - M - x, bw = (w - 0.6) / 2, sh = 1.6;
  stat(x, Y0, bw, sh, "규칙 파일", "14", "줄", null, null);
  txt("≠", { x: x + bw, y: Y0, w: 0.6, h: sh, fontSize: 30, bold: true, align: "center", valign: "middle", color: C.accent1 });
  stat(x + bw + 0.6, Y0, bw, sh, "커널", "12", "줄", null, "ng");
  arrow(x + w / 2, Y0 + sh, x + w / 2, Y0 + sh + 0.6, "해결", { labelW: 0.8 });
  chip(x, Y0 + sh + 0.6, w, YB - Y0 - sh - 0.6, "실행마다 커널 규칙 수 대조", "ok", { sub: "핸들러에 맡기지 않음\nauditctl -l · 다르면 실패", pt: 17, subPt: 14 });
}

content("관측: 놓친 실패 → 신호",
  `신호는 장애인지 판단하려고 지켜보는 값이다. 끝나지 않는 백업은 실패로 기록되지 않으므로 종료 코드와 마지막으로 끝난 시각을 본다. 저장소에 닿지 못하면 오류 횟수가 오르지 않으므로 올라가지 못하고 쌓인 WAL 파일 수를 본다. `
  + "프로세스가 떠 있어도 DB에 닿지 못하면 장애이므로 바깥에서 상태 확인 주소(/healthz)를 부르는 탐침을 둔다. 부르는 쪽은 관측 서버(ti-obs-1)의 탐침(blackbox exporter)이고, 대상은 웹 서버 2대와 로드밸런서의 /healthz다(부하 분산기 HAProxy도 2초마다 같은 주소를 점검하지만 그것은 서버를 빼고 넣는 용도다). 백업이 있어도 복구가 안 될 수 있으므로 복구 검증의 판정을 지표로 만든다. "
  + `기준선 알림 훈련: 직접 정한 장애 5종(앱 정지, DB 정지, 저장 프로세스 정지, 저장소 차단, 복구 검증 실패)을 각 1회 내서 기대한 알림 ${alerts.expected}건(7종)이 모두 도착, 놓친 알림 ${alerts.baseMissed}건. `
  + "그 밖의 장애에서 결함이 나왔다: DB 서버 자체가 죽으면 지표가 사라져 원인 알림이 울리지 않았다(다음 장). 교차 검토가 찾아 고쳤다. 대시보드는 코드로 생성해 배포했지만 화면으로 검수하지는 않았다.");
{
  const data = [["끝나지 않는 백업", "종료 코드 + 마지막으로 끝난 시각"], ["저장소 차단", "올라가지 못한 WAL 파일 수"], ["DB에 닿지 못함", "탐침(blackbox) = 밖에서 주기적으로 찔러 보는 점검 · /healthz"], ["복구 안 되는 백업", "복구 검증 판정 (통과 1 · 실패 0)"]];
  const lw = 5.2, x2 = M + lw + 0.8, w2 = W - M - x2, g = 0.2, sh = 1.15, rh = (YB - Y0 - 0.45 - sh - 0.35 - g * 3) / 4;
  head(M, Y0, lw, "놓쳤던 실패", C.text1); head(x2, Y0, w2, "택한 신호", C.accent2);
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
{ mark("zeroGone");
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
  + "증상 알림을 지우지는 않았다. 원인 없이 증상만 나는 장애가 있다. 감지 시간은 같은 설정에서 앱 정지를 두 번 잰 값이 78.3초(alerts/20261201-124909-tuned)와 92.7초(20261201-132636-tuned-2)로 14초 벌어져, 줄었다고는 말하지 않는다. 복구 흐름 e 장의 77.2초는 또 다른 실행(alerts/20261202-021711-after-fixes)의 값이다. "
  + "검은 원 4·7은 알림 한 건의 시간축 장의 단계 차례 번호다. 묶음 대기(첫 통지 전 대기)는 10초에서 20초로 늘렸다. 원인 알림이 증상 통지보다 먼저 도착할 시간을 주려는 것이다(보고서 부록의 설정 표). "
  + "통지는 파일에 기록되며 사람에게 가지 않는다. '후' 막대의 꼬리표는 그 값을 낸 실행 이름이다(docs/reports/alerts/20261201-…). 124909-tuned는 개선 뒤 첫 훈련(1차), 132636-tuned-2는 1차에서 드러난 규칙 문제를 보정한 다음 앱 정지와 DB 정지만 다시 돌린 실행(2차)이다. 1차 실행만 세면 7건이다."
  + flowRef("c", "d", "e", "f"));
{ mark("alertTune");
  const ko = { "app-down": "앱 정지", "db-down": "DB 정지", "osd-down": "OSD 정지", "s3-block": "저장소 차단", "verify-fail": "복구 검증 실패" };
  const items = [];
  alerts.names.forEach((n, i) => {
    items.push({ label: `${ko[n]} · 전`, value: alerts.before[i], color: C.accent4, text: `${alerts.before[i]}건`, gap: i === 0 ? 0 : 0.16 });
    // 후 막대에는 그 값을 낸 실행 이름(날짜 뒤 부분)을 꼬리표로 단다
    items.push({ label: `후 · ${alerts.afterRun[i].slice(9)}`, value: alerts.after[i], color: C.accent2, text: `${alerts.after[i]}건` });
  });
  const av = YB - Y0;
  bars(M, Y0, 6.6, items, { title: "장애별 통지 수", labelW: 2.6, rowH: (av - 0.45 - 0.64) / items.length, valueW: 0.9 });
  const x = 7.7, w = W - M - x;
  stat(x, Y0, w, 1.3, "통지", `${alerts.totalBefore} → ${alerts.totalAfter}`, "건", `원인 누락 ${alerts.missed}`, "ok");
  // 실행 꼬리표(4회차): 같은 설정의 앱 정지 감지 두 값과, e 흐름 장의 77.2초는 서로 다른 실행이다
  txt(`앱 정지 감지 78.3초(124909) · 92.7초(132636)\n${sref("eFlow")}의 77.2초는 다른 실행(12/2)`, { x, y: Y0 + 1.36, w, h: 0.46, fontSize: 12, color: C.accent3 });
  const my = Y0 + 1.9, mh = 1.0;
  chip(x, my, 1.7, mh, "원인 알림", null, { sub: "DB 정지 · 보냄", pt: 16, subPt: 13 });
  chip(x + w - 1.7, my, 1.7, mh, "증상 알림", null, { sub: "오류율 · 안 보냄", pt: 16, subPt: 13 });
  txt("억제\n원인이 울리면\n증상은 안 보냄", { x: x + 1.75, y: my, w: w - 3.5, h: mh, fontSize: 12, bold: true, align: "center", valign: "middle", color: C.accent3 });
  const cy = my + mh + 0.3, cg = 0.12, chh = (YB - cy - 3 * cg) / 4;
  // 4 · 7은 알림 시간축 장(12장)의 단계 차례라 검은 원으로 쓴다
  [[null, "억제 규칙 3개"], [null, "묶음 기준: 알림 이름"], [4, "질의 지연: 지금 5초 · 기준선 30초"], [7, "묶음 대기: 지금 20초 · 기준선 10초"]].forEach(([n, t], i) => {
    const yy = cy + i * (chh + cg);
    chip(x, yy, w, chh, n ? " " : t, null, { pt: 14 });
    if (n) { orderBadge(x + 0.3, yy + chh / 2, n); txt(t, { x: x + 0.55, y: yy, w: w - 0.65, h: chh, fontSize: 14, bold: true, valign: "middle", color: C.text1 }); }
  });
}

content("하드닝: 값을 되돌린 충돌",
  "하드닝은 서버의 보안 설정을 기준에 맞춰 강화하는 일이다. CIS Ubuntu Linux 24.04 벤치마크(운영체제별 보안 설정 권고 목록)에서 이 환경에 뜻이 있는 항목만 골랐다. 항목마다 이 환경에서 막는 위험이 무엇인지 설명할 수 있어야 하기 때문이다. 예: 비밀번호 복잡도 규칙은 넣지 않았다(모든 계정이 키 인증만 쓴다). "
  + "적용 직후 멱등성 검사가 실패했다. 커널 설정값 하나가 매번 '변경'으로 나왔다. 방화벽 도구 ufw가 자기 설정 파일(/etc/ufw/sysctl.conf)의 값을 방화벽을 다시 읽을 때마다 덮어썼다. 같은 값을 두 곳이 다르게 관리했다. 해결: 덮어쓰는 쪽의 값을 하드닝 값과 같게 고쳤다. 앞의 '설정 파일 ≠ 실행 중인 상태' 장의 둘째 예다(가운데 '커널 값' 상자가 실행 중인 상태). "
  + "왼쪽 항목 옆의 청록 낱말은 그 항목이 막는 위험이다(경로 조작 = 위조된 경로 정보·재전송 패킷, 비밀 유출 = 죽은 프로그램의 메모리에 남은 비밀, 공격면 = 쓰지 않는 기능의 취약점, 원격 침입 = SSH 무차별 대입·약한 설정, 엿보기 = 다른 사용자가 새 파일을 읽음, 숨은 실행 = 공유 메모리에 내려받은 실행 파일, 알려진 취약점 = 패치가 나온 취약점). 오른쪽은 '설정 파일 ≠ 실행 중인 상태' 장의 레시피·냉장고 비유다. 같은 커널 값을 레시피 두 장(하드닝의 /etc/sysctl.d와 ufw의 /etc/ufw/sysctl.conf)이 관리하면, 냉장고에는 나중에 적용된 레시피의 값이 남는다. 왼쪽 항목의 원래 이름: 코어 덤프(프로그램이 죽을 때 메모리 내용을 파일로 남기는 것) 막기, umask(새 파일의 기본 권한), 공유 메모리 noexec(공유 메모리 영역에서 프로그램 실행 금지). Lynis 지수는 Lynis가 자기 시험 항목으로 매긴 100점 만점 점수이며 CIS 준수율이 아니다(준수율은 계산하지 않았다). 몇 점이면 충분한지의 기준은 없다. 화면의 점수는 12/1의 VM 5대 값이고 CIS 준수율이 아니다. 63에서 70~71은 12/1의 VM 5대 값이고 지금의 7대에서는 다시 재지 않았다. "
  + "교차 검토에서 찾아 12/2에 고친 것: 실제 네트워크 장치(eth0)에 커널 보안 설정이 일부만 걸려 있었다(conf.all·conf.default만으로는 이미 있는 인터페이스에 다 걸리지 않는다). 웹 서버 2대는 자동 보안 업데이트를 끄고 롤링 패치로 올린다.");
{ mark("hardening");
  // 왼쪽: 항목마다 무엇을 막는지 한 낱말. 오른쪽: 같은 커널 값을 두 레시피가 관리("설정 파일 ≠ 실행 중인 상태" 장의 비유) → 나중에 적용된 쪽이 이김
  const lw = 4.9, g = 0.12, ww = 1.35, items = [["네트워크 커널 설정", "경로 조작"], ["메모리 내용 파일로 안 남김", "비밀 유출"], ["안 쓰는 커널 모듈 차단", "공격면"],
    ["SSH 강화", "원격 침입"], ["새 파일 기본 권한 좁힘", "엿보기"], ["공유 메모리에서 실행 금지", "숨은 실행"], ["자동 보안 업데이트", "알려진 취약점"]];
  head(M, Y0, lw - ww, "적용 항목 (CIS에서 고름)"); head(M + lw - ww, Y0, ww, "막는 것", C.accent2);
  const ih = (YB - Y0 - 0.45 - g * (items.length - 1)) / items.length;
  items.forEach(([t, k], i) => {
    const y = Y0 + 0.45 + i * (ih + g);
    chip(M, y, lw - ww - 0.1, ih, t, null, { pt: 14 });
    chip(M + lw - ww, y, ww, ih, k, "ok", { pt: 14 });
  });
  const x = M + lw + 0.5, w = W - M - x, rw = 2.35, vy = Y0 + 0.45, rh = 0.95, gg = 0.25;
  head(x, Y0, w, `충돌: 같은 커널 값을 레시피 둘이 관리 (${sref("configState")} 비유)`);
  node(x, vy, rw, rh, "레시피 1 · 하드닝", "/etc/sysctl.d", { titlePt: 15, subPt: 13 });
  chip(x, vy + rh + gg, rw, rh, "레시피 2 · ufw", "ng", { sub: "/etc/ufw/sysctl.conf", pt: 15, subPt: 13 });
  const fx = x + rw + 1.15, fw = w - rw - 1.15, fy = vy, fh = 2 * rh + gg;
  node(fx, fy, fw, fh, "커널 값", "실행 중인 상태\n= 냉장고 안", { titlePt: 17, subPt: 14 });
  arrow(x + rw, vy + rh / 2, fx, vy + rh / 2, "적용");
  arrow(x + rw, vy + rh + gg + rh / 2, fx, vy + rh + gg + rh / 2, "나중에 적용", { below: true });
  const ry = fy + fh + 0.25;
  chip(x, ry, w, 0.62, "나중에 적용된 쪽이 이김 → ufw가 방화벽을 다시 읽을 때마다 값이 바뀜", "ng", { pt: 14 });
  arrow(x + w / 2, ry + 0.62, x + w / 2, ry + 0.62 + 0.3, "해결", { labelW: 0.8 });
  const sy2 = ry + 0.92;
  chip(x, sy2, w, 0.55, "레시피 2도 같은 값으로", "ok", { pt: 15 });
  const ly = sy2 + 0.55 + 0.2;
  stat(x, ly, w, YB - ly, "Lynis 지수 · 만점 100 · 충분 기준 없음", "63 → 70~71", "점", null, null);
}

content(`드리프트 점검: ${drift.hostsFound} / ${drift.injected} 탐지`,
  "drill-20261201-140921.json. 드리프트는 코드에 적은 설정과 서버의 실제 설정이 어긋난 것이다. 실험: 서버 5대의 설정 6곳을 일부러 손으로 바꾸고 Ansible 점검 모드(바꾸지 않고 비교만)가 잡는지 봤다. "
  + "놓친 것은 코드에 없는 방화벽 규칙 추가다. Ansible의 방화벽 작업은 있어야 할 규칙이 있는지만 본다. make config 뒤에도 규칙이 남아 있었다. 코드에 없는 것이 새로 생기는 부류(새 계정, 패키지, 예약 작업)는 이 점검이 구조적으로 보지 못한다. "
  + "놓친 1건은 동작 확인(smoke)이 잡았다. 주입한 규칙은 ufw allow 5432/tcp로, DB 포트 5432를 누구에게나 연 것이다. smoke는 평소 '호스트에서 DB 5432로는 닿지 않아야 한다(막힘)'를 기대한다. 주입 뒤에는 열려서 이 항목이 실패했다(smoke_while_drifted: '호스트에서 DB 5432 차단' 실패). 동작 확인이 마침 그 포트를 보고 있었기 때문에 잡힌 것이다.");
{ mark("drift");
  const tiles = [["파일에 줄 추가", "ti-web-1", true], ["파일 권한 변경", "ti-web-2", true], ["백업 타이머 중지", "ti-db-1", true],
                 ["감사 규칙 삭제", "ti-obs-1", true], ["커널 값 실행 중 변경", "ti-backup-1", true], ["코드 밖 방화벽 규칙", "ti-db-1", false]];
  const cw = (CW - 0.6) / 3, fh = 1.0, ch = (YB - Y0 - fh - 0.35 - 0.25) / 2;
  tiles.forEach(([s, host, ok], i) => {
    const x = M + (i % 3) * (cw + 0.3), y = Y0 + Math.floor(i / 3) * (ch + 0.25);
    box(x, y, cw, ch, ok ? C.accent6 : C.accent5);
    txt(ok ? "잡음" : "놓침", { x: x + 0.25, y: y + 0.18, w: 1.5, h: 0.38, fontSize: 19, bold: true, valign: "middle", color: ok ? C.accent2 : C.text1 });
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
    // 차례 번호는 검은 원(4회차 결정 1). 판마다 1부터 센다.
    events.forEach(([x, t], k) => { seg(x, y + 0.7, x, ay, { width: 1 }); dotAt(x, ay, 0.14, THEME.colors.dk2);
      const tw = Math.min(2.2, [...t].reduce((a, ch) => a + chW(ch), 0) * em(15) / 0.95 + 0.05);
      txt(t, { x: x - tw / 2 + 0.17, y: y + 0.28, w: tw, h: 0.38, fontSize: 15, align: "center", valign: "bottom", color: C.text1 });
      orderBadge(x - tw / 2 - 0.05, y + 0.48, k + 1); });
  };
  panel(y0, "상태 점검만", "멈춘 뒤 안다", [[ax + 1.6, "서버 정지"], [ax + 4.1, "점검 실패 · 2초 간격"], [ax + 6.6, "2회 실패 · 제외"]], ax + 1.6, 5.0, THEME.colors.accent5);
  panel(y0 + ph + 0.2, "미리 비움", "먼저 끊는다", [[ax + 0.8, "LB에서 비우기"], [ax + 3.6, "처리 중 요청 0"], [ax + 6.0, "서버 정지"]], ax + 0.8, 2.8, THEME.colors.accent6);
  [y0, y0 + ph + 0.2].forEach((y) => txt("시간 →", { x: ex - 0.9, y: y + 1.5, w: 0.9, h: 0.28, fontSize: 12, align: "right", color: C.accent3 }));
  const ly = y0 + 2 * ph + 0.45;
  bar(M, ly + 0.06, 0.4, 0.24, THEME.colors.accent5); txt("실패 가능 · 최대 4초 = 2초 × 2회", { x: M + 0.5, y: ly, w: 3.9, h: 0.36, fontSize: 15, valign: "middle" });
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
{ mark("loadgen");
  const ph = 2.05, ax = M + 3.4, ex = W - M - 0.3, a = ax + 2.6, b = ax + 5.6, y0 = Y0 + 0.2;
  const panel = (y, title, sub, gapIn) => {
    txt(title, { x: M, y: y + 0.45, w: 3.2, h: 0.42, fontSize: 19, bold: true, color: C.text1 });
    txt(sub, { x: M, y: y + 0.92, w: 3.2, h: 0.36, fontSize: 16, bold: true, color: C.text1 }); // 5회차: 잰 값이라 보통 글씨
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

pres.addSection({ title: "복제와 자동 전환" }); section = "복제와 자동 전환";
// 5회차(2026-12-04) 다시 짬: 임대 비유 → 구성도 → 주 서버 꺼짐 스윔레인 → 쓰기 비용 → 장애 막대 → 고립 비교 → 상태도 → 삭제 → 되붙기.
// 약속: 실험 이름은 낱말(T 코드는 화면에 쓰지 않는다), 값은 f1(파이썬 f"{x:.1f}"와 같은 반올림), 쓰기 중단 = 첫 실패 → 다시 성공,
// 차례는 검은 원(그림마다 1부터), 주황 글씨 금지(재지 않음 전용) · 손실·한계는 주황 테두리, 비교 막대는 회색 명암.
const TL_TAG = "TL = 승격 · 복구마다 +1, 실행마다 다름";
const ev9 = (r, k) => (r.events[k] == null ? null : r.events[k] - r.events.t_fault);
const del9 = readJson("chaos/20261204-035646-accidental-delete/result.json");
const del9Replica = Number(fs.readFileSync(path.join(REPORTS, "chaos/20261204-035646-accidental-delete/replica-after-delete.txt"), "utf8").trim().split(/\s+/).pop());
if (del9Replica !== 322 || del9.lost_acked_orders !== 0) throw new Error("9단계 삭제 실험 결과가 예상과 다르다");
// 고립(비동기)에서 0 ~ 강등 사이에 응답받은 주문 수(loadgen.jsonl, 장애 시각 기준). 사라진 83건은 그 끝부분이다.
// 7회차: 새 주 서버가 DB 입구(HAProxy)에서 무게 2가 된 시각(probe.tsv) − 장애 시각. 비동기 +30.6, 동기 +32.5.
const inletAt = (id, r) => {
  const rows = fs.readFileSync(path.join(REPORTS, `replication/20261204-${id}/probe.tsv`), "utf8").split("\n").filter(Boolean).map((l) => l.split("\t"));
  const re = new RegExp(`${r.conditions.final_primary}=2`);
  return Number(rows.find((q) => Number(q[0]) >= r.events.t_fault && re.test(q[3]))[0]) - r.events.t_fault;
};
const inA = inletAt("052428-partition", f9.partA), inS = inletAt("060535-partition", f9.partS);
if (f1(inA) !== "30.6" || f1(inS) !== "32.5") throw new Error(`고립 실험의 입구 반영 시각이 예상과 다르다: ${inA}, ${inS}`);
const part9 = (() => {
  const d = "replication/20261204-052428-partition", tf = f9.partA.events.t_fault, cut = tf + f9.partA.first_failure_offset;
  const present = new Set(fs.readFileSync(path.join(REPORTS, d, "present-items.txt"), "utf8").split(/\s+/).filter(Boolean));
  const ok = readLines(`${d}/loadgen.jsonl`).filter((r) => r.ok);
  const acked = ok.filter((r) => r.t_done >= tf && r.t_done <= cut).length;
  const lost = ok.filter((r) => !present.has(r.item)).map((r) => r.t_done - tf);
  return { acked, lostFrom: Math.min(...lost), lostTo: Math.max(...lost), lostN: lost.length };
})();
if (part9.acked !== 352 || part9.lostN !== f9.partA.lost) throw new Error(`고립 실험 집계가 예상과 다르다: ${part9.acked}, ${part9.lostN}`);
// 패널 안의 세로 막힌 길(점선 + ✕)
const vBlocked = (x, y1, y2) => { seg(x, y1, x, y2, { dash: true, color: THEME.colors.accent1 }); blocked(x, (y1 + y2) / 2); };

content("임대 = 주 서버 열쇠",
  "9단계 낱말을 하나의 비유로 묶은 장이다. 주 서버(쓰기를 받는 DB)는 '주 서버 열쇠'(임대, lease)를 가진 서버다. 열쇠는 기한이 있어서 주 서버의 Patroni(DB 옆에 붙은 관리 프로그램)가 10초마다 연장한다. "
  + "열쇠를 누가 가졌는지는 etcd라는 작은 저장소(열쇠 장부)에 적는다. 장부는 관리인 3명이 한 벌씩 들고 있다(DB 두 대와 관측 서버, ansible/roles/etcd/tasks/main.yml). 장부를 바꾸려면 3명 중 2명이 같다고 해야 한다(과반수). 그래서 한 대가 죽어도 나머지 2대로 장부가 유지되고, 둘로 갈라져도 양쪽이 동시에 열쇠를 줄 수 없다. "
  + "세 칸은 장면(평상시 · 주 서버 꺼짐 · 30초 뒤)이고, 검은 원은 일이 일어난 차례다(보고서 그림 r5b-lease와 같은 1~4). "
  + "1 주 서버 Patroni가 10초마다 열쇠를 연장한다. 대기 서버(사본을 받는 DB)의 Patroni는 장부를 지켜본다(회색 꺾쇠 = 연결을 거는 쪽). "
  + "2 주 서버가 꺼져 연장이 끊긴다. 대기 서버는 바로 가져가지 않고 열쇠의 기한(TTL, Time To Live = 연장 없이 버티는 시간, 30초)이 끝나기를 기다린다. 이 동안 쓰기는 멈춘다. "
  + "3 기한이 끝나면 대기 서버의 Patroni가 열쇠를 가져가 자기 DB를 쓰기 가능하게 바꾼다(승격). "
  + "4 DB 입구(HAProxy :5432)는 1초마다 두 DB에 '네가 주 서버냐'(/primary)를 물어 200을 준 새 주 서버로 주문을 보낸다. "
  + "꺼진 서버는 상자 오른쪽 위의 ✕로 표시한다(점선 테두리는 4장 약속에서 '필요할 때만 있는 것'이라 쓰지 않는다). "
  + "값: TTL 30초, 연장 주기(loop_wait) 10초(ansible/group_vars/all/main.yml 32~34행, 운영값). 기한을 10초로 줄이면 꺼짐 때 빨리 넘어간다(24.2초). 패킷 손실 40%에서 TTL 10은 전환이 일어났지만 승격은 손실을 푼 뒤였다(→ 장애 막대 장).");
{
  const pw = (CW - 0.5) / 3, top = Y0, ph = 4.15, sw = 1.55, lh = 0.62, sh = 0.95;
  const ly = top + 0.45, sy = ly + lh + 0.45, ey = sy + sh + 0.6, eh = 0.62;
  // 꺼진 서버 = 상자 오른쪽 위 ✕(6회차: 점선 테두리는 '필요할 때만'이라 쓰지 않는다)
  const off = (x, y, w) => txt("✕", { x: x + w - 0.33, y: y + 0.03, w: 0.3, h: 0.3, fontSize: 18, bold: true, align: "center", valign: "middle", color: C.accent1 });
  const step = (x, y, n) => orderBadge(x, y, n);
  [["평상시", 0], ["주 서버 꺼짐", 1], ["30초 (TTL) 뒤", 2]].forEach(([title, k]) => {
    const x0 = M + k * (pw + 0.25), sx1 = x0 + 0.12, sx2 = x0 + pw - 0.12 - sw, c1 = sx1 + sw / 2, c2 = sx2 + sw / 2;
    box(x0, top, pw, ph, C.background1, { line: "E5E7EB", lineW: 0.75 });
    txt(title, { x: x0 + 0.15, y: top + 0.04, w: pw - 0.3, h: 0.36, fontSize: 16, bold: true, valign: "middle", color: C.text1 });
    node(x0 + 0.12, ly, pw - 0.24, lh, "DB 입구", "HAProxy :5432", { titlePt: 14, subPt: 12 });
    // etcd 3대(열쇠 장부)
    const ew = (pw - 0.24 - 0.2) / 3;
    cur.addShape(pres.ShapeType.rect, { x: x0 + 0.06, y: ey - 0.06, w: pw - 0.12, h: eh + 0.12, fill: { type: "none" }, line: { color: THEME.colors.accent4, width: 1 }, objectName: `zone-${++seq}` });
    ["db-1", "db-2", "obs"].forEach((n, i) => node(x0 + 0.12 + i * (ew + 0.1), ey, ew, eh, "etcd", n, { titlePt: 13, subPt: 12 }));
    txt("열쇠 장부 · 2대가 같으면 확정", { x: x0 + 0.06, y: ey + eh + 0.08, w: pw - 0.12, h: 0.28, fontSize: 12, bold: true, align: "center", color: C.accent3 });
    if (k === 0) {
      node(sx1, sy, sw, sh, "주 서버", "열쇠 있음", { titlePt: 15, subPt: 12, lineW: 3 });
      node(sx2, sy, sw, sh, "대기 서버", "사본 받음", { titlePt: 15, subPt: 12 });
      arrow(c1, ly + lh, c1, sy, "주문", { labelW: 0.7 });
      arrow(c1, sy + sh, c1, ey - 0.06, "연장 10초", { labelW: 0.95 });
      step(c1 - 0.3, (sy + sh + ey) / 2 - 0.03, 1);
      arrow(c2, sy + sh, c2, ey - 0.06, "지켜봄", { conn: true, left: true, labelW: 0.7 });
    } else if (k === 1) {
      chip(sx1, sy, sw, sh, "주 서버", "ng", { sub: "꺼짐", pt: 15, subPt: 12 });
      off(sx1, sy, sw);
      node(sx2, sy, sw, sh, "대기 서버", "기한 끝나길\n기다림", { titlePt: 15, subPt: 12 });
      vBlocked(c1, ly + lh, sy);
      vBlocked(c1, sy + sh, ey - 0.06);
      txt("연장 끊김", { x: c1 + 0.2, y: (sy + sh + ey) / 2 - 0.13, w: 0.9, h: 0.26, fontSize: 12, color: C.accent3 });
      step(c1 - 0.3, (sy + sh + ey) / 2 - 0.03, 2);
      arrow(c2, sy + sh, c2, ey - 0.06, "지켜봄", { conn: true, left: true, labelW: 0.7 });
    } else {
      chip(sx1, sy, sw, sh, "옛 주 서버", "ng", { sub: "꺼짐", pt: 15, subPt: 12 });
      off(sx1, sy, sw);
      chip(sx2, sy, sw, sh, "새 주 서버", "ok", { sub: "열쇠 가져감 = 승격", pt: 15, subPt: 12 });
      arrow(c2, ly + lh, c2, sy, "새 주 서버로", { left: true, labelW: 1.15 });
      step(c2 + 0.3, (ly + lh + sy) / 2 - 0.03, 4);
      arrow(c2, sy + sh, c2, ey - 0.06, "열쇠 가져감", { left: true, labelW: 1.0 });
      step(c2 + 0.3, (sy + sh + ey) / 2 - 0.03, 3);
    }
  });
  // 낱말 띠
  const by = top + ph + 0.2, bw = (CW - 0.45) / 4, bh = YB - by;
  [["Patroni", "DB 옆 관리자"], ["etcd", "열쇠 장부 · 3대 · 과반수"], ["TTL 30초", "연장 없이 버티는 시간"], ["승격", "대기 서버가 쓰기 가능해짐"]]
    .forEach(([t, s], i) => node(M + i * (bw + 0.15), by, bw, bh, t, s, { titlePt: 15, subPt: 13, fill: C.background2, line: C.background2 }));
}

content("DB 두 대: 구성",
  "12/4(9단계)에 DB를 두 대로 늘렸다. 상자 윗줄은 하는 일, 아랫줄은 제품이다(기술 스택 장의 약속). 앱은 DB에 바로 붙지 않고 DB 입구(HAProxy :5432)로 붙는다. DB 입구는 로드밸런서 VM ti-lb-1의 DB 쪽이다(:80 쪽은 요청 나눔). 화면의 '= ti-lb-1의 DB 쪽' 꼬리표가 그 뜻이다. "
  + "HAProxy는 1초마다 두 DB의 Patroni REST(:8008)에 /primary를 묻는다(회색 꺾쇠 = HAProxy가 연결을 건다). 주 서버는 200, 대기 서버는 503을 준다(12/4 ti-lb-1에서 curl로 확인: 192.168.80.21 → 200, 192.168.80.22 → 503). 200을 준 쪽에만 쓰기를 보낸다. "
  + "두 DB의 Patroni는 etcd 3대 모두와 이야기한다(묶음 테두리로 그렸다). 주 서버 Patroni는 열쇠를 10초마다 연장하고, 대기 서버 Patroni는 지켜보다가 30초(TTL) 동안 연장이 없으면 자기 DB를 승격시킨다(대기 서버 안의 '승격' 화살표, 회색 꼬리표가 규칙). "
  + "복제는 12/4부터 동기(대기 서버가 받아 적은 뒤 응답) + 강등 허용이다(→ 고립 · 상태도 장). WAL 보관은 주 서버가 WAL-G 저장소로 하고, 보관 위치가 하나라 어느 쪽이 주 서버여도 백업 이력이 이어진다. 대기 서버도 스트리밍으로 못 받은 WAL을 그 저장소에서 받는다(→ 되붙기 장. 보고서 그림 115의 7번이고 이 장에는 그리지 않았다). 검은 원의 번호는 보고서 그림 115와 같다: 1 앱의 쓰기, 2 HAProxy의 /primary 점검, 3 주 서버로만 쓰기, 4 열쇠 연장, 5 복제, 6 WAL 보관. "
  + `기존 DB는 지우지 않고 Patroni가 넘겨받았다(타임라인 TL 15 → 16(12/4 넘겨받기, 근거 023804-switchover/patroni-before.json TL 16 · 트러블슈팅 016). 25장의 TL 16(12/1)과는 다른 일이다. ${TL_TAG}). 데이터는 9.5MB에서 5GB(2,600만 행)로 키웠다. `
  + "한계 상자: etcd와 Patroni REST에는 인증도 TLS도 없다. DB 5432는 SCRAM 비밀번호 인증이고 서버 인증서는 자체 서명이다(ansible/roles/postgresql/templates/pg_hba.conf.j2, postgresql.base.conf.j2 ssl = on · snakeoil). 앱 접속 문자열에 인증서 검증 설정이 없고 앱 연결의 TLS 사용은 확인하지 않았다(복제 연결은 12/4 pg_stat_ssl에서 TLSv1.3)(ansible/roles/etcd/tasks/main.yml 2~3행, ansible/roles/patroni/templates/config.yml.j2 9행 listen 0.0.0.0:8008). 서비스망 안에서만 열고, ufw로 etcd(2379~2380)는 구성원끼리만, :8008은 로드밸런서·관측·DB 서버에서만 받는다(etcd tasks 32~38행, patroni tasks 63~70행). 관측 서버가 과반수의 한 표라 관측 서버가 뚫리면 장부도 흔들린다. "
  + "7회차 풀이: 503·200은 웹의 응답 번호로, /primary에 대기 서버는 503(주 서버 아님), 주 서버는 200(주 서버임)으로 답한다. SCRAM은 비밀번호를 그대로 보내지 않고 알고 있음을 증명하는 로그인 방식이다. 자체 서명 인증서는 공인 기관이 아니라 서버가 스스로 서명한 인증서라 상대가 진짜인지 검증하기 어렵다. 평문은 암호화 없이 그대로 오가는 통신이라 길목에서 가로채면 읽힌다. 과반수는 3대 중 2대다. "
  + "한계 상자는 둘로 갈린다: DB 5432는 인증이 있고 암호화는 확인하지 않았다(주황), etcd 2379·2380과 REST 8008은 인증도 암호화도 없다. 둘을 한 덩어리로 읽지 않는다. 검은 원 1~3은 쓰기 요청 하나가 거치는 차례이고, 회색 원 4~6(열쇠 연장·복제·WAL 보관)은 요청과 상관없이 늘 도는 일이라 순서가 아니다. 보고서 그림 115에는 7번(대기 서버가 저장소에서 WAL 받기)이 더 있다. 신뢰 경계를 공격자 위치 × 포트 표 그림으로 보이는 일은 남은 것이다. 상세: docs/stages/09-replication-failover.md, 보고서 5.13절.");
{
  const ry = Y0, rh = 0.8, zx2 = M + 2.2, zw = 3.3, zx1 = zx2 + zw + 0.55, zy = ry + rh + 0.6, zh = 2.15;
  node(M, ry, 1.75, rh, "웹 서버 2대", "앱", { titlePt: 15, subPt: 13 });
  node(zx2, ry, zx1 + zw - zx2, rh, "DB 입구", "HAProxy :5432 · /primary 1초마다", { titlePt: 15, subPt: 13 });
  txt("= ti-lb-1의 DB 쪽", { x: zx1 + zw + 0.15, y: ry, w: W - M - zx1 - zw - 0.15, h: rh, fontSize: 12, valign: "middle", color: C.accent3 });
  arrow(M + 1.75, ry + rh / 2, zx2, ry + rh / 2, "쓰기");
  // DB 두 대: 왼쪽 대기, 오른쪽 주(굵은 테두리)
  zone(zx2, zy, zw, zh, "ti-db-2 · 대기", { pt: 13 });
  zone(zx1, zy, zw, zh, "ti-db-1 · 주", { pt: 13, lineW: 3 });
  const py = zy + 0.42, ph = 0.68, ay = py + ph + 0.36, bw = zw - 0.3;
  node(zx2 + 0.15, py, bw, ph, "사본 받기 · 동기", "PostgreSQL", { titlePt: 14, subPt: 12 });
  node(zx2 + 0.15, ay, bw, ph, "주 서버 지켜보기", "Patroni :8008", { titlePt: 14, subPt: 12 });
  node(zx1 + 0.15, py, bw, ph, "쓰기 받기", "PostgreSQL", { titlePt: 14, subPt: 12 });
  node(zx1 + 0.15, ay, bw, ph, "열쇠 연장", "Patroni :8008", { titlePt: 14, subPt: 12 });
  arrow(zx2 + 0.75, ay, zx2 + 0.75, py + ph, "승격 · 30초 연장 없으면", { labelW: 2.45 });
  // DB 입구 → 두 DB(/primary 점검), 쓰기는 주 서버만
  arrow(zx2 + zw - 0.5, ry + rh, zx2 + zw - 0.5, zy, "대기 서버 답 503", { conn: true, left: true, labelW: 1.6 });
  arrow(zx1 + zw - 1.0, ry + rh, zx1 + zw - 1.0, zy, "주 서버 답 200", { conn: true, left: true, labelW: 1.4 });
  arrow(zx1 + zw - 0.3, ry + rh, zx1 + zw - 0.3, py, "쓰기", { labelW: 0.55 });
  arrow(zx1 + 0.15, py + ph / 2, zx2 + 0.15 + bw, py + ph / 2, "복제");
  // WAL 보관
  const sx = zx1 + zw + 0.45, swd = W - M - sx;
  node(sx, py, swd, ph, "WAL 보관", "WAL-G 저장소", { titlePt: 14, subPt: 12 });
  arrow(zx1 + 0.15 + bw, py + ph / 2, sx, py + ph / 2, "보관", { below: true, lx: zx1 + zw, lw: sx - zx1 - zw });
  // etcd 3대(묶음)
  const ey = zy + zh + 0.55, eh = YB - ey;
  zone(zx2, ey, zx1 + zw - zx2, eh, "열쇠 장부 · etcd 3대 · 3대 중 2대가 같으면 확정", { pt: 13 });
  const ew = (zx1 + zw - zx2 - 0.3 - 0.3) / 3;
  ["db-1", "db-2", "obs"].forEach((n, i) => node(zx2 + 0.15 + i * (ew + 0.15), ey + 0.4, ew, eh - 0.5, `etcd · ${n}`, null, { titlePt: 13 }));
  arrow(zx2 + 1.9, ay + ph, zx2 + 1.9, ey, "지켜봄", { conn: true, labelW: 0.8 });
  arrow(zx1 + 1.6, ay + ph, zx1 + 1.6, ey, "연장 10초", { labelW: 1.0 });
  // 7회차: 한계 상자를 5432(인증 있음 · 암호화 확인 안 함)와 etcd·REST(인증 없음 · 평문)로 갈라 쓴다.
  {
    const ly = ay - 0.12, lh = YB - ly;
    box(sx, ly, swd, lh, C.background1, { line: THEME.colors.accent1, lineW: 1.5 });
    const B = (t, o = {}) => ({ text: t, options: { bold: true, fontSize: 13, color: C.text1, ...o } });
    cur.addText([B("한계", { breakLine: true, color: C.accent3 }),
      B("DB 5432", { breakLine: true }), B("인증 있음 (SCRAM)", { breakLine: true }), B("암호화 확인 안 함", { breakLine: true, color: THEME.colors.accent1 }),
      B("etcd 2379·2380", { breakLine: true }), B("REST 8008", { breakLine: true }), B("인증 없음 · 평문", { breakLine: true }), B("(가로채면 읽힘)", { breakLine: true, bold: false }),
      B("관측 서버 = 한 표", { breakLine: true }), B("ufw: 구성원 · LB만")],
      { isTextBox: true, x: sx + 0.1, y: ly, w: swd - 0.2, h: lh, margin: 0, valign: "middle", align: "left", objectName: `lim-${++seq}` });
    if (need("인증 없음 · 평문(가로채면 읽힘)", swd - 0.2, 13) > 2 * em(13) * 1.3 + 0.01) fail("한계 상자 줄바꿈");
    if (10 * em(13) * 1.3 > lh) fail(`62장 한계 상자가 넘친다: ${(10 * em(13) * 1.3).toFixed(2)} > ${lh.toFixed(2)}`);
  }
  arrowKey(M, zy + 0.2, true);
  orderBadge(M + 0.2, zy + 1.3, 1);
  txt("1~3 요청 차례", { x: M + 0.45, y: zy + 1.15, w: 1.5, h: 0.3, fontSize: 12, valign: "middle", color: C.accent3 });
  orderBadge(M + 0.2, zy + 1.7, 4, THEME.colors.accent3);
  txt("4~6 늘 도는 일", { x: M + 0.45, y: zy + 1.55, w: 2.0, h: 0.3, fontSize: 12, valign: "middle", color: C.accent3 });
  // 7회차: 차례는 보고서 그림 115와 같은 번호(1 쓰기 2 점검 3 쓰기 보냄 4 열쇠 연장 5 복제 6 WAL 보관). 7(대기 서버가 저장소에서 WAL 받기)은 이 장에 그리지 않고 노트에만 둔다.
  const mid = (ry + rh + zy) / 2;
  orderBadge(M + 2.0, ry + rh / 2 + 0.32, 1);
  orderBadge(6.5, mid, 2);
  orderBadge(zx1 + zw - 0.3 - 0.3, mid, 3);
  orderBadge(zx1 + 1.6 - 0.3, ay + ph + 0.4, 4, THEME.colors.accent3);
  orderBadge((zx1 + zx2 + zw) / 2, py + ph / 2 + 0.3, 5, THEME.colors.accent3);
  orderBadge(zx1 + zw + 0.2, py + ph / 2 - 0.38, 6, THEME.colors.accent3);
}

// 6회차 약속 3: 주 서버 꺼짐(050827)의 차례는 보고서 r5b-failover-lane과 같은 1~5. etcd 기다림은 번호 없는 회색 띠.
// 아래 막대 세 칸: 승격 30.7 | 넣음까지 0.9 | 첫 성공까지 2.7 (probe.tsv에서 ti-db-1 무게가 2가 된 시각 = 넣음)
const crashProbe = (() => {
  const d = "replication/20261204-050827-primary-crash", tf = f9.crashA.events.t_fault;
  const rows = fs.readFileSync(path.join(REPORTS, d, "probe.tsv"), "utf8").split("\n").filter(Boolean).map((l) => l.split("\t"));
  const t = (pred) => Number(rows.find((r) => Number(r[0]) >= tf && pred(r))[0]) - tf;
  return { out: t((r) => /ti-db-2=0/.test(r[3])), in: t((r) => /ti-db-1=2/.test(r[3])) };
})();
if (f1(crashProbe.out) !== "4.2" || f1(crashProbe.in) !== "31.7") throw new Error(`050827 probe 값이 예상과 다르다: ${crashProbe.out}, ${crashProbe.in}`);
content("주 서버 꺼짐 → 넘겨받기",
  "주 서버 VM을 강제로 끈 실험(비동기 복제, TTL 30, 초당 20건, 실행 docs/reports/replication/20261204-050827-primary-crash, 1회). 이 실행의 주 서버는 ti-db-2, 대기 서버는 ti-db-1이었다(patroni-before.json: ti-db-2 Leader). 가로는 시간(장애 = 0초), 세로는 구성 요소 다섯 줄이다. 검은 원은 보고서 그림 r5b-failover-lane과 같은 1~5다. "
  + `1 0초 주 서버 꺼짐. 그 순간부터 쓰기가 실패한다(첫 실패 +${f1(f9.crashA.first_failure_offset)}초). 2 +${f1(crashProbe.out)}초 DB 입구(HAProxy :5432)가 꺼진 주 서버를 점검 실패로 뺀다(probe.tsv). `
  + "번호 없는 회색 띠: etcd에서는 열쇠 연장이 끊긴 채 기한(TTL 30초)이 지나기를 기다린다. 마지막 연장이 장애 몇 초 전이었는지에 따라 실제로 남은 기한은 30초보다 짧을 수 있다. "
  + `3 +${f1(ev9(f9.crashA, "t_new_primary"))}초 대기 서버(ti-db-1)의 Patroni가 열쇠를 잡고 승격, /primary가 200이 된다. 4 +${f1(crashProbe.in)}초 DB 입구가 새 주 서버를 넣는다(probe.tsv의 무게가 2가 된 시각). 5 +${f1(f9.crashA.recovered_offset)}초 첫 성공. `
  + `아래 막대 세 칸: 승격까지 ${f1(ev9(f9.crashA, "t_new_primary"))}초 | 넣음까지 ${f1(crashProbe.in - ev9(f9.crashA, "t_new_primary"))}초 | 첫 성공까지 ${f1(f9.crashA.recovered_offset - crashProbe.in)}초. 마지막 ${f1(f9.crashA.recovered_offset - crashProbe.in)}초 동안 무엇을 기다렸는지(앱의 DB 연결 다시 맺기 등)는 확인하지 않았다. `
  + `쓰기 중단(첫 실패 → 다시 성공) ${sec1(f9.crashA.write_outage_seconds)}. 손실 0건(응답받은 주문 ${num(f9.crashA.acked)}건이 모두 남음). `
  + `† 동기 복제의 같은 실험(051148, 다른 실행)은 ${sec1(f9.crashS.write_outage_seconds)}, 승격 +${f1(ev9(f9.crashS, "t_new_primary"))}초였다. 기한을 10초로 줄이면(051458) ${sec1(f9.crash10.write_outage_seconds)}.`, "failover");
{
  const lanes = [["사용자"], ["DB 입구", "HAProxy :5432"], ["주 서버", "ti-db-2 · 이 실행"], ["대기 서버", "ti-db-1"], ["etcd"]];
  const lw = 1.6, x0 = M + lw + 0.25, x1 = W - M - 0.15, tmax = 40;
  const X = (t) => x0 + (t / tmax) * (x1 - x0), ly0 = Y0 + 0.05, lh = 0.62, lg = 0.08, Ly = (i) => ly0 + i * (lh + lg);
  lanes.forEach(([n, sub], i) => {
    box(M, Ly(i), lw, lh, C.text2);
    const runs = [{ text: n, options: { fontSize: sub ? 15 : 17, bold: true, color: C.background1, breakLine: !!sub } }];
    if (sub) runs.push({ text: sub, options: { fontSize: 12, color: C.background1 } });
    cur.addText(runs, { isTextBox: true, x: M, y: Ly(i), w: lw, h: lh, margin: 0, align: "center", valign: "middle", objectName: `lane-${++seq}` });
    seg(x0, Ly(i) + lh, x1, Ly(i) + lh, { color: "E5E7EB", width: 0.75 });
  });
  const tN = ev9(f9.crashA, "t_new_primary"), tR = f9.crashA.recovered_offset, tIn = crashProbe.in, out = f9.crashA.write_outage_seconds;
  // 사용자: 쓰기 중단 막대
  bar(X(0), Ly(0) + 0.13, X(tR) - X(0), lh - 0.26, THEME.colors.lt2, THEME.colors.accent4);
  txt(`쓰기 중단 ${sec1(out)} · 첫 실패 → 다시 성공`, { x: X(4), y: Ly(0), w: X(30) - X(4), h: lh, fontSize: 13, bold: true, valign: "middle", color: C.text1 });
  // etcd: 기한 기다림(번호 없는 회색 띠)
  bar(X(0), Ly(4) + 0.13, X(tN) - X(0), lh - 0.26, C.background2, null);
  txt("연장 없음 · 기한 (TTL 30초) 기다림", { x: X(1), y: Ly(4), w: X(29) - X(1), h: lh, fontSize: 13, bold: true, valign: "middle", color: C.accent3 });
  // 사건(검은 원 차례 1~5)
  const evAt = (n, t, lane, label, kind, w = 1.75, side = "right") => {
    const cx = X(t), cy = Ly(lane) + lh / 2;
    if (kind) chip(side === "right" ? cx + 0.05 : cx - 0.05 - w, Ly(lane) + 0.08, w, lh - 0.16, label, kind, { pt: 13 });
    else node(side === "right" ? cx + 0.05 : cx - 0.05 - w, Ly(lane) + 0.08, w, lh - 0.16, label, null, { titlePt: 13 });
    orderBadge(cx, cy - lh / 2 + 0.02, n);
  };
  evAt(1, 0, 2, "꺼짐 0", "ng", 1.0);
  evAt(2, crashProbe.out, 1, `옛 주 서버 뺌 +${f1(crashProbe.out)}`, null, 2.0);
  evAt(3, tN, 3, `승격 +${f1(tN)}`, "ok", 1.6, "left");
  evAt(4, tIn, 1, `새 주 서버 넣음 +${f1(tIn)}`, null, 2.3, "left");
  evAt(5, tR, 0, `첫 성공 +${f1(tR)}`, "ok", 1.6);
  arrow(X(tN), Ly(3) + lh, X(tN), Ly(4) + 0.13, "열쇠 잡음", { left: true, labelW: 0.9 });
  // 시간축
  const ay = Ly(5) + 0.02;
  seg(x0, ay, x1, ay, { width: 1 });
  [0, 10, 20, 30, 40].forEach((t) => { seg(X(t), ay, X(t), ay + 0.08, { width: 1 }); txt(`${t}`, { x: X(t) - 0.3, y: ay + 0.08, w: 0.6, h: 0.24, fontSize: 12, align: "center", color: C.accent3 }); });
  txt("초 (장애 = 0)", { x: M, y: ay + 0.04, w: lw, h: 0.28, fontSize: 12, align: "right", color: C.accent3 });
  // 34.3 = 30.7 | 0.9 | 2.7
  const by = ay + 0.42, bh = 0.5;
  bar(X(0), by, X(tN) - X(0), bh, C.background2, THEME.colors.dk2);
  txt(`승격까지 ${f1(tN)}초`, { x: X(0), y: by, w: X(tN) - X(0), h: bh, fontSize: 13, bold: true, align: "center", valign: "middle", color: C.text1 });
  bar(X(tN), by, X(tIn) - X(tN), bh, THEME.colors.accent4, THEME.colors.dk2);
  bar(X(tIn), by, X(tR) - X(tIn), bh, THEME.colors.dk2, THEME.colors.dk2);
  const vy = by + bh + 0.03;
  txt(f1(tIn - tN), { x: X((tN + tIn) / 2) - 0.25, y: vy, w: 0.5, h: 0.26, fontSize: 12, bold: true, align: "center", color: C.text1 });
  txt(f1(tR - tIn), { x: X((tIn + tR) / 2) - 0.25, y: vy, w: 0.5, h: 0.26, fontSize: 12, bold: true, align: "center", color: C.text1 });
  cur.addText([{ text: `${f1(tIn - tN)} = 승격 → 넣음 · ${f1(tR - tIn)} = 넣음 → 첫 성공 `, options: { color: C.text1 } },
               { text: "(무엇을 기다렸는지 확인 안 함)", options: { color: C.accent1 } }],
    { isTextBox: true, x: X(0), y: vy + 0.02, w: X(tN) - X(0) - 0.6, h: 0.26, margin: 0, fontSize: 12, align: "right", valign: "middle", objectName: `text-${++seq}` });
  refBox(X(tR) + 0.15, by, x1 - X(tR) - 0.15, bh, `† 동기 ${sec1(f9.crashS.write_outage_seconds)}`, 12);
}

content("쓰기 비용: 동기 복제 = 왕복 시간",
  "주 서버 안에서 pgbench(4 클라이언트, 30초)로 작은 INSERT의 커밋 지연을 쟀다(docs/reports/replication/20261204-042934-write-cost/results.jsonl, 조건마다 1회). 같은 호스트의 VM끼리라 왕복이 0.3ms여서, DB VM마다 송신에 지연(netem)을 넣어 다른 건물을 흉내 냈다. 넣은 값은 VM마다 5·20ms이고 오가는 길 둘 다에 걸리므로 왕복은 그 두 배인 10·40ms다(chaos/write-cost.sh 9행). "
  + "p50은 절반이 이보다 빨랐다는 값(중앙값), tps는 초당 처리한 건수다. 동기(대기 서버가 받아 디스크에 쓴 뒤 응답)는 커밋 지연이 왕복 시간을 그대로 따라간다. "
  + "같은 왕복끼리 비교하면: 0.3ms에서 동기 937 대 비동기 1,727 tps(약 54%), 10ms에서 290 대 1,728(약 17%), 40ms에서 91 대 647(약 14%). 커밋 지연 p50은 0.3ms에서 1.6 → 2.4ms, 40ms에서 6.0 → 42.3ms다. "
  + "이 프로젝트는 같은 호스트(맨 위 묶음)라 동기 복제의 비용이 작아서 운영에 동기를 적용했다(→ 상태도 장). 비동기의 40ms 처리량이 10ms보다 떨어진 까닭은 확인하지 않았다.");
{
  const by = (m, d) => wc9.find((r) => r.mode === m && r.delay_ms === d);
  const ASYNC = "D1D5DB", SYNC = THEME.colors.dk2;
  const items = [];
  [0, 5, 20].forEach((d, k) => {
    const rtt = by("async", d).rtt_ms;
    [["async", "비동기", ASYNC], ["sync", "동기", SYNC]].forEach(([m, name, color], j) => {
      const r = by(m, d);
      items.push({ label: `왕복 ${rtt < 1 ? rtt.toFixed(1) : Math.round(rtt)}ms · ${name}`, value: r.p50_ms, color, gap: j === 0 && k > 0 ? 0.25 : 0,
        text: `${r.p50_ms.toFixed(1)}ms · ${num(Math.round(r.tps))} tps` });
    });
  });
  const bw = CW - 3.0;
  bars(M, Y0, bw, items, { title: "커밋 지연 p50 (ms) · 처리량 (tps)", labelW: 2.9, rowH: 0.56, valueW: 2.3 });
  const bl = bars.last;
  // 맨 위 묶음 = 이 프로젝트
  const gy = items[0]._y, gx = M + 6.0, gw = 2.6;
  box(gx, gy + 0.08, gw, 2 * bl.rh - 0.16, C.background1, { line: THEME.colors.dk2, lineW: 1.25 });
  txt("← 이 프로젝트 (같은 호스트)", { x: gx + 0.1, y: gy, w: gw - 0.2, h: 2 * bl.rh, fontSize: 13, bold: true, valign: "middle", color: C.text1 });
  // 범례
  const ky = Y0 + 0.02, kx = M + bw + 0.2;
  bar(kx, ky + 0.06, 0.4, 0.2, ASYNC, null); txt("비동기", { x: kx + 0.5, y: ky, w: 1.0, h: 0.32, fontSize: 13, valign: "middle", color: C.text1 });
  bar(kx + 1.4, ky + 0.06, 0.4, 0.2, SYNC, null); txt("동기", { x: kx + 1.9, y: ky, w: 0.8, h: 0.32, fontSize: 13, valign: "middle", color: C.text1 });
  // 아래 띠: 낱말
  const ty = bl.bottom + 0.2, th = YB - ty;
  const tw = (CW - 0.3) / 3;
  [["p50", "절반이 이보다 빠름"], ["tps", "초당 처리 건수"], ["왕복 10 · 40ms", "다른 건물 흉내 (netem)"]]
    .forEach(([t, s], i) => node(M + i * (tw + 0.15), ty, tw, th, t, s, { titlePt: 14, subPt: 13, fill: C.background2, line: C.background2 }));
}

// 고립 실험의 맞바꿈(6회차 약속 5): 가로 = 쓰기 중단(초), 세로 = 응답받고 잃은 주문(건). 비동기 = 주황 테두리, 동기 = 청록.
function tradeDots(x, y, w, h) {
  box(x, y, w, h, C.background1, { line: "E5E7EB", lineW: 0.75 });
  txt("주 서버 고립 · 맞바꿈", { x: x + 0.12, y: y + 0.06, w: w - 0.24, h: 0.3, fontSize: 13, bold: true, color: C.text1 });
  txt("잃은 주문 (건) ↑", { x: x + 0.12, y: y + 0.4, w: w - 0.24, h: 0.26, fontSize: 12, color: C.accent3 });
  const px0 = x + 0.55, px1 = x + w - 0.25, py0 = y + 0.85, py1 = y + h - 1.95, xmax = 40, ymax = 100;
  const PX = (v) => px0 + (v / xmax) * (px1 - px0), PY = (v) => py1 - (v / ymax) * (py1 - py0);
  seg(px0, py0 - 0.05, px0, py1, { width: 1 }); seg(px0, py1, px1, py1, { width: 1 });
  [0, 20, 40].forEach((t) => { seg(PX(t), py1, PX(t), py1 + 0.06, { width: 1 }); txt(String(t), { x: PX(t) - 0.25, y: py1 + 0.06, w: 0.5, h: 0.22, fontSize: 12, align: "center", color: C.accent3 }); });
  [0, 50, 100].forEach((v) => { seg(px0 - 0.06, PY(v), px0, PY(v), { width: 1 }); txt(String(v), { x: px0 - 0.5, y: PY(v) - 0.11, w: 0.4, h: 0.22, fontSize: 12, align: "right", color: C.accent3 }); });
  txt("쓰기 중단(초) = 첫 실패 → 다시 성공 · 장애 0초 기준 아님 →", { x: x + 0.12, y: py1 + 0.3, w: w - 0.24, h: 0.46, fontSize: 12, align: "right", color: C.accent3 });
  const A = f9.partA, S = f9.partS, d = 0.24;
  dotAt(PX(A.write_outage_seconds), PY(A.lost), d, THEME.colors.lt1, THEME.colors.accent1);
  cur.addShape(pres.ShapeType.ellipse, { x: PX(A.write_outage_seconds) - d / 2, y: PY(A.lost) - d / 2, w: d, h: d, fill: { type: "none" }, line: { color: THEME.colors.accent1, width: 2.5 }, objectName: `dot-${++seq}` });
  txt(`비동기 ${f1(A.write_outage_seconds)}초 · ${A.lost}건`, { x: px0 + 0.1, y: PY(A.lost) + 0.16, w: px1 - px0 - 0.1, h: 0.28, fontSize: 12, bold: true, color: C.text1 });
  dotAt(PX(S.write_outage_seconds), PY(S.lost), d, THEME.colors.accent2, THEME.colors.accent2);
  txt(`동기 ${f1(S.write_outage_seconds)}초 · ${S.lost}건`, { x: px0 + 0.1, y: PY(S.lost) - 0.42, w: px1 - px0 - 0.1, h: 0.28, fontSize: 12, bold: true, align: "right", color: C.text1 });
  const ty = py1 + 0.82;
  txt(`짧은 중단 + 손실 ${A.lost}\n↔ 긴 중단 + 손실 ${S.lost}`, { x: x + 0.12, y: ty, w: w - 0.24, h: 0.5, fontSize: 12, bold: true, align: "center", valign: "middle", color: C.text1 });
  chip(x + 0.12, ty + 0.55, w - 0.24, y + h - ty - 0.67, "운영은 동기", "ok", { pt: 13 });
}

content("장애 아홉 가지 + 정책 적용 뒤 재실험 1",
  "초당 20건의 주문을 요청 나눔(HAProxy :80)으로 보내면서 장애를 냈다. 각 1회. 막대 길이는 쓰기 중단(첫 실패 → 다시 성공)이다. 주 서버가 바뀐 실행은 두 칸으로 쌓았다: 연회색 = 첫 실패 → 승격, 진회색 = 승격 → 다시 성공. 흰 막대는 주 서버가 그대로였다. 주황 테두리는 응답받은 주문을 잃은 실행이다. 세로 회색 선은 TTL 30초. 보고서 그림 s9-failover와 같은 막대·범례다. "
  + `주 서버 꺼짐: 손실 없이 기한(TTL 30초)을 기다린 뒤 승격해 ${sec1(f9.crashA.write_outage_seconds)}(비동기)·${sec1(f9.crashS.write_outage_seconds)}(동기), TTL 10이면 ${sec1(f9.crash10.write_outage_seconds)}. `
  + `대기 서버 꺼짐: 동기 복제는 대기 서버가 사라져도 쓰기가 멈췄다. 강등을 허용해도 Patroni가 비동기로 강등하기 전까지 ${sec1(f9.repS.write_outage_seconds)}, 엄격 모드는 대기 서버가 돌아올 때까지 ${sec1(f9.repStrict.write_outage_seconds)}. `
  + `주 서버 고립(비동기): 응답받은 주문 ${f9.partA.lost}건 손실, 쓰기 중단 ${sec1(f9.partA.write_outage_seconds)}(→ 다음 장). 같은 고립을 운영 정책(동기 + 강등 허용) 적용 뒤 다시 하자 ${sec1(f9.partS.write_outage_seconds)}, 손실 0건. 그래서 제목이 '아홉 + 재실험 1'이고 막대는 10개다. `
  + "Patroni만 멈춤: 멈춘 Patroni가 자기 DB를 물러나게 하지 못해 DB 두 대가 쓰기 가능(split-brain)했지만 DB 입구(HAProxy :5432)가 옛 주 서버를 +3.2초에 먼저 빼서 손실 0(probe.tsv: /primary 무응답 +0.3초, ti-db-2 무게 0 +3.2초). 이 실행은 스크립트 버그로 장애가 60초가 아니라 약 16분(972초) 이어졌다(chaos/failover-drill.sh 주석). "
  + `패킷 손실 40%: TTL 10에서만 전환이 일어났고 쓰기 중단은 줄지 않았다(${sec1(f9.flaky10.write_outage_seconds)}). 옛 주 서버는 +12.0초에 물러나기 시작했지만(patroni-log-ti-db-1.txt 14:46:43.906 'demoting self'), 승격은 손실을 푼 뒤(+${f1(ev9(f9.flaky10, "t_heal"))}초 해제, +${f1(ev9(f9.flaky10, "t_new_primary"))}초 승격, events.json)에 일어났다. 그래서 '흔들리는 망에서 전환했다'고 읽으면 안 된다. 막대 안의 세로 눈금이 손실 해제 시각이다. TTL 30에서는 전환 없이 ${sec1(f9.flaky30.write_outage_seconds)} 동안 쓰기가 끊겼는데, 그 원인은 확인하지 않았다. `
  + `오른쪽 점 두 개: 같은 고립 실험의 맞바꿈이다. 가로 = 쓰기 중단(첫 실패 → 다시 성공), 세로 = 응답받고 잃은 주문. 비동기(052428) ${f1(f9.partA.write_outage_seconds)}초 · ${f9.partA.lost}건(주황 테두리 = 손실), 동기(060535) ${f1(f9.partS.write_outage_seconds)}초 · ${f9.partS.lost}건(청록 = 채택). 막대만 보면 비동기가 짧아 좋아 보이지만, 짧은 중단의 대가가 응답받은 주문 ${f9.partA.lost}건이다. 운영은 동기 + 강등 허용으로 정했다. 각 1회. `
  + `† 비교: DB 한 대 때 디스크 손실 복구(복구 흐름 a)는 사람이 장애 직후 바로 복구를 시작해 ${range([...chaos.s60, ...chaos.s10].map((r) => r.measured_rto_seconds))}초였다(다른 실행). 출처 docs/reports/replication/<실행 ID>-<모드>/result.json. 스크립트 코드(T2~T5)는 보고서 부록 표에만 둔다.`);
{
  const rows = [["주 서버 꺼짐", "비동기 · TTL 30", f9.crashA], ["주 서버 꺼짐", "동기 · TTL 30", f9.crashS], ["주 서버 꺼짐", "비동기 · TTL 10", f9.crash10],
    ["대기 서버 꺼짐", "동기 (강등 허용)", f9.repS], ["대기 서버 꺼짐", "동기 (엄격)", f9.repStrict],
    ["주 서버 고립", "비동기", f9.partA], ["주 서버 고립", "동기 (정책 적용 뒤)", f9.partS], ["Patroni 멈춤", "비동기", f9.freeze],
    ["패킷 손실 40%", "TTL 10", f9.flaky10], ["패킷 손실 40%", "TTL 30", f9.flaky30]];
  const l1 = 1.7, l2 = 1.85, x0 = M + l1 + l2 + 0.1, x1 = M + 6.9, vmax = 90, X = (v) => x0 + (v / vmax) * (x1 - x0);
  const top = Y0 + 0.05, axisH = 0.72, rh = (YB - top - axisH - 0.5) / rows.length, LIGHT = "E5E7EB", DARK = THEME.colors.accent3;
  const DOT_X = W - M - 2.75; // 오른쪽 맞바꿈 점 그림(6회차 약속 5)
  rows.forEach(([what, cond, r], i) => {
    const y = top + i * rh, bh = rh * 0.6, yb = y + (rh - bh) / 2, out = r.write_outage_seconds;
    txt(what, { x: M, y, w: l1, h: rh, fontSize: 13, bold: true, valign: "middle", color: C.text1 });
    txt(cond, { x: M + l1, y, w: l2, h: rh, fontSize: 12, valign: "middle", color: C.accent3 });
    const switched = r.conditions.old_primary !== r.conditions.final_primary, tN = ev9(r, "t_new_primary");
    if (switched && tN != null) {
      const a = Math.max(0, tN - Math.max(r.first_failure_offset, 0));
      bar(X(0), yb, X(a) - X(0), bh, LIGHT, THEME.colors.dk2);
      bar(X(a), yb, X(out) - X(a), bh, DARK, THEME.colors.dk2);
    } else bar(X(0), yb, X(out) - X(0), bh, C.background1, THEME.colors.dk2);
    if (r.lost) cur.addShape(pres.ShapeType.rect, { x: X(0) - 0.04, y: yb - 0.04, w: X(out) - X(0) + 0.08, h: bh + 0.08, fill: { type: "none" }, line: { color: THEME.colors.accent1, width: 2.25 }, objectName: `lost-${++seq}` });
    const lab = `${sec1(out)}${r.lost ? ` · 손실 ${r.lost}건` : ""}${what === "Patroni 멈춤" ? " · DB 두 대 쓰기 가능" : ""}${r === f9.flaky30 ? " · 전환 없음" : ""}`;
    const runs = [{ text: lab, options: { bold: true, color: C.text1 } }];
    if (r === f9.flaky10) { // 손실 해제 시각의 세로 눈금, 승격은 그 뒤
      const tH = ev9(r, "t_heal");
      seg(X(tH), yb - 0.07, X(tH), yb + bh + 0.07, { width: 2.25, color: THEME.colors.dk1 });
      runs.push({ text: ` · 눈금 = 해제 +${f1(tH)} → 승격 +${f1(tN)}`, options: { color: C.accent3, fontSize: 12 } });
    }
    guard(y, rh, lab);
    cur.addText(runs, { isTextBox: true, x: X(out) + 0.1, y, w: DOT_X - 0.15 - X(out) - 0.1, h: rh, margin: 0, fontSize: 13, valign: "middle", objectName: `text-${++seq}` });
  });
  const yEnd = top + rows.length * rh;
  seg(x0, top, x0, yEnd, { width: 1 }); seg(x0, yEnd, x1, yEnd, { width: 1 });
  seg(X(30), top - 0.05, X(30), yEnd, { color: THEME.colors.accent4, width: 1 });
  txt("TTL 30초", { x: X(30) - 0.5, y: top - 0.3, w: 1.0, h: 0.26, fontSize: 12, align: "center", color: C.accent3 });
  [0, 15, 30, 45, 60, 75, 90].forEach((v) => { seg(X(v), yEnd, X(v), yEnd + 0.07, { width: 1 }); txt(String(v), { x: X(v) - 0.3, y: yEnd + 0.07, w: 0.6, h: 0.24, fontSize: 12, align: "center", color: C.accent3 }); });
  txt("쓰기 중단 (초) = 첫 실패 → 다시 성공 · 초당 20건 · 각 1회", { x: x0 - 1.2, y: yEnd + 0.33, w: 6.3, h: 0.28, fontSize: 13, bold: true, color: C.text1 });
  refBox(DOT_X, yEnd + 0.08, W - M - DOT_X, 0.8, `† ${range([...chaos.s60, ...chaos.s10].map((r) => r.measured_rto_seconds))}초 = DB 한 대 때 디스크 손실 복구 값(다른 실험, 사람이 바로 시작)`, 12);
  tradeDots(DOT_X, top - 0.05, W - M - DOT_X, yEnd - 0.1 - top);
  // 범례와 † 참고
  const ky = YB - 0.48;
  let kx = M;
  const key = (fill, line, t, w) => { bar(kx, ky + 0.13, 0.42, 0.22, fill, line); txt(t, { x: kx + 0.5, y: ky, w, h: 0.48, fontSize: 12, valign: "middle", color: C.text1 }); kx += 0.5 + w + 0.2; };
  key(LIGHT, THEME.colors.dk2, "첫 실패 → 승격", 1.25); key(DARK, THEME.colors.dk2, "승격 → 다시 성공", 1.4); key(C.background1, THEME.colors.dk2, "주 서버 그대로", 1.2);
  cur.addShape(pres.ShapeType.rect, { x: kx, y: ky + 0.11, w: 0.42, h: 0.26, fill: { type: "none" }, line: { color: THEME.colors.accent1, width: 2.25 }, objectName: `lostkey-${++seq}` });
  txt("응답받은 주문 손실", { x: kx + 0.5, y: ky, w: 1.6, h: 0.48, fontSize: 12, valign: "middle", color: C.text1 });
}

// 옛 주 서버가 물러나기 시작한 시각(Patroni 로그의 첫 'demoting self', KST) − 장애 시각. 6회차: 비동기 +17.6, 동기 +17.9.
const demoteAt = (id, host, r) => {
  const log = fs.readFileSync(path.join(REPORTS, `replication/20261204-${id}/patroni-log-${host}.txt`), "utf8");
  const m = log.match(/(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}:\d{2}),(\d{3}) INFO: demoting self/);
  return Date.parse(`${m[1]}T${m[2]}.${m[3]}+09:00`) / 1000 - r.events.t_fault;
};
const dmA = demoteAt("052428-partition", "ti-db-1", f9.partA), dmS = demoteAt("060535-partition", "ti-db-2", f9.partS);
// 7회차: 물러남이 끝난 시각('demoted self' 줄)과 옛 주 서버 /primary가 200이 아니게 된 시각(probe.tsv의 옛 주 서버 열).
const demotedAt = (id, host, r) => {
  const log = fs.readFileSync(path.join(REPORTS, `replication/20261204-${id}/patroni-log-${host}.txt`), "utf8");
  const m = log.match(/(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}:\d{2}),(\d{3}) INFO: demoted self/);
  return Date.parse(`${m[1]}T${m[2]}.${m[3]}+09:00`) / 1000 - r.events.t_fault;
};
const probe503 = (id, col, r) => {
  for (const line of fs.readFileSync(path.join(REPORTS, `replication/20261204-${id}/probe.tsv`), "utf8").split("\n").filter(Boolean)) {
    const x = line.split("\t");
    if (Number(x[0]) > r.events.t_fault && x[col] !== "200") return Number(x[0]) - r.events.t_fault;
  }
  throw new Error("probe 503 없음");
};
const dnA = demotedAt("052428-partition", "ti-db-1", f9.partA), dnS = demotedAt("060535-partition", "ti-db-2", f9.partS);
const p5A = probe503("052428-partition", 1, f9.partA), p5S = probe503("060535-partition", 2, f9.partS);
if (f1(dnA) !== "61.7" || f1(dnS) !== "61.6" || f1(p5A) !== "26.2" || f1(p5S) !== "28.7") throw new Error(`물러남 끝·503 시각이 예상과 다르다: ${dnA} ${dnS} ${p5A} ${p5S}`);
if (f1(dmA) !== "17.6" || f1(dmS) !== "17.9") throw new Error(`물러남 시각이 예상과 다르다: ${dmA}, ${dmS}`);
content("주 서버 고립: 비동기 대 동기",
  "같은 고립 실험(주 서버를 대기 서버와 etcd에서만 끊음, DB 입구(HAProxy :5432)와는 통함. chaos/failover-drill.sh 131~135행의 iptables 규칙)을 비동기와 동기에서 한 번씩 했다. 위아래 두 줄은 같은 시간축이다(고립 = 0초). "
  + `비동기(052428): 1 고립. 옛 주 서버는 대기 서버 확인을 기다리지 않으므로 +${f1(f9.partA.first_failure_offset)}초까지 계속 주문에 응답했다. 그 사이 응답받은 주문은 ${part9.acked}건이다(loadgen.jsonl의 t_done 기준, t_send 기준이면 351). `
  + `2 +${f1(part9.lostFrom)}초부터 응답받은 주문이 사라졌다. 응답받고 사라진 주문 ${f9.partA.lost}건은 모두 +${f1(part9.lostFrom)}~+${f1(part9.lostTo)}초에 응답받은 것이다(present-items.txt 대조). 그래서 사용자 줄을 ${part9.acked - f9.partA.lost} 남음 | ${f9.partA.lost} 사라짐 두 칸으로 나눴다. `
  + `3 +${f1(dmA)}초 옛 주 서버가 etcd에 닿지 못해 물러나기 시작했다(Patroni 로그 14:25:20.256 'demoting self because DCS is not accessible and I was a leader', 장애 14:25:02.67 KST). 이 시각이 첫 실패와 같다. `
  + `4 +${f1(ev9(f9.partA, "t_new_primary"))}초 대기 서버 승격, 5 +${f1(f9.partA.recovered_offset)}초 다시 성공. 그래서 쓰기 중단(첫 실패 → 다시 성공)은 ${sec1(f9.partA.write_outage_seconds)}로 짧다. `
  + "앞쪽(0~13.5초) 주문이 살아남은 까닭은 확인하지 않았다(화면의 주황 '추정'). 추정: 주 서버가 WAL-G 저장소로 최소 10초마다 WAL을 계속 올렸고 대기 서버가 restore_command로 그것을 받았다(WAL이 저장소로 가는 길은 'WAL의 일생' 장). 화면의 주황 추정은 269건이 남은 까닭이다. 269건이 남았다는 수는 측정이고(응답 352 − 사라짐 83), 까닭만 추정이다. "
  + `7회차 읽는 법: 사용자 줄은 응답 0~${f1(f9.partA.first_failure_offset)}초(끝 ${f9.partA.lost}건 무효, 청록)와 실패 ${f1(f9.partA.first_failure_offset)}~${f1(f9.partA.recovered_offset)}초(회색)의 두 색이고, 괄호의 중단 ${f1(f9.partA.write_outage_seconds)}초는 뒤쪽 실패 칸의 길이일 뿐 '사용자가 16초만 불편했다'는 뜻이 아니다(앞 칸의 ${f9.partA.lost}건은 응답이 왔지만 사라졌다). 비동기 실행의 옛 주 서버는 db-1, 동기 실행은 db-2다(result.json old_primary). 실행마다 주 서버가 달라 두 줄은 같은 VM의 비교가 아니라 같은 조건(고립)·다른 복제 방식의 비교다. 승격 뒤 회색 '입구 반영'은 DB 입구가 새 주 서버를 넣은 시각(probe.tsv에서 무게가 2가 된 시각)으로 비동기 +${f1(inA)}초, 동기 +${f1(inS)}초다. 거기서 다시 성공(+${f1(f9.partA.recovered_offset)}/+${f1(f9.partS.recovered_offset)}초)까지는 무엇을 기다렸는지 확인하지 않았다(주황). 모든 시각의 기준은 장애(고립) = 0초, 눈금 단위는 초다. 결론 이름표는 65장 오른쪽 결론과 같은 말이다. `
  + `동기(060535): 6 고립 즉시 대기 서버의 확인을 못 받아 쓰기에 응답하지 않는다(첫 실패 ${f9.partS.first_failure_offset}초 ≈ 0초, 화면은 0초로 적었다). 7 +${f1(dmS)}초 옛 주 서버가 물러나기 시작(Patroni 로그 15:06:28.488 'demoting self'), 8 +${f1(ev9(f9.partS, "t_new_primary"))}초 승격, 9 +${f1(f9.partS.recovered_offset)}초 다시 성공. 쓰기 중단 ${sec1(f9.partS.write_outage_seconds)}, 손실 0건. `
  + `옛 주 서버의 /primary는 +${f1(p5A)}/+${f1(p5S)}초에 503으로 바뀌어 대기 서버 승격(+28.4/+30.9초)보다 먼저였다(probe.tsv). 물러나기 시작은 +17.6/+17.9초, 물러남이 끝났다는 로그(demoted self)는 +${f1(dnA)}/+${f1(dnS)}초로 승격과 고립을 푼 시각(+60.0초)보다 뒤다. 두 대가 함께 주 서버로 답한 표본은 0이지만 이것은 DB 입구(로드밸런서)를 거치는 쓰기 기준이고, 그 사이 옛 주 서버 DB에 직접 쓰면 받았는지는 확인하지 않았다. 물러남 시각(+17.6/+17.9초)이 설정(ttl 30, loop_wait 10, retry_timeout 10)에서 어떻게 나오는지는 확인하지 않았다. `
  + "고립된 주 서버는 대기 서버도 etcd도 못 보지만 DB 입구와는 통한다. 그래서 비동기에서는 응답이 계속 나간다. 동기는 응답을 대기 서버 확인 뒤로 미루므로 고립되는 순간 응답이 멈춘다. 강등(동기 → 비동기)을 허용했는데 왜 강등하지 않았는지는 다음 장. 맞바꿈 점 그림은 앞 장 오른쪽.");
{
  // 고립 그림(위 띠)
  const gy = Y0 - 0.05, gh = 0.56;
  node(M, gy, 1.9, gh, "DB 입구", "HAProxy :5432", { titlePt: 14, subPt: 12 });
  chip(M + 2.6, gy, 1.9, gh, "주 서버", null, { pt: 14 });
  node(M + 5.6, gy, 2.6, gh, "대기 서버 · etcd", null, { titlePt: 14 });
  arrow(M + 1.9, gy + gh / 2, M + 2.6, gy + gh / 2);
  seg(M + 4.5, gy + gh / 2, M + 5.6, gy + gh / 2, { dash: true, color: THEME.colors.accent1 }); blocked(M + 5.05, gy + gh / 2);
  txt("고립 = DB 입구 쪽만 열림", { x: M + 8.4, y: gy, w: W - M - (M + 8.4), h: gh, fontSize: 13, bold: true, valign: "middle", color: C.accent3 });
  // 시간축
  const lw = 1.5, x0 = M + lw + 0.25, x1 = W - M - 0.1, tmax = 40, X = (t) => x0 + (t / tmax) * (x1 - x0);
  const lh = 0.48, lg = 0.03, bandGap = 0.15;
  const band = (y0, label, r, rows) => {
    txt(label, { x: M, y: y0, w: 3.4, h: 0.3, fontSize: 14, bold: true, color: C.text1 });
    const Ly = (i) => y0 + 0.32 + i * (lh + lg);
    // 7회차: 옛 주 서버와 대기 서버는 실행마다 다른 VM이다(비동기 db-1 → db-2, 동기 db-2 → db-1). result.json의 old_primary·final_primary.
    [["사용자", null], ["옛 주 서버", r.conditions.old_primary.replace("ti-", "")], ["대기 서버", r.conditions.final_primary.replace("ti-", "")]].forEach(([n, sub], i) => {
      if (!sub) laneLabel(M, Ly(i), lw, lh, n);
      else {
        box(M, Ly(i), lw, lh, C.text2);
        guard(Ly(i), lh, n);
        cur.addText([{ text: n, options: { fontSize: 14, bold: true, color: C.background1, breakLine: true } }, { text: sub, options: { fontSize: 12, color: "D1D5DB" } }],
          { isTextBox: true, x: M, y: Ly(i), w: lw, h: lh, margin: 0, align: "center", valign: "middle", objectName: `lane-${++seq}` });
      }
      seg(x0, Ly(i) + lh, x1, Ly(i) + lh, { color: "E5E7EB", width: 0.75 });
    });
    rows(Ly, y0);
    return Ly(3);
  };
  const mk = (cx, lane, Ly, n) => orderBadge(cx, Ly(lane) + 0.02, n);
  const A = f9.partA, S = f9.partS, aF = A.first_failure_offset, aN = ev9(A, "t_new_primary"), aR = A.recovered_offset;
  const lf = part9.lostFrom, lt = part9.lostTo;
  // 승격 → DB 입구 반영(회색 띠, probe.tsv) → 다시 성공. 입구 반영부터 다시 성공까지는 이유를 확인하지 않았다(주황).
  const inletTag = (Ly, tN, tIn, tR) => {
    bar(X(tN), Ly(2) + 0.12, X(tIn) - X(tN), lh - 0.24, "E5E7EB", THEME.colors.accent4);
    cur.addText([{ text: `입구 반영 +${f1(tIn)}`, options: { color: C.accent3, breakLine: true } }, { text: `+${f1(tR)}까지 확인 안 함`, options: { color: C.accent1 } }],
      { isTextBox: true, x: X(tIn) + 0.08, y: Ly(2), w: x1 - X(tIn) - 0.08, h: lh, margin: 0, fontSize: 12, valign: "middle", align: "left", objectName: `text-${++seq}` });
  };
  const y1 = band(gy + gh + 0.15, `비동기 · 손실 ${A.lost}건`, A, (Ly, y0) => {
    // 사용자: 남음(0 ~ 13.5) | 사라짐(13.5 ~ 17.6) | 쓰기 중단(17.6 ~ 34.0)
    // 7회차: 사용자 줄 = 응답(0 ~ 17.6, 끝 83건 무효) + 실패(17.6 ~ 34.0). 응답 칸은 청록, 실패 칸은 회색.
    bar(X(0), Ly(0) + 0.02, X(lf) - X(0), lh - 0.04, C.accent6, THEME.colors.dk2);
    guard(Ly(0), lh, "남음");
    cur.addText([{ text: `응답 ${part9.acked - A.lost}건 남음`, options: { bold: true, color: C.text1, breakLine: true } }, { text: "남은 까닭 추정: WAL 저장소 경유", options: { color: C.accent1 } }],
      { isTextBox: true, x: X(0) + 0.05, y: Ly(0), w: X(lf) - X(0) - 0.1, h: lh, margin: 0, fontSize: 12, align: "center", valign: "middle", objectName: `text-${++seq}` });
    bar(X(lf), Ly(0) + 0.02, X(aF) - X(lf), lh - 0.04, C.background1, null);
    cur.addShape(pres.ShapeType.rect, { x: X(lf), y: Ly(0) + 0.02, w: X(lt) - X(lf), h: lh - 0.04, fill: { type: "none" }, line: { color: THEME.colors.accent1, width: 2.25 }, objectName: `lost-${++seq}` });
    txt(`${A.lost} 사라짐`, { x: X(lf), y: Ly(0), w: X(lt) - X(lf), h: lh, fontSize: 12, bold: true, align: "center", valign: "middle", color: C.text1 });
    bar(X(aF), Ly(0) + 0.02, X(aR) - X(aF), lh - 0.04, THEME.colors.lt2, THEME.colors.accent4);
    txt(`실패 ${f1(aF)}~${f1(aR)}초 (중단 ${f1(A.write_outage_seconds)}초)`, { x: X(aF), y: Ly(0), w: X(aR) - X(aF), h: lh, fontSize: 12, bold: true, align: "center", valign: "middle", color: C.text1 });
    // 사용자 줄 13.5~17.6 구간 위에 붙인 손실 상자와 +13.5
    txt(`+${f1(lf)}`, { x: X(lf) - 0.85, y: y0, w: 0.65, h: 0.3, fontSize: 12, bold: true, align: "right", valign: "middle", color: C.text1 });
    limBox(X(lf) + 0.2, y0 - 0.02, 2.3, 0.3, `응답 ${part9.acked}건 중 ${A.lost}건 손실`, 12, { align: "center" });
    // 옛 주 서버: 계속 응답 → 물러나기 시작
    bar(X(0), Ly(1) + 0.1, X(aF) - X(0), lh - 0.2, C.background2, null);
    txt("대기 확인 없이 응답", { x: X(0) + 0.05, y: Ly(1), w: X(aF) - X(0) - 0.1, h: lh, fontSize: 12, align: "center", valign: "middle", color: C.text1 });
    chip(X(dmA) + 0.05, Ly(1) + 0.06, 3.0, lh - 0.12, `+${f1(dmA)} 물러나기 시작 = 첫 실패`, null, { pt: 12 });
    chip(X(aN) - 0.05 - 1.55, Ly(2) + 0.06, 1.55, lh - 0.12, `승격 +${f1(aN)}`, "ok", { pt: 12 });
    inletTag(Ly, aN, inA, aR);
    mk(X(0), 1, Ly, 1); mk(X(lf), 0, Ly, 2); mk(X(dmA), 1, Ly, 3); mk(X(aN), 2, Ly, 4); mk(X(aR), 0, Ly, 5);
  });

  const sF = 0, sN = ev9(S, "t_new_primary"), sR = S.recovered_offset;
  const y2 = band(y1 + bandGap - 0.05, `동기 (정책 적용 뒤) · 손실 ${S.lost}건`, S, (Ly) => {
    bar(X(sF), Ly(0) + 0.1, X(sR) - X(sF), lh - 0.2, THEME.colors.lt2, THEME.colors.accent4);
    txt(`실패 0~${f1(sR)}초 (중단 ${f1(S.write_outage_seconds)}초)`, { x: X(0), y: Ly(0), w: X(sR) - X(0), h: lh, fontSize: 12, bold: true, align: "center", valign: "middle", color: C.text1 });
    bar(X(0), Ly(1) + 0.1, X(dmS) - X(0), lh - 0.2, C.background2, null);
    txt("대기 확인 못 받음 → 응답 안 함", { x: X(0) + 0.05, y: Ly(1), w: X(dmS) - X(0) - 0.1, h: lh, fontSize: 12, align: "center", valign: "middle", color: C.text1 });
    chip(X(dmS) + 0.05, Ly(1) + 0.06, 2.6, lh - 0.12, `+${f1(dmS)} 물러나기 시작`, null, { pt: 12 });
    chip(X(sN) - 0.05 - 1.55, Ly(2) + 0.06, 1.55, lh - 0.12, `승격 +${f1(sN)}`, "ok", { pt: 12 });
    inletTag(Ly, sN, inS, sR);
    mk(X(0), 1, Ly, 6); mk(X(dmS), 1, Ly, 7); mk(X(sN), 2, Ly, 8); mk(X(sR), 0, Ly, 9);
  });
  const ay = y2 + 0.02;
  seg(x0, ay, x1, ay, { width: 1 });
  [0, 10, 20, 30, 40].forEach((t) => { seg(X(t), ay, X(t), ay + 0.07, { width: 1 }); txt(`${t}`, { x: X(t) - 0.3, y: ay + 0.07, w: 0.6, h: 0.22, fontSize: 12, align: "center", color: C.accent3 }); });
  txt("초 (고립 = 0초 기준)", { x: M, y: ay + 0.02, w: lw + 0.2, h: 0.26, fontSize: 12, align: "right", color: C.accent3 });
  // 7회차: 결론 이름표. 65장 오른쪽 결론 상자와 같은 말.
  node(M + 2.6, ay + 0.38, CW - 5.2, 0.42, `짧은 중단 + 손실 ${A.lost} ↔ 긴 중단 + 손실 ${S.lost}`, null, { titlePt: 16 });
}

content("강등은 장부에 적어야 한다: 상태도",
  "앞 장의 물음 '강등을 허용했는데 고립 때는 왜 비동기로 강등하지 않았나'의 답이다. 이 덱에서 '강등'은 동기 → 비동기로 바꾸는 것만 뜻한다. 열쇠를 잃은 주 서버가 스스로 쓰기를 멈추는 것은 '물러남'(로그의 demoting self)이다. "
  + "위 줄: 동기 복제에서 대기 서버만 사라지면 주 서버는 먼저 쓰기가 멈춘다(대기 서버의 확인이 오지 않음). Patroni가 대기 서버가 없음을 알아채면 '이제 비동기'라고 etcd(열쇠 장부)에 적고 비동기로 계속 쓴다(강등 허용). 멈춘 시간과 알아챈 뒤의 시간은 나눠 재지 않았다(주황 글씨). 엄격 모드는 강등하지 않고 대기 서버가 돌아올 때까지 쓰기를 멈춘다. "
  + `측정: 대기 서버 꺼짐 + 강등 허용 ${sec1(f9.repS.write_outage_seconds)}(051806), 엄격 ${sec1(f9.repStrict.write_outage_seconds)}(052117). 각 1회. 쓰기 중단 = 첫 실패 → 다시 성공. `
  + `아래 줄: 주 서버가 고립되면 etcd에도 닿지 못하므로 강등을 장부에 적을 수 없다. 옛 주 서버는 etcd를 못 봐 +${f1(dmA)}초(비동기 052428)·+${f1(dmS)}초(동기 060535)에 물러나기 시작했다(Patroni 로그 'demoting self because DCS is not accessible'). 대기 서버는 그 뒤 TTL 30초가 끝나 +${f1(ev9(f9.partA, "t_new_primary"))}초·+${f1(ev9(f9.partS, "t_new_primary"))}초에 승격했다. 동기 실행은 ${sec1(f9.partS.write_outage_seconds)}, 손실 0. `
  + "시계 두 줄: 위는 옛 주 서버(+17.6/+17.9초에 물러남), 아래는 대기 서버(30초 TTL 뒤 승격)다. 옛 주 서버의 /primary 503(+26.2/+28.7초)이 승격(+28.4/+30.9초)보다 2.2초 먼저라 DB 입구를 거치는 쓰기는 두 대에 동시에 가지 않았다. 물러남이 끝난 줄(demoted self)은 +61.7/+61.6초(승격 뒤)다. 설정값은 ttl 30, loop_wait 10, retry_timeout 10(ansible/group_vars/all/main.yml 32~34행)이다. 물러남 시각(+17.6/+17.9초)이 이 설정에서 어떻게 나오는지는 확인하지 않았다. "
  + "7회차: 위 정의 3칸은 강등(동기 → 비동기로 바꿈), 물러남(열쇠를 잃은 주 서버가 스스로 쓰기를 멈춤), 승격(대기 서버가 주 서버가 됨)이다. 위 줄(시나리오 A, 대기 서버 사라짐)과 아래 줄(시나리오 B, 주 서버 고립)은 서로 다른 실험이다. 시계 두 줄은 비동기 052428 한 실행의 시각이라 막대 끝과 꼬리표가 같다(물러남 시작 +17.6, 승격 +28.4, 물러남 끝 +61.7, events.json·Patroni 로그). 동기 060535는 +17.9 · +30.9 · +61.6이다. TTL 30초는 장애가 아니라 마지막 열쇠 연장부터 센다. 그래서 승격이 +28.4(비동기)·+30.9(동기)로 30과 다르게 보인다. 마지막 연장이 장애 몇 초 전이었는지는 Patroni 로그에 남아 있지 않아 확인하지 못했다(주황 '연장 시각 확인 안 함'). '/primary 503이 승격보다 먼저'는 DB 입구를 거치는 쓰기 기준이고, 고립된 옛 주 서버 DB 5432에 직접 쓰면 받았는지는 확인하지 않았다(주황). '강등은 etcd에 적어야 한다'는 Patroni의 동작 설명 기준이다. 051806·052117 실행의 Patroni 로그(patroni-log-*.txt)에서 해당 줄을 찾았지만 없었다. 그래서 꼬리표에 '로그 확인 안 함'(주황 글씨)을 달았다. "
  + "결정(청록): 운영을 동기 복제 + 강등 허용, TTL 30으로 바꿨다(ansible/group_vars/all/main.yml의 patroni_synchronous_mode, 사용자 위임). 엄격은 대기 서버가 한 대뿐이라 쓰지 않는다. 같은 호스트라 커밋 비용은 1.6 → 2.4ms.");
{
  // 7회차: 위쪽 정의 3칸(강등 · 물러남 · 승격). 위 줄(시나리오 A)과 아래 줄(시나리오 B)은 다른 실험이라 선으로 가른다.
  const lgW = (CW - 0.3) / 3;
  [["강등", "동기 → 비동기"], ["물러남", "열쇠 잃은 주 서버가 쓰기 멈춤"], ["승격", "대기 서버가 주 서버가 됨"]].forEach(([k, d], i) => {
    const x = M + i * (lgW + 0.15);
    box(x, 1.38, lgW, 0.44, C.background2);
    cur.addText([{ text: `${k}  `, options: { bold: true, color: C.text1, fontSize: 14 } }, { text: `= ${d}`, options: { color: C.text1, fontSize: 13 } }],
      { isTextBox: true, x: x + 0.12, y: 1.38, w: lgW - 0.24, h: 0.44, margin: 0, valign: "middle", align: "left", objectName: `text-${++seq}` });
  });
  const hy = 1.9;
  head(M, hy, CW, "시나리오 A: 동기 복제 중 대기 서버가 사라지면", C.text1);
  const r1 = hy + 0.34, bh = 0.66, r2 = r1 + bh + 0.1, cy = (r1 + r2 + bh) / 2;
  node(M, r1, 1.7, r2 + bh - r1, "동기 복제", "주 + 대기", { titlePt: 15, subPt: 13 });
  evt(M + 2.0, cy - 0.38, 2.1, 0.76, "대기 서버 사라짐");
  arrow(M + 1.7, cy, M + 2.0, cy);
  const px = M + 4.45, pw = 1.55, vx = W - M - 1.45, vw = 1.45, g = 0.3;
  const mw = 2.0, rx = px + pw + g, rw = vx - g - rx; // 강등 허용 줄: [멈춤] → [etcd에 기록 → 비동기로 계속]
  elbow([[M + 4.1, cy], [px - 0.17, cy], [px - 0.17, r1 + bh / 2], [px, r1 + bh / 2]]);
  elbow([[px - 0.17, cy], [px - 0.17, r2 + bh / 2], [px, r2 + bh / 2]]);
  chip(px, r1, pw, bh, "강등 허용", "ok", { pt: 15 });
  node(px, r2, pw, bh, "엄격", null, { titlePt: 15 });
  // 멈춤 칸: 이름표는 검정, '나눠 재지 않음'은 주황 글씨
  box(rx, r1, mw, bh, C.background1, { line: THEME.colors.dk2, lineW: 1.25 });
  guard(r1, bh, "멈춤");
  cur.addText([{ text: "멈춤", options: { fontSize: 13, bold: true, color: C.text1, breakLine: true } },
               { text: "대기 부재 알아채기까지", options: { fontSize: 12, color: C.text1, breakLine: true } },
               { text: "나눠 재지 않음", options: { fontSize: 12, color: C.accent1 } }],
    { isTextBox: true, x: rx + 0.08, y: r1, w: mw - 0.16, h: bh, margin: 0, align: "center", valign: "middle", objectName: `node-${++seq}` });
  const ex = rx + mw + g, ew = vx - g - ex;
  node(ex, r1, ew, bh, "etcd 기록 → 비동기로 계속", null, { titlePt: 13 });
  node(rx, r2, rw, bh, "대기 서버 돌아올 때까지 멈춤", null, { titlePt: 14 });
  arrow(px + pw, r1 + bh / 2, rx, r1 + bh / 2); arrow(rx + mw, r1 + bh / 2, ex, r1 + bh / 2); arrow(px + pw, r2 + bh / 2, rx, r2 + bh / 2);
  node(vx, r1, vw, bh, sec1(f9.repS.write_outage_seconds), "쓰기 중단", { titlePt: 14, subPt: 12 });
  node(vx, r2, vw, bh, sec1(f9.repStrict.write_outage_seconds), "쓰기 중단", { titlePt: 14, subPt: 12 });
  arrow(ex + ew, r1 + bh / 2, vx, r1 + bh / 2); arrow(rx + rw, r2 + bh / 2, vx, r2 + bh / 2);
  // 고립
  const h2 = r2 + bh + 0.1;
  seg(M, h2 - 0.05, W - M, h2 - 0.05, { color: THEME.colors.accent4, width: 1 });
  head(M, h2, CW, "시나리오 B: 주 서버가 고립되면 (강등 허용이어도)", C.text1);
  const r3 = h2 + 0.34, b3 = 0.76, sx = M + 2.4, n = 4, sw = (vx - g - sx - g * (n - 1)) / n;
  evt(M, r3, 2.1, b3, "주 서버 고립");
  arrow(M + 2.1, r3 + b3 / 2, sx, r3 + b3 / 2);
  [["etcd에 닿지 않음", null], ["물러나기 시작", `+${f1(dmA)} / +${f1(dmS)}초\ndemoting self`], ["TTL 30초 끝", "마지막 연장부터 셈\n(장애 기준 아님)"],
   [`대기 서버 승격 +${f1(ev9(f9.partA, "t_new_primary"))} / +${f1(ev9(f9.partS, "t_new_primary"))}초`, null]].forEach(([t, sub], i) => {
    const x = sx + i * (sw + g);
    if (i === 3) chip(x, r3, sw, b3, t, "ok", { pt: 13 }); else node(x, r3, sw, b3, t, sub, { titlePt: 13, subPt: 12 });
    arrow(x + sw, r3 + b3 / 2, i < n - 1 ? x + sw + g : vx, r3 + b3 / 2);
  });
  node(vx, r3, vw, b3, `동기 ${sec1(f9.partS.write_outage_seconds)}`, "손실 0건", { titlePt: 13, subPt: 12 });
  guard(r3 + b3 + 0.04, 0.28, "강등 꼬리표");
  cur.addText([{ text: "강등(동기 → 비동기)은 etcd에 적어야 함 · ", options: { color: C.accent3 } }, { text: "로그 확인 안 함", options: { color: C.accent1 } }],
    { isTextBox: true, x: sx, y: r3 + b3 + 0.04, w: vx - sx, h: 0.28, margin: 0, fontSize: 12, valign: "middle", objectName: `text-${++seq}` });
  // 시계 두 줄(7회차): 비동기 052428 한 실행의 시각으로 그린다(막대 끝과 꼬리표가 같다). 동기 060535 값은 오른쪽 회색 괄호.
  // 옛 주 서버: 0 ~ 17.6 물러나기 시작 | 17.6 ~ 61.7 물러나는 중. 대기 서버: 0 ~ 28.4 TTL 기다림 → 승격.
  const cy0 = r3 + b3 + 0.34, ch = 0.28, cg = 0.05, lw = 1.6, cx0 = M + lw + 0.15, cx1 = 9.3, tmax = 65;
  const CX = (t) => cx0 + (t / tmax) * (cx1 - cx0);
  const tN = ev9(f9.partA, "t_new_primary");
  txt("옛 주 서버", { x: M, y: cy0, w: lw, h: ch, fontSize: 13, bold: true, align: "right", valign: "middle", color: C.text1 });
  bar(cx0, cy0, CX(dmA) - cx0, ch, C.background2, THEME.colors.dk2);
  txt("물러나기 시작", { x: cx0, y: cy0, w: CX(dmA) - cx0, h: ch, fontSize: 12, bold: true, align: "center", valign: "middle", color: C.text1 });
  bar(CX(dmA), cy0, CX(dnA) - CX(dmA), ch, "E5E7EB", THEME.colors.dk2);
  txt(`물러나는 중 · 끝 +${f1(dnA)}`, { x: CX(dmA), y: cy0, w: CX(dnA) - CX(dmA), h: ch, fontSize: 12, bold: true, align: "center", valign: "middle", color: C.text1 });
  const cy1 = cy0 + ch + cg;
  txt("대기 서버", { x: M, y: cy1, w: lw, h: ch, fontSize: 13, bold: true, align: "right", valign: "middle", color: C.text1 });
  bar(cx0, cy1, CX(tN) - cx0, ch, C.accent6, THEME.colors.dk2);
  txt("TTL 30초 기다림", { x: cx0, y: cy1, w: CX(tN) - cx0, h: ch, fontSize: 12, bold: true, align: "center", valign: "middle", color: C.text1 });
  seg(CX(tN), cy1 - 0.04, CX(tN), cy1 + ch + 0.04, { width: 2.25, color: THEME.colors.dk1 });
  cur.addText([{ text: `승격 +${f1(tN)}`, options: { bold: true, color: C.text1 } }, { text: " · 연장 시각 확인 안 함", options: { color: C.accent1 } }],
    { isTextBox: true, x: CX(tN) + 0.1, y: cy1, w: cx1 + 0.45 - CX(tN) - 0.1, h: ch, margin: 0, fontSize: 12, valign: "middle", objectName: `text-${++seq}` });
  const tyEnd = cy1 + ch;
  seg(cx0, tyEnd + 0.04, cx1, tyEnd + 0.04, { width: 1 });
  [0, 10, 20, 30, 40, 50, 60].forEach((t) => { seg(CX(t), tyEnd + 0.04, CX(t), tyEnd + 0.1, { width: 1 }); txt(`${t}`, { x: CX(t) - 0.25, y: tyEnd + 0.08, w: 0.5, h: 0.22, fontSize: 12, align: "center", color: C.accent3 }); });
  txt("초 (고립 = 0)", { x: M, y: tyEnd + 0.06, w: lw, h: 0.26, fontSize: 12, align: "right", color: C.accent3 });
  txt(`고립 = 0초 기준 · 비동기 052428 · 동기 060535는 +${f1(dmS)} · +${f1(ev9(f9.partS, "t_new_primary"))} · +${f1(dnS)}`, { x: M, y: tyEnd + 0.3, w: cx1 + 0.4 - M, h: 0.26, fontSize: 12, color: C.accent3 });
  // /primary 503 상자: 기준(입구 경유 쓰기)을 읽을 크기로, 직접 5432 쓰기는 확인 안 함(주황)
  {
    const bx = cx1 + 0.55, bw = W - M - bx, by = cy0 - 0.05, bhh = tyEnd + 0.5 - by;
    box(bx, by, bw, bhh, C.accent6, { line: THEME.colors.accent2, lineW: 1.25 });
    guard(by, bhh, "503 상자");
    cur.addText([{ text: "/primary 503이 승격보다 먼저", options: { fontSize: 14, bold: true, color: C.text1, breakLine: true } },
      { text: `+${f1(p5A)} / +${f1(p5S)}초`, options: { fontSize: 13, color: C.text1, breakLine: true } },
      { text: "입구 경유 쓰기 기준", options: { fontSize: 13, bold: true, color: C.text1, breakLine: true } },
      { text: "직접 5432 쓰기는 확인 안 함", options: { fontSize: 13, color: C.accent1 } }],
      { isTextBox: true, x: bx + 0.1, y: by, w: bw - 0.2, h: bhh, margin: 0, align: "center", valign: "middle", objectName: `text-${++seq}` });
    if ((14 + 13 * 3) / 72 * 1.3 > bhh) fail("67장 503 상자가 넘친다");
  }
  const dy = tyEnd + 0.62;
  chip(M, dy, CW, YB - dy - 0.02, "결정: 동기 + 강등 허용 · TTL 30 (운영 적용)", "ok", { pt: 16 });
}

// 6회차: 손실 0은 '삭제 전 응답 153건 중'에서만 맞다. 시각은 result.json clock(호스트 시각, UTC)에서 장애 기준으로 센다.
const del9T = (() => {
  const sec = (hms) => { const [h, m, x] = hms.split(":"); return Number(h) * 3600 + Number(m) * 60 + Number(x); };
  const c = del9.clock, t0 = sec(c.fault);
  return { start: sec(c.recover_start) - t0, fail: sec(c.first_failure) - t0, ok: sec(c.first_ok_after_recovery) - t0 };
})();
if (f1(del9T.ok) !== f1(del9.measured_rto_seconds) || del9.acked_before_boundary !== 153 || del9.acked_missing_total !== 389 || del9.requests.acked !== 1002)
  throw new Error("9단계 삭제 실험 시각·건수가 예상과 다르다");
content("복제는 실수까지 복제한다",
  `5GB(2,600만 행, size-curve/5gb.json rows 26,011,720)에서 주문 전체를 지웠다(사용자 승인, 실행 docs/reports/chaos/20261204-035646-accidental-delete, 1회). DELETE 문이 끝난 2초 뒤(chaos/run-scenario.sh 82~83행) 대기 서버 ti-db-1의 주문 수는 ${del9Replica}건이었다(replica-after-delete.txt). 복제는 지운 것도 그대로 옮기므로 백업을 대신하지 못한다. 322건이 삭제 문이 도는 동안이나 그 뒤에 들어온 주문인지는 확인하지 않았다. `
  + `Patroni용으로 새로 쓴 시점 복구(ansible/pitr-restore.yml: 대기 서버부터 멈춤 → etcd 기록 삭제 → 백업 복원·재생 → Patroni 넘겨받기 → 대기 서버 재복제)로 삭제 직전 시점에 되살렸다. 복구 뒤 주문 수 ${num(del9.restore.after.orders)}건(restore.json). `
  + `시간 줄(장애 = 삭제 0초): 1 삭제 0 → 2 복구 시작 +${f1(del9T.start)} → 3 첫 실패 +${f1(del9T.fail)} → 4 다시 성공 +${f1(del9T.ok)}초. 스크립트가 삭제 뒤 바로 복구를 시작하지 않고 부하를 더 건 뒤 시작했다. RTO(삭제 → 다시 성공) ${f1(del9.measured_rto_seconds)}초, 서비스 중단(첫 실패 → 다시 성공) ${f1(del9.service_outage_seconds)}초. `
  + `손실은 둘로 나눠 읽는다. 삭제 전에 응답받은 주문 ${del9.acked_before_boundary}건은 하나도 잃지 않았다(손실 ${del9.lost_acked_orders}, 청록). 삭제 뒤에 응답받은 ${del9.requests.acked - del9.acked_before_boundary}건(응답 ${num(del9.requests.acked)} − 삭제 전 ${del9.acked_before_boundary}) 중 ${del9.acked_missing_total}건은 삭제 직전으로 되돌리면서 사라졌다. 그중 ${del9.acked_after_boundary_discarded_by_design}건은 목표 시각 뒤 · 복구 시작 전이라 설계상 버린 것이고, ${del9.acked_missing_after_recover_start}건은 복구를 시작한 뒤에 응답받은 것이다. 그 ${del9.acked_missing_after_recover_start}건이 왜 응답을 받았는지는 확인하지 않았다(주황 글씨). 출처 result.json · report.md. 7회차 확인: result.json에 있는 값은 응답 합계 1,002(requests.acked), 삭제 전 153(acked_before_boundary), 사라진 389(acked_missing_total)다. 849는 result.json에 없고 1,002 − 153으로 계산한 값이다(화면에 '계산'이라 적음). 띠의 '남음'(849 − 389)도 같은 계산이다. RTO 110.5초는 삭제(0초)부터, 서비스 중단 32.6초는 첫 실패(+77.9초)부터 잰 것이라 기준이 다르다.`);
{
  const y = Y0 + 0.05, h = 1.0, g = 0.45, n = 4, w = (CW - g * (n - 1)) / n;
  [["주 서버", "DELETE · 주문 전체", null], ["대기 서버 ti-db-1", `DELETE 끝난 2초 뒤 ${del9Replica}건`, "ng"], ["시점 복구", "백업 + WAL · 삭제 직전", null], ["되살림", `주문 ${num(del9.restore.after.orders)}건`, "ok"]].forEach(([t, s2, k], i) => {
    const x = M + i * (w + g);
    if (k) chip(x, y, w, h, t, k, { sub: s2, pt: 16, subPt: 13 }); else node(x, y, w, h, t, s2, { titlePt: 16, subPt: 13 });
    if (i < n - 1) arrow(x + w, y + h / 2, x + w + g, y + h / 2, i === 0 ? "복제" : null);
  });
  // 시간 줄: 0 ~ 120초
  const lx0 = M + 0.2, lx1 = W - M - 0.3, tmax = 120, X = (t) => lx0 + (t / tmax) * (lx1 - lx0);
  const ty = y + h + 0.55, bh = 0.4;
  bar(X(0), ty, X(del9T.ok) - X(0), bh, C.background1, THEME.colors.accent4);
  txt(`RTO ${f1(del9.measured_rto_seconds)}초 = 삭제 → 다시 성공`, { x: X(4), y: ty, w: X(del9T.start) - X(4) - 0.3, h: bh, fontSize: 13, bold: true, valign: "middle", color: C.text1 });
  bar(X(del9T.fail), ty + 0.05, X(del9T.ok) - X(del9T.fail), bh - 0.1, THEME.colors.lt2, THEME.colors.dk2);
  txt(`서비스 중단 ${f1(del9.service_outage_seconds)}초`, { x: X(del9T.fail), y: ty, w: X(del9T.ok) - X(del9T.fail), h: bh, fontSize: 12, bold: true, align: "center", valign: "middle", color: C.text1 });
  const ay = ty + bh + 0.12;
  seg(lx0, ay, lx1, ay, { width: 1 });
  [0, 30, 60, 90, 120].forEach((t) => { seg(X(t), ay, X(t), ay + 0.07, { width: 1 }); txt(`${t}`, { x: X(t) - 0.3, y: ay + 0.07, w: 0.6, h: 0.22, fontSize: 12, align: "center", color: C.accent3 }); });
  const evs = [[0, "삭제 0", "right"], [del9T.start, `복구 시작 +${f1(del9T.start)}`, "left"], [del9T.fail, `첫 실패 +${f1(del9T.fail)}`, "below"], [del9T.ok, `다시 성공 +${f1(del9T.ok)}`, "left"]];
  evs.forEach(([t, lab, side], i) => {
    seg(X(t), ty - 0.12, X(t), ay, { width: 1.5, color: THEME.colors.dk1 });
    orderBadge(X(t), ty - 0.27, i + 1);
    const lw2 = 1.9;
    if (side === "below") txt(lab, { x: X(t) - lw2 / 2, y: ay + 0.3, w: lw2, h: 0.26, fontSize: 12, bold: true, align: "center", color: C.text1 });
    else txt(lab, { x: side === "right" ? X(t) + 0.2 : X(t) - 0.2 - lw2, y: ty - 0.42, w: lw2, h: 0.28, fontSize: 12, bold: true, align: side === "right" ? "left" : "right", valign: "middle", color: C.text1 });
  });
  txt("초 (삭제 = 0)", { x: lx1 - 1.6, y: ay + 0.3, w: 1.6, h: 0.24, fontSize: 12, align: "right", color: C.accent3 });
  // 숫자 칸
  // 7회차: 응답 1,002(result.json requests.acked) = 153(acked_before_boundary) | 849(= 1,002 − 153, 보고서 계산) 중 389(acked_missing_total) 사라짐.
  txt("기준: RTO = 삭제부터, 서비스 중단 = 첫 실패부터", { x: M, y: ay + 0.3, w: 5.6, h: 0.26, fontSize: 12, color: C.accent3 });
  const sy0 = ay + 0.62, aAll = del9.requests.acked, aPre = del9.acked_before_boundary, aPost = aAll - aPre, aGone = del9.acked_missing_total;
  txt(`응답 ${num(aAll)}건 (result.json) = ${aPre} (result.json) + ${aPost} (${num(aAll)} − ${aPre}, 보고서 계산)`, { x: M, y: sy0, w: CW, h: 0.26, fontSize: 12, bold: true, color: C.text1 });
  const sbY = sy0 + 0.28, sbH = 0.34, sx0 = M, sW = CW, S1 = (aPre / aAll) * sW, S2 = ((aPost - aGone) / aAll) * sW;
  bar(sx0, sbY, S1, sbH, C.accent6, THEME.colors.accent2);
  txt(`${aPre} · 손실 0`, { x: sx0, y: sbY, w: S1, h: sbH, fontSize: 12, bold: true, align: "center", valign: "middle", color: C.text1 });
  bar(sx0 + S1, sbY, S2, sbH, C.background1, THEME.colors.dk2);
  txt(`${aPost - aGone} 남음 (${aPost} − ${aGone}, 계산)`, { x: sx0 + S1, y: sbY, w: S2, h: sbH, fontSize: 12, align: "center", valign: "middle", color: C.text1 });
  bar(sx0 + S1 + S2, sbY, sW - S1 - S2, sbH, "D1D5DB", THEME.colors.dk2);
  txt(`${aGone} 사라짐 (result.json)`, { x: sx0 + S1 + S2, y: sbY, w: sW - S1 - S2, h: sbH, fontSize: 12, bold: true, align: "center", valign: "middle", color: C.text1 });
  const sy = sbY + sbH + 0.12, sh = YB - sy, tw0 = 4.7, tw = (CW - tw0 - 0.5) / 2;
  stat(M, sy, tw0, sh, "대기 서버 주문 · DELETE 끝난 2초 뒤", `2,600만 → ${del9Replica}`, "건", "그때 ti-db-1의 주문 수", "ng");
  stat(M + tw0 + 0.25, sy, tw, sh, `삭제 전 응답 ${del9.acked_before_boundary}건`, `손실 ${del9.lost_acked_orders}`, "건", "삭제 직전으로 되살림", "ok");
  const bx = M + tw0 + tw + 0.5;
  box(bx, sy, tw, sh, C.background2);
  txt(`삭제 뒤 응답 ${del9.requests.acked - del9.acked_before_boundary}건 중 ${del9.acked_missing_total}건`, { x: bx + 0.2, y: sy + 0.1, w: tw - 0.4, h: 0.3, fontSize: 15, bold: true, color: C.accent3 });
  big(bx + 0.2, sy + 0.4, tw - 0.4, 0.5, "되돌리며 사라짐", null, { pt: 20 });
  txt(`${del9.acked_after_boundary_discarded_by_design} 설계상 버림\n+ ${del9.acked_missing_after_recover_start} 복구 시작 뒤 응답`, { x: bx + 0.2, y: sy + 0.95, w: tw - 0.4, h: 0.56, fontSize: 13, color: C.accent3 });
  txt(`${del9.acked_missing_after_recover_start}건의 원인 확인 안 함`, { x: bx + 0.2, y: sy + 1.55, w: tw - 0.4, h: 0.28, fontSize: 13, bold: true, color: C.accent1 });
}

// 6회차: 되붙기 시간 = t_rejoin − t_heal(events.json). 고친 뒤 10회와 그중 주 서버 꺼짐 3회의 범위.
const rejoin9 = Object.values(f9).map((r) => r.events.t_rejoin - r.events.t_heal);
const rejoinCrash = [f9.crashA, f9.crashS, f9.crash10].map((r) => r.events.t_rejoin - r.events.t_heal);
// 전환이 일어나 옛 주 서버가 되붙은 7회(주 서버 꺼짐 3, 고립 2, 패트로니 멈춤 1, 흔들림 10초 TTL 1). 대기 서버 꺼짐 2회와 전환 없음(flaky30)은 옛 주 서버가 아니다.
const rejoinOld = [f9.crashA, f9.crashS, f9.crash10, f9.partA, f9.partS, f9.freeze, f9.flaky10].map((r) => r.events.t_rejoin - r.events.t_heal);
const rejoinBefore = (() => { const e = readJson("replication/20261204-043524-primary-crash/events.json"); return e.t_rejoin - e.t_heal; })();
const rng1 = (v) => `${f1(Math.min(...v))}~${f1(Math.max(...v))}`;
if (rng1(rejoinOld) !== "12.3~32.1") throw new Error(`옛 주 서버 되붙기 범위가 예상과 다르다: ${rng1(rejoinOld)}`);
if (rng1(rejoin9) !== "6.9~32.1" || rng1(rejoinCrash) !== "22.2~32.1") throw new Error(`되붙기 범위가 예상과 다르다: ${rng1(rejoin9)}, ${rng1(rejoinCrash)}`);
content("되붙기 = 꺼졌던 옛 주 서버가 대기 서버로 돌아옴",
  "장애 전환 뒤 옛 주 서버를 다시 켜면 새 주 서버의 대기 서버로 돌아와야 한다(되붙기). 그래야 다음 장애를 막을 대기 서버가 생긴다. 9단계 첫 '주 서버 꺼짐' 실험(실행 docs/reports/replication/20261204-043524-primary-crash)에서 이것이 10분 넘게 되지 않았다(트러블슈팅 018). "
  + "WAL 안의 위치(8/BC처럼 '파일 번호/위치')는 책의 쪽 번호처럼 앞으로만 커진다. 이 장의 점 셋은 서로 다른 것이다. 8/D7 = 두 갈래가 갈라진 곳, 8/D5 = 그보다 앞의 마지막 공통 체크포인트(patroni-log-ti-db-1.txt 12~13행: 'diverged at WAL location 8/D700A270 on timeline 24', 'rewinding from last common checkpoint at 8/D50125C0'), 8/BC = 다시 켤 때 요청한 WAL 조각(트러블슈팅 018 9행: 'requested WAL segment 0000001800000008000000BC'). "
  + "1 Patroni가 옛 주 서버를 pg_rewind(갈라지기 전의 공통 체크포인트까지 되감는 도구)로 8/D5까지 되감았다. 2 되감은 서버가 옛 TL 24의 WAL을 다시 재생하려고 8/BC 조각을 요청했지만, 새 주 서버의 pg_wal에는 이미 없었다(대기 서버이던 동안 재활용했고, 복제 슬롯은 승격 뒤에 생김). "
  + "8/BC가 공통 체크포인트 8/D5보다 앞인 까닭은 확인하지 않았다(주황 글씨). 체크포인트의 재생 시작점(redo 위치)이 체크포인트 기록보다 앞에 있기 때문으로 추정한다. "
  + "복제 슬롯 = 주 서버가 '이 대기 서버가 아직 받지 않은 WAL은 지우지 않는다'고 표시해 두는 자리다. "
  + "3 그 조각은 WAL-G 저장소에는 있었다(db-1이 주 서버일 때 올림). 그런데 대기 서버에는 저장소에서 받는 길(restore_command)이 없었다. "
  + `고친 것: Patroni 설정에 restore_command로 ti-wal-restore 래퍼(standby 모드: 못 받으면 1 = 없음)를 넣었다. 그 뒤 실험 10회에서는 장애를 푼 뒤 ${rng1(rejoin9)}초 만에 대기 서버가 다시 streaming이 됐다(events.json의 t_rejoin − t_heal). 그중 대기 서버를 끈 2회(051806·052117)와 전환이 없던 1회(054854)는 옛 주 서버가 아니다. 옛 주 서버가 되붙은 것은 전환이 일어난 7회로 ${rng1(rejoinOld)}초이고, 주 서버 꺼짐 3회만 보면 ${rng1(rejoinCrash)}초다. 고치기 전(043524)은 ${f1(rejoinBefore)}초였다(043524 events.json의 t_rejoin − t_heal). `
  + "7회차 읽는 법: 맨 위가 고친 것(restore_command)과 전후 수치다. 고치기 전 1214.3초는 되붙지 못하고 10분 넘게 걸린 043524 실행의 t_rejoin − t_heal이고, 고친 뒤 12.3~32.1초는 전환이 있었던 실험 7회(주 서버 꺼짐 3 · 고립 2 · Patroni 멈춤 1 · 패킷 손실 TTL 10 1)의 같은 값이다. 아래 초록 줄이 분모와 기준이다. 실행별 값은 보고서 부록 표를 본다. "
  + "체크포인트는 DB가 '여기까지는 데이터 파일에 반영했다'고 남기는 책갈피다. 시간선의 점 셋은 모양으로 가른다: 사각 8/BC(다시 켤 때 요청한 WAL 조각), 동그라미 8/D5(마지막 공통 체크포인트), 마름모 8/D7(갈라진 곳). WAL 위치는 쪽 번호라 오른쪽으로 갈수록 나중이다. 번호 1은 오른쪽(db-1 꺼짐)에서 시작해 왼쪽(8/D5)으로 되감는 화살표라 화살표는 왼쪽을 향하지만 위치는 이전으로 가는 것이다. 점선 2는 옛 주 서버 db-1이 8/BC를 새 주 서버에 요청했다가 없었다는 뜻이다. "
  + `${TL_TAG}: 이 장애로 TL 24 → 25(043524 patroni-before/after.json). '018'은 docs/troubleshooting/의 기록 번호다.`, "rewind");
{
  // 7회차: 위에 고친 것과 전후 수치, 정의 3칸. 가운데 시간선은 점 셋을 모양으로 가른다(사각 8/BC · 동그라미 8/D5 · 마름모 8/D7).
  const ly = 3.95, xBC = M + 2.0, xD5 = M + 4.4, xD7 = M + 6.5, xOff = M + 8.6, xEnd = W - M - 0.4, yB = ly + 0.8, x0 = M + 0.2;
  {
    const by0 = 1.38, bh0 = 0.78, wL = 4.3, wM = 3.55, g0 = 0.6;
    node(M, by0, wL, bh0, "고친 것: restore_command", "대기 서버도 저장소에서 WAL 받기", { titlePt: 18, subPt: 13, lineW: 2.5, line: THEME.colors.dk1 });
    chip(M + wL + 0.2, by0, wM, bh0, `고치기 전 ${f1(rejoinBefore)}초`, "ng", { sub: "되붙지 못함 (실행 043524)", pt: 18, subPt: 13 });
    arrow(M + wL + 0.2 + wM, by0 + bh0 / 2, M + wL + 0.2 + wM + g0 * 0.5, by0 + bh0 / 2);
    chip(M + wL + 0.2 + wM + g0 * 0.5, by0, CW - wL - 0.2 - wM - g0 * 0.5, bh0, `고친 뒤 ${rng1(rejoinOld)}초`, "ok", { sub: "되붙기 7회 (t_rejoin − t_heal)", pt: 18, subPt: 13 });
    const dw = (CW - 0.3) / 3, dy0 = by0 + bh0 + 0.12;
    [["pg_rewind", "공통 체크포인트까지 되감는 도구"], ["체크포인트", "책갈피 = 여기까지 디스크에 반영"], ["WAL 위치 8/BC", "쪽 번호 · 앞으로만 커짐"]].forEach(([k, d], i2) => {
      const dx = M + i2 * (dw + 0.15);
      box(dx, dy0, dw, 0.44, C.background2);
      cur.addText([{ text: `${k}  `, options: { bold: true, color: C.text1, fontSize: 13 } }, { text: `= ${d}`, options: { color: C.text1, fontSize: 12 } }],
        { isTextBox: true, x: dx + 0.1, y: dy0, w: dw - 0.2, h: 0.44, margin: 0, valign: "middle", align: "left", objectName: `text-${++seq}` });
    });
  }
  seg(x0, ly, xOff, ly, { width: 2 });
  txt("← 이전", { x: x0, y: ly - 0.32, w: 1.0, h: 0.26, fontSize: 12, color: C.accent3 });
  txt("나중 →", { x: xD7 + 0.3, y: ly + 0.14, w: 1.0, h: 0.26, fontSize: 12, color: C.accent3 });
  txt("TL 24 · 옛 주 서버 db-1", { x: xOff + 0.15, y: ly - 0.16, w: xEnd - xOff, h: 0.32, fontSize: 13, bold: true, valign: "middle", color: C.text1 });
  elbow([[xD7, ly], [xD7, yB], [xEnd, yB]], { width: 2 });
  txt("TL 25 · 새 주 서버 db-2", { x: xEnd - 2.6, y: yB + 0.04, w: 2.6, h: 0.3, fontSize: 13, bold: true, align: "right", color: C.text1 });
  // 점 셋: 모양으로 가른다
  const SH = { bc: pres.ShapeType.rect, d5: pres.ShapeType.ellipse, d7: pres.ShapeType.diamond };
  const pt3 = (x, kind, fill) => cur.addShape(SH[kind], { x: x - 0.1, y: ly - 0.1, w: 0.2, h: 0.2, fill: { color: fill }, line: { color: THEME.colors.dk2, width: 1.5 }, objectName: `mark-${++seq}` });
  pt3(xBC, "bc", THEME.colors.lt1); pt3(xD5, "d5", THEME.colors.dk2); pt3(xD7, "d7", THEME.colors.dk2);
  dotAt(xOff, ly, 0.16, THEME.colors.lt1);
  [[xBC, "8/BC 요청한 WAL 조각"], [xD5, "8/D5 공통 체크포인트"], [xD7, "8/D7 갈라진 곳"], [xOff, "db-1 꺼짐"]].forEach(([x, t]) => {
    txt(t, { x: x - 0.98, y: x === xD7 ? ly - 0.42 : ly + 0.14, w: 1.96, h: 0.28, fontSize: 12, bold: x !== xOff, align: "center", color: C.text1 }); // 8/D7은 아래로 갈래 선이 지나가 위에 적는다
  });
  // 1 되감기(선 위): 꺼진 곳 → 공통 체크포인트. 번호는 화살표가 시작하는 오른쪽에 둔다.
  elbow([[xOff, ly - 0.12], [xOff, ly - 0.6], [xD5, ly - 0.6], [xD5, ly - 0.12]]);
  orderBadge(xOff - 0.4, ly - 0.6, 1);
  txt("pg_rewind로 8/D5까지 되감음", { x: xD5 + 0.4, y: ly - 0.92, w: 3.4, h: 0.28, fontSize: 13, bold: true, color: C.text1 });
  // 8/BC가 8/D5보다 앞인 까닭: 확인 안 함(주황 글씨)
  txt("8/BC가 8/D5보다 앞인 까닭 = 확인 안 함\n(체크포인트 재생 시작점으로 추정)", { x: M, y: ly - 0.95, w: xD5 - M - 0.3, h: 0.6, fontSize: 12, bold: true, color: C.accent1 });
  // 2 8/BC 요청 → 새 주 서버 pg_wal에 없음, 3 WAL-G 저장소에서 받음(고친 뒤)
  const by = yB + 0.5, bh = 0.78, bw = 2.7;
  limBox(M, by, bw, bh, "새 주 서버의 pg_wal\n8/BC 이미 지워짐", 13, { align: "center" });
  const wx = M + bw + 0.6;
  node(wx, by, bw, bh, "WAL-G 저장소", "8/BC 있음 (db-1이 올림)", { titlePt: 14, subPt: 13, fill: C.accent6, line: THEME.colors.accent2 });
  const bxl = xBC - 0.2;
  vBlocked(bxl, ly + 0.42, by);
  txt("옛 주 서버 db-1이\n요청 → 없음", { x: M, y: (ly + by) / 2 + 0.2, w: bxl - 0.15 - M, h: 0.46, fontSize: 12, align: "right", color: C.accent3 });
  orderBadge(bxl - 0.5, ly + 0.62, 2);
  const my = (ly + 0.42 + by) / 2;
  elbow([[wx + 0.5, by], [wx + 0.5, my], [xBC + 0.2, my], [xBC + 0.2, ly + 0.42]]);
  txt("받음 (고친 뒤)", { x: xBC + 0.35, y: my - 0.32, w: 1.5, h: 0.26, fontSize: 12, color: C.accent3 });
  orderBadge(wx + 0.5, my + 0.3, 3);
  txt(`${TL_TAG} · 이 장애로 24 → 25 (실행 043524) · 018 = 트러블슈팅 기록`, { x: wx + bw + 0.4, y: by, w: W - M - (wx + bw + 0.4), h: bh, fontSize: 12, valign: "middle", color: C.accent3 });
  // 7회차(d): 분모와 기준이 한 줄에 드러나게
  chip(M, by + bh + 0.2, CW, YB - (by + bh + 0.2) - 0.02, `장애를 푼 뒤 다시 사본 받기까지 · 전환이 있었던 실험 7회 (그중 주 서버 꺼짐 3회 ${rng1(rejoinCrash)}초)`, "ok", { pt: 15 });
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
  col(cx + cw + 0.4, "결함", C.text1, "ng", ["DB 서버 정지 → 원인 알림 없음", "비워 둔 서버를 정상으로 셈", "실제 패치를 롤링으로 잰 적 없음", "부하 도구가 실패를 적게 셈", "DB를 멈춘 뒤에야 입력 검사", "네트워크 장치(eth0)에 설정 일부만"]);
}

content("검토 뒤 수정과 재확인",
  `근거는 docs/reports/audit/20261202-fixes/와 docs/paper.md 5.11절. 대부분은 다시 고장 내서 확인했다. DB 서버 정지 훈련: 전에는 원인 알림(PostgresDown)이 오지 않고 통지 ${vmBefore.firing}건, 후에는 ${vmAfter.latency}초에 도착하고 통지 ${vmAfter.firing}건. `
  + `사전 점검은 살아 있는지와 비워져 있는지를 함께 본다. 한 대를 비운 채 실행하면 첫 작업에서 멈춘다. 밀린 보안 패치를 롤링으로 적용했다(69개 → 0개). 부하 도구는 일정한 간격으로 보내게 했다. 그래서 같은 재현 실험의 실패 수가 ${naiveReplay.failed}건에서 ${naiveNew.failed}건으로 늘었는데, 이것은 나빠진 것이 아니라 측정 도구가 실패를 제대로 세게 된 것이다. 복구 절차는 DB를 멈추기 전에 형식과 백업을 검사하며 잘못된 입력 5가지 모두 멈추기 전에 실패했다. `
  + `네트워크 장치마다 값을 직접 넣어 6대에서 확인했고(9단계 전, 7대로 다시 확인한 기록은 없다) 웹 2대는 재부팅 뒤에도 유지된다. 삭제 시나리오: 12/1 실행에서 응답받고 사라진 주문은 ${deleteLost}건이었고 그중 5건은 삭제 전 주문이었다. 고친 뒤에는 목표 시각 전 ${del2.acked_before_boundary}건 중 손실 ${del2.lost_acked_orders}건, 사라진 ${del2.acked_missing_total}건은 모두 복구 시작 뒤의 주문이다. `
  + "확인하지 않은 것: 새로 넣은 알림 규칙 3개가 실제 장애에서 울리는지, 로그 중복 문서 수의 전후, 드리프트 훈련을 중간에 죽였을 때의 복구."
  + flowRef("b", "f"));
{ mark("fixes");
  const data = [
    ["DB 서버 정지 → 원인 알림 없음", "수집 끊김도 조건에", `${vmAfter.latency}초에 도착`],
    ["비워 둔 서버를 정상으로 셈", "살아 있음 + 비움 확인", "첫 작업에서 멈춤", "잘못된 입력을 시작 전에 거부 (안전)"],
    ["실제 패치를 롤링으로 잰 적 없음", "밀린 패치 롤링 적용", `실패 ${realRolling.failed} / ${num(realRolling.total)} · 밀린 69 → 0`],
    ["부하 도구가 실패를 적게 셈", "정해진 시각에 보냄", `제대로 셈: ${naiveReplay.failed} → ${naiveNew.failed}건`],
    ["DB를 멈춘 뒤에야 입력 검사", "멈추기 전에 검사", "잘못된 입력 5 / 5 차단"],
    ["네트워크 장치(eth0)에 설정 일부만", "장치마다 직접", "9단계 전(6대) 확인"],
  ];
  const w1 = 4.1, w2 = 3.6, x2 = M + w1 + 0.5, x3 = x2 + w2 + 0.5, w3 = W - M - x3, g = 0.12;
  head(M, Y0, w1, "결함", C.text1); head(x2, Y0, w2, "수정"); head(x3, Y0, w3, "재확인", C.accent2);
  const rh = (YB - Y0 - 0.45 - g * 5) / 6;
  data.forEach(([a, b, c, sub], i) => {
    const y = Y0 + 0.45 + i * (rh + g);
    chip(M, y, w1, rh, a, "ng", { pt: 15 });
    arrow(M + w1, y + rh / 2, x2, y + rh / 2);
    chip(x2, y, w2, rh, b, null, { pt: 15 });
    arrow(x2 + w2, y + rh / 2, x3, y + rh / 2);
    chip(x3, y, w3, rh, c, "ok", { pt: 15, sub, subPt: 12 });
  });
}

content("되풀이된 문제 모양 여섯",
  "docs/paper.md 6.2절. 칸마다 한 줄 사건 요약과, 그 사건을 다룬 이 덱의 장 번호(청록)를 붙였다. 덱에 장이 없는 사건은 트러블슈팅 기록 번호(회색 '기록 NNN (덱 밖)', docs/troubleshooting/의 덱 밖 문서)를 붙였다. 001 AppArmor 경로, 002 MinIO 중단, 003 이미지 빌드 중 네트워크 꺼짐, 004 시각 형식, 005 재시작 뒤 WAL 미전송, 006 멈춘 백업, 007 감사 규칙 미적재, 008 패키지 저장소 장애. ① 설정했다와 동작한다는 다르다: WAL 전송 주기(005), 감사 규칙(007), ufw 충돌, eth0 하드닝 모두 파일은 맞았지만 동작은 달랐다. ② 끝나지 않는 작업이 실패보다 어렵다: 멈춘 백업(006), 패키지 서버 장애로 멈춘 첫 부팅(008). 기다리는 쪽이 제한 시간을 정해야 한다. "
  + "③ 실패 경로는 실패시켜 봐야 안다: 시점 복구의 시각 형식(004), 백업 실패 처리(006), 검증기 시험, 드리프트 훈련, 그리고 추가 시나리오 j·k에서 실패해야 할 복구가 성공처럼 끝난 것(저장소가 끊긴 복구의 반쪽 승격, 트러블슈팅 012 · 새 키만으로 교체 전 이력 파일을 못 읽음, 013). ④ 한 번의 측정은 우연이다: 손실 0건이 나온 우연, 같은 설정의 감지 시간 14초 차. "
  + "⑤ 증상이 난 층이 아니라 아래층부터: 권한 없음의 원인은 AppArmor(001), DNS가 아니라 꺼진 네트워크 장치(003), 패키지 서버(008). ⑥ 측정 도구도 의심한다: 부하 도구를 고치자 같은 실험의 실패율이 약 1%에서 약 6%로 올랐다.");
{
  // 칸마다 한 줄 사건 요약과 그 사건이 나온 장 번호(3회차: 사건 번호만으로는 읽을 수 없다는 지적)
  const r60 = Math.min(...rpo(chaos.s60)).toFixed(1);
  const cards = [
    ["설정 ≠ 동작", [["재시작 뒤 WAL이 5분간 안 올라감", sref("rpo")], ["감사 규칙 14줄 중 12줄만 적재", sref("audit")], ["ufw가 커널 값을 되돌림", sref("hardening")]]],
    ["끝나지 않는 작업", [["막힌 백업이 630초째 실행 중", sref("stuck")], ["저장소 장애로 첫 부팅 멈춤", "기록 008"]]],
    ["실패 경로는 실패시켜야", [["1줄 변조 → 실패 판정", sref("restoreVerify")], ["손으로 바꾼 설정 6곳 점검", sref("drift")], ["잘못된 복구 입력 5가지", sref("fixes")], ["끊긴 복구 = 성공처럼", sref("cut")]]],
    ["한 번은 우연", [[`60초 주기인데 잃은 폭 ${r60}초`, sref("rpo")], ["같은 설정 감지 78.3초 · 92.7초", sref("alertTune")]]],
    ["아래층부터", [["권한 없음 → 원인은 AppArmor", sref("provision")], ["DNS 아닌 꺼진 네트워크 장치", "기록 003"], ["멈춘 첫 부팅 → 패키지 저장소", "기록 008"]]],
    ["측정 도구도 의심", [["부하 도구를 고치자 실패율 1% → 6%", sref("loadgen")]]],
  ];
  const cw = (CW - 0.6) / 3, ch = (YB - Y0 - 0.3 - 0.32) / 2;
  txt(`회색 '기록 NNN' = 덱 밖 문서 (docs/troubleshooting/의 트러블슈팅 기록) · 014~018은 9단계 (018 되붙기 → ${sref("rewind")})`, { x: M, y: YB - 0.28, w: CW, h: 0.28, fontSize: 12, color: C.accent3 });
  cards.forEach(([h, list], i) => {
    const x = M + (i % 3) * (cw + 0.3), y = Y0 + Math.floor(i / 3) * (ch + 0.3);
    box(x, y, cw, ch, C.background1, { line: THEME.colors.dk2 });
    listNo(x + 0.2, y + 0.2, i);
    txt(h, { x: x + 0.75, y: y + 0.17, w: cw - 0.95, h: 0.48, fontSize: 18, bold: true, valign: "middle", color: C.text1 });
    const rw = 0.95, lh = list.length > 3 ? 0.38 : 0.46, lg = list.length > 3 ? 0.04 : 0.05, ly0 = y + (list.length > 3 ? 0.62 : 0.68);
    list.forEach(([t, ref], k) => {
      const yy = ly0 + k * (lh + lg);
      box(x + 0.2, yy, cw - 0.4, lh, C.background2);
      txt(t, { x: x + 0.32, y: yy, w: cw - 0.64 - rw, h: lh, fontSize: 13, valign: "middle", color: C.text1 });
      txt(ref, { x: x + cw - 0.3 - rw, y: yy, w: rw, h: lh, fontSize: 13, bold: true, align: "right", valign: "middle", color: ref.startsWith("기록") ? C.accent3 : C.accent2 });
    });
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
  + `서버·가상화 점검, 패치, 보안 설정, 장애 대응: VM 7대를 코드로 만들고 보안 설정을 강화, 실제 보안 패치를 한 대씩 비우고 올려 ${num(realRolling.total)}건 중 실패 ${realRolling.failed}건(1회). 백업·복구 운영과 복구 테스트: 최신 백업을 격리 VM에 복원해 6개 항목 자동 검증(${restore.n}회 통과), 측정 RPO ${range(rpo(chaos.s10))}초. `
  + `지표·로그로 이상 징후 파악과 재발 방지: 정한 장애 5종에서 기대 알림 ${alerts.expected}건 도착, 문제 기록은 확인한 것, 원인, 배운 점까지. 반복 업무 자동화: 명령 한 줄로 전체 생성, 복구 검증·장애 주입·드리프트 점검·롤링 패치를 스크립트와 플레이북으로. `
  + `복제와 자동 전환(보고서 5.13절): 비동기 고립 때 응답받은 주문 83건 손실을 재고 동기 + 강등 허용으로 바꿔 0건 확인(대가: 같은 고립에서 쓰기 중단 ${f1(f9.partA.write_outage_seconds)} → ${f1(f9.partS.write_outage_seconds)}초, 각 1회), 주 서버를 끄면 34.3초(비동기)·36.2초(동기) 만에 대기 서버가 넘겨받음(쓰기 중단 = 첫 실패 → 다시 성공, 각 1회). 지표·알림 개선: 같은 장애의 통지 ${alerts.totalBefore}건 → ${alerts.totalAfter}건, 원인 누락 ${alerts.missed}건. 복구가 실패할 때 안전하게 멈추는가(추가 j·k, 보고서 5.12절): 복원 도중 저장소를 끊은 자동 실행 중 고친 뒤 3회 모두 반쪽 데이터로 승격하지 않았고, 같은 조건(차단 20초 뒤 SIGTERM)에서 차단 20.3초에 PostgreSQL이 복구를 멈췄다(chaos/20261203-035844). 키를 V1에서 V2로 바꾼 뒤 새 키만으로는 교체 전 이력 파일을 못 읽어 복구가 시작 전에 멈췄고, 옛 키 목록으로 다시 시도하게 고쳐 9.6초에 복원, 9,109건 일치(key-rotation/20261203-053105-recheck r1). 각 1회. 프라이빗 클라우드 전환 검증: 오픈소스만으로 한 호스트에 구성하고 새 환경의 절차를 고장 실험으로 검증하는 연습. 전환 작업 자체는 해 보지 않았다.`);
{
  const data = [
    ["점검 · 패치 · 장애 대응", `롤링 패치 실패 ${realRolling.failed} / ${num(realRolling.total)}`, "ok"],
    ["백업 · 복구 테스트", `격리 복원 ${restore.n} / ${restore.n} · RPO ${range(rpo(chaos.s10))}초 (10초 주기)`, "ok"],
    ["지표 · 로그 · 재발 방지", `기대 알림 ${alerts.expected} / ${alerts.expected} · 문제 기록`, "ok"],
    ["자동화 · 표준화", "make up · 플레이북 · 스크립트", "ok"],
    ["알림 개선", `통지 ${alerts.totalBefore} → ${alerts.totalAfter} · 원인 누락 ${alerts.missed}`, "ok"],
    ["복구 실패 때 안전히 멈춤 (j · k)", `반쪽 승격 0회 · ${X.cut.afterKill.attempt1.seconds_cut_to_postmaster_gone}초에 멈춤 · 키 교체 뒤 복원`, "ok"],
    ["복제 · 자동 전환 (9단계)", `고립 손실 ${f9.partA.lost} → ${f9.partS.lost}건 · 대가: 고립 때 중단 ${f1(f9.partA.write_outage_seconds)} → ${f1(f9.partS.write_outage_seconds)}초`, "ok"],
    ["프라이빗 클라우드 전환", "1호스트 구성 · 전환 작업 없음", null],
  ];
  const w1 = 4.4, x2 = M + w1 + 0.7, w2 = W - M - x2, g = 0.14;
  head(M, Y0, w1, "공고 업무"); head(x2, Y0, w2, "이 프로젝트", C.accent2);
  const rh = (YB - Y0 - 0.45 - g * (data.length - 1)) / data.length;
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
  + "보여 주지 못하는 것: 실서비스 운영이 아니다(초당 5~20건, 호스트 1대). 물리 서버 하드웨어, 금융권 운영과 규제에 따른 감사 대응, 변경 승인 절차는 다루지 않았다. 상용 장비에서 오픈소스로 옮기는 전환 작업과 다른 사이트로 넘기는 사이트 단위 재해 복구(DR) 훈련(백업 VM·호스트 손실, 원격지 전환)은 해 보지 않았다. 서버·데이터 단위 장애는 실제로 일으켜 되살렸다. 같은 호스트 안의 대기 서버로 넘기는 DB 장애 전환 훈련은 9단계에서 했다(주 서버 꺼짐, 고립 등 9가지 + 정책 적용 뒤 재실험 1). 며칠 이상의 지속 운영과 여러 사람의 협업은 이 자료로 보일 수 없다.");
{
  const items = [["Linux 상태 파악", "문제 기록 · 확인한 것"], ["가상화 · 스토리지 · 보호", "구성 + 고장 실험"], ["원인 분석 · 설명", "현상 → 원인 → 배운 점"],
                 ["코드로 인프라 관리 (우대)", "멱등성 · 드리프트"], ["모니터링 개선 (우대)", "알림 전후 측정"], ["복구 검증 (우대)", "격리 복원 · 장애 주입"],
                 ["운영 기록 관리", "원자료 · 리포트 파일"], ["새 도구 검토", "MinIO → Ceph"], ["AI 활용 · 검토 (우대)", "교차 검토 (AI 세션 4개)"], ["장애 전환 훈련 (9단계)", "주 서버 꺼짐 · 고립 등 9가지"]];
  const lw = 7.6, aw = 3.3, g = 0.1, rh = (YB - Y0 - 0.45 - g * (items.length - 1)) / items.length;
  head(M, Y0, lw, "공고 항목 → 근거", C.accent2);
  items.forEach(([a, b], i) => {
    const y = Y0 + 0.45 + i * (rh + g);
    node(M, y, aw, rh, a, null, { titlePt: 14 });
    arrow(M + aw, y + rh / 2, M + aw + 0.35, y + rh / 2);
    chip(M + aw + 0.35, y, lw - aw - 0.35, rh, b, "ok", { pt: 14 });
  });
  const x = M + lw + 0.4, w = W - M - x, gaps = ["실서비스 아님 · 5~20건/초", "물리 HW · 규제 감사 없음", "사이트 간 재해 복구 · 전환 작업 없음", "장기 운영 · 협업 없음"], gg = 0.2;
  head(x, Y0, w, "보여 주지 못하는 것", C.text1);
  const gh = (YB - Y0 - 0.45 - gg * 3) / 4;
  gaps.forEach((t, i) => chip(x, Y0 + 0.45 + i * (gh + gg), w, gh, t, "ng", { pt: 16 }));
}

content("한계와 다음 단계",
  "docs/paper.md 6.3절과 7장. 한계: 호스트가 한 대라 죽으면 전부 함께 죽는다. 백업 사본이 한 곳뿐이고 저장소와의 통신이 암호화되지 않는다(TLS 없음). 알림은 파일에 기록될 뿐 사람에게 가지 않는다(12/3 사용자 결정으로 외부 전송은 붙이지 않는다). 모든 VM이 Restic 계정과 암호 하나를 함께 써서 VM 사이의 백업은 나뉘지 않는다. 격리망에서 호스트로 들어오는 길 중 Samba는 열려 있다(12/3 조회). "
  + "9단계(복제와 자동 전환)의 한계: 워치독(Patroni가 멈추면 DB를 강제로 내리는 장치)이 없어 Patroni만 멈춘 실험에서 쓰기 가능한 DB가 두 대가 됐다(손실이 없었던 것은 DB 입구(HAProxy :5432)가 옛 주 서버를 +3.2초에 뺀 덕분). 조건마다 대부분 1회다. etcd(2379·2380)와 Patroni REST(8008)는 인증·TLS 없이 평문이다. DB 5432는 SCRAM 비밀번호로 인증하지만 서버 인증서가 자체 서명이고 앱 접속 문자열에 인증서 검증 설정이 없다(앱 연결의 TLS 사용은 확인하지 않았다. 복제 연결은 12/4 pg_stat_ssl에서 TLSv1.3). Patroni 구성(DB 두 대)을 make down → make up으로 빈 상태에서 다시 만들어 본 적은 없다(docs/stages/09-replication-failover.md 한계 절). "
  + "부하는 초당 5~20건(복제 실험은 20건), 장애 실험은 조건마다 1~6회다. 근본 원인을 확인하지 못하고 우회한 문제가 둘이다: 트러블슈팅 005(재시작 뒤 WAL 미전송)와 003(이미지 빌드 중 네트워크 꺼짐). 웹 서버의 자동 보안 업데이트는 껐다. 대가: 웹 서버의 패치는 사람이 롤링 절차를 돌려야 올라간다. "
  + "야간 자동 실행(복구 검증 04:30, 드리프트 점검 05:30 KST)은 12/3에 예정 시각에 스스로 도는 것을 확인했다. 다음 단계(회색, 아직 하지 않은 계획): 백업 사본을 호스트 밖에 하나 더 둔다, 새로 넣은 알림 규칙 3개를 실제 장애로 울려 본다, 대신할 서버가 없는 4대의 패치 절차를 만든다, 알림 훈련을 반복해 감지 시간의 범위를 잰다, 우회한 두 문제의 근본 원인을 찾는다, 교체 전 백업 복구에 옛 키를 줄 선택지를 만든다, 격리망에서 호스트로 열린 Samba(137~139, 445)를 막는다, Restic 계정·암호를 VM마다 나눈다, 옛 키(V1)를 언제 지울지(교체 전 백업이 모두 지워지는 약 7일 뒤) 정한다, etcd에 TLS와 인증을, Patroni REST에 인증을 넣고 워치독(softdog)을 시험한다(9단계 한계에 대응). "
  + "7회차 읽는 법: 같은 번호 ①~⑥은 한계와 그것을 풀려는 다음 단계의 짝이고, 가운데 —는 짝이 없다는 뜻이다(짝은 이 노트의 목록에서 이어 붙인 것이다). ① 백업 사본 1곳 → 호스트 밖 사본, ② etcd·Patroni REST 무인증 평문 → etcd TLS·인증과 REST 인증, ③ 워치독 없음 → 워치독 시험, ④ 우회한 2건 → 원인 찾기, ⑤ Samba와 Restic 공유 계정 → 막기와 VM마다 분리, ⑥ 교체 전 백업이 옛 키로만 읽힘 → 옛 키 선택지와 V1 정리 시점. 각 열 맨 위 2~3개(호스트 1대, 백업 사본 1곳, etcd·REST 무인증)만 굵게 했다. 9단계 한계는 보안(etcd·REST 무인증 평문, 5432는 SCRAM 인증이지만 서버 인증서가 자체 서명이고 접속 문자열에 검증 설정이 없으며 앱 연결의 TLS 사용은 확인하지 않음), 신뢰성(워치독, 조건마다 대부분 1회), 재현성(빈 상태에서 다시 만들어 보지 않음)으로 나눈다. 워치독은 멈춘 Patroni를 강제로 내리는 장치(리눅스 softdog)다. 추가 실험은 복구 흐름 h~k 장이고, 교체 전 백업 복구는 k 장(키 교체)이다. 짝 없는 것: 호스트 1대, 5432 인증서, 재현성, 알림은 파일에만, 부하·실험 횟수, 새 알림 규칙 울려 보기, 대체 서버 없는 4대 패치.");
{
  // 7회차: 한계(왼쪽)와 다음 단계(오른쪽)를 같은 줄과 같은 번호(①~⑥)로 짝짓는다. 짝이 없으면 가운데에 —. 각 열 맨 위 2~3개만 굵게, 나머지는 회색.
  const gut = 0.7, cw = (CW - gut) / 2, rx = M + cw + gut, hY = Y0 - 0.02, y00 = Y0 + 0.45, rg = 0.07;
  const extraRef = `${FLOWNO.h.at}~${FLOWNO.k.at + FLOWNO.k.n - 1}장`, keyRef = `${FLOWNO.k.at}장`;
  txt("한계", { x: M, y: hY, w: cw, h: 0.44, fontSize: 22, bold: true, color: C.text1 });
  txt("짝", { x: M + cw, y: hY, w: gut, h: 0.44, fontSize: 14, bold: true, align: "center", valign: "middle", color: C.accent3 });
  txt("다음 단계", { x: rx, y: hY, w: cw, h: 0.44, fontSize: 22, bold: true, color: C.accent3 });
  // [왼쪽, 번호(없으면 —), 오른쪽, 높이, 왼쪽 굵게, 오른쪽 굵게, 왼쪽 2째 줄(주황)]
  const L = (t) => ({ t });
  const rows = [
    [L("호스트 1대"), null, null, 0.34, true, false],
    [L("백업 사본 1곳 · TLS 없음"), 0, "호스트 밖 백업 사본", 0.34, true, true],
    [L("보안 · etcd · REST 무인증 평문"), 1, "etcd TLS · 인증, REST 인증", 0.34, true, true],
    [{ t: "보안 · 5432 SCRAM · 자체 서명 인증서 · 검증 설정 없음", t2: "앱 연결 TLS 확인 안 함" }, null, null, 0.54, false, false],
    [L("신뢰성 · 워치독 없음"), 2, "워치독 시험", 0.34, false, false],
    [L("우회 2건 · WAL 미전송 · 빌드 중 망 꺼짐"), 3, "우회 2건의 원인 찾기", 0.34, false, false],
    [L("Samba 열림 · Restic 계정 하나 공유"), 4, "Samba 막기 · Restic 계정 VM마다", 0.34, false, false],
    [L("교체 전 백업은 옛 키로만 읽힘"), 5, `옛 키 선택지(${keyRef}) · V1 정리 시점`, 0.34, false, false],
    [L("알림은 파일에만"), null, "새 알림 규칙 3개 울려 보기 · 훈련 반복", 0.34, false, false],
    [L("재현성 · 빈 상태 재현 안 함"), null, "대체 서버 없는 4대 패치", 0.34, false, false],
    [{ t: "부하 5~20건/초 · 실험 1~6회", t2: `추가 실험(${extraRef}) 1~2회 · 버린 갈래 백업 정리 안 함` }, null, null, 0.54, false, false],
  ];
  const totalH = rows.reduce((a, r) => a + r[3], 0) + rg * (rows.length - 1);
  if (y00 + totalH > YB + 0.01) fail(`76장 줄이 넘친다: ${(y00 + totalH).toFixed(2)} > ${YB}`);
  let yy = y00;
  const mini = (x, y, w, h, t, t2, bold, side) => {
    const lineC = bold ? THEME.colors.dk2 : THEME.colors.accent4, fill = bold && side === "L" ? C.accent5 : C.background1;
    box(x, y, w, h, fill, { line: bold && side === "L" ? THEME.colors.accent1 : lineC, lineW: bold ? 1.75 : 1 });
    const runs = [{ text: t, options: { fontSize: 13, bold, color: bold ? C.text1 : C.accent3, breakLine: !!t2 } }];
    if (t2) runs.push({ text: t2, options: { fontSize: 12, color: /확인 안 함/.test(t2) ? C.accent1 : C.accent3 } });
    if (need(t, w - 0.2, 13) + (t2 ? need(t2, w - 0.2, 12) : 0) > h - 0.04) fail(`76장 칸에 글자가 넘친다: ${t}`);
    cur.addText(runs, { isTextBox: true, x: x + 0.1, y, w: w - 0.2, h, margin: 0, align: "left", valign: "middle", objectName: `node-${++seq}` });
  };
  rows.forEach(([l, no, r, h, bl, br]) => {
    mini(M, yy, cw, h, l.t, l.t2, bl, "L");
    if (no === null) txt("—", { x: M + cw, y: yy, w: gut, h, fontSize: 16, align: "center", valign: "middle", color: C.accent4 });
    else txt(LIST_NO[no], { x: M + cw, y: yy, w: gut, h, fontSize: 18, bold: true, align: "center", valign: "middle", color: C.text1 });
    if (r) mini(rx, yy, cw, h, r, null, br, "R");
    yy += h + rg;
  });
}

noteQueue.forEach(([slide, notes]) => slide.addNotes(notes.replace(/⟦flow:([a-z]+)⟧/g, (_, k) => {
  const f = FLOWNO[k];
  if (!f) throw new Error(`복구 흐름 장이 없다: ${k}`);
  return f.n > 1 ? `${f.at}~${f.at + f.n - 1}장` : `${f.at}장`;
})));
Object.keys(SREF).forEach((k) => { if (SREF_SEEN[k] !== SREF[k]) fail(`장 번호 표(SREF)가 실제와 다르다: ${k} = ${SREF[k]}장 → 실제 ${SREF_SEEN[k]}장`); });
if (problems.length) { console.error(problems.join("\n")); if (!process.env.TI_LOOSE) process.exit(1); }
pres.writeFile({ fileName: OUT }).then(async () => {
  if (process.env.APPLY_THEME) await require(process.env.APPLY_THEME).applyTheme(OUT, THEME);
  console.log(`생성: ${path.relative(ROOT, OUT)}${process.env.APPLY_THEME ? "" : " (테마 색 미적용: APPLY_THEME 없음)"}`);
});
