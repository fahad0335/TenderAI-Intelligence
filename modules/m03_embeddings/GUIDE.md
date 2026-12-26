# 03 · Turn tender passages into vectors

**Question** · Can we search for a requirement even if a question uses different words?

From the TenderAI root, run the first check before downloading any model.

```powershell
uv run python -m modules.m03_embeddings.check_chunks
uv add -r modules/retrieval-requirements.txt
uv run python -m modules.m05_semantic_search.search
```

Run one command at a time. The final command runs Modules 03, 04 and 05. The first download needs internet access and enough space for PyTorch. The model runs on the CPU. The code reads your PDF text locally. No API key is required.

## Read the code

1. [check_chunks.py](check_chunks.py) compares each chunk with the numbered words in the original page JSON. It validates IDs, checks every extracted word is covered and calculates missing end positions in memory. Source data stays unchanged. For a 20-word chunk starting at word 126, the last word is 145.
2. [embeddings.py](embeddings.py) encodes each passage as a vector. With MiniLM, one passage becomes 384 numbers. Normalization puts the vectors on the same scale.
3. The model counts tokens, which can be pieces of words. Technical product codes often use many pieces. The script divides oversized passages at word boundaries so the model can see the entire text. Sub-passages retain the source chunk ID and get their own word ranges.

The check verifies the extracted text against the chunks. It cannot tell if the original PDF extraction lost a table or misread a digit.

**Try it** · Open `uploads/retrieval/passages.json` after running search. Find the first record and compare its page and text with the first chunk. If the vector count is higher than the chunk count, see the extra splits in the log.

[Model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) · [Next module](../m04_vector_database/GUIDE.md)
