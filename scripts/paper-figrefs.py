#!/usr/bin/env python3
"""보고서(docs/paper.md)의 그림 참조를 이름 자리표시와 번호 사이에서 바꾼다.

    python3 scripts/paper-figrefs.py unresolve   # "그림 12" → "{{fig:이름}}" (고치기 전에)
    python3 scripts/paper-figrefs.py resolve     # "{{fig:이름}}" → 이미지가 처음 나오는 순서의 "그림 N"
    python3 scripts/paper-figrefs.py check       # 풀리지 않은 참조가 있으면 종료 코드 1

여러 사람(에이전트)이 그림을 끼워 넣거나 빼는 동안 번호가 밀리지 않게, 고치는 동안은 이름으로 가리키고
다 고친 뒤 한 번에 번호를 매긴다. docs/review/README.md의 절차와 .claude/workflows/persona-review-loop.js가 쓴다.
"""
import re
import sys
from pathlib import Path

PAPER = Path(__file__).resolve().parents[1] / "docs" / "paper.md"
IMG = r"!\[[^\]]*\]\(\.\./deliverables/figures/([a-z0-9-]+)\.png\)"


def unresolve(s):
    nums = {int(n): stem for n, stem in re.findall(r"!\[그림 (\d+)\]\(\.\./deliverables/figures/([a-z0-9-]+)\.png\)", s)}
    s = re.sub(IMG, lambda m: f"![{{{{fig:{m.group(1)}}}}}](../deliverables/figures/{m.group(1)}.png)", s)
    return re.sub(r"그림 (\d+)(?![\d-])", lambda m: "{{fig:%s}}" % nums[int(m.group(1))] if int(m.group(1)) in nums else m.group(0), s)


def resolve(s):
    order = []
    for stem in re.findall(IMG, s):
        if stem not in order:
            order.append(stem)
    num = {st: i + 1 for i, st in enumerate(order)}
    s = re.sub(IMG, lambda m: f"![그림 {num[m.group(1)]}](../deliverables/figures/{m.group(1)}.png)", s)
    s = re.sub(r"\{\{fig:([a-z0-9-]+)\}\}", lambda m: f"그림 {num[m.group(1)]}" if m.group(1) in num else m.group(0), s)
    return s, len(order)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "check"
    s = PAPER.read_text(encoding="utf-8")
    if mode == "unresolve":
        s = unresolve(s)
        PAPER.write_text(s, encoding="utf-8")
        print(f"자리표시 {s.count('{{fig:')}개")
    elif mode == "resolve":
        s, n = resolve(s)
        PAPER.write_text(s, encoding="utf-8")
        left = sorted(set(re.findall(r"\{\{fig:([a-z0-9-]+)\}\}", s)))
        print(f"그림 {n}개" + (f", 풀리지 않은 참조: {left}" if left else ""))
        sys.exit(1 if left else 0)
    else:
        left = sorted(set(re.findall(r"\{\{fig:([a-z0-9-]+)\}\}", s)))
        print("풀리지 않은 참조:", left if left else "없음")
        sys.exit(1 if left else 0)


if __name__ == "__main__":
    main()
