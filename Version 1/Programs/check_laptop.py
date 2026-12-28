"""Story 1: can this laptop's graphics card be used? (UK-TRN-01)

Run it from the project folder with:   python check_laptop.py

What it does, in order:
1. Reads settings.json and checks the numbers (UK-MOD-03).
2. Asks PyTorch, the maths toolkit, whether it can see a graphics card.
3. If it can, does one small sum on the card to prove it really works,
   and reports the card's name and memory.
4. Writes the result to Trained model and results/laptop-check.md, so there is a record.
5. If the card cannot be used, it says so in plain words, writes a
   question in questions.md, and stops (C25). Nothing is trained.
"""
import datetime
import platform
import sys
from pathlib import Path

from settings import count_parameters, load_settings

from places import RESULTS_FOLDER

PROJECT = Path(__file__).resolve().parent
RECORD = RESULTS_FOLDER / "laptop-check.md"
QUESTIONS = PROJECT / "questions.md"


def look_at_graphics_card(torch_module=None):
    """Return a dictionary describing what PyTorch can see.

    torch_module is only given by the tests, to pretend to be a laptop.
    Normally PyTorch itself is loaded here.
    """
    found = {"pytorch": None, "usable": False, "card": None, "memory_gb": None, "reason": ""}
    if torch_module is None:
        try:
            import torch as torch_module
        except ImportError:
            found["reason"] = "PyTorch is not installed in this Python, so no card can be used."
            return found
    torch = torch_module
    found["pytorch"] = torch.__version__
    if not torch.cuda.is_available():
        found["reason"] = (
            "PyTorch is installed but cannot see an NVIDIA graphics card. "
            "This usually means the CPU-only edition of PyTorch was installed, "
            "or the card's driver is missing."
        )
        return found
    props = torch.cuda.get_device_properties(0)
    found["card"] = props.name
    found["memory_gb"] = round(props.total_memory / 1024**3, 2)
    try:
        # One small sum on the card: if this works, training can use it.
        a = torch.ones((256, 256), device="cuda")
        total = float((a @ a).sum().item())
        if total != 256.0 ** 3:
            raise RuntimeError(f"the test sum gave {total}, expected {256.0 ** 3}")
    except Exception as error:  # the card is seen but does not work
        found["reason"] = f"The card {props.name} is seen, but a test sum on it failed: {error}"
        return found
    found["usable"] = True
    return found


def result_line(found):
    """The last line of the report, in plain words."""
    if found["usable"]:
        return "Result: the graphics card can be used for training."
    return "Result: the graphics card cannot be used. A question was written in questions.md."


def write_record(found, settings, when):
    """Write Trained model and results/laptop-check.md in plain words and return its text."""
    limit = settings["graphics_memory_limit_gb"]
    lines = [
        "# Laptop check (story 1)",
        "",
        f"- Checked: {when}",
        f"- Computer: {platform.node()} ({platform.system()} {platform.release()})",
        f"- Python: {platform.python_version()}",
        f"- PyTorch: {found['pytorch'] or 'not installed'}",
        f"- Graphics card usable: {'yes' if found['usable'] else 'no'}",
    ]
    if found["card"]:
        lines.append(f"- Card: {found['card']}, {found['memory_gb']} GB of memory")
        lines.append(f"- Memory limit in settings.json: {limit} GB (C22)")
        if found["memory_gb"] < limit:
            lines.append(f"- Note: the card has less memory than the {limit} GB limit.")
    if found["reason"]:
        lines.append(f"- Why not: {found['reason']}")
    lines += [
        "",
        "## Settings read from settings.json",
        "",
        f"- Random seed: {settings['random_seed']}",
        f"- Model: {settings['model']['layers']} layers, width {settings['model']['width']}, "
        f"{settings['model']['attention_heads']} attention heads, "
        f"{settings['model']['context_pieces']} pieces of context",
        f"- Word pieces: {settings['word_pieces']}",
        f"- Parameters the model will have (calculated): {count_parameters(settings):,}",
        f"- Time limit per stage: {settings['time_limit_minutes_per_stage']} minutes",
        f"- Progress saved every {settings['save_every_steps']} steps",
        "",
        result_line(found),
        "",
    ]
    text = "\n".join(lines)
    RECORD.parent.mkdir(exist_ok=True)
    RECORD.write_text(text, encoding="utf-8")
    return text


def write_question(found, when):
    """Add a question to questions.md when the card cannot be used (C25)."""
    entry = (
        f"\n## Laptop check, {when}\n\n"
        f"The graphics card cannot be used. {found['reason']}\n\n"
        "Question: how should we go on? Nothing has been trained.\n"
    )
    if not QUESTIONS.exists():
        QUESTIONS.write_text("# Questions\n", encoding="utf-8")
    with open(QUESTIONS, "a", encoding="utf-8") as f:
        f.write(entry)


def main(torch_module=None):
    when = datetime.datetime.now().strftime("%d %b %Y, %H:%M")
    settings = load_settings()
    found = look_at_graphics_card(torch_module)
    print(write_record(found, settings, when))
    if found["usable"]:
        return 0
    write_question(found, when)
    print("Stopping here. Nothing has been trained.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
