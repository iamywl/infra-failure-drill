"""논문용 그림: 1단계(구축 순서, 요청 처리 순서, AppArmor 문제 해결, 장애 주입 실습).

전체 구조(architecture)는 part_h.py에 있다.
"""
import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, cyl, actor, doc, diamond, zone, flow, blocked, legend, sub


# ---------------------------------------------------------------------------
def provisioning_pipeline():
    f = Fig(820, 326)
    cw, step, x0 = 144, 162, 14
    zone(f, 6, 6, 808, 82, "make up")
    stages = [
        (["① 호스트 준비", "host-setup.sh"],
         [("cyl", "클라우드 이미지"), ("doc", "SSH 키"), ("doc", "AppArmor 규칙")]),
        (["② Terraform"],
         [("cyl", "풀 · VM 디스크"), ("node", "네트워크 2개"), ("doc", "cloud-init ISO"), ("node", "VM 6대"),
          ("doc", "인벤토리")]),
        (["③ cloud-init"],
         [("node", "호스트 이름"), ("node", "고정 IP"), ("node", "ops 계정 · SSH 키"), ("node", "python3")]),
        (["④ Ansible"],
         [("role", r) for r in ["common", "ceph", "postgresql", "walg", "app", "nginx", "restic"]]),
        (["⑤ 동작 확인", "smoke-test.sh"],
         [("node", "상태 점검"), ("node", "쓰기 · 읽기 교차"), ("node", "입력 검증"), ("node", "DB 포트 차단")]),
    ]
    sy, sh = 36, 40
    for i, (lines, items) in enumerate(stages):
        x = x0 + i * step
        node(f, x, sy, cw, sh, *lines, shade=True)
        if i < len(stages) - 1:
            flow(f, [(x + cw, sy + sh / 2), (x + step, sy + sh / 2)])
        y = 114
        flow(f, [(x + cw / 2, sy + sh), (x + cw / 2, y)], dashed=True)
        for kind, name in items:
            if kind == "cyl":
                cyl(f, x, y, cw, 36, name)
                y += 42
            elif kind == "doc":
                doc(f, x, y, cw, 30, name)
                y += 36
            elif kind == "role":
                node(f, x, y, cw, 22, name)
                y += 26
            else:
                node(f, x, y, cw, 30, name)
                y += 36
    legend(f, 14, 314, [("solid", "실행 순서"), ("dashed", "산출 · 적용"), ("shade", "단계")])
    f.save("provisioning-pipeline")


# ---------------------------------------------------------------------------
def request_sequence():
    hc = gf.haproxy_check()
    f = Fig(820, 296)
    A = [46, 134, 222, 310, 398]
    B = [508, 596, 684, 772]
    top, ph, bot, bw = 8, 34, 236, 80

    def heads(xs, names):
        for x, name in zip(xs, names):
            f.line(x, top + ph, x, bot, dashed=True, sw=1.0, stroke=GREY)
            if name == "사용자":
                actor(f, x - bw / 2, top, bw, ph, name)
            elif name == "PostgreSQL":
                cyl(f, x - bw / 2 - 3, top - 6, bw + 6, ph + 6, name)
            else:
                node(f, x - bw / 2, top, bw, ph, name)

    def msg(xs, a, b, y, s, ret=False, fail=False):
        x1, x2 = xs[a], xs[b]
        end = x2 - 14 if fail else x2
        f._path([(x1, y), (end, y)], ret, 1.0, INK, arrow=True)
        if fail:
            f.cross(x2 - 7, y, r=4)
        f.text((x1 + x2) / 2, y - 6, s, size=12)

    def self_note(x, y, s):
        """자기 자신에게 돌아오는 화살표와 그 옆의 이름표."""
        f._path([(x, y), (x + 16, y), (x + 16, y + 14), (x, y + 14)], False, 1.0, INK, arrow=True)
        w = gf.text_width(s, 12)
        f.rect(x + 20, y - 3, w + 6, 18, stroke="none", rx=0)
        f.text(x + 23, y + 11, s, size=12, anchor="start")

    # (a) 정상 요청
    heads(A, ["사용자", "HAProxy", "Nginx", "Flask", "PostgreSQL"])
    msg(A, 0, 1, 68, "POST /orders")
    msg(A, 1, 2, 92, "roundrobin")
    msg(A, 2, 3, 116, "proxy_pass")
    self_note(A[3], 128, "입력 검증")
    msg(A, 3, 4, 172, "INSERT")
    msg(A, 4, 3, 196, "id", ret=True)
    for a in (3, 2, 1):
        msg(A, a, a - 1, 220, "201", ret=True)
    sub(f, (A[0] + A[-1]) / 2, 258, "a", "주문 생성")

    # (b) DB 정지 때의 상태 점검: 반복 구간을 테두리로 묶는다
    heads(B, ["HAProxy", "Nginx", "Flask", "PostgreSQL"])
    f.rect(B[0] - 42, 54, B[-1] - B[0] + 84, 122, rx=0, sw=0.8, stroke=GREY, fill="none")
    tab = f"반복 · {hc['inter']}마다"
    f.rect(B[0] - 42, 54, gf.text_width(tab, 12) + 12, 18, rx=0, sw=0.8, stroke=GREY)
    f.text(B[0] - 36, 67, tab, size=12, anchor="start", fill=GREY)
    msg(B, 0, 1, 96, f"GET {hc['path']}")
    msg(B, 1, 2, 120, "proxy_pass")
    msg(B, 2, 3, 144, "SELECT 1", fail=True)
    for a in (2, 1):
        msg(B, a, a - 1, 168, "503", ret=True)
    self_note(B[0], 190, f"연속 {hc['fall']}회 실패 · 서버 제외")
    sub(f, (B[0] + B[-1]) / 2, 258, "b", "DB 정지 때의 상태 점검")

    legend(f, 14, 284, [("solid", "요청"), ("dashed", "응답"), ("blocked", "연결 실패")])
    f.save("request-sequence")


# ---------------------------------------------------------------------------
def troubleshooting_apparmor():
    f = Fig(820, 448)
    node(f, 320, 8, 180, 40, "VM 시작 실패", "Permission denied")

    # 확인 네 가지. 왼쪽부터 확인한 순서다.
    cxs, cy, dw, dh = [110, 310, 510, 710], 124, 160, 64
    checks = [["파일 권한"], ["단독 시작"], ["AppArmor", "차단 로그"], ["AppArmor", "프로필"]]
    exits = [(380, 62), (400, 76), (420, 76), (440, 62)]
    for i, (cx, lines, (ex, ey)) in enumerate(zip(cxs, checks, exits)):
        last = i == len(cxs) - 1
        f._path([(ex, 48), (ex, ey), (cx, ey), (cx, cy - dh / 2)], not last, 2.2 if last else 1.0, INK, arrow=True)
        diamond(f, cx, cy, dw, dh, *lines)
        f.text(cx + 8, cy - dh / 2 - 6, "①②③④"[i], size=12, anchor="start")

    # 확인 결과
    for cx, result, rejected in [(cxs[0], "읽기 정상", True), (cxs[1], "동일 실패", True), (cxs[2], "로그 없음", False)]:
        if rejected:
            blocked(f, [(cx, cy + dh / 2), (cx, 182)])
        else:
            f.line(cx, cy + dh / 2, cx, 186, dashed=True, sw=1.0)
        f.text(cx, 206, result, size=12, fill=GREY)
    flow(f, [(cxs[3], cy + dh / 2), (cxs[3], 246), (500, 246)], "디스크 경로 누락", at=(cxs[3], 206), sw=2.2)
    node(f, 320, 226, 180, 40, "virt-aa-helper", "volume 디스크 누락")

    # 해결 방안 셋 가운데 하나를 고른다.
    oy, oh, ow = 306, 40, 180
    f._path([(390, 266), (390, 286), (150, 286), (150, oy)], True, 1.0, INK, arrow=True)
    f._path([(430, 266), (430, 286), (670, 286), (670, oy)], True, 1.0, INK, arrow=True)
    flow(f, [(410, 266), (410, oy)], sw=2.2)
    node(f, 150 - ow / 2, oy, ow, oh, "security_driver", "= none", dashed=True)
    node(f, 410 - ow / 2, oy, ow, oh, "풀 디렉터리", "허용 규칙")
    node(f, 670 - ow / 2, oy, ow, oh, "XSLT 정의 변환", dashed=True)
    flow(f, [(410, oy + oh), (410, 376)])
    doc(f, 340, 376, 140, 34, "host-setup.sh")

    legend(f, 14, 436, [("bold", "채택"), ("dashed", "보류 · 미채택"), ("blocked", "기각"), ("solid", "반영")])
    f.save("troubleshooting-apparmor")


# ---------------------------------------------------------------------------
def failure_timeline():
    def secs(hms):
        h, m, s = (int(v) for v in hms.split(":"))
        return h * 3600 + m * 60 + s

    # 시각이 기록된 사건은 실제 간격대로, 기록되지 않은 사건(None)은 앞뒤 사건 사이에 순서만 맞춰 놓는다.
    t0 = "16:31:31"
    events = [
        (t0, ["① 장애 주입", "DB 중지"]),
        (None, ["② 감지", "/healthz 503"]),
        ("16:32:13", ["③ 복구 실행", "make config"]),
        ("16:32:28", ["④ 상태 수렴", "DB 재시작"]),
        (None, ["⑤ 확인", "make smoke"]),
    ]
    down = secs(events[3][0]) - secs(t0)
    t_end = 70
    if not 0 < down < t_end - 5:
        raise SystemExit("failure-timeline: 중단 구간이 시간축을 벗어난다. 그림을 고쳐야 한다")

    f = Fig(820, 204)
    x = lambda t: 70 + t * 10
    ay = 92
    flow(f, [(50, ay), (800, ay)])
    for t in range(0, t_end + 1, 10):
        f.line(x(t), ay, x(t), ay + 5, sw=1.0)
        f.text(x(t), ay + 20, str(t), size=12)
    f.text(410, ay + 40, f"{t0}부터의 경과 시간 (초)", size=12)

    times = [secs(w) - secs(t0) if w else None for w, _ in events]
    times[1] = times[2] / 2                 # ①과 ③ 사이
    times[4] = (times[3] + t_end) / 2 + 4   # ④ 뒤
    for (when, lines), t in zip(events, times):
        f.line(x(t), 48, x(t), ay, sw=1.0)
        f.dot(x(t), ay, r=4, sw=1.0, fill=INK if when else "#ffffff")
        for i, s in enumerate(lines):
            f.text(x(t), 22 + i * 18, s, size=13)

    f.rect(x(0), 146, x(down) - x(0), 12, rx=0, sw=1.0, fill=FILL)
    f.text(x(down) + 10, 157, f"{down}초", size=12, anchor="start")

    ly = 192
    f.dot(20, ly - 4, r=4, sw=1.0, fill=INK)
    f.text(32, ly, "시각 기록", size=12, anchor="start")
    f.dot(120, ly - 4, r=4, sw=1.0)
    f.text(132, ly, "시각 미기록 · 순서만", size=12, anchor="start")
    legend(f, 280, ly, [("shade", "DB 중단")])
    f.save("failure-timeline")


FIGS = {
    "provisioning-pipeline": provisioning_pipeline,
    "request-sequence": request_sequence,
    "troubleshooting-apparmor": troubleshooting_apparmor,
    "failure-timeline": failure_timeline,
}
