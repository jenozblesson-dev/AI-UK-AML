"""Story 3: turn the downloaded files into plain text, and report the size (UK-DAT-04, 05).

Run it from the project folder with:   python clean.py

What it does, in plain words:
1. For each source in sources.json, reads its files in Source documents/raw/<id>/.
2. Keeps only the text people read. From legislation pages it removes the
   site's menus and page code, the amendment notes ("Textual Amendments"),
   the amendment markers such as "F1", the square brackets that show changed
   words, and the "U.K." extent labels. From GOV.UK pages it keeps the page
   title and body. From the PDF it takes the text of each page.
3. Writes one clean file per source to Source documents/clean/<id>.txt. The same raw
   files always give exactly the same clean files.
4. Writes Source documents/size-report.md with characters and words per source and in total.
5. If the total is under 1,500,000 characters, it writes a question in
   questions.md and stops (C25).

Tools: Python's own HTML reader, and pypdf, a small PDF text reader that the
specification allows.
"""
import json
import re
import sys
import unicodedata
from html.parser import HTMLParser
from pathlib import Path

from places import DOCUMENTS_FOLDER

PROJECT = Path(__file__).resolve().parent
SOURCES = PROJECT / "sources.json"
RAW = DOCUMENTS_FOLDER / "raw"
CLEAN = DOCUMENTS_FOLDER / "clean"
REPORT = DOCUMENTS_FOLDER / "size-report.md"
QUESTIONS = PROJECT / "questions.md"
SMALLEST_TOTAL = 1_500_000

# Parts of a legislation page that are not the law's own words.
SKIP_CLASSES = {"LegAnnotations", "LegCommentaryLink", "LegChangeDelimiter",
                "LegExtentRestriction", "LegAnnotationsGroupHeading", "LegCommentaryItem"}
SKIP_TAGS = {"script", "style", "head", "noscript", "nav", "form", "button"}
BLOCK_TAGS = {"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "br",
              "table", "ul", "ol", "dd", "dt", "blockquote", "section"}
EMPTY_TAGS = {"br", "img", "meta", "link", "hr", "input", "col", "area", "base", "wbr", "source"}


class TextOnly(HTMLParser):
    """Reads HTML and keeps only the readable words.

    keep_inside: if given, only text inside the element with this id is kept
    (for legislation pages, the law itself sits in id="viewLegSnippet").
    """

    def __init__(self, keep_inside=None):
        super().__init__(convert_charrefs=True)
        self.keep_inside = keep_inside
        self.stack = []          # open elements: (tag, skip?, is the kept area?)
        self.parts = []

    def _skipping(self):
        return any(skip for _, skip, _ in self.stack)

    def _inside_kept_area(self):
        return self.keep_inside is None or any(area for _, _, area in self.stack)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = set((a.get("class") or "").split())
        if tag in BLOCK_TAGS:
            self.parts.append("\n")
        elif tag in ("span", "td", "th"):
            self.parts.append(" ")       # keeps "(a)" apart from the next word
        if tag in EMPTY_TAGS:
            return
        skip = tag in SKIP_TAGS or bool(classes & SKIP_CLASSES)
        area = self.keep_inside is not None and a.get("id") == self.keep_inside
        self.stack.append((tag, skip, area))

    def handle_endtag(self, tag):
        if tag in BLOCK_TAGS:
            self.parts.append("\n")
        elif tag in ("span", "td", "th"):
            self.parts.append(" ")
        for i in range(len(self.stack) - 1, -1, -1):   # close up to the matching tag
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if self._inside_kept_area() and not self._skipping():
            # In HTML a line break inside a paragraph is only a space.
            self.parts.append(data.replace("\r", " ").replace("\n", " "))

    def text(self):
        return "".join(self.parts)


def tidy(text):
    """Same spacing rules for every source: one space between words, no empty lines."""
    text = unicodedata.normalize("NFC", text).replace("\xa0", " ")
    lines = [re.sub(r"[ \t\r\f\v]+", " ", line).strip() for line in text.split("\n")]
    return "\n".join(line for line in lines if line) + "\n"


def html_to_text(html, keep_inside=None):
    reader = TextOnly(keep_inside)
    reader.feed(html)
    reader.close()
    return reader.text()


def pdf_to_text(path):
    from pypdf import PdfReader          # loaded only when a PDF is cleaned
    return "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)


def clean_source(source):
    """Return the clean text of one source from its raw files, in a fixed order."""
    folder = RAW / source["id"]
    pieces = []
    for path in sorted(folder.iterdir()):
        if path.name in ("manual.json", "publication.json"):
            continue                      # these are only lists of the real pages
        if path.suffix == ".htm":
            pieces.append(html_to_text(path.read_text(encoding="utf-8"), keep_inside="viewLegSnippet"))
        elif path.suffix == ".json":
            page = json.loads(path.read_text(encoding="utf-8"))
            body = page.get("details", {}).get("body") or ""
            pieces.append(page.get("title", "") + "\n" + html_to_text(body))
        elif path.suffix == ".pdf":
            pieces.append(pdf_to_text(path))
    return tidy("\n".join(pieces))


def main():
    settings = json.loads(SOURCES.read_text(encoding="utf-8"))
    CLEAN.mkdir(parents=True, exist_ok=True)
    rows, missing = [], []
    for source in settings["sources"]:
        if not (RAW / source["id"]).is_dir() or not any((RAW / source["id"]).iterdir()):
            missing.append(source["id"])
            rows.append((source["id"], source["role"], None, None))
            continue
        text = clean_source(source)
        (CLEAN / f"{source['id']}.txt").write_text(text, encoding="utf-8", newline="\n")
        rows.append((source["id"], source["role"], len(text), len(text.split())))
        print(f"{source['id']}: {len(text):,} characters")
    total_chars = sum(r[2] or 0 for r in rows)
    total_words = sum(r[3] or 0 for r in rows)
    lines = ["# Size report (story 3)", "", "Measured on the clean text in Source documents/clean.", "",
             "| Source | Used for | Characters | Words |", "|---|---|---|---|"]
    for sid, role, chars, words in rows:
        if chars is None:
            lines.append(f"| {sid} | {role} | not downloaded | not downloaded |")
        else:
            lines.append(f"| {sid} | {role} | {chars:,} | {words:,} |")
    lines += [f"| **Total** | | **{total_chars:,}** | **{total_words:,}** |", ""]
    if missing:
        lines += [f"Not downloaded yet: {', '.join(missing)}.", ""]
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Total: {total_chars:,} characters, {total_words:,} words. Report: Source documents/size-report.md")
    if total_chars < SMALLEST_TOTAL:
        with open(QUESTIONS, "a", encoding="utf-8") as f:
            f.write(f"\n## Size report\n\nThe clean text is {total_chars:,} characters, under the "
                    f"{SMALLEST_TOTAL:,} in C25. Question: how should we go on?\n")
        print("The total is under 1,500,000 characters. A question was written in questions.md. Stopping.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
