import sqlite3
import subprocess
import sys
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from rescue.__main__ import DEMO_DAY, main
from rescue.extract import extract
from rescue.plan import resolve
from rescue.sources import Local, FIXTURES
from rescue.store import NoSnapshot, cycle, database, history, initialized, overview, evidence


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(dir=".")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "data/local.sqlite"

    def test_initial_retry(self):
        with patch("rescue.store.extract", side_effect=ValueError):
            with self.assertRaises(ValueError):
                cycle(self.path, Local(), DEMO_DAY)
        self.assertFalse(initialized(self.path))
        with self.assertRaises(NoSnapshot):
            overview(self.path)
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM sqlite_master").fetchone()[0], 0)
            db.execute("CREATE TABLE metadata(source TEXT,day TEXT)")
        db.close()
        with patch("rescue.__main__.ROOT", self.root), patch.object(sys, "argv", ["rescue"]), \
                patch("rescue.__main__.run") as serve:
            main()
            serve.assert_called_once()
        self.assertEqual(len(overview(self.path)["cases"]), 6)

    def test_event_pages_and_retirement(self):
        cycle(self.path, Local(include_proof=True), DEMO_DAY)
        cycle(self.path, Local(), DEMO_DAY)
        page = history(self.path)
        retirement = next(e for e in page["events"] if e["message"] == "Retired proof.txt")
        self.assertIs(evidence(self.path, retirement["snapshot"]["document"])["active"], False)
        with database(self.path, True) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM policies").fetchone()[0], 5)
            db.executemany("INSERT INTO events(message,snapshot) VALUES ('noise','null')",
                           [()] * 231)
        old = overview(self.path)["cases"][0]
        self.assertEqual(len(history(self.path, old["id"])["events"]), 1)
        cursor, ids = None, []
        while True:
            page = history(self.path, before=cursor)
            ids.extend(e["id"] for e in page["events"])
            cursor = page["next"]
            if not cursor:
                break
        self.assertEqual(ids, sorted(set(ids), reverse=True))
        self.assertGreater(len(ids), 250)

    def test_date_transitions(self):
        for day in [date(2026, 12, 29), date(2026, 12, 30), date(2027, 1, 2)]:
            cycle(self.path, Local(include_proof=True), day)
        messages = [e["message"] for e in overview(self.path)["events"]]
        self.assertIn("Review date changed from 2026-12-29 to 2026-12-30", messages)
        self.assertIn("Entered 3-day", messages[0])
        self.assertNotIn("READY → READY", messages[0])

    def test_decision_consistency(self):
        base = "\nMerchant: A\nMerchant ID: a\n"
        receipt = "Receipt" + base + "Order: O\nPurchased: 2026-12-01\nTotal: USD 1.00\nDelivered: 2026-12-20"
        policy = ("Return policy" + base + "Valid from: 2026-01-01\nValid through: 2026-12-31\n"
                  "Days: 10\nProof: receipt, delivery\nStarts: ")
        for start, state in [("purchase", "EXPIRED"), ("delivery", "MISSING_PROOF")]:
            docs = []
            for i, text in enumerate([receipt, policy + start]):
                k, f, _ = extract("file.txt", text.encode())
                docs.append(dict(id=i, fields=f, kind=k))
            case = next(resolve(docs, DEMO_DAY))
            self.assertEqual(case["state"], state)
            self.assertIsNone(case["purchase"]["delivered"])
            self.assertEqual(case["missing"], [] if start == "purchase" else ["delivery"])

    def test_policy_and_punctuation(self):
        policy = b"Return policy\nMerchant: A\nHoliday: unknown\nProof: unknown"
        issues = extract("a.txt", policy)[1]["issues"]
        self.assertEqual(len(issues), 3)
        data = b"Receipt\nMerchant: O'Reilly\nProduct: Gift: #4 + $5 20%\nTotal: USD "
        self.assertEqual(extract("a.txt", data + b"0.01")[1]["minor"], 1)
        for raw in [data + b"0.00", b"Receipt\nMerchant: <script>", b"Receipt\nMerchant: a\x00b"]:
            with self.assertRaises(ValueError):
                extract("a.txt", raw)

    def test_pdf_limits(self):
        pdf = (FIXTURES / "HS-1042-order.pdf").read_bytes()
        self.assertEqual(extract("a.pdf", pdf)[0], "confirmation")
        with patch("rescue.extract.subprocess.run", side_effect=subprocess.TimeoutExpired("worker", 8)):
            with self.assertRaisesRegex(ValueError, "worker limit"):
                extract("a.pdf", pdf)
        # Reserve memory in a bounded child without supplying any hostile PDF.
        script = ("from rescue.pdf_worker import constrain, MEMORY\nconstrain()\n"
                  "try: bytearray(MEMORY + 1)\nexcept MemoryError: print('limited')")
        result = subprocess.run([sys.executable, "-c", script], capture_output=True, timeout=12)
        self.assertEqual(result.stdout.strip(), b"limited")
        import pypdfium2 as pdfium
        from io import BytesIO
        with pdfium.PdfDocument.new() as doc:
            for count in range(1, 7):
                doc.new_page(100, 100)
                if count in (1, 6):
                    out = BytesIO()
                    doc.save(out)
                    with self.assertRaises(ValueError):
                        extract("a.pdf", out.getvalue())
