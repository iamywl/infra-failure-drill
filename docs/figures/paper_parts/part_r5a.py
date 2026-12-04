"""논문용 그림: 학부생 검토(5회차) 반영. 초록~2.3절의 그림. 접두어 r5a-.

5회차 결정을 따른다(앞 회차 약속 그대로).
- 선 세 가지: 진한 실선 = 데이터·요청 방향, 회색 꺾쇠 = 연결을 거는 쪽(데이터와 다를 때만), 점선 + ✕ = 막힌 길.
- 차례는 숫자 든 검은 원(그림마다, 부분 그림이 있으면 부분 그림마다 1부터). 흰 원 ①②③은 목록에만.
- 주황 글씨는 "재지 않음"에만. 손실·한계는 주황 테두리 상자(글씨는 검정). 주황 화살표는 쓰지 않는다.
- 청록은 채택·적용·안전. 비교 대상은 회색 명암으로 나눈다.
- 상자는 윗줄에 하는 일, 아랫줄에 제품 이름.
- 9단계 낱말 비유: 임대 = 주 서버 열쇠(10초마다 연장, 30초 동안 연장이 없으면 대기 서버가 가져가 승격),
  etcd = 열쇠 장부를 든 관리인 3명(2명이 같다고 해야 바뀜), 동기 = 사본까지 적은 뒤 영수증, 비동기 = 영수증부터.

part_r4a 뒤에 읽히므로 r3a-arrow-legend는 같은 이름으로 덮어 그린다. part_x(cx-)는 이 파일보다 뒤라
덮을 수 없어 새 이름으로 그린다.

그림 이름
- r3a-arrow-legend   (덮어 그림) 목록별 기호 표: 개념 그림 ①~⑮, SSH 통로 줄 삭제(이제 검은 원 차례)
- r5a-concept-map    cx-concept-map에 ⑭ 복제: 동기와 비동기를 더하고 이름 잇기를 ⑮로
- r5a-sync-async     복제: 동기와 비동기(응답 시점과 사본에 닿은 시점), 복제는 백업이 아니다
- r5a-tool-scope     cx-tool-scope에서 복제 · 큰 데이터 복구를 해 본 것으로, Patroni · etcd 줄 추가, VM 7
- r5a-ssh-reverse    cx-ssh-reverse의 차례를 검은 원으로
- r5a-role-names     cx-role-names에 (c) DB 두 대(주 서버 정하기 / Patroni, 임대 장부 / etcd)를 더함
- r5a-tool-map       cx-tool-map에 VM 7대, 요청 경로 앱 → HAProxy :5432 → 주 서버, Patroni · etcd
- r5a-environment    cx-environment에 ti-db-2, 차례는 검은 원, 호스트 입력 예외는 주황 테두리 상자

근거
- ti-db-2: terraform/variables.tf 69행(host_octet 22, vcpu 2, memory_mb 4096).
- etcd 구성원: ansible/roles/etcd/tasks/main.yml 머리말(DB 서버 2대와 관측 서버 1대, 과반수 2/3).
- 임대: ansible/group_vars/all/main.yml patroni_ttl 30, patroni_loop_wait 10.
- 동기 + 강등 허용: 같은 파일 patroni_synchronous_mode true, patroni_synchronous_mode_strict false.
- 요청 경로: 앱 → ti-lb-1 HAProxy :5432 → /primary(:8008)가 200인 DB(ansible/roles/patroni/tasks/main.yml 62행 주석).
- 삭제 2초 뒤 대기 서버도 2,600만 → 322건: 보고서 5.13절(9단계 문서).
"""
from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, cyl, actor, doc, zone, flow, blocked, sub
from paper_parts import part_r4a
from paper_parts.part_v import conn, two, role, tw
from paper_parts.part_x import TEAL, ORANGE, cbox, gline, legend_x
from paper_parts.part_r3a import seq

W = 820


# ---------------------------------------------------------------------------
# 그림 읽는 법(덮어 그림): 목록별 기호 표만 바꾼다
# ---------------------------------------------------------------------------
LISTS = [
    ("운영 사이클의 일곱 영역", "① ~ ⑦", "1장"),
    ("2.1절 개념 그림", "① ~ ⑮", "2.1절 제목"),
    ("WAL의 일생 · 시점 복구", "① ~ ⑦", "2.1절 ⑦ ⑧"),
    ("알림 단계", "① ~ ⑧", "2.1절, 모든 알림 그림"),
    ("장애 범위", "① ~ ⑦", "4.5절"),
    ("그림 안 상자의 일 차례", "검은 원 1, 2, 3", "SSH 통로 · 흐름도"),
    ("미니 지도의 단계 차례", "칸 아래 회색 숫자", "4.10절 흐름도 위"),
]


def arrow_legend():
    old = part_r4a.LISTS
    part_r4a.LISTS = LISTS
    try:
        part_r4a.arrow_legend()
    finally:
        part_r4a.LISTS = old


# ---------------------------------------------------------------------------
# 2.1절 개념 지도(⑭ 복제 추가, 이름 잇기는 ⑮)
# ---------------------------------------------------------------------------
CONCEPTS = [
    ("서버와 망", [("①", "가상화", "4.3"), ("②", "네트워크 기초", "2.3 · 4.1"), ("③", "SSH 포트 전달", "2.3 · 4.5")]),
    ("코드와 설정", [("④", "코드로 관리하는 인프라", "4.3 · 4.8"), ("⑤", "설정 파일과 적재", "3.4 · 3.6 · 5.8")]),
    ("백업과 복구", [("⑥", "재해 복구와 훈련", "4.4 · 4.5"), ("⑦", "WAL의 일생", "4.4 · 4.5"),
                ("⑧", "시점 복구 · 타임라인", "4.5 · 5.5"), ("⑨", "RPO와 RTO", "4.5 · 5.5")]),
    ("저장 · 관측 · 패치", [("⑩", "객체 저장소", "4.4"), ("⑪", "관측의 세 갈래", "4.6"),
                      ("⑫", "알림 한 건의 시간축", "4.6 · 4.7"), ("⑬", "롤링 패치", "4.9")]),
    ("DB 두 대", [("⑭", "복제: 동기와 비동기", "5.13")]),
]


def concept_map():
    f = Fig(W, 700)
    lx, x0, bw, bh, gap = 20, 150, 156, 48, 12
    y = 20
    for title, items in CONCEPTS:
        f.text(lx, y + bh / 2 + 4.5, title, size=13, anchor="start", fill=GREY)
        x = x0
        for k, (num, name, used) in enumerate(items):
            node(f, x, y, bw, bh)
            two(f, x + bw / 2, y + bh / 2, f"{num} {name}", f"→ {used}", size=12)
            if k:
                flow(f, [(x - gap, y + bh / 2), (x, y + bh / 2)])
            x += bw + gap
        y += bh + 18
    node(f, x0, y, 4 * bw + 3 * gap, 40, shade=True)
    two(f, x0 + (4 * bw + 3 * gap) / 2, y + 20, "⑮ 하는 일(일반 이름)과 제품 이름", "→ 2.2절 이후의 모든 그림", size=12)
    f.text(lx, y + 24.5, "이름 잇기", size=13, anchor="start", fill=GREY)
    y += 40 + 26
    legend_x(f, lx, y, [("solid", "읽는 순서 (앞 그림을 알아야 뒤 그림이 쉽다)")])
    f.text(470, y, "윗줄 개념 · 아랫줄 처음 쓰이는 절", size=12, anchor="start", fill=GREY)
    f.h = y + 12
    f.save("r5a-concept-map")


# ---------------------------------------------------------------------------
# 복제: 동기와 비동기(개념도)
# ---------------------------------------------------------------------------
def _lanes(f, y0, title_tag, title):
    """세 줄(앱, 주 서버, 대기 서버)의 이름표와 회색 줄. 줄의 y 좌표를 돌려준다."""
    ys = [y0, y0 + 62, y0 + 124]
    names = [("앱", "주문을 넣음"), ("주 서버", "PostgreSQL"), ("대기 서버", "PostgreSQL")]
    for yy, (a, b) in zip(ys, names):
        node(f, 20, yy - 22, 118, 44)
        two(f, 79, yy, a, b)
        gline(f, 138, yy, 790, yy)
    return ys


def _time(f, y):
    f._path([(150, y), (770, y)], False, 1.0, GREY, arrow=True)
    f.text(776, y + 4, "시간", size=12, anchor="start", fill=GREY)


def sync_async():
    f = Fig(W, 1000)
    tx = lambda k: 190 + k * 110   # 시간 칸

    # (a) 동기: 사본까지 적은 뒤 영수증
    y0 = 40
    ya, yp, ys = _lanes(f, y0, "a", "")
    flow(f, [(tx(0), ya + 4), (tx(0), yp - 4)], "주문", at=(tx(0) + 26, ya + 34))
    seq(f, tx(0) - 16, (ya + yp) / 2, 1)
    f.rect(tx(1) - 40, yp - 13, 80, 26, rx=0, sw=1.0)
    f.text(tx(1), yp + 4.5, "WAL에 적음", size=12)
    flow(f, [(tx(2), yp + 4), (tx(2), ys - 4)], "WAL 사본", at=(tx(2) + 36, (yp + ys) / 2 + 4))
    seq(f, tx(2) - 16, (yp + ys) / 2, 2)
    flow(f, [(tx(3), ys - 4), (tx(3), yp + 4)], "받았음", at=(tx(3) + 30, (yp + ys) / 2 + 4))
    seq(f, tx(3) - 16, (yp + ys) / 2, 3)
    flow(f, [(tx(4), yp - 4), (tx(4), ya + 4)], "영수증", at=(tx(4) + 30, (ya + yp) / 2 + 4))
    seq(f, tx(4) - 16, (ya + yp) / 2, 4)
    # 시점 표시: 사본 → 응답 순서
    f.line(tx(2), ys - 10, tx(2), ys + 10, sw=2.4)
    f.text(tx(2), ys + 26, "사본에 닿음", size=12)
    f.line(tx(4), ya - 10, tx(4), ya + 10, sw=2.4)
    f.text(tx(4), ya - 16, "응답", size=12)
    cbox(f, 700, yp - 20, 96, 40, TEAL, "12/4부터", "운영 설정")
    _time(f, ys + 40)
    sub(f, W / 2, ys + 66, "a", "동기: 사본까지 적은 뒤 영수증 (사본에 닿음 → 응답)")

    # (b) 비동기: 영수증부터, 사본은 나중에
    y0 = ys + 128
    ya, yp, ys = _lanes(f, y0, "b", "")
    flow(f, [(tx(0), ya + 4), (tx(0), yp - 4)], "주문", at=(tx(0) + 26, ya + 34))
    seq(f, tx(0) - 16, (ya + yp) / 2, 1)
    f.rect(tx(1) - 40, yp - 13, 80, 26, rx=0, sw=1.0)
    f.text(tx(1), yp + 4.5, "WAL에 적음", size=12)
    flow(f, [(tx(2), yp - 4), (tx(2), ya + 4)], "영수증", at=(tx(2) + 30, (ya + yp) / 2 + 4))
    seq(f, tx(2) - 16, (ya + yp) / 2, 2)
    flow(f, [(tx(5), yp + 4), (tx(5), ys - 4)], "WAL 사본", at=(tx(5) + 36, (yp + ys) / 2 + 4))
    seq(f, tx(5) - 16, (yp + ys) / 2, 3)
    f.line(tx(2), ya - 10, tx(2), ya + 10, sw=2.4)
    f.text(tx(2), ya - 16, "응답", size=12)
    f.line(tx(5), ys - 10, tx(5), ys + 10, sw=2.4)
    f.text(tx(5), ys + 26, "사본에 닿음", size=12)
    # 응답과 사본 사이: 이때 주 서버를 잃으면 응답한 주문이 사라진다
    cbox(f, tx(2) + 14, yp + 14, tx(5) - tx(2) - 50, 34, ORANGE)
    f.text((tx(2) + tx(5) - 36) / 2, yp + 36, "이 사이에 주 서버를 잃으면 사라짐", size=12)
    _time(f, ys + 40)
    sub(f, W / 2, ys + 66, "b", "비동기: 영수증부터, 사본은 나중에 (응답 → 사본에 닿음)")

    ty = ys + 82

    # (c) 복제는 백업이 아니다
    y = ty + 40
    node(f, 40, y, 170, 50)
    two(f, 125, y + 25, "주 서버", "주문 전체 지움 (실수)")
    node(f, 330, y, 170, 50)
    two(f, 415, y + 25, "대기 서버", "주문도 지워짐")
    flow(f, [(210, y + 25), (330, y + 25)], "복제 (2초 뒤)", at=(270, y + 18))
    seq(f, 125, y - 12, 1)
    seq(f, 270, y + 42, 2)
    cyl(f, 600, y - 6, 180, 62)
    two(f, 690, y + 28, "백업 저장소", "지우기 전 백업 · WAL")
    flow(f, [(690, y + 56), (690, y + 96), (125, y + 96), (125, y + 50)], "시점 복구: 지우기 직전으로",
         at=(400, y + 90))
    seq(f, 690, y + 76, 3)
    sub(f, W / 2, y + 128, "c", "복제는 실수까지 복제한다. 되돌리는 것은 백업 (5.13절)")
    y += 160
    legend_x(f, 20, y, [("solid", "데이터 · 요청 방향"), ("orange", "손실 구간"), ("teal", "채택")])
    seq(f, 420, y - 4, 1)
    f.text(434, y, "차례 (부분 그림마다 1부터)", size=12, anchor="start")
    f.line(640, y - 12, 640, y + 2, sw=2.4)
    f.text(650, y, "시점", size=12, anchor="start")
    f.h = y + 14
    f.save("r5a-sync-async")


# ---------------------------------------------------------------------------
# 도구별로 해 본 것과 해 보지 않은 것(1.2절)
# ---------------------------------------------------------------------------
def tool_scope():
    rows = [
        (("KVM · libvirt",), ["VM 7 · 망 2 · 풀 1 정의", "AppArmor 원인 추적"],
         ["여러 호스트", "실행 중 이전", "물리 하드웨어"]),
        (("Terraform · Ansible",), ["빈 상태 재생성 약 10분", "멱등성 · 드리프트 점검", "규칙 적재 누락 추적"],
         ["수십 대 규모", "여럿이 쓰는 구성"]),
        (("PostgreSQL · WAL-G",), ["전체 · 변경분 백업", "WAL 보관 · 시점 복구", "손실 · 복구 시간 측정",
                                   "복제(대기 서버)", "큰 데이터 복구(5GB)"],
         ["20GB 이상", "실제 원격지 복제"]),
        (("Patroni · etcd",), ["자동 전환 장애 실험", "동기 · 비동기 비교", "되붙기 실패 추적"],
         ["워치독(펜싱)", "여러 호스트"]),
        (("Ceph",), ["OSD 3 · S3 게이트웨이", "OSD 1개 정지 시험"],
         ["여러 노드", "블록 저장소", "실제 디스크 고장"]),
        (("VictoriaMetrics", "vmalert · Alertmanager"), ["규칙 17 · 억제 3", "장애로 알림 확인", "통지 수 축소"],
         ["사람 통지 경로", "며칠 이상 운영"]),
        (("OpenSearch · Grafana",), ["로그 4종 수집", "대시보드 2 코드 생성"], ["화면 검수"]),
        (("HAProxy",), ["비우기 · 복귀 절차", "실제 보안 패치 적용"], ["로드밸런서 이중화"]),
    ]
    dx0, dx1 = 178, 572
    nx0, nx1 = 590, 805
    ch, gap = 28, 6

    def place(items, xa, xb):
        out, x, line = [], xa, 0
        for s in items:
            w = tw(s, 12) + 16
            if x + w > xb and x > xa:
                x, line = xa, line + 1
            out.append((x, line, w, s))
            x += w + gap
        return out, line + 1

    f = Fig(W, 700)
    f.text(20, 24, "도구", size=13, anchor="start")
    f.text(dx0, 24, "해 본 것", size=13, anchor="start")
    f.text(nx0, 24, "해 보지 않은 것", size=13, anchor="start")
    y = 36
    f.line(20, y, W - 15, y, sw=1.0)
    y += 8
    for names, done, notyet in rows:
        dp, dl = place(done, dx0, dx1)
        npl, nl = place(notyet, nx0, nx1)
        lines = max(dl, nl, len(names))
        h = lines * (ch + gap) - gap
        for k, s in enumerate(names):
            f.text(20, y + h / 2 + 4.5 + (k - (len(names) - 1) / 2) * 18, s, size=13, anchor="start")
        for (x, ln, w, s), todo in [(p, False) for p in dp] + [(p, True) for p in npl]:
            yy = y + ln * (ch + gap)
            if todo:
                f.rect(x, yy, w, ch, rx=0, sw=1.6, stroke=ORANGE)
            else:
                f.rect(x, yy, w, ch, rx=0, sw=1.0)
            f.text(x + w / 2, yy + ch / 2 + 4.5, s, size=12)
        y += h + 10
        f.line(20, y - 5, W - 15, y - 5, sw=0.5, stroke=GREY)
    f.line((dx1 + nx0) / 2 + 3, 30, (dx1 + nx0) / 2 + 3, y - 5, sw=0.5, stroke=GREY)
    y += 18
    legend_x(f, 20, y, [("box", "직접 해 본 것"), ("orange", "해 보지 않은 것")])
    f.h = y + 14
    f.save("r5a-tool-scope")


# ---------------------------------------------------------------------------
# SSH 앞으로 전달(-L)과 거꾸로 전달(-R). 차례는 검은 원
# ---------------------------------------------------------------------------
def ssh_reverse():
    f = Fig(W, 560)

    def tube(xa, xb, y):
        f.line(xa, y - 11, xb, y - 11, sw=1.0)
        f.line(xa, y + 11, xb, y + 11, sw=1.0)

    y = 40
    zone(f, 20, y - 20, 250, 110, "호스트 (SSH를 건다)")
    node(f, 36, y + 20, 96, 44, "프로그램")
    node(f, 150, y + 20, 104, 44)
    two(f, 202, y + 42, "입구", "127.0.0.1:L")
    flow(f, [(132, y + 42), (150, y + 42)])
    zone(f, 400, y - 20, 160, 110, "SSH 서버")
    node(f, 430, y + 20, 100, 44, "출구")
    tube(254, 430, y + 42)
    flow(f, [(254, y + 42), (430, y + 42)])
    conn(f, [(280, y - 2), (396, y - 2)])
    f.label(330, y - 8, "SSH 접속", size=12)
    cyl(f, 640, y + 12, 140, 60, "목적지")
    flow(f, [(530, y + 42), (640, y + 42)])
    sub(f, W / 2, y + 124, "a", "ssh -L: 입구가 거는 쪽에, 데이터도 같은 방향 (비교용, 이 프로젝트는 쓰지 않음)")

    y = 230
    zone(f, 20, y - 20, 250, 130, "격리 VM (SSH를 받는다)")
    node(f, 36, y + 30, 96, 44)
    two(f, 84, y + 52, "프로그램", "WAL-G")
    node(f, 150, y + 30, 104, 44)
    two(f, 202, y + 52, "입구", "127.0.0.1:18080")
    flow(f, [(132, y + 52), (150, y + 52)])
    node(f, 400, y + 22, 160, 60)
    two(f, 480, y + 52, "호스트", "ssh -R 18080:…")
    tube(254, 400, y + 52)
    flow(f, [(254, y + 52), (400, y + 52)])
    seq(f, 262, y + 86, 2)
    f.text(276, y + 90, "그 연결을 거꾸로 탐", size=12, anchor="start")
    conn(f, [(400, y + 8), (273, y + 8)])
    seq(f, 300, y - 8, 1)
    f.text(314, y - 4, "SSH 접속", size=12, anchor="start")
    cyl(f, 640, y + 20, 150, 64)
    two(f, 715, y + 56, "S3 창구", "ti-backup-1 :8080")
    flow(f, [(560, y + 52), (640, y + 52)])
    seq(f, 600, y + 38, 3)
    sub(f, W / 2, y + 140, "b", "ssh -R: 입구가 받는 쪽에, 요청은 거꾸로 (이 프로젝트)")
    y += 172
    legend_x(f, 20, y, [("solid", "요청 · 데이터"), ("conn", "연결을 거는 쪽")])
    f.line(330, y - 15, 354, y - 15, sw=1.0)
    f.line(330, y + 3, 354, y + 3, sw=1.0)
    f.text(362, y, "SSH 연결 (관)", size=12, anchor="start")
    seq(f, 500, y - 4, 1)
    f.text(514, y, "차례 ((b)에서 1부터)", size=12, anchor="start")
    f.h = y + 14
    f.save("r5a-ssh-reverse")


# ---------------------------------------------------------------------------
# 하는 일과 제품 이름: (c) DB 두 대를 더함
# ---------------------------------------------------------------------------
def role_names():
    f = Fig(W, 900)
    bw, bh, gap = 128, 54, 34
    xs = [20 + i * (bw + gap) for i in range(5)]
    y = 40
    zone(f, 10, 12, 800, 206, "관측 (ti-obs-1과 모든 VM)")
    role(f, xs[0], y, bw, bh, "수집기", "node exporter")
    role(f, xs[1], y - 4, bw, bh + 8, "지표 저장소", "VictoriaMetrics", kind="cyl")
    role(f, xs[2], y, bw, bh, "규칙 평가", "vmalert")
    role(f, xs[3], y, bw, bh, "알림 관리", "Alertmanager")
    role(f, xs[4], y, bw, bh, "통지 기록", "파일", kind="doc")
    flow(f, [(xs[0] + bw, y + 36), (xs[1], y + 36)])
    conn(f, [(xs[1], y + 14), (xs[0] + bw, y + 14)])
    flow(f, [(xs[1] + bw, y + 36), (xs[2], y + 36)])
    conn(f, [(xs[2], y + 14), (xs[1] + bw, y + 14)])
    flow(f, [(xs[2] + bw, y + bh / 2), (xs[3], y + bh / 2)])
    flow(f, [(xs[3] + bw, y + bh / 2), (xs[4], y + bh / 2)])
    y2 = y + 110
    role(f, xs[0], y2, bw, bh, "로그 수집기", "Fluent Bit")
    role(f, xs[1], y2 - 4, bw, bh + 8, "로그 저장소", "OpenSearch", kind="cyl")
    role(f, xs[2], y2, bw, bh, "화면", "Grafana")
    flow(f, [(xs[0] + bw, y2 + bh / 2), (xs[1], y2 + bh / 2)])
    flow(f, [(xs[1] + bw, y2 + 36), (xs[2], y2 + 36)])
    conn(f, [(xs[2], y2 + 14), (xs[1] + bw, y2 + 14)])
    flow(f, [(xs[1] + bw / 2 + 30, y + bh + 4), (xs[1] + bw / 2 + 30, y + 82), (xs[2] + 40, y + 82),
             (xs[2] + 40, y2)])
    sub(f, W / 2, 244, "a", "관측: 지표 · 로그 · 알림")

    y = 282
    zone(f, 10, y - 18, 800, 180, "백업 (주 서버, 모든 VM → ti-backup-1)")
    role(f, xs[0], y + 14, bw, bh, "DB 백업 도구", "WAL-G")
    role(f, xs[0], y + 90, bw, bh, "파일 백업 도구", "Restic")
    role(f, xs[2], y + 50, bw, bh, "S3 창구", "Ceph RGW")
    flow(f, [(xs[0] + bw, y + 41), (xs[2], y + 70)])
    flow(f, [(xs[0] + bw, y + 117), (xs[2], y + 90)])
    for k in range(3):
        cx = xs[3] + k * 92
        cyl(f, cx, y + 40, 82, 70)
        two(f, cx + 41, y + 80, "저장 디스크", "OSD")
        flow(f, [(xs[2] + bw, y + 77), (cx, y + 77)] if k == 0 else
             [(xs[2] + bw + 10, y + 77), (xs[2] + bw + 10, y + 30), (cx + 41, y + 30), (cx + 41, y + 40)])
    sub(f, W / 2, y + 190, "b", "백업: 암호화해 보내고 세 벌로 둔다")

    # (c) DB 두 대: 요청 경로와 주 서버 정하기
    y = 520
    px, pw = xs[2] + 60, 150          # 주 서버와 그 Patroni
    sx, sw_ = 646, 150                # 대기 서버와 그 Patroni
    py = y + 120
    ey = py + 96
    zone(f, 10, y - 18, 800, ey + 74 - (y - 18), "DB 두 대 (ti-db-1 · ti-db-2, 12/4부터)")
    role(f, xs[0], y + 20, bw, bh, "앱", "Flask")
    role(f, xs[1], y + 20, bw, bh, "로드밸런서", "HAProxy :5432")
    node(f, px, y + 16, pw, bh + 8, sw=2.6)
    two(f, px + pw / 2, y + 16 + (bh + 8) / 2, "주 서버", "PostgreSQL")
    node(f, sx, y + 16, sw_, bh + 8, sw=2.6)
    two(f, sx + sw_ / 2, y + 16 + (bh + 8) / 2, "대기 서버", "PostgreSQL")
    flow(f, [(xs[0] + bw, y + 47), (xs[1], y + 47)], "주문")
    flow(f, [(xs[1] + bw, y + 47), (px, y + 47)], "주 서버로", at=((xs[1] + bw + px) / 2, y + 40))
    flow(f, [(px + pw, y + 47), (sx, y + 47)], "복제 (WAL)", at=((px + pw + sx) / 2, y + 40))
    role(f, px, py, pw, bh, "주 서버 정하기", "Patroni")
    role(f, sx, py, sw_, bh, "주 서버 정하기", "Patroni")
    gline(f, px + pw / 2, y + 78, px + pw / 2, py)
    gline(f, sx + sw_ / 2, y + 78, sx + sw_ / 2, py)
    # 로드밸런서가 Patroni에 연결을 걸어 /primary 결과를 받는다
    lx = xs[1] + bw / 2
    conn(f, [(lx - 14, y + 74), (lx - 14, py + 16), (px, py + 16)])
    flow(f, [(px, py + 38), (lx + 14, py + 38), (lx + 14, y + 74)])
    f.label((lx + 14 + px) / 2, py + 4, "/primary 결과", size=12)
    # 임대 장부: etcd 3대(관리인 3명)
    ex = [px + 16, px + 136, px + 256]
    for x in ex:
        cyl(f, x, ey, 100, 52)
        two(f, x + 50, ey + 30, "임대 장부", "etcd")
    flow(f, [(px + pw / 2, py + bh), (px + pw / 2, ey + 4)], "열쇠 연장", at=(px + pw / 2 - 44, py + bh + 22))
    conn(f, [(ex[2] + 50, py + bh), (ex[2] + 50, ey + 2)])
    flow(f, [(ex[2] + 86, ey + 4), (ex[2] + 86, py + bh)], "열쇠 상태", at=(ex[2] + 8, py + bh + 22))
    f.text(xs[0] + 10, ey + 22, "관리인 3명, 2명이", size=12, anchor="start", fill=GREY)
    f.text(xs[0] + 10, ey + 40, "같다고 해야 바뀜 (과반수)", size=12, anchor="start", fill=GREY)
    sub(f, W / 2, ey + 92, "c", "DB 두 대: 열쇠(임대)를 가진 쪽이 주 서버")
    y = ey + 122
    legend_x(f, 20, y, [("solid", "데이터가 가는 쪽"), ("conn", "연결을 거는 쪽 (데이터와 반대일 때)"),
                        ("boldbox", "다시 만들 수 없는 데이터")])
    f.text(612, y, "윗줄 하는 일 · 아랫줄 제품", size=12, anchor="start", fill=GREY)
    f.h = y + 14
    f.save("r5a-role-names")


# ---------------------------------------------------------------------------
# 영역별 도구 지도: VM 7대, 요청 경로에 HAProxy :5432와 주 서버, Patroni · etcd
# ---------------------------------------------------------------------------
def tool_map():
    f = Fig(W, 720)
    BW, BH = 124, 44

    def lane(y, h, title):
        zone(f, 10, y, 800, h, title)

    def chain(y, specs, x0=40, gap=33, bw=BW):
        x, prev, xs = x0, None, []
        for kind, lines, dashed, bold in specs:
            if kind == "node":
                node(f, x, y, bw, BH, *lines, dashed=dashed, sw=2.6 if bold else 1.0)
            elif kind == "cyl":
                cyl(f, x, y - 4, bw, BH + 8, *lines, sw=2.6 if bold else 1.0)
            elif kind == "actor":
                actor(f, x, y, bw, BH, *lines)
            if prev is not None:
                flow(f, [(prev, y + BH / 2), (x, y + BH / 2)])
            xs.append(x)
            prev = x + bw
            x += bw + gap
        return xs

    lane(10, 86, "① 만들기")
    chain(36, [("node", ["make up"], False, False), ("node", ["Terraform"], False, False),
               ("node", ["cloud-init"], False, False), ("node", ["Ansible"], False, False),
               ("node", ["VM 7대"], False, False)])
    # ② 요청: 두 줄(요청 경로, 주 서버 정하기)
    lane(106, 196, "② 요청")
    rb = 110
    xs = chain(132, [("actor", ["사용자"], False, False), ("node", ["HAProxy :80"], False, False),
                     ("node", ["Nginx"], False, False), ("node", ["Flask · Gunicorn"], False, False),
                     ("node", ["HAProxy :5432"], False, False), ("cyl", ["PostgreSQL 16", "주 서버"], False, True)],
               x0=30, gap=20, bw=rb)
    py = 236
    cyl(f, xs[5], py - 4, rb, BH + 8, "PostgreSQL 16", "대기 서버", sw=2.6)
    flow(f, [(xs[5] + rb / 2, 132 + BH + 4), (xs[5] + rb / 2, py - 4)], "복제", at=(xs[5] + rb / 2 + 22, 210))
    node(f, xs[3], py, rb + 20, BH, "Patroni × 2")
    cyl(f, xs[2] - 16, py - 4, rb, BH + 8, "etcd × 3")
    # Patroni ↔ etcd: 열쇠(임대)
    flow(f, [(xs[3], py + BH / 2), (xs[2] - 16 + rb, py + BH / 2)], "임대", at=(xs[3] - 13, py + BH / 2 - 7))
    # HAProxy :5432가 Patroni에 연결을 걸어 /primary 결과를 받는다
    conn(f, [(xs[4] + 30, 132 + BH), (xs[4] + 30, py + 14), (xs[3] + rb + 20, py + 14)])
    flow(f, [(xs[3] + rb + 20, py + 32), (xs[4] + 56, py + 32), (xs[4] + 56, 132 + BH)])
    f.label(xs[4] + 84, py + 2, "/primary", size=12)
    lane(312, 86, "③ 백업")
    chain(338, [("cyl", ["주 서버 · /etc"], False, False), ("node", ["WAL-G · Restic"], False, False),
                ("node", ["Ceph RGW", "(S3)"], False, False), ("cyl", ["OSD × 3"], False, False),
                ("node", ["격리 VM 복원"], True, False)])
    lane(408, 146, "④ 관측")
    y1, y2 = 434, 500
    node(f, 40, y1, BW, BH, "node exporter")
    node(f, 40, y2, BW, BH, "Fluent Bit")
    cyl(f, 197, y1 - 4, BW + 16, BH + 8, "VictoriaMetrics")
    cyl(f, 197, y2 - 4, BW + 16, BH + 8, "OpenSearch")
    node(f, 370, y1, 100, BH, "vmalert")
    node(f, 500, y1, 120, BH, "Alertmanager")
    doc(f, 650, y1, 140, BH, "통지 파일")
    node(f, 370, y2, 100, BH, "Grafana")
    flow(f, [(164, y1 + BH / 2), (197, y1 + BH / 2)])
    flow(f, [(164, y2 + BH / 2), (197, y2 + BH / 2)])
    flow(f, [(337, y1 + BH / 2), (370, y1 + BH / 2)])
    flow(f, [(470, y1 + BH / 2), (500, y1 + BH / 2)])
    flow(f, [(620, y1 + BH / 2), (650, y1 + BH / 2)])
    flow(f, [(337, y2 + BH / 2), (370, y2 + BH / 2)])
    flow(f, [(337, y1 + 36), (352, y1 + 36), (352, y2 + 10), (370, y2 + 10)])
    lane(564, 86, "⑤ 보안 · 운영 (흐름 없음)")
    for i, s in enumerate(["auditd", "ufw", "Lynis", "AppArmor", "systemd 타이머"]):
        node(f, 40 + i * 157, 590, BW, BH, s)
    legend_x(f, 20, 676, [("solid", "일을 넘김 · 데이터가 가는 쪽"), ("conn", "연결을 거는 쪽"),
                          ("dashbox", "검증 때만 있음"), ("boldbox", "다시 만들 수 없는 데이터")])
    f.h = 690
    f.save("r5a-tool-map")


# ---------------------------------------------------------------------------
# 실험 환경: VM 7대, 차례는 검은 원
# ---------------------------------------------------------------------------
def environment():
    f = Fig(W, 720)
    actor(f, 300, 8, 140, 40, "인터넷")
    zone(f, 10, 70, 800, 540, "호스트 Ubuntu 24.04 · i5-8500 6코어 · RAM 31GB")
    zone(f, 30, 100, 500, 280, "서비스망 ti-svc 192.168.80.0/24 · 운영")
    vw, vh = 215, 48
    ax, bx = 48, 296
    ys = [124, 184, 244, 304]
    left = [("ti-lb-1 HAProxy", ".80.51 · 1 vCPU · 1GB"),
            ("ti-web-1 Nginx · 앱", ".80.11 · 1 vCPU · 1.5GB"),
            ("ti-web-2 Nginx · 앱", ".80.12 · 1 vCPU · 1.5GB"),
            ("ti-obs-1 관측 · etcd", ".80.41 · 2 vCPU · 8GB")]
    right = [("ti-db-1 DB · Patroni · etcd", ".80.21 · 2 vCPU · 4GB"),
             ("ti-db-2 DB · Patroni · etcd", ".80.22 · 2 vCPU · 4GB"),
             None,
             ("ti-backup-1 Ceph · S3", ".80.31 · 2 vCPU · 6GB")]
    for y, l in zip(ys, left):
        node(f, ax, y, vw, vh, *l)
    for y, r in zip(ys, right):
        if r:
            node(f, bx, y, vw, vh, *r, sw=2.6 if r[0].startswith("ti-db") else 1.0)
    f.text(bx + vw / 2, ys[2] + 22, "두 DB는 서로의 사본", size=12, fill=GREY)
    f.text(bx + vw / 2, ys[2] + 40, "주 · 대기 역할은 전환 때 바뀜", size=12, fill=GREY)

    zone(f, 560, 100, 230, 280, "격리망 ti-restore 192.168.81.0/24")
    f.text(568, 136, "운영과 떨어진 연습실", size=12, anchor="start", fill=GREY)
    node(f, 572, 210, 206, vh, "ti-restore-* 복원 DB", ".81.10 · 2 vCPU · 4GB", dashed=True)

    flow(f, [(370, 100), (370, 48)], "NAT 나감", at=(408, 80))
    blocked(f, [(330, 48), (330, 96)])
    blocked(f, [(675, 100), (675, 28), (446, 28)])
    blocked(f, [(572, 234), (545, 234), (545, 156), (515, 156)])

    hx, hy, hw, hh = 270, 420, 280, 84
    node(f, hx, hy, hw, hh)
    two(f, hx + hw / 2, hy + 34, "호스트 (SSH를 건다)", "ssh -R 18080:.80.31:8080")
    f.text(hx + hw / 2, hy + 66, "키 원본 ansible/.secrets/", size=12, fill=GREY)
    # 1 호스트가 복원 VM에 SSH 연결을 건다
    conn(f, [(hx + hw, hy + 74), (760, hy + 74), (760, 258)])
    seq(f, 760, 290, 1)
    f.label(760, 316, "SSH", size=12)
    # 2 복원 VM의 요청이 그 연결을 거꾸로 타고 호스트로
    flow(f, [(610, 258), (610, hy + 14), (hx + hw, hy + 14)])
    seq(f, 610, 290, 2)
    f.label(610, 316, "요청", size=12)
    # 3 호스트가 ti-backup-1 :8080 한 곳으로 넘긴다
    flow(f, [(350, hy), (350, 352)])
    seq(f, 336, 400, 3)
    f.text(322 - tw("통로: :8080 한 곳", 12), 404, "통로: :8080 한 곳", size=12, anchor="start")
    # 4 백업이 같은 길을 거꾸로 내려온다
    flow(f, [(470, 352), (470, hy)])
    seq(f, 456, 368, 4)
    f.label(470, 392, "백업이 내려옴", size=12)
    flow(f, [(hx + hw, hy + 44), (690, hy + 44), (690, 258)])
    seq(f, 690, 340, 4)
    blocked(f, [(590, 380), (590, 404), (557, 404)])
    f.text(hx + hw / 2, hy + 112, "권한: restore 계정 읽기 전용 (쓰기 · 지우기 ✕)", size=12)
    f.rect(556, 530, 244, 66, rx=0, sw=1.6, stroke=ORANGE)
    f.text(566, 550, "VM → 호스트 입력: 막힘 (SSH 포함)", size=12, anchor="start")
    f.text(566, 569, "예외: DNS · DHCP · ping · Samba", size=12, anchor="start")
    f.text(566, 588, "12/3 조회 · 접속 시도는 안 함", size=12, anchor="start", fill=GREY)

    y = 640
    legend_x(f, 20, y, [("solid", "요청 · 데이터"), ("conn", "연결을 거는 쪽"), ("blocked", "막힘"),
                        ("dashbox", "검증 때만 있음"), ("boldbox", "다시 만들 수 없는 DB")])
    y += 26
    seq(f, 30, y - 4, 1)
    f.text(44, y, "차례", size=12, anchor="start")
    legend_x(f, 100, y, [("orange", "한계 (예외 포트)")])
    f.h = y + 14
    f.save("r5a-environment")


FIGS = {
    "r3a-arrow-legend": arrow_legend,
    "r5a-concept-map": concept_map,
    "r5a-sync-async": sync_async,
    "r5a-tool-scope": tool_scope,
    "r5a-ssh-reverse": ssh_reverse,
    "r5a-role-names": role_names,
    "r5a-tool-map": tool_map,
    "r5a-environment": environment,
}
