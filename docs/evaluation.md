# Measuring retrieval

[New question ranks](../modules/m08b_hybrid_search/reference/new.json) · [Original question ranks](../modules/m08b_hybrid_search/reference/original.json) · [Full per-question analysis](../modules/m08b_hybrid_search/RESULTS.md)

## Experiment

The recorded runs used the September 2025 PSEB Phase-I RFP. One document yielded 71 pages, 137 page-local chunks and 163 encoder passages. Both sets use the same document. The first set contains 15 answerable questions and the second adds 20. Each includes two unsupported controls excluded from the retrieval denominator. The [questions](../modules/m08b_hybrid_search/questions.py) describe acceptable evidence. The [ranker](../modules/m08b_hybrid_search/hybrid.py) has no access to these labels.

A hit requires an accepted page and supporting markers or facts in a retrieved passage. **Hit@k** counts questions with a first match at rank k or earlier. **MRR@5** averages the reciprocal of the first correct rank, with zero for a miss through five. For example, ranks 1, 2 and missing give (1 + 0.5 + 0) / 3 = 0.50.

| Set | Method | Hit@1 | Hit@3 | Hit@5 | MRR@5 |
| --- | --- | ---: | ---: | ---: | ---: |
| Original 15 | MiniLM + FAISS | 10 | 13 | 14 | 0.7689 |
| Original 15 | Keyword overlap | 14 | 15 | 15 | 0.9556 |
| Original 15 | BM25 | 13 | 15 | 15 | 0.9222 |
| Original 15 | RRF hybrid | 11 | 15 | 15 | 0.8556 |
| New 20 | MiniLM + FAISS | 15 | 16 | 19 | 0.8125 |
| New 20 | Keyword overlap | 16 | 19 | 19 | 0.8667 |
| New 20 | BM25 | 17 | 18 | 19 | 0.8875 |
| New 20 | RRF hybrid | 17 | 19 | 20 | 0.9100 |

## What the results mean

The answer path sees at most three passages. On the new set, RRF found evidence for three additional questions in this window compared with FAISS. Keyword overlap tied RRF at 19/20. On the original set, keyword overlap had the highest MRR. The [Module 08 notes](../modules/m08_evaluation/RESULTS.md) explain the effect of accepting alternate evidence for Q15. Labels and cutoff choices matter.

These are historical, single-document retrieval measurements. They establish neither generated-answer accuracy nor reliable performance on unseen tenders. A retrieval hit may still yield an incomplete interpretation. The optional answer evaluation separately considers factual matches, citations, correct abstentions and human grades. No live model scores are claimed here.

## Reproduce

Recompute the published hybrid comparison from the checked-in rank rows, without a PDF, model or key.

```sh
uv run python tests/check_reference.py
```

For an independent rerun, use a fresh working copy. Obtain the exact source identified in the [original reference](../modules/m08_evaluation/reference_retrieval.json) if authorized. Put it at `uploads/tender.pdf`. The commands below write derived files under `uploads/`, so keep the directory separate from existing research or user documents.

```sh
uv run python -m modules.m01_pdf_extraction.preview_pdf
uv run python -m modules.m02_text_preparation.prepare_text
uv run python -m modules.m08_evaluation.run
uv run python -m modules.m08b_hybrid_search.run
```

Record the PDF version, page count, encoder revision and ranking settings before comparing runs. Do not use `--live` for offline verification. To extend the experiment, label unseen documents before running retrieval, keep unsupported examples and inspect the disagreements between methods.
