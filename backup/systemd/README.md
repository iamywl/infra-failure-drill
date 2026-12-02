# 호스트에서 주기적으로 돌리는 작업의 유닛

`scripts/install-restore-verify-timer.sh`가 `~/.config/systemd/user/`에 설치한다. 설치는 호스트 설정 변경이라 사람이 직접 실행한다.

| 유닛 | 주기 | 하는 일 |
|---|---|---|
| `ti-restore-verify.timer` | 매일 04:30 KST | 최신 백업을 격리 VM에 복원해 검증 (`backup/restore-verify.sh`) |
| `ti-drift-check.timer` | 매일 05:30 KST | VM의 실제 설정이 코드와 어긋났는지 점검 (`scripts/drift-check.sh`) |
