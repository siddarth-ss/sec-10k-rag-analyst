# SEC 10-K RAG Analyst

An AI analyst that answers questions about company annual reports (SEC 10-K filings), grounded in the source documents, with citations.

## Architecture
EDGAR ingestion → section parsing → chunking with metadata → hybrid retrieval (BM25 + embeddings, RRF, ticker pre-filter) → cited answers with Claude → eval suite → FastAPI

Engineering decisions and lessons learned: [DECISIONS.md](DECISIONS.md)

## Roadmap
### MVP (target: Dec 15, 2026)
- [x] EDGAR ingestion with rate limiting and retries (5 companies: AAPL, MSFT, NVDA, JPM, WMT)
- [x] Section parsing (TOC anchors with ID fallback, page-noise filtering)
- [x] Chunking with metadata (3,415 chunks) + embeddings
- [x] Hybrid retrieval: BM25 + embeddings, Reciprocal Rank Fusion, ticker pre-filter
- [x] Query parsing + cited answers with Claude ("I don't know" when unsupported)
- [x] 30-question labeled eval set
- [ ] Eval run: retrieval recall, answer correctness, refusals
- [ ] FastAPI endpoint

### v1.1 (target: Dec 31, 2026)
- [ ] Agent loop (plain Python → LangGraph)
- [ ] Vector database (measured against exact search)
- [ ] Docker + deployment, tests + CI
- [ ] Tracing (OpenTelemetry → Langfuse)

### v2
- [ ] Multi-agent comparison (orchestrator + workers, measured on the eval set)
- [ ] MCP server exposing analyst tools
- [ ] Voice interface
- [ ] Text2SQL over XBRL financial data
- [ ] Guardrails (NVIDIA NeMo) + NIM

## Status
🚧 In active development