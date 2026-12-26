"""Private tender cache, short processing leases and immutable assessment snapshots."""

import json
import secrets
import time
from contextlib import contextmanager

from .company_service import pdf_name
from .database import AccessDenied


class Busy(ValueError):
    pass


class History:
    def __init__(self, account):
        self.account = account

    @contextmanager
    def lease(self, digest, seconds=600):
        token = secrets.token_hex(16)
        with self.account.scope() as (db, uid):
            now = int(time.time())
            ok = db.execute(
                """INSERT INTO jobs VALUES(?,?,?,?)
                ON CONFLICT(user_id,fingerprint) DO UPDATE SET token=excluded.token,expires=excluded.expires
                WHERE jobs.expires<=?""",
                (uid, digest, token, now + seconds, now),
            ).rowcount
            if not ok:
                raise Busy("This tender is already being processed. Refresh after it finishes.")

        def renew():
            with self.account.scope() as (db, owner):
                if not db.execute(
                    "UPDATE jobs SET expires=? WHERE user_id=? AND fingerprint=? AND token=?",
                    (int(time.time()) + seconds, owner, digest, token),
                ).rowcount:
                    raise Busy("Another session resumed this analysis. Refresh for its result.")

        try:
            yield renew
        finally:
            with self.account.scope() as (db, uid):
                db.execute(
                    "DELETE FROM jobs WHERE user_id=? AND fingerprint=? AND token=?",
                    (uid, digest, token),
                )

    def tender(self, digest, filename, data):
        with self.account.scope() as (db, uid):
            db.execute(
                """INSERT INTO tender_documents(user_id,fingerprint,filename,content)
                VALUES(?,?,?,?) ON CONFLICT(user_id,fingerprint) DO NOTHING""",
                (uid, digest, pdf_name(filename), data),
            )
            return db.execute(
                "SELECT id FROM tender_documents WHERE user_id=? AND fingerprint=?", (uid, digest)
            ).fetchone()[0]

    def original(self, tender_id):
        with self.account.scope() as (db, uid):
            row = db.execute(
                "SELECT filename,content FROM tender_documents WHERE user_id=? AND id=?",
                (uid, tender_id),
            ).fetchone()
            if not row:
                raise AccessDenied()
            return tuple(row)

    def cached(self, tid, config, key):
        with self.account.scope() as (db, uid):
            row = db.execute(
                """SELECT payload FROM extracted_requirements
                WHERE user_id=? AND tender_id=? AND config=? AND batch=?""",
                (uid, tid, config, key),
            ).fetchone()
            return row[0] if row else None

    def cache(self, tid, config, key, payload):
        with self.account.scope() as (db, uid):
            if not db.execute(
                """INSERT INTO extracted_requirements(user_id,tender_id,config,batch,payload)
                SELECT ?,id,?,?,? FROM tender_documents WHERE user_id=? AND id=?
                ON CONFLICT(user_id,tender_id,config,batch) DO UPDATE SET
                payload=excluded.payload, updated_at=CURRENT_TIMESTAMP""",
                (uid, config, key, payload, uid, tid),
            ).rowcount:
                raise AccessDenied()

    def lookup(self, cid, tid, identity):
        with self.account.scope() as (db, uid):
            row = db.execute(
                """SELECT id FROM eligibility_reports WHERE user_id=? AND company_id=?
                AND tender_id=? AND identity=?""",
                (uid, cid, tid, identity),
            ).fetchone()
            return row[0] if row else None

    def save(self, saved, tid, identity, report):
        snapshot = {k: v for k, v in report.items() if k != "rows"}
        with self.account.scope() as (db, uid):
            if not db.execute(
                """SELECT 1 FROM companies WHERE user_id=? AND id=? AND version=? AND active=1""",
                (uid, saved.id, saved.version),
            ).fetchone():
                raise Busy("The active profile changed during analysis. Reload to recalculate.")
            if not db.execute(
                "SELECT 1 FROM tender_documents WHERE user_id=? AND id=?", (uid, tid)
            ).fetchone():
                raise AccessDenied()
            rid = db.execute(
                """INSERT INTO eligibility_reports
                (user_id,company_id,tender_id,version,identity,title,company,snapshot)
                VALUES(?,?,?,?,?,?,?,?)""",
                (
                    uid,
                    saved.id,
                    tid,
                    saved.version,
                    identity,
                    report["title"],
                    saved.profile.name,
                    json.dumps(snapshot, ensure_ascii=False),
                ),
            ).lastrowid
            db.executemany(
                "INSERT INTO eligibility_results(user_id,report_id,position,result) VALUES(?,?,?,?)",
                [
                    (uid, rid, n, json.dumps(r, ensure_ascii=False))
                    for n, r in enumerate(report["rows"])
                ],
            )
            return rid

    def list(self, cid=None):
        with self.account.scope() as (db, uid):
            return [
                dict(r)
                for r in db.execute(
                    """SELECT id,company_id,tender_id,title,company,created_at,version
                FROM eligibility_reports WHERE user_id=? AND (? IS NULL OR company_id=?) ORDER BY id DESC""",
                    (uid, cid, cid),
                )
            ]

    def get(self, rid, cid=None):
        with self.account.scope() as (db, uid):
            record = db.execute(
                """SELECT id,company_id,tender_id,created_at,version,snapshot
                FROM eligibility_reports WHERE user_id=? AND id=? AND (? IS NULL OR company_id=?)""",
                (uid, rid, cid, cid),
            ).fetchone()
            if not record:
                raise AccessDenied()
            data = dict(record)
            data.update(json.loads(data.pop("snapshot")))
            data["rows"] = [
                json.loads(row[0])
                for row in db.execute(
                    "SELECT result FROM eligibility_results WHERE user_id=? AND report_id=? ORDER BY position",
                    (uid, rid),
                )
            ]
            return data
