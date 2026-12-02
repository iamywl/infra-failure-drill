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


FIGS = {"concept-dr-drill": dr_drill, "failure-scope": failure_scope}
