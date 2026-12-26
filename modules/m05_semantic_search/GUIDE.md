# 05 · Search a tender by meaning

[Start with Module 03](../m03_embeddings/GUIDE.md) · [FAISS index](../m04_vector_database/GUIDE.md)

Use the project root in VS Code. For interactive search, run the following command.

```powershell
uv run python -m modules.m05_semantic_search.search
```

The first question asks about annual turnover. Type another English question at the prompt or press Enter to finish. For a single query use the command below.

```powershell
uv run python -m modules.m05_semantic_search.search --ask "What evidence is required for previous projects?"
```

The [search code](search.py) uses the same model to encode the question and the PDF passages. It displays up to three passages and saves the last query and results to `uploads/retrieval/last_search.json`. Each new search replaces that file. No LLM answer is generated. Even an unrelated query can return nearby passages, so read the evidence before using it.

## Check the ranking

```powershell
uv run python -m modules.m05_semantic_search.test_search
```

This exercise uses a small fictional tender and the real model. It checks word coverage after splitting and asks three questions with known pages. It does not change your tender files. Treat the result as a smoke test.

For the actual project choose questions and record the correct pages by hand before running search. Count how many questions have a correct page among the first three results, then divide by the number of questions. Record missed cases. In a tender, a scoring table can mention turnover without stating the mandatory threshold.

If you already have the full model saved on your machine, pass `--model "C:\path\to\model"` to the search or test command. Use a trusted model directory.
