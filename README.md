# UK AML: a tiny language model in your browser

**Try it:** https://jenozblesson-dev.github.io/uk-aml-demo/

UK AML is a small language model built from scratch as a personal learning project, with AI tools. It answers questions about the core anti-money laundering duties of a UK firm: customer due diligence, enhanced due diligence, politically exposed persons, risk assessment, ongoing monitoring, suspicious activity reports, record keeping and training.

It is a practice model. Its answers can be wrong. Do not rely on them, and always check the official guidance.

## How it was built

The model was built from nothing on 26 and 27 December 2026. No ready-made or open model was used.

1. **Collect the text.** UK legislation and HMRC guidance on anti-money laundering were downloaded, cleaned and cut into 2,000 different word pieces.
2. **Design the model.** It is a small transformer with 6 layers and 5,316,608 parameters. A parameter is a number inside the model that affects its predictions. At the start, all of them were small random numbers.
3. **Stage 1: learn the language of the rules.** The model read the documents and practised predicting the next word piece.
4. **Stage 2: learn to answer.** It practised 1,650 questions, written from 203 approved question and answer pairs.
5. **Test it.** It was marked on questions it had not practised, and then once on a hidden final test.

This diagram shows how stage 1 ran.

![Flow chart: one training step picks 32 passages, predicts, compares and adjusts. After 250 steps the model is tested, and this repeats until the loss on unseen text stops falling.](training-loop.png)

This chart shows stage 1. The loss measures how wrong the predictions are, so lower is better. After step 1,500 the result on unseen text stopped improving, so the version from step 1,500 was kept.

![Loss during stage 1. The loss on practice text keeps falling. The loss on unseen text is lowest at step 1,500.](training-chart.png)

This diagram shows how stage 2 ran. It works like stage 1, but with approved questions and answers.

![Flow chart: one training step picks 32 practice lines, predicts the answers, compares and adjusts. Every 250 steps the model is tested, until 6,000 steps are done.](training-loop-answers.png)

## What happens to a question

- The model runs inside your own browser (`ukaml.js`, plain JavaScript, no library). There is no server: your questions are not sent anywhere.
- A topic check runs first. Questions with none of the topic words get a fixed reply instead of an answer.
- The model then writes the answer one word piece at a time. It does not search a document or a list of answers.

## Measured results (27 December 2026)

- Check questions: 194 of 203 right.
- Final test, 50 questions it had never seen: 36 right, 1 partly right, 13 wrong (marked by an AI, not by a person).
- This browser version gave the same answers as the original program to all 257 test questions, word for word, at 0.16 to 0.46 seconds per answer on a laptop.

## Files

| File | What it is |
| --- | --- |
| `index.html` | The chat page |
| `ukaml.js` | Runs the model in the browser |
| `model.bin`, `model.json` | The model's learned numbers (21 MB) and where each table starts |
| `word-pieces.json` | The model's 2,000 word pieces |
| `topic-words.json` | The words the topic check looks for |
| `training-chart.png`, `training-loop.png`, `training-loop-answers.png` | The pictures on this page |
| `training-overview.png` | The whole training part in one picture. The step numbers belong to the author's own guide |

## Sources and licence

Built from documents on [legislation.gov.uk](https://www.legislation.gov.uk/) and [GOV.UK](https://www.gov.uk/) (HMRC), used under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
