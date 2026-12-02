"""논문용 그림: 3단계(복구 검증 파이프라인, 격리, 장애 주입 시간 순서, RPO 비교, 원인 추적)."""
import math
import sys

import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, cyl, actor, doc, diamond, zone, flow, blocked, legend, sub

W = 820


def note(f, x, y, s, anchor="middle", fill=INK, size=12):
    f.text(x, y, s, size=size, anchor=anchor, fill=fill)


def span(f, x1, x2, y, dashed=False):
    """구간 표시(치수선). 양 끝에 짧은 세로 눈금."""
    f.line(x1, y, x2, y, dashed=dashed, sw=1.0)
    f.line(x1, y - 5, x1, y + 5, sw=1.0)
    f.line(x2, y - 5, x2, y + 5, sw=1.0)


def haxis(f, x0, x1, y, ticks, title, sx):
    """가로축. ticks: [(값, 눈금 글)], sx: 값을 x좌표로 바꾸는 함수."""
    f.line(x0, y, x1, y, sw=1.0)
    for v, s in ticks:
        f.line(sx(v), y, sx(v), y + 5, sw=1.0)
        note(f, sx(v), y + 20, s)
    f.text((x0 + x1) / 2, y + 40, title, size=13)


def keys(f, x, y, items):
    """표식 범례. items: [("dot"|"fill"|"cross"|"dashed"|"shade"|"box", 글)]."""
    for kind, text in items:
        if kind == "dot":
            f.dot(x + 8, y - 4, r=4, sw=1.0)
        elif kind == "fill":
            f.dot(x + 8, y - 4, r=4, sw=1.0, fill=INK)
        elif kind == "cross":
            f.cross(x + 8, y - 4, r=4)
        elif kind == "dashed":
            f.line(x, y - 4, x + 18, y - 4, dashed=True, sw=1.0)
        else:
            f.rect(x, y - 10, 18, 12, rx=0, sw=1.0, fill=FILL if kind == "shade" else "#ffffff")
        note(f, x + 26, y, text, anchor="start")
        x += 26 + gf.text_width(text, 12) + 20


def clock_s(s):
    h, m, sec = s.split(":")
    return int(h) * 3600 + int(m) * 60 + float(sec)


def restore_pipeline():
    runs = gf.restore_verify_runs()
    normal = [r for r in runs if not r.get("injected_fault") and not gf.failed_checks(r)]
    if not normal:
        sys.exit("restore-pipeline: 통과한 복구 검증 결과 파일이 없다")
    if len(normal[-1]["checks"]) != 6:
        sys.exit("restore-pipeline: 검증 항목이 6개가 아니다. 그림의 항목 상자를 고쳐야 한다")

    f = Fig(W, 404)
    # 수영 레인: 위에서부터 호스트, 운영 DB, 백업 저장소, 격리 VM. 시간은 왼쪽에서 오른쪽으로 흐른다.
    zone(f, 10, 10, 800, 84, "호스트")
    zone(f, 10, 102, 800, 84, "운영 DB ti-db-1")
    zone(f, 10, 194, 800, 78, "ti-backup-1")
    zone(f, 10, 280, 800, 114, "격리 VM ti-restore-1")

    node(f, 30, 40, 120, 44, "① 격리 VM 생성")
    node(f, 30, 132, 120, 44, "② 표식 삽입", "기준값 기록")
    node(f, 180, 132, 120, 44, "③ WAL 전환", "보관 대기")
    cyl(f, 180, 218, 120, 44, "백업 저장소")
    node(f, 180, 316, 120, 44, "④ 백업 내려받기")
    node(f, 330, 316, 90, 44, "⑤ WAL 재생")
    zone(f, 450, 288, 350, 98, "⑥ 검증")
    checks = ["표식 복원", "건수 일치", "내용 일치", "행 무결성", "물리 구조", "운영 백업 보호"]
    for i, name in enumerate(checks):
        node(f, 460 + (i % 3) * 113, 312 + (i // 3) * 36, 104, 28, name)
    diamond(f, 520, 62, 100, 52, "⑦ 판정")
    doc(f, 598, 40, 74, 44, "리포트")
    node(f, 700, 40, 100, 44, "⑧ VM 삭제")

    flow(f, [(130, 84), (130, 132)])
    flow(f, [(150, 154), (180, 154)])
    flow(f, [(240, 176), (240, 218)], "WAL", at=(264, 211))
    flow(f, [(240, 262), (240, 316)], "백업 · WAL", at=(284, 308))
    flow(f, [(300, 338), (330, 338)])
    flow(f, [(420, 338), (450, 338)])
    flow(f, [(520, 288), (520, 88)], "결과 JSON", at=(520, 238))
    flow(f, [(570, 62), (598, 62)])
    flow(f, [(672, 62), (700, 62)])
    f.save("restore-pipeline")


def restore_isolation():
    f = Fig(W, 270)
    # 복구 검증 네트워크와 격리 VM
    zone(f, 10, 10, 280, 170, "복구 검증 네트워크 ti-restore 192.168.81.0/24")
    zone(f, 24, 40, 252, 126, "ti-restore-1")
    node(f, 36, 84, 82, 44, "WAL-G", "restore 계정")
    node(f, 146, 84, 120, 44, "터널 입구", "127.0.0.1:18080")
    flow(f, [(118, 106), (146, 106)])

    # 호스트
    zone(f, 330, 10, 150, 170, "호스트")
    node(f, 350, 84, 110, 44, "Ansible", "ssh -R")

    # 서비스 네트워크
    zone(f, 520, 10, 280, 224, "서비스 네트워크 ti-svc 192.168.80.0/24")
    node(f, 536, 84, 110, 44, "ti-backup-1", "S3 :8080")
    cyl(f, 704, 82, 86, 46, "pg-backups")
    node(f, 704, 176, 86, 44, "ti-db-1", "운영 DB")
    flow(f, [(646, 96), (704, 96)])
    note(f, 675, 89, "읽기")
    blocked(f, [(646, 116), (692, 116)])
    note(f, 672, 135, "쓰기 · 삭제")

    # 허용된 길
    flow(f, [(405, 84), (405, 62), (276, 62)], "①", at=(310, 66))
    flow(f, [(266, 106), (350, 106)], "②", at=(310, 110))
    flow(f, [(460, 106), (536, 106)], "③", at=(500, 110))

    # 막힌 길
    actor(f, 40, 200, 80, 36, "인터넷")
    blocked(f, [(80, 166), (80, 190)])
    blocked(f, [(204, 166), (204, 198), (692, 198)])

    legend(f, 10, 260, [("solid", "허용"), ("blocked", "차단")])
    f.save("restore-isolation")


def chaos_timeline():
    # 보관 주기 10초 실행 가운데 측정 RPO가 중앙값인 실행을 예로 든다(원본 그림과 같은 실행).
    sample = sorted(gf.plain_disk_loss("10s"), key=lambda r: r["measured_rpo_seconds"])
    if not sample:
        sys.exit("chaos-timeline: 조건 없는 10초 주기 disk-loss 실행이 없다")
    run = sample[len(sample) // 2]
    clock, rpo, rto = run["clock"], run["measured_rpo_seconds"], run["measured_rto_seconds"]
    t0 = clock_s(clock["fault"])
    t_load, t_lost = -float(run["warmup_seconds"]), -rpo
    t_rec = clock_s(clock["recover_start"]) - t0
    t_ok = clock_s(clock["first_ok_after_recovery"]) - t0
    t_end = clock_s(clock["recover_playbook_end"]) - t0

    f = Fig(W, 232)
    lo, hi = math.floor(t_load / 10) * 10, math.ceil((t_end + 1) / 10) * 10
    x0, x1, ay = 50, 770, 170
    far, near = 24, 62

    def sx(t):
        return x0 + (t - lo) * (x1 - x0) / (hi - lo)

    haxis(f, x0 - 10, x1 + 10, ay, [(t, str(t)) for t in range(lo, hi + 1, 10)], "장애 주입 기준 시간 (초)", sx)

    def event(t, y, *lines):
        for i, s in enumerate(lines):
            f.text(sx(t), y + i * 18, s, size=13)
        f.line(sx(t), y + (len(lines) - 1) * 18 + 7, sx(t), ay - 4, sw=1.0)
        f.dot(sx(t), ay, r=4, sw=1.0, fill=INK)

    event(t_load, near, "① 부하 시작")
    event(t_lost, near, "② 첫 손실 주문")
    # 장애 주입과 복구 시작은 1초 안쪽이라 축에서 한 점이 된다
    event((0 + t_rec) / 2, far, "③ 장애 주입", "④ 복구 시작")
    event(t_ok, near, "⑤ 서비스 회복")
    event(t_end, far, "⑥ 복구 종료")

    span(f, sx(t_lost), sx(0), 96)
    s = f"측정 RPO {rpo}초"
    f.label(sx(t_lost) - 12 - gf.text_width(s, 13) / 2, 100, s, size=13)
    span(f, sx(0), sx(t_ok), 132)
    f.label((sx(0) + sx(t_ok)) / 2, 124, f"측정 RTO {rto}초", size=13)
    f.save("chaos-timeline")


def rpo_comparison():
    rows = [("1min", 62), ("10s", 122)]
    data = {period: sorted(r["measured_rpo_seconds"] for r in gf.plain_disk_loss(period)) for period, _ in rows}
    if not all(data.values()):
        sys.exit("rpo-comparison: 조건 없는 disk-loss 실행을 찾지 못했다")

    f = Fig(400, 226)
    axis_max = max(60, math.ceil(max(v[-1] for v in data.values()) / 10) * 10)
    x0, x1, ay, r = 76, 376, 146, 4

    def sx(sec):
        return x0 + sec * (x1 - x0) / axis_max

    note(f, 38, 20, "보관 주기")
    for period, y in rows:
        values, limit = data[period], gf.PERIOD_SECONDS[period]
        note(f, 38, y - 2, f"{limit}초", size=13)
        note(f, 38, y + 15, f"{len(values)}회", fill=GREY)
        f.line(x0, y, x1 + 10, y, sw=1.0, stroke=FILL)
        # 설정한 주기(측정값이 아니라 설정값)
        f.line(sx(limit), y - 30, sx(limit), y + 12, dashed=True, sw=1.0)
        # 실행별 점. 겹치는 점은 위로 쌓는다(가로 위치는 측정값 그대로)
        placed = []
        for v in values:
            level = 0
            while any(lv == level and abs(sx(v) - px) < 2 * r + 1 for px, lv in placed):
                level += 1
            placed.append((sx(v), level))
            f.dot(sx(v), y - level * (2 * r + 1), r=r, sw=1.0)
    haxis(f, x0, x1 + 10, ay, [(s, str(s)) for s in range(0, axis_max + 1, 10)], "측정 RPO (초)", sx)
    keys(f, 76, 216, [("dot", "실행별 측정값"), ("dashed", "설정한 주기")])
    f.save("rpo-comparison")


def archive_timeout_trace():
    before, after = gf.chaos_run("20261201-101539"), gf.chaos_run("20261201-102329")
    fixed = sorted(r["measured_rpo_seconds"] for r in gf.plain_disk_loss("10s"))
    if not fixed:
        sys.exit("archive-timeout-trace: 수정 후 10초 주기 실행이 없다")

    f = Fig(W, 256)

    # (a) 주기를 줄인 직후의 손실: 응답받은 주문(흰 막대)과 그 가운데 잃은 주문(회색)
    ax0, ax1, ay = 62, 252, 150
    top = math.ceil(max(r["acked_before_boundary"] for r in (before, after)) / 100) * 100

    def bx(n):
        return ax0 + n * (ax1 - ax0) / top

    note(f, 32, 62, "보관 주기")
    for r, y in ((before, 78), (after, 112)):
        note(f, 32, y + 16, f"{gf.PERIOD_SECONDS[r['archive_timeout']]}초", size=13)
        f.rect(ax0, y, bx(r["acked_before_boundary"]) - ax0, 22, rx=0, sw=1.0)
        f.rect(ax0, y, bx(r["lost_acked_orders"]) - ax0, 22, rx=0, sw=1.0, fill=FILL)
    f.line(ax0, 70, ax0, ay, sw=1.0)
    haxis(f, ax0, ax1 + 8, ay, [(n, str(n)) for n in range(0, top + 1, 100)], "주문 (건)", bx)
    sub(f, (ax0 + ax1) / 2 - 10, 222, "a", "주기 변경 직후의 손실")

    # (b) 사건 추적. 시각은 트러블슈팅 005의 작업 기록(KST)에 있는 것이다. 결과 파일에는 없다.
    start, end = "19:23:00", "19:34:00"
    restarts, fault = ["19:23:17", "19:26:20"], "19:24:44"
    first_auto = "19:31:21"
    archived = ["19:32:52", "19:33:02", "19:33:12", "19:33:22", "19:33:32"]
    checkpoint_timeout = 300  # PostgreSQL 기본값(설정 파일에서 바꾸지 않았다)
    tx0, tx1 = 310, 800

    def sx(t):
        t = clock_s(t) if isinstance(t, str) else t
        return tx0 + (t - clock_s(start)) * (tx1 - tx0) / (clock_s(end) - clock_s(start))

    def dur(a, b):
        d = round(clock_s(b) - clock_s(a))
        return f"{d // 60}분 {d % 60}초" if d >= 120 else f"{d}초"

    minutes = range(int(clock_s(start)), int(clock_s(end)) + 1, 60)
    haxis(f, tx0, tx1 + 8, ay, [(m, f"{m // 3600}:{m % 3600 // 60:02d}") for m in minutes], "시각 (KST)", sx)

    for t in restarts:
        f.dot(sx(t), ay, r=4, sw=1.0, fill=INK)
        f.text(sx(t), ay - 14, "재시작", size=13)
    f.cross(sx(fault), ay, r=4)
    f.text(sx(fault), ay - 14, "장애", size=13)
    for t in [first_auto] + archived:
        f.dot(sx(t), ay, r=3, sw=1.0)
    f.text(sx(first_auto), ay - 14, "첫 자동 전환", size=13)
    gap = round(clock_s(archived[1]) - clock_s(archived[0]))
    f.text(sx(archived[2]), ay - 14, f"{gap}초 간격", size=13)

    # WAL이 넘어가지 않은 구간
    for a, b in ((restarts[0], fault), (restarts[1], first_auto)):
        span(f, sx(a), sx(b), 96)
        f.text((sx(a) + sx(b)) / 2, 86, f"전환 없음 {dur(a, b)}", size=13)
    # 추정: 재시작부터 checkpoint_timeout만큼
    a = clock_s(restarts[1])
    span(f, sx(a), sx(a + checkpoint_timeout), 48, dashed=True)
    f.text((sx(a) + sx(a + checkpoint_timeout)) / 2, 38, f"checkpoint_timeout {checkpoint_timeout}초", size=13)
    sub(f, (tx0 + tx1) / 2, 222, "b", "재시작 뒤의 WAL 전환")

    keys(f, 10, 248, [("box", "응답받은 주문"), ("shade", "손실")])
    keys(f, 310, 248, [("fill", "재시작"), ("cross", "장애"), ("dot", "WAL 전환"), ("dashed", "추정")])
    f.save("archive-timeout-trace")



FIGS = {
    "restore-pipeline": restore_pipeline,
    "restore-isolation": restore_isolation,
    "chaos-timeline": chaos_timeline,
    "rpo-comparison": rpo_comparison,
    "archive-timeout-trace": archive_timeout_trace,
}
