"""논문용 그림: 1단계(전체 구조, 구축 순서, 요청 처리 순서, AppArmor 문제 해결, 장애 주입 실습)."""
import sys

import gen_figures as gf
from gen_figures import Fig, SUB, cbox, ctitle, ref

GRP = "#555555"


def plain_box(f, x, y, w, h, *lines, dashed=False, sw=1.2):
    """제목 없는 상자. 모든 줄을 13 크기로 가운데에 쓴다."""
    f.rect(x, y, w, h, dashed=dashed, sw=sw)
    top = y + h / 2 - len(lines) * 19 / 2 + 14
    for i, s in enumerate(lines):
        f.text(x + w / 2, top + i * 19, s, size=13)


def group(f, x, y, w, h, title, sub=None):
    """묶음 테두리. 제목 15 굵게, 뒤에 붙는 설명은 13."""
    f.rect(x, y, w, h, sw=1, stroke=GRP, rx=6)
    ctitle(f, x + 12, y + 23, title)
    if sub:
        f.text(x + 12 + gf.text_width(title, 15) + 8, y + 23, sub, size=13, anchor="start", fill=SUB)


# ---------------------------------------------------------------------------
def architecture():
    # 값은 원본(fig1_architecture)과 같은 곳에서 읽는다.
    roles = gf.site_roles()
    n_roles = len({r for _, r in roles})
    n_obs = len({r for play, r in roles if "관측" in play or "수집기" in play})
    if ("로드밸런서", "haproxy") not in roles:
        sys.exit("architecture: site.yml의 로드밸런서 플레이가 haproxy 역할을 쓰지 않는다. 그림을 고쳐야 한다")
    hc = gf.haproxy_check()

    f = Fig(820, 850)
    f.rect(8, 8, 804, 834, sw=1, stroke=GRP, rx=6)
    ctitle(f, 20, 31, "물리 호스트 1대 · Ubuntu 24.04 · i5-8500(6코어) · RAM 31GB · KVM + libvirt + AppArmor")

    # 운영 도구: 가로 한 줄
    group(f, 20, 44, 780, 142, "운영 도구 (호스트에서 실행)")
    ty, th = 76, 98
    cbox(f, 32, ty, 140, th, "Makefile", "up · check · smoke", "drift · lint")
    cbox(f, 190, ty, 152, th, "Terraform", "libvirt provider", "네트워크 · 디스크", "VM 정의")
    cbox(f, 360, ty, 244, th, "Ansible", f"역할 {n_roles}개 (site.yml)", f"구성 · 백업 · 하드닝 · HAProxy {n_roles - n_obs}개",
         f"관측 {n_obs}개 ({ref('observability-stack')})")
    cbox(f, 622, ty, 166, 46, "Git 저장소", "모든 설정을 코드로 관리")
    cbox(f, 622, ty + 52, 166, 46, "트러블슈팅 기록", "docs/troubleshooting/")
    f.arrow([(172, ty + th / 2), (190, ty + th / 2)])
    f.arrow([(342, ty + th / 2), (360, ty + th / 2)])

    # 서비스 네트워크
    sy = 222
    f.arrow([(266, 186), (266, sy)])
    f.text(276, 209, "생성", size=13, anchor="start")
    f.arrow([(482, 186), (482, sy)])
    f.text(492, 209, "SSH 구성", size=13, anchor="start")
    group(f, 20, sy, 780, 474, "서비스 네트워크 ti-svc · 192.168.80.0/24 · NAT")

    lbx, lbw, wx, ww, dx, dw = 36, 210, 320, 190, 584, 200
    f.text(lbx + lbw / 2, 270, "사용자 요청 HTTP :80", size=13, weight="bold")
    f.arrow([(lbx + lbw / 2, 276), (lbx + lbw / 2, 300)])
    cbox(f, lbx, 300, lbw, 120, "ti-lb-1 (.51)", "1 vCPU · 1GB", "HAProxy :80 · roundrobin",
         f"상태 점검 /healthz {hc['inter']}마다", "패치할 서버를 미리 비움")
    cbox(f, wx, 262, ww, 92, "ti-web-1 (.11)", "1 vCPU · 1.5GB", "Nginx → gunicorn/Flask", "주문 API")
    cbox(f, wx, 366, ww, 92, "ti-web-2 (.12)", "1 vCPU · 1.5GB", "Nginx → gunicorn/Flask", "주문 API")
    cbox(f, dx, 300, dw, 120, "ti-db-1 (.21)", "2 vCPU · 4GB", "PostgreSQL 16", "데이터 디스크 분리(vdb)", "5432: 웹 서버 2대만 허용")
    f.arrow([(lbx + lbw, 342), (wx, 310)])
    f.text(283, 308, "HTTP", size=13)
    f.arrow([(lbx + lbw, 378), (wx, 410)])
    f.text(283, 422, "HTTP", size=13)
    f.arrow([(wx + ww, 310), (dx, 342)])
    f.text(555, 312, "SQL", size=13)
    f.arrow([(wx + ww, 410), (dx, 378)])
    f.text(555, 418, "SQL", size=13)

    cbox(f, 36, 484, 360, 92, "ti-obs-1 (.41)", "2 vCPU · 8GB", "VictoriaMetrics · vmalert · Alertmanager",
         "OpenSearch · Grafana")
    cbox(f, 424, 484, 360, 92, "ti-backup-1 (.31)", "2 vCPU · 6GB", "Ceph: OSD 3개, 3중 복제", "S3 게이트웨이 :8080")
    f.arrow([(dx + dw / 2, 420), (dx + dw / 2, 484)])
    f.text(dx + dw / 2 + 10, 457, "백업", size=13, anchor="start")

    cx = 410
    f.text(cx, 603, "모든 VM 공통(Ansible common · hardening 역할)", size=13.5, weight="bold")
    notes = [
        f"키 인증 SSH만 허용 · root 로그인 차단 · 방화벽 기본 차단 · 시간 동기화 · 커널 매개변수와 SSH 하드닝 ({ref('hardening-lynis')})",
        f"백업: DB는 WAL-G, 모든 VM의 /etc는 Restic으로 ti-backup-1의 S3에 저장 ({ref('backup-flow')})",
        f"관측: 모든 VM의 지표와 로그(감사 로그 포함)를 ti-obs-1이 모으고 알림 규칙을 평가 ({ref('observability-stack')})",
        "고정 IP: VM마다 MAC을 고정하고 cloud-init이 그 NIC에 주소를 설정",
    ]
    for i, s in enumerate(notes):
        f.text(cx, 624 + i * 20, s, size=13, fill=SUB)

    # 복구 검증 네트워크
    ry = 710
    group(f, 20, ry, 780, 120, "복구 검증 네트워크 ti-restore · 192.168.81.0/24 · 격리(외부 라우팅 없음)")
    cbox(f, 36, ry + 36, 380, 72, "복구 검증용 VM (ti-restore-*)", f"최신 백업을 복원해 6개 항목을 검증 ({ref('restore-pipeline')})",
         "필요할 때만 생성하고 검증 뒤 삭제")
    f.text(606, ry + 68, "복원한 DB가 운영 대역에 접속하는 사고를", size=13, fill=SUB)
    f.text(606, ry + 88, "막기 위해 네트워크를 분리", size=13, fill=SUB)
    f.save("architecture")


# ---------------------------------------------------------------------------
def provisioning_pipeline():
    f = Fig(820, 716)
    f.text(410, 28, "make up 한 번으로 ①부터 ⑤까지 순서대로 실행된다", size=15, weight="bold")

    def stack(x, y, w, boxes):
        for lines in boxes:
            h = 34 if len(lines) == 1 else 52
            plain_box(f, x, y, w, h, *lines)
            y += h + 8

    cw, gap = 250, 20
    r1y, r1h = 44, 270
    row1 = [
        ("① 호스트 준비", "host-setup.sh", [
            ["클라우드 이미지 받기", "SHA256 검증"],
            ["VM 접속용 SSH 키 생성"],
            ["AppArmor 규칙 추가", "풀 경로만 허용"],
        ]),
        ("② Terraform", None, [
            ["스토리지 풀 · 네트워크 2개"],
            ["기본 이미지 등록"],
            ["VM 디스크(얇은 복제)", "cloud-init ISO"],
            ["VM 6대 시작"],
            ["Ansible 인벤토리 생성"],
        ]),
        ("③ cloud-init", "VM 내부", [
            ["호스트 이름 · 고정 IP"],
            ["ops 계정과 SSH 키", "비밀번호 로그인 차단"],
            ["python3 설치"],
        ]),
    ]
    for i, (title, sub, boxes) in enumerate(row1):
        x = 15 + i * (cw + gap)
        group(f, x, r1y, cw, r1h, title, sub)
        stack(x + 12, r1y + 38, cw - 24, boxes)
        if i < 2:
            f.arrow([(x + cw, r1y + r1h / 2), (x + cw + gap, r1y + r1h / 2)])

    # ③에서 아랫줄의 ④로 넘어간다
    r2y, r2h = 348, 270
    f.arrow([(680, r1y + r1h), (680, 331), (275, 331), (275, r2y)])

    group(f, 15, r2y, 520, r2h, "④ Ansible", "1·2단계 역할 7개 (왼쪽 열 위에서 아래로, 다음 오른쪽 열)")
    ansible = [
        ("common", "SSH 보안 · 방화벽 · 시간"),
        ("ceph", "OSD 3개 · S3 계정과 버킷"),
        ("postgresql", "디스크 · 설치 · 계정 · 스키마"),
        ("walg", "WAL 보관 · 백업 타이머"),
        ("app", "주문 API를 systemd 서비스로"),
        ("nginx", "프록시 설정 · 문법 검사"),
        ("restic", "설정 파일 백업 타이머"),
    ]
    for i, (name, sub) in enumerate(ansible):
        col, row = divmod(i, 4)
        cbox(f, 27 + col * 254, r2y + 38 + row * 56, 242, 48, name, sub)
    f.arrow([(535, r2y + r2h / 2), (555, r2y + r2h / 2)])

    group(f, 555, r2y, cw, r2h, "⑤ 동작 확인", "smoke-test.sh")
    stack(567, r2y + 38, cw - 24, [
        ["웹 서버 2대 상태 점검"],
        ["한 서버에 쓰고", "다른 서버에서 읽기"],
        ["잘못된 입력은 400"],
        ["DB 포트 차단 확인"],
    ])

    by = 634
    cbox(f, 15, by, 250, 72, "make check", "다시 실행해 모든 VM이", "changed=0 인지 확인(멱등성)")
    cbox(f, 285, by, 250, 72, "make lint", "terraform · yamllint ·", "ansible-lint · shellcheck")
    cbox(f, 555, by, 250, 72, "make down", "VM · 디스크 · 네트워크", "전부 삭제")
    f.save("provisioning-pipeline")


# ---------------------------------------------------------------------------
def request_sequence():
    hc = gf.haproxy_check()
    f = Fig(820, 636)
    xs = [82, 246, 410, 574, 738]
    bottom = 622
    names = [["사용자", "curl"], ["HAProxy", "ti-lb-1 :80"], ["Nginx", "ti-web-1 또는", "ti-web-2 :80"],
             ["Flask 앱", "gunicorn", "127.0.0.1:8000"], ["PostgreSQL", "ti-db-1 :5432"]]
    for x, lines in zip(xs, names):
        f.line(x, 86, x, bottom, dashed=True, sw=1, stroke="#777")
        cbox(f, x - 76, 14, 152, 72, *lines)

    def msg(a, b, y, *lines, ret=False, short=0):
        """화살표와 그 위의 이름표(여러 줄이면 위로 쌓는다)."""
        pad = 4 if xs[a] < xs[b] else -4
        f.arrow([(xs[a] + pad, y), (xs[b] - pad - short, y)], dashed=ret)
        for i, s in enumerate(reversed(lines)):
            f.text((xs[a] + xs[b]) / 2, y - 7 - i * 17, s, size=13)

    def note(x, y, s):
        w = gf.text_width(s, 13) + 20
        f.rect(x - w / 2, y - 15, w, 26)
        f.text(x, y + 3, s, size=13, fill=SUB)

    def section(y, s):
        f.rect(18, y - 15, gf.text_width(s, 14) + 14, 22, stroke="none", rx=0)
        f.text(22, y, s, size=14, anchor="start", weight="bold")

    section(110, "(가) 정상: 주문 생성")
    msg(0, 1, 158, "POST /orders", "{item, qty}")
    msg(1, 2, 200, "정상인 서버로", "roundrobin")
    msg(2, 3, 200, "proxy_pass")
    note(xs[3], 232, "입력 검증 · 행 체크섬 계산")
    msg(3, 4, 284, "INSERT …", "RETURNING id")
    msg(4, 3, 314, "id, created_at", ret=True)
    msg(3, 2, 342, "201", ret=True)
    msg(2, 1, 342, "201", ret=True)
    msg(1, 0, 342, "201 {id, host}", ret=True)

    f.line(14, 364, 806, 364, sw=1, stroke="#555")
    section(390, "(나) 장애: PostgreSQL을 직접 중지한 뒤의 상태 점검")
    msg(1, 2, 424, f"GET /healthz · {hc['inter']}마다")
    msg(2, 3, 456, "proxy_pass")
    msg(3, 4, 504, "SELECT 1", "(연결 제한 3초)", short=12)
    f.cross(xs[4], 504)
    note(xs[3], 536, "예외 처리 · 오류 로그 기록")
    msg(3, 2, 572, "503", ret=True)
    msg(2, 1, 572, "503", "{status: unhealthy,", "reason: db}", ret=True)
    note(xs[1], 602, f"{hc['fall']}번 이어서 실패하면 그 서버를 뺀다")
    f.save("request-sequence")


# ---------------------------------------------------------------------------
def troubleshooting_apparmor():
    f = Fig(820, 704)
    cbox(f, 110, 12, 600, 58, "현상: terraform apply에서 VM 5대가 모두 시작에 실패",
         "Could not open '…/ti-base-noble.qcow2': Permission denied")
    f.arrow([(410, 70), (410, 86), (210, 86), (210, 102)])

    hyps = [
        (["가설 1. 파일 권한 문제", "확인: ls -la, namei -l", "qemu 계정으로 직접 읽어 봄", "결과: 정상적으로 읽힘", "→ 기각"], 1.2),
        (["가설 2. 동시 시작 경합", "확인: 한 대만 virsh start", "결과: 똑같이 실패", "→ 기각"], 1.2),
        (["가설 3. AppArmor 차단", "확인: dmesg, journalctl 검색", "결과: 차단 로그가 없음", "→ 판단 보류"], 1.2),
        (["프로필 내용을 직접 확인", "virt-aa-helper 모의 실행", "결과: 허용 목록에 seed.iso만 있고", "디스크 이미지가 빠져 있음", "→ 원인 확정"], 2.4),
    ]
    hw, hh = 370, 112
    pos = [(30, 102), (420, 102), (30, 244), (420, 244)]
    for (x, y), (lines, sw) in zip(pos, hyps):
        cbox(f, x, y, hw, hh, *lines, sw=sw)
    f.arrow([(400, 158), (420, 158)])
    f.arrow([(605, 214), (605, 229), (215, 229), (215, 244)])
    f.arrow([(400, 300), (420, 300)])

    f.arrow([(605, 356), (605, 372), (410, 372), (410, 388)])
    cbox(f, 60, 388, 700, 78, "원인",
         "Terraform provider는 디스크를 풀/볼륨 이름으로 정의한다(type='volume').",
         "AppArmor 프로필 생성기가 이를 파일 경로로 풀어내지 못해, 디스크가 VM의 허용 목록에서 빠졌다.")

    # 원인에서 세 가지 해결 방안으로 갈라진다.
    sol_y, sol_h = 498, 100
    cols = [(15, 280), (305, 245), (560, 245)]
    centers = [x + w / 2 for x, w in cols]
    f.line(410, 466, 410, 482)
    f.line(centers[0], 482, centers[2], 482)
    for cx in centers:
        f.arrow([(cx, 482), (cx, sol_y)])
    cbox(f, cols[0][0], sol_y, cols[0][1], sol_h, "선택: 풀 디렉터리만 허용", "AppArmor 로컬 규칙에 한 줄 추가",
         "/var/lib/libvirt/images/ti/** rwk,", "AppArmor와 다른 VM의 격리는 그대로", sw=2.4)
    for (x, w), name, subs in [
        (cols[1], "security_driver = none", ["검색하면 가장 많이 나오는 해결책", "모든 VM의 격리가 꺼진다"]),
        (cols[2], "XSLT로 정의 변환", ["provider 내부 동작에 의존하는 우회", "유지보수가 어렵다"]),
    ]:
        f.rect(x, sol_y, w, sol_h, dashed=True)
        f.text(x + w / 2, sol_y + 24, "택하지 않음:", size=15, weight="bold")
        f.text(x + w / 2, sol_y + 44, name, size=15, weight="bold")
        for i, s in enumerate(subs):
            f.text(x + w / 2, sol_y + 65 + i * 20, s, size=13, fill=SUB)

    f.arrow([(centers[0], sol_y + sol_h), (centers[0], 614), (410, 614), (410, 630)])
    cbox(f, 60, 630, 700, 60, "재발 방지", "규칙 추가를 host-setup.sh에 넣어 make infra가 자동 실행 · 전체를 지우고 다시 만들어 확인")
    f.save("troubleshooting-apparmor")


# ---------------------------------------------------------------------------
def failure_timeline():
    f = Fig(820, 392)
    axis_y = 150
    xs = [112, 261, 410, 559, 708]
    f.arrow([(24, axis_y), (800, axis_y)], sw=1.5)
    f.text(786, axis_y + 24, "시간", size=13, fill=SUB)

    events = [
        ("16:31:31", ["① 장애 주입", "systemctl stop postgresql", "ti-db-1에서 직접 실행"], True),
        ("시각 미기록", ["② 감지", "make smoke: 3개 항목 실패", "/healthz → 503, reason=db"], False),
        ("16:32:13", ["③ 복구 실행", "make config", "(ansible-playbook site.yml)"], True),
        ("16:32:28", ["④ 상태 수렴", "선언: PostgreSQL은 실행 중", "실제와 달라 Ansible이 재시작"], False),
        ("시각 미기록", ["⑤ 확인", "make smoke", "6개 항목 전부 통과"], True),
    ]
    bw, bh = 212, 76
    for x, (when, lines, above) in zip(xs, events):
        f.line(x, axis_y - 6, x, axis_y + 6, sw=1.5)
        if above:
            cbox(f, x - bw / 2, 12, bw, bh, *lines)
            f.line(x, 12 + bh, x, axis_y - 6, sw=1)
            f.text(x, axis_y + 24, when, size=13, weight="bold")
        else:
            cbox(f, x - bw / 2, 212, bw, bh, *lines)
            f.line(x, axis_y + 6, x, 212, sw=1)
            f.text(x, axis_y - 14, when, size=13, weight="bold")

    by = 318
    f.line(xs[0], by, xs[3], by, sw=2.4)
    f.line(xs[0], by - 8, xs[0], by + 8, sw=2.4)
    f.line(xs[3], by - 8, xs[3], by + 8, sw=2.4)
    f.text((xs[0] + xs[3]) / 2, by + 24, "DB 중단 구간 57초 (16:31:31 → 16:32:28)", size=13.5, weight="bold")
    f.text(410, by + 56, "눈금 간격은 실제 시간 비율이 아니다", size=13, fill=SUB)
    f.save("failure-timeline")


FIGS = {
    "architecture": architecture,
    "provisioning-pipeline": provisioning_pipeline,
    "request-sequence": request_sequence,
    "troubleshooting-apparmor": troubleshooting_apparmor,
    "failure-timeline": failure_timeline,
}
