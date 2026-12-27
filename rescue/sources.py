"""Bounded readers for an explicit, complete set of fictional documents."""
import hashlib
import json
import re
import time
from collections.abc import Iterable
from pathlib import Path
from typing import Protocol

import httpx

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"
PROOF = "proof.txt"
MAX_SIZE = 2 * 1024 * 1024
MAX_COUNT = 40
APPROVED = json.loads((ROOT / "rescue/approved.json").read_text())


class Source(Protocol):
    name: str

    def collect(self) -> Iterable[tuple[str, bytes]]: ...


def validate_name(name):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}\.(txt|pdf)", name):
        raise ValueError("Unsupported document name")


def read_local(folder, name):
    validate_name(name)
    path = folder / name
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_SIZE:
        raise ValueError("Invalid file or size")
    with path.open("rb") as stream:
        return stream.read(MAX_SIZE + 1)


class Local:
    name = "local"

    def __init__(self, folder=FIXTURES, include_proof=False):
        self.folder = folder
        self.include_proof = include_proof

    def collect(self):
        names = []
        for path in self.folder.iterdir():
            if self.include_proof or path.name != PROOF:
                validate_name(path.name)
                names.append(path.name)
                if len(names) > MAX_COUNT:
                    raise ValueError("Document limit exceeded")
        for name in sorted(names):
            yield name, read_local(self.folder, name)


class Box:
    """Accept only a verified Sprites 2 gateway prefix and pinned fixture bytes."""
    name = "box"

    def __init__(self, prefix, files, transport=None):
        if not re.fullmatch(r"http://sprite\.internal/v1/gateway/box/[A-Za-z0-9_-]{1,128}", prefix):
            raise ValueError("Check Box gateway prefix against Fly API Usage")
        if not isinstance(files, dict) or not 1 <= len(files) <= MAX_COUNT:
            raise ValueError("Invalid file count")
        for name, file_id in files.items():
            validate_name(name)
            if name not in APPROVED:
                raise ValueError("Only reviewed fictional documents are allowed")
            if not isinstance(file_id, str) or not re.fullmatch("[1-9][0-9]{0,24}", file_id):
                raise ValueError("Invalid file ID")
        if len(set(files.values())) != len(files):
            raise ValueError("Duplicate Box ID")
        self.prefix, self.files, self.transport = prefix, files.copy(), transport

    def collect(self):
        cutoff = time.monotonic() + 90
        with httpx.Client(timeout=httpx.Timeout(10, connect=4), trust_env=False,
                          transport=self.transport, follow_redirects=False) as client:
            for name, file_id in sorted(self.files.items()):
                client.cookies.clear()
                url = f"{self.prefix}/2.0/files/{file_id}/content"
                raw = bytearray()
                try:
                    with client.stream("GET", url, headers={"Accept-Encoding": "identity"}) as r:
                        mime = r.headers.get("Content-Type", "").split(";")[0].lower()
                        allowed = "application/pdf" if name.endswith(".pdf") else "text/plain"
                        if (r.status_code != 200 or mime not in (allowed, "application/octet-stream")
                                or r.headers.get("Content-Encoding", "identity") != "identity"
                                or int(r.headers.get("Content-Length", 0)) > MAX_SIZE):
                            raise ValueError("Unexpected Box response")
                        for chunk in r.iter_raw():
                            if time.monotonic() > cutoff or len(raw) + len(chunk) > MAX_SIZE:
                                raise ValueError("Box time or size limit")
                            raw.extend(chunk)
                except (httpx.HTTPError, ValueError):
                    raise ValueError("Box download rejected. Verify grant, route and limits.") from None
                if hashlib.sha256(raw).hexdigest() != APPROVED[name]:
                    raise ValueError("Box document differs from approved fictional fixture")
                yield name, bytes(raw)
