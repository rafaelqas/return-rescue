"""Upload one release to a fresh directory on an existing, approved Sprite."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess

cli = argparse.ArgumentParser()
cli.add_argument("--org", required=True)
cli.add_argument("--sprite", required=True)
cli.add_argument("--authorized", action="store_true")
cli.add_argument("--fly", default="fly")
args = cli.parse_args()
if not args.authorized:
    cli.error("Requires prior authorization for the named existing Sprite")

archive = Path(__file__).resolve().parents[1] / "data/release/return-rescue.tar.gz"
expected = archive.with_name("SHA256SUMS.txt").read_text().splitlines()
if f"{sha256(archive.read_bytes()).hexdigest()}  {archive.name}" not in expected:
    raise SystemExit("Archive checksum mismatch")
with archive.open("rb") as source:
    subprocess.run([args.fly, "sprites", "exec", "-o", args.org, "-s", args.sprite, "--stdin",
                    "--", "bash", "-c",
                    'set -eu; umask 077; cd "$HOME"; mkdir return-rescue; tar xzf - -C return-rescue'],
                   stdin=source, check=True)
