"""논문용 그림: 5장(평가)의 도해와 측정값 그래프.

값은 보고서 5장 원문과 docs/reports/ 결과 파일에 적힌 것만 옮긴다. 다시 계산하지 않는다.
- ev-chaos-ranges: docs/reports/chaos/summary.md(5.5절 장애 주입 표)의 최소·중앙·최대와 12/2 재측정
- ev-storage-faults: reports/storage/20261202-022518-osd-failure/result.json,
  reports/storage/20261201-111340-backup-failure/result.json
"""
import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import node, cyl, doc, zone, flow, blocked, legend, sub, INK, GREY, FILL

W = 820
W1 = 400


def tw(s, size=13):
    return gf.text_width(s, size)


def _box_key(f, x, y, items):
    """상자 범례. items: [("white"|"shade"|"dashed", 글)]."""
    for kind, text in items:
        f.rect(x, y - 10, 22, 12, rx=0, sw=1.0, dashed=kind == "dashed",
               fill=FILL if kind == "shade" else "#ffffff")
        f.text(x + 30, y, text, size=12, anchor="start")
        x += 30 + tw(text, 12) + 24


def _marks(f, x, y, items):
    """표식 범례. items: [("dot"|"ring"|"range"|"bar"|"dashline", 글)]."""
    for kind, text in items:
        if kind in ("dot", "ring"):
            f.dot(x + 5, y - 4, r=4.5, sw=1.0, fill=INK if kind == "dot" else "#ffffff")
            used = 10
        elif kind == "range":
            f.line(x, y - 4, x + 24, y - 4, sw=1.0)
            f.line(x, y - 9, x, y + 1, sw=1.0)
            f.line(x + 24, y - 9, x + 24, y + 1, sw=1.0)
            used = 24
        elif kind == "bar":
            f.rect(x, y - 10, 22, 12, rx=0, sw=1.0)
            used = 22
        else:
            f.line(x + 6, y - 12, x + 6, y + 3, dashed=True, sw=1.0)
            used = 12
        f.text(x + used + 7, y, text, size=12, anchor="start")
        x += used + 7 + tw(text, 12) + 24


def _xaxis(f, x0, x1, y, vmax, step, unit, top=None, fmt=str):
    f.line(x0, y, x1, y, sw=1.0)
    if top is not None:
        f.line(x0, top, x0, y, sw=1.0)
    v = 0
    while v <= vmax + 1e-9:
        x = x0 + v * (x1 - x0) / vmax
        f.line(x, y, x, y + 4, sw=1.0)
        f.text(x, y + 18, fmt(v), size=12)
        v += step
    if unit:
        f.text(x1 + 14, y + 18, unit, size=12, anchor="start", fill=GREY)


# ---------------------------------------------------------------------------
# 5.2 실험 시나리오 지도
# ---------------------------------------------------------------------------
SCENARIOS = {
    "R": [("R0", "DB 직접 중지"), ("R1", "정기 복구 검증"), ("R2", "훼손된 복원본"), ("R3", "틀린 암호화 키"),
          ("R4", "데이터 디스크 손실"), ("R5", "주문 전체 삭제"), ("R6", "저장 디스크 1개 장애"), ("R7", "저장소 연결 차단")],
    "A": [("A1", "app-down"), ("A2", "db-down"), ("A3", "osd-down"), ("A4", "s3-block"),
          ("A5", "verify-fail"), ("A6", "app-restart"), ("A7", "DB 서버 정지")],
    "D": [("D1", "설정 어긋남 6종")],
    "P": [("P1", "그냥 재부팅"), ("P2", "미리 비우는 롤링 패치")],
}
NO_PROBLEM = {"A5", "A6"}   # 설계대로 동작
OPEN = {"D1"}               # 드러난 문제를 고치지 못함


def scenario_map():
    f = Fig(W, 300)
    nw, nh, gap = 136, 44, 10

    def put(x, y, code, name):
        node(f, x, y, nw, nh, code, name, shade=code not in NO_PROBLEM and code not in OPEN,
             dashed=code in OPEN)

    zone(f, 10, 10, 310, 250, "복구 R · 5.3 · 5.5절")
    for i, (c, n) in enumerate(SCENARIOS["R"]):
        put(22 + (i // 4) * (nw + 14), 34 + (i % 4) * (nh + gap), c, n)
    zone(f, 330, 10, 310, 250, "알림 A · 5.6 · 5.7 · 5.11절")
    for i, (c, n) in enumerate(SCENARIOS["A"]):
        put(342 + (i // 4) * (nw + 14), 34 + (i % 4) * (nh + gap), c, n)
    zone(f, 650, 10, 160, 80, "설정 D · 5.8절")
    put(662, 34, *SCENARIOS["D"][0])
    zone(f, 650, 100, 160, 160, "패치 P · 5.9절")
    for i, (c, n) in enumerate(SCENARIOS["P"]):
        put(662, 124 + i * (nh + gap), c, n)
    _box_key(f, 14, 288, [("shade", "문제가 드러나 고침"), ("white", "설계대로 동작"), ("dashed", "드러난 문제가 남음")])
    f.save("ev-scenario-map")


# ---------------------------------------------------------------------------
# 5.3 빈 상태 재현의 실행 순서
# ---------------------------------------------------------------------------
def provision_replay():
    f = Fig(W, 214)
    zone(f, 10, 10, 800, 160, "12/2 빈 상태 재현")
    steps = ["make down", "make up", "make check", "make drift", "make restore-verify", "make smoke"]
    widths = [96, 92, 104, 104, 150, 104]
    gap, y0 = 22, 40
    xs = [30]
    for w in widths[:-1]:
        xs.append(xs[-1] + w + gap)
    for i, (x, w, s) in enumerate(zip(xs, widths, steps)):
        node(f, x, y0, w, 40, s, shade=i >= 2)
        if i:
            flow(f, [(xs[i - 1] + widths[i - 1], y0 + 20), (x, y0 + 20)])
    nw = widths[1]
    # make up 안의 마지막 동작 확인
    ux = xs[1] + nw / 2
    flow(f, [(ux, y0 + 40), (ux, 112)], dashed=True)
    node(f, xs[1] - 30, 112, 172, 40, "동작 확인 1개 항목", "실패")
    flow(f, [(xs[1] + 142, 132), (xs[3] - 10, 132)], dashed=True)
    node(f, xs[3] - 10, 112, 150, 40, "수집 대기", "최대 60초")
    flow(f, [(xs[3] + 140, 132), (650, 132)], dashed=True)
    node(f, 650, 112, 146, 40, "빈 상태 재실행", dashed=True)
    _box_key(f, 14, 198, [("shade", "통과"), ("white", "실행 · 고침"), ("dashed", "하지 않음")])
    legend(f, 330, 198, [("solid", "실행 순서"), ("dashed", "실패 뒤 조치")])
    f.save("ev-provision-replay")


# ---------------------------------------------------------------------------
# 5.4 S3 계정 격리의 확인
# ---------------------------------------------------------------------------
def bucket_isolation():
    f = Fig(W1, 268)
    node(f, 8, 38, 76, 40, "walg")
    node(f, 316, 38, 76, 40, "restore", )
    node(f, 316, 178, 76, 40, "restic")
    cyl(f, 156, 30, 88, 58, "pg-backups")
    cyl(f, 156, 170, 88, 58, "file-backups")
    flow(f, [(84, 58), (156, 58)])
    flow(f, [(316, 48), (244, 48)], "읽기 · 목록", at=(280, 41))
    blocked(f, [(316, 70), (252, 70)])
    f.text(284, 92, "쓰기 · 삭제", size=12)
    flow(f, [(316, 198), (244, 198)])
    blocked(f, [(46, 78), (46, 198), (146, 198)])
    blocked(f, [(354, 178), (354, 136), (200, 136), (200, 98)])
    legend(f, 14, 262 - 4, [("solid", "허용"), ("blocked", "AccessDenied")])
    f.save("ev-bucket-isolation")


# ---------------------------------------------------------------------------
# 5.5 장애 주입의 손실 주문과 측정 RTO(최소·중앙·최대)
# ---------------------------------------------------------------------------
LOSS = [("디스크 손실 · 60초 주기 (4회)", (14, 163, 260)),
        ("디스크 손실 · 10초 주기 (6회)", (12, 25, 45))]
RTO = [("디스크 손실 · 60초 주기 (4회)", (11.5, 12.3, 12.7)),
       ("디스크 손실 · 10초 주기 (6회)", (12.2, 12.9, 13.6)),
       ("주문 전체 삭제 · 12/1 (1회)", (9.9,)),
       ("주문 전체 삭제 · 12/2 (1회)", (14.4,))]


def chaos_ranges():
    lx, ax0, ax1, row = 20, 300, 760, 30
    top_a = 14
    axis_a = top_a + len(LOSS) * row + 6
    top_b = axis_a + 76
    axis_b = top_b + len(RTO) * row + 6
    f = Fig(W, axis_b + 82)

    def draw(rows, top, vmax):
        for i, (name, v) in enumerate(rows):
            cy = top + i * row + row / 2
            f.text(lx, cy + 4.5, name, size=13, anchor="start")
            X = lambda t: ax0 + t * (ax1 - ax0) / vmax
            if len(v) == 3:
                f.line(X(v[0]), cy, X(v[2]), cy, sw=1.0)
                for t in (v[0], v[2]):
                    f.line(X(t), cy - 6, X(t), cy + 6, sw=1.0)
                f.dot(X(v[1]), cy, r=4.5, sw=1.0, fill=INK)
            else:
                f.dot(X(v[0]), cy, r=4.5, sw=1.0)

    draw(LOSS, top_a, 300)
    _xaxis(f, ax0, ax1, axis_a, 300, 50, "건", top=top_a)
    sub(f, (ax0 + ax1) / 2, axis_a + 42, "a", "응답받고 잃은 주문")
    draw(RTO, top_b, 16)
    _xaxis(f, ax0, ax1, axis_b, 16, 2, "초", top=top_b)
    sub(f, (ax0 + ax1) / 2, axis_b + 42, "b", "측정 RTO")
    _marks(f, lx, axis_b + 72, [("range", "최소 ~ 최대"), ("dot", "중앙값"), ("ring", "실행 1회")])
    f.save("ev-chaos-ranges")


# ---------------------------------------------------------------------------
# 5.5 저장소 장애 두 가지의 경과 시간
# ---------------------------------------------------------------------------
OSD = [("down 표시까지", 0.8), ("2/3 상태 (종료 → 되살림)", 147.3), ("되살린 뒤 HEALTH_OK까지", 12.3)]
BLOCK = [("파일 백업 실패 (종료 코드 1)", 13), ("변경분 백업 실패 (종료 코드 124)", 300),
         ("차단 해제 뒤 밀린 WAL 업로드", 99.8)]


def storage_faults():
    lx, ax0, ax1, row = 20, 300, 740, 30
    vmax = 350
    top_a = 14
    axis_a = top_a + len(OSD) * row + 6
    top_b = axis_a + 76
    axis_b = top_b + len(BLOCK) * row + 6
    f = Fig(W, axis_b + 82)
    X = lambda t: ax0 + t * (ax1 - ax0) / vmax

    def draw(rows, top):
        for i, (name, v) in enumerate(rows):
            cy = top + i * row + row / 2
            f.text(lx, cy + 4.5, name, size=13, anchor="start")
            f.rect(ax0, cy - 6, max(1.5, X(v) - ax0), 12, rx=0, sw=1.0)
            f.text(X(v) + 6, cy + 4, f"{v:g}", size=12, anchor="start")

    draw(OSD, top_a)
    _xaxis(f, ax0, ax1, axis_a, vmax, 50, "초", top=top_a)
    sub(f, (ax0 + ax1) / 2, axis_a + 42, "a", "저장 디스크(OSD) 1개 강제 종료 · 12/2")
    # 제한 시간 300초
    f.line(X(300), top_b - 6, X(300), axis_b, dashed=True, sw=1.0)
    f.text(X(300) + 6, top_b - 2, "제한 시간", size=12, anchor="start", fill=GREY)
    draw(BLOCK, top_b + 6)
    _xaxis(f, ax0, ax1, axis_b + 6, vmax, 50, "초", top=top_b)
    sub(f, (ax0 + ax1) / 2, axis_b + 48, "b", "DB 서버 → 저장소 연결 차단 · 12/1")
    f.h += 6
    _marks(f, lx, axis_b + 78, [("bar", "경과 시간"), ("dashline", "백업 제한 시간 300초")])
    f.save("ev-storage-faults")


# ---------------------------------------------------------------------------
# 5.10 독립 감사의 입력과 결과
# ---------------------------------------------------------------------------
def audit_map():
    f = Fig(W, 372)
    srcs = [(30, "코드"), (86, "문서"), (142, "결과 파일")]
    for y, s in srcs:
        doc(f, 20, y, 112, 40, s)
    node(f, 20, 198, 112, 40, "실행 중 시스템")
    bus = 166
    for y in [30, 86, 142, 198]:
        f.line(132, y + 20, bus, y + 20, sw=1.0)
    f.line(bus, 50, bus, 218, sw=1.0)
    flow(f, [(bus, 134), (204, 134)])
    node(f, 204, 108, 120, 52, "독립 감사", "영역 4개")
    doc(f, 20, 280, 112, 40, "문서의 결론")
    blocked(f, [(132, 300), (264, 300), (264, 168)])

    # 결과
    bus2 = 350
    flow(f, [(324, 134), (bus2, 134)])
    f.line(bus2, 54, bus2, 300, sw=1.0)
    zone(f, 380, 10, 430, 84, "원자료 · 레포와 일치")
    for i, s in enumerate(["측정값 재계산", "배포 상태", "lint · plan"]):
        node(f, 392 + i * 138, 34, 128, 44, s, shade=True)
    flow(f, [(bus2, 54), (380, 54)])
    zone(f, 380, 108, 430, 140, "결함 13건 · 감사자 등급 높음 없음")
    areas = ["패치 3", "프로비저닝 2", "복구 3", "관측 2", "하드닝 1", "드리프트 1", "위생 1"]
    for i, s in enumerate(areas):
        node(f, 392 + (i % 4) * 103, 134 + (i // 4) * 56, 96, 42, s)
    flow(f, [(bus2, 178), (380, 178)])
    doc(f, 380, 280, 130, 40, "틀린 서술")
    flow(f, [(bus2, 300), (380, 300)])
    node(f, 640, 272, 170, 56, "수정 · 재측정", "5.11절")
    flow(f, [(724, 248), (724, 272)])
    flow(f, [(510, 300), (640, 300)], "정정", at=(575, 294))
    legend(f, 20, 360, [("solid", "대조 · 결과"), ("blocked", "감사자에게 주지 않음")])
    f.save("ev-audit-map")


# ---------------------------------------------------------------------------
# 5.11 감사 뒤 수정과 확인 방법
# ---------------------------------------------------------------------------
# (결함, 영역, 확인 열, 일부 미시험). 열: 0 재현·재측정, 1 값 조회, 2 코드 수정만, 3 고치지 않음
FIXES = [
    ("DB VM 정지 때 원인 알림 없음", "관측", 0, False),
    ("원인 알림 수정의 회귀", "관측", 0, False),
    ("지표가 없으면 조용한 규칙", "관측", 1, True),
    ("Fluent Bit 중복 적재", "관측", 1, True),
    ("롤링 패치 사전 점검", "패치", 0, False),
    ("자동 보안 업데이트의 우회", "패치", 1, False),
    ("재구축으로 사라진 패치", "패치", 0, False),
    ("부하 생성기의 차례 전송", "패치", 0, False),
    ("삭제 시나리오의 목표 시각", "복구", 0, False),
    ("복구 입력 검사의 순서", "복구", 0, False),
    ("OSD 결과 파일 불일치", "복구", 0, False),
    ("빈 테이블의 자명한 통과", "복구", 0, False),
    ("eth0 하드닝 부분 적용", "하드닝", 1, False),
    ("드리프트 훈련 중단 뒤 잔존", "드리프트", 2, True),
    ("make check 거짓 통과", "프로비저닝", 0, False),
    ("이미지 체크섬 재검증", "프로비저닝", 0, True),
    ("._* 파일", "위생", 1, False),
    ("초기 결과 파일 4개의 이력", "복구", 3, False),
    ("서버 4대의 보안 갱신 대기", "패치", 3, False),
]


def fix_matrix():
    x0, x1 = 6, 814
    cols = [500, 590, 680, 770]
    top, head_h, row_h = 8, 46, 28
    bottom = top + head_h + row_h * len(FIXES)
    f = Fig(W, bottom + 36)
    f.text(14, top + 27, "결함", size=13, anchor="start")
    f.text(300, top + 27, "영역", size=13, anchor="start")
    for cx, (a, b) in zip(cols, [("재현", "재측정"), ("값", "조회"), ("코드", "수정만"), ("고치지", "않음")]):
        f.text(cx, top + 18, a, size=13)
        f.text(cx, top + 36, b, size=13)
    for i, (name, area, col, partial) in enumerate(FIXES):
        y = top + head_h + i * row_h
        if partial:
            f.rect(x0, y, x1 - x0, row_h, rx=0, sw=1.0, stroke="none", fill=FILL)
        f.text(14, y + 19, name, size=13, anchor="start")
        f.text(300, y + 19, area, size=12, anchor="start", fill=GREY)
        f.dot(cols[col], y + row_h / 2, r=5.5, sw=1.0, fill=INK if col < 3 else "#ffffff")
    sep = top + head_h + row_h * 17
    for y in (top, top + head_h, bottom):
        f.line(x0, y, x1, y, sw=1.0)
    f.line(x0, sep, x1, sep, sw=1.0, stroke=GREY)
    _box_key(f, 14, bottom + 26, [("shade", "일부를 시험하지 않음")])
    _marks(f, 200, bottom + 26, [("dot", "고침 · 확인 방법"), ("ring", "고치지 않음")])
    f.save("ev-fix-matrix")


FIGS = {
    "ev-scenario-map": scenario_map,
    "ev-provision-replay": provision_replay,
    "ev-bucket-isolation": bucket_isolation,
    "ev-chaos-ranges": chaos_ranges,
    "ev-storage-faults": storage_faults,
    "ev-audit-map": audit_map,
    "ev-fix-matrix": fix_matrix,
}
