"""논문용 그림: 학부생 검토(4회차) 반영. 초록~2.3절의 그림. 접두어 r4a-.

4회차 결정을 따른다(3회차 약속 그대로: 선 세 가지, 출처 표식 세 가지, 칸 머리 낱말 아홉 개, 색 청록·주황·회색).
- 번호 기호 세 가지(결정 1).
    숫자 든 검은 원 1, 2, 3   = 그림 안의 상자에서 일이 일어난 차례(흐름도 상자 옆).
    칸 아래 원 없는 회색 숫자 = 미니 지도('이 시나리오의 차례')의 단계 차례. 차례 화살표를 함께 그리고,
                               거꾸로 가는 칸은 아래로 돌아가는 화살표로 그린다.
    ①②③                     = 차례가 아닌 목록 번호(그림마다 따로).
  검은 원을 다른 뜻으로 쓰지 않는다. 표의 "근거 있음"은 검은 사각형, 시간 위의 시점은 짧은 세로 눈금으로 그린다.
- 용어는 "타임라인(TL)" 하나(결정 4). "가지"는 2.1절 본문의 비유 한 번뿐이고 그림에는 쓰지 않는다.
- 한계는 주황 테두리 상자(글씨는 검정). 주황 글씨는 "재지 않음" 전용이다.

part_r3a(r3a-)보다 뒤에 읽히므로 r3a-arrow-legend, r3a-recovery-verbs, r3a-wal-pitr은 같은 이름으로 덮어 그린다
(보고서의 다른 절도 같은 이름을 가리킨다). part_x(cx-)는 이 파일보다 뒤라 덮을 수 없어 새 이름으로 그린다.

그림 이름
- r3a-arrow-legend     (덮어 그림) (b)를 번호 기호 세 가지와 작은 예시(미니 지도 + 상자 흐름)로
- r3a-recovery-verbs   (덮어 그림) "타임라인 번호 +1" → "TL 번호 +1", "새 가지" → "새 TL"
- r3a-wal-pitr         (덮어 그림) TL 용어, 시점은 세로 눈금, (c) 12/3 실행의 시작 TL 막대
- r4a-exit-codes       restore_command 래퍼가 받은 값 → 돌려준 값(0 · 1 · 74 · 124 · 126 · 137)
- r4a-trust-boundary   cx-trust-boundary에 옛 키 목록 열과 Restic 스냅샷 출처 한계를 더함
- r4a-job-mapping      cx-job-mapping의 "근거 있음" 검은 원 → 검은 사각형

근거
- 시작 TL: docs/reports/chaos/20261203-*/summary.md의 "시작 타임라인"(024158 = 2, 024519 = 4, 030304 = 6,
  032636 = 7, 034022 = 9, 035439 = 11, 035844 = 12, 040147 = 13, 040810 = 14). 024158·024519는 "타임라인 2 → 3 → 4",
  "4 → 5 → 6" 판정 줄의 첫 값.
- 종료 코드: ansible/roles/walg/files/ti-wal-restore(0 → 0, 74 → 1, 1이고 keyring이 있으면 옛 키로 다시, 그 밖 → 126,
  "PostgreSQL은 126 이상을 셸 오류로 보고 복구를 중단한다"). 옛 키 재시도는 커밋 0a45fe1에서 더함.
- 옛 키 목록: ansible/roles/walg/tasks/main.yml(DB 서버), ansible/restore-verify.yml(격리 VM),
  ansible/key-restore-check.yml(격리 VM, use_keyring일 때). 내용은 group_vars의 walg_keyring_content
  (ansible/.secrets/walg_encryption_key.v* 전부).
- Restic --host: ansible/roles/restic/templates/ti-file-backup.sh.j2(--host), 계정·암호는 모든 VM이 공유
  (docs/stages/08-additional-recovery-scenarios.md "--host는 출처를 보증하지 않는다").
"""
import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, cyl, actor, doc, diamond, flow, sub
from paper_parts import part_x, part_r3a
from paper_parts.part_v import conn, two
from paper_parts.part_x import TEAL, ORANGE, cbox, gline, dim, legend_x
from paper_parts.part_r3a import est, seq, ref_box, nm_box, _redraw

W = 820
STEP_WORDS = ["장애", "감지", "판단", "격리", "복원", "재생", "검증", "복귀", "사후"]


def tick(f, x, y, h=9, sw=2.4):
    """시간 위의 시점. 짧은 세로 눈금(검은 원은 차례에만 쓴다)."""
    f.line(x, y - h, x, y + h, sw=sw)


def mini_map(f, x0, y0, width, order, back=None):
    """미니 지도('이 시나리오의 차례'). 지난 칸은 회색 채움, 칸 아래 원 없는 회색 숫자가 단계 차례.
    바로 옆 칸은 틈의 화살표, 건너뛰면 위로, 거꾸로 가면 아래로 돌아가는 화살표."""
    gap, bh = 8, 24
    bw = (width - gap * 8) / 9
    bx = {w: x0 + i * (bw + gap) for i, w in enumerate(STEP_WORDS)}
    visits = {}
    for k, w in enumerate(order, 1):
        visits.setdefault(w, []).append(k)
    for w in STEP_WORDS:
        on = w in visits
        f.rect(bx[w], y0, bw, bh, rx=0, sw=1.0, stroke=INK if on else GREY, fill=FILL if on else "#ffffff")
        f.text(bx[w] + bw / 2, y0 + 16.5, w, size=12, fill=INK if on else GREY)
        if on:
            f.text(bx[w] + bw / 2, y0 + bh + 14, ", ".join(str(k) for k in visits[w]), size=11, fill=GREY)
    drawn = set()
    for k in range(len(order) - 1):
        a, b = STEP_WORDS.index(order[k]), STEP_WORDS.index(order[k + 1])
        if (a, b) in drawn:
            continue
        drawn.add((a, b))
        xa, xb = bx[order[k]], bx[order[k + 1]]
        if b == a + 1:
            f._path([(xa + bw, y0 + bh / 2), (xb, y0 + bh / 2)], False, 1.0, INK, arrow=True)
        elif b > a:
            yy = y0 - 8
            f._path([(xa + bw * 0.7, y0), (xa + bw * 0.7, yy), (xb + bw * 0.3, yy), (xb + bw * 0.3, y0)],
                    False, 1.0, INK, arrow=True)
        else:
            yy = y0 + bh + 26
            f._path([(xa + bw * 0.12, y0 + bh), (xa + bw * 0.12, yy), (xb + bw * 0.88, yy), (xb + bw * 0.88, y0 + bh)],
                    False, 1.0, INK, arrow=True)
            if back:
                f.text((xa + xb + bw) / 2, yy + 17, back, size=12, fill=GREY)
    return bx, bw


# ---------------------------------------------------------------------------
# 그림 읽는 법: (b) 번호 기호 세 가지와 예시
# ---------------------------------------------------------------------------
LISTS = [
    ("운영 사이클의 일곱 영역", "① ~ ⑦", "1장"),
    ("2.1절 개념 그림", "① ~ ⑭", "2.1절 제목"),
    ("WAL의 일생 · 시점 복구", "① ~ ⑦", "2.1절 ⑦ ⑧"),
    ("SSH 통로", "① ~ ④", "2.1 · 2.3절"),
    ("알림 단계", "① ~ ⑧", "2.1절, 모든 알림 그림"),
    ("장애 범위", "① ~ ⑦", "4.5절"),
    ("흐름도 상자의 일 차례", "검은 원 1, 2, 3", "4.10절 흐름도"),
    ("미니 지도의 단계 차례", "칸 아래 회색 숫자", "4.10절 흐름도 위"),
]
RECOVERY_WORDS = "장애 · 감지 · 판단 · 격리 · 복원 · 재생 · 검증 · 복귀 · 사후"


def numbering(f, y):
    """(b) 번호 기호 세 가지. y는 시작 높이, 끝 높이를 돌려준다."""
    # 줄 1: 검은 원
    for k in range(3):
        seq(f, 58 + k * 22, y, k + 1)
    f.text(150, y + 4.5, "그림 안의 상자에서 일이 일어난 차례 (흐름도 상자 옆, 그림마다 1부터)", size=13, anchor="start")
    y += 34
    # 줄 2: 미니 지도의 회색 숫자
    for k, w in enumerate(("감지", "복원")):
        x = 38 + k * 54
        f.rect(x, y - 12, 40, 20, rx=0, sw=1.0, fill=FILL)
        f.text(x + 20, y + 3, w, size=11)
        f.text(x + 20, y + 21, str(k + 1), size=11, fill=GREY)
    f._path([(78, y - 2), (92, y - 2)], False, 1.0, INK, arrow=True)
    f.text(150, y + 4.5, "미니 지도의 단계 차례: 칸 아래 원 없는 회색 숫자와 차례 화살표", size=13, anchor="start")
    y += 44
    # 줄 3: 목록 번호
    f.text(80, y + 4.5, "① ② ③", size=13)
    f.text(150, y + 4.5, "차례가 아닌 목록 번호. 그림마다 따로이고 뜻은 범례 · 캡션에", size=13, anchor="start")
    y += 30

    # 예시: 흐름도 한 장의 위(미니 지도)와 아래(상자 흐름)
    zx, zw = 30, 760
    zy = y
    zh = 300
    f.rect(zx, zy, zw, zh, rx=0, sw=0.8, stroke=GREY)
    f.text(zx + 8, zy + 17, "예: 흐름도 한 장 (꾸민 차례, 실제 실행 아님)", size=12, anchor="start", fill=GREY)
    my = zy + 52
    f.text(zx + 12, my + 8, "이 시나리오의", size=12, anchor="start", fill=GREY)
    f.text(zx + 12, my + 24, "차례", size=12, anchor="start", fill=GREY)
    order = ["장애", "감지", "복원", "재생", "검증", "복원", "재생", "검증", "복귀"]
    mini_map(f, zx + 110, my, zw - 126, order, back="검증 실패 → 다시 복원")
    f.text(zx + 12, my + 82, "회색 숫자 = 단계 차례 (복원 칸을 3번째와 6번째에 지남)", size=12, anchor="start", fill=GREY)
    # 아래: 상자 흐름과 검은 원
    by = my + 118
    node(f, zx + 40, by, 130, 46)
    two(f, zx + 105, by + 22, "운영", "Ansible")
    node(f, zx + 300, by, 150, 46)
    two(f, zx + 375, by + 22, "DB 서버", "재생 → 쓰기 가능")
    cyl(f, zx + 580, by - 4, 140, 54)
    two(f, zx + 650, by + 26, "백업 저장소", "전체 백업 · WAL")
    flow(f, [(zx + 170, by + 23), (zx + 300, by + 23)], "멈춤 · 복원 명령", at=(zx + 235, by + 16))
    flow(f, [(zx + 580, by + 23), (zx + 450, by + 23)], "내려받기", at=(zx + 515, by + 16))
    seq(f, zx + 235, by + 40, 1)
    seq(f, zx + 515, by + 40, 2)
    seq(f, zx + 375, by + 62, 3)
    f.text(zx + zw / 2, by + 92, "검은 원 = 이 상자들에서 일이 일어난 차례 (명령 → 내려받기 → 재생)",
           size=12, fill=GREY)
    f.text(zx + zw / 2, by + 110, "위의 회색 숫자(단계 차례)와 따로 센다", size=12, fill=GREY)
    y = zy + zh + 30

    # 목록별 기호
    cx = [40, 300, 470]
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
    f.text(cx[0], y, f"복구 단계 이름(번호 없음): {RECOVERY_WORDS}", size=12, anchor="start")
    y += 18
    f.text(cx[0], y, "같은 단계가 두 번이면 괄호로: 감지(로드밸런서) · 감지(알림)", size=12, anchor="start", fill=GREY)
    y += 26
    return y


def arrow_legend():
    """r3a-arrow-legend와 같되 (b)만 번호 기호 세 가지로 바꾼다. (a)(c)~(f)는 part_r3a와 같다."""
    f = Fig(W, 1600)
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

    # (b) 번호 기호 세 가지
    y += 40
    y = numbering(f, y)
    sub(f, W / 2, y + 6, "b", "번호 기호 세 가지와 목록별 기호")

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
    marks = [("dash", "필요할 때만 있음", "복원 VM · 격리 VM의 DB"), ("bold", "다시 만들 수 없음", "운영 DB 데이터"),
             ("teal", "통과 · 해 봄 · 해결", ""), ("orange", "문제 · 안 해 봄 · 한계", "글씨는 검정"),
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
                     (xs[2], "재지 않음 · 이 실행에 없음", "주황 글씨 (이 뜻으로만)")):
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
# 복구 동사 한 줄: TL 용어
# ---------------------------------------------------------------------------
def recovery_verbs():
    repl = {"타임라인 번호 +1": "TL 번호 +1", "쓰기 가능한 DB (새 가지)": "쓰기 가능한 DB (새 TL)"}
    _redraw(part_r3a.recovery_verbs, "r3a-recovery-verbs", repl)


# ---------------------------------------------------------------------------
# 시점 복구와 타임라인(TL): 시점은 세로 눈금, (c) 실험을 거듭하면 TL 번호가 커진다
# ---------------------------------------------------------------------------
# 12/3 실행의 시작 TL(각 실행의 summary.md "시작 타임라인", i는 판정 줄의 첫 값)
TL_RUNS = [("02:41", "i", 2), ("02:45", "i", 4), ("03:03", "j", 6), ("03:26", "j", 7), ("03:40", "j", 9),
           ("03:54", "j", 11), ("03:58", "j", 12), ("04:01", "j", 13), ("04:08", "j", 14)]


def wal_pitr():
    f = Fig(W, 1100)
    # (a) 시점 복구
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
    tick(f, xt, ya)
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

    # (b) 타임라인(TL): 1 → 2, 그 뒤 같은 백업에서 3, TL 2의 앞 시점에서 4
    END = 790
    y1 = ya + 240
    bx1 = 200
    bk = 300
    t1, t2 = 450, 600

    def tail(x, y, text=None):
        gline(f, x, y, END, y, sw=1.0)
        if text:
            f.text(END - est(text) * 1.15, y - 8, text, size=12, anchor="start", fill=GREY)

    flow(f, [(40, y1), (bx1, y1)])
    tail(bx1, y1, "TL 1의 뒤쪽 (저장소에 남음)")
    f.text(44, y1 - 10, "TL 1", size=12, anchor="start")
    y2 = y1 + 64
    f._path([(bx1, y1), (bx1, y2), (t2, y2)], False, 1.0, INK, arrow=False)
    tail(t2, y2, "TL 2의 뒤쪽")
    f.text(bx1 - 12 - est("TL 2", 13), y2 + 4.5, "TL 2", size=13, anchor="start")
    f.text(bx1, y1 - 26, "복구 (승격)", size=12)
    f.rect(bk - 5, y2 - 5, 10, 10, rx=0, sw=1.0, fill=INK)
    f.text(bk, y2 - 12, "전체 백업", size=12)
    y3 = y2 + 56
    y4 = y3 + 56
    tick(f, t2, y2, h=8)
    tick(f, t1, y2, h=8)
    f.text(t2, y2 - 14, "T2", size=12)
    f.text(t1, y2 - 14, "T1", size=12)
    f._path([(t2, y2), (t2, y3), (700, y3)], False, 1.0, INK, arrow=False)
    tail(700, y3, "버려짐")
    f.text(t2 - 12 - est("TL 3", 13), y3 + 4.5, "TL 3", size=13, anchor="start")
    flow(f, [(t1, y2), (t1, y4), (END, y4)])
    f.text(t1 - 12 - est("TL 4", 13), y4 - 6, "TL 4", size=13, anchor="start")
    f.text(END - est("지금 쓰는 TL") * 1.15 - 6, y4 - 8, "지금 쓰는 TL", size=12, anchor="start")
    gline(f, bk, y2 + 6, bk, y4 + 22, sw=0.8)
    f.text(bk + 6, y4 + 18, "TL 3 · 4 모두 이 전체 백업에서 복원", size=12, anchor="start", fill=GREY)
    f.text(44, y3 + 4.5, "다시 복구할 때", size=12, anchor="start", fill=GREY)
    f.text(44, y3 + 22, "따라갈 TL을 고른다", size=12, anchor="start", fill=GREY)
    f.text(44, y3 + 40, "(기본값 latest)", size=12, anchor="start", fill=GREY)
    ty = y4 + 52
    sub(f, W / 2, ty, "b", "타임라인(TL): 승격할 때마다 번호 +1")

    # (c) 실험을 거듭하면 TL 번호가 커진다: 12/3 실행의 시작 TL
    top = ty + 48
    ax0, ax1 = 130, 700
    base = top + 170
    unit = 10.5
    f.text(W / 2, top - 8, "TL = 이 DB가 복구 · 승격할 때마다 1씩 느는 번호 (실험을 거듭해 실행마다 다름)",
           size=12, fill=GREY)
    f.line(ax0, base, ax1, base, sw=1.0)
    f.line(ax0, base, ax0, base - 16 * unit, sw=1.0)
    for v in (0, 5, 10, 15):
        f.line(ax0 - 5, base - v * unit, ax0, base - v * unit, sw=1.0)
        f.text(ax0 - 10 - est(str(v)), base - v * unit + 4.5, str(v), size=12, anchor="start")
    f.text(ax0 - 50, base - 8 * unit - 8, "시작", size=12, anchor="middle")
    f.text(ax0 - 50, base - 8 * unit + 10, "TL", size=12, anchor="middle")
    step = (ax1 - ax0) / len(TL_RUNS)
    bw = step * 0.56
    for k, (hm, letter, tl) in enumerate(TL_RUNS):
        cx = ax0 + step * (k + 0.5)
        f.rect(cx - bw / 2, base - tl * unit, bw, tl * unit, rx=0, sw=1.0, fill=FILL)
        f.text(cx, base - tl * unit - 6, str(tl), size=12)
        f.text(cx, base + 18, hm, size=12, fill=GREY)
        f.text(cx, base + 35, letter, size=12, fill=GREY)
    f.text(ax1 + 10, base + 18, "시각", size=12, anchor="start", fill=GREY)
    f.text(ax1 + 10, base + 35, "흐름", size=12, anchor="start", fill=GREY)
    sub(f, W / 2, base + 72, "c", "실험을 거듭하면 TL 번호가 커진다 (12/3 실행 9번의 시작 TL)")
    y = base + 104
    legend_x(f, 20, y, [("shade", "재생한 WAL"), ("box", "보관됐지만 재생 안 함"), ("orange", "보관 전 (잃음)")])
    tick(f, 560, y - 4, h=7)
    f.text(572, y, "시점 (목표 시각 · T1 · T2)", size=12, anchor="start")
    y += 22
    gline(f, 20, y - 4, 44, y - 4, sw=1.0)
    f.text(50, y, "버려진 뒤쪽 (저장소에 남지만 그 TL에서 재생하지 않음)", size=12, anchor="start")
    f.h = y + 14
    f.save("r3a-wal-pitr")


# ---------------------------------------------------------------------------
# restore_command 래퍼의 종료 코드: 받은 값 → 돌려준 값
# ---------------------------------------------------------------------------
EXIT_ROWS = [
    # (받은 값, 받은 값의 뜻, 래퍼가 하는 일 또는 None, 돌려준 값, PostgreSQL이 하는 일, 색)
    ("0", "받음", None, "0", "다음 WAL을 재생", None),
    ("74", "저장소에 없음", None, "1", "WAL의 끝 · 복구를 마침", None),
    ("1", "원인 불명 (키 다름 · SIGTERM으로 끊김 등)", "옛 키 목록으로 한 번씩 다시", "0 / 126",
     "되면 0 · 모두 실패 126", "teal"),
    ("124 · 137 등", "제한 시간 초과 · 강제 종료(128 + 9)", None, "126", "복구 중단 (안전한 중단)", "teal"),
]


def exit_codes():
    f = Fig(W, 420)
    hx = [20, 124, 370, 566, 646]
    y = 22
    for x, t in zip(hx, ("받은 값", "뜻 (wal-g · timeout이 끝난 값)", "래퍼가 하는 일", "돌려준 값", "PostgreSQL")):
        f.text(x, y, t, size=12, anchor="start", fill=GREY)
    gline(f, 14, y + 10, 806, y + 10)
    y += 28
    rh = 46
    for code, meaning, act, ret, pg, color in EXIT_ROWS:
        node(f, hx[0], y, 92, rh - 10)
        f.text(hx[0] + 46, y + 23, code, size=13)
        f.text(hx[1], y + 22, meaning, size=12, anchor="start")
        if act:
            w = est(act) + 16
            doc(f, hx[2], y - 2, w, rh - 6)
            f.text(hx[2] + w / 2, y + 22, act, size=12)
        else:
            f._path([(hx[2], y + 18), (hx[3] - 12, y + 18)], False, 1.0, INK, arrow=True)
        rw = 64
        if color == "teal":
            cbox(f, hx[3] - 6, y, rw, rh - 10, TEAL)
        else:
            node(f, hx[3] - 6, y, rw, rh - 10)
        f.text(hx[3] - 6 + rw / 2, y + 23, ret, size=13)
        f.text(hx[4], y + 22, pg, size=12, anchor="start")
        y += rh
    gline(f, 14, y, 806, y)
    y += 24
    f.text(20, y, "126 이상이면 PostgreSQL은 셸 오류로 보고 복구를 중단한다 (ti-wal-restore 주석) · 125 이하의 0 아닌 값은 \"그 WAL은 없다\"",
           size=12, anchor="start", fill=GREY)
    y += 20
    f.text(20, y, "옛 키 재시도는 k(키 교체) 때 더했다(커밋 0a45fe1). j(복원 도중 S3 단절) 실행 때는 없어서 1이 곧바로 126이 됐다",
           size=12, anchor="start", fill=GREY)
    y += 18
    cbox(f, 20, y, 786, 34, ORANGE, "고치기 전 (래퍼 없음, wal-fetch를 바로 부름): 끊긴 내려받기의 1도 \"그 WAL은 없다\"로 받아 그 자리에서 승격 → 반쪽 데이터")
    y += 56
    legend_x(f, 20, y, [("teal", "안전한 중단 (복구를 멈추고 원래 디렉터리를 남김)"), ("orange", "문제")])
    f.h = y + 14
    f.save("r4a-exit-codes")


# ---------------------------------------------------------------------------
# 신뢰 경계: 옛 키 목록 열, Restic 스냅샷 출처 한계
# ---------------------------------------------------------------------------
def trust_boundary():
    f = Fig(W, 700)
    cols = [("DB 백업", "pg-backups", "cyl"), ("설정 파일 백업", "file-backups", "cyl"),
            ("감사 로그", ":9200 인증 없음", "cyl"), ("가진 키", "지금 키", "doc"),
            ("옛 키 목록", "keyring 파일", "doc"), ("호스트로", "키 원본이 있는 곳", "node")]
    rows = [
        ("웹 · LB · 관측 VM", "하나를 빼앗김", ["✕", "읽기 · 지우기", "읽기 · 지우기", "Restic 암호", "✕", "예외 포트만"]),
        ("DB 서버", "ti-db-1을 빼앗김", ["읽기 · 지우기", "읽기 · 지우기", "읽기 · 지우기", "WAL-G · Restic", "옛 키 전부", "예외 포트만"]),
        ("복원 VM", "검증 중에 빼앗김", ["읽기만", "✕", "✕", "WAL-G 키", "옛 키 전부", "예외 포트만"]),
        ("호스트", "ansible/.secrets/", ["전부", "전부", "전부", "모든 키의 원본", "v1, v2 … 원본", "—"]),
    ]
    lx, lw = 10, 150
    cx0, cw = 166, 108
    hh, rh = 74, 56
    for j, (a, b, kind) in enumerate(cols):
        x = cx0 + j * cw + 5
        if kind == "cyl":
            cyl(f, x, 8, cw - 10, 60)
            two(f, x + (cw - 10) / 2, 42, a, b, size=12)
        elif kind == "doc":
            doc(f, x, 12, cw - 10, 52)
            two(f, x + (cw - 10) / 2, 38, a, b, size=12)
        else:
            node(f, x, 12, cw - 10, 52)
            two(f, x + (cw - 10) / 2, 38, a, b, size=12)
    y = hh + 10
    right = cx0 + len(cols) * cw
    f.line(lx, y, right, y, sw=1.0)
    for name, cond, cells in rows:
        node(f, lx, y + 6, lw, rh - 12)
        two(f, lx + lw / 2, y + rh / 2, name, cond)
        for j, s in enumerate(cells):
            cx = cx0 + j * cw + cw / 2
            if s == "✕":
                f.cross(cx, y + rh / 2, r=6)
            elif s == "—":
                f.text(cx, y + rh / 2 + 4.5, s, size=12, fill=GREY)
            else:
                risky = ("지우기" in s or s == "전부") and j < 3 or s == "예외 포트만" or s == "옛 키 전부"
                w = min(cw - 8, est(s) + 14)
                if risky:
                    cbox(f, cx - w / 2, y + rh / 2 - 13, w, 26, ORANGE)
                else:
                    f.rect(cx - w / 2, y + rh / 2 - 13, w, 26, rx=0, sw=1.0)
                f.text(cx, y + rh / 2 + 4.5, s, size=12)
        y += rh
        f.line(lx, y, right, y, sw=0.5, stroke=GREY)
    for j in range(len(cols) + 1):
        f.line(cx0 + j * cw, hh + 10, cx0 + j * cw, y, sw=0.5, stroke=GREY)
    # 칸 아래 이름표: 이유와 한계(한계는 주황 테두리, 글씨는 검정)
    y += 20
    NH = 92
    notes = [
        ("doc", 196, ["비밀 파일은 스냅샷 제외", "/etc/wal-g · /etc/restic 등", "→ 웹 VM은 DB 백업 키를", "못 꺼냄"]),
        ("orange", 226, ["Restic 스냅샷 출처", "계정 · 암호를 모든 VM이 공유", "→ 아무 VM이나 남의 이름(--host)", "으로 올릴 수 있어 출처 보증 못 함"]),
        ("orange", 212, ["옛 키 목록 (키 교체 뒤)", "DB 서버 · 복원 VM에 퍼짐", "→ 빼앗기면 교체 전 백업도", "풀림 (교체가 옛 키를 못 거둠)"]),
        ("node", 136, ["예외 포트", "DNS · DHCP", "ping · Samba"]),
    ]
    gap = (806 - lx - sum(w for _, w, _ in notes)) / (len(notes) - 1)
    nx = lx
    for kind, w, lines in notes:
        if kind == "doc":
            doc(f, nx, y, w, NH)
        elif kind == "orange":
            cbox(f, nx, y, w, NH, ORANGE)
        else:
            node(f, nx, y, w, NH)
        for k, s in enumerate(lines):
            f.text(nx + w / 2, y + 22 + k * 19, s, size=13 if k == 0 else 12, fill=INK if k == 0 else GREY)
        nx += w + gap
    y += NH + 30
    legend_x(f, lx, y, [("orange", "지울 수 있음 · 열린 틈 · 한계")])
    xx = lx + 30 + est("지울 수 있음 · 열린 틈 · 한계") + 24
    f.cross(xx, y - 4, r=5)
    f.text(xx + 14, y, "닿지 않거나 권한 없음", size=12, anchor="start")
    f.text(806 - est("코드의 권한 설정 · 12/3 조회로 판단 · 실제로 지워 보지는 않음") * 1.05, y, "코드의 권한 설정 · 12/3 조회로 판단 · 실제로 지워 보지는 않음", size=12, anchor="start", fill=GREY)
    f.h = y + 14
    f.save("r4a-trust-boundary")


# ---------------------------------------------------------------------------
# 공고 업무와 근거: "근거 있음" 검은 원 → 검은 사각형
# ---------------------------------------------------------------------------
def job_mapping():
    orig_dot, orig_save = Fig.dot, Fig.save

    def dot(self, x, y, r=5, sw=1.5, fill="#ffffff", dashed=False):
        if fill == INK and r >= 6:
            self.rect(x - r, y - r, 2 * r, 2 * r, rx=0, sw=sw, fill=INK)
        else:
            orig_dot(self, x, y, r=r, sw=sw, fill=fill, dashed=dashed)

    def save(self, name):
        orig_save(self, "r4a-job-mapping")

    Fig.dot, Fig.save = dot, save
    try:
        part_x.job_mapping()
    finally:
        Fig.dot, Fig.save = orig_dot, orig_save


FIGS = {
    "r3a-arrow-legend": arrow_legend,
    "r3a-recovery-verbs": recovery_verbs,
    "r3a-wal-pitr": wal_pitr,
    "r4a-exit-codes": exit_codes,
    "r4a-trust-boundary": trust_boundary,
    "r4a-job-mapping": job_mapping,
}
