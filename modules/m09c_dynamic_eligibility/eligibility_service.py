"""Orchestrates full-document analysis. No network, profiles or runtime files at import."""

import re
from datetime import date

from modules.m06_rag_pipeline.evidence import compact, numbers
from modules.m09d_company_management.company_service import Companies
from modules.m09d_company_management.report_history import Busy, History

from .comparison_engine import REVIEW, decide, evidence_check
from .evidence_validator import ATTACK, reconcile, validate
from .profile_mapper import FIELDS, profile_slice
from .requirement_extractor import (
    EXTRACT,
    Gemini,
    Limits,
    PartialBatch,
    Unavailable,
    fingerprint,
    request,
    windows,
)
from .schemas import VERSION, Checked, Extraction, Interpretation

SEMANTIC = """Compare one qualitative clause against one declared technical fact.
Return only an evidence-based status, explanation and exact substrings from both inputs.
Absence of details is REVIEW. Never treat mere omissions as FAIL. No numerical comparisons."""
SECRET = re.compile(
    r"(?i)(?:password|api[ _-]?key|bearer|registration number|ntn|secret|@|https?://|[\w-]{32,})"
)
CREDENTIAL = re.compile(
    r"(?i)(?:\b(?:api[ _-]?key|password|access[ _-]?token|secret)\s*[:=]\s*\S{4,}"
    r"|\bbearer\s+[\w.-]{12,}|\b(?:AIza|AQ\.|sk-)[\w.-]{20,})"
)


def semantic_match(r, value, ask):
    clause = compact(" ".join(s.quote for s in r.sources))
    if SECRET.search(value) or ATTACK.search(value):
        return REVIEW, None, "Potential sensitive text withheld."
    response = ask({"clause": clause, "fact": value})
    quote, fact = compact(response.clause_quote), compact(response.company_quote)
    if (
        len(quote) < 5
        or len(fact) < 3
        or quote not in clause
        or fact not in compact(value)
        or not numbers(response.explanation).issubset(numbers(quote + " " + fact))
        or ATTACK.search(response.explanation)
    ):
        return REVIEW, None, "Qualitative evidence could not be confirmed."
    if response.status == "FAIL" and not re.search(r"\b(no|cannot|not|lack)\b", fact, re.I):
        return REVIEW, fact, "Missing detail is not a confirmed negative."
    return response.status, fact, "AI interpretation • " + response.explanation


def authorize(account, semantic=False):
    prefs = account.preferences()
    if not prefs["automatic"] or semantic and not prefs["semantic"]:
        raise Busy("Automatic processing is disabled in Settings.")
    return prefs


def analyze(account, doc, key="", *, call=None, limits=None, progress=lambda msg: None, today=None):
    """Only a live owner's current company is eligible. Never accept a caller-supplied profile ID."""
    prefs = authorize(account)
    saved = Companies(account).get()
    if not saved:
        raise Busy("Please create your company profile to enable automatic eligibility analysis.")
    if not doc.pdf:
        raise Busy("Upload the original tender PDF for automatic screening.")
    today = today or date.today()
    limits = limits or Limits.configured()
    store = History(account)
    digest = fingerprint(doc.pdf)
    config = fingerprint([limits.config, fingerprint(doc.pages)])
    progress("Reading tender document")
    sources, batches, oversized = windows(doc.pages, limits.tokens)
    if not batches:
        raise Busy("No processable text. Check OCR and batch size.")
    if call is None and key:
        call = Gemini(key, limits)
    with store.lease(
        digest, seconds=max(180, (limits.timeout + 10) * (limits.retries + 1))
    ) as renew:
        tid = store.tender(digest, doc.filename, doc.pdf)
        progress("Identifying eligibility requirements")
        rules, failures, lots, warnings = [], [], [], []
        read = set()
        title = organization = ""
        stop = False
        withheld = {
            n for n, text in doc.pages.items() if CREDENTIAL.search(text) or (key and key in text)
        }
        if withheld:
            warnings.append(
                "Possible credentials detected. Affected batches withheld. Use a redacted PDF."
            )
        suspicious = [n for n, text in doc.pages.items() if ATTACK.search(compact(text))]
        if suspicious:
            warnings.append(
                "Possible embedded instructions on pages " + ", ".join(map(str, suspicious))
            )
        for n, batch in enumerate(batches[: limits.batches], 1):
            renew()
            if any(s["page"] in withheld for s in batch):
                failures.append(n)
                continue
            cache_key = fingerprint(batch)
            cached = store.cached(tid, config, cache_key)
            ids = {s["chunk"] for s in batch}
            if cached:
                progress(f"Using saved extraction • {n}/{len(batches)}")
                response = Extraction.model_validate_json(cached)
            else:
                if not call:
                    raise Unavailable("Configure Gemini to finish the uncached batches.")
                if stop:
                    failures.append(n)
                    continue
                authorize(account)
                progress(f"Extracting mandatory conditions • {n}/{len(batches)}")
                try:
                    response = request(
                        call,
                        EXTRACT,
                        {"fields": sorted(FIELDS), "sources": batch},
                        Extraction,
                        limits,
                    )
                except PartialBatch as exc:
                    response = exc.response
                    failures.append(n)
                    warnings.append(
                        f"Batch {n} contains invalid items. Retry for complete coverage."
                    )
                    for i in range(exc.count):
                        rules.append(
                            Checked(
                                title=f"Unresolved item {n}.{i + 1}",
                                category="Incomplete",
                                kind="eligibility",
                                mandatory=True,
                                company_field="unmapped",
                                operator="unknown",
                                required_value="",
                                sources=[],
                                issue="Malformed model record. Retry this batch.",
                            )
                        )
                except Unavailable as exc:
                    failures.append(n)
                    warnings.append(str(exc))
                    stop = exc.stop_batches
                    continue
            if not response.complete or set(response.chunks_read) != ids:
                failures.append(n)
                warnings.append("Gemini did not confirm every chunk in a batch.")
                continue
            if not cached and n not in failures:
                store.cache(tid, config, cache_key, response.model_dump_json())
            read.update(ids)
            corpus = compact(" ".join(s["text"] for s in batch))
            if response.title and compact(response.title) in corpus:
                title = title or response.title
            if response.organization and compact(response.organization) in corpus:
                organization = organization or response.organization
            for lot in response.lots:
                if lot and compact(lot) in corpus and lot not in lots:
                    lots.append(lot)
            rules.extend(validate(r, doc.pages, batch) for r in response.requirements)
        if not read:
            raise Unavailable(
                warnings[-1]
                if warnings
                else "No batches completed. Retry when Gemini is available."
            )
        progress("Validating evidence")
        rules = reconcile(rules)
        if len(batches) > limits.batches:
            warnings.append("Processing limit reached. Increase TENDERAI_MAX_BATCHES.")
        if oversized:
            warnings.append("Some chunks exceed the configured token budget.")
        if not rules:
            warnings.append("No requirements extracted. No positive decision possible.")
        missing = sorted(
            {n for n, v in doc.pages.items() if not v.strip()}
            | {s["page"] for s in sources if s["chunk"] not in read}
        )
        coverage: dict = dict(
            pages=len(doc.pages),
            covered=len(doc.pages) - len(missing),
            unreadable_or_skipped=missing,
            total_batches=len(batches),
            failed_batches=failures,
            chunks=len(sources),
            chunks_read=len(read),
            warnings=sorted(set(warnings)),
            ocr_pages=getattr(doc, "ocr_pages", []),
            complete=not (missing or failures or warnings or len(batches) > limits.batches),
        )
        if coverage["ocr_pages"]:
            coverage["complete"] = False
            coverage["warnings"].append(
                "OCR text may contain recognition errors. Check the scanned pages."
            )
        progress("Loading company profile")
        facts = profile_slice(saved.profile, rules)
        facts["unconfirmed_evidence"] = {
            r.requirement_id: evidence_check(r, saved.profile) for r in rules if r.required_evidence
        }
        # Relevant values are the comparison version. Contact-only edits do not invalidate it.
        base = [
            config,
            saved.id,
            saved.profile.name,
            facts,
            today,
            prefs["semantic"],
            [r.model_dump() for r in rules],
            coverage,
            lots,
            limits.semantic_calls,
        ]
        identity = fingerprint(base)
        existing = store.lookup(saved.id, tid, identity)
        if existing:
            return store.get(existing, saved.id)
        # Hybrid search helps find context. It can never turn an unverified citation into a pass.
        for r in [a for a in rules if a.issue][:6]:
            try:
                r.related_pages = list(
                    dict.fromkeys(h["page"] for h in doc.search(r.title, "rrf", 3))
                )
            except (ValueError, AttributeError, RuntimeError):
                pass
        calls, semantic_failure = 0, []

        def interpret(data):
            nonlocal calls, stop
            renew()
            ref = fingerprint(["semantic", saved.id, SEMANTIC, data])
            cached = store.cached(tid, config, ref)
            if cached:
                return Interpretation.model_validate_json(cached)
            if not call or calls >= limits.semantic_calls or stop:
                semantic_failure.append(
                    "Qualitative processing unavailable or at the configured limit."
                )
                raise Unavailable()
            authorize(account, semantic=True)
            calls += 1
            try:
                result = request(call, SEMANTIC, data, Interpretation, limits)
            except Unavailable as exc:
                semantic_failure.append(str(exc))
                stop = exc.stop_batches
                raise
            store.cache(tid, config, ref, result.model_dump_json())
            return result

        progress("Comparing company qualifications")
        match = (lambda r, v: semantic_match(r, v, interpret)) if prefs["semantic"] else None
        result = decide(rules, saved.profile, coverage, lots, today=today, semantic=match)
        progress("Generating eligibility report")
        if semantic_failure:
            coverage["complete"] = False
            for summary in result["summaries"]:
                if summary["assessment"] == "LIKELY ELIGIBLE":
                    summary["assessment"] = "INSUFFICIENT INFORMATION"
            coverage["retry_semantic"] = True
            coverage["warnings"].extend(sorted(set(semantic_failure)))
            identity = fingerprint([base, "partial", result["rows"]])
            if previous := store.lookup(saved.id, tid, identity):
                return store.get(previous, saved.id)
        result.update(
            title=title or doc.filename,
            filename=doc.filename,
            organization=organization or "Unknown",
            company=saved.profile.name,
            as_of=today.isoformat(),
            model=limits.model,
            schema=VERSION,
            coverage=coverage,
            facts=facts,
            fingerprint=digest,
            config=config,
        )
        progress("Saving results")
        renew()
        authorize(account)
        rid = store.save(saved, tid, identity, result)
        return store.get(rid, saved.id)
