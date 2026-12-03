"""논문용 그림: 1장 서론과 2장 배경 지식(측정값 요약, 공고 대응, 도구 범위, 도구 지도, 실험 환경).

측정값 요약(bg-results)의 값은 paper.md 5장과 부록 C에 적힌 값을 옮긴 것이다(5.4·5.5·5.6·5.7·5.9·5.11절).
결과 파일을 다시 읽지 않으므로, 측정값이 바뀌면 이 파일도 함께 고친다.
"""
import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, cyl, actor, doc, zone, flow, blocked, legend, sub

W = 820


def tw(s, size=12):
    return gf.text_width(s, size)


def _axis(f, x0, x1, y, vmax, step, title, fmt=str):
    """가로축. 0부터 vmax까지 step마다 눈금과 숫자, 아래 가운데에 축 이름."""
    f.line(x0, y, x1, y, sw=1.0)
    v = 0
    while v <= vmax + 1e-9:
        x = x0 + v * (x1 - x0) / vmax
        f.line(x, y, x, y + 5, sw=1.0)
        f.text(x, y + 19, fmt(v), size=12)
        v += step
    f.text((x0 + x1) / 2, y + 38, title, size=13)


# ---------------------------------------------------------------------------
# 여섯 질문의 측정값 요약
# ---------------------------------------------------------------------------
def bg_results():
    f = Fig(W, 640)
    LX = 20

    # (a) 시간: 범위 막대와 중앙값 눈금
    rows = [
        ("복원 시작 → 쓰기 가능 (11회)", 7.8, None, 12.9),
        ("측정 RPO, WAL 60초 (4회)", 2.7, 32.5, 52.0),
        ("측정 RPO, WAL 10초 (6회)", 2.3, 4.8, 8.9),
        ("측정 RTO, WAL 60초 (4회)", 11.5, 12.3, 12.7),
        ("측정 RTO, WAL 10초 (6회)", 12.2, 12.9, 13.6),
    ]
    x0, x1, top, rh = 260, 790, 16, 26
    sx = lambda v: x0 + v * (x1 - x0) / 60
    for i, (name, lo, med, hi) in enumerate(rows):
        cy = top + i * rh + rh / 2
        f.text(LX, cy + 4.5, name, size=13, anchor="start")
        f.rect(sx(lo), cy - 6, sx(hi) - sx(lo), 12, rx=0, sw=1.0, fill=FILL)
        if med is not None:
            f.line(sx(med), cy - 9, sx(med), cy + 9, sw=2.0)
        f.text(sx(hi) + 6, cy + 4, f"{lo}–{hi}", size=12, anchor="start")
    ay = top + len(rows) * rh + 4
    f.line(x0, top, x0, ay, sw=1.0)
    _axis(f, x0, x1, ay, 60, 10, "초")
    sub(f, W / 2, ay + 64, "a", "시간 (최소–최대, 굵은 눈금은 중앙값)")

    # (b) 비율: 확인한 것 가운데 된 것
    rows = [("복구 검증 통과", 11, 11), ("기대한 알림 도착", 8, 8), ("드리프트 탐지", 5, 6)]
    top2 = ay + 92
    x0, x1 = 260, 690
    for i, (name, n, tot) in enumerate(rows):
        cy = top2 + i * rh + rh / 2
        f.text(LX, cy + 4.5, name, size=13, anchor="start")
        f.rect(x0, cy - 6, (x1 - x0), 12, rx=0, sw=1.0)
        f.rect(x0, cy - 6, (x1 - x0) * n / tot, 12, rx=0, sw=1.0, fill=FILL)
        f.text(x1 + 8, cy + 4, f"{n} / {tot}", size=12, anchor="start")
    ay2 = top2 + len(rows) * rh + 4
    f.line(x0, top2, x0, ay2, sw=1.0)
    _axis(f, x0, x1, ay2, 100, 25, "%")
    sub(f, W / 2, ay2 + 64, "b", "확인한 것 가운데 된 것")

    # (c) 발생 통지 수, (d) 패치 중 실패한 요청의 비율
    top3 = ay2 + 92
    rows = [("고치기 전", 12), ("고친 뒤", 6)]
    x0, x1 = 110, 370
    for i, (name, n) in enumerate(rows):
        cy = top3 + i * rh + rh / 2
        f.text(LX, cy + 4.5, name, size=13, anchor="start")
        f.rect(x0, cy - 6, n * (x1 - x0) / 12, 12, rx=0, sw=1.0, fill=FILL)
        f.text(x0 + n * (x1 - x0) / 12 + 6, cy + 4, str(n), size=12, anchor="start")
    ay3 = top3 + 2 * rh + 4
    f.line(x0, top3, x0, ay3, sw=1.0)
    _axis(f, x0, x1, ay3, 12, 3, "발생 통지 (건)")
    sub(f, (LX + x1) / 2, ay3 + 64, "c", "같은 장애 5종의 통지")

    rows = [("미리 비움 · 실제 패치", 0, 2409), ("그냥 재부팅 · 재현", 58, 945)]
    x0, x1 = 572, 770
    for i, (name, n, tot) in enumerate(rows):
        cy = top3 + i * rh + rh / 2
        pct = 100 * n / tot
        f.text(410, cy + 4.5, name, size=13, anchor="start")
        if n:
            f.rect(x0, cy - 6, pct * (x1 - x0) / 8, 12, rx=0, sw=1.0, fill=FILL)
        f.text(x0 + pct * (x1 - x0) / 8 + 6, cy + 4, f"{n} / {tot:,}", size=12, anchor="start")
    f.line(x0, top3, x0, ay3, sw=1.0)
    _axis(f, x0, x1, ay3, 8, 2, "실패한 요청 (%)")
    sub(f, (410 + x1) / 2, ay3 + 64, "d", "패치 중 실패한 요청")
    f.h = ay3 + 80
    f.save("bg-results")


# ---------------------------------------------------------------------------
# 공고의 업무와 이 프로젝트의 근거(1.1절)
# ---------------------------------------------------------------------------
def bg_job_mapping():
    cols = [("4.3", "구성"), ("4.4", "백업"), ("4.5", "복구"), ("4.6", "관측"), ("4.7", "알림"),
            ("4.8", "하드닝"), ("4.9", "패치"), ("문제", "기록"), ("실험", "기록")]
    groups = [
        ("업무 1. 안정 운영과 데이터 보호", [
            ("점검 · 패치 · 보안 설정", {0, 5, 6}),
            ("백업 · 복구 검증 · 원인 분석", {1, 2, 7}),
            ("이상 징후 · 재발 방지", {3, 7}),
            ("감사 · 운영 기록", {3, 5, 8}),
        ]),
        ("업무 2. 반복 운영의 개선", [
            ("반복 작업 자동화", {0, 2, 3, 5, 6}),
            ("절차 표준화 · 문서", {1, 3, 8}),
            ("알림 개선", {4}),
        ]),
        ("업무 3. 인프라 전환 참여", [
            ("오픈소스 환경의 절차 검증", {0, 1, 2, 3, 4, 5, 6}),
            ("새 도구 검토 · 반영", {1, 7}),
        ]),
    ]
    missing = ["물리 하드웨어", "금융권 보안 · 감사", "변경 승인 절차", "전환 작업 자체",
               "재해 복구 훈련", "며칠 이상 운영", "여럿의 협업"]
    cx0, cw = 330, 52
    rh, gh = 26, 24
    f = Fig(W, 600)
    for j, (a, b) in enumerate(cols):
        cx = cx0 + j * cw + cw / 2
        f.text(cx, 22, a, size=12)
        f.text(cx, 40, b, size=12)
    y = 56
    f.line(20, y - 4, cx0 + len(cols) * cw, y - 4, sw=1.0)
    for title, items in groups:
        f.text(20, y + 16, title, size=12, anchor="start", fill=GREY)
        y += gh
        for name, marks in items:
            cy = y + rh / 2
            f.text(34, cy + 4.5, name, size=13, anchor="start")
            for j in range(len(cols)):
                cx = cx0 + j * cw + cw / 2
                if j in marks:
                    f.dot(cx, cy, r=6, sw=1.0, fill=INK)
                else:
                    f.dot(cx, cy, r=2, sw=0.6, fill=GREY)
            y += rh
        y += 4
    f.line(20, y, cx0 + len(cols) * cw, y, sw=1.0)
    for j in range(len(cols) + 1):
        f.line(cx0 + j * cw, 8, cx0 + j * cw, y, sw=0.5, stroke=GREY)

    # 다루지 않은 것
    y += 22
    f.text(20, y + 4, "다루지 않은 것", size=12, anchor="start", fill=GREY)
    y += 16
    x = 20
    for s in missing:
        w = tw(s, 13) + 22
        if x + w > W - 20:
            x, y = 20, y + 42
        node(f, x, y, w, 32, s, dashed=True)
        x += w + 10
    y += 32 + 28
    # 범례
    f.dot(26, y - 4, r=6, sw=1.0, fill=INK)
    f.text(40, y, "근거 있음", size=12, anchor="start")
    f.rect(130, y - 12, 22, 14, rx=0, sw=1.0, dashed=True)
    f.text(160, y, "다루지 않음", size=12, anchor="start")
    f.text(260, y, "열 이름: 4장의 절, 트러블슈팅 기록, 실험 원자료", size=12, anchor="start", fill=GREY)
    f.h = y + 14
    f.save("bg-job-mapping")


# ---------------------------------------------------------------------------
# 도구별로 해 본 것과 해 보지 않은 것(1.2절)
# ---------------------------------------------------------------------------
def bg_tool_scope():
    rows = [
        (("KVM · libvirt",), ["VM 6 · 망 2 · 풀 1 정의", "AppArmor 원인 추적"],
         ["여러 호스트", "실행 중 이전", "물리 하드웨어"]),
        (("Terraform · Ansible",), ["빈 상태 재생성 약 10분", "멱등성 · 드리프트 점검", "규칙 적재 누락 추적"],
         ["수십 대 규모", "여럿이 쓰는 구성"]),
        (("PostgreSQL · WAL-G",), ["전체 · 변경분 백업", "WAL 보관 · 시점 복구", "손실 · 복구 시간 측정"],
         ["복제(대기 서버)", "큰 데이터 복구"]),
        (("Ceph",), ["OSD 3 · S3 게이트웨이", "OSD 1개 정지 시험"],
         ["여러 노드", "블록 저장소", "실제 디스크 고장"]),
        (("VictoriaMetrics", "vmalert · Alertmanager"), ["규칙 17 · 억제 3", "장애로 알림 확인", "통지 수 축소"],
         ["사람 통지 경로", "며칠 이상 운영"]),
        (("OpenSearch · Grafana",), ["로그 4종 수집", "대시보드 2 코드 생성"], ["화면 검수"]),
        (("HAProxy",), ["비우기 · 복귀 절차", "실제 보안 패치 적용"], ["로드밸런서 이중화"]),
    ]
    dx0, dx1 = 178, 572   # 해 본 것 칸
    nx0, nx1 = 590, 805   # 해 보지 않은 것 칸
    ch, gap = 28, 6

    def place(items, xa, xb):
        """칸 안에 이름표를 왼쪽부터 놓고, 넘치면 다음 줄로. (x, 줄, 폭) 목록과 줄 수."""
        out, x, line = [], xa, 0
        for s in items:
            w = tw(s, 12) + 16
            if x + w > xb and x > xa:
                x, line = xa, line + 1
            out.append((x, line, w, s))
            x += w + gap
        return out, line + 1

    f = Fig(W, 600)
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
        for (x, ln, w, s), dashed in [(p, False) for p in dp] + [(p, True) for p in npl]:
            yy = y + ln * (ch + gap)
            f.rect(x, yy, w, ch, rx=0, sw=1.0, dashed=dashed)
            f.text(x + w / 2, yy + ch / 2 + 4.5, s, size=12)
        y += h + 10
        f.line(20, y - 5, W - 15, y - 5, sw=0.5, stroke=GREY)
    f.line((dx1 + nx0) / 2 + 3, 30, (dx1 + nx0) / 2 + 3, y - 5, sw=0.5, stroke=GREY)
    y += 18
    f.rect(20, y - 12, 22, 14, rx=0, sw=1.0)
    f.text(50, y, "직접 해 본 것", size=12, anchor="start")
    f.rect(160, y - 12, 22, 14, rx=0, sw=1.0, dashed=True)
    f.text(190, y, "해 보지 않은 것", size=12, anchor="start")
    f.h = y + 14
    f.save("bg-tool-scope")


# ---------------------------------------------------------------------------
# 영역별 도구 지도(2.2절)
# ---------------------------------------------------------------------------
def bg_tool_map():
    f = Fig(W, 600)
    BW, BH = 124, 44

    def lane(y, h, title):
        zone(f, 10, y, 800, h, title)

    def chain(y, specs, x0=30, gap=30):
        """specs: (모양, 줄들, 점선 여부). 왼쪽에서 오른쪽으로 화살표로 잇는다."""
        x = x0
        prev = None
        out = []
        for kind, lines, dashed in specs:
            w = BW
            if kind == "node":
                node(f, x, y, w, BH, *lines, dashed=dashed)
            elif kind == "cyl":
                cyl(f, x, y - 4, w, BH + 8, *lines)
            elif kind == "actor":
                actor(f, x, y, w, BH, *lines)
            if prev is not None:
                flow(f, [(prev, y + BH / 2), (x, y + BH / 2)])
            prev = x + w
            out.append(x)
            x += w + gap
        return out

    # ① 만들기
    lane(10, 86, "① 만들기")
    chain(36, [("node", ["make up"], False), ("node", ["Terraform"], False), ("node", ["cloud-init"], False),
               ("node", ["Ansible"], False), ("node", ["VM 6대"], False)], x0=40, gap=33)
    # ② 요청
    lane(106, 86, "② 요청")
    chain(132, [("actor", ["사용자"], False), ("node", ["HAProxy"], False), ("node", ["Nginx"], False),
                ("node", ["Flask · Gunicorn"], False), ("cyl", ["PostgreSQL 16"], False)], x0=40, gap=33)
    # ③ 백업
    lane(202, 86, "③ 백업")
    chain(228, [("cyl", ["DB · /etc"], False), ("node", ["WAL-G · Restic"], False), ("node", ["Ceph RGW", "(S3)"], False),
                ("cyl", ["OSD × 3"], False), ("node", ["격리 VM 복원"], True)], x0=40, gap=33)
    # ④ 관측
    lane(298, 146, "④ 관측")
    y1, y2 = 324, 390
    node(f, 40, y1, BW, BH, "node exporter")
    node(f, 40, y2, BW, BH, "Fluent Bit")
    cyl(f, 197, y1 - 4, BW + 16, BH + 8, "VictoriaMetrics")
    cyl(f, 197, y2 - 4, BW + 16, BH + 8, "OpenSearch")
    node(f, 370, y1, 100, BH, "vmalert")
    node(f, 500, y1, 120, BH, "Alertmanager")
    doc(f, 650, y1, 140, BH, "통지 파일")
    node(f, 370, y2, 100, BH, "Grafana")
    flow(f, [(164, y1 + BH / 2), (197, y1 + BH / 2)], dashed=True)
    flow(f, [(164, y2 + BH / 2), (197, y2 + BH / 2)])
    flow(f, [(337, y1 + BH / 2), (370, y1 + BH / 2)])
    flow(f, [(470, y1 + BH / 2), (500, y1 + BH / 2)])
    flow(f, [(620, y1 + BH / 2), (650, y1 + BH / 2)])
    flow(f, [(337, y2 + BH / 2), (370, y2 + BH / 2)], dashed=True)
    flow(f, [(337, y1 + 36), (352, y1 + 36), (352, y2 + 10), (370, y2 + 10)], dashed=True)
    # ⑤ 보안 · 운영
    lane(454, 86, "⑤ 보안 · 운영 (흐름 없음)")
    for i, s in enumerate(["auditd", "ufw", "Lynis", "AppArmor", "systemd 타이머"]):
        node(f, 40 + i * 157, 480, BW, BH, s)
    legend(f, 20, 566, [("solid", "일을 넘김 · 데이터"), ("dashed", "가져감 · 조회")])
    f.rect(330, 554, 22, 14, rx=0, sw=1.0, dashed=True)
    f.text(360, 566, "검증 때만 있음", size=12, anchor="start")
    f.h = 580
    f.save("bg-tool-map")


# ---------------------------------------------------------------------------
# 실험 환경: 두 망의 분리와 유일한 연결(2.3절)
# ---------------------------------------------------------------------------
def bg_environment():
    f = Fig(W, 560)
    actor(f, 300, 8, 140, 40, "인터넷")
    zone(f, 10, 70, 800, 420, "호스트 Ubuntu 24.04 · i5-8500 6코어 · RAM 31GB")

    # 서비스망
    zone(f, 30, 100, 500, 280, "서비스망 ti-svc 192.168.80.0/24 (NAT)")
    vw, vh = 215, 48
    ax, bx = 48, 296
    ys = [132, 210, 288]
    left = [("ti-lb-1 HAProxy", ".80.51 · 1 vCPU · 1GB"),
            ("ti-web-1 Nginx · 앱", ".80.11 · 1 vCPU · 1.5GB"),
            ("ti-web-2 Nginx · 앱", ".80.12 · 1 vCPU · 1.5GB")]
    right = [("ti-db-1 운영 DB", ".80.21 · 2 vCPU · 4GB"),
             ("ti-obs-1 관측", ".80.41 · 2 vCPU · 8GB"),
             ("ti-backup-1 Ceph · S3", ".80.31 · 2 vCPU · 6GB")]
    for y, l in zip(ys, left):
        node(f, ax, y, vw, vh, *l)
    for y, r in zip(ys, right):
        node(f, bx, y, vw, vh, *r, shade=(r[0].startswith("ti-db")))

    # 격리망
    zone(f, 560, 100, 230, 280, "격리망 ti-restore 192.168.81.0/24")
    f.text(568, 136, "mode=none (전달 없음)", size=12, anchor="start", fill=GREY)
    node(f, 572, 210, 206, vh, "ti-restore-* 복원 DB", ".81.10 · 2 vCPU · 4GB", dashed=True, shade=True)

    # NAT로 밖으로
    flow(f, [(370, 100), (370, 48)], "NAT", at=(395, 80))
    # 격리망에서 밖으로, 서비스망으로: 막힘
    blocked(f, [(675, 100), (675, 28), (446, 28)])
    blocked(f, [(572, 234), (545, 234), (545, 156), (515, 156)])

    # 유일한 연결: 호스트의 SSH 역방향 포트 전달
    node(f, 300, 410, 250, vh, "호스트 SSH 역방향 전달", "-R 18080 → .80.31:8080")
    flow(f, [(675, 258), (675, 434), (550, 434)], "127.0.0.1:18080", at=(724, 360), sw=2.4)
    flow(f, [(403, 410), (403, 336)], ":8080 읽기", at=(445, 396), sw=2.4)

    legend(f, 20, 520, [("solid", "허용"), ("bold", "복구 검증 중에만 있는 유일한 연결"), ("blocked", "차단")])
    f.rect(470, 508, 22, 14, rx=0, sw=1.0, dashed=True)
    f.text(500, 520, "검증 때만 있음", size=12, anchor="start")
    f.rect(610, 508, 22, 14, rx=0, sw=1.0, fill=FILL)
    f.text(640, 520, "DB가 있는 VM", size=12, anchor="start")
    f.h = 536
    f.save("bg-environment")


FIGS = {
    "bg-results": bg_results,
    "bg-job-mapping": bg_job_mapping,
    "bg-tool-scope": bg_tool_scope,
    "bg-tool-map": bg_tool_map,
    "bg-environment": bg_environment,
}
