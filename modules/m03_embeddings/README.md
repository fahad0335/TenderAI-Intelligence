# Module 03 · CPU embeddings

[Project](../../README.md) · [Implementation](embeddings.py) · [Technical guide](../../docs/data_pipeline.md)

Convert text windows into normalized vectors for semantic similarity search.

## Inputs and outputs

The [alignment check](check_chunks.py) validates saved page and chunk records. The encoder counts tokens before encoding. It splits oversized windows into smaller passages while carrying the page, parent chunk ID and word positions forward. The default MiniLM model produces 384 features per row.

## Verification

The fictional exercise below covers oversized input and a blank page. It can download the model once. Inspect the matrix shape and source coverage before indexing.

```sh
uv run python -m modules.m05_semantic_search.test_search
```
