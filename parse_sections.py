import re
import sys
import warnings
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString, Tag, XMLParsedAsHTMLWarning

sys.stdout.reconfigure(encoding="utf-8")
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

FILING = Path("data/raw/320193_2026-11-03_10-K.htm")
OUT_DIR = Path("data/sections")
WANTED = ["Item 1A", "Item 7"]


def clean(text: str) -> str:
    """Collapse all whitespace (incl. special spaces) into single normal spaces."""
    return " ".join(text.split())


def toc_map(soup: BeautifulSoup) -> dict[str, str]:
    """Return {'Item 1': 'anchor_id', 'Item 1A': 'anchor_id', ...} in document order."""
    sections = {}
    for link in soup.find_all("a", href=True):
        href = link["href"]
        title = clean(link.get_text()).rstrip(".")  # "Item 12" and "Item 1A." -> same format
        if href.startswith("#") and re.fullmatch(r"Item \d+[A-Z]?", title):
            sections.setdefault(title, href[1:])    # keep the first link per item
    return sections


def extract(soup: BeautifulSoup, start_id: str, end_id: str) -> str:
    """Collect all text between the start marker and the end marker."""
    start = soup.find(id=start_id)
    if start is None:
        raise ValueError(f"Start marker not found: {start_id}")
    parts = []
    for el in start.next_elements:
        if isinstance(el, Tag) and el.get("id") == end_id:
            break
        if isinstance(el, NavigableString):
            parts.append(str(el))
    return clean(" ".join(parts))


if __name__ == "__main__":
    soup = BeautifulSoup(FILING.read_text(encoding="utf-8"), "lxml")
    sections = toc_map(soup)
    items = list(sections)  # ordered item names
    print(f"Found {len(items)} items in the table of contents")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name in WANTED:
        start_id = sections[name]
        end_id = sections[items[items.index(name) + 1]]  # next item = end marker
        text = extract(soup, start_id, end_id)
        out = OUT_DIR / f"{FILING.stem}_{name.replace(' ', '').lower()}.txt"
        out.write_text(text, encoding="utf-8")
        print(f"{name}: {len(text):,} chars -> {out}")
        print(f"   starts: {text[:60]!r}")
        print(f"   ends:   {text[-60:]!r}")