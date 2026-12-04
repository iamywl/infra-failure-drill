"""논문용 그림: 7회차 페르소나 검토 반영(보고서 뒤쪽, 3장~부록). 접두어 r7b-.

7회차 결정(docs/review/rounds/07-*.md)의 1순위는 정확성, 2순위는 학부생 이해다. 6회차까지의 약속(part_r6b.py·part_r6c.py 머리말)은
그대로다. 새 약속: 시간축의 기준(장애 = 0초 또는 첫 실패)을 그림마다 축 라벨에 적는다.

이 파일은 part_r6c 뒤, part_s 앞에 읽힌다. r5b-·r6b- 이름은 같은 이름으로 덮어 그리고, s9-* 이름은 part_s9.FIGS 항목을 바꿔 넣는다.

그림 이름과 근거(실행 ID는 docs/reports/replication/20261204-<ID>)
- r5b-partition-lane (덮어 그림, 보고서 그림 119) 비동기 줄을 한 줄 두 색 띠(응답 0~17.6초 + 실패 17.6~34.0초)로, 쓰기 중단 16.4초는 괄호.
                     승격 → 다시 성공 = result.json recovered_offset − events.json t_new_primary(비동기 5.7초, 동기 3.9초).
                     그 사이 DB 입구가 새 주 서버를 넣은 시각 = probe.tsv 4열의 "<새 주 서버>=2" 첫 표본.
                     옛 주 서버는 비동기 ti-db-1, 동기 ti-db-2(result.json conditions.old_primary)
- r6b-demote-clock   (덮어 그림, 그림 120) 눈금 0~65초, 막대를 물러나기 시작 전(0~17.6) · 물러나는 중(17.6~61.7)으로,
                     정의 3칸(강등 · 물러남 · 승격). 61.7 · 61.6초 = Patroni 로그 "demoted self because DCS is not accessible"
                     (052428 patroni-log-ti-db-1.txt, 060535 patroni-log-ti-db-2.txt)에서 계산
- r6b-tradeoff       (덮어 그림, 그림 122) 쓰기 중단 16.4초는 괄호, 옛 주 서버(비동기 db-1 · 동기 db-2) 표시
- s9-rewind-gap      (교체, 그림 125) 체크포인트 정의, WAL 위치 눈금(앞으로만 커짐), 요청 주체 옛 주 서버 db-1, 고치기 전후를 위로
- s9-cluster         (교체, 그림 115) 신뢰 경계를 둘로(5432 = 인증 있음 · 암호화 확인 안 함, etcd · REST = 인증 없음 · 평문),
                     4~7은 회색 원(요청과 상관없이 늘 도는 일, 차례 아님)
"""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, cyl, zone, flow, blocked
from paper_parts.part_v import conn, two, tw
from paper_parts.part_x import TEAL, ORANGE, gline, dim, legend_x
from paper_parts.part_r3a import seq, nm_box
from paper_parts import part_r5b as r5
from paper_parts.part_r5b import REP, W, _r, v1, tick, taxis
from paper_parts.part_r6b import T_DEMOTE, _t503, _rejoin, REJOIN_FIXED

KST = timezone(timedelta(hours=9))


def _log_off(rid, host, needle):
    """Patroni 로그에서 needle이 든 첫 줄의 시각 − 그 실행의 장애 시각(초)."""
    tf = _r(rid)["events"]["t_fault"]
    for line in (REP / f"20261204-{rid}" / f"patroni-log-{host}.txt").read_text().splitlines():
        if needle in line:
            m = re.search(r"\d{4}-\d\d-\d\d (\d\d):(\d\d):(\d\d),(\d+) ", line)
            d = datetime.fromtimestamp(tf, KST).replace(hour=int(m[1]), minute=int(m[2]), second=int(m[3]),
                                                       microsecond=int(m[4]) * 1000)
            return d.timestamp() - tf
    raise SystemExit(f"{rid} {host}: '{needle}' 줄이 없다")


def _t_in(rid):
    """DB 입구(HAProxy)가 새 주 서버를 처음 넣은 시각 − 장애(probe.tsv 4열의 '<새 주 서버>=2')."""
    r = _r(rid)
    e = r["events"]
    new = r["conditions"]["final_primary"]
    for line in (REP / f"20261204-{rid}" / "probe.tsv").read_text().splitlines():
        x = line.split("\t")
        if float(x[0]) > e["t_new_primary"] and f"{new}=2" in x[3]:
            return float(x[0]) - e["t_fault"]
    raise SystemExit(f"{rid}: 새 주 서버를 넣은 표본이 없다")


def _t_promote(rid):
    e = _r(rid)["events"]
    return e["t_new_primary"] - e["t_fault"]


# ===========================================================================
# r6b-demote-clock (그림 120)
# ===========================================================================
def demote_clock():
    td = T_DEMOTE()
    t_end = {"052428-partition": _log_off("052428-partition", "ti-db-1", "demoted self because DCS"),
             "060535-partition": _log_off("060535-partition", "ti-db-2", "demoted self because DCS")}
    assert v1(t_end["052428-partition"]) == "61.7" and v1(t_end["060535-partition"]) == "61.6"
    t503 = {"052428-partition": _t503("052428-partition", 1), "060535-partition": _t503("060535-partition", 2)}
    assert v1(t503["052428-partition"]) == "26.2" and v1(t503["060535-partition"]) == "28.7"
    runs = [("052428-partition", "비동기", "ti-db-1", 3, 4, td["async"]),
            ("060535-partition", "동기", "ti-db-2", 7, 8, td["sync"])]
    f = Fig(W, 640)
    x0, x1, tmax = 150, 770, 65

    def sx(t):
        return x0 + t * (x1 - x0) / tmax
    # 정의 3칸
    for i, (n, d) in enumerate((("강등", "동기 → 비동기로 바꿈"), ("물러남", "주 서버가 스스로 쓰기를 멈춤"),
                                ("승격", "대기 서버가 새 주 서버가 됨"))):
        x = 14 + i * 270
        f.rect(x, 10, 258, 46, rx=0, sw=1.0)
        f.text(x + 129, 30, n, size=13)
        f.text(x + 129, 47, d, size=12, fill=GREY)
    y = 92
    for rid, name, old, n_dem, n_new, t_dem in runs:
        t_new = _t_promote(rid)
        t5, te = t503[rid], t_end[rid]
        f.text(14, y, f"{name} · 실행 {rid.split('-')[0]} · 옛 주 서버 {old}", size=13, anchor="start")
        # 옛 주 서버 줄: 물러나기 시작 전 / 물러나는 중
        by = y + 24
        two(f, 70, by + 25, "옛 주 서버", "고립됨")
        f.rect(sx(0), by + 12, sx(t_dem) - sx(0), 22, rx=0, sw=1.0, fill="#ffffff")
        f.text((sx(0) + sx(t_dem)) / 2 - 8, by + 28, "물러나기 시작 전", size=12)
        f.rect(sx(t_dem), by + 12, sx(te) - sx(t_dem), 22, rx=0, sw=1.0, fill=FILL)
        f.text((sx(t_dem) + sx(te)) / 2 + 30, by + 28, "물러나는 중", size=12)
        seq(f, sx(t_dem) - 16, by + 23, n_dem)
        tick(f, sx(t_dem), by + 23, h=14)
        tick(f, sx(te), by + 23, h=14)
        lab = f"+{v1(t_dem)} 물러나기 시작" + (" = 첫 실패(같은 순간)" if name == "비동기" else "")
        f.text(sx(t_dem) + 2, by + 4, lab, size=12, anchor="start")
        rt = f"+{v1(te)} 물러남 끝"
        f.text(sx(te) - tw(rt, 12) + 20, by + 4, rt, size=12, anchor="start")
        tick(f, sx(t5), by + 23, h=14, sw=1.2)
        f.text(sx(t5) + 4, by + 52, f"+{v1(t5)} /primary 503", size=12, anchor="start")
        # 대기 서버 줄
        sy = y + 100
        two(f, 70, sy + 25, "대기 서버", "열쇠를 기다림")
        f.rect(sx(0), sy + 12, sx(t_new) - sx(0), 22, rx=0, sw=1.0, fill=FILL)
        f.text(sx(0) + (sx(t_new) - sx(0)) / 2 - 20, sy + 28, "열쇠가 풀리기를 기다림", size=12)
        f.rect(sx(t_new), sy + 12, sx(tmax) - sx(t_new), 22, rx=0, sw=1.6, stroke=TEAL)
        tick(f, sx(t_new), sy + 23, h=14)
        seq(f, sx(t_new) + 16, sy + 23, n_new)
        f.text(sx(t_new) + 32, sy + 28, f"+{v1(t_new)} 승격", size=12, anchor="start")
        gline(f, sx(t5), by + 37, sx(t5), sy + 60)
        gline(f, sx(t_new), sy + 36, sx(t_new), sy + 60)
        yy = sy + 56
        f._path([(sx(t5) + 1, yy), (sx(t_new) - 1, yy)], False, 1.0, INK, arrow=True)
        f._path([(sx(t_new) - 1, yy), (sx(t5) + 1, yy)], False, 1.0, INK, arrow=True)
        f.text(sx(t_new) + 8, yy + 4, f"503 → 승격 {v1(t_new - t5)}초: 주 서버로 답하는 곳 없음", size=12, anchor="start")
        y += 190
    ay = y - 10
    taxis(f, x0, x1, ay, tmax, 5, sx, title="장애 = 0초 (주 서버의 길을 막은 시각)")
    ny = ay + 52
    f.rect(14, ny, 520, 26, rx=0, sw=1.6, stroke=TEAL)
    f.text(274, ny + 17, "옛 주 서버 503이 승격보다 먼저 (DB 입구 경유 쓰기 기준)", size=12)
    nm_box(f, 14, ny + 36, "물러나는 중에 옛 주 서버 DB에 5432로 직접 쓰면 받았는지: 확인 안 함")
    nm_box(f, 14, ny + 70, "승격 +28.4 · +30.9초와 TTL 30초의 관계: 열쇠 연장 시각 기록이 없어 확인 안 함")
    f.text(14, ny + 118, "열쇠 연장 시각은 events.json에 없어, 승격 시각을 TTL 30초와 맞춰 보지 못했다.", size=12,
           anchor="start", fill=GREY)
    f.text(14, ny + 138, "설정: ttl 30 · loop_wait 10 · retry_timeout 10 (group_vars/all/main.yml 32~34행). 약 18초가 이 설정에서 나오는 과정: 확인 안 함",
           size=12, anchor="start", fill=GREY)
    f.text(14, ny + 158, "물러나기 시작 · 끝 = Patroni 로그(demoting self · demoted self) · 503 = probe.tsv · 승격 = events.json. 동기의 첫 실패는 0초.",
           size=12, anchor="start", fill=GREY)
    f.h = ny + 174
    f.save("r6b-demote-clock")


# ===========================================================================
# r5b-partition-lane (그림 119)
# ===========================================================================
def partition_lane():
    td = T_DEMOTE()
    f = Fig(W, 700)
    f.text(14, 22, "(a) 끊은 길: 주 서버 ↔ 대기 서버 · etcd만 (DB 입구 쪽은 열림)", size=13, anchor="start")
    node(f, 30, 50, 130, 44)
    two(f, 95, 72, "DB 입구", "HAProxy :5432")
    node(f, 250, 50, 150, 44)
    two(f, 325, 72, "주 서버", "고립됨")
    node(f, 500, 50, 140, 44)
    f.text(570, 77, "대기 서버", size=13)
    zone(f, 660, 34, 146, 76, "etcd 3대")
    cyl(f, 676, 58, 114, 40)
    f.text(733, 88, "열쇠 장부", size=13)
    flow(f, [(160, 72), (250, 72)])
    f.label(205, 64, "열림", size=12)
    blocked(f, [(400, 64), (494, 64)])
    blocked(f, [(325, 94), (325, 124), (733, 124), (733, 104)])
    f.text(450, 88, "복제 막힘", size=12)
    f.text(530, 140, "임대 연장 막힘", size=12)

    a, n_ack, n_lost, lo, hi = r5._partition_counts("052428-partition")
    s, _, _, _, _ = r5._partition_counts("060535-partition")
    ta_new, ts_new = _t_promote("052428-partition"), _t_promote("060535-partition")
    x0, x1, tmax = 150, 780, 40

    def sx(t):
        return x0 + t * (x1 - x0) / tmax
    f.text(14, 182, "(b) 고립된 뒤의 시간 (장애 = 0초, 사용자 쪽 = 초당 20건 주문)", size=13, anchor="start")
    ya = 246
    two(f, 70, ya + 4, "비동기 052428", "옛 주 서버 db-1")
    ff, rec = a["first_failure_offset"], a["recovered_offset"]
    f.rect(sx(0), ya - 12, sx(lo) - sx(0), 24, rx=0, sw=1.0, fill="#ffffff")
    f.text((sx(0) + sx(lo)) / 2, ya + 5, f"응답 · 대기 서버에 남음 {n_ack - n_lost}건", size=12)
    f.rect(sx(lo), ya - 12, sx(ff) - sx(lo), 24, rx=0, sw=1.8, stroke=ORANGE, fill="#ffffff")
    f.text((sx(lo) + sx(ff)) / 2, ya + 5, f"{n_lost}건", size=12)
    f.rect(sx(ff), ya - 12, sx(rec) - sx(ff), 24, rx=0, sw=1.0, fill=FILL)
    f.text((sx(ff) + sx(rec)) / 2, ya + 5, f"실패 (중단 {v1(a['write_outage_seconds'])}초)", size=12)
    dim(f, sx(0), sx(ff), ya - 26, f"응답 {v1(ff)}초 · 응답받은 {n_ack}건 (끝 {n_lost}건 무효)")
    f.rect(704, ya - 12, 96, 24, rx=0, sw=1.8, stroke=ORANGE)
    f.text(752, ya + 5, f"손실 {a['lost']}건", size=12)
    seq(f, sx(0) + 16, ya + 32, 1)
    for t, l1, l2 in ((td["async"], f"+{v1(td['async'])} 물러나기 시작", "(etcd에 못 닿음 = 첫 실패)"),
                      (ta_new, f"+{v1(ta_new)} 승격", ""), (rec, f"+{v1(rec)} 다시 성공", "")):
        tick(f, sx(t), ya + 54, h=7)
        seq(f, sx(t) - 22, ya + 58, {td["async"]: 3, ta_new: 4, rec: 5}[t])
        if "다시" in l1:
            f.text(sx(t) + 4, ya + 78, l1, size=12, anchor="start")
            continue
        f.text(sx(t), ya + 78, l1, size=12)
        if l2:
            f.text(sx(t), ya + 94, l2, size=12, fill=GREY)
    seq(f, sx(lo), ya + 32, 2)
    t_in_a = _t_in("052428-partition")
    dim(f, sx(ta_new), sx(rec), ya + 124, f"승격 → 다시 성공 {v1(rec - ta_new)}초")
    f.text((sx(ta_new) + sx(rec)) / 2, ya + 146, f"그 사이 DB 입구가 +{v1(t_in_a)}에 새 주 서버를 넣음", size=12, fill=GREY)

    yb = 450
    two(f, 70, yb + 4, "동기 060535", "옛 주 서버 db-2")
    srec = s["recovered_offset"]
    seq(f, sx(0) + 16, yb + 30, 6)
    f.rect(sx(0), yb - 12, sx(srec) - sx(0), 24, rx=0, sw=1.0, fill=FILL)
    f.text((sx(0) + sx(srec)) / 2, yb + 5,
           f"0초부터 응답 없음 · 쓰기 중단 {v1(s['write_outage_seconds'])}초", size=12)
    for t, l1, l2 in ((td["sync"], f"+{v1(td['sync'])} 물러나기 시작", "(etcd에 못 닿음)"),
                      (ts_new, f"+{v1(ts_new)} 승격", ""), (srec, f"+{v1(srec)} 다시 성공", "")):
        tick(f, sx(t), yb + 28, h=7)
        seq(f, sx(t) - 22, yb + 32, {td["sync"]: 7, ts_new: 8, srec: 9}[t])
        if "다시" in l1:
            f.text(sx(t) + 4, yb + 52, l1, size=12, anchor="start")
            continue
        f.text(sx(t), yb + 52, l1, size=12)
        if l2:
            f.text(sx(t), yb + 68, l2, size=12, fill=GREY)
    t_in_s = _t_in("060535-partition")
    dim(f, sx(ts_new), sx(srec), yb + 94, f"승격 → 다시 성공 {v1(srec - ts_new)}초")
    f.text((sx(ts_new) + sx(srec)) / 2, yb + 116, f"그 사이 DB 입구가 +{v1(t_in_s)}에 새 주 서버를 넣음", size=12, fill=GREY)
    f.rect(704, yb - 12, 96, 24, rx=0, sw=1.6, stroke=TEAL)
    f.text(752, yb + 5, f"손실 {s['lost']}건", size=12)

    ay = 590
    taxis(f, x0, x1, ay, tmax, 5, sx, title="장애 = 0초 (주 서버의 길을 막은 시각)")
    f.text(14, ay + 56, f"짧은 중단({v1(a['write_outage_seconds'])}초) + 손실 {a['lost']}건  ↔  긴 중단({v1(s['write_outage_seconds'])}초) + 손실 {s['lost']}건. 운영은 동기",
           size=13, anchor="start", fill=TEAL)
    nm_box(f, 14, ay + 68, "승격 뒤 다시 성공까지 남는 시간의 원인 · 앞쪽 응답분이 남은 까닭: 확인 안 함")
    f.text(14, ay + 112, "눈금 = 시점(Patroni 로그 · DB 입구 관찰). 옅은 회색 = 쓰기가 멈춘 구간. 주황 테두리 = 응답받았는데 사라진 주문",
           size=12, anchor="start", fill=GREY)
    f.h = ay + 126
    f.save("r5b-partition-lane")


# ===========================================================================
# r6b-tradeoff (그림 122)
# ===========================================================================
def tradeoff():
    a, s = _r("052428-partition"), _r("060535-partition")
    _, n_ack, n_lost, lo, _ = r5._partition_counts("052428-partition")
    ff, rec = a["first_failure_offset"], a["recovered_offset"]
    srec = s["recovered_offset"]
    f = Fig(W, 376)
    x0, x1, tmax = 150, 780, 40

    def sx(t):
        return x0 + t * (x1 - x0) / tmax
    ya, yb = 70, 190
    two(f, 70, ya + 4, "비동기 052428", "옛 주 서버 db-1")
    f.rect(sx(0), ya - 14, sx(lo) - sx(0), 28, rx=0, sw=1.0, fill="#ffffff")
    f.text((sx(0) + sx(lo)) / 2, ya + 5, f"응답 · 남음 {n_ack - n_lost}건", size=12)
    f.rect(sx(lo), ya - 14, sx(ff) - sx(lo), 28, rx=0, sw=1.8, stroke=ORANGE, fill="#ffffff")
    f.text((sx(lo) + sx(ff)) / 2, ya + 5, f"{n_lost}건", size=12)
    f.rect(sx(ff), ya - 14, sx(rec) - sx(ff), 28, rx=0, sw=1.0, fill=FILL)
    f.text((sx(ff) + sx(rec)) / 2, ya + 5, f"실패 (중단 {v1(a['write_outage_seconds'])}초)", size=12)
    dim(f, sx(0), sx(ff), ya - 30, f"응답했지만 끝 {n_lost}건은 무효 (0~{v1(ff)}초)")
    f.rect(704, ya - 14, 96, 28, rx=0, sw=1.8, stroke=ORANGE)
    f.text(752, ya + 5, f"손실 {a['lost']}건", size=12)
    two(f, 70, yb + 4, "동기(운영) 060535", "옛 주 서버 db-2")
    f.rect(sx(0), yb - 14, sx(srec) - sx(0), 28, rx=0, sw=1.0, fill=FILL)
    f.text((sx(0) + sx(srec)) / 2, yb + 5, f"0초부터 실패 (중단 {v1(s['write_outage_seconds'])}초)", size=12)
    f.rect(704, yb - 14, 96, 28, rx=0, sw=1.6, stroke=TEAL)
    f.text(752, yb + 5, f"손실 {s['lost']}건", size=12)
    ay = 250
    taxis(f, x0, x1, ay, tmax, 5, sx, title="장애 = 0초 (주 서버의 길을 막은 시각)")
    f.text(14, 322, f"짧은 중단({v1(a['write_outage_seconds'])}초) + 손실 {a['lost']}건  ↔  긴 중단({v1(s['write_outage_seconds'])}초) + 손실 {s['lost']}건. 운영은 동기로 정했다.",
           size=13, anchor="start", fill=TEAL)
    f.text(14, 342, "같은 고립 실험(초당 20건, 각 1회)이지만 두 실행의 옛 주 서버가 다르다(비동기 db-1, 동기 db-2). 옅은 회색 = 실패 구간,",
           size=12, anchor="start", fill=GREY)
    f.text(14, 360, "주황 테두리 = 응답받았는데 사라진 주문. 괄호의 중단은 첫 실패 → 다시 성공이라 그 앞 응답 구간이 빠진 값이다.",
           size=12, anchor="start", fill=GREY)
    f.h = 376
    f.save("r6b-tradeoff")


# ===========================================================================
# s9-rewind-gap (그림 125)
# ===========================================================================
def rewind_gap():
    allr = [_rejoin(x) for x in REJOIN_FIXED]
    crash = [_rejoin(x) for x in REJOIN_FIXED if "primary-crash" in x]
    old = [_rejoin(x) for x in REJOIN_FIXED if "replica-crash" not in x and x != "054854-flaky"]
    assert len(old) == 7 and len(crash) == 3
    before = _rejoin("043524-primary-crash")
    log = (REP / "20261204-043524-primary-crash" / "patroni-log-ti-db-1.txt").read_text()
    assert "8/D700A270" in log and "8/D50125C0" in log
    tl0 = json.loads((REP / "20261204-043524-primary-crash" / "patroni-before.json").read_text())
    tl1 = json.loads((REP / "20261204-043524-primary-crash" / "patroni-after.json").read_text())

    def tl(js):
        return max(m.get("TL", 0) for m in (js.get("members", js) if isinstance(js, dict) else js))
    f = Fig(W, 560)
    # 위: 고친 것 전후
    f.rect(40, 14, 330, 44, rx=0, sw=1.8, stroke=ORANGE)
    two(f, 205, 32, "고치기 전: 옛 주 서버 db-1의 되붙기", f"{v1(before)}초 (실행 043524, 사람이 개입)")
    flow(f, [(370, 36), (440, 36)])
    f.rect(440, 14, 340, 44, rx=0, sw=1.6, stroke=TEAL)
    two(f, 610, 32, "고친 뒤: 옛 주 서버 되붙기 7회", f"{v1(min(old))}~{v1(max(old))}초 (부록 표 64)")
    # 정의
    f.text(40, 86, "체크포인트 = DB가 메모리의 변경을 디스크에 모두 내려 적고, 그 WAL 위치를 남기는 일", size=12, anchor="start")
    f.text(40, 104, "pg_rewind = 갈라진 옛 주 서버를 마지막 공통 체크포인트까지 되감아 새 주 서버와 맞추는 도구", size=12, anchor="start")
    f.text(40, 122, "8/BC 같은 값 = WAL 안의 위치(LSN). 책의 쪽 번호처럼 앞으로만 커진다 → 오른쪽일수록 나중", size=12,
           anchor="start", fill=GREY)
    yA, yB = 210, 290
    xBC, xD5, xD7, xOff = 120, 300, 500, 640
    f.line(40, yA, xOff, yA, sw=1.6)
    f.text(xOff + 12, yA + 5, f"TL {tl(tl0)} · 옛 주 서버 db-1", size=12, anchor="start")
    f._path([(xD7, yA), (xD7 + 20, yB), (720, yB)], False, 1.6, INK, arrow=True)
    f.text(xD7 + 40, yB + 20, f"TL {tl(tl1)} · 새 주 서버 db-2(승격)", size=12, anchor="start")
    f.text(xD7 + 40, yB + 38, "(TL = 타임라인, 승격할 때마다 +1)", size=12, anchor="start", fill=GREY)
    for x in (xBC, xD5, xD7, xOff):
        tick(f, x, yA)
    f.text(xBC, yA + 28, "8/BC 요청한 WAL 조각", size=12)
    f.text(xD5, yA + 28, "8/D5 공통 체크포인트", size=12)
    f.text(xD7 - 6 - tw("8/D7 갈라진 곳", 12), yA + 28, "8/D7 갈라진 곳", size=12, anchor="start")
    f.text(xOff, yA + 28, "db-1 꺼짐", size=12)
    # 1 되감기
    f._path([(xOff, yA - 12), (xOff, yA - 36), (xD5, yA - 36), (xD5, yA - 13)], False, 1.0, INK, arrow=True)
    seq(f, (xD5 + xOff) / 2, yA - 36, 1)
    f.text((xD5 + xOff) / 2 + 16, yA - 42, "pg_rewind: db-1이 8/D5까지 되감음", size=12, anchor="start")
    # 요청(번호 없음)
    f._path([(xD5, yA - 13), (xD5, yA - 62), (xBC, yA - 62), (xBC, yA - 13)], False, 1.0, INK, arrow=True)
    f.text(xBC + 16, yA - 68, "그 뒤 db-1이 다시 켤 때 8/BC부터 WAL을 요청", size=12, anchor="start")
    # 2, 3 요청의 결과(고치기 전 / 후)
    yb = 380
    f.rect(40, yb, 230, 52, rx=0, sw=1.6, stroke=ORANGE, fill="#ffffff")
    two(f, 155, yb + 22, "새 주 서버의 pg_wal", "8/BC 이미 지워짐")
    seq(f, 40, yb, 2)
    f.rect(330, yb, 250, 52, rx=0, sw=1.6, stroke=TEAL, fill="#ffffff")
    two(f, 455, yb + 22, "WAL-G 저장소", "8/BC 있음(db-1이 올림)")
    seq(f, 330, yb, 3)
    blocked(f, [(xBC, yA + 40), (xBC, yb)])
    flow(f, [(455, yb), (455, yA + 74), (xBC + 24, yA + 74), (xBC + 24, yA + 42)])
    f.text(300, yA + 68, "고친 뒤: 받음", size=12, anchor="start")
    f.text(xBC + 12, yA + 124, "고치기 전: 없음", size=12, anchor="start")
    f.text(600, yb + 14, "고친 것: 대기 서버에도 저장소를", size=12, anchor="start")
    f.text(600, yb + 32, "읽는 길(restore_command)", size=12, anchor="start")
    nm_box(f, 40, yb + 66, "8/BC가 체크포인트(8/D5)보다 앞인 까닭: 확인 안 함(재생 시작점으로 추정)")
    f.text(40, yb + 112, f"되붙기 = 장애를 푼 시각(t_heal) → 다시 streaming(t_rejoin), events.json. 고친 뒤 대기 서버 복귀 전체 10회 {v1(min(allr))}~{v1(max(allr))}초,",
           size=12, anchor="start", fill=GREY)
    f.text(40, yb + 130, f"그중 옛 주 서버 7회 {v1(min(old))}~{v1(max(old))}초, 주 서버 꺼짐 3회 {v1(min(crash))}~{v1(max(crash))}초. {r5.TL_TAG}: 이 장애로 {tl(tl0)} → {tl(tl1)} (043524)",
           size=12, anchor="start", fill=GREY)
    legend_x(f, 40, yb + 160, [("orange", "문제"), ("teal", "해결"), ("solid", "데이터 방향"), ("blocked", "막힌 길")])
    f.h = yb + 176
    f.save("s9-rewind-gap")


# ===========================================================================
# s9-cluster (그림 115)
# ===========================================================================
def _gray_seq(f, x, y, n, r=9):
    f.dot(x, y, r=r, sw=1.0, fill=GREY)
    f.text(x, y + 4.5, str(n), size=12, fill="#ffffff")


def cluster():
    f = Fig(W, 560)
    zone(f, 10, 10, 800, 476, "서비스 네트워크 ti-svc")
    node(f, 26, 60, 116, 46)
    two(f, 84, 83, "주문 받기", "웹 서버 2대")
    node(f, 196, 60, 124, 46)
    two(f, 258, 83, "DB 입구", "HAProxy :5432")
    node(f, 410, 50, 160, 56)
    two(f, 490, 78, "주 서버 ti-db-1", "Patroni · PostgreSQL")
    node(f, 410, 214, 160, 56)
    two(f, 490, 242, "대기 서버 ti-db-2", "Patroni · PostgreSQL")
    zone(f, 640, 34, 160, 226, "열쇠 장부 etcd 3대")
    for i, name in enumerate(["db-1", "db-2", "obs-1(관측)"]):
        cyl(f, 662, 58 + i * 64, 120, 48)
        f.text(722, 92 + i * 64, f"etcd {name}", size=13)
    f.text(720, 252, "과반수 2/3", size=12, fill=GREY)
    cyl(f, 410, 330, 160, 56)
    two(f, 490, 360, "WAL 저장소", "WAL-G · S3")
    # 쓰기 요청 하나의 차례(검은 원 1~3)
    flow(f, [(142, 83), (196, 83)])
    seq(f, 169, 70, 1)
    flow(f, [(320, 78), (410, 78)])
    seq(f, 336, 64, 3)
    f.text(328, 98, "주 서버로만", size=12, anchor="start")
    flow(f, [(244, 106), (244, 236), (410, 236)])
    flow(f, [(278, 106), (278, 130), (450, 130), (450, 106)])
    seq(f, 232, 160, 2)
    f.label(352, 124, "/primary 200 = 주 서버", size=12)
    f.label(330, 230, "/primary 503 = 대기", size=12)
    f.text(244, 268, "1초마다 점검", size=12, fill=GREY)
    # 늘 도는 일(회색 원 4~7)
    flow(f, [(570, 64), (640, 64)])
    f.label(605, 56, "열쇠 연장", size=12)
    _gray_seq(f, 605, 80, 4)
    conn(f, [(570, 230), (640, 230)])
    f.text(620, 250, "지켜봄", size=12, fill=GREY)
    flow(f, [(490, 106), (490, 214)])
    _gray_seq(f, 504, 150, 5)
    f.text(516, 164, "복제", size=12, anchor="start")
    flow(f, [(560, 106), (560, 150), (600, 150), (600, 350), (570, 350)])
    _gray_seq(f, 600, 300, 6)
    f.text(612, 318, "WAL 보관", size=12, anchor="start")
    flow(f, [(450, 330), (450, 270)])
    _gray_seq(f, 436, 300, 7)
    f.text(330, 304, "빠진 WAL 받기", size=12, anchor="start")
    # 신뢰 경계: 둘로 나눔
    f.text(170, 306, "신뢰 경계", size=12)
    f.rect(20, 316, 300, 58, rx=0, sw=1.6, stroke=ORANGE, fill="#ffffff")
    f.text(170, 336, "etcd 2379 · 2380, Patroni REST 8008", size=12)
    f.text(170, 358, "인증 없음 · 평문", size=12)
    f.rect(20, 382, 300, 58, rx=0, sw=1.0, fill="#ffffff")
    f.text(170, 402, "DB 5432", size=12)
    f.text(170, 422, "인증 있음(SCRAM) · 앱 연결 암호화는 확인 안 함", size=12, fill=ORANGE)
    f.text(170, 458, "관측 서버가 과반수에 포함. 방화벽: etcd는 구성원끼리,", size=11, fill=GREY)
    f.text(170, 474, "REST는 ti-lb-1 · 관측 · DB만", size=11, fill=GREY)
    # 범례
    y = 512
    legend_x(f, 20, y, [("solid", "데이터 · 요청 방향"), ("conn", "연결을 거는 쪽"), ("blocked", "막힌 길"),
                        ("orange", "한계")])
    y += 26
    cyl(f, 20, y - 14, 22, 18)
    f.text(50, y, "저장소", size=12, anchor="start")
    seq(f, 120, y - 4, 1)
    f.text(134, y, "차례 1~3(쓰기 한 건)", size=12, anchor="start")
    _gray_seq(f, 304, y - 4, 4)
    f.text(318, y, "늘 도는 일 4~7(차례 아님)", size=12, anchor="start")
    f.text(520, y, "열쇠 = 임대(10초마다 연장, 30초 없으면 승격)", size=12, anchor="start", fill=GREY)
    f.h = y + 18
    f.save("s9-cluster")


FIGS = {
    "r5b-partition-lane": partition_lane,
    "r6b-demote-clock": demote_clock,
    "r6b-tradeoff": tradeoff,
}

from paper_parts import part_s9  # noqa: E402

part_s9.FIGS.update({
    "s9-cluster": cluster,
    "s9-rewind-gap": rewind_gap,
})
