"""논문용 그림: 알림 개선 전후, db-down 통지 시간선, 억제 구조, 하드닝 전후의 Lynis 강화 지수."""
import re
import sys

import gen_figures as gf
from gen_figures import Fig, SUB, cbox, ctitle, ref  # noqa: F401

W = 820
GREY = "#555555"


def tw(s, size=13):
    return gf.text_width(s, size)


def alert_before_after():
    comp = gf.alert_comparison()
    if comp is None:
        return
    runs = gf.comparison_runs(comp)
    after_tags = [gf.run_tag(r) for r in comp["after_runs"]]
    fills = gf.run_fills(after_tags)
    total, missed = comp["firing_notifications_total"], comp["cause_missed_total"]

    # 감지 시간 칸의 줄: (시나리오, 원인 알림)
    lat_rows = [(n, alert) for n in runs for alert in comp["scenarios"][n]["before"]["cause_latency_seconds"]]
    lat_values = [v for n, alert in lat_rows for r in [runs[n][0]] + runs[n][1] for v in [r["first"].get(alert)] if v is not None]
    step = next((s for s in (10, 20, 30, 60, 100, 120, 200, 300, 600) if max(lat_values) / s <= 10), 600)
    axis_max = -(-int(max(lat_values) + 1) // step) * step

    row_h, rows_top = 48, 444
    axis_y = rows_top + len(lat_rows) * row_h - 6
    f = Fig(W, axis_y + 66)

    # (가) 발생 통지 수
    ctitle(f, 20, 28, "(가) 시나리오 한 번에 수신기가 받은 발생(firing) 통지 수")
    lx = 70
    f.rect(lx, 42, 18, 13, sw=2.2, rx=0)
    f.text(lx + 26, 54, "전 (기준선)", size=13, anchor="start")
    lx += 50 + tw("전 (기준선)")
    for tag in after_tags:
        f.rect(lx, 42, 18, 13, sw=1.2, rx=0, fill=fills[tag])
        f.text(lx + 26, 54, f"후 ({tag})", size=13, anchor="start")
        lx += 50 + tw(f"후 ({tag})")
    base_y, unit = 236, 26
    top_count = max(len(r["firing"]) for b, a in runs.values() for r in [b] + a)
    f.line(50, base_y, 800, base_y, sw=1.5)
    f.line(50, base_y, 50, base_y - top_count * unit - 12, sw=1.2)
    for k in range(top_count + 1):
        f.line(45, base_y - k * unit, 50, base_y - k * unit)
        f.text(34, base_y - k * unit + 5, str(k), size=13)
    f.text(34, base_y - top_count * unit - 20, "건", size=13, fill=SUB)
    pitch = 732 / len(runs)
    for i, (name, (before, afters)) in enumerate(runs.items()):
        gx = 72 + i * pitch
        bars = [(len(before["firing"]), "#ffffff", 2.2)] + [(len(r["firing"]), fills[gf.run_tag(r["run"])], 1.2) for r in afters]
        for j, (count, fill, sw) in enumerate(bars):
            x = gx + j * 32
            if count:
                f.rect(x, base_y - count * unit, 26, count * unit, sw=sw, rx=0, fill=fill)
            else:
                f.line(x, base_y, x + 26, base_y, sw=3)
            f.text(x + 13, base_y - count * unit - 7, str(count), size=13, weight="bold")
        f.text(gx + (len(bars) * 32 - 6) / 2, base_y + 22, name, size=13, weight="bold")
    f.rect(20, 276, 780, 58, sw=2.4)
    f.text(W / 2, 300, f"발생 통지 합계 {total['before']}건 → {total['after']}건  ·  "
           f"도착하지 않은 원인 알림 {missed['before']}건 → {missed['after']}건", size=15, weight="bold")
    f.text(W / 2, 322, "후가 두 번인 시나리오는 마지막 실행을 센다", size=13, fill=SUB)

    # (나) 감지 시간
    f.line(20, 352, 800, 352, sw=1, stroke=GREY)
    ctitle(f, 20, 380, "(나) 원인 알림의 감지 시간")
    f.text(20, 402, "장애를 낸 시각부터 그 알림이 담긴 첫 발생 통지가 도착하기까지", size=13, anchor="start", fill=SUB)
    x0, x1 = 178, 672

    def sx(sec):
        return x0 + sec * (x1 - x0) / axis_max

    prev = None
    for i, (name, alert) in enumerate(lat_rows):
        ry = rows_top + i * row_h
        before, afters = runs[name]
        if name != prev:
            f.text(20, ry - 4, name, size=13, anchor="start", weight="bold")
            f.text(20, ry + 14, alert, size=13, anchor="start")
            prev = name
        else:
            f.text(20, ry + 5, alert, size=13, anchor="start")
        f.line(x0, ry - 9, x1, ry - 9, sw=0.6, stroke="#bbbbbb")
        f.line(x0, ry + 9, x1, ry + 9, sw=0.6, stroke="#bbbbbb")
        b = before["first"].get(alert)
        if b is not None:
            f.dot(sx(b), ry - 9)
        said = []
        for r in afters:
            v, tag = r["first"].get(alert), gf.run_tag(r["run"])
            said.append(str(v) if v is not None else "미도착")
            if v is not None:
                f.dot(sx(v), ry + 9, fill=fills[tag])
        f.text(x1 + 14, ry - 4, f"전 {b if b is not None else '미도착'}", size=13, anchor="start", fill=SUB)
        f.text(x1 + 14, ry + 14, f"후 {' · '.join(said)}", size=13, anchor="start", fill=SUB)
    f.line(x0, axis_y, x1, axis_y, sw=1.5)
    for sec in range(0, axis_max + 1, step):
        f.line(sx(sec), axis_y - 5, sx(sec), axis_y + 5)
        f.text(sx(sec), axis_y + 22, str(sec), size=13)
    f.text(x1 + 18, axis_y + 22, "초", size=13, anchor="start", fill=SUB)
    f.text(W / 2, axis_y + 50, "원 하나가 실행 한 번 · 윗줄 흰 원: 전 · 아랫줄 채운 원: 후(값은 실행한 순서대로)", size=13, fill=SUB)
    f.save("alert-before-after")


def db_down_timeline(scenario="db-down"):
    comp = gf.alert_comparison()
    if comp is None:
        return
    before, afters = gf.comparison_runs(comp)[scenario]
    panels = [("기준선", before)] + [(f"개선 {i}차 ({gf.run_tag(r['run'])})", r) for i, r in enumerate(afters, 1)]
    cause = list(comp["scenarios"][scenario]["before"]["cause_latency_seconds"])
    seen = [a for _, r in panels for _, alerts in r["firing"] for a, _ in alerts] + \
           [a for _, r in panels for a in (r["suppressed"] or {})]
    lanes = cause + [a for a in dict.fromkeys(seen) if a not in cause]
    latest = max([r["restore"] for _, r in panels] + [t for _, r in panels for t, _ in r["firing"]])
    step = 20
    axis_max = -(-int(latest + 30) // step) * step
    x0, x1, right = 185, 780, 800

    def sx(sec):
        return x0 + sec * (x1 - x0) / axis_max

    lane_h, head = 54, 113
    panel_h = head + (len(lanes) - 1) * lane_h + 42
    first_top, gap = 12, 10
    f = Fig(W, first_top + len(panels) * (panel_h + gap) + 94)
    for p, (title, r) in enumerate(panels):
        top = first_top + p * (panel_h + gap)
        used = f"docs/reports/alerts/{r['run']}/"
        am = used + "alertmanager-used.yml"
        f.rect(20, top, 780, panel_h, sw=1, stroke=GREY, rx=6)
        ctitle(f, 34, top + 24, title)
        f.text(786 - tw(r["run"]), top + 24, r["run"], size=13, anchor="start", fill=SUB)
        info = [f"발생 통지 {len(r['firing'])}건",
                f"group_by [{', '.join(gf.group_by_labels(am))}]",
                f"group_wait {gf.dur_ko(gf.alertmanager_setting('group_wait', am))}",
                f"억제 규칙 {len(gf.inhibit_rules(am))}개",
                "HighErrorRate 식에 unless 절 " + ("있음" if "unless" in gf.alert_rules(used + "rules-used.yml")["HighErrorRate"]["expr"] else "없음")]
        f.text(34, top + 45, " · ".join(info), size=13, anchor="start", fill=SUB)
        rx = sx(r["restore"])
        f.line(x0, top + 77, x0, top + panel_h - 10, sw=1.2)
        f.line(rx, top + 77, rx, top + panel_h - 10, dashed=True, sw=1)
        f.text(x0, top + 69, "장애를 냄 0초", size=13, fill=SUB)
        f.text(rx, top + 69, f"장애를 되돌림 {r['restore']:.1f}초", size=13, fill=SUB)

        def place(x, s):
            """이름표의 가운데 x. 되돌린 시각의 점선과 왼쪽 세로선에 걸치지 않게 민다. 자리가 없으면 None."""
            w = tw(s) + 6
            lo = x - w / 2
            if lo < rx + 8 and lo + w > rx - 8:
                lo = rx + 8 if x >= rx else rx - 8 - w
            lo = max(x0 + 6, min(lo, right - w))
            if lo < rx + 8 and lo + w > rx - 8:
                return None
            return lo + w / 2

        for k, lane in enumerate(lanes):
            ry = top + head + k * lane_h
            f.text(34, ry + 5, lane, size=13, anchor="start", weight="bold" if lane in cause else "normal")
            f.line(x0, ry, x1, ry, sw=0.6, stroke="#bbbbbb")
            marks = sorted((t, [h for a, h in alerts if a == lane]) for t, alerts in r["firing"] if any(a == lane for a, _ in alerts))
            held = (r["suppressed"] or {}).get(lane)
            if held:
                # 장애를 되돌리기 직전의 Alertmanager 상태. 속이 빈 원으로 "보내지 않았다"를 나타낸다.
                f.dot(rx - 16, ry, r=6)
                s = f"억제됨 · {', '.join(sorted(h for h in held if h))}"
                f.text(rx - 30 - tw(s), ry - 10, s, size=13, anchor="start", weight="bold")
            last_x, below = None, False
            for t, hosts in marks:
                x = sx(t)
                below = (not below) if last_x is not None and x - last_x < 260 else False
                last_x = x
                f.dot(x, ry, fill="#000000")
                s_host = ", ".join(h for h in hosts if h)
                s_time = f"{t:.1f}초" + (f" (+{t - r['restore']:.1f}초)" if t > r["restore"] else "")
                one = f"{s_host} · {s_time}"
                ys = (ry + 24, ry + 42) if below else (ry - 31, ry - 13)
                if place(x, one) is not None:
                    f.text(place(x, one), ys[0] if below else ys[1], one, size=13)
                else:
                    for s, y in zip((s_host, s_time), ys):
                        f.text(place(x, s) or x, y, s, size=13)
            if not marks and not held:
                s = "통지 없음"
                if r["held_alerts"] is not None and lane not in r["held_alerts"]:
                    s = "통지 없음 · 되돌리기 직전에도 발생해 있지 않았다"
                f.text(x0 + 14, ry - 9, s, size=13, anchor="start", fill=SUB)
    axis_y = first_top + len(panels) * (panel_h + gap) + 6
    f.line(x0, axis_y, x1, axis_y, sw=1.5)
    for sec in range(0, axis_max + 1, step):
        f.line(sx(sec), axis_y - 5, sx(sec), axis_y + 5)
        f.text(sx(sec), axis_y + 22, str(sec), size=13)
    f.text(x1 + 16, axis_y + 22, "초", size=13, anchor="start", fill=SUB)
    f.text(x0 - 20 - tw("장애를 낸 시각부터"), axis_y + 22, "장애를 낸 시각부터", size=13, anchor="start", fill=SUB)

    ly = axis_y + 52
    f.dot(30, ly - 5, fill="#000000")
    s = "수신기에 도착한 발생(firing) 통지 한 건"
    f.text(42, ly, s, size=13, anchor="start", fill=SUB)
    lx = 42 + tw(s) + 28
    f.dot(lx, ly - 5, r=6)
    f.text(lx + 12, ly, "되돌리기 직전에 Alertmanager가 억제하고 있던 알림(통지되지 않음)", size=13, anchor="start", fill=SUB)
    f.text(24, ly + 22, "(+N초): 장애를 되돌린 뒤 N초에 도착 · 굵은 이름: 원인 알림 · 해소 통지는 그리지 않았다", size=13, anchor="start", fill=SUB)
    f.save("db-down-timeline")


def inhibition():
    comp = gf.alert_comparison()
    inhibits = gf.inhibit_rules()
    if not inhibits:
        sys.exit("inhibition: observability/alertmanager.yml에 inhibit_rules가 없다")
    rules = gf.alert_rules()
    group_wait = gf.dur_ko(gf.alertmanager_setting("group_wait"))
    her = gf.alert_rule("HighErrorRate")
    # 12/2부터 unless 절에 조건이 하나 더 있다(DB 서버의 수집 상태). 첫 조건을 읽고, 둘째가 있는지도 본다.
    guard = re.search(r"unless on \(\)\s*\((min_over_time\((\w+)\[(\w+)\]\)\s*==\s*0)(\s+or\s+.*)?\)\s*$", her["expr"])
    if not guard:
        sys.exit("inhibition: HighErrorRate의 식에서 unless 절을 찾지 못했다. 그림을 고쳐야 한다")

    def rule_box(x, y, name, w=180, sw=1.2):
        if name not in rules:
            sys.exit(f"inhibition: 억제 규칙이 가리키는 {name}이 규칙 파일에 없다")
        cbox(f, x, y, w, 58, name, f"for {gf.dur_ko(rules[name]['for'])} · {rules[name]['severity']}", sw=sw)

    row_h, g1 = 122, 14
    g1h = len(inhibits) * row_h + 56
    g2 = g1 + g1h + 14
    g2h = 208
    f = Fig(W, g2 + g2h + 14)
    f.rect(20, g1, 780, g1h, sw=1, stroke=GREY, rx=6)
    ctitle(f, 34, g1 + 23, "Alertmanager의 inhibit_rules · 통지 단계에서 막는다 (observability/alertmanager.yml)")
    f.text(124, g1 + 49, "원인 알림", size=13, weight="bold")
    f.text(599, g1 + 49, "억제되는 증상 알림", size=13, weight="bold")
    for i, rule in enumerate(inhibits):
        y = g1 + 82 + i * row_h
        f.text(34, y - 10, f"규칙 {i + 1}: {rule['why']}", size=13, anchor="start", fill=SUB)
        rule_box(34, y, rule["source"], sw=2.4)
        f.arrow([(214, y + 29), (412, y + 29)], sw=1.5)
        f.text(313, y + 21, "억제", size=13)
        f.text(313, y + 48, f"{' · '.join(rule['equal'])} 라벨이 같을 때만" if rule["equal"] else "라벨 조건 없음(모든 호스트)", size=13, fill=SUB)
        for j, target in enumerate(rule["targets"]):
            rule_box(412 + j * 194, y, target)
        src_for = rules[rule["source"]]["for"]
        tgt_fors = sorted({rules[t]["for"] for t in rule["targets"]}, key=gf.dur_seconds)
        f.text(34, y + 79, f"먼저 도착하기 위한 설정값: 원인 for {gf.dur_ko(src_for)} · "
               f"증상 for {' · '.join(gf.dur_ko(t) for t in tgt_fors)}, 통지는 + group_wait {group_wait}", size=13, anchor="start")

    f.rect(20, g2, 780, g2h, sw=1, stroke=GREY, rx=6)
    ctitle(f, 34, g2 + 23, "규칙 식의 unless 절 · 알림이 생기기 전에 막는다 (observability/rules/ti.yml, vmalert가 평가)")
    y = g2 + 42
    window = gf.dur_ko(guard.group(3))
    cbox(f, 34, y, 290, 58, f"최근 {window} 안에 DB가 내려간 적 있음", guard.group(1), sw=2.4)
    f.arrow([(324, y + 29), (500, y + 29)], sw=1.5)
    f.text(412, y + 21, "unless on ()", size=13)
    f.text(412, y + 48, "모든 호스트에 적용", size=13, fill=SUB)
    rule_box(500, y, "HighErrorRate", w=200)
    if guard.group(4):
        f.text(34, y + 79, "또는 같은 기간에 DB 서버의 수집이 내려간 적 있음(12/2 추가)", size=13, fill=SUB, anchor="start")
    f.text(34, y + 106, "억제는 원인 알림이 발생 중일 때만 걸린다. DB가 돌아와 억제가 풀려도 1분 평균 오류율에는 장애의 흔적이 남는다.",
           size=13, anchor="start")
    runs = gf.comparison_runs(comp).get("db-down") if comp else None
    if runs:
        said = []
        for r in runs[1]:
            ts = [t for t, al in r["firing"] if any(a == "HighErrorRate" for a, _ in al)]
            has = "unless" in gf.alert_rules(f"docs/reports/alerts/{r['run']}/rules-used.yml")["HighErrorRate"]["expr"]
            said.append(f"{gf.run_tag(r['run'])}(unless 절 {'있음' if has else '없음'}): "
                        + (f"되돌린 뒤 {ts[0] - r['restore']:.1f}초에 통지" if ts else "통지 0건"))
        f.text(34, y + 132, "db-down의 HighErrorRate 통지 (실행별 원자료)", size=13, anchor="start", weight="bold")
        f.text(34, y + 152, "  →  ".join(said), size=13, anchor="start")
    f.save("inhibition")


def lbox(f, x, y, w, h, lines, sw=1.2):
    """여러 줄 상자. lines는 (글, 제목인가)의 목록이고 빈 글은 반 줄을 띈다."""
    f.rect(x, y, w, h, sw=sw)
    heights = [10 if not s else 20 for s, _ in lines]
    cy = y + h / 2 - sum(heights) / 2
    for (s, head), hh in zip(lines, heights):
        if s:
            f.text(x + w / 2, cy + 15, s, size=15 if head else 13, weight="bold" if head else "normal",
                   fill=gf.INK if head else SUB)
        cy += hh


def hardening_lynis():
    rows = gf.hardening_audit()
    if rows is None:
        return
    n = len(rows)
    row_h, top = 50, 118
    axis_y = top + n * row_h - 14
    x0, x1 = 120, 500

    def sx(v):
        return x0 + v * (x1 - x0) / 100

    sy = axis_y + 44
    by, bh = sy + 46, 170
    f = Fig(W, by + bh + 16)
    ctitle(f, 20, 28, "(가) Lynis 강화 지수 (hardening index, 0~100)")
    f.rect(420, 16, 18, 13, sw=2.2, rx=0)
    f.text(446, 28, "전 (before.json)", size=13, anchor="start")
    f.rect(600, 16, 18, 13, sw=1.2, rx=0, fill="#000000")
    f.text(626, 28, "후 (after.json)", size=13, anchor="start")
    cols = [(600, "지적 건수", "(suggestion)"), (700, "경고 건수", "(warning)"), (776, "검사 수", "")]
    for cx, head, sub in cols:
        f.text(cx, 62 if sub else 79, head, size=13, weight="bold")
        if sub:
            f.text(cx, 79, sub, size=13, weight="bold")
    f.text(20, 79, "VM", size=13, anchor="start", weight="bold")

    for i, r in enumerate(rows):
        ry = top + i * row_h
        f.text(20, ry + 5, r["host"], size=13, anchor="start", weight="bold")
        (ib, ia), (sb, sa), (tb, ta) = r["index"], r["suggestions"], r["tests"]
        f.rect(x0, ry - 17, sx(ib) - x0, 14, sw=2.2, rx=0)
        f.text(sx(ib) + 10, ry - 5, str(ib), size=13, anchor="start", weight="bold")
        f.rect(x0, ry + 3, sx(ia) - x0, 14, sw=1.2, rx=0, fill="#000000")
        f.text(sx(ia) + 10, ry + 15, str(ia), size=13, anchor="start", weight="bold")
        f.text(cols[0][0], ry + 5, f"{sb} → {sa}", size=13)
        f.text(cols[1][0], ry + 5, f"{len(r['warnings'][0])} → {len(r['warnings'][1])}", size=13)
        f.text(cols[2][0], ry + 5, str(tb) if tb == ta else f"{tb} → {ta}", size=13)
    f.line(x0, top - 26, x0, axis_y, sw=1.2)
    f.line(x0, axis_y, x1, axis_y, sw=1.5)
    for v in range(0, 101, 20):
        f.line(sx(v), axis_y - 5, sx(v), axis_y + 5)
        f.text(sx(v), axis_y + 22, str(v), size=13)
    f.text(x1 + 20, axis_y + 22, "강화 지수", size=13, anchor="start", fill=SUB)

    # (나) 지적 항목의 변화. 호스트마다 다를 수 있으므로 모든 호스트에 공통인 것과 일부에만 있는 것을 가른다.
    def common(key):
        sets = [set(r[key]) for r in rows]
        return sorted(set.intersection(*sets)), sorted(set.union(*sets) - set.intersection(*sets))

    gone_all, gone_some = common("gone")
    fewer_all, fewer_some = common("fewer")
    new_any = sorted({i for r in rows for i in r["new"]} | {i for r in rows for i in r["more"]})
    warn_left = sorted({w for r in rows for w in r["warnings"][1]})
    warn_gone = sorted({w for r in rows for w in r["warnings"][0]} - set(warn_left))

    f.line(20, sy, 800, sy, sw=1, stroke=GREY)
    ctitle(f, 20, sy + 28, "(나) 전후로 달라진 지적 항목 (Lynis 검사 ID, 전후 결과의 suggestions[]를 견줘 계산)")
    lines = [(f"사라진 지적: ID {len(gone_all)}종", True), (f"VM {n}대 모두", False)] + [(gf.lynis_id(i), False) for i in gone_all]
    if gone_some:
        lines.append(("일부 VM만: " + ", ".join(gone_some), False))
    lbox(f, 20, by, 250, bh, lines, sw=2.4)
    lines = [("같은 ID인데 건수가 준 지적", True)]
    for i in fewer_all:
        pairs = sorted({r["fewer"][i] for r in rows})
        lines += [(gf.lynis_id(i), False), (" / ".join(f"{b}건 → {a}건" for b, a in pairs), False)]
    if fewer_some:
        lines.append(("일부 VM만: " + ", ".join(fewer_some), False))
    if not fewer_all and not fewer_some:
        lines.append(("없음", False))
    lines += [("", False), ("새로 생기거나 늘어난 지적", True), (", ".join(new_any) if new_any else "없음", False)]
    lbox(f, 285, by, 250, bh, lines)
    lines = [("남은 것 (후)", True),
             (f"지적 {gf.range_ko([r['suggestions'][1] for r in rows], '건')} · ID {gf.range_ko([r['ids'][1] for r in rows], '종')} (VM별)", False),
             ("하나씩 검토하지 않았다", False), ("", False),
             ("경고 " + (", ".join(gf.lynis_id(w) for w in warn_left) if warn_left else "없음"), False),
             (f"VM {sum(1 for r in rows if r['warnings'][1])}대에 남아 있다", False)]
    if warn_gone:
        lines.append((f"사라진 경고 {', '.join(warn_gone)}", False))
    lbox(f, 550, by, 250, bh, lines)
    f.save("hardening-lynis")


FIGS = {"alert-before-after": alert_before_after, "db-down-timeline": db_down_timeline,
        "inhibition": inhibition, "hardening-lynis": hardening_lynis}
