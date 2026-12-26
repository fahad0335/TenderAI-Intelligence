"""Read-only installation checks. Exercise migrations only in disposable storage."""

import importlib
import os
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REQUIRED = (
    "pyproject.toml", "uv.lock", ".streamlit/config.toml", "streamlit_app.py",
    "modules/m09_dashboard/run.py", "modules/m09_dashboard/dashboard.py",
    "modules/m09_dashboard/style.css", "modules/m09_dashboard/assets/metro-connectivity.pdf",
    "modules/m09_dashboard/assets/skyline.svg", "modules/m09_dashboard/assets/sample-cover.svg",
    "modules/m07_eligibility_engine/company.example.json",
)
IMPORTS = (
    "streamlit", "pymupdf", "numpy", "torch", "transformers", "sentence_transformers",
    "faiss", "google.genai", "dotenv", "pydantic", "pandas", "cryptography", "sqlite3",
    "modules.m09_dashboard.run", "modules.m09_dashboard.dashboard",
    "modules.m09c_dynamic_eligibility.eligibility_service",
    "modules.m09d_company_management.authentication",
)


def compatible(version):
    return tuple(version[:2]) == (3, 12)


def missing_files(root):
    return [item for item in REQUIRED if not (root / item).is_file()]


def storage_possible(path):
    # A preflight only. Permissions may still change before an actual write.
    path = Path(path)
    parent = next((p for p in path.parents if p.exists()), None)
    return bool(parent and parent.is_dir() and os.access(parent, os.W_OK)
                and (not path.exists() or path.is_file() and os.access(path, os.R_OK | os.W_OK)))


def check_database():
    from modules.m09d_company_management.database import Database, MIGRATIONS

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "test storage" / "check.db"
        for _ in range(2):
            with Database(path).transaction() as db:
                if db.execute("PRAGMA user_version").fetchone()[0] != len(MIGRATIONS):
                    raise RuntimeError("Unexpected schema version")
                db.execute("SELECT id FROM eligibility_reports LIMIT 1")
                if db.execute("PRAGMA foreign_key_check").fetchall():
                    raise RuntimeError("Invalid database relations")


def key_configured(root):
    from dotenv import dotenv_values

    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key and (root / ".env").is_file():
        values = dotenv_values(root / ".env", encoding="utf-8-sig", interpolate=False)
        key = (values.get("GEMINI_API_KEY") or "").strip()
    return key.lower() not in {"", "your_gemini_api_key_here", "changeme", "replace_me"}


def local_model(name):
    path = Path(name)
    if not path.is_dir():
        from huggingface_hub import snapshot_download

        path = Path(snapshot_download(name, local_files_only=True))
    if not (path / "config.json").is_file():
        raise FileNotFoundError("Encoder configuration unavailable")
    return path


def exercise_model(path):
    from modules.m03_embeddings.embeddings import load_model
    from modules.m09_dashboard import workspace

    sample = ROOT / "modules/m09_dashboard/assets/metro-connectivity.pdf"
    pdf = sample.read_bytes()
    chunks = workspace.prepare(workspace.extract_pdf(pdf))
    doc = workspace.index_document(sample.name, pdf, chunks, load_model(str(path)))
    for page, question in enumerate((
        "When is the submission deadline?", "How much bid security is required?",
        "What is the payment schedule?",
    ), 1):
        hit = doc.search(question)[0]
        if hit["page"] != page or not workspace.render_page(pdf, page, hit).startswith(b"\x89PNG"):
            raise ValueError("Unexpected sample result")


def run(require_model=False):
    failures = []

    def check(label, condition, optional=False):
        try:
            passed = bool(condition())
        except Exception as exc:
            # Dependency errors can contain paths, URLs or credentials.
            label += f" ({type(exc).__name__})"
            passed = False
        if not passed and not optional:
            failures.append(label)
        print("[OK]" if passed else "[WARN]" if optional else "[FAIL]", label, flush=True)

    check("Python 3.12", lambda: compatible(sys.version_info))
    missing = missing_files(ROOT)
    check("Required files and directories" + (" missing " + ", ".join(missing) if missing else ""), lambda: not missing)
    for item in ("pyproject.toml", ".streamlit/config.toml", "uv.lock"):
        check(item, lambda: tomllib.loads((ROOT / item).read_text("utf-8")))
    for name in IMPORTS:
        check("Import " + name, lambda: importlib.import_module(name))
    check("Database location", lambda: storage_possible(
        os.getenv("TENDERAI_DB") or ROOT / "data" / "tenderai.db"))
    check("Temporary SQLite initialization and reopen", lambda: check_database() is None)
    check("Gemini key detection (optional, no request)", lambda: key_configured(ROOT), True)
    check("Shared upload sample disabled", lambda: os.getenv("TENDERAI_SHARED_SAMPLE") != "1")

    def model():
        from modules.m03_embeddings.embeddings import MODEL

        path = local_model(os.getenv("TENDERAI_ENCODER", MODEL))
        if require_model:
            exercise_model(path)
        return True

    check("Offline sample search and preview" if require_model else
          "Local encoder configuration (use --model for inference)", model, not require_model)
    return not failures


if __name__ == "__main__":
    os.environ["HF_HUB_OFFLINE"] = "1"
    raise SystemExit(0 if run() else 1)
