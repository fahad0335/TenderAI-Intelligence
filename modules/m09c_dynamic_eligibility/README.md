# TenderAI 09C · Automatic eligibility analysis

Tender conditions differ across buyers, lots and industries. A top-three search can answer a question while missing a disqualifying clause on another page. This module screens the complete readable text against an active company and retains an auditable, dated comparison for each assessment.

## Run and demo

From the TenderAI root on Windows

```powershell
uv run python -m modules.m09_dashboard.run
```

Follow the [account setup](../m09d_company_management/README.md). Prepare a fictional company with a dated financial record, a reporting currency and a last completed reporting year. Review **Settings** and authorize automatic processing only if the document can be shared with Gemini and the associated charges are acceptable. The dashboard reuses the existing Gemini configuration and the Module 06 default model. Upload a searchable PDF. No clause-by-clause setup is needed.

A guest can still search the PDF and use Gemini Q&A with an available key. The original 19-condition PSEB check and the optional manual Module 09B view remain separate from the new assessment. Only the automatic workflow saves private history. For a cost-free development demonstration, run the mocked workflow test below.

## Processing pipeline

1. The existing PDF adapter enforces file, page and text limits. For blank pages, `local_ocr` attempts PyMuPDF's local Tesseract support if available. Pages retain their original numbers. All-blank scans without OCR stop with a clear message. Partially unreadable pages and OCR-dependent pages prevent a positive outcome.
2. `windows` reuses Module 02's page-local 150-word chunks and 25-word overlap. Each source includes a page and stable chunk ID. The estimator budgets the UTF-8 byte length of serialized source data conservatively. This is an estimate for document content, excluding the instruction, response schema and output tokens. A boundary chunk is repeated when both adjacent chunks fit. Oversized chunks and batches beyond the configured ceiling are reported.
3. `Gemini` sends structured sources and a closed field vocabulary to the existing Google SDK. The system instruction treats PDF content as untrusted. The [structured output API](https://ai.google.dev/gemini-api/docs/structured-output) supplies a JSON schema. Pydantic revalidates locally, including the complete flag, enumerated operators, citation shape and list of chunk IDs read. Invalid JSON and incomplete responses are retried within bounds. On mixed valid and malformed rows, valid rules survive and malformed items are marked unresolved. Successful batches are retained when another batch fails.
4. The model identifies atomic clauses, categories, compulsory status, scope, document requirements, dates, operators, thresholds and a supported company field. It may use several evidence spans for a cross-page condition. Each quote must occur on the recorded page and in the cited chunk of this batch after whitespace normalization. Local checks inspect numeric scale, currency, units, dates, scope, polarity and conditional language. Duplicates combine citations. Potentially conflicting terms in the same scope go to review. Hybrid search supplies related pages for up to six unresolved clauses. A search hit cannot validate a fabricated quote.
5. `profile_mapper.py` permits a fixed vocabulary. Unknown requirements can reference a matching custom attribute or are held for review. There is no expression evaluation or AI-generated SQL. The general profile never enters the extraction prompt. Optional qualitative comparisons use only the relevant expertise, equipment, licence or partnership declaration and the clause. Both company and tender quotes are checked locally. Quoted evidence supports inspection but cannot guarantee semantic correctness.
6. The comparison engine uses Decimal for scales, thresholds, percentages, ranges and multi-year calculations. A percentage requires a locally supported base and matching currency. Company age uses completed calendar years. Project counts use the stated window, category and declared certificates. Certificates need explicit status and validity information. Missing information, mismatched units, an unspecified period, unsupported conditions or unclear document proof produce REVIEW.
7. SQLite saves the PDF once per account, the extraction batches and immutable report snapshots. Each row records the rule, cited spans, status, reason and compared value. The screen links to the original page. PDF, CSV and JSON downloads are built from the stored result without another model request. Internal profile snapshots are excluded from downloads. Exports remain commercially sensitive.

## How to read a result

Each lot receives its own assessment. Shared rules apply to every lot. A false applicability condition is NOT APPLICABLE. A condition with missing inputs is REVIEW. Ordinary mandatory rules combine with AND. A simple OR group counts as one check and succeeds when a supported alternative passes. Scoring, general instructions, execution, financial evaluation and post-award conditions do not independently disqualify the company. Optional findings are visible but excluded from the mandatory denominator.

| Outcome | Rule |
| --- | --- |
| NOT ELIGIBLE ON VERIFIED REQUIREMENTS | At least one applicable, verified mandatory check fails. This can be reported even when coverage is partial. |
| INSUFFICIENT INFORMATION | No applicable mandatory checks, incomplete coverage, conflicting terms, unresolved mandatory facts or unconfirmed evidence with no verified mandatory failure. |
| LIKELY ELIGIBLE | At least one applicable mandatory check, all such checks passed, and complete processing. |

**Compliance** equals passed mandatory checks divided by all applicable mandatory checks, multiplied by 100. Pending checks count in the denominator. Zero checks display a dash. Two passes and one review give 66.7% and insufficient information. The chart counts individual clauses, so it can include optional rows and multiple OR alternatives. An apparent 100% on a partial document cannot produce a positive assessment. Compliance does not estimate winning probability. This is preliminary screening based on declarations and machine interpretation, with no legal or procurement authority.

## Cache and processing controls

The extraction cache includes owner, SHA-256 PDF fingerprint, extracted text, model, schema version, instructions, batch size and batch content. A new PDF, model or prompt can require fresh extraction. Comparison identity includes the company, relevant profile facts and proof declarations, evaluated rules, date, coverage and processing preferences. A contact-only change reuses the previous comparison. A technical fact change can trigger a new semantic call if authorized. Profile revisions drive session invalidation. A per-account lease prevents simultaneous work on the same PDF. The retry control resumes missing batches. Timeouts and transient failures use bounded exponential backoff. Quota and configuration failures stop further uncached calls in that run.

| Optional environment variable | Default | Meaning |
| --- | ---: | --- |
| TENDERAI_BATCH_TOKENS | 12000 | Conservative per-batch source budget, 2048–30000 |
| TENDERAI_MAX_BATCHES | 80 | Maximum extraction batches per run, 1–200 |
| TENDERAI_RETRIES | 2 | Additional attempts per request, 0–3 |
| TENDERAI_TIMEOUT | 60 | Timeout in seconds per attempt, 10–120 |
| TENDERAI_SEMANTIC_CALLS | 12 | New qualitative comparisons per run, 0–50 |

These are processing controls, not a billing cap. A retry can incur another charge. Unchanged navigation, downloads and deterministic profile updates do not require fresh extraction. Session-only keys expire on logout. Keep keys out of PDFs and profile fields. Never use a private tender unless processing by Google is authorized.

## Tests and limitations

```powershell
uv run python -m unittest modules.m09c_dynamic_eligibility.test_dynamic_eligibility modules.m09d_company_management.test_company_management modules.m09d_company_management.test_workflow -v
uv run python -m unittest modules.m09_dashboard.test_dashboard modules.m09_dashboard.tender_review.test_review -v
```

Tests cover exact boundaries, periods, offices and custom declarations where supported, unrelated sectors, incomplete processing, forged references, controls on model input, mock SDK behavior, isolated accounts, retries, cache reuse and all three file formats. They do not establish live model availability or extraction accuracy on real procurements.

Evidence matching is deliberately conservative. Titles, classification, direction, applicability and extraction completeness still depend partly on model interpretation. Even a complete batch read can miss a clause. Short phrases, complex tables, multilingual PDFs, unlabelled currency, nested alternatives, amendments and per-member joint-venture obligations can require independent review. No FX conversion, signature authentication, certificate registry lookup or external proof verification occurs. OCR is local and optional. Review the original page and the complete tender before submitting a bid.

See the [Roman Urdu presentation guide](GUIDE.md).
