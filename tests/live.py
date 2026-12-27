"""Explicit opt-in checks for the approved Sprite. Never run by test discovery."""
import argparse
import hashlib
import json

import httpx

from rescue.__main__ import DEMO_DAY, check_public
from rescue.sources import ROOT, APPROVED, Box
from rescue.store import cycle, encode, overview

DB = ROOT / "data/box.sqlite"
MARKER = ROOT / "data/snapshot.sha256"


def verify(info, proof):
    expected = set(APPROVED)
    if not proof:
        expected.remove("proof.txt")
    if info["source"] != "box" or {d["name"] for d in info["documents"]} != expected:
        raise RuntimeError("Unexpected source or file set")
    cases = {c["purchase"]["order"]: c for c in info["cases"]}
    mug = cases["HS-1042"]
    target = ("READY", "2027-01-05") if proof else ("MISSING_PROOF", None)
    if len(cases) != 6 or (mug["state"], mug["deadline"]) != target:
        raise RuntimeError("Unexpected review")
    if proof and not any("MISSING_PROOF → READY" in e["message"] and e["subject"] == mug["id"]
                         for e in info["events"]):
        raise RuntimeError("Run the initial snapshot first")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("initial", "proof", "before", "after"))
    phase = parser.parse_args().phase
    if phase in ("initial", "proof"):
        cfg = json.loads((ROOT / "box.local.json").read_text(encoding="utf-8-sig"))
        expected = set(APPROVED)
        if phase == "initial":
            expected.remove("proof.txt")
        if set(cfg) != {"prefix", "files"} or set(cfg["files"]) != expected:
            parser.error("Wrong allowlist for this phase")
        if phase == "proof":
            verify(overview(DB), False)
        result = cycle(DB, Box(cfg["prefix"], cfg["files"]), DEMO_DAY)
        verify(overview(DB), phase == "proof")
        check_public(DB)
        print(phase, "Box snapshot verified", result)
        return

    with httpx.Client(trust_env=False, timeout=10, base_url="http://127.0.0.1:8080") as client:
        if client.get("/health").raise_for_status().json() != {"ok": True}:
            raise RuntimeError("Unhealthy service")
        view = client.get("/api/cases").raise_for_status().json()
    verify(view, True)
    if view.pop("interactive") or view != overview(DB):
        raise RuntimeError("Server snapshot mismatch or unexpected interactive mode")
    digest = hashlib.sha256(encode(view).encode()).hexdigest()
    if phase == "before":
        MARKER.write_text(digest)
    elif MARKER.read_text() != digest:
        raise RuntimeError("Snapshot changed since baseline")
    print(phase, "read-only snapshot", digest)


if __name__ == "__main__":
    main()
