"""논문용 그림: 5회차 페르소나 검토 반영(보고서 뒤쪽, 3장~부록). 접두어 r5b-.

5회차 결정(docs/review/rounds/05-*.md)을 따른다. 앞 회차 약속은 그대로다.
- 차례는 숫자 든 검은 원(그림마다 1부터). 흰 원 ①②③은 차례가 아닌 목록에만. 시간 위의 시점은 짧은 세로 눈금.
- 선 세 가지: 진한 실선 = 데이터·요청 방향, 회색 꺾쇠(part_v.conn) = 연결을 거는 쪽, 점선 + ✕ = 막힌 길.
- 주황 글씨는 "재지 않음·확인 안 함"에만. 손실·한계는 주황 테두리 상자(글씨는 검정). 주황 화살표는 쓰지 않는다.
- 청록 = 채택·적용·안전. 비교 대상(동기/비동기 막대)은 회색 명암이나 무늬로 나눈다.
- 상자는 윗줄에 하는 일, 아랫줄에 제품 이름. 다른 실행의 값은 † 회색 참고 상자.
- 값 표기는 result.json 값을 f"{x:.1f}"로(24.2초, 88.0초, 16.4초, 34.8초, 43.5초 …).
- 9단계 실험 이름은 낱말로(쓰기 비용, 주 서버 꺼짐, 대기 서버 꺼짐, 주 서버 고립, Patroni 멈춤, 패킷 손실 40%).
  T1~T6 코드는 보고서 부록 표 63의 "스크립트 코드" 열에만 둔다.
- 비유 하나: 임대 = 주 서버 열쇠(10초마다 연장, 30초(TTL) 동안 연장이 없으면 대기 서버가 가져가 승격),
  etcd = 열쇠 장부를 든 관리인 3명(2명이 같다고 해야 바뀜, 과반수).

이 파일은 정렬 순서로 part_r4c 뒤, part_s~part_z 앞에 읽힌다.
- part_s9(s9-*)는 이 파일보다 뒤라 같은 이름으로 덮을 수 없다. 단계 문서 09도 같은 이름을 쓰므로 이름을 유지하려고,
  이 파일을 읽을 때 part_s9.FIGS의 해당 항목을 이 파일의 함수로 바꿔 넣는다(part_s9.py 자체는 고치지 않는다).
- part_c(restore-pipeline), part_p(dc-limits-next)는 앞이라 같은 이름으로 덮는다.
- part_y(cw-restore-isolation, pr-backup-events)는 뒤라 새 이름(r5b-)으로 그린다.

그림 이름과 근거(실행 ID는 docs/reports/replication/의 결과 디렉터리, 시각은 KST)
- r5b-lease             임대(주 서버 열쇠)와 etcd 3대(과반수). ansible/roles/etcd/tasks/main.yml 1~2행(db-1·db-2·obs-1, 과반수 2/3),
                        TTL 30 · loop_wait 10(chaos/failover-drill.sh 12행 "비우면 30(10, 10)")
- s9-cluster            (part_s9 항목 교체) 검은 원 1~7, /primary 점검 두 갈래(200 = 주 서버, 503 = 대기:
                        각 실행의 probe.tsv = 로드밸런서에서 0.5초마다 curl, haproxy.cfg.j2 38행), etcd 묶음 선,
                        한계 상자(etcd tasks 2행 인증·TLS 없음, patroni config.yml.j2 9행 0.0.0.0:8008,
                        방화벽은 etcd tasks 32~38행 · patroni tasks 64~70행)
- r5b-failover-lane     050827-primary-crash: events.json, probe.tsv(옛 주 서버 뺌 +4.2, /primary 200 +30.7,
                        새 주 서버 넣음 +31.7), result.json(다시 성공 +34.3). † 051148(동기) 36.2초
- r5b-partition-lane    052428(비동기): result.json, loadgen.jsonl, present-items.txt(응답받은 352건, 사라진 83건은
                        +13.5~17.6초 응답분), patroni-log-ti-db-1.txt(14:25:20.256 "demoting self because DCS is not
                        accessible", 장애 14:25:02.67), probe.tsv. 060535(동기): result.json, patroni-log-ti-db-2.txt(15:06:28.488),
                        probe.tsv. 막힌 길은 chaos/failover-drill.sh 131~135행
- r5b-sync-degrade      051806(강등 허용 43.5초), 052117(엄격 88.0초), 060535(고립 34.8초). "강등은 etcd 기록이 필요"는
                        Patroni 동작 설명 기준이고 로그로 확인하지 않았다(051806·052117 로그에 해당 줄 없음)
- s9-failover           (교체) 10회 result.json. 쌓은 막대 = 첫 실패 → 승격(events.json t_new_primary) | 승격 → 다시 성공
- s9-write-cost         (교체) 042934-write-cost/results.jsonl. 지연은 VM마다 송신(chaos/write-cost.sh 9행)
- s9-policy             (교체) T 코드를 낱말로, "맞바꿈"을 풀어 씀
- s9-rewind-gap         (교체) 트러블슈팅 018(043524). TL 16(023804 전) → 25(043524 뒤), patroni-before/after.json
- r5b-scope-recovery    r4b-scope-recovery의 ⑤를 대기 서버 자동 승격(주 서버 꺼짐 34.3·36.2초)으로
- restore-pipeline      (덮어 그림) ①~⑧ → 검은 원 1~8
- r5b-restore-isolation cw-restore-isolation의 ①~⑥ → 검은 원 1~6
- r5b-backup-events     pr-backup-events를 12/4 백업 정책으로(group_vars/all/main.yml 128·129행, retain 2), VM 7대
- dc-limits-next        (덮어 그림) 한 대뿐인 서버 3대, 복제 묶음(워치독, 무인증 평문, 1회, 재실험, 빈 상태 재현)
"""
import json
import re
from pathlib import Path

import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, cyl, actor, doc, diamond, zone, flow, blocked
from paper_parts.part_v import conn, two, tw
from paper_parts.part_x import TEAL, ORANGE, cbox, gline, dim, legend_x
from paper_parts.part_r3a import seq, ref_box, nm_box

REPO = Path(__file__).resolve().parents[3]
REP = REPO / "docs" / "reports" / "replication"
W = 820
DARK = "#9a9a9a"   # 막대의 둘째 구간(승격 → 다시 성공)
TL_TAG = "TL = 승격 · 복구마다 +1, 실행마다 다름"


def _r(rid):
    return json.loads((REP / f"20261204-{rid}" / "result.json").read_text(encoding="utf-8"))


def _jsonl(p):
    return [json.loads(x) for x in Path(p).read_text(encoding="utf-8").splitlines() if x.strip()]


def v1(x):
    return f"{x:.1f}"


def tick(f, x, y, h=9, sw=2.4):
    """시간 위의 시점. 짧은 세로 눈금."""
    f.line(x, y - h, x, y + h, sw=sw)


def hatch(f, x, y, w, h, step=6, stroke=GREY):
    """회색 빗금 무늬 막대(동기 막대). 테두리는 검정."""
    f.rect(x, y, w, h, rx=0, sw=1.0, fill="#ffffff")
    c = step
    while c < w + h:
        # (x + c, y + h)에서 왼쪽 위로 45도. 상자 안으로 자른다.
        x1, y1 = x + c, y + h
        x2, y2 = x + c - h, y
        if x1 > x + w:
            y1 -= x1 - (x + w)
            x1 = x + w
        if x2 < x:
            y2 += x - x2
            x2 = x
        if y1 > y2 + 0.5:
            f.line(x1, y1, x2, y2, sw=0.8, stroke=stroke)
        c += step
    f.rect(x, y, w, h, rx=0, sw=1.0, fill="none")


def key(f, x, y, s=1.0, stroke=INK):
    """열쇠 아이콘(원 + 자루). x, y는 원의 가운데."""
    r = 6 * s
    f.dot(x, y, r=r, sw=1.4, fill="#ffffff")
    f.line(x + r, y, x + r + 16 * s, y, sw=1.6, stroke=stroke)
    f.line(x + r + 12 * s, y, x + r + 12 * s, y + 5 * s, sw=1.6, stroke=stroke)
    f.line(x + r + 16 * s, y, x + r + 16 * s, y + 6 * s, sw=1.6, stroke=stroke)


def taxis(f, x0, x1, y, tmax, step, sx, title=None):
    f.line(x0, y, x1, y, sw=1.0)
    t = 0
    while t <= tmax + 1e-9:
        f.line(sx(t), y, sx(t), y + 4, sw=1.0)
        f.text(sx(t), y + 18, str(t), size=12)
        t += step
    f.text(x1 + 6, y + 18, "초", size=12, anchor="start", fill=GREY)
    if title:
        f.text((x0 + x1) / 2, y + 38, title, size=12, fill=GREY)


# ===========================================================================
# r5b-lease: 임대 = 주 서버 열쇠, etcd 3대 = 장부 관리인
# ===========================================================================
def lease():
    f = Fig(W, 600)
    f.text(14, 22, "(a) 임대 = 주 서버 열쇠", size=13, anchor="start")
    zh = 300
    cuts = [(14, "평상시"), (282, "주 서버 꺼짐"), (550, "30초(TTL) 뒤")]
    cw, top = 256, 36
    for i, (x, title) in enumerate(cuts):
        zone(f, x, top, cw, zh, title)
        # 로드밸런서, 주 서버(왼쪽), 대기 서버(오른쪽), 장부(etcd)
        node(f, x + 68, top + 30, 120, 40)
        two(f, x + 128, top + 50, "쓰기 길잡이", "HAProxy")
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
        elif i == 1:
            node(f, ax, by, 102, 44, dashed=True)
            two(f, ax + 51, by + 22, "주 서버", "db-1 꺼짐")
            f.cross(ax + 92, by + 6, r=6)
            two(f, bx + 51, by + 22, "대기 서버", "db-2")
            blocked(f, [(ax + 51, by + 44), (ax + 51, top + 200)])
            f.text(ax + 60, top + 188, "연장 없음", size=12, anchor="start")
            seq(f, ax + 37, top + 184, 2)
            gline(f, bx + 51, by + 44, bx + 51, top + 206)
            f.text(bx + 58, top + 188, "지켜봄", size=12, anchor="start", fill=GREY)
            key(f, x + 50, top + 282)
            f.text(x + 82, top + 287, "열쇠 남은 시간 30 → 0초", size=12, anchor="start")
        else:
            node(f, ax, by, 102, 44, dashed=True)
            two(f, ax + 51, by + 22, "옛 주 서버", "db-1 꺼짐")
            f.rect(bx, by, 102, 44, rx=0, sw=1.6, stroke=TEAL)
            two(f, bx + 51, by + 22, "새 주 서버", "db-2 승격")
            key(f, bx + 12, by - 12)
            flow(f, [(bx + 51, by + 44), (bx + 51, top + 206)])
            f.text(bx + 44 - tw("열쇠 가져감", 12), top + 188, "열쇠 가져감", size=12, anchor="start")
            seq(f, bx + 66, top + 184, 3)
            flow(f, [(x + 146, top + 70), (bx + 51, by)])
            seq(f, x + 60, top + 96, 4)
            f.text(x + 74, top + 101, "새 주 서버로", size=12, anchor="start")
    # 차례 설명(이름표만)
    y = top + zh + 26
    for k, s in enumerate(["1 주 서버가 10초마다 열쇠 연장", "2 연장이 끊김", "3 30초(TTL) 뒤 대기 서버가 열쇠를 가져가 승격",
                           "4 로드밸런서가 새 주 서버로 보냄"]):
        seq(f, 24 + (k % 2) * 400, y + (k // 2) * 24 - 4, k + 1)
        f.text(40 + (k % 2) * 400, y + (k // 2) * 24, s[2:], size=12, anchor="start")

    # (b) etcd 3대 = 장부를 든 관리인 3명
    y0 = y + 62
    f.text(14, y0, "(b) etcd 3대 = 열쇠 장부를 든 관리인 3명, 2명이 같다고 해야 바뀜(과반수)", size=13, anchor="start")
    hosts = [("db-1", "DB 서버"), ("db-2", "DB 서버"), ("obs-1", "관측 서버")]
    for i, (h, where) in enumerate(hosts):
        cx = 60 + i * 130
        cyl(f, cx, y0 + 22, 104, 50)
        two(f, cx + 52, y0 + 50, f"etcd {h}", where)
    f.text(250, y0 + 96, "평상시: 3명 중 3명", size=12, fill=GREY)
    # DB 한 대가 죽으면
    bx0 = 460
    for i, (h, where) in enumerate(hosts):
        cx = bx0 + i * 116
        if i == 0:
            f.rect(cx, y0 + 22, 100, 50, rx=0, sw=1.0, dashed=True)
            two(f, cx + 50, y0 + 48, f"etcd {h}", "DB 한 대 죽음")
            f.cross(cx + 92, y0 + 28, r=6)
        else:
            cyl(f, cx, y0 + 22, 100, 50)
            two(f, cx + 50, y0 + 50, f"etcd {h}", where)
    f.rect(bx0 + 110, y0 + 14, 230, 66, rx=0, sw=1.6, stroke=TEAL, fill="none")
    f.text(bx0 + 225, y0 + 96, "남은 2명 = 과반수 → 열쇠를 넘길 수 있음", size=12)
    legend_x(f, 14, y0 + 134, [("solid", "데이터 · 요청"), ("blocked", "막힌 길"), ("dashbox", "꺼진 서버"),
                               ("teal", "승격 · 과반수 남음")])
    f.h = y0 + 146
    f.save("r5b-lease")


# ===========================================================================
# s9-cluster (part_s9 항목 교체)
# ===========================================================================
def cluster():
    f = Fig(W, 520)
    zone(f, 10, 10, 800, 432, "서비스 네트워크 ti-svc")
    node(f, 26, 60, 116, 46)
    two(f, 84, 83, "주문 받기", "웹 서버 2대")
    node(f, 196, 60, 124, 46)
    two(f, 258, 83, "쓰기 길잡이", "HAProxy :5432")
    node(f, 410, 50, 160, 56)
    two(f, 490, 78, "주 서버 ti-db-1", "Patroni · PostgreSQL")
    node(f, 410, 214, 160, 56)
    two(f, 490, 242, "대기 서버 ti-db-2", "Patroni · PostgreSQL")
    # etcd 3대(묶음)
    zone(f, 640, 34, 160, 226, "열쇠 장부 etcd 3대")
    for i, name in enumerate(["db-1", "db-2", "obs-1(관측)"]):
        cyl(f, 662, 58 + i * 64, 120, 48)
        f.text(722, 92 + i * 64, f"etcd {name}", size=13)
    f.text(720, 252, "과반수 2/3", size=12, fill=GREY)
    cyl(f, 410, 330, 160, 56)
    two(f, 490, 360, "WAL 저장소", "WAL-G · S3")

    flow(f, [(142, 83), (196, 83)])
    seq(f, 169, 70, 1)
    flow(f, [(320, 78), (410, 78)])
    seq(f, 336, 64, 3)
    f.text(328, 98, "주 서버로만", size=12, anchor="start")
    # 2: /primary 점검을 두 DB로(요청 방향). 200/503은 이름표
    flow(f, [(244, 106), (244, 236), (410, 236)])
    flow(f, [(278, 106), (278, 130), (450, 130), (450, 106)])
    seq(f, 232, 160, 2)
    f.label(352, 124, "/primary 200 = 주 서버", size=12)
    f.label(330, 230, "/primary 503 = 대기", size=12)
    f.text(244, 268, "1초마다 점검", size=12, fill=GREY)
    # 4: 주 서버 Patroni → etcd 임대 연장(데이터 방향 = 연결 방향), 묶음 선
    flow(f, [(570, 64), (640, 64)])
    f.label(605, 56, "열쇠 연장", size=12)
    seq(f, 605, 80, 4)
    # 대기 서버 → etcd: 연결은 대기 서버가 건다(회색 꺾쇠), 내용은 장부에서 읽음
    conn(f, [(570, 230), (640, 230)])
    f.text(620, 250, "지켜봄", size=12, fill=GREY)
    # 5 복제 6 WAL 보관 7 빠진 WAL 받기
    flow(f, [(490, 106), (490, 214)])
    seq(f, 504, 150, 5)
    f.text(516, 164, "복제", size=12, anchor="start")
    flow(f, [(560, 106), (560, 150), (600, 150), (600, 350), (570, 350)])
    seq(f, 600, 300, 6)
    f.text(612, 318, "WAL 보관", size=12, anchor="start")
    flow(f, [(450, 330), (450, 270)])
    seq(f, 436, 300, 7)
    f.text(330, 304, "빠진 WAL 받기", size=12, anchor="start")
    # 한계(주황 테두리)
    f.rect(20, 300, 300, 124, rx=0, sw=1.6, stroke=ORANGE, fill="#ffffff")
    f.text(170, 320, "신뢰 경계(한계)", size=12)
    f.text(170, 338, "etcd 2379·2380 · Patroni REST 8008: 인증 없음 · 평문", size=11)
    f.text(170, 356, "DB 5432: SCRAM 비밀번호, 자체 서명 인증서(검증 설정 없음)", size=11)
    f.text(170, 374, "관측 서버가 과반수에 포함", size=12)
    f.text(170, 396, "방화벽: etcd는 구성원끼리, REST는 LB · 관측 · DB만", size=11, fill=GREY)
    f.text(170, 414, "(5432의 TLS 실사용은 확인 안 함)", size=11, fill=ORANGE)
    # 범례
    y = 466
    legend_x(f, 20, y, [("solid", "데이터 · 요청 방향"), ("conn", "연결을 거는 쪽"), ("blocked", "막힌 길"),
                        ("orange", "한계")])
    y += 26
    cyl(f, 20, y - 14, 22, 18)
    f.text(50, y, "저장소", size=12, anchor="start")
    seq(f, 120, y - 4, 1)
    f.text(134, y, "차례(그림 안에서 1부터)", size=12, anchor="start")
    f.text(320, y, "열쇠 = 임대(10초마다 연장, 30초 동안 없으면 대기 서버가 승격)", size=12, anchor="start", fill=GREY)
    f.h = y + 18
    f.save("s9-cluster")


# ===========================================================================
# r5b-failover-lane: 주 서버 꺼짐 스윔레인(050827)
# ===========================================================================
def failover_lane():
    rid = "050827-primary-crash"
    r = _r(rid)
    ev = r["events"]
    tf = ev["t_fault"]
    t_new = ev["t_new_primary"] - tf
    t_ok = r["recovered_offset"]
    # probe.tsv: 로드밸런서에서 본 /primary와 HAProxy 상태(0.5초마다)
    rows = [l.split("\t") for l in (REP / f"20261204-{rid}" / "probe.tsv").read_text().splitlines() if l.strip()]
    old, new = r["conditions"]["old_primary"], r["conditions"]["final_primary"]
    t_drop = next(float(p[0]) - tf for p in rows if float(p[0]) > tf and f"{old}=0" in p[3])
    t_add = next(float(p[0]) - tf for p in rows if float(p[0]) > tf and f"{new}=2" in p[3])

    f = Fig(W, 470)
    lanes = [("사용자", "주문 초당 20건"), ("로드밸런서", "HAProxy"), ("주 서버", f"{old}"), ("대기 서버", f"{new}"),
             ("열쇠 장부", "etcd 3대")]
    x0, x1, tmax = 150, 780, 40

    def sx(t):
        return x0 + t * (x1 - x0) / tmax
    ly = {}
    for i, (a, b) in enumerate(lanes):
        y = 30 + i * 62
        ly[i] = y + 31
        gline(f, 10, y + 62, 800, y + 62, sw=0.6)
        two(f, 70, y + 31, a, b)
    gline(f, 10, 30, 800, 30, sw=0.6)
    # 1: 주 서버 꺼짐(0초)
    tick(f, sx(0), ly[2])
    f.cross(sx(0) + 14, ly[2], r=6)
    seq(f, sx(0) - 14, ly[2] - 16, 1)
    f.text(sx(0) + 28, ly[2] + 5, "꺼짐(전원 강제 종료)", size=12, anchor="start")
    # 열쇠 장부: 연장이 끊기고 TTL을 기다림
    f.rect(sx(0), ly[4] - 9, sx(t_new) - sx(0), 18, rx=0, sw=1.0, fill=FILL)
    f.text((sx(0) + sx(t_new)) / 2, ly[4] + 5, "열쇠 연장 없음 · TTL 약 30초를 기다림", size=12)
    # 2: 로드밸런서가 옛 주 서버를 뺌
    tick(f, sx(t_drop), ly[1])
    seq(f, sx(t_drop) - 14, ly[1] - 16, 2)
    f.text(sx(t_drop) + 8, ly[1] + 5, f"+{v1(t_drop)} 옛 주 서버 뺌(점검 실패)", size=12, anchor="start")
    # 3: 대기 서버가 열쇠를 가져가 승격
    tick(f, sx(t_new), ly[3])
    flow(f, [(sx(t_new), ly[3] + 10), (sx(t_new), ly[4] - 10)])
    seq(f, sx(t_new) - 14, ly[3] - 16, 3)
    s3 = f"+{v1(t_new)} 열쇠 가져감 · 승격"
    f.text(sx(t_new) - 8 - tw(s3, 12), ly[3] + 5, s3, size=12, anchor="start")
    # 4: 로드밸런서가 /primary 200을 보고 새 주 서버를 넣음
    flow(f, [(sx(t_add), ly[3] - 10), (sx(t_add), ly[1] + 10)])
    s4 = f"+{v1(t_add)} /primary 200 → 새 주 서버 넣음"
    f.text(sx(t_add) - 8 - tw(s4, 12), ly[1] + 22, s4, size=12, anchor="start")
    seq(f, sx(t_add) - 22 - tw(s4, 12), ly[1] + 17, 4)
    # 5: 다시 성공
    flow(f, [(sx(t_ok), ly[1] - 10), (sx(t_ok), ly[0] + 10)])
    seq(f, sx(t_ok) + 14, ly[0] + 16, 5)
    f.text(sx(t_ok) + 26, ly[0] + 21, f"+{v1(t_ok)} 다시 성공", size=12, anchor="start")
    # 사용자 줄: 쓰기 중단 막대
    f.rect(sx(0), ly[0] - 9, sx(t_ok) - sx(0), 18, rx=0, sw=1.0, fill="#ffffff")
    f.text((sx(0) + sx(t_ok)) / 2, ly[0] + 5, f"쓰기 중단 {v1(r['write_outage_seconds'])}초 (첫 실패 → 다시 성공)", size=12)
    # 시간축
    ay = 30 + 5 * 62 + 14
    taxis(f, x0, x1, ay, tmax, 5, sx)
    # 아래: 34.3초의 구성
    by = ay + 54
    f.text(14, by + 13, "중단의 구성", size=12, anchor="start", fill=GREY)
    segs = [(0, t_new, f"TTL 대기 + 승격 {v1(t_new)}초", FILL), (t_new, t_add, "", DARK),
            (t_add, t_ok, "", "#ffffff")]
    for a, b, s, fill in segs:
        f.rect(sx(a), by, sx(b) - sx(a), 18, rx=0, sw=1.0, fill=fill)
        if s:
            f.text((sx(a) + sx(b)) / 2, by + 14, s, size=12)
    s4 = f"LB 점검 {v1(t_add - t_new)}초"
    f.text(sx(t_new) - 4 - tw(s4, 12), by + 36, s4, size=12, anchor="start")
    f.text(sx(t_add) + 4, by + 36, f"→ 첫 성공 {v1(t_ok - t_add)}초", size=12, anchor="start")
    f.text(14, by + 62, f"실행 {rid.split('-')[0]} · 비동기 · TTL 30 · 손실 {r['lost']}건. 눈금 = 시점, 검은 원 = 차례",
           size=12, anchor="start", fill=GREY)
    f.text(14, by + 80, "로드밸런서 쪽 시각은 로드밸런서에서 0.5초마다 본 값(probe.tsv)", size=12, anchor="start", fill=GREY)
    ref = _r("051148-primary-crash")
    ref_box(f, 600, by + 46, f"동기 {v1(ref['write_outage_seconds'])}초",
            f"실행 051148, 승격 +{v1(ref['events']['t_new_primary'] - ref['events']['t_fault'])}초")
    f.h = by + 92
    f.save("r5b-failover-lane")


# ===========================================================================
# r5b-partition-lane: 주 서버 고립, 비동기/동기 같은 시간축
# ===========================================================================
def _partition_counts(rid):
    d = REP / f"20261204-{rid}"
    r = _r(rid)
    tf = r["events"]["t_fault"]
    rows = _jsonl(d / "loadgen.jsonl")
    present = set((d / "present-items.txt").read_text().split())
    ok = [x for x in rows if x["ok"]]
    acked = [x for x in ok if 0 <= x["t_done"] - tf < r["first_failure_offset"]]
    lost = [x for x in ok if x["item"] not in present]
    lo = min((x["t_done"] - tf for x in lost), default=None)
    hi = max((x["t_done"] - tf for x in lost), default=None)
    return r, len(acked), len(lost), lo, hi


def partition_lane():
    f = Fig(W, 640)
    # (a) 끊긴 길
    f.text(14, 22, "(a) 끊은 길: 주 서버 ↔ 대기 서버 · etcd만 (로드밸런서 쪽은 열림)", size=13, anchor="start")
    node(f, 30, 50, 130, 44)
    two(f, 95, 72, "쓰기 길잡이", "HAProxy")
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

    # (b) 같은 시간축의 두 줄
    a, n_ack, n_lost, lo, hi = _partition_counts("052428-partition")
    s, _, _, _, _ = _partition_counts("060535-partition")
    ta_new = a["events"]["t_new_primary"] - a["events"]["t_fault"]
    ts_new = s["events"]["t_new_primary"] - s["events"]["t_fault"]
    t_demote_a = 17.6   # patroni-log-ti-db-1.txt 14:25:20.256 - 장애 14:25:02.67
    t_demote_s = 17.9   # 060535 patroni-log-ti-db-2.txt 15:06:28.488 - 장애 15:06:10.55
    x0, x1, tmax = 150, 780, 40

    def sx(t):
        return x0 + t * (x1 - x0) / tmax
    f.text(14, 182, "(b) 고립된 뒤의 시간 (장애 = 0초)", size=13, anchor="start")
    # 비동기 줄
    ya = 236
    two(f, 70, ya + 4, "비동기", "실행 052428")
    ff = a["first_failure_offset"]
    rec = a["recovered_offset"]
    f.rect(sx(0), ya - 12, sx(lo) - sx(0), 24, rx=0, sw=1.0, fill="#ffffff")
    f.text((sx(0) + sx(lo)) / 2, ya + 5, f"응답 · 대기 서버에 남음 {n_ack - n_lost}건", size=12)
    f.rect(sx(lo), ya - 12, sx(ff) - sx(lo), 24, rx=0, sw=1.8, stroke=ORANGE, fill="#ffffff")
    f.text((sx(lo) + sx(ff)) / 2, ya + 5, f"{n_lost}건", size=12)
    dim(f, sx(0), sx(ff), ya - 26, f"응답 구간 {v1(ff)}초 · 응답받은 {n_ack}건")
    f.rect(sx(ff), ya + 18, sx(rec) - sx(ff), 20, rx=0, sw=1.0, fill=FILL)
    f.text((sx(ff) + sx(rec)) / 2, ya + 33, f"쓰기 중단 {v1(a['write_outage_seconds'])}초 (첫 실패 → 다시 성공)", size=12)
    for t, l1, l2 in ((t_demote_a, "스스로 내려옴", "(etcd에 못 닿음)"), (ta_new, f"+{v1(ta_new)} 승격", ""),
                      (rec, f"+{v1(rec)} 다시 성공", "")):
        tick(f, sx(t), ya + 54, h=7)
        if "다시" in l1:
            f.text(sx(t) + 4, ya + 78, l1, size=12, anchor="start")
            continue
        f.text(sx(t), ya + 78, l1, size=12)
        if l2:
            f.text(sx(t), ya + 94, l2, size=12, fill=GREY)
    f.rect(704, ya - 12, 96, 24, rx=0, sw=1.8, stroke=ORANGE)
    f.text(752, ya + 5, f"손실 {a['lost']}건", size=12)

    # 동기 줄
    yb = 392
    two(f, 70, yb + 4, "동기", "실행 060535")
    srec = s["recovered_offset"]
    f.rect(sx(0), yb - 12, sx(srec) - sx(0), 24, rx=0, sw=1.0, fill=FILL)
    f.text((sx(0) + sx(srec)) / 2, yb + 5,
           f"0초부터 응답 없음 · 쓰기 중단 {v1(s['write_outage_seconds'])}초 (첫 실패 → 다시 성공)", size=12)
    for t, l1, l2 in ((t_demote_s, "스스로 내려옴", "(etcd에 못 닿음)"), (ts_new, f"+{v1(ts_new)} 승격", ""),
                      (srec, f"+{v1(srec)} 다시 성공", "")):
        tick(f, sx(t), yb + 28, h=7)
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
    f.text(14, ay + 86, "눈금 = 시점(Patroni 로그 · 로드밸런서 관찰). 옅은 회색 = 쓰기가 멈춘 구간. 주황 테두리 = 응답받았는데 사라진 주문",
           size=12, anchor="start", fill=GREY)
    f.h = ay + 100
    f.save("r5b-partition-lane")


# ===========================================================================
# r5b-sync-degrade: 동기 복제가 대기 서버를 잃었을 때와 자기가 고립됐을 때
# ===========================================================================
def sync_degrade():
    r_allow, r_strict, r_part = _r("051806-replica-crash"), _r("052117-replica-crash"), _r("060535-partition")
    f = Fig(W, 470)
    node(f, 14, 190, 150, 56)
    two(f, 89, 214, "동기 복제", "사본까지 적고 영수증")
    # 위: 대기 서버만 사라짐
    f.text(250, 30, "대기 서버만 사라짐", size=13)
    flow(f, [(164, 206), (200, 206), (200, 120), (220, 120)])
    diamond(f, 280, 120, 120, 60, "정책")
    # 강등 허용
    flow(f, [(340, 120), (356, 120), (356, 76), (430, 76)])
    f.label(394, 71, "강등 허용", size=12)
    f.rect(430, 50, 220, 52, rx=0, sw=1.6, stroke=TEAL)
    two(f, 540, 72, "etcd에 적고 비동기로 계속", "운영 설정")
    f.text(664, 72, f"쓰기 중단 {v1(r_allow['write_outage_seconds'])}초", size=13, anchor="start")
    f.text(664, 90, f"손실 {r_allow['lost']} · 051806", size=12, anchor="start", fill=GREY)
    # 엄격
    flow(f, [(356, 120), (356, 164), (430, 164)])
    f.label(394, 159, "엄격", size=12)
    node(f, 430, 138, 220, 52)
    two(f, 540, 160, "돌아올 때까지 멈춤", "synchronous_mode_strict")
    f.text(664, 160, f"쓰기 중단 {v1(r_strict['write_outage_seconds'])}초", size=13, anchor="start")
    f.text(664, 178, f"손실 {r_strict['lost']} · 052117", size=12, anchor="start", fill=GREY)
    # 아래: 내가 고립됨
    f.text(250, 290, "주 서버가 고립됨", size=13)
    flow(f, [(164, 230), (200, 230), (200, 330), (230, 330)])
    node(f, 230, 306, 150, 48)
    two(f, 305, 326, "etcd에 못 적음", "강등 못 함")
    flow(f, [(380, 330), (410, 330)])
    node(f, 410, 306, 130, 48)
    two(f, 475, 326, "응답 멈춤", "영수증 못 줌")
    flow(f, [(540, 330), (570, 330)])
    f.rect(570, 306, 160, 48, rx=0, sw=1.6, stroke=TEAL)
    two(f, 650, 326, "임대 끝 → 내려옴", "대기 서버 승격")
    f.text(650, 376, f"쓰기 중단 {v1(r_part['write_outage_seconds'])}초 · 손실 {r_part['lost']} · 060535", size=12)
    nm_box(f, 230, 362, "강등에 etcd 기록 필요: 로그 확인 안 함")
    f.text(14, 420, "동기 = 사본까지 적은 뒤 영수증. 비동기 = 영수증부터. 강등 = 동기 → 비동기로 내려감",
           size=12, anchor="start", fill=GREY)
    legend_x(f, 14, 452, [("solid", "다음 상태"), ("teal", "운영 설정 · 손실 0"), ("box", "쓰지 않는 정책")])
    f.h = 466
    f.save("r5b-sync-degrade")


# ===========================================================================
# s9-failover (교체)
# ===========================================================================
RUNS = [
    ("050827-primary-crash", "주 서버 꺼짐", "비동기 · TTL 30"),
    ("051148-primary-crash", "주 서버 꺼짐", "동기 · TTL 30"),
    ("051458-primary-crash", "주 서버 꺼짐", "비동기 · TTL 10"),
    ("051806-replica-crash", "대기 서버 꺼짐", "동기(강등 허용)"),
    ("052117-replica-crash", "대기 서버 꺼짐", "동기(엄격)"),
    ("052428-partition", "주 서버 고립", "비동기"),
    ("060535-partition", "주 서버 고립", "동기(정책 적용 뒤)"),
    ("052731-patroni-freeze", "Patroni 멈춤", "비동기"),
    ("054557-flaky", "패킷 손실 40%", "TTL 10"),
    ("054854-flaky", "패킷 손실 40%", "TTL 30"),
]


def failover():
    rows = []
    for rid, what, cond in RUNS:
        r = _r(rid)
        ev = r["events"]
        t_new = None if ev.get("t_new_primary") is None else ev["t_new_primary"] - ev["t_fault"]
        rows.append((rid, what, cond, r["write_outage_seconds"], r["lost"], r["first_failure_offset"],
                     r["recovered_offset"], t_new, r["conditions"]["old_primary"] != r["conditions"]["final_primary"]))
    f = Fig(W, 60 + len(rows) * 34 + 150)
    x0, x1, vmax = 260, 700, 90

    def sx(v):
        return x0 + v * (x1 - x0) / vmax
    y = 40
    for rid, what, cond, out, lost, ff, rec, t_new, switched in rows:
        f.text(14, y + 17, what, size=13, anchor="start")
        f.text(124, y + 17, cond, size=12, anchor="start", fill=GREY)
        if switched and t_new is not None:
            # 첫 실패 → 승격 | 승격 → 다시 성공
            a = max(0.0, t_new - max(ff, 0.0))
            f.rect(sx(0), y + 4, sx(a) - sx(0), 18, rx=0, sw=1.0, fill=FILL)
            f.rect(sx(a), y + 4, sx(out) - sx(a), 18, rx=0, sw=1.0, fill=DARK)
        else:
            f.rect(sx(0), y + 4, sx(out) - sx(0), 18, rx=0, sw=1.0, fill="#ffffff")
        if lost:
            f.rect(sx(0) - 3, y + 1, sx(out) - sx(0) + 6, 24, rx=0, sw=1.8, stroke=ORANGE, fill="none")
        lab = f"{v1(out)}초" + (f" · 손실 {lost}건" if lost else "")
        f.rect(sx(out) + 5, y + 4, tw(lab, 12) + 6, 18, rx=0, sw=0, stroke="none", fill="#ffffff")
        f.text(sx(out) + 8, y + 18, lab, size=12, anchor="start")
        if what == "Patroni 멈춤":
            f.text(sx(out) + 8 + tw(lab, 12) + 10, y + 18, "split-brain(쓰기 가능 DB 두 대)", size=12, anchor="start")
        if rid == "054854-flaky":
            f.text(sx(out) + 8 + tw(lab, 12) + 10, y + 18, "전환 없음", size=12, anchor="start", fill=GREY)
        y += 34
    f.line(x0, 34, x0, y, sw=1.0)
    f.line(x0, y, x1, y, sw=1.0)
    gline(f, sx(30), 34, sx(30), y, sw=0.8)
    f.text(sx(30), 28, "TTL 30초", size=12, fill=GREY)
    for v in range(0, vmax + 1, 15):
        f.line(sx(v), y, sx(v), y + 4, sw=1.0)
        f.text(sx(v), y + 18, str(v), size=12)
    f.text(x1 + 14, y + 18, "초", size=12, anchor="start", fill=GREY)
    f.text(x0 + (x1 - x0) / 2, y + 40, "쓰기 중단 = 첫 실패 → 다시 성공 (초당 20건 부하, 조건마다 1회)", size=12)
    legend_x(f, 14, y + 68, [("shade", "첫 실패 → 승격")])
    f.rect(150, y + 57, 22, 13, rx=0, sw=1.0, fill=DARK)
    f.text(178, y + 68, "승격 → 다시 성공", size=12, anchor="start")
    legend_x(f, 300, y + 68, [("box", "주 서버 그대로"), ("orange", "응답받은 주문 손실")])
    ref_box(f, 14, y + 86, "DB 한 대 때 디스크 손실 RTO 11.5~13.6초", "복구 시나리오 a(5.5절), 다른 실행")
    f.h = y + 136
    f.save("s9-failover")


# ===========================================================================
# s9-write-cost (교체)
# ===========================================================================
def write_cost():
    rows = _jsonl(REP / "20261204-042934-write-cost" / "results.jsonl")
    by = {(r["mode"], r["delay_ms"]): r for r in rows}
    delays = sorted({r["delay_ms"] for r in rows})
    modes = ["async", "sync", "remote_apply"]
    f = Fig(W, 440)
    panels = [("p50_ms", 50, 10, "ms", "(a) 커밋 지연 p50", "p50 = 절반이 이보다 빠름", 60, 360),
              ("tps", 2000, 500, "tps", "(b) 처리량", "tps = 초당 처리 건수", 470, 770)]
    for keyname, vmax, step, unit, title, tag, x0, x1 in panels:
        y0, y1 = 300, 50
        f.line(x0, y0, x0, y1, sw=1.0)
        v = 0
        while v <= vmax:
            yy = y0 - v * (y0 - y1) / vmax
            f.line(x0 - 4, yy, x0, yy, sw=1.0)
            f.text(x0 - 8 - tw(str(v), 12), yy + 4, str(v), size=12, anchor="start")
            v += step
        f.text(x0, y1 - 12, unit, size=12, fill=GREY)
        f.line(x0, y0, x1, y0, sw=1.0)
        gw = (x1 - x0) / len(delays)
        bw = 22
        for gi, d in enumerate(delays):
            cx = x0 + gw * (gi + 0.5)
            rtt = by[("async", d)]["rtt_ms"]
            f.text(cx, y0 + 18, f"왕복 {rtt:.1f}ms" if rtt < 1 else f"왕복 {rtt:.0f}ms", size=12)
            if gi == 0:
                f.text(cx, y0 + 34, "이 프로젝트(같은 호스트)", size=11, fill=GREY)
            for mi, m in enumerate(modes):
                val = by[(m, d)][keyname]
                h = min(val, vmax) * (y0 - y1) / vmax
                x = cx + (mi - 1.5) * bw
                if m == "sync":
                    hatch(f, x, y0 - h, bw, h)
                else:
                    f.rect(x, y0 - h, bw, h, rx=0, sw=1.0, fill=INK if m == "remote_apply" else "#ffffff")
                s = f"{val:.0f}" if val >= 10 else f"{val:.1f}"
                f.text(x + bw / 2, y0 - h - 5, s, size=11)
        f.text((x0 + x1) / 2, y0 + 58, title, size=13)
        f.text((x0 + x1) / 2, y0 + 76, tag, size=12, fill=GREY)
    ly = 410
    f.rect(60, ly - 11, 22, 13, rx=0, sw=1.0)
    f.text(88, ly, "비동기", size=12, anchor="start")
    hatch(f, 160, ly - 11, 22, 13, step=5)
    f.text(188, ly, "동기(on): 대기 서버 디스크까지", size=12, anchor="start")
    f.rect(400, ly - 11, 22, 13, rx=0, sw=1.0, fill=INK)
    f.text(428, ly, "동기(remote_apply): 대기 서버 재생까지", size=12, anchor="start")
    f.text(60, ly + 22, "지연은 두 DB VM의 송신에 각각 넣음: 왕복 = 지연 × 2 (chaos/write-cost.sh)", size=12,
           anchor="start", fill=GREY)
    f.h = ly + 30
    f.save("s9-write-cost")


# ===========================================================================
# s9-policy (교체): 실험 이름을 낱말로, "맞바꿈"을 풀어 씀
# ===========================================================================
def policy():
    wc = {(r["mode"], r["delay_ms"]): r for r in _jsonl(REP / "20261204-042934-write-cost" / "results.jsonl")}
    s40 = wc[("sync", 20)]
    s0 = wc[("sync", 0)]
    a = {k: _r(k) for k in ("052428-partition", "060535-partition", "052117-replica-crash", "050827-primary-crash",
                            "051458-primary-crash", "054557-flaky", "054854-flaky")}
    f = Fig(W, 340)
    cols = [(14, 262, "측정", INK), (296, 240, "판단", INK), (556, 250, "정한 것(운영 적용)", TEAL)]
    for x, w, t, _ in cols:
        f.text(x + w / 2, 26, t, size=13)
    items = [
        ([f"쓰기 비용: 왕복 40ms면", f"동기 커밋 {s40['p50_ms']:.0f}ms · {s40['tps']:.0f}tps"],
         ["같은 호스트 안이면", f"동기 비용 작음({s0['p50_ms']:.1f}ms)"], ["동기 복제 +", "강등 허용"]),
        ([f"주 서버 고립: 비동기 손실 {a['052428-partition']['lost']}건",
          f"동기 적용 뒤 {a['060535-partition']['lost']}건"],
         ["비동기는 '접수됨'이라고", "답한 주문을 잃을 수 있음"],
         ["동기 적용, 대가: 고립 때", f"중단 {v1(a['052428-partition']['write_outage_seconds'])} → "
                                    f"{v1(a['060535-partition']['write_outage_seconds'])}초"]),
        (["대기 서버 꺼짐 · 엄격", f"{v1(a['052117-replica-crash']['write_outage_seconds'])}초 정지"],
         ["대기 서버가 한 대면", "그 서버가 죽을 때 쓰기도 멈춤"], ["엄격 모드는 쓰지 않음", "(대기 서버 2대부터)"]),
        ([f"주 서버 꺼짐: TTL 10은 {v1(a['051458-primary-crash']['write_outage_seconds'])}초",
          f"(TTL 30은 {v1(a['050827-primary-crash']['write_outage_seconds'])}초)"],
         ["TTL 10은 10초 빠르지만", "흔들리는 망에서 불필요한 전환"],
         ["TTL 30 유지,", "느린 감지는 알림이 맡음"]),
        ([f"패킷 손실 40%: TTL 10만 전환", f"중단 {v1(a['054557-flaky']['write_outage_seconds'])} · "
                                         f"{v1(a['054854-flaky']['write_outage_seconds'])}초(줄지 않음)"],
         None, None),
    ]
    y = 42
    for i, (m, j, c) in enumerate(items):
        if j is None:
            # 넷째 줄의 판단에 함께 묶이는 근거
            x, w = cols[0][0], cols[0][1]
            f.rect(x, y, w, 46, rx=0, sw=1.0)
            f.text(x + w / 2, y + 19, m[0], size=13)
            f.text(x + w / 2, y + 37, m[1], size=12, fill=GREY)
            f._path([(x + w, y + 23), (cols[1][0] - 12, y + 23), (cols[1][0] - 12, y - 32), (cols[1][0], y - 32)],
                    False, 1.0, INK, arrow=True)
            y += 58
            continue
        for (x, w, _, col), lines in zip(cols, (m, j, c)):
            f.rect(x, y, w, 46, rx=0, sw=1.6 if col != INK else 1.0, stroke=col, fill="#ffffff")
            f.text(x + w / 2, y + 19, lines[0], size=13)
            f.text(x + w / 2, y + 37, lines[1], size=12, fill=GREY)
        f._path([(cols[0][0] + cols[0][1], y + 23), (cols[1][0], y + 23)], False, 1.0, INK, arrow=True)
        f._path([(cols[1][0] + cols[1][1], y + 23), (cols[2][0], y + 23)], False, 1.0, INK, arrow=True)
        y += 58
    f.h = y + 6
    f.save("s9-policy")


# ===========================================================================
# s9-rewind-gap (교체)
# ===========================================================================
def rewind_gap():
    f = Fig(W, 430)
    yA, yB = 120, 200
    f.line(60, yA, 600, yA, sw=1.6)
    f.text(612, yA + 5, "TL 24 · 옛 주 서버 db-1", size=12, anchor="start")
    f._path([(450, yA), (470, yB), (700, yB)], False, 1.6, INK, arrow=True)
    f.text(560, yB + 22, "TL 25 · 새 주 서버 db-2", size=12, anchor="start")
    tick(f, 200, yA)
    tick(f, 450, yA)
    tick(f, 600, yA)
    f.text(200, yA + 28, "8/BC 공통 체크포인트", size=12)
    f.text(444 - tw("8/D7 갈라진 곳", 12), yA + 28, "8/D7 갈라진 곳", size=12, anchor="start")
    f.text(600, yA + 28, "db-1 꺼짐", size=12)
    # 1 되감기(선 위, 검은 실선)
    f._path([(600, yA - 12), (600, yA - 40), (200, yA - 40), (200, yA - 13)], False, 1.0, INK, arrow=True)
    seq(f, 410, yA - 40, 1)
    f.text(424, yA - 48, "pg_rewind로 되감은 뒤 8/BC부터 다시 재생", size=12, anchor="start")
    f.text(60, 24, "pg_rewind = 두 갈래가 갈라지기 전의 마지막 공통 체크포인트까지 되감는 도구", size=12, anchor="start")
    f.text(60, 42, "8/BC = WAL 안의 위치(책의 쪽 번호처럼 앞으로만 커짐)", size=12, anchor="start", fill=GREY)
    # 2: 8/BC부터의 WAL을 어디서 받나
    yb = 290
    f.rect(60, yb, 220, 52, rx=0, sw=1.6, stroke=ORANGE, fill="#ffffff")
    two(f, 170, yb + 26, "새 주 서버의 pg_wal", "8/BC 이미 지워짐")
    f.rect(360, yb, 220, 52, rx=0, sw=1.6, stroke=TEAL, fill="#ffffff")
    two(f, 470, yb + 26, "WAL-G 저장소", "8/BC 있음(db-1이 올림)")
    blocked(f, [(190, yA + 40), (170, yb)])
    f.text(110, 250, "요청 → 없음", size=12)
    flow(f, [(470, yb), (230, yA + 40)])
    f.label(380, 236, "받음", size=12)
    seq(f, 330, 210, 2)
    f.text(600, yb + 20, "고친 것: 대기 서버에도", size=12, anchor="start")
    f.text(600, yb + 38, "저장소를 읽는 길(restore_command)", size=12, anchor="start")
    f.text(600, yb + 56, "→ 22~32초 만에 스스로 되붙음", size=12, anchor="start")
    f.text(60, yb + 84, f"{TL_TAG}: 9단계 첫 실험 전 16 → 이 장애 뒤 25 (실행 043524)", size=12, anchor="start",
           fill=GREY)
    legend_x(f, 60, yb + 116, [("orange", "문제"), ("teal", "해결"), ("solid", "데이터 방향"), ("blocked", "막힌 길")])
    f.h = yb + 128
    f.save("s9-rewind-gap")


# ===========================================================================
# 3~6장 그림 고치기
# ===========================================================================
def _renamed(fn, stem, mutate=None, repl=None):
    orig_save, orig_text = Fig.save, Fig.text
    repl = repl or {}

    def text(self, x, y, s, *a, **k):
        new = repl.get(s, s)
        return orig_text(self, x, y, new, *a, **k)

    def save(self, name):
        if mutate:
            mutate(self)
        orig_save(self, stem)
    Fig.save, Fig.text = save, text
    try:
        fn()
    finally:
        Fig.save, Fig.text = orig_save, orig_text


def scope_recovery():
    """r4b-scope-recovery의 ⑤(DB VM 전체): 대기 서버 자동 승격(5.13절), 확인은 채운 사각형."""
    from paper_parts import part_r4b
    cy = 36 + 4 * 50 + 20

    def m(f):
        keep = []
        for n in f.nodes:
            x, y = n.get("x", -99), n.get("y", -99)
            # ⑤ 줄의 반만 칠한 원(확인 칸)과 범례의 반만 칠한 원
            if n.get("type") in ("vector", "rectangle") and 748 <= x <= 758 and cy - 12 <= y <= cy - 2:
                continue
            if n.get("type") in ("vector", "rectangle") and 140 <= x <= 150 and 530 <= y <= 545:
                continue
            if n.get("type") == "text" and n.get("text") == "알림만 확인":
                continue
            keep.append(n)
        f.nodes = keep
        f.rect(754, cy - 6, 12, 12, rx=0, sw=1.0, fill=INK)
    repl = {"VM 재생성": "대기 서버 자동 승격", "그 뒤 ②와 같음": "34~36초(5.13절)", "f": "f · 5.13절"}
    _renamed(part_r4b.FIGS["r4b-scope-recovery"], "r5b-scope-recovery", m, repl)


CIRCLED = "①②③④⑤⑥⑦⑧⑨"


def _blackened(fn, stem):
    """그림 안의 차례 ①~⑨(흰 원 글자)를 검은 원 숫자로 바꿔 그린다."""
    orig_save, orig_text, orig_label = Fig.save, Fig.text, Fig.label

    def split(s):
        if s and s[0] in CIRCLED:
            return CIRCLED.index(s[0]) + 1, s[1:].lstrip()
        return None, s

    def text(self, x, y, s, size=12, anchor="middle", *a, **k):
        n, rest = split(s)
        if n is None:
            return orig_text(self, x, y, s, size, anchor, *a, **k)
        r = 8
        if anchor == "middle":
            wr = gf.text_width(rest, size) if rest else 0
            total = 2 * r + (6 + wr if rest else 0)
            cx = x - total / 2 + r
            seq(self, cx, y - size * 0.35, n, r=r)
            if rest:
                orig_text(self, cx + r + 6, y, rest, size, "start", *a, **k)
        else:
            seq(self, x + r, y - size * 0.35, n, r=r)
            if rest:
                orig_text(self, x + 2 * r + 6, y, rest, size, anchor, *a, **k)

    def label(self, x, y, s, size=11, fit=None):
        n, rest = split(s)
        if n is None:
            return orig_label(self, x, y, s, size, fit)
        w = gf.text_width(rest, size) + 8 + 22
        self.nodes.append({"type": "rectangle", "x": x - w / 2, "y": y - size - 2, "width": w, "height": size + 7,
                           "props": {"fill": "#ffffff", "stroke": "none"}})
        text(self, x, y, s, size)

    def save(self, name):
        orig_save(self, stem)
    Fig.save, Fig.text, Fig.label = save, text, label
    try:
        fn()
    finally:
        Fig.save, Fig.text, Fig.label = orig_save, orig_text, orig_label


def restore_pipeline():
    from paper_parts import part_c
    _blackened(part_c.restore_pipeline, "restore-pipeline")


def restore_isolation():
    from paper_parts import part_y
    _blackened(part_y.restore_isolation, "r5b-restore-isolation")


def backup_events():
    """pr-backup-events를 12/4 백업 정책으로(ansible/group_vars/all/main.yml walg_full_schedule ·
    walg_delta_schedule · walg_retain_full 2). DB 백업은 두 DB 서버의 타이머 중 주 서버인 쪽만 받는다
    (ti-pg-backup.sh.j2). Restic은 site.yml의 hosts: all = VM 7대."""
    from paper_parts import part_y
    repl = {"매일 02:00": "일요일 02:00", "08 · 14 · 20시": "월~토 02:00", "ti-db-1": "DB 2대(주 서버만 받음)",
            "VM 6대": "VM 7대", "ti-pg-backup@full": "ti-pg-backup@full(전체 2개)",
            "ti-pg-backup@delta": "ti-pg-backup@delta(변경분)"}
    _renamed(part_y.FIGS["pr-backup-events"], "r5b-backup-events", repl=repl)


def limits_next():
    """dc-limits-next에 9단계(복제)의 한계를 더하고, 한 대뿐인 서버를 3대로(DB가 2대가 됨)."""
    from paper_parts.style import legend
    groups = [
        ("구조", [("호스트 1대", None), ("한 대뿐인 서버 3대(LB · 백업 · 관측)", 1), ("백업 사본 1곳", None)]),
        ("관측 · 알림", [("알림 외부 전송 없음", None), ("관측 서버 자기 감시 없음", 3),
                       ("새 규칙 3개 미발화", 0), ("구성 중 TargetDown 오경보", None)]),
        ("복제(5.13절)", [("워치독 없음", None), ("etcd · REST 인증 없음 · 평문", None),
                        ("정책 변경 뒤 다시 한 것은 고립뿐", None), ("Patroni 구성 빈 상태 재현 안 함", None)]),
        ("측정", [("규모 · 횟수가 작음(대부분 1회)", 2), ("추정으로 남은 원인 2건", None)]),
    ]
    nexts = ["새 규칙 3개 울려 보기", "패치 · 재부팅 계획", "알림 훈련 반복", "관측 서버 감시"]
    rh, gh = 38, 28
    rows = sum(len(g[1]) for g in groups)
    h = 40 + rows * rh + len(groups) * (gh + 10) + 34
    f = Fig(W, h)
    f.text(190, 22, "남은 한계", size=13)
    f.text(660, 22, "다음 단계", size=13)
    lx, lw = 60, 260
    ends = {}
    y = 34
    for name, items in groups:
        zh = gh + len(items) * rh
        zone(f, 10, y, 350, zh, name)
        yy = y + gh
        for label_, k in items:
            node(f, lx, yy, lw, 28, label_, dashed=(k is None))
            if k is not None:
                ends[k] = (lx + lw, yy + 14)
            yy += rh
        y += zh + 10
    nx, nw = 560, 200
    for k, s in enumerate(nexts):
        ny = ends[k][1] - 14
        node(f, nx, ny, nw, 28, s, shade=True)
        sx, sy = ends[k]
        flow(f, [(sx, sy), (nx, sy)])
    legend(f, 20, h - 12, [("shade", "다음 단계")])
    f.rect(140, h - 22, 22, 12, rx=0, sw=1.0, dashed=True)
    f.text(170, h - 12, "한계로 남겨 둠", size=12, anchor="start")
    f.save("dc-limits-next")


FIGS = {
    "r5b-lease": lease,
    "r5b-failover-lane": failover_lane,
    "r5b-partition-lane": partition_lane,
    "r5b-sync-degrade": sync_degrade,
    "r5b-scope-recovery": scope_recovery,
    "restore-pipeline": restore_pipeline,
    "r5b-restore-isolation": restore_isolation,
    "r5b-backup-events": backup_events,
    "dc-limits-next": limits_next,
}

# s9-*는 part_s9가 이 파일보다 뒤에 읽혀 같은 이름으로 덮을 수 없다. 단계 문서 09와 이름을 같이 쓰므로
# part_s9.FIGS의 항목을 바꿔 넣는다(gen_paper_figures.py는 같은 모듈 객체의 FIGS를 읽는다).
from paper_parts import part_s9  # noqa: E402

part_s9.FIGS.update({
    "s9-cluster": cluster,
    "s9-write-cost": write_cost,
    "s9-failover": failover,
    "s9-policy": policy,
    "s9-rewind-gap": rewind_gap,
})
