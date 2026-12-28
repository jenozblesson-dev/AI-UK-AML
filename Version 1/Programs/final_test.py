"""Story 11: the final test, run ONCE after the build is finished (UK-CHK-03, UK-QA-04).

Use (on the laptop, only when the build is finished):
    python final_test.py "C:\\path\\to\\final-questions.csv" --round 2 --finished-at "27 Dec 2026 HH:MM"

What it does, in plain words:
1. It reads the final questions only from the file named when it is run.
   It never searches for them, and nothing in the project points to them.
2. It refuses to run if Trained model and results/final already exists, because the final test
   is run once and the score is recorded as it is.
3. Each question goes through the topic check and then the model, exactly
   as on the chat page.
4. It writes Trained model and results/final/final-answers.csv (opens in Excel): the question,
   the model's answer and the approved answer side by side, with the empty
   "owner_mark" column to fill in. Nothing is marked by the program.

The file has the columns final_no, base_pair, duty, question, approved_answer,
key_facts, model_answer, owner_mark. Only "question"
is required; a missing approved answer is taken from the approved pairs.
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

from places import QUESTIONS_FOLDER, RESULTS_FOLDER

PROJECT = Path(__file__).resolve().parent
PRACTICE = QUESTIONS_FOLDER / "practice-set-v1.csv"
FINAL = RESULTS_FOLDER / "final"
# The format of final-set-v1.csv (27 Dec 10:06), plus two columns the program adds.
COLUMNS = ["final_no", "base_pair", "duty", "question", "approved_answer", "key_facts",
           "model_answer", "owner_mark", "topic_check", "seconds"]


def approved_pairs():
    pairs = {}
    with open(PRACTICE, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            pairs.setdefault(r["base_pair"], r)
    return pairs


def read_questions(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = [{k.strip().lower(): (v or "").strip() for k, v in r.items() if k} for r in csv.DictReader(f)]
    rows = [r for r in rows if r.get("question")]
    if not rows:
        raise SystemExit(f"No questions found in {path}: the file needs a 'question' column.")
    return rows


def run(question_file, reply, round_number, finished_at, final=FINAL, clock=time.monotonic):
    """reply(question) -> (answer text, topic check reason)."""
    if final.exists():
        raise SystemExit(f"Refused: {final} already exists. The final test is run once (UK-CHK-03).")
    rows = read_questions(question_file)
    pairs = approved_pairs()
    out = []
    for i, r in enumerate(rows, 1):
        pair = pairs.get(r.get("base_pair", ""), {})
        started = clock()
        text, why = reply(r["question"])
        out.append({"final_no": r.get("final_no") or f"F{i:02d}", "base_pair": r.get("base_pair", ""),
                    "duty": r.get("duty") or pair.get("duty", ""), "question": r["question"],
                    "approved_answer": r.get("approved_answer") or pair.get("answer", ""),
                    "key_facts": r.get("key_facts") or pair.get("key_facts", ""),
                    "model_answer": text, "owner_mark": "", "topic_check": why,
                    "seconds": f"{clock() - started:.2f}"})
    final.mkdir(parents=True)
    with open(final / "final-answers.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(out)
    record = {"round_model": round_number, "questions": len(out), "run": time.strftime("%Y-%m-%d %H:%M"),
              "build_finished": finished_at, "question_file_name": Path(question_file).name,
              "marked_by": "in the mark column of final-set-v1-marked.csv (not the program)"}
    # The same file in exactly the same format, with only model_answer filled in.
    with open(final / "final-set-v1-answers.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS[:8], extrasaction="ignore")
        w.writeheader()
        w.writerows(out)
    (final / "final-run-record.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    return out


def main():
    parser = argparse.ArgumentParser(description="UK AML final test, run once")
    parser.add_argument("question_file")
    parser.add_argument("--round", type=int, required=True, help="the round whose model is tested")
    parser.add_argument("--finished-at", required=True, help="when the build was finished")
    args = parser.parse_args()
    from answering import answer, load
    from settings import load_settings
    from topic import TopicCheck
    from word_pieces import LIST_FILE
    model, wp = load(RESULTS_FOLDER / f"round-{args.round}" / "best.pt", load_settings(), LIST_FILE)
    topic = TopicCheck.load(wp)

    def reply(question):
        message, why = topic.first_reply(question)
        return (message, why) if message else (answer(model, wp, question.strip()), why)
    out = run(args.question_file, reply, args.round, args.finished_at)
    print(f"Answered {len(out)} final questions once. Sheet to mark: Trained model and results/final/final-answers.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
