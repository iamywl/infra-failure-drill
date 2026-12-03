#!/usr/bin/env python3
"""시나리오 A(타임라인 분기 재복구)의 결과를 계산해 result.json과 summary.md를 쓴다.

    timeline_report.py <결과 디렉터리> <실행 ID> <explicit|latest> <시작 타임라인> <T1> <T2> <지운 주문 수> <archive_timeout>

모든 값은 timeline-branch-drill.sh가 찍은 시각(events.jsonl), 부하 기록(loadgen.jsonl),
복구 플레이북의 결과 파일(restore-1.json, restore-2.json), DB에서 읽은 상태 파일에서 계산한다.
표준 라이브러리만 쓴다.

부하 주문은 응답 시각(t_done)으로 네 구간에 나눈다.
- A 사고 전: T1 이전에 응답받음. 2차 복구 뒤 모두 있어야 한다(없으면 손실).
- B 사고 뒤 원래 갈래: T1 뒤, 1차 복구 시작 전. 2차 복구가 T1으로 되돌리므로 사라지는 것이 맞다.
- C 1차 복구 시작 ~ 2차 복구가 DB를 멈춘 때(2차 복구 시작 뒤 첫 실패 요청): 주로 1차 복구가 만든 새 타임라인에 쓴 주문.
  2차 복구 뒤 사라지는 것이 맞다. 2차 플레이북이 시작하고 DB를 멈추기 전(약 2초)에 응답받은 주문도 여기 든다.
- D 그 뒤: 2차 복구가 만든 타임라인에 쓴 주문. 있어야 한다.
"""

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path


def load(path):
    p = Path(path)
    if not p.exists() or not p.read_text().strip():
        return None
    return json.loads(p.read_text())


def iso_epoch(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc).timestamp()


def walfile_tl(state):
    return int(state["walfile"][:8], 16) if state else None


def backup_tl(name):
    m = re.match(r"base_([0-9A-F]{8})", name or "")
    return int(m.group(1), 16) if m else None


def clock(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%H:%M:%S.%f")[:-3] if ts else None


def verify_status(path):
    text = Path(path).read_text() if Path(path).exists() else ""
    integ = re.search(r"integrity check status: (\w+)", text)
    tl = re.search(r"timeline check status: (\w+)", text)
    rows = re.findall(r"\|\s+(\d+)\s+\|\s+([0-9A-F]+)\s+\|\s+([0-9A-F]+)\s+\|\s+(\d+)\s+\|\s+(\w+)\s+\|", text)
    return {
        "integrity": integ.group(1) if integ else None,
        "timeline": tl.group(1) if tl else None,
        "timelines": [{"tli": int(r[0]), "start": r[1], "end": r[2], "segments": int(r[3]), "status": r[4]} for r in rows],
    }


def outage(events, start, end_limit=None):
    """start 뒤 첫 실패 요청부터, 그 뒤 첫 성공 응답까지."""
    fails = [e["t_send"] for e in events if not e["ok"] and e["t_send"] >= start and (end_limit is None or e["t_send"] < end_limit)]
    if not fails:
        return None, None, None
    first_fail = min(fails)
    oks = [e["t_done"] for e in events if e["ok"] and e["t_send"] > first_fail]
    first_ok = min(oks) if oks else None
    return first_fail, first_ok, (round(first_ok - first_fail, 1) if first_ok else None)


def main():
    out, run_id, mode, start_tl, t1, t2, deleted, archive_timeout = sys.argv[1:9]
    out = Path(out)
    start_tl = int(start_tl)
    ev = {}
    for line in (out / "events.jsonl").read_text().splitlines():
        e = json.loads(line)
        ev.setdefault(e["event"], e)
    load_events = [json.loads(x) for x in (out / "loadgen.jsonl").read_text().splitlines() if x]
    present1 = set((out / "present-1-after-first.txt").read_text().split())
    present2 = set((out / "present-2-after-second.txt").read_text().split())
    r1, r2 = load(out / "restore-1.json"), load(out / "restore-2.json")
    s0, s1, s1b, s2 = (load(out / f) for f in ("state-0-before.json", "state-1-after-first.json",
                                                 "state-1b-branch.json", "state-2-after-second.json"))
    t1e = iso_epoch(t1)
    r1s, r1e, r2s, r2e = ev["r1_start"]["t"], ev["r1_end"]["t"], ev["r2_start"]["t"], ev["r2_end"]["t"]

    acked = [e for e in load_events if e["ok"]]
    f1, ok1, out1 = outage(load_events, r1s, r2s)
    f2, ok2, out2 = outage(load_events, r2s)
    # C와 D의 경계는 2차 복구가 DB를 멈춘 때다. 플레이북 시작(r2s)으로 나누면, DB가 멈추기 전에
    # 버려질 갈래에 쓰인 주문이 D에 들어가 손실처럼 보인다(첫 실행 20261203-024158에서 10건).
    cd_boundary = f2 if f2 else r2s
    zones = {
        "A_before_t1": [e for e in acked if e["t_done"] <= t1e],
        "B_after_t1_before_first_restore": [e for e in acked if t1e < e["t_done"] <= r1s],
        "C_first_restore_to_second_stop": [e for e in acked if r1s < e["t_done"] <= cd_boundary],
        "D_after_second_stop": [e for e in acked if e["t_done"] > cd_boundary],
    }
    zone_counts = {
        k: {"acked": len(v), "present_after_first": sum(e["item"] in present1 for e in v),
            "present_after_second": sum(e["item"] in present2 for e in v)}
        for k, v in zones.items()
    }
    lost = [e for e in zones["A_before_t1"] if e["item"] not in present2]

    hist = {k: (out / f"history-{k}.txt").read_text().split() for k in ("0-before", "1-after-first", "2-after-second")}
    used2 = r2["backup_used"] if r2 else None
    result = {
        "run_id": run_id,
        "scenario": "timeline-branch",
        "second_restore_timeline_mode": "explicit" if mode == "explicit" else "latest(지정 안 함)",
        "archive_timeout": archive_timeout,
        "t1_utc": t1,
        "t2_utc": t2,
        "t2_minus_t1_seconds": round(iso_epoch(t2) - t1e, 1),
        "orders_deleted_at_fault": int(deleted),
        "timeline": {
            "start": start_tl,
            "after_first": walfile_tl(s1),
            "after_second": walfile_tl(s2),
            "checkpoint_timeline": {"start": s0["checkpoint_timeline"], "after_first": s1["checkpoint_timeline"],
                                    "after_second": s2["checkpoint_timeline"]},
        },
        "first_restore": {
            "target_time": t2,
            "backup_used": r1["backup_used"],
            "backup_timeline": backup_tl(r1["backup_used"]),
            "backup_started_at": r1["backup_started_at"],
            "orders_after": s1["orders"],
            "orders_created_before_t1_after": int((out / "orders-before-t1-after-first.txt").read_text().strip()),
            "timings_seconds": r1["timings_seconds"],
            "service_outage_seconds": out1,
        },
        "branch_writes": {"orders_on_new_timeline_before_second": s1b["orders"]},
        "second_restore": {
            "target_time": t1,
            "target_timeline": r2.get("target_timeline"),
            "backup_used": used2,
            "backup_timeline": backup_tl(used2),
            "backup_started_at": r2["backup_started_at"],
            "backup_started_before_t1": r2["backup_started_at"] <= t1,
            "orders_after": s2["orders"],
            "orders_created_before_t1_after": int((out / "orders-before-t1-after-second.txt").read_text().strip()),
            "timings_seconds": r2["timings_seconds"],
            "total_until_writable_seconds": float(r2["timings_seconds"]["total_until_writable"]),
            "playbook_seconds": round(r2e - r2s, 1),
            "service_outage_seconds": out2,
        },
        "loadgen": {"sent": len(load_events), "acked": len(acked), "zones": zone_counts},
        "lost_acked_before_t1": len(lost),
        "lost_acked_after_second_stop": sum(e["item"] not in present2 for e in zones["D_after_second_stop"]),
        "success": len(lost) == 0 and walfile_tl(s2) == start_tl + 2
        and all(e["item"] in present2 for e in zones["D_after_second_stop"]),
        "history_files": hist,
        "wal_verify": {
            "before": verify_status(out / "wal-verify-0-before.txt"),
            "after_first": verify_status(out / "wal-verify-1-after-first.txt"),
            "after_second": verify_status(out / "wal-verify-2-after-second.txt"),
        },
        "clock_utc": {
            "fault": clock(ev["fault"]["t"]), "t2_recorded": clock(ev["t2"]["t"]),
            "first_restore_start": clock(r1s), "first_restore_end": clock(r1e),
            "first_failure_1": clock(f1), "first_ok_after_1": clock(ok1),
            "second_restore_start": clock(r2s), "second_restore_end": clock(r2e),
            "first_failure_2": clock(f2), "first_ok_after_2": clock(ok2),
        },
    }
    (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    z = zone_counts
    wv = result["wal_verify"]
    sr, fr = result["second_restore"], result["first_restore"]
    lines = [
        f"# 시나리오 A: 타임라인 분기 재복구 {run_id}",
        "",
        f"- 2차 복구의 타임라인 지정: **{result['second_restore_timeline_mode']}**"
        + (f" (target_timeline={sr['target_timeline']})" if mode == "explicit" else ""),
        f"- T1(사고 직전, 올바른 목표) `{t1}`, T2(사고 뒤, 잘못된 목표) `{t2}`, 간격 {result['t2_minus_t1_seconds']}초",
        f"- 사고 때 지운 주문 {deleted}건. WAL 보관 주기 {archive_timeout}",
        f"- 판정: **{'성공' if result['success'] else '실패'}** (T1 전에 응답받은 주문 중 사라진 것 {len(lost)}건, "
        f"타임라인 {start_tl} → {result['timeline']['after_first']} → {result['timeline']['after_second']})",
        "",
        "## 두 번의 복구",
        "",
        "| 항목 | 1차(잘못된 T2) | 2차(T1) |",
        "|---|---|---|",
        f"| 쓴 백업 | `{fr['backup_used']}` | `{sr['backup_used']}` |",
        f"| 백업의 타임라인 / 시작 시각 | {fr['backup_timeline']} / {fr['backup_started_at']} | {sr['backup_timeline']} / {sr['backup_started_at']} |",
        f"| 복구 뒤 타임라인(WAL 파일 이름) | {result['timeline']['after_first']} | {result['timeline']['after_second']} |",
        f"| 복구 뒤 주문 수 | {fr['orders_after']} | {sr['orders_after']} |",
        f"| 그중 T1 이전에 만든 주문 | {fr['orders_created_before_t1_after']} | {sr['orders_created_before_t1_after']} |",
        f"| 멈춤부터 쓰기 가능까지(total_until_writable) | {fr['timings_seconds']['total_until_writable']}초 | {sr['timings_seconds']['total_until_writable']}초 |",
        f"| 백업 내려받기 / WAL 재생 | {fr['timings_seconds']['backup_fetch']} / {fr['timings_seconds']['wal_replay_until_writable']}초 "
        f"| {sr['timings_seconds']['backup_fetch']} / {sr['timings_seconds']['wal_replay_until_writable']}초 |",
        f"| 서비스 중단(부하의 첫 실패 → 다시 성공) | {fr['service_outage_seconds']}초 | {sr['service_outage_seconds']}초 |",
        f"| 플레이북 전체(후속 전체 백업 포함) | {round(r1e - r1s, 1)}초 | {sr['playbook_seconds']}초 |",
        "",
        "## 부하 주문의 행방 (응답받은 주문, 응답 시각 기준)",
        "",
        "| 구간 | 응답받음 | 1차 뒤 남음 | 2차 뒤 남음 | 2차 뒤 기대 |",
        "|---|---|---|---|---|",
        f"| A 사고 전(T1 이전) | {z['A_before_t1']['acked']} | {z['A_before_t1']['present_after_first']} | {z['A_before_t1']['present_after_second']} | 모두 |",
        f"| B 사고 뒤 원래 갈래 | {z['B_after_t1_before_first_restore']['acked']} | {z['B_after_t1_before_first_restore']['present_after_first']} | {z['B_after_t1_before_first_restore']['present_after_second']} | 0 |",
        f"| C 1차 복구 시작 ~ 2차 복구가 DB를 멈춤 | {z['C_first_restore_to_second_stop']['acked']} | {z['C_first_restore_to_second_stop']['present_after_first']} | {z['C_first_restore_to_second_stop']['present_after_second']} | 0 |",
        f"| D 2차 복구가 DB를 멈춘 뒤 | {z['D_after_second_stop']['acked']} | - | {z['D_after_second_stop']['present_after_second']} | 모두 |",
        "",
        "B 중 1차 뒤에 남는 것이 맞는 것은 T2 전에 응답받은 주문뿐이다(1차는 T2로 되돌린다).",
        "C의 '1차 뒤 남음'은 1차 복구 직후에 조회한 값이라 그 뒤에 쓴 주문은 세지 않는다.",
        "C와 D의 경계는 2차 복구 시작 뒤 처음 실패한 요청의 보낸 시각(DB가 멈춘 때)이다. "
        "그 전에 응답받은 주문은 버려질 갈래에 쓰인 것이라 사라지는 것이 맞다.",
        "",
        "## 저장소의 타임라인 이력 파일과 wal-verify",
        "",
        "| 시점 | 이력 파일 | integrity | timeline | 타임라인별 WAL 구간 |",
        "|---|---|---|---|---|",
    ]
    for key, label in (("before", "시작 전"), ("after_first", "1차 뒤"), ("after_second", "2차 뒤")):
        hk = {"before": "0-before", "after_first": "1-after-first", "after_second": "2-after-second"}[key]
        tls = ", ".join(f"{t['tli']}:{t['segments']}개 {t['status']}" for t in wv[key]["timelines"])
        lines.append(f"| {label} | {' '.join(hist[hk]) or '없음'} | {wv[key]['integrity']} | {wv[key]['timeline']} | {tls} |")
    lines += [
        "",
        "## 시간 순서 (UTC)",
        "",
        "| 시각 | 사건 |",
        "|---|---|",
        *[f"| {v} | {k} |" for k, v in sorted(result["clock_utc"].items(), key=lambda kv: kv[1] or "") if v],
        "",
        "근거 파일: events.jsonl, loadgen.jsonl, restore-1/2.json·log, state-*.json, present-*.txt, history-*.txt, wal-verify-*.txt, backups-*.json",
    ]
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:8]))


if __name__ == "__main__":
    main()
