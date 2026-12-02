"""논문용 그림: 4단계 관측성(관측 스택 구조, 알림 순서, 신호 고르기, 알림 훈련)."""
import sys

import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import FILL, GREY, node, cyl, doc, diamond, zone, flow, legend, sub

W = 820


def tw(s, size=13):
    return gf.text_width(s, size)


def wait_bar(f, x, y, h, label):
    """생명선 위의 대기 구간(옅은 회색 막대)과 오른쪽 이름표."""
    f.rect(x - 5, y, 10, h, rx=0, sw=1.0, fill=FILL)
    f.text(x + 12, y + h / 2 + 5, label, size=13, anchor="start")


def break_mark(f, x, y0, y1):
    """축이나 막대를 끊는 표시(빗금 두 줄)."""
    f.rect(x - 3, y0 - 1, 6, y1 - y0 + 2, stroke="none", rx=0)
    for dx in (-3, 3):
        f.line(x + dx - 2, y1 + 3, x + dx + 2, y0 - 3, sw=1.0)


# ---------------------------------------------------------------------------
def observability_stack():
    port = {k: gf.group_var(f"{k}_port") for k in ("node_exporter", "ceph_exporter")}
    scrape = gf.dur_ko(gf.obs_intervals()["scrape"])
    retention, log_days = gf.dur_ko(gf.group_var("vm_retention")), gf.group_var("log_retention_days")
    n_rules = len(gf.alert_rules())
    n_boards = len(list((gf.ROOT / "observability/dashboards").glob("*.json")))
    hport = gf.group_var("haproxy_metrics_port")
    scrape_tpl = (gf.ROOT / "ansible/roles/victoriametrics/templates/scrape.yml.j2").read_text(encoding="utf-8")
    probe_job = scrape_tpl.split("job_name: probe")[1].split("job_name:")[0]
    if "job_name: haproxy" not in scrape_tpl or "groups['lb']" not in probe_job:
        sys.exit("observability-stack: scrape.yml.j2에 haproxy 수집이나 로드밸런서 경유 탐침이 없다. 그림을 고쳐야 한다")

    f = Fig(W, 432)
    sx, sw, sr = 160, 130, 290      # 수집 대상 열
    bus = 346                       # 수집 선이 모이는 세로선
    ax, aw, ar = 388, 124, 512      # 관측 서버 안 첫 열(저장소)
    bx, bw, bc = 572, 120, 632      # 둘째 열(평가 · 통지)

    zone(f, 10, 10, 306, 308, "서비스 네트워크 ti-svc · VM 6대")
    zone(f, 10, 330, 306, 64, "호스트")
    zone(f, 372, 10, 438, 384, "관측 서버 ti-obs-1")

    # 수집 대상
    node(f, 24, 48, 96, 40, "auditd")
    node(f, sx, 48, sw, 40, "Fluent Bit", "모든 VM")
    flow(f, [(120, 68), (sx, 68)])
    doc(f, 24, 100, 96, 40, "백업 결과", "파일")
    node(f, sx, 100, sw, 40, "node exporter", "모든 VM")
    flow(f, [(120, 120), (sx, 120)])
    node(f, sx, 152, sw, 40, "Ceph mgr", "ti-backup-1")
    f.rect(154, 204, 142, 104, rx=0, sw=0.8, stroke=GREY, dashed=True)
    f.text(84, 260, "탐침 대상", size=12, anchor="start", fill=GREY)
    node(f, sx, 212, sw, 40, "HAProxy", "ti-lb-1")
    node(f, sx, 260, sw, 40, "앱 · Nginx", "ti-web-1 · 2")
    node(f, sx, 350, sw, 32, "점검 스크립트")

    # 관측 서버
    cyl(f, ax, 36, aw, 58, "OpenSearch", f"보관 {log_days}일")
    cyl(f, ax, 112, aw, 140, "VictoriaMetrics", f"수집 {scrape}", f"보관 {retention}")
    node(f, ax, 274, 84, 40, "blackbox", "exporter")
    node(f, 700, 45, 100, 40, "Grafana", f"대시보드 {n_boards}개")
    node(f, bx, 180, bw, 40, "vmalert", f"규칙 {n_rules}개")
    node(f, bx, 256, bw, 40, "Alertmanager")
    node(f, bx, 332, bw, 40, "알림 수신기", "ti-alert-sink")
    doc(f, 716, 332, 84, 40, "통지 기록", "JSONL")

    # 지표: 관측 서버가 가져간다(점선)
    f.line(bus, 78, bus, 268, dashed=True, sw=1.0)
    for y, s in ((78, ":2020"), (120, f":{port['node_exporter']}"), (172, f":{port['ceph_exporter']}"),
                 (232, f":{hport}"), (268, ":80")):
        f.line(sr, y, bus, y, dashed=True, sw=1.0)
        f.label((sr + bus) / 2 + 3, y - 5, s, size=12)
    flow(f, [(bus, 172), (ax, 172)], dashed=True)
    flow(f, [(ax, 294), (296, 294)], "/healthz", dashed=True)
    flow(f, [(430, 274), (430, 252)], dashed=True)
    # 로그와 호스트의 지표: 보내는 쪽이 민다(실선)
    flow(f, [(sr, 58), (ax, 58)])
    flow(f, [(sr, 366), (492, 366), (492, 250)])
    # 조회
    flow(f, [(ar, 65), (700, 65)], "조회")
    flow(f, [(ar, 135), (750, 135), (750, 85)], "조회", at=(606, 130))
    flow(f, [(ar, 200), (bx, 200)], "질의")
    # 알림(굵은 선)
    flow(f, [(bc, 220), (bc, 256)], sw=2.2)
    flow(f, [(bc, 296), (bc, 332)], "웹훅", at=(bc + 30, 318), sw=2.2)
    flow(f, [(bx + bw, 352), (716, 352)])

    legend(f, 10, 420, [("dashed", "주기적 수집 · 탐침"), ("solid", "전송 · 조회"), ("bold", "알림")])
    f.save("observability-stack")


# ---------------------------------------------------------------------------
def alert_sequence_1():
    """UML 순서도: 장애 발생부터 첫 통지까지."""
    gf.obs_intervals()
    gf.query_delay()   # 질의 지연 설정이 없으면 ④가 성립하지 않는다(없으면 멈춘다)
    xs = [80, 245, 410, 575, 740]
    heads = ["수집 대상 VM", "VictoriaMetrics", "vmalert", "Alertmanager", "알림 수신기"]
    end = 352
    f = Fig(W, end + 40)
    for x, name in zip(xs, heads):
        f.line(x, 42, x, end, dashed=True, sw=1.0, stroke=GREY)
        node(f, x - 65, 10, 130, 32, name)

    def msg(a, b, y, label, ret=False):
        pad = 5 if xs[a] < xs[b] else -5
        flow(f, [(xs[a] + pad, y), (xs[b] - pad, y)], label, dashed=ret)

    f.cross(xs[0], 62, r=5)
    f.text(xs[0] + 12, 67, "장애 발생", size=13, anchor="start")
    wait_bar(f, xs[0], 80, 22, "① 지표 갱신")
    msg(1, 0, 126, "② 수집")
    msg(0, 1, 150, "지표 값", ret=True)
    msg(2, 1, 178, "③ 규칙 식 질의")
    wait_bar(f, xs[1], 188, 22, "④ 질의 지연")
    msg(1, 2, 226, "시계열", ret=True)
    wait_bar(f, xs[2], 236, 22, "⑤ for 대기")
    msg(2, 3, 278, "발생 알림")
    wait_bar(f, xs[3], 288, 22, "⑥ 묶음 대기")
    msg(3, 4, 330, "웹훅 통지")

    legend(f, 10, end + 28, [("solid", "요청 · 전송"), ("dashed", "응답"), ("shade", "대기 구간")])
    f.save("alert-sequence-1")


def alert_sequence_2():
    """(a) 단계별로 감지 시간에 보태는 대기(설정값)를 시간축에 쌓고, (b) for 값별 규칙 수를 센다."""
    iv = gf.obs_intervals()
    rules = gf.alert_rules()
    _, delay_raw = gf.query_delay()
    by_for = {}
    for name, rule in rules.items():
        by_for.setdefault(rule["for"], []).append(name)
    fors = sorted(by_for, key=gf.dur_seconds)

    def upto(k):
        return gf.dur_seconds(iv[k]), "var", f"0~{gf.dur_ko(iv[k])}"

    stages = [("① 지표 갱신", *upto("textfile")), ("② 수집", *upto("scrape")), ("③ 규칙 평가", *upto("eval")),
              ("④ 질의 지연", gf.dur_seconds(delay_raw), "fix", gf.dur_ko(delay_raw)),
              ("⑤ for 대기", None, "for", f"{gf.dur_ko(fors[0])}~{gf.dur_ko(fors[-1])}"),
              ("⑥ 묶음 대기", gf.dur_seconds(iv["group_wait"]), "fix", gf.dur_ko(iv["group_wait"]))]
    cw = 400
    x0, x1, for_w = 104, 374, 60
    total = sum(sec for _, sec, _, _ in stages if sec is not None)
    px = (x1 - x0 - for_w) / total
    top, row_h, bar_h = 14, 24, 14
    axis_y = top + len(stages) * row_h + 2
    rows_b = len(fors)
    b_top = axis_y + 96
    b_axis = b_top + rows_b * 18 + 4
    f = Fig(cw, b_axis + 62)

    # (a) 구간 막대
    x, acc, ticks, broke = x0, 0, [(x0, "0")], False
    bars = []
    for i, (name, sec, kind, value) in enumerate(stages):
        w = for_w if sec is None else sec * px
        if sec is None:
            broke = True
        else:
            acc += sec
        bars.append((i, name, x, w, kind, value))
        x += w
        ticks.append((x, f"{acc}+for" if broke else str(acc)))
    for tx, _ in ticks:
        f.line(tx, top, tx, axis_y, sw=1.0, stroke=FILL)
    for i, name, bx, w, kind, value in bars:
        y = top + i * row_h + (row_h - bar_h) / 2
        f.text(10, y + bar_h - 2, name, size=13, anchor="start")
        f.rect(bx, y, w, bar_h, rx=0, sw=1.0, fill=FILL if kind == "fix" else "#ffffff")
        if kind == "for":
            break_mark(f, bx + w / 2, y, y + bar_h)
        vw = tw(value, 12)
        # 값은 막대 오른쪽에 적는다. 그림 밖으로 나가면 막대 안 가운데에 적는다
        left = bx + w + 6 if bx + w + 6 + vw < cw - 4 else bx + (w - vw) / 2
        f.text(left, y + bar_h - 3.5, value, size=12, anchor="start")
    f.line(x0, axis_y, x1, axis_y, sw=1.0)
    for_bar = next(b for b in bars if b[4] == "for")
    break_mark(f, for_bar[2] + for_bar[3] / 2, axis_y - 4, axis_y + 4)
    right = cw
    for tx, s in reversed(ticks):
        f.line(tx, axis_y, tx, axis_y + 5, sw=1.0)
        half = tw(s, 12) / 2
        if tx + half + 3 < right:      # 옆 눈금의 숫자와 닿으면 숫자를 건너뛴다
            f.text(tx, axis_y + 19, s, size=12)
            right = tx - half
    f.text((x0 + x1) / 2, axis_y + 38, "장애 발생부터의 최대 누적 대기(초)", size=12)
    ly = axis_y + 58
    f.rect(x0, ly - 10, 22, 12, rx=0, sw=1.0)
    f.text(x0 + 30, ly, "0~주기", size=12, anchor="start")
    f.rect(x0 + 100, ly - 10, 22, 12, rx=0, sw=1.0, fill=FILL)
    f.text(x0 + 130, ly, "고정", size=12, anchor="start")
    sub(f, cw / 2, axis_y + 80, "a", "단계별 대기")

    # (b) for 값별 규칙 수
    unit = 16
    most = max(len(v) for v in by_for.values())
    for n in range(most + 1):
        f.line(x0 + n * unit, b_top, x0 + n * unit, b_axis, sw=1.0, stroke=FILL)
    for i, k in enumerate(fors):
        y = b_top + i * 18 + 3
        f.text(10, y + 11, f"for {gf.dur_ko(k)}", size=13, anchor="start")
        f.rect(x0, y, len(by_for[k]) * unit, 12, rx=0, sw=1.0, fill=FILL)
    f.line(x0, b_top, x0, b_axis, sw=1.0)
    f.line(x0, b_axis, x0 + most * unit + 10, b_axis, sw=1.0)
    for n in range(most + 1):
        f.line(x0 + n * unit, b_axis, x0 + n * unit, b_axis + 5, sw=1.0)
        f.text(x0 + n * unit, b_axis + 19, str(n), size=12)
    f.text(x0 + most * unit + 22, b_axis + 19, "규칙 수(개)", size=12, anchor="start")
    sub(f, cw / 2, b_axis + 48, "b", "for 값별 규칙 수")
    f.save("alert-sequence-2")


# ---------------------------------------------------------------------------
def signal_decision():
    """의사결정 나무: 종료 코드에 드러나지 않는 실패 넷과 각각에 택한 신호, 규칙."""
    cols = [
        (["끝나지 않는", "백업"], ["결과 파일의 나이"], "BackupStale"),
        (["돌아오지 않는", "WAL 보관 명령"], ["보관 대기", "WAL 파일 수"], "WalArchiveStuck"),
        (["떠 있으나 일하지", "못하는 서비스"], ["/healthz", "탐침 결과"], "ServiceProbeFailed"),
        (["복구되지 않는", "백업"], ["복구 검증의 판정"], "RestoreVerifyFailed"),
    ]

    def rule_lines(name):
        rule = gf.alert_rule(name)
        return name, f"for {gf.dur_ko(rule['for'])} · {rule['severity']}"

    cxs = [185 + i * 180 for i in range(4)]
    bw, bh = 160, 44
    root = (cxs[1] + cxs[2]) / 2
    f = Fig(W, 312)
    diamond(f, root, 40, 170, 56, "종료 코드 ≠ 0")
    flow(f, [(root + 85, 40), (640, 40)], "예")
    doc(f, 640, 18, bw, bh, *rule_lines("BackupFailed"))
    f.line(root, 68, root, 96, sw=1.0)
    f.text(root + 8, 87, "아니오", size=12, anchor="start")
    f.line(cxs[0], 96, cxs[-1], 96, sw=1.0)
    for y, s in ((139, "놓치는 실패"), (211, "택한 신호"), (283, "알림 규칙")):
        f.text(10, y, s, size=12, anchor="start", fill=GREY)
    for cx, (missed, signal, name) in zip(cxs, cols):
        x = cx - bw / 2
        flow(f, [(cx, 96), (cx, 112)])
        node(f, x, 112, bw, bh, *missed)
        flow(f, [(cx, 156), (cx, 184)])
        node(f, x, 184, bw, bh, *signal, shade=True)
        flow(f, [(cx, 228), (cx, 256)])
        doc(f, x, 256, bw, bh, *rule_lines(name))
    f.save("signal-decision")


# ---------------------------------------------------------------------------
def alert_drill():
    """알림 훈련 결과. 값은 모두 result.json에서 읽는다."""
    drill = gf.latest_alert_drill()
    if not drill:
        print("  alert-drill 건너뜀: docs/reports/alerts/*-baseline/result.json이 없다")
        return
    run_name, data = drill
    scenarios = data["scenarios"]
    if not scenarios:
        sys.exit(f"alert-drill: {run_name}/result.json에 시나리오가 없다")
    rules = gf.alert_rules()
    group_wait = gf.dur_seconds(gf.obs_intervals()["group_wait"])
    used = gf.REPORTS / "alerts" / run_name
    # 훈련에 실제로 쓴 설정이 결과 옆에 남아 있다. 지금 설정과 다르면 하한 표시를 그리지 않는다.
    same_config = all((used / a).exists() and (used / a).read_text(encoding="utf-8") == (gf.ROOT / b).read_text(encoding="utf-8")
                      for a, b in (("rules-used.yml", "observability/rules/ti.yml"),
                                   ("alertmanager-used.yml", "observability/alertmanager.yml")))

    values = [v for sc in scenarios for v in sc["expected_alert_latency_seconds"].values() if v is not None]
    top_value = max(values + [sc["hold_seconds"] for sc in scenarios])
    step = next((s for s in (10, 20, 30, 60, 100, 120, 200, 300, 600, 1200, 3600) if top_value / s <= 10), 3600)
    axis_max = -(-int(top_value + 1) // step) * step
    name_x, x0, x1 = 104, 262, 770

    def sx(sec):
        return x0 + sec * (x1 - x0) / axis_max

    row_h, y = 24, 26
    layout = []
    for sc in scenarios:
        layout.append((sc, y))
        y += max(len(sc["expected_alert_latency_seconds"]), 1) * row_h + 12
    axis_y = y - 6
    f = Fig(W, axis_y + 76)
    for sec in range(0, axis_max + 1, step):
        f.line(sx(sec), 10, sx(sec), axis_y, sw=1.0, stroke=FILL)

    missing = False
    for sc, top in layout:
        expected = sc["expected_alert_latency_seconds"]
        n = max(len(expected), 1)
        f.text(10, top + 5, sc["scenario"], size=13, anchor="start")
        # 장애를 되돌리기 시작한 시각
        hx = sx(sc["hold_seconds"])
        f.line(hx, top - 11, hx, top + (n - 1) * row_h + 11, dashed=True, sw=1.0)
        for i, (name, latency) in enumerate(expected.items()):
            ry = top + i * row_h
            f.text(name_x, ry + 5, name, size=13, anchor="start", fill=GREY)
            if same_config and name in rules:
                bx = sx(gf.dur_seconds(rules[name]["for"]) + group_wait)
                f.line(bx, ry - 7, bx, ry + 7, sw=1.0)
            if latency is None:
                missing = True
                f.cross(x0 + 10, ry, r=4)
                continue
            px = sx(latency)
            f.line(x0, ry, px, ry, sw=1.0)
            f.dot(px, ry, r=4, sw=1.0, fill=FILL)
            # 값은 점의 오른쪽에 적는다. 유지 시간 점선과 닿거나 밖으로 나가면 왼쪽 위로 옮긴다
            s = str(latency)
            w = tw(s, 12)
            left, ty = px + 9, ry + 4
            if left - 4 < hx < left + w + 4 or left + w > W - 6:
                left, ty = px - w - 4, ry - 7
            f.text(left, ty, s, size=12, anchor="start")

    f.line(x0, 10, x0, axis_y, sw=1.0)
    f.line(x0, axis_y, x1, axis_y, sw=1.0)
    for sec in range(0, axis_max + 1, step):
        f.line(sx(sec), axis_y, sx(sec), axis_y + 5, sw=1.0)
        f.text(sx(sec), axis_y + 19, str(sec), size=12)
    f.text((x0 + x1) / 2, axis_y + 38, "장애 주입부터 통지 도착까지(초)", size=12)

    # 범례
    ly, lx = axis_y + 64, 10
    f.line(lx, ly - 4, lx + 20, ly - 4, sw=1.0)
    f.dot(lx + 20, ly - 4, r=4, sw=1.0, fill=FILL)
    f.text(lx + 32, ly, "첫 통지 도착", size=12, anchor="start")
    lx += 32 + tw("첫 통지 도착", 12) + 28
    f.line(lx, ly - 12, lx, ly + 4, dashed=True, sw=1.0)
    f.text(lx + 10, ly, "장애 유지 종료", size=12, anchor="start")
    lx += 10 + tw("장애 유지 종료", 12) + 28
    if same_config:
        f.line(lx, ly - 11, lx, ly + 3, sw=1.0)
        f.text(lx + 10, ly, "for + 묶음 대기", size=12, anchor="start")
        lx += 10 + tw("for + 묶음 대기", 12) + 28
    if missing:
        f.cross(lx + 4, ly - 4, r=4)
        f.text(lx + 16, ly, "미도착", size=12, anchor="start")
    f.save("alert-drill")


FIGS = {
    "observability-stack": observability_stack,
    "alert-sequence-1": alert_sequence_1,
    "alert-sequence-2": alert_sequence_2,
    "signal-decision": signal_decision,
    "alert-drill": alert_drill,
}
