#!/usr/bin/env python3
"""Alertmanager의 웹훅을 받아 알림 한 건을 한 줄로 파일에 적는다.

Alertmanager는 알림 여러 건을 묶어 한 번에 보낸다. 묶음 하나가 사람이 받는 메시지 하나에 해당한다.
파일에는 묶음 단위(notification)와 그 안의 알림 단위(alerts)가 모두 남는다.

같은 디렉터리의 alerts.log에는 사람이 읽을 수 있게 알림 한 건을 한 줄로 적는다.
받은 시각(서버 시간대), 발생/해소, 알림 이름, 심각도, 대상, 요약 순서다.
"""

import argparse
import json
import os
import time
from http.server import BaseHTTPRequestHandler, HTTPServer


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    readable = os.path.join(os.path.dirname(args.out), "alerts.log")
    status_ko = {"firing": "발생", "resolved": "해소"}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802 (http.server가 정한 이름)
            length = int(self.headers.get("Content-Length", "0"))
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except json.JSONDecodeError:
                self.send_response(400)
                self.end_headers()
                return
            record = {
                "received_at": time.time(),
                "status": body.get("status"),
                "receiver": body.get("receiver"),
                "group_labels": body.get("groupLabels", {}),
                "alerts": [
                    {
                        "status": alert.get("status"),
                        "labels": alert.get("labels", {}),
                        "summary": alert.get("annotations", {}).get("summary", ""),
                        "starts_at": alert.get("startsAt"),
                        "ends_at": alert.get("endsAt"),
                    }
                    for alert in body.get("alerts", [])
                ],
            }
            with open(args.out, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
            stamp = time.strftime("%Y-%m-%d %H:%M:%S %Z", time.localtime(record["received_at"]))
            with open(readable, "a", encoding="utf-8") as fh:
                for alert in record["alerts"]:
                    labels = alert["labels"]
                    target = labels.get("host") or labels.get("instance") or "-"
                    fh.write(
                        f"{stamp}  {status_ko.get(alert['status'], alert['status'])}  "
                        f"{labels.get('alertname', '?')}  severity={labels.get('severity', '-')}  "
                        f"대상={target}  {alert['summary']}\n"
                    )
            self.send_response(200)
            self.end_headers()

        def log_message(self, *_):
            pass

    HTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
