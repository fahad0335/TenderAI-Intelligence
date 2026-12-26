"""Standalone downloads from immutable snapshots. No temporary report paths."""

import csv
import io
import json
from html import escape

import pymupdf

from modules.m09_dashboard.workspace import PDF_LOCK

COLUMNS = ["Requirement", "Tender requirement", "Company value", "Status", "Reason", "Source page"]


def public(report):
    return {
        k: v
        for k, v in report.items()
        if k not in {"company_id", "tender_id", "id", "config", "facts"}
    }


def evidence(rule):
    if "could not be verified" in rule["issue"]:
        return "Unverified source reference"
    return " | ".join(
        f"p. {s['page']} • chunk {s['chunk']} — {s['quote']}" for s in rule["sources"]
    )


def cells(row):
    r = row["rule"]
    description = " ".join(
        filter(
            None,
            [
                r["operator"],
                r["required_value"],
                ("to " + r["upper"]) if r["upper"] else "",
                r["currency"],
                r["unit"],
                r["match"],
                r["time_period"],
                r["applicable_lot"],
            ],
        )
    )
    return [
        r["title"],
        description,
        row["actual"] or "Unknown",
        row["status"],
        row["reason"],
        ", ".join(str(p) for p in sorted({s["page"] for s in r["sources"]})),
    ]


def details(report):
    cov = report["coverage"]
    yield "Tender", report["title"]
    yield "PDF", report["filename"]
    yield "Procuring organization", report["organization"]
    yield "Company", report["company"]
    yield "Profile version", str(report["version"])
    yield "Generated (UTC)", report["created_at"]
    yield "Analysis", f"{report['model']} / {report['schema']} • as of {report['as_of']}"
    yield (
        "Page coverage",
        f"{cov['covered']} of {cov['pages']} • "
        + ("Complete" if cov["complete"] else "Incomplete"),
    )
    yield "Unreadable or skipped pages", ", ".join(map(str, cov["unreadable_or_skipped"])) or "None"
    for item in cov["warnings"]:
        yield "Attention", item
    for lot in report["summaries"]:
        pct = str(lot["compliance"]) + "%" if lot["compliance"] is not None else "N/A"
        yield (
            lot["lot"],
            (
                f"{lot['assessment']} • {pct} • {lot['passed']} passed, {lot['failed']} failed, "
                f"{lot['pending']} pending out of {lot['mandatory']} mandatory checks"
            ),
        )
    yield "Calculation", report["formula"]
    yield (
        "Failed requirements",
        ", ".join(r["rule"]["title"] for r in report["rows"] if r["status"] == "FAIL")
        or "None recorded",
    )
    yield (
        "Missing or unconfirmed documents",
        ", ".join(report["missing_documents"]) or "None identified",
    )
    for action in report["actions"]:
        yield "Recommended action", action
    yield "Limitations", report["limitations"]


def csv_bytes(report):
    output = io.StringIO(newline="")
    writer = csv.writer(output)

    def line(values):
        writer.writerow(
            [
                "'" + str(v) if str(v).lstrip().startswith(("=", "+", "-", "@")) else str(v)
                for v in values
            ]
        )

    for record in details(report):
        line(record)
    line([])
    line(COLUMNS + ["Lot", "Class", "Mandatory", "Field", "Validation", "Evidence"])
    for row in report["rows"]:
        rule = row["rule"]
        line(
            cells(row)
            + [
                rule["applicable_lot"],
                rule["kind"],
                rule["mandatory"],
                rule["company_field"],
                rule["validation_status"],
                evidence(rule),
            ]
        )
    return output.getvalue().encode("utf-8-sig")


def pdf_bytes(report):
    """Flow escaped Unicode text across A4 pages. No PDF attachments or HTML from users."""
    parts = ["<h1>TenderAI</h1><h2>Eligibility assessment</h2>"]
    for label, value in details(report):
        parts.append(f"<p><b>{escape(label)}</b> &nbsp; {escape(value)}</p>")
    parts.append("<h2>Comparison and supporting evidence</h2>")
    for row in report["rows"]:
        rule = row["rule"]
        parts.append(f"<h3>{escape(rule['requirement_id'])} &nbsp; {escape(rule['title'])}</h3>")
        parts.append(
            "<table>"
            + "".join(
                "<tr><th>" + escape(k) + "</th><td>" + escape(v) + "</td></tr>"
                for k, v in zip(COLUMNS[1:], cells(row)[1:])
            )
            + "</table>"
        )
        parts.append(
            "<p>"
            + escape(
                rule["kind"] + " • " + rule["validation_status"] + " • " + rule["company_field"]
            )
            + "</p>"
        )
        parts.append("<p>" + escape(evidence(rule)) + "</p>")
    style = """body {font:10pt sans-serif;color:#213b49} h1,h3 {color:#007568}
        h2 {border-bottom:1px solid #007568} th {width:28%;text-align:left}
        td,th {padding:4px;background:#eef6f4} p {margin:6px 0}"""
    with PDF_LOCK:
        story = pymupdf.Story(html="".join(parts), user_css=style)
        paper = pymupdf.paper_rect("a4")
        with story.write_with_links(
            lambda n, filled: (paper, paper + (40, 42, -40, -42), None)
        ) as pdf:
            return pdf.tobytes(deflate=True, garbage=3)


def json_bytes(report):
    return json.dumps(public(report), ensure_ascii=False, indent=2).encode()
