# UK AML version 2: draft questions for the five later duties

Written on 27 December 2026 as a draft. Each pair was then approved, changed or removed, and the approved ones became part of version 1.

| Duty | Base pairs | Practice questions | Check questions |
|---|---|---|---|
| 4. Risk assessment | 25 | 200 | 25 |
| 5. Ongoing monitoring | 25 | 200 | 25 |
| 6. Suspicious activity reports | 28 | 224 | 28 |
| 7. Record keeping | 24 | 192 | 24 |
| 8. Training | 25 | 200 | 25 |
| **Total** | **127** | **1,016** | **127** |

Same form as version 1: every base pair has a question, an answer of at most 300 characters, its source and its key facts. Each pair then has 8 more wordings: the base question and 7 wordings go to practice (P1 to P8), and 1 wording goes to the check set (C1). No final questions are written here.

## Files

- `review-4-...md` to `review-8-...md`: the base pairs to read, with points to check at the top of each.
- `review-9-reworded-questions.md`: all wordings, pair by pair.
- `base-pairs-4-...csv` to `base-pairs-8-...csv`, `practice-set-v2-draft.csv`, `check-set-v2-draft.csv`: the same content as data. The decision column says "waiting for approval".
- `making/`: the scripts that wrote these files. `python making/build_v2.py <out folder> qa` checks lengths, key facts and repeats, and rebuilds them.

## Sources

Only the openly licensed text already saved in `source-text-2026-12-26/`: the Money Laundering Regulations 2017 (regulations 18, 19, 21, 24, 27, 28, 33, 35, 37 and 40) and HMRC's guidance for all sectors (AMLG1800, AMLG1900, AMLG11000, AMLG11030, AMLG11100, AMLG11300, AMLG11411, AMLG11650 and AMLG11700). No FCA Handbook, no JMLSG, no real cases. The Proceeds of Crime Act could not be downloaded on 26 December, so the answers on reports use HMRC's explanation of it.

## Checks that were run

All 1,143 questions are different from each other and from the 684 version 1 questions (compared without capitals or the question mark). Every answer is 300 characters or fewer, every question 200 or fewer, and every key fact appears in its answer.
