import argparse
import json
from datetime import date
from pathlib import Path

from .server import run
from .sources import ROOT, Box, Local
from .store import cycle, overview

DEMO_DAY = date(2026, 12, 26)


def main():
    parser = argparse.ArgumentParser(description="Return Rescue")
    parser.add_argument("command", choices=["demo", "scan", "serve", "status"], nargs="?", default="demo")
    parser.add_argument("--box", action="store_true", help="Use the separate Box database")
    parser.add_argument("--manifest", type=Path, help="Approved file IDs and verified gateway prefix")
    parser.add_argument("--proof", action="store_true", help="Include staged local evidence during scan")
    parser.add_argument("--as-of", type=date.fromisoformat, default=DEMO_DAY)
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--sprite", action="store_true", help="Read-only service on all interfaces")
    args = parser.parse_args()
    if args.sprite and args.command != "serve":
        parser.error("--sprite is for read-only serve")
    if args.command == "demo" and args.box:
        parser.error("demo is local only")
    path = ROOT / "data" / ("box.sqlite" if args.box else "local.sqlite")
    if args.command == "scan" or (args.command == "demo" and not path.exists()):
        if args.box:
            if not args.manifest or args.proof:
                parser.error("Box scans require --manifest and no --proof")
            source = Box(**json.loads(args.manifest.read_text(encoding="utf-8-sig")))
        else:
            source = Local(include_proof=args.proof)
        print(json.dumps(cycle(path, source, args.as_of)))
    if not path.is_file():
        parser.error("Run scan first")
    info = overview(path)
    if info["source"] != ("box" if args.box else "local"):
        parser.error("Source mismatch")
    if args.command == "status":
        print(json.dumps(info, indent=2))
    if args.command in ("demo", "serve"):
        run(path, args.port, args.sprite, args.command == "demo")


if __name__ == "__main__":
    main()
