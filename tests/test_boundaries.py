import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from wsgiref.util import setup_testing_defaults

from tests.transport import reply, transport

from rescue.__main__ import DEMO_DAY
from rescue.server import application
from rescue.sources import Box, FIXTURES, Local, MAX_SIZE
from rescue.store import cycle, overview

PREFIX = "http://sprite.internal/v1/gateway/box/fictional-id"


class GatewayTests(unittest.TestCase):
    def source(self, handler):
        return Box(PREFIX, {"proof.txt": "42"}, transport=transport(handler))

    def response(self, raw, mime="text/plain", **headers):
        return reply(200, body=raw, headers={"Content-Type": mime, **headers})

    def test_only_granted_read(self):
        fixture = (FIXTURES / "proof.txt").read_bytes()
        seen = []

        def handler(request):
            seen.append((request.method, str(request.url)))
            self.assertNotIn("authorization", {k.lower() for k in request.headers})
            self.assertNotIn("cookie", {k.lower() for k in request.headers})
            return self.response(fixture)

        with patch.dict(os.environ, {"BOX_TOKEN": "canary-secret"}):
            self.assertEqual(list(self.source(handler).collect()), [("proof.txt", fixture)])
        self.assertEqual(seen, [("GET", PREFIX + "/2.0/files/42/content")])

    def test_no_redirect_or_token_disclosure(self):
        calls = []

        def handler(request):
            calls.append(request.url)
            return reply(302, headers={"location": "https://example.invalid/canary-secret"})

        with self.assertRaises(ValueError) as ex:
            list(self.source(handler).collect())
        self.assertNotIn("canary-secret", str(ex.exception))
        self.assertEqual(len(calls), 1)

    def test_reject_unapproved_and_oversize(self):
        for r in [self.response(b"wrong bytes"), self.response(b"x", "text/html"),
                  self.response(b"x", **{"Content-Length": str(MAX_SIZE + 1)}),
                  self.response(b"x" * (MAX_SIZE + 1)), reply(403)]:
            with self.assertRaises(ValueError):
                list(self.source(lambda req: r).collect())

    def test_timeout(self):
        def stall(req):
            raise TimeoutError("canary-secret")
        with self.assertRaisesRegex(ValueError, "rejected"):
            list(self.source(stall).collect())

    def test_allowlist(self):
        for files in [{}, {"../proof.txt": "12"}, {"private.txt": "24"}, {"proof.txt": "3/content"},
                      {"proof.txt": "1", "HS-1042.txt": "1"}, {f"{n}.txt": str(n+1) for n in range(41)}]:
            with self.assertRaises(ValueError):
                Box(PREFIX, files)
        for bad in ["https://example.org", PREFIX + "/..", PREFIX + "?token=secret"]:
            with self.assertRaises(ValueError):
                Box(bad, {"proof.txt": "1"})

    def test_isolation(self):
        with TemporaryDirectory(dir=".") as folder:
            db = Path(folder) / "cases.db"
            cycle(db, Local(), DEMO_DAY)
            with self.assertRaisesRegex(ValueError, "separate"):
                cycle(db, self.source(lambda req: self.response((FIXTURES / "proof.txt").read_bytes())), DEMO_DAY)
            self.assertEqual(overview(db)["source"], "local")


class WebTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(dir=".")
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "cases.db"
        cycle(self.db, Local(), DEMO_DAY)

    def call(self, path, method="GET", demo=False, **extra):
        env = {}
        setup_testing_defaults(env)
        env.update(PATH_INFO=path, REQUEST_METHOD=method, HTTP_HOST="127.0.0.1:8080", REMOTE_ADDR="127.0.0.1")
        env.update(extra)
        result = []
        body = b"".join(application(self.db, 8080 if demo else None)(
            env, lambda status, headers: result.extend([int(status[:3]), dict(headers)])))
        return *result, body

    def test_read_only(self):
        with patch("rescue.server.cycle", side_effect=AssertionError):
            for path in ["/", "/api/cases", "/api/evidence/1", "/health"]:
                status, headers, body = self.call(path)
                self.assertEqual(status, 200)
                self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
                self.assertNotIn("Access-Control-Allow-Origin", headers)
            for method in ["POST", "PUT", "PATCH", "DELETE"]:
                self.assertEqual(self.call("/demo/include", method)[0], 405)

    def test_no_files_or_admin(self):
        for path in ["/api/evidence/-1", "/api/evidence/1/../2", "/api/evidence/999",
                     "/.git/config", "/../fixtures/proof.txt", "/admin", "/data/local.sqlite",
                     "/api/box", "/box.local.json", "/.env", "//style.css"]:
            self.assertEqual(self.call(path)[0], 404)

    def test_no_secrets(self):
        with patch.dict(os.environ, {"SPRITES_TOKEN": "secret-canary", "BOX_TOKEN": "secret-canary"}):
            for path in ["/", "/app.js", "/api/cases", "/api/evidence/1", "/health"]:
                body = self.call(path)[2]
                for forbidden in [b"secret-canary", b"Authorization", b"sprite.internal", b"original",
                                  str(self.db.resolve()).encode(), b"Traceback", b"%PDF-"]:
                    self.assertNotIn(forbidden, body)
        with patch("rescue.server.overview", side_effect=Exception("secret-canary")):
            status, _, body = self.call("/api/cases")
            self.assertEqual(status, 500)
            self.assertNotIn(b"secret-canary", body)

    def test_demo_origin_and_host(self):
        route = "/demo/include"
        allowed = dict(HTTP_ORIGIN="http://127.0.0.1:8080", HTTP_X_RESCUE_DEMO="1")
        for extra in [{}, dict(allowed, HTTP_ORIGIN="https://evil.invalid"),
                      dict(allowed, REMOTE_ADDR="10.0.0.1"), dict(allowed, HTTP_HOST="bad.invalid"),
                      dict(allowed, CONTENT_LENGTH="5")]:
            self.assertEqual(self.call(route, "POST", True, **extra)[0], 403)
        self.assertEqual(json.loads(self.call(route, "POST", True, **allowed)[2])["cases_changed"], 1)
        self.assertEqual(json.loads(self.call(route, "POST", True, **allowed)[2])["cases_changed"], 0)
