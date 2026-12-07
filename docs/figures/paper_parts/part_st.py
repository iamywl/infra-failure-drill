"""프로젝트 이야기(docs/story/README.md)의 그림. 접두어 st-.

같은 약속을 따른다: 흰 바탕, 이름표만, 청록 = 택한 것·해결, 주황 테두리 = 택하지 않은 것·남은 것,
회색 채움 = 원인이 추정으로 남은 것. 설명은 캡션이 맡는다.

그림 이름과 근거
- st-story-arc     배경 → 문제의식 → 원칙 → 12/1~12/4의 네 묶음 → 결론. 날짜와 기록 번호는
                   docs/stages/README.md, docs/troubleshooting/, 보고서 5.10~5.13절
- st-tech-choice   요구 → 택한 것 → 택하지 않은 것. 단계 문서 01~07의 "결정과 근거" 표,
                   보고서 표 27(저장소 후보), docs/decisions/09-replication.md 결정 1
- st-trouble-all   트러블슈팅 001~018 전부. 묶음은 기록의 날짜·단계, 아랫줄은 각 기록의 "해결" 절
"""
from gen_figures import Fig
from paper_parts.style import GREY, FILL
from paper_parts.part_v import two, tw
from paper_parts.part_x import TEAL, ORANGE, legend_x, gline, cbox

W = 820


def _arrow(f, pts):
    f._path(pts, False, 1.0, "#000000", arrow=True)


def _box(f, x, y, w, h, top, bottom=None, shade=False, sw=1.0):
    f.rect(x, y, w, h, rx=0, sw=sw, fill=FILL if shade else "#ffffff")
    if bottom:
        two(f, x + w / 2, y + h / 2, top, bottom)
    else:
        f.text(x + w / 2, y + h / 2 + 4.5, top, size=13)


# ===========================================================================
# st-story-arc: 이야기 한 장
# ===========================================================================
def story_arc():
    f = Fig(W, 500)
    # 1행: 배경 → 문제의식 → 원칙
    y1, h1 = 30, 62
    xs = [(20, 230), (295, 230), (570, 230)]
    rows1 = [("배경", "공고의 세 가지 일"), ("문제의식", "있다 ≠ 된다"), ("원칙", "코드 · 고장 · 실측")]
    for (x, w), (a, b) in zip(xs, rows1):
        _box(f, x, y1, w, h1, a, b)
    for i in range(2):
        _arrow(f, [(xs[i][0] + xs[i][1], y1 + h1 / 2), (xs[i + 1][0], y1 + h1 / 2)])
    # 원칙 → 2행 첫 상자로 꺾어 내려간다
    _arrow(f, [(685, y1 + h1), (685, 118), (110, 118), (110, 150)])

    # 2행: 네 묶음(날짜)
    y2, h2 = 150, 70
    cols = [(20, 180), (220, 180), (420, 180), (620, 180)]
    rows2 = [("일곱 영역", "12/1~2"), ("교차 검토", "12/2"),
             ("복구 절차 고장", "12/3 · h~k"), ("복제 · 자동 전환", "12/4 · 9단계")]
    for (x, w), (a, b) in zip(cols, rows2):
        _box(f, x, y2, w, h2, a, b)
    for i in range(3):
        _arrow(f, [(cols[i][0] + cols[i][1], y2 + h2 / 2), (cols[i + 1][0], y2 + h2 / 2)])

    # 3행: 묶음마다 드러난 것(주황) → 고친 것(청록)
    found = [("문제 8건", "001~008"), ("결함 13건", "AI 검토 세션 4개"),
             ("문제 4건", "010~013"), ("문제 5건", "014~018")]
    fixed = [("RPO 2.3~8.9초", "통지 12 → 6건"), ("고친 뒤", "다시 고장 내 확인"),
             ("반쪽 승격 0회", "옛 키 목록"), ("동기 복제", "손실 83 → 0건")]
    y3, y4, h3 = 250, 330, 56
    for (x, w), fd, fx in zip(cols, found, fixed):
        cbox(f, x + 10, y3, w - 20, h3, ORANGE, *fd)
        cbox(f, x + 10, y4, w - 20, h3, TEAL, *fx)
        _arrow(f, [(x + w / 2, y2 + h2), (x + w / 2, y3)])
        _arrow(f, [(x + w / 2, y3 + h3), (x + w / 2, y4)])

    # 결론
    yc = 410
    gline(f, 20, yc - 12, 800, yc - 12)
    _box(f, 230, yc, 360, 44, "결론", "성질마다 그것을 깨는 실험", sw=1.6)
    legend_x(f, 20, yc + 74, [("orange", "드러난 것"), ("teal", "고친 것 · 측정")])
    f.save("st-story-arc")


# ===========================================================================
# st-tech-choice: 요구 → 택한 것 → 택하지 않은 것
# ===========================================================================
def tech_choice():
    rows = [
        (("오픈소스 가상화", "호스트 1대 · 6코어 31GB"), ("KVM + libvirt", "VM 7대"),
         ("Proxmox", "중첩 가상화")),
        (("지우고 다시 만들기", "make up 한 줄"), ("Terraform · Ansible", "+ cloud-init"),
         ("손으로 만든 VM", "손으로 쓴 인벤토리")),
        (("다시 못 만드는 것", "= DB 데이터"), ("PostgreSQL + WAL-G", "시점 복구(PITR)"),
         ("VM 이미지", "전체 백업")),
        (("S3 백업 저장소", "OSD 3개 · 3중 복제"), ("Ceph RGW", "MicroCeph"),
         ("MinIO", "Garage · SeaweedFS")),
        (("복원 검증의 격리", "운영에 닿지 않게"), ("새 격리 VM", "ti-restore 망"),
         ("운영 DB 서버에", "임시 복원")),
        (("지표 · 로그 · 알림", "VM 5~7대"), ("VictoriaMetrics", "OpenSearch · Grafana"),
         ("Prometheus", "+ vmagent 분리")),
        (("하드닝 기준", "설명할 수 있는 항목"), ("CIS에서 고른 항목", "Lynis로 전후 비교"),
         ("CIS 전체", "자동 적용 역할")),
        (("실행 중 서버 비우기", "웹 2대"), ("HAProxy", "drain"),
         ("Nginx · keepalived", "만으로")),
        (("주 서버 자동 전환", "12/4"), ("Patroni + etcd 3대", "임대(lease)"),
         ("repmgr", "수동 승격")),
    ]
    cols = [(20, 220), (300, 220), (580, 220)]
    heads = ["요구", "택한 것", "택하지 않은 것"]
    top, rh, gap = 46, 46, 10
    f = Fig(W, top + len(rows) * (rh + gap) + 40)
    for (x, w), h in zip(cols, heads):
        f.text(x + w / 2, 26, h, size=13)
    gline(f, 20, 34, 800, 34)
    for k, (need, take, other) in enumerate(rows):
        y = top + k * (rh + gap)
        _box(f, cols[0][0], y, cols[0][1], rh, *need)
        cbox(f, cols[1][0], y, cols[1][1], rh, TEAL, *take)
        cbox(f, cols[2][0], y, cols[2][1], rh, ORANGE, *other)
        _arrow(f, [(cols[0][0] + cols[0][1], y + rh / 2), (cols[1][0], y + rh / 2)])
        f.text((cols[1][0] + cols[1][1] + cols[2][0]) / 2, y + rh / 2 + 4.5, "대신", size=12, fill=GREY)
    y = top + len(rows) * (rh + gap) + 18
    legend_x(f, 20, y, [("box", "요구"), ("teal", "택한 것"), ("orange", "택하지 않은 것")])
    f.save("st-tech-choice")


# ===========================================================================
# st-trouble-all: 트러블슈팅 18건 전부
# ===========================================================================
def trouble_all():
    groups = [
        ("12/1  일곱 영역", [
            ("001 AppArmor 경로", "풀 경로만 허용", False),
            ("002 MinIO 중단", "Ceph RGW로 교체", False),
            ("003 이미지 빌드 망", "장치 · 주소 직접 지정", True),
            ("004 복구 시각 형식", "형식 변환", False),
            ("005 재시작 뒤 WAL", "시작 때 체크포인트", True),
            ("006 멈춘 백업", "제한 시간 · 끝난 시각", False),
            ("007 감사 규칙 미적재", "커널 상태 조회", False),
            ("008 저장소 장애", "국내 미러", False),
        ]),
        ("12/2  정리", [
            ("009 디렉터리 이름", "쓰는 것 확인 뒤 이동", False),
        ]),
        ("12/3  복구 절차 고장(h~k)", [
            ("010 HAProxy 시작 제한", "reset-failed", False),
            ("011 정상화 시각", "0.2초 상시 점검", False),
            ("012 없음 ≠ 못 닿음", "WAL 받기 래퍼", False),
            ("013 옛 키 이력 파일", "옛 키 목록", False),
        ]),
        ("12/4  복제 · 자동 전환", [
            ("014 볼륨 교체 계획", "더하고 옮기고 빼기", False),
            ("015 Ceph PG 초과", "bulk 끄기", False),
            ("016 Patroni 넘겨받기", "다섯 가지 고침", False),
            ("017 VM 정의 사라짐", "xsltproc · discard", False),
            ("018 옛 주 서버 되붙기", "대기 서버도 저장소 WAL", False),
        ]),
    ]
    bw, bh, gx, gy, per = 182, 50, 12, 12, 4
    y = 20
    layout = []
    for title, items in groups:
        nrow = (len(items) + per - 1) // per
        zh = 30 + nrow * (bh + gy) + 4
        layout.append((title, items, y, zh))
        y += zh + 14
    f = Fig(W, y + 30)
    for title, items, zy, zh in layout:
        f.rect(10, zy, 800, zh, rx=0, sw=0.8, stroke=GREY)
        f.text(18, zy + 18, title, size=12, anchor="start", fill=GREY)
        for i, (name, fix, guess) in enumerate(items):
            r, c = divmod(i, per)
            x = 10 + (800 - per * bw - (per - 1) * gx) / 2 + c * (bw + gx)
            by = zy + 28 + r * (bh + gy)
            f.rect(x, by, bw, bh, rx=0, sw=1.0, fill=FILL if guess else "#ffffff")
            f.text(x + bw / 2, by + 20, name, size=12)
            f.text(x + bw / 2, by + 38, fix, size=12, fill=TEAL)
    legend_x(f, 12, y + 14, [("box", "위: 기록 번호 · 문제, 아래(청록): 조치"),
                             ("shade", "원인은 추정으로 남음")])
    f.save("st-trouble-all")


FIGS = {
    "st-story-arc": story_arc,
    "st-tech-choice": tech_choice,
    "st-trouble-all": trouble_all,
}
