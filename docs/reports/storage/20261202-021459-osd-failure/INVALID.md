# 이 실행은 무효다

2/3 상태의 복구 검증(`restore_verify_rc: 1`)은 저장소 때문에 실패한 것이 아니다.
실험을 libvirt 그룹이 없는 셸에서 실행해 Terraform이 libvirt 소켓에 접속하지 못했고(`restore-verify.txt`의 `permission denied`), 격리 VM을 만들기 전에 끝났다.
OSD가 내려간 동안의 백업 두 건과 OSD 회복 시간은 유효하지만, 복구 검증 항목은 아무것도 말해 주지 않는다.
같은 실험을 `sg libvirt -c chaos/osd-failure.sh`로 다시 돌렸다. 문서에는 그 실행의 값을 쓴다.
