"""Run without credentials. Every database is created in a private temporary folder."""

import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from modules.m09_dashboard.test_dashboard import sample_pdf

from .authentication import login, logout, register
from .company_schema import Profile, import_profile
from .company_service import Companies
from .database import AccessDenied, Account, Database
from .report_history import Busy, History

PASS_PHRASE = "temporary-example-phrase"


class CompanyTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "test.db"
        self.db = Database(self.path)
        self.user = self.account("First")
        self.service = Companies(self.user)

    def account(self, name):
        address = name + "@example.org"
        register(self.db, address, PASS_PHRASE)
        return Account(self.db, login(self.db, address, PASS_PHRASE))

    def test_registration_login_hash_and_duplicate(self):
        with self.db.transaction() as db:
            saved = db.execute("SELECT password_hash FROM users").fetchone()[0]
            self.assertNotIn(PASS_PHRASE, saved)
            self.assertTrue(saved.startswith("$argon2id$"))
        self.assertEqual(self.user.preferences()["email"], "first@example.org")
        with self.assertRaises(ValueError):
            register(self.db, "FIRST@example.org", PASS_PHRASE)
        for email, pw in [("bad address", PASS_PHRASE), ("b@example.org", "short")]:
            with self.assertRaises(ValueError):
                register(self.db, email, pw)

    def test_invalid_password_and_throttle(self):
        for _ in range(5):
            with self.assertRaises(ValueError):
                login(self.db, "first@example.org", "incorrect")
        with self.assertRaises(ValueError):
            login(self.db, "first@example.org", PASS_PHRASE)

    def test_logout_and_revocation(self):
        token = login(self.db, "first@example.org", PASS_PHRASE)
        user = Account(self.db, token)
        state = dict(auth=token, doc=b"private", qa_history=["private"], report_id=12)
        logout(self.db, state)
        self.assertEqual(state, {})
        with self.assertRaises(AccessDenied):
            Companies(user).list()
        with self.assertRaises(AccessDenied):
            Account(self.db, "invalid").preferences()

    def test_session_expiry(self):
        with patch(
            "modules.m09d_company_management.database.time.time", return_value=9_000_000_000
        ):
            with self.assertRaises(AccessDenied):
                self.service.get()

    def test_nullable_finances_and_persistence(self):
        p = Profile(
            name="Demo",
            ntn=False,
            engineers=0,
            projects=[dict(name="x", completed="2023-01-02")],
            finances=[dict(year=2025, turnover="135.15")],
            certifications=[dict(name="ISO")],
            attributes=[dict(name="Skill", value="yes")],
        )
        cid = self.service.save(p)
        db = Database(self.path)
        after = Companies(Account(db, login(db, "first@example.org", PASS_PHRASE))).get(cid)
        self.assertEqual(after.profile, p)
        self.assertIsNone(after.profile.gst)
        self.assertTrue(after.profile.completeness < 100)
        self.assertEqual(import_profile(p.model_dump_json().encode()), p)
        with db.transaction() as conn:
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], 1)

    def test_selection_and_stale_updates(self):
        a = self.service.save(Profile(name="One"))
        b = self.service.save(Profile(name="Two"))
        self.assertEqual(self.service.get().id, b)
        self.service.select(a)
        old = self.service.get()
        self.assertEqual(old.id, a)
        self.service.save(Profile(name="Updated"), old)
        self.assertEqual(self.service.get().version, 2)
        with self.assertRaises(ValueError):
            self.service.save(Profile(name="Lost update"), old)
        with self.assertRaises(ValueError):
            self.service.save(Profile(name="two"))
        self.assertEqual(self.service.get().profile.name, "Updated")

    def test_ownership_and_relational_constraints(self):
        other = self.account("other")
        b = Companies(other)
        bid = b.save(Profile(name="Same"))
        a = self.service.save(Profile(name="Same"))
        self.service.attach(a, "../abc.pdf", sample_pdf("Private"))
        attachment = self.service.documents(a)[0]
        self.assertEqual(attachment["name"], "abc.pdf")
        history = History(self.user)
        tid = history.tender("digest", "file.pdf", sample_pdf("Private"))
        history.cache(tid, "model", "batch", "private")
        rid = history.save(self.service.get(), tid, "identity", dict(rows=[], title="Tender"))
        h = History(other)
        for action in (
            lambda: b.get(a),
            lambda: b.select(a),
            lambda: b.document(attachment["id"]),
            lambda: h.original(tid),
            lambda: h.get(rid),
            lambda: h.cache(tid, "model", "batch", "x"),
        ):
            with self.assertRaises(AccessDenied):
                action()
        self.assertIsNone(h.cached(tid, "model", "batch"))
        self.assertEqual(h.list(), [])
        self.assertEqual(b.get().id, bid)
        self.assertEqual(b.documents(a), [])
        self.assertEqual(history.get(rid)["title"], "Tender")
        with self.assertRaises(sqlite3.IntegrityError), other.scope() as (db, uid):
            db.execute(
                "INSERT INTO financial_records(user_id,company_id,position,record) VALUES(?,?,?,?)",
                (uid, a, 1, "{}"),
            )

    def test_documents_validation(self):
        cid = self.service.save(Profile(name="Owner"))
        for data in (b"broken", b"%PDF-123", sample_pdf("test", locked=True)):
            with self.assertRaises(ValueError):
                self.service.attach(cid, "invoice.pdf", data)
        content = sample_pdf("owned")
        self.service.attach(cid, "doc.pdf", content)
        self.assertEqual(self.service.document(self.service.documents(cid)[0]["id"]), content)

    def test_legacy_and_invalid_import(self):
        source = Path(__file__).resolve().parents[1] / "m07_eligibility_engine/company.example.json"
        p = import_profile(source.read_bytes())
        self.assertEqual(p.reviewed.lot, "software")
        self.assertEqual(p.finances, [])
        self.assertIsNone(p.ntn)
        self.assertEqual(import_profile(p.model_dump_json().encode()), p)
        for data in (
            b"[]",
            b"{",
            b'{"name":" "}',
            b'{"name":"x","unknown":true}',
            b"x" * 1_048_577,
        ):
            with self.assertRaises(ValueError):
                import_profile(data)

    def test_lease_is_per_account_and_releases(self):
        history = History(self.user)
        with history.lease("doc"):
            with self.assertRaises(Busy), history.lease("doc"):
                pass
            with History(self.account("other")).lease("doc"):
                pass
        with history.lease("doc"):
            pass
