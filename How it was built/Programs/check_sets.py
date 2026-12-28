"""Story 5: check the approved practice and check sets (UK-QA-01 to 04).

Run it from the project folder with:   python check_sets.py

The build never writes or changes a question or answer (UK-QA-01). This
program only reads the approved files and checks them:

1. Only approved lines: every line says it was approved.
2. Format (UK-QA-02): no empty field, every answer 300 characters or fewer,
   every question 200 or fewer, every key fact really in its answer, and
   every base pair's source is S1, S2 or S3 (the Money Laundering
   Regulations, the Proceeds of Crime Act or HMRC's guidance).
3. No overlap (UK-QA-03): no check question appears word for word in the
   practice set, so the check rounds test wordings the model never learned.
4. Final set hidden (UK-QA-04): no final question file in the project folder.
5. A list to look at (section 11): pairs of base questions that share most of
   their words but have different answers, which could confuse the model.

The result is written to Trained model and results/set-checks.md. If any check fails, it says
which line and stops with exit code 1, and nothing is changed.
"""
import csv
import re
import sys
from pathlib import Path

from places import QUESTIONS_FOLDER, RESULTS_FOLDER, VERSION

PROJECT = VERSION
QA = QUESTIONS_FOLDER
PRACTICE = QA / "practice-set-v1.csv"
CHECK = QA / "check-set-v1.csv"
REPORT = RESULTS_FOLDER / "set-checks.md"
FIELDS = ["base_pair", "duty", "wording", "question", "answer", "key_facts", "decision"]


def read(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def source_document(source):
    """Which of S1, S2, S3 a source line points to, or None."""
    s = source.lower()
    if "money laundering regulations" in s or s.startswith("mlr"):
        return "S1"
    if "proceeds of crime act" in s or "poca" in s:
        return "S2"
    if "hmrc" in s or "amlg" in s:
        return "S3"
    return None


def words(text):
    return set(re.findall(r"[a-z0-9]+", text.lower())) - {"a", "an", "the", "of", "to", "for", "in", "it"}


def main():
    problems, notes = [], []
    practice, check = read(PRACTICE), read(CHECK)
    base = {}
    for path in sorted(QA.glob("base-pairs-*.csv")):
        for row in read(path):
            base[row["base_pair"]] = row

    for name, rows in (("practice", practice), ("check", check)):
        for i, row in enumerate(rows, start=2):           # line 1 is the header
            where = f"{name} set line {i} ({row.get('base_pair')} {row.get('wording')})"
            for field in FIELDS:
                if not (row.get(field) or "").strip():
                    problems.append(f"{where}: empty field '{field}'")
            if not row.get("decision", "").startswith("approved"):
                problems.append(f"{where}: not marked approved")
            if len(row.get("answer", "")) > 300:
                problems.append(f"{where}: answer is {len(row['answer'])} characters, over 300")
            if len(row.get("question", "")) > 200:
                problems.append(f"{where}: question is {len(row['question'])} characters, over 200")
            for fact in (row.get("key_facts") or "").split(";"):
                if fact.strip() and fact.strip().lower() not in row.get("answer", "").lower():
                    problems.append(f"{where}: key fact '{fact.strip()}' is not in the answer")
            if row.get("base_pair") not in base:
                problems.append(f"{where}: base pair not found in the base-pairs files")

    for code, row in sorted(base.items()):
        if not row.get("decision", "").startswith("approved"):
            problems.append(f"base pair {code}: not marked approved")
        if source_document(row.get("source", "")) is None:
            problems.append(f"base pair {code}: source '{row.get('source')}' is not S1, S2 or S3")

    learned = {r["question"].strip() for r in practice}
    for r in check:
        if r["question"].strip() in learned:
            problems.append(f"check question also in the practice set: {r['base_pair']} '{r['question']}'")

    banned = re.compile(r"final[-_ ]?(set|questions?|test)", re.IGNORECASE)
    for path in PROJECT.rglob("*"):
        if {".venv", ".git"} & set(path.parts) or path.parent.name == "final" or not path.is_file():
            continue
        if banned.search(path.name) and path.suffix.lower() in (".csv", ".xlsx", ".json", ".txt", ".md"):
            problems.append(f"a file that looks like a final set is in this version's folder: {path.relative_to(PROJECT)}")

    codes = sorted(base)
    for i, a in enumerate(codes):
        for b in codes[i + 1:]:
            wa, wb = words(base[a]["question"]), words(base[b]["question"])
            if wa and wb and len(wa & wb) / len(wa | wb) >= 0.7 and base[a]["answer"] != base[b]["answer"]:
                notes.append(f"{a} and {b}: \"{base[a]['question']}\" / \"{base[b]['question']}\"")

    per_duty = {}
    for r in practice:
        per_duty.setdefault(r["duty"], [0, 0])[0] += 1
    for r in check:
        per_duty.setdefault(r["duty"], [0, 0])[1] += 1
    lines = ["# Practice and check sets: checks (story 5)", "",
             f"- Base pairs: {len(base)}. Practice questions: {len(practice)}. Check questions: {len(check)}.",
             f"- Result: {'all checks passed' if not problems else f'{len(problems)} problems found'}.", "",
             "| Duty | Practice | Check |", "|---|---|---|"]
    lines += [f"| {d} | {p} | {c} |" for d, (p, c) in per_duty.items()]
    lines += ["", "## Problems", ""] + ([f"- {p}" for p in problems] or ["None."])
    lines += ["", "## Base questions that share most of their words but have different answers (to look at, not an error)", ""]
    lines += [f"- {n}" for n in notes] or ["None."]
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:5]))
    print(f"Similar base questions listed: {len(notes)}. Report: Trained model and results/set-checks.md")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
