"""Read-only guide to the active session. Opening this page never starts an assessment."""

import streamlit as st

from modules.m06_rag_pipeline.gemini import DEFAULT_MODEL

from .design import heading, plain, tag

SEARCH = "Hybrid search"
QA = "Gemini Q&A"
CHECK = "Eligibility Analysis"
TOOLS = {
    SEARCH: ":material/search: Hybrid search",
    QA: ":material/auto_awesome: Gemini Q&A",
    CHECK: ":material/fact_check: Eligibility Analysis",
}

# Only static labels go into the diagram. Tender and company text stay out of Mermaid.
FLOWS = {
    SEARCH: """
        A[Question] --> B[Meaning · FAISS]
        A --> C[Keywords · BM25]
        B --> D[Combine ranks]
        C --> D
        D --> E[Source pages]
    """,
    QA: """
        A[Question] --> B[Hybrid search]
        B --> C[Up to 3 passages]
        C --> D[Gemini]:::remote
        D --> E[Citation checks]
    """,
    CHECK: """
        A[Text batches] --> B[Gemini]:::remote
        B --> C[Check quotes]
        C --> D[Compare facts]
        F[Company profile] --> D
        D --> E[Report by lot]
    """,
}
STEPS = {
    SEARCH: [
        (
            "Find similar wording",
            "MiniLM represents meaning as numbers. FAISS retrieves passages close to your question.",
        ),
        (
            "Match exact terms",
            "BM25 scores words from your query. Try a licence name, a tender code or a specific clause.",
        ),
        (
            "Combine the results",
            "Reciprocal rank fusion (RRF) combines both rankings. Open a result to check the original page.",
        ),
    ],
    QA: [
        (
            "Retrieve evidence",
            "Search runs locally first. Only the three highest-ranked passages are eligible for this request.",
        ),
        (
            "Ask a question",
            "When you press Ask Gemini, Google receives your question and those passages. Usage charges may apply.",
        ),
        (
            "Verify the answer",
            "TenderAI checks quotes, numbers and page references. Read the original wording before relying on an answer.",
        ),
    ],
    CHECK: [
        (
            "Extract requirements",
            "With consent, Gemini reads batches across the tender. Previously processed batches can be reused.",
        ),
        (
            "Check the evidence",
            "TenderAI verifies quoted text and page numbers. Missing facts or unclear requirements need review.",
        ),
        (
            "Compare by lot",
            "Local checks compare amounts, dates and declarations. Optional AI matching can share selected technical facts. Reports are saved locally.",
        ),
    ],
}
URDU = {
    SEARCH: "Apna sawal English mein likhein. TenderAI milte julte alfaaz aur matlab dono se relevant pages dhoondta hai. Original page par shart parhein.",
    QA: "Sawal aur zyada se zyada teen relevant passages Gemini ko jate hain. Jawab ke saath diya gaya page khol kar tasdeeq karein.",
    CHECK: "Company ka naam save karein. Settings mein ijazat dene par Gemini tender ki shartein nikalta hai. TenderAI unhein company ki maloomat se milata hai. Jahan saboot kam ho, wahan Review dekhein.",
}


def open_tool(tool):
    st.session_state["requested_tool"] = tool
    st.session_state["route"] = "Document workspace"


def pipeline_page(doc, account, saved, go):
    st.title("AI pipeline", anchor=False)
    st.caption("Choose a tool to see what stays on this computer and what can go to Gemini.")
    with st.container(key="panel_preparation"):
        with st.container(horizontal=True, vertical_alignment="center"):
            heading("Document preparation")
            st.badge("Local processing", icon=":material/computer:", color="green")
        if doc:
            plain(doc.filename, "answer")
            with st.grid(4, min_column_width=140):
                for name, value in [
                    ("Pages with text", f"{len(doc.pages) - len(doc.empty)} / {len(doc.pages)}"),
                    ("Text chunks", doc.chunk_count),
                    ("Indexed passages", len(doc.engine.passages)),
                    ("Vector dimensions", doc.engine.index.d),
                ]:
                    st.metric(name, str(value), border=True, height="stretch")
            if doc.empty:
                st.warning("Some pages have no readable text. Check the original PDF.")
        else:
            st.caption("Open a tender to see its page, chunk and index counts here.")
        with st.container(horizontal=True, vertical_alignment="center", gap="xsmall"):
            st.badge("Original page numbers", icon=":material/description:", color="gray")
            st.badge("Up to 150 words per chunk", icon=":material/segment:", color="gray")
            st.badge("25 words of overlap", icon=":material/content_copy:", color="gray")
            st.badge("2 local indexes", icon=":material/database:", color="gray")
        st.caption(
            "Each chunk stays linked to its page. The overlap keeps context when a clause spans two chunks."
        )
    tool = (
        st.segmented_control(
            "Explore a workflow",
            list(TOOLS),
            required=True,
            default=SEARCH,
            key="pipeline_tool",
            format_func=TOOLS.__getitem__,
            width="stretch",
            size="large",
        )
        or SEARCH
    )
    with st.container(key="panel_pipeline"):
        tag(
            {
                SEARCH: "On this computer",
                QA: "Only when you send a question",
                CHECK: "When automatic screening is enabled",
            }[tool]
        )
        st.mermaid_chart(
            "flowchart LR\n"
            + FLOWS[tool]
            + "\nclassDef default fill:#155463,stroke:#367e88,color:#ffffff,rx:9,ry:9"
            + "\nclassDef remote fill:#804508,stroke:#ba7418,color:#ffffff,rx:9,ry:9"
            + "\nlinkStyle default stroke:#668592,stroke-width:2px",
            alt=" → ".join(step[0] for step in STEPS[tool]),
        )
        with st.grid(3, min_column_width=205, gap="medium") as grid:
            for n, (title, explanation) in enumerate(STEPS[tool], 1):
                with grid.cell():
                    st.markdown(f"**:primary[0{n}]　{title}**")
                    st.caption(explanation)
        if tool != SEARCH:
            st.caption(f"Model · {DEFAULT_MODEL}　·　Google API charges may apply.")
        with st.expander("Roman Urdu mein samjhein", icon=":material/translate:"):
            st.write(URDU[tool])
    if tool == CHECK and not account:
        st.button("Sign in or register", on_click=go, args=("Login / Register",), type="primary")
    elif tool == CHECK and not saved:
        st.button("Create Company Profile", on_click=go, args=("Company Profile",), type="primary")
    elif tool == CHECK and not account.preferences()["automatic"]:
        st.button("Review privacy settings", on_click=go, args=("Settings",), type="primary")
    elif not doc:
        st.button(
            "Upload tender",
            on_click=go,
            args=("Tender Upload",),
            type="primary",
            icon=":material/upload_file:",
        )
    elif tool == CHECK and not doc.pdf:
        st.info("Choose Change PDF and upload the original tender for automatic screening.")
    else:
        st.button(
            "Open " + tool,
            on_click=open_tool,
            args=(tool,),
            type="primary",
            icon=":material/arrow_forward:",
            icon_position="right",
        )
