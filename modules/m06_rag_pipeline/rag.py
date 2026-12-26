"""From the TenderAI root run uv run python -m modules.m06_rag_pipeline.rag"""
import argparse
import sys
from contextlib import ExitStack

from google.genai import errors
from modules.m03_embeddings.check_chunks import load_chunks
from modules.m03_embeddings.embeddings import MODEL, load_model, embed_chunks
from modules.m04_vector_database.vector_index import build_index
from modules.m05_semantic_search.search import EXAMPLE, retrieve

from .evidence import make_context, prompt_for, verify_reply
from .gemini import DEFAULT_MODEL, GeminiKeyError, open_client, generate


def prepare(model_name=MODEL):
    """Rebuild once per session from the current tender, then reuse in memory."""
    chunks = load_chunks()
    encoder = load_model(model_name)
    passages, vectors = embed_chunks(encoder, chunks)
    index = build_index(vectors)
    return encoder, index, passages


def ask(question, encoder, index, passages, client=None, model_name=DEFAULT_MODEL, k=3):
    # 1. Retrieve passages locally with Module 5.
    hits = retrieve(question, encoder, index, passages, k=k)
    if not hits:
        return {"status": "insufficient", "claims": []}

    # 2. Augment the question with evidence. Preview mode stops here.
    sources = make_context(hits)
    if client is None:
        return {"status": "preview", "sources": sources}
    prompt = prompt_for(question, sources)

    # 3. Generate a structured answer, then verify each citation locally.
    raw = generate(client, prompt, model_name)
    return verify_reply(raw, sources)


def show(result):
    status = result["status"]
    if status == "preview":
        print("\nLocal preview. No question or document text sent to Gemini.")
        for sid, hit in result["sources"].items():
            print(f"\n{sid} | Page {hit['page']} | Chunk {hit['chunk_id']} | "
                  f"Cosine {hit['score']:.3f}")
            print(hit["text"])
        return
    if status == "insufficient":
        print("The retrieved pages do not provide enough evidence. Check the original PDF.")
        return
    if status == "review":
        print("The response failed an evidence or format check. Review the PDF manually.")
        return
    if status == "conflict":
        print("Different requirements found. Review the cited clauses before deciding.")
    for claim in result["claims"]:
        print(f"\n{claim['statement']}")
        print(f"  Page {claim['page']} | Chunk {claim['chunk_id']}")
        print(f"  Evidence: {claim['quote']}")
    print("\nVerify amounts, dates and conditions against the original PDF.")


def main():
    parser = argparse.ArgumentParser(description="TenderAI Module 06")
    parser.add_argument("--live", action="store_true",
                        help="Send a question and retrieved passages to Google Gemini.")
    parser.add_argument("--ask", help="Ask once. Without this option, use interactive mode.")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Gemini model ID")
    parser.add_argument("--encoder", default=MODEL, help="MiniLM model ID or trusted local folder")
    parser.add_argument("--k", type=int, default=3, choices=range(1, 9))
    args = parser.parse_args()
    if args.ask is not None and not args.ask.strip():
        parser.error("Please enter a question.")

    with ExitStack() as stack:
        client = None
        if args.live:
            print(f"Live mode. Each question and up to {args.k} passages go to Google Gemini.")
            client = stack.enter_context(open_client())
        else:
            print("Preview mode. Use --live to generate an answer.")
        print("Preparing local FAISS index...")
        encoder, index, passages = prepare(args.encoder)
        while True:
            if args.ask is None:
                print("\nExample:", EXAMPLE)
                question = input("Ask in English or press Enter to exit: ").strip()
                if not question or question.casefold() in {"exit", "quit"}:
                    break
            else:
                question = args.ask.strip()
            result = ask(question, encoder, index, passages, client, args.model, args.k)
            show(result)
            if args.ask is not None:
                break


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nSession ended.")
    except GeminiKeyError as exc:
        raise SystemExit(str(exc)) from None
    except errors.APIError as exc:
        hints = {
            400: "Check the API key, model ID and structured output support.",
            401: "Check your Gemini API key.",
            403: "Check the key, project access and model permissions.",
            404: "Choose an available structured-output model using --model.",
            429: "Quota or rate limit reached. Check AI Studio and retry later.",
        }
        raise SystemExit(f"Gemini {exc.code}. " + hints.get(exc.code, "Check service availability and retry later."))
    except FileNotFoundError:
        raise SystemExit("Check uploads/tender_pages.json and uploads/chunks.json. Run Modules 1 and 2 first.")
    except (OSError, TimeoutError):
        raise SystemExit("Check the local files, model download and connection. Test preview mode first.")
    except (ValueError, KeyError, TypeError) as exc:
        raise SystemExit(f"Input or setup issue ({type(exc).__name__}). Check chunks and question length. Use --live with a valid key.")
    except Exception as exc:
        # Avoid printing SDK traces containing credentials or tender text.
        raise SystemExit(f"Stopped ({type(exc).__name__}). Check setup and try local preview.")
