"""Account navigation and rerun-safe handoff to the existing document workspace."""

from datetime import date

import streamlit as st

from modules.m09_dashboard.design import MARK, WORDMARK, header, heading, overview, plain
from modules.m09_dashboard.pipeline_ui import pipeline_page
from modules.m09c_dynamic_eligibility.eligibility_service import analyze
from modules.m09c_dynamic_eligibility.report_ui import (
    history_page,
    report_time,
    show_report,
)
from modules.m09c_dynamic_eligibility.requirement_extractor import (
    Limits,
    Unavailable,
    fingerprint,
)

from .authentication import logout
from .company_service import Companies
from .database import AccessDenied, Account, Database
from .profile_ui import profile_page, settings, sign_in
from .report_history import Busy, History

ROUTE_ICONS = {
    "Dashboard": "dashboard",
    "Company Profile": "business",
    "Tender Upload": "upload_file",
    "Document workspace": "description",
    "Report History": "history",
    "Settings": "settings",
    "AI pipeline": "account_tree",
    "Login / Register": "login",
}


def go(route):
    st.session_state.route = route


def create():
    st.session_state.create_company = True
    go("Company Profile")


def sidebar():
    s = st.session_state
    account = saved = None
    st.logo(WORDMARK, icon_image=MARK, size=38, icon_size=32)
    with st.sidebar:
        if s.get("auth"):
            account = Account(Database(), s.auth)
            prefs = account.preferences()
            service = Companies(account)
            companies = service.list()
            saved = service.get()
            if saved:
                names = {c["id"]: c["name"] for c in companies}
                active = st.selectbox(
                    "Active company",
                    list(names),
                    format_func=lambda cid: names[cid],
                    index=list(names).index(saved.id),
                    key=f"active_{saved.id}",
                )
                if active != saved.id:
                    service.select(active)
                    retry()
                    s["next_route"] = "Dashboard"
                    st.rerun()
            routes = ["Dashboard", "Company Profile", "Tender Upload", "Report History", "Settings"]
        else:
            routes = ["Tender Upload", "Login / Register"]
        if "doc" in s:
            routes.insert(routes.index("Tender Upload") + 1, "Document workspace")
        # Keep the technical walkthrough available only for developer sessions.
        if st.get_option("client.toolbarMode") == "developer":
            routes.append("AI pipeline")
        if s.get("route") not in routes:
            s.route = routes[0]
        st.html('<div class="nav-label">Workspace</div>')
        route = st.radio(
            "Navigation",
            routes,
            key="route",
            label_visibility="collapsed",
            format_func=lambda name: f":material/{ROUTE_ICONS[name]}:  {name}",
            width="stretch",
        )
        st.divider(gap="small")
        if account:
            st.html('<div class="nav-label">Account</div>')
            plain(prefs["email"], "account-name")
            if route != "Dashboard":
                st.caption(
                    ":material/check_circle:  Automatic screening on"
                    if prefs["automatic"]
                    else ":material/pause_circle:  Automatic screening off"
                )
            if st.button("Logout", icon=":material/logout:", width="stretch"):
                logout(account.database, s)
                st.rerun()
        else:
            st.markdown(":material/person_outline:  **Guest mode**")
            st.caption(
                "Sign in before uploading to save reports and check your company’s eligibility."
            )
            if route != "Login / Register":
                st.button(
                    "Sign in or register",
                    key="guest_account",
                    icon=":material/arrow_forward:",
                    icon_position="right",
                    on_click=go,
                    args=("Login / Register",),
                    width="stretch",
                )
    return account, saved, route


def retry():
    for key in ("analysis_state", "analysis_error", "report_id"):
        st.session_state.pop(key, None)


def automatic(account, saved, doc, key):
    s = st.session_state
    prefs = account.preferences()
    if saved and s.get("review_owner") != saved.id:
        for name in ("other_tender_review", "company", "profile_origin", "check_filter"):
            s.pop(name, None)
        s["review_owner"] = saved.id
        s["profile_rev"] = s.get("profile_rev", 0) + 1
    if not saved or not doc or not doc.pdf or not prefs["automatic"]:
        retry()
        return None
    limits = Limits.configured()
    identity = (
        fingerprint(doc.pdf),
        saved.id,
        saved.version,
        date.today(),
        limits,
        prefs["semantic"],
        bool(key),
    )
    if s.get("analysis_state") != identity:
        retry()
        if not key:
            from modules.m06_rag_pipeline.gemini import GeminiKeyError, load_api_key

            try:
                key = load_api_key()
            except GeminiKeyError:
                key = ""
        with st.status("Automatic eligibility analysis", expanded=True) as status:
            batch_line = None

            def update(message):
                nonlocal batch_line
                if message.startswith(
                    ("Extracting mandatory conditions", "Using saved extraction")
                ):
                    if batch_line is None:
                        batch_line = status.empty()
                    batch_line.write(message)
                else:
                    status.write(message)
                status.update(label=message)

            try:
                report = analyze(account, doc, key, limits=limits, progress=update)
                s.report_id = report["id"]
                s.analysis_state = identity
                label = (
                    "Assessment saved"
                    if report["coverage"]["complete"]
                    else "Incomplete assessment saved"
                )
                status.update(
                    label=label,
                    state="complete" if report["coverage"]["complete"] else "error",
                    expanded=False,
                )
            except (Unavailable, Busy) as exc:
                s.analysis_error = str(exc)
                s.analysis_state = identity
                status.update(label="Assessment paused", state="error")
            except AccessDenied:
                raise
            except Exception:
                s.analysis_error = "Processing stopped. Check the document, stored profile and local configuration."
                s.analysis_state = identity
                status.update(label="Assessment paused", state="error")
    if s.get("analysis_error"):
        st.warning(s.analysis_error)
        st.button("Retry assessment", on_click=retry, icon=":material/refresh:", type="primary")
    if s.get("report_id"):
        report = History(account).get(s.report_id, saved.id)
        if report["coverage"]["failed_batches"] or report["coverage"].get("retry_semantic"):
            st.warning(
                "Incomplete or uncertain analysis. See coverage details in Eligibility Analysis."
            )
            st.button("Retry uncached work", on_click=retry)
        return report
    return None


def restore_document(account, open_pdf):
    """Reopen a private document after restart, through the same upload and indexing path."""
    s = st.session_state
    if account and "reopen" in s:
        tid = s.pop("reopen")
        filename, data = History(account).original(tid)
        try:
            open_pdf(filename, data)
        except Exception:
            st.error("Unable to index this saved PDF. Check the model and document availability.")
            return
        retry()
        s["next_route"] = "Dashboard"
        st.rerun()


def onboarding(account, saved):
    if not saved:
        st.info("Please create your company profile to enable automatic eligibility analysis.")
        st.button("Create Company Profile", on_click=create, type="primary")
    elif not account.preferences()["automatic"]:
        st.info("Enable automatic processing in Settings to assess uploaded tenders with Gemini.")
        st.button("Review privacy settings", on_click=go, args=("Settings",))


def dashboard(account, saved, doc, report):
    records = History(account).list(saved.id) if saved else []
    auto = account.preferences()["automatic"]
    if report:
        with st.container(horizontal=True, vertical_alignment="center"):
            st.button(
                "Open tender",
                icon=":material/description:",
                on_click=go,
                args=("Document workspace",),
            )
            st.button(
                "Report history", icon=":material/history:", on_click=go, args=("Report History",)
            )
        show_report(report, doc=doc)
        return

    if records:
        overview(
            saved.profile.name,
            saved.profile.completeness,
            len({r["tender_id"] for r in records}),
            len(records),
        )
        with st.container(
            horizontal=True, key="dashboard_actions", vertical_alignment="center", gap="xsmall"
        ):
            st.button(
                "Open tender" if doc else "Upload tender",
                type="primary",
                icon=":material/description:" if doc else ":material/upload_file:",
                on_click=go,
                args=("Document workspace" if doc else "Tender Upload",),
            )
            st.button(
                "View profile", icon=":material/business:", on_click=go, args=("Company Profile",)
            )
            st.space("stretch")
            st.badge(
                "AI screening on" if auto else "AI screening off",
                icon=":material/check_circle:" if auto else ":material/pause_circle:",
                color="green" if auto else "gray",
            )
            st.button(
                "Review privacy settings", icon=":material/tune:", on_click=go, args=("Settings",)
            )
        if doc:
            plain(doc.filename, "meta")
        recent_assessments(records)
        return

    if doc:
        st.title("Dashboard", anchor=False)
    else:
        header(None, dashboard=True)
    with st.grid(3, min_column_width=210, key="onboarding"):
        with st.card("Company profile", icon=":material/business:"):
            if saved:
                plain(saved.profile.name, "answer")
                st.progress(
                    saved.profile.completeness,
                    text=f"{saved.profile.completeness}% of fields filled",
                )
                st.space("stretch")
                st.button("View profile", on_click=go, args=("Company Profile",), width="stretch")
            else:
                st.badge("Start here", icon=":material/business:", color="green")
                st.caption("Only your company name is required. Add details when you have them.")
                st.space("stretch")
                st.button(
                    "Create Company Profile", on_click=create, type="primary", width="stretch"
                )
        with st.card("AI screening", icon=":material/auto_awesome:"):
            if auto:
                st.badge("Enabled", color="green", icon=":material/check:")
                st.caption("Gemini processes readable tender text. Charges may apply.")
            else:
                st.badge("Off", icon=":material/pause_circle:", color="gray")
                st.caption(
                    "Optional. Choose whether Gemini can read your tender and check eligibility."
                )
            st.space("stretch")
            st.button(
                "Review privacy settings",
                on_click=go,
                args=("Settings",),
                width="stretch",
                type="primary" if saved and not auto else "secondary",
            )
        with st.card("Tender workspace", icon=":material/description:"):
            if doc:
                plain(doc.filename)
                st.caption(f"{len(doc.pages)} pages · Search ready")
            else:
                st.badge("Local search", icon=":material/search:", color="blue")
                st.caption("Open a PDF to find a clause and check the original source page.")
            st.space("stretch")
            st.button(
                "Open tender" if doc else "Upload tender",
                type="primary" if (saved and auto) or doc else "secondary",
                icon=":material/description:" if doc else ":material/upload_file:",
                on_click=go,
                args=("Document workspace" if doc else "Tender Upload",),
                width="stretch",
            )


def recent_assessments(records):
    with st.container(key="panel_recent"):
        with st.container(horizontal=True, vertical_alignment="center"):
            with st.container(width="content"):
                heading("Recent assessments")
            st.space("stretch")
            st.button(
                "All reports",
                on_click=go,
                args=("Report History",),
                type="tertiary",
                icon=":material/arrow_forward:",
                icon_position="right",
            )
        for i, row in enumerate(records[:3]):
            st.divider(gap="xxsmall")
            with st.container(horizontal=True, vertical_alignment="center", key=f"record_{i}"):
                with st.container(gap="xxsmall"):
                    plain(row["title"], "answer")
                    st.caption(f"{report_time(row['created_at'])}  ·  Profile v{row['version']}")
                st.button(
                    "View report" if i else "View latest report",
                    key=f"recent_{row['id']}",
                    icon=":material/description:",
                    on_click=open_report,
                    args=(row["id"],),
                )


def open_report(report_id):
    st.session_state["open_report_id"] = report_id
    go("Report History")


def page(account, saved, route, doc, key):
    if route == "AI pipeline":
        pipeline_page(doc, account, saved, go)
        return True, None
    if route == "Login / Register":
        sign_in()
        return True, None
    report = None
    if account:
        if route == "Settings":
            settings(account)
            return True, None
        if route == "Company Profile":
            profile_page(account, saved)
            return True, None
        if route == "Report History":
            history_page(account)
            return True, None
        report = automatic(account, saved, doc, key)
        if route == "Dashboard":
            dashboard(account, saved, doc, report)
            return True, report
        onboarding(account, saved)
    if route == "Tender Upload" and doc:
        st.info("A tender is open. Use Change PDF to clear it before uploading another document.")
        st.button("Return to workspace", on_click=go, args=("Document workspace",))
        return True, report
    return False, report


def eligibility(doc, saved, report, screening):
    if report:
        show_report(report, doc=doc)
    elif not doc.pdf:
        st.info(
            "Upload the PDF for automatic analysis. Local extraction is available for search and the original checks."
        )
    elif not saved:
        st.caption("Sign in and save a company for automatic analysis.")
    if doc.supported:
        heading("Reviewed PSEB template", "Separate historical exercise • 19 checks")
        if saved and saved.profile.reviewed and st.session_state.get("company") is None:
            st.session_state.company = saved.profile.reviewed.model_dump()
            st.session_state.profile_rev = st.session_state.get("profile_rev", 0) + 1
            st.session_state.profile_origin = "file"
        screening(doc)
    else:
        with st.expander(
            "Optional manual review • Module 09B", expanded=not report, on_change="rerun"
        ) as extra:
            if extra.open:
                screening(doc)


def expired():
    st.session_state.clear()
    st.warning("Session expired or record unavailable. Sign in again.")
    st.button("Return to login", on_click=go, args=("Login / Register",))
