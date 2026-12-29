# UK AML

**A small AI language model, built from scratch, that answers questions about UK anti-money laundering (AML) rules.**

Part of [my portfolio](https://jenozblesson-dev.github.io/) of AML and AI projects.

### [Try it in your browser](https://jenozblesson-dev.github.io/AI-UK-AML/)

Nothing to install and no sign-in. The model (about 21 MB) loads into your browser and runs there, so your questions are not sent anywhere.

[![The UK AML chat page, with eight topics to choose from](screenshot.png)](https://jenozblesson-dev.github.io/AI-UK-AML/)

> This is a personal learning project. Its answers can be wrong. It is not legal or compliance advice.

## At a glance

| | |
| --- | --- |
| **Type** | Small transformer language model |
| **Size** | 5 million parameters, 6 layers, 2,000 word pieces |
| **Subject** | Eight AML duties of a UK firm |
| **Trained on** | UK legislation and official guidance, then 1,650 practice questions |
| **Trained with** | Python and PyTorch, on a laptop with a 4 GB graphics card |
| **Runs on** | Plain JavaScript in your browser, with no server |
| **Final test** | 36 of 50 hidden questions right |

## What you can ask

| Topic | Example question |
| --- | --- |
| Customer due diligence | What is customer due diligence? |
| Enhanced due diligence | When must a firm apply enhanced due diligence? |
| Politically exposed persons | What is a politically exposed person? |
| Risk assessment | Why does a firm need a risk assessment? |
| Ongoing monitoring | What is ongoing monitoring? |
| Suspicious activity reports | What is a nominated officer? |
| Record keeping | How long must customer due diligence records be kept? |
| Training | Who must receive anti-money laundering training? |

## How it was trained

<img src="training-overview.png" width="560" alt="Flow chart of the training: stage 1 learns to read, stage 2 learns to answer, round 1 is marked, round 2 trains again, and a final test follows">

1. **Learn to read.** The model read UK legislation and official guidance, and practised predicting the next piece of text.
2. **Learn to answer.** It then practised questions with approved answers, one piece of the answer at a time.
3. **Mark and improve.** The mistakes from the first round were used to write 26 new practice questions. Then the second stage was trained again.
4. **Test once.** At the end, it answered 50 hidden questions, once only.

<details>
<summary><b>See how each training stage worked</b></summary>

**Stage 1: learn to read**

![Flow chart: pick 32 passages, predict, compare, adjust, and test every 250 steps until the result on unseen text stops improving](training-loop.png)

The chart shows how wrong the predictions were, so lower is better. The result on unseen text was best at step 1,500, so that copy was kept.

![Loss during stage 1. On practice text it keeps falling. On unseen text it is lowest at step 1,500](training-chart.png)

**Stage 2: learn to answer**

![Flow chart: pick 32 practice lines, predict the answers, compare, adjust, and test every 250 steps until 6,000 steps are done](training-loop-answers.png)

</details>

## The work behind it

The [How it was built](How%20it%20was%20built) folder holds everything used to make the model:

| Folder | What is inside |
| --- | --- |
| [Source documents](How%20it%20was%20built/Source%20documents) | The legislation and guidance the model read, as plain text |
| [Training questions](How%20it%20was%20built/Training%20questions) | The 203 approved question and answer pairs, the practice questions and the check questions |
| [Programs](How%20it%20was%20built/Programs) | The Python programs for each step, with their tests |
| [Trained model and results](How%20it%20was%20built/Trained%20model%20and%20results) | The training records, the marks and the final test |

## What happens when you ask a question

1. **Topic check.** If the question has none of the known topic words, you get a fixed reply.
2. **Prediction.** The model writes the answer one word piece at a time. It always takes the most likely next piece.
3. **Stop.** It stops when the answer is complete, or at 300 characters.

It does not search a document or a list of answers.

## Results

| Test | Right |
| --- | --- |
| Check questions, in wordings it had not practised | 194 of 203 (96%) |
| Hidden final test, asked once | 36 of 50 (72%), and 1 partly right |
| Browser version gives the same answers as the original program | 257 of 257 |

The final test was marked against the approved answers. It covers three of the eight topics: customer due diligence, enhanced due diligence and politically exposed persons. The 72% is the fairer figure for questions asked in your own words.

## Limitations

- **It is very small.** It has 5.3 million parameters. Large chat models have many billions. It was built for learning and practice.
- **It only covers UK AML.** It learned 203 approved answers about eight duties, and it cannot work out new ones.
- **It can be wrong and still sound right.** Its most common mistake is to give the answer to a similar question.
- **It often cannot tell when it does not know.** The topic check looks at words, not meaning.
- **It has no memory.** Each question is answered by itself, without the earlier chat.
- **It works with short text only.** A question can have up to 200 characters and an answer up to 300.
- **It does not follow changes in the law.** Its answers are based on text from December 2026.
- **It does not show its sources.** Always check the official guidance.

## Files for the live page

| File | What it is |
| --- | --- |
| `index.html` | The chat page |
| `ukaml.js` | Runs the model in the browser |
| `model.bin`, `model.json` | The model's parameters, and where each table starts |
| `word-pieces.json` | The 2,000 word pieces |
| `topic-words.json` | The words for the topic check |

## My other projects

| Project | What it does |
| --- | --- |
| [Company assistant](https://github.com/jenozblesson-dev/AI-RAG-Assistant) | Answers staff questions from the company's documents, and shows the source |
| [CRM](https://github.com/jenozblesson-dev/AI-CRM) | Keeps one record for each client, reads papers and takes on new clients |
| [Policy admin](https://github.com/jenozblesson-dev/AI-Policy-Admin) | Keeps the accounts, withdrawals and charges, and the money laundering reviews |
| [Payments](https://github.com/jenozblesson-dev/AI-Payments) | Matches money that arrives, and sends money out |
| [Client portal](https://github.com/jenozblesson-dev/AI-Client-Portal) | Clients see their account and send requests |
| [Complaints agent](https://github.com/jenozblesson-dev/AI-Complaints-Agent) | Logs complaints, tracks deadlines and prepares the reply |

## Sources and licence

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/), from [legislation.gov.uk](https://www.legislation.gov.uk/) and [GOV.UK](https://www.gov.uk/). The design was guided by [nanoGPT](https://github.com/karpathy/nanoGPT) by Andrej Karpathy (MIT licence), and the code was written for this project.
