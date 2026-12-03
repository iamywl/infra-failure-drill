"""단계 문서용 그림: 1단계(프로비저닝)와 2단계(백업)의 결정과 검증.

이름표만 쓰고 설명은 단계 문서의 캡션이 맡는다. 값은 docs/stages/01·02의 원문에 있는 것만 쓴다.
"""
from gen_figures import Fig
from paper_parts.style import GREY, node, cyl, doc, zone, flow, blocked, legend, actor

W = 820


def _decisions(name, rows, rh=36, gap=8):
    """요구 → 채택 → 택하지 않은 것(점선 상자, ✕)."""
    top = 34
    H = top + len(rows) * (rh + gap) - gap + 48
    f = Fig(W, H)
    for x, s in [(105, "요구"), (380, "채택"), (680, "택하지 않은 것")]:
        f.text(x, 20, s, size=13, fill=GREY)
    y = top
    for need, pick, drop in rows:
        cy = y + rh / 2
        node(f, 10, y, 190, rh, need)
        flow(f, [(200, cy), (250, cy)])
        node(f, 250, y, 260, rh, pick, shade=True)
        blocked(f, [(510, cy), (556, cy)])
        node(f, 560, y, 250, rh, drop, dashed=True)
        y += rh + gap
    legend(f, 10, H - 14, [("shade", "채택"), ("blocked", "택하지 않음")])
    f.save(name)


def prov_decisions():
    """1단계의 설계 결정: 요구마다 채택한 것과 택하지 않은 것."""
    _decisions("st12-prov-decisions", [
        ("가벼운 가상화", "KVM · libvirt · Terraform", "Proxmox 중첩 가상화"),
        ("다시 만들어도 같은 주소", "cloud-init 고정 IP", "DHCP 예약"),
        ("옮겨 적기 오류 제거", "Terraform이 만드는 인벤토리", "손으로 쓴 인벤토리"),
        ("데이터 디스크만의 장애", "DB 데이터 디스크 분리", "단일 디스크"),
        ("행 단위 복구 확인", "주문 행마다 체크섬", "건수 비교만"),
        ("복원 DB의 운영 접속 방지", "격리망 미리 생성", "운영 대역에서 복구 검증"),
        ("공개 레포의 비밀값", "실행 시 생성 · 레포 밖 저장", "변수 파일에 기록"),
        ("앱 탈취 시 영향 범위", "127.0.0.1 바인딩 · 권한 축소", "기본 설정"),
    ])


def backup_decisions():
    """2단계의 설계 결정: 요구마다 채택한 것과 택하지 않은 것."""
    _decisions("st12-backup-decisions", [
        ("다시 만들 수 있는 VM", "VM 디스크 백업 안 함", "VM 이미지 전체 백업"),
        ("오픈소스 S3 저장소", "Ceph RGW", "MinIO · Garage · SeaweedFS"),
        ("VM 한 대 안의 복제", "디스크 3개 · OSD 3개", "OSD 1개 · 복제 없음"),
        ("실행 기록 · 놓친 실행", "systemd 타이머", "cron"),
        ("성공하지 않은 백업 감지", "결과 파일(성공 · 실패)", "로그만"),
        ("복구 지점 유지", "성공한 날에만 삭제", "무조건 삭제"),
        ("저장소 유출", "VM 안에서 암호화", "저장소 쪽 암호화만"),
        ("키 유출 범위", "용도별 계정 · 버킷", "계정 하나 공유"),
        ("다른 VM의 키 열람", "비밀 파일 제외", "/etc 전체"),
        ("예고 없는 재시작", "Ceph 자동 업데이트 보류", "snap 기본 동작"),
    ])


def prov_checks():
    """1단계 검증이 닿은 곳. ①~⑥은 문서 4절의 확인 항목."""
    H = 420
    f = Fig(W, H)
    # 코드와 정적 검사
    doc(f, 10, 40, 140, 50, "코드", "terraform · ansible")
    node(f, 10, 150, 140, 40, "make lint")
    flow(f, [(80, 90), (80, 150)], "③", at=(94, 124), dashed=True)
    # 운영 도구
    node(f, 200, 40, 150, 44, "make up")
    node(f, 200, 96, 150, 40, "make check")
    node(f, 200, 148, 150, 40, "make config")
    flow(f, [(150, 62), (200, 62)])
    flow(f, [(350, 62), (410, 62)], "⑤", at=(380, 57), dashed=True)
    flow(f, [(350, 116), (410, 116)], "②", at=(380, 111), dashed=True)
    flow(f, [(350, 168), (410, 168)], "⑥", at=(380, 163), dashed=True)
    actor(f, 200, 260, 150, 50, "호스트", "curl")
    # 서비스망
    zone(f, 410, 30, 400, 340, "ti-svc 192.168.80.0/24")
    node(f, 450, 190, 120, 40, "ti-web-1")
    node(f, 450, 270, 120, 40, "ti-web-2")
    node(f, 660, 190, 130, 40, "ti-db-1")
    f.line(725, 230, 725, 256, sw=1.0)
    cyl(f, 665, 256, 120, 52, "주문 DB")
    f.text(725, 182, "⑥ 중지", size=12)
    flow(f, [(570, 210), (660, 210)], ":5432", at=(615, 205))
    flow(f, [(570, 290), (625, 290), (625, 222), (660, 222)])
    # ① 쓰기는 web-1, 읽기는 web-2
    flow(f, [(350, 275), (395, 275), (395, 210), (450, 210)], "① 쓰기", at=(422, 205))
    flow(f, [(350, 295), (395, 295), (395, 290), (450, 290)], "① 읽기", at=(422, 285))
    # ④ 호스트에서 DB로는 막힘
    blocked(f, [(275, 310), (275, 350), (725, 350), (725, 314)])
    f.label(500, 350, "④ :5432", size=12)
    legend(f, 10, H - 14, [("solid", "요청"), ("dashed", "실행 · 적용"), ("blocked", "차단")])
    f.save("st12-prov-checks")


def backup_checks():
    """2단계 검증이 닿은 곳. ①~⑨는 문서 4절의 확인 항목(계정 격리는 따로)."""
    H = 380
    f = Fig(W, H)
    zone(f, 10, 30, 250, 120, "ti-db-1")
    cyl(f, 22, 62, 106, 62, "PostgreSQL")
    node(f, 150, 72, 96, 40, "WAL-G")
    flow(f, [(128, 92), (150, 92)])
    f.text(198, 64, "①②", size=12)

    zone(f, 10, 170, 250, 120, "VM 5대")
    doc(f, 22, 202, 106, 50, "/etc")
    node(f, 150, 207, 96, 40, "Restic")
    flow(f, [(128, 227), (150, 227)])
    f.text(198, 199, "⑤", size=12)

    zone(f, 330, 30, 480, 300, "ti-backup-1")
    node(f, 350, 60, 110, 220, "Ceph RGW", "S3 :8080")
    cyl(f, 505, 70, 130, 56, "pg-backups")
    cyl(f, 505, 200, 130, 56, "file-backups")
    f.text(570, 62, "③④", size=12)
    f.text(570, 192, "⑥", size=12)
    zone(f, 665, 50, 135, 244, "복제 3")
    for i, y in enumerate((80, 150, 220)):
        cyl(f, 688, y, 90, 50, f"OSD {i + 1}")
    f.text(780, 67, "⑧⑨", size=12, anchor="end")

    flow(f, [(246, 92), (350, 92)], "walg")
    flow(f, [(246, 227), (350, 227)], "restic")
    flow(f, [(460, 98), (505, 98)])
    flow(f, [(460, 228), (505, 228)])
    flow(f, [(635, 98), (665, 98)])
    flow(f, [(635, 228), (665, 228)])
    # ⑦ 파일 복원
    flow(f, [(570, 262), (570, 310), (75, 310), (75, 252)], "⑦ 복원", at=(300, 310), sw=2.2)
    legend(f, 10, H - 14, [("solid", "백업 전송(S3 계정)"), ("bold", "복원 확인")])
    f.save("st12-backup-checks")


FIGS = {
    "st12-prov-decisions": prov_decisions,
    "st12-prov-checks": prov_checks,
    "st12-backup-decisions": backup_decisions,
    "st12-backup-checks": backup_checks,
}
