#!/usr/bin/env python3
"""Grafana 대시보드 JSON을 만든다.

    python3 observability/gen_dashboards.py    # observability/dashboards/*.json을 다시 쓴다

대시보드를 화면에서 손으로 고치면 JSON이 길고 비교하기 어려워진다. 패널 목록을 코드로 두고 JSON은 산출물로 취급한다.
"""

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent / "dashboards"
VM = {"type": "prometheus", "uid": "victoriametrics"}


class Board:
    def __init__(self, uid, title, tags):
        self.data = {
            "uid": uid, "title": title, "tags": tags, "timezone": "browser", "schemaVersion": 39,
            "refresh": "15s", "time": {"from": "now-1h", "to": "now"}, "panels": [],
        }
        self.y = 0
        self.x = 0
        self.row_h = 0

    def _place(self, w, h):
        if self.x + w > 24:
            self.x = 0
            self.y += self.row_h
            self.row_h = 0
        pos = {"x": self.x, "y": self.y, "w": w, "h": h}
        self.x += w
        self.row_h = max(self.row_h, h)
        return pos

    def row(self, title):
        self.y += self.row_h
        self.x, self.row_h = 0, 0
        self.data["panels"].append({"type": "row", "title": title, "collapsed": False,
                                    "gridPos": {"x": 0, "y": self.y, "w": 24, "h": 1}})
        self.y += 1

    def panel(self, kind, title, exprs, w=6, h=6, unit=None, legend="{{host}}", desc="", mappings=None,
              thresholds=None, datasource=None, extra=None):
        defaults = {}
        if unit:
            defaults["unit"] = unit
        if mappings:
            defaults["mappings"] = [{"type": "value", "options": mappings}]
        if thresholds:
            defaults["thresholds"] = {"mode": "absolute", "steps": [{"color": c, "value": v} for c, v in thresholds]}
            defaults["color"] = {"mode": "thresholds"}
        if isinstance(exprs, str):
            exprs = [(exprs, legend)]
        panel = {
            "type": kind, "title": title, "description": desc, "datasource": datasource or VM,
            "gridPos": self._place(w, h), "fieldConfig": {"defaults": defaults, "overrides": []},
            "targets": [{"refId": chr(65 + i), "expr": e, "legendFormat": lg, "datasource": datasource or VM}
                        for i, (e, lg) in enumerate(exprs)],
        }
        if kind == "stat":
            panel["options"] = {"colorMode": "background", "graphMode": "none", "textMode": "value_and_name",
                                "reduceOptions": {"calcs": ["lastNotNull"]}}
        if extra:
            panel.update(extra)
        self.data["panels"].append(panel)

    def save(self, name):
        for i, panel in enumerate(self.data["panels"], start=1):
            panel["id"] = i
        OUT.mkdir(exist_ok=True)
        (OUT / name).write_text(json.dumps(self.data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


OK_BAD = [("red", None), ("green", 1)]          # 1이면 정상
ZERO_OK = [("green", None), ("red", 1)]         # 0이면 정상
AGE = [("green", None), ("orange", 86400), ("red", 93600)]


def overview():
    b = Board("ti-overview", "Infra Failure Drill 운영 현황", ["ti"])

    b.row("서비스: 사용자가 보는 것")
    b.panel("stat", "상태 점검(/healthz)", "probe_success", w=6, thresholds=OK_BAD,
            mappings={"0": {"text": "실패"}, "1": {"text": "정상"}},
            desc="관측 서버가 바깥에서 두드린 결과. 프로세스가 떠 있어도 DB에 닿지 못하면 실패다.")
    b.panel("timeseries", "요청 수(초당)", "sum by (host) (rate(tiapp_http_requests_total[1m]))", w=6, unit="reqps")
    b.panel("timeseries", "5xx 비율",
            'sum by (host) (rate(tiapp_http_requests_total{status=~"5.."}[1m])) '
            "/ sum by (host) (rate(tiapp_http_requests_total[1m]))", w=6, unit="percentunit")
    b.panel("timeseries", "응답 시간 p95",
            "histogram_quantile(0.95, sum by (host, le) (rate(tiapp_http_request_duration_seconds_bucket[1m])))",
            w=6, unit="s")

    b.row("데이터베이스와 WAL 보관")
    b.panel("stat", "PostgreSQL", "ti_pg_up", w=4, thresholds=OK_BAD,
            mappings={"0": {"text": "응답 없음"}, "1": {"text": "정상"}})
    b.panel("stat", "보관 대기 WAL", "ti_pg_archive_ready_files", w=4, thresholds=[("green", None), ("red", 2)],
            desc="저장소로 올라가기를 기다리는 WAL 파일 수. 줄지 않으면 저장소에 닿지 못하는 것이다. "
                 "보관 명령이 돌아오지 않으면 실패 횟수는 오르지 않으므로 이 값을 본다(트러블슈팅 006).")
    b.panel("stat", "마지막 WAL 보관 뒤 지난 시간", "time() - ti_pg_archive_last_success_timestamp_seconds", w=4, unit="s",
            desc="쓰기가 없으면 WAL이 넘어가지 않아 이 값이 커진다. 대기 파일 수와 함께 본다.")
    b.panel("stat", "타임라인", "ti_pg_timeline", w=4, desc="시점 복구를 할 때마다 1씩 오른다.")
    b.panel("timeseries", "WAL 보관 속도(분당)", "rate(ti_pg_archive_archived_total[2m]) * 60", w=8)

    b.row("백업과 복구 검증")
    b.panel("stat", "마지막 백업 종료 코드", "ti_backup_last_exit_code", w=8, legend="{{host}} {{kind}}", thresholds=ZERO_OK,
            desc="0이면 성공, 124면 제한 시간 초과.")
    b.panel("stat", "마지막 백업 뒤 지난 시간", "time() - ti_backup_last_finished_timestamp_seconds", w=8, unit="s",
            legend="{{host}} {{kind}}", thresholds=AGE, desc="종료 코드가 0이어도 오래됐으면 백업이 돌지 않는 것이다.")
    b.panel("stat", "마지막 복구 검증", "last_over_time(ti_restore_verify_passed[3d])", w=4, legend="판정",
            thresholds=OK_BAD, mappings={"0": {"text": "실패"}, "1": {"text": "통과"}})
    b.panel("stat", "복구 검증 뒤 지난 시간", "time() - last_over_time(ti_restore_verify_last_run_timestamp_seconds[30d])",
            w=4, unit="s", legend="경과", thresholds=AGE)
    b.panel("timeseries", "복원 소요 시간(쓰기 가능까지)", "last_over_time(ti_restore_verify_restore_seconds[3d])", w=12, unit="s",
            legend="복원")
    b.panel("timeseries", "백업 소요 시간", "ti_backup_last_duration_seconds", w=12, unit="s", legend="{{host}} {{kind}}")

    b.row("백업 저장소(Ceph)")
    b.panel("stat", "클러스터 상태", "ceph_health_status", w=4, legend="Ceph",
            thresholds=[("green", None), ("orange", 1), ("red", 2)],
            mappings={"0": {"text": "HEALTH_OK"}, "1": {"text": "HEALTH_WARN"}, "2": {"text": "HEALTH_ERR"}})
    b.panel("stat", "OSD", "ceph_osd_up", w=8, legend="{{ceph_daemon}}", thresholds=OK_BAD,
            mappings={"0": {"text": "down"}, "1": {"text": "up"}},
            desc="MicroCeph는 죽은 OSD를 스스로 되살리지 않는다. sudo systemctl reload snap.microceph.osd")
    b.panel("timeseries", "정상이 아닌 PG 수", "ceph_pg_total - ceph_pg_active", w=6, legend="active가 아닌 PG")
    b.panel("timeseries", "사용량", "ceph_cluster_total_used_bytes", w=6, unit="bytes", legend="사용")

    b.row("VM 자원")
    b.panel("timeseries", "CPU 사용률", '1 - avg by (host) (rate(node_cpu_seconds_total{mode="idle"}[1m]))', w=8, unit="percentunit")
    b.panel("timeseries", "사용 가능한 메모리", "node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes", w=8, unit="percentunit")
    b.panel("timeseries", "루트 디스크 여유", 'node_filesystem_avail_bytes{mountpoint="/"} / node_filesystem_size_bytes{mountpoint="/"}',
            w=8, unit="percentunit")

    b.row("관측 스택 자신")
    b.panel("stat", "수집 실패 대상", "count(up == 0) or vector(0)", w=4, legend="대상 수", thresholds=ZERO_OK)
    b.panel("timeseries", "발생 중인 알림", 'count by (alertname) (ALERTS{alertstate="firing"})', w=10, legend="{{alertname}}")
    b.panel("timeseries", "로그 전송량(초당 레코드)", "sum by (host) (rate(fluentbit_output_proc_records_total[1m]))", w=10)
    b.save("ti-overview.json")


def logs():
    b = Board("ti-logs", "Infra Failure Drill 로그", ["ti"])

    def log_panel(title, uid, query, w=24, h=9):
        ds = {"type": "grafana-opensearch-datasource", "uid": uid}
        b.panel("logs", title, [], w=w, h=h, datasource=ds, extra={
            "targets": [{"refId": "A", "datasource": ds, "query": query, "queryType": "lucene",
                         "metrics": [{"id": "1", "type": "logs", "settings": {"limit": "200"}}],
                         "bucketAggs": [], "timeField": "@timestamp"}],
            "options": {"showTime": True, "wrapLogMessage": True, "sortOrder": "Descending", "enableLogDetails": True},
        })

    b.row("감사 기록: 누가 무엇을 바꿨는가")
    log_panel("백업 키와 접속 정보에 대한 접근(ti-backup-secret, ti-app-secret)", "logs-audit", 'log:"ti-backup-secret" OR log:"ti-app-secret"')
    log_panel("계정·권한·접속 설정 변경", "logs-audit", 'log:"ti-identity" OR log:"ti-privilege" OR log:"ti-sshd"')
    b.row("서비스")
    log_panel("Nginx 5xx 응답", "logs-nginx", "code:[500 TO 599]")
    log_panel("PostgreSQL 오류", "logs-postgres", 'log:"ERROR" OR log:"FATAL" OR log:"PANIC"')
    b.row("시스템")
    log_panel("백업 유닛 로그", "logs-journal", 'SYSTEMD_UNIT.keyword:ti-pg-backup* OR SYSTEMD_UNIT.keyword:ti-file-backup*')
    log_panel("SSH와 sudo", "logs-journal", 'SYSLOG_IDENTIFIER:sshd OR SYSLOG_IDENTIFIER:sudo')
    b.save("ti-logs.json")


if __name__ == "__main__":
    overview()
    logs()
    print("\n".join(sorted(str(p.relative_to(OUT.parent.parent)) for p in OUT.glob("*.json"))))
