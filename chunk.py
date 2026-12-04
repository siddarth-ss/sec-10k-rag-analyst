"""Split each 10-K section file into overlapping chunks with metadata.

Usage:
    python chunk.py
"""
import json
import re
from pathlib import Path

SECTIONS_DIR = Path("data/sections")
OUT_FILE = Path("data/chunks.jsonl")
CHUNK_SIZE = 1000  # target max characters per chunk (~250 tokens)
OVERLAP = 150      # characters carried over from the previous chunk

FILENAME = re.compile(r"(\d+)_(\d{4}-\d{2}-\d{2})_10-K_item(\w+)\.txt")
TICKERS = {"320193": "AAPL", "789019": "MSFT", "1045810": "NVDA", "19617": "JPM", "104169": "WMT"}
COMPANIES = {
    "AAPL": "Apple Inc.",
    "MSFT": "Microsoft Corporation",
    "NVDA": "NVIDIA Corporation",
    "JPM": "JPMorgan Chase & Co.",
    "WMT": "Walmart Inc.",
}
# Standard SEC titles: the same for every company, unlike the titles in each filing.
ITEM_TITLES = {
    "1": "Business", "1A": "Risk Factors", "1B": "Unresolved Staff Comments",
    "1C": "Cybersecurity", "2": "Properties", "3": "Legal Proceedings",
    "4": "Mine Safety Disclosures", "5": "Market for Common Equity", "6": "Reserved",
    "7": "Management's Discussion and Analysis", "7A": "Market Risk Disclosures",
    "8": "Financial Statements", "9": "Changes in and Disagreements with Accountants",
    "9A": "Controls and Procedures", "9B": "Other Information",
    "9C": "Foreign Jurisdictions Disclosure", "10": "Directors and Corporate Governance",
    "11": "Executive Compensation", "12": "Security Ownership",
    "13": "Related Transactions and Director Independence",
    "14": "Principal Accountant Fees", "15": "Exhibits and Financial Statement Schedules",
    "16": "Form 10-K Summary",
}


def split_long(paragraph, size):
    """Split a paragraph longer than `size` at sentence ends (hard-cut if still too long)."""
    pieces, current = [], ""
    for sentence in re.split(r"(?<=[.!?])\s+", paragraph):
        if len(sentence) > size:  # e.g. a huge table row with no sentence ends
            if current:
                pieces.append(current)
                current = ""
            pieces.extend(sentence[i:i + size] for i in range(0, len(sentence), size))
        elif current and len(current) + 1 + len(sentence) > size:
            pieces.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}" if current else sentence
    if current:
        pieces.append(current)
    return pieces


def chunk_text(text, size=CHUNK_SIZE, overlap=OVERLAP):
    """Pack paragraphs into chunks of about `size` chars, with `overlap` chars repeated."""
    pieces = []
    for paragraph in text.split("\n\n"):
        pieces.extend(split_long(paragraph, size) if len(paragraph) > size else [paragraph])

    chunks, current = [], ""
    for piece in pieces:
        if current and len(current) + 2 + len(piece) > size:
            chunks.append(current)
            tail = current[-overlap:]
            tail = tail[tail.find(" ") + 1:]  # start the overlap at a word boundary
            current = f"{tail}\n\n{piece}"
        else:
            current = f"{current}\n\n{piece}" if current else piece
    if current:
        chunks.append(current)
    return chunks


if __name__ == "__main__":
    files = sorted(SECTIONS_DIR.glob("*_10-K_item*.txt"))
    total = 0
    with OUT_FILE.open("w", encoding="utf-8") as out:
        for path in files:
            match = FILENAME.fullmatch(path.name)
            if not match:
                print(f"Skipping unexpected file name: {path.name}")
                continue
            cik, filing_date, item = match.groups()
            item = item.upper()
            ticker = TICKERS[cik]
            text = path.read_text(encoding="utf-8")
            for i, chunk in enumerate(chunk_text(text)):
                record = {
                    "chunk_id": f"{ticker}_{filing_date}_item{item}_{i:04d}",
                    "ticker": ticker,
                    "company": COMPANIES[ticker],
                    "filing_date": filing_date,
                    "section": f"Item {item}",
                    "section_title": ITEM_TITLES.get(item, ""),
                    "chunk_index": i,
                    "text": chunk,
                    "char_count": len(chunk),
                    "source_file": path.name,
                }
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
                total += 1
    print(f"Wrote {total:,} chunks from {len(files)} section files to {OUT_FILE}")