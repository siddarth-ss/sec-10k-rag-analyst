"""Run the labeled eval set through the full pipeline and score it.

Usage:
    python eval.py                 # all questions
    python eval.py --limit 3       # quick smoke test on the first 3
    python eval.py --model <name>  # e.g. compare a different Claude model

Scores per question:
  hit@5      - is any labeled relevant chunk in the retrieved top 5? (retrieval, no LLM)
  correct    - does the answer contain the expected key number? (lookups / JPM / compare)
  refused    - did it say "I don't know"? (should be yes only for unanswerable questions)
Summary questions (risk, edge_case) get hit@5 here; their answers are judged separately.
"""
import argparse
import json
import re
import sys
from pathlib import Path

import anthropic

from answer import MODEL, answer
from search import Searcher

sys.stdout.reconfigure(encoding="utf-8")

QUESTIONS = Path("eval/questions.jsonl")
RESULTS = Path("eval/results.jsonl")
NUMBER_TYPES = {"lookup", "jpm_mdna", "compare"}
JUDGE_TYPES = {"risk", "edge_case", "summary"}
BASELINE_IDS = {f"q{i:02d}" for i in range(1, 31)}   # q01–q30: the frozen Dec 14 baseline
GATE_HIT5 = 0.74 


def key_numbers(expected, qtype):
    """The numbers an answer must contain. Dollar amounts first; otherwise plain numbers."""
    n = 2 if qtype == "compare" else 1
    dollars = re.findall(r"\$([\d,]+(?:\.\d+)?)", expected)
    if dollars:
        return dollars[:n]
    plain = re.findall(r"\d[\d,]*(?:\.\d+)?", expected)
    return plain[:n]


def contains_number(text, number):
    """True if `number` appears in `text` as a whole number (commas ignored)."""
    clean_text = text.replace(",", "")
    clean_num = number.replace(",", "")
    return re.search(rf"(?<![\d.]){re.escape(clean_num)}(?![\d])", clean_text) is not None


def refused(text):
    t = text.lower()
    return "don't know" in t or "do not know" in t or "don’t know" in t


def score(q, text, retrieved):
    relevant = q["relevant_chunk_ids"]
    row = {
        "hit@5": (any(c in retrieved for c in relevant) if relevant else None),
        "refused": refused(text),
        "correct": None,
        "missing_numbers": [],
    }
    if q["type"] == "unanswerable":
        row["correct"] = row["refused"]
    elif q.get("accept_numbers"):
        row["correct"] = any(contains_number(text, n) for n in q["accept_numbers"])
    elif q["type"] in NUMBER_TYPES:
        nums = key_numbers(q["expected_answer"], q["type"])
        row["missing_numbers"] = [n for n in nums if not contains_number(text, n)]
        row["correct"] = bool(nums) and not row["missing_numbers"]
    return row


def pct(values):
    values = [v for v in values if v is not None]
    return f"{sum(values)}/{len(values)} ({100 * sum(values) / len(values):.0f}%)" if values else "-"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--model", default=MODEL)
    args = parser.parse_args()

    questions = [json.loads(l) for l in QUESTIONS.open(encoding="utf-8") if l.strip()][: args.limit]
    searcher, client = Searcher(), anthropic.Anthropic()

    rows = []
    with RESULTS.open("w", encoding="utf-8") as out:
        for q in questions:
            text, results, log = answer(q["question"], searcher, client, args.model)
            row = {
                "id": q["id"], "type": q["type"], "question": q["question"],
                "tickers": log["tickers"], "search_query": log["search_query"],
                "retrieved": log["chunk_ids"], "relevant": q["relevant_chunk_ids"],
                **score(q, text, log["chunk_ids"]),
                "expected": q["expected_answer"], "answer": text,
                "retrieval_s": log["retrieval_s"], "generation_s": log["generation_s"],
                "input_tokens": log["input_tokens"], "output_tokens": log["output_tokens"],
                "model": args.model,
            }
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            rows.append(row)
            mark = {True: "✅", False: "❌", None: "··"}
            print(f"{q['id']} {q['type']:12} hit {mark[row['hit@5']]}  answer {mark[row['correct']]}"
                  + (f"  missing {row['missing_numbers']}" if row["missing_numbers"] else "")
                  + ("  (judge)" if q["type"] in JUDGE_TYPES else ""))

    print("\n=== Summary by type")
    for t in sorted({r["type"] for r in rows}):
        rs = [r for r in rows if r["type"] == t]
        print(f"{t:12} n={len(rs):2}  hit@5 {pct([r['hit@5'] for r in rs]):12}  answer {pct([r['correct'] for r in rs])}")    
    print(f"{'ALL':12} n={len(rows):2}  hit@5 {pct([r['hit@5'] for r in rows]):12}  answer {pct([r['correct'] for r in rows])}")
    base = [r for r in rows if r["id"] in BASELINE_IDS]
    print(f"{'BASELINE-30':12} n={len(base):2}  hit@5 {pct([r['hit@5'] for r in base]):12}  answer {pct([r['correct'] for r in base])}")
    false_refusals = [r["id"] for r in rows if r["type"] != "unanswerable" and r["refused"]]
    print(f"\nFalse refusals (said 'I don't know' to an answerable question): {false_refusals or 'none'}")
    gen = sorted(r["generation_s"] for r in rows)
    print(f"Generation latency: median {gen[len(gen) // 2]:.1f}s, max {gen[-1]:.1f}s | "
          f"tokens in/out: {sum(r['input_tokens'] for r in rows):,}/{sum(r['output_tokens'] for r in rows):,}")
    print(f"Per-question traces saved to {RESULTS}")
    
    if args.limit is None:
        base_hits = [r["hit@5"] for r in base if r["hit@5"] is not None]
        base_rate = sum(base_hits) / len(base_hits)
        if base_rate < GATE_HIT5:
            print(f"\nGATE FAILED: baseline-30 hit@5 {base_rate:.0%} < {GATE_HIT5:.0%}")
            sys.exit(1)
        print(f"\nGATE PASSED: baseline-30 hit@5 {base_rate:.0%} >= {GATE_HIT5:.0%}")