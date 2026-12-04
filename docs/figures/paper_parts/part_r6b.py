"""논문용 그림: 6회차 페르소나 검토 반영(보고서 뒤쪽, 3장~부록). 접두어 r6b-.

6회차 결정(docs/review/rounds/06-*.md)의 1순위는 정확성이다. 앞 회차 약속(part_r5b.py 머리말)은 그대로 따른다.
새 약속:
- HAProxy :5432 상자는 윗줄 "DB 입구", 아랫줄 "HAProxy :5432". "로드밸런서", "쓰기 길잡이"는 :5432 상자 이름으로 쓰지 않는다.
- "강등"은 동기 → 비동기에만. 임대를 잃은 주 서버가 스스로 쓰기를 멈추는 것은 "물러남"(로그 demoting self = "물러나기 시작").
- 꺼진 서버는 점선 테두리가 아니라 ✕로 그린다(점선 = 막힌 길·필요할 때만 있는 것).

이 파일은 정렬 순서로 part_r5c 뒤, part_s~part_z 앞에 읽힌다. part_r5b의 r5b-*는 같은 이름으로 덮고,
s9-*는 part_r5b처럼 part_s9.FIGS 항목을 바꿔 넣는다(part_r5b의 교체보다 뒤라 이쪽이 남는다).

그림 이름과 근거(실행 ID는 docs/reports/replication/20261204-<ID>, 시각은 KST)
- r5b-lease          (덮어 그림) 꺼진 서버 = ✕, 상자 이름 DB 입구 / HAProxy :5432
- s9-cluster         (교체, 글자만) "쓰기 길잡이" → "DB 입구"
- r5b-failover-lane  (덮어 그림, 글자만) 050827. 차례 1 꺼짐 0 → 2 뺌 +4.2 → 3 승격 +30.7 → 4 넣음 +31.7 → 5 첫 성공 +34.3,
                     etcd 기다림은 번호 없는 회색 띠, 아래 막대 30.7 | 0.9 | 2.7
- r5b-partition-lane (덮어 그림) "스스로 내려옴" → "+17.6/+17.9 물러나기 시작"(052428 patroni-log-ti-db-1.txt 14:25:20.256,
                     060535 patroni-log-ti-db-2.txt 15:06:28.488)
- r5b-sync-degrade   (덮어 그림) 강등 허용 앞에 "멈춤 43.5초(나눠 재지 않음)" 상태 칸. 고립 줄: etcd에 닿지 않음 → 응답 멈춤 →
                     +17.9 물러나기 시작 → TTL 끝 · 대기 서버 승격 +30.9(060535)
- r6b-demote-clock   옛 주 서버의 물러남과 대기 서버의 승격, 두 실행(052428 비동기, 060535 동기). 설정 ttl 30 · loop_wait 10 ·
                     retry_timeout 10(ansible/group_vars/all/main.yml 32~34행). 약 18초가 설정에서 나오는 과정은 확인 안 함
- r6b-tradeoff       (7회차) 고립 실험의 맞바꿈을 장애 = 0 시간축으로: 비동기 0~17.6초 응답했지만 끝 83건 무효 + 17.6~34.0초 실패, 동기 0~34.7초 실패. result.json, loadgen.jsonl, present-items.txt
- r6b-delete-timeline 실수 삭제(docs/reports/chaos/20261204-035646-accidental-delete/result.json의 clock, 경계 전 153건 등)
- s9-failover        (교체) 패킷 손실 TTL 10 막대에 손실 해제 눈금(054557 events.json t_heal) · "승격 +63.3은 해제 뒤"
- s9-policy          (교체) 넷째 줄: 손실 중 물러남 +12.0(054557 patroni-log-ti-db-1.txt 14:46:43.906), 승격 +63.3(해제 뒤)
- s9-rewind-gap      (교체) 위치 셋: 8/BC 요청한 WAL 조각, 8/D5 공통 체크포인트, 8/D7 갈라진 곳
                     (043524 patroni-log-ti-db-1.txt 12~13행, 트러블슈팅 018). TL 24 → 25(043524 patroni-before/after.json).
                     되붙기(t_rejoin − t_heal) 고친 뒤 10회 6.9~32.1초, 그중 옛 주 서버 7회 12.3~32.1초, 주 서버 꺼짐 3회 22.2~32.1초
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, cyl, zone, flow, blocked, diamond
from paper_parts.part_v import two, tw
from paper_parts.part_x import TEAL, ORANGE, gline, dim, legend_x
from paper_parts.part_r3a import seq, nm_box
from paper_parts import part_r5b as r5
from paper_parts.part_r5b import REP, W, _r, v1, tick, key, taxis

REPO = Path(__file__).resolve().parents[3]
KST = timezone(timedelta(hours=9))


def _log_offset(rid, host, hms):
    """Patroni 로그의 KST 시각(HH:MM:SS.mmm)을 그 실행의 장애 시각 기준 초로."""
    tf = _r(rid)["events"]["t_fault"]
    d = datetime.fromtimestamp(tf, KST)
    h, m, s = hms.split(":")
    t = d.replace(hour=int(h), minute=int(m), second=0, microsecond=0) + timedelta(seconds=float(s))
    line = [x for x in (REP / f"20261204-{rid}" / f"patroni-log-{host}.txt").read_text().splitlines()
            if hms.replace(".", ",") in x]
    if not any("demoting self" in x for x in line):
        raise SystemExit(f"{rid} {host}: {hms}에 demoting self 줄이 없다")
    return t.timestamp() - tf


def T_DEMOTE():
    return {"async": _log_offset("052428-partition", "ti-db-1", "14:25:20.256"),
            "sync": _log_offset("060535-partition", "ti-db-2", "15:06:28.488"),
            "flaky": _log_offset("054557-flaky", "ti-db-1", "14:46:43.906")}


def _subst(fn, stem, exact=None, sub=()):
    """다른 함수를 그대로 부르되 글자만 바꿔(exact는 통째로, sub는 부분 문자열) 같은 이름이나 새 이름으로 저장한다."""
    orig_save, orig_text = Fig.save, Fig.text
    exact = exact or {}

    def text(self, x, y, s, *a, **k):
        s = exact.get(s, s)
        for o, n in sub:
            s = s.replace(o, n)
        return orig_text(self, x, y, s, *a, **k)

    def save(self, name):
        orig_save(self, stem)
    Fig.save, Fig.text = save, text
    try:
        fn()
    finally:
        Fig.save, Fig.text = orig_save, orig_text


def rtext(f, x, y, s, size=12, **k):
    """오른쪽 끝을 x에 맞춘 글자."""
    f.text(x - tw(s, size), y, s, size=size, anchor="start", **k)


def down_x(f, x, y, w, h):
    """꺼진 서버: 실선 상자 위에 큰 ✕."""
    f.line(x + 4, y + 4, x + w - 4, y + h - 4, sw=1.0, stroke=GREY)
    f.line(x + w - 4, y + 4, x + 4, y + h - 4, sw=1.0, stroke=GREY)


# ===========================================================================
# r5b-lease (덮어 그림)
# ===========================================================================
def lease():
    f = Fig(W, 600)
    f.text(14, 22, "(a) 임대 = 주 서버 열쇠", size=13, anchor="start")
    zh = 300
    cuts = [(14, "평상시"), (282, "주 서버 꺼짐"), (550, "30초(TTL) 뒤")]
    cw, top = 256, 36
    for i, (x, title) in enumerate(cuts):
        zone(f, x, top, cw, zh, title)
        node(f, x + 68, top + 30, 120, 40)
        two(f, x + 128, top + 50, "DB 입구", "HAProxy :5432")
        ax, bx, by = x + 14, x + 140, top + 120
        node(f, ax, by, 102, 44)
        node(f, bx, by, 102, 44)
        cyl(f, x + 58, top + 206, 140, 52)
        two(f, x + 128, top + 236, "열쇠 장부", "etcd 3대")
        if i == 0:
            two(f, ax + 51, by + 22, "주 서버", "db-1")
            two(f, bx + 51, by + 22, "대기 서버", "db-2")
            key(f, ax + 12, by - 12)
            flow(f, [(ax + 51, by + 44), (ax + 51, top + 206)])
            f.text(ax + 60, top + 188, "10초마다 연장", size=12, anchor="start")
            seq(f, ax + 37, top + 184, 1)
            flow(f, [(x + 110, top + 70), (ax + 51, by)])
            gline(f, bx + 51, by + 44, bx + 51, top + 206)
            f.text(bx + 58, top + 188, "지켜봄", size=12, anchor="start", fill=GREY)
        else:
            down_x(f, ax, by, 102, 44)
            two(f, ax + 51, by + 22, "주 서버" if i == 1 else "옛 주 서버", "db-1 꺼짐")
            if i == 1:
                two(f, bx + 51, by + 22, "대기 서버", "db-2")
                blocked(f, [(ax + 51, by + 44), (ax + 51, top + 200)])
                f.text(ax + 60, top + 188, "연장 없음", size=12, anchor="start")
                seq(f, ax + 37, top + 184, 2)
                gline(f, bx + 51, by + 44, bx + 51, top + 206)
                f.text(bx + 58, top + 188, "지켜봄", size=12, anchor="start", fill=GREY)
                key(f, x + 50, top + 282)
                f.text(x + 82, top + 287, "열쇠 남은 시간 30 → 0초", size=12, anchor="start")
            else:
                f.rect(bx, by, 102, 44, rx=0, sw=1.6, stroke=TEAL)
                two(f, bx + 51, by + 22, "새 주 서버", "db-2 승격")
                key(f, bx + 12, by - 12)
                flow(f, [(bx + 51, by + 44), (bx + 51, top + 206)])
                f.text(bx + 44 - tw("열쇠 가져감", 12), top + 188, "열쇠 가져감", size=12, anchor="start")
                seq(f, bx + 66, top + 184, 3)
                flow(f, [(x + 146, top + 70), (bx + 51, by)])
                seq(f, x + 60, top + 96, 4)
                f.text(x + 74, top + 101, "새 주 서버로", size=12, anchor="start")
    y = top + zh + 26
    for k, s in enumerate(["주 서버가 10초마다 열쇠 연장", "연장이 끊김", "30초(TTL) 뒤 대기 서버가 열쇠를 가져가 승격",
                           "DB 입구가 새 주 서버로 보냄"]):
        seq(f, 24 + (k % 2) * 400, y + (k // 2) * 24 - 4, k + 1)
        f.text(40 + (k % 2) * 400, y + (k // 2) * 24, s, size=12, anchor="start")

    y0 = y + 62
    f.text(14, y0, "(b) etcd 3대 = 열쇠 장부를 든 관리인 3명, 2명이 같다고 해야 바뀜(과반수)", size=13, anchor="start")
    hosts = [("db-1", "DB 서버"), ("db-2", "DB 서버"), ("obs-1", "관측 서버")]
    for i, (h, where) in enumerate(hosts):
        cx = 60 + i * 130
        cyl(f, cx, y0 + 22, 104, 50)
        two(f, cx + 52, y0 + 50, f"etcd {h}", where)
    f.text(250, y0 + 96, "평상시: 3명 중 3명", size=12, fill=GREY)
    bx0 = 460
    for i, (h, where) in enumerate(hosts):
        cx = bx0 + i * 116
        if i == 0:
            f.rect(cx, y0 + 22, 100, 50, rx=0, sw=1.0)
            down_x(f, cx, y0 + 22, 100, 50)
            two(f, cx + 50, y0 + 48, f"etcd {h}", "DB 한 대 죽음")
        else:
            cyl(f, cx, y0 + 22, 100, 50)
            two(f, cx + 50, y0 + 50, f"etcd {h}", where)
    f.rect(bx0 + 110, y0 + 14, 230, 66, rx=0, sw=1.6, stroke=TEAL, fill="none")
    f.text(bx0 + 225, y0 + 96, "남은 2명 = 과반수 → 열쇠를 넘길 수 있음", size=12)
    ly = y0 + 134
    legend_x(f, 14, ly, [("solid", "데이터 · 요청"), ("blocked", "막힌 길")])
    lx = 14 + 30 + tw("데이터 · 요청", 12) + 22 + 30 + tw("막힌 길", 12) + 22
    f.rect(lx, ly - 11, 22, 13, rx=0, sw=1.0)
    down_x(f, lx - 2, ly - 13, 26, 17)
    f.text(lx + 30, ly, "꺼진 서버", size=12, anchor="start")
    legend_x(f, lx + 30 + tw("꺼진 서버", 12) + 22, ly, [("teal", "승격 · 과반수 남음")])
    f.h = y0 + 146
    f.save("r5b-lease")


# ===========================================================================
# s9-cluster, r5b-failover-lane: 글자만 바꿈
# ===========================================================================
def cluster():
    _subst(r5.cluster, "s9-cluster", exact={"쓰기 길잡이": "DB 입구"}, sub=(("REST는 LB ·", "REST는 ti-lb-1 ·"),))


def failover_lane():
    _subst(r5.failover_lane, "r5b-failover-lane",
           exact={"로드밸런서": "DB 입구", "HAProxy": "HAProxy :5432",
                  "로드밸런서 쪽 시각은 로드밸런서에서 0.5초마다 본 값(probe.tsv)":
                      "DB 입구 쪽 시각은 ti-lb-1에서 0.5초마다 본 값(probe.tsv). 회색 띠 = 기다림(차례 아님)"},
           sub=(("LB 점검", "DB 입구 점검"),))


# ===========================================================================
# r5b-partition-lane (덮어 그림): 물러남, DB 입구
# ===========================================================================
def partition_lane():
    td = T_DEMOTE()
    f = Fig(W, 640)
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
    ta_new = a["events"]["t_new_primary"] - a["events"]["t_fault"]
    ts_new = s["events"]["t_new_primary"] - s["events"]["t_fault"]
    x0, x1, tmax = 150, 780, 40

    def sx(t):
        return x0 + t * (x1 - x0) / tmax
    f.text(14, 182, "(b) 고립된 뒤의 시간 (장애 = 0초)", size=13, anchor="start")
    ya = 236
    two(f, 70, ya + 4, "비동기", "실행 052428")
    ff, rec = a["first_failure_offset"], a["recovered_offset"]
    f.rect(sx(0), ya - 12, sx(lo) - sx(0), 24, rx=0, sw=1.0, fill="#ffffff")
    f.text((sx(0) + sx(lo)) / 2, ya + 5, f"응답 · 대기 서버에 남음 {n_ack - n_lost}건", size=12)
    seq(f, sx(0) + 16, ya + 30, 1)
    seq(f, sx(lo), ya + 30, 2)
    f.rect(sx(lo), ya - 12, sx(ff) - sx(lo), 24, rx=0, sw=1.8, stroke=ORANGE, fill="#ffffff")
    f.text((sx(lo) + sx(ff)) / 2, ya + 5, f"{n_lost}건", size=12)
    dim(f, sx(0), sx(ff), ya - 26, f"응답 구간 {v1(ff)}초 · 응답받은 {n_ack}건")
    f.rect(sx(ff), ya + 18, sx(rec) - sx(ff), 20, rx=0, sw=1.0, fill=FILL)
    f.text((sx(ff) + sx(rec)) / 2, ya + 33, f"쓰기 중단 {v1(a['write_outage_seconds'])}초 (첫 실패 → 다시 성공)", size=12)
    for t, l1, l2 in ((td["async"], f"+{v1(td['async'])} 물러나기 시작", "(etcd에 못 닿음)"),
                      (ta_new, f"+{v1(ta_new)} 승격", ""), (rec, f"+{v1(rec)} 다시 성공", "")):
        tick(f, sx(t), ya + 54, h=7)
        seq(f, sx(t) - 22, ya + 58, {td["async"]: 3, ta_new: 4, rec: 5}[t])
        if "다시" in l1:
            f.text(sx(t) + 4, ya + 78, l1, size=12, anchor="start")
            continue
        f.text(sx(t), ya + 78, l1, size=12)
        if l2:
            f.text(sx(t), ya + 94, l2, size=12, fill=GREY)
    f.rect(704, ya - 12, 96, 24, rx=0, sw=1.8, stroke=ORANGE)
    f.text(752, ya + 5, f"손실 {a['lost']}건", size=12)

    yb = 392
    two(f, 70, yb + 4, "동기", "실행 060535")
    srec = s["recovered_offset"]
    seq(f, sx(0) + 16, yb + 30, 6)
    f.rect(sx(0), yb - 12, sx(srec) - sx(0), 24, rx=0, sw=1.0, fill=FILL)
    f.text((sx(0) + sx(srec)) / 2, yb + 5,
           f"0초부터 응답 없음 · 쓰기 중단 {v1(s['write_outage_seconds'])}초 (첫 실패 → 다시 성공)", size=12)
    for t, l1, l2 in ((td["sync"], f"+{v1(td['sync'])} 물러나기 시작", "(etcd에 못 닿음)"),
                      (ts_new, f"+{v1(ts_new)} 승격", ""), (srec, f"+{v1(srec)} 다시 성공", "")):
        tick(f, sx(t), yb + 28, h=7)
        seq(f, sx(t) - 22, yb + 32, {td["sync"]: 7, ts_new: 8, srec: 9}[t])
        if "다시" in l1:
            f.text(sx(t) + 4, yb + 68, l1, size=12, anchor="start")
            continue
        f.text(sx(t), yb + 52, l1, size=12)
        if l2:
            f.text(sx(t), yb + 68, l2, size=12, fill=GREY)
    f.rect(704, yb - 12, 96, 24, rx=0, sw=1.6, stroke=TEAL)
    f.text(752, yb + 5, f"손실 {s['lost']}건", size=12)
    f.text(sx(0), yb + 98, "동기 = 주 서버가 대기 서버의 사본 영수증을 기다림 → 고립되자 곧바로 응답이 멈춤",
           size=12, anchor="start", fill=GREY)

    ay = 512
    taxis(f, x0, x1, ay, tmax, 5, sx)
    nm_box(f, 150, ay + 34, "앞쪽 응답분이 남은 까닭: 확인 안 함")
    f.text(14, ay + 86, "눈금 = 시점(Patroni 로그 · DB 입구 관찰). 옅은 회색 = 쓰기가 멈춘 구간. 주황 테두리 = 응답받았는데 사라진 주문",
           size=12, anchor="start", fill=GREY)
    f.h = ay + 100
    f.save("r5b-partition-lane")


# ===========================================================================
# r5b-sync-degrade (덮어 그림)
# ===========================================================================
def sync_degrade():
    r_allow, r_strict, r_part = _r("051806-replica-crash"), _r("052117-replica-crash"), _r("060535-partition")
    td = T_DEMOTE()
    t_new = r_part["events"]["t_new_primary"] - r_part["events"]["t_fault"]
    f = Fig(W, 500)
    node(f, 14, 190, 150, 56)
    two(f, 89, 214, "동기 복제", "사본까지 적고 영수증")
    # 위: 대기 서버만 사라짐
    f.text(480, 30, "대기 서버만 사라짐", size=13)
    flow(f, [(164, 206), (190, 206), (190, 120), (204, 120)])
    diamond(f, 264, 120, 120, 60, "정책")
    # 강등 허용: 멈춤 → etcd에 적고 비동기로 계속
    flow(f, [(324, 120), (340, 120), (340, 76), (370, 76)])
    rtext(f, 334, 92, "강등 허용")
    node(f, 370, 50, 160, 52)
    f.text(450, 72, f"쓰기 멈춤 {v1(r_allow['write_outage_seconds'])}초", size=13)
    f.text(450, 90, "나눠 재지 않음", size=12, fill=ORANGE)
    flow(f, [(530, 76), (560, 76)])
    f.rect(560, 50, 246, 52, rx=0, sw=1.6, stroke=TEAL)
    two(f, 683, 72, "etcd에 적고 비동기로 계속", "운영 설정")
    f.text(560, 120, f"손실 {r_allow['lost']} · 실행 051806", size=12, anchor="start", fill=GREY)
    # 엄격
    flow(f, [(340, 120), (340, 164), (370, 164)])
    rtext(f, 334, 162, "엄격")
    node(f, 370, 138, 220, 52)
    two(f, 480, 160, "돌아올 때까지 멈춤", "synchronous_mode_strict")
    f.text(604, 160, f"쓰기 중단 {v1(r_strict['write_outage_seconds'])}초", size=13, anchor="start")
    f.text(604, 178, f"손실 {r_strict['lost']} · 실행 052117", size=12, anchor="start", fill=GREY)
    # 아래: 주 서버가 고립됨(실행 060535)
    f.text(480, 290, "주 서버가 고립됨 (실행 060535)", size=13)
    flow(f, [(164, 230), (190, 230), (190, 330), (204, 330)])
    bw, gap, y = 136, 18, 306
    boxes = [("etcd에 닿지 않음", "강등 못 함"), ("응답 멈춤", "영수증 못 줌"),
             (f"+{v1(td['sync'])} 물러나기 시작", "demoting self(로그)"), (f"TTL 끝 · +{v1(t_new)}", "대기 서버 승격")]
    for i, (a, b) in enumerate(boxes):
        x = 204 + i * (bw + gap)
        if i == 3:
            f.rect(x, y, bw, 48, rx=0, sw=1.6, stroke=TEAL)
        else:
            node(f, x, y, bw, 48)
        two(f, x + bw / 2, y + 20, a, b, size=12 if i == 2 else 13)
        if i:
            flow(f, [(x - gap, y + 24), (x, y + 24)])
    f.text(204 + 2 * (bw + gap) + bw / 2, y + 70,
           f"쓰기 중단 {v1(r_part['write_outage_seconds'])}초 · 손실 {r_part['lost']}", size=12)
    nm_box(f, 204, y + 58, "강등에 etcd 기록 필요: 로그 확인 안 함")
    f.text(14, 412, "동기 = 사본까지 적은 뒤 영수증. 비동기 = 영수증부터. 강등 = 동기 → 비동기로 바뀜.",
           size=12, anchor="start", fill=GREY)
    f.text(14, 430, "물러남 = 열쇠를 잃은 주 서버가 스스로 쓰기를 멈추고 대기 서버가 됨", size=12, anchor="start", fill=GREY)
    legend_x(f, 14, 466, [("solid", "다음 상태"), ("teal", "운영 설정 · 손실 0"), ("box", "거치는 상태 · 쓰지 않는 정책")])
    f.h = 480
    f.save("r5b-sync-degrade")


# ===========================================================================
# r6b-demote-clock: 옛 주 서버의 물러남이 대기 서버의 승격보다 먼저
# ===========================================================================
def _t503(rid, col):
    """옛 주 서버의 /primary가 처음 200이 아니게 된 시각 − 장애(probe.tsv, ti-lb-1에서 0.5초마다). col: 1 = ti-db-1, 2 = ti-db-2"""
    e = _r(rid)["events"]
    for line in (REP / f"20261204-{rid}" / "probe.tsv").read_text().splitlines():
        x = line.split("\t")
        if float(x[0]) > e["t_fault"] and x[col] != "200":
            return float(x[0]) - e["t_fault"]
    raise SystemExit(f"{rid}: /primary가 200이 아니게 된 표본이 없다")


def demote_clock():
    td = T_DEMOTE()
    t503 = {"052428-partition": _t503("052428-partition", 1), "060535-partition": _t503("060535-partition", 2)}
    assert v1(t503["052428-partition"]) == "26.2" and v1(t503["060535-partition"]) == "28.7"
    runs = [("052428-partition", "비동기", td["async"]), ("060535-partition", "동기", td["sync"])]
    f = Fig(W, 420)
    x0, x1, tmax = 170, 780, 40

    def sx(t):
        return x0 + t * (x1 - x0) / tmax
    y = 40
    for rid, name, t_dem in runs:
        r = _r(rid)
        t_new = r["events"]["t_new_primary"] - r["events"]["t_fault"]
        f.text(14, y - 8, f"{name} · 실행 {rid.split('-')[0]}", size=13, anchor="start")
        # 옛 주 서버 줄
        two(f, 80, y + 22, "옛 주 서버", "고립됨")
        f.rect(sx(0), y + 8, sx(t_dem) - sx(0), 22, rx=0, sw=1.0, fill="#ffffff")
        f.text((sx(0) + sx(t_dem)) / 2, y + 24, "주 서버 · etcd에 닿지 않음", size=12)
        tick(f, sx(t_dem), y + 19, h=14)
        seq(f, sx(t_dem) - 18, y - 4, 3 if rid.startswith("0524") else 7)
        f.text(sx(t_dem) + 6, y + 24, f"+{v1(t_dem)} 물러나기 시작", size=12, anchor="start")
        t5 = t503[rid]
        tick(f, sx(t5), y + 19, h=14)
        f.text(sx(t5) + 6, y + 24, f"+{v1(t5)} /primary 503", size=12, anchor="start")
        # 대기 서버 줄
        two(f, 80, y + 70, "대기 서버", "열쇠를 기다림")
        f.rect(sx(0), y + 56, sx(t_new) - sx(0), 22, rx=0, sw=1.0, fill=FILL)
        f.text((sx(0) + sx(t_new)) / 2, y + 72, "TTL 30초가 끝나기를 기다림", size=12)
        tick(f, sx(t_new), y + 67, h=14)
        f.rect(sx(t_new), y + 56, sx(tmax) - sx(t_new), 22, rx=0, sw=1.6, stroke=TEAL)
        f.text(sx(t_new) + 6, y + 72, f"+{v1(t_new)} 승격", size=12, anchor="start")
        seq(f, sx(t_new) - 16, y + 67, 4 if rid.startswith("0524") else 8)
        # 아무도 쓰지 않는 틈
        gline(f, sx(t5), y + 34, sx(t5), y + 98)
        gline(f, sx(t_new), y + 82, sx(t_new), y + 98)
        dim(f, sx(t5), sx(t_new), y + 100, f"주 서버로 답하지 않음 → 승격 {v1(t_new - t5)}초")
        y += 140
    ay = y - 14
    taxis(f, x0, x1, ay, tmax, 5, sx, title="장애 = 0초")
    f.rect(14, ay + 50, 380, 26, rx=0, sw=1.6, stroke=TEAL)
    f.text(204, ay + 68, "옛 주 서버 503이 승격보다 먼저(DB 입구 경유 기준)", size=12)
    f.text(14, ay + 160, "/primary가 둘 다 200인 표본 0(events.json, probe.tsv). 물러남이 끝났다는 로그(demoted self)는",
           size=12, anchor="start", fill=GREY)
    f.text(14, ay + 178, "+61.7 · +61.6초에 찍혔다(승격 뒤, 고립을 푼 +60.0 뒤). 그 사이 옛 주 서버 DB에 직접 쓰면 받았는지는 확인 안 함", size=12, anchor="start", fill=GREY)
    f.text(410, ay + 60, "설정: ttl 30 · loop_wait 10 · retry_timeout 10", size=12, anchor="start", fill=GREY)
    f.text(410, ay + 76, "(group_vars/all/main.yml 32~34행)", size=12, anchor="start", fill=GREY)
    nm_box(f, 14, ay + 86, "약 18초가 이 설정에서 어떻게 나오는지: 확인 안 함")
    f.text(14, ay + 132, "물러나기 시작 = Patroni 로그 \"demoting self because DCS is not accessible\" · 503 = probe.tsv · 승격 = events.json",
           size=12, anchor="start", fill=GREY)
    f.h = ay + 188
    f.save("r6b-demote-clock")


# ===========================================================================
# r6b-tradeoff: 고립 실험의 맞바꿈, 장애 = 0 기준 시간축
# ===========================================================================
def tradeoff():
    """고립 실험의 맞바꿈을 장애 = 0초 시간축으로: 비동기 0~17.6초 응답했지만 끝 83건 무효 + 17.6~34.0초 실패, 동기 0~34.7초 실패."""
    a, s = _r("052428-partition"), _r("060535-partition")
    _, n_ack, n_lost, lo, _ = r5._partition_counts("052428-partition")
    ff, rec = a["first_failure_offset"], a["recovered_offset"]
    srec = s["recovered_offset"]
    f = Fig(W, 356)
    x0, x1, tmax = 150, 780, 40

    def sx(t):
        return x0 + t * (x1 - x0) / tmax
    ya, yb = 70, 190
    # 비동기
    two(f, 70, ya + 4, "비동기", "실행 052428")
    f.rect(sx(0), ya - 14, sx(lo) - sx(0), 28, rx=0, sw=1.0, fill="#ffffff")
    f.text((sx(0) + sx(lo)) / 2, ya + 5, f"응답 · 남음 {n_ack - n_lost}건", size=12)
    f.rect(sx(lo), ya - 14, sx(ff) - sx(lo), 28, rx=0, sw=1.8, stroke=ORANGE, fill="#ffffff")
    f.text((sx(lo) + sx(ff)) / 2, ya + 5, f"{n_lost}건", size=12)
    f.rect(sx(ff), ya - 14, sx(rec) - sx(ff), 28, rx=0, sw=1.0, fill=FILL)
    f.text((sx(ff) + sx(rec)) / 2, ya + 5, f"실패 {v1(a['write_outage_seconds'])}초", size=12)
    dim(f, sx(0), sx(ff), ya - 30, f"응답했지만 끝 {n_lost}건은 무효 (0~{v1(ff)}초)")
    f.rect(704, ya - 14, 96, 28, rx=0, sw=1.8, stroke=ORANGE)
    f.text(752, ya + 5, f"손실 {a['lost']}건", size=12)
    # 동기
    two(f, 70, yb + 4, "동기(운영)", "실행 060535")
    f.rect(sx(0), yb - 14, sx(srec) - sx(0), 28, rx=0, sw=1.0, fill=FILL)
    f.text((sx(0) + sx(srec)) / 2, yb + 5, f"0초부터 실패 {v1(s['write_outage_seconds'])}초", size=12)
    f.rect(704, yb - 14, 96, 28, rx=0, sw=1.6, stroke=TEAL)
    f.text(752, yb + 5, f"손실 {s['lost']}건", size=12)
    # 축
    ay = 250
    taxis(f, x0, x1, ay, tmax, 5, sx, title="장애 = 0초")
    f.text(14, 322, "짧은 실패 + 손실 83건 ↔ 긴 실패 + 손실 0건. 운영은 동기로 정했다.", size=13, anchor="start", fill=TEAL)
    f.text(14, 342, "같은 고립 실험(초당 20건, 각 1회). 옅은 회색 = 실패 구간, 주황 테두리 = 응답받았는데 사라진 주문", size=12, anchor="start", fill=GREY)
    f.h = 356
    f.save("r6b-tradeoff")


# ===========================================================================
# r6b-delete-timeline: 실수 삭제 → 시점 복구의 시간 띠
# ===========================================================================
def delete_timeline():
    d = REPO / "docs" / "reports" / "chaos" / "20261204-035646-accidental-delete"
    r = json.loads((d / "result.json").read_text(encoding="utf-8"))
    c = r["clock"]

    def sec(hms):
        h, m, s = hms.split(":")
        return int(h) * 3600 + int(m) * 60 + float(s)
    t0 = sec(c["fault"])
    t_rs, t_ff, t_ok = sec(c["recover_start"]) - t0, sec(c["first_failure"]) - t0, sec(c["first_ok_after_recovery"]) - t0
    f = Fig(W, 330)
    x0, x1, tmax = 60, 760, 120

    def sx(t):
        return x0 + t * (x1 - x0) / tmax
    y = 70
    f.rect(sx(0), y, sx(t_ff) - sx(0), 26, rx=0, sw=1.0, fill="#ffffff")
    f.text((sx(0) + sx(t_rs)) / 2, y + 18, "삭제된 채 응답 · 이 사이 응답분은 되돌리며 버림", size=12)
    f.rect(sx(t_ff), y, sx(t_ok) - sx(t_ff), 26, rx=0, sw=1.0, fill=FILL)
    f.text((sx(t_ff) + sx(t_ok)) / 2, y + 18, f"서비스 중단 {v1(r['service_outage_seconds'])}초", size=12)
    for i, (t, s) in enumerate([(0, "삭제(DELETE)"), (t_rs, f"+{v1(t_rs)} 복구 시작"),
                                (t_ff, f"+{v1(t_ff)} 첫 실패"), (t_ok, f"+{v1(t_ok)} 다시 성공")]):
        tick(f, sx(t), y + 13, h=20)
        seq(f, sx(t), y - 22, i + 1)
        if i == 0:
            f.text(sx(t) + 6, y + 50, s, size=12, anchor="start")
        elif i == 2:
            f.text(sx(t) + 6, y + 50, s, size=12, anchor="start")
        elif i == 1:
            rtext(f, sx(t) - 6, y + 50, s)
        else:
            f.text(sx(t) + 6, y + 70, s, size=12, anchor="start")
    dim(f, sx(0), sx(t_ok), y + 92, f"측정 RTO {v1(r['measured_rto_seconds'])}초 (삭제 → 다시 성공)")
    taxis(f, x0, x1, y + 120, tmax, 20, sx)
    # 주문의 셈
    yb = y + 182
    f.rect(14, yb, 250, 44, rx=0, sw=1.6, stroke=TEAL)
    two(f, 139, yb + 20, f"삭제 전 응답 {r['acked_before_boundary']}건", f"손실 {r['lost_acked_orders']}건")
    f.rect(280, yb, 526, 44, rx=0, sw=1.6, stroke=ORANGE)
    two(f, 543, yb + 20, f"삭제 뒤 응답 {r['acked_missing_total']}건 사라짐",
        f"설계상 버림 {r['acked_after_boundary_discarded_by_design']} + 복구 시작 뒤 {r['acked_missing_after_recover_start']}")
    nm_box(f, 480, yb + 52, f"복구 시작 뒤 {r['acked_missing_after_recover_start']}건의 원인: 확인 안 함")
    f.text(14, yb + 70, "실행 20261204-035646 · 5GB · 시각은 result.json clock", size=12, anchor="start", fill=GREY)
    f.h = yb + 84
    f.save("r6b-delete-timeline")


# ===========================================================================
# s9-failover (교체): 패킷 손실 TTL 10에 해제 눈금
# ===========================================================================
def failover():
    flaky = _r("054557-flaky")
    ev = flaky["events"]
    t_heal = ev["t_heal"] - ev["t_fault"]
    t_new = ev["t_new_primary"] - ev["t_fault"]
    ff = flaky["first_failure_offset"]
    part = _r("052428-partition")
    orig_save = Fig.save
    W0 = 260

    def save(self, name):
        # 막대의 가로: x0 = 260, x1 = 700, vmax = 90 (part_r5b.failover와 같음). 줄은 40 + 34 × 차례
        def sx(v):
            return W0 + v * (700 - W0) / 90
        y = 40 + 34 * 8   # 패킷 손실 40% · TTL 10 (RUNS의 9번째)
        f = self
        f.line(sx(t_heal - ff), y, sx(t_heal - ff), y + 26, sw=2.4, stroke=INK)
        f.text(sx(t_heal - ff), y - 2, f"손실 해제 +{v1(t_heal)}", size=11)
        lab = f"{v1(flaky['write_outage_seconds'])}초"
        f.text(sx(flaky["write_outage_seconds"]) + 8 + tw(lab, 12) + 10, y + 18,
               f"승격 +{v1(t_new)}은 해제 뒤", size=12, anchor="start")
        y2 = 40 + 34 * 5  # 주 서버 고립 · 비동기
        lab2 = f"{v1(part['write_outage_seconds'])}초 · 손실 {part['lost']}건"
        f.text(sx(part["write_outage_seconds"]) + 8 + tw(lab2, 12) + 10, y2 + 18,
               f"첫 실패 전 {v1(part['first_failure_offset'])}초 응답", size=12, anchor="start", fill=GREY)
        orig_save(self, name)
    Fig.save = save
    try:
        r5.failover()
    finally:
        Fig.save = orig_save


# ===========================================================================
# s9-policy (교체): 넷째 줄
# ===========================================================================
def policy():
    td = T_DEMOTE()
    fl = _r("054557-flaky")
    t_new = fl["events"]["t_new_primary"] - fl["events"]["t_fault"]
    t_heal = fl["events"]["t_heal"] - fl["events"]["t_fault"]
    f30 = _r("054854-flaky")
    _subst(r5.policy, "s9-policy",
           exact={"흔들리는 망에서 불필요한 전환": f"흔들리면 +{v1(td['flaky'])} 물러남, 중단은 안 줄어듦",
                  "TTL 10은 10초 빠르지만": "TTL 10은 꺼짐에 10초 빠르지만",
                  "패킷 손실 40%: TTL 10만 전환": f"손실 40% · TTL 10: 승격 +{v1(t_new)}",
                  f"중단 {v1(fl['write_outage_seconds'])} · {v1(f30['write_outage_seconds'])}초(줄지 않음)":
                      f"해제 +{v1(t_heal)} 뒤 · 중단 {v1(fl['write_outage_seconds'])}"
                      f"(TTL 30 {v1(f30['write_outage_seconds'])})초"})


# ===========================================================================
# s9-rewind-gap (교체): 위치 셋
# ===========================================================================
REJOIN_FIXED = ["050827-primary-crash", "051148-primary-crash", "051458-primary-crash", "051806-replica-crash",
                "052117-replica-crash", "052428-partition", "052731-patroni-freeze", "054557-flaky", "054854-flaky",
                "060535-partition"]


def _rejoin(rid):
    e = _r(rid)["events"]
    return e["t_rejoin"] - e["t_heal"]


def rewind_gap():
    allr = [_rejoin(x) for x in REJOIN_FIXED]
    crash = [_rejoin(x) for x in REJOIN_FIXED if "primary-crash" in x]
    # 옛 주 서버가 되붙은 것 = 전환이 일어난 실행(대기 서버 꺼짐 2회, 전환 없음 054854 제외)
    old = [_rejoin(x) for x in REJOIN_FIXED if "replica-crash" not in x and x != "054854-flaky"]
    assert len(old) == 7
    log = (REP / "20261204-043524-primary-crash" / "patroni-log-ti-db-1.txt").read_text()
    assert "8/D700A270" in log and "8/D50125C0" in log
    tl0 = json.loads((REP / "20261204-043524-primary-crash" / "patroni-before.json").read_text())
    tl1 = json.loads((REP / "20261204-043524-primary-crash" / "patroni-after.json").read_text())

    def tl(js):
        return max(m.get("TL", 0) for m in (js.get("members", js) if isinstance(js, dict) else js))
    f = Fig(W, 470)
    f.text(40, 24, "pg_rewind = 두 갈래가 갈라지기 전의 마지막 공통 체크포인트까지 되감는 도구", size=12, anchor="start")
    f.text(40, 42, "8/BC 같은 값 = WAL 안의 위치(LSN, 책의 쪽 번호처럼 앞으로만 커짐)", size=12, anchor="start", fill=GREY)
    yA, yB = 130, 206
    xBC, xD5, xD7, xOff = 120, 300, 500, 630
    f.line(40, yA, xOff, yA, sw=1.6)
    f.text(xOff + 12, yA + 5, f"TL {tl(tl0)} · 옛 주 서버 db-1", size=12, anchor="start")
    f._path([(xD7, yA), (xD7 + 20, yB), (720, yB)], False, 1.6, INK, arrow=True)
    f.text(xD7 + 40, yB + 22, f"TL {tl(tl1)} · 새 주 서버 db-2(승격)", size=12, anchor="start")
    for x in (xBC, xD5, xD7, xOff):
        tick(f, x, yA)
    f.text(xBC, yA + 28, "8/BC 요청한 WAL 조각", size=12)
    f.text(xD5, yA + 28, "8/D5 공통 체크포인트", size=12)
    f.text(xD7 - 6 - tw("8/D7 갈라진 곳", 12), yA + 28, "8/D7 갈라진 곳", size=12, anchor="start")
    f.text(xOff, yA + 28, "db-1 꺼짐", size=12)
    nm_box(f, xD7 + 14, yB + 36, "8/BC가 앞인 까닭: 확인 안 함(재생 시작점으로 추정)")
    # 1 되감기
    f._path([(xOff, yA - 12), (xOff, yA - 40), (xD5, yA - 40), (xD5, yA - 13)], False, 1.0, INK, arrow=True)
    seq(f, (xD5 + xOff) / 2 - 80, yA - 40, 1)
    f.text((xD5 + xOff) / 2 - 66, yA - 48, "8/D5까지 되감음", size=12, anchor="start")
    # 요청(번호 없음: 발표 69장과 같게 1 되감음 · 2 없음 · 3 받음)
    f._path([(xD5, yA - 13), (xD5, yA - 64), (xBC, yA - 64), (xBC, yA - 13)], False, 1.0, INK, arrow=True)
    f.text((xBC + xD5) / 2 - 90, yA - 72, "다시 켤 때 8/BC부터 요청", size=12, anchor="start")
    # 2, 3 어디서 받나
    yb = 300
    f.rect(40, yb, 230, 52, rx=0, sw=1.6, stroke=ORANGE, fill="#ffffff")
    two(f, 155, yb + 26, "새 주 서버의 pg_wal", "8/BC 이미 지워짐")
    f.rect(330, yb, 230, 52, rx=0, sw=1.6, stroke=TEAL, fill="#ffffff")
    two(f, 445, yb + 26, "WAL-G 저장소", "8/BC 있음(db-1이 올림)")
    blocked(f, [(xBC, yA + 40), (xBC, yb)])
    seq(f, xBC + 18, 250, 2)
    f.text(xBC + 32, 254, "고치기 전: 없음", size=12, anchor="start")
    flow(f, [(445, yb), (xBC + 24, yA + 40)])
    seq(f, 400, 262, 3)
    f.text(414, 266, "고친 뒤: 받음", size=12, anchor="start")
    f.text(590, yb + 14, "고친 것: 대기 서버에도", size=12, anchor="start")
    f.text(590, yb + 32, "저장소를 읽는 길(restore_command)", size=12, anchor="start")
    f.text(590, yb + 50, f"→ 고친 뒤 대기 서버 복귀 10회 {v1(min(allr))}~{v1(max(allr))}초", size=12, anchor="start")
    f.text(590, yb + 68, f"(옛 주 서버 되붙기 7회 {v1(min(old))}~{v1(max(old))}초,", size=12, anchor="start", fill=GREY)
    f.text(590, yb + 86, f"그중 주 서버 꺼짐 3회 {v1(min(crash))}~{v1(max(crash))}초)", size=12, anchor="start", fill=GREY)
    f.text(40, yb + 116, f"{r5.TL_TAG}: 이 장애로 {tl(tl0)} → {tl(tl1)} (실행 043524, patroni-before · after.json)",
           size=12, anchor="start", fill=GREY)
    f.text(40, yb + 134, "되붙기 = 장애를 푼 시각(t_heal) → 다시 streaming(t_rejoin), events.json", size=12,
           anchor="start", fill=GREY)
    legend_x(f, 40, yb + 166, [("orange", "문제"), ("teal", "해결"), ("solid", "데이터 방향"), ("blocked", "막힌 길")])
    f.h = yb + 178
    f.save("s9-rewind-gap")


FIGS = {
    "r5b-lease": lease,
    "r5b-failover-lane": failover_lane,
    "r5b-partition-lane": partition_lane,
    "r5b-sync-degrade": sync_degrade,
    "r6b-demote-clock": demote_clock,
    "r6b-tradeoff": tradeoff,
    "r6b-delete-timeline": delete_timeline,
}

from paper_parts import part_s9  # noqa: E402

part_s9.FIGS.update({
    "s9-cluster": cluster,
    "s9-failover": failover,
    "s9-policy": policy,
    "s9-rewind-gap": rewind_gap,
})
