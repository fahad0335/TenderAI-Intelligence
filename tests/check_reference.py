"""Recompute recorded retrieval metrics without downloading the original tender."""

import json
from pathlib import Path

REFERENCE = Path(__file__).resolve().parents[1] / "modules/m08b_hybrid_search/reference"


def check(name, count):
    data = json.loads((REFERENCE / name).read_text(encoding="utf-8"))
    rows = [row for row in data["rows"] if row["pages"]]
    if len(rows) != count or len(data["rows"]) - count != 2:
        raise ValueError(f"Unexpected question count in {name}")
    for method in ("faiss", "keyword", "bm25", "rrf"):
        ranks = [row["ranks"][method] for row in rows]
        hits = {f"hit@{k}": sum(r is not None and 1 <= r <= k for r in ranks) for k in (1, 3, 5)}
        mrr = sum(1 / r for r in ranks if r is not None and 1 <= r <= 5) / count
        actual = {"n": count, **hits, "mrr@5": round(mrr, 4)}
        if actual != data["metrics"][method]:
            raise ValueError(f"Metric mismatch in {name} for {method}")
        print(name, method, actual)


if __name__ == "__main__":
    check("original.json", 15)
    check("new.json", 20)
