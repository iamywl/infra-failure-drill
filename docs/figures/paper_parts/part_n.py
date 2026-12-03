"""논문용 그림: 4.5~4.9절(설계)의 도해. 접두어 ds-.

표로 적던 것(망가지는 범위, 검증 항목, 관측 흐름, 알림 개선의 판정 기준, 하드닝 선별, ufw 충돌의 해결,
롤링 패치 절차)을 이름표만 쓰는 도해로 바꾼 것이다. 읽는 측정값이 없다. 설명은 캡션이 맡는다.
"""
from gen_figures import Fig
from paper_parts.style import GREY, node, cyl, actor, doc, diamond, zone, flow, blocked, legend, sub

W = 820
W1 = 400


def _mark(f, x, y, kind):
    """확인 정도. full: 실제로 망가뜨려 확인, half: 알림만 확인, none: 해 보지 않음."""
    if kind == "full":
        f.dot(x, y, r=7, sw=1.0, fill="#000000")
    elif kind == "half":
        f.dot(x, y, r=7, sw=1.0)
        f.nodes.append({"type": "vector", "x": x - 7, "y": y - 7, "closed": True,
                        "path": "M 7 0 A 7 7 0 0 0 7 14 Z",
                        "props": {"fill": "#000000", "stroke": "#000000", "strokeWeight": 1.0}})
    else:
        f.dot(x, y, r=7, sw=1.0)


def scope_recovery():
    """망가지는 범위마다 남는 것, 되살리는 길, 확인 정도. 아래 두 줄은 범위가 아니라 권한과 키로 번지는 길."""
    f = Fig(W, 560)
    xs = (52, 262, 472)
    ws = (170, 170, 220)
    mx = 760
    for x, w, s in zip(xs, ws, ("망가지는 곳", "남는 것", "되살리는 길")):
        f.text(x + w / 2, 22, s, size=13, fill=GREY)
    f.text(mx, 22, "확인", size=13, fill=GREY)
    rows = [
        ("①", ("DB 프로세스",), ("데이터 디스크", "백업"), ("프로세스 재기동",), "full", False),
        ("②", ("데이터 디스크",), ("전체 백업 · WAL",), ("빈 디스크에 복원", "WAL 끝까지 재생"), "full", False),
        ("③", ("주문 삭제", "사람의 실수"), ("전체 백업 · WAL",), ("삭제 직전까지", "WAL 재생"), "full", False),
        ("④", ("저장 디스크 1개",), ("사본 2개",), ("조치 없이 계속 사용",), "full", False),
        ("⑤", ("DB VM 전체",), ("전체 백업 · WAL",), ("VM 재생성", "그 뒤 ②와 같음"), "half", False),
        ("⑥", ("백업 VM 전체",), ("운영 DB",), ("백업 VM 재생성", "새 전체 백업"), "none", False),
        ("⑦", ("호스트",), ("없음",), ("없음",), "none", True),
    ]
    y0, step, h = 36, 50, 40

    def row(y, tag, a, b, c, mark, lost):
        f.text(24, y + h / 2 + 5, tag, size=13)
        node(f, xs[0], y, ws[0], h, *a)
        node(f, xs[1], y, ws[1], h, *b, shade=lost)
        node(f, xs[2], y, ws[2], h, *c, shade=lost)
        flow(f, [(xs[0] + ws[0], y + h / 2), (xs[1], y + h / 2)])
        flow(f, [(xs[1] + ws[1], y + h / 2), (xs[2], y + h / 2)])
        _mark(f, mx, y + h / 2, mark)

    for i, (tag, a, b, c, mark, lost) in enumerate(rows):
        row(y0 + i * step, tag, a, b, c, mark, lost)
    ysep = y0 + len(rows) * step + 4
    f.line(14, ysep, 806, ysep, dashed=True, sw=0.8, stroke=GREY)
    f.text(14, ysep + 20, "범위가 아니라 권한 · 키로 번지는 길", size=12, anchor="start", fill=GREY)
    row(ysep + 30, "", ("DB 서버 탈취",), ("보장 없음",), ("백업 삭제 가능", "객체 잠금 없음"), "none", True)
    row(ysep + 30 + step, "", ("암호화 키 손실",), ("암호문 백업",), ("복구 불가",), "full", True)

    ly = 548
    _mark(f, 24, ly - 4, "full")
    f.text(38, ly, "망가뜨려 확인", size=12, anchor="start")
    _mark(f, 150, ly - 4, "half")
    f.text(164, ly, "알림만 확인", size=12, anchor="start")
    _mark(f, 264, ly - 4, "none")
    f.text(278, ly, "해 보지 않음", size=12, anchor="start")
    legend(f, 390, ly, [("shade", "남는 것 · 되살릴 길 없음")])
    f.save("ds-scope-recovery")


def verify_checks():
    """복구 검증의 여섯 항목: 기준값과 대조하는 셋, 복원본 자체를 보는 둘, 운영 보호 하나."""
    f = Fig(W, 410)
    cyl(f, 20, 36, 120, 60, "운영 DB")
    doc(f, 186, 40, 120, 52, "기준값", "건수 · 요약값")
    flow(f, [(140, 66), (186, 66)], "읽기", at=(163, 60))
    cyl(f, 20, 196, 120, 60, "백업 저장소")
    cyl(f, 186, 196, 120, 60, "복원본", "격리 VM")
    flow(f, [(140, 226), (186, 226)])
    f.text(163, 186, "읽기 전용 계정", size=12, fill=GREY)
    actor(f, 176, 322, 140, 44, "INJECT_FAULT")
    flow(f, [(246, 322), (246, 256)], dashed=True)
    f.text(256, 300, "일부러 낸 결함", size=12, anchor="start", fill=GREY)

    zone(f, 360, 14, 240, 152, "기준값과 대조")
    for i, s in enumerate(("표식 복원", "건수 일치", "내용 일치")):
        node(f, 380, 42 + i * 40, 200, 30, s)
    zone(f, 360, 180, 240, 112, "복원본 자체")
    for i, s in enumerate(("행 체크섬", "물리 구조")):
        node(f, 380, 208 + i * 40, 200, 30, s)
    zone(f, 360, 306, 240, 68, "운영 보호")
    node(f, 380, 334, 200, 30, "archive_mode 꺼짐")

    # 기준값 → 대조, 복원본 → 세 묶음
    flow(f, [(306, 60), (360, 60)])
    f.line(306, 226, 332, 226, sw=1.0)
    f.line(332, 136, 332, 340, sw=1.0)
    flow(f, [(332, 136), (360, 136)])
    flow(f, [(332, 236), (360, 236)])
    flow(f, [(332, 340), (360, 340)])

    # 세 묶음 → 판정
    for y in (90, 236, 340):
        f.line(600, y, 624, y, sw=1.0)
    f.line(624, 90, 624, 340, sw=1.0)
    flow(f, [(624, 200), (652, 200)])
    diamond(f, 712, 200, 120, 64, "판정")
    node(f, 662, 60, 100, 40, "종료 코드 0")
    node(f, 662, 300, 100, 40, "종료 코드 1", shade=True)
    flow(f, [(712, 168), (712, 100)], "모두 일치", at=(712, 138))
    flow(f, [(712, 232), (712, 300)], "하나라도 다름", at=(712, 270))
    legend(f, 20, 402, [("solid", "데이터 · 비교"), ("dashed", "검증기 시험"), ("shade", "실패")])
    f.save("ds-verify-checks")


def obs_events():
    """세 가지 사건이 어디를 거쳐 처리되는가. 지표 변화, 백업 결과 파일, 로그 한 줄."""
    f = Fig(W, 352)
    zone(f, 10, 10, 800, 176, "지표")
    zone(f, 10, 200, 800, 112, "로그")
    c = (24, 160, 330, 510, 660)
    w = (100, 100, 110, 100, 140)
    # 지표 줄
    doc(f, c[0], 32, w[0], 44, "백업 결과", "JSON")
    node(f, c[0], 112, w[0], 44, "VM · DB", "상태")
    node(f, c[1], 112, w[1], 44, "exporter")
    cyl(f, c[2], 104, w[2], 60, "Victoria", "Metrics")
    node(f, c[3], 112, w[3], 44, "vmalert")
    node(f, c[4], 112, w[4], 44, "Alertmanager")
    flow(f, [(c[0] + w[0], 54), (c[1] + w[1] / 2, 54), (c[1] + w[1] / 2, 112)], "textfile", at=(c[1] + 18, 48))
    flow(f, [(c[0] + w[0], 134), (c[1], 134)])
    flow(f, [(c[1] + w[1], 134), (c[2], 134)], "15초 수집", at=(c[1] + w[1] + 35, 128), dashed=True)
    flow(f, [(c[2] + w[2], 134), (c[3], 134)], "15초 평가", at=(c[2] + w[2] + 35, 128), dashed=True)
    flow(f, [(c[3] + w[3], 134), (c[4], 134)], "for", at=(c[3] + w[3] + 25, 128), sw=2.2)
    # 로그 줄
    doc(f, c[0], 236, w[0], 44, "로그 한 줄")
    node(f, c[1], 236, w[1], 44, "Fluent Bit")
    cyl(f, c[2], 228, w[2], 60, "OpenSearch")
    node(f, c[3], 236, w[3], 44, "Grafana")
    doc(f, c[4], 236, w[4], 44, "통지 기록")
    flow(f, [(c[0] + w[0], 258), (c[1], 258)])
    flow(f, [(c[1] + w[1], 258), (c[2], 258)], "전송", at=(c[1] + w[1] + 35, 252))
    flow(f, [(c[2] + w[2], 258), (c[3], 258)], "조회", at=(c[2] + w[2] + 35, 252))
    # VictoriaMetrics → Grafana(조회), Alertmanager → 통지 기록(알림)
    flow(f, [(c[2] + w[2] - 20, 160), (c[2] + w[2] - 20, 196), (c[3] + 40, 196), (c[3] + 40, 236)])
    flow(f, [(c[4] + w[4] / 2, 156), (c[4] + w[4] / 2, 236)], "묶음 대기", at=(c[4] + w[4] / 2, 224), sw=2.2)
    legend(f, 10, 342, [("dashed", "주기적 수집 · 평가"), ("solid", "전송 · 조회"), ("bold", "알림")])
    f.save("ds-obs-events")


def alert_criteria():
    """알림 설정을 바꾼 것이 개선인지 정하는 세 기준. 통지 수 하나만 보지 않는다."""
    f = Fig(W, 184)
    doc(f, 14, 30, 120, 44, "기준선 설정")
    doc(f, 14, 120, 120, 44, "개선 설정")
    node(f, 184, 74, 120, 46, "같은 장애 훈련")
    flow(f, [(134, 52), (160, 52), (160, 88), (184, 88)])
    flow(f, [(134, 142), (160, 142), (160, 106), (184, 106)])
    ys = (14, 74, 134)
    names = (("발생 통지 수",), ("원인 알림 누락",), ("울리면 안 되는", "장애의 통지"))
    goals = ("감소", "0건", "0건")
    f.line(304, 97, 330, 97, sw=1.0)
    f.line(330, 36, 330, 156, sw=1.0)
    for y, n, g in zip(ys, names, goals):
        flow(f, [(330, y + 22), (354, y + 22)])
        node(f, 354, y, 160, 44, *n)
        f.line(514, y + 22, 560, y + 22, sw=1.0)
        f.text(537, y + 16, g, size=12, fill=GREY)
    f.line(560, 36, 560, 156, sw=1.0)
    flow(f, [(560, 97), (600, 97)])
    diamond(f, 664, 97, 128, 64, "셋 모두", "충족")
    node(f, 744, 76, 66, 42, "채택")
    f.line(728, 97, 744, 97, sw=1.0)
    f.save("ds-alert-criteria")


def hardening_select():
    """CIS 벤치마크에서 막는 위험을 설명할 수 있는 항목만 골라 코드로 적용."""
    f = Fig(W, 250)
    doc(f, 14, 70, 116, 50, "CIS 벤치마크", "Ubuntu 24.04")
    diamond(f, 232, 95, 150, 80, "막는 위험", "설명 가능")
    flow(f, [(130, 95), (157, 95)])
    zone(f, 336, 10, 474, 170, "적용 · Ansible hardening 역할")
    items = [("네트워크", "커널 값"), ("프로세스", "보호"), ("코어 덤프", "금지"), ("커널 모듈", "차단"),
             ("SSH 강화",), ("umask", "파일 권한"), ("/dev/shm", "noexec"), ("보안 업데이트", "자동 적용")]
    for i, it in enumerate(items):
        x = 350 + (i % 4) * 114
        y = 36 + (i // 4) * 70
        node(f, x, y, 104, 52, *it)
    flow(f, [(307, 95), (336, 95)], "예", at=(320, 89))
    node(f, 172, 180, 120, 44, "제외", "비밀번호 복잡도")
    flow(f, [(232, 135), (232, 180)], "아니오", at=(258, 162))
    f.text(573, 210, "VM 6대에 같은 역할을 적용", size=12, fill=GREY)
    f.save("ds-hardening-select")


def ufw_fix():
    """ufw가 다시 읽을 때 쓰는 값을 하드닝 값과 같게 맞춰 충돌을 없앴다."""
    f = Fig(W, 236)

    def panel(ox, ufw_val, result, fixed):
        node(f, ox + 10, 16, 116, 44, "Ansible", "하드닝 값 1")
        doc(f, ox + 10, 128, 116, 44, "ufw 설정 파일", f"값 {ufw_val}")
        node(f, ox + 196, 72, 100, 44, "커널 값", "log_martians", shade=not fixed)
        node(f, ox + 322, 72, 70, 44, *result)
        flow(f, [(ox + 126, 38), (ox + 160, 38), (ox + 160, 86), (ox + 196, 86)])
        flow(f, [(ox + 126, 150), (ox + 160, 150), (ox + 160, 102), (ox + 196, 102)])
        f.text(ox + 134, 28, "적용할 때", size=12, anchor="start", fill=GREY)
        f.text(ox + 134, 168, "ufw 다시 읽기", size=12, anchor="start", fill=GREY)
        flow(f, [(ox + 296, 94), (ox + 322, 94)])
        f.text(ox + 357, 134, "멱등성 검사", size=12, fill=GREY)
        if fixed:
            flow(f, [(ox + 50, 60), (ox + 50, 128)], "값 맞춤", at=(ox + 50, 98))

    panel(0, 0, ("매번", "변경"), False)
    panel(420, 1, ("변경", "없음"), True)
    f.line(410, 10, 410, 196, dashed=True, sw=0.8, stroke=GREY)
    sub(f, 200, 222, "a", "고치기 전")
    sub(f, 620, 222, "b", "고친 뒤")
    f.save("ds-ufw-fix")


def rolling_flow():
    """웹 서버 한 대의 롤링 패치 판단 흐름. 실패하면 그 자리에서 멈춘다."""
    f = Fig(W, 390)
    node(f, 95, 12, 110, 38, "시작 안 함", shade=True)
    f.text(28, 114, "시작", size=12, fill=GREY)
    flow(f, [(46, 110), (85, 110)])
    diamond(f, 150, 110, 130, 64, "다른 서버", "정상")
    flow(f, [(150, 78), (150, 50)], "아니오", at=(176, 68), dashed=True)
    node(f, 255, 88, 120, 44, "비우기", "drain")
    node(f, 405, 88, 120, 44, "세션 0", "대기")
    node(f, 555, 88, 120, 44, "패치 · 재부팅")
    flow(f, [(215, 110), (255, 110)], "예", at=(235, 104))
    flow(f, [(375, 110), (405, 110)])
    flow(f, [(525, 110), (555, 110)])
    flow(f, [(615, 132), (615, 188)])
    diamond(f, 615, 220, 130, 64, "/healthz", "200")
    node(f, 410, 198, 110, 44, "복귀", "ready")
    diamond(f, 320, 220, 130, 64, "HAProxy", "UP")
    node(f, 95, 198, 110, 44, "다음 서버")
    flow(f, [(550, 220), (520, 220)], "예", at=(535, 214))
    flow(f, [(410, 220), (385, 220)])
    flow(f, [(255, 220), (205, 220)], "예", at=(230, 214))
    flow(f, [(150, 198), (150, 142)])
    node(f, 290, 300, 350, 40, "중단 · 비운 서버는 그대로", shade=True)
    flow(f, [(320, 252), (320, 300)], "시간 초과", at=(354, 280), dashed=True)
    flow(f, [(615, 252), (615, 300)], "시간 초과", at=(649, 280), dashed=True)
    zone(f, 690, 160, 120, 182, "대상 아님")
    for i, s in enumerate(("DB", "저장소", "관측", "LB")):
        node(f, 706, 186 + i * 38, 88, 30, s)
    legend(f, 20, 378, [("solid", "다음 단계"), ("dashed", "멈춤"), ("shade", "사람이 조치")])
    f.save("ds-rolling-flow")


FIGS = {"ds-scope-recovery": scope_recovery, "ds-verify-checks": verify_checks, "ds-obs-events": obs_events,
        "ds-alert-criteria": alert_criteria, "ds-hardening-select": hardening_select, "ds-ufw-fix": ufw_fix,
        "ds-rolling-flow": rolling_flow}
