"""Owner-scoped profiles, optimistic updates and private PDF attachments."""

import json
import sqlite3
from dataclasses import dataclass
from hashlib import sha256
from pathlib import PureWindowsPath

import pymupdf

from .company_schema import Profile
from .database import CHILDREN, AccessDenied


@dataclass(frozen=True)
class Saved:
    id: int
    version: int
    profile: Profile


def pdf_name(name):
    name = PureWindowsPath(name).name
    if not name.lower().endswith(".pdf") or len(name) > 200 or any(ord(c) < 32 for c in name):
        raise ValueError("Use a short PDF file name.")
    return name


class Companies:
    def __init__(self, account):
        self.account = account

    def list(self):
        with self.account.scope() as (db, uid):
            return [
                dict(row)
                for row in db.execute(
                    "SELECT id,name,version,active FROM companies WHERE user_id=? ORDER BY name",
                    (uid,),
                )
            ]

    def select(self, company_id):
        with self.account.scope() as (db, uid):
            db.execute("UPDATE companies SET active=0 WHERE user_id=? AND active=1", (uid,))
            if not db.execute(
                "UPDATE companies SET active=1 WHERE user_id=? AND id=?", (uid, company_id)
            ).rowcount:
                raise AccessDenied()

    def get(self, company_id=None):
        with self.account.scope() as (db, uid):
            row = db.execute(
                """SELECT * FROM companies WHERE user_id=? AND
                ((? IS NULL AND active=1) OR id=?)""",
                (uid, company_id, company_id),
            ).fetchone()
            if not row:
                if company_id is None:
                    return None
                raise AccessDenied()
            obj = json.loads(row["profile"])
            for field, table in CHILDREN.items():
                obj[field] = [
                    json.loads(r[0])
                    for r in db.execute(
                        f"SELECT record FROM {table} WHERE user_id=? AND company_id=? ORDER BY position",
                        (uid, row["id"]),
                    )
                ]
            return Saved(row["id"], row["version"], Profile.model_validate(obj))

    def save(self, profile, previous=None):
        profile = Profile.model_validate(profile.model_dump())
        raw = profile.model_dump_json(exclude=set(CHILDREN))
        try:
            with self.account.scope() as (db, uid):
                db.execute("UPDATE companies SET active=0 WHERE user_id=? AND active=1", (uid,))
                if previous is None:
                    cid = db.execute(
                        """INSERT INTO companies(user_id,name,profile,version,active)
                        VALUES(?,?,?,1,1)""",
                        (uid, profile.name, raw),
                    ).lastrowid
                else:
                    cid = previous.id
                    if not db.execute(
                        """UPDATE companies SET name=?,profile=?,version=version+1,
                        updated_at=CURRENT_TIMESTAMP,active=1 WHERE user_id=? AND id=? AND version=?""",
                        (profile.name, raw, uid, cid, previous.version),
                    ).rowcount:
                        raise ValueError("Profile unavailable or changed. Reload before editing.")
                for field, table in CHILDREN.items():
                    db.execute(f"DELETE FROM {table} WHERE user_id=? AND company_id=?", (uid, cid))
                    db.executemany(
                        f"INSERT INTO {table}(user_id,company_id,position,record) VALUES(?,?,?,?)",
                        [
                            (uid, cid, n, r.model_dump_json())
                            for n, r in enumerate(getattr(profile, field))
                        ],
                    )
                return cid
        except sqlite3.IntegrityError:
            raise ValueError("Choose a unique company name.") from None

    def attach(self, cid, name, data):
        name = pdf_name(name)
        if not data.startswith(b"%PDF-") or len(data) > 10 * 1024**2:
            raise ValueError("Choose a readable PDF up to 10 MB.")
        try:
            with pymupdf.open(stream=data, filetype="pdf") as pdf:
                if pdf.needs_pass or not 1 <= len(pdf) <= 250 or pdf.embfile_count():
                    raise ValueError
        except Exception:
            raise ValueError("Locked, embedded or unreadable PDF.") from None
        with self.account.scope() as (db, uid):
            if not db.execute(
                "SELECT 1 FROM companies WHERE user_id=? AND id=?", (uid, cid)
            ).fetchone():
                raise AccessDenied()
            db.execute(
                """INSERT INTO company_documents(user_id,company_id,name,fingerprint,content)
                VALUES(?,?,?,?,?) ON CONFLICT(user_id,company_id,fingerprint) DO NOTHING""",
                (uid, cid, name, sha256(data).hexdigest(), data),
            )

    def documents(self, cid):
        with self.account.scope() as (db, uid):
            return [
                dict(r)
                for r in db.execute(
                    "SELECT id,name FROM company_documents WHERE user_id=? AND company_id=?",
                    (uid, cid),
                )
            ]

    def document(self, doc_id):
        with self.account.scope() as (db, uid):
            row = db.execute(
                "SELECT content FROM company_documents WHERE user_id=? AND id=?", (uid, doc_id)
            ).fetchone()
            if not row:
                raise AccessDenied()
            return row[0]
