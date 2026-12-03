"""논문용 그림: 학부생 검토(3회차) 반영. 초록~2.3절의 그림. 접두어 r3a-.

3회차 반영 결정의 약속을 따른다(앞 회차 약속 그대로: 선 세 가지, 색, 알림 단계 ①~⑧).
- 원 숫자 ①②③은 그 그림 안 목록의 번호(그림마다 따로). 숫자 든 검은 원 1, 2, 3은 복구 흐름에서 일어난 차례.
- 복구 단계에는 번호를 붙이지 않는다. 낱말 아홉 개: 장애, 감지, 판단, 격리, 복원, 재생, 검증, 복귀, 사후.
- 선은 세 가지만: 진한 실선(데이터·요청. 돌아오는 것은 "결과" 이름표, 조작·명령은 동사 이름표),
  회색 꺾쇠(연결을 거는 쪽), 점선 + ✕(막힌 길). 따로 그리는 '응답' 선은 없다.
  같은 것의 상태 변화는 화살표 대신 상자 안 글자 "A → B".
- 값의 출처: 보통 상자 = 이 실행에서 잰 값, 회색 † 참고 상자(오른쪽 여백, 화살표 없음) = 다른 실행의 값,
  주황 글씨 상자(화살표 없음) = 재지 않음·이 실행에 없음. 점선 테두리는 출처 표식에 쓰지 않는다.

part_x(cx-)는 이 파일보다 뒤에 읽히므로 같은 이름으로 덮을 수 없다. 바꾼 그림은 새 이름으로 그린다.

그림 이름
- r3a-arrow-legend     그림 읽는 법(선 세 가지, 번호 두 가지와 목록별 기호, 모양, 색, 값의 출처, 예)
- r3a-questions        cx-questions의 조건 꼬리표 풀이(WAL 보관 주기 10초로 6번 잰 실행, 복구 검증 13회 중 13회)
- r3a-results          cx-results의 같은 풀이
- r3a-recovery-verbs   복구 동사 한 줄(내려받기 → 재생 → 멈춤 → 승격 → 타임라인 +1 → 새 전체 백업)
- r3a-wal-pitr         시점 복구와 타임라인((b) 가지 3·4와 번호 16 꼬리표, 버려진 뒤쪽은 회색 보조선)
- r3a-alert-timeline   cx-alert-timeline에 ④ 자리의 "추정(소스 미확인)" 꼬리표

근거
- 타임라인 16: docs/reports/chaos/20261201-113422-disk-loss/restore.json "timeline": 16.
- 가지 3·4: docs/reports/chaos/20261203-024158-timeline-branch/summary.md(같은 백업에서 2 → 3, 2 → 4,
  2차는 target_timeline=2). latest 대조 20261203-024519-timeline-branch-latest(4 → 5 → 6, 손실 0건).
- 복구 동사: ansible/pitr-restore.yml(backup-fetch, restore_command = ti-wal-restore(wal-fetch),
  recovery_target_time, recovery_target_action = 'promote', recovery_target_timeline, ti-pg-backup@full).
- 복구 검증 횟수: part_v.RESTORE_CUTOFF 이하의 정상 실행(restore_runs()).
"""
import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, cyl, actor, doc, diamond, flow, sub
from paper_parts import part_x
from paper_parts.part_v import conn, two, restore_runs
from paper_parts.part_x import TEAL, ORANGE, cbox, gline, dim, legend_x

W = 820


def est(s, size=12):
    """글자 폭 어림(part_z.est와 같은 방식)."""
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


def seq(f, x, y, n, r=9):
    """복구 흐름에서 일어난 차례. 숫자 든 검은 원."""
    f.dot(x, y, r=r, sw=1.0, fill=INK)
    f.text(x, y + 4.5, str(n), size=12, fill="#ffffff")


def ref_box(f, x, y, value, run):
    """다른 실행의 값. 회색 † 참고 상자(화살표를 잇지 않는다)."""
    w = max(est(f"† 참고 {value}"), est(run, 11)) + 16
    f.rect(x, y, w, 38, rx=0, sw=0.8, stroke=GREY)
    f.text(x + w / 2, y + 16, f"† 참고 {value}", size=12, fill=GREY)
    f.text(x + w / 2, y + 31, run, size=11, fill=GREY)
    return w


def nm_box(f, x, y, text, h=26):
    """재지 않음·이 실행에 없음. 주황 글씨 상자(화살표를 잇지 않는다)."""
    w = est(text) + 18
    f.rect(x, y, w, h, rx=0, sw=1.0, stroke=ORANGE)
    f.text(x + w / 2, y + h / 2 + 4.5, text, size=12, fill=ORANGE)
    return w


def _redraw(fn, stem, repl=None, extra=None, grow=0):
    """다른 파일의 그림 함수를 부르되, 글자를 repl로 바꾸고 저장 직전에 extra를 덧그려 새 이름으로 저장한다."""
    orig_save, orig_text = Fig.save, Fig.text
    repl = repl or {}

    def text(self, x, y, s, *a, **k):
        new = repl.get(s, s)
        if isinstance(new, tuple):  # (글, 색)
            new, k["fill"] = new
        return orig_text(self, x, y, new, *a, **k)

    def save(self, name):
        self.h += grow
        if extra:
            extra(self)
        orig_save(self, stem)

    Fig.save, Fig.text = save, text
    try:
        fn()
    finally:
        Fig.save, Fig.text = orig_save, orig_text


# ---------------------------------------------------------------------------
# 그림 읽는 법
# ---------------------------------------------------------------------------
LISTS = [
    ("운영 사이클의 일곱 영역", "① ~ ⑦", "1장"),
    ("2.1절 개념 그림", "① ~ ⑭", "2.1절 제목"),
    ("WAL의 일생 · 시점 복구", "① ~ ⑦", "2.1절 ⑦ ⑧"),
    ("SSH 통로", "① ~ ④", "2.1 · 2.3절"),
    ("알림 단계", "① ~ ⑧", "2.1절, 모든 알림 그림"),
    ("장애 범위", "① ~ ⑦", "4.5절"),
    ("복구 단계", "번호 없음", "4.10절"),
]
RECOVERY_WORDS = "장애 · 감지 · 판단 · 격리 · 복원 · 재생 · 검증 · 복귀 · 사후"


def arrow_legend():
    f = Fig(W, 1200)
    # (a) 선
    y = 28
    f.text(W / 2, y, "선은 세 가지뿐이다", size=13, fill=GREY)
    y += 30
    rows = [
        ("solid", None, "데이터 · 요청이 가는 방향. 차례도 이것으로 잇는다"),
        ("solid", "결과", "돌아오는 것도 같은 선. '결과' · '조회 결과' 이름표"),
        ("solid", "멈춤", "조작 · 명령도 같은 선. 동사 이름표 (지움 · 멈춤 · 띄움 · 넣음)"),
        ("conn", None, "연결을 거는 쪽. 데이터 방향과 다를 때만"),
        ("blocked", None, "막힌 길. 점선은 이 뜻으로만"),
    ]
    x0, x1 = 40, 130
    for kind, lab, text in rows:
        if kind == "conn":
            conn(f, [(x0, y), (x1, y)])
        elif kind == "blocked":
            f._path([(x0, y), (x1 - 8, y)], True, 1.0, INK, arrow=False)
            f.cross(x1 - 4, y, r=5)
        else:
            flow(f, [(x0, y), (x1, y)], lab, at=((x0 + x1) / 2, y - 5) if lab else None)
        f.text(150, y + 4.5, text, size=13, anchor="start")
        y += 32
    node(f, x0, y - 14, x1 - x0, 28)
    f.text((x0 + x1) / 2, y + 4.5, "A → B", size=12)
    f.text(150, y + 4.5, "같은 것의 상태 변화는 화살표 대신 상자 안 글자", size=13, anchor="start")
    y += 34
    sub(f, W / 2, y + 6, "a", "선")

    # (b) 번호 두 가지와 목록별 기호
    y += 40
    f.text(80, y + 4.5, "① ② ③", size=13)
    f.text(150, y + 4.5, "그 그림 안 목록의 번호. 그림마다 따로이고 뜻은 범례 · 캡션에", size=13, anchor="start")
    y += 34
    for k in range(3):
        seq(f, 58 + k * 22, y, k + 1)
    f.text(150, y + 4.5, "복구 흐름(4.10절)에서 일어난 차례", size=13, anchor="start")
    y += 30
    cx = [40, 300, 420]
    f.text(cx[0], y + 4.5, "목록", size=12, anchor="start", fill=GREY)
    f.text(cx[1], y + 4.5, "기호", size=12, anchor="start", fill=GREY)
    f.text(cx[2], y + 4.5, "처음 나오는 곳", size=12, anchor="start", fill=GREY)
    gline(f, 30, y + 12, 790, y + 12)
    y += 32
    for name, sym, where in LISTS:
        f.text(cx[0], y, name, size=13, anchor="start")
        f.text(cx[1], y, sym, size=13, anchor="start")
        f.text(cx[2], y, where, size=13, anchor="start", fill=GREY)
        y += 24
    f.text(cx[1], y, f"단계 이름 낱말: {RECOVERY_WORDS}", size=12, anchor="start")
    y += 18
    f.text(cx[1], y, "같은 단계가 두 번이면 괄호로: 감지(로드밸런서) · 감지(알림)", size=12, anchor="start", fill=GREY)
    y += 26
    sub(f, W / 2, y + 6, "b", "번호 두 가지와 목록별 기호")

    # (c) 모양
    y += 36
    shapes = [("node", "처리", "프로그램 · VM"), ("cyl", "저장", "DB · 디스크"), ("actor", "바깥", "사람 · 인터넷"),
              ("doc", "파일", "설정 · 기록"), ("zone", "묶음", "호스트 · 망"), ("diamond", "판단", "조건 · 분기")]
    bw, bh, gap = 108, 46, 24
    x = (W - (len(shapes) * bw + (len(shapes) - 1) * gap)) / 2
    for kind, a, b in shapes:
        if kind == "node":
            node(f, x, y, bw, bh)
        elif kind == "cyl":
            cyl(f, x, y - 4, bw, bh + 8)
        elif kind == "actor":
            actor(f, x, y, bw, bh)
        elif kind == "doc":
            doc(f, x, y, bw, bh)
        elif kind == "zone":
            f.rect(x, y, bw, bh, rx=0, sw=0.8, stroke=GREY)
            f.text(x + 6, y + 14, "이름", size=11, anchor="start", fill=GREY)
        else:
            diamond(f, x + bw / 2, y + bh / 2, bw, bh + 6)
        f.text(x + bw / 2, y + bh / 2 + 5, a, size=13)
        f.text(x + bw / 2, y + bh + 22, b, size=12, fill=GREY)
        x += bw + gap
    y += bh + 40
    sub(f, W / 2, y + 8, "c", "모양 (무엇인가)")

    # (d) 테두리와 색
    y += 34
    marks = [("dash", "필요할 때만 있음", "복원 VM"), ("bold", "다시 만들 수 없음", "DB 데이터"),
             ("teal", "통과 · 해 봄 · 해결", ""), ("orange", "문제 · 안 해 봄 · 한계", ""),
             ("shade", "회색 채움", "뜻은 캡션에")]
    bw, gap = 136, 20
    x = (W - (len(marks) * bw + (len(marks) - 1) * gap)) / 2
    for kind, a, b in marks:
        if kind == "dash":
            node(f, x, y, bw, 40, dashed=True)
        elif kind == "bold":
            cyl(f, x, y - 4, bw, 48, sw=2.6)
        elif kind == "teal":
            cbox(f, x, y, bw, 40, TEAL)
        elif kind == "orange":
            cbox(f, x, y, bw, 40, ORANGE)
        else:
            node(f, x, y, bw, 40, shade=True)
        f.text(x + bw / 2, y + (31 if kind == "bold" else 25), a, size=12)
        if b:
            f.text(x + bw / 2, y + 62, b, size=12, fill=GREY)
        x += bw + gap
    y += 80
    sub(f, W / 2, y + 8, "d", "테두리와 색 (어떤 상태인가)")

    # (e) 값의 출처
    y += 36
    xs = [60, 320, 590]
    node(f, xs[0], y, 110, 38)
    f.text(xs[0] + 55, y + 23.5, "12.2초", size=12)
    ref_box(f, xs[1], y, "81.2초", "20261201-124909-tuned")
    nm_box(f, xs[2], y + 6, "재지 않음")
    for xx, a, b in ((xs[0], "이 실행에서 잰 값", "보통 상자"),
                     (xs[1], "다른 실행의 값", "회색 † · 실행 이름 · 시간 줄 밖 오른쪽"),
                     (xs[2], "재지 않음 · 이 실행에 없음", "주황 글씨")):
        f.text(xx, y + 60, a, size=12, anchor="start")
        f.text(xx, y + 78, b, size=12, anchor="start", fill=GREY)
    f.text(W / 2, y + 104, "참고 상자와 주황 글씨 상자에는 흐름 화살표를 잇지 않는다 · 점선 테두리는 출처 표식이 아니다",
           size=12, fill=GREY)
    y += 120
    sub(f, W / 2, y + 8, "e", "값의 출처")

    # (f) 예: 지표를 가져가는 경우(데이터 방향과 연결 방향이 반대)
    y += 36
    node(f, 150, y + 14, 150, 48)
    two(f, 225, y + 38, "서버", "지표를 내놓음")
    cyl(f, 520, y + 10, 150, 56)
    two(f, 595, y + 42, "지표 저장소", "15초마다 가져감")
    flow(f, [(300, y + 50), (520, y + 50)])
    f.label(410, y + 70, "데이터: 서버 → 저장소", size=12)
    conn(f, [(520, y + 24), (300, y + 24)])
    f.label(410, y + 18, "연결: 저장소가 건다", size=12)
    y += 92
    sub(f, W / 2, y + 8, "f", "예: 지표 가져가기 (데이터와 연결이 반대)")
    f.h = y + 20
    f.save("r3a-arrow-legend")


# ---------------------------------------------------------------------------
# 질문 6 → 답 6, 측정값과 기준선: 조건 꼬리표 풀이
# ---------------------------------------------------------------------------
def _restore_counts():
    runs = restore_runs()
    return sum(r["ok"] for r in runs), len(runs)


def questions():
    ok, n = _restore_counts()
    repl = {
        "6개 항목 모두 일치 · 12/3 00:09까지의 정상 실행":
            f"복구 검증 {n}회 중 {ok}회 통과 · 6개 항목 모두 일치 · 12/3 00:09까지",
        "10초 주기 6회 · 사람이 알아채는 시간 제외":
            "WAL 보관 주기 10초로 6번 잰 실행 · 사람이 알아채는 시간 제외",
    }
    _redraw(part_x.questions, "r3a-questions", repl)


def results():
    ok, n = _restore_counts()
    repl = {
        "10초 주기 6회 · 길이는 비율 아님": "WAL 보관 주기 10초로 6번 잰 실행 · 길이는 비율 아님",
        "잃은 데이터 · 60초 주기 4회": "잃은 데이터 · 보관 주기 60초 4회",
        "잃은 데이터 · 10초 주기 6회": "잃은 데이터 · 보관 주기 10초 6회",
        "멈춘 시간 · 60초 주기 4회": "멈춘 시간 · 보관 주기 60초 4회",
        "멈춘 시간 · 10초 주기 6회": "멈춘 시간 · 보관 주기 10초 6회",
        "백업으로 복구됨": f"복구 검증 통과 ({n}회 중)",
        "재지 않음": ("재지 않음", ORANGE),
    }
    _redraw(part_x.results, "r3a-results", repl)


# ---------------------------------------------------------------------------
# 복구 동사 한 줄
# ---------------------------------------------------------------------------
VERBS = [("백업 내려받기", "backup-fetch", None), ("WAL 받아 재생", "wal-fetch", "restore_command"),
         ("목표 시각에서 멈춤", "recovery_target_time", None), ("승격", "읽기 전용 → 쓰기 가능", "promote"),
         ("타임라인 번호 +1", "N → N + 1", "이력 파일 생김"), ("새 전체 백업", "backup-push", None)]


def recovery_verbs():
    f = Fig(W, 200)
    gap = 12
    widths = [max(est(a, 13), est(b), est(c or "")) + 14 for a, b, c in VERBS]
    total = sum(widths) + gap * (len(VERBS) - 1)
    x = (W - total) / 2
    y, h = 40, 64
    xs = []
    for (a, b, c), w in zip(VERBS, widths):
        node(f, x, y, w, h)
        f.text(x + w / 2, y + 20, a, size=13)
        f.text(x + w / 2, y + 38, b, size=12, fill=GREY)
        if c:
            f.text(x + w / 2, y + 55, c, size=12, fill=GREY)
        xs.append((x, w))
        x += w + gap
    for (xa, wa), (xb, _) in zip(xs, xs[1:]):
        flow(f, [(xa + wa, y + h / 2), (xb, y + h / 2)])
    # 아래 괄호: DB의 상태(보조선)
    by = y + h + 22
    a0, a1 = xs[0][0], xs[2][0] + xs[2][1]
    b0, b1 = xs[3][0], xs[5][0] + xs[5][1]
    for p, q, text in ((a0, a1, "읽기 전용 복구 상태 (재생 중)"), (b0, b1, "쓰기 가능한 DB (새 가지)")):
        gline(f, p, by, q, by, sw=1.0)
        gline(f, p, by - 6, p, by, sw=1.0)
        gline(f, q, by - 6, q, by, sw=1.0)
        f.text((p + q) / 2, by + 20, text, size=12, fill=GREY)
    f.text(W / 2, 22, "운영 DB 기준 · 왼쪽에서 오른쪽으로 · 아랫줄은 명령 · 설정 이름", size=12, fill=GREY)
    f.h = by + 34
    f.save("r3a-recovery-verbs")


# ---------------------------------------------------------------------------
# 시점 복구와 타임라인((b)를 넓힘)
# ---------------------------------------------------------------------------
def wal_pitr():
    f = Fig(W, 760)
    # (a) 시점 복구: cx-wal-pitr와 같다(cx-wal-life의 ①~④에 이어 ⑤ 전체 백업, ⑥ 내려받기, ⑦ 재생)
    x0, seg, n, target, kept = 120, 46, 12, 8, 10
    ys = 58
    f.text(60, ys + 14, "WAL 파일", size=12)
    for i in range(n):
        if i < kept:
            f.rect(x0 + i * seg, ys, seg, 20, rx=0, sw=1.0, fill=FILL if i < target else "#ffffff")
    cbox(f, x0 + kept * seg, ys, (n - kept) * seg, 20, ORANGE, sw=1.4)
    f.text(x0 + (kept + 1) * seg, ys - 8, "보관 전", size=12)
    ya = 120
    flow(f, [(40, ya), (790, ya)])
    f.text(778, ya + 20, "시간", size=12, fill=GREY)
    xt, xf = x0 + target * seg, x0 + n * seg
    f.line(x0, ya - 7, x0, ya + 7, sw=1.2)
    f.dot(xt, ya, r=5, sw=1.0, fill=INK)
    f.cross(xf, ya, r=6)
    f.text(x0, ya + 24, "⑤ 전체 백업", size=12)
    f.text(xt, ya + 24, "목표 시각", size=12)
    f.text(xf, ya + 24, "장애", size=12)
    gline(f, x0, ya + 30, x0, ya + 62)
    gline(f, xt, ya + 30, xt, ya + 62)
    dim(f, x0, xt, ya + 58, "⑦ WAL을 순서대로 재생")
    cyl(f, 20, ya + 90, 130, 56)
    two(f, 85, ya + 122, "백업 저장소", "전체 백업 · WAL")
    node(f, 300, ya + 94, 180, 48)
    two(f, 390, ya + 118, "복원할 DB", "빈 디스크에서 시작")
    flow(f, [(150, ya + 118), (300, ya + 118)])
    f.label(225, ya + 111, "⑥ 내려받기", size=12)
    f.text(620, ya + 116, "목표 시각 뒤의 WAL은 재생하지 않음", size=12, fill=GREY)
    sub(f, W / 2, ya + 180, "a", "시점 복구: 전체 백업 위에 WAL을 목표 시각까지")

    # (b) 타임라인: 1 → 2, 그 뒤 같은 백업에서 3, 가지 2의 앞 시점에서 4
    END = 790
    y1 = ya + 240
    bx1 = 200            # 복구(가지 1 → 2)
    bk = 300             # 가지 2 위의 전체 백업
    t1, t2 = 450, 600    # 가지 2의 앞 시점(T1)과 뒤 시점(T2)

    def tail(x, y, text=None):
        """버려진 뒤쪽. 회색 보조선(화살촉 없음)."""
        gline(f, x, y, END, y, sw=1.0)
        if text:
            f.text(END - est(text) * 1.15, y - 8, text, size=12, anchor="start", fill=GREY)

    flow(f, [(40, y1), (bx1, y1)])
    tail(bx1, y1, "1의 뒤쪽 (저장소에 남음)")
    f.text(44, y1 - 10, "타임라인 1", size=12, anchor="start")
    y2 = y1 + 64
    f.dot(bx1, y1, r=5, sw=1.0, fill=INK)
    f._path([(bx1, y1 + 5), (bx1, y2), (t2, y2)], False, 1.0, INK, arrow=False)
    tail(t2, y2, "2의 뒤쪽")
    f.text(bx1 - 10, y2 + 4.5, "2", size=13, anchor="end")
    f.text(bx1, y1 - 26, "복구 (승격)", size=12)
    # 가지 2 위의 전체 백업
    f.rect(bk - 5, y2 - 5, 10, 10, rx=0, sw=1.0, fill=INK)
    f.text(bk, y2 - 12, "전체 백업", size=12)
    y3 = y2 + 56
    y4 = y3 + 56
    f.dot(t2, y2, r=5, sw=1.0, fill=INK)
    f.dot(t1, y2, r=5, sw=1.0, fill=INK)
    f.text(t2, y2 - 12, "T2", size=12)
    f.text(t1, y2 - 12, "T1", size=12)
    # 가지 3: T2에서 갈라짐, 나중에 버려짐
    f._path([(t2, y2 + 5), (t2, y3), (700, y3)], False, 1.0, INK, arrow=False)
    tail(700, y3, "버려짐")
    f.text(t2 - 10, y3 + 4.5, "3", size=13, anchor="end")
    # 가지 4: T1에서 갈라짐, 지금 쓰는 가지
    flow(f, [(t1, y2 + 5), (t1, y4), (END, y4)])
    f.text(t1 - 10, y4 - 6, "4", size=13, anchor="end")
    f.text(END - est("지금 쓰는 가지") * 1.15 - 6, y4 - 8, "지금 쓰는 가지", size=12, anchor="start")
    # 같은 백업에서 시작(회색 보조선)
    gline(f, bk, y2 + 6, bk, y4 + 22, sw=0.8)
    f.text(bk + 6, y4 + 18, "3 · 4 모두 이 전체 백업에서 복원", size=12, anchor="start", fill=GREY)
    f.text(44, y3 + 4.5, "다시 복구할 때", size=12, anchor="start", fill=GREY)
    f.text(44, y3 + 22, "따라갈 가지를 고른다", size=12, anchor="start", fill=GREY)
    f.text(44, y3 + 40, "(기본값 latest)", size=12, anchor="start", fill=GREY)
    ty = y4 + 50
    cw_ = est("복구(승격)할 때마다 번호 +1 → 실험을 거듭한 DB는 16까지 감 (4.10 a)") + 20
    f.rect((W - cw_) / 2, ty - 16, cw_, 26, rx=0, sw=0.8, stroke=GREY)
    f.text(W / 2, ty + 1.5, "복구(승격)할 때마다 번호 +1 → 실험을 거듭한 DB는 16까지 감 (4.10 a)", size=12)
    sub(f, W / 2, ty + 42, "b", "타임라인: 복구할 때마다 갈라지는 가지")
    y = ty + 74
    legend_x(f, 20, y, [("shade", "재생한 WAL"), ("box", "보관됐지만 재생 안 함"), ("orange", "보관 전 (잃음)"),
                        ("dot", "복구 목표 시각")])
    y += 22
    gline(f, 20, y - 4, 44, y - 4, sw=1.0)
    f.text(50, y, "버려진 뒤쪽 (저장소에 남지만 그 가지에서 재생하지 않음)", size=12, anchor="start")
    f.h = y + 14
    f.save("r3a-wal-pitr")


# ---------------------------------------------------------------------------
# 알림 시간축: ④ 자리에 추정 꼬리표
# ---------------------------------------------------------------------------
def alert_timeline():
    repl = {"④ 25초의 평가는 20초까지의 값을 봄 (5초 전)":
            "④ 25초의 평가는 20초까지의 값을 봄 (5초 전) · 자리는 추정 (소스 미확인)"}
    _redraw(part_x.alert_timeline, "r3a-alert-timeline", repl)


FIGS = {
    "r3a-arrow-legend": arrow_legend,
    "r3a-questions": questions,
    "r3a-results": results,
    "r3a-recovery-verbs": recovery_verbs,
    "r3a-wal-pitr": wal_pitr,
    "r3a-alert-timeline": alert_timeline,
}
