"""Embed English tender passages on the CPU. Retain the page and word range."""
import re
import numpy as np

MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def load_model(name=MODEL):
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(name, device="cpu", trust_remote_code=False)


def token_count(model, text):
    ids = model.tokenizer(text, truncation=False, verbose=False)["input_ids"]
    return len(ids)


def fit_passage(model, chunk):
    """Split only oversized chunks, keeping every original word."""
    text = chunk["text"]
    if token_count(model, text) <= model.max_seq_length:
        yield chunk
        return
    words = re.findall(r"\S+\s*", text)
    mid = len(words) // 2
    if not mid:
        raise ValueError(f"Inspect unusually long word in chunk {chunk['chunk_id']}.")
    split = chunk["start_word"] + mid
    left = dict(chunk, text="".join(words[:mid]).strip(), end_word=split - 1)
    right = dict(chunk, text="".join(words[mid:]).strip(), start_word=split)
    yield from fit_passage(model, left)
    yield from fit_passage(model, right)


def encode(model, texts):
    vectors = model.encode(texts, batch_size=16, normalize_embeddings=True,
                           convert_to_numpy=True, show_progress_bar=False)
    return np.ascontiguousarray(vectors, dtype=np.float32)


def embed_chunks(model, chunks):
    passages = [part for chunk in chunks for part in fit_passage(model, chunk)]
    vectors = encode(model, [p["text"] for p in passages])
    print(f"Embedding matrix: {vectors.shape} | Extra splits: {len(passages) - len(chunks)}")
    return passages, vectors
