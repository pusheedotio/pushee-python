"""A real local HTTP server that records requests and plays back queued answers."""

from __future__ import annotations

import json
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional


class Recorded:
    def __init__(self, method: str, raw_path: str, headers: Dict[str, str], body: bytes) -> None:
        self.method = method
        self.raw_path = raw_path
        parsed = urllib.parse.urlsplit(raw_path)
        self.path = parsed.path
        self.query = dict(urllib.parse.parse_qsl(parsed.query, keep_blank_values=True))
        self.headers = headers  # lower-case names
        self.body = body

    def json(self) -> Any:
        return json.loads(self.body.decode("utf-8")) if self.body else None


class MockServer:
    def __init__(self) -> None:
        self.requests: List[Recorded] = []
        self._queue: List[Dict[str, Any]] = []
        self._lock = threading.Lock()
        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args: Any) -> None:  # quiet
                pass

            def _handle(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length) if length else b""
                headers = {k.lower(): v for k, v in self.headers.items()}
                with outer._lock:
                    outer.requests.append(Recorded(self.command, self.path, headers, body))
                    answer = outer._queue.pop(0) if outer._queue else {"status": 200, "json": {}}
                status = answer.get("status", 200)
                out_headers = dict(answer.get("headers") or {})
                if "json" in answer:
                    data = json.dumps(answer["json"]).encode("utf-8")
                    out_headers.setdefault("Content-Type", "application/json")
                else:
                    data = answer.get("body", b"")
                    if isinstance(data, str):
                        data = data.encode("utf-8")
                if status == 204:
                    data = b""
                self.send_response(status)
                for k, v in out_headers.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                if data:
                    self.wfile.write(data)

            do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _handle

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        self.thread = threading.Thread(target=self.httpd.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)

    @property
    def url(self) -> str:
        host, port = self.httpd.server_address[:2]
        return "http://%s:%d" % (host, port)

    def start(self) -> "MockServer":
        self.thread.start()
        return self

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()

    def enqueue(self, status: int = 200, json_body: Any = None, *, body: Optional[str] = None,
                headers: Optional[Dict[str, str]] = None) -> None:
        answer: Dict[str, Any] = {"status": status, "headers": headers or {}}
        if body is not None:
            answer["body"] = body
        elif status != 204:
            answer["json"] = {} if json_body is None else json_body
        with self._lock:
            self._queue.append(answer)

    @property
    def last(self) -> Recorded:
        return self.requests[-1]
