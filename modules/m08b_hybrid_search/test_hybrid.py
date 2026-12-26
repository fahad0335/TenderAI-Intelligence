"""Offline tests. Tiny synthetic text and local vectors. No remote model or API."""
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

from modules.m04_vector_database.vector_index import build_index
from modules.m08_evaluation.metrics import has_facts
from modules.m08_evaluation.questions import CASES as OLD
from .answers import generate_answer, make_run, metrics, review, run_live
from .benchmark import evaluate
from .hybrid import BM25, HybridSearch, fuse, tokens
from .questions import CASES


def row(text, start=1, page=21):
    return dict(text=text, page=page, chunk_id=51, start_word=start,
                end_word=start + len(text.split()) - 1)


def small_engine():
    # Two different passages from the same chunk.
    ps = [row("generic currency question"), row("Prices and payments in PKR", 4),
          row("Other miscellaneous forms", 11)]
    encoder = Mock(max_seq_length=256)
    encoder.tokenizer.return_value = {"input_ids": [1]}
    encoder.encode.return_value = np.array([[0.8, 0.6, 0.0]], dtype=np.float32)
    return HybridSearch(encoder, build_index(np.eye(3, dtype=np.float32)), ps)


class BM25Tests(unittest.TestCase):
    def test_tokenization(self):
        self.assertEqual(tokens("The CAT6A / B1, PKR 2,000,000 (20%)"),
                         ["cat6a", "b1", "pkr", "2000000", "20", "percent"])

    def test_first_principles(self):
        # tf=1 and passage length equals the mean, so the TF weight is exactly 1.
        search = BM25([row("price"), row("delivery")])
        self.assertAlmostEqual(search.search("price")[0][1], math.log(2))

    def test_length_penalty_and_saturation(self):
        search = BM25([row("vendor"), row("vendor extra terms")])
        self.assertGreater(search.search("vendor")[0][1], search.search("vendor")[1][1])
        search = BM25([row("bid"), row("bid bid")], b=0)
        both, single = search.search("bid")
        self.assertGreater(both[1], single[1])
        self.assertLess(both[1], 2 * single[1])

    def test_ties_and_duplicate_query_words(self):
        b = BM25([row("licensing"), row("licensing")])
        self.assertEqual(b.search("licensing"), b.search("licensing licensing"))
        self.assertEqual([p for p, s in b.search("licensing")], [0, 1])

    def test_no_overlap_or_all_stop_words(self):
        self.assertEqual(BM25([row("tax")]).search("xyz"), [])
        self.assertEqual(BM25([row("the and")]).search("the and"), [])

    def test_input_guards(self):
        with self.assertRaises(ValueError):
            BM25([])
        with self.assertRaises(ValueError):
            BM25([row("valid")], b=1.5)
        with self.assertRaises(ValueError):
            BM25([row("valid")]).search("valid", depth=0)


class FusionTests(unittest.TestCase):
    def test_known_rrf_score_and_missing_branch(self):
        out = fuse([(7, 4.0), (3, 2.0)], [(3, 0.5)])
        self.assertEqual(out[0][0], 3)
        self.assertAlmostEqual(out[0][1], 1/62 + 1/61)
        self.assertAlmostEqual(out[1][1], 1/61)

    def test_no_double_vote(self):
        self.assertEqual(fuse([(7, 5), (7, 3), (1, 0)], []), [(7, 1/61), (1, 1/62)])

    def test_no_raw_score_scale_effect(self):
        first = [(7, 0.8), (3, 0.5)]
        self.assertEqual(fuse(first, [(3, 0.01)]), fuse(first, [(3, 999)]))

    def test_deterministic_ties(self):
        a = [(7, .9), (3, .2)]
        b = [(3, 4), (7, 3)]
        self.assertEqual(fuse(a, b), fuse(b, a))
        self.assertEqual(fuse(a, b)[0][0], 3)

    def test_real_faiss_and_same_chunk_distinct_passages(self):
        out = small_engine().search("payments PKR")
        self.assertEqual(out["faiss"][0]["passage_id"], 0)
        self.assertEqual(out["bm25"][0]["passage_id"], 1)
        self.assertEqual(out["rrf"][0]["passage_id"], 1)
        self.assertEqual(len(out["rrf"]), 3)
        self.assertEqual({r["chunk_id"] for r in out["rrf"]}, {51})

    def test_empty_lexical_list_uses_faiss_order(self):
        out = small_engine().search("no_matching_words")
        self.assertEqual(out["bm25"], [])
        self.assertEqual([h["passage_id"] for h in out["rrf"]], [0, 1, 2])

    def test_alignment_and_depth_guards(self):
        with self.assertRaises(ValueError):
            HybridSearch(None, Mock(ntotal=2), [row("bad")])
        with self.assertRaises(ValueError):
            small_engine().search("a", k=31)


class BenchmarkTests(unittest.TestCase):
    def test_fresh_labels_and_references(self):
        self.assertEqual(len({c.key for c in CASES}), 22)
        self.assertEqual(sum(bool(c.pages) for c in CASES), 20)
        self.assertFalse({c.question for c in CASES} & {c.question for c in OLD})
        for c in CASES:
            if c.pages:
                self.assertTrue(has_facts(c, c.reference), c.key)

    def test_retrieval_excludes_negative_controls(self):
        engine = small_engine()
        report, contexts = evaluate(engine, [CASES[0], CASES[-1]])
        for s in report["metrics"].values():
            self.assertEqual(s["n"], 1)
        self.assertEqual(report["metrics"]["faiss"]["hit@1"], 0)
        self.assertEqual(report["metrics"]["faiss"]["hit@3"], 1)
        self.assertEqual(len(contexts["B01"]["rrf"]), 3)

    def test_reference_does_not_enter_queries(self):
        engine = small_engine()
        with patch.object(engine, "search", wraps=engine.search) as search:
            evaluate(engine, [CASES[0]])
            search.assert_called_once_with(CASES[0].question, k=5)


class LiveTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "live.json"
        self.contexts = {c.key: {"rrf": [dict(row("prices and payments in PKR"), passage_id=7)]}
                         for c in CASES}
        printing = patch("builtins.print")
        printing.start()
        self.addCleanup(printing.stop)

    def test_prompt_excludes_expected_label_and_rank(self):
        with patch("modules.m06_rag_pipeline.gemini.generate", return_value="{}") as call:
            generate_answer(None, "test", CASES[0].question, [row("one")] * 6)
            sent = json.loads(call.call_args.args[1])
            self.assertEqual(set(sent), {"question", "sources"})
            self.assertEqual(len(sent["sources"]), 3)
            self.assertEqual(set(sent["sources"][0]), {"source_id", "text"})
            self.assertNotIn("PKR", str(sent))

    def test_empty_lexical_context_never_calls_api(self):
        with patch("modules.m06_rag_pipeline.gemini.generate") as gen:
            self.assertEqual(generate_answer(None, "test", "question", [])["status"], "insufficient")
            gen.assert_not_called()

    @patch("modules.m06_rag_pipeline.gemini.open_client")
    def test_resume_and_empty_answer_grade(self, client):
        with patch("modules.m06_rag_pipeline.gemini.generate", return_value="bad json") as gen:
            for limit in (1, 2, None, None):
                run_live(self.path, self.contexts, "rrf", "encoder", "model", limit)
            self.assertEqual(gen.call_count, 22)
            self.assertEqual(client.call_count, 3)
        report = json.loads(self.path.read_text())
        self.assertEqual(report["metrics"]["graded"], [0, 20])
        self.assertEqual(report["metrics"]["correct_abstentions"], [0, 2])
        with patch("builtins.input") as get:
            review(self.path)
            get.assert_not_called()
        with self.assertRaises(ValueError):
            make_run(self.path, {k: d["rrf"] for k,d in self.contexts.items()},
                     "rrf", "encoder", "changed-model")

    @patch("modules.m06_rag_pipeline.gemini.open_client")
    def test_real_verifier_and_review(self, client):
        data = {"status": "answered", "claims": [{"source_id": "S1",
                "quote": "prices and payments in PKR", "statement": "PKR"}]}
        with patch("modules.m06_rag_pipeline.gemini.generate", return_value=json.dumps(data)):
            run_live(self.path, self.contexts, "rrf", "encoder", "model", 1)
        with patch("builtins.input", return_value="y"):
            review(self.path)
        stats = json.loads(self.path.read_text())["metrics"]
        self.assertEqual(stats["graded"], [1, 1])
        self.assertEqual(stats["value_match"], [1, 1])
        self.assertEqual(stats["pending"], 21)

    @patch("modules.m06_rag_pipeline.gemini.open_client")
    def test_errors_stop_without_leaking_message(self, client):
        with patch("modules.m06_rag_pipeline.gemini.generate", side_effect=OSError("secret-text")):
            self.assertFalse(run_live(self.path, self.contexts, "rrf", "encoder", "model", 2))
        content = self.path.read_text()
        self.assertNotIn("secret-text", content)
        stats = json.loads(content)["metrics"]
        self.assertEqual((stats["errors"], stats["pending"], stats["graded"]), (1, 21, [0, 0]))

    def test_abstention_score_is_separate(self):
        stats = metrics([{"id": "X01", "pages": [], "reply": {"status": "insufficient", "claims": []}}])
        self.assertEqual(stats["correct_abstentions"], [1, 1])
        self.assertEqual(stats["graded"], [0, 0])


if __name__ == "__main__":
    unittest.main()
