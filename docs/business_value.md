# Business Value and Interview Discussion

## What decision does this study support?

A marketplace operations manager has capacity to investigate ten sellers each month. The decision is which seller accounts should receive that attention, using only information available at the decision date. The stated objective is total future observed late orders linked to selected sellers, not the highest late rate or the largest causal reduction from intervention.

## What was measured?

October–December 2017 validation selects the recent-volume policy. Its outcomes mature before the April–June 2018 test decisions. All four policies use identical capacity and seller eligibility.

| Policy at ten reviews/month | Selected sellers' observed target orders | Late target orders captured | Capture of 419 eligible-pool late orders | Selected orders' late rate |
| --- | ---: | ---: | ---: | ---: |
| Recent volume | 2,841 | 110 | 26.3% | 3.87% |
| Expected late volume | 2,898 | 109 | 26.0% | 3.76% |
| Peer-adjusted excess | 1,700 | 71 | 16.9% | 4.18% |
| Raw historical late rate | 650 | 32 | 7.6% | 4.92% |

The volume shortlist contains 27.6% of eligible observed orders and 26.3% of their late outcomes. This is exposure targeting, not demonstrated concentration of unusually high per-order risk. Raw-rate targeting selects orders with a higher realised late rate, but covers far fewer orders, so captures fewer total late events. Adjusting peer performance pursues another notion of excess performance and does not automatically optimise total-event capture.

The one-event difference between volume and expected-late targeting is small. The conditional weekly-block interval for their capture difference includes zero. This does not establish universal superiority or equivalence. At twenty reviews per month, expected-late targeting captures 192 events versus volume's 173; this secondary result shows the recommendation depends on capacity.

The primary denominator is conditional: 419 late outcomes among 10,305 observed delivered targets in eligible sellers. There are 821 observed late targets across the broader observed pool. The volume shortlist captures 13.4% of that broader late count. Canceled, unresolved and multi-seller orders require separate handling; these percentages do not describe every marketplace transaction.

## What business value is established?

1. **A measured policy choice:** there is no demonstrated reason to replace the existing volume baseline with the tested scoring alternatives at the primary capacity. Additional model implementation and maintenance effort would need justification. That effort was not costed, so no saved amount is claimed.
2. **A reproducible operational process:** explicit definitions and reconciled joins produce a repeatable shortlist and an evidence-poor seller queue. Nineteen tests and source checks protect the process against specific data, evaluation, reporting and rebuild-status failures. Adoption benefits still require an organisation to measure them.
3. **A financial decision threshold:** 110 captured events across thirty seller-month review slots provide an explicit scenario base. With assumed cost 25 CU per review and assumed benefit 25 CU per avoided late event, break-even prevention effectiveness is 27.3%. Assuming 25% gives -62.50 CU, so positive economics cannot be presumed. CU is an illustrative currency unit, not an observed ledger amount.
4. **A measurement plan:** seller-level randomisation, outcome coverage, costs and promise-length guardrails define how an organisation could establish whether investigation actually helps customers and is worth funding.

No actual seller intervention was run. No causal delay reduction, realised savings, retained revenue, seller fault or profit is measured. Captured late events are opportunities for investigation, not automatically preventable events.

## Why a simple winner can still support a strong analyst portfolio

The recommendation can be simple even when trustworthy evaluation requires substantial analytical work. The demonstrated skills are:

- Translating limited operational capacity into a measurable decision, objective and comparison.
- Modelling one-row-per-order data from eight relational sources without multiplying orders or money.
- Applying KPI-specific missingness and chronology rules instead of deleting every incomplete record.
- Reconstructing event-time snapshots, waiting for outcome labels to mature and separating validation from subsequent evaluation.
- Implementing and comparing shrinkage and peer adjustment while allowing the baseline to win.
- Communicating denominators, coverage, uncertainty, negative scenario economics and the difference between association and intervention impact.
- Delivering executable code, an executed notebook, a decision report, shortlist and transparent scenario workbook.

This is evidence for analytical reasoning and engineering discipline. It is not a claim of production experience, independent authorship of every assisted code line or proven commercial impact. The candidate should understand the code and explain these choices before using them in an interview.

## Suggested CV wording

**Olist Marketplace Reliability | Personal Data Analytics Project**

SQL, DuckDB, Python, pandas, Matplotlib, Excel

[GitHub repository](https://github.com/ngcanhh/olist-marketplace-reliability)

- Integrated eight relational sources into a 99,441-order SQL/DuckDB mart; reconciled order grain and monetary totals with KPI-specific data-quality checks.
- Compared four seller-prioritisation policies using time-based validation and testing; recommended the volume baseline, which captured 110 of 419 late orders in the eligible test cohort at ten reviews/month.
- Delivered a reproducible Python pipeline, nineteen automated tests, a decision report, seller investigation shortlist and an Excel break-even scenario model.

For a two-bullet CV, keep the first two and add "delivered an investigation shortlist and break-even model" to the second if space permits. This is a completed historical portfolio study; do not describe it as an Olist employment engagement or a deployed intervention. Power BI, Tableau and DAX are not used in this repository and should not be listed as project tools.

## Portfolio scope for Data Analyst / BI applications

The finished case study demonstrates SQL joins and aggregation, analytical data modelling, data-quality controls, descriptive visualisation, time-based comparison and business communication. The report includes an investigation shortlist and an editable scenario; the repository includes an executed walkthrough and reproducible outputs.

Further modelling or infrastructure is not required to close this historical study. A separate Power BI implementation could demonstrate DAX, relationships, slicers and report navigation for roles specifically requiring those tools. It is a future tool-specific extension, not an existing deliverable. Independent data and an organisational pilot would address evidence limitations; adding a more complex score to the same backtest would not establish causal business value.

## Short interview explanation

“I investigated how an operations team should allocate ten seller reviews per month. I first reconciled the order-level data, then constructed historical seller features without future outcomes. I compared volume, late-rate, expected-late-volume and peer-adjusted policies using time-ordered validation and test windows. Volume captured 110 eligible late orders, versus 109 for expected-late targeting, so I found no evidence to justify extra complexity at that capacity. I also showed the coverage limitation and calculated the effectiveness needed for an intervention to break even. The next business step would be a controlled pilot, because targeting performance alone does not establish prevented delays or savings.”

## What should be challenged in an interview?

Why choose total events rather than late rate? Why ten reviews? What information existed at each cutoff? How do unresolved outcomes affect eligibility? Why leave validation follow-up time? Why shrink small samples? Why does the peer-adjusted objective differ? Why are 26.3% and 13.4% both correct? What would establish incremental value over volume? How would a pilot avoid improving on-time rates merely by extending promised delivery dates?

The protocol was corrected during development after initial test exploration. Describe it as a reproducible development backtest, not a preregistered independent confirmation. Independent replication would require separate data.
