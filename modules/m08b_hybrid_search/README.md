# Module 08B | Hybrid search

Run from the TenderAI root after completing Modules 03–06 and 08. No new packages are needed. This module adds a separate hybrid command and preserves the original FAISS pipeline.

```powershell
uv run python -m unittest modules.m08b_hybrid_search.test_hybrid -v
uv run python -m modules.m08b_hybrid_search.run
uv run python -m modules.m08b_hybrid_search.run --ask "What is the maximum age allowed for the affidavit about blacklisting?"
```

The first command checks the logic. The second measures retrieval against two sets of questions. The third displays the top three passages with their source pages and ranks. Add `--live` only when you want to send questions and retrieved text to Google Gemini. Live runs store replies and quoted passages locally. Keep private reports and API credentials out of version control.

- [Step-by-step Roman Urdu guide](GUIDE.md)
- [Measured results and limitations](RESULTS.md)
- [Implementation](hybrid.py)
- [Question set](questions.py)

For the dashboard, create one `HybridSearch` object per loaded tender and reuse it for every question.

```python
from modules.m03_embeddings.embeddings import MODEL
from modules.m08b_hybrid_search.hybrid import HybridSearch

engine = HybridSearch.prepare(MODEL)
hits = engine.search("Which currency should the supplier use?", k=3)["rrf"]
for hit in hits:
    print(hit["page"], hit["chunk_id"], hit["text"])
```

The built-in benchmark is tied to PSEB A (01)/PSEB/2025-28. The retrieval class itself uses only the passages and question. The example does not grant an eligibility decision.
