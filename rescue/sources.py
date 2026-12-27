"""Bounded readers for an explicit, complete set of fictional documents."""
import hashlib
import json
import re
import time
from collections.abc import Iterable
from pathlib import Path
from typing import Protocol

from .gateway import LIMIT, fetch

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"
PROOF = "proof.txt"
MAX_SIZE = LIMIT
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


ID = r"[1-9][0-9]{0,24}"


class Box:
    """An explicit file allowlist or one non-root folder. Strict by default."""
    name = "box"

    def __init__(self, prefix, files=None, transport=None, *, folder=None, private=False):
        if not isinstance(prefix, str) or not re.fullmatch(
                r"http://sprite\.internal/v1/gateway/box/[A-Za-z0-9_-]{1,128}", prefix):
            raise ValueError("Check Box gateway prefix against Fly API Usage")
        self.prefix, self.transport, self.folder = prefix, transport, folder
        self.quarantine = private
        if folder is not None:
            if files is not None or not isinstance(folder, str) or not re.fullmatch(ID, folder):
                raise ValueError("Require a single non-root folder")
            if private:
                self.name = "box-private"
            self.files = None
        else:
            if private:
                raise ValueError("Private discovery requires a folder")
            self.validate(files)
            self.files = files.copy()

    def validate(self, files):
        if not isinstance(files, dict) or not 1 <= len(files) <= MAX_COUNT:
            raise ValueError("Invalid file count")
        for name, file_id in files.items():
            validate_name(name)
            if not self.quarantine and name not in APPROVED:
                raise ValueError("Unreviewed document")
            if not isinstance(file_id, str) or not re.fullmatch(ID, file_id):
                raise ValueError("Invalid file ID")
        if len(set(files.values())) != len(files):
            raise ValueError("Duplicate Box ID")

    def discover(self, deadline):
        url = (f"{self.prefix}/2.0/folders/{self.folder}/items"
               "?usemarker=true&limit=41&fields=id,type,name,size,parent,sha1")
        raw = fetch(url, "folder", deadline, self.transport, listing=True)
        try:
            page = json.loads(raw)
            entries = page["entries"]
            if (not isinstance(entries, list) or not 1 <= len(entries) <= MAX_COUNT
                    or page.get("next_marker") is not None or page.get("total_count", len(entries)) != len(entries)):
                raise ValueError
            files, fingerprints = {}, {}
            for item in entries:
                name, size = item["name"], item["size"]
                if (item["type"] != "file" or item["parent"]["id"] != self.folder
                        or type(size) is not int or not 0 < size <= MAX_SIZE
                        or not re.fullmatch("[a-fA-F0-9]{40}", item["sha1"])):
                    raise ValueError
                files[name] = item["id"]
                fingerprints[name] = size, item["sha1"].lower()
            if len({n.casefold() for n in files}) != len(entries):
                raise ValueError
            self.validate(files)
            return files, fingerprints
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
            raise ValueError("Incomplete or unauthorized Box folder listing") from None

    def collect(self):
        deadline = time.monotonic() + 90
        files, listed = self.discover(deadline) if self.folder else (self.files, {})
        for index, (name, file_id) in enumerate(sorted(files.items()), 1):
            label = name if name in APPROVED else f"document-{index}.{name.rsplit('.', 1)[1]}"
            raw = fetch(f"{self.prefix}/2.0/files/{file_id}/content", label, deadline, self.transport)
            # Box's SHA-1 is a listing consistency check only. Public approval always uses SHA-256.
            if listed and listed[name] != (len(raw), hashlib.sha1(raw, usedforsecurity=False).hexdigest()):
                raise ValueError(f"Box {label} · HTTP 200 · changed since listing")
            if not self.quarantine and hashlib.sha256(raw).hexdigest() != APPROVED[name]:
                raise ValueError(f"Box {label} · HTTP 200 · hash mismatch")
            yield name, raw
        if self.folder and self.discover(deadline) != (files, listed):
            raise ValueError("Folder changed during review. Retry the full scan.")


def configured_box(path, private=False):
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(config, dict) or set(config) not in ({"prefix", "files"}, {"prefix", "folder"}):
        raise ValueError("Expected prefix and either folder or files")
    return Box(**config, private=private)
