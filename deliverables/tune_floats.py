#!/usr/bin/env python3
"""보고서에서 그림 때문에 쪽 아래가 비는 곳을 찾아, 그 그림을 본문 뒤로 미루는 값(floats.json)을 맞춘다.

    python3 deliverables/tune_floats.py      # wordcraft-cli, pdftotext가 필요하다

Word에는 논문 조판기의 플로트(그림을 쪽 위로 띄우기)가 없다. 그림이 남은 자리에 들어가지 않으면 다음 쪽으로 넘어가고
앞 쪽 아래가 빈다. 그래서 그런 그림을 본문 한 덩이씩 뒤로 미뤄 가며 다시 만들어 보고, 빈자리가 가장 작은 값을 남긴다.
쪽 나눔은 이 서버의 글꼴로 계산한 것이다. 다른 글꼴로 열면 달라질 수 있다.
쪽을 재려고 임시 디렉터리에 PDF를 만들었다가 지운다. PDF는 제출물이 아니다(12/3 사용자 결정).
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FLOATS = HERE / "floats.json"
PDF_FONTS = "Noto Serif CJK KR,Noto Serif CJK KR"   # 이 서버에 있는 명조 글꼴. 쪽을 잴 때 이 글꼴을 쓴다
LIMIT = 0.80        # 쪽의 이 비율보다 위에서 내용이 끝나면 빈 것으로 본다
MAX_DELAY = 8


def layout(tmp):
    """보고서를 만들어 쪽마다 (내용이 끝나는 높이 비율, 그 쪽의 그림 번호들)을 돌려준다."""
    docx, pdf = Path(tmp) / "r.docx", Path(tmp) / "r.pdf"
    # PDF와 같은 글꼴로 쪽을 나눠 본다
    env = {**os.environ, "TI_DOC_FONTS": PDF_FONTS}
    subprocess.run([sys.executable, str(HERE / "gen_docx.py"), str(docx)], check=True, capture_output=True, env=env)
    subprocess.run(["wordcraft-cli", "convert", str(docx), str(pdf)], check=True, capture_output=True)
    xml = subprocess.run(["pdftotext", "-bbox-layout", str(pdf), "-"], check=True, capture_output=True, text=True).stdout
    pages = []
    for page in re.findall(r"<page [^>]*height=\"([\d.]+)\"[^>]*>(.*?)</page>", xml, re.S):
        height, body = float(page[0]), page[1]
        lines = [(float(m.group(1)), re.sub(r"<[^>]+>", "", m.group(2)).split())
                 for m in re.finditer(r"<line [^>]*yMax=\"([\d.]+)\"[^>]*>(.*?)</line>", body, re.S)]
        text = [(y, w) for y, w in lines if y < height * 0.93]       # 쪽 번호 줄은 뺀다
        bottom = max((y for y, _ in text), default=0) / (height * 0.93)
        figs = [int(w[1].rstrip(".")) for _, w in sorted(text) if len(w) > 1 and w[0] == "그림" and re.fullmatch(r"\d+\.", w[1])]
        pages.append((bottom, figs))
    return pages


def before(pages, n):
    """그림 n이 쪽의 첫 그림이면 그 앞 쪽이 얼마나 찼는지, 아니면 1."""
    for k, (_, figs) in enumerate(pages):
        if n in figs:
            return pages[k - 1][0] if k and figs[0] == n else 1.0
    return 1.0


def main():
    order = re.findall(r"!\[그림 \d+\]\(\.\./deliverables/figures/([^)]+)\.png\)", (HERE.parent / "docs" / "paper.md").read_text(encoding="utf-8"))
    floats = {}

    def save():
        FLOATS.write_text(json.dumps(floats, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    save()
    with tempfile.TemporaryDirectory() as tmp:
        # 앞에서부터 그림마다 한 번씩: 앞 쪽이 비면 0~MAX_DELAY덩이를 미뤄 보고 가장 덜 비는 값을 남긴다
        for n, stem in enumerate(order, 1):
            if before(layout(tmp), n) >= LIMIT:
                continue
            best = (0.0, 0)
            for delay in range(MAX_DELAY + 1):
                floats[stem] = delay
                save()
                fill = before(layout(tmp), n)
                if fill > best[0]:
                    best = (fill, delay)
                if fill >= LIMIT:
                    break
            floats[stem] = best[1]
            if not best[1]:
                del floats[stem]
            save()
            print(f"  그림 {n} ({stem}): {best[1]}덩이 뒤로, 앞 쪽 {best[0]:.2f}", flush=True)
        pages = layout(tmp)
    left = [(round(pages[k][0], 2), pages[k + 1][1][0]) for k in range(len(pages) - 1) if pages[k][0] < LIMIT and pages[k + 1][1]]
    print("남은 빈자리(앞 쪽이 찬 비율, 그림 번호):", left or "없음")


if __name__ == "__main__":
    main()
