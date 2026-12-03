#!/usr/bin/env python3
"""시나리오 B(복원 도중 S3 단절) 결과 정리. chaos/mid-restore-cut.sh가 마지막에 호출한다.

    mid_restore_report.py <결과 디렉터리> <실행 ID> <fetch|replay> <시작 타임라인>

입력은 스크립트가 남긴 파일(events.jsonl, db-states.tsv, loadgen.jsonl, present-*.txt, restore-*.json 등)이고,
결과는 같은 디렉터리의 result.json과 summary.md다. 시각은 모두 스크립트와 VM이 찍은 epoch 초에서 계산한다.
"""

import json
import sys
from pathlib import Path


def read_lines(path):
    p = Path(path)
    return [x for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.exists() else []


def load_json(path):
    p = Path(path)
    if not p.exists() or not p.read_text(encoding="utf-8").strip():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def main():
    out, run_id, phase, start_tl = Path(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[4])
    ev = {}
    kills = []
    for line in read_lines(out / "events.jsonl"):
        e = json.loads(line)
        ev.setdefault(e["event"], e)
        if e["event"] == "kill":
            kills.append(e)

    def t(name):
        return float(ev[name]["t"]) if name in ev else None

    # VM 상태 기록: 시각, 복구 중 여부(t/f/down), postmaster(up/gone), 차단(blocked/open), startup 제목
    states = []
    for line in read_lines(out / "db-states.tsv"):
        cols = line.split("\t")
        if len(cols) >= 4:
            states.append({"t": float(cols[0]), "rec": cols[1], "pm": cols[2], "rule": cols[3],
                           "startup": cols[4] if len(cols) > 4 else ""})

    a1s, a1e, a2s, a2e = t("attempt1_start"), t("attempt1_end"), t("attempt2_start"), t("attempt2_end")
    cut = t("cut")
    killed = t("kill")
    in_a1 = [s for s in states if a1s <= s["t"] <= a1e]
    # 1차 복구 동안 쓰기 가능(f)이 한 번이라도 보였는가 = 반쪽 데이터로 승격했는가(차단 뒤만 본다)
    after_cut = [s for s in in_a1 if cut and s["t"] >= cut]
    writable_after_cut = next((s for s in after_cut if s["rec"] == "f"), None)
    # fetch 단계에서는 차단 전에 이미 PostgreSQL이 멈춰 있으므로 "내려감"을 재지 않는다.
    pm_gone_after_cut = None if phase == "fetch" else next((s for s in after_cut if s["pm"] == "gone"), None)
    # 2차가 시작될 때 1차의 반쪽 DB가 아직 쓰기 가능일 수 있다. 2차가 DB를 내린 뒤 처음 다시 쓰기 가능해진 때를 쓴다.
    final_writable = None
    went_down = False
    for s_ in states:
        if not a2s or s_["t"] < a2s:
            continue
        if s_["rec"] != "f":
            went_down = True
        elif went_down:
            final_writable = s_
            break
    last_title = next((s["startup"] for s in reversed(after_cut) if ": startup" in s["startup"]), "")

    sent = [json.loads(x) for x in read_lines(out / "loadgen.jsonl")]
    acked = {r["item"] for r in sent if r["ok"]}
    present2 = set(read_lines(out / "present-2-after-second.txt"))
    lost2 = sorted(acked - present2, key=lambda x: int(x.rsplit("-", 1)[1]))
    present1 = read_lines(out / "present-1-after-first.txt")
    lost1 = len(acked - set(present1)) if (out / "present-1-after-first.txt").exists() else None

    ref = load_json(out / "reference.json") or {}
    st2 = load_json(out / "state-2-after-second.json") or {}
    r1 = load_json(out / "restore-1.json")
    r2 = load_json(out / "restore-2.json") or {}
    asides0 = read_lines(out / "asides-0-before.txt")
    asides1 = read_lines(out / "asides-1-after-first.txt")
    watcher = " ".join(read_lines(out / "watcher.txt"))

    def rnd(x):
        return None if x is None else round(x, 1)

    result = {
        "run_id": run_id,
        "scenario": f"mid-restore-cut-{phase}" + ("-kill" if killed else ""),
        "restore_command": " ".join(read_lines(out / "restore-command.txt")),
        "start_timeline": start_tl,
        "watcher": watcher,
        "cut_while_fetch_running": ("fetch-running" in watcher) if phase == "fetch" else None,
        "attempt1": {
            "exit_code": int(ev["attempt1_end"]["value"]),
            "db_after": ev.get("after1_state", {}).get("value"),
            "became_writable_after_cut": writable_after_cut is not None,
            "seconds_cut_to_writable": rnd(writable_after_cut["t"] - cut) if writable_after_cut else None,
            "seconds_cut_to_postmaster_gone": rnd(pm_gone_after_cut["t"] - cut) if pm_gone_after_cut else None,
            "seconds_cut_to_attempt_end": rnd(a1e - cut) if cut else None,
            "sigterm_count": len(kills),
            "sigterm_files": [k["value"] for k in kills],
            "seconds_cut_to_sigterm": rnd(killed - cut) if (killed and cut) else None,
            "seconds_sigterm_to_writable": rnd(writable_after_cut["t"] - killed) if (killed and writable_after_cut) else None,
            "seconds_sigterm_to_postmaster_gone": rnd(pm_gone_after_cut["t"] - killed) if (killed and pm_gone_after_cut) else None,
            "seconds_attempt_total": rnd(a1e - a1s),
            "last_startup_title": last_title,
            "lost_acked_orders_if_writable": lost1,
            "canary_present_if_writable": " ".join(read_lines(out / "canary-1-after-first.txt")) or None,
            "moved_aside_by_attempt1": sorted(set(asides1) - set(asides0)),
            "previous_asides_deleted_by_attempt1": sorted(set(asides0) - set(asides1)),
            "result_file_written": r1 is not None,
        },
        "after_unblock_20s": ev.get("after_unblock_state", {}).get("value"),
        "attempt2": {
            "exit_code": int(ev["attempt2_end"]["value"]),
            "seconds_start_to_writable": rnd(final_writable["t"] - a2s) if final_writable else None,
            "playbook": r2.get("timings_seconds"),
            "target_time": r2.get("target_time"),
            "target_timeline": r2.get("target_timeline"),
            "backup_used": r2.get("backup_used"),
        },
        "seconds_attempt1_start_to_final_writable": rnd(final_writable["t"] - a1s) if final_writable else None,
        "extra_seconds_vs_attempt2_alone": rnd((final_writable["t"] - a1s) - (final_writable["t"] - a2s))
        if final_writable else None,
        "orders": {
            "acked_by_loadgen": len(acked),
            "lost_after_final": len(lost2),
            "canary_present_after_final": " ".join(read_lines(out / "canary-2-after-second.txt")) or None,
            "lost_items": lost2[:20],
            "reference": ref,
            "after_final": st2,
        },
        "iptables_rule_left": " ".join(read_lines(out / "rule-after.txt")) == "yes",
        "asides_before": asides0,
        "asides_after_first": asides1,
        "asides_after_second": read_lines(out / "asides-2-after-second.txt"),
    }
    (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    a1 = result["attempt1"]
    verdict = "반쪽 데이터로 쓰기 가능이 됐다(위험)" if a1["became_writable_after_cut"] else "쓰기 가능이 되지 않았다(안전)"
    lines = [
        f"# 시나리오 B: 복원 도중 S3 단절 ({phase}) — {run_id}",
        "",
        f"- restore_command: `{result['restore_command']}`",
        f"- 시작 타임라인 {start_tl}, 기준점 주문 {ref.get('orders')}건(최대 id {ref.get('max_id')}), 부하가 응답받은 주문 {len(acked)}건",
        f"- 감시 루프 기록: `{watcher or '차단하지 못함'}`",
        "",
        "## 1차 복구(도중 차단)",
        "",
        "| 항목 | 값 |",
        "|---|---|",
        f"| 플레이북 종료 코드 | {a1['exit_code']} |",
        f"| 차단 뒤 DB | {verdict} |",
        f"| 멈춘 wal-fetch에 보낸 SIGTERM | {len(kills)}번 {', '.join(a1['sigterm_files'])} (첫 번째는 차단 {a1['seconds_cut_to_sigterm']}초 뒤) |",
        f"| 첫 SIGTERM → 쓰기 가능 / PostgreSQL 사라짐 | {a1['seconds_sigterm_to_writable']}초 / {a1['seconds_sigterm_to_postmaster_gone']}초 |",
        f"| 차단 → 쓰기 가능 | {a1['seconds_cut_to_writable']}초 |",
        f"| 차단 → PostgreSQL 프로세스 사라짐 | {a1['seconds_cut_to_postmaster_gone']}초 |",
        f"| 차단 → 플레이북 끝 | {a1['seconds_cut_to_attempt_end']}초 |",
        f"| 1차 플레이북 전체 | {a1['seconds_attempt_total']}초 |",
        f"| 1차 직후 DB 상태(pg_is_in_recovery) | {a1['db_after']} |",
        f"| 차단 중 마지막 startup 제목 | `{a1['last_startup_title']}` |",
        f"| 1차가 옮겨 둔 원래 데이터 디렉터리(남아 있음) | {', '.join(a1['moved_aside_by_attempt1']) or '없음'} |",
        f"| 1차가 지운 이전 복구본 | {', '.join(a1['previous_asides_deleted_by_attempt1']) or '없음'} |",
        f"| 1차가 쓰기 가능했다면 그때 없던 응답받은 주문 / 기준점 표식 | {a1['lost_acked_orders_if_writable']} / {a1['canary_present_if_writable']} |",
        "",
        f"차단을 풀고 20초 뒤 DB: `{result['after_unblock_20s']}`",
        "",
        "## 2차 복구(차단 해제 뒤 재시도)",
        "",
        "| 항목 | 값 |",
        "|---|---|",
        f"| 종료 코드 | {result['attempt2']['exit_code']} |",
        f"| 목표 | {result['attempt2']['target_time']}, 타임라인 {result['attempt2']['target_timeline']} |",
        f"| 사용한 백업 | {result['attempt2']['backup_used']} |",
        f"| 2차 시작 → 쓰기 가능 | {result['attempt2']['seconds_start_to_writable']}초 |",
        f"| 1차 시작 → 최종 쓰기 가능 | {result['seconds_attempt1_start_to_final_writable']}초 |",
        f"| 단절로 늘어난 시간(1차 시작 → 2차 시작) | {result['extra_seconds_vs_attempt2_alone']}초 |",
        f"| 최종 손실(응답받았는데 없는 주문) / 기준점 표식 | {len(lost2)}건 / {result['orders']['canary_present_after_final']} |",
        f"| 최종 주문 수 | {st2.get('orders')} (기준점 {ref.get('orders')}) |",
        f"| 남은 차단 규칙 | {'있음' if result['iptables_rule_left'] else '없음'} |",
        "",
        "근거: events.jsonl(호스트 시각), db-states.tsv(VM 1초 간격 상태), watcher.txt, restore-1.log, restore-2.log,",
        "pglog-1-after-first.txt, loadgen.jsonl, present-2-after-second.txt. 한 번 실행한 값이다.",
        "",
    ]
    (out / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
