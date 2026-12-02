"""논문용 그림의 공통 도형과 규칙.

규칙(2026-12-02 사용자 지적 뒤에 정함):
- 그림은 도해다. 상자 안에 문장을 쓰지 않는다. 이름표는 명사구 한두 줄, 설명은 캡션과 본문이 맡는다.
- 구성 요소는 종류에 따라 모양이 다르다.
    처리(프로세스·서비스·VM)  node()   모서리가 각진 사각형
    저장(DB·디스크·버킷)      cyl()    원통
    사람·바깥                 actor()  타원
    파일·문서·코드            doc()    한쪽 귀를 접은 종이
    판단                      diamond()
    묶음(호스트·네트워크)     zone()   가는 회색 테두리, 이름은 왼쪽 위
- 선은 세 가지만 쓴다: 실선(데이터·요청), 점선(제어·관리·주기적 수집), 굵은 실선(강조). 막힌 길은 점선 끝의 ✕.
- 순서는 화살표 위의 ①②③으로 적고 뜻은 캡션에 쓴다.
- 한 그림에 선 종류가 둘 이상이면 아래에 범례를 둔다.
- 작은 그림 여럿은 (a) (b)로 나누고 이름을 각 그림 아래 가운데에 둔다.
- 글자는 한 가지 굵기, 크기 13(작은 주석 12). 굵은 글씨는 쓰지 않는다. 색은 검정, 회색(#666), 옅은 회색 채움(#e6e6e6)뿐이다.
- 측정값 그림은 축, 눈금, 단위, 표식을 갖춘 그래프로 그린다. 값의 나열을 글로 적지 않는다.
"""
import gen_figures as gf

INK = "#000000"
GREY = "#666666"
FILL = "#e6e6e6"
SZ = 13
LH = 18


def _lines(f, cx, cy, lines, size=SZ, fill=INK):
    top = cy - len(lines) * LH / 2 + size * 0.86
    for i, s in enumerate(lines):
        f.text(cx, top + i * LH, s, size=size, fill=fill)


def node(f, x, y, w, h, *lines, shade=False, dashed=False, sw=1.0):
    """처리 요소. 각진 사각형."""
    f.rect(x, y, w, h, rx=0, sw=sw, dashed=dashed, fill=FILL if shade else "#ffffff")
    _lines(f, x + w / 2, y + h / 2, lines)


def cyl(f, x, y, w, h, *lines, shade=False, sw=1.0):
    """저장 요소. 원통."""
    ry = min(8, h / 5)
    fill = FILL if shade else "#ffffff"
    body = f"M 0 {ry} L 0 {h - ry} A {w / 2} {ry} 0 0 0 {w} {h - ry} L {w} {ry}"
    f.nodes.append({"type": "vector", "x": x, "y": y, "path": body,
                    "props": {"fill": fill, "stroke": INK, "strokeWeight": sw}})
    f.nodes.append({"type": "ellipse", "x": x, "y": y, "width": w, "height": 2 * ry,
                    "props": {"fill": fill, "stroke": INK, "strokeWeight": sw}})
    _lines(f, x + w / 2, y + ry + h / 2, lines)


def actor(f, x, y, w, h, *lines):
    """사람이나 바깥 세계. 타원."""
    f.nodes.append({"type": "ellipse", "x": x, "y": y, "width": w, "height": h,
                    "props": {"fill": "#ffffff", "stroke": INK, "strokeWeight": 1.0}})
    _lines(f, x + w / 2, y + h / 2, lines)


def doc(f, x, y, w, h, *lines):
    """파일·문서·코드. 오른쪽 위 귀를 접은 종이."""
    c = 10
    f.nodes.append({"type": "vector", "x": x, "y": y, "closed": True,
                    "path": f"M 0 0 L {w - c} 0 L {w} {c} L {w} {h} L 0 {h} Z",
                    "props": {"fill": "#ffffff", "stroke": INK, "strokeWeight": 1.0}})
    f.line(x + w - c, y, x + w - c, y + c, sw=1.0)
    f.line(x + w - c, y + c, x + w, y + c, sw=1.0)
    _lines(f, x + w / 2, y + h / 2, lines)


def diamond(f, cx, cy, w, h, *lines):
    f.nodes.append({"type": "vector", "x": cx - w / 2, "y": cy - h / 2, "closed": True,
                    "path": f"M {w / 2} 0 L {w} {h / 2} L {w / 2} {h} L 0 {h / 2} Z",
                    "props": {"fill": "#ffffff", "stroke": INK, "strokeWeight": 1.0}})
    _lines(f, cx, cy, lines)


def zone(f, x, y, w, h, label, dashed=False):
    """묶음. 가는 회색 테두리와 왼쪽 위의 이름."""
    f.rect(x, y, w, h, rx=0, sw=0.8, stroke=GREY, dashed=dashed)
    f.text(x + 8, y + 17, label, size=12, anchor="start", fill=GREY)


def flow(f, pts, label=None, at=None, dashed=False, sw=1.0):
    """화살표. label은 흰 바탕의 이름표로 얹는다."""
    f._path(pts, dashed, sw, INK, arrow=True)
    if label:
        if at is None:
            (x1, y1), (x2, y2) = pts[0], pts[1]
            at = ((x1 + x2) / 2, (y1 + y2) / 2 + (-5 if y1 == y2 else 4))
        f.label(at[0], at[1], label, size=12)


def blocked(f, pts):
    """막힌 길. 점선 화살표 끝에 ✕."""
    f._path(pts, True, 1.0, INK, arrow=False)
    f.cross(pts[-1][0], pts[-1][1], r=5)


def legend(f, x, y, items):
    """범례. items: [("solid"|"dashed"|"bold"|"blocked"|"shade"|"cyl", 글), ...]. 가로로 늘어놓는다."""
    for kind, text in items:
        if kind == "shade":
            f.rect(x, y - 10, 22, 12, rx=0, sw=1.0, fill=FILL)
        elif kind == "blocked":
            f._path([(x, y - 4), (x + 16, y - 4)], True, 1.0, INK, arrow=False)
            f.cross(x + 20, y - 4, r=4)
        else:
            f._path([(x, y - 4), (x + 24, y - 4)], kind == "dashed", 2.2 if kind == "bold" else 1.0, INK, arrow=True)
        f.text(x + 30, y, text, size=12, anchor="start")
        x += 30 + gf.text_width(text, 12) + 22


def sub(f, cx, y, tag, title):
    """부분 그림의 이름. 그림 아래 가운데에 (a) 제목."""
    f.text(cx, y, f"({tag}) {title}", size=SZ)
