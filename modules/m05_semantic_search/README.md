# Module 05 · Semantic search

[Project](../../README.md) · [Implementation](search.py) · [Technical guide](../../docs/hybrid_search.md)

Rank passages by similarity to a question encoded with the same model as the document.

## Inputs and outputs

`retrieve` accepts the query, model, FAISS index and aligned passage metadata. It defaults to three hits. The CLI uses Module 02 files and can write a local search record. The fictional exercise below creates its own temporary inputs.

## Verification

Check the expected page for each of the three example questions. These fixtures are a functional check. For comparative evaluation see Module 08B.

```sh
uv run python -m modules.m05_semantic_search.test_search
```
