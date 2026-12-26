"""Offline checks for viewer navigation and document coverage notices."""

import unittest
from unittest.mock import patch

import streamlit as st

from modules.m09c_dynamic_eligibility.report_ui import coverage_notice, page_ranges
from modules.m09d_company_management import test_workflow


class ControlUI(unittest.TestCase):
    def test_viewer_menu_and_login_registration(self):
        flow = test_workflow.Workflow()
        self.addCleanup(flow.doCleanups)
        flow.setUp()
        app = flow.app
        routes = app.sidebar.radio(key="route")
        self.assertEqual(
            any("AI pipeline" in s for s in routes.options),
            st.get_option("client.toolbarMode") == "developer",
        )
        self.assertFalse(routes.captions)
        self.assertFalse(any("How TenderAI works" == b.label for b in app.button))
        flow.press("Login / Register")
        for mode in ("Register", "Login"):
            app.segmented_control(key="account_mode").set_value(mode).run()
            flow.check()
            self.assertEqual([b.label for b in app.form_submit_button], [mode])
        flow.call.assert_not_called()

    def test_original_page_ranges(self):
        self.assertEqual(page_ranges([5, 3, 2, 7, 7, 8]), "2–3, 5, 7–8")
        self.assertEqual(page_ranges([]), "")

    @patch("streamlit.html")
    def test_incomplete_coverage_preserves_warnings_in_one_notice(self, render):
        missing = list(range(5, 17))
        warnings = ["Gemini did not confirm every chunk in a batch.", "Check <page> & text"]
        coverage_notice(dict(complete=False, unreadable_or_skipped=missing, warnings=warnings))
        render.assert_called_once()
        body = render.call_args.args[0]
        self.assertIn("positive eligibility decision is blocked", body)
        self.assertIn("5–16", body)
        self.assertIn(warnings[0], body)
        self.assertIn("Check &lt;page&gt; &amp; text", body)
        self.assertEqual(missing, list(range(5, 17)))

    @patch("streamlit.html")
    def test_no_notice_for_clean_report(self, render):
        coverage_notice(dict(complete=True, unreadable_or_skipped=[], warnings=[]))
        render.assert_not_called()
