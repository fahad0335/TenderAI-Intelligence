"""Small, escaped presentation helpers for Streamlit."""

import re
from base64 import b64encode
from html import escape
from pathlib import Path

import streamlit as st


def svg(body):
    return '<img alt="" src="data:image/svg+xml;base64,' + b64encode(body.encode()).decode() + '">'


MARK = """<svg width="38" height="38" viewBox="0 0 38 38" xmlns="http://www.w3.org/2000/svg">
<rect width="38" height="38" rx="11" fill="#007666"/>
<path d="M8 11L19 6l11 5-11 5z" fill="#dcfff2"/>
<path d="M8 16l11 5 11-5v4l-11 5-11-5z" fill="#8ce5c9"/>
<path d="M8 24l11 5 11-5v3l-11 5-11-5z" fill="#fff"/></svg>"""
WORDMARK = f"""<svg width="170" height="40" viewBox="0 0 170 40" xmlns="http://www.w3.org/2000/svg">
{MARK}<text x="48" y="28" font-family="Segoe UI, Arial, sans-serif" font-size="26" font-weight="700"
letter-spacing="-1" fill="#ffffff">Tender<tspan fill="#78ecd2">AI</tspan></text></svg>"""


ASSETS = Path(__file__).with_name("assets")
ART = svg((ASSETS / "skyline.svg").read_text(encoding="utf-8"))


def brand(route):
    st.html(
        f'<div class="breadcrumb"><span>Workspace</span><i aria-hidden="true">/</i>{escape(route)}</div>'
    )


def overview(company, profile_percent, tenders, reports):
    stats = [
        (tenders, "Tender analyzed" if tenders == 1 else "Tenders analyzed"),
        (reports, "Saved report" if reports == 1 else "Saved reports"),
        (f"{profile_percent}%", "Profile filled"),
    ]
    counts = "".join(f"<div><b>{value}</b><span>{label}</span></div>" for value, label in stats)
    st.html(
        f'<section class="hero overview"><div class="art">{ART}</div><div class="intro">'
        f'<div class="eyebrow">Company overview</div><h1>{escape(company)}</h1>'
        f'<div class="stats">{counts}</div></div></section>'
    )


def header(doc, *, dashboard=False, sample=False):
    if doc:
        with st.container(gap="xxsmall"):
            with st.container(horizontal=True, vertical_alignment="center", gap="xsmall"):
                plain(doc.filename, "answer")
                st.badge("Indexed", icon=":material/check_circle:", color="green")
                if sample:
                    st.badge("Fictional sample", icon=":material/science:", color="blue")
            plain(
                f"{len(doc.pages):,} pages  ·  {doc.chunk_count:,} chunks  ·  "
                f"{len(doc.engine.passages):,} searchable passages",
                "meta",
            )
        return
    title = "Your bid dashboard" if dashboard else "Review a tender"
    description = (
        "Set up your company, choose what to share and review tender requirements."
        if dashboard
        else "Find deadlines and bid requirements, then check the original PDF."
    )
    label = "Company workspace" if dashboard else "Tender intelligence"
    body = f"""<div class="eyebrow">{label}</div><h1>{title}</h1>
        <p>{description}</p>"""
    st.html(
        f'<section class="hero"><div class="art">{ART}</div><div class="intro">{body}</div></section>'
    )


def heading(title, subtitle=""):
    line = f"<p>{escape(subtitle)}</p>" if subtitle else ""
    st.html(f'<div class="section-title"><h2>{escape(title)}</h2>{line}</div>')


def tag(text):
    st.html(f'<div class="mini-tag">{escape(text)}</div>')


def plain(text, cls="body-text"):
    st.html(f'<div class="{cls}">{escape(text)}</div>')


def excerpt(hit, question):
    content = " ".join(hit["text"].split())
    stop = set(
        "that with what from there which when where does they this must should have were would could many".split()
    )
    terms = [w for w in re.findall(r"[a-z0-9]+", question.lower()) if w not in stop and len(w) >= 4]
    positions = [content.lower().find(t) for t in terms if t in content.lower()]
    start = 0
    if len(content) > 340 and positions:
        center = max(positions, key=lambda a: sum(abs(a - b) < 125 for b in positions))
        start = min(max(0, center - 115), max(0, len(content) - 320))
        if start:
            start = content.rfind(" ", 0, start) + 1
    end = (
        len(content)
        if len(content) - start <= 340
        else content.rfind(" ", start + 235, start + 336)
    )
    end = end if end > start else min(start + 335, len(content))
    fragment = ("… " if start else "") + content[start:end] + (" …" if end < len(content) else "")
    if terms:
        parts = re.split(
            r"(\b(?:" + "|".join(map(re.escape, terms)) + r")\b)", fragment, flags=re.I
        )
        return "".join(
            f"<mark>{escape(w)}</mark>" if i % 2 else escape(w) for i, w in enumerate(parts)
        )
    return escape(fragment)


def badge(status):
    color = {"PASS": "pass", "REVIEW": "review", "FAIL": "fail"}.get(status, "na")
    return f'<span class="chip {color}">{escape(status)}</span>'
