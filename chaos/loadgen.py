#!/usr/bin/env python3
"""주문을 일정한 속도로 계속 넣는 부하 생성기.

장애를 주입하는 동안 돌려 두고, 요청마다 보낸 시각과 응답을 한 줄씩 기록한다.
나중에 "응답까지 받은 주문 중 복구 후 사라진 것"을 세어 데이터 손실(RPO)을 재고,
"실패가 시작된 때부터 다시 성공한 때까지"로 중단 시간(RTO)을 잰다.

    loadgen.py --run-id 20261201-1030 --out loadgen.jsonl --rate 5

SIGTERM이나 Ctrl-C를 받으면 멈춘다. 표준 라이브러리만 쓴다.
"""

import argparse
import itertools
import json
import signal
import threading
import time
from concurrent.futures import ThreadPoolExecutor
import urllib.error
import urllib.request

stop = False


def handle_stop(_signum, _frame):
    global stop
    stop = True


def post_order(target, item, qty, timeout):
    body = json.dumps({"item": item, "qty": qty}).encode()
    req = urllib.request.Request(
        f"{target}/orders", data=body, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read())
            return resp.status, payload.get("id")
    except urllib.error.HTTPError as exc:
        return exc.code, None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        # 연결 거부, 시간 초과, 깨진 응답은 모두 "응답 없음"으로 본다.
        return 0, None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run-id", required=True, help="주문 품목 이름에 넣을 실행 식별자")
    parser.add_argument("--out", required=True, help="기록 파일(JSON Lines)")
    parser.add_argument("--targets", default="http://192.168.80.11,http://192.168.80.12")
    parser.add_argument("--rate", type=float, default=5.0, help="초당 요청 수")
    parser.add_argument("--timeout", type=float, default=2.0, help="요청 하나의 제한 시간(초)")
    parser.add_argument("--duration", type=float, default=0, help="이 시간(초) 뒤에 멈춘다. 0이면 신호를 받을 때까지")
    args = parser.parse_args()

    signal.signal(signal.SIGTERM, handle_stop)
    signal.signal(signal.SIGINT, handle_stop)

    targets = itertools.cycle(t.strip().rstrip("/") for t in args.targets.split(",") if t.strip())
    interval = 1.0 / args.rate
    started = time.time()
    counts = {"sent": 0, "ok": 0}
    lock = threading.Lock()

    with open(args.out, "w", encoding="utf-8", buffering=1) as log:
        def one(seq, target):
            # 품목 이름으로 주문을 식별한다. 복구하면 id가 재사용될 수 있어 id로는 구별할 수 없다.
            item = f"lg-{args.run_id}-{seq}"
            t_send = time.time()
            status, order_id = post_order(target, item, 1 + seq % 5, args.timeout)
            t_done = time.time()
            success = status == 201
            with lock:
                counts["sent"] += 1
                counts["ok"] += success
                log.write(json.dumps({
                    "seq": seq, "item": item, "target": target, "t_send": round(t_send, 3),
                    "t_done": round(t_done, 3), "ok": success, "status": status, "id": order_id,
                }) + "\n")

        # 요청은 정해진 시각(시작 + seq × 간격)에 보낸다. 앞 요청이 끝나기를 기다리지 않는다.
        # 하나씩 차례로 보내면 응답이 늦어지는 동안 다음 요청이 나가지 않아, 장애 중에 부하가 줄고
        # 실패 건수가 실제보다 적게 잡힌다(12/2 감사). 기록은 응답이 끝난 순서로 쓰이므로 seq 순서가 아닐 수 있다.
        workers = max(4, int(args.rate * args.timeout * 2) + 2)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for seq in itertools.count(1):
                due = started + (seq - 1) * interval
                while not stop and time.time() < due:
                    time.sleep(min(0.05, max(0.0, due - time.time())))
                if stop or (args.duration and time.time() - started >= args.duration):
                    break
                pool.submit(one, seq, next(targets))

    sent, ok = counts["sent"], counts["ok"]
    print(f"loadgen: 보냄 {sent}, 성공 {ok}, 실패 {sent - ok}, {time.time() - started:.0f}초")


if __name__ == "__main__":
    main()
