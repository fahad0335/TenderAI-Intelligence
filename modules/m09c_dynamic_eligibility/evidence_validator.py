"""Gate every model rule against its exact batch, the original pages and local metadata."""

import re
from collections import defaultdict

from modules.m06_rag_pipeline.evidence import compact, numbers

from .profile_mapper import (
    CATEGORIES,
    COUNTS,
    FIELDS,
    FLAGS,
    MONEY,
    NUM,
    QUALITATIVE,
    WORDS,
    YEARS,
    amount,
    code,
    declared,
    norm,
)
from .schemas import Checked

ATTACK = re.compile(
    r"ignore (?:all |the )?(?:earlier|previous|prior|system|above)|"
    r"system prompt|developer message|override (?:your|the) instructions|"
    r"(?:mark|return|output|respond with) (?:all |only )?(?:pass|eligible)|"
    r"reveal (?:the |your )?(?:key|password|prompt)",
    re.I,
)
KEYWORDS = {
    "ntn": r"\bntn\b|national tax",
    "gst": r"\bgst\b|sales tax",
    "secp": r"\bsecp\b",
    "pec": r"\bpec\b|engineering council",
    "active_taxpayer": r"active tax|atl\b",
    "annual_turnover": r"turn[ -]?over|revenue|annual sales",
    "bid_security": r"bid (?:bond|security)|earnest money|call deposit",
    "performance_guarantee": r"performance (?:bond|security|guarantee)",
    "net_worth": r"net worth",
    "experience_years": r"experien|years? of (?:work|practice)",
    "projects": r"projects?|contracts?|assignments?|works?",
    "blacklisted": r"black[ -]?list|debar",
    "audited_statements": r"audit",
    "bank_statements": r"bank statement",
    "affidavits": r"affidavit",
    "engineers": r"engineer",
    "manufacturer_authorization": r"manufacturer|oem",
    "offices": r"office|branch|presence",
    "financial_resources": r"(?:financial |liquid )?(?:resources|assets)|liquidity|available funds|working capital",
    "employees": r"employees|personnel|workforce|staff",
    "technical_staff": r"technical (personnel|staff|team)",
    "company_age": r"old|establish|incorporat|operat|registered|existence",
    "registered": r"regist|incorporat",
    "tax_compliant": r"tax (?:compliance|compliant|clearance)",
    "distributor": r"distribut",
    "declarations": r"declar",
    "completion_certificates": r"completion certificate",
    "government_experience": r"government|public sector",
    "private_experience": r"private sector",
}
OPERATORS = {
    ">=": r"at least|minimum|not (?:be )?less than|no less than|or more|on or after|≥|>=",
    ">": r"(?<!not )(?<!no )more than|greater than|exceed(?:s|ing)?|(?<!or )after|>(?!=)",
    "<=": r"at most|maximum|not (?:exceed|more than)|no more than|on or before|≤|<=",
    "<": r"(?<!not )(?<!no )less than|below|under|(?<!or )before|<(?!=)",
    "between": r"between|from|range",
    "=": r"exactly|equal|=|must be|shall be|of\b",
}


def numerical_support(value, text):
    target = amount(value)
    for match in NUM.finditer(text):
        if amount(match[0]) == target:
            return True
    return any(target == n and re.search(r"\b" + word + r"\b", text) for word, n in WORDS.items())


def count_evidence(text):
    # Remove unrelated numbers before verifying a count, e.g. "3 projects in 5 years".
    words = "|".join(WORDS)
    text = re.sub(
        rf"\b(?:\d+|{words})\s+(?:financial |consecutive )?(?:years?|months?|days?)\b", "", text
    )
    return re.sub(r"\b(?:lot|section|clause|page)\s*[\d.]+\b", "", text)


def money_supported(value, currency, text):
    aliases = {
        "PKR": r"\bpkr|\brs\.?|₨",
        "USD": r"\busd|us\$",
        "EUR": r"\beur|€",
        "GBP": r"\bgbp|£",
        "INR": r"\binr|₹",
    }
    if not re.fullmatch("[A-Z]{3}", currency):
        return False
    marker = "(?:" + aliases.get(currency, r"\b" + currency) + ")"
    for m in NUM.finditer(text):
        if amount(m[0]) != amount(value):
            continue
        if re.search(marker + r"[\s.:/-]*$", text[: m.start()], re.I) or re.match(
            r"\s*" + marker + r"(?!\w)", text[m.end() :], re.I
        ):
            return True
    return False


def problem(r, pages, lookup):
    if not r.sources:
        return "No local evidence."
    for ref in r.sources:
        local = lookup.get((ref.page, ref.chunk), "")
        quote = compact(ref.quote)
        if (
            len(quote) < 5
            or quote not in compact(local)
            or quote not in compact(pages.get(ref.page, ""))
        ):
            return "Quote, page or chunk could not be verified."
    text = norm(" ".join(s.quote for s in r.sources))
    if ATTACK.search(text):
        return "Suspicious instruction in evidence."
    if r.uncertain or r.operator == "unknown":
        return "Interpretation or scope is uncertain."
    field = r.company_field
    if field not in FIELDS:
        return "No supported company field."
    if not re.search(KEYWORDS.get(field, "."), text):
        return "Company field does not match this clause."
    if not numbers(r.title).issubset(numbers(text)):
        return "Unsupported number in title."
    if r.mandatory and r.kind in ("eligibility", "submission"):
        if re.search(r"optional|preferred|bonus points|additional marks", text):
            return "Mandatory status is ambiguous."
        if not re.search(
            r"\b(must|shall|required|mandatory|minimum|at least|eligible|compulsory|should have|not less than)\b|≥|>=",
            text,
        ):
            return "Mandatory wording needs verification."
    if any(
        norm(v) not in text for v in (r.match, r.applicable_lot, r.time_period, r.group, r.as_of)
    ):
        return "Scope, date, match term or period missing from evidence."
    if not r.applicable_lot and re.search(r"\blot\s*(?:no\.?\s*)?[\dA-Z]\b", text, re.I):
        return "Lot-specific scope has not been resolved."
    if r.condition_field or r.condition_value:
        if r.condition_field not in FLAGS | {"bidder_type"} or not r.condition_value:
            return "Unsupported condition."
        if r.condition_field == "bidder_type" and norm(r.condition_value) not in text:
            return "Bidder condition not present."
        if r.condition_field in FLAGS and (
            declared(r.condition_value) is None
            or not re.search(
                KEYWORDS.get(r.condition_field, r.condition_field.replace("_", " ")), text
            )
        ):
            return "Unverified applicability test."
    elif re.search(r"\b(if |unless |in case of |only for |consortium|joint venture)", text):
        return "Unresolved bidder condition."
    if r.logic == "OR" and (not r.group or not re.search(r"\bor\b|either", text)):
        return "Unverified alternatives."
    if r.years:
        terms = [str(r.years)] + [k for k, v in WORDS.items() if v == r.years]
        if not re.search(
            r"\b(?:" + "|".join(terms) + r")\s+(?:consecutive |financial |fiscal )*years?\b", text
        ):
            return "Unverified time window."
    elif field in {"annual_turnover", "projects"} and re.search(
        r"\b(?:last|past|previous|preceding)\b.*?\byears\b", text
    ):
        return "Missing multi-year window."
    if r.end_year and str(r.end_year) not in text:
        return "Unsupported financial year."
    if field in FLAGS or field == "attributes" and r.unit == "boolean":
        if r.operator not in ("available", "=") or declared(r.required_value) is None:
            return "Expected an explicit yes/no rule."
        negative = bool(re.search(r"\b(no|not|never|without|neither)\b|non-blacklist", text))
        if declared(r.required_value) == negative:
            return "Polarity needs verification."
    if field in CATEGORIES | {"certifications", "established"} and (
        not (r.match or r.required_value) or norm(r.match or r.required_value) not in text
    ):
        return "Target is absent from the evidence."
    if field == "certifications" and (
        r.operator not in ("valid", "available", "contains")
        or re.search(r"\b(not|without|expired|unless)\b", text)
    ):
        return "Certification requirement needs interpretation."
    if field == "attributes" and (
        not r.unit
        or r.unit not in ("boolean", "text", "money", "percent", "years", "count")
        and norm(r.unit) not in text
    ):
        return "Missing or unsupported custom unit."
    if (
        field in QUALITATIVE | CATEGORIES
        and r.operator in ("contains", "=")
        and norm(r.required_value) not in text
    ):
        return "Declared target is not supported by the clause."
    if field == "established" and (
        r.unit != "date"
        or not re.search(r"establish|incorporat|founded|regist", text)
        or r.required_value not in text
        or r.upper not in text
        or not re.search(OPERATORS.get(r.operator, r"(?!)"), text)
    ):
        return "Date or comparison not present."
    if field == "attributes" and (
        not r.match
        or r.unit in ("text", "boolean")
        and norm(r.required_value) not in text
        and r.unit != "boolean"
    ):
        return "Custom value or field missing from evidence."
    if field in QUALITATIVE and r.operator == "contains" and norm(r.required_value) not in text:
        return "Skill or equipment not found in the clause."
    if (
        field in MONEY | YEARS | COUNTS
        or field == "attributes"
        and r.operator in OPERATORS
        and r.unit not in ("boolean", "text")
    ):
        if r.operator not in OPERATORS or not re.search(OPERATORS[r.operator], text):
            return "Unverified comparison operator."
        if r.operator == "=" and re.search(
            r"at least|minimum|maximum|at most|greater than|less than|[<>]", text
        ):
            return "Threshold misread as exact equality."
        if r.operator in ("<", ">") and re.search(
            r"not less|no less|not more|no more|not exceed", text
        ):
            return "Ambiguous comparison direction."
        try:
            for value in [r.required_value] + ([r.upper] if r.operator == "between" else []):
                if not numerical_support(value, count_evidence(text) if field in COUNTS else text):
                    return "Threshold or scale differs from evidence."
            if r.base_amount and not numerical_support(r.base_amount, text):
                return "Percentage base missing from evidence."
        except ValueError:
            return "Unrecognized numerical evidence."
        if field in YEARS and (r.unit != "years" or "year" not in text):
            return "Expected years."
        if field in COUNTS and r.unit != "count":
            return "Expected a count."
        if field in MONEY or r.unit in ("money", "percent"):
            currency = code(r.currency)
            if r.unit == "percent" and not r.base_amount:
                return "Percentage base missing from evidence."
            if not money_supported(
                r.base_amount if r.unit == "percent" else r.required_value, currency, text
            ):
                return "Unverified currency."
            if r.operator == "between" and not money_supported(r.upper, currency, text):
                return "Unverified upper-bound currency."
            if r.unit not in ("money", "percent") or ("%" in text or "percent" in text) != (
                r.unit == "percent"
            ):
                return "Unverified monetary unit."
            if r.unit == "percent" and (
                "%" not in r.required_value
                or not re.search(rf"(?<![\d.]){re.escape(str(amount(r.required_value)))}\s*%", text)
            ):
                return "Percentage missing from quote."
    if field == "annual_turnover":
        if r.aggregation == "consecutive" and not re.search(
            r"\b(each|every|consecutive|all)\b", text
        ):
            return "Unverified consecutive-year rule."
        if ("average" in text) != (r.aggregation == "average"):
            return "Average versus annual amount is unclear."
        if r.aggregation == "any_one_year" and not re.search(r"any (?:one |1 )?|one of", text):
            return "Unverified any-year rule."
        if r.aggregation == "total" and not re.search(r"total|combined|cumulative", text):
            return "Unverified combined amount."
        if r.aggregation == "single" and (r.years or 1) > 1:
            return "Missing multi-year method."
    return ""


def validate(r, pages, batch):
    try:
        issue = problem(r, pages, {(s["page"], s["chunk"]): s["text"] for s in batch})
    except (ArithmeticError, ValueError, OverflowError):
        issue = "Unsupported evidence format."
    data = r.model_dump()
    if issue == "Quote, page or chunk could not be verified.":
        # A fabricated quote must not appear as evidence in an exported snapshot.
        data["sources"] = []
    return Checked(**data, issue=issue, validation_status="review" if issue else "verified")


def reconcile(rules):
    """Merge repeated evidence across windows. Keep both sides of a disagreement."""
    merged, scopes = {}, defaultdict(list)
    for r in rules:
        scope = (
            r.company_field,
            norm(r.match),
            norm(r.applicable_lot),
            r.condition_field,
            norm(r.condition_value),
            norm(r.time_period),
            r.kind,
            r.group,
            r.logic,
        )
        key = (
            scope,
            r.operator,
            norm(r.required_value),
            r.upper,
            r.unit,
            r.currency,
            r.aggregation,
            r.years,
            r.end_year,
            r.base_amount,
            r.mandatory,
            r.as_of,
            r.issue,
            tuple(r.required_evidence),
            norm(r.title) if r.issue or r.operator == "qualitative" else "",
        )
        if key in merged:
            refs = merged[key].sources
            for source in r.sources:
                if source not in refs and len(refs) < 12:
                    refs.append(source)
            continue
        r.requirement_id = f"REQ-{len(merged) + 1:03d}"
        merged[key] = r
        if r.validation_status == "verified" and r.logic != "OR":
            scopes[scope].append(r)
    for rows in scopes.values():
        if (
            len(
                {
                    (
                        r.operator,
                        r.required_value,
                        r.upper,
                        r.currency,
                        r.aggregation,
                        r.base_amount,
                    )
                    for r in rows
                }
            )
            > 1
        ):
            # Different limits on the same field can be amendments. Never choose one silently.
            for r in rows:
                r.validation_status, r.issue = (
                    "conflict",
                    "Different terms for the same field and scope.",
                )
    return list(merged.values())
