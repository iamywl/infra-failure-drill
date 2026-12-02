#!/usr/bin/env python3
"""복구 검증 결과(JSON)를 판정하고 사람이 읽는 리포트(Markdown)로 바꾼다.

    render_report.py result.json 총소요초            # Markdown을 표준 출력으로
    render_report.py --summary result.json 총소요초  # 터미널용 요약
    render_report.py --check result.json 총소요초    # 통과면 0, 실패면 1로 종료
"""

import json
import sys
from datetime import datetime


def load(path, total):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    data["timings_seconds"]["pipeline_total"] = round(float(total), 1)
    # 판정 기준은 한 곳에만 둔다: 모든 항목의 기대값과 실제값이 같아야 통과다.
    for check in data["checks"]:
        check["pass"] = str(check["expected"]) == str(check["actual"])
    data["passed"] = bool(data["checks"]) and all(check["pass"] for check in data["checks"])
    # 주문이 한 건도 없으면 건수, 내용, 행 무결성 비교는 빈 것끼리의 비교라 무엇을 복원해도 통과한다.
    # 빈 DB가 빈 채로 복원되는 것은 옳으므로 실패로 치지는 않고, 그 통과가 증명하는 것이 적다는 점을 밝힌다.
    data["comparison_trivial"] = int(data["reference"]["count"]) == 0
    return data


def short(value, width=20):
    text = str(value)
    return text if len(text) <= width else text[: width - 1] + "…"


def summary(data):
    timings = data["timings_seconds"]
    print(f"  판정: {'통과' if data['passed'] else '실패'}")
    for check in data["checks"]:
        print(f"  {'통과' if check['pass'] else '실패'}  {check['name']}")
    if data["comparison_trivial"]:
        print("  주의: 기준 주문이 0건이다. 건수, 내용, 행 무결성 항목은 비교할 데이터 없이 통과했다")
    print(f"  복원 시작부터 쓰기 가능까지: {timings['restore_start_to_writable']}초")
    print(f"  파이프라인 전체: {timings['pipeline_total']}초")


def markdown(data):
    timings = data["timings_seconds"]
    started = datetime.strptime(data["run_id"], "%Y%m%d-%H%M%S")
    ref = data["reference"]
    out = [
        f"# 복구 검증 리포트 {data['run_id']}",
        "",
        f"- 판정: **{'통과' if data['passed'] else '실패'}**",
        f"- 실행 시각: {started:%Y-%m-%d %H:%M:%S} (호스트 시각)",
        *([f"- **검증기 시험 실행**: 복원본을 일부러 훼손했다(`{data['injected_fault']}`). 이 실행은 실패해야 정상이다."]
          if data.get("injected_fault") else []),
        *(["- **주의**: 기준 주문이 0건이다. 건수, 내용, 행 무결성 항목은 비교할 데이터 없이 통과했다. "
           "이 실행이 확인한 것은 표식 복원, 물리 구조, 운영 백업 보호뿐이다."]
          if data["comparison_trivial"] else []),
        f"- 원본: `{data['source_host']}`",
        f"- 복원 위치: `{data['restore_host']}`",
        f"- 사용한 백업: `{data['backup_used']}` (완료 {data['backup_finished_at']}, "
        f"저장소의 백업 {data['backups_available']}개 중 최신)",
        "",
        "## 검증 항목",
        "",
        "| 결과 | 항목 | 확인한 것 | 기대값 | 실제값 |",
        "|---|---|---|---|---|",
    ]
    for check in data["checks"]:
        out.append(
            f"| {'통과' if check['pass'] else '**실패**'} | {check['name']} | {check['detail']} "
            f"| `{short(check['expected'])}` | `{short(check['actual'])}` |"
        )
    out += ["", "## 소요 시간", "", "| 구간 | 초 |", "|---|---|"]
    rows = [
        ("격리 VM 정의와 시작 명령", "vm_create"),
        ("VM 부팅 후 접속 가능해지기까지(이 사이에 운영 DB 기준점 기록)", "vm_boot_until_ssh"),
        ("표식이 담긴 WAL이 저장소에 올라가기까지", "wal_archive_wait"),
        ("백업 내려받기", "backup_fetch"),
        ("WAL 재생 후 쓰기 가능해지기까지", "wal_replay_until_writable"),
        ("검증 쿼리와 구조 검사", "verification"),
        ("**복원 시작부터 쓰기 가능까지**", "restore_start_to_writable"),
        ("**파이프라인 전체(VM 생성부터 검증 끝까지)**", "pipeline_total"),
    ]
    for label, key in rows:
        out.append(f"| {label} | {timings[key]} |")
    out += [
        "",
        "## 기준값",
        "",
        f"- 표식: `{ref['canary_token']}` (검증 시작 때 운영 DB의 `backup_canary`에 삽입)",
        f"- 비교 범위: 주문 id {ref['max_id']} 이하, {ref['count']}건",
        f"- 내용 요약값: `{ref['digest']}`",
        f"- 표식이 담긴 WAL 세그먼트: `{ref['wal_segment']}`",
        f"- 복원본의 전체 주문 수: {data['restored']['total_rows']}건, 타임라인 {data['restored']['timeline']}",
        "",
        "## 이 리포트가 말해 주는 것과 아닌 것",
        "",
        "- 이 실행 시점의 최신 백업과 WAL로 DB를 되살릴 수 있었는지, 표식을 넣은 순간까지의 데이터가 운영 DB와 같았는지를 보여 준다.",
        "- 복원은 운영 대역과 인터넷에 닿지 않는 격리 네트워크에서 했고, 저장소에는 읽기 전용 계정으로 접근했다.",
        "- 소요 시간은 이 실행의 데이터 크기에서 잰 값이다. 데이터가 커지면 늘어난다.",
        "- 운영 서버 자체를 복구하는 시간(RTO)은 이 리포트가 아니라 장애 주입 실험에서 잰다.",
        "",
    ]
    return "\n".join(out)


def main():
    args = sys.argv[1:]
    mode = "markdown"
    if args and args[0] in ("--summary", "--check"):
        mode = args[0][2:]
        args = args[1:]
    if len(args) != 2:
        sys.exit(__doc__)
    data = load(args[0], args[1])
    if mode == "summary":
        summary(data)
    elif mode == "check":
        sys.exit(0 if data["passed"] else 1)
    else:
        print(markdown(data))


if __name__ == "__main__":
    main()
