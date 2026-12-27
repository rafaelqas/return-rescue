"""Upload one release to a fresh directory on an existing, approved Sprite."""
import argparse
from pathlib import Path
import subprocess

cli = argparse.ArgumentParser()
cli.add_argument("--org", required=True)
cli.add_argument("--sprite", required=True)
args = cli.parse_args()

archive = Path(__file__).resolve().parents[1] / "data/return-rescue.tar.gz"
with archive.open("rb") as source:
    subprocess.run(["fly", "sprites", "exec", "-o", args.org, "-s", args.sprite, "--stdin",
                    "--", "bash", "-c",
                    'set -eu; umask 077; cd "$HOME"; mkdir return-rescue; tar xzf - -C return-rescue'],
                   stdin=source, check=True)
