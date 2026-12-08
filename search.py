"""Search the chunks with BM25 (keywords) and embeddings (meaning), side by side.

Usage:
    python search.py "What are NVIDIA's risks from export controls?"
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


class Searcher:
    def __init__(self, model_name=DEFAULT_MODEL):
        self.chunks = [json.loads(line) for line in CHUNKS.open(encoding="utf-8")]
        self.bm25 = BM25Okapi([tokenize(c["text"]) for c in self.chunks])

        folder = index_dir(model_name)
        self.vectors = np.load(folder / "embeddings.npy")
        ids = json.loads((folder / "chunk_ids.json").read_text(encoding="utf-8"))
        if ids != [c["chunk_id"] for c in self.chunks]:
            raise RuntimeError("Index is out of date with chunks.jsonl: rerun index.py")
        self.model = SentenceTransformer(model_name)

    def bm25_search(self, query, k=5):
        scores = self.bm25.get_scores(tokenize(query))
        top = np.argsort(scores)[::-1][:k]
        return [(self.chunks[i], float(scores[i])) for i in top]

    def vector_search(self, query, k=5):
        q = self.model.encode(query, normalize_embeddings=True)
        scores = self.vectors @ q  # cosine similarity with every chunk at once
        top = np.argsort(scores)[::-1][:k]
        return [(self.chunks[i], float(scores[i])) for i in top]


def show(title, results):
    print(f"\n=== {title}")
    for chunk, score in results:
        preview = " ".join(chunk["text"].split())[:90]
        print(f"{score:7.3f}  {chunk['chunk_id']:32}  {preview}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("query")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()

    searcher = Searcher(args.model)
    show("BM25 (keywords)", searcher.bm25_search(args.query))
    show("Embeddings (meaning)", searcher.vector_search(args.query))
