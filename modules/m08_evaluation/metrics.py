"""Small pure functions. No downloads, API calls or changes to the index."""
import re
from statistics import mean

from .questions import TENDER


def normalize(text):
    text = text.casefold().replace("%", " percent ")
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    text = re.sub(r"\b0+(\d+)\b", r"\1", text)
    return " ".join(re.findall(r"[a-z0-9]+", text))


def contains(text, pattern):
    return re.search(r"\b(?:" + pattern + r")\b", text) is not None


def has_facts(case, text):
    clean = normalize(text)
    return bool(case.facts) and all(contains(clean, p) for p in case.facts)


def relevant(case, hit):
    # One gold clause per positive question. Other text on the same page gets no credit.
    if hit["page"] not in case.pages:
        return False
    clean = normalize(hit["text"])
    return all(contains(clean, p) for p in case.anchors) and has_facts(case, clean)


def check_dataset(cases, pages):
    by_page = {p["page"]: p["text"] for p in pages}
    if not contains(normalize(by_page.get(1, "")), normalize(TENDER)):
        raise ValueError("This benchmark requires the September 2025 PSEB Phase-I RFP.")
    mismatches = [c.key for c in cases for page in c.pages if not relevant(
        c, {"page": page, "text": by_page.get(page, "")})]
    if mismatches:
        raise ValueError("Check PDF page text for " + ", ".join(mismatches))


def first_rank(case, hits, primary_only=False):
    for rank, hit in enumerate(hits, start=1):
        if primary_only and hit["page"] != case.page:
            continue
        if relevant(case, hit):
            return rank
    return None


def retrieval_metrics(ranks):
    """Keep misses (None) in the denominator. Caller excludes negative controls."""
    if not ranks:
        return {}
    counts = {f"hit@{k}": sum(r is not None and r <= k for r in ranks) for k in (1, 3, 5)}
    mrr = mean(1 / r if r is not None and r <= 5 else 0 for r in ranks)
    return {"n": len(ranks), **counts, "mrr@5": round(mrr, 4)}


# A transparent lexical baseline. Same text, same passage boundaries, same queries.
STOP = set("a an the has what is was how which for by at and or of to must are do does who be in on from".split())


def keyword_rank(question, passages, k=5):
    terms = set(normalize(question).split()) - STOP
    def overlap(p):
        return len(terms.intersection(normalize(p["text"]).split()))
    # Python's stable sort breaks ties by the original passage order.
    return sorted(passages, key=overlap, reverse=True)[:k]


def value_match(case, result):
    """A screening signal, never a substitute for reading the full answer."""
    if case.page is None:
        return None
    if result["status"] != "answered":
        return False
    for claim in result["claims"]:
        if (claim["page"] in case.pages and has_facts(case, claim["statement"])
                and has_facts(case, claim["quote"])):
            return True
    return False


def answer_metrics(rows):
    # Only responses returned by the pipeline count here. Report failures separately.
    completed = [r for r in rows if "reply" in r]
    positives = [r for r in completed if r["page"] is not None]
    controls = [r for r in completed if r["page"] is None]
    retrieved = [r for r in positives if (r["faiss_rank"] or 99) <= 3]
    graded = [r for r in positives if r.get("grade") in ("correct", "incorrect")]
    def matches(items):
        return [sum(r["value_match"] is True for r in items), len(items)]
    return {
        "completed": len(completed),
        "errors": sum("error" in r for r in rows),
        "pending": sum("reply" not in r and "error" not in r for r in rows),
        "value_matches": matches(positives),
        "matches_when_retrieved": matches(retrieved),
        "correct_abstentions": [sum(r["reply"]["status"] == "insufficient" for r in controls),
                                len(controls)],
        "manual_accuracy": [sum(r["grade"] == "correct" for r in graded), len(graded)],
        "mean_response_ms": round(mean(r["response_ms"] for r in completed), 1) if completed else None,
    }
