"""Check report behaviour when capacity changes and a non-volume policy wins."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd

from src import reporting
from src.evaluation import select_policy


ROOT=Path(__file__).resolve().parents[1]


class ReportingTests(unittest.TestCase):
    def test_five_review_report_uses_selected_policy_metrics_and_scenario_costs(self):
        # Published derived evidence is sufficient; no raw data or database needed.
        decision=json.loads((ROOT/'outputs/evaluation/locked_policy.json').read_text())
        decision['configuration']['primary_capacity']=5
        pooled=pd.read_csv(ROOT/'outputs/evaluation/pooled_policy_results.csv')
        chosen,challenger=select_policy(pooled,5)
        self.assertEqual(chosen,'expected_late')
        decision.update(selected_policy=chosen,challenger_policy=challenger)
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)
            (target/'outputs/evaluation').mkdir(parents=True)
            (target/'outputs/actions').mkdir()
            (target/'docs').mkdir()
            (target/'outputs/evaluation/locked_policy.json').write_text(json.dumps(decision))
            with patch.object(reporting,'ROOT',target),patch.object(reporting,'read',
                    side_effect=lambda path:pd.read_csv(ROOT/'outputs'/path)):
                reporting.run()
            report=(target/'outputs/decision_report.html').read_text()
            readable=(target/'outputs/decision_report.md').read_text()
            memo=(target/'docs/decision_memo.md').read_text()
            scenarios=pd.read_csv(target/'outputs/actions/benefit_scenarios.csv')
            self.assertTrue('5 reviews/month' in report,'Report must show the configured capacity')
            self.assertFalse('10 reviews/month' in report,'Report must not retain the old capacity')
            self.assertFalse('Keep the simple baseline' in report,'Headline must reflect the selected policy')
            self.assertIn('Use **Expected late volume** at 5 seller reviews',memo)
            self.assertIn('const observed={late:72,reviews:15}',report[-4000:])
            self.assertTrue(scenarios.review_slots.eq(15).all())
            row=scenarios.loc[scenarios.policy.eq(chosen) & scenarios.effectiveness_assumption.eq(.25)
                & scenarios.benefit_per_avoided_late_event_CU.eq(25) & scenarios.cost_per_review_CU.eq(25)].iloc[0]
            self.assertEqual(row.potential_net_benefit_CU,75)
            self.assertIn('5 reviews/month',readable)
            self.assertIn('| Potential net benefit | 75.00 CU |',readable)
            self.assertIn('![Policy comparison](figures/policy_comparison.png)',readable)
            self.assertIn('scenario/intervention_scenarios.xlsx',readable)
            self.assertNotIn('<script',readable)
            self.assertNotIn('data:image',readable)


if __name__=='__main__':
    unittest.main()
