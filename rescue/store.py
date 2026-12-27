"""Append-only document versions and decisions, transactional current projections."""
import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path

from .extract import extract
from .plan import resolve
from .sources import MAX_COUNT, MAX_SIZE, Source

SCHEMA = """
CREATE TABLE IF NOT EXISTS metadata(source TEXT, day TEXT);
CREATE TABLE IF NOT EXISTS documents(
 id INTEGER PRIMARY KEY, name TEXT, version INTEGER, hash TEXT, kind TEXT,
 fields TEXT, original BLOB, active INTEGER DEFAULT 1, UNIQUE(name,version));
CREATE UNIQUE INDEX IF NOT EXISTS current_names ON documents(name) WHERE active=1;
CREATE TABLE IF NOT EXISTS evidence(
 document INTEGER REFERENCES documents, page INTEGER, excerpt TEXT, field TEXT, value TEXT,
 PRIMARY KEY(document,field));
CREATE TABLE IF NOT EXISTS policies(document INTEGER PRIMARY KEY REFERENCES documents, terms TEXT);
CREATE TABLE IF NOT EXISTS purchases(id TEXT PRIMARY KEY, details TEXT);
CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY REFERENCES purchases,
 state TEXT, deadline TEXT, decision TEXT);
CREATE TABLE IF NOT EXISTS events(
 id INTEGER PRIMARY KEY, recorded TEXT, day TEXT, subject TEXT, message TEXT, snapshot TEXT);
"""
COLUMNS = "id,name,version,hash,kind,fields"


def encode(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False)


@contextmanager
def database(path, write=False):
    if write:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path if write else Path(path).resolve().as_uri() + "?mode=ro", uri=not write)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        if write:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA)
        with db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
    finally:
        db.close()


def documents(db):
    return [dict(dict(r), fields=json.loads(r["fields"])) for r in
            db.execute(f"SELECT {COLUMNS} FROM documents WHERE active=1 ORDER BY name")]


def cycle(path, source: Source, day: date):
    batch = {}
    for name, raw in source.collect():
        if name in batch or len(batch) >= MAX_COUNT or not 0 < len(raw) <= MAX_SIZE:
            raise ValueError("Duplicate name or input limit exceeded")
        batch[name] = raw
    if not batch:
        raise ValueError("Empty snapshot")
    with database(path, True) as db:
        previous = db.execute("SELECT * FROM metadata").fetchone()
        if previous and previous["source"] != source.name:
            raise ValueError("Sources require separate databases")
        if not previous:
            db.execute("INSERT INTO metadata VALUES (?,?)", (source.name, day.isoformat()))
        elif previous["day"] != day.isoformat():
            db.execute("UPDATE metadata SET day=?", (day.isoformat(),))

        now = datetime.now(timezone.utc).isoformat(timespec="seconds")

        def event(subject, message, snapshot=None):
            db.execute("INSERT INTO events(recorded,day,subject,message,snapshot) VALUES(?,?,?,?,?)",
                       (now, day.isoformat(), subject, message, encode(snapshot)))

        active = {r["name"]: r for r in documents(db)}
        changes = 0
        for name in sorted(batch.keys() | active.keys()):
            raw = batch.get(name)
            digest = hashlib.sha256(raw).hexdigest() if raw else None
            if name in active and active[name]["hash"] == digest:
                continue
            changes += 1
            db.execute("UPDATE documents SET active=0 WHERE name=? AND active=1", (name,))
            if not raw:
                event(None, f"Retired {name}")
                continue
            archived = db.execute("SELECT id,version FROM documents WHERE name=? AND hash=?",
                                  (name, digest)).fetchone()
            if archived:
                db.execute("UPDATE documents SET active=1 WHERE id=?", (archived["id"],))
                event(None, f"Restored {name} v{archived['version']}", {"document": archived["id"]})
                continue
            kind, fields, facts = extract(name, raw)
            version = db.execute("SELECT COALESCE(MAX(version),0)+1 FROM documents WHERE name=?",
                                 (name,)).fetchone()[0]
            doc_id = db.execute("""INSERT INTO documents(name,version,hash,kind,fields,original)
                                  VALUES (?,?,?,?,?,?)""",
                                (name, version, digest, kind, encode(fields), raw)).lastrowid
            db.executemany("INSERT INTO evidence VALUES (?,?,?,?,?)",
                           [(doc_id, f["page"], f["excerpt"], f["field"], f["value"]) for f in facts])
            event(None, f"Imported {name} v{version}", {"document": doc_id})

        docs = documents(db)
        if changes:
            db.execute("DELETE FROM policies")
            db.executemany("INSERT INTO policies VALUES (?,?)",
                           [(d["id"], encode(d["fields"])) for d in docs if d["kind"] == "policy"])
        old = {r["id"]: json.loads(r["decision"]) for r in db.execute("SELECT * FROM cases")}
        updated = 0
        for case in resolve(docs, day):
            key = case["id"]
            before = old.pop(key, None)
            if before == case:
                continue
            updated += 1
            db.execute("""INSERT INTO purchases VALUES (?,?)
                       ON CONFLICT(id) DO UPDATE SET details=excluded.details""",
                       (key, encode(case["purchase"])))
            db.execute("INSERT OR REPLACE INTO cases VALUES (?,?,?,?)",
                       (key, case["state"], case["deadline"], encode(case)))
            reason = case["issues"] or [f"Missing {p} proof" for p in case["missing"]] or [case["rule"]]
            earlier = set(before["evidence"]) if before else set()
            added = [f'{d["name"]} v{d["version"]}' for d in docs
                     if d["id"] in case["evidence"] and d["id"] not in earlier]
            msg = (before["state"] + " → " if before else "") + case["state"]
            if before and added:
                msg += " · Added " + ", ".join(added)
            if earlier - set(case["evidence"]):
                msg += " · Previous evidence superseded or removed"
            event(key, msg + " · " + ". ".join(reason), case)
        for key in old:
            db.execute("DELETE FROM cases WHERE id=?", (key,))
            db.execute("DELETE FROM purchases WHERE id=?", (key,))
            event(key, "No active purchase evidence", old[key])
        return {"documents_changed": changes, "cases_changed": updated + len(old)}


def overview(path):
    with database(path) as db:
        meta = dict(db.execute("SELECT * FROM metadata").fetchone())
        cases = [json.loads(r[0]) for r in db.execute("SELECT decision FROM cases")]
        rank = {"MISSING_PROOF": 1, "AMBIGUOUS": 2, "READY": 3, "EXPIRED": 4}
        cases.sort(key=lambda c: (0 if c["urgent"] else rank[c["state"]], c["deadline"] or "z", c["id"]))
        events = []
        for r in db.execute("SELECT * FROM events ORDER BY id DESC LIMIT 200"):
            events.append(dict(dict(r), snapshot=json.loads(r["snapshot"])))
        return dict(meta, cases=cases, documents=documents(db), events=events)


def evidence(path, doc_id):
    with database(path) as db:
        r = db.execute(f"SELECT {COLUMNS} FROM documents WHERE id=?", (doc_id,)).fetchone()
        if r:
            facts = db.execute("SELECT page,excerpt,field,value FROM evidence WHERE document=? ORDER BY rowid",
                               (doc_id,))
            return dict(dict(r), fields=json.loads(r["fields"]), facts=list(map(dict, facts)))
