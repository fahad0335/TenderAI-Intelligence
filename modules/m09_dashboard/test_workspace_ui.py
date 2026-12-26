"""Offline checks for the dashboard, guide and profile with synthetic data."""

import unittest

from streamlit.testing.v1 import AppTest

from modules.m09c_dynamic_eligibility.test_dynamic_eligibility import QUOTE
from modules.m09d_company_management import test_workflow
from modules.m09d_company_management.company_service import Companies
from modules.m09d_company_management.database import Account, Database

from .pipeline_ui import CHECK, QA, SEARCH
from .test_dashboard import sample_pdf


class WorkspaceUI(unittest.TestCase):
    def setUp(self):
        # Reuse the existing isolated DB, fake encoder and blocked Gemini transport.
        self.workflow = test_workflow.Workflow()
        self.addCleanup(self.workflow.doCleanups)
        self.workflow.setUp()
        self.app = self.workflow.app
        self.press = self.workflow.press
        self.route = self.workflow.route
        self.widget = self.workflow.widget

    def login(self):
        self.press("Login / Register")
        for mode in ("Register", "Login"):
            self.app.segmented_control[0].set_value(mode).run()
            self.widget("text_input", "Email", "example@example.org")
            self.widget("text_input", "Password", "temporary-demo-only")
            self.press(mode)
        return Account(Database(), self.app.session_state["auth"])

    def test_guide_without_file_and_guest_routing(self):
        self.route("AI pipeline")
        self.assertFalse(self.app.metric)
        for tool, output in (
            (SEARCH, "Source pages"),
            (QA, "Citation checks"),
            (CHECK, "Report by lot"),
        ):
            self.app.segmented_control(key="pipeline_tool").set_value(tool).run()
            self.workflow.check()
            self.assertTrue(any(e.label == "Roman Urdu mein samjhein" for e in self.app.expander))
            # Streamlit serializes Mermaid charts as fenced Markdown.
            diagrams = [e.value for e in self.app.markdown if "flowchart LR" in e.value]
            self.assertEqual(len(diagrams), 1)
            self.assertIn(output, diagrams[0])
        self.app.segmented_control(key="pipeline_tool").set_value(SEARCH).run()
        self.press("Upload tender")
        self.app.file_uploader[0].upload("demo.pdf", sample_pdf(QUOTE), "application/pdf").run()
        self.press("Open workspace")
        self.route("AI pipeline")
        self.assertEqual([m.value for m in self.app.metric], ["1 / 1", "1", "1", "2"])
        self.app.segmented_control(key="pipeline_tool").set_value(QA).run()
        self.press("Open Gemini Q&A")
        self.assertTrue(any(t.label == "Question in English" for t in self.app.text_area))
        self.workflow.call.assert_not_called()

    def test_profile_validation_and_editing_preserve_other_sections(self):
        account = self.login()
        self.assertFalse(self.app.metric)
        self.press("Create Company Profile")
        self.widget("text_input", "Company name", "Sample Ltd")
        self.widget("text_input", "Establishment date", "2020")
        self.widget("text_input", "Employees", "15")
        self.app.form_submit_button[0].click().run()
        self.assertFalse(self.app.exception)
        self.assertTrue(any("2020-04-15" in e.value for e in self.app.error))
        self.assertIsNone(Companies(account).get())
        self.widget("text_input", "Establishment date", "2020-03-01")
        self.press("Save company profile")
        self.press("View profile")
        self.app.segmented_control[0].set_value("Edit").run()
        self.widget("text_input", "Company name", "Updated Ltd")
        self.press("Save company profile")
        profile = Companies(account).get().profile
        self.assertEqual(profile.name, "Updated Ltd")
        self.assertEqual(profile.employees, 15)
        self.assertEqual(profile.established.isoformat(), "2020-03-01")
        self.workflow.call.assert_not_called()

    def test_saved_assessment_reopens_without_another_model_request(self):
        self.login()
        self.press("Create Company Profile")
        self.widget("text_input", "Company name", "Sample Ltd")
        self.press("Save company profile")
        self.press("Review privacy settings")
        self.app.checkbox[0].check()
        self.press("Save preferences")
        self.press("Upload tender")
        self.app.file_uploader[0].upload("demo.pdf", sample_pdf(QUOTE), "application/pdf").run()
        self.workflow.check()
        rid = self.app.session_state["report_id"]
        self.route("AI pipeline")
        self.app.segmented_control(key="pipeline_tool").set_value(CHECK).run()
        self.press("Open Eligibility Analysis")
        self.assertEqual(len(self.app.get("download_button")), 3)
        self.press("Change PDF")
        self.route("Dashboard")
        self.press("View latest report")
        self.assertEqual(self.app.selectbox(key="history_selection").value, rid)
        self.assertEqual(len(self.app.get("download_button")), 3)
        self.workflow.call.assert_called_once()

    def test_status_filter_does_not_change_the_source_report(self):
        def show():
            from modules.m09c_dynamic_eligibility.report_ui import comparison
            from modules.m09c_dynamic_eligibility.test_dynamic_eligibility import term, verified

            rows = [
                dict(
                    rule=verified(term(title=title)).model_dump(),
                    status=status,
                    actual=None,
                    reason="Sample",
                )
                for title, status in (("First", "PASS"), ("Second", "REVIEW"), ("Third", "FAIL"))
            ]
            comparison(rows, "1", "All lots")
            assert len(rows) == 3

        app = AppTest.from_function(show).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.dataframe[0].value), 3)
        app.pills[0].set_value("REVIEW").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.dataframe[0].value["Requirement"].tolist(), ["Second"])
        app.pills[0].set_value("All").run()
        self.assertEqual(len(app.dataframe[0].value), 3)
