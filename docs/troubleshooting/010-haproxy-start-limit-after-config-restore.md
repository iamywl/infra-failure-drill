# 010. 설정 파일을 되살렸는데 HAProxy가 다시 뜨지 않음(systemd 시작 횟수 제한)

- 날짜: 2026-12-03
- 단계: 추가 복구 시나리오 h 설정 파일 복원(작업 D, `/etc` 설정 파손을 Restic으로 복구). 8단계 문서 그림 87, 보고서 4.10절 흐름 h(추가)
- 환경: Ubuntu 24.04, HAProxy 2.8.30(배포판 패키지의 systemd 유닛), Restic 0.16.4

> 시각 표기: VM 로그의 시각은 **KST**, 결과 디렉터리 이름의 시각은 호스트 기준 **UTC**다.

## 현상

`chaos/etc-config-restore.sh lb`로 `ti-lb-1`의 `/etc/haproxy/haproxy.cfg`를 지우고 `systemctl restart haproxy`를 실행해 로드밸런서를 멈췄다. Restic으로 파일을 되살렸고 sha256도 원본과 같았다. 그런데 바로 이어서 친 `systemctl restart haproxy`가 **종료 코드 1로 실패했다.** 메시지는 "control process exited with error code"로, 설정이 아직 깨져 있을 때와 구별되지 않았다(`docs/reports/config-restore/20261203-021309-lb/restart-restored.txt`).

## 확인한 것

- 복원한 파일은 원본과 같았다(sha256, 소유자·권한·크기 일치, `file-after.json`).
- 실패한 restart 직전의 저널: 파일이 없어 시작이 실패할 때마다 systemd가 `Scheduled restart job, restart counter is at 4`처럼 **스스로 다시 시작을 반복했다**(`journal-broken.txt`).
- 복원 뒤 restart의 저널: `haproxy.service: Start request repeated too quickly.` 0.4초 뒤 `reset-failed`를 하고 다시 restart하자 바로 떴다(`journal-restored.txt`).
- 유닛 설정: `Restart=always`, `RestartUSec=100ms`, `StartLimitIntervalUSec=10s`, `StartLimitBurst=5`(배포판 기본, `systemctl show haproxy`).

## 원인

배포판 유닛은 HAProxy가 죽으면 100ms 뒤 다시 띄운다(`Restart=always`). 설정 파일이 없으면 시작이 즉시 실패하므로 1초도 안 돼 5번을 채우고, systemd의 **시작 횟수 제한(10초에 5번)**에 걸려 유닛이 `failed`로 멈춘다. 이 상태에서는 10초 창이 지나기 전까지 **사람이 친 restart도 거부된다.** 복원이 빨라(감지 → 복원 끝 약 2초) 제한 창 안에서 restart를 친 것이 실패의 직접 원인이다.

자동 재시작은 프로세스가 우연히 죽는 장애에는 맞는 장치지만, 설정 오류처럼 몇 번을 다시 해도 실패하는 장애에는 도움이 되지 않고, 오히려 복구 직후의 restart를 막는다.

## 해결

복구 절차에 `systemctl reset-failed <유닛>`을 넣었다. 스크립트는 복원 뒤 첫 restart가 실패하면 `reset-failed`를 하고 한 번 더 시도하며, 그 사실을 `restart.json`(`retried_after_reset_failed`)에 남긴다. 유닛 설정(`StartLimit*`, `Restart`)은 바꾸지 않았다. 배포판 기본값이고, 바꾸면 다른 장애에서의 동작이 달라지기 때문이다.

lb를 실행한 네 번 모두 복원 뒤 첫 restart가 같은 이유로 실패했고 `reset-failed` 뒤 재시도로 떴다(결과는 `docs/reports/config-restore/README.md`의 표).

## 남은 한계

- 사람이 손으로 복구하면 감지에서 restart까지 10초를 넘기기 쉬워 이 제한에 걸리지 않을 수 있다. 빨리 고칠수록 걸리는, 자동화된 복구에서 드러나는 문제다.
- PostgreSQL(`postgresql@16-main`)은 `Restart=no`라 같은 문제가 없었다. 다른 서비스(nginx, 앱)의 유닛 설정은 확인하지 않았다.

## 배운 점

- 파일을 되살린 것과 서비스가 돌아온 것은 다르다. 복구의 끝은 파일 비교가 아니라 사용자 요청의 성공으로 확인해야 한다.
- restart 실패 메시지만으로는 "설정이 아직 깨짐"과 "시작 횟수 제한"을 구별할 수 없다. 저널의 `Start request repeated too quickly`를 봐야 한다.
- 자동 재시작은 영구적인 원인 앞에서 짧은 시간에 시도 횟수를 다 써 버린다. 복구 절차에는 그 상태를 풀어 주는 단계가 필요하다.
