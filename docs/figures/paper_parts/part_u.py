"""트러블슈팅 기록(docs/troubleshooting/003~009)의 추적 도해.

가설 → 확인 → 기각·채택, 증상이 난 층 → 원인의 층, 시간 순서를 그린다.
값은 각 기록 원문(결과 파일과 작업 기록에서 옮긴 것)에 있는 것만 쓴다.
001과 002는 이미 있는 그림(troubleshooting-apparmor, storage-decision)을 가리킨다.
"""
from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, cyl, doc, diamond, flow, blocked, legend, sub

W = 820


def dns_detour():
    """003. 증상은 DNS 층에 났고 원인은 링크 층에 있었다."""
    f = Fig(W, 340)
    layers = ["응용 · apt-get", "이름 풀이 · DNS", "경로 · 게이트웨이", "주소 · DHCP", "링크 · eth0"]
    xs, ws, h = 50, 190, 36
    cy = [40 + i * 52 + h / 2 for i in range(5)]
    f.text(xs + ws / 2, 22, "층", size=13, fill=GREY)
    for i, s in enumerate(layers):
        node(f, xs, cy[i] - h / 2, ws, h, s, shade=(i == 4))
    # 원인에서 위로 번진 실패
    f._path([(xs, cy[4]), (26, cy[4]), (26, cy[0]), (xs, cy[0])], False, 2.2, INK, arrow=True)
    # 헛짚은 시도 세 번
    f.text(460, 22, "①~③ DNS 수정", size=13, fill=GREY)
    xa = [330, 440, 550]
    flow(f, [(xs + ws, cy[1]), (xa[0], cy[1])], "이름 풀이 실패", at=(285, cy[1] - 5), dashed=True)
    for i, x in enumerate(xa):
        node(f, x, cy[1] - h / 2, 80, h, f"시도 {'①②③'[i]}", dashed=True)
        if i < 2:
            flow(f, [(x + 80, cy[1]), (xa[i + 1], cy[1])], dashed=True)
    blocked(f, [(630, cy[1]), (670, cy[1])])
    # 관찰로 전환
    flow(f, [(590, cy[1] + h / 2), (590, cy[4] - 30)], "④ 관찰", at=(590, (cy[1] + cy[4]) / 2))
    diamond(f, 590, cy[4], 170, 60, "ip -br a", "빌드 환경 안")
    flow(f, [(505, cy[4]), (xs + ws, cy[4])], "DOWN · 주소 없음", at=(372, cy[4] - 6), sw=2.2)
    node(f, 705, cy[4] - h / 2, 110, h, "수동 링크 설정")
    flow(f, [(675, cy[4]), (705, cy[4])])
    legend(f, 26, 326, [("bold", "원인과 그 영향"), ("dashed", "헛짚은 시도"), ("blocked", "실패"),
                        ("shade", "원인의 층")])
    f.save("ts-dns-detour")


def pitr_timeline():
    """004. 목표 시각 값이 두 곳으로 가고, 설정 쪽에서 실패해 DB가 약 45초 멈췄다."""
    f = Fig(W, 490)
    # (a) 값의 흐름
    doc(f, 20, 86, 150, 52, "목표 시각", "ISO 8601 · Z")
    rows = [(40, "공통"), (112, "고치기 전"), (184, "고친 뒤")]
    for yc, tag in rows:
        f._path([(170, 112), (200, 112), (200, yc), (240, yc)], False, 1.0, INK, arrow=True)
        f.text(240, yc - 24, tag, size=12, anchor="start", fill=GREY)
    node(f, 240, 22, 150, 36, "백업 선택")
    f.text(410, 45, "성공", size=12, anchor="start", fill=GREY)
    node(f, 240, 94, 200, 36, "recovery_target_time")
    blocked(f, [(440, 112), (480, 112)])
    f.text(496, 117, "DB 기동 실패", size=12, anchor="start", fill=GREY)
    node(f, 240, 162, 120, 44, "형식 변환", "+00", shade=True)
    node(f, 400, 166, 200, 36, "recovery_target_time")
    node(f, 640, 166, 120, 36, "WAL 재생")
    flow(f, [(360, 184), (400, 184)])
    flow(f, [(600, 184), (640, 184)])
    sub(f, 410, 236, "a", "목표 시각 값의 흐름")

    # (b) 시간 순서. 10:19:50 ~ 10:21:00 UTC, 초당 10픽셀
    x0, y_ax = 100, 400

    def X(sec):  # 10:19:50부터 지난 초
        return x0 + sec * 9.5

    for k in range(8):
        sec = k * 10
        f.line(X(sec), y_ax, X(sec), y_ax + 5, sw=1.0)
        m, s = divmod(50 + sec, 60)
        f.text(X(sec), y_ax + 22, f"10:{19 + m:02d}:{s:02d}", size=12)
    f.line(x0, y_ax, X(70), y_ax, sw=1.0)
    f.text(X(35), y_ax + 46, "시각 (UTC)", size=13)
    bars = [("주문 요청", 11.695, 20, False, "x"), ("첫 시도", 10, 20, False, "x"),
            ("재시도", 42, 55.1, False, "dot"), ("DB 정지", 10, 55.1, True, None)]
    for i, (name, a, b, shade, end) in enumerate(bars):
        y = 286 + i * 28
        f.text(10, y + 4, name, size=12, anchor="start")
        f.rect(X(a), y - 7, X(b) - X(a), 14, rx=0, sw=1.0, fill=FILL if shade else "#ffffff")
        if end == "x":
            f.cross(X(b), y, r=5)
        elif end == "dot":
            f.dot(X(b), y, r=4, sw=1.0, fill=INK)
    f.text(X(55.1) + 12, 346, "13.1초", size=12, anchor="start", fill=GREY)
    f.text(X(56.5), 374, "약 45초", size=12, anchor="start", fill=GREY)
    t = X(8.857)
    f.line(t, 266, t, y_ax, dashed=True, sw=1.0, stroke=GREY)
    f.text(t, 260, "목표 시각", size=12, fill=GREY)
    sub(f, 410, 478, "b", "DB가 멈춘 구간")
    f.save("ts-pitr-timeline")


def archive_hypotheses():
    """005. 보관 경로 가설은 수동 전환으로 기각, 전환 시점 가설은 5분의 일치로 추정 채택."""
    f = Fig(W, 560)
    node(f, 300, 10, 220, 46, "손실 375건 중 375건", "보관 주기 10초 직후")
    # 두 가설
    flow(f, [(410, 56), (410, 76), (150, 76), (150, 96)], dashed=True)
    flow(f, [(410, 56), (410, 76), (560, 76), (560, 96)], sw=2.2)
    node(f, 55, 96, 190, 46, "보관 경로", "WAL-G · 저장소")
    node(f, 460, 96, 200, 46, "전환 시점 판단")
    # 가설 1: 수동 전환
    flow(f, [(150, 142), (150, 175)], dashed=True)
    diamond(f, 150, 210, 160, 70, "수동 전환")
    f.text(70, 182, "③", size=13)
    blocked(f, [(150, 245), (150, 278)])
    f.text(150, 302, "즉시 성공", size=12, fill=GREY)
    # 가설 2: 세 가지 확인
    dx = [420, 560, 700]
    names = [("DB 로그",), ("재현 2회",), ("첫 자동", "전환")]
    nums = ["①", "②", "④"]
    results = ["전환 없음", "전환 없음", "5분 1초"]
    f.line(420, 160, 560, 160, sw=1.0)
    f.line(560, 160, 700, 160, sw=2.2)
    f.line(560, 142, 560, 160, sw=2.2)
    for i, x in enumerate(dx):
        flow(f, [(x, 160), (x, 175)], sw=2.2 if i == 2 else 1.0)
        diamond(f, x, 210, 124, 70, *names[i])
        f.text(x - 62, 182, nums[i], size=13)
        f.line(x, 245, x, 290, sw=2.2 if i == 2 else 1.0)
        f.label(x, 272, results[i], size=12)
    f.line(420, 290, 560, 290, sw=1.0)
    f.line(560, 290, 700, 290, sw=2.2)
    flow(f, [(560, 290), (560, 316)], sw=2.2)
    node(f, 430, 316, 260, 46, "체크포인터의 첫 깨어남", "checkpoint_timeout 5분", dashed=True)
    flow(f, [(560, 362), (560, 396)], sw=2.2)
    node(f, 430, 396, 260, 46, "시작할 때 CHECKPOINT", "ti-pg-wake-checkpointer", shade=True)
    flow(f, [(560, 442), (560, 476)])
    node(f, 450, 476, 220, 40, "측정 RPO 2.3~8.9초")
    legend(f, 20, 548, [("bold", "채택"), ("dashed", "기각 · 추정"), ("blocked", "기각"), ("shade", "해결")])
    f.save("ts-archive-hypotheses")


def hang_trace():
    """006. 저장소 차단이 끝나지 않는 백업이 되고, 결과 파일에는 직전의 성공이 남았다."""
    f = Fig(W, 500)
    y, h = 60, 46
    cyl(f, 10, y, 120, h, "Ceph S3")
    node(f, 175, y, 130, h, "wal-g", "backup-push")
    node(f, 350, y, 130, h, "유닛", "activating")
    doc(f, 525, y, 130, h, "결과 파일", "직전의 성공")
    node(f, 700, y, 110, h, "감시", "정상 판정", shade=True)
    blocked(f, [(175, y + h / 2), (136, y + h / 2)])
    f.text(155, y - 8, "연결 거부", size=12, fill=GREY)
    f._path([(280, y), (280, y - 26), (200, y - 26), (200, y)], True, 1.0, INK, arrow=True)
    f.label(240, y - 21, "재시도", size=12)
    flow(f, [(305, y + h / 2), (350, y + h / 2)])
    flow(f, [(480, y + h / 2), (525, y + h / 2)])
    flow(f, [(655, y + h / 2), (700, y + h / 2)])
    # 고친 뒤 더한 확인
    node(f, 175, 156, 130, 46, "제한 시간 300초", "종료 코드 124", sw=2.2)
    node(f, 525, 156, 130, 46, "결과의 나이", "26시간 이내", sw=2.2)
    flow(f, [(240, 156), (240, y + h)], sw=2.2)
    flow(f, [(590, 156), (590, y + h)], sw=2.2)
    legend(f, 10, 232, [("blocked", "연결 거부"), ("dashed", "재시도"), ("bold", "고친 뒤 더한 확인"),
                        ("shade", "틀린 판정")])
    sub(f, 410, 262, "a", "증상에서 원인까지")

    # (b) 끝날 때까지 걸린 시간
    x0, x1, smax = 220, 790, 700
    y_ax = 410

    def X(s):
        return x0 + (x1 - x0) * s / smax

    rows = [("WAL-G 백업 · 고치기 전", 630, None), ("WAL-G 내려받기 · 틀린 키", 540, None),
            ("WAL-G 백업 · 고친 뒤", 300, "124"), ("Restic 백업", 13, "1")]
    for i, (name, s, code) in enumerate(rows):
        yy = 296 + i * 28
        f.text(10, yy + 4, name, size=12, anchor="start")
        f.rect(x0, yy - 7, X(s) - x0, 14, rx=0, sw=1.0, fill="#ffffff" if code else FILL)
        if code:
            f.dot(X(s), yy, r=4, sw=1.0, fill=INK)
            f.text(X(s) + 10, yy + 4, f"종료 {code}", size=12, anchor="start", fill=GREY)
        else:
            f.line(X(s), yy, X(s) + 30, yy, dashed=True, sw=1.0)
    for k in range(8):
        s = k * 100
        f.line(X(s), y_ax, X(s), y_ax + 5, sw=1.0)
        f.text(X(s), y_ax + 22, str(s), size=12)
    f.line(x0, y_ax, x1, y_ax, sw=1.0)
    f.text((x0 + x1) / 2, y_ax + 46, "끝날 때까지 걸린 시간 (초)", size=13)
    legend(f, 10, 490, [("shade", "끝나지 않음")])
    f.dot(150, 486, r=4, sw=1.0, fill=INK)
    f.text(162, 490, "종료 코드를 남기고 끝남", size=12, anchor="start")
    f.line(340, 486, 370, 486, dashed=True, sw=1.0)
    f.text(378, 490, "관찰을 멈춘 뒤", size=12, anchor="start")
    f.save("ts-hang-trace")


def audit_layers():
    """007. 모든 신호가 정상이었고, 사건을 일으키자 커널 층의 어긋남이 드러났다."""
    f = Fig(W, 400)
    # (a) 본 신호와 판정
    for x, s in ((80, "층"), (240, "본 신호"), (360, "판정")):
        f.text(x, 22, s, size=13, fill=GREY)
    rows = [("실행 결과", "failed=0", True), ("서비스", "auditd active", True),
            ("파일", "changed=0", True), ("로그 양", "수만 건", True),
            ("사건 기록", "키 읽기 0건", False), ("커널 규칙", "12개 / 14개", False)]
    for i, (layer, sig, ok) in enumerate(rows):
        y = 36 + i * 46
        node(f, 20, y, 120, 32, layer, shade=(i == 5))
        f.text(240, y + 21, sig, size=12)
        if ok:
            f.dot(360, y + 16, r=6, sw=1.0)
        else:
            f.cross(360, y + 16, r=6)
    f.line(14, 36 + 4 * 46 - 7, 390, 36 + 4 * 46 - 7, dashed=True, sw=1.0, stroke=GREY)
    f.dot(26, 342, r=6, sw=1.0)
    f.text(38, 346, "정상", size=12, anchor="start")
    f.cross(96, 342, r=5)
    f.text(108, 346, "어긋남", size=12, anchor="start")
    sub(f, 200, 384, "a", "본 신호")

    # (b) 고친 뒤의 확인
    cx = 600
    node(f, 520, 26, 160, 36, "커널 규칙 수")
    flow(f, [(cx, 62), (cx, 84)])
    diamond(f, cx, 114, 170, 60, "파일과 같음", "변경 없음")
    flow(f, [(685, 114), (730, 114)], "예", at=(707, 108))
    node(f, 730, 96, 70, 36, "통과")
    flow(f, [(cx, 144), (cx, 170)], "아니오", at=(cx + 26, 162))
    node(f, 520, 170, 160, 36, "augenrules --load")
    flow(f, [(cx, 206), (cx, 228)])
    diamond(f, cx, 258, 170, 60, "다시 세어", "같음")
    flow(f, [(685, 258), (765, 258), (765, 132)], "예", at=(720, 252))
    flow(f, [(cx, 288), (cx, 314)], "아니오", at=(cx + 26, 306))
    node(f, 520, 314, 160, 36, "작업 실패", sw=2.2)
    sub(f, 610, 384, "b", "고친 뒤의 확인")
    f.save("ts-audit-layers")


def repo_trace():
    """008. 새 VM의 문제로 보였지만 기존 VM과 호스트에서도 같았다."""
    f = Fig(W, 560)
    node(f, 300, 10, 220, 46, "cloud-init 대기 18분", "ti-lb-1")
    flow(f, [(410, 56), (410, 88)])
    diamond(f, 410, 120, 180, 64, "cloud-init", "상태")
    f.text(310, 98, "①", size=13)
    f.line(410, 152, 410, 186, sw=1.0)
    f.label(410, 174, "apt-get update 대기", size=12)
    f.line(150, 186, 670, 186, sw=1.0)
    hyp = [(150, "새 VM 문제", ("기존 VM · 호스트", "같은 curl"), "②"),
           (410, "우리 네트워크", ("다른 주소",), "③"),
           (670, "외부 저장소", ("저장소 IP별", "80번 포트"), "④")]
    for i, (x, h, d, n) in enumerate(hyp):
        last = i == 2
        flow(f, [(x, 186), (x, 236)], dashed=not last, sw=2.2 if last else 1.0)
        f.label(x, 216, h, size=12)
        diamond(f, x, 270, 180, 68, *d)
        f.text(x - 98, 248, n, size=13)
    blocked(f, [(150, 304), (150, 336)])
    f.text(150, 358, "같은 실패", size=12, fill=GREY)
    blocked(f, [(410, 304), (410, 336)])
    f.text(410, 358, "모두 정상", size=12, fill=GREY)
    f.line(670, 304, 670, 392, sw=2.2)
    f.label(670, 332, "9개 중 2개 열림", size=12)
    f._path([(670, 392), (630, 392)], False, 2.2, INK, arrow=True)
    node(f, 410, 370, 220, 46, "기본 저장소 장애", "상한 없는 대기", shade=True)
    flow(f, [(470, 416), (470, 436), (300, 436), (300, 460)], sw=2.2)
    flow(f, [(570, 416), (570, 460)])
    node(f, 200, 460, 200, 46, "국내 미러", "apt_mirror", sw=2.2)
    node(f, 470, 460, 200, 46, "cloud-init 의존 축소")
    legend(f, 20, 548, [("bold", "채택 · 해결"), ("dashed", "기각된 가설"), ("blocked", "기각"),
                        ("shade", "원인")])
    f.save("ts-repo-trace")


def rename_deps():
    """009. 옛 경로를 쥔 것과 조치 순서."""
    f = Fig(W, 360)
    f.text(330, 22, "경로를 쥔 것", size=13, fill=GREY)
    f.text(560, 22, "조치 순서", size=13, fill=GREY)
    cyl(f, 10, 120, 170, 90, "작업 디렉터리", "~/project")
    rows = [("문서 생성 도구", "① 복사"), ("다른 세션", "② 종료"), ("작업 중 세션", "③ 이동 · 옛 경로 링크"),
            ("메모리 · 대화 기록", "④ 새 경로 연결"), ("타이머 유닛 2개", "⑤ 재설치"), ("셸 6개", "⑥ cd")]
    for i, (dep, act) in enumerate(rows):
        y = 36 + i * 50
        c = y + 18
        f.line(180, 165, 250, c, sw=1.0, dashed=True)
        node(f, 250, y, 160, 36, dep, shade=(i == 1))
        flow(f, [(410, c), (470, c)])
        node(f, 470, y, 180, 36, act)
    # 같은 날 뒤: 링크 제거
    c2 = 36 + 2 * 50 + 18
    flow(f, [(650, c2), (690, c2)])
    node(f, 690, c2 - 18, 120, 36, "사용처 0 재확인")
    flow(f, [(750, c2 + 18), (750, c2 + 62)])
    node(f, 690, c2 + 62, 120, 36, "링크 제거")
    legend(f, 10, 346, [("dashed", "옛 경로에 기댐"), ("solid", "조치"), ("shade", "사용자 확인 뒤")])
    f.save("ts-rename-deps")


FIGS = {
    "ts-dns-detour": dns_detour,
    "ts-pitr-timeline": pitr_timeline,
    "ts-archive-hypotheses": archive_hypotheses,
    "ts-hang-trace": hang_trace,
    "ts-audit-layers": audit_layers,
    "ts-repo-trace": repo_trace,
    "ts-rename-deps": rename_deps,
}
