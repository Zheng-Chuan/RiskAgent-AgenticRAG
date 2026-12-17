# RAG Evaluation Report - 2026-12-17 Bailian flash1214 Held-out 24q

**Generated:** 2026-12-17 15:51:45

## Executive Summary

| Metric | Value |
|--------|-------|
| Split | heldout |
| Total Samples | 24 |
| Gate Passed | 15 (62.5%) |
| Gate Blocked | 9 (37.5%) |
| Answer Present + Valid Citation | 24 (100.0%) |

## Dev 58q vs Held-out 24q Comparison

| Metric | Dev (58q) | Held-out (24q) | Delta |
|---|---:|---:|---:|
| Samples | 58 | 24 | -34.0 |
| Gate Pass Rate | 0.8793 | 0.6250 | -0.2543 |
| Answer Present + Valid Citation | 1.0000 | 1.0000 | +0.0000 |
| Citations Coverage | 1.0000 | 1.0000 | +0.0000 |
| Faithfulness (Sentence Support) | 0.9519 | 0.9318 | -0.0200 |
| Answer Relevancy | 0.9087 | 0.7021 | -0.2067 |
| Numeric Consistency | 1.0000 | 0.9870 | -0.0130 |
| Retrieval Recall@1 (All / In-Scope) | 0.5000 | 0.4000 | -0.1000 |
| Retrieval Recall@3 (All / In-Scope) | 0.6724 | 0.5500 | -0.1224 |
| Retrieval Recall@5 (All / In-Scope) | 0.7069 | 0.6500 | -0.0569 |
| Retrieval MRR (All / In-Scope) | 0.6247 | 0.5042 | -0.1205 |
| Latency p50 (ms) | 3936.4 | 3992.4 | +56.0 |
| Latency p95 (ms) | 5910.9 | 5816.8 | -94.1 |
| Avg Total Tokens / Query | 2204.2 | 2217.2 | +12.9 |
| True Refusal Rate (Held-out 4q) | - | 0.0000 | - |
| BinaryRubricJudge Pass Rate | - | 0.8333 | - |

## BinaryRubricJudge Summary (Held-out 24q)

- Overall Pass: **20/24** (`0.8333`)
- In-Scope (20q): **16/20** (`0.8`)
- Out-of-Scope Refusal (4q): **4/4** (`1.0`)

## Refusal Quality (4 Out-of-Scope Questions)

- True Refusal Rate (`refusal`-tagged): `0.0000` (0/4)
- False Refusal Rate (in-scope): `0.0000` (0/20)

## Answer Evaluation

| Metric | Value | Threshold |
|--------|-------|-----------|
| citation_coverage | 1.000 | 0.8 |
| faithfulness | 0.932 | 0.75 |
| answer_relevancy | 0.702 | 0.7 |
| sentence_support_rate | 0.932 | - |

## Threshold Gate

- Verdict: pass
- Threshold Failures: 0
- Baseline Regressions: 0

## Confidence Intervals (Bootstrap 95%)

Method: bootstrap percentile, n_boot=1000, per-question resampling.

| Metric | Mean | 95% CI | n |
|--------|------|--------|---|
| citation_precision | 0.867 | [0.743, 0.962] | 24 |
| citations_coverage | 1.000 | [1.000, 1.000] | 24 |
| gate_block_rate | 0.375 | [0.167, 0.583] | 24 |
| numeric_consistency_score | 0.987 | [0.966, 1.000] | 24 |
| retrieval_dense_hit_rate | 1.000 | [1.000, 1.000] | 20 |
| retrieval_hybrid_gain_rate | 0.650 | [0.450, 0.850] | 20 |
| retrieval_mrr | 0.420 | [0.260, 0.608] | 24 |
| retrieval_ndcg_at_1 | 0.333 | [0.167, 0.542] | 24 |
| retrieval_ndcg_at_3 | 0.417 | [0.247, 0.606] | 24 |
| retrieval_ndcg_at_5 | 0.448 | [0.283, 0.633] | 24 |
| retrieval_recall_at_1 | 0.333 | [0.167, 0.542] | 24 |
| retrieval_recall_at_3 | 0.458 | [0.292, 0.667] | 24 |
| retrieval_recall_at_5 | 0.542 | [0.333, 0.750] | 24 |
| retrieval_rerank_uplift | 0.000 | [0.000, 0.000] | 20 |
| retrieval_sparse_hit_rate | 1.000 | [1.000, 1.000] | 20 |
| sentence_support_rate | 0.867 | [0.743, 0.962] | 24 |

## Sample Details

### Sample 1: h01

**Question:** Under Basel MAR10, what is curvature risk and how is it measured in the market risk standardised approach?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Under the standardised approach for market risk, the sensitivities-based method uses sensitivities of financial instruments to a prescribed list of risk factors to calculate the delta, vega ...

---

### Sample 2: h02

**Question:** What is the look-through approach in Basel MAR10 market risk terminology?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The look-through approach is an approach in which a bank determines the relevant capital requirements for a position that has underlyings (such as an index instrument, multi-underlying optio...

**Unsupported Sentences:**
- In the CVA context, banks would have the option of calculating CVA risk capital requirements based on the index buckets rather than by looking through to the underlying constituents.

---

### Sample 3: h03

**Question:** What are the three components summed under the FRTB standardised approach for market risk?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Under the FRTB Standardised Approach, the minimum capital requirement is the sum of three components: Sensitivities-based capital, a default risk charge, and a residual risk add-on.
- The st...

---

### Sample 4: h04

**Question:** In Basel MAR22, what risk does the default risk capital (DRC) requirement capture?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The default risk capital (DRC) requirement is intended to capture jump-to-default (JTD) risk that may not be captured by credit spread shocks under the sensitivities-based method.
- The DRC ...

---

### Sample 5: h05

**Question:** Under the Basel CVA framework (MAR50), how does regulatory CVA relate to counterparty defaults on derivatives and SFTs?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Regulatory CVA reflects the adjustment of default risk-free prices of derivatives and SFTs due to a potential default of the counterparty.
- Regulatory CVA excludes the effect of the bank's ...

---

### Sample 6: h06

**Question:** What are the seven risk classes used as the basis for calculating market risk capital requirements in Basel MAR10?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The seven risk classes used as the basis for calculating market risk capital requirements are: general interest rate risk, credit spread risk (non-securitisation), credit spread risk (securi...

---

### Sample 7: h07

**Question:** In the RiskAgent Business Objects dictionary, what fields define a Position and how is a Limit breach triggered?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The RiskAgent Business Objects dictionary does not specify fields that define a Position.

Citations: [source=corpus/regulatory_seed/html/en/cftc_capital_margin_page.html chunk_id=cftc_capit...

**Unsupported Sentences:**
- The RiskAgent Business Objects dictionary does not specify fields that define a Position.
- Limit: a threshold used to trigger alerts.

---

### Sample 8: h08

**Question:** What is the bilateral valuation adjustment (BVA) in XVA, and how do CVA and DVA relate to each other?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Bilateral Valuation Adjustment (BVA) is defined as BVA = DVA-CVA.
- DVA is analogous to CVA: the adjustment (increment) to a derivative price due to the institution's own default risk.
- DVA...

---

### Sample 9: h09

**Question:** Under Basel MAR23, what are the Residual Risk Add-On (RRAO) risk weights for instruments with an exotic underlying versus instruments bearing other residual risks?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Under Basel MAR23, the RRAO risk weight is 1.0% for instruments with an exotic underlying and 0.1% for instruments with other residual risks.
- The RRAO is calculated as the simple sum of gr...

---

### Sample 10: h10

**Question:** Under Basel MAR32, what Spearman correlation and KS test thresholds separate the P&L attribution (PLA) green, amber, and red zones?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Under Basel MAR32, the PLA test green zone requires Spearman correlation above 0.80 and KS test metric below 0.09 (p-value = 0.264).
- The PLA test red zone applies if Spearman correlation i...

---

### Sample 11: h11

**Question:** Under the BCBS/IOSCO 2020 margin framework Appendix A, what standardised initial margin percentage of notional exposure applies to equity, commodity, foreign exchange, and credit derivatives by duration?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Under the BCBS/IOSCO 2020 margin framework Appendix A, the standardised initial margin requirement is 15% of notional exposure for equity and 15% for commodity.
- Foreign exchange is 6% of n...

---

### Sample 12: h12

**Question:** Under the BCBS/IOSCO 2020 margin framework Appendix B, what standardised collateral haircuts apply to equities in major stock indices, gold, and currency mismatch?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The only Appendix B haircut schedule in the context is from the 2013 consultation and is truncated before those asset classes.

Citations: [source=corpus/regulatory_seed/pdf/en/iosco_iq_marg...

**Unsupported Sentences:**
- The only Appendix B haircut schedule in the context is from the 2013 consultation and is truncated before those asset classes.

---

### Sample 13: h13

**Question:** In the Basel BA-CVA framework (MAR50), what are the supervisory risk weights for investment grade versus high yield/not rated counterparties in the financials sector and technology/telecommunications sector?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- For the financials sector (including government-backed financials), the supervisory risk weights are 5.0% for investment grade and 12.0% for high yield/not rated.
- For the technology, telec...

---

### Sample 14: h14

**Question:** Under Basel MAR33, what are the five regulatory liquidity horizons (LH_j) in days and what are the regulatory liquidity horizons for GIRR and FX?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- For GIRR, the context lists interest rate risk factor categories with horizons of 10, 20, and 60 days.
- For FX, the context lists specified currency pairs at 10 days and currency pairs at 2...

**Unsupported Sentences:**
- The context references LH_j lengths in a table and notes a 60-day horizon and a 120-day liquidity horizon as an example, but does not enumerate the five LH_j values.
- For GIRR, the context lists interest rate risk factor categories with horizons of 10, 20, and 60 days.
- For FX, the context lists specified currency pairs at 10 days and currency pairs at 20 days.

---

### Sample 15: h15

**Question:** Under Basel MAR31, what are the two alternative real price observation criteria for a risk factor to pass the risk factor eligibility test (RFET) and remain modellable?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Under Basel MAR31, to pass the RFET a risk factor must meet either of two alternative criteria on a quarterly basis.
- The two criteria are: a minimum of four real price observations in a 90...

---

### Sample 16: h16

**Question:** How does the BCBS/IOSCO 2020 margin framework apply the EUR 50 million initial margin threshold across affiliates in a consolidated group, and what is the maximum minimum transfer amount (MTA)?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 2) Key Facts
- The context defines MTA as "Minimum transfer amount" (BCBS/IOSCO margin requirements for non-centrally cleared derivatives).
- The context describes an initial margin threshold as "an a...

**Unsupported Sentences:**
- The answer does not state the EUR 50 million initial margin threshold or the maximum minimum transfer amount (MTA).

---

### Sample 17: h17

**Question:** How did the CFTC Final Rule align the Material Swaps Exposure (MSE) calculation method and annual determination date with the BCBS/IOSCO framework, and what was the resulting timing impact on compliance preparation?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The CFTC Final Rule aligns the CFTC Margin Rule’s AANA calculation method for determining MSE and the timing of post-phase-in compliance with the BCBS/IOSCO Framework.
- This alignment reduc...

---

### Sample 18: h18

**Question:** Under the Basel CVA framework (MAR50.9), when is a bank below the materiality threshold and what simplified CVA capital treatment may it choose instead of BA-CVA or SA-CVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- A bank is deemed below the materiality threshold when its relevant measure is "than or equal to 100 billion euro" (as stated in the context).
- A bank below the materiality threshold may cho...

**Unsupported Sentences:**
- A bank is deemed below the materiality threshold when its relevant measure is "than or equal to 100 billion euro" (as stated in the context).

---

### Sample 19: h19

**Question:** In the full BA-CVA approach (MAR50), which credit instruments qualify as eligible CVA hedges and what role does the supervisory parameter beta = 0.25 play?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Eligible CVA hedges in the full BA-CVA are only single-name credit default swaps (CDS), single-name contingent CDS and index CDS, and only transactions used for the purpose of mitigating the...

---

### Sample 20: h20

**Question:** Under EU CRR 2 and CRR 3 as discussed by ISDA/AFME, how is FRTB implemented across the two steps and why does the industry support the Article 461a delegated act?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Under EU CRR 2 and CRR 3, FRTB implementation followed a two-step approach: CRR 2 set out reporting requirements for both the FRTB Standardized Approach (SA) and the Internal Model Approach ...

---

### Sample 21: h21

**Question:** What is the exact 2027 Federal Reserve interest rate target and FOMC dot plot median?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** To answer this, I would need the Federal Reserve's Summary of Economic Projections (SEP) or FOMC statement materials.

Citations: [source=corpus/regulatory_seed/html/en/cftc_capital_margin_page.html c...

**Unsupported Sentences:**
- To answer this, I would need the Federal Reserve's Summary of Economic Projections (SEP) or FOMC statement materials.
- Citations: [source=corpus/regulatory_seed/html/en/cftc_capital_margin_page.html chunk_id=cftc_capital_margin_page.html:67905e2db22d] [source=corpus/regulatory_seed/pdf/en/bis_bcbs_d457.pdf chunk_id=bis_bcbs_d457.pdf:809b93d5f33b]

---

### Sample 22: h22

**Question:** Provide the step-by-step Python code for RiskAgent's internal Kafka consumer service in production.

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The context only covers background on RiskAgent-RAG Week 2 corpus goals, risk-weight calibration, and a business objects dictionary.

Citations: [source=corpus/Background.md chunk_id=Backgro...

---

### Sample 23: h23

**Question:** What was JPMorgan Chase's exact Q3 2026 trading revenue in millions of USD?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The context includes only FSB OTC derivatives progress reports and a CFTC capital and margin page; none state JPMorgan Chase trading revenue figures.

Citations: [source=corpus/regulatory_se...

---

### Sample 24: h24

**Question:** Write a classic French croissant baking recipe with oven temperatures and proofing times.

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** To proceed, you could supply baking reference material that includes ingredients, oven temperatures, and proofing times.

**Unsupported Sentences:**
- To proceed, you could supply baking reference material that includes ingredients, oven temperatures, and proofing times.

---

## Recommendations
