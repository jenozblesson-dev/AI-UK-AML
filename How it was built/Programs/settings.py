"""Reads settings.json, the one file that holds every working number (UK-MOD-03).

Every other part of UK AML gets its numbers from here, so a change in
settings.json is the only change needed. This file also checks that the
numbers make sense before anything runs, and works out how many numbers
(parameters) the model will have to learn, so that the 4 to 6 million
limit (C13, C25) is checked before any training starts.
"""
import json
from pathlib import Path

SETTINGS_FILE = Path(__file__).resolve().parent / "settings.json"


def load_settings(path=SETTINGS_FILE):
    """Open settings.json and return its contents as a Python dictionary."""
    with open(path, encoding="utf-8") as f:
        settings = json.load(f)
    check_settings(settings)
    return settings


def count_parameters(settings):
    """Work out the model's parameter count from its shape, without building it.

    In plain words: each layer of the model holds a few tables of numbers.
    Their sizes follow from the width, the number of layers and the number
    of word pieces, so the total can be calculated in advance. The real
    model in story 4 reports its own exact count, which must match this.
    """
    m = settings["model"]
    width, layers = m["width"], m["layers"]
    pieces, context = settings["word_pieces"], m["context_pieces"]
    piece_table = pieces * width          # one row of numbers per word piece (shared with the output)
    position_table = context * width      # one row per position in the text
    per_layer = (
        2 * 2 * width                     # two "normalise" steps, each with 2 rows of numbers
        + width * 3 * width + 3 * width   # attention: looks back at earlier pieces
        + width * width + width           # attention: combines what it found
        + width * 4 * width + 4 * width   # feed-forward: first half
        + 4 * width * width + width       # feed-forward: second half
    )
    final_normalise = 2 * width
    return piece_table + position_table + layers * per_layer + final_normalise


def check_settings(settings):
    """Stop with a plain message if a number is missing or out of range."""
    problems = []
    m = settings.get("model", {})
    for key in ("layers", "attention_heads", "width", "context_pieces"):
        if not isinstance(m.get(key), int) or m.get(key) <= 0:
            problems.append(f"model.{key} must be a whole number above 0")
    if not problems and m["width"] % m["attention_heads"] != 0:
        problems.append("model.width must divide evenly by model.attention_heads")
    if settings.get("graphics_memory_limit_gb", 0) <= 0:
        problems.append("graphics_memory_limit_gb must be above 0")
    if settings.get("save_every_steps", 0) <= 0:
        problems.append("save_every_steps must be above 0")
    if not problems:
        count = count_parameters(settings)
        low = settings["parameter_limits"]["lowest"]
        high = settings["parameter_limits"]["highest"]
        if not low <= count <= high:
            problems.append(
                f"the model would have {count:,} parameters, outside {low:,} to {high:,} (C25)"
            )
    if problems:
        raise ValueError("settings.json has a problem: " + "; ".join(problems))
