// 결과 보고서(발표 자료) 생성기: 상사·면접관에게 "그래서 이 시스템을 믿어도 되나"를 보고하는 한 편.
// 포트폴리오 초기편·후기편(gen_portfolio.js)은 작업 순서대로 쓴 기록이라 그대로 두고, 이 덱은 결론 → 근거 → 위험 → 다음 조치 순서로 새로 쓴다.
//
//   NODE_PATH=<pptxgenjs가 있는 node_modules> node docs/slides/gen_report.js
//   결과: deliverables/report/infra-failure-drill-report-v<버전>.pptx
//
// 버전 관리(deliverables/report/VERSIONS.md):
//   - VERSION은 VERSIONS.md 표에 같은 줄이 있어야 만든다.
//   - git 태그 report-v<버전>이 이미 있으면(배포된 판) 그 파일을 덮어쓰지 않는다. 고치려면 버전을 올린다.
//
// 읽기 쉬움 약속(2026-12-10): 장 하나에 메시지 하나, 제목이 곧 결론 문장, 본문 16pt 이상(출처·조건 줄만 13pt),
// 번호 기호·범례·용어 띠를 쓰지 않는다. 용어는 그 자리에서 풀어 쓴다. 설명은 발표자 노트에 둔다.
// 수치: 결과 파일(docs/reports/)에서 읽고 기대값을 단언한다. 읽을 수 없는 것은 보고서(docs/paper.md)의 절을 적은 고정값이다.
const fs = require("fs");
const path = require("path");
const { execFileSync } = require("child_process");
const pptxgen = require("pptxgenjs");

const VERSION = "1.0";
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
expect(driftFailRuns.length === 6 && drift[0].ansible_exit_code === 0, "드리프트 실패 6회");

// 보고서 값(docs/paper.md)
const V = { dbDownAlert: 58, notify: [12, 6], halfPromoteRuns: 3, cutStop: "20.3", troubleN: fs.readdirSync(path.join(ROOT, "docs/troubleshooting")).filter((f) => /^\d{3}-.*\.md$/.test(f)).length };
expect(V.troubleN === 18, "트러블슈팅 18건");

// ── 덱 ──
const TH = { dk1: "111827", dk2: "374151", grey: "6B7280", line: "D1D5DB", bg2: "F3F4F6", red: "C2410C", redBg: "FDECE3", teal: "0F766E", tealBg: "DDF1EC" };
const FONT = process.env.TI_FONT || "Malgun Gothic";
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.theme = { headFontFace: FONT, bodyFontFace: FONT };
pres.title = `Infra Failure Drill 결과 보고 v${VERSION}`;
const W = 13.33, M = 0.6, CW = W - 2 * M, Y0 = 1.55, YB = 6.85;
const FOOT = `Infra Failure Drill · 결과 보고 v${VERSION} · ${DATE}`;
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

// ══ 1. 표지 ══
cur = pres.addSlide({ masterName: "COVER" }); curTitle = "표지";
notes.push([cur, `결과 보고 v${VERSION}(${DATE}). 토스뱅크 Infrastructure Operations Engineer 지원 프로젝트를 '지시받은 일을 마치고 보고한다'는 형식으로 정리했다. `
  + "결론 → 근거 → 남은 위험 → 다음 조치 순서다. 작업 순서대로 쓴 기록(포트폴리오 초기편·후기편, 상세 발표 자료)은 마지막 장의 자료 위치에 있다. 바뀐 내용은 deliverables/report/VERSIONS.md에 있다."]);
txt("Infra Failure Drill", { x: M, y: 1.5, w: CW, h: 0.9, fontSize: 44, bold: true, color: TH.dk1 });
txt("결과 보고: 백업과 장애 대응을 실제로 고장 내서 확인했다", { x: M, y: 2.5, w: CW, h: 0.6, fontSize: 24, color: TH.dk2 });
hline(M, 3.4, 3.2, TH.teal, 3);
txt(`버전 ${VERSION}  ·  ${DATE}  ·  토스뱅크 Infrastructure Operations Engineer 지원`, { x: M, y: 3.7, w: CW, h: 0.4, fontSize: 18, color: TH.dk2 });
txt("범위: 물리 서버 1대 위 가상 서버 7대 · 주문 DB 5GB · 2026-12-01 ~ 12-09", { x: M, y: 4.25, w: CW, h: 0.4, fontSize: 18, color: TH.dk2 });

// ══ 2. 요약 ══
slide("요약: 데이터 장애는 되살릴 수 있다, 사이트를 잃으면 못 한다",
  `결론 세 가지와 남은 위험 세 가지다. 결론 1: 매일 밤 최신 백업을 외부와 끊긴 시험용 VM에 실제로 되살리고, 운영 DB와 행 수·내용을 비교한다. 지금까지 ${rv.length}회 중 정상 실행 ${rvNormal.length}회 모두 통과했고, 일부러 행을 바꿔 넣은 ${rvTamper.length}회는 모두 실패로 잡았다(검증이 거짓으로 통과하지 않음). `
  + `결론 2: DB 서버·디스크·실수 삭제 같은 서버 단위 장애를 실제로 일으켰다. 잃은 데이터는 최대 ${f1(Math.max(...rpo))}초 분량(목표 10초), 주 서버가 꺼져도 응답한 주문은 잃지 않았다. 결론 3: 장애를 내다 찾은 결함을 고치고 같은 장애로 다시 확인했다(문제 기록 ${V.troubleN}건). `
  + "위험: 백업이 같은 물리 서버 안 한 곳에만 있고, 운영 계정이 백업을 지울 수 있고, 알림을 사람이 받지 않는다. 세 번째는 이 보고를 준비하며 발견했다(9장).");
{
  const colW = (CW - 0.5) / 2, y = Y0 + 0.5, h = 1.2, g = 0.18;
  txt("확인한 것", { x: M, y: Y0, w: colW, h: 0.4, fontSize: 18, bold: true, color: TH.teal });
  txt("남은 위험", { x: M + colW + 0.5, y: Y0, w: colW, h: 0.4, fontSize: 18, bold: true, color: TH.red });
  [["매일 백업을 실제로 되살려 비교한다", `정상 ${rvNormal.length}회 모두 통과 · 일부러 망친 ${rvTamper.length}회 모두 잡음`],
   ["서버 단위 장애는 되살렸다", `잃은 데이터 최대 ${f1(Math.max(...rpo))}초(목표 10초) · 주 서버 꺼짐 손실 0`],
   ["찾은 결함은 고치고 다시 고장 내 확인했다", `문제 기록 ${V.troubleN}건 · 반쪽 데이터 복구 같은 위험 포함`]]
    .forEach(([t, s], i) => node(M, y + i * (h + g), colW, h, t, s, { ...OK, align: "left", tp: 18, sp: 15 }));
  [["백업이 같은 서버 안 한 곳뿐", "물리 서버를 잃으면 운영 DB와 백업을 함께 잃는다"],
   ["운영 계정이 백업을 지울 수 있다", "서버 한 대가 뚫리면 백업도 지워질 수 있다"],
   ["알림을 받는 사람이 없다", "점검 실패 알림이 6일째 켜져 있었는데 아무도 몰랐다"]]
    .forEach(([t, s], i) => node(M + colW + 0.5, y + i * (h + g), colW, h, t, s, { ...NG, align: "left", tp: 18, sp: 15 }));
  source("규모: 초당 주문 20건 · DB 5GB · 조건마다 1~7회 측정. 실제 운영 규모의 성능은 확인하지 않았다(11장).");
}

// ══ 3. 지금 구조 ══
slide("지금 구조: 서비스는 두 벌, 시험 복구는 격리된 곳에서",
  "2026-12-09 현재의 구조다. 사용자 요청은 로드밸런서(HAProxy)가 웹 서버 두 대로 나눈다. 앱은 DB에도 로드밸런서를 거쳐 붙고, 로드밸런서가 지금의 주 DB 서버를 찾아 이어 준다. "
  + "DB는 주 서버와 대기 서버 두 대이고 Patroni가 주 서버가 죽으면 대기 서버를 승격한다(누가 주 서버인지는 etcd 세 대가 투표로 정한다). 주 서버의 변경 기록(WAL)은 10초 안에 백업 저장소(Ceph, S3 방식)로 올라간다. "
  + "복구 검증 VM은 외부와 끊긴 네트워크에 매일 밤 만들어졌다가 지워진다. 저장소에는 물리 서버가 검증하는 동안만 읽기 전용 통로를 열어 준다. 모든 서버의 지표·로그는 관측 서버가 모아 알림을 낸다. 전부 물리 서버 한 대 안에 있다는 것이 가장 큰 한계다.");
{
  rect(M, Y0, 9.1, 4.65, "FFFFFF", TH.line, { round: false });
  txt("물리 서버 1대 · 서비스 네트워크", { x: M + 0.15, y: Y0 + 0.08, w: 6, h: 0.32, fontSize: 14, color: TH.grey });
  const y1 = Y0 + 0.6;
  node(M + 0.25, y1 + 0.55, 1.75, 1.1, "로드밸런서", "웹 · DB 입구");
  node(M + 2.55, y1, 1.6, 0.8, "웹 1", null);
  node(M + 2.55, y1 + 1.2, 1.6, 0.8, "웹 2", null);
  node(M + 4.75, y1, 2.0, 0.9, "주 DB", "PostgreSQL");
  node(M + 4.75, y1 + 1.35, 2.0, 0.9, "대기 DB", "자동 승격");
  arrow(M + 2.0, y1 + 1.1, M + 2.55, y1 + 0.4); arrow(M + 2.0, y1 + 1.1, M + 2.55, y1 + 1.6);
  arrow(M + 4.15, y1 + 0.4, M + 4.75, y1 + 0.45); arrow(M + 4.15, y1 + 1.6, M + 4.75, y1 + 0.6);
  arrow(M + 5.75, y1 + 0.9, M + 5.75, y1 + 1.35);
  txt("복제", { x: M + 5.85, y: y1 + 0.97, w: 0.8, h: 0.3, fontSize: 14, color: TH.grey });
  node(M + 7.15, y1 + 0.2, 1.75, 1.85, "백업 저장소", "Ceph S3\n변경 기록\n10초 안", { tp: 17, sp: 14 });
  arrow(M + 6.75, y1 + 0.45, M + 7.15, y1 + 0.75);
  node(M + 0.25, y1 + 2.7, 6.5, 0.85, "관측 서버", "모든 서버의 지표 · 로그 → 알림", { fill: TH.bg2, line: TH.line });
  // 오른쪽: 격리 복구 검증
  const rx = M + 9.5, rw = CW - 9.5;
  rect(rx, Y0, rw, 2.75, "FFFFFF", TH.grey, { dash: true, round: false });
  txt("외부와 끊긴 네트워크", { x: rx + 0.15, y: Y0 + 0.08, w: rw - 0.3, h: 0.32, fontSize: 14, color: TH.grey });
  node(rx + 0.25, Y0 + 0.6, rw - 0.5, 1.9, "복구 검증 VM", "매일 밤 생성\n최신 백업을 되살려\n운영 DB와 비교 후 삭제", { ...OK, tp: 17, sp: 14 });
  node(rx, Y0 + 3.3, rw, 1.35, "읽기 전용 통로", "검증하는 동안만\n물리 서버가 이어 줌", { tp: 16, sp: 14 });
  arrow(rx + rw / 2, Y0 + 3.3, rx + rw / 2, Y0 + 2.75);
  cur.addShape(pres.ShapeType.line, { x: M + 8.025, y: y1 + 2.05, w: 0, h: Y0 + 3.97 - (y1 + 2.05), line: { color: TH.dk2, width: 1.5 } });
  cur.addShape(pres.ShapeType.line, { x: M + 8.025, y: Y0 + 3.97, w: rx - (M + 8.025), h: 0, line: { color: TH.dk2, width: 1.5, endArrowType: "triangle" } });
  source("DB는 2026-12-04에 한 대에서 두 대로 늘렸다. 그 전 측정(잃은 데이터 10초 목표 등)은 DB 한 대 구조에서 쟀다.");
}

// ══ 4. 보장하는 것 ══
slide("수치: 정한 목표는 하나뿐이고, 나머지는 잰 값이다",
  `업무 기준으로 정한 목표는 '잃는 데이터 10초 이하' 하나다(변경 기록을 최소 10초마다 저장소로 보낸다는 설정에서 나온 목표). 복구 시간 목표(RTO)는 정하지 않았다. 아래 값은 모두 실습 규모에서 적은 횟수로 잰 것이라 '보장'이 아니라 '이 조건에서 이랬다'다. `
  + `잃은 데이터: DB 디스크를 지우고 백업으로 되살려 마지막으로 응답한 주문과 되살린 주문의 시각 차이(6회). 주 서버 꺼짐: 초당 20건을 넣으며 전원을 강제로 끔, 비동기 ${f1(crashA.write_outage_seconds)}초 · 동기 ${f1(crashS.write_outage_seconds)}초 동안 쓰기가 멈췄다(각 1회). 대부분은 '주 서버가 죽었다'고 판단하는 대기 시간(30초)이다. `
  + `백업 복원: 5GB(2,608만 행)를 내려받아 쓰기 가능해질 때까지 ${rng(rvBig.map((r) => r.writable))}초(매일 검증 ${rvBig.length}회, VM 부팅 시간 제외). 무중단 패치: 웹 서버를 한 대씩 비우고 보안 패치 후 재부팅, 실패 0/${n0(patchR.requests_total)}건. 비우지 않고 재부팅하면 ${patchN.requests_failed}/${n0(patchN.requests_total)}건 실패. `
  + `원인 알림: DB 서버가 통째로 꺼졌을 때 처음에는 'DB 꺼짐' 알림이 오지 않았다(지표가 0이 아니라 사라져서). 고친 뒤 ${V.dbDownAlert}초에 왔다(보고서 4.10절).`);
{
  const cols = [["항목", 3.2], ["목표", 1.6], ["잰 값", 3.6], ["조건", CW - 8.4]];
  const rows = [
    ["잃는 데이터(디스크 손실)", "10초 이하", `${rng(rpo)}초`, "6회 · DB 한 대 구조", "ok"],
    ["주 서버 꺼짐: 잃은 주문", "정하지 않음", "0건", "각 1회 · 초당 20건", "ok"],
    ["주 서버 꺼짐: 쓰기 멈춤", "정하지 않음", `${f1(crashA.write_outage_seconds)} · ${f1(crashS.write_outage_seconds)}초`, "비동기 · 동기 각 1회", null],
    ["5GB 백업에서 쓰기 가능까지", "정하지 않음", `${rng(rvBig.map((r) => r.writable))}초`, `매일 검증 ${rvBig.length}회`, null],
    ["웹 서버 보안 패치", "정하지 않음", `실패 0 / ${n0(patchR.requests_total)}건`, `비우지 않으면 ${patchN.requests_failed}건 실패`, "ok"],
    ["DB 서버 꺼짐 → 원인 알림", "정하지 않음", `${V.dbDownAlert}초`, "고치기 전엔 안 옴", null],
  ];
  let x = M; const hy = Y0, rh = 0.66;
  cols.forEach(([c, w]) => { txt(c, { x: x + 0.15, y: hy, w: w - 0.2, h: 0.36, fontSize: 15, bold: true, color: TH.grey }); x += w; });
  hline(M, hy + 0.45, CW, TH.dk2, 1.25);
  rows.forEach((r, i) => {
    const y = hy + 0.55 + i * rh; x = M;
    if (r[4] === "ok") rect(M + 4.8, y + 0.05, 3.6, rh - 0.1, TH.tealBg, null, { round: false });
    r.slice(0, 4).forEach((v, j) => {
      const w = cols[j][1];
      txt(v, { x: x + 0.15, y, w: w - 0.25, h: rh, fontSize: j === 2 ? 19 : 16, bold: j === 2, color: j === 1 && v === "정하지 않음" ? TH.grey : TH.dk1, valign: "middle" });
      x += w;
    });
    hline(M, y + rh, CW, TH.line, 0.75);
  });
  source("목표가 없는 항목은 잰 값만 적었다. 업무 기준 목표(복구 시간 등)를 정하는 것은 다음 조치에 넣었다(10장).");
}

// ══ 5. 매일 복구 검증 ══
slide("백업은 매일 밤 실제로 되살려 운영 DB와 비교한다",
  `복구 검증은 이 프로젝트의 중심이다. 백업이 '있다'가 아니라 '되살아난다'를 매일 확인한다. 순서: 외부와 끊긴 네트워크에 새 VM을 만든다 → 운영 DB에 표식 한 줄을 넣는다 → 최신 백업과 변경 기록으로 되살린다 → 표식이 있는지, 행 수와 내용 요약값이 운영 DB와 같은지, 각 행의 체크섬과 물리 구조가 맞는지 6가지를 본다 → VM을 지운다. `
  + `${rv.length}회 실행 중 정상 ${rvNormal.length}회는 모두 통과했다. 검증 자체를 믿을 수 있는지 보려고 ${rvTamper.length}회는 복원본의 행 하나를 일부러 바꿨고, 모두 '실패'로 잡았다. `
  + `데이터는 9행에서 시작해 12/4에 5GB(${n0(rvLast.rows)}행)로 늘렸다. 5GB에서 내려받아 쓰기 가능해지기까지 ${rng(rvBig.map((r) => r.writable))}초, VM 생성부터 검증 끝까지 약 2분 40초다. `
  + `한계: 12/4 이후 운영 DB에 새 주문이 들어오지 않아 매일 같은 ${n0(rvLast.rows)}행을 되살렸다. 매일 바뀌는 데이터에서 돌린 기록은 12/4 이전 것뿐이다.`);
{
  // 실행 하나 = 칸 하나, 날짜별로 묶음
  const days = [...new Set(rv.map((r) => r.day))];
  const x0 = M, y0 = Y0 + 0.4, gap = 0.05, dayGap = 0.3, minDay = 0.62;
  const span = (c) => days.reduce((a, d) => a + Math.max(rv.filter((r) => r.day === d).length * (c + gap) - gap, minDay), 0) + dayGap * (days.length - 1);
  let cell = 0.32; while (span(cell) > CW && cell > 0.1) cell -= 0.005;
  txt(`실행 ${rv.length}회 (칸 하나 = 1회)`, { x: x0, y: Y0, w: 6, h: 0.36, fontSize: 16, bold: true, color: TH.dk1 });
  let x = x0;
  days.forEach((d) => {
    const runs = rv.filter((r) => r.day === d);
    runs.forEach((r, i) => {
      const fill = r.fault ? TH.redBg : TH.tealBg, line = r.fault ? TH.red : TH.teal;
      rect(x + i * (cell + gap), y0 + 0.1, cell, 0.55, fill, line, { lw: 1 });
    });
    const w = Math.max(runs.length * (cell + gap) - gap, minDay);
    txt(`12/${Number(d)}`, { x, y: y0 + 0.75, w, h: 0.3, fontSize: 14, align: "center", color: TH.grey });
    x += w + dayGap;
  });
  const ly = y0 + 1.2;
  rect(x0, ly + 0.05, 0.3, 0.3, TH.tealBg, TH.teal, { lw: 1 });
  txt(`정상 실행 → 통과 ${rvNormal.length}회`, { x: x0 + 0.42, y: ly, w: 3.6, h: 0.4, fontSize: 16, color: TH.dk1, valign: "middle" });
  rect(x0 + 4.2, ly + 0.05, 0.3, 0.3, TH.redBg, TH.red, { lw: 1 });
  txt(`일부러 행을 바꿈 → 실패로 잡음 ${rvTamper.length}회`, { x: x0 + 4.62, y: ly, w: 5, h: 0.4, fontSize: 16, color: TH.dk1, valign: "middle" });
  // 아래: 큰 수 셋
  const sy = ly + 0.8, sw = (CW - 0.6) / 3, sh = 1.9;
  [[`${rvNormal.length} / ${rvNormal.length}`, "정상 실행 통과", "검사 6가지 모두 운영 DB와 일치", OK],
   [`${rng(rvBig.map((r) => r.writable))}초`, "5GB 복원 → 쓰기 가능", `${n0(rvLast.rows)}행 · 매일 ${rvBig.length}회`, GR],
   ["새 데이터 없음", "12/4 이후의 한계", "매일 같은 행 수를 되살렸다", NG]]
    .forEach(([big, lab, sub, k], i) => {
      const bx = M + i * (sw + 0.3);
      rect(bx, sy, sw, sh, k.fill, k.line, { lw: 1.25 });
      txt(lab, { x: bx + 0.25, y: sy + 0.15, w: sw - 0.5, h: 0.36, fontSize: 16, bold: true, color: TH.dk1 });
      txt(big, { x: bx + 0.25, y: sy + 0.55, w: sw - 0.5, h: 0.7, fontSize: 30, bold: true, color: TH.dk1, valign: "middle" });
      txt(sub, { x: bx + 0.25, y: sy + 1.3, w: sw - 0.5, h: 0.5, fontSize: 14, color: TH.dk2 });
    });
}

// ══ 6. 재해 범위 ══
slide("장애 범위별: 서버 안에서 끝나는 장애까지만 되살려 봤다",
  `무엇을 잃느냐에 따라 아홉 단계로 나눴다. 위 다섯 줄(DB 프로세스, 데이터 디스크, 실수로 전체 삭제, 저장 디스크 하나, DB 서버 전체)은 실제로 일으켜 되살렸다. `
  + `DB 프로세스: 손으로 죽여 57초에 복귀(보고서 5.3절). 데이터 디스크: 백업 + 변경 기록으로 최신까지, 잃은 데이터 ${rng(rpo)}초(6회). 실수로 전체 삭제: 삭제 직전 시점으로 되돌려 그 전에 응답한 ${del2.acked_before_boundary}건 중 손실 0(12/2). 저장 디스크 하나: Ceph의 다른 사본으로 백업과 검증이 계속 통과. DB 서버 전체: 대기 서버가 자동 승격, 손실 0. `
  + `아래 네 줄은 해 보지 않았거나 막을 수단이 없다. 백업 VM을 잃으면 그 전 시점으로 돌아갈 수 없다. 물리 서버를 잃으면 백업도 같이 잃는다(떨어진 곳의 사본이 없음). 암호화 키 원본은 물리 서버 한 곳에만 있다. 운영 계정에 지우기 권한이 있고 객체 잠금이 꺼져 있어 백업 삭제를 막지 못한다. 공고의 'DR 훈련'에 답하려면 아래 네 줄이 다음 일이다(10장).`);
{
  const cols = [["잃는 것", 3.4], ["백업", 2.0], ["되살리는 길", 3.6], ["결과", CW - 9.0]];
  const rows = [
    ["DB 프로세스", "남음", "다시 시작", "57초에 복귀", "ok"],
    ["DB 데이터 디스크", "남음", "백업 + 변경 기록", `잃은 데이터 ${rng(rpo)}초`, "ok"],
    ["실수로 전체 삭제", "남음", "삭제 직전으로 되돌림", `손실 0 / ${del2.acked_before_boundary}건`, "ok"],
    ["저장 디스크 1개", "남음", "다른 사본 2개", "백업 · 검증 계속 통과", "ok"],
    ["DB 서버 전체", "남음", "대기 서버 자동 승격", "손실 0건", "ok"],
    ["백업 VM 전체", "잃음", "새로 만들고 새 백업", "해 보지 않음", "ng"],
    ["물리 서버(사이트)", "잃음", "없음", "떨어진 사본 없음", "ng"],
    ["암호화 키", "못 풂", "없음", "원본이 한 곳뿐", "ng"],
    ["백업 삭제(사고 · 공격)", "지울 수 있음", "없음", "막는 장치 없음", "ng"],
  ];
  let x = M; const rh = 0.5;
  cols.forEach(([c, w]) => { txt(c, { x: x + 0.15, y: Y0, w: w - 0.2, h: 0.34, fontSize: 15, bold: true, color: TH.grey }); x += w; });
  hline(M, Y0 + 0.42, CW, TH.dk2, 1.25);
  rows.forEach((r, i) => {
    const y = Y0 + 0.48 + i * rh, k = r[4] === "ok" ? OK : NG;
    if (i === 5) hline(M, y - 0.02, CW, TH.dk2, 1.25);
    rect(M + 9.0, y + 0.05, CW - 9.0, rh - 0.1, k.fill, null, { round: false });
    x = M;
    r.slice(0, 4).forEach((v, j) => {
      const w = cols[j][1];
      txt(v, { x: x + 0.15, y, w: w - 0.25, h: rh, fontSize: 16, bold: j === 0 || j === 3, color: j === 3 ? (r[4] === "ok" ? TH.teal : TH.red) : TH.dk1, valign: "middle" });
      x += w;
    });
  });
}

// ══ 7. 발견한 결함 1: 반쪽 복구 ══
slide("가장 위험했던 결함: 데이터 일부만 되살린 채 서비스를 열었다",
  `2026-12-03, 운영 DB를 최신 시점으로 되살리는 도중 DB 서버와 백업 저장소 사이를 일부러 끊었다. PostgreSQL은 변경 기록을 하나씩 받아 다시 적용하는데, 받는 명령이 실패하면 '더 받을 기록이 없다'로 보고 복구를 끝낸다. `
  + `그래서 저장소에 닿지 못한 것을 '기록이 끝났다'로 받아들여, 데이터 일부가 빠진 채 쓰기를 받기 시작했다. 복구 절차는 성공으로 끝났다. 은행이라면 가장 피해야 할 결과다(잘못된 잔액으로 영업 재개). `
  + `해결: 받는 명령을 감싸 두 경우를 나눴다. 정말 없음 → 복구 끝, 닿지 못함·60초 초과 → 복구 자체를 멈춤. 두 번째 방어선으로 승격 직후 위치가 저장소의 마지막 기록에 닿았는지 확인한다. `
  + `재확인: 고친 뒤 같은 단절을 자동으로 ${V.halfPromoteRuns}회 일으켜 반쪽 승격 0회. 끊으면 ${V.cutStop}초 뒤 PostgreSQL이 스스로 멈추고 원래 데이터를 남겼고, 통로를 다시 열고 같은 명령을 실행하면 복구됐다(트러블슈팅 012).`);
{
  const y = Y0 + 0.2, h = 2.7, g = 0.35, w = (CW - 2 * g) / 3;
  [["무슨 일이", "저장소와 끊겼는데\n'기록 끝'으로 판단\n→ 일부 빠진 채 서비스 재개", NG],
   ["고친 것", "'없음'과 '닿지 못함'을 나눔\n닿지 못하면 복구를 멈춤\n+ 승격 직후 위치 확인", GR],
   ["다시 고장 내 확인", `같은 단절 ${V.halfPromoteRuns}회 → 반쪽 승격 0회\n${V.cutStop}초 뒤 스스로 멈춤\n다시 실행하면 복구`, OK]]
    .forEach(([t, s, k], i) => {
      const x = M + i * (w + g);
      node(x, y, w, h, t, s, { ...k, tp: 19, sp: 16 });
      if (i < 2) arrow(x + w, y + h / 2, x + w + g, y + h / 2);
    });
  rect(M, y + h + 0.45, CW, 0.85, TH.bg2, null);
  txt("교훈: 복구 절차가 '성공'으로 끝나도 데이터가 다 왔는지는 따로 확인해야 한다", { x: M + 0.3, y: y + h + 0.45, w: CW - 0.6, h: 0.85, fontSize: 19, bold: true, color: TH.dk1, valign: "middle" });
  source("2026-12-03 · DB 한 대 구조 · 트러블슈팅 012");
}

// ══ 8. 결정: 동기 복제 ══
slide("결정: 주문을 잃지 않는 동기 복제를 고르고 처리량을 내줬다",
  `DB 두 대 사이의 복제 방식을 두고 실험했다. 비동기는 주 서버가 기록하자마자 '접수됐다'고 답하고 대기 서버로는 나중에 보낸다. 동기는 대기 서버가 받았다고 확인한 뒤에 답한다. `
  + `주 서버를 네트워크에서 떼어 냈을 때(초당 20건, 각 1회): 비동기는 떼어 낸 뒤에도 17.6초 동안 답을 했고, 그동안 응답한 352건 중 ${partA.lost}건이 대기 서버에 가지 못하고 사라졌다. 동기는 0건을 잃었지만 쓰기가 ${f1(partS.write_outage_seconds)}초 멈췄다(비동기 ${f1(partA.write_outage_seconds)}초). `
  + `대가: 같은 부하(동시 접속 4개, 30초, 1회)에서 초당 처리 건수가 ${n0(Math.round(a0.tps))} → ${n0(Math.round(s0.tps))}로 줄었고 응답 시간 중앙값은 ${a0.p50_ms.toFixed(1)} → ${s0.p50_ms.toFixed(1)}ms로 늘었다. 대기 서버가 죽으면 쓰기가 ${f1(repCrash)}초 멈춘 뒤 비동기로 내려가 계속 쓴다(강등 허용). `
  + `판단: '접수됐다'고 답한 주문을 잃는 것이 은행에서 가장 나쁜 결과라고 보고 동기 + 강등 허용을 운영값으로 했다. 처리량 절반은 이 규모에선 문제가 없지만, 실제 규모에서 감당되는지는 확인하지 않았다(docs/decisions/09-replication.md).`);
{
  const y = Y0 + 0.15, colW = (CW - 0.5) / 2, h = 3.3;
  const box2 = (x, head, k, items) => {
    rect(x, y, colW, h, k.fill, k.line, { lw: 1.5 });
    txt(head, { x: x + 0.3, y: y + 0.2, w: colW - 0.6, h: 0.45, fontSize: 20, bold: true, color: TH.dk1 });
    items.forEach(([a, b], i) => {
      const iy = y + 0.85 + i * 0.8;
      txt(a, { x: x + 0.3, y: iy, w: colW * 0.48, h: 0.6, fontSize: 16, color: TH.dk2, valign: "middle" });
      txt(b, { x: x + 0.3 + colW * 0.48, y: iy, w: colW * 0.52 - 0.6, h: 0.6, fontSize: 22, bold: true, color: TH.dk1, valign: "middle", align: "right" });
    });
  };
  box2(M, "얻은 것", OK, [["주 서버 고립 시 잃은 주문", `${partA.lost} → 0건`], ["'접수됨' 응답의 사본", "두 서버"]]);  // 주 서버 꺼짐 손실 0은 비동기도 같아 동기의 이득이 아니다
  box2(M + colW + 0.5, "내준 것", NG, [["초당 처리 건수", `${n0(Math.round(a0.tps))} → ${n0(Math.round(s0.tps))}`], ["고립 시 쓰기 멈춤", `${f1(partA.write_outage_seconds)} → ${f1(partS.write_outage_seconds)}초`], ["대기 서버가 죽으면", `${f1(repCrash)}초 멈춤`]]);
  rect(M, y + h + 0.3, CW, 0.8, TH.bg2, null);
  txt("확인하지 않은 것: 실제 주문량에서 처리량이 절반으로 줄어도 되는지", { x: M + 0.3, y: y + h + 0.3, w: CW - 0.6, h: 0.8, fontSize: 18, bold: true, color: TH.dk1, valign: "middle" });
  source("2026-12-04 · 조건마다 1회 · 초당 20건(고립) · 동시 접속 4개 30초(처리량)");
}

// ══ 9. 보고 직전 발견 ══
const driftFrom = driftFailRuns[0].run_id;
slide("보고 준비 중 발견: 매일 점검이 6일째 실패했는데 아무도 몰랐다",
  `이 보고서를 쓰려고 결과 파일을 다시 읽다가 발견했다. 매일 밤 '서버 설정이 코드와 같은지' 점검(드리프트 점검)이 ${driftFrom.slice(4, 6)}/${Number(driftFrom.slice(6, 8))} 실행부터 ${driftFailRuns.length}번 연속 DB 서버 두 대에서 실패했다. `
  + `점검이 DB 서버에서 중간에 멈추므로, 그 뒤의 DB 서버 설정은 6일 동안 아무도 비교하지 않은 상태다. 알림 규칙은 제대로 울렸다(점검 실패 알림이 2026-12-05 05:31(한국 시각)부터 지금까지 켜져 있음). 하지만 알림은 파일에 적히기만 하고 사람에게 가지 않는다. `
  + `원인(추정, 아직 고치지 않음): DB 복제를 붙이면서 넣은 'DB가 뜰 때까지 기다리기' 작업이, 바꾸지 않고 비교만 하는 점검 모드에서는 건너뛰어져 결과값이 비고, 그 빈 값을 검사하다 오류가 난다. 오류 메시지가 이 설명과 맞는다. `
  + `교훈: 알림 규칙을 만드는 것과 알림을 사람이 받는 것은 별개다. 보고 대상에 이 사실을 그대로 넣었다.`);
{
  const y = Y0 + 0.2, h = 2.6, g = 0.35, w = (CW - 2 * g) / 3;
  [["점검", `${driftFailRuns.length}일 연속 실패\nDB 서버 2대에서 중간에 멈춤`, NG],
   ["알림", "12/5 05:31부터 켜져 있음\n규칙은 제대로 울렸다", GR],
   ["사람", "아무도 받지 않음\n알림이 파일에만 적힘", NG]]
    .forEach(([t, s, k], i) => {
      const x = M + i * (w + g);
      node(x, y, w, h, t, s, { ...k, tp: 20, sp: 16 });
      if (i < 2) arrow(x + w, y + h / 2, x + w + g, y + h / 2);
    });
  const by = y + h + 0.4, bw = (CW - 0.4) / 2;
  node(M, by, bw, 1.05, "원인(추정)", "비교만 하는 점검 모드에서 'DB 뜰 때까지 기다리기'가 빈 값", { align: "left", tp: 17, sp: 15 });
  node(M + bw + 0.4, by, bw, 1.05, "할 일", "점검 작업 수정 · 알림을 사람에게 보내는 경로", { align: "left", tp: 17, sp: 15 });
  source(`docs/reports/drift/${driftFrom}.md ~ 최신 · 실패 작업 'patroni : 노드가 실행 상태가 될 때까지 대기'`);
}

// ══ 10. 남은 위험과 다음 조치 ══
slide("다음 조치: 백업을 물리 서버 밖에 하나 더 두는 일이 먼저다",
  "남은 위험을 '잃는 것의 크기'로 순서를 매겼다. 작업 크기는 내 판단이고 재 본 값이 아니다. "
  + "1순위: 백업이 같은 물리 서버 안 Ceph 한 곳에만 있다. 물리 서버를 잃으면 운영 DB와 백업을 함께 잃는다. 다른 장소의 저장소에 두 번째 사본을 두고, 거기서 되살리는 훈련까지 해야 'DR 훈련'이라 할 수 있다. "
  + "2순위: 운영 서버의 백업 계정이 백업을 지울 수 있고 객체 잠금(정해진 기간 동안 아무도 못 지우게 하는 기능)이 꺼져 있다. 랜섬웨어나 실수에 백업이 함께 사라질 수 있다. 오래된 백업 정리는 따로 둔 계정만 하게 한다. "
  + "3순위: 알림이 사람에게 가지 않는다(9장). 메신저나 호출로 보내고, 점검 작업을 고친다. "
  + "4순위: 암호화 키 원본이 물리 서버 한 곳에 평문 파일로 있다. 떨어진 곳에 봉인 사본을 두고 그것으로 복구하는 절차를 훈련한다. "
  + "5순위: 업무 기준 복구 시간 목표가 없다. 목표를 정해야 지금 값(쓰기 멈춤 34~36초 등)이 충분한지 판단할 수 있다.");
{
  const cols = [["순위", 0.9], ["위험", 4.1], ["조치", 4.6], ["작업 크기(판단)", CW - 9.6]];
  const rows = [
    ["1", "백업이 같은 서버 안 한 곳뿐", "떨어진 곳에 두 번째 사본 + 거기서 복구 훈련", "큼"],
    ["2", "운영 계정이 백업을 지울 수 있음", "지우기 권한 분리 · 객체 잠금", "중간"],
    ["3", "알림을 받는 사람이 없음", "점검 작업 수정 · 메신저로 통지", "작음"],
    ["4", "키 원본이 한 곳 · 평문 파일", "떨어진 곳에 봉인 사본 · 복구 절차 훈련", "중간"],
    ["5", "복구 시간 목표가 없음", "업무 기준 목표를 정하고 지금 값과 비교", "작음"],
  ];
  let x = M; const rh = 0.78;
  cols.forEach(([c, w]) => { txt(c, { x: x + 0.15, y: Y0, w: w - 0.2, h: 0.36, fontSize: 15, bold: true, color: TH.grey }); x += w; });
  hline(M, Y0 + 0.45, CW, TH.dk2, 1.25);
  rows.forEach((r, i) => {
    const y = Y0 + 0.52 + i * rh; x = M;
    if (i === 0) rect(M, y + 0.04, CW, rh - 0.08, TH.redBg, null, { round: false });
    r.forEach((v, j) => {
      const w = cols[j][1];
      txt(v, { x: x + 0.15, y, w: w - 0.25, h: rh, fontSize: j === 0 ? 20 : 16, bold: j < 2, color: TH.dk1, valign: "middle", align: j === 0 ? "center" : "left" });
      x += w;
    });
    hline(M, y + rh, CW, TH.line, 0.75);
  });
  source("작업 크기는 판단이다(작음: 하루 안, 중간: 며칠, 큼: 장소 · 장비가 더 필요). 나머지 한계는 보고서 6장.");
}

// ══ 11. 측정의 한계 ══
slide("이 결과를 믿을 수 있는 범위",
  `측정의 한계를 먼저 밝힌다. 규모: 초당 주문 20건, DB 5GB, 물리 서버 한 대. 같은 서버 안의 가상 서버끼리라 네트워크 지연이 거의 없다. 횟수: 대부분 조건마다 1~7회라 평균이나 최악값을 말할 수 없다. `
  + `원인을 확인하지 못한 것: 변경 기록 보내기 주기를 10초로 줄인 직후 오히려 ${before10.lost_acked_orders}건을 잃은 일(재시작 뒤 약 5분 동안 기록이 안 올라감)은 체크포인트를 한 번 일으켜 고쳤고 6회 다시 쟀지만, 왜 그런지는 PostgreSQL 소스로 확인하지 않았다. 고립 실험에서 13.5초까지의 응답이 대기 서버에 닿은 이유도 확인하지 않았다. `
  + `만든 방법: 혼자 AI 코딩 도구를 써서 만들었다. 설계 판단, 장애 시나리오, 결과 검증은 직접 했고, 수치는 모두 결과 파일에서 읽는다(발표 자료 생성기가 값을 단언한다).`);
{
  const y = Y0 + 0.15, colW = (CW - 0.8) / 3, h = 4.0;
  [["규모가 작다", ["초당 주문 20건", "DB 5GB", "물리 서버 1대 · 지연 거의 없음"]],
   ["횟수가 적다", ["조건마다 1~7회", "평균 · 최악값은 말할 수 없음", "업무 목표 없이 잰 값"]],
   ["원인을 모르는 것", [`10초로 줄인 직후 ${before10.lost_acked_orders}건 손실`, "→ 고쳤지만 원인은 추정", "고립 13.5초 경계의 이유"]]]
    .forEach(([head, items], i) => {
      const x = M + i * (colW + 0.4);
      rect(x, y, colW, h, "FFFFFF", TH.dk2);
      txt(head, { x: x + 0.3, y: y + 0.25, w: colW - 0.6, h: 0.45, fontSize: 20, bold: true, color: TH.dk1 });
      hline(x + 0.3, y + 0.85, colW - 0.6, TH.line, 1);
      items.forEach((t, j) => txt(t, { x: x + 0.3, y: y + 1.1 + j * 0.85, w: colW - 0.6, h: 0.7, fontSize: 17, color: TH.dk2, valign: "middle" }));
    });
  source("혼자 AI 코딩 도구로 만들었다. 수치는 생성기가 결과 파일(docs/reports/)에서 읽고 기대값과 맞는지 확인한다.");
}

// ══ 12. 자료 위치 ══
slide("근거 자료",
  "이 보고서의 근거와 작업 기록의 위치다. 보고서(docs/paper.md)가 가장 자세하고, 문제 기록 18건은 현상 → 확인한 것 → 원인 → 해결 → 배운 점 순서다. 매일 복구 검증과 드리프트 점검의 결과 파일은 docs/reports/에 날짜별로 쌓인다. 이 보고서의 버전 이력은 deliverables/report/VERSIONS.md에 있다.");
{
  const items = [
    ["코드와 문서", "github.com/iamywl/infra-failure-drill"],
    ["보고서(가장 자세함)", "docs/paper.md"],
    ["이야기로 읽기", "docs/story/README.md"],
    [`문제 기록 ${V.troubleN}건`, "docs/troubleshooting/"],
    ["결과 파일(매일 쌓임)", "docs/reports/restore-verify/ · drift/ · chaos/ · replication/"],
    ["작업 순서대로 본 발표 자료", "deliverables/ 의 portfolio-early · -late.pptx"],
    ["이 보고서의 버전 이력", "deliverables/report/VERSIONS.md"],
  ];
  items.forEach(([a, b], i) => {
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
