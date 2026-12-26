"""Optional Gemini runs, isolated by retrieval method. No key stored in reports."""
import json
from time import perf_counter

from modules.m08_evaluation.metrics import value_match
from modules.m08_evaluation.run import fingerprint, ratio, save
from modules.m08_evaluation.questions import PDF
from .questions import CASES, VERSION


def generate_answer(client, model, question, hits):
    from modules.m06_rag_pipeline.evidence import make_context, prompt_for, verify_reply
    from modules.m06_rag_pipeline.gemini import generate

    if not hits:
        return {"status": "insufficient", "claims": []}
    sources = make_context(hits[:3])
    prompt = prompt_for(question, sources)
    return verify_reply(generate(client, prompt, model), sources)


def metrics(rows):
    finished = [r for r in rows if "reply" in r]
    positive = [r for r in finished if r["pages"]]
    controls = [r for r in finished if not r["pages"]]
    grades = [r for r in positive if r.get("grade") in {"y", "n"}]
    counts = {
        "completed": len(finished),
        "errors": sum("error" in r for r in rows),
        "pending": sum("reply" not in r and "error" not in r for r in rows),
        "value_match": [sum(r["value_match"] is True for r in positive), len(positive)],
        "correct_abstentions": [sum(r["reply"]["status"] == "insufficient" for r in controls), len(controls)],
        "graded": [sum(r["grade"] == "y" for r in grades), len(grades)],
        "missing_answers": [r["id"] for r in positive if not r["reply"]["claims"]],
        "conflicts": [r["id"] for r in positive if r["reply"]["status"] == "conflict"],
    }
    return counts


def summary(report):
    stats = report["metrics"]
    print(f"Completed {stats['completed']}/{len(report['rows'])} | errors {stats['errors']} | "
          f"pending {stats['pending']}")
    print("Automatic fact + citation match", ratio(stats["value_match"]))
    print("Correct abstentions on controls", ratio(stats["correct_abstentions"]))
    print("Graded accuracy (empty answers count as misses)", ratio(stats["graded"]))
    print("No answer", stats["missing_answers"], "| conflict flag", stats["conflicts"])
    print("A full answer score requires all 20 positive cases graded. Use --review.")


def checkpoint(path, report):
    report["metrics"] = metrics(report["rows"])
    save(path, report)


def make_run(path, contexts, method, encoder, model):
    # The Module 8 helper fingerprints questions, source text, model and verification code.
    sig = VERSION + ":" + method + ":" + fingerprint(CASES, contexts, encoder, model)
    if path.exists():
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved.get("signature") != sig:
            raise ValueError("Run changed. Choose a different --run name.")
        return saved
    rows = [dict(id=c.key, question=c.question, pages=list(c.pages), reference=c.reference,
                 section=c.section, context=[(h["page"], h["chunk_id"], h["passage_id"])
                                            for h in contexts[c.key]]) for c in CASES]
    return dict(signature=sig, method=method, model=model, rows=rows)


def run_live(path, all_contexts, method, encoder, model, limit):
    from modules.m06_rag_pipeline.gemini import open_client
    contexts = {key: methods[method][:3] for key, methods in all_contexts.items()}
    report = make_run(path, contexts, method, encoder, model)
    cases = {c.key: c for c in CASES}
    todo = [r for r in report["rows"] if "reply" not in r][:limit]
    if not todo:
        print("Already complete. No new requests.")
        summary(report)
        return True
    print(f"Live {method} | up to {len(todo)} new questions, each with up to 3 passages to Google Gemini.")
    print("Progress file", path)
    checkpoint(path, report)
    with open_client() as client:
        for row in todo:
            key = row["id"]
            print("Question", key, flush=True)
            start = perf_counter()
            try:
                result = generate_answer(client, model, row["question"], contexts[key])
            except Exception as exc:
                code = getattr(exc, "code", None)
                row["error"] = f"HTTP {code}" if type(code) is int else type(exc).__name__
                checkpoint(path, report)
                print("Stopped on", row["error"], "| Check quota, model and connection before resuming.")
                summary(report)
                return False
            row.pop("error", None)
            row["response_ms"] = round((perf_counter() - start) * 1000, 1)
            row["reply"] = result
            row["value_match"] = value_match(cases[key], result)
            if row["pages"] and not result["claims"]:
                row["grade"] = "n"
                row["grade_reason"] = "No answer to an answerable question."
            checkpoint(path, report)
            print(" ", result["status"], " ".join(c["statement"] for c in result["claims"]))
    summary(report)
    return True


def review(path):
    if not path.exists():
        raise SystemExit("No live report. Check the --method and --run names.")
    report = json.loads(path.read_text(encoding="utf-8"))
    print("Check the full meaning, units, scope and evidence. Empty answers are already misses.")
    for row in report["rows"]:
        if not row["pages"] or "reply" not in row or "grade" in row:
            continue
        print("\n", row["id"], row["question"])
        print("Expected", row["reference"], "|", row["section"])
        print("Original", " ".join(f"{PDF}#page={n}" for n in row["pages"]))
        print("Status", row["reply"]["status"])
        for c in row["reply"]["claims"]:
            print(c["statement"])
            print(f"  p.{c['page']} | chunk {c['chunk_id']} | {c['quote']}")
        while True:
            choice = input("y correct / n incorrect / Enter skip / q stop > ").strip().lower()
            if choice in {"y", "n", "q", ""}:
                break
        if choice == "q":
            break
        if choice:
            row["grade"] = choice
            row["grade_reason"] = "User review"
            checkpoint(path, report)
    summary(report)
