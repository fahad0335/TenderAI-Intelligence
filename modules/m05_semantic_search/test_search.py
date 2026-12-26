"""Small reproducible retrieval exercise using fictional data in a temporary folder."""
import argparse
import json
import tempfile
from pathlib import Path

from modules.m03_embeddings.check_chunks import load_chunks
from modules.m03_embeddings.embeddings import MODEL, embed_chunks, load_model, token_count
from modules.m04_vector_database.vector_index import build_index
from modules.m05_semantic_search.search import retrieve

TEXTS = [
    "Tender for staff training and supply of computing hardware.",
    "Financial requirements. A bidder shall show a minimum annual turnover of Rs 40 million for the last financial year, supported by an audited statement.",
    "The deadline for submission of proposals is 21 May at 10:30 local time.",
    "For software support the vendor must operate a helpline in Islamabad.",
    "The bid security for the hardware lot is PKR 300,000 by bank draft.",
    "The proposed trainers will provide hands-on laboratory workshops.",
    "A-51/2025/HW-GPU15  " * 150,
    "",
    "Payment is due thirty days after a successful inspection and delivery. " * 38,
]
QUESTIONS = [
    ("What is the minimum annual turnover required from a bidder?", 2),
    ("When is the deadline for submitting the bid?", 3),
    ("How much is the bid security for hardware?", 5),
]


def sample_chunks(folder):
    pages, chunks = [], []
    for page, text in enumerate(TEXTS, 1):
        pages.append(dict(page=page, text=text))
        words = text.split()
        for start in range(0, len(words), 125):
            chunks.append(dict(page=page, chunk_id=len(chunks) + 1,
                               start_word=start + 1, text=" ".join(words[start:start + 150])))
            if start + 150 >= len(words):
                break
    for name, data in [("tender_pages.json", pages), ("chunks.json", chunks)]:
        (folder / name).write_text(json.dumps(data), encoding="utf-8")
    return load_chunks(folder)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=MODEL)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        chunks = sample_chunks(Path(temp))
    model = load_model(args.model)
    passages, vectors = embed_chunks(model, chunks)
    assert all(token_count(model, part["text"]) <= model.max_seq_length for part in passages)
    for chunk in chunks:
        parts = [p for p in passages if p["chunk_id"] == chunk["chunk_id"]]
        assert " ".join(p["text"] for p in parts).split() == chunk["text"].split()
    index = build_index(vectors)
    hits = 0
    for question, answer_page in QUESTIONS:
        first = retrieve(question, model, index, passages)[0]
        print(question, "| Expected page", answer_page, "| Retrieved", first["page"])
        hits += first["page"] == answer_page
    print(f"Fictional sample: {hits}/{len(QUESTIONS)} correct first pages")
    if hits != len(QUESTIONS):
        raise SystemExit("Review the sample ranking.")


if __name__ == "__main__":
    main()
