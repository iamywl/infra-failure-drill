"""논문용 그림: 6단계 드리프트 점검(흐름, 훈련)과 7단계 롤링 패치(실행 순서, 방식 비교)."""
import re
import sys

import gen_figures as gf
from gen_figures import Fig, INK, SUB, cbox, ctitle, ref

W = 820


def tw(s, size):
    return gf.text_width(s, size)


def wrap(s, size, maxw):
    """낱말 단위로 줄을 나눈다. 한 낱말이 폭보다 길면 그대로 둔다."""
    lines, cur = [], ""
    for word in s.split(" "):
        trial = f"{cur} {word}" if cur else word
        if cur and tw(trial, size) > maxw:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + [cur] if cur else lines


# ---------------------------------------------------------------------------
# 드리프트 점검의 흐름 (원본: fig25_drift_flow)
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
    window = gf.dur_ko(re.search(r"\[(\w+)\]", rule["expr"]).group(1))
    at = gf.setting("backup/systemd/ti-drift-check.timer", r"^OnCalendar=\*-\*-\* (\d\d:\d\d):\d\d Asia/Seoul")
    vm_port, sink_port = gf.group_var("vm_port"), gf.group_var("alert_sink_port")
    timer_on, timer_fired = gf.user_timer("ti-drift-check.timer")
    timer_state = ("설치함 · 예정 시각에 돈 적 있음" if timer_fired else "설치함 · 예정 실행은 아직 없음") if timer_on else "유닛만 있고 설치 전"

    f = Fig(W, 934)
    ctitle(f, 20, 28, "scripts/drift-check.sh 한 번의 실행")
    if not timer_on:
        f.text(800 - tw("점선: 설치 전", 13), 28, "점선: 설치 전", size=13, anchor="start", fill=SUB)

    # 시작하는 두 가지 길 → ①
    cbox(f, 20, 48, 230, 52, "make drift", "사람이 실행")
    cbox(f, 20, 112, 230, 84, "ti-drift-check.timer", f"매일 {at} (한국 시각)", timer_state, dashed=not timer_on)
    cbox(f, 290, 48, 510, 148, "① Ansible 점검 모드", "ansible-playbook site.yml --check --diff",
         "모든 VM · 적용하면 바뀔 것만 계산한다", "아무것도 바꾸지 않는다", sw=2.4)
    f.arrow([(250, 74), (290, 74)])
    f.arrow([(250, 154), (290, 154)], dashed=not timer_on)

    # ② → ③
    y2, h2 = 220, 104
    cbox(f, 20, y2, 390, h2, "② 호스트별로 모으기 · drift_report.py", "changed: 어긋난 작업과 그 차이(diff)",
         "failed: 점검 모드에서 실패한 작업", "하나라도 있으면 drift = true")
    cbox(f, 450, y2, 330, h2, "③ 리포트", "docs/reports/drift/<실행 ID>.json", "<실행 ID>.md · latest.md",
         "어긋남이 있으면 종료 코드 1")
    f.arrow([(345, 196), (345, y2)])
    f.arrow([(410, y2 + h2 / 2), (450, y2 + h2 / 2)])

    # ④ → ⑤ → ⑥
    y3, h3 = 366, 134
    f.arrow([(175, y2 + h2), (175, y3)])
    f.text(188, y2 + h2 + 25, "호스트별 changed · failed 작업 수", size=13, anchor="start")
    cbox(f, 20, y3, 320, h3, "④ 지표 밀어 넣기", *[m + ("{host}" if m in used else "") for m in metrics],
         f"→ VictoriaMetrics :{vm_port} (import)")
    expr = rule["expr"].split(" + ")
    cbox(f, 380, y3, 400, h3, "⑤ 알림 규칙 ConfigDrift · vmalert", expr[0], *["+ " + e for e in expr[1:]],
         f"for {gf.dur_ko(rule['for'])} · {rule['severity']} · 마지막 값을 {window} 거슬러 읽는다")
    f.arrow([(340, y3 + h3 / 2), (380, y3 + h3 / 2)])
    y4, h4 = 528, 96
    cbox(f, 440, y4, 340, h4, "⑥ 통지", "Alertmanager → 알림 수신기", f"127.0.0.1:{sink_port} · JSONL 한 줄",
         "요약에 호스트와 작업 수, latest.md 경로")
    f.arrow([(610, y3 + h3), (610, y4)], sw=2.4)

    # ⑦ 사람의 판단
    y5, h5 = 660, 76
    cbox(f, 170, y5, 480, h5, "⑦ 사람의 판단", "latest.md의 작업 이름과 차이를 읽고", "코드와 VM 가운데 어느 쪽이 맞는지 정한다", sw=2.4)
    f.arrow([(540, y4 + h4), (540, y5)])
    f.text(553, y4 + h4 + 23, "알림을 받는다", size=13, anchor="start")
    f.arrow([(780, y2 + h2 / 2), (802, y2 + h2 / 2), (802, y5 + h5 / 2), (650, y5 + h5 / 2)])
    f.text(724, y5 + h5 / 2 - 9, "리포트를 읽는다", size=13)

    # 두 갈래와 다시 점검
    yb = y5 + h5 + 16
    f.line(410, y5 + h5, 410, yb)
    f.line(210, yb, 610, yb)
    y6, h6 = yb + 18, 76
    for x in (210, 610):
        f.arrow([(x, yb), (x, y6)])
    cbox(f, 20, y6, 380, h6, "코드가 맞다", "누군가 VM의 설정을 손으로 바꿨다", "make config로 코드의 상태로 되돌린다")
    cbox(f, 420, y6, 380, h6, "VM 쪽 변경이 맞다", "필요해서 바꾼 것이다", "Ansible 역할에 반영하고 make config로 적용한다")
    y7, h7 = y6 + h6 + 20, 56
    cbox(f, 150, y7, 520, h7, "다시 make drift", "어긋남 없음(종료 코드 0)이면 지표가 0이 되어 알림이 해소된다")
    f.arrow([(85, y6 + h6), (85, y7 + h7 / 2), (150, y7 + h7 / 2)])
    f.arrow([(735, y6 + h6), (735, y7 + h7 / 2), (670, y7 + h7 / 2)])
    f.h = y7 + h7 + 18
    f.save("drift-check-flow")


# ---------------------------------------------------------------------------
# 드리프트 훈련 (원본: fig26_drift_drill)
# ---------------------------------------------------------------------------
def drift_drill():
    found = gf.latest_drift_drill()
    if not found:
        print("  drift-drill 건너뜀: docs/reports/drift/drill-*.json이 없다")
        return
    drill, same, total = found
    rows = gf.drift_drill_rows(drill)
    after, second = drill["after_make_config"], drill["second_check"]
    xs = [12, 205, 455, 625, 808]
    colw = [xs[i + 1] - xs[i] - 24 for i in range(4)]
    SZ, SS, LH = 13, 12.5, 19

    # 칸마다 (표시, 굵은 줄들, 작은 줄들)을 먼저 만들어 줄 수로 줄 높이를 정한다.
    table = []
    for r in rows:
        inj, caught = r["inj"], bool(r["tasks"])
        a = (None, wrap(inj["kind"], SZ, colw[0]), [inj["name"], inj["host"]])
        if caught:
            b = (True, ["실패한 작업으로 잡음" if r["failed"] else "잡음"], [gf.short_task(t) for t in r["tasks"]])
        else:
            b = (False, ["놓침"], [f"{inj['host']}에서 잡힌 작업에 방화벽 작업이 없다"])
        c = (True, ["잡음"], [f"실패: {x}" for x in r["smoke"]]) if r["smoke"] else (False, ["잡지 못함"], ["실패한 항목 없음"])
        if inj["name"] == "extra-fw-rule":
            left = after["extra_firewall_rule_still_present"]
            d = (not left, ["규칙이 그대로 남음" if left else "규칙이 없어짐"], ["훈련 스크립트가 직접 지웠다"] if left else [])
        elif r["reverted"] is None:
            d = (not second["drift"], ["되돌림" if not second["drift"] else "남음"], ["근거: 재점검에서 어긋남 없음"])
        else:
            sub = ["적용 기록에 changed"] if r["reverted"] else ["적용 기록에 changed 없음"]
            if inj["name"] == "sysctl-runtime":
                sub = [f"실행 중 값이 {after['send_redirects_runtime_value']}으로 돌아옴"]
            d = (bool(r["reverted"]), ["되돌림" if r["reverted"] else "되돌리지 못함"], sub)
        cells = [a] + [(ok, head, [w for s in subs for w in wrap(s, SS, colw[k + 1])]) for k, (ok, head, subs) in enumerate((b, c, d))]
        table.append((caught, cells))
    heights = [LH * max(len(head) + len(subs) for _, head, subs in cells) + 20 for _, cells in table]

    top, head_h = 44, 50
    bottom = top + head_h + sum(heights)
    f = Fig(W, bottom + 150)
    ctitle(f, 12, 28, f"드리프트 훈련 {drill['run_id']}: 손으로 {len(rows)}군데를 어긋나게 만든 뒤 무엇이 잡았는가")
    f.rect(xs[0], top, xs[-1] - xs[0], head_h, rx=0, fill="#eeeeee")
    heads = [("주입한 어긋남", "이름 · VM"), ("드리프트 점검", "(make drift)"), ("동작 확인", "(make smoke)"), ("make config가", "되돌렸나")]
    for k, (h1, h2) in enumerate(heads):
        f.text(xs[k] + 12, top + 21, h1, size=SZ, anchor="start", weight="bold")
        f.text(xs[k] + 12, top + 40, h2, size=SZ, anchor="start", weight="normal" if k == 0 else "bold", fill=SUB if k == 0 else INK)

    y = top + head_h
    for (caught, cells), rh in zip(table, heights):
        f.rect(xs[0], y, xs[-1] - xs[0], rh, rx=0, fill="#ffffff" if caught else "#eeeeee")
        for k, (ok, head, subs) in enumerate(cells):
            ty = y + 25
            if ok is None:
                hx = xs[k] + 12
            else:
                hx = xs[k] + 32
                if ok:
                    f.dot(xs[k] + 18, ty - 5, r=6, fill="#000000")
                else:
                    f.cross(xs[k] + 18, ty - 5, r=6)
            for line in head:
                f.text(hx, ty, line, size=SZ, anchor="start", weight="bold")
                ty += LH
            for j, line in enumerate(subs):
                # 첫 칸의 둘째 작은 줄은 VM 이름이다. 검게 쓴다.
                f.text(xs[k] + 12, ty, line, size=SS, anchor="start", fill=INK if (k == 0 and j == 1) else SUB)
                ty += LH
        y += rh
    for x in xs[1:-1]:
        f.line(x, top, x, bottom, sw=1)
    # 점검이 놓친 줄은 굵은 테두리로 두른다.
    y = top + head_h
    for (caught, _), rh in zip(table, heights):
        if not caught:
            f.rect(xs[0], y, xs[-1] - xs[0], rh, rx=0, sw=2.6, fill="none")
        y += rh

    n = len(rows)
    n_check = sum(1 for r in rows if r["tasks"])
    n_smoke = sum(1 for r in rows if r["smoke"])
    only_smoke = [r["inj"]["name"] for r in rows if r["smoke"] and not r["tasks"]]
    neither = [r["inj"]["name"] for r in rows if not r["smoke"] and not r["tasks"]]
    ny = bottom + 30
    f.text(W / 2, ny, f"주입 {n}건 가운데 드리프트 점검이 {n_check}건, 동작 확인이 {n_smoke}건을 잡았다.", size=13.5, weight="bold")
    f.text(W / 2, ny + 22, (f"점검이 놓친 {', '.join(only_smoke)}은 동작 확인만 잡았다. " if only_smoke else "")
           + (f"둘 다 놓친 것: {', '.join(neither)}." if neither else "둘 다 놓친 것은 없다."), size=13.5, weight="bold")
    f.text(W / 2, ny + 46, f"make config 뒤 다시 점검한 결과({second['file']}.json): "
           + ("어긋남 있음" if second["drift"] else "어긋남 없음") + f", 종료 코드 {second['exit_code']}", size=13, fill=SUB)
    f.text(W / 2, ny + 67, f"훈련은 {total}번 돌렸고 {same}번의 결과가 같았다." if total > 1 else "훈련은 한 번 돌렸다.", size=13, fill=SUB)
    # 범례
    ly = ny + 98
    items = [("dot", "잡음 · 되돌림"), ("cross", "잡지 못함 · 남음"), ("row", "회색 줄 · 굵은 테두리: 점검이 놓친 주입")]
    widths = [(30 if kind == "row" else 20) + tw(s, 13) for kind, s in items]
    x = (W - sum(widths) - 36 * (len(items) - 1)) / 2
    for (kind, s), w in zip(items, widths):
        if kind == "dot":
            f.dot(x + 6, ly - 5, r=6, fill="#000000")
        elif kind == "cross":
            f.cross(x + 6, ly - 5, r=6)
        else:
            f.rect(x, ly - 13, 22, 16, rx=0, sw=2.6, fill="#eeeeee")
        f.text(x + w - tw(s, 13), ly, s, size=13, anchor="start", fill=SUB)
        x += w + 36
    f.h = ly + 20
    f.save("drift-drill")


# ---------------------------------------------------------------------------
# 롤링 패치의 실행 순서 (원본: fig27_rolling_sequence)
# ---------------------------------------------------------------------------
def rolling_patch_sequence():
    hc = gf.haproxy_check()
    text, tasks = gf.patch_tasks()
    # 그림의 각 단계가 플레이북에 그대로 있는지 확인한다(원본과 같은 검사). 달라졌으면 그리지 않고 멈춘다.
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

    def loop(name):
        body = tasks[name]
        return int(re.search(r"retries: (\d+)", body).group(1)), int(re.search(r"delay: (\d+)", body).group(1))

    r_sess, d_sess = loop(need[2][0])
    r_health, d_health = loop(need[6][0])
    r_up, d_up = loop(need[8][0])
    reboot_timeout = re.search(r"reboot_timeout: (\d+)", tasks["재부팅"]).group(1)

    f = Fig(W, 890)
    xs = [85, 375, 610, 755]
    heads = [(150, "운영자 (Ansible)", "호스트", "rolling-patch.yml"), (180, "로드밸런서 (HAProxy)", "ti-lb-1", "관리 소켓"),
             (134, "웹 서버 1", "ti-web-1", "이번에 패치할 서버"), (110, "웹 서버 2", "ti-web-2", "다음 차례")]
    bottom = 794
    for x, (w, *lines) in zip(xs, heads):
        f.line(x, 90, x, bottom, dashed=True, sw=1, stroke="#777777")
        cbox(f, x - w / 2, 14, w, 76, *lines)

    y_drain, y_ready = 226, 636

    def end(i, y, toward):
        """화살표가 닿는 x. 구간 막대가 있는 줄에서는 막대 바깥에 닿게 한다."""
        gap = 9 if i >= 2 and y_drain <= y <= y_ready else 4
        return xs[i] + gap * toward

    def msg(a, b, y, s, dashed=False, below=None, mid=None):
        d = 1 if xs[a] < xs[b] else -1
        f.arrow([(end(a, y, d), y), (end(b, y, -d), y)], dashed=dashed)
        mid = (xs[a] + xs[b]) / 2 if mid is None else mid
        f.label(mid, y - 8, s, size=13)
        if below:
            f.label(mid, y + 20, below, size=13)

    def note(x, y, s):
        w = tw(s, 13) + 26
        f.rect(x - w / 2, y - 18, w, 28, sw=2.4)
        f.text(x, y + 1, s, size=13)

    def section(y, s):
        f.nodes.append({"type": "rectangle", "x": 14, "y": y - 16, "width": tw(s, 14) + 14, "height": 23,
                        "props": {"fill": "#ffffff", "stroke": "none"}})
        f.text(18, y, s, size=14, anchor="start", weight="bold")

    # 웹 서버 2가 혼자 요청을 받는 구간(②~⑦)과 웹 서버 1이 새 요청을 받지 않는 구간(점선). 화살표보다 먼저 그린다.
    f.rect(xs[3] - 7, y_drain, 14, y_ready - y_drain, sw=1.6, rx=0)
    f.rect(xs[2] - 7, y_drain, 14, y_ready - y_drain, sw=1.2, rx=0, dashed=True)
    mx = (xs[2] + xs[3]) / 2
    for k, s in enumerate(["②~⑦ 동안", "요청을 혼자", "받는다"]):
        f.text(mx, 342 + k * 19, s, size=13, weight="bold")

    section(116, "(가) ti-web-1 차례 · 한 번에 한 대(serial: 1)")
    msg(0, 1, 150, "① show servers state app")
    note(xs[1], 184, "확인: 다른 웹 서버가 모두 정상 · 아니면 시작하지 않는다")
    msg(0, 1, y_drain, "② set server app/ti-web-1 state drain")
    msg(1, 3, 268, "새 요청은 모두 ti-web-2로", below="(ti-web-1에는 보내지 않는다)", mid=(xs[1] + xs[2]) / 2)
    msg(0, 1, 326, f"③ show stat · {d_sess}초마다 최대 {r_sess}번")
    note(xs[1], 360, "확인: ti-web-1의 현재 세션 = 0")
    msg(0, 2, 404, "④ 패키지 목록 갱신 · 패치 적용 (apt dist-upgrade)")
    msg(0, 2, 444, "(시험용) 앱 · Nginx 재시작 — simulate_restart일 때만", dashed=True)
    msg(0, 2, 484, f"⑤ 재부팅 — 패치가 요구하거나 force_reboot일 때 · 제한 {reboot_timeout}초")
    msg(0, 2, 524, f"⑥ GET /healthz · {d_health}초마다 최대 {r_health}번")
    msg(2, 0, 562, "200", dashed=True)
    note(xs[0] + 90, 596, "확인: /healthz가 200 (앱이 DB까지 닿는다)")
    msg(0, 1, y_ready, "⑦ set server app/ti-web-1 state ready")
    msg(1, 2, 678, f"상태 점검 GET {hc['path']}", below=f"{hc['inter']}마다 · {hc['rise']}번 성공하면 복귀")
    msg(0, 1, 734, f"⑧ show stat · {d_up}초마다 최대 {r_up}번")
    note(xs[1], 768, "확인: ti-web-1의 상태 = UP · 그 뒤에 다음 서버로")

    head = "(나) ti-web-2 차례"
    section(822, head)
    x = 18 + tw(head, 14) + 16
    f.text(x, 822, "①~⑧을 그대로 되풀이한다. 이번에는 ti-web-1이 요청을 혼자 받는다.", size=13, anchor="start", fill=SUB)
    f.text(x, 843, "어느 단계든 실패하면 거기서 멈춘다(any_errors_fatal).", size=13, anchor="start", fill=SUB)
    # 범례
    ly = 872
    f.rect(18, ly - 13, 24, 16, sw=2.4)
    f.text(50, ly, "다음 단계로 넘어가는 조건", size=13, anchor="start", fill=SUB)
    lx = 50 + tw("다음 단계로 넘어가는 조건", 13) + 30
    f.arrow([(lx, ly - 5), (lx + 40, ly - 5)], dashed=True)
    f.text(lx + 48, ly, "응답 · 시험용 단계", size=13, anchor="start", fill=SUB)
    f.save("rolling-patch-sequence")


# ---------------------------------------------------------------------------
# 패치 방식 비교 (원본: fig28_patch_comparison). 위쪽 요약 막대와 아래쪽 시간 흐름을 두 장으로 나눴다.
# ---------------------------------------------------------------------------
def _patch_runs():
    runs = gf.patch_runs()
    for r in runs:
        if len(set(r["packages_changed"])) != 1 or len(set(r["drained"])) != 1 or r["drained"][0] != (r["mode"] == "rolling"):
            sys.exit(f"patch-comparison: {r['name']}의 서버별 기록이 서로 다르거나 방식과 맞지 않는다")
    return runs


def patch_comparison_1():
    runs = _patch_runs()
    if not runs:
        print("  patch-comparison-1 건너뜀: docs/reports/patch/*/result.json이 없다")
        return
    rates = sorted({r["result"]["rate_per_second"] for r in runs})
    n, row_h, top = len(runs), 52, 78
    max_failed = max(r["result"]["requests_failed"] for r in runs)
    axis_fail = max(5, -(-max_failed // 5) * 5)
    bx0, bx1 = 330, 560

    def bx(v):
        return bx0 + v * (bx1 - bx0) / axis_fail

    ay = top + n * row_h
    f = Fig(W, ay + 84)
    ctitle(f, 20, 28, "실행별 보낸 요청과 실패한 요청 (막대: 실패한 요청 수)")
    for x, s in [(20, "실행 · 서버에 한 일"), (160, "방식"), (235, "보낸 요청"), (bx0, "실패한 요청")]:
        f.text(x, 60, s, size=13, anchor="start", weight="bold")
    f.line(20, 70, 800, 70, sw=1, stroke="#555555")
    for i, r in enumerate(runs):
        ry = top + i * row_h + 18
        res = r["result"]
        did = ("패키지를 실제로 올림" if r["packages_changed"][0] else "올릴 패키지 없음") \
            + (" · 서비스 재시작 재현" if r["simulated"] else "") + (" · 재부팅" if r["rebooted"] else "")
        f.text(20, ry + 4, r["name"].rsplit("-", 1)[0], size=13, anchor="start", weight="bold")
        f.text(160, ry + 4, r["mode"], size=13, anchor="start")
        f.text(235, ry + 4, f"{res['requests_total']:,}건", size=13, anchor="start")
        f.text(20, ry + 24, did, size=13, anchor="start", fill=SUB)
        nf = res["requests_failed"]
        if nf:
            f.rect(bx0, ry - 9, bx(nf) - bx0, 17, rx=0, fill="#000000")
        detail = f"{nf}건" + (f" ({gf.status_ko(res['failed_by_status'])})" if nf else "")
        f.text(bx(nf) + 10, ry + 4, detail, size=13, anchor="start", weight="bold")
    f.line(bx0, 70, bx0, ay, sw=1.2)
    f.line(bx0, ay, bx1, ay, sw=1.5)
    for v in range(0, axis_fail + 1, 10 if axis_fail > 30 else 5):
        f.line(bx(v), ay - 5, bx(v), ay + 5)
        f.text(bx(v), ay + 22, str(v), size=13)
    f.text(bx1 + 22, ay + 22, "실패한 요청(건)", size=13, anchor="start", fill=SUB)
    f.text(20, ay + 58, f"부하: 초당 {' · '.join(f'{x:g}' for x in rates)}건, 로드밸런서 경유. 실행마다 걸린 시간이 달라 보낸 요청 수가 다르다.",
           size=13, anchor="start", fill=SUB)
    f.save("patch-comparison-1")


def patch_comparison_2():
    runs = _patch_runs()
    # 타임라인: 조건이 같은(패키지 변경 없음, 서비스 재시작 재현) 실행 가운데 방식별 첫 실행.
    replay = [r for r in runs if not r["packages_changed"][0] and r["simulated"]]
    panels = [next((r for r in replay if r["mode"] == m), None) for m in ("naive", "rolling")]
    if None in panels:
        print("  patch-comparison-2 건너뜀: 재현 실행이 방식별로 하나씩 있어야 한다")
        return
    x0, x1 = 240, 772
    latest = max(max(v["t_end"] for v in r["servers"].values()) - min(v["t_begin"] for v in r["servers"].values()) for r in panels)
    step = 10
    axis_max = -(-int(latest + 3) // step) * step

    def sx(sec):
        return x0 + sec * (x1 - x0) / axis_max

    statuses = sorted({str(e["status"]) for r in panels for e in r["failed"]}, key=lambda k: (k == "0", k))
    host_h, stat_h, head = 50, 40, 62
    n_hosts = max(len(r["servers"]) for r in panels)
    panel_h = head + n_hosts * host_h + len(statuses) * stat_h + 4
    top = 62
    axis_y = top + 2 * (panel_h + 14) + 6
    f = Fig(W, axis_y + 186)
    ctitle(f, 20, 26, "같은 조건(올릴 패키지 없음 · 서비스 재시작 재현 · 재부팅)의 두 실행")
    f.text(20, 48, "서버별 작업 구간과 실패한 요청의 시각", size=13.5, anchor="start", fill=SUB)

    for p, r in enumerate(panels):
        ptop = top + p * (panel_h + 14)
        res = r["result"]
        t0 = min(v["t_begin"] for v in r["servers"].values())
        f.rect(20, ptop, 780, panel_h, sw=1, stroke="#555555", rx=6)
        f.text(34, ptop + 25, f"{r['mode']} · {r['name'].rsplit('-', 1)[0]}", size=15, anchor="start", weight="bold")
        f.text(34, ptop + 46, ("미리 비우지 않음(drain=false)" if r["mode"] == "naive" else "미리 비우고 확인한 뒤 복귀(drain=true)")
               + f" · 보낸 요청 {res['requests_total']:,}건 가운데 실패 {res['requests_failed']}건", size=13, anchor="start", fill=SUB)
        for k, (host, v) in enumerate(r["servers"].items()):
            ry = ptop + head + k * host_h + 24
            b, rb, e = (v[key] - t0 for key in ("t_begin", "t_reboot", "t_end"))
            sres = res["servers"][host]
            f.text(34, ry - 3, host, size=13, anchor="start", weight="bold")
            f.text(34 + tw(host, 13) + 12, ry - 3, f"실패 {sres['failed_requests']}건", size=13, anchor="start", fill=SUB)
            if sres["failed_requests"]:
                f.text(34, ry + 16, f"재부팅 명령 기준 {sres['first_failure_after_reboot_seconds']:+.1f}~{sres['last_failure_after_reboot_seconds']:+.1f}초",
                       size=12.5, anchor="start", fill=SUB)
            f.line(x0, ry, x1, ry, sw=0.6, stroke="#bbbbbb")
            f.rect(sx(b), ry - 12, sx(rb) - sx(b), 24, rx=0)
            f.rect(sx(rb), ry - 12, sx(e) - sx(rb), 24, rx=0, fill="#dddddd")
            f.text((sx(b) + sx(rb)) / 2, ry + 4.5, f"{rb - b:.1f}초", size=13)
            f.text((sx(rb) + sx(e)) / 2, ry + 4.5, f"{e - rb:.1f}초", size=13)
        for k, st in enumerate(statuses):
            ry = ptop + head + n_hosts * host_h + k * stat_h + 22
            mine = [e for e in r["failed"] if str(e["status"]) == st]
            f.text(34, ry + 4.5, f"실패한 요청: {gf.STATUS_KO.get(st, st)}", size=13, anchor="start", weight="bold")
            f.line(x0, ry, x1, ry, sw=0.6, stroke="#bbbbbb")
            if not mine:
                f.text(x0 + 14, ry - 7, "없음", size=13, anchor="start", fill=SUB)
            for e in mine:
                x = sx(e["t_send"] - t0)
                if st == "0":
                    # 응답이 없던 요청은 보낸 시각부터 제한 시간에 끊긴 시각까지를 선으로 잇는다.
                    f.line(x, ry, sx(e["t_done"] - t0), ry, sw=2)
                    f.cross(x, ry, r=5)
                else:
                    f.line(x, ry - 9, x, ry + 9, sw=2)
            if mine:
                f.text(sx(max(e["t_done"] for e in mine) - t0) + 12, ry - 7, f"{len(mine)}건", size=13, anchor="start", fill=SUB)

    f.line(x0, axis_y, x1, axis_y, sw=1.5)
    for sec in range(0, axis_max + 1, step):
        f.line(sx(sec), axis_y - 5, sx(sec), axis_y + 5)
        f.text(sx(sec), axis_y + 23, str(sec), size=13)
    f.text(x1 + 14, axis_y + 23, "초", size=13, anchor="start", fill=SUB)
    s = "첫 서버의 작업 시작부터"
    f.text(x0 - 16 - tw(s, 13), axis_y + 23, s, size=13, anchor="start", fill=SUB)

    # 범례
    ly = axis_y + 60
    f.rect(34, ly - 12, 30, 16, rx=0)
    f.text(76, ly + 2, "작업 시작(t_begin) ~ 재부팅 명령 직전(t_reboot): (비우기) · 패치 · 서비스 재시작", size=13, anchor="start")
    ly += 24
    f.rect(34, ly - 12, 30, 16, rx=0, fill="#dddddd")
    f.text(76, ly + 2, "t_reboot ~ 작업 끝(t_end): 재부팅 · /healthz 200 · (복귀) · UP 확인", size=13, anchor="start")
    ly += 24
    f.line(49, ly - 13, 49, ly + 5, sw=2)
    f.text(76, ly + 2, "세로선: 502로 실패한 요청을 보낸 시각", size=13, anchor="start")
    ly += 24
    f.cross(40, ly - 4, r=5)
    f.line(40, ly - 4, 64, ly - 4, sw=2)
    f.text(76, ly + 2, "✕와 선: 응답이 없던 요청을 보낸 시각부터 제한 시간(2초)에 끊길 때까지", size=13, anchor="start")
    ly += 24
    f.text(76, ly + 2, "괄호 안의 단계(비우기, 복귀)는 rolling에서만 실행된다.", size=13, anchor="start", fill=SUB)
    f.h = ly + 18
    f.save("patch-comparison-2")


FIGS = {
    "drift-check-flow": drift_check_flow,
    "drift-drill": drift_drill,
    "rolling-patch-sequence": rolling_patch_sequence,
    "patch-comparison-1": patch_comparison_1,
    "patch-comparison-2": patch_comparison_2,
}
