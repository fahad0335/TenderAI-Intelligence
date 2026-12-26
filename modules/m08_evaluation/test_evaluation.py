"""Offline tests. No key, API requests, PDF or model downloads."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from .metrics import (answer_metrics, check_dataset, first_rank, has_facts, keyword_rank,
                      normalize, relevant, retrieval_metrics, value_match)
from .questions import CASES, TENDER
from .run import measure, ratio, resume, review, score_live


def passage(text, page=17, chunk=38):
    return dict(text=text, page=page, chunk_id=chunk, score=0.2)


def example_reply(page=17):
    fact = "Minimum Rs. 100 Million turnover during any of the last 03 years"
    return {"status": "answered", "claims": [{
        "statement": "The minimum is 100 million over any of the last three years.",
        "quote": fact, "page": page, "chunk_id": 38, "source_id": "S1"}]}


def make_report():
    rows = [{"id": c.key, "question": c.question, "page": c.page, "reference": c.reference,
             "section": c.section, "accepted_pages": list(c.pages), "faiss_rank": 2 if c.page else None}
            for c in (CASES[0], CASES[-1])]
    return {"rows": rows, "signature": "same"}


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.gold = passage("Minimum Rs. 100 million turnover during any of the last 03 years")
        self.wrong = passage("Turnover and technical scores")

    def test_reference_list(self):
        self.assertEqual(len({c.key for c in CASES}), 17)
        self.assertEqual(sum(bool(c.page) for c in CASES), 15)
        for c in CASES:
            if c.page:
                self.assertTrue(has_facts(c, c.reference), c.key)

    def test_wrong_passage_on_right_page(self):
        self.assertEqual(first_rank(CASES[0], [self.wrong, self.gold]), 2)

    def test_wrong_page_with_right_value(self):
        self.assertFalse(relevant(CASES[0], dict(self.gold, page=18)))

    def test_secondary_clause_is_a_valid_hit(self):
        alternate = passage("Non-critical requests: Response within 72 hours", 14)
        self.assertEqual(first_rank(CASES[14], [alternate]), 1)
        self.assertIsNone(first_rank(CASES[14], [alternate], primary_only=True))

    def test_forms_have_different_scope(self):
        c1 = passage("Proposal validity is 180 calendar days from advertisement", 55)
        self.assertFalse(relevant(CASES[13], c1))

    def test_no_controls_in_denominator(self):
        cases = (CASES[0], CASES[-1])
        hits = [self.wrong, self.gold] * 2
        search = Mock(return_value=hits)
        rows, contexts, summary = measure(cases, hits, search)
        self.assertEqual(summary["faiss_rank"]["n"], 1)
        self.assertEqual(summary["faiss_rank"]["hit@3"], 1)
        self.assertEqual(len(contexts["Q01"]), 3)
        self.assertIsNone(rows[1]["faiss_rank"])
        self.assertEqual(search.call_args_list[0].args, (cases[0].question,))

    def test_reciprocal_rank_and_miss(self):
        s = retrieval_metrics([1, 2, 5, None])
        self.assertEqual([s["hit@1"], s["hit@3"], s["hit@5"]], [1, 2, 3])
        self.assertAlmostEqual(s["mrr@5"], 0.425)

    def test_keyword_does_not_use_reference(self):
        self.assertIs(keyword_rank("technical scores", [self.gold, self.wrong])[0], self.wrong)

    def test_wrong_tender_and_changed_reference(self):
        with self.assertRaises(ValueError):
            check_dataset(CASES[:1], [{"page": 1, "text": "Other tender"}])
        with self.assertRaises(ValueError):
            check_dataset(CASES[:1], [{"page": 1, "text": TENDER}, self.wrong])
        check_dataset(CASES[:1], [{"page": 1, "text": TENDER}, self.gold])

    def test_normalization_and_number_boundaries(self):
        self.assertEqual(normalize("03 years, 10 %"), "3 years 10 percent")
        self.assertTrue(has_facts(CASES[1], "PKR 1,000,000/-"))
        self.assertFalse(has_facts(CASES[1], "11,000,000"))
        self.assertFalse(has_facts(CASES[10], "110%"))

    def test_actual_faiss_and_module5_with_controlled_query_vector(self):
        import numpy as np
        from modules.m04_vector_database.vector_index import build_index
        from modules.m05_semantic_search.search import retrieve
        index = build_index(np.eye(2, dtype=np.float32))
        model = Mock(max_seq_length=256)
        model.tokenizer.return_value = {"input_ids": [1, 2]}
        model.encode.return_value = np.array([[0.8, 0.6]], dtype=np.float32)
        hits = retrieve("turnover", model, index, [self.wrong, self.gold], k=5)
        self.assertEqual(first_rank(CASES[0], hits), 2)


class AnswerTests(unittest.TestCase):
    def test_value_and_page_required(self):
        self.assertTrue(value_match(CASES[0], example_reply()))
        self.assertFalse(value_match(CASES[0], example_reply(page=18)))

    def test_wrong_number_and_missing_condition(self):
        reply = example_reply()
        for statement in ("900 million over three years", "100 million"):
            reply["claims"][0]["statement"] = statement
            self.assertFalse(value_match(CASES[0], reply))

    def test_missing_quote_facts(self):
        reply = example_reply()
        reply["claims"][0]["quote"] = "Minimum turnover"
        self.assertFalse(value_match(CASES[0], reply))

    def test_evidence_rejection_counts_as_a_miss(self):
        from modules.m06_rag_pipeline.evidence import verify_reply
        reply = verify_reply("bad json", {})
        self.assertEqual(reply["status"], "review")
        self.assertFalse(value_match(CASES[0], reply))

    def test_correct_abstention_is_separate(self):
        r = make_report()["rows"]
        r[1].update(reply={"status": "insufficient", "claims": []}, response_ms=1)
        stats = answer_metrics(r)
        self.assertEqual(stats["correct_abstentions"], [1, 1])
        self.assertEqual(stats["value_matches"], [0, 0])
        self.assertEqual(ratio(stats["manual_accuracy"]), "not measured")

    def test_error_is_not_a_wrong_answer(self):
        rows = make_report()["rows"]
        rows[0]["error"] = "HTTP 429"
        s = answer_metrics(rows)
        self.assertEqual((s["errors"], s["completed"], s["pending"]), (1, 0, 1))
        self.assertEqual(s["value_matches"], [0, 0])

    def test_retrieval_miss_and_end_to_end_score(self):
        row = dict(make_report()["rows"][0], faiss_rank=4, value_match=False,
                   reply={"status": "insufficient", "claims": []}, response_ms=2)
        s = answer_metrics([row])
        self.assertEqual(s["value_matches"], [0, 1])
        self.assertEqual(s["matches_when_retrieved"], [0, 0])

    def test_partial_run_resume_and_human_grade(self):
        context = {"Q01": [passage("example")], "N02": [passage("example")]}
        with tempfile.TemporaryDirectory() as tmp, patch("builtins.print"):
            path = Path(tmp) / "live_main.json"
            send = Mock(return_value=example_reply())
            score_live(make_report(), path, context, send, 1)
            send.assert_called_once_with(CASES[0].question, context["Q01"])
            fresh = make_report()
            resume(fresh, path)
            send.return_value = {"status": "insufficient", "claims": []}
            score_live(fresh, path, context, send, 5)
            self.assertEqual(send.call_count, 2)
            with patch("builtins.input", return_value="y"):
                review(path)
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved["answers"]["manual_accuracy"], [1, 1])
            self.assertEqual(saved["answers"]["correct_abstentions"], [1, 1])
            with self.assertRaises(ValueError):
                resume(dict(make_report(), signature="other"), path)

    def test_quota_stop_and_no_request_details_saved(self):
        with tempfile.TemporaryDirectory() as tmp, patch("builtins.print"):
            out = Path(tmp) / "live.json"
            send = Mock(side_effect=RuntimeError("private content"))
            self.assertFalse(score_live(make_report(), out, {"Q01": []}, send, 2))
            self.assertEqual(send.call_count, 1)
            self.assertNotIn("private content", out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
