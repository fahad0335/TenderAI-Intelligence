"""Synthetic fixtures for the decision logic. No API key or user documents needed."""
import json
import tempfile
import unittest
from pathlib import Path
from pydantic import ValidationError

from .company import Company
from .rules import ANCHORS, TENDER, load_pages
from .engine import evaluate


def fixture():
    # Small source markers only. The real RFP comparison is separate from these tests.
    pages = {1: TENDER}
    for page, anchors in ANCHORS.values():
        pages[page] = pages.get(page, "") + "  " + "  ".join(anchors)
    return pages


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path(__file__).with_name("company.example.json").read_text())
        self.pages = fixture()

    def result(self):
        return evaluate(Company.model_validate(self.data), self.pages)

    def status(self, key):
        return next(r["status"] for r in self.result()["checks"] if r["id"] == key)

    def test_boundary_passes(self):
        self.assertEqual(self.result()["counts"]["PASS"], 19)
        self.assertEqual(self.result()["outcome"], "PASS")

    def test_three_year_sum_is_not_used(self):
        self.data["years"][1]["turnover_pkr"] = 99_999_999
        self.assertEqual(self.status("turnover"), "FAIL")

    def test_missing_year_is_unknown(self):
        self.data["years"][1] = None
        self.assertEqual(self.result()["outcome"], "REVIEW")

    def test_confirmed_year_is_enough(self):
        self.data["years"][0] = None
        self.data["years"][2] = None
        self.assertEqual(self.status("turnover"), "PASS")

    def test_missing_proof(self):
        self.data["years"][1]["proof"] = False
        self.assertEqual(self.status("turnover"), "FAIL")

    def test_unchecked_proof(self):
        self.data["years"][1]["proof"] = None
        self.assertEqual(self.status("turnover"), "REVIEW")

    def test_unsupported_year_not_used_if_another_supported(self):
        self.data["years"][0] = {"turnover_pkr": 130000000, "proof": False}
        self.assertEqual(self.status("turnover"), "PASS")

    def test_known_failure_beats_unknown(self):
        self.data.update(ntn_proof=False, registration_proof=None)
        self.assertEqual(self.result()["outcome"], "FAIL")
        self.assertCountEqual(self.result()["action_items"], ["ntn_proof", "registration_proof"])

    def test_omitted_fact_requires_review(self):
        del self.data["tax_affidavit"]
        self.assertEqual(self.status("tax_affidavit"), "REVIEW")

    def test_distinct_experience_windows(self):
        self.data.update(projects_5y=4, projects_3y=2)
        self.assertEqual(self.status("projects_5y"), "PASS")
        self.assertEqual(self.status("projects_3y"), "FAIL")

    def test_invalid_profile_types_and_ranges(self):
        for changes in [{"projects_3y": 6}, {"projects_5y": -1}, {"unknown_field": 1},
                        {"ntn_proof": "yes"}, {"years": [None]}, {"security_pkr": True},
                        {"lot": "both"}, {"years": [None, None, {"turnover_pkr": -1}]}]:
            with self.subTest(case=changes), self.assertRaises(ValidationError):
                Company.model_validate({**self.data, **changes})

    def test_security_is_lot_specific(self):
        self.data.update(lot="hardware")
        self.assertEqual(self.status("hardware"), "FAIL")
        self.data.update(security_pkr=2000000)
        self.assertEqual(self.status("hardware"), "PASS")
        self.data.update(security_pkr=2200000)
        self.assertEqual(self.status("hardware"), "REVIEW")

    def test_all_cities_needed(self):
        self.data["office_lahore"] = False
        self.assertEqual(self.status("office"), "FAIL")

    def test_conditional_authorization(self):
        self.data.update(authorization_required=False, authorization_proof=None)
        self.assertEqual(self.status("authorization"), "N/A")
        self.data.update(authorization_required=None)
        self.assertEqual(self.status("authorization"), "REVIEW")

    def test_other_rfp_blocked(self):
        for title in ["Other tender", TENDER + "0", ""]:
            self.pages[1] = title
            with self.subTest(title=title), self.assertRaises(ValueError):
                self.result()

    def test_module_01_page_format_and_duplicate_numbers(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "tender_pages.json"
            records = [{"page": p, "text": s} for p, s in self.pages.items()]
            file.write_text(json.dumps(records), encoding="utf-8-sig")
            self.assertEqual(load_pages(file), self.pages)
            file.write_text(json.dumps(records + [records[0]]), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_pages(file)

    def test_citations_and_whitespace(self):
        self.pages[17] = self.pages[17].replace("minimum rs 100 million", "Minimum Rs. 100\nMillion")
        row = next(r for r in self.result()["checks"] if r["id"] == "turnover")
        self.assertEqual((row["page"], row["clause"], row["status"]), (17, "6.2(6)", "PASS"))
        self.assertTrue(row["source"].endswith("#page=17"))

    def test_missing_clause_does_not_pass(self):
        del self.pages[17]
        self.assertEqual(self.status("turnover"), "REVIEW")
        self.assertEqual(self.result()["outcome"], "REVIEW")

    def test_scoring_cannot_replace_mandatory_clause(self):
        self.pages[17] = self.pages[17].replace("100 million","200 million")
        self.pages[18] += " 10 Annual turnover +50 mil"
        self.assertEqual(self.status("turnover"), "REVIEW")

    def test_consortium_needs_member_level_review(self):
        self.data.update(bidder_type="consortium")
        self.assertEqual(self.result()["outcome"], "REVIEW")
        self.assertEqual(self.result()["counts"]["PASS"], 0)

    def test_blank_profile_stays_unknown(self):
        company = Company(name="Test", bidder_type="single", lot="software")
        self.assertEqual(evaluate(company, self.pages)["counts"]["REVIEW"], 19)


if __name__ == "__main__":
    unittest.main(verbosity=2)
