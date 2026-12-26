"""Document pipeline. Uploaded PDF bytes, index and profile stay in one Streamlit session."""

import json
import threading
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from modules.m02_text_preparation.prepare_text import prepare_pages
from modules.m03_embeddings.embeddings import embed_chunks
from modules.m04_vector_database.vector_index import build_index
from modules.m07_eligibility_engine.company import Company
from modules.m07_eligibility_engine.engine import evaluate
from modules.m07_eligibility_engine.rules import ANCHORS, check_sources
from modules.m08b_hybrid_search.hybrid import HybridSearch

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "uploads" / "tender_pages.json"
DEMO = ROOT / "modules/m07_eligibility_engine/company.example.json"
MB = 1024 * 1024
MAX_MB, MAX_PAGES, MAX_WORDS, MAX_CHARS = 25, 250, 90_000, 900_000
PDF_LOCK = threading.RLock()
MODEL_LOCK = threading.RLock()


class Problem(ValueError):
    """Messages safe to display in the browser."""


def extract_pdf(data):
    if len(data) > MAX_MB * MB:
        raise Problem("Choose a PDF of 25 MB or less.")
    if b"%PDF-" not in data[:1024]:
        raise Problem("Choose a valid PDF file.")
    rows = []
    try:
        with PDF_LOCK, pymupdf.open(stream=data, filetype="pdf") as pdf:
            if pdf.needs_pass:
                raise Problem("This PDF is locked. Upload an unlocked copy you are allowed to use.")
            if not 1 <= len(pdf) <= MAX_PAGES:
                raise Problem("Choose a document with 1 to 250 pages.")
            total = 0
            for n, page in enumerate(pdf, 1):
                text = page.get_text("text")
                total += len(text)
                if total > MAX_CHARS:
                    raise Problem("Too much text for this local demo. Try a smaller document.")
                rows.append({"page": n, "text": text})
    except Problem:
        raise
    except Exception:
        raise Problem("The PDF could not be read. Try another export.") from None
    return rows


def read_local(path=SAMPLE):
    if path.stat().st_size > 8 * MB:
        raise Problem("Module 01 JSON is too large. Upload a PDF instead.")
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError:
        raise Problem("Invalid Module 01 file. Upload a PDF instead.") from None


def prepare(pages):
    if not isinstance(pages, list) or not 1 <= len(pages) <= MAX_PAGES:
        raise Problem("Expected between 1 and 250 numbered pages.")
    try:
        words = sum(len(p["text"].split()) for p in pages)
        chars = sum(len(p["text"]) for p in pages)
    except (TypeError, KeyError, AttributeError):
        raise Problem("Invalid page records. Run Module 01 again.") from None
    if not words:
        raise Problem(
            "No selectable text found. Use OCR on this scan, then upload the searchable PDF."
        )
    if words > MAX_WORDS or chars > MAX_CHARS:
        raise Problem("This demo supports up to 90,000 words and 900,000 characters.")
    try:
        clean, chunks = prepare_pages(pages, size=150, overlap=25)
    except (ValueError, TypeError, AttributeError):
        raise Problem("Check page numbering or text in the original document.") from None
    for c in chunks:
        c.setdefault("end_word", c["start_word"] + len(c["text"].split()) - 1)
    empty = [p["page"] for p in clean if not p["text"].strip()]
    by_page = {p["page"]: p["text"] for p in clean}
    supported = False
    # This rule template belongs to the 71-page PSEB example only.
    if len(clean) == 71 and not empty:
        try:
            supported = check_sources(by_page) == set(ANCHORS)
        except ValueError:
            pass
    return by_page, chunks, empty, supported


@dataclass
class Workspace:
    filename: str
    pdf: bytes | None
    pages: dict
    chunk_count: int
    empty: list
    supported: bool
    engine: HybridSearch

    def search(self, query, method="rrf", k=3):
        if not query.strip():
            raise Problem("Enter a question or a search phrase.")
        if method not in ("rrf", "bm25", "faiss"):
            raise Problem("Choose a supported search method.")
        try:
            with MODEL_LOCK:
                return self.engine.search(query.strip(), k=k)[method]
        except ValueError:
            raise Problem("Try a shorter question in English.") from None

    def screen(self, profile):
        if not self.supported:
            raise Problem("No reviewed eligibility template matches this document.")
        return evaluate(Company.model_validate(profile), self.pages)


def index_document(filename, data, prepared, encoder):
    pages, chunks, empty, supported = prepared
    with MODEL_LOCK:
        passages, vectors = embed_chunks(encoder, chunks)
        engine = HybridSearch(encoder, build_index(vectors), passages)
    return Workspace(filename, data, pages, len(chunks), empty, supported, engine)


def render_page(data, number, hit=None):
    """Mark only exact word spans on a temporary copy of the selected PDF page."""
    with PDF_LOCK, pymupdf.open(stream=data, filetype="pdf") as pdf:
        page = pdf[number - 1]
        if page.rect.is_empty:
            raise Problem("Page preview unavailable.")
        if hit and hit["page"] == number:
            words = page.get_text("words")[hit["start_word"] - 1 : hit["end_word"]]
            if [w[4] for w in words] == hit["text"].split():
                lines = {}
                for w in words:
                    key = (w[5], w[6])
                    rect = pymupdf.Rect(w[:4])
                    lines[key] = (lines[key] | rect) if key in lines else rect
                for rect in lines.values():
                    page.draw_rect(
                        rect, color=None, fill=(1, 0.79, 0.16), fill_opacity=0.31, overlay=True
                    )
        zoom = min(1350 / page.rect.width, 1800 / page.rect.height, 3.0)
        return page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False).tobytes("png")


def read_profile(data):
    if len(data) > 128 * 1024:
        raise Problem("Company JSON must be 128 KB or smaller.")
    try:
        obj = Company.model_validate_json(data.decode("utf-8-sig")).model_dump()
    except (UnicodeError, ValueError):
        raise Problem("Use a valid Module 07 company JSON with three yearly records.") from None
    nums = [obj["projects_3y"], obj["projects_5y"], obj["security_pkr"]]
    nums += [y["turnover_pkr"] for y in obj["years"] if y]
    if any(n is not None and n > 2**53 - 1 for n in nums):
        raise Problem("A number is too large for this browser form.")
    return obj


def ask_gemini(key, question, hits, model_name):
    """Use Module 08B's evidence pipeline without prompting in the terminal."""
    from google import genai
    from google.genai import types

    from modules.m08b_hybrid_search.answers import generate_answer

    if not key.strip():
        raise Problem("Configure Gemini before sending a question.")
    try:
        config = types.HttpOptions(timeout=60_000, retry_options=types.HttpRetryOptions(attempts=1))
        with genai.Client(api_key=key.strip(), vertexai=False, http_options=config) as client:
            return generate_answer(client, model_name, question, hits[:3])
    except Exception as exc:
        hints = {
            400: "Check your key, model ID or input.",
            401: "Gemini could not authenticate this key.",
            403: "Check this Gemini project's model access.",
            404: "This Gemini model is unavailable. Check the model ID in Module 06.",
            429: "Gemini quota or rate limit reached. Wait before trying again.",
        }
        raise Problem(
            hints.get(
                getattr(exc, "code", None),
                "Gemini did not complete the request. Check your connection or try Hybrid search.",
            )
        ) from None
