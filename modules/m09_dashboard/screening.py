"""Module 07 profile editor. Keep a copy of values while tabs switch."""

import json
from html import escape

import streamlit as st
from pydantic import ValidationError

from modules.m07_eligibility_engine.company import Company
from modules.m09_dashboard.design import badge, heading, tag
from modules.m09_dashboard.workspace import DEMO, Problem, read_profile

S = st.session_state
GROUPS = [
    (
        "Registration and taxes",
        [
            ("registration_proof", "Registration proof"),
            ("ntn_proof", "NTN certificate"),
            ("gst_certificate", "GST certificate"),
            ("gst_statement_5y", "Five years of GST payments"),
        ],
    ),
    (
        "Offices and authorizations",
        [
            ("office_lahore", "Lahore office"),
            ("office_karachi", "Karachi office"),
            ("office_islamabad", "Islamabad office"),
            ("authorization_required", "Authorization applies"),
            ("authorization_proof", "Authorization proof"),
        ],
    ),
    (
        "Declarations and submission",
        [
            ("standing_affidavit", "Standing affidavit"),
            ("tax_affidavit", "Tax affidavit"),
            ("all_lot_items_quoted", "All lot items quoted"),
            ("delivery_undertaking", "Delivery undertaking"),
            ("technical_epads_separate", "Technical bid on EPADS"),
            ("financial_epads_separate", "Financial bid on EPADS"),
            ("signed_stamped_checklist", "Signed and stamped checklist"),
        ],
    ),
]


def reset_profile(mode):
    try:
        if mode == "file":
            upload = S.get("json_upload")
            if upload is None:
                return
            data = read_profile(upload.getvalue())
        elif mode == "demo":
            data = read_profile(DEMO.read_bytes())
        else:
            data = Company(name="My company", lot="software", bidder_type="single").model_dump()
    except (OSError, Problem):
        S["profile_warning"] = (
            "Could not load the profile. Current values were kept. Check the Module 07 JSON."
        )
        return
    S["company"] = data
    S["profile_rev"] = S.get("profile_rev", 0) + 1
    S["profile_origin"] = mode
    S.pop("profile_warning", None)
    S.pop("check_filter", None)


def editor():
    if "company" not in S:
        reset_profile("blank")
    company = S["company"]
    prefix = f"c{S['profile_rev']}_"

    def yes(label, value, field):
        states = {"Unknown": None, "Yes": True, "No": False}
        chosen = st.selectbox(
            label, list(states), index=list(states.values()).index(value), key=prefix + field
        )
        return states[chosen]

    def amount(label, number, field):
        # None keeps the field clearable, including after a profile import.
        widget = prefix + field
        if widget not in S and number is not None:
            S[widget] = number
        return st.number_input(
            label, min_value=0, value=None, step=1, placeholder="Unknown", key=widget
        )

    heading(
        "Company profile", "Use Unknown for missing information. The checklist updates as you edit."
    )
    with st.container(horizontal=True):
        st.button(
            "Load demo",
            icon=":material/science:",
            key="demo_profile",
            on_click=reset_profile,
            args=("demo",),
        )
        st.button(
            "Clear",
            icon=":material/restart_alt:",
            key="clear_profile",
            on_click=reset_profile,
            args=("blank",),
        )
    with st.expander("Import a Module 07 profile"):
        st.file_uploader(
            "Company JSON",
            type=["json"],
            key="json_upload",
            max_upload_size=1,
            on_change=reset_profile,
            args=("file",),
        )
        st.caption(
            "Use a company profile under 128 KB. Selecting a valid file replaces current entries."
        )
    if "profile_warning" in S:
        st.warning(S["profile_warning"])
    if S.get("profile_origin") == "demo":
        tag("Fictional demo profile")
    company["name"] = st.text_input(
        "Company name", company["name"], max_chars=100, key=prefix + "name"
    )
    for col, field, label, options in zip(
        st.columns(2),
        ["lot", "bidder_type"],
        ["Lot", "Bidder"],
        [["software", "hardware"], ["single", "consortium"]],
    ):
        with col:
            company[field] = st.selectbox(
                label,
                options,
                index=options.index(company[field]),
                format_func=str.title,
                key=prefix + field,
            )
    with st.expander("Turnover and financial proof", expanded=True):
        st.caption(
            "Oldest to newest of the three relevant years. Use whole PKR. Proof means a bank or audited statement for that year."
        )
        for i in range(3):
            record = company["years"][i] or {"turnover_pkr": None, "proof": None}
            a, b = st.columns([1.6, 1])
            with a:
                record["turnover_pkr"] = amount(
                    f"Year {i + 1} turnover", record["turnover_pkr"], f"y{i}"
                )
            with b:
                record["proof"] = yes(f"Year {i + 1} proof", record["proof"], f"proof{i}")
            company["years"][i] = record
    with st.expander("Experience and bid security"):
        a, b = st.columns(2)
        with a:
            company["projects_5y"] = amount("Projects in 5 years", company["projects_5y"], "p5")
        with b:
            company["projects_3y"] = amount("Projects in 3 years", company["projects_3y"], "p3")
        company["experience_evidence"] = yes(
            "Orders and completion evidence", company["experience_evidence"], "proof_projects"
        )
        company["security_pkr"] = amount("Bid security in PKR", company["security_pkr"], "bid")
        company["security_paperwork"] = yes(
            "Security documents and original", company["security_paperwork"], "paper"
        )
    for title, group in GROUPS:
        with st.expander(title):
            if title.startswith("Offices"):
                st.caption(
                    "Count your own or associate offices. Confirm whether authorization applies for this lot."
                )
            if title.startswith("Declarations"):
                st.caption(
                    "Check affidavit dates and stamp value against page 17. Keep financial and technical proposals separate."
                )
            for start in range(0, len(group), 2):
                for col, (field, label) in zip(st.columns(2), group[start : start + 2]):
                    with col:
                        company[field] = yes(label, company[field], field)
    S["company"] = company
    return company


def screening(doc):
    if not doc.supported:
        from modules.m09_dashboard.tender_review.panel import show

        return show(doc)
    left, right = st.columns([1, 1.12], gap="medium")
    with left, st.container(key="panel_company"):
        data = editor()
        try:
            report = doc.screen(data)
        except ValidationError:
            report = None
        if report:
            st.download_button(
                "Download profile",
                json.dumps(data, indent=2),
                "company.json",
                "application/json",
                on_click="ignore",
                icon=":material/download:",
            )
    with right, st.container(key="panel_checks"):
        heading("Eligibility check", "PSEB Phase I · 19 selected conditions · September 2025")
        if report is None:
            st.warning(
                "Enter a company name. The three-year project count cannot exceed the five-year count."
            )
            return
        st.html(
            f'<div class="bychip">{badge(report["outcome"])} <span>{escape(report["company"])} · {report["lot"].title()}</span></div>'
        )
        counters = "".join(f"<div><b>{n}</b>{badge(key)}</div>" for key, n in report["counts"].items())
        st.html(f'<div class="summary-grid">{counters}</div>')
        if data["bidder_type"] == "consortium":
            st.warning("Consortium bids require a manual review for each member. See page 29.")
        st.caption(
            "Pre-screening uses self-declared facts. Verify the documents and all remaining requirements before making a decision."
        )
        st.download_button(
            "Download report",
            json.dumps(report, indent=2),
            "eligibility_report.json",
            "application/json",
            type="primary",
            on_click="ignore",
            icon=":material/download:",
        )
        choice = st.radio(
            "Show checks",
            ["All", "Needs attention", "Pass"],
            horizontal=True,
            key="check_filter",
            label_visibility="collapsed",
        )
        rows = [
            r
            for r in report["checks"]
            if choice == "All"
            or (choice == "Needs attention" and r["status"] in ("FAIL", "REVIEW"))
            or (choice == "Pass" and r["status"] == "PASS")
        ]
        if not rows:
            st.info("No checks match this filter.")
        for r in rows:
            st.html(f'''<div class="item">{badge(r["status"])}<div><b>{escape(r["requirement"])}</b>
            <p>{escape(r["reason"])}</p><a href="{escape(r["source"])}" target="_blank" rel="noopener noreferrer">
            Page {r["page"]} · {escape(r["clause"])}</a></div></div>''')
