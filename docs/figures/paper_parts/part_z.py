"""논문용 그림: 장애에서 복구까지 구성 요소가 함께 움직이는 흐름(4.10절). 접두어 cz-.

사용자 지적(2026-12-03): "각 기술 스택이 어떻게 유기적으로 동작해서 어떤 흐름으로 재난이 복구되는지 모르겠다."
→ 시나리오마다 "누가 무엇을 누구에게 넘기는가"를 스윔레인 흐름도로 그린다.

모든 흐름도는 swim()이 그린다. 그래서 다음이 그림마다 같다.
- 가로줄(위 → 아래): 사용자 / 로드밸런서 / 웹 / DB / 백업 도구 / 백업 저장소 / 관측·알림 / 운영(LANES).
- 단계 번호 ①~⑨와 그 단계가 속한 구간 이름(STEPS, STEP_PHASE). 칸 머리에는 그 칸에서 쓴 번호만 적는다.
  칸은 실제로 일어난 순서로 놓는다. 자동 복구에서는 ⑧ 서비스 복귀가 ⑦ 검증보다 먼저 오기도 한다.
- 선의 약속(2회차 검토): 진한 실선 = 데이터·요청, 회색 꺾쇠(part_v.conn) = 연결을 거는 쪽, 회색 실선 = 응답,
  점선 + ✕ = 막힌 길(점선은 이 뜻만), 점선 테두리 = 필요할 때만 있는 것(격리 VM), 굵은 테두리 = DB 데이터만,
  청록 = 통과·해결, 주황 = 문제·이 실행에서 재지 않음(다른 실행의 값이면 그렇게 적는다).
- 칸 폭은 시간 비율이 아니다. 아래 축의 시각은 그 실행에서 잰 값(UTC)이다.

그림 이름과 근거(실행 ID는 결과 디렉터리 이름, 시각은 UTC)
- cz-cycle               공통 복구 사이클: 가로줄 × 단계 ①~⑨, 칸 안은 맡는 도구와 그 일을 한 시나리오
- cz-a-disk-loss         docs/reports/chaos/20261201-113422-disk-loss (ansible/pitr-restore.yml)
- cz-b-accidental-delete docs/reports/chaos/20261202-021248-accidental-delete
- cz-c-osd-failure       docs/reports/storage/20261202-022518-osd-failure (알림은 alerts/20261201-124909-tuned osd-down)
- cz-d-backup-block      docs/reports/storage/20261201-111340-backup-failure (알림은 alerts/20261201-124909-tuned s3-block)
- cz-e-web-down          docs/reports/alerts/20261202-021711-after-fixes app-down, 실패 요청은 patch/20261202-021043-naive
- cz-f-dbvm-down         docs/reports/alerts/20261202-020041-dbvm-after-2
- cz-g-restore-verify    docs/reports/restore-verify/20261202-193044 (타이머가 04:30 KST에 시작한 실행)
- cz-h-config-restore    docs/reports/config-restore/20261203-023014-db  (추가 시나리오 D)
- cz-i-timeline-branch   docs/reports/chaos/20261203-024158-timeline-branch (추가 시나리오 A)
"""

from gen_figures import Fig
from paper_parts.style import INK, GREY
from paper_parts.part_v import conn, tw
from paper_parts.part_x import TEAL, ORANGE, legend_x

W = 820

# 가로줄(위 → 아래). (키, 하는 일, 제품 이름)
LANES = [("user", "사용자", "부하 생성기"), ("lb", "로드밸런서", "HAProxy"), ("web", "웹 서버 2대", "Nginx · Flask"),
         ("db", "DB", "PostgreSQL"), ("bk", "백업 도구", "WAL-G · Restic"), ("st", "백업 저장소", "Ceph RGW · OSD"),
         ("obs", "관측 · 알림", "vmalert 등"), ("ops", "운영", "Ansible · 사람")]
LI = {k: i for i, (k, _, _) in enumerate(LANES)}

# 단계 번호와 이름, 단계가 속한 구간
STEPS = [("①", "장애"), ("②", "감지"), ("③", "판단"), ("④", "중지·격리"), ("⑤", "복원"),
         ("⑥", "재생·재기동"), ("⑦", "검증"), ("⑧", "서비스 복귀"), ("⑨", "사후 조치")]
STEP_PHASE = {"①": "장애", "②": "감지", "③": "감지", "④": "복구", "⑤": "복구", "⑥": "복구",
              "⑦": "검증", "⑧": "정상화", "⑨": "정상화"}
PHASES = ["평상시", "장애", "감지", "복구", "검증", "정상화"]

# 배치
LX = 106          # 이름 칸 폭
PX0, PX1 = 110, 812
TOP = 56          # 첫 줄의 위
LH = 56           # 줄 높이
CH1, CH2 = 24, 36  # 한 줄·두 줄 상자 높이


def est(s, size=12):
    """글자 폭 어림(크기 12의 렌더링 결과에 맞춤). gf.text_width는 라틴 대문자를 좁게, 한글을 넓게 잡는다."""
    w = 0.0
    for c in s:
        if ord(c) > 0x2E80:
            w += 0.92
        elif c == " ":
            w += 0.3
        elif c.isupper():
            w += 0.66
        else:
            w += 0.58
    return w * size


def cw(top, bottom=None):
    """상자 폭."""
    return max(est(top), est(bottom or "")) + 14


def _cyl(f, x, y, w, h, stroke, sw):
    ry = 5
    body = f"M 0 {ry} L 0 {h - ry} A {w / 2} {ry} 0 0 0 {w} {h - ry} L {w} {ry}"
    f.nodes.append({"type": "vector", "x": x, "y": y, "path": body,
                    "props": {"fill": "#ffffff", "stroke": stroke, "strokeWeight": sw}})
    f.nodes.append({"type": "ellipse", "x": x, "y": y, "width": w, "height": 2 * ry,
                    "props": {"fill": "#ffffff", "stroke": stroke, "strokeWeight": sw}})


class Swim:
    """스윔레인 흐름도 한 장.

    cols: [(구간 이름, "단계 번호들", 폭 비율, 꼬리표)] — 실제로 일어난 순서. 구간 이름은 PHASES 중 하나이고,
          단계 번호는 그 구간에 속해야 한다(STEP_PHASE). 꼬리표는 "1차" 같은 덧말.
    """

    def __init__(self, cols, tag, run, hour):
        self.f = f = Fig(W, 640)
        for name, steps, _, _ in cols:
            assert name in PHASES, name
            for s in steps:
                assert STEP_PHASE[s] == name, (s, name)
        total = sum(c[2] for c in cols)
        x, self.cols = PX0, []
        for name, steps, wgt, suf in cols:
            ww = (PX1 - PX0) * wgt / total
            self.cols.append((x, x + ww))
            x += ww
        self.chips = {k: [] for k in LI}
        self.vsegs, self.boxes = [], []   # 겹침 검사용: 세로 화살표, 이름표·글 상자
        self.bottom = TOP + len(LANES) * LH
        self.axis = self.bottom + 18
        # 줄 경계(회색 가는 실선)
        for i in range(len(LANES) + 1):
            y = TOP + i * LH
            f.line(0, y, PX1, y, sw=0.5, stroke=GREY)
        # 칸 경계와 머리
        for (x0, x1), (name, steps, _, suf) in zip(self.cols, cols):
            f.line(x0, 6, x0, self.axis, sw=0.5, stroke=GREY)
            head = name + (f" ({suf})" if suf else "")
            f.text((x0 + x1) / 2, 24, head, size=13)
            if steps:
                f.text((x0 + x1) / 2, 44, " ".join(steps), size=12, fill=GREY)
        f.line(PX1, 6, PX1, self.axis, sw=0.5, stroke=GREY)
        # 왼쪽 위: 시나리오 구분과 시간 방향
        f.text(8, 24, tag, size=12, anchor="start", fill=GREY if tag.startswith("처음") else ORANGE)
        f.text(8, 44, "시간 →", size=12, anchor="start", fill=GREY)
        # 줄 이름
        for i, (_, a, b) in enumerate(LANES):
            cy = self.Y(i)
            f.text(LX / 2, cy - 3, a, size=13)
            f.text(LX / 2, cy + 14, b, size=12, fill=GREY)
        # 시간 축
        f.line(PX0, self.axis, PX1, self.axis, sw=1.0)
        f.text(8, self.axis + 5, f"시각 (UTC {hour})", size=12, anchor="start")
        f.text(8, self.axis + 23, run, size=12, anchor="start", fill=GREY)

    # --- 좌표 -----------------------------------------------------------
    def X(self, c, frac):
        x0, x1 = self.cols[c]
        return x0 + (x1 - x0) * frac

    def Y(self, lane):
        i = LI[lane] if isinstance(lane, str) else lane
        return TOP + i * LH + LH / 2

    # --- 상자 -----------------------------------------------------------
    def chip(self, lane, x, top, bottom=None, style=None, shape="node", x0=None, x1=None):
        """줄 안의 상자. style: None, teal, orange, bold, bold_orange, bold_teal, dash, dash_teal. shape: node, cyl."""
        f = self.f
        h = CH2 if bottom else CH1
        if x0 is None:
            w = cw(top, bottom)
            x0, x1 = x - w / 2, x + w / 2
        cy = self.Y(lane)
        y0 = cy - h / 2
        stroke, sw, dashed = INK, 1.0, False
        if style in ("teal", "bold_teal", "dash_teal"):
            stroke, sw = TEAL, 1.6
        if style in ("orange", "bold_orange"):
            stroke, sw = ORANGE, 1.6
        if style in ("bold", "bold_orange", "bold_teal"):
            sw = 2.6
        if style in ("dash", "dash_teal"):
            dashed = True
        if shape == "cyl":
            _cyl(f, x0, y0 - 3, x1 - x0, h + 6, stroke, sw)
            cy += 2
        else:
            f.rect(x0, y0, x1 - x0, h, rx=0, sw=sw, stroke=stroke, dashed=dashed)
        if bottom:
            f.text((x0 + x1) / 2, cy - 3, top, size=12)
            f.text((x0 + x1) / 2, cy + 13, bottom, size=12, fill=GREY)
        else:
            f.text((x0 + x1) / 2, cy + 4.5, top, size=12)
        self.chips[lane].append((x0, x1, y0, y0 + h))
        return x0, x1

    def bar(self, lane, x0, x1, top, bottom=None, style=None):
        """시간 폭이 있는 상자(예: 주문이 실패한 구간)."""
        return self.chip(lane, None, top, bottom, style, x0=x0, x1=x1)

    def note(self, lane, x, text):
        """줄 안의 회색 글(상자 없음). 칸 경계선이 글을 지나지 않게 흰 바탕을 깐다."""
        w = est(text) + 8
        y = self.Y(lane)
        self.f.rect(x - w / 2, y - 10, w, 20, rx=0, sw=0, stroke="none")
        self.f.text(x, y + 4.5, text, size=12, fill=GREY)
        self.boxes.append(("글 " + text, x - w / 2, x + w / 2, y - 10, y + 10))

    def _edge(self, lane, x, side):
        for x0, x1, y0, y1 in self.chips[lane]:
            if x0 - 0.5 <= x <= x1 + 0.5:
                return y0 if side == "top" else y1
        return self.Y(lane) + (-12 if side == "top" else 12)

    # --- 화살표 ---------------------------------------------------------
    def msg(self, x, a, b, label=None, kind="data", side="r", gap=None):
        """세로 화살표. a 줄에서 b 줄로. kind: data, resp, conn, blocked. 이름표는 a 바로 옆의 줄 경계에 얹는다."""
        f = self.f
        ia, ib = LI[a], LI[b]
        down = ib > ia
        y1 = self._edge(a, x, "bottom" if down else "top")
        y2 = self._edge(b, x, "top" if down else "bottom")
        pts = [(x, y1), (x, y2)]
        self.vsegs.append((x, min(y1, y2), max(y1, y2), a, b, label or kind))
        for k in LANES[min(ia, ib) + 1:max(ia, ib)]:
            for c in self.chips[k[0]]:
                if c[0] - 1 < x < c[1] + 1:
                    print(f"  ! 화살표 {label or kind}({a}→{b})가 {k[0]} 줄 상자를 지난다")
        if kind == "data":
            f._path(pts, False, 1.0, INK, arrow=True)
        elif kind == "resp":
            f._path(pts, False, 1.0, GREY, arrow=True)
        elif kind == "conn":
            conn(f, pts)
        elif kind == "blocked":
            end = y2 - 7 if down else y2 + 7
            f._path([(x, y1), (x, end)], True, 1.0, INK, arrow=False)
            f.cross(x, end, r=5)
        if label:
            if gap is None:
                gap = ia + 1 if down else ia
            by = TOP + gap * LH
            w = est(label)
            cx = x + 6 + w / 2 if side == "r" else x - 6 - w / 2
            f.label(cx, by + 4, label, size=12)
            self.boxes.append(("이름표 " + label, cx - w / 2 - 3, cx + w / 2 + 3, by - 8, by + 9, x))

    def hmsg(self, lane, xa, xb, kind="data"):
        """같은 줄 안에서 상자 → 상자(시간 순서)."""
        y = self.Y(lane)
        ea = next(x1 for x0, x1, _, _ in self.chips[lane] if x0 - 0.5 <= xa <= x1 + 0.5)
        eb = next(x0 for x0, x1, _, _ in self.chips[lane] if x0 - 0.5 <= xb <= x1 + 0.5)
        if kind == "data":
            self.f._path([(ea, y), (eb, y)], False, 1.0, INK, arrow=True)
        else:
            self.f._path([(ea, y), (eb, y)], False, 1.0, GREY, arrow=True)

    def tick(self, x, label):
        for x2, l2 in getattr(self, "ticks", []):
            if abs(x2 - x) < (tw(label, 12) + tw(l2, 12)) * 0.56 + 6:
                print(f"  ! 눈금 글 겹침 {l2} / {label}")
        self.ticks = getattr(self, "ticks", []) + [(x, label)]
        self.f.line(x, self.axis, x, self.axis + 5, sw=1.0)
        self.f.text(x, self.axis + 19, label, size=12)

    def check(self, name):
        """같은 줄 상자끼리, 이름표와 상자·화살표·다른 이름표가 겹치는지 본다(경고만 낸다)."""
        def ov(a0, a1, b0, b1, m=0):
            return a0 < b1 - m and b0 < a1 - m
        for k, cs in self.chips.items():
            for i, a in enumerate(cs):
                if a[0] < PX0 - 2 or a[1] > PX1 + 2:
                    print(f"  ! {name}: {k} 상자가 그림 밖으로 나간다 {a[0]:.0f}~{a[1]:.0f}")
                for b in cs[i + 1:]:
                    if ov(a[0], a[1], b[0], b[1], 2) and ov(a[2], a[3], b[2], b[3]):
                        print(f"  ! {name}: {k} 줄 상자 겹침 {a[0]:.0f}~{a[1]:.0f} / {b[0]:.0f}~{b[1]:.0f}")
        for i, bx in enumerate(self.boxes):
            t, x0, x1, y0, y1 = bx[:5]
            if x1 > PX1 + 4 or x0 < PX0 - 4:
                print(f"  ! {name}: {t} 그림 밖")
            for k, cs in self.chips.items():
                for c in cs:
                    if ov(x0, x1, c[0], c[1], 1) and ov(y0, y1, c[2], c[3], 1):
                        print(f"  ! {name}: {t} ↔ {k} 상자")
            for v in self.vsegs:
                own = len(bx) > 5 and abs(bx[5] - v[0]) < 0.1
                if not own and x0 < v[0] < x1 and ov(y0, y1, v[1], v[2]):
                    print(f"  ! {name}: {t} ↔ 화살표 {v[5]}")
            for b2 in self.boxes[i + 1:]:
                if ov(x0, x1, b2[1], b2[2]) and ov(y0, y1, b2[3], b2[4]):
                    print(f"  ! {name}: {t} ↔ {b2[0]}")

    def save(self, name, extra_legend=None):
        self.check(name)
        f = self.f
        y = self.axis + 54
        legend_x(f, 20, y, [("solid", "데이터 · 요청"), ("conn", "연결을 거는 쪽"), ("resp", "응답"),
                            ("blocked", "막힌 길"), ("boldbox", "DB 데이터")])
        legend_x(f, 20, y + 22, [("dashbox", "필요할 때만 있음"), ("teal", "통과 · 해결"),
                                 ("orange", "문제 · 이 실행에서 재지 않음")] + (extra_legend or []))
        f.h = y + 34
        f.save(name)


# ---------------------------------------------------------------------------
# 공통 복구 사이클: 가로줄 × 단계
# ---------------------------------------------------------------------------
# (줄, 단계) → (하는 일, 그 일을 한 시나리오, 모양)
CELLS = {
    ("user", "①"): ("주문 실패", "a e h", "orange"),
    ("user", "④"): ("주문 중단", "b i", "orange"),
    ("user", "⑧"): ("주문 성공", "a b h i", "teal"),
    ("lb", "②"): ("상태 점검", "e h", None),
    ("lb", "④"): ("서버 빼기", "e h", None),
    ("lb", "⑧"): ("서버 넣기", "e h", "teal"),
    ("web", "①"): ("앱 정지", "e", "orange"),
    ("web", "⑥"): ("앱 재기동", "e", None),
    ("web", "⑧"): ("응답 재개", "a b", "teal"),
    ("db", "①"): ("멈춤 · 삭제", "a b f h i", "bold_orange"),
    ("db", "④"): ("중지 · 격리", "a b g i", "bold"),
    ("db", "⑥"): ("재생·재기동", "a b f g h i", "bold"),
    ("db", "⑦"): ("대조 · 조회", "a b d g h i", None),
    ("bk", "④"): ("삭제 건너뜀", "d", None),
    ("bk", "⑤"): ("내려받기", "a b g h i", None),
    ("bk", "⑥"): ("WAL 오감", "a b d g i", None),
    ("bk", "⑨"): ("전체 백업", "a b d i", None),
    ("st", "①"): ("OSD · 차단", "c d", "orange"),
    ("st", "②"): ("down 표시", "c", None),
    ("st", "④"): ("사본 2개로", "c", None),
    ("st", "⑤"): ("백업 내줌", "a b g h i", None),
    ("st", "⑥"): ("OSD 재기동", "c", None),
    ("st", "⑧"): ("사본 3개로", "c", "teal"),
    ("obs", "②"): ("규칙 발생", "c d e f", None),
    ("obs", "③"): ("통지 기록", "c d e f", None),
    ("obs", "⑧"): ("해소 통지", "e f", "teal"),
    ("obs", "⑨"): ("판정 지표", "g", None),
    ("ops", "①"): ("사람 실수", "b h i", "orange"),
    ("ops", "②"): ("실패 관측", "h", None),
    ("ops", "③"): ("사람 판단", "재지 않음", "orange"),
    ("ops", "④"): ("자동 실행", "a b g i", None),
    ("ops", "⑥"): ("재기동 명령", "c e f h", None),
    ("ops", "⑦"): ("조회 · 대조", "a b d g h i", None),
    ("ops", "⑨"): ("결과 기록", "a~i", None),
}


def cycle():
    f = Fig(W, 640)
    c0, cw = PX0, (PX1 - PX0) / 9
    top = 76
    rh = 48
    # 구간 머리(PHASES 순서와 같은 묶음)
    groups = [("장애", 0, 0), ("감지", 1, 2), ("복구", 3, 5), ("검증", 6, 6), ("정상화", 7, 8)]
    for name, a, b in groups:
        xa, xb = c0 + a * cw + 3, c0 + (b + 1) * cw - 3
        f.line(xa, 22, xb, 22, sw=1.0, stroke=GREY)
        f.line(xa, 22, xa, 28, sw=1.0, stroke=GREY)
        f.line(xb, 22, xb, 28, sw=1.0, stroke=GREY)
        f.text((xa + xb) / 2, 16, name, size=12, fill=GREY)
    # 단계 머리와 차례 화살표
    for i, (num, name) in enumerate(STEPS):
        cx = c0 + i * cw + cw / 2
        f.text(cx, 46, num, size=13)
        f.text(cx, 66, name, size=12)
        if i:
            f._path([(cx - cw + 11, 42), (cx - 11, 42)], False, 1.0, INK, arrow=True)
    # 줄
    for r, (key, a, b) in enumerate(LANES):
        y = top + r * rh
        f.line(0, y, PX1, y, sw=0.5, stroke=GREY)
        f.text(LX / 2, y + rh / 2 - 3, a, size=13)
        f.text(LX / 2, y + rh / 2 + 14, b, size=12, fill=GREY)
        for i, (num, _) in enumerate(STEPS):
            cell = CELLS.get((key, num))
            if not cell:
                continue
            text, who, style = cell
            x0 = c0 + i * cw + 3
            w = cw - 6
            y0 = y + (rh - CH2) / 2
            stroke, sw = INK, 1.0
            if style in ("teal",):
                stroke, sw = TEAL, 1.6
            if style in ("orange", "bold_orange"):
                stroke, sw = ORANGE, 1.6
            if style in ("bold", "bold_orange"):
                sw = 2.6
            f.rect(x0, y0, w, CH2, rx=0, sw=sw, stroke=stroke)
            f.text(x0 + w / 2, y0 + 15, text, size=12)
            f.text(x0 + w / 2, y0 + 31, who, size=12, fill=GREY)
    yb = top + len(LANES) * rh
    f.line(0, yb, PX1, yb, sw=0.5, stroke=GREY)
    for i in range(10):
        x = c0 + i * cw
        f.line(x, 30, x, yb, sw=0.5, stroke=GREY)
    y = yb + 28
    f.text(20, y, "칸 위 글: 그 단계에서 그 구성 요소가 하는 일 · 칸 아래 회색 글: 그 일을 한 시나리오(4.10절 그림의 a~i)",
           size=12, anchor="start", fill=GREY)
    legend_x(f, 20, y + 26, [("solid", "단계의 차례"), ("boldbox", "DB 데이터"), ("teal", "복귀 · 통과"),
                             ("orange", "장애 · 재지 않음")])
    f.h = y + 38
    f.save("cz-cycle")


# ---------------------------------------------------------------------------
# 평상시 칸: 주문이 DB에 쓰이고 WAL이 저장소로 가는 길(여러 그림에서 같게)
# ---------------------------------------------------------------------------
def normal_path(s, c, via_lb=True, frac=0.5, user=True, st_text=("pg-backups",)):
    x = s.X(c, frac)
    if user:
        s.chip("user", x, "초당 5건")
        if via_lb:
            s.chip("lb", x, "HAProxy")
            s.msg(x, "user", "lb", "주문")
            s.chip("web", x, "Flask")
            s.msg(x, "lb", "web", "나눠 보냄")
        else:
            s.chip("web", x, "Flask")
            s.msg(x, "user", "web", "주문")
        s.chip("db", x, "주문 표", style="bold")
        s.msg(x, "web", "db", "INSERT")
    else:
        s.chip("db", x, "주문 표", style="bold")
    s.chip("bk", x, "wal-push")
    s.msg(x, "db", "bk", "WAL")
    s.chip("st", x, *st_text, shape="cyl")
    s.msg(x, "bk", "st", "10초마다")
    return x


def judge(s, x, obs_top=None, obs_bottom=None, notify=True):
    """감지 칸: 관측의 알림 → 운영의 판단(사람 자리, 재지 않음). 울릴 규칙이 없으면 notify=False."""
    if obs_top:
        s.chip("obs", x, obs_top, obs_bottom, style="orange")
    s.chip("ops", x, "③ 사람 판단", "재지 않음", style="orange")
    if obs_top and notify:
        s.msg(x, "obs", "ops", "② 통지")


def pitr_cells(s, c, ops_text, prep, fetch, replay, prep_db, replay_db):
    """복구 칸(④⑤⑥): Ansible pitr-restore.yml이 DB 서버에서 차례로 실행한다."""
    x4, x5, x6 = s.X(c, 0.12), s.X(c, 0.42), s.X(c, 0.8)
    s.bar("ops", s.X(c, 0.03), s.X(c, 0.97), ops_text)
    s.chip("db", x4, prep_db, prep, style="bold")
    s.msg(x4, "ops", "db", "④ 중지 · 준비")
    s.chip("bk", x5, "backup-fetch", fetch)
    s.chip("st", x5, "전체 백업", shape="cyl")
    s.msg(x5 - 7, "st", "bk", "⑤ 백업", side="l")
    s.msg(x5 + 7, "bk", "st", kind="conn")
    s.chip("db", x5, "파일 풀기", style="bold")
    s.msg(x5, "bk", "db")
    s.chip("bk", x6, "wal-fetch")
    s.chip("st", x6, "WAL", shape="cyl")
    s.msg(x6 - 7, "st", "bk", "⑥ WAL", side="l")
    s.msg(x6 + 7, "bk", "st", kind="conn")
    s.chip("db", x6, replay_db, replay, style="bold")
    s.msg(x6, "bk", "db")
    return x4


def pitr_figure(name, run, hour, widths, fault, after, ticks):
    """(a)(b) 공통: 평상시 → ① → ②③ → ④⑤⑥ → ⑧ → ⑦ → ⑨.
    자동 복구라 DB가 쓰기 가능해지자 주문이 먼저 돌아오고(⑧), 플레이북의 상태 조회(⑦)와 전체 백업(⑨)이 뒤따랐다."""
    names = [("평상시", ""), ("장애", "①"), ("감지", "②③"), ("복구", "④⑤⑥"), ("정상화", "⑧"), ("검증", "⑦"), ("정상화", "⑨")]
    s = Swim([(n, st, w, "") for (n, st), w in zip(names, widths)], "처음 시나리오", run, hour)
    xs = {"normal": normal_path(s, 0, via_lb=False)}
    s.note("lb", s.X(3, 0.45), "부하는 웹 서버로 바로 (로드밸런서 안 거침)")
    xs["fault"] = fault(s, s.X(1, 0.5))
    judge(s, s.X(2, 0.5), *after["obs"], notify=after.get("notify", True))
    xs["pitr"] = pitr_cells(s, 3, *after["pitr"])
    # ⑧ 서비스 복귀
    x8 = s.X(4, 0.5)
    ux0, _ = s.chip("user", x8, "⑧ 주문 성공", after["back"], style="teal")
    s.bar("user", after["bar_from"](s), ux0 - 5, *after["bar"], style="orange")
    s.chip("web", x8, "Flask")
    s.msg(x8, "user", "web", "⑧")
    s.bar("db", s.X(4, 0.08), s.X(5, 0.95), after["tl"], after["count"], style="bold_teal")
    s.msg(x8, "web", "db", "⑧")
    xs["back"] = x8
    # ⑦ 플레이북의 상태 조회
    x7 = s.X(5, 0.5)
    s.chip("ops", x7, "조회")
    s.msg(x7, "ops", "db", "⑦ 상태", side="l")
    # ⑨ 새 타임라인에서 전체 백업, 결과 기록
    x9 = s.X(6, 0.5)
    s.chip("ops", x9, "플레이북")
    s.bar("bk", s.X(6, 0.03), s.X(6, 0.97), "전체 백업", after["full"])
    s.msg(x9 - 18, "ops", "bk", "⑨ 시작")
    s.chip("st", x9 + 12, "백업", shape="cyl")
    s.msg(x9 + 12, "bk", "st")
    s.chip("user", s.X(6, 0.5), *after["loss"], style=after["loss_style"])
    xs["end"] = x9 + 12
    for key, t in ticks:
        s.tick(xs[key], t)
    s.save(name)


# ---------------------------------------------------------------------------
# (a) 데이터 디스크 손실 → 최신 시점 복구
# ---------------------------------------------------------------------------
def a_disk_loss():
    def fault(s, x):
        s.chip("ops", x, "스크립트")
        s.chip("db", x, "디스크 삭제", style="bold_orange")
        s.msg(x, "ops", "db", "① 강제 종료 · 지움", gap=6)
        s.chip("web", x, "연결 실패", style="orange")
        s.msg(x, "web", "db", kind="blocked")
        return x
    pitr_figure("cz-a-disk-loss", "20261201-113422", "11시", [92, 74, 100, 240, 64, 60, 72], fault, {
        "obs": ("PostgresDown", "재지 않음"),
        "pitr": ("pitr-restore.yml (+0.3초 시작)", "3.5초", "6.7초", "4.2초", "빈 디스크", "재생 · 승격"),
        "back": "+13.6초", "bar": ("주문 실패 13.5초 (첫 실패 +0.2초)",), "bar_from": lambda s: s.X(1, 0.1),
        "tl": "타임라인 16", "count": "6119건", "full": "5.7초",
        "loss": ("손실 21건", "RPO 4.0초"), "loss_style": "orange",
    }, [("normal", "34:24.1"), ("fault", "35:21.7"), ("pitr", "35:22.0"), ("back", "35:35.4"), ("end", "35:43.1")])


# ---------------------------------------------------------------------------
# (b) 사람이 주문 전부 삭제 → 삭제 직전 시점 복구
# ---------------------------------------------------------------------------
def b_accidental_delete():
    def fault(s, x):
        s.chip("ops", x, "T 기록 · 삭제", style="orange")
        s.chip("db", x, "주문 전부 삭제", style="bold_orange")
        s.msg(x, "ops", "db", "① DELETE", gap=6)
        s.chip("user", x, "계속 성공", "빈 표에 쓰임")
        return x
    pitr_figure("cz-b-accidental-delete", "20261202-021248", "02시", [90, 96, 96, 236, 64, 56, 64], fault, {
        "obs": ("맞는 규칙 없음", "재지 않음"), "notify": False,
        "pitr": ("pitr-restore.yml (목표 T)", "3.5초", "5.3초", "5.4초", "옆으로 옮김", "T까지 재생"),
        "back": "+14.4초", "bar": ("주문 실패 12.4초", "복구가 DB를 멈춘 때부터"), "bar_from": lambda s: s.X(3, 0.03),
        "tl": "타임라인 2", "count": "3738건", "full": "3.2초",
        "loss": ("손실 0건", "380건 중"), "loss_style": "teal",
    }, [("fault", "14:05.6"), ("pitr", "14:05.7"), ("back", "14:20.0"), ("end", "14:24.1")])


# ---------------------------------------------------------------------------
# (c) 저장 디스크(OSD) 1개 장애 → 사본 2개로 계속
# ---------------------------------------------------------------------------
def c_osd_failure():
    cols = [("평상시", "", 92, ""), ("장애", "①", 80, ""), ("감지", "②③", 120, ""),
            ("복구", "④", 100, ""), ("검증", "⑦", 156, "2/3 상태"), ("복구", "⑥", 70, ""), ("정상화", "⑧", 84, "")]
    s = Swim(cols, "처음 시나리오", "20261202-022518", "02시")
    s.note("user", s.X(3, 0.5), "이 실행은 부하 없음 (주문 영향은 재지 않음)")
    x0 = normal_path(s, 0, user=False, st_text=("OSD 3개", "3중 복제"))
    x1 = s.X(1, 0.5)
    s.chip("ops", x1, "스크립트")
    s.chip("st", x1, "osd.1 정지", style="orange")
    s.msg(x1, "ops", "st", "① kill -9")
    x2a = x2b = s.X(2, 0.5)
    s.chip("st", x2a, "down 표시", "+0.8초")
    s.chip("obs", x2b, "CephOsdDown", "다른 실행 81.2초", style="orange")
    s.msg(x2b - 7, "st", "obs", "② 지표", side="l")
    s.msg(x2b + 7, "obs", "st", kind="conn")
    judge(s, x2b)
    s.msg(x2b, "obs", "ops", "② 통지")
    x4 = s.X(3, 0.5)
    s.chip("st", x4, "사본 2개로", "HEALTH_WARN")
    xa, xb = s.X(4, 0.24), s.X(4, 0.74)
    s.chip("ops", xa, "systemctl")
    s.bar("bk", s.X(4, 0.04), s.X(4, 0.96), "변경분 · 파일 백업", "종료 코드 0")
    s.msg(xa, "ops", "bk", "⑦ 백업 2건")
    s.chip("st", xb, "2/3로 받음", style="teal")
    s.msg(xb, "bk", "st", "⑦ 저장")
    s.chip("ops", xb, "복구 검증", "통과", style="teal")
    x6 = s.X(5, 0.5)
    s.chip("ops", x6, "reload")
    s.chip("st", x6, "osd.1 뜸")
    s.msg(x6, "ops", "st", "⑥ 재기동")
    x8 = s.X(6, 0.5)
    s.chip("st", x8, "HEALTH_OK", "+12.3초", style="teal")
    for x, t in [(x1, "25:21.8"), (x2a, "25:22.7"), (xa, "26:37"), (xb, "27:47.3"), (x6, "27:49.1"),
                 (x8, "28:01.4")]:
        s.tick(x, t)
    s.save("cz-c-osd-failure")


# ---------------------------------------------------------------------------
# (d) 백업 저장소 차단 → 실패 감지·WAL 쌓임 → 해제 뒤 밀린 WAL 업로드
# ---------------------------------------------------------------------------
def d_backup_block():
    cols = [("평상시", "", 88, ""), ("장애", "①", 132, ""), ("감지", "②③", 104, ""),
            ("복구", "④", 84, ""), ("복구", "⑥", 140, ""), ("검증", "⑦", 70, ""), ("정상화", "⑨", 84, "")]
    s = Swim(cols, "처음 시나리오", "20261201-111340", "11시")
    s.note("user", s.X(3, 0.9), "이 실행은 부하 없음 (주문 하나만 넣음, 서비스 영향은 재지 않음)")
    x0 = normal_path(s, 0, user=False, st_text=("RGW :8080",))
    x1a, x1b = s.X(1, 0.22), s.X(1, 0.78)
    s.chip("ops", x1a, "스크립트")
    s.chip("st", x1a, "ufw 거부", style="orange")
    s.msg(x1a, "ops", "st", "① 규칙 추가")
    s.chip("db", x1b, "WAL 쌓임", "대기 2개", style="bold_orange")
    s.chip("bk", x1b, "백업 실패", "124 · 1", style="orange")
    s.msg(x1b, "db", "bk", "WAL")
    s.msg(x1b, "bk", "st", kind="blocked")
    x2 = s.X(2, 0.5)
    s.chip("bk", x2 - 12, "결과 JSON")
    s.chip("obs", x2, "BackupFailed 등", "다른 실행", style="orange")
    s.msg(x2 - 12, "bk", "obs", "② 지표")
    judge(s, x2)
    s.msg(x2, "obs", "ops", "② 통지")
    x4 = s.X(3, 0.5)
    s.chip("bk", x4, "삭제 건너뜀", "목록 그대로", style="teal")
    x6a, x6b = s.X(4, 0.22), s.X(4, 0.74)
    s.chip("ops", x6a, "스크립트")
    s.chip("st", x6a, "규칙 삭제")
    s.msg(x6a, "ops", "st", "⑥ 차단 해제")
    s.chip("bk", x6b, "보관기 재시도")
    s.chip("st", x6b, "밀린 WAL", shape="cyl")
    s.msg(x6b, "bk", "st", "⑥ 업로드")
    x7 = s.X(5, 0.5)
    s.chip("ops", x7, "psql")
    s.chip("db", x7, "대기 0개", "+99.8초", style="bold_teal")
    s.msg(x7, "ops", "db", "⑦ 조회")
    x9 = s.X(6, 0.5)
    s.chip("ops", x9, "재실행")
    s.chip("bk", x9, "종료 코드 0", style="teal")
    s.msg(x9 - 16, "ops", "bk", "⑨ 백업")
    s.chip("st", x9 + 14, "새 백업", shape="cyl")
    s.msg(x9 + 14, "bk", "st")
    for x, t in [(x1a, "13:42"), (x1b, "13:55 · 18:42"), (x6a, "약 19:51"), (x7, "약 21:31"), (x9, "21:36")]:
        s.tick(x, t)
    s.save("cz-d-backup-block")


# ---------------------------------------------------------------------------
# (e) 웹 서버 한 대의 앱 정지 → 로드밸런서가 빼고 → 복귀
# ---------------------------------------------------------------------------
def e_web_down():
    cols = [("평상시", "", 86, ""), ("장애", "①", 84, ""), ("감지", "②", 104, "로드밸런서"),
            ("복구", "④", 100, ""), ("감지", "②③", 160, "알림"), ("복구", "⑥", 82, ""), ("정상화", "⑧", 86, "")]
    s = Swim(cols, "처음 시나리오", "20261202-021711", "02시")
    x0 = s.X(0, 0.45)
    s.chip("user", x0, "주문")
    s.chip("lb", x0, "HAProxy")
    s.msg(x0, "user", "lb", "요청")
    s.chip("web", x0, "web-1 · 2")
    s.msg(x0, "lb", "web", "나눠 보냄")
    x1 = s.X(1, 0.5)
    s.chip("ops", x1, "스크립트")
    s.chip("web", x1, "앱 정지", style="orange")
    s.msg(x1, "ops", "web", "① tiapp 정지")
    x2 = s.X(2, 0.5)
    s.chip("lb", x2, "2회 실패", "≤4초 (설정값)", style="orange")
    s.chip("web", x2, "/healthz")
    s.msg(x2 - 7, "lb", "web", "② 2초마다", side="l")
    s.msg(x2 + 7, "web", "lb", kind="resp")
    x4 = s.X(3, 0.5)
    s.chip("user", x4, "실패 18건", "다른 실행 (패치)", style="orange")
    s.chip("lb", x4, "web-1 뺌", "web-2로만", style="teal")
    s.msg(x4, "user", "lb", "요청")
    s.chip("web", x4, "web-2")
    s.msg(x4, "lb", "web", "주문")
    x5 = s.X(4, 0.6)
    ox0, ox1 = s.chip("obs", x5, "ServiceProbeFailed", "+77.2초")
    xp = ox0 + 14
    s.chip("web", xp, "web-1 실패")
    s.msg(xp, "obs", "web", "② 탐침")
    s.chip("lb", x5 + 20, "LB 탐침 정상", "유지 끝 조회", style="teal")
    s.msg(x5 + 20, "obs", "lb", "② 탐침")
    judge(s, x5)
    s.msg(x5, "obs", "ops", "② 통지")
    x6 = s.X(5, 0.5)
    s.chip("ops", x6, "스크립트")
    s.chip("web", x6, "앱 시작")
    s.msg(x6, "ops", "web", "⑥ tiapp 시작")
    x8 = s.X(6, 0.5)
    s.chip("lb", x8, "web-1 넣음", "재지 않음", style="orange")
    s.chip("obs", x8, "해소 통지", "+197.2초", style="teal")
    for x, t in [(x1, "17:11.1"), (x5, "18:28.3"), (x6, "19:12.3"), (x8, "20:28.3")]:
        s.tick(x, t)
    s.save("cz-e-web-down")


# ---------------------------------------------------------------------------
# (f) DB 서버(VM) 정지 → 알림(PostgresDown, up 조건) → 재기동
# ---------------------------------------------------------------------------
def f_dbvm_down():
    cols = [("평상시", "", 118, ""), ("장애", "①", 150, ""), ("감지", "②③", 150, ""),
            ("복구", "⑥", 100, ""), ("검증", "⑦", 100, ""), ("정상화", "⑧", 84, "")]
    s = Swim(cols, "처음 시나리오", "20261202-020041", "02시")
    s.note("user", s.X(3, 0.5), "이 실행은 부하 없음 (주문 영향은 재지 않음)")
    x0 = s.X(0, 0.55)
    s.chip("db", x0, "node exporter")
    s.chip("obs", x0, "VictoriaMetrics", "15초마다")
    s.msg(x0 - 7, "db", "obs", "지표", side="l")
    s.msg(x0 + 7, "obs", "db", kind="conn")
    x1a, x1b = s.X(1, 0.25), s.X(1, 0.72)
    s.chip("ops", x1a, "virsh")
    s.chip("db", x1a, "VM 전원 끔", style="bold_orange")
    s.msg(x1a, "ops", "db", "① destroy")
    s.chip("web", x1b, "/healthz 실패", style="orange")
    s.chip("lb", x1b, "탐침 실패", "알림은 억제", style="orange")
    s.msg(x1b, "web", "db", kind="blocked")
    x2 = s.X(2, 0.55)
    ox0, _ = s.chip("obs", x2, "PostgresDown", "+57.6초 (up 조건)")
    xq = ox0 + 16
    s.chip("db", xq, "응답 없음", style="bold_orange")
    s.msg(xq, "obs", "db", "② 수집 실패", kind="blocked", gap=6)
    judge(s, x2)
    s.msg(x2, "obs", "ops", "② 통지")
    x6 = s.X(3, 0.5)
    s.chip("ops", x6, "virsh")
    s.chip("db", x6, "부팅 · 충돌 복구", "시각 재지 않음", style="bold_orange")
    s.msg(x6, "ops", "db", "⑥ start")
    x7 = s.X(4, 0.5)
    s.chip("ops", x7, "스크립트")
    s.chip("web", x7, "/healthz 200", "시각 기록 안 함", style="teal")
    s.msg(x7, "ops", "web", "⑦ 2초마다")
    x8 = s.X(5, 0.5)
    s.chip("obs", x8, "해소 통지", "+237.6초", style="teal")
    for x, t in [(x1a, "00:41.8"), (x2, "01:39.4"), (x6, "03:12.2"), (x8, "04:39.4")]:
        s.tick(x, t)
    s.save("cz-f-dbvm-down")


# ---------------------------------------------------------------------------
# (g) 매일 복구 검증
# ---------------------------------------------------------------------------
def g_restore_verify():
    cols = [("평상시", "", 92, "타이머"), ("복구", "④", 92, "격리"), ("검증", "⑦", 150, "기준점"),
            ("복구", "⑤⑥", 190, ""), ("검증", "⑦", 82, "대조"), ("정상화", "⑨", 96, "")]
    s = Swim(cols, "처음 시나리오", "20261202-193044", "19시")
    s.note("web", s.X(2, 0.9), "운영 서비스는 멈추지 않는다 (이 흐름에 끼지 않음)")
    x0 = s.X(0, 0.5)
    s.chip("ops", x0, "타이머", "04:30 KST")
    x4 = s.X(1, 0.5)
    s.chip("ops", x4, "Terraform")
    s.chip("db", x4, "격리 VM", "부팅 46.1초", style="dash")
    s.msg(x4, "ops", "db", "④ 생성")
    xa, xb = s.X(2, 0.25), s.X(2, 0.65)
    s.chip("ops", xa, "Ansible")
    s.bar("db", s.X(2, 0.04), s.X(2, 0.96), "운영 DB", "표식 · WAL 닫기", style="bold")
    s.msg(xa, "ops", "db", "⑦ 표식")
    s.chip("bk", xb, "wal-push")
    s.msg(xb, "db", "bk", "WAL")
    s.chip("st", xb, "pg-backups", shape="cyl")
    s.msg(xb, "bk", "st", "0.6초")
    x5, x6 = s.X(3, 0.28), s.X(3, 0.8)
    s.bar("ops", s.X(3, 0.03), s.X(3, 0.97), "SSH -R 터널 127.0.0.1:18080")
    s.chip("bk", x5, "backup-fetch", "4.4초", style="dash")
    s.chip("st", x5, "읽기 전용", shape="cyl")
    s.msg(x5 - 7, "st", "bk", "⑤ 백업", side="l")
    s.msg(x5 + 7, "bk", "st", kind="conn")
    s.chip("bk", x6, "wal-fetch", style="dash")
    s.chip("st", x6, "WAL", shape="cyl")
    s.msg(x6 - 7, "st", "bk", "⑥ WAL", side="l")
    s.msg(x6 + 7, "bk", "st", kind="conn")
    s.bar("db", s.X(3, 0.1), s.X(3, 0.97), "격리 VM: 재생 4.2초", style="dash")
    s.msg(x5, "bk", "db")
    s.msg(x6, "bk", "db")
    x7 = s.X(4, 0.5)
    s.chip("ops", x7, "Ansible")
    s.chip("db", x7, "6개 항목", "통과 1.5초", style="dash_teal")
    s.msg(x7, "ops", "db", "⑦ 대조", side="l")
    x9a, x9b = s.X(5, 0.24), s.X(5, 0.68)
    s.bar("ops", s.X(5, 0.04), s.X(5, 0.96), "스크립트")
    s.chip("obs", x9a, "통과 지표", "실패면 알림")
    s.msg(x9a, "ops", "obs", "⑨ 지표", side="l")
    s.chip("db", x9b, "VM 삭제", style="dash")
    s.msg(x9b, "ops", "db", "⑨ destroy", side="l", gap=6)
    for x, t in [(x0, "30:44"), (x4, "+1.2초"), (s.X(3, 0.03), "+47.3초"), (x7, "+61.4초")]:
        s.tick(x, t)
    s.save("cz-g-restore-verify")


# ---------------------------------------------------------------------------
# (h) 추가 시나리오 D: 설정 파일 파손 → Restic 복원
# ---------------------------------------------------------------------------
def h_config_restore():
    cols = [("평상시", "", 88, ""), ("장애", "①", 135, ""), ("감지", "②③", 175, ""),
            ("복구", "⑤", 88, ""), ("검증", "⑦", 70, ""), ("복구", "⑥", 66, ""), ("정상화", "⑧⑨", 80, "")]
    s = Swim(cols, "추가 시나리오 D", "20261203-023014-db", "02시")
    x0 = s.X(0, 0.55)
    s.chip("user", x0, "초당 5건")
    s.chip("lb", x0, "HAProxy")
    s.msg(x0, "user", "lb", "주문")
    s.chip("web", x0, "Flask")
    s.msg(x0, "lb", "web", "나눠 보냄")
    s.chip("db", x0, "pg_hba.conf")
    s.msg(x0, "web", "db", "접속")
    s.chip("bk", x0, "Restic")
    s.msg(x0, "db", "bk", "/etc")
    s.chip("st", x0, "file-backups", shape="cyl")
    s.msg(x0, "bk", "st", "03:00 KST")
    x1a, x1b = s.X(1, 0.33), s.X(1, 0.82)
    s.chip("ops", x1a, "스크립트")
    s.chip("db", x1a, "파손", "영향 없음", style="orange")
    s.msg(x1a, "ops", "db", "① 한 줄")
    s.chip("ops", x1b, "restart", "+5.7초", style="orange")
    s.chip("db", x1b, "기동 실패", style="bold_orange")
    s.msg(x1b, "ops", "db", "① 재시작")
    x2a, x2b = s.X(2, 0.3), s.X(2, 0.8)
    s.chip("web", x2a, "/healthz 503", style="orange")
    s.chip("lb", x2a, "웹 2대 DOWN", style="orange")
    s.msg(x2a, "web", "lb", kind="resp")
    s.chip("ops", x2a, "② 실패 관측", "+0.2초")
    s.chip("obs", x2b, "알림 0건", "for보다 짧음", style="orange")
    judge(s, x2b)
    # ⑤ → ⑦ → ⑥: 스크립트 하나가 차례로
    s.bar("ops", s.X(3, 0.05), s.X(5, 0.97), "스크립트 (etc-config-restore.sh)")
    x5 = s.X(3, 0.5)
    xr = x5 - 26
    s.chip("bk", x5, "restic restore", "1.3초")
    s.msg(xr, "ops", "bk", "⑤ restore")
    s.chip("st", x5 + 12, "스냅샷", shape="cyl")
    s.msg(x5 + 6, "st", "bk")
    s.msg(x5 + 18, "bk", "st", kind="conn")
    s.bar("db", s.X(3, 0.1), s.X(4, 0.9), "pg_hba.conf", "되돌림 · 원본과 같음", style="teal")
    s.msg(x5, "bk", "db", "⑤ 파일")
    x7 = s.X(4, 0.5)
    s.msg(x7, "ops", "db", "⑦ sha256")
    x6 = s.X(5, 0.5)
    s.chip("db", x6, "기동 2.6초", style="bold")
    s.msg(x6, "ops", "db", "⑥ restart", gap=6)
    x8 = s.X(6, 0.4)
    ux0, _ = s.chip("user", x8, "⑧ 정상화", "+12.2초", style="teal")
    s.bar("user", s.X(2, 0.02), ux0 - 5, "503 · 32건 실패 · 6.2초", style="orange")
    s.chip("lb", x8, "웹 복귀", "점검 2회", style="teal")
    s.msg(x8, "user", "lb", "⑧")
    x9 = s.X(6, 0.55)
    s.chip("bk", x9, "WAL 재개", style="teal")
    s.chip("ops", x9, "smoke 21", "drift 0", style="teal")
    s.msg(x9, "ops", "bk", "⑨ 확인", side="l")
    for x, t in [(x1a, "30:42.2"), (x1b, "30:47.9"), (x2a, "30:48.1"), (xr, "30:49.1"), (x6, "30:51.0"),
                 (x8, "30:54.5")]:
        s.tick(x, t)
    s.save("cz-h-config-restore")


# ---------------------------------------------------------------------------
# (i) 추가 시나리오 A: 잘못된 시점 복구 뒤 타임라인 분기 재복구
# ---------------------------------------------------------------------------
def i_timeline_branch():
    cols = [("평상시", "", 84, ""), ("장애", "①", 76, ""), ("감지", "③", 80, ""),
            ("복구", "④⑤⑥", 122, "1차"), ("검증", "⑦", 92, "1차"), ("복구", "④⑤⑥", 122, "2차"),
            ("검증", "⑦", 60, "2차"), ("정상화", "⑧⑨", 66, "")]
    s = Swim(cols, "추가 시나리오 A", "20261203-024158", "02시")
    normal_path(s, 0, via_lb=True)
    x1 = s.X(1, 0.5)
    s.chip("ops", x1, "T1 기록")
    s.chip("db", x1, "5214건 삭제", style="bold_orange")
    s.msg(x1, "ops", "db", "① DELETE", gap=6)
    x2 = s.X(2, 0.5)
    s.chip("ops", x2, "③ T2 고름", "잘못된 시점", style="orange")

    def restore(c, top, bottom, tl, out):
        xa, xb, xc = s.X(c, 0.16), s.X(c, 0.48), s.X(c, 0.8)
        s.bar("ops", s.X(c, 0.04), s.X(c, 0.96), top, bottom)
        s.chip("db", xa, "중지", style="bold")
        s.msg(xa, "ops", "db", "④")
        s.bar("bk", xb - 22, s.X(c, 0.98), "WAL-G 받기")
        s.chip("st", None, "타임라인 2", shape="cyl", x0=xb - 22, x1=s.X(c, 0.98))
        s.msg(xb - 6, "st", "bk", "⑤", side="l")
        s.msg(xb + 6, "bk", "st", kind="conn")
        s.msg(xc - 6, "st", "bk", "⑥", side="l")
        s.msg(xc + 6, "bk", "st", kind="conn")
        s.bar("db", xb - 14, s.X(c, 0.98), tl, style=out)
        s.msg(xb, "bk", "db")
        s.msg(xc, "bk", "db")
        s.bar("user", s.X(c, 0.06), s.X(c, 0.94), "중단 " + ("12.0초" if c == 3 else "11.2초"), style="orange")
        return xa

    r1 = restore(3, "pitr (T2)", "타임라인 지정 없음", "타임라인 3", "bold_orange")
    x7 = s.X(4, 0.5)
    s.chip("ops", x7, "T1 전 주문", "0건", style="orange")
    s.chip("db", x7, "주문 빔", style="bold_orange")
    s.msg(x7, "ops", "db", "⑦ 조회")
    s.chip("user", x7, "새 갈래에 씀", "25초")
    r2 = restore(5, "pitr (T1)", "타임라인 2 지정", "타임라인 4", "bold_teal")
    x7b = s.X(6, 0.5)
    s.chip("ops", x7b, "사라진 것", "0건", style="teal")
    s.chip("db", x7b, "5214건", "복귀", style="bold_teal")
    s.msg(x7b, "ops", "db", "⑦", side="l")
    x8 = s.X(7, 0.5)
    s.chip("user", x8, "⑧ 성공", style="teal")
    s.chip("bk", x8, "⑨ 백업")
    s.chip("st", x8, "이력 파일", shape="cyl")
    s.msg(x8, "bk", "st")
    for x, t in [(x1, "42:42.4"), (r1, "42:58.1"), (x7, "43:18.5"), (r2, "43:47.3"), (x7b, "44:05.8")]:
        s.tick(x, t)
    s.save("cz-i-timeline-branch")


FIGS = {
    "cz-cycle": cycle,
    "cz-a-disk-loss": a_disk_loss,
    "cz-b-accidental-delete": b_accidental_delete,
    "cz-c-osd-failure": c_osd_failure,
    "cz-d-backup-block": d_backup_block,
    "cz-e-web-down": e_web_down,
    "cz-f-dbvm-down": f_dbvm_down,
    "cz-g-restore-verify": g_restore_verify,
    "cz-h-config-restore": h_config_restore,
    "cz-i-timeline-branch": i_timeline_branch,
}
