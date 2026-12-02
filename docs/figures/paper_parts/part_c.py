"""논문용 그림: 3단계(복구 검증 파이프라인, 격리, 장애 주입 시간 순서, RPO 비교, 원인 추적)."""
import sys

import gen_figures as gf
from gen_figures import Fig, SUB, cbox, ctitle, ref

W = 820


def fitbox(f, x, y, w, h, title, *subs, dashed=False, sw=1.2):
    """cbox와 같다. 글이 상자보다 넓으면(측정값이 바뀌어 길어진 경우) 알린다."""
    for s, size in [(title, 15)] + [(s, 13) for s in subs]:
        if gf.text_width(s, size) > w - 12:
            print(f"    경고: 상자({w}px)보다 긴 글: {s}", file=sys.stderr)
    cbox(f, x, y, w, h, title, *subs, dashed=dashed, sw=sw)


def group(f, x, y, w, h):
    f.rect(x, y, w, h, sw=1, stroke="#555555", rx=6)


def rtitle(f, right, y, s):
    """묶음 이름을 오른쪽 위에 적는다. 위에서 들어오는 화살표가 왼쪽을 지나갈 때 쓴다."""
    # Fig.text에는 오른쪽 맞춤이 없어 글자 노드를 직접 넣는다(어림한 폭으로 맞추면 오른쪽 끝이 들쭉날쭉하다).
    width = gf.text_width(s, 15) + 40
    f.nodes.append({"type": "text", "x": right - width, "y": y - 15 * gf.BASELINE, "width": width, "text": s,
                    "props": {"fontSize": 15, "fontWeight": 700, "fontFamily": gf.FONT, "fill": gf.INK,
                              "textAlign": "right"},
                    "_bbox": [right - width, y - 15 * gf.BASELINE + 1.8, width, 18]})


def restore_pipeline():
    runs = gf.restore_verify_runs()
    normal = [r for r in runs if not r.get("injected_fault") and not gf.failed_checks(r)]
    if not normal:
        sys.exit("restore-pipeline: 통과한 복구 검증 결과 파일이 없다")
    if len(normal[-1]["checks"]) != 6:
        sys.exit("restore-pipeline: 검증 항목이 6개가 아니다. 그림의 항목 상자를 고쳐야 한다")

    f = Fig(W, 844)
    f.text(W / 2, 24, "make restore-verify 한 번으로 ①부터 ⑧까지 실행된다", size=15, weight="bold")
    c0, c1, bw, bh = 22, 420, 378, 76
    m0, m1 = c0 + bw / 2, c1 + bw / 2

    # 호스트(앞부분)
    group(f, 10, 38, 800, 122)
    rtitle(f, 798, 60, "호스트 · backup/restore-verify.sh")
    hy = 72
    fitbox(f, c0, hy, bw, bh, "① 격리 VM 생성", "남아 있던 VM을 지우고 새로 만든다", "terraform apply (ti-restore 네트워크)")
    f.text(m1, hy + 34, "②~⑥은 플레이북", size=13, fill=SUB)
    f.text(m1, hy + 54, "ansible/restore-verify.yml", size=13, fill=SUB)

    # 운영 DB
    group(f, 10, 178, 800, 122)
    rtitle(f, 798, 200, "운영 DB ti-db-1 · Ansible이 실행")
    dy = 212
    fitbox(f, c0, dy, bw, bh, "② 표식 삽입 · 기준값 기록", "한 트랜잭션 · 그동안 주문 쓰기를 막음", "건수 · 최대 id · 내용 요약값(MD5)")
    fitbox(f, c1, dy, bw, bh, "③ WAL 전환과 보관 대기", "pg_switch_wal()로 WAL을 닫고", "표식이 저장소에 올라갈 때까지 대기")

    # 격리 VM
    group(f, 10, 318, 800, 364)
    rtitle(f, 798, 340, "격리 VM ti-restore-1 (192.168.81.10) · Ansible이 실행")
    vy = 352
    fitbox(f, c0, vy, bw, bh, "④ 최신 백업 내려받기", "walg backup-fetch LATEST",
           f"읽기 전용 계정 · 터널 경유 ({ref('restore-isolation')})")
    fitbox(f, c1, vy, bw, bh, "⑤ WAL 재생", "recovery.signal · archive_mode = off", "쓰기 가능해질 때까지 대기")

    sy = 458
    f.rect(c0, sy, 776, 212)
    head = "⑥ 검증 6개 항목"
    ctitle(f, c0 + 12, sy + 24, head)
    f.text(c0 + 12 + gf.text_width(head, 15) + 14, sy + 24, "하나가 실패해도 멈추지 않고 전부 실행해 값을 기록",
           size=13, anchor="start", fill=SUB)
    checks = [
        ["표식 복원", "②에서 넣은 표식이", "복원본에 있다"],
        ["건수 일치", "기준 id 이하 주문 건수가", "운영 DB와 같다"],
        ["내용 일치", "id · 품목 · 수량 · 체크섬의", "요약값(MD5)이 같다"],
        ["행 무결성", "저장된 체크섬이 내용과", "다른 행이 0개"],
        ["물리 구조", "pg_amcheck", "--heapallindexed 종료 코드 0"],
        ["운영 백업 보호", "복원본의", "archive_mode가 off"],
    ]
    for i, lines in enumerate(checks):
        fitbox(f, 34 + (i % 3) * 256, sy + 36 + (i // 3) * 88, 240, bh, *lines)

    # 호스트(뒷부분)
    group(f, 10, 712, 800, 122)
    rtitle(f, 798, 734, "호스트 · backup/restore-verify.sh")
    ty = 746
    fitbox(f, c0, ty, bw, bh, "⑦ 판정 · 리포트", "render_report.py가 기대값과 실제값 비교",
           "모두 같아야 통과 · 아니면 종료 코드 1", sw=2.4)
    fitbox(f, c1, ty, bw, bh, "⑧ VM 삭제", "성공 · 실패와 무관하게 실행(trap)", "KEEP=1이면 남겨 둔다")

    f.arrow([(m0, hy + bh), (m0, dy)])
    f.arrow([(c0 + bw, dy + bh / 2), (c1, dy + bh / 2)])
    f.arrow([(m1, dy + bh), (m1, 309), (m0, 309), (m0, vy)])
    f.arrow([(c0 + bw, vy + bh / 2), (c1, vy + bh / 2)])
    f.arrow([(m1, vy + bh), (m1, sy)])
    f.arrow([(m0, sy + 212), (m0, ty)])
    f.text(m0 + 12, 702, "결과 JSON: 항목별 기대값과 실제값", size=13, anchor="start")
    f.arrow([(c0 + bw, ty + bh / 2), (c1, ty + bh / 2)])
    f.save("restore-pipeline")


def restore_isolation():
    f = Fig(W, 622)

    # 복구 검증 네트워크와 격리 VM
    group(f, 10, 10, 630, 192)
    ctitle(f, 22, 32, "복구 검증 네트워크 ti-restore · 192.168.81.0/24 · 격리")
    group(f, 24, 44, 602, 146)
    ctitle(f, 36, 66, "ti-restore-1 (.10) · 검증할 때만 존재")
    fitbox(f, 40, 80, 200, 96, "127.0.0.1:18080", "터널 입구")
    fitbox(f, 370, 80, 200, 96, "WAL-G", "restore 계정 키", "AWS_ENDPOINT =", "http://127.0.0.1:18080")
    f.arrow([(370, 128), (240, 128)])

    fitbox(f, 690, 96, 116, 64, "인터넷", "예: 1.1.1.1")
    f.arrow([(570, 128), (664, 128)], dashed=True)
    f.cross(674, 128)
    f.text(748, 184, "도달 불가 (확인함)", size=13)

    # 호스트
    group(f, 10, 262, 530, 142)
    ctitle(f, 22, 284, "호스트")
    fitbox(f, 40, 296, 360, 96, "Ansible의 SSH 연결", "ssh -R 18080:192.168.80.31:8080", "연결이 살아 있는 동안만", "터널이 열려 있다")
    f.text(470, 338, "두 네트워크에", size=13, fill=SUB)
    f.text(470, 358, "모두 연결돼 있다", size=13, fill=SUB)

    # 서비스 네트워크
    group(f, 10, 446, 800, 166)
    ctitle(f, 22, 468, "서비스 네트워크 ti-svc · 192.168.80.0/24")
    fitbox(f, 200, 480, 280, 120, "ti-backup-1 (.31)", "S3 게이트웨이 :8080", "계정 restore → 버킷 pg-backups",
           "읽기만 허용", "쓰기와 삭제는 거부 (확인함)")
    fitbox(f, 508, 508, 180, 64, "ti-db-1 (.21)", "운영 DB")

    # 허용된 경로
    f.arrow([(300, 296), (300, 190)])
    f.text(309, 238, "① SSH 접속 (22)", size=13, anchor="start")
    f.arrow([(140, 176), (140, 296)])
    f.text(149, 238, "② 역방향 포트 전달", size=13, anchor="start")
    f.arrow([(380, 392), (380, 480)])
    f.text(389, 430, "③ S3 게이트웨이로 전달", size=13, anchor="start")

    # 차단된 경로
    f.arrow([(598, 190), (598, 490)], dashed=True)
    f.cross(598, 498)
    f.text(609, 322, "운영 대역 192.168.80.21:", size=13, anchor="start")
    f.text(609, 342, "도달 불가 (확인함)", size=13, anchor="start")
    f.save("restore-isolation")


def chaos_timeline():
    # 보관 주기 10초 실행 가운데 측정 RPO가 중앙값인 실행을 예로 든다(원본 그림과 같은 실행).
    sample = sorted(gf.plain_disk_loss("10s"), key=lambda r: r["measured_rpo_seconds"])
    if not sample:
        sys.exit("chaos-timeline: 조건 없는 10초 주기 disk-loss 실행이 없다")
    run = sample[len(sample) // 2]
    clock, rpo, rto = run["clock"], run["measured_rpo_seconds"], run["measured_rto_seconds"]

    f = Fig(W, 512)
    axis_y = 216
    xs = [110, 230, 350, 470, 590, 710]
    f.arrow([(20, axis_y), (806, axis_y)], sw=1.5)
    f.text(790, axis_y + 24, "시간", size=13, fill=SUB)

    events = [
        ("", ["① 부하 시작", "초당 5건 주문", "요청마다 응답을 기록"], True),
        (f"장애 {rpo}초 전", ["② 가장 먼저 잃은 주문", "응답(201)은 받았지만", "복구 후 DB에 없다"], False),
        (clock["fault"], ["③ 장애 주입", "PostgreSQL 강제 종료", "데이터 디스크를 떼고 지움"], True),
        (clock["recover_start"], ["④ 복구 플레이북 시작", "pitr-restore.yml", "백업 내려받기 → WAL 재생"], False),
        (clock["first_ok_after_recovery"], ["⑤ 서비스 회복", "주문이 다시", "성공하기 시작"], True),
        (clock["recover_playbook_end"], ["⑥ 복구 플레이북 종료", "후속 전체 백업까지 끝남"], False),
    ]
    for x, (when, lines, above) in zip(xs, events):
        f.line(x, axis_y - 6, x, axis_y + 6, sw=1.5)
        if above:
            fitbox(f, x - 100, 62, 200, 90, *lines)
            f.line(x, 152, x, axis_y - 6, sw=1)
            f.text(x, axis_y + 24, when, size=13, weight="bold")
        else:
            fitbox(f, x - 100, 280, 200, 90, *lines)
            f.line(x, axis_y + 6, x, 280, sw=1)
            f.text(x, axis_y - 13, when, size=13, weight="bold")

    # 장애 전 부하 시간(실행마다 무작위)
    wy = 42
    f.line(xs[0], wy, xs[2], wy)
    f.line(xs[0], wy - 6, xs[0], wy + 6)
    f.line(xs[2], wy - 6, xs[2], wy + 6)
    f.text((xs[0] + xs[2]) / 2, wy - 14, f"장애 전 부하 시간: 실행마다 무작위 (이 실행은 {run['warmup_seconds']}초)", size=13)

    # 측정 구간. 두 구간의 설명이 서로 닿지 않게 한 줄씩 내려 그린다.
    for a, b, by, s, note in ((1, 2, 420, f"측정 RPO {rpo}초", "잃은 데이터가 걸친 시간 폭"),
                              (2, 4, 468, f"측정 RTO {rto}초", "장애 시각부터 주문이 다시 성공하기까지")):
        mid = (xs[a] + xs[b]) / 2
        f.line(xs[a], by, xs[b], by, sw=2.4)
        f.line(xs[a], by - 8, xs[a], by + 8, sw=2.4)
        f.line(xs[b], by - 8, xs[b], by + 8, sw=2.4)
        f.text(mid, by - 14, s, size=13.5, weight="bold")
        f.text(mid, by + 26, note, size=13, fill=SUB)
    f.save("chaos-timeline")


def rpo_comparison():
    rows = [("1min", 94), ("10s", 226)]
    data = {period: sorted(r["measured_rpo_seconds"] for r in gf.plain_disk_loss(period)) for period, _ in rows}
    if not all(data.values()):
        sys.exit("rpo-comparison: 조건 없는 disk-loss 실행을 찾지 못했다")

    f = Fig(W, 352)
    x0, per_s, axis_max = 50, 11.5, 60

    def sx(sec):
        return x0 + sec * per_s

    for period, y in rows:
        values, limit = data[period], gf.PERIOD_SECONDS[period]
        head = f"WAL 보관 주기 {limit}초"
        ctitle(f, 30, y - 64, head)
        f.text(30 + gf.text_width(head, 15) + 16, y - 64,
               f"디스크 손실 {len(values)}회 실행 · 실행별 값(초): " + " · ".join(str(v) for v in values),
               size=13, anchor="start", fill=SUB)
        f.line(x0, y, sx(axis_max), y, sw=0.6, stroke="#bbbbbb")
        # 설정한 주기(측정값이 아니라 설정값)
        f.line(sx(limit), y - 26, sx(limit), y + 10, dashed=True, sw=1)
        f.text(sx(limit), y - 32, f"설정한 주기 {limit}초", size=13, fill=SUB)
        # 최소~최대 범위와 실행별 점
        lo, hi = values[0], values[-1]
        f.line(sx(lo), y, sx(hi), y)
        f.line(sx(lo), y - 9, sx(lo), y + 9)
        f.line(sx(hi), y - 9, sx(hi), y + 9)
        for v in values:
            f.dot(sx(v), y)
        f.text(sx(lo), y + 31, f"최소 {lo}", size=13)
        f.text(sx(hi), y + 31, f"최대 {hi}", size=13)

    ay = 290
    f.line(x0, ay, sx(axis_max), ay, sw=1.5)
    for sec in range(0, axis_max + 1, 10):
        f.line(sx(sec), ay - 5, sx(sec), ay + 5)
        f.text(sx(sec), ay + 23, str(sec), size=13)
    f.text((x0 + sx(axis_max)) / 2, ay + 48, "측정 RPO (초)", size=13, fill=SUB)
    f.save("rpo-comparison")


def archive_timeout_trace():
    before, after = gf.chaos_run("20261201-101539"), gf.chaos_run("20261201-102329")
    fixed = sorted(r["measured_rpo_seconds"] for r in gf.plain_disk_loss("10s"))
    if not fixed:
        sys.exit("archive-timeout-trace: 수정 후 10초 주기 실행이 없다")

    def loss(r):
        return (f"{gf.PERIOD_SECONDS[r['archive_timeout']]}초 주기: 응답받은 {r['acked_before_boundary']}건 중 "
                f"{r['lost_acked_orders']}건 손실 (측정 RPO {r['measured_rpo_seconds']}초)")

    f = Fig(W, 686)
    fitbox(f, 10, 10, 800, 84, "현상: WAL 보관 주기를 60초에서 10초로 줄였는데 손실이 늘었다", loss(before), "→  " + loss(after))

    steps = [
        (["① 로그 확인", "DB 로그의 WAL 전환 시각", "재시작(19:23:17)부터 장애(19:24:44)까지", "한 번도 전환되지 않음"], 1.2),
        (["② 재현", "재시작 후 70초간 주문 350건", "재시작 없이 50초간 부하", "→ 두 번 모두 자동 전환 없음"], 1.2),
        (["③ 수동 전환", "pg_switch_wal() 직접 실행", "즉시 전환되고 저장소에 올라감", "→ WAL-G와 저장소는 정상"], 1.2),
        (["④ 첫 자동 전환 시각", "19:31:21", "재시작(19:26:20)에서 5분 1초 뒤", "→ 5분이 단서"], 2.4),
    ]
    sw_, sh = 385, 100
    cx, ry = [10, 425], [118, 248]
    for i, (lines, sw) in enumerate(steps):
        fitbox(f, cx[i % 2], ry[i // 2], sw_, sh, *lines, sw=sw)
    m0, m1 = cx[0] + sw_ / 2, cx[1] + sw_ / 2
    f.arrow([(m0, 94), (m0, ry[0])])
    f.arrow([(cx[0] + sw_, ry[0] + sh / 2), (cx[1], ry[0] + sh / 2)])
    f.arrow([(m1, ry[0] + sh), (m1, 233), (m0, 233), (m0, ry[1])])
    f.arrow([(cx[0] + sw_, ry[1] + sh / 2), (cx[1], ry[1] + sh / 2)])
    f.arrow([(m1, ry[1] + sh), (m1, 376)])

    fitbox(f, 10, 376, 800, 84, "추정: 5분은 checkpoint_timeout의 기본값과 같다",
           "체크포인트 프로세스가 재시작 후 처음 깨어날 때까지 archive_timeout 검사가 돌지 않는 것으로 보인다.",
           "(추정) 소스 코드나 프로세스 추적으로 확인하지 않았다. 숫자의 일치와 아래 대응의 효과에서 거꾸로 짐작했다.",
           dashed=True)
    f.arrow([(W / 2, 460), (W / 2, 484)])
    fitbox(f, 10, 484, 800, 84, "대응: PostgreSQL이 시작될 때마다 CHECKPOINT를 한 번 실행",
           "systemd 유닛 ti-pg-wake-checkpointer.service (Ansible walg 역할)",
           "복구가 끝나 쓰기 가능해질 때까지 기다렸다가 실행 · PostgreSQL의 시작은 늦추지 않는다", sw=2.4)
    f.arrow([(W / 2, 568), (W / 2, 592)])
    within = " · 모두 10초 안" if fixed[-1] < 10 else ""
    fitbox(f, 10, 592, 800, 84, "확인",
           "재시작 직후부터 10초 간격으로 WAL 보관: 19:32:52, 33:02, 33:12, 33:22, 33:32 (작업 기록)",
           f"수정 후 10초 주기 디스크 손실 {len(fixed)}회: 측정 RPO {fixed[0]}~{fixed[-1]}초{within} "
           f"(result.json, {ref('rpo-comparison')})")
    f.save("archive-timeout-trace")


FIGS = {
    "restore-pipeline": restore_pipeline,
    "restore-isolation": restore_isolation,
    "chaos-timeline": chaos_timeline,
    "rpo-comparison": rpo_comparison,
    "archive-timeout-trace": archive_timeout_trace,
}
