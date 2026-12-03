#!/usr/bin/env python3
"""시나리오 D(설정 파일 파손 → Restic 복원)의 결과를 계산해 result.json과 summary.md를 쓴다.

    config_restore_report.py <결과 디렉터리> <대상> <호스트> <파일> <유닛> <운영자 지연(초)>

모든 값은 etc-config-restore.sh가 찍은 시각(events.jsonl)과 부하 기록(loadgen.jsonl)에서 계산한다.
표준 라이브러리만 쓴다.
"""

import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path


def r1(x):
    return None if x is None else round(x, 1)


def load_json(path):
    p = Path(path)
    if not p.exists() or not p.read_text().strip():
        return None
    return json.loads(p.read_text())


def main():
    out, target, host, file_path, unit, operator_delay = sys.argv[1:7]
    out = Path(out)
    ev = {}
    for line in (out / "events.jsonl").read_text().splitlines():
        e = json.loads(line)
        ev[e["event"]] = e["t"]

    def span(a, b):
        return r1(ev[b] - ev[a]) if a in ev and b in ev else None

    # 부하 기록: 요청을 보낸 시각 기준으로 실패를 센다.
    reqs = [json.loads(x) for x in (out / "loadgen.jsonl").read_text().splitlines() if x.strip()]
    fails = sorted((r for r in reqs if not r["ok"]), key=lambda r: r["t_send"])
    by_status = {}
    for r in fails:
        by_status[str(r["status"])] = by_status.get(str(r["status"]), 0) + 1
    load = {
        "sent": len(reqs),
        "ok": len(reqs) - len(fails),
        "failed": len(fails),
        "failed_by_status": by_status,
        "failed_before_break": sum(1 for r in fails if r["t_send"] < ev["break"]),
        "first_failed_send_after_break_s": r1(fails[0]["t_send"] - ev["break"]) if fails else None,
        "last_failed_send_after_break_s": r1(fails[-1]["t_send"] - ev["break"]) if fails else None,
        "failure_window_s": r1(fails[-1]["t_done"] - fails[0]["t_send"]) if fails else None,
    }

    before = load_json(out / "file-before.json")
    after = load_json(out / "file-after.json")
    restart = load_json(out / "restart.json")
    post = load_json(out / "post.json") or {}
    snapshot = load_json(out / "snapshot.json")

    def smoke_counts(name):
        p = out / name
        if not p.exists():
            return None
        text = p.read_text()
        return {
            "passed": len(re.findall(r"^  통과", text, re.M)),
            "failed": len(re.findall(r"^  실패", text, re.M)),
            "absent": len(re.findall(r"^  없음", text, re.M)),
        }

    drift = load_json(out / "drift-after.json")
    drift_summary = None
    if drift:
        drift_summary = {
            "drift": drift.get("drift"),
            "changed_tasks": sum(len(h.get("changed", [])) for h in drift.get("hosts", {}).values()),
            "failed_tasks": sum(len(h.get("failed", [])) for h in drift.get("hosts", {}).values()),
        }

    # 이 실행 동안(파손 시각 이후) 받은 알림. alerts.log는 "YYYY-MM-DD HH:MM:SS KST  상태  이름 ..." 형식이다.
    alerts = []
    p = out / "alerts-tail.txt"
    if p.exists():
        for line in p.read_text().splitlines():
            m = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) KST\s+(\S+)\s+(\S+)", line)
            if not m:
                continue
            kst = timezone(timedelta(hours=9))
            t = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S").replace(tzinfo=kst).timestamp()
            if t >= ev["break"] - 1:
                alerts.append({"received": m.group(1), "state": m.group(2), "alert": m.group(3),
                               "after_break_s": r1(t - ev["break"])})

    result = {
        "run_id": out.name.rsplit("-", 1)[0],
        "target": target,
        "host": host,
        "file": file_path,
        "unit": unit,
        "snapshot": snapshot,
        "fresh_backup_taken": before["fresh_backup_taken"],
        "operator_delay_s": float(operator_delay),
        # 상태 점검을 뒤에서 0.2초 간격으로 계속 돌린 판(12/3 02:25 UTC 이후 실행)
        "probe_method": "continuous-0.2s",
        # Config RTO: 파손 시각 → 서비스 정상화(상태 점검 5회 연속 200의 첫 시각)
        "config_rto_s": span("break", "normal"),
        # 서비스가 실제로 멈춘 시간: 처음 관측한 실패 → 정상화
        "outage_observed_s": span("detected", "normal"),
        "segments_s": {
            "break_to_restart": span("break", "restart_issued"),
            "restart_to_detected": span("restart_issued", "detected"),
            "restart_command": span("restart_issued", "restart_returned"),
            "detected_to_restore_start": span("detected", "restore_start"),
            "restore": span("restore_start", "restore_end"),
            "restore_end_to_service_start": span("restore_end", "service_start"),
            "service_restart_command": span("service_start", "service_end"),
            "service_end_to_normal": span("service_end", "normal"),
        },
        "restart": restart,
        "file_check": {
            "sha256_before": before["sha256"],
            "sha256_after": after["sha256"],
            "sha256_match": before["sha256"] == after["sha256"],
            "stat_before": before["stat"],
            "stat_after": after["stat"],
            "stat_match": before["stat"] == after["stat"],
        },
        "load": load,
        "wal_resume": load_json(out / "wal-resume.json"),
        "archiver_before": load_json(out / "archiver-before.json"),
        "archiver_after": load_json(out / "archiver-after.json"),
        "smoke_before": smoke_counts("smoke-before.txt"),
        "smoke_after": smoke_counts("smoke-after.txt"),
        "smoke_after_rc": post.get("smoke_after_rc"),
        "drift_after_rc": post.get("drift_after_rc"),
        "drift_after": drift_summary,
        "alerts_after_break": alerts,
    }
    (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")

    seg = result["segments_s"]
    fc = result["file_check"]
    lines = [
        f"# 설정 파일 파손 복구 {result['run_id']} ({target})",
        "",
        f"- 대상: `{host}:{file_path}`, 서비스 `{unit}`",
        f"- 복원에 쓴 스냅샷: `{snapshot['short_id']}` ({snapshot['time']}), 실행 전 새로 만듦: {result['fresh_backup_taken']}",
        f"- **Config RTO(파손 → 정상화): {result['config_rto_s']}초** (그중 파손 → restart {seg['break_to_restart']}초는 운영자 지연으로 넣은 값)",
        f"- 관측한 서비스 중단(첫 실패 관측 → 정상화): {result['outage_observed_s']}초",
        "",
        "| 구간 | 초 |",
        "|---|---|",
    ]
    names = {
        "break_to_restart": "파손 → restart(운영자 지연)",
        "restart_to_detected": "restart → 실패 관측(감지)",
        "restart_command": "restart 명령이 끝나기까지",
        "detected_to_restore_start": "감지 → 복원 시작",
        "restore": "restic restore",
        "restore_end_to_service_start": "복원 끝 → 재기동 시작(파일 확인)",
        "service_restart_command": "재기동 명령",
        "service_end_to_normal": "재기동 끝 → 정상화(로드밸런서 상태 점검)",
    }
    for k, label in names.items():
        lines.append(f"| {label} | {seg[k]} |")
    lines += [
        "",
        f"- restart(파손 상태) 종료 코드 {restart['restart_while_broken_rc']}, 복원 뒤 첫 restart 종료 코드 "
        f"{restart['first_restart_after_restore_rc']}, reset-failed 뒤 재시도: {restart['retried_after_reset_failed']}",
        f"- 복원 파일 sha256 원본과 같음: {fc['sha256_match']}, 소유자·권한·크기 같음: {fc['stat_match']} (`{fc['stat_after']}`)",
        f"- 부하(로드밸런서, 초당 요청): 보냄 {load['sent']}, 성공 {load['ok']}, 실패 {load['failed']} {load['failed_by_status']}, "
        f"실패 구간 {load['failure_window_s']}초",
    ]
    if result["wal_resume"]:
        w = result["wal_resume"]
        lines.append(f"- WAL 보관 재개: {w['archived']} (넘긴 세그먼트 `{w['switched_wal']}`, 넘김 → 보관 {w['seconds_switch_to_archived']}초)")
    if result["smoke_after"]:
        s = result["smoke_after"]
        lines.append(f"- 끝난 뒤 smoke: 종료 코드 {result['smoke_after_rc']}, 통과 {s['passed']} / 실패 {s['failed']} / 없음 {s['absent']}")
    if result["drift_after_rc"] is not None:
        d = result["drift_after"] or {}
        lines.append(f"- 끝난 뒤 drift: 종료 코드 {result['drift_after_rc']}, 어긋난 작업 {d.get('changed_tasks')}건, 실패 작업 {d.get('failed_tasks')}건")
    lines.append(f"- 파손 이후 받은 알림: {len(alerts)}건" + "".join(
        f"\n  - {a['received']} {a['state']} {a['alert']} (파손 뒤 {a['after_break_s']}초)" for a in alerts))
    lines += ["", "근거: `events.jsonl`(시각), `probes.txt`(상태 점검), `loadgen.jsonl`, `restore.txt`, `journal-broken.txt`, "
              "`smoke-*.txt`, `drift-after.*`.", ""]
    (out / "summary.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
