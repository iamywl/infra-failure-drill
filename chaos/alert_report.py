#!/usr/bin/env python3
"""알림 훈련의 기록을 분석한다.

입력(디렉터리 안): scenarios.jsonl(시나리오별 시각), notifications.jsonl(수신기가 받은 통지)
출력(디렉터리 안): result.json, report.md

용어
- 통지: Alertmanager가 수신기로 보낸 메시지 하나. 사람이 받는 호출 한 번에 해당한다. 알림 여러 건이 묶여 있을 수 있다.
- 감지 시간: 장애를 낸 시각부터 기대한 알림이 담긴 첫 통지가 도착한 시각까지.
- 기대하지 않은 알림: 그 시나리오에서 예상하지 않았는데 온 알림. 같은 원인의 중복이거나 잡음이다.
"""

import json
import sys
from pathlib import Path


def load(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main():
    out = Path(sys.argv[1])
    scenarios = load(out / "scenarios.jsonl")
    notes = load(out / "notifications.jsonl")
    results = []
    for sc in scenarios:
        window = [n for n in notes if sc["t_inject"] <= n["received_at"] <= sc["t_end"]]
        firing = [n for n in window if n["status"] == "firing"]
        resolved = [n for n in window if n["status"] == "resolved"]
        seen = {}
        for note in firing:
            for alert in note["alerts"]:
                if alert["status"] == "firing":
                    seen.setdefault(alert["labels"]["alertname"], note["received_at"])
        expected = {
            name: (round(seen[name] - sc["t_inject"], 1) if name in seen else None) for name in sc["expected"]
        }
        detected = [v for v in expected.values() if v is not None]
        results.append({
            "scenario": sc["name"],
            "hold_seconds": sc["hold_seconds"],
            "expected_alert_latency_seconds": expected,
            "first_detection_seconds": min(detected) if detected else None,
            "missed": [name for name, v in expected.items() if v is None],
            "unexpected_alerts": sorted(set(seen) - set(sc["expected"])),
            "notifications_firing": len(firing),
            "notifications_resolved": len(resolved),
            "notifications_total": len(window),
            "distinct_alerts_fired": sorted(seen),
        })
    summary = {
        "scenarios": results,
        "notifications_total": sum(r["notifications_total"] for r in results),
        "notifications_firing_total": sum(r["notifications_firing"] for r in results),
        "missed_total": sum(len(r["missed"]) for r in results),
    }
    (out / "result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        f"# 알림 훈련 결과: {out.name}",
        "",
        "| 시나리오 | 유지(초) | 기대한 알림과 감지 시간(초) | 놓친 알림 | 기대하지 않은 알림 | 통지 수(발생/해소) |",
        "|---|---|---|---|---|---|",
    ]
    for r in results:
        latency = ", ".join(f"{k} {v if v is not None else '—'}" for k, v in r["expected_alert_latency_seconds"].items())
        lines.append(
            f"| {r['scenario']} | {r['hold_seconds']} | {latency} | {', '.join(r['missed']) or '없음'} "
            f"| {', '.join(r['unexpected_alerts']) or '없음'} | {r['notifications_firing']} / {r['notifications_resolved']} |"
        )
    lines += [
        "",
        f"- 통지 합계: {summary['notifications_total']}건(발생 {summary['notifications_firing_total']}건)",
        f"- 놓친 알림 합계: {summary['missed_total']}건 (억제 규칙이 있으면 증상 알림은 일부러 보내지 않는다. 원인 알림 기준의 판정은 chaos/alert_compare.py)",
        "",
        "감지 시간은 장애를 낸 시각(호스트 시계)부터 통지가 수신기에 도착한 시각(관측 서버 시계)까지다.",
        "규칙의 대기 시간(for), 지표 갱신과 수집 주기, 평가 주기, 질의 지연, Alertmanager의 묶음 대기가 모두 들어 있다.",
        "사용한 규칙과 Alertmanager 설정은 같은 디렉터리의 `rules-used.yml`, `alertmanager-used.yml`이다.",
        "",
    ]
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
