"""논문용 그림: 4단계 관측성(관측 스택 구조, 알림 순서, 신호 고르기, 알림 훈련)."""
import sys

import gen_figures as gf
from gen_figures import Fig, SUB, cbox, ctitle, ref

W = 820
LH = 20  # cbox의 줄 간격


def tw(s, size=13):
    return gf.text_width(s, size)


def pbox(f, x, y, w, title, *subs, sw=1.2, h=None):
    """제목 15, 설명 13의 상자. 높이를 줄 수에 맞추고, 글자가 상자보다 넓으면 알린다. 높이를 돌려준다."""
    h = h or (1 + len(subs)) * LH + 16
    for s, size in [(title, 15)] + [(s, 13) for s in subs]:
        if tw(s, size) > w - 10:
            print(f"    넓다: '{s}' {tw(s, size):.0f} > {w - 10}", file=sys.stderr)
    cbox(f, x, y, w, h, title, *subs, sw=sw)
    return h


def wrap(s, size, width):
    """빈칸에서만 끊어 width 안에 들어가는 줄들로 나눈다."""
    rows, cur = [], ""
    for word in s.split(" "):
        joined = f"{cur} {word}" if cur else word
        if cur and tw(joined, size) > width:
            rows.append(cur)
            cur = word
        else:
            cur = joined
    rows.append(cur)
    return rows


# ---------------------------------------------------------------------------
def observability_stack():
    port = {k: gf.group_var(f"{k}_port") for k in ("vm", "alertmanager", "alert_sink", "node_exporter", "ceph_exporter",
                                                   "opensearch", "grafana")}
    iv = gf.obs_intervals()
    scrape, textfile = gf.dur_ko(iv["scrape"]), gf.dur_ko(iv["textfile"])
    retention, log_days = gf.dur_ko(gf.group_var("vm_retention")), gf.group_var("log_retention_days")
    sink_dir, _, sink_file = gf.group_var("alert_sink_log").rpartition("/")
    n_rules = len(gf.alert_rules())
    n_boards = len(list((gf.ROOT / "observability/dashboards").glob("*.json")))
    group_by = ", ".join(gf.GROUP_BY_KO.get(x, x) for x in gf.group_by_labels())
    hport = gf.group_var("haproxy_metrics_port")
    scrape_tpl = (gf.ROOT / "ansible/roles/victoriametrics/templates/scrape.yml.j2").read_text(encoding="utf-8")
    probe_job = scrape_tpl.split("job_name: probe")[1].split("job_name:")[0]
    if "job_name: haproxy" not in scrape_tpl or "groups['lb']" not in probe_job:
        sys.exit("observability-stack: scrape.yml.j2에 haproxy 수집이나 로드밸런서 경유 탐침이 없다. 그림을 고쳐야 한다")

    f = Fig(W, 922)
    lx, lw = 18, 264            # 왼쪽 상자
    lr = lx + lw                # 왼쪽 상자의 오른쪽 변
    vx, vw = 418, 154           # 관측 서버 안 왼쪽 열
    vr = vx + vw
    rx, rw = 646, 156           # 관측 서버 안 오른쪽 열
    mid = (292 + 410) / 2       # 두 묶음 사이 통로의 가운데

    f.rect(8, 8, 284, 680, rx=6, stroke="#555555", sw=1)
    ctitle(f, 20, 30, "VM 6대 · 서비스 네트워크")
    f.text(20, 49, "192.168.80.0/24", size=13, anchor="start", fill=SUB)
    f.rect(8, 698, 284, 184, rx=6, stroke="#555555", sw=1)
    ctitle(f, 20, 721, "호스트 (192.168.80.1)")
    f.rect(410, 8, 402, 874, rx=6, stroke="#555555", sw=1)
    ctitle(f, 422, 34, "ti-obs-1 (.41) · 관측 서버")

    pbox(f, lx, 62, lw, "앱 /healthz · /metrics", "web 2대 · Nginx :80", "/metrics는 관측 서버에만 열어 준다")
    pbox(f, lx, 152, lw, "HAProxy (7단계)", f"ti-lb-1 · 지표 :{hport} /metrics", ":80 /healthz 탐침은", "웹 서버를 거친 응답을 본다")
    pbox(f, lx, 262, lw, "Ceph mgr 지표 모듈", f"ti-backup-1 :{port['ceph_exporter']}", "클러스터 상태 · OSD up/down · 용량")
    pbox(f, lx, 352, lw, "node exporter", f"모든 VM :{port['node_exporter']} · 시스템 지표",
         f"+ textfile 지표({textfile}마다 갱신)", "백업 결과 파일 · db는 WAL 보관 상태")
    pbox(f, lx, 462, lw, "auditd", "모든 VM · /var/log/audit/audit.log")
    pbox(f, lx, 558, lw, "Fluent Bit", "모든 VM · systemd 저널 · 감사 로그", "web: Nginx 접근 로그",
         "db: PostgreSQL 로그", "자체 상태 지표 :2020")
    f.arrow([(lx + lw / 2, 518), (lx + lw / 2, 558)], dashed=True)
    f.text(lx + lw / 2 + 12, 543, "감사 로그", size=13, anchor="start")
    pbox(f, lx, 734, lw, "호스트의 점검 스크립트", "복구 검증(restore-verify.sh)의", "판정과 소요 시간,",
         "드리프트 점검(drift-check.sh)의", "어긋난 작업 수를 지표로 밀어 넣는다", "(/api/v1/import/prometheus)")

    pbox(f, vx, 62, vw, "blackbox exporter", "127.0.0.1:9115", "http_2xx")
    pbox(f, vx, 180, vw, "VictoriaMetrics", f":{port['vm']}", f"수집 주기 {scrape}", f"보관 {retention}",
         "수집과 저장을", "한 프로세스가 맡는다", h=460)
    pbox(f, vx, 734, vw, "OpenSearch", f":{port['opensearch']} · 단일 노드", f"보관 {log_days}일", "인덱스 ti-journal",
         "ti-audit · ti-nginx", "ti-postgres")
    pbox(f, rx, 180, rw, "vmalert", "127.0.0.1:8880", f"규칙 {n_rules}개", f"평가 주기 {gf.dur_ko(iv['eval'])}")
    pbox(f, rx, 322, rw, "Alertmanager", f":{port['alertmanager']}", "통지를 묶는 기준:", group_by)
    pbox(f, rx, 464, rw, "알림 수신기", "ti-alert-sink", f"127.0.0.1:{port['alert_sink']}", "통지 하나를 JSONL",
         "한 줄로 기록", f"{sink_dir}/", sink_file)
    pbox(f, rx, 754, rw, "Grafana", f":{port['grafana']} · 대시보드 {n_boards}개", "(운영 현황 · 로그)", "데이터 소스와",
         "대시보드를 파일로 배포")

    # 탐침: blackbox exporter → 웹 서버, 로드밸런서
    f.text(mid, 66, "GET /healthz", size=13)
    f.text(mid, 84, "탐침", size=13)
    f.arrow([(vx, 94), (lr, 94)])
    f.arrow([(vx, 120), (385, 120), (385, 170), (lr, 170)])
    f.arrow([(vx + vw / 2, 138), (vx + vw / 2, 180)])
    f.text(vx + vw / 2 + 10, 164, "probe_success", size=13, anchor="start")
    # 지표(실선): 수집 대상 → VictoriaMetrics
    f.arrow([(lr, 128), (304, 128), (304, 202), (vx, 202)])
    f.text((304 + 410) / 2, 195, ":80 /metrics", size=13)
    for y, s in ((234, f":{hport}"), (300, f":{port['ceph_exporter']}"), (400, f":{port['node_exporter']}"), (585, ":2020")):
        f.arrow([(lr, y), (vx, y)])
        f.text(mid, y - 7, s, size=13)
    f.arrow([(lr, 832), (385, 832), (385, 620), (vx, 620)])
    f.text((292 + 385) / 2, 825, "밀어 넣기", size=13)
    f.arrow([(vr, 228), (rx, 228)])
    f.text((vr + rx) / 2, 221, "질의", size=13)
    f.arrow([(vr, 600), (608, 600), (608, 780), (rx, 780)])
    f.text(618, 700, "지표 조회", size=13, anchor="start")
    # 로그(점선): Fluent Bit → OpenSearch → Grafana
    f.arrow([(lr, 650), (320, 650), (320, 790), (vx, 790)], dashed=True)
    f.text(349, 783, f":{port['opensearch']}", size=13)
    f.arrow([(vr, 832), (rx, 832)], dashed=True)
    f.text((vr + rx) / 2, 825, "로그 조회", size=13)
    # 알림(굵은 선)
    f.arrow([(666, 276), (666, 322)], sw=2.4)
    f.text(678, 304, "발생 · 해소된 알림", size=13, anchor="start")
    f.arrow([(666, 418), (666, 464)], sw=2.4)
    f.text(678, 446, "웹훅(통지)", size=13, anchor="start")

    ly = 903
    f.arrow([(18, ly), (62, ly)])
    f.text(70, ly + 5, "지표", size=13, anchor="start")
    f.arrow([(118, ly), (162, ly)], dashed=True)
    f.text(170, ly + 5, "로그", size=13, anchor="start")
    f.arrow([(218, ly), (262, ly)], sw=2.4)
    f.text(270, ly + 5, "알림", size=13, anchor="start")
    f.text(330, ly + 5, "화살표는 데이터가 가는 방향이다 (탐침만 요청 방향)", size=13, anchor="start", fill=SUB)
    f.save("observability-stack")


# ---------------------------------------------------------------------------
def alert_sequence_1():
    """순서도: 첫 통지까지와 그 뒤."""
    iv = gf.obs_intervals()
    sink_port = gf.group_var("alert_sink_port")
    _, delay_raw = gf.query_delay()
    delay = gf.dur_ko(delay_raw)
    scrape, evaluate, textfile = gf.dur_ko(iv["scrape"]), gf.dur_ko(iv["eval"]), gf.dur_ko(iv["textfile"])
    group_wait, group_interval, repeat = (gf.dur_ko(iv[k]) for k in ("group_wait", "group_interval", "repeat_interval"))

    xs = [85, 248, 410, 572, 735]
    heads = [["장애가 난 VM", "수집 대상", "textfile 지표"], ["VictoriaMetrics", "수집 · 저장"], ["vmalert", "규칙 평가"],
             ["Alertmanager", "묶기 · 억제 · 반복 제한"], ["알림 수신기", "JSONL 파일"]]
    # 내용을 먼저 차례로 쌓아 높이를 정한 뒤, 생명선을 맨 밑에 깔고 그 위에 그린다
    steps, cur = [], [124]

    def note(x, *lines):
        w = max(tw(s) for s in lines) + 20
        h = LH * len(lines) + 8
        left = min(max(x - w / 2, 6), W - 6 - w)
        steps.append(("note", left, cur[0], w, h, lines))
        cur[0] += h + 9

    def msg(a, b, *lines, ret=False):
        y = cur[0] + LH * len(lines) + 4
        steps.append(("msg", a, b, y, lines, ret))
        cur[0] = y + 11

    def section(s):
        steps.append(("section", cur[0] - 12, s))

    note(xs[0], "장애 발생")
    note(xs[0], "① textfile 지표 갱신", f"{textfile}마다")
    msg(1, 0, "② 수집 요청", f"{scrape}마다")
    msg(0, 1, "지표 값", ret=True)
    msg(2, 1, "③ 규칙 식 질의", f"{evaluate}마다")
    note(xs[1], f"④ {delay} 전 시각을 기준으로 답한다", "그 뒤의 값은 아직 보지 않는다")
    msg(1, 2, "조건에 맞는 시계열", ret=True)
    note(xs[2], "⑤ 조건이 for 시간 동안", "이어질 때까지 대기")
    msg(2, 3, "발생(firing)", "알림 전송")
    note(xs[3], f"⑥ 묶음 대기 group_wait {group_wait}", "이 사이 원인 알림이 오면 증상은 억제")
    msg(3, 4, "웹훅 POST", f"127.0.0.1:{sink_port}")
    note(xs[4], "통지를 한 줄로 기록")
    split_y = cur[0] + 2
    cur[0] += 36
    second = len(steps)
    note(xs[3], "묶음이 바뀌면(새 알림 · 해소)", f"group_interval {group_interval} 간격으로 다시 보낸다")
    msg(3, 4, "바뀐 것이 없으면", "repeat_interval", f"{repeat}마다")
    end = cur[0]

    f = Fig(W, end + 34)
    for x, lines in zip(xs, heads):
        f.line(x, 90, x, end, dashed=True, sw=1, stroke="#777777")
        pbox(f, x - 75, 12, 150, *lines, h=76)

    def label(y, s):
        f.rect(8, y - 15, tw(s, 13.5) + 14, 22, stroke="none", rx=0)
        f.text(12, y, s, size=13.5, anchor="start", weight="bold")

    label(112, "(가) 첫 통지까지")
    f.line(12, split_y, W - 12, split_y, sw=1, stroke="#555555")
    label(split_y + 22, "(나) 첫 통지 뒤")
    for st in steps:
        if st[0] == "note":
            _, left, y, w, h, lines = st
            f.rect(left, y, w, h)
            for i, s in enumerate(lines):
                f.text(left + w / 2, y + 18 + i * LH, s, size=13, fill=SUB)
        else:
            _, a, b, y, lines, ret = st
            pad = 4 if xs[a] < xs[b] else -4
            span = abs(xs[a] - xs[b]) - 12
            for i, s in enumerate(lines):
                if tw(s) > span:
                    print(f"    넓다: '{s}' {tw(s):.0f} > {span}", file=sys.stderr)
                f.text((xs[a] + xs[b]) / 2, y - 8 - (len(lines) - 1 - i) * LH, s, size=13)
            f.arrow([(xs[a] + pad, y), (xs[b] - pad, y)], dashed=ret)
    ly = end + 16
    f.arrow([(12, ly), (56, ly)])
    f.text(64, ly + 5, "요청 · 전송", size=13, anchor="start")
    f.arrow([(160, ly), (204, ly)], dashed=True)
    f.text(212, ly + 5, "응답", size=13, anchor="start")
    f.save("alert-sequence-1")


def alert_sequence_2():
    """단계별로 감지 시간에 보태는 것(설정값)과 규칙별 for."""
    iv = gf.obs_intervals()
    rules = gf.alert_rules()
    _, delay_raw = gf.query_delay()
    delay = gf.dur_ko(delay_raw)
    scrape, evaluate, textfile = gf.dur_ko(iv["scrape"]), gf.dur_ko(iv["eval"]), gf.dur_ko(iv["textfile"])
    group_wait = gf.dur_ko(iv["group_wait"])
    by_for = {}
    for name, rule in rules.items():
        by_for.setdefault(rule["for"], []).append(name)
    fors = sorted(by_for, key=gf.dur_seconds)

    tick = "다음 실행까지 0~{}"
    cells = [
        ["① 지표 갱신", tick.format(textfile), "textfile 지표에만 해당"],
        ["② 수집", tick.format(scrape), "vm_scrape_interval"],
        ["③ 규칙 평가", tick.format(evaluate), "-evaluationInterval"],
        ["④ 질의 지연", f"{delay} (고정)", "latencyOffset · evalDelay"],
        ["⑤ for 대기", f"{gf.dur_ko(fors[0])} ~ {gf.dur_ko(fors[-1])}", "규칙마다 다르다(아래)"],
        ["⑥ 묶음 대기", group_wait, "group_wait"],
    ]
    # 규칙을 for 값별로 한 줄씩 적는다. 길면 이어서 줄을 나눈다.
    name_x = 110
    rows = []
    for k in fors:
        lines = wrap(", ".join(by_for[k]), 13, W - name_x - 16)
        rows += [(f"for {gf.dur_ko(k)}" if i == 0 else "", s) for i, s in enumerate(lines)]

    cw, ch, gap = 256, 76, 12
    top = 40
    list_y = top + 2 * ch + gap + 34
    f = Fig(W, list_y + len(rows) * LH + 2)
    f.text(W / 2, 24, "각 단계가 감지 시간에 보태는 것 (설정값)", size=15, weight="bold")
    for i, lines in enumerate(cells):
        pbox(f, 14 + (i % 3) * (cw + gap), top + (i // 3) * (ch + gap), cw, *lines, h=ch, sw=2.4 if i == 4 else 1.2)
    for i, (head, names) in enumerate(rows):
        y = list_y + i * LH
        f.text(24, y, head, size=13, anchor="start", weight="bold")
        f.text(name_x, y, names, size=13, anchor="start", fill=SUB)
    f.save("alert-sequence-2")


# ---------------------------------------------------------------------------
def signal_decision():
    rows = [
        (["끝나지 않는 백업", "실패하지도 끝나지도 않으면", "결과 파일에 직전의 성공이 남는다", "종료 코드만 보면 정상이다"],
         ["결과 파일의 나이", "ti_backup_last_finished_timestamp_seconds", "마지막 실행이 끝난 시각", "종료 코드(BackupFailed)와 함께 본다"],
         "BackupStale", "하루 주기 + 2시간 여유"),
        (["돌아오지 않는 WAL 보관 명령", "명령이 끝나지 않으면 실패로도", "세어지지 않는다", "차단 6분 동안 failed_count는 0"],
         ["보관을 기다리는 WAL 파일 수", "ti_pg_archive_ready_files", "pg_ls_archive_statusdir()의", ".ready 파일 개수"],
         "WalArchiveStuck", "실패 횟수가 아니라 밀린 양을 본다"),
        (["떠 있지만 일하지 못하는 서비스", "Nginx와 앱 프로세스가 살아 있어도", "DB에 닿지 못하면 주문을 받지 못한다", f"({ref('request-sequence')})"],
         ["바깥에서 두드린 /healthz의 결과", "probe_success", "관측 서버의 blackbox exporter가", "HTTP로 직접 요청한다"],
         "ServiceProbeFailed", "프로세스가 아니라 응답을 본다"),
        (["복구되지 않는 백업", "백업이 성공으로 끝나도", "복원해 보기 전에는", "쓸 수 있는지 알 수 없다"],
         ["복구 검증의 판정", "ti_restore_verify_passed", "검증이 끝날 때마다 호스트가", "VictoriaMetrics에 밀어 넣는다"],
         "RestoreVerifyFailed", "검증이 돌지 않으면 RestoreVerifyStale"),
    ]
    bw, bh, rule_h, card_h = 390, 96, 116, 380
    tops = [100, 100 + card_h + 16]
    f = Fig(W, tops[1] + card_h + 36)
    pbox(f, 10, 10, 800, "출발점: 실패하면 종료 코드가 0이 아닐 것이라고만 가정했다",
         "저장소 연결을 막자 백업은 10분 넘게 실패하지도 끝나지도 않았고,",
         "WAL 보관 실패 횟수도 오르지 않았다 (트러블슈팅 006)")
    f.line(W / 2, 86, W / 2, tops[1] + 20 + bh / 2)

    for i, (missed, signal, name, why) in enumerate(rows):
        rule = gf.alert_rule(name)
        x, y = (10, 420)[i % 2], tops[i // 2]
        cx = x + bw / 2
        f.text(x + 2, y + 13, "놓치는 실패", size=13.5, anchor="start", weight="bold")
        pbox(f, x, y + 20, bw, *missed, h=bh)
        f.line(W / 2, y + 20 + bh / 2, x + bw if i % 2 == 0 else x, y + 20 + bh / 2)
        f.arrow([(cx, y + 116), (cx, y + 142)])
        f.text(cx + 12, y + 134, "택한 신호", size=13.5, anchor="start", weight="bold")
        pbox(f, x, y + 142, bw, *signal, h=bh, sw=2.4)
        f.arrow([(cx, y + 238), (cx, y + 264)])
        f.text(cx + 12, y + 256, "알림 규칙", size=13.5, anchor="start", weight="bold")
        expr = wrap(rule["expr"], 13, bw - 24)
        pbox(f, x, y + 264, bw, name, *expr, f"for {gf.dur_ko(rule['for'])} · {rule['severity']}", why, h=rule_h)
    ly = tops[1] + card_h + 20
    f.rect(10, ly - 9, 30, 12, sw=2.4)
    f.text(48, ly + 2, "택한 신호", size=13, anchor="start", fill=SUB)
    f.text(130, ly + 2, "알림 규칙의 이름, 식, for, 심각도는 observability/rules/ti.yml에서 읽은 것이다", size=13, anchor="start", fill=SUB)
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
    name_x, x0, x1 = 122, 290, 774

    def sx(sec):
        return x0 + sec * (x1 - x0) / axis_max

    row_h, y = 44, 72
    layout = []
    for sc in scenarios:
        n = max(len(sc["expected_alert_latency_seconds"]), 1)
        layout.append((sc, y))
        y += max(n * row_h + (22 if sc["unexpected_alerts"] else 0), 62) + 22
    axis_y = y
    f = Fig(W, axis_y + (116 if same_config else 94))
    f.text(12, 30, "시나리오", size=13.5, anchor="start", weight="bold")
    f.text(name_x, 30, "기대한 알림", size=13.5, anchor="start", weight="bold")
    f.text((x0 + x1) / 2, 30, "장애를 낸 시각부터 통지가 수신기에 도착하기까지", size=13.5, weight="bold")

    for sc, top in layout:
        expected = sc["expected_alert_latency_seconds"]
        n = max(len(expected), 1)
        f.text(12, top + 4, sc["scenario"], size=14, anchor="start", weight="bold")
        f.text(12, top + 24, f"유지 {sc['hold_seconds']}초", size=13, anchor="start", fill=SUB)
        f.text(12, top + 43, f"발생 통지 {sc['notifications_firing']}건", size=13, anchor="start", fill=SUB)
        # 장애를 되돌리기 시작한 시각
        hx = sx(sc["hold_seconds"])
        f.line(hx, top - 18, hx, top + (n - 1) * row_h + 16, dashed=True, sw=1)
        for i, (name, latency) in enumerate(expected.items()):
            ry = top + i * row_h
            f.text(name_x, ry + 4, name, size=13, anchor="start")
            f.line(x0, ry, x1, ry, sw=0.6, stroke="#bbbbbb")
            if same_config and name in rules:
                bx = sx(gf.dur_seconds(rules[name]["for"]) + group_wait)
                f.line(bx, ry - 7, bx, ry + 7, sw=1.2)
            if latency is None:
                f.cross(x0 + 14, ry, r=5)
                f.text(x0 + 28, ry - 8, "미도착", size=13, anchor="start", weight="bold")
            else:
                px = sx(latency)
                f.line(x0, ry, px, ry, sw=2.4)
                f.dot(px, ry)
                # 값은 점 위에 적는다. 유지 시간 점선과 닿으면 점의 오른쪽이나 왼쪽 위로 옮긴다
                s = f"{latency}초"
                w = tw(s)
                for left in (px - w / 2, px + 9, px - 9 - w):
                    if not (left - 6 < hx < left + w + 6) and left + w < W - 6:
                        break
                f.text(left, ry - 12, s, size=13, anchor="start")
        if sc["unexpected_alerts"]:
            f.text(name_x, top + n * row_h - 4, "기대하지 않았는데 온 알림: " + ", ".join(sc["unexpected_alerts"]),
                   size=13, anchor="start", fill=SUB)

    f.line(x0, axis_y, x1, axis_y, sw=1.5)
    for sec in range(0, axis_max + 1, step):
        f.line(sx(sec), axis_y - 5, sx(sec), axis_y + 5)
        f.text(sx(sec), axis_y + 23, str(sec), size=13)
    f.text(x1 + 18, axis_y + 23, "초", size=13, anchor="start", fill=SUB)

    # 범례
    ly = axis_y + 52
    f.line(12, ly, 44, ly, sw=2.4)
    f.dot(44, ly)
    f.text(58, ly + 5, "기대한 알림이 담긴 첫 통지가 도착한 때", size=13, anchor="start", fill=SUB)
    f.line(350, ly - 9, 350, ly + 9, dashed=True, sw=1)
    f.text(362, ly + 5, "장애를 되돌리기 시작한 때(유지 시간)", size=13, anchor="start", fill=SUB)
    if same_config:
        ly += 22
        f.line(28, ly - 7, 28, ly + 7, sw=1.2)
        f.text(58, ly + 5, "그 규칙의 for + 묶음 대기(설정값)", size=13, anchor="start", fill=SUB)
    f.text(12, ly + 27, f"통지 합계 {data['notifications_total']}건(발생 {data['notifications_firing_total']}건) · "
           f"놓친 알림 {data['missed_total']}건", size=13, anchor="start")
    f.save("alert-drill")


FIGS = {
    "observability-stack": observability_stack,
    "alert-sequence-1": alert_sequence_1,
    "alert-sequence-2": alert_sequence_2,
    "signal-decision": signal_decision,
    "alert-drill": alert_drill,
}
