"""논문용 그림: 학부생 검토(2회차) 반영. 3~5장의 그림을 문서 전체의 선 약속에 맞춘다. 새 그림은 접두어 cy-.

2회차 반영 결정(2026-12-03)의 선 약속:
- 진한 실선 + 채운 화살촉: 데이터·요청이 가는 방향. 차례(①→②)도 이것.
- 회색 실선 + 속 빈 꺾쇠(part_v.conn): 연결을 거는 쪽. 필요한 그림에만.
- 회색 실선 + 채운 화살촉: 응답, 택하지 않은 가지, 멈춤처럼 주된 흐름이 아닌 것(뜻은 범례).
- 점선 + ✕: 막힌 길. 점선 선은 이 뜻 하나로만 쓴다. 단 측정값 그래프의 세로 기준선(설정값·만점)은 점선이다.
- 점선 테두리 상자: 필요할 때만 있는 것(복원 VM 등). "하지 않은 것·문제"는 주황 테두리.
- 굵은 테두리: 다시 만들 수 없는 상태만. 강조용 굵은 테두리는 쓰지 않는다.
- 청록: 통과·해 본 것·해결. 주황: 문제·안 해 본 것·한계.

알림 단계 번호(모든 그림 공통): ① 지표 갱신 ② 수집 ③ 평가 ④ 질의 지연 ⑤ for 대기(pending) ⑥ 발생(firing)
⑦ 묶음 대기(group_wait) ⑧ 통지. 설정값은 "기준선 X → 지금 Y"로 적는다(질의 지연 30초 → 5초, group_wait 10초 → 20초).

이 파일은 같은 이름의 그림을 덮어 그린다(gen_paper_figures.py는 뒤 파일이 앞 파일의 같은 이름을 덮는다).
원래 함수를 부른 뒤 저장 직전에 선 모양만 바꾸는 그림(conform)과, 구조가 달라 다시 그린 그림이 있다.
"""
import json
import math
import re
import sys

import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, cyl, actor, doc, diamond, zone, flow, blocked, sub
from paper_parts import (part_a, part_b, part_c, part_d, part_e, part_g, part_i, part_j, part_k, part_m, part_n,
                         part_o, part_v, part_w)

W = 820
W1 = 400
ORANGE = "#D9480F"
TEAL = "#0F766E"
LIGHT = "#b8b8b8"
conn = part_v.conn


def tw(s, size=13):
    return gf.text_width(s, size)


# ---------------------------------------------------------------------------
# 노드 수준 도구
# ---------------------------------------------------------------------------
def _restyle(fn, stem, mutate, grow=0):
    """원래 그림 함수를 부르고, 저장 직전에 mutate(f)로 고친 뒤 stem 이름으로 저장한다."""
    orig = Fig.save

    def save(self, name):
        self.h += grow
        mutate(self)
        orig(self, stem)

    Fig.save = save
    try:
        fn()
    finally:
        Fig.save = orig


def _vecs(f):
    return [n for n in f.nodes if n.get("type") == "vector" and "points" in n]


def _crosses(f):
    """✕ 표시의 가운데 좌표. cross()는 굵기 2인 대각선 두 개다."""
    out = []
    for n in _vecs(f):
        p = n["points"]
        if len(p) == 2 and n["props"].get("strokeWeight") == 2 and abs(abs(p[1][0] - p[0][0]) - abs(p[1][1] - p[0][1])) < 0.01:
            out.append(((p[0][0] + p[1][0]) / 2, (p[0][1] + p[1][1]) / 2))
    return out


def _ends_at_cross(n, centers, tol=6.5):
    x, y = n["points"][-1]
    return any(abs(x - cx) < tol and abs(y - cy) < tol for cx, cy in centers)


def _is_lifeline(n):
    p = n["points"]
    return (len(p) == 2 and abs(p[0][0] - p[1][0]) < 0.01 and abs(p[1][1] - p[0][1]) > 150
            and n["props"].get("stroke") == GREY and not n["props"].get("endCap"))


def conform(f, rect="keep", line="grey", keep_vertical=False):
    """점선을 선 약속에 맞춘다.
    - 끝에 ✕가 있는 점선(막힌 길)은 그대로 둔다.
    - 순서도의 생명선(회색 세로 점선)은 옅은 회색 실선으로.
    - 나머지 점선 화살표와 점선은 회색 실선으로(line="black"이면 검은 실선).
    - 점선 상자: rect="orange"(하지 않은 것·문제), "light"(끼지 않는 곳), "keep"(필요할 때만 있는 것).
    keep_vertical: 그래프의 세로 기준 점선을 남긴다."""
    centers = _crosses(f)
    for n in _vecs(f):
        props = n["props"]
        if "dashes" not in props:
            continue
        if _ends_at_cross(n, centers):
            continue
        p = n["points"]
        if keep_vertical and len(p) == 2 and abs(p[0][0] - p[1][0]) < 0.01:
            continue
        del props["dashes"]
        if _is_lifeline(n):
            props["stroke"] = LIGHT
        elif line == "black":
            props["stroke"] = INK
        else:
            props["stroke"] = GREY
            props["strokeWeight"] = max(1.0, props.get("strokeWeight", 1.0))
    for n in f.nodes:
        if n.get("type") == "rectangle" and "dashes" in n["props"] and rect != "keep":
            del n["props"]["dashes"]
            if rect == "orange":
                n["props"]["stroke"] = ORANGE
                n["props"]["strokeWeight"] = 1.4
            else:
                n["props"]["stroke"] = LIGHT


def unbold(f, limit=1.6):
    """강조용 굵은 테두리를 보통 굵기로."""
    for n in f.nodes:
        if n.get("type") == "rectangle" and n["props"].get("strokeWeight", 1) > limit:
            n["props"]["strokeWeight"] = 1.0


def retext(f, rep):
    for n in f.nodes:
        if n.get("type") == "text" and n["text"] in rep:
            part_w._retext(n, rep[n["text"]])


def find_text(f, s):
    return [n for n in f.nodes if n.get("type") == "text" and n["text"] == s]


def drop(f, pred):
    f.nodes[:] = [n for n in f.nodes if not pred(n)]


def _top(n):
    if n.get("type") == "text":
        return n["_bbox"][1]
    if "points" in n:
        return min(p[1] for p in n["points"])
    return n.get("y", 0)


def strip_below(f, y):
    """y보다 아래에서 시작하는 노드(범례 줄)를 지운다."""
    drop(f, lambda n: _top(n) >= y)


def text_end(f, x_right, y, s, size=12, fill=GREY):
    """오른쪽 끝을 x_right에 맞춘 글자."""
    f.text(x_right - tw(s, size), y, s, size=size, anchor="start", fill=fill)


def legend(f, x, y, items):
    """범례 한 줄. kind: solid, bold, grey(회색 화살표), greyline, conn, blocked, shade, orangebox, lightbox,
    dashbox, dot, hollow, vdash, white."""
    for kind, text in items:
        if kind == "shade":
            f.rect(x, y - 11, 22, 13, rx=0, sw=1.0, fill=FILL)
        elif kind == "white":
            f.rect(x, y - 11, 22, 13, rx=0, sw=1.0)
        elif kind == "dashbox":
            f.rect(x, y - 11, 22, 13, rx=0, sw=1.0, dashed=True)
        elif kind == "orangebox":
            f.rect(x, y - 11, 22, 13, rx=0, sw=1.4, stroke=ORANGE)
        elif kind == "lightbox":
            f.rect(x, y - 11, 22, 13, rx=0, sw=1.0, stroke=LIGHT)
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
        elif kind == "vline":
            f.line(x + 10, y - 12, x + 10, y + 2, sw=1.0, stroke=GREY)
        elif kind == "grey":
            f._path([(x, y - 4), (x + 24, y - 4)], False, 1.0, GREY, arrow=True)
        elif kind == "greyline":
            f.line(x, y - 4, x + 24, y - 4, sw=1.0, stroke=GREY)
        elif kind == "orangeline":
            f.line(x, y - 4, x + 24, y - 4, sw=1.6, stroke=ORANGE)
        else:
            f._path([(x, y - 4), (x + 24, y - 4)], False, 2.4 if kind == "bold" else 1.0, INK, arrow=True)
        f.text(x + 30, y, text, size=12, anchor="start")
        x += 30 + tw(text, 12) + 22
    return x


def tag(f, x, y, s, color=ORANGE, size=12):
    """색 테두리 이름표(주황: 문제·한계, 청록: 통과·해결)."""
    w = tw(s, size) + 12
    f.rect(x, y - size - 3, w, size + 9, rx=0, sw=1.2, stroke=color)
    f.text(x + 6, y, s, size=size, anchor="start", fill=color)
    return w


# ---------------------------------------------------------------------------
# 선 모양만 바꾸는 그림들(원래 함수 + conform)
# ---------------------------------------------------------------------------
def _orig(name):
    """part_y 앞의 파일들 가운데 마지막으로 name을 정의한 함수(덮어쓰기 전의 원래 그림)."""
    import importlib
    from pathlib import Path
    fn = None
    for p in sorted(Path(__file__).parent.glob("part_*.py")):
        if p.stem >= "part_y":
            continue
        fn = importlib.import_module(f"paper_parts.{p.stem}").FIGS.get(name, fn)
    if fn is None:
        sys.exit(f"part_y: 원래 그림 {name}을 찾지 못했다")
    return fn


def _simple(name, rep=None, bold=True, **kw):
    """conform만 하는 그림. rep: 글자 바꾸기, bold=False: 강조용 굵은 테두리를 보통 굵기로."""
    def m(f):
        conform(f, **kw)
        if rep:
            retext(f, rep)
        if not bold:
            unbold(f)

    def run():
        _restyle(_orig(name), name, m)
    return run


def concept_iac():
    """(c)의 '비교'는 점선 화살표 대신 회색 선(읽기만, 바꾸지 않음)."""
    def m(f):
        conform(f)
    _restyle(_orig("concept-iac"), "concept-iac", m)


def troubleshooting_apparmor():
    """기각한 가설의 ✕와 점선 가지를 회색 실선으로, 택하지 않은 해결책은 주황 테두리로."""
    def m(f):
        # 가설 아래의 ✕(기각)는 막힌 길이 아니다. 결과 이름표(회색)가 대신 말한다.
        centers = _crosses(f)
        legend_y = max(_top(n) for n in f.nodes) - 14
        cross_lines = [n for n in _vecs(f) if n["props"].get("strokeWeight") == 2 and len(n["points"]) == 2
                       and any(abs((n["points"][0][0] + n["points"][1][0]) / 2 - cx) < 0.5
                               and abs((n["points"][0][1] + n["points"][1][1]) / 2 - cy) < 0.5 for cx, cy in centers)]
        drop(f, lambda n: n in cross_lines)
        strip_below(f, legend_y)
        conform(f, rect="orange")
        legend(f, 10, f.h - 8, [("bold", "채택"), ("grey", "확인했으나 원인 아님 · 택하지 않음"),
                                ("orangebox", "택하지 않은 방안"), ("solid", "반영")])
    _restyle(_orig("troubleshooting-apparmor"), "troubleshooting-apparmor", m)


def storage_decision():
    """기각한 방안: 점선 화살표 → 회색 실선, 점선 상자 → 주황 테두리. Ceph RGW의 굵은 테두리(강조)는 보통 굵기로."""
    def m(f):
        legend_y = max(_top(n) for n in f.nodes) - 14
        strip_below(f, legend_y)
        conform(f, rect="orange")
        unbold(f)
        legend(f, 10, f.h - 8, [("bold", "채택"), ("grey", "기각"), ("orangebox", "기각한 방안"),
                                ("solid", "단점 → 보완 구성")])
    _restyle(_orig("cw-storage-decision"), "cw-storage-decision", m)


def traffic_flows():
    """화살표는 모두 '연결을 거는 쪽'이다. 데이터 화살표와 구별해 회색 꺾쇠로 그린다. 끼지 않는 곳은 옅은 회색 상자."""
    def m(f):
        centers = _crosses(f)
        legend_y = max(_top(n) for n in f.nodes) - 14
        strip_below(f, legend_y)
        for n in list(_vecs(f)):
            props = n["props"]
            if props.get("endCap") and "dashes" not in props:
                del props["endCap"]
                props["stroke"] = GREY
                (x1, y1), (x2, y2) = n["points"][-2], n["points"][-1]
                a = math.atan2(y2 - y1, x2 - x1)
                for d in (0.5, -0.5):
                    f.line(x2, y2, x2 - 10 * math.cos(a + d), y2 - 10 * math.sin(a + d), sw=1.4, stroke=GREY)
        conform(f, rect="light")
        legend(f, 10, f.h - 8, [("conn", "연결을 거는 쪽 → 받는 쪽"), ("blocked", "막힌 길"), ("lightbox", "끼지 않는 곳")])
    _restyle(_orig("traffic-flows"), "traffic-flows", m)


def _sequence(name):
    """순서도: 응답 점선 → 회색 실선, 생명선 → 옅은 회색 실선."""
    return _simple(name)


def rolling_flow():
    """'멈춤' 점선 → 회색 실선(범례 글자는 그대로 '멈춤'). 세션 0과 200의 뜻을 작은 이름표로."""
    def m(f):
        conform(f)
        retext(f, {"세션 0": "세션 0", "200": "200(정상)"})
        for n in find_text(f, "세션 0"):
            f.text(n["x"] + n["width"] / 2, n["_bbox"][1] - 6, "처리 중인 연결", size=12, fill=GREY)
    _restyle(_orig("ds-rolling-flow"), "ds-rolling-flow", m)


def archive_timeout_trace():
    """53.1초에 '범위에서 뺀 첫 측정' 표식(†). 추정 구간은 점선 대신 회색 실선."""
    def m(f):
        conform(f)
        for n in find_text(f, "53.1초"):
            part_w._retext(n, "53.1초 †")
        retext(f, {"checkpoint_timeout 300초": "추정: checkpoint_timeout 300초"})
        # 범례의 '추정' 표본(점선)은 conform이 회색 실선으로 바꿨다
        f.text(10, f.h - 6, "† 5.5절 범위(60초 주기 4회: 2.7~52.0초)에서 뺀 첫 측정. 설정을 바꾸기 전의 기준 실행이다",
               size=12, anchor="start", fill=GREY)
    _restyle(_orig("cw-archive-timeout-trace"), "cw-archive-timeout-trace", m, grow=22)


def chaos_timeline():
    """아래 줄 '운영이라면'은 개념(비율 아님). 미측정 칸은 주황 테두리, 연결선은 회색 실선."""
    def m(f):
        conform(f, rect="orange")
        retext(f, {"운영이라면": "운영이라면(개념)"})
    _restyle(_orig("cw-chaos-timeline"), "cw-chaos-timeline", m)


def audit_map():
    """결함 13건과 그림 '고친 것' 표의 19행의 관계를 적는다."""
    def m(f):
        conform(f)
        f.text(708, 346, "고친 것 표 19행 = 13건(14행) + 그 밖 5행", size=12, fill=GREY)
    _restyle(_orig("cw-audit-map"), "cw-audit-map", m)


# ---------------------------------------------------------------------------
# 다시 그린 그림: 망
# ---------------------------------------------------------------------------
HOST_IN_EXC = "예외: DNS · DHCP · ping · Samba"


def two_networks():
    """서비스망과 격리망. ① 연결(회색 꺾쇠) ②③ 요청(실선) ④ 백업이 내려오는 데이터(굵은 실선)."""
    f = Fig(W, 552)
    actor(f, 150, 8, 180, 40, "인터넷 · 바깥 대역")
    zone(f, 10, 62, 800, 430, "물리 호스트 192.168.0.12")
    node(f, 420, 84, 160, 50, "호스트", "Ansible · ssh -R")

    zone(f, 30, 190, 400, 284, "ti-svc 192.168.80.0/24 (NAT)")
    node(f, 44, 244, 86, 44, "ti-lb-1")
    node(f, 160, 226, 90, 34, "ti-web-1")
    node(f, 160, 272, 90, 34, "ti-web-2")
    node(f, 290, 230, 110, 44, "ti-db-1")
    cyl(f, 300, 288, 90, 44, "운영 DB", shade=True, sw=2.2)
    f.line(345, 274, 345, 290, sw=1.0)
    flow(f, [(130, 266), (160, 243)])
    flow(f, [(130, 266), (160, 289)])
    flow(f, [(250, 243), (290, 252)])
    flow(f, [(250, 289), (290, 252)])
    node(f, 44, 380, 110, 40, "ti-obs-1")
    node(f, 270, 380, 140, 46, "ti-backup-1", "S3 :8080")

    zone(f, 560, 190, 240, 284, "ti-restore (격리)")
    f.text(568, 440, "192.168.81.0/24", size=12, anchor="start", fill=GREY)
    f.text(568, 458, "mode=none", size=12, anchor="start", fill=GREY)
    node(f, 600, 290, 170, 44, "ti-restore-1 (.10)", dashed=True)
    cyl(f, 640, 352, 90, 44, "복원 DB", shade=True)
    f.line(685, 334, 685, 354, sw=1.0)

    flow(f, [(200, 190), (200, 47)], "NAT", at=(200, 120))
    blocked(f, [(280, 47), (280, 182)])
    blocked(f, [(785, 290), (785, 28), (338, 28)])
    blocked(f, [(560, 456), (440, 456)])
    # 격리망 → 호스트 자신(입력). 예외는 그림 아래에 적는다(부록 E.2, 12/3 조회)
    blocked(f, [(600, 320), (530, 320), (530, 142)])
    f.text(536, 176, "호스트 입력 *", size=12, anchor="start")

    # ① 호스트가 VM에 SSH를 건다(연결) ② 요청이 그 연결을 거꾸로 타고 호스트로 ③ 호스트가 S3로 넘긴다
    # ④ 백업(암호문)이 같은 길을 거꾸로 내려온다: ti-backup-1 → 호스트 → ti-restore-1
    conn(f, [(580, 96), (750, 96), (750, 288)])
    f.label(680, 90, "① SSH 접속", size=12)
    flow(f, [(705, 290), (705, 114), (580, 114)])
    f.label(660, 110, "② 요청", size=12)
    flow(f, [(450, 134), (450, 392), (410, 392)])
    f.label(450, 250, "③ 요청", size=12)
    flow(f, [(410, 414), (490, 414), (490, 134)], sw=2.4)
    flow(f, [(580, 128), (640, 128), (640, 288)], sw=2.4)
    f.label(490, 300, "④ 백업", size=12)
    f.label(640, 230, "④", size=12)

    legend(f, 30, 518, [("solid", "요청"), ("bold", "④ 백업이 내려오는 길"), ("conn", "연결을 거는 쪽"),
                        ("blocked", "막힌 길"), ("dashbox", "검증 때만 있음")])
    f.text(30, 540, "* 호스트 입력의 예외: DNS · DHCP · ping · Samba(137~139, 445). 호스트에 원래 있던 방화벽이 막는다(12/3 조회)",
           size=12, anchor="start", fill=GREY)
    f.save("cw-two-networks")


def restore_isolation():
    """격리 VM이 백업을 받는 길. ① 연결 ②③ 요청 ④ 백업이 내려옴 ⑤ 키 ⑥ 끝나면 삭제."""
    f = Fig(W, 404)
    zone(f, 10, 8, 280, 280, "격리망 ti-restore")
    zone(f, 24, 32, 252, 240, "ti-restore-1 (검증 때만)", dashed=True)
    node(f, 36, 64, 90, 44, "WAL-G", "restore 계정")
    node(f, 156, 64, 110, 44, "터널 입구", "127.0.0.1:18080")
    doc(f, 36, 176, 100, 44, "/etc/wal-g/env")
    f.line(81, 108, 81, 176, sw=1.0, stroke=GREY)

    zone(f, 330, 8, 170, 280, "호스트")
    node(f, 350, 64, 130, 44, "Ansible", "ssh -R")
    doc(f, 350, 176, 130, 44, "ansible/.secrets")
    node(f, 350, 236, 130, 40, "restore-verify.sh")

    zone(f, 540, 8, 270, 280, "서비스망 ti-svc")
    node(f, 556, 64, 110, 44, "ti-backup-1", "S3 :8080")
    cyl(f, 714, 62, 86, 48, "pg-backups")
    node(f, 714, 196, 86, 44, "ti-db-1", "운영 DB")
    flow(f, [(666, 80), (714, 80)])
    f.text(690, 74, "읽기", size=12)
    blocked(f, [(666, 100), (704, 100)])
    f.text(690, 124, "쓰기 · 삭제", size=12)

    # ① 연결 ② 요청(VM → 호스트) ③ 요청(호스트 → S3) ④ 백업이 같은 길을 거꾸로 내려온다
    conn(f, [(380, 108), (380, 142), (278, 142)])
    f.label(330, 136, "① SSH 접속", size=12)
    flow(f, [(126, 78), (156, 78)])
    flow(f, [(266, 78), (350, 78)])
    f.label(308, 72, "② 요청", size=12)
    flow(f, [(480, 78), (556, 78)])
    f.label(518, 72, "③ 요청", size=12)
    flow(f, [(556, 98), (480, 98)], sw=2.4)
    flow(f, [(350, 98), (266, 98)], sw=2.4)
    flow(f, [(156, 98), (126, 98)], sw=2.4)
    f.label(518, 116, "④ 백업", size=12)
    f.label(308, 116, "④", size=12)
    # ⑤ 키 파일 배포(같은 SSH 연결, no_log) ⑥ 끝나면 VM 삭제
    flow(f, [(350, 198), (136, 198)])
    f.label(232, 192, "⑤ 키", size=13)
    flow(f, [(350, 256), (278, 256)])
    f.label(314, 250, "⑥ 삭제", size=12)

    actor(f, 30, 316, 100, 36, "인터넷")
    blocked(f, [(80, 288), (80, 310)])
    blocked(f, [(200, 288), (200, 334), (756, 334), (756, 246)])
    blocked(f, [(290, 278), (322, 278)])
    f.text(306, 304, "호스트 입력", size=12)
    f.text(306, 320, "(예외: DNS·DHCP·ping·Samba)", size=12, fill=GREY)

    legend(f, 10, 392, [("solid", "요청 · 파일 · 명령"), ("bold", "④ 백업이 내려오는 길"), ("conn", "연결을 거는 쪽"),
                        ("blocked", "막힌 길"), ("dashbox", "검증 때만 있음")])
    f.save("cw-restore-isolation")


def network_topology():
    """네트워크 구성. 입력·전달을 '호스트 자신에게' / '호스트를 지나 다른 망으로'로 풀어 적는다."""
    BUS = 2.2
    f = Fig(W, 500)
    zone(f, 10, 10, 800, 70, "바깥 네트워크 192.168.0.0/24")
    actor(f, 265, 30, 130, 40, "공유기 192.168.0.1")
    actor(f, 410, 30, 120, 40, "사용자 PC")

    zone(f, 10, 130, 800, 330, "물리 호스트")
    node(f, 300, 146, 200, 44, "랜카드 enp3s0", "192.168.0.12")
    node(f, 40, 216, 740, 44, "호스트 커널", "길 찾기(라우팅) · NAT · 방화벽")
    f.line(400, 190, 400, 216, sw=1.0)

    flow(f, [(330, 146), (330, 70)])
    f.text(322 - tw("나가는 연결", 12), 110, "나가는 연결", size=12, anchor="start")
    flow(f, [(470, 70), (470, 146)])
    f.text(478, 110, "SSH", size=12, anchor="start")
    blocked(f, [(620, 80), (620, 204)])
    f.text(628, 110, "밖 → VM", size=12, anchor="start")

    zone(f, 24, 300, 560, 146, "ti-svc 192.168.80.0/24")
    by = 366
    f.line(33, by, 577, by, sw=BUS)
    f.text(33, by - 8, "virbr2(가상 스위치) 192.168.80.1", size=12, anchor="start")
    flow(f, [(305, by), (305, 260)])
    f.text(313, 290, "VM → 밖", size=12, anchor="start")
    flow(f, [(230, 260), (230, by)])
    f.text(222 - tw("호스트 → VM", 12), 290, "호스트 → VM", size=12, anchor="start")
    vms = [("ti-lb-1", 51), ("ti-web-1", 11), ("ti-web-2", 12), ("ti-db-1", 21), ("ti-backup-1", 31), ("ti-obs-1", 41)]
    for i, (name, octet) in enumerate(vms):
        x = 33 + i * 92
        f.line(x + 42, by, x + 42, 388, sw=1.0)
        node(f, x, 388, 84, 44, name, f".{octet}")

    zone(f, 612, 300, 184, 146, "ti-restore .81.0/24", dashed=True)
    f.line(628, by, 784, by, sw=BUS)
    f.text(628, by - 22, "virbr1", size=12, anchor="start")
    f.text(628, by - 8, "192.168.81.1", size=12, anchor="start")
    f.line(706, by, 706, 388, sw=1.0)
    node(f, 651, 388, 110, 44, "ti-restore-1", ".10", dashed=True)
    blocked(f, [(772, by), (772, 272)])
    f.text(778, 300, "전달", size=12, anchor="start")
    blocked(f, [(725, by), (725, 272)])
    f.text(731, 300, "입력*", size=12, anchor="start")
    blocked(f, [(628, by), (598, by)])

    ly = 486
    f.line(30, ly - 4, 54, ly - 4, sw=BUS)
    f.text(60, ly, "가상 스위치", size=12, anchor="start")
    legend(f, 60 + tw("가상 스위치", 12) + 22, ly,
           [("solid", "허용된 연결 · 요청"), ("blocked", "막힌 길"), ("dashbox", "검증 때만 있음")])
    f.text(560, ly, "* 예외: DNS · DHCP · ping · Samba", size=12, anchor="start", fill=GREY)
    f.save("cw-network-topology")


def input_forward():
    """입력과 전달(비유: 아파트 경비실). 입력은 호스트 자신이 받는 것, 전달은 호스트를 지나 다른 망으로 가는 것."""
    f = Fig(W1, 192)
    node(f, 140, 20, 120, 100)
    f.text(200, 96, "호스트", size=13)
    f.text(200, 113, "(경비실)", size=12, fill=GREY)
    node(f, 10, 46, 84, 50, "격리망 VM")
    node(f, 306, 46, 84, 50, "다른 망", "(옆 동)")
    flow(f, [(94, 58), (196, 58)])
    f.label(117, 52, "입력", size=12)
    f._path([(94, 82), (306, 82)], True, 1.0, INK, arrow=False)
    f.cross(306, 82, r=5)
    f.label(283, 76, "전달", size=12)
    f.text(10, 146, "입력 = 경비실에 들어감 (호스트 자신이 받음)", size=12, anchor="start")
    f.text(10, 166, "전달 = 경비실을 지나 다른 동으로 (호스트가 넘겨 줌)", size=12, anchor="start")
    f.text(10, 186, "격리망: 전달은 모두 막고, 입력은 예외 네 가지만 받음", size=12, anchor="start", fill=GREY)
    f.save("cy-input-forward")


def architecture():
    """전체 구조. 제어 명령과 백업·수집도 데이터·명령이 가는 방향의 실선으로. 복원 VM은 호스트 중계를 거쳐 백업을 받는다.
    9단계(2026-12-04)에 DB 두 대(Patroni · etcd), 로드밸런서의 DB 경로(:5432)를 넣었다. 주문 데이터는 두 DB에 복제돼
    한 곳에만 있는 원통(굵은 테두리)을 빼고, 다시 만들 수 없는 상태는 캡션이 말한다."""
    f = Fig(W, 470)
    zone(f, 10, 10, 800, 410, "물리 호스트 (KVM · libvirt)")
    doc(f, 40, 38, 96, 44, "Git 저장소", "(코드)")
    node(f, 176, 38, 70, 44, "make")
    node(f, 286, 38, 110, 44, "Terraform")
    node(f, 436, 38, 110, 44, "Ansible")
    node(f, 640, 38, 150, 44, "호스트 중계", "ssh -R")
    flow(f, [(136, 60), (176, 60)])
    flow(f, [(246, 60), (286, 60)])
    flow(f, [(396, 60), (436, 60)])

    # 9단계(2026-12-04): DB 두 대(Patroni, etcd), 앱은 로드밸런서의 :5432를 거쳐 그때의 주 서버로
    zone(f, 30, 124, 560, 280, "서비스 네트워크 ti-svc 192.168.80.0/24 (NAT)")
    actor(f, 40, 172, 66, 40, "사용자")
    node(f, 124, 166, 92, 52, "ti-lb-1", "HAProxy")
    node(f, 246, 150, 84, 40, "ti-web-1")
    node(f, 246, 196, 84, 40, "ti-web-2")
    node(f, 360, 166, 70, 52, "ti-lb-1", ":5432")
    node(f, 456, 140, 120, 44, "ti-db-1 (주)", "Patroni · etcd")
    node(f, 456, 214, 120, 44, "ti-db-2 (대기)", "Patroni · etcd")
    flow(f, [(106, 192), (124, 192)])
    flow(f, [(216, 184), (246, 172)])
    flow(f, [(216, 200), (246, 214)])
    flow(f, [(330, 172), (360, 184)])
    flow(f, [(330, 214), (360, 200)])
    flow(f, [(430, 184), (456, 166)])
    flow(f, [(516, 184), (516, 214)], "복제", at=(546, 199))

    node(f, 60, 318, 150, 52, "ti-obs-1", "관측 · etcd")
    node(f, 300, 318, 124, 52, "ti-backup-1", "Ceph · S3")
    for i in range(3):
        cyl(f, 440 + i * 46, 326, 38, 40, "OSD" if i == 1 else "")
    f.line(180, 282, 476, 282, sw=1.0)
    f.line(170, 218, 170, 282, sw=1.0)
    f.line(288, 236, 288, 282, sw=1.0)
    f.line(476, 258, 476, 282, sw=1.0)
    flow(f, [(180, 282), (180, 300), (135, 300), (135, 318)], "지표 · 로그", at=(150, 296))
    flow(f, [(362, 282), (362, 318)], "백업 · WAL", at=(394, 300))

    zone(f, 610, 124, 186, 280, "복구 검증 ti-restore (격리)", dashed=True)
    node(f, 628, 318, 150, 52, "ti-restore-1", "복원 · 검증", dashed=True)
    # 백업은 ti-backup-1 → 호스트 중계 → 복원 VM으로 내려온다(직통 길은 없다)
    flow(f, [(362, 370), (362, 390), (600, 390), (600, 60), (640, 60)], sw=2.2)
    flow(f, [(760, 82), (760, 318)], sw=2.2)
    text_end(f, 754, 246, "백업", fill=INK)
    text_end(f, 754, 262, "(읽기 전용)", fill=INK)
    blocked(f, [(660, 318), (660, 240)])
    f.text(660, 226, "밖 · ti-svc", size=12, fill=GREY)

    flow(f, [(341, 82), (341, 124)], "① 생성", at=(374, 108))
    flow(f, [(491, 82), (491, 124)], "② 구성(SSH)", at=(540, 108))

    legend(f, 30, 448, [("solid", "요청 · 데이터 · 명령"), ("bold", "복구 검증의 백업"), ("blocked", "막힌 길"),
                        ("dashbox", "검증 때만 있음")])
    f.save("architecture")


# ---------------------------------------------------------------------------
# 백업 흐름: Restic 계정·암호를 모든 VM이 공유한다(주황 표시)
# ---------------------------------------------------------------------------
def backup_flow():
    def m(f):
        legend_y = max(_top(n) for n in f.nodes) - 14
        strip_below(f, legend_y)
        tag(f, 84, 153, "계정 · 암호 1개 공유")
        part_b.legend(f, 30, f.h - 8, [("solid", "백업 데이터"), ("blocked", "다른 계정의 버킷 접근 거부")])
        x = 30 + 30 + tw("백업 데이터", 12) + 22 + 30 + tw("다른 계정의 버킷 접근 거부", 12) + 22
        f.rect(x, f.h - 19, 22, 13, rx=0, sw=1.2, stroke=ORANGE)
        f.text(x + 30, f.h - 8, "한계", size=12, anchor="start")
    _restyle(_orig("backup-flow"), "backup-flow", m)


# ---------------------------------------------------------------------------
# 알림: 단계 번호 ①~⑧로 통일
# ---------------------------------------------------------------------------
def alert_sequence_1():
    """UML 순서도: 장애부터 통지까지(①~⑧). 응답은 회색 실선, 생명선은 옅은 회색."""
    xs = [80, 245, 410, 575, 740]
    heads = ["수집 대상 VM", "VictoriaMetrics", "vmalert", "Alertmanager", "알림 수신기"]
    end = 420
    f = Fig(W, end + 40)
    for x, name in zip(xs, heads):
        f.line(x, 42, x, end, sw=1.0, stroke=LIGHT)
        node(f, x - 65, 10, 130, 32, name)

    def msg(a, b, y, label, ret=False):
        pad = 5 if xs[a] < xs[b] else -5
        f._path([(xs[a] + pad, y), (xs[b] - pad, y)], False, 1.0, GREY if ret else INK, arrow=True)
        f.label((xs[a] + xs[b]) / 2, y - 5, label, size=12)

    def wait(x, y, h, label, note=None):
        part_d.wait_bar(f, x, y, h, label)
        if note:
            f.text(x + 12, y + h / 2 + 22, note, size=12, anchor="start", fill=GREY)

    f.cross(xs[0], 62, r=5)
    f.text(xs[0] + 12, 67, "장애 발생", size=13, anchor="start")
    wait(xs[0], 80, 22, "① 지표 갱신", None)
    msg(1, 0, 126, "② 수집(15초마다)")
    msg(0, 1, 150, "지표 값", ret=True)
    msg(2, 1, 178, "③ 평가(15초마다)")
    wait(xs[1], 188, 22, "④ 질의 지연", "기준선 30초 → 지금 5초")
    msg(1, 2, 256, "시계열", ret=True)
    wait(xs[2], 266, 22, "⑤ for 대기(pending)", "규칙마다 0초~30분")
    msg(2, 3, 334, "⑥ 발생(firing)")
    wait(xs[3], 344, 22, "⑦ 묶음 대기", "기준선 10초 → 지금 20초")
    msg(3, 4, 410, "⑧ 통지(웹훅)")
    legend(f, 10, end + 28, [("solid", "요청 · 전송"), ("grey", "응답"), ("shade", "대기 구간")])
    f.save("alert-sequence-1")


def alert_sequence_2():
    """(a)의 단계 이름을 ①~⑧ 번호에 맞추고, 질의 지연·묶음 대기에 기준선 값을 적는다."""
    def m(f):
        retext(f, {"③ 규칙 평가": "③ 평가", "⑥ 묶음 대기": "⑦ 묶음 대기"})
        for label, base in (("④ 질의 지연", "기준선 30초 →"), ("⑦ 묶음 대기", "기준선 10초 →")):
            row = find_text(f, label)[0]
            y = row["_bbox"][1]
            bars = [n for n in f.nodes if n.get("type") == "rectangle" and n["props"].get("fill") == FILL
                    and abs(n["y"] - (y - 1)) < 8 and n["width"] < 200 and n["x"] > 100]
            if bars:
                text_end(f, bars[0]["x"] - 4, bars[0]["y"] + 11, base)
    _restyle(_orig("alert-sequence-2"), "alert-sequence-2", m)


def detect_delay():
    """for 30s 규칙의 통지까지(기준선 app-down 한 건). 단계 번호는 ①~⑧."""
    f = Fig(W, 270)
    x0, x1 = 110, 790
    sx = lambda t: x0 + t * (x1 - x0) / 100
    fire, arrive = 55.6, 98.9
    y_rule, y_real, ay = 70, 140, 214
    for t in (0, fire, arrive):
        f.line(sx(t), 30, sx(t), ay, sw=1.0, stroke=LIGHT)
    f.text(sx(0), 24, "장애", size=12, anchor="start", fill=GREY)
    f.text(sx(fire), 24, "⑥ 발생(firing) · startsAt", size=12, fill=GREY)
    f.text(sx(arrive), 24, "⑧ 통지 도착", size=12, fill=GREY)
    f.text(10, y_rule + 16, "규칙만 보면", size=13, anchor="start")
    f.text(10, y_real + 16, "실제 통지", size=13, anchor="start")
    f.rect(sx(0), y_rule, sx(30) - sx(0), 22, rx=0, sw=1.0, stroke=GREY)
    f.text((sx(0) + sx(30)) / 2, y_rule + 16, "for 30초", size=12, fill=GREY)
    f.rect(sx(0), y_real, sx(fire) - sx(0), 22, rx=0, sw=1.0)
    f.text((sx(0) + sx(fire)) / 2, y_real + 16, "② 수집 ③ 평가 ⑤ for 대기(pending)", size=12)
    f.rect(sx(fire), y_real, sx(arrive) - sx(fire), 22, rx=0, sw=1.0, fill=FILL)
    f.text((sx(fire) + sx(arrive)) / 2, y_real + 16, "④ 질의 지연 ⑦ 묶음 대기", size=12)
    f.text((sx(0) + sx(fire)) / 2, y_real + 42, "15초 · 15초 · 30초가 들어 있음", size=12, fill=GREY)
    f.text((sx(fire) + sx(arrive)) / 2, y_real + 42, "기준선 30초 · 10초가 들어 있음", size=12, fill=GREY)
    f.line(x0, ay, x1, ay, sw=1.0)
    for t in range(0, 101, 10):
        f.line(sx(t), ay, sx(t), ay + 5, sw=1.0)
        f.text(sx(t), ay + 19, str(t), size=12)
    f.text(sx(fire), ay - 6, f"{fire}", size=12)
    f.text(sx(arrive), ay - 6, f"{arrive}", size=12)
    f.text((x0 + x1) / 2, ay + 40, "장애 뒤 경과 시간(초)", size=12)
    f.save("cw-detect-delay")


# 설정상 최대 대기(초). 장애가 주기의 가장 나쁜 시점에 걸렸을 때 통지까지의 합이다.
#   지표 갱신(파일 지표만 15) + 수집 15 + 평가 15 + 질의 지연 + for + group_wait + 장애가 신호가 되기까지
# 장애가 신호가 되기까지: WalArchiveStuck은 WAL 전환(archive_timeout 10초),
#   BackupFailed는 백업 제한 시간 300초 + 실패 뒤 백업 목록 조회 제한 60초(ti-pg-backup.sh),
#   RestoreVerifyFailed는 검증 실행 시간(결과를 끝에 한 번 밀어 넣는다. 수집·파일 갱신 없음).
FILE_METRIC = {"PostgresDown", "WalArchiveStuck", "BackupFailed"}
TRIGGER = {"WalArchiveStuck": 10, "BackupFailed": 360}
PIPELINE = {"20261201-120034-baseline": 61.4, "20261201-124909-tuned": 62.4}   # verify-fail.txt의 '파이프라인 전체'
LAG = {"baseline": 30, "tuned": 5}   # 질의 지연: 기준선은 옵션 없음(기본값 30초), 개선 1·2차는 5초(docs/stages/05-alert-tuning.md)


def _run_cfg(run):
    d = gf.REPORTS / "alerts" / run
    rules = (d / "rules-used.yml").read_text(encoding="utf-8")
    am = (d / "alertmanager-used.yml").read_text(encoding="utf-8")
    gw = gf.dur_seconds(re.search(r"group_wait:\s*(\S+)", am).group(1))
    fors = {}
    for m in re.finditer(r"alert:\s*(\S+)\s*\n(?:.*\n)*?\s*for:\s*(\S+)", rules):
        fors.setdefault(m.group(1), gf.dur_seconds(m.group(2)))
    return gw, fors


def max_wait(alert, run):
    gw, fors = _run_cfg(run)
    lag = LAG["baseline" if "baseline" in run else "tuned"]
    if alert == "RestoreVerifyFailed":
        pipe = PIPELINE.get(run)
        return None if pipe is None else pipe + 15 + lag + fors.get(alert, 0) + gw
    return ((15 if alert in FILE_METRIC else 0) + 15 + 15 + lag + fors.get(alert, 0) + gw + TRIGGER.get(alert, 0))


def alert_drill():
    """알림 훈련(기준선)의 감지 시간과 알림마다 설정상 최대 대기(세로 점선). 장애 유지 종료는 회색 세로선."""
    run, data = gf.latest_alert_drill()
    scenarios = data["scenarios"]
    axis_max, step = 480, 60
    name_x, x0, x1 = 104, 262, 770
    sx = lambda s: x0 + s * (x1 - x0) / axis_max
    row_h, y = 24, 26
    layout = []
    for sc in scenarios:
        layout.append((sc, y))
        y += max(len(sc["expected_alert_latency_seconds"]), 1) * row_h + 12
    axis_y = y - 6
    f = Fig(W, axis_y + 76)
    for sec in range(0, axis_max + 1, step):
        f.line(sx(sec), 10, sx(sec), axis_y, sw=1.0, stroke=FILL)
    for sc, top in layout:
        expected = sc["expected_alert_latency_seconds"]
        n = max(len(expected), 1)
        f.text(10, top + 5, sc["scenario"], size=13, anchor="start")
        hx = sx(sc["hold_seconds"])
        f.line(hx, top - 11, hx, top + (n - 1) * row_h + 11, sw=1.0, stroke=GREY)
        for i, (name, latency) in enumerate(expected.items()):
            ry = top + i * row_h
            f.text(name_x, ry + 5, name, size=13, anchor="start", fill=GREY)
            ref = max_wait(name, run)
            if ref is not None:
                f.line(sx(ref), ry - 9, sx(ref), ry + 9, dashed=True, sw=1.2)
            px = sx(latency)
            f.line(x0, ry, px, ry, sw=1.0)
            f.dot(px, ry, r=4, sw=1.0, fill=FILL)
            s = str(latency)
            w = tw(s, 12)
            left, ty = px + 9, ry + 4
            clash = [hx] + ([sx(ref)] if ref is not None else [])
            if any(left - 4 < c < left + w + 4 for c in clash):
                left, ty = px - w - 4, ry - 7
            f.text(left, ty, s, size=12, anchor="start")
    f.line(x0, 10, x0, axis_y, sw=1.0)
    f.line(x0, axis_y, x1, axis_y, sw=1.0)
    for sec in range(0, axis_max + 1, step):
        f.line(sx(sec), axis_y, sx(sec), axis_y + 5, sw=1.0)
        f.text(sx(sec), axis_y + 19, str(sec), size=12)
    f.text((x0 + x1) / 2, axis_y + 38, "장애 주입부터 통지 도착까지(초)", size=12)
    ly, lx = axis_y + 64, 10
    f.line(lx, ly - 4, lx + 20, ly - 4, sw=1.0)
    f.dot(lx + 20, ly - 4, r=4, sw=1.0, fill=FILL)
    f.text(lx + 32, ly, "첫 통지 도착", size=12, anchor="start")
    lx += 32 + tw("첫 통지 도착", 12) + 28
    legend(f, lx, ly, [("vdash", "설정상 최대 대기(기준)"), ("vline", "장애를 되돌리기 시작")])
    f.save("alert-drill")


def alert_before_after():
    """알림 개선 전후. 합계에 넣은 실행은 굵은 테두리 대신 막대 끝의 *. (b)에 실행마다 설정상 최대 대기(세로 점선)."""
    comp = gf.alert_comparison()
    if comp is None:
        return
    runs = gf.comparison_runs(comp)
    after_tags = [gf.run_tag(r) for r in comp["after_runs"]]
    fills = ["#ffffff"] + part_e.RUN_FILLS[:len(after_tags)]
    n_slot = len(fills)
    rows = []
    for n in runs:
        alerts = list(comp["scenarios"][n]["before"]["cause_latency_seconds"])
        rows += [(n, a, k == 0) for k, a in enumerate(alerts)] or [(n, None, True)]
    axis_max, step = 480, 60
    top_count = max(len(r["firing"]) for b, a in runs.values() for r in [b] + a)
    top, pitch = 14, 13
    row_h = pitch * n_slot + 7
    axis_y = top + len(rows) * row_h + 4
    ax0, ax1 = 118, 268
    lab_x = 318
    bx0, bx1 = 470, 780
    f = Fig(W, axis_y + 118)
    bxs = lambda v: bx0 + v * (bx1 - bx0) / axis_max

    def slot_y(cy, j):
        return cy + (j - (n_slot - 1) / 2) * pitch

    for i, (name, alert, first) in enumerate(rows):
        cy = top + i * row_h + row_h / 2
        before, afters = runs[name]
        used_after = comp["scenarios"][name]["after"]["run"]
        if first:
            f.text(20, cy + 4.5, name, size=13, anchor="start")
            for r in [before] + afters:
                j = 0 if r is before else 1 + after_tags.index(gf.run_tag(r["run"]))
                used = r is before or r["run"] == used_after
                count = len(r["firing"])
                y = slot_y(cy, j)
                w = count * (ax1 - ax0) / top_count
                if count:
                    f.rect(ax0, y - 4.5, w, 9, rx=0, sw=1.0, fill=fills[j])
                f.text(ax0 + w + 6, y + 4, f"{count}{' *' if used else ''}", size=12, anchor="start")
        if alert:
            f.text(lab_x, cy + 4.5, alert, size=13, anchor="start")
            for r in [before] + afters:
                v = r["first"].get(alert)
                j = 0 if r is before else 1 + after_tags.index(gf.run_tag(r["run"]))
                yy = slot_y(cy, j)
                ref = max_wait(alert, r["run"])
                if ref is not None:
                    f.line(bxs(ref), yy - 5.5, bxs(ref), yy + 5.5, dashed=True, sw=1.2)
                if v is not None:
                    f.dot(bxs(v), yy, r=4, sw=1.0, fill=fills[j])
    part_e.xaxis(f, ax0, ax1, axis_y, top_count, 1, "건", top=top)
    part_e.xaxis(f, bx0, bx1, axis_y, axis_max, step, "초", top=top)
    t = comp["firing_notifications_total"]
    sub(f, (ax0 + ax1) / 2, axis_y + 42, "a", "발생 통지 수")
    sub(f, (bx0 + bx1) / 2, axis_y + 42, "b", "원인 알림 감지 시간")
    part_e.marks_legend(f, 20, axis_y + 68, [("box", fill, s) for fill, s in zip(fills, part_e.run_names(after_tags))])
    x = 20
    f.text(x, axis_y + 90, f"*  합계 {t['before']}건 → {t['after']}건에 넣은 실행(시나리오마다 하나)", size=12, anchor="start")
    legend(f, 470, axis_y + 90, [("vdash", "설정상 최대 대기(그 실행의 설정)")])
    f.text(x, axis_y + 110, "app-restart는 장애가 아니라 알림이 오지 않아야 하는 시나리오(6개 = 장애 5종 + app-restart)",
           size=12, anchor="start", fill=GREY)
    f.save("cw-alert-before-after")


# ---------------------------------------------------------------------------
# 5장: 시나리오 지도, 고친 것 표
# ---------------------------------------------------------------------------
def scenario_map():
    """시나리오 18개. 남은 문제는 주황 테두리. 범례에 '문제를 찾는 것이 목적'을 적는다."""
    S = part_o.SCENARIOS
    f = Fig(W, 318)
    nw, nh, gap = 136, 44, 10

    def put(x, y, code, name):
        shade = code not in part_o.NO_PROBLEM and code not in part_o.OPEN
        node(f, x, y, nw, nh, code, name, shade=shade)
        if code in part_o.OPEN:
            f.rect(x, y, nw, nh, rx=0, sw=1.6, stroke=ORANGE, fill="none")

    zone(f, 10, 10, 310, 250, "복구 R · 5.3 · 5.5절")
    for i, (c, n) in enumerate(S["R"]):
        put(22 + (i // 4) * (nw + 14), 34 + (i % 4) * (nh + gap), c, n)
    zone(f, 330, 10, 310, 250, "알림 A · 5.6 · 5.7 · 5.11절")
    for i, (c, n) in enumerate(S["A"]):
        put(342 + (i // 4) * (nw + 14), 34 + (i % 4) * (nh + gap), c, n)
    zone(f, 650, 10, 160, 80, "설정 D · 5.8절")
    put(662, 34, *S["D"][0])
    zone(f, 650, 100, 160, 160, "패치 P · 5.9절")
    for i, (c, n) in enumerate(S["P"]):
        put(662, 124 + i * (nh + gap), c, n)
    legend(f, 14, 286, [("shade", "문제가 드러나 고침(15)"), ("white", "설계대로 동작(2)"), ("orangebox", "드러난 문제가 남음(1)")])
    f.text(14, 308, "문제를 찾는 것이 실험의 목적이다. 회색이 많을수록 실험이 제 몫을 한 것이다", size=12,
           anchor="start", fill=GREY)
    f.save("ev-scenario-map")


# 교차 검토가 찾은 13건(표 57)과 그 밖의 행. (행 이름, 영역, 확인 열, 일부 미시험, 표 57의 번호 또는 None)
FIXES_A = [
    ("DB VM 정지 때 원인 알림 없음", "관측", 0, False),
    ("지표가 없으면 조용한 규칙", "관측 · 드리프트", 1, True),
    ("Fluent Bit 중복 적재", "관측", 1, True),
    ("롤링 패치 사전 점검", "패치", 0, False),
    ("자동 보안 업데이트의 우회", "패치", 1, False),
    ("재구축으로 사라진 패치", "패치", 0, False),
    ("서버 4대의 보안 갱신 대기(위의 나머지)", "패치", 3, False),
    ("삭제 시나리오의 목표 시각", "복구", 0, False),
    ("복구 입력 검사의 순서", "복구", 0, False),
    ("OSD 결과 파일 불일치", "복구", 0, False),
    ("eth0 하드닝 부분 적용", "하드닝", 1, False),
    ("make check 거짓 통과", "프로비저닝", 0, False),
    ("이미지 체크섬 재검증", "프로비저닝", 0, True),
    ("._* 파일", "위생", 1, False),
]
FIXES_B = [
    ("원인 알림 수정의 회귀", "관측", 0, False),
    ("부하 생성기의 차례 전송", "패치", 0, False),
    ("빈 테이블의 자명한 통과", "복구", 0, False),
    ("드리프트 훈련 중단 뒤 잔존", "드리프트", 2, True),
    ("초기 결과 파일 4개의 이력", "복구", 3, False),
]


def fix_matrix():
    if len(FIXES_A) + len(FIXES_B) != len(part_o.FIXES):
        sys.exit("ev-fix-matrix: part_o.FIXES와 행 수가 다르다")
    x0, x1 = 6, 814
    cols = [520, 610, 700, 780]
    top, head_h, row_h, grp_h = 8, 46, 26, 28
    n_rows = len(FIXES_A) + len(FIXES_B)
    bottom = top + head_h + 2 * grp_h + row_h * n_rows
    f = Fig(W, bottom + 36)
    f.text(14, top + 27, "결함", size=13, anchor="start")
    f.text(330, top + 27, "영역", size=13, anchor="start")
    for cx, (a, b) in zip(cols, [("재현", "재측정"), ("값", "조회"), ("코드", "수정만"), ("고치지", "않음")]):
        f.text(cx, top + 18, a, size=13)
        f.text(cx, top + 36, b, size=13)
    y = top + head_h
    for title, rows in (("교차 검토가 찾은 13건(표 57) → 14행", FIXES_A),
                        ("13건 밖: 재측정 · 검토 중 함께 찾은 것 → 5행", FIXES_B)):
        f.rect(x0, y + 3, x1 - x0, grp_h - 6, rx=0, sw=1.0, stroke=GREY)
        f.text(14, y + grp_h / 2 + 5, title, size=12, anchor="start", fill=GREY)
        y += grp_h
        for name, area, col, partial in rows:
            if partial:
                f.rect(x0, y, x1 - x0, row_h, rx=0, sw=1.0, stroke="none", fill=FILL)
            f.text(14, y + 18, name, size=13, anchor="start")
            f.text(330, y + 18, area, size=12, anchor="start", fill=GREY)
            f.dot(cols[col], y + row_h / 2, r=5.5, sw=1.0, fill=INK if col < 3 else "#ffffff")
            y += row_h
    for yy in (top, top + head_h, bottom):
        f.line(x0, yy, x1, yy, sw=1.0)
    legend(f, 14, bottom + 26, [("shade", "일부를 시험하지 않음"), ("dot", "고침 · 확인 방법"), ("hollow", "고치지 않음")])
    f.save("ev-fix-matrix")


# ---------------------------------------------------------------------------
# 새 그림: 드리프트 점검이 놓친 1건을 동작 확인이 잡은 방향
# ---------------------------------------------------------------------------
def drift_5432():
    """평소에는 호스트 → DB 5432가 막혀 있고 동작 확인(smoke)이 그것을 기대한다.
    주입(DB 5432를 모두에게 개방) 뒤에는 열려서 '막혀 있어야 할 것이 열림'으로 smoke가 실패한다(scripts/smoke-test.sh)."""
    f = Fig(W, 196)
    for i, (title, sub_t) in enumerate((("평소", "a"), ("주입 뒤: 5432를 모두에게 개방", "b"))):
        ox = 10 + i * 410
        actor(f, ox, 44, 120, 44, "호스트", "(동작 확인)")
        node(f, ox + 250, 40, 140, 52, "ti-db-1", ":5432")
        node(f, ox + 250, 112, 140, 40, "ti-web-1 · 2")
        flow(f, [(ox + 320, 112), (ox + 320, 92)])
        f.text(ox + 330, 106, "허용", size=12, anchor="start", fill=GREY)
        if i == 0:
            blocked(f, [(ox + 120, 66), (ox + 240, 66)])
            f.text(ox + 180, 58, "막힘", size=12)
            tag(f, ox + 8, 124, "기대와 같음 → 통과", color=TEAL)
        else:
            flow(f, [(ox + 120, 66), (ox + 250, 66)])
            f.text(ox + 185, 58, "열림", size=12)
            tag(f, ox + 8, 124, "막혀야 할 것이 열림 → 실패", color=ORANGE)
        sub(f, ox + 200, 184, sub_t, title)
    f.save("cy-drift-5432")


FIGS = {
    # 3장
    "cw-problem-map": _simple("cw-problem-map"),
    "cw-symptom-cause": _simple("cw-symptom-cause", rect="orange"),
    "troubleshooting-apparmor": troubleshooting_apparmor,
    "cw-archive-timeout-trace": archive_timeout_trace,
    "job-outcomes": _simple("job-outcomes"),
    "handler-lost": _simple("handler-lost", rect="orange"),
    "cw-detect-delay": detect_delay,
    "inhibit-gap": _simple("inhibit-gap"),
    "pr-wait-chain": _simple("pr-wait-chain", rep={"회색 점선: 일어나지 않은 접근": "회색 선: 일어나지 않은 접근"}),
    # 4장
    "cw-two-networks": two_networks,
    "cw-network-topology": network_topology,
    "cy-input-forward": input_forward,
    "traffic-flows": traffic_flows,
    "architecture": architecture,
    "provisioning-pipeline": _simple("provisioning-pipeline"),
    "request-sequence": _sequence("request-sequence"),
    "storage-layout": _simple("storage-layout"),
    "cw-storage-decision": storage_decision,
    "pr-backup-events": _simple("pr-backup-events"),
    "backup-flow": backup_flow,
    "backup-sequence": _sequence("backup-sequence"),
    "cw-scope-recovery": _simple("cw-scope-recovery"),
    "ds-verify-checks": _simple("ds-verify-checks"),
    "cw-restore-isolation": restore_isolation,
    "ds-obs-events": _simple("ds-obs-events"),
    "observability-stack": _simple("observability-stack", rect="light"),
    "metric-absent": _simple("metric-absent"),
    "alert-sequence-1": alert_sequence_1,
    "alert-sequence-2": alert_sequence_2,
    "ds-ufw-fix": _simple("ds-ufw-fix"),
    "drift-check-flow": _simple("drift-check-flow"),
    "drift-coverage": _simple("drift-coverage", rect="orange"),
    "ds-rolling-flow": rolling_flow,
    "rolling-patch-sequence": _sequence("rolling-patch-sequence"),
    # 5장
    "ev-scenario-map": scenario_map,
    "ev-provision-replay": _simple("ev-provision-replay", rect="orange"),
    "cw-chaos-timeline": chaos_timeline,
    "ev-storage-faults": _simple("ev-storage-faults"),
    "alert-drill": alert_drill,
    "cw-alert-before-after": alert_before_after,
    "db-down-timeline": _simple("db-down-timeline"),
    "cw-patch-failrate": _simple("cw-patch-failrate", rect="light", bold=False),
    "cw-audit-map": audit_map,
    "ev-fix-matrix": fix_matrix,
    "cy-drift-5432": drift_5432,
    # 2장(다른 절이지만 이 약속을 어기던 그림)
    "concept-iac": concept_iac,
}
