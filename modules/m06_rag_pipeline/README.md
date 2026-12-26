# Module 06 · Evidence-grounded generation

[Project](../../README.md) · [Implementation](rag.py) · [Technical guide](../../docs/rag_pipeline.md)

Turn retrieved passages into labeled context for optional Gemini generation and verify each returned claim.

## Inputs and outputs

The CLI reads page and chunk records. Local preview is the default. Live requests require explicit `--live` and a configured key. [Validation](evidence.py) checks the structured reply, quote, source identity, numerical support and conflict evidence. The dashboard uses the same validator.

## Verification

Use mocked replies to exercise missing evidence, unsupported claims and valid quotations. Review actual source pages before relying on an answer.

```sh
uv run python -m unittest modules.m06_rag_pipeline.test_rag -v
```
