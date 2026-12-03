"""논문용 그림: 6장 논의(문제와 해결, 되풀이된 패턴, 한계와 다음 단계).

모두 개념도다. 읽는 측정값이 없다.
"""
from gen_figures import Fig
from paper_parts.style import GREY, node, zone, flow, legend

W = 820


def problem_map():
    """문제 13건을 원인이 있던 층으로 묶고, 문제 → 원인 → 해결로 잇는다."""
    groups = [
        ("바깥 의존 · 실행 환경", [
            ("001", "VM 시작 실패", "AppArmor 프로필 누락", "풀 디렉터리만 허용", 0),
            ("002", "MinIO 설치 불가", "오픈소스판 배포 중단", "Ceph RGW로 교체", 0),
            ("003", "이미지 빌드 실패", "빌드 환경 장치 꺼짐", "장치 · 주소 직접 설정", 1),
            ("008", "새 VM 구성 멈춤", "기본 저장소 장애", "국내 미러", 0),
        ]),
        ("도구의 기본 동작", [
            ("004", "시점 복구 실패", "목표 시각 형식", "경계에서 형식 변환", 0),
            ("005", "주기 단축 뒤 손실 증가", "재시작 뒤 전환 없음", "시작 때 체크포인트", 1),
            ("006", "백업이 멈춤", "끝없는 재시도", "제한 시간 · 신선도 감시", 0),
            ("—", "30초 규칙이 99초에 울림", "질의 지연 기본값", "5초로 변경", 0),
        ]),
        ("설정의 주인", [
            ("007", "커널에 옛 감사 규칙", "핸들러 유실", "커널 규칙 수 조회", 0),
            ("—", "커널 값 되돌아감", "ufw와 이중 관리", "덮어쓰는 쪽 값 맞춤", 0),
        ]),
        ("구조 · 점검 범위", [
            ("—", "장애 하나에 통지 5건", "증상 알림 따로 통지", "억제 규칙 · 묶음 기준", 0),
            ("—", "재부팅 중 요청 실패", "상태 점검이 늦게 앎", "미리 비우고 복귀", 0),
            ("—", "코드 밖 방화벽 규칙", "선언 대조의 범위", "메우지 않음", 2),
        ]),
    ]
    rows = sum(len(g[1]) for g in groups)
    rh, gh = 40, 30
    h = 40 + rows * rh + len(groups) * (gh + 12) + 40
    f = Fig(W, h)
    xs = (70, 330, 580)
    bw = (220, 210, 210)
    for x, w, s in zip(xs, bw, ("문제", "원인", "해결")):
        f.text(x + w / 2, 22, s, size=13)
    y = 36
    for name, items in groups:
        zh = gh + len(items) * rh
        zone(f, 10, y, 800, zh, name)
        yy = y + gh
        for num, prob, cause, fix, mark in items:
            f.text(40, yy + 21, num, size=12, fill=GREY)
            node(f, xs[0], yy, bw[0], 30, prob)
            node(f, xs[1], yy, bw[1], 30, cause, shade=(mark == 1))
            node(f, xs[2], yy, bw[2], 30, fix, dashed=(mark == 2))
            flow(f, [(xs[0] + bw[0], yy + 15), (xs[1], yy + 15)])
            flow(f, [(xs[1] + bw[1], yy + 15), (xs[2], yy + 15)])
            yy += rh
        y += zh + 12
    legend(f, 20, h - 14, [("shade", "추정으로 남은 원인")])
    f.rect(200, h - 24, 22, 12, rx=0, sw=1.0, dashed=True)
    f.text(230, h - 14, "메우지 않은 틈", size=12, anchor="start")
    f.text(360, h - 14, "번호: 트러블슈팅 기록, —: 기록 번호 없음", size=12, anchor="start", fill=GREY)
    f.save("dc-problem-map")


def pattern_cases():
    """되풀이된 패턴 여섯과 그 패턴이 나타난 사례."""
    cases = ["001 AppArmor", "003 빌드 네트워크", "008 저장소 장애", "006 멈춘 백업",
             "004 시각 형식", "검증기 속이기", "드리프트 훈련", "007 감사 규칙",
             "ufw 이중 관리", "005 보관 주기", "손실 0건 실행", "감지 시간 14초 차"]
    patterns = [
        ("아래층부터 확인", [0, 1, 2]),
        ("끝나지 않는 작업", [2, 3]),
        ("실패 경로는 실패시켜 확인", [3, 4, 5, 6]),
        ("점검 도구의 범위", [6]),
        ("설정 ≠ 동작", [7, 8, 9]),
        ("한 번의 측정은 우연", [9, 10, 11]),
    ]
    ch = 34
    top = 40
    h = top + len(cases) * ch + 10
    f = Fig(W, h)
    f.text(140, 22, "패턴", size=13)
    f.text(680, 22, "사례", size=13)
    cx, cw = 590, 180
    cy = [top + i * ch for i in range(len(cases))]
    for i, s in enumerate(cases):
        node(f, cx, cy[i], cw, 26, s)
    span = len(cases) * ch - 8
    ph = 40
    gap = (span - len(patterns) * ph) / (len(patterns) - 1)
    px, pw = 40, 200
    for j, (name, links) in enumerate(patterns):
        py = top + j * (ph + gap)
        node(f, px, py, pw, ph, name, shade=True)
        for k in links:
            f.line(px + pw, py + ph / 2, cx, cy[k] + 13, sw=1.0)
    f.save("dc-pattern-cases")


def limits_next():
    """남은 한계와 그것이 가리키는 다음 단계. 다음 단계가 없는 한계는 남겨 둔다."""
    groups = [
        ("구조", [("호스트 1대", None), ("한 대뿐인 서버 4대", 1), ("백업 사본 1곳", None)]),
        ("관측 · 알림", [("알림 외부 전송 없음", None), ("관측 서버 자기 감시 없음", 3),
                       ("새 규칙 3개 미발화", 0), ("구성 중 TargetDown 오경보", None)]),
        ("측정", [("규모 · 횟수가 작음", 2), ("추정으로 남은 원인 2건", None)]),
    ]
    nexts = ["새 규칙 3개 울려 보기", "패치 · 재부팅 계획", "알림 훈련 반복", "관측 서버 감시"]
    rh, gh = 38, 28
    rows = sum(len(g[1]) for g in groups)
    h = 40 + rows * rh + len(groups) * (gh + 10) + 34
    f = Fig(W, h)
    f.text(190, 22, "남은 한계", size=13)
    f.text(660, 22, "다음 단계", size=13)
    lx, lw = 90, 200
    ends = {}
    y = 34
    for name, items in groups:
        zh = gh + len(items) * rh
        zone(f, 10, y, 330, zh, name)
        yy = y + gh
        for label, k in items:
            node(f, lx, yy, lw, 28, label, dashed=(k is None))
            if k is not None:
                ends[k] = (lx + lw, yy + 14)
            yy += rh
        y += zh + 10
    nx, nw = 560, 200
    for k, s in enumerate(nexts):
        ny = ends[k][1] - 14
        node(f, nx, ny, nw, 28, s, shade=True)
        sx, sy = ends[k]
        flow(f, [(sx, sy), (nx, sy)])
    legend(f, 20, h - 12, [("shade", "다음 단계")])
    f.rect(140, h - 22, 22, 12, rx=0, sw=1.0, dashed=True)
    f.text(170, h - 12, "한계로 남겨 둠", size=12, anchor="start")
    f.save("dc-limits-next")


FIGS = {"dc-problem-map": problem_map, "dc-pattern-cases": pattern_cases,
        "dc-limits-next": limits_next}
