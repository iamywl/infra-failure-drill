#!/usr/bin/env python3
"""장애 주입 실험의 기록을 분석해 손실과 중단 시간을 계산하고 리포트를 쓴다.

입력(--dir 안): loadgen.jsonl, present-items.txt, restore.json
출력(--dir 안): result.json, report.md

용어
- 응답받은 주문: 클라이언트가 201 응답을 받은 주문. 사용자에게 "접수됐다"고 말한 것이다.
- 손실: 장애 전에 응답받았는데 복구 후 DB에 없는 주문.
- 측정 RPO: 장애 시각에서 가장 먼저 잃은 주문의 응답 시각을 뺀 값. 잃은 데이터가 걸친 시간 폭이다.
- 측정 RTO: 장애 시각부터 주문이 다시 성공하기 시작한 시각까지.
"""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

TITLES = {
    "disk-loss": "데이터 디스크 손실 → 최신 시점으로 복구",
    "accidental-delete": "주문 전체 삭제 → 삭제 직전 시점으로 복구",
}


def clock(ts):
    return datetime.fromtimestamp(ts).strftime("%H:%M:%S.%f")[:-3]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", required=True, choices=sorted(TITLES))
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--dir", required=True)
    parser.add_argument("--t-fault", type=float, required=True)
    parser.add_argument("--t-recover-start", type=float, required=True)
    parser.add_argument("--t-recover-end", type=float, required=True)
    parser.add_argument("--target-time", default="")
    parser.add_argument("--archive-timeout", default="")
    parser.add_argument("--warmup", default="")
    args = parser.parse_args()

    out = Path(args.dir)
    events = [json.loads(line) for line in (out / "loadgen.jsonl").read_text(encoding="utf-8").splitlines() if line]
    present = set((out / "present-items.txt").read_text(encoding="utf-8").split())
    restore = json.loads((out / "restore.json").read_text(encoding="utf-8"))

    # 복구 목표 시각이 있으면(삭제 사고) 그 시각이 "지켜야 할 데이터"의 경계다.
    if args.target_time:
        boundary = datetime.strptime(args.target_time, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc).timestamp()
    else:
        boundary = args.t_fault

    acked = [e for e in events if e["ok"]]
    acked_before = [e for e in acked if e["t_done"] <= boundary]
    lost = [e for e in acked_before if e["item"] not in present]
    # 경계와 복구 시작 사이에 응답받은 주문. 삭제 사고에서는 과거로 되돌리므로 설계상 사라진다.
    acked_between = [e for e in acked if boundary < e["t_done"] <= args.t_recover_start]
    discarded_by_design = [e for e in acked_between if e["item"] not in present]

    failures_after = [e for e in events if not e["ok"] and e["t_send"] >= boundary]
    first_failure = min((e["t_send"] for e in failures_after), default=None)
    ok_after_recovery = [e for e in acked if e["t_done"] > args.t_recover_start and e["item"] in present]
    first_ok_after = min((e["t_done"] for e in ok_after_recovery), default=None)

    # 응답받았는데 복구 후 없는 주문 전체. 경계 전의 손실만 세면 사용자가 본 손실보다 적게 나온다.
    missing_all = [e for e in acked if e["item"] not in present]
    missing_after_recover_start = [e for e in missing_all if e["t_done"] > args.t_recover_start]

    rpo = round(boundary - min(e["t_done"] for e in lost), 1) if lost else 0.0
    rto = round(first_ok_after - args.t_fault, 1) if first_ok_after else None
    outage = round(first_ok_after - first_failure, 1) if first_ok_after and first_failure else None

    result = {
        "run_id": args.run_id,
        "scenario": args.scenario,
        "archive_timeout": args.archive_timeout,
        "warmup_seconds": args.warmup,
        "condition": "",
        "target_time_utc": args.target_time or None,
        "requests": {"sent": len(events), "acked": len(acked), "failed": len(events) - len(acked)},
        "acked_before_boundary": len(acked_before),
        "lost_acked_orders": len(lost),
        "measured_rpo_seconds": rpo,
        "acked_after_boundary_discarded_by_design": len(discarded_by_design),
        "acked_missing_total": len(missing_all),
        "acked_missing_after_recover_start": len(missing_after_recover_start),
        "boundary_minus_fault_seconds": round(boundary - args.t_fault, 3),
        "measured_rto_seconds": rto,
        "service_outage_seconds": outage,
        "recovery_playbook_seconds": round(args.t_recover_end - args.t_recover_start, 1),
        "restore": restore,
        "clock": {
            "fault": clock(args.t_fault),
            "recover_start": clock(args.t_recover_start),
            "first_failure": clock(first_failure) if first_failure else None,
            "first_ok_after_recovery": clock(first_ok_after) if first_ok_after else None,
            "recover_playbook_end": clock(args.t_recover_end),
        },
    }
    (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    timings = restore["timings_seconds"]
    lines = [
        f"# 장애 주입 리포트 {args.run_id}",
        "",
        f"- 시나리오: **{TITLES[args.scenario]}**",
        f"- 복구에 쓴 백업: `{restore['backup_used']}`",
        f"- 복구 목표: {restore['target_time']}",
        f"- WAL 보관 주기(archive_timeout): {args.archive_timeout}, 장애 전 부하 시간: {args.warmup}초",
        f"- 복구 후 타임라인: {restore['after']['timeline']}",
        "",
        "## 측정 결과",
        "",
        "| 항목 | 값 | 의미 |",
        "|---|---|---|",
        f"| 손실된 주문 | {len(lost)}건 / {len(acked_before)}건 | 경계 시각 전에 응답받았는데 복구 후 없는 주문 |",
        f"| 측정 RPO | {rpo}초 | 잃은 데이터가 걸친 시간 폭 (목표: WAL 보관 주기 {args.archive_timeout})  |",
        f"| 측정 RTO | {rto}초 | 장애 시각부터 주문이 다시 성공하기까지 |",
        f"| 서비스 중단 | {outage}초 | 첫 실패부터 다시 성공하기까지 |",
        f"| 복구 플레이북 실행 | {result['recovery_playbook_seconds']}초 | 후속 전체 백업 포함 |",
    ]
    if args.target_time:
        lines.append(
            f"| 설계상 버려진 주문 | {len(discarded_by_design)}건 | 목표 시각 뒤, 복구를 시작하기 전까지 응답받은 주문. 과거 시점으로 되돌리면 함께 사라진다 |"
        )
    lines.append(
        f"| 응답받고 사라진 주문 전체 | {len(missing_all)}건 | 경계와 무관하게, 201 응답을 받았는데 복구 후 DB에 없는 주문. "
        f"그중 복구를 시작한 뒤에 응답받은 것 {len(missing_after_recover_start)}건 |"
    )
    lines += [
        "",
        "## 시간 순서 (호스트 시각)",
        "",
        "| 시각 | 사건 |",
        "|---|---|",
        *[
            f"| {clock(ts)} | {label} |"
            for ts, label in sorted(
                (ts, label) for ts, label in [
                    (args.t_fault, "장애 주입"),
                    (args.t_recover_start, "복구 플레이북 시작"),
                    (first_failure, "주문 요청이 처음 실패"),
                    (first_ok_after, "주문 요청이 다시 성공"),
                    (args.t_recover_end, "복구 플레이북 종료(후속 백업 포함)"),
                ] if ts is not None
            )
        ],
        "",
        "## 복구 단계별 소요 시간",
        "",
        "| 단계 | 초 |",
        "|---|---|",
        f"| DB 중지와 디스크·디렉터리 준비 | {timings['stop_and_prepare']} |",
        f"| 백업 내려받기 | {timings['backup_fetch']} |",
        f"| WAL 재생 후 쓰기 가능해지기까지 | {timings['wal_replay_until_writable']} |",
        f"| **복구 시작부터 쓰기 가능까지** | {timings['total_until_writable']} |",
        f"| 후속 전체 백업 | {timings['follow_up_full_backup']} |",
        "",
        "## 부하",
        "",
        f"- 보낸 요청 {len(events)}건, 응답받은 주문 {len(acked)}건, 실패 {len(events) - len(acked)}건",
        "",
        "## 읽을 때 주의할 점",
        "",
        "- 장애를 낸 직후 스크립트가 바로 복구를 시작했다. 사람이 알아채고 판단하는 시간은 들어 있지 않다.",
        "- 데이터가 수백 건인 실습 환경의 값이다. 데이터가 커지면 내려받기와 WAL 재생 시간이 늘어난다.",
        "- 한 번의 실행 결과다. 장애 시점이 WAL 보관 주기의 어디에 걸리느냐에 따라 손실 건수가 달라진다.",
        "",
    ]
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")

    print(f"  손실 {len(lost)}건 / 경계 전 응답 {len(acked_before)}건, 측정 RPO {rpo}초")
    print(f"  측정 RTO {rto}초, 서비스 중단 {outage}초")
    if args.target_time:
        print(f"  설계상 버려진 주문 {len(discarded_by_design)}건, 목표 시각 - 장애 시각 {boundary - args.t_fault:.3f}초")
    print(f"  응답받고 사라진 주문 전체 {len(missing_all)}건(복구 시작 뒤 응답 {len(missing_after_recover_start)}건)")


if __name__ == "__main__":
    main()
