"""논문용 그림: 알림 개선 전후, db-down 통지 시간선, 억제 구조, 하드닝 전후의 Lynis 강화 지수."""
import re
import sys

import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import node, diamond, sub, INK, GREY, FILL

W = 820
RUN_FILLS = [FILL, GREY, INK]  # 후 실행의 채움. 전은 흰색이다


def tw(s, size=13):
    return gf.text_width(s, size)


def xaxis(f, x0, x1, y, vmax, step, unit, top=None):
    """가로 값 축. 눈금과 숫자, 끝에 단위. top을 주면 0의 자리에 세로축도 긋는다."""
    f.line(x0, y, x1, y, sw=1.0)
    if top is not None:
        f.line(x0, top, x0, y, sw=1.0)
    for v in range(0, vmax + 1, step):
        x = x0 + v * (x1 - x0) / vmax
        f.line(x, y, x, y + 4, sw=1.0)
        f.text(x, y + 18, str(v), size=12)
    if unit:
        f.text(x1 + 14, y + 18, unit, size=12, anchor="start", fill=GREY)


def marks_legend(f, x, y, items):
    """표식 범례. items: [(종류, 채움, 글)]. 종류는 box, dot, dashline, dashx, solidx."""
    for kind, fill, text in items:
        if kind == "box":
            f.rect(x, y - 10, 16, 10, rx=0, sw=1.0, fill=fill)
            used = 16
        elif kind == "dot":
            f.dot(x + 5, y - 5, r=4, sw=1.0, fill=fill)
            used = 10
        else:
            f.line(x, y - 4, x + 20, y - 4, dashed=kind != "solidx", sw=1.0)
            if kind != "dashline":
                f.cross(x + 24, y - 4, r=4)
            used = 28 if kind != "dashline" else 20
        f.text(x + used + 7, y, text, size=12, anchor="start")
        x += used + 7 + tw(text, 12) + 24


def run_names(after_tags):
    return ["기준선"] + [f"개선 {i}차" for i in range(1, len(after_tags) + 1)]


def alert_before_after():
    comp = gf.alert_comparison()
    if comp is None:
        return
    runs = gf.comparison_runs(comp)
    after_tags = [gf.run_tag(r) for r in comp["after_runs"]]
    fills = ["#ffffff"] + RUN_FILLS[:len(after_tags)]
    n_slot = len(fills)

    # 줄: (시나리오, 원인 알림 또는 None, 그 시나리오의 첫 줄인가)
    rows = []
    for n in runs:
        alerts = list(comp["scenarios"][n]["before"]["cause_latency_seconds"])
        rows += [(n, a, k == 0) for k, a in enumerate(alerts)] or [(n, None, True)]
    lat_values = [v for n, alert, _ in rows if alert for r in [runs[n][0]] + runs[n][1]
                  for v in [r["first"].get(alert)] if v is not None]
    step = next((s for s in (10, 20, 30, 60, 100, 120, 200, 300, 600) if max(lat_values) / s <= 10), 600)
    axis_max = -(-int(max(lat_values) + 1) // step) * step
    top_count = max(len(r["firing"]) for b, a in runs.values() for r in [b] + a)

    top, pitch = 14, 13
    row_h = pitch * n_slot + 7
    axis_y = top + len(rows) * row_h + 4
    ax0, ax1 = 118, 268      # (a) 통지 수
    lab_x = 318              # 원인 알림 이름
    bx0, bx1 = 470, 780      # (b) 감지 시간
    f = Fig(W, axis_y + 76)

    def slot_y(cy, j):
        return cy + (j - (n_slot - 1) / 2) * pitch

    def slot(r):
        return 0 if r is runs_before else 1 + after_tags.index(gf.run_tag(r["run"]))

    for i, (name, alert, first) in enumerate(rows):
        cy = top + i * row_h + row_h / 2
        runs_before, afters = runs[name]
        if first:
            f.text(20, cy + 4.5, name, size=13, anchor="start")
            for r in [runs_before] + afters:
                j, count = slot(r), len(r["firing"])
                y = slot_y(cy, j)
                w = count * (ax1 - ax0) / top_count
                if count:
                    f.rect(ax0, y - 4.5, w, 9, rx=0, sw=1.0, fill=fills[j])
                f.text(ax0 + w + 6, y + 4, str(count), size=12, anchor="start")
        if alert:
            f.text(lab_x, cy + 4.5, alert, size=13, anchor="start")
            for r in [runs_before] + afters:
                v = r["first"].get(alert)
                if v is not None:
                    j = slot(r)
                    f.dot(bx0 + v * (bx1 - bx0) / axis_max, slot_y(cy, j), r=4, sw=1.0, fill=fills[j])
    xaxis(f, ax0, ax1, axis_y, top_count, 1, "건", top=top)
    xaxis(f, bx0, bx1, axis_y, axis_max, step, "초", top=top)
    sub(f, (ax0 + ax1) / 2, axis_y + 42, "a", "발생 통지 수")
    sub(f, (bx0 + bx1) / 2, axis_y + 42, "b", "원인 알림 감지 시간")
    marks_legend(f, 20, axis_y + 68, [("box", fill, s) for fill, s in zip(fills, run_names(after_tags))])
    f.save("alert-before-after")


def db_down_timeline(scenario="db-down"):
    comp = gf.alert_comparison()
    if comp is None:
        return
    before, afters = gf.comparison_runs(comp)[scenario]
    panels = list(zip(run_names(afters), [before] + afters))
    cause = list(comp["scenarios"][scenario]["before"]["cause_latency_seconds"])
    seen = [a for _, r in panels for _, alerts in r["firing"] for a, _ in alerts] + \
           [a for _, r in panels for a in (r["suppressed"] or {})]
    lanes = cause + [a for a in dict.fromkeys(seen) if a not in cause]
    latest = max([r["restore"] for _, r in panels] + [t for _, r in panels for t, _ in r["firing"]])
    step = 20
    axis_max = -(-int(latest + 30) // step) * step
    x0, x1 = 240, 780

    def sx(sec):
        return x0 + sec * (x1 - x0) / axis_max

    lane_h, gap, top = 24, 12, 12
    panel_h = len(lanes) * lane_h
    axis_y = top + len(panels) * (panel_h + gap) - gap + 6
    f = Fig(W, axis_y + 74)
    for p, (title, r) in enumerate(panels):
        ptop = top + p * (panel_h + gap)
        if p:
            f.line(20, ptop - gap / 2, x1, ptop - gap / 2, sw=0.8, stroke=GREY)
        f.text(20, ptop + panel_h / 2 + 4.5, title, size=13, anchor="start")
        rx = sx(r["restore"])
        for k, lane in enumerate(lanes):
            ry = ptop + k * lane_h + lane_h / 2
            f.text(96, ry + 4.5, lane, size=13, anchor="start")
            f.line(x0, ry, x1, ry, sw=0.8, stroke=GREY)
            # 장애를 되돌리기 직전의 Alertmanager 상태. 속이 빈 원으로 "보내지 않았다"를 나타낸다.
            if (r["suppressed"] or {}).get(lane):
                f.dot(rx - 9, ry, r=4, sw=1.0)
            for t, alerts in r["firing"]:
                if any(a == lane for a, _ in alerts):
                    f.dot(sx(t), ry, r=4, sw=1.0, fill=INK)
        f.line(rx, ptop, rx, ptop + panel_h, dashed=True, sw=1.0)
    xaxis(f, x0, x1, axis_y, axis_max, step, "초", top=top)
    f.text((x0 + x1) / 2, axis_y + 40, "장애 주입 뒤 경과 시간", size=13)
    marks_legend(f, 20, axis_y + 66, [("dot", INK, "발생 통지"), ("dot", "#ffffff", "억제된 알림"),
                                      ("dashline", None, "장애를 되돌린 시각")])
    f.save("db-down-timeline")


def inhibition():
    inhibits = gf.inhibit_rules()
    if not inhibits:
        sys.exit("inhibition: observability/alertmanager.yml에 inhibit_rules가 없다")
    rules = gf.alert_rules()
    her = gf.alert_rule("HighErrorRate")
    # 12/2부터 unless 절에 조건이 하나 더 있다(DB 서버의 수집 상태). 그림에는 첫 조건을 그린다.
    guard = re.search(r"unless on \(\)\s*\((min_over_time\((\w+)\[(\w+)\]\)\s*==\s*0)(\s+or\s+.*)?\)\s*$", her["expr"])
    if not guard:
        sys.exit("inhibition: HighErrorRate의 식에서 unless 절을 찾지 못했다. 그림을 고쳐야 한다")

    # 자리는 지금의 규칙 구조(원인 → 증상의 두 단 사슬과 따로 떨어진 한 쌍)에 맞춰 정했다. 규칙이 달라지면 멈춘다.
    bw, bh = 170, 44
    c0, c1, c2 = 40, 300, 610
    pos = {"CephOsdDown": (c0, 22), "CephNotHealthy": (c1, 22), "PostgresDown": (c0, 150),
           "ServiceProbeFailed": (c1, 150), "HighErrorRate": (c2, 112), "TargetDown": (c2, 188)}
    edges = [(r["source"], t, r["equal"]) for r in inhibits for t in r["targets"]]
    expected = {("PostgresDown", "ServiceProbeFailed"), ("PostgresDown", "HighErrorRate"),
                ("ServiceProbeFailed", "TargetDown"), ("ServiceProbeFailed", "HighErrorRate"),
                ("CephOsdDown", "CephNotHealthy")}
    if {(s, t) for s, t, _ in edges} != expected:
        sys.exit("inhibition: 억제 규칙이 그림의 배치와 다르다. 그림을 고쳐야 한다")
    for name in pos:
        if name not in rules:
            sys.exit(f"inhibition: 억제 규칙이 가리키는 {name}이 규칙 파일에 없다")

    f = Fig(W, 280)

    def inhibit(pts):
        f._path(pts, True, 1.0, INK, arrow=False)
        f.cross(pts[-1][0], pts[-1][1], r=4)

    for src, tgt, equal in edges:
        (sx, sy), (tx, ty) = pos[src], pos[tgt]
        if sy == ty:
            inhibit([(sx + bw, sy + bh / 2), (tx - 9, ty + bh / 2)])
        elif src == "PostgresDown":
            # 가운데 단을 건너뛰는 길. 위로 돌아간다.
            inhibit([(sx + bw / 2, sy), (sx + bw / 2, ty + 12), (tx - 9, ty + 12)])
        else:
            mid = (sx + bw + tx) / 2 + 30
            y = ty + (bh - 12 if ty < sy else 12)
            inhibit([(sx + bw, sy + bh / 2), (mid, sy + bh / 2), (mid, y), (tx - 9, y)])
    eq = next((e for s, _, e in edges if s == "ServiceProbeFailed" and e), None)
    if eq:
        f.label(c1 + bw + (c2 - c1 - bw) / 4 + 15, 150 + bh / 2 - 7, f"같은 {' · '.join(eq)}", size=12)
    for name, (x, y) in pos.items():
        node(f, x, y, bw, bh, name, f"for {gf.dur_ko(rules[name]['for'])}")

    # 규칙 식의 unless 절: 알림이 생기기 전에 막는다
    cx = c2 + bw / 2
    diamond(f, cx, 44, 230, 68, f"{guard.group(2)} = 0", f"최근 {gf.dur_ko(guard.group(3))}")
    f.line(cx, 78, cx, 103, sw=1.0)
    f.cross(cx, 103, r=4)

    marks_legend(f, 40, 264, [("dashx", None, "통지 억제 · Alertmanager inhibit_rules"),
                              ("solidx", None, "발생 차단 · 규칙 식의 unless 절")])
    f.save("inhibition")


def hardening_lynis():
    rows = gf.hardening_audit()
    if rows is None:
        return
    top, row_h, pitch = 14, 36, 13
    axis_y = top + len(rows) * row_h + 4
    ax0, ax1 = 120, 400      # (a) 강화 지수
    bx0, bx1 = 480, 760      # (b) 지적 건수
    s_step = 10
    s_max = -(-(max(max(r["suggestions"]) for r in rows) + 1) // s_step) * s_step
    fills = ["#ffffff", FILL]
    f = Fig(W, axis_y + 76)
    for i, r in enumerate(rows):
        cy = top + i * row_h + row_h / 2
        f.text(20, cy + 4.5, r["host"], size=13, anchor="start")
        for x0, x1, vmax, pair in ((ax0, ax1, 100, r["index"]), (bx0, bx1, s_max, r["suggestions"])):
            for j, v in enumerate(pair):
                y = cy + (j - 0.5) * pitch
                w = v * (x1 - x0) / vmax
                if v:
                    f.rect(x0, y - 4.5, w, 9, rx=0, sw=1.0, fill=fills[j])
                f.text(x0 + w + 6, y + 4, str(v), size=12, anchor="start")
    xaxis(f, ax0, ax1, axis_y, 100, 20, "", top=top)
    xaxis(f, bx0, bx1, axis_y, s_max, s_step, "건", top=top)
    sub(f, (ax0 + ax1) / 2, axis_y + 42, "a", "Lynis 강화 지수")
    sub(f, (bx0 + bx1) / 2, axis_y + 42, "b", "지적 건수")
    marks_legend(f, 20, axis_y + 68, [("box", fills[0], "하드닝 전"), ("box", fills[1], "하드닝 후")])
    f.save("hardening-lynis")


FIGS = {"alert-before-after": alert_before_after, "db-down-timeline": db_down_timeline,
        "inhibition": inhibition, "hardening-lynis": hardening_lynis}
