#!/usr/bin/env python3
"""패치 훈련의 기록을 분석한다.

    patch_report.py <결과 디렉터리> <방식> <초당 요청 수> <패치 시작 시각> <패치 끝 시각>

입력: loadgen.jsonl(요청마다 한 줄), patch.json(서버별 작업 시각)
출력: result.json, report.md

실패한 요청: 201이 아닌 응답 전부(5xx, 시간 초과, 연결 실패).
"""

import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

NAMES = {"naive": "그냥 패치하고 재부팅(로드밸런서와 맞추지 않음)", "rolling": "미리 비우고 패치·재부팅한 뒤 확인하고 복귀"}


def clock(ts):
    return datetime.fromtimestamp(ts).strftime("%H:%M:%S.%f")[:-3]


def main():
    out, mode, rate, t0, t1 = Path(sys.argv[1]), sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5])
    events = [json.loads(line) for line in (out / "loadgen.jsonl").read_text(encoding="utf-8").splitlines() if line]
    # 부하 생성기는 응답이 끝난 순서로 기록한다. 보낸 순서로 다시 맞춘다.
    events.sort(key=lambda e: e["t_send"])
    patch = json.loads((out / "patch.json").read_text(encoding="utf-8"))
    failed = [e for e in events if not e["ok"]]

    servers = {}
    for host, info in patch.items():
        begin, reboot, end = float(info["t_begin"]), float(info["t_reboot"]), float(info["t_end"])
        mine = [e for e in failed if begin <= e["t_send"] <= end]
        servers[host] = {
            "drained": info["drained"], "packages_changed": info["packages_changed"],
            "rebooted": info["rebooted"], "reboot_was_required": info["reboot_was_required"],
            "seconds_total": round(end - begin, 1),
            "failed_requests": len(mine),
            "first_failure_after_reboot_seconds": round(mine[0]["t_send"] - reboot, 1) if mine else None,
            "last_failure_after_reboot_seconds": round(mine[-1]["t_send"] - reboot, 1) if mine else None,
        }
    latencies = sorted(e["t_done"] - e["t_send"] for e in events if e["ok"])
    result = {
        "run": out.name, "mode": mode, "rate_per_second": rate,
        "requests_total": len(events), "requests_failed": len(failed),
        "failure_ratio_percent": round(100 * len(failed) / len(events), 3) if events else None,
        "failed_by_status": dict(Counter(str(e["status"]) for e in failed)),
        "failures_outside_patch_window": len([e for e in failed if not t0 <= e["t_send"] <= t1]),
        "latency_ok_p50_ms": round(1000 * latencies[len(latencies) // 2], 1) if latencies else None,
        "latency_ok_p99_ms": round(1000 * latencies[int(len(latencies) * 0.99)], 1) if latencies else None,
        "latency_ok_max_ms": round(1000 * latencies[-1], 1) if latencies else None,
        "patch_seconds_total": round(t1 - t0, 1),
        "servers": servers,
    }
    (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        f"# 패치 훈련: {out.name}",
        "",
        f"- 방식: **{NAMES[mode]}**",
        f"- 부하: 초당 {rate:g}건, 로드밸런서 경유, 요청 제한 시간 2초",
        f"- 패치 구간: {clock(t0)} ~ {clock(t1)} ({result['patch_seconds_total']}초, 호스트 시각)",
        "",
        "| 항목 | 값 |",
        "|---|---|",
        f"| 보낸 요청 | {result['requests_total']}건 |",
        f"| 실패한 요청 | {result['requests_failed']}건 ({result['failure_ratio_percent']}%) |",
        f"| 실패 내역(상태 코드별, 0은 응답 없음) | {result['failed_by_status'] or '없음'} |",
        f"| 성공한 요청의 응답 시간 | 중앙 {result['latency_ok_p50_ms']}ms, 99% {result['latency_ok_p99_ms']}ms, 최대 {result['latency_ok_max_ms']}ms |",
        "",
        "| 서버 | 미리 비움 | 패키지 변경 | 재부팅 | 걸린 시간(초) | 실패한 요청 | 실패 구간(재부팅 명령 기준, 초) |",
        "|---|---|---|---|---|---|---|",
    ]
    for host, s in servers.items():
        span = "—" if not s["failed_requests"] else f"{s['first_failure_after_reboot_seconds']} ~ {s['last_failure_after_reboot_seconds']}"
        lines.append(f"| {host} | {'예' if s['drained'] else '아니오'} | {'예' if s['packages_changed'] else '아니오'} "
                     f"| {'예' if s['rebooted'] else '아니오'} | {s['seconds_total']} | {s['failed_requests']} | {span} |")
    lines.append("")
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
