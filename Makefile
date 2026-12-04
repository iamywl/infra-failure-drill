SHELL := /bin/bash
TF := terraform -chdir=terraform
ANSIBLE_DIR := ansible

.PHONY: help host-setup restore-image restore-verify infra config up check smoke lint status figures down drift alerts

help: ## 사용할 수 있는 명령 보기
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-12s %s\n", $$1, $$2}'

host-setup: ## 호스트 사전 준비(이미지, SSH 키, AppArmor 규칙)
	./scripts/host-setup.sh

restore-image: ## 복구 검증용 이미지 빌드(PostgreSQL과 WAL-G 포함, 처음 한 번만)
	./scripts/build-restore-image.sh

infra: host-setup restore-image ## Terraform으로 네트워크, 디스크, VM 생성
	$(TF) init -input=false >/dev/null
	$(TF) apply -input=false -auto-approve

config: ## Ansible로 전체 구성 적용
	cd $(ANSIBLE_DIR) && ansible-playbook site.yml

up: infra config smoke ## VM 생성부터 서비스 확인까지 한 번에

check: ## 멱등성 확인: 다시 실행했을 때 바뀌는 것이 없어야 한다
	@cd $(ANSIBLE_DIR) && rc=0; ansible-playbook site.yml > /tmp/ti-check.log 2>&1 || rc=$$?; \
	grep -A20 'PLAY RECAP' /tmp/ti-check.log | grep 'changed=' || true; \
	want=$$(ansible-inventory --list 2>/dev/null | jq '[._meta.hostvars | keys[]] | length'); \
	got=$$(grep -A20 'PLAY RECAP' /tmp/ti-check.log | grep -c 'changed=' || true); \
	if [ "$$rc" -ne 0 ]; then echo "실패: 플레이북이 종료 코드 $$rc로 끝났다(/tmp/ti-check.log)"; exit 1; fi; \
	if [ -z "$$want" ] || [ "$$want" -eq 0 ] || [ "$$got" -ne "$$want" ]; then \
		echo "실패: 요약에 호스트 $$got대가 있다(인벤토리 $$want대). 점검되지 않은 호스트가 있다"; exit 1; fi; \
	if grep -A20 'PLAY RECAP' /tmp/ti-check.log | grep -qE 'changed=[1-9]|failed=[1-9]|unreachable=[1-9]'; then \
		echo "실패: 두 번째 실행에서 변경 또는 오류가 발생했다"; exit 1; \
	else echo "통과: $$got대 모두 changed=0"; fi

drift: ## 드리프트 점검: VM의 실제 상태가 코드와 어긋났는지 본다(아무것도 바꾸지 않는다)
	./scripts/drift-check.sh

smoke: ## 서비스 동작 확인
	./scripts/smoke-test.sh

lint: ## 코드 정적 검사
	terraform -chdir=terraform fmt -check -recursive
	$(TF) validate
	yamllint -s .
	cd $(ANSIBLE_DIR) && ansible-lint site.yml find-primary.yml restore-verify.yml pitr-restore.yml security-audit.yml rolling-patch.yml key-restore-check.yml
	shellcheck scripts/*.sh backup/*.sh chaos/*.sh

alerts: ## 울린 알림 보기(받은 시각과 함께, 최근 30건)
	@ssh -i ~/.ssh/ti_ed25519 -o UserKnownHostsFile=~/.ssh/ti_known_hosts -o LogLevel=ERROR ops@192.168.80.41 \
		'sudo tail -n 30 /var/log/ti-alerts/alerts.log 2>/dev/null || echo "아직 기록된 알림이 없다"'

status: ## VM 상태 보기
	@virsh -c qemu:///system list --all | grep -E 'Name|ti-' || true

restore-verify: ## 최신 백업을 격리 VM에 복원해 검증하고 리포트를 남긴다
	./backup/restore-verify.sh

figures: ## 문서용 그림 생성(.figcraft 원본, SVG, PNG)
	./scripts/install-figcraft.sh >/dev/null
	python3 docs/figures/gen_paper_figures.py

down: ## VM, 디스크, 네트워크 전부 삭제(데이터가 사라진다)
	$(TF) destroy -input=false -auto-approve
	rm -f ~/.ssh/ti_known_hosts
