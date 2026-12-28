# Engineering Decisions Log

## 2026-11-12: Retry loop wasted time on final failure

**Problem:** `fetch()` slept before giving up, even after the last attempt.

**What failed:** A failing request took ~16s to error out (2 + 4 + 8s of sleeps).

**What I changed:** Only sleep if another attempt is coming (`if attempt != retries`).

**Evidence:** Timed with a broken URL: ~16s → ~8s.

**Follow-up:** Don't retry 4xx errors like 404 at all; retry only 429 and 5xx (backlog).

## 2026-11-18: "Item 1A" appears 5 times in the 10-K

**Problem:** Needed to find where each section starts.

**What failed:** Searching for the first "Item 1A" hits the table of contents, not the section. Other matches are cross-references in the text.

**What I changed:** Used the table of contents links (`href="#id"`) to find each section's anchor; each section ends at the next item's anchor.

**Tradeoff:** Depends on a linked TOC → filings without one will need a heading-pattern fallback.

**Evidence:** grep showed 5 matches (1 TOC, 1 heading, 3 cross-references); anchor `_52` confirmed as the section start.

## 2026-11-19: Inconsistent item titles

**Problem:** "Item 12" and "Item 13" had no trailing period; other items did.

**What failed:** A strict regex would silently skip those items.

**What I changed:** Normalized titles with `.rstrip(".")` before matching.

**Evidence:** All 23 items found in the TOC map.

## 2026-12-02: Paragraph structure lost

**Problem:** Joining all text with spaces produced one giant line per section.

**What failed:** Recursive chunking splits on paragraph breaks first; with none, it cuts mid-sentence.

**What I changed:** Insert a newline at block tags (div, p, li, tr), then separate paragraphs with blank lines.

**Evidence:** Section files now have paragraph breaks.

## 2026-12-02: Page footers inside section text

**Problem:** "Apple Inc. | 2026 Form 10-K | 19" repeated after every page.

**What failed:** Footer noise would end up in chunks and embeddings.

**What I changed:** Regex removes lines matching `<company> | <year> Form 10-K | <page>`.

**Tradeoff:** Pattern is based on Apple's footer; other companies may format theirs differently.

**Evidence:** `grep -c "Form 10-K |"` on Item 1A → 0.

## 2026-12-03: Microsoft TOC links have titles, not item numbers

**Problem:** MSFT parsed 0 items from the table of contents.

**What failed:** Link text is "Business", not "Item 1", so the `Item \d+` regex never matched.

**What I changed:** Fall back to the anchor ID when the link text doesn't match (`#item_1_business` → Item 1).

**Tradeoff:** Relies on companies using descriptive IDs; Apple's IDs are random, so the fallback never fires there (no change to Apple's output).

**Evidence:** MSFT now parses 23 items. Caught `#item5_market...` (no underscore) → regex uses `item_?`.

## 2026-12-03: Page noise differs by company

**Problem:** The Apple-only footer regex missed other companies' page numbers (WMT, NVDA, MSFT), "Table of Contents" (NVDA), "Parts I and II" (JPM) and "PART II, III" (MSFT).

**What failed:** Noise would end up in chunks and embeddings.

**What I changed:** Replaced the single footer regex with a NOISE list of patterns.

**Tradeoff:** Dropping bare 1–3 digit lines could drop a lone number in a table; low risk because cells in a row join into one line.

**Evidence:** `grep` for all noise patterns across all 5 companies' section files → 0 matches.

## 2026-12-03: JPM puts MD&A and financials after Item 15

**Problem:** JPM Item 7 = 396 chars ("see pages…"); Item 15 = 995K chars (the full annual report).

**What failed:** Nothing for retrieval by text; only an "Item 7" metadata filter would miss JPM's MD&A.

**What I changed:** Nothing yet. Kept JPM as-is for the MVP.

**Tradeoff:** Section metadata is less precise for JPM. Alternative: split Item 15 by its own headings (~half a day).

**Evidence:** Next: add 2 JPM MD&A questions to the eval. If they fail → split Item 15.

## 2026-12-03: NVIDIA Item 8 points to Item 15

**Problem:** NVDA Item 8 = 207 chars.

**What failed:** Nothing. NVIDIA's financial statements live in Item 15, by design.

**What I changed:** Nothing. Logged so retrieval for NVIDIA financials includes Item 15.

**Evidence:** NVDA Item 15 = 105K chars, containing the financial statements.

## 2026-12-04: Chunking strategy

**Problem:** Sections are too long to retrieve or send to the LLM (NVDA Item 1A = 115K chars).

**What failed:** Whole sections as retrieval units would bury the answer, cost more tokens, and make citations vague ("somewhere in Item 1A").

**What I changed:** Recursive split (paragraph → sentence → hard cut) into chunks of ≤1,000 chars with 150-char overlap starting at a word boundary. Metadata on every chunk; deterministic `chunk_id` (`TICKER_DATE_itemX_NNNN`). Embeddings kept out of `chunks.jsonl` so embedding models can be swapped without re-chunking.

**Tradeoff:** 1,000 chars is a starting point, not tuned; the eval will compare sizes. Tiny chunks (min 15 chars) kept because short sections like "None." are real answers.

**Evidence:** 3,415 chunks; max 1,150 (1,000 + overlap), min 15; average 835, median 897. JPM = 1,638 (48%) because of its Item 15 → need a cross-company eval question to check that JPM doesn't crowd out other companies.

## 2026-12-07: Retrieval baseline (BM25 vs embeddings)

**Problem:** Needed a first retriever and a baseline to compare improvements against.

**What failed:** "How much did Apple spend on R&D?" returned 0/5 Apple chunks with BM25 and 1/5 (wrong table: cost of sales) with embeddings; the rest were Microsoft, NVIDIA and JPM. Apple's 10-K calls itself "the Company", so "Apple" barely appears; Microsoft's R&D table matched the keywords. Flattened financial tables embed poorly.

**What I changed:** Built BM25 (rank-bm25) + embedding search (bge-small-en-v1.5, exact numpy cosine; 3,415 × 384 ≈ 5 MB). `index.py --model` saves one index per model; `search.py` checks the index matches `chunks.jsonl`.

**Tradeoff:** No vector DB yet; exact search is ~1 ms at this size. Vector DB swap planned for v1.1 as a measured experiment.

**Evidence:** NVIDIA export controls: 4/5 overlap between methods, all NVIDIA Item 1A. Walmart cybersecurity: 10/10 Walmart (rare company name helps). Apple R&D: failed → next: filter by ticker before scoring, plus hybrid RRF (scores are on different scales: BM25 14–20 vs cosine 0.80–0.85).

## 2026-12-08: Metadata pre-filter + hybrid RRF

**Problem:** Apple R&D query returned other companies' chunks (Dec 7 baseline: 0/5 and 1/5 Apple).

**What failed:** After filtering, still no answer in the top 5: the word "apple" now matched product chunks ("Apple-branded") and filler words ("how much did") added noise.

**What I changed:** `--ticker` pre-filter that selects the company's chunk positions, then scores only those (BM25 `get_batch_scores`, vector row slice). Hybrid search: top 50 from each retriever, merged with Reciprocal Rank Fusion (k=60).

**Tradeoff:** Ticker is passed manually for now; query parsing (ticker extraction + removing the company name from the query) comes next. Pre-filter over masking: same results, scales with company size instead of corpus size.

**Evidence:** "research and development expense" --ticker AAPL → the answer chunk (item7_0011: R&D $45,765M, +32%) is #1 in BM25, embeddings and hybrid (RRF 0.033, the max). The raw question with the filter still missed it. Backlog: table cells are joined without spaces ("development$45,765").

## 2026-12-09: Answer generation with Claude + query parsing

**Problem:** Needed cited answers from retrieved chunks, and the ticker had to come from the question itself.

**What failed:** (1) `response.content[0].text` crashed: the model returned a thinking block first. (2) Answers were cut off at max_tokens=800 (thinking tokens count toward output). (3) Comparison question missed Apple's R&D chunk with 2 chunks per company.

**What I changed:** `parse_query` maps company names to tickers with word-boundary regex and removes them from the search text. Prompt: numbered `<document>` tags with source labels, answer only from excerpts, cite [n], say "I don't know", treat documents as data (prompt-injection defense). Filter response blocks by type; max_tokens 2000 + warning on `stop_reason == "max_tokens"`; min 3 chunks per company for comparisons. JSON log per request.

**Tradeoff:** Lookup-table parsing only knows 5 companies and their aliases; an LLM parser would handle unusual names but costs a call.

**Evidence:** Apple R&D answered correctly ($45,765M, +32%, cited the MD&A chunk). "Favorite customer" → correct refusal. Comparison: 2/company → honest "don't know" for Apple; 3/company → full correct comparison, Apple's MD&A chunk was its #3 result. Latency: retrieval ~0.02s vs generation 2–6s.

## 2026-12-14: First eval run (baseline)

**Problem:** Needed a measured baseline instead of judging the system one query at a time.

**What failed:** First run scored  hit@5 63% / answers 68%, but 3 "failures" were eval bugs: missing ground-truth chunks (q08, q23, q27 had other valid chunks) and a scorer too strict on units ($57.0B vs $57,048M; "more than 10,900" vs 10,955).

**What I changed:** eval.py:  hit@5 against labeled chunk IDs, code-checked key numbers, refusal check, per-question traces in eval/results.jsonl. Fixed labels after verifying each chunk; added `accept_numbers` for questions with several valid figures.

**Tradeoff:** Number matching is strict by design; each failure is checked by eye. Summary questions still need an LLM judge.

**Evidence:** Corrected baseline: hit@5  74% (20/27), answers 76% (19/25), refusals 3/3, 0 hallucinated numbers. JPM 4/4 (no need to split Item 15). Biggest failure bucket: NVIDIA financial tables (5/7 failures).

## 2026-12-15: FastAPI service

**Problem:** The pipeline only ran from the command line, so no other program (a frontend, an agent, a deploy target) could use it.

**What failed:** Nothing broke, but a first design that created the Searcher inside the endpoint would have reloaded the embedding model and index on every request (several seconds each).

**What I changed:** Added api.py with FastAPI: `POST /ask` and `GET /health`. The Searcher and Claude client load once at startup (lifespan). Pydantic models validate the request (question 3–500 chars) and fix the response shape (answer, 5 sources with chunk ID/ticker/score/preview, timing, tokens). The endpoint is a plain `def` because `answer()` blocks, so FastAPI runs it in a worker thread.

**Tradeoff:** No auth, rate limiting or error handling for model failures yet (a Claude API error returns a generic 500). Fine for local use; needed before deployment in v1.1.

**Evidence:** 200 OK on an Apple R&D question with AAPL sources; invalid input (empty question) correctly rejected with 422.

## 2026-12-17: Hand-written tool-calling agent loop

**Problem:** The pipeline answered in one fixed pass (parse → search → answer), so it couldn't search again, rewrite a weak query, or handle multi-company questions flexibly.

**What failed:** One run copied a citation ID incorrectly (`NVDA_2026-02_25_...`), so the model can't be trusted to reproduce IDs exactly.

**What I changed:** agent_loop.py: Claude gets the search tool, decides tickers and queries, and loops on `stop_reason == "tool_use"`, returning `tool_result` blocks linked by `tool_use_id`. Tested on 3 questions.

**Tradeoff:** More flexible but slower, costs more tokens, and is less predictable than the fixed pipeline. Not yet measured on eval.py.

**Evidence:** Claude chose tickers itself, rewrote queries, searched AAPL and MSFT in parallel, searched twice for "NVIDIA 2030" and then correctly said "I don't know". The citation bug means the v1.1 graph needs a check node that validates cited IDs against chunks.jsonl.

## 2026-12-17: Vector database choice: Qdrant

**Problem:** Exact numpy search over 3,415 chunks is fine now but won't scale, and BM25 lives in a separate in-memory index.

**What failed:** Nothing yet; this is a planned swap.

**What I changed:** Chose Qdrant: ticker filtering and hybrid (sparse BM25 + dense) search in one engine, runs locally in Docker. The swap goes behind the existing Searcher interface.

**Tradeoff:** pgvector appears in more job posts; Milvus is the NVIDIA GPU-index story. Qdrant adds a service to run.

**Evidence:** Acceptance rule: re-run eval.py after the swap; original-30 hit@5 must stay ≥ 74%, plus a latency check.

## 2026-12-21: Eval set expanded to 45 questions

**Problem:** 30 questions under-tested known weak spots: only 2 comparisons, 3 refusals, no summaries for a judge, no wording edge cases.

**What failed:** While labeling, found 4 incomplete labels in the original set (q02, q03, q16, q23 listed 1–3 chunks when 2–7 contain the answer), and a scorer bug: compare questions without $ amounts checked only the first number.

**What I changed:** Added q31–q45 (4 table lookups, 3 unanswerable incl. distractors, 3 compare, 3 summary, 2 edge cases), labeled from the filing text: find the figure by concept, then grep the figure itself to collect every chunk that contains it. Original 30 left unchanged as the baseline.

**Tradeoff:** The harder set lowers the headline score; original-30 and all-45 are now reported separately.

**Evidence:** Original 30 unchanged at hit@5 74% (20/27), answers 76%. New 15: hit@5 58% (7/12). All 45: hit@5 69% (27/39), answers 73% (27/37). Refusals 6/6.

## 2026-12-21: Kept Claude Haiku as the answer model

**Problem:** New compare and summary questions failed; considered switching Haiku to Sonnet.

**What failed:** Traces showed the failures happen before the model runs: Walmart says "associates", not "employees" (q38); "net income" and "total revenue" retrieved per-share notes and growth text instead of income-statement tables (q39, q40); each company gets 3 chunks from a generic query with names removed.

**What I changed:** Nothing in the model. Fixing retrieval instead: per-company rewritten searches in the LangGraph agent, and Text2SQL for figures.

**Tradeoff:** A stronger model might phrase answers better, but can't answer from chunks that don't contain the answer.

**Evidence:** Company parsing (rule-based) was correct in all 3 traces. Haiku refused honestly when evidence was missing and labeled its own estimates as estimates, so still 0 hallucinated numbers.

## 2026-12-22: Label fix and compare scoring fix

**Problem:** Labeling q31–q45 showed 4 original questions (q02, q03, q16, q23) listed only some of the chunks containing their answer, and compare questions without $ amounts checked only one company's number.

**What failed:** Nothing visible in the scores yet; both issues could hide or fake results.

**What I changed:** Added the missing chunk IDs to q02, q03, q16, q23. key_numbers() now requires two numbers for every compare question, $ or not. Added "summary" to the judge types. eval.py prints baseline-30 separately from all questions.

**Tradeoff:** Editing the baseline's labels means the 74% is re-checked, not frozen; done in a separate commit with its effect recorded.

**Evidence:** Re-scoring the Dec 21 run with the fixed labels left baseline hit@5 unchanged at 20/27 (74%): q16 is a real retrieval miss, not a labeling miss.

## 2026-12-23: Evals gated in CI (GitHub Actions)

**Problem:** Scoring and retrieval were checked by hand. A code change could quietly break the grader or lower hit@5 (the compare-scoring bug went unnoticed until traced by hand).

**What failed:** Nothing yet; this is prevention. requirements.txt had a merged line (python-dotenvfastapi) that would have broken any CI install.

**What I changed:** 6 pytest tests for the scoring logic (key_numbers, contains_number, score). eval.py exits 1 if baseline-30 hit@5 < GATE_HIT5 (0.74), on full runs only. GitHub Actions: tests on every push; eval on PRs to main and manual runs, only after tests pass, with the API key as a secret and traces uploaded as an artifact. Branch protection on main requires both checks, no bypass.

**Tradeoff:** Each PR eval costs a few cents and ~5 min. The gate uses hit@5 (retrieval, no LLM, stable) rather than answer accuracy (LLM wording varies). Zero margin: losing one hit fails the gate.

**Evidence:** Fail path tested locally (threshold raised → exit code 1). PR #1: both checks green on Linux; gate passed (≥ 74%).

## 2026-12-23: Froze the eval corpus in the repo

**Problem:** CI needs chunks.jsonl and the embeddings, but data/ was gitignored.

**What failed:** Rebuilding in CI was the plan, but fetch_10k.py downloads each company's latest 10-K. Once NVIDIA files its next 10-K (~late Feb), CI would chunk a different filing, chunk IDs would change, and the NVDA labels would break.

**What I changed:** Committed only data/chunks.jsonl (3.8 MB) and data/index_bge-small-en-v1.5/ (5.2 MB); the rest of data/ stays ignored (data/* with ! exceptions). Question embeddings are still computed live; the bge model is cached in CI.

**Tradeoff:** ~9 MB in git, and the corpus never updates on its own. Moving to newer filings is a deliberate re-label + commit.

**Evidence:** The CI eval on the frozen corpus passed the gate on its first run.