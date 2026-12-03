"""논문용 그림: 장애에서 복구까지 구성 요소가 함께 움직이는 흐름(4.10절). 접두어 cz-.

사용자 지적(2026-12-03): "각 기술 스택이 어떻게 유기적으로 동작해서 어떤 흐름으로 재난이 복구되는지 모르겠다."
→ 시나리오마다 "누가 무엇을 누구에게 넘기는가"를 스윔레인 흐름도로 그린다.

3회차 검토의 약속(docs/review/rounds/03-*.md)
- 복구 단계에는 번호를 붙이지 않는다. 칸 머리는 단계 이름 낱말 아홉 개(STEP_WORDS)로만 쓰고,
  한 시나리오에서 같은 단계가 두 번이면 괄호로 구분한다(감지(로드밸런서)·감지(알림), 검증(준비)·검증(대조)).
- 검은 원 1, 2, 3은 "복구 흐름에서 일어난 차례"다(그림 위의 '이 시나리오의 차례' 지도).
- 시나리오 이름은 흐름 글자 a~i 하나로 쓴다. 처음 a~g, 추가 h·i(밑줄).
- 값의 출처 표식은 세 가지: 이 실행에서 잰 값 = 보통 상자, 다른 실행의 값 = 시간 줄 밖 오른쪽 여백의 '참고' 상자
  (회색 글씨, † 기호, 실행 이름, 화살표 없음), 재지 않음·이 실행에 없음 = 주황 글씨 상자(화살표 없음).
- 선은 세 가지만: 진한 실선 = 데이터·요청(결과·조회 결과 이름표 포함), 회색 꺾쇠(part_v.conn) = 연결을 거는 쪽,
  점선 + ✕ = 막힌 길. 조작 화살표에는 동사 이름표(지움, 멈춤, 띄움, 넣음)를 단다. 같은 것의 상태 변화는 상자 안 "A → B".
- 점선 테두리 = 필요할 때만 있는 것(격리 VM 상자에만), 굵은 테두리 = DB 데이터, 청록 = 통과·해결, 주황 테두리 = 문제·장애.
- 칸 폭은 시간 비율이 아니다. 아래 축의 시각은 그 실행에서 잰 값(UTC)이다.

그림 이름과 근거(실행 ID는 결과 디렉터리 이름, 시각은 UTC)
- cz-cycle               공통 복구 사이클: 가로줄 × 단계 낱말 아홉 개. 칸 목록은 아래 CYCLE_* (발표 21장이 그대로 옮긴다)
- cz-a-disk-loss         docs/reports/chaos/20261201-113422-disk-loss (ansible/pitr-restore.yml)
- cz-b-accidental-delete docs/reports/chaos/20261202-021248-accidental-delete
- cz-c-osd-failure       docs/reports/storage/20261202-022518-osd-failure (알림은 alerts/20261201-124909-tuned osd-down)
- cz-d-backup-block      docs/reports/storage/20261201-111340-backup-failure (알림은 alerts/20261201-120034-baseline,
                         20261201-124909-tuned s3-block)
- cz-e-web-down          docs/reports/alerts/20261202-021711-after-fixes app-down, 실패 요청은 patch/20261202-021043-naive
- cz-f-dbvm-down         docs/reports/alerts/20261202-020041-dbvm-after-2
- cz-g-restore-verify    docs/reports/restore-verify/20261202-193044 (타이머가 04:30 KST에 시작한 실행)
- cz-h-config-restore    docs/reports/config-restore/20261203-023014-db  (추가 h, 작업 이름 시나리오 D)
- cz-i-timeline-branch   docs/reports/chaos/20261203-024158-timeline-branch (추가 i, 작업 이름 시나리오 A)
"""

from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL
from paper_parts.part_v import conn, tw
from paper_parts.part_x import TEAL, ORANGE, legend_x

# ===========================================================================
# 공통 사이클의 칸 목록(발표 21장과 한 벌). 발표 담당은 이 데이터를 그대로 옮긴다.
# ===========================================================================
# 단계 낱말 아홉 개와 그 단계가 속한 구간
STEP_WORDS = ["장애", "감지", "판단", "격리", "복원", "재생", "검증", "복귀", "사후"]
STEP_PHASE = {"장애": "장애", "감지": "감지", "판단": "감지", "격리": "복구", "복원": "복구", "재생": "복구",
              "검증": "검증", "복귀": "정상화", "사후": "정상화"}
PHASE_GROUPS = [("장애", 0, 0), ("감지", 1, 2), ("복구", 3, 5), ("검증", 6, 6), ("정상화", 7, 8)]
# 칸 이름 밑의 시나리오별 뜻(회색 두 줄까지)
CYCLE_MEANING = {
    "장애": ("고장 · 실수",), "감지": ("점검 · 알림",), "판단": ("사람",),
    "격리": ("중지 · 빼기", "사본 2개로"), "복원": ("백업 받기", "파일 되돌림"),
    "재생": ("재생 · 재기동", "재전송"), "검증": ("조회 · 대조",),
    "복귀": ("주문 성공", "서버 넣기"), "사후": ("새 백업", "결과 기록"),
}
# 흐름 글자. (글자, 한 줄 이름, 추가인가)
LETTERS = [("a", "디스크 손실", False), ("b", "주문 전체 삭제", False), ("c", "저장 디스크 1개", False),
           ("d", "저장소 차단", False), ("e", "웹 앱 정지", False), ("f", "DB 서버 정지", False),
           ("g", "매일 복구 검증", False), ("h", "설정 파일", True), ("i", "타임라인 분기", True)]
# (줄, 단계) → (하는 일, 그 일을 한 시나리오, 모양). 시나리오 글자 뒤 †는 다른 실행의 값이다.
# 사용자 줄에는 부하를 건 실행(a, b, h, i)만 넣는다. c, d, e, f는 부하가 없었다.
CYCLE_CELLS = {
    ("user", "장애"): ("주문 실패", "a h", "orange"),
    ("user", "격리"): ("주문 중단", "b i", "orange"),
    ("user", "복귀"): ("주문 성공", "a b h i", "teal"),
    ("lb", "감지"): ("상태 점검", "e h", None),
    ("lb", "격리"): ("서버 빼기", "e h", None),
    ("lb", "복귀"): ("서버 넣기", "e h", "teal"),
    ("web", "장애"): ("앱 정지", "e", "orange"),
    ("web", "재생"): ("앱 재기동", "e", None),
    ("web", "복귀"): ("응답 재개", "a b h i", "teal"),
    ("db", "장애"): ("멈춤 · 삭제", "a b f h i", "bold_orange"),
    ("db", "격리"): ("중지 · 옮김", "a b g i", "bold"),
    ("db", "재생"): ("재생 · 기동", "a b f g h i", "bold"),
    ("db", "검증"): ("대조 · 조회", "a b d g h i", None),
    ("bk", "격리"): ("삭제 건너뜀", "d", None),
    ("bk", "복원"): ("내려받기", "a b g h i", None),
    ("bk", "재생"): ("WAL 오감", "a b d g i", None),
    ("bk", "사후"): ("전체 백업", "a b d i", None),
    ("st", "장애"): ("OSD · 차단", "c d", "orange"),
    ("st", "감지"): ("down 표시", "c", None),
    ("st", "격리"): ("사본 2개로", "c", None),
    ("st", "복원"): ("백업 내줌", "a b g h i", None),
    ("st", "재생"): ("되살림", "c d", None),
    ("st", "복귀"): ("사본 3개로", "c", "teal"),
    ("obs", "감지"): ("발생 · 통지", "c† d† e f", None),
    ("obs", "복귀"): ("해소 통지", "e f", "teal"),
    ("obs", "사후"): ("판정 지표", "g", None),
    ("ops", "장애"): ("실수 대신", "b h i", "orange"),
    ("ops", "감지"): ("실패 관측", "h", None),
    ("ops", "판단"): ("사람 판단", "재지 않음", "absent"),
    ("ops", "격리"): ("자동 실행", "a b g i", None),
    ("ops", "재생"): ("재기동 명령", "c d e f h", None),
    ("ops", "검증"): ("조회 · 대조", "a b c d g h i", None),
    ("ops", "사후"): ("결과 기록", "a~i", None),
}

W = 820
REF_W = 176       # 오른쪽 여백(참고·결론) 폭

# 가로줄(위 → 아래). (키, 하는 일, 제품 이름)
LANES = [("user", "사용자", "부하 생성기"), ("lb", "로드밸런서", "HAProxy"), ("web", "웹 서버 2대", "Nginx · Flask"),
         ("db", "DB", "PostgreSQL"), ("bk", "백업 도구", "WAL-G · Restic"), ("st", "백업 저장소", "Ceph RGW · OSD"),
         ("obs", "관측 · 알림", "vmalert 등"), ("ops", "운영", "Ansible · 사람")]
LI = {k: i for i, (k, _, _) in enumerate(LANES)}

# 배치
LX = 106          # 이름 칸 폭
PX0, PX1 = 110, 812
MAP_H = 96        # 위의 '이 시나리오의 차례' 지도 높이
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


def base(step):
    """'감지(알림)' → '감지'."""
    return step.split("(")[0]


def _cyl(f, x, y, w, h, stroke, sw):
    ry = 5
    body = f"M 0 {ry} L 0 {h - ry} A {w / 2} {ry} 0 0 0 {w} {h - ry} L {w} {ry}"
    f.nodes.append({"type": "vector", "x": x, "y": y, "path": body,
                    "props": {"fill": "#ffffff", "stroke": stroke, "strokeWeight": sw}})
    f.nodes.append({"type": "ellipse", "x": x, "y": y, "width": w, "height": 2 * ry,
                    "props": {"fill": "#ffffff", "stroke": stroke, "strokeWeight": sw}})


def order_dot(f, x, y, n):
    """검은 원 숫자: 복구 흐름에서 일어난 차례."""
    f.dot(x, y, r=8, sw=1.0, fill=INK)
    f.text(x, y + 4.2, str(n), size=12, fill="#ffffff")


def letters(f, x, y, who, anchor="middle", size=12):
    """시나리오 글자들을 하나씩 그린다. 추가 글자(h, i)에는 밑줄, †는 회색. '재지 않음' 같은 글은 그대로."""
    toks = who.split()
    if not all(len(t.rstrip("†")) == 1 or t == "a~i" for t in toks):
        f.text(x, y, who, size=size, fill=ORANGE if "않음" in who else GREY, anchor=anchor)
        return
    gap = 5
    widths = [0.85 * est(t.rstrip("†"), size) + (0.85 * est("†", size) if t.endswith("†") else 0) for t in toks]
    total = sum(widths) + gap * (len(toks) - 1)
    cx = x - total / 2 if anchor == "middle" else x
    for t, w in zip(toks, widths):
        core = t.rstrip("†")
        f.text(cx, y, core, size=size, fill=GREY, anchor="start")
        if core in ("h", "i"):
            f.line(cx - 0.5, y + 3, cx + 0.85 * est(core, size) + 0.5, y + 3, sw=1.0, stroke=GREY)
        if t.endswith("†"):
            f.text(cx + 0.85 * est(core, size), y, "†", size=size, fill=GREY, anchor="start")
        cx += w + gap


def legend_z(f, x, y, items):
    """범례 한 줄. legend_x의 종류에 더해 absent(재지 않음), ref(다른 실행), order(검은 원), fill(지난 단계)."""
    for kind, text in items:
        color = INK
        if kind == "absent":
            f.rect(x, y - 11, 22, 13, rx=0, sw=1.0, stroke=ORANGE)
            color = ORANGE
        elif kind == "ref":
            f.rect(x, y - 11, 22, 13, rx=0, sw=0.8, stroke=GREY)
            f.text(x + 11, y, "†", size=12, fill=GREY)
            color = GREY
        elif kind == "order":
            order_dot(f, x + 10, y - 4, 1)
        elif kind == "fill":
            f.rect(x, y - 11, 22, 13, rx=0, sw=1.0, fill=FILL)
        elif kind == "text":
            f.text(x, y, text, size=12, anchor="start", fill=GREY)
            x += tw(text, 12) + 22
            continue
        elif kind == "uline":
            f.text(x + 8, y, "h", size=12, anchor="start")
            f.line(x + 7.5, y + 3, x + 15.5, y + 3, sw=1.0)
        else:
            legend_x(f, x, y, [(kind, text)])
            x += 30 + tw(text, 12) + 22
            continue
        f.text(x + 30, y, text, size=12, anchor="start", fill=color)
        x += 30 + tw(text, 12) + 22


class Swim:
    """스윔레인 흐름도 한 장.

    cols: [(단계 낱말들, 폭 비율, 아랫줄)] — 실제로 일어난 순서. 단계 낱말은 STEP_WORDS 중 하나이고 괄호 덧말을 붙일 수 있다.
          아랫줄은 그 칸의 덧말(1차, 재기동 등). 감지 칸에는 출처(이 실행 / †다른 실행 / 없음)를 적는다.
    order: 이 시나리오가 실제로 지난 단계 낱말의 차례(위의 지도). reason: {(앞, 뒤 차례 번호): 이유 꼬리표}.
    right: 오른쪽 여백의 머리("참고" 또는 "결론"). None이면 여백이 없다.
    extra_head: 지도와 칸 머리 사이에 더 둘 높이(그 자리에 그릴 함수는 head_fn).
    """

    def __init__(self, cols, tag, run, hour, order, reason=None, right=None, extra_head=0, head_fn=None):
        self.right = right
        self.f = f = Fig(W + (REF_W if right else 0), 640)
        for steps, _, _ in cols:
            for s in steps:
                assert base(s) in STEP_WORDS, s
        for s in order:
            assert s in STEP_WORDS, s
        self.head = MAP_H + extra_head
        self.top = self.head + 56
        total = sum(c[1] for c in cols)
        x, self.cols = PX0, []
        for steps, wgt, suf in cols:
            ww = (PX1 - PX0) * wgt / total
            self.cols.append((x, x + ww))
            x += ww
        self.chips = {k: [] for k in LI}
        self.vsegs, self.boxes = [], []   # 겹침 검사용: 세로 화살표, 이름표·글 상자
        self.bottom = self.top + len(LANES) * LH
        self.axis = self.bottom + 18
        self.route_y = []
        self._map(order, reason or {})
        if head_fn:
            head_fn(self, MAP_H, extra_head)
        hd = self.head
        # 줄 경계(회색 가는 실선)
        for i in range(len(LANES) + 1):
            y = self.top + i * LH
            f.line(0, y, PX1, y, sw=0.5, stroke=GREY)
        # 칸 경계와 머리
        for (x0, x1), (steps, _, suf) in zip(self.cols, cols):
            f.line(x0, hd + 6, x0, self.axis, sw=0.5, stroke=GREY)
            head = " · ".join(steps) if steps else "평상시"
            f.text((x0 + x1) / 2, hd + 24, head, size=13)
            if suf:
                color = ORANGE if suf.startswith(("없음", "재지 않음")) else GREY
                f.text((x0 + x1) / 2, hd + 44, suf, size=12, fill=color)
        f.line(PX1, hd + 6, PX1, self.axis, sw=0.5, stroke=GREY)
        # 왼쪽 위: 시나리오 구분과 시간 방향
        f.text(8, hd + 24, tag, size=12, anchor="start", fill=GREY)
        if tag.startswith("추가"):
            f.line(8, hd + 27, 8 + est(tag), hd + 27, sw=1.0, stroke=GREY)
        f.text(8, hd + 44, "시간 →", size=12, anchor="start", fill=GREY)
        # 오른쪽 여백
        if right:
            rx0 = PX1 + 8
            f.text(rx0 + (REF_W - 12) / 2, hd + 24, right, size=13, fill=GREY)
            sub = {"참고": "다른 실행의 값", "결론": "이 그림의 결론", "꼬리표": "번호는 그림 안 표시"}[right]
            f.text(rx0 + (REF_W - 12) / 2, hd + 44, sub, size=12, fill=GREY)
        # 줄 이름
        for i, (_, a, b) in enumerate(LANES):
            cy = self.Y(i)
            f.text(LX / 2, cy - 3, a, size=13)
            f.text(LX / 2, cy + 14, b, size=12, fill=GREY)
        # 시간 축
        f.line(PX0, self.axis, PX1, self.axis, sw=1.0)
        f.text(8, self.axis + 5, f"시각 (UTC {hour})", size=12, anchor="start")
        f.text(8, self.axis + 23, run, size=12, anchor="start", fill=GREY)

    # --- 위의 지도: 이 시나리오의 차례 ------------------------------------
    def _map(self, order, reason):
        f = self.f
        gap = 10
        bw = (PX1 - PX0 - gap * 8) / 9
        y0, bh = 34, 24
        f.text(8, y0 + 8, "이 시나리오의", size=12, anchor="start", fill=GREY)
        f.text(8, y0 + 24, "차례", size=12, anchor="start", fill=GREY)
        bx = {w: PX0 + i * (bw + gap) for i, w in enumerate(STEP_WORDS)}
        visits = {}
        for k, w in enumerate(order, 1):
            visits.setdefault(w, []).append(k)
        for w in STEP_WORDS:
            x = bx[w]
            on = w in visits
            f.rect(x, y0, bw, bh, rx=0, sw=1.0, stroke=INK if on else GREY, fill=FILL if on else "#ffffff")
            ks = visits.get(w, [])
            content = est(w) + 2 + sum(2 + (20 if k >= 10 else 16) for k in ks)
            tx = x + bw / 2 - content / 2
            f.text(tx, y0 + 16.5, w, size=12, fill=INK if on else GREY, anchor="start")
            cx = tx + est(w) + 4
            for k in ks:
                r = 10 if k >= 10 else 8
                f.rect(cx, y0 + bh / 2 - 8, 2 * r, 16, rx=8, sw=1.0, fill=INK)
                f.text(cx + r, y0 + bh / 2 + 4.2, str(k), size=12, fill="#ffffff")
                cx += 2 * r + 2
        # 차례 화살표: 바로 옆 칸은 틈에, 건너뛰면 위로, 거꾸로 가면 아래로 돌아간다.
        above, below = [], []
        for k in range(len(order) - 1):
            a, b = STEP_WORDS.index(order[k]), STEP_WORDS.index(order[k + 1])
            xa, xb = bx[order[k]], bx[order[k + 1]]
            if b == a + 1:
                f._path([(xa + bw, y0 + bh / 2), (xb, y0 + bh / 2)], False, 1.0, INK, arrow=True)
            elif b > a:
                lvl = sum(1 for (p, q) in above if p < b and a < q)
                above.append((a, b))
                yy = y0 - 6 - lvl * 6
                f._path([(xa + bw * 0.7, y0), (xa + bw * 0.7, yy), (xb + bw * 0.3, yy), (xb + bw * 0.3, y0)],
                        False, 1.0, INK, arrow=True)
            else:
                lvl = sum(1 for (p, q) in below if p < a and b < q)
                below.append((b, a))
                yy = y0 + bh + 7 + lvl * 7
                f._path([(xa + bw * 0.3, y0 + bh), (xa + bw * 0.3, yy), (xb + bw * 0.7, yy), (xb + bw * 0.7, y0 + bh)],
                        False, 1.0, INK, arrow=True)
                why = reason.get((k + 1, k + 2))
                if why:
                    f.text((xa + xb + bw) / 2, yy + 17, why, size=12, fill=GREY)

    # --- 좌표 -----------------------------------------------------------
    def X(self, c, frac):
        x0, x1 = self.cols[c]
        return x0 + (x1 - x0) * frac

    def Y(self, lane):
        i = LI[lane] if isinstance(lane, str) else lane
        return self.top + i * LH + LH / 2

    # --- 상자 -----------------------------------------------------------
    def chip(self, lane, x, top, bottom=None, style=None, shape="node", x0=None, x1=None, sub_orange=False):
        """줄 안의 상자. style: None, teal, orange, bold, bold_orange, bold_teal, dash, dash_teal, absent.
        absent는 재지 않음·이 실행에 없음(주황 글씨, 화살표를 잇지 않는다). sub_orange는 아랫줄만 주황(시각을 재지 않음)."""
        f = self.f
        h = CH2 if bottom else CH1
        if x0 is None:
            w = cw(top, bottom)
            x0, x1 = x - w / 2, x + w / 2
        cy = self.Y(lane)
        y0 = cy - h / 2
        stroke, sw, dashed, color = INK, 1.0, False, INK
        if style in ("teal", "bold_teal", "dash_teal"):
            stroke, sw = TEAL, 1.6
        if style in ("orange", "bold_orange"):
            stroke, sw = ORANGE, 1.6
        if style in ("bold", "bold_orange", "bold_teal"):
            sw = 2.6
        if style in ("dash", "dash_teal"):
            dashed = True
        if style == "absent":
            stroke, color = ORANGE, ORANGE
        if shape == "cyl":
            _cyl(f, x0, y0 - 3, x1 - x0, h + 6, stroke, sw)
            cy += 2
        else:
            f.rect(x0, y0, x1 - x0, h, rx=0, sw=sw, stroke=stroke, dashed=dashed)
        if bottom:
            f.text((x0 + x1) / 2, cy - 3, top, size=12, fill=color)
            f.text((x0 + x1) / 2, cy + 13, bottom, size=12,
                   fill=ORANGE if (style == "absent" or sub_orange) else GREY)
        else:
            f.text((x0 + x1) / 2, cy + 4.5, top, size=12, fill=color)
        self.chips[lane].append((x0, x1, y0, y0 + h))
        return x0, x1

    def bar(self, lane, x0, x1, top, bottom=None, style=None, sub_orange=False):
        """시간 폭이 있는 상자(예: 주문이 실패한 구간)."""
        return self.chip(lane, None, top, bottom, style, x0=x0, x1=x1, sub_orange=sub_orange)

    def note(self, lane, x, text, color=GREY):
        """줄 안의 글(상자 없음). 칸 경계선이 글을 지나지 않게 흰 바탕을 깐다."""
        w = est(text) + 8
        y = self.Y(lane)
        self.f.rect(x - w / 2, y - 10, w, 20, rx=0, sw=0, stroke="none")
        self.f.text(x, y + 4.5, text, size=12, fill=color)
        self.boxes.append(("글 " + text, x - w / 2, x + w / 2, y - 10, y + 10))

    def ref(self, lane, lines, dy=0, color=GREY):
        """오른쪽 여백의 '참고' 상자: 다른 실행의 값. 회색 글씨, 화살표 없음.
        lines의 항목이 ("orange", 글)이면 그 줄만 주황(안 해 봄)."""
        f = self.f
        x0, w = PX1 + 8, REF_W - 14
        h = 10 + 16 * len(lines)
        y0 = self.Y(lane) - h / 2 + dy
        f.rect(x0, y0, w, h, rx=0, sw=0.8, stroke=GREY)
        for i, s in enumerate(lines):
            if isinstance(s, tuple):
                c, s = (ORANGE if s[0] == "orange" else INK), s[1]
            else:
                c = GREY if s.startswith(("†", "   ", "근거", "recovery_")) else color
            f.text(x0 + 8, y0 + 20 + 16 * i, s, size=12, anchor="start", fill=c)

    def _edge(self, lane, x, side):
        for x0, x1, y0, y1 in self.chips[lane]:
            if x0 - 0.5 <= x <= x1 + 0.5:
                return y0 if side == "top" else y1
        return self.Y(lane) + (-12 if side == "top" else 12)

    def _chip_at(self, lane, x):
        return next(c for c in self.chips[lane] if c[0] - 0.5 <= x <= c[1] + 0.5)

    # --- 화살표 ---------------------------------------------------------
    def msg(self, x, a, b, label=None, kind="data", side="r", gap=None):
        """세로 화살표. a 줄에서 b 줄로. kind: data, conn, blocked. 이름표는 a 바로 옆의 줄 경계에 얹는다."""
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
        elif kind == "conn":
            conn(f, pts)
        elif kind == "blocked":
            end = y2 - 7 if down else y2 + 7
            f._path([(x, y1), (x, end)], True, 1.0, INK, arrow=False)
            f.cross(x, end, r=5)
        if label:
            if gap is None:
                gap = ia + 1 if down else ia
            by = self.top + gap * LH
            w = est(label)
            cx = x + 6 + w / 2 if side == "r" else x - 6 - w / 2
            f.label(cx, by + 4, label, size=12)
            self.boxes.append(("이름표 " + label, cx - w / 2 - 3, cx + w / 2 + 3, by - 8, by + 9, x))

    def route(self, lane, xa, xb):
        """같은 줄의 실제 경로(예: 스크립트 → 플레이북). 사이에 있는 상자 밑으로 돌아간다."""
        a, b = self._chip_at(lane, xa), self._chip_at(lane, xb)
        yb = self.Y(lane) + LH / 2 - 5
        sx, ex = a[1] - 8, b[0] + 10
        self.f._path([(sx, a[3]), (sx, yb), (ex, yb), (ex, b[3])], False, 1.0, INK, arrow=True)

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

    def save(self, name, inset=None):
        """inset(s, y)는 축 아래에 덧그림(예: 시간축 확대)을 그리고 쓴 높이를 돌려준다."""
        self.check(name)
        f = self.f
        y = self.axis + 54
        if inset:
            y += inset(self, y - 14)
        legend_z(f, 20, y, [("solid", "데이터 · 요청 · 결과"), ("conn", "연결을 거는 쪽"), ("blocked", "막힌 길"),
                            ("boldbox", "DB 데이터"), ("dashbox", "필요할 때만 있는 VM")])
        legend_z(f, 20, y + 22, [("teal", "통과 · 해결"), ("orange", "문제 · 장애"),
                                 ("absent", "재지 않음 · 이 실행에 없음"), ("ref", "다른 실행의 값")])
        legend_z(f, 20, y + 44, [("fill", "이 시나리오가 지난 단계"), ("order", "일어난 차례"),
                                 ("text", "칸 폭은 시간 비율이 아님 · 축의 시각만 실측")])
        f.h = y + 56
        f.save(name)


# ---------------------------------------------------------------------------
# 공통 복구 사이클: 가로줄 × 단계 낱말
# ---------------------------------------------------------------------------
def cycle():
    f = Fig(W, 760)
    c0, w9 = PX0, (PX1 - PX0) / 9
    top = 122
    rh = 50
    # 구간 머리
    for name, a, b in PHASE_GROUPS:
        xa, xb = c0 + a * w9 + 3, c0 + (b + 1) * w9 - 3
        f.line(xa, 22, xb, 22, sw=1.0, stroke=GREY)
        f.line(xa, 22, xa, 28, sw=1.0, stroke=GREY)
        f.line(xb, 22, xb, 28, sw=1.0, stroke=GREY)
        f.text((xa + xb) / 2, 16, name, size=12, fill=GREY)
    # 단계 이름(번호 없음)과 공통 틀의 차례 화살표, 시나리오별 뜻
    for i, name in enumerate(STEP_WORDS):
        cx = c0 + i * w9 + w9 / 2
        f.text(cx, 52, name, size=13)
        for j, s in enumerate(CYCLE_MEANING[name]):
            f.text(cx, 76 + j * 17, s, size=12, fill=GREY)
        if i:
            f._path([(cx - w9 + 22, 47), (cx - 22, 47)], False, 1.0, INK, arrow=True)
    f.text(8, 52, "단계", size=12, anchor="start", fill=GREY)
    f.text(8, 76, "시나리오별 뜻", size=12, anchor="start", fill=GREY)
    # 줄
    for r, (key, a, b) in enumerate(LANES):
        y = top + r * rh
        f.line(0, y, PX1, y, sw=0.5, stroke=GREY)
        f.text(LX / 2, y + rh / 2 - 3, a, size=13)
        f.text(LX / 2, y + rh / 2 + 14, b, size=12, fill=GREY)
        for i, name in enumerate(STEP_WORDS):
            cell = CYCLE_CELLS.get((key, name))
            if not cell:
                continue
            text, who, style = cell
            x0 = c0 + i * w9 + 3
            w = w9 - 6
            y0 = y + (rh - CH2) / 2
            stroke, sw, color = INK, 1.0, INK
            if style == "teal":
                stroke, sw = TEAL, 1.6
            if style in ("orange", "bold_orange"):
                stroke, sw = ORANGE, 1.6
            if style in ("bold", "bold_orange"):
                sw = 2.6
            if style == "absent":
                stroke, color = ORANGE, ORANGE
            f.rect(x0, y0, w, CH2, rx=0, sw=sw, stroke=stroke)
            f.text(x0 + w / 2, y0 + 15, text, size=12, fill=color)
            letters(f, x0 + w / 2, y0 + 31, who)
    yb = top + len(LANES) * rh
    f.line(0, yb, PX1, yb, sw=0.5, stroke=GREY)
    for i in range(10):
        x = c0 + i * w9
        f.line(x, 30, x, yb, sw=0.5, stroke=GREY)
    # 글자 범례 띠
    y = yb + 30
    f.text(20, y, "칸 위 글: 그 단계에서 그 구성 요소가 하는 일 · 칸 아래 회색 글자: 그 일을 한 시나리오",
           size=12, anchor="start", fill=GREY)
    y += 26
    f.rect(14, y - 18, 792, 52, rx=0, sw=0.8, stroke=GREY)

    def band(x, y, items, head):
        f.text(x, y, head, size=12, anchor="start", fill=GREY)
        x += est(head) + 8
        for k, (ch, name, add) in enumerate(items):
            f.text(x, y, ch, size=12, anchor="start")
            if add:
                f.line(x - 0.5, y + 3, x + est(ch) + 0.5, y + 3, sw=1.0)
            x += est(ch) + 5
            f.text(x, y, name, size=12, anchor="start")
            x += est(name) + (14 if k < len(items) - 1 else 0)
            if k < len(items) - 1:
                f.text(x - 9, y, "·", size=12, fill=GREY)
        return x
    first = [t for t in LETTERS if not t[2]]
    band(24, y, first[:4], "처음:")
    x = band(24, y + 22, first[4:], "      ")
    f.text(x + 14, y + 22, "|", size=12, anchor="start", fill=GREY)
    band(x + 30, y + 22, [t for t in LETTERS if t[2]], "추가:")
    y += 58
    legend_z(f, 20, y, [("solid", "공통 틀의 차례"), ("boldbox", "DB 데이터"), ("teal", "복귀 · 통과"),
                        ("orange", "장애 · 문제")])
    legend_z(f, 20, y + 22, [("absent", "재지 않음"), ("ref", "† 다른 실행의 값"), ("uline", "밑줄 글자 = 추가 시나리오")])
    f.h = y + 34
    f.save("cz-cycle")


# ---------------------------------------------------------------------------
# 평상시 칸: 주문이 DB에 쓰이고 WAL이 저장소로 가는 길(여러 그림에서 같게)
# ---------------------------------------------------------------------------
def normal_path(s, c, via_lb=True, frac=0.5, user=True, st_text=("pg-backups", "S3 :8080")):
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
        s.chip("db", x, "주문 표", ":5432", style="bold")
        s.msg(x, "web", "db", "INSERT")
    else:
        s.chip("db", x, "주문 표", style="bold")
    s.chip("bk", x, "wal-push")
    s.msg(x, "db", "bk", "WAL")
    s.chip("st", x, *st_text, shape="cyl")
    s.msg(x, "bk", "st", "10초마다")
    return x


def judge(s, x, obs=None):
    """감지·판단 칸에서 일어나지 않은 자리: 알림 자리(obs)와 사람 판단. 주황 글씨, 화살표 없음."""
    if obs:
        s.chip("obs", x, *obs, style="absent")
    s.chip("ops", x, "판단 자리", "재지 않음", style="absent")


def pitr_cells(s, c, ops_text, prep, fetch, replay, prep_db, replay_db):
    """복구 칸(격리 · 복원 · 재생): Ansible pitr-restore.yml이 DB 서버에서 차례로 실행한다."""
    x4, x5, x6 = s.X(c, 0.12), s.X(c, 0.41), s.X(c, 0.82)
    s.bar("ops", s.X(c, 0.03), s.X(c, 0.97), ops_text)
    s.chip("db", x4, prep_db, prep, style="bold")
    s.msg(x4, "ops", "db", "멈춤 · 옮김")
    s.chip("bk", x5, "backup-fetch", fetch)
    s.chip("st", x5, "전체 백업", "S3 :8080", shape="cyl")
    s.msg(x5 - 7, "st", "bk", "백업", side="l")
    s.msg(x5 + 7, "bk", "st", "연결", kind="conn")
    s.chip("db", x5, "파일 풀기", style="bold")
    s.msg(x5, "bk", "db")
    s.chip("bk", x6, "wal-fetch")
    s.chip("st", x6, "WAL", shape="cyl")
    s.msg(x6 - 7, "st", "bk", "WAL", side="l")
    s.msg(x6 + 7, "bk", "st", "연결", kind="conn")
    s.chip("db", x6, replay_db, replay, style="bold")
    s.msg(x6, "bk", "db")
    return x4


PITR_ORDER = ["장애", "격리", "복원", "재생", "복귀", "검증", "사후"]
PITR_REASON = {(5, 6): "자동 복구라 복귀가 검증보다 먼저"}


def pitr_figure(name, run, hour, widths, fault, after, ticks, inset=None):
    """(a)(b) 공통: 평상시 → 장애 → (감지·판단 없음) → 격리·복원·재생 → 복귀 → 검증 → 사후.
    자동 복구라 DB가 쓰기 가능해지자 주문이 먼저 돌아오고(복귀), 플레이북의 상태 조회(검증)와 전체 백업(사후)이 뒤따랐다."""
    heads = [((), ""), (("장애",), ""), (("감지", "판단"), "없음 (이 실행)"), (("격리", "복원", "재생"), "플레이북"),
             (("복귀",), ""), (("검증",), ""), (("사후",), "")]
    s = Swim([(st, w, suf) for (st, suf), w in zip(heads, widths)], "처음", run, hour, PITR_ORDER, PITR_REASON)
    xs = {"normal": normal_path(s, 0, via_lb=False)}
    s.note("lb", s.X(3, 0.45), "부하는 웹 서버로 바로 (로드밸런서 안 거침)")
    xs["fault"] = fault(s, s.X(1, 0.5))
    judge(s, s.X(2, 0.5), after["obs"])
    xs["pitr"] = pitr_cells(s, 3, *after["pitr"])
    s.route("ops", xs["fault"], s.X(3, 0.05))
    # 복귀
    x8 = s.X(4, 0.5)
    ux0, _ = s.chip("user", x8, "주문 성공", after["back"], style="teal")
    s.bar("user", after["bar_from"](s), ux0 - 5, *after["bar"], style="orange")
    s.chip("web", x8, "Flask")
    s.msg(x8, "user", "web", "주문")
    s.bar("db", s.X(4, 0.08), s.X(5, 0.95), after["tl"], after["count"], style="bold_teal")
    s.msg(x8, "web", "db", "INSERT")
    xs["back"] = x8
    # 검증: 플레이북의 상태 조회
    x7 = s.X(5, 0.5)
    s.chip("ops", x7, "조회")
    s.msg(x7, "ops", "db", "상태 조회", side="l")
    # 사후: 새 타임라인에서 전체 백업, 결과 기록
    x9 = s.X(6, 0.5)
    s.chip("ops", x9, "플레이북")
    s.bar("bk", s.X(6, 0.03), s.X(6, 0.97), "전체 백업", after["full"])
    s.msg(x9 - 18, "ops", "bk", "띄움")
    s.chip("st", x9 + 12, "백업", shape="cyl")
    s.msg(x9 + 12, "bk", "st")
    s.chip("user", s.X(6, 0.5), *after["loss"], style=after["loss_style"])
    xs["end"] = x9 + 12
    for key, t in ticks:
        s.tick(xs[key], t)
    s.save(name, inset)


# ---------------------------------------------------------------------------
# (a) 데이터 디스크 손실 → 최신 시점 복구
# ---------------------------------------------------------------------------
def a_disk_loss():
    def fault(s, x):
        s.chip("ops", x, "스크립트")
        s.chip("db", x, "디스크 삭제", style="bold_orange")
        s.msg(x, "ops", "db", "멈춤 · 지움", gap=6)
        s.chip("web", x, "연결 실패", style="orange")
        s.msg(x, "web", "db", kind="blocked")
        return x
    pitr_figure("cz-a-disk-loss", "20261201-113422", "11시", [92, 74, 100, 240, 64, 60, 72], fault, {
        "obs": ("PostgresDown 자리", "이 실행에 없음"),
        "pitr": ("pitr-restore.yml (+0.3초 시작)", "3.5초", "6.7초", "4.2초", "빈 디스크", "재생 · 승격"),
        "back": "+13.6초", "bar": ("주문 실패 13.5초 (첫 실패 +0.2초)",), "bar_from": lambda s: s.X(1, 0.1),
        "tl": "타임라인 15 → 16", "count": "6119건", "full": "5.7초",
        "loss": ("손실 21건", "RPO 4.0초"), "loss_style": "orange",
    }, [("normal", "34:24.1"), ("fault", "35:21.7"), ("pitr", "35:22.0"), ("back", "35:35.4"), ("end", "35:43.1")])


# ---------------------------------------------------------------------------
# (b) 사람이 주문 전부 삭제 → 삭제 직전 시점 복구
# ---------------------------------------------------------------------------
def b_zoom(s, y):
    """장애 칸 확대: 주입 명령 시작(DB 서버 date) → T(같은 접속의 clock_timestamp) → DELETE 커밋(기록 안 함).
    근거: chaos/run-scenario.sh 59~68행. report.md의 '02:14:05.672 복구 플레이북 시작'은 호스트 시계(chaos/analyze.py의
    t_recover_start, SSH가 돌아온 뒤)로, 밀리초 자리까지 T와 같을 뿐 다른 시계의 값이다."""
    f = s.f
    f.text(20, y + 10, "장애 칸 확대 (02:14 뒤의 초, DB 서버 시계)", size=12, anchor="start", fill=GREY)
    x0, x1 = 150, 520
    ly = y + 72

    def tx(t):
        return x0 + (t - 5.60) / 0.12 * (x1 - x0)
    f.line(x0, ly, x1, ly, sw=1.0)
    for t in (5.60, 5.65, 5.70):
        f.line(tx(t), ly, tx(t), ly + 4, sw=1.0)
        f.text(tx(t), ly + 17, f"{t:05.2f}", size=12, fill=GREY)
    for t, a, b, anchor in ((5.621, "주입 명령 시작 05.621", "DB 서버 date", "end"),
                            (5.672, "T 05.672", "같은 접속, DELETE 바로 앞", "start")):
        f.dot(tx(t), ly, r=4.5, sw=1.0, fill=INK)
        f.line(tx(t), ly - 5, tx(t), ly - 30, sw=0.8, stroke=GREY)
        for text, yy, color in ((a, ly - 34, INK), (b, ly - 18, GREY)):
            xx = tx(t) - 6 - tw(text, 12) if anchor == "end" else tx(t) + 6
            f.text(xx, yy, text, size=12, anchor="start", fill=color)
    # DELETE 커밋: T 뒤 어딘가(시각을 기록하지 않았다)
    bx0, bx1 = tx(5.672) + 8, x1 + 30
    f.line(bx0, ly + 24, bx1, ly + 24, sw=1.2, stroke=ORANGE)
    f.line(bx0, ly + 19, bx0, ly + 29, sw=1.2, stroke=ORANGE)
    f.text(bx0, ly + 42, "DELETE 커밋: 이 사이 어딘가 (시각 기록 안 함)", size=12, anchor="start", fill=ORANGE)
    f.text(600, ly - 30, "T까지 재생하면", size=12, anchor="start")
    f.text(600, ly - 13, "T 뒤에 커밋된 DELETE는", size=12, anchor="start")
    f.text(600, ly + 4, "적용되지 않는다", size=12, anchor="start")
    return 126


def b_accidental_delete():
    def fault(s, x):
        s.chip("ops", x, "T 기록 · 삭제", style="orange")
        s.chip("db", x, "주문 전부 삭제", style="bold_orange")
        s.msg(x, "ops", "db", "지움 (DELETE)", gap=6)
        s.chip("user", x, "계속 성공", "빈 표에 쓰임")
        return x
    pitr_figure("cz-b-accidental-delete", "20261202-021248", "02시", [90, 96, 96, 236, 64, 56, 64], fault, {
        "obs": ("맞는 규칙 없음", "알림 없음"),
        "pitr": ("pitr-restore.yml (목표 T)", "3.5초", "5.3초", "5.4초", "옆으로 옮김", "T까지 재생"),
        "back": "+14.4초", "bar": ("주문 실패 12.4초", "복구가 DB를 멈춘 때부터"), "bar_from": lambda s: s.X(3, 0.03),
        "tl": "타임라인 1 → 2", "count": "3738건", "full": "3.2초",
        "loss": ("손실 0건", "380건 중"), "loss_style": "teal",
    }, [("fault", "14:05.6"), ("pitr", "14:05.7"), ("back", "14:20.0"), ("end", "14:24.1")], inset=b_zoom)


# ---------------------------------------------------------------------------
# (c) 저장 디스크(OSD) 1개 장애 → 사본 2개로 계속
# ---------------------------------------------------------------------------
def c_osd_failure():
    cols = [((), 92, ""), (("장애",), 80, ""), (("감지", "판단"), 120, "알림 †다른 실행"),
            (("격리",), 100, "사본 2개로"), (("검증",), 156, "2/3 상태"), (("재생",), 70, "재기동"), (("복귀",), 84, "")]
    s = Swim(cols, "처음", "20261202-022518", "02시", ["장애", "감지", "격리", "검증", "재생", "복귀"],
             {(4, 5): "검증 통과 뒤 재기동"}, right="참고")
    s.note("user", s.X(3, 0.5), "이 실행은 부하 없음 (주문 영향은 재지 않음)", color=ORANGE)
    normal_path(s, 0, user=False, st_text=("OSD 3개", "3중 복제"))
    x1 = s.X(1, 0.5)
    s.chip("ops", x1, "스크립트")
    s.chip("st", x1, "osd.1", "up → down", style="orange")
    s.msg(x1, "ops", "st", "멈춤 (kill -9)")
    x2 = s.X(2, 0.5)
    s.chip("st", x2, "down 표시", "+0.8초")
    judge(s, x2, ("CephOsdDown", "이 실행에서 재지 않음"))
    s.ref("obs", ["† CephOsdDown 81.2초", "CephNotHealthy는 억제", "튜닝 뒤 실행", "20261201-124909-tuned"])
    x4 = s.X(3, 0.5)
    s.chip("st", x4, "사본 3 → 2개", "HEALTH_WARN")
    xa, xb = s.X(4, 0.24), s.X(4, 0.74)
    s.chip("ops", xa, "systemctl")
    s.bar("bk", s.X(4, 0.04), s.X(4, 0.96), "변경분 · 파일 백업", "종료 코드 0")
    s.msg(xa, "ops", "bk", "띄움 (백업 2건)")
    s.chip("st", xb, "2/3로 받음", style="teal")
    s.msg(xb, "bk", "st", "저장 :8080")
    s.chip("ops", xb, "복구 검증", "통과", style="teal")
    s.route("ops", x1, xa)
    x6 = s.X(5, 0.5)
    s.chip("ops", x6, "reload")
    s.chip("st", x6, "osd.1", "down → up")
    s.msg(x6, "ops", "st", "띄움")
    s.route("ops", xb, x6)
    x8 = s.X(6, 0.5)
    s.chip("st", x8, "WARN → OK", "+12.3초", style="teal")
    for x, t in [(x1, "25:21.8"), (x2, "25:22.7"), (xa, "26:37"), (xb, "27:47.3"), (x6, "27:49.1"),
                 (x8, "28:01.4")]:
        s.tick(x, t)
    s.save("cz-c-osd-failure")


# ---------------------------------------------------------------------------
# (d) 백업 저장소 차단 → 실패 감지·WAL 쌓임 → 해제 뒤 밀린 WAL 업로드
# ---------------------------------------------------------------------------
def d_backup_block():
    cols = [((), 88, ""), (("장애",), 132, ""), (("감지", "판단"), 104, "알림 †다른 실행"),
            (("격리",), 84, "지우지 않음"), (("재생",), 140, "재전송"), (("검증",), 70, ""), (("사후",), 84, "")]
    s = Swim(cols, "처음", "20261201-111340", "11시", ["장애", "감지", "격리", "재생", "검증", "사후"],
             right="참고")
    s.note("user", s.X(3, 0.9), "이 실행은 부하 없음 (주문 하나만 넣음, 서비스 영향은 재지 않음)", color=ORANGE)
    normal_path(s, 0, user=False, st_text=("RGW", "S3 :8080"))
    x1a, x1b = s.X(1, 0.22), s.X(1, 0.78)
    s.chip("ops", x1a, "스크립트")
    s.chip("st", x1a, "ufw 거부", style="orange")
    s.msg(x1a, "ops", "st", "넣음 (규칙)")
    s.chip("db", x1b, "보관 대기", "0 → 2개", style="bold_orange")
    s.chip("bk", x1b, "백업 실패", "124 · 1", style="orange")
    s.msg(x1b, "db", "bk", "WAL")
    s.msg(x1b, "bk", "st", kind="blocked")
    x2 = s.X(2, 0.5)
    s.chip("bk", x2, "결과 JSON", "종료 코드 기록")
    judge(s, x2, ("BackupFailed 등", "이 실행에서 재지 않음"))
    s.ref("obs", ["† WalArchiveStuck", "기준선 195.7초", "튜닝 뒤 180.4초", "† BackupFailed",
                  "기준선 430.6초", "튜닝 뒤 415.3초", "20261201-120034-baseline", "20261201-124909-tuned"], dy=-30)
    x4 = s.X(3, 0.5)
    s.chip("bk", x4, "삭제 건너뜀", "목록 그대로", style="teal")
    x6a, x6b = s.X(4, 0.22), s.X(4, 0.74)
    s.chip("ops", x6a, "스크립트")
    s.chip("st", x6a, "ufw 거부", "있음 → 없음")
    s.msg(x6a, "ops", "st", "지움 (규칙)")
    s.route("ops", x1a, x6a)
    s.chip("bk", x6b, "보관기 재시도")
    s.chip("st", x6b, "밀린 WAL", shape="cyl")
    s.msg(x6b, "bk", "st", "올림 :8080")
    x7 = s.X(5, 0.5)
    s.chip("ops", x7, "psql")
    s.chip("db", x7, "대기 2 → 0개", "+99.8초", style="bold_teal")
    s.msg(x7, "ops", "db", "조회")
    x9 = s.X(6, 0.5)
    s.chip("ops", x9, "재실행")
    s.chip("bk", x9, "종료 코드 0", style="teal")
    s.msg(x9 - 16, "ops", "bk", "띄움")
    s.chip("st", x9 + 14, "새 백업", shape="cyl")
    s.msg(x9 + 14, "bk", "st")
    for x, t in [(x1a, "13:42"), (x1b, "13:55 · 18:42"), (x6a, "약 19:51"), (x7, "약 21:31"), (x9, "21:36")]:
        s.tick(x, t)
    s.save("cz-d-backup-block")


# ---------------------------------------------------------------------------
# (e) 웹 서버 한 대의 앱 정지 → 로드밸런서가 빼고 → 복귀
# ---------------------------------------------------------------------------
def e_web_down():
    cols = [((), 80, ""), (("장애",), 80, ""), (("감지(로드밸런서)",), 112, "빠진 시각 재지 않음"),
            (("격리",), 128, "서버 빼기"), (("감지(알림)", "판단"), 150, "알림 이 실행"), (("재생",), 78, "재기동"),
            (("복귀",), 86, "")]
    s = Swim(cols, "처음", "20261202-021711", "02시", ["장애", "감지", "격리", "감지", "재생", "복귀"],
             {(3, 4): "감지가 두 번: 로드밸런서 → 알림"}, right="참고")
    s.note("user", s.X(3, 0.5), "이 실행은 부하 없음 (사용자 영향은 재지 않음)", color=ORANGE)
    s.ref("user", ["† 실패 18건", "비우지 않고 재부팅한", "패치 실행 (초당 10건)", "20261202-021043-naive"], dy=26)
    x0 = s.X(0, 0.45)
    s.chip("lb", x0, "HAProxy")
    s.chip("web", x0, "web-1 · 2")
    s.msg(x0, "lb", "web", "나눠 보냄")
    x1 = s.X(1, 0.5)
    s.chip("ops", x1, "스크립트")
    s.chip("web", x1, "web-1 앱", "동작 → 정지", style="orange")
    s.msg(x1, "ops", "web", "멈춤 (tiapp)")
    x2 = s.X(2, 0.5)
    s.chip("lb", x2, "상태 점검", "2초마다")
    s.chip("web", x2, "/healthz 실패", style="orange")
    s.msg(x2 - 7, "lb", "web", "/healthz", side="l")
    s.msg(x2 + 7, "web", "lb", "결과")
    x4 = s.X(3, 0.5)
    s.chip("lb", x4, "web-1 뺌 · 설정상 4초", "(2초 × 2회) 재지 않음", style="absent")
    s.chip("web", x4, "web-2만 남음")
    x5 = s.X(4, 0.62)
    ox0, ox1 = s.chip("obs", x5, "ServiceProbeFailed", "+77.2초")
    xp = ox0 + 14
    s.chip("web", xp, "web-1 실패")
    s.msg(xp, "obs", "web", "탐침")
    s.chip("lb", x5 + 20, "LB 탐침 정상", "유지 끝 조회", style="teal")
    s.msg(x5 + 20, "obs", "lb", "탐침")
    judge(s, x5)
    x6 = s.X(5, 0.5)
    s.chip("ops", x6, "스크립트")
    s.chip("web", x6, "앱 시작")
    s.msg(x6, "ops", "web", "띄움 (tiapp)")
    s.route("ops", x1, x6)
    x8 = s.X(6, 0.5)
    s.chip("lb", x8, "web-1 넣음", "재지 않음", style="absent")
    s.chip("obs", x8, "해소 통지", "+197.2초", style="teal")
    for x, t in [(x1, "17:11.1"), (x5, "18:28.3"), (x6, "19:12.3"), (x8, "20:28.3")]:
        s.tick(x, t)
    s.save("cz-e-web-down")


# ---------------------------------------------------------------------------
# (f) DB 서버(VM) 정지 → 알림(PostgresDown, up 조건) → 재기동
# ---------------------------------------------------------------------------
def f_dbvm_down():
    cols = [((), 118, ""), (("장애",), 150, ""), (("감지", "판단"), 150, "알림 이 실행"),
            (("재생",), 100, "재기동"), (("검증",), 100, ""), (("복귀",), 84, "")]
    s = Swim(cols, "처음", "20261202-020041", "02시", ["장애", "감지", "재생", "검증", "복귀"])
    s.note("user", s.X(3, 0.5), "이 실행은 부하 없음 (주문 영향은 재지 않음)", color=ORANGE)
    x0 = s.X(0, 0.55)
    s.chip("db", x0, "node exporter")
    s.chip("obs", x0, "VictoriaMetrics", "15초마다")
    s.msg(x0 - 7, "db", "obs", "지표", side="l")
    s.msg(x0 + 7, "obs", "db", "연결", kind="conn")
    x1a, x1b = s.X(1, 0.25), s.X(1, 0.72)
    s.chip("ops", x1a, "virsh")
    s.chip("db", x1a, "VM 전원", "켜짐 → 꺼짐", style="bold_orange")
    s.msg(x1a, "ops", "db", "멈춤 (destroy)")
    s.chip("web", x1b, "/healthz 실패", style="orange")
    s.chip("lb", x1b, "탐침 실패", "알림은 억제", style="orange")
    s.msg(x1b, "web", "db", kind="blocked")
    x2 = s.X(2, 0.55)
    ox0, _ = s.chip("obs", x2, "PostgresDown", "+57.6초 (up 조건)")
    xq = ox0 + 16
    s.chip("db", xq, "응답 없음", style="bold_orange")
    s.msg(xq, "obs", "db", "수집 실패", kind="blocked", gap=6)
    judge(s, x2)
    x6 = s.X(3, 0.5)
    s.chip("ops", x6, "virsh")
    s.chip("db", x6, "부팅 · 충돌 복구", "시각 재지 않음", style="bold", sub_orange=True)
    s.msg(x6, "ops", "db", "띄움 (start)")
    s.route("ops", x1a, x6)
    x7 = s.X(4, 0.5)
    s.chip("ops", x7, "스크립트")
    s.chip("web", x7, "/healthz 200", "시각 기록 안 함", style="teal", sub_orange=True)
    s.msg(x7, "ops", "web", "조회 2초마다")
    x8 = s.X(5, 0.5)
    s.chip("obs", x8, "해소 통지", "+237.6초", style="teal")
    for x, t in [(x1a, "00:41.8"), (x2, "01:39.4"), (x6, "03:12.2"), (x8, "04:39.4")]:
        s.tick(x, t)
    s.save("cz-f-dbvm-down")


# ---------------------------------------------------------------------------
# (g) 매일 복구 검증
# ---------------------------------------------------------------------------
def g_restore_verify():
    cols = [((), 80, "타이머"), (("격리",), 84, "VM 생성"), (("검증(준비)",), 120, "기준점"),
            (("복원",), 196, "키 · 백업"), (("재생",), 92, ""), (("검증(대조)",), 90, ""), (("사후",), 96, "")]
    s = Swim(cols, "처음", "20261202-193044", "19시", ["격리", "검증", "복원", "재생", "검증", "사후"],
             {(2, 3): "기준점을 먼저 기록"}, right="참고")
    f = s.f
    # 격리망: 격리 VM이 있는 칸을 회색 영역으로 감싼다(점선 테두리는 VM 상자에만).
    zy0, zy1 = s.top + 3 * LH + 3, s.top + 5 * LH - 3
    for c0, c1, label in ((1, 1, "격리망"), (3, 5, "격리망 192.168.81.0/24")):
        zx0, zx1 = s.cols[c0][0] + 3, s.cols[c1][1] - 3
        f.rect(zx0, zy0, zx1 - zx0, zy1 - zy0, rx=0, sw=0.8, stroke=GREY, fill="#f4f4f4")
        f.text(zx0 + 4, zy0 - 5, label, size=12, anchor="start", fill=GREY)
    s.note("user", s.X(3, 0.5), "운영 서비스는 멈추지 않는다 (이 흐름에 끼지 않음)")
    x0 = s.X(0, 0.5)
    s.chip("ops", x0, "타이머", "04:30 KST")
    x4 = s.X(1, 0.5)
    s.chip("ops", x4, "Terraform")
    s.chip("db", x4, "격리 VM", "부팅 46.1초", style="dash")
    s.msg(x4, "ops", "db", "띄움", gap=7)
    xa, xb = s.X(2, 0.28), s.X(2, 0.6)
    s.chip("ops", xa, "Ansible")
    s.bar("db", s.X(2, 0.06), s.X(2, 0.94), "운영 DB", "표식 · 기준값", style="bold")
    s.msg(xa, "ops", "db", "넣음 (표식)", gap=6)
    s.chip("bk", xb, "wal-push")
    s.msg(xb, "db", "bk", "WAL")
    s.chip("st", xb, "pg-backups", shape="cyl")
    s.msg(xb, "bk", "st", "0.6초")
    # 복원: 같은 SSH로 키를 넣고, 저장소 → 호스트(SSH -R 터널) → 격리 VM으로 백업이 내려온다.
    xk, xs, xc, xf = s.X(3, 0.2), s.X(3, 0.45), s.X(3, 0.56), s.X(3, 0.8)
    s.bar("ops", s.X(3, 0.03), s.X(4, 0.97), "호스트: SSH -R 터널", "127.0.0.1:18080 → S3 :8080")
    s.chip("bk", xk, "키 파일", "env")
    s.msg(xk, "ops", "bk", "넣음 (키)", gap=7, side="l")
    s.chip("st", (xs + xc) / 2, "pg-backups", "읽기 전용", shape="cyl")
    s.msg(xs, "st", "ops", "백업", side="l")
    s.msg(xc, "ops", "st", "연결", kind="conn")
    s.chip("bk", xf, "backup-fetch", "4.4초")
    s.msg(xf, "ops", "bk", "18080 → SSH -R", gap=6)
    s.bar("db", s.X(3, 0.06), s.X(4, 0.96), "격리 VM의 PostgreSQL", "파일 풀기 · 재생 4.2초", style="bold")
    s.msg(xf, "bk", "db")
    x6 = s.X(4, 0.62)
    s.chip("bk", x6, "wal-fetch")
    s.msg(x6, "bk", "db")
    x7 = s.X(5, 0.5)
    s.chip("ops", x7, "Ansible")
    s.chip("db", x7, "6개 항목", "통과 1.5초", style="teal")
    s.msg(x7, "ops", "db", "대조", side="l", gap=7)
    x9a, x9b = s.X(6, 0.24), s.X(6, 0.7)
    s.bar("ops", s.X(6, 0.04), s.X(6, 0.96), "스크립트")
    s.chip("obs", x9a, "통과 지표", "실패면 알림")
    s.msg(x9a, "ops", "obs", "넣음", side="l")
    s.chip("db", x9b, "VM 삭제", style="dash")
    s.msg(x9b, "ops", "db", "지움", side="l", gap=7)
    s.ref("obs", ["† RestoreVerifyFailed", "100.3초 (검증기를 일부러", "속인 실행)", "20261201-124909-tuned"])
    for x, t in [(x0, "30:44"), (x4, "+1.2초"), (s.X(3, 0.03), "+47.3초"), (x7, "+61.4초")]:
        s.tick(x, t)
    s.save("cz-g-restore-verify")


# ---------------------------------------------------------------------------
# (h, 추가) 설정 파일 파손 → Restic 복원
# ---------------------------------------------------------------------------
def h_config_restore():
    cols = [((), 98, ""), (("장애",), 124, ""), (("감지", "판단"), 146, "이 실행"),
            (("복원",), 96, ""), (("검증",), 70, "sha256"), (("재생",), 66, "재시작"), (("복귀", "사후"), 100, "")]
    s = Swim(cols, "추가", "20261203-023014-db", "02시", ["장애", "감지", "복원", "검증", "재생", "복귀", "사후"],
             {(4, 5): "검증 통과 뒤 재기동"}, right="꼬리표")
    x0 = s.X(0, 0.5)
    s.chip("user", x0, "초당 5건")
    s.chip("lb", x0, "HAProxy")
    s.msg(x0, "user", "lb", "주문")
    s.chip("web", x0, "Flask")
    s.msg(x0, "lb", "web", "나눠 보냄")
    s.chip("db", x0, "pg_hba.conf")
    s.msg(x0, "web", "db", "접속 :5432")
    s.chip("bk", x0, "Restic")
    s.msg(x0, "db", "bk", "/etc")
    s.chip("st", x0, "file-backups", "03:00 KST", shape="cyl")
    s.msg(x0, "bk", "st", "매일")
    x1a, x1b = s.X(1, 0.24), s.X(1, 0.78)
    s.chip("ops", x1a, "스크립트")
    s.chip("db", x1a, "파일 파손", "영향 없음", style="orange")
    s.msg(x1a, "ops", "db", "넣음 (한 줄)", side="l")
    s.chip("ops", x1b, "restart", "+5.7초", style="orange")
    s.chip("db", x1b, "기동 실패", style="bold_orange")
    s.msg(x1b, "ops", "db", "재시작")
    x2a, x2b = s.X(2, 0.28), s.X(2, 0.76)
    s.chip("web", x2a, "/healthz 503", style="orange")
    s.chip("lb", x2a, "웹 2대 DOWN", style="orange")
    s.msg(x2a, "web", "lb", "결과")
    s.chip("ops", x2a, "실패 관측", "+0.2초")
    s.chip("obs", x2b, "알림 0건", "for보다 짧음", style="orange")
    judge(s, x2b)
    # 복원 → 검증 → 재생: 스크립트 하나가 차례로
    s.bar("ops", s.X(3, 0.05), s.X(5, 0.97), "스크립트 (etc-config-restore.sh)")
    s.route("ops", x1b, s.X(3, 0.1))
    x5 = s.X(3, 0.45)
    xr = s.X(3, 0.08)
    s.chip("bk", x5, "restic restore", "1.3초")
    s.msg(xr, "ops", "bk", "되돌림")
    s.chip("st", x5 + 6, "스냅샷", "e9b65ab8", shape="cyl")
    s.msg(x5 + 2, "st", "bk", "파일", side="l")
    s.msg(x5 + 16, "bk", "st", "연결", kind="conn")
    s.bar("db", s.X(3, 0.25), s.X(4, 0.92), "pg_hba.conf", "파손 → 원본", style="teal")
    s.msg(x5, "bk", "db")
    x7 = s.X(4, 0.5)
    s.msg(x7, "ops", "db", "대조 ①", side="r", gap=6)
    x6 = s.X(5, 0.5)
    s.chip("db", x6, "기동 2.6초", style="bold")
    s.msg(x6, "ops", "db", "띄움", gap=5)
    # 사용자 줄: 일부러 넣은 지연 | 복원·재시작
    x8 = s.X(6, 0.3)
    ux0, _ = s.chip("user", x8, "정상화", "+12.2초 ③", style="teal")
    s.bar("user", x1a, x1b - 2, "지연 5.7초", "일부러 넣음")
    s.bar("user", x1b + 2, ux0 - 5, "복원 · 재시작 6.5초", "503 32건 · 6.2초", style="orange")
    s.chip("lb", x8, "웹 복귀", "점검 2회", style="teal")
    s.msg(x8, "user", "lb", "주문")
    x9 = s.X(6, 0.62)
    s.chip("bk", x9 + 6, "WAL 재개", style="teal")
    s.chip("ops", x9, "smoke 21", "drift 0", style="teal")
    s.msg(x9 + 6, "ops", "bk", "확인", side="r")
    s.f.text(s.X(3, 0.45) + 46, s.Y("st") + 4, "②", size=13, fill=ORANGE)
    # 꼬리표(오른쪽 여백): 번호는 그림 안 목록의 번호
    s.ref("user", ["③ Config RTO 12.2초", "기준 없음", "비교: 복구 검증 범위"], dy=10)
    s.ref("db", [("orange", "① 기준 sha256은 파손"), ("orange", "전에 스크립트가 기록"),
                 ("orange", "(sha_before)."), ("orange", "실제 사고에는 없음")], dy=6)
    s.ref("obs", [("orange", "② 저장소: VM 6대가"), ("orange", "Restic 계정 · 암호 공유"),
                  ("orange", "→ --host는 출처를"), ("orange", "보증하지 않음")], dy=-10)
    for x, t in [(x1a, "30:42.2"), (x1b, "30:47.9"), (x2a, "30:48.1"), (xr, "30:49.1"), (x6, "30:51.0"),
                 (x8, "30:54.5")]:
        s.tick(x, t)
    s.save("cz-h-config-restore")


# ---------------------------------------------------------------------------
# (i, 추가) 잘못된 시점 복구 뒤 타임라인 분기 재복구
# ---------------------------------------------------------------------------
def i_tree(s, y, h):
    """타임라인 나무: 가지 2 —(T2에서)→ 3(잘못된 복구), 가지 2 —(T1에서)→ 4(다시 복구)."""
    f = s.f
    f.text(8, y + 22, "타임라인", size=12, anchor="start", fill=GREY)
    f.text(8, y + 38, "나무", size=12, anchor="start", fill=GREY)
    ly = y + 40
    x0, xt1, xt2, xe = PX0 + 10, PX0 + 250, PX0 + 340, PX0 + 560
    f.line(x0, ly, xe, ly, sw=1.6)
    f.text(x0, ly - 8, "가지 2 (사고 전부터 쓰던 갈래)", size=12, anchor="start")
    f.text(xe + 8, ly + 4, "가지 2의 끝 (사고 뒤 주문)", size=12, anchor="start", fill=GREY)
    for x, t in ((xt1, "T1 사고 직전"), (xt2, "T2 사고 15.6초 뒤")):
        f.line(x, ly - 5, x, ly + 5, sw=1.6)
    # 가지 3: T2에서 위로
    f.line(xt2, ly, xt2 + 30, ly - 24, sw=1.6, stroke=ORANGE)
    f.line(xt2 + 30, ly - 24, xe, ly - 24, sw=1.6, stroke=ORANGE)
    f.text(xe + 8, ly - 20, "가지 3: T2에서 갈라짐 (잘못된 복구)", size=12, anchor="start", fill=ORANGE)
    # 가지 4: T1에서 아래로
    f.line(xt1, ly, xt1 + 30, ly + 24, sw=1.6, stroke=TEAL)
    f.line(xt1 + 30, ly + 24, xe, ly + 24, sw=1.6, stroke=TEAL)
    f.text(xe + 8, ly + 28, "가지 4: T1에서 갈라짐 (다시 복구)", size=12, anchor="start", fill=TEAL)
    f.text(xt1 - 6 - tw("T1", 12), ly + 20, "T1", size=12, anchor="start")
    f.text(xt2 - 6 - tw("T2", 12), ly - 10, "T2", size=12, anchor="start")


def i_timeline_branch():
    cols = [((), 84, ""), (("장애",), 76, ""), (("판단",), 80, "일부러 틀림"),
            (("격리", "복원", "재생"), 122, "1차"), (("검증",), 92, "1차"), (("격리", "복원", "재생"), 122, "2차"),
            (("검증",), 60, "2차"), (("복귀", "사후"), 66, "")]
    s = Swim(cols, "추가", "20261203-024158", "02시",
             ["장애", "판단", "격리", "복원", "재생", "검증", "격리", "복원", "재생", "검증", "복귀", "사후"],
             {(6, 7): "틀린 복구를 확인하고 다시"}, right="결론", extra_head=78, head_fn=i_tree)
    normal_path(s, 0, via_lb=True)
    x1 = s.X(1, 0.5)
    s.chip("ops", x1, "T1 기록")
    s.chip("db", x1, "5214건 삭제", style="bold_orange")
    s.msg(x1, "ops", "db", "지움 (DELETE)", gap=6)
    x2 = s.X(2, 0.5)
    s.chip("ops", x2, "T2 고름", "잘못된 시점", style="orange")
    s.route("ops", x1, x2)

    def restore(c, top, bottom, tl, out):
        xa, xb, xc = s.X(c, 0.14), s.X(c, 0.52), s.X(c, 0.86)
        s.bar("ops", s.X(c, 0.04), s.X(c, 0.96), top, bottom)
        s.chip("db", xa, "중지", style="bold")
        s.msg(xa, "ops", "db", "멈춤")
        s.bar("bk", xb - 22, s.X(c, 0.98), "WAL-G 받기")
        s.chip("st", None, "타임라인 2", shape="cyl", x0=xb - 22, x1=s.X(c, 0.98))
        s.msg(xb - 6, "st", "bk", "백업", side="l")
        s.msg(xb + 6, "bk", "st", kind="conn")
        s.msg(xc - 6, "st", "bk", "WAL", side="l")
        s.msg(xc + 6, "bk", "st", kind="conn")
        s.bar("db", xb - 14, s.X(c, 0.98), tl, style=out)
        s.msg(xb, "bk", "db")
        s.msg(xc, "bk", "db")
        s.bar("user", s.X(c, 0.06), s.X(c, 0.94), "중단 " + ("12.0초" if c == 3 else "11.2초"), style="orange")
        return xa

    r1 = restore(3, "pitr (T2)", "타임라인 지정 없음", "가지 2 → 3", "bold_orange")
    s.route("ops", x2, s.X(3, 0.08))
    x7 = s.X(4, 0.5)
    s.chip("ops", x7, "T1 전 주문", "0건", style="orange")
    s.chip("db", x7, "주문 빔", style="bold_orange")
    s.msg(x7, "ops", "db", "조회")
    s.chip("user", x7, "새 갈래에 씀", "25초")
    r2 = restore(5, "pitr (T1)", "타임라인 2 지정", "가지 3 → 4", "bold_teal")
    x7b = s.X(6, 0.5)
    s.chip("ops", x7b, "사라진 것", "0건", style="teal")
    s.chip("db", x7b, "5214건", "복귀", style="bold_teal")
    s.msg(x7b, "ops", "db", "조회", side="l")
    x8 = s.X(7, 0.5)
    s.chip("user", x8, "주문 성공", style="teal")
    s.chip("bk", x8, "전체 백업")
    s.chip("st", x8, "이력 파일", shape="cyl")
    s.msg(x8, "bk", "st")
    # 오른쪽 결론 상자(원리 설명. 실패하는 쪽은 실험하지 않았다)
    concl = ["latest는 가장 최근 가지의", "이력을 따라간다.", "가지 3은 T1보다 뒤인", "T2에서 갈라졌으므로",
             "T1까지의 길은 가지 2와", "같다. 그래서 지정하지", "않은 대조 실행도 성공했다.",
             "† 20261203-024519-", "   timeline-branch-latest", "   4 → 5 → 6, 손실 0건",
             ("orange", "잘못된 목표가 T1보다"), ("orange", "앞이면 latest는 틀린"),
             ("orange", "가지를 따른다 (안 해 봄)"), "근거: PostgreSQL 16 문서", "recovery_target_timeline"]
    s.ref("st", concl, dy=-14, color=INK)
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
