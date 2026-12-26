"""Offline regression tests for rejected requests and the assessment progress display."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from google.genai import types
from google.genai.errors import ClientError
from pydantic import ValidationError

from modules.m09d_company_management.authentication import login, register
from modules.m09d_company_management.company_service import Companies
from modules.m09d_company_management.database import Account, Database

from .eligibility_service import analyze
from .requirement_extractor import (
    EXTRACT,
    Gemini,
    Limits,
    Unavailable,
    request,
    schema_for,
)
from .schemas import Extraction, Interpretation
from .test_dynamic_eligibility import company, tender, term


def rejected(code, reason):
    return ClientError(
        code,
        {"error": {"message": "private provider text", "details": [{"reason": reason}]}},
    )


def response(raw):
    return SimpleNamespace(
        candidates=[SimpleNamespace(finish_reason=types.FinishReason.STOP)], text=raw
    )


class GeminiRequests(unittest.TestCase):
    def test_bounds_are_checked_locally(self):
        schema = schema_for(Extraction)
        self.assertIn("title", schema["$defs"]["Requirement"]["properties"])
        for name in ("maxItems", "minItems", "maximum", "minimum"):
            self.assertNotIn(name, json.dumps(schema))
        rule = term().model_dump()
        for rules in (
            [rule] * 121,
            [dict(rule, sources=rule["sources"] * 13)],
            [dict(rule, sources=[])],
            [dict(rule, sources=[dict(rule["sources"][0], page=0)])],
            [dict(rule, years=101)],
        ):
            with self.assertRaises(ValidationError):
                Extraction.model_validate(dict(complete=True, chunks_read=[1], requirements=rules))

    def test_distinct_safe_errors_without_repeated_requests(self):
        for code, reason, expected in (
            (400, "API_KEY_INVALID", "API key"),
            (400, "INVALID_ARGUMENT", "request"),
            (401, "UNAUTHENTICATED", "authentication"),
            (403, "SERVICE_DISABLED", "enable"),
            (403, "PERMISSION_DENIED", "access"),
            (404, "NOT_FOUND", "model"),
        ):
            with self.subTest(code=code, reason=reason):
                call = Mock(side_effect=rejected(code, reason))
                with self.assertRaises(Unavailable) as caught:
                    request(call, EXTRACT, {}, Extraction, Limits())
                message = str(caught.exception)
                self.assertIn(str(code), message)
                self.assertIn(expected.lower(), message.lower())
                self.assertNotIn("private provider text", message)
                self.assertNotIn(reason, message)
                call.assert_called_once()

    @patch("google.genai.Client")
    def test_schema_rejection_recovers_once_for_this_assessment_and_schema(self, client):
        generate = client.return_value.__enter__.return_value.models.generate_content
        ok = response('{"complete":true,"requirements":[],"chunks_read":[1]}')
        generate.side_effect = [
            rejected(400, "The specified schema produces a constraint that has too many states"),
            ok,
            ok,
            response('{"status":"REVIEW","clause_quote":"","company_quote":"","explanation":""}'),
        ]
        limits = Limits(retries=1)
        call = Gemini("offline-placeholder", limits)
        for _ in range(2):
            self.assertTrue(request(call, EXTRACT, {}, Extraction, limits).complete)
        request(call, "Compare", {}, Interpretation, limits)
        first, retry, second, other = [c.kwargs["config"] for c in generate.call_args_list]
        self.assertIsNotNone(first.response_json_schema)
        for config in (retry, second):
            self.assertEqual(config.response_mime_type, "application/json")
            self.assertIsNone(config.response_json_schema)
            self.assertIn("chunks_read", config.system_instruction)
            self.assertNotIn("private provider text", config.system_instruction)
        self.assertIsNotNone(other.response_json_schema)

    @patch("google.genai.Client")
    def test_recovery_respects_retry_limit_and_validates_json(self, client):
        generate = client.return_value.__enter__.return_value.models.generate_content
        for retries in (0, 1):
            generate.reset_mock()
            generate.side_effect = [
                rejected(400, "generation_config.response_json_schema"),
                response('{"complete":true}'),
            ]
            limits = Limits(retries=retries)
            with self.assertRaises(Unavailable) as caught:
                request(Gemini("offline-placeholder", limits), EXTRACT, {}, Extraction, limits)
            self.assertIn("Invalid" if retries else "schema", str(caught.exception))
            self.assertEqual(generate.call_count, retries + 1)

    @patch("google.genai.Client")
    def test_repeated_schema_rejection_stops_after_one_retry(self, client):
        generate = client.return_value.__enter__.return_value.models.generate_content
        generate.side_effect = rejected(400, "responseJsonSchema")
        limits = Limits(retries=3)
        with self.assertRaisesRegex(Unavailable, "schema"):
            request(Gemini("offline-placeholder", limits), EXTRACT, {}, Extraction, limits)
        self.assertEqual(generate.call_count, 2)

    def test_five_batches_stop_progress_at_first_access_or_quota_failure(self):
        db = Database(Path(self.enterContext(tempfile.TemporaryDirectory())) / "test.db")
        register(db, "member@example.org", "example-only-phrase")
        account = Account(db, login(db, "member@example.org", "example-only-phrase"))
        Companies(account).save(company())
        account.consent(True)
        doc = tender()
        doc.pages = {page: "word " * 110 for page in range(1, 6)}
        for code in (400, 401, 403, 404, 429):
            events = []
            call = Mock(side_effect=rejected(code, "private"))
            with self.assertRaisesRegex(Unavailable, str(code)):
                analyze(
                    account,
                    doc,
                    call=call,
                    limits=Limits(tokens=850, retries=0),
                    progress=events.append,
                )
            call.assert_called_once()
            self.assertEqual(
                [e for e in events if e.startswith("Extracting")],
                ["Extracting mandatory conditions • 1/5"],
            )
