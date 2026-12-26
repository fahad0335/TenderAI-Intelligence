"""Streamlit company forms. All private state lives in the current account or session."""

import pandas as pd
import streamlit as st
from pydantic import ValidationError

from modules.m09_dashboard.design import heading, plain, tag

from .authentication import login, register
from .company_schema import (
    Attribute,
    Certification,
    FinancialYear,
    Profile,
    Project,
    import_profile,
)
from .company_service import Companies
from .database import Database

SECTIONS = [
    (
        "Company details",
        "company_type industry bidder_type established registration_number category country head_office branches contact website",
    ),
    (
        "Financial records",
        "currency last_financial_year audited_statements financial_resources bank_statements net_worth bid_security performance_guarantee",
    ),
    (
        "Legal and tax",
        "registered ntn gst secp active_taxpayer tax_compliant blacklisted declarations affidavits",
    ),
    (
        "Project experience",
        "experience_years government_experience private_experience completion_certificates projects_complete",
    ),
    (
        "Technical capabilities",
        "employees engineers technical_staff expertise equipment manufacturer_authorization distributor partnerships",
    ),
    ("Certifications and licences", "pec licenses"),
    ("Additional attributes", ""),
]
TABLES = {
    1: (
        "finances",
        FinancialYear,
        "Financial year end (YYYY), turnover and optional currency. Set the last completed year above for rolling periods.",
    ),
    3: (
        "projects",
        Project,
        "One row per project. Include category, completion date and whether you hold a completion certificate.",
    ),
    5: (
        "certifications",
        Certification,
        "Enter exact names such as ISO 27001. Use No for a certificate you explicitly lack. Include expiry or confirm perpetual validity.",
    ),
    6: (
        "attributes",
        Attribute,
        "Add other facts by name. Use Yes or No for declarations. Never enter passwords or API keys.",
    ),
}
LABELS = {
    "name": "Company name",
    "currency": "Reporting currency (PKR, USD…)",
    "established": "Establishment date",
    "last_financial_year": "Last completed financial year (YYYY)",
    "branches": "Branch locations (comma separated)",
    "bid_security": "Bid security capacity",
    "performance_guarantee": "Performance guarantee capacity",
    "ntn": "NTN registered",
    "gst": "GST registered",
    "secp": "SECP registered",
    "pec": "PEC registered",
    "blacklisted": "Currently blacklisted",
    "projects_complete": "All relevant projects listed",
    "registered": "Company registered",
    "licenses": "Professional licences",
    "experience_years": "Completed years of experience",
    "expertise": "Technical expertise",
    "engineers": "Qualified engineers",
    "audited_statements": "Audited financial statements",
    "distributor": "Authorized distributor",
    "contact": "Contact information",
}


def sign_in():
    left, right = st.columns([1.05, 1], gap="medium")
    with left, st.container(key="panel_login"):
        tag("Private workspace")
        st.title("Login or register", anchor=False)
        mode = st.segmented_control(
            "Account",
            ["Login", "Register"],
            key="account_mode",
            default="Login",
            required=True,
            label_visibility="collapsed",
            width="stretch",
            size="large",
        )
        with st.form("access", clear_on_submit=True, border=False):
            email = st.text_input(
                "Email", max_chars=254, icon=":material/mail:", placeholder="name@company.com"
            )
            password = st.text_input(
                "Password",
                type="password",
                icon=":material/lock:",
                placeholder="12–128 characters" if mode == "Register" else "Enter your password",
                max_chars=128,
            )
            if mode == "Register":
                st.caption(
                    "Use a unique password with 12–128 characters. Sign in after registering."
                )
            submit = st.form_submit_button(
                mode or "Login",
                type="primary",
                width="stretch",
                icon=":material/arrow_forward:",
                icon_position="right",
            )
    with right, st.container(key="panel_benefits", height="stretch"):
        heading("Your company workspace", "Sign in to screen tenders against your own records.")
        for icon, title, copy in [
            (
                "business",
                "Company profiles",
                "Start with a company name. Add records and certificates when you have them.",
            ),
            (
                "fact_check",
                "Eligibility checks",
                "Choose what Gemini can read. See which requirements need attention.",
            ),
            (
                "history",
                "Saved reports",
                "Return to past assessments and download a PDF, CSV or JSON copy.",
            ),
        ]:
            with st.container(gap="xxsmall"):
                st.markdown(f":primary[:material/{icon}:]  **{title}**")
                st.caption(copy)
        if st.session_state.get("doc"):
            st.info("Signing in starts a new session. You can reopen your PDF after login.")
    if submit:
        try:
            if mode == "Register":
                register(Database(), email, password)
                st.success("Account created. Choose Login to sign in.")
            else:
                token = login(Database(), email, password)
                st.session_state.clear()
                st.session_state.update(auth=token, next_route="Dashboard")
                st.rerun()
        except ValueError as exc:
            st.error(str(exc))


def settings(account):
    st.title("Processing preferences", anchor=False)
    st.caption("These choices apply to your account across sessions. Both start off.")
    prefs = account.preferences()
    with st.container(key="panel_settings"), st.form("consent", border=False):
        heading("Automatic tender screening")
        auto = st.checkbox(
            "Enable automatic Gemini analysis for my tenders", bool(prefs["automatic"])
        )
        st.caption(
            "Gemini receives readable tender text in batches. Only upload documents you are authorized "
            "to share. Charges may apply. Turning this off stops future requests."
        )
        st.divider(gap="small")
        heading("Optional technical comparison")
        semantic = st.checkbox(
            "Allow qualitative matching of selected technical facts", bool(prefs["semantic"])
        )
        st.caption(
            "Only the relevant expertise, equipment, partnerships or licence text and clause "
            "may be sent for qualitative matching. Do not put identifiers or secrets in those fields. "
            "Numbers, dates and declarations are checked locally."
        )
        st.caption(
            "Technical comparison requires automatic screening. Your PDFs and reports are saved locally. Previous requests cannot be recalled."
        )
        if st.form_submit_button("Save preferences", type="primary", icon=":material/save:"):
            account.consent(auto, semantic)
            st.session_state.pop("analysis_error", None)
            st.session_state["next_route"] = "Dashboard"
            st.rerun()


def table(field, model, note, rows, key):
    st.caption(note + " Dates use YYYY-MM-DD. Leave unknown cells blank.")
    df = pd.DataFrame(rows, columns=list(model.model_fields))
    config = {}
    for col, item in model.model_fields.items():
        if bool in getattr(item.annotation, "__args__", ()):
            df[col] = df[col].map({True: "Yes", False: "No"}).astype("string")
            config[col] = st.column_config.SelectboxColumn(col.title(), options=["Yes", "No"])
        else:
            df[col] = df[col].astype("string")
            config[col] = st.column_config.TextColumn(col.title())
    edited = st.data_editor(
        df, num_rows="dynamic", hide_index=True, column_config=config, key=key + field, alt=note
    )
    result = []
    for row in edited.to_dict("records"):
        values: dict = {k: str(v).strip() for k, v in row.items() if pd.notna(v) and str(v).strip()}
        if not values:
            continue
        if "year" in values and values["year"].isdigit():
            values["year"] = int(values["year"])
        if "currency" in values:
            values["currency"] = values["currency"].upper()
        result.append(values)
    return result


EXAMPLES = {
    "company_type": "Private limited, partnership…",
    "industry": "Software development",
    "country": "Pakistan",
    "established": "YYYY-MM-DD",
    "currency": "PKR",
    "last_financial_year": "2025",
    "branches": "Lahore, Karachi",
    "financial_resources": "2500000",
    "experience_years": "5",
    "expertise": "Web development, cloud services…",
}
TABS = ["Company", "Finances", "Legal & tax", "Projects", "Team", "Certificates", "Other"]
NOTES = [
    "Use your legal registration details. Enter a full date such as 2020-04-15, or leave the date blank.",
    "Use full amounts without commas. For 2.5 million PKR, enter 2500000 and choose PKR.",
    "Use Yes or No only for confirmed facts. Unknown leaves the question open for review.",
    "List projects you can support with records. Use separate rows for different contracts.",
    "Enter team size and specific capabilities you can demonstrate.",
    "Include licences and certifications relevant to the tenders you bid on.",
    "Use this section for facts that do not fit elsewhere.",
]


def optional_fields(data, key):
    # Keep all tabs in one form so switching sections never discards unsaved entries.
    tabs = st.tabs(TABS)
    for i, (tab, (title, fields)) in enumerate(zip(tabs, SECTIONS)):
        with tab:
            heading(title, NOTES[i])
            columns = st.columns(2)
            for j, field in enumerate(fields.split()):
                value = data.get(field)
                label = LABELS.get(field, field.replace("_", " ").capitalize())
                types = getattr(Profile.model_fields[field].annotation, "__args__", ())
                with columns[j % 2]:
                    if bool in types:
                        opts = [None, True, False]
                        value = st.selectbox(
                            label,
                            opts,
                            index=opts.index(value),
                            format_func=lambda x: {None: "Unknown", True: "Yes", False: "No"}[x],
                            key=key + field,
                        )
                    elif field == "bidder_type":
                        opts = [None, "single", "consortium", "joint venture"]
                        value = st.selectbox(
                            label,
                            opts,
                            index=opts.index(value),
                            format_func=lambda x: x.title() if x else "Unknown",
                            key=key + field,
                        )
                    else:
                        value = (
                            st.text_input(
                                label,
                                "" if value is None else str(value),
                                key=key + field,
                                placeholder=EXAMPLES.get(field),
                            ).strip()
                            or None
                        )
                        if value and field == "currency":
                            value = value.upper()
                        if (
                            value
                            and field
                            in {
                                "last_financial_year",
                                "experience_years",
                                "employees",
                                "engineers",
                                "technical_staff",
                            }
                            and value.isdecimal()
                        ):
                            value = int(value)
                    data[field] = value
            if i in TABLES:
                field, model, note = TABLES[i]
                data[field] = table(field, model, note, data.get(field, []), key)


def profile_help():
    with st.popover("Form kaise bharein?", icon=":material/translate:"):
        heading("Roman Urdu guide")
        st.markdown(
            "Sirf **Company name** likh kar **Save company profile** dabayein. "
            "Baqi details baad mein **Edit** se add kar sakte hain."
        )
        st.markdown(
            "- **Industry** mein apna kaam likhein, jaise Software development. "
            "**Company type** mein registration ki qisam, jaise Private limited.\n"
            "- **Establishment date** poori likhein, jaise 2020-04-15. "
            "Sirf saal yaad ho to khaali chhorein.\n"
            "- **Finances** mein currency alag likhein. Misal ke taur par "
            "25 lakh rupay ke liye PKR aur 2500000 likhein.\n"
            "- **Legal & tax** mein agar yaqeen nahi hai to Unknown rehne dein. "
            "No tab chunein jab tasdeeq ho."
        )
        st.caption("Yeh sirf misaalein hain. Apni company ke asli records istemal karein.")


def editor(service, saved):
    data = saved.profile.model_dump(mode="json") if saved else {}
    key = f"company_{saved.id}_{saved.version}_" if saved else "new_company_"
    with st.container(key="panel_profile"), st.form(key, border=False):
        heading(
            "Edit company" if saved else "Start with a name",
            "Only the company name is required. You can add the rest later.",
        )
        data["name"] = st.text_input(
            "Company name",
            value=data.get("name", ""),
            key=key + "name",
            placeholder="Your registered company name",
            max_chars=100,
        ).strip()
        with st.expander("Optional company details", expanded=bool(saved), icon=":material/tune:"):
            optional_fields(data, key)
        with st.container(horizontal=True, vertical_alignment="center"):
            save = st.form_submit_button(
                "Save company profile", type="primary", icon=":material/save:"
            )
            profile_help()
    if save:
        try:
            service.save(Profile.model_validate(data), saved)
            saved_redirect()
        except ValidationError as exc:
            for error in exc.errors()[:6]:
                loc = error["loc"]
                field = str(loc[0]) if loc else ""
                if not field:
                    st.error(str(error["msg"]).removeprefix("Value error, "))
                elif field == "name":
                    st.error("Enter a company name before saving.")
                elif field == "established":
                    st.error(
                        "Company → Establishment date needs a full date like 2020-04-15. Leave it blank if you only know the year."
                    )
                else:
                    section = next(
                        (
                            TABS[i]
                            for i, (_, fields) in enumerate(SECTIONS)
                            if field in fields.split() or i in TABLES and field == TABLES[i][0]
                        ),
                        "Company",
                    )
                    label = LABELS.get(field, field.replace("_", " ").capitalize())
                    if len(loc) > 1 and isinstance(loc[1], int):
                        label += f", row {loc[1] + 1}"
                        if len(loc) > 2:
                            label += f", {loc[2]}"
                    st.error(f"{section} → {label} — {error['msg']}")
        except ValueError as exc:
            st.error(str(exc))


def saved_redirect():
    st.session_state["next_route"] = "Dashboard"
    st.session_state.pop("analysis_error", None)
    st.session_state.pop("create_company", None)
    st.rerun()


def profile_page(account, saved):
    service = Companies(account)
    st.title("Company profile", anchor=False)
    st.caption("Saving a company makes it active. Switch between companies in the sidebar.")
    choices = (["View", "Edit"] if saved else []) + ["Create", "Import JSON"]
    mode = st.segmented_control(
        "Profile action",
        choices,
        label_visibility="collapsed",
        required=True,
        default="Create" if st.session_state.pop("create_company", False) else choices[0],
        key=f"profile_action_{saved.id if saved else 0}",
    )
    if mode == "Import JSON":
        st.caption(
            "Import a new profile or a Module 07 JSON. Existing profiles cannot be overwritten. "
            "Relative PSEB year slots stay attached to that template until you enter dated financial records."
        )
        upload = st.file_uploader("Company JSON", type=["json"], max_upload_size=1)
        if upload and st.button("Import company"):
            try:
                service.save(import_profile(upload.getvalue()))
                saved_redirect()
            except ValueError as exc:
                st.error(str(exc))
    elif mode in ("Create", "Edit"):
        editor(service, saved if mode == "Edit" else None)
    elif saved:
        profile = saved.profile
        with st.container(key="panel_profile_summary"):
            with st.container(horizontal=True, vertical_alignment="center"):
                plain(profile.name, "answer")
                st.badge(
                    f"Active · v{saved.version}", icon=":material/check_circle:", color="green"
                )
                st.space("stretch")
                st.download_button(
                    "Export profile JSON",
                    profile.model_dump_json(indent=2),
                    "company.json",
                    "application/json",
                    on_click="ignore",
                    icon=":material/download:",
                )
            st.progress(
                profile.completeness, text=f"{profile.completeness}% of profile fields populated"
            )
            st.caption("Choose Edit to add more facts. Leave anything you cannot confirm blank.")
        with st.expander("Saved company details", expanded=True):
            facts = profile.model_dump(mode="json", exclude_none=True)
            for i, (title, fields) in enumerate(SECTIONS):
                items = [
                    field
                    for field in fields.split()
                    if field in facts and facts[field] not in ("", [])
                ]
                rows = facts.get(TABLES[i][0], []) if i in TABLES else []
                if items or rows:
                    tag(title)
                    if items:
                        with st.grid(3, min_column_width=175) as grid:
                            for field in items:
                                value = facts[field]
                                label = LABELS.get(field, field.replace("_", " ").capitalize())
                                if isinstance(value, bool):
                                    value = "Yes" if value else "No"
                                with grid.cell():
                                    plain(label, "meta")
                                    plain(str(value))
                    if rows:
                        st.dataframe(pd.DataFrame(rows), hide_index=True, alt=title)
            if profile.completeness <= 2:
                st.caption(
                    "Only the company name is saved. Choose Edit to add facts for tender checks."
                )
        with st.expander("View profile JSON"):
            st.json(facts, expanded=1)
        if profile.reviewed:
            st.download_button(
                "Export original Module 07 profile",
                profile.reviewed.model_dump_json(indent=2),
                "pseb.json",
                "application/json",
                on_click="ignore",
            )
        heading(
            "Supporting documents",
            "Stored locally as private attachments. Uploading a file does not verify its contents.",
        )
        doc = st.file_uploader(
            "Supporting PDF", type=["pdf"], max_upload_size=10, key=f"attachment_{saved.id}"
        )
        if doc and st.button("Save attachment"):
            try:
                service.attach(saved.id, doc.name, doc.getvalue())
            except ValueError as exc:
                st.error(str(exc))
        for record in service.documents(saved.id):
            st.download_button(
                record["name"],
                lambda i=record["id"]: service.document(i),
                f"support-{record['id']}.pdf",
                "application/pdf",
                key=f"support_{record['id']}",
                on_click="ignore",
            )
