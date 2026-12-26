"""From TenderAI: uv run python -m modules.m08_evaluation.run"""
import argparse
import hashlib
import json
import re
import sys
from dataclasses import asdict
from pathlib import Path
from statistics import mean
from time import perf_counter

from .questions import CASES, PDF, VERSION
from .metrics import (answer_metrics, check_dataset, first_rank, keyword_rank, relevant,
                      retrieval_metrics, value_match)

HERE = Path(__file__).resolve().parent
UPLOADS = HERE.parents[1] / "uploads"
OUTPUT = UPLOADS / "evaluation"
TOP_K = 3   # Same context size as Module 06. Ranks 4 and 5 are diagnostics only.


def save(path, data):
    """A stopped run leaves the last complete JSON file available."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def ratio(pair):
    correct, n = pair
    return f"{correct}/{n} ({correct/n:.1%})" if n else "not measured"


def measure(cases, passages, search):
    """Rank by question only, then compare to the local reference."""
    rows, contexts = [], {}
    for c in cases:
        start = perf_counter()
        hits = search(c.question)  # The encoder and FAISS index are already prepared.
        ms = (perf_counter() - start) * 1000
        baseline = keyword_rank(c.question, passages)
        contexts[c.key] = hits[:TOP_K]
        rows.append({
            "id": c.key, "question": c.question, "page": c.page, "section": c.section,
            "accepted_pages": list(c.pages), "reference": c.reference,
            "faiss_rank": first_rank(c, hits), "keyword_rank": first_rank(c, baseline),
            "primary_faiss_rank": first_rank(c, hits, primary_only=True),
            "primary_keyword_rank": first_rank(c, baseline, primary_only=True),
            "search_ms": round(ms, 2),
            "top5": [{"page": h["page"], "chunk": h["chunk_id"],
                      "start": h.get("start_word"), "end": h.get("end_word"),
                      "cosine": round(float(h["score"]), 5),
                      "matches_clause": relevant(c, h)} for h in hits],
        })
    positives = [r for r in rows if r["page"] is not None]
    summary = {key: retrieval_metrics([r[key] for r in positives])
               for key in ("faiss_rank", "keyword_rank", "primary_faiss_rank", "primary_keyword_rank")}
    summary["mean_search_ms"] = round(mean(r["search_ms"] for r in rows), 2)
    return rows, contexts, summary


def show_search(stats, rows):
    for key, name in [("faiss_rank", "MiniLM + FAISS"), ("keyword_rank", "Keyword overlap")]:
        s = stats[key]
        print(f"\n{name}")
        for k in (1, 3, 5):
            print(f"  Hit@{k}  " + ratio([s[f"hit@{k}"], s["n"]]))
        print(f"  MRR@5  {s['mrr@5']:.4f}")
    s = stats["primary_faiss_rank"]
    print("Primary page only, FAISS Hit@3  " + ratio([s["hit@3"], s["n"]]))
    print("Mean query embedding + FAISS search (ms)", stats["mean_search_ms"])
    print("FAISS top-3 misses")
    for r in rows:
        if r["page"] and (r["faiss_rank"] or 99) > TOP_K:
            print(f"  {r['id']} | expected p.{r['page']} | rank {r['faiss_rank'] or '>5'} | {r['question']}")


def show_answers(report):
    stats = report["answers"]
    print(f"\nGemini via Module 06 | {stats['completed']}/{len(report['rows'])} completed | "
          f"{stats['errors']} errors | {stats['pending']} pending")
    print("Automatic value + citation match  ", ratio(stats["value_matches"]))
    print("  With relevant top-3 evidence    ", ratio(stats["matches_when_retrieved"]))
    print("Correct abstentions on controls  ", ratio(stats["correct_abstentions"]))
    print("Human accuracy on graded answers ", ratio(stats["manual_accuracy"]))
    print("Mean Gemini + verification (ms)  ", stats["mean_response_ms"])
    print("Automatic matches check facts only. Use --review to judge meaning.")


def update(report, path):
    report["answers"] = answer_metrics(report["rows"])
    save(path, report)


def score_live(report, path, contexts, send, limit):
    """Generate from the measured top three, never the reference or gold pages."""
    cases = {c.key: c for c in CASES}
    sent = 0
    for row in report["rows"]:
        if "reply" in row:
            continue
        if sent >= limit:
            break
        sent += 1
        print("Request", row["id"], flush=True)
        try:
            start = perf_counter()
            reply = send(row["question"], contexts[row["id"]])
            elapsed = round((perf_counter() - start) * 1000, 1)
        except Exception as exc:
            # Never print request content, SDK traces or credentials. Stop on the first failure.
            code = getattr(exc, "code", None)
            row["error"] = f"HTTP {code}" if type(code) is int else type(exc).__name__
            update(report, path)
            print("Stopped on", row["error"], "| Check quota, model and connection before resuming.")
            return False
        row.pop("error", None)
        row["reply"] = reply
        row["response_ms"] = elapsed
        row["value_match"] = value_match(cases[row["id"]], reply)
        update(report, path)
        print(" ", reply["status"], "|", " ".join(c["statement"] for c in reply["claims"]))
    return True


def review(path):
    if not path.exists():
        raise SystemExit("Run --live first using the same --run name.")
    report = json.loads(path.read_text(encoding="utf-8"))
    print("Grade the whole answer including all claims, units, scope and supporting quotes.")
    print("For answerable questions, missing or unsupported answers count as incorrect.")
    for row in report["rows"]:
        if row["page"] is None or "reply" not in row or "grade" in row:
            continue
        print("\n", row["id"], row["question"])
        print("Reference", row["reference"], "|", row["section"])
        for p in row["accepted_pages"]:
            print(f"{PDF}#page={p}")
        print("Status", row["reply"]["status"])
        for c in row["reply"]["claims"]:
            print("Answer", c["statement"])
            print(f"Evidence p.{c['page']} chunk {c['chunk_id']} | {c['quote']}")
        while True:
            choice = input("y correct / n incorrect / Enter skip / q stop > ").strip().lower()
            if choice in ("y", "n", "", "q"):
                break
        if choice == "q":
            break
        if choice:
            row["grade"] = "correct" if choice == "y" else "incorrect"
            update(report, path)
    show_answers(report)


def fingerprint(cases, contexts, encoder, model):
    # Prevent mixing different models, questions, retrieved text or pipeline versions on resume.
    selected = {k: [(h["page"], h["chunk_id"], h["text"]) for h in v] for k, v in contexts.items()}
    data = [VERSION, [asdict(c) for c in cases], selected, encoder, model, TOP_K]
    digest = hashlib.sha256(json.dumps(data, sort_keys=True).encode())
    for source in [HERE / "metrics.py", HERE.parent / "m06_rag_pipeline" / "evidence.py",
                   HERE.parent / "m06_rag_pipeline" / "gemini.py"]:
        digest.update(source.read_bytes())
    return digest.hexdigest()


def resume(report, path):
    if not path.exists():
        return
    old = json.loads(path.read_text(encoding="utf-8"))
    if old.get("signature") != report["signature"]:
        raise ValueError("Source, context or model changed. Use a new --run name.")
    saved = {r["id"]: r for r in old["rows"]}
    for row in report["rows"]:
        prior = saved[row["id"]]
        for key in ("reply", "response_ms", "grade", "value_match", "error"):
            if key in prior:
                row[key] = prior[key]


def main():
    parser = argparse.ArgumentParser(description="TenderAI evaluation for the historical PSEB example")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true", help="Run or resume Gemini evaluation.")
    mode.add_argument("--review", action="store_true", help="Grade saved live replies locally.")
    parser.add_argument("--limit", type=int, help="Maximum NEW Gemini questions in this invocation.")
    parser.add_argument("--run", default="main", help="Local live run name. Reuse to resume.")
    parser.add_argument("--encoder", help="Same embedding model ID or trusted model folder as Module 6.")
    parser.add_argument("--model", help="Gemini model ID used by Module 6.")
    args = parser.parse_args()
    if not re.fullmatch("[A-Za-z0-9_-]{1,40}", args.run):
        parser.error("Use letters, numbers, - or _ for --run.")
    if args.limit is not None and (not args.live or args.limit < 1):
        parser.error("--limit needs --live and a positive integer.")
    live_path = OUTPUT / f"live_{args.run}.json"
    if args.review:
        review(live_path)
        return

    pages = json.loads((UPLOADS / "tender_pages.json").read_text(encoding="utf-8-sig"))
    check_dataset(CASES, pages)
    from modules.m06_rag_pipeline import rag
    from modules.m06_rag_pipeline.gemini import DEFAULT_MODEL, open_client, generate
    from modules.m06_rag_pipeline.evidence import make_context, prompt_for, verify_reply
    from modules.m03_embeddings.embeddings import MODEL
    from modules.m05_semantic_search.search import retrieve
    encoder_name, model = args.encoder or MODEL, args.model or DEFAULT_MODEL
    print("Preparing the local index once...", flush=True)
    encoder, index, passages = rag.prepare(encoder_name)

    def search(question):
        return retrieve(question, encoder, index, passages, k=5)

    rows, contexts, stats = measure(CASES, passages, search)
    report = {"benchmark": VERSION, "source": PDF, "encoder": Path(encoder_name).name,
              "pages": len(pages), "passages": len(passages), "context_k": TOP_K,
              "retrieval": stats, "rows": rows}
    local_path = OUTPUT / "retrieval.json"
    save(local_path, report)
    show_search(stats, rows)
    print("Saved", local_path)
    if not args.live:
        print("Retrieval only. No requests to Gemini.")
        return

    report["model"] = model
    report["signature"] = fingerprint(CASES, contexts, encoder_name, model)
    resume(report, live_path)
    remaining = sum("reply" not in r for r in rows)
    limit = min(args.limit or len(rows), remaining)
    if not limit:
        print("Already complete. No new API calls.")
        report["answers"] = answer_metrics(rows)
        show_answers(report)
        return
    print(f"Up to {limit} new questions with up to {TOP_K} passages each will go to Google Gemini.")
    print("Local progress file", live_path)
    update(report, live_path)
    with open_client() as client:
        def send(question, hits):
            # Same steps as rag.ask, reusing the measured results rather than searching twice.
            if not hits:
                return {"status": "insufficient", "claims": []}
            sources = make_context(hits)
            raw = generate(client, prompt_for(question, sources), model)
            return verify_reply(raw, sources)
        ok = score_live(report, live_path, contexts, send, limit)
    show_answers(report)
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        raise SystemExit("Stopped. Completed rows remain saved. Reuse the same run to resume.")
    except FileNotFoundError:
        raise SystemExit("Check uploads/tender_pages.json, uploads/chunks.json and Modules 03-06.")
    except ImportError as exc:
        raise SystemExit(f"Missing dependency or module {exc.name}. Check the Module 06 environment.")
    except ValueError as exc:
        if str(exc).startswith(("This benchmark", "Check PDF", "Source, context")):
            raise SystemExit(str(exc))
        raise SystemExit("Check input files, encoder setup and live credentials if using --live.")
    except Exception as exc:
        raise SystemExit(f"Stopped ({type(exc).__name__}). Check local files, model and connection.")
