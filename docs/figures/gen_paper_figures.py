#!/usr/bin/env python3
"""논문(docs/paper.md, public_doc의 보고서)에 넣는 그림을 만든다.

단계 문서용 그림(gen_figures.py)은 화면 폭에 맞춰 넓게 그렸다. 종이 폭에 넣으면 글자가 4~5pt가 된다.
그래서 같은 내용을 종이 폭에 맞춰 다시 그린다: 두 단 폭은 캔버스 820, 한 단 폭은 400, 글자는 13 이상.
값과 설정을 읽는 함수는 gen_figures.py의 것을 그대로 쓴다. 그림 번호는 paper.md에 나온 순서다.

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


def numbering():
    """paper.md에서 그림이 처음 나오는 순서대로 번호를 매긴다."""
    text = (HERE.parent / "paper.md").read_text(encoding="utf-8")
    order = []
    for stem in re.findall(r"!\[[^\]]*\]\(figures/paper/([^)]+)\.png\)", text):
        if stem not in order:
            order.append(stem)
    return {stem: i + 1 for i, stem in enumerate(order)}


def main():
    only = sys.argv[sys.argv.index("--only") + 1:] if "--only" in sys.argv else None
    gf.PAPER, gf.TEXT_SCALE, gf.UNIT_PAD = True, 1.0, 0
    gf.OUT = HERE / "paper"
    gf.PAPER_NUM = numbering()
    figs = {"concept-virtualization": gf.fig29_virtualization, "concept-iac": gf.fig30_iac,
            "concept-wal-pitr": gf.fig31_wal_pitr, "concept-rpo-rto": gf.fig32_rpo_rto,
            "concept-object-storage": gf.fig33_object_storage, "concept-observability": gf.fig34_observability,
            "concept-rolling-patch": gf.fig35_rolling_patch}
    for part in PARTS:
        figs.update(importlib.import_module(f"paper_parts.{part}").FIGS)
    print("논문용 그림 생성:")
    for stem, fn in figs.items():
        if only is None or stem in only:
            fn()


if __name__ == "__main__":
    main()
