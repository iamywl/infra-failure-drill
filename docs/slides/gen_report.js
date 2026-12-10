// 포트폴리오 발표 자료(결과 보고) 생성기. 처음 보는 면접관이 한 번에 따라오도록 이야기 순서로 쓴다.
//   배경(가정한 상황 · 문제의식 · 알아야 할 개념) → 인프라(구조 · 기술마다 맡은 일 · 평상시 흐름)
//   → 재해 복구(범위별 대응 · 실제 복구 흐름 · 매일 복구 검증) → 고장 내서 찾은 것 → 공고와의 대응 · 한계
// 포트폴리오 초기편·후기편(gen_portfolio.js)은 작업 순서대로 쓴 기록이라 그대로 둔다.
//
//   NODE_PATH=<pptxgenjs가 있는 node_modules> node docs/slides/gen_report.js
//   결과: deliverables/report/infra-failure-drill-report-v<버전>.pptx
//
// 버전 관리(deliverables/report/VERSIONS.md):
//   - VERSION은 VERSIONS.md 표에 같은 줄이 있어야 만든다.
//   - git 태그 report-v<버전>이 이미 있으면(배포된 판) 그 파일을 덮어쓰지 않는다. 고치려면 버전을 올린다.
//   - 옛 버전을 다시 만들려면 그 태그의 생성기를 꺼낸다: git show report-v1.0:docs/slides/gen_report.js
//
// 읽기 쉬움 약속(2026-12-10): 장 하나에 메시지 하나, 제목이 곧 결론 문장, 본문 15pt 이상(출처·조건 줄만 13pt),
// 번호 기호·범례·용어 띠를 쓰지 않는다. 용어는 그 자리에서 풀어 쓴다. 자세한 설명은 발표자 노트에 둔다.
// 수치: 결과 파일(docs/reports/)에서 읽고 기대값을 단언한다. 읽을 수 없는 것은 보고서(docs/paper.md)의 절을 적은 고정값이다.
const fs = require("fs");
const path = require("path");
const { execFileSync } = require("child_process");
const pptxgen = require("pptxgenjs");

const VERSION = "2.1";
const DATE = "2026-12-10";

const ROOT = path.resolve(__dirname, "../..");
const REPORTS = path.join(ROOT, "docs/reports");
const OUTDIR = path.join(ROOT, "deliverables", "report");
const OUT = process.env.TI_OUT || path.join(OUTDIR, `infra-failure-drill-report-v${VERSION}.pptx`);

// ── 버전 확인 ──
const versionsDoc = fs.readFileSync(path.join(OUTDIR, "VERSIONS.md"), "utf8");
if (!new RegExp(`^\\| v${VERSION.replace(".", "\\.")} \\|`, "m").test(versionsDoc)) {
  console.error(`VERSIONS.md 표에 v${VERSION} 줄이 없다. 버전을 올렸다면 먼저 표에 적는다.`); process.exit(2);
}
const tagged = execFileSync("git", ["-C", ROOT, "tag", "-l", `report-v${VERSION}`], { encoding: "utf8" }).trim() !== "";
if (tagged && !process.env.TI_OUT && fs.existsSync(OUT)) {
  console.error(`v${VERSION}은 이미 배포(태그 report-v${VERSION})됐다. 덮어쓰지 않는다. 버전을 올린다.`); process.exit(2);
}

const readJson = (p) => JSON.parse(fs.readFileSync(path.join(REPORTS, p), "utf8"));
const readLines = (p) => fs.readFileSync(path.join(REPORTS, p), "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
const f1 = (v) => Number(v).toFixed(1);
const n0 = (v) => Number(v).toLocaleString("en-US");
const rng = (v) => (f1(Math.min(...v)) === f1(Math.max(...v)) ? f1(v[0]) : `${f1(Math.min(...v))}~${f1(Math.max(...v))}`);
const expect = (cond, what) => { if (!cond) throw new Error(`결과 파일 값이 예상과 다르다: ${what}`); };

// ── 복구 검증(매 실행) ──
const rv = fs.readdirSync(path.join(REPORTS, "restore-verify")).filter((f) => /^\d{8}-\d{6}\.json$/.test(f)).sort()
  .map((f) => readJson(`restore-verify/${f}`))
  .map((d) => ({ id: d.run_id, day: d.run_id.slice(6, 8), fault: d.injected_fault || "", pass: d.checks.every((c) => c.actual === c.expected),
    rows: Number(d.restored.total_rows), writable: Number(d.timings_seconds.restore_start_to_writable), sched: /-1930\d\d$/.test(d.run_id) }));
const rvNormal = rv.filter((r) => !r.fault), rvTamper = rv.filter((r) => r.fault === "tamper_row");
expect(rvNormal.every((r) => r.pass) && rvTamper.every((r) => !r.pass), "복구 검증 판정");
const rvBig = rv.filter((r) => r.rows > 26e6);
const rvLast = rv[rv.length - 1];
const bigDays = rvBig.filter((r) => r.sched);
expect(rv.length === 31 && rvNormal.length === 27 && rvTamper.length === 4 && rvBig.length === 7, "복구 검증 횟수");
expect(new Set(bigDays.map((r) => r.rows)).size === 1, "12/4 이후 매일 같은 행 수");

// ── 장애 실험 ──
const dl = fs.readdirSync(path.join(REPORTS, "chaos")).filter((d) => /-disk-loss$/.test(d)).map((d) => ({ d, r: readJson(`chaos/${d}/result.json`) }));
const rpo = dl.filter(({ r }) => r.archive_timeout === "10s" && r.condition === "").map(({ r }) => r.measured_rpo_seconds);
expect(rpo.length === 6 && rng(rpo) === "2.3~8.9", "RPO 6회");
const before10 = dl.find(({ d }) => d === "20261201-102329-disk-loss").r;
expect(before10.lost_acked_orders === 375, "10초로 줄인 직후 375건");
const R9 = (id) => readJson(`replication/20261204-${id}/result.json`);
const crashA = R9("050827-primary-crash"), crashS = R9("051148-primary-crash");
expect(crashA.lost === 0 && crashS.lost === 0, "주 서버 꺼짐 손실 0");
const partA = R9("052428-partition"), partS = R9("060535-partition");
expect(partA.lost === 83 && partS.lost === 0, "고립 손실");
const repCrash = R9("051806-replica-crash").write_outage_seconds;
expect(f1(repCrash) === "43.5", "대기 서버 꺼짐 43.5초");
const wc = readLines("replication/20261204-042934-write-cost/results.jsonl");
const a0 = wc.find((r) => r.mode === "async" && r.delay_ms === 0), s0 = wc.find((r) => r.mode === "sync" && r.delay_ms === 0);
const patchR = readJson("patch/20261202-020622-rolling/result.json"), patchN = readJson("patch/20261202-021043-naive/result.json");
expect(patchR.requests_failed === 0 && patchN.requests_failed === 58, "패치");
const del2 = readJson("chaos/20261202-021248-accidental-delete/result.json");
expect(del2.lost_acked_orders === 0 && del2.acked_before_boundary === 380, "전체 삭제");

// ── 드리프트 점검(매일 20:30 UTC) ──
const drift = fs.readdirSync(path.join(REPORTS, "drift")).filter((f) => /^\d{8}-203024\.json$/.test(f)).sort().map((f) => readJson(`drift/${f}`));
const driftFailRuns = drift.filter((d) => d.ansible_exit_code !== 0);
const driftNightly = drift.filter((d) => d.run_id <= "20261209-203024");
const driftFailRuns6 = driftNightly.filter((d) => d.ansible_exit_code !== 0);
expect(driftFailRuns6.length === 6, "드리프트 실패 6회");
// 12/10 수정 뒤 손으로 돌린 마지막 점검: 어긋남 0 · 실패 0이어야 한다
const driftAll = fs.readdirSync(path.join(REPORTS, "drift")).filter((f) => /^20261210-\d{6}\.json$/.test(f)).sort();
const driftFixed = readJson(`drift/${driftAll[driftAll.length - 1]}`);
expect(driftFixed.ansible_exit_code === 0 && driftFixed.drift === false, "수정 뒤 드리프트 점검 통과");

// 보고서 값(docs/paper.md)
const V = { dbDownAlert: 58, notify: [12, 6], cutStop: "20.3", cutStop2: "60.9", troubleN: fs.readdirSync(path.join(ROOT, "docs/troubleshooting")).filter((f) => /^\d{3}-.*\.md$/.test(f)).length };
expect(V.troubleN === 20, "트러블슈팅 20건(019 · 020은 12/10 면접관 검토와 보고 준비 중 발견)");

// ── 덱 ──
const TH = { dk1: "111827", dk2: "374151", grey: "6B7280", line: "D1D5DB", bg2: "F3F4F6", red: "C2410C", redBg: "FDECE3", teal: "0F766E", tealBg: "DDF1EC" };
const FONT = process.env.TI_FONT || "Malgun Gothic";
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.theme = { headFontFace: FONT, bodyFontFace: FONT };
pres.title = `Infra Failure Drill 결과 보고 v${VERSION}`;
const W = 13.33, M = 0.6, CW = W - 2 * M, Y0 = 1.55, YB = 6.85;
const FOOT = `Infra Failure Drill · 포트폴리오 v${VERSION} · ${DATE}`;
pres.defineSlideMaster({ title: "COVER", background: { color: "FFFFFF" } });
pres.defineSlideMaster({
  title: "CONTENT", background: { color: "FFFFFF" },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.45, w: CW, h: 0.85, fontSize: 28, bold: true, color: TH.dk1, align: "left", valign: "middle", margin: 0 }, text: "" } },
    { text: { text: FOOT, options: { x: M, y: 7.0, w: 7, h: 0.3, fontSize: 11, color: TH.grey, margin: 0 } } },
  ],
  slideNumber: { x: W - M - 0.6, y: 7.0, w: 0.6, h: 0.3, fontSize: 11, color: TH.grey, align: "right" },
});

// 글자 넘침 검사(gen_portfolio.js와 같은 셈법)
const em = (pt) => pt / 72;
const chW = (ch) => (/[ᄀ-ᇿ　-鿿가-힯＀-￯①-⑳→≠÷]/.test(ch) ? 1 : ch === " " ? 0.3 : /[A-Z0-9~]/.test(ch) ? 0.63 : 0.53);
const lines = (t, w, pt) => String(t).split("\n").reduce((a, l) => a + Math.max(1, Math.ceil([...l].reduce((s, c) => s + chW(c), 0) * em(pt) / (w * 0.95))), 0);
const need = (t, w, pt) => lines(t, w, pt) * em(pt) * 1.3;
let cur, curTitle = "", seq = 0;
const problems = [], notes = [];
const fail = (m) => problems.push(`[${curTitle}] ${m}`);
const MIN_PT = 13;

function txt(text, o) {
  const opt = { isTextBox: true, margin: 0, valign: "top", align: "left", fontSize: 16, color: TH.dk2, objectName: `t-${++seq}`, ...o };
  if (opt.fontSize < MIN_PT) throw new Error(`글자가 너무 작다: ${text}`);
  if (need(text, opt.w, opt.fontSize) > opt.h + 0.03) fail(`글자가 넘친다: "${String(text).slice(0, 30)}"`);
  if (opt.y + opt.h > YB + 0.01) fail(`바닥글과 겹친다: "${String(text).slice(0, 20)}"`);
  cur.addText(text, opt);
}
function rect(x, y, w, h, fill, line, o = {}) {
  if (y + h > YB + 0.01) fail("상자가 바닥글과 겹친다");
  cur.addShape(o.round === false ? pres.ShapeType.rect : pres.ShapeType.roundRect, { x, y, w, h, rectRadius: 0.06,
    fill: { color: fill || "FFFFFF" }, line: line ? { color: line, width: o.lw || 1.25, dashType: o.dash ? "dash" : "solid" } : { type: "none" }, objectName: `r-${++seq}` });
}
function hline(x, y, w, color, lw) {
  cur.addShape(pres.ShapeType.line, { x, y, w, h: 0, line: { color: color || TH.line, width: lw || 1 }, objectName: `l-${++seq}` });
}
function arrow(x1, y1, x2, y2, o = {}) {
  cur.addShape(pres.ShapeType.line, { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1), flipH: x2 < x1, flipV: y2 < y1,
    line: { color: o.color || TH.dk2, width: o.width || 1.5, endArrowType: "triangle", dashType: o.dash ? "dash" : "solid" }, objectName: `a-${++seq}` });
}
// 상자 + 굵은 이름 + 보조 줄(가운데 정렬)
function node(x, y, w, h, title, sub, o = {}) {
  rect(x, y, w, h, o.fill || "FFFFFF", o.line || TH.dk2, o);
  const tp = o.tp || 17, sp = o.sp || 15;
  if (need(title, w - 0.2, tp) + (sub ? need(sub, w - 0.2, sp) : 0) > h - 0.04) fail(`상자에 글자가 넘친다: "${title}"`);
  const runs = [{ text: title, options: { fontSize: tp, bold: true, color: o.color || TH.dk1, breakLine: !!sub } }];
  if (sub) runs.push({ text: sub, options: { fontSize: sp, color: TH.dk2 } });
  cur.addText(runs, { isTextBox: true, x: x + 0.1, y, w: w - 0.2, h, margin: 0, align: o.align || "center", valign: "middle", objectName: `n-${++seq}` });
}
function slide(title, note) {
  cur = pres.addSlide({ masterName: "CONTENT" }); curTitle = title;
  if (need(title, CW, 28) > 0.6) fail("제목이 한 줄을 넘는다");
  cur.addText(title, { placeholder: "title" });
  notes.push([cur, note]);
}
// 출처·조건 한 줄(장 아래)
const source = (t) => txt(t, { x: M, y: 6.4, w: CW, h: 0.32, fontSize: 13, color: TH.grey });
const OK = { fill: TH.tealBg, line: TH.teal }, NG = { fill: TH.redBg, line: TH.red }, GR = { fill: TH.bg2, line: TH.line };


// ── v2.0 추가 값 ──
const crashEv = readJson("replication/20261204-050827-primary-crash/events.json");
const tEv = (k) => crashEv[k] - crashEv.t_fault;
// v2.1: 대표값은 운영 설정(동기 · TTL 30)의 실행 051148로 그린다(면접관 검토 I1 · I2).
const syncDir = "replication/20261204-051148-primary-crash";
const syncEv = readJson(`${syncDir}/events.json`);
expect(syncEv.conditions.sync === "sync" && syncEv.conditions.ttl === 30, "051148은 동기 · TTL 30");
const tS = (k) => syncEv[k] - syncEv.t_fault;
// 로드밸런서 상태(probe.tsv, 0.5초 간격): 옛 주 서버가 빠진 첫 시각, 새 주 서버가 들어간 첫 시각
const probe = fs.readFileSync(path.join(REPORTS, syncDir, "probe.tsv"), "utf8").trim().split("\n").map((l) => l.split("\t")).map((c) => ({ t: Number(c[0]) - syncEv.t_fault, st: c[3] || "" }));
const old = syncEv.conditions.old_primary, neu = syncEv.conditions.final_primary;
const LB_DROP = probe.find((r) => r.t > 0 && !r.st.includes(`${old}=2`)).t;
const LB_ADD = probe.find((r) => r.t > 0 && r.st.includes(`${neu}=2`)).t;
expect(f1(LB_DROP) === "3.0" && f1(tS("t_new_primary")) === "31.3" && f1(LB_ADD) === "32.2" && f1(crashS.write_outage_seconds) === "36.2", "동기 전환 시간축");
const crashA2 = readJson("replication/20261204-043524-primary-crash/result.json");
const asyncRange = `${f1(Math.min(crashA.write_outage_seconds, crashA2.write_outage_seconds))}~${f1(Math.max(crashA.write_outage_seconds, crashA2.write_outage_seconds))}`;
// Patroni 멈춤(split-brain) 실험
const frz = readJson("replication/20261204-052731-patroni-freeze/result.json");
const frzEv = readJson("replication/20261204-052731-patroni-freeze/events.json");
expect(frz.lost === 0 && f1(frzEv.t_new_primary - frzEv.t_fault) === "28.8", "Patroni 멈춤 실험");
const FRZ_LB_DROP = 3.2, FRZ_ALERT = 77.8;   // 보고서 부록 C(probe.tsv, alerts.log 받은 시각)
const rvSched = rv.filter((r) => r.sched);
expect(rvSched.length === 8, "야간 자동 복원 검증 8회");
const ra0 = wc.find((r) => r.mode === "remote_apply" && r.delay_ms === 0);
expect(f1(partA.recovered_offset) === "34.0" && f1(partS.recovered_offset) === "34.7", "고립 실험의 정상 쓰기 복귀 시각");
expect(f1(tEv("t_new_primary")) === "30.7", "승격 +30.7초");
const del9 = readJson("chaos/20261204-035646-accidental-delete/result.json");
expect(del9.acked_before_boundary === 153 && del9.lost_acked_orders === 0 && f1(del9.measured_rto_seconds) === "110.5" && del9.acked_missing_total === 389, "5GB 실수 삭제");
const altCmp = readJson("alerts/comparison.json");
expect(altCmp.firing_notifications_total.before === 12 && altCmp.firing_notifications_total.after === 6 && altCmp.cause_missed_total.after === 0, "알림 통지 12 → 6");
const dlBefore60 = dl.find(({ d }) => d === "20261201-101539-disk-loss").r;
expect(dlBefore60.lost_acked_orders === 266, "60초 주기 266건");

// 장 위의 작은 부 이름(지금 어느 부분인지)
let PART = "";
const PARTS = ["배경", "인프라", "재해 복구", "고장 내서 찾은 것", "정리"];
function slideP(title, note) {
  slide(title, note);
  if (PART) {
    const i = PARTS.indexOf(PART);
    PARTS.forEach((p, j) => txt(p, { x: M + j * 2.1, y: 0.12, w: 2.0, h: 0.3, fontSize: 13, bold: j === i, color: j === i ? TH.teal : TH.line }));
  }
}
// 가로로 이어진 단계 상자
function flow(steps, y, h, o = {}) {
  const n = steps.length, g = o.gap ?? 0.35, w = ((o.w ?? CW) - g * (n - 1)) / n, x0 = o.x ?? M;
  steps.forEach(([t, sub, k], i) => {
    const x = x0 + i * (w + g);
    node(x, y, w, h, t, sub, { ...(k || {}), tp: o.tp || 17, sp: o.sp || 15 });
    if (i < n - 1) arrow(x + w, y + h / 2, x + w + g, y + h / 2);
  });
  return w;
}
// 표(머리줄 + 줄). cols: [이름, 너비], rows: 칸 배열, o.hl(i) → 줄 바탕색
function table(cols, rows, o = {}) {
  const y0 = o.y ?? Y0, rh = o.rh ?? 0.55, pt = o.pt ?? 16;
  let x = M;
  cols.forEach(([c, w]) => { txt(c, { x: x + 0.12, y: y0, w: w - 0.2, h: 0.34, fontSize: 14, bold: true, color: TH.grey }); x += w; });
  hline(M, y0 + 0.42, CW, TH.dk2, 1.25);
  rows.forEach((r, i) => {
    const y = y0 + 0.48 + i * rh;
    const hl = o.hl ? o.hl(r, i) : null;
    if (hl) rect(hl.x ?? M, y + 0.04, hl.w ?? CW, rh - 0.08, hl.fill, null, { round: false });
    x = M;
    r.forEach((v, j) => {
      if (j >= cols.length) return;
      const w = cols[j][1];
      txt(v, { x: x + 0.12, y, w: w - 0.22, h: rh, fontSize: (o.pts && o.pts[j]) || pt, bold: (o.bold || [0]).includes(j), color: (o.color && o.color(r, j)) || TH.dk1, valign: "middle" });
      x += w;
    });
    hline(M, y + rh, CW, TH.line, 0.75);
  });
}
const line = (x, y, w, h, o = {}) => cur.addShape(pres.ShapeType.line, { x, y, w, h, line: { color: o.color || TH.dk2, width: o.width || 1.5, dashType: o.dash ? "dash" : "solid", endArrowType: o.arrow ? "triangle" : undefined }, objectName: `l-${++seq}` });

// ══ 1. 표지 ══
cur = pres.addSlide({ masterName: "COVER" }); curTitle = "표지";
notes.push([cur, `Infra Failure Drill 포트폴리오 v${VERSION}(${DATE}). 토스뱅크 Infrastructure Operations Engineer 지원용이다. `
  + "한 줄로: 물리 서버 한 대에 작은 주문 서비스와 그 운영 인프라(백업, 복제, 감시, 패치)를 코드로 만들고, 장애를 일부러 내서 '설정했다'가 아니라 '실제로 되살아난다'를 숫자로 확인했다. "
  + "순서는 배경 → 인프라 → 재해 복구 → 고장 내서 찾은 것 → 정리다. 모든 수치는 실습 규모(초당 주문 5~20건, DB 최대 5GB)에서 적은 횟수로 잰 값이다."]);
txt("Infra Failure Drill", { x: M, y: 1.3, w: CW, h: 0.9, fontSize: 44, bold: true, color: TH.dk1 });
txt("백업이 '있다'가 아니라 '되살아난다'를 매일 증명하는 운영 인프라", { x: M, y: 2.3, w: CW, h: 0.6, fontSize: 24, color: TH.dk2 });
hline(M, 3.2, 3.2, TH.teal, 3);
txt(`포트폴리오 v${VERSION}  ·  ${DATE}  ·  토스뱅크 Infrastructure Operations Engineer 지원`, { x: M, y: 3.5, w: CW, h: 0.4, fontSize: 17, color: TH.dk2 });
{
  const y = 4.4, w = (CW - 0.6) / 3, h = 1.75;
  [[`${rvNormal.length} / ${rvNormal.length}`, `실제 복원 검증 통과\n(매일 밤 자동 ${rvSched.length}회 포함)`], ["0건", `주 DB 전원을 뽑아도 잃은 주문\n(운영 설정 1회 · ${f1(crashS.write_outage_seconds)}초 복귀)`], [`${rng(rpo)}초`, "디스크를 잃었을 때 잃은 데이터\n(DB 한 대 구조, 6회)"]]
    .forEach(([v, l], i) => {
      const x = M + i * (w + 0.3);
      rect(x, y, w, h, TH.bg2, null);
      txt(v, { x: x + 0.3, y: y + 0.2, w: w - 0.6, h: 0.75, fontSize: 34, bold: true, color: TH.teal, valign: "middle" });
      txt(l, { x: x + 0.3, y: y + 0.95, w: w - 0.6, h: 0.6, fontSize: 15, color: TH.dk2 });
    });
}

// ══ 2. 한 장 요약 ══
slide("한 장 요약: 무엇을 왜 만들었고, 무엇을 확인했나",
  "왼쪽부터 읽는다. 문제의식: 백업 작업이 '성공'으로 끝나도 복원될지는 모르고, 이중화를 설정해도 장애 때 넘겨받을지는 모른다. 해 봐야 안다. "
  + "만든 것: 물리 서버 한 대 안에 VM 7대로 주문 서비스, DB 이중화, 백업 저장소, 감시 서버를 코드(Terraform, Ansible)로 만들었다. make up 한 줄로 빈 서버에서 다시 만든다(DB 한 대 구조에서 확인, DB 두 대 구조는 아직 빈 상태부터 다시 만들어 보지 않음). "
  + `확인한 방법: 장애를 스크립트로 일부러 낸다. 부하 도구가 주문을 넣으며 '응답받은 주문'을 기록하고, 복구 뒤 DB에 남은 주문과 대조해 잃은 것을 센다. 매일 밤에는 최신 백업을 격리된 VM에 실제로 되살려 운영 DB와 비교한다. `
  + `결과: 실제 복원 검증 정상 ${rvNormal.length}회 모두 통과(12/2부터 매일 밤 자동 ${rvSched.length}회 포함), 운영 설정에서 주 서버 전원을 뽑아도 응답한 주문 손실 0건(${f1(crashS.write_outage_seconds)}초 뒤 복귀), DB 한 대 구조에서 디스크를 잃었을 때 잃은 데이터 ${rng(rpo)}초. 겪은 문제는 ${V.troubleN}건을 기록했다(외부 요인과 정리 작업 포함).`);
{
  const y = Y0 + 0.4, h = 3.2;
  flow([["문제의식", "백업 성공 ≠ 복원됨\n이중화 설정 ≠ 넘겨받음\n해 봐야 안다", GR],
        ["만든 것", "물리 서버 1대 · VM 7대\n주문 서비스 · DB 2대\n백업 저장소 · 감시\n전부 코드로", null],
        ["확인한 방법", "장애를 일부러 낸다\n응답받은 주문과\n남은 주문을 대조\n매일 밤 실제 복원", null],
        ["결과", `복원 검증 ${rvNormal.length}회 통과\n주 서버 꺼짐 손실 0(1회)\n디스크 손실 ${rng(rpo)}초\n(DB 1대 · 6회)`, OK]], y, h, { tp: 20, sp: 16 });
  source("기간 2026-12-01 ~ 12-09 · 혼자 AI 코딩 도구로 구현, 설계 판단 · 장애 시나리오 · 결과 검증은 직접");
}

// ══ 3. 가정한 상황 ══
PART = "배경";
slideP("가정한 상황: 은행의 주문 서비스를 혼자 맡은 인프라 담당자",
  "공고의 일을 작게 재현하려고 상황을 정했다. 고객의 주문(돈이 오가는 기록이라고 생각하면 된다)을 받는 웹 서비스가 있고, 나는 그 인프라를 맡았다. "
  + "지켜야 할 약속은 셋이다. 첫째, '접수됐다'고 응답한 주문은 어떤 장애에도 잃지 않는다. 둘째, 장애가 나면 빨리 돌아온다. 셋째, 장애가 나면 사람이 원인을 바로 안다. "
  + "실제로 일어날 법한 일을 여섯 가지로 잡았다: 서버가 갑자기 꺼짐, 디스크가 망가짐, 누군가 실수로 데이터를 지움, 보안 패치로 재부팅해야 함, 누군가 설정을 손으로 바꿈, 건물(사이트)째로 잃음. "
  + "앞의 다섯은 실제로 일으켜 봤고, 마지막은 장비가 한 대뿐이라 해 보지 못했다(정리 부분의 한계).");
{
  const colW = 4.3, y = Y0 + 0.1;
  txt("지켜야 할 약속", { x: M, y, w: colW, h: 0.4, fontSize: 18, bold: true, color: TH.teal });
  [["응답한 주문은 잃지 않는다", "'접수됨'이라고 답했으면 끝까지"], ["빨리 돌아온다", "사람 손을 덜 타고"], ["원인을 바로 안다", "알림 하나로 원인까지"]]
    .forEach(([t, s], i) => node(M, y + 0.55 + i * 1.3, colW, 1.12, t, s, { ...OK, align: "left", tp: 18, sp: 15 }));
  const rx = M + colW + 0.6, rw = CW - colW - 0.6;
  txt("일어날 법한 일", { x: rx, y, w: rw, h: 0.4, fontSize: 18, bold: true, color: TH.red });
  const items = [["서버가 갑자기 꺼짐", "해 봄"], ["디스크가 망가짐", "해 봄"], ["실수로 데이터 삭제", "해 봄"], ["보안 패치 · 재부팅", "해 봄"], ["설정을 손으로 바꿈", "해 봄"], ["건물째로 잃음", "못 해 봄"]];
  const cw = (rw - 0.3) / 2, ch = 1.12;
  items.forEach(([t, s], i) => {
    const x = rx + (i % 2) * (cw + 0.3), yy = y + 0.55 + Math.floor(i / 2) * 1.3;
    node(x, yy, cw, ch, t, s, s === "해 봄" ? { tp: 17, sp: 15 } : { ...NG, tp: 17, sp: 15 });
  });
}

// ══ 4. 문제의식 ══
slideP("문제의식: 설정이 '있다'는 것과 장애 때 '된다'는 것은 다른 사실",
  "설치가 끝난 화면은 '있다'까지만 보여 준다. 백업 작업이 성공 코드를 남겨도 그 파일로 복원되는지는 모른다. 알림 규칙을 적어 둬도 장애 때 울리는지는 모른다. 이중화를 설정해도 주 서버가 죽었을 때 대기 서버가 넘겨받는지는 모른다. "
  + "이 프로젝트에서 실제로 그랬다. 백업은 성공했는데 저장소가 끊긴 채 멈춰 있었고(트러블슈팅 006), DB 서버가 통째로 꺼지자 'DB 꺼짐' 알림이 오지 않았다(5단계). "
  + "그래서 원칙을 셋 정했다. 전부 코드로 만든다(다시 만들 수 있어야 마음 놓고 고장 낸다). 주장마다 그것을 깨는 실험을 한다. 잰 것만 쓴다(추정은 추정이라고 쓴다).");
{
  const y = Y0 + 0.1, lw = 3.6, mw = 3.0, rw = CW - lw - mw - 0.8, h = 0.95, g = 0.22;
  txt("있다 (설치하면 보임)", { x: M, y, w: lw, h: 0.36, fontSize: 15, bold: true, color: TH.grey });
  txt("확인 방법", { x: M + lw + 0.4, y, w: mw, h: 0.36, fontSize: 15, bold: true, color: TH.grey });
  txt("된다 (해 봐야 앎)", { x: M + lw + mw + 0.8, y, w: rw, h: 0.36, fontSize: 15, bold: true, color: TH.grey });
  [["백업 작업 '성공'", "실제로 복원", "그 백업으로 되살아난다"], ["알림 규칙이 있다", "장애를 낸다", "원인 알림이 온다"], ["이중화 설정", "주 서버를 끈다", "대기 서버가 넘겨받는다"]]
    .forEach(([a, b, c], i) => {
      const yy = y + 0.5 + i * (h + g);
      node(M, yy, lw, h, a, null, { fill: TH.bg2, line: TH.line });
      node(M + lw + 0.4, yy, mw, h, b, null);
      node(M + lw + mw + 0.8, yy, rw, h, c, null, OK);
      arrow(M + lw, yy + h / 2, M + lw + 0.4, yy + h / 2); arrow(M + lw + 0.4 + mw, yy + h / 2, M + lw + mw + 0.8, yy + h / 2);
    });
  const py = y + 0.5 + 3 * (h + g) + 0.15, pw = (CW - 0.6) / 3;
  [["전부 코드로", "make up 한 줄 (DB 한 대 구조에서 확인)"], ["일부러 고장 낸다", "주장마다 깨는 실험"], ["잰 것만 쓴다", "추정은 추정이라고"]]
    .forEach(([t, s], i) => node(M + i * (pw + 0.3), py, pw, 0.95, t, s, { tp: 17, sp: 15, fill: TH.bg2, line: TH.bg2 }));
}

// ══ 5. 개념: RPO · RTO ══
slideP("개념 1: 피해는 '잃은 데이터'와 '멈춘 시간'으로 잰다",
  "재해 복구의 두 숫자다. RPO(Recovery Point Objective, 복구 시점 목표)는 장애 때 잃어도 되는 데이터의 양을 시간으로 잰 것이다. 마지막으로 안전하게 보관된 시점부터 장애 순간까지의 데이터가 사라진다. "
  + "RTO(Recovery Time Objective, 복구 시간 목표)는 서비스가 멈춰 있어도 되는 시간이다. 장애 순간부터 다시 쓸 수 있게 될 때까지다. "
  + "이 프로젝트에서 정한 목표는 '백업에서 되살릴 때 RPO 10초' 하나다(쓰기가 있으면 변경 기록을 늦어도 10초 안에 저장소로 넘기므로, archive_timeout=10). DB 서버 한 대를 잃는 경우는 동기 복제라 RPO가 0이다(대기 서버가 살아 있을 때). RTO 목표는 업무 기준이 없어 정하지 않았고 잰 값만 있다. "
  + "잃은 데이터를 재는 방법: 부하 도구가 '응답받은 주문'의 번호와 시각을 기록해 두고, 복구 뒤 DB에 남은 주문과 대조한다. 남지 않은 주문 중 가장 오래된 것부터 장애 순간까지가 잰 RPO다.");
{
  const y = Y0 + 1.1, x0 = M + 0.3, x1 = M + CW - 0.3, mid = M + 5.4, rec = M + 9.6;
  line(x0, y + 0.5, x1 - x0, 0, { arrow: true, width: 2 });
  txt("시간 →", { x: x1 - 1.0, y: y + 0.6, w: 1.0, h: 0.3, fontSize: 14, color: TH.grey });
  const tick = (x, lab, col) => { line(x, y + 0.15, 0, 0.7, { color: col || TH.dk2, width: 2.5 }); txt(lab, { x: x - 1.2, y: y - 0.45, w: 2.4, h: 0.5, fontSize: 16, bold: true, align: "center", color: col || TH.dk1 }); };
  tick(M + 2.4, "마지막 보관 시점"); tick(mid, "장애", TH.red); tick(rec, "다시 서비스");
  rect(M + 2.4, y + 1.15, mid - M - 2.4, 0.75, TH.redBg, TH.red);
  txt("RPO: 잃은 데이터", { x: M + 2.4, y: y + 1.15, w: mid - M - 2.4, h: 0.75, fontSize: 18, bold: true, align: "center", valign: "middle", color: TH.dk1 });
  rect(mid, y + 1.15, rec - mid, 0.75, TH.bg2, TH.grey);
  txt("RTO: 멈춘 시간", { x: mid, y: y + 1.15, w: rec - mid, h: 0.75, fontSize: 18, bold: true, align: "center", valign: "middle", color: TH.dk1 });
  const by = y + 2.35, bw = (CW - 0.4) / 2;
  node(M, by, bw, 1.15, "목표: 백업에서 되살릴 때 RPO 10초", "쓰기가 있으면 늦어도 10초 안에 저장소로", { ...OK, align: "left", tp: 18, sp: 15 });
  node(M + bw + 0.4, by, bw, 1.15, "재는 법: 응답받은 주문을 대조", "부하 도구의 기록 vs 복구 뒤 DB에 남은 주문", { align: "left", tp: 18, sp: 15 });
}

// ══ 6. 개념: 백업 세 겹과 시점 복구 ══
slideP("개념 2: 백업 + 변경 기록으로 원하는 순간에 되돌린다",
  "PostgreSQL은 데이터를 바꿀 때마다 그 내용을 먼저 변경 기록(WAL, Write-Ahead Log)에 적는다. 이 기록을 순서대로 다시 적용하면 어느 시점의 데이터든 다시 만들 수 있다. "
  + "그래서 백업은 세 겹이다. 전체 백업(일요일 02:00, 통째로), 변경분 백업(월~토 02:00, 바로 앞 백업과 달라진 부분만), 그리고 WAL(쓰기가 있으면 늦어도 10초 안에 저장소로). 도구는 WAL-G이고, 보내기 전에 암호화한다. "
  + "변경분은 바로 앞 백업에 이어 붙는 사슬이다(WALG_DELTA_MAX_STEPS=6). 목요일 시점으로 되살리려면 일요일 전체와 월 · 화 · 수 · 목 변경분이 모두 있어야 하고, 사슬 하나가 깨지면 그 뒤의 변경분 백업은 쓸 수 없고, 깨진 곳 앞의 백업에서 WAL을 길게 재생해야 한다(WAL은 가장 오래된 전체 백업 이후분을 보관하므로 데이터는 남지만 복구가 느려진다). 그래서 매일 밤 최신 백업을 실제로 되살려(16장) 사슬 전체를 확인한다. "
  + "되살릴 때는 사슬을 받은 뒤 WAL을 원하는 순간까지 재생한다. 이것이 시점 복구(PITR, Point-In-Time Recovery)다. 실수로 지운 경우 '지우기 직전'까지만 재생한다. "
  + "VM 디스크는 백업하지 않는다. 서버는 코드로 다시 만들 수 있고, 다시 만들 수 없는 것은 DB 데이터뿐이다. 각 서버의 설정 파일(/etc)은 Restic으로 매일 따로 백업한다.");
{
  const y = Y0 + 0.25, x0 = M + 1.9, x1 = M + CW - 0.2, span = x1 - x0;
  const lab = (t, yy) => txt(t, { x: M, y: yy, w: 1.8, h: 0.6, fontSize: 16, bold: true, color: TH.dk1, valign: "middle" });
  lab("전체 백업", y); lab("변경분", y + 0.8); lab("WAL", y + 1.6);
  rect(x0, y + 0.05, 1.2, 0.5, TH.dk2, null); txt("일요일", { x: x0, y: y + 0.05, w: 1.2, h: 0.5, fontSize: 15, color: "FFFFFF", align: "center", valign: "middle" });
  let px = x0 + 0.6, py = y + 0.55;
  ["월", "화", "수", "목"].forEach((d, i) => {
    const x = x0 + 1.55 + i * 1.35;
    rect(x, y + 0.85, 1.0, 0.5, TH.grey, null); txt(d, { x, y: y + 0.85, w: 1.0, h: 0.5, fontSize: 15, color: "FFFFFF", align: "center", valign: "middle" });
    arrow(i === 0 ? px : px, i === 0 ? py : y + 1.1, x, y + 1.1);
    px = x + 1.0;
  });
  txt("변경분은 바로 앞 백업에 이어 붙는 사슬", { x: x0 + 1.5, y: y + 0.1, w: 5, h: 0.4, fontSize: 14, color: TH.grey, valign: "middle" });
  for (let i = 0; i < 46; i++) rect(x0 + i * (span - 0.1) / 46, y + 1.68, 0.09, 0.44, TH.teal, null, { round: false });
  txt("쓰기가 있으면 늦어도 10초 안에", { x: x0, y: y + 2.18, w: 5, h: 0.32, fontSize: 14, color: TH.teal });
  const tx = x0 + span * 0.82;
  line(tx, y - 0.1, 0, 2.7, { color: TH.red, width: 2.5 });
  txt("실수로 삭제", { x: tx - 1.0, y: y + 2.55, w: 2.0, h: 0.35, fontSize: 15, bold: true, align: "center", color: TH.red });
  const by = y + 3.15;
  flow([["백업 사슬을 받는다", "일요일 전체 + 월~목 변경분", null], ["WAL을 다시 적용", "삭제 직전에서 멈춘다", null], ["지우기 전 상태로 서비스", "시점 복구(PITR)", OK]], by, 1.05, { tp: 17, sp: 15 });
}

// ══ 7. 개념: 복제와 자동 전환 ══
slideP("개념 3: DB가 두 대면 한 대가 죽어도 이어받는다",
  "백업에서 되살리는 동안은 서비스가 멈춘다. 그래서 DB를 두 대로 두고, 주 서버의 변경 기록을 대기 서버로 계속 흘려보낸다(복제). "
  + "비동기 복제는 주 서버가 기록하자마자 '접수됨'이라고 답하고 대기 서버로는 나중에 보낸다. 빠르지만, 보내기 전에 주 서버가 죽으면 그만큼 잃는다. 동기 복제는 대기 서버가 받았다고 확인한 뒤에 답한다. 잃지 않지만 느리다. "
  + "주 서버가 죽었는지는 누가 판단하나? Patroni가 각 DB 옆에서 돌고, 주 서버는 etcd(세 대가 다수결로 기록을 지키는 저장소)에 '내가 주 서버'라는 임대를 계속 연장한다. 30초(TTL) 동안 연장이 없으면 임대가 풀리고 대기 서버가 넘겨받는다. "
  + "etcd가 세 대인 이유: '누가 주 서버인가'를 다수결로 정하려면 홀수가 필요하다. 다만 etcd는 주인을 정할 뿐, 옛 주 서버가 쓰기를 멈추게 하지는 못한다. 그 일은 Patroni가 스스로 물러나거나, 멈춘 Patroni를 강제로 재시작시키는 watchdog이 한다. "
  + "이 프로젝트는 watchdog을 꺼 두었고, 그래서 Patroni만 멈추면 쓰기 가능한 DB가 두 대가 된다(split-brain). 실제로 일으켜 봤다(결함 4). 운영 설정은 동기 복제지만, 대기 서버가 죽으면 잠시 멈춘 뒤 비동기로 내려가 한 대로 계속 쓴다(강등 허용).");
{
  const y = Y0 + 0.2, bw = (CW - 0.5) / 2, h = 2.3;
  const panel = (x, head, k, steps) => {
    rect(x, y, bw, h, k.fill, k.line, { lw: 1.25 });
    txt(head, { x: x + 0.25, y: y + 0.15, w: bw - 0.5, h: 0.4, fontSize: 18, bold: true, color: TH.dk1 });
    steps.forEach((s, i) => txt(s, { x: x + 0.25, y: y + 0.7 + i * 0.5, w: bw - 0.5, h: 0.42, fontSize: 16, color: TH.dk2 }));
  };
  panel(M, "비동기: 먼저 답하고 나중에 보냄", NG, ["① 주 서버에 기록", "② '접수됨' 응답", "③ 대기 서버로 전송 ← 이 전에 죽으면 잃음"]);
  panel(M + bw + 0.5, "동기: 받았다는 확인 뒤에 답함", OK, ["① 주 서버에 기록", "② 대기 서버가 받았다고 확인", "③ '접수됨' 응답 → 잃지 않음, 대신 느림"]);
  const fy = y + h + 0.35;
  flow([["주 서버가 임대 연장", "etcd 3대에 '내가 주 서버'", null], ["연장이 끊김", "30초(TTL) 지나면 임대 풀림", NG], ["대기 서버가 승격", "새 주 서버로 쓰기를 받음", OK]], fy, 1.1, { tp: 17, sp: 15 });
  txt("주의: etcd는 주인을 정할 뿐, 옛 주 서버를 멈추지는 못한다 (watchdog 꺼짐 → 결함 4)", { x: M, y: fy + 1.25, w: CW, h: 0.36, fontSize: 15, color: TH.red });
}

// ══ 8. 개념: 관측과 알림 ══
slideP("개념 4: 감시는 지표 · 로그 · 알림 세 갈래다",
  "지표는 일정 간격으로 재는 숫자다(DB가 살아 있나, 마지막 백업이 언제 끝났나, 오류 비율). VictoriaMetrics가 15초마다 모든 서버에서 모은다. "
  + "로그는 일어난 일의 기록이다(누가 비밀 파일을 읽었나, 어떤 요청이 실패했나). OpenSearch에 모으고, 감사 기록은 auditd가 남긴다. "
  + "알림은 지표에 조건을 걸어 사람을 부르는 것이다(vmalert가 규칙을 평가하고 Alertmanager가 묶어서 보낸다). 화면은 Grafana다. "
  + "좋은 알림은 '원인 하나에 통지 하나'다. DB가 멈추면 웹 오류, 상태 점검 실패도 함께 울리는데, 다 보내면 사람은 같은 장애를 다섯 번 보고 엉뚱한 곳부터 본다. 그래서 원인 알림이 울리면 그 증상 알림은 누른다(억제).");
{
  const y = Y0 + 0.2;
  const srcW = 2.6;
  ["웹 2 · LB", "DB 2", "백업 저장소"].forEach((t, i) => node(M, y + i * 1.05, srcW, 0.85, t, null, { fill: TH.bg2, line: TH.line }));
  const cx = M + srcW + 0.7, cw = 3.3;
  node(cx, y, cw, 1.3, "지표 (숫자)", "VictoriaMetrics · 15초마다", { tp: 17, sp: 14 });
  node(cx, y + 1.6, cw, 1.3, "로그 · 감사 기록", "OpenSearch · auditd", { tp: 17, sp: 14 });
  [0, 1, 2].forEach((i) => { arrow(M + srcW, y + i * 1.05 + 0.42, cx, y + 0.65); arrow(M + srcW, y + i * 1.05 + 0.42, cx, y + 2.25, { color: TH.grey, width: 1 }); });
  const ax = cx + cw + 0.7, aw = 2.6;
  node(ax, y, aw, 1.3, "규칙 평가", "vmalert", { tp: 17, sp: 14 });
  arrow(cx + cw, y + 0.65, ax, y + 0.65);
  const nx = ax + aw + 0.6, nw = CW - (nx - M);
  node(nx, y, nw, 1.3, "알림", "Alertmanager\n묶기 · 억제", { ...OK, tp: 17, sp: 14 });
  arrow(ax + aw, y + 0.65, nx, y + 0.65);
  node(ax, y + 1.6, aw + 0.6 + nw, 1.3, "화면: Grafana", "운영 현황 · 로그 대시보드", { fill: TH.bg2, line: TH.line, tp: 17, sp: 14 });
  const by = y + 3.25;
  rect(M, by, CW, 0.95, TH.bg2, null);
  txt("좋은 알림 = 원인 하나에 통지 하나 (DB가 멈추면 'DB 꺼짐'만 보내고 웹 오류 · 상태 점검 실패는 누른다)", { x: M + 0.3, y: by, w: CW - 0.6, h: 0.95, fontSize: 17, bold: true, color: TH.dk1, valign: "middle" });
}

// ══ 9. 인프라 구조 ══
PART = "인프라";
slideP("가정한 인프라: 물리 서버 한 대 안에 VM 7대, 네트워크 2개",
  "KVM(리눅스 커널의 가상화 기능) 위에 VM 7대를 둔다. 모두 Terraform이 만들고 Ansible이 설정한다. "
  + "서비스 네트워크(192.168.80.0/24): 로드밸런서 1대(HAProxy: 웹 요청 :80, DB 연결 :5432 둘 다의 입구), 웹 서버 2대(Nginx + Flask 주문 앱), DB 2대(PostgreSQL 16 + Patroni, 주 · 대기), 백업 저장소 1대(Ceph, S3 방식, 한 VM 안 OSD 3개에 3중 복제, 물리 디스크는 하나), 감시 서버 1대(지표 · 로그 · 알림 · 화면). etcd 세 대는 DB 두 대와 감시 서버에 함께 있다. "
  + "복구 검증 네트워크(192.168.81.0/24)는 외부 · 운영망과 끊겨 있다. 복구 검증 VM은 매일 밤 여기 만들어졌다 지워지고, 물리 서버가 검증하는 동안만 저장소로 가는 통로(SSH 역방향 터널)를 연다. 통로 자체는 읽기 전용이 아니고, 복원 VM이 쓰는 계정이 버킷 정책으로 읽기만 허용된다. 복호화 키는 검증 중에만 VM 안에 있고 VM째 지워진다. 검증이 운영 DB를 건드릴 길을 없애기 위해서다. "
  + "가장 큰 한계는 전부 한 물리 서버 안에 있다는 것이다.");
{
  rect(M, Y0, 9.3, 4.75, "FFFFFF", TH.line, { round: false });
  txt("서비스 네트워크 192.168.80.0/24", { x: M + 0.15, y: Y0 + 0.08, w: 6, h: 0.32, fontSize: 14, color: TH.grey });
  const y1 = Y0 + 0.55;
  node(M + 0.2, y1 + 0.5, 1.9, 1.3, "로드밸런서", "HAProxy\n:80 · DB :5432", { tp: 16, sp: 14 });
  node(M + 2.6, y1, 1.75, 0.95, "웹 1", "Nginx + 앱", { tp: 16, sp: 14 });
  node(M + 2.6, y1 + 1.3, 1.75, 0.95, "웹 2", "Nginx + 앱", { tp: 16, sp: 14 });
  node(M + 4.85, y1, 2.1, 0.95, "주 DB", "PostgreSQL · Patroni", { tp: 16, sp: 13 });
  node(M + 4.85, y1 + 1.3, 2.1, 0.95, "대기 DB", "동기 복제", { tp: 16, sp: 14 });
  arrow(M + 2.1, y1 + 1.15, M + 2.6, y1 + 0.47); arrow(M + 2.1, y1 + 1.15, M + 2.6, y1 + 1.77);
  arrow(M + 4.35, y1 + 0.47, M + 4.85, y1 + 0.47); arrow(M + 4.35, y1 + 1.77, M + 4.85, y1 + 0.7);
  arrow(M + 5.9, y1 + 0.95, M + 5.9, y1 + 1.3);
  node(M + 7.4, y1, 1.75, 2.25, "백업 저장소", "Ceph S3\n3중 복제\n(물리 디스크 1개)", { tp: 16, sp: 14 });
  arrow(M + 6.95, y1 + 0.47, M + 7.4, y1 + 0.6);
  node(M + 0.2, y1 + 2.65, 6.75, 0.95, "감시 서버", "VictoriaMetrics · Alertmanager · OpenSearch · Grafana", { fill: TH.bg2, line: TH.line, tp: 16, sp: 14 });
  txt("etcd 3대 = DB 2대 + 감시 서버", { x: M + 0.2, y: y1 + 3.7, w: 6.75, h: 0.32, fontSize: 14, color: TH.grey });
  const rx = M + 9.7, rw = CW - 9.7;
  rect(rx, Y0, rw, 2.75, "FFFFFF", TH.grey, { dash: true, round: false });
  txt("격리망 .81.0/24", { x: rx + 0.12, y: Y0 + 0.08, w: rw - 0.2, h: 0.32, fontSize: 13, color: TH.grey });
  node(rx + 0.2, Y0 + 0.55, rw - 0.4, 1.95, "복구 검증 VM", "매일 밤 생성\n되살려 비교\n끝나면 삭제", { ...OK, tp: 16, sp: 14 });
  node(rx, Y0 + 3.3, rw, 1.45, "검증 동안만 통로", "읽기만 허용된\n복원 계정", { tp: 16, sp: 14 });
  arrow(rx + rw / 2, Y0 + 3.3, rx + rw / 2, Y0 + 2.75);
  line(M + 8.275, y1 + 2.25, 0, Y0 + 4.0 - (y1 + 2.25));
  line(M + 8.275, Y0 + 4.0, rx - (M + 8.275), 0, { arrow: true });
  source("물리 서버: 6코어 · 메모리 31GB · Ubuntu 24.04 · KVM/libvirt. 전부 한 대 안에 있다는 것이 가장 큰 한계");
}

// ══ 10. 기술 스택의 역할 ══
slideP("기술마다 맡은 일: 만들고, 서비스하고, 지키고, 지켜본다",
  "기술을 네 줄로 나눴다. 만든다: Terraform이 VM과 네트워크를 만들고(cloud-init이 첫 부팅 설정), Ansible이 그 안의 모든 설정 · 서비스 · 보안 강화를 맡는다. 같은 명령을 다시 돌려도 바뀌는 게 없어야 한다(멱등성, make check로 확인). "
  + "서비스한다: HAProxy가 웹 요청을 두 웹 서버로 나누고, DB 연결은 지금의 주 서버로 보낸다(1초마다 Patroni에 '너 주 서버냐'고 묻는다). Nginx와 Flask가 주문을 받고, PostgreSQL 16이 저장한다. "
  + "지킨다: Patroni + etcd가 자동 전환을, WAL-G가 DB 백업 · 시점 복구를, Restic이 각 서버의 설정 파일 백업을, Ceph RGW가 그 모두를 받는 S3 방식 저장소를 맡는다. "
  + "지켜본다: VictoriaMetrics(지표), vmalert + Alertmanager(알림), OpenSearch(로그), auditd(누가 비밀 파일을 읽었나), Grafana(화면).");
{
  const rows = [
    ["만든다", [["Terraform", "VM · 네트워크 생성"], ["Ansible", "설정 · 배포 · 보안 강화"], ["cloud-init", "첫 부팅 설정"]]],
    ["서비스한다", [["HAProxy", "웹 분산 · 주 DB로 연결"], ["Nginx + Flask", "주문 받기"], ["PostgreSQL 16", "주문 저장"]]],
    ["지킨다", [["Patroni + etcd", "자동 전환"], ["WAL-G", "DB 백업 · 시점 복구"], ["Restic", "설정 파일 백업"], ["Ceph RGW", "백업 저장소(S3)"]]],
    ["지켜본다", [["VictoriaMetrics", "지표"], ["vmalert · Alertmanager", "알림"], ["OpenSearch", "로그"], ["auditd · Grafana", "감사 · 화면"]]],
  ];
  const lw = 1.9, rh = 1.08, g = 0.12, y0 = Y0 + 0.05;
  rows.forEach(([lab, items], i) => {
    const y = y0 + i * (rh + g);
    node(M, y, lw, rh, lab, null, { ...(i === 2 ? OK : {}), fill: i === 2 ? TH.tealBg : TH.bg2, line: i === 2 ? TH.teal : TH.line, tp: 18 });
    const n = 4, iw = (CW - lw - 0.2 - 0.15 * (n - 1)) / n;
    items.forEach(([t, s], j) => node(M + lw + 0.2 + j * (iw + 0.15), y, iw, rh, t, s, { tp: 16, sp: 14 }));
  });
}

// ══ 11. 왜 이 기술인가 ══
slideP("왜 이 기술인가: 고른 것과 버린 것",
  "고른 것마다 버린 대안이 있다. Proxmox 대신 KVM + libvirt: Proxmox를 쓰려면 서버 위에 가상화를 한 겹 더 얹어야 해서 서비스 VM에 쓸 자원이 모자랐다. "
  + "MinIO 대신 Ceph RGW: 계획은 MinIO였는데 공식 배포 서버가 410 Gone을 돌려줬고 보안 업데이트가 끊겨 있었다. 모든 백업이 모이는 곳이라 바꿨다. 백업 도구와 저장소를 S3 API로만 이어 둬서 저장소만 갈아 끼웠다(트러블슈팅 002). "
  + "repmgr 대신 Patroni: repmgr도 repmgrd로 자동 전환을 하지만, Patroni는 합의 저장소(etcd)의 리더 임대로 주인을 정하고 REST 상태 점검(/primary)을 HAProxy에 바로 붙일 수 있다. 대신 이 프로젝트는 watchdog을 꺼 옛 주 서버를 멈추는 장치가 비어 있다(결함 4). "
  + "Prometheus 대신 VictoriaMetrics 한 덩어리: VM 몇 대 규모에서 수집기를 따로 둘 이유가 없었다. "
  + "Nginx 대신 HAProxy: Nginx 오픈소스판은 실행 중에 API로 서버 한 대를 빼는 기능이 없어 설정을 고치고 다시 읽혀야 한다. HAProxy는 런타임 명령으로 한 대씩 비운다. VM 이미지 백업은 하지 않았다: VM은 코드로 다시 만들 수 있다.");
{
  table([["필요한 것", 3.0], ["고른 것", 2.6], ["버린 것", 2.4], ["이유", CW - 8.0]], [
    ["가상화", "KVM + libvirt", "Proxmox", "한 겹 더 얹으면 자원 부족"],
    ["백업 저장소", "Ceph RGW", "MinIO", "배포 중단 · 보안 업데이트 끊김"],
    ["자동 전환", "Patroni + etcd", "repmgr", "임대로 주인 결정 · LB와 바로 연동"],
    ["지표 수집", "VictoriaMetrics", "Prometheus", "이 규모에선 하나로 충분"],
    ["웹 분산", "HAProxy", "Nginx(오픈소스)", "실행 중 API로 서버 빼기 없음"],
    ["무엇을 백업", "DB 데이터만", "VM 이미지", "VM은 코드로 다시 만든다"],
  ], { y: Y0 + 0.05, rh: 0.68, bold: [0, 1], color: (r, j) => (j === 2 ? TH.grey : null), hl: () => ({ x: M + 3.0, w: 2.6, fill: TH.tealBg }) });
}

// ══ 12. 평상시 흐름 ══
slideP("평상시: 주문은 두 DB에 기록된 뒤에 응답한다",
  "주문 한 건이 지나는 길이다. ① 고객 요청이 로드밸런서(:80)로 온다. ② 로드밸런서가 살아 있는 웹 서버 한 대로 보낸다(상태 점검 /healthz로 죽은 서버는 뺀다). ③ 앱은 DB에도 로드밸런서(:5432)를 거쳐 붙고, 로드밸런서는 지금의 주 서버로 보낸다. "
  + "④ 주 서버는 기록하고 대기 서버가 받았다는 확인을 기다린다(동기 복제). ⑤ 그 뒤에 '접수됨'을 응답한다. "
  + "대기 서버가 죽으면 43.5초 멈춘 뒤 비동기로 내려가 한 대로만 응답한다(강등 허용). 그동안의 '접수됨'은 한 대에만 있다. 같은 시각 뒤편에서: 주 서버는 쓰기가 있으면 변경 기록(WAL)을 늦어도 10초 안에 백업 저장소로 넘긴다. 매일 02:00에 전체 또는 변경분 백업, 03:00에 모든 서버의 설정 파일 백업, 04:30에 복구 검증, 05:30에 드리프트 점검이 돈다(모두 한국 시각). 감시 서버는 15초마다 모든 서버를 잰다.");
{
  const y = Y0 + 0.15, h = 1.25;
  flow([["고객", "주문 요청", { fill: TH.bg2, line: TH.line }], ["로드밸런서", ":80 → 웹", null], ["웹 서버", "주문 앱", null], ["로드밸런서", ":5432 → 주 DB", null], ["주 DB", "기록", null], ["대기 DB", "받았다고 확인", OK]], y, h, { gap: 0.3, tp: 16, sp: 14 });
  txt("응답은 대기 DB의 확인이 온 뒤에 ('접수됨' = 두 대에 있음, 대기 서버가 살아 있을 때)", { x: M, y: y + h + 0.12, w: CW, h: 0.36, fontSize: 15, color: TH.teal, align: "right" });
  const by = y + h + 0.75;
  txt("뒤편에서 늘 도는 일", { x: M, y: by, w: 5, h: 0.38, fontSize: 17, bold: true, color: TH.dk1 });
  const items = [["WAL → 저장소", "쓰기 있으면 10초 안"], ["DB 백업", "02:00 일 전체 · 평일 변경분"], ["설정 파일 백업", "03:00 모든 서버"], ["복구 검증", "매일 밤 격리 VM"], ["드리프트 점검", "매일 밤 코드와 비교"], ["감시", "15초마다 모든 서버"]];
  const iw = (CW - 0.15 * 5) / 6;
  items.forEach(([t, s], i) => node(M + i * (iw + 0.15), by + 0.5, iw, 1.3, t, s, { fill: TH.bg2, line: TH.line, tp: 15, sp: 14 }));
}

// ══ 13. 재해 범위와 대응 수단 ══
PART = "재해 복구";
slideP("재해 범위별 대응: 무엇을 잃느냐에 따라 되살리는 수단이 다르다",
  `잃는 것의 크기로 나눴다. 오른쪽 '잰 구성' 열이 중요하다. 12/4 이전에는 DB가 한 대였고, 그때 잰 값과 지금 구성(DB 두 대, 동기 복제)에서 잰 값이 섞여 있다. `
  + `DB 서버 하나를 통째로 잃으면 대기 서버가 자동으로 넘겨받는다(운영 설정에서 손실 0, ${f1(crashS.write_outage_seconds)}초, 1회). DB 데이터 디스크를 잃으면 백업 + WAL로 최신까지 되살린다. 이 값(${rng(rpo)}초)은 DB 한 대 구조에서 잰 것이고, 지금 구성에서는 대기 서버 승격으로 먼저 대응하며 따로 재지 않았다. `
  + `누가 실수로 지우면 복제가 실수까지 복사하므로(2초 뒤 대기 서버에서도 사라졌다) 시점 복구로 지우기 직전으로 돌아간다. 설정 파일이 깨지면 Restic 명령 한 줄로 그 파일을 되살린다(알림은 울리지 않았고 스크립트가 감지). 저장소의 OSD 하나를 멈추면 Ceph의 다른 사본 두 개로 백업과 검증이 계속됐다(디스크 교체 · 재복제는 해 보지 않음). `
  + `아래 세 줄은 해 보지 않았거나 막을 수단이 없다. 백업 서버나 물리 서버 자체를 잃으면 백업도 같이 잃는다. 암호화 키는 틀린 키로 복원이 실패하는 것만 확인했고 키 사본 절차가 없다. 운영 계정에 지우기 권한이 있고 객체 잠금이 꺼져 있어 백업 삭제를 막지 못한다.`);
{
  table([["잃는 것", 2.55], ["되살리는 수단", 3.15], ["자동/수동", 1.35], ["잰 결과", 2.75], ["잰 구성", CW - 9.8]], [
    ["DB 서버 하나", "대기 서버 자동 승격", "자동", `손실 0 · ${f1(crashS.write_outage_seconds)}초`, "DB 2대 · 동기 · 1회", "ok"],
    ["DB 데이터 디스크", "백업 + WAL로 최신까지", "수동 1줄", `잃은 데이터 ${rng(rpo)}초`, "DB 1대 · 6회", "ok"],
    ["실수로 전체 삭제", "삭제 직전으로 시점 복구", "수동 1줄", `손실 0 / ${del9.acked_before_boundary}건`, "DB 2대 · 5GB · 1회", "ok"],
    ["설정 파일", "Restic에서 그 파일만", "수동 1줄", "9.6~12.2초", "DB 1대 · 각 2회", "ok"],
    ["저장소 OSD 하나", "Ceph의 다른 사본 2개", "자동", "백업 · 검증 계속", "한 VM 안 · 1회", "ok"],
    ["백업 · 물리 서버", "없음 (떨어진 사본 없음)", "—", "해 보지 않음", "—", "ng"],
    ["암호화 키 분실", "없음 (키 사본 절차 없음)", "—", "틀린 키 실패만", "—", "ng"],
    ["백업 삭제", "없음 (지울 수 있음)", "—", "막는 장치 없음", "—", "ng"],
  ], { y: Y0 + 0.02, rh: 0.53, pt: 15, bold: [0, 3], color: (r, j) => (j === 3 ? (r[5] === "ok" ? TH.teal : TH.red) : j === 4 ? TH.grey : null),
       hl: (r) => ({ x: M + 7.05, w: 2.75, fill: r[5] === "ok" ? TH.tealBg : TH.redBg }) });
  source("수동 1줄 = 플레이북 또는 restic 명령 한 번 · DB 1대 = 12/4 이전 구조 · 설정 파일은 보고서 5.12절");
}

// ══ 14. 복구 흐름 A: 자동 전환 ══
slideP(`실제 흐름 1: 주 DB 전원을 뽑으면 ${f1(crashS.write_outage_seconds)}초 뒤 돌아온다`,
  `12/4, 운영 설정(동기 복제 · TTL 30)에서 초당 20건의 주문을 넣으면서 주 DB 서버 VM의 전원을 강제로 껐다(실행 20261204-051148, 1회). 시각은 전원을 끈 순간이 0초다. `
  + `+${f1(LB_DROP)}초: 로드밸런서가 응답 없는 옛 주 서버를 연결 대상에서 뺀다(1초마다 Patroni에 '주 서버냐'고 묻는다, 0.5초 간격 기록). +${f1(tS("t_new_primary"))}초: etcd의 임대(TTL 30초)가 풀려 대기 서버가 승격한다. +${f1(LB_ADD)}초: 로드밸런서가 새 주 서버를 넣는다. +${f1(crashS.write_outage_seconds)}초: 주문이 다시 성공한다(첫 실패 → 다시 성공). `
  + `응답받은 주문 중 잃은 것은 0건이다. 쓰기 중단의 대부분은 '정말 죽었나'를 기다리는 30초다. 비동기로 같은 실험을 두 번 했을 때는 ${asyncRange}초, 손실 0이었다. 비동기의 손실 0은 마침 복제 지연이 거의 없었기 때문이지 보장이 아니다(고립 실험에서 83건을 잃었다, 21장). `
  + `TTL을 10초로 줄이면 깨끗한 망에서 24.2초였다. 하지만 패킷이 40% 빠지는 망에서 TTL 10은 불필요한 전환(+63.3초 승격)을 일으키면서도 쓰기 중단이 줄지 않아(68.7초, TTL 30은 전환 없이 64.5초) 30초를 유지했다.`);
{
  const lanes = ["주 DB", "로드밸런서", "etcd · Patroni", "대기 DB", "주문"];
  const x0 = M + 2.2, x1 = M + CW - 0.3, tmax = 42, sx = (t) => x0 + (x1 - x0) * t / tmax, y0 = Y0 + 0.3, lh = 0.68;
  txt("장애 = 0초", { x: x0 - 0.5, y: Y0 - 0.12, w: 2, h: 0.3, fontSize: 13, color: TH.grey });
  lanes.forEach((l, i) => { txt(l, { x: M, y: y0 + i * lh, w: 2.1, h: lh - 0.1, fontSize: 16, bold: true, color: TH.dk1, valign: "middle" }); hline(M, y0 + (i + 1) * lh - 0.05, CW, TH.line, 0.5); });
  const ev = (t, lane, lab, k, left) => {
    const x = sx(t);
    rect(x - 0.08, y0 + lane * lh + 0.16, 0.16, 0.3, (k || {}).line || TH.dk2, null, { round: false });
    txt(lab, { x: left ? x - 3.35 : x + 0.15, y: y0 + lane * lh + 0.04, w: 3.2, h: 0.55, fontSize: 15, color: TH.dk1, valign: "middle", align: left ? "right" : "left" });
  };
  ev(0, 0, "0초 전원 끔", NG);
  ev(LB_DROP, 1, `+${f1(LB_DROP)}초 옛 주 서버를 뺌`);
  ev(LB_ADD, 1, `+${f1(LB_ADD)}초 새 주 서버를 넣음`, null, true);
  rect(sx(0.2), y0 + 2 * lh + 0.19, sx(tS("t_new_primary")) - sx(0.2) - 0.1, 0.26, TH.bg2, TH.grey, { lw: 0.75 });
  txt("임대가 풀리길 기다림 (TTL 30초)", { x: sx(4), y: y0 + 2 * lh + 0.16, w: 4.5, h: 0.32, fontSize: 14, color: TH.dk2, valign: "middle" });
  ev(tS("t_new_primary"), 3, `+${f1(tS("t_new_primary"))}초 승격`, OK, true);
  rect(sx(0), y0 + 4 * lh + 0.19, sx(crashS.write_outage_seconds) - sx(0), 0.26, TH.redBg, TH.red, { lw: 0.75 });
  txt(`쓰기 멈춤 ${f1(crashS.write_outage_seconds)}초 (첫 실패 → 다시 성공)`, { x: sx(6), y: y0 + 4 * lh + 0.16, w: 5.5, h: 0.32, fontSize: 14, bold: true, color: TH.red, valign: "middle" });
  ev(crashS.write_outage_seconds, 4, "다시 성공", OK, true);
  const by = y0 + 5 * lh + 0.22, bw = (CW - 0.6) / 3;
  [["잃은 주문 (응답받은 것 중)", "0건", OK], ["비동기로 2회 했을 때", `${asyncRange}초 · 손실 0`, GR], ["쓰기 멈춤의 대부분", "'죽었나' 기다리는 30초", GR]]
    .forEach(([a, b, k], i) => node(M + i * (bw + 0.3), by, bw, 0.95, b, a, { ...k, tp: 18, sp: 14 }));
}

// ══ 15. 복구 흐름 B: 실수 삭제 → 시점 복구 ══
slideP("실제 흐름 2: 누가 주문을 전부 지우면, 지우기 직전으로 되돌린다",
  `12/4, 5GB DB에서 초당 5건(웹 서버에 직접)의 주문을 넣으며 주문 테이블을 통째로 지웠다(실행 20261204-035646). 복제는 실수까지 복사해서 2초 뒤 대기 서버에서도 사라졌다. 이중화로는 막을 수 없는 사고다. `
  + `운영자가 ansible-playbook pitr-restore.yml -e target_time=<삭제 직전>을 한 번 실행하면 다섯 단계가 돈다. ① 확인: 시각 형식, 쓸 백업, 저장소의 마지막 WAL(아무것도 바꾸지 않음). ② 대기 서버부터 멈추고(주 서버를 먼저 멈추면 대기 서버가 승격해 버린다) etcd의 클러스터 기록을 지운다. `
  + `③ 주 서버의 데이터 디렉터리를 옆으로 옮기고(지우지 않음), WAL-G로 백업을 받아 삭제 직전까지 WAL을 재생한다. ④ Patroni를 다시 켜면 넘겨받고, 로드밸런서가 찾아 서비스가 돌아온다. ⑤ 나머지 서버는 새 주 서버의 복사본으로 대기 서버가 된다. `
  + `결과: 삭제 전에 응답받은 ${del9.acked_before_boundary}건은 하나도 잃지 않았다. 삭제부터 다시 성공까지 ${f1(del9.measured_rto_seconds)}초(그중 서비스가 실제로 멈춘 시간 ${f1(del9.service_outage_seconds)}초). 대가: ${del9.acked_missing_total}건이 함께 사라졌다. 삭제 뒤에 받은 주문 ${del9.acked_after_boundary_discarded_by_design}건은 시점 복구가 설계상 버리는 것이고, 나머지 ${del9.acked_missing_after_recover_start}건은 복구를 시작한 뒤에도 쓰기를 막지 않아 응답했다가 사라진 것이다. 복구 첫 단계에서 입구의 쓰기를 먼저 막아야 한다(다음 할 일). 은행이라면 클러스터 전체를 되돌리기 전에, 옆에 복원해 지워진 테이블만 되살리는 방법을 먼저 검토한다. 이 비교는 하지 않았다.`);
{
  const y = Y0 + 0.1, h = 1.55;
  flow([["확인", "백업 · 마지막 WAL\n아무것도 안 바꿈", null], ["클러스터 멈춤", "대기 서버부터\netcd 기록 지움", null], ["복원 · 재생", "WAL-G로 받아\n삭제 직전까지", null], ["넘겨받기", "Patroni 재시작\n로드밸런서가 찾음", OK], ["대기 서버 재생성", "새 주 서버를\n복사", null]], y, h, { gap: 0.25, tp: 16, sp: 14 });
  txt("운영자: ansible-playbook pitr-restore.yml -e target_time=<삭제 직전>   (한 줄)", { x: M, y: y + h + 0.15, w: CW, h: 0.36, fontSize: 15, color: TH.dk2 });
  const by = y + h + 0.75, bw = (CW - 0.6) / 3;
  [[`삭제 전 응답 ${del9.acked_before_boundary}건`, "손실 0건", OK], ["삭제 → 다시 성공", `${f1(del9.measured_rto_seconds)}초`, GR], ["대가: 삭제 뒤 365 + 복구 중 응답 24", `${del9.acked_missing_total}건 함께 사라짐`, NG]]
    .forEach(([a, b, k], i) => node(M + i * (bw + 0.3), by, bw, 1.35, b, a, { ...k, tp: 22, sp: 15 }));
  source("5GB(2,600만 행) · 초당 5건(웹 서버 직결) · 1회 · 사람이 삭제를 알아채는 시간은 빼고 잼");
}

// ══ 16. 매일 복구 검증 ══
slideP("증거: 매일 밤 백업을 격리 VM에 실제로 되살린다",
  `백업이 있다는 것과 되살아난다는 것은 다르다. 그래서 매일 밤 자동으로 확인한다(make restore-verify, 호스트 타이머). ① 격리 네트워크에 새 VM을 만든다. ② 운영 DB에 그 날의 표식 한 줄을 넣고, 비교할 기준값(행 수, 내용 요약값)을 적는다. `
  + `③ 저장소에서 최신 백업과 WAL을 받아 되살린다. ④ 여섯 가지를 대조한다: 표식이 있나, 행 수가 같나, 내용 요약값이 같나, 각 행의 체크섬이 맞나, 물리 구조 검사(pg_amcheck), 복원본이 운영 백업 저장소에 쓰지 않게 막혔나. ⑤ VM을 지우고 결과를 남긴다(실패하면 알림). `
  + `${rv.length}회 실행 중 정상 ${rvNormal.length}회 모두 통과(12/1~12/4의 대부분은 개발 중 손으로 돌린 것이고, 12/2 밤부터 매일 04:30(한국 시각)에 자동으로 ${rvSched.length}회 돌았다). 검증 자체를 믿을 수 있는지 보려고 ${rvTamper.length}회는 복원본의 행 하나를 일부러 바꿨고 모두 '실패'로 잡았다. 5GB에서 내려받아 쓰기 가능까지 ${rng(rvBig.map((r) => r.writable))}초, 전체 약 2분 40초. `
  + `한계: 12/4 이후 운영 DB에 새 주문이 들어오지 않아 매일 같은 ${n0(rvLast.rows)}행을 되살렸다.`);
{
  const y = Y0 + 0.05, h = 1.25;
  flow([["격리 VM 생성", "외부와 끊긴 망", null], ["표식 넣기", "운영 DB 기준값", null], ["되살리기", "최신 백업 + WAL", null], ["6가지 대조", "표식 · 행 수 · 내용\n체크섬 · 구조 · 보호", OK], ["VM 삭제", "결과 기록 · 알림", null]], y, h, { gap: 0.25, tp: 16, sp: 13 });
  const days = [...new Set(rv.map((r) => r.day))];
  const ty = y + h + 0.45, gap = 0.05, dayGap = 0.3, minDay = 0.62;  // 12/1~12/4 앞부분은 개발 중 손으로 돌린 실행
  const span = (c) => days.reduce((a, d) => a + Math.max(rv.filter((r) => r.day === d).length * (c + gap) - gap, minDay), 0) + dayGap * (days.length - 1);
  let cell = 0.32; while (span(cell) > CW && cell > 0.1) cell -= 0.005;
  txt(`실행 ${rv.length}회 (칸 하나 = 1회, 주황 = 일부러 망친 복원본을 '실패'로 잡음, 매일 밤 자동 ${rvSched.length}회 · 5GB ${rvBig.length}회)`, { x: M, y: ty, w: CW, h: 0.34, fontSize: 15, bold: true, color: TH.dk1 });
  let x = M;
  days.forEach((d) => {
    const runs = rv.filter((r) => r.day === d);
    runs.forEach((r, i) => rect(x + i * (cell + gap), ty + 0.45, cell, 0.5, r.fault ? TH.redBg : TH.tealBg, r.fault ? TH.red : TH.teal, { lw: 1 }));
    const w = Math.max(runs.length * (cell + gap) - gap, minDay);
    txt(`12/${Number(d)}`, { x, y: ty + 1.0, w, h: 0.3, fontSize: 13, align: "center", color: TH.grey });
    x += w + dayGap;
  });
  const sy = ty + 1.45, sw = (CW - 0.6) / 3;
  [[`정상 ${rvNormal.length}회 모두 통과`, `망친 ${rvTamper.length}회 모두 잡음`, OK], [`${rng(rvBig.map((r) => r.writable))}초`, "5GB 복원 → 쓰기 가능", GR], ["새 데이터 없음", "12/4 이후 같은 행 수", NG]]
    .forEach(([a, b, k], i) => node(M + i * (sw + 0.3), sy, sw, 0.9, a, b, { ...k, tp: 18, sp: 14 }));
}

// ══ 16b. 키와 권한 ══
slideP("키와 권한: 백업은 암호문으로 두고, 키는 필요한 서버에만 둔다",
  "누가 무엇에 닿는지를 그렸다. 키 원본은 물리 서버의 ansible/.secrets/ 한 곳에 평문 파일로 있다(권한 600, git 제외). Ansible이 필요한 서버에만 나눠 준다. "
  + "WAL-G 키는 DB 서버에만(/etc/wal-g, 0640), Restic 암호는 모든 VM에(/etc/restic, 0600), 읽기만 허용된 복원 계정과 키는 복구 검증 VM에 검증하는 동안만 간다. 저장소에는 암호문만 있다. 백업 계정은 용도별로 나뉜다(DB 백업 walg ↔ 설정 백업 restic, 서로의 버킷에 못 닿음). "
  + "못 지키는 것: 원본이 한 곳뿐이라 물리 서버를 잃으면 키도 잃는다. 키를 바꾼 뒤에도 옛 키가 DB 서버와 복구 검증 VM(검증 중)에 남는다(교체 전 백업을 읽기 위해). 설정 백업은 모든 VM이 계정 하나를 함께 써서, 한 대가 뚫리면 다른 VM의 설정 백업을 읽고 지울 수 있다. 운영 계정에 지우기 권한이 있고 객체 잠금이 꺼져 있다. S3 통신은 TLS 없는 HTTP다. "
  + "관리 창구에 인증이 없다: etcd :2379와 Patroni REST :8008은 DB · 감시 서버끼리만, Alertmanager :9093 · VictoriaMetrics :8428 · OpenSearch :9200은 서비스망 전체에 열려 있다(방화벽 범위 제한뿐). VM 한 대만 빼앗아도 알림을 끄거나(silence) 감사 로그를 지울 수 있다. "
  + "사람 접근: 모든 VM에 ops 계정 하나와 SSH 키 하나를 함께 쓰고 sudo에 비밀번호가 없다(NOPASSWD). 접속 서버 · 개인 계정 · MFA가 없다. "
  + "감사: 백업 키 · 앱 비밀 파일 읽기는 auditd가 남기지만 사람이 로그인한 세션(auid≥1000)만 기록하고, DB 비밀번호 파일(/etc/patroni)은 대상이 아니다. 감사 로그를 모으는 OpenSearch에 인증이 없고 보관은 14일이다. 감사 기록으로 사건을 되짚어 본 적은 아직 없다. "
  + "자체 보안 관점 검토(12/10, 페르소나)에서 구멍 하나를 더 찾았다: 설정 백업(/etc 전체)의 제외 목록에 9단계에서 생긴 /etc/patroni가 빠져, DB 관리자 비밀번호가 모든 VM이 함께 쓰는 설정 백업에 들어가도록 되어 있었다(코드로 확인, 스냅숏은 열어 보지 않음). 제외 목록을 고쳐 재발은 막았지만, 노출된 비밀번호 교체와 12/4~12/10 스냅숏 정리는 남았다(트러블슈팅 019). 비밀값 노출 대응은 교체 → 노출 범위 확인 → 사본 폐기 → 재발 방지 순서인데, 지금은 마지막만 했다.");
{
  const y = Y0 + 0.05;
  node(M, y + 0.65, 2.6, 1.3, "키 원본", "물리 서버 한 곳\n평문 파일 · 600", { ...NG, tp: 17, sp: 14 });
  const tx = M + 3.3, tw = 3.4, th = 0.75;
  [["DB 서버 2대", "WAL-G 키 (+ 옛 키)"], ["모든 VM", "Restic 암호 (공용)"], ["복구 검증 VM", "읽기 전용 계정 + 키, 검증 중만"]]
    .forEach(([t, s2], i) => { node(tx, y + i * (th + 0.2), tw, th, t, s2, { tp: 16, sp: 14 }); arrow(M + 2.6, y + 1.3, tx, y + i * (th + 0.2) + th / 2); });
  const sx2 = tx + tw + 0.7;
  node(sx2, y + 0.35, CW - (sx2 - M), 1.95, "백업 저장소", "암호문만 있음\nDB 백업 · 설정 백업 계정 분리", { ...OK, tp: 17, sp: 15 });
  [0, 1].forEach((i) => arrow(tx + tw, y + i * (th + 0.2) + th / 2, sx2, y + 1.1 + i * 0.4));
  const by = y + 2.85, bw = (CW - 0.3) / 3, bh = 0.75;
  [["원본 한 곳 · 평문", "서버를 잃으면 키도 잃음"], ["설정 백업 공용 계정", "한 대가 뚫리면 다 읽고 지움"], ["지우기 권한 · 잠금 꺼짐", "백업 삭제를 못 막음"],
   ["관리 창구 인증 없음", "etcd · Patroni · 알림 · 지표 · 로그"], ["사람 접근 공용", "SSH 키 하나 · sudo 비밀번호 없음"], ["감사 기록의 빈틈", "사람 세션만 · 로그 저장소 무인증"]]
    .forEach(([t, s2], i) => node(M + (i % 3) * (bw + 0.15), by + Math.floor(i / 3) * (bh + 0.1), bw, bh, t, s2, { ...NG, tp: 15, sp: 13 }));
  source("자체 검토(12/10)에서 찾음: DB 비밀번호(/etc/patroni)가 설정 백업 대상 → 제외 목록 수정. 비밀번호 교체 · 옛 스냅숏 정리는 남음(019)");
}

// ══ 17. 고장 내는 방법 ══
PART = "고장 내서 찾은 것";
slideP("고장 내는 방법: 주문을 넣으며 장애를 내고 대조한다",
  "모든 실험은 같은 틀이다. ① 부하 도구(chaos/loadgen.py)가 정해진 시각마다 주문을 보내고, 응답받은 주문의 번호와 시각을 파일에 적는다. 앞 응답을 기다리지 않는다(실제 사용자는 서로 기다려 주지 않는다. 처음엔 기다리게 만들어서 실패가 적게 잡혔다, 12/2 교차 검토에서 발견). "
  + "② 스크립트가 장애를 낸다: 디스크 삭제, VM 강제 종료, 네트워크 차단 · 패킷 손실, 테이블 삭제, 설정 파일 파손, 백업 키 교체 등(chaos/*.sh). ③ 복구한다(자동이든 플레이북 한 줄이든). "
  + "④ DB에 남은 주문과 응답 기록을 대조해 잃은 주문, 잃은 시간(RPO), 멈춘 시간(RTO)을 계산하고 result.json으로 남긴다. 이 보고서의 숫자는 전부 그 파일에서 읽는다. "
  + `시나리오는 1~7단계에서 18개(복구 8, 알림 7, 설정 1, 패치 2), 12/3에 복구 절차 자체를 고장 내는 4개, 12/4에 복제 실험 묶음을 더했다. 18개 중 15개에서 문제가 드러나 고쳤다.`);
{
  const y = Y0 + 0.1, h = 1.5;
  flow([["주문을 넣는다", "정해진 시각마다\n응답받은 주문 기록", null], ["장애를 낸다", "디스크 · 전원 · 네트워크\n삭제 · 설정 · 키", NG], ["복구한다", "자동 또는\n플레이북 한 줄", null], ["대조한다", "응답 기록 vs 남은 주문\n→ result.json", OK]], y, h, { tp: 17, sp: 14 });
  const by = y + h + 0.5, bw = (CW - 0.9) / 4;
  [["18 → 15", "1~7단계 시나리오 18개 중 문제가 드러나 고친 것"], ["+ 4개", "12/3 복구 절차 자체를 고장 냄"], ["+ 10회", "12/4 복제 · 자동 전환 장애"], [`${V.troubleN}건`, "문제 기록 (외부 요인 · 정리 포함)"]]
    .forEach(([a, b], i) => {
      const x = M + i * (bw + 0.3);
      rect(x, by, bw, 1.55, TH.bg2, null);
      txt(a, { x: x + 0.25, y: by + 0.15, w: bw - 0.5, h: 0.7, fontSize: 30, bold: true, color: TH.dk1, valign: "middle" });
      txt(b, { x: x + 0.25, y: by + 0.85, w: bw - 0.5, h: 0.62, fontSize: 14, color: TH.dk2 });
    });
}

// ══ 18. 결함 1 ══
slideP("결함 1: 데이터 일부만 되살린 채 서비스를 열었다",
  `가장 위험했던 결함이다(12/3, 트러블슈팅 012). 시점 복구 도중 DB 서버와 백업 저장소 사이를 일부러 끊었다. PostgreSQL은 WAL을 하나씩 받아 재생하는데, 받는 명령(restore_command)이 0이 아닌 값으로 끝나면 '그 파일은 없다 → 복구 끝'으로 본다. 이것은 문서에 정한 약속이다(125보다 크면 복구 자체를 멈춘다). 결함은 이 약속에 맞추지 않은 연동 쪽에 있었다. `
  + `끊기만 하면 내려받기가 멈춘 채 12분 넘게 기다렸다(안전하게 멈춤). 그 멈춘 내려받기를 끊자(SIGTERM, 자동 감시 루프가 5번) 실패 코드 1이 돌아왔고, PostgreSQL은 이를 '기록이 끝남'으로 받아들여 데이터 일부가 빠진 채 승격하고 쓰기를 받기 시작했다. 안전하게 멈춘 장애를 풀어 주려는 손길이 손실을 만든 것이다. 복구 절차는 성공처럼 끝났다. 은행이라면 틀린 잔액으로 영업을 재개한 셈이다. `
  + `판단: 실패를 둘로 나눠야 한다. 받는 명령을 감싸는 스크립트(ti-wal-restore)를 만들어, WAL-G가 '정말 없음'(종료 코드 74)이라고 하면 1(재생 끝), 그 밖의 실패나 60초 초과는 126(PostgreSQL이 복구 자체를 멈추는 값)을 돌려준다. 두 번째 방어선으로 승격 직후 위치가 저장소의 마지막 WAL에 닿았는지 확인한다. `
  + `재확인: 고친 뒤 WAL 재생 중에 다시 끊었다(그대로 둠 1회, 반쪽 승격을 일으켰던 조건인 SIGTERM 1회). 둘 다 승격하지 않았고 ${V.cutStop2}초, ${V.cutStop}초 뒤 PostgreSQL이 스스로 멈춰 원래 데이터를 남겼다. 통로를 다시 열고 같은 명령을 실행하면 복구됐다(트러블슈팅 012 표).`);
{
  const y = Y0 + 0.15, h = 2.55;
  flow([["무슨 일이", "저장소와 끊겨 멈춘\n내려받기를 끊자(SIGTERM)\n'기록 끝'으로 판단 → 승격", NG], ["원인", "PostgreSQL의 약속:\n받기 실패 = 파일 없음 = 끝\n연동이 '닿지 못함'도 실패로", GR], ["고친 것", "'없음'과 '닿지 못함'을 나눔\n닿지 못하면 복구를 멈춤\n+ 승격 직후 위치 확인", null], ["다시 고장 내 확인", `재생 중 단절 2회\n승격 0회\n${V.cutStop} · ${V.cutStop2}초 뒤 스스로 멈춤`, OK]], y, h, { tp: 18, sp: 15, gap: 0.3 });
  rect(M, y + h + 0.4, CW, 0.85, TH.bg2, null);
  txt("배운 것: 복구 절차가 '성공'으로 끝나도, 데이터가 끝까지 왔는지는 따로 확인해야 한다", { x: M + 0.3, y: y + h + 0.4, w: CW - 0.6, h: 0.85, fontSize: 18, bold: true, color: TH.dk1, valign: "middle" });
  source("2026-12-03 · DB 한 대 구조 · 각 1회 · 트러블슈팅 012");
}

// ══ 19. 결함 2 ══
slideP(`결함 2: 주기를 줄였더니 오히려 ${before10.lost_acked_orders}건을 다 잃었다`,
  `12/1. WAL을 저장소로 보내는 주기를 60초에서 10초로 줄이면 잃는 데이터가 줄 것으로 기대했다. 60초에서는 응답받은 주문 375건 중 ${dlBefore60.lost_acked_orders}건을 잃었다. 그런데 10초로 바꾼 직후의 같은 실험에서 375건을 전부 잃었다(트러블슈팅 005). `
  + `확인한 것: 설정을 바꾸려고 DB를 재시작한 뒤 장애까지 WAL이 한 번도 저장소로 가지 않았다. 재시작부터 첫 자동 전송까지의 간격이 체크포인트 기본 주기(5분)와 같았다. 즉 재시작 뒤 첫 체크포인트 전에는 보관 주기 설정이 효과가 없었다. `
  + `해결: DB가 켜질 때마다 체크포인트를 한 번 일으키는 작은 서비스(ti-pg-wake-checkpointer)를 붙였다. 재확인: 10초 주기에서 디스크 손실 6회, 잃은 데이터 ${rng(rpo)}초로 모두 목표(10초) 안. `
  + `정직하게: 왜 그런지는 PostgreSQL 소스로 확인하지 않았다. 원인은 추정이고, 해결의 효과만 6회 측정으로 확인했다.`);
{
  const y = Y0 + 0.15, h = 2.55;
  flow([["기대와 반대", `60초: ${dlBefore60.lost_acked_orders}건 잃음\n10초: 375건 전부 잃음`, NG], ["확인한 것", "재시작 뒤 5분간\nWAL이 안 나감\n(체크포인트 주기와 같음)", GR], ["고친 것", "DB가 켜질 때마다\n체크포인트 한 번", null], ["다시 고장 내 확인", `디스크 손실 6회\n잃은 데이터 ${rng(rpo)}초\n목표 10초 안`, OK]], y, h, { tp: 18, sp: 15, gap: 0.3 });
  rect(M, y + h + 0.4, CW, 0.85, TH.bg2, null);
  txt("배운 것: 설정을 바꾼 직후에는 바뀐 값보다 '재시작의 부작용'을 먼저 의심한다 (원인은 추정으로 남김)", { x: M + 0.3, y: y + h + 0.4, w: CW - 0.6, h: 0.85, fontSize: 17, bold: true, color: TH.dk1, valign: "middle" });
  source("2026-12-01 · DB 한 대 구조 · 트러블슈팅 005");
}

// ══ 20. 결함 3: 알림 ══
slideP("결함 3: DB 서버가 꺼졌는데 'DB 꺼짐' 알림이 없었다",
  `DB 서버(VM)가 꺼지면 그 안의 수집기도 함께 꺼진다. 그래서 'DB 응답' 지표가 0이 되는 게 아니라 아예 사라진다. 규칙 'ti_pg_up == 0'은 값이 없으면 참이 되지 않아 원인 알림이 울리지 않았고, 웹 오류 같은 증상 알림만 나갔다. 운영자는 웹부터 보게 된다. `
  + `해결: 감시 서버가 그 서버에서 지표를 가져오지 못한 것(up == 0)도 조건에 넣었다. 다시 DB 서버를 끄자 ${V.dbDownAlert}초 뒤 'DB 꺼짐' 알림이 왔다(보고서 4.10절). `
  + `같은 영역의 다른 개선: DB가 멈추면 통지가 5통(원인 1, 증상 4) 나가던 것을, 원인이 울리면 증상을 누르는 억제 규칙으로 줄였다. 시나리오 6개 합계 통지 ${altCmp.firing_notifications_total.before} → ${altCmp.firing_notifications_total.after}건, 놓친 원인 알림은 전후 모두 0건. 통지 수만 세면 알림을 무디게 한 것도 개선처럼 보여서, 원인 알림이 오는지를 함께 쟀다.`);
{
  const y = Y0 + 0.15, h = 2.4;
  flow([["무슨 일이", "DB 서버가 꺼지면\n'DB 꺼짐'이 안 옴\n증상 알림만 옴", NG], ["원인", "지표가 0이 아니라\n아예 사라짐\n'== 0'이 참이 안 됨", GR], ["고친 것", "'못 가져옴(up == 0)'도\n조건에 넣음", null], ["다시 고장 내 확인", `DB 서버를 끔\n${V.dbDownAlert}초 뒤 원인 알림`, OK]], y, h, { tp: 18, sp: 15, gap: 0.3 });
  const by = y + h + 0.35, bw = (CW - 0.4) / 2;
  node(M, by, bw, 1.05, `통지 ${altCmp.firing_notifications_total.before} → ${altCmp.firing_notifications_total.after}건`, "원인이 울리면 증상은 누름(시나리오 6개 합계)", { ...OK, align: "left", tp: 19, sp: 14 });
  node(M + bw + 0.4, by, bw, 1.05, "놓친 원인 알림 0건", "줄이면서 무뎌지지 않았는지 함께 잼", { align: "left", tp: 19, sp: 14 });
}

// ══ 20b. 결함 4: split-brain ══
slideP("결함 4: Patroni만 멈추자 쓰기 가능한 DB가 두 대가 됐다",
  `12/4(비동기 · TTL 30, 실행 20261204-052731, 1회). 주 서버의 PostgreSQL은 그대로 두고 그 옆의 Patroni 프로세스만 멈췄다(SIGSTOP). Patroni가 멈추니 etcd의 임대 연장도 멈췄고, +${f1(frzEv.t_new_primary - frzEv.t_fault)}초에 대기 서버가 승격했다. 그런데 옛 주 서버의 PostgreSQL은 아무도 멈추게 하지 않아 계속 쓰기 가능한 상태였다. 쓰기를 받을 수 있는 DB가 두 대가 된 것이다(split-brain). `
  + `손실이 없었던 이유: 로드밸런서가 +${FRZ_LB_DROP}초에 옛 주 서버를 뺐기 때문이다. 로드밸런서는 Patroni의 /primary에 묻는데, 멈춘 Patroni가 답하지 못하니 빠졌다. 앱이 로드밸런서만 거쳐 쓰기 때문에 옛 주 서버로 간 쓰기는 0건이었다. 즉 막아 준 것은 etcd가 아니라 입구였다. 옛 주 서버의 5432에 직접 붙는 경로는 확인하지 않았다. `
  + `원인: Patroni의 watchdog을 꺼 두었다(config.yml.j2의 watchdog: mode: "off"). watchdog은 Patroni가 멈추면 커널이 서버를 재시작시켜 옛 주 서버를 확실히 멈추는 장치다. VM에 watchdog 장치를 붙이지 않아 껐고, 이 실험으로 그 대가를 확인했다. `
  + `알림: 두 대가 모두 주 서버라는 알림(PostgresMultiplePrimaries)은 장애 ${FRZ_ALERT}초 뒤에 왔다. 아직 고치지 않았고, 다음 할 일에 watchdog과 쓰기 차단(fencing)을 넣었다.`);
{
  const y = Y0 + 0.15, h = 2.45;
  flow([["무슨 일이", `Patroni만 멈춤\n+${f1(frzEv.t_new_primary - frzEv.t_fault)}초 대기 서버 승격\n옛 주 서버도 쓰기 가능`, NG], ["막아 준 것", `로드밸런서가\n+${FRZ_LB_DROP}초에 옛 주 서버를 뺌\n→ 손실 0건`, GR], ["원인", "watchdog 꺼짐\n옛 주 서버를\n멈추는 장치가 없음", null], ["아직 못 고침", `알림은 ${FRZ_ALERT}초 뒤\nwatchdog · 쓰기 차단은\n다음 할 일`, NG]], y, h, { tp: 18, sp: 15, gap: 0.3 });
  rect(M, y + h + 0.4, CW, 0.85, TH.bg2, null);
  txt("배운 것: etcd는 '누가 주인인가'를 정할 뿐, 옛 주인을 멈추는 장치는 따로 있어야 한다", { x: M + 0.3, y: y + h + 0.4, w: CW - 0.6, h: 0.85, fontSize: 18, bold: true, color: TH.dk1, valign: "middle" });
  source("2026-12-04 · 비동기 · TTL 30 · 1회 · 동기 모드에서는 재지 않음 · 보고서 5.13절 · 부록 C");
}

// ══ 22. 반복 운영 작업 ══
slideP("결함 5: 매일 점검이 6일째 멈췄는데 아무도 몰랐다",
  `(무중단 패치는 이 장에서 뺐다: 웹 서버를 그냥 재부팅하면 로드밸런서가 죽었다고 판단하기 전까지 그쪽으로 간 요청이 실패한다. 그래서 한 대씩 로드밸런서에서 비우고 → 처리 중인 요청을 기다리고 → 패치 · 재부팅 → 상태 확인 → 다시 넣는다(ansible/rolling-patch.yml). 실제 보안 패치에서 요청 ${n0(patchR.requests_total)}건 중 실패 0건, 비우지 않은 재현은 ${n0(patchN.requests_total)}건 중 ${patchN.requests_failed}건 실패(각 1회).) `
  + `드리프트 점검: 매일 밤 Ansible을 '바꾸지 않고 비교만' 하는 모드로 돌려 실제 서버가 코드와 다르면 알린다. 이 포트폴리오를 준비하다, 이 점검이 12/4부터 ${driftFailRuns6.length}일 연속 DB 서버에서 중간에 멈춘 것을 발견했다. 알림 규칙은 12/5 05:31부터 제대로 울리고 있었지만 알림이 파일에만 적혀 아무도 보지 않았다. `
  + `원인: DB 복제를 붙이며 넣은 Patroni 상태 확인 작업(uri) 둘이 비교 모드에서 건너뛰어져 결과값이 비었다. 읽기만 하는 GET이라 비교 모드에서도 실행하게 고쳤다(check_mode: false). 다시 돌리자 점검이 끝까지 돌았고, 6일 동안 가려져 있던 어긋남(ti-db-1 스키마 파일)이 드러났다. 누가 언제 왜 바뀌었는지는 추적하지 않고 make config로 맞췄다(변경 통제 관점에서는 출처를 먼저 확인했어야 한다). 맞춘 뒤 점검은 모든 VM에서 어긋남 0, 실패 0이었다(트러블슈팅 020). 고친 작업은 Patroni가 내려가 있으면 최대 2시간(720회 × 10초) 기다리므로, 점검 모드에서는 재시도를 1회로 줄여 점검이 매달리지 않게 했다. 알림을 사람에게 보내는 일은 아직 남았다.`);
{
  const y = Y0 + 0.1, h = 2.35;
  flow([["무슨 일이", `${driftFailRuns6.length}일 연속 DB 서버에서\n중간에 멈춤\n알림은 파일에만`, NG], ["원인", "상태 확인(uri) 작업이\n비교 모드에서 건너뜀\n→ 결과값이 빔", GR], ["고친 것", "읽기 전용 GET은\n비교 모드에서도 실행\n(check_mode: false)", null], ["다시 돌려 확인", "가려진 어긋남 1건\n(출처는 추적 안 함)\n맞춘 뒤 어긋남 0 · 실패 0", OK]], y, h, { tp: 18, sp: 15, gap: 0.3 });
  const by = y + h + 0.35, bw = (CW - 0.4) / 2;
  node(M, by, bw, 1.15, "고친 것의 부작용도 막음", "점검 모드에선 재시도 1회 (Patroni가 꺼진 날 매달림 방지)", { ...OK, align: "left", tp: 18, sp: 14 });
  node(M + bw + 0.4, by, bw, 1.15, "아직 남은 것", "알림을 사람에게 보내기 (지금은 파일에만 적힘)", { ...NG, align: "left", tp: 18, sp: 14 });
  source("2026-12-10 발견 · 수정 · 트러블슈팅 020 · 무중단 패치(실패 0 / 2,409건)는 보고서 5.9절");
}

// ══ 21. 판단: 동기 복제 ══
slideP("판단: 지연을 내주고 동기 복제를 골랐다",
  `DB 두 대의 복제 방식을 같은 장애로 비교했다(12/4, 각 1회). 주 서버를 네트워크에서 떼어 냈더니, 비동기는 떼어 낸 뒤에도 17.6초 동안 응답했고 그동안 응답한 352건 중 ${partA.lost}건이 대기 서버에 가지 못해 승격 뒤 사라졌다. 동기는 대기 서버의 확인을 못 받으니 처음부터 답하지 않았고 손실 0건이었다. 정상 쓰기로 돌아온 시각은 둘 다 약 34초로 같았다(비동기 +34.0초, 동기 +34.7초). 비동기는 멈추지 않은 대신 지켜지지 않을 '접수됨'을 보냈다. `
  + `대가: 같은 호스트(왕복 0.3ms)에서 커밋 지연 중앙값 ${a0.p50_ms.toFixed(1)} → ${s0.p50_ms.toFixed(1)}ms. 처리량은 ${n0(Math.round(a0.tps))} → ${n0(Math.round(s0.tps))}tps였지만 30초 1회 측정이고, 더 엄격한 remote_apply가 ${n0(Math.round(ra0.tps))}tps로 오히려 빠르게 나와 잡음이 크다. 그래서 판단은 지연과 손실에 근거했다. 왕복 40ms 망이면 비동기 647 → 동기 91tps로 차이가 훨씬 크다. `
  + `강등 허용의 대가: 대기 서버가 죽으면 쓰기가 ${f1(repCrash)}초 멈춘 뒤 비동기로 내려가 한 대로 계속 쓴다. 그동안의 '접수됨'은 한 대에만 있고, 그 사이 주 서버까지 잃으면 손실이 난다. 내려가지 않는 엄격 모드는 88.0초 멈췄고 대기 서버가 돌아올 때까지 쓰기를 못 한다. 대기 서버 하나가 죽었다고 주문을 받지 못하는 것보다, 짧은 위험 구간을 감수하는 쪽을 골랐다(docs/decisions/09-replication.md).`);
{
  const y = Y0 + 0.1, colW = (CW - 0.5) / 2, h = 2.75;
  const box2 = (x, head, k, items) => {
    rect(x, y, colW, h, k.fill, k.line, { lw: 1.5 });
    txt(head, { x: x + 0.3, y: y + 0.18, w: colW - 0.6, h: 0.45, fontSize: 19, bold: true, color: TH.dk1 });
    items.forEach(([a, b], i) => {
      const iy = y + 0.8 + i * 0.62;
      txt(a, { x: x + 0.3, y: iy, w: colW * 0.52, h: 0.5, fontSize: 15, color: TH.dk2, valign: "middle" });
      txt(b, { x: x + 0.3 + colW * 0.52, y: iy, w: colW * 0.48 - 0.6, h: 0.5, fontSize: 19, bold: true, color: TH.dk1, valign: "middle", align: "right" });
    });
  };
  box2(M, "얻은 것", OK, [["주 서버 고립 시 잃은 주문", `${partA.lost} → 0건`], ["정상 쓰기 복귀 시각", "같음 (약 34초)"], ["평상시 '접수됨'", "두 대에 있음"]]);
  box2(M + colW + 0.5, "내준 것", NG, [["커밋 지연 중앙값", `${a0.p50_ms.toFixed(1)} → ${s0.p50_ms.toFixed(1)}ms`], ["고립 직후 응답", "바로 멈춤"], ["대기 서버가 죽으면", `${f1(repCrash)}초 멈춤`]]);
  rect(M, y + h + 0.3, CW, 1.0, TH.bg2, null);
  txt("강등 허용의 대가: 대기 서버가 죽은 동안의 '접수됨'은 한 대에만 있다 (엄격 모드는 88.0초 멈추고 쓰기 불가)", { x: M + 0.3, y: y + h + 0.3, w: CW - 0.6, h: 1.0, fontSize: 17, bold: true, color: TH.dk1, valign: "middle" });
  source("2026-12-04 · 조건마다 1회 · 같은 호스트(왕복 0.3ms) · 처리량은 잡음이 커 판단 근거에서 뺌");
}

// ══ 23. 공고와의 대응 ══
PART = "정리";
slideP("공고가 요구하는 일과 이 프로젝트의 근거",
  "공고 문장마다 이 프로젝트에서 근거가 되는 것을 붙였다. 서버 · 가상화 운영: KVM 위 VM 7대를 Terraform · Ansible로 만들고 다시 만든다. 데이터 보호 · 복구 테스트: 매일 실제 복원 검증, 디스크 손실 · 실수 삭제 · 저장소 단절 실험. "
  + "재해 복구 요구사항 이해와 DR 훈련: 서버 · 데이터 단위 장애는 실제로 일으켜 되살렸고 잃은 데이터 · 멈춘 시간을 쟀다. 사이트 단위(물리 서버 · 백업 서버 손실, 원격지 전환)는 해 보지 못했다. "
  + "이상 징후 탐지 · 재발 방지: 장애를 내서 알림이 오는지 확인하고, 문제마다 현상 → 원인 → 해결 → 배운 점을 20건 기록. 반복 업무 자동화: make up 한 줄, 매일 복구 검증 · 드리프트 점검, 무중단 패치 플레이북. "
  + "보안 · 감사: 백업 내용 암호화(전송 구간은 HTTP 평문), 용도별 저장소 계정(설정 백업은 VM 공용), 키 파일 읽기 기록(auditd, 사람 세션만, 로그 저장소 무인증 · 14일), CIS 벤치마크 중 위험을 설명할 수 있는 항목만 골라 적용(준수율 미계산, Lynis 63 → 70~71(VM 5대, 12/1, DB 이중화 전)). 보여 주지 못하는 것: 실서비스 운영 경험, 금융권 감사 대응, 물리 하드웨어.");
{
  table([["공고의 일", 3.6], ["이 프로젝트의 근거", CW - 3.6]], [
    ["서버 · 가상화 운영", "KVM 위 VM 7대 · Terraform + Ansible · make up 재생성(DB 1대 구조까지 확인)"],
    ["데이터 보호 · 복구 테스트", `격리 VM 실제 복원 ${rvNormal.length}회 통과(자동 ${rvSched.length}회 포함) · 디스크 손실 · 실수 삭제 · 단절`],
    ["재해 복구 · DR 훈련", "서버 · 데이터 단위는 일으켜 되살림 · 사이트 단위는 못 해 봄"],
    ["이상 징후 · 재발 방지", `장애를 내서 알림 확인 · 문제 기록 ${V.troubleN}건(현상 → 원인 → 해결)`],
    ["반복 업무 자동화", "매일 복구 검증 · 드리프트 점검 · 무중단 패치 플레이북"],
    ["보안 · 감사", "백업 내용 암호화 · 용도별 계정 · 백업 키 읽기 기록(사람 세션만) · 빈틈은 17장"],
  ], { y: Y0 + 0.05, rh: 0.66, bold: [0], hl: (r, i) => (i === 2 ? { fill: TH.redBg } : null) });
  source("보여 주지 못하는 것: 실서비스 운영 경험 · 금융권 감사 대응 · 물리 하드웨어 · 사이트 단위 DR");
}

// ══ 24. 한계와 다음 할 일 ══
slideP("한계와 다음 할 일: 백업을 서버 밖에 하나 더",
  "결과를 믿을 수 있는 범위: 초당 주문 5~20건, 데이터 수천 행~5GB, 물리 서버 한 대, 조건마다 1~7회. 12/4 이전(DB 한 대)과 이후(DB 두 대) 값이 섞여 있고, 업무 기준 복구 시간 목표 없이 잰 값이다. "
  + "다음 할 일을 잃는 것의 크기 순으로 적었다. 1. 백업이 같은 물리 서버 안 한 곳뿐이다 → 다른 장소에 두 번째 사본을 두고 거기서 되살리는 훈련(사이트 단위 DR 훈련). "
  + "2. 운영 계정이 백업을 지울 수 있고 객체 잠금이 꺼져 있다 → 지우기 권한을 정리 전용 계정으로, 객체 잠금, 삭제 감지 알림. 3. watchdog이 꺼져 Patroni만 멈추면 두 대가 쓰기를 받는다 → watchdog, 복구 첫 단계의 쓰기 차단(fencing). "
  + "4. 알림이 사람에게 가지 않는다 → 메신저 · 호출로 보내기. 5. 키 원본이 한 곳이고 감사 로그를 지울 수 있다 → 봉인 사본과 복구 절차 훈련, 감사 로그 별도 저장 · 인증 · 보관 기간. 6. 업무 기준 복구 시간 목표가 없다 → 정하고 지금 값과 비교. "
  + "보안 검토 뒤 019 후속(노출된 DB 비밀번호 교체 · 옛 스냅숏 정리, 작음)과 관리 창구 인증 · 사람별 접근 계정을 목록에 더했다(화면의 번호는 이 둘을 넣어 다시 매김). DB 두 대 구조를 빈 상태부터 make up으로 다시 만드는 것도 아직 확인하지 않았다. 작업 크기는 판단이다(작음: 하루 안, 중간: 며칠, 큼: 장소 · 장비가 더 필요).");
{
  const lw = 3.4;
  txt("믿을 수 있는 범위", { x: M, y: Y0, w: lw, h: 0.38, fontSize: 17, bold: true, color: TH.dk1 });
  [["규모", "초당 5~20건 · 수천 행~5GB"], ["횟수", "조건마다 1~7회"], ["구성", "DB 1대 · 2대 값이 섞임"], ["목표", "RPO 10초 하나뿐"]]
    .forEach(([a, b], i) => node(M, Y0 + 0.5 + i * 1.0, lw, 0.88, a, b, { fill: TH.bg2, line: TH.line, tp: 16, sp: 14 }));
  const tx = M + lw + 0.5, tw = CW - lw - 0.5;
  txt("다음 할 일 (잃는 것이 큰 순서)", { x: tx, y: Y0, w: tw, h: 0.38, fontSize: 17, bold: true, color: TH.dk1 });
  [["1", "백업을 물리 서버 밖에 하나 더 + 거기서 복구 훈련", "큼"], ["2", "노출된 DB 비밀번호 교체 · 옛 스냅숏 정리(019)", "작음"], ["3", "백업 지우기 권한 분리 · 객체 잠금 · 삭제 알림", "중간"], ["4", "watchdog · 복구 때 쓰기 차단(fencing)", "중간"], ["5", "관리 창구 인증 · 감사 로그 보호 · 알림을 사람에게", "중간"], ["6", "키 봉인 사본 · 사람별 접근 계정", "중간"], ["7", "업무 기준 복구 시간 목표 정하기", "작음"]]
    .forEach(([n, t, sz], i) => {
      const yy = Y0 + 0.5 + i * 0.58;
      rect(tx, yy, tw, 0.5, i === 0 ? TH.redBg : "FFFFFF", i === 0 ? TH.red : TH.line);
      txt(n, { x: tx + 0.15, y: yy, w: 0.4, h: 0.5, fontSize: 17, bold: true, color: TH.dk1, valign: "middle", align: "center" });
      txt(t, { x: tx + 0.7, y: yy, w: tw - 2.0, h: 0.5, fontSize: 15, bold: i === 0, color: TH.dk1, valign: "middle" });
      txt(sz, { x: tx + tw - 1.2, y: yy, w: 1.0, h: 0.5, fontSize: 14, color: TH.grey, valign: "middle", align: "right" });
    });
  source("작업 크기는 판단이다(작음: 하루 안 · 중간: 며칠 · 큼: 장소 · 장비가 더 필요). DB 두 대 구조의 빈 상태 재생성도 아직 확인 안 함");
}

// ══ 25. 자료 ══
slideP("근거 자료",
  "이 발표 자료의 근거와 작업 기록의 위치다. 보고서(docs/paper.md)가 가장 자세하고, 문제 기록 20건은 현상 → 확인한 것 → 원인 → 해결 → 배운 점 순서다. 매일 복구 검증과 드리프트 점검의 결과 파일은 docs/reports/에 날짜별로 쌓인다. 버전 이력은 deliverables/report/VERSIONS.md.");
{
  [["코드와 문서", "github.com/iamywl/infra-failure-drill"], ["보고서(가장 자세함)", "docs/paper.md"], ["이야기로 읽기", "docs/story/README.md"],
   [`문제 기록 ${V.troubleN}건`, "docs/troubleshooting/"], ["결과 파일(매일 쌓임)", "docs/reports/restore-verify/ · drift/ · chaos/ · replication/"],
   ["판단 기록", "docs/decisions/"], ["이 자료의 버전 이력", "deliverables/report/VERSIONS.md"]]
    .forEach(([a, b], i) => {
      const y = Y0 + i * 0.68;
      txt(a, { x: M, y, w: 4.0, h: 0.5, fontSize: 17, bold: true, color: TH.dk1, valign: "middle" });
      txt(b, { x: M + 4.2, y, w: CW - 4.2, h: 0.5, fontSize: 17, color: TH.dk2, valign: "middle" });
      hline(M, y + 0.6, CW, TH.line, 0.75);
    });
}

// ── 노트, 검사, 저장 ──
notes.forEach(([s, n]) => s.addNotes(n));
if (problems.length) { console.error("배치 문제:\n" + problems.join("\n")); process.exit(1); }
fs.mkdirSync(path.dirname(OUT), { recursive: true });
pres.writeFile({ fileName: OUT }).then((f) => console.log(`${f} (${notes.length}장)`));
