-- 주문 테이블. 여러 번 실행해도 안전하도록 IF NOT EXISTS로 작성한다.
-- postgres 계정으로 실행되므로, 테이블 소유자가 앱 계정이 되도록 역할을 바꾼다.
SET ROLE tiapp;

CREATE TABLE IF NOT EXISTS orders (
    id          BIGSERIAL PRIMARY KEY,
    item        TEXT        NOT NULL,
    qty         INTEGER     NOT NULL CHECK (qty > 0),
    -- 행 내용의 해시. 복구 검증에서 "복원된 데이터가 원본과 같은가"를 행 단위로 확인하는 데 쓴다.
    checksum    TEXT        NOT NULL,
    created_by  TEXT        NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS orders_created_at_idx ON orders (created_at);

-- 복구 검증용 표식. 검증을 시작할 때 운영 DB에 한 줄을 넣고,
-- 복원한 DB에서 그 줄이 보이는지로 "방금 전 시점까지 복구되는가"를 확인한다.
CREATE TABLE IF NOT EXISTS backup_canary (
    id          BIGSERIAL PRIMARY KEY,
    token       TEXT        NOT NULL UNIQUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
