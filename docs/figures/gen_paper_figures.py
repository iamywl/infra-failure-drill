#!/usr/bin/env python3
"""문서에 넣는 그림을 만든다. 공개 문서용과 내부 문서용을 따로 만든다.

    공개 문서용  deliverables/figures/      보고서(docs/paper.md), README, USAGE, 프로젝트 이야기(docs/story/)가 쓴다
    내부 문서용  docs/figures/internal/   단계 문서(docs/stages/), 트러블슈팅 기록(docs/troubleshooting/), 그림 목록(docs/figures/README.md)이 쓴다

두 쪽은 지금 같은 함수로 그리지만 파일은 따로다. 한쪽만 다르게 그리려면 그 함수가 gf.OUT을 보고 갈라지면 된다.

그림은 paper_parts/part_*.py의 함수가 그린다(뒤 파일이 앞 파일의 같은 이름을 덮는다). 양식은 paper_parts/style.py에 있다.
두 단 폭은 캔버스 820, 한 단 폭은 400, 글자는 13이다. 값과 설정을 읽는 함수는 gen_figures.py의 것을 쓴다.
어느 그림이 어느 쪽에 들어가는지는 문서의 링크가 정한다. 새 그림은 문서에 링크를 먼저 넣어야 그려진다.

    python3 docs/figures/gen_paper_figures.py            # 전부
    python3 docs/figures/gen_paper_figures.py --only restore-pipeline chaos-timeline
"""
import importlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_figures as gf  # noqa: E402

PARTS = sorted(p.stem for p in (HERE / "paper_parts").glob("part_*.py"))


PUBLIC = HERE.parents[1] / "deliverables" / "figures"   # 공개 문서용: 보고서(docs/paper.md), README, USAGE
INTERNAL = HERE / "internal"                          # 내부 문서용: 단계 문서와 그림 목록


def linked(paths, pattern):
    """문서들이 가리키는 그림 이름을 처음 나오는 순서대로 모은다."""
    order = []
    for path in paths:
        for stem in re.findall(pattern, path.read_text(encoding="utf-8")):
            if stem not in order:
                order.append(stem)
    return order


def main():
    only = sys.argv[sys.argv.index("--only") + 1:] if "--only" in sys.argv else None
    root, docs = HERE.parents[1], HERE.parent
    # 어느 그림이 어느 쪽에 들어가는지는 문서의 링크가 정한다.
    public = linked([docs / "paper.md", root / "README.md", root / "USAGE.md"] + sorted((docs / "story").glob("*.md")), r"deliverables/figures/([a-z0-9-]+)\.png")
    internal = linked(sorted((docs / "stages").glob("[0-9]*.md")) + sorted((docs / "troubleshooting").glob("[0-9]*.md"))
                      + [HERE / "README.md"],
                      r"internal/([a-z0-9-]+)\.(?:png|svg)")
    gf.PAPER, gf.TEXT_SCALE, gf.UNIT_PAD = True, 1.0, 0
    # 그림 안에서 다른 그림을 가리키는 번호는 보고서에 나오는 순서다.
    gf.PAPER_NUM = {stem: i + 1 for i, stem in enumerate(
        linked([docs / "paper.md"], r"deliverables/figures/([a-z0-9-]+)\.png"))}
    figs = {}
    for part in PARTS:
        figs.update(importlib.import_module(f"paper_parts.{part}").FIGS)
    for stem in public + internal:
        if stem not in figs:
            sys.exit(f"문서가 가리키는 그림 {stem}을 그리는 함수가 없다")
    for title, out, wanted in (("공개 문서용", PUBLIC, public), ("내부 문서용", INTERNAL, internal)):
        out.mkdir(parents=True, exist_ok=True)
        gf.OUT = out
        print(f"{title} 그림 생성({out.relative_to(root)}):")
        for stem, fn in figs.items():
            if stem in wanted and (only is None or stem in only):
                fn()
    unused = [stem for stem in figs if stem not in public and stem not in internal]
    if unused:
        print("어느 문서도 가리키지 않아 그리지 않은 그림:", ", ".join(unused))


if __name__ == "__main__":
    main()
