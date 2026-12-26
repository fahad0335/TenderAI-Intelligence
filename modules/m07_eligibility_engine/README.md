# Module 07 · Tender-specific rules

[Project](../../README.md) · [Implementation](engine.py) · [Technical guide](../../docs/eligibility_engine.md)

Compare a structured company record against the 19 checks for the September 2025 PSEB Phase-I tender.

## Inputs and outputs

The runner checks expected source anchors and accepts a [fictional profile](company.example.json). The CLI requires matching extracted pages. It can write `uploads/eligibility_report.json`. Avoid reusing this fixed template for another procurement.

## Verification

Run the rule tests with synthetic data. Check how incomplete evidence affects each condition. Use the manual or dynamic workflow for other documents.

```sh
uv run python -m unittest modules.m07_eligibility_engine.test_engine -v
```
