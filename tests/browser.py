"""Temporary local demo and explicitly simulated read-only snapshot."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread

from rescue.server import application, make_server
from rescue.sources import Local
from rescue.store import cycle
from rescue.__main__ import DEMO_DAY
from tests.test_protocol import FolderTests

with TemporaryDirectory(dir=".") as folder:
    path = Path(folder) / "browser.sqlite"
    cycle(path, Local(), DEMO_DAY)
    mock = FolderTests()
    mock.setUp()
    try:
        mock.test_folder_two_phases_and_evidence()
        servers = [
            make_server(application(path, 18089), "127.0.0.1", 18089),
            make_server(application(mock.path, port=18090), "127.0.0.1", 18090),
        ]
        for server in servers:
            Thread(target=server.run, daemon=True).start()
        Path("docs/remediation").mkdir(parents=True, exist_ok=True)
        try:
            subprocess.run(["node", "tests/ui.cjs"], check=True, timeout=150)
        finally:
            for server in servers:
                server.close()
    finally:
        mock.doCleanups()
