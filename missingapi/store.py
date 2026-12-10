"""SQLite audit state and immutable JSON artifacts."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from .contract import SCHEMA_VERSION, canonical_json, digest


def now():
    return datetime.now(timezone.utc).isoformat()


class Store:
    def __init__(self, root: Path):
        self.root = root
        self.artifacts = root / "artifacts"
        self.artifacts.mkdir(parents=True, exist_ok=True)
        self.db = root / "missingapi.sqlite3"
        with self.transaction(write=True) as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS audits (
                id TEXT PRIMARY KEY, creation_key TEXT UNIQUE NOT NULL, document TEXT NOT NULL
            )""")
            conn.execute("""CREATE TABLE IF NOT EXISTS receipts (
                audit_id TEXT NOT NULL REFERENCES audits(id) ON DELETE CASCADE,
                bundle_digest TEXT NOT NULL, document TEXT NOT NULL,
                PRIMARY KEY (audit_id, bundle_digest)
            )""")
            conn.execute("""CREATE TABLE IF NOT EXISTS release_keys (
                audit_id TEXT NOT NULL, release_key TEXT NOT NULL, bundle_digest TEXT NOT NULL,
                PRIMARY KEY (audit_id, release_key),
                FOREIGN KEY (audit_id, bundle_digest) REFERENCES receipts(audit_id, bundle_digest) ON DELETE CASCADE
            )""")

    @contextmanager
    def transaction(self, *, write=False):
        conn = sqlite3.connect(self.db, timeout=30)
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            with conn:
                conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield conn
        finally:
            conn.close()

    def artifact(self, data: dict) -> str:
        data = {"schema_version": SCHEMA_VERSION, **data}
        sha = digest(data).removeprefix("sha256:")
        path = self.artifacts / f"{sha}.json"
        if not path.exists():
            temp = self.artifacts / f".{sha}.{uuid4().hex}.tmp"
            try:
                temp.write_text(canonical_json(data), encoding="utf-8")
                try:
                    temp.replace(path)
                except PermissionError:
                    if not path.exists():
                        raise
            finally:
                temp.unlink(missing_ok=True)
        return sha

    def read(self, conn, audit_id):
        row = conn.execute("SELECT document FROM audits WHERE id = ?", (audit_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def find_creation(self, conn, key):
        row = conn.execute("SELECT document FROM audits WHERE creation_key = ?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def list(self, conn):
        return [json.loads(row[0]) for row in conn.execute("SELECT document FROM audits ORDER BY rowid")]

    def create(self, conn, key, data):
        conn.execute("INSERT INTO audits VALUES (?, ?, ?)", (data["audit_id"], key, canonical_json(data)))

    def save(self, conn, data):
        conn.execute("UPDATE audits SET document = ? WHERE id = ?", (canonical_json(data), data["audit_id"]))

    def release(self, conn, audit_id, key, bundle_digest, receipt=None):
        existing = conn.execute("""SELECT r.document FROM release_keys k JOIN receipts r
            USING (audit_id, bundle_digest) WHERE k.audit_id = ? AND k.release_key = ?""", (audit_id, key)).fetchone()
        if existing:
            return json.loads(existing[0])
        existing = conn.execute("SELECT document FROM receipts WHERE audit_id = ? AND bundle_digest = ?",
                                (audit_id, bundle_digest)).fetchone()
        if not existing and receipt is None:
            return None
        if existing:
            receipt = json.loads(existing[0])
        else:
            conn.execute("INSERT INTO receipts VALUES (?, ?, ?)", (audit_id, bundle_digest, canonical_json(receipt)))
        conn.execute("INSERT INTO release_keys VALUES (?, ?, ?)", (audit_id, key, bundle_digest))
        return receipt
