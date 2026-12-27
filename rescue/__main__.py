import argparse
import hashlib
import re
import json
import sqlite3
from datetime import date
from pathlib import Path

from .server import run
from .sources import APPROVED, ROOT, Local, configured_box
from .store import cycle, database, initialized, overview

DEMO_DAY = date(2026, 12, 26)


def check_public(path):
    with database(path) as db:
        if db.execute("SELECT source FROM metadata").fetchone()[0] == "box-private":
            raise ValueError("Discovery snapshots cannot be served on a Sprite")
        for row in db.execute("SELECT name,hash,original FROM documents"):
            if hashlib.sha256(row["original"]).hexdigest() != row["hash"]:
                raise ValueError("Invalid archive hash")
            if APPROVED.get(row["name"]) != row["hash"]:
                raise ValueError("Unreviewed document in snapshot or history")


def main():
    parser = argparse.ArgumentParser(description="Return Rescue")
    parser.add_argument("command", choices=["demo", "scan", "serve", "status"], nargs="?", default="demo")
    parser.add_argument("--box", action="store_true", help="Use the separate Box database")
    parser.add_argument("--manifest", type=Path, help="Approved folder or file IDs and verified gateway prefix")
    parser.add_argument("--proof", action="store_true", help="Include staged local evidence during scan")
    parser.add_argument("--as-of", type=date.fromisoformat, default=DEMO_DAY)
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--sprite", action="store_true", help="Read-only service on all interfaces")
    parser.add_argument("--private-folder", action="store_true",
                        help="Unpinned fictional folder, separate CLI-only database")
    parser.add_argument("--host", action="append", default=[], help="Exact Sprite hostname")
    args = parser.parse_args()
    if args.private_folder and (not args.box or args.command not in {"scan", "status"}):
        parser.error("--private-folder is limited to Box scan and status")
    if args.sprite and (not args.host or not all(re.fullmatch(
            r"[a-z0-9][a-z0-9-]{0,62}\.sprites\.app", h) for h in args.host)):
        parser.error("Supply each exact assigned hostname with --host")
    if args.sprite and not args.box:
        parser.error("Sprite service requires a verified Box snapshot")
    if args.sprite and args.command != "serve":
        parser.error("--sprite is for read-only serve")
    if args.command == "demo" and args.box:
        parser.error("demo is local only")
    path = ROOT / "data" / ("box.sqlite" if args.box else "local.sqlite")
    if args.private_folder:
        path = ROOT / "data/box-private.sqlite"
    if args.command == "scan" or (args.command == "demo" and not initialized(path)):
        if args.box:
            if not args.manifest or args.proof:
                parser.error("Box scans require --manifest and no --proof")
            source = configured_box(args.manifest, private=args.private_folder)
        else:
            source = Local(include_proof=args.proof)
        print(json.dumps(cycle(path, source, args.as_of)))
    if not initialized(path):
        parser.error("Run scan first")
    info = overview(path)
    if info["source"] != ("box-private" if args.private_folder else "box" if args.box else "local"):
        parser.error("Source mismatch")
    if args.command == "status":
        print(json.dumps(info, indent=2))
    if args.command in ("demo", "serve"):
        if args.sprite:
            check_public(path)
        run(path, args.port, args.sprite, args.command == "demo", args.host)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError) as error:
        raise SystemExit(str(error)) from None
    except (OSError, sqlite3.Error):
        raise SystemExit("Cannot access configuration or database") from None
