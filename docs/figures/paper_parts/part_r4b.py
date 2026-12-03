"""논문용 그림: 4회차 페르소나 검토 반영(보고서 뒤쪽, 3장~부록). 접두어 r4b-.

4회차 결정(docs/review/rounds/04-*.md)을 따른다. 3회차 약속(선 세 가지, 출처 표식 세 가지, 칸 머리 낱말 아홉 개,
흐름 글자 a~k, 흰 바탕, 청록·주황·회색)은 그대로다.
- 결정 1(번호 기호): 미니 지도('이 시나리오의 차례')의 단계 차례는 원 없는 작은 회색 숫자(칸 아래)와 차례 화살표로 쓴다.
  검은 원 숫자는 흐름도 안의 상자마다 일이 일어난 차례이고, 번호는 발표의 같은 흐름 장(docs/slides/gen_slides.js의
  flowSlide가 칸 차례대로 매기는 번호)과 같게 한다. ①②③(흰 원 숫자)은 차례가 아닌 그림 안 목록 번호다.
  검은 원을 다른 뜻으로 쓰던 그림은 기호를 바꾼다(장애 범위 = 채운 사각형, 범위 그래프의 중앙값 = 짧은 세로 눈금).
- 결정 2(j): 대표 흐름도는 고치기 전 034022 → 고친 뒤 035844(둘 다 차단 20.1초 뒤 SIGTERM). 032636(수동)은 † 참고 상자로만.
  멈춤 기준점 = 차단 → PostgreSQL 내려감(20.3·60.9초). 플레이북 끝(21.9·61.3초)에는 "플레이북 끝 기준" 꼬리표.
  DROP 규칙은 DB 서버의 iptables에 넣는다(chaos/mid-restore-cut.sh 48행 RULE, 141행 iptables -I).
- 결정 4(i): 용어는 타임라인(TL). 2차 복구 DB 줄은 "DB 상태: TL 3 → 4"와 "재생한 길: TL 2" 두 줄
  (docs/reports/chaos/20261203-024158-timeline-branch/summary.md: 1차 뒤 3, 2차 뒤 4, 두 번 다 TL 2 백업).
- 결정 5(k): 키 교체는 "장애(키 교체 · 계획 작업)" 칸. 경우 이름 c1~c6 → k1~k6(결과 파일 이름은 그대로).
- 결정 6: restore_command 래퍼 판단도(ansible/roles/walg/files/ti-wal-restore). 126은 청록 "안전한 중단".
- 결정 7: 4.3·4.5·4.6·4.8절 그림의 회색 채운 화살표를 그림 1 약속(회색 = 연결을 거는 쪽만)에 맞게 진한 실선으로.

이 파일은 정렬 순서로 part_r3b 뒤, part_s~part_z 앞에 읽힌다. 그래서 cz-*(part_z)를 같은 이름으로 덮을 수 없고,
고친 그림은 새 이름(r4b-)으로 그린다. 기존 그림 함수는 부를 때 part_z.Swim을 잠시 R4Swim으로 바꿔 다시 그린다.

그림 이름과 근거(실행 ID는 결과 디렉터리 이름, 시각은 UTC)
- r4b-a-disk-loss ~ r4b-h-config-restore   cz-a ~ cz-h를 새 번호 기호로(근거는 part_z 머리말과 같다)
- r4b-i-timeline-branch    docs/reports/chaos/20261203-024158-timeline-branch(summary.md). 2차 뒤 복귀 → 사후 → 검증 순서
                           (second_restore_end 02:44:05.773 뒤에 스크립트가 대조)
- r4b-j-mid-restore-cut    docs/reports/chaos/20261203-034022-, 20261203-035844-mid-restore-cut-replay-kill, † 032636
- r4b-k-key-rotation       docs/reports/key-rotation/20261203-050413(k5 = case-c5), 20261203-053105-recheck(r1), 트러블슈팅 013
- r4b-er-analogy           공통 아홉 단계의 응급실 비유(개념 그림)
- r4b-wal-wrapper          ansible/roles/walg/files/ti-wal-restore의 판단(커밋 3bf61d1, 옛 키 갈래는 0a45fe1)
- r4b-r-b-s3cut            각 실행의 summary.md(차단 → PostgreSQL 프로세스 사라짐, 차단 → 플레이북 끝, 2차 시작 → 쓰기 가능)
- r4b-r-c-keyrot           ad-r-c-keyrot의 경우 이름을 k1~k6으로
- r4b-extra-why            ad-extra-why에 "결과(고친 뒤)" 열
- r4b-scenario-index       ad-scenario-index의 k행 단계 이름
- r4b-scope-recovery       r3b-scope-recovery의 검은 원(망가뜨려 확인) → 채운 사각형
- r4b-chaos-ranges         ev-chaos-ranges의 검은 원(중앙값) → 짧은 세로 눈금
- r4b-provisioning-pipeline, r4b-verify-checks, r4b-observability-stack, r4b-drift-check-flow
                           회색 채운 화살표 → 진한 실선(이름표와 위치가 뜻을 말한다), 범례 항목을 고침
"""
from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, flow, diamond, doc
from paper_parts.part_x import TEAL, ORANGE

W = 820
STEP_WORDS = ["장애", "감지", "판단", "격리", "복원", "재생", "검증", "복귀", "사후"]
TL_NOTE = "TL(타임라인) = 이 DB가 복구 · 승격할 때마다 +1 (실험을 거듭해 실행마다 다름)"


def _z():
    from paper_parts import part_z
    return part_z


def _ad():
    from paper_parts import part_ad
    return part_ad


def est(s, size=12):
    return _z().est(s, size)


# ===========================================================================
# 공통: 번호 기호를 바꾼 스윔레인
# ===========================================================================
def badge(f, cx, cy, label):
    """검은 원 숫자: 그림 안의 상자에서 일이 일어난 차례. 두 자리나 '5·6'은 알약 모양."""
    s = str(label)
    if len(s) == 1:
        f.dot(cx, cy, r=8, sw=1.0, fill=INK)
    else:
        w = max(20, est(s) + 8)
        cx -= (w - 16) / 2
        f.rect(cx - w / 2, cy - 8, w, 16, rx=8, sw=1.0, fill=INK)
    f.text(cx, cy + 4.2, s, size=12, fill="#ffffff")


_CLS = {}


def _r4():
    """part_z.Swim을 이은 R4Swim. 부를 때 만든다(part_z를 먼저 읽어야 한다)."""
    if "R4" in _CLS:
        return _CLS["R4"]
    z = _z()

    class R4Swim(z.Swim):
        BADGES = []      # [(줄, 처음 넣은 윗줄 글, 몇 번째(0, 1, -1), 번호)] 또는 [("xy", fn(s) → (x, y), 번호)]
        RESTYLE = {}     # (줄, 윗줄 글) → 모양
        RETEXT = {}      # (줄, 윗줄 글) → (윗줄, 아랫줄)
        LIMITS = set()   # 오른쪽 상자 첫 줄이 이 글이면 주황 테두리(보안·방법의 한계) + 검은 글씨
        EXTRA = None     # fn(s): 저장 직전에 덧그림
        NOTES = []       # 범례 아래에 더 둘 회색 글 줄

        def __init__(self, *a, **k):
            self.log = []
            super().__init__(*a, **k)

        # --- 위의 지도: 단계 차례 = 칸 아래 작은 회색 숫자 + 차례 화살표 ---------
        def _map(self, order, reason):
            f = self.f
            gap = 10
            bw = (z.PX1 - z.PX0 - gap * 8) / 9
            y0, bh = 24, 24
            f.text(8, y0 + 8, "이 시나리오의", size=12, anchor="start", fill=GREY)
            f.text(8, y0 + 24, "단계 차례", size=12, anchor="start", fill=GREY)
            bx = {w: z.PX0 + i * (bw + gap) for i, w in enumerate(STEP_WORDS)}
            visits = {}
            for k, w in enumerate(order, 1):
                visits.setdefault(w, []).append(k)
            for w in STEP_WORDS:
                x = bx[w]
                on = w in visits
                f.rect(x, y0, bw, bh, rx=0, sw=1.0, stroke=INK if on else GREY, fill=FILL if on else "#ffffff")
                f.text(x + bw / 2, y0 + 16.5, w, size=12, fill=INK if on else GREY)
                if on:
                    f.text(x + bw / 2, y0 + bh + 12, " · ".join(str(k) for k in visits[w]), size=11, fill=GREY)
            above, below = [], []
            for k in range(len(order) - 1):
                a, b = STEP_WORDS.index(order[k]), STEP_WORDS.index(order[k + 1])
                xa, xb = bx[order[k]], bx[order[k + 1]]
                if b == a + 1:
                    f._path([(xa + bw, y0 + bh / 2), (xb, y0 + bh / 2)], False, 1.0, INK, arrow=True)
                elif b > a:
                    lvl = sum(1 for (p, q) in above if p < b and a < q)
                    above.append((a, b))
                    yy = y0 - 6 - lvl * 6
                    f._path([(xa + bw * 0.75, y0), (xa + bw * 0.75, yy), (xb + bw * 0.25, yy), (xb + bw * 0.25, y0)],
                            False, 1.0, INK, arrow=True)
                else:
                    lvl = sum(1 for (p, q) in below if p < a and b < q)
                    below.append((b, a))
                    yy = y0 + bh + 19 + lvl * 7
                    f._path([(xa + bw * 0.15, y0 + bh), (xa + bw * 0.15, yy), (xb + bw * 0.85, yy),
                             (xb + bw * 0.85, y0 + bh)], False, 1.0, INK, arrow=True)
                    why = reason.get((k + 1, k + 2))
                    if why:
                        f.text((xa + xb + bw) / 2, yy + 15, why, size=12, fill=GREY)

        # --- 상자: 글과 위치를 기록하고, 모양·글을 바꿀 수 있게 -------------------
        def chip(self, lane, x, top, bottom=None, style=None, shape="node", x0=None, x1=None, sub_orange=False):
            key = (lane, top)
            if key in self.RETEXT:
                top, bottom = self.RETEXT[key]
            style = self.RESTYLE.get(key, style)
            r = super().chip(lane, x, top, bottom, style, shape, x0, x1, sub_orange)
            self.log.append((lane, key[1], self.chips[lane][-1]))
            return r

        def ref(self, lane, lines, dy=0, color=GREY):
            first = lines[0][1] if isinstance(lines[0], tuple) else lines[0]
            if first not in self.LIMITS:
                return super().ref(lane, lines, dy, color)
            f = self.f
            x0, w = z.PX1 + 8, z.REF_W - 14
            h = 10 + 16 * len(lines)
            y0 = self.Y(lane) - h / 2 + dy
            f.rect(x0, y0, w, h, rx=0, sw=1.6, stroke=ORANGE)
            for i, s in enumerate(lines):
                s = s[1] if isinstance(s, tuple) else s
                f.text(x0 + 8, y0 + 20 + 16 * i, s, size=12, anchor="start", fill=INK)

        def find(self, lane, top, nth=0):
            hits = [c for (l, t, c) in self.log if l == lane and t == top]
            if not hits:
                raise KeyError(f"상자 없음: {lane} {top}")
            return hits[nth]

        def save(self, name, inset=None):
            if self.EXTRA:
                self.EXTRA(self)
            for spec in self.BADGES:
                if spec[0] == "xy":
                    x, y = spec[1](self)
                    badge(self.f, x, y, spec[2])
                    continue
                lane, top, nth, n = spec
                x0, x1, y0, y1 = self.find(lane, top, nth)
                badge(self.f, x0 + 1, y0 + 1, n)
            self.check(name)
            f = self.f
            y = self.axis + 54
            if inset:
                y += inset(self, y - 14)
            z.legend_z(f, 20, y, [("solid", "데이터 · 요청 · 결과"), ("conn", "연결을 거는 쪽"), ("blocked", "막힌 길"),
                                  ("boldbox", "DB 데이터"), ("dashbox", "필요할 때만 있는 VM")])
            z.legend_z(f, 20, y + 22, [("teal", "통과 · 해결"), ("orange", "문제 · 장애"),
                                       ("absent", "재지 않음 · 이 실행에 없음"), ("ref", "다른 실행의 값")])
            # 번호 기호 두 가지를 나란히: 지도 칸 아래 회색 숫자 = 단계 차례, 상자 옆 검은 원 = 일 차례
            yy = y + 44
            f.rect(20, yy - 11, 22, 13, rx=0, sw=1.0, fill=FILL)
            f.text(50, yy, "지난 단계", size=12, anchor="start")
            x = 50 + est("지난 단계") + 22
            f.rect(x, yy - 13, 34, 15, rx=0, sw=1.0, fill=FILL)
            f.text(x + 17, yy - 2, "격리", size=11)
            f.text(x + 17, yy + 11, "2", size=11, fill=GREY)
            f.text(x + 42, yy, "칸 아래 회색 숫자 = 단계 차례 (지도)", size=12, anchor="start")
            x += 42 + est("칸 아래 회색 숫자 = 단계 차례 (지도)") + 22
            badge(f, x + 9, yy - 4, 1)
            f.text(x + 24, yy, "상자 옆 검은 원 = 일 차례 (발표의 같은 흐름 장과 같은 번호)", size=12, anchor="start")
            notes = ["칸 폭은 시간 비율이 아님 · 아래 축의 시각만 실측"] + list(self.NOTES)
            for i, s in enumerate(notes):
                f.text(20, y + 70 + 18 * i, s, size=12, anchor="start", fill=GREY)
            f.h = y + 70 + 18 * (len(notes) - 1) + 14
            f.save(name)

    _CLS["R4"] = R4Swim
    return R4Swim


def _run(fn, stem, badges, repl=None, restyle=None, retext=None, limits=(), extra=None, notes=(), patch=()):
    """part_z(또는 part_ad)의 그림 함수 fn을 R4Swim으로 다시 그려 stem 이름으로 저장한다.
    repl: 글 바꾸기({글: 새 글} 또는 {글: (새 글, 색)}). patch: [(모듈, 이름, 값)] 잠시 바꿀 것."""
    z = _z()
    R = _r4()
    R.BADGES, R.RESTYLE, R.RETEXT = list(badges), dict(restyle or {}), dict(retext or {})
    R.LIMITS, R.EXTRA, R.NOTES = set(limits), (staticmethod(extra) if extra else None), list(notes)
    repl = repl or {}
    saved = [(z, "Swim", z.Swim)] + [(m, n, getattr(m, n)) for m, n, _ in patch]
    orig_save, orig_text = Fig.save, Fig.text

    def text(self, x, y, s, *a, **k):
        new = repl.get(s, s)
        if isinstance(new, tuple):
            new, k["fill"] = new
        return orig_text(self, x, y, new, *a, **k)

    def save(self, name):
        orig_save(self, stem)
    z.Swim = R
    for m, n, v in patch:
        setattr(m, n, v)
    Fig.save, Fig.text = save, text
    try:
        fn()
    finally:
        Fig.save, Fig.text = orig_save, orig_text
        for m, n, v in saved:
            setattr(m, n, v)
        R.BADGES, R.RESTYLE, R.RETEXT, R.LIMITS, R.EXTRA, R.NOTES = [], {}, {}, set(), None, []


# ---------------------------------------------------------------------------
# (a)~(h): 번호는 발표의 같은 흐름 장(flowSlide의 칸 차례)과 같다
# ---------------------------------------------------------------------------
def a_disk_loss():
    _run(_z().a_disk_loss, "r4b-a-disk-loss", [
        ("ops", "스크립트", 0, 1), ("db", "디스크 삭제", 0, 2), ("web", "연결 실패", 0, 3),
        ("ops", "pitr-restore.yml (+0.3초 시작)", 0, 4), ("db", "빈 디스크", 0, 5), ("bk", "backup-fetch", 0, 6),
        ("db", "재생 · 승격", 0, 7), ("user", "주문 성공", 0, 8), ("web", "Flask", -1, 9), ("ops", "조회", 0, 10),
        ("bk", "전체 백업", 0, 11)],
        repl={"타임라인 15 → 16": "TL 15 → 16"}, notes=[TL_NOTE])


def b_accidental_delete():
    z = _z()
    orig_zoom = z.b_zoom

    def zoom(s, y):
        h = orig_zoom(s, y)
        f = s.f
        yy = y + h + 14
        f.text(20, yy, "시계 두 개", size=12, anchor="start", fill=GREY)
        f.dot(110, yy - 4, r=4.5, sw=1.0, fill=INK)
        f.text(122, yy, "DB 서버 시계 (date · clock_timestamp): 이 확대의 축", size=12, anchor="start")
        f.rect(105.5, yy + 13.5, 9, 9, rx=0, sw=1.0, stroke=GREY)
        f.text(122, yy + 22, "호스트 시계: report.md의 '복구 플레이북 시작 05.672' (SSH가 돌아온 뒤 찍음 · 이 축에 없음 · 두 시계 차이는 재지 않음)",
               size=12, anchor="start", fill=GREY)
        return h + 52
    _run(z.b_accidental_delete, "r4b-b-accidental-delete", [
        ("ops", "T 기록 · 삭제", 0, 1), ("db", "주문 전부 삭제", 0, 2), ("user", "계속 성공", 0, 3),
        ("ops", "pitr-restore.yml (목표 T)", 0, 4), ("db", "옆으로 옮김", 0, 5), ("user", "주문 실패 12.4초", 0, 6),
        ("bk", "backup-fetch", 0, 7), ("db", "T까지 재생", 0, 8), ("user", "주문 성공", 0, 9), ("web", "Flask", -1, 10),
        ("ops", "조회", 0, 11), ("bk", "전체 백업", 0, 12)],
        repl={"타임라인 1 → 2": "TL 1 → 2"}, notes=[TL_NOTE], patch=[(z, "b_zoom", zoom)])


def c_osd_failure():
    _run(_z().c_osd_failure, "r4b-c-osd-failure", [
        ("ops", "스크립트", 0, 1), ("st", "osd.1", 0, 2), ("st", "down 표시", 0, 3), ("st", "사본 3 → 2개", 0, 4),
        ("ops", "systemctl", 0, 5), ("bk", "변경분 · 파일 백업", 0, 6), ("ops", "reload", 0, 7), ("st", "WARN → OK", 0, 8)])


def d_backup_block():
    def extra(s):
        s.note("web", s.X(3, 0.6), "격리 칸 = 피해가 퍼지지 않게 묶음 (새 백업이 실패한 동안 옛 백업을 지우지 않음)")
    _run(_z().d_backup_block, "r4b-d-backup-block", [
        ("ops", "스크립트", 0, 1), ("st", "ufw 거부", 0, 2), ("db", "보관 대기", 0, 3), ("bk", "결과 JSON", 0, 4),
        ("bk", "삭제 건너뜀", 0, 5), ("ops", "스크립트", 1, 6), ("st", "ufw 거부", 1, 7), ("bk", "보관기 재시도", 0, 8),
        ("db", "대기 2 → 0개", 0, 9), ("ops", "재실행", 0, 10), ("bk", "종료 코드 0", 0, 11)], extra=extra)


def e_web_down():
    def extra(s):
        s.ref("obs", ["† 같은 알림, 다른 실행", "78.3초 (124909-tuned)", "92.7초 (132636-tuned-2)",
                      "수집 · 평가 주기에 따라", "실행마다 다름"], dy=-30)
    _run(_z().e_web_down, "r4b-e-web-down", [
        ("ops", "스크립트", 0, 1), ("web", "web-1 앱", 0, 2), ("lb", "상태 점검", 0, 3),
        ("lb", "web-1 뺌 · 설정상 4초", 0, 4), ("web", "web-2만 남음", 0, 5), ("obs", "ServiceProbeFailed", 0, 6),
        ("ops", "스크립트", 1, 7), ("web", "앱 시작", 0, 8), ("lb", "web-1 넣음", 0, 9)],
        retext={("obs", "ServiceProbeFailed"): ("ServiceProbeFailed", "+77.2초 (021711)")}, extra=extra)


def f_dbvm_down():
    _run(_z().f_dbvm_down, "r4b-f-dbvm-down", [
        ("ops", "virsh", 0, 1), ("db", "VM 전원", 0, 2), ("web", "/healthz 실패", 0, 3), ("obs", "PostgresDown", 0, 4),
        ("ops", "virsh", 1, 5), ("db", "부팅 · 충돌 복구", 0, 6), ("web", "/healthz 200", 0, 7), ("ops", "스크립트", 0, 8),
        ("obs", "해소 통지", 0, 9)])


def g_restore_verify():
    _run(_z().g_restore_verify, "r4b-g-restore-verify", [
        ("ops", "Terraform", 0, 1), ("db", "격리 VM", 0, 2), ("ops", "Ansible", 0, 3), ("db", "운영 DB", 0, 4),
        ("bk", "키 파일", 0, "5·6"), ("ops", "호스트: SSH -R 터널", 0, 7), ("bk", "backup-fetch", 0, 8),
        ("db", "격리 VM의 PostgreSQL", 0, 9), ("ops", "Ansible", 1, 10), ("db", "6개 항목", 0, 11),
        ("ops", "스크립트", 0, 12), ("obs", "통과 지표", 0, 13), ("db", "VM 삭제", 0, 14)],
        restyle={("db", "격리 VM의 PostgreSQL"): "dash", ("db", "6개 항목"): "dash_teal"},
        notes=["격리 VM의 DB는 점선 테두리 (굵은 테두리는 운영 DB만)"])


def h_config_restore():
    z = _z()

    def extra(s):
        x = s.X(6, 0.3) - 34
        s.chip("web", x, "점검 200", style="teal")
    _run(z.h_config_restore, "r4b-h-config-restore", [
        ("ops", "스크립트", 0, 1), ("db", "기동 실패", 0, 2), ("web", "/healthz 503", 0, 3), ("lb", "웹 2대 DOWN", 0, 4),
        ("user", "복원 · 재시작 6.5초", 0, 5), ("obs", "알림 0건", 0, 6),
        ("ops", "스크립트 (etc-config-restore.sh)", 0, 7), ("bk", "restic restore", 0, 8), ("db", "pg_hba.conf", 1, 9),
        ("xy", lambda s: (s.X(4, 0.5) - 12, s.Y("ops") - 12), 10), ("db", "기동 2.6초", 0, 11),
        ("web", "점검 200", 0, 12), ("lb", "웹 복귀", 0, 13), ("user", "정상화", 0, 14), ("ops", "smoke 21", 0, 15)],
        repl={"②": ("②", INK)}, limits={"① 기준 sha256은 파손", "② 저장소: VM 6대가"}, extra=extra,
        notes=["오른쪽 주황 테두리 = 방법 · 보안의 한계 (①②③은 그림 안 목록 번호)"])


# ===========================================================================
# (i) 타임라인 분기 재복구: TL 용어, 2차 DB 두 줄, 복귀 → 사후 → 검증
# ===========================================================================
def _i_tree(s, y, h):
    z = _z()
    f = s.f
    f.text(8, y + 22, "타임라인", size=12, anchor="start", fill=GREY)
    f.text(8, y + 38, "(TL)", size=12, anchor="start", fill=GREY)
    ly = y + 40
    x0, xt1, xt2, xe = z.PX0 + 10, z.PX0 + 250, z.PX0 + 340, z.PX0 + 560
    f.line(x0, ly, xe, ly, sw=1.6)
    f.text(x0, ly - 8, "TL 2 (사고 전부터 쓰던 타임라인)", size=12, anchor="start")
    f.text(xe + 8, ly + 4, "TL 2의 끝 (사고 뒤 주문)", size=12, anchor="start", fill=GREY)
    for x in (xt1, xt2):
        f.line(x, ly - 5, x, ly + 5, sw=1.6)
    f.line(xt2, ly, xt2 + 30, ly - 24, sw=1.6, stroke=ORANGE)
    f.line(xt2 + 30, ly - 24, xe, ly - 24, sw=1.6, stroke=ORANGE)
    f.text(xe + 8, ly - 20, "TL 3: T2에서 갈라짐 (잘못된 복구)", size=12, anchor="start", fill=ORANGE)
    f.line(xt1, ly, xt1 + 30, ly + 24, sw=1.6, stroke=TEAL)
    f.line(xt1 + 30, ly + 24, xe, ly + 24, sw=1.6, stroke=TEAL)
    f.text(xe + 8, ly + 28, "TL 4: T1에서 갈라짐 (다시 복구)", size=12, anchor="start", fill=TEAL)
    f.text(xt1 - 6 - est("T1"), ly + 20, "T1", size=12, anchor="start")
    f.text(xt2 - 6 - est("T2"), ly - 10, "T2", size=12, anchor="start")


class _Wide:
    """흐름도 폭을 잠시 넓힌다(part_z의 W, PX1). 칸이 많은 (i)(j)(k)만 쓴다."""

    def __init__(self, extra):
        self.extra = extra

    def __enter__(self):
        z = _z()
        self.saved = z.W, z.PX1
        z.W, z.PX1 = z.W + self.extra, z.PX1 + self.extra

    def __exit__(self, *a):
        z = _z()
        z.W, z.PX1 = self.saved
        R = _r4()
        R.BADGES, R.RESTYLE, R.RETEXT, R.LIMITS, R.EXTRA, R.NOTES = [], {}, {}, set(), None, []


def i_timeline_branch():
    z = _z()
    R = _r4()
    with _Wide(100):
        R.NOTES = [TL_NOTE, "시간 기준: 운영 줄 아랫줄 = 멈춤 → 쓰기 가능(플레이북 측정) · 사용자 줄 = 서비스 중단(첫 실패 → 다시 성공)"]
        R.BADGES = [("ops", "T1 기록", 0, 1), ("db", "5214건 삭제", 0, 2), ("ops", "T2 고름", 0, 3),
                    ("ops", "pitr (T2) · TL 지정 없음", 0, 4), ("db", "중지", 0, 5), ("bk", "WAL-G 받기", 0, 6),
                    ("db", "TL 2 → 3", 0, 7), ("ops", "T1 전 주문", 0, 8), ("user", "새 갈래에 씀", 0, 9),
                    ("db", "주문 빔", 0, 10),
                    ("ops", "pitr (T1) · TL 2 지정", 0, 11), ("db", "중지", 1, 12), ("bk", "WAL-G 받기", 1, 13),
                    ("db", "DB 상태: TL 3 → 4", 0, 14), ("user", "주문 성공", 0, 15), ("bk", "전체 백업", 0, 16),
                    ("ops", "사라진 것", 0, 17), ("db", "5214건", 0, 18)]
        cols = [((), 84, ""), (("장애",), 80, ""), (("판단",), 80, "일부러 틀림"),
                (("격리", "복원", "재생"), 140, "1차"), (("검증",), 96, "1차"), (("격리", "복원", "재생"), 170, "2차"),
                (("복귀", "사후"), 76, ""), (("검증",), 76, "2차")]
        s = R(cols, "추가", "20261203-024158", "02시",
              ["장애", "판단", "격리", "복원", "재생", "검증", "격리", "복원", "재생", "복귀", "사후", "검증"],
              {(6, 7): "틀린 복구를 확인하고 다시", (11, 12): "자동 복구라 복귀가 검증보다 먼저"},
              right="결론", extra_head=78, head_fn=_i_tree)
        z.normal_path(s, 0, via_lb=True)
        x1 = s.X(1, 0.5)
        s.chip("ops", x1, "T1 기록")
        s.chip("db", x1, "5214건 삭제", style="bold_orange")
        s.msg(x1, "ops", "db", "지움 (DELETE)", gap=6)
        x2 = s.X(2, 0.5)
        s.chip("ops", x2, "T2 고름", "잘못된 시점", style="orange")
        s.route("ops", x1, x2)

        def restore(c, top, bottom, tl, out, down):
            xa, xb, xc = s.X(c, 0.14), s.X(c, 0.5), s.X(c, 0.86)
            s.bar("ops", s.X(c, 0.03), s.X(c, 0.97), top, bottom)
            s.chip("db", xa, "중지", style="bold")
            s.msg(xa, "ops", "db", "멈춤")
            s.bar("bk", s.X(c, 0.3), s.X(c, 0.98), "WAL-G 받기")
            s.chip("st", None, "TL 2 백업 · WAL", shape="cyl", x0=s.X(c, 0.3), x1=s.X(c, 0.98))
            s.msg(xb - 6, "st", "bk", "백업", side="l")
            s.msg(xb + 6, "bk", "st", kind="conn")
            s.msg(xc - 6, "st", "bk", "WAL", side="l")
            s.msg(xc + 6, "bk", "st", kind="conn")
            s.bar("db", s.X(c, 0.3), s.X(c, 0.98), *tl, style=out)
            s.msg(xb, "bk", "db")
            s.msg(xc, "bk", "db")
            s.bar("user", s.X(c, 0.04), s.X(c, 0.96), "중단 " + down, "첫 실패 → 다시 성공", style="orange")
            return xa

        r1 = restore(3, "pitr (T2) · TL 지정 없음", "멈춤 → 쓰기 가능 15.0초", ("TL 2 → 3",), "bold_orange", "12.0초")
        s.route("ops", x2, s.X(3, 0.08))
        x7 = s.X(4, 0.5)
        s.chip("ops", x7, "T1 전 주문", "0건", style="orange")
        s.chip("db", x7, "주문 빔", "→ TL 3에 씀", style="bold_orange")
        s.msg(x7, "ops", "db", "조회")
        s.chip("user", x7, "새 갈래에 씀", "25초")
        r2 = restore(5, "pitr (T1) · TL 2 지정", "멈춤 → 쓰기 가능 12.7초", ("DB 상태: TL 3 → 4", "재생한 길: TL 2"),
                     "bold_teal", "11.2초")
        x8 = s.X(6, 0.5)
        s.chip("user", x8, "주문 성공", style="teal")
        s.chip("bk", x8, "전체 백업")
        s.chip("st", x8, "이력 파일", "3 · 4", shape="cyl")
        s.msg(x8, "bk", "st")
        x7b = s.X(7, 0.5)
        s.chip("ops", x7b, "사라진 것", "0건", style="teal")
        s.chip("db", x7b, "5214건", "복귀", style="bold_teal")
        s.msg(x7b, "ops", "db", "조회", side="l")
        concl = ["latest는 가장 최근 TL의", "이력을 따라간다.", "TL 3은 T1보다 뒤인", "T2에서 갈라졌으므로",
                 "T1까지의 길은 TL 2와", "같다. 그래서 지정하지", "않은 대조 실행도 성공했다.",
                 "† 20261203-024519-", "   timeline-branch-latest", "   TL 4 → 5 → 6, 손실 0건",
                 ("orange", "잘못된 목표가 T1보다"), ("orange", "앞이면 latest는 틀린"),
                 ("orange", "TL을 따른다 (안 해 봄)"), "근거: PostgreSQL 16 문서", "recovery_target_timeline"]
        s.ref("st", concl, dy=-14, color=INK)
        for x, t in [(x1, "42:42.4"), (r1, "42:58.1"), (x7, "43:18.5"), (r2, "43:47.3"), (x8, "44:00.6"),
                     (x7b, "44:05.8")]:
            s.tick(x, t)
        s.save("r4b-i-timeline-branch")


# ===========================================================================
# (j) 복원 도중 S3 단절: 034022(고치기 전) → 035844(고친 뒤). 032636은 † 참고 상자로만
# ===========================================================================
def j_mid_restore_cut():
    R = _r4()
    with _Wide(100):
        R.NOTES = ["번호는 실행마다 1부터 (발표의 고치기 전 · 고친 뒤 두 장과 같게)",
                   "시간 기준: +초 = 차단(DROP)부터. 멈춤 = 차단 → PostgreSQL 내려감, 21.9초는 플레이북 끝 기준, 재시도 = 2차 시작 → 쓰기 가능"]
        R.BADGES = [("ops", "스크립트", 0, 1), ("db", "DB 서버에 DROP", 0, 2), ("bk", "wal-fetch", 0, 3),
                    ("ops", "SIGTERM 5번", 0, 4), ("bk", "종료 1", 0, 5), ("db", "반쪽 승격", 0, 6), ("ops", "성공 처리", 0, 7),
                    ("ops", "스크립트", 1, 1), ("db", "DB 서버에 DROP", 1, 2), ("bk", "wal-fetch", 1, 3),
                    ("ops", "SIGTERM 1번", 0, 4), ("bk", "래퍼 → 126", 0, 5), ("db", "복구 중단", 0, 6),
                    ("ops", "실패 · 원본 남김", 0, 7), ("ops", "같은 명령", 0, 8), ("db", "쓰기 가능", 0, 9),
                    ("ops", "손실 0건", 0, 10)]
        cols = [(("장애",), 160, "고치기 전"), (("판단",), 100, "끊기 (자동)"), (("재생",), 104, "반쪽 승격"),
                (("장애", "판단"), 160, "고친 뒤"), (("격리",), 104, "PG가 멈춤"), (("복원", "재생"), 90, "재시도"),
                (("검증",), 84, "")]

        def runs(s, y, h):
            f = s.f
            f.text(s.cols[0][0] + 4, y + 14, "이 그림 = 실행 034022 → 035844 (둘 다 1차 복구가 WAL을 재생하는 중에 차단, 20.1초 뒤 SIGTERM)",
                   size=12, anchor="start")
            for c0, c1, text in ((0, 2, "고치기 전: restore_command = wal-g 그대로 (실행 034022)"),
                                 (3, 6, "고친 뒤: 래퍼 ti-wal-restore (실행 035844)")):
                xa, xb = s.cols[c0][0] + 4, s.cols[c1][1] - 4
                f.line(xa, y + 44, xb, y + 44, sw=1.0, stroke=GREY)
                f.line(xa, y + 44, xa, y + 50, sw=1.0, stroke=GREY)
                f.line(xb, y + 44, xb, y + 50, sw=1.0, stroke=GREY)
                f.text((xa + xb) / 2, y + 38, text, size=12, fill=GREY)

        s = R(cols, "추가", "034022 · 035844", "3~4시",
              ["장애", "판단", "재생", "장애", "판단", "격리", "복원", "재생", "검증"],
              {(3, 4): "고친 뒤 실행을 이어 그림"}, right="참고", extra_head=56, head_fn=runs)
        s.note("user", s.X(2, 0.9), "부하는 복구 전에 멈춤 (응답받은 주문 450건으로 손실만 셈)", color=GREY)
        s.note("obs", s.X(5, 0.5), "알림은 이 훈련에서 보지 않음", color=ORANGE)

        def cut(c, term, term_sub, after):
            """차단: 스크립트가 DB 서버의 iptables에 DROP을 넣고 wal-fetch가 멈춘다."""
            xr, xm = s.X(c, 0.22), s.X(c, 0.55)
            s.chip("ops", xr, "스크립트")
            s.chip("db", s.X(c, 0.5), "DB 서버에 DROP", "PG 복구 대기 (안전)", style="bold")
            s.msg(xr, "ops", "db", "넣음 (DROP)", gap=6)
            s.bar("bk", s.X(c, 0.4), after, "wal-fetch", "끝나지 않음", style="orange")
            s.chip("st", xm, "S3 :8080", shape="cyl")
            s.msg(xm, "bk", "st", kind="blocked")
            return xr

        # 고치기 전(034022)
        x1 = cut(0, None, None, s.X(1, 0.95))
        x2 = s.X(1, 0.5)
        s.chip("ops", x2, "SIGTERM 5번", "자동 · +20.1초~", style="orange")
        s.msg(x2, "ops", "bk", "끊음", gap=6)
        x3a, x3b = s.X(2, 0.26), s.X(2, 0.58)
        s.chip("bk", x3a, "종료 1", "→ '없다'", style="orange")
        s.bar("db", s.X(2, 0.04), s.X(2, 0.96), "반쪽 승격", "+43.3초 쓰기 가능", style="bold_orange")
        s.msg(x3a, "bk", "db", "1")
        s.chip("ops", x3b, "성공 처리", "옛 복구본 지움", style="orange")
        s.msg(x3b, "ops", "db", "지움", side="l", gap=6)
        s.ref("db", ["† 032636 (수동, 그래프 밖)", "SIGTERM 다섯 번 =", "  1 스크립트 + 4 손", "반쪽 승격 187.4초",
                     "응답받은 주문 2건 손실", "→ target_timeline=7로", "  재복구 11.6초 · TL 9",
                     "  450건 모두 있음"], dy=30)
        # 고친 뒤(035844)
        x4 = cut(3, None, None, s.X(3, 0.95))
        x4t = s.X(3, 0.71)
        s.chip("ops", x4t, "SIGTERM 1번", "+20.1초", style="orange")
        s.msg(x4t + 14, "ops", "bk", "끊음", gap=7)
        x5 = s.X(4, 0.5)
        s.chip("bk", x5, "래퍼 → 126", style="teal")
        s.chip("db", x5, "복구 중단", "+20.3초 내려감", style="bold_teal")
        s.msg(x5, "bk", "db", "126")
        s.bar("ops", s.X(4, 0.03), s.X(4, 0.97), "실패 · 원본 남김", "플레이북 끝 21.9초", style="teal")
        x6 = s.X(5, 0.5)
        s.bar("ops", s.X(5, 0.04), s.X(5, 0.96), "같은 명령", "차단 해제 뒤")
        s.chip("bk", x6, "WAL-G 받기")
        s.chip("st", x6, "백업 · WAL", shape="cyl")
        s.msg(x6 - 7, "st", "bk", "WAL", side="l")
        s.msg(x6 + 7, "bk", "st", kind="conn")
        s.chip("db", x6, "쓰기 가능", "재시도 10.6초", style="bold_teal")
        s.msg(x6, "bk", "db")
        x7 = s.X(6, 0.5)
        s.chip("ops", x7, "손실 0건", "450건 중", style="teal")
        s.chip("db", x7, "7882건", "기준점과 같음", style="bold_teal")
        s.msg(x7, "ops", "db", "조회")
        for x, t in [(x1, "03:42:07.7"), (x2, "42:27.8"), (x3a, "42:51.0"), (x4, "04:00:30.5"), (x5, "00:50.8"),
                     (x6, "01:24.7"), (x7, "01:32.2")]:
            s.tick(x, t)
        s.save("r4b-j-mid-restore-cut")


# ===========================================================================
# (k) 키 교체 뒤 복구: "장애(키 교체 · 계획 작업)" 칸, 경우 이름 k1~k6(결과 파일 c1~c6)
# ===========================================================================
def k_key_rotation():
    R = _r4()
    with _Wide(100):
        R.NOTES = ["경우 이름 k1~k6 = 결과 파일의 case-c1~c6 (r1 · r2는 그대로). " + TL_NOTE,
                   "감지 = 스크립트가 k5 결과를 기준과 다름으로 기록(이 실행). 원인을 찾은 시각은 재지 않음"]
        R.BADGES = [("ops", "교체 스크립트", 0, 1), ("bk", "키 V1 → V2", 0, 2), ("st", "전체 백업", 0, 3),
                    ("user", "부하 1025건", 0, 4), ("ops", "Ansible", 0, 5), ("bk", "백업 받기", 0, 6),
                    ("bk", "corrupted chunk", 0, 7), ("db", "시작 전 중단", 0, 8), ("ops", "결과: 기준과 다름", 0, 9),
                    ("obs", "원인: 이력 V1", 0, 10), ("ops", "Ansible", 1, 11), ("db", "keyring", 0, 12),
                    ("bk", "V2 실패 → V1", 0, 13), ("db", "재생 · 승격", 0, 14), ("ops", "9109건", 0, 15),
                    ("ops", "복구 검증", 0, 16)]
        cols = [((), 74, "교체 전"), (("장애(키 교체 · 계획 작업)",), 150, "운영 DB는 계속"), (("복원",), 76, "V2 키만 (k5)"),
                (("재생",), 112, "시작 전 중단"), (("감지", "판단"), 112, "감지 이 실행"),
                (("복원", "재생"), 140, "V2 + 옛 키 목록 (r1)"), (("검증",), 70, "r1"), (("사후",), 74, "")]
        s = R(cols, "추가", "050413 · 053105", "4~5시",
              ["장애", "복원", "재생", "감지", "판단", "복원", "재생", "검증", "사후"],
              {(3, 4): "막혀서 원인을 찾고 다시"}, right="참고")
        s.note("lb", s.X(4, 0.2), "복원은 격리 VM에서 (운영 서비스는 멈추지 않음)", color=GREY)
        x0 = s.X(0, 0.5)
        s.chip("db", x0, "운영 DB", "TL 15", style="bold")
        s.chip("bk", x0, "WAL-G V1")
        s.msg(x0, "db", "bk", "이력")
        s.chip("st", x0, "이력 파일", "V1 암호", shape="cyl")
        s.msg(x0, "bk", "st")
        x1a, x1b = s.X(1, 0.24), s.X(1, 0.74)
        s.chip("ops", x1a, "교체 스크립트")
        s.bar("bk", s.X(1, 0.04), s.X(1, 0.96), "키 V1 → V2", "V2 전체 백업")
        s.msg(x1a, "ops", "bk", "넣음 (V2)", gap=7)
        s.chip("st", x1b, "전체 백업", "V2 암호", shape="cyl")
        s.msg(x1b, "bk", "st")
        s.chip("user", s.X(1, 0.5), "부하 1025건", "실패 0", style="teal")
        x2 = s.X(2, 0.5)
        s.chip("ops", x2, "Ansible", "k5")
        s.chip("db", x2, "격리 VM", "V2 키만", style="dash")
        s.chip("bk", x2, "백업 받기", "2.7초 성공", style="teal")
        s.msg(x2, "bk", "db")
        x3a, x3b = s.X(3, 0.26), s.X(3, 0.72)
        s.bar("bk", s.X(3, 0.04), s.X(3, 0.96), "corrupted chunk", "wal-g 1 → 래퍼 126", style="orange")
        s.chip("st", x3a, "이력 파일", "V1", shape="cyl")
        s.msg(x3a - 7, "st", "bk", "V1 암호문", side="l")
        s.msg(x3a + 7, "bk", "st", kind="conn")
        s.chip("db", x3b, "시작 전 중단", "4.1초", style="dash")
        s.msg(x3b, "bk", "db", "126")
        x4 = s.X(4, 0.5)
        s.chip("ops", x4, "결과: 기준과 다름", "k5 결과 파일")
        s.chip("obs", x4, "원인: 이력 V1", "찾은 시각 재지 않음", sub_orange=True)
        x5a, x5b = s.X(5, 0.24), s.X(5, 0.66)
        s.chip("ops", x5a, "Ansible", "r1")
        s.chip("db", x5a, "keyring", "옛 키 V1", style="dash")
        s.msg(x5a, "ops", "db", "넣음 (옛 키)", gap=7)
        s.chip("bk", x5b, "V2 실패 → V1")
        s.chip("st", x5b, "이력 파일", "V1", shape="cyl")
        s.msg(x5b - 7, "st", "bk")
        s.msg(x5b + 7, "bk", "st", kind="conn")
        s.bar("db", s.X(5, 0.48), s.X(5, 0.97), "재생 · 승격", "이력 2번", style="dash_teal")
        s.msg(x5b, "bk", "db")
        x6 = s.X(6, 0.5)
        s.chip("ops", x6, "9109건", "요약값 일치", style="teal")
        s.chip("db", x6, "쓰기 가능", "9.6초", style="dash_teal")
        s.msg(x6, "ops", "db", "대조")
        x7 = s.X(7, 0.5)
        s.chip("ops", x7, "복구 검증", "통과 8.4초", style="teal")
        s.chip("obs", x7, "V2 유지", "V1 보관")
        s.ref("lb", ["꼬리표 (k)", "교체 목적: 교체 뒤에도", "  복원되는지 확인 (훈련)",
                     "옛 키가 있는 곳: 호스트", "  .secrets/…key.v1 →", "  /etc/wal-g/keyring",
                     "옛 키를 지울 때: 교체 전", "  백업 · WAL이 보관에서", "  빠진 뒤 (약 7일)"], color=INK)
        s.ref("st", ["† 같은 실행 050413", "k2 · k3 교체 직후", "  변경분: 어느 키로도", "  330초 뒤 실패(137)",
                     "k4 V1 키 · 최신까지:", "  교체 뒤 첫 WAL에서", "  중단 5.9초 (반쪽 없음)",
                     "r2 V1 전체 백업 + 옛 키", "  목록: 330.3초 실패", "  (남은 한계)"], dy=6)
        for x, t in [(x0, "04:14"), (x1a, "05:05"), (x2, "05:20:11"), (x3b, "05:20:19"), (x5a, "05:31:10"),
                     (x6, "05:32:07"), (x7, "05:38:07")]:
            s.tick(x, t)
        s.save("r4b-k-key-rotation")


# ===========================================================================
# 공통 아홉 단계의 응급실 비유(개념 그림, ad-cycle 바로 앞)
# ===========================================================================
def er_analogy():
    f = Fig(W, 300)
    er = [("사고",), ("발견",), ("진단",), ("격리", "병상"), ("혈액", "가져오기"), ("수혈",), ("검사",), ("퇴원",),
          ("사후", "기록")]
    sysm = [("고장 · 실수",), ("점검 · 알림",), ("사람 판단",), ("중지 · 빼기",), ("백업 받기",), ("WAL 재생",
            "재기동"), ("조회 · 대조",), ("주문 성공",), ("새 백업",)]
    x0, bw, gap = 104, 66, 12
    rows = [(30, "응급실", er, "node"), (124, "복구 단계", [(w,) for w in STEP_WORDS], "step"), (206, "이 시스템", sysm, "grey")]
    for y, name, items, kind in rows:
        f.text(8, y + 26, name, size=12, anchor="start", fill=GREY)
        for k, lines in enumerate(items):
            x = x0 + k * (bw + gap)
            if kind == "grey":
                for j, t in enumerate(lines):
                    f.text(x + bw / 2, y + 22 + 16 * j, t, size=12, fill=GREY)
                continue
            h = 44
            if kind == "node":
                node(f, x, y, bw, h, *lines)
            else:
                f.rect(x, y, bw, h, rx=0, sw=1.0, fill=FILL)
                f.text(x + bw / 2, y + 27, lines[0], size=13)
            if k < 8:
                flow(f, [(x + bw, y + h / 2), (x + bw + gap, y + h / 2)])
    for k in range(9):
        cx = x0 + k * (bw + gap) + bw / 2
        f.line(cx, 76, cx, 122, sw=0.8, stroke=GREY)
    f.text(20, 270, "비유는 단계 낱말의 뜻만 옮긴다. 실제 차례는 시나리오마다 다르다(4.10절 각 그림 위의 단계 차례)",
           size=12, anchor="start", fill=GREY)
    f.h = 284
    f.save("r4b-er-analogy")


# ===========================================================================
# restore_command 래퍼의 판단: 받은 값(wal-g 종료 코드) → 돌려준 값(PostgreSQL에게)
# ===========================================================================
def wal_wrapper():
    f = Fig(W, 600)
    f.text(120, 22, "받은 값 (wal-g 종료 코드)", size=13)
    f.text(400, 22, "래퍼의 판단 (ti-wal-restore)", size=13, fill=GREY)
    f.text(690, 22, "돌려준 값 (PostgreSQL에게)", size=13)
    L, LW, RX, RW, H = 20, 200, 580, 220, 46

    def left(y, a, b):
        node(f, L, y, LW, H, a, b)

    def right(y, a, b, color=None):
        f.rect(RX, y, RW, H, rx=0, sw=1.6 if color else 1.0, stroke=color or INK)
        f.text(RX + RW / 2, y + 19, a, size=13)
        f.text(RX + RW / 2, y + 37, b, size=12, fill=GREY)
    left(44, "74", "저장소에 그 파일 없음")
    right(44, "1", "WAL의 끝 → 복구를 마침 · 승격")
    flow(f, [(L + LW, 67), (RX, 67)], "74 → 1")
    left(110, "0", "내려받음")
    right(110, "0", "받음 → 다음 WAL로")
    flow(f, [(L + LW, 133), (RX, 133)], "그대로")
    left(196, "1", "키 다름 · 끊김 등 (원인 모름)")
    diamond(f, 330, 219, 150, 72, "옛 키 목록", "keyring 있나?")
    flow(f, [(L + LW, 219), (255, 219)])
    node(f, 432, 197, 112, H, "옛 키로", "하나씩 다시")
    flow(f, [(405, 219), (432, 219)])
    f.label(418, 212, "있음", size=12)
    flow(f, [(544, 210), (562, 210), (562, 148), (RX, 148)])
    f.label(562, 182, "하나라도 0", size=12)
    f.rect(RX, 296, RW, 64, rx=0, sw=1.6, stroke=TEAL)
    f.text(RX + RW / 2, 316, "126", size=13)
    f.text(RX + RW / 2, 334, "안전한 중단", size=12, fill=TEAL)
    f.text(RX + RW / 2, 352, "PG: 125보다 크면 복구 중단", size=12, fill=GREY)
    flow(f, [(488, 243), (488, 312), (RX, 312)])
    f.label(530, 305, "모두 실패", size=12)
    flow(f, [(330, 255), (330, 340), (RX, 340)])
    f.label(400, 333, "없음", size=12)
    left(400, "124 · 137 등", "제한 시간 초과 · 강제 종료(128+9)")
    flow(f, [(L + LW, 423), (690, 423), (690, 360)])
    f.label(450, 416, "그대로 126", size=12)
    f.text(120, 276, "옛 키 갈래 = k 때 더함(커밋 0a45fe1)", size=12, fill=GREY)
    f.text(120, 294, "j 실행 때는 없어 1 → 곧바로 126", size=12, fill=GREY)
    f.rect(20, 466, 780, 44, rx=0, sw=1.6, stroke=ORANGE)
    f.text(34, 484, "고치기 전(래퍼 없음, j의 034022): wal-g의 1이 그대로 PostgreSQL로 간다", size=12, anchor="start")
    f.text(34, 502, "→ PostgreSQL은 0이 아닌 값을 'WAL 없음'으로 받아 끊긴 자리에서 승격(반쪽)", size=12, anchor="start")
    f.rect(20, 524, 780, 46, rx=0, sw=0.8, stroke=GREY)
    f.text(34, 542, "종료 코드: 0 성공 · 1 실패(wal-g) / WAL의 끝(래퍼 → PG) · 74 파일 없음(wal-g) ·", size=12,
           anchor="start", fill=GREY)
    f.text(34, 560, "124 제한 시간 초과(timeout) · 126 복구 중단(래퍼) · 137 강제 종료(128 + 신호 9)", size=12,
           anchor="start", fill=GREY)
    f.h = 584
    f.save("r4b-wal-wrapper")


# ===========================================================================
# 5.12절 j 결과: 멈춤 기준점 = 차단 → PostgreSQL 내려감
# ===========================================================================
def r_b_s3cut():
    ad = _ad()
    f = Fig(W, 560)
    x0, x1 = 236, 556
    vmax = 800
    sc = (x1 - x0) / vmax
    rows = [
        ("재생 중 단절", None),
        ("고치기 전 · 그대로 둠", ("030304", 752.1, "fill", "플레이북 끝 기준 · 빈 메시지로 실패", 10.9)),
        ("고치기 전 · 멈춘 것을 끊음", ("034022", 43.3, "orange", "반쪽 승격 · 쓰기 가능 (위험)", 10.4)),
        ("고친 뒤 · 그대로 둠", ("035439", 60.9, "teal", "PG 내려감 (플레이북 끝 61.3초)", 10.3)),
        ("고친 뒤 · 멈춘 것을 끊음", ("035844", 20.3, "teal", "PG 내려감 (플레이북 끝 21.9초)", 10.6)),
        ("백업 내려받기 중 단절", None),
        ("고치기 전", ("040147", 300.1, "fill", "플레이북 끝 기준 · 300초 제한", 9.7)),
        ("고친 뒤", ("040810", 300.1, "fill", "플레이북 끝 기준 · 300초 제한", 10.1)),
    ]
    f.text(20, 24, "자동 6회(전 3 · 후 3) + 수동 1회(†, 그래프 밖). 모두 최종 손실 0건", size=12, anchor="start", fill=GREY)
    f.text(x1 + 150, 46, "재시도", size=12, fill=GREY)
    y = 60
    for name, d in rows:
        if d is None:
            f.text(20, y + 8, name, size=12, anchor="start", fill=GREY)
            f.line(14, y - 6, 806, y - 6, sw=0.5, stroke=GREY)
            y += 22
            continue
        run, v, style, out, retry = d
        f.text(30, y + 12, name, size=13, anchor="start")
        f.text(30, y + 28, run, size=12, anchor="start", fill=GREY)
        ad._bar(f, x0, y + 2, v * sc, 16, style)
        tx = x0 + v * sc + 6
        f.text(tx, y + 15, f"{v}초", size=12, anchor="start")
        f.text(tx + 46 if v < 400 else x0 + 6, y + 31 if v >= 400 else y + 15, out, size=12, anchor="start",
               fill=ORANGE if style == "orange" else (TEAL if style == "teal" else GREY))
        if v < 400 and style in ("orange", "teal"):
            pass
        f.text(x1 + 150, y + 15, f"{retry}초", size=12)
        y += 40
    ad._axis(f, x0, x1, y, vmax, 200, "초")
    f.text(20, y + 50, "막대 = 차단 → 1차 복구의 끝. 고친 뒤 = PostgreSQL 내려감(멈춤 기준점), 끊은 고치기 전 = 반쪽 쓰기 가능,",
           size=12, anchor="start", fill=GREY)
    f.text(20, y + 68, "나머지 = 플레이북 끝(꼬리표). 오른쪽 재시도 = 차단을 푼 뒤 같은 명령의 2차 시작 → 쓰기 가능", size=12,
           anchor="start", fill=GREY)
    y += 86
    f.rect(20, y, 780, 46, rx=0, sw=0.8, stroke=GREY)
    f.text(34, y + 18, "† 032636 (수동, 시각을 자동 기록하지 않아 그래프 밖): 차단 → 반쪽 쓰기 가능 187.4초, SIGTERM 다섯 번(1 스크립트 + 4 손),",
           size=12, anchor="start", fill=GREY)
    f.text(34, y + 36, "응답받은 주문 2건 손실 → target_timeline=7로 재복구 11.6초 · TL 9 · 손실 0. 이 11.6초는 자동 재시도(9.7~10.9초)에 넣지 않음",
           size=12, anchor="start", fill=GREY)
    y += 64
    f.text(20, y, "테두리: 주황 = 반쪽 승격, 청록 = 래퍼가 복구를 멈춤, 회색 채움 = 제한 시간이나 빈 메시지로 실패", size=12,
           anchor="start", fill=GREY)
    f.h = y + 14
    f.save("r4b-r-b-s3cut")


# ===========================================================================
# 다른 파일의 그림을 고쳐 다시 그리기
# ===========================================================================
def _renamed(fn, stem, mutate=None, repl=None):
    """fn이 저장할 때 이름을 stem으로 바꾸고, 저장 직전에 mutate(f)로 노드를 고친다."""
    orig_save, orig_text = Fig.save, Fig.text
    repl = repl or {}

    def text(self, x, y, s, *a, **k):
        new = repl.get(s, s)
        if isinstance(new, tuple):
            new, k["fill"] = new
        return orig_text(self, x, y, new, *a, **k)

    def save(self, name):
        if mutate:
            mutate(self)
        orig_save(self, stem)
    Fig.save, Fig.text = save, text
    try:
        fn()
    finally:
        Fig.save, Fig.text = orig_save, orig_text


def _black_dots(f):
    return [n for n in f.nodes if n.get("type") == "rectangle" and n["props"].get("fill") == INK
            and n["props"].get("cornerRadius", 0) > 0 and abs(n["width"] - n["height"]) < 0.5]


def scope_recovery():
    """r3b-scope-recovery: '망가뜨려 확인'의 검은 원 → 채운 사각형(검은 원은 복구 흐름의 일 차례 전용)."""
    from paper_parts import part_r3b

    def m(f):
        for n in _black_dots(f):
            n["props"]["cornerRadius"] = 0
            n["x"] += 1
            n["y"] += 1
            n["width"] -= 2
            n["height"] -= 2
    _renamed(part_r3b.scope_recovery, "r4b-scope-recovery", m)


def chaos_ranges():
    """ev-chaos-ranges: 중앙값의 검은 원 → 짧은 세로 눈금."""
    from paper_parts import part_o

    def m(f):
        for n in _black_dots(f):
            cx, cy = n["x"] + n["width"] / 2, n["y"] + n["height"] / 2
            h = n["height"] + 8
            n.update({"x": cx - 1.5, "y": cy - h / 2, "width": 3, "height": h})
            n["props"]["cornerRadius"] = 0
            n["props"]["strokeWeight"] = 0.5
    _renamed(part_o.chaos_ranges, "r4b-chaos-ranges", m)


def keyrot():
    """ad-r-c-keyrot: 경우 이름 c1~c6 → k1~k6(흐름 c와 겹치지 않게). 결과 파일 이름은 그대로."""
    from paper_parts import part_r3a
    ad = _ad()

    def extra(f):
        f.text(20, f.h - 4, "k1~k6 = 결과 파일 case-c1~c6 (docs/reports/key-rotation/20261203-050413). r1 · r2는 그대로",
               size=12, anchor="start", fill=GREY)
    repl = {f"c{i}": f"k{i}" for i in range(1, 7)}
    repl["137: 300초 제한에 보낸 SIGTERM에도 WAL-G가 끝나지 않아 30초 뒤 강제 종료. 틀린 키는 어디서나 'corrupted chunk'로만 나온다"] = \
        "137 = 128 + 신호 9: 300초 제한의 SIGTERM에도 WAL-G가 끝나지 않아 30초 뒤 강제 종료. 틀린 키는 'corrupted chunk'로만 나온다"
    repl["테두리: 청록 = 기준과 일치, 주황 = 복원 안 됨. c4 · c5는 래퍼(트러블슈팅 012)가 멈춰 반쪽으로 올라오지 않았다"] = \
        "테두리: 청록 = 기준과 일치, 주황 = 복원 안 됨. k4 · k5는 래퍼(트러블슈팅 012)가 멈춰 반쪽으로 올라오지 않았다"
    part_r3a._redraw(ad.r_c_keyrot, "r4b-r-c-keyrot", repl, extra, grow=22)


K_LINES = ["장애(키 교체 · 계획 작업)", "→ 복원 → 재생 → 감지 → 판단", "→ 복원 → 재생 → 검증 → 사후"]


def scenario_index():
    """ad-scenario-index의 k행 첫 단계를 '장애(키 교체 · 계획 작업)'로."""
    from paper_parts import part_r3b
    ad = _ad()
    orig_chain = part_r3b._chain

    def chain(steps):
        return K_LINES if steps is ad.K_STEPS else orig_chain(steps)
    part_r3b._chain = chain
    try:
        _renamed(ad.scenario_index, "r4b-scenario-index",
                 repl={"고친 뒤: 20.3초 뒤 중단": "고친 뒤: 20.3초에 멈춤", "복원 중단": "복원 중단"})
    finally:
        part_r3b._chain = orig_chain


def extra_why():
    """ad-extra-why에 '결과(고친 뒤)' 열을 더한다. 값은 결과 파일(5.12절과 같은 출처)."""
    f = Fig(W, 600)
    cols = [(14, 120, "처음 시나리오가", "남긴 빈칸"), (150, 132, "추가 시나리오", "(12/3)"),
            (298, 166, "드러난 문제", "(트러블슈팅)"), (480, 176, "조치", ""), (672, 142, "결과", "(고친 뒤)")]
    for x, w, a, b in cols:
        f.text(x + w / 2, 22, a, size=13)
        if b:
            f.text(x + w / 2, 40, b, size=12, fill=GREY)
    rows = [
        (("/etc 설정 복원을", "해 본 적 없음"), ("h 설정 파일 파손", "→ Restic 복원"),
         ("010 복원 뒤 HAProxy가", "시작 횟수 제한에 걸림", "011 정상화 시각을 늦게 잼"),
         ("reset-failed 뒤 재시작", "상태 점검을 뒤에서 계속"),
         ("Config RTO lb 9.6초", "db 12.1~12.2초", "sha256 일치")),
        (("잘못 복구한 뒤", "다시 복구를 안 해 봄"), ("i 틀린 시각으로 복구", "→ 원래 TL로 재복구"),
         ("버려진 TL의 백업이", "보관 개수를 차지할 수 있음", "처음 집계가 손실 10건으로 셈"),
         ("target_timeline 지정", "집계 경계를 DB 정지 시각으로", "보관 정리는 안 함"),
         ("손실 0건 (203건 중)", "5214건 복귀")),
        (("복원 도중 저장소가", "끊기는 경우를 안 봄"), ("j 재생 · 내려받기", "도중 S3 차단"),
         ("012 '없다'와 '닿지 못함'을", "구분 못 해 반쪽 승격", "(고치기 전, † 수동 2건 손실)"),
         ("restore_command 래퍼", "→ 126 (복구 중단)", "승격 위치를 마지막 WAL과 비교"),
         ("반쪽 승격 0회 (후 3회)", "끊으면 20.3초에 멈춤", "(차단 → PG 내려감)")),
        (("백업 키를 바꾼 뒤", "복원을 안 해 봄"), ("k 키 V1 → V2 교체 뒤", "경우 8개 복원"),
         ("013 이력 파일이 V1이라", "V2 키만으로 시작 못 함", "(복구 검증도 막혔을 것)"),
         ("옛 키 목록(keyring)", "교체 직후 전체 백업", "V2 유지, V1 약 7일 보관"),
         ("옛 키 목록으로 복원", "9.6초 · 9109건 일치", "복구 검증 통과 8.4초")),
    ]
    y = 58
    for gap, sc, prob, fix, res in rows:
        h = 70
        node(f, cols[0][0], y, cols[0][1], h, *gap)
        node(f, cols[1][0], y, cols[1][1], h, *sc)
        for (x, w, _, _), lines, color in ((cols[2], prob, ORANGE), (cols[3], fix, TEAL), (cols[4], res, TEAL)):
            f.rect(x, y, w, h, rx=0, sw=1.6, stroke=color, fill=FILL if lines is res else "#ffffff")
            for i, t in enumerate(lines):
                f.text(x + w / 2, y + h / 2 - (len(lines) - 1) * 9 + 4.5 + 18 * i, t, size=12)
        for (xa, wa, _, _), (xb, _, _, _) in zip(cols[:-1], cols[1:]):
            flow(f, [(xa + wa, y + h / 2), (xb, y + h / 2)])
        y += h + 22
    f.text(20, y + 4, "주황 테두리 = 문제, 청록 테두리 = 조치와 그 결과(옅은 회색 채움 = 고친 뒤 잰 값, 각 1~2회). 줄의 차례는 실행한 차례",
           size=12, anchor="start", fill=GREY)
    f.h = y + 16
    f.save("r4b-extra-why")


# 4.3·4.5·4.6·4.8절: 회색 채운 화살표 → 진한 실선(그림 1의 약속: 회색은 연결을 거는 쪽의 꺾쇠에만)
INKED = [
    ("provisioning-pipeline", "r4b-provisioning-pipeline", ["산출 · 적용"], {"실행 순서": "실행 순서 · 산출"}),
    ("ds-verify-checks", "r4b-verify-checks", ["검증기 시험"], {"데이터 · 비교": "데이터 · 비교 · 결함 주입"}),
    ("observability-stack", "r4b-observability-stack", ["주기적 수집 · 탐침"],
     {"전송 · 조회": "데이터가 가는 방향(수집 · 전송 · 조회) · 탐침만 요청 방향"}),
    ("drift-check-flow", "r4b-drift-check-flow", ["실행 · 조치"], {"데이터 · 판단": "데이터 · 판단 · 실행 · 조치"}),
]


def _inked(src, stem, drop, rename):
    def run():
        _ad()._inked(src, stem, drop, rename)()
    return run


FIGS = {
    "r4b-a-disk-loss": a_disk_loss,
    "r4b-b-accidental-delete": b_accidental_delete,
    "r4b-c-osd-failure": c_osd_failure,
    "r4b-d-backup-block": d_backup_block,
    "r4b-e-web-down": e_web_down,
    "r4b-f-dbvm-down": f_dbvm_down,
    "r4b-g-restore-verify": g_restore_verify,
    "r4b-h-config-restore": h_config_restore,
    "r4b-i-timeline-branch": i_timeline_branch,
    "r4b-j-mid-restore-cut": j_mid_restore_cut,
    "r4b-k-key-rotation": k_key_rotation,
    "r4b-er-analogy": er_analogy,
    "r4b-wal-wrapper": wal_wrapper,
    "r4b-r-b-s3cut": r_b_s3cut,
    "r4b-r-c-keyrot": keyrot,
    "r4b-scenario-index": scenario_index,
    "r4b-extra-why": extra_why,
    "r4b-scope-recovery": scope_recovery,
    "r4b-chaos-ranges": chaos_ranges,
}
for _src, _stem, _drop, _ren in INKED:
    FIGS[_stem] = _inked(_src, _stem, _drop, _ren)
