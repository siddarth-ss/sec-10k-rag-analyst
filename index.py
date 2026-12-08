"""Embed every chunk and save the vectors for search.

Usage:
    python index.py                              # default model
    python index.py --model all-MiniLM-L6-v2     # compare another model
"""
import argparse
import json
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

CHUNKS = Path("data/chunks.jsonl")
DEFAULT_MODEL = "BAAI/bge-small-en-v1.5"


def index_dir(model_name):
    """One folder per model, e.g. data/index_bge-small-en-v1.5/"""
    return Path("data") / f"index_{model_name.split('/')[-1]}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()

    chunks = [json.loads(line) for line in CHUNKS.open(encoding="utf-8")]
    model = SentenceTransformer(args.model)
    vectors = model.encode(
        [c["text"] for c in chunks],
        batch_size=64,
        show_progress_bar=True,
        normalize_embeddings=True,  # unit length, so cosine similarity = dot product
    )

    out = index_dir(args.model)
    out.mkdir(parents=True, exist_ok=True)
    np.save(out / "embeddings.npy", vectors.astype(np.float32))
    (out / "chunk_ids.json").write_text(json.dumps([c["chunk_id"] for c in chunks]), encoding="utf-8")
    print(f"Saved {vectors.shape[0]:,} vectors of {vectors.shape[1]} dims to {out}")
