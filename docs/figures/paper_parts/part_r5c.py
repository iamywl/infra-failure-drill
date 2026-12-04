"""5회차 검토 반영(그 밖 문서 영역: USAGE.md, 단계 문서). 접두어 r5c-.

5회차 약속(docs/review/rounds/05-*.md)
- 검은 원 = 그 그림 안에서 하는 차례, 그림마다 1부터. 흰 원은 목록에만.
- 선 세 가지: 진한 실선 = 데이터·요청 방향, 회색 꺾쇠 = 연결을 거는 쪽, 점선 + ✕ = 막힌 길.
- 주황 글씨는 "재지 않음"에만. 문제·장애는 주황 테두리 상자. 주황 화살표는 쓰지 않는다.
- 상자는 윗줄에 하는 일, 아랫줄에 제품 이름(명령).
- 9단계 실험은 낱말 이름(주 서버 꺼짐, 대기 서버 꺼짐, 주 서버 고립, Patroni 멈춤, 패킷 손실 40%)으로 쓴다. T 코드는 쓰지 않는다.
- 비유: 임대 = 주 서버 열쇠, etcd = 열쇠 장부를 든 관리인 3명(2명이 같다고 해야 바뀜).

그림 이름과 근거
- r5c-usage-route     USAGE.md 맨 앞 "처음 한 시간 코스". 읽는 값 없음. 시간은 USAGE.md 표의 어림값(재지 않음).
                      손실 83 → 0건은 docs/reports/replication/20261204-052428-partition, 060535-partition의 result.json(lost).
- r5c-drill-cuts      실험마다 끊는 곳. chaos/failover-drill.sh 125~141행(primary-crash·replica-crash = virsh destroy,
                      partition = 주 서버 iptables로 대기 서버 전체와 관측 서버 etcd 2379:2380만 막음(131~135행),
                      patroni-freeze = Patroni 프로세스 SIGSTOP, flaky = 주 서버 eth0 netem loss). 읽는 값 없음.
- r5c-grafana-tunnel  Grafana를 브라우저로 보는 길(ssh -L). 주소는 CLAUDE.md의 관측 스택 표. 읽는 값 없음.
"""
from gen_figures import Fig
from paper_parts.style import INK, GREY, node, cyl, actor, zone, blocked
from paper_parts.part_v import tw, two, conn
from paper_parts.part_x import ORANGE, legend_x
from paper_parts.part_r4c import badge

W = 820


def _box(f, x, y, w, h, top, bottom, foot=None, stroke=INK, sw=1.0):
    """상자: 윗줄 하는 일, 아랫줄 명령(회색), 셋째 줄 절 · 시간(회색, 작게)."""
    f.rect(x, y, w, h, rx=0, sw=sw, stroke=stroke)
    cy = y + h / 2 - (8 if foot else 0)
    two(f, x + w / 2, cy, top, bottom)
    if foot:
        f.text(x + w / 2, cy + 32, foot, size=11, fill=GREY)


# ---------------------------------------------------------------------------
# USAGE.md 맨 앞: 처음 한 시간 코스
# ---------------------------------------------------------------------------
ROUTE = [
    ("준비", "id · ssh 키 확인", "1절 · 약 1분"),
    ("지금 정상인가", "make smoke · patronictl list", "2절 · 약 5분"),
    ("백업 복원 검증", "make restore-verify", "5절 · 약 3~5분"),
    ("계획된 전환", "… switchover", "4절 · 약 2분"),
    ("⚠ 주 서버 고립 (비동기)", "SYNC=async … partition", "4절 · 약 4분"),
    ("⚠ 주 서버 고립 (동기)", "SYNC=sync … partition", "4절 · 약 4분"),
    ("되돌리기", "8절 표 (이상할 때만)", "8절 · 상황마다 다름"),
    ("끝 확인", "make smoke · patronictl list", "2절 · 약 1분"),
]


def usage_route():
    f = Fig(W, 356)
    bw, bh, gap = 176, 76, 32
    xs = [20 + i * (bw + gap) for i in range(4)]
    ys = [40, 196]
    f.text(20, 22, "처음 한 시간 코스: 위 줄 왼쪽 → 오른쪽, 아래 줄 왼쪽 → 오른쪽", size=12, anchor="start", fill=GREY)
    pos = []
    for k, (top, bottom, foot) in enumerate(ROUTE):
        x, y = xs[k % 4], ys[k // 4]
        _box(f, x, y, bw, bh, top, bottom, foot)
        pos.append((x, y))
    # 차례 화살표
    for k in range(len(ROUTE) - 1):
        (x0, y0), (x1, y1) = pos[k], pos[k + 1]
        if y0 == y1:
            f._path([(x0 + bw, y0 + bh / 2), (x1, y1 + bh / 2)], False, 1.0, INK, arrow=True)
        else:
            ym = (y0 + bh + y1) / 2
            f._path([(x0 + bw / 2, y0 + bh), (x0 + bw / 2, ym), (x1 + bw / 2, ym), (x1 + bw / 2, y1)],
                    False, 1.0, INK, arrow=True)
    for k, (x, y) in enumerate(pos, 1):
        badge(f, x + 1, y + 1, k)
    # 5와 6을 나란히 보는 까닭: 12/4에 잰 손실
    x5, x6 = pos[4][0], pos[5][0]
    yb = ys[1] + bh + 8
    f.line(x5 + bw / 2, yb, x5 + bw / 2, yb + 8, sw=1.0, stroke=GREY)
    f.line(x6 + bw / 2, yb, x6 + bw / 2, yb + 8, sw=1.0, stroke=GREY)
    f.line(x5 + bw / 2, yb + 8, x6 + bw / 2, yb + 8, sw=1.0, stroke=GREY)
    f.text((x5 + x6 + bw) / 2, yb + 24, "12/4 결과 비교: 응답받은 주문 손실 83건 → 0건", size=12, fill=GREY)
    # 범례
    y = 344
    badge(f, 27, y - 4, 1)
    f.text(42, y, "= 하는 차례", size=12, anchor="start")
    x = 42 + tw("= 하는 차례", 12) + 24
    f.text(x, y, "⚠ = 운영 DB를 실제로 멈춘다", size=12, anchor="start")
    x += tw("⚠ = 운영 DB를 실제로 멈춘다", 12) + 24
    f.text(x, y, "회색 시간 = 어림값(재지 않음)", size=12, anchor="start", fill=GREY)
    f.save("r5c-usage-route")


# ---------------------------------------------------------------------------
# 실험마다 끊는 곳
# ---------------------------------------------------------------------------
PW, PH = 262, 262


def _panel(f, ox, oy, tag, title, mode, cut=(), crashed=None, note=None, primary_sub="PostgreSQL",
           lb_label="쓰기", labels=False):
    """한 실험의 작은 그림. cut: 막힌 길 이름(lb, rep, lease, watch)."""
    lb = (ox + 10, oy + 14, 104, 42)
    pr = (ox + 10, oy + 92, 104, 46)
    rp = (ox + 150, oy + 92, 104, 46)
    ed = (ox + 10, oy + 172, 244, 52)
    node(f, *lb)
    two(f, lb[0] + lb[2] / 2, lb[1] + lb[3] / 2, "요청 나눔", "HAProxy")
    for (x, y, w, h), who, top, sub in ((pr, "pr", "주 서버", primary_sub), (rp, "rp", "대기 서버", "PostgreSQL")):
        bad = crashed == who
        f.rect(x, y, w, h, rx=0, sw=1.6 if bad else 1.0, stroke=ORANGE if bad else INK)
        two(f, x + w / 2, y + h / 2, top, sub)
    cyl(f, *ed)
    two(f, ed[0] + ed[2] / 2, ed[1] + ed[3] / 2 + 8, "열쇠 장부 (관리인 3명)", "etcd 3대")
    xl = pr[0] + pr[2] / 2
    paths = {
        "lb": ([(xl, lb[1] + lb[3]), (xl, pr[1])], lb_label, (xl + 4 + tw(lb_label, 12) / 2, oy + 78)),
        "rep": ([(pr[0] + pr[2], pr[1] + 23), (rp[0], rp[1] + 23)], "복제", (pr[0] + pr[2] + 18, pr[1] + 15)),
        "lease": ([(xl, pr[1] + pr[3]), (xl, ed[1] + 2)], "열쇠 연장", (xl + 4 + tw("열쇠 연장", 12) / 2, oy + 158)),
        "watch": ([(rp[0] + rp[2] / 2, rp[1] + rp[3]), (rp[0] + rp[2] / 2, ed[1] + 2)], "지켜봄",
                  (rp[0] + rp[2] / 2 + 4 + tw("지켜봄", 12) / 2, oy + 158)),
    }
    for name, (pts, lab, at) in paths.items():
        if name in cut:
            blocked(f, pts)
        else:
            f._path(pts, False, 1.0, INK, arrow=True)
        if labels or (name == "lb" and lb_label != "쓰기"):
            f.label(at[0], at[1], lab, size=12)
    if note:
        for i, s in enumerate(note):
            f.text(ox + 136, oy + 26 + i * 16, s, size=12, anchor="start", fill=GREY)
    f.text(ox + PW / 2, oy + 246, f"({tag}) {title}", size=13)
    if mode:
        f.text(ox + PW / 2, oy + 262, mode, size=12, fill=GREY)


def drill_cuts():
    f = Fig(W, 2 * PH + 132)
    xs = [8, 279, 550]
    ys = [10, 10 + PH + 26]
    _panel(f, xs[0], ys[0], "a", "평상시", "비교 기준", labels=True)
    _panel(f, xs[1], ys[0], "b", "주 서버 꺼짐", "primary-crash", cut=("lb", "rep", "lease"), crashed="pr",
           primary_sub="전원 꺼짐", note=["VM 전원을 끔", "(virsh destroy)"])
    _panel(f, xs[2], ys[0], "c", "대기 서버 꺼짐", "replica-crash", cut=("rep", "watch"), crashed="rp",
           note=["VM 전원을 끔", "(virsh destroy)"])
    _panel(f, xs[0], ys[1], "d", "주 서버 고립", "partition", cut=("rep", "lease"), crashed="pr",
           primary_sub="방화벽 규칙", note=["대기 서버 · etcd만", "막음. 로드밸런서", "쪽은 열림"])
    _panel(f, xs[1], ys[1], "e", "Patroni 멈춤", "patroni-freeze", cut=("lb", "lease"), crashed="pr",
           primary_sub="Patroni만 멈춤", lb_label="/primary 무응답", note=["PostgreSQL은 돎", "(복제도 계속)"])
    _panel(f, xs[2], ys[1], "f", "패킷 손실 40%", "flaky", crashed="pr", primary_sub="eth0 40% 버림",
           note=["주 서버를 오가는", "모든 길에서 40%를", "버림 (끊지 않음)"])
    y = 2 * PH + 100
    legend_x(f, 20, y, [("solid", "요청 · 데이터 방향"), ("blocked", "막힌 길"), ("orange", "장애를 낸 곳")])
    f.text(20, y + 18, "이름 아래 회색 = chaos/failover-drill.sh에 주는 모드 이름", size=12, anchor="start", fill=GREY)
    f.save("r5c-drill-cuts")


# ---------------------------------------------------------------------------
# Grafana를 브라우저로 보는 길
# ---------------------------------------------------------------------------
def grafana_tunnel():
    f = Fig(W, 230)
    zone(f, 10, 10, 220, 150, "브라우저가 있는 기계")
    zone(f, 260, 10, 550, 150, "서버 192.168.0.12")
    zone(f, 520, 40, 280, 110, "서비스 네트워크 ti-svc")
    actor(f, 40, 60, 160, 56)
    two(f, 120, 88, "내 브라우저", "localhost:3000")
    node(f, 300, 60, 170, 56)
    two(f, 385, 88, "통로 끝", "sshd")
    node(f, 560, 60, 200, 56)
    two(f, 660, 88, "대시보드", "Grafana · ti-obs-1:3000")
    f._path([(200, 80), (300, 80)], False, 1.0, INK, arrow=True)
    f.label(250, 74, "화면 요청", size=12)
    f._path([(470, 80), (560, 80)], False, 1.0, INK, arrow=True)
    f.label(515, 74, ":3000", size=12)
    conn(f, [(120, 116), (120, 140), (385, 140), (385, 116)])
    f.label(250, 145, "ssh -L (여기서 친다)", size=12)
    legend_x(f, 20, 200, [("solid", "요청 방향"), ("conn", "연결을 거는 쪽")])
    f.text(20, 220, "서버 밖에서는 192.168.80.41에 바로 닿지 않는다", size=12, anchor="start", fill=GREY)
    f.save("r5c-grafana-tunnel")


FIGS = {
    "r5c-usage-route": usage_route,
    "r5c-drill-cuts": drill_cuts,
    "r5c-grafana-tunnel": grafana_tunnel,
}
