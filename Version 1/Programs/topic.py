"""The topic check that runs before the model (UK-ANS-01, UK-ANS-03, C10, C20).

1. A question that is empty, over 200 characters, or has a character the
   model has never seen gets a plain message, and the model is not used.
2. Otherwise the question is compared with topic-words.json, a list of
   words taken from the approved practice questions (C22). If the question
   has none of those words, the reply is the fixed line from C20 and the
   model is not used.
3. Otherwise the model answers.

Build the word list with:   python topic.py
"""
import csv
import json
import re
import sys
from pathlib import Path

from places import QUESTIONS_FOLDER

PROJECT = Path(__file__).resolve().parent
PRACTICE = QUESTIONS_FOLDER / "practice-set-v1.csv"
WORDS_FILE = PROJECT / "topic-words.json"

FIXED_REPLY = ("I only cover the core anti-money laundering duties of a UK firm, such as customer due "
               "diligence and suspicious activity reports. Please ask about one of those.")
EMPTY = "Please type a question."
TOO_LONG = "Please make your question shorter: at most 200 characters."

# Everyday words that say nothing about the topic, so they never count as topic words.
COMMON = set("""
a about above after again all also am an and any are as at be been before being below between both but by
can could did do does doing done down during each either else ever every few for from further get gets give
given go goes had has have having he her here hers him his how i if in into is it its just kind know like
made make makes many may me might more most much my need needs no nor not now of off often on once one only
or other our out over own per same say says she should since so some still such tell than that the their
them then there these they thing things this those through to too under until up upon us use used very was
way we well were what when where whether which while who whom whose why will with within without would yes
yet you your example examples mean means meant explain define definition describe happens happen there's
""".split())


def words_of(text):
    return re.findall(r"[a-z]+", text.lower())


def build_word_list():
    found = set()
    with open(PRACTICE, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            found.update(w for w in words_of(row["question"]) if len(w) >= 3 and w not in COMMON)
    return sorted(found)


class TopicCheck:
    def __init__(self, words, wp):
        self.words = set(words)
        self.wp = wp

    @classmethod
    def load(cls, wp, path=WORDS_FILE):
        return cls(json.loads(Path(path).read_text(encoding="utf-8"))["words"], wp)

    def first_reply(self, question):
        """A message instead of an answer, or None when the model should answer. Also says why."""
        q = (question or "").strip()
        if not q:
            return EMPTY, "empty"
        if len(q) > 200:
            return TOO_LONG, "too long"
        bad = self.wp.unknown_characters(q)
        if bad:
            return (f"Please leave out these characters, which UK AML does not know: {' '.join(bad)}",
                    "unknown characters")
        if not any(w in self.words for w in words_of(q)):
            return FIXED_REPLY, "off topic"
        return None, "on topic"


def main():
    words = build_word_list()
    WORDS_FILE.write_text(json.dumps({"about": "Topic words taken from the approved practice questions by topic.py (C22).",
                                      "words": words}, indent=0), encoding="utf-8")
    print(f"Saved {len(words)} topic words in topic-words.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
