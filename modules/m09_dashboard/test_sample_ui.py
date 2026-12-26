"""New UI paths run against synthetic data, a fake model and an isolated database."""

import unittest

from streamlit.testing.v1 import AppTest

from modules.m09d_company_management import test_workflow


class SampleUI(unittest.TestCase):
    def test_guest_sample_page_controls_and_reset(self):
        flow = test_workflow.Workflow()
        self.addCleanup(flow.doCleanups)
        flow.setUp()
        app = flow.app
        flow.press("Open sample tender")
        pages = app.session_state["doc"].pages
        self.assertEqual(list(pages), [1, 2, 3])
        self.assertIn("18 March 2027", pages[1])
        self.assertIn("PKR 250,000", pages[2])
        self.assertIn("Payment schedule", pages[3])
        self.assertTrue(app.button(key="search_turn_-1").disabled)
        flow.press("Next")
        self.assertEqual(app.selectbox(key="page_search").value, 2)
        flow.press("Next")
        self.assertTrue(app.button(key="search_turn_1").disabled)
        flow.press("Previous")
        self.assertEqual(app.selectbox(key="page_search").value, 2)
        app.selectbox(key="method").set_value("Keyword · BM25")
        app.button(key="suggest1").click().run()
        flow.check()
        self.assertEqual(app.session_state["focus_search"]["page"], 2)
        self.assertNotIn("report_id", app.session_state)
        flow.press("Clear search")
        self.assertEqual(app.text_input(key="search_input").value, "")
        self.assertNotIn("search_result", app.session_state)
        self.assertIsNotNone(app.button(key="suggest2"))
        flow.press("Change PDF")
        for key in ("sample_open", "search_result", "focus_search", "doc"):
            self.assertNotIn(key, app.session_state)
        flow.call.assert_not_called()

    def test_status_and_text_filters_compose_and_clear(self):
        def show():
            from modules.m09c_dynamic_eligibility.report_ui import comparison
            from modules.m09c_dynamic_eligibility.test_dynamic_eligibility import term, verified

            rows = [
                dict(
                    rule=verified(term(title=title)).model_dump(),
                    status=status,
                    actual=None,
                    reason="Check evidence",
                )
                for title, status in (("Tax record", "PASS"), ("Bid security", "REVIEW"))
            ]
            comparison(rows, "1", "All lots")

        app = AppTest.from_function(show).run()
        app.text_input[0].set_value("   SECURITY   ").run()
        self.assertEqual(app.dataframe[0].value["Requirement"].tolist(), ["Bid security"])
        app.pills[0].set_value("PASS").run()
        self.assertFalse(app.exception)
        self.assertFalse(app.dataframe)
        self.assertTrue(app.info)
        app.text_input[0].set_value("").run()
        self.assertEqual(app.dataframe[0].value["Requirement"].tolist(), ["Tax record"])
        app.pills[0].set_value("All").run()
        self.assertEqual(len(app.dataframe[0].value), 2)

    def test_zero_denominator_has_no_percentage(self):
        def show():
            from modules.m09c_dynamic_eligibility.comparison_engine import UNKNOWN
            from modules.m09c_dynamic_eligibility.report_ui import assessment_overview

            assessment_overview(
                dict(
                    mandatory=0, passed=0, failed=0, pending=0, compliance=None, assessment=UNKNOWN
                ),
                dict(covered=1, pages=1, chunks_read=1, chunks=1),
            )

        app = AppTest.from_function(show).run()
        self.assertFalse(app.exception)
        self.assertTrue(any("no compliance score" in c.value for c in app.caption))
        self.assertFalse(app.get("echarts_chart"))
