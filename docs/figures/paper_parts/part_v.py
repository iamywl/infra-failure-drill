"""논문용 그림: 학부생 검토(1회차) 반영. 앞부분(초록~2.3절)의 개념 그림과 다시 그린 요약 그림.

그림 이름은 모두 cv-로 시작한다.
- cv-arrow-legend    문서 전체의 화살표·모양 약속
- cv-questions       질문 6 → 답 6 (1장 맨 앞)
- cv-results         여섯 질문의 측정값(기준선 포함, bg-results를 다시 그림)
- cv-area-map        일곱 영역 × 문제(3장)/설계(4장)/결과(5장)
- cv-job-mapping     공고 업무와 근거(bg-job-mapping에 작은 점 범례를 더함)
- cv-net-basics      네트워크 기초(주소, 포트, NAT, 127.0.0.1, 터널)
- cv-ssh-reverse     SSH 앞으로 전달(-L)과 거꾸로 전달(-R)
- cv-wal-life        WAL의 일생과 장애 때 잃는 구간
- cv-alert-timeline  알림 한 건의 시간축과 억제
- cv-role-names      하는 일(일반 이름)과 제품 이름
- cv-environment     실험 환경(bg-environment에 연결 방향 ①②③을 더함)
- cv-trust-boundary  공격자가 있는 곳별로 닿는 자산

측정값은 paper.md 5장과 부록 C의 값을 옮긴 것이다. 복구 검증 횟수만은 결과 파일에서 직접 센다
(docs/reports/restore-verify/의 정상 실행 가운데 run_id가 RESTORE_CUTOFF 이하인 것).
설정값(수집 15초, 평가 15초, group_wait 20초, archive_timeout 10초)은 ansible/과 observability/에서 옮겼다.
"""
import json
import math
import re
import statistics
from pathlib import Path

import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, cyl, actor, doc, diamond, zone, flow, blocked, sub

W = 820
REPO = Path(__file__).resolve().parents[3]
# 복구 검증 횟수의 기준 시각. 발표 자료(docs/slides/gen_slides.js)와 같은 집합을 쓴다.
RESTORE_CUTOFF = "20261203-000936"


def tw(s, size=13):
    return gf.text_width(s, size)


def restore_runs():
    """정상 실행(주입 시험 제외) 가운데 기준 시각 이하의 복구 검증 결과."""
    out = []
    for p in sorted((REPO / "docs" / "reports" / "restore-verify").glob("*.json")):
        if not re.fullmatch(r"\d{8}-\d{6}\.json", p.name):
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("injected_fault") or d["run_id"] > RESTORE_CUTOFF:
            continue
        out.append({
            "t": float(d["timings_seconds"]["restore_start_to_writable"]),
            "count": int(d["reference"]["count"]),
            "ok": all(c["actual"] == c["expected"] for c in d["checks"]),
        })
    return out


def conn(f, pts, label=None, at=None):
    """연결을 거는 방향. 회색 가는 선과 속이 빈 꺾쇠(데이터 화살표와 구별한다)."""
    f._path(pts, False, 1.0, GREY, arrow=False)
    (x1, y1), (x2, y2) = pts[-2], pts[-1]
    a = math.atan2(y2 - y1, x2 - x1)
    for d in (0.5, -0.5):
        f.line(x2, y2, x2 - 10 * math.cos(a + d), y2 - 10 * math.sin(a + d), sw=1.4, stroke=GREY)
    if label:
        f.label(at[0], at[1], label, size=12)


def two(f, cx, cy, top, bottom, size=13):
    """두 줄 이름표. 윗줄은 하는 일(검정), 아랫줄은 제품 이름이나 조건(회색, 작게)."""
    f.text(cx, cy - 4, top, size=size)
    f.text(cx, cy + 14, bottom, size=12, fill=GREY)


def role(f, x, y, w, h, top, bottom, kind="node", dashed=False, shade=False):
    """상자와 두 줄 이름표."""
    if kind == "cyl":
        cyl(f, x, y, w, h, shade=shade)
        two(f, x + w / 2, y + h / 2 + 4, top, bottom)
    elif kind == "doc":
        doc(f, x, y, w, h)
        two(f, x + w / 2, y + h / 2, top, bottom)
    else:
        node(f, x, y, w, h, dashed=dashed, shade=shade)
        two(f, x + w / 2, y + h / 2, top, bottom)


def legend_items(f, x, y, items):
    """범례 한 줄. kind: solid, dashed, bold, conn, blocked, shade, dashbox, dot, hollow."""
    for kind, text in items:
        if kind == "shade":
            f.rect(x, y - 11, 22, 13, rx=0, sw=1.0, fill=FILL)
        elif kind == "dashbox":
            f.rect(x, y - 11, 22, 13, rx=0, sw=1.0, dashed=True)
        elif kind == "dot":
            f.dot(x + 10, y - 4, r=4, sw=1.0, fill=INK)
        elif kind == "hollow":
            f.dot(x + 10, y - 4, r=4, sw=1.0)
        elif kind == "blocked":
            f._path([(x, y - 4), (x + 16, y - 4)], True, 1.0, INK, arrow=False)
            f.cross(x + 20, y - 4, r=4)
        elif kind == "conn":
            conn(f, [(x, y - 4), (x + 24, y - 4)])
        elif kind == "vdash":
            f.line(x + 10, y - 12, x + 10, y + 2, dashed=True, sw=1.2)
        else:
            f._path([(x, y - 4), (x + 24, y - 4)], kind == "dashed", 2.4 if kind == "bold" else 1.0, INK, arrow=True)
        f.text(x + 30, y, text, size=12, anchor="start")
        x += 30 + tw(text, 12) + 22


# ---------------------------------------------------------------------------
# 문서 전체의 화살표·모양 약속
# ---------------------------------------------------------------------------
def arrow_legend():
    f = Fig(W, 600)
    rows = [
        ("solid", "데이터 · 요청이 가는 방향"),
        ("dashed", "주기적으로 가져가기 · 관리 명령 (화살촉은 데이터 · 명령이 가는 쪽)"),
        ("conn", "연결을 거는 방향 (데이터 방향과 다를 때만 그린다)"),
        ("bold", "그 그림이 보여 주려는 길"),
        ("blocked", "막힌 길"),
    ]
    y = 24
    for kind, text in rows:
        x0, x1 = 40, 120
        if kind == "conn":
            conn(f, [(x0, y), (x1, y)])
        elif kind == "blocked":
            f._path([(x0, y), (x1 - 8, y)], True, 1.0, INK, arrow=False)
            f.cross(x1 - 4, y, r=5)
        else:
            f._path([(x0, y), (x1, y)], kind == "dashed", 2.4 if kind == "bold" else 1.0, INK, arrow=True)
        f.text(140, y + 4.5, text, size=13, anchor="start")
        y += 30
    f.text(80, y + 4.5, "① ② ③", size=13)
    f.text(140, y + 4.5, "일어나는 순서 (뜻은 캡션에)", size=13, anchor="start")
    y += 30
    sub(f, W / 2, y + 8, "a", "선")

    # (b) 모양
    y += 34
    shapes = [("node", "처리", "프로그램 · VM"), ("cyl", "저장", "DB · 디스크"), ("actor", "바깥", "사람 · 인터넷"),
              ("doc", "파일", "설정 · 기록"), ("zone", "묶음", "호스트 · 망"), ("dash", "잠깐만 있음", "또는 하지 않은 것")]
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
            node(f, x, y, bw, bh, dashed=True)
        f.text(x + bw / 2, y + bh / 2 + 5, a, size=13)
        f.text(x + bw / 2, y + bh + 22, b, size=12, fill=GREY)
        x += bw + gap
    y += bh + 40
    sub(f, W / 2, y + 8, "b", "모양")

    # (c) 예: 지표를 가져가는 경우(데이터 방향과 연결 방향이 반대)
    y += 36
    node(f, 150, y + 14, 150, 48)
    two(f, 225, y + 38, "서버", "지표를 내놓음")
    cyl(f, 520, y + 10, 150, 56)
    two(f, 595, y + 42, "지표 저장소", "15초마다 가져감")
    flow(f, [(300, y + 50), (520, y + 50)], dashed=True)
    f.label(410, y + 68, "데이터: 서버 → 저장소", size=12)
    conn(f, [(520, y + 24), (300, y + 24)])
    f.label(410, y + 18, "연결: 저장소가 건다", size=12)
    y += 92
    sub(f, W / 2, y + 8, "c", "예: 지표 가져가기")
    f.h = y + 20
    f.save("cv-arrow-legend")


# ---------------------------------------------------------------------------
# 질문 6 → 답 6
# ---------------------------------------------------------------------------
def questions():
    runs = restore_runs()
    n, ok = len(runs), sum(r["ok"] for r in runs)
    rows = [
        ("백업으로 정말 복구되나?", f"{ok} / {n}회 통과",
         "6개 항목 모두 일치 · 12/3 00:09까지의 정상 실행"),
        ("디스크를 잃으면 얼마나 잃고 멈추나?", "잃음 2.3~8.9초어치 · 멈춤 12.2~13.6초",
         "보내는 주기 10초 설정 · 6회 · 사람이 알아채는 시간 제외"),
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
    for i, (q, a, c) in enumerate(rows):
        actor(f, qx, y, qw, h)
        f.text(qx + qw / 2, y + h / 2 + 5, q, size=13)
        flow(f, [(qx + qw, y + h / 2), (ax, y + h / 2)])
        node(f, ax, y, aw, h)
        two(f, ax + aw / 2, y + h / 2, a, c)
        y += h + gap
    f.h = y + 2
    f.save("cv-questions")


# ---------------------------------------------------------------------------
# 여섯 질문의 측정값(기준선 포함)
# ---------------------------------------------------------------------------
def _axis(f, x0, x1, y, vmax, step, title):
    f.line(x0, y, x1, y, sw=1.0)
    v = 0
    while v <= vmax + 1e-9:
        x = x0 + v * (x1 - x0) / vmax
        f.line(x, y, x, y + 5, sw=1.0)
        f.text(x, y + 19, str(v), size=12)
        v += step
    f.text((x0 + x1) / 2, y + 38, title, size=13)


def results():
    runs = restore_runs()
    t = [r["t"] for r in runs]
    n, ok = len(runs), sum(r["ok"] for r in runs)
    f = Fig(W, 760)
    LX = 20
    # (a) 시간
    rows = [
        (f"복원에 걸린 시간 ({n}회)", min(t), round(statistics.median(t), 1), max(t), None, False),
        ("잃은 데이터 · 주기 60초 (4회)", 2.7, 32.5, 52.0, 60, False),
        ("잃은 데이터 · 주기 10초 (6회)", 2.3, 4.8, 8.9, 10, False),
        ("멈춘 시간 · 주기 60초 (4회)", 11.5, 12.3, 12.7, None, True),
        ("멈춘 시간 · 주기 10초 (6회)", 12.2, 12.9, 13.6, None, True),
    ]
    x0, x1, top, rh = 250, 740, 16, 30
    vmax = 70
    sx = lambda v: x0 + v * (x1 - x0) / vmax
    for i, (name, lo, med, hi, base, human) in enumerate(rows):
        cy = top + i * rh + rh / 2
        f.text(LX, cy + 4.5, name, size=13, anchor="start")
        f.rect(sx(lo), cy - 6, sx(hi) - sx(lo), 12, rx=0, sw=1.0, fill=FILL)
        f.line(sx(med), cy - 9, sx(med), cy + 9, sw=2.0)
        label = f"{lo}–{hi}"
        lx = sx(hi) + 6
        if human:
            # 사람이 알아채고 판단하는 시간은 재지 않았다. 막대 뒤에 끝이 열린 점선 상자로 둔다
            f.rect(sx(hi), cy - 6, 46, 12, rx=0, sw=1.0, dashed=True)
            lx = sx(hi) + 52
            label += " + 사람의 감지 · 판단 (미측정)"
        if base:
            # 설정한 보내는 주기를 같은 축에 세로 점선으로 둔다
            f.line(sx(base), cy - 12, sx(base), cy + 12, dashed=True, sw=1.4)
            lx = max(lx, sx(base) + 8)
            label += f" (설정 {base}초 안)"
        f.text(lx, cy + 4, label, size=12, anchor="start")
    ay = top + len(rows) * rh + 4
    f.line(x0, top, x0, ay, sw=1.0)
    _axis(f, x0, x1, ay, vmax, 10, "초")
    legend_items(f, 120, ay + 62, [("shade", "최소–최대"), ("vdash", "설정한 보내는 주기"),
                                    ("dashbox", "재지 않은 시간")])
    f.line(110 - 0, ay + 52, 110, ay + 64, sw=2.0)
    f.text(70, ay + 62, "중앙값", size=12, anchor="middle")
    sub(f, W / 2, ay + 90, "a", "걸린 시간과 잃은 시간")

    # (b) 확인한 것 가운데 된 것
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
    sub(f, W / 2, ay2 + 64, "b", "확인한 것 가운데 된 것")

    # (c) 발생 통지 수, (d) 패치 중 실패한 요청의 비율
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
    sub(f, (LX + x1) / 2, ay3 + 64, "c", "알림이 너무 많지 않나")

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
    sub(f, (410 + x1) / 2, ay3 + 64, "d", "패치 중에 요청이 실패하나")
    f.h = ay3 + 80
    f.save("cv-results")


# ---------------------------------------------------------------------------
# 일곱 영역 × 문제(3장)/설계(4장)/결과(5장)
# ---------------------------------------------------------------------------
def area_map():
    areas = ["프로비저닝", "백업", "복구 검증 · 장애 주입", "관측성", "알림 개선", "하드닝 · 드리프트 점검", "롤링 패치"]
    cols = [("문제", "3장"), ("설계", "4장"), ("결과", "5장")]
    nx, cx0, cw, gap = 20, 250, 140, 54
    bh, rh = 30, 40
    f = Fig(W, 600)
    for j, (a, b) in enumerate(cols):
        cx = cx0 + j * (cw + gap) + cw / 2
        f.text(cx, 22, f"{a} ({b})", size=13)
    y = 40
    # 모든 영역에 걸친 앞부분
    f.text(nx, y + bh / 2 + 4.5, "공통 (앞)", size=13, anchor="start", fill=GREY)
    common = ["3장 첫머리", "4.1 망 · 4.2 구조", "5.1 방법 · 5.2 시나리오"]
    for j, s in enumerate(common):
        node(f, cx0 + j * (cw + gap), y, cw, bh, s, dashed=True)
    y += rh + 6
    for i, name in enumerate(areas):
        f.text(nx, y + bh / 2 + 4.5, f"{'①②③④⑤⑥⑦'[i]} {name}", size=13, anchor="start")
        secs = [f"3.{i + 1}", f"4.{i + 3}", f"5.{i + 3}"]
        for j, s in enumerate(secs):
            x = cx0 + j * (cw + gap)
            node(f, x, y, cw, bh, s)
            if j:
                flow(f, [(x - gap, y + bh / 2), (x, y + bh / 2)])
        y += rh
    y += 6
    f.text(nx, y + bh / 2 + 4.5, "공통 (뒤)", size=13, anchor="start", fill=GREY)
    node(f, cx0 + 2 * (cw + gap), y, cw, bh, "5.10 · 5.11 감사", dashed=True)
    node(f, cx0, y, cw + gap + cw, bh, "6장 논의 · 7장 결론", dashed=True)
    y += bh + 24
    legend_items(f, nx, y, [("solid", "한 영역을 따라 읽는 순서")])
    f.rect(260, y - 11, 22, 13, rx=0, sw=1.0, dashed=True)
    f.text(290, y, "모든 영역에 걸친 절", size=12, anchor="start")
    f.h = y + 12
    f.save("cv-area-map")


# ---------------------------------------------------------------------------
# 공고의 업무와 이 프로젝트의 근거(1.1절). 작은 점에 범례를 단다
# ---------------------------------------------------------------------------
def job_mapping():
    cols = [("4.3", "구성"), ("4.4", "백업"), ("4.5", "복구"), ("4.6", "관측"), ("4.7", "알림"),
            ("4.8", "하드닝"), ("4.9", "패치"), ("문제", "기록"), ("실험", "기록")]
    groups = [
        ("업무 1. 안정 운영과 데이터 보호", [
            ("점검 · 패치 · 보안 설정", {0, 5, 6}),
            ("백업 · 복구 검증 · 원인 분석", {1, 2, 7}),
            ("이상 징후 · 재발 방지", {3, 7}),
            ("재해 복구 · 범위별 훈련", {1, 2, 8}),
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
               "사이트 단위 DR", "며칠 이상 운영", "여럿의 협업"]
    cx0, cw = 330, 52
    rh, gh = 26, 24
    f = Fig(W, 640)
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
    f.dot(26, y - 4, r=6, sw=1.0, fill=INK)
    f.text(40, y, "근거 있음", size=12, anchor="start")
    f.dot(126, y - 4, r=2, sw=0.6, fill=GREY)
    f.text(136, y, "근거 없음", size=12, anchor="start")
    f.rect(222, y - 12, 22, 14, rx=0, sw=1.0, dashed=True)
    f.text(252, y, "다루지 않음", size=12, anchor="start")
    f.text(350, y, "열: 4장의 절 · 트러블슈팅 기록 · 실험 원자료", size=12, anchor="start", fill=GREY)
    f.h = y + 14
    f.save("cv-job-mapping")


# ---------------------------------------------------------------------------
# 네트워크 기초
# ---------------------------------------------------------------------------
def net_basics():
    f = Fig(W, 560)
    # (a) 주소와 포트: 건물과 방
    zone(f, 120, 20, 270, 150, "주소 192.168.80.31")
    rooms = [(":22", "SSH"), (":8080", "S3"), (":9100", "지표")]
    for i, (p, s) in enumerate(rooms):
        x = 138 + i * 82
        node(f, x, 70, 72, 52)
        two(f, x + 36, 96, p, s)
    flow(f, [(20, 140), (256, 140), (256, 122)])
    f.label(70, 134, "…31:8080", size=12)
    f.text(320, 160, "건물 = 주소, 방 = 포트", size=12, fill=GREY)
    sub(f, 205, 196, "a", "주소와 포트")

    # (b) NAT: 나가기만 하는 정문
    zone(f, 440, 20, 190, 150, "서비스망")
    node(f, 455, 80, 80, 40, "VM")
    node(f, 570, 68, 120, 64)
    two(f, 630, 100, "NAT", "나가기만 하는 문")
    actor(f, 726, 75, 88, 50, "인터넷")
    flow(f, [(535, 100), (570, 100)])
    flow(f, [(690, 88), (726, 88)])
    f.label(708, 80, "나감", size=12)
    blocked(f, [(726, 112), (694, 112)])
    f.label(712, 132, "들어옴", size=12)
    sub(f, 620, 196, "b", "NAT")

    # (c) 127.0.0.1: 자기 자신
    y0 = 230
    zone(f, 40, y0, 330, 150, "VM 한 대")
    node(f, 60, y0 + 60, 110, 44, "프로그램")
    node(f, 240, y0 + 60, 110, 44)
    two(f, 295, y0 + 82, "127.0.0.1", "자기 자신의 문")
    flow(f, [(170, y0 + 82), (240, y0 + 82)])
    f.text(205, y0 + 134, "밖으로 나가지 않음", size=12, fill=GREY)
    sub(f, 205, y0 + 176, "c", "127.0.0.1")

    # (d) 터널: 벽을 지나는 전용 통로
    zone(f, 430, y0, 140, 150, "격리망")
    zone(f, 670, y0, 140, 150, "서비스망")
    node(f, 450, y0 + 40, 100, 36, "VM A")
    node(f, 690, y0 + 40, 100, 36, "VM B")
    blocked(f, [(550, y0 + 58), (684, y0 + 58)])
    f.label(617, y0 + 52, "직접", size=12)
    # 터널: 두 줄 관
    ty = y0 + 112
    f.line(500, ty - 9, 740, ty - 9, sw=1.0)
    f.line(500, ty + 9, 740, ty + 9, sw=1.0)
    flow(f, [(500, ty), (740, ty)])
    f.line(500, y0 + 76, 500, ty - 9, sw=1.0)
    f.line(740, ty - 9, 740, y0 + 76, sw=1.0)
    f.label(620, ty + 30, "전용 통로 한 줄", size=12)
    sub(f, 620, y0 + 176, "d", "터널")
    f.h = y0 + 190
    f.save("cv-net-basics")


# ---------------------------------------------------------------------------
# SSH 앞으로 전달(-L)과 거꾸로 전달(-R)
# ---------------------------------------------------------------------------
def ssh_reverse():
    f = Fig(W, 560)

    def tube(xa, xb, y):
        f.line(xa, y - 11, xb, y - 11, sw=1.0)
        f.line(xa, y + 11, xb, y + 11, sw=1.0)

    # (a) -L: 입구가 SSH를 거는 쪽에 생긴다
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
    sub(f, W / 2, y + 124, "a", "ssh -L: 입구가 거는 쪽에, 데이터도 같은 방향")

    # (b) -R: 입구가 SSH를 받는 쪽에 생긴다(이 프로젝트)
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
    flow(f, [(254, y + 52), (400, y + 52)], sw=2.4)
    f.label(327, y + 84, "② 그 연결을 거꾸로 탐", size=12)
    conn(f, [(400, y + 8), (273, y + 8)])
    f.label(336, y + 2, "① SSH 접속", size=12)
    cyl(f, 640, y + 20, 150, 64)
    two(f, 715, y + 56, "S3 창구", "ti-backup-1 :8080")
    flow(f, [(560, y + 52), (640, y + 52)], sw=2.4)
    f.label(600, y + 44, "③", size=13)
    sub(f, W / 2, y + 140, "b", "ssh -R: 입구가 받는 쪽에, 데이터는 거꾸로")
    y += 172
    legend_items(f, 20, y, [("solid", "데이터"), ("bold", "복구 검증의 길"), ("conn", "연결을 거는 방향")])
    f.line(500, y - 15, 524, y - 15, sw=1.0)
    f.line(500, y + 3, 524, y + 3, sw=1.0)
    f.text(532, y, "SSH 연결 (관)", size=12, anchor="start")
    f.h = y + 14
    f.save("cv-ssh-reverse")


# ---------------------------------------------------------------------------
# WAL의 일생과 장애 때 잃는 구간
# ---------------------------------------------------------------------------
def wal_life():
    f = Fig(W, 760)
    # (a) 기록에서 보관까지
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
    # 체크포인트: 메모리의 바뀐 내용을 나중에 몰아서 데이터 파일에
    cyl(f, 146, y + 110, 104, 56)
    two(f, 198, y + 142, "데이터 파일", "DB 본문")
    flow(f, [(198, y + 60), (198, y + 110)], dashed=True)
    f.label(198, y + 90, "④ 체크포인트", size=12)
    f.text(380, y + 130, "① 커밋 = 디스크의 WAL 파일에 적힘", size=12, anchor="start", fill=GREY)
    f.text(380, y + 150, "④ 나중에 몰아서 반영", size=12, anchor="start", fill=GREY)
    sub(f, W / 2, y + 210, "a", "기록에서 보관까지")

    # 가계부 비유
    y += 236
    f.text(20, y + 21, "가계부 비유", size=12, anchor="start", fill=GREY)
    tags = [("한 줄씩 먼저 적기", "= WAL"), ("다 쓴 장은 금고로", "= 전환 · 보관"), ("장부 정리는 나중에", "= 체크포인트")]
    x = 120
    for a, b in tags:
        node(f, x, y, 210, 40)
        two(f, x + 105, y + 20, a, b)
        x += 228
    y += 70

    # (b) 장애 때 잃는 구간
    x0, x1 = 70, 700
    T = 34
    sx = lambda s: x0 + s * (x1 - x0) / T
    ay = y + 96
    f.line(x0, ay, x1 + 30, ay, sw=1.0)
    f._path([(x1 + 20, ay), (x1 + 40, ay)], False, 1.0, INK, arrow=True)
    f.text(x1 + 46, ay + 4, "시간", size=12, anchor="start", fill=GREY)
    for s in (0, 10, 20, 30):
        f.line(sx(s), ay - 70, sx(s), ay + 6, dashed=True, sw=1.0)
        f.text(sx(s), ay + 22, f"{s}초", size=12)
        f.text(sx(s), ay - 76, "전환·보관", size=12, fill=GREY)
    fail = 27
    # 보관 전 구간
    f.rect(sx(20), ay - 52, sx(fail) - sx(20), 40, rx=0, sw=1.0, dashed=True)
    for s in (1.5, 3.5, 6, 8, 11, 13.5, 16, 18.5, 21.5, 23, 25.5):
        f.dot(sx(s), ay - 32, r=4.5, sw=1.0, fill=INK if s < 20 else "#ffffff")
    f.cross(sx(fail), ay - 32, r=7)
    f.text(sx(fail) + 10, ay - 28, "장애", size=13, anchor="start")
    # 손실 상한 괄호
    by = ay + 44
    f.line(sx(20), by, sx(30), by, sw=1.0)
    f.line(sx(20), by - 5, sx(20), by + 5, sw=1.0)
    f.line(sx(30), by - 5, sx(30), by + 5, sw=1.0)
    f.text(sx(25), by + 20, "잃을 수 있는 최대 ≈ 보내는 주기 10초", size=12)
    f.text(sx(23.5), ay - 58, "잃음", size=12)
    sub(f, W / 2, by + 50, "b", "커밋됐지만 아직 보관 전인 주문은 장애에 잃는다")
    y = by + 84
    legend_items(f, 20, y, [("dot", "보관된 주문"), ("hollow", "커밋됐지만 보관 전"), ("dashbox", "잃는 구간"),
                            ("dashed", "체크포인트(나중에 반영)")])
    f.h = y + 14
    f.save("cv-wal-life")


# ---------------------------------------------------------------------------
# 알림 한 건의 시간축과 억제
# ---------------------------------------------------------------------------
def alert_timeline():
    f = Fig(W, 640)
    x0, x1, T = 190, 780, 80
    sx = lambda s: x0 + s * (x1 - x0) / T
    rows = ["장애", "수집 (15초마다)", "규칙 평가 (15초마다)", "알림 상태", "알림 관리", "사람에게"]
    ys = [30, 66, 102, 146, 196, 240]
    for name, y in zip(rows, ys):
        f.text(20, y + 4.5, name, size=13, anchor="start")
        f.line(x0, y, x1, y, sw=0.5, stroke=GREY)
    f.cross(sx(0), ys[0], r=6)
    f.label(sx(0) + 64, ys[0] + 5, "웹 서버 응답 없음", size=12)
    for s in (7, 22, 37, 52, 67):
        f.line(sx(s), ys[1] - 7, sx(s), ys[1] + 7, sw=1.4)
    for s in (10, 25, 40, 55, 70):
        f.line(sx(s), ys[2] - 7, sx(s), ys[2] + 7, sw=1.4)
    # 상태 띠
    sy = ys[3]
    f.rect(sx(0), sy - 13, sx(10) - sx(0), 26, rx=0, sw=1.0)
    f.text((sx(0) + sx(10)) / 2, sy + 4.5, "정상", size=12)
    f.rect(sx(10), sy - 13, sx(40) - sx(10), 26, rx=0, sw=1.0, dashed=True)
    f.text((sx(10) + sx(40)) / 2, sy + 4.5, "pending · for 30초 대기", size=12)
    f.rect(sx(40), sy - 13, sx(80) - sx(40), 26, rx=0, sw=1.0, fill=FILL)
    f.text((sx(40) + sx(80)) / 2, sy + 4.5, "firing · 발생", size=12)
    flow(f, [(sx(10), ys[2] + 8), (sx(10), sy - 13)])
    f.label(sx(10) - 28, sy - 20, "① 조건 참", size=12)
    flow(f, [(sx(40), sy + 13), (sx(40), ys[4] - 13)])
    f.label(sx(40) - 24, ys[4] - 22, "② 넘김", size=12)
    ay = ys[4]
    f.rect(sx(40), ay - 13, sx(60) - sx(40), 26, rx=0, sw=1.0, dashed=True)
    f.text((sx(40) + sx(60)) / 2, ay + 4.5, "묶음 대기 20초", size=12)
    flow(f, [(sx(60), ay + 13), (sx(60), ys[5] - 6)])
    f.dot(sx(60), ys[5], r=6, sw=1.0, fill=INK)
    f.label(sx(60) + 36, ys[5] + 5, "③ 통지", size=12)
    # 시간축
    ty = 270
    f.line(x0, ty, x1, ty, sw=1.0)
    for s in range(0, T + 1, 10):
        f.line(sx(s), ty, sx(s), ty + 5, sw=1.0)
        f.text(sx(s), ty + 19, str(s), size=12)
    f.text((x0 + x1) / 2, ty + 38, "장애부터 흐른 초 (설정값으로 그린 예, 측정 아님)", size=12, fill=GREY)
    sub(f, W / 2, ty + 66, "a", "알림 한 건이 사람에게 닿기까지")

    # (b) 억제: 화재 경보가 울리는 동안 연기 감지 경보는 묶어 둔다
    y0 = ty + 124
    x0, x1 = 300, 780
    sx2 = lambda s: x0 + s * (x1 - x0) / 60
    items = [("원인 알림 · 화재 경보", "DB 정지", True), ("증상 알림 · 연기 감지", "웹 상태 점검 실패", False),
             ("증상 알림 · 연기 감지", "웹 오류율 높음", False)]
    for i, (a, b, cause) in enumerate(items):
        y = y0 + i * 52
        two(f, 140, y + 2, a, b)
        f.rect(sx2(5 + 3 * i), y - 12, sx2(55) - sx2(5 + 3 * i), 24, rx=0, sw=1.0,
               fill=FILL if cause else "#ffffff", dashed=not cause)
        f.text((sx2(5 + 3 * i) + sx2(55)) / 2, y + 4.5, "발생 · 통지함" if cause else "발생 · 묶어 둠", size=12)
        if cause:
            f.dot(sx2(55) + 18, y, r=6, sw=1.0, fill=INK)
        else:
            f.cross(sx2(55) + 18, y, r=6)
    f.text(sx2(55) + 18, y0 - 22, "통지", size=12)
    sub(f, W / 2, y0 + 3 * 52 - 4, "b", "억제: 원인이 울리는 동안 증상은 묶어 둔다")
    f.h = y0 + 3 * 52 + 10
    f.save("cv-alert-timeline")


# ---------------------------------------------------------------------------
# 하는 일(일반 이름)과 제품 이름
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
    flow(f, [(xs[0] + bw, y + 36), (xs[1], y + 36)], dashed=True)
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
    # 화면은 지표 저장소도 조회한다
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
    legend_items(f, 20, y, [("solid", "데이터"), ("dashed", "주기적으로 가져감"), ("conn", "연결을 거는 방향")])
    f.text(560, y, "윗줄 하는 일 · 아랫줄 제품 이름", size=12, anchor="start", fill=GREY)
    f.h = y + 14
    f.save("cv-role-names")


# ---------------------------------------------------------------------------
# 실험 환경(연결 방향 ①②③과 격리망의 비유)
# ---------------------------------------------------------------------------
def environment():
    f = Fig(W, 620)
    actor(f, 300, 8, 140, 40, "인터넷")
    zone(f, 10, 70, 800, 450, "호스트 Ubuntu 24.04 · i5-8500 6코어 · RAM 31GB")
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
        node(f, bx, y, vw, vh, *r, shade=(r[0].startswith("ti-db")))

    zone(f, 560, 100, 230, 280, "격리망 ti-restore 192.168.81.0/24")
    f.text(568, 136, "운영과 떨어진 연습실", size=12, anchor="start", fill=GREY)
    node(f, 572, 210, 206, vh, "ti-restore-* 복원 DB", ".81.10 · 2 vCPU · 4GB", dashed=True, shade=True)

    flow(f, [(370, 100), (370, 48)], "NAT", at=(395, 80))
    blocked(f, [(675, 100), (675, 28), (446, 28)])
    blocked(f, [(572, 234), (545, 234), (545, 156), (515, 156)])

    # 유일한 길: 호스트가 VM에 SSH를 걸고(①), VM의 입구로 들어간 것이 그 연결을 거꾸로 타고 나와(②) S3로 간다(③)
    hx, hy, hw, hh = 300, 410, 250, 84
    node(f, hx, hy, hw, hh)
    two(f, hx + hw / 2, hy + 34, "호스트 (SSH를 건다)", "ssh -R 18080:.80.31:8080")
    f.text(hx + hw / 2, hy + 64, "격리망에서 호스트로 SSH: 막힘", size=12, fill=GREY)
    conn(f, [(hx + hw, hy + 76), (740, hy + 76), (740, 258)])
    f.label(775, 340, "① SSH", size=12)
    flow(f, [(640, 258), (640, hy + 24), (hx + hw, hy + 24)], sw=2.4)
    f.label(610, 340, "② 127.0.0.1:18080", size=12)
    flow(f, [(403, hy), (403, 336)], sw=2.4)
    f.label(450, 396, "③ :8080 읽기만", size=12)

    y = 552
    legend_items(f, 20, y, [("solid", "데이터"), ("bold", "복구 검증 중에만 있는 유일한 길"), ("conn", "연결을 거는 방향"),
                            ("blocked", "차단")])
    y += 26
    f.rect(20, y - 11, 22, 13, rx=0, sw=1.0, dashed=True)
    f.text(50, y, "검증 때만 있음", size=12, anchor="start")
    f.rect(160, y - 11, 22, 13, rx=0, sw=1.0, fill=FILL)
    f.text(190, y, "DB가 있는 VM", size=12, anchor="start")
    f.h = y + 14
    f.save("cv-environment")


# ---------------------------------------------------------------------------
# 신뢰 경계: 공격자가 있는 곳별로 닿는 자산(코드로 확인한 권한)
# ---------------------------------------------------------------------------
def trust_boundary():
    f = Fig(W, 600)
    cols = [("DB 백업", "S3 · HTTP 평문", "cyl"), ("설정 파일 백업", "S3 · HTTP 평문", "cyl"),
            ("감사 로그", ":9200 · 인증 없음", "cyl"), ("가진 키", "백업을 풀 수 있음", "doc")]
    rows = [
        ("웹 · LB · 관측 VM", "하나를 빼앗김", ["✕", "읽기 · 지우기", "읽기 · 지우기", "Restic 암호"]),
        ("DB 서버", "ti-db-1을 빼앗김", ["읽기 · 지우기", "읽기 · 지우기", "읽기 · 지우기", "WAL-G 키 · Restic 암호"]),
        ("복원 VM", "검증 중에 빼앗김", ["읽기만", "✕", "✕", "WAL-G 키"]),
        ("호스트", "ansible/.secrets/", ["전부", "전부", "전부", "모든 키의 원본"]),
    ]
    lx, lw = 20, 170
    cx0, cw = 210, 150
    hh, rh = 74, 56
    for j, (a, b, kind) in enumerate(cols):
        x = cx0 + j * cw + 10
        if kind == "cyl":
            cyl(f, x, 8, cw - 20, 60)
            two(f, x + (cw - 20) / 2, 42, a, b)
        else:
            doc(f, x, 12, cw - 20, 52)
            two(f, x + (cw - 20) / 2, 38, a, b)
    y = hh + 10
    f.line(lx, y, cx0 + 4 * cw, y, sw=1.0)
    for name, cond, cells in rows:
        node(f, lx, y + 6, lw, rh - 12)
        two(f, lx + lw / 2, y + rh / 2, name, cond)
        for j, s in enumerate(cells):
            cx = cx0 + j * cw + cw / 2
            if s == "✕":
                f.cross(cx, y + rh / 2, r=6)
            else:
                risky = "지우기" in s or s == "전부"
                w = min(cw - 12, tw(s, 12) + 18)
                f.rect(cx - w / 2, y + rh / 2 - 13, w, 26, rx=0, sw=1.0, fill=FILL if risky and j < 3 else "#ffffff")
                f.text(cx, y + rh / 2 + 4.5, s, size=12)
        y += rh
        f.line(lx, y, cx0 + 4 * cw, y, sw=0.5, stroke=GREY)
    for j in range(5):
        f.line(cx0 + j * cw, hh + 10, cx0 + j * cw, y, sw=0.5, stroke=GREY)
    y += 26
    legend_items(f, 20, y, [("shade", "지울 수 있음")])
    f.cross(160, y - 4, r=5)
    f.text(174, y, "닿지 않거나 권한 없음", size=12, anchor="start")
    f.text(360, y, "코드의 권한 설정으로 판단 · 실제로 지워 보지는 않음", size=12, anchor="start", fill=GREY)
    f.h = y + 14
    f.save("cv-trust-boundary")


FIGS = {
    "cv-arrow-legend": arrow_legend,
    "cv-questions": questions,
    "cv-results": results,
    "cv-area-map": area_map,
    "cv-job-mapping": job_mapping,
    "cv-net-basics": net_basics,
    "cv-ssh-reverse": ssh_reverse,
    "cv-wal-life": wal_life,
    "cv-alert-timeline": alert_timeline,
    "cv-role-names": role_names,
    "cv-environment": environment,
    "cv-trust-boundary": trust_boundary,
}
