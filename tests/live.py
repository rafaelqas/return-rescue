"""Opt-in checks inside the approved Sprite. No control-plane credentials."""
import argparse
import hashlib
import http.client
import json
import time

from rescue.__main__ import DEMO_DAY, check_public
from rescue.sources import ROOT, APPROVED, configured_box
from rescue.store import cycle, database, encode, evidence, history, overview

DB = ROOT / "data/box.sqlite"
MARKER = ROOT / "data/snapshot.sha256"


def verify(info, proof):
    expected = set(APPROVED)
    if not proof:
        expected.remove("proof.txt")
    if info["source"] != "box" or {d["name"] for d in info["documents"]} != expected:
        raise RuntimeError("Unexpected source or file set")
    cases = {c["purchase"]["order"]: c for c in info["cases"]}
    decisions = {k: (c["state"], c["deadline"]) for k, c in cases.items()}
    if len(info["cases"]) != 6 or decisions != {
            "NA-2048": ("READY", "2026-12-27"), "PP-8372": ("READY", "2026-12-28"),
            "LS-5621": ("AMBIGUOUS", None), "PP-8310": ("READY", "2027-01-15"),
            "NA-1895": ("EXPIRED", "2026-12-16"),
            "HS-1042": ("READY", "2027-01-05") if proof else ("MISSING_PROOF", None)}:
        raise RuntimeError("Unexpected review")
    mug = cases["HS-1042"]
    if proof and not any("MISSING_PROOF → READY" in e["message"] and e["subject"] == mug["id"]
                         for e in info["events"]):
        raise RuntimeError("Run the initial snapshot first")


def read(path):
    conn = http.client.HTTPConnection("127.0.0.1", 8080, timeout=3)
    try:
        conn.request("GET", path)
        with conn.getresponse() as r:
            if r.status != 200 or r.getheader("Content-Encoding"):
                raise RuntimeError("Unexpected local response")
            return json.loads(r.read(2097153))
    finally:
        conn.close()


def digest(db, get=read):
    for delay in (0, 1, 2, 4):
        time.sleep(delay)
        try:
            if get("/health") == {"ok": True}:
                break
        except (OSError, http.client.HTTPException, RuntimeError):
            pass
    else:
        raise RuntimeError("Service did not wake")
    view = get("/api/cases")
    verify(view, True)
    check_public(db)
    if view.pop("interactive") or view != overview(db):
        raise RuntimeError("Server snapshot mismatch or interactive mode")
    payload = [view]
    for doc in view["documents"]:
        record = get(f"/api/evidence/{doc['id']}")
        if (record != evidence(db, doc["id"]) or not record["facts"] or not record["active"]
                or record["hash"] != APPROVED[doc["name"]]):
            raise RuntimeError("Evidence mismatch")
        payload.append(record)
    for case in view["cases"]:
        page = get(f"/api/cases/{case['id']}/events")
        if page != history(db, case["id"]) or not page["events"]:
            raise RuntimeError("History mismatch")
        payload.append(page)
    with database(db) as con:
        if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or con.execute(
                "PRAGMA foreign_key_check").fetchone():
            raise RuntimeError("SQLite integrity check failed")
        for table in ("documents", "evidence", "cases", "purchases", "events"):
            rows = con.execute(f"SELECT * FROM {table} ORDER BY rowid")
            payload.extend({k: r[k] for k in r.keys() if k != "original"} for r in rows)
    return hashlib.sha256(encode(payload).encode()).hexdigest()


class ExpectedSet:
    """Check completeness before the application transaction, including on retry."""
    name = "box"

    def __init__(self, source, proof):
        if source.name != self.name or source.quarantine:
            raise ValueError("Only reviewed Box imports may be verified")
        self.source, self.proof = source, proof

    def collect(self):
        result = list(self.source.collect())
        expected = set(APPROVED) if self.proof else set(APPROVED) - {"proof.txt"}
        if {name for name, raw in result} != expected:
            raise RuntimeError("Wrong folder contents for this phase")
        return result


def scan_phase(db, source, proof):
    source = ExpectedSet(source, proof)
    if proof:
        verify(overview(db), False)
    result = cycle(db, source, DEMO_DAY)
    view = overview(db)
    verify(view, proof)
    if proof and result != {"documents_changed": 1, "cases_changed": 1}:
        raise RuntimeError("Expected exactly one evidence and case change")
    check_public(db)
    if any(cycle(db, source, DEMO_DAY).values()) or overview(db) != view:
        raise RuntimeError("Repeat scan was not idempotent")
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("initial", "proof", "before", "after"))
    phase = parser.parse_args().phase
    if phase in ("initial", "proof"):
        source = configured_box(ROOT / "box.local.json")
        print(phase, "verified, repeat unchanged", scan_phase(DB, source, phase == "proof"))
        return
    value = digest(DB)
    if phase == "before":
        MARKER.write_text(value)
    elif MARKER.read_text() != value:
        raise RuntimeError("Snapshot changed since baseline")
    print(phase, "read-only snapshot", value)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError) as error:
        raise SystemExit(str(error)) from None
