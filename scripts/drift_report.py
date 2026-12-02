#!/usr/bin/env python3
"""Ansible 점검 모드의 JSON 출력을 호스트별 드리프트 목록으로 줄인다.

    drift_report.py <ansible json 출력> <실행 ID> <ansible 종료 코드> <출력 디렉터리>
"""

import json
import sys
from pathlib import Path


def short_diff(result):
    """diff를 사람이 읽을 몇 줄로 줄인다. 비밀값이 들어 있을 수 있는 작업(no_log)은 Ansible이 이미 가렸다."""
    diffs = result.get("diff") or []
    if isinstance(diffs, dict):
        diffs = [diffs]
    lines = []
    for d in diffs:
        if not isinstance(d, dict):
            continue
        if "prepared" in d:
            lines += str(d["prepared"]).splitlines()[:12]
            continue
        before, after = str(d.get("before", "")).splitlines(), str(d.get("after", "")).splitlines()
        removed = [f"- {x}" for x in before if x not in after]
        added = [f"+ {x}" for x in after if x not in before]
        lines += (removed + added)[:12]
    return lines


def main():
    raw, run_id, rc, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), Path(sys.argv[4])
    text = Path(raw).read_text(encoding="utf-8")
    data = json.loads(text[text.index("{"):])
    hosts = {}
    for play in data.get("plays", []):
        for task in play.get("tasks", []):
            name = task["task"]["name"]
            for host, result in task.get("hosts", {}).items():
                entry = hosts.setdefault(host, {"changed": [], "failed": []})
                if result.get("failed") or result.get("unreachable"):
                    entry["failed"].append({"task": name, "msg": str(result.get("msg", ""))[:300]})
                elif result.get("changed"):
                    entry["changed"].append({"task": name, "diff": short_diff(result)})
    drift = any(h["changed"] or h["failed"] for h in hosts.values()) or rc != 0
    summary = {"run_id": run_id, "ansible_exit_code": rc, "drift": drift, "hosts": hosts}
    (out / f"{run_id}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [f"# 드리프트 점검: {run_id}", "", f"- 판정: **{'어긋남 있음' if drift else '어긋남 없음'}**", ""]
    lines += ["| 호스트 | 어긋난 작업 | 실패한 작업 |", "|---|---|---|"]
    for host in sorted(hosts):
        lines.append(f"| {host} | {len(hosts[host]['changed'])} | {len(hosts[host]['failed'])} |")
    for host in sorted(hosts):
        for item in hosts[host]["changed"]:
            lines += ["", f"## {host}: {item['task']}", "", "```diff", *item["diff"], "```"]
        for item in hosts[host]["failed"]:
            lines += ["", f"## {host}: (실패) {item['task']}", "", item["msg"]]
    lines.append("")
    (out / f"{run_id}.md").write_text("\n".join(lines), encoding="utf-8")
    (out / "latest.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:4 + 2 + len(hosts)]))
    for host in sorted(hosts):
        for item in hosts[host]["changed"]:
            print(f"  어긋남  {host}: {item['task']}")
        for item in hosts[host]["failed"]:
            print(f"  실패    {host}: {item['task']}")


if __name__ == "__main__":
    main()
