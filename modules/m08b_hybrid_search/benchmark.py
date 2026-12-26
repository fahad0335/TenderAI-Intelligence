"""Compare four rankings without sending questions or passages to a service."""
from collections import defaultdict
from statistics import mean
from time import perf_counter

from modules.m08_evaluation.metrics import first_rank, keyword_rank, relevant, retrieval_metrics
from .hybrid import B, DEPTH, K1, RRF_K

METHODS = ("faiss", "keyword", "bm25", "rrf")


def evaluate(engine, cases):
    rows, contexts = [], {}
    for case in cases:
        start = perf_counter()
        hits = engine.search(case.question, k=5)
        elapsed = (perf_counter() - start) * 1000
        hits["keyword"] = keyword_rank(case.question, engine.passages, k=5)
        ranks = {m: first_rank(case, hits[m]) for m in METHODS}
        contexts[case.key] = {m: hits[m][:3] for m in METHODS}
        # IDs identify split passages. Never score a match on the page number alone.
        top5 = {m: [dict(id=h["passage_id"], page=h["page"], chunk=h["chunk_id"],
                        start=h["start_word"], end=h["end_word"], hit=relevant(case, h),
                        faiss_rank=h.get("faiss_rank"), bm25_rank=h.get("bm25_rank"),
                        score=round(h["score"], 8) if "score" in h else None)
                    for h in hits[m]] for m in METHODS}
        rows.append(dict(id=case.key, question=case.question, pages=list(case.pages),
                         reference=case.reference, section=case.section, ranks=ranks, top5=top5,
                         search_ms=round(elapsed, 2)))
    positive = [r for r in rows if r["pages"]]
    summary = {m: retrieval_metrics([r["ranks"][m] for r in positive]) for m in METHODS}
    return {"settings": dict(depth=DEPTH, rrf_k=RRF_K, bm25_k1=K1, bm25_b=B,
                             passages=len(engine.passages), gemini_k=3),
            "metrics": summary, "rows": rows,
            "mean_hybrid_ms": round(mean(r["search_ms"] for r in rows), 2)}, contexts


def show(report, label):
    print(f"\n{label} | first relevant evidence passage")
    print("Method      Hit@1             Hit@3             Hit@5             MRR@5")
    for method, stats in report["metrics"].items():
        n = stats["n"]
        counts = [stats[f"hit@{k}"] for k in (1, 3, 5)]
        values = [f"{v}/{n} ({v/n:.1%})" for v in counts]
        print(f"{method:<12}" + "".join(f"{v:<18}" for v in values) + f"{stats['mrr@5']:.4f}")
    groups = defaultdict(list)
    for row in report["rows"]:
        if not row["pages"]:
            continue
        hit = {m: (value or 99) <= 3 for m, value in row["ranks"].items()}
        if hit["rrf"] and not hit["faiss"]:
            groups["recovered"].append(row["id"])
        if hit["faiss"] and not hit["rrf"]:
            groups["lost"].append(row["id"])
        if not hit["rrf"]:
            groups["missed"].append(row["id"])
    print("RRF vs FAISS at 3 | gained", groups["recovered"], "| lost", groups["lost"])
    print("RRF top-3 misses", groups["missed"])
    print("Mean hybrid search time (ms)", report["mean_hybrid_ms"])
