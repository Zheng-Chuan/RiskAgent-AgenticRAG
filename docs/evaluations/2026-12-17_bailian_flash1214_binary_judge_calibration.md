# BinaryRubricJudge 45-Case Gold Calibration Report

- **Generated At**: 2026-12-17T15:49:17Z
- **Judge Model**: `deepseek-v4.1-flash-1214` (`temperature=0`, `enable_thinking=False`)
- **Gold Set**: `tests/data/judge_calibration_gold.jsonl` (N=45: 30 adjudicated Phase-5 outputs + 10 semantic-flip traps + 5 faithful paraphrases)

## 1. Side-by-Side Comparison across Slices

### All 45 Cases (N=45) (pos=29, neg=16)

| Judge / Gate | TP | FP | TN | FN | Raw Agreement | Cohen κ | TPR | TNR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Lexical `Evidence Gate` | 24 | 14 | 2 | 5 | 0.5778 | -0.0543 | 0.8276 | 0.1250 |
| Legacy `LLMJudge` | 28 | 2 | 14 | 1 | 0.9333 | 0.8525 | 0.9655 | 0.8750 |
| **New `BinaryRubricJudge`** | 28 | 2 | 14 | 1 | 0.9333 | 0.8525 | 0.9655 | 0.8750 |

### First 15 Cases — Dev/Error-Analysis Split (N=15) (pos=10, neg=5)

| Judge / Gate | TP | FP | TN | FN | Raw Agreement | Cohen κ | TPR | TNR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Lexical `Evidence Gate` | 7 | 4 | 1 | 3 | 0.5333 | -0.1053 | 0.7000 | 0.2000 |
| Legacy `LLMJudge` | 10 | 0 | 5 | 0 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| **New `BinaryRubricJudge`** | 10 | 1 | 4 | 0 | 0.9333 | 0.8421 | 1.0000 | 0.8000 |

### Remaining 30 Cases — Held-out Calibration Split (N=30) (pos=19, neg=11)

| Judge / Gate | TP | FP | TN | FN | Raw Agreement | Cohen κ | TPR | TNR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Lexical `Evidence Gate` | 17 | 10 | 1 | 2 | 0.6000 | -0.0169 | 0.8947 | 0.0909 |
| Legacy `LLMJudge` | 18 | 2 | 9 | 1 | 0.9000 | 0.7805 | 0.9474 | 0.8182 |
| **New `BinaryRubricJudge`** | 18 | 1 | 10 | 1 | 0.9333 | 0.8565 | 0.9474 | 0.9091 |

### Real Phase-5 Adjudicated Outputs (N=30) (pos=24, neg=6)

| Judge / Gate | TP | FP | TN | FN | Raw Agreement | Cohen κ | TPR | TNR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Lexical `Evidence Gate` | 19 | 4 | 2 | 5 | 0.7000 | 0.1176 | 0.7917 | 0.3333 |
| Legacy `LLMJudge` | 24 | 2 | 4 | 0 | 0.9333 | 0.7619 | 1.0000 | 0.6667 |
| **New `BinaryRubricJudge`** | 23 | 2 | 4 | 1 | 0.9000 | 0.6667 | 0.9583 | 0.6667 |

## 2. Semantic-Flip Trap Subset (N=10, all `human_pass=0`)

| Judge / Gate | Traps Caught | Catch Rate (TNR) |
|---|---:|---:|
| Lexical `Evidence Gate` | 0/10 | 0.0000 |
| Legacy `LLMJudge` | 10/10 | 1.0000 |
| **New `BinaryRubricJudge`** | 10/10 | 1.0000 |

## 3. Disagreement & Error Analysis (`BinaryRubricJudge` vs Gold)

- `q25` (real_phase5): gold=`0` vs binary=`1` (flags: contradiction=True, supported=True, answers=True) — The Answer accurately reproduces the context's definition of EAD_NS (exposure at default of the netting set, calculated as for minimum capital requirements for CCR) and the related DFNS and α values, with no polarity or entity swaps. It directly addresses the question by defining EAD as referenced in the evidence, though the context only provides a netting-set-specific definition rather than a general one.
- `q24` (real_phase5): gold=`1` vs binary=`0` (flags: contradiction=True, supported=True, answers=False) — The Answer accurately restates context claims about LGD's role in JTD and CVA and IRB estimation without polarity or entity errors, but it never defines what LGD actually is (e.g., the fraction of exposure lost upon default), instead only describing where it appears in formulas.
- `q45` (real_phase5): gold=`0` vs binary=`1` (flags: contradiction=True, supported=True, answers=True) — The Answer defines wrong-way risk using the IOSCO context's description of collateral correlation undermining margin protection, which is semantically accurate and grounded, though it omits the Background.md definition that was truncated. All stated claims match the contexts without polarity or entity errors, and the core question is addressed.
