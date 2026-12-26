"""Offline checks for the additional workflow. No Gemini calls or uploaded files."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from .enable import NEW, OLD, enable
from .panel import new_review
from .rules import DOCUMENT, PENDING, amounts, assess, report, suggestions

PAGES = {
    1: "Supply tender. The bidder must provide an NTN certificate.",
    2: "The bidder must show annual turnover of PKR 25 million in the last year.",
    3: "Please bring a sample of the proposed paint on Monday.",
}


def turnover(value="25000000"):
    return dict(
        page=2,
        quote=PAGES[2],
        title="Turnover",
        method="At least",
        confirmed=True,
        actual=value,
        target=next(iter(amounts(PAGES[2]))),
        unit="PKR last year",
    )


class OtherTender(unittest.TestCase):
    def test_page_and_quote_are_local(self):
        items, count = suggestions(PAGES)
        self.assertEqual(count, 2)
        self.assertEqual([r["page"] for r in items], [1, 2])
        for row in items:
            self.assertIn(row["quote"], PAGES[row["page"]])
            self.assertEqual(assess(PAGES, row)["status"], "REVIEW")

    def test_threshold_from_new_tender(self):
        for value, expected in [
            ("25,000,000", "PASS"),
            ("24999999", "FAIL"),
            ("", "REVIEW"),
            ("0", "FAIL"),
        ]:
            self.assertEqual(assess(PAGES, turnover(value))["status"], expected)

    def test_unconfirmed_rule_blocked(self):
        with self.assertRaises(ValueError):
            assess(PAGES, dict(turnover(), confirmed=False))

    def test_wrong_page_rejected(self):
        with self.assertRaises(ValueError):
            assess(PAGES, dict(turnover(), page=1))

    def test_unsupported_amount_rejected(self):
        with self.assertRaises(ValueError):
            assess(PAGES, dict(turnover(), target="100 million"))
        for v in ["-1", "NaN", "1e9", "2,5", "3%"]:
            with self.assertRaises(ValueError):
                assess(PAGES, turnover(v))

    def test_different_comparators(self):
        for op, status in [
            ("More than", "FAIL"),
            ("At most", "PASS"),
            ("Less than", "FAIL"),
            ("Exactly", "PASS"),
        ]:
            self.assertEqual(assess(PAGES, dict(turnover(), method=op))["status"], status)

    def test_amount_units_and_precision(self):
        self.assertEqual(
            list(amounts("PKR 1.5 crore, 2 lakh, 0.5 million and 3%").values()),
            [15000000, 200000, 500000, 3],
        )

    def test_local_currency_formats(self):
        self.assertEqual(
            list(amounts("Rs.25 million, PKR500,000/- or Rs100000").values()),
            [25000000, 500000, 100000],
        )

    def test_manual_quote(self):
        row = dict(page=3, quote=PAGES[3], title="Sample", method=DOCUMENT, confirmed=True)
        for fact, expected in [("Unknown", "REVIEW"), ("Yes", "PASS"), ("No", "FAIL")]:
            self.assertEqual(assess(PAGES, dict(row, fact=fact))["status"], expected)
        with self.assertRaises(ValueError):
            assess(PAGES, dict(row, quote="Made up condition on Monday."))

    def test_blank_or_no_candidates(self):
        items, n = suggestions({1: "", 2: PAGES[3]})
        self.assertEqual((items, n), ([], 0))
        result = report("A.pdf", "Co", "", PAGES, [], 0, 0)
        self.assertNotIn("outcome", result)
        self.assertEqual(sum(result["counts"].values()), 0)

    def test_export_rechecks_evidence(self):
        data = report(
            "A.pdf",
            "Demo",
            "Lot A",
            PAGES,
            [turnover(), dict(page=1, title="Tax", quote=PAGES[1], method=PENDING)],
            3,
            4,
        )
        self.assertEqual(data["counts"], {"PASS": 1, "FAIL": 0, "REVIEW": 1})
        self.assertEqual(data["unreviewed_suggestions"], 3)
        self.assertNotIn("outcome", data)
        with self.assertRaises(ValueError):
            report("B.pdf", "Demo", "Lot A", {1: "New document"}, data["checks"], 3, 4)

    def test_document_isolation(self):
        first = new_review(SimpleNamespace(pages=PAGES), 1)
        first["rows"][0] = turnover()
        second = new_review(SimpleNamespace(pages={1: "Another PDF"}), 2)
        self.assertFalse(second["rows"])
        self.assertFalse(second["items"])


class Installation(unittest.TestCase):
    def test_install_and_undo_windows(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "screening.py"
            before = (
                ("def screening(doc):\n" + OLD + "    return 'PSEB'\n")
                .replace("\n", "\r\n")
                .encode()
            )
            path.write_bytes(before)
            enable(path)
            self.assertIn(NEW, path.read_text())
            self.assertIn("return 'PSEB'", path.read_text())
            self.assertIn("Already", enable(path))
            enable(path, undo=True)
            self.assertEqual(path.read_bytes(), before)

    def test_custom_code_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "screening.py"
            path.write_text("custom = 1")
            with self.assertRaises(ValueError):
                enable(path)
            self.assertEqual(path.read_text(), "custom = 1")

    def test_dashboard_connected(self):
        from .enable import TARGET

        self.assertIn(NEW, TARGET.read_text(encoding="utf-8-sig"), "Run the enable command first.")


if __name__ == "__main__":
    unittest.main()
