"""논문용 그림: 접근 통제, 디스크 구성, 백업 흐름·일정·실행 순서, 저장소 교체 판단(원본 그림 6~11)."""
import gen_figures as gf
from gen_figures import Fig, SUB, cbox, ctitle, ref  # noqa: F401

GRP = "#555555"


def tbox(f, x, y, w, h, titles, subs=(), dashed=False, sw=1.2):
    """제목이 여러 줄일 수 있는 상자. 제목 15 굵게, 설명 13."""
    f.rect(x, y, w, h, dashed=dashed, sw=sw)
    lh = 20
    top = y + h / 2 - (len(titles) + len(subs)) * lh / 2 + 15
    for i, s in enumerate(titles):
        f.text(x + w / 2, top + i * lh, s, size=15, weight="bold")
    for i, s in enumerate(subs):
        f.text(x + w / 2, top + (len(titles) + i) * lh, s, size=13, fill=SUB)


def group(f, x, y, w, h, title, dashed=False):
    f.rect(x, y, w, h, dashed=dashed, sw=1, stroke=GRP, rx=6)
    ctitle(f, x + 12, y + 23, title)


# ---------------------------------------------------------------------------
def access_control():
    mport = gf.group_var("haproxy_metrics_port")
    cfg = "ansible/roles/haproxy/templates/haproxy.cfg.j2"
    sock = gf.setting(cfg, r"stats socket (\S+) mode (\d+)")
    sock_mode = gf.setting(cfg, r"stats socket \S+ mode (\d+)")
    f = Fig(820, 774)

    # 출발지
    cbox(f, 16, 34, 180, 56, "외부 네트워크", "192.168.0.0/24 등")
    cbox(f, 215, 34, 345, 56, "호스트", "192.168.80.1 · Ansible · curl")
    cbox(f, 590, 34, 196, 56, "관측 서버", "ti-obs-1 (.41)")

    # 로드밸런서
    group(f, 16, 136, 780, 262, "로드밸런서 (ti-lb-1) · 7단계")
    ya, ha = 174, 90
    cbox(f, 28, ya, 177, ha, "방화벽", "22, 80은 서비스 대역", f"{mport}은 관측 서버의", "IP만 허용")
    cbox(f, 225, ya, 160, ha, "HAProxy :80")
    cbox(f, 400, ya, 160, ha, "sshd :22", "웹 서버와 같은 설정")
    cbox(f, 580, ya, 206, ha, f"HAProxy 지표 :{mport}", "/metrics (Prometheus 형식)", "관측 서버만 수집한다")
    cbox(f, 370, 298, 220, 88, "HAProxy 관리 소켓", sock, f"mode {sock_mode}", "서버 비우기 · 복귀 · 상태 조회")
    f.arrow([(480, ya + ha), (480, 298)])
    f.text(490, 286, "Ansible이 socat으로", size=13, anchor="start")

    # 출발지 → 로드밸런서
    f.arrow([(106, 90), (106, 116)], dashed=True)
    f.cross(106, 125)
    f.text(118, 112, "직접 접근 불가(NAT)", size=13, anchor="start")
    f.arrow([(305, 90), (305, ya)])
    f.label(305, 118, "HTTP 80", size=13)
    f.arrow([(480, 90), (480, ya)])
    f.label(480, 118, "SSH 22", size=13)
    f.arrow([(688, 90), (688, ya)])
    f.label(688, 118, f":{mport}", size=13)

    # 웹 서버
    gy = 440
    group(f, 16, gy, 410, 290, "웹 서버 (ti-web-1, ti-web-2)")
    cbox(f, 28, gy + 38, 156, 96, "방화벽", "22, 80만 허용", "서비스 대역에서", "오는 연결만")
    cbox(f, 196, gy + 38, 218, 50, "Nginx :80")
    cbox(f, 196, gy + 130, 218, 64, "gunicorn / Flask", "127.0.0.1:8000 에만 바인딩")
    f.arrow([(305, gy + 88), (305, gy + 130)])
    f.text(315, gy + 114, "내부 프록시", size=13, anchor="start")
    cbox(f, 28, gy + 208, 386, 70, "sshd :22", "키 인증만 · root 로그인 차단 · ops 계정만 허용",
         "포트 · 에이전트 전달 금지 (6단계)")
    f.arrow([(305, ya + ha), (305, gy + 38)])
    f.label(305, 424, "HTTP 80 (요청 · 상태 점검)", size=13)

    # DB 서버
    group(f, 480, gy, 316, 290, "DB 서버 (ti-db-1)")
    cbox(f, 492, gy + 38, 292, 56, "방화벽: 5432는", "웹 서버 2대의 IP만 허용")
    cbox(f, 492, gy + 108, 292, 92, "PostgreSQL :5432", "pg_hba: orders DB, tiapp 계정,", "서비스 대역, scram-sha-256 인증")
    cbox(f, 492, gy + 214, 292, 64, "sshd :22", "웹 서버와 같은 설정")
    f.arrow([(414, gy + 162), (492, gy + 162)])
    f.label(453, gy + 152, "5432", size=13)

    # 호스트 → 5432 차단
    f.arrow([(387, 34), (387, 14), (808, 14), (808, 758), (638, 758), (638, 748)], dashed=True)
    f.cross(638, 739)
    f.label(600, 19, "호스트 → 5432 차단 (smoke-test가 매번 확인)", size=13)
    f.save("access-control")


# ---------------------------------------------------------------------------
def storage_layout():
    f = Fig(820, 506)
    f.rect(12, 12, 796, 482, sw=1, stroke=GRP, rx=6)
    head = "스토리지 풀 ti-pool · /var/lib/libvirt/images/ti"
    ctitle(f, 24, 36, head)
    f.text(24 + gf.text_width(head, 15) + 12, 36, "(AppArmor: QEMU에 이 경로만 허용)", size=13, anchor="start", fill=SUB)

    xs, bw = [28, 290, 552], 244
    top = [("ti-web-1", "10GB"), ("ti-web-2", "10GB"), ("ti-lb-1", "10GB")]
    bottom = [("ti-db-1", "10GB"), ("ti-backup-1", "20GB"), ("ti-obs-1", "40GB")]
    y1, y2, bh = 54, 284, 78
    by, bbh = 176, 64
    cbox(f, 230, by, 364, bbh, "기본 이미지 (공유 원본)", "Ubuntu 24.04 클라우드 이미지 · SHA256 검증")
    mid = 412
    for x, (name, size) in zip(xs, top):
        cbox(f, x, y1, bw, bh, f"{name} OS 디스크", f"최대 {size}", "변경분만 저장하는 얇은 복제")
        cx = x + bw / 2
        if cx == mid:
            f.arrow([(cx, y1 + bh), (cx, by)])
        else:
            f.arrow([(cx, y1 + bh), (cx, 154), (mid, 154), (mid, by)])
    for x, (name, size) in zip(xs, bottom):
        cbox(f, x, y2, bw, bh, f"{name} OS 디스크", f"최대 {size}", "변경분만 저장하는 얇은 복제")
        cx = x + bw / 2
        if cx == mid:
            f.arrow([(cx, y2), (cx, by + bbh)])
        else:
            f.arrow([(cx, y2), (cx, 262), (mid, 262), (mid, by + bbh)])
    f.text(606, by + 37, "backing file 참조", size=13, anchor="start")

    y3 = 394
    cbox(f, xs[0], y3, bw, bh, "데이터 디스크 20GB", "/dev/vdb (ext4)", "/var/lib/postgresql")
    f.line(xs[0] + bw / 2, y2 + bh, xs[0] + bw / 2, y3)
    cbox(f, xs[1], y3, bw, bh, "OSD 디스크 15GB × 3", "/dev/vdb, vdc, vdd", "Ceph가 직접 사용 · 3중 복제")
    f.line(xs[1] + bw / 2, y2 + bh, xs[1] + bw / 2, y3)
    f.text(xs[2] + bw / 2, y3 + 35, "VM마다 cloud-init", size=13, fill=SUB)
    f.text(xs[2] + bw / 2, y3 + 55, "seed ISO가 1개씩 있다", size=13, fill=SUB)
    f.save("storage-layout")


# ---------------------------------------------------------------------------
def backup_flow():
    f = Fig(820, 760)
    # DB 백업
    group(f, 12, 12, 388, 280, "ti-db-1 · DB 백업")
    cbox(f, 25, 48, 362, 56, "PostgreSQL 16", "데이터 파일 · WAL")
    f.arrow([(80, 104), (80, 144)])
    f.text(92, 129, "archive_command · 최소 10초마다", size=13, anchor="start")
    cbox(f, 25, 144, 362, 80, "WAL-G", "압축 → 암호화", "wal-push · backup-push(전체/변경분)")
    f.rect(25, 240, 215, 38)
    f.text(132, 264, "결과 파일 pg-backup-*.json", size=13, fill=SUB)

    # 설정 파일 백업
    group(f, 420, 12, 388, 280, "모든 VM (6대) · 설정 파일 백업")
    cbox(f, 433, 48, 362, 56, "/etc", "다른 VM이 읽으면 안 되는 비밀 파일은 제외")
    f.arrow([(614, 104), (614, 144)])
    cbox(f, 433, 144, 362, 80, "Restic", "중복 제거 → 암호화 · 스냅샷")
    f.rect(580, 240, 215, 38)
    f.text(687, 264, "결과 파일 file-backup.json", size=13, fill=SUB)

    # Ceph
    gy = 334
    group(f, 12, gy, 796, 414, "ti-backup-1 · Ceph (MicroCeph, 단일 VM)")
    cbox(f, 25, gy + 36, 770, 58, "S3 게이트웨이 · RGW :8080", "계정별 키 인증 · 방화벽: 서비스 대역만 허용")
    f.arrow([(345, 224), (345, gy + 36)])
    s = "S3 · walg 키"
    f.text(335 - gf.text_width(s, 13), 318, s, size=13, anchor="start")
    f.arrow([(475, 224), (475, gy + 36)])
    f.text(485, 318, "S3 · restic 키", size=13, anchor="start")

    yb = gy + 118
    cbox(f, 25, yb, 260, 80, "버킷 pg-backups", "소유: walg 계정", "전체·변경분 백업, WAL")
    cbox(f, 535, yb, 260, 80, "버킷 file-backups", "소유: restic 계정", "VM 6대의 스냅샷")
    f.arrow([(155, gy + 94), (155, yb)])
    f.arrow([(665, gy + 94), (665, yb)])
    f.cross(410, yb + 6)
    f.text(410, yb + 34, "서로의 버킷을", size=13, fill=SUB)
    f.text(410, yb + 54, "읽기 · 쓰기 · 목록 조회", size=13, fill=SUB)
    f.text(410, yb + 74, "→ AccessDenied (확인함)", size=13, fill=SUB)

    yp = yb + 106
    group(f, 25, yp, 770, 176, "복제 풀 · size 3, min_size 2")
    f.arrow([(155, yb + 80), (155, yp)])
    f.arrow([(665, yb + 80), (665, yp)])
    for i, dev in enumerate(("vdb", "vdc", "vdd")):
        cbox(f, 37 + i * 254, yp + 36, 238, 72, f"osd.{i + 1}", f"/dev/{dev} · 15GB", "객체 사본 1개")
    f.text(410, yp + 132, "객체마다 사본 3개를 서로 다른 OSD에 저장 · 장애 단위: OSD (노드가 1대일 때의 규칙)", size=13, fill=SUB)
    f.text(410, yp + 153, "OSD 1개를 내린 채 백업·복원 확인(3단계)", size=13, fill=SUB)
    f.save("backup-flow")


# ---------------------------------------------------------------------------
def backup_schedule():
    f = Fig(820, 436)
    x0, per_h = 30, 31

    def hx(hour):
        return x0 + hour * per_h

    rows = [
        (32, "WAL 보관", "가장 오래된 전체 백업 이후분 보관"),
        (104, "DB 전체 백업", "7개 보관"),
        (176, "DB 변경분 백업", "전체 백업과 함께 삭제"),
        (248, "설정 파일 백업 (VM 6대)", "일간 7개 · 주간 4개 보관"),
        (320, "저장소 정리 · 무결성 검사", "일요일만"),
    ]
    for y, name, keep in rows:
        f.text(x0, y, name, size=14, anchor="start", weight="bold")
        f.text(x0 + gf.text_width(name, 14) + 14, y, keep, size=13, anchor="start", fill=SUB)
        f.line(x0, y + 30, hx(24), y + 30, sw=0.6, stroke="#bbbbbb")

    def mark(hour, y, s, dashed=False):
        f.rect(hx(hour) - 6, y + 17, 12, 26, dashed=dashed)
        f.text(hx(hour) + 13, y + 23, s, size=13, anchor="start")

    f.rect(x0, 32 + 17, 24 * per_h, 26)
    f.text(x0 + 12 * per_h, 32 + 35, "계속 실행 · 변경이 있으면 최소 10초마다 내보냄 (RPO 목표 10초)", size=13)
    mark(2, 104, "02:00")
    for hour in (8, 14, 20):
        mark(hour, 176, f"{hour:02d}:00")
    mark(3, 248, "03:00 (최대 10분 분산)")
    mark(4, 320, "04:00", dashed=True)

    ay = 392
    f.line(x0, ay, hx(24), ay, sw=1.5)
    for hour in range(0, 25, 2):
        f.line(hx(hour), ay - 5, hx(hour), ay + 5, sw=1.2)
        f.text(hx(hour), ay + 24, f"{hour:02d}", size=13)
    f.text(hx(24) + 26, ay + 24, "시", size=13, fill=SUB)
    f.save("backup-schedule")


# ---------------------------------------------------------------------------
def backup_sequence():
    xs = [80, 230, 430, 605, 740]
    heads = [(140, "systemd 타이머", "ti-pg-backup-", "full.timer"), (150, "백업 스크립트", "ti-pg-backup", "(postgres 계정)"),
             (140, "WAL-G", "backup-push", "delete"), (130, "PostgreSQL", "ti-db-1"), (130, "Ceph S3", "버킷", "pg-backups")]
    H = 916
    f = Fig(820, H)
    for x, (w, *lines) in zip(xs, heads):
        f.line(x, 88, x, H - 14, dashed=True, sw=1, stroke="#777777")
        cbox(f, x - w / 2, 12, w, 76, *lines)

    cur = [88]

    def msg(a, b, *lines, ret=False, at=None):
        """화살표 위에 이름표를 한두 줄 얹는다. at: 이름표를 둘 구간(기본은 화살표 구간)."""
        cur[0] += 16 + 19 * len(lines)
        y = cur[0]
        pad = 4 if xs[a] < xs[b] else -4
        f.arrow([(xs[a] + pad, y), (xs[b] - pad, y)], dashed=ret)
        la, lb = at or (a, b)
        cx = (xs[la] + xs[lb]) / 2
        for i, s in enumerate(lines):
            f.text(cx, y - 8 - 19 * (len(lines) - 1 - i), s, size=13)

    def note(x, *lines):
        w = max(gf.text_width(s, 13) for s in lines) + 22
        h = 19 * len(lines) + 12
        y = cur[0] + 14
        f.rect(x - w / 2, y, w, h)
        for i, s in enumerate(lines):
            f.text(x, y + 20 + 19 * i, s, size=13, fill=SUB)
        cur[0] = y + h

    def section(s):
        cur[0] += 30
        y = cur[0]
        f.rect(8, y - 16, gf.text_width(s, 14) + 12, 23, stroke="none", rx=0)
        f.text(12, y, s, size=14, anchor="start", weight="bold")
        cur[0] += 2

    section("(가) 성공: 실행해서 확인한 흐름")
    msg(0, 1, "02:00 시작")
    msg(1, 2, "backup-push --full")
    msg(2, 3, "백업 시작 ·", "데이터 파일 읽기")
    msg(2, 4, "압축 · 암호화해 올리기", at=(2, 3))
    msg(4, 2, "저장 완료", ret=True, at=(2, 3))
    msg(2, 1, "종료 코드 0", ret=True)
    msg(1, 2, "delete retain FULL 7", "(성공했을 때만)")
    msg(2, 4, "보관 기간이 지난", "백업과 WAL 삭제", at=(2, 3))
    note(xs[1], "결과 파일 기록: 종류 · 소요 시간 ·", "종료 코드 · 최신 백업")
    msg(1, 0, "성공", ret=True)

    cur[0] += 22
    f.line(12, cur[0], 808, cur[0], sw=1, stroke=GRP)
    section("(나) 실패: 저장소 연결을 막고 확인한 흐름 (3단계)")
    msg(1, 2, "timeout 300초 ·", "backup-push")
    msg(2, 4, "닿지 않음 → 오류 없이", "계속 재시도", at=(2, 3))
    msg(2, 1, "300초 뒤 강제 종료 ·", "종료 코드 124", ret=True)
    note(xs[1], "삭제를 건너뜀 · 결과 파일에", "exit_code 124를 기록")
    msg(1, 0, "실패 → systemd가", "failed로 표시", ret=True)
    f.save("backup-sequence")


# ---------------------------------------------------------------------------
def storage_decision():
    f = Fig(820, 750)
    xs, bw = [12, 282, 552], 256
    cs = [x + bw / 2 for x in xs]
    mid = cs[1]

    def fan_out(y_from, y_bus, y_to):
        f.line(mid, y_from, mid, y_bus)
        f.line(cs[0], y_bus, cs[2], y_bus)
        for c in cs:
            f.arrow([(c, y_bus), (c, y_to)])

    def fan_in(y_from, y_bus, y_to):
        for c in cs:
            f.line(c, y_from, c, y_bus)
        f.line(cs[0], y_bus, cs[2], y_bus)
        f.arrow([(mid, y_bus), (mid, y_to)])

    tbox(f, 12, 12, 796, 64, ["현상: 계획한 저장소 MinIO의 다운로드 서버가 410 Gone"],
         ["안내문: 커뮤니티판 보관 처리 · 보안 업데이트 없음 · 배포 파일 제공 중단"])
    fan_out(76, 92, 112)
    checks = [(["클라이언트(mc)도", "받을 수 있는가"], ["같은 410 Gone"]),
              (["Ubuntu 저장소에", "패키지가 있는가"], ["없음"]),
              (["WAL-G에도", "영향이 있는가"], ["없음 · v3.0.10과 체크섬 정상"])]
    for x, (t, s) in zip(xs, checks):
        tbox(f, x, 112, bw, 82, t, s)
    fan_in(194, 210, 230)

    tbox(f, 12, 230, 796, 64, ["판단"],
         ["받을 수 없다는 것보다, 보안 업데이트가 끊긴 소프트웨어를 백업 저장소로 둘 수 없다는 점이 결정적"])
    fan_out(294, 310, 330)
    options = [(["검토: Garage"], ["프로세스 1개, 가볍다", "버전 관리 · 객체 잠금이 없다"], True, 1.2),
               (["검토: SeaweedFS"], ["S3 기능 범위가 넓다", "볼륨 크기 · 메타데이터 관리가 필요"], True, 1.2),
               (["선택: Ceph RGW"], ["오픈소스 프라이빗 클라우드의", "사실상 표준", "단점: 무겁다 ·",
                                    "단일 노드는 복제를 못 보여줌"], False, 2.4)]
    for x, (t, s, dashed, sw) in zip(xs, options):
        tbox(f, x, 330, bw, 116, t, s, dashed=dashed, sw=sw)

    f.text(mid, 474, "선택한 방안의 단점을 구성으로 줄임", size=14, weight="bold")
    f.line(cs[2], 446, cs[2], 492)
    f.line(cs[0], 492, cs[2], 492)
    fixes = [(["무겁다"], ["MicroCeph 사용 · VM 메모리 6GB", "OSD 메모리 목표 4GB → 1GB"]),
             (["복제를 못 보여준다"], ["디스크 3개로 OSD 3개 구성", "장애 단위가 OSD인 규칙으로", "3중 복제"]),
             (["예고 없이 업데이트된다"], ["snap refresh --hold", "업그레이드는 계획해서 수행"])]
    for x, c, (t, s) in zip(xs, cs, fixes):
        f.arrow([(c, 492), (c, 512)])
        tbox(f, x, 512, bw, 96, t, s)
    fan_in(608, 624, 644)
    tbox(f, 12, 644, 796, 92, ["결과 (직접 확인)"],
         ["HEALTH_OK · 풀 6개 모두 3중 복제 · 계정 간 버킷 접근 거부",
          "S3 API를 유지해 WAL-G와 Restic 설계는 그대로"])
    f.save("storage-decision")


FIGS = {"access-control": access_control, "storage-layout": storage_layout, "backup-flow": backup_flow,
        "backup-schedule": backup_schedule, "backup-sequence": backup_sequence, "storage-decision": storage_decision}
