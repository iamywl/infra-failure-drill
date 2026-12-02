"""논문용 그림: 재해 복구를 위에서 아래로 푼 개념도와, 망가지는 범위별로 무엇이 남는지를 그린 그림.

둘 다 읽는 값이 없다. 망가지는 범위의 번호는 paper.md 4.5절의 표와 짝이다.
"""
from gen_figures import Fig
from paper_parts.style import GREY, node, cyl, zone, flow, legend

W1 = 400
W = 820


def dr_drill():
    """재해 복구 → 두 가지 질문 → 수단 → 확인하는 두 가지 방법."""
    f = Fig(W1, 372)
    for y, s in ((34, "목적"), (118, "묻는 것"), (202, "수단"), (300, "확인")):
        f.text(8, y, s, size=12, anchor="start", fill=GREY)

    node(f, 130, 10, 190, 40, "재해 복구")
    f.line(225, 50, 225, 68, sw=1.0)
    f.line(135, 68, 315, 68, sw=1.0)
    flow(f, [(135, 68), (135, 92)])
    flow(f, [(315, 68), (315, 92)])
    node(f, 60, 92, 150, 44, "얼마나 잃는가", "RPO")
    node(f, 240, 92, 150, 44, "얼마나 멈추는가", "RTO")

    f.line(135, 136, 135, 156, sw=1.0)
    f.line(315, 136, 315, 156, sw=1.0)
    f.line(135, 156, 315, 156, sw=1.0)
    flow(f, [(225, 156), (225, 174)])
    cyl(f, 130, 174, 190, 50, "전체 백업 + WAL 보관")

    f.line(225, 224, 225, 246, sw=1.0)
    f.line(135, 246, 315, 246, sw=1.0)
    flow(f, [(135, 246), (135, 270)])
    flow(f, [(315, 246), (315, 270)])
    node(f, 60, 270, 150, 58, "복구 훈련", "운영은 그대로", "다른 곳에 복원", shade=True)
    node(f, 240, 270, 150, 58, "장애 주입", "실제로 망가뜨리고", "복구", shade=True)
    legend(f, 60, 360, [("shade", "이 프로젝트가 둘 다 실행")])
    f.save("concept-dr-drill")


def failure_scope():
    """망가지는 범위 ①~⑦과, 그때 남아 있는 것."""
    f = Fig(W, 350)

    def mark(x, y, n):
        f.cross(x, y, r=5)
        f.text(x + 10, y + 5, n, size=13, anchor="start")

    zone(f, 10, 10, 800, 296, "물리 호스트")
    mark(770, 26, "⑦")

    # 운영 DB
    zone(f, 30, 52, 330, 238, "ti-db-1 (운영 DB)")
    mark(320, 68, "⑤")
    node(f, 60, 96, 150, 44, "PostgreSQL")
    mark(226, 130, "①")
    cyl(f, 60, 170, 150, 100, "데이터 디스크", "주문 데이터")
    mark(226, 186, "②")
    mark(226, 258, "③")
    f.line(135, 140, 135, 170, sw=1.0)

    # 백업 저장소
    zone(f, 460, 52, 330, 238, "ti-backup-1 (백업 저장소)")
    mark(750, 68, "⑥")
    node(f, 480, 96, 130, 44, "S3 게이트웨이")
    cyl(f, 480, 170, 130, 100, "전체 백업", "WAL")
    f.line(545, 140, 545, 170, sw=1.0)
    for i in range(3):
        cyl(f, 640 + i * 46, 196, 38, 48, "")
    f.text(705, 186, "저장 디스크 3개", size=12)
    f.line(610, 220, 640, 220, sw=1.0)
    mark(659, 262, "④")

    flow(f, [(210, 106), (480, 106)], "백업 · WAL 보관", at=(410, 101))
    flow(f, [(480, 222), (210, 222)], "복구", at=(410, 217), sw=2.2)

    f.cross(30, 334, r=5)
    f.text(42, 339, "망가지는 곳 ①~⑦", size=12, anchor="start")
    legend(f, 180, 339, [("solid", "평소: 백업"), ("bold", "장애 뒤: 복구")])
    f.save("failure-scope")


def _axis(f, x0, x1, y, label=None):
    flow(f, [(x0, y), (x1, y)])
    if label:
        f.text(x1 - 2, y + 18, label, size=12, anchor="end", fill=GREY)


def metric_absent():
    """지표가 0이 되는 것과 사라지는 것. 개념도이고 측정값이 아니다."""
    f = Fig(W1, 286)
    x0, x1, xf = 70, 380, 220
    for k, (top, tag, title) in enumerate(((16, "a", "DB 프로세스 정지"), (140, "b", "DB 서버 정지"))):
        hi, lo = top + 14, top + 62
        f.line(x0, top, x0, lo, sw=1.0)
        _axis(f, x0, x1, lo, "시간")
        for y, s in ((hi, "1"), (lo, "0")):
            f.line(x0 - 4, y, x0, y, sw=1.0)
            f.text(x0 - 10, y + 4, s, size=12, anchor="end")
        f.text(8, top + 42, "ti_pg_up", size=12, anchor="start", fill=GREY)
        f.line(xf, top, xf, lo + 6, dashed=True, sw=1.0, stroke=GREY)
        f.text(xf, lo + 20, "장애", size=12)
        f.line(x0, hi, xf, hi, sw=2.2)
        if k == 0:
            f.line(xf, hi, xf, lo - 1, sw=2.2)
            f.line(xf, lo - 1, x1 - 20, lo - 1, sw=2.2)
            f.text(300, lo - 12, "값 0", size=13)
        else:
            f.dot(xf, hi, r=3, sw=1.0, fill="#000000")
            f.text(300, hi + 4, "값 없음", size=13)
        f.text((x0 + x1) / 2, lo + 42, f"({tag}) {title}", size=13)
    f.line(30, 274, 54, 274, sw=2.2)
    f.text(60, 278, "수집된 값", size=12, anchor="start")
    f.save("metric-absent")


def drift_coverage():
    """드리프트 점검이 보는 것과 보지 못하는 것."""
    f = Fig(W1, 252)
    cx, sx, rx = 60, 200, 366
    f.text(cx + 50, 20, "코드", size=13)
    f.text(sx + 50, 20, "서버", size=13)
    f.text(rx, 20, "점검", size=13)
    rows = [("설정 A", "설정 A′", False, False, True),
            ("설정 B", "없음", False, True, True),
            ("없음", "설정 C", True, False, False)]
    for i, (code, server, code_empty, server_empty, caught) in enumerate(rows):
        y = 36 + i * 58
        if code_empty:
            f.rect(cx, y, 100, 40, rx=0, sw=1.0, dashed=True, stroke=GREY)
            f.text(cx + 50, y + 25, code, size=13, fill=GREY)
        else:
            f.rect(cx, y, 100, 40, rx=0, sw=1.0)
            f.text(cx + 50, y + 25, code, size=13)
        if server_empty:
            f.rect(sx, y, 100, 40, rx=0, sw=1.0, dashed=True, stroke=GREY)
            f.text(sx + 50, y + 25, server, size=13, fill=GREY)
        else:
            node(f, sx, y, 100, 40, server, shade=not code_empty and True)
        f.text(22, y + 25, "①②③"[i], size=13)
        f.line(cx + 100, y + 20, sx, y + 20, dashed=True, sw=1.0)
        f.dot(rx, y + 20, r=6, sw=1.0, fill="#000000" if caught else "#ffffff")
    y = 236
    f.dot(26, y - 4, r=6, sw=1.0, fill="#000000")
    f.text(38, y, "탐지", size=12, anchor="start")
    f.dot(86, y - 4, r=6, sw=1.0)
    f.text(98, y, "놓침", size=12, anchor="start")
    f.line(150, y - 4, 174, y - 4, dashed=True, sw=1.0)
    f.text(180, y, "비교", size=12, anchor="start")
    f.rect(232, y - 10, 22, 12, rx=0, sw=1.0, dashed=True, stroke=GREY)
    f.text(262, y, "그쪽에 없음", size=12, anchor="start")
    f.save("drift-coverage")


def healthcheck_gap():
    """상태 점검에만 맡길 때 생기는 빈틈과, 미리 비울 때. 개념도이고 간격은 설정값(2초마다, 2번 실패)이다."""
    f = Fig(W1, 300)
    x0, x1 = 30, 380

    def ev(x, y, top, *lines):
        for i, s in enumerate(lines):
            f.text(x, top + i * 16, s, size=12)
        f.line(x, top + (len(lines) - 1) * 16 + 6, x, y, sw=1.0)
        f.dot(x, y, r=3, sw=1.0, fill="#000000")

    # (a) 상태 점검에만 맡김
    ya = 84
    _axis(f, x0, x1, ya, "시간")
    f.rect(120, ya - 7, 150, 14, rx=0, sw=1.0, fill="#e6e6e6")
    ev(120, ya, 22, "① 서버 정지")
    ev(195, ya, 38, "② 점검 실패")
    ev(270, ya, 22, "③ 두 번째 실패", "분배에서 제외")
    f.text((x0 + x1) / 2, ya + 44, "(a) 상태 점검에만 맡김", size=13)

    # (b) 미리 비움
    yb = 218
    _axis(f, x0, x1, yb, "시간")
    f.rect(80, yb - 7, 110, 14, rx=0, sw=1.0)
    ev(80, yb, 156, "④ 비우기")
    ev(190, yb, 172, "⑤ 처리 중 요청 0")
    ev(250, yb, 156, "⑥ 서버 정지")
    f.text((x0 + x1) / 2, yb + 44, "(b) 미리 비움", size=13)

    legend(f, 30, 290, [("shade", "요청이 실패할 수 있는 구간")])
    f.rect(262, 280, 22, 12, rx=0, sw=1.0)
    f.text(292, 290, "새 요청만 멈춤", size=12, anchor="start")
    f.save("healthcheck-gap")


FIGS = {"concept-dr-drill": dr_drill, "failure-scope": failure_scope, "metric-absent": metric_absent,
        "drift-coverage": drift_coverage, "healthcheck-gap": healthcheck_gap}
