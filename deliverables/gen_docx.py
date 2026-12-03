#!/usr/bin/env python3
"""docs/paper.md를 제출용 Word 보고서(deliverables/infra-failure-drill-report.docx)로 만든다.

    python3 deliverables/gen_docx.py      # python-docx와 Pillow가 필요하다

docs/paper.md가 원본이다. Word 파일은 직접 고치지 않고 이 스크립트로 다시 만든다.

조판은 USENIX의 논문 규격을 A4에 옮긴 것이다: 두 단, 본문 10pt, 글 상자 너비 7인치(17.8cm), 단 사이 0.33인치.
제목과 저자 줄은 두 단에 걸치고, 초록부터 두 단이다. 표의 캡션은 표 위에, 그림의 캡션은 그림 아래에 둔다.
표는 가로줄만 긋는다(위, 머리 줄 아래, 아래). 한 단에 들어가지 않는 표와 그림은 두 단에 걸쳐 넣는다.
그림은 deliverables/figures/의 것(docs/figures/gen_paper_figures.py가 만든다)을 쓴다. 폭 800px는 한 단, 1640px는 두 단 그림이다.

다루는 문법은 paper.md가 쓰는 것뿐이다: 제목(#), 문단, 굵게(**), 코드(`), 링크, 목록, 표, 그림, 코드 블록,
표 캡션(*표 N. …*), 그림 캡션(*그림 N. …*). "## 목차"는 넣지 않는다.
"""
import datetime
import json
import os
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

HERE = Path(__file__).resolve().parent
DOCS = HERE.parent / "docs"
SRC = Path(os.environ.get("TI_PAPER_SRC", DOCS / "paper.md"))
FIGS = HERE / "figures"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "infra-failure-drill-report.docx"
# 쪽 나눔을 잴 때(tune_floats.py)는 이 서버에 있는 글꼴로 바꿔 쓴다(TI_DOC_FONTS="한글 글꼴,영문 글꼴")
SERIF, LATIN = os.environ.get("TI_DOC_FONTS", "바탕,Times New Roman").split(",")
MONO = "Consolas"
PAGE_W, PAGE_H = 21.0, 29.7
SIDE, TOP = 1.6, 2.4
GUTTER = 0.84                       # 0.33인치
FULL_W = PAGE_W - 2 * SIDE          # 17.8cm = 7인치
COL_W = (FULL_W - GUTTER) / 2
BODY, LEAD = 10, 13.5               # 본문 글자와 줄 간격(pt). 한글은 10/12가 빽빽해 줄 간격만 조금 넓혔다
SMALL = 8.5                         # 표, 캡션, 코드
# 두 단에 걸치는 그림을 본문 몇 덩이(문단, 목록 항목, 표) 뒤로 미룰지. 그림이 쪽에 들어가지 않아 다음 쪽으로 넘어가면
# 앞 쪽 아래가 비므로, 그 그림을 뒤로 미뤄 빈자리를 본문으로 채운다. 값은 deliverables/tune_floats.py가 맞춘다.
FLOATS = HERE / "floats.json"
BLACK = RGBColor(0, 0, 0)
LINK = RGBColor(0x1A, 0x55, 0xA8)


def set_font(run, name=LATIN, size=None, bold=None, italic=None, color=None):
    run.font.name = name
    fonts = run._element.get_or_add_rPr().get_or_add_rFonts()
    fonts.set(qn("w:eastAsia"), SERIF if name == LATIN else name)
    if size:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = color


INLINE = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))")


def add_inline(par, text, size=BODY, bold=False):
    """굵게, 코드, 링크를 풀어 문단에 넣는다. 문서 안 링크는 글자만 남긴다."""
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            add_plain(par, part[2:-2], size, True)
        elif part.startswith("`") and part.endswith("`"):
            set_font(par.add_run(breakable(part[1:-1])), MONO, size - 1, bold)
        elif part.startswith("["):
            m = re.match(r"\[([^\]]+)\]\(([^)]+)\)", part)
            label, url = m.group(1), m.group(2)
            if url.startswith("http"):
                add_link(par, label, url, size)
            else:
                add_plain(par, label, size, bold)
        else:
            add_plain(par, part, size, bold)


def add_link(par, label, url, size):
    rid = par.part.relate_to(url, RT.HYPERLINK, is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), rid)
    run = par.add_run(label)
    set_font(run, LATIN, size, False, color=LINK)
    link.append(run._element)
    par._element.append(link)


def add_plain(par, text, size, bold):
    # 굵게 안에 코드가 든 경우(**`make up`**)도 푼다
    for piece in re.split(r"(`[^`]+`)", text):
        if not piece:
            continue
        if piece.startswith("`"):
            set_font(par.add_run(breakable(piece[1:-1])), MONO, size - 1, bold)
        else:
            set_font(par.add_run(piece), LATIN, size, bold)


def breakable(code):
    """긴 경로나 식이 줄 끝에서 끊길 수 있게 한다. 끊기지 않으면 양쪽 맞춤이 앞 낱말들을 크게 벌린다."""
    return re.sub(r"([/_=.\-])(?=\w)", "\\1\u200b", code) if len(code) > 14 else code


def strip_marks(text):
    return re.sub(r"\*\*|`", "", re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text))


def plain_len(text):
    """칸의 글 길이를 대략 잰다. 한글은 1, 그 밖은 0.55."""
    return sum(1 if ord(ch) > 0x2E7F else 0.55 for ch in strip_marks(text))


def longest_word(text):
    """줄이 바뀔 수 없는 가장 긴 토막의 길이(공백과 붙임표에서 줄이 바뀐다고 본다)."""
    words = []
    for k, piece in enumerate(re.split(r"`([^`]+)`", re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text))):
        # 코드 표기(실행 ID, 파일 이름)는 붙임표에서 나누지 않는다. 다만 긴 경로는 빗금에서 나뉜다고 본다
        words += re.split(r"[\s/]+", piece) if k % 2 else re.split(r"[\s\-]+", piece.replace("**", ""))
    return max((plain_len(w) for w in words), default=0)


EM_CM = SMALL * 0.0353  # 표 글자 한 자의 너비


def table_is_wide(rows):
    """한 단(8.5cm)에 넣기 어려운 표인가: 열이 넷 이상이거나, 줄마다 글이 많다."""
    ncol = len(rows[0])
    body = rows[1:] or rows
    per_row = sum(sum(plain_len(c) for c in r) for r in body) / len(body)
    need = sum(min(4.6, max(0.9, max(longest_word(r[i]) for r in rows if i < len(r)) * EM_CM * 1.08 + 0.3)) for i in range(ncol))
    return ncol >= 4 or per_row > 70 or need > COL_W


def rule(cell, edge, size):
    """칸의 한쪽에 가로줄을 긋는다. size는 1/8pt 단위."""
    tcpr = cell._element.get_or_add_tcPr()
    borders = tcpr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tcpr.append(borders)
    el = OxmlElement(f"w:{edge}")
    el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), str(size))
    el.set(qn("w:space"), "0")
    el.set(qn("w:color"), "000000")
    borders.append(el)


def add_table(doc, rows, width):
    ncol = len(rows[0])
    # 열 너비: 가장 긴 낱말이 끊기지 않을 최소 너비를 먼저 주고, 남는 폭을 글 길이에 비례해 나눈다
    col = [[r[i] for r in rows if i < len(r)] for i in range(ncol)]
    mins = [min(4.6, max(0.9, max(longest_word(c) for c in cells) * EM_CM * 1.08 + 0.3)) for cells in col]
    if sum(mins) > width:
        mins = [m * width / sum(mins) for m in mins]
    # 가장 긴 칸 하나가 폭을 다 가져가지 않게, 가장 긴 칸과 평균을 섞어 가중치로 쓴다
    weights = [min(60, max(plain_len(c) for c in cells)) * 0.5 + sum(plain_len(c) for c in cells) / len(cells) * 0.5 for cells in col]
    rest = width - sum(mins)
    widths = [m + rest * w / sum(weights) for m, w in zip(mins, weights)]
    table = doc.add_table(rows=len(rows), cols=ncol)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    # 칸 너비만 넣으면 열 격자는 고른 너비로 남아, 여는 프로그램마다 표 모양이 달라진다. 격자와 표 너비도 맞춘다
    for ci, column in enumerate(table.columns):
        column.width = Cm(widths[ci])
    tblpr = table._tbl.tblPr
    tblw = tblpr.find(qn("w:tblW"))
    if tblw is None:
        tblw = OxmlElement("w:tblW")
        tblpr.append(tblw)
    tblw.set(qn("w:type"), "dxa")
    tblw.set(qn("w:w"), str(int(width / 2.54 * 1440)))
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblpr.append(layout)
    margins = OxmlElement("w:tblCellMar")
    for edge in ("left", "right"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:w"), "60")
        el.set(qn("w:type"), "dxa")
        margins.append(el)
    tblpr.append(margins)
    last = len(rows) - 1
    for ri, row in enumerate(rows):
        for ci in range(ncol):
            cell = table.cell(ri, ci)
            cell.width = Cm(widths[ci])
            par = cell.paragraphs[0]
            par.paragraph_format.space_before = Pt(1.5)
            par.paragraph_format.space_after = Pt(1.5)
            par.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            par.paragraph_format.line_spacing = Pt(11)
            add_inline(par, row[ci] if ci < len(row) else "", size=SMALL, bold=(ri == 0))
            # 가로줄만: 위(굵게), 머리 줄 아래(가늘게), 아래(굵게)
            if ri == 0:
                rule(cell, "top", 8)
                rule(cell, "bottom", 4)
            if ri == last:
                rule(cell, "bottom", 8)
    # 줄이 쪽 경계에서 칸 중간에 잘리지 않게 한다
    for row in table.rows:
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    # 머리 줄을 쪽마다 되풀이한다
    hdr = OxmlElement("w:tblHeader")
    hdr.set(qn("w:val"), "true")
    table.rows[0]._tr.get_or_add_trPr().append(hdr)
    gap = doc.add_paragraph()
    gap.paragraph_format.space_after = Pt(0)
    gap.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    gap.paragraph_format.line_spacing = Pt(7)


def split_row(line):
    cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
    return [c.replace("\\|", "|") for c in cells]


def set_cols(section, num):
    sect = section._sectPr
    cols = sect.find(qn("w:cols"))
    if cols is None:
        cols = OxmlElement("w:cols")
        sect.append(cols)
    cols.set(qn("w:num"), str(num))
    cols.set(qn("w:space"), str(int(GUTTER / 2.54 * 1440)))


FIG_CAP = re.compile(r"^\*(그림 (\d+)\. .*)\*$")
TAB_CAP = re.compile(r"^\*(표 (\d+)\. .*)\*$")


def main():
    lines = SRC.read_text(encoding="utf-8").split("\n")
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(PAGE_W), Cm(PAGE_H)
    sec.left_margin = sec.right_margin = Cm(SIDE)
    sec.top_margin = sec.bottom_margin = Cm(TOP)
    set_cols(sec, 1)
    normal = doc.styles["Normal"]
    normal.font.name = LATIN
    normal.font.size = Pt(BODY)
    normal.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), SERIF)
    state = {"cols": 1, "fig": 0, "tab": 0}
    floats = json.loads(FLOATS.read_text(encoding="utf-8")) if FLOATS.exists() else {}
    held = []  # 미뤄 둔 그림: [남은 덩이 수, 파일, 캡션, 두 단 여부, 세로/가로 비]

    def place(img, text, wide, ratio):
        cols(1 if wide else 2)
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(3)
        # 쪽 높이를 넘지 않게 한다
        width = min(FULL_W if wide else COL_W, (PAGE_H - 2 * TOP - 2.0) / ratio)
        p.add_run().add_picture(str(img), width=Cm(width))
        short = plain_len(text) * 9 * 0.0353 < (FULL_W if wide else COL_W)
        para(text, size=9, after=8, align=WD_ALIGN_PARAGRAPH.CENTER if short else WD_ALIGN_PARAGRAPH.JUSTIFY)

    def tick(force=False):
        """본문 한 덩이가 들어갈 때마다 부른다. 차례가 된 그림을 넣는다(순서는 지킨다)."""
        for item in held:
            item[0] -= 1
        while held and (force or held[0][0] <= 0):
            place(*held.pop(0)[1:])
            if not force:
                break   # 한 덩이에 그림 하나씩만 넣는다

    def cols(num):
        """단 수를 바꾼다. 쪽은 넘기지 않는다(이어지는 구역)."""
        if state["cols"] != num:
            set_cols(doc.add_section(WD_SECTION.CONTINUOUS), num)
            state["cols"] = num

    def para(text, size=BODY, bold=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY, after=4, before=0, indent=None, lead=None):
        p = doc.add_paragraph()
        fmt = p.paragraph_format
        fmt.space_after, fmt.space_before = Pt(after), Pt(before)
        fmt.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        fmt.line_spacing = Pt(lead or LEAD * size / BODY)
        p.alignment = align
        if indent is not None:
            fmt.left_indent = Cm(indent)
            fmt.first_line_indent = Cm(-0.38)
        add_inline(p, text, size, bold)
        for r in p.runs:
            r.font.color.rgb = r.font.color.rgb or BLACK   # 제목 스타일의 파란색을 쓰지 않는다
        return p

    # 바닥글 가운데에 쪽 번호
    foot = sec.footer.paragraphs[0]
    foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
        run = foot.add_run()
        set_font(run, LATIN, 9)
        if kind:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
        run._element.append(el)

    i, n = 0, len(lines)
    buf = []
    front = {"on": True}       # 제목 아래, 첫 "## " 전까지: 두 단에 걸치는 제목부
    skip = {"on": False}       # "## 목차"는 넣지 않는다
    refs = {"on": False}       # "## 참고 문헌" 안의 번호 목록은 [n] 모양으로 작게 쓴다

    def nxt(k):
        """k번째 줄부터 첫 내용 줄의 번호."""
        while k < n and not lines[k].strip():
            k += 1
        return k

    def flush():
        if not buf:
            return
        text = " ".join(buf)
        buf.clear()
        if front["on"]:
            # 제목부: 부제와 날짜 줄. 가운데 정렬
            para(text, size=11, align=WD_ALIGN_PARAGRAPH.CENTER, after=3)
            return
        p = para(text)
        tick()
        k = nxt(i)
        # 표나 그림을 소개하는 문단, 통째로 굵은 소제목은 다음 것과 같은 쪽에 둔다
        if (k < n and (lines[k].startswith("|") or lines[k].startswith("![") or TAB_CAP.match(lines[k].strip()))) \
                or re.fullmatch(r"\*\*[^*]+\*\*", text):
            p.paragraph_format.keep_with_next = True

    def read_table(k):
        rows = [split_row(lines[k])]
        k += 2
        while k < n and lines[k].startswith("|"):
            rows.append(split_row(lines[k]))
            k += 1
        return rows, k

    def is_table(k):
        return k + 1 < n and lines[k].startswith("|") and re.match(r"^\|[\s:|-]+\|$", lines[k + 1].strip())

    while i < n:
        line = lines[i]
        s = line.strip()
        if m := re.match(r"^## (.+)$", line):
            flush()
            skip["on"] = m.group(1).strip() == "목차"
            refs["on"] = m.group(1).strip() == "참고 문헌"
            if front["on"]:
                front["on"] = False
        if skip["on"]:
            i += 1
            continue
        if line.startswith("```"):
            flush()
            i += 1
            code = []
            while i < n and not lines[i].startswith("```"):
                code.append(lines[i])
                i += 1
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.2)
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            p.paragraph_format.line_spacing = Pt(10.5)
            set_font(p.add_run("\n".join(code)), MONO, 7.5)
        elif TAB_CAP.match(s) or is_table(i):
            flush()
            caption = None
            if m := TAB_CAP.match(s):
                caption = m.group(1)
                state["tab"] += 1
                if int(m.group(2)) != state["tab"]:
                    raise SystemExit(f"{i + 1}행: 표 번호가 차례가 아니다(기대 {state['tab']}): {caption}")
                i = nxt(i + 1)
                if not is_table(i):
                    raise SystemExit(f"{i + 1}행: 표 캡션 뒤에 표가 없다")
            rows, i = read_table(i)
            wide = table_is_wide(rows)
            if not front["on"]:
                cols(1 if wide else 2)
            if caption:
                p = para(caption, size=9, align=WD_ALIGN_PARAGRAPH.CENTER, after=3, before=4)
                p.paragraph_format.keep_with_next = True
            add_table(doc, rows, FULL_W if wide else COL_W)
            tick()
            continue
        elif m := re.match(r"^(#{1,4}) (.+)$", line):
            flush()
            level, text = len(m.group(1)), m.group(2)
            # Word의 제목 스타일을 쓴다(탐색 창이 동작한다). 모양은 글자마다 직접 준다
            if level == 1:
                p = para(text, size=16, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, after=8, lead=21)
            else:
                cols(2)
                size = {2: 12, 3: 11, 4: 10}[level]
                center = level == 2 and text in ("초록",)
                p = para(text, size=size, bold=True, before={2: 10, 3: 7, 4: 5}[level], after=4,
                         align=WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT)
                p.style = doc.styles[f"Heading {level - 1}"]
                p.paragraph_format.space_before = Pt({2: 10, 3: 7, 4: 5}[level])
                p.paragraph_format.space_after = Pt(4)
                p.paragraph_format.keep_with_next = True
        elif m := re.match(r"^!\[([^\]]*)\]\(([^)]+)\)", line):
            flush()
            img = FIGS / Path(m.group(2)).name
            if not img.exists():
                raise SystemExit(f"{i + 1}행: 그림이 없다: {img}")
            k = nxt(i + 1)
            cap = FIG_CAP.match(lines[k].strip()) if k < n else None
            if not cap:
                raise SystemExit(f"{i + 1}행: 그림 뒤에 캡션(*그림 N. …*)이 없다")
            state["fig"] += 1
            if int(cap.group(2)) != state["fig"]:
                raise SystemExit(f"{k + 1}행: 그림 번호가 차례가 아니다(기대 {state['fig']}): {cap.group(1)}")
            with Image.open(img) as im:
                wide = im.width > 1000
                ratio = im.height / im.width
            delay = floats.get(img.stem, 0)
            if delay or held:
                # 앞의 그림이 아직 미뤄져 있으면 그 뒤에 줄을 선다(번호 순서를 지킨다)
                held.append([delay, img, cap.group(1), wide, ratio])
            else:
                place(img, cap.group(1), wide, ratio)
            i = k
        elif m := re.match(r"^(\s*)(-|\d+\.) (.+)$", line):
            flush()
            if front["on"]:
                para(m.group(3), size=9, align=WD_ALIGN_PARAGRAPH.CENTER, after=2)
            else:
                cols(2)
                depth = len(m.group(1)) // 2
                mark = "•" if m.group(2) == "-" else m.group(2)
                if refs["on"]:
                    body, _, url = m.group(3).rpartition(" [")
                    p = para("", size=9, after=2, align=WD_ALIGN_PARAGRAPH.LEFT)
                    add_plain(p, f"[{mark.rstrip('.')}] {body} ", 9, False)
                    add_link(p, url.split("](")[0], url.split("](")[1].rstrip(")"), 8)
                    p.paragraph_format.left_indent = Cm(0.6)
                    p.paragraph_format.first_line_indent = Cm(-0.6)
                else:
                    para(f"{mark} {m.group(3)}", after=2, indent=0.4 + depth * 0.4)
                tick()
        elif s == "---" or not s:
            flush()
        else:
            if not front["on"] and not buf:
                cols(2)
            buf.append(s)
        i += 1
    flush()
    tick(force=True)
    doc.core_properties.title = "단일 호스트 KVM 가상화 환경의 운영 사이클 자동화"
    doc.core_properties.author = "Infra Failure Drill"
    doc.core_properties.created = doc.core_properties.modified = datetime.datetime.now()
    doc.save(str(OUT))
    print(f"생성: {OUT} (그림 {state['fig']}개, 표 {state['tab']}개)")


if __name__ == "__main__":
    main()
