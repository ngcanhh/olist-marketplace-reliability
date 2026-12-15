"""Protect decision timing and evaluation denominators."""

import json
from pathlib import Path
import unittest

import pandas as pd

from src.evaluation import pooled_summary, select_policy, validate_protocol


class EvaluationTests(unittest.TestCase):
    def test_primary_capacity_must_be_available_and_positive(self):
        original=json.loads((Path(__file__).resolve().parents[1]/'config/analysis.json').read_text())
        for capacities,primary in [([5,20],10),([0,10],10),([10,10],10)]:
            with self.subTest(capacities=capacities,primary=primary):
                with self.assertRaisesRegex(ValueError,'Capacities'):
                    validate_protocol(dict(original,capacities=capacities,primary_capacity=primary))
        validate_protocol(dict(original,primary_capacity=20))

    def test_decision_months_cannot_repeat_or_start_midmonth(self):
        original=json.loads((Path(__file__).resolve().parents[1]/'config/analysis.json').read_text())
        for months in [[],['2018-04-15'],['2018-04-01','2018-04-01'],['2018-05-01','2018-04-01']]:
            with self.subTest(months=months):
                with self.assertRaisesRegex(ValueError,'month-start'):
                    validate_protocol(dict(original,test_months=months))

    def test_followup_must_mature_before_test(self):
        config=json.loads((Path(__file__).resolve().parents[1]/'config/analysis.json').read_text())
        validate_protocol(config)
        config['validation_months']=['2018-03-01']
        with self.assertRaisesRegex(ValueError,'overlaps'):
            validate_protocol(config)

    def test_pooled_capture_uses_counts_not_mean_of_percentages(self):
        rows=[]
        for policy,counts in [('volume',[1,9]),('expected_late',[0,10])]:
            for captured,total in zip(counts,[1,99]):
                rows.append(dict(split='validation',capacity=10,policy=policy,
                    captured_late_orders=captured,eligible_late_orders=total,reviewed_sellers=10,
                    selected_future_orders=100,all_observed_late_orders=2*total,capture=captured/total))
        result=pooled_summary(pd.DataFrame(rows)).set_index('policy')
        self.assertAlmostEqual(result.loc['volume','capture'],.1)
        self.assertAlmostEqual(result.loc['volume','capture_of_all_observed_late_orders'],.05)
        self.assertEqual(result.loc['volume','reviewed_sellers'],20)

    def test_test_outcomes_cannot_select_policy_and_ties_favour_simplicity(self):
        rows=[]
        for split in ['validation','test']:
            for policy,capture in [('volume',.2),('late_rate',.1),('expected_late',.2),('excess_late',.15)]:
                rows.append(dict(split=split,capacity=10,policy=policy,capture=capture if split=='validation' else 1-capture))
        result=pd.DataFrame(rows)
        self.assertEqual(select_policy(result,10),('volume','expected_late'))
        result.loc[(result.split=='test') & (result.policy=='excess_late'),'capture']=1000
        self.assertEqual(select_policy(result,10),('volume','expected_late'))


if __name__=='__main__':
    unittest.main()
