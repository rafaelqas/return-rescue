"""Authorized workstation only. Observe one existing Sprite and record sanitized milestones."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import time


def verify_cycle(call, org, name, emit):
    def state(expected):
        for wait in (0, 1, 2, 3):
            time.sleep(wait)
            page = json.loads(call("list", "-o", org, "--prefix", name, "--json"))
            matches = [s for s in page["sprites"] if s["name"] == name]
            if len(matches) != 1:
                raise RuntimeError("Target missing or ambiguous")
            if matches[0]["status"] == expected:
                emit("status", expected)
                return
        raise RuntimeError(f"Expected {expected}. Check platform status and suspend eligibility.")

    def snapshot(phase):
        text = call("exec", "-o", org, "-s", name, "--", "bash", "-lc",
                    f"cd ~/return-rescue && .venv/bin/python -m tests.live {phase}")
        match = re.search(rf"^{phase} read-only snapshot ([0-9a-f]{{64}})$", text, re.M)
        if not match:
            raise RuntimeError("No verified digest")
        emit(phase, match[1])
        return match[1]

    baseline = snapshot("before")
    state("running")
    for operation, expected in [(("suspend",), "suspended"), (("stop", "--cold"), "cold")]:
        call(*operation, "-o", org, name)
        state(expected)
        call("start", "-o", org, name)
        state("running")
        if snapshot("after") != baseline:
            raise RuntimeError("Snapshot changed")


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--org", required=True)
    cli.add_argument("--sprite", required=True)
    cli.add_argument("--authorized", action="store_true")
    cli.add_argument("--fly", default="fly")
    args = cli.parse_args()
    if not args.authorized or not all(re.fullmatch("[a-z0-9][a-z0-9-]{0,62}", arg)
                                      for arg in (args.org, args.sprite)):
        cli.error("Requires prior authorization and explicit target slugs")

    def call(*words):
        p = subprocess.run([args.fly, "sprites", *words], capture_output=True,
                           encoding="utf8", errors="replace", timeout=90)
        if p.returncode:
            raise RuntimeError(f"Fly {words[0]} failed. Check the target privately.")
        return p.stdout

    folder = Path(__file__).resolve().parents[1] / "data"
    folder.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with (folder / f"lifecycle-{stamp}.jsonl").open("x") as stream:
        def emit(action, value):
            record = {"utc": datetime.now(timezone.utc).isoformat(), "action": action, "value": value}
            print(json.dumps(record), file=stream, flush=True)
            print(action, value)

        verify_cycle(call, args.org, args.sprite, emit)
        emit("result", "matched")


if __name__ == "__main__":
    main()
