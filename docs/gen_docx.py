#!/usr/bin/env python3
"""docs/paper.md를 Word 문서(docs/paper.docx)로 만든다.

    python3 docs/gen_docx.py            # python-docx가 필요하다

paper.md가 원본이다. Word 파일은 직접 고치지 않고 이 스크립트로 다시 만든다.
다루는 문법은 paper.md가 쓰는 것뿐이다: 제목(#), 문단, 굵게(**), 코드(`), 링크, 목록, 표, 그림, 코드 블록.
표의 열 너비는 칸에 든 글의 길이에 맞춰 나눈다(같은 너비로 두면 짧은 열이 낭비된다).
"""
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = Path(__file__).resolve().parent
SRC = HERE / "paper.md"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "paper.docx"
FONT = "맑은 고딕"
MONO = "Consolas"
BODY_W = 17.0  # 본문 너비(cm): A4 21cm에서 좌우 여백 2cm씩
GRAY = RGBColor(0x55, 0x5B, 0x66)


def set_font(run, name=FONT, size=None, bold=None, italic=None, color=None):
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    fonts.set(qn("w:eastAsia"), FONT)
    if size:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = color


INLINE = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))")


def add_inline(par, text, size=10.5, bold=False, color=None):
    """굵게, 코드, 링크를 풀어 문단에 넣는다. 링크는 글자만 남긴다(주소는 괄호로 붙이지 않는다)."""
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            add_inline_plain(par, part[2:-2], size, True, color)
        elif part.startswith("`") and part.endswith("`"):
            set_font(par.add_run(part[1:-1]), MONO, size - 1, bold, color=color)
        elif part.startswith("["):
            m = re.match(r"\[([^\]]+)\]\(([^)]+)\)", part)
            label, url = m.group(1), m.group(2)
            add_inline_plain(par, label, size, bold, color)
            if url.startswith("http"):
                set_font(par.add_run(f" ({url})"), FONT, size - 1.5, False, color=GRAY)
        else:
            add_inline_plain(par, part, size, bold, color)


def add_inline_plain(par, text, size, bold, color):
    # 굵게 안에 코드가 든 경우(**`make up`**)도 푼다
    for piece in re.split(r"(`[^`]+`)", text):
        if not piece:
            continue
        if piece.startswith("`"):
            set_font(par.add_run(piece[1:-1]), MONO, size - 1, bold, color=color)
        else:
            set_font(par.add_run(piece), FONT, size, bold, color=color)


def plain_len(text):
    """칸의 글 길이를 대략 잰다. 한글은 1, 그 밖은 0.55."""
    t = re.sub(r"\*\*|`", "", re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text))
    return sum(1 if ord(ch) > 0x2E7F else 0.55 for ch in t)


def shade(cell, fill):
    tcpr = cell._element.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcpr.append(shd)


def add_table(doc, rows):
    ncol = len(rows[0])
    # 열 너비: 칸마다 가장 긴 글의 길이(4~38로 제한)에 비례
    weights = [min(38, max(4, max(plain_len(r[i]) for r in rows if i < len(r)))) for i in range(ncol)]
    total = sum(weights)
    widths = [BODY_W * w / total for w in weights]
    table = doc.add_table(rows=len(rows), cols=ncol)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    for ri, row in enumerate(rows):
        for ci in range(ncol):
            cell = table.cell(ri, ci)
            cell.width = Cm(widths[ci])
            par = cell.paragraphs[0]
            par.paragraph_format.space_after = Pt(1)
            par.paragraph_format.space_before = Pt(1)
            par.paragraph_format.line_spacing = 1.15
            add_inline(par, row[ci] if ci < len(row) else "", size=9, bold=(ri == 0))
            if ri == 0:
                shade(cell, "E9ECEF")
    # 머리 줄을 쪽마다 되풀이한다
    trpr = table.rows[0]._tr.get_or_add_trPr()
    hdr = OxmlElement("w:tblHeader")
    hdr.set(qn("w:val"), "true")
    trpr.append(hdr)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def split_row(line):
    cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
    return [c.replace("\\|", "|") for c in cells]


def main():
    lines = SRC.read_text(encoding="utf-8").split("\n")
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2)
    sec.top_margin = sec.bottom_margin = Cm(2.2)
    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(10.5)
    normal.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), FONT)

    def para(text, size=10.5, bold=False, align=None, color=None, after=6, before=0, indent=None, italic=False):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(after)
        p.paragraph_format.space_before = Pt(before)
        p.paragraph_format.line_spacing = 1.35
        if align:
            p.alignment = align
        if indent is not None:
            p.paragraph_format.left_indent = Cm(indent)
            p.paragraph_format.first_line_indent = Cm(-0.5)
        add_inline(p, text, size, bold, color)
        if italic:
            for r in p.runs:
                r.italic = True
        return p

    i, n = 0, len(lines)
    buf = []

    def flush():
        if buf:
            para(" ".join(buf))
            buf.clear()

    while i < n:
        line = lines[i]
        if line.startswith("```"):
            flush()
            i += 1
            code = []
            while i < n and not lines[i].startswith("```"):
                code.append(lines[i])
                i += 1
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.5)
            p.paragraph_format.space_after = Pt(6)
            set_font(p.add_run("\n".join(code)), MONO, 9)
        elif line.startswith("|") and i + 1 < n and re.match(r"^\|[\s:|-]+\|$", lines[i + 1].strip()):
            flush()
            rows = [split_row(line)]
            i += 2
            while i < n and lines[i].startswith("|"):
                rows.append(split_row(lines[i]))
                i += 1
            add_table(doc, rows)
            continue
        elif m := re.match(r"^(#{1,4}) (.+)$", line):
            flush()
            level, text = len(m.group(1)), m.group(2)
            if level == 1:
                para(text, size=20, bold=True, after=6)
            else:
                size = {2: 15, 3: 12.5, 4: 11}[level]
                p = para(text, size=size, bold=True, before=14 if level == 2 else 8, after=5)
                p.paragraph_format.keep_with_next = True
        elif m := re.match(r"^!\[([^\]]*)\]\(([^)]+)\)", line):
            flush()
            img = HERE / m.group(2)
            if not img.exists():
                raise SystemExit(f"그림이 없다: {img}")
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = True
            p.add_run().add_picture(str(img), width=Cm(BODY_W))
        elif re.match(r"^\*그림 \d+\..*\*$", line.strip()):
            flush()
            para(line.strip()[1:-1], size=9.5, align=WD_ALIGN_PARAGRAPH.CENTER, color=GRAY, after=10)
        elif m := re.match(r"^(\s*)(-|\d+\.) (.+)$", line):
            flush()
            depth = len(m.group(1)) // 2
            mark = "•" if m.group(2) == "-" else m.group(2)
            para(f"{mark} {m.group(3)}", after=3, indent=0.6 + depth * 0.6)
        elif line.strip() == "---":
            flush()
        elif not line.strip():
            flush()
        else:
            buf.append(line.strip())
        i += 1
    flush()
    doc.core_properties.title = "단일 호스트 KVM 가상화 환경의 운영 사이클 자동화"
    doc.save(str(OUT))
    print(f"생성: {OUT}")


if __name__ == "__main__":
    main()
