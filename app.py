from pathlib import Path
import re
import streamlit as st
from src.ingestion import read_pdf
from src.retrieval import baseline, search
from src.eligibility import compare_years

st.set_page_config(page_title="TenderAI")
st.title("TenderAI")
st.caption("Local keyword baseline · Verify every match against the original tender.")
file = st.file_uploader("Choose a text PDF (up to 10 MB)", type="pdf")
if file is None:
    st.info("Showing a fictional two-page tender.")
    pages = Path(__file__).with_name("examples").joinpath("baseline.txt").read_text(encoding="utf-8").split("---PAGE---")
else:
    try:
        pages = read_pdf(file.getvalue())
    except ValueError as exc:
        st.error(str(exc))
        st.stop()
    if any(not p.strip() for p in pages):
        st.warning("Some pages have no readable text. Check those pages manually.")
for field, hits in baseline(pages).items():
    st.subheader(field)
    for hit in hits:
        st.text(f"Page {hit['page']} | {hit['quote']}")
    if not hits:
        st.caption("No keyword match. Review manually.")
st.subheader("Experience check")
with st.form("years"):
    minimum = st.number_input("Minimum years confirmed in tender", min_value=0, value=None)
    years = st.number_input("Company experience in years", min_value=0, value=None)
    if st.form_submit_button("Compare"):
        st.write(compare_years(minimum, years))
st.caption("This checks only the entered experience requirement.")
term = st.text_input("Find an exact phrase")
if term.strip():
    matches = list(search(pages, re.escape(term.strip())))
    st.write(f"{len(matches)} matching lines")
    for hit in matches[:25]:
        st.text(f"Page {hit['page']} | {hit['quote']}")
