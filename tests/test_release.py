from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from rescue.sources import ROOT, FIXTURES, APPROVED
from scripts.lifecycle import verify_cycle


class ReleaseTests(unittest.TestCase):
    def test_lf_and_pins(self):
        for file in (ROOT / "scripts").glob("*.sh"):
            self.assertNotIn(b"\r", file.read_bytes())
        self.assertEqual({p.name: sha256(p.read_bytes()).hexdigest() for p in FIXTURES.iterdir()},
                         APPROVED)

    def test_lifecycle_dry_run(self):
        calls, emitted = [], []
        states = iter(["running", "suspended", "running", "cold", "running"])

        def fake(*args):
            calls.append(args[0])
            if args[0] == "list":
                return json.dumps({"sprites": [{"name": "test", "status": next(states)}]})
            if args[0] == "exec":
                return args[-1].split()[-1] + " read-only snapshot " + "a" * 64

        verify_cycle(fake, "test-org", "test", lambda k, v: emitted.append((k, v)))
        self.assertEqual([v for k, v in emitted if k == "status"],
                         ["running", "suspended", "running", "cold", "running"])
        self.assertEqual(calls.count("start"), 2)
        self.assertEqual(calls.count("exec"), 3)

    @patch("scripts.lifecycle.time.sleep")
    def test_warm_is_not_suspend(self, sleep):
        states = iter(["running"] + ["warm"] * 4)

        def fake(*args):
            if args[0] == "list":
                return json.dumps({"sprites": [{"name": "test", "status": next(states)}]})
            return "before read-only snapshot " + "b" * 64

        with self.assertRaisesRegex(RuntimeError, "Expected suspended"):
            verify_cycle(fake, "test-org", "test", lambda *args: None)

    def test_release_scope(self):
        from scripts.bundle import RUNTIME
        for forbidden in ["data", ".tmp", ".git", ".venv", "box.local.json", "docs"]:
            self.assertNotIn(forbidden, RUNTIME)
        self.assertIn("fixtures", RUNTIME)
