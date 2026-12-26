"""Deterministic, conservative decisions on validated facts only."""

from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, localcontext
from operator import eq, ge, gt, le, lt
from typing import Any, TypedDict

from .profile_mapper import (
    CATEGORIES,
    FIELDS,
    FLAGS,
    MONEY,
    QUALITATIVE,
    amount,
    code,
    declared,
    norm,
)
from .requirement_extractor import Unavailable

PASS, FAIL, REVIEW, NA = "PASS", "FAIL", "REVIEW", "NOT APPLICABLE"
ELIGIBLE, INELIGIBLE, UNKNOWN = (
    "LIKELY ELIGIBLE",
    "NOT ELIGIBLE ON VERIFIED REQUIREMENTS",
    "INSUFFICIENT INFORMATION",
)
OPS = {">": gt, ">=": ge, "=": eq, "<=": le, "<": lt}
FORMULA = (
    "Passed mandatory checks ÷ all applicable mandatory checks × 100. "
    "Each alternative group counts once. Pending checks stay in the denominator. "
    "This is coverage of stated conditions, not a probability of winning."
)
LIMITATION = (
    "Preliminary screening only. Company values are self-declared. Attachments are not independently verified. "
    "Extraction may miss obligations. Check the original documents before bidding. No binding procurement decision."
)


def compare(actual, op, required, upper=None):
    if op == "between":
        if upper is None or upper < required:
            raise ValueError("Invalid range.")
        return required <= actual <= upper
    if op not in OPS:
        raise ValueError("Unsupported comparison.")
    return OPS[op](actual, required)


def years_between(start, end):
    return end.year - start.year - ((end.month, end.day) < (start.month, start.day))


def numeric(r, actual, target=None):
    target = amount(r.required_value) if target is None else target
    upper = amount(r.upper) if r.operator == "between" else None
    return compare(Decimal(str(actual)), r.operator, target, upper)


def turnover(r, p, today):
    end = r.end_year or p.last_financial_year
    n = r.years or 1
    if not end and not r.time_period and n == 1 and len(p.finances) == 1:
        end = p.finances[0].year
    if not end or end > today.year or (r.aggregation != "single" and not r.years):
        return REVIEW, None, "Specify the last completed fiscal year and matching period."
    if r.time_period and not (
        r.end_year
        or "last" in norm(r.time_period)
        or "preceding" in norm(r.time_period)
        or "previous" in norm(r.time_period)
    ):
        return REVIEW, None, "Financial period cannot be aligned."
    records = {f.year: f for f in p.finances}
    values = []
    for year in range(end - n + 1, end + 1):
        f = records.get(year)
        if not f or f.turnover is None or code(r.currency) != (f.currency or p.currency):
            return REVIEW, None, f"Missing comparable {code(r.currency)} turnover for FY {year}."
        if "audit" in norm(" ".join(s.quote for s in r.sources)) and f.audited is not True:
            return REVIEW, None, f"Audited turnover not confirmed for FY {year}."
        values.append(f.turnover)
    if r.aggregation in {"average", "total"}:
        actual = sum(values) / (n if r.aggregation == "average" else 1)
        ok = numeric(r, actual)
    else:
        actual = ", ".join(map(str, values))
        tests = [numeric(r, v) for v in values]
        ok = any(tests) if r.aggregation == "any_one_year" else all(tests)
    return (
        PASS if ok else FAIL,
        f"{code(r.currency)} {actual}",
        f"{r.aggregation.replace('_', ' ')} • FY {end - n + 1}–{end}",
    )


def projects(r, p, when):
    count, possible = 0, 0
    text = norm(" ".join(s.quote for s in r.sources))
    if ("similar" in text or "relevant" in text) and not r.match:
        return REVIEW, None, "Similar project category is unclear."
    if any(w in text for w in ("million", "pkr", "worth", "each of", "per project")):
        return REVIEW, None, "Combined project value and count need separate evidence."
    for project in p.projects:
        if not project.completed or (r.match and not project.category):
            possible += 1
            continue
        if r.match and norm(project.category) != norm(r.match):
            continue
        if project.completed > when or (
            r.years
            and (project.completed.year, project.completed.month, project.completed.day)
            < (when.year - r.years, when.month, when.day)
        ):
            continue
        if project.certificate is not True:
            possible += int(project.certificate is None)
            continue
        count += 1
    met = numeric(r, count)
    if (possible or p.projects_complete is not True) and not (met and r.operator in (">", ">=")):
        return REVIEW, count, "Project history or completion certificates are incomplete."
    return PASS if met else FAIL, count, "Matching completed projects with declared certificates."


def certification(r, p, when):
    name = norm(r.match or r.required_value)
    cert = next((c for c in p.certifications if norm(c.name) == name), None)
    if not cert or cert.held is None:
        return REVIEW, None, "Missing certification details."
    if not cert.held:
        return FAIL, "No", "Company explicitly declares the certificate absent."
    if cert.issued and cert.issued > when or cert.expires and cert.expires < when:
        return FAIL, str(cert.expires or cert.issued), "Certificate is outside its validity period."
    if not cert.expires and not cert.perpetual:
        return REVIEW, cert.name, "Missing certificate expiry or perpetual validity."
    return PASS, f"{cert.name} · {cert.expires or 'perpetual'}", f"Declared valid on {when}."


def check(r, p, today, semantic):
    if r.validation_status != "verified":
        return REVIEW, None, r.issue or "Unverified evidence."
    if r.kind not in ("eligibility", "submission", "optional"):
        return NA, None, "Outside bidder qualification and submission checks."
    if r.condition_field:
        if r.condition_field not in FLAGS | {"bidder_type"}:
            return REVIEW, None, "Unknown applicability."
        actual = getattr(p, r.condition_field)
        if actual is None:
            return REVIEW, None, "Missing condition field " + r.condition_field
        expected = (
            declared(r.condition_value) if r.condition_field in FLAGS else norm(r.condition_value)
        )
        if actual != expected:
            return NA, str(actual), "Bidder condition does not apply."
    when = date.fromisoformat(r.as_of) if r.as_of else today
    field = r.company_field
    if field == "annual_turnover":
        return turnover(r, p, today)
    if field == "projects":
        return projects(r, p, when)
    if field == "certifications":
        return certification(r, p, when)
    currency = p.currency
    if field == "company_age":
        value = years_between(p.established, when) if p.established else None
    elif field == "offices":
        locations = norm(f"{p.head_office or ''}, {p.branches or ''}")
        target = norm(r.match or r.required_value)
        if target and target in [v.strip() for v in locations.split(",")]:
            return PASS, target, "Matching office listed."
        return REVIEW, None, "Location not confirmed."
    elif field == "attributes":
        attr = next((a for a in p.attributes if norm(a.name) == norm(r.match)), None)
        if not attr or not attr.value:
            return REVIEW, None, "Missing custom field " + r.match
        if r.unit and norm(attr.unit) != norm(r.unit):
            return REVIEW, None, "Different custom units."
        currency = attr.currency
        value = attr.value
    else:
        # Never access a model-supplied attribute outside the closed vocabulary.
        value = getattr(p, field, None) if field in FIELDS else None
    if value is None or value == "":
        return REVIEW, None, "Missing company field " + field
    if field in FLAGS or field == "attributes" and r.unit == "boolean":
        expected = declared(r.required_value)
        if expected is None or declared(value) is None:
            return REVIEW, None, "Unclear declaration."
        ok = declared(value) == expected
    elif field == "established":
        ok = compare(
            value,
            r.operator,
            date.fromisoformat(r.required_value),
            date.fromisoformat(r.upper) if r.upper else None,
        )
    elif field in QUALITATIVE and r.operator == "qualitative":
        if not semantic:
            return REVIEW, None, "Qualitative comparison unavailable or not authorized."
        return semantic(r, value)
    elif field in CATEGORIES | QUALITATIVE or field == "attributes" and r.unit == "text":
        if not r.required_value or r.operator not in ("=", "contains"):
            return REVIEW, None, "Unsupported categorical operation."
        if r.operator == "contains":
            if norm(r.required_value) not in [s.strip() for s in norm(value).split(",")]:
                return REVIEW, None, "No explicit matching entry."
            ok = True
        else:
            ok = norm(value) == norm(r.required_value)
    else:
        if field in MONEY or r.currency:
            if not currency or code(r.currency) != currency:
                return REVIEW, None, "Currency mismatch or missing reporting currency."
        target = amount(r.required_value)
        if r.unit == "percent":
            if not r.base_amount or amount(r.base_amount) <= 0 or r.operator == "between":
                return REVIEW, None, "A verified positive percentage base is needed."
            target = amount(r.base_amount) * target / 100
        ok = numeric(r, value, target)
        unit = currency if field in MONEY or r.currency else r.unit
        return (
            PASS if ok else FAIL,
            f"{value} {unit}",
            f"Compared with {r.operator} {target} {unit}.",
        )
    return (
        PASS if ok else FAIL,
        str(value),
        "Declared value meets this check." if ok else "Declared value does not meet this check.",
    )


def evidence_check(rule, profile):
    """A matching financial amount does not prove a mandatory supporting document."""
    for item in rule.required_evidence:
        name = norm(item)
        if "audit" in name:
            available = profile.audited_statements
        elif "bank statement" in name:
            available = profile.bank_statements
        elif "completion certificate" in name:
            available = profile.completion_certificates
        elif "affidavit" in name:
            available = profile.affidavits
        else:
            available = next(
                (declared(a.value) for a in profile.attributes if norm(a.name) == name), None
            )
        if available is not True:
            return "Unconfirmed supporting document — " + item
    return ""


class Comparison(TypedDict):
    rule: dict[str, Any]
    status: str
    actual: str | None
    reason: str
    blocking: bool


def decide(rules, profile, coverage, lots=(), today=None, semantic=None):
    today = today or date.today()
    rows: list[Comparison] = []
    for rule in rules:
        try:
            with localcontext() as context:
                context.prec = 64
                status, actual, reason = check(rule, profile, today, semantic)
                if status == PASS and (missing := evidence_check(rule, profile)):
                    status, reason = REVIEW, missing
        except (ValueError, ArithmeticError, TypeError, Unavailable):
            status, actual, reason = (
                REVIEW,
                None,
                "Cannot reliably compare this value, date or unit.",
            )
        rows.append(
            Comparison(
                rule=rule.model_dump(),
                status=status,
                actual=str(actual) if actual is not None else None,
                reason=reason,
                blocking=rule.mandatory and rule.kind in ("eligibility", "submission"),
            )
        )
    scopes = list(
        dict.fromkeys([*lots, *(r.applicable_lot for r in rules if r.applicable_lot)])
    ) or ["All lots"]
    summaries = []
    for lot in scopes:
        groups = defaultdict(list)
        for row in rows:
            r = row["rule"]
            if (
                r["applicable_lot"]
                and r["applicable_lot"] != lot
                or not row["blocking"]
                or row["status"] == NA
            ):
                continue
            key = (
                ("OR", r["group"])
                if r["logic"] == "OR" and r["group"]
                else ("rule", r["requirement_id"])
            )
            groups[key].append(row)
        counts = Counter()
        for (logic, _), items in groups.items():
            states = {i["status"] for i in items}
            if any(i["rule"]["validation_status"] == "conflict" for i in items):
                result = REVIEW
            elif logic == "OR" and len(items) < 2:
                result = REVIEW
            elif PASS in states:
                result = PASS
            elif REVIEW in states:
                result = REVIEW
            else:
                result = FAIL
            counts[result] += 1
        total = sum(counts.values())
        outcome = (
            INELIGIBLE
            if counts[FAIL]
            else (UNKNOWN if not total or counts[REVIEW] or not coverage["complete"] else ELIGIBLE)
        )
        summaries.append(
            dict(
                lot=lot,
                mandatory=total,
                passed=counts[PASS],
                failed=counts[FAIL],
                pending=counts[REVIEW],
                compliance=round(100 * counts[PASS] / total, 1) if total else None,
                assessment=outcome,
            )
        )
    return dict(
        summaries=summaries,
        rows=rows,
        formula=FORMULA,
        limitations=LIMITATION,
        missing_documents=sorted(
            {
                e
                for row in rows
                if row["status"] in (FAIL, REVIEW)
                for e in row["rule"]["required_evidence"]
            }
        ),
        actions=[
            ("Resolve the gap in " if row["status"] == FAIL else "Verify ")
            + f"{row['rule']['title']} — {row['reason']}"
            for row in rows
            if row["status"] in (FAIL, REVIEW)
        ],
    )
