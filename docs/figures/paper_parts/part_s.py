"""단계 문서용 그림: 4단계(관측성)와 5단계(알림 개선)의 도해.

이름표만 쓰고 설명은 캡션이 맡는다. 값은 단계 문서와 docs/reports/ 결과 파일, 규칙 파일에 있는 것만 쓴다.
"""
import json

import yaml

import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, cyl, actor, doc, zone, flow, blocked, legend, sub
from paper_parts.part_e import xaxis, marks_legend

W = 820
W1 = 400
ALERTS = gf.REPORTS / "alerts"
RULES = gf.HERE.parent.parent / "observability" / "rules" / "ti.yml"


def _head(f, cols, y=20):
    for x, s in cols:
        f.text(x, y, s, size=13, fill=GREY)


def _for(v):
    v = str(v)
    unit = {"s": "초", "m": "분", "h": "시간"}[v[-1]]
    return f"for {v[:-1]}{unit}"


def _box_legend(f, x, y, items):
    """상자 모양 범례. items: [(종류, 글)], 종류는 shade, plain, dashed."""
    for kind, text in items:
        f.rect(x, y - 11, 24, 14, rx=0, sw=1.0, dashed=kind == "dashed", fill=FILL if kind == "shade" else "#ffffff")
        f.text(x + 32, y, text, size=12, anchor="start")
        x += 32 + gf.text_width(text, 12) + 26


# ---------------------------------------------------------------- 4단계


def rules_map():
    """알림 규칙 17개를 묶음별로. 무엇을 실제로 울려 봤는가."""
    groups = {g["name"]: [(r["alert"], r.get("for", "0s")) for r in g["rules"] if "alert" in r]
              for g in yaml.safe_load(RULES.read_text())["groups"]}
    names = {"availability": "가용성", "database": "데이터베이스", "backup": "백업",
             "storage": "저장소", "resources": "자원", "configuration": "구성 · 드리프트"}
    # 12/1 알림 훈련(4단계)에서 기대한 알림으로 울린 것과, 6단계 드리프트 훈련에서 울린 ConfigDrift
    drilled = {"ServiceProbeFailed", "PostgresDown", "WalArchiveStuck", "BackupFailed",
               "RestoreVerifyFailed", "CephNotHealthy", "CephOsdDown", "ConfigDrift"}
    tagalong = {"TargetDown", "HighErrorRate"}
    layout = [["availability", "database", "storage"], ["backup", "resources", "configuration"]]
    bw, bh, pitch, cw = 220, 40, 48, 266
    y = 10
    rows_h = []
    for row in layout:
        rows_h.append(34 + max(len(groups[g]) for g in row) * pitch)
    f = Fig(W, 10 + sum(rows_h) + 12 * (len(layout) - 1) + 40)
    for row, rh in zip(layout, rows_h):
        for c, g in enumerate(row):
            x = 10 + c * (cw + 6)
            zone(f, x, y, cw, rh, names[g])
            for i, (a, fv) in enumerate(groups[g]):
                bx, by = x + (cw - bw) / 2, y + 28 + i * pitch
                node(f, bx, by, bw, bh, a, _for(fv), shade=a in drilled, dashed=a not in drilled | tagalong)
        y += rh + 12
    _box_legend(f, 10, f.h - 12, [("shade", "훈련에서 기대한 알림으로 울려 봄"), ("plain", "다른 장애에 딸려서만 울림"),
                                   ("dashed", "울려 보지 않음")])
    f.save("st45-rules")


def targets_up():
    """12/1 수집 대상 17개의 종류별 수. 모두 up."""
    jobs = [("node exporter", 5), ("Fluent Bit", 5), ("앱 /metrics", 2), ("/healthz 탐침", 2),
            ("Ceph mgr", 1), ("Alertmanager", 1), ("vmalert", 1)]
    x0, x1, top, pitch = 130, 350, 12, 26
    ya = top + len(jobs) * pitch + 6
    f = Fig(W1, ya + 30)
    for i, (j, n) in enumerate(jobs):
        cy = top + i * pitch + pitch / 2
        f.text(10, cy + 4.5, j, size=13, anchor="start")
        f.rect(x0, cy - 6, n * (x1 - x0) / 5, 12, rx=0, sw=1.0, fill=FILL)
        f.text(x0 + n * (x1 - x0) / 5 + 6, cy + 4.5, str(n), size=12, anchor="start")
    xaxis(f, x0, x1, ya, 5, 1, "개", top=top)
    f.save("st45-targets")


def drill_notices():
    """기준선 알림 훈련에서 시나리오마다 수신기가 받은 발생 통지. 기대한 알림과 기대하지 않은 알림."""
    run = ALERTS / "20261201-120034-baseline"
    scen = [json.loads(l) for l in (run / "scenarios.jsonl").read_text().splitlines() if l.strip()]
    notes = [json.loads(l) for l in (run / "notifications.jsonl").read_text().splitlines() if l.strip()]
    rows = []
    for s in scen:
        exp = unexp = 0
        for n in notes:
            if n["status"] != "firing" or not (s["t_inject"] <= n["received_at"] < s["t_end"]):
                continue
            if any(a["labels"]["alertname"] in s["expected"] for a in n["alerts"]):
                exp += 1
            else:
                unexp += 1
        rows.append((s["name"], exp, unexp))
    x0, x1, top, pitch = 110, 350, 12, 30
    vmax = 5
    sx = lambda v: x0 + v * (x1 - x0) / vmax
    ya = top + len(rows) * pitch + 6
    f = Fig(W1, ya + 58)
    for i, (name, e, u) in enumerate(rows):
        cy = top + i * pitch + pitch / 2
        f.text(10, cy + 4.5, name, size=13, anchor="start")
        if e:
            f.rect(sx(0), cy - 7, sx(e) - sx(0), 14, rx=0, sw=1.0, fill=FILL)
        if u:
            f.rect(sx(e), cy - 7, sx(e + u) - sx(e), 14, rx=0, sw=1.0)
        f.text(sx(e + u) + 6, cy + 4.5, str(e + u), size=12, anchor="start")
    xaxis(f, x0, x1, ya, vmax, 1, "건", top=top)
    marks_legend(f, 10, ya + 50, [("box", FILL, "기대한 알림"), ("box", "#ffffff", "기대하지 않은 알림")])
    f.save("st45-drill-notices")


def log_checks():
    """일부러 일으킨 사건이 어느 로그 인덱스에서 검색됐는가(12/1 확인)."""
    rows = [
        (("백업 키 읽기", "sudo cat · DB 서버"), "auditd", "ti-audit", ("1건", "고치기 전 0건")),
        (("db-down 중", "웹 응답"), "Nginx 접근 로그", "ti-nginx", ("503 17건",)),
        (("db-down 중", "DB 종료"), "PostgreSQL 로그", "ti-postgres", ("shutting down 1건",)),
        (("백업 유닛 실행",), "systemd 저널", "ti-journal", ("31줄",)),
    ]
    rh, gap, top = 48, 14, 30
    f = Fig(W, top + len(rows) * (rh + gap) + 34)
    _head(f, [(85, "일으킨 사건"), (265, "남기는 곳"), (362, "전송"), (455, "OpenSearch 인덱스"), (700, "검색 결과")])
    for i, (ev, src, idx, res) in enumerate(rows):
        y = top + i * (rh + gap)
        cy = y + rh / 2
        actor(f, 10, y, 150, rh, *ev)
        node(f, 200, y + 4, 130, rh - 8, src)
        cyl(f, 395, y, 120, rh, idx)
        doc(f, 610, y + 2, 180, rh - 4, *res)
        flow(f, [(160, cy), (200, cy)])
        flow(f, [(330, cy), (395, cy)])
        flow(f, [(515, cy), (610, cy)], dashed=True)
    legend(f, 10, f.h - 10, [("solid", "기록 · 전송"), ("dashed", "검색")])
    f.save("st45-log-checks")


def choices():
    """4단계에서 택한 것과 택하지 않은 것."""
    rows = [
        ("Prometheus · vmagent 분리", "VictoriaMetrics 단일 노드"),
        ("업스트림 바이너리", "Ubuntu 패키지"),
        ("백업 스크립트의 직접 전송", "textfile 지표"),
        ("종료 코드만", "종료 코드 + 마지막 종료 시각"),
        ("failed_count 증가", "대기 WAL 파일 수"),
        ("프로세스 생존", "/healthz 탐침"),
        ("리포트 파일만", "복구 검증 결과 지표"),
        ("메일 · 메신저", "파일에 적는 수신기"),
        ("화면 작성 · JSON 직접 편집", "생성기 + 파일 배포"),
        ("CIS 감사 규칙 전체", "사고 뒤 질문에서 고른 규칙"),
        ("파일 변경 시 적재(핸들러)", "커널 상태 조회 후 적재"),
        ("데모 인증서 TLS", "보안 플러그인 끔 + 방화벽"),
    ]
    rh, gap, top = 32, 8, 30
    f = Fig(W, top + len(rows) * (rh + gap) + 28)
    _head(f, [(190, "택하지 않은 것"), (610, "택한 것")])
    for i, (no, yes) in enumerate(rows):
        y = top + i * (rh + gap)
        cy = y + rh / 2
        node(f, 40, y, 300, rh, no, dashed=True)
        node(f, 460, y, 300, rh, yes, shade=i in (2, 3, 4, 5, 6))
        flow(f, [(340, cy), (460, cy)])
    _box_legend(f, 10, f.h - 8, [("shade", "놓치는 실패에서 거꾸로 고른 신호")])
    f.save("st45-choices")


def problems():
    """4단계에서 부딪힌 문제: 증상, 원인, 해결."""
    rows = [
        (("백업 키 읽기", "감사 기록 0건"), ("커널에 옛 규칙", "(007)"), ("상태 조회 후 적재",), True),
        (("템플릿 배포 실패",), ("${#files[@]}의 {#", "→ Jinja 주석"), ("배열이 비었는지로 검사",), False),
        (("augenrules 중단",), ("없는 디렉터리 감시",), ("역할별 템플릿", "적용 순서 이동"), False),
        (("grafana-cli 실패",), ("설정 경로 못 찾음",), ("grafana cli", "--homepath"), False),
        (("OpenSearch yellow",), ("복제본 1 · 노드 1",), ("복제본 0",), False),
        (("복구 검증 지표", "5분 뒤 사라짐"), ("한 번 밀어 넣은 값",), ("last_over_time()",), False),
    ]
    rh, gap, top = 44, 10, 30
    f = Fig(W, top + len(rows) * (rh + gap) + 28)
    _head(f, [(120, "증상"), (400, "원인"), (680, "해결")])
    for i, (sym, cause, fix, ts) in enumerate(rows):
        y = top + i * (rh + gap)
        cy = y + rh / 2
        node(f, 20, y, 200, rh, *sym)
        node(f, 300, y, 200, rh, *cause, shade=ts)
        node(f, 580, y, 200, rh, *fix)
        flow(f, [(220, cy), (300, cy)])
        flow(f, [(500, cy), (580, cy)])
    _box_legend(f, 10, f.h - 8, [("shade", "트러블슈팅 기록으로 남긴 원인")])
    f.save("st45-problems")


# ---------------------------------------------------------------- 5단계


def runs_matrix():
    """전후 비교에 쓴 실행 4개와 각 실행이 돌린 시나리오."""
    scen = ["app-down", "db-down", "osd-down", "s3-block", "verify-fail", "app-restart"]
    runs = [
        ("120034-baseline", "기준선", {"app-down", "db-down", "osd-down", "s3-block", "verify-fail"}),
        ("124303-baseline-restart", "기준선", {"app-restart"}),
        ("124909-tuned", "개선 1차", set(scen)),
        ("132636-tuned-2", "개선 2차", {"db-down", "app-down"}),
    ]
    cx0, pitch_x, top, pitch_y = 330, 86, 34, 40
    f = Fig(W, top + len(runs) * pitch_y + 10)
    for j, s in enumerate(scen):
        f.text(cx0 + j * pitch_x, 20, s, size=12, fill=GREY)
    for i, (run, setting, done) in enumerate(runs):
        cy = top + i * pitch_y + pitch_y / 2
        doc(f, 10, cy - 15, 200, 30, run)
        node(f, 222, cy - 15, 70, 30, setting, shade=setting != "기준선")
        f.line(292, cy, cx0 + (len(scen) - 1) * pitch_x, cy, sw=0.8, stroke=GREY)
        for j, s in enumerate(scen):
            x = cx0 + j * pitch_x
            f.dot(x, cy, r=6, sw=1.0, fill=INK if s in done else "#ffffff")
    f.save("st45-runs")


def changes():
    """알림 설정에서 바꾼 것: 전과 후."""
    rows = [
        ("질의 지연", "30초(기본값)", "5초"),
        ("억제 규칙", "없음", "3개"),
        ("group_by", "알림 이름 + 호스트", "알림 이름"),
        ("group_wait", "10초", "20초"),
        ("PostgresDown for", "30초", "15초"),
        ("HighErrorRate 식", "5xx 비율 > 5%", "+ 최근 3분 DB 정지 없음"),
    ]
    rh, gap, top = 34, 10, 30
    f = Fig(W, top + len(rows) * (rh + gap) + 2)
    _head(f, [(105, "설정"), (370, "기준선"), (650, "개선")])
    for i, (k, a, b) in enumerate(rows):
        y = top + i * (rh + gap)
        cy = y + rh / 2
        node(f, 10, y, 190, rh, k)
        node(f, 260, y, 220, rh, a, dashed=True)
        node(f, 540, y, 220, rh, b, shade=True)
        f.line(200, cy, 260, cy, sw=1.0)
        flow(f, [(480, cy), (540, cy)])
    f.save("st45-changes")


def notify_lag():
    """발생 상태(startsAt)에서 통지 도착까지. app-down 한 건씩, 전후."""
    # 측정값: 통지 기록에서 읽은 도착 − startsAt. 막대 안의 칸은 설정값이고, 나머지는 측정값과의 차이다
    rows = [("기준선", 43.3, [("질의 지연", 30), ("묶음 대기", 10)]),
            ("개선 1차", 28.3, [("질의 지연", 5), ("묶음 대기", 20)])]
    x0, x1, vmax = 80, 360, 50
    sx = lambda v: x0 + v * (x1 - x0) / vmax
    top, pitch = 34, 46
    ya = top + len(rows) * pitch + 4
    f = Fig(W1, ya + 62)
    for i, (name, total, parts) in enumerate(rows):
        cy = top + i * pitch + pitch / 2
        f.text(10, cy + 4.5, name, size=13, anchor="start")
        v = 0
        for k, (lab, w) in enumerate(parts):
            f.rect(sx(v), cy - 10, sx(v + w) - sx(v), 20, rx=0, sw=1.0, fill=FILL if k == 0 else "#ffffff")
            v += w
        f.rect(sx(v), cy - 10, sx(total) - sx(v), 20, rx=0, sw=1.0, dashed=True)
        f.text(sx(total) + 6, cy + 4.5, f"{total}", size=12, anchor="start")
    xaxis(f, x0, x1, ya, vmax, 10, "초", top=top - 8)
    marks_legend(f, 10, ya + 54, [("box", FILL, "질의 지연"), ("box", "#ffffff", "묶음 대기")])
    f.rect(214, ya + 44, 16, 10, rx=0, sw=1.0, dashed=True)
    f.text(237, ya + 54, "나머지", size=12, anchor="start")
    f.save("st45-notify-lag")


def masking():
    """억제가 별개의 장애를 가리는 경우(시험하지 않음)."""
    f = Fig(W1, 250)
    actor(f, 10, 14, 120, 40, "DB 정지")
    actor(f, 10, 150, 120, 40, "별개 장애", "web-2")
    node(f, 10, 82, 120, 40, "PostgresDown")
    flow(f, [(70, 54), (70, 82)])
    node(f, 250, 40, 140, 44, "ServiceProbe", "Failed · web-1")
    node(f, 250, 140, 140, 44, "ServiceProbe", "Failed · web-2", dashed=True)
    flow(f, [(130, 34), (250, 52)])
    flow(f, [(130, 170), (250, 174)])
    blocked(f, [(130, 102), (190, 102), (190, 74), (244, 74)])
    blocked(f, [(190, 102), (190, 150), (244, 150)])
    legend(f, 10, 230, [("solid", "원인"), ("blocked", "억제")])
    f.text(250, 204, "시험하지 않음", size=12, anchor="start", fill=GREY)
    f.save("st45-masking")


FIGS = {
    "st45-rules": rules_map,
    "st45-targets": targets_up,
    "st45-drill-notices": drill_notices,
    "st45-log-checks": log_checks,
    "st45-choices": choices,
    "st45-problems": problems,
    "st45-runs": runs_matrix,
    "st45-changes": changes,
    "st45-notify-lag": notify_lag,
    "st45-masking": masking,
}
