#!/usr/bin/env python3
"""알림 훈련 두 번(바꾸기 전, 바꾼 뒤)을 시나리오별로 나란히 놓는다.

    chaos/alert_compare.py <전 디렉터리>[,<전 디렉터리>...] <후 디렉터리>[,<후 디렉터리>...]

각 디렉터리의 scenarios.jsonl과 notifications.jsonl을 직접 읽어 다시 계산한다.
출력: docs/reports/alerts/comparison.json, comparison.md

용어
- 원인 알림: 그 장애를 가장 직접 가리키는 알림(아래 CAUSE). 이것이 도착해야 "감지했다"고 본다.
- 발생 통지: 수신기가 받은 firing 메시지 수. 사람이 받는 호출 횟수에 해당한다.
- 억제: 원인 알림이 발생 중이라 Alertmanager가 증상 알림을 보내지 않은 것(alerts-at-hold-end-*.json에 기록).
"""

import json
import sys
from pathlib import Path

CAUSE = {
    "app-down": ["ServiceProbeFailed"],
    "db-down": ["PostgresDown"],
    "osd-down": ["CephOsdDown"],
    "s3-block": ["WalArchiveStuck", "BackupFailed"],
    "verify-fail": ["RestoreVerifyFailed"],
    "app-restart": [],
}
ORDER = list(CAUSE)


def load(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def analyze(dirs):
    runs = {}
    for d in dirs:
        notes = load(d / "notifications.jsonl")
        for sc in load(d / "scenarios.jsonl"):
            window = [n for n in notes if sc["t_inject"] <= n["received_at"] <= sc["t_end"]]
            firing = [n for n in window if n["status"] == "firing"]
            first = {}
            for note in firing:
                for alert in note["alerts"]:
                    if alert["status"] == "firing":
                        first.setdefault(alert["labels"]["alertname"], round(note["received_at"] - sc["t_inject"], 1))
            held = d / f"alerts-at-hold-end-{sc['name']}.json"
            suppressed = None
            if held.exists():
                suppressed = sorted({a["alertname"] for a in json.loads(held.read_text(encoding="utf-8")) if a["state"] == "suppressed"})
            cause = CAUSE[sc["name"]]
            runs[sc["name"]] = {
                "run": d.name,
                "cause_latency_seconds": {name: first.get(name) for name in cause},
                "cause_missed": [name for name in cause if name not in first],
                "firing_notifications": len(firing),
                "resolved_notifications": len([n for n in window if n["status"] == "resolved"]),
                "alerts_notified": sorted(first),
                "alerts_suppressed": suppressed,
            }
    return runs


def main():
    before_dirs = [Path(p) for p in sys.argv[1].split(",")]
    # 후 디렉터리도 여러 개를 받을 수 있다. 같은 시나리오가 여러 번 있으면 뒤에 적은 실행의 값을 쓴다.
    after_dirs = [Path(p) for p in sys.argv[2].split(",")]
    after_dir = after_dirs[-1]
    before, after = analyze(before_dirs), analyze(after_dirs)
    out = after_dir.parent
    names = [n for n in ORDER if n in before and n in after]
    result = {
        "before_runs": [d.name for d in before_dirs], "after_runs": [d.name for d in after_dirs],
        "scenarios": {n: {"before": before[n], "after": after[n]} for n in names},
        "firing_notifications_total": {"before": sum(before[n]["firing_notifications"] for n in names),
                                       "after": sum(after[n]["firing_notifications"] for n in names)},
        "cause_missed_total": {"before": sum(len(before[n]["cause_missed"]) for n in names),
                               "after": sum(len(after[n]["cause_missed"]) for n in names)},
    }
    (out / "comparison.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def lat(run):
        return ", ".join(f"{k} {v if v is not None else '미도착'}" for k, v in run["cause_latency_seconds"].items()) or "(알림이 없어야 함)"

    lines = [
        "# 알림 개선 전후 비교",
        "",
        f"- 전: {', '.join('`' + d.name + '`' for d in before_dirs)}",
        f"- 후: {', '.join('`' + d.name + '`' for d in after_dirs)} (같은 시나리오가 여러 번이면 마지막 실행)",
        "",
        "`chaos/alert_compare.py`가 각 실행의 `scenarios.jsonl`과 `notifications.jsonl`에서 계산했다. 시나리오마다 한 번씩 실행한 값이다.",
        "",
        "| 시나리오 | 원인 알림의 감지 시간(초) 전 | 후 | 발생 통지 전 | 후 | 통지된 알림 전 | 후 | 후: 억제된 알림 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for n in names:
        b, a = before[n], after[n]
        lines.append(
            f"| {n}{'' if a['run'] == after_dirs[0].name else ' (' + a['run'].split('-', 2)[2] + ')'} | {lat(b)} | {lat(a)} | {b['firing_notifications']} | {a['firing_notifications']} "
            f"| {', '.join(b['alerts_notified']) or '없음'} | {', '.join(a['alerts_notified']) or '없음'} "
            f"| {', '.join(a['alerts_suppressed'] or []) or '없음'} |"
        )
    t = result["firing_notifications_total"]
    m = result["cause_missed_total"]
    lines += [
        "",
        f"- 발생 통지 합계: {t['before']}건 → {t['after']}건",
        f"- 도착하지 않은 원인 알림: {m['before']}건 → {m['after']}건",
        "",
    ]
    (out / "comparison.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
