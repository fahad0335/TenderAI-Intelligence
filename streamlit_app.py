"""Streamlit hosting entry point. Reuse the complete Module 09 script."""

import runpy
from pathlib import Path

if __name__ == "__main__":
    dashboard = Path(__file__).resolve().parent / "modules/m09_dashboard/dashboard.py"
    runpy.run_path(str(dashboard), run_name="__main__")
