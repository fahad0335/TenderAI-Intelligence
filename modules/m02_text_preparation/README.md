# Module 02 · Text preparation

[Project](../../README.md) · [Implementation](prepare_text.py) · [Technical guide](../../docs/data_pipeline.md)

Turn numbered page records into cleaned pages and overlapping windows while keeping their provenance.

## Inputs and outputs

`prepare_pages(pages)` is a pure function. It validates page sequence and text types, normalizes whitespace and emits sequential chunk IDs with one-based inclusive word offsets. Each window has at most 150 words and overlaps the previous one by 25. The CLI reads `uploads/tender_pages.json` and writes `cleaned_pages.json` and `chunks.json` in the same folder.

## Verification

Use the offline tests below. Empty pages keep their positions. Windows never cross page boundaries. To generate files separately use `uv run python -m modules.m02_text_preparation.prepare_text` in an isolated checkout.

```sh
uv run python -m unittest modules.m02_text_preparation.test_prepare_text -v
```
