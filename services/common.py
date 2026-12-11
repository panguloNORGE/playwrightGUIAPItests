"""Small helpers shared by the mock services (standard library only)."""

import json
import os
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse


class Handler(BaseHTTPRequestHandler):
    """Base request handler with JSON and HTML helpers."""

    service_name = "service"

    def log_message(self, fmt, *args):
        print(f"[{self.service_name}] {self.command} {self.path} -> {fmt % args}", flush=True)

    # ---- reading requests ----
    def path_parts(self):
        return [p for p in urlparse(self.path).path.split("/") if p]

    def query(self):
        return {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}

    def read_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(length).decode() if length else ""

    def read_json(self):
        body = self.read_body()
        try:
            return json.loads(body) if body else {}
        except json.JSONDecodeError:
            return None

    def read_form(self):
        return {k: v[0] for k, v in parse_qs(self.read_body()).items()}

    # ---- writing responses ----
    def send_json(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_html(self, status, html):
        body = html.encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def redirect(self, location):
        self.send_response(303)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.end_headers()


def call_service(url, method="GET", data=None, timeout=5):
    """Call another service with JSON. Returns (status, json_body).

    Returns (503, {...}) if the other service cannot be reached.
    """
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as err:
        try:
            return err.code, json.loads(err.read() or b"{}")
        except json.JSONDecodeError:
            return err.code, {}
    except (urllib.error.URLError, TimeoutError, ConnectionError) as err:
        return 503, {"error": f"service unavailable: {err}"}


class Counter:
    """Thread-safe running number, e.g. POL-1001, POL-1002."""

    def __init__(self, prefix, start):
        self.prefix, self.start, self.value = prefix, start, start
        self.lock = threading.Lock()

    def next(self):
        with self.lock:
            self.value += 1
            return f"{self.prefix}-{self.value}"

    def reset(self):
        with self.lock:
            self.value = self.start


def run(handler_cls, default_port):
    port = int(os.environ.get("PORT", default_port))
    server = ThreadingHTTPServer(("0.0.0.0", port), handler_cls)
    print(f"{handler_cls.service_name} listening on port {port}", flush=True)
    server.serve_forever()
