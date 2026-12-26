"""Local clause suggestions and deterministic comparisons for one uploaded document."""

import re
from decimal import Decimal, InvalidOperation
from operator import eq, ge, gt, le, lt

TOPICS = {
    "Turnover": r"turn[\s-]?over|annual (?:sales|revenue)|financial capacity|net worth",
    "Bid security": r"bid (?:security|bond)|earnest money|bank guarantee|call deposit|EMD",
    "Tax status": r"NTN|GST(?:N)?|STRN|sales tax|taxpayer|income tax|tax registration|FBR|ATL",
    "Experience": r"similar (?:works?|projects?|contracts?|assignments?)|experience|proven track record",
    "Registration": r"registered|registration|incorporat(?:ed|ion)|SECP|PEC|licen[cs]e",
    "Declaration": r"black[\s-]?list(?:ed|ing)?|debarred|affidavit|undertaking|insolven(?:t|cy)",
    "Authorization": r"authori[sz]ation|authori[sz]ed (?:dealer|distributor)|OEM",
    "Certification": r"ISO\s*\d+|certificat(?:e|ion)s?|accreditation",
    "Staff and facilities": r"office|personnel|staff|facilities|qualified engineers?",
    "Other condition": r"eligibility|eligible|mandatory|qualification|bidder[s]? (?:must|shall)|pre[\s-]?requisite",
}
PATTERNS = [(name, re.compile(r"\b(?:" + terms + r")\b", re.I)) for name, terms in TOPICS.items()]
MUST = re.compile(
    r"\b(must|shall|required|minimum|at least|mandatory|compulsory|not less than)\b", re.I
)
SCORES = re.compile(r"\b(marks?|score[s]?|scoring|points?|weightage|preferred|preference)\b", re.I)
METHODS = {"At least": ge, "More than": gt, "At most": le, "Less than": lt, "Exactly": eq}
DOCUMENT = "Document / condition"
PENDING = "Keep for review"
SCALES = {
    "thousand": 1_000,
    "lakh": 100_000,
    "lac": 100_000,
    "million": 1_000_000,
    "crore": 10_000_000,
    "billion": 1_000_000_000,
}
NUMBER = re.compile(
    r"(?:(?<![\w.,/+-])|(?<=\bRs\.)|(?<=\bPKR)|(?<=\bRs))(?P<num>(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3}|\d+)(?:\.\d+)?)"
    r"(?!\d|[.,]\d|/(?!-))(?:\s*(?P<scale>thousand|million|billion|crore|lakh|lac)s?\b|\s*(?P<percent>%))?(?!\w)",
    re.I,
)


def compact(text):
    return " ".join(text.split())


def suggestions(pages, limit=80):
    """Scan every page. A suggestion never becomes a rule without a human decision."""
    found = []
    seen = set()
    for page, raw in pages.items():
        # Keep tokens on the same page. A full stop after Rs. is not a clause boundary.
        text = compact(raw)
        for part in re.split(r"(?<![Rr][Ss]\.)(?<=[.!?;])\s+(?=[A-Z0-9(\u2022])", text):
            # For long tables use a small exact span around each topic.
            for title, pattern in PATTERNS:
                until = -1
                for match in pattern.finditer(part):
                    if match.start() < until:
                        continue
                    left = max(0, match.start() - 120) if len(part) > 520 else 0
                    if left:
                        left = part.rfind(" ", 0, left) + 1 or left
                    right = min(len(part), left + 520)
                    if right < len(part):
                        right = max(part.rfind(" ", match.end(), right), match.end())
                    until = right
                    quote = part[left:right].strip()
                    if len(quote) < 12 or (page, quote) in seen:
                        continue
                    seen.add((page, quote))
                    rank = 3 * bool(MUST.search(quote)) - 4 * bool(SCORES.search(quote))
                    rank += int(title != "Other condition")
                    found.append((rank, page, title, quote))
    found.sort(key=lambda row: (-row[0], row[1]))
    return [dict(page=p, title=t, quote=q) for _, p, t, q in found[:limit]], len(found)


def amounts(quote):
    """Offer only literal values. Users choose the number, unit, period and comparator."""
    values = {}
    for match in NUMBER.finditer(compact(quote)):
        digits = match["num"].replace(",", "")
        if len(digits) > 20:
            continue
        scale = SCALES.get((match["scale"] or "").lower(), 1)
        value = Decimal(digits) * scale
        label = match[0].strip()
        if scale > 1:
            label += f"  =  {value:,f}"
        values[label] = value
    return values


def read_amount(raw):
    s = compact(str(raw))
    if not s:
        return None
    if len(s) > 40 or not re.fullmatch(r"(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?", s):
        raise ValueError("Enter a non-negative number in base units, for example 5000000 or 2.5.")
    try:
        return Decimal(s.replace(",", ""))
    except InvalidOperation:
        raise ValueError("Check the company value.") from None


def assess(pages, item):
    """Only exact same-page evidence can be saved. No global bid verdict."""
    page = item["page"]
    quote = compact(item["quote"])
    title = compact(item["title"])
    if (
        type(page) is not int
        or page not in pages
        or not 12 <= len(quote) <= 1500
        or quote not in compact(pages[page])
    ):
        raise ValueError("Paste an exact excerpt of 12 to 1,500 characters from the selected page.")
    if not title:
        raise ValueError("Give the requirement a short name.")
    method = item.get("method", PENDING)
    result = dict(
        page=page,
        quote=quote,
        title=title,
        method=method,
        status="REVIEW",
        reason="Interpretation or evidence still needed.",
    )
    if method == PENDING:
        return result
    if item.get("confirmed") is not True:
        raise ValueError("Confirm the wording, scope and evidence before comparing.")
    result["confirmed"] = True
    if method == DOCUMENT:
        fact = item.get("fact", "Unknown")
        if fact not in ("Yes", "No", "Unknown"):
            raise ValueError("Choose Yes, No or Unknown.")
        result["fact"] = fact
        if fact != "Unknown":
            result.update(
                status="PASS" if fact == "Yes" else "FAIL",
                reason=f"Company response to this condition: {fact}.",
            )
        return result
    if method not in METHODS:
        raise ValueError("Choose how to compare this condition.")
    unit = compact(item.get("unit", ""))
    source_number = item.get("target")
    values = amounts(quote)
    if source_number not in values or not unit:
        raise ValueError("Select a number from this quote and enter its unit and period.")
    threshold = values[source_number]
    actual = read_amount(item.get("actual", ""))
    result.update(
        unit=unit,
        target=source_number,
        threshold=str(threshold),
        actual=str(actual) if actual is not None else "",
    )
    if actual is None:
        result["reason"] = f"{method} {threshold:,f} ({unit}). Company value unknown."
    else:
        met = METHODS[method](actual, threshold)
        result.update(
            status="PASS" if met else "FAIL",
            reason=f"{method} {threshold:,f} ({unit}). Company value: {actual:,f}.",
        )
    return result


def report(filename, company, scope, pages, rows, outstanding, omitted):
    """Revalidate every saved check and preserve the scope in the exported JSON."""
    checks = [assess(pages, item) for item in rows]
    return dict(
        document=filename,
        company=company,
        lot_or_scope=scope,
        coverage="Selected, user-reviewed clauses only. No final eligibility decision.",
        unreviewed_suggestions=outstanding,
        additional_matches_outside_list=omitted,
        counts={
            label: sum(r["status"] == label for r in checks) for label in ("PASS", "FAIL", "REVIEW")
        },
        checks=checks,
    )
