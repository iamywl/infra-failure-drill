"""논문용 그림: 1·3·5·6장의 개념도.

모두 읽는 값이 없다. 시간 축이 있는 그림의 간격은 실제 비율이 아니다.
"""
from gen_figures import Fig
from paper_parts.style import GREY, node, doc, flow, legend

W1 = 400
W = 820
SHADE = "#e6e6e6"


def claim_vs_fact():
    """'있다'와 '된다'는 다른 사실이고, 그 사이를 실험이 잇는다."""
    f = Fig(W1, 226)
    f.text(75, 20, "있다", size=13)
    f.text(200, 20, "확인 방법", size=13, fill=GREY)
    f.text(325, 20, "된다", size=13)
    rows = [("백업 파일", "복원해 본다", "복구된다"),
            ("알림 규칙", "장애를 낸다", "알림이 온다"),
            ("설정 파일", "값을 조회한다", "적용돼 있다")]
    for i, (a, how, b) in enumerate(rows):
        y = 34 + i * 56
        node(f, 15, y, 120, 40, a)
        node(f, 265, y, 120, 40, b, shade=True)
        flow(f, [(135, y + 20), (265, y + 20)], how, at=(200, y + 14))
    legend(f, 15, 216, [("shade", "실험으로 확인한 것")])
    f.save("claim-vs-fact")


def ops_cycle():
    """일곱 영역과, 앞 영역이 뒤 영역에 남긴 것."""
    f = Fig(W1, 404)
    names = ["① 프로비저닝", "② 백업", "③ 복구 검증 · 장애 주입", "④ 관측성",
             "⑤ 알림 개선", "⑥ 하드닝 · 드리프트 점검", "⑦ 롤링 패치"]
    left = ["다시 만들 수 없는 것: DB 데이터", "복원해 본 적 없는 백업", "사람이 기억해야 할 사실 3가지",
            "장애 하나에 통지 5건", None, "밀린 보안 업데이트"]
    for i, s in enumerate(names):
        y = 8 + i * 56
        node(f, 14, y, 176, 32, s)
        if i < 6:
            flow(f, [(102, y + 32), (102, y + 56)])
            if left[i]:
                f.text(118, y + 49, left[i], size=12, anchor="start", fill=GREY)
    f.text(14, 394, "화살표 옆: 앞 영역이 남긴 것", size=12, anchor="start", fill=GREY)
    f.save("ops-cycle")


def job_outcomes():
    """작업이 끝나는 세 가지 모양과, 종료 코드로 실패가 기록되는가."""
    f = Fig(W1, 200)
    f.text(250, 20, "종료 코드", size=13)
    f.text(354, 20, "실패로 기록", size=13)
    f.line(120, 28, 120, 152, dashed=True, sw=1.0, stroke=GREY)
    f.text(120, 168, "시작", size=12)
    rows = [("성공", 110, "0", None), ("실패", 80, "0 아님", True), ("끝나지 않음", 140, "없음", False)]
    for i, (name, length, code, caught) in enumerate(rows):
        y = 50 + i * 42
        f.text(8, y + 4, name, size=13, anchor="start")
        f.rect(120, y - 6, length, 12, rx=0, sw=1.0, fill=SHADE if i == 2 else "#ffffff")
        if i == 2:
            f.line(120 + length, y, 120 + length + 26, y, dashed=True, sw=1.0)
            f.text(296, y + 4, code, size=12, anchor="start")
        else:
            f.dot(120 + length, y, r=3, sw=1.0, fill="#000000")
            f.text(120 + length + 12, y + 4, code, size=12, anchor="start")
        if caught is None:
            f.text(354, y + 4, "—", size=12)
        else:
            f.dot(354, y, r=6, sw=1.0, fill="#000000" if caught else "#ffffff")
    f.dot(20, 188, r=6, sw=1.0, fill="#000000")
    f.text(32, 192, "기록됨", size=12, anchor="start")
    f.dot(96, 188, r=6, sw=1.0)
    f.text(108, 192, "기록되지 않음", size=12, anchor="start")
    f.save("job-outcomes")


def handler_lost():
    """세 번의 실행에서 규칙 파일, 적재, 커널의 상태."""
    f = Fig(W1, 272)
    cols = (50, 165, 280)
    for x, s in zip(cols, ("규칙 파일", "적재", "커널의 규칙")):
        f.text(x + 50, 20, s, size=13)
    rows = [(("오류 있음",), ("중간에 멈춤",), False, None),
            (("고침",), ("예약됨", "실행 안 됨"), True, "같은 실행의 뒤 작업이 실패"),
            (("변경 없음",), ("예약 안 됨",), True, "실행 결과: 성공")]
    for i, (a, b, lost, note) in enumerate(rows):
        y = 34 + i * 72
        f.text(22, y + 25, "①②③"[i], size=13)
        node(f, cols[0], y, 100, 40, *a)
        node(f, cols[1], y, 100, 40, *b, dashed=lost)
        node(f, cols[2], y, 100, 40, "앞부분만", shade=True)
        f.line(cols[0] + 100, y + 20, cols[1], y + 20, sw=1.0, dashed=(i == 2))
        f.line(cols[1] + 100, y + 20, cols[2], y + 20, sw=1.0, dashed=lost)
        if note:
            f.text(cols[0], y + 57, note, size=12, anchor="start", fill=GREY)
    legend(f, 22, 262, [("shade", "파일과 다른 상태")])
    f.rect(190, 252, 22, 12, rx=0, sw=1.0, dashed=True)
    f.text(220, 262, "일어나지 않음", size=12, anchor="start")
    f.save("handler-lost")


def inhibit_gap():
    """원인 알림이 해소돼 억제가 풀린 뒤에도 평균으로 계산한 증상이 남는 구간."""
    f = Fig(W1, 214)
    x0, xa, xb = 126, 150, 276
    for x, s in ((xa, "장애"), (xb, "복구")):
        f.line(x, 26, x, 150, dashed=True, sw=1.0, stroke=GREY)
        f.text(x, 20, s, size=12)
    rows = [("DB 정지", xa, xb), ("PostgresDown", xa + 16, xb + 6), ("오류율 초과", xa + 16, xb + 66)]
    for i, (name, a, b) in enumerate(rows):
        y = 50 + i * 36
        f.text(8, y + 4, name, size=12, anchor="start")
        f.rect(a, y - 6, b - a, 12, rx=0, sw=1.0)
    y = 50 + 2 * 36
    f.rect(xb + 6, y - 6, 60, 12, rx=0, sw=1.0, fill=SHADE)
    f.dot(xb + 44, y, r=3, sw=1.0, fill="#000000")
    f.line(xb + 44, y, xb + 44, y - 20, sw=1.0)
    f.text(xb + 50, y - 16, "통지", size=12, anchor="start")
    flow(f, [(x0, 150), (386, 150)])
    f.text(364, 168, "시간", size=12, anchor="end", fill=GREY)
    legend(f, 8, 204, [("shade", "억제가 풀린 뒤에도 평균이 임계치를 넘는 구간")])
    f.save("inhibit-gap")


def two_owners():
    """같은 커널 값을 두 곳이 다르게 관리한다."""
    f = Fig(W1, 178)
    node(f, 10, 16, 116, 44, "Ansible", "하드닝 값")
    node(f, 10, 112, 116, 44, "ufw", "설정 파일의 값 0")
    node(f, 196, 64, 100, 44, "커널의 값", shade=True)
    node(f, 322, 64, 70, 44, "매번", "변경")
    flow(f, [(126, 38), (160, 38), (160, 78), (196, 78)])
    flow(f, [(126, 134), (160, 134), (160, 94), (196, 94)])
    f.text(134, 26, "적용할 때", size=12, anchor="start", fill=GREY)
    f.text(134, 152, "방화벽을 다시 읽을 때", size=12, anchor="start", fill=GREY)
    flow(f, [(296, 86), (322, 86)])
    f.text(357, 126, "멱등성 검사", size=12, fill=GREY)
    f.save("two-owners")


def eval_loop():
    """주장 → 깨뜨리는 실험 → 결과 파일 → 문서의 값 → 독립 감사 → 수정, 그리고 다시 잰다."""
    f = Fig(W, 128)
    names = ["주장", "깨뜨리는 실험", "결과 파일", "문서의 값", "독립 감사", "수정"]
    for i, s in enumerate(names):
        x = 10 + i * 138
        if i in (2, 3):
            doc(f, x, 20, 110, 44, s)
        else:
            node(f, x, 20, 110, 44, s, shade=(i == 1))
        if i < 5:
            flow(f, [(x + 110, 42), (x + 138, 42)])
    flow(f, [(755, 64), (755, 100), (203, 100), (203, 64)], "다시 잰다", at=(479, 95))
    f.save("eval-loop")


def load_pacing():
    """앞 요청을 기다리는 부하 도구는 장애 구간에 보내는 요청이 줄어 실패를 적게 센다."""
    f = Fig(W1, 232)
    a, b = 150, 290

    def row(y, gap_in, title):
        f.rect(a, y - 20, b - a, 26, rx=0, sw=0, stroke="#ffffff", fill=SHADE)
        flow(f, [(30, y), (386, y)])
        x = 38
        while x < 372:
            if a <= x < b:
                f.cross(x, y - 10, r=3)
                x += gap_in
            else:
                f.line(x, y - 14, x, y, sw=1.0)
                x += 14
        f.text(208, y + 22, title, size=13)

    row(50, 46, "(a) 앞 요청이 끝난 뒤에 보냄")
    row(138, 14, "(b) 정해진 시각에 보냄")
    f.line(30, 196, 30, 210, sw=1.0)
    f.text(40, 208, "성공한 요청", size=12, anchor="start")
    f.cross(130, 203, r=3)
    f.text(142, 208, "실패한 요청", size=12, anchor="start")
    legend(f, 230, 208, [("shade", "응답이 없는 구간")])
    f.save("load-pacing")


def three_layers():
    """선언, 상태, 동작의 세 층과 각 점검이 보는 층."""
    f = Fig(W1, 216)
    rows = [("선언", "코드 · 설정 파일"), ("상태", "서버의 실제 값"), ("동작", "장애 때의 결과")]
    for i, (name, what) in enumerate(rows):
        y = 16 + i * 68
        f.text(10, y + 25, name, size=13, anchor="start")
        node(f, 70, y, 150, 40, what, shade=(i == 2))
        if i < 2:
            f.line(145, y + 40, 145, y + 68, sw=1.0)
    # 선언 ↔ 상태
    f.line(236, 36, 248, 36, sw=1.0)
    f.line(236, 104, 248, 104, sw=1.0)
    f.line(248, 36, 248, 104, sw=1.0)
    f.text(258, 66, "멱등성 검사", size=12, anchor="start")
    f.text(258, 82, "드리프트 점검", size=12, anchor="start")
    # 동작
    f.line(236, 172, 248, 172, sw=1.0)
    f.text(258, 168, "동작 확인", size=12, anchor="start")
    f.text(258, 184, "장애 훈련", size=12, anchor="start")
    f.save("three-layers")


FIGS = {"claim-vs-fact": claim_vs_fact, "ops-cycle": ops_cycle, "job-outcomes": job_outcomes,
        "handler-lost": handler_lost, "inhibit-gap": inhibit_gap, "two-owners": two_owners,
        "eval-loop": eval_loop, "load-pacing": load_pacing, "three-layers": three_layers}
