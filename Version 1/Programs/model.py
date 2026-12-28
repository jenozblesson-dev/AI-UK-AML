"""Story 4, part 2: the UK AML model itself (UK-MOD-01, UK-MOD-02).

This is a small "transformer", the same kind of design as GPT, written fresh
for this project with PyTorch as the maths toolkit (C16). The public teaching
example nanoGPT (MIT licence) was read as a guide (C24). Nothing is downloaded:
every number starts random and is learned from our own text.

How it works, in order:
1. Each word piece number is turned into a row of numbers (its "meaning"),
   and each position in the text gets a row too. The two are added.
2. The rows pass through 6 identical layers. In each layer:
   - "attention" lets each piece look back at the pieces before it and pick
     what matters (it can never look ahead, so it learns to guess what comes next);
   - a small "feed-forward" step then works on each piece on its own.
3. At the end, the rows are turned back into a score for every word piece.
   The highest score is the model's guess for the next piece.
"""
import math

import torch
import torch.nn as nn
from torch.nn import functional as F


class Attention(nn.Module):
    """Each piece looks back at earlier pieces and collects what is useful from them."""

    def __init__(self, width, heads, context, dropout):
        super().__init__()
        self.heads = heads
        self.make_qkv = nn.Linear(width, 3 * width)    # questions, keys and values for every piece
        self.combine = nn.Linear(width, width)         # joins what all heads found
        self.drop = nn.Dropout(dropout)
        self.dropout = dropout
        # A triangle mask: piece 5 may look at pieces 1 to 5, never at 6 or later.
        self.register_buffer("mask", torch.tril(torch.ones(context, context)).view(1, 1, context, context),
                             persistent=False)

    def forward(self, x):
        batch, length, width = x.shape
        q, k, v = self.make_qkv(x).split(width, dim=2)
        shape = (batch, length, self.heads, width // self.heads)
        q, k, v = (t.view(shape).transpose(1, 2) for t in (q, k, v))
        scores = (q @ k.transpose(-2, -1)) / math.sqrt(k.size(-1))
        scores = scores.masked_fill(self.mask[:, :, :length, :length] == 0, float("-inf"))
        weights = self.drop(F.softmax(scores, dim=-1))
        out = (weights @ v).transpose(1, 2).contiguous().view(batch, length, width)
        return self.drop(self.combine(out))


class FeedForward(nn.Module):
    """A small two-step calculation applied to each piece on its own."""

    def __init__(self, width, dropout):
        super().__init__()
        self.grow = nn.Linear(width, 4 * width)
        self.shrink = nn.Linear(4 * width, width)
        self.drop = nn.Dropout(dropout)

    def forward(self, x):
        return self.drop(self.shrink(F.gelu(self.grow(x))))


class Layer(nn.Module):
    """One of the 6 layers: normalise, attention, normalise, feed-forward."""

    def __init__(self, width, heads, context, dropout):
        super().__init__()
        self.norm1 = nn.LayerNorm(width)
        self.attention = Attention(width, heads, context, dropout)
        self.norm2 = nn.LayerNorm(width)
        self.feed_forward = FeedForward(width, dropout)

    def forward(self, x):
        x = x + self.attention(self.norm1(x))      # "+" keeps what was there and adds the new
        return x + self.feed_forward(self.norm2(x))


class UKAMLModel(nn.Module):
    """The whole model. Its size comes from settings.json."""

    def __init__(self, pieces, width, layers, heads, context, dropout):
        super().__init__()
        self.context = context
        self.piece_rows = nn.Embedding(pieces, width)
        self.position_rows = nn.Embedding(context, width)
        self.drop = nn.Dropout(dropout)
        self.layers = nn.ModuleList(Layer(width, heads, context, dropout) for _ in range(layers))
        self.final_norm = nn.LayerNorm(width)
        self.to_scores = nn.Linear(width, pieces, bias=False)
        self.to_scores.weight = self.piece_rows.weight   # the same table is used in and out
        self.apply(self._start_random)

    @classmethod
    def from_settings(cls, settings, pieces):
        m = settings["model"]
        return cls(pieces, m["width"], m["layers"], m["attention_heads"], m["context_pieces"], m["dropout"])

    @staticmethod
    def _start_random(module):
        """Every learned number starts as a small random number (or zero for the offsets)."""
        if isinstance(module, nn.Linear):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
            if module.bias is not None:
                nn.init.zeros_(module.bias)
        elif isinstance(module, nn.Embedding):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def parameter_count(self):
        """The exact number of numbers the model learns (UK-MOD-02)."""
        return sum(p.numel() for p in self.parameters())

    def forward(self, numbers, targets=None):
        """Scores for the next piece at every position; and how wrong they were, if targets are given."""
        length = numbers.size(1)
        positions = torch.arange(length, device=numbers.device)
        x = self.drop(self.piece_rows(numbers) + self.position_rows(positions))
        for layer in self.layers:
            x = layer(x)
        scores = self.to_scores(self.final_norm(x))
        loss = None
        if targets is not None:
            # "Loss" measures how surprised the model was by the real next piece. Lower is better.
            loss = F.cross_entropy(scores.view(-1, scores.size(-1)), targets.view(-1), ignore_index=-1)
        return scores, loss

    @torch.no_grad()
    def write(self, numbers, most_new, stop_at=None):
        """Write up to most_new pieces after the given ones, always taking the top guess.

        Always taking the top guess means the same question always gets the same answer (C19).
        """
        for _ in range(most_new):
            window = numbers[:, -self.context:]
            scores, _ = self(window)
            nxt = scores[:, -1, :].argmax(dim=-1, keepdim=True)
            numbers = torch.cat([numbers, nxt], dim=1)
            if stop_at is not None and int(nxt) == stop_at:
                break
        return numbers
