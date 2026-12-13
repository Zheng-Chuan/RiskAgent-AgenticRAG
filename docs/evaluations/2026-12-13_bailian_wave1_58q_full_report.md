# RAG Evaluation Report - 2026-12-13_bailian_wave1_58q

**Generated:** 2026-12-13 13:42:20

## Executive Summary

| Metric | Value |
|--------|-------|
| Total Samples | 58 |
| Gate Passed | 33 (56.9%) |
| Gate Blocked | 25 (43.1%) |
| Answer Present + Valid Citation | 58 (100.0%) |

## Answer Evaluation

| Metric | Value | Threshold |
|--------|-------|-----------|
| citation_coverage | 1.000 | 0.8 |
| faithfulness | 0.958 | 0.75 |
| answer_relevancy | 0.894 | 0.7 |
| sentence_support_rate | 0.958 | - |

## Threshold Gate

- Verdict: fail
- Threshold Failures: 1
- Baseline Regressions: 0

## Confidence Intervals (Bootstrap 95%)

Method: bootstrap percentile, n_boot=1000, per-question resampling.

| Metric | Mean | 95% CI | n |
|--------|------|--------|---|
| citation_precision | 0.938 | [0.889, 0.977] | 58 |
| citations_coverage | 1.000 | [1.000, 1.000] | 58 |
| gate_block_rate | 0.431 | [0.310, 0.552] | 58 |
| numeric_consistency_score | 0.909 | [0.838, 0.965] | 58 |
| retrieval_dense_hit_rate | 1.000 | [1.000, 1.000] | 58 |
| retrieval_hybrid_gain_rate | 0.759 | [0.638, 0.862] | 58 |
| retrieval_mrr | 0.605 | [0.485, 0.715] | 58 |
| retrieval_ndcg_at_1 | 0.506 | [0.374, 0.632] | 58 |
| retrieval_ndcg_at_3 | 0.466 | [0.361, 0.569] | 58 |
| retrieval_ndcg_at_5 | 0.478 | [0.390, 0.563] | 58 |
| retrieval_recall_at_1 | 0.500 | [0.362, 0.621] | 58 |
| retrieval_recall_at_3 | 0.586 | [0.448, 0.707] | 58 |
| retrieval_recall_at_5 | 0.707 | [0.586, 0.810] | 58 |
| retrieval_rerank_uplift | 0.017 | [-0.052, 0.103] | 58 |
| retrieval_sparse_hit_rate | 1.000 | [1.000, 1.000] | 58 |
| sentence_support_rate | 0.938 | [0.889, 0.977] | 58 |

## Sample Details

### Sample 1: q01

**Question:** What is FRTB and why does it matter for market risk?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- FRTB (Fundamental Review of the Trading Book) is a comprehensive suite of capital rules developed by the Basel Committee on Banking Supervision as part of Basel III, intended for banks' ...

**Unsupported Sentences:**
- The FRTB aims to improve the market risk capital framework after 2008 and increase risk sensitivity and model risk governance, thereby strengthening the resilience of banks' trading books.

---

### Sample 2: q02

**Question:** Explain Delta in the context of derivatives risk.

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Delta is the sensitivity of a derivative’s value to the underlying price level.
- It is written as dV/dS, representing the partial derivative of option price with respect to spot price.

Cit...

---

### Sample 3: q03

**Question:** What is Gamma and how is it different from Delta?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- Gamma is the sensitivity of Delta to the underlying price, whereas Delta is the sensitivity of a derivative’s value to the underlying price level.
- Gamma measures the rate of change of ...

---

### Sample 4: q04

**Question:** What is Vega and when is it important?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Vega is the sensitivity of a derivative’s value to changes in implied volatility.
- It is important when options exist, because regulatory market risk capital requirements define vega risk f...

**Unsupported Sentences:**
- It is important when options exist, because regulatory market risk capital requirements define vega risk factors for options on GIRR‑sensitive underlyings and equity spot prices.
- Vega risk sensitivities are part of the “Minimum capital requirements for market risk” framework, as they determine the capital charge for optionality under the sensitivity‑based approach.

---

### Sample 5: q05

**Question:** What is CVA and what risk does it represent?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- **CVA (Credit Valuation Adjustment) is the price an investor would pay to hedge the counterparty credit risk of a derivative instrument; it represents the market value of counterparty cr...

---

### Sample 6: q06

**Question:** What does FRTB stand for?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- **FRTB stands for Fundamental Review of the Trading Book.**
- It is a comprehensive suite of capital rules developed by the Basel Committee on Banking Supervision as part of Basel III, f...

**Unsupported Sentences:**
- The framework was introduced to correct weaknesses exposed during the 2008 financial crisis, seeking a more robust and risk‑sensitive capital regime for trading‑book exposures (ctx 1).

---

### Sample 7: q07

**Question:** What is the purpose of FRTB?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- FRTB's purpose is to improve the market risk capital framework after 2008.
- It aims to address a number of identified shortcomings in the existing Basel II.5 framework.
- The objective of t...

---

### Sample 8: q08

**Question:** What is Credit Valuation Adjustment?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- Credit Valuation Adjustment (CVA) is the price that an investor would pay to hedge the counterparty credit risk of a derivative instrument; it reduces the mark‑to‑market value of an asse...

---

### Sample 9: q09

**Question:** When was CVA introduced as a requirement?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- CVA was introduced as a requirement during the 2007/08 Global Financial Crisis.
- The requirement was for fair value accounting.
- Market participants started incorporating CVA when valuing ...

---

### Sample 10: q10

**Question:** What is XVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- X-Value Adjustment (XVA, xVA) is an umbrella term referring to a number of different "valuation adjustments" that banks must make when assessing the value of derivative contracts that th...

---

### Sample 11: q11

**Question:** What is the Basel Committee?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The Basel Committee is the Basel Committee on Banking Supervision (BCBS).
- It issues supervisory frameworks, such as the one for measuring and controlling large exposures.
- It works jointl...

---

### Sample 12: q12

**Question:** When was FRTB finalized?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- FRTB was finalized in **January 2016**.
- The finalized rules were published as the *Minimum Capital Requirements for Market Risk*.

Citations: [source=corpus/regulatory_seed/pdf/en/bis_...

---

### Sample 13: q13

**Question:** What is Basel III?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- Basel III is a set of standards for banks.
- These standards are fully implemented in Switzerland, and South Africa requires banks to meet capital requirements under Basel III.
- A Turki...

---

### Sample 14: q14

**Question:** What is the difference between trading book and banking book?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The trading book is subject to market risk capital requirements, while the banking book is subject to credit risk capital requirements.
- The boundary between the trading book and the bankin...

---

### Sample 15: q15

**Question:** What is PnL attribution?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- Profit and loss (P&L) attribution (PLA) is a method for assessing the robustness of banks’ risk management models by comparing the risk‑theoretical P&L predicted by trading desk risk man...

---

### Sample 16: q16

**Question:** What is backtesting in market risk?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- Backtesting, under the internal models approach (IMA), must be conducted at both the bank-wide level and the trading desk level to determine market risk capital requirements.
- At the tr...

---

### Sample 17: q17

**Question:** What is risk factor eligibility?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Risk factor eligibility refers to the test that determines whether a risk factor is modellable (based on the number of representative real price observations and additional qualitative princ...

---

### Sample 18: q18

**Question:** What is DVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- DVA, or Debit Valuation Adjustment, is an adjustment (increment) to a derivative price due to the institution’s own default risk.
- DVA is analogous to CVA, but from the counterparty’s persp...

---

### Sample 19: q19

**Question:** What is FVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- **FVA (Funding Valuation Adjustment)** is the adjustment due to the funding implications of a trade that is not under a Credit Support Annex (CSA) or is under a partial CSA; it represent...

---

### Sample 20: q20

**Question:** What is KVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- KVA is the Valuation Adjustment for regulatory capital that must be held by the Institution against the exposure throughout the life of the contract (lately applying SA-CCR).

Citations: [so...

---

### Sample 21: q21

**Question:** What is MVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- MVA (Margin Valuation Adjustment) refers to the funding costs of the initial margin specific to centrally cleared transactions.
- It may be calculated according to the global rules for non-c...

---

### Sample 22: q22

**Question:** What is ColVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- CollVA is the value of the optionality embedded in a CSA to post collateral in different currencies.

Citations: [source=corpus/regulatory_seed/md/en/wikipedia_xva.md chunk_id=wikipedia_...

---

### Sample 23: q23

**Question:** What is the default probability in CVA?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1. **TLDR**
- In CVA, the default probability is the market‑implied probability of default (PD), estimated from credit spreads observed in the markets (or from proxy credit spreads for illiquid counte...

---

### Sample 24: q24

**Question:** What is loss given default (LGD)?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Loss given default (LGD) is used in the gross jump‑to‑default (JTD) formula as a multiplier with notional and cumulative P&L.
- LGD appears as a factor in credit valuation adjustment (CVA) c...

---

### Sample 25: q25

**Question:** What is exposure at default (EAD)?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** **1) TLDR**
- It describes that a multiplier α is used to convert Effective expected positive exposure (EEPE) to EAD in both SA‑CCR and IMM, and that α’s role is to convert the EAD of the netting set ...

---

### Sample 26: q26

**Question:** What is the role of discount factors in CVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- Discount factors are a term in the CVA formula that is used to discount future exposures to their present value.
- The CVA formula includes discount factors alongside maturity, loss give...

---

### Sample 27: q27

**Question:** What is CRR II?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- CRR II is the Revised Capital Requirements Regulation in the EU, serving as the vehicle through which the Fundamental Review of the Trading Book (FRTB) is being implemented, along with r...

---

### Sample 28: q28

**Question:** What is the difference between FRTB and Basel II.5?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- FRTB (Fundamental Review of the Trading Book) aims to address a number of identified shortcomings in the existing **Basel II.5** framework.
- FRTB sets a “higher bar” for banks to use in...

**Unsupported Sentences:**
- FRTB additionally addresses the risk of market illiquidity.

---

### Sample 29: q29

**Question:** Does FRTB increase bank capital costs?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Yes, FRTB increases banks’ capital costs.
- Both BCBS and industry analysis indicate banks will see significant increases in their cost of capital, particularly to support trading activities...

---

### Sample 30: q30

**Question:** What is the BCBS?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
* BCBS stands for the Basel Committee on Banking Supervision, as defined in the provided regulatory documents.
* The acronym appears in multiple contexts related to derivatives, market ris...

---

### Sample 31: q31

**Question:** What is Theta in Greeks?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Theta is the sensitivity of a derivative’s value to the passage of time, also known as time decay.
- It is the first-order derivative of the price relative to time.

Citations: [source=corpu...

---

### Sample 32: q32

**Question:** What is Rho in Greeks?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Rho is the sensitivity of a derivative’s value to changes in interest rates.
- Rho is one of the Greeks, which measure a derivative’s sensitivity to small changes in risk factors.

Citations...

**Unsupported Sentences:**
- Regulators allow banks to include rho when calculating capital requirements for interest rate risk, acknowledging its role in capturing exposure to rate movements

---

### Sample 33: q33

**Question:** What is Volga?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Volga is a second-order Greek measuring the sensitivity of Vega to changes in implied volatility, also called vomma.
- It describes how Vega itself changes when implied volatility moves.

Ci...

---

### Sample 34: q34

**Question:** What is Vanna?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Vanna is a second-order Greek measuring the sensitivity of Delta to changes in implied volatility, equivalently the sensitivity of Vega to changes in the underlying price.

Citations: [sourc...

---

### Sample 35: q35

**Question:** What is Charm?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Charm is the sensitivity of Delta to the passage of time.
- Charm is also known as delta decay or DdeltaDtime.
- Charm is a Greek, meaning it measures the sensitivity of a derivative value t...

---

### Sample 36: q36

**Question:** What is the difference between implied and historical volatility?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR  
- I do not know.

Citations: [source=corpus/regulatory_seed/pdf/en/bis_bcbs_d457.pdf chunk_id=bis_bcbs_d457.pdf:70e3f9571298]

**Unsupported Sentences:**
- I do not know.

---

### Sample 37: q37

**Question:** What is a delta-neutral portfolio?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- A delta-neutral portfolio is a portfolio whose total delta is zero, making it insensitive to small changes in the underlying price; often used by market makers to hedge directional risk.
- D...

---

### Sample 38: q38

**Question:** What is gamma hedging?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Gamma hedging is adjusting a portfolio to reduce gamma exposure, making the hedge more stable to larger moves in the underlying asset price.

Citations: [source=corpus/Background.md chunk_id...

---

### Sample 39: q39

**Question:** What is volatility skew?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1. **Volatility skew** is the pattern where implied volatility varies across strike prices, typically with lower strikes having higher volatility (common in equity index options).
2. This pattern refl...

**Unsupported Sentences:**
- This pattern reflects market expectations and is a specific case of implied volatility behavior across strike prices.

---

### Sample 40: q40

**Question:** What is volatility smile?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- **Volatility smile** is a pattern where both out-of-the-money and in-the-money options have higher implied volatility than at-the-money options.

Citations: [source=corpus/Background.md chun...

---

### Sample 41: q41

**Question:** What is a risk factor?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- A risk factor is a market factor that can cause losses when its value changes, such as interest rates, FX rates, equity prices, or credit spreads.
- Common risk factors explicitly listed...

---

### Sample 42: q42

**Question:** What is model risk?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The provided context does not define “model risk” or describe its meaning.

Citations: [source=corpus/regulatory_seed/pdf/en/bis_bcbs_d457.pdf chunk_id=bis_bcbs_d457.pdf:48b481b6fc13] [sourc...

---

### Sample 43: q43

**Question:** What is counterparty credit risk?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Counterparty credit risk is the risk of a counterparty defaulting.
- CVA is viewed as the "price" of counterparty credit risk.
- Counterparty risk is the risk that the counterparty defaults ...

---

### Sample 44: q44

**Question:** What is wrong-way risk?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- Wrong-way risk occurs when exposure to a counterparty increases as the counterparty's credit quality deteriorates.
- An example is buying a put option from a bank on the bank's own stock...

---

### Sample 45: q45

**Question:** What is right-way risk?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** **Key Facts**
- Right-way risk: the opposite of wrong-way risk; occurs when exposure to a counterparty decreases as the counterparty's credit quality deteriorates, reducing overall counterparty risk.
...

---

### Sample 46: q46

**Question:** What is a credit support annex (CSA)?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- A Credit Support Annex (CSA) is a legal document that supplements the ISDA Master Agreement, governing the terms for posting and receiving collateral between counterparties to mitigate c...

**Unsupported Sentences:**
- The CSA mitigates credit risk by setting the rules for collateral exchange, which reduces exposure if a counterparty defaults.

---

### Sample 47: q47

**Question:** What is initial margin?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Initial margin is the collateral (calculated as provided by Regulation 23.154) that is collected or posted in connection with one or more uncleared swaps pursuant to Regulation 23.152.
- IM ...

---

### Sample 48: q48

**Question:** What is variation margin?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Variation margin is the collateral provided by a party to its counterparty to meet the performance of its obligations under one or more uncleared swaps between the parties as a result of a c...

---

### Sample 49: q49

**Question:** What is value at risk (VaR)?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- Value at risk (VaR) is a risk metric referenced in trading desk internal and regulatory risk measure reports, often alongside expected shortfall.
- The glossary equates exposure with a m...

---

### Sample 50: q50

**Question:** What is expected shortfall (ES)?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Expected shortfall (ES) is a measure of the average of all potential losses exceeding the VaR at a given confidence level.
- It determines capital requirements for modellable risk factors in...

---

### Sample 51: q51

**Question:** Under the Basel maturity method, what risk weight applies to bonds with a coupon of less than 3% and a residual maturity of 3 to 6 months, and how does it compare with the weight for 6 to 12 months?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- Under the Basel maturity method, bonds with a coupon of less than 3% and a residual maturity of 3 to 6 months receive a risk weight of 0.40%.
- The risk weight for bonds with a coupon of...

---

### Sample 52: q52

**Question:** What are the correlations between the 1-year and 5-year interest rate risk factors for specified currencies under the Basel CVA framework?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The correlation between the 1‑year and 5‑year interest rate risk factors is **72%** for specified currencies under the Basel CVA framework.

Citations: [source=corpus/regulatory_seed/pdf/en/...

**Unsupported Sentences:**
- The correlation between the 1‑year and 5‑year interest rate risk factors is **72%** for specified currencies under the Basel CVA framework.
- A correlation matrix in the CVA framework gives the correlation between the 1‑year and 5‑year tenors as **72%**.

---

### Sample 53: q53

**Question:** In the FSB review of OTC derivatives market effectiveness, what was the notional amount outstanding of interest rate derivatives and what percentage of the total OTC derivatives market did it represent?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The context references the FSB review (FSB 2017a) but only includes a jurisdictional breakdown in notional ranges, not a global aggregate figure.
- No explicit numbers for interest rate deri...

---

### Sample 54: q54

**Question:** According to the Basel delta GIRR correlation table, what is the correlation between the 1-year and 10-year risk-free yield curve tenors, and between the 0.25-year and 0.5-year tenors?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- The correlation between the 0.25‑year and 0.5‑year tenors in the Basel delta GIRR correlation table is **97.0%**.
- The correlation between the 1‑year and 10‑year tenors is not shown in ...

**Unsupported Sentences:**
- The correlation between the 1‑year and 10‑year tenors is not shown in the provided context and cannot be answered.
- No extract in the context contains the row for the 1‑year tenor, so the specific correlation between the 1‑year and 10‑year tenors cannot be read from the provided data.

---

### Sample 55: q55

**Question:** As at end-June 2017, what was China's implementation status for margin requirements and platform trading under the FSB OTC derivatives reforms?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- As at end‑June 2017, China’s margin requirements status was **Red** and its platform trading status was **3**, according to the FSB’s Table A.
- The Table A data is the only source for these...

---

### Sample 56: q56

**Question:** What risk weight applies to reference credit spread vega risk in bucket 11 under the Basel CVA framework (BCBS d488)?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The risk weight for reference credit spread vega risk is 100%; it applies uniformly across all buckets, including bucket 11.
- This weight is derived from \( \text{RW}_k = \text{RW}_\sigma \...

**Unsupported Sentences:**
- The formula \( \text{RW}_k = \text{RW}_\sigma \cdot \sqrt{4} \) with \( \text{RW}_\sigma = 55\% \) is stated immediately before that sentence in the same context chunk.

---

### Sample 57: q57

**Question:** In the Basel maturity method, which maturity band carries a risk weight of 8.00% for coupon less than 3%?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- For coupon less than 3%, the maturity band carrying a risk weight of 8.00% is 12 to 20 years.

Citations: [source=corpus/regulatory_seed/pdf/en/bis_bcbs_d457.pdf chunk_id=bis_bcbs_d457.pdf:5...

---

### Sample 58: q58

**Question:** Under the Basel liquidity horizon tables, how many liquidity horizon buckets are defined for the case 0<=t<0.75, and what are the bucket boundaries that follow it?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- For the liquidity horizon case 0≤t<0.75 in the standard bucketing approach, exactly one bucket is defined.
- The immediate subsequent bucket boundaries are 0.75≤t<1.5, followed by 1.5≤t<...

---

## Recommendations
