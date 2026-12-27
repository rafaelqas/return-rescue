"""Build a binary-safe archive from an explicit set of tracked release files."""
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
(root / "data").mkdir(exist_ok=True)
subprocess.run(["git", "archive", "--format=tar.gz", "-o", "data/return-rescue.tar.gz",
                "HEAD", "rescue", "web", "fixtures", "scripts", "tests", "requirements.txt", "LICENSE"],
               cwd=root, check=True)
