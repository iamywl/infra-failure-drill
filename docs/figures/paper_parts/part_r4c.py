"""4회차 검토 반영(그 밖 문서 영역: 8단계 문서와 트러블슈팅). 접두어 r4c-.

4회차 결정(docs/review/rounds/04-*.md)
- 결정 1. 검은 원 숫자 = 그림 안의 상자에서 일이 일어난 차례(발표 방식). 평상시 칸과 '재지 않음' 상자에는 달지 않는다.
  미니 지도("이 시나리오의 차례")의 단계 차례는 원 없는 작은 회색 숫자(칸 아래)와 차례 화살표로 쓴다.
  거꾸로 가는 칸은 아래로 돌아가는 화살표다.
- 결정 4. 용어는 "타임라인(TL)" 하나. (i) 2차 복구는 "DB 상태: TL 3 → 4"와 "재생한 길: TL 2" 두 줄로 쓴다
  (docs/reports/chaos/20261203-024158-timeline-branch/summary.md: 1차 뒤 3, 2차 뒤 4, 2차가 쓴 백업은 TL 2).
- 3회차 약속(선 세 가지, 출처 표식 세 가지, 칸 머리 낱말 아홉 개, 흐름 글자 a~k, 흰 바탕, 청록·주황·회색)은 그대로다.

이 파일의 Swim4는 part_z.Swim을 이어받아 위 두 가지(미니 지도 숫자, 상자의 검은 원)만 바꾼다.
part_s8.py(8단계 그림)도 이 클래스를 쓴다.

그림 이름과 근거(실행 ID는 결과 디렉터리 이름, 시각은 UTC)
- r4c-h-config-restore   part_z.h_config_restore를 옮겨 Swim4로 그림(상자를 일어난 차례대로 만든다). docs/reports/config-restore/20261203-023014-db
- r4c-i-timeline-branch  part_z.i_timeline_branch를 옮겨 TL 표기로 고침. docs/reports/chaos/20261203-024158-timeline-branch
"""
from paper_parts.style import INK, GREY, FILL
from paper_parts.part_v import tw
from paper_parts.part_x import TEAL, ORANGE
from paper_parts import part_z
from paper_parts.part_z import STEP_WORDS, PX0, PX1, legend_z, normal_path

MAP_EXTRA = 16    # 칸 아래 회색 숫자 줄 때문에 지도가 더 차지하는 높이


def badge(f, x, y, n):
    """검은 원 숫자: 그림 안의 상자에서 일이 일어난 차례. 두 자리면 가로로 긴 알약 모양."""
    w = 14 if n < 10 else 20
    f.rect(x - w / 2, y - 7, w, 14, rx=7, sw=1.0, fill=INK)
    f.text(x, y + 4, str(n), size=11, fill="#ffffff")


class Swim4(part_z.Swim):
    """part_z.Swim + 4회차 번호 약속.

    chip(..., n=False)이면 그 상자에는 검은 원을 달지 않는다. 평상시 칸, absent 상자는 늘 달지 않는다.
    번호는 상자를 만든 차례로 매기므로, 그림 함수는 상자를 일이 일어난 차례대로 만든다.
    """

    def __init__(self, cols, tag, run, hour, order, reason=None, right=None, extra_head=0, head_fn=None):
        self._badges = []
        self._k = 0
        self._plain = {i for i, c in enumerate(cols) if not c[0]}
        hf = None
        if head_fn:
            def hf(s, y, h):
                head_fn(s, y + MAP_EXTRA, h - MAP_EXTRA)
        super().__init__(cols, tag, run, hour, order, reason, right, extra_head + MAP_EXTRA, hf)

    # --- 위의 지도: 단계 차례는 칸 아래 회색 숫자 --------------------------
    def _map(self, order, reason):
        f = self.f
        gap = 10
        bw = (PX1 - PX0 - gap * 8) / 9
        y0, bh = 34, 24
        f.text(8, y0 + 8, "이 시나리오의", size=12, anchor="start", fill=GREY)
        f.text(8, y0 + 24, "단계 차례", size=12, anchor="start", fill=GREY)
        bx = {w: PX0 + i * (bw + gap) for i, w in enumerate(STEP_WORDS)}
        visits = {}
        for k, w in enumerate(order, 1):
            visits.setdefault(w, []).append(k)
        for w in STEP_WORDS:
            x = bx[w]
            on = w in visits
            f.rect(x, y0, bw, bh, rx=0, sw=1.0, stroke=INK if on else GREY, fill=FILL if on else "#ffffff")
            f.text(x + bw / 2, y0 + 16.5, w, size=12, fill=INK if on else GREY)
            if on:
                f.text(x + bw / 2, y0 + bh + 12, " · ".join(str(k) for k in visits[w]), size=11, fill=GREY)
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
            elif b == a:
                continue
            else:
                lvl = sum(1 for (p, q) in below if p < a and b < q)
                below.append((b, a))
                yy = y0 + bh + 20 + lvl * 7
                f._path([(xa + bw * 0.1, y0 + bh), (xa + bw * 0.1, yy), (xb + bw * 0.9, yy), (xb + bw * 0.9, y0 + bh)],
                        False, 1.0, INK, arrow=True)
                why = reason.get((k + 1, k + 2))
                if why:
                    f.text((xa + xb + bw) / 2, yy + 15, why, size=12, fill=GREY)

    # --- 상자: 검은 원 -----------------------------------------------------
    def _col(self, x):
        for i, (a, b) in enumerate(self.cols):
            if a - 0.5 <= x <= b + 0.5:
                return i
        return None

    def chip(self, lane, x, top, bottom=None, style=None, shape="node", x0=None, x1=None, sub_orange=False, n=None):
        """style에 dash_orange(격리 VM의 DB가 문제)를 더 받는다. 점선 테두리 + 주황."""
        if style == "dash_orange":
            k = len(self.f.nodes)
            a, b = super().chip(lane, x, top, bottom, "dash", shape, x0, x1, sub_orange)
            for nd in self.f.nodes[k:]:
                if nd["type"] == "rectangle" and nd["props"].get("dashes"):
                    nd["props"]["stroke"], nd["props"]["strokeWeight"] = ORANGE, 1.6
        else:
            a, b = super().chip(lane, x, top, bottom, style, shape, x0, x1, sub_orange)
        y0 = self.chips[lane][-1][2] - (3 if shape == "cyl" else 0)
        if n is not False and style != "absent" and self._col((a + b) / 2) not in self._plain:
            self._k += 1
            self._badges.append((a, y0, self._k))
        return a, b

    def bar(self, lane, x0, x1, top, bottom=None, style=None, sub_orange=False, n=None):
        return self.chip(lane, None, top, bottom, style, x0=x0, x1=x1, sub_orange=sub_orange, n=n)

    def save(self, name, inset=None):
        self.check(name)
        f = self.f
        for x, y, k in self._badges:
            badge(f, x + 1, y + 1, k)
        y = self.axis + 54
        if inset:
            y += inset(self, y - 14)
        legend_z(f, 20, y, [("solid", "데이터 · 요청 · 결과"), ("conn", "연결을 거는 쪽"), ("blocked", "막힌 길"),
                            ("boldbox", "DB 데이터"), ("dashbox", "필요할 때만 있는 VM")])
        legend_z(f, 20, y + 22, [("teal", "통과 · 해결"), ("orange", "문제 · 장애"),
                                 ("absent", "재지 않음 · 이 실행에 없음"), ("ref", "다른 실행의 값")])
        # 번호 두 가지를 나란히: 지도 칸 아래 회색 숫자 = 단계 차례, 상자의 검은 원 = 일 차례
        yy = y + 44
        f.rect(20, yy - 13, 34, 16, rx=0, sw=1.0, fill=FILL)
        f.text(37, yy - 1, "격리", size=11)
        f.text(37, yy + 12, "3", size=11, fill=GREY)
        t1 = "지도 칸 아래 회색 숫자 = 단계를 지난 차례"
        f.text(62, yy, t1, size=12, anchor="start")
        x2 = 62 + tw(t1, 12) + 28
        f.rect(x2, yy - 13, 34, 16, rx=0, sw=1.0)
        badge(f, x2 + 1, yy - 12, 7)
        t2 = "상자 귀퉁이 검은 원 = 그 상자의 일이 일어난 차례"
        f.text(x2 + 44, yy, t2, size=12, anchor="start")
        f.text(20, yy + 34, "칸 폭은 시간 비율이 아님 · 축의 시각만 실측", size=12, anchor="start", fill=GREY)
        f.h = yy + 46
        f.save(name)


# ---------------------------------------------------------------------------
# h(추가) 설정 파일 → Restic 복원: 그림 내용은 cz-h와 같고 번호 약속만 4회차로
# ---------------------------------------------------------------------------
def h_config_restore():
    """part_z.h_config_restore와 같은 그림. 검은 원이 일의 차례가 되도록 상자를 일어난 차례대로 만든다."""
    cols = [((), 98, ""), (("장애",), 124, ""), (("감지", "판단"), 146, "이 실행"),
            (("복원",), 96, ""), (("검증",), 70, "sha256"), (("재생",), 66, "재시작"), (("복귀", "사후"), 100, "")]
    s = Swim4(cols, "추가", "20261203-023014-db", "02시", ["장애", "감지", "복원", "검증", "재생", "복귀", "사후"],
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
    s.bar("user", x1a, x1b - 2, "지연 5.7초", "일부러 넣음")
    s.chip("ops", x1b, "restart", "+5.7초", style="orange")
    s.chip("db", x1b, "기동 실패", style="bold_orange")
    s.msg(x1b, "ops", "db", "재시작")
    x8 = s.X(6, 0.3)
    ux0 = x8 - part_z.cw("정상화", "+12.2초 ③") / 2
    s.bar("user", x1b + 2, ux0 - 5, "복원 · 재시작 6.5초", "503 32건 · 6.2초", style="orange")
    x2a, x2b = s.X(2, 0.28), s.X(2, 0.76)
    s.chip("web", x2a, "/healthz 503", style="orange")
    s.chip("lb", x2a, "웹 2대 DOWN", style="orange")
    s.msg(x2a, "web", "lb", "결과")
    s.chip("ops", x2a, "실패 관측", "+0.2초")
    s.chip("obs", x2b, "알림 0건", "for보다 짧음", style="orange")
    part_z.judge(s, x2b)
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
    s.chip("lb", x8, "웹 복귀", "점검 2회", style="teal")
    s.chip("user", x8, "정상화", "+12.2초 ③", style="teal")
    s.msg(x8, "user", "lb", "주문")
    x9 = s.X(6, 0.62)
    s.chip("bk", x9 + 6, "WAL 재개", style="teal")
    s.chip("ops", x9, "smoke 21", "drift 0", style="teal")
    s.msg(x9 + 6, "ops", "bk", "확인", side="r")
    s.f.text(s.X(3, 0.45) + 46, s.Y("st") + 4, "②", size=13, fill=ORANGE)
    s.ref("user", ["③ Config RTO 12.2초", "기준 없음", "비교: 복구 검증 범위"], dy=10)
    s.ref("db", [("orange", "① 기준 sha256은 파손"), ("orange", "전에 스크립트가 기록"),
                 ("orange", "(sha_before)."), ("orange", "실제 사고에는 없음")], dy=6)
    s.ref("obs", [("orange", "② 저장소: VM 6대가"), ("orange", "Restic 계정 · 암호 공유"),
                  ("orange", "→ --host는 출처를"), ("orange", "보증하지 않음")], dy=-10)
    for x, t in [(x1a, "30:42.2"), (x1b, "30:47.9"), (x2a, "30:48.1"), (xr, "30:49.1"), (x6, "30:51.0"),
                 (x8, "30:54.5")]:
        s.tick(x, t)
    s.save("r4c-h-config-restore")


# ---------------------------------------------------------------------------
# i(추가) 잘못된 시점 복구 뒤 타임라인 분기 재복구: "가지" → "TL"
# ---------------------------------------------------------------------------
TL_TAG = "TL = 이 DB가 복구 · 승격할 때마다 1씩 는 번호 (실험을 거듭해 실행마다 다름)"


def i_tree(s, y, h):
    """TL 나무: TL 2 —(T2에서)→ TL 3(잘못된 복구), TL 2 —(T1에서)→ TL 4(다시 복구)."""
    f = s.f
    f.text(8, y + 22, "타임라인", size=12, anchor="start", fill=GREY)
    f.text(8, y + 38, "(TL)", size=12, anchor="start", fill=GREY)
    ly = y + 40
    x0, xt1, xt2, xe = PX0 + 10, PX0 + 250, PX0 + 340, PX0 + 560
    f.line(x0, ly, xe, ly, sw=1.6)
    f.text(x0, ly - 8, "TL 2 (사고 전부터 쓰던 길)", size=12, anchor="start")
    f.text(xe + 8, ly + 4, "TL 2의 끝 (사고 뒤 주문)", size=12, anchor="start", fill=GREY)
    for x in (xt1, xt2):
        f.line(x, ly - 5, x, ly + 5, sw=1.6)
    f.line(xt2, ly, xt2 + 30, ly - 24, sw=1.6, stroke=ORANGE)
    f.line(xt2 + 30, ly - 24, xe, ly - 24, sw=1.6, stroke=ORANGE)
    f.text(xe + 8, ly - 20, "TL 3: T2에서 갈라짐 (잘못된 복구)", size=12, anchor="start", fill=ORANGE)
    f.line(xt1, ly, xt1 + 30, ly + 24, sw=1.6, stroke=TEAL)
    f.line(xt1 + 30, ly + 24, xe, ly + 24, sw=1.6, stroke=TEAL)
    f.text(xe + 8, ly + 28, "TL 4: T1에서 갈라짐 (다시 복구)", size=12, anchor="start", fill=TEAL)
    f.text(xt1 - 6 - tw("T1", 12), ly + 20, "T1", size=12, anchor="start")
    f.text(xt2 - 6 - tw("T2", 12), ly - 10, "T2", size=12, anchor="start")
    f.text(x0, ly + 50, TL_TAG, size=12, anchor="start", fill=GREY)


def i_timeline_branch():
    cols = [((), 86, ""), (("장애",), 66, ""), (("판단",), 74, "일부러 틀림"),
            (("격리", "복원", "재생"), 156, "1차"), (("검증",), 90, "1차"), (("격리", "복원", "재생"), 156, "2차"),
            (("검증",), 60, "2차"), (("복귀", "사후"), 66, "")]
    s = Swim4(cols, "추가", "20261203-024158", "02시",
              ["장애", "판단", "격리", "복원", "재생", "검증", "격리", "복원", "재생", "검증", "복귀", "사후"],
              {(6, 7): "틀린 복구를 확인하고 다시"}, right="결론", extra_head=96, head_fn=i_tree)
    normal_path(s, 0, via_lb=True)
    x1 = s.X(1, 0.5)
    s.chip("ops", x1, "T1 기록")
    s.chip("db", x1, "5214건 삭제", style="bold_orange")
    s.msg(x1, "ops", "db", "지움 (DELETE)", gap=6)
    x2 = s.X(2, 0.5)
    s.chip("ops", x2, "T2 고름", "잘못된 시점", style="orange")
    s.route("ops", x1, x2)

    def restore(c, top, bottom, state, path, out, stop):
        xa, xb, xc = s.X(c, 0.12), s.X(c, 0.5), s.X(c, 0.86)
        s.bar("ops", s.X(c, 0.04), s.X(c, 0.96), top, bottom)
        s.bar("user", s.X(c, 0.06), s.X(c, 0.94), stop, style="orange")
        s.chip("db", xa, "중지", style="bold")
        s.msg(xa, "ops", "db", "멈춤")
        s.bar("bk", xb - 22, s.X(c, 0.98), "WAL-G 받기")
        s.chip("st", None, "TL 2의 백업 · WAL", shape="cyl", x0=xb - 22, x1=s.X(c, 0.98))
        s.msg(xb - 6, "st", "bk", "백업", side="l")
        s.msg(xb + 6, "bk", "st", kind="conn")
        s.msg(xc - 6, "st", "bk", "WAL", side="l")
        s.msg(xc + 6, "bk", "st", kind="conn")
        s.bar("db", s.X(c, 0.27), s.X(c, 0.99), state, path, style=out)
        s.msg(xb, "bk", "db")
        s.msg(xc, "bk", "db")
        return xa

    r1 = restore(3, "pitr (T2)", "TL 지정 없음", "DB 상태: TL 2 → 3", "재생한 길: TL 2", "bold_orange", "중단 12.0초")
    s.route("ops", x2, s.X(3, 0.08))
    x7 = s.X(4, 0.5)
    s.chip("ops", x7, "T1 전 주문", "0건", style="orange")
    s.chip("db", x7, "주문 빔", style="bold_orange")
    s.msg(x7, "ops", "db", "조회")
    s.chip("user", x7, "새 TL에 씀", "25초")
    r2 = restore(5, "pitr (T1)", "TL 2 지정", "DB 상태: TL 3 → 4", "재생한 길: TL 2", "bold_teal", "중단 11.2초")
    x7b = s.X(6, 0.5)
    s.chip("ops", x7b, "사라진 것", "0건", style="teal")
    s.chip("db", x7b, "5214건", "복귀", style="bold_teal")
    s.msg(x7b, "ops", "db", "조회", side="l")
    x8 = s.X(7, 0.5)
    s.chip("user", x8, "주문 성공", style="teal")
    s.chip("bk", x8, "전체 백업")
    s.chip("st", x8, "이력 파일", shape="cyl")
    s.msg(x8, "bk", "st")
    concl = ["latest는 가장 최근 TL의", "이력을 따라간다.", "TL 3은 T1보다 뒤인", "T2에서 갈라졌으므로",
             "T1까지의 길은 TL 2와", "같다. 그래서 지정하지", "않은 대조 실행도 성공했다.",
             "† 20261203-024519-", "   timeline-branch-latest", "   TL 4 → 5 → 6, 손실 0건",
             ("orange", "잘못된 목표가 T1보다"), ("orange", "앞이면 latest는 틀린"),
             ("orange", "TL을 따른다 (안 해 봄)"), "근거: PostgreSQL 16 문서", "recovery_target_timeline"]
    s.ref("st", concl, dy=-14, color=INK)
    for x, t in [(x1, "42:42.4"), (r1, "42:58.1"), (x7, "43:18.5"), (r2, "43:47.3"), (x7b, "44:05.8")]:
        s.tick(x, t)
    s.save("r4c-i-timeline-branch")


FIGS = {
    "r4c-h-config-restore": h_config_restore,
    "r4c-i-timeline-branch": i_timeline_branch,
}
