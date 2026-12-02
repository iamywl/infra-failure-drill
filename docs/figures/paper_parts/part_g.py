"""논문용 그림: 네트워크(주소와 경로, 용도별 통신).

주소, 브리지 이름, 포트는 2026-12-02에 호스트(`virsh net-dumpxml`, `ip addr`, `nft list ruleset`)와
각 VM(`ufw status`, `ss -ltn`)에서 조회한 값이다. 코드에서는 terraform/main.tf(네트워크, MAC 규칙)와
각 역할의 ufw 작업이 같은 값을 정한다.
"""
import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import GREY, INK, node, actor, zone, flow, blocked, legend, sub

W = 820
BUS = 2.2  # 가상 스위치(버스)의 선 굵기


# ---------------------------------------------------------------------------
def network_topology():
    f = Fig(W, 476)

    # 바깥 네트워크
    zone(f, 10, 10, 800, 70, "바깥 네트워크 192.168.0.0/24")
    actor(f, 265, 30, 130, 40, "공유기 192.168.0.1")
    actor(f, 410, 30, 120, 40, "사용자 PC")

    # 호스트
    zone(f, 10, 130, 800, 310, "물리 호스트")
    node(f, 300, 146, 200, 44, "랜카드 enp3s0", "192.168.0.12")
    node(f, 40, 216, 740, 44, "호스트 커널", "라우팅 · NAT")
    f.line(400, 190, 400, 216, sw=1.0)

    flow(f, [(330, 146), (330, 70)])
    f.text(322 - gf.text_width("나가는 연결", 12), 110, "나가는 연결", size=12, anchor="start")
    flow(f, [(470, 70), (470, 146)])
    f.text(478, 110, "SSH", size=12, anchor="start")
    blocked(f, [(620, 80), (620, 204)])
    f.text(628, 110, "밖 → VM", size=12, anchor="start")

    # 서비스 네트워크: 버스에 매달린 VM
    zone(f, 24, 300, 560, 126, "ti-svc 192.168.80.0/24")
    by = 350
    f.line(33, by, 577, by, sw=BUS)
    f.text(33, by - 8, "virbr2 192.168.80.1", size=12, anchor="start")
    flow(f, [(305, by), (305, 260)])
    f.text(313, 289, "VM → 밖", size=12, anchor="start")
    vms = [("ti-lb-1", 51), ("ti-web-1", 11), ("ti-web-2", 12), ("ti-db-1", 21), ("ti-backup-1", 31), ("ti-obs-1", 41)]
    for i, (name, octet) in enumerate(vms):
        x = 33 + i * 92
        f.line(x + 42, by, x + 42, 372, sw=1.0)
        node(f, x, 372, 84, 44, name, f".{octet}")

    # 복구 검증 네트워크
    zone(f, 612, 300, 184, 126, "ti-restore 192.168.81.0/24", dashed=True)
    f.line(628, by, 784, by, sw=BUS)
    f.text(628, by - 8, "virbr1 192.168.81.1", size=12, anchor="start")
    f.line(706, by, 706, 372, sw=1.0)
    node(f, 651, 372, 110, 44, "ti-restore-1", ".10", dashed=True)
    blocked(f, [(770, by), (770, 272)])
    f.text(760 - gf.text_width("ti-restore → 밖", 12), 289, "ti-restore → 밖", size=12, anchor="start")
    blocked(f, [(628, by), (598, by)])

    # 범례
    ly = 462
    f.line(30, ly - 4, 54, ly - 4, sw=BUS)
    f.text(60, ly, "가상 스위치", size=12, anchor="start")
    legend(f, 60 + gf.text_width("가상 스위치", 12) + 22, ly, [("solid", "허용된 연결"), ("blocked", "차단")])
    f.save("network-topology")


# ---------------------------------------------------------------------------
NW, NH, GAP = 62, 28, 40
NW2 = 76                         # 아랫줄 상자의 폭(이름이 길다)
PW = 4 * NW + 3 * GAP            # 한 칸의 폭
R1, R2 = 0, 68                   # 윗줄과 아랫줄 상자의 위쪽
BY = (R1 + NH + R2) / 2          # 두 줄 사이를 지나는 선
PITCH = 150
NODES = {  # 이름: (왼쪽, 위, 글)
    "host": (0, R1, "호스트"),
    "lb": (NW + GAP, R1, "lb-1"),
    "web": (2 * (NW + GAP), R1, "web-1·2"),
    "db": (3 * (NW + GAP), R1, "db-1"),
    "obs": (1.5 * (NW + GAP), R2, "obs-1"),
    "backup": (2.5 * (NW + GAP), R2, "backup-1"),
}
CX = {k: v[0] + NW / 2 for k, v in NODES.items()}  # 상자의 가운데
UP = ("lb", "web", "db")


def panel(f, ox, oy, tag, title, active):
    """통신 한 종류를 그리는 칸. active에 없는 곳은 회색 점선으로 둔다. 칸 안 좌표를 그림 좌표로 바꾸는 함수를 돌려준다."""
    for key, (x, y, text) in NODES.items():
        w = NW2 if y == R2 else NW
        x += (NW - w) / 2
        if key in active:
            node(f, ox + x, oy + y, w, NH, text)
        else:
            f.rect(ox + x, oy + y, w, NH, rx=0, sw=1.0, dashed=True, stroke=GREY)
            f.text(ox + x + w / 2, oy + y + NH / 2 + 5, text, size=13, fill=GREY)
    sub(f, ox + PW / 2, oy + R2 + NH + 24, tag, title)
    return lambda pts: [(ox + x, oy + y) for x, y in pts]


def traffic_flows():
    f = Fig(W, 14 + 2 * PITCH + R2 + NH + 24 + 44)
    cols = [12, W - 12 - PW]
    rows = [14, 14 + PITCH, 14 + 2 * PITCH]
    mid = R1 + NH / 2                      # 윗줄 상자의 세로 가운데
    vms = set(NODES) - {"host"}

    def note(at, x, y, s):
        px, py = at([(x, y)])[0]
        f.text(px, py, s, size=12)

    # (a) 사용자 요청
    at = panel(f, cols[0], rows[0], "a", "사용자 요청", {"host", "lb", "web", "db"})
    for a, b, port in [("host", "lb", ":80"), ("lb", "web", ":80"), ("web", "db", ":5432")]:
        flow(f, at([(NODES[a][0] + NW, mid), (NODES[b][0], mid)]))
        note(at, NODES[a][0] + NW + GAP / 2, mid - 7, port)

    # (b) 구성과 관리
    at = panel(f, cols[1], rows[0], "b", "구성과 관리 SSH :22", set(NODES))
    for k in UP:
        flow(f, at([(CX["host"], R1 + NH), (CX["host"], BY), (CX[k], BY), (CX[k], R1 + NH)]))
    for k in ("obs", "backup"):
        flow(f, at([(CX["host"], BY), (CX[k], BY), (CX[k], R2)]))

    # (c) 백업
    at = panel(f, cols[0], rows[1], "c", "백업 S3 :8080", vms)
    for k in UP:
        f.line(*at([(CX[k], R1 + NH)])[0], *at([(CX[k], BY)])[0], sw=1.0)
    f.line(*at([(CX["lb"], BY)])[0], *at([(CX["db"], BY)])[0], sw=1.0)
    f.line(*at([(CX["obs"], R2)])[0], *at([(CX["obs"], BY)])[0], sw=1.0)
    flow(f, at([(CX["backup"], BY), (CX["backup"], R2)]))

    # (d) 지표 수집
    at = panel(f, cols[1], rows[1], "d", "지표 수집", vms)
    for k in UP:
        flow(f, at([(CX["obs"], R2), (CX["obs"], BY), (CX[k], BY), (CX[k], R1 + NH)]))
    flow(f, at([(CX["obs"], BY), (CX["backup"], BY), (CX["backup"], R2)]))
    px, py = at([(CX["lb"] - 6, BY - 5)])[0]
    f.text(px - gf.text_width(":8405", 12), py, ":8405", size=12, anchor="start")
    px, py = at([(CX["web"] + 6, BY - 5)])[0]
    f.text(px, py, ":80", size=12, anchor="start")
    px, py = at([(CX["backup"] - 6, BY + 15)])[0]
    f.text(px - gf.text_width(":9283", 12), py, ":9283", size=12, anchor="start")

    # (e) 로그 전송
    at = panel(f, cols[0], rows[2], "e", "로그 전송 :9200", vms)
    for k in UP:
        f.line(*at([(CX[k], R1 + NH)])[0], *at([(CX[k], BY)])[0], sw=1.0)
    f.line(*at([(CX["lb"], BY)])[0], *at([(CX["db"], BY)])[0], sw=1.0)
    f.line(*at([(CX["backup"], R2)])[0], *at([(CX["backup"], BY)])[0], sw=1.0)
    flow(f, at([(CX["obs"], BY), (CX["obs"], R2)]))

    # (f) 바깥과의 통신
    at = panel(f, cols[1], rows[2], "f", "바깥과의 통신", set(NODES))
    for k in UP:
        f.line(*at([(CX[k], R1 + NH)])[0], *at([(CX[k], BY)])[0], sw=1.0)
    for k in ("obs", "backup"):
        f.line(*at([(CX[k], R2)])[0], *at([(CX[k], BY)])[0], sw=1.0)
    hx = NW + GAP / 2                      # 호스트와 lb-1 사이의 틈
    flow(f, at([(CX["db"], BY), (hx, BY), (hx, mid), (NW, mid)]))
    ix, iy = at([(0, R2)])[0]
    actor(f, ix, iy, NW, NH, "인터넷")
    flow(f, at([(14, R1 + NH), (14, R2 + 3)]))
    blocked(f, at([(NW - 14, R2 + 3), (NW - 14, R1 + NH + 8)]))

    legend(f, cols[0], f.h - 14, [("solid", "연결"), ("blocked", "차단")])
    lx = cols[0] + 2 * 52 + gf.text_width("연결", 12) + gf.text_width("차단", 12)
    f.rect(lx, f.h - 24, 22, 12, rx=0, sw=1.0, dashed=True, stroke=GREY)
    f.text(lx + 30, f.h - 14, "끼지 않는 곳", size=12, anchor="start")
    f.save("traffic-flows")


FIGS = {
    "network-topology": network_topology,
    "traffic-flows": traffic_flows,
}
