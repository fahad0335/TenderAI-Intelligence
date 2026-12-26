"""uv run python -m modules.m08b_hybrid_search.run"""
import argparse
import json
import re
import sys
from pathlib import Path

from modules.m08_evaluation.metrics import check_dataset
from modules.m08_evaluation.questions import CASES as ORIGINAL, PDF, VERSION as ORIGINAL_VERSION
from modules.m08_evaluation.run import save
from .answers import generate_answer, review, run_live
from .benchmark import evaluate, show
from .hybrid import HybridSearch
from .questions import CASES, VERSION

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "uploads" / "evaluation_8b"


def ask(engine, args, model):
    hits = engine.search(args.ask, k=3)[args.method]
    print(f"\n{args.method.upper()} | local top 3")
    if not hits:
        print("No matching passage. No API request.")
        return
    for i, h in enumerate(hits, 1):
        print(f"\n{i}. Page {h['page']} | Chunk {h['chunk_id']} | Passage {h['passage_id']} | "
              f"FAISS rank {h.get('faiss_rank', '-')} | BM25 rank {h.get('bm25_rank', '-')} | "
              f"{args.method} score {h['score']:.6f}")
        print(h["text"])
    if args.live:
        from modules.m06_rag_pipeline.gemini import open_client
        from modules.m06_rag_pipeline.rag import show as show_answer
        print("Live mode sends this question and the displayed passages to Google Gemini.")
        with open_client() as client:
            result = generate_answer(client, model, args.ask, hits)
        show_answer(result)


def main():
    parser = argparse.ArgumentParser(description="TenderAI hybrid retrieval and evaluation")
    parser.add_argument("--ask", help="Search one question instead of running the benchmark.")
    parser.add_argument("--method", choices=("rrf", "faiss", "bm25", "keyword"), default="rrf",
                        help="Choose the live or interactive retriever. Offline evaluation compares all four.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true", help="Send questions and passages to Gemini.")
    mode.add_argument("--review", action="store_true", help="Grade saved live replies offline.")
    parser.add_argument("--limit", type=int, help="Maximum new questions for the live benchmark.")
    parser.add_argument("--run", default="main", help="Use the same name to resume.")
    parser.add_argument("--encoder", help="Trusted encoder folder or model ID.")
    parser.add_argument("--model", help="Gemini model used by Module 06.")
    args = parser.parse_args()
    if args.ask is not None and (not args.ask.strip() or args.review):
        parser.error("Use a non-empty --ask question without --review.")
    if args.limit is not None and (not args.live or args.limit < 1 or args.ask):
        parser.error("--limit is for a live benchmark. Use a positive integer.")
    if args.ask and args.method == "keyword":
        parser.error("For --ask use rrf, faiss or bm25. Keyword overlap is a benchmark baseline.")
    if not re.fullmatch("[A-Za-z0-9_-]{1,40}", args.run):
        parser.error("Use letters, digits, - or _ for --run.")
    path = OUT / f"live_{args.method}_{args.run}.json"
    if args.review:
        review(path)
        return

    if not args.ask:
        pages = json.loads((ROOT / "uploads/tender_pages.json").read_text(encoding="utf-8-sig"))
        check_dataset(CASES, pages)
        check_dataset(ORIGINAL, pages)

    from modules.m03_embeddings.embeddings import MODEL
    from modules.m06_rag_pipeline.gemini import DEFAULT_MODEL
    encoder, model = args.encoder or MODEL, args.model or DEFAULT_MODEL
    engine = HybridSearch.prepare(encoder)
    if args.ask:
        ask(engine, args, model)
        return

    fresh, contexts = evaluate(engine, CASES)
    original, _ = evaluate(engine, ORIGINAL)
    for name, version, data in [("new", VERSION, fresh), ("original", ORIGINAL_VERSION, original)]:
        data.update(benchmark=version, source=PDF, encoder=Path(encoder).name)
        show(data, name.upper())
        save(OUT / (name + ".json"), data)
    print("Retrieval reports", OUT)
    if args.live:
        if not run_live(path, contexts, args.method, encoder, model, args.limit):
            raise SystemExit(1)
    else:
        print("Offline evaluation. No Gemini requests. Live mode evaluates only the new set.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        raise SystemExit("Stopped. Reuse the same command to resume the saved live run.")
    except FileNotFoundError:
        raise SystemExit("Check uploads/tender_pages.json, uploads/chunks.json and Modules 03-06 and 08.")
    except ImportError as exc:
        raise SystemExit(f"Missing module {exc.name}. Check the Module 08 environment.")
    except ValueError as exc:
        if str(exc).startswith(("This benchmark", "Check PDF", "Run changed", "FAISS index")):
            raise SystemExit(str(exc))
        raise SystemExit("Check your question, local data and model. In live mode check credentials.")
    except Exception as exc:
        raise SystemExit(f"Stopped ({type(exc).__name__}). Check local files, model and connection.")
