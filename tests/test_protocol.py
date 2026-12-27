import hashlib
import http.client
import json
from pathlib import Path
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Thread
from unittest.mock import patch

from rescue.__main__ import DEMO_DAY, check_public
from rescue.gateway import fetch
from rescue.server import application, make_server
from rescue.sources import APPROVED, Box, FIXTURES, Local, MAX_SIZE
from rescue.store import cycle, overview
from tests.live import scan_phase, digest
from tests.transport import reply, transport
from tests.test_boundaries import PREFIX

URL = "https://dl.boxcloud.com/d/1/canary-secret/download"
TEXT = {"content-type": " text/plain ; charset=UTF-8", "Content-Encoding": "IDENTITY"}


class ProtocolTests(unittest.TestCase):
    def execute(self, responses):
        self.seen = []

        def respond(r):
            self.seen.append(r.url)
            self.assertEqual(r.headers, {"Accept-Encoding": "identity"})
            return responses.pop(0)

        return fetch(PREFIX + "/2.0/files/1/content", "proof.txt",
                     time.monotonic() + 90, transport(respond))

    def test_retry_redirect_clean_headers(self):
        with patch("rescue.gateway.time.sleep") as sleep:
            self.assertEqual(self.execute([reply(202, {"Retry-After": "2"}),
                                           reply(302, {"Location": URL, "Set-Cookie": "secret"}),
                                           reply(200, TEXT, b"ok")]), b"ok")
            sleep.assert_called_once_with(2)
        self.assertEqual(self.seen[0], self.seen[1])
        self.assertEqual(self.seen[2], URL)

    def test_redirect_bounds(self):
        for bad in ["http://dl.boxcloud.com/a", "https://dl.boxcloud.com.evil.invalid/a",
                    "https://dl.boxcloud.com@evil.invalid/a", "https://dl.boxcloud.com:9000/a",
                    "/relative", URL + "#fragment", URL + "\r\nx: y", "https://127.0.0.1/a"]:
            with self.assertRaisesRegex(ValueError, "proof.txt · HTTP 302 · redirect") as e:
                self.execute([reply(302, {"Location": bad})])
            self.assertNotIn("canary", str(e.exception))
            self.assertEqual(len(self.seen), 1)
        redirect = reply(302, {"location": URL})
        for last in [redirect, reply(200, TEXT, b"x" * (MAX_SIZE + 1)), reply(401)]:
            with self.assertRaises(ValueError):
                self.execute([redirect, last])
            self.assertEqual(len(self.seen), 2)

    def test_limits_and_headers(self):
        with self.assertRaisesRegex(ValueError, "not ready"):
            self.execute([reply(202, {"retry-after": "0"})] * 3)
        self.assertEqual(len(self.seen), 3)
        for headers in [{"Content-Encoding": "gzip, gzip"}, {"Content-Length": "no"},
                        {"Content-Length": "2"}, {"Transfer-Encoding": "gzip"}]:
            with self.assertRaisesRegex(ValueError, "HTTP 200"):
                self.execute([reply(200, TEXT | headers, b"x")])
        with self.assertRaisesRegex(ValueError, "timeout"):
            fetch(PREFIX, "file.txt", 0)

    def test_wire_transport(self):
        # Exercise the real HTTPConnection streaming and identity header, entirely on loopback.
        from http.server import BaseHTTPRequestHandler, HTTPServer

        class LocalResponse(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.end_headers()
                self.wfile.write(self.headers["Accept-Encoding"].encode())

            def log_message(self, *args):
                pass

        with HTTPServer(("127.0.0.1", 0), LocalResponse) as server:
            Thread(target=server.handle_request, daemon=True).start()
            url = f"http://127.0.0.1:{server.server_port}/fixture"
            self.assertEqual(fetch(url, "a.txt", time.monotonic() + 5), b"identity")


class FolderTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "folder.sqlite"
        self.files = {n: (FIXTURES / n).read_bytes() for n in APPROVED if n != "proof.txt"}
        self.mutate = lambda page: None
        self.calls = []

    def respond(self, r):
        self.calls.append(r.path)
        names = list(self.files)
        if r.path.endswith("/folders/55/items"):
            entries = [dict(type="file", id=str(i), name=n, size=len(self.files[n]),
                            parent={"id": "55"}, sha1=hashlib.sha1(self.files[n], usedforsecurity=False).hexdigest())
                       for i, n in enumerate(names, 1)]
            page = {"entries": entries, "next_marker": None}
            self.mutate(page)
            return reply(200, {"Content-Type": "application/json"}, json.dumps(page).encode())
        name = names[int(r.path.split("/")[-2]) - 1]
        return reply(200, {"Content-Type": "application/octet-stream"}, self.files[name])

    def source(self, private=False):
        return Box(PREFIX, folder="55", transport=transport(self.respond), private=private)

    def test_folder_two_phases_and_evidence(self):
        scan_phase(self.path, self.source(), False)
        self.files["proof.txt"] = (FIXTURES / "proof.txt").read_bytes()
        scan_phase(self.path, self.source(), True)
        app = application(self.path)
        seen = []

        def get(route):
            seen.append(route)
            if len(seen) == 1:
                raise ConnectionRefusedError
            body = b"".join(app(dict(PATH_INFO=route, HTTP_HOST="localhost:8080",
                                     REQUEST_METHOD="GET"), lambda *args: None))
            return json.loads(body)

        with patch("tests.live.time.sleep"):
            first = digest(self.path, get)
            self.assertEqual(sum("/evidence/" in route for route in seen), 16)
            self.assertEqual(first, digest(self.path, get))

    def test_new_document_private_only(self):
        self.files["another.txt"] = (FIXTURES / "proof.txt").read_bytes()
        self.files["unknown.txt"] = b"Unknown"
        with self.assertRaises(ValueError):
            cycle(self.path, self.source(), DEMO_DAY)
        self.assertFalse(self.path.exists())
        cycle(self.path, self.source(True), DEMO_DAY)
        info = overview(self.path)
        self.assertIn("quarantined", [d["kind"] for d in info["documents"]])
        self.assertIn("2027-01-05", [c["deadline"] for c in info["cases"]])
        with self.assertRaises(ValueError):
            check_public(self.path)
        self.files["another.txt"] = self.files["another.txt"].replace(b"12-22", b"12-23")
        self.assertEqual(cycle(self.path, self.source(True), DEMO_DAY)["cases_changed"], 1)
        self.assertIn("2027-01-06", [c["deadline"] for c in overview(self.path)["cases"]])

    def test_scope_and_incomplete_listing(self):
        for bad in ["0", "../", "-2"]:
            with self.assertRaises(ValueError):
                Box(PREFIX, folder=bad)
        for mutate in [lambda p: p.update(next_marker="more"),
                       lambda p: p["entries"][0].update(parent={"id": "99"}),
                       lambda p: p["entries"][0].update(type="folder"),
                       lambda p: p["entries"][0].update(size=MAX_SIZE + 1),
                       lambda p: p.update(entries=p["entries"] * 3)]:
            self.mutate = mutate
            with self.assertRaises(ValueError):
                list(self.source().collect())
        self.assertTrue(all(url.endswith("/items") for url in self.calls))
        self.mutate = lambda p: p["entries"][0].update(sha1="0" * 40)
        with self.assertRaisesRegex(ValueError, "changed"):
            cycle(self.path, self.source(), DEMO_DAY)
        self.assertFalse(self.path.exists())


class ServerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "test.sqlite"
        cycle(self.path, Local(), DEMO_DAY)

    def test_headers_host_budget(self):
        app = application(self.path, hosts=["review.sprites.app"])

        def send(route, method="GET", host="review.sprites.app"):
            out = []
            body = b"".join(app(dict(PATH_INFO=route, REQUEST_METHOD=method, HTTP_HOST=host),
                                lambda code, headers: out.extend([int(code[:3]), dict(headers)])))
            return *out, body

        self.assertEqual(send("/", host="foreign.example")[0], 403)
        self.assertEqual(send("/health", "HEAD")[2], b"")
        self.assertEqual(send("/health", "OPTIONS")[1]["Allow"], "GET, HEAD")
        self.assertIn("max-age", send("/manrope.woff2")[1]["Cache-Control"])
        self.assertEqual(send("/api/cases")[1]["Cache-Control"], "no-store")
        with patch("rescue.server.time.monotonic", return_value=0):
            self.assertTrue(all(send("/health")[0] == 200 for _ in range(150)))
            self.assertEqual(send("/health")[0], 429)

    def test_chunked_and_concurrent_get(self):
        server = make_server(application(self.path, 18091), "127.0.0.1", 18091)
        Thread(target=server.run, daemon=True).start()
        self.addCleanup(server.close)

        def call(method, route, body=None, headers=None):
            conn = http.client.HTTPConnection("127.0.0.1", 18091, timeout=15)
            try:
                conn.request(method, route, body, headers or {}, encode_chunked=body is not None)
                with conn.getresponse() as response:
                    response.read()
                    return response.status
            finally:
                conn.close()

        headers = {"Origin": "http://127.0.0.1:18091", "X-Rescue-Demo": "1"}
        for body in [[], [b"x"]]:
            self.assertEqual(call("POST", "/demo/include", iter(body), headers), 403)
        self.assertEqual(call("HEAD", "/health"), 200)
        with ThreadPoolExecutor(6) as pool:
            self.assertEqual(list(pool.map(lambda _: call("GET", "/api/cases"), range(18))), [200] * 18)
        self.assertEqual(len(overview(self.path)["documents"]), 15)
