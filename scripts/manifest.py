"""Create the strict folder template once. Fill only on the approved Sprite."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
with (root / "box.local.json").open("x", encoding="utf-8") as target:
    target.write('{"prefix": "", "folder": ""}\n')
