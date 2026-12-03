#!/usr/bin/env python3
"""시나리오 C(키 교체 뒤 복구) 결과 정리. chaos/key-rotation-restore.sh가 마지막에 호출한다.

    key_rotation_report.py <결과 디렉터리> <실행 ID>

입력은 스크립트가 남긴 파일(events.jsonl, snap-*.json, case-*.json, backup-*.json, rotate.json, loadgen-*.jsonl,
archiver-*.json, backups-*.json)이고, 결과는 같은 디렉터리의 result.json과 summary.md다.
경우별 판정은 미리 적어 둔 가설과 실제 결과를 나란히 놓는 것까지만 한다. 시각은 스크립트가 찍은 epoch 초다.
"""

import json
import sys
from pathlib import Path

# 경우별 가설(스크립트 머리 주석과 같다). expect: pass(기준과 일치하는 복원) 또는 fail(쓰기 가능 상태가 되지 않음)
HYPOTHESES = {
    "c1-v1-before-rotation": ("pass", "교체 전 시점은 V1 키만으로 복원된다"),
    "c2-v2-latest": ("fail", "V1 전체 백업 위의 V2 변경분은 V2 키로 복원되지 않는다"),
    "c3-v1-latest": ("fail", "같은 변경분은 V1 키로도 복원되지 않는다"),
    "c4-v1-full-to-latest": ("fail", "V1 키로 최신까지 재생하면 교체 뒤 WAL(V2)에서 복구가 중단된다(조용한 성공이 아님)"),
    "c5-v2-latest-after-full": ("pass", "V2 전체 백업 뒤에는 V2 키만으로 최신까지 복원된다"),
    "c6-wrong-key": ("fail", "틀린 키는 제한 시간(walg_fetch_timeout) 안에 실패로 끝난다"),
    # recheck(고친 뒤): 운영과 같은 구성(V2 키 + 옛 키 목록)
    "r1-v2-keyring-latest": ("pass", "옛 키 목록이 있으면 V1으로 암호화된 이력 파일도 읽혀 최신까지 복원된다"),
    "r2-v2-keyring-v1-backup": ("fail", "옛 키 목록은 WAL에만 쓰인다. V1 전체 백업 내려받기는 V2 키로 실패한다(남은 한계)"),
}


def load_json(path):
    p = Path(path)
    if not p.exists() or not p.read_text(encoding="utf-8").strip():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def read_lines(path):
    p = Path(path)
    return [x for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.exists() else []


def loadgen_stats(path):
    rows = [json.loads(x) for x in read_lines(path)]
    ok = sum(1 for r in rows if r.get("ok"))
    return {"sent": len(rows), "ok": ok, "failed": len(rows) - ok}


def outcome(c):
    """실제 결과를 한 단어로: restored(기준과 일치), mismatch(쓰기 가능하지만 기준과 다름), fetch_failed, replay_aborted."""
    if int(c["fetch"]["exit_code"]) != 0:
        return "fetch_failed"
    if not c["writable"]:
        return "replay_aborted"
    return "restored" if c["matches_expected"] else "mismatch"


def key_errors(lines):
    """PostgreSQL·WAL-G 출력에서 원인을 말해 주는 줄만 고른다."""
    words = ("ti-wal-restore", "decrypt", "Decrypt", "FATAL", "could not restore", "recovery stopping",
             "redo done", "archive recovery complete", "ERROR")
    return [x for x in lines if any(w in x for w in words)][-6:]


def main():
    out, run_id = Path(sys.argv[1]), sys.argv[2]
    ev = {}
    for line in read_lines(out / "events.jsonl"):
        e = json.loads(line)
        ev.setdefault(e["event"], e)

    snaps = {n: load_json(out / f"snap-{n}.json") for n in ("p1", "p2", "p3", "p4")}
    snaps = {n: v for n, v in snaps.items() if v}
    rotate = load_json(out / "rotate.json") or {}
    backups = {p.stem.replace("backup-", ""): load_json(p) for p in sorted(out.glob("backup-*.json"))}
    archiver = {n: load_json(out / f"archiver-{n}.json") for n in ("0-before", "1-after-rotation", "2-after")}
    archiver = {n: v for n, v in archiver.items() if v}
    load = {n: loadgen_stats(out / f"loadgen-{n}.jsonl") for n in ("a", "b") if (out / f"loadgen-{n}.jsonl").exists()}

    cases = []
    for name in HYPOTHESES:
        c = load_json(out / f"case-{name}.json")
        if c is None:
            continue
        expect, why = HYPOTHESES[name]
        got = outcome(c)
        cases.append({
            "case": name,
            "key": c["key"],
            "backup": c["backup_requested"],
            "target": c["target_time"],
            "hypothesis": why,
            "expected_outcome": "restored" if expect == "pass" else "not writable",
            "outcome": got,
            "hypothesis_held": (got == "restored") if expect == "pass" else got in ("fetch_failed", "replay_aborted"),
            "fetch_exit_code": int(c["fetch"]["exit_code"]),
            "fetch_seconds": float(c["fetch"]["seconds"]),
            "restore_seconds": float(c["restore_seconds"]),
            "expected": c["expected"],
            "restored": c["restored"],
            "evidence": key_errors(c["fetch"]["output_tail"]) + key_errors(c["pg_log_tail"]),
        })

    failed_before = int(archiver["0-before"]["failed"]) if "0-before" in archiver else None
    failed_after = int(archiver["2-after"]["failed"]) if "2-after" in archiver else None
    result = {
        "run_id": run_id,
        "scenario": "C 키 교체 뒤 과거 백업 복구",
        "rotation": {
            "old_key_file": rotate.get("old_key_file"),
            "old_fingerprint": rotate.get("old_fingerprint"),
            "new_fingerprint": rotate.get("new_fingerprint"),
            "apply_seconds": round(float(rotate["apply_finished"]) - float(rotate["apply_started"]), 1) if rotate else None,
            "wal_archived_with_new_key_at_check": rotate.get("wal_segment_after"),
            "full_backup_in_rotation": rotate.get("full_backup") or "건너뜀(1차 실험)",
        },
        "backups": backups,
        "snapshots": snaps,
        "cases": cases,
        "loadgen": load,
        "archiver": {"failed_before": failed_before, "failed_after": failed_after, "detail": archiver},
    }
    (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    word = {"restored": "복원됨(기준과 일치)", "mismatch": "쓰기 가능하지만 기준과 다름", "fetch_failed": "내려받기 실패",
            "replay_aborted": "WAL 재생 중단"}
    prev = (out / "previous-run.txt").read_text(encoding="utf-8").strip() if (out / "previous-run.txt").exists() else ""
    L = [f"# 시나리오 C: 키 교체 뒤 복구 ({run_id}{', 고친 뒤 다시 보기' if prev else ''})", ""]
    if prev:
        L += [f"1차 실행(`{prev}`)에서 드러난 문제(c5: V2 전체 백업 뒤에도 V2 키만으로는 복원되지 않음, 트러블슈팅 013)를 고친 뒤,",
              "키는 바꾸지 않고 운영과 같은 구성(V2 키 + 옛 키 목록 /etc/wal-g/keyring)으로 격리 VM에 다시 복원했다. 각 경우 1회 실행.",
              "아래 '키 교체' 절은 1차 실행의 교체 기록을 옮긴 것이다.", ""]
    else:
        L += ["운영 WAL-G 암호화 키를 V1에서 V2로 바꾼 뒤(되돌리지 않음), 격리 VM에서 키·백업·목표 시점을 바꿔 가며 복원했다.",
              "1차(c1~c4)는 교체 직후 전체 백업 없이 변경분 백업만 받은 상태, 2차(c5~c6)는 V2 전체 백업을 받은 뒤다. 각 경우 1회 실행.", ""]
    L += ["## 키 교체", "",
          f"- 옛 키 보관: `{result['rotation']['old_key_file']}` (지문 {result['rotation']['old_fingerprint']}), "
          f"새 키 지문 {result['rotation']['new_fingerprint']} (SHA-256 앞 12자. 키 값은 남기지 않는다)",
          f"- DB 서버 반영(site.yml --limit db): {result['rotation']['apply_seconds']}초. 반영 확인 때 새 키로 보관한 WAL "
          f"{result['rotation']['wal_archived_with_new_key_at_check']}",
          ]
    for k, b in backups.items():
        if b:
            L.append(f"- 백업 {k}: 종료 코드 {b['exit_code']}, {b['latest_backup']}, {b['duration_seconds']}초")
    L.append(f"- WAL 보관 실패 횟수(pg_stat_archiver.failed_count): 시작 {failed_before} → 끝 {failed_after}")
    L += ["", "## 기준점(운영 DB, 주문 테이블을 잠그고 읽은 값)", "", "| 기준점 | 시각(UTC) | 주문 수 | 최대 id |", "|---|---|---|---|"]
    for n, s in snaps.items():
        if s:
            L.append(f"| {n} | {s['t']} | {s['count']} | {s['max_id']} |")
    L += ["", "## 복원 결과", "",
          "| 경우 | 키 | 백업 | 목표 | 가설 | 결과 | 가설 맞음 | 내려받기 종료 코드 | 내려받기 초 | 복원 초 | 복원본 주문 수(기준) |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in cases:
        got_rows = c["restored"].get("total_rows", "-") if c["restored"] else "-"
        L.append(f"| {c['case']} | {c['key']} | {c['backup']} | {c['target']} | {c['hypothesis']} | {word[c['outcome']]} | "
                 f"{'예' if c['hypothesis_held'] else '아니오'} | {c['fetch_exit_code']} | {c['fetch_seconds']} | "
                 f"{c['restore_seconds']} | {got_rows}({c['expected']['count']}) |")
    L += ["", "복원 초: 백업 내려받기 시작부터 쓰기 가능(또는 실패 확정)까지. 내려받기 종료 코드 124는 제한 시간(300초)에 끝난 것, "
          "137은 300초에 보낸 SIGTERM에도 끝나지 않아 30초 뒤 강제 종료(SIGKILL)한 것이다.", "",
          "## 근거(경우별 WAL-G·PostgreSQL 출력에서 원인 줄)", ""]
    for c in cases:
        L.append(f"- {c['case']}")
        for e in c["evidence"] or ["(해당 줄 없음. case 파일의 output_tail, pg_log_tail 참고)"]:
            L.append(f"  - `{e.strip()[:240]}`")
    L += ["", "## 부하(로드밸런서로 넣은 주문)", ""] + (["- 이번 실행은 부하를 넣지 않았다."] if not load else [])
    for n, s in load.items():
        L.append(f"- 구간 {n}: 보냄 {s['sent']}, 성공 {s['ok']}, 실패 {s['failed']}")
    L += ["", "파일: `case-*.json`(경우별 결과), `case-*.log`(Ansible 기록, 레포에는 올리지 않음), `snap-*.json`, `backup-*.json`, "
          "`backups-*.json`(저장소의 백업 목록), `rotate.out`·`rotate.json`(교체 스크립트 출력), `events.jsonl`."]
    (out / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"경우 {len(cases)}개 정리, 가설과 다른 경우: "
          + (", ".join(c["case"] for c in cases if not c["hypothesis_held"]) or "없음"))


if __name__ == "__main__":
    main()
