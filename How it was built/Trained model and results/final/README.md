# UK AML final test (version 1)

Released on 27 Dec 2026, after the build was finished.

- `final-set-v1.csv`: 50 hidden questions (customer due diligence, enhanced due diligence, PEPs). Format: final_no, base_pair, duty, question, approved_answer, key_facts, model_answer, owner_mark.
- Run ONCE with the finished model. Do not change the model, the settings or the code after seeing these questions, and do not train on them.
- Fill `model_answer` only. The marks are in `final-set-v1-marked.csv`.
- The five added duties are scored by `qa/check-set-v1.csv` (127 of its rows), reported separately (C36).

## Answers (27 Dec 2026, run once at 10:42)

- `final-set-v1-answers.csv`: the 50 final questions with `model_answer` filled by the finished round 2 model (run once on the laptop with `final_test.py`). `owner_mark` is empty. Every question passed the topic check; the slowest answer took 0.35 seconds.
- `final-run-record.json`: the run record.
- `check-five-duties-answers.csv`: the round 2 model's answers to the 127 check questions of the five added duties (from `runs/round-2/check-results.csv`, same finished model). `right` is the program's key-fact mark from the check round.
