"""Reviewed rule set for the September 2025 PSEB NSHRDP Phase-I RFP only."""
import json
import re
from pathlib import Path

TENDER = "A (01)/PSEB/2025-28"
URL = "https://techdestination.com/wp-content/uploads/2025/09/Final-RFP-.pdf"
MIN_TURNOVER = 100_000_000
SECURITY = {"software": 1_000_000, "hardware": 2_000_000}
MIN_PROJECTS = 3

# Compact anchors locate the relevant wording in the user's Module 01 pages.
# These are checks against a reviewed template, not a universal PDF parser.
ANCHORS = {
    "turnover": (17, ["bank statement", "audited financial statement",
                      "minimum rs 100 million turnover during any of the last 03 years"]),
    "projects_5y": (15, ["three 03 similar projects", "last five 05 years"]),
    "projects_3y": (18, ["03 projects are mandatory during last 03 years"]),
    "office": (17, ["associates", "lahore karachi islamabad"]),
    "authorization": (17, ["authorization letter", "authorized distributor"]),
    "software": (23, ["lot 1 software earnest money of pkr 1 000 000"]),
    "hardware": (23, ["lot 2 hardware earnest money of pkr 2 000 000"]),
}

# Each row contains the profile field, source page, clause, label and anchor.
DOCUMENTS = [
    ("registration_proof", 17, "6.2(1)", "Registration or equivalent proof", "incorporation or registration"),
    ("ntn_proof", 17, "6.2(2)", "NTN certificate", "ntn certificate"),
    ("gst_certificate", 17, "6.2(3)", "GST certificate", "gst certificate"),
    ("gst_statement_5y", 17, "6.2(3)", "GST payment record for five years", "gst statement paid during last 5 year"),
    ("standing_affidavit", 17, "6.2(7)", "Solvency and non-blacklisting affidavit", "blacklisted or debarred"),
    ("tax_affidavit", 17, "6.2(8)", "Active taxpayer affidavit and FBR details", "active tax payer"),
    ("all_lot_items_quoted", 17, "6.2(9)", "All items in this lot quoted", "quote all items"),
    ("technical_epads_separate", 17, "6.2(10)", "Separate technical submission on EPADS", "technical proposal must be submitted"),
    ("financial_epads_separate", 17, "6.2(11)", "Separate financial submission on EPADS", "financial proposal must be submitted"),
    ("signed_stamped_checklist", 17, "6.2 note", "Completed, signed and stamped checklist", "signed stamped copy"),
    ("delivery_undertaking", 17, "6.3", "Delivery undertaking on letterhead", "undertaking on letter head"),
    ("experience_evidence", 18, "6.4 B3", "Relevant project orders and completion proof", "po completion certificate"),
    ("security_paperwork", 23, "9.8.6-7", "Bid security paperwork and original", "original bid security instrument"),
]
for field, page, _, _, anchor in DOCUMENTS:
    ANCHORS[field] = (page, [anchor])


def normalize(text):
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))


def load_pages(path):
    records = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(records, list) or not records:
        raise ValueError("Expected the page list from Module 01.")
    pages = {}
    for item in records:
        if not isinstance(item, dict) or type(item.get("page")) is not int:
            raise ValueError("Each page must have an integer number.")
        n = item["page"]
        if n < 1 or n in pages or not isinstance(item.get("text"), str):
            raise ValueError(f"Invalid or duplicate page {n}.")
        pages[n] = item["text"]
    return pages


def check_sources(pages):
    normalized = {p: " " + normalize(t) + " " for p, t in pages.items()}
    if f" {normalize(TENDER)} " not in normalized.get(1, ""):
        raise ValueError("Different or unverified tender. These rules require PSEB A (01)/PSEB/2025-28 on page 1.")
    verified = set()
    for key, (page, anchors) in ANCHORS.items():
        if all(" " + a + " " in normalized.get(page, "") for a in anchors):
            verified.add(key)
    return verified
