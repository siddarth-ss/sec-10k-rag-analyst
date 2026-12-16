# SEC 10-K RAG Analyst

Ask questions about SEC 10-K filings and get answers with citations to the exact passages they came from, or an honest "I don't know" when the filings don't contain the answer.

Built from scratch (no RAG framework) over the latest 10-Ks of **Apple, Microsoft, NVIDIA, JPMorgan and Walmart**, with a labeled evaluation set to measure every change.

## Results

Measured on a 30-question labeled eval set (`eval/questions.jsonl`):

| Metric | Result |
|---|---|
| Retrieval hit@5 (at least one labeled chunk in the top 5) | **74%** (20/27) |
| Answer accuracy (key figures checked by code) | **76%** (19/25) |
| Correct refusals on unanswerable questions | **3/3** |
| Hallucinated numbers | **0** |
| Median generation latency | ~2.0 s |

Every failure so far is an honest "I don't know" or a partial answer, not a made-up number.

**Known failure buckets** (from error analysis, see `DECISIONS.md`):
- **Financial tables** (5 of 7 failures, mostly NVIDIA): numbers inside tables retrieve poorly as text.
- **Vocabulary mismatch** (1): the question says "grow", the filing says "increased".
- **Two-company parsing** (1): a second company mentioned in passing is treated as a comparison.

## How it works

```mermaid
flowchart LR
    A[SEC EDGAR] --> B[fetch_10k.py]
    B --> C[parse_sections.py<br/>Items 1, 1A, 7, 8...]
    C --> D[chunk.py<br/>~1,000 chars, 150 overlap]
    D --> E[index.py<br/>bge-small embeddings]
    D --> F[BM25 keyword index]
    Q[Question] --> P[Query parsing<br/>ticker + cleaned query]
    P --> S[search.py<br/>hybrid: BM25 + vectors, RRF]
    E --> S
    F --> S
    S --> G[answer.py<br/>Claude, cited answer or I don't know]
    G --> API[api.py<br/>FastAPI POST /ask]
```

1. **Fetch** the latest 10-K for each company from SEC EDGAR.
2. **Parse** the filing into sections (Items) using the table of contents, with fallbacks for filings that structure it differently, and strip page noise (footers, page numbers).
3. **Chunk** each section into ~1,000-character pieces with 150 characters of overlap. Each chunk keeps its ticker, filing date, Item and a stable ID (3,415 chunks in total).
4. **Index** every chunk two ways: BM25 for exact keywords, and `BAAI/bge-small-en-v1.5` embeddings for meaning.
5. **Parse the question**: detect which companies it's about, filter to their chunks, and remove the company name from the search query (filings call themselves "the Company", so the name only adds noise).
6. **Search** with both methods and merge the rankings with Reciprocal Rank Fusion.
7. **Answer** with Claude, using only the retrieved chunks. Every claim cites a source `[n]`; if the chunks don't contain the answer, it says "I don't know".

Why each piece is built the way it is, including what failed first, is in [`DECISIONS.md`](DECISIONS.md).

## Quick start

```bash
git clone https://github.com/siddarth-ss/sec-10k-rag-analyst.git
cd sec-10k-rag-analyst
python -m venv .venv
source .venv/bin/activate          # Windows (Git Bash): source .venv/Scripts/activate
pip install -r requirements.txt
```

Create a `.env` file with your Anthropic API key (it's gitignored, never commit it):
```
ANTHROPIC_API_KEY=your-key-here
```

Build the data (the `data/` folder is not in the repo):
```bash
python fetch_10k.py
python parse_sections.py
python chunk.py
python index.py
```

Ask a question from the command line:
```bash
python answer.py "How much did Apple spend on R&D?"
```

Or run the API:
```bash
uvicorn api:app --reload
```
Then open http://127.0.0.1:8000/docs and try `POST /ask` with:
```json
{"question": "How much did Apple spend on R&D?"}
```

Run the evaluation:
```bash
python eval.py --limit 3     # quick smoke test
python eval.py               # full 30 questions
```

## Project structure

| File | Purpose |
|---|---|
| `fetch_10k.py` | Download the latest 10-K for each company from EDGAR |
| `parse_sections.py` | Split filings into Items, remove page noise |
| `chunk.py` | Split sections into overlapping chunks with metadata |
| `index.py` | Build the embedding index |
| `search.py` | BM25, vector and hybrid (RRF) search with a ticker pre-filter |
| `answer.py` | Query parsing, retrieval and cited answers with Claude |
| `api.py` | FastAPI service: `POST /ask`, `GET /health` |
| `eval.py` | Scores retrieval (hit@5), answers (key figures) and refusals; writes per-question traces |
| `eval/questions.jsonl` | 30 labeled questions with expected answers and relevant chunk IDs |
| `eval/results.jsonl` | Per-question traces from the latest eval run |
| `DECISIONS.md` | Design log: each problem, what failed, what changed, and the evidence |

## Roadmap

**v1.1 (next)**
- Agent with LangGraph: retry with a rewritten query when retrieval comes back empty
- Vector database in place of the in-memory index
- Tracing with Langfuse
- Docker and cloud deployment
- Comparison against a LlamaIndex baseline and RAGAS, on the same eval set

**v2**
- Text-to-SQL over structured XBRL financial data, to fix the table-retrieval failures
- Guardrails and NVIDIA NIM model serving
- More companies and prior-year filings