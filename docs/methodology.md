# Methodology

## Decision and estimand

The stakeholder is a marketplace seller operations manager. On the first day of each month, select at most ten sellers for investigation. The objective is to capture the largest count of next-month observed late orders within a common eligible seller pool. One review slot is one seller-month; a seller selected in three months consumes three slots. This does not estimate which sellers respond best to an intervention.

An order is late if its actual delivery calendar date exceeds its estimated delivery calendar date. Delivery during the promised day is on time. Source timestamps are naive wall-clock values; no unsupported timezone conversion is applied.

## Data contracts and money

The enriched mart retains all 99,441 source orders. Items, payments and reviews are aggregated independently before joining. Product and translation keys are checked. Dominant category is chosen by merchandise value, then item count, then category name. Missing categories remain visible. Two untranslated codes have explicit SQL mappings.

Merchandise value, freight charged and recorded payment totals independently reconcile to source aggregates: 13,591,643.70, 2,251,909.54 and 16,008,872.12 respectively, in source monetary units. Freight is a charge, not measured logistics cost; payments are not platform revenue. Payment-versus-item-plus-freight differences are retained rather than forced to balance. Late-order monetary exposure is not lost revenue or profit.

For multiple reviews, select the earliest answered review, then review ID and score for deterministic ties. Reviews never feed seller features or delivery eligibility. Low reviews mean scores one or two, conditional on having a selected review.

The delivery mart has separate lateness, preparation and transit flags. Each checks the status, presence and chronology needed for that KPI. Missing handover need not exclude a valid lateness label. Missing actual delivery remains unknown. Preserve no-item orders; initial seller diagnosis requires exactly one seller. See `order_mart_contract.md` for exact boundaries.

## Temporal protocol

| Role | Windows | Use |
| --- | --- | --- |
| Fixed category groups | Purchases before 1 October 2017 | Five largest categories, all others grouped as other |
| Validation decisions | 1 October, 1 November, 1 December 2017 | Select one policy at ten-review capacity |
| Label-maturity separation | January–March 2018 | Complete validation outcome follow-up |
| Test decisions | 1 April, 1 May, 1 June 2018 | Evaluate the fixed rule on subsequent months |

For a target month starting `t`, approved orders belong to `[t, next_month_start)`. Delivery outcomes must occur before `next_month_start + 60 days`. All validation follow-up finishes by 2 March 2018, before the first April test decision. An assertion rejects overlapping validation follow-up and test start. Policy selection runs before test target outcomes are calculated.

The initial development split lacked sufficient validation label-maturity time. It was corrected for chronology rather than performance. April–June had already been explored; these results are development backtests, not a preregistered untouched confirmation set. The final configuration and source/code hashes support reproduction. Independent replication requires separate data.

## As-of seller snapshot

1. Use single-seller orders with `purchase <= approval < t`. Do not filter historical features by final delivered/canceled status or retrospective eligibility, and do not use reviews.
2. Count approvals in the preceding 28 days. Forecast next-month volume as this daily rate times the number of days in the target month. It is a simple forecast, not observed future volume.
3. Historical performance uses promised dates in the 84-day interval ending 14 days before `t`, with promise at or after purchase date.
4. Resolve an outcome only if delivery is recorded before `t` and at or after approval. Other due orders remain unresolved; do not label them on time.
5. Eligibility requires recent activity, at least twenty resolved historical orders and at least 90% of the promised-date cohort resolved. All policies share this pool.
6. Preparation/transit diagnostics require appropriately ordered event endpoints before `t`. They inform investigation hints rather than ranking.

Recorded event times proxy historical availability. Item assignments, categories, locations and promises are assumed available at order placement. The source cannot prove metadata stability, ingestion latency or promise revisions. Missing cancellation times prevent perfect historical reconstruction. The resolved-share threshold and completed histories create selection boundaries; they do not solve missing-not-at-random data.

## Policies

Let `v` be forecast volume, `n` resolved history, `L` late history, `p0` the global historical late rate and `E` peer-expected late count. Seller shrinkage strength is fifty pseudo-orders.

| Policy | Score | Interpretation |
| --- | --- | --- |
| Recent volume | `v` | Exposure baseline; ignores rate differences |
| Raw late rate | `L / n` | High rate can correspond to low future volume |
| Expected late volume | `v * (L + 50*p0)/(n + 50)` | Exposure plus small-sample adjustment |
| Peer-adjusted excess | `v * max((L - E)/(n + 50), 0)` | Excess relative to mix; may capture fewer total events |

Peer cells combine category with same-state, cross-state or unknown geography. Exclude the focal seller from its cell and global fallback. Shrink peer rates with one hundred pseudo-orders toward `(other_late + 1)/(other_n + 2)`, then sum expected counts across that seller's observed orders. This is descriptive mix adjustment, not causal adjustment. Carrier, distance, product complexity and unrecorded operational factors are omitted.

Sort descending by score, then recent approval count, then ascending seller ID. The validation winner maximises pooled capture at capacity ten. Ties prefer volume, raw rate, expected late volume, then excess. Refresh historical features before each test decision; keep the chosen policy fixed.

## Target labels and denominators

Targets require valid approval chronology and one seller. Observed targets additionally need a valid retrospective delivered lateness label, delivery at or after approval and delivery before follow-up ends. Canceled/unresolved outcomes remain outside delivered performance and visible through approved-versus-observed coverage.

- Primary capture: selected sellers' observed late targets / observed late targets within eligible sellers.
- Broader capture: same numerator / all observed late targets before seller-history eligibility.
- Coverage: eligible sellers' observed delivered targets / all observed delivered targets.

Pool counts before dividing; do not average monthly percentages. Report review slots, selected future orders and monthly variation. Even the broader denominator is conditional on observed delivered single-seller targets, not every transaction.

## Robustness

Capacities five and twenty are secondary scenarios. At twenty, expected-late targeting outperforms volume on this test period; that does not change the primary ten-review rule.

One-factor variants: lookback 56/112 days, maturity gap 7/28 days, minimum history 10/30, seller prior 20/100, resolved share 85%/95%. Recompute all policies on the same pool within each variant. Eligibility changes mean denominators differ across variants. Do not tune the primary rule on these test results.

A seeded 2,000-draw weekly-block bootstrap compares the validation-leading non-volume challenger against volume. It holds shortlists fixed and uses sixteen month-week blocks. This interval is descriptive: policy-selection uncertainty, all cross-week seller dependence and process shifts are not covered. Three test months and seasonal validation/test differences limit generalisation.

Tests cover future-order exclusion, future-outcome perturbation, exclusion of final status/reviews, unresolved labels, deterministic selection, pooled denominators, validation maturity and validation-only selection. Source hashes and independent reconciliations run again in the pipeline.

## Action and value

The June shortlist is historical. Long preparation suggests investigating approval-to-handover coordination; other hints suggest checking mix and transit. Hints do not establish seller fault. A separate monitoring queue retains active sellers excluded for sparse or unresolved history.

Potential net benefit = captured late events × prevention effectiveness × benefit per avoided event − review slots × cost per review. Effectiveness, benefit and cost are illustrative assumptions. At 25 CU cost and benefit, volume requires 27.3% effectiveness to break even; assuming 25% yields -62.50 CU. CU means illustrative currency units. The model assumes reviews can affect the subsequent month and repeated reviews incur separate costs. It omits fixed setup, spillovers, capacity interactions and intervention learning delay.

A real pilot should randomise sellers, stratify by volume and historical performance, specify treatment/follow-up in advance, and determine sample size from a useful effect and baseline variability. Track lateness alongside cancellations, unresolved outcomes, effort, promised-window length and lead times. Record actual costs and prevent mechanical gains from extending promises. Only intervention evidence can establish realised value.
