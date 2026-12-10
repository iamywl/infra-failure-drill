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

const VERSION = "2.0";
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
const LB_DROP = 4.2;   // 로드밸런서가 옛 주 서버를 뺀 시각: events.json에 없고 probe.tsv에서 읽은 보고서 그림 117의 값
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
  const y = 4.5, w = (CW - 0.6) / 3, h = 1.6;
  [[`${rvNormal.length} / ${rvNormal.length}`, "매일 실제 복원 검증 통과"], [`${f1(Math.max(...rpo))}초`, "디스크를 잃어도 잃은 데이터"], ["0건", "주 DB 서버가 꺼져도 잃은 주문"]]
    .forEach(([v, l], i) => {
      const x = M + i * (w + 0.3);
      rect(x, y, w, h, TH.bg2, null);
      txt(v, { x: x + 0.3, y: y + 0.2, w: w - 0.6, h: 0.75, fontSize: 34, bold: true, color: TH.teal, valign: "middle" });
      txt(l, { x: x + 0.3, y: y + 1.0, w: w - 0.6, h: 0.4, fontSize: 16, color: TH.dk2 });
    });
}

// ══ 2. 한 장 요약 ══
slide("한 장 요약: 무엇을 왜 만들었고, 무엇을 확인했나",
  "왼쪽부터 읽는다. 문제의식: 백업 작업이 '성공'으로 끝나도 복원될지는 모르고, 이중화를 설정해도 장애 때 넘겨받을지는 모른다. 해 봐야 안다. "
  + "만든 것: 물리 서버 한 대 안에 VM 7대로 주문 서비스, DB 이중화, 백업 저장소, 감시 서버를 코드(Terraform, Ansible)로 만들었다. make up 한 줄이면 빈 서버에서 다시 만들어진다. "
  + `확인한 방법: 장애를 스크립트로 일부러 낸다. 부하 도구가 주문을 넣으며 '응답받은 주문'을 기록하고, 복구 뒤 DB에 남은 주문과 대조해 잃은 것을 센다. 매일 밤에는 최신 백업을 격리된 VM에 실제로 되살려 운영 DB와 비교한다. `
  + `결과: 매일 복원 검증 정상 ${rvNormal.length}회 모두 통과, 디스크를 잃어도 잃은 데이터 최대 ${f1(Math.max(...rpo))}초, 주 서버가 꺼져도 응답한 주문 손실 0건. 그 과정에서 결함을 ${V.troubleN}건 찾아 고쳤다.`);
{
  const y = Y0 + 0.4, h = 3.2;
  flow([["문제의식", "백업 성공 ≠ 복원됨\n이중화 설정 ≠ 넘겨받음\n해 봐야 안다", GR],
        ["만든 것", "물리 서버 1대 · VM 7대\n주문 서비스 · DB 2대\n백업 저장소 · 감시\n전부 코드로", null],
        ["확인한 방법", "장애를 일부러 낸다\n응답받은 주문과\n남은 주문을 대조\n매일 밤 실제 복원", null],
        ["결과", `복원 검증 ${rvNormal.length}회 통과\n잃은 데이터 ≤ ${f1(Math.max(...rpo))}초\n주 서버 꺼짐 손실 0\n결함 ${V.troubleN}건 수정`, OK]], y, h, { tp: 20, sp: 16 });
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
  [["전부 코드로", "make up 한 줄로 다시 생성"], ["일부러 고장 낸다", "주장마다 깨는 실험"], ["잰 것만 쓴다", "추정은 추정이라고"]]
    .forEach(([t, s], i) => node(M + i * (pw + 0.3), py, pw, 0.95, t, s, { tp: 17, sp: 15, fill: TH.bg2, line: TH.bg2 }));
}

// ══ 5. 개념: RPO · RTO ══
slideP("개념 1: 피해는 '잃은 데이터'와 '멈춘 시간'으로 잰다",
  "재해 복구의 두 숫자다. RPO(Recovery Point Objective, 복구 시점 목표)는 장애 때 잃어도 되는 데이터의 양을 시간으로 잰 것이다. 마지막으로 안전하게 보관된 시점부터 장애 순간까지의 데이터가 사라진다. "
  + "RTO(Recovery Time Objective, 복구 시간 목표)는 서비스가 멈춰 있어도 되는 시간이다. 장애 순간부터 다시 쓸 수 있게 될 때까지다. "
  + "이 프로젝트에서 정한 목표는 RPO 10초 하나다(변경 기록을 최소 10초마다 저장소로 보내므로). RTO 목표는 업무 기준이 없어 정하지 않았고 잰 값만 있다. "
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
  node(M, by, bw, 1.15, "이 프로젝트의 목표: RPO 10초", "변경 기록을 최소 10초마다 저장소로 보낸다", { ...OK, align: "left", tp: 18, sp: 15 });
  node(M + bw + 0.4, by, bw, 1.15, "재는 법: 응답받은 주문을 대조", "부하 도구의 기록 vs 복구 뒤 DB에 남은 주문", { align: "left", tp: 18, sp: 15 });
}

// ══ 6. 개념: 백업 세 겹과 시점 복구 ══
slideP("개념 2: 백업 + 변경 기록으로 원하는 순간에 되돌린다",
  "PostgreSQL은 데이터를 바꿀 때마다 그 내용을 먼저 변경 기록(WAL, Write-Ahead Log)에 적는다. 이 기록을 순서대로 다시 적용하면 어느 시점의 데이터든 다시 만들 수 있다. "
  + "그래서 백업은 세 겹이다. 전체 백업(일요일 02:00, 통째로), 변경분 백업(월~토 02:00, 전날과 달라진 부분만), 그리고 WAL(쉬지 않고, 최소 10초마다 저장소로). 도구는 WAL-G이고, 보내기 전에 암호화한다. "
  + "되살릴 때는 가장 가까운 전체(+변경분) 백업을 받은 뒤 WAL을 원하는 순간까지 재생한다. 이것이 시점 복구(PITR, Point-In-Time Recovery)다. 실수로 지운 경우 '지우기 직전'까지만 재생하면 지우기 전 상태로 돌아간다. "
  + "VM 디스크는 백업하지 않는다. 서버는 코드로 다시 만들 수 있고, 다시 만들 수 없는 것은 DB 데이터뿐이다. 각 서버의 설정 파일(/etc)은 Restic으로 매일 따로 백업한다.");
{
  const y = Y0 + 0.25, x0 = M + 1.9, x1 = M + CW - 0.2, span = x1 - x0;
  const lab = (t, yy) => txt(t, { x: M, y: yy, w: 1.8, h: 0.6, fontSize: 16, bold: true, color: TH.dk1, valign: "middle" });
  lab("전체 백업", y); lab("변경분", y + 0.8); lab("WAL", y + 1.6);
  rect(x0, y + 0.05, 1.3, 0.5, TH.dk2, null); txt("일요일", { x: x0, y: y + 0.05, w: 1.3, h: 0.5, fontSize: 15, color: "FFFFFF", align: "center", valign: "middle" });
  ["월", "화", "수", "목"].forEach((d, i) => { const x = x0 + 1.6 + i * 1.35; rect(x, y + 0.85, 1.0, 0.5, TH.grey, null); txt(d, { x, y: y + 0.85, w: 1.0, h: 0.5, fontSize: 15, color: "FFFFFF", align: "center", valign: "middle" }); });
  for (let i = 0; i < 46; i++) rect(x0 + i * (span - 0.1) / 46, y + 1.68, 0.09, 0.44, TH.teal, null, { round: false });
  txt("최소 10초마다 쉬지 않고", { x: x0, y: y + 2.18, w: 4, h: 0.32, fontSize: 14, color: TH.teal });
  const tx = x0 + span * 0.78;
  line(tx, y - 0.1, 0, 2.7, { color: TH.red, width: 2.5 });
  txt("실수로 삭제", { x: tx - 1.0, y: y + 2.55, w: 2.0, h: 0.35, fontSize: 15, bold: true, align: "center", color: TH.red });
  const by = y + 3.15;
  flow([["가장 가까운 백업을 받는다", "일요일 전체 + 목요일 변경분", null], ["WAL을 다시 적용", "삭제 직전에서 멈춘다", null], ["지우기 전 상태로 서비스", "시점 복구(PITR)", OK]], by, 1.05, { tp: 17, sp: 15 });
}

// ══ 7. 개념: 복제와 자동 전환 ══
slideP("개념 3: DB가 두 대면 한 대가 죽어도 이어받는다",
  "백업에서 되살리는 동안은 서비스가 멈춘다. 그래서 DB를 두 대로 두고, 주 서버의 변경 기록을 대기 서버로 계속 흘려보낸다(복제). "
  + "비동기 복제는 주 서버가 기록하자마자 '접수됨'이라고 답하고 대기 서버로는 나중에 보낸다. 빠르지만, 보내기 전에 주 서버가 죽으면 그만큼 잃는다. 동기 복제는 대기 서버가 받았다고 확인한 뒤에 답한다. 잃지 않지만 느리다. "
  + "주 서버가 죽었는지는 누가 판단하나? Patroni가 각 DB 옆에서 돌고, 주 서버는 etcd(세 대가 다수결로 기록을 지키는 저장소)에 '내가 주 서버'라는 임대를 계속 연장한다. 30초(TTL) 동안 연장이 없으면 임대가 풀리고 대기 서버가 넘겨받는다. "
  + "etcd가 세 대인 이유: 두 대가 서로 연락이 끊겼을 때 '누가 주 서버인가'를 다수결로 정해야, 쓰기를 받는 DB가 둘이 되는 사고(split-brain)를 막는다.");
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
  + "서비스 네트워크(192.168.80.0/24): 로드밸런서 1대(HAProxy: 웹 요청 :80, DB 연결 :5432 둘 다의 입구), 웹 서버 2대(Nginx + Flask 주문 앱), DB 2대(PostgreSQL 16 + Patroni, 주 · 대기), 백업 저장소 1대(Ceph, S3 방식, 디스크 3개에 3중 복제), 감시 서버 1대(지표 · 로그 · 알림 · 화면). etcd 세 대는 DB 두 대와 감시 서버에 함께 있다. "
  + "복구 검증 네트워크(192.168.81.0/24)는 외부 · 운영망과 끊겨 있다. 복구 검증 VM은 매일 밤 여기 만들어졌다 지워지고, 물리 서버가 검증하는 동안만 저장소로 가는 읽기 전용 통로(SSH 터널)를 연다. 검증이 운영 DB를 건드릴 길을 없애기 위해서다. "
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
  node(M + 7.4, y1, 1.75, 2.25, "백업 저장소", "Ceph S3\nWAL · 백업\n3중 복제", { tp: 16, sp: 14 });
  arrow(M + 6.95, y1 + 0.47, M + 7.4, y1 + 0.6);
  node(M + 0.2, y1 + 2.65, 6.75, 0.95, "감시 서버", "VictoriaMetrics · Alertmanager · OpenSearch · Grafana", { fill: TH.bg2, line: TH.line, tp: 16, sp: 14 });
  txt("etcd 3대 = DB 2대 + 감시 서버", { x: M + 0.2, y: y1 + 3.7, w: 6.75, h: 0.32, fontSize: 14, color: TH.grey });
  const rx = M + 9.7, rw = CW - 9.7;
  rect(rx, Y0, rw, 2.75, "FFFFFF", TH.grey, { dash: true, round: false });
  txt("격리망 .81.0/24", { x: rx + 0.12, y: Y0 + 0.08, w: rw - 0.2, h: 0.32, fontSize: 13, color: TH.grey });
  node(rx + 0.2, Y0 + 0.55, rw - 0.4, 1.95, "복구 검증 VM", "매일 밤 생성\n되살려 비교\n끝나면 삭제", { ...OK, tp: 16, sp: 14 });
  node(rx, Y0 + 3.3, rw, 1.45, "읽기 전용 통로", "검증 동안만\n물리 서버가 연결", { tp: 16, sp: 14 });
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
  + "repmgr 대신 Patroni: repmgr는 split-brain 방지를 직접 만들어야 하고, 수동 승격으로는 자동 전환 시간을 잴 수 없다. "
  + "Prometheus 대신 VictoriaMetrics 한 덩어리: VM 몇 대 규모에서 수집기를 따로 둘 이유가 없었다. "
  + "Nginx 대신 HAProxy: Nginx 오픈소스판에는 실행 중에 서버 한 대를 비우는 기능이 없어 무중단 패치를 못 한다. VM 이미지 백업은 하지 않았다: VM은 코드로 다시 만들 수 있다.");
{
  table([["필요한 것", 3.0], ["고른 것", 2.6], ["버린 것", 2.4], ["이유", CW - 8.0]], [
    ["가상화", "KVM + libvirt", "Proxmox", "한 겹 더 얹으면 자원 부족"],
    ["백업 저장소", "Ceph RGW", "MinIO", "배포 중단 · 보안 업데이트 끊김"],
    ["자동 전환", "Patroni + etcd", "repmgr", "split-brain 방지를 직접 만들어야"],
    ["지표 수집", "VictoriaMetrics", "Prometheus", "이 규모에선 하나로 충분"],
    ["웹 분산", "HAProxy", "Nginx(오픈소스)", "실행 중 서버 비우기 불가"],
    ["무엇을 백업", "DB 데이터만", "VM 이미지", "VM은 코드로 다시 만든다"],
  ], { y: Y0 + 0.05, rh: 0.68, bold: [0, 1], color: (r, j) => (j === 2 ? TH.grey : null), hl: () => ({ x: M + 3.0, w: 2.6, fill: TH.tealBg }) });
}

// ══ 12. 평상시 흐름 ══
slideP("평상시: 주문은 두 DB에 기록된 뒤에 응답한다",
  "주문 한 건이 지나는 길이다. ① 고객 요청이 로드밸런서(:80)로 온다. ② 로드밸런서가 살아 있는 웹 서버 한 대로 보낸다(상태 점검 /healthz로 죽은 서버는 뺀다). ③ 앱은 DB에도 로드밸런서(:5432)를 거쳐 붙고, 로드밸런서는 지금의 주 서버로 보낸다. "
  + "④ 주 서버는 기록하고 대기 서버가 받았다는 확인을 기다린다(동기 복제). ⑤ 그 뒤에 '접수됨'을 응답한다. "
  + "같은 시각 뒤편에서: 주 서버는 변경 기록(WAL)을 최소 10초마다 백업 저장소로 보낸다. 매일 02:00에 전체 또는 변경분 백업, 03:00에 모든 서버의 설정 파일 백업, 19:30(UTC)에 복구 검증, 20:30(UTC)에 드리프트 점검이 돈다. 감시 서버는 15초마다 모든 서버를 잰다.");
{
  const y = Y0 + 0.15, h = 1.25;
  flow([["고객", "주문 요청", { fill: TH.bg2, line: TH.line }], ["로드밸런서", ":80 → 웹", null], ["웹 서버", "주문 앱", null], ["로드밸런서", ":5432 → 주 DB", null], ["주 DB", "기록", null], ["대기 DB", "받았다고 확인", OK]], y, h, { gap: 0.3, tp: 16, sp: 14 });
  txt("응답은 대기 DB의 확인이 온 뒤에 ('접수됨' = 두 대에 있음)", { x: M, y: y + h + 0.12, w: CW, h: 0.36, fontSize: 15, color: TH.teal, align: "right" });
  const by = y + h + 0.75;
  txt("뒤편에서 늘 도는 일", { x: M, y: by, w: 5, h: 0.38, fontSize: 17, bold: true, color: TH.dk1 });
  const items = [["WAL → 저장소", "최소 10초마다"], ["DB 백업", "02:00 일 전체 · 평일 변경분"], ["설정 파일 백업", "03:00 모든 서버"], ["복구 검증", "매일 밤 격리 VM"], ["드리프트 점검", "매일 밤 코드와 비교"], ["감시", "15초마다 모든 서버"]];
  const iw = (CW - 0.15 * 5) / 6;
  items.forEach(([t, s], i) => node(M + i * (iw + 0.15), by + 0.5, iw, 1.3, t, s, { fill: TH.bg2, line: TH.line, tp: 15, sp: 14 }));
}

// ══ 13. 재해 범위와 대응 수단 ══
PART = "재해 복구";
slideP("재해 범위별 대응: 무엇을 잃느냐에 따라 되살리는 수단이 다르다",
  "잃는 것의 크기로 나눴다. DB 프로세스가 죽으면 Patroni가 다시 띄운다. DB 서버 하나를 통째로 잃으면 대기 서버가 자동으로 넘겨받는다(손실 0, 34.3초). 데이터 디스크를 잃으면 백업 + WAL로 최신까지 되살린다(잃은 데이터 2.3~8.9초). "
  + "누가 실수로 지우면 복제가 그 실수까지 복사하므로(2초 뒤 대기 서버에서도 사라졌다), 시점 복구로 지우기 직전으로 돌아간다. 설정 파일이 깨지면 Restic에서 그 파일을 되살린다. 저장소 디스크 하나를 잃으면 Ceph의 다른 사본 두 개가 있다. "
  + "여기까지는 실제로 일으켜 되살렸다. 그 아래, 백업 서버나 물리 서버 자체를 잃는 경우와 암호화 키 · 백업 삭제는 막는 수단이 없거나 해 보지 않았다. 공고의 'DR 훈련'에 완전히 답하려면 이것이 다음 일이다.");
{
  table([["잃는 것", 3.0], ["되살리는 수단", 3.4], ["자동/수동", 1.7], ["잰 결과", CW - 8.1]], [
    ["DB 서버 하나", "대기 서버 자동 승격 (Patroni)", "자동", `손실 0 · ${f1(crashA.write_outage_seconds)}초`, "ok"],
    ["DB 데이터 디스크", "백업 + WAL로 최신까지 (WAL-G)", "수동 1줄", `잃은 데이터 ${rng(rpo)}초`, "ok"],
    ["실수로 전체 삭제", "삭제 직전으로 시점 복구", "수동 1줄", `손실 0 / ${del9.acked_before_boundary}건 · ${f1(del9.measured_rto_seconds)}초`, "ok"],
    ["설정 파일", "Restic에서 그 파일만", "수동 1줄", "9.6~12.2초", "ok"],
    ["저장소 디스크 하나", "Ceph의 다른 사본 2개", "자동", "백업 · 검증 계속 통과", "ok"],
    ["백업 서버 · 물리 서버", "없음 (떨어진 사본 없음)", "—", "해 보지 않음", "ng"],
    ["암호화 키 · 백업 삭제", "없음 (원본 한 곳 · 지울 수 있음)", "—", "막는 장치 없음", "ng"],
  ], { y: Y0 + 0.05, rh: 0.58, bold: [0, 3], color: (r, j) => (j === 3 ? (r[4] === "ok" ? TH.teal : TH.red) : null),
       hl: (r) => ({ x: M + 8.1, w: CW - 8.1, fill: r[4] === "ok" ? TH.tealBg : TH.redBg }) });
  source("설정 파일: 로드밸런서 9.6초 · DB 접속 설정 12.1~12.2초(각 2회, 보고서 5.12절). 수동 1줄 = ansible-playbook 한 번");
}

// ══ 14. 복구 흐름 A: 자동 전환 ══
slideP(`실제 흐름 1: 주 DB 전원을 뽑으면 ${f1(crashA.write_outage_seconds)}초 뒤 돌아온다`,
  `12/4, 초당 20건의 주문을 넣으면서 주 DB 서버 VM의 전원을 강제로 껐다(비동기 · TTL 30, 실행 20261204-050827). 0초: 끔. +${f1(LB_DROP)}초: 로드밸런서가 응답 없는 옛 주 서버를 연결 대상에서 뺀다(1초마다 묻는 상태 확인). `
  + `+${f1(tEv("t_new_primary"))}초: etcd의 임대(TTL 30초)가 풀려 대기 서버의 Patroni가 승격한다. 그 직후 로드밸런서가 새 주 서버를 찾아 넣는다. +${f1(crashA.write_outage_seconds)}초: 주문이 다시 성공한다. `
  + `응답받은 주문 중 잃은 것은 0건이다. 쓰기 중단의 대부분은 '정말 죽었나'를 기다리는 30초다. TTL을 10초로 줄이면 24.2초였지만, 패킷이 40% 빠지는 불안정한 망에서는 오히려 흔들려서 30초를 유지했다. 동기 복제에서 같은 실험은 ${f1(crashS.write_outage_seconds)}초였다.`);
{
  const lanes = [["주 DB", "꺼짐"], ["로드밸런서", ""], ["etcd · Patroni", ""], ["대기 DB", ""], ["주문", ""]];
  const x0 = M + 2.2, x1 = M + CW - 0.2, tmax = 40, sx = (t) => x0 + (x1 - x0) * t / tmax, y0 = Y0 + 0.3, lh = 0.72;
  lanes.forEach(([l], i) => { txt(l, { x: M, y: y0 + i * lh, w: 2.1, h: lh - 0.1, fontSize: 16, bold: true, color: TH.dk1, valign: "middle" }); hline(M, y0 + (i + 1) * lh - 0.05, CW, TH.line, 0.5); });
  const ev = (t, lane, lab, k) => {
    const x = sx(t);
    rect(x - 0.08, y0 + lane * lh + 0.17, 0.16, 0.3, (k || {}).line || TH.dk2, null, { round: false });
    txt(lab, { x: x + 0.15, y: y0 + lane * lh + 0.05, w: 3.2, h: 0.55, fontSize: 15, color: TH.dk1, valign: "middle" });
  };
  ev(0, 0, "0초 전원 끔", NG);
  ev(LB_DROP, 1, `+${f1(LB_DROP)}초 옛 주 서버를 뺌`);
  rect(sx(0.2), y0 + 2 * lh + 0.2, sx(tEv("t_new_primary")) - sx(0.2) - 0.1, 0.26, TH.bg2, TH.grey, { lw: 0.75 });
  txt("임대가 풀리길 기다림 (TTL 30초)", { x: sx(4), y: y0 + 2 * lh + 0.17, w: 4.5, h: 0.32, fontSize: 14, color: TH.dk2, valign: "middle" });
  ev(tEv("t_new_primary"), 3, `+${f1(tEv("t_new_primary"))}초 승격`, OK);
  rect(sx(0), y0 + 4 * lh + 0.2, sx(crashA.write_outage_seconds) - sx(0), 0.26, TH.redBg, TH.red, { lw: 0.75 });
  txt(`쓰기 멈춤 ${f1(crashA.write_outage_seconds)}초`, { x: sx(8), y: y0 + 4 * lh + 0.17, w: 3, h: 0.32, fontSize: 14, bold: true, color: TH.red, valign: "middle" });
  ev(crashA.write_outage_seconds, 4, "다시 성공", OK);
  const by = y0 + 5 * lh + 0.25, bw = (CW - 0.6) / 3;
  [["잃은 주문", "0건", OK], ["쓰기 멈춤", `${f1(crashA.write_outage_seconds)}초 (동기 ${f1(crashS.write_outage_seconds)}초)`, GR], ["대부분은", "'죽었나' 기다리는 30초", GR]]
    .forEach(([a, b, k], i) => node(M + i * (bw + 0.3), by, bw, 0.95, b, a, { ...k, tp: 18, sp: 14 }));
}

// ══ 15. 복구 흐름 B: 실수 삭제 → 시점 복구 ══
slideP("실제 흐름 2: 누가 주문을 전부 지우면, 지우기 직전으로 되돌린다",
  `12/4, 5GB DB에서 주문 테이블을 통째로 지웠다(실행 20261204-035646). 복제는 실수까지 복사해서 2초 뒤 대기 서버에서도 사라졌다. 이중화로는 막을 수 없는 사고다. `
  + `운영자가 ansible-playbook pitr-restore.yml -e target_time=<삭제 직전>을 한 번 실행하면 다섯 단계가 돈다. ① 확인: 시각 형식, 쓸 백업, 저장소의 마지막 WAL(아무것도 바꾸지 않음). ② 대기 서버부터 멈추고(주 서버를 먼저 멈추면 대기 서버가 승격해 버린다) etcd의 클러스터 기록을 지운다. `
  + `③ 주 서버의 데이터 디렉터리를 옆으로 옮기고(지우지 않음), WAL-G로 백업을 받아 삭제 직전까지 WAL을 재생한다. ④ Patroni를 다시 켜면 넘겨받고, 로드밸런서가 찾아 서비스가 돌아온다. ⑤ 나머지 서버는 새 주 서버의 복사본으로 대기 서버가 된다. `
  + `결과: 삭제 전에 응답받은 ${del9.acked_before_boundary}건은 하나도 잃지 않았다. 삭제부터 다시 성공까지 ${f1(del9.measured_rto_seconds)}초(그중 서비스가 실제로 멈춘 시간 ${f1(del9.service_outage_seconds)}초). 대가: 삭제 뒤 복구 전까지 받은 주문도 함께 되돌려져 ${del9.acked_missing_total}건이 사라졌다. 시점 복구는 '그 뒤의 모든 것'을 버린다.`);
{
  const y = Y0 + 0.1, h = 1.55;
  flow([["확인", "백업 · 마지막 WAL\n아무것도 안 바꿈", null], ["클러스터 멈춤", "대기 서버부터\netcd 기록 지움", null], ["복원 · 재생", "WAL-G로 받아\n삭제 직전까지", null], ["넘겨받기", "Patroni 재시작\n로드밸런서가 찾음", OK], ["대기 서버 재생성", "새 주 서버를\n복사", null]], y, h, { gap: 0.25, tp: 16, sp: 14 });
  txt("운영자: ansible-playbook pitr-restore.yml -e target_time=<삭제 직전>   (한 줄)", { x: M, y: y + h + 0.15, w: CW, h: 0.36, fontSize: 15, color: TH.dk2 });
  const by = y + h + 0.75, bw = (CW - 0.6) / 3;
  [[`삭제 전 응답 ${del9.acked_before_boundary}건`, "손실 0건", OK], ["삭제 → 다시 성공", `${f1(del9.measured_rto_seconds)}초`, GR], ["대가: 삭제 뒤 받은 주문", `${del9.acked_missing_total}건 함께 사라짐`, NG]]
    .forEach(([a, b, k], i) => node(M + i * (bw + 0.3), by, bw, 1.35, b, a, { ...k, tp: 22, sp: 15 }));
  source("5GB(2,600만 행) · 초당 20건 · 1회 · 사람이 삭제를 알아채는 시간은 빼고 잼");
}

// ══ 16. 매일 복구 검증 ══
slideP("증거: 매일 밤 백업을 격리 VM에 실제로 되살린다",
  `백업이 있다는 것과 되살아난다는 것은 다르다. 그래서 매일 밤 자동으로 확인한다(make restore-verify, 호스트 타이머). ① 격리 네트워크에 새 VM을 만든다. ② 운영 DB에 그 날의 표식 한 줄을 넣고, 비교할 기준값(행 수, 내용 요약값)을 적는다. `
  + `③ 저장소에서 최신 백업과 WAL을 받아 되살린다. ④ 여섯 가지를 대조한다: 표식이 있나, 행 수가 같나, 내용 요약값이 같나, 각 행의 체크섬이 맞나, 물리 구조 검사(pg_amcheck), 복원본이 운영 백업 저장소에 쓰지 않게 막혔나. ⑤ VM을 지우고 결과를 남긴다(실패하면 알림). `
  + `${rv.length}회 실행 중 정상 ${rvNormal.length}회 모두 통과. 검증 자체를 믿을 수 있는지 보려고 ${rvTamper.length}회는 복원본의 행 하나를 일부러 바꿨고 모두 '실패'로 잡았다. 5GB에서 내려받아 쓰기 가능까지 ${rng(rvBig.map((r) => r.writable))}초, 전체 약 2분 40초. `
  + `한계: 12/4 이후 운영 DB에 새 주문이 들어오지 않아 매일 같은 ${n0(rvLast.rows)}행을 되살렸다.`);
{
  const y = Y0 + 0.05, h = 1.25;
  flow([["격리 VM 생성", "외부와 끊긴 망", null], ["표식 넣기", "운영 DB 기준값", null], ["되살리기", "최신 백업 + WAL", null], ["6가지 대조", "표식 · 행 수 · 내용\n체크섬 · 구조 · 보호", OK], ["VM 삭제", "결과 기록 · 알림", null]], y, h, { gap: 0.25, tp: 16, sp: 13 });
  const days = [...new Set(rv.map((r) => r.day))];
  const ty = y + h + 0.45, gap = 0.05, dayGap = 0.3, minDay = 0.62;
  const span = (c) => days.reduce((a, d) => a + Math.max(rv.filter((r) => r.day === d).length * (c + gap) - gap, minDay), 0) + dayGap * (days.length - 1);
  let cell = 0.32; while (span(cell) > CW && cell > 0.1) cell -= 0.005;
  txt(`실행 ${rv.length}회 (칸 하나 = 1회, 주황 = 일부러 망친 복원본을 '실패'로 잡음)`, { x: M, y: ty, w: CW, h: 0.34, fontSize: 15, bold: true, color: TH.dk1 });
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
  [["18개", "1~7단계 시나리오"], ["15개", "문제가 드러나 고침"], ["4개", "복구 절차를 고장 냄"], [`${V.troubleN}건`, "문제 기록"]]
    .forEach(([a, b], i) => {
      const x = M + i * (bw + 0.3);
      rect(x, by, bw, 1.55, TH.bg2, null);
      txt(a, { x: x + 0.25, y: by + 0.15, w: bw - 0.5, h: 0.7, fontSize: 30, bold: true, color: TH.dk1, valign: "middle" });
      txt(b, { x: x + 0.25, y: by + 0.9, w: bw - 0.5, h: 0.5, fontSize: 15, color: TH.dk2 });
    });
}

// ══ 18. 결함 1 ══
slideP("결함 1: 데이터 일부만 되살린 채 서비스를 열었다",
  `가장 위험했던 결함이다(12/3, 트러블슈팅 012). 시점 복구 도중 DB 서버와 백업 저장소 사이를 일부러 끊었다. PostgreSQL은 WAL을 하나씩 받아 재생하는데, 받는 명령이 실패하면 이유를 묻지 않고 '더 받을 기록이 없다 → 복구 끝'으로 본다. `
  + `그래서 '저장소에 닿지 못함'을 '기록이 끝남'으로 받아들여, 데이터 일부가 빠진 채 승격하고 쓰기를 받기 시작했다. 복구 절차는 성공처럼 끝났다. 은행이라면 틀린 잔액으로 영업을 재개한 셈이다. `
  + `판단: 실패를 둘로 나눠야 한다. 받는 명령을 감싸는 스크립트(ti-wal-restore)를 만들어, WAL-G가 '정말 없음'(종료 코드 74)이라고 하면 1(재생 끝), 그 밖의 실패나 60초 초과는 126(PostgreSQL이 복구 자체를 멈추는 값)을 돌려준다. 두 번째 방어선으로 승격 직후 위치가 저장소의 마지막 WAL에 닿았는지 확인한다. `
  + `재확인: 같은 단절을 자동으로 ${V.halfPromoteRuns}회 일으켜 반쪽 승격 0회. 끊으면 ${V.cutStop}초 뒤 PostgreSQL이 스스로 멈추고 원래 데이터를 남겼고, 통로를 다시 열고 같은 명령을 실행하면 복구됐다.`);
{
  const y = Y0 + 0.15, h = 2.55;
  flow([["무슨 일이", "저장소와 끊겼는데\n'기록 끝'으로 판단\n→ 일부 빠진 채 서비스", NG], ["원인", "PostgreSQL은 받기 실패를\n이유 없이 '끝'으로 본다", GR], ["고친 것", "'없음'과 '닿지 못함'을 나눔\n닿지 못하면 복구를 멈춤\n+ 승격 직후 위치 확인", null], ["다시 고장 내 확인", `같은 단절 ${V.halfPromoteRuns}회\n반쪽 승격 0회\n${V.cutStop}초 뒤 스스로 멈춤`, OK]], y, h, { tp: 18, sp: 15, gap: 0.3 });
  rect(M, y + h + 0.4, CW, 0.85, TH.bg2, null);
  txt("배운 것: 복구 절차가 '성공'으로 끝나도, 데이터가 끝까지 왔는지는 따로 확인해야 한다", { x: M + 0.3, y: y + h + 0.4, w: CW - 0.6, h: 0.85, fontSize: 18, bold: true, color: TH.dk1, valign: "middle" });
  source("2026-12-03 · DB 한 대 구조 · 트러블슈팅 012");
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

// ══ 21. 판단: 동기 복제 ══
slideP("판단: 처리량을 내주고 동기 복제를 골랐다",
  `DB 두 대의 복제 방식을 같은 장애로 비교했다(12/4, 각 1회). 주 서버를 네트워크에서 떼어 냈더니, 비동기는 떼어 낸 뒤에도 17.6초 동안 답을 했고 그동안 응답한 352건 중 ${partA.lost}건이 대기 서버에 가지 못해 승격 뒤 사라졌다. 동기는 대기 서버의 확인을 못 받으니 처음부터 답하지 않았고 손실 0건, 대신 쓰기가 ${f1(partS.write_outage_seconds)}초 멈췄다(비동기 ${f1(partA.write_outage_seconds)}초). `
  + `대가: 같은 부하(동시 접속 4개, 30초)에서 초당 처리 건수 ${n0(Math.round(a0.tps))} → ${n0(Math.round(s0.tps))}, 응답 시간 중앙값 ${a0.p50_ms.toFixed(1)} → ${s0.p50_ms.toFixed(1)}ms. 대기 서버가 죽으면 쓰기가 ${f1(repCrash)}초 멈춘 뒤 비동기로 내려가 계속 쓴다(강등 허용. 내려가지 않는 엄격 모드는 88.0초). `
  + `판단 근거: '접수됨'이라고 답한 주문을 잃는 것이 은행에서 가장 나쁜 결과다. 멈춤은 고객이 다시 시도하면 되지만, 잃은 주문은 고객도 은행도 모른다. 그래서 동기 + 강등 허용을 운영값으로 정했다. 처리량이 절반이 되어도 이 규모에선 문제가 없지만, 실제 규모에서 감당되는지는 확인하지 않았다(docs/decisions/09-replication.md).`);
{
  const y = Y0 + 0.1, colW = (CW - 0.5) / 2, h = 2.75;
  const box2 = (x, head, k, items) => {
    rect(x, y, colW, h, k.fill, k.line, { lw: 1.5 });
    txt(head, { x: x + 0.3, y: y + 0.18, w: colW - 0.6, h: 0.45, fontSize: 19, bold: true, color: TH.dk1 });
    items.forEach(([a, b], i) => {
      const iy = y + 0.8 + i * 0.62;
      txt(a, { x: x + 0.3, y: iy, w: colW * 0.5, h: 0.5, fontSize: 16, color: TH.dk2, valign: "middle" });
      txt(b, { x: x + 0.3 + colW * 0.5, y: iy, w: colW * 0.5 - 0.6, h: 0.5, fontSize: 20, bold: true, color: TH.dk1, valign: "middle", align: "right" });
    });
  };
  box2(M, "얻은 것", OK, [["주 서버 고립 시 잃은 주문", `${partA.lost} → 0건`], ["'접수됨'의 의미", "두 대에 있음"]]);
  box2(M + colW + 0.5, "내준 것", NG, [["초당 처리 건수", `${n0(Math.round(a0.tps))} → ${n0(Math.round(s0.tps))}`], ["고립 시 쓰기 멈춤", `${f1(partA.write_outage_seconds)} → ${f1(partS.write_outage_seconds)}초`], ["대기 서버가 죽으면", `${f1(repCrash)}초 멈춤`]]);
  rect(M, y + h + 0.3, CW, 1.0, TH.bg2, null);
  txt("근거: 멈춤은 고객이 다시 시도하면 되지만, '접수됨' 뒤에 잃은 주문은 고객도 은행도 모른다", { x: M + 0.3, y: y + h + 0.3, w: CW - 0.6, h: 1.0, fontSize: 18, bold: true, color: TH.dk1, valign: "middle" });
  source("2026-12-04 · 조건마다 1회 · 실제 규모에서 처리량이 감당되는지는 확인하지 않음");
}

// ══ 22. 반복 운영 작업 ══
slideP("반복 운영 작업도 실제로 재 봤다: 무중단 패치와 매일 설정 점검",
  `무중단 패치: 웹 서버를 그냥 재부팅하면 로드밸런서가 죽었다고 판단하기 전까지 그쪽으로 간 요청이 실패한다. 그래서 한 대씩 로드밸런서에서 비우고 → 처리 중인 요청을 기다리고 → 패치 · 재부팅 → 상태 확인 → 다시 넣는다(ansible/rolling-patch.yml). 실제 보안 패치에서 요청 ${n0(patchR.requests_total)}건 중 실패 0건, 비우지 않은 재현은 ${n0(patchN.requests_total)}건 중 ${patchN.requests_failed}건 실패(각 1회). `
  + `드리프트 점검: 매일 밤 Ansible을 '바꾸지 않고 비교만' 하는 모드로 돌려 실제 서버가 코드와 다르면 알린다. 일부러 6가지를 어긋나게 한 훈련에서 5건을 잡았다. 놓친 1건(코드에 없는 방화벽 규칙이 생김)은 구조적 한계다. Ansible은 '있어야 할 것'만 본다. `
  + `그리고 이 포트폴리오를 준비하다 발견했다: 이 점검이 12/4부터 ${driftFailRuns.length}일 연속 DB 서버에서 중간에 실패했다. 알림 규칙은 12/5 05:31부터 제대로 울리고 있었지만, 알림이 파일에만 적혀 아무도 보지 않았다. 원인은 DB 복제를 붙이며 넣은 'DB가 뜰 때까지 기다리기' 작업이 비교 모드에서 건너뛰어져 빈 값이 되는 것으로 추정한다(아직 고치지 않음). 알림을 만드는 것과 사람이 받는 것은 다르다.`);
{
  const y = Y0 + 0.1, bw = (CW - 0.5) / 2, h = 2.1;
  node(M, y, bw, h, `패치 중 실패 0 / ${n0(patchR.requests_total)}건`, `한 대씩 비우고 → 패치 → 확인 → 복귀\n비우지 않으면 ${patchN.requests_failed} / ${n0(patchN.requests_total)}건 실패`, { ...OK, tp: 20, sp: 15 });
  node(M + bw + 0.5, y, bw, h, "어긋남 6건 중 5건 탐지", "매일 밤 '비교만' 하는 모드로 점검\n놓친 1건: 코드에 없는 방화벽 규칙", { tp: 20, sp: 15 });
  const by = y + h + 0.35;
  txt("이 포트폴리오를 준비하다 발견한 것", { x: M, y: by, w: CW, h: 0.38, fontSize: 17, bold: true, color: TH.red });
  flow([["점검", `${driftFailRuns.length}일 연속 실패\nDB 서버에서 중간에 멈춤`, NG], ["알림", "12/5 05:31부터 켜져 있음\n규칙은 제대로 울림", GR], ["사람", "아무도 못 봄\n알림이 파일에만 적힘", NG]], by + 0.5, 1.35, { tp: 17, sp: 14 });
}

// ══ 23. 공고와의 대응 ══
PART = "정리";
slideP("공고가 요구하는 일과 이 프로젝트의 근거",
  "공고 문장마다 이 프로젝트에서 근거가 되는 것을 붙였다. 서버 · 가상화 운영: KVM 위 VM 7대를 Terraform · Ansible로 만들고 다시 만든다. 데이터 보호 · 복구 테스트: 매일 실제 복원 검증, 디스크 손실 · 실수 삭제 · 저장소 단절 실험. "
  + "재해 복구 요구사항 이해와 DR 훈련: 서버 · 데이터 단위 장애는 실제로 일으켜 되살렸고 잃은 데이터 · 멈춘 시간을 쟀다. 사이트 단위(물리 서버 · 백업 서버 손실, 원격지 전환)는 해 보지 못했다. "
  + "이상 징후 탐지 · 재발 방지: 장애를 내서 알림이 오는지 확인하고, 문제마다 현상 → 원인 → 해결 → 배운 점을 18건 기록. 반복 업무 자동화: make up 한 줄, 매일 복구 검증 · 드리프트 점검, 무중단 패치 플레이북. "
  + "보안 · 감사: 백업 암호화, 용도별 저장소 계정, 비밀 파일 읽기 감사(auditd), CIS 기준 보안 강화. 보여 주지 못하는 것: 실서비스 운영 경험, 금융권 감사 대응, 물리 하드웨어.");
{
  table([["공고의 일", 3.6], ["이 프로젝트의 근거", CW - 3.6]], [
    ["서버 · 가상화 운영", "KVM 위 VM 7대 · Terraform + Ansible · make up 한 줄로 다시 생성"],
    ["데이터 보호 · 복구 테스트", `매일 격리 VM 실제 복원 ${rvNormal.length}회 통과 · 디스크 손실 · 실수 삭제 · 저장소 단절 실험`],
    ["재해 복구 · DR 훈련", "서버 · 데이터 단위는 일으켜 되살림 · 사이트 단위는 못 해 봄"],
    ["이상 징후 · 재발 방지", `장애를 내서 알림 확인 · 문제 기록 ${V.troubleN}건(현상 → 원인 → 해결)`],
    ["반복 업무 자동화", "매일 복구 검증 · 드리프트 점검 · 무중단 패치 플레이북"],
    ["보안 · 감사", "백업 암호화 · 용도별 계정 · 비밀 파일 읽기 감사 · 보안 강화"],
  ], { y: Y0 + 0.05, rh: 0.66, bold: [0], hl: (r, i) => (i === 2 ? { fill: TH.redBg } : null) });
  source("보여 주지 못하는 것: 실서비스 운영 경험 · 금융권 감사 대응 · 물리 하드웨어 · 사이트 단위 DR");
}

// ══ 24. 한계와 다음 할 일 ══
slideP("한계와 다음 할 일: 백업을 서버 밖에 하나 더",
  "결과를 믿을 수 있는 범위: 초당 주문 20건, DB 5GB, 물리 서버 한 대, 조건마다 1~7회. 평균이나 최악값을 말할 수 있는 횟수가 아니고, 업무 기준 복구 시간 목표 없이 잰 값이다. "
  + "다음 할 일을 잃는 것의 크기 순으로 적었다. 1. 백업이 같은 물리 서버 안 한 곳뿐이다 → 다른 장소에 두 번째 사본을 두고 거기서 되살리는 훈련(이것이 사이트 단위 DR 훈련이다). "
  + "2. 운영 서버의 백업 계정이 백업을 지울 수 있고 객체 잠금이 꺼져 있다 → 지우기 권한을 정리 전용 계정으로 분리, 객체 잠금. 3. 알림이 사람에게 가지 않는다 → 메신저 · 호출로 보내고 드리프트 점검 수정. "
  + "4. 암호화 키 원본이 물리 서버 한 곳에 있다 → 떨어진 곳에 봉인 사본, 그것으로 복구하는 절차 훈련. 5. 복구 시간 목표가 없다 → 업무 기준으로 정하고 지금 값과 비교. "
  + "작업 크기는 판단이다(작음: 하루 안, 중간: 며칠, 큼: 장소 · 장비가 더 필요).");
{
  const lw = 3.4;
  txt("믿을 수 있는 범위", { x: M, y: Y0, w: lw, h: 0.38, fontSize: 17, bold: true, color: TH.dk1 });
  [["규모", "초당 20건 · 5GB · 서버 1대"], ["횟수", "조건마다 1~7회"], ["목표", "RPO 10초 하나뿐"]]
    .forEach(([a, b], i) => node(M, Y0 + 0.5 + i * 1.25, lw, 1.05, a, b, { fill: TH.bg2, line: TH.line, tp: 17, sp: 15 }));
  const tx = M + lw + 0.5, tw = CW - lw - 0.5;
  txt("다음 할 일 (잃는 것이 큰 순서)", { x: tx, y: Y0, w: tw, h: 0.38, fontSize: 17, bold: true, color: TH.dk1 });
  [["1", "백업을 물리 서버 밖에 하나 더 + 거기서 복구 훈련", "큼"], ["2", "백업 지우기 권한 분리 · 객체 잠금", "중간"], ["3", "알림을 사람에게 · 드리프트 점검 수정", "작음"], ["4", "암호화 키 봉인 사본 · 복구 절차 훈련", "중간"], ["5", "업무 기준 복구 시간 목표 정하기", "작음"]]
    .forEach(([n, t, s], i) => {
      const yy = Y0 + 0.5 + i * 0.74;
      rect(tx, yy, tw, 0.64, i === 0 ? TH.redBg : "FFFFFF", i === 0 ? TH.red : TH.line);
      txt(n, { x: tx + 0.15, y: yy, w: 0.4, h: 0.64, fontSize: 19, bold: true, color: TH.dk1, valign: "middle", align: "center" });
      txt(t, { x: tx + 0.7, y: yy, w: tw - 2.0, h: 0.64, fontSize: 16, bold: i === 0, color: TH.dk1, valign: "middle" });
      txt(s, { x: tx + tw - 1.2, y: yy, w: 1.0, h: 0.64, fontSize: 15, color: TH.grey, valign: "middle", align: "right" });
    });
  source("작업 크기는 판단이다(작음: 하루 안, 중간: 며칠, 큼: 장소 · 장비가 더 필요). 나머지 한계는 보고서 6장");
}

// ══ 25. 자료 ══
slideP("근거 자료",
  "이 발표 자료의 근거와 작업 기록의 위치다. 보고서(docs/paper.md)가 가장 자세하고, 문제 기록 18건은 현상 → 확인한 것 → 원인 → 해결 → 배운 점 순서다. 매일 복구 검증과 드리프트 점검의 결과 파일은 docs/reports/에 날짜별로 쌓인다. 버전 이력은 deliverables/report/VERSIONS.md.");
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
