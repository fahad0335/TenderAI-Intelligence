"""No paid requests, API key or model download. Run with python -m unittest."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
from google.genai import types

from modules.m04_vector_database.vector_index import build_index
from . import gemini
from .evidence import make_context, prompt_for, verify_reply
from .rag import ask


def sample_hit(page, text):
    return dict(page=page, chunk_id=page * 2, text=text, start_word=1, end_word=len(text.split()))


def evidence(statement="At least 3 projects.", sid="S1", quote="At least 3 projects"):
    return dict(statement=statement, source_id=sid, quote=quote)


def response(*claims, status="answered"):
    return json.dumps(dict(status=status, claims=list(claims)))


class GeminiKeyTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.env_file = Path(folder) / ".env"
        self.enterContext(patch.object(gemini, "ENV_FILE", self.env_file))
        self.getenv = self.enterContext(patch.object(gemini, "os")).getenv
        self.getenv.return_value = ""
        self.client = self.enterContext(patch.object(gemini.genai, "Client"))
        self.output = self.enterContext(redirect_stdout(io.StringIO()))

    def test_loads_saved_key_without_displaying_it(self):
        self.env_file.write_text('GEMINI_API_KEY=" file-test-value "\n', encoding="utf-8-sig")
        gemini.open_client()
        self.assertEqual(self.client.call_args.kwargs["api_key"], "file-test-value")
        self.assertIn(".env", self.output.getvalue())
        self.assertNotIn("file-test-value", self.output.getvalue())

    def test_environment_takes_priority_without_opening_file(self):
        self.getenv.return_value = " shell-test-value "
        with patch.object(gemini, "dotenv_values") as read_file:
            gemini.open_client()
        read_file.assert_not_called()
        self.assertEqual(self.client.call_args.kwargs["api_key"], "shell-test-value")
        self.assertNotIn("shell-test-value", self.output.getvalue())

    def test_missing_or_blank_key_gives_setup_instructions(self):
        for content in (None, "OTHER=unused", "GEMINI_API_KEY", "GEMINI_API_KEY=  "):
            with self.subTest(content=content):
                if content is not None:
                    self.env_file.write_text(content, encoding="utf-8")
                with self.assertRaisesRegex(gemini.GeminiKeyError, r"\.env.*GEMINI_API_KEY="):
                    gemini.open_client()
        self.client.assert_not_called()

    def test_invalid_encoding_gives_safe_error(self):
        self.env_file.write_bytes(b"GEMINI_API_KEY=invalid-test-value\xff")
        with self.assertRaisesRegex(gemini.GeminiKeyError, "UTF-8") as error:
            gemini.open_client()
        self.assertNotIn("invalid-test-value", str(error.exception))
        self.client.assert_not_called()


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.sources = make_context([
            sample_hit(15, "At least 3\nprojects in 5 years."),
            sample_hit(18, "At least 3 projects in 3 years."),
        ])

    def test_local_page_and_chunk(self):
        hit = verify_reply(response(evidence()), self.sources)["claims"][0]
        self.assertEqual((hit["page"], hit["chunk_id"]), (15, 30))

    def test_fake_quote(self):
        raw = response(evidence(quote="5 completed projects"))
        self.assertEqual(verify_reply(raw, self.sources)["status"], "review")

    def test_nonexistent_source(self):
        raw = response(evidence(sid="S99"))
        self.assertEqual(verify_reply(raw, self.sources)["status"], "review")

    def test_invented_number_rejects_whole_answer(self):
        raw = response(evidence(), evidence(statement="At least 30 projects."))
        self.assertEqual(verify_reply(raw, self.sources)["claims"], [])

    def test_no_evidence(self):
        raw = response(status="insufficient")
        self.assertEqual(verify_reply(raw, self.sources)["status"], "insufficient")

    def test_bad_json(self):
        self.assertEqual(verify_reply("bad", self.sources)["status"], "review")

    def test_conflict_needs_two_distinct_quotes(self):
        raw = response(evidence(), status="conflict")
        self.assertEqual(verify_reply(raw, self.sources)["status"], "review")

    def test_reports_competing_clauses(self):
        raw = response(evidence("5 years", "S1", "3 projects in 5 years"),
                       evidence("3 years", "S2", "3 projects in 3 years"),
                       status="conflict")
        out = verify_reply(raw, self.sources)
        self.assertEqual(out["status"], "conflict")
        self.assertEqual([c["page"] for c in out["claims"]], [15, 18])

    def test_prompt_includes_only_question_and_excerpt_fields(self):
        payload = json.loads(prompt_for("test", self.sources))
        self.assertEqual(set(payload), {"question", "sources"})
        self.assertEqual(set(payload["sources"][0]), {"source_id", "text"})

    def test_untrusted_page_field_is_rejected(self):
        raw = response(dict(evidence(), page=999))
        self.assertEqual(verify_reply(raw, self.sources)["status"], "review")


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.encoder = Mock()
        self.encoder.max_seq_length = 256
        self.encoder.tokenizer.return_value = {"input_ids": [1, 2, 3]}
        self.encoder.encode.return_value = np.array([[0, 1]], dtype=np.float32)
        self.index = build_index(np.eye(2, dtype=np.float32))
        self.rows = [sample_hit(4, "A local helpdesk."), sample_hit(9, "At least 3 projects.")]

    def test_preview_uses_real_faiss_without_generation(self):
        with patch(__package__ + ".rag.generate") as generate:
            result = ask("Experience?", self.encoder, self.index, self.rows)
        generate.assert_not_called()
        self.assertEqual(result["sources"]["S1"]["page"], 9)

    def test_faiss_to_gemini_with_simulated_reply(self):
        client = Mock()
        answer = client.models.generate_content.return_value
        answer.candidates = [Mock(finish_reason=types.FinishReason.STOP)]
        answer.text = response(evidence())
        result = ask("Experience?", self.encoder, self.index, self.rows, client, k=1)
        self.assertEqual(result["claims"][0]["page"], 9)
        sent = json.loads(client.models.generate_content.call_args.kwargs["contents"])
        self.assertEqual(len(sent["sources"]), 1)
        self.assertNotIn("helpdesk", str(sent))

    def test_blocked_generation(self):
        client = Mock()
        client.models.generate_content.return_value.candidates = []
        result = ask("Experience?", self.encoder, self.index, self.rows, client)
        self.assertEqual(result["status"], "review")


if __name__ == "__main__":
    unittest.main(verbosity=2)
