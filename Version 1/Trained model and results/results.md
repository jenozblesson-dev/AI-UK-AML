# UK AML: results

Every number here is copied from the run records in runs/. Nothing is estimated.

## Stage 1, reading

- Model size: 5,316,608 parameters, 2,000 word pieces
- Training time: 46.61 minutes, 2,500 steps (stopped by hand: held-back loss no longer improving) on NVIDIA GeForce GTX 1650
- Best held-back loss: 2.9166 at step 1,500

![Stage 1 chart](chart-stage-1.svg)

## Check set scores (right answers out of the check questions)

| Duty | Round 1 | Round 2 |
|---|---|---|
| Customer due diligence | 25 of 26 | 24 of 26 |
| Enhanced due diligence | 24 of 25 | 23 of 25 |
| Politically exposed persons (PEPs) | 21 of 25 | 24 of 25 |
| Risk assessment | 22 of 25 | 23 of 25 |
| Ongoing monitoring | 23 of 25 | 23 of 25 |
| Suspicious activity reports | 27 of 28 | 28 of 28 |
| Record keeping | 23 of 24 | 24 of 24 |
| Training | 25 of 25 | 25 of 25 |
| **Total** | **190 of 203** | **194 of 203** |

## Round 1, stage 2 practice

- Training time: 28.0 minutes, 6,000 steps (step limit reached)
- Best held-back loss: 0.0373 at step 3,000
- Check questions that got the fixed reply: 0
- Slowest answer: 0.33 seconds

![Round 1 chart](chart-round-1.svg)

## Round 2, stage 2 practice

- Training time: 28.36 minutes, 6,000 steps (step limit reached)
- Best held-back loss: 0.041 at step 5,000
- Check questions that got the fixed reply: 0
- Slowest answer: 0.39 seconds

![Round 2 chart](chart-round-2.svg)
