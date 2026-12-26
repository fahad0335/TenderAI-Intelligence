# Module 04 · FAISS vector index

[Project](../../README.md) · [Implementation](vector_index.py) · [Technical guide](../../docs/hybrid_search.md)

Build an exact inner-product index for one document and retain the passage order needed to resolve hits.

## Inputs and outputs

`build_index` consumes the embedding matrix from Module 03. Each FAISS row corresponds to the same position in the passage list. The optional file writer produces `embeddings.npy`, `passages.json` and `tender.faiss`. Keep generated files private.

## Verification

The Module 05 exercise builds an index in isolation. Verify that known questions retrieve the expected pages. Never combine an index with a passage list generated from a different PDF or model.

```sh
uv run python -m modules.m05_semantic_search.test_search
```
