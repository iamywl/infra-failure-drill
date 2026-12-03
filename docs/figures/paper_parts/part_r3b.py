"""논문용 그림: 학부생 검토(3회차) 반영. 3장~부록의 새 그림. 접두어 r3b-.

3회차 약속(앞 회차 약속 그대로: 선 세 가지, 색, 알림 단계 ①~⑧)
- 시나리오 이름은 흐름 글자 a~i 하나로 쓴다. 처음 a~g, 추가 h·i(밑줄과 "추가" 꼬리표).
  작업 이름(시나리오 A~D)은 대응표의 "작업 이름" 열에만 둔다.
- 복구 단계는 번호 없이 낱말 아홉 개(장애, 감지, 판단, 격리, 복원, 재생, 검증, 복귀, 사후).
- 재지 않음·이 실행에 없음은 주황 글씨, 다른 실행의 값은 † 회색.

이 파일은 part_s~part_z보다 앞에 읽힌다. 그래서 그 파일들의 그림(cw-scope-recovery 등)은 같은 이름으로 덮지 않고
새 이름으로 그린다.

그림 이름과 근거
- r3b-scenario-index    4.10절 시나리오 대응·요약표(9행). 5.2절 코드는 part_o.SCENARIOS와 부록 E.4 표 42·43,
                        각 실행 디렉터리(docs/reports/chaos, storage, alerts, restore-verify, config-restore)로 대조했다.
                        작업 이름 B는 커밋 3bf61d1(트러블슈팅 012), C는 작업 트리에만 있는 파일(커밋 전)이다.
- r3b-scope-recovery    cw-scope-recovery에 줄마다 흐름 글자 꼬리표를 단 것(발표 34장과 같은 그림).
"""
import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, flow
from paper_parts.part_x import TEAL, ORANGE, legend_x
from paper_parts.part_z import est, STEP_WORDS

W = 820

# 9행: (글자, 이름, 추가인가, 5.2절 코드, 4.5절 범위, 지나간 단계, 증명한 것, 핵심 숫자, 재지 않은 것, 작업 이름)
ROWS = [
    ("a", ("데이터 디스크", "손실"), False, ("R4",), "②",
     ["장애", "격리", "복원", "재생", "복귀", "검증", "사후"],
     ("디스크를 잃어도 백업", "· WAL로 최신 시점", "까지 복구"),
     ("손실 21건", "RPO 4.0초", "RTO 13.6초"), ("알림 · 사람 판단", "(스크립트가 바로", "복구 시작)"), "—"),
    ("b", ("주문 전체 삭제",), False, ("R5",), "③",
     ["장애", "격리", "복원", "재생", "복귀", "검증", "사후"],
     ("삭제 직전 시각 T", "까지만 되돌려 삭제", "전 주문을 지킴"),
     ("손실 0건", "(380건 중)", "RTO 14.4초"), ("알림(맞는 규칙 없음)", "· T를 찾는 시간",), "—"),
    ("c", ("저장 디스크", "1개 장애"), False, ("R6", "알림 값 A3"), "④",
     ["장애", "감지", "격리", "검증", "재생", "복귀"],
     ("사본 2개로 백업 ·", "복구 검증 통과",),
     ("down 표시 0.8초", "2/3 상태 147.3초", "OK까지 12.3초"), ("사용자 영향", "(부하 없음)", "알림(†다른 실행)"), "—"),
    ("d", ("저장소 연결", "차단"), False, ("R7", "알림 값 A4"), "—",
     ["장애", "감지", "격리", "재생", "검증", "사후"],
     ("실패가 종료 코드로", "남고, 풀면 밀린", "WAL이 올라감"),
     ("종료 코드 124 · 1", "대기 2 → 0개", "(해제 99.8초 뒤)"), ("서비스 영향", "(부하 없음)", "알림(†다른 실행)"), "—"),
    ("e", ("웹 서버 한 대의", "앱 정지"), False, ("A1",), "—",
     ["장애", "감지", "격리", "감지", "재생", "복귀"],
     ("로드밸런서가 먼저", "빼고, 알림은 사람에게", "고칠 일을 알림"),
     ("알림 77.2초", "해소 197.2초",), ("빠진 시각", "사용자 영향", "(부하 없음)"), "—"),
    ("f", ("DB 서버(VM)", "정지"), False, ("A7",), "⑤",
     ["장애", "감지", "재생", "검증", "복귀"],
     ("지표가 사라져도", "수집 상태(up) 조건", "으로 원인 알림"),
     ("알림 57.6초", "해소 237.6초",), ("서비스 복귀 시각", "잃은 데이터",), "—"),
    ("g", ("매일 복구 검증",), False, ("R1", "알림 값 A5"), "—",
     ["격리", "검증", "복원", "재생", "검증", "사후"],
     ("장애가 없어도 매일", "백업으로 실제 복구", "되는지 확인"),
     ("VM 생성부터 61.4초", "6개 항목 통과",), ("실패 때 알림", "(†다른 실행)",), "—"),
    ("h", ("설정 파일 파손",), True, ("18개 밖", "(12/3 추가)"), "—",
     ["장애", "감지", "복원", "검증", "재생", "복귀", "사후"],
     ("Restic으로 파일", "하나를 되돌려", "정상화"),
     ("Config RTO 12.2초", "(지연 5.7초 포함)", "실패 32/196건"), ("알림(0건, 짧음)", "실제 사고의", "기준 sha256"),
     "시나리오 D"),
    ("i", ("타임라인 분기", "재복구"), True, ("18개 밖", "(12/3 추가)"), "③",
     None,
     ("잘못 복구한 뒤에도", "원래 가지로 다시", "복구"),
     ("손실 0건 (203건 중)", "5214건 복귀", "중단 12.0 · 11.2초"), ("latest가 실패하는", "경우(안 해 봄)",),
     "시나리오 A"),
]
# i의 단계는 길어서 묶어 쓴다: 장애 → 판단 → (격리 → 복원 → 재생 → 검증) × 2 → 복귀 → 사후
I_STEPS = ("장애 → 판단 →", "(격리 → 복원 → 재생", "→ 검증) × 2 →", "복귀 → 사후")


def _chain(steps):
    """단계 낱말 차례를 세 단어씩 줄로 나눈다."""
    lines, cur = [], []
    for i, w in enumerate(steps):
        cur.append(w)
        if len(cur) == 3 and i < len(steps) - 1:
            lines.append(" → ".join(cur) + " →")
            cur = []
    if cur:
        lines.append(" → ".join(cur))
    return lines


def scenario_index():
    for r in ROWS:
        if r[5]:
            assert all(w in STEP_WORDS for w in r[5]), r[0]
    f = Fig(W, 800)
    # 열: (머리 두 줄, 폭)
    cols = [(("글자", ""), 28), (("이름", ""), 90), (("구분", ""), 36), (("5.2절", "코드"), 70),
            (("4.5절", "범위"), 38), (("지나간 단계", "(차례)"), 138), (("증명한 것", ""), 124),
            (("핵심 숫자", "(이 실행)"), 112), (("재지 않은 것", ""), 104), (("작업", "이름"), 64)]
    x0 = 6
    xs = []
    for _, w in cols:
        xs.append(x0)
        x0 += w
    right = x0
    top, head_h = 8, 44
    for (a, b), x, (_, w) in zip([c[0] for c in cols], xs, cols):
        f.text(x + w / 2, top + 19, a, size=13)
        if b:
            f.text(x + w / 2, top + 37, b, size=12, fill=GREY)
    y = top + head_h
    f.line(6, top, right, top, sw=1.0)
    f.line(6, y, right, y, sw=1.0)
    for k, (ch, name, add, code, scope, steps, proof, nums, notm, work) in enumerate(ROWS):
        if k == 7:
            # 처음과 추가의 경계
            f.line(6, y, right, y, sw=1.0)
        row_h = 62 if steps else 76
        cy = y + row_h / 2

        def lines(col, ls, color=INK, size=12):
            x, w = xs[col], cols[col][1]
            n = len(ls)
            for i, s in enumerate(ls):
                f.text(x + w / 2, cy - (n - 1) * 8 + i * 16 + 4, s, size=size, fill=color)
        f.text(xs[0] + 15, cy + 5, ch, size=13)
        if add:
            f.line(xs[0] + 10, cy + 8, xs[0] + 20, cy + 8, sw=1.0)
        lines(1, name)
        lines(2, ["추가" if add else "처음"], color=INK if add else GREY)
        lines(3, code, color=GREY if add else INK)
        lines(4, [scope], color=GREY if scope == "—" else INK, size=13)
        lines(5, list(I_STEPS) if steps is None else _chain(steps))
        lines(6, proof)
        lines(7, nums)
        lines(8, notm, color=ORANGE)
        lines(9, [work], color=GREY if work == "—" else INK)
        y += row_h
        f.line(6, y, right, y, sw=0.5 if k < len(ROWS) - 1 else 1.0, stroke=GREY if k < len(ROWS) - 1 else INK)
    for x in xs[1:]:
        f.line(x, top, x, y, sw=0.5, stroke=GREY)
    # 표 밑: B·C의 상태와 처음 → 추가의 연결
    y += 24
    f.text(10, y, "작업 이름 B(복원 도중 S3 단절, 트러블슈팅 012)와 C(키 교체 뒤 복구)는 이 절의 흐름도에 넣지 않았다.",
           size=12, anchor="start", fill=GREY)
    f.text(10, y + 18, "B는 12/3 커밋(3bf61d1), 결과는 docs/reports/chaos/*-mid-restore-cut-*. C는 진행 중(커밋 전).",
           size=12, anchor="start", fill=GREY)
    y += 40
    bh = 40
    node(f, 10, y, 150, bh, "처음 a~g")
    node(f, 270, y, 300, bh, "/etc 복원 미검증 ·", "잘못된 복구 뒤 재복구 미검증")
    node(f, 680, y, 130, bh, "추가 h · i")
    flow(f, [(160, y + bh / 2), (270, y + bh / 2)], "남긴 빈칸", at=(215, y + bh / 2 - 5))
    flow(f, [(570, y + bh / 2), (680, y + bh / 2)], "채움", at=(625, y + bh / 2 - 5))
    y += bh + 30
    f.text(10, y, "보통 글씨: 이 실행에서 잰 값", size=12, anchor="start")
    f.text(260, y, "주황 글씨: 재지 않음 · 안 해 봄", size=12, anchor="start", fill=ORANGE)
    f.text(470, y, "†: 다른 실행의 값", size=12, anchor="start", fill=GREY)
    f.text(600, y, "밑줄 글자: 추가", size=12, anchor="start")
    f.h = y + 12
    f.save("r3b-scenario-index")


# ---------------------------------------------------------------------------
# 4.5절 장애 범위: cw-scope-recovery에 흐름 글자 꼬리표
# ---------------------------------------------------------------------------
SCOPE_TAGS = [("①", "흐름도 없음"), ("②", "a"), ("③", "b · i"), ("④", "c"), ("⑤", "f"), ("⑥", "흐름도 없음"),
              ("⑦", "흐름도 없음"), ("탈취", "흐름도 없음"), ("키", "흐름도 없음")]


def scope_recovery():
    from paper_parts import part_y
    orig = Fig.save
    extra_w = 120

    def save(self, name):
        x = self.w + 4
        self.w += extra_w
        self.text(x + 50, 22, "4.10절 흐름", size=13, fill=GREY)
        ys = [56 + 50 * i for i in range(7)] + [440, 490]
        for (_, tag), cy in zip(SCOPE_TAGS, ys):
            if tag == "흐름도 없음":
                self.text(x + 50, cy + 5, tag, size=12, fill=GREY)
                continue
            parts = tag.split(" · ")
            cx = x + 50 - (len(parts) - 1) * 14
            for j, p in enumerate(parts):
                self.text(cx + j * 28, cy + 5, p, size=13)
                if p == "i":
                    self.line(cx + j * 28 - 4, cy + 8, cx + j * 28 + 4, cy + 8, sw=1.0)
                if j:
                    self.text(cx + j * 28 - 14, cy + 5, "·", size=13, fill=GREY)
        self.text(x + 50, self.h - 12, "밑줄 = 추가", size=12, fill=GREY)
        orig(self, "r3b-scope-recovery")

    Fig.save = save
    try:
        part_y.FIGS["cw-scope-recovery"]()
    finally:
        Fig.save = orig


FIGS = {
    "r3b-scenario-index": scenario_index,
    "r3b-scope-recovery": scope_recovery,
}
