"""논문용 그림: 학부생 검토(2회차) 반영. 초록~2.3절의 그림. 접두어 cx-.

2회차 반영 결정(메인)의 약속을 따른다. 원래 그림(part_v의 cv-, part_i의 concept-, part_l의 bg-)은 그대로 두고
새 이름으로 다시 그린다.
- 진한 실선 + 채운 화살촉: 데이터·요청이 가는 방향. 차례(①→②)도 이것.
- 회색 실선 + 속 빈 꺾쇠(part_v.conn): 연결을 거는 쪽. 데이터 방향과 다를 때만.
- 점선 + ✕: 막힌 길. 점선 선은 이 뜻으로만 쓴다(보조선·기준선은 회색 실선).
- 점선 테두리 상자: 필요할 때만 있는 것(복원 VM). 하지 않은 것은 주황 테두리.
- 굵은 테두리: 다시 만들 수 없는 상태(DB 데이터)만.
- 청록: 통과·해 본 것·해결. 주황: 문제·안 해 본 것·한계. 회색: 중립.

그림 이름
- cx-arrow-legend    그림 읽는 법(선, 모양, 색, 예)
- cx-questions       질문 6 → 답 6 (RTO·RPO에 조건 꼬리표)
- cx-results         측정값과 기준선, 장애 한 번의 미니 시간축
- cx-area-map        일곱 영역 × 3·4·5장(공통 절은 회색 채움)
- cx-job-mapping     공고 업무와 근거(다루지 않은 것은 주황)
- cx-tool-scope      도구별로 해 본 것과 해 보지 않은 것(주황)
- cx-concept-map     2.1절 개념 그림의 읽는 순서와 쓰이는 장
- cx-virtualization  가상화의 계층(점선 없앰)
- cx-ssh-reverse     SSH 포트 전달(굵은 선 없앰)
- cx-iac             코드로 관리하는 인프라(비교는 서버 → 도구 읽기)
- cx-config-load     설정 파일 → 적재 → 실행 중인 상태
- cx-wal-life        WAL의 일생(체크포인트 실선, 잃는 구간 주황)
- cx-wal-pitr        시점 복구(⑤~⑦, cx-wal-life의 ①~④에 이어서)와 타임라인
- cx-rpo-rto         RPO와 RTO(보조선 회색 실선)
- cx-observability   관측의 세 갈래(가져가기 = 데이터 실선 + 연결 꺾쇠)
- cx-alert-timeline  알림 한 건의 ①~⑧과 시간축, 억제
- cx-rolling-patch   롤링 패치(비운 서버는 회색 채움)
- cx-role-names      하는 일과 제품 이름
- cx-tool-map        영역별 도구 지도
- cx-environment     실험 환경(①~④, 호스트 입력의 예외)
- cx-trust-boundary  신뢰 경계(Restic 공유, 스냅샷 제외, 호스트로 가는 예외 포트)

설정값의 출처
- 수집 15초: ansible/group_vars/all/main.yml vm_scrape_interval. 평가 15초: vmalert.service.j2 -evaluationInterval.
- 질의 지연: 기준선 기본값 30초(docs/stages/05-alert-tuning.md 표), 지금 5초(vm_latency_offset).
- group_wait: observability/baseline/alertmanager.yml 10초 → observability/alertmanager.yml 20초.
- for: ServiceProbeFailed 30초(두 판 같음), PostgresDown 30초 → 15초(observability/baseline/ti.yml, rules/ti.yml).
- 스냅샷 제외: ansible/group_vars/all/main.yml restic_excludes(/etc/restic, /etc/wal-g, /etc/tiapp/env, /etc/shadow 등).
- 호스트 입력의 예외: docs/paper.md 부록의 망 표(12/3 읽기 전용 조회). 격리 VM에서 접속해 보지는 않았다.
"""
import math

import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, cyl, actor, doc, diamond, zone, flow, blocked, sub
from paper_parts import part_i, part_l, part_v
from paper_parts.part_v import conn, two, role, tw, restore_runs, _axis

W = 820
TEAL = "#0F766E"
ORANGE = "#D9480F"


# ---------------------------------------------------------------------------
# 공통 도구
# ---------------------------------------------------------------------------
def cbox(f, x, y, w, h, color, *lines, fill="#ffffff", sw=1.6):
    """색 테두리 상자(청록 = 해 봄·통과, 주황 = 문제·안 해 봄)."""
    f.rect(x, y, w, h, rx=0, sw=sw, stroke=color, fill=fill)
    if lines:
        if len(lines) == 2:
            two(f, x + w / 2, y + h / 2, *lines)
        else:
            f.text(x + w / 2, y + h / 2 + 4.5, lines[0], size=12)


def resp(f, pts):
    """응답·돌아오는 것. 회색 실선과 채운 화살촉."""
    f._path(pts, False, 1.0, GREY, arrow=True)


def gline(f, x1, y1, x2, y2, sw=0.8):
    """보조선·기준선. 회색 실선(점선은 막힌 길에만 쓴다)."""
    f.line(x1, y1, x2, y2, sw=sw, stroke=GREY)


def dim(f, x1, x2, y, label, size=12):
    """치수선. 양쪽 화살표와 그 위의 이름."""
    mid = (x1 + x2) / 2
    f._path([(mid, y), (x1, y)], False, 1.0, INK, arrow=True)
    f._path([(mid, y), (x2, y)], False, 1.0, INK, arrow=True)
    f.label(mid, y - 5, label, size=size)


def legend_x(f, x, y, items):
    """범례 한 줄. kind: solid, conn, blocked, resp, shade, dashbox, boldbox, teal, orange, dot, hollow, vgrey."""
    for kind, text in items:
        if kind == "shade":
            f.rect(x, y - 11, 22, 13, rx=0, sw=1.0, fill=FILL)
        elif kind == "dashbox":
            f.rect(x, y - 11, 22, 13, rx=0, sw=1.0, dashed=True)
        elif kind == "box":
            f.rect(x, y - 11, 22, 13, rx=0, sw=1.0)
        elif kind == "boldbox":
            f.rect(x, y - 11, 22, 13, rx=0, sw=2.6)
        elif kind == "teal":
            f.rect(x, y - 11, 22, 13, rx=0, sw=1.6, stroke=TEAL)
        elif kind == "orange":
            f.rect(x, y - 11, 22, 13, rx=0, sw=1.6, stroke=ORANGE)
        elif kind == "dot":
            f.dot(x + 10, y - 4, r=4, sw=1.0, fill=INK)
        elif kind == "hollow":
            f.dot(x + 10, y - 4, r=4, sw=1.0)
        elif kind == "blocked":
            f._path([(x, y - 4), (x + 16, y - 4)], True, 1.0, INK, arrow=False)
            f.cross(x + 20, y - 4, r=4)
        elif kind == "conn":
            conn(f, [(x, y - 4), (x + 24, y - 4)])
        elif kind == "resp":
            resp(f, [(x, y - 4), (x + 24, y - 4)])
        elif kind == "vgrey":
            f.line(x + 10, y - 12, x + 10, y + 2, sw=1.6, stroke=GREY)
        else:
            f._path([(x, y - 4), (x + 24, y - 4)], False, 1.0, INK, arrow=True)
        f.text(x + 30, y, text, size=12, anchor="start")
        x += 30 + tw(text, 12) + 22


def _restyle(fn, stem, vec=None, rect=None, keep=None, extra=None, grow=0):
    """다른 파일의 그림 함수를 그대로 부르고, 저장 직전에 점선 선(vec)·점선 상자(rect)를 고치거나
    지우고(keep가 False인 노드) 덧그린 뒤(extra) 새 이름으로 저장한다."""
    orig = Fig.save

    def save(self, name):
        nodes = []
        for n in self.nodes:
            if keep and not keep(n):
                continue
            p = n.get("props", {})
            if "dashes" in p:
                if n["type"] == "vector" and vec:
                    vec(n)
                elif n["type"] == "rectangle" and rect:
                    rect(n)
            nodes.append(n)
        self.nodes = nodes
        self.h += grow
        if extra:
            extra(self)
        orig(self, stem)

    Fig.save = save
    try:
        fn()
    finally:
        Fig.save = orig


def _undash(n):
    n["props"].pop("dashes", None)


def _orange(n):
    n["props"].pop("dashes", None)
    n["props"]["stroke"] = ORANGE
    n["props"]["strokeWeight"] = 1.6


# ---------------------------------------------------------------------------
# 그림 읽는 법
# ---------------------------------------------------------------------------
def arrow_legend():
    f = Fig(W, 700)
    rows = [
        ("solid", "데이터 · 요청이 가는 방향. 차례 ① → ② 도 이것"),
        ("conn", "연결을 거는 쪽. 데이터 방향과 다를 때만 그린다"),
        ("resp", "응답 · 돌아오는 것. 필요한 그림에만"),
        ("blocked", "막힌 길. 점선은 이 뜻으로만 쓴다"),
    ]
    y = 24
    for kind, text in rows:
        x0, x1 = 40, 120
        if kind == "conn":
            conn(f, [(x0, y), (x1, y)])
        elif kind == "resp":
            resp(f, [(x0, y), (x1, y)])
        elif kind == "blocked":
            f._path([(x0, y), (x1 - 8, y)], True, 1.0, INK, arrow=False)
            f.cross(x1 - 4, y, r=5)
        else:
            f._path([(x0, y), (x1, y)], False, 1.0, INK, arrow=True)
        f.text(140, y + 4.5, text, size=13, anchor="start")
        y += 30
    f.text(80, y + 4.5, "① ② ③", size=13)
    f.text(140, y + 4.5, "일어나는 순서 (뜻은 캡션에)", size=13, anchor="start")
    y += 30
    sub(f, W / 2, y + 8, "a", "선")

    # (b) 모양
    y += 34
    shapes = [("node", "처리", "프로그램 · VM"), ("cyl", "저장", "DB · 디스크"), ("actor", "바깥", "사람 · 인터넷"),
              ("doc", "파일", "설정 · 기록"), ("zone", "묶음", "호스트 · 망"), ("diamond", "판단", "조건 · 분기")]
    bw, bh, gap = 108, 46, 24
    x = (W - (len(shapes) * bw + (len(shapes) - 1) * gap)) / 2
    for kind, a, b in shapes:
        if kind == "node":
            node(f, x, y, bw, bh)
        elif kind == "cyl":
            cyl(f, x, y - 4, bw, bh + 8)
        elif kind == "actor":
            actor(f, x, y, bw, bh)
        elif kind == "doc":
            doc(f, x, y, bw, bh)
        elif kind == "zone":
            f.rect(x, y, bw, bh, rx=0, sw=0.8, stroke=GREY)
            f.text(x + 6, y + 14, "이름", size=11, anchor="start", fill=GREY)
        else:
            diamond(f, x + bw / 2, y + bh / 2, bw, bh + 6)
        f.text(x + bw / 2, y + bh / 2 + 5, a, size=13)
        f.text(x + bw / 2, y + bh + 22, b, size=12, fill=GREY)
        x += bw + gap
    y += bh + 40
    sub(f, W / 2, y + 8, "b", "모양 (무엇인가)")

    # (c) 테두리와 색
    y += 34
    marks = [("dash", "필요할 때만 있음", "복원 VM"), ("bold", "다시 만들 수 없음", "DB 데이터"),
             ("teal", "통과 · 해 봄 · 해결", ""), ("orange", "문제 · 안 해 봄 · 한계", ""),
             ("shade", "회색 채움", "뜻은 캡션에")]
    bw, gap = 136, 20
    x = (W - (len(marks) * bw + (len(marks) - 1) * gap)) / 2
    for kind, a, b in marks:
        if kind == "dash":
            node(f, x, y, bw, 40, dashed=True)
        elif kind == "bold":
            cyl(f, x, y - 4, bw, 48, sw=2.6)
        elif kind == "teal":
            cbox(f, x, y, bw, 40, TEAL)
        elif kind == "orange":
            cbox(f, x, y, bw, 40, ORANGE)
        else:
            node(f, x, y, bw, 40, shade=True)
        f.text(x + bw / 2, y + (31 if kind == "bold" else 25), a, size=12)
        if b:
            f.text(x + bw / 2, y + 62, b, size=12, fill=GREY)
        x += bw + gap
    y += 80
    sub(f, W / 2, y + 8, "c", "테두리와 색 (어떤 상태인가)")

    # (d) 예: 지표를 가져가는 경우(데이터 방향과 연결 방향이 반대)
    y += 36
    node(f, 150, y + 14, 150, 48)
    two(f, 225, y + 38, "서버", "지표를 내놓음")
    cyl(f, 520, y + 10, 150, 56)
    two(f, 595, y + 42, "지표 저장소", "15초마다 가져감")
    flow(f, [(300, y + 50), (520, y + 50)])
    f.label(410, y + 70, "데이터: 서버 → 저장소", size=12)
    conn(f, [(520, y + 24), (300, y + 24)])
    f.label(410, y + 18, "연결: 저장소가 건다", size=12)
    y += 92
    sub(f, W / 2, y + 8, "d", "예: 지표 가져가기 (데이터와 연결이 반대)")
    f.h = y + 20
    f.save("cx-arrow-legend")


# ---------------------------------------------------------------------------
# 질문 6 → 답 6 (조건 꼬리표)
# ---------------------------------------------------------------------------
def questions():
    runs = restore_runs()
    n, ok = len(runs), sum(r["ok"] for r in runs)
    rows = [
        ("백업으로 정말 복구되나?", f"{ok} / {n}회 통과",
         "6개 항목 모두 일치 · 12/3 00:09까지의 정상 실행"),
        ("디스크를 잃으면 얼마나 잃고 멈추나?", "잃음 2.3~8.9초어치 · 멈춤 12.2~13.6초",
         "10초 주기 6회 · 사람이 알아채는 시간 제외"),
        ("장애가 나면 알림이 오나?", "기대한 알림 8 / 8건 도착", "직접 정한 장애 5종 · 각 1회"),
        ("알림이 너무 많지 않나?", "같은 장애의 통지 12 → 6건", "장애 5종 · 원인 알림 놓침 0건"),
        ("설정이 몰래 바뀌면 아나?", "5 / 6건 탐지", "손으로 바꾼 6건 · 1회 · 놓친 1건은 이유 확인"),
        ("패치 중에 요청이 실패하나?", "실패 0 / 2,409건", "실제 보안 패치 1회 · 안 비우면 58 / 945건"),
    ]
    qx, qw, ax, aw, h, gap = 20, 300, 370, 430, 52, 14
    f = Fig(W, 600)
    f.text(qx + qw / 2, 22, "질문", size=13, fill=GREY)
    f.text(ax + aw / 2, 22, "답 (윗줄)과 조건 · 횟수 (아랫줄)", size=13, fill=GREY)
    y = 36
    for q, a, c in rows:
        actor(f, qx, y, qw, h)
        f.text(qx + qw / 2, y + h / 2 + 5, q, size=13)
        flow(f, [(qx + qw, y + h / 2), (ax, y + h / 2)])
        node(f, ax, y, aw, h)
        two(f, ax + aw / 2, y + h / 2, a, c)
        y += h + gap
    f.h = y + 2
    f.save("cx-questions")


# ---------------------------------------------------------------------------
# 측정값과 기준선(장애 한 번의 미니 시간축을 맨 위에)
# ---------------------------------------------------------------------------
def results():
    import statistics
    runs = restore_runs()
    t = [r["t"] for r in runs]
    n, ok = len(runs), sum(r["ok"] for r in runs)
    f = Fig(W, 900)
    LX = 20

    # (a) 장애 한 번을 시간축에(개념, 길이는 비율 아님)
    ay0 = 70
    xa, xb, xc = 100, 360, 610
    flow(f, [(40, ay0), (790, ay0)])
    f.text(778, ay0 - 10, "시간", size=12, fill=GREY)
    f.line(xa, ay0 - 7, xa, ay0 + 7, sw=1.2)
    f.cross(xb, ay0, r=6)
    f.dot(xc, ay0, r=5, sw=1.0, fill=INK)
    f.text(xa, ay0 - 36, "마지막으로 보관된 변경", size=12)
    f.text(xb, ay0 - 36, "장애 (디스크 지움)", size=12)
    f.text(xc, ay0 - 36, "주문이 다시 성공", size=12)
    for x in (xa, xb, xc):
        gline(f, x, ay0 - 28, x, ay0 - 8)
        gline(f, x, ay0 + 8, x, ay0 + 34)
    dim(f, xa, xb, ay0 + 30, "잃은 데이터 · 측정 RPO 2.3~8.9초")
    dim(f, xb, xc, ay0 + 30, "멈춘 시간 · 측정 RTO 12.2~13.6초")
    cbox(f, xc + 20, ay0 + 12, 170, 44, ORANGE, "+ 사람의 감지 · 판단", "재지 않음")
    f.text(W / 2, ay0 + 62, "10초 주기 6회 · 길이는 비율 아님", size=12, fill=GREY)
    sub(f, W / 2, ay0 + 88, "a", "장애 한 번에서 잰 두 시간")

    # (b) 시간
    rows = [
        (f"복원에 걸린 시간 ({n}회)", min(t), round(statistics.median(t), 1), max(t), None, False, None),
        ("잃은 데이터 · 60초 주기 4회", 2.7, 32.5, 52.0, 60, False, 53.1),
        ("잃은 데이터 · 10초 주기 6회", 2.3, 4.8, 8.9, 10, False, None),
        ("멈춘 시간 · 60초 주기 4회", 11.5, 12.3, 12.7, None, True, None),
        ("멈춘 시간 · 10초 주기 6회", 12.2, 12.9, 13.6, None, True, None),
    ]
    x0, x1, top, rh = 250, 740, ay0 + 116, 30
    vmax = 70
    sx = lambda v: x0 + v * (x1 - x0) / vmax
    for i, (name, lo, med, hi, base, human, extra) in enumerate(rows):
        cy = top + i * rh + rh / 2
        f.text(LX, cy + 4.5, name, size=13, anchor="start")
        f.rect(sx(lo), cy - 6, sx(hi) - sx(lo), 12, rx=0, sw=1.0, fill=FILL)
        f.line(sx(med), cy - 9, sx(med), cy + 9, sw=2.0)
        label = f"{lo}–{hi}"
        lx = sx(hi) + 6
        if human:
            cbox(f, sx(hi), cy - 6, 46, 12, ORANGE, sw=1.4)
            lx = sx(hi) + 52
            label += " + 사람의 감지 · 판단 (재지 않음)"
        if extra:
            f.dot(sx(extra), cy, r=4.5, sw=1.2)
        if base:
            f.line(sx(base), cy - 12, sx(base), cy + 12, sw=1.6, stroke=GREY)
            lx = max(lx, sx(base) + 8)
            label += f" (설정 {base}초 안)"
        f.text(lx, cy + 4, label, size=12, anchor="start")
    ay = top + len(rows) * rh + 4
    f.line(x0, top, x0, ay, sw=1.0)
    _axis(f, x0, x1, ay, vmax, 10, "초")
    legend_x(f, 110, ay + 62, [("shade", "최소–최대"), ("vgrey", "설정한 보내는 주기"),
                               ("hollow", "범위에서 뺀 첫 측정 53.1초"), ("orange", "재지 않은 시간")])
    f.line(100, ay + 52, 100, ay + 64, sw=2.0)
    f.text(64, ay + 62, "중앙값", size=12, anchor="middle")
    sub(f, W / 2, ay + 90, "b", "걸린 시간과 잃은 시간 (조건별)")

    # (c) 확인한 것 가운데 된 것
    rows = [("백업으로 복구됨", ok, n), ("알림이 옴", 8, 8), ("몰래 바꾼 설정을 찾음", 5, 6)]
    top2 = ay + 116
    x0, x1 = 250, 690
    for i, (name, a, tot) in enumerate(rows):
        cy = top2 + i * rh + rh / 2
        f.text(LX, cy + 4.5, name, size=13, anchor="start")
        f.rect(x0, cy - 6, (x1 - x0), 12, rx=0, sw=1.0)
        f.rect(x0, cy - 6, (x1 - x0) * a / tot, 12, rx=0, sw=1.0, fill=FILL)
        f.text(x1 + 8, cy + 4, f"{a} / {tot}", size=12, anchor="start")
    ay2 = top2 + len(rows) * rh + 4
    f.line(x0, top2, x0, ay2, sw=1.0)
    _axis(f, x0, x1, ay2, 100, 25, "%")
    sub(f, W / 2, ay2 + 64, "c", "확인한 것 가운데 된 것")

    # (d) 발생 통지 수, (e) 패치 중 실패한 요청의 비율
    top3 = ay2 + 92
    rows = [("고치기 전", 12), ("고친 뒤", 6)]
    x0, x1 = 110, 370
    for i, (name, v) in enumerate(rows):
        cy = top3 + i * rh + rh / 2
        f.text(LX, cy + 4.5, name, size=13, anchor="start")
        f.rect(x0, cy - 6, v * (x1 - x0) / 12, 12, rx=0, sw=1.0, fill=FILL)
        f.text(x0 + v * (x1 - x0) / 12 + 6, cy + 4, str(v), size=12, anchor="start")
    ay3 = top3 + 2 * rh + 4
    f.line(x0, top3, x0, ay3, sw=1.0)
    _axis(f, x0, x1, ay3, 12, 3, "통지 (건)")
    sub(f, (LX + x1) / 2, ay3 + 64, "d", "알림이 너무 많지 않나")

    rows = [("미리 비움 · 실제 패치", 0, 2409), ("그냥 재부팅 · 재현", 58, 945)]
    x0, x1 = 572, 770
    for i, (name, a, tot) in enumerate(rows):
        cy = top3 + i * rh + rh / 2
        pct = 100 * a / tot
        f.text(410, cy + 4.5, name, size=13, anchor="start")
        if a:
            f.rect(x0, cy - 6, pct * (x1 - x0) / 8, 12, rx=0, sw=1.0, fill=FILL)
        f.text(x0 + pct * (x1 - x0) / 8 + 6, cy + 4, f"{a} / {tot:,}", size=12, anchor="start")
    f.line(x0, top3, x0, ay3, sw=1.0)
    _axis(f, x0, x1, ay3, 8, 2, "실패한 요청 (%)")
    sub(f, (410 + x1) / 2, ay3 + 64, "e", "패치 중에 요청이 실패하나")
    f.h = ay3 + 80
    f.save("cx-results")


# ---------------------------------------------------------------------------
# 일곱 영역 × 3·4·5장(공통 절은 회색 채움)
# ---------------------------------------------------------------------------
def area_map():
    areas = ["프로비저닝", "백업", "복구 검증 · 장애 주입", "관측성", "알림 개선", "하드닝 · 드리프트 점검", "롤링 패치"]
    cols = [("문제", "3장"), ("설계", "4장"), ("결과", "5장")]
    nx, cx0, cw, gap = 20, 250, 140, 54
    bh, rh = 30, 40
    f = Fig(W, 600)
    for j, (a, b) in enumerate(cols):
        f.text(cx0 + j * (cw + gap) + cw / 2, 22, f"{a} ({b})", size=13)
    y = 40
    f.text(nx, y + bh / 2 + 4.5, "공통 (앞)", size=13, anchor="start", fill=GREY)
    for j, s in enumerate(["3장 첫머리", "4.1 망 · 4.2 구조", "5.1 방법 · 5.2 시나리오"]):
        node(f, cx0 + j * (cw + gap), y, cw, bh, s, shade=True)
    y += rh + 6
    for i, name in enumerate(areas):
        f.text(nx, y + bh / 2 + 4.5, f"{'①②③④⑤⑥⑦'[i]} {name}", size=13, anchor="start")
        for j, s in enumerate([f"3.{i + 1}", f"4.{i + 3}", f"5.{i + 3}"]):
            x = cx0 + j * (cw + gap)
            node(f, x, y, cw, bh, s)
            if j:
                flow(f, [(x - gap, y + bh / 2), (x, y + bh / 2)])
        y += rh
    y += 6
    f.text(nx, y + bh / 2 + 4.5, "공통 (뒤)", size=13, anchor="start", fill=GREY)
    node(f, cx0 + 2 * (cw + gap), y, cw, bh, "5.10 · 5.11 감사", shade=True)
    node(f, cx0, y, cw + gap + cw, bh, "6장 논의 · 7장 결론", shade=True)
    y += bh + 24
    legend_x(f, nx, y, [("solid", "한 영역을 따라 읽는 순서"), ("shade", "모든 영역에 걸친 절")])
    f.h = y + 12
    f.save("cx-area-map")


def job_mapping():
    _restyle(part_v.job_mapping, "cx-job-mapping", rect=_orange)


def tool_scope():
    _restyle(part_l.bg_tool_scope, "cx-tool-scope", rect=_orange)


# ---------------------------------------------------------------------------
# 2.1절 개념 지도: 읽는 순서와 쓰이는 장
# ---------------------------------------------------------------------------
CONCEPTS = [
    ("서버와 망", [("①", "가상화", "4.3"), ("②", "네트워크 기초", "2.3 · 4.1"), ("③", "SSH 포트 전달", "2.3 · 4.5")]),
    ("코드와 설정", [("④", "코드로 관리하는 인프라", "4.3 · 4.8"), ("⑤", "설정 파일과 적재", "3.4 · 3.6 · 5.8")]),
    ("백업과 복구", [("⑥", "재해 복구와 훈련", "4.4 · 4.5"), ("⑦", "WAL의 일생", "4.4 · 4.5"),
                ("⑧", "시점 복구 · 타임라인", "4.5 · 5.5"), ("⑨", "RPO와 RTO", "4.5 · 5.5")]),
    ("저장 · 관측 · 패치", [("⑩", "객체 저장소", "4.4"), ("⑪", "관측의 세 갈래", "4.6"),
                      ("⑫", "알림 한 건의 시간축", "4.6 · 4.7"), ("⑬", "롤링 패치", "4.9")]),
]


def concept_map():
    f = Fig(W, 600)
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
    # 마지막: 하는 일과 제품 이름은 2.2절 이후 모든 그림으로 이어진다
    node(f, x0, y, 4 * bw + 3 * gap, 40, shade=True)
    two(f, x0 + (4 * bw + 3 * gap) / 2, y + 20, "⑭ 하는 일(일반 이름)과 제품 이름", "→ 2.2절 이후의 모든 그림", size=12)
    f.text(lx, y + 24.5, "이름 잇기", size=13, anchor="start", fill=GREY)
    y += 40 + 26
    legend_x(f, lx, y, [("solid", "읽는 순서 (앞 그림을 알아야 뒤 그림이 쉽다)")])
    f.text(470, y, "윗줄 개념 · 아랫줄 처음 쓰이는 절", size=12, anchor="start", fill=GREY)
    f.h = y + 12
    f.save("cx-concept-map")


# ---------------------------------------------------------------------------
# 가상화: 관리 화살표와 AppArmor 테두리를 실선으로
# ---------------------------------------------------------------------------
def virtualization():
    _restyle(part_i.virtualization, "cx-virtualization", vec=_undash, rect=_undash)


# ---------------------------------------------------------------------------
# SSH 앞으로 전달(-L)과 거꾸로 전달(-R). 굵은 선 없이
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
    f.label(141, y + 22, "②", size=13)
    node(f, 400, y + 22, 160, 60)
    two(f, 480, y + 52, "호스트", "ssh -R 18080:…")
    tube(254, 400, y + 52)
    flow(f, [(254, y + 52), (400, y + 52)])
    f.label(327, y + 84, "② 그 연결을 거꾸로 탐", size=12)
    conn(f, [(400, y + 8), (273, y + 8)])
    f.label(336, y + 2, "① SSH 접속", size=12)
    cyl(f, 640, y + 20, 150, 64)
    two(f, 715, y + 56, "S3 창구", "ti-backup-1 :8080")
    flow(f, [(560, y + 52), (640, y + 52)])
    f.label(600, y + 44, "③", size=13)
    sub(f, W / 2, y + 140, "b", "ssh -R: 입구가 받는 쪽에, 요청은 거꾸로 (이 프로젝트)")
    y += 172
    legend_x(f, 20, y, [("solid", "요청 · 데이터"), ("conn", "연결을 거는 쪽")])
    f.line(330, y - 15, 354, y - 15, sw=1.0)
    f.line(330, y + 3, 354, y + 3, sw=1.0)
    f.text(362, y, "SSH 연결 (관)", size=12, anchor="start")
    f.h = y + 14
    f.save("cx-ssh-reverse")


# ---------------------------------------------------------------------------
# 코드로 관리하는 인프라(드리프트 점검은 서버를 읽기만 한다)
# ---------------------------------------------------------------------------
def iac():
    f = Fig(400, 372)

    def row(y, server_lines, label, read=False, shade=False):
        doc(f, 14, y, 84, 44, "코드", "x = 1")
        node(f, 158, y, 84, 44, "도구")
        node(f, 302, y, 84, 44, *server_lines, shade=shade)
        flow(f, [(98, y + 22), (158, y + 22)])
        if read:
            flow(f, [(302, y + 22), (242, y + 22)], label, at=(272, y + 14))
        else:
            flow(f, [(242, y + 22), (302, y + 22)], label, at=(272, y + 14))

    row(14, ("서버", "x = 1"), "적용")
    sub(f, 200, 80, "a", "적용")
    row(100, ("서버", "x = 1"), "재적용")
    f.text(272, 139, "변경 0건", size=12, fill=GREY)
    sub(f, 200, 166, "b", "멱등성")
    row(186, ("서버", "x = 2"), "읽기만", read=True, shade=True)
    doc(f, 158, 262, 84, 36, "차이 보고")
    flow(f, [(200, 230), (200, 262)])
    actor(f, 302, 260, 84, 40, "사람")
    flow(f, [(344, 260), (344, 230)])
    f.text(310, 250, "손으로 변경", size=12)
    sub(f, 200, 322, "c", "드리프트 점검 (바꾸지 않고 비교)")
    legend_x(f, 20, 356, [("solid", "읽기 · 변경이 가는 쪽"), ("shade", "코드와 어긋난 상태")])
    f.save("cx-iac")


# ---------------------------------------------------------------------------
# 설정 파일 → 적재 → 실행 중인 상태
# ---------------------------------------------------------------------------
def config_load():
    f = Fig(W, 640)
    # (a) 비유
    y = 20
    xs = [60, 330, 600]
    doc(f, xs[0], y, 160, 52)
    two(f, xs[0] + 80, y + 26, "레시피", "= 설정 파일")
    node(f, xs[1], y, 160, 52)
    two(f, xs[1] + 80, y + 26, "요리해 냉장고에", "= 적재")
    actor(f, xs[2], y, 160, 52)
    two(f, xs[2] + 80, y + 26, "먹을 때의 맛", "= 실행 중인 상태")
    flow(f, [(xs[0] + 160, y + 26), (xs[1], y + 26)])
    flow(f, [(xs[1] + 160, y + 26), (xs[2], y + 26)])
    f.text(W / 2, y + 82, "레시피만 고치고 다시 요리하지 않으면 맛은 그대로다", size=12, fill=GREY)
    sub(f, W / 2, y + 112, "a", "비유")

    # (b) 실제
    y = 160
    zone(f, 20, y - 10, 780, 134, "서버 한 대")
    doc(f, 40, y + 30, 170, 60)
    two(f, 125, y + 60, "설정 파일", "디스크 · Ansible이 씀")
    cyl(f, 380, y + 26, 190, 68)
    two(f, 475, y + 64, "실행 중인 상태", "커널 · 프로세스의 메모리")
    node(f, 640, y + 34, 140, 52)
    two(f, 710, y + 60, "상태 조회", "auditctl -l · sysctl")
    flow(f, [(210, y + 60), (380, y + 60)])
    f.label(295, y + 52, "적재", size=12)
    f.text(295, y + 82, "재시작 · 다시 읽기 ·", size=12, fill=GREY)
    f.text(295, y + 98, "핸들러(파일이 바뀔 때만)", size=12, fill=GREY)
    flow(f, [(570, y + 60), (640, y + 60)])
    sub(f, W / 2, y + 150, "b", "실제: 파일이 맞아도 적재가 안 되면 상태는 옛것")

    # (c) 이 문서의 세 사례
    y = 356
    f.text(40, y, "파일", size=12, fill=GREY, anchor="start")
    f.text(320, y, "적재", size=12, fill=GREY)
    f.text(475, y, "실행 중인 상태", size=12, fill=GREY)
    f.text(600, y, "어긋난 이유", size=12, fill=GREY, anchor="start")
    cases = [
        ("감사 규칙 파일 14개", "/etc/audit/rules.d/", "augenrules --load", "커널 규칙 12개", "auditctl -l로 봄",
         "적재가 돌지 않음 (3.4)"),
        ("커널 값 (하드닝)", "/etc/sysctl.d/", "sysctl 적재", "커널 값 0", "sysctl로 봄", "ufw가 자기 파일로 덮음 (3.6)"),
        ("커널 값 conf.all · default", "/etc/sysctl.d/", "sysctl 적재", "eth0의 값 그대로", "sysctl로 봄",
         "default는 새 NIC에만 (5.8)"),
    ]
    y += 14
    for a, b, c, d, d2, e in cases:
        doc(f, 40, y, 210, 46)
        two(f, 145, y + 23, a, b)
        flow(f, [(250, y + 23), (390, y + 23)])
        f.label(320, y + 16, c, size=12)
        cyl(f, 400, y - 8, 150, 60)
        two(f, 475, y + 30, d, d2)
        cbox(f, 590, y + 6, 210, 34, ORANGE, e)
        y += 62
    sub(f, W / 2, y + 10, "c", "이 문서의 세 사례")
    y += 40
    legend_x(f, 20, y, [("solid", "적재 · 조회가 가는 쪽"), ("orange", "문제가 된 곳")])
    f.h = y + 12
    f.save("cx-config-load")


# ---------------------------------------------------------------------------
# WAL의 일생과 장애 때 잃는 구간
# ---------------------------------------------------------------------------
def wal_life():
    f = Fig(W, 760)
    y = 30
    zone(f, 132, y - 18, 470, 200, "DB 서버")
    actor(f, 20, y + 10, 96, 50, "주문")
    node(f, 146, y + 10, 104, 50)
    two(f, 198, y + 35, "메모리", "WAL 버퍼")
    doc(f, 278, y + 6, 110, 58)
    two(f, 333, y + 35, "WAL 파일", "16MB · 채우는 중")
    diamond(f, 476, y + 35, 156, 74)
    two(f, 476, y + 35, "전환", "가득 참 · 10초")
    cyl(f, 660, y + 2, 140, 66)
    two(f, 730, y + 40, "백업 저장소", "S3 · DB 서버 밖")
    flow(f, [(116, y + 35), (146, y + 35)])
    flow(f, [(250, y + 35), (278, y + 35)])
    f.label(264, y + 22, "①", size=13)
    flow(f, [(388, y + 35), (398, y + 35)])
    flow(f, [(554, y + 35), (660, y + 35)])
    f.label(607, y + 27, "③ 보관", size=12)
    f.label(476, y - 8, "②", size=13)
    cyl(f, 146, y + 110, 104, 56, sw=2.6)
    two(f, 198, y + 142, "데이터 파일", "DB 본문")
    flow(f, [(198, y + 60), (198, y + 110)])
    f.label(198, y + 90, "④ 체크포인트", size=12)
    f.text(300, y + 122, "① 커밋 = 디스크의 WAL 파일에 적히고 \"저장됨\" 응답", size=12, anchor="start", fill=GREY)
    f.text(300, y + 142, "④ 메모리의 바뀐 내용을 나중에 몰아서 반영", size=12, anchor="start", fill=GREY)
    f.text(300, y + 162, "④는 보관(③)과 별개", size=12, anchor="start", fill=GREY)
    sub(f, W / 2, y + 210, "a", "기록에서 보관까지")

    y += 236
    f.text(20, y + 21, "가계부 비유", size=12, anchor="start", fill=GREY)
    tags = [("한 줄씩 먼저 적기", "= WAL"), ("다 쓴 장은 금고로", "= 전환 · 보관"), ("장부 정리는 나중에", "= 체크포인트")]
    x = 120
    for a, b in tags:
        node(f, x, y, 210, 40)
        two(f, x + 105, y + 20, a, b)
        x += 228
    y += 70

    x0, x1 = 70, 700
    T = 34
    sx = lambda s: x0 + s * (x1 - x0) / T
    ay = y + 96
    f.line(x0, ay, x1 + 30, ay, sw=1.0)
    f._path([(x1 + 20, ay), (x1 + 40, ay)], False, 1.0, INK, arrow=True)
    f.text(x1 + 46, ay + 4, "시간", size=12, anchor="start", fill=GREY)
    for s in (0, 10, 20, 30):
        gline(f, sx(s), ay - 70, sx(s), ay + 6, sw=1.0)
        f.text(sx(s), ay + 22, f"{s}초", size=12)
        f.text(sx(s), ay - 76, "전환·보관", size=12, fill=GREY)
    fail = 27
    cbox(f, sx(20), ay - 52, sx(fail) - sx(20), 40, ORANGE)
    for s in (1.5, 3.5, 6, 8, 11, 13.5, 16, 18.5, 21.5, 23, 25.5):
        f.dot(sx(s), ay - 32, r=4.5, sw=1.0, fill=INK if s < 20 else "#ffffff")
    f.cross(sx(fail), ay - 32, r=7)
    f.text(sx(fail) + 10, ay - 28, "장애", size=13, anchor="start")
    by = ay + 44
    f.line(sx(20), by, sx(30), by, sw=1.0)
    f.line(sx(20), by - 5, sx(20), by + 5, sw=1.0)
    f.line(sx(30), by - 5, sx(30), by + 5, sw=1.0)
    f.text(sx(25), by + 20, "잃을 수 있는 최대 ≈ 보내는 주기 10초", size=12)
    f.text(sx(23.5), ay - 58, "잃음", size=12)
    sub(f, W / 2, by + 50, "b", "커밋됐지만 아직 보관 전인 주문은 장애에 잃는다")
    y = by + 84
    legend_x(f, 20, y, [("dot", "보관된 주문"), ("hollow", "커밋됐지만 보관 전"), ("orange", "잃는 구간"),
                        ("boldbox", "다시 만들 수 없는 데이터")])
    f.h = y + 14
    f.save("cx-wal-life")


# ---------------------------------------------------------------------------
# 시점 복구(⑤~⑦)와 타임라인
# ---------------------------------------------------------------------------
def wal_pitr():
    f = Fig(W, 640)
    # (a) 시점 복구: cx-wal-life의 ①~④에 이어 ⑤ 전체 백업, ⑥ 내려받기, ⑦ 재생
    x0, seg, n, target, kept = 120, 46, 12, 8, 10
    ys = 58
    f.text(60, ys + 14, "WAL 파일", size=12)
    for i in range(n):
        if i < kept:
            f.rect(x0 + i * seg, ys, seg, 20, rx=0, sw=1.0, fill=FILL if i < target else "#ffffff")
    cbox(f, x0 + kept * seg, ys, (n - kept) * seg, 20, ORANGE, sw=1.4)
    f.text(x0 + (kept + 1) * seg, ys - 8, "보관 전", size=12)
    ya = 120
    flow(f, [(40, ya), (790, ya)])
    f.text(778, ya + 20, "시간", size=12, fill=GREY)
    xt, xf = x0 + target * seg, x0 + n * seg
    f.line(x0, ya - 7, x0, ya + 7, sw=1.2)
    f.dot(xt, ya, r=5, sw=1.0, fill=INK)
    f.cross(xf, ya, r=6)
    f.text(x0, ya + 24, "⑤ 전체 백업", size=12)
    f.text(xt, ya + 24, "목표 시각", size=12)
    f.text(xf, ya + 24, "장애", size=12)
    gline(f, x0, ya + 30, x0, ya + 62)
    gline(f, xt, ya + 30, xt, ya + 62)
    dim(f, x0, xt, ya + 58, "⑦ WAL을 순서대로 재생")
    # ⑥ 내려받기
    cyl(f, 20, ya + 90, 130, 56)
    two(f, 85, ya + 122, "백업 저장소", "전체 백업 · WAL")
    node(f, 300, ya + 94, 180, 48)
    two(f, 390, ya + 118, "복원할 DB", "빈 디스크에서 시작")
    flow(f, [(150, ya + 118), (300, ya + 118)])
    f.label(225, ya + 111, "⑥ 내려받기", size=12)
    f.text(620, ya + 116, "목표 시각 뒤의 WAL은 재생하지 않음", size=12, fill=GREY)
    sub(f, W / 2, ya + 180, "a", "시점 복구: 전체 백업 위에 WAL을 목표 시각까지")

    # (b) 타임라인: 복구할 때마다 갈라지는 가지
    y1 = ya + 236
    bx1, bx2 = 330, 560
    flow(f, [(60, y1), (bx1, y1)])
    f._path([(bx1, y1), (790, y1)], False, 1.0, GREY, arrow=True)
    f.text(60, y1 - 12, "타임라인 1", size=12, anchor="start")
    f.text(700, y1 - 12, "1의 뒤쪽 (저장소에 남음)", size=12, fill=GREY)
    y2 = y1 + 70
    f.dot(bx1, y1, r=5, sw=1.0, fill=INK)
    flow(f, [(bx1, y1 + 5), (bx1, y2), (bx2, y2)])
    f._path([(bx2, y2), (790, y2)], False, 1.0, GREY, arrow=True)
    f.text(bx1 + 12, y2 - 12, "타임라인 2", size=12, anchor="start")
    f.text(720, y2 - 12, "2의 뒤쪽", size=12, fill=GREY)
    y3 = y2 + 70
    f.dot(bx2, y2, r=5, sw=1.0, fill=INK)
    flow(f, [(bx2, y2 + 5), (bx2, y3), (790, y3)])
    f.text(bx2 + 12, y3 - 12, "타임라인 3", size=12, anchor="start")
    f.text(bx1, y1 - 30, "복구 1", size=12)
    f.text(bx2, y2 - 34, "복구 2", size=12)
    f.text(160, y2 + 26, "복구할 때마다 새 번호의 가지", size=12, fill=GREY)
    f.text(160, y2 + 46, "다시 복구할 때 따라갈 가지를 고른다", size=12, fill=GREY)
    f.text(160, y2 + 66, "(기본값 latest = 가장 최근 가지)", size=12, fill=GREY)
    sub(f, W / 2, y3 + 40, "b", "타임라인: 복구할 때마다 갈라지는 가지")
    y = y3 + 70
    legend_x(f, 20, y, [("shade", "재생한 WAL"), ("box", "보관됐지만 재생 안 함"), ("orange", "보관 전 (잃음)"),
                        ("dot", "복구 목표 시각")])
    legend_x(f, 20, y + 22, [("resp", "버려진 뒤쪽 (재생하지 않음)")])
    y += 22
    f.h = y + 14
    f.save("cx-wal-pitr")


# ---------------------------------------------------------------------------
# RPO와 RTO(보조선 회색 실선)
# ---------------------------------------------------------------------------
def rpo_rto():
    f = Fig(400, 112)
    ya, xa, xb, xc = 44, 90, 200, 330
    flow(f, [(20, ya), (390, ya)])
    f.text(376, ya + 18, "시간", size=12, fill=GREY)
    f.line(xa, ya - 6, xa, ya + 6, sw=1.0)
    f.cross(xb, ya, r=5)
    f.line(xc, ya - 6, xc, ya + 6, sw=1.0)
    f.text(xa, 24, "마지막 보관", size=13)
    f.text(xb, 24, "장애", size=13)
    f.text(xc, 24, "복구 완료", size=13)
    for x in (xa, xb, xc):
        gline(f, x, ya + 8, x, 88)
    dim(f, xa, xb, 82, "RPO", size=13)
    dim(f, xb, xc, 82, "RTO", size=13)
    f.text((xa + xb) / 2, 104, "데이터 손실", size=12, fill=GREY)
    f.text((xb + xc) / 2, 104, "서비스 중단", size=12, fill=GREY)
    f.save("cx-rpo-rto")


# ---------------------------------------------------------------------------
# 관측의 세 갈래
# ---------------------------------------------------------------------------
def observability():
    f = Fig(W, 212)
    node(f, 40, 30, 90, 124, "서버")
    cyl(f, 220, 28, 100, 48, "지표 저장소")
    cyl(f, 220, 108, 100, 48, "로그 저장소")
    node(f, 380, 30, 90, 44, "규칙 평가")
    node(f, 530, 30, 100, 44, "알림 관리", "묶기 · 억제")
    actor(f, 710, 32, 90, 40, "수신자")
    node(f, 380, 110, 90, 44, "대시보드")
    flow(f, [(130, 66), (220, 66)])
    f.label(175, 84, "지표", size=12)
    conn(f, [(220, 46), (130, 46)])
    f.label(175, 36, "15초마다 연결", size=12)
    flow(f, [(130, 132), (220, 132)], "로그", at=(175, 124))
    flow(f, [(320, 44), (380, 44)])
    flow(f, [(470, 52), (530, 52)], "알림", at=(500, 44))
    flow(f, [(630, 52), (710, 52)], "통지", at=(670, 44))
    flow(f, [(320, 62), (350, 62), (350, 122), (380, 122)])
    flow(f, [(320, 140), (380, 140)])
    legend_x(f, 40, 196, [("solid", "데이터 · 조회 결과가 가는 쪽"), ("conn", "연결을 거는 쪽 (지표는 저장소가 가져감)")])
    f.save("cx-observability")


# ---------------------------------------------------------------------------
# 알림 한 건의 ①~⑧과 시간축, 억제
# ---------------------------------------------------------------------------
STEPS = [("①", "지표 갱신", "장애가 값에"), ("②", "수집", "15초마다"), ("③", "평가", "15초마다"),
         ("④", "질의 지연", "30 → 5초"), ("⑤", "for 대기", "규칙마다"), ("⑥", "발생", "firing"),
         ("⑦", "묶음 대기", "10 → 20초"), ("⑧", "통지", "파일에 기록")]


def alert_timeline():
    f = Fig(W, 900)
    # (a) 여덟 단계
    bw, gap, x0 = 88, 14, 10
    y = 40
    groups = [(0, 1, "지표 저장소 (VictoriaMetrics)"), (2, 5, "규칙 평가 (vmalert)"), (6, 7, "알림 관리 (Alertmanager)")]
    for a, b, name in groups:
        xa, xb = x0 + a * (bw + gap), x0 + b * (bw + gap) + bw
        f.line(xa, y - 10, xb, y - 10, sw=1.0, stroke=GREY)
        f.line(xa, y - 10, xa, y - 4, sw=1.0, stroke=GREY)
        f.line(xb, y - 10, xb, y - 4, sw=1.0, stroke=GREY)
        f.text((xa + xb) / 2, y - 16, name, size=12, fill=GREY)
    for i, (num, name, val) in enumerate(STEPS):
        x = x0 + i * (bw + gap)
        changed = "→" in val
        if changed:
            cbox(f, x, y, bw, 54, TEAL)
        else:
            node(f, x, y, bw, 54)
        two(f, x + bw / 2, y + 27, f"{num} {name}", val, size=12)
        if i:
            flow(f, [(x - gap, y + 27), (x, y + 27)])
    f.text(W / 2, y + 80, "A → B: 기준선(개선 전) → 지금. 청록은 알림 개선(4.7절)에서 바꾼 단계", size=12, fill=GREY)
    f.text(W / 2, y + 98, "⑤ for 예: 웹 상태 점검 실패 30초(그대로), DB 정지 30 → 15초", size=12, fill=GREY)
    sub(f, W / 2, y + 128, "a", "알림 한 건이 거치는 여덟 단계")

    # (b) 시간축(지금 설정으로 그린 예)
    top = 214
    X0, X1, T = 190, 790, 85
    sx = lambda s: X0 + s * (X1 - X0) / T
    names = ["장애", "② 수집 (15초마다)", "③ 평가 (15초마다)", "⑤ ⑥ 알림 상태", "⑦ 알림 관리", "⑧ 사람에게"]
    ys = [top, top + 40, top + 84, top + 140, top + 196, top + 240]
    for name, yy in zip(names, ys):
        f.text(20, yy + 4.5, name, size=13, anchor="start")
        gline(f, X0, yy, X1, yy, sw=0.5)
    f.cross(sx(0), ys[0], r=6)
    f.label(sx(0) + 70, ys[0] + 5, "웹 서버 응답 없음", size=12)
    for s in (7, 22, 37, 52, 67, 82):
        f.line(sx(s), ys[1] - 7, sx(s), ys[1] + 7, sw=1.4)
    f.label(sx(7) + 2, ys[1] - 12, "① 점검 실패가 값에", size=12)
    for s in (10, 25, 40, 55, 70):
        f.line(sx(s), ys[2] - 7, sx(s), ys[2] + 7, sw=1.4)
    # ④ 질의 지연: 25초의 평가는 20초까지의 값만 본다
    f.line(sx(20), ys[2] + 14, sx(25), ys[2] + 14, sw=1.0)
    f.line(sx(20), ys[2] + 9, sx(20), ys[2] + 19, sw=1.0)
    f.text(sx(25) + 8, ys[2] + 30, "④ 25초의 평가는 20초까지의 값을 봄 (5초 전)", size=12, anchor="start")
    f.text(sx(10), ys[2] - 14, "아직 못 봄", size=12, fill=GREY)
    sy = ys[3]
    f.rect(sx(0), sy - 13, sx(25) - sx(0), 26, rx=0, sw=1.0)
    f.text((sx(0) + sx(25)) / 2, sy + 4.5, "정상", size=12)
    f.rect(sx(25), sy - 13, sx(55) - sx(25), 26, rx=0, sw=1.0)
    f.text((sx(25) + sx(55)) / 2, sy + 4.5, "⑤ pending · for 30초", size=12)
    f.rect(sx(55), sy - 13, sx(85) - sx(55), 26, rx=0, sw=1.0, fill=FILL)
    f.text((sx(55) + sx(85)) / 2, sy + 4.5, "⑥ firing · 발생", size=12)
    flow(f, [(sx(25), ys[2] + 8), (sx(25), sy - 13)])
    flow(f, [(sx(55), sy + 13), (sx(55), ys[4] - 13)])
    ay = ys[4]
    f.rect(sx(55), ay - 13, sx(75) - sx(55), 26, rx=0, sw=1.0)
    f.text((sx(55) + sx(75)) / 2, ay + 4.5, "⑦ 묶음 대기 20초", size=12)
    flow(f, [(sx(75), ay + 13), (sx(75), ys[5] - 6)])
    f.dot(sx(75), ys[5], r=6, sw=1.0, fill=INK)
    f.label(sx(75) + 40, ys[5] + 5, "⑧ 통지", size=12)
    ty = ys[5] + 30
    f.line(X0, ty, X1, ty, sw=1.0)
    for s in range(0, T + 1, 10):
        f.line(sx(s), ty, sx(s), ty + 5, sw=1.0)
        f.text(sx(s), ty + 19, str(s), size=12)
    f.text((X0 + X1) / 2, ty + 38, "장애부터 흐른 초 (지금 설정으로 그린 예, 측정 아님)", size=12, fill=GREY)
    sub(f, W / 2, ty + 66, "b", "웹 상태 점검 실패 규칙 한 건의 시간축")

    # (c) 억제
    y0 = ty + 120
    x0, x1 = 300, 780
    sx2 = lambda s: x0 + s * (x1 - x0) / 60
    items = [("원인 알림 · 화재 경보", "DB 정지", True), ("증상 알림 · 연기 감지", "웹 상태 점검 실패", False),
             ("증상 알림 · 연기 감지", "웹 오류율 높음", False)]
    for i, (a, b, cause) in enumerate(items):
        yy = y0 + i * 52
        two(f, 140, yy + 2, a, b)
        f.rect(sx2(5 + 3 * i), yy - 12, sx2(55) - sx2(5 + 3 * i), 24, rx=0, sw=1.0,
               fill=FILL if cause else "#ffffff")
        f.text((sx2(5 + 3 * i) + sx2(55)) / 2, yy + 4.5, "⑥ 발생 · ⑧ 통지함" if cause else "⑥ 발생 · 통지 안 함", size=12)
        if cause:
            f.dot(sx2(55) + 18, yy, r=6, sw=1.0, fill=INK)
        else:
            f.cross(sx2(55) + 18, yy, r=6)
    f.text(sx2(55) + 18, y0 - 22, "통지", size=12)
    sub(f, W / 2, y0 + 3 * 52 - 4, "c", "억제: 원인이 울리는 동안 증상은 통지하지 않는다")
    f.h = y0 + 3 * 52 + 10
    f.save("cx-alert-timeline")


# ---------------------------------------------------------------------------
# 롤링 패치(비운 서버는 회색 채움, 패치를 마친 서버는 청록)
# ---------------------------------------------------------------------------
def rolling_patch():
    f = Fig(400, 214)
    panels = [("a", "평소", ("on", "on")), ("b", "서버 1 패치", ("drain", "on")), ("c", "서버 2 패치", ("done", "drain"))]
    for k, (tag, title, states) in enumerate(panels):
        x0 = 10 + k * 132
        flow(f, [(x0 + 58, 6), (x0 + 58, 28)])
        node(f, x0 + 18, 28, 80, 32, "로드밸런서")
        for j, st in enumerate(states):
            bx = x0 + j * 62
            top = (x0 + 46 + j * 24, 60)
            end = (bx + 27, 96)
            if st == "drain":
                node(f, bx, 96, 54, 44, f"서버 {j + 1}", "패치", shade=True)
                blocked(f, [top, (top[0] + (end[0] - top[0]) * 0.6, top[1] + (end[1] - top[1]) * 0.6)])
            elif st == "done":
                cbox(f, bx, 96, 54, 44, TEAL)
                f.text(bx + 27, 122, f"서버 {j + 1}", size=13)
                flow(f, [top, end])
            else:
                node(f, bx, 96, 54, 44, f"서버 {j + 1}")
                flow(f, [top, end])
        sub(f, x0 + 58, 162, tag, title)
    legend_x(f, 14, 186, [("solid", "요청"), ("blocked", "보내지 않음")])
    legend_x(f, 14, 206, [("shade", "비우고 패치 중"), ("teal", "패치 마침")])
    f.save("cx-rolling-patch")


# ---------------------------------------------------------------------------
# 하는 일과 제품 이름
# ---------------------------------------------------------------------------
def role_names():
    f = Fig(W, 600)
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
    zone(f, 10, y - 18, 800, 180, "백업 (ti-db-1, 모든 VM → ti-backup-1)")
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
    y += 214
    legend_x(f, 20, y, [("solid", "데이터가 가는 쪽"), ("conn", "연결을 거는 쪽 (데이터와 반대일 때)")])
    f.text(560, y, "윗줄 하는 일 · 아랫줄 제품 이름", size=12, anchor="start", fill=GREY)
    f.h = y + 14
    f.save("cx-role-names")


# ---------------------------------------------------------------------------
# 영역별 도구 지도
# ---------------------------------------------------------------------------
def tool_map():
    f = Fig(W, 600)
    BW, BH = 124, 44

    def lane(y, h, title):
        zone(f, 10, y, 800, h, title)

    def chain(y, specs, x0=40, gap=33):
        x, prev = x0, None
        for kind, lines, dashed, bold in specs:
            if kind == "node":
                node(f, x, y, BW, BH, *lines, dashed=dashed)
            elif kind == "cyl":
                cyl(f, x, y - 4, BW, BH + 8, *lines, sw=2.6 if bold else 1.0)
            elif kind == "actor":
                actor(f, x, y, BW, BH, *lines)
            if prev is not None:
                flow(f, [(prev, y + BH / 2), (x, y + BH / 2)])
            prev = x + BW
            x += BW + gap

    lane(10, 86, "① 만들기")
    chain(36, [("node", ["make up"], False, False), ("node", ["Terraform"], False, False),
               ("node", ["cloud-init"], False, False), ("node", ["Ansible"], False, False),
               ("node", ["VM 6대"], False, False)])
    lane(106, 86, "② 요청")
    chain(132, [("actor", ["사용자"], False, False), ("node", ["HAProxy"], False, False),
                ("node", ["Nginx"], False, False), ("node", ["Flask · Gunicorn"], False, False),
                ("cyl", ["PostgreSQL 16"], False, True)])
    lane(202, 86, "③ 백업")
    chain(228, [("cyl", ["DB · /etc"], False, False), ("node", ["WAL-G · Restic"], False, False),
                ("node", ["Ceph RGW", "(S3)"], False, False), ("cyl", ["OSD × 3"], False, False),
                ("node", ["격리 VM 복원"], True, False)])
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
    flow(f, [(164, y1 + BH / 2), (197, y1 + BH / 2)])
    flow(f, [(164, y2 + BH / 2), (197, y2 + BH / 2)])
    flow(f, [(337, y1 + BH / 2), (370, y1 + BH / 2)])
    flow(f, [(470, y1 + BH / 2), (500, y1 + BH / 2)])
    flow(f, [(620, y1 + BH / 2), (650, y1 + BH / 2)])
    flow(f, [(337, y2 + BH / 2), (370, y2 + BH / 2)])
    flow(f, [(337, y1 + 36), (352, y1 + 36), (352, y2 + 10), (370, y2 + 10)])
    lane(454, 86, "⑤ 보안 · 운영 (흐름 없음)")
    for i, s in enumerate(["auditd", "ufw", "Lynis", "AppArmor", "systemd 타이머"]):
        node(f, 40 + i * 157, 480, BW, BH, s)
    legend_x(f, 20, 566, [("solid", "일을 넘김 · 데이터가 가는 쪽"), ("dashbox", "검증 때만 있음"),
                          ("boldbox", "다시 만들 수 없는 데이터")])
    f.h = 580
    f.save("cx-tool-map")


# ---------------------------------------------------------------------------
# 실험 환경(①~④와 호스트 입력의 예외)
# ---------------------------------------------------------------------------
def environment():
    f = Fig(W, 700)
    actor(f, 300, 8, 140, 40, "인터넷")
    zone(f, 10, 70, 800, 540, "호스트 Ubuntu 24.04 · i5-8500 6코어 · RAM 31GB")
    zone(f, 30, 100, 500, 280, "서비스망 ti-svc 192.168.80.0/24 · 운영")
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
        node(f, bx, y, vw, vh, *r, sw=2.6 if r[0].startswith("ti-db") else 1.0)

    zone(f, 560, 100, 230, 280, "격리망 ti-restore 192.168.81.0/24")
    f.text(568, 136, "운영과 떨어진 연습실", size=12, anchor="start", fill=GREY)
    node(f, 572, 210, 206, vh, "ti-restore-* 복원 DB", ".81.10 · 2 vCPU · 4GB", dashed=True)

    # 서비스망은 NAT로 나가기만 한다
    flow(f, [(370, 100), (370, 48)], "NAT 나감", at=(408, 80))
    blocked(f, [(330, 48), (330, 96)])
    # 격리망은 인터넷에도 서비스망에도 닿지 않는다
    blocked(f, [(675, 100), (675, 28), (446, 28)])
    blocked(f, [(572, 234), (545, 234), (545, 156), (515, 156)])

    hx, hy, hw, hh = 270, 420, 280, 84
    node(f, hx, hy, hw, hh)
    two(f, hx + hw / 2, hy + 34, "호스트 (SSH를 건다)", "ssh -R 18080:.80.31:8080")
    f.text(hx + hw / 2, hy + 66, "키 원본 ansible/.secrets/", size=12, fill=GREY)
    # ① 호스트가 복원 VM에 SSH 연결을 건다
    conn(f, [(hx + hw, hy + 74), (760, hy + 74), (760, 258)])
    f.label(760, 300, "① SSH", size=12)
    # ② 복원 VM의 요청이 그 연결을 거꾸로 타고 호스트로
    flow(f, [(610, 258), (610, hy + 14), (hx + hw, hy + 14)])
    f.label(610, 300, "② 요청", size=12)
    # ③ 호스트가 ti-backup-1 :8080 한 곳으로 넘긴다
    flow(f, [(350, hy), (350, 336)])
    f.label(350, 400, "③ 통로: :8080 한 곳", size=12)
    # ④ 백업이 같은 길을 거꾸로 내려온다
    flow(f, [(470, 336), (470, hy)])
    f.label(470, 362, "④ 백업이 내려옴", size=12)
    flow(f, [(hx + hw, hy + 44), (690, hy + 44), (690, 258)])
    f.label(690, 340, "④", size=12)
    # 격리망 → 호스트 입력: 막힘(예외 있음)
    blocked(f, [(590, 380), (590, 404), (557, 404)])
    f.text(hx + hw / 2, hy + 112, "권한: restore 계정 읽기 전용 (쓰기 · 지우기 ✕)", size=12)
    f.text(560, 548, "VM → 호스트 입력: 막힘 (SSH 포함)", size=12, anchor="start")
    f.text(560, 568, "예외: DNS · DHCP · ping · Samba", size=12, anchor="start", fill=ORANGE)
    f.text(560, 588, "12/3 조회 · 접속 시도는 안 함", size=12, anchor="start", fill=GREY)

    y = 640
    legend_x(f, 20, y, [("solid", "요청 · 데이터"), ("conn", "연결을 거는 쪽"), ("blocked", "막힘"),
                        ("dashbox", "검증 때만 있음"), ("boldbox", "다시 만들 수 없는 DB")])
    f.h = y + 14
    f.save("cx-environment")


# ---------------------------------------------------------------------------
# 신뢰 경계(코드로 확인한 권한)
# ---------------------------------------------------------------------------
def trust_boundary():
    f = Fig(W, 640)
    cols = [("DB 백업", "pg-backups", "cyl"), ("설정 파일 백업", "file-backups", "cyl"),
            ("감사 로그", ":9200 · 인증 없음", "cyl"), ("가진 키", "백업을 풀 수 있음", "doc"),
            ("호스트로 들어감", "키 원본이 있는 곳", "node")]
    rows = [
        ("웹 · LB · 관측 VM", "하나를 빼앗김", ["✕", "읽기 · 지우기", "읽기 · 지우기", "Restic 암호", "예외 포트만"]),
        ("DB 서버", "ti-db-1을 빼앗김", ["읽기 · 지우기", "읽기 · 지우기", "읽기 · 지우기", "WAL-G · Restic", "예외 포트만"]),
        ("복원 VM", "검증 중에 빼앗김", ["읽기만", "✕", "✕", "WAL-G 키", "예외 포트만"]),
        ("호스트", "ansible/.secrets/", ["전부", "전부", "전부", "모든 키의 원본", "—"]),
    ]
    lx, lw = 10, 150
    cx0, cw = 168, 128
    hh, rh = 74, 56
    for j, (a, b, kind) in enumerate(cols):
        x = cx0 + j * cw + 6
        if kind == "cyl":
            cyl(f, x, 8, cw - 12, 60)
            two(f, x + (cw - 12) / 2, 42, a, b)
        elif kind == "doc":
            doc(f, x, 12, cw - 12, 52)
            two(f, x + (cw - 12) / 2, 38, a, b)
        else:
            node(f, x, 12, cw - 12, 52)
            two(f, x + (cw - 12) / 2, 38, a, b)
    y = hh + 10
    right = cx0 + len(cols) * cw
    f.line(lx, y, right, y, sw=1.0)
    for name, cond, cells in rows:
        node(f, lx, y + 6, lw, rh - 12)
        two(f, lx + lw / 2, y + rh / 2, name, cond)
        for j, s in enumerate(cells):
            cx = cx0 + j * cw + cw / 2
            if s == "✕":
                f.cross(cx, y + rh / 2, r=6)
            elif s == "—":
                f.text(cx, y + rh / 2 + 4.5, s, size=12, fill=GREY)
            else:
                risky = ("지우기" in s or s == "전부") and j < 3 or s == "예외 포트만"
                w = min(cw - 10, tw(s, 12) + 16)
                if risky:
                    cbox(f, cx - w / 2, y + rh / 2 - 13, w, 26, ORANGE)
                else:
                    f.rect(cx - w / 2, y + rh / 2 - 13, w, 26, rx=0, sw=1.0)
                f.text(cx, y + rh / 2 + 4.5, s, size=12)
        y += rh
        f.line(lx, y, right, y, sw=0.5, stroke=GREY)
    for j in range(len(cols) + 1):
        f.line(cx0 + j * cw, hh + 10, cx0 + j * cw, y, sw=0.5, stroke=GREY)
    # 웹 VM의 DB 백업 칸이 ✕인 이유와 설정 파일 백업의 공유를 칸 아래에 이름표로
    y += 18
    nx = cx0 + 6
    NH = 74
    doc(f, nx, y, 2 * cw - 12, NH)
    two(f, nx + cw - 6, y + 26, "비밀 파일은 스냅샷 제외", "/etc/wal-g · /etc/restic · /etc/shadow 등")
    f.text(nx + cw - 6, y + 62, "→ 웹 VM은 DB 백업 키를 못 꺼냄", size=12, fill=GREY)
    nx2 = cx0 + 2 * cw + 6
    cbox(f, nx2, y, 2 * cw - 12, NH, ORANGE)
    two(f, nx2 + cw - 6, y + 26, "Restic 계정 · 암호를 모든 VM이 공유", "VM 사이는 분리 안 됨")
    f.text(nx2 + cw - 6, y + 62, "용도 사이(walg ↔ restic)는 분리", size=12, fill=GREY)
    nx3 = cx0 + 4 * cw + 6
    node(f, nx3, y, cw - 12, NH)
    two(f, nx3 + (cw - 12) / 2, y + 26, "예외 포트", "DNS · DHCP")
    f.text(nx3 + (cw - 12) / 2, y + 62, "ping · Samba", size=12, fill=GREY)
    y += NH + 30
    legend_x(f, lx, y, [("orange", "지울 수 있음 · 열린 틈")])
    f.cross(210, y - 4, r=5)
    f.text(224, y, "닿지 않거나 권한 없음", size=12, anchor="start")
    f.text(400, y, "코드의 권한 설정 · 12/3 조회로 판단 · 실제로 지워 보지는 않음", size=12, anchor="start", fill=GREY)
    f.h = y + 14
    f.save("cx-trust-boundary")


FIGS = {
    "cx-arrow-legend": arrow_legend,
    "cx-questions": questions,
    "cx-results": results,
    "cx-area-map": area_map,
    "cx-job-mapping": job_mapping,
    "cx-tool-scope": tool_scope,
    "cx-concept-map": concept_map,
    "cx-virtualization": virtualization,
    "cx-ssh-reverse": ssh_reverse,
    "cx-iac": iac,
    "cx-config-load": config_load,
    "cx-wal-life": wal_life,
    "cx-wal-pitr": wal_pitr,
    "cx-rpo-rto": rpo_rto,
    "cx-observability": observability,
    "cx-alert-timeline": alert_timeline,
    "cx-rolling-patch": rolling_patch,
    "cx-role-names": role_names,
    "cx-tool-map": tool_map,
    "cx-environment": environment,
    "cx-trust-boundary": trust_boundary,
}
