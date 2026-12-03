"""8단계(추가 복구 시나리오 A~D) 단계 문서의 그림. 접두어 s8-.

단계 문서: docs/stages/08-additional-recovery-scenarios.md. 흐름 A·D는 보고서 그림(cz-i-, cz-h-)을 그대로 가리키고,
여기서는 처음 시나리오와의 차이, 흐름 B·C(같은 Swim 양식), restore_command 래퍼의 판단, 시나리오마다의 결과 그래프를 그린다.

표기 약속(docs/review/rounds/03-*.md, docs/HANDOFF.md)
- 흐름도 칸 머리는 복구 단계 낱말 아홉 개(장애, 감지, 판단, 격리, 복원, 재생, 검증, 복귀, 사후). 번호를 붙이지 않는다.
- 검은 원 1, 2, 3 = 그 시나리오에서 일어난 차례(위의 지도). ①②③ = 그 그림 안 목록 번호.
- 선 세 가지: 진한 실선 = 데이터·요청·결과, 회색 꺾쇠 = 연결을 거는 쪽, 점선 + ✕ = 막힌 길.
- 청록 = 통과·해결, 주황 = 문제·장애·안 해 봄, 회색 = 중립. 굵은 테두리 = DB 데이터, 점선 테두리 = 필요할 때만 있는 VM.
- 다른 실행의 값은 오른쪽 여백의 † 참고 상자(화살표 없음).

그림과 근거(실행 ID는 결과 디렉터리 이름, 시각은 UTC)
- s8-why-added      처음 시나리오(3단계)가 확인한 것과 비어 있던 곳. 읽는 값 없음(3단계 문서 그림 43·49, 2단계 그림 42를 보고 그림)
- s8-b-flow         docs/reports/chaos/20261203-035439-mid-restore-cut-replay (고친 뒤, 재생 중 단절을 그대로 둠)
- s8-c-flow         docs/reports/key-rotation/20261203-050413 (c5) + 20261203-053105-recheck (r1)
- s8-wal-restore    ansible/roles/walg/files/ti-wal-restore 의 판단(종료 코드). 읽는 값 없음
- s8-a-result       chaos/20261203-024158-timeline-branch, chaos/20261203-024519-timeline-branch-latest 의 result.json(loadgen.zones)
- s8-b-result       chaos/*-mid-restore-cut-{replay,replay-kill,fetch}/events.jsonl, result.json (수동 실행 032636 제외)
- s8-c-result       key-rotation/*/case-*.json
- s8-d-result       config-restore/2026120[3]-0224*~0233*(상태 점검을 계속 돌린 판 4회)/events.jsonl, result.json
"""
import json
from pathlib import Path

from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL
from paper_parts.part_v import tw
from paper_parts.part_x import TEAL, ORANGE, legend_x
from paper_parts.part_z import Swim, LH, est

REPO = Path(__file__).resolve().parents[3]
REP = REPO / "docs" / "reports"
W = 820


def _json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def _events(d):
    """events.jsonl → {이름: [시각...]} (같은 이름이 여러 번이면 차례대로)."""
    out = {}
    for line in (Path(d) / "events.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            e = json.loads(line)
            out.setdefault(e["event"], []).append((float(e["t"]), e.get("value", "")))
    return out


def _hms(t, ms=True):
    import datetime as dt
    s = dt.datetime.fromtimestamp(t, dt.timezone.utc)
    return s.strftime("%M:%S.") + str(s.microsecond // 100000) if ms else s.strftime("%M:%S")


def rtext(f, x, y, s, size=12, fill=INK):
    """오른쪽 끝을 x에 맞춘 글(Fig.text는 middle과 start만 안다)."""
    f.text(x - est(s, size), y, s, size=size, anchor="start", fill=fill)


def _box(f, x, y, w, h, lines, stroke=INK, sw=1.0, color=INK, fill="#ffffff", dashed=False):
    f.rect(x, y, w, h, rx=0, sw=sw, stroke=stroke, fill=fill, dashed=dashed)
    n = len(lines)
    top = y + h / 2 - (n - 1) * 8 + 4.5
    for i, s in enumerate(lines):
        c = color if i == 0 else GREY
        if isinstance(s, tuple):
            c, s = s
        f.text(x + w / 2, top + 16 * i, s, size=12 if i else 13, fill=c)


# ---------------------------------------------------------------------------
# 처음 시나리오와 무엇이 다른가
# ---------------------------------------------------------------------------
def why_added():
    rows = [
        ("A", ["복구는 한 번", "목표 시점은 맞다고 가정"], ["잘못된 시점으로", "되살렸다면?"],
         ["타임라인 분기 재복구", "chaos/timeline-branch-drill.sh"]),
        ("B", ["저장소 장애는", "백업 도중에만 (흐름 d)"], ["복원 도중에", "저장소가 끊기면?"],
         ["복원 도중 S3 단절", "chaos/mid-restore-cut.sh"]),
        ("C", ["키는 틀린 키만", "(wrong_key)"], ["정상적인 키 교체 뒤에도", "되살아나나?"],
         ["키 교체 뒤 복구", "chaos/key-rotation-restore.sh"]),
        ("D", ["/etc 백업은 받기만", "파일 1개 손 복원 (2단계)"], ["설정이 망가져", "서비스가 멈추면?"],
         ["/etc 설정 파손 → Restic 복원", "chaos/etc-config-restore.sh"]),
    ]
    f = Fig(W, 520)
    x1, w1 = 40, 210
    x2, w2 = 300, 200
    x3, w3 = 550, 250
    y0, rh, bh = 70, 92, 62
    f.text(x1 + w1 / 2, 30, "처음 시나리오 (3단계)", size=13)
    f.text(x1 + w1 / 2, 48, "확인한 것", size=12, fill=GREY)
    f.text(x2 + w2 / 2, 30, "비어 있던 곳", size=13)
    f.text(x2 + w2 / 2, 48, "처음에는 안 해 봄", size=12, fill=GREY)
    f.text(x3 + w3 / 2, 30, "추가 시나리오", size=13)
    f.text(x3 + w3 / 2, 48, "작업 이름 · 스크립트", size=12, fill=GREY)
    for i, (tag, a, b, c) in enumerate(rows):
        y = y0 + i * rh
        _box(f, x1, y, w1, bh, a)
        _box(f, x2, y, w2, bh, b, stroke=ORANGE, sw=1.6)
        _box(f, x3, y, w3, bh, [f"{tag}. {c[0]}", c[1]], stroke=TEAL, sw=1.6)
        f._path([(x1 + w1, y + bh / 2), (x2, y + bh / 2)], False, 1.0, INK, arrow=True)
        f._path([(x2 + w2, y + bh / 2), (x3, y + bh / 2)], False, 1.0, INK, arrow=True)
    yl = y0 + 4 * rh + 6
    legend_x(f, 40, yl, [("box", "처음 시나리오가 확인"), ("orange", "안 해 본 것"), ("teal", "추가로 해 본 것")])
    f.text(40, yl + 24, "A~D는 작업 이름이다(보고서 4.10절의 흐름 글자로는 A = i, D = h).",
           size=12, anchor="start", fill=GREY)
    f.h = yl + 40
    f.save("s8-why-added")


# ---------------------------------------------------------------------------
# B. 복원 도중 S3 단절 (고친 뒤, 재생 중 단절을 그대로 둠)
# ---------------------------------------------------------------------------
B_RUN = REP / "chaos" / "20261203-035439-mid-restore-cut-replay"


def restore_cols(s, c, ops_text, db_out, db_style, st_text, wrapper_style=None, wal_label="WAL", vm=False,
                 sub_orange=False):
    """격리 · 복원 · 재생 한 칸: 운영(플레이북) → DB(멈춤 또는 격리 VM) ← 백업 받기 · 래퍼 ← 저장소."""
    xa, xb, xc = s.X(c, 0.12), s.X(c, 0.45), s.X(c, 0.86)
    s.bar("ops", s.X(c, 0.03), s.X(c, 0.97), *ops_text)
    if vm:
        s.bar("db", s.X(c, 0.03), s.X(c, 0.97), *db_out, style=db_style, sub_orange=sub_orange)
        s.msg(xa, "ops", "db", "띄움", gap=6)
    else:
        s.chip("db", xa, "중지", "옮김", style="bold")
        s.msg(xa, "ops", "db", "멈춤")
        s.bar("db", s.X(c, 0.3), s.X(c, 0.98), *db_out, style=db_style)
    s.chip("bk", xb, "백업 받기")
    s.chip("st", None, *st_text, shape="cyl", x0=s.X(c, 0.28), x1=s.X(c, 0.98))
    s.msg(xb - 7, "st", "bk", "백업", side="l")
    s.msg(xb + 7, "bk", "st", kind="conn")
    s.chip("bk", xc, "래퍼", style=wrapper_style)
    if wal_label:
        s.msg(xc - 7, "st", "bk", wal_label, side="l")
        s.msg(xc + 7, "bk", "st", kind="conn")
    s.msg(xb, "bk", "db")
    return xa, xc


def b_flow():
    d, ev = _json(B_RUN / "result.json"), _events(B_RUN)
    a1, a2 = d["attempt1"], d["attempt2"]
    cols = [((), 100, "기준점"), (("격리", "복원", "재생"), 164, "1차"), (("장애",), 100, "재생 도중"),
            (("감지",), 150, "래퍼 60초"), (("판단",), 90, "차단 해제"), (("격리", "복원", "재생"), 164, "2차 (재시도)"),
            (("복귀", "검증"), 90, "")]
    order = ["격리", "복원", "재생", "장애", "감지", "판단", "격리", "복원", "재생", "복귀", "검증"]
    s = Swim(cols, "추가", "035439 (replay)", "03시", order,
             {(3, 4): "복구 도중 끊김", (10, 11): "쓰기 가능 뒤 대조"}, right="참고")
    # 평상시: 부하를 멈추고 기준점의 WAL까지 저장소에 올린다.
    x0 = s.X(0, 0.5)
    s.chip("user", x0, "주문 450건", "부하 멈춤")
    s.chip("db", x0, "주문 표", "기준점", style="bold")
    s.chip("bk", x0, "wal-push")
    s.msg(x0, "db", "bk", "WAL")
    s.chip("st", x0, "pg-backups", "S3 :8080", shape="cyl")
    s.msg(x0, "bk", "st", "보관", side="l")
    s.note("lb", s.X(2, 0.9), "부하는 복구 전에 멈춤 (손실을 깔끔하게 세려고)")
    r1, xc1 = restore_cols(s, 1, ("pitr-restore.yml", "최신 시점"), ("풀기 · 재생",), "bold", ("전체 백업 · WAL",))
    s.msg(xc1, "bk", "db")
    # 장애: DB 서버 안에서 S3로 가는 패킷을 버린다(감시 루프가 재생 시작을 보고 넣는다).
    x2 = s.X(2, 0.5)
    s.chip("ops", x2, "감시 루프", "DROP 넣음")
    s.chip("bk", x2, "wal-fetch", "대기", style="orange")
    s.msg(x2, "bk", "st", kind="blocked")
    s.chip("db", x2, "재생 멈춤", style="bold_orange")
    # 감지: 래퍼가 60초 뒤 126 → PostgreSQL이 복구를 멈추고 내려간다 → 플레이북이 바로 실패
    x3a, x3b = s.X(3, 0.26), s.X(3, 0.66)
    s.chip("bk", x3a, "60초 뒤", "126", style="teal")
    s.chip("db", x3a, "복구 중단", f"+{a1['seconds_cut_to_postmaster_gone']}초", style="bold_teal")
    s.msg(x3a, "bk", "db", "126")
    s.chip("obs", x3a, "알림", "재지 않음", style="absent")
    s.chip("ops", x3b, "플레이북 실패", f"+{a1['seconds_cut_to_attempt_end']}초", style="teal")
    s.msg(x3b, "db", "ops", "로그 줄")
    # 판단: 스크립트가 차단 규칙을 지운다(사람 판단 자리는 재지 않음).
    x4 = s.X(4, 0.5)
    s.chip("ops", x4, "규칙 지움", "스크립트")
    s.chip("obs", x4, "사람 판단", "재지 않음", style="absent")
    r2, xc2 = restore_cols(s, 5, ("같은 명령", "원래 디렉터리 남음"),
                           ("가지 11 → 12", f"쓰기 가능 {a2['seconds_start_to_writable']}초"), "bold_teal",
                           ("전체 백업 · WAL",))
    s.msg(xc2, "bk", "db")
    # 복귀·검증
    x6 = s.X(6, 0.5)
    lost = d["orders"]["lost_after_final"]
    s.chip("db", x6, f"{d['orders']['after_final']['orders']}건", "= 기준점", style="bold_teal")
    s.chip("ops", x6, f"손실 {lost}건", "대조", style="teal")
    s.msg(x6, "ops", "db", "조회", side="l")
    # 참고: 고치기 전 같은 실험
    before = _json(REP / "chaos" / "20261203-030304-mid-restore-cut-replay" / "result.json")["attempt1"]
    kill = _json(REP / "chaos" / "20261203-034022-mid-restore-cut-replay-kill" / "result.json")["attempt1"]
    s.ref("db", ["† 고치기 전, 그대로 둠", "   20261203-030304", ("orange", f"{before['seconds_cut_to_attempt_end']}초 멈춘 뒤"),
                 ("orange", "빈 메시지로 실패")], dy=-4)
    s.ref("obs", ["† 고치기 전, SIGTERM", "   20261203-034022", ("orange", f"단절 {kill['seconds_cut_to_writable']}초 뒤"),
                  ("orange", "반쪽 데이터로 승격")], dy=6)
    t = {k: v[0][0] for k, v in ev.items()}
    for x, k in [(r1, "attempt1_start"), (x2, "cut"), (x3b, "attempt1_end"), (r2, "attempt2_start")]:
        s.tick(x, _hms(t[k]))
    s.save("s8-b-flow")


# ---------------------------------------------------------------------------
# C. 키 교체 뒤 복구 (c5: V2만 → 중단, r1: V2 + 옛 키 목록 → 통과)
# ---------------------------------------------------------------------------
C_RUN = REP / "key-rotation" / "20261203-050413"
C_RE = REP / "key-rotation" / "20261203-053105-recheck"


def c_flow():
    d = _json(C_RUN / "result.json")
    c5 = _json(C_RUN / "case-c5-v2-latest-after-full.json")
    r1 = _json(C_RE / "case-r1-v2-keyring-latest.json")
    ev, ev2 = _events(C_RUN), _events(C_RE)
    rot = d["rotation"]
    load = d["loadgen"]
    cols = [((), 84, "V1 키"), (("장애",), 150, "키 교체 · V2 전체"), (("격리", "복원"), 170, "c5: V2 키만"),
            (("감지", "판단"), 100, "원인 찾음"), (("사후",), 100, "옛 키 목록"),
            (("격리", "복원", "재생"), 170, "r1: 고친 뒤"), (("검증",), 70, "")]
    order = ["장애", "격리", "복원", "감지", "판단", "사후", "격리", "복원", "재생", "검증"]
    s = Swim(cols, "추가", "050413 · 053105-recheck", "05시", order, {(6, 7): "고친 뒤 다시 복원"}, right="참고")
    f = s.f
    # 격리망(격리 VM이 있는 칸)
    zy0, zy1 = s.top + 3 * LH + 3, s.top + 5 * LH - 3
    for c in (2, 5):
        zx0, zx1 = s.cols[c][0] + 3, s.cols[c][1] - 3
        f.rect(zx0, zy0, zx1 - zx0, zy1 - zy0, rx=0, sw=0.8, stroke=GREY, fill="#f4f4f4")
        f.text(zx0 + 4, zy0 - 5, "격리망", size=12, anchor="start", fill=GREY)
    # 평상시: V1 키로 올라간 WAL과 타임라인 이력 파일
    x0 = s.X(0, 0.5)
    s.chip("db", x0, "운영 DB", style="bold")
    s.chip("bk", x0, "wal-push")
    s.msg(x0, "db", "bk", "WAL")
    s.chip("st", x0, "V1 파일", "이력 0F", shape="cyl")
    s.msg(x0, "bk", "st", "V1")
    # 장애(계획한 변경): 키 교체와 V2 전체 백업. 운영 DB는 멈추지 않는다.
    x1a, x1b = s.X(1, 0.2), s.X(1, 0.7)
    s.bar("ops", s.X(1, 0.04), s.X(1, 0.96), "교체 스크립트", ".v1 보관 · 반영")
    s.bar("db", s.X(1, 0.04), s.X(1, 0.96), "운영 DB", "env V1 → V2", style="bold")
    s.msg(x1a, "ops", "db", "넣음 (키)", gap=6)
    s.chip("bk", x1b, "push · full")
    s.msg(x1b, "db", "bk", "WAL")
    s.chip("st", x1b, "V2 WAL", "V2 전체", shape="cyl")
    s.msg(x1b, "bk", "st", "V2")
    ok = load["a"]["ok"] + load["b"]["ok"]
    sent = load["a"]["sent"] + load["b"]["sent"]
    s.chip("user", s.X(1, 0.5), f"주문 {ok}/{sent}건", "성공", style="teal")
    # c5: V2 키만으로 복원 → 이력 파일(V1)을 못 읽어 재생 전 중단
    xr1, xc5 = restore_cols(s, 2, ("key-restore-check", "V2 키만"), ("격리 VM", f"재생 전 중단 {c5['restore_seconds']}초"),
                          "dash", ("V2 전체", "이력 0F (V1)"), wrapper_style="orange", wal_label="이력", vm=True,
                          sub_orange=True)
    s.msg(xc5, "bk", "db", "126")
    # 감지·판단: PostgreSQL 로그의 FATAL과 래퍼 메시지 → 이력 파일이 V1
    x4 = s.X(3, 0.5)
    s.chip("ops", x4, "이력 0F가", "V1 (013)", style="orange")
    s.chip("obs", x4, "알림", "재지 않음", style="absent")
    # 사후: 옛 키 목록 배포
    x5 = s.X(4, 0.5)
    s.chip("ops", x5, "make config")
    s.chip("bk", x5, "keyring", "옛 키 목록")
    s.msg(x5, "ops", "bk", "넣음", gap=5)
    xr2, xr1c = restore_cols(s, 5, ("key-restore-check", "V2 + 옛 키 목록"),
                          ("격리 VM", f"{r1['restored']['total_rows']}건 일치 {r1['restore_seconds']}초"),
                          "dash_teal", ("V2 전체", "이력 0F (V1)"), wal_label="이력", vm=True)
    s.msg(xr1c, "bk", "db")
    x7 = s.X(6, 0.5)
    s.chip("ops", x7, "기준점", "대조", style="teal")
    s.chip("db", x7, "VM 삭제", style="dash")
    s.msg(x7, "ops", "db", "지움", side="l", gap=6)
    s.ref("db", ["같은 실행의 다른 경우", "c1~c4, c6: 그림 94"], dy=-14)
    s.ref("st", ["V1 지문 " + rot["old_fingerprint"], "V2 지문 " + rot["new_fingerprint"],
                 "V1 키: ansible/.secrets/", "  walg_encryption_key.v1"], dy=4)
    t1 = {k: v[0][0] for k, v in ev.items()}
    t2 = {k: v[0][0] for k, v in ev2.items()}
    for x, t in [(x1a, t1["rotate_start"]), (xr1, t1["case_start_c5-v2-latest-after-full"]),
                 (xr2, t2["case_start_r1-v2-keyring-latest"])]:
        s.tick(x, _hms(t, ms=False))
    s.save("s8-c-flow")


# ---------------------------------------------------------------------------
# restore_command 래퍼의 판단 (ti-wal-restore)
# ---------------------------------------------------------------------------
def wal_restore():
    f = Fig(W, 470)

    def node(x, y, w, h, lines, stroke=INK, sw=1.0):
        _box(f, x, y, w, h, lines, stroke=stroke, sw=sw)

    def dia(cx, cy, w, h, text):
        f.nodes.append({"type": "vector", "x": cx - w / 2, "y": cy - h / 2, "closed": True,
                        "path": f"M {w / 2} 0 L {w} {h / 2} L {w / 2} {h} L 0 {h / 2} Z",
                        "props": {"fill": "#ffffff", "stroke": INK, "strokeWeight": 1.0}})
        f.text(cx, cy + 4.5, text, size=12)

    def arrow(pts, label=None, at=None):
        f._path(pts, False, 1.0, INK, arrow=True)
        if label:
            f.label(at[0], at[1], label, size=12)

    node(20, 40, 150, 48, ["PostgreSQL", "WAL 하나 청함"])
    arrow([(170, 64), (220, 64)], "%f", (195, 58))
    node(220, 40, 170, 48, ["wal-fetch (지금 키)", "60초 제한"])
    arrow([(390, 64), (450, 64)])
    dia(510, 64, 120, 60, "종료 코드")
    node(640, 14, 160, 40, ["0: 받음"], stroke=TEAL, sw=1.6)
    arrow([(510, 34), (510, 22), (640, 22)], "0", (575, 18))
    node(640, 76, 160, 40, ["1: WAL의 끝", "복구를 마침"], stroke=TEAL, sw=1.6)
    arrow([(570, 64), (605, 64), (605, 96), (640, 96)], "74 없음", (606, 58))
    node(480, 170, 160, 48, ["옛 키로 다시", "/etc/wal-g/keyring"])
    arrow([(510, 94), (510, 170)], "1 (키 다름)", (548, 136))
    arrow([(640, 194), (810, 194), (810, 34), (800, 34)], "받음", (770, 188))
    node(330, 300, 230, 52, ["126: 복구 중단", "PostgreSQL이 내려감"], stroke=ORANGE, sw=1.6)
    arrow([(480, 79), (430, 300)], "124 · 137 · 그 밖", (400, 210))
    arrow([(540, 218), (540, 300)], "모두 실패", (580, 266))
    node(20, 300, 250, 52, ["고치기 전: 0이 아니면", "모두 '없다' → 승격"], stroke=ORANGE, sw=1.0)
    f.text(145, 376, "SIGTERM 뒤 1, 시간 초과 124도 '없다'", size=12, fill=ORANGE)
    f.text(445, 376, "원래 디렉터리 남음 · 같은 명령 재시도", size=12, fill=GREY)
    legend_x(f, 20, 420, [("solid", "판단의 흐름"), ("teal", "복구가 계속 · 정상 종료"), ("orange", "멈추거나 잃는 길")])
    f.h = 440
    f.save("s8-wal-restore")


# ---------------------------------------------------------------------------
# 결과 그래프
# ---------------------------------------------------------------------------
def _axis(f, x0, x1, y, vmax, step, title, fmt=str):
    f.line(x0, y, x1, y, sw=1.0)
    v = 0
    while v <= vmax + 1e-9:
        x = x0 + v * (x1 - x0) / vmax
        f.line(x, y, x, y + 5, sw=1.0)
        f.text(x, y + 19, fmt(v), size=12)
        v += step
    f.text((x0 + x1) / 2, y + 38, title, size=12)


def a_result():
    """구역별 응답받은 주문이 1차·2차 복구 뒤 몇 건 남았나. (a) 타임라인 지정 (b) 지정 안 함(latest)."""
    runs = [("a", "타임라인 2 지정", REP / "chaos" / "20261203-024158-timeline-branch"),
            ("b", "지정 안 함 (latest, 대조)", REP / "chaos" / "20261203-024519-timeline-branch-latest")]
    zones = [("A_before_t1", "T1 전"), ("B_after_t1_before_first_restore", "T1 ~ 1차 복구"),
             ("C_first_restore_to_second_stop", "1차 뒤 새 갈래"), ("D_after_second_stop", "2차 정지 뒤")]
    f = Fig(W, 640)
    x0, x1 = 210, 760
    vmax = 250
    bh, gap = 11, 4
    y = 40
    for tag, name, p in runs:
        d = _json(p / "result.json")
        z = d["loadgen"]["zones"]
        tl = d["timeline"]
        f.text(20, y, f"({tag}) {name}  ·  {p.name}", size=13, anchor="start")
        f.text(20, y + 18, f"타임라인 {tl['start']} → {tl['after_first']} → {tl['after_second']}, "
               f"사고 때 지운 주문 {d['orders_deleted_at_fault']}건", size=12, anchor="start", fill=GREY)
        y += 34
        for key, label in zones:
            v = z[key]
            rtext(f, x0 - 10, y + 22, label)
            for i, (k, style) in enumerate([("acked", "box"), ("present_after_first", "shade"),
                                             ("present_after_second", "teal")]):
                val = v[k]
                by = y + i * (bh + gap)
                w = (x1 - x0) * val / vmax
                if style == "box":
                    f.rect(x0, by, w, bh, rx=0, sw=1.0)
                elif style == "shade":
                    f.rect(x0, by, max(w, 0.5), bh, rx=0, sw=1.0, fill=FILL)
                else:
                    f.rect(x0, by, max(w, 0.5), bh, rx=0, sw=1.6, stroke=TEAL)
                f.text(x0 + w + 6, by + 10, str(val), size=12, anchor="start")
            y += 3 * (bh + gap) + 12
        _axis(f, x0, x1, y + 2, vmax, 50, "응답받은 주문 (건)")
        y += 70
    legend_x(f, 20, y, [("box", "부하가 응답받음"), ("shade", "1차 복구 뒤 남음"), ("teal", "2차 복구 뒤 남음")])
    f.text(20, y + 24, "T1 = 사고(주문 전체 삭제) 직전. 1차는 일부러 틀린 T2로, 2차는 T1로 되살렸다.",
           size=12, anchor="start", fill=GREY)
    f.h = y + 40
    f.save("s8-a-result")


def b_result():
    """단절 실험 6회: 1차 시작 → 최종 쓰기 가능의 구간."""
    rows = [("재생 중, 그대로 둠", "20261203-030304-mid-restore-cut-replay", "20261203-035439-mid-restore-cut-replay"),
            ("재생 중, SIGTERM", "20261203-034022-mid-restore-cut-replay-kill",
             "20261203-035844-mid-restore-cut-replay-kill"),
            ("내려받기 중", "20261203-040147-mid-restore-cut-fetch", "20261203-040810-mid-restore-cut-fetch")]
    f = Fig(W, 560)
    x0, x1 = 200, 680
    vmax = 800
    sx = (x1 - x0) / vmax
    bh = 18
    y = 40
    for title, before, after in rows:
        f.text(20, y, title, size=13, anchor="start")
        y += 12
        for when, run in (("고치기 전", before), ("고친 뒤", after)):
            p = REP / "chaos" / run
            d, ev = _json(p / "result.json"), _events(p)
            t = {k: v[0][0] for k, v in ev.items()}
            a1, a2 = d["attempt1"], d["attempt2"]
            segs = [(t["cut"] - t["attempt1_start"], "box"), (a1["seconds_cut_to_attempt_end"], "cut"),
                    (t["attempt2_start"] - t["attempt1_end"], "shade"), (a2["seconds_start_to_writable"], "teal")]
            rtext(f, x0 - 10, y + 13, f"{when}  {run[9:15]}")
            x = x0
            for v, st in segs:
                w = v * sx
                if st == "box":
                    f.rect(x, y, w, bh, rx=0, sw=1.0)
                elif st == "cut":
                    f.rect(x, y, w, bh, rx=0, sw=1.6, stroke=ORANGE if when == "고치기 전" else INK)
                elif st == "shade":
                    f.rect(x, y, w, bh, rx=0, sw=1.0, fill=FILL)
                else:
                    f.rect(x, y, max(w, 1), bh, rx=0, sw=1.6, stroke=TEAL)
                x += w
            total = d["seconds_attempt1_start_to_final_writable"]
            lost = d["orders"]["lost_after_final"]
            f.text(x + 6, y + 13, f"{total}초 · 손실 {lost}건", size=12, anchor="start")
            if a1.get("became_writable_after_cut"):
                xw = x0 + (t["cut"] - t["attempt1_start"] + a1["seconds_cut_to_writable"]) * sx
                f.line(xw, y - 4, xw, y + bh + 4, sw=2.0, stroke=ORANGE)
                f.text(xw + 4, y + bh + 15, f"단절 {a1['seconds_cut_to_writable']}초 뒤 반쪽 승격", size=12,
                       anchor="start", fill=ORANGE)
                y += 14
            y += bh + 10
        y += 14
    _axis(f, x0, x1, y, vmax, 100, "1차 복구 시작부터 최종 쓰기 가능까지 (초)")
    y += 70
    legend_x(f, 20, y, [("box", "1차 시작 → 단절"), ("orange", "단절 → 1차 끝 (고치기 전)"),
                        ("box", "같은 구간 (고친 뒤)")])
    legend_x(f, 20, y + 22, [("shade", "차단 해제 · 대기"), ("teal", "재시도 → 쓰기 가능")])
    xo = 20 + 30 + tw("차단 해제 · 대기", 12) + 22 + 30 + tw("재시도 → 쓰기 가능", 12) + 22
    f.line(xo + 10, y + 10, xo + 10, y + 26, sw=2.0, stroke=ORANGE)
    f.text(xo + 20, y + 22, "반쪽 데이터로 쓰기 가능이 된 시각", size=12, anchor="start", fill=ORANGE)
    f.h = y + 40
    f.save("s8-b-result")


def c_result():
    cases = [("교체 직후 (V2 전체 없음)", C_RUN, ["c1-v1-before-rotation", "c2-v2-latest", "c3-v1-latest",
                                               "c4-v1-full-to-latest"]),
             ("V2 전체 백업 뒤", C_RUN, ["c5-v2-latest-after-full", "c6-wrong-key"]),
             ("고친 뒤 (V2 + 옛 키 목록)", C_RE, ["r1-v2-keyring-latest", "r2-v2-keyring-v1-backup"])]
    what = {"c1": "V1 키 · V1 전체 · 교체 전", "c2": "V2 키 · V2 변경분 · 최신", "c3": "V1 키 · V2 변경분 · 최신",
            "c4": "V1 키 · V1 전체 · 최신", "c5": "V2 키 · V2 전체 · 최신", "c6": "틀린 키 · 최신",
            "r1": "V2 + 목록 · V2 전체 · 최신", "r2": "V2 + 목록 · V1 전체 · 교체 전"}
    f = Fig(W, 560)
    x0, x1 = 250, 640
    vmax = 350
    sx = (x1 - x0) / vmax
    bh = 16
    y = 40
    ytop = y
    for title, base, names in cases:
        f.text(20, y, title, size=13, anchor="start")
        y += 10
        for n in names:
            c = _json(base / f"case-{n}.json")
            sec = float(c["restore_seconds"])
            ok = c["matches_expected"] and c["writable"]
            tag = n[:2]
            rtext(f, x0 - 10, y + 12, f"{tag}  {what[tag]}")
            f.rect(x0, y, sec * sx, bh, rx=0, sw=1.6, stroke=TEAL if ok else ORANGE)
            code = c["fetch"]["exit_code"]
            if ok:
                res = f"{sec}초 · 복원, {c['restored']['total_rows']}건 일치"
            elif code != "0":
                res = f"{sec}초 · 내려받기 실패 ({code})"
            else:
                res = f"{sec}초 · 복구 중단 (126)"
            f.text(x0 + sec * sx + 6, y + 12, res, size=12, anchor="start", fill=INK if ok else ORANGE)
            y += bh + 8
        y += 12
    xl = x0 + 300 * sx
    f.line(xl, ytop - 6, xl, y, sw=0.8, stroke=GREY)
    f.text(xl, ytop - 12, "제한 300초", size=12, fill=GREY)
    _axis(f, x0, x1, y + 2, vmax, 50, "백업 내려받기 시작부터 쓰기 가능 · 실패 확정까지 (초)")
    y += 72
    legend_x(f, 20, y, [("teal", "기준점과 일치"), ("orange", "복원 안 됨")])
    f.text(20, y + 24, "각 1회. 137 = 300초에 보낸 SIGTERM에도 끝나지 않아 30초 뒤 강제 종료. "
           "c5는 가설(성공)과 달랐다.", size=12, anchor="start", fill=GREY)
    f.h = y + 40
    f.save("s8-c-result")


def d_result():
    runs = ["20261203-022436-lb", "20261203-022724-lb", "20261203-023014-db", "20261203-023306-db"]
    segs = [("break", "restart_issued", "shade"), ("restart_issued", "restore_start", "orange"),
            ("restore_start", "restore_end", "teal"), ("restore_end", "service_end", "box"),
            ("service_end", "normal", "grey")]
    f = Fig(W, 330)
    x0, x1 = 200, 700
    vmax = 14
    sx = (x1 - x0) / vmax
    bh = 22
    y = 40
    for r in runs:
        p = REP / "config-restore" / r
        d = _json(p / "result.json")
        t = {k: v[0][0] for k, v in _events(p).items()}
        rtext(f, x0 - 10, y + 15, f"{d['target']}  {r[9:15]}")
        for a, b, st in segs:
            xa, w = x0 + (t[a] - t["break"]) * sx, (t[b] - t[a]) * sx
            if st == "shade":
                f.rect(xa, y, w, bh, rx=0, sw=1.0, fill=FILL)
            elif st == "orange":
                f.rect(xa, y, w, bh, rx=0, sw=1.6, stroke=ORANGE)
            elif st == "teal":
                f.rect(xa, y, w, bh, rx=0, sw=1.6, stroke=TEAL)
            elif st == "grey":
                f.rect(xa, y, w, bh, rx=0, sw=1.0, stroke=GREY)
            else:
                f.rect(xa, y, w, bh, rx=0, sw=1.0)
        xe = x0 + (t["normal"] - t["break"]) * sx
        ld = d["load"]
        f.text(xe + 6, y + 15, f"{d['config_rto_s']}초 · 실패 {ld['failed']}/{ld['sent']}건", size=12, anchor="start")
        y += bh + 12
    _axis(f, x0, x1, y + 2, vmax, 2, "파손부터 정상화까지 (초)")
    y += 72
    legend_x(f, 20, y, [("shade", "운영자 지연 (일부러 5초)"), ("orange", "기동 실패 · 감지"), ("teal", "restic restore")])
    legend_x(f, 20, y + 22, [("box", "서비스 재시작 명령")])
    xg = 20 + 30 + tw("서비스 재시작 명령", 12) + 22
    f.rect(xg, y + 11, 22, 13, rx=0, sw=1.0, stroke=GREY)
    f.text(xg + 30, y + 22, "상태 점검 통과 대기", size=12, anchor="start")
    f.h = y + 40
    f.save("s8-d-result")


FIGS = {
    "s8-why-added": why_added,
    "s8-b-flow": b_flow,
    "s8-c-flow": c_flow,
    "s8-wal-restore": wal_restore,
    "s8-a-result": a_result,
    "s8-b-result": b_result,
    "s8-c-result": c_result,
    "s8-d-result": d_result,
}
