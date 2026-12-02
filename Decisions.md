\# Engineering Decisions Log



\## 2026-11-12: Retry loop wasted time on final failure

\*\*Problem:\*\* `fetch()` slept before giving up, even after the last attempt.

\*\*What failed:\*\* A failing request took \~16s to error out (2 + 4 + 8s of sleeps).

\*\*What I changed:\*\* Only sleep if another attempt is coming (`if attempt != retries`).

\*\*Evidence:\*\* Timed with a broken URL: \~16s → \~8s.

\*\*Follow-up:\*\* Don't retry 4xx errors like 404 at all; retry only 429 and 5xx (backlog).



\## 2026-11-18: "Item 1A" appears 5 times in the 10-K

\*\*Problem:\*\* Needed to find where each section starts.

\*\*What failed:\*\* Searching for the first "Item 1A" hits the table of contents, not the section. Other matches are cross-references in the text.

\*\*What I changed:\*\* Used the table of contents links (`href="#id"`) to find each section's anchor; each section ends at the next item's anchor.

\*\*Tradeoff:\*\* Depends on a linked TOC → filings without one will need a heading-pattern fallback.

\*\*Evidence:\*\* grep showed 5 matches (1 TOC, 1 heading, 3 cross-references); anchor `\_52` confirmed as the section start.



\## 2026-11-19: Inconsistent item titles

\*\*Problem:\*\* "Item 12" and "Item 13" had no trailing period; other items did.

\*\*What failed:\*\* A strict regex would silently skip those items.

\*\*What I changed:\*\* Normalized titles with `.rstrip(".")` before matching.

\*\*Evidence:\*\* All 23 items found in the TOC map.



\## 2026-12-02: Paragraph structure lost

\*\*Problem:\*\* Joining all text with spaces produced one giant line per section.

\*\*What failed:\*\* Recursive chunking splits on paragraph breaks first; with none, it cuts mid-sentence.

\*\*What I changed:\*\* Insert a newline at block tags (div, p, li, tr), then separate paragraphs with blank lines.

\*\*Evidence:\*\* Section files now have paragraph breaks.



\## 2026-12-02: Page footers inside section text

\*\*Problem:\*\* "Apple Inc. | 2026 Form 10-K | 19" repeated after every page.

\*\*What failed:\*\* Footer noise would end up in chunks and embeddings.

\*\*What I changed:\*\* Regex removes lines matching `<company> | <year> Form 10-K | <page>`.

\*\*Tradeoff:\*\* Pattern is based on Apple's footer; other companies may format theirs differently.

\*\*Evidence:\*\* `grep -c "Form 10-K |"` on Item 1A → 0.

