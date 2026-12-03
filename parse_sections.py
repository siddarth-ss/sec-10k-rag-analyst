import re
import sys
import warnings
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString, Tag, XMLParsedAsHTMLWarning

sys.stdout.reconfigure(encoding="utf-8")
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

FILING = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/raw/320193_2026-11-03_10-K.htm")
OUT_DIR = Path("data/sections")
BLOCK_TAGS = {"div", "p", "li", "tr", "br", "table"}       # tags that start a new line
FOOTER = NOISE = [
    re.compile(r"^.+\| \d{4} Form 10-K \| \d+$"),         # Apple footer
    re.compile(r"^\d{1,3}$"),                             # bare page numbers
    re.compile(r"^Table of Contents$", re.IGNORECASE),    # NVIDIA page header
    re.compile(r"^Parts? [IV]+((,| and) [IV]+)*$", re.IGNORECASE) # "PART II", "Parts I and II", "PART II, III"  # "PART II", "Parts I and II"
]

def clean(text: str) -> str:
    """Collapse all whitespace (incl. special spaces) into single normal spaces."""
    return " ".join(text.split())


def clean_paragraphs(text: str) -> str:
    """Tidy each line, drop empty lines and page footers, separate paragraphs with a blank line."""
    lines = [clean(line) for line in text.split("\n")]
    return "\n\n".join(line for line in lines if line and not any(p.match(line) for p in NOISE))


ITEM_TEXT = re.compile(r"Item \d+[A-Z]?")
ITEM_ID = re.compile(r"item_?(\d+[a-z]?)(?:_|$)", re.IGNORECASE)


def item_name(link):
    """Return 'Item 7A' from the link text, or from the anchor ID as a fallback."""
    text = clean(link.get_text()).rstrip(".")
    if ITEM_TEXT.fullmatch(text):
        return text
    match = ITEM_ID.match(link["href"][1:])
    return f"Item {match.group(1).upper()}" if match else None


def toc_map(soup):
    sections = {}
    for link in soup.find_all("a", href=True):
        href = link["href"]
        if not href.startswith("#"):
            continue
        name = item_name(link)
        if name:
            sections.setdefault(name, href[1:])
    return sections


def extract(soup: BeautifulSoup, start_id: str, end_id: str | None) -> str:
    """Collect text from the start marker to the end marker (or end of document if end_id is None)."""
    start = soup.find(id=start_id)
    if start is None:
        raise ValueError(f"Start marker not found: {start_id}")
    parts = []
    for el in start.next_elements:
        if isinstance(el, Tag):
            if end_id is not None and el.get("id") == end_id:
                break
            if el.name in BLOCK_TAGS:
                parts.append("\n")          # new block → new line
        elif isinstance(el, NavigableString):
            parts.append(str(el))
    return clean_paragraphs("".join(parts))


if __name__ == "__main__":
    soup = BeautifulSoup(FILING.read_text(encoding="utf-8"), "lxml")
    sections = toc_map(soup)
    items = list(sections)
    print(f"Found {len(items)} items in the table of contents")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for i, name in enumerate(items):
        start_id = sections[name]
        end_id = sections[items[i + 1]] if i + 1 < len(items) else None  # last item runs to the end
        text = extract(soup, start_id, end_id)
        out = OUT_DIR / f"{FILING.stem}_{name.replace(' ', '').lower()}.txt"
        out.write_text(text, encoding="utf-8")
        print(f"{name:8} {len(text):>8,} chars  {text[:50]!r}")