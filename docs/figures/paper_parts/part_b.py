"""논문용 그림: 접근 통제, 디스크 구성, 백업 흐름·일정·실행 순서, 저장소 교체 판단."""
import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, cyl, actor, doc, diamond, zone, flow, blocked, legend, sub

W = 820


def note(f, x, y, s, anchor="middle"):
    """선 옆이나 위에 두는 작은 이름표(바탕 없음)."""
    f.text(x, y, s, size=12, anchor=anchor)


# ---------------------------------------------------------------------------
def access_control():
    mport = gf.group_var("haproxy_metrics_port")
    f = Fig(W, 492)

    # 출발지
    actor(f, 30, 14, 140, 40, "외부 네트워크")
    node(f, 230, 14, 270, 40, "호스트 192.168.80.1")
    node(f, 695, 14, 110, 40, "ti-obs-1")

    # 로드밸런서
    zone(f, 10, 110, 800, 150, "로드밸런서 ti-lb-1")
    node(f, 230, 138, 120, 40, "HAProxy :80")
    node(f, 380, 138, 120, 40, "sshd :22")
    node(f, 700, 138, 100, 40, f"지표 :{mport}")
    node(f, 380, 206, 120, 40, "관리 소켓")
    flow(f, [(440, 178), (440, 206)])
    note(f, 448, 197, "socat", anchor="start")

    blocked(f, [(100, 54), (100, 98)])
    note(f, 112, 82, "NAT", anchor="start")
    flow(f, [(290, 54), (290, 138)], "80", at=(290, 84))
    flow(f, [(440, 54), (440, 138)], "22", at=(440, 84))
    flow(f, [(750, 54), (750, 138)], f"{mport}", at=(750, 84))

    # 웹 서버
    zone(f, 10, 280, 500, 170, "웹 서버 ti-web-1 · ti-web-2")
    node(f, 230, 308, 120, 40, "Nginx :80")
    node(f, 220, 386, 140, 44, "gunicorn · Flask", "127.0.0.1:8000")
    node(f, 400, 308, 90, 40, "sshd :22")
    flow(f, [(290, 178), (290, 308)], "80", at=(290, 274))
    flow(f, [(290, 348), (290, 386)])
    note(f, 298, 372, "8000", anchor="start")

    # DB 서버
    zone(f, 540, 280, 270, 170, "DB 서버 ti-db-1")
    node(f, 560, 308, 80, 40, "sshd :22")
    node(f, 560, 386, 150, 44, "PostgreSQL :5432")
    flow(f, [(360, 408), (560, 408)])
    note(f, 450, 402, "5432")

    # 호스트의 SSH는 모든 VM으로
    f.line(440, 96, 525, 96, sw=1.0)
    f.line(525, 96, 525, 328, sw=1.0)
    flow(f, [(525, 328), (490, 328)])
    flow(f, [(525, 328), (560, 328)])
    f.dot(440, 96, r=2.5, sw=1.0, fill=INK)
    f.dot(525, 328, r=2.5, sw=1.0, fill=INK)

    # 호스트 → 5432 차단
    blocked(f, [(500, 34), (670, 34), (670, 374)])
    f.label(670, 84, "5432", size=12)

    legend(f, 30, 478, [("solid", "허용"), ("blocked", "차단")])
    f.save("access-control")


# ---------------------------------------------------------------------------
def storage_layout():
    f = Fig(W, 300)
    zone(f, 10, 10, 800, 190, "스토리지 풀 ti-pool")
    cyl(f, 325, 26, 170, 60, "기본 이미지", "Ubuntu 24.04")

    def sx(i):
        return 27 + i * 78

    cw, dy, dh, bus = 64, 128, 56, 108
    # (칸, 이름표, 크기, 데이터 디스크인가)
    disks = [(0, "OS", "10GB", False), (1, "OS", "10GB", False), (2, "OS", "10GB", False),
             (3, "OS", "10GB", False), (4, "데이터", "20GB", True),
             (5, "OS", "20GB", False), (6, "OSD", "15GB", True), (7, "OSD", "15GB", True), (8, "OSD", "15GB", True),
             (9, "OS", "40GB", False)]
    vy = 226
    for i, name, size, data in disks:
        cx = sx(i) + cw / 2
        cyl(f, sx(i), dy, cw, dh, name, size, shade=data)
        f.line(cx, dy + dh, cx, vy, sw=1.0)
        if not data:
            f.line(cx, dy, cx, bus, dashed=True, sw=1.0)
    f.line(sx(0) + cw / 2, bus, sx(9) + cw / 2, bus, dashed=True, sw=1.0)
    flow(f, [(410, bus), (410, 86)], dashed=True)

    vms = [("ti-web-1", 0, 0), ("ti-web-2", 1, 1), ("ti-lb-1", 2, 2), ("ti-db-1", 3, 4), ("ti-backup-1", 5, 8),
           ("ti-obs-1", 9, 9)]
    for name, a, b in vms:
        x = sx(a) - (4 if a == b else 0)
        w = sx(b) + cw - sx(a) + (8 if a == b else 0)
        node(f, x, vy, w, 36, name)

    f.line(30, 284, 54, 284, sw=1.0)
    f.text(60, 288, "디스크 연결", size=12, anchor="start")
    legend(f, 160, 288, [("dashed", "backing file 참조"), ("shade", "데이터 디스크")])
    f.save("storage-layout")


# ---------------------------------------------------------------------------
def backup_flow():
    f = Fig(W, 284)
    y1, y2 = 72, 196

    zone(f, 10, 10, 280, 112, "ti-db-1")
    cyl(f, 22, y1 - 30, 96, 56, "PostgreSQL")
    node(f, 152, y1 - 22, 126, 44, "WAL-G", "압축 · 암호화")
    flow(f, [(118, y1), (152, y1)])

    zone(f, 10, 134, 280, 112, "모든 VM")
    doc(f, 22, y2 - 26, 96, 52, "/etc")
    node(f, 152, y2 - 22, 126, 44, "Restic", "중복 제거 · 암호화")
    flow(f, [(118, y2), (152, y2)])

    zone(f, 330, 10, 480, 236, "ti-backup-1 Ceph")
    node(f, 346, 44, 110, 178, "S3 게이트웨이", "RGW :8080")
    flow(f, [(278, y1), (346, y1)])
    note(f, 311, y1 - 7, "walg")
    flow(f, [(278, y2), (346, y2)])
    note(f, 311, y2 - 7, "restic")

    cyl(f, 536, y1 - 30, 124, 56, "pg-backups")
    cyl(f, 536, y2 - 30, 124, 56, "file-backups")
    flow(f, [(456, y1), (536, y1)])
    flow(f, [(456, y2), (536, y2)])
    blocked(f, [(456, y1 + 12), (528, y2 - 34)])
    blocked(f, [(456, y2 - 12), (528, y1 + 34)])

    zone(f, 700, 34, 100, 200, "복제 풀 size 3")
    for i in range(3):
        cyl(f, 722, 58 + i * 58, 56, 44, f"osd.{i + 1}")
    flow(f, [(660, y1), (700, y1)])
    flow(f, [(660, y2), (700, y2)])

    legend(f, 30, 270, [("solid", "백업 데이터"), ("blocked", "다른 계정의 버킷 접근 거부")])
    f.save("backup-flow")


# ---------------------------------------------------------------------------
def backup_schedule():
    f = Fig(W, 226)
    x0, per_h = 164, 26

    def hx(hour):
        return x0 + hour * per_h

    # (이름, 실행 시각들, 매일인가). 시각이 없으면 계속 실행
    lanes = [("WAL 보관", None, True), ("DB 전체 백업", (2,), True), ("DB 변경분 백업", (8, 14, 20), True),
             ("설정 파일 백업", (3,), True), ("저장소 정리 · 검사", (4,), False)]
    for i, (name, hours, daily) in enumerate(lanes):
        y = 26 + i * 30
        f.text(14, y + 4, name, size=13, anchor="start")
        f.line(x0, y, hx(24), y, sw=0.5, stroke=GREY)
        if hours is None:
            f.rect(x0, y - 5, 24 * per_h, 10, rx=0, sw=1.0, fill=FILL)
            continue
        for hour in hours:
            f.dot(hx(hour), y, r=5, sw=1.0, fill=INK if daily else "#ffffff")
            f.text(hx(hour), y - 9, f"{hour:02d}:00", size=12)

    ay = 172
    f.line(x0, ay, hx(24), ay, sw=1.0)
    for hour in range(0, 25):
        big = hour % 2 == 0
        f.line(hx(hour), ay, hx(hour), ay + (5 if big else 3), sw=1.0)
        if big:
            f.text(hx(hour), ay + 19, f"{hour:02d}", size=12)
    f.text(hx(24) + 14, ay + 19, "시", size=12, anchor="start")

    ly = 214
    f.rect(30, ly - 9, 22, 10, rx=0, sw=1.0, fill=FILL)
    f.text(58, ly, "계속 실행", size=12, anchor="start")
    f.dot(146, ly - 4, r=5, sw=1.0, fill=INK)
    f.text(157, ly, "매일", size=12, anchor="start")
    f.dot(214, ly - 4, r=5, sw=1.0)
    f.text(225, ly, "일요일만", size=12, anchor="start")
    f.save("backup-schedule")


# ---------------------------------------------------------------------------
def backup_sequence():
    names = ["systemd 타이머", "백업 스크립트", "WAL-G", "PostgreSQL", "Ceph S3"]
    xs = [70, 240, 430, 600, 750]
    step = 26
    f = Fig(W, 612)

    def heads(y, y_end, which):
        for i in which:
            f.line(xs[i], y + 30, xs[i], y_end, dashed=True, sw=0.8, stroke=GREY)
            node(f, xs[i] - 60, y, 120, 30, names[i])

    def msg(y, a, b, s, ret=False, at=None):
        flow(f, [(xs[a], y), (xs[b], y)], dashed=ret)
        la, lb = at or (a, b)
        note(f, (xs[la] + xs[lb]) / 2, y - 6, s)

    def self_msg(y, a, s):
        x = xs[a]
        flow(f, [(x, y), (x + 26, y), (x + 26, y + 14), (x + 1, y + 14)])
        note(f, x + 34, y + 11, s, anchor="start")

    # (a) 성공
    y = 66
    heads(10, 334, range(5))
    msg(y, 0, 1, "시작")
    msg(y + step, 1, 2, "backup-push --full")
    msg(y + 2 * step, 2, 3, "데이터 파일 읽기")
    msg(y + 3 * step, 2, 4, "압축 · 암호화 · 업로드", at=(2, 3))
    msg(y + 4 * step, 4, 2, "저장 완료", ret=True, at=(3, 4))
    msg(y + 5 * step, 2, 1, "종료 코드 0", ret=True)
    msg(y + 6 * step, 1, 2, "delete retain FULL 7")
    msg(y + 7 * step, 2, 4, "오래된 백업 · WAL 삭제", at=(2, 3))
    self_msg(y + 8 * step, 1, "결과 파일 기록")
    msg(y + 9 * step + 14, 1, 0, "성공", ret=True)
    sub(f, W / 2, 356, "a", "성공")

    # (b) 실패: 저장소에 닿지 않을 때
    top = 378
    y = top + 56
    heads(top, top + 180, (0, 1, 2, 4))
    msg(y, 1, 2, "timeout 300 backup-push")
    blocked(f, [(xs[2], y + step), (xs[4] - 12, y + step)])
    note(f, (xs[2] + xs[3]) / 2, y + step - 6, "연결 재시도")
    msg(y + 2 * step, 2, 1, "종료 코드 124", ret=True)
    self_msg(y + 3 * step, 1, "결과 파일 기록")
    msg(y + 4 * step + 14, 1, 0, "실패", ret=True)
    sub(f, W / 2, top + 202, "b", "실패")

    legend(f, 30, 600, [("solid", "호출"), ("dashed", "응답"), ("blocked", "연결 실패")])
    f.save("backup-sequence")


# ---------------------------------------------------------------------------
def storage_decision():
    f = Fig(W, 478)
    mid, bold = 410, 2.2

    node(f, mid - 75, 10, 150, 36, "MinIO 다운로드 410")
    flow(f, [(mid, 46), (mid, 70)], sw=bold)
    diamond(f, mid, 106, 220, 72, "보안 업데이트", "지속 여부")
    flow(f, [(520, 106), (580, 106)], dashed=True)
    note(f, 548, 100, "예")
    node(f, 580, 88, 110, 36, "MinIO 유지", dashed=True)
    flow(f, [(mid, 142), (mid, 170)], sw=bold)
    note(f, mid + 10, 160, "아니오", anchor="start")

    diamond(f, mid, 206, 200, 72, "S3 호환", "후보 비교")
    cy = 290
    flow(f, [(310, 206), (150, 206), (150, cy)], "객체 잠금 없음", at=(150, 256), dashed=True)
    flow(f, [(510, 206), (670, 206), (670, cy)], "메타데이터 관리 필요", at=(670, 256), dashed=True)
    flow(f, [(mid, 242), (mid, cy)], "오픈소스 클라우드의 표준", at=(mid, 268), sw=bold)
    node(f, 90, cy, 120, 34, "Garage", dashed=True)
    node(f, 610, cy, 120, 34, "SeaweedFS", dashed=True)
    node(f, mid - 65, cy, 130, 34, "Ceph RGW", sw=bold)

    # 채택한 방안의 단점과 보완 구성
    bus, my = 346, 396
    fixes = [(245, "무거움", ("MicroCeph", "OSD 메모리 1GB")), (410, "단일 노드", ("OSD 3개", "3중 복제")),
             (575, "자동 업데이트", ("snap refresh --hold",))]
    f.line(mid, cy + 34, mid, bus, sw=1.0)
    f.line(fixes[0][0], bus, fixes[-1][0], bus, sw=1.0)
    for c, weak, lines in fixes:
        flow(f, [(c, bus), (c, my)], weak, at=(c, 376))
        node(f, c - 76, my, 152, 44, *lines)

    legend(f, 30, 466, [("bold", "채택"), ("dashed", "기각"), ("solid", "단점 → 보완 구성")])
    f.save("storage-decision")


FIGS = {"access-control": access_control, "storage-layout": storage_layout, "backup-flow": backup_flow,
        "backup-schedule": backup_schedule, "backup-sequence": backup_sequence, "storage-decision": storage_decision}
