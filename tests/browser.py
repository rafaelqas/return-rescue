"""Run from the repository root with python -m tests.browser."""
import subprocess
from tempfile import TemporaryDirectory
from pathlib import Path
from threading import Thread
from waitress import create_server
from rescue.server import application
from rescue.sources import Local
from rescue.store import cycle
from rescue.__main__ import DEMO_DAY

with TemporaryDirectory(dir=".") as folder:
    path = Path(folder) / "browser.sqlite"
    cycle(path, Local(), DEMO_DAY)
    server = create_server(application(path, 18089), host="127.0.0.1", port=18089)
    Thread(target=server.run, daemon=True).start()
    try:
        subprocess.run(["node", "tests/ui.cjs"], check=True, timeout=90)
    finally:
        server.close()
