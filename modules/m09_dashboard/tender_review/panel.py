"""Streamlit view for confirmed clauses from one document, bidder and lot."""

import json
from html import escape

import streamlit as st
from modules.m09_dashboard.design import badge, heading, plain, tag

from .rules import (
    DOCUMENT,
    METHODS,
    PENDING,
    SCORES,
    amounts,
    assess,
    report,
    suggestions,
)

STATE = "other_tender_review"


def new_review(doc, rev):
    items, found = suggestions(doc.pages)
    return dict(
        doc=doc,
        items=items,
        suggested=len(items),
        omitted=found - len(items),
        company="My company",
        scope="",
        rows={},
        selected=0,
        rev=rev,
        edits=0,
    )


def choose(i):
    state = st.session_state[STATE]
    state["selected"] = i
    state["edits"] += 1


def forget(i):
    st.session_state[STATE]["rows"].pop(i, None)
    choose(i)


def reset():
    old = st.session_state[STATE]
    st.session_state[STATE] = new_review(old["doc"], old["rev"] + 1)


def manual(doc, state, key):
    with st.expander("Add a clause from any page", expanded=not state["items"]):
        number = st.selectbox("PDF page", list(doc.pages), key=key + "source")
        with st.container(height=205):
            plain(doc.pages[number] or "No selectable text here.", "page-text")
        with st.form(key + "paste"):
            label = st.text_input("Short requirement name", max_chars=100)
            quote = st.text_area("Copy exact wording from the page above", max_chars=1500)
            add = st.form_submit_button("Add clause")
        if add:
            try:
                row = assess(doc.pages, dict(page=number, title=label, quote=quote))
            except ValueError as err:
                st.error(str(err))
                return
            item = {k: row[k] for k in ("page", "title", "quote")}
            if item not in state["items"]:
                state["items"].append(item)
            choose(state["items"].index(item))
            st.rerun()


def editor(doc, state, key):
    items, rows = state["items"], state["rows"]
    heading(
        "Tender requirements", "Select a suggested clause or add the wording from another page."
    )
    if state["omitted"]:
        st.caption(
            f"Showing the first 80 suggestions. {state['omitted']} other matches are outside the list."
        )
    if not items:
        st.info("No common English requirement terms found. Add a clause below to start.")
        manual(doc, state, key)
        return

    def label(i):
        row = rows.get(i, items[i])
        suffix = " · " + row["status"] if "status" in row else ""
        return f"{i + 1:02}   ·   Page {row['page']}   ·   {row['title']}{suffix}"

    active = st.selectbox(
        "Choose a clause",
        list(range(len(items))),
        index=state["selected"],
        format_func=label,
        key=key + "pick" + str(state["edits"]),
    )
    state["selected"] = active
    meta = items[active]
    current = rows.get(active, meta)
    page = meta["page"]
    tag(f"Evidence  ·  PDF page {page}")
    plain(meta["quote"], "quote")
    if SCORES.search(meta["quote"]):
        st.warning(
            "This excerpt may describe scoring or a preference. Check whether it is mandatory."
        )
    with st.expander("Read full page"):
        with st.container(height=260):
            plain(doc.pages[page], "page-text")
    w = f"{key}q{state['edits']}_{active}_"
    data = dict(meta)
    data["title"] = st.text_input("Requirement", current["title"], key=w + "title", max_chars=100)
    nums = amounts(meta["quote"])
    options = [PENDING, DOCUMENT] + (list(METHODS) if nums else [])
    method = current.get("method", PENDING)
    data["method"] = method = st.selectbox(
        "Comparison", options, index=options.index(method), key=w + "op"
    )
    if method == DOCUMENT:
        facts = ["Unknown", "Yes", "No"]
        data["fact"] = st.selectbox(
            "Does the company meet this condition?",
            facts,
            index=facts.index(current.get("fact", "Unknown")),
            key=w + "fact",
        )
    elif method in METHODS:
        target = list(nums).index(current["target"]) if "target" in current else None
        data["target"] = st.selectbox(
            "Threshold in this quote",
            list(nums),
            index=target,
            placeholder="Choose the relevant number",
            key=w + "target",
        )
        data["unit"] = st.text_input(
            "Unit and period",
            current.get("unit", ""),
            max_chars=120,
            placeholder="e.g. PKR for the last financial year",
            key=w + "unit",
        )
        data["actual"] = st.text_input(
            "Company value in the same units",
            current.get("actual", ""),
            placeholder="Leave blank if unknown",
            key=w + "actual",
            max_chars=40,
        )
        st.caption("Use full amounts. For 5 million enter 5000000. For 2% enter 2.")
    else:
        st.caption(
            "Choose a comparison for a confirmed requirement. Leave unclear terms for review."
        )
    if method != PENDING:
        data["confirmed"] = st.checkbox(
            "I checked the wording, lot, period and applicability.",
            key=w + "confirm" + str(options.index(method)),
        )
    a, b = st.columns([1.4, 1])
    with a:
        save = st.button(
            "Update check" if active in rows else "Save check",
            type="primary",
            key=w + "save",
            width="stretch",
        )
    with b:
        if active in rows:
            st.button("Remove", on_click=forget, args=(active,), key=w + "remove", width="stretch")
    if save:
        if not state["company"].strip():
            st.error("Enter a company name first.")
        else:
            try:
                rows[active] = assess(doc.pages, data)
            except ValueError as err:
                st.error(str(err))
            else:
                choose(active)
                st.rerun()
    manual(doc, state, key)


def results(doc, state, key):
    rows = state["rows"]
    heading("Company comparison", "Enter the bidder and lot before saving the first check.")
    a, b = st.columns([1.3, 1])
    with a:
        state["company"] = st.text_input(
            "Company name",
            state["company"],
            key=key + "company",
            max_chars=100,
            disabled=bool(rows),
        )
    with b:
        state["scope"] = st.text_input(
            "Lot or scope",
            state["scope"],
            key=key + "scope",
            max_chars=90,
            placeholder="Optional",
            disabled=bool(rows),
        )
    n = state["suggested"]
    left = sum(i not in rows for i in range(n))
    record = report(
        doc.filename,
        state["company"],
        state["scope"],
        doc.pages,
        list(rows.values()),
        left,
        state["omitted"],
    )
    summary = "".join(f"<div><b>{v}</b>{badge(k)}</div>" for k, v in record["counts"].items())
    st.html(f'<div class="summary-grid">{summary}<div><b>{left}</b>{badge("OPEN")}</div></div>')
    st.caption(
        "Open counts untouched suggestions. Results cover saved checks only. Verify the original PDF and evidence before bidding."
    )
    if not rows:
        st.info("Save a check to compare a company value or record a missing document.")
    else:
        st.download_button(
            "Download comparison",
            json.dumps(record, ensure_ascii=False, indent=2),
            "tender_comparison.json",
            "application/json",
            type="primary",
            on_click="ignore",
            key=key + "export",
            icon=":material/download:",
        )
        tag("Saved checks")
        for i, row in reversed(list(rows.items())):
            st.html(
                f'<div class="bychip">{badge(row["status"])} <span>{escape(row["title"])} · Page {row["page"]}</span></div>'
            )
            plain(row["reason"])
            with st.expander(f"Evidence and edit · {i + 1:02}"):
                plain(row["quote"], "quote")
                st.button("Edit check", key=key + f"edit{i}", on_click=choose, args=(i,))
        with st.expander("Change company or start over"):
            st.caption(
                "Download the current report first. Starting over clears all checks for this PDF."
            )
            st.button("Clear review", key=key + "reset", on_click=reset)


def show(doc):
    state = st.session_state.get(STATE)
    if state is None or state["doc"] is not doc:
        state = new_review(doc, state["rev"] + 1 if state else 0)
        st.session_state[STATE] = state
    key = f"review_{st.session_state.get('workspace_id', 0)}_{state['rev']}_"
    tag("Document review  ·  Local comparison")
    st.caption(
        "Suggested clauses may be incomplete. Skip optional or scoring items. Confirm each mandatory rule against this tender."
    )
    a, b = st.columns([1.12, 1], gap="medium")
    # Resolve profile edits before processing a Save click in the other column.
    with b, st.container(key="panel_comparison"):
        results(doc, state, key)
    with a, st.container(key="panel_conditions"):
        editor(doc, state, key)
