# RAG Evaluation Report - 2026-12-14_bailian_wave1_final_58q

**Generated:** 2026-12-14 10:33:59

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
| faithfulness | 0.970 | 0.75 |
| answer_relevancy | 0.918 | 0.7 |
| sentence_support_rate | 0.970 | - |

## Threshold Gate

- Verdict: fail
- Threshold Failures: 1
- Baseline Regressions: 0

## Confidence Intervals (Bootstrap 95%)

Method: bootstrap percentile, n_boot=1000, per-question resampling.

| Metric | Mean | 95% CI | n |
|--------|------|--------|---|
| citation_precision | 0.973 | [0.953, 0.989] | 58 |
| citations_coverage | 1.000 | [1.000, 1.000] | 58 |
| gate_block_rate | 0.121 | [0.052, 0.207] | 58 |
| numeric_consistency_score | 0.928 | [0.864, 0.978] | 58 |
| retrieval_dense_hit_rate | 1.000 | [1.000, 1.000] | 58 |
| retrieval_hybrid_gain_rate | 0.707 | [0.586, 0.828] | 58 |
| retrieval_mrr | 0.627 | [0.511, 0.751] | 58 |
| retrieval_ndcg_at_1 | 0.546 | [0.420, 0.678] | 58 |
| retrieval_ndcg_at_3 | 0.523 | [0.427, 0.627] | 58 |
| retrieval_ndcg_at_5 | 0.503 | [0.411, 0.602] | 58 |
| retrieval_recall_at_1 | 0.534 | [0.397, 0.672] | 58 |
| retrieval_recall_at_3 | 0.672 | [0.552, 0.793] | 58 |
| retrieval_recall_at_5 | 0.690 | [0.569, 0.810] | 58 |
| retrieval_rerank_uplift | 0.052 | [-0.034, 0.207] | 58 |
| retrieval_sparse_hit_rate | 1.000 | [1.000, 1.000] | 58 |
| sentence_support_rate | 0.973 | [0.953, 0.989] | 58 |

## Sample Details

### Sample 1: q01

**Question:** What is FRTB and why does it matter for market risk?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- FRTB (Fundamental Review of the Trading Book) is a comprehensive suite of capital rules developed by the Basel Committee on Banking Supervision as part of Basel III, finalised in January...

**Unsupported Sentences:**
- By improving risk sensitivity and model risk governance, it seeks to create a stronger link between capital charges and the actual risk profile of trading activities.
- The significant increase in capital requirements for certain banks directly affects market-making capacity and the broader market-based financing landscape.

---

### Sample 2: q02

**Question:** Explain Delta in the context of derivatives risk.

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** ## TLDR
- Delta is the sensitivity of a derivative’s value to the underlying price level (a Greek).
- Delta risk is the linear estimate of the change in value due to a movement in a risk factor (equit...

---

### Sample 3: q03

**Question:** What is Gamma and how is it different from Delta?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- Gamma is the sensitivity of Delta to the underlying price, while Delta is the sensitivity to the underlying price level.
- Delta alone does not sufficiently cover the risks of options po...

---

### Sample 4: q04

**Question:** What is Vega and when is it important?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Vega risk is the potential loss due to a change in the implied volatility of an option (for instruments that feature optionality).
- Vega risk matters when instruments feature optionality, a...

---

### Sample 5: q05

**Question:** What is CVA and what risk does it represent?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- CVA stands for Credit Valuation Adjustment. It represents the risk of incurring mark‑to‑market losses from the deterioration in the creditworthiness of counterparties (the “price” of counter...

---

### Sample 6: q06

**Question:** What does FRTB stand for?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- FRTB stands for Fundamental Review of the Trading Book.
- It is a comprehensive suite of capital rules developed by the Basel Committee on Banking Supervision as part of Basel III.
- Finaliz...

---

### Sample 7: q07

**Question:** What is the purpose of FRTB?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- The purpose of FRTB is to improve the market risk capital framework, increase risk sensitivity and model risk governance, address identified shortcomings in the Basel II.5 framework, and...

---

### Sample 8: q08

**Question:** What is Credit Valuation Adjustment?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- **Credit Valuation Adjustment (CVA)** is an adjustment to the valuation of a derivative transaction to account for the credit risk of contracting parties.
- It is the price that an inves...

**Unsupported Sentences:**
- CVA risk is a specific component of the Basel III standards, with a regulatory framework to ensure banks hold sufficient capital against potential CVA losses.

---

### Sample 9: q09

**Question:** When was CVA introduced as a requirement?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- CVA was introduced as a requirement during the **2007/08 Global Financial Crisis**.

Citations: [source=corpus/regulatory_seed/md/en/wikipedia_cva.md chunk_id=wikipedia_cva.md:502ab4dfe6...

---

### Sample 10: q10

**Question:** What is XVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- XVA (X-Value Adjustment) is an umbrella term referring to a number of different "valuation adjustments" that banks must make when assessing the value of derivative contracts that they have e...

---

### Sample 11: q11

**Question:** What is the Basel Committee?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The Basel Committee is the Basel Committee on Banking Supervision (BCBS)

Citations: [source=corpus/regulatory_seed/pdf/en/iosco_iq_margin_2020.pdf chunk_id=iosco_iq_margin_2020.pdf:943cff06...

---

### Sample 12: q12

**Question:** When was FRTB finalized?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- FRTB was finalized in **January 2016**, as stated in the ICMA overview.
- The finalized document is titled *Minimum Capital Requirements for Market Risk*.
- It was developed by the Basel...

**Unsupported Sentences:**
- The purpose of the finalized framework is to address deficiencies in the market risk capital regime exposed by the financial crisis, ensuring banks maintain sufficient regulatory capital to absorb market price losses.

---

### Sample 13: q13

**Question:** What is Basel III?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- Basel III is a set of standards finalised in December 2017 that address shortcomings of the pre‑crisis regulatory framework and provide a regulatory foundation for a resilient banking sy...

---

### Sample 14: q14

**Question:** What is the difference between trading book and banking book?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- Under the Basel framework, instruments in the **trading book** are subject to market risk capital requirements, while instruments in the **banking book** are subject to credit risk capit...

---

### Sample 15: q15

**Question:** What is PnL attribution?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Profit and loss (P&L) attribution (PLA) is a method for assessing the robustness of banks’ risk management models by comparing the risk-theoretical P&L predicted by trading desk risk managem...

---

### Sample 16: q16

**Question:** What is backtesting in market risk?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- Backtesting in market risk is a validation process for banks using the internal models approach (IMA) that compares risk measures against both hypothetical and actual daily trading profi...

---

### Sample 17: q17

**Question:** What is risk factor eligibility?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- Risk factor eligibility is the determination that a risk factor passes the risk factor eligibility test (RFET), which requires a sufficient number of real prices that are representative ...

**Unsupported Sentences:**
- A risk factor that passes the RFET is classified as modellable and can be included in the bank’s internal expected shortfall (ES) model for regulatory capital requirements.

---

### Sample 18: q18

**Question:** What is DVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- DVA is Debit Valuation Adjustment: analogous to CVA, the adjustment (increment) to a derivative price due to the institution's own default risk.
- DVA is basically CVA from the counterparty’...

---

### Sample 19: q19

**Question:** What is FVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- FVA stands for Funding Valuation Adjustment.
- It is due to the funding implications of a trade that is not under a Credit Support Annex (CSA), or is under a partial CSA; essentially the...

**Unsupported Sentences:**
- FVA can be decomposed into FCA (Funding Cost Adjustment) for receivables, tied to the self-funded borrowing spread over Libor, and FBA (Funding Benefit Adjustment) for payables, tied to self-funded lending.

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

**Answer Preview:** 1) **TLDR**
- **MVA** stands for Margin Valuation Adjustment and refers to the funding costs of the initial margin specific to centrally cleared transactions.
- It may be calculated according to the g...

---

### Sample 22: q22

**Question:** What is ColVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- CollVA (ColVA) is the value of the optionality embedded in a CSA to post collateral in different currencies.

Citations: [source=corpus/regulatory_seed/pdf/en/iosco_iq_margin_2013_consultati...

---

### Sample 23: q23

**Question:** What is the default probability in CVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Default probability in CVA is the **market‑implied probability of default (PD)** obtained from credit spreads.
- It is expressed as a term structure and must be estimated from credit spreads...

---

### Sample 24: q24

**Question:** What is loss given default (LGD)?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- LGD is the loss given default.
- In regulatory market risk frameworks, LGD is used to calculate gross jump-to-default (JTD), with JTD(long) = max(LGD × notional + P&L, 0) and JTD(short) = mi...

---

### Sample 25: q25

**Question:** What is exposure at default (EAD)?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- Exposure at default (EAD) is the jump‑to‑default (JTD) position, i.e., the loss that would be incurred in the event of default.
- For a netting set, EAD NS is the exposure at default of ...

---

### Sample 26: q26

**Question:** What is the role of discount factors in CVA?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Discount factors in CVA reduce future exposures to present value, representing the time value of money.
- The CVA formula explicitly includes discount factors as one of its terms, alongside ...

**Unsupported Sentences:**
- Discount factors in CVA reduce future exposures to present value, representing the time value of money.
- The context indicates that discounting ensures the CVA calculation reflects the present value of future credit exposures, which is essential for representing the time value of money in the adjustment.

---

### Sample 27: q27

**Question:** What is CRR II?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- CRR II is the EU's Revised Capital Requirements Regulation that implements the Fundamental Review of the Trading Book (FRTB) and, together with CRR 3, forms a two‑step approach.
- Under ...

---

### Sample 28: q28

**Question:** What is the difference between FRTB and Basel II.5?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- FRTB was developed to address structural shortcomings in the Basel II.5 framework that remained unaddressed after the July 2009 reforms.
- While FRTB was not intended to increase capital...

---

### Sample 29: q29

**Question:** Does FRTB increase bank capital costs?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- FRTB does increase bank capital costs; it is clear from both BCBS and industry analysis that banks will see significant increases in their cost of capital, in particular to support their tra...

---

### Sample 30: q30

**Question:** What is the BCBS?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- BCBS stands for the Basel Committee on Banking Supervision.

Citations: [source=corpus/regulatory_seed/pdf/en/iosco_iq_margin_2020.pdf chunk_id=iosco_iq_margin_2020.pdf:943cff061b9e] [source...

---

### Sample 31: q31

**Question:** What is Theta in Greeks?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 2) Key Facts
- Greeks are sensitivities of a derivative value to small changes in risk factors (source: Background.md).
- Theta: sensitivity of a derivative's value to the passage of time (also known ...

---

### Sample 32: q32

**Question:** What is Rho in Greeks?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Rho is the sensitivity of a derivative’s value to changes in interest rates.
- Rho is also described as the rate of change of the value of the option with respect to the interest rate.

Cita...

---

### Sample 33: q33

**Question:** What is Volga?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Volga is a second-order Greek measuring the sensitivity of Vega to changes in implied volatility (also called vomma).

Citations: [source=corpus/regulatory_seed/pdf/en/bis_bcbs_d457.pdf chun...

---

### Sample 34: q34

**Question:** What is Vanna?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Vanna is a second-order Greek measuring the sensitivity of Delta to changes in implied volatility, equivalently the sensitivity of Vega to changes in the underlying price.
- It is listed amo...

---

### Sample 35: q35

**Question:** What is Charm?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- Charm is the sensitivity of Delta to the passage of time (also known as delta decay or DdeltaDtime).
- It is one of the “Greeks,” which are sensitivities of a derivative value to small c...

---

### Sample 36: q36

**Question:** What is the difference between implied and historical volatility?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 2) Key Facts
- Implied volatility is described as “the market's expectation of future” (truncated in the context).

Citations: [source=corpus/regulatory_seed/pdf/en/bis_bcbs_d457.pdf chunk_id=bis_bcbs...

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

**Answer Preview:** 1) **TLDR**
- Gamma hedging is adjusting a portfolio to reduce gamma exposure, making the hedge more stable to larger moves in the underlying asset price.

Citations: [source=corpus/Background.md chun...

---

### Sample 39: q39

**Question:** What is volatility skew?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- **Volatility skew** is the pattern where implied volatility varies across strike prices, typically with lower strikes having higher volatility (common in equity index options).
- It is a...

**Unsupported Sentences:**
- It is a subset of the broader observation that implied volatility is not constant across strikes, unlike the Black-Scholes model’s assumption.

---

### Sample 40: q40

**Question:** What is volatility smile?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- A volatility smile is a pattern where both out-of-the-money and in-the-money options have higher implied volatility than at-the-money options.

Citations: [source=corpus/Background.md chunk_...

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

**Answer Preview:** I do not know based on the provided context. The context does not contain a definition or discussion of model risk. To find this information, you might review foundational risk management documentatio...

**Unsupported Sentences:**
- To find this information, you might review foundational risk management documentation or regulatory publications specifically addressing model risk governance.

---

### Sample 43: q43

**Question:** What is counterparty credit risk?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Counterparty credit risk is the risk that a counterparty defaults (before final settlement).

Citations: [source=corpus/Background.md chunk_id=Background.md:56c9a05b3925] [source=corpus/regu...

---

### Sample 44: q44

**Question:** What is wrong-way risk?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Wrong‑way risk occurs when exposure to a counterparty increases as the counterparty’s credit quality deteriorates; for example, buying a put option from a bank on the bank’s own stock.

Cita...

---

### Sample 45: q45

**Question:** What is right-way risk?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Right-way risk occurs when exposure to a counterparty decreases as the counterparty’s credit quality deteriorates, reducing overall counterparty risk.
- It is the opposite of wrong-way risk....

---

### Sample 46: q46

**Question:** What is a credit support annex (CSA)?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- A Credit Support Annex (CSA) is a legal document that supplements the ISDA Master Agreement, governing the terms for posting and receiving collateral between counterparties to mitigate credi...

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

**Answer Preview:** 1) **TLDR**
- Variation margin is the margin that protects the transacting parties from the current exposure that has already arisen (or been incurred) to one of the parties from changes in the mark-t...

---

### Sample 49: q49

**Question:** What is value at risk (VaR)?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- Value‑at‑risk (VaR) is a model that must be used to measure default risk under the minimum capital requirements for market risk.

Citations: [source=corpus/regulatory_seed/pdf/en/bis_bcbs_d4...

---

### Sample 50: q50

**Question:** What is expected shortfall (ES)?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- Expected shortfall (ES) is a measure of the average of all potential losses exceeding the VaR at a given confidence level.
- ES is used in the internal models approach to determine marke...

---

### Sample 51: q51

**Question:** Under the Basel maturity method, what risk weight applies to bonds with a coupon of less than 3% and a residual maturity of 3 to 6 months, and how does it compare with the weight for 6 to 12 months?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- For bonds with a coupon of less than 3%, the risk weight is 0.40% for residual maturity of 3 to 6 months and 0.70% for residual maturity of 6 to 12 months.
- The risk weight for the 6 to 12 ...

---

### Sample 52: q52

**Question:** What are the correlations between the 1-year and 5-year interest rate risk factors for specified currencies under the Basel CVA framework?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 2) Key Facts
- The interest rate delta risk factors are the absolute changes of the risk‑free yields for five tenors: 1 year, 2 years, 5 years, 10 years and 30 years.
- The correlation matrix for thes...

---

### Sample 53: q53

**Question:** In the FSB review of OTC derivatives market effectiveness, what was the notional amount outstanding of interest rate derivatives and what percentage of the total OTC derivatives market did it represent?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- In the FSB review of OTC derivatives market effectiveness, the notional amount outstanding of interest rate derivatives was US$368 trillion, representing 81.1% of the total OTC derivatives m...

---

### Sample 54: q54

**Question:** According to the Basel delta GIRR correlation table, what is the correlation between the 1-year and 10-year risk-free yield curve tenors, and between the 0.25-year and 0.5-year tenors?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The Basel delta GIRR correlation table shows that the correlation between the 0.25-year and 0.5-year risk-free yield curve tenors is 97.0%.

Citations: [source=corpus/regulatory_seed/pdf/en/...

---

### Sample 55: q55

**Question:** As at end-June 2017, what was China's implementation status for margin requirements and platform trading under the FSB OTC derivatives reforms?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- As at end‑June 2017, China’s margin requirements status was **Blue+** under the FSB OTC derivatives reforms.
- China’s platform trading status was **Red** as at the same date.
- The clas...

---

### Sample 56: q56

**Question:** What risk weight applies to reference credit spread vega risk in bucket 11 under the Basel CVA framework (BCBS d488)?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The BCBS d488 document lists a risk weight of 12.0% for HY/NR bucket 11 in its Credit Valuation Adjustment risk table.
- The same document defines reference credit spread vega risk as a simu...

**Unsupported Sentences:**
- The bucket 11 risk weight and the 100% cap are part of the recalibrated standardized approach (SA-CVA), which directly affects the capital requirements for counterparty credit risk and the cost of hedging CVA exposures.

---

### Sample 57: q57

**Question:** In the Basel maturity method, which maturity band carries a risk weight of 8.00% for coupon less than 3%?

**Gate Status:** ❌ BLOCKED
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) **TLDR**
- The maturity band "12 to 20 years" carries a risk weight of 8.00% for bonds with a coupon of less than 3%.
- The risk weights are set out in Table 4 of the Basel maturity method, where e...

---

### Sample 58: q58

**Question:** Under the Basel liquidity horizon tables, how many liquidity horizon buckets are defined for the case 0<=t<0.75, and what are the bucket boundaries that follow it?

**Gate Status:** ✅ PASS
**Answer Present + Valid Citation:** yes

**Answer Preview:** 1) TLDR
- The standard bucket row starting with 0 ≤ t < 0.75 contains 9 buckets.
- The subsequent boundaries are 0.75 ≤ t < 1.5, 1.5 ≤ t < 4, 4 ≤ t < 7, 7 ≤ t < 12, 12 ≤ t < 18, 18 ≤ t < 25, 25 ≤ t < ...

---

## Recommendations
