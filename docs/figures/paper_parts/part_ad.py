"""논문용 그림: 추가 복구 시나리오(흐름 글자 h~k) 문서화와 3회차 남은 지적 반영(2026-12-03). 접두어 ad-.

약속은 3회차(docs/review/rounds/03-*.md, part_z 머리말) 그대로다.
- 복구 단계는 번호 없이 낱말 아홉 개(장애, 감지, 판단, 격리, 복원, 재생, 검증, 복귀, 사후). 같은 단계가 두 번이면 괄호나 덧말로 구분.
- ①②③ = 그 그림 안 목록 번호, 검은 원 1, 2, 3 = 복구 흐름의 차례(part_z.Swim의 위 지도).
- 시나리오 이름은 흐름 글자. 처음 a~g, 추가 h·i에 이어 j(복원 도중 S3 단절)·k(키 교체 뒤 복구). 작업 이름 A~D는 대응표에만.
- 선 세 가지: 진한 실선 = 데이터·요청·결과, 회색 꺾쇠 = 연결을 거는 쪽, 점선 + ✕ = 막힌 길.

이 파일은 정렬 순서로 part_a 바로 뒤에 읽힌다(part_ad < part_b). 그래서 뒤 파일(part_r3a, part_r3b, part_y, part_z)의
그림을 같은 이름으로 덮을 수 없고, 고친 그림은 새 이름(ad-)으로 그린다. 원래 함수의 모듈은 부를 때 가져온다.

그림 이름과 근거(실행 ID는 결과 디렉터리 이름, 시각은 UTC)
- ad-scenario-index        r3b-scenario-index에 j·k 두 행을 더하고 "C는 커밋 전" 꼬리를 고침
- ad-cycle                 cz-cycle에 j·k 글자를 더함
- ad-i-timeline-branch     cz-i의 2차 복구 DB 막대 "가지 3 → 4"를 "가지 2 → 4"로(summary.md: 2차 뒤 wal-verify 경로 1·2·4)
- ad-j-mid-restore-cut     추가 j. docs/reports/chaos/20261203-034022-mid-restore-cut-replay-kill(고치기 전),
                           20261203-035844-mid-restore-cut-replay-kill(고친 뒤), 참고 20261203-032636(손으로 끊음, 트러블슈팅 012)
- ad-k-key-rotation        추가 k. docs/reports/key-rotation/20261203-050413(c5), 20261203-053105-recheck(r1),
                           docs/reports/restore-verify/20261203-053807.md, 트러블슈팅 013
- ad-extra-why             처음 시나리오가 남긴 빈칸 → 추가 시나리오 → 드러난 문제(트러블슈팅 010~013) → 조치
- ad-r-a-timeline          i 결과: 20261203-024158-timeline-branch, 20261203-024519-timeline-branch-latest의 summary.md
- ad-r-b-s3cut             j 결과: docs/reports/chaos/20261203-0*-mid-restore-cut-*/result.json
- ad-r-c-keyrot            k 결과: docs/reports/key-rotation/README.md 표(각 경우의 case-*.json)
- ad-r-d-config            h 결과: docs/reports/config-restore/README.md 표(고친 판 4회)
- ad-request-sequence, ad-backup-sequence, ad-alert-sequence-1, ad-rolling-patch-sequence, ad-ds-rolling-flow
                           4.3~4.9절 그림의 회색 채운 화살표('응답', '멈춤')를 진한 실선으로 바꾸고
                           범례의 그 항목을 지움(뜻은 화살표의 이름표가 말한다). part_y의 그림을 부른 뒤 저장 직전에 고친다.
"""
import copy

import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, flow
from paper_parts.part_x import TEAL, ORANGE, legend_x

W = 820
STEP_WORDS = ["장애", "감지", "판단", "격리", "복원", "재생", "검증", "복귀", "사후"]
ADDED = {"h": "D", "i": "A", "j": "B", "k": "C"}


def est(s, size=12):
    """글자 폭 어림(part_z.est와 같고, 원 숫자는 글자 크기만큼으로 센다)."""
    w = 0.0
    for c in s:
        if "①" <= c <= "⑳":
            w += 1.0
        elif ord(c) > 0x2E80:
            w += 0.92
        elif c == " ":
            w += 0.3
        elif c.isupper():
            w += 0.66
        else:
            w += 0.58
    return w * size


def _z():
    from paper_parts import part_z
    return part_z


def _swim():
    return _z().Swim


def i_timeline_branch():
    """cz-i의 2차 복구 DB 막대를 "가지 2 → 4"로(결과 파일 summary.md: 2차 뒤 wal-verify 경로 1·2·4, 3은 빠짐)."""
    from paper_parts import part_r3a
    part_r3a._redraw(_z().FIGS["cz-i-timeline-branch"], "ad-i-timeline-branch", {"가지 3 → 4": "가지 2 → 4"})


# ===========================================================================
# 추가 시나리오 B: 복원 도중 S3 단절
# ===========================================================================
def j_mid_restore_cut():
    z = _z()
    cols = [((), 76, "복구 중"), (("장애",), 104, "고치기 전"), (("판단",), 80, "끊기 5번"),
            (("재생",), 110, "반쪽 승격"), (("장애", "판단"), 92, "고친 뒤"), (("격리",), 92, "PG가 멈춤"),
            (("복원", "재생"), 82, "재시도"), (("검증",), 66, "")]

    def runs(s, y, h):
        f = s.f
        for c0, c1, text in ((1, 3, "고치기 전: restore_command = wal-g 그대로 (실행 034022)"),
                             (4, 7, "고친 뒤: 래퍼 ti-wal-restore (실행 035844)")):
            xa, xb = s.cols[c0][0] + 4, s.cols[c1][1] - 4
            f.line(xa, y + 30, xb, y + 30, sw=1.0, stroke=GREY)
            f.line(xa, y + 30, xa, y + 36, sw=1.0, stroke=GREY)
            f.line(xb, y + 30, xb, y + 36, sw=1.0, stroke=GREY)
            f.text((xa + xb) / 2, y + 24, text, size=12, fill=GREY)

    if True:
        Swim = _swim()
        s = Swim(cols, "추가", "20261203-034022 · 035844", "3~4시",
                 ["장애", "판단", "재생", "장애", "판단", "격리", "복원", "재생", "검증"],
                 {(3, 4): "고친 뒤 실행을 이어 그림"}, right="참고",
                 extra_head=40, head_fn=runs)
        s.note("user", s.X(3, 0.5), "부하는 복구 전에 멈춤 (응답받은 주문 450건으로 손실만 셈)", color=GREY)
        s.note("obs", s.X(6, 0.0), "알림은 이 훈련에서 보지 않음", color=ORANGE)
        # 평상시: 최신 시점 복구가 WAL을 받아 재생하는 중
        x0 = s.X(0, 0.5)
        s.chip("db", x0, "재생 중", "복구 모드", style="bold")
        s.chip("bk", x0, "wal-fetch")
        s.chip("st", x0, "WAL", shape="cyl")
        s.msg(x0 - 7, "st", "bk", "WAL", side="l")
        s.msg(x0 + 7, "bk", "st", kind="conn")
        s.msg(x0, "bk", "db")
        s.bar("ops", s.X(0, 0.05), s.X(0, 0.95), "pitr-restore", "최신 시점")
        # 고치기 전: 차단
        x1 = s.X(1, 0.5)
        s.bar("ops", s.X(1, 0.05), s.X(1, 0.92), "스크립트", "DB → S3 DROP")
        s.bar("bk", s.X(1, 0.05), s.X(2, 0.95), "wal-fetch", "끝나지 않음", style="orange")
        s.msg(x1, "bk", "st", kind="blocked")
        s.chip("db", x1, "복구 대기", "쓰기 불가 (안전)", style="bold")
        # 판단(사람 대신 스크립트): 멈춘 wal-fetch를 끊는다
        x2 = s.X(2, 0.5)
        s.chip("ops", x2, "TERM 5번", "+20.1초~", style="orange")
        s.msg(x2, "ops", "bk", "끊음", gap=6)
        # 재생: 종료 1 = '없다'로 받아 반쪽으로 승격
        x3a, x3b = s.X(3, 0.24), s.X(3, 0.6)
        s.chip("bk", x3a, "종료 1", "→ '없다'", style="orange")
        s.bar("db", s.X(3, 0.04), s.X(3, 0.96), "반쪽 승격", "+43.3초 쓰기 가능", style="bold_orange")
        s.msg(x3a, "bk", "db", "1")
        s.chip("ops", x3b, "성공 처리", "옛 복구본 지움", style="orange")
        s.msg(x3b, "ops", "db", "지움", side="l", gap=6)
        s.ref("db", ["† 032636 (손으로 끊음)", ("orange", "응답받은 주문 2건 손실"), ("orange", "반쪽 갈래 이력 파일이"),
                     ("orange", "저장소에 올라감"), "→ target_timeline=7로", "다시 복구, 450건 복귀"], dy=40)
        # 고친 뒤: 같은 차단과 끊기
        x4 = s.X(4, 0.5)
        s.bar("ops", s.X(4, 0.05), s.X(4, 0.95), "DROP → TERM", "+20.1초 (1번)")
        s.bar("bk", s.X(4, 0.05), s.X(4, 0.95), "wal-fetch", "끝나지 않음", style="orange")
        s.msg(s.X(4, 0.3), "bk", "st", kind="blocked")
        s.chip("db", x4, "복구 대기", style="bold")
        # 격리: 래퍼가 126 → PostgreSQL이 복구를 멈추고 내려감
        x5 = s.X(5, 0.5)
        s.chip("bk", x5, "래퍼 → 126", style="teal")
        s.chip("db", x5, "복구 중단", "+20.3초 내려감", style="bold_teal")
        s.msg(x5, "bk", "db", "126")
        s.bar("ops", s.X(5, 0.05), s.X(5, 0.95), "실패 +21.9초", "원본 남김", style="teal")
        # 재시도: 차단을 푼 뒤 같은 명령
        x6 = s.X(6, 0.5)
        s.bar("ops", s.X(6, 0.05), s.X(6, 0.95), "같은 명령", "차단 해제 뒤")
        s.chip("bk", x6, "WAL-G 받기")
        s.chip("st", x6, "백업 · WAL", shape="cyl")
        s.msg(x6 - 7, "st", "bk", "WAL", side="l")
        s.msg(x6 + 7, "bk", "st", kind="conn")
        s.chip("db", x6, "쓰기 가능", "10.6초", style="bold_teal")
        s.msg(x6, "bk", "db")
        # 검증
        x7 = s.X(7, 0.5)
        s.chip("ops", x7, "손실 0건", "450건 중", style="teal")
        s.chip("db", x7, "7882건", "기준점", style="bold_teal")
        s.msg(x7, "ops", "db", "조회")
        for x, t in [(x1, "03:42:07.7"), (x2, "42:27.8"), (x3a, "42:51.0"), (x4, "04:00:30.5"), (x5, "00:50.8"),
                     (x6, "01:24.7"), (x7, "01:32.2")]:
            s.tick(x, t)
        s.save("ad-j-mid-restore-cut")


# ===========================================================================
# 추가 시나리오 C: 키 교체 뒤 복구
# ===========================================================================
def k_key_rotation():
    cols = [((), 74, "교체 전"), (("장애",), 84, "키 V1 → V2"), (("복원",), 68, "V2 키만 (c5)"),
            (("재생",), 118, "시작 전 중단"), (("감지", "판단"), 90, "원인 찾음"), (("복원", "재생"), 132, "V2 + 옛 키 목록 (r1)"),
            (("검증",), 74, "r1"), (("사후",), 78, "")]
    if True:
        Swim = _swim()
        s = Swim(cols, "추가", "050413 · 053105", "4~5시",
                 ["장애", "복원", "재생", "감지", "판단", "복원", "재생", "검증", "사후"],
                 {(3, 4): "막혀서 원인을 찾고 다시"}, right="참고")
        f = s.f
        s.note("lb", s.X(4, 0.5), "복원은 격리 VM에서 (운영 서비스는 멈추지 않음)", color=GREY)
        # 교체 전: 운영 DB의 타임라인 이력 파일이 V1으로 올라가 있다
        x0 = s.X(0, 0.5)
        s.chip("db", x0, "운영 DB", "타임라인 15", style="bold")
        s.chip("bk", x0, "WAL-G V1")
        s.msg(x0, "db", "bk", "이력")
        s.chip("st", x0, "이력 파일", "V1 암호", shape="cyl")
        s.msg(x0, "bk", "st")
        # 장애: 키 교체(운영 변경)
        x1a, x1b = s.X(1, 0.28), s.X(1, 0.74)
        s.chip("ops", x1a, "교체 스크립트")
        s.bar("bk", s.X(1, 0.04), s.X(1, 0.96), "키 V1 → V2", "V2 전체 백업")
        s.msg(x1a, "ops", "bk", "넣음 (V2)", gap=7)
        s.chip("st", x1b, "전체 백업", "V2 암호", shape="cyl")
        s.msg(x1b, "bk", "st")
        s.chip("user", s.X(1, 0.5), "부하 1025건", "실패 0", style="teal")
        # 복원(c5): V2 키만 준 격리 VM
        x2 = s.X(2, 0.5)
        s.chip("ops", x2, "Ansible", "c5")
        s.chip("db", x2, "격리 VM", "V2 키만", style="dash")
        s.chip("bk", x2, "백업 받기", "2.7초 성공", style="teal")
        s.msg(x2, "bk", "db")
        # 재생(c5): 복구를 시작하자마자 이력 파일을 먼저 받는데, V1이라 풀지 못한다
        x3a, x3b = s.X(3, 0.26), s.X(3, 0.74)
        s.bar("bk", s.X(3, 0.04), s.X(3, 0.96), "corrupted chunk", "종료 1 → 래퍼 126", style="orange")
        s.chip("st", x3a, "이력 파일", "V1", shape="cyl")
        s.msg(x3a - 7, "st", "bk", "V1 암호문", side="l")
        s.msg(x3a + 7, "bk", "st", kind="conn")
        s.chip("db", x3b, "시작 전 중단", "4.1초", style="bold_orange")
        s.msg(x3b, "bk", "db", "126")
        # 감지·판단: 로그에서 원인을 찾음(시각은 재지 않음)
        x4 = s.X(4, 0.5)
        s.chip("ops", s.X(4, 0.45), "PG 로그", "재지 않음", sub_orange=True)
        s.chip("obs", x4, "원인: 이력 V1", "트러블슈팅 013")
        # 복원·재생(r1): 옛 키 목록을 넣고 다시
        x5a, x5b = s.X(5, 0.27), s.X(5, 0.66)
        s.chip("ops", x5a, "Ansible", "r1")
        s.chip("db", x5a, "keyring", "옛 키 V1")
        s.msg(x5a, "ops", "db", "넣음 (옛 키)", gap=7)
        s.chip("bk", x5b, "V2 실패 → V1")
        s.chip("st", x5b, "이력 파일", "V1", shape="cyl")
        s.msg(x5b - 7, "st", "bk")
        s.msg(x5b + 7, "bk", "st", kind="conn")
        s.bar("db", s.X(5, 0.52), s.X(5, 0.97), "재생 · 승격", "이력 2번", style="bold_teal")
        s.msg(x5b, "bk", "db")
        # 검증(r1)
        x6 = s.X(6, 0.5)
        s.chip("ops", x6, "9109건", "요약값 일치", style="teal")
        s.chip("db", x6, "쓰기 가능", "9.6초", style="bold_teal")
        s.msg(x6, "ops", "db", "대조")
        # 사후: 야간 복구 검증도 같은 래퍼·옛 키 목록
        x7 = s.X(7, 0.5)
        s.chip("ops", x7, "복구 검증", "통과 8.4초", style="teal")
        s.chip("obs", x7, "V2 유지", "V1 보관")
        s.ref("st", ["† 같은 실행 050413", "c2 · c3 교체 직후", "  변경분: 어느 키로도", "  330초 뒤 실패(137)",
                     "c4 V1 키 · 최신까지:", "  교체 뒤 첫 WAL에서", "  중단 5.9초 (반쪽 없음)",
                     ("orange", "r2 V1 전체 백업 + 옛 키"), ("orange", "목록: 330.3초 실패"),
                     ("orange", "(남은 한계)")], dy=-10)
        for x, t in [(x0, "04:14"), (x1a, "05:05"), (x2, "05:20:11"), (x3b, "05:20:19"), (x5a, "05:31:10"),
                     (x6, "05:32:07"), (x7, "05:38:07")]:
            s.tick(x, t)
        s.save("ad-k-key-rotation")


# ===========================================================================
# 공통 복구 사이클: ①~⑨, 글자 a~k
# ===========================================================================
LETTERS = [("a", "디스크 손실", False), ("b", "주문 전체 삭제", False), ("c", "저장 디스크 1개", False),
           ("d", "저장소 차단", False), ("e", "웹 앱 정지", False), ("f", "DB 서버 정지", False),
           ("g", "매일 복구 검증", False), ("h", "설정 파일", True), ("i", "타임라인 분기", True),
           ("j", "복원 중 S3 단절", True), ("k", "키 교체 뒤", True)]


def _cells():
    cells = copy.deepcopy(_z().CYCLE_CELLS)

    def add(key, letters, text=None):
        t, who, style = cells[key]
        cells[key] = (text or t, (who + " " + letters).strip(), style)
    add(("st", "장애"), "j")
    add(("ops", "장애"), "k", "실수 · 교체")
    add(("db", "격리"), "j")
    add(("bk", "복원"), "j k")
    add(("st", "복원"), "j k")
    add(("db", "재생"), "j k")
    add(("bk", "재생"), "j k")
    add(("db", "검증"), "j k")
    add(("ops", "격리"), "j k")
    add(("ops", "검증"), "j k")
    cells[("ops", "사후")] = ("결과 기록", "a~k", None)
    return cells


def _letters(f, x, y, who, anchor="middle", size=12):
    toks = who.split()
    if not all(len(t.rstrip("†")) == 1 or t == "a~k" for t in toks):
        f.text(x, y, who, size=size, fill=ORANGE if "않음" in who else GREY)
        return
    gap = 4
    if len(toks) > 6:
        size, gap = 10.5, 2
    widths = [0.85 * est(t.rstrip("†"), size) + (0.85 * est("†", size) if t.endswith("†") else 0) for t in toks]
    total = sum(widths) + gap * (len(toks) - 1)
    cx = x - total / 2
    for t, w in zip(toks, widths):
        core = t.rstrip("†")
        f.text(cx, y, core, size=size, fill=GREY, anchor="start")
        if core in ADDED:
            f.line(cx - 0.5, y + 3, cx + 0.85 * est(core, size) + 0.5, y + 3, sw=1.0, stroke=GREY)
        if t.endswith("†"):
            f.text(cx + 0.85 * est(core, size), y, "†", size=size, fill=GREY, anchor="start")
        cx += w + gap


def cycle():
    """cz-cycle에 j·k 글자를 더한 것(단계 낱말과 배치는 그대로)."""
    from paper_parts import part_r3a
    z = _z()
    saved = z.LETTERS, z.CYCLE_CELLS, z.letters
    z.LETTERS, z.CYCLE_CELLS, z.letters = LETTERS, _cells(), _letters
    try:
        part_r3a._redraw(z.FIGS["cz-cycle"], "ad-cycle")
    finally:
        z.LETTERS, z.CYCLE_CELLS, z.letters = saved


# ===========================================================================
# 그림 읽는 법, 시나리오 대응표: 다른 파일의 그림을 글자만 바꿔 다시
# ===========================================================================
J_STEPS = ["장애", "판단", "재생", "장애", "판단", "격리", "복원", "재생", "검증"]
J_LINES = ["장애 → 판단 → 재생(반쪽)", "고친 뒤: 장애 → 판단 →", "격리 → 복원 → 재생 → 검증"]
K_STEPS = ["장애", "복원", "재생", "감지", "판단", "복원", "재생", "검증", "사후"]


def scenario_index():
    from paper_parts import part_r3b
    rows = list(part_r3b.ROWS) + [
        ("j", ("복원 도중", "S3 단절"), True, ("18개 밖", "(12/3 추가)"), "—", J_STEPS,
         ("복구 중 저장소가", "끊겨도 반쪽으로", "올리지 않고 멈춤"),
         ("고치기 전: 반쪽 승격", "고친 뒤: 20.3초 뒤 중단", "최종 손실 0건"), ("REJECT · 5xx 단절", "내려받기 중 300초",),
         "시나리오 B"),
        ("k", ("키 교체 뒤", "복구"), True, ("18개 밖", "(12/3 추가)"), "—", K_STEPS,
         ("교체 전 이력 파일을", "옛 키 목록으로 읽어", "복원"),
         ("V2만: 시작 전 중단", "옛 키 목록: 9.6초", "9109건 일치"), ("교체 전 백업으로", "운영 시점 복구", "(옛 키 직접 필요)"),
         "시나리오 C"),
    ]
    orig_rows, orig_chain = part_r3b.ROWS, part_r3b._chain

    def chain(steps):
        return J_LINES if steps is J_STEPS else orig_chain(steps)
    repl = {
        "작업 이름 B(복원 도중 S3 단절, 트러블슈팅 012)와 C(키 교체 뒤 복구)는 이 절의 흐름도에 넣지 않았다.":
            "j(작업 이름 B, 커밋 3bf61d1, 트러블슈팅 012)와 k(C, 커밋 0a45fe1, 트러블슈팅 013)는 12/3에 더했다.",
        "B는 12/3 커밋(3bf61d1), 결과는 docs/reports/chaos/*-mid-restore-cut-*. C는 진행 중(커밋 전).":
            "결과: docs/reports/chaos/*-mid-restore-cut-*, docs/reports/key-rotation/. 각 경우 1회.",
        "/etc 복원 미검증 ·": "/etc 복원 · 재복구 ·",
        "잘못된 복구 뒤 재복구 미검증": "복원 중 단절 · 키 교체 미검증",
        "추가 h · i": "추가 h ~ k",
    }
    part_r3b.ROWS, part_r3b._chain = rows, chain
    try:
        from paper_parts import part_r3a
        part_r3a._redraw(part_r3b.FIGS["r3b-scenario-index"], "ad-scenario-index", repl)
    finally:
        part_r3b.ROWS, part_r3b._chain = orig_rows, orig_chain


# ===========================================================================
# 4.3~4.9절 그림: 회색 채운 화살표를 진한 실선으로(선 세 가지 약속)
# ===========================================================================
def _ink_mutate(f, drop_texts, rename):
    from paper_parts import part_y
    for n in f.nodes:
        p = n.get("props", {})
        if n.get("type") == "vector" and p.get("endCap") == "triangleArrow" and p.get("stroke") in (GREY, "#666", "#777777"):
            p["stroke"] = INK
    for t in drop_texts:
        for tn in part_y.find_text(f, t):
            bx, by, bw, bh = tn["_bbox"]
            cy = by + bh / 2

            def sample(n):
                if n.get("type") != "vector" or "points" not in n:
                    return False
                return all(bx - 90 <= x <= bx and abs(y - cy) < 10 for x, y in n["points"])
            part_y.drop(f, lambda n: n is tn or sample(n))
    part_y.retext(f, rename)


def _inked(src, stem, drop_texts, rename):
    def run():
        from paper_parts import part_y
        orig = Fig.save

        def save(self, name):
            _ink_mutate(self, drop_texts, rename)
            orig(self, stem)
        Fig.save = save
        try:
            part_y.FIGS[src]()
        finally:
            Fig.save = orig
    return run


INKED = [
    ("request-sequence", "ad-request-sequence", ["응답"], {"요청": "요청 · 결과"}),
    ("backup-sequence", "ad-backup-sequence", ["응답"], {"호출": "호출 · 결과"}),
    ("alert-sequence-1", "ad-alert-sequence-1", ["응답"], {"요청 · 전송": "요청 · 전송 · 결과"}),
    ("rolling-patch-sequence", "ad-rolling-patch-sequence", ["응답"], {"요청": "요청 · 결과"}),
    ("ds-rolling-flow", "ad-ds-rolling-flow", ["멈춤"], {"다음 단계": "다음 단계 · 멈춤"}),
]


# ===========================================================================
# 5.12절: 추가 시나리오 결과(실측, 각 행 1회)
# ===========================================================================
def _axis(f, x0, x1, y, vmax, step, unit):
    sc = (x1 - x0) / vmax
    f.line(x0, y, x1, y, sw=1.0)
    v = 0
    while v <= vmax + 1e-9:
        x = x0 + v * sc
        f.line(x, y, x, y + 4, sw=1.0)
        f.text(x, y + 18, f"{v:g}", size=12, fill=GREY)
        v += step
    f.text(x1, y + 34, unit, size=12, anchor="end" if False else "middle", fill=GREY)
    return sc


def _bar(f, x0, y, w, h, style=None):
    stroke, sw, fill = INK, 1.0, "#ffffff"
    if style == "teal":
        stroke, sw = TEAL, 1.6
    elif style == "orange":
        stroke, sw = ORANGE, 1.6
    elif style == "fill":
        fill = FILL
    f.rect(x0, y, max(w, 1.5), h, rx=0, sw=sw, stroke=stroke, fill=fill)


def r_a_timeline():
    f = Fig(W, 420)
    x0, x1 = 250, 560
    rows = [("1차: 잘못된 T2", "타임라인 지정 없음", 15.0, 12.0, "orange", "T1 전 주문 0건 (틀린 복구)"),
            ("2차: T1", "target_timeline=2", 12.7, 11.2, "teal", "T1 전 203건 손실 0 · 5214건 복귀"),
            ("대조 1차: 잘못된 T2", "latest (024519)", 10.8, 9.0, "orange", "틀린 복구 (같은 절차)"),
            ("대조 2차: T1", "latest (024519)", 10.8, 9.4, "teal", "T1 전 203건 손실 0 · 5519건 복귀")]
    f.text(20, 24, "실행 024158 (타임라인 2 → 3 → 4)과 대조 실행 024519 (4 → 5 → 6). 각 행 1회", size=12, anchor="start",
           fill=GREY)
    y = 52
    sc = (x1 - x0) / 20
    for k, (a, b, stop, down, style, out) in enumerate(rows):
        if k == 2:
            f.line(14, y - 10, 806, y - 10, sw=0.5, stroke=GREY)
        f.text(20, y + 12, a, size=13, anchor="start")
        f.text(20, y + 29, b, size=12, anchor="start", fill=GREY)
        _bar(f, x0, y, stop * sc, 14, style)
        f.text(x0 + stop * sc + 6, y + 12, f"{stop}초", size=12, anchor="start")
        _bar(f, x0, y + 18, down * sc, 14, "fill")
        f.text(x0 + down * sc + 6, y + 30, f"{down}초", size=12, anchor="start", fill=GREY)
        f.text(x1 + 70, y + 22, out, size=12, anchor="start", fill=TEAL if style == "teal" else ORANGE)
        y += 56
    _axis(f, x0, x1, y, 20, 5, "초")
    y += 50
    f.rect(20, y - 11, 22, 13, rx=0, sw=1.0)
    f.text(50, y, "DB를 멈춘 때 → 쓰기 가능 (플레이북 측정)", size=12, anchor="start")
    f.rect(330, y - 11, 22, 13, rx=0, sw=1.0, fill=FILL)
    f.text(360, y, "서비스 중단 (부하의 첫 실패 → 다시 성공)", size=12, anchor="start")
    f.text(20, y + 22, "테두리: 청록 = 맞는 목표로 되돌림, 주황 = 일부러 틀린 목표. 오른쪽 글은 T1 전에 응답받은 주문의 행방",
           size=12, anchor="start", fill=GREY)
    f.h = y + 34
    f.save("ad-r-a-timeline")


def r_b_s3cut():
    f = Fig(W, 520)
    x0, x1 = 236, 556
    vmax = 800
    sc = (x1 - x0) / vmax
    rows = [
        ("재생 중 단절", None),
        ("고치기 전 · 그대로 둠", ("030304", 752.1, "fill", "플레이북 실패 (빈 메시지)", 10.9)),
        ("고치기 전 · 멈춘 것을 끊음", ("034022", 43.3, "orange", "반쪽 승격 · 쓰기 가능 (위험)", 10.4)),
        ("고친 뒤 · 그대로 둠", ("035439", 61.3, "teal", "PG 중단 60.9초 → 실패", 10.3)),
        ("고친 뒤 · 멈춘 것을 끊음", ("035844", 21.9, "teal", "PG 중단 20.3초 → 실패", 10.6)),
        ("백업 내려받기 중 단절", None),
        ("고치기 전", ("040147", 300.1, "fill", "300초 제한에 실패", 9.7)),
        ("고친 뒤", ("040810", 300.1, "fill", "300초 제한에 실패", 10.1)),
    ]
    f.text(20, 24, "차단 → 1차 복구의 결말(초)과 차단을 푼 뒤 같은 명령의 재시도(초). 각 행 1회, 모두 최종 손실 0건",
           size=12, anchor="start", fill=GREY)
    f.text(x1 + 140, 46, "재시도", size=12, fill=GREY)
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
        _bar(f, x0, y + 2, v * sc, 16, style)
        tx = x0 + v * sc + 6
        f.text(tx, y + 15, f"{v}초", size=12, anchor="start")
        f.text(tx + 46 if v < 400 else x0 + 6, y + 31 if v >= 400 else y + 15, out, size=12, anchor="start",
               fill=ORANGE if style == "orange" else (TEAL if style == "teal" else GREY))
        f.text(x1 + 140, y + 15, f"{retry}초", size=12)
        y += 40
    _axis(f, x0, x1, y, vmax, 200, "초")
    y += 50
    f.text(20, y, "막대: 차단 → 1차 복구가 끝난 때(실패 또는 쓰기 가능). 고치기 전 끊은 실행은 끊은 뒤 반쪽 데이터로 쓰기 가능해진 때",
           size=12, anchor="start", fill=GREY)
    f.text(20, y + 18, "테두리: 주황 = 반쪽 승격, 청록 = 래퍼가 복구를 멈춤. 034022의 재시도는 기준점 시각과 타임라인 9를 지정해야 됐다",
           size=12, anchor="start", fill=GREY)
    f.h = y + 30
    f.save("ad-r-b-s3cut")


def r_c_keyrot():
    f = Fig(W, 520)
    x0, x1 = 280, 600
    vmax = 350
    sc = (x1 - x0) / vmax
    rows = [("c1", "V1 · V1 전체 · 교체 전 시점", 8.7, "teal", "복원, 8312건 일치"),
            ("c2", "V2 · 최신(V1 전체 + V2 변경분)", 330.2, "orange", "내려받기 실패 (137)"),
            ("c3", "V1 · 같은 변경분", 330.3, "orange", "내려받기 실패 (137)"),
            ("c4", "V1 · V1 전체 · 최신까지", 5.9, "orange", "교체 뒤 첫 WAL에서 중단"),
            ("c5", "V2 · V2 전체 · 최신까지", 4.1, "orange", "시작 전 중단 (이력 파일)"),
            ("c6", "틀린 키", 330.3, "orange", "내려받기 실패 (137)"),
            ("r1", "(고친 뒤) V2 + 옛 키 목록 · 최신까지", 9.6, "teal", "복원, 9109건 일치"),
            ("r2", "(고친 뒤) V2 + 옛 키 목록 · V1 전체", 330.3, "orange", "내려받기 실패 (남은 한계)")]
    f.text(20, 24, "백업 내려받기 시작 → 쓰기 가능 또는 실패 확정(초). 격리 VM, 각 경우 1회", size=12, anchor="start", fill=GREY)
    y = 46
    for k, (c, cond, v, style, out) in enumerate(rows):
        if k == 6:
            f.line(14, y - 4, 806, y - 4, sw=0.5, stroke=GREY)
            f.text(20, y + 30, "", size=12, anchor="start", fill=GREY)
        f.text(20, y + 14, c, size=13, anchor="start")
        f.text(48, y + 14, cond, size=12, anchor="start")
        _bar(f, x0, y + 2, v * sc, 16, style)
        tx = x0 + v * sc + 6
        f.text(tx, y + 15, f"{v}초", size=12, anchor="start")
        f.text(max(tx + 46, x1 + 50), y + 15, out, size=12, anchor="start", fill=TEAL if style == "teal" else ORANGE)
        y += 30
    _axis(f, x0, x1, y + 4, vmax, 50, "초")
    y += 54
    f.text(20, y, "137: 300초 제한에 보낸 SIGTERM에도 WAL-G가 끝나지 않아 30초 뒤 강제 종료. 틀린 키는 어디서나 'corrupted chunk'로만 나온다",
           size=12, anchor="start", fill=GREY)
    f.text(20, y + 18, "테두리: 청록 = 기준과 일치, 주황 = 복원 안 됨. c4 · c5는 래퍼(트러블슈팅 012)가 멈춰 반쪽으로 올라오지 않았다",
           size=12, anchor="start", fill=GREY)
    f.h = y + 30
    f.save("ad-r-c-keyrot")


def r_d_config():
    f = Fig(W, 400)
    x0, x1 = 200, 520
    vmax = 14
    sc = (x1 - x0) / vmax
    rows = [("lb", "022436", 9.6, 3.9, "19 / 184", "3.6"), ("lb", "022724", 9.6, 3.9, "19 / 183", "3.6"),
            ("db", "023014", 12.2, 6.6, "32 / 196", "6.2"), ("db", "023306", 12.1, 6.4, "31 / 195", "6.0")]
    f.text(20, 24, "파손 → 정상화(Config RTO, 초). 대상마다 2회, 고친 판(트러블슈팅 011 뒤)만", size=12, anchor="start", fill=GREY)
    f.text(x1 + 120, 44, "실패 요청 / 보냄", size=12, fill=GREY)
    f.text(x1 + 230, 44, "실패 구간", size=12, fill=GREY)
    y = 56
    for tgt, run, rto, r2n, fail, gap in rows:
        f.text(20, y + 14, "로드밸런서 설정" if tgt == "lb" else "DB 접속 설정", size=13, anchor="start")
        f.text(130, y + 14, run, size=12, anchor="start", fill=GREY)
        d = rto - r2n
        _bar(f, x0, y + 2, d * sc, 16)
        _bar(f, x0 + d * sc, y + 2, r2n * sc, 16, "orange")
        f.text(x0 + rto * sc + 6, y + 15, f"{rto}초", size=12, anchor="start")
        f.text(x1 + 120, y + 15, fail, size=12)
        f.text(x1 + 230, y + 15, f"{gap}초", size=12)
        y += 32
    _axis(f, x0, x1, y + 4, vmax, 2, "초")
    y += 54
    f.rect(20, y - 11, 22, 13, rx=0, sw=1.0)
    f.text(50, y, "파손 → 재시작: 스크립트가 넣은 운영자 지연(약 5.7초)", size=12, anchor="start")
    f.rect(420, y - 11, 22, 13, rx=0, sw=1.6, stroke=ORANGE)
    f.text(450, y, "재시작 → 정상화: 실제로 멈춘 시간", size=12, anchor="start")
    f.text(20, y + 20, "주황 구간 안에 Restic 복원(1.3~1.4초)과 재기동이 있다. db가 긴 것은 로드밸런서가 웹 두 대를 뺀 뒤 점검 2회를 기다려서다",
           size=12, anchor="start", fill=GREY)
    f.h = y + 32
    f.save("ad-r-d-config")


def extra_why():
    """처음 시나리오가 남긴 빈칸 → 추가 시나리오 → 드러난 문제 → 조치."""
    f = Fig(W, 560)
    cols = [(14, 150, "처음 시나리오가", "남긴 빈칸"), (190, 180, "추가 시나리오", "(12/3)"),
            (400, 196, "드러난 문제", "(트러블슈팅)"), (620, 186, "조치", "")]
    for x, w, a, b in cols:
        f.text(x + w / 2, 22, a, size=13)
        if b:
            f.text(x + w / 2, 40, b, size=12, fill=GREY)
    rows = [
        (("/etc 설정 복원을", "해 본 적 없음"), ("h 설정 파일 파손", "→ Restic 복원"),
         ("010 복원 뒤 HAProxy가", "시작 횟수 제한에 걸림", "011 정상화 시각을 늦게 잼"),
         ("reset-failed 뒤 재시작", "상태 점검을 뒤에서 계속")),
        (("잘못 복구한 뒤", "다시 복구를 안 해 봄"), ("i 틀린 시각으로 복구", "→ 원래 가지로 재복구"),
         ("버려진 갈래의 백업이", "보관 개수를 차지할 수 있음", "처음 집계가 손실 10건으로 잘못 셈"),
         ("플레이북에 target_timeline", "집계 경계를 DB 정지 시각으로", "보관 정리는 안 함")),
        (("복원 도중 저장소가", "끊기는 경우를 안 봄"), ("j 재생 · 내려받기 도중", "S3 차단"),
         ("012 '없다'와 '닿지 못함'을", "구분 못 해 반쪽 승격", "(고치기 전, 손실 2건)"),
         ("restore_command 래퍼 → 126", "승격 위치를 저장소 마지막", "WAL과 비교")),
        (("백업 키를 바꾼 뒤", "복원을 안 해 봄"), ("k 키 V1 → V2 교체 뒤", "경우 8개 복원"),
         ("013 이력 파일이 V1이라", "V2 키만으로 시작 못 함", "(야간 복구 검증도 막혔을 것)"),
         ("옛 키 목록(keyring)", "교체 직후 전체 백업", "V2 유지, V1 약 7일 보관")),
    ]
    y = 58
    for k, (gap, sc, prob, fix) in enumerate(rows):
        h = 70
        node(f, cols[0][0], y, cols[0][1], h, *gap)
        node(f, cols[1][0], y, cols[1][1], h, *sc)
        f.rect(cols[2][0], y, cols[2][1], h, rx=0, sw=1.6, stroke=ORANGE)
        for i, s in enumerate(prob):
            f.text(cols[2][0] + cols[2][1] / 2, y + h / 2 - (len(prob) - 1) * 9 + 4.5 + 18 * i, s, size=12)
        f.rect(cols[3][0], y, cols[3][1], h, rx=0, sw=1.6, stroke=TEAL)
        for i, s in enumerate(fix):
            f.text(cols[3][0] + cols[3][1] / 2, y + h / 2 - (len(fix) - 1) * 9 + 4.5 + 18 * i, s, size=12)
        for (xa, wa, _, _), (xb, _, _, _) in zip(cols[:-1], cols[1:]):
            flow(f, [(xa + wa, y + h / 2), (xb, y + h / 2)])
        y += h + 22
    f.text(20, y + 4, "주황 테두리 = 문제, 청록 테두리 = 조치. 줄의 차례는 실행한 차례(h → i → j → k)다",
           size=12, anchor="start", fill=GREY)
    f.h = y + 16
    f.save("ad-extra-why")


FIGS = {
    "ad-scenario-index": scenario_index,
    "ad-cycle": cycle,
    "ad-i-timeline-branch": i_timeline_branch,
    "ad-j-mid-restore-cut": j_mid_restore_cut,
    "ad-k-key-rotation": k_key_rotation,
    "ad-extra-why": extra_why,
    "ad-r-a-timeline": r_a_timeline,
    "ad-r-b-s3cut": r_b_s3cut,
    "ad-r-c-keyrot": r_c_keyrot,
    "ad-r-d-config": r_d_config,
}
for _src, _stem, _drop, _ren in INKED:
    FIGS[_stem] = _inked(_src, _stem, _drop, _ren)
