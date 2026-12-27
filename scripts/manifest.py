"""Create a blank operator template. Fill only on the authorized Sprite."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
files = json.loads((root / "rescue/approved.json").read_text())
with (root / "box.local.json").open("x", encoding="utf-8") as target:
    json.dump({"prefix": "", "files": {name: "" for name in files if name != "proof.txt"}},
              target, indent=2)
