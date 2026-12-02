"""논문용 그림: 6단계 드리프트 점검(흐름, 훈련)과 7단계 롤링 패치(실행 순서, 방식 비교)."""
import re
import sys

import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, cyl, actor, doc, diamond, flow, legend, sub

W = 820
W1 = 400
MODE_KO = {"naive": "그냥 재부팅", "rolling": "미리 비움"}


def tw(s, size):
    return gf.text_width(s, size)


def _keys(f, x, y, items):
    """표식 범례. items: [(종류, 글)]. 종류: dot(채운 원), ring(빈 원), box, shade, black, tick, xline."""
    for kind, text in items:
        if kind in ("dot", "ring"):
            f.dot(x + 6, y - 4, r=5, sw=1.0, fill=INK if kind == "dot" else "#ffffff")
            w = 12
        elif kind in ("box", "shade", "black"):
            f.rect(x, y - 10, 22, 12, rx=0, sw=1.0, fill={"box": "#ffffff", "shade": FILL, "black": INK}[kind])
            w = 22
        elif kind == "tick":
            f.line(x + 4, y - 11, x + 4, y + 3, sw=1.0)
            w = 8
        else:
            f.line(x + 4, y - 4, x + 26, y - 4, sw=1.0)
            f.cross(x + 4, y - 4, r=4)
            w = 26
        f.text(x + w + 7, y, text, size=12, anchor="start")
        x += w + 7 + tw(text, 12) + 22


# ---------------------------------------------------------------------------
# 드리프트 점검의 흐름
# ---------------------------------------------------------------------------
def drift_check_flow():
    script = (gf.ROOT / "scripts/drift-check.sh").read_text(encoding="utf-8")
    metrics = list(dict.fromkeys(re.findall(r"ti_drift_\w+", script)))
    rule = gf.alert_rule("ConfigDrift")
    used = [m for m in metrics if m in rule["expr"]]
    if not used:
        sys.exit("drift-check-flow: ConfigDrift의 식이 drift-check.sh가 넣는 지표를 쓰지 않는다. 그림을 고쳐야 한다")
    if "--check --diff" not in script:
        sys.exit("drift-check-flow: drift-check.sh가 더는 --check --diff로 돌지 않는다. 그림을 고쳐야 한다")
    at = gf.setting("backup/systemd/ti-drift-check.timer", r"^OnCalendar=\*-\*-\* (\d\d:\d\d):\d\d Asia/Seoul")
    timer_on, _ = gf.user_timer("ti-drift-check.timer")

    f = Fig(W, 378)
    # 시작: 사람 또는 타이머. 설치 전인 타이머는 점선 상자로 그린다.
    actor(f, 130, 20, 90, 40, "운영자")
    node(f, 260, 18, 90, 44, "타이머", f"매일 {at}", dashed=not timer_on)
    f._path([(305, 62), (305, 76), (240, 76)], True, 1.0, INK, arrow=False)
    flow(f, [(175, 60), (175, 76), (240, 76), (240, 90)], dashed=True)
    f.text(226, 91, "①", size=12)

    # 코드와 실제 상태의 비교
    doc(f, 20, 103, 100, 44, "Ansible 코드")
    diamond(f, 240, 125, 130, 70, "점검 모드", "비교")
    cyl(f, 190, 190, 100, 48, "VM", "실제 상태")
    flow(f, [(120, 125), (175, 125)])
    flow(f, [(240, 190), (240, 160)])

    # 결과가 가는 두 길: 리포트와 지표
    node(f, 345, 103, 110, 44, "호스트별", "집계")
    flow(f, [(305, 125), (345, 125)], "②", at=(325, 115))
    doc(f, 430, 194, 90, 40, "리포트")
    flow(f, [(400, 147), (400, 214), (430, 214)], "③", at=(387, 186))
    cyl(f, 500, 101, 120, 48, "VictoriaMetrics")
    flow(f, [(455, 125), (500, 125)], "④", at=(477, 115))
    node(f, 680, 103, 110, 44, "vmalert", "ConfigDrift")
    flow(f, [(620, 125), (680, 125)], "⑤", at=(650, 115))
    node(f, 680, 192, 110, 44, "Alertmanager")
    flow(f, [(735, 147), (735, 192)])
    actor(f, 555, 194, 90, 40, "운영자")
    flow(f, [(680, 214), (645, 214)], "⑥", at=(663, 204))
    flow(f, [(520, 214), (555, 214)])

    # 사람의 판단과 두 갈래의 조치
    diamond(f, 600, 290, 120, 60, "옳은 쪽")
    flow(f, [(600, 234), (600, 260)])
    f.text(613, 252, "⑦", size=12)
    node(f, 190, 268, 100, 44, "make config")
    node(f, 20, 268, 100, 44, "역할 수정")
    flow(f, [(540, 290), (290, 290)], "코드", at=(500, 294))
    flow(f, [(600, 320), (600, 340), (70, 340), (70, 312)], "VM", at=(500, 344))
    flow(f, [(70, 268), (70, 147)], dashed=True)
    flow(f, [(120, 290), (190, 290)], dashed=True)
    flow(f, [(240, 268), (240, 238)], dashed=True)

    legend(f, 20, 368, [("solid", "데이터 · 판단"), ("dashed", "실행 · 조치")])
    f.save("drift-check-flow")


# ---------------------------------------------------------------------------
# 드리프트 훈련
# ---------------------------------------------------------------------------
def drift_drill():
    found = gf.latest_drift_drill()
    if not found:
        print("  drift-drill 건너뜀: docs/reports/drift/drill-*.json이 없다")
        return
    drill, _same, _total = found
    rows = gf.drift_drill_rows(drill)
    after, second = drill["after_make_config"], drill["second_check"]

    def reverted(r):
        if r["inj"]["name"] == "extra-fw-rule":
            return not after["extra_firewall_rule_still_present"]
        if r["reverted"] is None:
            return not second["drift"]
        return bool(r["reverted"])

    x0, x1, cols = 6, 394, [222, 288, 350]
    top, head_h, row_h = 8, 46, 40
    bottom = top + head_h + row_h * len(rows)
    f = Fig(W1, bottom + 34)
    f.text(14, top + 27, "주입한 어긋남", size=13, anchor="start")
    for cx, (a, b) in zip(cols, [("드리프트", "점검"), ("동작", "확인"), ("make config", "복구")]):
        f.text(cx, top + 18, a, size=13)
        f.text(cx, top + 36, b, size=13)
    for i, r in enumerate(rows):
        y = top + head_h + i * row_h
        inj = r["inj"]
        if not r["tasks"]:
            f.rect(x0, y, x1 - x0, row_h, rx=0, sw=1.0, stroke="none", fill=FILL)
        # 괄호 속 부연은 그림에서 빼고 캡션이 맡는다.
        f.text(14, y + 17, re.sub(r"\s*\(.*?\)", "", inj["kind"]), size=13, anchor="start")
        f.text(14, y + 33, f"{inj['name']} · {inj['host']}", size=12, anchor="start", fill=GREY)
        for cx, ok in zip(cols, (bool(r["tasks"]), bool(r["smoke"]), reverted(r))):
            f.dot(cx, y + row_h / 2, r=6, sw=1.0, fill=INK if ok else "#ffffff")
    for y in (top, top + head_h, bottom):
        f.line(x0, y, x1, y, sw=1.0)
    _keys(f, 14, bottom + 24, [("dot", "탐지 · 복구"), ("ring", "놓침 · 잔존"), ("shade", "점검이 놓친 주입")])
    f.save("drift-drill")


# ---------------------------------------------------------------------------
# 롤링 패치의 실행 순서
# ---------------------------------------------------------------------------
def rolling_patch_sequence():
    hc = gf.haproxy_check()
    text, tasks = gf.patch_tasks()
    # 그림의 각 단계가 플레이북에 그대로 있는지 확인한다. 달라졌으면 그리지 않고 멈춘다.
    need = [
        ("다른 웹 서버가 모두 정상인지 확인", r"show servers state app"),
        ("로드밸런서에서 이 서버 비우기", r"state drain"),
        ("처리 중인 요청이 끝날 때까지 대기", r"print \$5 .*trim == '0'"),
        ("패키지 목록 갱신과 패치 적용", r"upgrade: dist"),
        ("(시험용) 패치가 일으키는 서비스 재시작 재현", r"simulate_restart"),
        ("재부팅", r"reboot_timeout: (\d+)"),
        ("이 서버의 상태 점검이 통과할 때까지 대기", r"/healthz.*status_code: 200"),
        ("로드밸런서에 이 서버 복귀", r"state ready"),
        ("로드밸런서가 이 서버를 정상으로 볼 때까지 대기", r"print \$18 .*trim == 'UP'"),
    ]
    for name, pattern in need:
        if name not in tasks or not re.search(pattern, tasks[name], re.DOTALL):
            sys.exit(f"rolling-patch-sequence: rolling-patch.yml의 '{name}' 작업이 그림과 다르다. 그림을 고쳐야 한다")
    if [n for n in tasks if n in dict(need)] != [n for n, _ in need]:
        sys.exit("rolling-patch-sequence: rolling-patch.yml의 작업 순서가 그림과 다르다. 그림을 고쳐야 한다")
    if not re.search(r"^  serial: 1$", text, re.MULTILINE) or "any_errors_fatal: true" not in text:
        sys.exit("rolling-patch-sequence: rolling-patch.yml이 serial 1 · any_errors_fatal이 아니다. 그림을 고쳐야 한다")

    A, H, W_1, W_2 = 52, 152, 252, 348
    # (보내는 쪽, 받는 쪽, 이름표, 응답인가, 이름표의 x)
    msgs = [
        (A, H, "① 상태 조회", False, None),
        (H, A, "정상", True, None),
        (A, H, "② 비우기", False, None),
        (H, W_2, "모든 요청", False, (H + W_1) / 2),
        (A, H, "③ 세션 조회", False, None),
        (H, A, "세션 0", True, None),
        (A, W_1, "④ 패치", False, (A + H) / 2),
        (A, W_1, "서비스 재시작", False, (A + H) / 2),
        (A, W_1, "⑤ 재부팅", False, (A + H) / 2),
        (A, W_1, "⑥ GET /healthz", False, (A + H) / 2),
        (W_1, A, "200", True, (A + H) / 2),
        (A, H, "⑦ 복귀", False, None),
        (H, W_1, f"GET {hc['path']}", False, None),
        (A, H, "⑧ 상태 조회", False, None),
        (H, A, "UP", True, None),
    ]
    y0, step = 76, 26
    ys = [y0 + i * step for i in range(len(msgs))]
    y_drain, y_ready = ys[2], ys[11]
    bottom = ys[-1] + 18

    f = Fig(W1, bottom + 34)
    for x, name in ((A, "Ansible"), (H, "HAProxy"), (W_1, "웹 서버 1"), (W_2, "웹 서버 2")):
        f.line(x, 46, x, bottom, dashed=True, sw=1.0, stroke=GREY)
        node(f, x - 42, 10, 84, 36, name)
    # 웹 서버 1을 비워 둔 구간. 화살표보다 먼저 그린다.
    f.rect(W_1 - 5, y_drain, 10, y_ready - y_drain, rx=0, sw=1.0, fill=FILL)

    for (a, b, s, reply, lx), y in zip(msgs, ys):
        d = 1 if a < b else -1
        ends = [x + (6 * side if x == W_1 and y_drain <= y <= y_ready else 0) for x, side in ((a, d), (b, -d))]
        f._path([(ends[0], y), (ends[1], y)], reply, 1.0, INK, arrow=True)
        f.label((a + b) / 2 if lx is None else lx, y - 9, s, size=12)

    legend(f, 10, bottom + 24, [("solid", "요청"), ("dashed", "응답"), ("shade", "비운 구간")])
    f.save("rolling-patch-sequence")


# ---------------------------------------------------------------------------
# 패치 방식 비교. 실행별 요청 수(1)와 같은 조건의 두 실행의 시간 흐름(2).
# ---------------------------------------------------------------------------
def _patch_runs():
    runs = gf.patch_runs()
    for r in runs:
        if len(set(r["packages_changed"])) != 1 or len(set(r["drained"])) != 1 or r["drained"][0] != (r["mode"] == "rolling"):
            sys.exit(f"patch-comparison: {r['name']}의 서버별 기록이 서로 다르거나 방식과 맞지 않는다")
    return runs


def _axis(f, x0, x1, y, vmax, step, title=None):
    """가로축. 0부터 vmax까지 step마다 눈금과 숫자, 아래 가운데에 축 이름."""
    f.line(x0, y, x1, y, sw=1.0)
    for v in range(0, vmax + 1, step):
        x = x0 + v * (x1 - x0) / vmax
        f.line(x, y, x, y + 5, sw=1.0)
        f.text(x, y + 19, f"{v:,}", size=12)
    if title:
        f.text((x0 + x1) / 2, y + 38, title, size=13)


def patch_comparison_1():
    runs = _patch_runs()
    if not runs:
        print("  patch-comparison-1 건너뜀: docs/reports/patch/*/result.json이 없다")
        return
    row_h, top = 24, 42
    max_total = max(r["result"]["requests_total"] for r in runs)
    axis_total = -(-max_total // 1000) * 1000
    max_failed = max(r["result"]["requests_failed"] for r in runs)
    axis_fail = max(5, -(-max_failed // 5) * 5)
    ax0, ax1, bx0, bx1 = 330, 510, 590, 770
    ay = top + len(runs) * row_h + 4
    statuses = sorted({k for r in runs for k in r["result"]["failed_by_status"]}, key=lambda k: (k == "0", k))

    f = Fig(W, ay + 74)
    for x, s in [(20, "실행"), (150, "방식"), (240, "조건")]:
        f.text(x, 28, s, size=13, anchor="start")
    f.line(20, top - 6, 310, top - 6, sw=1.0)
    for i, r in enumerate(runs):
        cy = top + i * row_h + row_h / 2
        res = r["result"]
        did = " · ".join((["실제 패치"] if r["packages_changed"][0] else []) + (["재시작 재현"] if r["simulated"] else [])) or "변경 없음"
        f.text(20, cy + 4.5, r["name"].rsplit("-", 1)[0], size=13, anchor="start")
        f.text(150, cy + 4.5, MODE_KO.get(r["mode"], r["mode"]), size=13, anchor="start")
        f.text(240, cy + 4.5, did, size=13, anchor="start")
        x = ax0 + res["requests_total"] * (ax1 - ax0) / axis_total
        f.rect(ax0, cy - 6, x - ax0, 12, rx=0, sw=1.0)
        f.text(x + 6, cy + 4, f"{res['requests_total']:,}", size=12, anchor="start")
        x = bx0
        for st in statuses:
            n = res["failed_by_status"].get(st, 0)
            if n:
                w = n * (bx1 - bx0) / axis_fail
                f.rect(x, cy - 6, w, 12, rx=0, sw=1.0, fill=INK if st == "0" else FILL)
                x += w
        f.text(x + 6, cy + 4, str(res["requests_failed"]), size=12, anchor="start")
    for x in (ax0, bx0):
        f.line(x, top, x, ay, sw=1.0)
    _axis(f, ax0, ax1, ay, axis_total, 1000, "보낸 요청 (건)")
    _axis(f, bx0, bx1, ay, axis_fail, 10 if axis_fail > 30 else 5, "실패한 요청 (건)")
    if statuses:
        _keys(f, 20, ay + 64, [("black" if st == "0" else "shade", gf.STATUS_KO.get(st, st)) for st in statuses])
    f.save("patch-comparison-1")


def patch_comparison_2():
    runs = _patch_runs()
    # 조건이 같은(패키지 변경 없음, 서비스 재시작 재현) 실행 가운데 방식별 첫 실행.
    replay = [r for r in runs if not r["packages_changed"][0] and r["simulated"]]
    panels = [next((r for r in replay if r["mode"] == m), None) for m in ("naive", "rolling")]
    if None in panels:
        print("  patch-comparison-2 건너뜀: 재현 실행이 방식별로 하나씩 있어야 한다")
        return
    x0, x1 = 110, 780
    latest = max(max(v["t_end"] for v in r["servers"].values()) - min(v["t_begin"] for v in r["servers"].values()) for r in panels)
    step = 10
    axis_max = -(-int(latest + 3) // step) * step

    def sx(sec):
        return x0 + sec * (x1 - x0) / axis_max

    statuses = sorted({str(e["status"]) for r in panels for e in r["failed"]}, key=lambda k: (k == "0", k))
    n_hosts = max(len(r["servers"]) for r in panels)
    row_h = 24
    rows_h = (n_hosts + len(statuses)) * row_h + 4
    panel_h = rows_h + 82
    f = Fig(W, 12 + 2 * panel_h + 22)

    for p, r in enumerate(panels):
        ptop = 12 + p * panel_h
        t0 = min(v["t_begin"] for v in r["servers"].values())
        for k, (host, v) in enumerate(r["servers"].items()):
            cy = ptop + k * row_h + row_h / 2
            b, rb, e = (v[key] - t0 for key in ("t_begin", "t_reboot", "t_end"))
            f.text(20, cy + 4.5, host, size=13, anchor="start")
            f.rect(sx(b), cy - 7, sx(rb) - sx(b), 14, rx=0, sw=1.0)
            f.rect(sx(rb), cy - 7, sx(e) - sx(rb), 14, rx=0, sw=1.0, fill=FILL)
        for k, st in enumerate(statuses):
            cy = ptop + (n_hosts + k) * row_h + row_h / 2
            f.text(20, cy + 4.5, gf.STATUS_KO.get(st, st), size=13, anchor="start")
            for e in (e for e in r["failed"] if str(e["status"]) == st):
                x = sx(e["t_send"] - t0)
                if st == "0":
                    # 응답이 없던 요청은 보낸 시각부터 제한 시간에 끊긴 시각까지를 선으로 잇는다.
                    f.line(x, cy, sx(e["t_done"] - t0), cy, sw=1.0)
                    f.cross(x, cy, r=4)
                else:
                    f.line(x, cy - 7, x, cy + 7, sw=1.0)
        ay = ptop + rows_h
        f.line(x0, ptop, x0, ay, sw=1.0)
        _axis(f, x0, x1, ay, axis_max, step, "첫 서버의 작업 시작부터의 시간 (초)")
        sub(f, (x0 + x1) / 2, ay + 62, "ab"[p], MODE_KO.get(r["mode"], r["mode"]))

    keys = [("box", "재부팅 명령 전"), ("shade", "재부팅 명령 후")]
    keys += [("xline" if st == "0" else "tick", gf.STATUS_KO.get(st, st)) for st in statuses]
    _keys(f, 20, 12 + 2 * panel_h + 10, keys)
    f.save("patch-comparison-2")


FIGS = {
    "drift-check-flow": drift_check_flow,
    "drift-drill": drift_drill,
    "rolling-patch-sequence": rolling_patch_sequence,
    "patch-comparison-1": patch_comparison_1,
    "patch-comparison-2": patch_comparison_2,
}
