import json
import shutil
import subprocess
import sys
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from rescue.extract import extract
from rescue.sources import FIXTURES, MAX_SIZE, Local
from rescue.store import cycle, database, evidence, overview

DAY = date(2026, 12, 26)


class AgentTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(dir=".")
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "cases.sqlite"
        self.docs = shutil.copytree(FIXTURES, Path(temp.name) / "docs")
        self.scan()

    def scan(self, proof=False, day=DAY):
        return cycle(self.path, Local(self.docs, proof), day)

    def case(self, order):
        return next(c for c in overview(self.path)["cases"] if c["purchase"]["order"] == order)

    def change(self, name, old, new):
        p = self.docs / name
        text = p.read_text()
        self.assertIn(old, text)
        p.write_text(text.replace(old, new))

    def test_pdf_and_evidence(self):
        r = evidence(self.path, 1)
        self.assertEqual(r["kind"], "confirmation")
        self.assertEqual(r["fields"]["order"], "HS-1042")
        self.assertEqual(r["facts"][0]["page"], 1)
        self.assertEqual(len(r["hash"]), 64)
        self.assertTrue(any(f["excerpt"] == "SKU: MG-12" for f in r["facts"]))

    def test_exact_money(self):
        p = self.case("NA-2048")["purchase"]
        self.assertEqual((p["currency"], p["minor"]), ("USD", 12999))
        for total in ["USD 1.011", "JPY 1.00", "USD 1,23"]:
            with self.assertRaises(ValueError):
                extract("a.txt", f"Receipt\nMerchant: Shop\nTotal: {total}".encode())

    def test_priority_and_calendar(self):
        cases = overview(self.path)["cases"]
        self.assertEqual(len(cases), 6)
        self.assertEqual([c["deadline"] for c in cases if c["urgent"]], ["2026-12-27", "2026-12-28"])
        self.assertEqual(cases[-1]["state"], "EXPIRED")
        self.scan(day=date(2026, 12, 27))
        self.assertEqual(self.case("NA-2048")["state"], "READY")
        self.scan(day=date(2026, 12, 28))
        self.assertEqual(self.case("NA-2048")["state"], "EXPIRED")

    def test_extension(self):
        self.assertEqual(self.case("PP-8310")["deadline"], "2027-01-15")
        self.assertIn("Holiday", self.case("PP-8310")["rule"])
        self.assertNotIn("Holiday", self.case("PP-8372")["rule"])

    def test_unclear_holiday(self):
        self.change("pine-21.txt", "2027-01-15", "ask staff")
        self.scan()
        c = self.case("PP-8310")
        self.assertEqual(c["state"], "AMBIGUOUS")
        self.assertIsNone(c["deadline"])

    def test_conflict_and_effective_date(self):
        c = self.case("LS-5621")
        self.assertEqual((c["state"], len(c["policy_ids"])), ("AMBIGUOUS", 2))
        self.assertIsNone(c["deadline"])
        self.change("lumen-14.txt", "2026-12-31", "2026-12-17")
        self.scan()
        self.assertEqual(self.case("LS-5621")["deadline"], "2027-01-17")

    def test_reject_name_only(self):
        self.change("pine-21.txt", "Merchant ID: pine", "Merchant ID: pines")
        self.change("NA-2048.txt", "Merchant ID: north", "")
        self.scan()
        for order in ["PP-8372", "NA-2048"]:
            self.assertEqual(self.case(order)["state"], "AMBIGUOUS")
            self.assertFalse(self.case(order)["policy_ids"])

    def test_conflicting_sku(self):
        self.change("HS-1042.txt", "MG-12", "MG-14")
        self.scan(True)
        self.assertIn("Conflicting sku", self.case("HS-1042")["issues"])

    def test_no_receipt(self):
        (self.docs / "HS-1042.txt").unlink()
        self.scan(True)
        self.assertEqual(self.case("HS-1042")["missing"], ["receipt"])

    def test_reassessment_and_withdrawal(self):
        c = self.case("HS-1042")
        self.assertEqual(c["state"], "MISSING_PROOF")
        self.assertIsNone(c["deadline"])
        self.assertEqual(self.scan(True), {"documents_changed": 1, "cases_changed": 1})
        c = self.case("HS-1042")
        self.assertEqual((c["state"], c["deadline"]), ("READY", "2027-01-05"))
        history = overview(self.path)["events"]
        self.assertIn("MISSING_PROOF → READY", history[0]["message"])
        self.assertIn("proof.txt", history[0]["message"])
        self.scan()
        self.assertEqual(self.case("HS-1042")["state"], "MISSING_PROOF")
        self.assertEqual(evidence(self.path, 16)["kind"], "delivery")

    def test_reuse_unchanged_proof(self):
        self.scan(True)
        self.scan()
        self.scan(True)
        with database(self.path) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM documents").fetchone()[0], 16)

    def test_reviewed_history(self):
        from rescue.__main__ import check_public
        check_public(self.path)
        self.change("HS-1042.txt", "38.50", "12.00")
        self.scan()
        self.change("HS-1042.txt", "12.00", "38.50")
        self.scan()
        with self.assertRaises(ValueError):
            check_public(self.path)

    def test_incomplete_receipt(self):
        self.change("HS-1042.txt", "Total: USD 38.50", "")
        self.scan(True)
        self.assertEqual(self.case("HS-1042")["missing"], ["receipt"])

    def test_incremental_versions(self):
        self.change("north-10.txt", "Days: 10", "Days: 12")
        with patch("rescue.store.extract", wraps=extract) as parser:
            self.assertEqual(self.scan(), {"documents_changed": 1, "cases_changed": 2})
            self.assertEqual(parser.call_count, 1)
        self.assertEqual(self.case("NA-2048")["deadline"], "2026-12-29")
        with database(self.path) as db:
            versions = db.execute("SELECT version,hash FROM documents WHERE name='north-10.txt' ORDER BY version").fetchall()
            self.assertEqual([v[0] for v in versions], [1, 2])
            self.assertNotEqual(versions[0][1], versions[1][1])

    def test_idempotent(self):
        before = overview(self.path)
        with patch("rescue.store.extract", side_effect=AssertionError):
            self.assertEqual(self.scan(), {"documents_changed": 0, "cases_changed": 0})
        self.assertEqual(before, overview(self.path))

    def test_atomic_invalid_batch(self):
        before = overview(self.path)
        self.change("HS-1042.txt", "38.50", "10.01")
        (self.docs / "z.txt").write_bytes(b"bad document")
        with self.assertRaises(ValueError):
            self.scan()
        self.assertEqual(before, overview(self.path))

    def test_restart_in_new_process(self):
        self.scan(True)
        cmd = "from rescue.store import overview, json; import sys; print(json.dumps(overview(sys.argv[1])))"
        self.assertEqual(json.loads(subprocess.check_output([sys.executable, "-c", cmd, self.path])),
                         overview(self.path))

    def test_limits(self):
        for i in range(26):
            shutil.copy(self.docs / "HS-1042.txt", self.docs / f"{i}.txt")
        with self.assertRaisesRegex(ValueError, "limit"):
            self.scan()
        for name, raw in [("../x.txt", b"x"), ("x.js", b"x"), ("x.pdf", b"not PDF"),
                          ("x.txt", b"x" * (MAX_SIZE + 1)), ("x.txt", b""),
                          ("x.txt", b"Receipt\nMerchant: Store\nMerchant: Shop")]:
            with self.assertRaises(ValueError):
                extract(name, raw)
