# Olist Marketplace Reliability

**Business decision:** Which sellers should a marketplace operations manager investigate next month when the team can review ten sellers?

A reproducible SQL and pandas study that turns 99,441 historical orders into reconciled analytical tables, time-aware seller features, comparable prioritisation policies and an operational recommendation.

**Stack:** SQL · DuckDB · Python · pandas · Matplotlib · Excel scenario modelling.

## Start here

Reading times below are approximate; they are not pipeline runtimes.

- **Quick overview (~1 minute):** recommendation and chart below.
- **Full report:** [Read the decision report on GitHub](outputs/decision_report.md), including charts, coverage, the seller shortlist and break-even assumptions.
- **Decision summary (~3 minutes):** [Decision memo](docs/decision_memo.md).
- **Analytical walkthrough (~5 minutes):** [Executed results notebook](notebooks/01_results.ipynb).
- **Technical review:** [SQL mart](sql/02_order_mart.sql), [enrichment](sql/03_order_enrichment.sql), [snapshots](src/snapshots.py) and [tests](tests/).

## Recommendation and measured result

Retain the **recent-volume baseline** for the primary capacity of ten seller reviews per month. It won October–December 2017 validation. On April–June 2018 test months:

| Policy | Late orders linked to selected sellers | Capture within eligible seller pool |
| --- | ---: | ---: |
| Recent approved volume | 110 | 26.3% |
| Expected late volume | 109 | 26.0% |
| Peer-adjusted excess | 71 | 16.9% |
| Raw historical late rate | 32 | 7.6% |

The denominator is **419 observed late orders within the common eligible seller pool**. That pool covers 10,305 of 19,307 observed delivered target orders. Across all 821 observed late target orders, the selected policy captures **13.4%**. These are historical targeting metrics, not prevented delays or realised savings.

![Policy comparison](outputs/figures/policy_comparison.png)

At capacity twenty, expected-late targeting captures 192 late orders against volume's 173. This is a secondary capacity scenario, not a basis to replace the ten-review validation-selected rule. Capacity and operational objective matter.

## Explore the evidence

- [Decision report — read directly on GitHub](outputs/decision_report.md): charts, coverage, seller shortlist and a break-even example.
- [Standalone interactive HTML](outputs/decision_report.html): download the file and open it in a browser to edit scenario assumptions. The GitHub file view displays HTML source code.
- [Decision memo](docs/decision_memo.md): recommendation, economics and controlled pilot.
- [Executed results notebook](notebooks/01_results.ipynb): concise analytical walkthrough.
- [Methodology](docs/methodology.md): definitions, chronology, policy formulas and interpretation limits.
- [Business value and interview discussion](docs/business_value.md): what the results establish, why the simple baseline can win and honest CV wording.
- [Historical June shortlist](outputs/actions/historical_june_2018_shortlist.csv) and [coverage queue](outputs/actions/historical_june_2018_coverage_queue.csv).
- [Excel scenario workbook](outputs/scenario/intervention_scenarios.xlsx): editable assumptions with live formulas. The HTML scenario and CSV are the portable pipeline equivalents.

## Analytical depth

- Preserves order grain by aggregating items, payments and reviews separately before joins; independently reconciles counts and monetary totals.
- Audits missingness, keys, 775 orders without items and contradictory event chronology. Different KPIs have different eligibility rules.
- Reconstructs features from events dated before each decision. Final status, future delivery outcomes and reviews are excluded from scoring.
- Compares four policies on identical monthly seller eligibility, target cohorts and review capacity.
- Separates validation and test with time for validation labels to mature. Tests perturb future information to detect leakage.
- Reports conditional capture alongside coverage, capacity scenarios, one-factor robustness and a descriptive uncertainty interval.
- Produces investigation priorities and a break-even requirement, with an experimental plan to establish actual value.

## Reproduce

Python 3.15.2 was used locally. Exact installed package versions are recorded in `requirements-lock.txt`; `requirements.txt` lists direct dependencies.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock.txt
python scripts/download_data.py
python scripts/run_project.py --execute-notebook
```

The downloader obtains the original public Kaggle archive, extracts only expected filenames and records checksums. For an existing local archive, see `python scripts/download_data.py --help`. The pipeline verifies original hashes before rebuilding and stops on failed source, grain or reconciliation checks. The notebook option starts a local Python kernel; omit it for a terminal-only analysis run. The optional Excel workbook is a delivered snapshot with editable formulas; the Python pipeline regenerates the equivalent scenario CSV and interactive HTML.

```bash
python -m unittest discover -s tests -v
```

Outputs include fifteen delivery-mart validations, seven enrichment reconciliations, nineteen automated tests and `outputs/run_manifest.json` with configuration/code/test/dependency hashes and package versions. A rebuild invalidates the previous success status before starting; failed or interrupted steps cannot leave an old `PASS` as the current run.

## Pipeline and repository

```text
Original CSVs → checksum and quality audits → DuckDB raw tables
             → SQL order_delivery → SQL order_enriched
             → as-of seller snapshots → validation-selected policy
             → test evaluation → shortlist, scenarios and decision report

config/       Declared windows, thresholds and review capacities
sql/          Order structure, delivery mart and enrichment transformations
src/          Audits, snapshot features, evaluation and reporting
scripts/      Acquisition, database build and complete pipeline runner
tests/        Metric boundaries, future-information exclusion and timing
notebooks/    Executed public results walkthrough
docs/         Business brief, data contracts, methodology and decision memo
outputs/      Derived evidence, charts and deliverables
data/         Original/intermediate/database content excluded from Git
learning/     Personal explanations and interview practice excluded from Git
```

## Source and limits

Source: [Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), published by Olist, CC BY-NC-SA 4.0. Nine original CSVs are inventoried; eight relational sources feed the enriched mart. Geolocation coordinates are audited but unused in scoring. Retain attribution and the dataset's licence terms for derived data. Original CSVs are not distributed here.

This is a historical 2016–2018 Brazilian case study. The final source snapshot lacks metadata change logs and cancellation event times. Completed-outcome histories and evidence thresholds create selection bias. The primary test period has three months. The protocol was corrected during development to fix label timing; this is a development backtest, not a preregistered independent replication. No causal intervention effect, seller fault, platform profit or current Olist performance is identified.

Repository: [https://github.com/ngcanhh/olist-marketplace-reliability](https://github.com/ngcanhh/olist-marketplace-reliability). Personal notes, credentials, raw data, virtual environment and generated databases are excluded by `.gitignore`.
