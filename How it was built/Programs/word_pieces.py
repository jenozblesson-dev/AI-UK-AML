"""Story 4, part 1: the project's own word-piece list (UK-MOD-04, C15).

Run it from the project folder with:   python word_pieces.py

What a word piece is: the model does not read letters one at a time, and it
does not know whole words either. It reads common pieces of words, such as
" custom", "er" or " due". This file builds the list of pieces from our own
text, with a method called byte pair encoding:

1. Start with every single character that appears in the clean documents
   and the practice set (letters, digits, punctuation).
2. Count every pair of neighbouring pieces in the text, for example "d" + "u".
3. Join the most common pair into one new piece ("du"), everywhere.
4. Repeat until the list has the size set in settings.json (about 2,000).

The same text always gives exactly the same list, because ties are broken
in a fixed order. The list is saved in word-pieces.json. Nothing is taken
from any other model.
"""
import collections
import csv
import json
import re
import sys
from pathlib import Path

from settings import load_settings

from places import DOCUMENTS_FOLDER, QUESTIONS_FOLDER, RESULTS_FOLDER

PROJECT = Path(__file__).resolve().parent
CLEAN = DOCUMENTS_FOLDER / "clean"
PRACTICE = QUESTIONS_FOLDER / "practice-set-v1.csv"
LIST_FILE = PROJECT / "word-pieces.json"
SAMPLE_FILE = RESULTS_FOLDER / "word-pieces-sample.md"

END = "<end>"        # a special piece that means "the answer stops here"

# Text is first split into words, each with the space in front of it, so that
# pieces never run across two words. Line breaks and spaces are kept.
SPLIT = re.compile(r" ?[A-Za-z]+| ?[0-9]+| ?[^A-Za-z0-9\s]+|\s+")


def training_text():
    """All the text the list is built from: the clean documents, then the practice set."""
    parts = [p.read_text(encoding="utf-8") for p in sorted(CLEAN.glob("*.txt"))]
    with open(PRACTICE, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            parts.append(f"Question: {row['question']}\nAnswer: {row['answer']}\n")
    return "\n".join(parts)


def build(text, size):
    """Build the list. Returns a dictionary with the characters and the joins in order."""
    words = collections.Counter(SPLIT.findall(text))
    characters = sorted(set(text))
    pieces = [END] + characters
    if size <= len(pieces):
        raise ValueError(f"word_pieces in settings.json ({size}) must be above {len(pieces)}")
    # Each word is held as a list of pieces, starting from single characters.
    split_words = {w: list(w) for w in words}
    joins = []
    while len(pieces) < size:
        pairs = collections.Counter()
        for w, count in words.items():
            parts = split_words[w]
            for a, b in zip(parts, parts[1:]):
                pairs[(a, b)] += count
        if not pairs:
            break
        # Most common pair first; equal counts are broken alphabetically, so the result never changes.
        (a, b), _ = min(pairs.items(), key=lambda item: (-item[1], item[0]))
        joins.append([a, b])
        pieces.append(a + b)
        for w, parts in split_words.items():
            if len(parts) < 2:
                continue
            joined, i = [], 0
            while i < len(parts):
                if i + 1 < len(parts) and parts[i] == a and parts[i + 1] == b:
                    joined.append(a + b)
                    i += 2
                else:
                    joined.append(parts[i])
                    i += 1
            split_words[w] = joined
    return {"about": "UK AML word-piece list, built by word_pieces.py from the project's own text.",
            "end_piece": END, "characters": characters, "joins": joins}


class WordPieces:
    """Cuts text into piece numbers, and puts numbers back together into text."""

    def __init__(self, data):
        self.end = data["end_piece"]
        self.pieces = [self.end] + data["characters"] + [a + b for a, b in data["joins"]]
        self.number = {p: i for i, p in enumerate(self.pieces)}
        self.rank = {tuple(j): i for i, j in enumerate(data["joins"])}
        self.known_characters = set(data["characters"])
        self.cache = {}

    @classmethod
    def load(cls, path=LIST_FILE):
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    def __len__(self):
        return len(self.pieces)

    @property
    def end_number(self):
        return self.number[self.end]

    def unknown_characters(self, text):
        """Characters the model has never seen (UK-ANS-03)."""
        return sorted(set(text) - self.known_characters)

    def _cut_word(self, word):
        if word in self.cache:
            return self.cache[word]
        parts = list(word)
        while len(parts) > 1:
            # Apply the earliest join that fits, exactly as the list was learned.
            best = min(range(len(parts) - 1),
                       key=lambda i: self.rank.get((parts[i], parts[i + 1]), float("inf")))
            if (parts[best], parts[best + 1]) not in self.rank:
                break
            parts[best:best + 2] = [parts[best] + parts[best + 1]]
        numbers = [self.number[p] for p in parts]
        self.cache[word] = numbers
        return numbers

    def encode(self, text):
        bad = self.unknown_characters(text)
        if bad:
            raise ValueError(f"These characters are not in the word-piece list: {bad}")
        out = []
        for word in SPLIT.findall(text):
            out.extend(self._cut_word(word))
        return out

    def decode(self, numbers):
        return "".join(self.pieces[n] for n in numbers if n != self.end_number)

    def show(self, text):
        """The pieces of a text, separated by |, for the sample file."""
        return "|".join(self.pieces[n] for n in self.encode(text))


def write_sample(wp):
    """Trained model and results/word-pieces-sample.md: 50 pieces and three example sentences cut into pieces."""
    long_pieces = [p for p in wp.pieces if len(p.strip()) >= 4][:50]
    examples = [
        "A firm must apply enhanced due diligence where the customer is a politically exposed person.",
        "The nominated officer must submit a suspicious activity report as soon as practicable.",
        "Records must be kept for at least five years after the business relationship ends.",
    ]
    lines = ["# Word pieces: a sample", "",
             f"The list has {len(wp)} pieces: 1 end mark, {len(wp.known_characters)} single characters "
             f"and {len(wp) - 1 - len(wp.known_characters)} joined pieces. A space at the start of a piece is shown as ·.", "",
             "## 50 of the joined pieces (the first 50 with four or more letters, in the order they were learned)", ""]
    lines += ["`" + p.replace(" ", "·") + "`" for p in long_pieces]
    lines += ["", "## Three sentences cut into pieces", ""]
    for e in examples:
        cut = wp.show(e).replace(" ", "·")
        lines += [f"- {e}", f"  - {len(wp.encode(e))} pieces: `{cut}`"]
    lines.append("")
    SAMPLE_FILE.parent.mkdir(exist_ok=True)
    SAMPLE_FILE.write_text("\n".join(lines), encoding="utf-8")


def main():
    settings = load_settings()
    text = training_text()
    data = build(text, settings["word_pieces"])
    LIST_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=0), encoding="utf-8")
    wp = WordPieces(data)
    write_sample(wp)
    total = len(wp.encode(text))
    print(f"Built {len(wp)} word pieces from {len(text):,} characters.")
    print(f"The whole text is {total:,} pieces, about {len(text) / total:.1f} characters per piece.")
    print("Saved word-pieces.json and Trained model and results/word-pieces-sample.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
