# RAG Evaluation Report - baseline sample

## Metadata

- Dataset: `tests/data/questions.json`
- Dataset Version: `questions.json`
- Retriever Mode: `step4`
- Reranker Model: `cross-encoder/ms-marco-MiniLM-L-6-v2`
- Prompt Version: `v1`
- Git Commit: `sample-baseline`

## Retrieval

- Gold Metrics: `retrieval_recall_at_1=0.62` `retrieval_recall_at_5=0.88` `retrieval_mrr=0.71`
- Slice Metrics:
  - `definition`: `retrieval_recall_at_5=0.93` `retrieval_mrr=0.79`
  - `compare`: `retrieval_recall_at_5=0.81` `retrieval_mrr=0.61`
- Citation Diagnostics: `citations_total=50` `citations_passed=42` `citations_coverage=0.84`

## Answer Eval

- Core Metrics: `citation_coverage=0.84` `faithfulness=0.82` `answer_relevancy=0.78`
- Sentence Support: `sentence_support_rate=0.80`
- Sample Unsupported Sentence: `It was finalized in a fictional year`

## Domain Consistency

- Numeric Consistency: `0.91`
- Glossary Consistency: `0.96`
- Sample Numeric Failure: `q17 -> unmatched_values=[0.12]`
- Sample Glossary Violation: `q23 -> delta / difference between`

## Gate

- Verdict: `pass`
- Threshold Failures: none
- Baseline Regressions: none
- Label-Based Gate Metrics: `gate_block_benefit_rate=0.08` `gate_false_kill_rate=0.02` `gate_miss_rate=0.01`

## Notes

- This file is a committed baseline sample for report schema review and documentation traceability.
