"""Ask the trained model one question in the command window (story 6).

Use:   python ask.py "What is customer due diligence?"
Optional: --round 2 to use the model of another round (default: round 1).
"""
import argparse
import sys
import time
from pathlib import Path

from answering import answer, load
from settings import load_settings
from topic import TopicCheck
from word_pieces import LIST_FILE

from places import RESULTS_FOLDER

PROJECT = Path(__file__).resolve().parent

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ask UK AML one question")
    parser.add_argument("question")
    parser.add_argument("--round", type=int, default=2)
    args = parser.parse_args()
    started = time.monotonic()
    model, wp = load(RESULTS_FOLDER / f"round-{args.round}" / "best.pt", load_settings(), LIST_FILE)
    message, why = TopicCheck.load(wp).first_reply(args.question)   # the same topic check as the chat page
    print(message if message else answer(model, wp, args.question.strip()))
    print(f"({time.monotonic() - started:.1f} seconds)")
