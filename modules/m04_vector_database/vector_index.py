"""Use a flat FAISS index. Vector position i refers to passages[i]."""
import json
import faiss
import numpy as np


def build_index(vectors):
    if vectors.ndim != 2 or len(vectors) == 0 or vectors.shape[1] == 0:
        raise ValueError("Expected a non-empty matrix.")
    if not np.allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=1e-4):
        raise ValueError("Normalize the vectors before indexing.")
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    return index


def save_outputs(folder, index, vectors, passages):
    if index.ntotal != len(passages) or len(vectors) != len(passages):
        raise ValueError("Passages and vectors do not match.")
    folder.mkdir(exist_ok=True, parents=True)
    np.save(folder / "embeddings.npy", vectors, allow_pickle=False)
    (folder / "passages.json").write_text(
        json.dumps(passages, ensure_ascii=False, indent=2), encoding="utf-8")
    # Write bytes via Python so Windows paths with non-ASCII names also work.
    (folder / "tender.faiss").write_bytes(faiss.serialize_index(index).tobytes())
    print(f"FAISS ready: {index.ntotal} vectors, {index.d} dimensions")
