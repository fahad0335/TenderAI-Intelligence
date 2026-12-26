"""Run from the project root with uv run python -m modules.m09_dashboard.start"""

import subprocess
import sys
from pathlib import Path


def main():
    entry = Path(__file__).resolve().with_name("dashboard.py")
    command = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        str(entry),
        "--server.address",
        "localhost",
        "--theme.base",
        "light",
        "--theme.primaryColor",
        "#007568",
        "--browser.gatherUsageStats",
        "false",
    ]
    try:
        return subprocess.call(command, cwd=entry.parents[2])
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
