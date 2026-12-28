# UK AML version 1: final test report

Marked against the approved answers (specification C35). Run once on 27 Dec 2026 at 10:42 with the finished model (round 2), after the build was finished. The build reports no change to the model, settings or code after the questions were seen.

## Result

| Test | Questions | Right | Partly right | Wrong |
|---|---|---|---|---|
| Hidden final test (customer due diligence, enhanced due diligence, PEPs) | 50 | 36 (72%) | 1 | 13 |
| Check set for the five added duties (risk assessment, ongoing monitoring, suspicious activity reports, record keeping, training) | 127 | 123 (97%) | 0 | 4 |

By duty, final test: customer due diligence 12 of 17, enhanced due diligence 12 of 17 (plus 1 partly right), PEPs 12 of 16.

The check-set marks are the program's key-fact marks. All 127 were also compared with the approved answers, with the same result: 123 are word for word the approved answer, and the 4 others (RA-01, RA-03, OM-03, OM-06) are answers to a neighbouring question.

## What it shows

- **Every answer the model gave is one of the approved answers, word for word.** It never wrote a garbled or made-up sentence. When it is wrong, it picked the approved answer of a nearby question.
- **Mistakes cluster on "what is" questions asked in new words**, such as "In plain terms, what is source of wealth?", where several approved answers share the same words.
- **The check set scores higher than the final test** because its wordings are closer to the practice wordings. The final test's 72% is the fairer figure for questions asked in someone's own words.
- The final test covers three of the eight duties (C36). The five added duties are measured by the check set only.

## Files

- Marked answers: `final-set-v1-marked.csv`
- Run files: uk-aml commit 27ad4ac (answers) and the marked file added after it.
