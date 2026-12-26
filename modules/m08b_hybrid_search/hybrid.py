"""Passage search for any English tender. The benchmark is never imported here."""
import math
import re
from collections import Counter, defaultdict

DEPTH = 30
RRF_K = 60
K1, B = 1.2, 0.75
STOP = set("""a an the is are was were in at by for of as on to with should would can
could must shall be which where what who when how do does did has have i we you
its it each this these that those from and or their under through""".split())


def tokens(text):
    """Keep numbers, form codes and terms like CAT6A. Split punctuation."""
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text.casefold())
    return [w for w in re.findall(r"[a-z0-9]+", text.replace("%", " percent ")) if w not in STOP]


class BM25:
    """Build a word-to-passages lookup once. Each row ID matches the same FAISS row."""
    def __init__(self, passages, k1=K1, b=B):
        if not passages or k1 < 0 or not 0 <= b <= 1:
            raise ValueError("Check BM25 parameters and corpus.")
        self.postings = defaultdict(list)
        lengths = []
        for pid, row in enumerate(passages):
            words = tokens(row["text"])
            lengths.append(len(words))
            for word, frequency in Counter(words).items():
                self.postings[word].append((pid, frequency))

        n = len(passages)
        average = sum(lengths) / n or 1.0
        self.k1 = k1
        self.length_term = [k1 * (1 - b + b * length / average) for length in lengths]
        self.idf = {}
        for word, postings in self.postings.items():
            df = len(postings)  # Number of passages containing this term.
            self.idf[word] = math.log1p((n - df + 0.5) / (df + 0.5))

    def search(self, question, depth=DEPTH):
        if depth < 1:
            raise ValueError("depth must be positive")
        scores = defaultdict(float)
        for word in dict.fromkeys(tokens(question)):  # Count each query word once.
            for pid, tf in self.postings.get(word, ()):
                weight = tf * (self.k1 + 1) / (tf + self.length_term[pid])
                scores[pid] += self.idf[word] * weight
        # Exclude zero scores. A missing term should never vote for an arbitrary passage.
        return sorted(scores.items(), key=lambda item: (-item[1], item[0]))[:depth]


def fuse(dense, lexical, k=RRF_K):
    """Inputs are ranked (passage_id, raw_score) pairs. Use 1-based ranks only."""
    if k < 0:
        raise ValueError("RRF constant must be non-negative")
    totals = defaultdict(float)
    best = {}
    for results in (dense, lexical):
        seen = set()
        for pid, _ in results:
            if pid in seen:
                continue
            seen.add(pid)
            rank = len(seen)
            totals[pid] += 1.0 / (k + rank)
            best[pid] = min(rank, best.get(pid, rank))
    return sorted(totals.items(), key=lambda item: (-item[1], best[item[0]], item[0]))


class HybridSearch:
    def __init__(self, encoder, index, passages):
        if index.ntotal != len(passages):
            raise ValueError("FAISS index and passage counts differ.")
        self.encoder, self.index = encoder, index
        # One chunk can be split into multiple passages. Never fuse by page or chunk_id.
        self.passages = [dict(p, passage_id=i) for i, p in enumerate(passages)]
        self.bm25 = BM25(self.passages)

    @classmethod
    def prepare(cls, encoder_name):
        from modules.m06_rag_pipeline.rag import prepare
        return cls(*prepare(encoder_name))

    def search(self, question, k=5):
        from modules.m05_semantic_search.search import retrieve
        if not 1 <= k <= DEPTH:
            raise ValueError("k must be between 1 and the candidate depth.")
        dense_hits = retrieve(question, self.encoder, self.index, self.passages, k=DEPTH)
        dense = [(h["passage_id"], h["score"]) for h in dense_hits]
        lexical = self.bm25.search(question, DEPTH)
        fused = fuse(dense, lexical)
        ranks = {}
        for name, results in (("faiss", dense), ("bm25", lexical)):
            for rank, (pid, score) in enumerate(results, 1):
                info = ranks.setdefault(pid, {})
                info[name + "_rank"] = rank
                info[name + "_score"] = score

        def rows(results):
            return [dict(self.passages[pid], **ranks[pid], score=score)
                    for pid, score in results[:k]]
        return {"faiss": rows(dense), "bm25": rows(lexical), "rrf": rows(fused)}
