// 포트폴리오용 발표 자료 생성기: 초기편(1~7단계, 12/1~2)과 후기편(8·9단계, 12/3~4) 두 덱을 낸다.
// 면접관이 3분 안에 읽는 제출용 요약본이다. 상세 증빙은 deliverables/infra-failure-drill-slides.pptx와 docs/paper.md에 있고 마지막 장에서 가리킨다.
//
//   DECK=early|late NODE_PATH=<pptxgenjs가 있는 node_modules> node docs/slides/gen_portfolio.js     (DECK를 안 주면 둘 다 만든다는 안내만 낸다)
//   둘을 한 번에: docs/slides/build_portfolio.sh
//
// 약속(상세 발표 자료와 같다): 바탕은 흰색, 슬라이드에는 이름표만 쓰고 설명은 발표자 노트에 둔다. 청록 = 통과·해결, 주황 = 문제.
// 수치: 결과 파일(docs/reports/)에서 읽을 수 있는 것은 읽고, 읽을 수 없는 것(복구 검증 횟수 등)은 보고서(docs/paper.md)의 해당 절과 같은 고정값 V에 절 번호를 적었다.
// 보고서 값이 바뀌면 여기도 바꾼다.
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "../..");
const REPORTS = path.join(ROOT, "docs/reports");
const DECK = process.env.DECK;
if (DECK !== "early" && DECK !== "late") { console.error("DECK=early 또는 DECK=late를 준다(docs/slides/build_portfolio.sh가 둘 다 만든다)"); process.exit(2); }
const LABEL = DECK === "early" ? "초기편" : "후기편";
const OUT = process.env.TI_OUT || path.join(ROOT, "deliverables", `infra-failure-drill-portfolio-${DECK}.pptx`);
const REPO_URL = "https://github.com/iamywl/infra-failure-drill";
// 상세 발표 자료의 장 수는 실제 파일에서 센다(검토 회차마다 바뀐다).
const DETAIL = path.join(ROOT, "deliverables", "infra-failure-drill-slides.pptx");
const detailN = require("child_process").execFileSync("unzip", ["-Z1", DETAIL], { encoding: "utf8" })
  .split("\n").filter((l) => /^ppt\/slides\/slide\d+\.xml$/.test(l)).length;
const readJson = (p) => JSON.parse(fs.readFileSync(path.join(REPORTS, p), "utf8"));
const readLines = (p) => fs.readFileSync(path.join(REPORTS, p), "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
const f1 = (v) => Number(v).toFixed(1);

// ── 9단계 결과 파일(각 1회) ──
const R9 = (id) => readJson(`replication/20261204-${id}/result.json`);
const part = { async: R9("052428-partition"), sync: R9("060535-partition") };
const crash = [R9("050827-primary-crash"), R9("051148-primary-crash")];
const wc = readLines("replication/20261204-042934-write-cost/results.jsonl");
const wcOf = (m, d) => wc.find((r) => r.mode === m && r.delay_ms === d);
if (part.async.lost !== 83 || part.sync.lost !== 0) throw new Error("고립 실험 결과가 예상과 다르다");
const crashRange = `${f1(Math.min(...crash.map((r) => r.write_outage_seconds)))}~${f1(Math.max(...crash.map((r) => r.write_outage_seconds)))}`;
if (crash.some((r) => r.lost !== 0)) throw new Error("주 서버 꺼짐 실험에 손실이 있다");

// ── 1~8단계 값(docs/paper.md와 같게) ──
const V = {
  restoreN: 13,            // 5.5절: 정상 실행 13회(2026-12-03 00:09까지) 모두 통과
  rpo: "2.3~8.9",          // 5.5절: WAL 보관 주기 10초, 6회
  notify: [12, 6],         // 5.7절: 6개 시나리오 합계 발생 통지 12 → 6, 원인 알림 누락 0
  patch: [0, 2409],        // 5.9절: 실제 보안 패치 롤링, 1회
  naive: [58, 945],        // 5.9절: 비우지 않고 재부팅(12/2, 고친 부하 도구) 6.1%
  audit: [14, 12],         // 트러블슈팅 007: 파일 14개, 커널 12개
  cutStop: "20.3",         // 트러블슈팅 012: 고친 뒤 차단 → PostgreSQL 내려감(SIGTERM 실행 035844)
  dbDownAlert: 58,         // 4.10절 (f): 고친 PostgresDown이 DB VM 정지 58초 뒤 울림
  drift: [5, 6],           // 6단계 문서: 손으로 넣은 어긋남 6건 중 5건 탐지(drift/drill-20261201-140921.json)
  reviewDefects: 13,       // 5.10절: 결함 13건과 틀린 서술
};


// ── 초기편 값: 결과 파일에서 읽는다 ──
const chaosDirs = fs.readdirSync(path.join(REPORTS, "chaos")).filter((d) => /^2026\d+-\d+-disk-loss$/.test(d));
const dl = chaosDirs.map((d) => ({ d, r: readJson(`chaos/${d}/result.json`) }));
const dlFixed = dl.filter(({ r }) => r.archive_timeout === "10s" && r.condition === "");      // 수정 뒤 10초 주기 6회
const rpoFixed = dlFixed.map(({ r }) => r.measured_rpo_seconds);
const dlBefore60 = dl.find(({ d }) => d === "20261201-101539-disk-loss").r;                     // 60초 주기(첫 측정)
const dlBefore10 = dl.find(({ d }) => d === "20261201-102329-disk-loss").r;                     // 10초로 줄인 직후
if (dlFixed.length !== 6 || f1(Math.min(...rpoFixed)) !== "2.3" || f1(Math.max(...rpoFixed)) !== "8.9") throw new Error("디스크 손실 RPO 범위가 예상과 다르다");
if (dlBefore60.lost_acked_orders !== 266 || dlBefore60.acked_before_boundary !== 375 || dlBefore10.lost_acked_orders !== 375) throw new Error("보관 주기 실험 값이 예상과 다르다");
const patchRolling = readJson("patch/20261202-020622-rolling/result.json"), patchNaive = readJson("patch/20261202-021043-naive/result.json");
if (patchRolling.requests_failed !== 0 || patchRolling.requests_total !== 2409 || patchNaive.requests_failed !== 58 || patchNaive.requests_total !== 945) throw new Error("패치 실험 값이 예상과 다르다");
const altCmp = readJson("alerts/comparison.json");

// ── 후기편 값: 결과 파일에서 읽는다 ──
const cfgRuns = ["022436-lb", "022724-lb", "023014-db", "023306-db"].map((id) => readJson(`config-restore/20261203-${id}/result.json`));
const cfgLb = cfgRuns.filter((r) => r.target === "lb").map((r) => r.config_rto_s), cfgDb = cfgRuns.filter((r) => r.target === "db").map((r) => r.config_rto_s);
const rngS = (v) => (f1(Math.min(...v)) === f1(Math.max(...v)) ? f1(v[0]) : `${f1(Math.min(...v))}~${f1(Math.max(...v))}`);
const keyR1 = readJson("key-rotation/20261203-053105-recheck/result.json").cases.find((c) => c.case === "r1-v2-keyring-latest");
if (keyR1.restored.digest_le_max_id !== keyR1.expected.digest || keyR1.restored.count_le_max_id !== keyR1.expected.count) throw new Error("키 교체 복원이 기준과 다르다");
const del9 = readJson("chaos/20261204-035646-accidental-delete/result.json");
const tl43 = readJson("replication/20261204-043524-primary-crash/events.json");
const rejoin1st = tl43.t_rejoin - tl43.t_heal;
// 전환이 일어나 옛 주 서버가 되붙은 7회(주 서버 꺼짐 3, 고립 2, Patroni 멈춤 1, 흔들림 TTL 10 1)
const rejoinOld = ["050827-primary-crash", "051148-primary-crash", "051458-primary-crash", "052428-partition", "060535-partition", "052731-patroni-freeze", "054557-flaky"]
  .map((id) => { const e = readJson(`replication/20261204-${id}/events.json`); return e.t_rejoin - e.t_heal; });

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
pres.title = `Infra Failure Drill 포트폴리오 ${LABEL}`;
const C = pres.SchemeColor;
const W = 13.33, M = 0.6, CW = W - 2 * M;
const Y0 = 1.5, YB = 6.8;
pres.defineSlideMaster({
  title: "COVER", background: { color: THEME.colors.lt1 },
  objects: [{ text: { text: `Infra Failure Drill · 포트폴리오 ${LABEL} · 2026-12-04`, options: { x: M, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: C.accent3, margin: 0 } } }],
});
pres.defineSlideMaster({
  title: "CONTENT", background: { color: THEME.colors.lt1 }, margin: [0.5, M, 0.6, M],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.4, w: CW, h: 0.9, fontSize: 28, bold: true, color: C.text1, align: "left", valign: "middle", margin: 0 }, text: "" } },
    { text: { text: `Infra Failure Drill · 포트폴리오 ${LABEL} · 2026-12-04`, options: { x: M, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: C.accent3, margin: 0 } } },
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
// 깊이 보기: 현상 → 원인 → 해결 → 재검증 네 칸과 아래 한 줄
function dive(title, note, cols, lesson) {
  content(title, note);
  const n = cols.length, g = 0.45, w = (CW - g * (n - 1)) / n, y = Y0 + 0.5, h = 3.6;
  cols.forEach(([head, main, sub, kind], i) => {
    const x = M + i * (w + g);
    txt(head, { x, y: Y0, w, h: 0.36, fontSize: 16, bold: true, color: kind === "ng" ? C.accent1 : kind === "ok" ? C.accent2 : C.accent3 });
    chip(x, y, w, h, main, kind, { sub, pt: 18, subPt: 14 });
    if (i < n - 1) arrow(x + w, y + h / 2, x + w + g, y + h / 2);
  });
  box(M, YB - 0.85, CW, 0.75, C.background2);
  txt(lesson, { x: M + 0.3, y: YB - 0.85, w: CW - 0.6, h: 0.75, fontSize: 18, bold: true, color: C.text1, valign: "middle" });
}


// ══ 1. 표지 ══
cur = pres.addSlide({ masterName: "COVER" }); curTitle = "표지";
if (DECK === "early") {
notes.push([cur, "토스뱅크 Infrastructure Operations Engineer 지원용 포트폴리오의 초기편이다. 12/1~12/2(1~7단계)에 물리 호스트 한 대(KVM) 위에 VM 6대로 작은 주문 서비스와 백업·관측·보안·패치를 코드로 만들고, 장애를 일부러 내서 '구성했다'가 '동작한다'인지 쟀다. "
  + "복구 시나리오 a~g 7종(5.2절)을 했고, 그 과정에서 설계가 틀린 곳을 찾아 고쳤다. 12/3~12/4의 추가 복구 시나리오(h~k)와 복제·자동 전환(9단계)은 후기편에 있다. 모든 수치는 실습 규모(초당 5~20건, 데이터 수천 건)에서 적은 횟수로 잰 값이다. 상세 증빙은 마지막 장의 링크에 있다."]);
txt("Infra Failure Drill", { x: M, y: 1.4, w: CW, h: 0.9, fontSize: 44, bold: true, color: C.text1 });
txt("초기편 · 1~7단계 (12/1~12/2)", { x: M, y: 2.35, w: CW, h: 0.6, fontSize: 28, bold: true, color: C.accent2 });
txt("설정했다 ≠ 동작한다", { x: M, y: 3.05, w: CW, h: 0.6, fontSize: 24, bold: true, color: C.text1 });
txt("KVM 6-VM 환경을 만들고 장애를 일부러 내서\n백업 · 복구 · 알림 · 패치의 사각지대를 찾아 고친 기록", { x: M, y: 3.8, w: CW, h: 0.9, fontSize: 20, color: C.text2 });
["Terraform · Ansible", "PostgreSQL · WAL-G", "Ceph S3 · Restic", "VictoriaMetrics · Alertmanager", "HAProxy"].forEach((t, i) => {
  const w = (CW - 0.2 * 4) / 5;
  chip(M + i * (w + 0.2), 5.3, w, 0.7, t, null, { pt: 13 });
});
} else {
notes.push([cur, "토스뱅크 Infrastructure Operations Engineer 지원용 포트폴리오의 후기편이다. 12/3~12/4(8·9단계)에 두 가지를 했다. 하나는 복구 절차 자체가 실패하는 경우(복원 도중 저장소 단절, 키 교체 뒤 복구, 설정 파일 파손)이고, 다른 하나는 DB를 두 대로 늘려 복제와 자동 전환을 붙이고 비동기·동기 복제의 트레이드오프를 잰 것이다. "
  + "초기편(1~7단계)의 구성·백업·알림·패치는 초기편 덱에 있다. 후기편의 복제 값은 각 1회 실행이고 실습 규모(초당 20건, 데이터 5GB)다. 상세 증빙은 마지막 장의 링크에 있다."]);
txt("Infra Failure Drill", { x: M, y: 1.4, w: CW, h: 0.9, fontSize: 44, bold: true, color: C.text1 });
txt("후기편 · 8·9단계 (12/3~12/4)", { x: M, y: 2.35, w: CW, h: 0.6, fontSize: 28, bold: true, color: C.accent2 });
txt("복구 절차 자체가 틀리면 · DB가 한 대가 아니면", { x: M, y: 3.05, w: CW, h: 0.6, fontSize: 24, bold: true, color: C.text1 });
txt("복구가 실패하는 경우와 복제 · 자동 전환의 트레이드오프를\n장애를 일부러 내서 재고, 틀린 곳을 고친 기록", { x: M, y: 3.8, w: CW, h: 0.9, fontSize: 20, color: C.text2 });
["PostgreSQL · WAL-G", "Patroni · etcd", "HAProxy", "Ceph S3 · Restic", "netem · pgbench"].forEach((t, i) => {
  const w = (CW - 0.2 * 4) / 5;
  chip(M + i * (w + 0.2), 5.3, w, 0.7, t, null, { pt: 13 });
});
}

// ══ 2. 프로젝트 개요 ══
content("프로젝트 개요",
  DECK === "early"
  ? "목적: 토스뱅크 Infrastructure Operations Engineer 공고(2026-12-02 확인)가 요구하는 일, 즉 서버·가상화 운영, 백업·복구와 복구 테스트, 지표·알림과 재발 방지, 반복 업무 자동화, 보안·패치를 작은 규모로 직접 해 보고 근거를 남기는 것이다. "
    + "범위: 1~7단계(12/1~12/2). 프로비저닝, 백업(WAL-G, Restic, Ceph S3), 복구 검증과 장애 주입, 관측성과 알림, 알림 튜닝, 하드닝과 드리프트 점검, 롤링 패치. 12/2에는 결론을 모르는 AI 검토 세션으로 교차 검토했다. 1인 작업이고 구현과 문서 작성에 AI 코딩 도구를 썼다. 서비스 자체에는 AI 기능이 없다. "
    + "방법: 지키려는 성질마다 그것을 깨뜨리는 실험을 둔다. 장애를 일부러 내고 → 결과 파일로 재고 → 틀린 곳을 고치고 → 다시 고장 내서 확인한다. 실험이 보지 못하는 범위는 한계로 함께 적는다. 12/3 이후 일(추가 복구 시나리오, 복제)은 후기편이다."
  : "왜 이어서 했나: 초기편에서 '복구가 된다'를 확인한 뒤 남은 질문이 둘이었다. 복구 절차 자체가 중간에 실패하거나(저장소 단절, 키 교체, 설정 파일 파손) 틀린 입력을 받으면 어떻게 되나, 그리고 DB가 한 대뿐이면 한 대가 죽을 때 서비스가 멈추는데 두 대로 늘리면 무엇을 얻고 잃나. "
    + "범위: 8단계(12/3) 추가 복구 시나리오 h~k, 9단계(12/4) 복제·자동 전환·트레이드오프 실험, 그리고 문서·발표 자료의 정확성 대조(페르소나 검토 5~7회차). 1인 작업이고 구현과 문서 작성에 AI 코딩 도구를 썼다. 서비스 자체에는 AI 기능이 없다. "
    + "방법은 초기편과 같다. 고장 내고, 재고, 고치고, 다시 고장 낸다. 복제 실험은 조건마다 대부분 1회라 범위가 아니라 한 번의 값이다.");
{
  const lw = 5.6, x = M, g = 0.18, h = 0.78;
  txt(DECK === "early" ? "공고의 업무 → 이 프로젝트" : "초기편 다음에 남은 질문", { x, y: Y0, w: lw, h: 0.4, fontSize: 17, bold: true, color: C.accent3 });
  (DECK === "early"
    ? [["서버 · 가상화 운영", "KVM VM 6대 · Terraform · Ansible"], ["백업 · 복구 테스트", "WAL-G · Restic · 매일 격리 복원 검증"],
       ["이상 징후 · 재발 방지", "장애 주입 · 알림 · 트러블슈팅 기록"], ["반복 업무 자동화", "make up · 장애 · 드리프트 · 패치 스크립트"],
       ["보안 · 패치", "CIS 하드닝 · auditd · 무중단 롤링 패치"]]
    : [["복구 중 저장소가 끊기면", "h~j 복원 도중 · 설정 파일 파손"], ["키를 바꾼 뒤에도 복구되나", "k 키 교체 뒤 복구"],
       ["DB가 한 대 죽으면", "Patroni · etcd 자동 전환"], ["복제 방식의 대가", "비동기 · 동기 · 지연 · 고립"],
       ["복제는 백업인가", "전체 삭제 → 시점 복구"]]).forEach(([a, b], i) =>
    chip(x, Y0 + 0.5 + i * (h + g), lw, h, a, null, { sub: b, pt: 15, subPt: 13 }));
  const rx = M + lw + 0.6, rw = CW - lw - 0.6;
  txt("방법: 한 바퀴", { x: rx, y: Y0, w: rw, h: 0.4, fontSize: 17, bold: true, color: C.accent3 });
  const cw = (rw - 0.4) / 2, ch = 1.15;
  [["① 고장 내기", "장애 주입 스크립트", null], ["② 재기", "결과 파일 · 손실 · 중단", null], ["④ 다시 고장 내기", "고친 것 재검증", "ok"], ["③ 고치기", "원인 · 해결 · 기록", "ng"]].forEach(([a, b, k], i) => {
    const cx = rx + (i % 2) * (cw + 0.4), cy = Y0 + 0.5 + Math.floor(i / 2) * (ch + 0.4);
    chip(cx, cy, cw, ch, a, k, { sub: b, pt: 16, subPt: 13 });
  });
  arrow(rx + cw, Y0 + 0.5 + ch / 2, rx + cw + 0.4, Y0 + 0.5 + ch / 2);
  arrow(rx + cw + 0.4 + cw / 2, Y0 + 0.5 + ch, rx + cw + 0.4 + cw / 2, Y0 + 0.9 + ch);
  arrow(rx + cw + 0.4, Y0 + 0.9 + ch + ch / 2, rx + cw, Y0 + 0.9 + ch + ch / 2);
  const by = Y0 + 0.9 + 2 * ch + 0.35;
  (DECK === "early" ? [["기간", "12/1~12/2"], ["규모", "호스트 1 · VM 6"], ["작업", "1인 · AI 코딩 도구"]] : [["기간", "12/3~12/4"], ["규모", "호스트 1 · VM 7"], ["작업", "1인 · AI 코딩 도구"]]).forEach(([a, b], i) => {
    const bw = (rw - 0.4) / 3;
    chip(rx + i * (bw + 0.2), by, bw, YB - by, a, null, { sub: b, pt: 14, subPt: 13 });
  });
}

// ══ 3. 구조 ══
if (DECK === "early") {
content("구조: 호스트 1대 · VM 6대 · 네트워크 2개",
  "호스트 한 대(i5 6코어, RAM 31GB) 위에 Terraform이 VM과 네트워크를 만들고 Ansible이 구성한다. 이 그림은 12/1~12/2 당시의 구조다. 사용자 요청은 로드밸런서(HAProxy) → 웹 서버 2대 → DB 한 대로 곧바로 간다(앱 → DB 직결). "
  + "WAL과 백업은 Ceph(S3)로, 지표·로그는 관측 서버로 간다. 오른쪽 격리망(ti-restore)에서는 매일 최신 백업을 VM 하나에 복원해 6개 항목을 비교하고 지운다. 이 VM은 인터넷과 운영 DB에 닿지 않고 백업은 호스트가 읽기 전용으로 중계한다. "
  + "12/4(9단계)에 DB가 두 대(주 + 대기, Patroni·etcd)로 바뀌었다. 바뀐 구조는 후기편에 있다.");
{
  zone(M, Y0, 8.6, 5.2, "서비스망 ti-svc 192.168.80.0/24");
  const y1 = Y0 + 0.5;
  chip(M + 0.2, y1, 1.6, 0.8, "로드밸런서", null, { sub: "HAProxy" });
  chip(M + 2.2, y1 - 0.25, 1.5, 0.6, "웹 1", null);
  chip(M + 2.2, y1 + 0.45, 1.5, 0.6, "웹 2", null);
  chip(M + 4.6, y1, 2.6, 0.8, "DB 1대", null, { sub: "PostgreSQL · WAL-G", subPt: 12 });
  arrow(M + 1.8, y1 + 0.4, M + 2.2, y1 + 0.4);
  arrow(M + 3.7, y1 + 0.4, M + 4.6, y1 + 0.4);
  chip(M + 0.2, y1 + 2.0, 2.6, 0.9, "관측 서버", null, { sub: "지표 · 로그 · 알림" });
  chip(M + 3.2, y1 + 2.0, 2.6, 0.9, "백업 저장소", null, { sub: "Ceph S3 · WAL · 백업" });
  chip(M + 6.0, y1 + 2.0, 2.4, 0.9, "12/4에 바뀜", "ng", { sub: "DB 2대 · Patroni (후기편)", dash: true });
  chip(M + 0.2, y1 + 3.4, 8.2, 0.9, "Terraform → VM 생성   ·   Ansible → 구성   ·   make up 한 번", null, { pt: 14 });
  const rx = M + 9.0, rw = CW - 9.0;
  zone(rx, Y0, rw, 5.2, "격리망 ti-restore", { dash: true });
  chip(rx + 0.2, Y0 + 0.5, rw - 0.4, 1.1, "호스트 중계", null, { sub: "ssh -R (읽기 전용)" });
  chip(rx + 0.2, Y0 + 2.5, rw - 0.4, 1.1, "복구 검증 VM", "ok", { sub: "매일 04:30", dash: true });
  arrow(rx + rw / 2, Y0 + 1.6, rx + rw / 2, Y0 + 2.5, "백업");
  chip(rx + 0.2, Y0 + 4.1, rw - 0.4, 0.8, "인터넷 · 운영 DB ✕", "ng", { pt: 14 });
}
} else {
// ══ 3. 구조 ══
content("구조: 12/4 상태 · VM 7대 · DB 2대",
  "호스트 한 대(i5 6코어, RAM 31GB) 위에 Terraform이 VM과 네트워크를 만들고 Ansible이 구성한다. 사용자 요청은 로드밸런서(HAProxy) → 웹 서버 2대 → 로드밸런서의 DB 경로(:5432) → 그때의 주 서버로 간다. "
  + "DB는 두 대이고 Patroni가 etcd 3대의 임대로 주 서버를 정한다(동기 복제, 12/4). WAL과 백업은 Ceph(S3)로, 지표·로그는 관측 서버로 간다. "
  + "복구 검증은 외부 통신이 막힌 격리망(ti-restore)의 VM에서 한다. 격리 VM은 저장소로 가는 길이 없어서, 호스트가 SSH 역방향 포트 전달(ssh -R)로 그 연결이 살아 있는 동안만 저장소를 읽게 이어 준다. 읽기 전용 계정이다.");
{
  zone(M, Y0, 8.6, 5.2, "서비스망 ti-svc 192.168.80.0/24");
  const y1 = Y0 + 0.5;
  chip(M + 0.2, y1, 1.6, 0.8, "로드밸런서", null, { sub: "HAProxy" });
  chip(M + 2.2, y1 - 0.25, 1.5, 0.6, "웹 1", null);
  chip(M + 2.2, y1 + 0.45, 1.5, 0.6, "웹 2", null);
  chip(M + 4.1, y1, 1.5, 0.8, "DB 경로", null, { sub: ":5432" });
  chip(M + 6.0, y1 - 0.25, 2.4, 0.6, "DB 주 서버", "ok", { pt: 14 });
  chip(M + 6.0, y1 + 0.75, 2.4, 0.6, "DB 대기 서버", null, { pt: 14 });
  arrow(M + 1.8, y1 + 0.4, M + 2.2, y1 + 0.4);
  arrow(M + 3.7, y1 + 0.4, M + 4.1, y1 + 0.4);
  arrow(M + 5.6, y1 + 0.4, M + 6.0, y1 + 0.05);
  arrow(M + 7.2, y1 + 0.35, M + 7.2, y1 + 0.75, "동기 복제", { labelW: 1.2 });
  chip(M + 0.2, y1 + 2.0, 2.6, 0.9, "관측 서버", null, { sub: "지표 · 로그 · 알림 · etcd" });
  chip(M + 3.2, y1 + 2.0, 2.6, 0.9, "백업 저장소", null, { sub: "Ceph S3 · WAL · 백업" });
  chip(M + 6.0, y1 + 2.0, 2.4, 0.9, "etcd 3개", null, { sub: "DB 2 + 관측 1 안에서" });
  chip(M + 0.2, y1 + 3.4, 8.2, 0.9, "Terraform → VM 생성   ·   Ansible → 구성   ·   make up 한 번", null, { pt: 14 });
  const rx = M + 9.0, rw = CW - 9.0;
  zone(rx, Y0, rw, 5.2, "격리망 ti-restore", { dash: true });
  chip(rx + 0.2, Y0 + 0.5, rw - 0.4, 1.1, "호스트 중계", null, { sub: "ssh -R (읽기 전용)" });
  chip(rx + 0.2, Y0 + 2.5, rw - 0.4, 1.1, "복구 검증 VM", "ok", { sub: "매일 04:30", dash: true });
  arrow(rx + rw / 2, Y0 + 1.6, rx + rw / 2, Y0 + 2.5, "백업");
  chip(rx + 0.2, Y0 + 4.1, rw - 0.4, 0.8, "인터넷 · 운영 DB ✕", "ng", { pt: 14 });
}
}

// ══ 4. 핵심 성과 ══
content("핵심 성과",
  DECK === "early"
  ? `복구 검증: 최신 백업을 격리 VM에 복원해 6개 항목(표식, 건수, 내용 요약값, 행 체크섬, 물리 구조, 운영 백업 보호)을 자동 비교. 정상 실행 ${V.restoreN}회 모두 통과(12/3 00:09까지, 보고서 5.5절). `
    + `RPO: 데이터 디스크를 지운 장애에서 10초 주기로 6회 쟀을 때 잃은 데이터 ${f1(Math.min(...rpoFixed))}~${f1(Math.max(...rpoFixed))}초어치(결과 파일 chaos/*-disk-loss). 알림: 같은 장애 6종의 발생 통지 합계 ${V.notify[0]} → ${V.notify[1]}건, 원인 알림 누락 0(alerts/comparison.md, 5.7절). `
    + `드리프트: 손으로 넣은 어긋남 6건 중 ${V.drift[0]}건을 점검이 잡았고 놓친 하나는 코드에 없는 방화벽 규칙이었다(6단계 문서, 1회). `
    + `패치: 웹 서버를 한 대씩 미리 비우고 실제 보안 패치를 올려 요청 ${patchRolling.requests_total.toLocaleString()}건 중 실패 ${patchRolling.requests_failed}건(1회). 그냥 재부팅은 ${patchNaive.requests_total}건 중 ${patchNaive.requests_failed}건(${f1(patchNaive.failure_ratio_percent)}%) 실패였다. `
    + "빈 상태 재현: make down → make up이 약 10분에 끝났다(12/2, 1회). 모든 수치는 실습 규모에서 적은 횟수로 잰 값이다."
  : `복구가 실패하는 경우(8단계, 12/3): 설정 파일 파손 → Restic 복원은 lb ${rngS(cfgLb)}초, db ${rngS(cfgDb)}초(대상마다 2회, 일부러 넣은 운영자 지연 5초 포함). `
    + "복원 도중 저장소가 끊기면 반쪽 데이터로 승격되던 것을 고쳐 고친 뒤 3회 모두 0회(트러블슈팅 012). "
    + `키를 바꾼 뒤 최신 복원: 옛 키 목록을 넣은 뒤 ${f1(keyR1.restore_seconds)}초, 복원본 주문 ${keyR1.restored.total_rows.toLocaleString()}건이 기준 ${keyR1.expected.count.toLocaleString()}건과 일치(1회, 013). `
    + `복제(9단계, 12/4, 각 1회): 주 서버 VM을 강제로 끄면 손실 없이 ${crashRange}초 뒤 쓰기 재개. 비동기는 주 서버 고립 때 응답한 주문 ${part.async.lost}건을 잃었고, 동기로 바꾼 뒤 같은 실험에서 ${part.sync.lost}건이었다. `
    + `5GB에서 주문 전체를 지운 실험은 삭제 전에 응답받은 ${del9.acked_before_boundary}건을 시점 복구로 모두 지켰고 서비스 중단은 ${f1(del9.service_outage_seconds)}초, RTO ${f1(del9.measured_rto_seconds)}초였다(삭제 뒤 응답 849건 중 389건은 되돌리며 사라짐).`);
{
  const g = 0.3, w = (CW - g * 2) / 3, h = (YB - Y0 - g) / 2;
  const t = DECK === "early" ? [
    ["격리 복구 검증", `${V.restoreN} / ${V.restoreN} 통과`, "6개 항목 자동 비교 · 매일", "ok"],
    ["데이터 손실(RPO)", `${f1(Math.min(...rpoFixed))}~${f1(Math.max(...rpoFixed))}초`, "디스크 손실 · 보관 주기 10초 · 6회", null],
    ["알림 통지", `${V.notify[0]} → ${V.notify[1]}건`, "장애 6종 합계 · 원인 누락 0", null],
    ["드리프트 점검", `${V.drift[0]} / ${V.drift[1]} 탐지`, "손으로 넣은 어긋남 · 1회", null],
    ["무중단 보안 패치", `실패 ${patchRolling.requests_failed} / ${patchRolling.requests_total.toLocaleString()}`, "한 대씩 비우고 · 1회", "ok"],
    ["빈 상태 재현(make up)", "약 10분", "12/2 전체 삭제 후 · 1회", null],
  ] : [
    ["설정 파일 복원 lb · db(최대)", `${f1(Math.max(...cfgLb))} · ${f1(Math.max(...cfgDb))}초`, `lb ${cfgLb.map(f1).join("·")} / db ${cfgDb.map(f1).join("·")} · 각 2회`, null],
    ["반쪽 승격", "0 / 3", "복원 중 저장소 단절 · 고친 뒤", "ok"],
    ["키 교체 뒤 복원", `${f1(keyR1.restore_seconds)}초 · 일치`, `기준과 같은 복원본 ${keyR1.restored.total_rows.toLocaleString()}건 · 1회`, "ok"],
    ["주 서버 강제 종료", `손실 0`, `자동 전환 · 쓰기 재개 ${crashRange}초 · 각 1회`, null],
    ["주 서버 고립", `손실 ${part.async.lost} → ${part.sync.lost}건`, "비동기 → 동기 복제 · 각 1회", "ok"],
    ["전체 삭제 → 시점 복구", `중단 ${f1(del9.service_outage_seconds)}초`, `삭제 전 응답 ${del9.acked_before_boundary}건 손실 ${del9.lost_acked_orders} · 5GB · 1회`, null],
  ];
  t.forEach(([a, b, c, k], i) => stat(M + (i % 3) * (w + g), Y0 + Math.floor(i / 3) * (h + g), w, h, a, b, c, k));
}

// ══ 5~8. 깊이 보기 ══
if (DECK === "early") {
dive("① 보관 주기를 줄였더니 손실이 늘어남",
  `트러블슈팅 005(12/1). 손실 허용 시간(RPO)을 줄이려고 WAL 보관 주기(archive_timeout)를 60초에서 10초로 내렸다. 60초일 때는 응답받은 ${dlBefore60.acked_before_boundary}건 중 ${dlBefore60.lost_acked_orders}건(RPO ${f1(dlBefore60.measured_rpo_seconds)}초)을 잃었는데, 10초로 바꾼 직후에는 ${dlBefore10.acked_before_boundary}건 중 ${dlBefore10.lost_acked_orders}건(RPO ${f1(dlBefore10.measured_rpo_seconds)}초)을 잃었다. `
  + "원인: 주기를 바꾸면서 DB가 재시작됐고, 재시작 뒤 약 5분(checkpoint_timeout 기본값) 동안은 쓰기가 있어도 WAL이 자동으로 넘겨지지 않았다. 수동 전환(pg_switch_wal)은 바로 됐고 저장소로 올라갔다. 두 번 재현했고 5분 1초 뒤 첫 전환이 있었다. 체크포인트 프로세스가 처음 깨어날 때까지 검사가 돌지 않는 것으로 추정한다(PostgreSQL 소스는 읽지 않았다). "
  + `해결: PostgreSQL이 시작될 때마다 체크포인트를 한 번 일으키는 유닛(ti-pg-wake-checkpointer)을 추가했다. 재검증: 10초 주기 디스크 손실 6회의 RPO가 ${f1(Math.min(...rpoFixed))}~${f1(Math.max(...rpoFixed))}초로 모두 10초 안이었다(분포가 아니라 범위를 가늠하는 정도).`,
  [["현상", `손실 ${dlBefore10.lost_acked_orders} / ${dlBefore10.acked_before_boundary}`, "주기를 줄였는데 오히려 늘어남", "ng"],
   ["원인", "재시작 뒤 약 5분 전환 없음", "체크포인트가 깨기 전까지\n(추정 · 소스 확인 안 함)", null],
   ["해결", "시작 때 체크포인트 1회", "유닛 ti-pg-wake-checkpointer", "ok"],
   ["재검증", `RPO ${f1(Math.min(...rpoFixed))}~${f1(Math.max(...rpoFixed))}초`, "10초 주기 · 6회", "ok"]],
  "설정을 바꾼 직후에는 바뀐 설정의 효과가 아니라 재시작의 부작용을 먼저 본다");
dive("② DB VM 정지 → 원인 알림이 울리지 않음",
  "4·5단계와 12/2 교차 검토. DB 서버(VM)가 통째로 꺼지면 DB 안의 수집기도 함께 꺼져, 'DB 응답 없음' 지표(ti_pg_up)가 0이 되는 것이 아니라 사라진다. 규칙 'ti_pg_up == 0'은 값이 없으니 참이 되지 않아 원인 알림(PostgresDown)이 울리지 않고, 증상 알림만 나갔다. "
  + "해결: 관측 서버의 수집 실패(up{role=\"db\"} == 0)를 조건에 함께 넣었다. 다시 DB VM을 끈 훈련에서 PostgresDown이 58초 뒤 울렸다(보고서 4.10절 f). "
  + `같은 단계에서 장애 하나에 원인·증상 알림이 여러 통 가던 것을, 원인 알림이 울리는 동안 증상 알림의 통지만 막는 억제 규칙으로 줄였다. 같은 장애 6종의 발생 통지 합계 ${V.notify[0]} → ${V.notify[1]}건, 도착하지 않은 원인 알림은 전후 모두 0건(5.7절).`,
  [["현상", "원인 알림 침묵", "DB VM을 껐는데\n증상 알림만", "ng"],
   ["원인", "0 ≠ 사라짐", "지표가 0이 아니라\n아예 없어짐", null],
   ["해결", "수집 실패도 조건에", "up == 0 추가\n+ 억제 규칙", "ok"],
   ["재검증", `${V.dbDownAlert}초 뒤 울림`, `통지 ${V.notify[0]} → ${V.notify[1]}건 · 누락 0`, "ok"]],
  "지표가 0인 것과 사라진 것은 다르다: 수집 상태를 함께 본다");

dive(`③ 감사 규칙: 파일 ${V.audit[0]}개 ≠ 커널 ${V.audit[1]}개`,
  "트러블슈팅 007. 감사(auditd) 규칙 파일, Ansible 실행 결과, 서비스 상태, 멱등성 검사 넷이 모두 정상이었는데, 실제로 사건을 일으킨 시험에서만 기록이 안 남았다. auditctl -l로 커널에 실제로 올라간 규칙을 세 보니 파일의 14개 중 12개였다. "
  + "원인: 첫 실행에서 그 VM에 없는 디렉터리를 가리키는 규칙 때문에 규칙 적재(augenrules --load)가 중간에 멈췄고, 그 뒤 실행에서는 파일이 바뀌지 않아 핸들러가 다시 적재하지 않았다. 파일은 맞고 커널은 옛 상태로 남았다. "
  + "해결: 핸들러에 맡기지 않고 매번 커널의 실제 규칙 수를 세어 파일과 다르면 다시 적재한다. 적용 뒤 커널 규칙 14개, 시험 사건이 로그 저장소에서 검색됐다. "
  + "같은 모양의 문제: 처음 VM이 뜨지 않던 일(AppArmor가 libvirt 볼륨 경로를 막음, 001), 하드닝 값을 ufw가 덮어쓰던 일(6단계).",
  [["현상", "사건 기록 없음", "점검 넷은 모두 정상", "ng"],
   ["원인", `커널 ${V.audit[1]}개만 적재`, "적재 중 멈춤 →\n핸들러가 다시 안 함", null],
   ["해결", "실제 상태를 세서 맞춤", "auditctl -l 과\n파일 비교 → 재적재", "ok"],
   ["재검증", `커널 ${V.audit[0]}개`, "시험 사건 검색됨", "ok"]],
  "설정 파일이 맞아도 실행 중인 상태는 다를 수 있다");

dive("④ 무중단 패치와 부하 도구의 과소 계측",
  `7단계. 웹 서버를 그냥 재부팅하면 요청이 실패한다. 로드밸런서에서 서버를 미리 비우고(drain) → 처리 중 요청이 끝나기를 기다리고 → 패치·재부팅 → 상태 점검 통과 → 복귀하는 절차를 한 대씩 했다. 실제 보안 패치(밀린 보안 업데이트 69개)에서 요청 ${V.patch[1].toLocaleString()}건 중 실패 ${V.patch[0]}건(1회). `
  + "12/1에는 그냥 재부팅해도 실패가 1% 안팎이라 '상태 점검이 대부분 흡수한다'고 해석했다. 이 해석은 틀렸다. 부하 도구가 요청을 하나씩 보내서, 시간 초과가 나는 동안 다음 요청이 나가지 않아 실패를 적게 셌다. "
  + `도구를 정해진 시각에 보내도록 고치고 다시 재니 그냥 재부팅은 ${V.naive[1]}건 중 ${V.naive[0]}건(${f1(100 * V.naive[0] / V.naive[1])}%) 실패였다(12/2, 보고서 5.9·5.11절).`,
  [["현상", "그냥 재부팅 1% 안팎", "'점검이 흡수한다'고 해석", "ng"],
   ["원인", "부하 도구가 덜 셈", "응답을 기다린 뒤\n다음 요청을 보냄", null],
   ["해결", "정해진 시각에 보내기\n+ 미리 비우기", "drain → 패치 → 점검 → 복귀", "ok"],
   ["재검증", `비우면 0 / ${V.patch[1].toLocaleString()}`, `안 비우면 ${f1(100 * V.naive[0] / V.naive[1])}%`, "ok"]],
  "측정 도구도 고장 낼 수 있다: 측정값이 좋으면 도구부터 의심한다");
} else {
dive("① 복원 중 저장소 단절 → 반쪽 데이터로 성공",
  "트러블슈팅 012(12/3, 시나리오 j). 시점 복구로 WAL을 재생하는 도중 DB 서버에서 저장소(S3)로 가는 패킷을 버렸다. 멈춘 WAL 내려받기를 끊자 PostgreSQL이 '그 WAL은 없다'로 받아들여 재생을 끝내고 쓰기 가능한 상태로 승격했다. 데이터 일부가 빠진 채 성공처럼 끝난 것이다. "
  + "원인: restore_command가 0이 아닌 값으로 끝나면 PostgreSQL은 '없음(정상적인 끝)'으로 본다. 저장소에 닿지 못한 실패와 구별하지 못한다. "
  + "해결: 래퍼 ti-wal-restore가 wal-g의 종료 코드를 나눈다. 정말 없음(74) → 1, 그 밖의 실패·60초 초과 → 126(PostgreSQL이 복구를 중단). 두 번째 방어선으로 승격 직후 위치가 저장소의 마지막 WAL에 닿았는지 확인한다. "
  + `재검증: 고친 뒤 자동 3회 모두 반쪽 승격 0회. 끊은 실행은 차단 ${V.cutStop}초 뒤 PostgreSQL이 스스로 복구를 멈췄고, 차단을 풀고 다시 실행하면 약 10초에 복구됐다. 같은 래퍼가 12/3의 키 교체 실험(k)에서도 반쪽 복구를 막았다.`,
  [["현상", "쓰기 가능으로 승격", "WAL 일부 없이 · 성공처럼", "ng"],
   ["원인", "실패 = '없음'", "PostgreSQL은 닿지 못함과\n없음을 구별 못 함", null],
   ["해결", "래퍼 · 종료 코드 126", "없음 74 → 1\n그 밖 → 126 복구 중단", "ok"],
   ["재검증", "반쪽 승격 0 / 3", `차단 ${V.cutStop}초 뒤 스스로 멈춤`, "ok"]],
  "복구가 멈춰야 할 때 성공처럼 끝나는 것이 가장 위험하다");

dive("② 키를 바꾼 뒤 과거 백업 복구가 시작도 못 함",
  "트러블슈팅 013(12/3, 시나리오 k). 운영 WAL-G 암호화 키를 V1에서 V2로 바꾼 뒤 교체 전후 백업을 격리 VM에서 키·백업·목표 시점을 바꿔 가며 복원했다(각 1회). 가설은 '새 키만 있으면 새 백업은 복원된다'였다. "
  + "결과(c5): V2 전체 백업을 V2 키만으로 내려받는 데는 성공했지만 재생을 시작하기 전에 중단됐다. 타임라인 이력 파일(0000000F.history)이 교체 전에 V1로 암호화돼 올라가 있어 V2로는 읽지 못했다. 야간 복구 검증과 운영 시점 복구가 막히는 문제였다. 틀린 키는 '키가 틀렸다'가 아니라 corrupted chunk로만 나온다. "
  + `해결: 옛 키 목록(/etc/wal-g/keyring)을 두고 래퍼 ti-wal-restore가 실패하면 옛 키로 다시 시도한다. 재검증(r1): ${f1(keyR1.restore_seconds)}초에 복원, 복원본 주문 ${keyR1.restored.total_rows.toLocaleString()}건이 기준 ${keyR1.expected.count.toLocaleString()}건과 일치(해시 포함). 남은 한계(r2): 교체 전 백업을 직접 내려받는 데는 옛 키를 줄 선택지가 pitr-restore.yml에 없어 실패했다. 옛 키는 교체 전 백업이 저장소에서 지워질 때까지 지우지 않는다.`,
  [["현상", "복구가 시작 전에 중단", "V2 키 · V2 전체 백업\n(가설과 다름)", "ng"],
   ["원인", "이력 파일은 V1 암호문", "교체 전에 올라간\n0000000F.history", null],
   ["해결", "옛 키 목록으로 재시도", "래퍼 · /etc/wal-g/keyring", "ok"],
   ["재검증", `${f1(keyR1.restore_seconds)}초 · ${keyR1.restored.total_rows.toLocaleString()}건 일치`, "r1 · 1회\n남은 한계: 옛 백업 직접 복원(r2)", "ok"]],
  "키를 바꾸면 옛 키도 복구 경로에 남는다");

{
  const a0 = wcOf("async", 0), s0 = wcOf("sync", 0), s20 = wcOf("sync", 20);
  dive(`⑤ 복제 트레이드오프: 손실 ${part.async.lost}건 → ${part.sync.lost}건`,
    `9단계(12/4). DB를 두 대로 늘리고 Patroni로 자동 전환을 붙인 뒤, 복제 방식마다 손실·쓰기 비용·가용성을 함께 쟀다(각 1회). `
    + `주 서버를 클러스터에서만 고립시키자, 비동기에서는 고립된 주 서버가 응답한 주문 ${part.async.lost}건이 대기 서버로 가지 못한 채 승격이 일어나 사라졌다(쓰기 중단 ${f1(part.async.write_outage_seconds)}초). `
    + `동기에서는 대기 서버의 확인을 못 받으면 응답하지 않아 손실 ${part.sync.lost}건, 대신 쓰기 중단 ${f1(part.sync.write_outage_seconds)}초. `
    + `동기의 비용: 같은 호스트(왕복 ${f1(a0.rtt_ms)}ms)에서 커밋 p50 ${f1(a0.p50_ms)} → ${f1(s0.p50_ms)}ms, 다른 건물을 흉내 낸 왕복 ${Math.round(s20.rtt_ms)}ms에서는 ${f1(s20.p50_ms)}ms. `
    + "결정: 은행이라면 '접수됐다'고 답한 주문을 잃는 쪽이 더 나쁘다고 보고 운영을 동기 복제 + 강등 허용(대기 서버가 죽으면 비동기로 내림), TTL 30초로 바꿨다. 대가로 대기 서버가 죽으면 쓰기가 43.5초 멈췄다(실행 051806, 기다림과 강등 결정의 시간은 나눠 재지 않음). "
    + "같은 9단계에서: 주문 전체 삭제가 2초 뒤 대기 서버에도 번져 복제는 백업을 대신하지 못함을 확인했고(시점 복구로 손실 0), 장애 전환 뒤 옛 주 서버가 되붙지 못하던 문제(018)를 대기 서버에도 저장소 WAL을 주어 고쳤다. 판단의 이유는 docs/decisions/09-replication.md.",
    [["측정", `비동기 · 손실 ${part.async.lost}건`, `고립 · 중단 ${f1(part.async.write_outage_seconds)}초`, "ng"],
     ["대가 확인", `동기 커밋 +${f1(s0.p50_ms - a0.p50_ms)}ms`, `같은 호스트\n(왕복 40ms면 ${f1(s20.p50_ms)}ms)`, null],
     ["결정", "동기 + 강등 허용", "TTL 30초 유지", "ok"],
     ["재검증", `동기 · 손실 ${part.sync.lost}건`, `중단 ${f1(part.sync.write_outage_seconds)}초로 늘어남`, "ok"]],
    "트레이드오프는 말로 고르지 않고 양쪽을 재서 고른다");
}

dive("④ 장애 전환 뒤 옛 주 서버가 되붙지 못함",
  `트러블슈팅 018(12/4, 실행 20261204-043524). 주 서버 VM을 껐다 켠 뒤 옛 주 서버가 새 주 서버의 대기 서버로 돌아와야 다음 장애를 막을 대기 서버가 생긴다. 첫 실험에서 이것이 사람이 개입할 때까지 ${f1(rejoin1st)}초(장애를 푼 시각 → 다시 streaming) 걸렸다. `
  + "원인: 옛 주 서버가 pg_rewind로 공통 체크포인트까지 되감은 뒤 옛 갈래의 WAL(8/BC 조각)을 요청했지만 새 주 서버의 pg_wal에는 이미 없었다. 그 조각은 WAL-G 저장소에는 있었는데 대기 서버에는 저장소에서 받는 길(restore_command)이 없었다. 8/BC가 공통 체크포인트보다 앞인 까닭은 확인하지 않았다. "
  + `해결: Patroni 설정에 restore_command로 래퍼 ti-wal-restore(standby 모드)를 넣었다. 재검증: 그 뒤 전환이 일어나 옛 주 서버가 되붙은 7회에서 장애를 푼 뒤 ${f1(Math.min(...rejoinOld))}~${f1(Math.max(...rejoinOld))}초에 스스로 되붙었다(실행 10회 전체는 대기 서버 복귀 6.9~32.1초, 그중 대기 서버를 끈 2회와 전환 없음 1회는 옛 주 서버가 아니다).`,
  [["현상", `${f1(rejoin1st)}초 · 사람 개입`, "되붙지 못함(첫 실험 1회)", "ng"],
   ["원인", "대기 서버에 저장소 길 없음", "필요한 WAL이 새 주 서버에선\n이미 지워짐", null],
   ["해결", "restore_command 추가", "standby 모드 래퍼", "ok"],
   ["재검증", `${f1(Math.min(...rejoinOld))}~${f1(Math.max(...rejoinOld))}초 스스로 되붙음`, "옛 주 서버 되붙기 7회", "ok"]],
  "고친 다음에는 같은 실험을 다시 해서 범위를 본다");
}

// ══ 9. 검토 ══
if (DECK === "early") {
content("교차 검토: 결론을 모르는 AI 검토 세션 4개",
  `12/2에 영역을 넷(프로비저닝·패치, 백업·복구, 관측·알림, 하드닝·보안)으로 나눠, 작업 과정과 결론을 모르는 별도의 AI 세션 넷에게 코드, 문서, 결과 파일, 실행 중인 시스템만 주고 읽기 전용으로 다시 따지게 했다. 제3자 감사가 아니다. `
  + `측정값은 원자료와 일치했고, 결함 ${V.reviewDefects}건과 틀린 서술이 나왔다(보고서 5.10절). 예: DB VM이 죽으면 원인 알림이 울리지 않음, 패치 사전 점검이 비워진 서버를 정상으로 셈, 실제 패치를 비우고 올린 측정이 없음, 부하 도구가 실패를 적게 셈, 복구 절차가 DB를 멈춘 뒤에야 입력을 검사, 네트워크 장치에 보안 설정이 일부만 걸림. `
  + "고친 뒤 대부분은 다시 고장 내서 확인했다(5.11절). 서비스 자체에는 AI 기능이 없다.");
{
  const x1 = M, w1 = 3.4, h = 0.85, g = 0.25;
  ["코드", "문서", "결과 파일", "실행 중 시스템"].forEach((t, i) => chip(x1, Y0 + i * (h + g), w1, h, t, null, { pt: 16 }));
  const x2 = M + 4.3, w2 = 3.6, mid = Y0 + 1.5 * (h + g);
  chip(x2, mid - 0.9, w2, 1.8, "AI 검토 세션 4개", null, { sub: "결론을 모름 · 읽기 전용\n제3자 감사 아님", pt: 18 });
  arrow(x1 + w1, mid, x2, mid, "대조");
  const x3 = M + 8.8, w3 = CW - 8.8;
  chip(x3, Y0, w3, 1.3, "측정값 일치", "ok", { sub: "장애 · 알림 · 패치 실행", pt: 18 });
  chip(x3, Y0 + 1.6, w3, 1.3, `결함 ${V.reviewDefects}건`, "ng", { sub: "+ 틀린 서술", pt: 18 });
  chip(x3, Y0 + 3.2, w3, 1.3, "고친 뒤 다시 고장 내 확인", "ok", { pt: 16 });
  arrow(x2 + w2, mid, x3, mid);
}
} else {
content("검토: 수치를 결과 파일과 다시 대조",
  "12/3~12/4에 문서와 발표 자료를 학부생 페르소나 5명(컴퓨터공학 2·3·4학년, 비전공, 정보보호학과)이 읽고 막힌 곳을 지적하게 했고(회차 기록 docs/review/rounds/ 01~07), 고친 뒤 점수가 낮았던 페르소나로 다시 검토했다. 5~7회차는 정확성을 1순위로 두고 모든 수치를 결과 파일과 대조했다. "
  + "6회차에서 9단계 수치의 사실 오류를 결과 파일과 대조해 고쳤고, 7회차는 틀린 수치를 찾지 못했다(손실 83, 응답 352, 중단 16.45·34.75초, 승격 +28.4·+30.9초). 7회차 뒤 사람이 다시 대조해 세 곳을 더 고쳤다: 되붙기 범위(옛 주 서버가 되붙은 것은 10회가 아니라 전환이 있던 7회), 물러남이 끝난 시각(+61.7·+61.6초, 승격과 고립 해제 뒤), DB 5432는 SCRAM 비밀번호 인증이라는 점. "
  + "이 검토는 사람(학부생)을 모사한 AI 에이전트가 했다. 제3자 감사가 아니다. 서비스 자체에는 AI 기능이 없다.");
{
  const x1 = M, w1 = 3.4, h = 0.85, g = 0.25;
  ["보고서", "발표 자료", "결과 파일", "회차 기록"].forEach((t, i) => chip(x1, Y0 + i * (h + g), w1, h, t, null, { pt: 16 }));
  const x2 = M + 4.3, w2 = 3.6, mid = Y0 + 1.5 * (h + g);
  chip(x2, mid - 0.9, w2, 1.8, "페르소나 검토 7회차", null, { sub: "학부생 5명을 모사한 AI\n제3자 감사 아님", pt: 18 });
  arrow(x1 + w1, mid, x2, mid, "대조");
  const x3 = M + 8.8, w3 = CW - 8.8;
  chip(x3, Y0, w3, 1.3, "7회차: 틀린 수치 없음", "ok", { sub: "결과 파일 대조", pt: 17 });
  chip(x3, Y0 + 1.6, w3, 1.3, "6회차: 사실 오류 정정", "ng", { sub: "9단계 수치", pt: 17 });
  chip(x3, Y0 + 3.2, w3, 1.3, "그 뒤 3곳 더 정정", "ng", { sub: "되붙기 · 물러남 끝 · 5432", pt: 16 });
  arrow(x2 + w2, mid, x3, mid);
}
}

// ══ 10. 한계와 원본 ══
content("한계와 원본 자료",
  DECK === "early"
  ? "정직한 한계: 물리 호스트가 한 대라 호스트가 죽으면 서비스·백업·관측이 함께 죽는다. 백업 사본은 Ceph 한 곳뿐이고 저장소와의 통신은 TLS 없이 HTTP다. 실서비스가 아니고 부하는 초당 5~20건, 실험은 조건마다 1~6회라 범위가 아니라 몇 번의 값이다. 알림은 파일에만 남고 사람에게 가지 않는다. "
    + "사람이 장애를 알아채는 시간은 재지 않았다. 드리프트 점검은 코드가 관리하는 것만 본다. 이 편의 구조는 12/4에 DB 두 대로 바뀌었다(후기편). "
    + `원본: ${REPO_URL} 의 README.md에서 시작한다. 보고서 docs/paper.md, 상세 발표 자료 ${detailN}장, 단계 문서 9편, 트러블슈팅 기록, 모든 측정 원자료(docs/reports/), 재현 순서(USAGE.md). 후기편(8·9단계)은 deliverables/infra-failure-drill-portfolio-late.pptx.`
  : "정직한 한계: 물리 호스트가 한 대라 호스트가 죽으면 서비스·백업·관측이 함께 죽는다. 복제 실험은 조건마다 대부분 1회, 부하 초당 20건, 데이터 5GB(20GB 값은 재지 않았다)다. 원격지는 netem 지연으로 흉내 냈다. "
    + "워치독이 없어 Patroni만 멈춘 실험에서는 쓰기 가능한 DB가 두 대가 됐다(DB 입구가 옛 주 서버를 +3.2초에 빼서 손실은 없었다). etcd와 Patroni REST는 인증·암호화가 없고, DB 5432는 SCRAM 비밀번호 인증이지만 서버 인증서가 자체 서명이다(복제 연결의 TLSv1.3만 확인, 앱 연결은 확인 안 함). 정책을 동기로 바꾼 뒤 다시 한 것은 고립 실험뿐이다. Patroni 구성을 빈 상태에서 다시 만들어 본 적은 없다. "
    + `원본: ${REPO_URL} 의 README.md에서 시작한다. 보고서 docs/paper.md, 상세 발표 자료 ${detailN}장, 9단계 문서와 결정 기록(docs/decisions/09-replication.md), 트러블슈팅 기록, 모든 측정 원자료(docs/reports/), 재현 순서(USAGE.md). 초기편(1~7단계)은 deliverables/infra-failure-drill-portfolio-early.pptx.`);
{
  const cw = (CW - 0.6) / 2;
  txt("한계", { x: M, y: Y0, w: cw, h: 0.45, fontSize: 22, bold: true, color: C.accent1 });
  (DECK === "early"
    ? ["호스트 1대 · 백업 사본 1곳 · TLS 없음", "실서비스 아님 · 초당 5~20건", "조건마다 1~6회", "사람의 감지 시간은 안 잼", "알림은 파일에만 · 드리프트는 코드가 관리하는 것만"]
    : ["호스트 1대 · 조건마다 대부분 1회", "5GB까지 · 지연은 netem으로 흉내", "워치독 없음 · etcd · REST 인증 없음", "5432: SCRAM · 앱 연결 TLS 확인 안 함", "Patroni 구성 빈 상태 재현 안 함"]
  ).forEach((t, i) => chip(M, Y0 + 0.6 + i * 0.92, cw, 0.78, t, "ng", { pt: 15 }));
  const x = M + cw + 0.6;
  txt("원본 자료", { x, y: Y0, w: cw, h: 0.45, fontSize: 22, bold: true, color: C.accent2 });
  [["GitHub", REPO_URL.replace("https://", "")], ["보고서", "docs/paper.md"], [`상세 발표 자료 ${detailN}장`, "deliverables/infra-failure-drill-slides.pptx"],
   ["측정 원자료 · 재현 순서", "docs/reports/ · USAGE.md"],
   DECK === "early" ? ["후기편 (8·9단계)", "deliverables/infra-failure-drill-portfolio-late.pptx"] : ["초기편 (1~7단계)", "deliverables/infra-failure-drill-portfolio-early.pptx"]].forEach(([a, b], i) =>
    chip(x, Y0 + 0.6 + i * 0.92, cw, 0.78, a, null, { sub: b, pt: 15, subPt: 12 }));
}

notes.forEach(([s, n]) => s.addNotes(n));
if (problems.length) { console.error(problems.join("\n")); if (!process.env.TI_LOOSE) process.exit(1); }
pres.writeFile({ fileName: OUT }).then(async () => {
  if (process.env.APPLY_THEME) await require(process.env.APPLY_THEME).applyTheme(OUT, THEME);
  console.log(`생성: ${path.relative(ROOT, OUT)} (${notes.length}장)${process.env.APPLY_THEME ? "" : " (테마 색 미적용: APPLY_THEME 없음)"}`);
});
