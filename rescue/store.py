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

CREATE TABLE IF NOT EXISTS purchases(id TEXT PRIMARY KEY, details TEXT);
CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY REFERENCES purchases,
 state TEXT, deadline TEXT, decision TEXT);
CREATE TABLE IF NOT EXISTS events(
 id INTEGER PRIMARY KEY, recorded TEXT, day TEXT, subject TEXT, message TEXT, snapshot TEXT);
"""
class NoSnapshot(RuntimeError):
    """No complete scan has committed yet."""


def initialized(path):
    if not Path(path).is_file():
        return False
    with database(path) as db:
        return bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='metadata'").fetchone()
                    and db.execute("SELECT 1 FROM metadata").fetchone())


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
        with db:
            if write:
                db.executescript("BEGIN IMMEDIATE;\n" + SCHEMA)
                # Derived only, never authoritative. Retain all document versions.
                if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='policies'").fetchone():
                    db.execute("DROP TABLE policies")
                db.execute("""CREATE VIEW IF NOT EXISTS policies AS SELECT id AS document, fields AS terms
                           FROM documents WHERE active=1 AND kind='policy'""")
                db.execute("CREATE INDEX IF NOT EXISTS case_events ON events(subject,id)")
            else:
                db.execute("BEGIN")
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

        if previous and previous["day"] != day.isoformat():
            event(None, f"Review date changed from {previous['day']} to {day}")

        active = {r["name"]: r for r in documents(db)}
        changes = 0
        for name in sorted(batch.keys() | active.keys()):
            raw = batch.get(name)
            digest = hashlib.sha256(raw).hexdigest() if raw else None
            if name in active and active[name]["hash"] == digest:
                continue
            changes += 1
            db.execute("UPDATE documents SET active=0 WHERE name=? AND active=1", (name,))
            if name in active:
                event(None, f"Retired {name}", {"document": active[name]["id"]})
            if not raw:
                continue
            archived = db.execute("SELECT id,version FROM documents WHERE name=? AND hash=?",
                                  (name, digest)).fetchone()
            if archived:
                db.execute("UPDATE documents SET active=1 WHERE id=?", (archived["id"],))
                event(None, f"Restored {name} v{archived['version']}", {"document": archived["id"]})
                continue
            try:
                kind, fields, facts = extract(name, raw)
            except ValueError:
                if not getattr(source, "quarantine", False):
                    raise
                kind, fields, facts = "quarantined", {"issues": ["Unsupported document. Check the source."]}, []
            version = db.execute("SELECT COALESCE(MAX(version),0)+1 FROM documents WHERE name=?",
                                 (name,)).fetchone()[0]
            doc_id = db.execute("""INSERT INTO documents(name,version,hash,kind,fields,original)
                                  VALUES (?,?,?,?,?,?)""",
                                (name, version, digest, kind, encode(fields), raw)).lastrowid
            db.executemany("INSERT INTO evidence VALUES (?,?,?,?,?)",
                           [(doc_id, f["page"], f["excerpt"], f["field"], f["value"]) for f in facts])
            action = "Quarantined" if kind == "quarantined" else "Imported"
            event(None, f"{action} {name} v{version}", {"document": doc_id})

        docs = documents(db)
        valid = [d for d in docs if d["kind"] != "quarantined"]
        if not valid:
            raise ValueError("No readable documents")
        old = {r["id"]: json.loads(r["decision"]) for r in db.execute("SELECT * FROM cases")}
        updated = 0
        for case in resolve(valid, day):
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
            msg = case["state"]
            if before and before["state"] != case["state"]:
                msg = before["state"] + " → " + msg
            if before and before["urgent"] != case["urgent"]:
                msg += " · " + ("Entered" if case["urgent"] else "Left") + " 3-day deadline watch"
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
    if not initialized(path):
        raise NoSnapshot("No completed review. Run scan first.")
    with database(path) as db:
        meta = dict(db.execute("SELECT * FROM metadata").fetchone())
        cases = [json.loads(r[0]) for r in db.execute("SELECT decision FROM cases")]
        rank = {"MISSING_PROOF": 1, "AMBIGUOUS": 2, "READY": 3, "EXPIRED": 4}
        cases.sort(key=lambda c: (0 if c["urgent"] else rank[c["state"]], c["deadline"] or "z", c["id"]))
        activity = event_page(db, limit=200)
        return dict(meta, cases=cases, documents=documents(db), events=activity["events"],
                    next_event=activity["next"])


def event_page(db, subject=None, before=None, limit=40):
    clauses, params = [], []
    if subject:
        clauses.append("subject=?")
        params.append(subject)
    if before:
        clauses.append("id<?")
        params.append(before)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    rows = db.execute("SELECT * FROM events" + where + " ORDER BY id DESC LIMIT ?",
                      (*params, limit + 1)).fetchall()
    events = []
    for row in rows[:limit]:
        item = dict(row)
        item["snapshot"] = snap = json.loads(row["snapshot"])
        if item["message"].startswith("Retired ") and not snap:
            # The original schema logged only a filename. Recover its previous activation.
            old = db.execute("""SELECT d.id FROM events e JOIN documents d
                              ON d.id=json_extract(e.snapshot,'$.document')
                              WHERE e.id<? AND d.name=? AND (e.message LIKE 'Imported %'
                              OR e.message LIKE 'Restored %') ORDER BY e.id DESC LIMIT 1""",
                             (row["id"], row["message"][8:])).fetchone()
            if old:
                item["snapshot"] = {"document": old[0]}
        if subject and snap:
            ids = snap.get("evidence", [])
            item["sources"] = [dict(d) for d in db.execute("""SELECT id,name,version,active
                FROM documents WHERE id IN (SELECT value FROM json_each(?)) ORDER BY name""", (encode(ids),))]
        events.append(item)
    return {"events": events, "next": events[-1]["id"] if len(rows) > limit else None}


def history(path, subject=None, before=None):
    with database(path) as db:
        return event_page(db, subject, before)


def evidence(path, doc_id):
    with database(path) as db:
        r = db.execute(f"SELECT {COLUMNS},active FROM documents WHERE id=?", (doc_id,)).fetchone()
        if r:
            facts = db.execute("SELECT page,excerpt,field,value FROM evidence WHERE document=? ORDER BY rowid",
                               (doc_id,))
            return dict(dict(r), active=bool(r["active"]), fields=json.loads(r["fields"]), facts=list(map(dict, facts)))
