"""SQLite transactions and schema migrations. Private files are BLOBs, never paths from users."""

import os
import sqlite3
import time
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "data" / "tenderai.db"
CHILDREN = {
    "finances": "financial_records",
    "projects": "company_projects",
    "certifications": "company_certifications",
    "attributes": "company_attributes",
}
STAMP = """created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
           updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP"""
COMPANY_FK = "FOREIGN KEY(user_id,company_id) REFERENCES companies(user_id,id)"
TENDER_FK = "FOREIGN KEY(user_id,tender_id) REFERENCES tender_documents(user_id,id)"
V1 = [
    f"""CREATE TABLE users(
        id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE COLLATE NOCASE,
        password_hash TEXT NOT NULL, automatic INTEGER NOT NULL DEFAULT 0,
        semantic INTEGER NOT NULL DEFAULT 0, failed INTEGER NOT NULL DEFAULT 0,
        locked_until INTEGER NOT NULL DEFAULT 0, {STAMP})""",
    """CREATE TABLE sessions(
        digest BLOB PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
        expires INTEGER NOT NULL, idle_until INTEGER NOT NULL)""",
    f"""CREATE TABLE companies(
        id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
        name TEXT NOT NULL COLLATE NOCASE, profile TEXT NOT NULL, version INTEGER NOT NULL,
        active INTEGER NOT NULL DEFAULT 0, {STAMP}, UNIQUE(user_id,name), UNIQUE(user_id,id))""",
    "CREATE UNIQUE INDEX current_company ON companies(user_id) WHERE active=1",
    *[
        f"""CREATE TABLE {table}(
        user_id INTEGER NOT NULL, company_id INTEGER NOT NULL, position INTEGER NOT NULL,
        record TEXT NOT NULL, {STAMP}, PRIMARY KEY(user_id,company_id,position), {COMPANY_FK})"""
        for table in CHILDREN.values()
    ],
    f"""CREATE TABLE company_documents(
        id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, company_id INTEGER NOT NULL,
        name TEXT NOT NULL, fingerprint TEXT NOT NULL, content BLOB NOT NULL, {STAMP},
        UNIQUE(user_id,company_id,fingerprint), {COMPANY_FK})""",
    f"""CREATE TABLE tender_documents(
        id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
        fingerprint TEXT NOT NULL, filename TEXT NOT NULL, content BLOB NOT NULL, {STAMP},
        UNIQUE(user_id,fingerprint), UNIQUE(user_id,id))""",
    f"""CREATE TABLE extracted_requirements(
        user_id INTEGER NOT NULL, tender_id INTEGER NOT NULL, config TEXT NOT NULL,
        batch TEXT NOT NULL, payload TEXT NOT NULL, {STAMP},
        PRIMARY KEY(user_id,tender_id,config,batch), {TENDER_FK})""",
    f"""CREATE TABLE eligibility_reports(
        id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, company_id INTEGER NOT NULL,
        tender_id INTEGER NOT NULL, version INTEGER NOT NULL, identity TEXT NOT NULL,
        title TEXT NOT NULL, company TEXT NOT NULL, snapshot TEXT NOT NULL, {STAMP},
        UNIQUE(user_id,id), UNIQUE(user_id,company_id,tender_id,identity),
        {COMPANY_FK}, {TENDER_FK})""",
    f"""CREATE TABLE eligibility_results(
        user_id INTEGER NOT NULL, report_id INTEGER NOT NULL, position INTEGER NOT NULL,
        result TEXT NOT NULL, {STAMP}, PRIMARY KEY(user_id,report_id,position),
        FOREIGN KEY(user_id,report_id) REFERENCES eligibility_reports(user_id,id))""",
    """CREATE TABLE jobs(
        user_id INTEGER NOT NULL REFERENCES users(id), fingerprint TEXT NOT NULL,
        token TEXT NOT NULL, expires INTEGER NOT NULL, PRIMARY KEY(user_id,fingerprint))""",
]
MIGRATIONS = (V1,)


class AccessDenied(ValueError):
    def __init__(self):
        super().__init__("Session expired or record unavailable. Sign in again.")


class Database:
    def __init__(self, path=None):
        self.path = Path(path or os.environ.get("TENDERAI_DB") or DEFAULT_PATH)
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self.transaction() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > len(MIGRATIONS):
                raise RuntimeError("This database needs a newer TenderAI version.")
            for number, migration in enumerate(MIGRATIONS[version:], version + 1):
                for statement in migration:
                    db.execute(statement)
                db.execute(f"PRAGMA user_version={number}")
        if os.name != "nt":
            self.path.chmod(0o600)

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()


class Account:
    """Derive the owner from a live session inside every transaction."""

    def __init__(self, database, token):
        self.database = database
        self.digest = sha256(token.encode()).digest()

    @contextmanager
    def scope(self):
        with self.database.transaction() as db:
            now = int(time.time())
            row = db.execute(
                "SELECT user_id FROM sessions WHERE digest=? AND expires>? AND idle_until>?",
                (self.digest, now, now),
            ).fetchone()
            if row is None:
                raise AccessDenied()
            db.execute("UPDATE sessions SET idle_until=? WHERE digest=?", (now + 1800, self.digest))
            yield db, row[0]

    def preferences(self):
        with self.scope() as (db, uid):
            return dict(
                db.execute(
                    "SELECT email,automatic,semantic FROM users WHERE id=?", (uid,)
                ).fetchone()
            )

    def consent(self, automatic, semantic=False):
        if type(automatic) is not bool or type(semantic) is not bool:
            raise ValueError("Choose a processing preference.")
        with self.scope() as (db, uid):
            db.execute(
                "UPDATE users SET automatic=?,semantic=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (automatic, automatic and semantic, uid),
            )
