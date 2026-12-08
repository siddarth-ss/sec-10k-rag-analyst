"""Search the chunks with BM25 (keywords), embeddings (meaning) and hybrid (RRF).

Usage:
    python search.py "How much did Apple spend on R&D?"
    python search.py "How much did Apple spend on R&D?" --ticker AAPL
"""
import argparse
import json
import re
import sys

import numpy as np
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

from index import CHUNKS, DEFAULT_MODEL, index_dir

sys.stdout.reconfigure(encoding="utf-8")


def tokenize(text):
    """Lowercase words and numbers: 'NVIDIA's R&D' -> ['nvidia', 's', 'r', 'd']"""
    return re.findall(r"[a-z0-9]+", text.lower())


def rrf(rankings, k=60):
    """Reciprocal Rank Fusion: merge ranked lists of chunk positions using ranks, not scores."""
    fused = {}
    for ranking in rankings:
        for rank, i in enumerate(ranking, start=1):
            fused[i] = fused.get(i, 0) + 1 / (k + rank)
    return sorted(fused.items(), key=lambda pair: pair[1], reverse=True)


class Searcher:
    def __init__(self, model_name=DEFAULT_MODEL):
        self.chunks = [json.loads(line) for line in CHUNKS.open(encoding="utf-8")]
        self.tickers = np.array([c["ticker"] for c in self.chunks])
        self.bm25 = BM25Okapi([tokenize(c["text"]) for c in self.chunks])

        folder = index_dir(model_name)
        self.vectors = np.load(folder / "embeddings.npy")
        ids = json.loads((folder / "chunk_ids.json").read_text(encoding="utf-8"))
        if ids != [c["chunk_id"] for c in self.chunks]:
            raise RuntimeError("Index is out of date with chunks.jsonl: rerun index.py")
        self.model = SentenceTransformer(model_name)

    def _candidates(self, ticker):
        """Pre-filter: positions of the chunks to score (all of them, or one company's)."""
        if ticker is None:
            return np.arange(len(self.chunks))
        if ticker not in self.tickers:
            raise ValueError(f"Unknown ticker {ticker!r}. Known: {sorted(set(self.tickers.tolist()))}")
        return np.where(self.tickers == ticker)[0]

    def _top(self, positions, scores, k):
        """Best k as (chunk position, score) pairs. scores[j] belongs to positions[j]."""
        order = np.argsort(scores)[::-1][:k]
        return [(int(positions[j]), float(scores[j])) for j in order]

    def bm25_ranking(self, query, k, ticker=None):
        positions = self._candidates(ticker)
        scores = np.array(self.bm25.get_batch_scores(tokenize(query), positions.tolist()))
        return self._top(positions, scores, k)

    def vector_ranking(self, query, k, ticker=None):
        positions = self._candidates(ticker)
        q = self.model.encode(query, normalize_embeddings=True)
        scores = self.vectors[positions] @ q  # cosine similarity, only for the candidates
        return self._top(positions, scores, k)

    def bm25_search(self, query, k=5, ticker=None):
        return [(self.chunks[i], score) for i, score in self.bm25_ranking(query, k, ticker)]

    def vector_search(self, query, k=5, ticker=None):
        return [(self.chunks[i], score) for i, score in self.vector_ranking(query, k, ticker)]

    def hybrid_search(self, query, k=5, ticker=None, depth=50):
        """Take each method's top `depth`, then merge them with RRF."""
        bm25_top = [i for i, _ in self.bm25_ranking(query, depth, ticker)]
        vector_top = [i for i, _ in self.vector_ranking(query, depth, ticker)]
        fused = rrf([bm25_top, vector_top])[:k]
        return [(self.chunks[i], score) for i, score in fused]


def show(title, results):
    print(f"\n=== {title}")
    for chunk, score in results:
        preview = " ".join(chunk["text"].split())[:90]
        print(f"{score:7.3f}  {chunk['chunk_id']:32}  {preview}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("query")
    parser.add_argument("--ticker", type=str.upper, help="only search this company, e.g. AAPL")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()

    searcher = Searcher(args.model)
    show("BM25 (keywords)", searcher.bm25_search(args.query, ticker=args.ticker))
    show("Embeddings (meaning)", searcher.vector_search(args.query, ticker=args.ticker))
    show("Hybrid (RRF)", searcher.hybrid_search(args.query, ticker=args.ticker))
