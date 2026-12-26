"""Deterministic pre-screening. No company data is sent to an API."""
from collections import Counter
from .company import Company
from .rules import DOCUMENTS, MIN_PROJECTS, MIN_TURNOVER, SECURITY, TENDER, URL, check_sources

PASS, FAIL, REVIEW, NA = "PASS", "FAIL", "REVIEW", "N/A"


def compare_turnover(years, minimum):
    # One supported year suffices. Adding the three figures would be wrong.
    unknown = False
    for i, year in enumerate(years, start=1):
        if year is None or year.turnover_pkr is None:
            unknown = True
        elif year.turnover_pkr >= minimum:
            if year.proof is True:
                return PASS, f"Year slot {i} has PKR {year.turnover_pkr:,} with proof."
            if year.proof is None:
                unknown = True
    if unknown:
        return REVIEW, "Confirm the missing amount or proof for a potential qualifying year."
    if any(y.turnover_pkr >= minimum for y in years):
        return FAIL, "Amount met but proof marked absent for all qualifying years."
    return FAIL, f"Highest year is PKR {max(y.turnover_pkr for y in years):,}."


def compare_count(count, minimum):
    if count is None:
        return REVIEW, "Count not confirmed."
    return (PASS if count >= minimum else FAIL), f"Declared count is {count}."


def declaration(value):
    if value is None:
        return REVIEW, "Confirm this item."
    return (PASS, "Declared ready.") if value else (FAIL, "Declared missing or unmet.")


def compare_offices(company):
    cities = {"Lahore": company.office_lahore, "Karachi": company.office_karachi,
              "Islamabad": company.office_islamabad}
    missing = [name for name, ready in cities.items() if ready is False]
    unknown = [name for name, ready in cities.items() if ready is None]
    if missing:
        return FAIL, "Missing " + ", ".join(missing)
    if unknown:
        return REVIEW, "Check " + ", ".join(unknown)
    return PASS, "All three locations declared."


def compare_security(paid, expected):
    if paid is None:
        return REVIEW, "Amount not confirmed."
    if paid > expected:
        return REVIEW, f"PKR {paid:,} exceeds the stated amount. Confirm acceptability."
    return (PASS if paid == expected else FAIL), f"Declared PKR {paid:,}."


def evaluate(company: Company, pages: dict) -> dict:
    verified = check_sources(pages)
    rows = []

    def add(key, page, clause, requirement, result):
        status, reason = result
        if key not in verified:
            status, reason = REVIEW, "Clause wording could not be matched. Check the PDF."
        rows.append({"id": key, "page": page, "clause": clause, "requirement": requirement,
                     "status": status, "reason": reason, "source": f"{URL}#page={page}"})

    add("turnover", 17, "6.2(6)", f"PKR {MIN_TURNOVER:,} in any one of 3 years with proof",
        compare_turnover(company.years, MIN_TURNOVER))
    add("projects_5y", 15, "6.1.3", f"At least {MIN_PROJECTS} relevant projects in 5 years",
        compare_count(company.projects_5y, MIN_PROJECTS))
    add("projects_3y", 18, "6.4 B3", f"At least {MIN_PROJECTS} relevant projects in 3 years",
        compare_count(company.projects_3y, MIN_PROJECTS))
    add("office", 17, "6.2(4)", "Own or associate offices in all three cities",
        compare_offices(company))

    if company.authorization_required is False:
        auth = NA, "Bidder declared this item inapplicable. Confirm the lot scope."
    elif company.authorization_required is None:
        auth = REVIEW, "Confirm whether the selected products require authorization."
    else:
        auth = declaration(company.authorization_proof)
    add("authorization", 17, "6.2(5)", "Authorization for applicable products", auth)

    expected = SECURITY[company.lot]
    clause = "9.8.7.1" if company.lot == "software" else "9.8.7.2"
    add(company.lot, 23, clause, f"{company.lot.title()} bid security of PKR {expected:,}",
        compare_security(company.security_pkr, expected))

    for field, page, clause, label, _ in DOCUMENTS:
        add(field, page, clause, label, declaration(getattr(company, field)))

    if company.bidder_type != "single":
        # Consortium rules require per-member declarations that this form lacks.
        for row in rows:
            row.update(status=REVIEW, reason="Consortium requires a separate member-level check (page 29).")
    counts = Counter(r["status"] for r in rows)
    if counts[FAIL]:
        outcome = FAIL
    elif counts[REVIEW]:
        outcome = REVIEW
    else:
        outcome = PASS

    return {
        "company": company.name, "lot": company.lot, "tender": TENDER,
        "scope": "Historical exercise. Selected conditions only. Self-declared evidence, no final verdict.",
        "outcome": outcome, "counts": {s: counts[s] for s in (PASS, FAIL, REVIEW, NA)},
        "checks": rows, "action_items": [r["id"] for r in rows if r["status"] in (FAIL, REVIEW)]
    }
