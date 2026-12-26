"""Full Streamlit lifecycle against an isolated SQLite file, fake Gemini and encoder."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from modules.m09_dashboard.test_dashboard import encoder_stub, sample_pdf
from modules.m09c_dynamic_eligibility.test_dynamic_eligibility import QUOTE, fake

from .company_service import Companies
from .database import Account, Database
from .report_history import History


class Workflow(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(
            patch.dict(
                os.environ,
                TENDERAI_DB=str(Path(folder) / "isolated.db"),
                TENDERAI_ENCODER="workflow-test",
                GEMINI_API_KEY="unit-test-only",
            )
        )
        self.enterContext(
            patch("modules.m03_embeddings.embeddings.load_model", return_value=encoder_stub())
        )
        self.call = self.enterContext(
            patch("modules.m09c_dynamic_eligibility.eligibility_service.Gemini")
        ).return_value
        self.call.side_effect = fake
        self.enterContext(patch("google.genai.Client", side_effect=AssertionError("No network")))
        self.app = AppTest.from_file(
            str(Path(__file__).resolve().parents[1] / "m09_dashboard/dashboard.py"),
            default_timeout=30,
        ).run()
        self.check()

    def check(self):
        self.assertFalse(self.app.exception)
        self.assertFalse(self.app.error, [e.value for e in self.app.error])

    def press(self, label):
        next(b for b in self.app.button if b.label == label).click().run()
        self.check()

    def route(self, name):
        self.app.sidebar.radio(key="route").set_value(name).run()
        self.check()

    def widget(self, kind, label, value):
        next(w for w in getattr(self.app, kind) if w.label == label).set_value(value)

    def test_complete_workflow_without_paid_requests(self):
        app = self.app
        self.press("Sign in or register")
        for mode in ("Register", "Login"):
            app.segmented_control[0].set_value(mode).run()
            self.widget("text_input", "Email", "test@example.org")
            self.widget("text_input", "Password", "temporary-demo-only")
            self.press(mode)
        account = Account(Database(), app.session_state["auth"])
        self.route("Settings")
        app.checkbox[0].check()
        self.press("Save preferences")
        self.press("Upload tender")
        app.file_uploader[0].upload("demo.pdf", sample_pdf(QUOTE), "application/pdf").run()
        self.check()
        self.assertIn("doc", app.session_state)
        self.call.assert_not_called()
        self.press("Create Company Profile")
        self.widget("text_input", "Company name", "Demo")
        self.press("Save company profile")
        self.assertIn("report_id", app.session_state)
        history = History(account)
        first = history.get(app.session_state["report_id"])
        self.assertEqual(first["company"], "Demo")
        self.assertEqual(first["rows"][0]["status"], "REVIEW")
        self.assertEqual(len(app.get("download_button")), 3)
        self.route("Company Profile")
        app.segmented_control[0].set_value("Edit").run()
        self.widget("text_input", "Company name", "Updated")
        self.press("Save company profile")
        self.assertEqual(history.get(app.session_state["report_id"])["company"], "Updated")
        self.route("Company Profile")
        app.segmented_control[0].set_value("Create").run()
        self.widget("text_input", "Company name", "Second")
        self.press("Save company profile")
        self.assertEqual(history.get(app.session_state["report_id"])["company"], "Second")
        app.sidebar.selectbox[0].select(Companies(account).list()[-1]["id"]).run()
        self.check()
        self.assertEqual(history.get(app.session_state["report_id"])["company"], "Updated")
        self.route("Report History")
        self.assertEqual(len(app.get("download_button")), 3)
        self.assertEqual(history.get(first["id"]), first)
        self.call.assert_called_once()
        self.press("Change PDF")
        self.assertNotIn("doc", app.session_state)
        self.assertNotIn("report_id", app.session_state)
        self.route("Report History")
        self.press("Reopen PDF with active company")
        self.assertEqual(history.get(app.session_state["report_id"])["company"], "Updated")
        self.call.assert_called_once()
        self.press("Change PDF")
        app.file_uploader[0].upload(
            "second.pdf", sample_pdf("Test. " + QUOTE), "application/pdf"
        ).run()
        self.check()
        self.assertNotEqual(
            history.get(app.session_state["report_id"])["tender_id"], first["tender_id"]
        )
        self.assertEqual(self.call.call_count, 2)
        self.press("Logout")
        for key in (
            "auth",
            "report_id",
            "doc",
            "search_result",
            "company",
            "analysis_state",
            "other_tender_review",
        ):
            self.assertNotIn(key, app.session_state)
