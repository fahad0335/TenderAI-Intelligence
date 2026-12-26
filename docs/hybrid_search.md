# Hybrid search and rank fusion

[Code](../modules/m08b_hybrid_search/hybrid.py) · [Evaluation](evaluation.md) · [Question answering](rag_pipeline.md)

```mermaid
flowchart TD
    Query["User question"] --> Vector["Normalized query vector"]
    Query --> Terms["Lexical query tokens"]
    Vector --> FAISS["Exact inner-product ranking"]
    Terms --> BM["BM25 term and length scoring"]
    FAISS --> Dense["Up to 30 dense candidates"]
    BM --> Lex["Up to 30 positive lexical candidates"]
    Dense --> RRF["Add reciprocal rank contributions"]
    Lex --> RRF
    RRF --> Order["Best rank then passage ID on ties"]
    Order --> Result["Top passages with source metadata"]
```

## Why combine two rankings?

A question about a deadline can match wording such as closing time in embedding space. Exact tokens can be decisive for an acronym, part code or currency. Both retrievers share a passage identity. This makes fusion and a side-by-side comparison possible without building two incompatible evidence maps.

- **FAISS** performs an exhaustive inner-product search. With unit vectors this corresponds to cosine similarity. The flat index avoids training and approximate-neighbor tuning at the cost of linear scans.
- **BM25** uses term frequency saturation (`k1 = 1.2`), length normalization (`b = 0.75`) and positive inverse document frequency. A passage with zero overlap contributes no lexical vote.
- **Reciprocal rank fusion** adds `1 / (60 + rank)` for each ranking in which a passage appears. Ranks start at one. Missing entries contribute zero. Equal totals prefer the best constituent rank, then passage ID.

For example, ranks 2 and 4 yield `1/62 + 1/64`, about 0.03175. A candidate seen only at rank 1 yields `1/61`, about 0.01639. Agreement can lift a passage even when neither method put it first. The fused score is a ranking signal. It has no probability interpretation.

The workspace exposes hybrid, FAISS and BM25 modes with three hits by default. The benchmark also keeps a simple keyword-overlap baseline. Adjacent overlapping windows may occupy several places. Inspect page diversity and nearby clauses when diagnosing a failure.
