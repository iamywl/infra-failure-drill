"""주문 API. 백업·복구와 관측 대상이 될 최소한의 상태 저장 서비스다.

GET  /healthz        DB까지 확인하는 상태 점검(로드밸런서와 모니터링이 사용)
POST /orders         주문 생성 {"item": "...", "qty": 1}
GET  /orders/<id>    주문 조회
GET  /orders/stats   건수, 마지막 id, 마지막 생성 시각
GET  /metrics        요청 수와 응답 시간(Prometheus 형식). Nginx가 관측 서버에만 열어 준다.
"""

import hashlib
import os
import socket
import time

import psycopg2
from flask import Flask, Response, g, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, REGISTRY, CollectorRegistry, Counter, Histogram, generate_latest
from prometheus_client import multiprocess

app = Flask(__name__)

# 경로는 실제 주소가 아니라 라우트 규칙(/orders/<int:order_id>)으로 남긴다. 주문 번호마다 시계열이 생기면 안 된다.
REQUESTS = Counter("tiapp_http_requests_total", "HTTP requests by route and status", ["method", "route", "status"])
LATENCY = Histogram(
    "tiapp_http_request_duration_seconds", "HTTP request duration by route", ["route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
)


@app.before_request
def start_timer():
    g.t0 = time.perf_counter()


@app.after_request
def record_request(response):
    route = request.url_rule.rule if request.url_rule else "unmatched"
    if route != "/metrics":
        REQUESTS.labels(request.method, route, str(response.status_code)).inc()
        LATENCY.labels(route).observe(time.perf_counter() - g.t0)
    return response


@app.get("/metrics")
def metrics():
    # gunicorn은 워커가 여러 개라 워커마다 숫자가 따로 쌓인다. 공유 디렉터리에 적힌 값을 합쳐서 내보낸다.
    if "PROMETHEUS_MULTIPROC_DIR" in os.environ:
        registry = CollectorRegistry()
        multiprocess.MultiProcessCollector(registry)
    else:
        registry = REGISTRY
    return Response(generate_latest(registry), mimetype=CONTENT_TYPE_LATEST)


HOSTNAME = socket.gethostname()
DB_DSN = os.environ["DATABASE_URL"]


def db():
    # 요청마다 새로 연결한다. DB가 재시작되거나 복구로 교체돼도 다음 요청에서 바로 회복된다.
    return psycopg2.connect(DB_DSN, connect_timeout=3)


def row_checksum(item, qty):
    return hashlib.sha256(f"{item}|{qty}".encode()).hexdigest()


@app.get("/healthz")
def healthz():
    try:
        with db() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
    except psycopg2.Error as exc:
        app.logger.error("healthz db check failed: %s", exc)
        return jsonify(status="unhealthy", host=HOSTNAME, reason="db"), 503
    return jsonify(status="ok", host=HOSTNAME)


@app.post("/orders")
def create_order():
    body = request.get_json(silent=True) or {}
    item = body.get("item")
    qty = body.get("qty")
    if not isinstance(item, str) or not item or not isinstance(qty, int) or isinstance(qty, bool) or qty <= 0:
        return jsonify(error="item(문자열)과 qty(양의 정수)가 필요합니다"), 400

    try:
        with db() as conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO orders (item, qty, checksum, created_by) "
                "VALUES (%s, %s, %s, %s) RETURNING id, created_at",
                (item, qty, row_checksum(item, qty), HOSTNAME),
            )
            order_id, created_at = cur.fetchone()
    except psycopg2.Error as exc:
        app.logger.error("create_order failed: %s", exc)
        return jsonify(error="database unavailable"), 503
    return jsonify(id=order_id, created_at=created_at.isoformat(), host=HOSTNAME), 201


@app.get("/orders/<int:order_id>")
def get_order(order_id):
    try:
        with db() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT id, item, qty, checksum, created_by, created_at FROM orders WHERE id = %s",
                (order_id,),
            )
            row = cur.fetchone()
    except psycopg2.Error as exc:
        app.logger.error("get_order failed: %s", exc)
        return jsonify(error="database unavailable"), 503
    if row is None:
        return jsonify(error="not found"), 404
    return jsonify(
        id=row[0], item=row[1], qty=row[2], checksum=row[3],
        created_by=row[4], created_at=row[5].isoformat(),
    )


@app.get("/orders/stats")
def stats():
    try:
        with db() as conn, conn.cursor() as cur:
            cur.execute("SELECT count(*), max(id), max(created_at) FROM orders")
            count, max_id, last = cur.fetchone()
    except psycopg2.Error as exc:
        app.logger.error("stats failed: %s", exc)
        return jsonify(error="database unavailable"), 503
    return jsonify(count=count, max_id=max_id, last_created_at=last.isoformat() if last else None, host=HOSTNAME)
