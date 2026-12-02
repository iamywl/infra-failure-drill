# 첫 실행(제한 시간 넣기 전): 백업이 실패하지 않고 멈췄다

이 실행은 끝까지 가지 못하고 손으로 중단했다. `result.json`은 없다. 남은 파일이 증거다.

- 차단(ufw reject) 뒤 `ti-pg-backup@delta`를 시작했다(VM 시각 19:59:09 KST, `hang-observed.txt`).
- 10분 30초 뒤에도 유닛은 `activating`이었고 `wal-g backup-push`가 630초째 떠 있었다. 로그는 첫 줄 하나뿐이었다.
- 같은 때 `wal-g wal-push`(archive_command)도 426초째 떠 있었다. `pg_stat_archiver.failed_count`는 0 그대로였다.
- 결과 파일(`pg-backup-delta.json`)은 갱신되지 않았다. 이전 성공 기록이 그대로 남아 있었다.
- 차단을 푼 시각은 `unblock-manual.txt`의 epoch 값이다. 그 뒤 10초 간격으로 본 것이 `after-unblock.txt`다.
  밀려 있던 WAL은 첫 확인(약 10초 뒤)에 이미 올라가 있었고, 백업은 약 1분 45초 뒤 스스로 끝났다.

즉 저장소에 닿지 못하면 WAL-G는 오류를 내지 않고 계속 다시 시도한다. 얼마나 오래 시도하는지는 끝까지 기다려 보지 않았다.
"실패를 기록한다"는 설계가 이 경우에는 동작하지 않았다. 대응은 docs/troubleshooting/006에 적었다.
