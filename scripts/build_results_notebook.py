"""Create a concise English portfolio notebook from reproducible output files."""

import argparse
from pathlib import Path
import sys

import nbformat as nbf

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute',action='store_true')
    args=parser.parse_args()
    notebook=nbf.v4.new_notebook()
    notebook.metadata.kernelspec=dict(display_name='Python 3',language='python',name='python3')
    markdown=nbf.v4.new_markdown_cell;code=nbf.v4.new_code_cell
    notebook.cells=[
        markdown('''# Olist Marketplace Reliability

**Decision:** Which sellers should an operations team investigate under the configured monthly review capacity?

This notebook presents generated evidence. SQL transformations, as-of feature construction and tests live in `sql/`, `src/` and `tests/`. Run `python scripts/run_project.py --execute-notebook` to rebuild the study. Source: [Olist, via Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), historical 2016–2018 data, CC BY-NC-SA 4.0.'''),
        code('''from pathlib import Path
import json
import pandas as pd
from IPython.display import Image, display

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "config/analysis.json").exists())
OUT = ROOT / "outputs"
decision = json.loads((OUT / "evaluation/locked_policy.json").read_text())
capacity = decision["configuration"]["primary_capacity"]
decision'''),
        markdown('''## Order grain and reconciliation

One row is one order. Items, payments and reviews are aggregated independently before joining. Missing dates produce KPI-specific eligibility flags rather than fabricated dates or a global complete-case filter. Payment values represent recorded payment amounts, not platform revenue or profit.'''),
        code('''display(pd.read_csv(OUT / "enrichment/reconciliation.csv"))
display(pd.read_csv(OUT / "mart/order_mart_checks.csv"))'''),
        markdown('''## Time-ordered decision evaluation

Validation months: October–December 2017. Each target month allows outcome follow-up until 60 days after its end, so all validation outcomes mature before the April 2018 test decision. January–March 2018 is a separation period. Test decisions: April–June 2018. Historical features refresh before each monthly decision; the chosen policy stays fixed.

The protocol was corrected during development to add the label-maturity gap. These are development backtests, not a preregistered independent replication. No threshold was selected for a favourable test lift.'''),
        code('''results = pd.read_csv(OUT / "evaluation/pooled_policy_results.csv")
display(results.loc[(results.capacity == capacity), ["split", "policy", "captured_late_orders", "eligible_late_orders", "capture", "capture_difference_pp"]])
display(Image(filename=str(OUT / "figures/policy_comparison.png")))'''),
        markdown('''## Coverage and uncertainty

Capture is the share of future observed late orders linked to selected sellers. It is conditional on the common eligible seller pool. It does not measure prevented delays. Show the all-observed target denominator alongside that headline. Cancellations, unresolved outcomes, multiple sellers and sparse histories remain separate limitations.'''),
        code('''display(pd.read_csv(OUT / "evaluation/evaluation_scope.csv"))
display(Image(filename=str(OUT / "figures/coverage_boundary.png")))
display(Image(filename=str(OUT / "figures/sensitivity.png")))'''),
        markdown('''## Operational output and business value

The historical June shortlist gives investigation priorities, not seller fault. Review event quality, handover coordination, product mix and geography. Costs and prevention effectiveness require a controlled seller-level pilot. The what-if model uses illustrative currency units and reports break-even assumptions.'''),
        code('''shortlist = pd.read_csv(OUT / "actions/historical_june_2018_shortlist.csv")
display(shortlist[["rank", "seller_id", "recent_approved_orders", "resolved_orders", "observed_share", "investigation_hint"]])
scenarios = pd.read_csv(OUT / "actions/benefit_scenarios.csv")
display(scenarios.loc[(scenarios.policy == decision["selected_policy"]) & (scenarios.effectiveness_assumption == .25) & (scenarios.benefit_per_avoided_late_event_CU == 25) & (scenarios.cost_per_review_CU == 25)])'''),
        markdown('''## Recommendation

Use the validation-selected rule at the declared review capacity; compare it with the volume baseline and report the uncertainty. The current backtest does not justify a causal impact claim. See `docs/decision_memo.md` and `docs/methodology.md` for the recommendation and limits.'''),
    ]
    if args.execute:
        from nbclient import NotebookClient
        from jupyter_client import KernelManager
        manager=KernelManager(kernel_name='python3')
        # Execute with the same Python that built the analysis, independently of user kernelspecs.
        manager.kernel_spec.argv=[sys.executable,'-m','ipykernel_launcher','-f','{connection_file}']
        try:
            NotebookClient(notebook,timeout=180,km=manager,resources={'metadata':{'path':str(ROOT)}}).execute()
        finally:
            if manager.has_kernel:
                manager.shutdown_kernel(now=True)
            manager.cleanup_resources()
    path=ROOT/'notebooks/01_results.ipynb';path.parent.mkdir(exist_ok=True)
    nbf.write(notebook,path)
    print(f'Results notebook saved; executed={args.execute}.')


if __name__=='__main__':
    main()
