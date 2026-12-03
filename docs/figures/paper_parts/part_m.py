"""논문용 그림: 3장(문제 인식)과 4.1~4.4절(네트워크, 전체 구조, 프로비저닝, 백업)의 도해.

이름표만 쓰고 설명은 캡션이 맡는다. 값은 paper.md 원문과 설정 파일에 있는 것만 쓴다.
"""
from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, cyl, actor, doc, zone, flow, blocked, legend

W = 820
W1 = 400


def _head(f, cols):
    for x, s in cols:
        f.text(x, 20, s, size=13, fill=GREY)


def problem_map():
    """일곱 영역마다 풀어야 했던 것과 실제로 부딪힌 것."""
    rows = [
        ("① 프로비저닝", ("수작업 제거", "실험용 구조"), ["001 VM 시작 실패"]),
        ("② 백업", ("키 유출 범위 제한", "호스트 1대의 복제"), ["002 MinIO 배포 중단"]),
        ("③ 복구 검증 · 장애 주입", ("운영과 분리", "검증의 검증 · 재현성"),
         ["003 이미지 빌드 실패", "004 운영 DB 정지", "005 주기 단축 뒤 손실 증가", "006 멈춘 백업 미기록"]),
        ("④ 관측성", ("신호 선택",), ["007 커널 규칙 누락"]),
        ("⑤ 알림 개선", ("장애 하나에 통지 하나",),
         ["통지 5건", "숨은 지연 30초", "무딘 알림의 착시", "억제가 풀린 뒤 통지"]),
        ("⑥ 하드닝 · 드리프트", ("점검 기준의 단일화", "점검 범위의 인식"),
         ["값의 되돌림(ufw)", "점검 모드 실패", "코드 밖 규칙 누락"]),
        ("⑦ 롤링 패치", ("실패 건수의 측정",), ["008 패키지 저장소 장애", "불공정한 첫 비교"]),
    ]
    heights = [40 if len(r[2]) <= 2 else 78 for r in rows]
    H = 34 + sum(heights) + 12 * (len(rows) - 1) + 44
    f = Fig(W, H)
    _head(f, [(90, "영역"), (285, "풀어야 했던 것"), (622, "실제로 부딪힌 것")])
    y = 34
    for (area, need, hit), h in zip(rows, heights):
        node(f, 10, y, 160, h, area)
        node(f, 195, y, 180, h, *need)
        flow(f, [(170, y + h / 2), (195, y + h / 2)])
        flow(f, [(375, y + h / 2), (420, y + h / 2)], dashed=True)
        for i, s in enumerate(hit):
            cx = 420 + (i % 2) * 200
            cy = y + (i // 2) * 38
            node(f, cx, cy, 190, 32 if h == 40 and len(hit) <= 2 else 32, s,
                 shade=s[:3].isdigit())
        y += h + 12
    legend(f, 10, H - 14, [("shade", "트러블슈팅 기록(001~008)"), ("dashed", "만들고 고장 내며 드러남")])
    f.save("pr-problem-map")


def symptom_cause():
    """트러블슈팅 여덟 건: 증상, 잘못 이끈 신호, 실제 원인."""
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
    _head(f, [(25, "번호"), (150, "증상"), (375, "잘못 이끈 신호"), (605, "실제 원인"), (770, "원인")])
    for i, (num, sym, sig, cause, sure) in enumerate(rows):
        y = 34 + i * (rh + gap)
        cy = y + rh / 2
        f.text(25, cy + 5, num, size=13)
        node(f, 55, y, 190, rh, *sym)
        if sig:
            node(f, 285, y, 180, rh, *sig, dashed=True)
            flow(f, [(245, cy), (285, cy)])
            flow(f, [(465, cy), (510, cy)])
        else:
            flow(f, [(245, cy), (510, cy)])
        node(f, 510, y, 190, rh, *cause, shade=True)
        f.dot(770, cy, r=6, sw=1.0, fill=INK if sure else "#ffffff")
    yl = H - 12
    f.rect(10, yl - 10, 22, 12, rx=0, sw=1.0, dashed=True)
    f.text(40, yl, "겉으로는 정상이거나 다른 곳을 가리킨 신호", size=12, anchor="start")
    f.dot(380, yl - 4, r=6, sw=1.0, fill=INK)
    f.text(392, yl, "원인 확인", size=12, anchor="start")
    f.dot(470, yl - 4, r=6, sw=1.0)
    f.text(482, yl, "근본 원인 미확인 · 추정", size=12, anchor="start")
    f.save("pr-symptom-cause")


def detect_delay():
    """for 30초 규칙이 통지되기까지의 시간(기준선 app-down 한 건, 통지 기록)."""
    f = Fig(W1, 202)
    x0, x1 = 30, 370
    sx = lambda s: x0 + (x1 - x0) * s / 100
    y = 96
    f.rect(sx(0), y - 10, sx(55.6) - sx(0), 20, rx=0, sw=1.0)
    f.rect(sx(55.6), y - 10, sx(98.9) - sx(55.6), 20, rx=0, sw=1.0, fill=FILL)
    f.text((sx(0) + sx(55.6)) / 2, 48, "수집 · 평가 주기", size=12)
    f.text((sx(0) + sx(55.6)) / 2, 66, "for 30초", size=12)
    f.text((sx(55.6) + sx(98.9)) / 2, 48, "질의 지연 30초", size=12)
    f.text((sx(55.6) + sx(98.9)) / 2, 66, "묶음 대기 10초", size=12)
    for v, s in ((0, "장애"), (55.6, "startsAt"), (98.9, "통지")):
        f.line(sx(v), 26, sx(v), y - 10, dashed=True, sw=1.0, stroke=GREY)
        f.text(sx(v), 20, s, size=12, fill=GREY)
    # 축
    ya = 150
    f.line(x0, ya, x1 + 10, ya, sw=1.0)
    for v in (0, 20, 40, 60, 80, 100):
        f.line(sx(v), ya, sx(v), ya + 5, sw=1.0)
        f.text(sx(v), ya + 20, str(v), size=12)
    for v, s in ((55.6, "55.6"), (98.9, "98.9")):
        f.line(sx(v), y + 10, sx(v), ya, dashed=True, sw=1.0, stroke=GREY)
    f.label(sx(55.6), y + 34, "55.6", size=12)
    f.label(sx(98.9), y + 34, "98.9", size=12)
    f.text((x0 + x1) / 2, 194, "장애 뒤 경과 시간(초)", size=13)
    f.save("pr-detect-delay")


def wait_chain():
    """새 VM 구성이 멈춘 대기의 사슬(008). 어느 단계에도 상한이 없었다."""
    f = Fig(W1, 300)
    for i, s in enumerate(("Ansible", "cloud-init", "apt")):
        y = 14 + i * 66
        node(f, 30, y, 140, 40, s)
        if i < 2:
            flow(f, [(100, y + 40), (100, y + 66)])
            f.text(112, y + 58, "완료 대기 · 상한 없음", size=12, anchor="start", fill=GREY)
    blocked(f, [(100, 186), (100, 207)])
    actor(f, 20, 214, 160, 44, "Ubuntu", "기본 저장소")
    f.text(112, 204, "응답 없음", size=12, anchor="start")
    node(f, 250, 80, 130, 40, "기존 VM 5대")
    f._path([(315, 120), (315, 236), (180, 236)], True, 1.0, GREY, arrow=False)
    f.label(315, 174, "목록 갱신 생략", size=12)
    f.label(315, 192, "(1시간)", size=12)
    f.text(10, 290, "회색 점선: 일어나지 않은 접근", size=12, anchor="start", fill=GREY)
    f.save("pr-wait-chain")


def two_networks():
    """서비스망(NAT)과 격리망(mode=none). 운영 DB와 복원 DB는 다른 망에 있고, 둘을 잇는 길은 복구 검증 중의 SSH 역방향 포트 전달뿐이다."""
    f = Fig(W, 486)
    actor(f, 150, 8, 180, 40, "인터넷 · 바깥 대역")
    zone(f, 10, 62, 800, 380, "물리 호스트 192.168.0.12")
    node(f, 440, 90, 140, 46, "호스트", "Ansible · SSH")

    # 서비스망
    zone(f, 30, 160, 420, 266, "ti-svc 192.168.80.0/24 (NAT)")
    node(f, 44, 214, 86, 44, "ti-lb-1")
    node(f, 160, 196, 90, 34, "ti-web-1")
    node(f, 160, 242, 90, 34, "ti-web-2")
    node(f, 290, 200, 110, 44, "ti-db-1")
    cyl(f, 300, 258, 90, 44, "운영 DB", shade=True)
    f.line(345, 244, 345, 260, sw=1.0)
    flow(f, [(130, 236), (160, 213)])
    flow(f, [(130, 236), (160, 259)])
    flow(f, [(250, 213), (290, 222)])
    flow(f, [(250, 259), (290, 222)])
    node(f, 44, 340, 110, 40, "ti-obs-1")
    node(f, 290, 336, 140, 46, "ti-backup-1", "S3 :8080")

    # 격리망
    zone(f, 560, 160, 240, 266, "ti-restore (격리)")
    f.text(568, 380, "192.168.81.0/24", size=12, anchor="start", fill=GREY)
    f.text(568, 398, "mode=none", size=12, anchor="start", fill=GREY)
    node(f, 600, 220, 170, 44, "ti-restore-1 (.10)", dashed=True)
    cyl(f, 640, 282, 90, 44, "복원 DB", shade=True)
    f.line(685, 264, 685, 284, sw=1.0)

    # 바깥과의 통신
    flow(f, [(200, 160), (200, 47)], "NAT", at=(200, 110))
    blocked(f, [(280, 47), (280, 152)])
    blocked(f, [(760, 220), (760, 28), (338, 28)])
    blocked(f, [(560, 400), (456, 400)])

    # 유일한 길: 검증 VM의 127.0.0.1:18080 → 호스트 → S3
    flow(f, [(685, 220), (685, 113), (580, 113)], "SSH -R 18080", at=(640, 107), sw=2.2)
    flow(f, [(510, 136), (510, 359), (430, 359)], "검증 중에만", at=(470, 353), sw=2.2)

    legend(f, 30, 470, [("solid", "허용된 연결"), ("bold", "두 망을 잇는 유일한 길(SSH 역방향 포트 전달)"),
                        ("blocked", "차단")])
    f.save("pr-two-networks")


def vm_roles():
    """VM별로 다시 만들 수 없는 것과, 멈추면 일어나는 일."""
    rows = [
        ("ti-lb-1", None, ("서비스 전체 정지",), False),
        ("ti-web-1 · ti-web-2", None, ("남은 1대가 처리",), True),
        ("ti-db-1", ("cyl", "주문 데이터"), ("주문 읽기 · 쓰기 불가",), False),
        ("ti-backup-1", ("cyl", "백업 · WAL 이력"), ("백업 · WAL 보관 정지", "DB 서버에 WAL 누적"), True),
        ("ti-obs-1", None, ("알림 없음", "알릴 장치 없음"), True),
        ("물리 호스트", ("doc", "ansible/.secrets"), ("모든 VM 정지",), False),
    ]
    rh, gap = 46, 12
    H = 34 + len(rows) * (rh + gap) + 30
    f = Fig(W, H)
    _head(f, [(95, "구성 요소"), (310, "다시 만들 수 없는 것"), (560, "멈추면"), (750, "서비스")])
    for i, (name, state, effect, spare) in enumerate(rows):
        y = 34 + i * (rh + gap)
        cy = y + rh / 2
        node(f, 10, y, 170, rh, name, dashed=False)
        if state:
            kind, s = state
            if kind == "cyl":
                cyl(f, 230, y - 2, 160, rh + 4, s, shade=True)
            else:
                doc(f, 230, y, 160, rh, s)
            f.line(180, cy, 230, cy, sw=1.0)
        node(f, 450, y, 220, rh, *effect)
        f.dot(750, cy, r=6, sw=1.0, fill=INK if spare else "#ffffff")
    yl = H - 12
    f.rect(10, yl - 10, 22, 12, rx=0, sw=1.0, fill=FILL)
    f.text(40, yl, "make up으로 되살릴 수 없는 상태", size=12, anchor="start")
    f.dot(330, yl - 4, r=6, sw=1.0, fill=INK)
    f.text(342, yl, "계속", size=12, anchor="start")
    f.dot(400, yl - 4, r=6, sw=1.0)
    f.text(412, yl, "정지", size=12, anchor="start")
    f.save("pr-vm-roles")


def backup_events():
    """이벤트(시각 · 데이터 변화) → 처리(VM 안에서 암호화) → 저장(Ceph RGW → 복제 풀의 OSD 3개)."""
    f = Fig(W, 432)
    _head(f, [(90, "이벤트"), (306, "처리(VM 안에서 암호화)"), (633, "저장")])
    # 저장 쪽을 먼저 그려 화살표 머리가 상자에 묻히지 않게 한다
    zone(f, 456, 34, 354, 352, "ti-backup-1")
    node(f, 470, 60, 90, 314, "Ceph RGW", "S3 :8080")
    cyl(f, 590, 104, 100, 56, "pg-backups")
    cyl(f, 590, 266, 100, 56, "file-backups")
    flow(f, [(560, 136), (590, 136)])
    flow(f, [(560, 298), (590, 298)])
    zone(f, 714, 60, 88, 314, "복제 3")
    for i in range(3):
        cyl(f, 726, 94 + i * 92, 64, 54, f"OSD {i + 1}")
    flow(f, [(690, 136), (714, 136)])
    flow(f, [(690, 298), (714, 298)])

    rows = [
        (("데이터 변경", "최소 10초마다"), ("WAL-G", "wal-push"), "walg", False, 60, 44),
        (("매일 02:00",), ("ti-pg-backup@full",), "walg", False, 116, 36),
        (("08 · 14 · 20시",), ("ti-pg-backup@delta",), "walg", False, 166, 36),
        (("매일 03:00",), ("ti-file-backup", "Restic"), "restic", False, 252, 44),
        (("일요일 04:00",), ("ti-restic-maintenance", "정리 · 검사"), "restic", True, 338, 40),
    ]
    zone(f, 196, 34, 220, 178, "ti-db-1")
    zone(f, 196, 226, 220, 80, "VM 6대")
    zone(f, 196, 312, 220, 74, "ti-backup-1")
    for ev, proc, acct, maint, y, h in rows:
        cy = y + h / 2
        if ev[0] == "데이터 변경":
            actor(f, 10, y, 160, h, *ev)
        else:
            node(f, 10, y, 160, h, *ev)
        flow(f, [(170, cy), (226, cy)])
        node(f, 226, y, 170, h, *proc, dashed=maint)
        flow(f, [(396, cy), (470, cy)], acct, at=(434, cy - 5), dashed=maint)
    legend(f, 10, 420, [("solid", "백업 전송(S3 계정)"), ("dashed", "저장소 정리 · 검사")])
    f.save("pr-backup-events")


FIGS = {
    "pr-problem-map": problem_map,
    "pr-symptom-cause": symptom_cause,
    "pr-detect-delay": detect_delay,
    "pr-wait-chain": wait_chain,
    "pr-two-networks": two_networks,
    "pr-vm-roles": vm_roles,
    "pr-backup-events": backup_events,
}
