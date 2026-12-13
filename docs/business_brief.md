# Business Brief: Marketplace Delivery Reliability

## Decision and user

A seller operations manager must choose which sellers to investigate next month under a fixed review capacity. The initial case-study assumption is ten seller reviews per month; five and twenty are sensitivity scenarios.

The project will compare volume-based targeting, historical late-rate targeting, expected late-order targeting and targeting based on performance relative to comparable orders. The preferred policy will be selected from measured results, including the possibility that a simple baseline is sufficient.

## Analytical scope

- The decision unit is a seller at a monthly decision date.
- The analytical foundation is one row per order.
- Seller-level delivery diagnosis initially focuses on single-seller orders. Multi-seller orders remain visible in scope and coverage reporting.
- Historical features must use only information available before the decision date.
- Lateness is measured against the promised calendar date. Missing actual delivery dates are not automatically classified as on-time deliveries.
- Review availability must not determine inclusion in the core delivery analysis.

## Evidence required

1. Reconciled order-level tables with explicit key and join contracts.
2. Documented missingness, timestamp inconsistencies and analytical exclusions.
3. Time-based policy evaluation against the same eligible seller population and review capacity.
4. Monthly late-order capture, coverage and sensitivity results.
5. An actionable investigation list, break-even scenarios and a pilot measurement plan.

## Interpretation boundaries

Olist is a historical dataset. Results will describe the study period and cannot establish current seller performance. Seller associations do not establish responsibility for delays. Historical targeting performance does not demonstrate that an intervention reduces delays or generates realised savings. Intervention effectiveness and costs remain explicit scenario assumptions until tested in practice.

## Completion

The historical evaluation is complete. Volume won validation at ten reviews per month and captured 110 of 419 eligible-pool late orders in subsequent test months. See `decision_memo.md` for the recommendation and `methodology.md` for protocol and limits. An organisational pilot is required to estimate actual intervention value.
