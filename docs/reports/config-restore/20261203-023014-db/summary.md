# 설정 파일 파손 복구 20261203-023014 (db)

- 대상: `ti-db-1:/etc/postgresql/16/main/pg_hba.conf`, 서비스 `postgresql@16-main`
- 복원에 쓴 스냅샷: `e9b65ab8` (2026-12-03T03:07:35.180970553+09:00), 실행 전 새로 만듦: False
- **Config RTO(파손 → 정상화): 12.2초** (그중 파손 → restart 5.7초는 운영자 지연으로 넣은 값)
- 관측한 서비스 중단(첫 실패 관측 → 정상화): 6.4초

| 구간 | 초 |
|---|---|
| 파손 → restart(운영자 지연) | 5.7 |
| restart → 실패 관측(감지) | 0.2 |
| restart 명령이 끝나기까지 | 0.9 |
| 감지 → 복원 시작 | 1.0 |
| restic restore | 1.3 |
| 복원 끝 → 재기동 시작(파일 확인) | 0.6 |
| 재기동 명령 | 2.6 |
| 재기동 끝 → 정상화(로드밸런서 상태 점검) | 0.8 |

- restart(파손 상태) 종료 코드 1, 복원 뒤 첫 restart 종료 코드 0, reset-failed 뒤 재시도: False
- 복원 파일 sha256 원본과 같음: True, 소유자·권한·크기 같음: True (`postgres:postgres 640 5641`)
- 부하(로드밸런서, 초당 요청): 보냄 196, 성공 164, 실패 32 {'503': 32}, 실패 구간 6.2초
- WAL 보관 재개: True (넘긴 세그먼트 `00000002000000000000009D`, 넘김 → 보관 0.4초)
- 끝난 뒤 smoke: 종료 코드 0, 통과 21 / 실패 0 / 없음 0
- 끝난 뒤 drift: 종료 코드 0, 어긋난 작업 0건, 실패 작업 0건
- 파손 이후 받은 알림: 0건

근거: `events.jsonl`(시각), `probes.txt`(상태 점검), `loadgen.jsonl`, `restore.txt`, `journal-broken.txt`, `smoke-*.txt`, `drift-after.*`.
