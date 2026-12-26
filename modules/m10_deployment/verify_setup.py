"""Check the real Streamlit script, HTTP readiness and optional offline tests."""

import argparse
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

from .environment_check import ROOT, run


def smoke_test():
    from streamlit.testing.v1 import AppTest

    entry = ROOT / "streamlit_app.py"
    app = AppTest.from_file(str(entry), default_timeout=60).run()
    if app.exception or app.error or not app.file_uploader:
        raise RuntimeError("The guest upload page failed to render")

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    command = [
        sys.executable, "-m", "streamlit", "run", str(entry), "--server.headless=true",
        "--server.address=127.0.0.1", f"--server.port={port}", "--server.enableAgentApi=false",
        "--browser.gatherUsageStats=false",
    ]
    client = build_opener(ProxyHandler({}))
    with subprocess.Popen(command, cwd=ROOT, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL) as server:
        try:
            deadline = time.monotonic() + 45
            while server.poll() is None and time.monotonic() < deadline:
                try:
                    url = f"http://127.0.0.1:{port}/_stcore/health"
                    with client.open(url, timeout=2) as response:
                        if response.status == 200 and response.read().strip() == b"ok":
                            return
                except OSError:
                    pass
                time.sleep(0.25)
            raise RuntimeError("Streamlit health check failed")
        finally:
            if server.poll() is None:
                server.terminate()
                try:
                    server.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    server.kill()


def test_modules():
    # Some learning modules are namespace packages skipped by unittest discovery.
    return [".".join(p.relative_to(ROOT).with_suffix("").parts)
            for p in sorted((ROOT / "modules").rglob("test_*.py"))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", action="store_true", help="require offline sample retrieval")
    parser.add_argument("--tests", action="store_true", help="run all unittest modules")
    args = parser.parse_args()
    os.environ.update(HF_HUB_OFFLINE="1", STREAMLIT_BROWSER_GATHER_USAGE_STATS="false")
    if not run(args.model):
        return 1
    with tempfile.TemporaryDirectory() as temp:
        os.environ.update(TENDERAI_DB=str(Path(temp) / "smoke.db"),
                          GEMINI_API_KEY="", GOOGLE_API_KEY="")
        smoke_test()
        print("[OK] Streamlit guest screen and loopback health endpoint", flush=True)
        if args.tests:
            # The existing guide tests navigate a developer-only sidebar item.
            env = dict(os.environ, STREAMLIT_CLIENT_TOOLBAR_MODE="developer")
            return subprocess.call([sys.executable, "-m", "unittest", *test_modules()],
                                   cwd=ROOT, env=env)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
