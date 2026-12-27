"""Exercise both Box snapshots through the real adapter with synthetic HTTP."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx

from rescue.__main__ import DEMO_DAY, check_public
from rescue.sources import APPROVED, FIXTURES, Box
from rescue.store import cycle, overview
from tests.live import verify


class SnapshotTests(unittest.TestCase):
    def test_end_to_end_with_mock_gateway(self):
        names = {str(i): n for i, n in enumerate(APPROVED, 1)}
        prefix = "http://sprite.internal/v1/gateway/box/mock"

        def respond(request):
            self.assertEqual(request.method, "GET")
            key = request.url.path.split("/")[-2]
            self.assertEqual(str(request.url), f"{prefix}/2.0/files/{key}/content")
            return httpx.Response(200, headers={"Content-Type": "application/octet-stream"},
                                  stream=httpx.ByteStream((FIXTURES / names[key]).read_bytes()))

        with TemporaryDirectory(dir=".") as folder:
            path = Path(folder) / "verified.sqlite"
            for proof in [False, True]:
                files = {name: key for key, name in names.items() if proof or name != "proof.txt"}
                adapter = Box(prefix, files, transport=httpx.MockTransport(respond))
                result = cycle(path, adapter, DEMO_DAY)
                self.assertEqual(result["cases_changed"], 1 if proof else 6)
                verify(overview(path), proof)
                check_public(path)
                self.assertEqual(cycle(path, adapter, DEMO_DAY)["documents_changed"], 0)
