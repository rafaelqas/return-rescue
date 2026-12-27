"""The Sprite serves committed decisions only. Processing is a separate CLI task."""
import json
import re
from datetime import date
from functools import lru_cache

import time
from threading import Lock

from waitress import create_server
from waitress.channel import HTTPChannel
from waitress.task import WSGITask

from .sources import ROOT, Local
from .store import cycle, evidence, history, overview

ASSETS = {"index.html": "text/html; charset=utf-8", "app.js": "text/javascript; charset=utf-8",
          "style.css": "text/css", "winter.svg": "image/svg+xml", "icons.svg": "image/svg+xml",
          "items.svg": "image/svg+xml", "brand.svg": "image/svg+xml",
          "dm-sans.woff2": "font/woff2", "manrope.woff2": "font/woff2"}


@lru_cache
def asset(name):
    return (ROOT / "web" / name).read_bytes()


class GuardedTask(WSGITask):
    def get_environment(self):
        env = super().get_environment()
        # Waitress converts chunked requests to a Content-Length before WSGI.
        if self.request.chunked:
            env["rescue.chunked"] = True
        return env


class GuardedChannel(HTTPChannel):
    task_class = GuardedTask


class RequestBudget:
    """Bounded fixed window by direct peer, plus a shared ceiling."""
    def __init__(self):
        self.lock = Lock()
        self.window = None

    def accept(self, peer):
        with self.lock:
            window = int(time.monotonic() // 60)
            if window != self.window:
                self.window, self.count, self.peers = window, 0, {}
            if self.count >= 600 or self.peers.get(peer, 0) >= 150:
                return False
            self.count += 1
            self.peers[peer] = self.peers.get(peer, 0) + 1
            return True


def application(path, local_port=None, *, hosts=(), port=8080):
    allowed = {f"127.0.0.1:{local_port or port}", f"localhost:{local_port or port}"}
    if not local_port:
        allowed.update(hosts)
    budget = RequestBudget()
    def app(env, start):
        def send(data, status="200 OK", mime="application/json", extra=(), cache="no-store"):
            body = data if isinstance(data, bytes) else json.dumps(data).encode()
            start(status, [*extra, ("Content-Type", mime), ("Content-Length", str(len(body))),
                           ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"),
                           ("Cache-Control", cache), ("X-Frame-Options", "DENY"),
                           ("Content-Security-Policy", "default-src 'self'; object-src 'none'; "
                            "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")])
            return [] if method == "HEAD" else [body]

        route = env.get("PATH_INFO", "")
        method = env["REQUEST_METHOD"]
        host = env.get("HTTP_HOST")
        if not host or host.lower() not in allowed:
            return send({}, "403 Forbidden")
        if hosts and not budget.accept(env.get("REMOTE_ADDR")):
            return send({}, "429 Too Many Requests", extra=[("Retry-After", "60")])
        try:
            if local_port and route in ("/demo/include", "/demo/exclude"):
                if method != "POST":
                    return send({}, "405 Method Not Allowed", extra=[("Allow", "POST")])
                if (env.get("REMOTE_ADDR") != "127.0.0.1" or env.get("HTTP_ORIGIN") != "http://" + host
                        or "HTTP_TRANSFER_ENCODING" in env or env.get("rescue.chunked")
                        or env.get("HTTP_X_RESCUE_DEMO") != "1" or env.get("CONTENT_LENGTH") not in (None, "", "0")):
                    return send({}, "403 Forbidden")
                day = date.fromisoformat(overview(path)["day"])
                return send(cycle(path, Local(include_proof=route.endswith("include")), day))
            if method not in ("GET", "HEAD"):
                return send({}, "405 Method Not Allowed", extra=[("Allow", "GET, HEAD")])
            if route == "/health":
                return send({"ok": True})
            if route == "/api/cases":
                return send(dict(overview(path), interactive=bool(local_port)))
            page = re.fullmatch(r"/api/(?:cases/([0-9a-f]{16})/)?events", route)
            if page:
                cursor = env.get("QUERY_STRING", "")
                if cursor and not re.fullmatch(r"before=[1-9][0-9]{0,16}", cursor):
                    return send({}, "400 Bad Request")
                return send(history(path, page[1], int(cursor[7:]) if cursor else None))
            match = re.fullmatch("/api/evidence/([1-9][0-9]{0,8})", route)
            if match:
                record = evidence(path, int(match[1]))
                if record:
                    return send(record)
            name = "index.html" if route == "/" else route[1:]
            if name in ASSETS:
                return send(asset(name), mime=ASSETS[name],
                            cache="public, max-age=3600" if name.endswith((".woff2", ".svg")) else "no-store")
            return send({}, "404 Not Found")
        except Exception:
            return send({"error": "Could not read the demo snapshot"}, "500 Internal Server Error")
    return app


def make_server(app, host, port):
    server = create_server(app, host=host, port=port, threads=2, channel_timeout=5,
                           cleanup_interval=2, connection_limit=32, max_request_body_size=1024,
                           max_request_header_size=8192, expose_tracebacks=False)
    server.channel_class = GuardedChannel
    return server


def run(path, port, public=False, interactive=False, hosts=()):
    if public and (not hosts or interactive):
        raise ValueError("A Sprite needs exact allowed hosts and read-only mode")
    host = "0.0.0.0" if public else "127.0.0.1"
    print(f"Return Rescue on http://{host}:{port}", flush=True)
    app = application(path, port if interactive else None, hosts=hosts, port=port)
    make_server(app, host, port).run()
