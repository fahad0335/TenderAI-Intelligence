"""Offline integration checks. No real Gemini key or model download required."""

import json
import os
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
import pymupdf

from modules.m07_eligibility_engine.rules import ANCHORS, TENDER
from modules.m09_dashboard import workspace as ws
from modules.m09_dashboard.design import excerpt


def sample_pdf(*pages, locked=False):
    with pymupdf.open() as doc:
        for text in pages:
            page = doc.new_page()
            if text:
                page.insert_text((50, 75), text)
        if locked:
            return doc.tobytes(
                encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="test", owner_pw="owner"
            )
        return doc.tobytes()


def encoder_stub():
    enc = Mock(max_seq_length=256)
    enc.tokenizer.return_value = {"input_ids": [1, 2]}
    enc.encode.side_effect = lambda texts, **kw: np.array([[0.0, 1.0]] * len(texts), dtype=np.float32)
    return enc


def reviewed_pages():
    rows = [dict(page=n, text=f"Sample {n}") for n in range(1, 72)]
    rows[0]["text"] = TENDER
    for n, words in ANCHORS.values():
        rows[n - 1]["text"] += " " + " ".join(words)
    return rows


def make_doc(rows):
    return ws.index_document("demo.pdf", None, ws.prepare(rows), encoder_stub())


class DocumentTests(unittest.TestCase):
    def test_invalid_file(self):
        with self.assertRaises(ws.Problem):
            ws.extract_pdf(b"this is text")

    def test_password_protected(self):
        with self.assertRaisesRegex(ws.Problem, "locked"):
            ws.extract_pdf(sample_pdf("hello", locked=True))

    def test_scan_only(self):
        with self.assertRaisesRegex(ws.Problem, "OCR"):
            ws.prepare(ws.extract_pdf(sample_pdf("")))

    def test_empty_middle_page(self):
        doc = make_doc(ws.extract_pdf(sample_pdf("Terms", "", "Bid security")))
        self.assertEqual(doc.empty, [2])
        self.assertEqual(doc.search("security", "bm25")[0]["page"], 3)

    def test_limits(self):
        with self.assertRaises(ws.Problem):
            ws.prepare([{"text": "a", "page": i + 1} for i in range(251)])
        with self.assertRaises(ws.Problem):
            ws.prepare([{"text": "a " * 90001, "page": 1}])

    def test_preview_exact_highlight(self):
        data = sample_pdf("Bid security and deadlines")
        plain = ws.render_page(data, 1)
        hit = dict(page=1, text="Bid security", start_word=1, end_word=2)
        self.assertNotEqual(plain, ws.render_page(data, 1, hit))
        self.assertEqual(plain, ws.render_page(data, 1, dict(hit, text="fake")))

    def test_search_methods_and_isolation(self):
        doc = make_doc([dict(page=1, text="Valid deadline")])
        other = make_doc([dict(page=1, text="Contract amount")])
        for method in ("faiss", "bm25", "rrf"):
            self.assertEqual(doc.search("deadline", method)[0]["text"], "Valid deadline")
        self.assertEqual(other.search("deadline", "bm25"), [])
        with self.assertRaises(ws.Problem):
            doc.search("  ")

    def test_escaped_excerpt(self):
        html = excerpt({"text": "<script>alert(1)</script> contract"}, "contract")
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;", html)


class ProfileTests(unittest.TestCase):
    def test_wrong_template_is_blocked(self):
        rows = reviewed_pages()
        rows[16]["text"] = "Replacement clause"
        doc = make_doc(rows)
        self.assertFalse(doc.supported)
        with self.assertRaises(ws.Problem):
            doc.screen({})

    def test_company_edits(self):
        doc = make_doc(reviewed_pages())
        self.assertTrue(doc.supported)
        profile = ws.read_profile(ws.DEMO.read_bytes())
        for amount, expected in [(100000000, "PASS"), (99999999, "FAIL"), (None, "REVIEW")]:
            profile["years"][1]["turnover_pkr"] = amount
            result = doc.screen(profile)
            self.assertEqual(result["outcome"], expected)
            self.assertEqual(len(result["checks"]), 19)

    def test_invalid_profile(self):
        for data in (b"[]", b"not JSON", b"x" * 131073):
            with self.assertRaises(ws.Problem):
                ws.read_profile(data)


class GeminiTests(unittest.TestCase):
    def test_missing_key(self):
        with self.assertRaises(ws.Problem):
            ws.ask_gemini(" ", "Question", [], "fake")

    @patch("google.genai.Client")
    def test_three_passages_and_local_citations(self, client):
        from google.genai import types

        model = client.return_value.__enter__.return_value.models.generate_content
        reply = model.return_value
        reply.candidates = [Mock(finish_reason=types.FinishReason.STOP)]
        claim = dict(statement="The period is 10 days.", source_id="S2", quote="Within 10 days")
        hits = [dict(page=i, chunk_id=i + 10, text="Within 10 days") for i in range(1, 4)]
        hits.append(dict(page=4, chunk_id=14, text="never include fourth passage"))

        def send():
            reply.text = json.dumps({"status": "answered", "claims": [claim]})
            return ws.ask_gemini("local-test", "How long?", hits, "fake")

        result = send()
        self.assertEqual(result["claims"][0]["page"], 2)
        sent = model.call_args.kwargs["contents"]
        self.assertEqual(len(json.loads(sent)["sources"]), 3)
        self.assertNotIn("fourth passage", sent)
        self.assertNotIn("local-test", sent)
        claim["quote"] = "Within 11 days"
        self.assertEqual(send()["status"], "review")

    @patch("google.genai.Client")
    def test_no_secret_in_errors(self, client):
        client.side_effect = RuntimeError("private-value")
        with self.assertRaises(ws.Problem) as err:
            ws.ask_gemini("private-value", "hello", [], "fake")
        self.assertNotIn("private-value", str(err.exception))


class InterfaceTests(unittest.TestCase):
    def test_workspace_lifecycle(self):
        from streamlit.testing.v1 import AppTest

        script = Path(__file__).with_name("dashboard.py")
        with (
            patch.dict(os.environ, {"TENDERAI_ENCODER": "offline-test", "GEMINI_API_KEY": ""}),
            patch("modules.m03_embeddings.embeddings.load_model", return_value=encoder_stub()),
        ):
            app = AppTest.from_file(str(script), default_timeout=15).run()

            def press(label):
                next(b for b in app.button if b.label == label).click().run()
                self.assertFalse(app.exception)

            app.file_uploader[0].upload(
                "demo.pdf", sample_pdf("Training deadline"), "application/pdf"
            ).run()
            press("Open workspace")
            app.text_input(key="search_input").set_value("deadline")
            press("Search")
            self.assertEqual(app.session_state["search_result"]["hits"][0]["page"], 1)
            press("Change PDF")
            for key in ("doc", "search_result", "company", "qa_history"):
                self.assertNotIn(key, app.session_state)


if __name__ == "__main__":
    unittest.main()
