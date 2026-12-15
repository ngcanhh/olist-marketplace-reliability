# Decision Memo: Historical Seller Prioritisation

## Recommendation

Retain **Recent volume** at 10 seller reviews per month for the studied objective. It was selected on Oct–Dec 2017 validation, with all validation follow-up complete before the first test decision. On Apr–Jun 2018 it captured **110 of 419** late orders in the common eligible seller pool (**26.25%**). Expected-late-volume targeting captured 109; peer-adjusted targeting captured 71. The results do not justify added targeting complexity for this objective and sample.

## Coverage and practical use

The evidence-based seller pool covers 10,305 of 19,307 observed delivered target orders (53.4%). The shortlist captures 13.4% of all 821 observed late target orders, not 26.3% of the whole marketplace. Use the shortlist to direct investigation, not establish blame. Maintain a separate onboarding/unresolved-data monitoring queue.

## Economics

At illustrative assumptions of 25 CU per review and 25 CU benefit per avoided late event, break-even effectiveness is 27.3%. At 25% effectiveness, potential net benefit is -62.50 CU over the 3 test months. These are assumptions, not observed costs, causal effects or realised savings. Full scenario rows are in `outputs/actions/benefit_scenarios.csv`.

## Controlled pilot

Randomise eligible sellers to intervention and control, stratifying by recent volume and historical performance. Define the intervention and a follow-up window before launch. Measure the late rate on subsequent orders alongside cancellations, unresolved outcomes, delivery lead times and promised-window length. Calculate required sample size from the baseline rate and the minimum useful effect; do not promise significance from an arbitrary pilot size. Record actual review costs and support effort.

## Limitations

- Historical 2016–2018 source; no evidence of current Olist seller performance.
- 3 test months; conditional outcomes and seller evidence thresholds limit coverage.
- The final snapshot lacks event-update and cancellation history. As-of event availability relies on recorded event timestamps and static metadata assumptions.
- Reviews and stage durations are diagnostic associations; no carrier allocation, intervention responsiveness or profit is identified.
- The weekly-block interval is descriptive and conditional on fixed shortlists. Sensitivity is not post-test tuning.
- During development, the protocol was corrected to separate validation label maturity from the first test decision. This is a development backtest, not a preregistered independent replication.
