// 포트폴리오용 발표 자료 생성기: 초기편(1~7단계, 12/1~2)과 후기편(8·9단계, 12/3~4) 두 덱을 낸다.
// 제출용 요약본이다. 학부 4학년이 한 번 듣고 따라올 수 있게, 문제 장 앞에 개념 장을 두고 장마다 아래쪽 용어 띠로 처음 나온 용어를 푼다(8회차, 2026-12-07).
// 상세 증빙은 deliverables/infra-failure-drill-slides.pptx와 docs/paper.md에 있고 마지막 장에서 가리킨다.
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
  objects: [{ text: { text: `Infra Failure Drill · 포트폴리오 ${LABEL} · 2026-12-09`, options: { x: M, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: C.accent3, margin: 0 } } }],
});
pres.defineSlideMaster({
  title: "CONTENT", background: { color: THEME.colors.lt1 }, margin: [0.5, M, 0.6, M],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.4, w: CW, h: 0.9, fontSize: 28, bold: true, color: C.text1, align: "left", valign: "middle", margin: 0 }, text: "" } },
    { text: { text: `Infra Failure Drill · 포트폴리오 ${LABEL} · 2026-12-09`, options: { x: M, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: C.accent3, margin: 0 } } },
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
const rpoRange = `${f1(Math.min(...rpoFixed))}~${f1(Math.max(...rpoFixed))}`;
const naive1 = readJson("patch/20261201-145444-naive/result.json");   // 12/1, 옛 부하 도구(응답을 기다린 뒤 다음 요청)
if (naive1.requests_total !== 842 || naive1.requests_failed !== 9) throw new Error("12/1 재현 값이 예상과 다르다");
const cfgOut = cfgRuns.map((r) => [r.target, r.outage_observed_s]);
const outLb = cfgOut.filter(([t]) => t === "lb").map(([, v]) => v), outDb = cfgOut.filter(([t]) => t === "db").map(([, v]) => v);
const crashEv = readJson("replication/20261204-050827-primary-crash/events.json");
const crashRes = crash[0];
const promoteAt = crashEv.t_new_primary - crashEv.t_fault;                 // 승격 시각(장애 = 0)
const repCrash = readJson("replication/20261204-051806-replica-crash/result.json").write_outage_seconds;   // 동기 · 대기 서버 꺼짐
const ttl10raw = readJson("replication/20261204-051458-primary-crash/result.json").write_outage_seconds;   // 24.25
const ttl10 = 24.2;   // 보고서 5.13절의 표기(24.25를 24.2로 적음). 원자료와 0.05초 안인지 아래에서 확인한다
const a0 = wcOf("async", 0), s0 = wcOf("sync", 0);
if (f1(promoteAt) !== "30.7" || f1(repCrash) !== "43.5" || Math.abs(ttl10raw - ttl10) > 0.051) throw new Error("9단계 전환 값이 예상과 다르다");

// ══ 1. 표지 ══
cur = pres.addSlide({ masterName: "COVER" }); curTitle = "표지";
const coverChips = (list) => list.forEach(([t, s], i) => {
  const w = (CW - 0.2 * 4) / 5;
  chip(M + i * (w + 0.2), 5.2, w, 0.95, t, null, { sub: s, pt: 13, subPt: 12 });
});
if (DECK === "early") {
notes.push([cur, "토스뱅크 Infrastructure Operations Engineer 지원용 포트폴리오의 초기편이다. 12/1~12/2(1~7단계)에 물리 호스트 한 대(KVM) 위에 VM 6대로 작은 주문 서비스와 백업·관측·보안·패치를 코드로 만들고, 장애를 일부러 내서 '설정했다'가 '동작한다'인지 쟀다. "
  + "설정 화면에서는 정상인데 실제 장애 때만 드러나는 틈(이 덱에서 ①~⑥)을 찾아 고친 기록이다. 12/3~12/4의 추가 복구 시나리오와 복제·자동 전환은 후기편에 있다. 모든 수치는 실습 규모(초당 5~20건, 데이터 수천 건)에서 적은 횟수로 잰 값이다. 상세 증빙은 마지막 장의 링크에 있다."]);
txt("Infra Failure Drill", { x: M, y: 1.3, w: CW, h: 0.9, fontSize: 44, bold: true, color: C.text1 });
txt("초기편 · 1~7단계 (12/1~12/2)", { x: M, y: 2.25, w: CW, h: 0.6, fontSize: 28, bold: true, color: C.accent2 });
txt("설정했다 ≠ 동작한다", { x: M, y: 2.95, w: CW, h: 0.6, fontSize: 24, bold: true, color: C.text1 });
txt("서버 6대를 코드로 만들고 장애를 일부러 내서\n백업 · 복구 · 알림 · 패치가 실제로 동작하는지 재고, 틀린 곳을 고친 기록", { x: M, y: 3.7, w: CW, h: 0.9, fontSize: 20, color: C.text2 });
coverChips([["Terraform · Ansible", "서버 만들기 · 설정"], ["PostgreSQL · WAL-G", "주문 DB · DB 백업"], ["Ceph S3 · Restic", "백업 저장소 · 설정 백업"],
  ["VictoriaMetrics · Alertmanager", "지표 · 알림"], ["HAProxy", "요청 나눔"]]);
} else {
notes.push([cur, "토스뱅크 Infrastructure Operations Engineer 지원용 포트폴리오의 후기편이다. 12/3~12/4(8·9단계)에 두 가지를 했다. 하나는 복구 절차 자체가 실패하는 경우(복원 도중 저장소 단절, 키 교체 뒤 복구, 설정 파일 파손)이고, 다른 하나는 DB를 두 대로 늘려 복제와 자동 전환을 붙이고 비동기·동기 복제의 트레이드오프(데이터 손실 ↔ 쓰기 중단)를 잰 것이다. "
  + "초기편을 보지 않은 청중을 위해 2장에서 필요한 개념(전체 백업, WAL, 시점 복구, 승격)을 다시 짚는다. 복제 값은 각 1회 실행이고 실습 규모(초당 20건, 데이터 5GB)다. 상세 증빙은 마지막 장의 링크에 있다."]);
txt("Infra Failure Drill", { x: M, y: 1.3, w: CW, h: 0.9, fontSize: 44, bold: true, color: C.text1 });
txt("후기편 · 8·9단계 (12/3~12/4)", { x: M, y: 2.25, w: CW, h: 0.6, fontSize: 28, bold: true, color: C.accent2 });
txt("복구 절차가 중간에 실패하면 · DB를 두 대로 늘리면", { x: M, y: 2.95, w: CW, h: 0.6, fontSize: 24, bold: true, color: C.text1 });
txt("복구가 실패하는 경우와, 복제의 대가(데이터 손실 ↔ 쓰기 중단)를\n장애를 일부러 내서 재고, 틀린 곳을 고친 기록", { x: M, y: 3.7, w: CW, h: 0.9, fontSize: 20, color: C.text2 });
coverChips([["PostgreSQL · WAL-G", "주문 DB · DB 백업"], ["Patroni · etcd", "자동 전환 · 공용 장부"], ["HAProxy", "요청 · DB 입구"],
  ["Ceph S3 · Restic", "백업 저장소 · 설정 백업"], ["WAL-G 래퍼", "복구 중단 · 옛 키 재시도"]]);
}

// ══ 2. 프로젝트 개요(초기편) / 앞 편 요약 개념(후기편) ══
if (DECK === "early") {
content("프로젝트 개요: 공고의 일을 작게 직접 해 본다",
  "목적: 토스뱅크 Infrastructure Operations Engineer 공고(2026-12-02 확인)가 요구하는 일, 즉 서버·가상화 운영, 백업·복구와 복구 테스트, 지표·알림과 재발 방지, 반복 업무 자동화, 보안·패치를 작은 규모로 직접 해 보고 근거를 남기는 것이다. "
  + "방법: 지키려는 성질마다 그것을 깨뜨리는 실험을 둔다. 장애를 일부러 내고 → 결과 파일로 재고 → 틀린 곳을 고치고 → 다시 고장 내서 확인한다. 실험이 보지 못하는 범위는 한계로 함께 적는다. "
  + "용어: 드리프트는 코드가 정한 설정과 실제 서버 설정이 어긋나는 것, 롤링 패치는 서버를 한 대씩 돌아가며 패치하는 것, 하드닝은 보안 기준(CIS)에 맞춰 기본 설정을 조이는 것, auditd는 리눅스 감사 로그다. 1인 작업이고 구현과 문서 작성에 AI 코딩 도구를 썼다. 서비스 자체에는 AI 기능이 없다.");
{
  const lw = 5.6, x = M, g = 0.1, h = 0.64;
  txt("공고의 업무 → 이 프로젝트에서 한 것", { x, y: Y0, w: lw, h: 0.4, fontSize: 17, bold: true, color: C.accent3 });
  [["서버 · 가상화 운영", "VM 6대를 코드로 생성 · 구성"], ["데이터 보호 · 복구 테스트 · DR", "매일 실제로 되살림 · 장애 범위 ①~⑦"],
   ["이상 징후 · 재발 방지", "장애 주입 · 알림 · 문제 기록 18건"], ["반복 업무 자동화", "make up 한 줄 · 장애 · 점검 스크립트"],
   ["보안 · 패치", "하드닝 · 감사 로그 · 무중단 패치"]].forEach(([a, b], i) =>
    chip(x, Y0 + 0.5 + i * (h + g), lw, h, a, null, { sub: b, pt: 15, subPt: 13 }));
  const rx = M + lw + 0.6, rw = CW - lw - 0.6;
  txt("방법: 한 바퀴", { x: rx, y: Y0, w: rw, h: 0.4, fontSize: 17, bold: true, color: C.accent3 });
  const cw = (rw - 0.4) / 2, ch = 1.0;
  [["① 고장 내기", "장애 주입 스크립트", null], ["② 재기", "결과 파일 · 손실 · 중단", null], ["④ 다시 고장 내기", "고친 것 재검증", "ok"], ["③ 고치기", "원인 · 해결 · 기록", "ng"]].forEach(([a, b, k], i) => {
    const cx = rx + (i % 2) * (cw + 0.4), cy = Y0 + 0.5 + Math.floor(i / 2) * (ch + 0.4);
    chip(cx, cy, cw, ch, a, k, { sub: b, pt: 16, subPt: 13 });
  });
  arrow(rx + cw, Y0 + 0.5 + ch / 2, rx + cw + 0.4, Y0 + 0.5 + ch / 2);
  arrow(rx + cw + 0.4 + cw / 2, Y0 + 0.5 + ch, rx + cw + 0.4 + cw / 2, Y0 + 0.9 + ch);
  arrow(rx + cw + 0.4, Y0 + 0.9 + ch + ch / 2, rx + cw, Y0 + 0.9 + ch + ch / 2);
  const by = Y0 + 0.9 + 2 * ch + 0.25, bh = 5.85 - by;
  [["기간", "12/1~12/2"], ["규모", "호스트 1 · VM 6"], ["작업", "1인 · AI 코딩 도구"]].forEach(([a, b], i) => {
    const bw = (rw - 0.4) / 3;
    chip(rx + i * (bw + 0.2), by, bw, bh, a, null, { sub: b, pt: 14, subPt: 13 });
  });
  terms([["드리프트", "코드가 정한 설정과 실제 서버가 어긋남"], ["하드닝", "보안 기준에 맞춰 기본 설정을 조임"], ["롤링 패치", "한 대씩 돌아가며 패치"]]);
}
} else {
content("먼저 짚기: 복구는 '전체 백업 + 변경 일지 재생'이다",
  "초기편의 핵심 개념을 다시 짚는다. 전체 백업은 어느 순간의 DB 사진이고, WAL(Write-Ahead Log)은 그 뒤의 모든 변경을 순서대로 적은 일지다. DB는 WAL을 조각 단위로 백업 저장소(S3)에 올린다(이 프로젝트는 최소 10초마다). "
  + "복구는 ① 전체 백업을 내려받아 풀고 ② WAL 조각을 하나씩 받아 다시 실행(재생)해 ③ 원하는 시점에 멈추는 것이다. 원하는 시점을 고를 수 있어서 시점 복구(PITR)라 부른다. 재생이 끝나면 ④ 승격한다. 승격은 복구 중이던 DB가 '이제부터 쓰기를 받는 정식 DB'가 되는 것이다. "
  + "복구하거나 승격할 때마다 타임라인 번호가 1씩 오르고, 어느 지점에서 갈라졌는지를 적은 이력 파일(.history)이 저장소에 함께 올라간다. 다음 복구는 이 이력 파일을 읽어야 어느 갈래의 WAL을 재생할지 안다. 이 편의 ①·②번 문제는 모두 이 순서 안에서 났다.");
{
  const y = Y0 + 0.3, h = 1.05, w = 2.55, g = 0.55;
  const steps = [["① 전체 백업 받기", "DB의 사진", null], ["② WAL 조각 재생", "그 뒤 변경 일지를\n하나씩 받아 다시 실행", null], ["③ 목표 시점에 멈춤", "시점 복구(PITR)", null], ["④ 승격", "쓰기를 받는\n정식 DB가 됨", "ok"]];
  steps.forEach(([a, b, k], i) => {
    chip(M + i * (w + g), y, w, h + 0.35, a, k, { sub: b, pt: 16, subPt: 13 });
    if (i < 3) arrow(M + i * (w + g) + w, y + (h + 0.35) / 2, M + (i + 1) * (w + g), y + (h + 0.35) / 2);
  });
  cyl(M + 0.2, y + 2.05, 4.9, 1.0, "백업 저장소(S3)", "전체 백업 · WAL 조각 · 이력 파일(.history)");
  arrow(M + 1.2, y + 2.05, M + 1.2, y + h + 0.35, "받음", { labelW: 0.7 });
  arrow(M + 4.2, y + 2.05, M + 4.2, y + h + 0.35, "하나씩 받음", { labelW: 1.4 });
  chip(M + 5.7, y + 2.05, CW - 5.7, 1.0, "타임라인 = 복구 · 승격할 때마다 +1", null, { sub: "갈라진 곳은 이력 파일에 적혀 저장소에 올라감", pt: 15, subPt: 13 });
  chip(M, y + 3.35, CW, 0.75, "초기편에서 확인: 매일 최신 백업을 격리 VM에 실제로 되살려 6개 항목 비교 · 13 / 13 통과", null, { pt: 15 });
  terms([["WAL", "DB 변경을 먼저 적는 일지"], ["시점 복구(PITR)", "원하는 시각까지만 재생"], ["승격", "복구 중인 DB가 쓰기를 받기 시작함"], ["타임라인", "복구·승격 때마다 오르는 갈래 번호"]]);
}
}
// 원통(저장) 도형: 이 덱에서는 상자 + 위 타원으로 단순하게 그린다
function cyl(x, y, w, h, title, sub) {
  node(x, y, w, h, title, sub, { titlePt: 15, subPt: 13 });
  cur.addShape(pres.ShapeType.ellipse, { x, y: y - 0.1, w, h: 0.2, fill: { color: C.background1 }, line: { color: THEME.colors.dk2, width: 1.25 }, objectName: `cyl-${++seq}` });
}

// ══ 개요(후기편) ══
if (DECK === "late") {
content("개요: 초기편 다음에 남은 질문 일곱 개",
  "초기편에서 '복구가 된다'를 확인한 뒤 남은 질문이 둘이었다. 복구 절차 자체가 중간에 실패하거나(저장소 단절, 키 교체, 설정 파일 파손) 틀린 입력을 받으면 어떻게 되나(8단계, 12/3), "
  + "그리고 DB가 한 대뿐이면 한 대가 죽을 때 서비스가 멈추는데 두 대로 늘리면 무엇을 얻고 잃나(9단계, 12/4)다. 왼쪽 질문의 번호가 뒤 장의 번호(①~⑦)와 같다. "
  + "방법은 초기편과 같다. 고장 내고, 재고, 고치고, 다시 고장 낸다. 복제 실험은 조건마다 대부분 1회라 범위가 아니라 한 번의 값이다. 1인 작업이고 구현과 문서 작성에 AI 코딩 도구를 썼다. 서비스 자체에는 AI 기능이 없다.");
{
  const lw = 7.4, g = 0.06, h = 0.44;
  txt("12/3 복구 절차가 실패하면", { x: M, y: Y0, w: lw, h: 0.32, fontSize: 16, bold: true, color: C.accent3 });
  const q1 = [["① 복원 도중 저장소가 끊기면?", "반쪽 데이터로 끝나지 않나"], ["② 백업 키를 바꾼 뒤에도 복구되나?", "옛 키로 잠긴 파일"], ["③ 설정 파일이 깨지면?", "Restic으로 되살린 뒤"]];
  const q2 = [["④ 주 서버가 죽으면?", "자동 전환 · 몇 초 멈추나"], ["⑤ 복제 방식의 대가는?", "손실 ↔ 쓰기 중단"], ["⑥ 복제는 백업인가?", "실수로 전체 삭제"], ["⑦ 전환 뒤 옛 서버는?", "다시 대기 서버로"]];
  const qrow = (a, b, yy) => { node(M, yy, lw, h, a, null, { align: "left", titlePt: 15 }); txt(b, { x: M + lw - 3.0, y: yy, w: 2.9, h, fontSize: 13, color: C.accent3, align: "right", valign: "middle" }); };
  q1.forEach(([a, b], i) => qrow(a, b, Y0 + 0.38 + i * (h + g)));
  const y2 = Y0 + 0.38 + 3 * (h + g) + 0.08;
  txt("12/4 DB를 두 대로 늘리면", { x: M, y: y2, w: lw, h: 0.32, fontSize: 16, bold: true, color: C.accent3 });
  q2.forEach(([a, b], i) => qrow(a, b, y2 + 0.38 + i * (h + g)));
  const rx = M + lw + 0.5, rw = CW - lw - 0.5;
  txt("방법: 초기편과 같은 한 바퀴", { x: rx, y: Y0, w: rw, h: 0.36, fontSize: 16, bold: true, color: C.accent3 });
  [["고장 내기", null], ["재기", null], ["고치기", "ng"], ["다시 고장 내기", "ok"]].forEach(([a, k], i) => {
    chip(rx, Y0 + 0.42 + i * 0.82, rw, 0.62, a, k, { pt: 15 });
    if (i < 3) arrow(rx + rw / 2, Y0 + 0.42 + i * 0.82 + 0.62, rx + rw / 2, Y0 + 0.42 + (i + 1) * 0.82);
  });
  chip(rx, Y0 + 3.85, rw, 0.5, "기간 12/3~12/4 · 호스트 1 · VM 7", null, { pt: 13 });
  terms([["복제", "DB 변경을 다른 DB에 계속 따라 적음"], ["자동 전환", "주 서버가 죽으면 대기 서버가 스스로 넘겨받음"]]);
}
}

// ══ 구조 ══
function infraRight(rx, rw) {
  // 오른쪽: 격리망과 호스트 중계(호스트는 격리망 밖)
  zone(rx, Y0, rw, 2.75, "격리망 · 외부 통신 차단", { dash: true });
  chip(rx + 0.2, Y0 + 0.45, rw - 0.4, 0.6, "인터넷 · 운영 DB로 ✕", "ng", { pt: 14 });
  chip(rx + 0.2, Y0 + 1.25, rw - 0.4, 1.1, "복구 검증 VM", "ok", { sub: "검증 때만 생성 · 매일 04:30", dash: true });
  chip(rx + 0.2, Y0 + 2.95, rw - 0.4, 1.1, "호스트 중계(격리망 밖)", null, { sub: "ssh -R · 검증 동안만\nS3 읽기 전용 계정", subPt: 12 });
  arrow(rx + rw / 2, Y0 + 2.95, rx + rw / 2, Y0 + 2.35, "백업 읽기", { labelW: 1.2 });
}
if (DECK === "early") {
content("구조: 호스트 1대 · VM 6대 · 네트워크 2개",
  "호스트 한 대(i5 6코어, RAM 31GB) 위에 Terraform이 VM과 네트워크를 만들고 Ansible이 구성한다. 이 그림은 12/1~12/2 당시의 구조다. 사용자 요청은 로드밸런서(HAProxy) → 웹 서버 2대 → DB 한 대로 간다. "
  + "DB는 변경 일지(WAL)와 백업을 백업 저장소(Ceph S3)로 보내고, 모든 VM은 지표와 로그를 관측 서버로 보낸다. "
  + "오른쪽 격리망(ti-restore)은 외부 통신이 막힌 별도 네트워크다. 매일 최신 백업을 그 안의 VM 하나에 되살려 6개 항목을 비교하고 지운다. 격리 VM은 저장소로 가는 길이 없어서, 망 밖의 호스트가 SSH 역방향 포트 전달(ssh -R)로 검증하는 동안만 저장소 한 곳을 이어 준다. 이때 쓰는 S3 계정은 읽기 전용이라 검증이 잘못돼도 백업을 지우거나 덮어쓸 수 없다. "
  + "12/4(9단계)에 DB가 두 대(주 + 대기, Patroni·etcd)로 바뀌었다. 바뀐 구조는 후기편에 있다.");
{
  zone(M, Y0, 8.7, 4.3, "서비스망 ti-svc 192.168.80.0/24 · Terraform이 만들고 Ansible이 구성");
  const y1 = Y0 + 0.55;
  chip(M + 0.2, y1, 1.7, 0.85, "로드밸런서", null, { sub: "HAProxy" });
  chip(M + 2.35, y1 - 0.2, 1.5, 0.55, "웹 1", null);
  chip(M + 2.35, y1 + 0.5, 1.5, 0.55, "웹 2", null);
  chip(M + 4.4, y1, 2.6, 0.85, "DB 1대", null, { sub: "PostgreSQL · WAL-G", subPt: 12 });
  arrow(M + 1.9, y1 + 0.42, M + 2.35, y1 + 0.42, "요청", { });
  arrow(M + 3.85, y1 + 0.42, M + 4.4, y1 + 0.42);
  const y2 = y1 + 2.0;
  chip(M + 0.2, y2, 3.2, 0.95, "관측 서버", null, { sub: "지표 · 로그 · 알림" });
  chip(M + 4.0, y2, 4.4, 0.95, "백업 저장소", null, { sub: "Ceph S3 · WAL · 전체 백업" });
  arrow(M + 5.7, y1 + 0.85, M + 5.7, y2, "WAL · 백업", { labelW: 1.3 });
  arrow(M + 1.8, y1 + 1.15, M + 1.8, y2, "모든 VM의 지표 · 로그", { labelW: 2.3 });
  txt("DB는 12/4에 두 대로 바뀜(후기편)", { x: M + 0.2, y: Y0 + 3.85, w: 8.3, h: 0.3, fontSize: 12, color: C.accent3 });
  infraRight(M + 9.1, CW - 9.1);
  arrow(M + 8.4, y2 + 0.48, M + 9.1 + 0.2, y2 + 0.48);
  terms([["VM", "호스트 한 대 안의 가상 서버"], ["격리망", "인터넷 · 운영망과 끊긴 네트워크"], ["ssh -R", "호스트가 연결을 거꾸로 이어 주는 SSH 기능"]]);
}
} else {
content("구조: 12/4 상태 · VM 7대 · DB 2대",
  "호스트 한 대(i5 6코어, RAM 31GB) 위에 Terraform이 VM과 네트워크를 만들고 Ansible이 구성한다. 로드밸런서 VM 하나에서 HAProxy가 두 가지 일을 한다. :80은 사용자 요청을 웹 서버 2대에 나누고, :5432는 웹 서버가 DB에 붙는 입구(DB 입구)다. "
  + "DB는 두 대다. 각 DB 서버에서 Patroni가 PostgreSQL을 띄우고 관리한다. 누가 주 서버인지는 etcd에 적힌 임대로 정한다. etcd는 따로 된 서버가 아니라 DB 2대와 관측 서버 1대에 하나씩 얹힌 프로그램이고, 3대 중 2대가 동의해야 기록이 바뀐다. 주 서버의 Patroni가 임대를 연장하고, 대기 서버의 Patroni는 임대가 풀리는지 지켜본다. DB 입구는 1초마다 두 DB의 Patroni에 '네가 주 서버냐'를 물어 주 서버로만 보낸다. "
  + "주 서버는 변경을 대기 서버로 바로 흘려보내고(동기 복제, 12/4 결정), WAL과 백업을 저장소(Ceph S3)로 보낸다. 대기 서버도 필요하면 저장소에서 WAL을 받는다(⑦). 복구 검증은 격리망에서 하고, 망 밖의 호스트가 검증 동안만 읽기 전용 계정으로 저장소를 이어 준다.");
{
  zone(M, Y0, 8.7, 4.3, "서비스망 ti-svc 192.168.80.0/24 · Terraform이 만들고 Ansible이 구성");
  const y1 = Y0 + 0.5;
  // 로드밸런서 VM 하나 안에 :80과 :5432
  cur.addShape(pres.ShapeType.rect, { x: M + 0.1, y: y1 - 0.1, w: 1.95, h: 2.15, fill: { type: "none" }, line: { color: THEME.colors.dk2, width: 1 }, objectName: `lbvm-${++seq}` });
  txt("로드밸런서 VM", { x: M + 0.15, y: y1 - 0.08, w: 1.9, h: 0.26, fontSize: 12, color: C.accent3 });
  chip(M + 0.2, y1 + 0.25, 1.75, 0.7, "요청 나눔", null, { sub: "HAProxy :80", pt: 14, subPt: 12 });
  chip(M + 0.2, y1 + 1.2, 1.75, 0.7, "DB 입구", null, { sub: "HAProxy :5432", pt: 14, subPt: 12 });
  chip(M + 2.45, y1 + 0.05, 1.2, 0.45, "웹 1", null, { pt: 14 });
  chip(M + 2.45, y1 + 0.6, 1.2, 0.45, "웹 2", null, { pt: 14 });
  arrow(M + 1.95, y1 + 0.55, M + 2.45, y1 + 0.55);
  arrow(M + 3.05, y1 + 1.05, M + 1.95, y1 + 1.45);
  txt("웹 → DB 입구", { x: M + 2.55, y: y1 + 1.12, w: 1.4, h: 0.26, fontSize: 12, color: C.accent3 });
  chip(M + 4.3, y1 + 1.1, 4.2, 0.8, "DB 주 서버", "ok", { sub: "PostgreSQL + Patroni + etcd", subPt: 12 });
  chip(M + 4.3, y1 + 2.25, 3.0, 0.6, "DB 대기 서버", null, { sub: "PostgreSQL + Patroni + etcd", pt: 14, subPt: 12 });
  arrow(M + 1.95, y1 + 1.6, M + 4.3, y1 + 1.6);
  txt("쓰기는 주 서버로만", { x: M + 2.1, y: y1 + 1.65, w: 2.1, h: 0.26, fontSize: 12, color: C.accent3 });
  arrow(M + 5.8, y1 + 1.9, M + 5.8, y1 + 2.25);
  txt("복제", { x: M + 5.9, y: y1 + 1.93, w: 0.6, h: 0.26, fontSize: 12, color: C.accent3 });
  const y2 = y1 + 3.1;
  chip(M + 0.2, y2, 3.6, 0.65, "관측 서버", null, { sub: "지표 · 로그 · 알림 + etcd", pt: 14, subPt: 12 });
  chip(M + 4.3, y2, 4.2, 0.65, "백업 저장소", null, { sub: "Ceph S3 · WAL · 백업", pt: 14, subPt: 12 });
  arrow(M + 8.2, y1 + 1.9, M + 8.2, y2);
  txt("WAL\n백업", { x: M + 7.45, y: y1 + 2.3, w: 0.7, h: 0.5, fontSize: 12, color: C.accent3, align: "right" });
  arrow(M + 5.8, y2, M + 5.8, y1 + 2.85);
  txt("⑦", { x: M + 5.9, y: y2 - 0.26, w: 0.4, h: 0.24, fontSize: 12, color: C.accent3 });
  infraRight(M + 9.1, CW - 9.1);
  arrow(M + 8.5, y2 + 0.33, M + 9.1 + 0.2, y2 + 0.33);
  terms([["주 / 대기 서버", "쓰기를 받는 DB / 사본을 따라 적는 DB"], ["Patroni", "DB를 띄우고 주 서버를 정하는 관리자"], ["etcd", "DB 2대 · 관측 1대에 얹힌 공용 장부(별도 VM 아님)"], ["임대", "'지금 주 서버는 나'라는 기한 있는 기록"]]);
}
}

// ══ 초기편 ══
if (DECK === "early") {
// 개념 ①: 백업과 데이터 손실
content("개념: 백업은 어떻게 쌓이고, 장애 때 얼마나 잃나",
  "DB는 모든 변경을 먼저 WAL(Write-Ahead Log, 변경 일지)에 적는다. WAL-G가 이 일지를 조각 단위로 백업 저장소(S3)에 올린다. 조각은 다 차거나 보관 주기(archive_timeout, 이 프로젝트는 10초)가 지나면 닫혀서 올라간다. "
  + "장애로 DB 디스크를 잃으면, 아직 올라가지 않은 마지막 조각의 변경이 함께 사라진다. 그 길이가 RPO(Recovery Point Objective, 잃는 데이터를 시간으로 잰 것)이고, 설계상 보관 주기를 넘지 않아야 한다. "
  + "되살릴 때는 전체 백업(어느 순간의 DB 사진)을 풀고, 올라가 있는 WAL 조각을 차례로 재생해 원하는 시각에 멈춘다. 이것이 시점 복구(PITR)다. 다음 장 ①은 이 '보관 주기 = 최대 손실'이라는 전제가 깨진 사건이다.");
{
  const lx = M, lw = 1.9, x0 = M + 2.1, x1 = M + CW, segW = (x1 - x0 - 0.1 * 4) / 5;
  const yA = Y0 + 0.35, yB = Y0 + 1.95, hh = 0.7;
  txt("변경 일지(WAL)\n조각", { x: lx, y: yA, w: lw, h: hh, fontSize: 14, bold: true, color: C.text1, valign: "middle" });
  txt("백업 저장소(S3)", { x: lx, y: yB, w: lw, h: hh, fontSize: 14, bold: true, color: C.text1, valign: "middle" });
  for (let i = 0; i < 5; i++) {
    const x = x0 + i * (segW + 0.1);
    if (i < 4) {
      chip(x, yA, segW, hh, `조각 ${i + 1}`, null, { sub: "10초", pt: 14, subPt: 12 });
      arrow(x + segW / 2, yA + hh, x + segW / 2, yB, i === 0 ? "닫히면 올림" : null, { labelW: 1.4 });
      chip(x, yB, segW, hh, `조각 ${i + 1}`, "ok", { pt: 14 });
    } else {
      chip(x, yA, segW * 0.8, hh, "조각 5", "ng", { sub: "쓰는 중", pt: 14, subPt: 12 });
    }
  }
  const fx = x0 + 4 * (segW + 0.1) + segW * 0.8 + 0.08;
  vline(fx, yA - 0.2, yB + hh);
  txt("장애: 디스크 손실", { x: fx - 2.3, y: yB + hh + 0.02, w: 2.6, h: 0.3, fontSize: 13, bold: true, color: C.accent1, align: "right" });
  txt("잃는 구간 = RPO ≤ 보관 주기(10초)", { x: fx - 4.2, y: yA - 0.4, w: 4.1, h: 0.3, fontSize: 13, bold: true, color: C.accent1, align: "right" });
  const yC = yB + hh + 0.45;
  chip(M, yC, 3.4, 0.95, "되살리기", null, { sub: "전체 백업(사진)을 풂", pt: 15 });
  arrow(M + 3.4, yC + 0.47, M + 3.8, yC + 0.47);
  chip(M + 3.8, yC, 3.9, 0.95, "올라간 WAL 조각을 차례로 재생", null, { sub: "조각 1 → 2 → 3 → 4", pt: 15 });
  arrow(M + 7.7, yC + 0.47, M + 8.1, yC + 0.47);
  chip(M + 8.1, yC, CW - 8.1, 0.95, "원하는 시각에 멈춤", "ok", { sub: "시점 복구(PITR)", pt: 15 });
  terms([["WAL", "DB 변경을 먼저 적는 일지"], ["보관 주기", "조각을 닫아 올리는 최대 간격(archive_timeout)"], ["RPO", "장애로 잃는 데이터의 시간 길이"], ["시점 복구", "원하는 시각까지만 재생"]]);
}

// 격리 복구 검증
content("격리 복구 검증: 매일 백업을 실제로 되살려 본다",
  "백업 작업이 '성공'으로 끝나도 되살릴 수 있는지는 모른다. 그래서 매일 04:30에 최신 백업을 새 VM에 실제로 되살려 운영 DB와 비교한다. "
  + "① 격리망에 새 VM을 만든다(이전 실행의 흔적이 없고, 인터넷과 운영 DB에 닿지 않는다). ② 호스트가 이어 준 길로 최신 전체 백업과 WAL을 읽기 전용 계정으로 받는다. 그 직전에 운영 DB에 표식 한 줄을 넣고 WAL을 넘겨, 방금 전의 변경까지 되살아나는지 본다. "
  + "③ 복원하고 재생한다(복원 시작 → 쓰기 가능 7.8~12.9초). ④ 6개 항목을 비교한다: 표식이 있는가, 건수가 같은가, 내용 요약값이 같은가, 행마다 저장한 체크섬이 맞는가, 물리 구조 검사를 통과하는가, 복원본이 운영 백업 저장소에 쓰지 못하는가. ⑤ 판정을 결과 파일과 지표로 남기고 VM을 지운다. "
  + `정상 실행 ${V.restoreN}회 모두 통과했다(12/1~12/3 00:09, 보고서 5.5절. 그중 4회는 주문 10건 미만의 거의 빈 DB). 검증기를 일부러 속여(행 하나를 훼손) 실패로 잡는지도 시험했다.`);
{
  const w = 2.15, g = 0.35, y = Y0 + 0.2, h = 1.25;
  [["① 새 격리 VM", "인터넷 · 운영 DB ✕"], ["② 최신 백업 받기", "읽기 전용 계정"], ["③ 복원 · 재생", "7.8~12.9초"], ["④ 6개 항목 비교", "운영 DB와"], ["⑤ 판정 · VM 삭제", "결과 파일 · 지표"]].forEach(([a, b], i) => {
    chip(M + i * (w + g), y, w, h, a, i === 3 ? "ok" : null, { sub: b, pt: 15, subPt: 13 });
    if (i < 4) arrow(M + i * (w + g) + w, y + h / 2, M + (i + 1) * (w + g), y + h / 2);
  });
  txt("④에서 비교하는 6개 항목", { x: M, y: y + h + 0.25, w: 8, h: 0.35, fontSize: 15, bold: true, color: C.accent3 });
  const iw = (8.3 - 0.2 * 2) / 3;
  [["방금 넣은 표식", "최근 변경까지 왔나"], ["주문 건수", "운영 DB와 같나"], ["내용 요약값", "전체 내용이 같나"], ["행 체크섬", "행마다 훼손 없나"], ["물리 구조 검사", "인덱스 · 페이지"], ["운영 백업 보호", "복원본이 쓰지 못함"]].forEach(([a, b], i) =>
    chip(M + (i % 3) * (iw + 0.2), y + h + 0.7 + Math.floor(i / 3) * 0.95, iw, 0.8, a, null, { sub: b, pt: 14, subPt: 12 }));
  stat(M + 8.6, y + h + 0.25, CW - 8.6, 2.45, "정상 실행", `${V.restoreN} / ${V.restoreN} 통과`, "12/1~12/3 · 일부러 훼손하면 실패로 잡힘", "ok");
  terms([["체크섬", "행 내용으로 계산한 요약 숫자. 같으면 내용이 같음"], ["격리 VM", "검증 때만 만들고 지우는 가상 서버"]]);
}

dive("① 보관 주기를 10초로 줄였더니 오히려 전부 잃음",
  `트러블슈팅 005(12/1). 잃는 데이터(RPO)를 줄이려고 WAL 보관 주기를 60초에서 10초로 내렸다. 60초일 때 디스크 손실 실험에서는 장애 전에 '접수됨' 응답을 받은 주문 ${dlBefore60.acked_before_boundary}건 중 ${dlBefore60.lost_acked_orders}건(RPO ${f1(dlBefore60.measured_rpo_seconds)}초)을 잃었다. 10초로 바꾼 직후에는 ${dlBefore10.acked_before_boundary}건 중 ${dlBefore10.lost_acked_orders}건, 전부를 잃었다(RPO ${f1(dlBefore10.measured_rpo_seconds)}초). `
  + "원인: 주기를 바꾸려고 DB를 재시작했는데, 재시작 뒤 약 5분 동안은 쓰기가 있어도 WAL 조각이 닫히지 않아 저장소로 가지 않았다. 5분은 체크포인트(메모리의 변경을 디스크에 내려 적는 주기 작업) 기본 간격과 같다. 수동으로 조각을 닫으면 바로 올라갔다. 두 번 재현했다. 조각을 닫는 검사를 맡은 프로세스가 첫 체크포인트 전까지 깨지 않는 것으로 추정한다(PostgreSQL 소스는 읽지 않았다). "
  + `해결: DB가 시작될 때마다 체크포인트를 한 번 일으키는 작은 서비스(ti-pg-wake-checkpointer)를 넣었다. 재검증: 10초 주기 디스크 손실 6회의 RPO가 ${rpoRange}초로 모두 목표(10초) 안이었다.`,
  [["현상", `60초: ${dlBefore60.lost_acked_orders}건\n→ 10초: ${dlBefore10.lost_acked_orders}건 잃음`, `응답받은 주문 ${dlBefore10.acked_before_boundary}건 중\nRPO ${f1(dlBefore60.measured_rpo_seconds)} → ${f1(dlBefore10.measured_rpo_seconds)}초`, "ng"],
   ["원인", "재시작 뒤 약 5분\nWAL이 안 올라감", "첫 체크포인트 전까지\n(추정 · 소스 확인 안 함)", null],
   ["해결", "시작 때\n체크포인트 1회", "DB가 켜질 때마다 자동 실행", "ok"],
   ["재검증", `RPO ${rpoRange}초`, `목표 10초 이내 · 6회\n(고치기 전 ${f1(dlBefore10.measured_rpo_seconds)}초)`, "ok"]],
  "설정을 바꾼 직후에는 바뀐 설정보다 재시작의 부작용을 먼저 본다",
  [["체크포인트", "메모리의 변경을 디스크에 내려 적는 주기 작업(기본 5분)"], ["재시작", "설정을 바꾸려 DB를 껐다 켬"]]);

// 개념 ②: 감시와 알림
content("개념: 장애를 어떻게 알아채나",
  "모든 VM에서 수집기(exporter)가 지표를 내놓고, 관측 서버의 VictoriaMetrics가 15초마다 가져가 저장한다. vmalert가 15초마다 규칙(예: 'DB 응답 없음이 30초 이어지면')을 평가하고, 조건이 맞으면 Alertmanager에 알린다. Alertmanager는 비슷한 알림을 묶고 걸러 통지를 보낸다(이 프로젝트는 파일에 적어 건수를 센다). "
  + "알림은 둘로 나뉜다. 원인 알림은 고장 난 것 자체(DB가 멈춤)를, 증상 알림은 그 결과(오류율 상승, 서비스 점검 실패)를 말한다. 원인 알림이 와야 운영자가 바로 고칠 곳을 본다. "
  + "억제는 원인 알림이 울리는 동안 그 결과인 증상 알림의 통지를 보내지 않는 규칙이다. 알림을 지우는 것이 아니라 통지만 막는다. 다음 두 장은 원인 알림이 오지 않던 문제(②)와 통지가 너무 많던 문제(③)다.");
{
  const w = 2.15, g = 0.35, y = Y0 + 0.25, h = 1.3;
  [["수집기", "각 VM · 지표를 내놓음"], ["지표 저장소", "VictoriaMetrics\n15초마다 가져감"], ["규칙 평가", "vmalert\n조건이 N초 이어지면"], ["묶기 · 억제", "Alertmanager"], ["통지", "운영자에게\n(여기선 파일)"]].forEach(([a, b], i) => {
    chip(M + i * (w + g), y, w, h, a, null, { sub: b, pt: 16, subPt: 12 });
    if (i < 4) arrow(M + i * (w + g) + w, y + h / 2, M + (i + 1) * (w + g), y + h / 2);
  });
  const y2 = y + h + 0.5, cw = (CW - 0.5) / 2;
  chip(M, y2, cw, 1.0, "원인 알림: DB 멈춤", "ok", { sub: "고칠 곳을 바로 가리킴", pt: 16 });
  chip(M + cw + 0.5, y2, cw, 1.0, "증상 알림: 오류율 상승 · 점검 실패", "ng", { sub: "결과만 보임 · 원인은 따로 찾아야", pt: 16 });
  chip(M, y2 + 1.25, CW, 0.85, "억제 = 원인 알림이 울리는 동안 증상 알림의 통지만 막음 (알림은 남음)", null, { pt: 15 });
  terms([["지표", "시간에 따라 변하는 숫자(예: DB 응답 여부)"], ["통지", "사람에게 실제로 보낸 알림 한 통"], ["억제", "원인 알림이 있는 동안 증상 통지를 막음"]]);
}

dive("② DB 서버가 통째로 꺼지자 원인 알림이 오지 않음",
  "4·5단계와 12/2 교차 검토. DB 서버(VM)가 통째로 꺼지면 그 안의 수집기도 함께 꺼져서, 'DB 응답 없음' 지표(ti_pg_up)가 0이 되는 것이 아니라 아예 사라진다. 규칙 'ti_pg_up == 0'은 값이 없으니 참이 되지 않아 원인 알림(PostgresDown)이 울리지 않았고, 증상 알림만 나갔다. 운영자는 웹 쪽을 먼저 보게 된다. "
  + `해결: 관측 서버가 그 서버에서 지표를 가져오지 못한 것(up == 0)도 조건에 넣었다. 다시 DB VM을 끈 훈련에서 PostgresDown이 ${V.dbDownAlert}초 뒤 도착했다(보고서 4.10절 f). 이 규칙은 조건이 이어지기를 기다리는 시간과 수집·평가 주기가 더해져 수십 초가 걸리는 것이 정상이다.`,
  [["현상", "원인 알림이 안 옴", "DB 서버를 껐는데 증상 알림만\n→ 엉뚱한 곳(웹)을 보게 됨", "ng"],
   ["원인", "지표가 0이 아니라\n사라짐", "수집기도 서버와 함께 꺼짐\n'값 = 0' 조건은 참이 안 됨", null],
   ["해결", "가져오기 실패도\n조건에", "up == 0 이면 DB 멈춤으로 봄", "ok"],
   ["재검증", `${V.dbDownAlert}초 뒤 도착`, "고치기 전: 오지 않음\n수집 · 평가 주기 + 조건 지속\n+ 묶음 대기가 더해진 값", "ok"]],
  "지표가 0인 것과 사라진 것은 다르다: 수집 상태를 함께 본다",
  [["up", "관측 서버가 그 대상에서 지표를 가져왔는지(1/0)"], ["PostgresDown", "DB 멈춤 원인 알림의 이름"]]);

dive(`③ DB 장애 한 번에 통지 5통`,
  "5단계(12/1). 직접 정한 장애 5종과 '알림이 오지 않아야 하는' 짧은 재시작 1종을 각 1회 내서 통지를 셌다. DB 멈춤 한 번에 통지가 5통(원인 PostgresDown 1, 증상 ServiceProbeFailed 2, HighErrorRate 2) 나갔다. 운영자는 같은 장애를 다섯 번 보게 된다. "
  + "해결: 증상 규칙을 지우지 않고 억제 규칙을 넣었다. 웹 서버 한 대만 죽는 경우처럼 원인 알림 없이 증상만 있는 장애도 있어서다. 억제가 걸리도록 원인 쪽 지표를 더 빨리 보게 했다. "
  + `재검증: 같은 시나리오 6개의 발생 통지 합계 ${V.notify[0]} → ${V.notify[1]}건, 도착하지 않은 원인 알림은 전후 모두 0건(보고서 5.7절). 통지 수만 세면 알림을 무디게 만든 것도 개선으로 보이므로, 원인 알림이 오는지와 짧은 재시작에 울리지 않는지를 함께 쟀다.`,
  [["현상", "장애 1번에 통지 5통", "원인 1 + 증상 4\n→ 같은 장애를 다섯 번 봄", "ng"],
   ["원인", "증상 알림도\n각자 울림", "원인과 증상의 관계가\n규칙에 없음", null],
   ["해결", "억제 규칙", "원인이 울리는 동안\n증상 통지만 막음", "ok"],
   ["재검증", "DB 멈춤 5 → 1통", `시나리오 6개 합계 ${V.notify[0]} → ${V.notify[1]}통\n원인 알림 누락 0`, "ok"]],
  "통지를 줄이기 전에 놓치지 않는지부터 잰다",
  [["원인 / 증상 알림", "고장 난 것 자체 / 그 결과"]]);

dive(`④ 감사 규칙: 파일엔 ${V.audit[0]}개, 커널엔 ${V.audit[1]}개`,
  "트러블슈팅 007. 감사 로그(auditd)는 누가 어떤 파일을 열고 어떤 명령을 실행했는지 커널이 남기는 기록이다. 사고 뒤 '누가 백업 키를 읽었나'를 답하려고 둔다. 규칙 파일, Ansible 실행 결과, 서비스 상태, 멱등성 검사 넷이 모두 정상이었는데, 실제로 DB 서버에서 백업 키를 읽어 보니 기록이 남지 않았다. auditctl -l로 커널에 실제로 올라간 규칙을 세 보니 파일의 14개 중 12개였다. "
  + "원인: 첫 실행에서 그 VM에 없는 디렉터리를 가리키는 규칙 때문에 적재가 중간에 멈췄고, 그 뒤 실행에서는 파일이 이미 맞아 Ansible의 후속 작업(핸들러)이 다시 적재하지 않았다. "
  + "해결: 파일 변경에 기대지 않고 매번 커널의 실제 규칙 수를 세어 다르면 다시 적재하고, 그래도 다르면 실패시킨다. 적용 뒤 커널 규칙 14개, 키 읽기가 로그 저장소에서 검색됐다. 실행과 실행 사이에 규칙이 지워지는 경우는 매일 05:30의 드리프트 점검이 잡는다(드리프트 훈련에서 확인).",
  [["현상", "백업 키를 읽었는데\n기록 없음", "파일 · Ansible · 서비스 · 멱등성\n모두 정상 → 사고 뒤 추적 불가", "ng"],
   ["원인", `커널엔 ${V.audit[1]}개만`, "그 VM에 없는 디렉터리 규칙에서\n적재가 멈춤 → 뒤 실행은 안 함", null],
   ["해결", "커널의 실제 수를 셈", "다르면 다시 적재\n그래도 다르면 실패", "ok"],
   ["재검증", `커널 ${V.audit[0]}개 · 기록 검색됨`, "규칙 삭제는 야간\n드리프트 점검이 잡음", "ok"]],
  "설정 파일이 맞아도 실행 중인 상태는 다를 수 있다",
  [["감사 로그(auditd)", "누가 어떤 파일 · 명령을 썼는지 커널이 남기는 기록"], ["키", "백업 암호화 키"], ["적재", "규칙 파일을 커널에 올림"], ["핸들러", "파일이 바뀐 실행에서만 도는 Ansible 후속 작업"]]);

// ⑤ 무중단 패치
content("⑤ 서버를 미리 비우고 한 대씩 패치하면 끊기지 않는다",
  `7단계와 12/2 재측정. 웹 서버를 그냥 재부팅하면, 로드밸런서의 상태 점검이 그 서버를 죽었다고 판단하기까지(최대 4초) 그쪽으로 간 요청과 처리 중이던 요청이 실패한다. `
  + "그래서 한 대씩 ① 로드밸런서에서 그 서버를 비우고(drain: 새 요청을 보내지 않음) ② 처리 중인 요청이 끝나기를 기다리고 ③ 패치·재부팅 ④ 앱의 상태 확인 주소(/healthz)가 정상인지 직접 보고 ⑤ 다시 넣은 뒤 다음 서버로 간다. "
  + `같은 부하(초당 10건)에서 실제 보안 패치를 이 절차로 올리자 요청 ${patchRolling.requests_total.toLocaleString()}건 중 실패 ${patchRolling.requests_failed}건이었다(1회). 비우지 않고 재부팅한 재현에서는 ${patchNaive.requests_total}건 중 ${patchNaive.requests_failed}건(${f1(patchNaive.failure_ratio_percent)}%)이 실패했다. 한 일(실제 패치와 재현)이 달라 같은 조건의 대조는 아니다.`);
{
  const w = 2.15, g = 0.35, y = Y0 + 0.2, h = 1.2;
  [["① 비우기", "새 요청을 안 보냄"], ["② 기다리기", "처리 중 요청 끝"], ["③ 패치 · 재부팅", ""], ["④ 직접 확인", "/healthz 정상"], ["⑤ 다시 넣기", "→ 다음 서버"]].forEach(([a, b], i) => {
    chip(M + i * (w + g), y, w, h, a, i === 0 || i === 4 ? "ok" : null, { sub: b || null, pt: 16, subPt: 13 });
    if (i < 4) arrow(M + i * (w + g) + w, y + h / 2, M + (i + 1) * (w + g), y + h / 2);
  });
  const by = y + h + 0.75, x0 = M + 3.3, x1 = M + CW - 1.6, bh = 0.6;
  txt("실패한 요청 비율 (초당 10건 · 각 1회 · 위는 실제 보안 패치, 아래는 재부팅 재현이라 같은 조건의 대조는 아님)", { x: M, y: by - 0.45, w: CW, h: 0.35, fontSize: 13, bold: true, color: C.accent3 });
  const pct = (a, b) => 100 * a / b, maxP = 8;
  [["미리 비우고 패치", patchRolling, "ok"], ["비우지 않고 재부팅", patchNaive, "ng"]].forEach(([lab, r, k], i) => {
    const yy = by + i * (bh + 0.35);
    txt(lab, { x: M, y: yy, w: 3.1, h: bh, fontSize: 15, bold: true, color: C.text1, valign: "middle" });
    const p = pct(r.requests_failed, r.requests_total), ww = Math.max(0.04, (x1 - x0) * p / maxP);
    box(x0, yy, ww, bh, k === "ok" ? C.accent6 : C.accent5, { line: k === "ok" ? THEME.colors.accent2 : THEME.colors.accent1, lineW: 1.25 });
    txt(`${f1(p)}%  (${r.requests_failed} / ${r.requests_total.toLocaleString()})`, { x: x0 + ww + 0.15, y: yy, w: 3.2, h: bh, fontSize: 15, bold: true, color: C.text1, valign: "middle" });
  });
  terms([["drain(비우기)", "로드밸런서가 그 서버로 새 요청을 보내지 않음"], ["상태 점검", "로드밸런서가 2초마다 서버가 살았는지 확인"], ["/healthz", "앱이 DB까지 닿는지 답하는 주소"]]);
}

// ⑥ 부하 도구
content("⑥ 측정 도구가 실패를 덜 세고 있었다",
  `12/1에는 그냥 재부팅해도 실패가 ${naive1.requests_total}건 중 ${naive1.requests_failed}건(${f1(naive1.failure_ratio_percent)}%)이라 '상태 점검이 대부분 흡수한다'고 해석했다. 이 해석은 틀렸다. `
  + "부하 도구가 앞 요청의 응답을 기다린 뒤 다음 요청을 보냈다. 서버가 응답하지 않는 동안에는 요청 하나가 제한 시간(2초)까지 묶여 있어 그 구간에 나가는 요청 자체가 적었다. 실제 사용자는 서로 기다려 주지 않는다. "
  + `도구를 정해진 시각마다 보내도록 고치고 같은 재현을 다시 재니 ${patchNaive.requests_total}건 중 ${patchNaive.requests_failed}건(${f1(patchNaive.failure_ratio_percent)}%)이 실패였다(12/2, 보고서 5.9·5.11절). 12/2 교차 검토에서 찾았다.`);
{
  const x0 = M + 2.6, x1 = M + CW - 0.2, tmax = 10, sx = (t) => x0 + (x1 - x0) * t / tmax;
  const rows = [["응답을 기다린 뒤\n다음 요청", Y0 + 0.4, [0, 1, 2, 3, 3.6, 5.6, 7.6, 8.4, 9.2], [3.6, 5.6]],
                ["정해진 시각마다\n요청", Y0 + 2.0, [0, 0.8, 1.6, 2.4, 3.2, 4.0, 4.8, 5.6, 6.4, 7.2, 8.0, 8.8, 9.6], [4.0, 4.8, 5.6, 6.4]]];
  rows.forEach(([lab, y, sends, fails], i) => {
    txt(lab, { x: M, y, w: 2.4, h: 0.9, fontSize: 14, bold: true, color: C.text1, valign: "middle" });
    box(sx(3.5), y - 0.1, sx(7.5) - sx(3.5), 1.1, C.background2);
    if (i === 0) txt("서버 응답 없음", { x: sx(3.5), y: y - 0.42, w: sx(7.5) - sx(3.5), h: 0.3, fontSize: 12, color: C.accent3, align: "center" });
    sends.forEach((t) => {
      const bad = fails.includes(t);
      box(sx(t), y + 0.15, 0.12, 0.6, bad ? THEME.colors.accent1 : THEME.colors.dk2);
      if (i === 0 && bad && t === 3.6) box(sx(t) + 0.12, y + 0.4, sx(5.6) - sx(t) - 0.14, 0.1, THEME.colors.accent1);
    });
    txt(i === 0 ? `실패 ${naive1.requests_failed} / ${naive1.requests_total}건 (${f1(naive1.failure_ratio_percent)}%) · 12/1` : `실패 ${patchNaive.requests_failed} / ${patchNaive.requests_total}건 (${f1(patchNaive.failure_ratio_percent)}%) · 12/2`,
      { x: x0, y: y + 0.85, w: x1 - x0, h: 0.32, fontSize: 13, bold: true, color: i === 0 ? C.text2 : C.accent1, align: "right" });
  });
  txt("같은 재현(비우지 않고 재부팅) · 세로 막대 = 요청 하나(주황 = 실패) · 가로 주황 = 제한 시간 2초 동안 묶임 · 개념도", { x: M, y: Y0 + 3.3, w: CW, h: 0.3, fontSize: 12, color: C.accent3 });
  box(M, Y0 + 3.75, CW, 0.6, C.background1, { line: THEME.colors.dk2, lineW: 1 });
  txt("결과가 좋으면 측정 도구부터 의심한다", { x: M + 0.3, y: Y0 + 3.75, w: CW - 0.6, h: 0.6, fontSize: 17, bold: true, color: C.text1, valign: "middle" });
  terms([["부하 도구", "가짜 주문을 계속 보내 실패를 세는 스크립트(chaos/loadgen.py)"], ["제한 시간", "응답을 기다리는 최대 시간"]]);
}

// 드리프트 점검
content(`드리프트 점검: 손으로 바꾼 설정 6건 중 ${V.drift[0]}건을 잡음`,
  "드리프트는 코드가 정한 설정과 실제 서버 설정이 어긋나는 것이다. 누가 손으로 고쳤거나, 다른 프로그램이 덮어썼을 때 생긴다. 매일 05:30에 Ansible을 '바꾸지 않고 비교만 하는' 모드로 돌려, 바꿔야 할 것이 있으면 어긋남으로 보고한다. "
  + "훈련에서 6가지를 일부러 어긋나게 했다(SSH 설정 파일, 예약 작업 파일 권한, 백업 타이머 정지, 커널의 감사 규칙, 커널 매개변수의 실행 중 값, 코드에 없는 방화벽 규칙). 점검은 5건을 잡았고, make config로 되돌렸다. "
  + "놓친 1건은 'DB 5432 포트를 모두에게 연다'는 규칙이었다. Ansible은 있어야 할 규칙만 보고, 없어야 할 규칙이 생긴 것은 보지 않는다. 이것은 동작 확인(make smoke)이 잡았다. 그 항목이 '호스트에서 DB 5432에 접속하면 막혀야 한다'를 실제로 접속해 보기 때문이다. 같은 훈련을 두 번 돌렸고 결과가 같았다.");
{
  const items = [["SSH 설정 파일 내용", true], ["예약 작업 파일 권한", true], ["백업 타이머 정지", true], ["커널의 감사 규칙", true], ["커널 매개변수(실행 중 값)", true], ["코드에 없는 방화벽 규칙\n(DB 5432 전체 개방)", false]];
  const w = (CW - 0.3 * 2) / 3, h = 1.0;
  items.forEach(([a, ok], i) => chip(M + (i % 3) * (w + 0.3), Y0 + 0.1 + Math.floor(i / 3) * (h + 0.25), w, h, a, ok ? "ok" : "ng", { sub: ok ? "점검이 잡음" : "점검이 놓침", pt: 15, subPt: 13 }));
  const y = Y0 + 2.65;
  chip(M + 2 * (w + 0.3), y, w, 0.95, "동작 확인이 잡음", "ok", { sub: "5432에 실제로 접속해 봄", pt: 15 });
  arrow(M + 2 * (w + 0.3) + w / 2, Y0 + 0.1 + h + 0.25 + h, M + 2 * (w + 0.3) + w / 2, y);
  chip(M, y, 2 * w + 0.3, 0.95, "코드에 있는 것만 비교하는 점검은 새로 생긴 것을 못 본다", null, { sub: "→ 실제 동작을 시험하는 점검과 겹쳐 둔다", pt: 15 });
  terms([["드리프트", "코드가 정한 설정과 실제 서버가 어긋남"], ["make smoke", "서비스와 백업이 실제로 동작하는지 22개 항목 확인"]]);
}

// 교차 검토
content("교차 검토: 결론을 모르는 AI 검토 세션 4개",
  `12/2에 영역을 넷(프로비저닝·패치, 백업·복구, 관측·알림, 하드닝·보안)으로 나눠, 작업 과정과 결론을 모르는 별도의 AI 세션 넷에게 코드, 문서, 결과 파일, 실행 중인 시스템만 주고 읽기 전용으로 다시 따지게 했다. 만든 쪽은 자기 가정을 의심하지 못하기 때문이다. 제3자 감사가 아니다. `
  + `측정값은 원자료와 일치했고, 결함 ${V.reviewDefects}건과 틀린 서술이 나왔다(보고서 5.10절). 이 덱의 ②(DB 서버가 꺼지면 원인 알림 없음)와 ⑥(부하 도구가 실패를 덜 셈)이 여기서 나왔다. 그 밖에 패치 사전 점검이 비워진 서버를 정상으로 셈, 복구 절차가 DB를 멈춘 뒤에야 입력을 검사함 등이 있었다. `
  + "고친 뒤 대부분은 고치기 전이라면 틀렸을 조건을 다시 만들어 확인했다(5.11절). 서비스 자체에는 AI 기능이 없다.");
{
  const x1 = M, w1 = 2.9, h = 0.8, g = 0.22;
  ["코드", "문서", "결과 파일", "실행 중 시스템"].forEach((t, i) => chip(x1, Y0 + 0.1 + i * (h + g), w1, h, t, null, { pt: 16 }));
  const x2 = M + 3.6, w2 = 3.3, mid = Y0 + 0.1 + 1.5 * (h + g) + h / 2 - 0.4;
  chip(x2, mid - 0.5, w2, 1.8, "AI 검토 세션 4개", null, { sub: "만든 쪽은 자기 가정을 못 의심함\n결론을 모름 · 읽기 전용 · 감사 아님", pt: 18 });
  arrow(x1 + w1, mid + 0.4, x2, mid + 0.4, "대조");
  const x3 = M + 7.6, w3 = CW - 7.6;
  chip(x3, Y0 + 0.1, w3, 0.85, "측정값 일치", "ok", { sub: "장애 · 알림 · 패치 실행", pt: 16 });
  chip(x3, Y0 + 1.1, w3, 2.0, `결함 ${V.reviewDefects}건 · 예`, "ng", { sub: "② DB 서버가 꺼지면 원인 알림 없음\n⑥ 부하 도구가 실패를 덜 셈\n패치 사전 점검이 비운 서버를 정상으로 셈", pt: 16, subPt: 13 });
  chip(x3, Y0 + 3.25, w3, 0.85, "고친 뒤 다시 고장 내 확인", "ok", { pt: 16 });
  arrow(x2 + w2, mid + 0.4, x3, mid + 0.4);
  terms([["교차 검토", "만든 쪽이 아닌 눈으로 같은 자료를 다시 따짐"]]);
}
}

// ══ 후기편 ══
if (DECK === "late") {
// 개념: 비동기 · 동기 복제
content("개념: 복제는 '언제 접수됐다고 답하나'로 갈린다",
  "복제는 주 서버의 변경(WAL)을 대기 서버가 계속 따라 적는 것이다. 두 방식은 앱에게 '저장됐다'고 답하는 시점이 다르다. "
  + "비동기는 ① 주 서버에 적고 ② 바로 앱에 답한 뒤 ③ 나중에 대기 서버로 보낸다. 빠르지만, ②와 ③ 사이에 주 서버가 사라지면 이미 '접수됨'이라고 답한 주문이 대기 서버에 없다. "
  + `동기는 ① 주 서버에 적고 ② 대기 서버가 받아 적은 것을 확인한 뒤 ③ 앱에 답한다. 답한 주문은 대기 서버에도 있지만, 대기 서버의 확인을 못 받으면 답하지 못하고 멈춘다. 같은 호스트(왕복 ${f1(a0.rtt_ms)}ms)에서 커밋 지연 p50은 비동기 ${f1(a0.p50_ms)}ms, 동기 ${f1(s0.p50_ms)}ms였다(30초 1회).`);
{
  const pw = (CW - 0.6) / 2;
  [["비동기", [["① 주 서버에 적음", null], ["② 앱에 '저장됨'", null], ["③ 나중에 대기 서버로", "ng"]], "빠름 · 답한 주문을 잃을 수 있음", "ng"],
   ["동기", [["① 주 서버에 적음", null], ["② 대기 서버가 받아 적음", "ok"], ["③ 앱에 '저장됨'", null]], "잃지 않음 · 확인 못 받으면 멈춤", "ok"]].forEach(([t, steps, res, k], j) => {
    const x = M + j * (pw + 0.6);
    txt(t, { x, y: Y0, w: pw, h: 0.4, fontSize: 18, bold: true, color: k === "ok" ? C.accent2 : C.accent1 });
    steps.forEach(([a, kk], i) => {
      chip(x, Y0 + 0.5 + i * 0.95, pw, 0.72, a, kk, { pt: 16 });
      if (i < 2) arrow(x + pw / 2, Y0 + 0.5 + i * 0.95 + 0.72, x + pw / 2, Y0 + 0.5 + (i + 1) * 0.95);
    });
    chip(x, Y0 + 3.45, pw, 0.85, res, k, { pt: 15, sub: j === 0 ? `커밋 지연 ${f1(a0.p50_ms)}ms` : `커밋 지연 ${f1(s0.p50_ms)}ms`, subPt: 13 });
  });
  terms([["커밋 지연", "앱이 '저장됨' 답을 받기까지 걸린 시간"], ["p50", "절반이 이보다 빠른 값"], ["왕복", "두 서버 사이를 한 번 오가는 시간"]]);
}

// 개념: 자동 전환
content("개념: 주 서버가 죽으면 누가 넘겨받나",
  "누가 주 서버인지는 '임대'라는 기한 있는 기록으로 정한다. 임대는 etcd에 적는다. etcd는 DB 2대와 관측 서버 1대에 하나씩 있는 공용 장부이고, 3대 중 2대가 동의해야 기록이 바뀐다(과반수). 그래서 DB 서버 한 대가 죽어도 장부는 살아 있다. "
  + "① 주 서버의 Patroni가 10초마다 임대를 연장한다. ② 주 서버가 죽으면 연장이 끊긴다. ③ 기한(TTL, 30초)이 지나면 대기 서버의 Patroni가 임대를 가져가 승격한다. ④ DB 입구(HAProxy :5432)는 1초마다 두 서버에 주 서버인지 물어, 새 주 서버로 쓰기를 보낸다. "
  + "고립은 주 서버가 살아 있지만 대기 서버·etcd와 끊긴 상태다. 고립된 주 서버는 임대를 연장하지 못하면 스스로 쓰기를 멈춘다(물러남). 이 동안 대기 서버가 승격한다. TTL을 줄이면 빨리 넘어가지만, 망이 잠깐 흔들려도 헛전환이 날 수 있다.");
{
  const w = 2.6, g = 0.5, y = Y0 + 0.2, h = 1.35;
  [["① 임대 연장", "주 서버 Patroni\n10초마다"], ["② 주 서버 꺼짐", "연장이 끊김"], ["③ TTL 30초 뒤", "대기 서버가 임대를\n가져가 승격"], ["④ DB 입구가 전환", "1초마다 물어\n새 주 서버로"]].forEach(([a, b], i) => {
    chip(M + i * (w + g), y, w, h, a, i === 1 ? "ng" : i === 2 ? "ok" : null, { sub: b, pt: 16, subPt: 13 });
    if (i < 3) arrow(M + i * (w + g) + w, y + h / 2, M + (i + 1) * (w + g), y + h / 2);
  });
  const y2 = y + h + 0.45;
  chip(M, y2, 5.4, 1.2, "etcd 3대 = 공용 장부", null, { sub: "DB 2 + 관측 1 · 3대 중 2대가 동의해야 바뀜\n→ DB 서버 한 대가 죽어도 장부는 삶", pt: 16, subPt: 13 });
  chip(M + 5.8, y2, CW - 5.8, 1.2, "고립 → 물러남", "ng", { sub: "주 서버는 살아 있지만 대기 서버 · etcd와 끊김\n→ 임대를 못 지키면 스스로 쓰기를 멈춤", pt: 16, subPt: 13 });
  terms([["TTL", "연장 없이 임대가 버티는 시간(30초)"], ["승격", "대기 서버가 쓰기를 받는 주 서버가 됨"], ["고립", "살아 있지만 다른 서버와 끊김"], ["물러남", "임대를 잃은 주 서버가 쓰기를 멈춤"]]);
}

dive("① 복원 도중 저장소가 끊기자 데이터 일부만으로 승격",
  "트러블슈팅 012(12/3). 운영 DB를 최신 시점으로 복구하는 도중, DB 서버에서 저장소(S3)로 가는 패킷을 버렸다. 멈춘 WAL 내려받기를 끊자 PostgreSQL이 '그 WAL은 더 없다'로 받아들여 재생을 끝내고 승격했다. 데이터 일부가 빠진 채 서비스가 다시 쓰기를 받기 시작한 것이다. 고치기 전에는 플레이북이 빈 메시지로 실패하거나, 이처럼 반쪽 데이터로 성공처럼 끝났다. "
  + "원인: PostgreSQL은 WAL 하나를 받을 때 restore_command라는 명령을 부르는데, 이 명령이 실패하면 이유를 묻지 않고 '더 없음 → 재생 끝'으로 본다. 저장소에 닿지 못한 것과 정말 없는 것을 구별하지 못한다. "
  + "해결: 래퍼 ti-wal-restore가 wal-g의 결과를 나눈다. 정말 없음(wal-g 종료 코드 74) → 1(PostgreSQL에게 '재생 끝'), 그 밖의 실패·60초 초과 → 126(PostgreSQL이 복구 자체를 멈추는 값). 두 번째 방어선으로 승격 직후 위치가 저장소의 마지막 WAL에 닿았는지 확인한다. "
  + `재검증: 고친 뒤 자동 3회 모두 반쪽 승격 0회. 끊은 실행은 차단 ${V.cutStop}초 뒤 PostgreSQL이 스스로 복구를 멈췄고 원래 데이터 디렉터리를 남겼다. 차단을 풀고 같은 명령을 다시 실행하면 복구됐다.`,
  [["현상", "데이터 일부만으로 승격", "빠진 채로 쓰기를 받기 시작\n(고치기 전 · 끊은 실행)", "ng"],
   ["원인", "'닿지 못함'을\n'없음'으로 처리", "WAL 받기 명령이 실패하면\nPostgreSQL은 재생 끝으로 봄", null],
   ["해결", "실패를 둘로 나눔", "정말 없음 → 재생 끝\n닿지 못함 → 복구 중단", "ok"],
   ["재검증", "반쪽 승격 0 / 3", `고친 뒤 자동 3회 · 차단 → 스스로 멈춤:\n기다리면 60.9초(받기 제한 60초)\n멈춘 받기를 끊으면 ${V.cutStop}초`, "ok"]],
  "복구가 멈춰야 할 때 성공처럼 끝나는 것이 가장 위험하다",
  [["반쪽 승격", "WAL 일부만 재생한 채 승격"], ["restore_command", "PostgreSQL이 WAL 하나를 받을 때 부르는 명령"], ["래퍼", "명령을 감싸 결과를 바꿔 넘기는 작은 스크립트"]]);

dive("② 키를 바꾼 뒤, 새 백업도 복구가 시작되지 않음",
  "트러블슈팅 013(12/3). 백업은 저장소로 보내기 전에 암호화한다. 운영 WAL-G 암호화 키를 옛 키(V1)에서 새 키(V2)로 바꾸고 새 키로 전체 백업을 새로 받았다. 예상은 '새 키만 있으면 새 백업은 복원된다'였다. "
  + "결과: 격리 VM에서 새 키만으로 새 전체 백업을 내려받는 데는 성공했지만, 재생을 시작하기 전에 멈췄다. 복구는 먼저 타임라인 이력 파일(.history, 2장)을 읽는데, 그 파일은 교체 전에 옛 키로 잠겨 올라가 있었다. 이대로면 매일의 복구 검증과 운영 시점 복구가 모두 막힌다. 틀린 키는 '키가 틀렸다'가 아니라 '조각이 깨졌다'로만 나온다. "
  + `해결: 옛 키 목록(/etc/wal-g/keyring)을 두고, 래퍼가 새 키로 못 풀면 옛 키로 다시 시도한다. 재검증: ${f1(keyR1.restore_seconds)}초에 복원, 복원본 주문 ${keyR1.restored.total_rows.toLocaleString()}건이 기준 ${keyR1.expected.count.toLocaleString()}건과 일치(요약값 포함, 1회). `
  + "대가: 옛 키가 DB 서버에 남는다. 옛 키로 잠긴 백업이 저장소에서 지워질 때까지는 지울 수 없다. 남은 한계: 교체 전 백업을 운영 복구 절차로 직접 받는 데는 옛 키를 줄 방법이 없어 실패했다.",
  [["현상", "새 키 · 새 백업인데\n복구 중단", "재생 시작 전에 멈춤\n→ 매일 복구 검증이 막힘", "ng"],
   ["원인", "옛 키로 잠긴\n이력 파일", "교체 전에 올라간\n타임라인 이력(.history)", null],
   ["해결", "옛 키 목록으로 재시도", "새 키로 못 풀면 옛 키로\n대가: 옛 키가 서버에 남음", "ok"],
   ["재검증", `${f1(keyR1.restore_seconds)}초 · ${keyR1.restored.total_rows.toLocaleString()}건 일치`, "복원 시작 → 쓰기 가능 · 기준점과\n건수 · 요약값 일치 (1회)", "ok"]],
  "키를 바꾸면 옛 키도 복구 경로에 남는다",
  [["키 교체", "백업 암호화 키를 옛 키(V1)에서 새 키(V2)로"], ["keyring", "옛 키들을 모아 둔 파일"]]);

dive("③ 설정 파일을 되살렸는데 로드밸런서가 뜨지 않음",
  `트러블슈팅 010(12/3). 로드밸런서의 설정 파일(haproxy.cfg)을 지우고 재시작해 서비스를 멈춘 뒤, 매일 받아 두는 설정 백업(Restic)에서 그 파일만 되살렸다. 파일은 원본과 같았는데(sha256 일치) 바로 친 재시작이 실패했다. `
  + "원인: 설정이 없어 HAProxy가 1초도 안 돼 다섯 번 실패했고, systemd의 시작 횟수 제한(10초에 5번)에 걸려 10초 동안은 사람이 친 재시작도 거부됐다. 복원이 빨라서(약 2초) 그 10초 안에 재시작을 친 것이 원인이다. 손으로 천천히 고쳤다면 드러나지 않았을 문제다. "
  + `해결: 복구 절차에 'systemctl reset-failed'(실패 기록 지우기)를 넣고 한 번 더 시도한다. 재검증(대상마다 2회): 파손 → 정상화 로드밸런서 ${rngS(cfgLb)}초, DB 접속 설정 ${rngS(cfgDb)}초. 여기에는 스크립트가 일부러 넣은 운영자 지연(약 5.7초)이 들어 있고, 실제로 요청이 실패한 구간은 로드밸런서 ${rngS(outLb)}초, DB ${rngS(outDb)}초였다.`,
  [["현상", "되살렸는데 재시작 실패", "파일은 원본과 같음\n→ 서비스는 계속 멈춤", "ng"],
   ["원인", "systemd\n시작 횟수 제한", "10초에 5번 실패하면\n10초 동안 시작 거부", null],
   ["해결", "실패 기록 지우고\n재시도", "systemctl reset-failed\n복구 절차에 넣음", "ok"],
   ["재검증", `파손 → 정상 ${rngS(cfgLb)}초`, `실제 중단 ${rngS(outLb)}초\n(운영자 지연 약 5.7초 포함 · 2회)`, "ok"]],
  "빨리 고치는 자동화일수록 사람이 겪지 않던 제한에 걸린다",
  [["Restic", "파일을 암호화해 백업하는 도구"], ["systemd", "리눅스의 서비스 관리자"]]);

// ④ 주 서버 강제 종료
content("④ 주 서버를 강제로 끄면 30초 남짓 뒤 대기 서버가 넘겨받는다",
  `9단계(12/4, 실행 20261204-050827, 비동기, TTL 30). 초당 20건의 주문을 넣으면서 주 서버 VM의 전원을 강제로 껐다. 0초: 끔 → +4.2초: DB 입구가 응답 없는 옛 주 서버를 뺌 → +${f1(promoteAt)}초: 임대가 풀려 대기 서버가 승격 → +31.7초: DB 입구가 새 주 서버를 넣음 → +${f1(crashRes.write_outage_seconds)}초: 주문이 다시 성공(DB 입구 쪽 시각은 0.5초마다 본 기록, 보고서 그림 117). `
  + `응답받은 주문 ${crashRes.acked.toLocaleString()}건 중 잃은 것은 0건이다. 동기 복제에서 같은 실험은 ${f1(crash[1].write_outage_seconds)}초였다. 쓰기 중단의 대부분은 임대 기한(TTL 30초)을 기다린 시간이다. TTL을 10초로 줄이면 ${f1(ttl10)}초였지만, 패킷이 40% 빠지는 망에서 쓰기 중단이 줄지 않아 30초를 유지했다. `
  + "DB가 한 대뿐이던 초기편에서는 디스크를 잃으면 백업에서 되살리는 길밖에 없었다.");
{
  const x0 = M + 0.3, x1 = M + CW - 0.3, tmax = 36, sx = (t) => x0 + (x1 - x0) * t / tmax, y = Y0 + 1.0;
  box(x0, y + 0.2, x1 - x0, 0.06, THEME.colors.accent4);
  const ev = [[0, "끔", "ng"], [4.2, "옛 서버 뺌", null], [promoteAt, "승격", "ok"], [crashRes.write_outage_seconds, "다시 성공", "ok"]];
  ev.forEach(([t, lab, k], i) => {
    vline(sx(t), y - 0.05, y + 0.5, k === "ok" ? THEME.colors.accent2 : k === "ng" ? THEME.colors.accent1 : THEME.colors.dk2);
    const ly = i === 3 ? y + 0.52 : y - 0.75;
    txt(`${i === 0 ? "0" : "+" + f1(t)}초 ${lab}`, { x: sx(t) - 1.1, y: ly, w: 2.2, h: 0.3, fontSize: 13, bold: true, color: C.text1, align: i === 3 ? "right" : "center" });
  });
  const by = y + 0.95, bh = 0.7;
  seg(x0, x1, tmax, by, bh, 0, promoteAt, C.background2, THEME.colors.accent4, `임대가 풀리기를 기다림(TTL 30초) · ${f1(promoteAt)}초`);
  seg(x0, x1, tmax, by, bh, promoteAt, crashRes.write_outage_seconds, C.accent6, THEME.colors.accent2, `${f1(crashRes.write_outage_seconds - promoteAt)}초`);
  txt(`쓰기 중단 ${f1(crashRes.write_outage_seconds)}초 (첫 실패 → 다시 성공)`, { x: x0, y: by + bh + 0.1, w: x1 - x0, h: 0.32, fontSize: 14, bold: true, color: C.text1, align: "right" });
  const cy = by + bh + 0.6, cw = (CW - 0.6) / 3;
  chip(M, cy, cw, 0.9, `손실 0건`, "ok", { sub: `응답 ${crashRes.acked.toLocaleString()}건 중 · 동기도 0건`, pt: 17 });
  chip(M + cw + 0.3, cy, cw, 0.9, `TTL 10초면 ${f1(ttl10)}초`, null, { sub: "패킷 40%가 빠지는 망에선 68.7초\n(TTL 30은 64.5초 · 줄지 않음)", pt: 16 });
  chip(M + 2 * (cw + 0.3), cy, cw, 0.9, "결정: TTL 30초 유지", "ok", { sub: "흔들리는 망에선 줄여도 이득 없음", pt: 16 });
  terms([["강제 종료", "VM 전원을 바로 끊음(virsh destroy)"], ["쓰기 중단", "주문이 처음 실패한 때부터 다시 성공할 때까지"]]);
}

// ⑤ 복제 트레이드오프
content(`⑤ 비동기는 ${part.async.lost}건을 잃고, 동기는 더 오래 멈췄다`,
  `9단계(12/4, 각 1회). 주 서버를 대기 서버·etcd에서만 끊고(고립) DB 입구 쪽은 열어 둔 채 초당 20건을 넣었다. 비동기(실행 052428): 고립된 주 서버가 17.6초 동안 계속 주문에 답했고, 그 동안 응답한 352건 중 끝의 ${part.async.lost}건(+13.5~17.6초)이 대기 서버에 가지 못했다. 대기 서버가 승격하면서 사라졌다. 첫 실패부터 다시 성공까지 ${f1(part.async.write_outage_seconds)}초. `
  + `동기(실행 060535): 대기 서버의 확인을 못 받으니 0초부터 답하지 않았고 손실 ${part.sync.lost}건, 대신 쓰기 중단 ${f1(part.sync.write_outage_seconds)}초. `
  + `결정: 은행이라면 '접수됐다'고 답한 주문을 잃는 쪽이 더 나쁘다고 보고 운영을 동기 복제 + 강등 허용으로 바꿨다. 강등 허용은 대기 서버가 죽으면 잠시 멈춘 뒤 비동기로 내려 계속 쓰는 설정이다. 대가: 커밋 지연 ${f1(a0.p50_ms)} → ${f1(s0.p50_ms)}ms, 대기 서버가 죽으면 쓰기가 ${f1(repCrash)}초 멈췄다(실행 051806). 엄격 모드(내리지 않음)는 88.0초였다. 판단의 이유는 docs/decisions/09-replication.md.`);
{
  const x0 = M + 1.7, x1 = M + CW - 0.2, tmax = 36, sx = (t) => x0 + (x1 - x0) * t / tmax, bh = 0.62;
  const ya = Y0 + 0.3, ys = Y0 + 1.6;
  txt(`응답 352건 = 남음 269 + 사라짐 ${part.async.lost} · 고립 뒤 +13.5초까지의 응답은 대기 서버에 닿았음(이유는 확인 안 함)`, { x: x0, y: Y0 - 0.08, w: x1 - x0, h: 0.3, fontSize: 12, color: C.accent3 });
  txt("비동기", { x: M, y: ya, w: 1.6, h: bh, fontSize: 17, bold: true, color: C.accent1, valign: "middle" });
  txt("동기", { x: M, y: ys, w: 1.6, h: bh, fontSize: 17, bold: true, color: C.accent2, valign: "middle" });
  seg(x0, x1, tmax, ya, bh, 0, 13.5, C.background1, THEME.colors.dk2, "응답 269건 · 남음");
  seg(x0, x1, tmax, ya, bh, 13.5, 17.6, C.accent5, THEME.colors.accent1, `${part.async.lost}건 사라짐`);
  seg(x0, x1, tmax, ya, bh, 17.6, 34.0, C.background2, THEME.colors.accent4, `쓰기 중단 ${f1(part.async.write_outage_seconds)}초`);
  seg(x0, x1, tmax, ys, bh, 0, 34.7, C.background2, THEME.colors.accent4, null);
  txt(`쓰기 중단 ${f1(part.sync.write_outage_seconds)}초 · 손실 ${part.sync.lost}건 (0초부터 답하지 않음)`, { x: sx(0) + 0.1, y: ys, w: sx(17.9) - sx(0) - 0.2, h: bh, fontSize: 13, align: "center", valign: "middle", color: C.text1 });
  // 사건 시각(보고서 그림 120): 물러나기 시작 · 승격 · 다시 성공
  const tick = (t, y, lab, col) => { vline(sx(t), y - 0.05, y + bh + 0.05, col); txt(lab, { x: sx(t) - 0.8, y: y + bh + 0.06, w: 1.6, h: 0.26, fontSize: 12, color: C.text2, align: "center" }); };
  tick(0, ya, "고립 0초", THEME.colors.accent1); tick(17.6, ya, "물러남 17.6초", THEME.colors.dk2); tick(28.4, ya, "승격 28.4초", THEME.colors.accent2); tick(34.0, ya, "성공 34.0초", THEME.colors.accent2);
  tick(0, ys, "고립 0초", THEME.colors.accent1); tick(17.9, ys, "물러남 17.9초", THEME.colors.dk2); tick(30.9, ys, "승격 30.9초", THEME.colors.accent2); tick(34.7, ys, "성공 34.7초", THEME.colors.accent2);
  txt("장애(고립) = 0초 · 두 방식 모두 약 34초에 다시 성공 · 차이는 그 전에 답했다가 잃느냐, 처음부터 답하지 않느냐", { x: x0, y: ys + bh + 0.36, w: x1 - x0, h: 0.28, fontSize: 12, color: C.accent3 });
  const cy = Y0 + 3.0, cw = (CW - 0.6) / 3;
  chip(M, cy, cw, 1.15, "결정: 동기 + 강등 허용", "ok", { sub: "이유: '접수됨'이라 답한\n주문을 잃으면 안 됨", pt: 16 });
  chip(M + cw + 0.3, cy, cw, 1.15, `대가: 커밋 ${f1(a0.p50_ms)} → ${f1(s0.p50_ms)}ms`, "ng", { sub: "같은 호스트 · 왕복 0.3ms", pt: 16 });
  chip(M + 2 * (cw + 0.3), cy, cw, 1.15, `대가: 대기 서버가 죽으면\n쓰기 ${f1(repCrash)}초 멈춤`, "ng", { sub: "강등하기까지 · 엄격 모드면 88.0초", pt: 15 });
  terms([["고립", "주 서버가 살아 있지만 대기 서버 · etcd와 끊김"], ["강등 허용", "대기 서버가 없으면 비동기로 내려 계속 씀"], ["엄격 모드", "대기 서버가 돌아올 때까지 쓰기를 멈춤"]]);
}

// ⑥ 복제는 백업이 아니다
content("⑥ 복제는 실수까지 복제한다: 백업을 대신하지 못한다",
  `9단계(12/4, 실행 20261204-035646, 데이터 5GB·약 2,600만 행, 1회). 주문을 넣는 중에 주문 전체를 지웠다. DELETE가 끝나고 2초 뒤 대기 서버의 주문도 약 2,600만 건에서 322건이 됐다. 복제는 지운 것도 그대로 따라 적는다. `
  + `그래서 백업으로 되살렸다. Patroni용 시점 복구 절차가 대기 서버부터 멈추고, 삭제 직전 시각까지 재생해 넘겨받은 뒤 대기 서버를 다시 복제시킨다. 삭제 전에 '접수됨' 응답을 받은 ${del9.acked_before_boundary}건은 하나도 잃지 않았다. `
  + `대가: 삭제 직전으로 되돌리므로 삭제 뒤에 응답한 849건(응답 1,002 − 삭제 전 153으로 계산) 중 ${del9.acked_missing_total}건(설계상 버림 ${del9.acked_after_boundary_discarded_by_design} + 복구 시작 뒤 ${del9.acked_missing_after_recover_start}, 24건의 원인은 확인하지 않음)이 함께 사라졌다. `
  + `서비스 중단(첫 실패 → 다시 성공)은 ${f1(del9.service_outage_seconds)}초, 삭제부터 다시 성공까지(RTO)는 ${f1(del9.measured_rto_seconds)}초였다. 복구를 시작하기까지 사람이 판단하는 시간은 들어 있지 않다.`);
{
  const x0 = M + 0.2, x1 = M + CW - 0.2, tmax = 130, sx = (t) => x0 + (x1 - x0) * t / tmax, y = Y0 + 0.75, bh = 0.7;
  const ev = [[0, "삭제", THEME.colors.accent1], [2, "", THEME.colors.accent1], [73.1, "복구 시작", THEME.colors.dk2], [77.9, "", THEME.colors.dk2], [110.5, "다시 성공", THEME.colors.accent2]];
  seg(x0, x1, tmax, y, bh, 0, 73.1, C.accent5, THEME.colors.accent1, `지운 DB로 계속 주문을 받음 → ${del9.acked_after_boundary_discarded_by_design}건 버림(삭제 직전으로 되돌린 대가)`);
  seg(x0, x1, tmax, y, bh, 73.1, 77.9, C.accent5, THEME.colors.accent1, `${del9.acked_missing_after_recover_start}`);
  seg(x0, x1, tmax, y, bh, 77.9, 110.5, C.background2, THEME.colors.accent4, `서비스 중단 ${f1(del9.service_outage_seconds)}초`);
  seg(x0, x1, tmax, y, bh, 110.5, 130, C.accent6, THEME.colors.accent2, "460건 남음");
  ev.forEach(([t, lab, col]) => { vline(sx(t), y - 0.12, y + bh + 0.08, col); if (lab) txt(`${lab} ${t === 0 ? "0" : "+" + f1(t)}초`, { x: sx(t) - (t === 0 ? 0 : t > 100 ? 1.9 : 0.95), y: y - 0.45, w: 1.9, h: 0.28, fontSize: 12, bold: true, color: C.text1, align: t === 0 ? "left" : t > 100 ? "right" : "center" }); });
  txt(`+2초: 대기 서버 주문 테이블도 322행만(삭제도 복제됨) · 0~73.1초 = 복구 시작 전 · 복구 시작 뒤 ${del9.acked_missing_after_recover_start}건 사라짐(원인 확인 안 함)`, { x: x0, y: y + bh + 0.12, w: x1 - x0, h: 0.28, fontSize: 12, color: C.accent1 });
  txt(`RTO ${f1(del9.measured_rto_seconds)}초 = 삭제 → 다시 성공 (사람의 판단 시간 제외 · 목표값 없음)`, { x: x0, y: y + bh + 0.42, w: x1 - x0, h: 0.28, fontSize: 12, color: C.accent3 });
  const y2 = y + bh + 0.95, cw = (CW - 0.6) / 3;
  chip(M, y2, cw, 1.15, `삭제 전 응답 ${del9.acked_before_boundary}건`, "ok", { sub: "손실 0건 · 지키려던 것", pt: 17 });
  chip(M + cw + 0.3, y2, cw, 1.15, `삭제 뒤 응답 849건 중 ${del9.acked_missing_total}건 사라짐`, "ng", { sub: `버림 ${del9.acked_after_boundary_discarded_by_design} + 복구 시작 뒤 ${del9.acked_missing_after_recover_start}`, pt: 15 });
  chip(M + 2 * (cw + 0.3), y2, cw, 1.15, "남음 460건", null, { sub: "849 − 389로 계산", pt: 17 });
  terms([["RTO", "장애부터 다시 쓸 수 있을 때까지의 시간"], ["시점 복구", "원하는 시각까지만 재생"]]);
}

// ⑦ 되붙기
content("⑦ 전환 뒤 옛 주 서버가 다시 대기 서버로 돌아오지 못함",
  `트러블슈팅 018(12/4, 실행 20261204-043524). 전환이 끝나면 새 주 서버 혼자 남는다. 옛 주 서버가 새 주 서버의 대기 서버로 돌아와야(되붙기) 다음 장애를 막을 대기 서버가 생긴다. 첫 실험에서 옛 주 서버를 다시 켰는데 10분 넘게 되붙지 못했고, 사람이 개입할 때까지 ${f1(rejoin1st)}초(약 ${Math.round(rejoin1st / 60)}분, 장애를 푼 시각 → 다시 복제)가 걸렸다. 이 값에는 사람의 개입이 들어 있다. `
  + "원인: 옛 주 서버는 두 갈래가 갈라지기 전으로 되감은(pg_rewind) 뒤 그 지점부터의 WAL을 새 주 서버에 요청했는데, 새 주 서버는 그 WAL을 이미 지웠다. 그 WAL은 백업 저장소에는 있었지만 대기 서버에는 저장소에서 받는 길(restore_command)이 없었다. "
  + `해결: 대기 서버도 저장소에서 WAL을 받게 했다(래퍼의 standby 모드). 재검증: 그 뒤 전환이 일어난 7회에서 옛 주 서버가 장애를 푼 뒤 ${f1(Math.min(...rejoinOld))}~${f1(Math.max(...rejoinOld))}초에 스스로 되붙었다.`);
{
  const w = 3.6, g = 0.66, y = Y0 + 0.15, h = 1.25;
  [["평소", "주 서버 + 대기 서버", null], ["전환 직후", "새 주 서버 혼자\n→ 다음 장애에 무방비", "ng"], ["되붙은 뒤", "옛 주 서버가 대기 서버로", "ok"]].forEach(([a, b, k], i) => {
    chip(M + i * (w + g), y, w, h, a, k, { sub: b, pt: 17, subPt: 13 });
    if (i < 2) arrow(M + i * (w + g) + w, y + h / 2, M + (i + 1) * (w + g), y + h / 2);
  });
  const y2 = y + h + 0.45, cw = (CW - 0.9) / 4;
  [["고치기 전", `${f1(rejoin1st)}초(약 ${Math.round(rejoin1st / 60)}분)`, "장애를 푼 뒤 → 다시 복제\n사람이 개입해서야", "ng"], ["원인", "필요한 WAL이\n새 주 서버에서 지워짐", "저장소에는 있었음", null],
   ["해결", "대기 서버도\n저장소에서 WAL 받음", "restore_command", "ok"], ["고친 뒤", `${f1(Math.min(...rejoinOld))}~${f1(Math.max(...rejoinOld))}초`, "전환 7회 · 스스로", "ok"]].forEach(([hd, a, b, k], i) => {
    const x = M + i * (cw + 0.3);
    txt(hd, { x, y: y2, w: cw, h: 0.32, fontSize: 15, bold: true, color: k === "ng" ? C.accent1 : k === "ok" ? C.accent2 : C.accent3 });
    chip(x, y2 + 0.38, cw, 1.45, a, k, { sub: b, pt: 16, subPt: 13 });
    if (i < 3) arrow(x + cw, y2 + 0.38 + 0.72, x + cw + 0.3, y2 + 0.38 + 0.72);
  });
  terms([["되붙기", "옛 주 서버가 새 주 서버의 대기 서버로 돌아옴"], ["pg_rewind", "갈라지기 전 지점으로 되감는 도구"]]);
}
}

// ══ 키는 어디에 있나 (P4 9회차 1순위). 근거: ansible/group_vars/all/main.yml(walg_encryption_key, walg_keyring_files, restic_password, restic_excludes),
// roles/walg/tasks/main.yml(/etc/wal-g/env · keyring root:postgres 0640), roles/restic(/etc/restic/env 0600), restore-verify.yml(restore 계정 + 키), auditd 50-ti.rules.j2 ══
content("키는 어디에 있나: 원본은 호스트 한 곳, 서버에는 필요한 것만",
  "백업은 저장소로 보내기 전에 각 서버에서 암호화한다. 그래서 저장소(Ceph)에는 암호문만 있고 키는 없다(전송은 HTTP라 TLS는 없다). 키의 원본은 호스트의 ansible/.secrets/ 한 곳에 평문 파일로 있다(폴더 700, 파일 600, git 제외, 디스크 암호화나 비밀 관리 도구는 쓰지 않음). Ansible이 SSH로 접속해 서버마다 필요한 키만 놓는다. "
  + (DECK === "late"
     ? "① DB 서버 2대에는 /etc/wal-g/env(현재 WAL-G 키와 DB 백업용 walg 계정, root:postgres 0640)와 /etc/wal-g/keyring(12/3 키 교체 전의 옛 키 V1)이 있다. 교체 뒤 복구에 옛 키가 필요해서 남겼다(트러블슈팅 013). 그래서 DB 서버가 뚫리면 옛 키와 새 키를 함께 잃는다. 키 교체는 옛 키로 잠긴 백업이 저장소에서 지워질 때까지 유출 대비 효과가 없다. "
     : "① DB 서버에는 /etc/wal-g/env(WAL-G 키와 DB 백업용 walg 계정, root:postgres 0640)가 있다. 12/3에 키를 바꾼 뒤로는 옛 키 목록(/etc/wal-g/keyring)도 생겼다(후기편 ②). ")
  + "② 모든 VM에는 /etc/restic/env(설정 파일 백업의 Restic 암호와 restic 계정, root 0600)가 있다. 이 암호와 계정은 모든 VM이 함께 쓴다. 웹 서버 한 대만 뚫려도 다른 VM의 설정 백업을 읽을 수 있고, 각 VM이 오래된 스냅숏을 지우므로 이 계정에는 지우기 권한도 있다. 그래서 비밀 파일(/etc/wal-g, /etc/restic, 앱 env, shadow, SSH 호스트 키)은 설정 백업에서 뺀다. "
  + "③ 매일의 복구 검증 VM은 외부 통신이 막힌 격리망에 있다. 저장소로 가는 길은 호스트가 연 SSH 역방향 터널(ssh -R)로 S3 게이트웨이 한 곳에만, 검증하는 동안만 이어진다. 이 VM은 읽기만 되는 restore 계정(버킷 정책으로 Get · List만)과 키를 받고, 검증이 끝나면 VM째 지운다. 반면 운영 쪽 walg · restic 계정은 쓰고 지울 수 있다. 이것이 재해 복구 장 R9의 원인이다. "
  + "감사 로그는 사람이 로그인한 세션에서 /etc/wal-g나 /etc/restic을 읽을 때만 남긴다(auid >= 1000). 뚫린 서비스 프로세스가 읽는 것은 남지 않는다. DB 서버의 root와 postgres 그룹은 키를 읽을 수 있다.");
{
  const L = DECK === "late";
  const lx = M, lw = 3.2;
  zone(lx, Y0, lw, 3.25, "호스트의 원본 · 평문 600 · git 제외");
  const src = L ? [["WAL-G 키 V2 · V1", "현재 키 · 옛 키"], ["Restic 암호", "설정 파일 백업 암호화"], ["S3 계정 키", "walg · restic · restore 따로"]]
                : [["WAL-G 키", "DB 백업 암호화"], ["Restic 암호", "설정 파일 백업 암호화"], ["S3 계정 키", "walg · restic · restore 따로"]];
  src.forEach(([a, b], i) => chip(lx + 0.15, Y0 + 0.4 + i * 0.92, lw - 0.3, 0.7, a, null, { sub: b, pt: 14, subPt: 12 }));
  const mx = M + 3.9, mw = 4.5;
  zone(mx, Y0, mw, 1.5, L ? "DB 서버 2대" : "DB 서버");
  chip(mx + 0.15, Y0 + 0.3, mw - 0.3, 0.55, "/etc/wal-g/env", null, { sub: "현재 키 + walg 계정(쓰기 · 지우기)", pt: 13, subPt: 12 });
  if (L) chip(mx + 0.15, Y0 + 0.9, mw - 0.3, 0.55, "/etc/wal-g/keyring", "ng", { sub: "옛 키 V1도 그대로 남음", pt: 13, subPt: 12 });
  else txt("12/3 키 교체 뒤 옛 키 목록이 생김(후기편 ②)", { x: mx + 0.15, y: Y0 + 0.9, w: mw - 0.3, h: 0.4, fontSize: 12, color: C.accent3, valign: "middle" });
  zone(mx, Y0 + 1.58, mw, 0.88, "모든 VM");
  chip(mx + 0.15, Y0 + 1.87, mw - 0.3, 0.55, "/etc/restic/env", "ng", { sub: "Restic 암호 + restic 계정 · 모든 VM 공용", pt: 13, subPt: 12 });
  zone(mx, Y0 + 2.54, mw, 0.88, "격리망 · 복구 검증 VM(검증 때만)", { dash: true });
  chip(mx + 0.15, Y0 + 2.83, mw - 0.3, 0.55, L ? "현재 · 옛 키 + restore 계정" : "키 + restore 계정", "ok", { sub: "읽기만 · 끝나면 VM째 삭제", pt: 13, subPt: 12, dash: true });
  // 키별 화살표: ① WAL-G 키 → DB, ② Restic 암호 → 모든 VM, ③ restore 계정 + 키 → 복구 검증 VM
  arrow(lx + lw - 0.15, Y0 + 0.75, mx, Y0 + 0.75, "①", {});
  arrow(lx + lw - 0.15, Y0 + 1.67, mx, Y0 + 2.12, null);
  txt("②", { x: lx + lw + 0.05, y: Y0 + 1.6, w: 0.4, h: 0.26, fontSize: 12, color: C.accent3 });
  arrow(lx + lw - 0.15, Y0 + 2.6, mx, Y0 + 3.08, null);
  txt("③", { x: lx + lw + 0.05, y: Y0 + 2.55, w: 0.4, h: 0.26, fontSize: 12, color: C.accent3 });
  const rx = M + 9.0, rw = CW - 9.0;
  txt("암호화한 뒤 올림 · HTTP", { x: rx, y: Y0 + 0.05, w: rw, h: 0.28, fontSize: 12, color: C.accent3, align: "center" });
  cyl(rx, Y0 + 0.5, rw, 1.1, "백업 저장소(Ceph)", "암호문만 · 키 없음");
  arrow(mx + mw, Y0 + 0.6, rx, Y0 + 0.9);
  arrow(mx + mw, Y0 + 2.1, rx, Y0 + 1.4);
  chip(rx, Y0 + 2.0, rw, 0.85, "호스트 SSH 터널", null, { sub: "검증 동안 게이트웨이 한 곳만", pt: 14, subPt: 12 });
  arrow(rx + rw / 2, Y0 + 1.6, rx + rw / 2, Y0 + 2.0);
  arrow(rx, Y0 + 2.6, mx + mw, Y0 + 3.08);
  txt("암호문만 받음", { x: rx, y: Y0 + 2.95, w: rw, h: 0.26, fontSize: 12, color: C.accent3, align: "center" });
  const by = Y0 + 3.52, bw = (CW - 0.6) / 3, bh = 0.8;
  chip(M, by, bw, bh, "지키는 장치", "ok", { sub: "사람이 키 파일을 읽으면 감사 기록\n설정 백업에서 비밀 파일 제외", pt: 14, subPt: 12 });
  chip(M + bw + 0.3, by, bw, bh, L ? "남는 키 · 공용 키" : "공용 키 · 감사의 빈틈", "ng", { sub: L ? "옛 키 V1이 DB 서버에 남음\nRestic 암호 · 계정은 모든 VM 공용" : "Restic 암호 · 계정은 모든 VM 공용\n서비스 프로세스가 읽으면 안 남음", pt: 14, subPt: 12 });
  chip(M + 2 * (bw + 0.3), by, bw, bh, "원본 한 곳 · 지우기 권한", "ng", { sub: "호스트를 잃으면 키도 잃음(R7 · R8)\nwalg · restic 계정은 지울 수 있음(R9)", pt: 14, subPt: 12 });
  terms([["암호화 키", "백업 내용을 잠그고 푸는 열쇠"], ["S3 계정 키", "저장소에 들어가는 열쇠(암호화 키와 다름)"], ["SSH 터널", "SSH 연결 안으로 다른 연결을 통과시키는 길"]]);
}

// ══ 재해 복구: 망가지는 범위별로 (공고: "보안·감사·재해복구 요구사항 이해", 우대 "복구 검증이나 DR 훈련") ══
// 범위 기호는 R1~R9(문제 장 번호 ①~⑦과 겹치지 않게). 값의 출처: R1 보고서 5.3절, R2 chaos/*-disk-loss(10초 주기 6회),
// R3 초기편 chaos/20261202-021248-accidental-delete · 후기편 20261204-035646, R4 보고서 그림 97(osd-failure 12/2), R5 replication 050827 · 051148.
const del2 = readJson("chaos/20261202-021248-accidental-delete/result.json");
if (del2.acked_before_boundary !== 380 || del2.lost_acked_orders !== 0) throw new Error("12/2 삭제 실험 값이 예상과 다르다");
content("재해 복구: 어디까지 망가지면 무엇이 남고, 무엇을 해 봤나",
  "토스뱅크 공고는 업무로 '금융 서비스에 필요한 보안·감사·재해복구 요구사항을 이해'를, 우대로 '데이터 보호 체계를 운영하며 복구 검증이나 DR 훈련을 수행해본 분'을 든다. 이 장은 그 질문에 범위별로 답한다(보고서 그림 54·55를 범위 R1~R9로 다시 정리). "
  + "R1~R5는 백업 저장소가 다른 VM에 있고 Ceph 안에서 디스크 3개에 3벌로 복제되므로 백업이 남는다. 그래서 실제로 망가뜨려 되살리기까지 쟀다. 숫자는 조건이 달라 서로 줄 세우면 안 된다. "
  + `R2의 RTO 12.2~13.6초는 데이터 수천 건에서, 스크립트가 장애 직후 바로 복구를 시작해 잰 값이다(사람이 알아채는 시간 제외). 데이터가 크면 길어진다. 5GB 전체 삭제 복구는 삭제부터 다시 성공까지 ${f1(del9.measured_rto_seconds)}초였다. `
  + (DECK === "early" ? `R3은 12/2에 삭제 직전 시각으로 되돌려 그 전에 응답한 ${del2.acked_before_boundary}건을 하나도 잃지 않았다. R5(DB 서버 전체)는 이 편에서는 원인 알림이 오는 것까지만 확인했고, 자동으로 넘겨받는 것은 12/4에 확인했다(후기편). `
                      : `R5(DB 서버 전체)는 대기 서버가 사람 없이 넘겨받아 손실 없이 쓰기가 다시 됐다(비동기 ${f1(crash[0].write_outage_seconds)}초, 동기 ${f1(crash[1].write_outage_seconds)}초, 각 1회). 백업 복구와 달리 사람이 알아채는 시간이 필요 없다. `)
  + "R4는 저장 디스크 하나를 강제로 내렸다. 사본 2개로 백업과 복구 검증이 계속 통과했고, 147.3초 뒤 스크립트가 디스크를 되살리자 12.3초 뒤 정상(HEALTH_OK)이 됐다. 디스크 3개는 한 VM 안에 있다. "
  + "R6 백업 VM 전체와 R7 호스트를 잃으면 백업도 함께 사라진다. R6은 운영 DB가 살아 있으므로 백업 VM을 다시 만들고 새 전체 백업을 받으면 되지만, 그 전의 시점으로는 돌아갈 수 없다(해 보지 않음). R8 암호화 키를 잃으면 백업이 있어도 풀 수 없고, 키 사본을 다른 곳에 두는 절차가 없다(틀린 키로 복구가 실패하는 것만 확인). R9 백업 계정이 있는 서버(DB 백업은 DB 서버, 설정 백업은 모든 VM)가 뚫리거나 실수로 백업을 지우는 경우, 객체 잠금을 켜지 않았고 운영 계정에 지우기 권한이 있어 막지 못한다(키 장 참고). RPO · RTO 목표값을 업무 기준으로 정하지 않았고, 설계상 목표는 'RPO ≤ WAL 보관 주기 10초' 하나다.");
{
  const cols = [[M, 2.3, "범위"], [M + 2.35, 1.4, "백업"], [M + 3.8, 2.55, "되살리는 길"], [M + 6.4, 3.45, "결과"], [M + 9.9, CW - 9.9, "조건"]];
  cols.forEach(([x, w, h]) => txt(h, { x: x + 0.05, y: Y0 - 0.08, w, h: 0.28, fontSize: 13, bold: true, color: C.accent3 }));
  const L = DECK === "late";
  const rows = [
    ["R1 DB 프로세스", "남음", "다시 시작", "57초에 복귀", "손으로 · 보고서 5.3절", "ok"],
    ["R2 데이터 디스크", "남음", "전체 백업 + WAL → 최신", `RPO ${rpoRange}초 · RTO 12.2~13.6초`, "수천 건 · 6회", "ok"],
    ["R3 실수로 전체 삭제", "남음", "시점 복구 → 삭제 직전", L ? `삭제 전 ${del9.acked_before_boundary}건 손실 0` : `삭제 전 ${del2.acked_before_boundary}건 손실 0`, L ? "5GB · 대가 389건(⑥)" : "12/2 · 수천 건", "ok"],
    ["R4 저장 디스크 1개", "남음(사본 2)", "디스크를 되살리면 다시 맞춤", "그동안 백업 · 검증 통과", "한 VM 안 디스크 3개", "ok"],
    ["R5 DB VM 전체", "남음", L ? "대기 서버가 자동 승격" : "알림까지만 확인", L ? `손실 0 · ${f1(crash[0].write_outage_seconds)} / ${f1(crash[1].write_outage_seconds)}초` : "원인 알림만 확인", L ? "자동 · 각 1회" : "자동 승격은 후기편", L ? "ok" : "grey"],
    ["R6 백업 VM 전체", "잃음", "다시 만들고 새 전체 백업", "안 해 봄", "이전 시점은 잃음", "ng"],
    ["R7 호스트(사이트)", "잃음", "없음", "안 해 봄", "떨어진 사본 없음", "ng"],
    ["R8 암호화 키 분실", "있어도 못 씀", "없음", "틀린 키 실패만 확인", "키 사본 절차 없음", "ng"],
    ["R9 백업이 지워짐", "지울 수 있음", "없음", "안 해 봄", "잠금 꺼짐 · 계정 공용", "ng"],
  ];
  const rh = 0.4, rg = 0.06, y0 = Y0 + 0.25;
  rows.forEach(([a, b, c, d, e, k], i) => {
    const y = y0 + i * (rh + rg);
    node(cols[0][0], y, cols[0][1], rh, a, null, { titlePt: 13, align: "left" });
    chip(cols[1][0], y, cols[1][1], rh, b, b.startsWith("남음") ? null : "ng", { pt: 12 });
    node(cols[2][0], y, cols[2][1], rh, c, null, { titlePt: 12 });
    if (k === "grey") node(cols[3][0], y, cols[3][1], rh, d, null, { titlePt: 12, fill: C.background2 });
    else chip(cols[3][0], y, cols[3][1], rh, d, k, { pt: 12 });
    txt(e, { x: cols[4][0] + 0.05, y, w: cols[4][1] - 0.05, h: rh, fontSize: 12, color: C.text2, valign: "middle" });
  });
  terms([["결과 색", "청록 = 망가뜨려 되살려 봄 · 주황 = 빈칸" + (L ? "" : " · 회색 = 후기편에서 해 봄")], ["R1~R5", "서버 · 데이터 단위"], ["R6~R9", "사이트 · 보안 사고 = 빈칸"], ["RTO", "사람이 알아채는 시간 제외"], ["목표값", "'RPO ≤ 10초' 하나"]]);
}

// ══ 핵심 성과(요약) ══
content("핵심 성과: 무엇을 무엇과 비교했나",
  DECK === "early"
  ? `복구 검증: 최신 백업을 격리 VM에 되살려 6개 항목을 비교, 정상 실행 ${V.restoreN}회 모두 통과(12/3 00:09까지, 5.5절). RPO: 데이터 디스크를 지운 장애에서 10초 주기로 6회 쟀을 때 ${rpoRange}초. 목표는 보관 주기 10초 이내이고, 고치기 전(①) 같은 실험은 ${f1(dlBefore10.measured_rpo_seconds)}초어치를 잃었다. `
    + `알림: 시나리오 6개의 발생 통지 합계 ${V.notify[0]} → ${V.notify[1]}건, 원인 알림 누락 0(③). DB 서버가 꺼질 때 원인 알림은 고치기 전 오지 않았고 고친 뒤 ${V.dbDownAlert}초에 도착(②). `
    + `패치: 한 대씩 비우고 실제 보안 패치 ${patchRolling.requests_total.toLocaleString()}건 중 실패 ${patchRolling.requests_failed}건, 비우지 않은 재현은 ${patchNaive.requests_total}건 중 ${patchNaive.requests_failed}건(⑤). 드리프트: 6건 중 ${V.drift[0]}건, 놓친 1건은 동작 확인이 잡음. 빈 상태에서 make up으로 전체를 다시 만드는 데 약 10분(12/2, 1회). 모든 수치는 실습 규모에서 적은 횟수로 잰 값이다.`
  : `①~③은 12/3(DB 한 대), ④~⑦은 12/4(DB 두 대)에 쟀다. 반쪽 승격: 고치기 전에는 끊은 실행에서 반쪽 데이터로 승격했고, 고친 뒤 자동 3회 0회. 키 교체 뒤 복원: 고치기 전에는 복구가 시작되지 않았고, 고친 뒤 ${f1(keyR1.restore_seconds)}초에 기준과 같은 ${keyR1.restored.total_rows.toLocaleString()}건. `
    + `설정 파일: 파손 → 정상 로드밸런서 ${rngS(cfgLb)}초(운영자 지연 약 5.7초 포함, 실제 중단 ${rngS(outLb)}초). 자동 전환: 손실 0, 쓰기 중단 ${crashRange}초(대부분 TTL 30초 대기). `
    + `복제 방식: 고립에서 비동기는 응답 352건 중 ${part.async.lost}건을 잃고 ${f1(part.async.write_outage_seconds)}초, 동기는 0건에 ${f1(part.sync.write_outage_seconds)}초. 전체 삭제: 삭제 전 응답 ${del9.acked_before_boundary}건 손실 0, 삭제 뒤 응답 849건 중 ${del9.acked_missing_total}건 사라짐, RTO ${f1(del9.measured_rto_seconds)}초. 되붙기: ${f1(rejoin1st)}초(사람 개입) → ${f1(Math.min(...rejoinOld))}~${f1(Math.max(...rejoinOld))}초.`);
{
  const g = 0.3, w = (CW - g * 2) / 3, h = (5.85 - Y0 - g) / 2;
  const t = DECK === "early" ? [
    ["격리 복구 검증", `${V.restoreN} / ${V.restoreN} 통과`, "6개 항목 · 매일 실제로 되살림 · 5장", "ok"],
    ["잃는 데이터(RPO)", `${rpoRange}초`, `목표 10초 이내 · 고치기 전 ${f1(dlBefore10.measured_rpo_seconds)}초 · ①`, "ok"],
    ["원인 알림(DB 서버 꺼짐)", `안 옴 → ${V.dbDownAlert}초`, "고치기 전 → 고친 뒤 · ②", "ok"],
    ["알림 통지", `${V.notify[0]} → ${V.notify[1]}건`, "시나리오 6개 합계 · 원인 누락 0 · ③", "ok"],
    ["무중단 보안 패치", `0 / ${patchRolling.requests_total.toLocaleString()} 실패`, `비우지 않으면 ${patchNaive.requests_failed} / ${patchNaive.requests_total} · ⑤`, "ok"],
    ["드리프트 점검", `${V.drift[0]} / ${V.drift[1]} 탐지`, "놓친 1건은 동작 확인이 잡음", null],
  ] : [
    ["복원 중 저장소 단절", "반쪽 승격 0회", "고치기 전: 발생 → 고친 뒤 자동 3회 · ①", "ok"],
    ["키 교체 뒤 복원", `${f1(keyR1.restore_seconds)}초 · 일치`, `고치기 전: 시작 못 함 · ${keyR1.restored.total_rows.toLocaleString()}건 · ②`, "ok"],
    ["주 서버 강제 종료", "손실 0", `쓰기 재개 비동기 ${f1(crash[0].write_outage_seconds)} · 동기 ${f1(crash[1].write_outage_seconds)}초 · 대부분 TTL · ④`, null],
    ["주 서버 고립: 비동기 대 동기", `손실 ${part.async.lost} 대 ${part.sync.lost}건`, `응답 352건 중 · 대가: 중단 ${f1(part.async.write_outage_seconds)} 대 ${f1(part.sync.write_outage_seconds)}초 · ⑤`, null],
    ["전체 삭제 → 시점 복구", "손실 0건", `삭제 전 응답 ${del9.acked_before_boundary}건 · 대가: 삭제 뒤 849건 중 ${del9.acked_missing_total}건 사라짐 · ⑥`, null],
    ["옛 주 서버 되붙기", `${f1(Math.min(...rejoinOld))}~${f1(Math.max(...rejoinOld))}초`, `고치기 전 ${f1(rejoin1st)}초(사람 개입) · ⑦`, "ok"],
  ];
  t.forEach(([a, b, c, k], i) => stat(M + (i % 3) * (w + g), Y0 + Math.floor(i / 3) * (h + g), w, h, a, b, c, k));
  txt(DECK === "early" ? "값은 실습 규모(초당 5~20건)에서 조건마다 1~6회 잰 것 · 청록 = 고친 뒤 결과, 회색 = 측정 · 비교 · 동그라미 숫자 = 해당 장"
    : "값은 초당 20건, 조건마다 대부분 1회 · 청록 = 고친 뒤 결과, 회색 = 측정 · 비교(→ 는 고치기 전 → 뒤, '대'는 방식 비교) · 동그라미 숫자 = 해당 장", { x: M, y: 6.1, w: CW, h: 0.3, fontSize: 12, color: C.accent3 });
}

// ══ 한계와 원본 ══
content("한계와 원본 자료",
  DECK === "early"
  ? "한계: 물리 호스트가 한 대라 호스트가 죽으면 서비스·백업·관측이 함께 죽는다. 백업 사본은 같은 호스트 안의 Ceph 한 곳뿐이라, 건물·지역 단위 사고에 대비해 떨어진 곳에 사본을 두는 재해 복구 훈련이 아니다. 지울 수 없는 보관(객체 잠금)을 켜지 않아, DB 서버가 뚫리면 그 서버의 백업 계정으로 백업을 지울 수 있다(오래된 백업 정리에 삭제 권한이 필요하다). 백업은 보내기 전에 암호화하므로 내용은 보호되지만, 저장소와의 통신은 TLS 없이 HTTP다. "
    + "실서비스가 아니고 부하는 초당 5~20건, 실험은 조건마다 1~6회라 몇 번의 값이다. 알림은 파일에만 남고 사람에게 가지 않으며, 사람이 장애를 알아채는 시간은 재지 않았다. 드리프트 점검은 코드가 관리하는 것만 본다. 이 편의 구조는 12/4에 DB 두 대로 바뀌었다(후기편). "
    + `원본: ${REPO_URL} 의 README.md에서 시작한다. 이야기로 읽는 정리(docs/story/), 보고서 docs/paper.md, 상세 발표 자료 ${detailN}장, 단계 문서, 트러블슈팅 기록 18건, 모든 측정 원자료(docs/reports/), 재현 순서(USAGE.md).`
  : "한계: 물리 호스트가 한 대라 호스트가 죽으면 서비스·백업·관측이 함께 죽는다. 복제 실험은 조건마다 대부분 1회, 부하 초당 20건, 데이터 5GB(20GB는 호스트 디스크가 모자라 재지 않았다)다. 원격지는 netem 지연으로 흉내만 냈다. "
    + "워치독(멈춘 서버를 강제로 재부팅하는 장치)이 없어, Patroni만 멈춘 실험에서는 쓰기 가능한 DB가 잠시 두 대가 됐다(DB 입구가 옛 주 서버를 +3.2초에 빼서 손실은 없었다). etcd와 Patroni의 관리 API(REST)는 인증·암호화가 없어 같은 망에 들어온 누구나 주 서버 기록을 건드릴 수 있다. 방화벽으로만 막았다. "
    + "DB 5432는 SCRAM 비밀번호 인증이고, 복제 연결은 TLSv1.3을 확인했지만 앱 연결의 TLS는 확인하지 않았다. 정책을 동기로 바꾼 뒤 다시 한 것은 고립 실험뿐이다. Patroni 구성을 빈 상태에서 다시 만들어 본 적은 없다. 문서와 발표 자료는 학부생 페르소나(AI 에이전트) 검토를 8회 거쳤다(docs/review/rounds/). "
    + `원본: ${REPO_URL} 의 README.md에서 시작한다. 이야기로 읽는 정리(docs/story/), 보고서 docs/paper.md, 상세 발표 자료 ${detailN}장, 9단계 결정 기록(docs/decisions/09-replication.md), 트러블슈팅 기록, 측정 원자료(docs/reports/).`);
{
  const cw = (CW - 0.6) / 2;
  txt("한계 → 그래서 생길 수 있는 일", { x: M, y: Y0, w: cw, h: 0.45, fontSize: 20, bold: true, color: C.accent1 });
  const lim = DECK === "early"
    ? [["호스트 1대", "호스트가 죽으면 서비스 · 백업 · 관측이 함께 멈춤"], ["사이트 단위 DR 빈칸", "백업 사본이 같은 호스트 한 곳 → 호스트를 잃으면 백업도 잃음"],
       ["지울 수 없는 백업 없음", "DB 서버가 뚫리면 그 계정으로 백업을 지울 수 있음"], ["S3 통신 HTTP", "백업 내용은 암호화 · 같은 망에서 통신 정보는 엿볼 수 있음"],
       ["실습 규모 · 조건마다 1~6회", "값이 우연에 따라 달라질 수 있음 · 분포는 모름"], ["알림은 파일로만", "실제로는 사람이 알아채는 시간이 더해짐(재지 않음)"]]
    : [["워치독 없음", "Patroni가 멈추면 쓰기 받는 DB 둘 → 데이터 갈라짐 위험"], ["etcd · Patroni 관리 API 무인증", "방화벽이 허용한 서버가 뚫리면 주 서버 기록 조작 가능"],
       ["앱 → DB 연결 TLS 확인 안 함", "평문이면 같은 망에서 주문 내용을 엿볼 수 있음"], ["지울 수 없는 백업 없음 · S3 HTTP", "DB 서버가 뚫리면 백업 삭제 가능 · 통신 정보 노출"],
       ["Patroni 구성 빈 상태 재현 안 함", "처음부터 다시 만들 때 막힐 수 있음"], ["사이트 단위 DR 빈칸", "백업 VM · 호스트를 잃으면 백업도 잃음(재해 복구 장 R6 · R7)"]];
  const rh = DECK === "early" ? 0.66 : 0.56, rs = DECK === "early" ? 0.76 : 0.64;
  lim.forEach(([a, b], i) => chip(M, Y0 + 0.55 + i * rs, cw, rh, a, "ng", { sub: b, pt: 14, subPt: 12 }));
  const x = M + cw + 0.6;
  txt("원본 자료", { x, y: Y0, w: cw, h: 0.45, fontSize: 20, bold: true, color: C.accent2 });
  const src = [["GitHub", REPO_URL.replace("https://", "")], ["이야기로 읽기 · 보고서", "docs/story/ · docs/paper.md"], [`상세 발표 자료 ${detailN}장`, "deliverables/infra-failure-drill-slides.pptx"],
   ["측정 원자료 · 재현 순서", "docs/reports/ · USAGE.md"],
   DECK === "early" ? ["후기편 (8·9단계)", "deliverables/infra-failure-drill-portfolio-late.pptx"] : ["초기편 (1~7단계)", "deliverables/infra-failure-drill-portfolio-early.pptx"]];
  if (DECK === "early") src.push(["트러블슈팅 기록 18건", "docs/troubleshooting/"]);
  src.forEach(([a, b], i) => chip(x, Y0 + 0.55 + i * rs, cw, rh, a, null, { sub: b, pt: 14, subPt: 12 }));
  if (DECK === "late") terms([["워치독", "멈춘 서버를 강제로 재부팅하는 장치"], ["관리 API", "Patroni가 상태 조회 · 전환 명령을 받는 HTTP 주소"], ["TLS", "통신 암호화"]]);
}

notes.forEach(([s, n]) => s.addNotes(n));
if (problems.length) { console.error(problems.join("\n")); if (!process.env.TI_LOOSE) process.exit(1); }
pres.writeFile({ fileName: OUT }).then(async () => {
  if (process.env.APPLY_THEME) await require(process.env.APPLY_THEME).applyTheme(OUT, THEME);
  console.log(`생성: ${path.relative(ROOT, OUT)} (${notes.length}장)${process.env.APPLY_THEME ? "" : " (테마 색 미적용: APPLY_THEME 없음)"}`);
});
