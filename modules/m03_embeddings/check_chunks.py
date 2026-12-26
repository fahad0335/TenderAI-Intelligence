"""Check the alignment of Module 2 passages against the numbered PDF text."""
import json
from pathlib import Path

UPLOADS = Path(__file__).resolve().parents[2] / "uploads"


def load_chunks(folder=UPLOADS):
    def read(name):
        return json.loads((folder / name).read_text(encoding="utf-8-sig"))

    pages = read("tender_pages.json")
    chunks = read("chunks.json")
    if not isinstance(pages, list) or not isinstance(chunks, list) or not chunks:
        raise ValueError("Expected page and chunk lists with at least one chunk.")

    source, covered = {}, {}
    for n, page in enumerate(pages, 1):
        if page["page"] != n or not isinstance(page["text"], str):
            raise ValueError(f"Review the source at page {n}.")
        source[n] = page["text"].split()
        covered[n] = set()

    seen = set()
    inferred = 0
    for chunk in chunks:
        cid, page, start = chunk["chunk_id"], chunk["page"], chunk["start_word"]
        if any(type(x) is not int or x < 1 for x in (cid, page, start)):
            raise ValueError("Chunk, page and start_word must be positive integers.")
        if cid in seen or page not in source:
            raise ValueError(f"Duplicate ID or unknown page in chunk {cid}.")
        seen.add(cid)
        words = chunk["text"].split()
        end = start + len(words) - 1
        if not words or words != source[page][start - 1:end]:
            raise ValueError(f"Chunk {cid} does not match page {page}. Rerun Module 2.")
        if "end_word" not in chunk:
            inferred += 1
            chunk["end_word"] = end  # In memory only. The original file stays unchanged.
        if chunk["end_word"] != end:
            raise ValueError(f"Wrong end_word in chunk {cid}.")
        covered[page].update(range(start, end + 1))

    gaps = [p for p, words in source.items() if len(covered[p]) != len(words)]
    if gaps:
        raise ValueError(f"Uncovered words on pages {gaps}. Check Module 2.")
    blank = [p for p in source if not source[p]]
    print(f"Pages: {len(pages)} | Chunks: {len(chunks)} | Calculated end_word: {inferred}")
    print(f"All extracted words covered. Empty source pages: {blank}")
    return chunks


if __name__ == "__main__":
    try:
        load_chunks()
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise SystemExit(f"Check failed: {exc}")
