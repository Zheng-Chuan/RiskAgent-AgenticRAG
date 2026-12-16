# RAG Evaluation Report - 2026-12-16_bailian_flash1214_58q_full

**Generated:** 2026-12-16 13:27:33

## Executive Summary

| Metric | Value |
|--------|-------|
| Total Samples | 58 |
| Gate Passed | 51 (87.9%) |
| Gate Blocked | 7 (12.1%) |
| Answer Present + Valid Citation | 58 (100.0%) |

## Answer Evaluation

| Metric | Value | Threshold |
|--------|-------|-----------|
| citation_coverage | 1.000 | 0.8 |
| faithfulness | 0.952 | 0.75 |
| answer_relevancy | 0.909 | 0.7 |
| sentence_support_rate | 0.952 | - |

## Threshold Gate

- Verdict: pass
- Threshold Failures: 0
- Baseline Regressions: 0

## Confidence Intervals (Bootstrap 95%)

Method: bootstrap percentile, n_boot=1000, per-question resampling.

| Metric | Mean | 95% CI | n |
|--------|------|--------|---|
| citation_precision | 0.947 | [0.922, 0.970] | 58 |
| citations_coverage | 1.000 | [1.000, 1.000] | 58 |
| gate_block_rate | 0.121 | [0.052, 0.207] | 58 |
| numeric_consistency_score | 1.000 | [1.000, 1.000] | 58 |
| retrieval_dense_hit_rate | 1.000 | [1.000, 1.000] | 58 |
| retrieval_hybrid_gain_rate | 0.724 | [0.621, 0.828] | 58 |
| retrieval_mrr | 0.625 | [0.513, 0.745] | 58 |
| retrieval_ndcg_at_1 | 0.517 | [0.397, 0.655] | 58 |
| retrieval_ndcg_at_3 | 0.520 | [0.425, 0.622] | 58 |
| retrieval_ndcg_at_5 | 0.504 | [0.414, 0.603] | 58 |
| retrieval_recall_at_1 | 0.500 | [0.379, 0.638] | 58 |
| retrieval_recall_at_3 | 0.672 | [0.552, 0.793] | 58 |
| retrieval_recall_at_5 | 0.707 | [0.586, 0.828] | 58 |
| retrieval_rerank_uplift | -0.069 | [-0.207, 0.034] | 58 |
| retrieval_sparse_hit_rate | 1.000 | [1.000, 1.000] | 58 |
| sentence_support_rate | 0.947 | [0.922, 0.970] | 58 |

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
- Delta is the sensitivity of a derivative value to the underlying price level.
- Delta is the sensitivity of option price to spot, written as dV/dS.
- Delta risk is the linear estimate of the...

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
- Vega is defined as the change in the market value of the option 𝐶𝐶𝑖𝑖 as a result of a small amount of change to the implied volatility 𝜎𝜎𝑖𝑖.
- Vega is a Greek: a sensitivity of a derivative ...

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
- FRTB (Fundamental Review of the Trading Book) is a set of proposals by the Basel Committee on Banking Supervision for a new market risk-related capital requirement for banks.
- Its high-leve...

---

### Sample 8: q08

**Question:** What is Credit Valuation Adjustment?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Credit Valuation Adjustment (CVA) is the price that an investor would pay to hedge the counterparty credit risk of a derivative instrument.
- CVA reduces the mark to market value of an asset...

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
- BCBS is listed among the acronyms and defined terms in the provided regulatory documents.

Citations: [source=corp...

---

### Sample 12: q12

**Question:** When was FRTB finalized?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- FRTB was finalized in January 2016 as the Minimum Capital Requirements for Market Risk.
- Revisions to the framework were agreed in November 2018 and endorsed by the GHOS in January 2019.

C...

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

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Backtesting is a requirement for banks using the internal models approach (IMA) to determine market risk capital requirements.
- A bank must conduct and successfully pass backtesting at the ...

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
- CVA, and DVA, are included in mark-to-market accounting.
- Bank earnings are subject to XVA volatility, (largely) a function of changing counterparty credit risk.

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
- KVA is the Valuation Adjustment for regulatory capital that must be held by the Institution against the exposure throughout the life of the contract (lately applying SA-CCR).

Citations: [so...

---

### Sample 21: q21

**Question:** What is MVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- MVA, Margin Valuation Adjustment, refers to the funding costs of the initial margin specific to centrally cleared transactions.
- It may be calculated according to the global rules for non-c...

---

### Sample 22: q22

**Question:** What is ColVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- CollVA is the value of the optionality embedded in a CSA to post collateral in different currencies.

Citations: [source=corpus/regulatory_seed/pdf/en/iosco_iq_margin_2013_consultation.pdf c...

**Unsupported Sentences:**
- Relatedly, LVA represents the specific liquidity adjustment.

---

### Sample 23: q23

**Question:** What is the default probability in CVA?

**Gate Status:** ✅ PASS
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
- LGD is the loss given default, used in CVA and JTD calculations.
- In JTD, gross JTD is a function of LGD, notional amount (or face value), and cumulative P&L already realised on the positio...

---

### Sample 25: q25

**Question:** What is exposure at default (EAD)?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Exposure at default (EAD) is referenced as EAD NS, the exposure at default (EAD) of the netting set NS, calculated in the same way as the bank calculates it for minimum capital requirements ...

**Unsupported Sentences:**
- Exposure at default (EAD) is referenced as EAD NS, the exposure at default (EAD) of the netting set NS, calculated in the same way as the bank calculates it for minimum capital requirements for CCR.
- For banks using the IMM to calculate EAD, the supervisory discount factor DFNS is 1; for banks not using the IMM, DFNS is 0.0510.05NSMNSeM−⋅−⋅.
- α = 1.4.
- MNS is the effective maturity for the netting set NS.
- For banks with supervisory approval to use the IMM, MNS is calculated as per [CRE53.20] and [CRE53.21], with the exception that the five year cap in [CRE53.20] is not applied.

---

### Sample 26: q26

**Question:** What is the role of discount factors in CVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Discount factors appear as terms in the CVA formula, alongside maturity, loss given default, default probability, and exposure over time.
- In the Basel CVA formula, DF is the supervisory di...

---

### Sample 27: q27

**Question:** What is CRR II?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- CRR II is not defined in the provided context.
- The context references CRR 2 only as part of a two-step approach (CRR 2 and CRR 3) to implement the revised trading book/banking book boundar...

**Unsupported Sentences:**
- CRR II is not defined in the provided context.

---

### Sample 28: q28

**Question:** What is the difference between FRTB and Basel II.5?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- FRTB is a comprehensive suite of capital rules developed by the BCBS as part of Basel III, intended to be applied to banks' wholesale trading activities, and it aims to address a number of i...

---

### Sample 29: q29

**Question:** Does FRTB increase bank capital costs?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- FRTB was not intended to increase banks' capital costs beyond those imposed by Basel II.5.
- The implementation of FRTB will materially increase capital requirements for banks with market ma...

**Unsupported Sentences:**
- FRTB's high level goals include improving the market risk capital framework after 2008 and increasing risk sensitivity and model risk governance.

---

### Sample 30: q30

**Question:** What is the BCBS?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The BCBS is the Basel Committee on Banking Supervision.
- The BCBS is listed alongside the BIS (Bank for International Settlements) in regulatory acronym lists.
- The BCBS has issued standar...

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
- Rho is also described as the rate of change of the value of the option with respect to the interest rate.

Cita...

---

### Sample 33: q33

**Question:** What is Volga?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Volga is a second-order Greek measuring the sensitivity of Vega to changes in implied volatility (also called vomma).
- Vega is the sensitivity to volatility.

Citations: [source=corpus/Back...

---

### Sample 34: q34

**Question:** What is Vanna?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Vanna is a second-order Greek measuring the sensitivity of Delta to changes in implied volatility, equivalently the sensitivity of Vega to changes in the underlying price.
- Greeks are sensi...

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
- Historical volatility is not defined in the provided context.

Citation...

**Unsupported Sentences:**
- Implied volatility is described as the market's expectation of future (the context text is truncated at that point).
- Historical volatility is not defined in the provided context.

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
- Gamma hedging is not explicitly defined in the provided context.
- The context defines Gamma as the sensitivity of Delta to the underlying price.
- The context states that banks using the de...

**Unsupported Sentences:**
- Gamma hedging is not explicitly defined in the provided context.

---

### Sample 39: q39

**Question:** What is volatility skew?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Vega is sensitivity to volatility; Volga is the second-order Greek measuring the sensitivity of Vega to changes in implied volatility (also called vomma).
- Vanna is the second-order Greek m...

**Unsupported Sentences:**
- The answer does not define volatility skew; it instead discusses vega, volga, vanna, and smile risk.
- The answer does not directly answer the question about volatility skew.

---

### Sample 40: q40

**Question:** What is volatility smile?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Smile risk is the risk of a change in an implied volatility parameter necessary for determining the value of an instrument with optionality relative to the implied volatility of other instru...

**Unsupported Sentences:**
- Smile risk is the risk of a change in an implied volatility parameter necessary for determining the value of an instrument with optionality relative to the implied volatility of other instruments with optionality with the same underlying and maturity, but different moneyness.
- When an instrument is subject to smile risk, this by itself will not cause the instrument to be subject to the RRAO.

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
- Banks use many different types of models to determine the risks resulting from trading positions, and data requirements for each model may be different.
- Quantitative initial margin models ...

**Unsupported Sentences:**
- Banks must not rely solely on the number of observations of real prices to determine whether a risk factor is modellable; the accuracy of the source of the risk factor real price observation must also be considered.
- The data used must allow the model to pick up both idiosyncratic and general market risk; if the data do not reflect either, the bank must apply an NMRF charge for those aspects not adequately captured in its model.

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

**Answer Preview:** 1) TLDR
- Wrong-way risk is described as a situation where the value of collateral exhibits a significant correlation with the creditworthiness of the counterparty or the value of the underlying non-c...

**Unsupported Sentences:**
- Wrong-way risk: the value of collateral should not exhibit a significant correlation with the creditworthiness of the counterparty or the value of the underlying non-centrally cleared derivatives portfolio in such a way that would undermine the effectiveness of the protection offered by the margin collected.
- Securities issued by the counterparty or its related entities should not be accepted as collateral; accepted collateral should also be reasonably diversified.

---

### Sample 46: q46

**Question:** What is a credit support annex (CSA)?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- A CSA (Credit Support Annex) is a legal document that supplements the ISDA Master Agreement, governing the terms for posting and receiving collateral between counterparties to mitigate credi...

**Unsupported Sentences:**
- In practice, CVA often interacts with collateral, netting sets, and wrong-way risk.
- FVA is essentially the funding cost or benefit due to the difference (variation margin) between the funding rate of the bank's treasury and the collateral rate paid by a clearing house.

---

### Sample 47: q47

**Question:** What is initial margin?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Initial margin (IM) is the collateral (calculated as provided by Regulation 23.154) collected or posted in connection with one or more uncleared swaps pursuant to Regulation 23.152.
- IM is ...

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
- Value-at-risk (VaR) is referenced as a model requirement for measuring default risk: "Default risk must be measured using a value-at-risk (VaR) model."
- The context also references "Expecte...

**Unsupported Sentences:**
- Value-at-risk (VaR) is referenced as a model requirement for measuring default risk: "Default risk must be measured using a value-at-risk (VaR) model."
- The context also references "Expected shortfall compared to value-at-risk" (VaR vs ES) in the market risk framework.

---

### Sample 50: q50

**Question:** What is expected shortfall (ES)?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Expected shortfall (ES) is a measure of the average of all potential losses exceeding the VaR at a given confidence level.
- ES must be computed on a daily basis for the bank-wide internal m...

---

### Sample 51: q51

**Question:** Under the Basel maturity method, what risk weight applies to bonds with a coupon of less than 3% and a residual maturity of 3 to 6 months, and how does it compare with the weight for 6 to 12 months?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Under the Basel maturity method, bonds with a coupon of less than 3% and a residual maturity of 3 to 6 months have a risk weight of 0.40%.
- For 6 to 12 months, the risk weight is 0.70%, whi...

---

### Sample 52: q52

**Question:** What are the correlations between the 1-year and 5-year interest rate risk factors for specified currencies under the Basel CVA framework?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Under the Basel CVA framework, the correlation between the 1-year and 5-year interest rate risk factors is 72%.
- The 1-year and 5-year tenors are among the five interest rate delta risk fac...

**Unsupported Sentences:**
- The correlation parameter ρkl applies between weighted sensitivities within the same bucket (same currency) for aggregating GIRR risk positions.
- The 1-year and 5-year tenors are among the five interest rate delta risk factors (1 year, 2 years, 5 years, 10 years, 30 years).

---

### Sample 53: q53

**Question:** In the FSB review of OTC derivatives market effectiveness, what was the notional amount outstanding of interest rate derivatives and what percentage of the total OTC derivatives market did it represent?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Interest rate derivatives had notional amounts outstanding of US$368 trillion.
- This represented 81.1% of the total OTC derivatives market.

Citations: [source=corpus/regulatory_seed/pdf/en...

---

### Sample 54: q54

**Question:** According to the Basel delta GIRR correlation table, what is the correlation between the 1-year and 10-year risk-free yield curve tenors, and between the 0.25-year and 0.5-year tenors?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The correlation between the 1-year and 10-year risk-free yield curve tenors is 40.0%.
- The correlation between the 0.25-year and 0.5-year tenors is 97.0%.

Citations: [source=corpus/regulat...

---

### Sample 55: q55

**Question:** As at end-June 2017, what was China's implementation status for margin requirements and platform trading under the FSB OTC derivatives reforms?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- As at end-June 2017, China's implementation status was Red for Margin and 3 for Platform Trading under the FSB OTC derivatives reforms.
- The FSB's twelfth progress report on implementation ...

---

### Sample 56: q56

**Question:** What risk weight applies to reference credit spread vega risk in bucket 11 under the Basel CVA framework (BCBS d488)?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Context states that counterparty credit spread risk is not subject to vega risk capital requirements.
- Context states that vega risk weights are capped at 100%.

Citations: [source=corpus/r...

**Unsupported Sentences:**
- The delta risk weight in the counterparty credit spread and reference credit spread risk classes for high yield and non-rated sovereigns is reduced from 3% to 2%.
- The risk weights for FX volatilities are set to 100%, with RWσ set at 55%.

---

### Sample 57: q57

**Question:** In the Basel maturity method, which maturity band carries a risk weight of 8.00% for coupon less than 3%?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- In the Basel maturity method, the **12 to 20 years** maturity band carries a risk weight of **8.00%** for coupon less than 3%.

Citations: [source=corpus/regulatory_seed/pdf/en/bis_bcbs_d457...

---

### Sample 58: q58

**Question:** Under the Basel liquidity horizon tables, how many liquidity horizon buckets are defined for the case 0<=t<0.75, and what are the bucket boundaries that follow it?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- For the case 0≤t<0.75, the Basel liquidity horizon tables define 1 bucket in that range.
- The bucket boundaries that follow it are 0.75≤t<1.5, 1.5≤t<4, 4≤t<7, 7≤t<12, 12≤t<18, 18≤t<25, 25≤t...

---

## Recommendations
