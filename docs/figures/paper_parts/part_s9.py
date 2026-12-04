"""9단계(복제와 자동 전환, 데이터 규모) 단계 문서의 그림. 접두어 s9-.

단계 문서: docs/stages/09-replication-failover.md
표기는 문서 전체 약속(part_y 머리말)을 따른다: 진한 실선 = 데이터·요청, 점선 + ✕ = 막힌 길, 점선 테두리 = 필요할 때만,
청록 = 통과·해결, 주황 = 문제·한계. ①②③ = 그 그림 안 차례.

그림과 근거(실행 ID는 결과 디렉터리 이름, 시각은 UTC)
- s9-cluster       구성(ansible/roles/patroni, etcd, haproxy). 읽는 값 없음
- s9-write-cost    docs/reports/replication/20261204-042934-write-cost/results.jsonl (조건마다 30초 1회)
- s9-size-curve    docs/reports/replication/size-curve/{1gb,5gb}.json
- s9-disk          호스트 사용량(GiB, 비율 = 사용량 ÷ 286GiB). 시드 전 90G·삭제 실험 뒤 208G·정리 뒤 152G는 df -h, 1·5GB는 size-curve. 트러블슈팅 017
- s9-failover      docs/reports/replication/20261204-0{50827,51148,51458,51806,52117,52428,52731,54557,54854,60535}-*/result.json
                   (T2~T5 각 1회, chaos/replication-batch.sh). 043524는 018 때문에 사람이 개입해 빼고 † 참고로만
- s9-policy        측정 → 결정(2026-12-04 운영 적용, group_vars patroni_synchronous_mode). 검증은 060535-partition
- s9-rewind-gap    트러블슈팅 018(20261204-043524-primary-crash). 00000019.history, pg_controldata, 슬롯 restart_lsn
"""
import json
from pathlib import Path

from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, cyl, zone, flow
from paper_parts.part_v import tw
from paper_parts.part_x import TEAL, ORANGE, legend_x

REPO = Path(__file__).resolve().parents[3]
REP = REPO / "docs" / "reports" / "replication"
W = 820


def _jsonl(p):
    return [json.loads(x) for x in Path(p).read_text(encoding="utf-8").splitlines() if x.strip()]


def _yaxis(f, x, y0, y1, vmax, step, unit, fmt=str):
    """세로 값 축(아래 y0가 0). 눈금 숫자는 왼쪽."""
    f.line(x, y0, x, y1, sw=1.0)
    v = 0
    while v <= vmax + 1e-9:
        y = y0 - v * (y0 - y1) / vmax
        f.line(x - 4, y, x, y, sw=1.0)
        s = fmt(v)
        f.text(x - 8 - tw(s, 12), y + 4, s, size=12, anchor="start")
        v += step
    f.text(x, y1 - 12, unit, size=12, fill=GREY)


# ---------------------------------------------------------------------------
def cluster():
    f = Fig(W, 440)
    zone(f, 10, 10, 800, 380, "서비스 네트워크 ti-svc")
    node(f, 30, 60, 110, 46, "웹 서버 2대", "(앱)")
    node(f, 200, 60, 120, 46, "ti-lb-1", "HAProxy :5432")
    node(f, 420, 50, 150, 56, "ti-db-1 (주)", "Patroni · PostgreSQL", sw=1.0)
    node(f, 420, 200, 150, 56, "ti-db-2 (대기)", "Patroni · PostgreSQL")
    # etcd 3대
    for i, (x, name) in enumerate([(640, "etcd db-1"), (640, "etcd db-2"), (640, "etcd obs-1")]):
        cyl(f, x, 40 + i * 62, 120, 46, name)
    f.text(700, 236, "임대 저장소(과반수 2/3)", size=12, fill=GREY)
    cyl(f, 420, 310, 150, 54, "WAL-G 저장소", "pg-backups/ti-db-1")

    flow(f, [(140, 83), (200, 83)], "① 쓰기", at=(170, 70))
    flow(f, [(320, 78), (420, 78)], "③ 주 서버로만", at=(370, 64))
    flow(f, [(260, 106), (260, 228), (420, 228)], "② /primary 점검", at=(330, 214))
    flow(f, [(570, 63), (640, 63)], "④ 임대", at=(605, 48))
    flow(f, [(495, 106), (495, 200)], "⑤ 복제", at=(528, 160))
    flow(f, [(570, 96), (604, 96), (604, 337), (570, 337)], "⑥ WAL 보관", at=(660, 300))
    flow(f, [(495, 310), (495, 256)], "⑦ 빠진 WAL 받기", at=(436, 286))

    f.h = 400
    f.save("s9-cluster")


# ---------------------------------------------------------------------------
MODES = [("async", "비동기", "#ffffff"), ("sync", "동기(on)", FILL), ("remote_apply", "동기(remote_apply)", INK)]


def write_cost():
    rows = _jsonl(REP / "20261204-042934-write-cost" / "results.jsonl")
    by = {(r["mode"], r["delay_ms"]): r for r in rows}
    delays = sorted({r["delay_ms"] for r in rows})
    f = Fig(W, 400)
    panels = [("p50_ms", 50, 10, "ms", "(a) 커밋 지연 p50", 60, 360), ("tps", 2000, 500, "tps", "(b) 처리량", 470, 770)]
    for key, vmax, step, unit, title, x0, x1 in panels:
        y0, y1 = 300, 50
        _yaxis(f, x0, y0, y1, vmax, step, unit)
        f.line(x0, y0, x1, y0, sw=1.0)
        gw = (x1 - x0) / len(delays)
        bw = 22
        for gi, d in enumerate(delays):
            cx = x0 + gw * (gi + 0.5)
            rtt = by[("async", d)]["rtt_ms"]
            f.text(cx, y0 + 18, f"왕복 {rtt:.1f}ms" if rtt < 1 else f"왕복 {rtt:.0f}ms", size=12)
            for mi, (m, _, fill) in enumerate(MODES):
                v = by[(m, d)][key]
                h = min(v, vmax) * (y0 - y1) / vmax
                x = cx + (mi - 1.5) * bw
                f.rect(x, y0 - h, bw, h, rx=0, sw=1.0, fill=fill)
                s = f"{v:.0f}" if v >= 10 else f"{v:.1f}"
                f.text(x + bw / 2, y0 - h - 5, s, size=11)
        f.text((x0 + x1) / 2, y0 + 44, title, size=13)
    legend_x(f, 60, 385, [("box", "비동기"), ("shade", "동기(on)")])
    f.rect(300, 374, 22, 13, rx=0, sw=1.0, fill=INK)
    f.text(328, 385, "동기(remote_apply)", size=12, anchor="start")
    f.save("s9-write-cost")


# ---------------------------------------------------------------------------
def size_curve():
    pts = {}
    for l in ("1gb", "5gb"):
        d = json.loads((REP / "size-curve" / f"{l}.json").read_text(encoding="utf-8"))
        gb = d["size"]["orders_bytes"] / 1e9
        t = d["restore_verify"]["timings_seconds"]
        pts[l] = {"gb": gb, "전체 백업": d["backup"]["duration_seconds"],
                  "백업 내려받기": float(t["backup_fetch"]), "WAL 재생": float(t["wal_replay_until_writable"]),
                  "복원본 검증": float(t["verification"]), "대기 서버 재복제": d["reinit"]["seconds"],
                  "계획된 전환 쓰기 중단": d["switchover"]["write_outage_seconds"]}
    items = ["전체 백업", "백업 내려받기", "WAL 재생", "복원본 검증", "대기 서버 재복제", "계획된 전환 쓰기 중단"]
    f = Fig(W, 60 + len(items) * 52 + 70)
    x0, x1, vmax = 230, 760, 100
    y = 40
    for it in items:
        f.text(x0 - 12 - tw(it, 13), y + 22, it, size=13, anchor="start")
        for k, (l, fill) in enumerate((("1gb", "#ffffff"), ("5gb", FILL))):
            v = pts[l][it]
            w = v * (x1 - x0) / vmax
            f.rect(x0, y + k * 18, w, 16, rx=0, sw=1.0, fill=fill)
            f.text(x0 + w + 6, y + k * 18 + 13, f"{v:.1f}초", size=12, anchor="start")
        y += 52
    f.line(x0, 34, x0, y, sw=1.0)
    for v in range(0, vmax + 1, 20):
        x = x0 + v * (x1 - x0) / vmax
        f.line(x, y, x, y + 4, sw=1.0)
        f.text(x, y + 18, str(v), size=12)
    f.line(x0, y, x1, y, sw=1.0)
    f.text(x1 + 14, y + 18, "초", size=12, anchor="start", fill=GREY)
    g1, g5 = pts["1gb"]["gb"], pts["5gb"]["gb"]
    legend_x(f, 230, y + 46, [("box", f"{g1:.1f}GB (600만 행)"), ("shade", f"{g5:.1f}GB (2,600만 행)")])
    f.save("s9-size-curve")


# ---------------------------------------------------------------------------
def disk():
    # 단위: GiB(2^30). 비율 = 사용량 ÷ 파티션 크기(286.0GiB, size-curve의 host_used_ratio와 같은 정의).
    # df -h의 Use%는 예약 공간을 빼고 계산해 몇 %p 높다(삭제 실험 뒤 77%, 정리 뒤 56%).
    # 출처: 시드 전·삭제 실험 뒤·정리 뒤는 그때의 df -h(90G, 208G, 152G), 1GB·5GB는 size-curve/*.json의 host_used_bytes.
    size = 286.0
    pts = {}
    for l in ("1gb", "5gb"):
        d = json.loads((REP / "size-curve" / f"{l}.json").read_text(encoding="utf-8"))["disk"]
        pts[l] = d["host_used_bytes"] / 2 ** 30
    steps = [("시드 전", 90), ("1GB", pts["1gb"]), ("5GB", pts["5gb"]), ("삭제 실험 뒤", 208), ("정리 뒤", 152)]
    f = Fig(W, 330)
    x0, x1, y0, y1, vmax = 90, 760, 260, 40, size
    _yaxis(f, x0, y0, y1, 280, 70, "GiB")
    f.line(x0, y0, x1, y0, sw=1.0)
    lim = y0 - 0.85 * size * (y0 - y1) / vmax
    f.line(x0, lim, x1, lim, dashed=True, sw=1.0, stroke=ORANGE)
    f.text(x1 - 4 - tw("중단 기준 85%", 12), lim - 6, "중단 기준 85%", size=12, anchor="start", fill=ORANGE)
    gw = (x1 - x0) / len(steps)
    for i, (name, v) in enumerate(steps):
        cx = x0 + gw * (i + 0.5)
        h = v * (y0 - y1) / vmax
        stroke = TEAL if name == "정리 뒤" else INK
        f.rect(cx - 30, y0 - h, 60, h, rx=0, sw=1.6 if stroke != INK else 1.0, stroke=stroke, fill=FILL)
        f.text(cx, y0 - h - 6, f"{v:.0f} ({v / size * 100:.0f}%)", size=12)
        f.text(cx, y0 + 18, name, size=12)
    f.text(x0, y0 + 46, "호스트 / 파티션 286GiB 중 사용량(비율 = 사용량 ÷ 크기). 정리: VM 디스크 discard + fstrim, 옮겨 둔 데이터 디렉터리 삭제",
           size=12, anchor="start", fill=GREY)
    f.save("s9-disk")


# ---------------------------------------------------------------------------
def rewind_gap():
    f = Fig(W, 350)
    yA, yB = 110, 200
    # 옛 타임라인(TL 24, db-1)과 갈라져 나간 새 타임라인(TL 25, db-2)
    f.line(60, yA, 600, yA, sw=1.6)
    f.text(612, yA + 5, "TL 24 · db-1", size=12, anchor="start")
    f._path([(450, yA), (470, yB), (700, yB)], False, 1.6, INK, arrow=True)
    f.text(710, yB + 5, "TL 25 · db-2", size=12, anchor="start")
    f.dot(200, yA, r=5, fill=INK)
    f.dot(450, yA, r=5, fill=INK)
    f.dot(600, yA, r=5)
    f.text(200, yA + 24, "8/BC 공통 체크포인트", size=12)
    f.text(444 - tw("8/D7 갈라진 곳", 12), yA + 24, "8/D7 갈라진 곳", size=12, anchor="start")
    f.text(600, yA + 24, "db-1 꺼짐", size=12)
    # ① 되감기(선 위)
    f._path([(600, yA - 8), (600, yA - 34), (200, yA - 34), (200, yA - 9)], False, 1.2, ORANGE, arrow=True)
    f.text(400, yA - 44, "① pg_rewind: 공통 체크포인트로 되감고 거기서부터 다시 재생", size=12, fill=ORANGE)
    # ② 8/BC부터의 WAL은 어디서 받나
    yb = 260
    f.rect(60, yb, 220, 50, rx=0, sw=1.6, stroke=ORANGE, fill="#ffffff")
    f.text(170, yb + 21, "db-2의 pg_wal", size=13)
    f.text(170, yb + 39, "8/BC 이미 없음", size=12, fill=ORANGE)
    f.rect(330, yb, 220, 50, rx=0, sw=1.6, stroke=TEAL, fill="#ffffff")
    f.text(440, yb + 21, "WAL-G 저장소", size=13)
    f.text(440, yb + 39, "8/BC 있음(db-1이 올림)", size=12, fill=TEAL)
    f._path([(190, yA + 34), (170, yb)], True, 1.0, INK, arrow=False)
    f.cross(170, yb, r=5)
    f._path([(215, yA + 34), (440, yb)], False, 1.0, INK, arrow=True)
    f.text(570, yb + 21, "② 대기 서버의 restore_command", size=12, anchor="start")
    f.text(570, yb + 39, "(standby 모드, 고친 뒤)", size=12, anchor="start", fill=GREY)
    legend_x(f, 60, 340, [("orange", "문제"), ("teal", "해결"), ("blocked", "막힌 길")])
    f.save("s9-rewind-gap")


RUNS = [
    ("050827-primary-crash", "T2", "주 서버 꺼짐", "비동기 · TTL 30"),
    ("051148-primary-crash", "T2", "주 서버 꺼짐", "동기 · TTL 30"),
    ("051458-primary-crash", "T2", "주 서버 꺼짐", "비동기 · TTL 10"),
    ("051806-replica-crash", "T3", "대기 서버 꺼짐", "동기(강등 허용)"),
    ("052117-replica-crash", "T3", "대기 서버 꺼짐", "동기(엄격)"),
    ("052428-partition", "T4", "주 서버 고립", "비동기"),
    ("060535-partition", "T4", "주 서버 고립", "동기(적용 뒤)"),
    ("052731-patroni-freeze", "T4", "Patroni 멈춤", "비동기"),
    ("054557-flaky", "T5", "패킷 손실 40%", "TTL 10"),
    ("054854-flaky", "T5", "패킷 손실 40%", "TTL 30"),
]


def failover():
    rows = []
    for rid, tag, what, cond in RUNS:
        r = json.loads((REP / f"20261204-{rid}" / "result.json").read_text(encoding="utf-8"))
        rows.append((tag, what, cond, r["write_outage_seconds"], r["lost"],
                     r["conditions"]["old_primary"] != r["conditions"]["final_primary"]))
    f = Fig(W, 60 + len(rows) * 34 + 80)
    x0, x1, vmax = 330, 740, 90
    y = 40
    for tag, what, cond, out, lost, switched in rows:
        f.text(20, y + 16, tag, size=12, anchor="start", fill=GREY)
        f.text(52, y + 16, what, size=13, anchor="start")
        f.text(170, y + 16, cond, size=12, anchor="start", fill=GREY)
        w = out * (x1 - x0) / vmax
        stroke = ORANGE if lost else INK
        f.rect(x0, y + 4, w, 18, rx=0, sw=1.6 if lost else 1.0, stroke=stroke, fill=FILL if switched else "#ffffff")
        lab = f"{out:.1f}초" + (f" · 손실 {lost}건" if lost else "")
        f.text(x0 + w + 6, y + 18, lab, size=12, anchor="start", fill=ORANGE if lost else INK)
        y += 34
    f.line(x0, 34, x0, y, sw=1.0)
    f.line(x0, y, x1, y, sw=1.0)
    for v in range(0, vmax + 1, 15):
        x = x0 + v * (x1 - x0) / vmax
        f.line(x, y, x, y + 4, sw=1.0)
        f.text(x, y + 18, str(v), size=12)
    f.text(x1 + 14, y + 18, "초", size=12, anchor="start", fill=GREY)
    f.text(x0 + (x1 - x0) / 2, y + 40, "쓰기 중단(응답받지 못한 요청이 이어진 시간, 초당 20건 부하)", size=12)
    legend_x(f, 20, y + 66, [("shade", "주 서버가 바뀜"), ("box", "바뀌지 않음"), ("orange", "응답받은 주문 손실")])
    f.save("s9-failover")


def policy():
    f = Fig(W, 330)
    cols = [(30, "측정", INK), (300, "판단", INK), (560, "정한 것(운영 적용)", TEAL)]
    for x, t, c in cols:
        f.text(x + 115, 28, t, size=13)
    items = [
        (["T1 왕복 40ms", "동기 커밋 42ms · 91tps"], ["같은 건물 안이면 동기", "비용 작음(2.4ms)"], ["동기 복제 +", "강등 허용"]),
        (["T4 고립 · 비동기 83건 손실", "동기로 바꾼 뒤 0건"], ["비동기는", "'접수됨'을 지키지 못함"], ["동기 적용,", "대가는 중단 16 → 35초"]),
        (["T3 엄격 동기", "대기 서버 없으면 88초 정지"], ["대기 서버 한 대로는", "가용성이 대기 서버에 묶임"], ["엄격 모드는 쓰지 않음", "(대기 서버 2대부터)"]),
        (["T2 TTL 10 → 24초(30은 34초)", "T5 TTL 10만 전환 · 중단은 그대로"], ["빨라진 10초와", "흔들림에 따른 전환을 맞바꿈"], ["TTL 30 유지,", "감지는 알림이 맡음"]),
    ]
    y = 48
    for a, b, c in items:
        for (x, _, col), lines in zip(cols, (a, b, c)):
            f.rect(x, y, 230, 52, rx=0, sw=1.6 if col != INK else 1.0, stroke=col, fill="#ffffff")
            f.text(x + 115, y + 22, lines[0], size=13)
            f.text(x + 115, y + 40, lines[1], size=12, fill=GREY)
        f._path([(260, y + 26), (300, y + 26)], False, 1.0, INK, arrow=True)
        f._path([(530, y + 26), (560, y + 26)], False, 1.0, INK, arrow=True)
        y += 66
    f.save("s9-policy")


FIGS = {
    "s9-cluster": cluster,
    "s9-write-cost": write_cost,
    "s9-size-curve": size_curve,
    "s9-disk": disk,
    "s9-rewind-gap": rewind_gap,
    "s9-failover": failover,
    "s9-policy": policy,
}
