"""단계 문서 3단계(복구 검증과 장애 주입)의 도해. 접두어 st3-.

표로 적던 것(구성 요소, 바꾼 운영 설정, 결정, 검증, 겪은 문제, 12/2 재측정, 한계)을
이름표만 쓰는 도해와 축 있는 그래프로 바꾼 것이다. 설명은 docs/stages/03-restore-verification.md의 캡션이 맡는다.

읽는 값(손으로 옮겼다. 결과 파일이 바뀌어도 따라 바뀌지 않는다):
- st3-verify-runs: docs/reports/restore-verify/20261201-{100807,101157,105729,113204}.md의 구간별 시간
- st3-delete-loss: docs/reports/chaos/20261201-102059-accidental-delete, 20261202-021248-accidental-delete와
  paper.md 부록 E.4의 재계산(12/1: 5·2·7건, 12/2: 0·0·9건)
"""
import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, cyl, actor, doc, diamond, zone, flow, blocked, legend, sub

W = 820
W1 = 400


def tw(s, size=13):
    return gf.text_width(s, size)


def _head(f, cols, y=20):
    for x, s in cols:
        f.text(x, y, s, size=13, fill=GREY)


def _xaxis(f, x0, x1, y, vmax, step, unit, top=None):
    f.line(x0, y, x1, y, sw=1.0)
    if top is not None:
        f.line(x0, top, x0, y, sw=1.0)
    v = 0
    while v <= vmax + 1e-9:
        x = x0 + v * (x1 - x0) / vmax
        f.line(x, y, x, y + 4, sw=1.0)
        f.text(x, y + 18, f"{v:g}", size=12)
        v += step
    if unit:
        f.text(x1 + 14, y + 18, unit, size=12, anchor="start", fill=GREY)


def _box_key(f, x, y, items):
    """상자 범례. items: [("white"|"shade"|"black"|"dashed", 글)]."""
    for kind, text in items:
        fill = {"shade": FILL, "black": INK}.get(kind, "#ffffff")
        f.rect(x, y - 10, 22, 12, rx=0, sw=1.0, dashed=kind == "dashed", fill=fill)
        f.text(x + 30, y, text, size=12, anchor="start")
        x += 30 + tw(text, 12) + 24
    return x


# ---------------------------------------------------------------------------
# 2. 구성: 도구마다 건드리는 곳과 남기는 결과
# ---------------------------------------------------------------------------
def tools_targets():
    f = Fig(W, 482)
    cx = (30, 250, 470, 640)   # 도구, 대상, 판정·계산, 결과
    cw = (170, 170, 130, 160)
    _head(f, [(cx[0] + cw[0] / 2, "도구"), (cx[1] + cw[1] / 2, "건드리는 곳"),
              (cx[2] + cw[2] / 2, "판정 · 계산"), (cx[3] + cw[3] / 2, "결과 파일")])
    h = 44
    # 0행: 야간 타이머, 복구용 이미지
    y0 = 36
    node(f, cx[0], y0, cw[0], h, "야간 타이머", "04:30 KST")
    cyl(f, cx[1], y0, cw[1], h, "복구용 이미지")
    # 1행: 복구 검증
    y1 = 108
    doc(f, cx[0], y1, cw[0], h, "restore-verify.sh")
    node(f, cx[1], y1, cw[1], h, "격리 VM", "ti-restore-1")
    diamond(f, cx[2] + cw[2] / 2, y1 + h / 2, cw[2], 52, "판정")
    doc(f, cx[3], y1, cw[3], h, "reports/", "restore-verify")
    flow(f, [(cx[0] + cw[0] / 2, y0 + h), (cx[0] + cw[0] / 2, y1)], dashed=True)
    flow(f, [(cx[1] + cw[1] / 2, y0 + h), (cx[1] + cw[1] / 2, y1)], dashed=True)
    flow(f, [(cx[0] + cw[0], y1 + h / 2), (cx[1], y1 + h / 2)])
    flow(f, [(cx[1] + cw[1], y1 + h / 2), (cx[2], y1 + h / 2)])
    flow(f, [(cx[2] + cw[2], y1 + h / 2), (cx[3], y1 + h / 2)])
    # 2행: 장애 주입
    y2 = 192
    doc(f, cx[0], y2, cw[0], h, "run-scenario.sh", "run-batch.sh")
    cyl(f, cx[1], y2, cw[1], h + 70, "운영 DB", "ti-db-1")
    node(f, cx[2], y2, cw[2], h, "손실 · RPO · RTO", "계산")
    doc(f, cx[3], y2, cw[3], h, "reports/chaos")
    flow(f, [(cx[0] + cw[0], y2 + h / 2), (cx[1], y2 + h / 2)])
    flow(f, [(cx[1] + cw[1], y2 + h / 2), (cx[2], y2 + h / 2)])
    flow(f, [(cx[2] + cw[2], y2 + h / 2), (cx[3], y2 + h / 2)])
    # 3행: 운영 DB 복구 플레이북
    y3 = 260
    doc(f, cx[0], y3, cw[0], h, "pitr-restore.yml")
    flow(f, [(cx[0] + cw[0] / 2 - 40, y2 + h), (cx[0] + cw[0] / 2 - 40, y3)], dashed=True)
    flow(f, [(cx[0] + cw[0], y3 + h / 2), (cx[1], y3 + h / 2)])
    # 운영 DB도 복구 검증의 표식 대상
    flow(f, [(cx[0] + cw[0] - 20, y1 + h), (cx[0] + cw[0] - 20, y1 + h + 18), (cx[1] + 40, y1 + h + 18),
             (cx[1] + 40, y2 + 2)])
    f.label((cx[0] + cw[0] - 20 + cx[1] + 40) / 2, y1 + h + 22, "표식", size=12)
    # 4·5행: 저장소 장애
    y4, y5 = 344, 404
    doc(f, cx[0], y4, cw[0], h, "osd-failure.sh")
    cyl(f, cx[1], y4, cw[1], h, "Ceph OSD 3개")
    doc(f, cx[0], y5, cw[0], h, "backup-failure.sh")
    node(f, cx[1], y5, cw[1], h, "DB → 저장소", "연결")
    doc(f, cx[3], y4 + 30, cw[3], h, "reports/storage")
    flow(f, [(cx[0] + cw[0], y4 + h / 2), (cx[1], y4 + h / 2)])
    flow(f, [(cx[0] + cw[0], y5 + h / 2), (cx[1], y5 + h / 2)])
    flow(f, [(cx[1] + cw[1], y4 + h / 2), (cx[3] - 40, y4 + h / 2), (cx[3] - 40, y4 + 30 + h / 2 - 8),
             (cx[3], y4 + 30 + h / 2 - 8)])
    flow(f, [(cx[1] + cw[1], y5 + h / 2), (cx[3] - 40, y5 + h / 2), (cx[3] - 40, y4 + 30 + h / 2 + 8),
             (cx[3], y4 + 30 + h / 2 + 8)])
    legend(f, 30, 476, [("solid", "실행 · 기록"), ("dashed", "시작 · 호출 · 이미지 사용")])
    f.save("st3-tools-targets")


# ---------------------------------------------------------------------------
# 2. 구성: 이 단계에서 바꾼 운영 설정
# ---------------------------------------------------------------------------
def settings_change():
    rows = [
        (("WAL 보관 주기",), ("60초",), ("10초",), ("측정 RPO",)),
        (("시작 직후", "체크포인트"), ("없음",), ("ti-pg-wake-", "checkpointer"), ("005",)),
        (("백업 · 내려받기", "제한 시간"), ("없음",), ("각 300초",), ("006",)),
        (("make smoke",), ("서비스만",), ("백업 종료 코드와", "나이도 확인"), ("멈춘 백업",)),
    ]
    h, step = 44, 56
    f = Fig(W, 36 + len(rows) * step + 30)
    xs, ws = (20, 240, 470, 690), (180, 150, 180, 110)
    _head(f, [(xs[0] + ws[0] / 2, "설정"), (xs[1] + ws[1] / 2, "이전"), (xs[2] + ws[2] / 2, "지금"),
              (xs[3] + ws[3] / 2, "계기")])
    for i, (a, b, c, d) in enumerate(rows):
        y = 34 + i * step
        node(f, xs[0], y, ws[0], h, *a)
        node(f, xs[1], y, ws[1], h, *b, dashed=True)
        node(f, xs[2], y, ws[2], h, *c)
        f.line(xs[0] + ws[0], y + h / 2, xs[1], y + h / 2, dashed=True, sw=1.0, stroke=GREY)
        flow(f, [(xs[1] + ws[1], y + h / 2), (xs[2], y + h / 2)])
        f.text(xs[3] + ws[3] / 2, y + h / 2 + 5, d[0], size=13, fill=GREY)
    _box_key(f, 20, f.h - 10, [("dashed", "이전 값"), ("white", "지금 값")])
    f.save("st3-settings-change")


# ---------------------------------------------------------------------------
# 3. 결정과 근거: 지키려는 것별로 택한 것과 택하지 않은 것
# ---------------------------------------------------------------------------
def decisions():
    groups = [
        ("운영과 분리", [
            (("매번 새 격리 VM",), ("운영 DB 서버의", "임시 디렉터리")),
            (("SSH 역방향 포트 전달",), ("격리망 라우팅 규칙",)),
            (("읽기 전용 S3 계정",), ("운영 백업 계정",)),
        ]),
        ("검증의 검증", [
            (("표식 삽입 · WAL 강제 전환",), ("백업 파일이", "풀리는지만")),
            (("판정은 리포트 생성기 한 곳",), ("플레이북 failed_when",)),
            (("INJECT_FAULT로 속여 보기",), ("통과만 확인",)),
        ]),
        ("측정의 신뢰", [
            (("여러 번 · 무작위 장애 시점",), ("한 번 측정",)),
            (("DB 서버 시각",), ("호스트 시각",)),
            (("응답받은 주문 기준 손실",), ("DB 행 수 비교",)),
        ]),
        ("실패의 기록", [
            (("시작 직후 체크포인트 한 번",), ("checkpoint_timeout", "단축")),
            (("백업 제한 시간",), ("도구의 재시도",)),
        ]),
    ]
    h, step, ghead, ggap = 40, 48, 28, 12
    H = 34 + sum(ghead + len(r) * step + ggap for _, r in groups) + 30
    f = Fig(W, H)
    xa, wa, xb, wb = 40, 300, 480, 280
    _head(f, [(xa + wa / 2, "택한 것"), (xb + wb / 2, "택하지 않은 것")])
    y = 34
    for name, rows in groups:
        gh = ghead + len(rows) * step - (step - h) + 10
        zone(f, 12, y, 796, gh, name)
        yy = y + ghead
        for a, b in rows:
            node(f, xa, yy, wa, h, *a)
            node(f, xb, yy, wb, h, *b, dashed=True)
            blocked(f, [(xa + wa, yy + h / 2), (xb - 8, yy + h / 2)])
            yy += step
        y += gh + ggap
    x = _box_key(f, 12, H - 12, [("white", "택한 것"), ("dashed", "택하지 않은 것")])
    legend(f, x, H - 12, [("blocked", "대안을 버림")])
    f.save("st3-decisions")


# ---------------------------------------------------------------------------
# 4. 검증: 복구 검증 정상 실행 4회의 구간별 시간
# ---------------------------------------------------------------------------
RUNS = [  # (실행, 주문 수, 파이프라인 전체, VM 부팅 뒤 접속까지, 복원 시작~쓰기 가능)
    ("20261201-100807", "9건", 62.4, None, 10.4),
    ("20261201-101157", "9건", 62.5, 46.1, 10.1),
    ("20261201-105729", "5,835건", 63.2, 46.3, 10.5),
    ("20261201-113204", "5,836건", 32.3, 14.3, 11.5),
]


def verify_runs():
    lx, ax0, ax1 = 20, 220, 740
    vmax = 70
    X = lambda t: ax0 + t * (ax1 - ax0) / vmax
    bh, bg, gg = 9, 6, 20
    top = 14
    gh = 3 * bh + 2 * bg
    axis = top + len(RUNS) * (gh + gg)
    f = Fig(W, axis + 62)
    for i, (rid, n, total, boot, rest) in enumerate(RUNS):
        y = top + i * (gh + gg)
        f.text(lx, y + gh / 2 - 2, rid, size=13, anchor="start")
        f.text(lx, y + gh / 2 + 15, f"주문 {n}", size=12, anchor="start", fill=GREY)
        for j, (v, fill) in enumerate(((total, "#ffffff"), (boot, FILL), (rest, INK))):
            by = y + j * (bh + bg)
            if v is None:
                f.text(ax0 + 6, by + bh - 1, "기록 없음", size=12, anchor="start", fill=GREY)
                continue
            f.rect(ax0, by, X(v) - ax0, bh, rx=0, sw=1.0, fill=fill)
            f.text(X(v) + 6, by + bh, f"{v:g}", size=12, anchor="start")
    _xaxis(f, ax0, ax1, axis, vmax, 10, "초", top=top - 4)
    _box_key(f, lx, axis + 52, [("white", "파이프라인 전체"), ("shade", "VM 부팅 뒤 접속까지"),
                                ("black", "복원 시작 ~ 쓰기 가능")])
    f.save("st3-verify-runs")


# ---------------------------------------------------------------------------
# 4. 검증: 검증기를 속인 시험
# ---------------------------------------------------------------------------
def fault_tests():
    checks = [("표식", "복원"), ("건수", "일치"), ("내용", "일치"), ("행", "무결성"), ("물리", "구조"), ("운영 백업", "보호")]
    x0, step = 230, 72
    xj = 700
    f = Fig(W, 272)
    for i, (a, b) in enumerate(checks):
        f.text(x0 + i * step, 22, a, size=12, fill=GREY)
        f.text(x0 + i * step, 40, b, size=12, fill=GREY)
    f.text(xj, 31, "판정", size=13, fill=GREY)
    rows = [
        ("정상 (4회)", [0] * 6, "종료 코드 0", False),
        ("INJECT_FAULT", None, None, None),
        ("tamper_row", [0, 0, 1, 1, 0, 0], "종료 코드 1", True),
        ("wrong_key", "stuck", "직접 중단", True),
    ]
    y = 74
    for name, marks, judge, bad in rows:
        if marks is None:
            f.text(20, y + 4, name, size=12, anchor="start", fill=GREY)
            y += 26
            continue
        f.text(20, y + 5, name, size=13, anchor="start")
        if marks == "stuck":
            f.rect(x0 - 26, y - 16, 5 * step + 52, 32, rx=0, sw=1.0, fill=FILL)
            f.text(x0 + 2.5 * step, y + 5, "복원 안 됨 · 재시도로 멈춤", size=13)
        else:
            for i, m in enumerate(marks):
                f.dot(x0 + i * step, y, r=7, sw=1.0, fill=INK if m else "#ffffff")
        node(f, xj - 60, y - 16, 120, 32, judge, shade=bad)
        y += 54
    yl = 262
    f.dot(25, yl - 4, r=6, sw=1.0)
    f.text(37, yl, "일치", size=12, anchor="start")
    f.dot(95, yl - 4, r=6, sw=1.0, fill=INK)
    f.text(107, yl, "불일치", size=12, anchor="start")
    _box_key(f, 180, yl, [("shade", "실패로 끝남")])
    f.save("st3-fault-tests")


# ---------------------------------------------------------------------------
# 4. 검증 · 12/2 재측정: 주문 전체 삭제 시나리오에서 응답받고 사라진 주문
# ---------------------------------------------------------------------------
DELETE = [("12/1 실행", (5, 2, 7)), ("12/2 재측정", (0, 0, 9))]


def delete_loss():
    f = Fig(W, 330)
    # (a) 구간: 간격은 실제 비율이 아니다
    xs = (120, 300, 440, 640)
    names = ("목표 시각", "삭제", "복구 시작", "DB 정지")
    fills = (INK, FILL, "#ffffff")
    ya = 64
    f.line(60, ya, 760, ya, sw=1.0)
    for x, s in zip(xs, names):
        f.line(x, ya - 22, x, ya + 6, sw=1.0)
        f.text(x, ya - 30, s, size=13)
    for i in range(3):
        f.rect(xs[i] + 4, ya + 12, xs[i + 1] - xs[i] - 8, 14, rx=0, sw=1.0, fill=fills[i])
    sub(f, 410, ya + 58, "a", "사라진 주문을 나눈 구간(간격은 실제 비율 아님)")
    # (b) 건수
    lx, ax0, ax1 = 20, 220, 680
    vmax = 16
    X = lambda t: ax0 + t * (ax1 - ax0) / vmax
    top = 158
    row = 34
    for i, (name, parts) in enumerate(DELETE):
        cy = top + i * row + row / 2
        f.text(lx, cy + 5, name, size=13, anchor="start")
        acc = 0
        for v, fill in zip(parts, fills):
            if v:
                f.rect(X(acc), cy - 8, X(acc + v) - X(acc), 16, rx=0, sw=1.0, fill=fill)
            acc += v
        f.text(X(acc) + 8, cy + 5, f"계 {acc}", size=12, anchor="start")
    axis = top + len(DELETE) * row + 6
    _xaxis(f, ax0, ax1, axis, vmax, 2, "건", top=top)
    sub(f, (ax0 + ax1) / 2, axis + 42, "b", "응답받고 사라진 주문")
    _box_key(f, lx, axis + 74, [("black", "목표 시각 ~ 삭제"), ("shade", "삭제 ~ 복구 시작"),
                                ("white", "복구 시작 ~ DB 정지")])
    f.h = axis + 84
    f.save("st3-delete-loss")


# ---------------------------------------------------------------------------
# 4. 검증: 저장소 장애 두 가지의 경로
# ---------------------------------------------------------------------------
def storage_paths():
    f = Fig(W, 430)
    # (a) OSD 1개 강제 종료
    w, gap, x0, ya, h = 106, 28, 14, 20, 44
    xs = [x0 + i * (w + gap) for i in range(6)]
    labels = [("osd.1", "강제 종료"), ("down",), ("2/3 상태",), ("자동 재기동", "없음"), ("reload",), ("HEALTH_OK",)]
    for i, (x, lab) in enumerate(zip(xs, labels)):
        node(f, x, ya, w, h, *lab)
        if i:
            flow(f, [(xs[i - 1] + w, ya + h / 2), (x, ya + h / 2)])
    zx, zw = xs[1] - 10, xs[3] + w - xs[1] + 20
    zone(f, zx, ya + h + 30, zw, 66, "2/3 상태에서 통과")
    for i, s in enumerate(("변경분 백업", "파일 백업", "복구 검증")):
        node(f, zx + 12 + i * 120, ya + h + 54, 108, 32, s)
    flow(f, [(xs[2] + w / 2, ya + h), (xs[2] + w / 2, ya + h + 30)])
    sub(f, 410, ya + h + 130, "a", "저장 디스크(OSD) 1개 강제 종료")
    # (b) DB 서버 → 저장소 연결 차단
    yb = 212
    h2, st = 38, 52
    node(f, 14, yb + st - 4, 110, h2 + 8, "저장소", "연결 차단")
    c1x, c2x, c3x, c4x = 160, 316, 500, 646
    rows = [("변경분 백업", ("종료 코드 124", "제한 시간"), False),
            ("파일 백업", ("종료 코드 1",), False),
            ("WAL 보관", ("대기 2개", "failed_count 0"), True)]
    for i, (a, b, sh) in enumerate(rows):
        y = yb + i * st
        node(f, c1x, y, 120, h2, a)
        node(f, c2x, y, 150, h2, *b, shade=sh)
        flow(f, [(124, yb + st + h2 / 2), (142, yb + st + h2 / 2), (142, y + h2 / 2), (c1x, y + h2 / 2)])
        flow(f, [(c1x + 120, y + h2 / 2), (c2x, y + h2 / 2)])
    # 위 두 줄: 유닛 실패와 보관 정리 건너뜀
    my = yb + (st + h2) / 2
    node(f, c3x, my - h2 / 2, 110, h2, "유닛 failed")
    node(f, c4x, my - h2 / 2, 160, h2, "오래된 백업", "삭제 건너뜀")
    for i in range(2):
        y = yb + i * st + h2 / 2
        flow(f, [(c2x + 150, y), (c3x - 16, y), (c3x - 16, my), (c3x, my)])
    flow(f, [(c3x + 110, my), (c4x, my)])
    # 아래 줄: 차단 해제 뒤
    y = yb + 2 * st
    node(f, c3x, y, 110, h2, "차단 해제")
    node(f, c4x, y, 160, h2, "밀린 WAL 업로드", "백업 재실행 성공")
    flow(f, [(c2x + 150, y + h2 / 2), (c3x, y + h2 / 2)], dashed=True)
    flow(f, [(c3x + 110, y + h2 / 2), (c4x, y + h2 / 2)])
    sub(f, 410, yb + 3 * st + 22, "b", "DB 서버 → 저장소 연결 차단")
    yl = 422
    x = legend(f, 14, yl, [("solid", "경과"), ("dashed", "사람이 되돌림")])
    _box_key(f, 260, yl, [("shade", "종료 코드 · 실패 횟수로 안 보임")])
    f.save("st3-storage-paths")


# ---------------------------------------------------------------------------
# 5. 겪은 문제: 드러난 곳, 증상, 조치
# ---------------------------------------------------------------------------
def problems():
    rows = [
        ("003", ("복구용 이미지 빌드",), ("패키지 받기 실패",), ("빌드 때 eth0 직접 켬",), True),
        ("004", ("운영 DB 시점 복구",), ("목표 시각 형식 오류", "DB 기동 실패"), ("설정용 형식 변환",), True),
        ("005", ("장애 주입 측정",), ("주기 단축 뒤", "손실 증가"), ("시작 직후", "체크포인트 한 번"), True),
        ("006", ("백업 · 틀린 키",), ("실패 없이 멈춤",), ("제한 시간 300초",), True),
        ("", ("검증기 내용 일치",), ("수량을 바꿔도 통과",), ("요약값에", "id · 품목 · 수량"), False),
        ("", ("측정 방법",), ("우연한 손실 0건", "호스트 시각"), ("여러 번 측정", "DB 서버 시각"), False),
        ("", ("복구 플레이북",), ("시작 때", "이전 디렉터리 삭제"), ("성공 뒤에 삭제",), False),
    ]
    h, step = 44, 54
    H = 34 + len(rows) * step + 30
    f = Fig(W, H)
    xs, ws = (60, 260, 520), (170, 200, 200)
    _head(f, [(28, "기록"), (xs[0] + ws[0] / 2, "드러난 곳"), (xs[1] + ws[1] / 2, "증상"), (xs[2] + ws[2] / 2, "조치")])
    for i, (num, a, b, c, ts) in enumerate(rows):
        y = 34 + i * step
        f.text(28, y + h / 2 + 5, num, size=13)
        node(f, xs[0], y, ws[0], h, *a)
        node(f, xs[1], y, ws[1], h, *b, shade=ts)
        node(f, xs[2], y, ws[2], h, *c)
        flow(f, [(xs[0] + ws[0], y + h / 2), (xs[1], y + h / 2)])
        flow(f, [(xs[1] + ws[1], y + h / 2), (xs[2], y + h / 2)])
    _box_key(f, 20, H - 10, [("shade", "트러블슈팅 기록(003~006)"), ("white", "이 문서에만 기록")])
    f.save("st3-problems")


# ---------------------------------------------------------------------------
# 12/2 감사 뒤 정정: 결함, 고친 것, 다시 확인한 것
# ---------------------------------------------------------------------------
def audit_fixes():
    rows = [
        (("삭제 목표 시각이", "삭제보다 앞섬"), ("한 접속에서", "시각 기록 직후 삭제"), ("목표 시각 전", "손실 없음"), False),
        (("리포트가 경계 전", "손실만 셈"), ("응답받고 사라진 주문", "전체와 구간 출력"), ("사라진 주문", "모두 복구 시작 뒤"), False),
        (("플레이북이 DB 정지 뒤", "입력 검사"), ("DB 정지 전에", "형식 · 날짜 · 백업 검사"), ("잘못된 입력 거부", "DB 그대로"), False),
        (("OSD 결과 파일과", "스크립트 불일치"), ("지금 스크립트로", "재실행"), ("HEALTH_OK", "회복 재확인"), False),
        (("부하 생성기의", "차례 전송"), ("정해진 시각에", "전송"), ("12/1 디스크 손실", "다시 재지 않음"), True),
        (("빈 테이블에서", "자명한 통과"), ("리포트 경고",), ("경고 출력 확인",), False),
    ]
    h, step = 44, 54
    H = 34 + len(rows) * step + 30
    f = Fig(W, H)
    xs, ws = (20, 290, 570), (210, 220, 200)
    _head(f, [(xs[0] + ws[0] / 2, "결함"), (xs[1] + ws[1] / 2, "고친 것"), (xs[2] + ws[2] / 2, "다시 확인한 것")])
    for i, (a, b, c, open_) in enumerate(rows):
        y = 34 + i * step
        node(f, xs[0], y, ws[0], h, *a)
        node(f, xs[1], y, ws[1], h, *b)
        node(f, xs[2], y, ws[2], h, *c, shade=open_)
        flow(f, [(xs[0] + ws[0], y + h / 2), (xs[1], y + h / 2)])
        flow(f, [(xs[1] + ws[1], y + h / 2), (xs[2], y + h / 2)])
    _box_key(f, 20, H - 10, [("shade", "고친 뒤 다시 재지 않음")])
    f.save("st3-audit-fixes")


# ---------------------------------------------------------------------------
# 6. 한계: 확인한 범위와 확인하지 않은 것
# ---------------------------------------------------------------------------
def limits():
    rows = [
        ("데이터 규모", ("초당 5건", "주문 수천 건"), ("큰 데이터의", "내려받기 · 재생")),
        ("RTO", ("장애 → 주문 재성공",), ("사람의 감지 · 판단",)),
        ("주기 비교", ("60초 4회 · 10초 6회",), ("같은 무작위 폭",)),
        ("주문 전체 삭제", ("목표 시각을 아는 복구",), ("목표 시각 찾기",)),
        ("틀린 키", ("복원 안 됨",), ("300초에 끊긴 뒤", "실패 종료")),
        ("저장소 장애", ("OSD 1개 프로세스 종료",), ("디스크 손상 · 느려짐", "OSD 2개")),
        ("WAL 보관", ("백업 제한 시간",), ("archive_command", "제한 시간")),
        ("005 원인", ("우회의 효과 측정",), ("PostgreSQL 소스 확인",)),
        ("10초 주기 비용", ("세그먼트 크기", "(인계 기록)"), ("하루 용량 실측",)),
        ("백업 사본", ("Ceph 한 곳 · HTTP",), ("다른 위치 사본 · TLS",)),
    ]
    h, step = 40, 48
    H = 34 + len(rows) * step + 28
    f = Fig(W, H)
    lx, xa, wa, xb, wb = 20, 200, 260, 540, 260
    _head(f, [(xa + wa / 2, "확인한 범위"), (xb + wb / 2, "확인하지 않은 것")])
    for i, (name, a, b) in enumerate(rows):
        y = 34 + i * step
        f.text(lx, y + h / 2 + 5, name, size=13, anchor="start")
        node(f, xa, y, wa, h, *a)
        node(f, xb, y, wb, h, *b, dashed=True)
        f.line(xa + wa, y + h / 2, xb, y + h / 2, dashed=True, sw=1.0, stroke=GREY)
    _box_key(f, lx, H - 10, [("white", "확인함"), ("dashed", "확인하지 않음 · 추정")])
    f.save("st3-limits")


FIGS = {
    "st3-tools-targets": tools_targets,
    "st3-settings-change": settings_change,
    "st3-decisions": decisions,
    "st3-verify-runs": verify_runs,
    "st3-fault-tests": fault_tests,
    "st3-delete-loss": delete_loss,
    "st3-storage-paths": storage_paths,
    "st3-problems": problems,
    "st3-audit-fixes": audit_fixes,
    "st3-limits": limits,
}
