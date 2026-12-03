"""단계 문서용 그림: 6단계(하드닝, 드리프트 점검)와 7단계(로드밸런서, 롤링 패치)의 도해.

이름표만 쓰고 설명은 단계 문서의 캡션이 맡는다. 값은 docs/stages/06·07 원문과
docs/reports/ 결과 파일에 있는 것만 쓴다. 실제 패치 실행의 시간 그림은 결과 파일을 읽는다.
"""
import sys

import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import INK, GREY, FILL, node, cyl, actor, doc, diamond, zone, flow, legend, sub
from paper_parts.part_f import _keys, _axis, MODE_KO

W = 820
W1 = 400


def _head(f, y, cols):
    for x, s in cols:
        f.text(x, y, s, size=13, fill=GREY)


# ---------------------------------------------------------------------------
# 6단계
# ---------------------------------------------------------------------------
def hardening_issues():
    """6단계에서 겪은 문제 셋: 증상, 원인, 조치, 그것을 드러낸 검사."""
    rows = [
        (("첫 적용 중단",), ("coredump.conf.d", "디렉터리 없음"), ("전부 적용 뒤", "Lynis 재측정"), ("적용 실패",)),
        (("log_martians", "매번 변경"), ("ufw가 0으로", "덮어씀"), ("ufw 설정 파일도", "1로 맞춤"), ("멱등성 검사", "make check")),
        (("점검 모드", "첫 실행 실패"), ("조회 작업(uri)", "건너뜀"), ("check_mode: false", "읽기 작업 19개"), ("점검 모드 실행",)),
    ]
    rh, gap, top = 50, 14, 34
    H = top + len(rows) * (rh + gap) + 30
    f = Fig(W, H)
    xs = [(20, 160), (225, 160), (430, 170), (650, 150)]
    _head(f, 20, [(x + w / 2, s) for (x, w), s in zip(xs, ("증상", "원인", "조치", "드러낸 검사"))])
    for i, cells in enumerate(rows):
        y = top + i * (rh + gap)
        cy = y + rh / 2
        for k, ((x, w), lines) in enumerate(zip(xs, cells)):
            if k == 3:
                node(f, x, y, w, rh, *lines, dashed=True)
            else:
                node(f, x, y, w, rh, *lines, shade=(k == 1))
        flow(f, [(180, cy), (225, cy)])
        flow(f, [(385, cy), (430, cy)])
        flow(f, [(650, cy), (600, cy)], dashed=True)
    legend(f, 20, H - 10, [("solid", "원인 추적 · 조치"), ("dashed", "문제를 드러낸 검사"), ("shade", "원인")])
    f.save("st67-hardening-issues")


def sysctl_scope():
    """네트워크 커널 매개변수가 eth0에 걸리는 범위. (a) 12/2 감사 전, (b) 정정 뒤."""
    ph = 196
    f = Fig(W, 2 * ph + 30)
    for p in range(2):
        t = p * ph
        node(f, 20, t + 64, 140, 48, "hardening 역할")
        rows = [("conf.default", t + 12), ("conf.all", t + 70), ("conf.eth0", t + 128)]
        for name, y in rows:
            managed = name != "conf.eth0" or p == 1
            node(f, 260, y, 160, 36, name, shade=not managed)
            if managed:
                flow(f, [(160, 88 + t), (210, 88 + t), (210, y + 18), (260, y + 18)])
        node(f, 560, t + 12, 200, 36, "새 인터페이스", dashed=True)
        flow(f, [(420, t + 30), (560, t + 30)], "생길 때만", dashed=True)
        node(f, 560, t + 70, 200, 94, "eth0 실제 동작")
        flow(f, [(420, t + 88), (560, t + 88)])
        flow(f, [(420, t + 146), (560, t + 146)])
        f.text(490, t + 122, "합쳐 판단", size=12, fill=GREY)
        sub(f, W / 2, t + ph - 10, "ab"[p], ("12/2 감사 전", "정정 뒤")[p])
    legend(f, 20, 2 * ph + 20, [("solid", "값을 씀 · 적용"), ("dashed", "나중에 적용"), ("shade", "부팅 때 값 그대로")])
    f.save("st67-sysctl-scope")


def fixes_hardening():
    """12/2 감사에서 드러난 6단계 결함과 조치, 조치를 시험으로 확인했는지."""
    rows = [
        (("eth0 커널 값", "일부 미적용"), ("인터페이스 이름으로도", "설정"), True),
        (("make check", "거짓 통과"), ("종료 코드 · 호스트 수", "확인"), True),
        (("드리프트 점검 정지 · 오류", "알림 없음"), ("DriftCheckStale", "DriftCheckFailed"), False),
        (("훈련 중단 때", "느슨한 설정 잔존"), ("종료 처리에서", "6가지 복원"), False),
    ]
    rh, gap, top = 46, 12, 34
    H = top + len(rows) * (rh + gap) + 28
    f = Fig(W, H)
    _head(f, 20, [(150, "결함"), (450, "조치"), (720, "시험으로 확인")])
    for i, (bug, fix, ok) in enumerate(rows):
        y = top + i * (rh + gap)
        cy = y + rh / 2
        node(f, 20, y, 260, rh, *bug, shade=True)
        node(f, 330, y, 240, rh, *fix)
        flow(f, [(280, cy), (330, cy)])
        f.dot(720, cy, r=7, sw=1.0, fill=INK if ok else "#ffffff")
    _keys(f, 20, H - 10, [("shade", "결함"), ("dot", "조치 뒤 확인함"), ("ring", "고치기만 함 · 시험 안 함")])
    f.save("st67-fixes-hardening")


# ---------------------------------------------------------------------------
# 7단계
# ---------------------------------------------------------------------------
def lb_components():
    """로드밸런서 VM과 주변: 요청 경로, 상태 점검, 관리 소켓, 지표."""
    f = Fig(W, 420)
    actor(f, 10, 128, 130, 50, "부하 생성기", "사용자")
    zone(f, 180, 50, 250, 250, "ti-lb-1 192.168.80.51")
    node(f, 205, 110, 200, 86, "HAProxy 2.8", "retries 2", "redispatch")
    node(f, 205, 232, 90, 44, "관리 소켓")
    node(f, 315, 232, 90, 44, "지표 :8405")
    f.line(250, 232, 250, 196, dashed=True, sw=1.0)
    f.line(360, 232, 360, 196, dashed=True, sw=1.0)
    flow(f, [(140, 153), (205, 153)], ":80")

    node(f, 530, 70, 130, 44, "ti-web-1")
    node(f, 530, 190, 130, 44, "ti-web-2")
    flow(f, [(405, 125), (450, 125), (450, 82), (530, 82)])
    flow(f, [(405, 181), (450, 181), (450, 222), (530, 222)])
    f._path([(405, 153), (500, 153)], True, 1.0, INK, arrow=False)
    flow(f, [(500, 153), (500, 104), (530, 104)], dashed=True)
    flow(f, [(500, 153), (500, 200), (530, 200)], dashed=True)
    f.label(452, 147, "/healthz 2초", size=12)

    cyl(f, 710, 120, 100, 70, "ti-db-1")
    flow(f, [(660, 92), (690, 92), (690, 140), (710, 140)])
    flow(f, [(660, 212), (690, 212), (690, 170), (710, 170)])

    doc(f, 10, 340, 150, 44, "rolling-patch.yml")
    flow(f, [(160, 362), (250, 362), (250, 276)], "drain · ready", at=(205, 356), dashed=True)
    node(f, 530, 340, 200, 44, "VictoriaMetrics")
    flow(f, [(530, 362), (360, 362), (360, 276)], "수집", at=(445, 356), dashed=True)
    legend(f, 20, 412, [("solid", "요청"), ("dashed", "상태 점검 · 관리 · 수집")])
    f.save("st67-lb-components")


def run_history():
    """패치 훈련 여섯 번의 순서와 조건. 실제 패치를 올린 실행은 둘뿐이다."""
    runs = [
        ("144950", "그냥 재부팅", True), ("145444", "그냥 재부팅", False),
        ("145647", "미리 비움", False), ("145842", "미리 비움", False),
        ("020622", "미리 비움", True), ("021043", "그냥 재부팅", False),
    ]
    xs = [30, 145, 260, 375, 560, 675]
    bw, by, bh = 105, 96, 50
    f = Fig(W, 250)
    zone(f, 10, 30, 485, 172, "12/1 · 옛 부하 도구")
    zone(f, 540, 30, 270, 172, "12/2 · 새 부하 도구")
    for (rid, mode, real), x in zip(runs, xs):
        node(f, x, by, bw, bh, rid, mode, shade=real)
        f.text(x + bw / 2, by - 12, "실제 패치" if real else "재시작 재현", size=12, fill=GREY)
    for a, b in zip(xs[:3], xs[1:4]):
        flow(f, [(a + bw, by + bh / 2), (b, by + bh / 2)])
    flow(f, [(xs[3] + bw, by + bh / 2), (xs[4], by + bh / 2)], dashed=True)
    f.label(518, by + bh / 2 - 6, "재구축", size=12)
    flow(f, [(xs[4] + bw, by + bh / 2), (xs[5], by + bh / 2)])
    # 같은 조건(재시작 재현) 비교 묶음
    yb = by + bh + 14
    f.line(xs[1], yb, xs[3] + bw, yb, sw=1.0)
    f.line(xs[1], yb - 5, xs[1], yb, sw=1.0)
    f.line(xs[3] + bw, yb - 5, xs[3] + bw, yb, sw=1.0)
    f.text((xs[1] + xs[3] + bw) / 2, yb + 20, "같은 조건 비교", size=12)
    legend(f, 20, 240, [("solid", "실행 순서"), ("dashed", "VM 재구축 · 패치 다시 쌓임"), ("shade", "실제 패키지 갱신")])
    f.save("st67-run-history")


def real_patch():
    """실제 패키지 갱신을 올린 두 실행: 서버별 작업 구간과 실패한 요청의 시각(재부팅 명령 기준)."""
    runs = [r for r in gf.patch_runs() if r["packages_changed"][0] and not r["simulated"]]
    panels = [next((r for r in runs if r["mode"] == m), None) for m in ("naive", "rolling")]
    if None in panels:
        print("  st67-real-patch 건너뜀: 실제 패치 실행이 방식별로 하나씩 있어야 한다")
        return
    lo, hi = -90, 30
    x0, x1 = 110, 780

    def sx(sec):
        return x0 + (sec - lo) * (x1 - x0) / (hi - lo)

    for r in panels:
        for h, v in r["servers"].items():
            if v["t_begin"] - v["t_reboot"] < lo or v["t_end"] - v["t_reboot"] > hi:
                sys.exit(f"st67-real-patch: {r['name']} {h}의 작업 구간이 축({lo}~{hi}초)을 벗어난다")
    statuses = sorted({str(e["status"]) for r in panels for e in r["failed"]}, key=lambda k: (k == "0", k))
    row_h = 30
    panel_h = 2 * row_h + 4 + 84
    f = Fig(W, 10 + 2 * panel_h + 24)
    for p, r in enumerate(panels):
        ptop = 10 + p * panel_h
        for k, (host, v) in enumerate(r["servers"].items()):
            cy = ptop + k * row_h + row_h / 2
            b, e = v["t_begin"] - v["t_reboot"], v["t_end"] - v["t_reboot"]
            f.text(20, cy + 4.5, host, size=13, anchor="start")
            f.rect(sx(b), cy - 7, sx(0) - sx(b), 14, rx=0, sw=1.0)
            f.rect(sx(0), cy - 7, sx(e) - sx(0), 14, rx=0, sw=1.0, fill=FILL)
            for ev in r["failed"]:
                if not (v["t_begin"] <= ev["t_send"] <= v["t_end"]):
                    continue
                x = sx(ev["t_send"] - v["t_reboot"])
                if str(ev["status"]) == "0":
                    f.line(x, cy, sx(ev["t_done"] - v["t_reboot"]), cy, sw=1.0)
                    f.cross(x, cy, r=4)
                else:
                    f.line(x, cy - 12, x, cy + 12, sw=1.4)
        ay = ptop + 2 * row_h + 4
        f.line(sx(0), ptop - 2, sx(0), ay, dashed=True, sw=1.0, stroke=GREY)
        f.line(x0, ay, x1, ay, sw=1.0)
        for v in range(lo, hi + 1, 10):
            f.line(sx(v), ay, sx(v), ay + 5, sw=1.0)
            f.text(sx(v), ay + 19, str(v), size=12)
        f.text((x0 + x1) / 2, ay + 38, "재부팅 명령 기준 시간 (초)", size=13)
        n = len(r["failed"])
        sub(f, (x0 + x1) / 2, ay + 62, "ab"[p], f"{MODE_KO[r['mode']]} · {int(r['name'][4:6])}/{int(r['name'][6:8])} 실제 패치 · 실패 {n}건")
    keys = [("box", "재부팅 명령 전"), ("shade", "재부팅 명령 후")]
    keys += [("xline" if st == "0" else "tick", gf.STATUS_KO.get(st, st)) for st in statuses]
    _keys(f, 20, 10 + 2 * panel_h + 14, keys)
    f.save("st67-real-patch")


def precheck():
    """롤링 패치 사전 점검. web-2를 손으로 비운 상태에서 옛 판정식과 새 판정식."""
    f = Fig(W, 330)
    for p in range(2):
        ox = p * 410
        node(f, ox + 105, 14, 200, 48, "ti-web-2 비운 상태", "op 2 · admin 8")
        flow(f, [(ox + 205, 62), (ox + 205, 92)])
        if p == 0:
            diamond(f, ox + 205, 136, 200, 88, "op = 2")
            flow(f, [(ox + 205, 180), (ox + 205, 220)], "예", at=(ox + 222, 204))
            node(f, ox + 105, 220, 200, 48, "두 대 모두 빠짐", shade=True)
        else:
            diamond(f, ox + 205, 136, 200, 88, "op = 2", "admin = 0")
            flow(f, [(ox + 205, 180), (ox + 205, 220)], "아니오", at=(ox + 232, 204))
            node(f, ox + 105, 220, 200, 48, "중단", "ti-web-1 그대로")
        sub(f, ox + 205, 300, "ab"[p], ("옛 판정식", "새 판정식")[p])
    f.line(410, 14, 410, 280, sw=0.8, stroke=GREY)
    legend(f, 20, 324, [("shade", "남은 한 대까지 내림")])
    f.save("st67-precheck")


FIGS = {
    "st67-hardening-issues": hardening_issues,
    "st67-sysctl-scope": sysctl_scope,
    "st67-fixes-hardening": fixes_hardening,
    "st67-lb-components": lb_components,
    "st67-run-history": run_history,
    "st67-real-patch": real_patch,
    "st67-precheck": precheck,
}
