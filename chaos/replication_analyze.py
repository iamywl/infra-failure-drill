#!/usr/bin/env python3
"""복제·전환 실험(9단계)의 기록을 분석한다.

입력(--dir 안): loadgen.jsonl(부하 생성기 기록), present-items.txt(실험 뒤 주 서버에 남은 주문 품목), events.json(사건 시각)
출력(--dir 안): result.json, report.md

- 응답받은 주문: 201 응답을 받은 주문. 사용자에게 "접수됐다"고 말한 것이다.
- 손실: 응답받았는데 실험 뒤 주 서버에 없는 주문. 비동기 복제에서 주 서버가 죽으면 생길 수 있다.
- 쓰기 중단 시간: 사건 시각 뒤 처음 실패한 요청을 보낸 때부터, 마지막 실패 뒤 처음 성공한 요청을 보낸 때까지.
  실패가 없으면 0이다. 부하가 초당 RATE건이라 해상도는 1/RATE초다.
- 지연: 성공한 요청의 응답 시간(t_done - t_send). 사건 전 구간만 따로 본다(복제 방식에 따른 쓰기 비용).
"""

import argparse
import json
import statistics
from pathlib import Path


def pct(values, p):
    if not values:
        return None
    values = sorted(values)
    k = max(0, min(len(values) - 1, round(p / 100 * (len(values) - 1))))
    return values[k]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    args = ap.parse_args()
    d = Path(args.dir)

    events = json.loads((d / "events.json").read_text())
    t_fault = events["t_fault"]
    rows = [json.loads(line) for line in (d / "loadgen.jsonl").read_text().splitlines() if line.strip()]
    present = set((d / "present-items.txt").read_text().split())

    acked = [r for r in rows if r["ok"]]
    lost = [r for r in acked if r["item"] not in present]
    failed_after = [r for r in rows if not r["ok"] and r["t_send"] >= t_fault - 5]

    outage = 0.0
    first_fail = last_fail = first_ok_after = None
    if failed_after:
        first_fail = min(r["t_send"] for r in failed_after)
        last_fail = max(r["t_send"] for r in failed_after)
        later_ok = [r["t_send"] for r in acked if r["t_send"] > last_fail]
        first_ok_after = min(later_ok) if later_ok else None
        outage = (first_ok_after - first_fail) if first_ok_after else None

    before = [(r["t_done"] - r["t_send"]) * 1000 for r in acked if r["t_send"] < t_fault]
    result = {
        "mode": events.get("mode"),
        "run_id": events.get("run_id"),
        "conditions": events.get("conditions", {}),
        "requests": len(rows),
        "acked": len(acked),
        "failed": len([r for r in rows if not r["ok"]]),
        "lost": len(lost),
        "lost_items": [r["item"] for r in lost][:50],
        "lost_window_seconds": (t_fault - min(r["t_done"] for r in lost)) if lost else 0,
        "write_outage_seconds": round(outage, 3) if outage is not None else None,
        "first_failure_offset": round(first_fail - t_fault, 3) if first_fail else None,
        "recovered_offset": round(first_ok_after - t_fault, 3) if first_ok_after else None,
        "latency_ms_before": {
            "n": len(before),
            "p50": round(pct(before, 50), 2) if before else None,
            "p99": round(pct(before, 99), 2) if before else None,
            "mean": round(statistics.mean(before), 2) if before else None,
        },
        "events": events,
    }
    (d / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")

    lines = [
        f"# 복제 실험 {result['run_id']} ({result['mode']})",
        "",
        f"- 조건: {json.dumps(result['conditions'], ensure_ascii=False)}",
        f"- 요청 {result['requests']}건, 응답받음 {result['acked']}건, 실패 {result['failed']}건",
        f"- **손실(응답받았는데 없음): {result['lost']}건**",
        f"- **쓰기 중단 시간: {result['write_outage_seconds']}초** "
        f"(첫 실패 +{result['first_failure_offset']}초, 회복 +{result['recovered_offset']}초, 사건 시각 기준)",
        f"- 사건 전 쓰기 지연: p50 {result['latency_ms_before']['p50']}ms, p99 {result['latency_ms_before']['p99']}ms "
        f"(n={result['latency_ms_before']['n']})",
        "",
        "사건 시각(UTC epoch):",
        "",
    ]
    for k, v in events.items():
        if k.startswith("t_"):
            # 대기 서버 장애처럼 일어나지 않은 사건(새 주 서버 등)은 값이 없다
            lines.append(f"- {k}: {v} (+{round(v - t_fault, 3)}초)" if v is not None else f"- {k}: 없음")
    (d / "report.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:8]))


if __name__ == "__main__":
    main()
