"""논문용 그림(새 양식): 1.2절의 배경 개념 7장.

개념도라 측정값이 없다. gen_figures.py의 fig29~fig35(단계 문서용)를 고치지 않고,
같은 키(concept-*)로 내보내 논문용 그림만 덮어쓴다.
"""
import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import (INK, GREY, FILL, node, cyl, actor, doc, zone, flow, blocked, legend, sub)

W = 400


# --- 이 파일에서만 쓰는 작은 도형 ------------------------------------------
def legend_plus(f, x, y, items):
    """style.legend에 점선 상자("dbox") 항목을 더한 범례."""
    for kind, text in items:
        if kind == "dbox":
            f.rect(x, y - 10, 22, 12, rx=0, sw=1.0, dashed=True)
            f.text(x + 30, y, text, size=12, anchor="start")
        else:
            legend(f, x, y, [(kind, text)])
        x += 30 + gf.text_width(text, 12) + 22


def time_axis(f, x1, x2, y):
    """가로 시간축."""
    flow(f, [(x1, y), (x2, y)])
    f.text(x2 - 14, y + 18, "시간", size=12, fill=GREY)


def tick(f, x, y):
    f.line(x, y - 6, x, y + 6, sw=1.0)


def dim(f, x1, x2, y, label):
    """치수선. 양쪽 화살표와 그 위의 이름."""
    mid = (x1 + x2) / 2
    f._path([(mid, y), (x1, y)], False, 1.0, INK, arrow=True)
    f._path([(mid, y), (x2, y)], False, 1.0, INK, arrow=True)
    f.text(mid, y - 7, label, size=13)


def ext(f, x, y1, y2):
    """치수 보조선."""
    f.line(x, y1, x, y2, dashed=True, sw=0.8, stroke=GREY)


# ---------------------------------------------------------------------------
def virtualization():
    f = Fig(W, 306)
    node(f, 20, 10, 360, 32, "libvirt")
    for i, x in enumerate((20, 206)):
        flow(f, [(x + 87, 42), (x + 87, 72)], dashed=True)
        f.text(x + 107, 61, "관리", size=12)
        zone(f, x, 72, 174, 126, "AppArmor", dashed=True)
        f.rect(x + 10, 96, 154, 62, rx=0, sw=1.0)
        f.text(x + 87, 113, f"VM {i + 1} = QEMU 프로세스", size=13)
        node(f, x + 37, 120, 100, 30, "게스트 OS")
        doc(f, x + 64, 164, 100, 28, "디스크 파일")
        f.line(x + 114, 158, x + 114, 164, sw=1.0)
        f.line(x + 30, 158, x + 30, 214, sw=1.0)
    node(f, 20, 214, 360, 34, "리눅스 커널 · KVM")
    node(f, 20, 254, 360, 42, "하드웨어", "CPU · 메모리 · 디스크")
    f.save("concept-virtualization")


def iac():
    f = Fig(W, 358)

    def row(y, server_lines, label, shade=False, dashed=False):
        doc(f, 14, y, 84, 44, "코드", "x = 1")
        node(f, 158, y, 84, 44, "도구")
        node(f, 302, y, 84, 44, *server_lines, shade=shade)
        flow(f, [(98, y + 22), (158, y + 22)])
        flow(f, [(242, y + 22), (302, y + 22)], label, at=(272, y + 14), dashed=dashed)

    row(14, ("서버", "x = 1"), "적용")
    sub(f, 200, 80, "a", "적용")

    row(100, ("서버", "x = 1"), "재적용")
    f.text(272, 139, "변경 0건", size=12, fill=GREY)
    sub(f, 200, 166, "b", "멱등성")

    row(186, ("서버", "x = 2"), "비교", shade=True, dashed=True)
    doc(f, 158, 262, 84, 36, "차이 보고")
    flow(f, [(200, 230), (200, 262)])
    actor(f, 302, 260, 84, 40, "사람")
    flow(f, [(344, 260), (344, 230)])
    f.text(310, 250, "수동 변경", size=12)
    sub(f, 200, 322, "c", "드리프트 점검")

    legend(f, 30, 346, [("solid", "읽기 · 변경"), ("dashed", "비교"), ("shade", "코드와 어긋난 상태")])
    f.save("concept-iac")


def wal_pitr():
    f = Fig(W, 352)
    # (a) 기록과 보관
    zone(f, 36, 10, 234, 140, "DB 서버")
    node(f, 50, 64, 88, 44, "PostgreSQL")
    doc(f, 182, 34, 76, 40, "WAL 파일")
    cyl(f, 182, 94, 76, 44, "데이터 파일")
    cyl(f, 308, 60, 82, 50, "백업 저장소")
    flow(f, [(8, 86), (50, 86)])
    f.text(22, 80, "변경", size=12)
    flow(f, [(138, 78), (182, 54)])
    f.text(152, 56, "①", size=12)
    flow(f, [(138, 94), (182, 118)])
    f.text(152, 124, "②", size=12)
    flow(f, [(258, 54), (308, 78)])
    f.text(290, 56, "③", size=12)
    flow(f, [(258, 118), (308, 98)], dashed=True)
    f.text(290, 126, "④", size=12)
    sub(f, 200, 172, "a", "기록과 보관")

    # (b) 시점 복구
    x0, seg, n, target = 70, 30, 9, 7
    ys, ya = 236, 272
    for i in range(n):
        f.rect(x0 + i * seg, ys, seg, 18, rx=0, sw=1.0, dashed=(i == n - 1),
               fill=FILL if i < target else "#ffffff")
    f.text(40, ys + 14, "WAL 파일", size=12)
    xt, xf = x0 + target * seg, x0 + n * seg
    ext(f, x0, 212, ys)
    ext(f, xt, 212, ys)
    dim(f, x0, xt, 220, "WAL 재생")
    time_axis(f, 20, 390, ya)
    tick(f, x0, ya)
    tick(f, xt, ya)
    f.cross(xf, ya, r=5)
    f.text(x0, ya + 22, "전체 백업", size=12)
    f.text(xt, ya + 22, "목표 시각", size=12)
    f.text(xf, ya + 22, "장애", size=12)
    sub(f, 200, 318, "b", "시점 복구")
    legend_plus(f, 80, 342, [("shade", "재생한 WAL"), ("dbox", "보관 전 WAL")])
    f.save("concept-wal-pitr")


def rpo_rto():
    f = Fig(W, 112)
    ya, xa, xb, xc = 44, 90, 200, 330
    time_axis(f, 20, 390, ya)
    tick(f, xa, ya)
    f.cross(xb, ya, r=5)
    tick(f, xc, ya)
    f.text(xa, 24, "마지막 보관", size=13)
    f.text(xb, 24, "장애", size=13)
    f.text(xc, 24, "복구 완료", size=13)
    for x in (xa, xb, xc):
        ext(f, x, ya + 8, 88)
    dim(f, xa, xb, 82, "RPO")
    dim(f, xb, xc, 82, "RTO")
    f.text((xa + xb) / 2, 102, "데이터 손실", size=12, fill=GREY)
    f.text((xb + xc) / 2, 102, "서비스 중단", size=12, fill=GREY)
    f.save("concept-rpo-rto")


def object_storage():
    f = Fig(W, 190)
    node(f, 8, 80, 78, 44, "백업 도구")
    zone(f, 140, 10, 252, 170, "Ceph")
    node(f, 150, 80, 76, 44, "게이트웨이", "RGW")
    doc(f, 250, 82, 46, 40, "객체")
    flow(f, [(86, 102), (150, 102)])
    f.text(113, 96, "S3 API", size=12)
    flow(f, [(226, 102), (250, 102)])
    for i, y in enumerate((30, 78, 126)):
        cyl(f, 330, y, 54, 40, f"OSD {i + 1}")
        if y == 78:
            flow(f, [(296, 102), (330, 102)])
        else:
            flow(f, [(313, 102), (313, y + 24), (330, y + 24)])
    f.save("concept-object-storage")


def observability():
    f = Fig(820, 196)
    node(f, 40, 30, 90, 124, "서버")
    cyl(f, 220, 28, 100, 48, "지표 저장소")
    cyl(f, 220, 108, 100, 48, "로그 저장소")
    node(f, 380, 30, 90, 44, "규칙 평가")
    node(f, 530, 30, 100, 44, "알림 관리", "묶기 · 억제")
    actor(f, 710, 32, 90, 40, "수신자")
    node(f, 380, 110, 90, 44, "대시보드")
    flow(f, [(130, 52), (220, 52)], "지표", at=(175, 44), dashed=True)
    flow(f, [(130, 132), (220, 132)], "로그", at=(175, 124))
    flow(f, [(320, 44), (380, 44)])
    flow(f, [(470, 52), (530, 52)], "알림", at=(500, 44))
    flow(f, [(630, 52), (710, 52)], "통지", at=(670, 44))
    flow(f, [(320, 62), (350, 62), (350, 122), (380, 122)])
    flow(f, [(320, 140), (380, 140)])
    legend(f, 40, 184, [("solid", "전송 · 조회"), ("dashed", "주기적 수집")])
    f.save("concept-observability")


def rolling_patch():
    f = Fig(W, 198)
    # 서버의 상태: on(요청 받음), drain(비우고 패치), done(패치 마치고 복귀)
    panels = [("a", "평소", ("on", "on")), ("b", "서버 1 패치", ("drain", "on")), ("c", "서버 2 패치", ("done", "drain"))]
    for k, (tag, title, states) in enumerate(panels):
        x0 = 10 + k * 132
        flow(f, [(x0 + 58, 6), (x0 + 58, 28)])
        node(f, x0 + 18, 28, 80, 32, "로드밸런서")
        for j, st in enumerate(states):
            bx = x0 + j * 62
            top = (x0 + 46 + j * 24, 60)
            end = (bx + 27, 96)
            if st == "drain":
                node(f, bx, 96, 54, 44, f"서버 {j + 1}", "패치", dashed=True)
                blocked(f, [top, (top[0] + (end[0] - top[0]) * 0.6, top[1] + (end[1] - top[1]) * 0.6)])
            else:
                node(f, bx, 96, 54, 44, f"서버 {j + 1}", shade=(st == "done"))
                flow(f, [top, end])
        sub(f, x0 + 58, 162, tag, title)
    legend_plus(f, 24, 188, [("solid", "요청"), ("blocked", "차단"), ("shade", "패치 완료"), ("dbox", "비운 서버")])
    f.save("concept-rolling-patch")


FIGS = {"concept-virtualization": virtualization, "concept-iac": iac, "concept-wal-pitr": wal_pitr,
        "concept-rpo-rto": rpo_rto, "concept-object-storage": object_storage,
        "concept-observability": observability, "concept-rolling-patch": rolling_patch}
