"""Story 7: mark the check set for one round (UK-CHK-01, UK-CHK-02, UK-OWN-01).

Run it from the project folder with:   python check_round.py --round 1

What it does, in plain words:
1. Loads the best model of the round (Trained model and results/round-N/best.pt).
2. Asks every check question exactly as a visitor would: first the topic
   check, then the model. A check question that gets the fixed reply is
   counted wrong and listed (section 11).
3. Marks an answer right when it contains every key fact of its base pair
   (C9). Capital letters do not matter.
4. Writes Trained model and results/round-N/check-results.csv (every question, the answer, right
   or wrong, and how long it took), Trained model and results/round-N/mistakes.md (every wrong
   answer by duty, with the approved answer beside it), and updates
   Trained model and results/results.md with the scores and a chart of how training went.
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

from answering import answer, load
from settings import load_settings
from topic import TopicCheck
from word_pieces import LIST_FILE

from places import QUESTIONS_FOLDER, RESULTS_FOLDER

PROJECT = Path(__file__).resolve().parent
CHECK = QUESTIONS_FOLDER / "check-set-v1.csv"
RUNS = RESULTS_FOLDER
RESULTS = RESULTS_FOLDER / "results.md"


def is_right(reply, key_facts):
    text = reply.lower()
    return all(f.strip().lower() in text for f in key_facts.split(";") if f.strip())


def mark(round_number, runs=RUNS, settings=None):
    settings = settings or load_settings()
    run = runs / f"round-{round_number}"
    model, wp = load(run / "best.pt", settings, LIST_FILE)
    topic = TopicCheck.load(wp)
    rows = []
    with open(CHECK, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            started = time.monotonic()
            message, why = topic.first_reply(r["question"])
            reply = message if message else answer(model, wp, r["question"])
            rows.append({"base_pair": r["base_pair"], "duty": r["duty"], "question": r["question"],
                         "model_answer": reply, "approved_answer": r["answer"], "key_facts": r["key_facts"],
                         "model_used": "no" if message else "yes", "topic_check": why,
                         "right": "right" if (not message and is_right(reply, r["key_facts"])) else "wrong",
                         "seconds": f"{time.monotonic() - started:.2f}"})
    duties = {}
    for r in rows:
        d = duties.setdefault(r["duty"], [0, 0])
        d[0] += r["right"] == "right"
        d[1] += 1
    total_right = sum(d[0] for d in duties.values())
    with open(run / "check-results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
        f.write("\n")
        csv.writer(f).writerows([["score", d, f"{a} of {b}"] for d, (a, b) in duties.items()] +
                                [["score", "total", f"{total_right} of {len(rows)}"]])
    lines = [f"# Round {round_number}: wrong answers in the check set", "",
             f"{len(rows) - total_right} of {len(rows)} wrong. An answer is right when it has every key fact.", ""]
    for duty in duties:
        wrong = [r for r in rows if r["duty"] == duty and r["right"] == "wrong"]
        lines += [f"## {duty} ({len(wrong)} wrong of {duties[duty][1]})", ""]
        for r in wrong:
            lines += [f"### {r['base_pair']}: {r['question']}", "",
                      f"- Model wrote: {r['model_answer']}" + ("  *(fixed reply: the topic check did not let the question through)*" if r["model_used"] == "no" else ""),
                      f"- Approved answer: {r['approved_answer']}",
                      f"- Key facts: {r['key_facts']}", ""]
    (run / "mistakes.md").write_text("\n".join(lines), encoding="utf-8")
    summary = {"round": round_number, "right": total_right, "total": len(rows),
               "by_duty": {d: {"right": a, "total": b} for d, (a, b) in duties.items()},
               "fixed_replies": sum(r["model_used"] == "no" for r in rows),
               "slowest_seconds": max(float(r["seconds"]) for r in rows)}
    (run / "check-summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def chart(points, title, width=640, height=260):
    """A simple line chart as an SVG picture: learned loss (blue) and held-back loss (orange)."""
    if not points:
        return ""
    steps = [p[0] for p in points]
    values = [v for p in points for v in p[1:]]
    lo, hi = min(values), max(values)
    sx = lambda s: 50 + (width - 70) * (s - steps[0]) / max(1, steps[-1] - steps[0])
    sy = lambda v: 20 + (height - 50) * (hi - v) / max(1e-9, hi - lo)
    def line(i, colour):
        pts = " ".join(f"{sx(p[0]):.1f},{sy(p[i]):.1f}" for p in points)
        return f'<polyline fill="none" stroke="{colour}" stroke-width="2" points="{pts}"/>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" font-family="sans-serif" font-size="12">'
            f'<text x="50" y="14">{title}</text>'
            f'<line x1="50" y1="{height - 30}" x2="{width - 20}" y2="{height - 30}" stroke="#999"/>'
            f'<line x1="50" y1="20" x2="50" y2="{height - 30}" stroke="#999"/>'
            f'<text x="5" y="24">{hi:.2f}</text><text x="5" y="{height - 30}">{lo:.2f}</text>'
            f'<text x="50" y="{height - 12}">step {steps[0]}</text><text x="{width - 90}" y="{height - 12}">step {steps[-1]}</text>'
            + line(1, "#2b6cb0") + line(2, "#dd6b20") +
            f'<text x="{width - 220}" y="34" fill="#2b6cb0">learned</text><text x="{width - 150}" y="34" fill="#dd6b20">held back</text></svg>')


def read_progress(path):
    if not path.exists():
        return []
    with open(path) as f:
        return [(int(r["step"]), float(list(r.values())[2]), float(list(r.values())[3])) for r in csv.DictReader(f)]


def write_results(runs=RUNS):
    """Trained model and results/results.md: every number taken from the run records (UK-OWN-01)."""
    lines = ["# UK AML: results", "",
             "Every number here is copied from the run records in Trained model and results/. Nothing is estimated.", ""]
    s1 = runs / "stage-1" / "run-record.json"
    if s1.exists():
        r = json.loads(s1.read_text())
        lines += ["## Stage 1, reading", "",
                  f"- Model size: {r['parameters']:,} parameters, {r['word_pieces']:,} word pieces",
                  f"- Training time: {r['minutes']} minutes, {r['steps']:,} steps ({r['stop_reason']}) on {r['device']}",
                  f"- Best held-back loss: {r['best_held_back_loss']} at step {r['best_step']:,}", ""]
        (RESULTS.parent / "chart-stage-1.svg").write_text(chart(read_progress(runs / "stage-1" / "progress.csv"), "Stage 1, reading: loss"), encoding="utf-8")
        lines += ["![Stage 1 chart](chart-stage-1.svg)", ""]
    rounds = sorted(p for p in runs.glob("round-*") if (p / "check-summary.json").exists())
    if rounds:
        duties = list(json.loads((rounds[0] / "check-summary.json").read_text())["by_duty"])
        head = "| Duty | " + " | ".join(f"Round {p.name.split('-')[1]}" for p in rounds) + " |"
        lines += ["## Check set scores (right answers out of the check questions)", "", head,
                  "|---|" + "---|" * len(rounds)]
        summaries = [json.loads((p / "check-summary.json").read_text()) for p in rounds]
        for d in duties:
            lines.append(f"| {d} | " + " | ".join(f"{s['by_duty'][d]['right']} of {s['by_duty'][d]['total']}" for s in summaries) + " |")
        lines.append("| **Total** | " + " | ".join(f"**{s['right']} of {s['total']}**" for s in summaries) + " |")
        lines.append("")
        for p, s in zip(rounds, summaries):
            rec = json.loads((p / "practice-run-record.json").read_text())
            lines += [f"## Round {s['round']}, stage 2 practice", "",
                      f"- Training time: {rec['minutes']} minutes, {rec['steps']:,} steps ({rec['stop_reason']})",
                      f"- Best held-back loss: {rec['best_held_back_loss']} at step {rec['best_step']:,}",
                      f"- Check questions that got the fixed reply: {s['fixed_replies']}",
                      f"- Slowest answer: {s['slowest_seconds']} seconds", ""]
            (RESULTS.parent / f"chart-round-{s['round']}.svg").write_text(
                chart(read_progress(p / "practice-progress.csv"), f"Round {s['round']}, practice: loss"), encoding="utf-8")
            lines += [f"![Round {s['round']} chart](chart-round-{s['round']}.svg)", ""]
    RESULTS.parent.mkdir(exist_ok=True)
    RESULTS.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Mark the check set for one round")
    parser.add_argument("--round", type=int, default=1)
    args = parser.parse_args()
    s = mark(args.round)
    write_results()
    for d, v in s["by_duty"].items():
        print(f"{d}: {v['right']} of {v['total']}")
    print(f"Total: {s['right']} of {s['total']}. Wrong answers: Trained model and results/round-{args.round}/mistakes.md")
    sys.exit(0)
