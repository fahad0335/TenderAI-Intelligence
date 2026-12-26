import json
import re
from pathlib import Path

CHUNK_SIZE = 150
OVERLAP = 25


def clean_text(text):
    text = "\n".join(line.rstrip() for line in text.splitlines())
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def prepare_pages(pages, size=CHUNK_SIZE, overlap=OVERLAP):
    """Return cleaned pages and overlapping chunks without reading or writing files."""
    if not pages:
        raise ValueError("No pages found")
    if not 0 <= overlap < size:
        raise ValueError("Overlap must be non-negative and smaller than the chunk size")

    cleaned = []
    chunks = []
    for number, page in enumerate(pages, start=1):
        if page.get("page") != number:
            raise ValueError(f"Invalid page number at position {number}")
        if not isinstance(page.get("text"), str):
            raise ValueError(f"Page {number} must contain text")

        text = clean_text(page["text"])
        cleaned.append({"page": number, "text": text})
        if not text:
            continue

        words = re.findall(r"\S+\s*", text)
        for start in range(0, len(words), size - overlap):
            end = min(start + size, len(words))
            chunks.append({
                "chunk_id": len(chunks) + 1,
                "page": number,
                "start_word": start + 1,
                "end_word": end,
                "text": "".join(words[start:end]).strip()
            })
            if end == len(words):
                break

    return cleaned, chunks


def main(folder=Path("uploads")):
    pages = json.loads((folder / "tender_pages.json").read_text(encoding="utf-8"))
    cleaned, chunks = prepare_pages(pages)

    for name, records in [("chunks.json", chunks), ("cleaned_pages.json", cleaned)]:
        with (folder / name).open("w", encoding="utf-8") as file:
            json.dump(records, file, ensure_ascii=False, indent=2)

    empty_pages = [p["page"] for p in cleaned if not p["text"]]
    keyword_pages = [p["page"] for p in cleaned if "turnover" in p["text"].casefold()]
    print("Total Pages:", len(cleaned))
    print("Total Chunks:", len(chunks))
    print("Empty Pages:", empty_pages)
    print("Turnover pages:", keyword_pages)
    print("Chunk Size:", CHUNK_SIZE)
    print("Overlap:", OVERLAP)


if __name__ == "__main__":
    main()
