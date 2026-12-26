"""The Sprite serves committed decisions only. Processing is a separate CLI task."""
import json
import re
from datetime import date
from functools import lru_cache

from waitress import serve

from .sources import ROOT, Local
from .store import cycle, evidence, overview

ASSETS = {"index.html": "text/html; charset=utf-8", "app.js": "text/javascript; charset=utf-8",
          "style.css": "text/css", "winter.svg": "image/svg+xml", "icons.svg": "image/svg+xml",
          "items.svg": "image/svg+xml", "brand.svg": "image/svg+xml",
          "dm-sans.woff2": "font/woff2", "manrope.woff2": "font/woff2"}


@lru_cache
def asset(name):
    return (ROOT / "web" / name).read_bytes()


def application(path, local_port=None):
    def app(env, start):
        def send(data, status="200 OK", mime="application/json"):
            body = data if isinstance(data, bytes) else json.dumps(data).encode()
            start(status, [("Content-Type", mime), ("Content-Length", str(len(body))),
                           ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"),
                           ("Cache-Control", "no-store"), ("X-Frame-Options", "DENY"),
                           ("Content-Security-Policy", "default-src 'self'; object-src 'none'; "
                            "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")])
            return [body]

        route = env.get("PATH_INFO", "")
        method = env["REQUEST_METHOD"]
        host = env.get("HTTP_HOST")
        if local_port and host not in (f"127.0.0.1:{local_port}", f"localhost:{local_port}"):
            return send({}, "403 Forbidden")
        try:
            if local_port and method == "POST" and route in ("/demo/include", "/demo/exclude"):
                if (env.get("REMOTE_ADDR") != "127.0.0.1" or env.get("HTTP_ORIGIN") != "http://" + host
                        or env.get("HTTP_X_RESCUE_DEMO") != "1" or env.get("CONTENT_LENGTH") not in (None, "", "0")):
                    return send({}, "403 Forbidden")
                day = date.fromisoformat(overview(path)["day"])
                return send(cycle(path, Local(include_proof=route.endswith("include")), day))
            if method != "GET":
                return send({}, "405 Method Not Allowed")
            if route == "/health":
                return send({"ok": True})
            if route == "/api/cases":
                return send(dict(overview(path), interactive=bool(local_port)))
            match = re.fullmatch("/api/evidence/([1-9][0-9]{0,8})", route)
            if match:
                record = evidence(path, int(match[1]))
                if record:
                    return send(record)
            name = "index.html" if route == "/" else route[1:]
            if name in ASSETS:
                return send(asset(name), mime=ASSETS[name])
            return send({}, "404 Not Found")
        except Exception:
            return send({"error": "Could not read the demo snapshot"}, "500 Internal Server Error")
    return app


def run(path, port, public=False, interactive=False):
    host = "0.0.0.0" if public else "127.0.0.1"
    print(f"Return Rescue on http://{host}:{port}", flush=True)
    serve(application(path, port if interactive and not public else None), host=host, port=port,
          threads=2, channel_timeout=5, cleanup_interval=2, connection_limit=32,
          max_request_body_size=1024, max_request_header_size=8192, expose_tracebacks=False)
