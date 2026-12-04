"""6회차 검토 반영(그 밖 문서 영역: 결정 기록, 단계 문서 09, 트러블슈팅 018, USAGE.md). 접두어 r6c-.

6회차 약속(docs/review/rounds/06-*.md)
- HAProxy :5432 상자는 윗줄 "DB 입구", 아랫줄 "HAProxy :5432". :80 쪽은 "요청 나눔".
- "강등" = 동기 → 비동기에만. 임대를 잃은 주 서버가 쓰기를 멈추는 것은 "물러남".
- 값은 result.json을 f"{x:.1f}"로. 3~5회차 약속(선 세 가지, 검은 원 = 차례, 주황 글씨 = 재지 않음·확인 안 함,
  청록 = 채택·안전, 손실·한계 = 주황 테두리)은 그대로다.

그림 이름과 근거(실행 ID는 docs/reports/replication/20261204-<ID>-<모드>/)
- r6c-decision-map        결정 기록(docs/decisions/09-replication.md) 1~13절을 한 행씩. 값의 근거는 행 끝 칸.
                          +30.7초 = 050827 events.json t_new_primary − t_fault,
                          +3.2초 = 052731 probe.tsv(ti-db-2 무게 0), 43.5초 = 051806 result.json,
                          34.3 · 24.2초 = 050827 · 051458 result.json, 83 → 0 = 052428 · 060535 result.json(lost),
                          TL 16 = 023804 patroni-before.json
- r6c-partition-tradeoff  주 서버 고립의 맞바꿈. 052428(비동기) · 060535(동기) result.json의
                          write_outage_seconds(가로)와 lost(세로)를 읽는다
- r6c-rewind-gap          트러블슈팅 018(043524). 8/BC = 다시 켤 때 요청한 조각(트러블슈팅 018 9행),
                          8/D5 = 공통 체크포인트 8/D50125C0, 8/D7 = 갈라진 곳 8/D700A270(patroni-log-ti-db-1.txt 12~13행),
                          TL 24 → 25(patroni-before/after.json). 되붙기 범위는 events.json t_rejoin − t_heal(고친 뒤 10회)
- r6c-drill-cuts          r5c-drill-cuts의 이름표를 6회차 약속(DB 입구 / HAProxy :5432)으로. 그림 내용은 같다
"""
import json
from pathlib import Path

from gen_figures import Fig
from paper_parts.style import INK, GREY, blocked
from paper_parts.part_v import two, tw
from paper_parts.part_x import TEAL, ORANGE, legend_x, gline
from paper_parts.part_r3a import seq
from paper_parts import part_r5c

REPO = Path(__file__).resolve().parents[3]
REP = REPO / "docs" / "reports" / "replication"
W = 820


def _r(rid, mode):
    return json.loads((REP / f"20261204-{rid}-{mode}" / "result.json").read_text(encoding="utf-8"))


def _ev(rid, mode):
    return json.loads((REP / f"20261204-{rid}-{mode}" / "events.json").read_text(encoding="utf-8"))


def v1(x):
    return f"{x:.1f}"


def _cbox(f, x, y, w, h, color, top, bottom, sw=1.6):
    f.rect(x, y, w, h, rx=0, sw=sw, stroke=color, fill="#ffffff")
    if bottom:
        two(f, x + w / 2, y + h / 2, top, bottom)
    else:
        f.text(x + w / 2, y + h / 2 + 4.5, top, size=13)


# ===========================================================================
# r6c-decision-map: 결정마다 문제 → 택한 것 → 대가 → 근거
# ===========================================================================
def decision_map():
    a = _r("050827", "primary-crash")["write_outage_seconds"]
    b = _r("051458", "primary-crash")["write_outage_seconds"]
    deg = _r("051806", "replica-crash")["write_outage_seconds"]
    la = _r("052428", "partition")["lost"]
    ls = _r("060535", "partition")["lost"]
    rows = [
        ("1 전환 도구", ("주 서버를", "누가 정하나"), ("Patroni + etcd", "임대 = 주 서버 열쇠"),
         ("etcd 과반수를 잃으면", "쓰기 멈춤"), ("050827", "승격 +30.7초")),
        ("2 etcd 위치", ("과반수 3대를", "어디에 두나"), ("db-1 · db-2 · obs-1", "새 VM 없음"),
         ("인증 · TLS 없음", "방화벽으로만 막음"), ("etcd 역할", "tasks/main.yml")),
        ("3 옮기는 법", ("운영 DB를", "Patroni 아래로"), ("기존 DB 넘겨받기", "백업 이력 이어짐"),
         ("TL 15 → 16", "문제 다섯 가지"), ("023804 TL 16", "트러블슈팅 016")),
        ("4 DB 입구", ("앱이 주 서버를", "찾는 법"), ("DB 입구", "HAProxy :5432 + /primary"),
         ("입구 1대", "= 단일 장애점"), ("052731", "+3.2초에 뺌")),
        ("5 백업 위치", ("전환 뒤 백업", "이력이 갈라짐"), ("위치 이름 고정", "pg-backups/ti-db-1"),
         ("이름과 내용이", "어긋남"), ("트러블슈팅 016", "")),
        ("6 데이터 크기", ("20GB 목표", "호스트 디스크 287GB"), ("5GB에서 멈춤", "사용자 결정"),
         ("크기 곡선 2점", "20GB 값 없음"), ("size-curve/", "트러블슈팅 017")),
        ("7 디스크 늘리기", ("크기만 바꾸면", "볼륨을 지우고 새로"), ("더하고 옮기고 빼기", "무중단"),
         ("Ceph PG 경고", "약 7분"), ("트러블슈팅", "014 · 015")),
        ("8 백업 정책", ("전체 7개가", "디스크 넘음(추정)"), ("주 1회 전체 + 매일", "변경분, 전체 2개 보관"),
         ("되살릴 기간이", "짧아짐"), ("backup-policy/", "")),
        ("9 복원 검증", ("5GB에서 요약값", "1GB 한도를 넘음"), ("행마다 MD5 합", "잠금은 짧게"),
         ("충돌 가능성", "조금 높음"), ("tamper_row", "일부러 훼손 → 잡음")),
        ("10 복제 방식", ("응답 전에 사본을", "기다리나"), ("동기 + 강등 허용", f"고립 손실 {la} → {ls}건"),
         ("대기 서버 꺼짐 때", f"쓰기 정지 {v1(deg)}초"), ("052428 · 060535", "051806")),
        ("11 TTL", ("죽었다고 판단하기", "까지 몇 초"), ("TTL 30 유지", "헛전환 피함"),
         (f"쓰기 중단 {v1(a)}초", f"(TTL 10은 {v1(b)}초)"), ("050827 · 051458", "054557")),
        ("12 되붙기", ("옛 주 서버가", "다시 못 붙음"), ("대기 서버도", "저장소에서 WAL"),
         ("저장소가 내려가면", "다시 생김"), ("043524", "트러블슈팅 018")),
        ("13 공간 회수", ("호스트 디스크", "77%"), ("discard + fstrim", "77% → 53%"),
         ("백업 VM 정의가", "몇 분 사라짐"), ("트러블슈팅 017", "")),
    ]
    cols = [(10, 104), (122, 150), (292, 176), (488, 176), (684, 128)]
    heads = ["결정", "문제", "택한 것", "대가", "근거"]
    top, rh, gap = 44, 46, 8
    f = Fig(W, top + len(rows) * (rh + gap) + 40)
    for (x, w), h in zip(cols, heads):
        f.text(x + (0 if h == "결정" else w / 2), 24, h, size=13, anchor="start" if h == "결정" else "middle")
    for i in range(1, 4):
        xa = cols[i][0] + cols[i][1]
        f.text((xa + cols[i + 1][0]) / 2, 28, "→", size=13, fill=GREY)
    gline(f, 10, 34, 812, 34)
    for k, (name, prob, take, cost, ev) in enumerate(rows):
        y = top + k * (rh + gap)
        f.text(cols[0][0], y + rh / 2 + 4.5, name, size=13, anchor="start")
        f.rect(cols[1][0], y, cols[1][1], rh, rx=0, sw=1.0)
        two(f, cols[1][0] + cols[1][1] / 2, y + rh / 2, *prob)
        _cbox(f, cols[2][0], y, cols[2][1], rh, TEAL, *take)
        _cbox(f, cols[3][0], y, cols[3][1], rh, ORANGE, *cost)
        ex, ew = cols[4]
        if ev[1]:
            f.text(ex + ew / 2, y + rh / 2 - 4, ev[0], size=12, fill=GREY)
            f.text(ex + ew / 2, y + rh / 2 + 14, ev[1], size=12, fill=GREY)
        else:
            f.text(ex + ew / 2, y + rh / 2 + 4.5, ev[0], size=12, fill=GREY)
        for i in range(1, 4):
            xa = cols[i][0] + cols[i][1]
            f.text((xa + cols[i + 1][0]) / 2, y + rh / 2 + 4.5, "→", size=12, fill=GREY)
    y = top + len(rows) * (rh + gap) + 20
    legend_x(f, 10, y, [("teal", "택한 것(채택)"), ("orange", "대가 · 한계"), ("box", "문제")])
    f.text(812 - tw("회색 글씨 = 실행 ID · 근거 파일", 12), y, "회색 글씨 = 실행 ID · 근거 파일", size=12, anchor="start", fill=GREY)
    f.save("r6c-decision-map")


# ===========================================================================
# r6c-partition-tradeoff: 고립 실험의 맞바꿈, 점 두 개
# ===========================================================================
def partition_tradeoff():
    ra, rs = _r("052428", "partition"), _r("060535", "partition")
    pts = [("비동기", ra["write_outage_seconds"], ra["lost"], ORANGE),
           ("동기", rs["write_outage_seconds"], rs["lost"], TEAL)]
    f = Fig(W, 330)
    x0, x1, y0, y1 = 110, 640, 250, 40     # y0 = 0건, y1 = 100건
    xmax, ymax = 40, 100

    def sx(v):
        return x0 + (x1 - x0) * v / xmax

    def sy(v):
        return y0 - (y0 - y1) * v / ymax

    f.line(x0, y0, x1, y0, sw=1.0)
    f.line(x0, y0, x0, y1, sw=1.0)
    for v in range(0, xmax + 1, 10):
        f.line(sx(v), y0, sx(v), y0 + 4, sw=1.0)
        f.text(sx(v), y0 + 18, str(v), size=12)
    for v in range(0, ymax + 1, 20):
        f.line(x0 - 4, sy(v), x0, sy(v), sw=1.0)
        f.text(x0 - 8 - tw(str(v), 12), sy(v) + 4, str(v), size=12, anchor="start")
    f.text((x0 + x1) / 2, y0 + 40, "쓰기 중단(초, 첫 실패 → 다시 성공)", size=12, fill=GREY)
    f.text(x0 - 40, y1 - 16, "응답받고 잃은 주문(건)", size=12, anchor="start", fill=GREY)
    for name, x, n, color in pts:
        cx, cy = sx(x), sy(n)
        f.rect(cx - 7, cy - 7, 14, 14, rx=7, sw=2.2, stroke=color, fill="#ffffff")
        bw, bh = 150, 44
        bx = cx + 16 if name == "비동기" else cx - bw / 2
        by = cy - bh / 2 if name == "비동기" else cy - bh - 16
        f.rect(bx, by, bw, bh, rx=0, sw=1.6, stroke=color, fill="#ffffff")
        two(f, bx + bw / 2, by + bh / 2, f"{name} {v1(x)}초 · {n}건",
            "052428" if name == "비동기" else "060535")
    # 꼬리표
    tx = 668
    f.text(tx, 96, "짧은 중단", size=13, anchor="start")
    f.text(tx, 114, "+ 손실 83", size=13, anchor="start")
    f.text(tx, 140, "↔", size=13, anchor="start")
    f.text(tx, 166, "긴 중단", size=13, anchor="start")
    f.text(tx, 184, "+ 손실 0", size=13, anchor="start")
    f.text(tx, 214, "운영은 동기", size=13, anchor="start", fill=TEAL)
    legend_x(f, 10, 318, [("orange", "손실이 난 쪽"), ("teal", "채택(운영)")])
    f.text(812 - tw("각 1회", 12), 318, "각 1회", size=12, anchor="start", fill=GREY)
    f.save("r6c-partition-tradeoff")


# ===========================================================================
# r6c-rewind-gap: 트러블슈팅 018, 위치 셋(8/BC, 8/D5, 8/D7)을 나눠서
# ===========================================================================
def _rejoin_range():
    runs = [("050827", "primary-crash"), ("051148", "primary-crash"), ("051458", "primary-crash"),
            ("051806", "replica-crash"), ("052117", "replica-crash"), ("052428", "partition"),
            ("052731", "patroni-freeze"), ("054557", "flaky"), ("054854", "flaky"), ("060535", "partition")]
    d = [(e["t_rejoin"] - e["t_heal"]) for e in (_ev(*r) for r in runs)]
    pc = d[:3]
    return min(d), max(d), min(pc), max(pc), len(d)


def rewind_gap():
    lo, hi, plo, phi, n = _rejoin_range()
    f = Fig(W, 480)
    yA, yB = 166, 242
    xBC, xD5, xD7, xOff = 140, 330, 450, 600
    f.text(60, 24, "pg_rewind = 두 갈래가 갈라지기 전의 마지막 공통 체크포인트까지 되감는 도구", size=12, anchor="start")
    f.text(60, 42, "8/BC · 8/D5 · 8/D7 = WAL 안의 위치(책의 쪽 번호처럼 앞으로만 커짐)", size=12, anchor="start", fill=GREY)
    f.line(60, yA, xOff, yA, sw=1.6)
    f.text(xOff + 12, yA + 5, "TL 24 · 옛 주 서버 db-1", size=12, anchor="start")
    f._path([(xD7, yA), (xD7 + 50, yB), (700, yB)], False, 1.6, INK, arrow=True)
    f.text(560, yB + 22, "TL 25 · 새 주 서버 db-2", size=12, anchor="start")
    for x in (xBC, xD5, xD7, xOff):
        f.line(x, yA - 9, x, yA + 9, sw=2.4)
    f.text(xBC, yA + 28, "8/BC", size=12)
    f.text(xBC, yA + 44, "요청한 WAL 조각", size=12)
    f.text(xD5, yA + 28, "8/D5", size=12)
    f.text(xD5, yA + 44, "공통 체크포인트", size=12)
    f.text(xD7 - 22, yA + 28, "8/D7", size=12)
    f.text(xD7 - 22, yA + 44, "갈라진 곳", size=12)
    f.text(xOff, yA + 28, "db-1 꺼짐", size=12)
    # 1 되감기
    f._path([(xOff, yA - 12), (xOff, yA - 40), (xD5, yA - 40), (xD5, yA - 13)], False, 1.0, INK, arrow=True)
    seq(f, (xD5 + xOff) / 2, yA - 40, 1)
    f.text((xD5 + xOff) / 2 + 14, yA - 48, "되감기(pg_rewind)", size=12, anchor="start")
    # 2 다시 재생은 8/BC부터
    f._path([(xBC, yA - 13), (xBC, yA - 70), (xD5 - 20, yA - 70)], False, 1.0, INK, arrow=True)
    seq(f, xBC, yA - 70, 2)
    f.text(xBC + 14, yA - 78, "8/BC부터 다시 재생", size=12, anchor="start")
    f.text(60, 62, "8/BC가 8/D5보다 앞인 까닭은 확인 안 함(체크포인트의 재생 시작점으로 추정)", size=12,
           anchor="start", fill=ORANGE)
    # 3 8/BC를 어디서 받나
    yb = 330
    f.rect(60, yb, 220, 52, rx=0, sw=1.6, stroke=ORANGE, fill="#ffffff")
    two(f, 170, yb + 26, "새 주 서버의 pg_wal", "8/BC 이미 지워짐")
    f.rect(330, yb, 220, 52, rx=0, sw=1.6, stroke=TEAL, fill="#ffffff")
    two(f, 440, yb + 26, "WAL-G 저장소", "8/BC 있음(db-1이 올림)")
    blocked(f, [(xBC + 10, yA + 54), (170, yb)])
    f.text(104, yb - 26, "요청 → 없음", size=12)
    f._path([(440, yb), (xBC + 40, yA + 54)], False, 1.0, INK, arrow=True)
    seq(f, 300, yb - 52, 3)
    f.label(392, yb - 32, "받음(고친 뒤)", size=12)
    f.text(580, yb + 14, "고친 것: 대기 서버에도", size=12, anchor="start")
    f.text(580, yb + 32, "저장소를 읽는 길(restore_command)", size=12, anchor="start")
    f.text(580, yb + 50, f"→ 고친 뒤 {n}회 {v1(lo)}~{v1(hi)}초 만에 되붙음", size=12, anchor="start")
    f.text(580, yb + 68, f"(주 서버 꺼짐 3회 {v1(plo)}~{v1(phi)}초)", size=12, anchor="start", fill=GREY)
    f.text(60, yb + 96, "TL = 승격 · 복구마다 +1: 이 장애 24 → 25 (실행 043524). 마지막 실험(060535) 뒤 TL 32", size=12,
           anchor="start", fill=GREY)
    legend_x(f, 60, yb + 128, [("orange", "문제"), ("teal", "해결"), ("solid", "데이터 방향"), ("blocked", "막힌 길")])
    f.h = yb + 140
    f.save("r6c-rewind-gap")


# ===========================================================================
# r6c-drill-cuts: r5c-drill-cuts의 이름표만 6회차 약속으로
# ===========================================================================
def drill_cuts():
    orig_save, orig_text = Fig.save, Fig.text
    repl = {"요청 나눔": "DB 입구", "HAProxy": "HAProxy :5432", "막음. 로드밸런서": "막음. DB 입구"}

    def text(self, x, y, s, *a, **k):
        return orig_text(self, x, y, repl.get(s, s), *a, **k)

    def save(self, name):
        orig_save(self, "r6c-drill-cuts")
    Fig.save, Fig.text = save, text
    try:
        part_r5c.drill_cuts()
    finally:
        Fig.save, Fig.text = orig_save, orig_text


FIGS = {
    "r6c-decision-map": decision_map,
    "r6c-partition-tradeoff": partition_tradeoff,
    "r6c-rewind-gap": rewind_gap,
    "r6c-drill-cuts": drill_cuts,
}
