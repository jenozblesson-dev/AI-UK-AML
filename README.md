# UK AML: a tiny language model in your browser

**Try it:** https://jenozblesson-dev.github.io/uk-aml-demo/

UK AML is a small language model built from scratch as a personal learning project, with AI tools. It answers questions about the core anti-money laundering duties of a UK firm: customer due diligence, enhanced due diligence, politically exposed persons, risk assessment, ongoing monitoring, suspicious activity reports, record keeping and training.

It is a practice model. Its answers can be wrong. Do not rely on them, and always check the official guidance.

## How it works

- A GPT-style model with 6 layers and 5,316,608 learned numbers. No ready-made or open model was used: every number started random.
- It read UK legislation and HMRC guidance first, then practised on approved questions and answers.
- On this page the model runs inside your own browser (`ukaml.js`, plain JavaScript, no library). There is no server: your questions are not sent anywhere.
- A topic check runs first. Questions with none of the topic words get a fixed reply instead of an answer.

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

## Sources and licence

Built from documents on [legislation.gov.uk](https://www.legislation.gov.uk/) and [GOV.UK](https://www.gov.uk/) (HMRC), used under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
