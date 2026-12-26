# 04 · Build a FAISS index

[Previous module](../m03_embeddings/GUIDE.md) · [Next module](../m05_semantic_search/GUIDE.md)

Open [vector_index.py](vector_index.py). Each row in the embedding matrix corresponds to the same position in the passage list. Row 0 matches the first passage even if a source chunk was split into several pieces.

The index uses exact inner product search. With unit-length vectors, this gives cosine similarity. A larger value indicates a closer direction in vector space. It is not a probability or a percentage of eligibility.

## Local outputs

| File under uploads/retrieval | Meaning |
| --- | --- |
| embeddings.npy | Numeric matrix with one row per indexed passage |
| passages.json | Text, page number, source chunk ID and word positions |
| tender.faiss | Saved snapshot of the vector index |

All three are regenerated together at startup. The application uses the same in-memory index for follow-up questions. Keep the outputs private because they derive from tender content.

**Check** · Compare the first number in the embedding matrix shape with the number of vectors in FAISS. They should agree.

[FAISS metric guide](https://github.com/facebookresearch/faiss/wiki/MetricType-and-distances)
