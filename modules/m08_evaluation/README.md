# Module 08 · Retrieval evaluation

[Project](../../README.md) · [Implementation](run.py) · [Technical guide](../../docs/evaluation.md)

Measure whether ranked passages contain accepted evidence and establish separate criteria for generated answers.

## Inputs and outputs

Questions define acceptable pages and expected facts. Retrieval metrics use answerable questions. Unsupported questions test abstention separately. The [recorded results](RESULTS.md) explain the annotation correction and link the underlying method.

## Verification

Check the metric functions with the offline test suite. A rerun on the original document requires the matching page and chunk files. Use the project evaluation guide for the full procedure.

```sh
uv run python -m unittest modules.m08_evaluation.test_evaluation -v
```
