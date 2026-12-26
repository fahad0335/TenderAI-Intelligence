"""Offline presentation checks for report scores and company dashboard content."""

import unittest
from unittest.mock import patch

from modules.m09c_dynamic_eligibility.report_ui import compliance_ring, report_time

from .design import overview


class ScreenDesign(unittest.TestCase):
    @patch("streamlit.html")
    def test_partial_lot_score_is_readable_text(self, render):
        compliance_ring(dict(mandatory=6, passed=1, failed=0, pending=5, compliance=16.7))
        html = render.call_args.args[0]
        self.assertIn(">16.7%<", html)
        self.assertIn(">Compliance<", html)
        self.assertIn("--passed:16.66667%", html)
        self.assertIn("--decided:16.66667%", html)

    @patch("streamlit.html")
    def test_full_and_empty_lots(self, render):
        compliance_ring(dict(mandatory=0, passed=0, failed=0, pending=0, compliance=None))
        render.assert_not_called()
        compliance_ring(dict(mandatory=2, passed=2, failed=0, pending=0, compliance=100.0))
        self.assertIn(">100%<", render.call_args.args[0])
        compliance_ring(dict(mandatory=2, passed=0, failed=1, pending=1, compliance=0.0))
        self.assertIn(">0%<", render.call_args.args[0])
        self.assertIn("--decided:50.00000%", render.call_args.args[0])

    @patch("streamlit.html")
    def test_company_name_is_escaped_and_stats_use_separate_counts(self, render):
        overview("<Example> & Co", 58, 1, 3)
        html = render.call_args.args[0]
        self.assertIn("&lt;Example&gt; &amp; Co", html)
        self.assertIn("<b>1</b><span>Tender analyzed", html)
        self.assertIn("<b>3</b><span>Saved reports", html)
        self.assertEqual(html.count("58%"), 1)

    def test_utc_display_preserves_snapshot_ordering_context(self):
        self.assertEqual(report_time("2026-12-26 07:44:13"), "26 Dec 2026 · 07:44 UTC")
