"""8단계(추가 복구 시나리오 h~k) 단계 문서의 그림. 접두어 s8-.

단계 문서: docs/stages/08-additional-recovery-scenarios.md. 흐름 h·i는 part_r4c.py(r4c-h-, r4c-i-)가 그리고,
여기서는 처음 시나리오와의 차이, 흐름 j·k(같은 Swim 양식), restore_command 래퍼의 판단, 시나리오마다의 결과 그래프를 그린다.
흐름 글자 h~k와 작업 이름(스크립트 · 결과 파일의 제목)의 대응: h = D, i = A, j = B, k = C.

표기 약속(docs/review/rounds/03-*.md, 04-*.md, docs/HANDOFF.md)
- 흐름도 칸 머리는 복구 단계 낱말 아홉 개(장애, 감지, 판단, 격리, 복원, 재생, 검증, 복귀, 사후). 번호를 붙이지 않는다.
  키 교체는 사고가 아니므로 "장애(키 교체 · 계획 작업)" 칸에 둔다(4회차 결정 5).
- 검은 원 숫자 = 그 상자에서 일이 일어난 차례(part_r4c.Swim4가 상자를 만든 차례로 단다). 위 지도 칸 아래의 회색 숫자 =
  그 시나리오가 단계를 지난 차례. ①②③ = 그 그림 안 목록 번호(4회차 결정 1).
- 선 세 가지: 진한 실선 = 데이터·요청·결과, 회색 꺾쇠 = 연결을 거는 쪽, 점선 + ✕ = 막힌 길.
- 청록 = 통과·해결(래퍼의 126 "안전한 중단" 포함), 주황 = 문제·장애, 주황 글씨 = 재지 않음. 굵은 테두리 = 운영 DB,
  점선 테두리 = 필요할 때만 있는 VM(격리 VM의 DB 포함).
- 다른 실행의 값은 오른쪽 여백의 † 참고 상자(화살표 없음).
- 타임라인은 "TL"로 쓴다. TL = 이 DB가 복구 · 승격할 때마다 1씩 는 번호(실행마다 다름).

그림과 근거(실행 ID는 결과 디렉터리 이름, 시각은 UTC)
- s8-why-added      처음 시나리오(3단계)가 확인한 것과 비어 있던 곳. 읽는 값 없음(3단계 문서 그림 43·49, 2단계 그림 42를 보고 그림)
- s8-b-flow         j. docs/reports/chaos/20261203-034022-mid-restore-cut-replay-kill(고치기 전) →
                    20261203-035844-mid-restore-cut-replay-kill(고친 뒤). 둘 다 차단 20.1초 뒤 SIGTERM(4회차 결정 2).
                    † 035439(고친 뒤, 그대로 둠), † 032636(고치기 전 수동, summary.md와 restore-3-manual.json)
- s8-c-flow         k. docs/reports/key-rotation/20261203-050413 (k5 = case-c5) + 20261203-053105-recheck (r1)
- s8-wal-restore    ansible/roles/walg/files/ti-wal-restore 의 판단(받은 값 → 돌려준 값). 읽는 값 없음
- s8-a-result       chaos/20261203-024158-timeline-branch, chaos/20261203-024519-timeline-branch-latest 의 result.json(loadgen.zones)
- s8-b-result       chaos/*-mid-restore-cut-{replay,replay-kill,fetch}/events.jsonl, result.json (자동 6회. 수동 실행 032636은 그래프 밖 †)
- s8-c-result       key-rotation/*/case-*.json (경우 이름 k1~k6 = 결과 파일 case-c1~c6)
- s8-d-result       config-restore/2026120[3]-0224*~0233*(상태 점검을 계속 돌린 판 4회)/events.jsonl, result.json
"""
import json
from pathlib import Path

from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL
from paper_parts.part_v import tw
from paper_parts.part_x import TEAL, ORANGE, legend_x
from paper_parts.part_z import LH, PX0, est
from paper_parts.part_r4c import Swim4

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
    """UTC 분:초(.1초). 0.1초 자리는 반올림한다(보고서 그림의 눈금과 같게)."""
    import datetime as dt
    if ms:
        t = round(t, 1)
    s = dt.datetime.fromtimestamp(t, dt.timezone.utc)
    return s.strftime("%M:%S.") + str(round(s.microsecond / 100000) % 10) if ms else s.strftime("%M:%S")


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
# 처음 시나리오와 무엇이 다른가 (흐름 글자 h → i → j → k)
# ---------------------------------------------------------------------------
def why_added():
    rows = [
        ("h", "D", ["/etc 백업은 받기만", "파일 1개 손 복원 (2단계)"], ["설정이 망가져", "서비스가 멈추면?"],
         ["설정 파일 → Restic 복원", "chaos/etc-config-restore.sh"]),
        ("i", "A", ["복구는 한 번", "목표 시점은 맞다고 가정"], ["잘못된 시점으로", "되살렸다면?"],
         ["타임라인(TL) 분기 재복구", "chaos/timeline-branch-drill.sh"]),
        ("j", "B", ["저장소 장애는", "백업 도중에만 (흐름 d)"], ["복원 도중에", "저장소가 끊기면?"],
         ["복원 도중 S3 단절", "chaos/mid-restore-cut.sh"]),
        ("k", "C", ["키는 틀린 키만", "(wrong_key)"], ["정상적인 키 교체 뒤에도", "되살아나나?"],
         ["키 교체 뒤 복구", "chaos/key-rotation-restore.sh"]),
    ]
    f = Fig(W, 520)
    x1, w1 = 40, 210
    x2, w2 = 300, 200
    x3, w3 = 550, 250
    y0, rh, bh = 70, 92, 62
    f.text(x1 + w1 / 2, 30, "처음 시나리오 a~g (3단계)", size=13)
    f.text(x1 + w1 / 2, 48, "확인한 것", size=12, fill=GREY)
    f.text(x2 + w2 / 2, 30, "비어 있던 곳", size=13)
    f.text(x2 + w2 / 2, 48, "처음에는 안 해 봄", size=12, fill=GREY)
    f.text(x3 + w3 / 2, 30, "추가 시나리오 h~k", size=13)
    f.text(x3 + w3 / 2, 48, "흐름 글자 · 스크립트", size=12, fill=GREY)
    for i, (tag, job, a, b, c) in enumerate(rows):
        y = y0 + i * rh
        _box(f, x1, y, w1, bh, a)
        _box(f, x2, y, w2, bh, b, stroke=ORANGE, sw=1.6)
        _box(f, x3, y, w3, bh, [f"{tag}  {c[0]}", c[1]], stroke=TEAL, sw=1.6)
        f._path([(x1 + w1, y + bh / 2), (x2, y + bh / 2)], False, 1.0, INK, arrow=True)
        f._path([(x2 + w2, y + bh / 2), (x3, y + bh / 2)], False, 1.0, INK, arrow=True)
    yl = y0 + 4 * rh + 6
    legend_x(f, 40, yl, [("box", "처음 시나리오가 확인"), ("orange", "안 해 본 것"), ("teal", "추가로 해 본 것")])
    f.text(40, yl + 24, "작업 이름(스크립트 · 결과 파일의 제목)과의 대응: h = D, i = A, j = B, k = C. 차례는 실행한 차례다.",
           size=12, anchor="start", fill=GREY)
    f.h = yl + 40
    f.save("s8-why-added")


# ---------------------------------------------------------------------------
# j. 복원 도중 S3 단절: 고치기 전 034022 → 고친 뒤 035844 (둘 다 차단 20.1초 뒤 SIGTERM)
# ---------------------------------------------------------------------------
J_BEFORE = REP / "chaos" / "20261203-034022-mid-restore-cut-replay-kill"
J_AFTER = REP / "chaos" / "20261203-035844-mid-restore-cut-replay-kill"
J_HOLD = REP / "chaos" / "20261203-035439-mid-restore-cut-replay"
J_MANUAL = REP / "chaos" / "20261203-032636-mid-restore-cut-replay-kill"


def _tl(walfile):
    """WAL 파일 이름 앞 8자리 → 타임라인 번호."""
    return int(walfile[:8], 16)


def b_flow():
    bd, ad = _json(J_BEFORE / "result.json"), _json(J_AFTER / "result.json")
    be, ae = _events(J_BEFORE), _events(J_AFTER)
    b1, a1, a2 = bd["attempt1"], ad["attempt1"], ad["attempt2"]
    b_half = _tl(_json(J_BEFORE / "state-1-after-first.json")["walfile"])
    b_final = _tl(bd["orders"]["after_final"]["walfile"])
    a_final = _tl(ad["orders"]["after_final"]["walfile"])
    kills = [t - be["cut"][0][0] for t, _ in be["kill"]]
    hold = _json(J_HOLD / "result.json")
    man = _json(J_MANUAL / "restore-3-manual.json")
    cols = [((), 80, "재생 중"), (("장애", "판단"), 138, "고치기 전"), (("재생",), 114, "반쪽 승격"),
            (("장애", "판단"), 138, "고친 뒤"), (("격리",), 96, "PG가 멈춤"), (("복원", "재생"), 78, "재시도"),
            (("검증",), 60, "")]

    def runs(s, y, h):
        f = s.f
        f.text(PX0, y + 14, f"이 그림 = 실행 {bd['run_id'][9:]} → {ad['run_id'][9:]}  (같은 조건: WAL 재생 중 차단, "
               f"{b1['seconds_cut_to_sigterm']}초 뒤 SIGTERM)   ·   TL = 이 DB가 복구 · 승격할 때마다 1씩 는 번호(실행마다 다름)",
               size=12, anchor="start")
        for c0, c1, text in ((1, 2, f"고치기 전: restore_command = wal-g 그대로 (실행 {bd['run_id'][9:]})"),
                             (3, 6, f"고친 뒤: 래퍼 ti-wal-restore (실행 {ad['run_id'][9:]})")):
            xa, xb = s.cols[c0][0] + 4, s.cols[c1][1] - 4
            f.line(xa, y + 38, xb, y + 38, sw=1.0, stroke=GREY)
            f.line(xa, y + 38, xa, y + 44, sw=1.0, stroke=GREY)
            f.line(xb, y + 38, xb, y + 44, sw=1.0, stroke=GREY)
            f.text((xa + xb) / 2, y + 32, text, size=12, fill=GREY)

    s = Swim4(cols, "추가", f"{bd['run_id']} · {ad['run_id'][9:]}", "03~04시",
              ["장애", "판단", "재생", "장애", "판단", "격리", "복원", "재생", "검증"],
              {(3, 4): "고친 뒤 실행을 이어 그림"}, right="참고", extra_head=48, head_fn=runs)
    s.note("user", s.X(2, 0.5), f"부하는 복구 전에 멈춤 (응답받은 주문 {ad['orders']['acked_by_loadgen']}건으로 손실만 셈)")
    s.note("lb", s.X(2, 0.5), f"이 실행도 뒤에 TL {bd['start_timeline']} 지정 재복구 "
           f"{bd['attempt2']['seconds_start_to_writable']}초 → TL {b_final} · 손실 {bd['orders']['lost_after_final']}건")
    # 평상시: 최신 시점 복구가 WAL을 받아 재생하는 중
    x0 = s.X(0, 0.5)
    s.bar("ops", s.X(0, 0.04), s.X(0, 0.96), "pitr", "최신 시점")
    s.chip("db", x0, "재생 중", f"TL {bd['start_timeline']}", style="bold")
    s.chip("bk", x0, "wal-fetch")
    s.chip("st", x0, "S3", "WAL", shape="cyl")
    s.msg(x0 - 7, "st", "bk")
    s.msg(x0 + 7, "bk", "st", kind="conn")
    s.msg(x0, "bk", "db")

    def cut_and_kill(c, n_kill, kill_at):
        """장애 · 판단: 감시 루프가 DB 서버의 iptables에 DROP을 넣고, 멈춘 wal-fetch를 SIGTERM으로 끊는다."""
        xa, xb, xk = s.X(c, 0.2), s.X(c, 0.58), s.X(c, 0.84)
        s.bar("ops", s.X(c, 0.03), s.X(c, 0.97), "감시 루프: DROP 넣음", f"+{kill_at}초 SIGTERM ×{n_kill}",
              style="orange")
        s.chip("db", s.X(c, 0.3), "DROP 규칙", "DB 서버", style="orange")
        s.msg(xa, "ops", "db", "넣음", gap=6)
        s.bar("bk", s.X(c, 0.4), s.X(c, 0.97), "fetch 대기", "끊김 → 1", style="orange")
        s.msg(xb, "bk", "st", kind="blocked")
        s.msg(xk, "ops", "bk", "끊음", gap=6)
        return xa, xk

    xc1, xk1 = cut_and_kill(1, len(kills), f"{kills[0]:.1f}")
    # 재생: 1을 '그 WAL은 없다'로 받아 반쪽 데이터로 승격
    x2a, x2b = s.X(2, 0.36), s.X(2, 0.72)
    s.chip("bk", x2a, "1 = '없다'", style="orange")
    s.bar("db", s.X(2, 0.03), s.X(2, 0.97), f"반쪽 승격 TL {bd['start_timeline']} → {b_half}",
          f"+{b1['seconds_cut_to_writable']}초 쓰기 가능", style="bold_orange")
    s.msg(x2a, "bk", "db", "1")
    s.chip("ops", x2b, "성공 처리", style="orange")
    s.msg(x2b, "ops", "db", "옛 본 지움", side="l", gap=6)
    xc2, xk2 = cut_and_kill(3, a1["sigterm_count"], f"{a1['seconds_cut_to_sigterm']}")
    # 격리: 래퍼가 1을 126으로 → PostgreSQL이 복구를 멈추고 내려감
    x4 = s.X(4, 0.5)
    s.chip("bk", x4, "래퍼: 1 → 126", "안전한 중단", style="teal")
    s.chip("db", x4, "PG 내려감", f"차단 +{a1['seconds_cut_to_postmaster_gone']}초", style="bold_teal")
    s.msg(x4, "bk", "db", "126")
    s.chip("ops", x4, f"실패 +{a1['seconds_cut_to_attempt_end']}초", "플레이북 끝 기준", style="teal")
    # 재시도: 규칙을 지우고 같은 명령
    x5 = s.X(5, 0.5)
    s.bar("ops", s.X(5, 0.04), s.X(5, 0.96), "규칙 지움", "같은 명령")
    s.chip("bk", x5, "WAL-G 받기")
    s.chip("st", x5, "백업 · WAL", shape="cyl")
    s.msg(x5 - 7, "st", "bk", "WAL", side="l")
    s.msg(x5 + 7, "bk", "st", kind="conn")
    s.chip("db", x5, f"쓰기 {a2['seconds_start_to_writable']}초", f"TL {ad['start_timeline']} → {a_final}",
           style="bold_teal")
    s.msg(x5, "bk", "db")
    # 검증
    x6 = s.X(6, 0.5)
    s.chip("ops", x6, f"손실 {ad['orders']['lost_after_final']}건", f"{ad['orders']['acked_by_loadgen']}건 중",
           style="teal")
    s.chip("db", x6, f"{ad['orders']['after_final']['orders']}건", "= 기준점", style="bold_teal")
    s.msg(x6, "ops", "db", "조회", side="l")
    s.note("obs", s.X(4, 0.9), "알림은 이 훈련에서 보지 않음", color=ORANGE)
    # 참고(오른쪽 여백): 다른 실행
    h1 = hold["attempt1"]
    s.ref("db", [f"† {hold['run_id'][9:]} (고친 뒤)", "   차단을 그대로 둠", "차단 → PG 내려감",
                 f"   {h1['seconds_cut_to_postmaster_gone']}초 (래퍼 60초 제한)",
                 f"재시도 {hold['attempt2']['seconds_start_to_writable']}초 · 손실 0"], dy=-2)
    s.ref("obs", [f"† {J_MANUAL.name[9:15]} (고치기 전, 수동)", "   SIGTERM 5번 =", "   스크립트 1 + 손 4",
                  "+187.4초 반쪽 승격", "주문 2건 손실",
                  f"target_timeline={man['target_timeline']}", f"   재복구 {man['timings_seconds']['total_until_writable']}초"
                  f" · TL {man['after']['timeline']}", "   손실 0", "   시각 자동 기록 없음"], dy=10)
    tb = {k: v[0][0] for k, v in be.items()}
    ta = {k: v[0][0] for k, v in ae.items()}
    for x, t in [(xc1, _hms(tb["cut"])), (xk1, _hms(be["kill"][0][0])),
                 (s.X(2, 0.5), _hms(tb["cut"] + b1["seconds_cut_to_writable"])), (xc2, _hms(ta["cut"])),
                 (x4, _hms(ta["cut"] + a1["seconds_cut_to_postmaster_gone"])), (x5, _hms(ta["attempt2_start"])),
                 (x6, _hms(ta["healthy"]))]:
        s.tick(x, t)
    s.save("s8-b-flow")


# ---------------------------------------------------------------------------
# k. 키 교체 뒤 복구 (k5: V2만 → 중단, r1: V2 + 옛 키 목록 → 통과)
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
    cols = [((), 84, "V1 키"), (("장애(키 교체 · 계획 작업)",), 166, "05:05~05:06"),
            (("복원",), 92, "k5: V2 키만"), (("재생",), 96, "시작 전 중단"), (("감지", "판단"), 96, "PG 로그"),
            (("복원", "재생"), 160, "r1: V2 + 옛 키 목록"), (("검증",), 80, "r1"), (("사후",), 80, "")]
    s = Swim4(cols, "추가", "050413 · 053105-recheck", "05시",
              ["장애", "복원", "재생", "감지", "판단", "복원", "재생", "검증", "사후"],
              {(3, 4): "막혀서 원인을 찾고 다시"}, right="참고")
    f = s.f
    # 격리망(격리 VM이 있는 칸)
    zy0, zy1 = s.top + 3 * LH + 3, s.top + 6 * LH - 3
    for c0, c1 in ((2, 3), (5, 6)):
        zx0, zx1 = s.cols[c0][0] + 3, s.cols[c1][1] - 3
        f.rect(zx0, zy0, zx1 - zx0, zy1 - zy0, rx=0, sw=0.8, stroke=GREY)
        f.text(zx0 + 4, zy0 - 5, "격리망 (격리 VM)", size=12, anchor="start", fill=GREY)
    # 평상시: V1 키로 올라간 WAL과 타임라인 이력 파일
    x0 = s.X(0, 0.5)
    s.chip("db", x0, "운영 DB", "TL 15", style="bold")
    s.chip("bk", x0, "wal-push")
    s.msg(x0, "db", "bk", "WAL")
    s.chip("st", x0, "V1 파일", "이력 0F", shape="cyl")
    s.msg(x0, "bk", "st", "V1")
    # 장애(키 교체 · 계획 작업): 키를 바꾸고 V2 전체 백업. 운영 DB는 멈추지 않는다.
    x1a, x1b = s.X(1, 0.22), s.X(1, 0.7)
    s.chip("ops", x1a, "교체 스크립트", ".v1 보관 · 반영")
    s.bar("db", s.X(1, 0.04), s.X(1, 0.96), "운영 DB", f"env V1 → V2 ({rot['apply_seconds']}초)", style="bold")
    s.msg(x1a, "ops", "db", "넣음 (키)", gap=6)
    s.chip("bk", x1b, "push · full")
    s.msg(x1b, "db", "bk", "WAL")
    s.chip("st", x1b, "V2 WAL", "V2 전체", shape="cyl")
    s.msg(x1b, "bk", "st", "V2")
    ok = load["a"]["ok"] + load["b"]["ok"]
    sent = load["a"]["sent"] + load["b"]["sent"]
    s.chip("user", s.X(1, 0.5), f"주문 {ok}/{sent}건", "성공", style="teal")
    # 복원(k5): V2 키만 준 격리 VM. 백업은 받는다
    x2 = s.X(2, 0.5)
    s.chip("ops", x2, "Ansible", "k5 · V2 키만")
    s.chip("db", x2, "격리 VM", "띄움", style="dash")
    s.msg(x2, "ops", "db", "띄움", gap=6)
    s.chip("bk", x2, "백업 받기", f"{c5['fetch']['seconds']}초", style="teal")
    s.msg(x2, "bk", "db")
    # 재생(k5): 이력 파일 0F가 V1이라 풀지 못함 → 래퍼 126 → 재생 전 중단
    x3a, x3b = s.X(3, 0.28), s.X(3, 0.72)
    s.chip("st", x3a, "이력 0F", "V1 암호", shape="cyl")
    s.chip("bk", x3b, "corrupted", "1 → 126", style="orange")
    s.msg(x3a, "st", "bk", "V1", side="l")
    s.chip("db", x3b, "격리 VM", f"재생 전 중단 {c5['restore_seconds']}초", style="dash_orange")
    s.msg(x3b, "bk", "db", "126")
    # 감지 · 판단: PostgreSQL 로그의 FATAL과 래퍼 메시지 → 이력 파일이 V1 (시각은 재지 않음)
    x4 = s.X(4, 0.5)
    s.chip("ops", x4, "원인: 이력 V1", "시각 재지 않음", sub_orange=True)
    s.chip("obs", x4, "알림", "재지 않음", style="absent")
    # 복원 · 재생(r1): 옛 키 목록을 넣고 다시
    x5a, x5b, x5c = s.X(5, 0.2), s.X(5, 0.5), s.X(5, 0.76)
    s.bar("ops", s.X(5, 0.06), s.X(5, 0.97), "key-restore-check", "V2 + 옛 키 목록")
    s.chip("db", x5a, "keyring", "옛 키 V1", style="dash")
    s.msg(x5a, "ops", "db", "넣음", gap=6)
    s.chip("bk", x5b, "래퍼 재시도", "V2 → 옛 키", style="teal")
    s.chip("st", x5b, "이력 0F", "V1 암호", shape="cyl")
    s.msg(x5b - 7, "st", "bk", side="l")
    s.msg(x5b + 7, "bk", "st", kind="conn")
    s.chip("db", x5c, "재생 · 승격", f"{r1['restore_seconds']}초", style="dash_teal")
    s.msg(x5c, "bk", "db")
    # 검증(r1)
    x6 = s.X(6, 0.5)
    s.chip("ops", x6, f"{r1['restored']['total_rows']}건", "일치", style="teal")
    s.chip("db", x6, "VM 삭제", style="dash")
    s.msg(x6, "ops", "db", "대조", side="l", gap=6)
    # 사후: 야간 복구 검증도 같은 래퍼 · 옛 키 목록
    x7 = s.X(7, 0.44)  # 오른쪽 끝 칸이라 상자가 그림 밖으로 나가지 않게 조금 왼쪽
    s.chip("ops", x7, "복구 검증", "통과 8.4초", style="teal")
    s.chip("obs", x7, "V2 유지", "V1 보관")
    s.ref("db", ["† 같은 실행 050413", "k1~k4, k6: 그림 94", "k1~k6 = 결과 파일", "   case-c1~c6"], dy=-14)
    s.ref("st", ["V1 지문 " + rot["old_fingerprint"], "V2 지문 " + rot["new_fingerprint"],
                 "V1 키: ansible/.secrets/", "  walg_encryption_key.v1"], dy=4)
    t1 = {k: v[0][0] for k, v in ev.items()}
    t2 = {k: v[0][0] for k, v in ev2.items()}
    for x, t in [(x1a, t1["rotate_start"]), (x2, t1["case_start_c5-v2-latest-after-full"]),
                 (x5a, t2["case_start_r1-v2-keyring-latest"])]:
        s.tick(x, _hms(t, ms=False))
    s.tick(x7, "38:07")
    s.save("s8-c-flow")


# ---------------------------------------------------------------------------
# restore_command 래퍼의 판단 (ti-wal-restore): 받은 값(wal-g) → 돌려준 값(PostgreSQL에게)
# ---------------------------------------------------------------------------
def wal_restore():
    f = Fig(W, 560)

    def node(x, y, w, h, lines, stroke=INK, sw=1.0, dashed=False):
        _box(f, x, y, w, h, lines, stroke=stroke, sw=sw, dashed=dashed)

    def arrow(pts, label=None, at=None):
        f._path(pts, False, 1.0, INK, arrow=True)
        if label:
            f.label(at[0], at[1], label, size=12)

    xl, wl = 20, 250          # 받은 값
    xm, wm = 330, 190         # 옛 키 재시도
    xr, wr = 580, 220         # 돌려준 값
    f.text(xl + wl / 2, 24, "받은 값 (wal-g wal-fetch 종료 코드)", size=13)
    f.text(xr + wr / 2, 24, "돌려준 값 (PostgreSQL에게)", size=13)
    f.text(xl + wl / 2, 42, "래퍼가 60초 제한으로 부른다", size=12, fill=GREY)
    f.text(xr + wr / 2, 42, "125보다 크면 PostgreSQL이 복구를 멈춤", size=12, fill=GREY)
    ys = [62, 132, 222, 352]
    hh = 50
    node(xl, ys[0], wl, hh, ["0", "받음"])
    node(xr, ys[0], wr, hh, ["0", "받음 · 다음 WAL로"], stroke=TEAL, sw=1.6)
    arrow([(xl + wl, ys[0] + 25), (xr, ys[0] + 25)])
    node(xl, ys[1], wl, hh, ["74", "저장소에 없음"])
    node(xr, ys[1], wr, hh, ["1", "WAL의 정상적인 끝 → 복구를 마침"], stroke=TEAL, sw=1.6)
    arrow([(xl + wl, ys[1] + 25), (xr, ys[1] + 25)])
    node(xl, ys[2], wl, hh + 6, ["1", "키 다름 · 끊김 등 원인 불명"])
    node(xm, ys[2] - 6, wm, hh + 18, ["옛 키 목록으로", "한 번씩 다시", "/etc/wal-g/keyring"])
    arrow([(xl + wl, ys[2] + 28), (xm, ys[2] + 28)], "목록 있음", ((xl + wl + xm) / 2, ys[2] + 22))
    node(xr, ys[2] - 6, wr, hh, ["0", "옛 키로 받음"], stroke=TEAL, sw=1.6)
    arrow([(xm + wm, ys[2] + 19), (xr, ys[2] + 19)], "하나라도 받음", ((xm + wm + xr) / 2, ys[2] + 13))
    node(xl, ys[3], wl, hh + 14, ["그 밖", "124 = 60초 제한 초과", "137 = 강제 종료 (128+9)"])
    node(xr, ys[3], wr, hh + 14, ["126", "안전한 중단", "PG가 복구를 멈추고 내려감"], stroke=TEAL, sw=2.6)
    arrow([(xl + wl, ys[3] + 32), (xr, ys[3] + 32)])
    arrow([(xm + wm / 2, ys[2] + 62), (xm + wm / 2, ys[3] + 10), (xr, ys[3] + 10)], "모두 실패",
          ((xm + wm / 2 + xr) / 2, ys[3] + 14))
    arrow([(xl + 40, ys[2] + 56), (xl + 40, ys[3])], "목록 없음", (xl + 40, ys[3] - 40))
    f.text(xm + wm / 2, ys[2] - 22, "k에서 추가 (커밋 0a45fe1)", size=12, fill=GREY)
    f.text(285, ys[2] + 84, "j 실행 035844 때는 옛 키 갈래가", size=12, fill=GREY)
    f.text(285, ys[2] + 100, "없어 1 → 바로 126", size=12, fill=GREY)
    yb = ys[3] + 92
    node(xl, yb, 500, 44, ["고치기 전: restore_command = wal-g wal-fetch 그대로",
                           "0이 아니면(1, 124 …) 모두 '없다' → 반쪽 승격 (실행 034022)"], stroke=ORANGE, sw=1.6)
    f.text(xl + 520, yb + 27, "근거: ansible/roles/walg/files/ti-wal-restore", size=12, anchor="start", fill=GREY)
    legend_x(f, 20, yb + 72, [("solid", "판단의 흐름"), ("teal", "복구가 계속 · 정상 종료 · 안전한 중단"),
                              ("orange", "고치기 전의 길 (반쪽 승격)")])
    f.h = yb + 90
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
    """구역별 응답받은 주문이 1차·2차 복구 뒤 몇 건 남았나. 지정: 2차에 TL 2 지정, 대조: 지정 안 함(latest)."""
    runs = [("지정", "2차에 TL 2를 지정", REP / "chaos" / "20261203-024158-timeline-branch"),
            ("대조", "지정 안 함 (latest)", REP / "chaos" / "20261203-024519-timeline-branch-latest")]
    zones = [("A_before_t1", "T1 전"), ("B_after_t1_before_first_restore", "T1 ~ 1차 복구"),
             ("C_first_restore_to_second_stop", "1차 뒤 새 TL"), ("D_after_second_stop", "2차 정지 뒤")]
    f = Fig(W, 640)
    x0, x1 = 210, 760
    vmax = 250
    bh, gap = 11, 4
    y = 40
    for tag, name, p in runs:
        d = _json(p / "result.json")
        z = d["loadgen"]["zones"]
        tl = d["timeline"]
        f.text(20, y, f"{tag}: {name}  ·  {p.name}", size=13, anchor="start")
        f.text(20, y + 18, f"DB 상태 TL {tl['start']} → {tl['after_first']} → {tl['after_second']}, "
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
    f.text(20, y + 42, "TL = 이 DB가 복구 · 승격할 때마다 1씩 는 번호(실험을 거듭해 실행마다 다름). 각 1회.",
           size=12, anchor="start", fill=GREY)
    f.h = y + 58
    f.save("s8-a-result")


def b_result():
    """단절 실험 자동 6회: 1차 시작 → 최종 쓰기 가능의 구간. 멈춤의 기준점은 차단 → PostgreSQL 내려감(4회차 결정 2)."""
    rows = [("재생 중, 그대로 둠", "20261203-030304-mid-restore-cut-replay", "20261203-035439-mid-restore-cut-replay"),
            ("재생 중, 20초 뒤 SIGTERM", "20261203-034022-mid-restore-cut-replay-kill",
             "20261203-035844-mid-restore-cut-replay-kill"),
            ("백업 내려받기 중", "20261203-040147-mid-restore-cut-fetch", "20261203-040810-mid-restore-cut-fetch")]
    f = Fig(W, 700)
    x0, x1 = 200, 680
    vmax = 800
    sx = (x1 - x0) / vmax
    bh = 18
    y = 40
    retry = []
    for title, before, after in rows:
        f.text(20, y, title, size=13, anchor="start")
        y += 12
        for when, run in (("고치기 전", before), ("고친 뒤", after)):
            p = REP / "chaos" / run
            d, ev = _json(p / "result.json"), _events(p)
            t = {k: v[0][0] for k, v in ev.items()}
            a1, a2 = d["attempt1"], d["attempt2"]
            retry.append(a2["seconds_start_to_writable"])
            gone = a1["seconds_cut_to_postmaster_gone"]
            end = a1["seconds_cut_to_attempt_end"]
            if gone is not None:
                segs = [(t["cut"] - t["attempt1_start"], "box"), (gone, "stop"), (end - gone, "tail")]
            else:
                segs = [(t["cut"] - t["attempt1_start"], "box"), (end, "cut" if when == "고치기 전" else "tail")]
            segs += [(t["attempt2_start"] - t["attempt1_end"], "shade"), (a2["seconds_start_to_writable"], "teal")]
            rtext(f, x0 - 10, y + 13, f"{when}  {run[9:15]}")
            x = x0
            for v, st in segs:
                w = v * sx
                if st == "box":
                    f.rect(x, y, w, bh, rx=0, sw=1.0)
                elif st == "cut":
                    f.rect(x, y, w, bh, rx=0, sw=1.6, stroke=ORANGE)
                elif st == "stop":
                    f.rect(x, y, max(w, 1), bh, rx=0, sw=2.6, stroke=TEAL)
                elif st == "tail":
                    f.rect(x, y + 5, max(w, 1), bh - 10, rx=0, sw=1.0, stroke=GREY)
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
                why = (f"감시 루프 자동 SIGTERM {a1['sigterm_count']}번 → 차단 {a1['seconds_cut_to_writable']}초 뒤 "
                       f"반쪽 승격 · 플레이북 끝 기준 {end}초")
            elif gone is not None:
                why = f"차단 → PG 내려감 {gone}초 (플레이북 끝 기준 {end}초)"
            elif "fetch" in run:
                why = f"PG 시작 전 · 300초 제한으로 실패 · 플레이북 끝 기준 {end}초"
            else:
                why = f"PG 안 내려감 · 멈춘 채 기다림 · 플레이북 끝 기준 {end}초"
            f.text(x0 + 2, y + bh + 14, why, size=12, anchor="start",
                   fill=INK if a1.get("became_writable_after_cut") else GREY)
            y += bh + 30
        y += 8
    _axis(f, x0, x1, y, vmax, 100, "1차 복구 시작부터 최종 쓰기 가능까지 (초)")
    y += 70
    legend_x(f, 20, y, [("box", "1차 시작 → 차단"), ("teal", "차단 → PG 내려감 (복구 멈춤, 굵게)"),
                        ("orange", "차단 → 플레이북 끝 (고치기 전)")])
    xg = 20
    f.rect(xg, y + 16, 22, 5, rx=0, sw=1.0, stroke=GREY)
    f.text(xg + 30, y + 22, "PG 내려감 · 시작 전 → 플레이북 끝 (고친 뒤)", size=12, anchor="start")
    xo = xg + 30 + tw("PG 내려감 · 시작 전 → 플레이북 끝 (고친 뒤)", 12) + 22
    legend_x(f, xo, y + 22, [("shade", "차단 해제 · 대기"), ("teal", "재시도 → 쓰기 가능")])
    f.line(20 + 10, y + 34, 20 + 10, y + 50, sw=2.0, stroke=ORANGE)
    f.text(20 + 30, y + 46, "반쪽 데이터로 쓰기 가능이 된 시각", size=12, anchor="start")
    y += 74
    f.text(20, y, f"자동 6회(전 3 · 후 3) + 수동 1회(†032636, 그래프 밖). 재시도(2차 시작 → 쓰기 가능)는 자동 6회 "
           f"{min(retry)}~{max(retry)}초.", size=12, anchor="start")
    man = _json(REP / "chaos" / "20261203-032636-mid-restore-cut-replay-kill" / "restore-3-manual.json")
    lines = ["† 032636 (고치기 전, 수동 실행. 시각을 자동으로 기록하지 않아 그래프에 넣지 않음)",
             "   SIGTERM 5번 = 스크립트 1번 + 손 4번. 차단 → 반쪽 승격 187.4초, 응답받은 주문 2건 손실",
             f"   target_timeline={man['target_timeline']} 재복구 {man['timings_seconds']['total_until_writable']}초"
             f" · TL {man['after']['timeline']} · 손실 0 (summary.md, restore-3-manual.json)"]
    f.rect(20, y + 10, 780, 12 + 18 * len(lines), rx=0, sw=0.8, stroke=GREY)
    for i, s in enumerate(lines):
        f.text(30, y + 30 + 18 * i, s, size=12, anchor="start", fill=GREY)
    f.h = y + 30 + 18 * len(lines)
    f.save("s8-b-result")


def c_result():
    cases = [("교체 직후 (V2 전체 없음)", C_RUN, ["c1-v1-before-rotation", "c2-v2-latest", "c3-v1-latest",
                                               "c4-v1-full-to-latest"]),
             ("V2 전체 백업 뒤", C_RUN, ["c5-v2-latest-after-full", "c6-wrong-key"]),
             ("고친 뒤 (V2 + 옛 키 목록)", C_RE, ["r1-v2-keyring-latest", "r2-v2-keyring-v1-backup"])]
    what = {"k1": "V1 키 · V1 전체 · 교체 전", "k2": "V2 키 · V2 변경분 · 최신", "k3": "V1 키 · V2 변경분 · 최신",
            "k4": "V1 키 · V1 전체 · 최신", "k5": "V2 키 · V2 전체 · 최신", "k6": "틀린 키 · 최신",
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
            tag = n[:2].replace("c", "k")   # 경우 이름 k1~k6 = 결과 파일 case-c1~c6 (흐름 c와 겹치지 않게)
            rtext(f, x0 - 10, y + 12, f"{tag}  {what[tag]}")
            f.rect(x0, y, sec * sx, bh, rx=0, sw=1.6, stroke=TEAL if ok else ORANGE)
            code = c["fetch"]["exit_code"]
            if ok:
                res = f"{sec}초 · 복원, {c['restored']['total_rows']}건 일치"
            elif code != "0":
                res = f"{sec}초 · 내려받기 실패 ({code})"
            else:
                res = f"{sec}초 · 복구 중단 (126)"
            f.text(x0 + sec * sx + 6, y + 12, res, size=12, anchor="start")
            y += bh + 8
        y += 12
    xl = x0 + 300 * sx
    f.line(xl, ytop - 6, xl, y, sw=0.8, stroke=GREY)
    f.text(xl, ytop - 12, "제한 300초", size=12, fill=GREY)
    _axis(f, x0, x1, y + 2, vmax, 50, "백업 내려받기 시작부터 쓰기 가능 · 실패 확정까지 (초)")
    y += 72
    legend_x(f, 20, y, [("teal", "기준점과 일치"), ("orange", "복원 안 됨")])
    f.text(20, y + 24, "각 1회. 137 = 300초에 보낸 SIGTERM에도 끝나지 않아 30초 뒤 강제 종료. "
           "k5는 가설(성공)과 달랐다.", size=12, anchor="start", fill=GREY)
    f.text(20, y + 42, "경우 이름 k1~k6 = 결과 파일 case-c1~c6 (docs/reports/key-rotation/20261203-050413). "
           "r1 · r2는 053105-recheck.", size=12, anchor="start", fill=GREY)
    f.h = y + 58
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
