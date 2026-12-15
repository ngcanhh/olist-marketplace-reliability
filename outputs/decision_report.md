# Olist Marketplace Reliability — Decision Report

**Historical decision study · SQL / Python · Apr–Jun 2018 test period**

Read this report directly on GitHub. For editable assumptions, download the [Excel scenario workbook](scenario/intervention_scenarios.xlsx), or download the [standalone HTML file](decision_report.html) and open it in a browser. GitHub's HTML file view shows source code.

## The decision

Which sellers should an operations team investigate when it can review **10 sellers per month**?

Retain **Recent volume**, selected on Oct–Dec 2017 validation. On Apr–Jun 2018, it captured **110 of 419 late orders (26.3%)** within the common eligible seller pool, using **30 seller-month review slots**. The results do not justify added targeting complexity for this objective and sample.

These are historical targeting results. They do not measure prevented delays, seller fault, realised savings or current Olist performance.

## How the evidence was built

Original CSVs → checksummed raw tables → one-row-per-order mart → as-of seller snapshots → temporal policy evaluation.

All 99,441 source orders are preserved. Items, payments and reviews are aggregated separately before joining. KPI-specific eligibility keeps usable records without inventing missing dates. Seller features use events before the decision cutoff; final status and reviews are excluded from scoring.

See the [join model](../docs/order_mart_contract.md#join-model) and [methodology](../docs/methodology.md) for definitions and assumptions.

## Temporal test policy comparison

![Policy comparison](figures/policy_comparison.png)

| Policy | Late orders captured | Eligible-pool capture | Difference vs volume (pp) | Selected target orders |
| --- | --- | --- | --- | --- |
| Peer-adjusted excess | 71 | 16.9% | -9.31 | 1700 |
| Expected late volume | 109 | 26.0% | -0.24 | 2898 |
| Raw late rate | 32 | 7.6% | -18.62 | 650 |
| Recent volume | 110 | 26.3% | +0.00 | 2841 |

All policies share seller eligibility, target cohorts and review capacity. The rule is chosen on validation; test results do not change that selection.

![Monthly capture](figures/monthly_capture.png)

## Coverage: the denominator matters

Of **19,307 observed delivered target orders**, **10,305 (53.4%)** belonged to eligible sellers. The headline 26.3% capture is conditional on that pool.

Across all **821 observed late target orders**, the selected shortlist captures **13.4%**. Canceled, unresolved, multi-seller and insufficient-history cases are not silently classified as on time. Even the broader denominator is conditional on observed delivered single-seller targets.

![Coverage boundary](figures/coverage_boundary.png)

## Robustness and limits

![Sensitivity](figures/sensitivity.png)

The validation-leading challenger, **Expected late volume**, differs from volume by **-0.24 percentage points** on test. The conditional weekly-block bootstrap interval spans **-1.72 to 0.40 points**. It holds shortlists fixed and omits policy-selection uncertainty and some cross-week seller dependence.

The source is a final historical snapshot with no metadata change logs or cancellation times. Event-time availability relies on recorded timestamps and metadata assumptions. Completed histories and evidence thresholds limit coverage. There are only 3 test months.

The validation protocol was corrected during development to allow labels to mature before test decisions. This is a development backtest, not a preregistered independent replication.

## Business interpretation

![Review association](figures/review_association.png)

Low reviews are associated with late delivery among rated orders. This does not establish the revenue caused by delays or the benefit of investigating a seller.

## Historical investigation shortlist — June 2018

Selected using **Recent volume** at **10 reviews/month**, based on evidence before the decision cutoff, subject to the source metadata assumptions.

| Rank | Seller ID | Recent approvals | Resolved history | Historical late rate | Median preparation (h) |
| --- | --- | --- | --- | --- | --- |
| 1 | 955fee9216a65b617aa5c0531780ce60 | 173 | 401 | 11.2% | 30.4 |
| 2 | 7d13fca15225358621be4086e1eb0964 | 162 | 166 | 21.7% | 80.7 |
| 3 | 1025f0e2d44d7041d6cf58b6550e0bfa | 115 | 168 | 11.9% | 48.0 |
| 4 | 2eb70248d66e0e3ef83659f71b244378 | 89 | 30 | 43.3% | 239.0 |
| 5 | da8622b14eb17ae2831f4ac5b9dab84a | 87 | 285 | 11.2% | 35.9 |
| 6 | 6560211a19b47992c3666cc44a7e94c0 | 85 | 209 | 11.5% | 29.5 |
| 7 | 4869f7a5dfa277a7dca6462dcf3b52b2 | 75 | 272 | 24.6% | 40.4 |
| 8 | 4a3ca9315b744ce9f8e9374361493884 | 75 | 265 | 24.5% | 35.1 |
| 9 | 8b321bb669392f5163d04c59e235e066 | 75 | 380 | 15.5% | 34.6 |
| 10 | 1f50f920176fa81dab994f9023523100 | 73 | 285 | 16.8% | 92.4 |

Verify event completeness, inspect approval-to-handover coordination, and compare destination/category mix. Historical late rates describe resolved history; the list does not establish seller fault. Active sellers without sufficient resolved history remain in a separate coverage queue.

## Break-even scenario

**Assumptions, not observed business impact.** CU means illustrative currency units.

| Input or result | Value |
| --- | ---: |
| Historical late orders captured | 110 |
| Seller-month review slots | 30 |
| Assumed prevention effectiveness | 25% |
| Assumed benefit per avoided event | 25 CU |
| Assumed cost per review | 25 CU |
| Potential net benefit | -62.50 CU |
| Break-even effectiveness | 27.3% |

Potential net benefit = captured late events × prevention effectiveness × benefit per avoided event − review slots × cost per review.

Change assumptions in the [Excel workbook](scenario/intervention_scenarios.xlsx) or download and open the [interactive HTML report](decision_report.html). The [scenario CSV](actions/benefit_scenarios.csv) contains the pipeline-generated scenarios. Inputs are editable in those downloaded files; this GitHub report is a readable static view.

## Next business step

Run a seller-level controlled pilot, stratified by volume and historical performance. Define treatment and follow-up before launch, determine sample size from a useful effect, and track lateness alongside cancellations, unresolved outcomes, effort, promised-window length and delivery lead times. Record actual costs. Only intervention evidence can establish realised value.

Source: [Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), 2016–2018, CC BY-NC-SA 4.0. See the [decision memo](../docs/decision_memo.md) and [executed notebook](../notebooks/01_results.ipynb).
