#!/usr/bin/env python3
"""장애 주입 실험 결과를 모아 조건별로 요약한다.

docs/reports/chaos/*/result.json을 읽어 docs/reports/chaos/summary.md를 쓴다.
"""

import json
from collections import defaultdict
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent.parent / "docs" / "reports" / "chaos"
NAMES = {"disk-loss": "데이터 디스크 손실", "accidental-delete": "주문 전체 삭제"}


def spread(values):
    values = [v for v in values if v is not None]
    if not values:
        return "—"
    if len(values) == 1:
        return f"{values[0]}"
    return f"{min(values)} / {round(median(values), 1)} / {max(values)}"


def main():
    groups = defaultdict(list)
    for path in sorted(ROOT.glob("*/result.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        # 같은 디렉터리에 다른 훈련(timeline-branch, mid-restore-cut 등)의 결과도 있다. 이 표는 run-scenario.sh 것만 센다.
        if data.get("scenario") not in ("disk-loss", "accidental-delete"):
            continue
        data["dir"] = path.parent.name
        key = (data["scenario"], data.get("archive_timeout") or "기록 없음", data.get("condition") or "")
        groups[key].append(data)

    lines = [
        "# 장애 주입 실험 요약",
        "",
        "`chaos/summarize.py`가 각 실행의 `result.json`에서 만든 표다. 값이 셋이면 최소 / 중앙 / 최대다.",
        "",
        "| 시나리오 | WAL 보관 주기 | 조건 | 실행 수 | 손실 주문(건) | 측정 RPO(초) | 측정 RTO(초) | 서비스 중단(초) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for (scenario, timeout, condition), runs in sorted(groups.items()):
        lines.append(
            f"| {NAMES.get(scenario, scenario)} | {timeout} | {condition or '—'} | {len(runs)} "
            f"| {spread([r['lost_acked_orders'] for r in runs])} "
            f"| {spread([r['measured_rpo_seconds'] for r in runs])} "
            f"| {spread([r['measured_rto_seconds'] for r in runs])} "
            f"| {spread([r['service_outage_seconds'] for r in runs])} |"
        )
    lines += ["", "## 실행별 결과", "",
              "| 실행 | 시나리오 | WAL 보관 주기 | 조건 | 경계 전 응답 | 손실 | RPO(초) | RTO(초) |",
              "|---|---|---|---|---|---|---|---|"]
    for runs in groups.values():
        for r in runs:
            lines.append(
                f"| [{r['dir']}]({r['dir']}/report.md) | {NAMES.get(r['scenario'], r['scenario'])} "
                f"| {r.get('archive_timeout') or '기록 없음'} | {r.get('condition') or '—'} "
                f"| {r['acked_before_boundary']} | {r['lost_acked_orders']} "
                f"| {r['measured_rpo_seconds']} | {r['measured_rto_seconds']} |"
            )
    lines += [
        "",
        "## 읽을 때 주의할 점",
        "",
        "- 초당 5건의 부하, 데이터 수천 건 이하의 실습 환경에서 잰 값이다.",
        "- 장애를 낸 직후 스크립트가 바로 복구를 시작했다. 사람이 알아채고 판단하는 시간은 들어 있지 않다.",
        "- 실행 수가 적다. 분포의 모양을 말하기에는 부족하고, 범위를 가늠하는 정도로 읽어야 한다.",
        "",
    ]
    (ROOT / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[4:6 + len(groups)]))


if __name__ == "__main__":
    main()
