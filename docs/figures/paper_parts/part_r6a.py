"""논문용 그림: 학부생 검토(6회차) 반영. 초록~2.3절의 그림. 접두어 r6a-.

6회차 결정을 따른다(3~5회차 약속 그대로).
- 이름: HAProxy :5432 상자는 윗줄 "DB 입구", 아랫줄 "HAProxy :5432". :80 쪽은 "요청 나눔".
  "로드밸런서", "쓰기 길잡이", "주 서버 찾기"는 상자나 줄 이름으로 쓰지 않는다.
- 값은 result.json을 f"{x:.1f}"로 쓰고, 범위에는 어떤 실행들의 범위인지 붙인다.
- 손실·한계는 주황 테두리, 주황 글씨는 재지 않음·확인 안 함, 청록은 채택·안전.

그림 이름
- r6a-sync-async   r5a-sync-async의 (c)에 실수 삭제 결과의 범위를 붙임
                   (삭제 전 응답 153건 손실 0 / 삭제 뒤 응답 849건 중 389건 = 설계상 버림 365 + 복구 시작 뒤 24 함께 사라짐)
- r6a-role-names   r5a-role-names의 (c) "로드밸런서" 상자를 "DB 입구 / HAProxy :5432"로
- r6a-tool-map     r5a-tool-map의 HAProxy 상자를 "요청 나눔 / HAProxy :80", "DB 입구 / HAProxy :5432"로

근거
- 실수 삭제: docs/reports/chaos/20261204-035646-accidental-delete/result.json
  (acked_before_boundary 153, lost_acked_orders 0, acked_after_boundary_discarded_by_design 365,
   acked_missing_after_recover_start 24, acked_missing_total 389)
- 대기 서버 322건: 같은 실행의 replica-after-delete.txt. 조회는 DELETE 문이 끝난 뒤 sleep 2(chaos/run-scenario.sh 82~83행).
- 2,600만: docs/reports/replication/size-curve/5gb.json의 rows 26,011,720.
"""
from gen_figures import Fig
from paper_parts.style import GREY, node, cyl, flow, sub
from paper_parts import part_r5a
from paper_parts.part_r5a import W, _lanes, _time
from paper_parts.part_v import two
from paper_parts.part_x import TEAL, ORANGE, cbox, legend_x
from paper_parts.part_r3a import seq


# ---------------------------------------------------------------------------
# 복제: 동기와 비동기(개념도). (a)(b)는 r5a 그대로, (c)에 실수 삭제 결과의 범위를 붙인다
# ---------------------------------------------------------------------------
def sync_async():
    f = Fig(W, 1100)
    tx = lambda k: 190 + k * 110   # 시간 칸

    # (a) 동기: 사본까지 적은 뒤 영수증
    y0 = 40
    ya, yp, ys = _lanes(f, y0, "a", "")
    flow(f, [(tx(0), ya + 4), (tx(0), yp - 4)], "주문", at=(tx(0) + 26, ya + 34))
    seq(f, tx(0) - 16, (ya + yp) / 2, 1)
    f.rect(tx(1) - 40, yp - 13, 80, 26, rx=0, sw=1.0)
    f.text(tx(1), yp + 4.5, "WAL에 적음", size=12)
    flow(f, [(tx(2), yp + 4), (tx(2), ys - 4)], "WAL 사본", at=(tx(2) + 36, (yp + ys) / 2 + 4))
    seq(f, tx(2) - 16, (yp + ys) / 2, 2)
    flow(f, [(tx(3), ys - 4), (tx(3), yp + 4)], "받았음", at=(tx(3) + 30, (yp + ys) / 2 + 4))
    seq(f, tx(3) - 16, (yp + ys) / 2, 3)
    flow(f, [(tx(4), yp - 4), (tx(4), ya + 4)], "영수증", at=(tx(4) + 30, (ya + yp) / 2 + 4))
    seq(f, tx(4) - 16, (ya + yp) / 2, 4)
    f.line(tx(2), ys - 10, tx(2), ys + 10, sw=2.4)
    f.text(tx(2), ys + 26, "사본에 닿음", size=12)
    f.line(tx(4), ya - 10, tx(4), ya + 10, sw=2.4)
    f.text(tx(4), ya - 16, "응답", size=12)
    cbox(f, 700, yp - 20, 96, 40, TEAL, "12/4부터", "운영 설정")
    _time(f, ys + 40)
    sub(f, W / 2, ys + 66, "a", "동기: 사본까지 적은 뒤 영수증 (사본에 닿음 → 응답)")

    # (b) 비동기: 영수증부터, 사본은 나중에
    y0 = ys + 128
    ya, yp, ys = _lanes(f, y0, "b", "")
    flow(f, [(tx(0), ya + 4), (tx(0), yp - 4)], "주문", at=(tx(0) + 26, ya + 34))
    seq(f, tx(0) - 16, (ya + yp) / 2, 1)
    f.rect(tx(1) - 40, yp - 13, 80, 26, rx=0, sw=1.0)
    f.text(tx(1), yp + 4.5, "WAL에 적음", size=12)
    flow(f, [(tx(2), yp - 4), (tx(2), ya + 4)], "영수증", at=(tx(2) + 30, (ya + yp) / 2 + 4))
    seq(f, tx(2) - 16, (ya + yp) / 2, 2)
    flow(f, [(tx(5), yp + 4), (tx(5), ys - 4)], "WAL 사본", at=(tx(5) + 36, (yp + ys) / 2 + 4))
    seq(f, tx(5) - 16, (yp + ys) / 2, 3)
    f.line(tx(2), ya - 10, tx(2), ya + 10, sw=2.4)
    f.text(tx(2), ya - 16, "응답", size=12)
    f.line(tx(5), ys - 10, tx(5), ys + 10, sw=2.4)
    f.text(tx(5), ys + 26, "사본에 닿음", size=12)
    cbox(f, tx(2) + 14, yp + 14, tx(5) - tx(2) - 50, 34, ORANGE)
    f.text((tx(2) + tx(5) - 36) / 2, yp + 36, "이 사이에 주 서버를 잃으면 사라짐", size=12)
    _time(f, ys + 40)
    sub(f, W / 2, ys + 66, "b", "비동기: 영수증부터, 사본은 나중에 (응답 → 사본에 닿음)")

    # (c) 복제는 백업이 아니다(실행 20261204-035646-accidental-delete)
    y = ys + 122
    node(f, 40, y, 170, 50)
    two(f, 125, y + 25, "주 서버", "주문 전체 지움 (DELETE)")
    node(f, 330, y, 190, 50)
    two(f, 425, y + 25, "대기 서버", "주문 2,600만 → 322건")
    flow(f, [(210, y + 25), (330, y + 25)], "복제", at=(270, y + 18))
    f.text(425, y + 68, "DELETE가 끝난 2초 뒤 조회", size=12, fill=GREY)
    seq(f, 125, y - 12, 1)
    seq(f, 270, y + 42, 2)
    cyl(f, 600, y - 6, 180, 62)
    two(f, 690, y + 28, "백업 저장소", "지우기 전 백업 · WAL")
    flow(f, [(690, y + 56), (690, y + 106), (125, y + 106), (125, y + 50)], "시점 복구: 지우기 직전으로",
         at=(400, y + 100))
    seq(f, 690, y + 82, 3)
    # 되돌린 결과: 두 칸(응답받은 시각이 삭제 전인가 뒤인가)
    ry = y + 144
    f.text(40, ry - 8, "되돌린 결과 (응답받은 주문)", size=12, anchor="start", fill=GREY)
    cbox(f, 40, ry, 300, 50, TEAL, "삭제 전 응답 153건", "손실 0")
    cbox(f, 360, ry, 420, 50, ORANGE, "삭제 뒤 응답 849건 중 389건 · 함께 사라짐", "설계상 버림 365 + 복구 시작 뒤 24")
    f.text(570, ry + 70, "24건이 사라진 까닭: 확인 안 함", size=12, fill=ORANGE)
    sub(f, W / 2, ry + 104, "c", "복제는 실수까지 복제한다. 되돌리는 것은 백업 (5.13절)")

    y = ry + 140
    legend_x(f, 20, y, [("solid", "데이터 · 요청 방향"), ("orange", "손실 · 한계"), ("teal", "채택 · 안전")])
    seq(f, 420, y - 4, 1)
    f.text(434, y, "차례 (부분 그림마다 1부터)", size=12, anchor="start")
    f.line(640, y - 12, 640, y + 2, sw=2.4)
    f.text(650, y, "시점", size=12, anchor="start")
    y += 24
    f.text(20, y, "주황 글씨", size=12, anchor="start", fill=ORANGE)
    f.text(84, y, "확인 안 함", size=12, anchor="start")
    f.h = y + 14
    f.save("r6a-sync-async")


# ---------------------------------------------------------------------------
# 이름만 바꾸는 그림: r5a의 함수를 그대로 쓰고 상자 이름과 파일 이름만 바꾼다
# ---------------------------------------------------------------------------
def _renamed(func, stem, role_map=None, node_map=None):
    """part_r5a의 그리기 함수를 이름표만 바꿔 새 파일 이름으로 그린다."""
    old_role, old_node, old_fig = part_r5a.role, part_r5a.node, part_r5a.Fig

    def role(f, x, y, w, h, top, bottom, **kw):
        top, bottom = (role_map or {}).get((top, bottom), (top, bottom))
        return old_role(f, x, y, w, h, top, bottom, **kw)

    def node(f, x, y, w, h, *lines, **kw):
        lines = (node_map or {}).get(tuple(lines), lines)
        return old_node(f, x, y, w, h, *lines, **kw)

    class Renamed(old_fig):
        def save(self, name):
            super().save(stem)

    part_r5a.role, part_r5a.node, part_r5a.Fig = role, node, Renamed
    try:
        func()
    finally:
        part_r5a.role, part_r5a.node, part_r5a.Fig = old_role, old_node, old_fig


def role_names():
    _renamed(part_r5a.role_names, "r6a-role-names",
             role_map={("로드밸런서", "HAProxy :5432"): ("DB 입구", "HAProxy :5432")})


def tool_map():
    _renamed(part_r5a.tool_map, "r6a-tool-map",
             node_map={("HAProxy :80",): ("요청 나눔", "HAProxy :80"),
                       ("HAProxy :5432",): ("DB 입구", "HAProxy :5432")})


FIGS = {
    "r6a-sync-async": sync_async,
    "r6a-role-names": role_names,
    "r6a-tool-map": tool_map,
}
