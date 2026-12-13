"""Point-in-time and selection-contract tests with controlled event histories."""

import unittest

import pandas as pd
from pandas.testing import assert_frame_equal

from src.snapshots import build_snapshot, rank_sellers


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.config=dict(recent_volume_days=28,maturity_gap_days=14,lookback_days=84,
                         seller_prior_strength=50,peer_prior_strength=100,
                         minimum_resolved_orders=2,minimum_observed_share=0.5)
        records=[]
        def add(order,seller,approved,promised,delivered):
            records.append(dict(order_id=order,single_seller_id=seller,has_single_seller=True,
                purchase_at=pd.Timestamp(approved)-pd.Timedelta(hours=1),approved_at=pd.Timestamp(approved),
                promised_at=pd.Timestamp(promised),delivered_at=pd.Timestamp(delivered) if delivered else pd.NaT,
                handover_at=pd.Timestamp(approved)+pd.Timedelta(hours=1),seller_state='SP',customer_state='SP',
                dominant_category='toys',order_status='delivered',eligible_lateness=True,review_score=5))
        for seller in ['a','b']:
            add(seller+'1',seller,'2018-01-01','2018-01-20','2018-01-22')
            add(seller+'2',seller,'2018-01-02','2018-01-21','2018-01-21')
            add(seller+'recent',seller,'2018-02-20','2018-03-05','2018-03-03')
        add('unresolved','a','2018-01-03','2018-01-22','2018-04-01')
        add('future','a','2018-03-10','2018-03-20','2018-03-25')
        add('new','new_seller','2018-02-20','2018-03-05',None)
        self.data=pd.DataFrame(records)

    def snapshot(self,data):
        return build_snapshot(data,'2018-03-01',self.config,['toys']).sort_values('seller_id').reset_index(drop=True)

    def test_future_outcomes_do_not_change_features(self):
        expected=self.snapshot(self.data)
        changed=self.data.copy()
        future=changed.delivered_at.ge(pd.Timestamp('2018-03-01'))
        changed.loc[future,'delivered_at']+=pd.Timedelta(days=100)
        changed['order_status']='canceled'
        changed['eligible_lateness']=False
        changed['review_score']=1
        assert_frame_equal(expected,self.snapshot(changed))

    def test_future_orders_do_not_change_features(self):
        past=self.data.loc[self.data.approved_at.lt(pd.Timestamp('2018-03-01'))]
        assert_frame_equal(self.snapshot(self.data),self.snapshot(past))

    def test_unresolved_outcomes_are_not_on_time(self):
        snapshot=self.snapshot(self.data).set_index('seller_id')
        self.assertEqual(snapshot.loc['a','matured_cohort_orders'],3)
        self.assertEqual(snapshot.loc['a','resolved_orders'],2)
        self.assertEqual(snapshot.loc['a','late_orders'],1)
        self.assertEqual(snapshot.loc['a','unresolved_matured_orders'],1)
        self.assertFalse(snapshot.loc['new_seller','eligible'])

    def test_capacity_eligibility_and_deterministic_tie_break(self):
        snapshot=self.snapshot(self.data)
        first=rank_sellers(snapshot,'volume',1)
        second=rank_sellers(snapshot.sample(frac=1,random_state=4),'volume',1)
        self.assertEqual(first.seller_id.tolist(),['a'])
        self.assertEqual(first.seller_id.tolist(),second.seller_id.tolist())
        self.assertTrue(first.eligible.all())


if __name__=='__main__':
    unittest.main()
