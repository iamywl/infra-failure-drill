"""프로젝트 그림 생성기.

흰 바탕에 흰 상자와 검은 선만 쓰는 논문 스타일의 그림을 만든다.
그림의 배치는 이 파일의 코드가 정하고, 그리기와 내보내기는 FigCraft CLI가 맡는다.

    make figures        # .figcraft(편집 가능한 원본), .svg, .png 생성

FigCraft가 없으면 scripts/install-figcraft.sh로 설치한다.

- 그림에는 실제로 구현하고 검증한 내용만 실선으로 그린다. 아직 구성하지 않은 부분은 점선이다.
- .figcraft 파일은 FigCraft 앱에서 열어 손으로 다듬을 수 있다.
  다만 이 스크립트를 다시 실행하면 덮어쓰므로, 남길 수정은 이 파일에 반영한다.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
# 보고서(Word)용 변형: 다른 폴더에 내보내고 글자만 키운다(deliverables/gen_docx.py가 쓴다). 평소에는 쓰지 않는다.
OUT = Path(os.environ.get("TI_FIG_OUT", HERE))
TEXT_SCALE = float(os.environ.get("TI_FIG_TEXT_SCALE", "1"))
# 글자를 키운 판에서 축 끝의 단위가 마지막 눈금 숫자와 붙지 않게 띄우는 거리
UNIT_PAD = 12 if TEXT_SCALE > 1 else 0
REPORTS = HERE.parent / "reports"
CLI = os.environ.get("FIGCRAFT_CLI", str(Path.home() / ".local/opt/figcraft/bin/figcraft-cli"))
FONT = "Noto Sans CJK KR"
INK = "#000000"
SUB = "#333333"
LINE_H = 17
# 글자 상자의 위쪽에서 기준선까지의 거리(글자 크기 대비). 렌더링 결과로 맞춘 값이다.
BASELINE = 1.03


def text_width(s, size):
    """글자 폭을 어림한다. 한글·한자는 정사각형, 나머지는 절반 남짓으로 본다."""
    return sum(size * TEXT_SCALE * (1.0 if ord(c) > 0x2E80 else 0.56) for c in s)


# 논문용 그림(gen_paper_figures.py)을 그릴 때만 켠다. 캡션을 그림 안에 그리지 않고, 파일 이름에서 번호를 뗀다.
PAPER = False
PAPER_NUM = {}  # 그림 이름(번호를 뗀 파일 이름) -> 논문에서의 번호


def ref(stem):
    """논문용 그림 안에서 다른 그림을 가리킬 때 쓴다. 번호는 paper.md에 나온 순서로 정해진다."""
    return f"그림 {PAPER_NUM.get(stem, '?')}"


class Fig:
    """그림 한 장. 좌표는 왼쪽 위가 원점인 픽셀 단위이고, 글자의 y는 기준선이다."""

    def __init__(self, width, height):
        self.w, self.h, self.nodes = width, height, []

    # --- 기본 요소 -------------------------------------------------------
    def text(self, x, y, s, size=12, anchor="middle", weight="normal", fill=INK, fit=None, lift=0.65):
        # fit: 글자를 키울 때 이 너비를 넘지 않는 만큼만 키운다(상자 안의 글)
        if TEXT_SCALE > 1:
            # 키운 글자가 그림 밖으로 나가면 그만큼 덜 키운다
            room = (2 * min(x, self.w - x) if anchor == "middle" else self.w - x) - 8
            fit = min(fit, room) if fit else room
            size *= max(1.0, min(TEXT_SCALE, fit / max(1.0, text_width(s, size) / TEXT_SCALE))) / TEXT_SCALE
        props = {"fontSize": size * TEXT_SCALE, "fontWeight": 700 if weight == "bold" else 400,
                 "fontFamily": FONT, "fill": fill}
        # lift: 키운 만큼을 위로 얼마나 올릴지. 선 위에 얹는 이름표는 전부 위로 올려 선에 닿지 않게 한다
        top = y - size * BASELINE - size * (TEXT_SCALE - 1) * lift
        tw = text_width(s, size)
        # 글자가 차지하는 자리(왼쪽, 위, 너비, 높이). 글자를 키운 판에서 선과 겹친 글자 밑에 흰 바탕을 까는 데 쓴다
        bbox = [x - tw / 2 if anchor == "middle" else x, top + size * TEXT_SCALE * 0.12, tw, size * TEXT_SCALE * 1.2]
        if anchor == "middle":
            half = tw / 2 + 40
            self.nodes.append({"type": "text", "x": x - half, "y": top, "width": 2 * half,
                               "text": s, "props": {**props, "textAlign": "center"}, "_bbox": bbox})
        else:
            self.nodes.append({"type": "text", "x": x, "y": top, "text": s, "props": props, "_bbox": bbox})

    def rect(self, x, y, w, h, dashed=False, sw=1.2, stroke=INK, rx=3, fill="#ffffff"):
        props = {"fill": fill, "stroke": stroke, "strokeWeight": sw, "cornerRadius": rx}
        if dashed:
            props["dashes"] = [6, 4]
        self.nodes.append({"type": "rectangle", "x": x, "y": y, "width": w, "height": h, "props": props})

    def box(self, x, y, w, h, lines, dashed=False, sw=1.2, title=True):
        """흰 상자. 첫 줄은 굵게, 나머지는 작은 글씨로 가운데 정렬한다."""
        self.rect(x, y, w, h, dashed=dashed, sw=sw)
        top = y + h / 2 - len(lines) * LINE_H / 2 + 12.5
        for i, line in enumerate(lines):
            head = title and i == 0
            self.text(x + w / 2, top + i * LINE_H, line,
                      size=13 if head else 11.5,
                      weight="bold" if head else "normal",
                      fill=INK if head else SUB, fit=w - 12)

    def group(self, x, y, w, h, label, dashed=False):
        """여러 상자를 묶는 테두리. 이름은 왼쪽 위에 적는다."""
        self.rect(x, y, w, h, dashed=dashed, sw=1, stroke="#555555", rx=6)
        self.text(x + 12, y + 20, label, size=12.5, anchor="start", weight="bold", fit=w - 20)

    def _path(self, pts, dashed, sw, stroke, arrow):
        props = {"fill": "none", "stroke": stroke, "strokeWeight": sw}
        if dashed:
            props["dashes"] = [5, 4]
        if arrow:
            props["endCap"] = "triangleArrow"
        self.nodes.append({"type": "vector", "points": [[x, y] for x, y in pts], "props": props})

    def line(self, x1, y1, x2, y2, dashed=False, sw=1.2, stroke=INK):
        self._path([(x1, y1), (x2, y2)], dashed, sw, stroke, arrow=False)

    def arrow(self, pts, label=None, dashed=False, label_at=None, sw=1.2):
        """꺾은선 화살표. label_at을 주지 않으면 첫 구간의 가운데에 이름표를 단다."""
        self._path(pts, dashed, sw, INK, arrow=True)
        if label:
            if label_at is None:
                (x1, y1), (x2, y2) = pts[0], pts[1]
                label_at = ((x1 + x2) / 2, (y1 + y2) / 2 - 6)
            # 가로 화살표 위의 이름표는 글자를 키워도 화살표보다 길어지지 않게 한다
            (x1, y1), (x2, y2) = pts[0], pts[1]
            room = 2 * min(label_at[0] - min(x1, x2), max(x1, x2) - label_at[0]) - 14
            self.label(label_at[0], label_at[1], label, fit=room if y1 == y2 and len(pts) == 2 and room > 0 else None)

    def label(self, x, y, s, size=11, fit=None):
        """선 위에 얹는 이름표. 선이 글자를 가리지 않도록 흰 바탕을 깐다."""
        if fit and TEXT_SCALE > 1:
            size *= max(1.0, min(TEXT_SCALE, fit / max(1.0, text_width(s, size) / TEXT_SCALE))) / TEXT_SCALE
        w = text_width(s, size) + 8
        self.nodes.append({"type": "rectangle", "x": x - w / 2, "y": y - size, "width": w, "height": size + 5,
                           "props": {"fill": "#ffffff", "stroke": "none"}})
        self.text(x, y, s, size=size, lift=1.05)

    def dot(self, x, y, r=5, sw=1.5, fill="#ffffff", dashed=False):
        """측정값 하나를 나타내는 원. 기본은 속이 비어 있다."""
        self.rect(x - r, y - r, 2 * r, 2 * r, sw=sw, rx=r, fill=fill, dashed=dashed)

    def cross(self, x, y, r=6):
        """차단·실패 표시."""
        self.line(x - r, y - r, x + r, y + r, sw=2)
        self.line(x - r, y + r, x + r, y - r, sw=2)

    def _layered(self):
        """내보낼 순서. 글자를 키운 판에서는 글자를 선 위로 올리고 밑에 흰 바탕을 깔아, 지나가는 선이 글자를 가리지 않게 한다."""
        clean = lambda n: {k: v for k, v in n.items() if k != "_bbox"}
        if TEXT_SCALE == 1:
            return [clean(n) for n in self.nodes]
        shapes = [n for n in self.nodes if n["type"] != "text"]
        boxes = [n for n in shapes if n["type"] == "rectangle"
                 and (n["props"].get("stroke", INK) != "none" or n["props"].get("fill", "#ffffff").lower() != "#ffffff")]
        backs, texts = [], []
        for n in self.nodes:
            if n["type"] != "text":
                continue
            texts.append(clean(n))
            bx, by, bw, bh = n["_bbox"]
            # 어림한 너비는 실제보다 조금 넓다. 바탕은 글자 몸통만 덮는다(아래로 내려오는 획과 밑의 선은 두고)
            x0, x1, y0, y1 = bx + bw * 0.04, bx + bw * 0.96, by, by + bh * 0.78

            def touches(r):
                rx0, ry0, rx1, ry1 = r["x"], r["y"], r["x"] + r["width"], r["y"] + r["height"]
                apart = x1 < rx0 or rx1 < x0 or y1 < ry0 or ry1 < y0
                inside_white = (rx0 <= x0 and x1 <= rx1 and ry0 <= y0 and y1 <= ry1
                                and r["props"].get("fill", "#ffffff").lower() == "#ffffff")
                return not apart and not inside_white
            # 상자 테두리, 막대, 점에 걸친 글자에는 바탕을 깔지 않는다(그것들이 지워진다). 선만 가린다
            if n["text"].strip() and not any(touches(r) for r in boxes):
                backs.append({"type": "rectangle", "x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0,
                              "props": {"fill": "#ffffff", "stroke": "none"}})
        # 바탕을 모두 깐 다음 글자를 올린다. 바탕이 옆 줄의 글자를 가리지 않는다
        return [clean(n) for n in shapes] + backs + texts

    def caption(self, s):
        if PAPER:
            # 캡션은 본문이 단다. 캡션 자리만큼 캔버스를 줄인다
            self.h -= 30
            return
        self.text(self.w / 2, self.h - 16, s, size=13.5)

    def save(self, name):
        """FigCraft로 그려 .figcraft, .svg, .png를 남긴다. name은 확장자를 뺀 파일 이름으로 쓴다."""
        stem = name.removesuffix(".svg")
        if PAPER:
            stem = re.sub(r"^fig\d+-", "", stem)
        script = [{"command": "node.create", "params": {
            "type": "frame", "name": stem, "x": 0, "y": 0, "width": self.w, "height": self.h,
            "props": {"fill": "#ffffff"}, "children": self._layered()}}]
        source = OUT / f"{stem}.figcraft"
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
            json.dump(script, tmp, ensure_ascii=False)
        try:
            steps = [
                [CLI, "run", tmp.name, "--out", str(source)],
                [CLI, "export", str(source), "-o", str(OUT), "--format", "svg"],
                [CLI, "export", str(source), "-o", str(OUT), "--format", "png", "--scale", "2"],
            ]
            for cmd in steps:
                done = subprocess.run(cmd, capture_output=True, text=True, check=False)
                if done.returncode != 0:
                    sys.exit(f"{stem}: {' '.join(cmd[1:3])} 실패\n{done.stdout}{done.stderr}")
        finally:
            os.unlink(tmp.name)
        print(f"  {stem}")


# ---------------------------------------------------------------------------
def fig1_architecture():
    # 역할 수는 디렉터리 수가 아니라 site.yml이 실제로 쓰는 역할을 센다(쓰이지 않는 역할 디렉터리가 있을 수 있다).
    roles = site_roles()
    n_roles = len({r for _, r in roles})
    n_obs = len({r for play, r in roles if "관측" in play or "수집기" in play})
    if ("로드밸런서", "haproxy") not in roles:
        sys.exit("fig1: site.yml의 로드밸런서 플레이가 haproxy 역할을 쓰지 않는다. 그림을 고쳐야 한다")
    hc = haproxy_check()
    f = Fig(1420, 750)
    f.group(20, 20, 1380, 615, "물리 호스트 1대 · Ubuntu 24.04 · i5-8500(6코어) · RAM 31GB · KVM + libvirt + AppArmor")

    f.group(40, 60, 250, 555, "운영 도구 (호스트에서 실행)")
    f.box(60, 95, 210, 70, ["Makefile", "up · check · smoke · drift · lint"])
    f.box(60, 200, 210, 90, ["Terraform", "libvirt provider", "네트워크 · 디스크 · VM 정의"])
    f.box(60, 325, 210, 90, ["Ansible", f"역할 {n_roles}개 (site.yml)", f"구성 · 백업 · 하드닝 · HAProxy {n_roles - n_obs}개",
                             f"관측 {n_obs}개 (그림 17)"])
    f.box(60, 450, 210, 60, ["Git 저장소", "모든 설정을 코드로 관리"])
    f.box(60, 530, 210, 60, ["트러블슈팅 기록", "docs/troubleshooting/"])
    f.arrow([(165, 165), (165, 200)])
    f.arrow([(165, 290), (165, 325)])

    f.group(320, 60, 1060, 385, "서비스 네트워크 ti-svc · 192.168.80.0/24 · NAT")
    # 사용자 요청은 로드밸런서로 들어와 웹 서버 두 대로 나뉜다(7단계).
    f.text(450, 122, "사용자 요청 HTTP :80", size=12, weight="bold")
    f.arrow([(450, 130), (450, 160)])
    f.box(350, 160, 200, 125, ["ti-lb-1 (.51)", "1 vCPU · 1GB", "HAProxy :80 · roundrobin",
                               f"상태 점검 /healthz {hc['inter']}마다", "패치할 서버를 미리 비움"])
    f.box(610, 100, 230, 105, ["ti-web-1 (.11)", "1 vCPU · 1.5GB", "Nginx → gunicorn/Flask", "주문 API"])
    f.box(610, 225, 230, 105, ["ti-web-2 (.12)", "1 vCPU · 1.5GB", "Nginx → gunicorn/Flask", "주문 API"])
    f.arrow([(550, 200), (610, 152)], label="HTTP", label_at=(578, 164))
    f.arrow([(550, 245), (610, 278)], label="HTTP", label_at=(578, 276))
    f.box(910, 135, 220, 150, ["ti-db-1 (.21)", "2 vCPU · 4GB", "PostgreSQL 16", "데이터 디스크 분리(vdb)", "5432: 웹 서버 2대만 허용"])
    f.arrow([(840, 152), (910, 185)], label="SQL", label_at=(875, 160))
    f.arrow([(840, 278), (910, 235)], label="SQL", label_at=(875, 268))
    f.box(1170, 100, 190, 120, ["ti-backup-1 (.31)", "2 vCPU · 6GB", "Ceph: OSD 3개, 3중 복제", "S3 게이트웨이 :8080"])
    f.arrow([(1130, 160), (1170, 160)], label="백업", label_at=(1150, 150))
    f.box(1170, 240, 190, 105, ["ti-obs-1 (.41)", "2 vCPU · 8GB", "VictoriaMetrics · vmalert", "Alertmanager · OpenSearch", "Grafana"])
    cx = 850
    f.text(cx, 368, "모든 VM 공통(Ansible common · hardening 역할)", size=12, weight="bold")
    f.text(cx, 386, "키 인증 SSH만 허용 · root 로그인 차단 · 방화벽 기본 차단 · 시간 동기화 · 커널 매개변수와 SSH 하드닝 (그림 24)", size=11.5, fill=SUB)
    f.text(cx, 403, "백업: DB는 WAL-G, 모든 VM의 /etc는 Restic으로 ti-backup-1의 S3에 저장 (그림 8)", size=11.5, fill=SUB)
    f.text(cx, 420, "관측: 모든 VM의 지표와 로그(감사 로그 포함)를 ti-obs-1이 모으고 알림 규칙을 평가 (그림 17)", size=11.5, fill=SUB)
    f.text(cx, 437, "고정 IP: VM마다 MAC을 고정하고 cloud-init이 그 NIC에 주소를 설정", size=11.5, fill=SUB)

    f.group(320, 465, 1060, 150, "복구 검증 네트워크 ti-restore · 192.168.81.0/24 · 격리(외부 라우팅 없음)")
    f.box(350, 505, 320, 90, ["복구 검증용 VM (ti-restore-*)", "최신 백업을 복원해 6개 항목을 검증 (그림 12)", "필요할 때만 생성하고 검증 뒤 삭제"])
    f.text(1020, 545, "복원한 DB가 운영 대역에 접속하는 사고를", size=11.5, fill=SUB)
    f.text(1020, 563, "막기 위해 네트워크를 분리", size=11.5, fill=SUB)

    f.arrow([(270, 245), (320, 245)], label="생성", label_at=(295, 236))
    f.arrow([(270, 370), (320, 370)], label="SSH 구성", label_at=(295, 361))

    # 야간 타이머는 호스트의 실제 상태를 조회해 적는다(유닛 파일이 있다고 설치된 것은 아니다).
    drift_timer = "야간 타이머도 매일 돌린다" if user_timer("ti-drift-check.timer")[0] else "사람이 실행한다(야간 타이머는 설치 전"
    drift_timer += ", 그림 25)." if drift_timer.endswith("설치 전") else "(그림 25)."
    f.text(710, 660, f"드리프트 점검: make drift가 Ansible 점검 모드로 VM의 실제 설정을 코드와 대조한다. {drift_timer}", size=11.5, fill=SUB)
    f.text(710, 680, "롤링 패치: rolling-patch.yml이 웹 서버를 한 대씩 로드밸런서에서 비우고 패치·재부팅한 뒤 확인하고 되돌린다(그림 27, 28).", size=11.5, fill=SUB)
    f.text(710, 702, "모든 상자는 구현하고 동작을 확인한 부분이다. 확인한 내용은 각 단계 문서의 검증 절에 있다.", size=12)
    f.caption("그림 1. 전체 구조: 호스트 1대 위에 코드로 정의한 VM 6대와 네트워크 2개")
    f.save("fig1-architecture.svg")


def fig2_pipeline():
    f = Fig(1260, 580)
    f.text(630, 28, "make up 한 번으로 ①부터 ⑤까지 순서대로 실행된다", size=13.5, weight="bold")
    cols = [
        ("① 호스트 준비 · host-setup.sh", [
            ["클라우드 이미지 받기", "SHA256 검증"],
            ["VM 접속용 SSH 키 생성"],
            ["AppArmor 규칙 추가", "풀 경로만 허용"],
        ]),
        ("② Terraform", [
            ["스토리지 풀 · 네트워크 2개"],
            ["기본 이미지 등록"],
            ["VM 디스크(얇은 복제)", "cloud-init ISO"],
            ["VM 6대 시작"],
            ["Ansible 인벤토리 생성"],
        ]),
        ("③ cloud-init (VM 내부)", [
            ["호스트 이름 · 고정 IP"],
            ["ops 계정과 SSH 키", "비밀번호 로그인 차단"],
            ["python3 설치"],
        ]),
        ("④ Ansible (1·2단계 역할 7개)", [
            ["common", "SSH 보안 · 방화벽 · 시간"],
            ["ceph", "OSD 3개 · S3 계정과 버킷"],
            ["postgresql", "디스크 · 설치 · 계정 · 스키마"],
            ["walg", "WAL 보관 · 백업 타이머"],
            ["app", "주문 API를 systemd 서비스로"],
            ["nginx", "프록시 설정 · 문법 검사"],
            ["restic", "설정 파일 백업 타이머"],
        ]),
        ("⑤ 동작 확인 · smoke-test.sh", [
            ["웹 서버 2대 상태 점검"],
            ["한 서버에 쓰고", "다른 서버에서 읽기"],
            ["잘못된 입력은 400"],
            ["DB 포트 차단 확인"],
        ]),
    ]
    cw, gap, top, ch = 228, 22, 50, 390
    for i, (label, boxes) in enumerate(cols):
        x = 20 + i * (cw + gap)
        f.group(x, top, cw, ch, label)
        y = top + 40
        # 역할이 많은 Ansible 열만 상자를 조금 낮게 쌓는다.
        bh, step = (42, 49) if i == 3 else (48, 62)
        for lines in boxes:
            f.box(x + 14, y, cw - 28, bh, lines, title=(i == 3))
            y += step
        if i < len(cols) - 1:
            f.arrow([(x + cw, top + ch / 2), (x + cw + gap, top + ch / 2)])

    f.box(60, 462, 360, 50, ["make check", "다시 실행해 모든 VM이 changed=0 인지 확인(멱등성)"])
    f.box(450, 462, 400, 50, ["make lint", "terraform · yamllint · ansible-lint · shellcheck"])
    f.box(880, 462, 320, 50, ["make down", "VM · 디스크 · 네트워크 전부 삭제"])
    f.caption("그림 2. 구축 순서: 빈 호스트에서 서비스 확인까지 사람이 손대는 단계가 없다")
    f.save("fig2-provisioning-pipeline.svg")


def fig3_sequence():
    hc = haproxy_check()
    f = Fig(1300, 680)
    xs = [110, 370, 640, 910, 1180]
    names = [["사용자", "curl"], ["HAProxy", "ti-lb-1 :80"], ["Nginx", "ti-web-1 또는 ti-web-2 :80"],
             ["Flask 앱", "gunicorn 127.0.0.1:8000"], ["PostgreSQL", "ti-db-1 :5432"]]
    for x, lines in zip(xs, names):
        f.line(x, 70, x, 590, dashed=True, sw=1, stroke="#777")
        f.box(x - 100, 20, 200, 50, lines)

    def msg(a, b, y, s, ret=False):
        pad = 4 if xs[a] < xs[b] else -4
        f.arrow([(xs[a] + pad, y), (xs[b] - pad, y)], dashed=ret, label=s, label_at=((xs[a] + xs[b]) / 2, y - 7))

    def note(x, y, s):
        w = min(text_width(s, 11.5) + 20, 2 * min(x, f.w - x) - 6)
        f.rect(x - w / 2, y - 14 - 10 * (TEXT_SCALE - 1), w, 24 + 24 * (TEXT_SCALE - 1))
        f.text(x, y + 3, s, size=11.5, fill=SUB, fit=w - 14)

    def section(y, s):
        f.nodes.append({"type": "rectangle", "x": 20, "y": y - 14 - 6 * (TEXT_SCALE - 1), "width": text_width(s, 12.5) + 12, "height": 20 + 8 * (TEXT_SCALE - 1),
                        "props": {"fill": "#ffffff", "stroke": "none"}})
        f.text(24, y, s, size=12.5, anchor="start", weight="bold")

    section(100, "(가) 정상: 주문 생성")
    msg(0, 1, 130, "POST /orders {item, qty}")
    msg(1, 2, 165, "정상인 서버로 · roundrobin")
    msg(2, 3, 165, "proxy_pass")
    note(xs[3], 200, "입력 검증 · 행 체크섬 계산")
    msg(3, 4, 245, "INSERT … RETURNING id")
    msg(4, 3, 280, "id, created_at", ret=True)
    msg(3, 2, 315, "201", ret=True)
    msg(2, 1, 315, "201", ret=True)
    msg(1, 0, 315, "201 {id, host}", ret=True)

    f.line(20, 345, 1280, 345, sw=1, stroke="#555")
    section(372, "(나) 장애: PostgreSQL을 직접 중지한 뒤의 상태 점검")
    msg(1, 2, 400, f"GET /healthz · {hc['inter']}마다")
    msg(2, 3, 435, "proxy_pass")
    f.arrow([(xs[3] + 4, 470), (xs[4] - 16, 470)], label="SELECT 1 (연결 제한 3초)", label_at=((xs[3] + xs[4]) / 2, 463))
    f.cross(xs[4], 470)
    note(xs[3], 505, "예외 처리 · 오류 로그 기록")
    msg(3, 2, 550, "503", ret=True)
    msg(2, 1, 550, "503 {status: unhealthy, reason: db}", ret=True)
    note(xs[1], 580, f"{hc['fall']}번 이어서 실패하면 그 서버를 뺀다")

    f.text(650, 614, "Nginx와 앱 프로세스는 살아 있지만, 상태 점검이 DB까지 확인하므로 장애로 판정된다. 로드밸런서도 같은 /healthz로 서버를 넣고 뺀다"
           f"({hc['rise']}번 성공하면 복귀).", size=12, fill=SUB)
    f.text(650, 634, "(나)의 503은 1단계에서 웹 서버에 직접 요청해 확인한 응답이다. DB가 멈춰 두 서버가 함께 빠졌을 때 로드밸런서가 사용자에게 돌려주는 응답은 확인하지 않았다.",
           size=11.5, fill=SUB)
    f.caption("그림 3. 요청 처리 순서: 로드밸런서를 거친 주문 생성과 DB 중단 시의 상태 점검 (점선 화살표는 응답)")
    f.save("fig3-request-sequence.svg")


def fig4_troubleshooting():
    f = Fig(1220, 720)
    f.box(260, 20, 700, 62, ["현상: terraform apply에서 VM 5대가 모두 시작에 실패",
                              "Could not open '…/ti-base-noble.qcow2': Permission denied"])
    f.arrow([(610, 82), (610, 105), (160, 105), (160, 130)])

    hyps = [
        (["가설 1. 파일 권한 문제", "확인: ls -la, namei -l", "qemu 계정으로 직접 읽어 봄", "결과: 정상적으로 읽힘", "→ 기각"], 1.2),
        (["가설 2. 동시 시작 경합", "확인: 한 대만 virsh start", "결과: 똑같이 실패", "→ 기각"], 1.2),
        (["가설 3. AppArmor 차단", "확인: dmesg, journalctl 검색", "결과: 차단 로그가 없음", "→ 판단 보류"], 1.2),
        (["프로필 내용을 직접 확인", "virt-aa-helper 모의 실행", "결과: 허용 목록에 seed.iso만 있고", "디스크 이미지가 빠져 있음", "→ 원인 확정"], 2.4),
    ]
    for i, (lines, sw) in enumerate(hyps):
        x = 30 + i * 296
        f.box(x, 130, 268, 150, lines, sw=sw)
        if i < 3:
            f.arrow([(x + 268, 205), (x + 296, 205)])

    f.arrow([(1052, 280), (1052, 305), (610, 305), (610, 330)])
    f.box(170, 330, 880, 78, ["원인",
                               "Terraform provider는 디스크를 풀/볼륨 이름으로 정의한다(type='volume').",
                               "AppArmor 프로필 생성기가 이를 파일 경로로 풀어내지 못해, 디스크가 VM의 허용 목록에서 빠졌다."])
    # 원인에서 세 가지 해결 방안으로 갈라진다.
    f.line(610, 408, 610, 428)
    f.line(215, 428, 1005, 428)
    for x in (215, 610, 1005):
        f.arrow([(x, 428), (x, 450)])

    f.box(30, 450, 370, 110, ["선택: 풀 디렉터리만 허용", "AppArmor 로컬 규칙에 한 줄 추가",
                               "/var/lib/libvirt/images/ti/** rwk,", "AppArmor와 다른 VM의 격리는 그대로"], sw=2.4)
    f.box(425, 450, 370, 110, ["택하지 않음: security_driver = none", "검색하면 가장 많이 나오는 해결책",
                                "모든 VM의 격리가 꺼진다"], dashed=True)
    f.box(820, 450, 370, 110, ["택하지 않음: XSLT로 정의 변환", "provider 내부 동작에 의존하는 우회",
                                "유지보수가 어렵다"], dashed=True)

    f.arrow([(215, 560), (215, 585), (610, 585), (610, 605)])
    f.box(170, 605, 880, 56, ["재발 방지", "규칙 추가를 host-setup.sh에 넣어 make infra가 자동 실행 · 전체를 지우고 다시 만들어 확인"])
    f.caption("그림 4. 문제 해결 과정: 가설을 하나씩 실험으로 지우고, 보안 기능을 끄지 않는 해결책을 선택 (굵은 선: 결정적 확인과 선택한 방법)")
    f.save("fig4-troubleshooting-apparmor.svg")


def fig5_failure_timeline():
    f = Fig(1140, 560)
    axis_y = 250
    xs = [130, 350, 570, 790, 1010]
    f.arrow([(60, axis_y), (1100, axis_y)], sw=1.5)
    f.text(1100, axis_y + 22, "시간", size=11.5, fill=SUB)

    events = [
        ("16:31:31", ["① 장애 주입", "systemctl stop postgresql", "ti-db-1에서 직접 실행"], True),
        ("시각 미기록", ["② 감지", "make smoke: 3개 항목 실패", "/healthz → 503, reason=db"], False),
        ("16:32:13", ["③ 복구 실행", "make config", "(ansible-playbook site.yml)"], True),
        ("16:32:28", ["④ 상태 수렴", "선언: PostgreSQL은 실행 중", "실제와 달라 Ansible이 재시작"], False),
        ("시각 미기록", ["⑤ 확인", "make smoke", "6개 항목 전부 통과"], True),
    ]
    for x, (when, lines, above) in zip(xs, events):
        f.line(x, axis_y - 6, x, axis_y + 6, sw=1.5)
        if above:
            f.box(x - 105, 95, 210, 90, lines)
            f.line(x, 185, x, axis_y - 6, sw=1)
            f.text(x, axis_y + 24, when, size=11.5, weight="bold")
        else:
            f.box(x - 105, 315, 210, 90, lines)
            f.line(x, axis_y + 6, x, 315, sw=1)
            f.text(x, axis_y - 14, when, size=11.5, weight="bold")

    by = 445
    f.line(xs[0], by, xs[3], by, sw=2.4)
    f.line(xs[0], by - 8, xs[0], by + 8, sw=2.4)
    f.line(xs[3], by - 8, xs[3], by + 8, sw=2.4)
    f.label((xs[0] + xs[3]) / 2, by + 4, "DB 중단 구간 57초 (16:31:31 → 16:32:28)", size=12.5)

    f.text(570, 488, "장애 중에도 통과한 항목: 입력 검증(400)과 DB 포트 차단. 둘 다 DB에 닿기 전에 판정된다.", size=12, fill=SUB)
    f.text(570, 508, "눈금 간격은 실제 시간 비율이 아니다. 시각은 ti-db-1의 systemd 기록과 Ansible 출력에서 가져왔다.", size=11.5, fill=SUB)
    f.caption("그림 5. 장애 주입 실습: DB를 멈춘 뒤 감지하고, 선언된 상태로 되돌린 과정")
    f.save("fig5-failure-timeline.svg")


def fig6_access_control():
    mport = group_var("haproxy_metrics_port")
    cfg = "ansible/roles/haproxy/templates/haproxy.cfg.j2"
    sock, sock_mode = setting(cfg, r"stats socket (\S+) mode (\d+)"), setting(cfg, r"stats socket \S+ mode (\d+)")
    f = Fig(1460, 700)
    f.box(40, 70, 190, 70, ["외부 네트워크", "192.168.0.0/24 등"])
    f.box(40, 250, 190, 90, ["호스트", "192.168.80.1", "Ansible · curl"])
    f.box(90, 453, 140, 60, ["관측 서버", "ti-obs-1 (.41)"])

    f.group(340, 50, 300, 510, "로드밸런서 (ti-lb-1) · 7단계")
    f.box(365, 90, 250, 62, ["방화벽: 22, 80은 서비스 대역", f"{mport}은 관측 서버의 IP만 허용"])
    f.box(365, 180, 250, 56, ["HAProxy :80"])
    f.box(365, 262, 250, 60, ["sshd :22", "웹 서버와 같은 설정"])
    f.box(365, 346, 250, 76, ["HAProxy 관리 소켓", f"{sock} · mode {sock_mode}", "서버 비우기 · 복귀 · 상태 조회"])
    f.box(365, 446, 250, 76, [f"HAProxy 지표 :{mport}", "/metrics (Prometheus 형식)", "관측 서버만 수집한다"])
    f.arrow([(490, 322), (490, 346)], label="Ansible이 socat으로", label_at=(558 + UNIT_PAD, 338))

    f.group(730, 50, 300, 510, "웹 서버 (ti-web-1, ti-web-2)")
    f.box(755, 90, 250, 62, ["방화벽: 22, 80만 허용", "서비스 대역에서 오는 연결만"])
    f.box(755, 185, 250, 56, ["Nginx :80"])
    f.box(755, 285, 250, 66, ["gunicorn / Flask", "127.0.0.1:8000 에만 바인딩"])
    f.box(755, 408, 250, 94, ["sshd :22", "키 인증만 · root 로그인 차단", "ops 계정만 허용", "포트 · 에이전트 전달 금지 (6단계)"])

    f.group(1140, 50, 280, 510, "DB 서버 (ti-db-1)")
    f.box(1165, 90, 230, 62, ["방화벽: 5432는", "웹 서버 2대의 IP만 허용"])
    f.box(1165, 250, 230, 100, ["PostgreSQL :5432", "pg_hba: orders DB,", "tiapp 계정, 서비스 대역,", "scram-sha-256 인증"])
    f.box(1165, 408, 230, 94, ["sshd :22", "웹 서버와 같은 설정"])

    f.arrow([(230, 105), (322, 105)], dashed=True, label="직접 접근 불가(NAT)", label_at=(283, 62))
    f.cross(331, 105)
    f.arrow([(230, 272), (365, 208)], label="HTTP 80", label_at=(290, 226))
    f.arrow([(230, 305), (365, 292)], label="SSH 22", label_at=(298, 318))
    f.arrow([(230, 483), (365, 483)], label=f":{mport}", label_at=(297, 476))
    f.arrow([(615, 208), (755, 213)], label="HTTP 80", label_at=(685, 190))
    f.text(685, 232, "요청 · 상태 점검", size=11, fill=SUB)
    f.arrow([(880, 241), (880, 285)], label="내부 프록시", label_at=(938, 268))
    f.arrow([(1005, 318), (1165, 300)], label="5432", label_at=(1085, 300))
    f.arrow([(60, 340), (60, 605), (1280, 605), (1280, 572)], dashed=True,
            label="호스트 → 5432 차단 (smoke-test가 매번 확인)", label_at=(670, 599))
    f.cross(1280, 564)

    f.text(730, 642, "웹 서버의 80과 모든 VM의 22는 서비스 대역 전체에 열려 있어, 호스트에서 로드밸런서를 거치지 않고도 닿는다"
           "(Ansible과 smoke-test의 서버별 점검이 이 길을 쓴다. 화살표는 생략).", size=11.5, fill=SUB)
    f.caption("그림 6. 접근 통제: 필요한 경로만 열고 나머지는 막는다 (실선: 허용, 점선과 ✕: 차단)")
    f.save("fig6-access-control.svg")


def fig7_storage():
    f = Fig(1260, 600)
    f.group(20, 20, 1220, 440, "스토리지 풀 ti-pool · /var/lib/libvirt/images/ti  (AppArmor: QEMU에 이 경로만 허용)")
    f.box(455, 60, 350, 70, ["기본 이미지 (공유 원본)", "Ubuntu 24.04 클라우드 이미지 · SHA256 검증"])

    roots = [("ti-web-1", "10GB"), ("ti-web-2", "10GB"), ("ti-db-1", "10GB"), ("ti-backup-1", "20GB"), ("ti-obs-1", "40GB"),
             ("ti-lb-1", "10GB")]
    bw, gap, y = 188, 12, 215
    for i, (name, size) in enumerate(roots):
        x = 36 + i * (bw + gap)
        f.box(x, y, bw, 76, [f"{name} OS 디스크", f"최대 {size}", "변경분만 저장하는 얇은 복제"])
        cx = x + bw / 2
        f.arrow([(cx, y), (cx, 172), (630, 172), (630, 130)])
    f.label(900, 160, "backing file 참조")

    dbx = 36 + 2 * (bw + gap)
    bkx = 36 + 3 * (bw + gap)
    f.box(dbx, 345, bw, 76, ["데이터 디스크 20GB", "/dev/vdb (ext4)", "/var/lib/postgresql"])
    f.line(dbx + bw / 2, 291, dbx + bw / 2, 345)
    f.box(bkx, 345, bw, 76, ["OSD 디스크 15GB × 3", "/dev/vdb, vdc, vdd", "Ceph가 직접 사용 · 3중 복제"])
    f.line(bkx + bw / 2, 291, bkx + bw / 2, 345)
    f.text(160, 375, "VM마다 cloud-init", size=11.5, fill=SUB)
    f.text(160, 393, "seed ISO가 1개씩 있다", size=11.5, fill=SUB)

    f.text(630, 492, "얇은 복제: VM 6대가 원본 하나를 함께 읽고 각자 바뀐 부분만 저장하므로, 생성이 빠르고 공간을 적게 쓴다.", size=12, fill=SUB)
    f.text(630, 514, "데이터 디스크를 분리한 이유: OS는 살려 둔 채 데이터 디스크만 손상시키는 장애를 주입하고 복구를 검증하기 위해서다.", size=12, fill=SUB)
    f.text(630, 536, "그림 4의 문제는 QEMU가 이 공유 원본을 열 때 발생했다.", size=12, fill=SUB)
    f.caption("그림 7. 디스크 구성: 공유 원본과 VM별 얇은 복제, 분리된 데이터 디스크")
    f.save("fig7-storage-layout.svg")


# ---------------------------------------------------------------------------
# 2단계: 백업
# ---------------------------------------------------------------------------
def fig8_backup_flow():
    f = Fig(1240, 720)
    f.group(20, 40, 330, 300, "ti-db-1 · DB 백업")
    f.box(40, 80, 290, 56, ["PostgreSQL 16", "데이터 파일 · WAL"])
    f.arrow([(185, 136), (185, 190)], label="archive_command · 최소 10초마다", label_at=(185, 168))
    f.box(40, 190, 290, 70, ["WAL-G", "압축 → 암호화", "wal-push · backup-push(전체/변경분)"])
    f.box(40, 282, 290, 40, ["결과 파일 pg-backup-*.json"], title=False)

    f.group(20, 370, 330, 250, "모든 VM (6대) · 설정 파일 백업")
    f.box(40, 410, 290, 56, ["/etc", "다른 VM이 읽으면 안 되는 비밀 파일은 제외"])
    f.arrow([(185, 466), (185, 500)])
    f.box(40, 500, 290, 60, ["Restic", "중복 제거 → 암호화 · 스냅샷"])
    f.box(40, 572, 290, 36, ["결과 파일 file-backup.json"], title=False)

    f.group(480, 40, 740, 580, "ti-backup-1 · Ceph (MicroCeph, 단일 VM)")
    f.box(510, 90, 180, 500, ["S3 게이트웨이", "RGW :8080", "계정별 키 인증", "방화벽: 서비스", "대역만 허용"])
    f.box(720, 130, 200, 90, ["버킷 pg-backups", "소유: walg 계정", "전체·변경분 백업, WAL"])
    f.box(720, 460, 200, 90, ["버킷 file-backups", "소유: restic 계정", "VM 6대의 스냅샷"])
    f.text(820, 318, "서로의 버킷을", size=11.5, fill=SUB)
    f.text(820, 336, "읽기 · 쓰기 · 목록 조회", size=11.5, fill=SUB)
    f.text(820, 354, "→ AccessDenied (확인함)", size=11.5, fill=SUB)
    f.cross(820, 290)

    f.group(950, 90, 250, 500, "복제 풀 · size 3, min_size 2")
    for i, dev in enumerate(("vdb", "vdc", "vdd")):
        f.box(970, 135 + i * 105, 210, 80, [f"osd.{i + 1}", f"/dev/{dev} · 15GB", "객체 사본 1개"])
    f.text(1075, 470, "객체마다 사본 3개를", size=11.5, fill=SUB)
    f.text(1075, 488, "서로 다른 OSD에 저장", size=11.5, fill=SUB)
    f.text(1075, 520, "장애 단위: OSD", size=11.5, fill=SUB)
    f.text(1075, 538, "(노드가 1대일 때의 규칙)", size=11.5, fill=SUB)
    f.text(1075, 570, "OSD 1개를 내린 채 백업·복원 확인(3단계)", size=11.5, fill=SUB, fit=236)

    f.arrow([(330, 225), (510, 225)], label="S3 · walg 키", label_at=(420, 216))
    f.arrow([(330, 530), (510, 530)], label="S3 · restic 키", label_at=(420, 521))
    f.arrow([(690, 175), (720, 175)])
    f.arrow([(690, 505), (720, 505)])
    f.arrow([(920, 175), (950, 175)])
    f.arrow([(920, 505), (950, 505)])

    f.text(620, 650, "두 도구 모두 VM에서 암호화한 뒤 보내므로 저장소에는 암호문만 있다. 키는 ansible/.secrets/ 에만 있고, 잃으면 복구할 수 없다.", size=12, fill=SUB)
    f.text(620, 672, "남은 한계: S3 구간은 TLS 없는 HTTP · 백업 사본은 Ceph 한 곳 · VM이 통째로 죽으면 OSD 3개가 함께 죽는다.", size=12, fill=SUB)
    f.caption("그림 8. 백업 데이터 흐름: 용도별로 나눈 S3 계정과 3중 복제 저장소")
    f.save("fig8-backup-flow.svg")


def fig9_backup_schedule():
    f = Fig(1220, 560)
    x0, per_h = 230, 39

    def hx(hour):
        return x0 + hour * per_h

    rows = [
        (110, "WAL 보관", "가장 오래된 전체 백업 이후분 보관"),
        (185, "DB 전체 백업", "7개 보관"),
        (260, "DB 변경분 백업", "전체 백업과 함께 삭제"),
        (335, "설정 파일 백업 (VM 6대)", "일간 7개 · 주간 4개 보관"),
        (410, "저장소 정리 · 무결성 검사", "일요일만"),
    ]
    for y, name, keep in rows:
        f.text(20, y + 2, name, size=12.5, anchor="start", weight="bold")
        f.text(20, y + 20, keep, size=11, anchor="start", fill=SUB)
        f.line(x0, y + 5, hx(24), y + 5, sw=0.6, stroke="#bbbbbb")

    def mark(hour, y, s, dashed=False):
        f.rect(hx(hour) - 6, y - 8, 12, 26, dashed=dashed)
        f.text(hx(hour) + 12, y + 10, s, size=11.5, anchor="start")

    f.rect(x0, 100 - 3, 24 * per_h, 26)
    f.text(x0 + 12 * per_h, 115, "계속 실행 · 변경이 있으면 최소 10초마다 내보냄 (RPO 목표 10초)", size=11.5)
    mark(2, 185, "02:00")
    for hour in (8, 14, 20):
        mark(hour, 260, f"{hour:02d}:00")
    mark(3, 335, "03:00 (최대 10분 분산)")
    mark(4, 410, "04:00", dashed=True)

    ay = 465
    f.line(x0, ay, hx(24), ay, sw=1.5)
    for hour in range(0, 25, 2):
        f.line(hx(hour), ay - 5, hx(hour), ay + 5, sw=1.2)
        f.text(hx(hour), ay + 22, f"{hour:02d}", size=11.5)
    f.text(hx(24) + 24, ay + 22, "시", size=11.5, fill=SUB)

    f.text(610, 512, "systemd 타이머로 실행한다. 예정 시각에 VM이 꺼져 있었으면 켜진 뒤 바로 실행한다. 정리·검사는 저장소를 독점으로 잠그므로 백업과 겹치지 않게 뒀다.", size=11.5, fill=SUB)
    f.caption("그림 9. 하루 백업 일정과 보관 정책 (점선: 매일이 아닌 작업)")
    f.save("fig9-backup-schedule.svg")


def fig10_backup_sequence():
    f = Fig(1180, 760)
    xs = [110, 350, 600, 840, 1070]
    names = [["systemd 타이머", "ti-pg-backup-full.timer"], ["백업 스크립트", "ti-pg-backup (postgres 계정)"],
             ["WAL-G", "backup-push · delete"], ["PostgreSQL", "ti-db-1"], ["Ceph S3", "버킷 pg-backups"]]
    for x, lines in zip(xs, names):
        f.line(x, 70, x, 690, dashed=True, sw=1, stroke="#777777")
        f.box(x - 105, 20, 210, 50, lines)

    def msg(a, b, y, s, ret=False):
        pad = 4 if xs[a] < xs[b] else -4
        f.arrow([(xs[a] + pad, y), (xs[b] - pad, y)], dashed=ret, label=s, label_at=((xs[a] + xs[b]) / 2, y - 7))

    def note(x, y, s):
        w = min(text_width(s, 11.5) + 20, 2 * min(x, f.w - x) - 6)
        f.rect(x - w / 2, y - 14 - 10 * (TEXT_SCALE - 1), w, 24 + 24 * (TEXT_SCALE - 1))
        f.text(x, y + 3, s, size=11.5, fill=SUB, fit=w - 14)

    def section(y, s):
        f.nodes.append({"type": "rectangle", "x": 20, "y": y - 14 - 6 * (TEXT_SCALE - 1), "width": text_width(s, 12.5) + 12, "height": 20 + 8 * (TEXT_SCALE - 1),
                        "props": {"fill": "#ffffff", "stroke": "none"}})
        f.text(24, y, s, size=12.5, anchor="start", weight="bold")

    section(100, "(가) 성공: 실행해서 확인한 흐름")
    msg(0, 1, 130, "02:00 시작")
    msg(1, 2, 165, "backup-push --full")
    msg(2, 3, 200, "백업 시작 · 데이터 파일 읽기")
    msg(2, 4, 240, "압축 · 암호화해 올리기")
    msg(4, 2, 275, "저장 완료", ret=True)
    msg(2, 1, 310, "종료 코드 0", ret=True)
    msg(1, 2, 350, "delete retain FULL 7 (성공했을 때만)")
    msg(2, 4, 385, "보관 기간이 지난 백업과 WAL 삭제")
    note(xs[1], 425, "결과 파일 기록: 종류 · 소요 시간 · 종료 코드 · 최신 백업")
    msg(1, 0, 465, "성공", ret=True)

    f.line(20, 495, 1160, 495, sw=1, stroke="#555555")
    section(522, "(나) 실패: 저장소 연결을 막고 확인한 흐름 (3단계)")
    msg(1, 2, 555, "timeout 300초 · backup-push")
    msg(2, 4, 580, "닿지 않음 → 오류 없이 계속 재시도", ret=False)
    msg(2, 1, 612, "300초 뒤 강제 종료 · 종료 코드 124", ret=True)
    note(xs[1] + 60, 646, "삭제를 건너뜀 · 결과 파일에 exit_code 124를 기록")
    msg(1, 0, 682, "실패 → systemd가 failed로 표시", ret=True)

    f.text(590, 716, "제한 시간이 없던 처음 설계에서는 10분 넘게 멈춘 채 실패가 기록되지 않았다(트러블슈팅 006). 실패한 날에는 오래된 백업을 지우지 않는다.", size=12, fill=SUB)
    f.caption("그림 10. DB 백업 한 번의 실행 순서 (점선 화살표는 응답)")
    f.save("fig10-backup-sequence.svg")


def fig11_storage_decision():
    f = Fig(1220, 760)
    f.box(260, 20, 700, 62, ["현상: 계획한 저장소 MinIO의 다운로드 서버가 410 Gone",
                              "안내문: 커뮤니티판 보관 처리 · 보안 업데이트 없음 · 배포 파일 제공 중단"])
    f.line(610, 82, 610, 100)
    f.line(215, 100, 1005, 100)
    checks = [["클라이언트(mc)도 받을 수 있는가", "같은 410 Gone"],
              ["Ubuntu 저장소에 패키지가 있는가", "없음"],
              ["WAL-G에도 영향이 있는가", "없음 · v3.0.10과 체크섬 정상"]]
    for i, lines in enumerate(checks):
        x = 30 + i * 395
        f.arrow([(x + 185, 100), (x + 185, 120)])
        f.box(x, 120, 370, 76, lines)
        f.line(x + 185, 196, x + 185, 216)
    f.line(215, 216, 1005, 216)
    f.arrow([(610, 216), (610, 240)])

    f.box(170, 240, 880, 62, ["판단", "받을 수 없다는 것보다, 보안 업데이트가 끊긴 소프트웨어를 백업 저장소로 둘 수 없다는 점이 결정적"])
    f.line(610, 302, 610, 322)
    f.line(215, 322, 1005, 322)
    options = [(["검토: Garage", "프로세스 1개, 가볍다", "버전 관리 · 객체 잠금이 없다"], True, 1.2),
               (["검토: SeaweedFS", "S3 기능 범위가 넓다", "볼륨 크기 · 메타데이터 관리가 필요"], True, 1.2),
               (["선택: Ceph RGW", "오픈소스 프라이빗 클라우드의 사실상 표준", "단점: 무겁다 · 단일 노드는 복제를 못 보여줌"], False, 2.4)]
    for i, (lines, dashed, sw) in enumerate(options):
        x = 30 + i * 395
        f.arrow([(x + 185, 322), (x + 185, 344)])
        f.box(x, 344, 370, 96, lines, dashed=dashed, sw=sw)

    f.text(610, 474, "선택한 방안의 단점을 구성으로 줄임", size=12.5, weight="bold")
    f.line(1005, 440, 1005, 490)
    f.line(215, 490, 1005, 490)
    fixes = [["무겁다", "MicroCeph 사용 · VM 메모리 6GB", "OSD 메모리 목표 4GB → 1GB"],
             ["복제를 못 보여준다", "디스크 3개로 OSD 3개 구성", "장애 단위가 OSD인 규칙으로 3중 복제"],
             ["예고 없이 업데이트된다", "snap refresh --hold", "업그레이드는 계획해서 수행"]]
    for i, lines in enumerate(fixes):
        x = 30 + i * 395
        f.arrow([(x + 185, 490), (x + 185, 510)])
        f.box(x, 510, 370, 90, lines)
        f.line(x + 185, 600, x + 185, 620)
    f.line(215, 620, 1005, 620)
    f.arrow([(610, 620), (610, 642)])
    f.box(170, 642, 880, 62, ["결과 (직접 확인)", "HEALTH_OK · 풀 6개 모두 3중 복제 · 계정 간 버킷 접근 거부 · S3 API를 유지해 WAL-G와 Restic 설계는 그대로"])
    f.caption("그림 11. 도구 교체 과정: 유지보수가 끊긴 저장소를 발견하고 대안을 골라 단점을 보완 (점선: 검토했지만 택하지 않음)")
    f.save("fig11-storage-decision.svg")


# ---------------------------------------------------------------------------
# 3단계: 복구 검증과 장애 주입
# ---------------------------------------------------------------------------
# 그림에 넣는 측정값은 손으로 옮겨 적지 않고 결과 파일에서 읽는다.
PERIOD_SECONDS = {"1min": 60, "10s": 10}


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def chaos_runs():
    """장애 주입 실행의 result.json을 실행 순서대로 읽는다. 실패해서 결과가 없는 실행은 빠진다."""
    return [load_json(p) for p in sorted((REPORTS / "chaos").glob("*/result.json"))]


def chaos_run(run_id):
    found = [r for r in chaos_runs() if r["run_id"] == run_id]
    if len(found) != 1:
        sys.exit(f"장애 주입 실행 {run_id}의 result.json을 찾지 못했다")
    return found[0]


def plain_disk_loss(period):
    """조건이 붙지 않은 disk-loss 실행 중 WAL 보관 주기가 period인 것."""
    return [r for r in chaos_runs()
            if r["scenario"] == "disk-loss" and not r.get("condition") and r.get("archive_timeout") == period]


def restore_verify_runs():
    return [load_json(p) for p in sorted((REPORTS / "restore-verify").glob("2*.json"))]


def failed_checks(run):
    return [c["name"] for c in run["checks"] if str(c["expected"]) != str(c["actual"])]


def fig12_restore_pipeline():
    runs = restore_verify_runs()
    normal = [r for r in runs if not r.get("injected_fault") and not failed_checks(r)]
    tampered = [r for r in runs if r.get("injected_fault") == "tamper_row"]
    if not normal:
        sys.exit("fig12: 통과한 복구 검증 결과 파일이 없다")
    last = normal[-1]
    if len(last["checks"]) != 6:
        sys.exit("fig12: 검증 항목이 6개가 아니다. 그림의 항목 상자를 고쳐야 한다")
    t = last["timings_seconds"]

    f = Fig(1260, 760)
    f.text(630, 28, "make restore-verify 한 번으로 ①부터 ⑧까지 실행된다", size=13.5, weight="bold")
    cols, bw, bh = [50, 350, 650, 950], 260, 76
    f.group(20, 45, 1220, 125, "호스트 · backup/restore-verify.sh")
    f.group(20, 185, 1220, 125, "운영 DB ti-db-1 · Ansible이 실행")
    f.group(20, 325, 1220, 290, "격리 VM ti-restore-1 (192.168.81.10) · Ansible이 실행")
    hy, dy, vy = 78, 218, 358

    f.box(cols[0], hy, bw, bh, ["① 격리 VM 생성", "남아 있던 VM을 지우고 새로 만든다", "terraform apply (ti-restore 네트워크)"])
    f.text(cols[1] + bw / 2, hy + 34, "②~⑥은 플레이북", size=11.5, fill=SUB)
    f.text(cols[1] + bw / 2, hy + 52, "ansible/restore-verify.yml", size=11.5, fill=SUB)
    f.box(cols[2], hy, bw, bh, ["⑦ 판정 · 리포트", "render_report.py가 기대값과 실제값 비교",
                               "모두 같아야 통과 · 아니면 종료 코드 1"], sw=2.4)
    f.box(cols[3], hy, bw, bh, ["⑧ VM 삭제", "성공 · 실패와 무관하게 실행(trap)", "KEEP=1이면 남겨 둔다"])

    f.box(cols[0], dy, bw, bh, ["② 표식 삽입 · 기준값 기록", "한 트랜잭션 · 그동안 주문 쓰기를 막음", "건수 · 최대 id · 내용 요약값(MD5)"])
    f.box(cols[1], dy, bw, bh, ["③ WAL 전환과 보관 대기", "pg_switch_wal()로 WAL을 닫고", "표식이 저장소에 올라갈 때까지 대기"])

    f.box(cols[1], vy, bw, bh, ["④ 최신 백업 내려받기", "walg backup-fetch LATEST", "읽기 전용 계정 · 터널 경유 (그림 13)"])
    f.box(cols[2], vy, bw, bh, ["⑤ WAL 재생", "recovery.signal · archive_mode = off", "쓰기 가능해질 때까지 대기"])
    f.box(cols[3], vy, bw, bh, ["⑥ 검증 6개 항목", "하나가 실패해도 멈추지 않고", "전부 실행해 값을 기록"])

    # 구역 이름표를 가리지 않도록 상자 가운데보다 오른쪽에서 내려간다.
    f.arrow([(cols[0] + 215, hy + bh), (cols[0] + 215, dy)])
    f.arrow([(cols[0] + bw, dy + bh / 2), (cols[1], dy + bh / 2)])
    f.arrow([(cols[1] + bw / 2, dy + bh), (cols[1] + bw / 2, vy)])
    f.arrow([(cols[1] + bw, vy + bh / 2), (cols[2], vy + bh / 2)])
    f.arrow([(cols[2] + bw, vy + bh / 2), (cols[3], vy + bh / 2)])
    f.arrow([(cols[3] + bw / 2, vy), (cols[3] + bw / 2, dy + bh / 2), (cols[2] + bw / 2, dy + bh / 2), (cols[2] + bw / 2, hy + bh)],
            label="결과 JSON: 항목별 기대값과 실제값", label_at=(cols[3] - 20, dy + bh / 2 - 7))
    f.arrow([(cols[2] + bw, hy + bh / 2), (cols[3], hy + bh / 2)])

    checks = [
        ["표식 복원", "②에서 넣은 표식이", "복원본에 있다"],
        ["건수 일치", "기준 id 이하 주문 건수가", "운영 DB와 같다"],
        ["내용 일치", "id · 품목 · 수량 · 체크섬의", "요약값(MD5)이 같다"],
        ["행 무결성", "저장된 체크섬이 내용과", "다른 행이 0개"],
        ["물리 구조", "pg_amcheck", "--heapallindexed 종료 코드 0"],
        ["운영 백업 보호", "복원본의", "archive_mode가 off"],
    ]
    cw, cgap, cy = 180, 14, 500
    f.line(cols[3] + bw / 2, vy + bh, cols[3] + bw / 2, cy - 30)
    f.line(50 + cw / 2, cy - 30, 50 + 5 * (cw + cgap) + cw / 2, cy - 30)
    for i, lines in enumerate(checks):
        x = 50 + i * (cw + cgap)
        f.arrow([(x + cw / 2, cy - 30), (x + cw / 2, cy)])
        f.box(x, cy, cw, 90, lines)

    f.text(630, 644, f"최근 통과한 실행({last['run_id']}): VM 부팅 후 접속까지 {t['vm_boot_until_ssh']}초 · WAL 보관 대기 {t['wal_archive_wait']}초 · "
           f"백업 내려받기 {t['backup_fetch']}초 · WAL 재생 {t['wal_replay_until_writable']}초 · 검증 {t['verification']}초", size=12, fill=SUB)
    if tampered and failed_checks(tampered[-1]):
        names = "'과 '".join(failed_checks(tampered[-1]))
        f.text(630, 666, f"검증기 시험({tampered[-1]['run_id']}): 복원본의 주문 한 줄을 일부러 바꾸자 '{names}'이 실패로 잡혔다.", size=12, fill=SUB)
    f.text(630, 688, "플레이북은 통과 여부를 정하지 않고 기대값과 실제값만 남긴다. 판정은 리포트 생성기가 둘을 비교해 내린다(굵은 선).", size=12, fill=SUB)
    f.text(630, 710, "②는 VM이 부팅하는 동안 실행된다. ①의 VM은 매번 새로 만든다. 빈 VM에서 시작해야 검증이 의미가 있다.", size=12, fill=SUB)
    f.caption("그림 12. 복구 검증 파이프라인: 최신 백업을 격리 VM에 복원해 운영 DB의 기준값과 비교한다")
    f.save("fig12-restore-pipeline.svg")


def fig13_restore_isolation():
    f = Fig(1220, 690)
    f.group(20, 40, 280, 520, "호스트")
    f.text(135, 300, "두 네트워크에 모두 연결돼 있다", size=11.5, fill=SUB)
    f.box(40, 395, 240, 110, ["Ansible의 SSH 연결", "ssh -R 18080:192.168.80.31:8080", "연결이 살아 있는 동안만", "터널이 열려 있다"])

    f.group(470, 40, 730, 220, "서비스 네트워크 ti-svc · 192.168.80.0/24")
    f.box(500, 85, 330, 140, ["ti-backup-1 (.31)", "S3 게이트웨이 :8080", "계정 restore → 버킷 pg-backups",
                              "읽기만 허용", "쓰기와 삭제는 거부 (확인함)"])
    f.box(940, 105, 230, 90, ["ti-db-1 (.21)", "운영 DB"])

    f.group(470, 330, 470, 230, "복구 검증 네트워크 ti-restore · 192.168.81.0/24 · 격리")
    f.group(490, 365, 430, 175, "ti-restore-1 (.10) · 검증할 때만 존재")
    f.box(510, 420, 160, 90, ["127.0.0.1:18080", "터널 입구"])
    f.box(730, 420, 170, 90, ["WAL-G", "restore 계정 키", "AWS_ENDPOINT =", "http://127.0.0.1:18080"])
    f.arrow([(730, 465), (670, 465)])

    f.box(1030, 430, 170, 70, ["인터넷", "예: 1.1.1.1"])

    # 허용된 경로
    f.arrow([(280, 425), (490, 425)], label="① SSH 접속 (22)", label_at=(385, 418))
    f.arrow([(510, 480), (280, 480)], label="② 역방향 포트 전달", label_at=(385, 473))
    f.arrow([(250, 395), (250, 155), (500, 155)], label="③ S3 게이트웨이로 전달", label_at=(385, 148))

    # 차단된 경로
    f.arrow([(860, 365), (860, 290), (1055, 290), (1055, 210)], dashed=True,
            label="운영 대역 192.168.80.21: 도달 불가 (확인함)", label_at=(958, 284))
    f.cross(1055, 203)
    f.arrow([(920, 465), (1008, 465)], dashed=True)
    f.cross(1017, 465)
    f.text(1115, 524, "도달 불가 (확인함)", size=11)

    f.text(610, 592, "격리 VM이 바깥과 통하는 길은 Ansible이 연 SSH 연결 하나뿐이고, 그 안의 터널은 S3 게이트웨이 한 곳(192.168.80.31:8080)으로만 이어진다.", size=12, fill=SUB)
    f.text(610, 614, "복원본은 archive_mode가 off이고 계정도 읽기 전용이라, 복원한 DB가 운영 백업에 WAL을 올리거나 백업을 지울 수 없다.", size=12, fill=SUB)
    f.text(610, 636, "플레이북은 복원 전에 터널로 S3 게이트웨이에 닿는지(HTTP 200) 매번 확인한다.", size=12, fill=SUB)
    f.caption("그림 13. 복구 검증 VM의 격리: 역방향 포트 전달과 읽기 전용 계정 (실선: 허용, 점선과 ✕: 차단)")
    f.save("fig13-restore-isolation.svg")


def fig14_chaos_timeline():
    # 보관 주기 10초 실행 가운데 측정 RPO가 중앙값인 실행을 예로 든다.
    sample = sorted(plain_disk_loss("10s"), key=lambda r: r["measured_rpo_seconds"])
    if not sample:
        sys.exit("fig14: 조건 없는 10초 주기 disk-loss 실행이 없다")
    run = sample[len(sample) // 2]
    clock, rpo, rto = run["clock"], run["measured_rpo_seconds"], run["measured_rto_seconds"]

    f = Fig(1220, 640)
    axis_y = 250
    xs = [130, 400, 560, 720, 910, 1090]
    f.arrow([(50, axis_y), (1190, axis_y)], sw=1.5)
    f.text(1185, axis_y + 22, "시간", size=11.5, fill=SUB)

    events = [
        ("", ["① 부하 시작", "초당 5건 주문", "요청마다 응답을 기록"], True),
        (f"장애 {rpo}초 전", ["② 가장 먼저 잃은 주문", "응답(201)은 받았지만", "복구 후 DB에 없다"], False),
        (clock["fault"], ["③ 장애 주입", "PostgreSQL 강제 종료", "데이터 디스크를 떼고 지움"], True),
        (clock["recover_start"], ["④ 복구 플레이북 시작", "pitr-restore.yml", "백업 내려받기 → WAL 재생"], False),
        (clock["first_ok_after_recovery"], ["⑤ 서비스 회복", "주문이 다시 성공하기 시작"], True),
        (clock["recover_playbook_end"], ["⑥ 복구 플레이북 종료", "후속 전체 백업까지 끝남"], False),
    ]
    for x, (when, lines, above) in zip(xs, events):
        f.line(x, axis_y - 6, x, axis_y + 6, sw=1.5)
        if above:
            f.box(x - 100, 95, 200, 90, lines)
            f.line(x, 185, x, axis_y - 6, sw=1)
            f.text(x, axis_y + 24, when, size=11.5, weight="bold")
        else:
            f.box(x - 100, 315, 200, 90, lines)
            f.line(x, axis_y + 6, x, 315, sw=1)
            f.text(x, axis_y - 14, when, size=11.5, weight="bold")

    # 장애 전 부하 시간(실행마다 무작위)
    wy = 62
    f.line(xs[0], wy, xs[2], wy)
    f.line(xs[0], wy - 6, xs[0], wy + 6)
    f.line(xs[2], wy - 6, xs[2], wy + 6)
    f.label((xs[0] + xs[2]) / 2, wy + 4, f"장애 전 부하 시간: 실행마다 무작위 (이 실행은 {run['warmup_seconds']}초)", size=11.5, fit=xs[2] - xs[0] - 60)

    # 측정 구간
    by = 455
    for a, b, s, note in ((1, 2, f"측정 RPO {rpo}초", "잃은 데이터가 걸친 시간 폭"),
                          (2, 4, f"측정 RTO {rto}초", "장애 시각부터 주문이 다시 성공하기까지")):
        f.line(xs[a], by, xs[b], by, sw=2.4)
        f.label((xs[a] + xs[b]) / 2, by + 4, s, size=12.5)
        f.text((xs[a] + xs[b]) / 2, by + 30, note, size=11.5, fill=SUB)
    for i in (1, 2, 4):
        f.line(xs[i], by - 8, xs[i], by + 8, sw=2.4)

    f.text(610, 528, "측정 RPO = 장애 시각 − 가장 먼저 잃은 주문의 응답 시각.  측정 RTO = 주문이 다시 성공한 시각 − 장애 시각. (chaos/analyze.py)", size=12, fill=SUB)
    f.text(610, 550, "장애를 낸 직후 스크립트가 바로 복구를 시작했다. 사람이 알아채고 판단하는 시간은 RTO에 들어 있지 않다.", size=12, fill=SUB)
    f.text(610, 572, f"눈금 간격은 실제 시간 비율이 아니다. 시각(호스트, UTC)과 값은 실행 {run['run_id']}(WAL 보관 주기 10초)의 result.json에서 읽었다.", size=11.5, fill=SUB)
    f.caption("그림 14. 장애 주입 실험(데이터 디스크 손실)의 시간 순서와 측정 RPO · RTO의 구간")
    f.save("fig14-chaos-timeline.svg")


def fig15_rpo_comparison():
    rows = [("1min", 130), ("10s", 260)]
    data = {period: sorted(r["measured_rpo_seconds"] for r in plain_disk_loss(period)) for period, _ in rows}
    if not all(data.values()):
        sys.exit("fig15: 조건 없는 disk-loss 실행을 찾지 못했다")
    excluded = [r for r in chaos_runs() if r["scenario"] == "disk-loss" and r.get("condition")]

    f = Fig(1100, 540)
    x0, per_s, axis_max = 260, 12.5, 60

    def sx(sec):
        return x0 + sec * per_s

    for period, y in rows:
        values, limit = data[period], PERIOD_SECONDS[period]
        f.text(20, y + 2, f"WAL 보관 주기 {limit}초", size=12.5, anchor="start", weight="bold")
        f.text(20, y + 22, f"디스크 손실 {len(values)}회 실행", size=11.5, anchor="start", fill=SUB)
        f.line(x0, y, sx(axis_max), y, sw=0.6, stroke="#bbbbbb")
        # 설정한 주기(측정값이 아니라 설정값)
        f.line(sx(limit), y - 28, sx(limit), y + 14, dashed=True, sw=1)
        f.text(sx(limit), y - 34, f"설정한 주기 {limit}초", size=11, fill=SUB)
        # 최소~최대 범위와 실행별 점
        lo, hi = values[0], values[-1]
        f.line(sx(lo), y, sx(hi), y)
        f.line(sx(lo), y - 9, sx(lo), y + 9)
        f.line(sx(hi), y - 9, sx(hi), y + 9)
        for v in values:
            f.dot(sx(v), y)
        f.text(sx(lo), y + 30, f"최소 {lo}", size=11.5)
        f.text(sx(hi), y + 30, f"최대 {hi}", size=11.5)
        f.text(x0, y + 56, "실행별 값(초): " + " · ".join(str(v) for v in values), size=11.5, anchor="start", fill=SUB)

    ay = 370
    f.line(x0, ay, sx(axis_max), ay, sw=1.5)
    for sec in range(0, axis_max + 1, 10):
        f.line(sx(sec), ay - 5, sx(sec), ay + 5)
        f.text(sx(sec), ay + 22, str(sec), size=11.5)
    f.text(sx(axis_max) + 16, ay + 22, "측정 RPO (초)", size=11.5, anchor="start", fill=SUB)

    f.text(550, 432, "원 하나가 실행 한 번이다. 가로선은 최소~최대 범위만 나타낸다. 실행 수가 적어 분포를 말할 수는 없고 범위를 가늠하는 정도다.", size=12, fill=SUB)
    f.text(550, 454, f"조건이 붙은 실행 {len(excluded)}회(005 수정 전의 측정, 장애 시각을 호스트에서 찍은 측정)는 뺐다. "
           "초당 5건 부하, 장애 전 부하 시간은 실행마다 무작위.", size=12, fill=SUB)
    f.text(550, 476, "값은 docs/reports/chaos/*/result.json의 measured_rpo_seconds를 이 스크립트가 직접 읽은 것이다.", size=11.5, fill=SUB)
    f.caption("그림 15. WAL 보관 주기에 따른 측정 RPO: 60초 대 10초 (데이터 디스크 손실, 실행별 값)")
    f.save("fig15-rpo-comparison.svg")


def fig16_archive_timeout_trace():
    before, after = chaos_run("20261201-101539"), chaos_run("20261201-102329")
    fixed = sorted(r["measured_rpo_seconds"] for r in plain_disk_loss("10s"))
    if not fixed:
        sys.exit("fig16: 수정 후 10초 주기 실행이 없다")

    def loss(r):
        return (f"{PERIOD_SECONDS[r['archive_timeout']]}초 주기: 응답받은 {r['acked_before_boundary']}건 중 "
                f"{r['lost_acked_orders']}건 손실 (측정 RPO {r['measured_rpo_seconds']}초)")

    f = Fig(1220, 790)
    f.box(160, 20, 900, 62, ["현상: WAL 보관 주기를 60초에서 10초로 줄였는데 손실이 늘었다", f"{loss(before)}  →  {loss(after)}"])
    f.arrow([(610, 82), (610, 105), (164, 105), (164, 130)])

    steps = [
        (["① 로그 확인", "DB 로그의 WAL 전환 시각", "재시작(19:23:17)부터 장애(19:24:44)까지", "한 번도 전환되지 않음"], 1.2),
        (["② 재현", "재시작 후 70초간 주문 350건", "재시작 없이 50초간 부하", "→ 두 번 모두 자동 전환 없음"], 1.2),
        (["③ 수동 전환", "pg_switch_wal() 직접 실행", "즉시 전환되고 저장소에 올라감", "→ WAL-G와 저장소는 정상"], 1.2),
        (["④ 첫 자동 전환 시각", "19:31:21", "재시작(19:26:20)에서 5분 1초 뒤", "→ 5분이 단서"], 2.4),
    ]
    for i, (lines, sw) in enumerate(steps):
        x = 30 + i * 296
        f.box(x, 130, 268, 120, lines, sw=sw)
        if i < 3:
            f.arrow([(x + 268, 190), (x + 296, 190)])

    f.arrow([(1052, 250), (1052, 275), (610, 275), (610, 300)])
    f.box(140, 300, 940, 84, ["추정: 5분은 checkpoint_timeout의 기본값과 같다",
                              "체크포인트 프로세스가 재시작 후 처음 깨어날 때까지 archive_timeout 검사가 돌지 않는 것으로 보인다.",
                              "(추정) 소스 코드나 프로세스 추적으로 확인하지 않았다. 숫자의 일치와 아래 대응의 효과에서 거꾸로 짐작했다."],
          dashed=True)
    f.arrow([(610, 384), (610, 414)])
    f.box(140, 414, 940, 84, ["대응: PostgreSQL이 시작될 때마다 CHECKPOINT를 한 번 실행",
                              "systemd 유닛 ti-pg-wake-checkpointer.service (Ansible walg 역할)",
                              "복구가 끝나 쓰기 가능해질 때까지 기다렸다가 실행 · PostgreSQL의 시작은 늦추지 않는다"], sw=2.4)
    f.arrow([(610, 498), (610, 528)])
    within = " · 모두 10초 안" if fixed[-1] < 10 else ""
    f.box(140, 528, 940, 84, ["확인",
                              "재시작 직후부터 10초 간격으로 WAL 보관: 19:32:52, 33:02, 33:12, 33:22, 33:32 (작업 기록)",
                              f"수정 후 10초 주기 디스크 손실 {len(fixed)}회: 측정 RPO {fixed[0]}~{fixed[-1]}초{within} (result.json, 그림 15)"])

    f.text(610, 646, "손실 건수와 측정 RPO는 result.json에서 읽었다. ①~④와 확인 첫 줄의 시각(KST)·건수는 작업 기록에 따른 것이며 원본 로그는 저장하지 않았다.", size=12, fill=SUB)
    f.text(610, 668, "수동으로는 되고 자동으로는 안 됐으므로, 실행 경로(WAL-G, 저장소)가 아니라 언제 실행할지 정하는 쪽을 봤다.", size=12, fill=SUB)
    f.text(610, 690, "근본 원인은 추정으로 남았다. 대응은 관찰한 사실(CHECKPOINT를 한 번 실행하면 그 뒤로는 주기대로 전환된다)에만 기대어 세웠다.", size=12, fill=SUB)
    f.text(610, 724, "전체 기록: docs/troubleshooting/005-archive-timeout-after-restart.md", size=11.5, fill=SUB)
    f.caption("그림 16. 원인 추적 과정: 주기를 줄였는데 손실이 늘어난 이유 (점선: 확인하지 못한 추정, 굵은 선: 결정적 단서와 대응)")
    f.save("fig16-archive-timeout-trace.svg")


# ---------------------------------------------------------------------------
# 4단계: 관측성
# ---------------------------------------------------------------------------
# 포트, 주기, 규칙 이름과 식은 손으로 옮겨 적지 않고 설정 파일에서 읽는다.
# 설정 파일에 변수로 빠져 있지 않은 값(2020, 8880, 9115)만 템플릿을 읽고 여기에 적었다.
ROOT = HERE.parent.parent
UNIT_KO = {"s": "초", "m": "분", "h": "시간", "d": "일"}
UNIT_SECONDS = {"s": 1, "m": 60, "h": 3600, "d": 86400}


def setting(path, pattern):
    """설정 파일에서 값 하나를 정규식으로 읽는다. 없으면 그림을 그리지 않고 멈춘다."""
    found = re.search(pattern, (ROOT / path).read_text(encoding="utf-8"), re.MULTILINE)
    if not found:
        sys.exit(f"{path}에서 {pattern} 을 찾지 못했다. 그림의 값을 확인할 수 없다")
    return found.group(1)


def group_var(name):
    return setting("ansible/group_vars/all/main.yml", rf"^{name}:\s*(\S+)\s*$")


def dur_seconds(s):
    return int(s[:-1]) * UNIT_SECONDS[s[-1]]


def dur_ko(s):
    """'30s' → '30초', '4h' → '4시간'."""
    return f"{s[:-1]}{UNIT_KO[s[-1]]}"


def alert_rules(path="observability/rules/ti.yml"):
    """규칙 파일(기본은 지금 쓰는 observability/rules/ti.yml)을 {이름: {expr, for, severity}}로 읽는다(적힌 순서 유지)."""
    rules, cur, in_expr = {}, None, False
    for raw in (ROOT / path).read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, _, value = line.partition(":")
        value = value.strip()
        if line.startswith("- alert:"):
            cur = rules.setdefault(value, {"expr": "", "for": "0s", "severity": ""})
            in_expr = False
        elif cur is None:
            continue
        elif key == "expr":
            in_expr = value == "|"
            cur["expr"] = "" if in_expr else value
        elif key == "for":
            cur["for"], in_expr = value, False
        elif key == "labels":
            cur["severity"], in_expr = re.search(r"severity:\s*(\w+)", value).group(1), False
        elif key in ("annotations", "summary", "- name", "rules"):
            in_expr = False
        elif in_expr:
            cur["expr"] = f"{cur['expr']} {line}".strip()
    if not rules:
        sys.exit(f"{path}에서 알림 규칙을 읽지 못했다")
    return rules


def alert_rule(name):
    rules = alert_rules()
    if name not in rules:
        sys.exit(f"알림 규칙 {name}이 observability/rules/ti.yml에 없다. 그림을 고쳐야 한다")
    return rules[name]


def alertmanager_setting(name, path="observability/alertmanager.yml"):
    return setting(path, rf"^\s*{name}:\s*(\S+)\s*$")


def query_delay():
    """수집한 값이 질의와 규칙 평가에 보이기까지 두는 지연.

    VictoriaMetrics의 -search.latencyOffset과 vmalert의 -rule.evalDelay가 같은 변수를 쓰는지 템플릿에서 확인하고 그 값을 읽는다.
    """
    tpl = "ansible/roles/victoriametrics/templates/"
    names = {setting(tpl + "victoriametrics.service.j2", r"-search\.latencyOffset=\{\{\s*(\w+)\s*\}\}"),
             setting(tpl + "vmalert.service.j2", r"-rule\.evalDelay=\{\{\s*(\w+)\s*\}\}")}
    if len(names) != 1:
        sys.exit(f"latencyOffset과 evalDelay가 서로 다른 변수를 쓴다: {sorted(names)}. 그림 18을 고쳐야 한다")
    name = names.pop()
    return name, group_var(name)


GROUP_BY_KO = {"alertname": "알림 이름", "host": "호스트"}


def group_by_labels(path="observability/alertmanager.yml"):
    return [x.strip() for x in setting(path, r"^\s*group_by:\s*\[(.*?)\]").split(",")]


def obs_intervals():
    """감지 시간에 관여하는 주기들."""
    return {
        "scrape": group_var("vm_scrape_interval"),
        "eval": setting("ansible/roles/victoriametrics/templates/vmalert.service.j2", r"-evaluationInterval=(\S+)"),
        "textfile": setting("ansible/roles/node_exporter/tasks/main.yml", r"OnUnitActiveSec=(\S+)"),
        "group_wait": alertmanager_setting("group_wait"),
        "group_interval": alertmanager_setting("group_interval"),
        "repeat_interval": alertmanager_setting("repeat_interval"),
    }


def latest_alert_drill(label="baseline"):
    """꼬리표가 label인 알림 훈련 가운데 result.json이 있는 가장 최근 실행. 없으면 None."""
    found = sorted((REPORTS / "alerts").glob(f"*-{label}/result.json"))
    if not found:
        return None
    return found[-1].parent.name, load_json(found[-1])


def fig17_observability():
    port = {k: group_var(f"{k}_port") for k in ("vm", "alertmanager", "alert_sink", "node_exporter", "ceph_exporter",
                                                "opensearch", "grafana")}
    iv = obs_intervals()
    scrape, textfile = dur_ko(iv["scrape"]), dur_ko(iv["textfile"])
    retention, log_days = dur_ko(group_var("vm_retention")), group_var("log_retention_days")
    sink_log = group_var("alert_sink_log")
    n_rules = len(alert_rules())
    n_boards = len(list((ROOT / "observability/dashboards").glob("*.json")))
    group_by = ", ".join(GROUP_BY_KO.get(x, x) for x in group_by_labels())

    hport = group_var("haproxy_metrics_port")
    scrape_tpl = (ROOT / "ansible/roles/victoriametrics/templates/scrape.yml.j2").read_text(encoding="utf-8")
    probe_job = scrape_tpl.split("job_name: probe")[1].split("job_name:")[0]
    if "job_name: haproxy" not in scrape_tpl or "groups['lb']" not in probe_job:
        sys.exit("fig17: scrape.yml.j2에 haproxy 수집이나 로드밸런서 경유 탐침이 없다. 그림을 고쳐야 한다")

    f = Fig(1300, 1025)
    f.group(20, 30, 400, 705, "VM 6대 · 서비스 네트워크 192.168.80.0/24")
    f.box(40, 65, 360, 66, ["앱 /healthz · /metrics", "web 2대 · Nginx :80", "/metrics는 관측 서버에만 열어 준다"])
    f.box(40, 160, 360, 66, ["HAProxy (7단계)", f"ti-lb-1 · 지표 :{hport} /metrics", ":80 /healthz 탐침은 웹 서버를 거친 응답을 본다"])
    f.box(40, 255, 360, 66, ["Ceph mgr 지표 모듈", f"ti-backup-1 :{port['ceph_exporter']}", "클러스터 상태 · OSD up/down · 용량"])
    f.box(40, 350, 360, 100, ["node exporter", f"모든 VM :{port['node_exporter']} · 시스템 지표",
                              f"+ textfile 지표({textfile}마다 갱신)", "백업 결과 파일 · db는 WAL 보관 상태"])
    f.box(40, 490, 360, 60, ["auditd", "모든 VM · /var/log/audit/audit.log"])
    f.box(40, 605, 360, 100, ["Fluent Bit", "모든 VM · systemd 저널 · 감사 로그",
                              "web: Nginx 접근 로그 · db: PostgreSQL 로그", "자체 상태 지표 :2020"])
    f.arrow([(220, 550), (220, 605)], dashed=True, label="감사 로그", label_at=(220, 582))

    f.group(20, 755, 400, 120, "호스트 (192.168.80.1)")
    f.box(40, 783, 360, 84, ["호스트의 점검 스크립트", "복구 검증(restore-verify.sh)의 판정과 소요 시간,", "드리프트 점검(drift-check.sh)의 어긋난 작업 수를",
                              "지표로 밀어 넣는다 (/api/v1/import/prometheus)"])

    f.group(560, 30, 720, 845, "ti-obs-1 (.41) · 관측 서버")
    f.box(590, 65, 250, 66, ["blackbox exporter", "127.0.0.1:9115 · http_2xx"])
    f.box(590, 190, 250, 200, ["VictoriaMetrics", f":{port['vm']}", f"수집 주기 {scrape} · 보관 {retention}",
                               "수집과 저장을 한 프로세스가 맡는다"])
    f.box(930, 190, 320, 70, ["vmalert", f"127.0.0.1:8880 · 규칙 {n_rules}개 · 평가 주기 {dur_ko(iv['eval'])}"])
    f.box(930, 310, 320, 70, ["Alertmanager", f":{port['alertmanager']} · 통지를 묶는 기준: {group_by}"])
    f.box(930, 430, 320, 90, ["알림 수신기 ti-alert-sink", f"127.0.0.1:{port['alert_sink']}", "통지 하나를 JSONL 한 줄로 기록", sink_log])
    f.box(590, 685, 250, 100, ["OpenSearch", f":{port['opensearch']} · 단일 노드 · 보관 {log_days}일",
                               "인덱스 ti-journal · ti-audit", "ti-nginx · ti-postgres"])
    f.box(930, 735, 320, 90, ["Grafana", f":{port['grafana']} · 대시보드 {n_boards}개(운영 현황 · 로그)",
                              "데이터 소스와 대시보드를 파일로 배포"])

    # 탐침: blackbox exporter가 웹 서버 2대와 로드밸런서의 /healthz를 두드린다.
    f.arrow([(590, 82), (400, 82)], label="GET /healthz 탐침", label_at=(495, 75))
    f.arrow([(590, 104), (530, 104), (530, 176), (400, 176)])
    f.arrow([(715, 131), (715, 190)], label="probe_success", label_at=(715, 165))
    # 지표(실선): 수집 대상 → VictoriaMetrics
    lx = 546
    f.arrow([(400, 120), (490, 120), (490, 210), (590, 210)], label=":80 /metrics", label_at=(lx, 204))
    f.arrow([(400, 208), (465, 208), (465, 240), (590, 240)], label=f":{hport}", label_at=(lx, 234))
    f.arrow([(400, 288), (445, 288), (445, 270), (590, 270)], label=f":{port['ceph_exporter']}", label_at=(lx, 264))
    f.arrow([(400, 400), (465, 400), (465, 300), (590, 300)], label=f":{port['node_exporter']}", label_at=(lx, 294))
    f.arrow([(400, 625), (490, 625), (490, 330), (590, 330)], label=":2020", label_at=(lx, 324))
    f.arrow([(400, 825), (515, 825), (515, 360), (590, 360)], label="밀어 넣기", label_at=(lx + 10, 354))
    f.arrow([(840, 225), (930, 225)], label="질의", label_at=(885, 218))
    f.arrow([(840, 330), (885, 330), (885, 695), (1000, 695), (1000, 735)], label="지표 조회", label_at=(885, 560))
    # 로그(점선): Fluent Bit → OpenSearch → Grafana
    f.arrow([(400, 695), (590, 695)], dashed=True, label=f"로그 :{port['opensearch']}", label_at=(455, 688))
    f.arrow([(840, 765), (930, 765)], dashed=True, label="로그 조회", label_at=(885, 758))
    # 알림(굵은 선)
    f.arrow([(1090, 260), (1090, 310)], sw=2.4, label="발생 · 해소된 알림", label_at=(1090, 290))
    f.arrow([(1090, 380), (1090, 430)], sw=2.4, label="웹훅(통지)", label_at=(1090, 410))

    ly = 907
    f.arrow([(330, ly), (390, ly)])
    f.text(400, ly + 4, "지표", size=12, anchor="start")
    f.arrow([(500, ly), (560, ly)], dashed=True)
    f.text(570, ly + 4, "로그", size=12, anchor="start")
    f.arrow([(670, ly), (730, ly)], sw=2.4)
    f.text(740, ly + 4, "알림", size=12, anchor="start")
    f.text(820, ly + 4, "화살표는 데이터가 가는 방향이다 (탐침만 요청 방향)", size=11.5, anchor="start", fill=SUB)

    f.text(650, 943, f"VictoriaMetrics가 {scrape}마다 수집 대상에 요청해 지표를 가져온다. 대상 목록은 Ansible 인벤토리에서 만든다. "
           "호스트의 복구 검증과 드리프트 점검 결과만 반대로 밀어 넣는다.", size=12, fill=SUB)
    f.text(650, 965, f"수집 포트({port['node_exporter']}, 2020, {port['ceph_exporter']}, {hport})와 앱 /metrics는 관측 서버의 IP에만, "
           f"관측 서버의 {port['vm']} · {port['alertmanager']} · {port['opensearch']} · {port['grafana']}은 서비스 대역에만 열려 있다(방화벽).",
           size=12, fill=SUB)
    f.caption("그림 17. 관측 스택의 구조와 데이터 흐름: 지표는 끌어오고(실선), 로그는 밀어 넣고(점선), 알림은 파일로 남긴다(굵은 선)")
    f.save("fig17-observability-stack.svg")


def fig18_alert_sequence():
    iv = obs_intervals()
    rules = alert_rules()
    sink_port = group_var("alert_sink_port")
    delay_var, delay_raw = query_delay()
    delay = dur_ko(delay_raw)
    scrape, evaluate, textfile = dur_ko(iv["scrape"]), dur_ko(iv["eval"]), dur_ko(iv["textfile"])
    group_wait, group_interval, repeat = dur_ko(iv["group_wait"]), dur_ko(iv["group_interval"]), dur_ko(iv["repeat_interval"])
    by_for = {}
    for name, rule in rules.items():
        by_for.setdefault(rule["for"], []).append(name)
    fors = sorted(by_for, key=dur_seconds)

    f = Fig(1260, 970)
    xs = [130, 390, 650, 900, 1130]
    names = [["장애가 난 VM", "수집 대상 · textfile 지표"], ["VictoriaMetrics", "수집 · 저장"], ["vmalert", "규칙 평가"],
             ["Alertmanager", "묶기 · 억제 · 반복 제한"], ["알림 수신기", "JSONL 파일"]]
    for x, lines in zip(xs, names):
        f.line(x, 70, x, 695, dashed=True, sw=1, stroke="#777777")
        f.box(x - 100, 20, 200, 50, lines)

    def msg(a, b, y, s, ret=False):
        pad = 4 if xs[a] < xs[b] else -4
        f.arrow([(xs[a] + pad, y), (xs[b] - pad, y)], dashed=ret, label=s, label_at=((xs[a] + xs[b]) / 2, y - 7))

    def note(x, y, s):
        w = min(text_width(s, 11.5) + 20, 2 * min(x, f.w - x) - 6)
        f.rect(x - w / 2, y - 14 - 10 * (TEXT_SCALE - 1), w, 24 + 24 * (TEXT_SCALE - 1))
        f.text(x, y + 3, s, size=11.5, fill=SUB, fit=w - 14)

    def section(y, s):
        f.nodes.append({"type": "rectangle", "x": 20, "y": y - 14 - 6 * (TEXT_SCALE - 1), "width": text_width(s, 12.5) + 12, "height": 20 + 8 * (TEXT_SCALE - 1),
                        "props": {"fill": "#ffffff", "stroke": "none"}})
        f.text(24, y, s, size=12.5, anchor="start", weight="bold")

    section(98, "(가) 첫 통지까지")
    note(xs[0], 130, "장애 발생")
    note(xs[0], 165, f"① textfile 지표 갱신 · {textfile}마다")
    msg(1, 0, 205, f"② 수집 요청 · {scrape}마다")
    msg(0, 1, 240, "지표 값", ret=True)
    msg(2, 1, 280, f"③ 규칙 식 질의 · {evaluate}마다")
    note(xs[1], 320, f"④ {delay} 전 시각을 기준으로 답한다 · 그 뒤의 값은 아직 보지 않는다")
    msg(1, 2, 360, "조건에 맞는 시계열", ret=True)
    note(xs[2], 400, "⑤ 조건이 for 시간 동안 이어질 때까지 대기")
    msg(2, 3, 440, "발생(firing) 알림 전송")
    note(xs[3], 480, f"⑥ 묶음 대기 group_wait {group_wait} · 이 사이 원인 알림이 오면 증상은 억제")
    msg(3, 4, 520, f"웹훅 POST 127.0.0.1:{sink_port}")
    note(xs[4], 560, "통지를 한 줄로 기록")

    f.line(20, 590, 1240, 590, sw=1, stroke="#555555")
    section(617, "(나) 첫 통지 뒤")
    note(xs[3] - 60, 640, f"묶음이 바뀌면(새 알림 · 해소) group_interval {group_interval} 간격으로 다시 보낸다")
    msg(3, 4, 685, f"바뀐 것이 없으면 repeat_interval {repeat}마다")

    f.text(630, 727, "각 단계가 감지 시간에 보태는 것 (설정값)", size=12.5, weight="bold")
    tick = "다음 실행까지 0~{}"
    for_range = f"{dur_ko(fors[0])} ~ {dur_ko(fors[-1])}"
    cells = [
        ["① 지표 갱신", tick.format(textfile), "textfile 지표에만 해당"],
        ["② 수집", tick.format(scrape), "vm_scrape_interval"],
        ["③ 규칙 평가", tick.format(evaluate), "-evaluationInterval"],
        ["④ 질의 지연", f"{delay} (고정)", "latencyOffset · evalDelay"],
        ["⑤ for 대기", for_range, "규칙마다 다르다(아래)"],
        ["⑥ 묶음 대기", group_wait, "group_wait"],
    ]
    cw, gap = 190, 12
    for i, lines in enumerate(cells):
        f.box(30 + i * (cw + gap), 743, cw, 72, lines, sw=2.4 if i == 4 else 1.2)

    # 규칙을 for 값별로 묶어 적는다. 길면 두 줄로 나눈다.
    parts = [f"for {dur_ko(k)}: {', '.join(by_for[k])}" for k in fors]
    rows, cur = [], ""
    for part in parts:
        joined = f"{cur}  ·  {part}" if cur else part
        if cur and text_width(joined, 11.5) > 1180:
            rows.append(cur)
            cur = part
        else:
            cur = joined
    rows.append(cur)
    y = 841
    for row in rows:
        f.text(630, y, row, size=11.5, fill=SUB)
        y += 18
    f.text(630, y + 6, "①~③은 주기에서 나오는 기다림, ④는 늘 더해지는 지연, ⑤와 ⑥은 일부러 둔 기다림이다. 모두 설정 파일에서 읽은 값이며 측정값이 아니다. "
           "실제로 걸린 시간은 알림 훈련(chaos/alert-drill.sh)으로 잰다.", size=11.5, fill=SUB)
    f.text(630, y + 26, f"④는 VictoriaMetrics의 -search.latencyOffset과 vmalert의 -rule.evalDelay다. 둘 다 {delay_var}({delay})를 쓴다. "
           "두 옵션의 기본값은 30초이고 5단계에서 줄였다.", size=11.5, fill=SUB)
    f.caption("그림 18. 알림 한 건이 수신기에 도착하기까지의 순서와 단계별 대기 (점선 화살표는 응답)")
    f.save("fig18-alert-sequence.svg")


def fig19_signal_decision():
    textfile = dur_ko(obs_intervals()["textfile"])
    rows = [
        (["끝나지 않는 백업", "실패하지도 끝나지도 않으면", "결과 파일에 직전의 성공이 남는다", "종료 코드만 보면 정상이다"],
         ["결과 파일의 나이", "ti_backup_last_finished_timestamp_seconds", "마지막 실행이 끝난 시각", "종료 코드(BackupFailed)와 함께 본다"],
         "BackupStale", "하루 주기 + 2시간 여유"),
        (["돌아오지 않는 WAL 보관 명령", "명령이 끝나지 않으면 실패로도", "세어지지 않는다", "차단 6분 동안 failed_count는 0"],
         ["보관을 기다리는 WAL 파일 수", "ti_pg_archive_ready_files", "pg_ls_archive_statusdir()의", ".ready 파일 개수"],
         "WalArchiveStuck", "실패 횟수가 아니라 밀린 양을 본다"),
        (["떠 있지만 일하지 못하는 서비스", "Nginx와 앱 프로세스가 살아 있어도", "DB에 닿지 못하면 주문을 받지 못한다", "(그림 3)"],
         ["바깥에서 두드린 /healthz의 결과", "probe_success", "관측 서버의 blackbox exporter가", "HTTP로 직접 요청한다"],
         "ServiceProbeFailed", "프로세스가 아니라 응답을 본다"),
        (["복구되지 않는 백업", "백업이 성공으로 끝나도", "복원해 보기 전에는", "쓸 수 있는지 알 수 없다"],
         ["복구 검증의 판정", "ti_restore_verify_passed", "검증이 끝날 때마다 호스트가", "VictoriaMetrics에 밀어 넣는다"],
         "RestoreVerifyFailed", "검증이 돌지 않으면 RestoreVerifyStale"),
    ]
    cols = [(30, 330), (400, 360), (800, 410)]

    f = Fig(1240, 790)
    f.box(170, 20, 900, 62, ["출발점: 실패하면 종료 코드가 0이 아닐 것이라고만 가정했다",
                              "저장소 연결을 막자 백업은 10분 넘게 실패하지도 끝나지도 않았고, WAL 보관 실패 횟수도 오르지 않았다 (트러블슈팅 006)"])
    f.line(620, 82, 620, 100)
    f.line(cols[0][0] + cols[0][1] / 2, 100, cols[2][0] + cols[2][1] / 2, 100)
    for (x, w), head in zip(cols, ["놓치는 실패", "택한 신호", "알림 규칙 (observability/rules/ti.yml)"]):
        f.text(x + w / 2, 126, head, size=13, weight="bold")
    f.line(620, 100, 620, 108)

    bh, step, top = 104, 124, 144
    for i, (missed, signal, name, why) in enumerate(rows):
        rule = alert_rule(name)
        y = top + i * step
        f.box(cols[0][0], y, cols[0][1], bh, missed)
        f.box(cols[1][0], y, cols[1][1], bh, signal, sw=2.4)
        f.box(cols[2][0], y, cols[2][1], bh, [name, rule["expr"], f"for {dur_ko(rule['for'])} · {rule['severity']}", why])
        f.arrow([(cols[0][0] + cols[0][1], y + bh / 2), (cols[1][0], y + bh / 2)])
        f.arrow([(cols[1][0] + cols[1][1], y + bh / 2), (cols[2][0], y + bh / 2)])

    f.text(620, 662, f"백업과 WAL 보관 상태는 각 VM의 스크립트(ti-metrics-textfile)가 {textfile}마다 결과 파일과 DB를 읽어 node exporter의 textfile 지표로 내보낸다.",
           size=12, fill=SUB)
    f.text(620, 684, "규칙 이름, 식, for, 심각도는 이 스크립트가 규칙 파일에서 직접 읽어 적었다. 규칙이 바뀌면 그림도 바뀐다.", size=12, fill=SUB)
    base = alert_rules("observability/baseline/ti.yml")
    kept = all(base.get(name) == alert_rule(name) for _, _, name, _ in rows)
    f.text(620, 706, "네 규칙 모두 4단계에서 정한 그대로다. 5단계에서 다른 규칙의 대기 시간과 억제를 다듬었지만 이 넷의 식과 for는 바꾸지 않았다(그림 21~23)." if kept
           else "이 가운데 일부는 5단계에서 식이나 대기 시간을 다듬었다. 4단계의 기준선은 observability/baseline/ti.yml에 있다(그림 21~23).", size=12, fill=SUB)
    f.caption("그림 19. 무엇을 신호로 삼을 것인가: 종료 코드와 오류 횟수가 놓치는 실패를 잡는 신호 고르기 (굵은 선: 택한 신호)")
    f.save("fig19-signal-decision.svg")


def fig20_alert_drill(run_name, data):
    """알림 훈련 결과. 값은 모두 result.json에서 읽는다."""
    scenarios = data["scenarios"]
    if not scenarios:
        sys.exit(f"fig20: {run_name}/result.json에 시나리오가 없다")
    rules = alert_rules()
    group_wait = dur_seconds(obs_intervals()["group_wait"])
    used = REPORTS / "alerts" / run_name
    # 훈련에 실제로 쓴 설정이 결과 옆에 남아 있다. 지금 설정과 다르면 하한 표시를 그리지 않는다.
    same_config = all((used / a).exists() and (used / a).read_text(encoding="utf-8") == (ROOT / b).read_text(encoding="utf-8")
                      for a, b in (("rules-used.yml", "observability/rules/ti.yml"),
                                   ("alertmanager-used.yml", "observability/alertmanager.yml")))

    values = [v for sc in scenarios for v in sc["expected_alert_latency_seconds"].values() if v is not None]
    top_value = max(values + [sc["hold_seconds"] for sc in scenarios])
    step = next((s for s in (10, 20, 30, 60, 100, 120, 200, 300, 600, 1200, 3600) if top_value / s <= 10), 3600)
    axis_max = -(-int(top_value + 1) // step) * step
    x0, x1 = 360, 1150

    def sx(sec):
        return x0 + sec * (x1 - x0) / axis_max

    row_h, y = 44, 70
    layout = []
    for sc in scenarios:
        n = max(len(sc["expected_alert_latency_seconds"]), 1)
        layout.append((sc, y))
        y += n * row_h + (22 if sc["unexpected_alerts"] else 0) + 26
    axis_y = y
    f = Fig(1220, axis_y + 190)
    f.text(20, 34, "시나리오", size=12.5, anchor="start", weight="bold")
    f.text(170, 34, "기대한 알림", size=12.5, anchor="start", weight="bold")
    f.text((x0 + x1) / 2, 34, "장애를 낸 시각부터 통지가 수신기에 도착하기까지", size=12.5, weight="bold")

    for sc, top in layout:
        expected = sc["expected_alert_latency_seconds"]
        n = max(len(expected), 1)
        f.text(20, top + 4, sc["scenario"], size=12.5, anchor="start", weight="bold")
        f.text(20, top + 22, f"유지 {sc['hold_seconds']}초", size=11, anchor="start", fill=SUB)
        f.text(20, top + 38, f"발생 통지 {sc['notifications_firing']}건", size=11, anchor="start", fill=SUB)
        # 장애를 되돌리기 시작한 시각
        hx = sx(sc["hold_seconds"])
        f.line(hx, top - 16, hx, top + (n - 1) * row_h + 16, dashed=True, sw=1)
        for i, (name, latency) in enumerate(expected.items()):
            ry = top + i * row_h
            f.text(170, ry + 4, name, size=11.5, anchor="start")
            f.line(x0, ry, x1, ry, sw=0.6, stroke="#bbbbbb")
            if same_config and name in rules:
                bx = sx(dur_seconds(rules[name]["for"]) + group_wait)
                f.line(bx, ry - 7, bx, ry + 7, sw=1.2)
            if latency is None:
                f.cross(x0 + 14, ry, r=5)
                f.text(x0 + 28, ry - 7, "미도착", size=11.5, anchor="start", weight="bold")
            else:
                f.line(x0, ry, sx(latency), ry, sw=2.4)
                f.dot(sx(latency), ry)
                f.label(sx(latency), ry - 11, f"{latency}초", size=11.5)
        if sc["unexpected_alerts"]:
            f.text(170, top + n * row_h - 6, "기대하지 않았는데 온 알림: " + ", ".join(sc["unexpected_alerts"]),
                   size=11, anchor="start", fill=SUB)

    f.line(x0, axis_y, x1, axis_y, sw=1.5)
    for sec in range(0, axis_max + 1, step):
        f.line(sx(sec), axis_y - 5, sx(sec), axis_y + 5)
        f.text(sx(sec), axis_y + 22, str(sec), size=11.5)
    f.text(x1 + 14 + UNIT_PAD, axis_y + 22, "초", size=11.5, anchor="start", fill=SUB)

    ny = axis_y + 58
    bound = " 짧은 세로선은 그 규칙의 for + 묶음 대기(설정값)다." if same_config else ""
    f.text(610, ny, f"원은 기대한 알림이 담긴 첫 통지가 도착한 때다. 세로 점선은 장애를 되돌리기 시작한 때(유지 시간)다.{bound}", size=12, fill=SUB)
    extra = []
    names = {sc["scenario"] for sc in scenarios}
    if "s3-block" in names:
        extra.append(f"s3-block의 BackupFailed는 백업이 제한 시간({group_var('walg_backup_timeout')}초)에 끊겨야 생긴다.")
    if "verify-fail" in names:
        extra.append("verify-fail의 시간에는 복구 검증 한 번의 실행 시간이 들어 있다.")
    if extra:
        ny += 22
        f.text(610, ny, " ".join(extra), size=12, fill=SUB)
    f.text(610, ny + 22, f"통지 합계 {data['notifications_total']}건(발생 {data['notifications_firing_total']}건) · 놓친 알림 {data['missed_total']}건. "
           "시작 시각은 호스트 시계, 도착 시각은 관측 서버 시계다.", size=12, fill=SUB)
    f.text(610, ny + 44, f"값은 docs/reports/alerts/{run_name}/result.json을 이 스크립트가 직접 읽은 것이다. 시나리오마다 한 번씩만 실행했다.",
           size=11.5, fill=SUB)
    f.caption("그림 20. 알림 훈련: 시나리오별로 기대한 알림의 감지 시간 (4단계 기준선)")
    f.save("fig20-alert-drill.svg")


# ---------------------------------------------------------------------------
# 5단계: 알림 개선
# ---------------------------------------------------------------------------
# 통지 수와 감지 시간은 손으로 옮겨 적지 않는다. comparison.json이 가리키는 실행들의
# scenarios.jsonl, notifications.jsonl, alerts-at-hold-end-*.json을 직접 읽어 계산하고,
# comparison.json의 값과 다르면 그림을 그리지 않고 멈춘다.
ALERTS = REPORTS / "alerts"


def load_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def alert_comparison():
    path = ALERTS / "comparison.json"
    return load_json(path) if path.exists() else None


def run_tag(run):
    """'20261201-124909-tuned' → 'tuned'."""
    return run.split("-", 2)[2]


def drill_scenario(run, name):
    """실행 하나에서 시나리오 하나의 통지를 읽는다. 계산 방법은 chaos/alert_compare.py와 같다. 없으면 None."""
    d = ALERTS / run
    sc = next((s for s in load_jsonl(d / "scenarios.jsonl") if s["name"] == name), None)
    if sc is None:
        return None
    notes = load_jsonl(d / "notifications.jsonl") if (d / "notifications.jsonl").exists() else []
    firing, first = [], {}
    for n in notes:
        if n["status"] != "firing" or not sc["t_inject"] <= n["received_at"] <= sc["t_end"]:
            continue
        t = n["received_at"] - sc["t_inject"]
        alerts = [(a["labels"]["alertname"], a["labels"].get("host")) for a in n["alerts"] if a["status"] == "firing"]
        firing.append((t, alerts))
        for alertname, _ in alerts:
            first.setdefault(alertname, round(t, 1))
    held = d / f"alerts-at-hold-end-{name}.json"
    suppressed = None
    if held.exists():
        suppressed = {}
        for a in load_json(held):
            if a["state"] == "suppressed":
                suppressed.setdefault(a["alertname"], []).append(a["host"])
    return {"run": run, "restore": sc["t_restore"] - sc["t_inject"], "firing": firing, "first": first,
            "suppressed": suppressed,
            "held_alerts": None if not held.exists() else sorted({a["alertname"] for a in load_json(held)})}


def comparison_runs(comp):
    """{시나리오: (전 실행의 자료, [후 실행들의 자료])}. comparison.json과 어긋나면 멈춘다."""
    out = {}
    for name, pair in comp["scenarios"].items():
        before = drill_scenario(pair["before"]["run"], name)
        afters = [r for r in (drill_scenario(run, name) for run in comp["after_runs"]) if r]
        chosen = next(r for r in afters if r["run"] == pair["after"]["run"])
        for mine, theirs in ((before, pair["before"]), (chosen, pair["after"])):
            lat = {k: mine["first"].get(k) for k in theirs["cause_latency_seconds"]}
            if len(mine["firing"]) != theirs["firing_notifications"] or lat != theirs["cause_latency_seconds"]:
                sys.exit(f"{name}: {mine['run']}의 원자료에서 계산한 값이 comparison.json과 다르다. chaos/alert_compare.py를 다시 돌려야 한다")
        out[name] = (before, afters)
    total = comp["firing_notifications_total"]
    if (sum(len(b["firing"]) for b, _ in out.values()) != total["before"]
            or sum(len(next(r for r in a if r["run"] == comp["scenarios"][n]["after"]["run"])["firing"]) for n, (_, a) in out.items()) != total["after"]):
        sys.exit("comparison.json의 발생 통지 합계가 원자료와 다르다")
    return out


def rules_differ(path_a, path_b):
    """두 규칙 파일에서 내용(식, for, 심각도)이 다른 규칙 이름."""
    a, b = alert_rules(path_a), alert_rules(path_b)
    return [n for n in dict.fromkeys(list(a) + list(b)) if a.get(n) != b.get(n)]


def run_fills(tags):
    """후 실행을 채움으로 구분한다. 마지막 실행이 검정, 그 앞은 회색."""
    greys = ["#aaaaaa", "#666666"]
    return {t: ("#000000" if i == len(tags) - 1 else greys[min(i, 1)]) for i, t in enumerate(tags)}


def fig21_alert_before_after(comp):
    runs = comparison_runs(comp)
    after_tags = [run_tag(r) for r in comp["after_runs"]]
    fills = run_fills(after_tags)
    total, missed = comp["firing_notifications_total"], comp["cause_missed_total"]
    fill_ko = {"#aaaaaa": "회색", "#666666": "짙은 회색", "#000000": "검정"}

    # 감지 시간 칸의 줄: (시나리오, 원인 알림)
    lat_rows = [(n, alert) for n in runs for alert in comp["scenarios"][n]["before"]["cause_latency_seconds"]]
    lat_values = [v for n, alert in lat_rows for r in [runs[n][0]] + runs[n][1] for v in [r["first"].get(alert)] if v is not None]
    step = next((s for s in (10, 20, 30, 60, 100, 120, 200, 300, 600) if max(lat_values) / s <= 10), 600)
    axis_max = -(-int(max(lat_values) + 1) // step) * step

    row_h, rows_top = 46, 392
    axis_y = rows_top + len(lat_rows) * row_h - 6
    f = Fig(1240, axis_y + 222)

    # (가) 발생 통지 수
    f.text(20, 34, "(가) 시나리오 한 번에 수신기가 받은 발생(firing) 통지 수", size=12.5, anchor="start", weight="bold")
    lx = 520
    f.rect(lx, 22, 18, 13, sw=2.2, rx=0)
    f.text(lx + 26, 34, "전 (기준선)", size=11.5, anchor="start")
    lx += 120
    for tag in after_tags:
        f.rect(lx, 22, 18, 13, sw=1.2, rx=0, fill=fills[tag])
        f.text(lx + 26, 34, f"후 ({tag})", size=11.5, anchor="start")
        lx += 50 + text_width(f"후 ({tag})", 11.5)
    base_y, unit = 260, 32
    top_count = max(len(r["firing"]) for b, a in runs.values() for r in [b] + a)
    f.line(60, base_y, 900, base_y, sw=1.5)
    f.line(60, base_y, 60, base_y - top_count * unit - 12, sw=1.2)
    for k in range(top_count + 1):
        f.line(55, base_y - k * unit, 60, base_y - k * unit)
        f.text(44, base_y - k * unit + 4, str(k), size=11)
    f.text(44, base_y - top_count * unit - 22, "건", size=11, fill=SUB)
    for i, (name, (before, afters)) in enumerate(runs.items()):
        gx = 85 + i * 136
        bars = [(len(before["firing"]), "#ffffff", 2.2)] + [(len(r["firing"]), fills[run_tag(r["run"])], 1.2) for r in afters]
        for j, (count, fill, sw) in enumerate(bars):
            x = gx + j * 36
            if count:
                f.rect(x, base_y - count * unit, 28, count * unit, sw=sw, rx=0, fill=fill)
            else:
                f.line(x, base_y, x + 28, base_y, sw=3)
            f.text(x + 14, base_y - count * unit - 7, str(count), size=12, weight="bold")
        f.text(gx + (len(bars) * 36 - 8) / 2, base_y + 22, name, size=12, weight="bold")
    f.box(930, 96, 290, 164, ["발생 통지 합계", f"{total['before']}건 → {total['after']}건", "",
                               "도착하지 않은 원인 알림", f"{missed['before']}건 → {missed['after']}건", "",
                               "후가 두 번인 시나리오는", "마지막 실행을 센다"], sw=2.4)

    # (나) 감지 시간
    f.line(20, 312, 1220, 312, sw=1, stroke="#555555")
    f.text(20, 344, "(나) 원인 알림의 감지 시간: 장애를 낸 시각부터 그 알림이 담긴 첫 발생 통지가 도착하기까지", size=12.5, anchor="start", weight="bold")
    x0, x1 = 300, 900

    def sx(sec):
        return x0 + sec * (x1 - x0) / axis_max

    prev = None
    for i, (name, alert) in enumerate(lat_rows):
        ry = rows_top + i * row_h
        before, afters = runs[name]
        if name != prev:
            f.text(20, ry + 4, name, size=12.5, anchor="start", weight="bold")
            prev = name
        f.text(130, ry + 4, alert, size=11.5, anchor="start")
        f.line(x0, ry - 8, x1, ry - 8, sw=0.6, stroke="#bbbbbb")
        f.line(x0, ry + 8, x1, ry + 8, sw=0.6, stroke="#bbbbbb")
        b = before["first"].get(alert)
        said = [f"전 {b if b is not None else '미도착'}"]
        if b is not None:
            f.dot(sx(b), ry - 8)
        for r in afters:
            v, tag = r["first"].get(alert), run_tag(r["run"])
            said.append(f"{v if v is not None else '미도착'}({tag})")
            if v is not None:
                f.dot(sx(v), ry + 8, fill=fills[tag])
        f.text(x1 + 24, ry + 4, f"{said[0]}  ·  후 {', '.join(said[1:])}", size=11.5, anchor="start", fill=SUB)
    no_cause = [n for n in runs if not comp["scenarios"][n]["before"]["cause_latency_seconds"]]
    f.line(x0, axis_y, x1, axis_y, sw=1.5)
    for sec in range(0, axis_max + 1, step):
        f.line(sx(sec), axis_y - 5, sx(sec), axis_y + 5)
        f.text(sx(sec), axis_y + 22, str(sec), size=11.5)
    f.text(x1 + 14 + UNIT_PAD, axis_y + 22, "초", size=11.5, anchor="start", fill=SUB)

    # 같은 시나리오를 후에 두 번 잰 것: 같은 설정에서의 변동을 가늠하는 유일한 근거
    repeats = []
    for name, alert in lat_rows:
        vals = [(run_tag(r["run"]), r["first"].get(alert)) for r in runs[name][1] if r["first"].get(alert) is not None]
        if len(vals) > 1:
            repeats.append((name, vals))
    used = [f"docs/reports/alerts/{r}/" for r in comp["after_runs"]]
    same_am = len({(ROOT / u / "alertmanager-used.yml").read_text(encoding="utf-8") for u in used}) == 1
    diff_rules = rules_differ(used[0] + "rules-used.yml", used[-1] + "rules-used.yml") if len(used) > 1 else []
    base_rules, now_rules = alert_rules("observability/baseline/ti.yml"), alert_rules()
    for_changes = [f"{n}의 for {dur_ko(base_rules[n]['for'])} → {dur_ko(now_rules[n]['for'])}"
                   for n in now_rules if n in base_rules and base_rules[n]["for"] != now_rules[n]["for"]]
    gw = [dur_ko(alertmanager_setting("group_wait", p)) for p in ("observability/baseline/alertmanager.yml", "observability/alertmanager.yml")]

    ny = axis_y + 58
    legend = " · ".join(f"{fill_ko[fills[t]]} 원은 후({t})" for t in after_tags)
    notes = [f"원 하나가 실행 한 번이다. 평균을 내지 않았다. 윗줄의 흰 원은 전(기준선), 아랫줄의 {legend}다."
             + (f" {', '.join(no_cause)}는 알림이 없어야 하는 시나리오라 (나)에 없다." if no_cause else "")]
    if repeats:
        name, vals = next((r for r in repeats if r[0] == "app-down"), repeats[0])
        spread = round(max(v for _, v in vals) - min(v for _, v in vals), 1)
        cond = ("두 실행의 Alertmanager 설정은 같고 규칙은 " + (", ".join(diff_rules) + "만 다르다" if diff_rules else "같다")) if same_am \
            else "두 실행의 Alertmanager 설정이 다르다"
        notes.append(f"{name}을 후에 두 번 잰 값이 {'초와 '.join(str(v) for _, v in vals)}초로 {spread}초 벌어졌다({cond}).")
    notes.append("시나리오마다 전 1회, 후 1~2회뿐이다. 감지 시간의 전후 차이는 수집·평가 주기의 어느 시점에 장애가 걸리느냐에 따른 변동과 구분되지 않는다.")
    notes.append(f"전후 사이에 {', '.join(for_changes) or '(for 변경 없음)'}, group_wait {gw[0]} → {gw[1]}, 질의 지연 기본값 → {dur_ko(query_delay()[1])}를 함께 바꿨다. "
                 "변경 하나하나의 효과는 따로 재지 않았다.")
    for k, line in enumerate(notes):
        f.text(620, ny + k * 22, line, size=12, fill=SUB)
    f.text(620, ny + len(notes) * 22 + 4, "값은 이 스크립트가 docs/reports/alerts/comparison.json이 가리키는 실행들의 scenarios.jsonl과 notifications.jsonl에서 "
           "다시 계산했고 comparison.json과 대조했다.", size=11.5, fill=SUB)
    f.caption("그림 21. 알림 개선 전후: 시나리오별 발생 통지 수와 원인 알림의 감지 시간 (흰색: 전, 채움: 후, 실행별 값)")
    f.save("fig21-alert-before-after.svg")


def fig22_db_down_timeline(comp, scenario="db-down"):
    before, afters = comparison_runs(comp)[scenario]
    panels = [("기준선", before)] + [(f"개선 {i}차 ({run_tag(r['run'])})", r) for i, r in enumerate(afters, 1)]
    cause = list(comp["scenarios"][scenario]["before"]["cause_latency_seconds"])
    seen = [a for _, r in panels for _, alerts in r["firing"] for a, _ in alerts] + \
           [a for _, r in panels for a in (r["suppressed"] or {})]
    lanes = cause + [a for a in dict.fromkeys(seen) if a not in cause]
    latest = max([r["restore"] for _, r in panels] + [t for _, r in panels for t, _ in r["firing"]])
    step = 20
    axis_max = -(-int(latest + 30) // step) * step
    x0, x1 = 400, 1180

    def sx(sec):
        return x0 + sec * (x1 - x0) / axis_max

    lane_h, head = 56, 58
    panel_h = head + len(lanes) * lane_h
    f = Fig(1240, 30 + len(panels) * (panel_h + 14) + 232)
    for p, (title, r) in enumerate(panels):
        top = 30 + p * (panel_h + 14)
        used = f"docs/reports/alerts/{r['run']}/"
        am = used + "alertmanager-used.yml"
        n_inhibit = len(inhibit_rules(am))
        f.rect(20, top, 1200, panel_h, sw=1, stroke="#555555", rx=6)
        f.text(34, top + 26, title, size=13, anchor="start", weight="bold")
        info = [r["run"], f"발생 통지 {len(r['firing'])}건",
                f"group_by [{', '.join(group_by_labels(am))}]",
                f"group_wait {dur_ko(alertmanager_setting('group_wait', am))} · 억제 규칙 {n_inhibit}개",
                "HighErrorRate 식에 unless 절 " + ("있음" if "unless" in alert_rules(used + "rules-used.yml")["HighErrorRate"]["expr"] else "없음")]
        for k, line in enumerate(info):
            f.text(34, top + 48 + k * 17, line, size=11, anchor="start", fill=SUB)
        rx = sx(r["restore"])
        f.line(x0, top + 30, x0, top + panel_h - 12, sw=1.2)
        f.line(rx, top + 30, rx, top + panel_h - 12, dashed=True, sw=1)
        f.text(x0, top + 22, "장애를 냄 0초", size=11, fill=SUB)
        f.text(rx, top + 22, f"장애를 되돌림 {r['restore']:.1f}초", size=11, fill=SUB)
        for k, lane in enumerate(lanes):
            ry = top + head + k * lane_h + 20
            f.text(262, ry + 4, lane, size=11.5, anchor="start", weight="bold" if lane in cause else "normal", fit=x0 - 262 - 8)
            f.line(x0, ry, x1, ry, sw=0.6, stroke="#bbbbbb")
            marks = sorted((t, [h for a, h in alerts if a == lane]) for t, alerts in r["firing"] if any(a == lane for a, _ in alerts))
            held = (r["suppressed"] or {}).get(lane)
            if held:
                # 장애를 되돌리기 직전의 Alertmanager 상태. 속이 빈 원으로 "보내지 않았다"를 나타낸다.
                f.dot(rx - 16, ry, r=6)
                s = f"억제됨 · {', '.join(sorted(h for h in held if h))}"
                w = text_width(s, 11.5) + 8
                f.nodes.append({"type": "rectangle", "x": rx - 26 - w, "y": ry - 12, "width": w, "height": 20,
                                "props": {"fill": "#ffffff", "stroke": "none"}})
                f.text(rx - 22 - w, ry + 4, s, size=11.5, anchor="start", weight="bold")
            last_x, below = None, False
            for t, hosts in marks:
                x = sx(t)
                below = (not below) if last_x is not None and x - last_x < 220 else False
                last_x = x
                f.dot(x, ry, fill="#000000")
                late = f" (되돌린 뒤 {t - r['restore']:.1f}초)" if t > r["restore"] else ""
                f.label(x, ry + 24 if below else ry - 13, f"{', '.join(h for h in hosts if h)} · {t:.1f}초{late}", size=11)
            if not marks and not held:
                if r["held_alerts"] is None:
                    s = "통지 없음"
                elif lane in r["held_alerts"]:
                    s = "통지 없음"
                else:
                    s = "통지 없음 · 장애를 되돌리기 직전에도 이 알림은 발생해 있지 않았다"
                f.text(x0 + 14, ry - 8, s, size=11, anchor="start", fill=SUB)
    axis_y = 30 + len(panels) * (panel_h + 14) + 8
    f.line(x0, axis_y, x1, axis_y, sw=1.5)
    for sec in range(0, axis_max + 1, step):
        f.line(sx(sec), axis_y - 5, sx(sec), axis_y + 5)
        f.text(sx(sec), axis_y + 22, str(sec), size=11.5)
    f.text(x1 + 12 + UNIT_PAD, axis_y + 22, "초", size=11.5, anchor="start", fill=SUB)
    f.text(x0 - 14 - text_width("장애를 낸 시각부터", 11.5), axis_y + 22, "장애를 낸 시각부터", size=11.5, anchor="start", fill=SUB)

    ny = axis_y + 62
    no_snapshot = [t for t, r in panels if r["suppressed"] is None]
    notes = ["검은 원은 수신기에 도착한 발생(firing) 통지 한 건이다. 통지 하나에 호스트가 여럿이면 함께 적었다. 해소 통지는 그리지 않았다.",
             f"흰 원은 장애를 되돌리기 직전에 Alertmanager가 억제하고 있던 알림이다(alerts-at-hold-end-{scenario}.json). 통지되지 않았다."
             + (f" {', '.join(no_snapshot)} 실행에는 이 기록이 없다." if no_snapshot else "")]
    late = [(t, r) for t, r in panels[1:] if any(tt > r["restore"] and any(a not in cause for a, _ in al) for tt, al in r["firing"])]
    if late:
        notes.append(f"{late[0][0]}에서는 억제돼 있던 증상 알림이 장애를 되돌린 뒤에 통지됐다. 억제는 원인 알림이 발생 중일 때만 걸리기 때문이다. "
                     "규칙 식에서 막은 방법은 그림 23에 있다.")
    notes.append("실행마다 이 시나리오를 한 번씩 돌렸다. 장애를 내고 되돌린 시각은 호스트 시계, 통지가 도착한 시각은 관측 서버 시계이며 차이를 보정하지 않았다.")
    for k, line in enumerate(notes):
        f.text(620, ny + k * 22, line, size=12, fill=SUB)
    f.text(620, ny + len(notes) * 22 + 4, "값은 이 스크립트가 각 실행의 scenarios.jsonl(t_inject, t_restore)과 notifications.jsonl(received_at, status, alerts)에서 계산했다. "
           "설정은 실행 옆의 *-used.yml에서 읽었다.", size=11.5, fill=SUB)
    f.caption(f"그림 22. {scenario} 한 번에 나간 통지: 기준선, 억제 규칙 추가 뒤, 규칙 식 수정 뒤 (검은 원: 통지, 흰 원: 억제)")
    f.save("fig22-db-down-timeline.svg")


def inhibit_rules(path="observability/alertmanager.yml"):
    """inhibit_rules를 [{source, targets, equal, why}]로 읽는다. why는 규칙 바로 위의 주석이다."""
    rules, comment, inside = [], "", False
    for raw in (ROOT / path).read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if raw.startswith("inhibit_rules:"):
            inside = True
        elif inside and raw and not raw[0].isspace() and not raw.startswith("#"):
            inside = False
        if not inside:
            continue
        if line.startswith("#"):
            comment = line.lstrip("# ")
        elif line.startswith("- source_matchers:"):
            rules.append({"source": re.search(r"alertname\s*=\s*(\w+)", line).group(1), "targets": [], "equal": [], "why": comment})
            comment = ""
        elif line.startswith("target_matchers:"):
            rules[-1]["targets"] = re.search(r"alertname\s*=~?\s*\"?([\w|]+)", line).group(1).split("|")
        elif line.startswith("equal:"):
            rules[-1]["equal"] = [x.strip() for x in re.search(r"\[(.*?)\]", line).group(1).split(",")]
    return rules


def fig23_inhibition(comp):
    inhibits = inhibit_rules()
    if not inhibits:
        sys.exit("fig23: observability/alertmanager.yml에 inhibit_rules가 없다")
    rules = alert_rules()
    group_wait = dur_ko(alertmanager_setting("group_wait"))
    her = alert_rule("HighErrorRate")
    # 12/2부터 unless 절에 조건이 하나 더 있다(DB 서버의 수집 상태). 첫 조건을 읽고, 둘째가 있는지도 본다.
    guard = re.search(r"unless on \(\)\s*\((min_over_time\((\w+)\[(\w+)\]\)\s*==\s*0)(\s+or\s+.*)?\)\s*$", her["expr"])
    if not guard:
        sys.exit("fig23: HighErrorRate의 식에서 unless 절을 찾지 못했다. 그림을 고쳐야 한다")

    def rule_box(x, y, name, w=230, sw=1.2):
        if name not in rules:
            sys.exit(f"fig23: 억제 규칙이 가리키는 {name}이 규칙 파일에 없다")
        f.box(x, y, w, 58, [name, f"for {dur_ko(rules[name]['for'])} · {rules[name]['severity']}"], sw=sw)

    row_h, top = 112, 70
    g2 = top + len(inhibits) * row_h + 58
    f = Fig(1320, g2 + 150 + 200)
    f.group(20, 30, 1280, len(inhibits) * row_h + 56, "Alertmanager의 inhibit_rules · 통지 단계에서 막는다 (observability/alertmanager.yml)")
    for cx, head in ((165, "원인 알림"), (625, "억제되는 증상 알림"), (1130, "먼저 도착하기 위한 설정값")):
        f.text(cx, 74, head, size=12, weight="bold")
    for i, rule in enumerate(inhibits):
        y = top + i * row_h + 40
        f.text(40, y - 10, f"규칙 {i + 1}: {rule['why']}", size=11.5, anchor="start", fill=SUB)
        rule_box(40, y, rule["source"], w=250, sw=2.4)
        f.arrow([(290, y + 29), (500, y + 29)], sw=1.5, label="억제", label_at=(395, y + 22))
        f.text(395, y + 46, f"{' · '.join(rule['equal'])} 라벨이 같을 때만" if rule["equal"] else "라벨 조건 없음(모든 호스트)", size=11, fill=SUB)
        for j, target in enumerate(rule["targets"]):
            rule_box(500 + j * 250, y, target)
        src_for = rules[rule["source"]]["for"]
        tgt_fors = sorted({rules[t]["for"] for t in rule["targets"]}, key=dur_seconds)
        f.text(1000, y + 22, f"원인 for {dur_ko(src_for)}", size=11.5, anchor="start")
        f.text(1000, y + 42, f"증상 for {' · '.join(dur_ko(t) for t in tgt_fors)}, 통지는 + group_wait {group_wait}", size=11.5, anchor="start")

    f.group(20, g2, 1280, 150, "규칙 식의 unless 절 · 알림이 생기기 전에 막는다 (observability/rules/ti.yml, vmalert가 평가)")
    y = g2 + 56
    window = dur_ko(guard.group(3))
    f.box(40, y, 250, 58, [f"최근 {window} 안에 DB가 내려간 적 있음", guard.group(1)], sw=2.4)
    f.arrow([(290, y + 29), (500, y + 29)], sw=1.5, label="unless on ()", label_at=(395, y + 22))
    f.text(395, y + 46, "모든 호스트에 적용", size=11, fill=SUB)
    rule_box(500, y, "HighErrorRate")
    if guard.group(4):
        f.text(40, y + 74, "또는 같은 기간에 DB 서버의 수집이 내려간 적 있음(12/2 추가)", size=11, fill=SUB, anchor="start")
    runs = comparison_runs(comp).get("db-down")
    f.text(760, y + 12, "억제는 원인 알림이 발생 중일 때만 걸린다. DB가 돌아와 억제가 풀려도", size=11.5, anchor="start")
    f.text(760, y + 30, "1분 평균 오류율에는 장애의 흔적이 남는다.", size=11.5, anchor="start")
    if runs:
        said = []
        for r in runs[1]:
            ts = [t for t, al in r["firing"] if any(a == "HighErrorRate" for a, _ in al)]
            has = "unless" in alert_rules(f"docs/reports/alerts/{r['run']}/rules-used.yml")["HighErrorRate"]["expr"]
            said.append(f"{run_tag(r['run'])}(unless 절 {'있음' if has else '없음'}): "
                        + (f"되돌린 뒤 {ts[0] - r['restore']:.1f}초에 통지" if ts else "통지 0건"))
        f.text(760, y + 54, "db-down의 HighErrorRate 통지 (실행별 원자료)", size=11.5, anchor="start", weight="bold")
        f.text(760, y + 72, "  →  ".join(said), size=11.5, anchor="start")

    ny = g2 + 150 + 36
    first = inhibits[0]
    src, tgt = first["source"], first["targets"][0]
    notes = [f"억제가 걸리려면 증상 통지가 나가기 전에 원인 알림이 Alertmanager에 와 있어야 한다. 증상 알림은 for가 끝난 뒤에도 group_wait {group_wait}를 기다렸다가 통지된다.",
             f"{src}는 for {dur_ko(rules[src]['for'])}, {tgt}는 for {dur_ko(rules[tgt]['for'])}다. 원인의 for를 증상보다 짧게 두고 group_wait로 여유를 더했다. "
             "지표가 갱신·수집되는 시점의 차이는 이 설정값에 들어 있지 않다."]
    if runs:
        b = runs[0]
        base = alert_rules("observability/baseline/ti.yml")
        if src in b["first"] and tgt in b["first"]:
            order = "증상이 먼저 왔다" if b["first"][tgt] < b["first"][src] else "원인이 먼저 왔다"
            notes.append(f"기준선(for {dur_ko(base[src]['for'])} 대 {dur_ko(base[tgt]['for'])}, group_wait "
                         f"{dur_ko(alertmanager_setting('group_wait', 'observability/baseline/alertmanager.yml'))}, 억제 규칙 없음)의 db-down에서는 "
                         f"{tgt} {b['first'][tgt]}초, {src} {b['first'][src]}초로 {order}.")
        held = [run_tag(r["run"]) for r in runs[1] if tgt in (r["suppressed"] or {})]
        if held:
            notes.append(f"개선 뒤 db-down 실행 {len(runs[1])}번 가운데 {len(held)}번({', '.join(held)})에서 {tgt}가 억제됐다(그림 22). 실행 수가 적어 늘 그렇다고 말할 수는 없다.")
    for k, line in enumerate(notes):
        f.text(660, ny + k * 22, line, size=12, fill=SUB)
    f.text(660, ny + len(notes) * 22 + 4, "억제 규칙, for, 심각도, group_wait, unless 절은 이 스크립트가 설정 파일에서 읽었다. 통지 시각은 docs/reports/alerts/의 실행 원자료에서 계산했다.",
           size=11.5, fill=SUB)
    f.caption("그림 23. 억제 구조: 원인이 알려진 동안 증상은 따로 알리지 않는다 (굵은 선: 원인, 화살표: 억제하는 방향)")
    f.save("fig23-inhibition.svg")


# ---------------------------------------------------------------------------
# 6단계: 보안 하드닝과 드리프트 점검
# ---------------------------------------------------------------------------
# 강화 지수와 지적 항목은 docs/reports/hardening/의 전후 결과에서, 훈련 결과는 docs/reports/drift/의
# 훈련 파일에서 읽는다. 지표 이름, 알림 규칙, 타이머 시각도 스크립트와 설정 파일에서 읽는다.
HARDENING = REPORTS / "hardening"
DRIFT = REPORTS / "drift"

# Lynis 검사 ID의 뜻. 결과 파일에는 ID만 있다. 뜻은 Lynis의 검사 목록에 적힌 이름을 줄여 옮긴 것이고,
# 이 VM들에서 Lynis가 낸 문장을 읽어 대조한 것은 아니다. 여기 없는 ID는 뜻 없이 ID만 적는다.
LYNIS_ID_KO = {
    "KRNL-5820": "코어 덤프 설정",
    "AUTH-9286": "비밀번호 수명",
    "AUTH-9328": "기본 umask",
    "USB-1000": "USB 저장 장치",
    "FILE-7524": "파일 권한",
    "SSH-7408": "SSH 서버 설정값",
    "PKGS-7392": "밀린 보안 업데이트",
}


def lynis_id(i):
    return f"{i} {LYNIS_ID_KO[i]}" if i in LYNIS_ID_KO else i


def site_roles(path="ansible/site.yml"):
    """site.yml이 실제로 쓰는 역할을 [(플레이 이름, 역할)]로 읽는다. 디렉터리만 있고 쓰이지 않는 역할은 세지 않는다."""
    out, play, in_roles = [], "", False
    for raw in (ROOT / path).read_text(encoding="utf-8").splitlines():
        if raw.startswith("- name:"):
            play, in_roles = raw.split(":", 1)[1].strip(), False
        elif raw.strip() == "roles:":
            in_roles = True
        elif in_roles:
            item = re.match(r"\s+- (\w+)\s*$", raw)
            if item:
                out.append((play, item.group(1)))
            elif raw.strip() and not raw.strip().startswith("#"):
                in_roles = False
    if not out:
        sys.exit(f"{path}에서 역할을 읽지 못했다")
    return out


def range_ko(values, unit=""):
    lo, hi = min(values), max(values)
    return f"{lo}{unit}" if lo == hi else f"{lo}~{hi}{unit}"


def hardening_audit():
    """before.json과 after.json을 호스트별로 견준다. 둘 중 하나라도 없으면 None."""
    paths = [HARDENING / "before.json", HARDENING / "after.json"]
    if not all(p.exists() for p in paths):
        return None
    before, after = (load_json(p) for p in paths)
    if sorted(before) != sorted(after):
        sys.exit("fig24: before.json과 after.json의 호스트가 다르다")
    rows = []
    for host in sorted(before):
        b, a = before[host], after[host]
        # 같은 ID가 여러 번 나온다(SSH-7408은 설정값 하나마다 한 건). 건수와 ID 종류를 따로 센다.
        cb, ca = ({i: x["suggestions"].count(i) for i in x["suggestions"]} for x in (b, a))
        rows.append({
            "host": host,
            "index": (int(b["hardening_index"]), int(a["hardening_index"])),
            "suggestions": (len(b["suggestions"]), len(a["suggestions"])),
            "ids": (len(cb), len(ca)),
            "warnings": (b["warnings"], a["warnings"]),
            "tests": (int(b["tests_performed"]), int(a["tests_performed"])),
            "version": (b["lynis_version"], a["lynis_version"]),
            "gone": sorted(set(cb) - set(ca)),
            "new": sorted(set(ca) - set(cb)),
            "fewer": {i: (cb[i], ca[i]) for i in cb if i in ca and ca[i] < cb[i]},
            "more": {i: (cb[i], ca[i]) for i in cb if i in ca and ca[i] > cb[i]},
        })
    return rows


def fig24_hardening_index(rows):
    n = len(rows)
    row_h, top = 54, 104
    axis_y = top + n * row_h - 14
    x0, x1 = 170, 670

    def sx(v):
        return x0 + v * (x1 - x0) / 100

    f = Fig(1180, axis_y + 440)
    f.text(20, 34, "(가) Lynis 강화 지수 (hardening index, 0~100)", size=12.5, anchor="start", weight="bold")
    f.rect(470, 22, 18, 13, sw=2.2, rx=0)
    f.text(496, 34, "전 (before.json)", size=11.5, anchor="start")
    f.rect(620, 22, 18, 13, sw=1.2, rx=0, fill="#000000")
    f.text(646, 34, "후 (after.json)", size=11.5, anchor="start")
    cols = [(790, "지적(suggestion) 건수"), (950, "경고(warning) 건수"), (1090, "검사 수")]
    for cx, head in cols:
        f.text(cx, 68, head, size=12, weight="bold", fit=146)
    f.text(20, 68, "VM", size=12, anchor="start", weight="bold")

    for i, r in enumerate(rows):
        ry = top + i * row_h
        f.text(20, ry + 4, r["host"], size=12.5, anchor="start", weight="bold")
        (ib, ia), (sb, sa), (tb, ta) = r["index"], r["suggestions"], r["tests"]
        f.rect(x0, ry - 17, sx(ib) - x0, 14, sw=2.2, rx=0)
        f.text(sx(ib) + 10, ry - 5.5, str(ib), size=12, anchor="start", weight="bold")
        f.rect(x0, ry + 3, sx(ia) - x0, 14, sw=1.2, rx=0, fill="#000000")
        f.text(sx(ia) + 10, ry + 14.5, str(ia), size=12, anchor="start", weight="bold")
        f.text(cols[0][0], ry + 4, f"{sb} → {sa}", size=12)
        f.text(cols[1][0], ry + 4, f"{len(r['warnings'][0])} → {len(r['warnings'][1])}", size=12)
        f.text(cols[2][0], ry + 4, str(tb) if tb == ta else f"{tb} → {ta}", size=12)
    f.line(x0, top - 26, x0, axis_y, sw=1.2)
    f.line(x0, axis_y, x1, axis_y, sw=1.5)
    for v in range(0, 101, 20):
        f.line(sx(v), axis_y - 5, sx(v), axis_y + 5)
        f.text(sx(v), axis_y + 22, str(v), size=11.5)
    f.text(x1 + 14 + UNIT_PAD, axis_y + 22, "강화 지수", size=11.5, anchor="start", fill=SUB)

    # (나) 지적 항목의 변화. 호스트마다 다를 수 있으므로 모든 호스트에 공통인 것과 일부에만 있는 것을 가른다.
    def common(key):
        sets = [set(r[key]) for r in rows]
        return sorted(set.intersection(*sets)), sorted(set.union(*sets) - set.intersection(*sets))

    gone_all, gone_some = common("gone")
    fewer_all, fewer_some = common("fewer")
    new_any = sorted({i for r in rows for i in r["new"]} | {i for r in rows for i in r["more"]})
    warn_left = sorted({w for r in rows for w in r["warnings"][1]})
    warn_gone = sorted({w for r in rows for w in r["warnings"][0]} - set(warn_left))

    sy = axis_y + 52
    f.line(20, sy, 1160, sy, sw=1, stroke="#555555")
    f.text(20, sy + 32, "(나) 전후로 달라진 지적 항목 (Lynis 검사 ID, 전후 결과의 suggestions[]를 견줘 계산)", size=12.5, anchor="start", weight="bold")
    by, bh = sy + 52, 150
    lines = [f"사라진 지적: ID {len(gone_all)}종 (VM {n}대 모두)"] + [lynis_id(i) for i in gone_all]
    if gone_some:
        lines.append("일부 VM만: " + ", ".join(gone_some))
    f.box(20, by, 360, bh, lines, sw=2.4)
    lines = ["같은 ID인데 건수가 준 지적"]
    for i in fewer_all:
        pairs = sorted({r["fewer"][i] for r in rows})
        lines.append(f"{lynis_id(i)}: " + " / ".join(f"{b}건 → {a}건" for b, a in pairs))
    if fewer_some:
        lines.append("일부 VM만: " + ", ".join(fewer_some))
    if not fewer_all and not fewer_some:
        lines.append("없음")
    lines += ["", "새로 생기거나 늘어난 지적", ", ".join(new_any) if new_any else "없음"]
    f.box(400, by, 360, bh, lines)
    lines = ["남은 것 (후)",
             f"지적 {range_ko([r['suggestions'][1] for r in rows], '건')} · ID {range_ko([r['ids'][1] for r in rows], '종')} (VM별)",
             "하나씩 검토하지 않았다", "",
             "경고 " + (", ".join(lynis_id(w) for w in warn_left) if warn_left else "없음"),
             f"VM {sum(1 for r in rows if r['warnings'][1])}대에 남아 있다" + (f" · 사라진 경고 {', '.join(warn_gone)}" if warn_gone else "")]
    f.box(780, by, 380, bh, lines)

    ny = by + bh + 36
    versions = sorted({v for r in rows for v in r["version"]})
    idx_b, idx_a = [r["index"][0] for r in rows], [r["index"][1] for r in rows]
    notes = [f"강화 지수는 {range_ko(idx_b)}에서 {range_ko(idx_a)}로 올랐다. 이 지수는 Lynis라는 도구 하나가 자기 검사 항목"
             f"(VM당 {range_ko([t for r in rows for t in r['tests']], '개')})으로 매긴 점수다.",
             "CIS 벤치마크 준수율이 아니다. 벤치마크 항목과 하나씩 대조하지 않았고 준수율을 계산하지 않았다.",
             f"전과 후를 각각 한 번 잰 값이다(Lynis {', '.join(versions)}, lynis audit system --quick). "
             "지적 1건은 결과의 suggestion[] 한 줄이며 같은 ID가 여러 줄일 수 있다."]
    for k, line in enumerate(notes):
        f.text(590, ny + k * 22, line, size=12, weight="bold" if k == 1 else "normal", fill=INK if k == 1 else SUB)
    f.text(590, ny + len(notes) * 22 + 4, "값은 이 스크립트가 docs/reports/hardening/before.json과 after.json에서 읽고 계산했다. "
           "ID 옆의 뜻은 Lynis 검사 목록의 이름을 줄인 것이다.", size=11.5, fill=SUB)
    f.caption("그림 24. 하드닝 전후의 Lynis 강화 지수와 지적 항목 (흰색: 전, 검정: 후, 굵은 선: 사라진 지적)")
    f.save("fig24-hardening-lynis.svg")


def user_timer(name):
    """호스트의 사용자 systemd에서 타이머가 켜져 있는지와 예정 시각에 돈 적이 있는지를 조회한다.

    유닛 파일이 레포에 있다는 것과 호스트에 설치돼 있다는 것은 다르므로 실제 상태를 묻는다.
    반환: (켜져 있고 활성인가, 예정 시각에 한 번이라도 돌았는가). 조회하지 못하면 (False, False).
    """
    try:
        out = subprocess.run(["systemctl", "--user", "show", name, "-p", "UnitFileState", "-p", "ActiveState",
                              "-p", "LastTriggerUSec"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return False, False
    props = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
    installed = props.get("UnitFileState") == "enabled" and props.get("ActiveState") == "active"
    return installed, installed and props.get("LastTriggerUSec", "") not in ("", "n/a")


def fig25_drift_flow():
    script = (ROOT / "scripts/drift-check.sh").read_text(encoding="utf-8")
    # 스크립트 안에서 지표 이름이 jq 문자열의 "\n" 바로 뒤에 붙어 나오므로 낱말 경계(\b)를 쓰지 않는다.
    metrics = list(dict.fromkeys(re.findall(r"ti_drift_\w+", script)))
    rule = alert_rule("ConfigDrift")
    used = [m for m in metrics if m in rule["expr"]]
    if not used:
        sys.exit("fig25: ConfigDrift의 식이 drift-check.sh가 넣는 지표를 쓰지 않는다. 그림을 고쳐야 한다")
    unused = [m for m in metrics if m not in used]
    if "--check --diff" not in script:
        sys.exit("fig25: drift-check.sh가 더는 --check --diff로 돌지 않는다. 그림을 고쳐야 한다")
    window = dur_ko(re.search(r"\[(\w+)\]", rule["expr"]).group(1))
    at = setting("backup/systemd/ti-drift-check.timer", r"^OnCalendar=\*-\*-\* (\d\d:\d\d):\d\d Asia/Seoul")
    vm_port, sink_port = group_var("vm_port"), group_var("alert_sink_port")

    f = Fig(1240, 900)
    # 시작하는 두 가지 길. 타이머는 호스트에서 조회해, 설치돼 있지 않으면 점선으로 그린다.
    timer_on, timer_fired = user_timer("ti-drift-check.timer")
    timer_state = ("설치함 · 예정 시각에 돈 적 있음" if timer_fired else "설치함 · 예정 실행은 아직 없음") if timer_on else "유닛만 있고 설치 전"
    f.box(20, 62, 210, 50, ["make drift", "사람이 실행"])
    f.box(20, 132, 210, 66, ["ti-drift-check.timer", f"매일 {at} (한국 시각)", timer_state], dashed=not timer_on)
    f.arrow([(230, 87), (255, 87), (255, 112), (280, 112)])
    f.arrow([(230, 165), (255, 165), (255, 142), (280, 142)], dashed=not timer_on)
    f.text(20, 34, "scripts/drift-check.sh 한 번의 실행", size=12.5, anchor="start", weight="bold")

    y1, h1 = 70, 114
    f.box(280, y1, 290, h1, ["① Ansible 점검 모드", "ansible-playbook site.yml --check --diff",
                             "모든 VM · 적용하면 바뀔 것만 계산한다", "아무것도 바꾸지 않는다"], sw=2.4)
    f.box(610, y1, 290, h1, ["② 호스트별로 모으기 · drift_report.py", "changed: 어긋난 작업과 그 차이(diff)",
                             "failed: 점검 모드에서 실패한 작업", "하나라도 있으면 drift = true"])
    f.box(940, y1, 260, h1, ["③ 리포트", "docs/reports/drift/<실행 ID>.json", "<실행 ID>.md · latest.md",
                             "어긋남이 있으면 종료 코드 1"])
    f.arrow([(570, y1 + h1 / 2), (610, y1 + h1 / 2)])
    f.arrow([(900, y1 + h1 / 2), (940, y1 + h1 / 2)])

    y2, h2 = 270, 124
    f.box(20, y2, 310, h2, ["④ 지표 밀어 넣기"] + [m + ("{host}" if m in used else "") for m in metrics]
          + [f"→ VictoriaMetrics :{vm_port} (import)"])
    expr = rule["expr"].split(" + ")
    f.box(370, y2, 500, h2, ["⑤ 알림 규칙 ConfigDrift · vmalert"] + [expr[0]] + ["+ " + e for e in expr[1:]]
          + [f"for {dur_ko(rule['for'])} · {rule['severity']} · 마지막 값을 {window} 거슬러 읽는다"])
    f.box(910, y2, 290, h2, ["⑥ 통지", "Alertmanager → 알림 수신기", f"127.0.0.1:{sink_port} · JSONL 한 줄",
                             "요약에 호스트와 작업 수,", "latest.md 경로가 들어 있다"])
    f.arrow([(755, y1 + h1), (755, 226), (175, 226), (175, y2)], label="호스트별 changed · failed 작업 수", label_at=(465, 220))
    f.arrow([(330, y2 + h2 / 2), (370, y2 + h2 / 2)])
    f.arrow([(870, y2 + h2 / 2), (910, y2 + h2 / 2)], sw=2.4)

    y3 = 470
    f.box(400, y3, 440, 70, ["⑦ 사람의 판단", "latest.md의 작업 이름과 차이를 읽고", "코드와 VM 가운데 어느 쪽이 맞는지 정한다"], sw=2.4)
    f.arrow([(1055, y2 + h2), (1055, y3 + 35), (840, y3 + 35)], label="알림을 받는다", label_at=(1055, 440))
    f.arrow([(1200, y1 + h1 / 2), (1222, y1 + h1 / 2), (1222, y3 + 55), (840, y3 + 55)], label="리포트를 읽는다", label_at=(1130, y3 + 49))
    f.line(620, y3 + 70, 620, y3 + 92)
    f.line(330, y3 + 92, 910, y3 + 92)
    y4 = 590
    for x in (330, 910):
        f.arrow([(x, y3 + 92), (x, y4)])
    f.box(110, y4, 440, 84, ["코드가 맞다", "누군가 VM의 설정을 손으로 바꿨다", "make config로 코드의 상태로 되돌린다"])
    f.box(690, y4, 440, 84, ["VM 쪽 변경이 맞다", "필요해서 바꾼 것이다", "Ansible 역할에 반영하고 make config로 적용한다"])
    y5 = 712
    f.box(400, y5, 440, 54, ["다시 make drift", "어긋남 없음(종료 코드 0)이면 지표가 0이 되어 알림이 해소된다"])
    f.arrow([(330, y4 + 84), (330, y5 + 27), (400, y5 + 27)])
    f.arrow([(910, y4 + 84), (910, y5 + 27), (840, y5 + 27)])

    notes = ["점검 모드는 Ansible 작업이 선언한 상태만 본다. 코드에 없는 것이 VM에 더해진 경우는 보지 못한다(그림 26).",
             (f"야간 타이머가 매일 {at}에 점검을 돌린다" + ("." if timer_fired else "(그림을 그린 시점에 예정 시각에 스스로 돈 기록은 아직 없다).")
              if timer_on else "야간 타이머는 설치하지 않았다(점선). 지금은 사람이 make drift를 돌려야 점검된다.")
             + f" 점검이 돌지 않으면 ConfigDrift는 마지막 값({window} 안)만 보고 판단한다."]
    if unused:
        notes.append(f"{', '.join(unused)}는 넣기만 하고 아직 어느 알림 규칙도 쓰지 않는다. 점검이 멈춘 것을 알리는 규칙은 없다.")
    for k, line in enumerate(notes):
        f.text(620, 800 + k * 22, line, size=12, fill=SUB)
    f.caption("그림 25. 드리프트 점검의 흐름: 코드와 실제 설정을 대조해 리포트·지표·알림으로 남기고 사람이 방향을 정한다"
              + ("" if timer_on else " (점선: 설치 전)"))
    f.save("fig25-drift-check-flow.svg")


# 주입한 어긋남과 점검이 잡은 작업을 잇는 기준.
# 훈련 결과의 first_check.found는 호스트별 작업 이름만 담고 있어, 어느 주입을 잡은 것인지는 적혀 있지 않다.
# 호스트만으로는 가를 수 없다. ti-db-1에는 두 건(timer-stopped, extra-fw-rule)을 넣었는데 잡힌 작업은
# "walg : 백업 타이머 켜기" 하나다. 그래서 주입마다 "그 설정을 관리하는 Ansible 작업의 이름"에 들어 있는 말을
# 적어 두고, 같은 호스트에서 그 말이 든 작업이 잡혔을 때만 잡은 것으로 본다. 근거:
#   sshd-file      10-ti-hardening.conf를 쓰는 작업은 "common : SSH 보안 설정"이고, 그 변경이 "Restart ssh" 핸들러를 부른다
#   crontab-mode   /etc/crontab의 권한은 "hardening : 예약 작업 설정의 권한 (Configure cron)"이 관리한다
#   timer-stopped  ti-pg-backup-full.timer는 "walg : 백업 타이머 켜기"가 started로 선언한다
#   audit-rules    커널의 규칙 수는 auditd 역할의 "적재 결과 확인"이 파일과 견준다(점검 모드에서는 적재를 건너뛰어 실패로 드러난다)
#   sysctl-runtime send_redirects는 "hardening : 커널 매개변수 …"가 관리한다
#   extra-fw-rule  DB 서버의 5432 규칙은 "postgresql : 웹 서버에서 오는 DB 접속만 허용"이, 기본 정책은 common의 "방화벽 …"이 관리한다.
#                  ti-db-1에서 잡힌 작업에 이 이름들이 없으므로 잡히지 않은 것이다.
DRIFT_TASK_HINT = {
    "sshd-file": r"SSH|ssh",
    "crontab-mode": r"예약 작업|cron",
    "timer-stopped": r"타이머",
    "audit-rules": r"^auditd :",
    "sysctl-runtime": r"커널 매개변수",
    "extra-fw-rule": r"방화벽|ufw|DB 접속|5432",
}
# 동작 확인(smoke)의 실패 항목과 주입을 잇는 기준. "호스트에서 DB 5432 차단"은 호스트에서 DB 서버의 5432에
# 직접 접속해 보는 시험이고(scripts/smoke-test.sh), extra-fw-rule은 DB 서버에서 ufw allow 5432/tcp를 실행한다
# (chaos/drift-drill.sh, 아래에서 명령을 읽어 확인한다). 다른 주입은 smoke의 어느 항목과도 닿지 않는다.
SMOKE_CHECK_HINT = {"extra-fw-rule": r"5432"}


def latest_drift_drill():
    """가장 최근 드리프트 훈련 (실행 ID, 결과, 같은 결과를 낸 훈련 수, 전체 훈련 수). 없으면 None."""
    found = sorted(p for p in DRIFT.glob("drill-*.json") if re.fullmatch(r"drill-\d{8}-\d{6}\.json", p.name))
    if not found:
        return None
    runs = [load_json(p) for p in found]

    def outcome(d):
        return (d["injected"], d["first_check"]["found"], d["smoke_while_drifted"], d["after_make_config"], d["second_check"]["drift"])

    return runs[-1], sum(1 for d in runs if outcome(d) == outcome(runs[-1])), len(runs)


def config_log_changes(run_id):
    """훈련의 되돌리기(make config) 기록에서 changed가 난 (호스트, 작업 이름). 기록이 없으면 None."""
    path = DRIFT / f"drill-{run_id}-config.log"
    if not path.exists():
        return None
    out, task = set(), ""
    for line in path.read_text(encoding="utf-8").splitlines():
        head = re.match(r"(?:TASK|RUNNING HANDLER) \[(.*?)\] \*", line)
        if head:
            task = head.group(1)
        hit = re.match(r"changed: \[([\w-]+)\]", line)
        if hit:
            out.add((hit.group(1), task))
    return out


def drift_drill_rows(drill):
    """주입 하나마다 (주입, 점검이 잡은 작업들, smoke가 잡은 항목들, make config가 바꾼 작업들 또는 None)."""
    run_id = drill["run_id"]
    first = load_json(DRIFT / f"{drill['first_check']['file']}.json")
    found = {h["host"]: h["changed"] + h["failed"] for h in drill["first_check"]["found"]}
    # 훈련 파일의 found는 점검 결과 파일에서 뽑은 것이다. 원본과 같은지 대조한다.
    origin = {h: [t["task"] for t in v["changed"] + v["failed"]] for h, v in first["hosts"].items() if v["changed"] or v["failed"]}
    if found != origin:
        sys.exit(f"fig26: 훈련 파일의 first_check.found가 {drill['first_check']['file']}.json과 다르다")
    failed_tasks = {(h["host"], t) for h in drill["first_check"]["found"] for t in h["failed"]}
    # failed_checks에는 smoke의 마지막 줄("결과: 실패 항목 있음")도 섞여 있다. 훈련 스크립트의 grep이 그 줄까지 잡는다. 항목이 아니므로 뺀다.
    smoke_failed = [c for c in drill["smoke_while_drifted"]["failed_checks"] if not c.startswith("결과:")]
    changed_by_config = config_log_changes(run_id)
    commands = {}
    for line in (ROOT / "chaos/drift-drill.sh").read_text(encoding="utf-8").splitlines():
        parts = line.strip().strip('"').split("|", 4)
        if len(parts) == 5 and parts[0] in DRIFT_TASK_HINT:
            commands[parts[0]] = parts[4]
    if "5432" not in commands.get("extra-fw-rule", "5432"):
        sys.exit("fig26: extra-fw-rule의 명령이 5432를 여는 것이 아니다. SMOKE_CHECK_HINT를 고쳐야 한다")

    rows, claimed = [], set()
    for inj in drill["injected"]:
        if inj["name"] not in DRIFT_TASK_HINT:
            sys.exit(f"fig26: 주입 {inj['name']}을 어느 작업이 관리하는지 DRIFT_TASK_HINT에 없다. 그림을 고쳐야 한다")
        hint = DRIFT_TASK_HINT[inj["name"]]
        tasks = [t for t in found.get(inj["host"], []) if re.search(hint, t)]
        claimed |= {(inj["host"], t) for t in tasks}
        smoke = [c for c in smoke_failed if inj["name"] in SMOKE_CHECK_HINT and re.search(SMOKE_CHECK_HINT[inj["name"]], c)]
        reverted = None if changed_by_config is None else sorted(t for h, t in changed_by_config if h == inj["host"] and re.search(hint, t))
        rows.append({"inj": inj, "tasks": tasks, "failed": [t for t in tasks if (inj["host"], t) in failed_tasks],
                     "smoke": smoke, "reverted": reverted})
    stray = {(h, t) for h, ts in found.items() for t in ts} - claimed
    if stray:
        sys.exit(f"fig26: 점검이 잡았는데 어느 주입에도 잇지 못한 작업이 있다: {sorted(stray)}")
    if changed_by_config is not None:
        extra = changed_by_config - {(r["inj"]["host"], t) for r in rows for t in r["reverted"]}
        if extra:
            sys.exit(f"fig26: make config가 주입과 무관한 작업을 바꿨다: {sorted(extra)}")
    unmatched = [c for c in smoke_failed if not any(c in r["smoke"] for r in rows)]
    if unmatched:
        sys.exit(f"fig26: smoke 실패 항목을 어느 주입에도 잇지 못했다: {unmatched}")
    return rows


def short_task(name):
    """'hardening : 커널 매개변수 (Network Configuration, …)' → 'hardening : 커널 매개변수'. 괄호 안은 벤치마크 절 제목이다."""
    return re.sub(r"\s*\([A-Z][^)]*\)\s*$", "", name)


def fig26_drift_drill(drill, same, total):
    rows = drift_drill_rows(drill)
    after, second = drill["after_make_config"], drill["second_check"]
    xs = [20, 330, 450, 770, 1000, 1220]
    heads = ["주입한 어긋남", "VM", "드리프트 점검 (make drift)", "동작 확인 (make smoke)", "make config가 되돌렸나"]
    top, row_h = 54, 70
    f = Fig(1240, top + 40 + len(rows) * row_h + 250)
    f.text(20, 34, f"드리프트 훈련 {drill['run_id']}: 손으로 {len(rows)}군데를 어긋나게 만든 뒤 무엇이 잡았는가", size=12.5, anchor="start", weight="bold")
    f.rect(xs[0], top, xs[-1] - xs[0], 40, rx=0, fill="#eeeeee")
    for x, head in zip(xs, heads):
        f.text(x + 14, top + 25, head, size=12.5, anchor="start", weight="bold")

    def mark(x, y, ok, head, sub=None):
        """검은 원은 잡음·되돌림, ✕는 잡지 못함·남음."""
        if ok:
            f.dot(x + 22, y - 4, r=6, fill="#000000")
        else:
            f.cross(x + 22, y - 4, r=6)
        f.text(x + 40, y, head, size=12.5, anchor="start", weight="bold")
        for k, line in enumerate(sub or []):
            f.text(x + 40, y + 18 + k * 15, line, size=10.5, anchor="start", fill=SUB)

    for i, r in enumerate(rows):
        y = top + 40 + i * row_h
        inj, caught = r["inj"], bool(r["tasks"])
        f.rect(xs[0], y, xs[-1] - xs[0], row_h, rx=0, fill="#ffffff" if caught else "#eeeeee")
        f.text(xs[0] + 14, y + 30, inj["kind"], size=12.5, anchor="start", weight="bold")
        f.text(xs[0] + 14, y + 50, inj["name"], size=11, anchor="start", fill=SUB)
        f.text(xs[1] + 14, y + 38, inj["host"], size=12, anchor="start")
        ty = y + (30 if len(r["tasks"]) < 2 else 24)
        if caught:
            how = "실패한 작업으로 잡음" if r["failed"] else "잡음"
            mark(xs[2], ty, True, how, [short_task(t) for t in r["tasks"]])
        else:
            mark(xs[2], ty, False, "놓침", [f"{inj['host']}에서 잡힌 작업에 방화벽 작업이 없다"])
        if r["smoke"]:
            mark(xs[3], y + 30, True, "잡음", [f"실패: {c}" for c in r["smoke"]])
        else:
            mark(xs[3], y + 30, False, "잡지 못함", ["실패한 항목 없음"])
        if inj["name"] == "extra-fw-rule":
            left = after["extra_firewall_rule_still_present"]
            mark(xs[4], y + 30, not left, "규칙이 그대로 남음" if left else "규칙이 없어짐",
                 ["훈련 스크립트가 직접 지웠다"] if left else None)
        elif r["reverted"] is None:
            mark(xs[4], y + 30, not second["drift"], "되돌림" if not second["drift"] else "남음", ["근거: 재점검에서 어긋남 없음"])
        else:
            sub = ["적용 기록에 changed"] if r["reverted"] else ["적용 기록에 changed 없음"]
            if inj["name"] == "sysctl-runtime":
                sub = [f"실행 중 값이 {after['send_redirects_runtime_value']}으로 돌아옴"]
            mark(xs[4], y + 30, bool(r["reverted"]), "되돌림" if r["reverted"] else "되돌리지 못함", sub)
    bottom = top + 40 + len(rows) * row_h
    for x in xs[1:-1]:
        f.line(x, top, x, bottom, sw=1)
    # 점검이 놓친 줄은 굵은 테두리로 두른다.
    for i, r in enumerate(rows):
        if not r["tasks"]:
            f.rect(xs[0], top + 40 + i * row_h, xs[-1] - xs[0], row_h, rx=0, sw=2.6, fill="none")

    n = len(rows)
    n_check = sum(1 for r in rows if r["tasks"])
    n_smoke = sum(1 for r in rows if r["smoke"])
    only_smoke = [r["inj"]["name"] for r in rows if r["smoke"] and not r["tasks"]]
    neither = [r["inj"]["name"] for r in rows if not r["smoke"] and not r["tasks"]]
    ny = bottom + 38
    f.text(620, ny, f"주입 {n}건 가운데 드리프트 점검이 {n_check}건, 동작 확인이 {n_smoke}건을 잡았다. "
           + (f"점검이 놓친 {', '.join(only_smoke)}은 동작 확인만 잡았다. " if only_smoke else "")
           + (f"둘 다 놓친 것: {', '.join(neither)}." if neither else "둘 다 놓친 것은 없다."), size=12.5, weight="bold")
    notes = ["놓친 이유: Ansible의 방화벽 작업은 '있어야 할 규칙이 있는가'만 확인한다. '없어야 할 규칙'이 더해진 것은 점검도 make config도 보지 않는다.",
             "동작 확인이 잡은 것은 호스트에서 DB 포트에 실제로 접속해 보는 시험이 있었기 때문이다. 코드에 없는 다른 추가(계정, 패키지, 서비스)는 넣어 보지 않았다.",
             f"make config 뒤 다시 점검한 결과({second['file']}.json)는 " + ("어긋남 있음" if second["drift"] else "어긋남 없음") + f", 종료 코드 {second['exit_code']}다. "
             "방화벽 규칙은 점검이 보지 못하므로 이 판정과 무관하다.",
             "검은 원: 잡음 · 되돌림. ✕: 잡지 못함 · 남음. 회색 줄: 점검이 놓친 주입. 점검 칸의 작은 글씨는 점검이 어긋났다고 보고한 Ansible 작업이다."]
    for k, line in enumerate(notes):
        f.text(620, ny + 26 + k * 22, line, size=12, fill=SUB)
    repeat = f" 훈련은 {total}번 돌렸고 {same}번의 결과가 같았다." if total > 1 else " 훈련은 한 번 돌렸다."
    f.text(620, ny + 26 + len(notes) * 22 + 4, f"값은 이 스크립트가 docs/reports/drift/drill-{drill['run_id']}.json과 같은 실행의 적용 기록(-config.log)에서 읽었다.{repeat}",
           size=11.5, fill=SUB)
    f.caption("그림 26. 드리프트 훈련: 주입한 어긋남마다 점검, 동작 확인, 다시 적용이 한 일 (회색 줄과 굵은 테두리: 점검이 놓친 것)")
    f.save("fig26-drift-drill.svg")


# ---------------------------------------------------------------------------
# 7단계: 로드밸런서와 롤링 패치
# ---------------------------------------------------------------------------
# 점검 주기와 재시도 횟수는 haproxy.cfg.j2와 rolling-patch.yml에서, 측정값은 docs/reports/patch/ 아래 결과 파일에서 읽는다.
PATCH = REPORTS / "patch"
HAPROXY_CFG = "ansible/roles/haproxy/templates/haproxy.cfg.j2"


def haproxy_check():
    """HAProxy 상태 점검 설정(default-server inter/fall/rise)과 재전송 설정."""
    inter = setting(HAPROXY_CFG, r"^\s*default-server\b.*\binter (\w+)")
    out = {
        "inter": dur_ko(inter),
        "fall": setting(HAPROXY_CFG, r"^\s*default-server\b.*\bfall (\d+)"),
        "rise": setting(HAPROXY_CFG, r"^\s*default-server\b.*\brise (\d+)"),
        "retries": setting(HAPROXY_CFG, r"^\s*retries (\d+)"),
        "path": setting(HAPROXY_CFG, r"^\s*option httpchk GET (\S+)"),
        "expect": setting(HAPROXY_CFG, r"^\s*http-check expect status (\d+)"),
    }
    setting(HAPROXY_CFG, r"^\s*(option redispatch)")
    return out


def patch_tasks(path="ansible/rolling-patch.yml"):
    """rolling-patch.yml의 작업을 적힌 순서대로 {이름: 본문}으로 읽는다."""
    text = (ROOT / path).read_text(encoding="utf-8")
    parts = re.split(r"^    - name: (.+)$", text, flags=re.MULTILINE)
    tasks = dict(zip(parts[1::2], parts[2::2]))
    if not tasks:
        sys.exit(f"{path}에서 작업을 읽지 못했다")
    return text, tasks


def fig27_rolling_sequence():
    hc = haproxy_check()
    text, tasks = patch_tasks()
    # 그림의 각 단계가 플레이북에 그대로 있는지 확인한다. 달라졌으면 그림을 그리지 않고 멈춘다.
    need = [
        ("다른 웹 서버가 모두 정상인지 확인", r"show servers state app"),
        ("로드밸런서에서 이 서버 비우기", r"state drain"),
        ("처리 중인 요청이 끝날 때까지 대기", r"print \$5 .*trim == '0'"),
        ("패키지 목록 갱신과 패치 적용", r"upgrade: dist"),
        ("(시험용) 패치가 일으키는 서비스 재시작 재현", r"simulate_restart"),
        ("재부팅", r"reboot_timeout: (\d+)"),
        ("이 서버의 상태 점검이 통과할 때까지 대기", r"/healthz.*status_code: 200"),
        ("로드밸런서에 이 서버 복귀", r"state ready"),
        ("로드밸런서가 이 서버를 정상으로 볼 때까지 대기", r"print \$18 .*trim == 'UP'"),
    ]
    order = list(tasks)
    for name, pattern in need:
        if name not in tasks or not re.search(pattern, tasks[name], re.DOTALL):
            sys.exit(f"fig27: rolling-patch.yml의 '{name}' 작업이 그림과 다르다. 그림을 고쳐야 한다")
    if [n for n in order if n in dict(need)] != [n for n, _ in need]:
        sys.exit("fig27: rolling-patch.yml의 작업 순서가 그림과 다르다. 그림을 고쳐야 한다")
    if not re.search(r"^  serial: 1$", text, re.MULTILINE) or "any_errors_fatal: true" not in text:
        sys.exit("fig27: rolling-patch.yml이 serial 1 · any_errors_fatal이 아니다. 그림을 고쳐야 한다")

    def loop(name):
        body = tasks[name]
        return int(re.search(r"retries: (\d+)", body).group(1)), int(re.search(r"delay: (\d+)", body).group(1))

    def skipped_without_drain(name):
        return bool(re.search(r"when: drain \| bool", tasks[name]))

    drain_only = [n for n, _ in need if skipped_without_drain(n)]
    if drain_only != [need[1][0], need[2][0], need[7][0]]:
        sys.exit(f"fig27: drain=false일 때 건너뛰는 작업이 그림과 다르다: {drain_only}")
    r_sess, d_sess = loop(need[2][0])
    r_health, d_health = loop(need[6][0])
    r_up, d_up = loop(need[8][0])
    reboot_timeout = re.search(r"reboot_timeout: (\d+)", tasks["재부팅"]).group(1)

    f = Fig(1240, 900)
    xs = [130, 450, 770, 1040]
    names = [["운영자 (Ansible)", "호스트 · rolling-patch.yml"], ["로드밸런서 (HAProxy)", "ti-lb-1 · 관리 소켓"],
             ["웹 서버 1", "ti-web-1 · 이번에 패치할 서버"], ["웹 서버 2", "ti-web-2 · 다음 차례"]]
    bottom = 708
    for x, lines in zip(xs, names):
        f.line(x, 70, x, bottom, dashed=True, sw=1, stroke="#777777")
        f.box(x - 115, 20, 230, 50, lines)

    def msg(a, b, y, s, ret=False, dashed=None):
        pad = 4 if xs[a] < xs[b] else -4
        f.arrow([(xs[a] + pad, y), (xs[b] - pad, y)], dashed=ret if dashed is None else dashed, label=s,
                label_at=((xs[a] + xs[b]) / 2, y - 7))

    def note(x, y, s, sw=1.2):
        w = min(text_width(s, 11.5) + 20, 2 * min(x, f.w - x) - 6)
        f.rect(x - w / 2, y - 14 - 10 * (TEXT_SCALE - 1), w, 24 + 24 * (TEXT_SCALE - 1), sw=sw)
        f.text(x, y + 3, s, size=11.5, fill=SUB if sw < 2 else INK, fit=w - 14)

    def section(y, s):
        f.nodes.append({"type": "rectangle", "x": 20, "y": y - 14 - 6 * (TEXT_SCALE - 1), "width": text_width(s, 12.5) + 12, "height": 20 + 8 * (TEXT_SCALE - 1),
                        "props": {"fill": "#ffffff", "stroke": "none"}})
        f.text(24, y, s, size=12.5, anchor="start", weight="bold")

    y_drain, y_ready = 204, 578
    # 웹 서버 2가 혼자 요청을 받는 구간(②~⑦)과 웹 서버 1이 새 요청을 받지 않는 구간(점선). 화살표보다 먼저 그린다.
    f.rect(xs[3] - 7, y_drain, 14, y_ready - y_drain, sw=1.6, rx=0)
    f.text(xs[3] + 18, (y_drain + y_ready) / 2 - 10, "②~⑦ 동안", size=11.5, anchor="start", weight="bold")
    f.text(xs[3] + 18, (y_drain + y_ready) / 2 + 8, "요청을 혼자 받는다", size=11.5, anchor="start", weight="bold")
    f.rect(xs[2] - 7, y_drain, 14, y_ready - y_drain, sw=1.2, rx=0, dashed=True)

    section(98, "(가) ti-web-1 차례 · 한 번에 한 대(serial: 1)")
    msg(0, 1, 130, "① show servers state app")
    note(xs[1], 162, "확인: 다른 웹 서버가 모두 정상 · 아니면 시작하지 않는다", sw=2.4)
    msg(0, 1, y_drain, "② set server app/ti-web-1 state drain")
    f.arrow([(xs[1] + 4, 240), (xs[3] - 9, 240)], label="새 요청은 모두 ti-web-2로 (ti-web-1에는 보내지 않는다)", label_at=((xs[1] + xs[2]) / 2, 233))
    msg(0, 1, 280, f"③ show stat · {d_sess}초마다 최대 {r_sess}번")
    note(xs[1], 312, "확인: ti-web-1의 현재 세션 = 0", sw=2.4)
    msg(0, 2, 354, "④ 패키지 목록 갱신 · 패치 적용 (apt dist-upgrade)")
    msg(0, 2, 390, "(시험용) 앱 · Nginx 재시작 — simulate_restart일 때만", dashed=True)
    msg(0, 2, 426, f"⑤ 재부팅 — 패치가 요구하거나 force_reboot일 때 · 제한 {reboot_timeout}초")
    msg(0, 2, 468, f"⑥ GET /healthz · {d_health}초마다 최대 {r_health}번")
    msg(2, 0, 504, "200", ret=True)
    note(xs[0] + 60, 536, "확인: /healthz가 200 (앱이 DB까지 닿는다)", sw=2.4)
    msg(0, 1, y_ready, "⑦ set server app/ti-web-1 state ready")
    msg(1, 2, 614, f"상태 점검 GET {hc['path']} · {hc['inter']}마다 · {hc['rise']}번 성공하면 복귀")
    msg(0, 1, 654, f"⑧ show stat · {d_up}초마다 최대 {r_up}번")
    note(xs[1], 686, "확인: ti-web-1의 상태 = UP · 그 뒤에 다음 서버로", sw=2.4)
    section(736, "(나) ti-web-2 차례")
    f.text(24 + text_width("(나) ti-web-2 차례", 12.5) + 20, 736,
           "①~⑧을 그대로 되풀이한다. 이번에는 ti-web-1이 요청을 혼자 받는다. 어느 단계든 실패하면 거기서 멈춘다(any_errors_fatal).",
           size=12, anchor="start", fill=SUB)

    notes = [
        f"굵은 테두리가 다음 단계로 넘어가는 조건이다. ③의 세션 수와 ⑧의 상태는 관리 소켓의 show stat에서, ⑥은 호스트가 웹 서버에 직접 요청해 읽는다.",
        f"HAProxy는 {hc['path']}를 {hc['inter']}마다 점검해 {hc['fall']}번 이어서 실패하면 서버를 빼고 {hc['rise']}번 성공하면 다시 넣는다. "
        f"연결하지 못한 요청은 다른 서버로 다시 보낸다(retries {hc['retries']} · redispatch).",
        "비교용 방식(drain=false, 그림 28의 naive)은 ②·③·⑦을 건너뛴다. 서버를 빼는 일을 HAProxy의 상태 점검에만 맡기게 된다.",
        "단계와 값은 ansible/rolling-patch.yml과 haproxy.cfg.j2에서 읽었다. 횟수와 간격은 설정값이며 실제로 걸린 시간은 그림 28에 있다.",
    ]
    for k, line in enumerate(notes):
        f.text(620, 778 + k * 21, line, size=11.5 if k == 3 else 12, fill=SUB)
    f.caption("그림 27. 롤링 패치의 실행 순서: 한 대를 비우고 패치·재부팅·확인한 뒤 되돌린다 (굵은 테두리: 확인 조건, 점선 화살표: 응답 · 시험용)")
    f.save("fig27-rolling-patch-sequence.svg")


def patch_runs():
    """패치 훈련 실행을 시간순으로 읽는다. result.json의 건수를 loadgen.jsonl에서 다시 세어 대조한다."""
    runs = []
    for d in sorted(p.parent for p in PATCH.glob("*/result.json")):
        result, patch = load_json(d / "result.json"), load_json(d / "patch.json")
        events = [json.loads(line) for line in (d / "loadgen.jsonl").read_text(encoding="utf-8").splitlines() if line]
        failed = [e for e in events if not e["ok"]]
        by_status = {}
        for e in failed:
            by_status[str(e["status"])] = by_status.get(str(e["status"]), 0) + 1
        if (len(events), len(failed), by_status) != (result["requests_total"], result["requests_failed"], result["failed_by_status"]):
            sys.exit(f"fig28: {d.name}의 result.json이 loadgen.jsonl에서 다시 센 값과 다르다")
        log = (d / "patch.log").read_text(encoding="utf-8") if (d / "patch.log").exists() else ""
        servers = {h: {k: float(v[k]) for k in ("t_begin", "t_reboot", "t_end")} for h, v in sorted(patch.items())}
        runs.append({
            "name": d.name, "mode": result["mode"], "result": result, "servers": servers, "failed": failed,
            "packages_changed": [bool(v["packages_changed"]) for v in patch.values()],
            "rebooted": all(v["rebooted"] for v in patch.values()),
            "drained": [bool(v["drained"]) for v in patch.values()],
            # 서비스 재시작 재현(simulate_restart)을 실제로 했는지는 적용 기록에서 본다.
            "simulated": bool(re.search(r"^changed: \[[\w-]+\] => \(item=tiapp\)", log, re.MULTILINE)),
        })
    return runs


STATUS_KO = {"0": "응답 없음"}


def status_ko(by_status):
    return " · ".join(f"{STATUS_KO.get(k, k)} {v}건" for k, v in by_status.items())


def fig28_patch_comparison(runs):
    for r in runs:
        if len(set(r["packages_changed"])) != 1 or len(set(r["drained"])) != 1 or r["drained"][0] != (r["mode"] == "rolling"):
            sys.exit(f"fig28: {r['name']}의 서버별 기록이 서로 다르거나 방식과 맞지 않는다")
    # 타임라인: 조건이 같은(패키지 변경 없음, 서비스 재시작 재현) 실행 가운데 방식별 첫 실행.
    replay = [r for r in runs if not r["packages_changed"][0] and r["simulated"]]
    panels = [next((r for r in replay if r["mode"] == m), None) for m in ("naive", "rolling")]
    if None in panels:
        sys.exit("fig28: 재현 실행이 방식별로 하나씩 있어야 타임라인을 그릴 수 있다")
    rates = sorted({r["result"]["rate_per_second"] for r in runs})
    real = [r for r in runs if r["packages_changed"][0]]

    n = len(runs)
    row_h, top = 46, 96
    max_failed = max(r["result"]["requests_failed"] for r in runs)
    axis_fail = max(5, -(-max_failed // 5) * 5)
    bx0, bx1 = 760, 1000

    def bx(v):
        return bx0 + v * (bx1 - bx0) / axis_fail

    lane_h, head = 40, 44
    panel_h = head + 4 * lane_h + 6
    sec_b = top + n * row_h + 62
    f = Fig(1240, sec_b + 30 + 2 * (panel_h + 14) + 258)

    # (가) 실행별 건수
    f.text(20, 34, "(가) 실행별 보낸 요청과 실패한 요청 (막대: 실패한 요청 수)", size=12.5, anchor="start", weight="bold")
    cols = [(20, "실행"), (230, "방식"), (330, "서버에 한 일"), (640, "보낸 요청"), (bx0, "실패한 요청")]
    for x, head_s in cols:
        f.text(x, 68, head_s, size=12, anchor="start", weight="bold")
    f.line(20, 78, 1220, 78, sw=1, stroke="#555555")
    for i, r in enumerate(runs):
        ry = top + i * row_h + 8
        res = r["result"]
        did = ("패키지를 실제로 올림" if r["packages_changed"][0] else "올릴 패키지 없음") \
            + (" · 서비스 재시작 재현" if r["simulated"] else "") + (" · 재부팅" if r["rebooted"] else "")
        f.text(20, ry + 4, r["name"].rsplit("-", 1)[0], size=12, anchor="start", weight="bold")
        f.text(230, ry + 4, r["mode"], size=12, anchor="start")
        f.text(330, ry + 4, did, size=11.5, anchor="start", fill=SUB)
        f.text(640, ry + 4, f"{res['requests_total']:,}건", size=12, anchor="start")
        nf = res["requests_failed"]
        if nf:
            f.rect(bx0, ry - 9, bx(nf) - bx0, 16, rx=0, fill="#000000")
        detail = f"{nf}건" + (f" ({status_ko(res['failed_by_status'])})" if nf else "")
        f.text(bx(nf) + 10, ry + 4, detail, size=12, anchor="start", weight="bold")
    ay = top + n * row_h - 6
    f.line(bx0, top - 14, bx0, ay, sw=1.2)
    f.line(bx0, ay, bx1, ay, sw=1.5)
    for v in range(0, axis_fail + 1, 5):
        f.line(bx(v), ay - 5, bx(v), ay + 5)
        f.text(bx(v), ay + 22, str(v), size=11.5)
    f.text(bx1 + 14, ay + 22, "실패한 요청(건)", size=11.5, anchor="start", fill=SUB)
    f.text(20, ay + 22, f"부하: 초당 {' · '.join(f'{x:g}' for x in rates)}건, 로드밸런서 경유. 실행마다 걸린 시간이 달라 보낸 요청 수가 다르다.",
           size=11.5, anchor="start", fill=SUB)

    # (나) 타임라인
    f.line(20, sec_b - 26, 1220, sec_b - 26, sw=1, stroke="#555555")
    f.text(20, sec_b, "(나) 같은 조건(올릴 패키지 없음 · 서비스 재시작 재현 · 재부팅)의 두 실행: 서버별 작업 구간과 실패한 요청의 시각",
           size=12.5, anchor="start", weight="bold")
    x0, x1 = 300, 1180
    latest = max(max(v["t_end"] for v in r["servers"].values()) - min(v["t_begin"] for v in r["servers"].values()) for r in panels)
    step = 10
    axis_max = -(-int(latest + 3) // step) * step

    def sx(sec):
        return x0 + sec * (x1 - x0) / axis_max

    statuses = sorted({str(e["status"]) for r in panels for e in r["failed"]}, key=lambda k: (k == "0", k))
    for p, r in enumerate(panels):
        ptop = sec_b + 18 + p * (panel_h + 14)
        res = r["result"]
        t0 = min(v["t_begin"] for v in r["servers"].values())
        f.rect(20, ptop, 1200, panel_h, sw=1, stroke="#555555", rx=6)
        f.text(34, ptop + 26, f"{r['mode']} · {r['name'].rsplit('-', 1)[0]}", size=13, anchor="start", weight="bold")
        f.text(x0, ptop + 26, ("미리 비우지 않음(drain=false)" if r["mode"] == "naive" else "미리 비우고 확인한 뒤 복귀(drain=true)")
               + f" · 보낸 요청 {res['requests_total']:,}건 가운데 실패 {res['requests_failed']}건", size=12, anchor="start", fill=SUB)
        for k, (host, v) in enumerate(r["servers"].items()):
            ry = ptop + head + k * lane_h + 18
            b, rb, e = (v[key] - t0 for key in ("t_begin", "t_reboot", "t_end"))
            sres = res["servers"][host]
            f.text(34, ry - 2, host, size=12, anchor="start", weight="bold")
            sub = f"실패 {sres['failed_requests']}건"
            if sres["failed_requests"]:
                sub += f" · 재부팅 명령 기준 {sres['first_failure_after_reboot_seconds']:+.1f}~{sres['last_failure_after_reboot_seconds']:+.1f}초"
            f.text(34, ry + 14, sub, size=10.5, anchor="start", fill=SUB)
            f.line(x0, ry, x1, ry, sw=0.6, stroke="#bbbbbb")
            f.rect(sx(b), ry - 11, sx(rb) - sx(b), 22, rx=0)
            f.rect(sx(rb), ry - 11, sx(e) - sx(rb), 22, rx=0, fill="#dddddd")
            f.text((sx(b) + sx(rb)) / 2, ry + 4, f"{rb - b:.1f}초", size=11)
            f.text((sx(rb) + sx(e)) / 2, ry + 4, f"{e - rb:.1f}초", size=11)
        for k, st in enumerate(statuses):
            ry = ptop + head + (2 + k) * lane_h + 18
            mine = [e for e in r["failed"] if str(e["status"]) == st]
            f.text(34, ry + 4, f"실패한 요청: {STATUS_KO.get(st, st)}", size=12, anchor="start", weight="bold")
            f.line(x0, ry, x1, ry, sw=0.6, stroke="#bbbbbb")
            if not mine:
                f.text(x0 + 14, ry - 7, "없음", size=11, anchor="start", fill=SUB)
            for e in mine:
                x = sx(e["t_send"] - t0)
                if st == "0":
                    # 응답이 없던 요청은 보낸 시각부터 제한 시간에 끊긴 시각까지를 선으로 잇는다.
                    f.line(x, ry, sx(e["t_done"] - t0), ry, sw=2)
                    f.cross(x, ry, r=5)
                else:
                    f.line(x, ry - 9, x, ry + 9, sw=2)
            if mine:
                f.text(sx(mine[-1]["t_done"] - t0) + 14, ry - 8, f"{len(mine)}건", size=11, anchor="start", fill=SUB)
    axis_y = sec_b + 18 + 2 * (panel_h + 14) + 6
    f.line(x0, axis_y, x1, axis_y, sw=1.5)
    for sec in range(0, axis_max + 1, step):
        f.line(sx(sec), axis_y - 5, sx(sec), axis_y + 5)
        f.text(sx(sec), axis_y + 22, str(sec), size=11.5)
    f.text(x1 + 12 + UNIT_PAD, axis_y + 22, "초", size=11.5, anchor="start", fill=SUB)
    s = "첫 서버의 작업 시작부터"
    f.text(x0 - 14 - text_width(s, 11.5), axis_y + 22, s, size=11.5, anchor="start", fill=SUB)

    # 범례
    ly = axis_y + 56
    f.rect(60, ly - 11, 30, 16, rx=0)
    f.text(98, ly + 2, "작업 시작(t_begin) ~ 재부팅 명령 직전(t_reboot): (비우기) · 패치 · 서비스 재시작", size=11.5, anchor="start", fit=(504 if TEXT_SCALE == 1 else 590))
    lx = 610 if TEXT_SCALE == 1 else 700
    f.rect(lx, ly - 11, 30, 16, rx=0, fill="#dddddd")
    f.text(lx + 38, ly + 2, "t_reboot ~ 작업 끝(t_end): 재부팅 · /healthz 200 · (복귀) · UP 확인", size=11.5, anchor="start")
    ly += 26
    f.line(75, ly - 12, 75, ly + 6, sw=2)
    f.text(98, ly + 2, "세로선: 502로 실패한 요청을 보낸 시각", size=11.5, anchor="start")
    f.cross(625, ly - 3, r=5)
    f.line(625, ly - 3, 655, ly - 3, sw=2)
    f.text(668, ly + 2, "✕와 선: 응답이 없던 요청을 보낸 시각부터 제한 시간(2초)에 끊길 때까지", size=11.5, anchor="start")

    ny = ly + 34
    n_mode = {m: sum(1 for r in runs if r["mode"] == m) for m in ("naive", "rolling")}
    real_rolling = sum(1 for r in real if r["mode"] == "rolling")
    notes = [
        f"패키지를 실제로 올린 실행은 {len(real)}번이다({', '.join(r['name'] for r in real)}). "
        f"나머지 {n - len(real)}번은 올릴 패키지가 없어 서비스 재시작과 재부팅만 재현했다.",
        f"실행은 naive {n_mode['naive']}번, rolling {n_mode['rolling']}번뿐이다. rolling의 0건은 이 {n_mode['rolling']}번에서 실패가 없었다는 뜻이다"
        + (f"(그중 실제 패치 {real_rolling}번)" if real_rolling else ". 실제 패치를 rolling으로 올려 본 적은 없다") + ". 평균은 내지 않았다.",
        "12/2부터 부하 생성기가 정해진 시각에 요청을 보낸다. 12/1 실행은 앞 요청을 기다렸다 보내서 장애 중 실패 수가 적게 잡혔다. 날짜가 다른 실행의 실패 수는 그대로 비교할 수 없다.",
        "실패한 요청은 201이 아닌 응답 전부다(chaos/patch_report.py). 시각은 모두 호스트 시계다. 괄호 안의 단계(비우기, 복귀)는 rolling에서만 실행된다.",
    ]
    for k, line in enumerate(notes):
        f.text(620, ny + k * 22, line, size=12, weight="bold" if k < 3 else "normal", fill=INK if k < 3 else SUB)
    f.text(620, ny + len(notes) * 22 + 4, "값은 이 스크립트가 docs/reports/patch/*/의 result.json, patch.json(t_begin, t_reboot, t_end), "
           "loadgen.jsonl(ok가 false인 줄의 t_send, t_done, status), patch.log에서 읽었다.", size=11.5, fill=SUB)
    f.caption("그림 28. 패치 방식 비교(실측): 그냥 패치·재부팅(naive)과 미리 비우는 롤링 패치(rolling)의 실패한 요청, 실행별 값")
    f.save("fig28-patch-comparison.svg")


# ---------------------------------------------------------------------------
# 배경 개념 그림(29~35). 본문 폭에 그대로 넣어도 읽히도록 좁은 캔버스에 큰 글자로 그린다.
# 측정값이 없는 개념도라 결과 파일을 읽지 않는다. 글자 배율(TI_FIG_TEXT_SCALE)도 적용하지 않는다.
CW = 820


def concept(fn):
    """개념 그림은 처음부터 큰 글자로 그렸으므로 글자 배율을 끄고 그린다."""
    def run():
        global TEXT_SCALE
        keep, TEXT_SCALE = TEXT_SCALE, 1.0
        try:
            fn()
        finally:
            TEXT_SCALE = keep
    return run


def cbox(f, x, y, w, h, title, *subs, dashed=False, sw=1.2):
    """개념 그림의 상자. 제목 15, 설명 13 크기."""
    f.rect(x, y, w, h, dashed=dashed, sw=sw)
    lh = 20
    top = y + h / 2 - (1 + len(subs)) * lh / 2 + 15
    f.text(x + w / 2, top, title, size=15, weight="bold")
    for i, s in enumerate(subs):
        f.text(x + w / 2, top + (i + 1) * lh, s, size=13, fill=SUB)


def ctitle(f, x, y, s):
    f.text(x, y, s, size=15, anchor="start", weight="bold")


def cnote(f, y, *lines):
    for i, s in enumerate(lines):
        f.text(CW / 2, y + i * 21, s, size=13.5, fill=SUB)


@concept
def fig29_virtualization():
    f = Fig(CW, 426)
    f.group(20, 20, 780, 300, "물리 호스트 1대 (CPU · 메모리 · 디스크)")
    # VM 세 대와 그것을 가두는 AppArmor
    f.rect(34, 62, 542, 132, dashed=True, sw=1, stroke="#555555", rx=6)
    for i in range(3):
        cbox(f, 46 + i * 176, 74, 164, 86, f"VM {i + 1}", "QEMU 프로세스", "자기 디스크 파일")
    f.text(305, 184, "AppArmor(점선): VM 프로세스가 열 수 있는 파일을 제한한다", size=13, fill=SUB)
    cbox(f, 612, 74, 174, 86, "libvirt", "VM · 네트워크 · 디스크를", "만들고 관리한다")
    f.arrow([(612, 117), (578, 117)])
    cbox(f, 46, 226, 740, 74, "리눅스 커널 + KVM", "CPU의 가상화 기능을 써서 VM을 실제 CPU에서 직접 실행한다")
    for i in range(3):
        f.line(128 + i * 176, 194, 128 + i * 176, 226)
    cnote(f, 348, "VM 한 대는 호스트에서 보면 QEMU라는 프로세스 하나다. KVM이 그 프로세스를 빠르게 돌리고,",
          "libvirt가 여러 VM을 관리하며, AppArmor가 VM끼리 서로의 파일을 건드리지 못하게 막는다.")
    f.caption("그림 29. 가상화의 계층: 호스트 한 대 위에서 VM이 실행되는 방식")
    f.save("fig29-concept-virtualization.svg")


@concept
def fig30_iac():
    f = Fig(CW, 492)
    ctitle(f, 20, 34, "(가) 코드로 만든다: 사람이 손으로 설치하지 않는다")
    steps = [("코드 (Git)", "원하는 상태를 적는다"), ("Terraform", "VM · 네트워크 · 디스크"),
             ("cloud-init", "첫 부팅 때 기본 설정"), ("Ansible", "VM 안의 설정 · 서비스")]
    for i, (a, b) in enumerate(steps):
        x = 20 + i * 203
        cbox(f, x, 50, 171, 70, a, b)
        if i < 3:
            f.arrow([(x + 171, 85), (x + 203, 85)])
    ctitle(f, 20, 168, "(나) 멱등성: 여러 번 적용해도 결과가 같다")
    cbox(f, 20, 184, 200, 64, "원하는 상태", "코드에 적힌 값")
    cbox(f, 310, 184, 200, 64, "서버의 실제 상태", "적용하면 코드와 같아진다")
    cbox(f, 600, 184, 200, 64, "바뀌는 것 0건", "이미 같으면 건드리지 않는다")
    f.arrow([(220, 216), (310, 216)])
    f.label(265, 206, "적용", size=13)
    f.arrow([(510, 216), (600, 216)])
    f.label(555, 206, "다시 적용", size=13)
    ctitle(f, 20, 296, "(다) 드리프트: 누군가 서버를 손으로 바꿔 코드와 어긋난 것")
    cbox(f, 20, 312, 200, 64, "원하는 상태", "코드에 적힌 값")
    cbox(f, 310, 312, 200, 64, "손으로 바뀐 실제 상태", "코드와 다르다", dashed=True)
    cbox(f, 600, 312, 200, 64, "어긋난 항목 보고", "아무것도 바꾸지 않는다", sw=2.2)
    f.line(220, 344, 310, 344, dashed=True)
    f.label(265, 334, "비교만", size=13)
    f.arrow([(510, 344), (600, 344)])
    cnote(f, 414, "드리프트 점검은 '적용하면 무엇이 바뀔까'만 계산하고 실제로는 바꾸지 않는다(점검 모드).",
          "되돌릴지, 코드를 고칠지는 사람이 정한다.")
    f.caption("그림 30. 코드로 관리하는 인프라: 만드는 순서, 멱등성, 드리프트")
    f.save("fig30-concept-iac.svg")


@concept
def fig31_wal_pitr():
    f = Fig(CW, 498)
    ctitle(f, 20, 34, "(가) 평소: 모든 변경은 WAL(변경 기록)에 먼저 적힌다")
    cbox(f, 20, 50, 200, 64, "변경", "예: 주문 한 건 저장")
    cbox(f, 310, 50, 200, 64, "WAL에 먼저 기록", "변경을 순서대로 적은 파일")
    cbox(f, 600, 50, 200, 64, "데이터 파일에 반영", "나중에 모아서 쓴다")
    f.arrow([(220, 82), (310, 82)])
    f.arrow([(510, 82), (600, 82)])
    cbox(f, 20, 160, 200, 64, "전체 백업", "하루 한 번, 통째로 복사")
    cbox(f, 310, 160, 200, 64, "WAL 파일 보관", "다 찬 파일을 저장소로 전송", sw=2.2)
    cbox(f, 600, 160, 200, 64, "백업 저장소", "DB 서버 밖에 둔다")
    f.arrow([(410, 114), (410, 160)])
    f.arrow([(510, 192), (600, 192)])
    f.arrow([(120, 224), (120, 244), (700, 244), (700, 224)])
    ctitle(f, 20, 292, "(나) 시점 복구: 전체 백업에 WAL을 이어 다시 실행한다")
    y = 356
    f.arrow([(40, y), (790, y)])
    for x, s in ((130, "전체 백업"), (560, "되돌릴 시각"), (700, "장애")):
        f.line(x, y - 8, x, y + 8, sw=1.6)
        f.text(x, y - 18, s, size=13.5, weight="bold")
    f.line(130, y + 30, 560, y + 30, sw=3)
    f.line(130, y + 22, 130, y + 38, sw=2)
    f.line(560, y + 22, 560, y + 38, sw=2)
    f.text(345, y + 56, "이 구간의 WAL을 순서대로 다시 실행한다(재생)", size=13.5, fill=SUB)
    f.text(772, y + 26, "시간", size=13, fill=SUB)
    cnote(f, 444, "저장소에 올라간 WAL까지만 되돌릴 수 있다. 아직 올라가지 않은 WAL에 든 변경은 디스크와 함께 사라진다.")
    f.caption("그림 31. WAL과 시점 복구: 변경 기록을 보관해 두었다가 원하는 시각까지 다시 실행한다")
    f.save("fig31-concept-wal-pitr.svg")


@concept
def fig32_rpo_rto():
    f = Fig(CW, 300)
    y = 84
    f.arrow([(40, y), (790, y)])
    f.text(772, y + 26, "시간", size=13, fill=SUB)
    marks = [(200, "마지막으로 저장소에", "올라간 변경"), (420, "장애 발생", ""), (660, "서비스 회복", "")]
    for x, a, b in marks:
        f.line(x, y - 9, x, y + 9, sw=1.8)
        f.text(x, y - 40 if b else y - 20, a, size=14, weight="bold")
        if b:
            f.text(x, y - 20, b, size=14, weight="bold")
    for x1, x2, s, d in ((200, 420, "RPO", "잃는 데이터의 시간 폭"), (420, 660, "RTO", "서비스가 멈춘 시간")):
        f.line(x1 + 4, y + 62, x2 - 4, y + 62, sw=3)
        f.line(x1 + 4, y + 52, x1 + 4, y + 72, sw=2)
        f.line(x2 - 4, y + 52, x2 - 4, y + 72, sw=2)
        f.text((x1 + x2) / 2, y + 50, s, size=16, weight="bold")
        f.text((x1 + x2) / 2, y + 90, d, size=13.5, fill=SUB)
    cnote(f, 216, "RPO는 '얼마나 잃는가', RTO는 '얼마나 멈추는가'다. 보통은 목표값을 가리키는 말이고,",
          "이 문서의 '측정 RPO', '측정 RTO'는 장애를 일부러 내서 실제로 잰 값이다.")
    f.caption("그림 32. RPO와 RTO: 장애 한 번에서 잃는 데이터와 멈추는 시간")
    f.save("fig32-concept-rpo-rto.svg")


@concept
def fig33_object_storage():
    f = Fig(CW, 400)
    f.rect(586, 14, 228, 280, dashed=True, sw=1, stroke="#555555", rx=6)
    cbox(f, 20, 110, 200, 80, "백업 도구", "WAL-G, Restic", "보내기 전에 암호화")
    cbox(f, 310, 110, 200, 80, "S3 게이트웨이", "Ceph RGW", "S3 주소를 내준다")
    for i in range(3):
        cbox(f, 600, 28 + i * 90, 200, 64, f"저장 프로세스 {i + 1} (OSD)", "디스크 1개 · 사본 1벌")
        f.arrow([(510, 150), (555, 150), (555, 60 + i * 90), (600, 60 + i * 90)])
    f.arrow([(220, 150), (310, 150)])
    f.label(265, 140, "S3 API", size=13)
    f.text(700, 318, "Ceph: 같은 데이터를 3벌 둔다", size=13.5, weight="bold")
    f.text(20, 226, "S3 API = '버킷'이라는 통에", size=13.5, anchor="start", fill=SUB)
    f.text(20, 247, "파일을 넣고 꺼내는 표준 방식.", size=13.5, anchor="start", fill=SUB)
    f.text(20, 268, "백업 도구는 이 주소만 안다.", size=13.5, anchor="start", fill=SUB)
    f.text(310, 226, "뒤의 저장소를 바꿔도", size=13.5, anchor="start", fill=SUB)
    f.text(310, 247, "백업 도구는 그대로 쓴다.", size=13.5, anchor="start", fill=SUB)
    cnote(f, 352, "저장 프로세스(디스크) 하나가 죽어도 남은 사본으로 읽고 쓸 수 있다.")
    f.caption("그림 33. 객체 저장소와 3중 복제: 백업이 저장되는 곳")
    f.save("fig33-concept-object-storage.svg")


@concept
def fig34_observability():
    f = Fig(CW, 430)
    cbox(f, 20, 60, 180, 250, "서버들", "수치(지표)를 내보내고", "로그를 남긴다")
    cbox(f, 300, 40, 200, 74, "지표 저장소", "VictoriaMetrics", "시간에 따른 수치")
    cbox(f, 600, 40, 200, 74, "알림 규칙 평가", "vmalert", "조건이 맞는지 주기적으로")
    cbox(f, 600, 150, 200, 74, "알림 관리", "Alertmanager", "묶고 억제한 뒤 통지", sw=2.2)
    cbox(f, 300, 256, 200, 74, "로그 저장소", "OpenSearch", "검색할 수 있게 정리")
    cbox(f, 600, 256, 200, 74, "대시보드", "Grafana", "지표와 로그를 한 화면에")
    f.arrow([(300, 77), (200, 77)])
    f.label(250, 67, "가져간다", size=13)
    f.arrow([(200, 293), (300, 293)], dashed=True)
    f.label(250, 283, "보낸다", size=13)
    f.arrow([(500, 77), (600, 77)])
    f.arrow([(700, 114), (700, 150)])
    f.arrow([(500, 293), (600, 293)], dashed=True)
    f.arrow([(400, 114), (400, 240), (548, 240), (548, 276), (600, 276)])
    cnote(f, 366, "지표는 관측 서버가 주기적으로 가져가고(실선), 로그는 서버가 보낸다(점선).",
          "억제 = 원인 알림(예: DB 정지)이 울리는 동안 그 결과인 증상 알림(예: 오류율 상승)은 보내지 않는 것.")
    f.caption("그림 34. 관측의 세 갈래: 지표, 로그, 알림")
    f.save("fig34-concept-observability.svg")


@concept
def fig35_rolling_patch():
    f = Fig(CW, 426)
    panels = [("① 평소", (True, True), ("서버 1", "서버 2"), "요청을 두 서버에 나눠 보낸다"),
              ("② 한 대를 비운다", (False, True), ("서버 1", "서버 2"), "서버 1: 패치 · 재부팅 · 확인"),
              ("③ 되돌리고 다음 서버", (True, False), ("서버 1", "서버 2"), "서버 2에 같은 일을 한다")]
    for k, (title, on, names, note) in enumerate(panels):
        x = 20 + k * 270
        f.rect(x, 20, 240, 290, sw=1, stroke="#555555", rx=6)
        f.text(x + 120, 48, title, size=15, weight="bold")
        cbox(f, x + 50, 66, 140, 56, "로드밸런서", "상태 점검")
        for j in range(2):
            bx = x + 12 + j * 114
            cbox(f, bx, 196, 102, 60, names[j], "웹 서버" if on[j] else "비움", dashed=not on[j])
            if on[j]:
                f.arrow([(x + 95 + j * 50, 122), (bx + 51, 196)])
            else:
                f.cross(bx + 51, 160, r=7)
        f.text(x + 120, 290, note, size=13, fill=SUB)
    cnote(f, 346, "비운다 = 로드밸런서가 그 서버로 새 요청을 보내지 않고, 처리 중이던 요청은 끝까지 마치게 하는 것.",
          "한 대씩 차례로 하면 서비스는 멈추지 않는다. 전제: 서버가 두 대 이상이고 앞에 로드밸런서가 있다.")
    f.caption("그림 35. 롤링 패치: 한 대를 비우고 패치한 뒤 되돌린다")
    f.save("fig35-concept-rolling-patch.svg")



if __name__ == "__main__":
    print("그림 생성:")
    fig1_architecture()
    fig2_pipeline()
    fig3_sequence()
    fig4_troubleshooting()
    fig5_failure_timeline()
    fig6_access_control()
    fig7_storage()
    fig8_backup_flow()
    fig9_backup_schedule()
    fig10_backup_sequence()
    fig11_storage_decision()
    fig12_restore_pipeline()
    fig13_restore_isolation()
    fig14_chaos_timeline()
    fig15_rpo_comparison()
    fig16_archive_timeout_trace()
    fig17_observability()
    fig18_alert_sequence()
    fig19_signal_decision()
    drill = latest_alert_drill()
    if drill:
        fig20_alert_drill(*drill)
    else:
        # 알림 훈련을 아직 돌리지 않았으면 그림 20만 건너뛴다.
        print("  fig20-alert-drill 건너뜀: docs/reports/alerts/*-baseline/result.json이 없다")
    comp = alert_comparison()
    if comp:
        fig21_alert_before_after(comp)
        fig22_db_down_timeline(comp)
        fig23_inhibition(comp)
    else:
        # 전후 비교(chaos/alert_compare.py)를 아직 돌리지 않았으면 5단계 그림을 건너뛴다.
        print("  fig21~23 건너뜀: docs/reports/alerts/comparison.json이 없다")
    audit = hardening_audit()
    if audit:
        fig24_hardening_index(audit)
    else:
        # 보안 점검(scripts/security-audit.sh)을 전후로 돌린 결과가 있어야 그린다.
        print("  fig24 건너뜀: docs/reports/hardening/before.json 또는 after.json이 없다")
    fig25_drift_flow()
    drift_drill = latest_drift_drill()
    if drift_drill:
        fig26_drift_drill(*drift_drill)
    else:
        # 드리프트 훈련(chaos/drift-drill.sh)을 아직 돌리지 않았으면 그림 26만 건너뛴다.
        print("  fig26 건너뜀: docs/reports/drift/drill-*.json이 없다")
    fig27_rolling_sequence()
    patch = patch_runs()
    if patch:
        fig28_patch_comparison(patch)
    else:
        # 패치 훈련(chaos/patch-drill.sh)을 아직 돌리지 않았으면 그림 28만 건너뛴다.
        print("  fig28 건너뜀: docs/reports/patch/*/result.json이 없다")
    fig29_virtualization()
    fig30_iac()
    fig31_wal_pitr()
    fig32_rpo_rto()
    fig33_object_storage()
    fig34_observability()
    fig35_rolling_patch()
