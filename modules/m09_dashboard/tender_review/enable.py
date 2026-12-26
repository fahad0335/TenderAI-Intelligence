"""Connect only the unsupported-tender branch of Module 09, with a reversible backup."""

import argparse
import os
import tempfile
from pathlib import Path

OLD = """    if not doc.supported:
        with st.container(key="panel_unsupported"):
            tag("Manual review required")
            heading(
                "No matching eligibility template",
                "The 19 checks belong to the September 2025 PSEB Phase-I tender. This file does not match all required pages and clause markers.",
            )
            st.info(
                "Use Hybrid search to find mandatory requirements, or ask Gemini to quote them. Add reviewed rules before screening another tender."
            )
        return
"""
NEW = """    if not doc.supported:
        from modules.m09_dashboard.tender_review.panel import show

        return show(doc)
"""
TARGET = Path(__file__).resolve().parents[1] / "screening.py"


def enable(path=TARGET, undo=False):
    raw = path.read_bytes()
    eol = b"\r\n" if b"\r\n" in raw else b"\n"
    old, new = (s.encode("utf-8").replace(b"\n", eol) for s in (OLD, NEW))
    if undo:
        old, new = new, old
    if raw.count(new) == 1 and old not in raw:
        return "Already in the requested state."
    if raw.count(old) != 1 or new in raw:
        raise ValueError(
            "Your screening.py has a different eligibility branch. No files changed. See GUIDE.md."
        )
    updated = raw.replace(old, new, 1)
    compile(updated, str(path), "exec")
    if not undo:
        backup = path.with_name("screening.py.before_review.bak")
        if not backup.exists():
            with backup.open("xb") as f:
                f.write(raw)
        elif backup.read_bytes() != raw:
            raise ValueError("A different backup exists. No files changed.")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(updated)
        saved = Path(tmp.name)
    try:
        if path.read_bytes() != raw:
            raise ValueError("The file changed while enabling this feature. Please retry.")
        os.replace(saved, path)
    finally:
        saved.unlink(missing_ok=True)
    return "Original fallback restored." if undo else "Enabled assisted review for other PDFs."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--undo", action="store_true")
    try:
        print(enable(undo=parser.parse_args().undo))
    except (OSError, ValueError, SyntaxError) as error:
        raise SystemExit(str(error)) from None
