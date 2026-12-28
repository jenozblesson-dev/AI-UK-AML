"""How a trained model answers one question (used by ask.py, the check rounds and the chat page).

1. The question is written in the same shape the model practised:
   "Question: <the question>" on one line, then "Answer:".
2. The model writes one piece at a time, always taking its top guess, so the
   same question always gets the same answer (C19, UK-ANS-04).
3. It stops at the end mark, or when the answer reaches 300 characters (C18).
4. If the answer was cut at 300 characters, it is shortened to its last full
   stop where there is one (UK-ANS-02).
"""
from pathlib import Path

import torch

from model import UKAMLModel
from word_pieces import WordPieces

MOST_CHARACTERS = 300


def prompt(question):
    return f"Question: {question.strip()}\nAnswer:"


def load(model_file, settings, list_file, device="cpu"):
    wp = WordPieces.load(list_file)
    model = UKAMLModel.from_settings(settings, len(wp)).to(device)
    saved = torch.load(model_file, map_location=device, weights_only=False)
    model.load_state_dict(saved["model"])
    model.eval()
    return model, wp


def answer(model, wp, question, device="cpu"):
    numbers = torch.tensor([wp.encode(prompt(question))], device=device)
    start = numbers.size(1)
    text = ""
    with torch.no_grad():
        for _ in range(MOST_CHARACTERS):            # never more pieces than characters
            window = numbers[:, -model.context:]
            scores, _ = model(window)
            nxt = int(scores[0, -1].argmax())
            if nxt == wp.end_number:
                break
            numbers = torch.cat([numbers, torch.tensor([[nxt]], device=device)], dim=1)
            text = wp.decode(numbers[0, start:].tolist())
            if len(text) >= MOST_CHARACTERS or "\nQuestion:" in text:
                break
    text = text.split("\nQuestion:")[0].strip()
    if len(text) > MOST_CHARACTERS:
        text = text[:MOST_CHARACTERS]
        if "." in text:
            text = text[: text.rfind(".") + 1]
    return text
