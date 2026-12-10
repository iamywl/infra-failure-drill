# 019. DB 관리자 비밀번호가 모든 VM이 함께 쓰는 설정 백업에 들어감

- 날짜: 2026-12-10(발견), 원인은 2026-12-04(9단계)부터
- 발견: 포트폴리오 v2.0의 자체 모의 검토(AI 면접관 페르소나 I4, 보안·컴플라이언스 관점). 검토자가 코드를 읽다가 찾았다.
- 환경: Restic(설정 파일 백업, `ti-file-backup`), Patroni 3.2.2

## 현상

설정 파일 백업은 각 VM의 `/etc` 전체를 매일 03:00에 Restic 저장소(`file-backups` 버킷)로 보낸다. 저장소 하나를 모든 VM이 같은 계정과 암호로 함께 쓴다. 그래서 다른 VM이 읽으면 안 되는 비밀 파일은 제외 목록(`restic_excludes`)으로 뺀다.

9단계(12/4)에 Patroni를 붙이면서 `/etc/patroni/config.yml`이 생겼다. 이 파일에는 PostgreSQL superuser와 복제 계정의 비밀번호가 평문으로 들어 있다. 그런데 제외 목록에 이 파일이 없었다. 웹 서버 한 대만 빼앗아도 공용 Restic 계정으로 DB 서버의 스냅숏을 열면 DB 관리자 비밀번호를 얻을 수 있다.

## 확인한 것

- `ansible/group_vars/all/main.yml`: `restic_paths: [/etc]`. 제외 목록은 `/etc/restic`, `/etc/wal-g`, `/etc/tiapp/env`, shadow 파일, SSH 호스트 키뿐이었다.
- `ansible/roles/patroni/templates/config.yml.j2` 59·62·65행: `pg_superuser_password`, `pg_replication_password`를 그대로 넣는다. 배치 위치는 `/etc/patroni/config.yml`이다(`roles/patroni/tasks/main.yml` 41행).
- 같은 이유로 `/etc/grafana/grafana.ini`(Grafana 관리자 비밀번호)와 `/etc/ssl/private`(TLS 개인 키)도 백업에 들어간다.
- 실제 스냅숏을 열어 파일이 있는지는 확인하지 않았다. 12/4 이후 스냅숏에는 들어 있을 것으로 본다.
- 보고서 그림 29의 캡션("웹 VM이 DB 서버의 /etc 백업을 읽어도 WAL-G 키는 나오지 않는다")은 WAL-G 키에 대해서는 맞다. 하지만 이 경로는 빠져 있었다.

## 원인

제외 목록이 "빼야 할 파일"을 사람이 적는 방식이다. 새 역할이 비밀 파일을 만들 때 목록을 같이 고치지 않으면 그대로 백업된다. 9단계에서 Patroni 역할을 추가하면서 이 목록을 보지 않았다.

## 해결

- 제외 목록에 `/etc/patroni`, `/etc/grafana/grafana.ini`, `/etc/ssl/private`를 더하고 `make config`로 모든 VM에 반영했다(2026-12-10). `make drift`로 어긋남이 없는 것을 확인했다.
- 이미 저장소에 올라간 스냅숏(12/4~12/10)을 지울지, 노출된 DB 비밀번호를 바꿀지는 사용자 확인을 기다린다. 둘 다 데이터 삭제·운영 DB 변경이다.

## 배운 점

- 백업 대상을 "전부 빼고 필요한 것만"이 아니라 "전부 넣고 비밀만 빼는" 방식으로 두면, 비밀 파일이 새로 생길 때마다 구멍이 생긴다. 역할을 추가할 때 확인할 목록에 "이 역할이 /etc에 비밀을 쓰는가"를 넣어야 한다.
- 코드를 쓴 쪽이 아닌 눈(보안 검토자 관점)이 찾았다. 7회차 교차 검토처럼, 만든 사람이 놓치는 것을 다른 관점이 잡는다.

## 남은 한계

- 공용 계정 구조는 그대로다. VM별 Restic 계정·저장소로 나누는 것이 근본 해결이다.
- 감사 규칙(auditd)은 아직 `/etc/patroni` 읽기를 기록하지 않는다.
