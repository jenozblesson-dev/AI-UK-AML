"""Story 4, part 3: stage 1, reading (UK-TRN-02, UK-TRN-03).

Run it from the project folder with:   python train_reading.py

What happens, in plain words:
1. The clean documents are cut into word pieces. The last tenth of each
   document is held back: the model never learns from it, and it is used to
   check whether the model really learned the language or only memorised.
2. The model starts with random numbers. Again and again it is shown 32
   random stretches of 256 pieces and asked to guess each next piece. After
   each guess its numbers are nudged a little towards the right answer.
   One nudge is one "step".
3. Every 250 steps it measures how well it guesses on learned text and on the
   held-back text, writes a line in Trained model and results/stage-1/progress.csv, saves its
   progress (latest.pt) and, if the held-back score is its best so far, keeps
   a copy (best.pt).
4. It stops at the step limit or the time limit in settings.json, whichever
   comes first. If the laptop sleeps or the run is stopped, starting it again
   carries on from the last save.
5. At the end it loads the best copy, writes a short piece of text to show
   what it learned (Trained model and results/stage-1/sample.txt), and writes the run record
   (Trained model and results/stage-1/run-record.json) with every number that was used and measured.
"""
import csv
import json
import math
import platform
import sys
import time
from pathlib import Path

import torch

from model import UKAMLModel
from settings import count_parameters, load_settings
from word_pieces import LIST_FILE, WordPieces

from places import DOCUMENTS_FOLDER, RESULTS_FOLDER

PROJECT = Path(__file__).resolve().parent
CLEAN = DOCUMENTS_FOLDER / "clean"
RUN = RESULTS_FOLDER / "stage-1"


def pick_device(settings):
    """Use the graphics card if there is one, inside the memory limit (C22)."""
    if torch.cuda.is_available():
        total = torch.cuda.get_device_properties(0).total_memory / 1024**3
        share = min(1.0, settings["graphics_memory_limit_gb"] / total)
        torch.cuda.set_per_process_memory_fraction(share, 0)
        return torch.device("cuda")
    return torch.device("cpu")


def reading_data(wp, held_back_share):
    """Learned and held-back piece numbers, from every clean document in a fixed order."""
    learn, held = [], []
    for path in sorted(CLEAN.glob("*.txt")):
        numbers = wp.encode(path.read_text(encoding="utf-8"))
        cut = int(len(numbers) * (1 - held_back_share))
        learn += numbers[:cut] + [wp.end_number]
        held += numbers[cut:] + [wp.end_number]
    return torch.tensor(learn, dtype=torch.long), torch.tensor(held, dtype=torch.long)


def random_batch(data, size, context, generator, device):
    """size random stretches of context pieces, and the same stretches moved on by one piece."""
    starts = torch.randint(len(data) - context - 1, (size,), generator=generator)
    x = torch.stack([data[s:s + context] for s in starts])
    y = torch.stack([data[s + 1:s + 1 + context] for s in starts])
    return x.to(device), y.to(device)


def learning_rate(step, stage):
    """Warm up for the first steps, then lower the rate slowly to a tenth (a common, gentle schedule)."""
    top, warm, last = stage["learning_rate"], stage["warmup_steps"], stage["max_steps"]
    if step < warm:
        return top * (step + 1) / warm
    progress = min(1.0, (step - warm) / max(1, last - warm))
    return top * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * progress)))


@torch.no_grad()
def measure(model, data, stage, context, generator, device, amp):
    """Average loss over a few random batches. Lower means better guesses."""
    model.eval()
    losses = []
    for _ in range(stage["check_batches"]):
        x, y = random_batch(data, stage["batch_size"], context, generator, device)
        with torch.autocast(device_type=device.type, dtype=torch.float16, enabled=amp):
            _, loss = model(x, y)
        losses.append(loss.item())
    model.train()
    return sum(losses) / len(losses)


def main(settings=None, run=RUN, clock=time.monotonic, finish_reason=None):
    settings = settings or load_settings()
    stage = settings["stage_1_reading"]
    context = settings["model"]["context_pieces"]
    torch.manual_seed(settings["random_seed"])
    device = pick_device(settings)
    amp = device.type == "cuda"      # half-size numbers on the card: faster and less memory
    wp = WordPieces.load(LIST_FILE)
    learn, held = reading_data(wp, stage["held_back_share"])
    model = UKAMLModel.from_settings(settings, len(wp)).to(device)
    count = model.parameter_count()
    if count != count_parameters(settings):
        raise RuntimeError(f"The model has {count:,} parameters, but settings.py calculated {count_parameters(settings):,}")
    print(f"Model: {count:,} parameters (UK-MOD-02). Device: {device}. "
          f"Learned text: {len(learn):,} pieces. Held back: {len(held):,} pieces.")

    optimiser = torch.optim.AdamW(model.parameters(), lr=stage["learning_rate"],
                                  betas=(0.9, 0.95), weight_decay=stage["weight_decay"])
    scaler = torch.amp.GradScaler(enabled=amp)
    batches = torch.Generator().manual_seed(settings["random_seed"])
    checks = torch.Generator().manual_seed(settings["random_seed"] + 1)
    run.mkdir(parents=True, exist_ok=True)
    progress_file = run / "progress.csv"
    step, spent, best = 0, 0.0, float("inf")
    if (run / "latest.pt").exists():          # carry on after a stop or a sleep
        saved = torch.load(run / "latest.pt", map_location="cpu", weights_only=False)
        model.load_state_dict(saved["model"])
        optimiser.load_state_dict(saved["optimiser"])
        step, spent, best = saved["step"], saved["minutes"] * 60, saved["best"]
        batches.set_state(saved["batches"].cpu())   # the random state always lives on the processor
        print(f"Carrying on from step {step} ({saved['minutes']:.1f} minutes already spent).")
    elif progress_file.exists():
        progress_file.unlink()
    if not progress_file.exists():
        with open(progress_file, "w", newline="") as f:
            csv.writer(f).writerow(["step", "minutes", "learned_text_loss", "held_back_loss", "best_so_far"])

    limit_seconds = settings["time_limit_minutes_per_stage"] * 60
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
        x, y = random_batch(learn, stage["batch_size"], context, batches, device)
        with torch.autocast(device_type=device.type, dtype=torch.float16, enabled=amp):
            _, loss = model(x, y)
        optimiser.zero_grad(set_to_none=True)
        scaler.scale(loss).backward()
        scaler.unscale_(optimiser)
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)   # no single nudge may be too big
        scaler.step(optimiser)
        scaler.update()
        step += 1
        out_of_time = clock() - started >= limit_seconds
        if step % settings["save_every_steps"] == 0 or step == stage["max_steps"] or out_of_time:
            learned_loss = measure(model, learn, stage, context, checks, device, amp)
            held_loss = measure(model, held, stage, context, checks, device, amp)
            minutes = (clock() - started) / 60
            is_best = held_loss < best
            if is_best:
                best = held_loss
                torch.save({"model": model.state_dict(), "step": step, "held_back_loss": held_loss}, run / "best.pt")
            torch.save({"model": model.state_dict(), "optimiser": optimiser.state_dict(), "step": step,
                        "minutes": minutes, "best": best, "batches": batches.get_state()}, run / "latest.pt")
            with open(progress_file, "a", newline="") as f:
                csv.writer(f).writerow([step, f"{minutes:.2f}", f"{learned_loss:.4f}", f"{held_loss:.4f}", "yes" if is_best else ""])
            print(f"step {step}: learned {learned_loss:.3f}, held back {held_loss:.3f}{' (best)' if is_best else ''}, {minutes:.1f} min", flush=True)
        if out_of_time:
            stop_reason = "time limit reached"
            break

    best_saved = torch.load(run / "best.pt", map_location=device, weights_only=False)
    model.load_state_dict(best_saved["model"])
    model.eval()
    start = torch.tensor([wp.encode("Customer due diligence")], device=device)
    sample = wp.decode(model.write(start, 120)[0].tolist())
    (run / "sample.txt").write_text(sample + "\n", encoding="utf-8")
    record = {
        "stage": "1, reading",
        "finished": time.strftime("%Y-%m-%d %H:%M"),
        "computer": platform.node(),
        "device": torch.cuda.get_device_name(0) if device.type == "cuda" else "processor (no graphics card)",
        "pytorch": torch.__version__,
        "parameters": count,
        "word_pieces": len(wp),
        "learned_pieces": len(learn),
        "held_back_pieces": len(held),
        "steps": step,
        "minutes": round(spent / 60, 2) if finish_reason else round((clock() - started) / 60, 2),
        "stop_reason": stop_reason,
        "best_step": best_saved["step"],
        "best_held_back_loss": round(best_saved["held_back_loss"], 4),
        "peak_graphics_memory_gb": round(torch.cuda.max_memory_allocated() / 1024**3, 3) if device.type == "cuda" and not finish_reason else None,
        "settings": settings,
    }
    (run / "run-record.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(f"Stopped: {stop_reason}. Best held-back loss {record['best_held_back_loss']} at step {record['best_step']}.")
    print("Sample of what it writes (Trained model and results/stage-1/sample.txt):\n" + sample)
    return 0


if __name__ == "__main__":
    # python train_reading.py --finish   writes sample.txt and run-record.json from best.pt
    # after the run was stopped by hand, without training any further.
    if "--finish" in sys.argv:
        sys.exit(main(finish_reason="stopped by hand: held-back loss no longer improving"))
    sys.exit(main())
