// 발표 자료 생성기. docs/paper.md(감사 결과를 반영한 판)의 내용을 16장으로 옮긴다.
//
//   NODE_PATH=<pptxgenjs가 설치된 node_modules> node docs/slides/gen_slides.js
//
// - 수치는 docs/reports/ 아래 결과 파일에서 읽는다(load* 함수). 파일이 바뀌면 다시 생성한다.
// - 그림은 docs/figures/의 PNG를 그대로 넣는다.
// - 글자가 상자를 넘치는지는 fit()이 대략 계산해 넘치면 생성을 멈춘다(이 서버에는 렌더러가 없다).
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "../..");
const REPORTS = path.join(ROOT, "docs/reports");
const FIG = path.join(ROOT, "docs/figures");
const OUT = path.join(__dirname, "toss-infra.pptx");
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
  const t = fs.readdirSync(dir).filter((f) => /^\d{8}-\d{6}\.json$/.test(f)).map((f) => readJson(`restore-verify/${f}`))
    .filter((r) => !r.injected_fault).map((r) => Number(r.timings_seconds.restore_start_to_writable));
  return { n: t.length, min: Math.min(...t), max: Math.max(...t) };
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
  headFontFace: "Malgun Gothic",
  bodyFontFace: "Malgun Gothic",
  colors: { dk1: "111827", lt1: "FFFFFF", dk2: "374151", lt2: "F1F3F5", accent1: "D9480F", accent2: "0F766E",
            accent3: "6B7280", accent4: "9CA3AF", accent5: "FDE8DC", accent6: "D5EFEA", hlink: "0F766E", folHlink: "6B7280" },
};
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "설정했다와 동작한다 사이";
const C = pres.SchemeColor;
const W = 13.33, M = 0.6, CW = W - 2 * M;

pres.defineSlideMaster({
  title: "DARK", background: { color: THEME.colors.dk1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 2.3, w: CW, h: 1.5, fontSize: 44, bold: true, color: C.background1, align: "left", valign: "top", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: M, y: 3.9, w: CW, h: 1.4, fontSize: 20, color: C.accent4, align: "left", valign: "top", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT", background: { color: THEME.colors.lt1 }, margin: [0.5, M, 0.6, M],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.45, w: CW, h: 0.9, fontSize: 30, bold: true, color: C.text1, align: "left", valign: "middle", margin: 0 }, text: "" } },
    { text: { text: "TOSS_INFRA · 2026-12-02", options: { x: M, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: C.accent3, margin: 0 } } },
  ],
  slideNumber: { x: W - M - 0.6, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: THEME.colors.accent3, align: "right" },
});
pres.defineSlideMaster({
  title: "DARK_CONTENT", background: { color: THEME.colors.dk1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.45, w: CW, h: 0.9, fontSize: 30, bold: true, color: C.background1, align: "left", valign: "middle", margin: 0 }, text: "" } },
  ],
});

// ── 도우미 ────────────────────────────────────────────────────────────
// 글자 폭을 대략 잰다: 한글·한자 1em, 그 밖 0.56em. 넘치면 멈춘다.
function fit(text, w, pt, h, what) {
  const em = pt / 72;
  const lineW = (s) => [...s].reduce((a, ch) => a + (/[ᄀ-ᇿ　-鿿가-힯＀-￯]/.test(ch) ? 1 : 0.56), 0) * em;
  const lines = String(text).split("\n").reduce((a, l) => a + Math.max(1, Math.ceil(lineW(l) / (w * 0.96))), 0);
  const need = lines * em * 1.3;
  if (need > h + 0.02) throw new Error(`글자가 넘친다(${what}): ${lines}줄 ${need.toFixed(2)}in > ${h}in · "${String(text).slice(0, 30)}"`);
}
let seq = 0;
function txt(slide, text, o) {
  const opt = { isTextBox: true, margin: 0, valign: "top", align: "left", fontSize: 14, color: C.text2, objectName: `text-${++seq}`, ...o };
  fit(text, opt.w, opt.fontSize, opt.h, opt.objectName);
  slide.addText(text, opt);
}
function box(slide, x, y, w, h, color) {
  slide.addShape(pres.ShapeType.roundRect, { x, y, w, h, rectRadius: 0.08, fill: { color: color || C.background2 }, line: { type: "none" }, objectName: `card-${++seq}` });
}
function badge(slide, x, y, n, color) {
  slide.addShape(pres.ShapeType.ellipse, { x, y, w: 0.46, h: 0.46, fill: { color: color || C.accent1 }, line: { type: "none" }, objectName: `badge-${++seq}` });
  slide.addText(String(n), { isTextBox: true, x, y, w: 0.46, h: 0.46, margin: 0, align: "center", valign: "middle", fontSize: 14, bold: true, color: C.background1, objectName: `badge-text-${seq}` });
}
function figure(slide, name, x, y, maxW, maxH, pxW, pxH, alt) {
  const r = Math.min(maxW / pxW, maxH / pxH), w = pxW * r, h = pxH * r;
  slide.addImage({ path: path.join(FIG, name), x: x + (maxW - w) / 2, y: y + (maxH - h) / 2, w, h, altText: alt, objectName: `figure-${name}` });
}
let section = "";
function content(title, notes) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
  fit(title, CW, 30, 0.9, "제목");
  s.addText(title, { placeholder: "title" });
  s.addNotes(notes);
  return s;
}
// 배경·문제·해결·결과 네 칸. 이 덱의 반복되는 틀이다.
function bpsr(slide, x, y, w, rows) {
  const labels = ["배경", "문제", "해결", "결과"], h = 1.3, gap = 0.12;
  rows.forEach((t, i) => {
    const yy = y + i * (h + gap);
    box(slide, x, yy, w, h, i === 1 ? C.accent5 : i === 3 ? C.accent6 : C.background2);
    txt(slide, labels[i], { x: x + 0.2, y: yy + 0.14, w: 0.9, h: 0.3, fontSize: 14, bold: true, color: i === 1 ? C.accent1 : i === 3 ? C.accent2 : C.accent3 });
    txt(slide, t, { x: x + 1.1, y: yy + 0.14, w: w - 1.3, h: h - 0.24, fontSize: 14, color: C.text1 });
  });
}
const Y0 = 1.55; // 본문 시작 높이
const chartText = { catAxisLabelColor: THEME.colors.dk2, valAxisLabelColor: THEME.colors.dk2, catAxisLabelFontSize: 11, valAxisLabelFontSize: 11,
  catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", titleFontFace: "+mn-lt", legendFontFace: "+mn-lt",
  dataLabelColor: THEME.colors.dk1, dataLabelFontSize: 11, valGridLine: { color: "E5E7EB", size: 0.5 }, catGridLine: { style: "none" } };

// ── 1. 표지 ───────────────────────────────────────────────────────────
pres.addSection({ title: "개요" }); section = "개요";
{
  const s = pres.addSlide({ masterName: "DARK", sectionTitle: section });
  s.addText("설정했다와 동작한다 사이", { placeholder: "title" });
  s.addText("단일 호스트 KVM 프라이빗 클라우드의 운영 사이클 자동화\n일부러 고장 내서 잰 기록 · 2026-12-02", { placeholder: "body" });
  s.addNotes("프로비저닝, 백업과 복구 검증, 관측, 하드닝, 무중단 패치를 한 사이클로 자동화하고 장애를 일부러 내서 잰 기록이다. 전체 내용은 docs/paper.md에 있다.");
}

// ── 2. 요약 ───────────────────────────────────────────────────────────
{
  const s = content("여섯 가지 질문에 측정값으로 답했다",
    "수치의 출처는 docs/paper.md 부록 C에 있다. 12/2 독립 감사에서 원자료로 다시 계산해 일치를 확인했다. 실습 규모(초당 5~10건)에서 조건당 1~6회 잰 값이라 분포가 아니라 범위로 읽어야 한다.");
  const cards = [
    [`${restore.min}~${restore.max}초`, "백업으로 정말 복구되는가", `복원 시작부터 쓰기 가능까지 · 정상 실행 ${restore.n}회 모두 통과`],
    [`${range(rpo(chaos.s10))}초`, "디스크를 잃으면 얼마나 잃는가", `측정 RPO · WAL 보관 주기 10초 · ${chaos.s10.length}회`],
    [`${alerts.expected} / ${alerts.expected}`, "장애를 알아채는가", `장애 5종에서 기대한 알림 도착 · 놓친 알림 ${alerts.baseMissed}건`],
    [`${alerts.totalBefore} → ${alerts.totalAfter}`, "알림이 과하지 않은가", `같은 장애의 발생 통지 수 · 원인 알림 누락 ${alerts.missed}건`],
    [`${drift.hostsFound} / ${drift.injected}`, "설정이 몰래 바뀌면 아는가", "손으로 바꾼 설정을 드리프트 점검이 탐지"],
    [`${realRolling.failed} / ${num(realRolling.total)}`, "패치할 때 서비스가 끊기는가", "실제 보안 패치를 미리 비우고 올렸을 때 실패한 요청"],
  ];
  const cw = (CW - 2 * 0.3) / 3, ch = 2.4;
  cards.forEach(([big, q, note], i) => {
    const x = M + (i % 3) * (cw + 0.3), y = Y0 + Math.floor(i / 3) * (ch + 0.3);
    box(s, x, y, cw, ch);
    txt(s, q, { x: x + 0.25, y: y + 0.2, w: cw - 0.5, h: 0.3, fontSize: 14, bold: true, color: C.accent3 });
    txt(s, big, { x: x + 0.25, y: y + 0.6, w: cw - 0.5, h: 0.85, fontSize: 40, bold: true, color: i === 5 ? C.accent2 : C.text1 });
    txt(s, note, { x: x + 0.25, y: y + 1.55, w: cw - 0.5, h: 0.7, fontSize: 14 });
  });
}

// ── 3. 배경 ───────────────────────────────────────────────────────────
{
  const s = content("배경: 구성이 성공으로 끝나도 동작은 모른다",
    "백업이 있다는 것과 복구된다는 것, 알림 규칙이 있다는 것과 장애 때 알림이 온다는 것은 다른 사실이다. 이 차이를 메우는 것이 목표였다.");
  txt(s, "백업이 있다  ≠  복구된다\n알림 규칙이 있다  ≠  알림이 온다\n설정 파일이 있다  ≠  적용돼 있다", { x: M, y: Y0 + 0.3, w: 5.6, h: 2.4, fontSize: 24, bold: true, color: C.text1, paraSpaceAfter: 14 });
  txt(s, "이 프로젝트는 이 세 쌍의 차이를 실험으로 메우는 것을 목표로 삼았다.", { x: M, y: Y0 + 3.2, w: 5.2, h: 0.9, fontSize: 16 });
  const rows = [["전부 코드로 만든다", "빈 호스트에서 make up 한 줄로 전체가 올라오고, 다시 실행해도 바뀌는 것이 없다"],
                ["일부러 고장 낸다", "주장하려는 성질마다 그것을 깨뜨리는 실험을 만들고 결과를 파일로 남긴다"],
                ["잰 것만 쓴다", "추정은 추정이라고 쓰고, 확인하지 않은 것은 한계에 적는다"]];
  rows.forEach(([h, d], i) => {
    const x = 6.7, y = Y0 + i * 1.75, w = W - M - x;
    box(s, x, y, w, 1.5);
    badge(s, x + 0.25, y + 0.25, i + 1);
    txt(s, h, { x: x + 0.95, y: y + 0.25, w: w - 1.2, h: 0.4, fontSize: 20, bold: true, color: C.text1 });
    txt(s, d, { x: x + 0.95, y: y + 0.75, w: w - 1.2, h: 0.6, fontSize: 14 });
  });
}

// ── 4. 환경 ───────────────────────────────────────────────────────────
{
  const s = content("환경: 호스트 1대 위에 코드로 정의한 VM 6대",
    "i5-8500 6코어, RAM 31GB 호스트 한 대. KVM과 libvirt, Terraform, Ansible. 서비스는 HAProxy, Nginx, Flask 주문 API, PostgreSQL 16. 백업은 WAL-G와 Restic, 저장소는 Ceph RGW. 관측은 VictoriaMetrics, Alertmanager, OpenSearch, Grafana.");
  figure(s, "fig1-architecture.png", M, Y0, CW, 5.3, 2840, 1500, "전체 구조도: 호스트 1대 위의 VM 6대(로드밸런서, 웹 2대, DB, 백업 저장소, 관측), 서비스 네트워크와 격리된 복구 검증 네트워크, 운영 도구");
}

// ── 5~9. 문제와 해결 ──────────────────────────────────────────────────
pres.addSection({ title: "문제와 해결" }); section = "문제와 해결";
{
  const s = content("프로비저닝: 권한 문제가 아니라 AppArmor였다",
    "트러블슈팅 001. 파일 권한, qemu 계정 읽기, 동시 시작 경합을 차례로 기각했다. 결정적 확인은 virt-aa-helper가 만드는 프로필을 직접 출력한 것이다. security_driver를 끄는 흔한 해결책은 모든 VM의 격리를 끄므로 택하지 않았다. 12/2 재현: make down 뒤 make up 약 10분, make check 6대 changed=0.");
  bpsr(s, M, Y0, 5.9, [
    "뒤의 모든 실험은 VM을 지우고 다시 만들 수 있다는 전제 위에 선다",
    "VM 5대가 Permission denied로 시작 실패. 파일 권한은 정상이고 차단 로그도 없었다",
    "생성되는 AppArmor 프로필을 직접 출력해 디스크 누락을 확인. 보안 기능을 끄지 않고 풀 디렉터리만 허용",
    "빈 상태에서 전체 재생성 약 10분. 다시 적용해도 6대 모두 changed=0",
  ]);
  figure(s, "fig4-troubleshooting-apparmor.png", 6.8, Y0, W - M - 6.8, 5.55, 2440, 1440, "AppArmor 문제의 원인을 좁혀 간 의사결정 흐름");
}
{
  const s = content("백업: 계획한 저장소가 사라져 한 계층만 바꿨다",
    "트러블슈팅 002. MinIO 공식 다운로드가 410 Gone을 돌려줬고 보안 업데이트 중단을 안내했다. Garage와 SeaweedFS의 특성은 문서 지식에 근거하며 이 환경에서 돌려 비교하지 않았다. 12/2 조회: HEALTH_OK, 풀 7개 모두 size 3 min_size 2.");
  bpsr(s, M, Y0, 5.9, [
    "다시 만들 수 없는 것은 DB 데이터뿐이다. 암호화해 S3 호환 저장소에 둔다",
    "MinIO 다운로드가 410 Gone. 오픈소스판의 보안 업데이트가 끊겼다",
    "S3 API는 그대로 두고 Ceph RGW로 교체. 디스크 3개로 OSD 3개를 만들어 3중 복제",
    "WAL-G와 Restic 쪽 설계 변경 없음. 다른 계정의 버킷 접근은 AccessDenied",
  ]);
  figure(s, "fig11-storage-decision.png", 6.8, Y0, W - M - 6.8, 5.55, 2440, 1520, "MinIO 중단을 발견하고 Ceph로 교체한 의사결정 흐름");
}
{
  const s = content("복구 검증: 매번 새 격리 VM에 복원해 대조한다",
    `make restore-verify. 격리 VM은 역방향 포트 전달과 읽기 전용 계정으로만 저장소에 닿는다. 검증 항목 6개: 표식, 건수, 내용, 행 무결성, 물리 구조, 운영 백업 보호. 정상 실행 ${restore.n}회의 복원 시작부터 쓰기 가능까지 ${restore.min}~${restore.max}초. 감사에서 확인한 한계: 주문이 0건이면 표식을 뺀 항목이 자명하게 통과한다.`);
  figure(s, "fig12-restore-pipeline.png", M, Y0, 8.2, 5.4, 2520, 1520, "복구 검증 파이프라인: 격리 VM 생성, 표식 기록, 복원, 6개 항목 검증, 판정, VM 삭제");
  const x = 9.2, w = W - M - x;
  [[`${restore.n} / ${restore.n}`, "정상 실행 통과"], [`${restore.min}~${restore.max}초`, "복원 시작부터 쓰기 가능까지"], ["종료 코드 1", "복원본 한 줄을 바꾸면 실패로 판정"]].forEach(([big, lab], i) => {
    const y = Y0 + i * 1.85;
    box(s, x, y, w, 1.6);
    txt(s, big, { x: x + 0.25, y: y + 0.2, w: w - 0.5, h: 0.7, fontSize: 30, bold: true, color: i === 2 ? C.accent1 : C.text1 });
    txt(s, lab, { x: x + 0.25, y: y + 0.95, w: w - 0.5, h: 0.5, fontSize: 14 });
  });
}
{
  const s = content("가장 중요한 발견: 주기를 줄였더니 손실이 늘었다",
    `트러블슈팅 005. WAL 보관 주기를 60초에서 10초로 줄인 직후, 장애 전에 응답받은 ${chaos.broken.acked_before_boundary}건 가운데 ${chaos.broken.lost_acked_orders}건이 사라졌다. DB가 재시작된 지 87초 뒤였다. 수동 전환은 동작했고 첫 자동 전환은 재시작 5분 1초 뒤였다(작업 기록). 체크포인트 프로세스가 처음 깨어날 때까지 검사가 돌지 않는다는 것은 추정이다. 60초 주기 ${chaos.s60.length}회: ${range(rpo(chaos.s60))}초.`);
  const labels = [...chaos.s60.map((_, i) => `60초 ${i + 1}`), "10초 수정 전", ...chaos.s10.map((_, i) => `10초 ${i + 1}`)];
  const values = [...rpo(chaos.s60), chaos.broken.measured_rpo_seconds, ...rpo(chaos.s10)];
  const colors = [...chaos.s60.map(() => THEME.colors.accent4), THEME.colors.accent1, ...chaos.s10.map(() => THEME.colors.accent2)];
  s.addChart(pres.charts.BAR, [{ name: "측정 RPO(초)", labels, values }], {
    x: M, y: Y0, w: 7.4, h: 5.3, barDir: "col", chartColors: colors, showLegend: false, showValue: true, dataLabelPosition: "outEnd",
    dataLabelFormatCode: "0.0", showTitle: true, title: "디스크 손실 실행별 측정 RPO(초)", titleFontSize: 14, titleColor: THEME.colors.dk1,
    valAxisMinVal: 0, ...chartText, altText: "디스크 손실 실행별 측정 RPO 막대 그래프", objectName: "chart-rpo" });
  const x = 8.3, w = W - M - x;
  const rows = [["문제", `주기를 줄인 직후 실행에서 응답받은 ${chaos.broken.lost_acked_orders}건이 전부 손실. 측정 RPO ${chaos.broken.measured_rpo_seconds}초`, C.accent5, C.accent1],
                ["원인", "재시작 뒤 약 5분간 WAL 자동 전환이 없었다. 근본 원인은 추정이다", C.background2, C.accent3],
                ["해결", "시작할 때마다 체크포인트를 한 번 일으키는 유닛을 넣어 우회", C.background2, C.accent3],
                ["결과", `이후 10초 주기 ${chaos.s10.length}회의 측정 RPO ${range(rpo(chaos.s10))}초`, C.accent6, C.accent2]];
  rows.forEach(([lab, t, bg, fg], i) => {
    const y = Y0 + i * 1.36;
    box(s, x, y, w, 1.22, bg);
    txt(s, lab, { x: x + 0.2, y: y + 0.14, w: 0.8, h: 0.3, bold: true, color: fg });
    txt(s, t, { x: x + 1.0, y: y + 0.14, w: w - 1.2, h: 0.95, color: C.text1 });
  });
}
{
  const s = content("실패하지 않는 실패: 멈춘 백업은 기록되지 않았다",
    `트러블슈팅 006. DB에서 저장소로 가는 연결을 막고 백업을 실행했다. hang-observed.txt: 유닛 activating, backup-push 630초, wal-push 426초. 수정 뒤 재시험(result.json): exit_code 124와 1, 유닛 failed, 대기 파일 2개, failed_count 0, 차단 해제 99.8초 뒤 회복. WalArchiveStuck은 기준선 훈련에서 ${alerts.wal}초에 도착했다. 감사: 당시 전체 백업이 7개였으므로 이 시험은 오래된 백업 삭제를 건너뛰는 것까지 증명하지는 못한다.`);
  const cw = (CW - 0.4) / 2;
  const cols = [["고치기 전", C.accent5, C.accent1, ["10분 30초 뒤에도 유닛은 activating", "결과 파일에는 직전의 성공 기록이 그대로", "WAL 보관 오류 횟수(failed_count)는 0", "틀린 암호화 키로 복원해도 9분 넘게 재시도"]],
                ["고친 뒤", C.accent6, C.accent2, ["제한 시간 300초를 넘기면 종료 코드 124로 기록", "유닛이 failed가 되고 결과 파일에 실패가 남는다", "동작 확인이 결과 파일의 나이도 본다", `WAL 대기 파일 수를 감시해 ${Math.round(alerts.wal / 60)}분 남짓에 알림`]]];
  cols.forEach(([h, bg, fg, items], i) => {
    const x = M + i * (cw + 0.4);
    box(s, x, Y0, cw, 4.2, bg);
    txt(s, h, { x: x + 0.3, y: Y0 + 0.25, w: cw - 0.6, h: 0.4, fontSize: 20, bold: true, color: fg });
    items.forEach((t, k) => txt(s, t, { x: x + 0.3, y: Y0 + 0.95 + k * 0.78, w: cw - 0.6, h: 0.65, fontSize: 16, color: C.text1 }));
  });
  txt(s, "종료 코드만으로 실패를 감지하면 끝나지 않는 작업을 놓친다. 성공의 신선도를 함께 본다.", { x: M, y: Y0 + 4.5, w: CW, h: 0.6, fontSize: 18, bold: true, color: C.text1 });
}

// ── 10~13. 관측, 알림, 드리프트, 패치 ─────────────────────────────────
{
  const s = content("관측: 놓치는 실패에서 거꾸로 신호를 골랐다",
    `기준선 알림 훈련: 장애 5종에서 기대한 알림 ${alerts.expected}종이 모두 도착, 놓친 알림 ${alerts.baseMissed}건. 트러블슈팅 007: 감사 규칙은 파일만 맞고 커널에는 옛 규칙이 올라가 있었다. 핸들러 대신 상태를 조회해 비교하게 고쳤다. 감사에서 찾은 결함: DB 서버 자체가 죽으면 ti_pg_up이 사라져 PostgresDown이 울리지 않았다. 훈련으로 재현했고(발생 통지 ${vmBefore.firing}건, 원인 알림 없음), 규칙이 수집 상태도 보게 고친 뒤 ${vmAfter.latency}초에 도착했다(발생 통지 ${vmAfter.firing}건).`);
  const rows = [["끝나지 않는 백업은 실패로 기록되지 않는다", "종료 코드와 함께 마지막으로 끝난 시각"],
                ["저장소에 닿지 못하면 오류 횟수가 오르지 않는다", "WAL 보관 대기 파일 수"],
                ["프로세스가 떠 있어도 DB에 닿지 못하면 장애다", "바깥에서 /healthz를 두드리는 탐침"],
                ["백업이 있어도 복구가 안 될 수 있다", "복구 검증의 판정을 지표로"]];
  txt(s, "놓치는 실패", { x: M + 0.3, y: Y0, w: 5, h: 0.3, bold: true, color: C.accent1 });
  txt(s, "택한 신호", { x: 7.3, y: Y0, w: 4, h: 0.3, bold: true, color: C.accent2 });
  rows.forEach(([a, b], i) => {
    const y = Y0 + 0.45 + i * 1.0;
    box(s, M, y, 6.0, 0.85, C.accent5);
    txt(s, a, { x: M + 0.3, y: y + 0.1, w: 5.4, h: 0.65, fontSize: 16, color: C.text1, valign: "middle" });
    s.addShape(pres.ShapeType.rightArrow, { x: 6.7, y: y + 0.27, w: 0.4, h: 0.3, fill: { color: C.accent3 }, line: { type: "none" }, objectName: `arrow-${i}` });
    box(s, 7.2, y, W - M - 7.2, 0.85, C.accent6);
    txt(s, b, { x: 7.5, y: y + 0.1, w: W - M - 7.8, h: 0.65, fontSize: 16, bold: true, color: C.text1, valign: "middle" });
  });
  txt(s, `장애 5종을 내서 확인: 기대한 알림 ${alerts.expected}종이 모두 도착했고 놓친 알림은 ${alerts.baseMissed}건이다.`, { x: M, y: Y0 + 4.7, w: CW, h: 0.5, fontSize: 18, bold: true, color: C.text1 });
}
{
  const s = content("알림 개선: 통지는 절반으로, 원인 알림 누락은 0건",
    `comparison.json. 발생 통지 ${alerts.totalBefore}건에서 ${alerts.totalAfter}건(app-restart 시나리오는 전후 모두 0건이라 그래프에서 뺐다). 억제 규칙 3개, 묶는 기준을 알림 이름으로, 질의 지연 30초에서 5초로. 감지 시간은 같은 설정에서 app-down을 두 번 잰 값이 78.3초와 92.7초로 14초 벌어져, 줄었다고는 말하지 않는다. 감사에서 고친 것: 기준선의 뒤쪽 43초는 for가 아니라 질의 지연 30초와 묶음 대기 10초다.`);
  s.addChart(pres.charts.BAR, [{ name: "전", labels: alerts.names, values: alerts.before }, { name: "후", labels: alerts.names, values: alerts.after }], {
    x: M, y: Y0, w: 7.4, h: 5.3, barDir: "col", barGrouping: "clustered", chartColors: [THEME.colors.accent4, THEME.colors.accent2],
    showLegend: true, legendPos: "t", legendFontSize: 12, legendColor: THEME.colors.dk2, showValue: true, dataLabelPosition: "outEnd",
    showTitle: true, title: "시나리오별 발생 통지 수", titleFontSize: 14, titleColor: THEME.colors.dk1, valAxisMinVal: 0, valAxisMajorUnit: 1,
    ...chartText, altText: "시나리오별 발생 통지 수의 전후 비교 막대 그래프", objectName: "chart-alerts" });
  const x = 8.3, w = W - M - x;
  box(s, x, Y0, w, 1.7);
  txt(s, `${alerts.totalBefore} → ${alerts.totalAfter}`, { x: x + 0.25, y: Y0 + 0.2, w: w - 0.5, h: 0.8, fontSize: 40, bold: true, color: C.text1 });
  txt(s, `발생 통지 합계 · 원인 알림 누락 ${alerts.missed}건`, { x: x + 0.25, y: Y0 + 1.15, w: w - 0.5, h: 0.4 });
  const items = ["원인이 알려진 동안 증상은 억제한다. 규칙 3개", "증상 알림은 지우지 않는다. 원인 없이 증상만 나는 장애가 있다", "질의 지연을 30초에서 5초로 줄였다", "감지 시간은 같은 설정에서도 14초 벌어졌다. 줄었다고 말하지 않는다"];
  items.forEach((t, i) => {
    const y = Y0 + 1.95 + i * 0.85;
    badge(s, x, y, i + 1, i === 3 ? C.accent1 : C.accent2);
    txt(s, t, { x: x + 0.65, y: y - 0.02, w: w - 0.65, h: 0.75, valign: "middle", color: C.text1 });
  });
}
{
  const s = content("드리프트 점검: 6건 중 5건 탐지, 놓친 1건의 이유",
    "drill-20261201-140921.json. Ansible 점검 모드로 실제 설정을 코드와 대조한다. 놓친 것은 코드에 없는 방화벽 규칙 추가다. Ansible의 방화벽 작업은 있어야 할 규칙이 있는지만 본다. make config 뒤에도 규칙이 남아 있었다. 감사에서 찾아 12/2에 고친 것: eth0에 네트워크 커널 매개변수가 일부만 걸려 있었다(6대에서 값 조회, 웹 2대는 재부팅 뒤 유지 확인). 점검이 돌지 않거나 오류로 끝나면 알리는 규칙을 넣었다(실제로 울려 보지는 않았다). Lynis 지수 63에서 70~71은 12/1의 VM 5대 기준이다.");
  const tiles = [["관리하는 파일에 줄 추가", "ti-web-1", true], ["파일 권한 변경", "ti-web-2", true], ["백업 타이머 중지", "ti-db-1", true],
                 ["감사 규칙 전부 삭제", "ti-obs-1", true], ["커널 매개변수를 실행 중에만 변경", "ti-backup-1", true], ["코드에 없는 방화벽 규칙 추가", "ti-db-1", false]];
  const cw = (CW - 0.6) / 3, ch = 1.75;
  tiles.forEach(([t, host, ok], i) => {
    const x = M + (i % 3) * (cw + 0.3), y = Y0 + Math.floor(i / 3) * (ch + 0.25);
    box(s, x, y, cw, ch, ok ? C.accent6 : C.accent5);
    txt(s, ok ? "잡음" : "놓침", { x: x + 0.25, y: y + 0.2, w: 1.5, h: 0.35, fontSize: 18, bold: true, color: ok ? C.accent2 : C.accent1 });
    txt(s, host, { x: x + cw - 1.85, y: y + 0.24, w: 1.6, h: 0.3, fontSize: 12, align: "right", color: C.accent3 });
    txt(s, t, { x: x + 0.25, y: y + 0.75, w: cw - 0.5, h: 0.85, fontSize: 16, color: C.text1 });
  });
  txt(s, "놓친 1건은 동작 확인이 잡았다. 선언을 대조하는 점검은 없어야 할 것이 생긴 것을 보지 못한다.", { x: M, y: Y0 + 4.15, w: CW, h: 0.55, fontSize: 18, bold: true, color: C.text1 });
  txt(s, "선언 대조(drift), 동작 시험(smoke), 사건 재현(훈련)을 겹쳐 서로의 틈을 메운다.", { x: M, y: Y0 + 4.75, w: CW, h: 0.4, fontSize: 14 });
}
{
  const s = content("롤링 패치: 미리 비우면 실패한 요청이 없었다",
    `patch/*/result.json. 초당 10건, 로드밸런서 경유. 12/2에 쌓여 있던 보안 패치를 미리 비운 절차로 올렸다: 커널 6.8.0-147에서 151, 보안 갱신 69개에서 0개, ${num(realRolling.total)}건 중 실패 ${realRolling.failed}건. 나머지 미리 비움 실행은 서비스 재시작과 재부팅의 재현이다. 12/2부터 부하 생성기가 정해진 시각에 요청을 보낸다. 12/1 실행은 앞 요청을 기다렸다 보내서 장애 중 실패 수가 적게 잡혔다(그냥 재부팅 재현 ${num(naiveReplay.total)}건 중 ${naiveReplay.failed}건 대 고친 뒤 ${num(naiveNew.total)}건 중 ${naiveNew.failed}건). 날짜가 다른 실행의 실패 수는 그대로 비교할 수 없다. 사전 점검과 자동 업데이트 우회는 12/2에 고쳤다. 남은 한계: 실제 패치의 롤링 측정은 한 번이고, 한 대뿐인 서버 4대의 패치 계획은 없다.`);
  const lab = (p) => `${p.id.slice(4, 6)}/${Number(p.id.slice(6, 8))} ${p.mode === "rolling" ? "미리 비움" : "그냥 재부팅"}${p.real ? "(실제 패치)" : ""} ${num(p.total)}건`;
  s.addChart(pres.charts.BAR, [{ name: "실패한 요청", labels: patch.map(lab), values: patch.map((p) => p.failed) }], {
    x: M, y: Y0, w: 7.0, h: 5.3, barDir: "bar", chartColors: patch.map((p) => (p.mode === "rolling" ? THEME.colors.accent2 : THEME.colors.accent1)),
    showLegend: false, showValue: true, dataLabelPosition: "outEnd", showTitle: true, title: "실행별 실패한 요청 수", titleFontSize: 14, titleColor: THEME.colors.dk1,
    valAxisMinVal: 0, catAxisOrientation: "maxMin", ...chartText, altText: "패치 훈련 실행별 실패한 요청 수 막대 그래프", objectName: "chart-patch" });
  const x = 8.0, w = W - M - x;
  const steps = ["다른 서버가 정상인지 확인", "로드밸런서에서 이 서버를 비운다", "처리 중인 요청이 0이 될 때까지 대기", "패치하고 필요하면 재부팅", "/healthz가 200을 낼 때까지 대기", "복귀시키고 UP을 확인한 뒤 다음 서버"];
  steps.forEach((t, i) => {
    const y = Y0 + i * 0.68;
    badge(s, x, y, i + 1, C.accent2);
    txt(s, t, { x: x + 0.65, y, w: w - 0.65, h: 0.46, fontSize: 14, valign: "middle", color: C.text1 });
  });
  box(s, x, Y0 + 4.2, w, 1.1, C.accent6);
  txt(s, `실제 보안 패치를 미리 비우고 올렸다: ${num(realRolling.total)}건 중 실패 ${realRolling.failed}건. 12/1 실행은 실패가 적게 잡힌 값이다.`, { x: x + 0.25, y: Y0 + 4.32, w: w - 0.5, h: 0.86, color: C.text1 });
}

// ── 14~16. 감사, 패턴, 한계 ───────────────────────────────────────────
pres.addSection({ title: "검증과 결론" }); section = "검증과 결론";
{
  const s = content("독립 감사: 숫자는 맞았고, 결함은 찾아서 고쳤다",
    `12/2에 영역을 넷으로 나눠 코드, 문서, 결과 파일, 실행 중인 시스템을 읽기 전용으로 대조했다. 감사자에게는 문서의 결론을 주지 않았다. 높음 등급은 없었다. 결함은 같은 날 고쳤고, 고친 것마다 고치기 전이라면 틀렸을 조건을 만들어 확인했다. 근거는 docs/reports/audit/20261202-fixes/와 docs/paper.md 10.5절. 삭제 시나리오: 12/1 실행에서 응답받고 사라진 주문은 ${deleteLost}건이었고 그중 5건은 삭제 전 주문이었다. 고친 뒤에는 목표 시각 전 ${del2.acked_before_boundary}건 중 손실 ${del2.lost_acked_orders}건, 사라진 ${del2.acked_missing_total}건은 모두 복구 시작 뒤의 주문이다. 확인하지 않은 것: 새 규칙 셋이 실제로 울리는지, 로그 중복 문서 수의 전후, 드리프트 훈련을 중간에 죽였을 때의 복구.`);
  const cw = (CW - 0.4) / 2;
  const cols = [["원자료와 일치한 것", C.accent6, C.accent2, ["장애 주입 14개 실행의 손실, RPO, RTO", "알림 훈련 4개 실행의 통지 수와 감지 시간", "패치 훈련 4개 실행의 요청과 실패 건수", "배포 상태가 레포와 같다. 규칙, 방화벽, 감사 규칙", "레포와 결과 파일에서 비밀값을 찾지 못했다"]],
                ["찾은 결함 → 고친 뒤 확인한 것", C.accent5, C.accent1, [`DB 서버가 죽으면 원인 알림이 없었다 → ${vmAfter.latency}초에 도착`, "사전 점검이 비워진 서버를 정상으로 셌다 → 첫 작업에서 멈춤", `실제 패치의 롤링 측정이 없었다 → ${num(realRolling.total)}건 중 실패 ${realRolling.failed}건`, `그냥 재부팅 실패가 적게 잡혔다 → ${num(naiveNew.total)}건 중 ${naiveNew.failed}건`, "복구가 DB를 멈춘 뒤 입력을 검증했다 → 멈추기 전에 거부"]]];
  cols.forEach(([h, bg, fg, items], i) => {
    const x = M + i * (cw + 0.4);
    box(s, x, Y0, cw, 5.2, bg);
    txt(s, h, { x: x + 0.3, y: Y0 + 0.25, w: cw - 0.6, h: 0.4, fontSize: 20, bold: true, color: fg });
    items.forEach((t, k) => txt(s, t, { x: x + 0.3, y: Y0 + 0.95 + k * 0.82, w: cw - 0.6, h: 0.7, fontSize: 16, color: C.text1 }));
  });
}
{
  const s = content("서로 다른 도구에서 같은 모양의 문제가 되풀이됐다",
    "docs/paper.md 10.2절. 설정과 동작의 차이: 005, 007, ufw 충돌. 끝나지 않는 작업: 006, 008. 실패 경로: 004, 006, 검증기 시험, 드리프트 훈련. 한 번의 측정: 손실 0건이 나온 우연, 감지 시간 14초 변동. 아래층부터: 001, 003, 008. 점검 범위: 멱등성 검사, 드리프트 점검, 로그의 양.");
  const cards = [["설정했다와 동작한다는 다르다", "보관 주기, 감사 규칙, 하드닝 값 모두 설정 파일만 맞았다"],
                 ["끝나지 않는 작업은 실패보다 어렵다", "멈춘 백업과 멈춘 첫 부팅. 호출하는 쪽이 상한을 정한다"],
                 ["실패 경로는 실패시켜 봐야 안다", "백업 실패 처리, 시점 복구, 검증기 자신"],
                 ["한 번의 측정은 우연이다", "손실 0건은 우연이었고, 감지 시간은 14초 벌어졌다"],
                 ["증상의 층이 아니라 아래층부터", "DNS가 아니라 꺼진 장치, 권한이 아니라 AppArmor"],
                 ["점검 도구는 자기 범위만 말한다", "멱등성은 파일만, 드리프트는 코드가 관리하는 것만"]];
  const cw = (CW - 0.6) / 3, ch = 2.4;
  cards.forEach(([h, d], i) => {
    const x = M + (i % 3) * (cw + 0.3), y = Y0 + Math.floor(i / 3) * (ch + 0.3);
    box(s, x, y, cw, ch);
    badge(s, x + 0.25, y + 0.25, i + 1);
    txt(s, h, { x: x + 0.25, y: y + 0.9, w: cw - 0.5, h: 0.65, fontSize: 18, bold: true, color: C.text1 });
    txt(s, d, { x: x + 0.25, y: y + 1.6, w: cw - 0.5, h: 0.65 });
  });
}
{
  const s = pres.addSlide({ masterName: "DARK_CONTENT", sectionTitle: section });
  s.addText("한계와 다음 단계", { placeholder: "title" });
  s.addNotes("docs/paper.md 10.3절과 11장. 야간 자동 실행(복구 검증 04:30, 드리프트 점검 05:30 KST)은 12/2에 켰고 예정 시각에 스스로 도는 것은 아직 보지 못했다.");
  const cw = (CW - 0.6) / 2;
  const cols = [["한계", ["호스트가 한 대다. 죽으면 서비스, 백업, 관측이 함께 죽는다", "백업 사본은 Ceph 한 곳뿐이고 S3 통신에 TLS가 없다", "알림은 파일에 기록될 뿐 사람에게 가지 않는다", "초당 5~10건, 조건당 1~6회의 측정이다", "005와 003은 근본 원인을 확인하지 못하고 우회했다"]],
                ["다음 단계", ["새로 넣은 규칙 셋을 실제로 울려 본다", "한 대뿐인 서버 4대의 패치와 재부팅을 계획한다", "알림 훈련을 반복해 감지 시간의 범위를 잰다", "관측 서버 자신을 감시할 장치를 둔다", "하드닝 지수를 지금의 6대에서 다시 잰다"]]];
  cols.forEach(([h, items], i) => {
    const x = M + i * (cw + 0.6);
    txt(s, h, { x, y: Y0, w: cw, h: 0.45, fontSize: 22, bold: true, color: i === 0 ? C.accent4 : C.background1 });
    items.forEach((t, k) => {
      const y = Y0 + 0.8 + k * 0.92;
      badge(s, x, y, k + 1, i === 0 ? C.accent3 : C.accent1);
      txt(s, t, { x: x + 0.65, y: y - 0.1, w: cw - 0.65, h: 0.7, fontSize: 16, valign: "middle", color: C.background1 });
    });
  });
}

pres.writeFile({ fileName: OUT }).then(async () => {
  if (process.env.APPLY_THEME) await require(process.env.APPLY_THEME).applyTheme(OUT, THEME);
  console.log(`생성: ${path.relative(ROOT, OUT)}${process.env.APPLY_THEME ? "" : " (테마 색 미적용: APPLY_THEME 없음)"}`);
});
