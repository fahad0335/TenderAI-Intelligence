"""Run at the TenderAI root with uv run python -m modules.m09_dashboard.run"""

import os
import sqlite3
import sys
from pathlib import Path
from typing import Any

import streamlit as st

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from modules.m03_embeddings.embeddings import MODEL, load_model
from modules.m09_dashboard import workspace as backend
from modules.m09_dashboard.design import ASSETS, brand, excerpt, header, heading, plain, tag
from modules.m09_dashboard.pipeline_ui import CHECK, TOOLS
from modules.m09_dashboard.screening import screening
from modules.m09c_dynamic_eligibility.requirement_extractor import local_ocr
from modules.m09d_company_management import navigation
from modules.m09d_company_management.database import AccessDenied

S = st.session_state
ENV_KEY = os.getenv("GEMINI_API_KEY", "").strip()
METHODS = {"Hybrid · RRF": "rrf", "Semantic · FAISS": "faiss", "Keyword · BM25": "bm25"}


@st.cache_resource(show_spinner=False)
def encoder(model_id):
    # Share weights only. Documents and company data are per session.
    return load_model(model_id)


def reset():
    next_session = S.get("workspace_id", 0) + 1
    token = S.get("auth")
    session_key = S.get(session_field("session_key"))
    S.clear()
    S["workspace_id"] = next_session
    if token:
        S.update(auth=token, route="Tender Upload")
        if session_key:
            S[session_field("session_key")] = session_key


def session_field(name):
    return f"{name}_{S.get('workspace_id', 0)}"


def connection():
    return ENV_KEY or S.get(session_field("session_key"), "").strip()


def top_bar(loaded, route):
    with st.container(horizontal=True, vertical_alignment="center", key="topbar", gap="xsmall"):
        with st.container(width="content"):
            brand(route)
        st.space("stretch")
        if not S.get("auth"):
            signing_in = route == "Login / Register"
            st.button(
                "Back to upload" if signing_in else "Login / Register",
                key="account_entry",
                icon=":material/arrow_back:" if signing_in else ":material/login:",
                type="secondary" if signing_in else "primary",
                size="large",
                on_click=navigation.go,
                args=("Tender Upload" if signing_in else "Login / Register",),
            )
        elif route != "Dashboard":
            st.button(
                "Dashboard",
                icon=":material/dashboard:",
                on_click=navigation.go,
                args=("Dashboard",),
            )
        with st.popover(
            "Gemini" if not connection() else "Gemini configured",
            icon=":material/key:" if not connection() else ":material/check_circle:",
        ):
            heading("Gemini settings")
            if ENV_KEY:
                st.success("API key loaded from the server environment.")
            else:
                st.text_input(
                    "Session API key",
                    type="password",
                    key=session_field("session_key"),
                    placeholder="Paste your own key",
                )
                st.caption("For a private local session only. Press Enter to apply.")
            st.caption(
                "Ask Gemini sends your question and up to three passages to Google. Automatic screening sends tender text only after opt-in. Usage charges may apply."
            )
            st.caption(
                "Search and manual screening work without a key. Automatic screening can also use the local .env key."
            )
        if loaded:
            st.button(
                "Change PDF",
                icon=":material/swap_horiz:",
                on_click=reset,
                help="End this workspace and clear its results and forms.",
            )


def open_document(filename, pdf):
    with st.spinner("Step 1 of 2 · Reading pages and preparing text…"):
        pages = backend.extract_pdf(pdf) if pdf is not None else backend.read_local()
        pages, recovered = local_ocr(pdf, pages)
        prepared = backend.prepare(pages)
    with st.spinner(
        "Step 2 of 2 · Building the search indexes. The first model load may take a moment…"
    ):
        model = encoder(os.getenv("TENDERAI_ENCODER", MODEL))
        S["doc"] = backend.index_document(filename, pdf, prepared, model)
        S["doc"].ocr_pages = recovered


def start(automatic):
    header(None)
    guest = not S.get("auth")
    open_sample = False
    a, b = st.columns([1.3, 1], gap="medium")
    with a, st.container(key="panel_upload", height="stretch"):
        heading(
            "Upload your tender",
            f"Choose a PDF up to {backend.MAX_MB} MB and {backend.MAX_PAGES} pages.",
        )
        data = st.file_uploader(
            "Tender PDF",
            type=["pdf"],
            max_upload_size=backend.MAX_MB,
            key=session_field("pdf_file"),
            label_visibility="collapsed",
        )
        if data is None:
            st.space("stretch")
        if automatic:
            st.warning(
                "Automatic screening is on. Choosing a PDF sends readable text to Gemini. Charges may apply."
            )
        else:
            st.caption(":material/lock:  Search runs locally. No Gemini key required.")
        open_file = False
        if data is not None:
            open_file = st.button(
                "Open workspace",
                type="primary",
                size="large",
                width="stretch",
                icon=":material/arrow_forward:",
                icon_position="right",
            )
        elif not guest:
            st.caption("The workspace opens automatically when you choose a PDF.")
        open_local = False
        if backend.SAMPLE.is_file() and os.getenv("TENDERAI_SHARED_SAMPLE", "0") == "1":
            open_local = st.button(
                "Use last local extraction",
                icon=":material/history:",
                width="stretch",
                help="Read uploads/tender_pages.json from Module 01.",
            )
            st.caption(
                "The local extraction opens in text view. Upload the PDF to see original pages."
            )
    with b, st.container(key="panel_steps", height="stretch"):
        if guest:
            heading("Try a sample", "Explore a fictional tender before uploading your own.")
            st.image(str(ASSETS / "sample-cover.svg"), width="stretch", alt="")
            with st.container(horizontal=True, vertical_alignment="center"):
                st.markdown("**Campus network upgrade**")
                st.badge("3 pages", color="green")
            st.space("stretch")
            open_sample = st.button(
                "Open sample tender", width="stretch", icon=":material/play_circle:", size="large"
            )
        else:
            heading("What to check first")
            for title, detail, icon in [
                ("Submission", "Closing time, bid format and security", "event"),
                ("Eligibility", "Required experience, licences and tax records", "fact_check"),
                ("Delivery", "Milestones, payment terms and penalties", "local_shipping"),
            ]:
                with st.container(gap="xxsmall"):
                    st.markdown(f":primary[:material/{icon}:]  **{title}**")
                    st.caption(detail)
    with st.container(horizontal=True, vertical_alignment="center", key="resources"):
        st.link_button(
            "Open sample PSEB tender",
            "https://techdestination.com/wp-content/uploads/2025/09/Final-RFP-.pdf",
            icon=":material/open_in_new:",
            type="tertiary",
        )
    if data is not None and S.get("auth"):
        open_file = True
    if open_file or open_local or open_sample:
        try:
            if open_sample and guest:
                open_document(
                    "Campus network upgrade.pdf", (ASSETS / "metro-connectivity.pdf").read_bytes()
                )
                S["sample_open"] = True
            elif open_file and data is not None:
                open_document(data.name, data.getvalue())
            elif open_local:
                open_document("Module 01 extraction", None)
            else:
                return
            navigation.retry()
            S["next_route"] = "Document workspace"
            st.rerun()
        except backend.Problem as exc:
            st.error(str(exc))
        except Exception:
            st.error(
                "Could not build the index. Check the PDF, Module 02 setup and MiniLM model access. Try a smaller document."
            )


def focus(view, hit):
    S["focus_" + view] = hit
    S["page_" + view] = hit["page"]


def viewer(doc, view):
    key = "page_" + view
    if key not in S:
        S[key] = (S.get("focus_" + view) or {}).get("page", 1)
    with st.container(key="panel_viewer"):
        with st.container(horizontal=True, vertical_alignment="center", gap="xsmall"):
            with st.container(width="content"):
                heading("Source page")
            st.space("stretch")
            for delta, direction, icon in [
                (-1, "Previous", "chevron_left"),
                (1, "Next", "chevron_right"),
            ]:
                target = S[key] + delta
                st.button(
                    direction,
                    icon=f":material/{icon}:",
                    key=f"{view}_turn_{delta}",
                    icon_position="right" if delta > 0 else "left",
                    size="small",
                    disabled=target not in doc.pages,
                    on_click=S.update,
                    args=({key: target},),
                )
        number = st.selectbox(
            "Source page number",
            list(doc.pages),
            key=key,
            format_func=lambda p: f"Page {p} of {len(doc.pages)}",
            label_visibility="collapsed",
        )
        hit = S.get("focus_" + view)
        if hit and hit["page"] != number:
            hit = None
        if hit:
            tag(
                f"Selected passage · Chunk {hit['chunk_id']} · Words {hit['start_word']}–{hit['end_word']}"
            )
        rendered = False
        if doc.pdf:
            try:
                preview = backend.render_page(doc.pdf, number, hit)
                st.image(preview, width="stretch", alt=f"Tender page {number}")
                rendered = True
            except Exception:
                st.caption("Original preview unavailable. Use the extracted text below.")
        if rendered:
            with st.expander("Extracted text"):
                plain(doc.pages[number] or "No selectable text on this page.", "page-text")
        else:
            with st.container(height=570):
                plain(doc.pages[number] or "No selectable text on this page.", "page-text")


def use_example(question):
    S["search_input"] = question
    S["submit_example"] = True


def clear_search():
    S.pop("search_result", None)
    S.pop("focus_search", None)
    S["search_input"] = ""


def search_panel(doc):
    previous: dict[str, Any] | None = S.get("search_result")
    if "search_input" not in S:
        S["search_input"] = previous["q"] if previous else ""
    with st.container(key="panel_search"):
        heading(
            "Find a clause", "Hybrid search checks both the wording and the meaning of your query."
        )
        with st.form("search_form", border=False):
            q = st.text_input(
                "Search query",
                key="search_input",
                placeholder="Enter a phrase or question in English",
                icon=":material/search:",
                max_chars=700,
                label_visibility="collapsed",
            )
            a, b, c = st.columns([1.7, 1.05, 1.05], vertical_alignment="bottom")
            with a:
                method = st.selectbox(
                    "Search method",
                    list(METHODS),
                    help="Hybrid combines the two rankings. Use Semantic for similar wording or Keyword for an exact term.",
                    key="method",
                    index=list(METHODS).index(previous["method"]) if previous else 0,
                )
            with b:
                k = st.selectbox(
                    "Results",
                    [3, 5, 10],
                    key="count",
                    index=[3, 5, 10].index(previous["k"]) if previous else 0,
                )
            with c:
                go = st.form_submit_button(
                    "Search", width="stretch", type="primary", icon=":material/search:"
                )
    example = S.pop("submit_example", False)
    if go or example:
        previous = None
        S.pop("search_result", None)
        S.pop("focus_search", None)
        try:
            with st.spinner("Ranking passages…"):
                hits = doc.search(q, METHODS[method], k)
            previous = dict(q=q.strip(), method=method, k=k, hits=hits)
            S["search_result"] = previous
            if hits:
                focus("search", hits[0])
        except backend.Problem as exc:
            st.warning(str(exc))
    if previous is None:
        with st.container(key="panel_suggest"):
            tag("Try a question")
            questions = (
                [
                    "What is the mandatory minimum turnover for eligibility?",
                    "How much bid security is required for Lot 2 hardware?",
                    "What is the maximum age allowed for the affidavit about blacklisting?",
                ]
                if doc.supported
                else [
                    "What documents must the bidder submit?",
                    "What is the deadline for submitting bids?",
                    "What are the delivery and payment terms?",
                ]
            )
            if S.get("sample_open"):
                questions = [
                    "When is the submission deadline?",
                    "How much bid security is required?",
                    "What is the payment schedule?",
                ]
            with st.container(key="suggestions"):
                for i, text in enumerate(questions):
                    st.button(
                        text,
                        key=f"suggest{i}",
                        icon=":material/north_east:",
                        width="stretch",
                        on_click=use_example,
                        args=(text,),
                    )
        return
    results = previous["hits"]
    with st.container(horizontal=True, vertical_alignment="center"):
        plain(f"{len(results)} results · {previous['method']} · {previous['q']}", "meta")
        st.space("stretch")
        st.button("Clear search", type="tertiary", icon=":material/close:", on_click=clear_search)
    if not results:
        st.info("No matching terms. Try a different phrase or Hybrid mode.")
    for i, hit in enumerate(results, 1):
        selected = (S.get("focus_search") or {}).get("passage_id") == hit["passage_id"]
        selected = selected and S.get("page_search", hit["page"]) == hit["page"]
        state = "active" if selected else "other"
        with st.container(key=f"hit_{state}_{i}"):
            with st.container(horizontal=True, vertical_alignment="center"):
                st.html(
                    f'<div class="bychip"><span class="rank">{i:02}</span> Page {hit["page"]} · Chunk {hit["chunk_id"]}</div>'
                )
                st.space("stretch")
                st.button(
                    "View page",
                    type="primary" if selected else "secondary",
                    key=f"source_{i}",
                    icon=":material/description:",
                    on_click=focus,
                    args=("search", hit),
                )
            st.html('<div class="body-text">' + excerpt(hit, previous["q"]) + "</div>")
            with st.expander("Full passage and ranking"):
                plain(hit["text"], "page-text")
                st.caption(
                    f"FAISS rank {hit.get('faiss_rank', '—')} · BM25 rank {hit.get('bm25_rank', '—')} · "
                    f"{METHODS[previous['method']].upper()} score {hit['score']:.6f}"
                )
                st.caption(
                    "Ranks show each method’s top 30. Scores indicate ordering, not confidence percentages."
                )


def response(turn, index):
    plain(turn["q"], "answer")
    reply, hits = turn["reply"], turn["hits"]
    status = reply["status"]
    if status == "insufficient":
        st.info(
            "The retrieved passages do not provide enough evidence. Try a more specific question."
        )
    elif status == "review":
        st.warning("The reply did not pass the format or citation check. Read the passages below.")
    elif status == "conflict":
        st.warning(
            "Gemini flagged a possible conflict. Check the terms and their scope in the original PDF."
        )
    for i, claim in enumerate(reply["claims"]):
        plain(claim["statement"])
        plain(claim["quote"], "quote")
        source = hits[int(claim["source_id"][1:]) - 1]
        st.button(
            f"Page {claim['page']} · Chunk {claim['chunk_id']}",
            key=f"qa_cite_{index}_{i}",
            icon=":material/description:",
            on_click=focus,
            args=("qa", source),
        )
    with st.expander("Passages sent to Gemini"):
        for n, h in enumerate(hits, 1):
            st.button(
                f"S{n} · Page {h['page']} · Chunk {h['chunk_id']}",
                key=f"qa_hit_{index}_{n}",
                on_click=focus,
                args=("qa", h),
            )
            plain(h["text"], "page-text")
    st.caption(
        "Verify important terms in the PDF. Quote and number checks can miss errors in meaning."
    )


def qa_panel(doc):
    from modules.m06_rag_pipeline.gemini import DEFAULT_MODEL

    key = connection()
    with st.container(key="panel_qa"):
        heading(
            "Ask Gemini", "Each question uses the top three hybrid passages from this document."
        )
        if not key:
            st.info(
                "Open Gemini at the top of the page to add a session key, or start the app with GEMINI_API_KEY set."
            )
        with st.form("gemini", border=False):
            q = st.text_area(
                "Question in English",
                placeholder="What supporting documents are mandatory?",
                height=94,
                max_chars=700,
            )
            st.caption(
                "Sending shares your question and up to three passages with Google Gemini. Each question stands alone."
            )
            submit = st.form_submit_button(
                "Ask Gemini",
                type="primary",
                disabled=not key,
                icon=":material/auto_awesome:",
                width="stretch",
            )
    history = S.setdefault("qa_history", [])
    if submit:
        try:
            with st.spinner("Finding evidence and verifying Gemini’s citations…"):
                hits = doc.search(q, "rrf", 3)
                result = backend.ask_gemini(key, q.strip(), hits, DEFAULT_MODEL)
            history.insert(0, {"q": q.strip(), "hits": hits, "reply": result})
            del history[8:]
            if hits:
                first = result["claims"][0]["source_id"] if result["claims"] else "S1"
                focus("qa", hits[int(first[1:]) - 1])
        except backend.Problem as exc:
            st.error(str(exc))
    if history:
        with st.container(key="panel_answer"):
            tag("Latest completed question")
            response(history[0], 0)
        for i, turn in enumerate(history[1:], 1):
            with st.expander(f"Earlier question {len(history) - i}"):
                response(turn, i)
    else:
        with st.container(key="panel_hint"):
            heading(
                "How to verify a reply",
                "Compare the quoted evidence with the source page. If the evidence is incomplete, inspect the retrieved passages.",
            )


def main():
    st.set_page_config(
        page_title="TenderAI · Document workspace",
        page_icon=":material/description:",
        layout="wide",
        initial_sidebar_state="auto",
    )
    st.html(HERE / "style.css")
    if "next_route" in S:
        S["route"] = S.pop("next_route")
    account, saved, route = navigation.sidebar()
    navigation.restore_document(account, open_document)
    doc = S.get("doc")
    top_bar(doc is not None, route)
    handled, report = navigation.page(account, saved, route, doc, connection())
    if handled:
        return
    if doc is None:
        start(bool(saved and account.preferences()["automatic"]))
    else:
        header(doc, sample=S.get("sample_open", False))
        if doc.empty:
            st.warning(
                f"No selectable text on {len(doc.empty)} page(s). Review pages {', '.join(map(str, doc.empty[:20]))}"
                + (" and others." if len(doc.empty) > 20 else ".")
            )
        requested = S.pop("requested_tool", None)
        if requested in TOOLS:
            S["tools"] = TOOLS[requested]
        search, qa, eligibility = st.tabs(
            list(TOOLS.values()),
            key="tools",
            default=TOOLS[CHECK] if report else None,
            on_change="rerun",
        )
        if search.open:
            with search:
                left, right = st.columns([1.25, 1], gap="medium")
                with left:
                    search_panel(doc)
                with right:
                    viewer(doc, "search")
        elif qa.open:
            with qa:
                left, right = st.columns([1.25, 1], gap="medium")
                with left:
                    qa_panel(doc)
                with right:
                    viewer(doc, "qa")
        elif eligibility.open:
            with eligibility:
                navigation.eligibility(doc, saved, report, screening)
    st.html(
        '<div class="foot">Verify amounts, deadlines and eligibility conditions against the original tender.</div>'
    )


if __name__ == "__main__":
    try:
        main()
    except AccessDenied:
        navigation.expired()
    except sqlite3.Error:
        st.error("Private storage is unavailable. Check local access and retry.")
