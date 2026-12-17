# RAG Evaluation Report - 2026-12-18 Bailian flash1214 Dev 58q

**Generated:** 2026-12-17 18:37:25

## Executive Summary

| Metric | Value |
|--------|-------|
| Split | dev |
| Total Samples | 58 |
| Gate Passed | 49 (84.5%) |
| Gate Blocked | 9 (15.5%) |
| Answer Present + Valid Citation | 58 (100.0%) |

## BinaryRubricJudge Summary (Dev 58q)

- Overall Semantic Pass: **48/58** (`0.8276`)
- Gate-vs-Judge Agreement: **0.7069** (`41/58`, `Cohen kappa = -0.0694`)
  - Confusion (Gate vs Judge): `both_pass=40`, `gate_block_judge_pass=8`, `gate_pass_judge_fail=9`, `both_fail=1`

## Dev 58q vs Held-out 24q Comparison

| Metric | Dev (58q) | Held-out (24q) | Delta (Held-out - Dev) |
|---|---:|---:|---:|
| Samples | 58 | 24 | -34.0 |
| Gate Pass Rate | 0.8448 | 0.6250 | -0.2198 |
| BinaryRubricJudge Pass Rate | 0.8276 | 0.8333 | +0.0057 |
| Gate-vs-Judge Raw Agreement | 0.7069 | 0.6250 | -0.0819 |
| Answer Present + Valid Citation | 1.0000 | 1.0000 | +0.0000 |
| Citations Coverage | 1.0000 | 1.0000 | +0.0000 |
| Faithfulness (Sentence Support) | 0.9455 | 0.9318 | -0.0136 |
| Answer Relevancy | 0.9004 | 0.7021 | -0.1983 |
| Numeric Consistency | 1.0000 | 0.9870 | -0.0130 |
| Glossary Consistency | 1.0000 | 1.0000 | +0.0000 |
| Retrieval Recall@1 (All / In-Scope) | 0.5172 | 0.4000 | -0.1172 |
| Retrieval Recall@3 (All / In-Scope) | 0.6552 | 0.5500 | -0.1052 |
| Retrieval Recall@5 (All / In-Scope) | 0.7069 | 0.6500 | -0.0569 |
| Retrieval MRR (All / In-Scope) | 0.6261 | 0.5042 | -0.1220 |
| Latency p50 (ms) | 3965.9 | 3992.4 | +26.6 |
| Latency p95 (ms) | 6255.6 | 5816.8 | -438.7 |
| Avg Total Tokens / Query | 2217.2 | 2217.2 | -0.0 |
| True Refusal Rate (Held-out 4q) | - | 0.0000 | - |

## Answer Evaluation

| Metric | Value | Threshold |
|--------|-------|-----------|
| citation_coverage | 1.000 | 0.8 |
| faithfulness | 0.945 | 0.75 |
| answer_relevancy | 0.900 | 0.7 |
| sentence_support_rate | 0.945 | - |

## Threshold Gate

- Verdict: fail
- Threshold Failures: 1
- Baseline Regressions: 0

## Confidence Intervals (Bootstrap 95%)

Method: bootstrap percentile, n_boot=1000, per-question resampling.

| Metric | Mean | 95% CI | n |
|--------|------|--------|---|
| citation_precision | 0.934 | [0.901, 0.961] | 58 |
| citations_coverage | 1.000 | [1.000, 1.000] | 58 |
| gate_block_rate | 0.155 | [0.069, 0.259] | 58 |
| numeric_consistency_score | 1.000 | [1.000, 1.000] | 58 |
| retrieval_dense_hit_rate | 1.000 | [1.000, 1.000] | 58 |
| retrieval_hybrid_gain_rate | 0.724 | [0.621, 0.828] | 58 |
| retrieval_mrr | 0.626 | [0.512, 0.747] | 58 |
| retrieval_ndcg_at_1 | 0.534 | [0.402, 0.672] | 58 |
| retrieval_ndcg_at_3 | 0.512 | [0.413, 0.616] | 58 |
| retrieval_ndcg_at_5 | 0.502 | [0.413, 0.598] | 58 |
| retrieval_recall_at_1 | 0.517 | [0.397, 0.655] | 58 |
| retrieval_recall_at_3 | 0.655 | [0.534, 0.776] | 58 |
| retrieval_recall_at_5 | 0.707 | [0.586, 0.828] | 58 |
| retrieval_rerank_uplift | -0.069 | [-0.207, 0.034] | 58 |
| retrieval_sparse_hit_rate | 1.000 | [1.000, 1.000] | 58 |
| sentence_support_rate | 0.934 | [0.901, 0.961] | 58 |

## Sample Details

### Sample 1: q01

**Question:** What is FRTB and why does it matter for market risk?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- FRTB stands for the Fundamental Review of the Trading Book, a set of proposals by the Basel Committee on Banking Supervision for a new market risk-related capital requirement for banks.
- FR...

---

### Sample 2: q02

**Question:** Explain Delta in the context of derivatives risk.

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Delta is the sensitivity of a derivative's value to the underlying price level.
- Delta is also described as the sensitivity of option price to spot, written as dV/dS.
- Delta risk is the li...

---

### Sample 3: q03

**Question:** What is Gamma and how is it different from Delta?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Gamma is the sensitivity of Delta to the underlying price.
- Delta is the sensitivity to the underlying price level.
- Delta does not sufficiently cover the risks associated with options pos...

---

### Sample 4: q04

**Question:** What is Vega and when is it important?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Vega is the sensitivity of a derivative's value to volatility.
- Vega is defined as the change in the market value of the option 𝐶𝐶𝑖𝑖 as a result of a small amount of change to the implied v...

---

### Sample 5: q05

**Question:** What is CVA and what risk does it represent?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- CVA (Credit Valuation Adjustment) is a measure of market risk incurred in transactions or contracts involving counterparties.
- CVA risk is the risk of incurring mark-to-market losses due to...

---

### Sample 6: q06

**Question:** What does FRTB stand for?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- FRTB stands for Fundamental Review of the Trading Book.
- It is a set of proposals by the Basel Committee on Banking Supervision for a new market risk-related capital requirement for banks.
...

---

### Sample 7: q07

**Question:** What is the purpose of FRTB?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- FRTB (Fundamental Review of the Trading Book) aims to develop a new, more robust framework to establish minimum capital requirements for market risk.
- Its high-level goals are to improve th...

---

### Sample 8: q08

**Question:** What is Credit Valuation Adjustment?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Credit Valuation Adjustment (CVA) is the price that an investor would pay to hedge the counterparty credit risk of a derivative instrument.
- CVA is an adjustment to the valuation of a deriv...

---

### Sample 9: q09

**Question:** When was CVA introduced as a requirement?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- CVA was introduced as a new requirement for fair value accounting during the 2007/08 Global Financial Crisis.
- Market participants started incorporating credit valuation adjustment when cal...

---

### Sample 10: q10

**Question:** What is XVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- XVA (X-Value Adjustment, xVA) is an umbrella term referring to a number of different "valuation adjustments" that banks must make when assessing the value of derivative contracts that they h...

---

### Sample 11: q11

**Question:** What is the Basel Committee?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The Basel Committee is the Basel Committee on Banking Supervision (BCBS).
- The Basel III standards finalised in December 2017 are a central element of the Basel Committee’s response to the ...

**Unsupported Sentences:**
- The Basel Committee is preparing a “consolidated framework” intended to improve the accessibility of the Basel standards.
- The Committee expects to publish all standards in this format on its website in the coming months.

---

### Sample 12: q12

**Question:** When was FRTB finalized?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- FRTB was finalized in January 2016 as the Minimum Capital Requirements for Market Risk.
- An initial proposal was published in January 2016 and revised in January 2019.
- Revisions to the fr...

---

### Sample 13: q13

**Question:** What is Basel III?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Basel III is a set of standards finalised in December 2017 that are a central element of the Basel Committee’s response to the global financial crisis.
- Basel III standards address shortcom...

---

### Sample 14: q14

**Question:** What is the difference between trading book and banking book?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The trading book consists of all instruments that meet the specifications for trading book instruments set out in [RBC25.2] through [RBC25.13]; all other instruments must be included in the ...

---

### Sample 15: q15

**Question:** What is PnL attribution?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- PnL attribution (PLA) is a method for assessing the robustness of banks’ risk management models by comparing the risk-theoretical P&L predicted by trading desk risk management models with th...

---

### Sample 16: q16

**Question:** What is backtesting in market risk?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Backtesting is a requirement for banks using the internal models approach (IMA) to determine market risk capital requirements: a bank must conduct and successfully pass backtesting at the ba...

---

### Sample 17: q17

**Question:** What is risk factor eligibility?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Risk factor eligibility is determined by the risk factor eligibility test (RFET), which requires identification of a sufficient number of real prices that are representative of the risk fact...

---

### Sample 18: q18

**Question:** What is DVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- DVA (Debit Valuation Adjustment) is analogous to CVA: the adjustment (increment) to a derivative price due to the institution's own default risk.
- DVA is basically CVA from the counterparty...

**Unsupported Sentences:**
- Under Basel III banks are required to hold specific regulatory capital on the net CVA-risk.

---

### Sample 19: q19

**Question:** What is FVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- FVA is the Funding Valuation Adjustment, due to the funding implications of a trade that is not under a Credit Support Annex (CSA), or is under a partial CSA.
- FVA may be decomposed into FC...

---

### Sample 20: q20

**Question:** What is KVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- KVA is the Valuation Adjustment for regulatory capital that must be held by the Institution against the exposure throughout the life of the contract.
- KVA is described as lately applying SA...

---

### Sample 21: q21

**Question:** What is MVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- MVA, Margin Valuation Adjustment, refers to the funding costs of the initial margin specific to centrally cleared transactions.
- It may be calculated according to the global rules for non-c...

**Unsupported Sentences:**
- MVA may be calculated according to the global rules for non-centrally cleared derivatives rules.
- Additional Valuation Adjustments for debit, funding cost, regulatory capital and margin may similarly be added alongside CVA.

---

### Sample 22: q22

**Question:** What is ColVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- CollVA is the value of the optionality embedded in a CSA to post collateral in different currencies.
- It is listed among other valuation adjustments alongside TVA, RVA, FVA, and LVA.

Citat...

**Unsupported Sentences:**
- CollVA is listed among other valuation adjustments alongside TVA, RVA, FVA, and LVA.
- Relatedly, LVA represents the specific liquidity adjustment.

---

### Sample 23: q23

**Question:** What is the default probability in CVA?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- In CVA, the default probability input is the term structure of market-implied probability of default (PD), estimated from credit spreads observed in the markets.
- For illiquid counterpartie...

---

### Sample 24: q24

**Question:** What is loss given default (LGD)?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- LGD is the loss given default, used in CVA as a factor in the risk-neutral expectation of discounted loss.
- LGD is also a function in gross JTD: JTD (long) = max (LGD × notional + P&L, 0) a...

---

### Sample 25: q25

**Question:** What is exposure at default (EAD)?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Exposure at default (EAD) is referenced as EAD_NS, the EAD of the netting set NS, calculated in the same way as the bank calculates it for minimum capital requirements for CCR.
- For banks u...

**Unsupported Sentences:**
- Exposure at default (EAD) is referenced as EAD_NS, the EAD of the netting set NS, calculated in the same way as the bank calculates it for minimum capital requirements for CCR.
- For banks using the IMM to calculate EAD, the supervisory discount factor DF_NS is 1; for banks not using the IMM, DF_NS is 0.05·e^(−0.05·M_NS)/(1−e^(−0.05·M_NS)).

---

### Sample 26: q26

**Question:** What is the role of discount factors in CVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Discount factors appear as terms in the CVA calculation formula, alongside maturity, loss given default, default probability, and exposure over time.
- CVA is the discounted risk-neutral exp...

---

### Sample 27: q27

**Question:** What is CRR II?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- CRR II (CRR 2) is referenced as part of a two-step approach to implementing the revised trading book and banking book boundary.
- The CRR2 implementation date is stated as 28 June 2023.
- Th...

**Unsupported Sentences:**
- CRR II (CRR 2) is referenced as part of a two-step approach to implementing the revised trading book and banking book boundary.

---

### Sample 28: q28

**Question:** What is the difference between FRTB and Basel II.5?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- FRTB is the Fundamental Review of the Trading Book, a comprehensive suite of capital rules developed by the Basel Committee on Banking Supervision (BCBS) as part of Basel III, intended to be...

---

### Sample 29: q29

**Question:** Does FRTB increase bank capital costs?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- FRTB was not intended to increase banks' capital costs beyond those imposed by Basel II.5, but BCBS and industry analysis indicate otherwise.
- The implementation of FRTB will materially inc...

**Unsupported Sentences:**
- FRTB is a comprehensive suite of capital rules developed by the Basel Committee on Banking Supervision (BCBS) as part of Basel III, intended to be applied to banks' wholesale trading activities.

---

### Sample 30: q30

**Question:** What is the BCBS?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The BCBS is the Basel Committee on Banking Supervision.
- The BCBS is listed alongside the BIS (Bank for International Settlements) in acronym lists.
- G20 Leaders called on the BCBS and IOS...

---

### Sample 31: q31

**Question:** What is Theta in Greeks?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Theta is the sensitivity of a derivative's value to the passage of time (also known as time decay).
- Greeks are sensitivities of a derivative value to small changes in risk factors.

Citati...

---

### Sample 32: q32

**Question:** What is Rho in Greeks?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Rho is the sensitivity of a derivative's value to changes in interest rates.
- Rho is listed among the key Greeks, alongside Delta, Gamma, Vega, and Theta.

Citations: [source=corpus/Backgro...

---

### Sample 33: q33

**Question:** What is Volga?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Volga is a second-order Greek measuring the sensitivity of Vega to changes in implied volatility (also called vomma).
- Vega is the sensitivity to volatility.

Citations: [source=corpus/regu...

---

### Sample 34: q34

**Question:** What is Vanna?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Vanna is a second-order Greek measuring the sensitivity of Delta to changes in implied volatility, equivalently the sensitivity of Vega to changes in the underlying price.
- Greeks are sensi...

**Unsupported Sentences:**
- Implied volatility: the market's expectation of future (as stated in context).

---

### Sample 35: q35

**Question:** What is Charm?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Charm is the sensitivity of Delta to the passage of time (also known as delta decay or DdeltaDtime).
- Greeks are sensitivities of a derivative value to small changes in risk factors.

Citat...

---

### Sample 36: q36

**Question:** What is the difference between implied and historical volatility?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Implied volatility is described as the market's expectation of future (the context text is truncated at that point).
- Vega is sensitivity to volatility, and Volga measures the sensitivity o...

**Unsupported Sentences:**
- Implied volatility is described as the market's expectation of future (the context text is truncated at that point).
- Implied volatility: the market's expectation of future.

---

### Sample 37: q37

**Question:** What is a delta-neutral portfolio?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- A delta-neutral portfolio is a portfolio whose total delta is zero, making it insensitive to small changes in the underlying price.
- It is often used by market makers to hedge directional r...

---

### Sample 38: q38

**Question:** What is gamma hedging?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Gamma hedging is not defined in the provided context; the context defines Gamma only as the sensitivity of Delta to the underlying price.
- The context states that banks using the delta-plus...

**Unsupported Sentences:**
- Gamma hedging is not defined in the provided context; the context defines Gamma only as the sensitivity of Delta to the underlying price.

---

### Sample 39: q39

**Question:** What is volatility skew?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- It covers Greeks (including Vega, Volga, and Vanna) and implied volatility as related concepts.
- It also covers regulatory treatment of implied volatility risk factors, including strike and...

**Unsupported Sentences:**
- It covers Greeks (including Vega, Volga, and Vanna) and implied volatility as related concepts.
- It also covers regulatory treatment of implied volatility risk factors, including strike and expiry dimensions.

---

### Sample 40: q40

**Question:** What is volatility smile?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Smile risk is the risk of a change in an implied volatility parameter necessary for determining the value of an instrument with optionality relative to the implied volatility of other instru...

**Unsupported Sentences:**
- Implied volatility is described as the market's expectation of future (as stated in the context).

---

### Sample 41: q41

**Question:** What is a risk factor?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- A risk factor is a principal determinant of the change in value of an instrument (eg an exchange rate or interest rate).
- Risk factors are the market rates and prices that affect the value ...

---

### Sample 42: q42

**Question:** What is model risk?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- It does describe model-related requirements: banks use many different types of models to determine the risks resulting from trading positions, and the data requirements for each model may be...

**Unsupported Sentences:**
- It does describe model-related requirements: banks use many different types of models to determine the risks resulting from trading positions, and the data requirements for each model may be different.

---

### Sample 43: q43

**Question:** What is counterparty credit risk?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Counterparty credit risk (CCR) is the risk of a counterparty defaulting, complementary to CVA risk.
- Counterparty risk is the risk that the counterparty defaults before final settlement.
- ...

---

### Sample 44: q44

**Question:** What is wrong-way risk?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Wrong-way risk is when the value of collateral exhibits a significant correlation with the creditworthiness of the counterparty or the value of the underlying non-centrally cleared derivativ...

---

### Sample 45: q45

**Question:** What is right-way risk?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 2) Key Facts
- Counterparty risk is the risk that the counterparty defaults before final settlement.
- CVA stands for Credit Valuation Adjustment.
- CVA is an adjustment to the risk-free value; CVA in...

**Unsupported Sentences:**
- Wrong-way risk is listed as a key counterparty risk concept.

---

### Sample 46: q46

**Question:** What is a credit support annex (CSA)?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- A CSA (Credit Support Annex) is a legal document that supplements the ISDA Master Agreement, governing the terms for posting and receiving collateral between counterparties to mitigate credi...

---

### Sample 47: q47

**Question:** What is initial margin?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Initial margin (IM) is the collateral (calculated as provided by Regulation 23.154) that is collected or posted in connection with one or more uncleared swaps pursuant to Regulation 23.152.
...

---

### Sample 48: q48

**Question:** What is variation margin?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Variation margin protects the transacting parties from the current exposure that has already been incurred by one of the parties from changes in the mark-to-market value of the contract afte...

---

### Sample 49: q49

**Question:** What is value at risk (VaR)?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Value-at-risk (VaR) is referenced as a model used to measure default risk.
- Default risk must be measured using a value-at-risk (VaR) model.
- The context also references a comparison of ex...

**Unsupported Sentences:**
- Value-at-risk (VaR) is referenced as a model used to measure default risk.
- The context also references a comparison of expected shortfall to value-at-risk.
- The context includes a graph titled “Expected shortfall compared to value-at-risk.”

---

### Sample 50: q50

**Question:** What is expected shortfall (ES)?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Expected shortfall (ES) is a measure of the average of all potential losses exceeding the VaR at a given confidence level.
- ES is computed on a daily basis for bank-wide internal models to ...

---

### Sample 51: q51

**Question:** Under the Basel maturity method, what risk weight applies to bonds with a coupon of less than 3% and a residual maturity of 3 to 6 months, and how does it compare with the weight for 6 to 12 months?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Under the Basel maturity method, bonds with a coupon of less than 3% and a residual maturity of 3 to 6 months have a risk weight of 0.40%.
- The risk weight for 6 to 12 months is 0.70%, whic...

---

### Sample 52: q52

**Question:** What are the correlations between the 1-year and 5-year interest rate risk factors for specified currencies under the Basel CVA framework?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The correlation between the 1-year and 5-year interest rate risk factors for specified currencies is 72%.
- The correlation matrix lists 1 year, 2 years, 5 years, 10 years, and 30 years teno...

**Unsupported Sentences:**
- The correlation matrix lists 1 year, 2 years, 5 years, 10 years, and 30 years tenors, with 100% on the diagonal.
- For specified currencies, the risk weights may, at the discretion of the bank, be divided by the square root of 2.

---

### Sample 53: q53

**Question:** In the FSB review of OTC derivatives market effectiveness, what was the notional amount outstanding of interest rate derivatives and what percentage of the total OTC derivatives market did it represent?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Interest rate derivatives had notional amounts outstanding of US$368 trillion, representing 81.1% of the total OTC derivatives market (end-December 2016).
- The total OTC derivatives market ...

---

### Sample 54: q54

**Question:** According to the Basel delta GIRR correlation table, what is the correlation between the 1-year and 10-year risk-free yield curve tenors, and between the 0.25-year and 0.5-year tenors?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The delta GIRR correlation between the 1-year and 10-year risk-free yield curve tenors is 40.0%.
- The delta GIRR correlation between the 0.25-year and 0.5-year tenors is 97.0%.

Citations: ...

**Unsupported Sentences:**
- Table 2 lists 0.25 year vs 10 year as 40.0%; the 10-year row is not shown in the retrieved excerpt, so the 1-year/10-year value is not directly visible in the provided table rows.
- The correlation parameters are determined by a formula with θ set at 3% and a floor of 40%.

---

### Sample 55: q55

**Question:** As at end-June 2017, what was China's implementation status for margin requirements and platform trading under the FSB OTC derivatives reforms?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- As at end-June 2017, China's implementation status was Red for Margin and 3 for Platform Trading under the FSB OTC derivatives reforms.
- China's status for Trade Reporting was Blue, Central...

---

### Sample 56: q56

**Question:** What risk weight applies to reference credit spread vega risk in bucket 11 under the Basel CVA framework (BCBS d488)?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The context states that counterparty credit spread risk is not subject to vega risk capital requirements.
- The context states that vega risk weights are capped at 100%.

Citations: [source=...

**Unsupported Sentences:**
- The context states that counterparty credit spread risk is not subject to vega risk capital requirements.
- The delta risk weight in the counterparty credit spread and reference credit spread risk classes for high yield and non-rated sovereigns is reduced from 3% to 2%.
- The context states that vega risk weights are capped at 100%.

---

### Sample 57: q57

**Question:** In the Basel maturity method, which maturity band carries a risk weight of 8.00% for coupon less than 3%?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- In the Basel maturity method, the maturity band carrying a risk weight of 8.00% for coupon less than 3% is 12 to 20 years.

Citations: [source=corpus/regulatory_seed/pdf/en/bis_bcbs_d457.pdf...

---

### Sample 58: q58

**Question:** Under the Basel liquidity horizon tables, how many liquidity horizon buckets are defined for the case 0<=t<0.75, and what are the bucket boundaries that follow it?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- For the case 0≤t<0.75, the Basel liquidity horizon tables define 9 buckets in row (A).
- The bucket boundaries that follow it are 0.75≤t<1.5, 1.5≤t<4, 4≤t<7, 7≤t<12, 12≤t<18, 18≤t<25, 25≤t<3...

---

## Recommendations
