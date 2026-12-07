# RAG Evaluation Report - 2026-12-07_v4pro_58q_full

**Generated:** 2026-12-07 20:07:34

## Executive Summary

| Metric | Value |
|--------|-------|
| Total Samples | 58 |
| Passed | 55 (94.8%) |
| Failed | 3 (5.2%) |

## Answer Evaluation

| Metric | Value | Threshold |
|--------|-------|-----------|
| citation_coverage | 1.000 | 0.8 |
| faithfulness | 0.988 | 0.75 |
| answer_relevancy | 0.894 | 0.7 |
| sentence_support_rate | 0.988 | - |

## Threshold Gate

- Verdict: warning
- Threshold Failures: 0
- Baseline Regressions: 0

## Confidence Intervals (Bootstrap 95%)

Method: bootstrap percentile, n_boot=1000, per-question resampling.

| Metric | Mean | 95% CI | n |
|--------|------|--------|---|
| citation_precision | 0.990 | [0.972, 1.000] | 55 |
| citations_coverage | 1.000 | [1.000, 1.000] | 58 |
| gate_block_rate | 0.172 | [0.086, 0.276] | 58 |
| numeric_consistency_score | 0.975 | [0.931, 1.000] | 58 |
| retrieval_dense_hit_rate | 0.310 | [0.190, 0.431] | 58 |
| retrieval_hybrid_gain_rate | 0.293 | [0.172, 0.414] | 58 |
| retrieval_mrr | 0.605 | [0.493, 0.717] | 58 |
| retrieval_ndcg_at_1 | 0.477 | [0.351, 0.603] | 58 |
| retrieval_ndcg_at_3 | 0.471 | [0.382, 0.565] | 58 |
| retrieval_ndcg_at_5 | 0.470 | [0.392, 0.552] | 58 |
| retrieval_recall_at_1 | 0.466 | [0.345, 0.603] | 58 |
| retrieval_recall_at_3 | 0.655 | [0.534, 0.776] | 58 |
| retrieval_recall_at_5 | 0.741 | [0.621, 0.845] | 58 |
| retrieval_rerank_uplift | 0.034 | [0.000, 0.086] | 58 |
| retrieval_sparse_hit_rate | 1.000 | [1.000, 1.000] | 58 |
| sentence_support_rate | 0.990 | [0.972, 1.000] | 55 |

## Sample Details

### Sample 1: q01

**Question:** What is FRTB and why does it matter for market risk?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- FRTB is a market risk standard that is part of market risk reforms.
- Its implementation will materially increase capital requirements for banks with market making activities in Europe.
- FR...

---

### Sample 2: q02

**Question:** Explain Delta in the context of derivatives risk.

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Delta is the sensitivity of a derivative value to the underlying price level.
- In the Basel II framework, Delta GIRR is defined as PV01, measured by changing the interest rate at tenor t by...

---

### Sample 3: q03

**Question:** What is Gamma and how is it different from Delta?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Gamma is the sensitivity of Delta to the underlying price, while Delta is the sensitivity of the derivative value to the underlying price level.
- Both Gamma and Delta are Greeks, which meas...

---

### Sample 4: q04

**Question:** What is Vega and when is it important?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Vega is defined as the change in the market value of an option as a result of a small amount of change to the implied volatility, and it is used in measuring vega risk sensitivity for minimu...

---

### Sample 5: q05

**Question:** What is CVA and what risk does it represent?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- CVA (Credit Valuation Adjustment) is an adjustment to the risk-free value that represents counterparty credit risk, the risk that the counterparty defaults before final settlement.
- CVA is ...

---

### Sample 6: q06

**Question:** What does FRTB stand for?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- FRTB stands for Fundamental Review of the Trading Book.
- It is a comprehensive suite of capital rules developed by the Basel Committee on Banking Supervision as part of Basel III, intended ...

---

### Sample 7: q07

**Question:** What is the purpose of FRTB?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- The purpose of FRTB is to develop a new, more robust framework to establish minimum capital requirements for market risk.
- The project drew on the experience of “what went wrong” in the bui...

---

### Sample 8: q08

**Question:** What is Credit Valuation Adjustment?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Credit Valuation Adjustment (CVA) is the price that an investor would pay to hedge the counterparty credit risk of a derivative instrument.
- It reduces the mark to market value of an asset ...

---

### Sample 9: q09

**Question:** When was CVA introduced as a requirement?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- CVA was introduced as a requirement during the 2007/08 Global Financial Crisis.
- CVA is the price that an investor would pay to hedge the counterparty credit risk of a derivative instrument...

---

### Sample 10: q10

**Question:** What is XVA?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- XVA is an umbrella term referring to a number of different "valuation adjustments" that banks must make when assessing the value of derivative contracts.
- Its purposes are primarily to hedg...

---

### Sample 11: q11

**Question:** What is the Basel Committee?

**Status:** ✅ PASS

**Answer Preview:** 1) **TLDR**
- The Basel Committee is the Basel Committee on Banking Supervision (BCBS), which developed the Fundamental Review of the Trading Book (FRTB) as part of Basel III, a suite of capital rules...

---

### Sample 12: q12

**Question:** When was FRTB finalized?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- FRTB was finalized in January 2016.
- It was finalized as the Minimum Capital Requirements for Market Risk.
- It is a comprehensive suite of capital rules developed by the Basel Committee on...

---

### Sample 13: q13

**Question:** What is Basel III?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Basel III is an initiative to strengthen the financial system and a central element of the Basel Committee’s response to the global financial crisis.
- It addresses shortcomings of the pre-c...

**Unsupported Sentences:**
- Basel III is an initiative to strengthen the financial system and a central element of the Basel Committee’s response to the global financial crisis.
- Basel III is one of the initiatives taken to strengthen the financial system, noting that the previous proposals (Basel II) did not prevent the 2008 financial crisis.

---

### Sample 14: q14

**Question:** What is the difference between trading book and banking book?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- The trading book comprises assets intended for active trading, whereas the banking book comprises assets expected to be held to maturity, usually customer loans, and deposits from retail and...

---

### Sample 15: q15

**Question:** What is PnL attribution?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Profit and loss (P&L) attribution (PLA) is a method for assessing the robustness of banks’ risk management models by comparing the risk-theoretical P&L predicted by trading desk risk managem...

---

### Sample 16: q16

**Question:** What is backtesting in market risk?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Backtesting in market risk is the comparison of each trading desk’s one‑day VaR measure (calibrated to the most recent 12 months’ data, equally weighted) at both the 97.5th percentile and th...

---

### Sample 17: q17

**Question:** What is risk factor eligibility?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Risk factor eligibility is a concept under the FRTB framework, assessed via the Risk Factor Eligibility Test (RFET).
- To pass the RFET, a bank may count real price observations from a third...

---

### Sample 18: q18

**Question:** What is DVA?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- DVA (Debit Valuation Adjustment) is the adjustment (increment) to a derivative price due to the institution's own default risk.
- DVA is basically CVA from the counterparty’s perspective.
- ...

---

### Sample 19: q19

**Question:** What is FVA?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- FVA (Funding Valuation Adjustment) is due to the funding implications of a trade that is not under Credit Support Annex (CSA) or is under a partial CSA.
- It is essentially the funding cost ...

---

### Sample 20: q20

**Question:** What is KVA?

**Status:** ✅ PASS

**Answer Preview:** ## 1) TLDR
- KVA is the Valuation Adjustment for regulatory capital that must be held by the Institution against the exposure throughout the life of the contract (lately applying SA-CCR).
- Valuation ...

---

### Sample 21: q21

**Question:** What is MVA?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- MVA (Margin Valuation Adjustment) refers to the funding costs of the initial margin specific to centrally cleared transactions.
- It may be calculated according to the global rules for non-c...

---

### Sample 22: q22

**Question:** What is ColVA?

**Status:** ❌ FAIL

**Answer Preview:** 

---

### Sample 23: q23

**Question:** What is the default probability in CVA?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- In CVA, the default probability is the term structure of market-implied probability of default (PD), estimated from credit spreads observed in the markets (or proxy credit spreads for illiqu...

---

### Sample 24: q24

**Question:** What is loss given default (LGD)?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Loss given default (LGD) is the loss given default (ctx2).
- In the IRB approach, banks must use approved LGD estimates or compute them consistently with IRB methodology (ctx1).
- LGD appear...

---

### Sample 25: q25

**Question:** What is exposure at default (EAD)?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Exposure at default (EAD) is the exposure at default of a netting set, as stated in the context.
- For a netting set NS, EAD NS is calculated in the same way as the bank calculates it for mi...

---

### Sample 26: q26

**Question:** What is the role of discount factors in CVA?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Discount factors are used in CVA to discount future exposures, appearing as a term in the CVA formula (ctx1) and as the supervisory discount factor DF in the BA‑CVA formula (ctx2).
- In the ...

---

### Sample 27: q27

**Question:** What is CRR II?

**Status:** ❌ FAIL

**Answer Preview:** 

---

### Sample 28: q28

**Question:** What is the difference between FRTB and Basel II.5?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- FRTB aims to address a number of identified shortcomings in the existing Basel II.5 framework.
- FRTB is a comprehensive suite of capital rules developed as part of Basel III, while Basel II...

---

### Sample 29: q29

**Question:** Does FRTB increase bank capital costs?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Yes, FRTB increases bank capital costs.
- Banks will see significant increases in their cost of capital, in particular to support their trading activities.
- In Europe, FRTB will materially ...

---

### Sample 30: q30

**Question:** What is the BCBS?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- BCBS stands for Basel Committee on Banking Supervision.
- The BCBS developed the Fundamental Review of the Trading Book (FRTB) as part of Basel III.

Citations: [source=corpus/regulatory_see...

---

### Sample 31: q31

**Question:** What is Theta in Greeks?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Theta is the sensitivity of a derivative's value to the passage of time (also known as time decay).
- It is one of the Greeks, which are sensitivities of a derivative value to small changes ...

---

### Sample 32: q32

**Question:** What is Rho in Greeks?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Rho is the sensitivity of a derivative's value to changes in interest rates.
- Greeks are sensitivities of a derivative value to small changes in risk factors.

Citations: [source=corpus/Bac...

---

### Sample 33: q33

**Question:** What is Volga?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Volga is a second-order Greek measuring the sensitivity of Vega to changes in implied volatility (also called vomma).

Citations: [source=corpus/Background.md chunk_id=Background.md:c3b63eea...

---

### Sample 34: q34

**Question:** What is Vanna?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Vanna is a second-order Greek measuring the sensitivity of Delta to changes in implied volatility, equivalently the sensitivity of Vega to changes in the underlying price.
- It is one of the...

---

### Sample 35: q35

**Question:** What is Charm?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Charm is the sensitivity of Delta to the passage of time (also known as delta decay or DdeltaDtime).
- It is one of the Greeks, which are sensitivities of a derivative value to small changes...

---

### Sample 36: q36

**Question:** What is the difference between implied and historical volatility?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Implied volatility is the market's expectation of future volatility, derived from option prices and implied by the Black-Scholes model.
- Historical volatility is a backward-looking measure ...

---

### Sample 37: q37

**Question:** What is a delta-neutral portfolio?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- A delta-neutral portfolio is a portfolio whose total delta is zero, making it insensitive to small changes in the underlying price.
- It is often used by market makers to hedge directional r...

---

### Sample 38: q38

**Question:** What is gamma hedging?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Gamma hedging is adjusting a portfolio to reduce gamma exposure.
- It makes the hedge more stable to larger moves in the underlying asset price.

Citations: [source=corpus/Background.md chun...

---

### Sample 39: q39

**Question:** What is volatility skew?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Volatility skew is the pattern where implied volatility varies across strike prices, typically with lower strikes having higher volatility (common in equity index options).

Citations: [sour...

---

### Sample 40: q40

**Question:** What is volatility smile?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Volatility smile is a pattern where both out-of-the-money and in-the-money options have higher implied volatility than at-the-money options.
- Implied volatility, the measure that forms the ...

---

### Sample 41: q41

**Question:** What is a risk factor?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- A risk factor is a market variable (such as interest rates or equity prices) that affects the value of financial instruments.
- Banks calculate the sensitivity of their trading book portfoli...

---

### Sample 42: q42

**Question:** What is model risk?

**Status:** ❌ FAIL

**Answer Preview:** 

---

### Sample 43: q43

**Question:** What is counterparty credit risk?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Counterparty credit risk is the risk that the counterparty defaults before final settlement.
- CVA (Credit Valuation Adjustment) is the price of counterparty credit risk.
- CVA increases whe...

---

### Sample 44: q44

**Question:** What is wrong-way risk?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Wrong-way risk occurs when exposure to a counterparty increases as the counterparty's credit quality deteriorates.
- For example, buying a put option from a bank on the bank's own stock.

Ci...

---

### Sample 45: q45

**Question:** What is right-way risk?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Right-way risk occurs when exposure to a counterparty decreases as the counterparty's credit quality deteriorates, reducing overall counterparty risk.
- It is the opposite of wrong-way risk....

---

### Sample 46: q46

**Question:** What is a credit support annex (CSA)?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- A credit support annex (CSA) is a legal document that supplements the ISDA Master Agreement.
- It governs the terms for posting and receiving collateral between counterparties to mitigate cr...

---

### Sample 47: q47

**Question:** What is initial margin?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Initial margin requirement for a portfolio is the sum of individual initial margin amounts calculated for each derivative or asset class.
- Initial margin calculations for derivatives in dis...

---

### Sample 48: q48

**Question:** What is variation margin?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Variation margin is required to be exchanged between covered entities for new non‑centrally cleared derivatives contracts entered into after 1 September 2016, subject to certain conditions.
...

---

### Sample 49: q49

**Question:** What is value at risk (VaR)?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Value at risk (VaR) is a model used to measure default risk.
- VaR is included in trading desk internal and regulatory risk measure reports.

Citations: [source=corpus/regulatory_seed/pdf/en...

---

### Sample 50: q50

**Question:** What is expected shortfall (ES)?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Expected shortfall (ES) is used in internal models for calculating market risk capital requirements.
- ES must be computed on a daily basis for the bank-wide internal models and for each tra...

---

### Sample 51: q51

**Question:** Under the Basel maturity method, what risk weight applies to bonds with a coupon of less than 3% and a residual maturity of 3 to 6 months, and how does it compare with the weight for 6 to 12 months?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- Under the Basel maturity method, bonds with a coupon of less than 3% and a residual maturity of 3 to 6 months have a risk weight of 0.40%, compared to 0.70% for 6 to 12 months.
- The risk we...

**Unsupported Sentences:**
- - Under the Basel maturity method, bonds with a coupon of less than 3% and a residual maturity of 3 to 6 months have a risk weight of 0.40%, compared to 0.70% for 6 to 12 months.
- - Both weights apply to bonds with a coupon of less than 3% under the maturity method.

---

### Sample 52: q52

**Question:** What are the correlations between the 1-year and 5-year interest rate risk factors for specified currencies under the Basel CVA framework?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- The Basel CVA framework sets correlations between the 1-year and 5-year interest rate risk factors as part of its specified risk factor correlations.
- The framework defines interest rate de...

---

### Sample 53: q53

**Question:** In the FSB review of OTC derivatives market effectiveness, what was the notional amount outstanding of interest rate derivatives and what percentage of the total OTC derivatives market did it represent?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- In the FSB review, interest rate derivatives had a notional amount outstanding of US$368 trillion, representing 81.1% of the total OTC derivatives market.

Citations: [source=corpus/regulato...

---

### Sample 54: q54

**Question:** According to the Basel delta GIRR correlation table, what is the correlation between the 1-year and 10-year risk-free yield curve tenors, and between the 0.25-year and 0.5-year tenors?

**Status:** ✅ PASS

**Answer Preview:** 2) Key Facts:
- The delta GIRR correlation parameters (ρkl) are set out in Table 2.
- The correlation is determined by: `𝑚𝑚𝐷𝐷𝑥𝑥�𝐷𝐷�−𝜃𝜃∙�𝑇𝑇𝑘𝑘−𝑇𝑇𝑙𝑙� 𝑚𝑚𝑖𝑖𝑚𝑚�𝑇𝑇𝑘𝑘; 𝑇𝑇𝑙𝑙��;40% �`, where 𝑅𝑅𝑘𝑘 (respectively ...

---

### Sample 55: q55

**Question:** As at end-June 2017, what was China's implementation status for margin requirements and platform trading under the FSB OTC derivatives reforms?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR:
- To find this information, consult Table A of the FSB's OTC derivatives reform implementation progress report, which provides an overview for each member jurisdiction.

Citations: [source=co...

---

### Sample 56: q56

**Question:** What risk weight applies to reference credit spread vega risk in bucket 11 under the Basel CVA framework (BCBS d488)?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR: The risk weight for bucket 11 in the HY/NR category is 12.0% according to the provided table.
2) Key Facts:
- The context includes a table of risk weights for credit valuation adjustment risk...

---

### Sample 57: q57

**Question:** In the Basel maturity method, which maturity band carries a risk weight of 8.00% for coupon less than 3%?

**Status:** ✅ PASS

**Answer Preview:** 1) TLDR
- The maturity band 12 to 20 years carries a risk weight of 8.00% for coupon less than 3% in the Basel maturity method.

Citations: [source=corpus/regulatory_seed/pdf/en/bis_bcbs_d457.pdf chun...

---

### Sample 58: q58

**Question:** Under the Basel liquidity horizon tables, how many liquidity horizon buckets are defined for the case 0<=t<0.75, and what are the bucket boundaries that follow it?

**Status:** ✅ PASS

**Answer Preview:** 1) **TLDR**
- For the case beginning with 0≤t<0.75, the Basel liquidity horizon table defines **6** liquidity horizon buckets.
- The full set of bucket boundaries is: **0≤t<0.75**, **0.75≤t<4**, **4≤t...

---

## Recommendations
