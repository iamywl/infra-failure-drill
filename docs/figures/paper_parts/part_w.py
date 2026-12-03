"""논문용 그림: 3~5장을 학부생 눈높이로 다시 그린 것. 접두어 cw-.

1회차 페르소나 검토(2026-12-03)의 지적을 반영했다. 원래 그림(part_b·c·e·f·g·j·k·m·n·o)은 그대로 두고 새 이름으로 다시 그린다.
- 트러블슈팅 번호 옆에 두세 단어 별칭을 붙인다(001 AppArmor 경로 … 009 디렉터리 이름 변경).
- 망 그림은 문서 약속(cv-arrow-legend, part_v)을 따른다. 실선 화살표는 데이터·요청이 가는 쪽, 회색 꺾쇠는 연결을 거는 쪽(둘이 다를 때만).
- 측정값 그림에는 기준선(설정값, 만점, 규칙만 볼 때의 값)과 비교에 쓴 실행 표식을 둔다.

호스트 입력(INPUT) 차단은 2026-12-03에 호스트에서 읽기 전용으로 조회했다(`iptables -S INPUT`, `ufw status`, `ss -ltn`).
프로젝트 코드(terraform/, scripts/host-setup.sh)는 호스트 입력 규칙을 만들지 않는다. 막는 것은 호스트에 원래 있던 ufw(기본 차단)다.
"""
import math
import sys

import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, cyl, actor, doc, diamond, zone, flow, blocked, legend, sub
from paper_parts import part_c, part_e, part_f, part_j, part_k, part_m, part_n, part_o, part_v

W = 820
W1 = 400
BOLD = 2.2

# 트러블슈팅 기록의 별칭(3장에서 처음 부를 때와 같은 말)
ALIAS = {
    "001": "AppArmor 경로", "002": "MinIO 중단", "003": "이미지 빌드 네트워크", "004": "복구 시각 형식",
    "005": "재시작 뒤 WAL 미전송", "006": "멈춘 백업", "007": "감사 규칙 미적재", "008": "패키지 저장소 장애",
    "009": "디렉터리 이름 변경",
}


# ---------------------------------------------------------------------------
# 공통 도구
# ---------------------------------------------------------------------------
def _retext(n, new):
    """글자 노드의 내용을 바꾼다. 가운데 정렬이면 상자 폭을 새 글자에 맞춘다."""
    n["text"] = new
    size = n["props"]["fontSize"] / gf.TEXT_SCALE
    tw = gf.text_width(new, size)
    if n["props"].get("textAlign") == "center":
        cx = n["x"] + n["width"] / 2
        half = tw / 2 + 40
        n["x"], n["width"] = cx - half, 2 * half
        n["_bbox"] = [cx - tw / 2, n["_bbox"][1], tw, n["_bbox"][3]]
    else:
        n["_bbox"] = [n["_bbox"][0], n["_bbox"][1], tw, n["_bbox"][3]]


def _redraw(fn, stem, rep=None, extra=None, grow=0):
    """다른 파일의 그림 함수를 그대로 부르고, 저장 직전에 글자를 바꾸거나 덧그린 뒤 새 이름으로 저장한다."""
    orig = Fig.save

    def save(self, name):
        for n in self.nodes:
            if n.get("type") == "text" and rep and n["text"] in rep:
                _retext(n, rep[n["text"]])
        self.h += grow
        if extra:
            extra(self)
        orig(self, stem)

    Fig.save = save
    try:
        fn()
    finally:
        Fig.save = orig


def conn(f, pts, label=None, at=None):
    """연결을 거는 방향(문서 약속, part_v와 같다). 회색 가는 선과 속이 빈 꺾쇠. 데이터 방향과 다를 때만 그린다."""
    part_v.conn(f, pts, label, at)


def legend_items(f, x, y, items):
    """범례(문서 약속, part_v와 같다)."""
    part_v.legend_items(f, x, y, items)


def span(f, x1, x2, y, dashed=False):
    f.line(x1, y, x2, y, dashed=dashed, sw=1.0)
    f.line(x1, y - 5, x1, y + 5, sw=1.0)
    f.line(x2, y - 5, x2, y + 5, sw=1.0)


# ---------------------------------------------------------------------------
# 3장: 문제 인식
# ---------------------------------------------------------------------------
def problem_map():
    rep = {"001 VM 시작 실패": "001 AppArmor 경로", "002 MinIO 배포 중단": "002 MinIO 중단",
           "003 이미지 빌드 실패": "003 이미지 빌드 네트워크", "004 운영 DB 정지": "004 복구 시각 형식",
           "005 주기 단축 뒤 손실 증가": "005 재시작 뒤 WAL 미전송", "006 멈춘 백업 미기록": "006 멈춘 백업",
           "007 커널 규칙 누락": "007 감사 규칙 미적재"}
    _redraw(part_m.problem_map, "cw-problem-map", rep)


def symptom_cause():
    """트러블슈팅 여덟 건: 번호와 별칭, 증상, 잘못 이끈 신호, 실제 원인."""
    rows = [
        ("001", ("VM 시작 실패",), ("권한 정상", "차단 로그 없음"), ("AppArmor 허용 목록에", "디스크 없음"), True),
        ("002", ("배포 서버 410 Gone",), None, ("오픈소스 MinIO 보관", "보안 업데이트 종료"), True),
        ("003", ("빌드 중 이름 풀이 실패",), ("DNS 문제로 보임",), ("빌드 환경의", "eth0 꺼짐"), False),
        ("004", ("시점 복구 뒤", "DB 기동 실패"), ("백업 · WAL 정상",), ("recovery_target_time", "형식"), True),
        ("005", ("주기 10초 뒤", "손실 375건 중 375건"), ("수동 WAL 전환 정상",), ("재시작 뒤 약 5분", "자동 전환 없음"), False),
        ("006", ("백업이 끝나지 않음",), ("결과 파일:", "직전의 성공"), ("WAL-G 재시도", "제한 시간 없음"), True),
        ("007", ("키 열람이", "감사 기록에 없음"), ("failed=0", "changed=0"), ("커널 규칙 12개", "(파일 14개)"), True),
        ("008", ("cloud-init 대기 18분",), ("새 VM만의", "문제로 보임"), ("기본 저장소 장애", "대기 상한 없음"), True),
    ]
    rh, gap = 44, 10
    H = 34 + len(rows) * (rh + gap) + 34
    f = Fig(W, H)
    xs, ws = (150, 352, 534), (170, 150, 180)
    for x, s in [(68, "기록"), (xs[0] + ws[0] / 2, "증상"), (xs[1] + ws[1] / 2, "잘못 이끈 신호"),
                 (xs[2] + ws[2] / 2, "실제 원인"), (775, "원인")]:
        f.text(x, 20, s, size=13, fill=GREY)
    for i, (num, sym, sig, cause, sure) in enumerate(rows):
        y = 34 + i * (rh + gap)
        cy = y + rh / 2
        f.text(10, cy - 3, num, size=13, anchor="start")
        f.text(10, cy + 14, ALIAS[num], size=12, anchor="start", fill=GREY)
        node(f, xs[0], y, ws[0], rh, *sym)
        if sig:
            node(f, xs[1], y, ws[1], rh, *sig, dashed=True)
            flow(f, [(xs[0] + ws[0], cy), (xs[1], cy)])
            flow(f, [(xs[1] + ws[1], cy), (xs[2], cy)])
        else:
            flow(f, [(xs[0] + ws[0], cy), (xs[2], cy)])
        node(f, xs[2], y, ws[2], rh, *cause, shade=True)
        f.dot(775, cy, r=6, sw=1.0, fill=INK if sure else "#ffffff")
    yl = H - 12
    f.rect(10, yl - 10, 22, 12, rx=0, sw=1.0, dashed=True)
    f.text(40, yl, "겉으로는 정상이거나 다른 곳을 가리킨 신호", size=12, anchor="start")
    f.dot(380, yl - 4, r=6, sw=1.0, fill=INK)
    f.text(392, yl, "원인 확인", size=12, anchor="start")
    f.dot(470, yl - 4, r=6, sw=1.0)
    f.text(482, yl, "근본 원인 미확인 · 추정", size=12, anchor="start")
    f.save("cw-symptom-cause")


def archive_timeout_trace():
    """(a) 주기를 바꾸기 전(60초, 첫 측정)과 바꾼 직후(10초)의 손실. (b) 재시작 뒤의 WAL 전환."""
    before, after = gf.chaos_run("20261201-101539"), gf.chaos_run("20261201-102329")
    if before["archive_timeout"] != "1min" or after["archive_timeout"] != "10s":
        sys.exit("cw-archive-timeout-trace: 두 실행의 보관 주기가 예상과 다르다")
    f = Fig(W, 262)

    ax0, ax1, ay = 84, 224, 156
    top = math.ceil(max(r["acked_before_boundary"] for r in (before, after)) / 100) * 100

    def bx(n):
        return ax0 + n * (ax1 - ax0) / top

    f.text(10, 50, "보관 주기", size=12, anchor="start", fill=GREY)
    for r, y, when in ((before, 66, "변경 전"), (after, 112, "변경 직후")):
        f.text(10, y + 10, f"{gf.PERIOD_SECONDS[r['archive_timeout']]}초", size=13, anchor="start")
        f.text(10, y + 26, when, size=12, anchor="start", fill=GREY)
        f.rect(ax0, y, bx(r["acked_before_boundary"]) - ax0, 24, rx=0, sw=1.0)
        f.rect(ax0, y, bx(r["lost_acked_orders"]) - ax0, 24, rx=0, sw=1.0, fill=FILL)
        f.text(bx(r["acked_before_boundary"]) + 6, y + 10, "RPO", size=12, anchor="start", fill=GREY)
        f.text(bx(r["acked_before_boundary"]) + 6, y + 25, f"{r['measured_rpo_seconds']}초", size=12, anchor="start")
    f.line(ax0, 58, ax0, ay, sw=1.0)
    f.line(ax0, ay, ax1 + 8, ay, sw=1.0)
    for n in range(0, top + 1, 100):
        f.line(bx(n), ay, bx(n), ay + 5, sw=1.0)
        f.text(bx(n), ay + 20, str(n), size=12)
    f.text((ax0 + ax1) / 2, ay + 40, "주문 (건)", size=13)
    sub(f, (ax0 + ax1) / 2 - 20, 228, "a", "변경 전 · 직후의 손실")

    # (b) 사건 추적. 시각은 트러블슈팅 005의 작업 기록(KST)에 있는 것이다(part_c와 같다).
    start, end = "19:23:00", "19:34:00"
    restarts, fault = ["19:23:17", "19:26:20"], "19:24:44"
    first_auto = "19:31:21"
    archived = ["19:32:52", "19:33:02", "19:33:12", "19:33:22", "19:33:32"]
    checkpoint_timeout = 300
    tx0, tx1 = 330, 800
    cs = part_c.clock_s

    def sx(t):
        t = cs(t) if isinstance(t, str) else t
        return tx0 + (t - cs(start)) * (tx1 - tx0) / (cs(end) - cs(start))

    def dur(a, b):
        d = round(cs(b) - cs(a))
        return f"{d // 60}분 {d % 60}초" if d >= 120 else f"{d}초"

    f.line(tx0, ay, tx1 + 8, ay, sw=1.0)
    for m in range(int(cs(start)), int(cs(end)) + 1, 60):
        f.line(sx(m), ay, sx(m), ay + 5, sw=1.0)
        f.text(sx(m), ay + 20, f"{m // 3600}:{m % 3600 // 60:02d}", size=12)
    f.text((tx0 + tx1) / 2, ay + 40, "시각 (KST)", size=13)
    for t in restarts:
        f.dot(sx(t), ay, r=4, sw=1.0, fill=INK)
        f.text(sx(t), ay - 14, "재시작", size=13)
    f.cross(sx(fault), ay, r=4)
    f.text(sx(fault), ay - 14, "장애", size=13)
    for t in [first_auto] + archived:
        f.dot(sx(t), ay, r=3, sw=1.0)
    f.text(sx(first_auto), ay - 14, "첫 자동 전환", size=13)
    gap = round(cs(archived[1]) - cs(archived[0]))
    f.text(sx(archived[2]), ay - 14, f"{gap}초 간격", size=13)
    for a, b in ((restarts[0], fault), (restarts[1], first_auto)):
        span(f, sx(a), sx(b), 102)
        f.text((sx(a) + sx(b)) / 2, 92, f"전환 없음 {dur(a, b)}", size=13)
    a = cs(restarts[1])
    span(f, sx(a), sx(a + checkpoint_timeout), 52, dashed=True)
    f.text((sx(a) + sx(a + checkpoint_timeout)) / 2, 42, f"checkpoint_timeout {checkpoint_timeout}초", size=13)
    sub(f, (tx0 + tx1) / 2, 228, "b", "재시작 뒤의 WAL 전환")

    part_c.keys(f, 10, 254, [("box", "응답받은 주문"), ("shade", "손실")])
    part_c.keys(f, 330, 254, [("fill", "재시작"), ("cross", "장애"), ("dot", "WAL 전환"), ("dashed", "추정")])
    f.save("cw-archive-timeout-trace")


def detect_delay():
    """for 30초 규칙이 통지되기까지(기준선 app-down 한 건). 규칙만 보면 30초, 실제는 98.9초."""
    f = Fig(W, 268)
    x0, x1 = 110, 790
    sx = lambda s: x0 + (x1 - x0) * s / 100
    ya, yb = 82, 150

    # 기준: 규칙만 보면
    f.text(10, ya + 5, "규칙만 보면", size=13, anchor="start")
    f.rect(sx(0), ya - 11, sx(30) - sx(0), 22, rx=0, sw=1.0, dashed=True)
    f.text((sx(0) + sx(30)) / 2, ya + 5, "for 30초", size=12)

    # 실제
    f.text(10, yb + 5, "실제 통지", size=13, anchor="start")
    f.rect(sx(0), yb - 11, sx(55.6) - sx(0), 22, rx=0, sw=1.0)
    f.rect(sx(55.6), yb - 11, sx(98.9) - sx(55.6), 22, rx=0, sw=1.0, fill=FILL)
    f.text((sx(0) + sx(55.6)) / 2, yb + 5, "① 수집 ② 평가 ③ for 대기(pending)", size=12)
    f.text((sx(55.6) + sx(98.9)) / 2, yb + 5, "④ 질의 지연 ⑤ 묶음 대기", size=12)
    f.text((sx(0) + sx(55.6)) / 2, yb + 30, "15초 · 15초 · 30초가 들어 있음", size=12, fill=GREY)
    f.text((sx(55.6) + sx(98.9)) / 2, yb + 30, "30초 · 10초가 들어 있음", size=12, fill=GREY)

    # 사건 표시
    for v, s in ((0, "장애"), (55.6, "발생(firing) · startsAt"), (98.9, "통지 도착")):
        f.line(sx(v), 34, sx(v), yb - 11, dashed=True, sw=1.0, stroke=GREY)
        if v > 90:
            f.text(sx(v) - gf.text_width(s, 12), 26, s, size=12, fill=GREY, anchor="start")
        else:
            f.text(sx(v), 26, s, size=12, fill=GREY, anchor="start" if v == 0 else "middle")
    # 축
    yax = 214
    f.line(x0, yax, x1 + 10, yax, sw=1.0)
    for v in range(0, 101, 10):
        f.line(sx(v), yax, sx(v), yax + 5, sw=1.0)
        f.text(sx(v), yax + 20, str(v), size=12)
    f.line(sx(30), ya + 11, sx(30), yb - 11, dashed=True, sw=1.0, stroke=GREY)
    for v in (55.6, 98.9):
        f.line(sx(v), yb + 11, sx(v), yax, dashed=True, sw=1.0, stroke=GREY)
    f.label(sx(55.6), yax - 8, "55.6", size=12)
    f.label(sx(98.9), yax - 8, "98.9", size=12)
    f.text((x0 + x1) / 2, yax + 42, "장애 뒤 경과 시간(초)", size=13)
    f.save("cw-detect-delay")


# ---------------------------------------------------------------------------
# 4장: 설계
# ---------------------------------------------------------------------------
def two_networks():
    """서비스망과 격리망. 두 망을 잇는 길은 ①②③ 하나뿐이고, 격리망에서 호스트로 들어오는 길은 막혀 있다."""
    f = Fig(W, 520)
    actor(f, 150, 8, 180, 40, "인터넷 · 바깥 대역")
    zone(f, 10, 62, 800, 412, "물리 호스트 192.168.0.12")
    node(f, 420, 84, 160, 50, "호스트", "Ansible · ssh -R")

    # 서비스망
    zone(f, 30, 190, 400, 266, "ti-svc 192.168.80.0/24 (NAT)")
    node(f, 44, 244, 86, 44, "ti-lb-1")
    node(f, 160, 226, 90, 34, "ti-web-1")
    node(f, 160, 272, 90, 34, "ti-web-2")
    node(f, 290, 230, 110, 44, "ti-db-1")
    cyl(f, 300, 288, 90, 44, "운영 DB", shade=True)
    f.line(345, 274, 345, 290, sw=1.0)
    flow(f, [(130, 266), (160, 243)])
    flow(f, [(130, 266), (160, 289)])
    flow(f, [(250, 243), (290, 252)])
    flow(f, [(250, 289), (290, 252)])
    node(f, 44, 370, 110, 40, "ti-obs-1")
    node(f, 290, 366, 140, 46, "ti-backup-1", "S3 :8080")

    # 격리망
    zone(f, 560, 190, 240, 266, "ti-restore (격리)")
    f.text(568, 420, "192.168.81.0/24", size=12, anchor="start", fill=GREY)
    f.text(568, 438, "mode=none", size=12, anchor="start", fill=GREY)
    node(f, 600, 280, 170, 44, "ti-restore-1 (.10)", dashed=True)
    cyl(f, 640, 342, 90, 44, "복원 DB", shade=True)
    f.line(685, 324, 685, 344, sw=1.0)

    # 바깥과의 통신
    flow(f, [(200, 190), (200, 47)], "NAT", at=(200, 120))
    blocked(f, [(280, 47), (280, 182)])
    blocked(f, [(785, 280), (785, 28), (338, 28)])
    blocked(f, [(560, 440), (440, 440)])
    # 격리망 → 호스트 자신(입력)
    blocked(f, [(600, 310), (545, 310), (545, 142)])
    f.text(553, 172, "호스트 입력", size=12, anchor="start")

    # ① 호스트가 VM에 SSH를 건다 ② VM 안의 요청이 그 연결을 거꾸로 타고 호스트로 ③ 호스트가 S3로 넘긴다
    conn(f, [(580, 100), (740, 100), (740, 278)])
    f.label(660, 94, "① SSH 접속", size=12)
    flow(f, [(700, 280), (700, 122), (580, 122)], sw=BOLD)
    f.label(640, 128, "②", size=13)
    flow(f, [(480, 134), (480, 380), (430, 380)], sw=BOLD)
    f.label(480, 260, "③", size=13)

    legend_items(f, 30, 506, [("solid", "요청"), ("bold", "복구 검증의 길"), ("conn", "연결을 거는 방향"), ("blocked", "차단")])
    f.save("cw-two-networks")


def network_topology():
    """네트워크 구성. 호스트가 VM에 거는 연결과, 격리망에서 호스트 자신으로 들어오는 길(입력)의 차단을 더 그린다."""
    BUS = 2.2
    f = Fig(W, 488)
    zone(f, 10, 10, 800, 70, "바깥 네트워크 192.168.0.0/24")
    actor(f, 265, 30, 130, 40, "공유기 192.168.0.1")
    actor(f, 410, 30, 120, 40, "사용자 PC")

    zone(f, 10, 130, 800, 320, "물리 호스트")
    node(f, 300, 146, 200, 44, "랜카드 enp3s0", "192.168.0.12")
    node(f, 40, 216, 740, 44, "호스트 커널", "라우팅 · NAT · 방화벽")
    f.line(400, 190, 400, 216, sw=1.0)

    flow(f, [(330, 146), (330, 70)])
    f.text(322 - gf.text_width("나가는 연결", 12), 110, "나가는 연결", size=12, anchor="start")
    flow(f, [(470, 70), (470, 146)])
    f.text(478, 110, "SSH", size=12, anchor="start")
    blocked(f, [(620, 80), (620, 204)])
    f.text(628, 110, "밖 → VM", size=12, anchor="start")

    zone(f, 24, 300, 560, 136, "ti-svc 192.168.80.0/24")
    by = 356
    f.line(33, by, 577, by, sw=BUS)
    f.text(33, by - 8, "virbr2 192.168.80.1", size=12, anchor="start")
    flow(f, [(305, by), (305, 260)])
    f.text(313, 290, "VM → 밖", size=12, anchor="start")
    flow(f, [(230, 260), (230, by)])
    f.text(222 - gf.text_width("호스트 → VM", 12), 290, "호스트 → VM", size=12, anchor="start")
    vms = [("ti-lb-1", 51), ("ti-web-1", 11), ("ti-web-2", 12), ("ti-db-1", 21), ("ti-backup-1", 31), ("ti-obs-1", 41)]
    for i, (name, octet) in enumerate(vms):
        x = 33 + i * 92
        f.line(x + 42, by, x + 42, 378, sw=1.0)
        node(f, x, 378, 84, 44, name, f".{octet}")

    zone(f, 612, 300, 184, 136, "ti-restore .81.0/24", dashed=True)
    f.line(628, by, 784, by, sw=BUS)
    f.text(628, by - 22, "virbr1", size=12, anchor="start")
    f.text(628, by - 8, "192.168.81.1", size=12, anchor="start")
    f.line(706, by, 706, 378, sw=1.0)
    node(f, 651, 378, 110, 44, "ti-restore-1", ".10", dashed=True)
    blocked(f, [(772, by), (772, 272)])
    f.text(778, 290, "전달", size=12, anchor="start")
    blocked(f, [(725, by), (725, 272)])
    f.text(731, 290, "입력", size=12, anchor="start")
    blocked(f, [(628, by), (598, by)])

    ly = 474
    f.line(30, ly - 4, 54, ly - 4, sw=BUS)
    f.text(60, ly, "가상 스위치", size=12, anchor="start")
    legend_items(f, 60 + gf.text_width("가상 스위치", 12) + 22, ly, [("solid", "허용된 연결 · 요청"), ("blocked", "차단")])
    f.save("cw-network-topology")


def restore_isolation():
    """격리 VM이 백업을 받는 길(①②③), 복호화 키가 들어가는 길(④), 끝난 뒤의 삭제(⑤)."""
    f = Fig(W, 382)
    zone(f, 10, 8, 280, 262, "격리망 ti-restore")
    zone(f, 24, 32, 252, 222, "ti-restore-1 (검증 때만)")
    node(f, 36, 64, 90, 44, "WAL-G", "restore 계정")
    node(f, 156, 64, 110, 44, "터널 입구", "127.0.0.1:18080")
    doc(f, 36, 156, 100, 44, "/etc/wal-g/env")
    f.line(81, 108, 81, 156, sw=1.0, dashed=True)

    zone(f, 330, 8, 170, 262, "호스트")
    node(f, 350, 64, 130, 44, "Ansible", "ssh -R")
    doc(f, 350, 156, 130, 44, "ansible/.secrets")
    node(f, 350, 216, 130, 40, "restore-verify.sh")

    zone(f, 540, 8, 270, 262, "서비스망 ti-svc")
    node(f, 556, 64, 110, 44, "ti-backup-1", "S3 :8080")
    cyl(f, 714, 62, 86, 48, "pg-backups")
    node(f, 714, 176, 86, 44, "ti-db-1", "운영 DB")
    flow(f, [(666, 80), (714, 80)])
    f.text(690, 74, "읽기", size=12)
    blocked(f, [(666, 100), (704, 100)])
    f.text(690, 124, "쓰기 · 삭제", size=12)

    # ① 호스트가 VM에 SSH를 건다 ② VM 안의 요청이 그 연결을 거꾸로 타고 호스트로 ③ 호스트가 S3로 넘긴다
    conn(f, [(380, 108), (380, 136), (278, 136)])
    f.label(326, 130, "① SSH 접속", size=12)
    flow(f, [(126, 86), (156, 86)])
    flow(f, [(266, 86), (350, 86)], sw=BOLD)
    f.label(308, 80, "②", size=13)
    flow(f, [(480, 86), (556, 86)], sw=BOLD)
    f.label(518, 80, "③", size=13)
    # ④ 키 파일 배포(같은 SSH 연결, no_log) ⑤ 끝나면 VM 삭제(관리 명령)
    flow(f, [(350, 178), (136, 178)])
    f.label(232, 172, "④ 키", size=13)
    flow(f, [(350, 236), (278, 236)], dashed=True)
    f.label(314, 230, "⑤", size=13)

    actor(f, 30, 296, 100, 36, "인터넷")
    blocked(f, [(80, 270), (80, 290)])
    blocked(f, [(200, 270), (200, 314), (756, 314), (756, 226)])
    blocked(f, [(290, 258), (322, 258)])
    f.text(306, 286, "호스트 입력", size=12, fill=GREY)

    legend_items(f, 10, 370, [("solid", "요청 · 파일"), ("bold", "복구 검증의 길"), ("conn", "연결을 거는 방향"),
                              ("dashed", "관리 명령"), ("blocked", "차단")])
    f.save("cw-restore-isolation")


def storage_decision():
    """MinIO를 Ceph RGW로 바꾼 의사결정 나무. 객체 잠금과 자동 업데이트 보류의 대가를 함께 적는다."""
    f = Fig(W, 486)
    mid, bold = 410, 2.2
    note = lambda x, y, s, anchor="middle", fill=INK: f.text(x, y, s, size=12, anchor=anchor, fill=fill)

    node(f, mid - 75, 10, 150, 36, "MinIO 다운로드 410")
    flow(f, [(mid, 46), (mid, 70)], sw=bold)
    diamond(f, mid, 106, 220, 72, "보안 업데이트", "지속 여부")
    flow(f, [(520, 106), (580, 106)], dashed=True)
    note(548, 100, "예")
    node(f, 580, 88, 110, 36, "MinIO 유지", dashed=True)
    flow(f, [(mid, 142), (mid, 170)], sw=bold)
    note(mid + 10, 160, "아니오", anchor="start")

    diamond(f, mid, 206, 200, 72, "S3 호환", "후보 비교")
    cy = 290
    flow(f, [(310, 206), (150, 206), (150, cy)], "버전 관리 · 객체 잠금 없음", at=(150, 256), dashed=True)
    flow(f, [(510, 206), (670, 206), (670, cy)], "메타데이터 관리 필요", at=(670, 256), dashed=True)
    flow(f, [(mid, 242), (mid, cy)], "오픈소스 클라우드의 표준", at=(mid, 268), sw=bold)
    node(f, 90, cy, 120, 34, "Garage", dashed=True)
    node(f, 610, cy, 120, 34, "SeaweedFS", dashed=True)
    node(f, mid - 65, cy, 130, 34, "Ceph RGW", sw=bold)
    note(mid + 72, cy + 13, "객체 잠금: 지원", anchor="start", fill=GREY)
    note(mid + 72, cy + 29, "이 구성: 미사용", anchor="start", fill=GREY)

    bus, my = 346, 396
    fixes = [(245, "무거움", ("MicroCeph", "OSD 메모리 1GB")), (410, "단일 노드", ("OSD 3개", "3중 복제")),
             (575, "자동 업데이트", ("snap refresh --hold", "대가: 손으로 갱신"))]
    f.line(mid, cy + 34, mid, bus, sw=1.0)
    f.line(fixes[0][0], bus, fixes[-1][0], bus, sw=1.0)
    for c, weak, lines in fixes:
        flow(f, [(c, bus), (c, my)], weak, at=(c, 376))
        node(f, c - 80, my, 160, 44, *lines)

    legend(f, 30, 474, [("bold", "채택"), ("dashed", "기각"), ("solid", "단점 → 보완 구성")])
    f.save("cw-storage-decision")


def scope_recovery():
    _redraw(part_n.scope_recovery, "cw-scope-recovery", {"객체 잠금 없음": "객체 잠금 미사용"})


def healthcheck_gap():
    """상태 점검의 빈틈에 '2초 간격 × 연속 실패 2회 = 최대 4초'를 이름표로 단다(haproxy.cfg.j2: inter 2s fall 2)."""
    def extra(f):
        ya = 84
        for x in ((120 + 195) / 2, (195 + 270) / 2):
            f.text(x, ya - 13, "2초", size=12)
        f.text(195, ya + 26, "점검 간격 2초 × 연속 실패 2회 = 최대 4초", size=12, fill=GREY)
    _redraw(part_j.healthcheck_gap, "cw-healthcheck-gap", extra=extra)


# ---------------------------------------------------------------------------
# 5장: 평가
# ---------------------------------------------------------------------------
def eval_loop():
    _redraw(part_k.eval_loop, "cw-eval-loop", {"독립 감사": "교차 검토(AI)"})


def chaos_timeline():
    """디스크 손실 한 번의 시간 순서. 아래 줄은 운영이라면 측정 RTO 앞에 붙는 감지·판단 시간(미측정)이다."""
    sample = sorted(gf.plain_disk_loss("10s"), key=lambda r: r["measured_rpo_seconds"])
    if not sample:
        sys.exit("cw-chaos-timeline: 조건 없는 10초 주기 disk-loss 실행이 없다")
    run = sample[len(sample) // 2]
    clock, rpo, rto = run["clock"], run["measured_rpo_seconds"], run["measured_rto_seconds"]
    cs = part_c.clock_s
    t0 = cs(clock["fault"])
    t_load, t_lost = -float(run["warmup_seconds"]), -rpo
    t_rec = cs(clock["recover_start"]) - t0
    t_ok = cs(clock["first_ok_after_recovery"]) - t0
    t_end = cs(clock["recover_playbook_end"]) - t0

    f = Fig(W, 300)
    lo, hi = math.floor(t_load / 10) * 10, math.ceil((t_end + 1) / 10) * 10
    x0, x1, ay = 50, 770, 170
    far, near = 24, 62

    def sx(t):
        return x0 + (t - lo) * (x1 - x0) / (hi - lo)

    part_c.haxis(f, x0 - 10, x1 + 10, ay, [(t, str(t)) for t in range(lo, hi + 1, 10)], "장애 주입 기준 시간 (초)", sx)

    def event(t, y, *lines):
        for i, s in enumerate(lines):
            f.text(sx(t), y + i * 18, s, size=13)
        f.line(sx(t), y + (len(lines) - 1) * 18 + 7, sx(t), ay - 4, sw=1.0)
        f.dot(sx(t), ay, r=4, sw=1.0, fill=INK)

    event(t_load, near, "① 부하 시작")
    event(t_lost, near, "② 첫 손실 주문")
    event((0 + t_rec) / 2, far, "③ 장애 주입", "④ 복구 시작")
    event(t_ok, near, "⑤ 서비스 회복")
    event(t_end, far, "⑥ 복구 종료")

    span(f, sx(t_lost), sx(0), 96)
    s = f"측정 RPO {rpo}초"
    f.label(sx(t_lost) - 12 - gf.text_width(s, 13) / 2, 100, s, size=13)
    span(f, sx(0), sx(t_ok), 132)
    f.label((sx(0) + sx(t_ok)) / 2, 124, f"측정 RTO {rto}초", size=13)

    # 운영이라면: ③과 ④ 사이에 사람이 알아채고 판단하는 시간이 들어간다(이 실험은 스크립트가 바로 복구를 시작했다)
    yr = 262
    f.text(10, yr + 4, "운영이라면", size=12, anchor="start", fill=GREY)
    wd = 150
    f.rect(sx(0), yr - 10, wd, 20, rx=0, sw=1.0, dashed=True)
    f.text(sx(0) + wd / 2, yr + 5, "감지 · 판단(미측정)", size=12)
    f.rect(sx(0) + wd, yr - 10, sx(t_ok) - sx(0), 20, rx=0, sw=1.0, fill=FILL)
    f.text(sx(0) + wd + (sx(t_ok) - sx(0)) / 2, yr + 5, "측정 RTO", size=12)
    f.line(sx(0), ay + 46, sx(0), yr - 10, dashed=True, sw=1.0, stroke=GREY)
    f.save("cw-chaos-timeline")


def alert_before_after():
    """알림 개선 전후. 합계(12 → 6)에 넣은 실행의 막대는 굵은 테두리다."""
    comp = gf.alert_comparison()
    if comp is None:
        return
    runs = gf.comparison_runs(comp)
    after_tags = [gf.run_tag(r) for r in comp["after_runs"]]
    fills = ["#ffffff"] + part_e.RUN_FILLS[:len(after_tags)]
    n_slot = len(fills)

    rows = []
    for n in runs:
        alerts = list(comp["scenarios"][n]["before"]["cause_latency_seconds"])
        rows += [(n, a, k == 0) for k, a in enumerate(alerts)] or [(n, None, True)]
    lat_values = [v for n, alert, _ in rows if alert for r in [runs[n][0]] + runs[n][1]
                  for v in [r["first"].get(alert)] if v is not None]
    step = next((s for s in (10, 20, 30, 60, 100, 120, 200, 300, 600) if max(lat_values) / s <= 10), 600)
    axis_max = -(-int(max(lat_values) + 1) // step) * step
    top_count = max(len(r["firing"]) for b, a in runs.values() for r in [b] + a)

    top, pitch = 14, 13
    row_h = pitch * n_slot + 7
    axis_y = top + len(rows) * row_h + 4
    ax0, ax1 = 118, 268
    lab_x = 318
    bx0, bx1 = 470, 780
    f = Fig(W, axis_y + 96)

    def slot_y(cy, j):
        return cy + (j - (n_slot - 1) / 2) * pitch

    for i, (name, alert, first) in enumerate(rows):
        cy = top + i * row_h + row_h / 2
        before, afters = runs[name]
        used_after = comp["scenarios"][name]["after"]["run"]
        if first:
            f.text(20, cy + 4.5, name, size=13, anchor="start")
            for r in [before] + afters:
                j = 0 if r is before else 1 + after_tags.index(gf.run_tag(r["run"]))
                used = r is before or r["run"] == used_after
                count = len(r["firing"])
                y = slot_y(cy, j)
                w = count * (ax1 - ax0) / top_count
                if count:
                    f.rect(ax0, y - 4.5, w, 9, rx=0, sw=BOLD if used else 1.0, fill=fills[j])
                elif used:
                    f.line(ax0, y - 5, ax0, y + 5, sw=BOLD)
                f.text(ax0 + w + 6, y + 4, str(count), size=12, anchor="start")
        if alert:
            f.text(lab_x, cy + 4.5, alert, size=13, anchor="start")
            for r in [before] + afters:
                v = r["first"].get(alert)
                if v is not None:
                    j = 0 if r is before else 1 + after_tags.index(gf.run_tag(r["run"]))
                    f.dot(bx0 + v * (bx1 - bx0) / axis_max, slot_y(cy, j), r=4, sw=1.0, fill=fills[j])
    part_e.xaxis(f, ax0, ax1, axis_y, top_count, 1, "건", top=top)
    part_e.xaxis(f, bx0, bx1, axis_y, axis_max, step, "초", top=top)
    t = comp["firing_notifications_total"]
    sub(f, (ax0 + ax1) / 2, axis_y + 42, "a", "발생 통지 수")
    sub(f, (bx0 + bx1) / 2, axis_y + 42, "b", "원인 알림 감지 시간")
    part_e.marks_legend(f, 20, axis_y + 68, [("box", fill, s) for fill, s in zip(fills, part_e.run_names(after_tags))])
    x = 20
    f.rect(x, axis_y + 78, 16, 10, rx=0, sw=BOLD)
    f.text(x + 24, axis_y + 88, f"합계 {t['before']}건 → {t['after']}건에 넣은 실행(시나리오마다 하나)",
           size=12, anchor="start")
    f.save("cw-alert-before-after")


def patch_failrate():
    """패치 실행별 실패율(%). 나란히 비교할 수 있는 12/2의 두 실행만 진하게, 옛 부하 도구로 잰 12/1 실행은 회색 점선."""
    runs = gf.patch_runs()
    if not runs:
        return
    row_h, top = 28, 42
    rates = [100 * r["result"]["requests_failed"] / r["result"]["requests_total"] for r in runs]
    axis = max(2, math.ceil(max(rates)))
    ax0, ax1 = 470, 760
    ay = top + len(runs) * row_h + 4
    f = Fig(W, ay + 82)
    for x, s in [(20, "실행"), (120, "방식"), (220, "한 일"), (360, "부하 도구")]:
        f.text(x, 28, s, size=13, anchor="start", fill=GREY)
    f.line(20, top - 6, 450, top - 6, sw=1.0)

    def sx(p):
        return ax0 + p * (ax1 - ax0) / axis

    for i, (r, rate) in enumerate(zip(runs, rates)):
        cy = top + i * row_h + row_h / 2
        res = r["result"]
        new_tool = r["name"].startswith("20261202")
        col = INK if new_tool else GREY
        did = "실제 패치" if r["packages_changed"][0] else ("재시작 재현" if r["simulated"] else "변경 없음")
        nm = r["name"]
        f.text(20, cy + 4.5, f"{nm[4:6]}/{nm[6:8]} {nm[9:11]}:{nm[11:13]}", size=13, anchor="start", fill=col)
        f.text(120, cy + 4.5, part_f.MODE_KO.get(r["mode"], r["mode"]), size=13, anchor="start", fill=col)
        f.text(220, cy + 4.5, did, size=13, anchor="start", fill=col)
        f.text(360, cy + 4.5, "새(정시 전송)" if new_tool else "옛(차례 전송)", size=13, anchor="start", fill=col)
        w = sx(rate) - ax0
        if new_tool:
            if w > 0:
                f.rect(ax0, cy - 7, w, 14, rx=0, sw=BOLD, fill=FILL)
            else:
                f.line(ax0, cy - 7, ax0, cy + 7, sw=BOLD)
        elif w > 0:
            f.rect(ax0, cy - 7, w, 14, rx=0, sw=1.0, dashed=True, stroke=GREY)
        f.text(ax0 + max(w, 0) + 6, cy + 4.5, f"{rate:.1f}%  ({res['requests_failed']}/{res['requests_total']:,})",
               size=12, anchor="start", fill=col)
    f.line(ax0, top, ax0, ay, sw=1.0)
    f.line(ax0, ay, ax1, ay, sw=1.0)
    for v in range(0, axis + 1):
        f.line(sx(v), ay, sx(v), ay + 5, sw=1.0)
        f.text(sx(v), ay + 19, str(v), size=12)
    f.text((ax0 + ax1) / 2, ay + 38, "실패율 (%)", size=13)
    yl = ay + 70
    f.rect(20, yl - 10, 22, 12, rx=0, sw=BOLD, fill=FILL)
    f.text(48, yl, "비교 대상(12/2, 같은 부하 도구)", size=12, anchor="start")
    f.rect(270, yl - 10, 22, 12, rx=0, sw=1.0, dashed=True, stroke=GREY)
    f.text(298, yl, "나란히 비교 불가(옛 도구, 실패를 적게 셈)", size=12, anchor="start", fill=GREY)
    f.save("cw-patch-failrate")


def hardening_lynis():
    """하드닝 전후의 Lynis 강화 지수(0~100, 100이 만점)와 지적 건수."""
    rows = gf.hardening_audit()
    if rows is None:
        return
    top, row_h, pitch = 30, 36, 13
    axis_y = top + len(rows) * row_h + 4
    ax0, ax1 = 120, 400
    bx0, bx1 = 480, 760
    s_step = 10
    s_max = -(-(max(max(r["suggestions"]) for r in rows) + 1) // s_step) * s_step
    fills = ["#ffffff", FILL]
    f = Fig(W, axis_y + 76)
    for i, r in enumerate(rows):
        cy = top + i * row_h + row_h / 2
        f.text(20, cy + 4.5, r["host"], size=13, anchor="start")
        for x0, x1, vmax, pair in ((ax0, ax1, 100, r["index"]), (bx0, bx1, s_max, r["suggestions"])):
            for j, v in enumerate(pair):
                y = cy + (j - 0.5) * pitch
                w = v * (x1 - x0) / vmax
                if v:
                    f.rect(x0, y - 4.5, w, 9, rx=0, sw=1.0, fill=fills[j])
                f.text(x0 + w + 6, y + 4, str(v), size=12, anchor="start")
    f.line(ax1, top - 6, ax1, axis_y, dashed=True, sw=1.0)
    f.text(ax1, top - 12, "만점 100", size=12, anchor="end", fill=GREY)
    part_e.xaxis(f, ax0, ax1, axis_y, 100, 20, "", top=top)
    part_e.xaxis(f, bx0, bx1, axis_y, s_max, s_step, "건", top=top)
    sub(f, (ax0 + ax1) / 2, axis_y + 42, "a", "Lynis 강화 지수(0~100)")
    sub(f, (bx0 + bx1) / 2, axis_y + 42, "b", "지적 건수")
    part_e.marks_legend(f, 20, axis_y + 68, [("box", fills[0], "하드닝 전"), ("box", fills[1], "하드닝 후")])
    f.save("cw-hardening-lynis")


def audit_map():
    rep = {"독립 감사": "교차 검토", "영역 4개": "AI 세션 4개", "결함 13건 · 감사자 등급 높음 없음": "결함 13건 · 검토자 등급 높음 없음",
           "감사자에게 주지 않음": "검토자에게 주지 않음"}
    _redraw(part_o.audit_map, "cw-audit-map", rep)


FIGS = {
    "cw-problem-map": problem_map,
    "cw-symptom-cause": symptom_cause,
    "cw-archive-timeout-trace": archive_timeout_trace,
    "cw-detect-delay": detect_delay,
    "cw-two-networks": two_networks,
    "cw-network-topology": network_topology,
    "cw-restore-isolation": restore_isolation,
    "cw-storage-decision": storage_decision,
    "cw-scope-recovery": scope_recovery,
    "cw-healthcheck-gap": healthcheck_gap,
    "cw-eval-loop": eval_loop,
    "cw-chaos-timeline": chaos_timeline,
    "cw-alert-before-after": alert_before_after,
    "cw-patch-failrate": patch_failrate,
    "cw-hardening-lynis": hardening_lynis,
    "cw-audit-map": audit_map,
}
