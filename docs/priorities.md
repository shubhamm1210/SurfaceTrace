# Phase 7 · Explainable remediation priorities

[Overview](screenshots/risk-overview.png) · [Queue](screenshots/risk-queue.png) · [Evidence drawer](screenshots/risk-detail.png) · [Mobile range](screenshots/risk-mobile-detail.png)

POST /priorities/runs accepts only the violet-v1 fixture. GET /priorities lists current records. GET /priorities/{id} includes historical calculations. POST /priorities/{id} accepts Open, Under review, Acknowledged or Resolved. Resolution does not verify a fix. GET /priorities/summary supplies Overview counts. No assessment permission is granted. No command, network assessment or remediation is executed.

## Policy ST-7.0

The [weights](../backend/risk_policy.json) are prototype policy choices. They have no probability interpretation or official banking endorsement. Change the version alongside weights, keep nonnegative weights summing to 100 and rebuild the API. Each contribution is the normalized input multiplied by its weight.

| Factor | Points | Normalization |
| --- | ---: | --- |
| Severity | 25 | Supported CVSS base score divided by 10 |
| Likelihood | 20 | Listed KEV uses 1. Otherwise use EPSS probability when KEV is explicitly false. No additional KEV bonus |
| Exposure | 20 | Website declaration on the component host, external 1 or internal 0.25 |
| Criticality | 20 | Critical 1, high 0.75, medium 0.5, low 0.25 |
| Dependencies | 15 | Distinct services with confirmed paths divided by three, capped at 1 |

The highest [declared importance](../datasets/synthetic/criticality.json) among confirmed service paths is used once. Without such paths, the site declaration supplies importance when available and dependency breadth stays unknown. Provider names and uncertain paths remain visible. Ownership, environment, API discrepancies and intelligence changes supply context without additional points. Public changes update the applicable inputs. The model uses the fixed component exercise and latest public series, falling back to the captured Phase 6 catalogue. It uses the saved supply snapshot or the same bounded demo graph. Website exposure is a proxy and does not establish component reachability.

Only affected records are eligible. Missing factors span zero through their full weight and withhold the single score. Complete totals are rounded to two decimals. High starts at 60, critical at 80, medium at 40 and low is below 40. Evidence confidence is separate. The original observation time, provider retrieval metadata, assessment rationale and conflicts are preserved. No time decay is assumed. Confirm the current vendor-supported release before using an upstream fixed boundary. Optional local AI selects a verified recommendation with source references. Numerical calculations and remediation facts come from the engine.

## Verification and limitations

The seeded workspace produced 34 records. Two high results scored 72.23 and 72.22. Unknown exposure gave two ranges of 45.22–65.22 and 50.45–70.45. Twelve applicability reviews, one shadow asset, one externally exposed non-production site and two undocumented operations also required review. Fourteen unaffected records received no score. Reprocessing retained 34 unique rows with one revision each. An isolated KEV change test verified that only the affected record acquired a second revision. A local Qwen request passed reference checks in 17.98 seconds.

Run `python backend/evaluate_risk.py` in the project environment. Both methods receive the same [fictional cases](../evaluation/risk-cases.json). The baseline orders by severity. The [reference order](../datasets/ground_truth/risk.json) reflects a continuity exercise prioritising known exploitation, customer transfers and shared services. Predictions are computed before loading these judgements. Six unranked policy controls cover unaffected, missing, conflicting and uncertain evidence plus missing exposure and importance. They test the policy gate using declared states. Database integration tests separately cover replay and changing intelligence.

| Split | Severity NDCG / pair agreement | Context NDCG / pair agreement |
| --- | --- | --- |
| Development · 6 cases | 0.5862 / 7 of 15 | 1.0000 / 15 of 15 |
| Held · 8 cases | 0.5489 / 14 of 28 | 0.9943 / 27 of 28 |

Full-list NDCG assigns relevance n through 1 in reference order, exponential gain and log-base-two position discount. Pair agreement requires strict order. The contextual result placed shared ahead of ledger on the held split. Shifting ten points from criticality to severity reduced held NDCG to 0.9507 and agreement to 25 of 28. The [report](../evaluation/risk-results.json) lists every disagreement and monotonicity check. These small author-defined scenarios have no independent expert validation and cannot establish real-world ranking performance.
