"""Closed mapping vocabulary. Model output never indexes arbitrary profile attributes."""

import re
from decimal import Decimal, InvalidOperation

from modules.m09d_company_management.company_schema import Profile

MONEY = {
    "financial_resources",
    "net_worth",
    "bid_security",
    "performance_guarantee",
    "annual_turnover",
}
COUNTS = {"employees", "technical_staff", "engineers", "projects"}
YEARS = {"company_age", "experience_years"}
FLAGS = {
    k
    for k, item in Profile.model_fields.items()
    if bool in getattr(item.annotation, "__args__", ())
}
QUALITATIVE = {"expertise", "equipment", "licenses", "partnerships"}
CATEGORIES = {"bidder_type", "category", "country", "industry", "company_type", "offices"}
FIELDS = (
    MONEY
    | COUNTS
    | YEARS
    | FLAGS
    | QUALITATIVE
    | CATEGORIES
    | {"established", "certifications", "attributes"}
)
SCALES = {
    "million": 10**6,
    "lakh": 10**5,
    "lac": 10**5,
    "crore": 10**7,
    "billion": 10**9,
    "thousand": 1000,
}
MONEY_CODES = {"RS": "PKR", "₨": "PKR", "€": "EUR", "£": "GBP", "US$": "USD", "₹": "INR"}
NUM = re.compile(
    r"(?<![\d.,+-])(-?(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3}|\d+)(?:\.\d+)?)"
    r"(?!\d|[.,]\d)(?:\s*(million|lakh|lac|crore|billion|thousand|%)s?)?",
    re.I,
)
WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "zero": 0,
}


def norm(value):
    return " ".join(str(value).casefold().split())


def code(value):
    s = value.upper().strip().rstrip(".")
    return MONEY_CODES.get(s, s)


def amount(value):
    text = norm(value)
    if text in WORDS:
        return Decimal(WORDS[text])
    text = re.sub(r"^(?:rs\.?|[a-z]{3}|us\$|[₨€£₹])\s*(?=\d)", "", text)
    match = NUM.fullmatch(text)
    if not match or len(match[1]) > 26:
        raise ValueError("Unrecognized amount or unit.")
    try:
        return Decimal(match[1].replace(",", "")) * SCALES.get(norm(match[2]), 1)
    except InvalidOperation:
        raise ValueError("Unrecognized amount.") from None


def declared(value):
    return {"true": True, "yes": True, "false": False, "no": False}.get(norm(value))


def profile_slice(profile, requirements):
    """Snapshot only facts relevant to these rules, never contacts, client names or IDs."""
    raw = profile.model_dump(mode="json")
    keys = {
        key for r in requirements for key in (r.company_field, r.condition_field) if key in FIELDS
    }
    if "company_age" in keys:
        keys.add("established")
    if "offices" in keys:
        keys.update(["head_office", "branches"])
    if "annual_turnover" in keys:
        keys.update(["finances", "last_financial_year"])
    if keys & MONEY:
        keys.add("currency")
    if "projects" in keys:
        keys.add("projects_complete")
        raw["projects"] = [
            {k: p[k] for k in ("category", "completed", "certificate")} for p in raw["projects"]
        ]
    if "attributes" in keys:
        names = {norm(r.match) for r in requirements if r.company_field == "attributes"}
        raw["attributes"] = [a for a in raw["attributes"] if norm(a["name"]) in names]
    if "certifications" in keys:
        names = {
            norm(r.match or r.required_value)
            for r in requirements
            if r.company_field == "certifications"
        }
        raw["certifications"] = [a for a in raw["certifications"] if norm(a["name"]) in names]
    return {k: raw[k] for k in sorted(keys) if k in raw}
