"""논문용 그림: 네트워크(주소와 경로, 용도별 통신).

주소, 브리지 이름, 포트는 2026-12-02에 호스트(`virsh net-dumpxml`, `ip addr`, `nft list ruleset`)와
각 VM(`ufw status`, `ss -ltn`)에서 조회한 값이다. 코드에서는 terraform/main.tf(네트워크, MAC 규칙)와
각 역할의 ufw 작업이 같은 값을 정한다.
"""
import gen_figures as gf
from gen_figures import Fig, SUB, cbox, ctitle

GRP = "#555555"
W = 820


def mac(octet):
    """terraform/main.tf의 규칙: 52:54:00:80:00:<주소 끝자리의 16진수>."""
    return f"MAC …:{octet:02x}"


# ---------------------------------------------------------------------------
def network_topology():
    f = Fig(W, 748)

    # 바깥
    f.rect(10, 10, 800, 96, sw=1, stroke=GRP, rx=6)
    ctitle(f, 22, 33, "바깥: 집 안 네트워크 192.168.0.0/24")
    cbox(f, 300, 44, 220, 50, "공유기 192.168.0.1", "인터넷으로 나가는 문")
    cbox(f, 560, 44, 236, 50, "사용자의 PC", "호스트에 SSH로만 접속")
    f.text(160, 76, "VM의 주소(192.168.80.x)는", size=13, fill=SUB)
    f.text(160, 95, "여기서 보이지 않는다", size=13, fill=SUB)

    # 호스트
    f.rect(10, 150, 800, 588, sw=1, stroke=GRP, rx=6)
    ctitle(f, 22, 173, "물리 호스트 · 랜카드 enp3s0 = 192.168.0.12")
    f.arrow([(380, 196), (380, 106)])
    f.text(390, 134, "나가는 연결: 허용", size=13, anchor="start")
    f.arrow([(600, 106), (600, 188)], dashed=True)
    f.cross(600, 196)
    f.text(610, 134, "VM으로 들어오는 새 연결: 거부", size=13, anchor="start")

    cbox(f, 26, 204, 768, 96, "호스트 커널: 라우팅 · 주소 변환(NAT) · 전달 규칙",
         "libvirt가 네트워크를 만들 때 규칙을 넣는다(사람이 넣은 규칙은 없다)",
         "ti-svc에서 밖으로 나가는 연결은 출발 주소를 192.168.0.12로 바꿔 내보낸다",
         "ti-restore는 밖으로도 ti-svc로도 전달하지 않는다")

    # 서비스 네트워크
    f.rect(26, 340, 540, 386, sw=1, stroke=GRP, rx=6)
    ctitle(f, 38, 363, "서비스 네트워크 ti-svc · 192.168.80.0/24 · NAT")
    cbox(f, 42, 376, 508, 72, "가상 스위치 virbr2 = 192.168.80.1",
         "호스트가 쥔 주소. VM의 기본 게이트웨이이자 DNS(dnsmasq)", "주소 자동 배정(DHCP)은 끔: VM이 고정 주소를 직접 건다")
    f.arrow([(420, 376), (420, 300)])
    f.arrow([(456, 300), (456, 376)])
    f.text(380, 326, "나감", size=13, anchor="start")
    f.text(466, 326, "응답", size=13, anchor="start")

    vms = [("ti-lb-1", 51), ("ti-web-1", 11), ("ti-web-2", 12), ("ti-db-1", 21), ("ti-backup-1", 31), ("ti-obs-1", 41)]
    bw, bh, gap = 160, 62, 14
    f.line(60, 470, 532, 470)
    f.line(296, 448, 296, 470)
    for i, (name, octet) in enumerate(vms):
        col, row = i % 3, i // 3
        x, y = 42 + col * (bw + gap), 492 + row * (bh + 44)
        cbox(f, x, y, bw, bh, name, f"eth0 = .{octet}", mac(octet))
        cx = x + bw / 2
        if row == 0:
            f.line(cx, 470, cx, y)
        else:
            # 둘째 줄은 첫 줄 상자 사이로 내려온다
            sx = x + bw + gap / 2 if col < 2 else x - gap / 2
            f.line(sx, 470, sx, y - 22)
            f.line(sx, y - 22, cx, y - 22)
            f.line(cx, y - 22, cx, y)
    f.text(296, 716, "같은 스위치에 물려 있어 VM끼리는 직접 통신한다. 무엇을 받을지는 VM마다 방화벽(ufw)이 정한다", size=13,
           fill=SUB)

    # 복구 검증 네트워크
    f.rect(582, 340, 212, 386, sw=1, stroke=GRP, rx=6)
    ctitle(f, 594, 363, "복구 검증 ti-restore")
    f.text(594, 383, "192.168.81.0/24 · 격리", size=13, anchor="start", fill=SUB)
    cbox(f, 596, 396, 184, 72, "virbr1 = 192.168.81.1", "DHCP 켬", "전달 없음")
    f.arrow([(768, 396), (768, 318)], dashed=True)
    f.cross(768, 310)
    cbox(f, 596, 512, 184, 82, "ti-restore-1", "eth0 = .10", "검증할 때만 만들고", "끝나면 지운다")
    f.line(688, 468, 688, 512)
    f.arrow([(596, 432), (574, 432)], dashed=True)
    f.cross(566, 432)
    for i, s in enumerate(["호스트만 SSH로 들어간다.", "백업은 그 SSH 연결에", "실은 터널로만 받는다", f"({gf.ref('restore-isolation')})"]):
        f.text(688, 622 + i * 20, s, size=13, fill=SUB)
    f.save("network-topology")


# ---------------------------------------------------------------------------
NODES = {  # 이름: (x, y, 글)
    "host": (158, 40, "호스트"),
    "lb": (16, 110, "lb-1"),
    "web": (158, 110, "web-1·2"),
    "db": (300, 110, "db-1"),
    "obs": (87, 178, "obs-1"),
    "backup": (229, 178, "backup-1"),
}
NW, NH = 84, 30
PW, PH = 395, 240


def panel(f, ox, oy, title, note, active, labels=None):
    """통신 한 종류를 그리는 칸. active에 없는 VM은 점선으로 흐리게 둔다."""
    f.rect(ox, oy, PW, PH, sw=1, stroke=GRP, rx=6)
    f.text(ox + 12, oy + 23, title, size=14, anchor="start", weight="bold")
    for key, (x, y, text) in NODES.items():
        on = key in active
        f.rect(ox + x, oy + y, NW, NH, dashed=not on, sw=1.2 if on else 0.8, stroke=gf.INK if on else "#999999")
        f.text(ox + x + NW / 2, oy + y + 20, (labels or {}).get(key, text), size=13, weight="bold" if on else "normal",
               fill=gf.INK if on else "#999999")
    f.text(ox + PW / 2, oy + PH - 10, note, size=13, fill=SUB)

    def at(pts):
        return [(ox + x, oy + y) for x, y in pts]

    return at


def traffic_flows():
    f = Fig(W, 3 * PH + 2 * 10 + 20)
    cols, rows = [10, 415], [10, 10 + PH + 10, 10 + 2 * (PH + 10)]
    mid, bot = 110, 178          # 가운데 줄과 아랫줄 상자의 위쪽
    gl, gr = 129, 271            # 가운데 줄 상자 사이의 틈(관측·저장소 상자의 가운데)

    # ① 사용자 요청
    at = panel(f, cols[0], rows[0], "① 사용자 요청", "시험에서는 호스트가 사용자 자리에 선다",
               {"host", "lb", "web", "db"})
    f.arrow(at([(158, 55), (58, 55), (58, mid)]))
    f.label(cols[0] + 100, rows[0] + 45, "HTTP :80", size=13)
    f.arrow(at([(100, mid + 15), (158, mid + 15)]))
    f.label(cols[0] + 129, rows[0] + mid + 9, ":80", size=13)
    f.arrow(at([(242, mid + 15), (300, mid + 15)]))
    f.label(cols[0] + 271, rows[0] + mid + 9, ":5432", size=13)

    # ② 구성·관리
    at = panel(f, cols[1], rows[0], "② 구성과 관리: SSH :22", "Ansible이 호스트에서 각 VM으로 들어간다",
               set(NODES))
    f.arrow(at([(158, 50), (58, 50), (58, mid)]))
    f.arrow(at([(242, 50), (342, 50), (342, mid)]))
    f.arrow(at([(200, 70), (200, mid)]))
    f.arrow(at([(178, 70), (178, 90), (gl, 90), (gl, bot)]))
    f.arrow(at([(222, 70), (222, 90), (gr, 90), (gr, bot)]))

    # ③ 백업
    at = panel(f, cols[0], rows[1], "③ 백업: S3 :8080", "DB는 WAL-G, 모든 VM의 /etc는 Restic이 보낸다",
               {"lb", "web", "db", "obs", "backup"})
    f.line(*at([(58, mid + NH)])[0], *at([(58, 158)])[0])
    f.line(*at([(200, mid + NH)])[0], *at([(200, 158)])[0])
    f.line(*at([(58, 158)])[0], *at([(gr, 158)])[0])
    f.arrow(at([(gr, 158), (gr, bot)]))
    f.arrow(at([(342, mid + NH), (342, bot + 15), (313, bot + 15)]))
    f.arrow(at([(171, bot + 15), (229, bot + 15)]))

    # ④ 지표
    at = panel(f, cols[1], rows[1], "④ 지표: 관측 서버가 가져간다", ":9100 · :2020(전체)  :80(웹)  :8405(lb)  :9283(저장소)",
               {"lb", "web", "db", "obs", "backup"})
    f.arrow(at([(87, bot + 15), (58, bot + 15), (58, mid + NH)]))
    f.arrow(at([(gl, bot), (gl, 158), (200, 158), (200, mid + NH)]))
    f.arrow(at([(gl, bot), (gl, 158), (342, 158), (342, mid + NH)]))
    f.arrow(at([(171, bot + 15), (229, bot + 15)]))

    # ⑤ 로그
    at = panel(f, cols[0], rows[2], "⑤ 로그: 각 VM이 보낸다", "Fluent Bit → OpenSearch :9200",
               {"lb", "web", "db", "obs", "backup"})
    f.arrow(at([(58, mid + NH), (58, bot + 15), (87, bot + 15)]))
    f.line(*at([(200, mid + NH)])[0], *at([(200, 158)])[0])
    f.line(*at([(342, mid + NH)])[0], *at([(342, 158)])[0])
    f.line(*at([(342, 158)])[0], *at([(gl, 158)])[0])
    f.arrow(at([(gl, 158), (gl, bot)]))
    f.arrow(at([(229, bot + 15), (171, bot + 15)]))

    # ⑥ 바깥
    at = panel(f, cols[1], rows[2], "⑥ 바깥과의 통신", "나가는 연결만 된다: 패키지 · 시간 동기화 · DNS",
               set(NODES), labels={"host": "호스트 NAT"})
    f.line(*at([(58, mid)])[0], *at([(58, 90)])[0])
    f.line(*at([(342, mid)])[0], *at([(342, 90)])[0])
    f.line(*at([(gl, bot)])[0], *at([(gl, 90)])[0])
    f.line(*at([(gr, bot)])[0], *at([(gr, 90)])[0])
    f.line(*at([(58, 90)])[0], *at([(342, 90)])[0])
    f.arrow(at([(200, mid), (200, 70)]))
    ix = 310
    f.rect(cols[1] + ix, rows[2] + 34, 74, 30)
    f.text(cols[1] + ix + 37, rows[2] + 54, "인터넷", size=13, weight="bold")
    f.arrow(at([(242, 46), (ix, 46)]))
    f.arrow(at([(ix, 58), (258, 58)]), dashed=True)
    f.cross(cols[1] + 250, rows[2] + 58, r=5)
    f.save("traffic-flows")


FIGS = {
    "network-topology": network_topology,
    "traffic-flows": traffic_flows,
}
