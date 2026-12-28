"""Story 6: stage 2, practice (UK-TRN-02, UK-TRN-03, UK-ANS-02).

Run it from the project folder with:   python train_practice.py

What happens, in plain words:
1. It starts from the best model of stage 1 (Trained model and results/stage-1/best.pt), which
   already knows how AML text is written.
2. Each approved practice question is written as
       Question: <question>
       Answer: <approved answer><end>
   One wording of every pair (P8, set in settings.json) is held back: the
   model never learns from it, and it is used to choose the best version.
   The check set is not used here at all; it is kept for marking (story 7).
3. Each step shows the model 32 practice lines. It is only corrected on the
   answer part, so it learns "after this question, write this answer, then stop".
4. Every 250 steps it measures its loss on learned and held-back lines,
   writes Trained model and results/round-N/practice-progress.csv, saves its progress and keeps the
   best version as Trained model and results/round-N/best.pt.
5. It stops at the step or time limit in settings.json, writes the run
   record, and answers three practice questions to show it works.
"""
import argparse
import csv
import json
import platform
import random
import sys
import time
from pathlib import Path

import torch

from answering import answer, prompt
from model import UKAMLModel
from settings import count_parameters, load_settings
from train_reading import learning_rate, pick_device
from word_pieces import LIST_FILE, WordPieces

from places import QUESTIONS_FOLDER, RESULTS_FOLDER

PROJECT = Path(__file__).resolve().parent
PRACTICE = QUESTIONS_FOLDER / "practice-set-v1.csv"
STAGE_1_BEST = RESULTS_FOLDER / "stage-1" / "best.pt"


def practice_lines(wp, held_wording):
    """(learned, held back): lists of (piece numbers, where the answer starts)."""
    learned, held = [], []
    with open(PRACTICE, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            q = wp.encode(prompt(row["question"]))
            a = wp.encode(" " + row["answer"]) + [wp.end_number]
            (held if row["wording"] == held_wording else learned).append((q + a, len(q)))
    return learned, held


def make_batch(lines, device):
    """Pad lines to the same length. Targets are -1 (not marked) on the question and the padding."""
    longest = max(len(n) for n, _ in lines)
    x = torch.zeros((len(lines), longest - 1), dtype=torch.long)
    y = torch.full((len(lines), longest - 1), -1, dtype=torch.long)
    for i, (numbers, answer_start) in enumerate(lines):
        t = torch.tensor(numbers)
        x[i, :len(t) - 1] = t[:-1]
        y[i, answer_start - 1:len(t) - 1] = t[answer_start:]
    return x.to(device), y.to(device)


@torch.no_grad()
def measure(model, lines, size, device, amp):
    model.eval()
    total, count = 0.0, 0
    for i in range(0, len(lines), size):
        x, y = make_batch(lines[i:i + size], device)
        with torch.autocast(device_type=device.type, dtype=torch.float16, enabled=amp):
            _, loss = model(x, y)
        total += loss.item() * len(lines[i:i + size])
        count += len(lines[i:i + size])
    model.train()
    return total / count


def main(settings=None, round_number=1, start_from=STAGE_1_BEST, runs=RESULTS_FOLDER, clock=time.monotonic, finish_reason=None):
    settings = settings or load_settings()
    stage = settings["stage_2_practice"]
    run = runs / f"round-{round_number}"
    if round_number > 3:      # UK-TRN-04: at most three rounds, then the final test
        raise SystemExit("Round 4 refused: the specification allows at most 3 rounds (UK-TRN-04). "
                         "After round 3 nothing more is changed and the final test follows.")
    torch.manual_seed(settings["random_seed"])
    shuffler = random.Random(settings["random_seed"])
    device = pick_device(settings)
    amp = device.type == "cuda"
    wp = WordPieces.load(LIST_FILE)
    learned, held = practice_lines(wp, stage["held_back_wording"])
    longest = max(len(n) for n, _ in learned + held)
    if longest > settings["model"]["context_pieces"]:
        raise RuntimeError(f"A practice line is {longest} pieces, longer than the model's context")
    model = UKAMLModel.from_settings(settings, len(wp)).to(device)
    if model.parameter_count() != count_parameters(settings):
        raise RuntimeError("The model size does not match settings.json")
    optimiser = torch.optim.AdamW(model.parameters(), lr=stage["learning_rate"],
                                  betas=(0.9, 0.95), weight_decay=stage["weight_decay"])
    scaler = torch.amp.GradScaler(enabled=amp)
    run.mkdir(parents=True, exist_ok=True)
    progress_file = run / "practice-progress.csv"
    step, spent, best = 0, 0.0, float("inf")
    if (run / "latest.pt").exists():
        saved = torch.load(run / "latest.pt", map_location="cpu", weights_only=False)
        model.load_state_dict(saved["model"])
        optimiser.load_state_dict(saved["optimiser"])
        step, spent, best = saved["step"], saved["minutes"] * 60, saved["best"]
        shuffler.setstate(saved["shuffler"])
        print(f"Carrying on from step {step}.")
    else:
        first = torch.load(start_from, map_location="cpu", weights_only=False)
        model.load_state_dict(first["model"])
        with open(progress_file, "w", newline="") as f:
            csv.writer(f).writerow(["step", "minutes", "learned_loss", "held_back_loss", "best_so_far"])
    print(f"Model: {model.parameter_count():,} parameters. Device: {device}. "
          f"Practice lines learned: {len(learned)}, held back ({stage['held_back_wording']}): {len(held)}.")

    limit = settings["time_limit_minutes_per_stage"] * 60
    started = clock() - spent
    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats()
    stop_reason = "step limit reached"
    if finish_reason:                      # stopped by hand: no more steps, only write the records
        if not (run / "best.pt").exists():
            raise RuntimeError("There is no best.pt to finish from.")
        stop_reason = finish_reason
    while step < stage["max_steps"] and not finish_reason:
        for group in optimiser.param_groups:
            group["lr"] = learning_rate(step, stage)
        x, y = make_batch(shuffler.sample(learned, stage["batch_size"]), device)
        with torch.autocast(device_type=device.type, dtype=torch.float16, enabled=amp):
            _, loss = model(x, y)
        optimiser.zero_grad(set_to_none=True)
        scaler.scale(loss).backward()
        scaler.unscale_(optimiser)
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        scaler.step(optimiser)
        scaler.update()
        step += 1
        out_of_time = clock() - started >= limit
        if step % settings["save_every_steps"] == 0 or step == stage["max_steps"] or out_of_time:
            learned_loss = measure(model, shuffler.sample(learned, min(len(learned), 256)), stage["batch_size"], device, amp)
            held_loss = measure(model, held, stage["batch_size"], device, amp)
            minutes = (clock() - started) / 60
            is_best = held_loss < best
            if is_best:
                best = held_loss
                torch.save({"model": model.state_dict(), "step": step, "held_back_loss": held_loss}, run / "best.pt")
            torch.save({"model": model.state_dict(), "optimiser": optimiser.state_dict(), "step": step,
                        "minutes": minutes, "best": best, "shuffler": shuffler.getstate()}, run / "latest.pt")
            with open(progress_file, "a", newline="") as f:
                csv.writer(f).writerow([step, f"{minutes:.2f}", f"{learned_loss:.4f}", f"{held_loss:.4f}", "yes" if is_best else ""])
            print(f"step {step}: learned {learned_loss:.3f}, held back {held_loss:.3f}{' (best)' if is_best else ''}, {minutes:.1f} min", flush=True)
        if out_of_time:
            stop_reason = "time limit reached"
            break

    best_saved = torch.load(run / "best.pt", map_location=device, weights_only=False)
    model.load_state_dict(best_saved["model"])
    model.eval()
    examples = ["What is customer due diligence?", "What is tipping off?", "How long must customer due diligence records be kept?"]
    shown = [{"question": q, "answer": answer(model, wp, q, device)} for q in examples]
    record = {
        "stage": "2, practice", "round": round_number, "finished": time.strftime("%Y-%m-%d %H:%M"),
        "computer": platform.node(),
        "device": torch.cuda.get_device_name(0) if device.type == "cuda" else "processor (no graphics card)",
        "pytorch": torch.__version__, "parameters": model.parameter_count(), "started_from": str(start_from),
        "learned_lines": len(learned), "held_back_lines": len(held), "steps": step,
        "minutes": round(spent / 60, 2) if finish_reason else round((clock() - started) / 60, 2), "stop_reason": stop_reason,
        "best_step": best_saved["step"], "best_held_back_loss": round(best_saved["held_back_loss"], 4),
        "peak_graphics_memory_gb": round(torch.cuda.max_memory_allocated() / 1024**3, 3) if device.type == "cuda" and not finish_reason else None,
        "example_answers": shown, "settings": settings,
    }
    (run / "practice-run-record.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(f"Stopped: {stop_reason}. Best held-back loss {record['best_held_back_loss']} at step {record['best_step']}.")
    for s in shown:
        print(f"Q: {s['question']}\nA: {s['answer']}")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Stage 2, practice")
    parser.add_argument("--round", type=int, default=1)
    parser.add_argument("--finish", action="store_true",
                        help="after a stop by hand: write the records from best.pt without training further")
    args = parser.parse_args()
    sys.exit(main(round_number=args.round,
                  finish_reason="stopped by hand: held-back loss no longer improving" if args.finish else None))
