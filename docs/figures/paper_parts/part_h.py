"""논문용 그림(새 양식의 기준 그림): 전체 구조."""
import gen_figures as gf
from gen_figures import Fig
from paper_parts.style import node, cyl, actor, doc, zone, flow, blocked, legend

W = 820


def architecture():
    f = Fig(W, 470)
    zone(f, 10, 10, 800, 410, "물리 호스트 (KVM · libvirt)")

    # 제어: 코드 → 도구
    doc(f, 40, 38, 96, 44, "Git 저장소", "(코드)")
    node(f, 176, 38, 70, 44, "make")
    node(f, 286, 38, 110, 44, "Terraform")
    node(f, 436, 38, 110, 44, "Ansible")
    flow(f, [(136, 60), (176, 60)])
    flow(f, [(246, 60), (286, 60)])
    flow(f, [(396, 60), (436, 60)])

    # 서비스 네트워크
    zone(f, 30, 124, 560, 280, "서비스 네트워크 ti-svc 192.168.80.0/24 (NAT)")
    actor(f, 44, 172, 76, 40, "사용자")
    node(f, 156, 166, 104, 52, "ti-lb-1", "HAProxy")
    node(f, 300, 150, 110, 40, "ti-web-1")
    node(f, 300, 196, 110, 40, "ti-web-2")
    node(f, 450, 166, 124, 52, "ti-db-1", "PostgreSQL")
    cyl(f, 474, 232, 76, 44, "주문")
    flow(f, [(120, 192), (156, 192)])
    flow(f, [(260, 184), (300, 172)])
    flow(f, [(260, 200), (300, 214)])
    flow(f, [(410, 172), (450, 184)])
    flow(f, [(410, 214), (450, 200)])
    f.line(512, 218, 512, 234, sw=1.0)

    node(f, 60, 318, 150, 52, "ti-obs-1", "지표 · 로그 · 알림")
    node(f, 300, 318, 124, 52, "ti-backup-1", "Ceph · S3")
    for i in range(3):
        cyl(f, 440 + i * 46, 326, 38, 40, "OSD" if i == 1 else "")
    # 모든 VM에서 관측 서버와 백업 저장소로
    f.line(180, 270, 460, 270, sw=1.0)
    f.line(208, 218, 208, 270, sw=1.0)
    f.line(355, 236, 355, 270, sw=1.0)
    f.line(460, 218, 460, 270, sw=1.0)
    flow(f, [(180, 270), (180, 300), (135, 300), (135, 318)], "지표 · 로그", at=(150, 296), dashed=True)
    flow(f, [(362, 270), (362, 318)], "백업", at=(384, 298), dashed=True)

    # 복구 검증 네트워크
    zone(f, 610, 124, 186, 280, "복구 검증 ti-restore (격리)", dashed=True)
    node(f, 628, 318, 150, 52, "ti-restore-1", "복원 · 검증", dashed=True)
    flow(f, [(578, 344), (628, 344)], dashed=True)
    blocked(f, [(703, 318), (703, 240)])
    f.text(703, 226, "밖 · ti-svc", size=12, fill="#666666")

    # 제어 화살표
    flow(f, [(341, 82), (341, 124)], "① 생성", at=(374, 108), dashed=True)
    flow(f, [(491, 82), (491, 124)], "② 구성(SSH)", at=(540, 108), dashed=True)

    legend(f, 30, 448, [("solid", "요청 · 데이터"), ("dashed", "제어 · 백업 · 수집"), ("blocked", "차단")])
    f.save("architecture")


FIGS = {"architecture": architecture}
