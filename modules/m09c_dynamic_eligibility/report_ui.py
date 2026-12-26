"""Report visualizations and account-scoped history."""

from collections import Counter
from datetime import datetime
from html import escape

import pandas as pd
import streamlit as st

from modules.m09_dashboard.design import heading, plain, tag
from modules.m09_dashboard.workspace import render_page
from modules.m09d_company_management.report_history import History

from .comparison_engine import ELIGIBLE, FAIL, INELIGIBLE, NA, PASS, REVIEW
from .report_generator import COLUMNS, cells, csv_bytes, evidence, json_bytes, pdf_bytes

COLORS = {PASS: "green", FAIL: "red", REVIEW: "orange", NA: "gray"}


def report_time(value):
    try:
        return datetime.fromisoformat(value).strftime("%d %b %Y · %H:%M UTC")
    except ValueError:
        return f"{value} UTC"


def compliance_ring(result):
    """Use real text over a decorative ring so browser themes can recolor the score."""
    total = result["mandatory"]
    if not total or result["compliance"] is None:
        return
    passed = 100 * result["passed"] / total
    decided = 100 * (result["passed"] + result["failed"]) / total
    st.html(
        f'<div class="score-ring" style="--passed:{passed:.5f}%;--decided:{decided:.5f}%">'
        f"<div><b>{float(result['compliance']):g}%</b><span>Compliance</span></div></div>"
    )


def assessment_overview(result, coverage):
    """Show the saved lot totals, including grouped alternatives counted only once."""
    labels = ["Passed", "Failed", "Pending review"]
    values = [result[k] for k in ("passed", "failed", "pending")]
    with st.container(key="panel_assessment", horizontal=True, vertical_alignment="center"):
        if result["mandatory"]:
            with st.container(width=158):
                compliance_ring(result)
        with st.container(gap="xsmall"):
            status = result["assessment"]
            if status == ELIGIBLE:
                st.badge("Likely eligible", color="green", icon=":material/check_circle:")
            elif status == INELIGIBLE:
                st.badge(
                    "Not eligible on verified requirements", color="red", icon=":material/cancel:"
                )
            else:
                st.badge("Insufficient information", color="orange", icon=":material/pending:")
            if result["mandatory"]:
                heading(f"{values[0]} of {result['mandatory']} mandatory checks passed")
                with st.container(horizontal=True, gap="small"):
                    for label, count, color, icon in zip(
                        labels,
                        values,
                        ("green", "red", "orange"),
                        ("check_circle", "cancel", "pending"),
                    ):
                        st.markdown(f":{color}[:material/{icon}:] **{count}** {label}")
            else:
                heading("No applicable mandatory checks")
                st.caption("There is no compliance score for this selection.")
            st.progress(
                coverage["covered"] / max(coverage["pages"], 1),
                text=f"Document coverage · {coverage['covered']}/{coverage['pages']} pages · {coverage['chunks_read']}/{coverage['chunks']} chunks",
            )


def comparison(rows, rid, selected):
    heading(
        "Compare requirements",
        "Search and filter individual clauses. The totals and downloads stay unchanged.",
    )
    query = (
        st.text_input(
            "Find a requirement",
            key=f"find_{rid}_{selected}",
            type="search",
            placeholder="Search requirements, company values or reasons",
            max_chars=200,
            label_visibility="collapsed",
        )
        .strip()
        .casefold()
    )
    matches = [(row, cells(row)) for row in rows]
    if query:
        matches = [
            (row, fields)
            for row, fields in matches
            if any(query in str(v).casefold() for v in fields)
        ]
    counts = Counter(r["status"] for r in rows)
    choices = ["All"] + [s for s in (REVIEW, FAIL, PASS, NA) if counts[s]]
    status = st.pills(
        "Filter by status",
        choices,
        format_func=lambda s: f"{s.title()}  ·  {len(rows) if s == 'All' else counts[s]}",
        default="All",
        required=True,
        label_visibility="collapsed",
        key=f"filter_{rid}_{selected}",
    )
    matches = [
        (row, fields) for row, fields in matches if status == "All" or row["status"] == status
    ]
    if not matches:
        st.info("No clauses match. Clear the search or choose another status.")
        return []
    filtered = [row for row, _ in matches]
    if len(filtered) != len(rows):
        st.caption(f"Showing {len(filtered)} of {len(rows)} clauses")
    data = pd.DataFrame([fields for _, fields in matches], columns=COLUMNS)
    data["Status"] = data["Status"].map(lambda value: [value])
    st.dataframe(
        data,
        hide_index=True,
        column_config={
            "Status": st.column_config.MultiselectColumn(
                options=list(COLORS),
                color=list(COLORS.values()),
                width=155,
            ),
            "Requirement": st.column_config.TextColumn(width=185),
            "Reason": st.column_config.TextColumn(width=230),
        },
        height=min(410, 39 + 36 * len(filtered)),
        alt="Individual tender clauses, company facts, reasons and source pages for the current filter",
    )
    return filtered


def actions(rows):
    unresolved = [r for r in rows if r["status"] in (FAIL, REVIEW)]
    if not unresolved:
        return
    with st.expander(
        f"Recommended actions · {len(unresolved)} clauses",
        icon=":material/checklist:",
        expanded=len(unresolved) <= 3,
    ):
        docs = sorted({d for row in unresolved for d in row["rule"]["required_evidence"]})
        if docs:
            tag("Missing or unconfirmed documents")
            plain(" · ".join(docs))
        for row in unresolved:
            action = "Resolve the gap in" if row["status"] == FAIL else "Verify"
            plain(f"{action} {row['rule']['title']} · {row['reason']}")


def page_ranges(pages):
    """Make a short, lossless list of the original page numbers."""
    ranges = []
    for page in sorted(set(pages)):
        if ranges and page == ranges[-1][1] + 1:
            ranges[-1][1] = page
        else:
            ranges.append([page, page])
    return ", ".join(str(a) if a == b else f"{a}–{b}" for a, b in ranges)


def coverage_notice(coverage):
    """Keep processing limits visible together, apart from the eligibility decision."""
    details = []
    missing = coverage["unreadable_or_skipped"]
    if missing:
        details.append("Unreadable or skipped pages · " + page_ranges(missing))
    details.extend(coverage["warnings"])
    if coverage["complete"] and not details:
        return

    if coverage["complete"]:
        title = "Processing notes"
        message = ""
    else:
        title = "Coverage needs review"
        message = (
            "<p>Processing was incomplete or uncertain. A positive eligibility decision "
            "is blocked until coverage is verified.</p>"
        )
    items = "".join(f"<li>{escape(detail)}</li>" for detail in dict.fromkeys(details))
    notes = f"<ul>{items}</ul>" if items else ""
    st.html(
        f'<section class="coverage-notice" role="status" aria-label="Document coverage">'
        f"<strong>{title}</strong>{message}{notes}</section>"
    )


def show_report(report, doc=None, history=None):
    rid = str(report["id"])
    cov = report["coverage"]
    lots = {s["lot"]: s for s in report["summaries"]}
    with st.container(gap="xsmall", key="report_heading"):
        tag("Automatic screening · " + report_time(report["created_at"]))
        metadata = [report["company"]]
        if report["organization"] and report["organization"].casefold() != "unknown":
            metadata.append(report["organization"])
        metadata.append(f"Profile v{report['version']}")
        heading(report["title"], "  ·  ".join(metadata))
        selected = (
            st.selectbox("Applicable lot", list(lots), key="lot_" + rid, width=520)
            if len(lots) > 1
            else next(iter(lots))
        )
    result = lots[selected]
    assessment_overview(result, cov)
    coverage_notice(cov)
    with st.container(horizontal=True, vertical_alignment="center", gap="xsmall", key="exports"):
        for fmt, mime, fn in [
            ("PDF", "application/pdf", pdf_bytes),
            ("CSV", "text/csv", csv_bytes),
            ("JSON", "application/json", json_bytes),
        ]:
            st.download_button(
                "Download " + fmt,
                lambda f=fn: f(report),
                f"assessment-{rid}.{fmt.lower()}",
                mime,
                key="export_" + fmt + rid,
                on_click="ignore",
                icon=":material/download:",
            )
    rows = [r for r in report["rows"] if r["rule"]["applicable_lot"] in ("", selected)]
    if rows:
        with st.expander("How the score is calculated", icon=":material/bar_chart:"):
            st.caption(report["formula"])
            st.caption(
                "This chart includes all individual clauses, including optional conditions and alternatives."
            )
            counts = Counter(r["status"] for r in rows)
            st.echarts_chart(
                {
                    "dataset": {
                        "source": pd.DataFrame(
                            {"Status": list(COLORS), "Checks": [counts[s] for s in COLORS]}
                        )
                    },
                    "grid": {"left": 35, "right": 20, "top": 22, "bottom": 28},
                    "tooltip": {"trigger": "item"},
                    "xAxis": {"type": "category"},
                    "yAxis": {"type": "value", "minInterval": 1},
                    "series": [
                        {
                            "type": "bar",
                            "colorBy": "data",
                            "barMaxWidth": 55,
                            "label": {"show": True, "position": "top"},
                        }
                    ],
                },
                height=170,
                alt="All individual clauses • " + ", ".join(f"{s} {counts[s]}" for s in COLORS),
            )
        actions(rows)
        rows = comparison(rows, rid, selected)
        if not rows:
            st.caption(report["limitations"])
            return
        with st.expander(
            "Inspect evidence and original pages", icon=":material/find_in_page:", on_change="rerun"
        ) as detail:
            if detail.open:
                index = st.selectbox(
                    "Requirement",
                    range(len(rows)),
                    key=f"evidence_{rid}_{selected}_{rows[0]['status']}_{len(rows)}",
                    format_func=lambda i: (
                        rows[i]["rule"]["requirement_id"] + " • " + rows[i]["rule"]["title"]
                    ),
                )
                rule = rows[index]["rule"]
                plain(rule["title"], "answer")
                plain(rows[index]["reason"])
                plain(
                    " • ".join(
                        [
                            rule["category"],
                            rule["kind"],
                            rule["company_field"],
                            rule["validation_status"],
                        ]
                    )
                )
                plain(evidence(rule), "quote")
                if rule["issue"]:
                    st.warning(rule["issue"])
                if rule["related_pages"]:
                    plain(
                        "Related search pages (context only) — "
                        + ", ".join(map(str, rule["related_pages"]))
                    )
                pages = [s["page"] for s in rule["sources"] if 1 <= s["page"] <= cov["pages"]]
                if pages:
                    page = st.selectbox("Original PDF page", sorted(set(pages)))
                    try:
                        if doc:
                            pdf = doc.pdf
                        elif history:
                            pdf = history.original(report["tender_id"])[1]
                        else:
                            raise ValueError("Source unavailable")
                        st.image(
                            render_page(pdf, page),
                            alt=f"Tender source page {page}",
                            width="stretch",
                        )
                    except (ValueError, RuntimeError, IndexError):
                        st.warning("Page preview unavailable.")
    st.caption(report["limitations"])


def history_page(account):
    with st.container(gap="xxsmall"):
        st.title("Report history", anchor=False)
        st.caption(
            "Viewing a saved assessment uses its original company details and makes no Gemini request."
        )
    history = History(account)
    records = history.list()
    if not records:
        st.info(
            "No saved assessments yet. Enable automatic screening in Settings, save a company and open a PDF."
        )
        return
    options = {
        r["id"]: f"#{r['id']} · {r['title']} · {r['company']} · {report_time(r['created_at'])}"
        for r in records
    }
    target = st.session_state.pop("open_report_id", None)
    if target in options:
        st.session_state["history_selection"] = target
    with st.container(horizontal=True, vertical_alignment="bottom", key="history_actions"):
        selected = st.selectbox(
            "Saved assessment",
            list(options),
            format_func=lambda rid: options[rid],
            key="history_selection",
        )
        report = history.get(selected)
        if "doc" not in st.session_state:
            if st.button(
                "Reopen PDF with active company",
                icon=":material/folder_open:",
                help="Reopening can start a new assessment if automatic screening is enabled.",
            ):
                st.session_state.reopen = report["tender_id"]
                st.rerun()
        else:
            st.caption("Use Change PDF before reopening a saved tender.")
    st.divider(gap="xsmall")
    show_report(report, history=history)
