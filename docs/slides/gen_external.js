// 외부 소개용 포트폴리오 발표 자료 생성기 (2026-12-08 사용자 요청: "배경 개념을 잘 잡고, 왜 이런 인프라를 골랐는지, 고려한 점이 있어야 한다").
// 초기편 · 후기편(날짜순 기록)과 달리, 처음 보는 사람이 다섯 관점(왜 → 배경 개념 → 설계 결정 → 검증 → 맞바꾼 것과 한계)으로 따라오게 짠다.
// 출력: deliverables/external/infra-failure-drill-external.pptx
//
//   APPLY_THEME=<apply_theme.js> NODE_PATH=<pptxgenjs가 있는 node_modules> node docs/slides/gen_external.js
//   (docs/slides/build_portfolio.sh가 초기편 · 후기편과 함께 만든다)
//
// 약속: 바탕은 흰색, 장에는 이름표만 쓰고 설명은 발표자 노트에 둔다. 청록 = 통과 · 택한 것, 주황 = 문제 · 대가.
// 수치: 결과 파일(docs/reports/)에서 읽고 값이 예상과 다르면 멈춘다. 결과 파일로 셀 수 없는 것(복구 검증 횟수, 시나리오 수 등)은
// 보고서(docs/paper.md) · 이야기 문서(docs/story/)의 값을 고정값 V에 출처와 함께 적었다. 보고서 값이 바뀌면 여기도 바꾼다.
// 기술 선택의 근거는 단계 문서 01~07의 "결정과 근거" 표와 docs/decisions/09-replication.md에서 옮겼다.
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "../..");
const REPORTS = path.join(ROOT, "docs/reports");
const LABEL = "외부 소개용";
const OUT = process.env.TI_OUT || path.join(ROOT, "deliverables", "external", "infra-failure-drill-external.pptx");
const REPO_URL = "https://github.com/iamywl/infra-failure-drill";
const DETAIL = path.join(ROOT, "deliverables", "infra-failure-drill-slides.pptx");
const detailN = require("child_process").execFileSync("unzip", ["-Z1", DETAIL], { encoding: "utf8" })
  .split("\n").filter((l) => /^ppt\/slides\/slide\d+\.xml$/.test(l)).length;
const readJson = (p) => JSON.parse(fs.readFileSync(path.join(REPORTS, p), "utf8"));
const readLines = (p) => fs.readFileSync(path.join(REPORTS, p), "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
const f1 = (v) => Number(v).toFixed(1);
const rng = (v) => `${f1(Math.min(...v))}~${f1(Math.max(...v))}`;
const n0 = (v) => Number(v).toLocaleString("en-US");
const c1 = (v) => Number(Number(v).toFixed(1)).toLocaleString("en-US", { minimumFractionDigits: 1 });

// ── 결과 파일에서 읽는 값 ──
// 디스크 손실: 조건 없는 실행만(수정 전 · 시계 실험 제외). 10초 주기 6회, 60초 주기 4회
const dl = fs.readdirSync(path.join(REPORTS, "chaos")).filter((d) => /^2026\d+-\d+-disk-loss$/.test(d))
  .map((d) => ({ d, r: readJson(`chaos/${d}/result.json`) }));
const rpo10 = dl.filter(({ r }) => r.archive_timeout === "10s" && r.condition === "").map(({ r }) => r.measured_rpo_seconds);
const rpo60 = dl.filter(({ r }) => r.archive_timeout === "1min" && r.condition === "").map(({ r }) => r.measured_rpo_seconds);
if (rpo10.length !== 6 || rng(rpo10) !== "2.3~8.9" || rpo60.length !== 4 || rng(rpo60) !== "2.7~52.0") throw new Error("디스크 손실 RPO가 보고서와 다르다");
const b60 = dl.find(({ d }) => d === "20261201-101539-disk-loss").r, b10 = dl.find(({ d }) => d === "20261201-102329-disk-loss").r;
if (b60.lost_acked_orders !== 266 || b60.acked_before_boundary !== 375 || b10.lost_acked_orders !== 375) throw new Error("보관 주기 실험(005) 값이 예상과 다르다");
// 패치
const patchR = readJson("patch/20261202-020622-rolling/result.json"), patchN = readJson("patch/20261202-021043-naive/result.json");
if (patchR.requests_failed !== 0 || patchR.requests_total !== 2409 || patchN.requests_failed !== 58 || patchN.requests_total !== 945) throw new Error("패치 실험 값이 예상과 다르다");
// 알림: 시나리오별 발생 통지 합계
const alt = readJson("alerts/comparison.json");
const altSc = Object.values(alt.scenarios);
const notifyBefore = altSc.reduce((a, s) => a + s.before.firing_notifications, 0), notifyAfter = altSc.reduce((a, s) => a + s.after.firing_notifications, 0);
const causeMissed = altSc.reduce((a, s) => a + (s.after.cause_missed || []).length, 0);
if (notifyBefore !== 12 || notifyAfter !== 6 || causeMissed !== 0) throw new Error("알림 비교 값이 예상과 다르다");
// 9단계 복제(각 1회)
const R9 = (id) => readJson(`replication/20261204-${id}`);
const part = { async: R9("052428-partition/result.json"), sync: R9("060535-partition/result.json") };
if (part.async.lost !== 83 || part.sync.lost !== 0 || f1(part.async.write_outage_seconds) !== "16.4" || f1(part.sync.write_outage_seconds) !== "34.8"
  || f1(part.async.first_failure_offset) !== "17.6") throw new Error("고립 실험 값이 예상과 다르다");
const crash = ["050827-primary-crash", "051148-primary-crash"].map((id) => R9(`${id}/result.json`));
if (crash.some((r) => r.lost !== 0)) throw new Error("주 서버 꺼짐 실험에 손실이 있다");
const crashRange = rng(crash.map((r) => r.write_outage_seconds));
const repCrash = f1(R9("051806-replica-crash/result.json").write_outage_seconds);
const wc = readLines("replication/20261204-042934-write-cost/results.jsonl");
const wcOf = (m, d) => wc.find((r) => r.mode === m && r.delay_ms === d);
const a0 = wcOf("async", 0), s0 = wcOf("sync", 0), a20 = wcOf("async", 20), s20 = wcOf("sync", 20);
if (repCrash !== "43.5" || f1(a0.p50_ms) !== "1.6" || f1(s0.p50_ms) !== "2.4" || Math.round(s20.p50_ms) !== 42 || Math.round(a20.tps) !== 647 || Math.round(s20.tps) !== 91)
  throw new Error("복제 비용 값이 예상과 다르다");
const del9 = readJson("chaos/20261204-035646-accidental-delete/result.json");
if (del9.lost_acked_orders !== 0 || del9.acked_before_boundary !== 153 || del9.acked_missing_total !== 389
  || del9.acked_after_boundary_discarded_by_design + del9.acked_missing_after_recover_start !== 389) throw new Error("실수 삭제 실험 값이 예상과 다르다");
const ev43 = R9("043524-primary-crash/events.json");
const rejoin1st = ev43.t_rejoin - ev43.t_heal;
const rejoinOld = ["050827-primary-crash", "051148-primary-crash", "051458-primary-crash", "052428-partition", "060535-partition", "052731-patroni-freeze", "054557-flaky"]
  .map((id) => { const e = R9(`${id}/events.json`); return e.t_rejoin - e.t_heal; });
if (f1(rejoin1st) !== "1214.3" || rng(rejoinOld) !== "12.3~32.1") throw new Error("되붙기 값이 예상과 다르다");

// ── 결과 파일로 셀 수 없는 값(보고서 · 이야기 문서와 같게) ──
const V = {
  restoreN: 13,            // 보고서 5.5절: 복구 검증 정상 실행 13회(2026-12-03 00:09까지) 모두 통과
  restoreSec: "7.8~12.9",  // 보고서 5.5절: 복원 시작 → 쓰기 가능
  drift: [5, 6],           // 6단계 문서: 손으로 넣은 어긋남 6건 중 5건 탐지
  scen: [18, 15, 2, 1],    // 이야기 문서 5절: 시나리오 18개, 문제 발견 15, 설계대로 2, 한계 1
  scenKinds: "복구 8 · 알림 7 · 설정 1 · 패치 2",
  trouble: 18,             // docs/troubleshooting/ 기록 수(아래에서 센다)
  acked352: 352,           // 보고서 5.13절: 비동기 고립 때 고립 뒤 응답한 주문
  after849: 849,           // 9단계 문서: 삭제 뒤 응답 1,002 − 삭제 전 153
  makeUp: "약 10분",       // 보고서 · 3단계 문서: 빈 상태 make up(12/2, 1회)
};
const troubleN = fs.readdirSync(path.join(ROOT, "docs/troubleshooting")).filter((f) => /^\d{3}-.*\.md$/.test(f)).length;
if (troubleN !== V.trouble) throw new Error(`트러블슈팅 기록 수가 ${troubleN}건이다`);

// ── 덱 설정(상세 발표 자료와 같은 테마) ──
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
pres.title = `Infra Failure Drill ${LABEL}`;
const C = pres.SchemeColor;
const W = 13.33, M = 0.6, CW = W - 2 * M;
const Y0 = 1.5, YB = 6.8;
pres.defineSlideMaster({
  title: "COVER", background: { color: THEME.colors.lt1 },
  objects: [{ text: { text: `Infra Failure Drill · ${LABEL} · 2026-12-08`, options: { x: M, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: C.accent3, margin: 0 } } }],
});
pres.defineSlideMaster({
  title: "CONTENT", background: { color: THEME.colors.lt1 }, margin: [0.5, M, 0.6, M],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.4, w: CW, h: 0.9, fontSize: 28, bold: true, color: C.text1, align: "left", valign: "middle", margin: 0 }, text: "" } },
    { text: { text: `Infra Failure Drill · ${LABEL} · 2026-12-08`, options: { x: M, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: C.accent3, margin: 0 } } },
  ],
  slideNumber: { x: W - M - 0.6, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: THEME.colors.accent3, align: "right" },
});

// ── 도우미(상세 발표 자료의 것과 같다) ──
const em = (pt) => pt / 72;
const chW = (ch) => (/[ᄀ-ᇿ　-鿿가-힯＀-￯①-⑳→≠÷]/.test(ch) ? 1 : ch === " " ? 0.3 : /[A-Z0-9~]/.test(ch) ? 0.63 : 0.53);
function lineCount(text, w, pt) {
  const lw = (t) => [...t].reduce((a, ch) => a + chW(ch), 0) * em(pt);
  return String(text).split("\n").reduce((a, l) => a + Math.max(1, Math.ceil(lw(l) / (w * 0.95))), 0);
}
const need = (text, w, pt) => lineCount(text, w, pt) * em(pt) * 1.3;
let seq = 0, cur = null, curTitle = "";
const problems = [];
const fail = (m) => problems.push(`[${curTitle}] ${m}`);
function guard(y, h, what) { if (y + h > YB + 0.01) fail(`바닥글과 겹친다(${what})`); }
function txt(text, o) {
  const opt = { isTextBox: true, margin: 0, valign: "top", align: "left", fontSize: 14, color: C.text2, objectName: `text-${++seq}`, ...o };
  if (opt.fontSize < 12) throw new Error(`글자가 너무 작다: ${text}`);
  if (need(text, opt.w, opt.fontSize) > opt.h + 0.03) fail(`글자가 넘친다: "${String(text).slice(0, 30)}"`);
  guard(opt.y, opt.h, String(text).slice(0, 20));
  cur.addText(text, opt);
}
function box(x, y, w, h, color, o = {}) {
  guard(y, h, "상자");
  cur.addShape(pres.ShapeType.roundRect, { x, y, w, h, rectRadius: 0.07, fill: { color: color || C.background2 },
    line: o.line ? { color: o.line, width: o.lineW || 1.25, dashType: o.dash ? "dash" : "solid" } : { type: "none" }, objectName: `card-${++seq}` });
}
function node(x, y, w, h, title, sub, o = {}) {
  box(x, y, w, h, o.fill || C.background1, { line: o.line || THEME.colors.dk2, lineW: o.lineW || 1.25, dash: o.dash });
  const tp = o.titlePt || 15, sp = o.subPt || 13;
  const th = need(title, w - 0.2, tp), sh = sub ? need(sub, w - 0.2, sp) : 0;
  if (th + sh > h - 0.06) fail(`도해 상자에 글자가 넘친다: "${title}"`);
  const runs = [{ text: title, options: { fontSize: tp, bold: true, color: o.color || C.text1, breakLine: !!sub } }];
  if (sub) runs.push({ text: sub, options: { fontSize: sp, color: C.text2 } });
  cur.addText(runs, { isTextBox: true, x: x + 0.1, y, w: w - 0.2, h, margin: 0, align: o.align || "center", valign: "middle", objectName: `node-${++seq}` });
}
const KIND = { ok: () => [C.accent6, THEME.colors.accent2], ng: () => [C.accent5, THEME.colors.accent1] };
function chip(x, y, w, h, label, kind, o = {}) {
  const [fill, line] = KIND[kind] ? KIND[kind]() : [C.background1, THEME.colors.dk2];
  node(x, y, w, h, label, o.sub || null, { fill, line, titlePt: o.pt || 15, subPt: o.subPt || 13, dash: o.dash });
}
function arrow(x1, y1, x2, y2, label, o = {}) {
  cur.addShape(pres.ShapeType.line, { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1),
    flipH: x2 < x1, flipV: y2 < y1, line: { color: o.color || THEME.colors.dk2, width: o.width || 1.5, endArrowType: "triangle" }, objectName: `arrow-${++seq}` });
  if (label) {
    if (Math.abs(y2 - y1) < 0.001) txt(label, { x: Math.min(x1, x2) - 0.3, y: y1 - 0.3, w: Math.abs(x2 - x1) + 0.6, h: 0.26, fontSize: 12, align: "center", color: C.accent3 });
    else txt(label, { x: x1 + 0.1, y: (y1 + y2) / 2 - 0.13, w: o.labelW || 1.8, h: 0.26, fontSize: 12, color: C.accent3 });
  }
}
function zone(x, y, w, h, label, o = {}) {
  guard(y, h, "구역");
  cur.addShape(pres.ShapeType.rect, { x, y, w, h, fill: { type: "none" }, line: { color: THEME.colors.accent4, width: 1, dashType: o.dash ? "dash" : "solid" }, objectName: `zone-${++seq}` });
  txt(label, { x: x + 0.1, y: y + 0.06, w: w - 0.2, h: 0.26, fontSize: 12, color: C.accent3 });
}
const notes = [];
function content(title, note) {
  cur = pres.addSlide({ masterName: "CONTENT" }); curTitle = title;
  if (need(title, CW, 28) > 0.6) fail(`제목이 한 줄을 넘는다`);
  cur.addText(title, { placeholder: "title" });
  notes.push([cur, note]);
}
// 큰 수 타일: 이름표 / 값 / 조건
function stat(x, y, w, h, label, value, cond, kind) {
  const [fill, line] = KIND[kind] ? KIND[kind]() : [C.background2, null];
  box(x, y, w, h, fill, line ? { line, lineW: 1.5 } : {});
  txt(label, { x: x + 0.25, y: y + 0.18, w: w - 0.5, h: 0.32, fontSize: 15, bold: true, color: C.text1 });
  txt(value, { x: x + 0.25, y: y + 0.55, w: w - 0.5, h: 0.75, fontSize: 32, bold: true, color: C.text1, valign: "middle" });
  txt(cond, { x: x + 0.25, y: y + h - 0.58, w: w - 0.5, h: 0.45, fontSize: 12, color: C.accent3, valign: "bottom" });
}

// ── 8회차(2026-12-07) 추가 도우미 ──
// 용어 띠: 그 장에서 처음 나온 용어를 장 아래에 한 줄씩 푼다(이름표 크기). 본문 도해는 YT 위에서 끝나야 한다.
const YT = 6.0;
function terms(list) {
  const t = "용어   " + list.map(([a, b]) => `${a} = ${b}`).join("   ·   ");
  box(M, YT - 0.06, CW, YB - YT + 0.06, C.background2);
  txt(t, { x: M + 0.2, y: YT, w: CW - 0.4, h: YB - YT - 0.04, fontSize: 12, color: C.text2, valign: "middle" });
}
// 깊이 보기: 현상(왜 문제인가) → 원인 → 해결 → 재검증 네 칸, 아래 교훈 한 줄, 맨 아래 용어 띠
function dive(title, note, cols, lesson, tl) {
  content(title, note);
  const n = cols.length, g = 0.45, w = (CW - g * (n - 1)) / n, y = Y0 + 0.42, h = 2.55;
  cols.forEach(([head, main, sub, kind], i) => {
    const x = M + i * (w + g);
    txt(head, { x, y: Y0, w, h: 0.36, fontSize: 16, bold: true, color: kind === "ng" ? C.accent1 : kind === "ok" ? C.accent2 : C.accent3 });
    chip(x, y, w, h, main, kind, { sub, pt: 18, subPt: 14 });
    if (i < n - 1) arrow(x + w, y + h / 2, x + w + g, y + h / 2);
  });
  box(M, y + h + 0.2, CW, 0.65, C.background1, { line: THEME.colors.dk2, lineW: 1 });
  txt(lesson, { x: M + 0.3, y: y + h + 0.2, w: CW - 0.6, h: 0.65, fontSize: 17, bold: true, color: C.text1, valign: "middle" });
  if (tl) terms(tl);
}
// 시간 막대 한 칸: [시작, 끝]을 축(x0..x1, 0..tmax초) 위에 그린다
function seg(x0, x1, tmax, y, h, a, b, fill, line, label) {
  const sx = (t) => x0 + (x1 - x0) * t / tmax;
  box(sx(a), y, sx(b) - sx(a), h, fill, line ? { line, lineW: 1.25 } : {});
  if (label) txt(label, { x: sx(a) + 0.05, y, w: sx(b) - sx(a) - 0.1, h, fontSize: 13, align: "center", valign: "middle", color: C.text1 });
}
function vline(x, y1, y2, color) {
  cur.addShape(pres.ShapeType.line, { x, y: y1, w: 0, h: y2 - y1, line: { color: color || THEME.colors.accent1, width: 2 }, objectName: `vline-${++seq}` });
}

// ── 외부 소개용 도우미 ──
const YL = 1.32, Y1 = 2.0;     // 한 줄 요약 띠, 본문 시작
function lead(text) { txt(text, { x: M, y: YL, w: CW, h: 0.45, fontSize: 18, bold: true, color: C.accent2 }); }
// 장 번호 기록: 지도 장(2장)이 적은 번호와 실제 번호가 같은지 끝에서 확인한다
const marks = {};
const mark = (k) => { marks[k] = notes.length + 1; };
// 깊이 보기(현상 → 원인 → 해결 → 다시 측정) 네 칸 + 교훈 한 줄 + 용어 띠
function dive2(cols, lesson, tl) {
  const n = cols.length, g = 0.4, w = (CW - g * (n - 1)) / n, y = Y1 + 0.42, h = 2.4;
  cols.forEach(([head, main, sub, kind], i) => {
    const x = M + i * (w + g);
    txt(head, { x, y: Y1, w, h: 0.36, fontSize: 16, bold: true, color: kind === "ng" ? C.accent1 : kind === "ok" ? C.accent2 : C.accent3 });
    chip(x, y, w, h, main, kind, { sub, pt: 18, subPt: 14 });
    if (i < n - 1) arrow(x + w, y + h / 2, x + w + g, y + h / 2);
  });
  box(M, y + h + 0.2, CW, 0.7, C.background1, { line: THEME.colors.dk2, lineW: 1 });
  txt(lesson, { x: M + 0.3, y: y + h + 0.2, w: CW - 0.6, h: 0.7, fontSize: 17, bold: true, color: C.text1, valign: "middle" });
  if (tl) terms(tl);
}
// 고른 것과 버린 것: 영역 | 택한 것 | 택하지 않은 것 | 이유
function choices(rows) {
  const xs = [M, M + 1.75, M + 4.45, M + 7.15], ws = [1.6, 2.5, 2.5, W - M - (M + 7.15)];
  ["영역", "택한 것", "택하지 않은 것", "이유"].forEach((hd, i) =>
    txt(hd, { x: xs[i], y: Y1, w: ws[i], h: 0.34, fontSize: 15, bold: true, color: i === 1 ? C.accent2 : i === 2 ? C.accent3 : C.text1 }));
  const y0 = Y1 + 0.45, gap = 0.1, rh = (YB - 0.05 - y0) / rows.length - gap;
  rows.forEach(([area, pick, drop, why], i) => {
    const y = y0 + i * (rh + gap);
    txt(area, { x: xs[0], y, w: ws[0], h: rh, fontSize: 15, bold: true, color: C.text1, valign: "middle" });
    chip(xs[1], y, ws[1], rh, pick, "ok", { pt: 14 });
    chip(xs[2], y, ws[2], rh, drop, null, { pt: 14, dash: true });
    txt(why, { x: xs[3], y, w: ws[3], h: rh, fontSize: 13, color: C.text2, valign: "middle" });
  });
}

// ══ 1. 표지 ══
cur = pres.addSlide({ masterName: "COVER" }); curTitle = "표지";
notes.push([cur, "토스뱅크 Infrastructure Operations Engineer 지원용 포트폴리오의 외부 소개판이다. 물리 서버 한 대 위에 KVM으로 VM 7대를 띄워 작은 주문 서비스를 만들고, "
  + "프로비저닝 → 백업과 복구 검증 → 관측과 알림 → 보안 → 무중단 패치 → 복제와 자동 전환을 코드로 자동화했다. 핵심은 '구성했다'에서 멈추지 않고 일부러 고장 내서 실제로 되는지 숫자로 잰 것이다. "
  + "이 덱은 날짜순 기록(초기편 · 후기편)과 달리, 처음 보는 사람이 배경 개념부터 따라오도록 다섯 관점으로 다시 짰다. 모든 수치는 결과 파일에서 읽었고, 실습 규모(초당 5~20건, 데이터 수천 건~5GB)에서 적은 횟수로 잰 값이다."]);
txt("Infra Failure Drill", { x: M, y: 1.2, w: CW, h: 0.9, fontSize: 44, bold: true, color: C.text1 });
txt("고장 내 보며 검증한 작은 프라이빗 클라우드", { x: M, y: 2.15, w: CW, h: 0.6, fontSize: 28, bold: true, color: C.accent2 });
txt("'구성했다'에서 멈추지 않고, 장애 때 실제로 되는지를 숫자로 확인했다", { x: M, y: 2.9, w: CW, h: 0.5, fontSize: 20, color: C.text1 });
txt("물리 서버 1대 · 오픈소스만 · 전부 코드로 · 2026-12-01 ~ 12-04", { x: M, y: 3.45, w: CW, h: 0.45, fontSize: 18, color: C.text2 });
{
  const items = [["VM 7대", "웹 2 · DB 2 · 백업 · 관측 · 로드밸런서"], [`장애 시나리오 ${V.scen[0]}개`, "일부러 고장 내고 측정"],
    [`트러블슈팅 기록 ${troubleN}건`, "현상 → 원인 → 해결 → 배운 점"], ["수치 = 결과 파일", "측정한 값만 쓴다"]];
  const w = (CW - 0.25 * 3) / 4;
  items.forEach(([t, s], i) => chip(M + i * (w + 0.25), 4.5, w, 1.05, t, i === 3 ? "ok" : null, { sub: s, pt: 17, subPt: 13 }));
}
txt("토스뱅크 Infrastructure Operations Engineer 지원 포트폴리오 · 외부 소개용", { x: M, y: 6.0, w: CW, h: 0.35, fontSize: 14, color: C.accent3 });

// ══ 2. 이 자료의 흐름 ══
const SEC = { why: 3, concept: 5, design: 10, verify: 15, result: 16, trade: 20, end: 23 };
content("이 자료의 흐름: 다섯 가지 관점",
  "이 자료는 다섯 관점으로 읽는다. ① 왜 이 프로젝트를 했나(문제의식과 목표) ② 이해하려면 무엇을 알아야 하나(배경 개념 다섯 가지) ③ 왜 이런 인프라로 지었나(고른 기준, 고른 것과 버린 것, 고려한 점) "
  + "④ 정말 되나(검증 방법, 결과, 대표 사례 셋) ⑤ 무엇을 맞바꿨고 무엇이 남았나(트레이드오프, 되풀이된 패턴, 한계). 시간이 없다면 결과 한 장과 트레이드오프 장만 보면 된다.");
lead("왜 → 배경 개념 → 설계 결정 → 검증 → 맞바꾼 것");
{
  const secs = [["① 왜", `문제의식 · 목표\n${SEC.why}~${SEC.concept - 1}장`], ["② 배경 개념", `가상화 · 백업 · 알림\n복제 · 패치  ${SEC.concept}~${SEC.design - 1}장`],
    ["③ 설계 결정", `고른 기준 · 대안\n고려한 점  ${SEC.design}~${SEC.verify - 1}장`], ["④ 검증", `방법 · 결과 · 사례\n${SEC.verify}~${SEC.trade - 1}장`],
    ["⑤ 맞바꾼 것", `트레이드오프 · 한계\n${SEC.trade}~${SEC.end}장`]];
  const g = 0.35, w = (CW - g * 4) / 5;
  secs.forEach(([t, s], i) => {
    chip(M + i * (w + g), Y1 + 0.1, w, 1.55, t, i === 3 ? "ok" : null, { sub: s, pt: 19, subPt: 13 });
    if (i < 4) arrow(M + i * (w + g) + w, Y1 + 0.875, M + (i + 1) * (w + g), Y1 + 0.875);
  });
  txt("보는 사람별로", { x: M, y: 4.15, w: CW, h: 0.4, fontSize: 17, bold: true, color: C.text1 });
  const who = [["처음 보는 분", `①  →  ②  →  결과 한 장(${SEC.result}장)`], ["인프라 실무자", "③ 설계 결정  →  ④ 사례  →  ⑤"], ["3분만 있다면", `${SEC.result}장 결과  ·  ${SEC.trade}장 트레이드오프`]];
  const w2 = (CW - 0.3 * 2) / 3;
  who.forEach(([t, s], i) => chip(M + i * (w2 + 0.3), 4.65, w2, 1.1, t, null, { sub: s, pt: 16, subPt: 14 }));
}

// ══ 3. ① 왜: 있다 ≠ 된다 ══
mark("why");
content("① 왜: '있다'와 '된다'는 다른 사실이다",
  "백업 작업이 성공으로 끝나도 복원될지는 모른다. 알림 규칙을 적어 두어도 장애 때 울릴지는 모른다. 패치 절차가 있어도 서비스가 안 끊길지는 모른다. "
  + "설치가 끝난 화면은 '있다'까지만 보여 주고, '된다'는 실제로 해 봐야 안다. 그래서 주장마다 그것을 깨는 실험을 만들었다. 오른쪽 열은 실제로 해 보고 나온 결과다. "
  + "되는 것도 확인했지만, 해 보기 전에는 몰랐던 틈(백업이 멈춘 채 '성공'으로 남는 것, 장애 하나에 통지가 여러 통 가는 것)도 함께 나왔다.");
lead("설치가 끝난 화면은 '있다'까지만 보여 준다. '된다'는 고장 내 봐야 안다");
{
  const rows = [
    ["백업 작업 '성공'", "매일 격리 VM에\n실제로 되살려 봄", `되살아남 ${V.restoreN} / ${V.restoreN}`, "대신: 저장소가 끊기면 백업이 멈춘 채\n'성공'으로 남는 틈 발견"],
    ["알림 규칙을 적어 둠", "장애를\n일부러 냄", "기대한 알림 모두 도착", `대신: DB 장애 한 번에 통지 여러 통\n→ 통지 ${notifyBefore} → ${notifyAfter}건으로 줄임`],
    ["패치 절차가 있음", "부하를 건 채\n실제 보안 패치", `실패 0 / ${n0(patchR.requests_total)}건`, `비교: 비우지 않고 재부팅하면\n${patchN.requests_failed} / ${n0(patchN.requests_total)}건 실패`],
  ];
  txt("있다", { x: M, y: Y1, w: 3.0, h: 0.34, fontSize: 15, bold: true, color: C.accent3 });
  txt("해 본다", { x: M + 3.5, y: Y1, w: 2.4, h: 0.34, fontSize: 15, bold: true, color: C.accent3 });
  txt("된다?", { x: M + 6.4, y: Y1, w: CW - 6.4, h: 0.34, fontSize: 15, bold: true, color: C.accent2 });
  rows.forEach(([a, b, c, d], i) => {
    const y = Y1 + 0.45 + i * 1.45, h = 1.2;
    chip(M, y, 3.0, h, a, null, { dash: true, pt: 17 });
    arrow(M + 3.0, y + h / 2, M + 3.5, y + h / 2);
    chip(M + 3.5, y, 2.4, h, b, null, { pt: 15 });
    arrow(M + 5.9, y + h / 2, M + 6.4, y + h / 2);
    chip(M + 6.4, y, 2.6, h, c, "ok", { pt: 16 });
    txt(d, { x: M + 9.2, y, w: CW - 9.2, h, fontSize: 13, color: C.accent1, valign: "middle" });
  });
}

// ══ 4. ① 목표 · 제약 · 원칙 ══
content("① 목표와 제약: 공고의 일을 작게, 직접",
  "토스뱅크 Infrastructure Operations Engineer 공고의 일은 셋으로 묶인다. 안정적 운영과 데이터 보호 · 복구, 반복 운영의 개선(자동화), 오픈소스 프라이빗 클라우드로의 전환이다. "
  + "셋 모두 '구성할 줄 아는가'가 아니라 '구성한 것이 장애 때 실제로 동작하는가'를 묻는다고 읽었다. 제약은 물리 서버 한 대(6코어, 31GB)와 약 2주의 기간이다. "
  + "그래서 원칙을 셋 세웠다. 전부 코드로 만든다(make up 한 줄, 다시 실행해도 바뀌는 것 없음). 주장마다 그것을 깨는 실험을 둔다. 잰 것만 쓰고, 확인하지 않은 것은 한계로 적는다.");
lead("규모는 작게, 대신 '장애 때 된다'를 끝까지 확인한다");
{
  const cw = (CW - 0.5 * 2) / 3;
  const col = (i, head, color, items, kind) => {
    const x = M + i * (cw + 0.5);
    txt(head, { x, y: Y1, w: cw, h: 0.38, fontSize: 17, bold: true, color });
    items.forEach(([t, s], j) => chip(x, Y1 + 0.5 + j * 1.25, cw, 1.1, t, kind, { sub: s, pt: 16, subPt: 13 }));
  };
  col(0, "공고가 요구하는 일", C.text1, [["안정 운영 · 데이터 보호", "백업 · 복구와 복구 테스트"], ["반복 운영의 개선", "자동화 · 알림 · 재발 방지"], ["프라이빗 클라우드", "오픈소스 가상화 · 저장소"]], null);
  col(1, "주어진 제약", C.accent1, [["물리 서버 1대", "i5 6코어 · RAM 31GB"], ["기간 약 2주", "12/1 시작 · 마감 2026-12-14"], ["실습 규모", "초당 5~20건 · 데이터 최대 5GB"]], "ng");
  col(2, "그래서 세운 원칙", C.accent2, [["전부 코드로", `make up 한 줄 · ${V.makeUp}`], ["일부러 고장 낸다", "주장마다 깨는 실험"], ["잰 것만 쓴다", "모르는 것은 한계로"]], "ok");
}

// ══ 5. ② 개념: 가상화와 코드로 만드는 인프라 ══
mark("concept");
content("② 배경 개념 1: 가상화와 '코드로 만드는 인프라'",
  "가상화: 물리 서버 한 대를 여러 대의 가상 서버(VM)로 나눠 쓰는 기술이다. 리눅스에 내장된 KVM을 쓰고 libvirt로 관리한다. 클라우드의 서버 한 대도 결국 이런 VM이다. "
  + "코드로 만드는 인프라(IaC, Infrastructure as Code): 서버를 손으로 설치하지 않고 코드로 적어 만든다. Terraform은 '무엇을 만들지'(VM, 네트워크, 디스크)를, Ansible은 '그 안을 어떻게 채울지'(패키지, 설정 파일, 서비스)를 적는다. "
  + `이것이 이 프로젝트의 바닥인 이유: 장애 실험은 서버를 망가뜨린다. 지웠다가 make up 한 줄로 같은 모습으로 다시 만들 수 있어야 마음 놓고 망가뜨릴 수 있다. 빈 상태에서 다시 만드는 데 ${V.makeUp}이 걸렸다(12/2, 1회).`);
lead("지웠다 다시 만들 수 있어야, 마음 놓고 고장 낼 수 있다");
{
  const lw = 6.3;
  txt("VM 7대 (가상 서버)", { x: M, y: Y1, w: lw, h: 0.34, fontSize: 15, bold: true, color: C.text1 });
  const vms = ["웹1", "웹2", "DB1", "DB2", "백업", "관측", "LB"], vw = (lw - 0.1 * 6) / 7;
  vms.forEach((v, i) => node(M + i * (vw + 0.1), Y1 + 0.45, vw, 1.0, v, null, { titlePt: 14 }));
  chip(M, Y1 + 1.65, lw, 0.75, "KVM + libvirt", null, { sub: "리눅스에 내장된 가상화 · VM을 띄우고 관리", pt: 15, subPt: 13 });
  chip(M, Y1 + 2.6, lw, 0.75, "물리 서버 1대", null, { sub: "i5 6코어 · RAM 31GB · NVMe", pt: 15, subPt: 13 });
  const x = M + lw + 0.7, w = CW - lw - 0.7;
  chip(x, Y1, w, 1.0, "Terraform", null, { sub: "무엇을 만들지: VM · 네트워크 · 디스크", pt: 17, subPt: 14 });
  arrow(x + w / 2, Y1 + 1.0, x + w / 2, Y1 + 1.35);
  chip(x, Y1 + 1.35, w, 1.0, "Ansible", null, { sub: "안을 어떻게 채울지: 패키지 · 설정 · 서비스", pt: 17, subPt: 14 });
  arrow(x + w / 2, Y1 + 2.35, x + w / 2, Y1 + 2.7);
  chip(x, Y1 + 2.7, w, 0.95, `make up 한 줄 → ${V.makeUp}`, "ok", { sub: "make down으로 지우고 다시 만들 수 있다", pt: 17, subPt: 13 });
  terms([["VM", "물리 서버를 나눠 만든 가상 서버"], ["IaC", "인프라를 코드로 적어 만드는 방식"], ["멱등성", "다시 적용해도 바뀌는 것이 없음(make check로 확인)"]]);
}

// ══ 6. ② 개념: 백업과 복구 ══
content("② 배경 개념 2: 백업과 복구는 '전체 + 변경 일지'",
  "DB 백업은 두 가지로 쌓는다. 전체 백업(DB 통째의 사진, 9단계부터 주 1회 + 매일 변경분)과 WAL(Write-Ahead Log, 선행 기록 로그)이다. WAL은 DB가 바꾼 내용을 순서대로 적은 '변경 일지'로, 10초마다 백업 저장소로 보낸다. "
  + "복구는 전체 백업을 풀고 WAL을 원하는 시점까지 다시 적용하는 것이다. 그래서 '실수로 지우기 직전'처럼 원하는 시점으로도 되돌릴 수 있다(시점 복구, PITR). "
  + "장애 때는 두 숫자로 말한다. RPO(Recovery Point Objective)는 잃는 데이터의 양으로, 마지막으로 보낸 WAL부터 장애까지다. RTO(Recovery Time Objective)는 멈춘 시간으로, 장애부터 다시 쓸 수 있을 때까지다. "
  + "이 프로젝트는 손실을 '접수됐다고 답했는데 복구 뒤 없는 주문'으로 센다. 사용자에게 한 약속만 세는 것이다.");
lead("장애는 두 숫자로 말한다: 얼마나 잃나(RPO), 얼마나 멈추나(RTO)");
{
  const y = Y1 + 0.75, h = 0.8;
  txt("WAL = 변경 일지 · 10초마다 저장소로", { x: M + 2.25, y: Y1 + 0.2, w: 5.0, h: 0.34, fontSize: 14, color: C.accent3 });
  chip(M, y, 2.0, h, "전체 백업", null, { pt: 16 });
  for (let i = 0; i < 7; i++) node(M + 2.25 + i * 0.7, y, 0.6, h, "WAL", null, { titlePt: 13 });
  const xg = M + 2.25 + 7 * 0.7 + 0.05;               // 아직 보내지 못한 변경
  chip(xg, y, 1.75, h, "아직 안 보냄", "ng", { dash: true, pt: 14 });
  const xf = xg + 1.8;
  vline(xf, y - 0.35, y + h + 1.1);
  txt("장애", { x: xf - 0.5, y: y - 0.7, w: 1.0, h: 0.32, fontSize: 15, bold: true, color: C.accent1, align: "center" });
  chip(xf + 0.1, y, 1.6, h, "멈춤", null, { pt: 14, dash: true });
  chip(xf + 1.8, y, W - M - (xf + 1.8), h, "다시 씀", "ok", { pt: 15 });
  const yb = y + h + 0.2;
  box(xg, yb, xf - xg, 0.5, C.accent5, { line: THEME.colors.accent1 });
  txt("RPO 잃는 양", { x: xg, y: yb, w: xf - xg, h: 0.5, fontSize: 14, bold: true, align: "center", valign: "middle", color: C.text1 });
  box(xf, yb, 1.7, 0.5, C.background2, { line: THEME.colors.dk2 });
  txt("RTO 멈춘 시간", { x: xf, y: yb, w: 1.7, h: 0.5, fontSize: 14, bold: true, align: "center", valign: "middle", color: C.text1 });
  txt("마지막 보관 → 장애", { x: xg - 0.3, y: yb + 0.55, w: 2.4, h: 0.3, fontSize: 12, align: "center", color: C.accent3 });
  txt("장애 → 다시 씀", { x: xf, y: yb + 0.55, w: 1.9, h: 0.3, fontSize: 12, align: "center", color: C.accent3 });
  chip(M, 4.85, CW, 0.95, "복구 = 전체 백업을 풀고  +  WAL을 원하는 시점까지 다시 적용", "ok", { sub: "그래서 '실수로 지우기 직전'으로도 되돌릴 수 있다 (시점 복구)", pt: 17, subPt: 14 });
  terms([["WAL", "Write-Ahead Log, DB의 변경 일지"], ["RPO", "Recovery Point Objective, 잃는 데이터"], ["RTO", "Recovery Time Objective, 멈춘 시간"], ["PITR", "시점 복구"]]);
}

// ══ 7. ② 개념: 관측과 알림 ══
content("② 배경 개념 3: 관측과 알림 — 원인과 증상",
  "관측: 각 서버가 지표(시간에 따라 변하는 숫자: CPU, 쌓인 WAL 수, 마지막 백업 시각 등), 로그(글), 감사 기록(누가 무엇을 바꿨나)을 내고, 관측 서버가 모아 저장한다. "
  + "규칙 엔진(vmalert)이 15초마다 규칙으로 판정해 알림을 만들고, Alertmanager가 묶고 걸러서 사람에게 보낸다(이 프로젝트는 파일에 적는다. 그래야 통지 건수를 셀 수 있다). "
  + "원인 알림과 증상 알림: DB 서버가 죽으면 'DB가 죽었다'(원인)와 함께 '서비스 점검 실패', '수집 대상 끊김' 같은 증상 알림이 한꺼번에 울린다. 당직자에게는 같은 장애로 여러 통이 간다. "
  + `원인 알림이 울리는 동안 증상 통지를 막는 억제 규칙을 넣어, 같은 시나리오 6개(장애 5종 + 짧은 재시작)에서 발생 통지를 ${notifyBefore}건에서 ${notifyAfter}건으로 줄였다. 원인 알림은 하나도 빠지지 않았다(누락 ${causeMissed}). 증상 알림을 지우지 않은 이유: 웹 서버 한 대만 죽는 것처럼 원인 알림 없이 증상만 나는 장애가 있다.`);
lead("장애 하나에 통지 하나. 대신 원인 알림은 하나도 놓치지 않는다");
{
  const flow = [["각 서버", "지표 · 로그 · 감사 기록"], ["VictoriaMetrics\nOpenSearch", "모아서 저장"], ["vmalert", "15초마다 규칙 판정"], ["Alertmanager", "묶고 · 거르고 · 보냄"], ["통지", "이 프로젝트는 파일"]];
  const g = 0.4, w = (CW - g * 4) / 5;
  flow.forEach(([t, s], i) => {
    chip(M + i * (w + g), Y1, w, 1.15, t, null, { sub: s, pt: 14, subPt: 13 });
    if (i < 4) arrow(M + i * (w + g) + w, Y1 + 0.575, M + (i + 1) * (w + g), Y1 + 0.575);
  });
  txt("예: DB 서버가 죽으면", { x: M, y: 3.45, w: CW, h: 0.36, fontSize: 16, bold: true, color: C.text1 });
  const y = 3.9, h = 1.85;
  chip(M, y, 3.3, h, "원인 알림 1건", "ng", { sub: "PostgresDown\n'DB가 죽었다'", pt: 17, subPt: 14 });
  arrow(M + 3.3, y + h / 2, M + 4.7, y + h / 2, "억제");
  chip(M + 4.7, y, 3.5, h, "증상 알림 여러 건", null, { sub: "서비스 점검 실패\n수집 대상 끊김 …\n→ 원인이 울리는 동안 통지 안 함", dash: true, pt: 16, subPt: 13 });
  arrow(M + 8.2, y + h / 2, M + 8.7, y + h / 2);
  chip(M + 8.7, y, CW - 8.7, h, `통지 ${notifyBefore} → ${notifyAfter}건`, "ok", { sub: `같은 시나리오 6개의 합계\n원인 알림 누락 ${causeMissed}`, pt: 20, subPt: 14 });
  terms([["지표", "시간에 따라 변하는 숫자"], ["원인 알림", "고장 난 곳을 가리키는 알림"], ["증상 알림", "그 때문에 나타난 현상의 알림"], ["억제", "원인이 울리는 동안 증상 통지를 막음"]]);
}

// ══ 8. ② 개념: 복제와 자동 전환 ══
content("② 배경 개념 4: 복제와 자동 전환",
  "복제: DB를 두 대 두고, 쓰기를 받는 주 서버가 변경 일지(WAL)를 대기 서버로 계속 흘려보내 사본을 유지한다. 주 서버가 죽으면 대기 서버가 승격해 새 주 서버가 된다. "
  + "비동기 vs 동기는 '언제 접수됐다고 답하나'의 차이다. 비동기는 주 서버에 적자마자 답한다. 빠르지만 주 서버가 고립되면 대기 서버로 아직 안 간 주문을 잃는다. 동기는 대기 서버도 받았다고 해야 답한다. 안 잃지만 한 건마다 느려지고, 대기 서버에 문제가 생기면 쓰기가 멈출 수 있다. "
  + "자동 전환: 두 서버가 '지금 누가 주 서버인가'를 따로 판단하면 둘 다 주 서버가 되는 사고(split-brain)가 난다. 그래서 etcd 3대를 공용 장부로 두고, 주 서버가 '내가 주 서버' 임대를 10초마다 연장한다. "
  + "30초(TTL) 안에 연장이 없으면 대기 서버가 가져가 승격하고, 연장하지 못한 옛 주 서버는 스스로 쓰기를 멈춘다. 각 DB 옆에서 이 일을 하는 관리자가 Patroni다.");
lead("복제는 '언제 접수됐다고 답하나'로 갈리고, 그 선택이 손실과 멈춤을 맞바꾼다");
{
  const lw = 6.6;
  node(M, Y1, 2.3, 0.95, "주 서버", "쓰기를 받음", {});
  node(M + lw - 2.3, Y1, 2.3, 0.95, "대기 서버", "사본을 이어받음", {});
  arrow(M + 2.3, Y1 + 0.475, M + lw - 2.3, Y1 + 0.475, "WAL을 흘려보냄");
  const rows = [["비동기", "주 서버에 적으면 바로 '접수됨'", "빠름 · 주 서버가 고립되면 최근 주문을 잃을 수 있음", "ng"],
    ["동기", "대기 서버도 받아야 '접수됨'", "안 잃음 · 느려지고, 대기 서버 문제 때 쓰기가 멈출 수 있음", "ok"]];
  rows.forEach(([a, b, c, k], i) => {
    const y = Y1 + 1.25 + i * 1.3;
    chip(M, y, 1.4, 1.15, a, null, { pt: 17 });
    chip(M + 1.55, y, lw - 1.55, 1.15, b, k, { sub: c, pt: 15, subPt: 13 });
  });
  const x = M + lw + 0.5, w = CW - lw - 0.5;
  zone(x, Y1, w, 3.75, "자동 전환 (Patroni + etcd)");
  const steps = [["etcd 3대 = 공용 장부", null], ["주 서버가 임대를 10초마다 연장", null], ["30초(TTL) 안에 연장이 없으면", null], ["대기 서버가 승격 → 새 주 서버", "ok"]];
  steps.forEach(([t, k], i) => {
    const y = Y1 + 0.45 + i * 0.82;
    chip(x + 0.25, y, w - 0.5, 0.62, t, k, { pt: 14 });
    if (i < 3) arrow(x + w / 2, y + 0.62, x + w / 2, y + 0.82);
  });
  terms([["승격", "대기 서버가 주 서버가 되는 것"], ["임대 · TTL", "'내가 주 서버'라는 기한 있는 기록과 그 기한"], ["split-brain", "쓰기를 받는 DB가 둘이 되어 데이터가 갈라짐"]]);
}

// ══ 9. ② 개념: 무중단 패치 ══
content("② 배경 개념 5: 무중단 패치 — 미리 비우고 한 대씩",
  "로드밸런서(HAProxy)는 들어온 요청을 웹 서버 두 대에 나눠 보내고, 2초마다 상태 점검(/healthz)으로 죽은 서버를 뺀다. 보안 패치는 재부팅이 필요할 때가 있다. "
  + "그냥 재부팅하면 상태 점검이 '죽었다'고 알아채기까지(두 번 실패 확인, 최대 4초) 그 서버로 간 요청과 처리 중이던 요청이 실패한다. 상태 점검은 서버가 죽은 뒤에야 알기 때문이다. "
  + "그래서 패치 전에 로드밸런서에서 먼저 빼고(비우기, drain), 처리 중인 요청이 끝나길 기다린 뒤 패치하고, 확인하고 다시 넣는다. 두 대뿐이라 한 번에 한 대씩만 한다. "
  + `결과: 실제 보안 패치를 이렇게 올렸을 때 요청 ${n0(patchR.requests_total)}건 중 실패 0건, 비우지 않고 재부팅한 재현 실행에서는 ${n0(patchN.requests_total)}건 중 ${patchN.requests_failed}건 실패(12/2, 같은 부하 도구).`);
lead("상태 점검은 서버가 죽은 뒤에야 안다. 그래서 먼저 뺀다");
{
  node(M, Y1 + 0.45, 2.2, 1.0, "로드밸런서", "HAProxy", {});
  node(M + 3.3, Y1, 2.5, 0.8, "웹 서버 1", "패치 중 · 비움", { dash: true });
  node(M + 3.3, Y1 + 1.1, 2.5, 0.8, "웹 서버 2", "요청을 모두 받음", {});
  arrow(M + 2.2, Y1 + 0.95, M + 3.3, Y1 + 0.4, null, { color: THEME.colors.accent4 });
  arrow(M + 2.2, Y1 + 0.95, M + 3.3, Y1 + 1.5);
  const cw = (5.8 - 0.3) / 2;
  chip(M, 4.2, cw, 1.55, "미리 비우고 한 대씩", "ok", { sub: `실패 0 / ${n0(patchR.requests_total)}건\n실제 보안 패치`, pt: 15, subPt: 14 });
  chip(M + cw + 0.3, 4.2, cw, 1.55, "그냥 재부팅", "ng", { sub: `실패 ${patchN.requests_failed} / ${n0(patchN.requests_total)}건\n점검이 알아채기까지 최대 4초`, pt: 15, subPt: 13 });
  const x = M + 6.4, w = CW - 6.4;
  const steps = ["① 웹 서버 1을 로드밸런서에서 뺀다 (비우기)", "② 처리 중인 요청이 끝나길 기다린다", "③ 패치하고 재부팅한다", "④ 상태를 확인하고 다시 넣는다", "⑤ 웹 서버 2 차례"];
  steps.forEach((s, i) => {
    const y = Y1 + i * 0.76;
    chip(x, y, w, 0.6, s, i === 4 ? null : null, { pt: 15 });
    if (i < 4) arrow(x + w / 2, y + 0.6, x + w / 2, y + 0.76);
  });
  terms([["로드밸런서", "요청을 여러 서버에 나눠 보내는 장치"], ["상태 점검", "서버가 살아 있는지 주기적으로 묻기"], ["비우기(drain)", "새 요청을 안 보내고 진행 중인 것만 끝내기"]]);
}

// ══ 10. ③ 고른 기준 ══
mark("design");
content("③ 왜 이렇게 지었나: 고른 기준 세 가지",
  "기술을 고를 때 기준은 셋이었다. 첫째, 공고가 말하는 '오픈소스 프라이빗 클라우드'에서 실제로 쓰이는 구성 요소일 것(KVM, Ceph, PostgreSQL, HAProxy 등). "
  + "둘째, 물리 서버 한 대(6코어, 31GB)에 VM 7대로 들어갈 것. 그래서 무거운 것(중첩 가상화, 수집기 분리)은 버렸다. 셋째, 고장 내고 다시 만들기 쉬울 것. 장애 실험이 목적이라 코드 한 줄로 지우고 다시 만들 수 있어야 한다. "
  + "그리고 '무엇을 지켜야 하나'를 먼저 정했다. VM은 코드로 다시 만들면 되므로 VM 디스크는 백업하지 않는다. 다시 만들 수 없는 것은 주문 DB의 데이터뿐이다. 그래서 백업 · 복구 · 복제의 노력을 모두 DB에 모았다.");
lead("공고의 구성 요소 · 한 대에 들어감 · 다시 만들기 쉬움");
{
  const g = 0.4, w = (CW - g * 2) / 3;
  [["① 공고가 말하는 구성 요소", "오픈소스 프라이빗 클라우드에서\n실제로 쓰이는 것"], ["② 서버 한 대에 들어갈 것", "6코어 · 31GB에 VM 7대\n무거운 구성은 버림"], ["③ 다시 만들기 쉬울 것", "코드 한 줄로 지우고 다시 만듦\n고장 실험의 전제"]]
    .forEach(([t, s], i) => chip(M + i * (w + g), Y1, w, 1.9, t, null, { sub: s, pt: 18, subPt: 15 }));
  arrow(W / 2, Y1 + 1.9, W / 2, Y1 + 2.4);
  chip(M, Y1 + 2.4, CW, 1.4, "그래서: 지킬 것은 DB 데이터뿐", "ok", { sub: "VM은 코드로 다시 만들면 된다 → VM 디스크는 백업하지 않고\n백업 · 복구 · 복제의 노력을 주문 DB에 모았다", pt: 20, subPt: 15 });
}

// ══ 11. ③ 전체 구조 ══
content("③ 전체 구조: VM 7대와 네트워크 2개",
  "사용자의 요청은 로드밸런서(ti-lb-1, HAProxy :80)로 들어와 웹 서버 두 대(Nginx + 주문 API)로 나뉜다. 앱은 DB에 직접 붙지 않고 같은 로드밸런서의 DB 입구(:5432)로 붙으며, HAProxy가 1초마다 두 DB의 Patroni에 물어 그때의 주 서버로만 보낸다. "
  + "주 서버는 WAL을 대기 서버로 흘려보내고, 백업 저장소(ti-backup-1, Ceph의 S3 호환 저장소)에도 보관한다. etcd는 DB 두 대와 관측 서버에 한 대씩, 모두 3대다(과반이 살아 있어야 판단하므로 홀수). "
  + "관측 서버(ti-obs-1)는 지표 · 로그를 모으고 알림을 판정한다. 복구 검증용 VM은 외부 통신이 막힌 별도 격리망(ti-restore)에 검증할 때만 만들고 지운다. 복원한 DB가 운영 대역에 접속하는 사고를 구조로 막기 위해서다.");
lead("호스트 1대 · VM 7대 · 서비스망과 격리된 복구 검증망");
{
  zone(M + 1.7, Y1 - 0.2, CW - 1.7, 3.45, "서비스망 ti-svc (192.168.80.0/24)");
  chip(M, Y1 + 0.55, 1.4, 0.8, "사용자", null, { pt: 15 });
  node(M + 2.0, Y1 + 0.35, 2.3, 1.2, "ti-lb-1", "HAProxy\n:80 · DB 입구 :5432", { titlePt: 14, subPt: 12 });
  arrow(M + 1.4, Y1 + 0.95, M + 2.0, Y1 + 0.95);
  node(M + 4.9, Y1 + 0.2, 2.1, 0.75, "ti-web-1", "Nginx + 앱", { titlePt: 14, subPt: 12 });
  node(M + 4.9, Y1 + 1.1, 2.1, 0.75, "ti-web-2", "Nginx + 앱", { titlePt: 14, subPt: 12 });
  arrow(M + 4.3, Y1 + 0.75, M + 4.9, Y1 + 0.575); arrow(M + 4.3, Y1 + 1.15, M + 4.9, Y1 + 1.475);
  node(M + 7.6, Y1 + 0.2, 2.2, 0.75, "ti-db-1 (주)", "PostgreSQL · Patroni", { titlePt: 14, subPt: 12, fill: C.accent6, line: THEME.colors.accent2 });
  node(M + 7.6, Y1 + 1.1, 2.2, 0.75, "ti-db-2 (대기)", "PostgreSQL · Patroni", { titlePt: 14, subPt: 12 });
  arrow(M + 7.0, Y1 + 0.575, M + 7.6, Y1 + 0.575);
  arrow(M + 8.7, Y1 + 0.95, M + 8.7, Y1 + 1.1);
  node(M + 10.3, Y1 + 0.2, CW - 10.45, 1.65, "ti-backup-1", "Ceph S3\n백업 저장소", { titlePt: 14, subPt: 12 });
  arrow(M + 9.8, Y1 + 0.575, M + 10.3, Y1 + 0.575);
  node(M + 4.9, Y1 + 2.15, 4.9, 0.85, "ti-obs-1", "지표 · 로그 · 알림 · etcd 3대 중 1대", { titlePt: 14, subPt: 12 });
  txt("웹 → DB는 DB 입구(:5432)를 거쳐 주 서버로", { x: M + 1.9, y: Y1 + 2.25, w: 2.9, h: 0.6, fontSize: 12, color: C.accent3 });
  zone(M + 4.9, Y1 + 3.5, CW - 4.9, 1.2, "격리망 ti-restore (외부 통신 불가)", { dash: true });
  node(M + 5.2, Y1 + 3.9, 3.6, 0.65, "복원 VM", "검증 때만 만들고 지움", { titlePt: 14, subPt: 12, dash: true });
  txt("매일 최신 백업을\n여기에 되살려 검증", { x: M + 9.1, y: Y1 + 3.88, w: CW - 9.3, h: 0.7, fontSize: 13, color: C.accent3 });
  txt("Terraform이 만들고\nAnsible이 구성", { x: M, y: Y1 + 3.88, w: 3.5, h: 0.7, fontSize: 14, bold: true, color: C.text2 });
}

// ══ 12~13. ③ 고른 것과 버린 것 ══
content("③ 고른 것과 버린 것 1: 만들기 · 지키기",
  "가상화: 호스트에 이미 있는 KVM + libvirt를 썼다. Proxmox는 이 서버 위에 또 가상화(중첩)해야 해서 6코어/31GB에서 서비스 VM에 쓸 자원이 모자랐다. "
  + "만들기: Terraform(VM · 네트워크 · 디스크)과 Ansible(안의 구성). Terraform이 Ansible 인벤토리를 만들어 사람이 옮겨 적다 틀리는 일을 없앴고, 고정 IP라 지웠다 만들어도 주소가 같다. "
  + "백업 저장소: 처음 계획한 MinIO는 커뮤니티판의 공식 배포가 중단(410 Gone)되고 보안 업데이트도 끊겨 있었다(트러블슈팅 002). 모든 백업이 모이는 곳이라 보안 업데이트 중단이 더 큰 문제였다. 백업 도구와 저장소를 S3 API로만 이어 두었기 때문에 저장소만 Ceph RGW로 바꿨다. "
  + "DB 백업: WAL-G로 전체 백업과 WAL을 보내 초 단위 시점 복구를 한다. VM 이미지는 다시 만들 수 있으므로 백업하지 않는다. "
  + "복구 검증: 운영 DB 서버에 임시로 복원하면 이전 실행의 흔적이 남고 운영을 건드릴 길이 생긴다. 그래서 매번 새 격리 VM을 만든다.");
lead("택하지 않은 것에도 이유가 있다 (근거: 단계 문서의 '결정과 근거')");
choices([
  ["가상화", "KVM + libvirt", "Proxmox (중첩 가상화)", "한 대 위에 또 가상화하면 서비스 VM에 쓸 자원이 모자람"],
  ["만들기 · 구성", "Terraform + Ansible", "손으로 설치", "지우고 다시 만들어도 같은 모습 · 고장 실험의 전제"],
  ["백업 저장소", "Ceph RGW (S3 호환)", "MinIO", "커뮤니티판 배포 · 보안 업데이트 중단 (트러블슈팅 002)"],
  ["DB 백업", "WAL-G (시점 복구)", "VM 디스크 통째 백업", "다시 만들 수 없는 건 DB뿐 · 초 단위 시점으로 되돌림"],
  ["복구 검증", "매번 새 격리 VM", "운영 DB 서버에 임시 복원", "이전 흔적이 없어야 의미 있고, 운영을 건드릴 길이 없어야 함"],
]);

content("③ 고른 것과 버린 것 2: 보기 · 바꾸기 · 넘기기",
  "지표: VictoriaMetrics 한 프로세스가 수집과 저장을 함께 한다. VM 몇 대 규모에서 수집기를 따로 둘 이유가 없고, 설정과 질의 형식은 Prometheus와 같다. "
  + "알림 수신: 메일 · 메신저 대신 파일에 적는다. 외부로 보내지 않는 환경에서 '사람에게 갔을 통지가 몇 건인가'를 세야 알림 개선 전후를 비교할 수 있다(대가: 사람이 알아채는 시간은 재지 못함). "
  + "하드닝: CIS 벤치마크 중 무엇을 막는지 설명할 수 있는 항목만 골랐다(전체 자동 적용은 설명 못 하는 변경이 섞인다). "
  + "드리프트 점검: 원하는 상태가 이미 Ansible 코드에 있으므로 같은 코드를 점검 모드로 돌린다. 별도 도구(AIDE)를 두면 기준이 둘이 되어 어긋난다. 대가는 코드에 없는 것(새로 추가된 방화벽 규칙)을 못 본다는 것이고, 실제로 그 1건을 놓쳤다. "
  + "무중단 패치: Nginx 오픈소스판에는 실행 중에 서버를 빼고 넣는 기능이 없어 HAProxy를 썼다. "
  + "DB 자동 전환: Patroni + etcd는 임대로 split-brain을 막는 장치가 내장돼 있다. repmgr는 그 장치를 직접 만들어야 하고, 수동 승격으로는 자동 전환에 걸리는 시간(TTL)을 잴 수 없다.");
lead("규모에 맞게 가볍게, 대신 대가는 적어 둔다");
choices([
  ["지표 수집", "VictoriaMetrics 단일", "Prometheus + vmagent", "VM 몇 대 규모 · 프로세스 하나로 충분, 형식은 같음"],
  ["알림 수신", "파일에 기록", "메일 · 메신저", "통지 건수를 세야 개선 전후를 비교할 수 있음"],
  ["하드닝", "CIS 중 설명되는 것만", "CIS 전체 자동 적용", "무엇을 막는지 설명 못 하는 항목은 넣지 않음"],
  ["드리프트 점검", "Ansible 점검 모드", "별도 도구 (AIDE)", "기준을 코드 하나로 · 대가: 코드에 없는 것은 못 봄"],
  ["무중단 패치", "HAProxy", "Nginx 오픈소스판", "실행 중에 서버를 빼고 넣는 기능이 필요"],
  ["DB 자동 전환", "Patroni + etcd", "repmgr · 수동 승격", "split-brain 방지(임대)가 내장 · 전환 시간을 잴 수 있음"],
]);

// ══ 14. ③ 고려한 점 ══
content("③ 고려한 점: 고장 내도 안전하게, 실패가 숨지 않게",
  "장애를 일부러 내는 프로젝트라, 고장이 운영으로 번지지 않는 장치부터 깔았다. 복원은 매번 외부 통신이 막힌 격리 VM에서 하고, 검증 스크립트는 읽기 전용 저장소 계정을 써서 스크립트가 틀려도 백업을 지우지 못한다. DB 데이터 디스크를 분리해 OS는 두고 데이터만 망가뜨리는 실험을 할 수 있게 했다. "
  + "실패가 숨지 않게: 백업은 성공과 실패를 모두 결과 파일로 남기고, 제한 시간을 걸어 끝나지 않는 작업도 실패로 기록한다(트러블슈팅 006). 오래된 백업은 성공한 날에만 지운다. 검증기를 일부러 속여(행 하나를 훼손) 실패를 잡는지도 시험했다. "
  + "새어도 피해가 좁게: 백업은 보내기 전에 VM 안에서 암호화한다. 저장소 계정과 버킷을 용도별로 나눠 한 서버의 키가 새도 다른 백업에 닿지 못한다. 비밀번호와 키는 레포 밖(ansible/.secrets/)에 둔다.");
lead("고장을 내는 프로젝트라, 고장이 번지지 않는 장치부터 깔았다");
{
  const g = 0.4, w = (CW - g * 2) / 3;
  const cols = [
    ["운영을 건드리지 않게", [["복원은 매번 새 격리 VM", "외부 통신이 막힌 별도 망"], ["검증은 읽기 전용 계정", "스크립트가 틀려도 백업을 못 지움"], ["데이터 디스크 분리", "데이터만 망가뜨리는 실험이 가능"]]],
    ["실패가 숨지 않게", [["성공 · 실패 모두 결과 파일", "'N시간째 성공 없음'을 감지"], ["백업에 제한 시간", "끝나지 않으면 실패로 기록 (006)"], ["검증기를 일부러 속여 봄", "실패를 못 잡는 검증은 없는 것과 같음"]]],
    ["새어도 피해가 좁게", [["보내기 전 VM에서 암호화", "저장소가 새도 내용은 못 읽음"], ["계정 · 버킷을 용도별로", "한 키가 새도 다른 백업엔 못 닿음"], ["비밀값은 레포 밖", "레포가 공개돼도 새지 않음"]]],
  ];
  cols.forEach(([head, items], i) => {
    const x = M + i * (w + g);
    txt(head, { x, y: Y1, w, h: 0.38, fontSize: 17, bold: true, color: C.accent2 });
    items.forEach(([t, s], j) => chip(x, Y1 + 0.5 + j * 1.4, w, 1.2, t, null, { sub: s, pt: 16, subPt: 13 }));
  });
}

// ══ 15. ④ 검증 방법 ══
mark("verify");
content("④ 정말 되나: 검증하는 방법",
  "주장마다 그것을 깨는 실험을 만든다. 예를 들어 '백업으로 복구된다'는 주장은 부하를 건 채 DB 데이터 디스크를 지우는 실험으로 확인한다. 결과는 사람이 읽은 값이 아니라 스크립트가 남긴 결과 파일(docs/reports/)로 남긴다. "
  + "문제가 나오면 원인을 찾아 고치고, 같은 실험을 다시 돌려 고친 효과를 잰다. 고친 과정은 트러블슈팅 기록(현상 → 확인한 것 → 원인 → 해결 → 배운 점)으로 남겼다. "
  + `시나리오는 운영 중에 실제로 일어날 법한 일 ${V.scen[0]}개(${V.scenKinds})다. ${V.scen[1]}개에서 문제가 드러나 고쳤고, ${V.scen[2]}개는 설계대로 동작했으며, ${V.scen[3]}개(코드에 없는 방화벽 규칙)는 구조적 한계로 남겼다. 실험의 목적이 문제 찾기라서 문제가 많이 나온 것은 실험이 제 몫을 했다는 뜻이다.`);
lead("주장마다 그것을 깨는 실험을 두고, 결과는 파일로 남긴다");
{
  const loop = [["주장", "예: 백업으로\n복구된다"], ["깨는 실험", "부하를 건 채\n디스크를 지움"], ["측정", "스크립트가\n결과 파일에 기록"], ["고침", "원인을 찾아 수정\n트러블슈팅 기록"], ["다시 측정", "같은 실험으로\n효과 확인"]];
  const g = 0.4, w = (CW - g * 4) / 5;
  loop.forEach(([t, s], i) => {
    chip(M + i * (w + g), Y1, w, 1.4, t, i === 4 ? "ok" : null, { sub: s, pt: 18, subPt: 14 });
    if (i < 4) arrow(M + i * (w + g) + w, Y1 + 0.7, M + (i + 1) * (w + g), Y1 + 0.7);
  });
  const y = 3.85, g2 = 0.35, w2 = (CW - g2 * 2) / 3;
  chip(M, y, w2, 1.3, `시나리오 ${V.scen[0]}개`, null, { sub: V.scenKinds, pt: 20, subPt: 14 });
  chip(M + w2 + g2, y, w2, 1.3, `${V.scen[1]}개에서 문제 발견 → 고침`, "ng", { sub: `트러블슈팅 기록 ${troubleN}건으로 남김`, pt: 18, subPt: 14 });
  chip(M + 2 * (w2 + g2), y, w2, 1.3, `설계대로 ${V.scen[2]} · 한계 ${V.scen[3]}`, "ok", { sub: "한계 = 코드에 없는 방화벽 규칙", pt: 18, subPt: 14 });
  txt("손실의 정의: '접수됐다'고 답했는데 복구 뒤 없는 주문. 사용자에게 한 약속만 센다", { x: M, y: 5.4, w: CW, h: 0.4, fontSize: 15, bold: true, color: C.text1 });
}

// ══ 16. ④ 결과 한 장 ══
mark("result");
content("④ 결과 한 장: 여섯 질문에 잰 값으로 답했다",
  `백업으로 복구되나: 최신 백업을 격리 VM에 되살려 6개 항목을 대조하는 검증이 정상 실행 ${V.restoreN}회 모두 통과했다(복원 시작 → 쓰기 가능 ${V.restoreSec}초). `
  + `디스크를 잃으면: WAL 보관 주기 10초에서 잃은 데이터(RPO)는 ${rng(rpo10)}초(6회)로 모두 주기 안이었다. 60초 주기에서는 ${rng(rpo60)}초(4회). `
  + `알림: 같은 시나리오 6개에서 발생 통지 ${notifyBefore}건 → ${notifyAfter}건, 원인 알림 누락 ${causeMissed}. 설정 변경: 손으로 바꾼 ${V.drift[1]}건 중 ${V.drift[0]}건을 드리프트 점검이 잡았고, 놓친 1건(코드에 없는 방화벽 규칙)은 동작 확인이 잡았다. `
  + `패치: 미리 비우고 한 대씩 올린 실제 보안 패치에서 ${n0(patchR.requests_total)}건 중 실패 0건. DB 서버가 죽으면: 주 서버를 강제로 끈 실험(비동기 · 동기 각 1회)에서 대기 서버가 넘겨받아 응답한 주문을 잃지 않았고, 쓰기는 ${crashRange}초 뒤 다시 됐다. `
  + "모든 값은 실습 규모(초당 5~20건)에서 적은 횟수로 잰 범위다. 평균이나 분포로 읽으면 안 된다.");
lead("실습 규모 · 적은 횟수에서 잰 범위다 (평균 아님)");
{
  const g = 0.3, w = (CW - g * 2) / 3, h = 2.0;
  const tiles = [
    ["백업으로 복구되나", `${V.restoreN} / ${V.restoreN} 통과`, `격리 VM에 되살려 검증 · 복원 ${V.restoreSec}초`, "ok"],
    ["디스크를 잃으면", `${rng(rpo10)}초`, "잃는 데이터(RPO) · WAL 보관 10초 · 6회", "ok"],
    ["알림이 과하지 않나", `${notifyBefore} → ${notifyAfter}건`, `시나리오 6개의 통지 합계 · 원인 누락 ${causeMissed}`, "ok"],
    ["설정이 몰래 바뀌면", `${V.drift[0]} / ${V.drift[1]} 탐지`, "놓친 1건 = 코드에 없는 방화벽 규칙", null],
    ["패치 때 끊기나", `실패 0 / ${n0(patchR.requests_total)}`, `미리 비우고 한 대씩 · 안 비우면 ${patchN.requests_failed} / ${n0(patchN.requests_total)}`, "ok"],
    ["DB 서버가 죽으면", "손실 0건", `대기 서버가 넘겨받음 · 쓰기 중단 ${crashRange}초`, "ok"],
  ];
  tiles.forEach(([a, b, c, k], i) => stat(M + (i % 3) * (w + g), Y1 + Math.floor(i / 3) * (h + 0.25), w, h, a, b, c, k));
}

// ══ 17~19. ④ 사례 ══
content("④ 사례 1: 손실을 줄이려다 전부 잃었다 (005)",
  `잃는 데이터를 줄이려고 WAL 보관 주기를 60초에서 10초로 줄였다. 60초일 때 디스크 손실 실험에서는 장애 전에 응답받은 주문 ${b60.acked_before_boundary}건 중 ${b60.lost_acked_orders}건을 잃었는데, 10초로 바꾼 직후의 실험에서는 ${b10.acked_before_boundary}건을 전부 잃었다. `
  + "확인해 보니 설정을 바꾸려고 DB를 재시작한 뒤 약 5분 동안 WAL이 저장소로 하나도 가지 않았고, 그 길이가 체크포인트 기본 주기(5분)와 같았다. 설정 파일도, 서버의 실제 설정값도 맞았는데 동작이 달랐다. "
  + `해결: DB가 시작할 때마다 체크포인트를 한 번 일으키는 작은 유닛(ti-pg-wake-checkpointer)을 붙였다. PostgreSQL 내부 동작이라 근본 원인은 추정으로 남겼고, 우회의 효과는 측정으로 확인했다: 10초 주기 6회의 RPO가 ${rng(rpo10)}초로 모두 주기 안이었다.`);
lead("설정값은 맞았다. 틀린 것은 동작이었다");
dive2([
  ["현상", `60초 → 10초로 줄이자\n${b60.lost_acked_orders}건 → ${b10.lost_acked_orders}건 잃음`, `응답받은 주문 ${b10.acked_before_boundary}건 중`, "ng"],
  ["확인", "재시작 뒤 약 5분간\nWAL이 안 감", "그 길이 = 체크포인트\n기본 주기(5분)", null],
  ["해결", "DB가 시작할 때\n체크포인트를 한 번", "근본 원인은 추정으로 남김\n효과는 측정으로 확인", "ok"],
  ["다시 측정", `RPO ${rng(rpo10)}초`, "6회 모두 주기(10초) 안", "ok"],
], "고장 내 보지 않았다면 '주기를 줄였으니 손실이 줄었다'고 믿었을 것이다", [["체크포인트", "메모리의 변경을 디스크에 확정하는 시점"], ["재시작 뒤", "설정을 바꾸려고 DB를 다시 켠 직후"]]);

content("④ 사례 2: 백업이 '성공'을 남긴 채 멈춰 있었다 (006)",
  "백업 저장소로 가는 길을 방화벽으로 막고 백업을 돌렸다. 설계대로라면 실패로 기록돼야 했다. 그런데 백업은 실패하지도 끝나지도 않고 10분 30초 넘게 멈춰 있었고, 결과 파일에는 직전의 '성공'이 그대로 남아 있었다. WAL 보관도 멈췄지만 실패 횟수는 0이었다. "
  + "원인: 끝나지 않는 작업은 종료 코드를 남기지 않는다. 성공과 실패만 보는 감시는 이 상태를 못 본다. 같은 차단에서 Restic은 13초 만에 실패했다. 도구마다 반응이 다르다. "
  + "해결: 백업과 내려받기에 제한 시간을 걸어 넘으면 종료 코드 124로 실패가 남게 했다(당시 300초, 데이터를 5GB로 키운 9단계부터 3600초). 감시는 '마지막으로 끝난 시각'과 '보내지 못하고 쌓인 WAL 수'로 바꿨다. "
  + "같은 시험을 다시 하자 변경분 백업은 300초 뒤 124로 실패가 기록됐고, 실패한 날이라 오래된 백업 삭제는 건너뛰었다.");
lead("실패보다 위험한 것은 끝나지 않는 것이다");
dive2([
  ["현상", "저장소가 끊기자\n10분 30초 넘게 멈춤", "결과 파일엔 직전의 '성공'\nWAL 보관 실패 수도 0", "ng"],
  ["원인", "끝나지 않는 작업은\n종료 코드가 없다", "같은 차단에 Restic은\n13초 만에 실패", null],
  ["해결", "제한 시간을 넘으면\n종료 코드 124로 실패", "감시: 마지막으로 끝난 시각\n쌓인 WAL 수", "ok"],
  ["다시 시험", "300초 뒤\n124로 실패 기록", "실패한 날이라\n오래된 백업 삭제는 건너뜀", "ok"],
], "신호는 '성공했나'가 아니라 '언제 마지막으로 끝났나'로 본다", [["종료 코드", "프로그램이 끝나며 남기는 성공 · 실패 번호"], ["124", "제한 시간에 걸려 끊겼다는 번호"]]);

content("④ 사례 3: 전환 뒤 옛 주 서버가 돌아오지 못했다 (018)",
  `DB를 두 대로 늘린 뒤 주 서버를 강제로 꺼 보았다. 대기 서버는 잘 넘겨받았지만, 다시 켠 옛 주 서버가 대기 서버로 되붙지 못했다. 첫 실험에서 되붙기까지 ${c1(rejoin1st)}초가 걸렸고 사람이 손으로 개입해야 했다. `
  + "원인: 옛 주 서버는 새 주 서버와 갈라진 지점까지 되감은(pg_rewind) 뒤 그 지점부터의 WAL을 받아야 하는데, 그 WAL이 새 주 서버에는 이미 없었다. 백업 저장소에만 있었다. "
  + "해결: 대기 서버도 백업 저장소에서 WAL을 받을 수 있게 했다(restore_command를 ti-wal-restore로). "
  + `다시 측정: 그 뒤 전환이 일어난 ${rejoinOld.length}회 모두 옛 주 서버가 ${rng(rejoinOld)}초 만에 되붙었다.`);
lead("자동 전환은 '넘어가기'와 '다시 돌아오기'가 한 쌍이다");
dive2([
  ["현상", `되붙기까지\n${c1(rejoin1st)}초`, "사람이 손으로 개입", "ng"],
  ["원인", "되감은 지점의 WAL이\n새 주 서버에 없음", "백업 저장소에만 있었다", null],
  ["해결", "대기 서버도 저장소에서\nWAL을 받게 함", "restore_command\n(ti-wal-restore)", "ok"],
  ["다시 측정", `${rng(rejoinOld)}초`, `전환이 일어난 ${rejoinOld.length}회 모두 되붙음`, "ok"],
], "넘어가는 것만 시험했다면 두 번째 장애에서 대기 서버 없이 운영했을 것이다", [["되붙기", "옛 주 서버가 다시 대기 서버로 복제를 받는 것"], ["되감기(pg_rewind)", "갈라진 부분을 되돌려 새 주 서버에 맞추는 것"]]);

// ══ 20. ⑤ 트레이드오프 ══
mark("trade");
content("⑤ 맞바꾼 것: 데이터 손실 ↔ 쓰기 중단",
  `주 서버를 대기 서버 · etcd와만 끊는(고립) 실험을 초당 20건 부하에서 각 1회 했다. 비동기: 고립된 주 서버가 ${f1(part.async.first_failure_offset)}초 동안 계속 주문에 답했고, 그동안 응답한 ${V.acked352}건 중 ${part.async.lost}건이 대기 서버에 닿지 못해 사라졌다. 쓰기 중단은 ${f1(part.async.write_outage_seconds)}초. `
  + `동기: 대기 서버의 확인을 못 받으니 처음부터 답하지 않았고, 손실 0건 대신 쓰기 중단이 ${f1(part.sync.write_outage_seconds)}초로 길어졌다. `
  + "은행에서 '접수됐다'고 답한 주문을 잃는 비용이 더 크다고 보고 운영을 동기 복제 + 강등 허용(대기 서버가 응답이 없으면 비동기로 내려 쓰기를 이어감), TTL 30으로 정했다. "
  + `대가: 같은 호스트에서도 쓰기 한 건이 ${f1(a0.p50_ms)} → ${f1(s0.p50_ms)}ms(중앙값)로 느려진다. 대기 서버가 멀리 있어 왕복 40ms면 커밋 한 건이 ${Math.round(s20.p50_ms)}ms, 처리량은 ${Math.round(a20.tps)} → ${Math.round(s20.tps)}tps로 준다(지연은 흉내 낸 것). 대기 서버가 꺼지면 강등되기까지 ${repCrash}초 동안 쓰기가 멈췄다.`);
lead("응답한 주문을 잃지 않는 쪽을 택하고, 그 대가를 숫자로 남겼다");
{
  const x0 = M + 1.5, x1 = M + 7.4, tmax = 36, bh = 0.65;
  const sx = (t) => x0 + (x1 - x0) * t / tmax;
  txt(`주 서버 고립 실험 (각 1회 · 초당 20건 · 0초 = 고립)`, { x: M, y: Y1, w: 7.4, h: 0.34, fontSize: 14, color: C.accent3 });
  const ya = Y1 + 0.55, ys = Y1 + 1.5;
  txt("비동기", { x: M, y: ya, w: 1.4, h: bh, fontSize: 16, bold: true, color: C.text1, valign: "middle" });
  txt("동기", { x: M, y: ys, w: 1.4, h: bh, fontSize: 16, bold: true, color: C.text1, valign: "middle" });
  seg(x0, x1, tmax, ya, bh, 0, 13.5, C.background1, THEME.colors.dk2, "계속 응답");
  seg(x0, x1, tmax, ya, bh, 13.5, 17.6, C.accent5, THEME.colors.accent1, `${part.async.lost}건`);
  seg(x0, x1, tmax, ya, bh, 17.6, 34.0, C.background2, THEME.colors.accent4, `중단 ${f1(part.async.write_outage_seconds)}초`);
  seg(x0, x1, tmax, ys, bh, 0, 34.7, C.background2, THEME.colors.accent4, `쓰기 중단 ${f1(part.sync.write_outage_seconds)}초 · 손실 0건`);
  txt("0초", { x: sx(0) - 0.3, y: ys + bh + 0.05, w: 0.6, h: 0.3, fontSize: 12, align: "center", color: C.accent3 });
  txt("17.6초", { x: sx(17.6) - 0.45, y: ys + bh + 0.05, w: 0.9, h: 0.3, fontSize: 12, align: "center", color: C.accent3 });
  txt("34.7초", { x: sx(34.7) - 0.45, y: ys + bh + 0.05, w: 0.9, h: 0.3, fontSize: 12, align: "center", color: C.accent3 });
  const cw = (7.4 - 0.3) / 2;
  chip(M, 4.6, cw, 1.2, "비동기", "ng", { sub: `짧게 멈추고 잃음\n응답 ${V.acked352}건 중 ${part.async.lost}건 손실`, pt: 16, subPt: 14 });
  chip(M + cw + 0.3, 4.6, cw, 1.2, "동기", "ok", { sub: "길게 멈추고 안 잃음\n손실 0건", pt: 16, subPt: 14 });
  const x = M + 7.9, w = CW - 7.9;
  chip(x, Y1, w, 1.2, "선택: 동기 + 강등 허용", "ok", { sub: "TTL 30 · 응답한 주문은 잃지 않는다", pt: 17, subPt: 13 });
  txt("대가", { x, y: Y1 + 1.35, w, h: 0.34, fontSize: 16, bold: true, color: C.accent1 });
  [[`쓰기 한 건 ${f1(a0.p50_ms)} → ${f1(s0.p50_ms)}ms`, "같은 호스트 · 중앙값"],
   [`왕복 40ms면 커밋 ${Math.round(s20.p50_ms)}ms`, `처리량 ${Math.round(a20.tps)} → ${Math.round(s20.tps)}tps (지연은 흉내)`],
   [`대기 서버 꺼짐 → ${repCrash}초 정지`, "강등된 뒤에는 쓰기를 이어감"]]
    .forEach(([t, s], i) => chip(x, Y1 + 1.75 + i * 0.72, w, 0.62, t, "ng", { sub: s, pt: 14, subPt: 12 }));
  terms([["고립", "주 서버가 대기 서버 · etcd와만 끊긴 상태"], ["강등", "대기 서버가 응답이 없으면 동기를 비동기로 내림"], ["tps", "초당 처리한 쓰기 수"]]);
}

// ══ 21. ⑤ 복제 ≠ 백업 ══
content("⑤ 복제는 백업을 대신하지 못한다",
  `5GB(2,600만 행) DB에서 주문 전체를 실수로 지우는 실험을 했다(1회). 삭제가 끝나고 2초 뒤 대기 서버에서도 주문이 사라졌다. 복제는 서버가 죽는 사고는 막지만, 잘못된 명령도 그대로 복제한다. `
  + `그래서 백업으로 되살렸다. 삭제 직전 시각까지 전체 백업 + WAL을 재생하는 시점 복구로, 삭제 전에 응답받은 ${del9.acked_before_boundary}건은 하나도 잃지 않았다. 삭제부터 다시 성공까지 ${f1(del9.measured_rto_seconds)}초, 사람이 판단하는 시간은 들어 있지 않다. `
  + `대가: 삭제 직전으로 되돌리므로, 삭제 뒤에 응답한 ${n0(V.after849)}건 중 ${del9.acked_missing_total}건(설계상 버림 ${del9.acked_after_boundary_discarded_by_design} + 복구 시작 뒤 ${del9.acked_missing_after_recover_start})도 함께 사라졌다. 실제 운영이라면 이 주문들을 따로 다시 넣는 절차가 필요하다.`);
lead("복제는 '서버가 죽을 때', 백업은 '데이터가 틀렸을 때'를 막는다");
{
  const flow = [["실수로 주문 전체 삭제", "5GB · 2,600만 행", "ng"], ["2초 뒤 대기 서버에서도 사라짐", "실수도 그대로 복제", "ng"],
    ["시점 복구", "삭제 직전까지\n전체 백업 + WAL 재생", "ok"], [`삭제 전 ${del9.acked_before_boundary}건 지킴`, `응답받은 주문 손실 0\n삭제 → 다시 성공 ${f1(del9.measured_rto_seconds)}초`, "ok"]];
  const g = 0.45, w = (CW - g * 3) / 4;
  flow.forEach(([t, s, k], i) => {
    chip(M + i * (w + g), Y1, w, 1.7, t, k, { sub: s, pt: 17, subPt: 14 });
    if (i < 3) arrow(M + i * (w + g) + w, Y1 + 0.85, M + (i + 1) * (w + g), Y1 + 0.85);
  });
  chip(M, 4.0, CW, 1.05, `대가: 삭제 뒤에 응답한 ${n0(V.after849)}건 중 ${del9.acked_missing_total}건도 함께 사라짐`, "ng",
    { sub: `삭제 직전으로 되돌리기 때문 (설계상 버림 ${del9.acked_after_boundary_discarded_by_design} + 복구 시작 뒤 ${del9.acked_missing_after_recover_start})`, pt: 17, subPt: 14 });
  box(M, 5.3, CW, 0.7, C.background1, { line: THEME.colors.dk2, lineW: 1 });
  txt("복제와 백업은 막는 사고가 다르다. 둘 다 필요하다", { x: M + 0.3, y: 5.3, w: CW - 0.6, h: 0.7, fontSize: 17, bold: true, color: C.text1, valign: "middle" });
}

// ══ 22. ⑤ 되풀이된 패턴 ══
content("⑤ 되풀이된 패턴: 첫 신호는 원인을 가리키지 않았다",
  `트러블슈팅 ${troubleN}건에서 처음 보인 신호는 원인을 가리키지 않았다. 파일 권한은 정상, 백업은 성공, 구성 도구는 failed=0이었고 원인은 한 층 아래에 있었다. `
  + "문제들은 세 층으로 나뉜다. 선언(코드와 설정 파일), 상태(서버의 실제 값), 동작(장애 때의 결과). 멱등성 검사(make check)와 드리프트 점검(make drift)은 선언과 상태를 비교한다. 동작은 장애 훈련으로만 드러난다. "
  + "감사 규칙(007)은 파일에는 14개가 있는데 커널에는 옛 규칙 12개만 올라가 있었다(상태가 틀림). 그래서 파일 변경에 기대지 않고 매번 커널의 실제 규칙 수를 세게 바꿨다. "
  + "보관 주기(005)는 선언도 상태도 맞는데 동작이 틀렸다. 이런 문제는 점검 도구로는 못 찾고, 고장 내 봐야만 찾는다. 이것이 이 프로젝트가 장애 훈련을 중심에 둔 이유다.");
lead("점검마다 보는 층이 다르다. 동작은 고장 내 봐야만 보인다");
{
  const lw = 4.2, h = 1.0;
  [["선언", "코드 · 설정 파일", null], ["상태", "서버의 실제 값", null], ["동작", "장애 때의 결과", "ok"]]
    .forEach(([t, s, k], i) => chip(M, Y1 + i * 1.3, lw, h, t, k, { sub: s, pt: 18, subPt: 14 }));
  const x2 = M + lw + 0.5, w2 = 3.3;
  chip(x2, Y1, w2, 2.3, "make check · make drift", null, { sub: "선언 ↔ 상태 비교", pt: 15, subPt: 14 });
  chip(x2, Y1 + 2.6, w2, h, "장애 훈련", "ok", { sub: "동작을 직접 확인", pt: 16, subPt: 14 });
  const x3 = x2 + w2 + 0.5, w3 = W - M - x3;
  chip(x3, Y1, w3, 1.6, "감사 규칙 (007)", "ng", { sub: "파일 14개 · 커널 12개\n→ 상태가 틀림", pt: 16, subPt: 14 });
  chip(x3, Y1 + 1.9, w3, 1.7, "보관 주기 (005)", "ng", { sub: "선언 · 상태는 맞고\n동작이 틀림 → 훈련만 찾음", pt: 16, subPt: 14 });
  txt("권한은 정상 · 백업은 '성공' · 구성 도구는 failed=0 — 원인은 한 층 아래에 있었다", { x: M, y: 5.95, w: CW, h: 0.45, fontSize: 16, bold: true, color: C.text1 });
}

// ══ 23. ⑤ 한계와 다음 ══
mark("end");
content("⑤ 한계와, 다음에 한다면",
  "가장 큰 한계는 물리 서버가 한 대라는 것이다. 호스트가 죽으면 서비스, 백업, 관측이 함께 죽고, 백업 사본도 같은 호스트의 Ceph 한 곳뿐이다. 그래서 이 프로젝트의 복구는 사이트 단위 재해 복구가 아니다. "
  + "백업은 지울 수 없게 잠그지 않았다(Ceph RGW에 객체 잠금 기능은 있지만 켜지 않음). DB 서버가 뚫리면 그 계정으로 백업을 지울 수 있다. "
  + "저장소(S3) 통신과 etcd · Patroni 관리 API는 TLS와 인증이 없다(서비스 대역 안에서만 열림). "
  + "값은 실습 규모(초당 5~20건, 데이터 최대 5GB)에서 조건마다 1~6회 잰 것이라 평균이나 분포를 말할 수 없다. 알림은 파일에 적힐 뿐 사람에게 가지 않아, 사람이 알아채고 판단하는 시간은 재지 않았다. "
  + "오른쪽은 이 한계를 메우려면 다음에 할 일이다(아직 하지 않았다).");
lead("확인하지 않은 것은 한계로 적는다");
{
  const cw = (CW - 0.9) / 2, rh = 0.68, rs = 0.8, y0 = Y1 + 0.5;
  txt("한계", { x: M, y: Y1, w: cw, h: 0.38, fontSize: 17, bold: true, color: C.accent1 });
  txt("다음에 한다면 (아직 안 함)", { x: M + cw + 0.9, y: Y1, w: cw, h: 0.38, fontSize: 17, bold: true, color: C.accent2 });
  [[["물리 서버 1대", "죽으면 서비스 · 백업 · 관측이 함께 멈춤"], ["다른 장소에 두 번째 백업", "호스트를 잃어도 복구할 수 있게"]],
   [["백업 사본 한 곳 · 지울 수 있음", "DB 서버가 뚫리면 백업도 지울 수 있음"], ["지울 수 없는 백업", "객체 잠금 · 기능은 있으나 켜지 않음"]],
   [["내부 통신 일부 평문", "S3 · etcd · Patroni API에 TLS · 인증 없음"], ["TLS와 인증 추가", "서비스 대역 안의 통신도 암호화"]],
   [["적은 횟수 · 실습 규모", "조건마다 1~6회 · 초당 5~20건 · 5GB"], ["반복 측정으로 분포 보기", "같은 실험을 여러 번"]],
   [["알림이 사람에게 안 감", "알아채고 판단하는 시간은 재지 않음"], ["실제 통지 경로", "사람의 대응 시간까지 측정"]]]
    .forEach(([[a, b], [c, d]], i) => {
      const y = y0 + i * rs;
      chip(M, y, cw, rh, a, "ng", { sub: b, pt: 14, subPt: 12 });
      arrow(M + cw, y + rh / 2, M + cw + 0.9, y + rh / 2);
      chip(M + cw + 0.9, y, cw, rh, c, null, { sub: d, pt: 14, subPt: 12, dash: true });
    });
}

// ══ 24. 원본 자료 ══
content("원본 자료: 더 깊이 보려면",
  "모든 코드, 문서, 측정 원자료는 GitHub 저장소에 있다. 한 편으로 읽으려면 보고서(docs/paper.md), 이야기처럼 읽으려면 docs/story/, 결정 이유는 단계 문서의 '결정과 근거'와 9단계 결정 기록에 있다. "
  + "날짜순 요약은 포트폴리오 초기편(1~7단계)과 후기편(8·9단계), 모든 실험을 장면별로 보려면 상세 발표 자료를 본다. 직접 따라 하며 재현하는 순서는 USAGE.md에 있다.");
lead(REPO_URL.replace("https://", ""));
{
  const items = [["보고서 (한 편으로)", "docs/paper.md"], ["이야기로 읽기", "docs/story/"], ["결정 기록 (왜 · 대가)", "docs/stages/ · docs/decisions/"],
    ["트러블슈팅 기록", `docs/troubleshooting/ (${troubleN}건)`], ["포트폴리오 초기편 · 후기편", "deliverables/infra-failure-drill-portfolio-*.pptx"],
    [`상세 발표 자료 ${detailN}장`, "deliverables/infra-failure-drill-slides.pptx"], ["측정 원자료", "docs/reports/"], ["직접 재현하기", "USAGE.md"]];
  const cw = (CW - 0.5) / 2, rh = 0.8, rs = 0.95;
  items.forEach(([t, s], i) => chip(M + (i % 2) * (cw + 0.5), Y1 + Math.floor(i / 2) * rs, cw, rh, t, null, { sub: s, pt: 15, subPt: 13 }));
}

// ── 지도 장의 장 번호 확인 ──
for (const [k, v] of Object.entries(SEC)) if (marks[k] !== undefined && marks[k] !== v) problems.push(`[지도] ${k} 절이 ${v}장이 아니라 ${marks[k]}장에서 시작한다`);
notes.forEach(([s, n]) => s.addNotes(n));
if (problems.length) { console.error(problems.join("\n")); if (!process.env.TI_LOOSE) process.exit(1); }
fs.mkdirSync(path.dirname(OUT), { recursive: true });
pres.writeFile({ fileName: OUT }).then(async () => {
  if (process.env.APPLY_THEME) await require(process.env.APPLY_THEME).applyTheme(OUT, THEME);
  console.log(`생성: ${path.relative(ROOT, OUT)} (${notes.length}장)${process.env.APPLY_THEME ? "" : " (테마 색 미적용: APPLY_THEME 없음)"}`);
});
