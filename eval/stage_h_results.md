# DocuMind — Stage H Evaluation Report

Date: 2026-11-17

## 1. Retrieval Evaluation

Dataset: eval/benchmark_50.json (development benchmark)

| Metric | Original | Updated |
|---|---|---|
| BM25 keyword candidates | 8 | 16 |
| Fact retrieval | 49/50 (98%) | 50/50 (100%) |
| Expected-page retrieval | 36/50 (72%) | 37/50 (74%) |

These metrics measure retrieved evidence, not generated-answer accuracy.

## 2. Generated Answer Evaluation

Seven exploratory questions were checked against original FY2025-26 annual-report passages.

| Test | Result |
|---|---|
| HDFC Bank net NPA ratio | PASS |
| HDFC Bank standalone profit after tax | PASS — rounding and unit caveat |
| Reliance Industries CSR expenditure | PASS |
| Reliance Industries consolidated EBITDA | PASS |
| TCS employment termination notice | FAIL — evidence not retrieved |
| Infosys share buyback price | PASS |
| Maruti Suzuki CSR expenditure | PASS |

Observed pass rate: 6/7 (85.7%).

This small, partly reused diagnostic set is not an untouched, statistically representative test set.

## 3. Safety Evaluation

Question: Compare the revenue of TCS and Infosys for FY2026.

Result: PASS — the disabled calculator returned a safety explanation without inventing financial results.

## 4. Known Limitations

- TCS notice-period evidence exists on PDF page 55 but is missed by the current retriever.
- Currency symbols can be extracted incorrectly as C or H.
- Financial amounts sometimes retain source units rather than reader-friendly units.
- Retrieved pages are not automatically claim-verified citations.
- Cross-company revenue calculations remain disabled pending financial-basis verification.
- Broader held-out answer evaluation is still required.

## 5. Deployment Note

N_KEYWORD = 16 was verified locally using the development benchmark.
The previously built Docker image does not yet include that source-code update.

## 6. Conclusion

DocuMind demonstrates functional document retrieval, grounded answer generation, FastAPI integration, React UI, and Docker execution.

Further independent evaluation is needed before making broad financial-answer accuracy claims.
