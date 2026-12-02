#!/usr/bin/env python3
"""docs/paper.md를 제출용 Word 보고서(public_doc/toss-infra-report.docx)로 만든다.

    python3 public_doc/gen_docx.py      # python-docx와 Pillow, FigCraft CLI가 필요하다

docs/paper.md가 원본이다. Word 파일은 직접 고치지 않고 이 스크립트로 다시 만든다.
다루는 문법은 paper.md가 쓰는 것뿐이다: 제목(#), 문단, 굵게(**), 코드(`), 링크, 목록, 표, 그림, 코드 블록.
표의 열 너비는 칸에 든 글의 길이에 맞춰 나누되, 가장 긴 낱말이 끊기지 않을 만큼은 먼저 준다.
그림은 docs/figures/gen_figures.py로 글자를 키운 판을 public_doc/figures/에 따로 만들어 쓴다. 문서 폭(17cm)에
그대로 넣으면 그림 안 글자가 4~5pt가 되기 때문이다. 같은 이유로 그림은 각 장의 끝에 모아 한 쪽에 하나씩 크게 넣는다.
그림 파일은 맨 아래에 캡션 한 줄이 그려져 있다. Word에서는 본문 캡션과 겹치므로 그 줄을 잘라 내고 넣는다.
"""
import datetime
import io
import os
import re
import subprocess
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml.ns import qn
from PIL import Image
from docx.shared import Cm, Pt, RGBColor

HERE = Path(__file__).resolve().parent
DOCS = HERE.parent / "docs"
SRC = DOCS / "paper.md"
FIGS = HERE / "figures"
FIG_TEXT_SCALE = "1.3"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "toss-infra-report.docx"
FONT = "맑은 고딕"
MONO = "Consolas"
BODY_W = 17.0  # 본문 너비(cm): A4 21cm에서 좌우 여백 2cm씩
# 그림 쪽은 여백을 줄인다. 가로 쪽과 세로 쪽에서 그림이 쓸 수 있는 너비와 높이(캡션 자리를 뺀 값)
FIG_MARGIN = 1.3
WIDE_W, WIDE_H = 29.7 - 2 * FIG_MARGIN, 15.6
TALL_W, TALL_H = 21 - 2 * FIG_MARGIN, 23.5
# 위아래로 나눠 넣을 그림: 자를 높이(그림 높이 대비)
SPLIT = {"fig28-patch-comparison": 0.349}
GRAY = RGBColor(0x55, 0x5B, 0x66)
BLACK = RGBColor(0, 0, 0)
LINK = RGBColor(0x1A, 0x55, 0xA8)
# 그림 생성기(figures/gen_figures.py)는 캡션을 아래 끝에서 16 위 기준선에 13.5 크기로 쓰고 2배로 내보낸다.
FIG_CAPTION_PX = 2 * 38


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
            if url.startswith("http"):
                add_link(par, label, url, size)
            else:
                add_inline_plain(par, label, size, bold, color)
        else:
            add_inline_plain(par, part, size, bold, color)


def add_link(par, label, url, size):
    """누를 수 있는 바깥 링크. 주소는 본문에 드러내지 않는다."""
    rid = par.part.relate_to(url, RT.HYPERLINK, is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), rid)
    run = par.add_run(label)
    set_font(run, FONT, size, False, color=LINK)
    run.underline = True
    link.append(run._element)
    par._element.append(link)


def add_inline_plain(par, text, size, bold, color):
    # 굵게 안에 코드가 든 경우(**`make up`**)도 푼다
    for piece in re.split(r"(`[^`]+`)", text):
        if not piece:
            continue
        if piece.startswith("`"):
            set_font(par.add_run(piece[1:-1]), MONO, size - 1, bold, color=color)
        else:
            set_font(par.add_run(piece), FONT, size, bold, color=color)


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


EM_CM = 9 * 0.0353  # 표 글자(9pt) 한 자의 너비


def shade(cell, fill):
    tcpr = cell._element.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcpr.append(shd)


def add_table(doc, rows):
    ncol = len(rows[0])
    # 열 너비: 가장 긴 낱말이 끊기지 않을 최소 너비를 먼저 주고, 남는 폭을 글 길이에 비례해 나눈다
    col = [[r[i] for r in rows if i < len(r)] for i in range(ncol)]
    mins = [min(4.6, max(0.95, max(longest_word(c) for c in cells) * EM_CM * 1.08 + 0.5)) for cells in col]
    if sum(mins) > BODY_W:
        mins = [m * BODY_W / sum(mins) for m in mins]
    # 가장 긴 칸 하나가 폭을 다 가져가지 않게, 가장 긴 칸과 평균을 섞어 가중치로 쓴다
    weights = [min(60, max(plain_len(c) for c in cells)) * 0.5 + sum(plain_len(c) for c in cells) / len(cells) * 0.5 for cells in col]
    rest = BODY_W - sum(mins)
    widths = [m + rest * w / sum(weights) for m, w in zip(mins, weights)]
    table = doc.add_table(rows=len(rows), cols=ncol)
    table.style = "Table Grid"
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
    tblw.set(qn("w:w"), str(int(BODY_W / 2.54 * 1440)))
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblpr.append(layout)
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
    # 줄이 쪽 경계에서 칸 중간에 잘리지 않게 한다
    for row in table.rows:
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    # 머리 줄을 쪽마다 되풀이한다
    trpr = table.rows[0]._tr.get_or_add_trPr()
    hdr = OxmlElement("w:tblHeader")
    hdr.set(qn("w:val"), "true")
    trpr.append(hdr)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def build_figures():
    """글자를 키운 그림을 public_doc/figures/에 만든다. PNG만 남긴다."""
    FIGS.mkdir(exist_ok=True)
    env = {**os.environ, "TI_FIG_OUT": str(FIGS), "TI_FIG_TEXT_SCALE": FIG_TEXT_SCALE}
    done = subprocess.run([sys.executable, str(DOCS / "figures" / "gen_figures.py")], env=env, capture_output=True, text=True, check=False)
    if done.returncode != 0:
        raise SystemExit(f"그림 생성 실패\n{done.stdout}{done.stderr}")
    for f in FIGS.iterdir():
        if f.suffix != ".png":
            f.unlink()


def split_row(line):
    cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
    return [c.replace("\\|", "|") for c in cells]


def main():
    build_figures()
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

    # 바닥글 가운데에 쪽 번호
    foot = sec.footer.paragraphs[0]
    foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
        run = foot.add_run()
        set_font(run, FONT, 9, color=GRAY)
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
    state = {"mode": "text"}
    pending = []  # 이 장에서 나온 그림: [파일, 캡션]

    def orient(mode):
        """본문 쪽(text), 그림을 크게 넣는 가로 쪽(wide)과 세로 쪽(tall)을 오간다."""
        if state["mode"] == mode:
            return
        s = doc.add_section(WD_SECTION.NEW_PAGE)
        wide = mode == "wide"
        s.orientation = WD_ORIENT.LANDSCAPE if wide else WD_ORIENT.PORTRAIT
        s.page_width, s.page_height = (Cm(29.7), Cm(21)) if wide else (Cm(21), Cm(29.7))
        s.left_margin = s.right_margin = Cm(2 if mode == "text" else FIG_MARGIN)
        s.top_margin = s.bottom_margin = Cm(2.2 if mode == "text" else 1.5)
        state["mode"] = mode

    def put_picture(im, caption):
        ratio = im.height / im.width
        wide_w, tall_w = min(WIDE_W, WIDE_H / ratio), min(TALL_W, TALL_H / ratio)
        use_wide = wide_w > tall_w * 1.05
        orient("wide" if use_wide else "tall")
        data = io.BytesIO()
        im.save(data, format="PNG")
        data.seek(0)
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.page_break_before = True
        p.add_run().add_picture(data, width=Cm(wide_w if use_wide else tall_w))
        para(caption, size=9.5, align=WD_ALIGN_PARAGRAPH.CENTER, color=GRAY, after=4)

    def emit_figures():
        """모아 둔 그림을 장의 끝에 한 쪽에 하나씩 크게 넣는다. 본문 사이에 넣으면 그림마다 앞 쪽이 반쯤 빈다."""
        for img, caption in pending:
            with Image.open(img) as im:
                # 그림 안에 그려진 캡션 줄을 잘라 낸다(바로 아래에 본문 캡션이 온다)
                cut = im.crop((0, 0, im.width, im.height - FIG_CAPTION_PX))
            if img.stem in SPLIT:
                at = int(im.height * SPLIT[img.stem])
                put_picture(cut.crop((0, 0, cut.width, at)), caption + " (1/2)")
                put_picture(cut.crop((0, at, cut.width, cut.height)), caption + " (2/2)")
            else:
                put_picture(cut, caption)
        pending.clear()

    def next_is_block(k):
        """k번째 줄 뒤의 첫 내용이 표나 그림인가."""
        while k < n and not lines[k].strip():
            k += 1
        return k < n and (lines[k].startswith("|") or lines[k].startswith("!["))

    def flush():
        if buf:
            text = " ".join(buf)
            p = para(text)
            # 표나 그림을 소개하는 문단, 통째로 굵은 소제목은 다음 것과 같은 쪽에 둔다
            if next_is_block(i) or re.fullmatch(r"\*\*[^*]+\*\*", text):
                p.paragraph_format.keep_with_next = True
            buf.clear()

    while i < n:
        line = lines[i]
        is_fig = line.startswith("![")
        is_cap = bool(re.match(r"^\*그림 \d+\..*\*$", line.strip()))
        if re.match(r"^#{1,2} ", line) and pending:
            flush()
            emit_figures()
        if line.strip() and line.strip() != "---" and not is_cap:
            orient("text")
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
            p.paragraph_format.space_after = Pt(10)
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
            # Word의 제목 스타일을 쓴다(탐색 창과 자동 목차가 동작한다). 모양은 글자마다 직접 준다
            if level == 1:
                p = para(text, size=20, bold=True, after=6, color=BLACK)
                p.style = doc.styles["Title"]
                p.paragraph_format.space_after = Pt(6)
            else:
                size = {2: 15, 3: 12.5, 4: 11}[level]
                p = para(text, size=size, bold=True, before=14 if level == 2 else 8, after=5, color=BLACK)
                p.style = doc.styles[f"Heading {level - 1}"]
                p.paragraph_format.space_before = Pt(14 if level == 2 else 8)
                p.paragraph_format.space_after = Pt(5)
                p.paragraph_format.keep_with_next = True
        elif m := re.match(r"^!\[([^\]]*)\]\(([^)]+)\)", line):
            flush()
            img = FIGS / Path(m.group(2)).name
            if not img.exists():
                raise SystemExit(f"그림이 없다: {img}")
            pending.append([img, m.group(1)])
        elif re.match(r"^\*그림 \d+\..*\*$", line.strip()) and "-concept-" in pending[-1][0].name:
            flush()
            # 개념 그림은 본문 폭에 맞춰 그렸으므로 본문 사이에 그대로 넣는다
            img, _ = pending.pop()
            with Image.open(img) as im:
                cut = im.crop((0, 0, im.width, im.height - FIG_CAPTION_PX))
            data = io.BytesIO()
            cut.save(data, format="PNG")
            data.seek(0)
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = True
            p.add_run().add_picture(data, width=Cm(16.5))
            para(line.strip()[1:-1], size=9.5, align=WD_ALIGN_PARAGRAPH.CENTER, color=GRAY, after=10)
        elif re.match(r"^\*그림 \d+\..*\*$", line.strip()):
            flush()
            # 그림은 장의 끝에 넣는다. 본문에는 그 자리를 알리는 한 줄만 남긴다
            pending[-1][1] = line.strip()[1:-1]
            num = re.match(r"그림 \d+", pending[-1][1]).group(0)
            para(f"〔{num}: 이 장의 끝에 크게 실었다〕", size=9, align=WD_ALIGN_PARAGRAPH.CENTER, color=GRAY, after=8)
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
    emit_figures()
    doc.core_properties.title = "단일 호스트 KVM 가상화 환경의 운영 사이클 자동화"
    doc.core_properties.author = "TOSS_INFRA"
    doc.core_properties.created = doc.core_properties.modified = datetime.datetime.now()
    doc.save(str(OUT))
    print(f"생성: {OUT}")


if __name__ == "__main__":
    main()
