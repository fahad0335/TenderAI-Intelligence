"""Run from the project root with uv run python -m modules.m05_semantic_search.search"""
import argparse
import json
from modules.m03_embeddings.check_chunks import UPLOADS, load_chunks
from modules.m03_embeddings.embeddings import MODEL, load_model, token_count, encode, embed_chunks
from modules.m04_vector_database.vector_index import build_index, save_outputs

EXAMPLE = "What is the minimum annual turnover required from a bidder?"


def retrieve(question, model, index, passages, k=3):
    question = question.strip()
    if not question or k < 1:
        raise ValueError("Enter a nonempty question and a positive result count.")
    if token_count(model, question) > model.max_seq_length:
        raise ValueError("Please shorten your question.")
    query = encode(model, [question])
    scores, positions = index.search(query, min(k, index.ntotal))
    return [dict(passages[i], score=float(score))
            for score, i in zip(scores[0], positions[0]) if i >= 0]


def show(question, results, folder):
    print("\nQuestion:", question)
    for rank, hit in enumerate(results, 1):
        print(f"\n{rank}. Page {hit['page']} | Chunk {hit['chunk_id']} | "
              f"Words {hit['start_word']}-{hit['end_word']} | Cosine {hit['score']:.3f}")
        print(hit["text"])
    (folder / "last_search.json").write_text(
        json.dumps({"question": question, "results": results}, indent=2,
                   ensure_ascii=False), encoding="utf-8")
    print("\nCheck the cited pages before relying on any requirement.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ask", help="Run one question and exit.")
    parser.add_argument("--model", default=MODEL, help="Model ID or trusted local folder.")
    args = parser.parse_args()
    chunks = load_chunks()
    print("Loading the embedding model on CPU. First run may download model files.")
    model = load_model(args.model)
    passages, vectors = embed_chunks(model, chunks)
    index = build_index(vectors)
    folder = UPLOADS / "retrieval"
    save_outputs(folder, index, vectors, passages)

    question = EXAMPLE if args.ask is None else args.ask
    while True:
        try:
            results = retrieve(question, model, index, passages)
            show(question, results, folder)
        except ValueError as exc:
            if args.ask is not None:
                raise
            print(exc)
        if args.ask is not None:
            break
        try:
            question = input("\nAsk in English, or press Enter to exit: ").strip()
        except EOFError:
            break
        if not question or question.casefold() in {"exit", "quit"}:
            break


if __name__ == "__main__":
    import sys
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    try:
        main()
    except (OSError, ValueError, KeyError) as exc:
        raise SystemExit(f"Search stopped: {exc}")
