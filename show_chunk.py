"""Print the full text of one chunk. Usage: python show_chunk.py AAPL_2026-11-03_item7_0007"""
import json, sys
sys.stdout.reconfigure(encoding="utf-8")
for line in open("data/chunks.jsonl", encoding="utf-8"):
    c = json.loads(line)
    if c["chunk_id"] == sys.argv[1]:
        print(c["text"])
        break
else:
    print("No chunk with that ID")