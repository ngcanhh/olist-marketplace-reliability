"""Construct seller features from events observable before each decision date.

Final order status, final eligibility flags and reviews are deliberately unused.
Static item/seller metadata is assumed available at order placement; the source
does not supply its complete change history.
"""

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]


def load_orders():
    with duckdb.connect(str(ROOT/'data/processed/olist.duckdb'),read_only=True) as con:
        return con.execute('SELECT * FROM mart.order_enriched').df()


def freeze_categories(data, config):
    historical=data.loc[data.purchase_at < pd.Timestamp(config['category_freeze_date']), 'dominant_category'].fillna('unknown')
    counts=historical.value_counts().rename_axis('category').reset_index(name='orders')
    return counts.sort_values(['orders','category'],ascending=[False,True]).head(config['top_categories']).category.tolist()


def build_snapshot(data, cutoff, config, categories):
    cutoff=pd.Timestamp(cutoff)
    end=cutoff+pd.offsets.MonthBegin(1)
    # Do not filter the historical universe using eventual delivered/canceled status.
    base=data.loc[data.has_single_seller & data.approved_at.notna() & data.purchase_at.notna()
                  & (data.approved_at>=data.purchase_at) & (data.approved_at<cutoff)].copy()
    base['category_group']=base.dominant_category.fillna('unknown').where(base.dominant_category.isin(categories),'other')
    location=np.where(base.seller_state.isna() | base.customer_state.isna(),'unknown',
                      np.where(base.seller_state.eq(base.customer_state),'same_state','cross_state'))
    base['peer_group']=pd.Series(location,index=base.index)+'|'+base.category_group
    recent=base.loc[base.approved_at>=cutoff-pd.Timedelta(days=config['recent_volume_days'])]
    recent_counts=recent.groupby('single_seller_id').size().rename('recent_approved_orders')
    matured_end=cutoff-pd.Timedelta(days=config['maturity_gap_days'])
    matured_start=matured_end-pd.Timedelta(days=config['lookback_days'])
    promised=base.promised_at.dt.normalize()
    cohort=base.loc[promised.ge(matured_start) & promised.lt(matured_end)
                    & promised.ge(base.purchase_at.dt.normalize())].copy()
    observed=cohort.loc[cohort.delivered_at.notna() & cohort.delivered_at.lt(cutoff)
                        & cohort.delivered_at.ge(cohort.approved_at)].copy()
    observed['late']=observed.delivered_at.dt.normalize().gt(observed.promised_at.dt.normalize()).astype(int)
    observed['preparation_hours_observed']=((observed.handover_at-observed.approved_at).dt.total_seconds()/3600).where(
        observed.handover_at.ge(observed.approved_at) & observed.handover_at.lt(cutoff))
    observed['transit_hours_observed']=((observed.delivered_at-observed.handover_at).dt.total_seconds()/3600).where(
        observed.handover_at.ge(observed.purchase_at) & observed.delivered_at.ge(observed.handover_at)
        & observed.handover_at.lt(cutoff))
    stats=observed.groupby('single_seller_id').agg(
        resolved_orders=('order_id','size'), late_orders=('late','sum'),
        median_preparation_hours=('preparation_hours_observed','median'),
        median_transit_hours=('transit_hours_observed','median'))
    due=cohort.groupby('single_seller_id').size().rename('matured_cohort_orders')
    features=recent_counts.to_frame().join(due).join(stats)
    for column in ['matured_cohort_orders','resolved_orders','late_orders']:
        features[column]=features[column].fillna(0).astype(int)
    features['observed_share']=features.resolved_orders.div(features.matured_cohort_orders.replace(0,np.nan)).fillna(0)
    features['unresolved_matured_orders']=features.matured_cohort_orders-features.resolved_orders
    global_n=len(observed)
    global_late=int(observed.late.sum())
    p0=global_late/global_n if global_n else 0.5
    features['late_rate']=features.late_orders.div(features.resolved_orders.replace(0,np.nan))
    features['smoothed_late_rate']=(features.late_orders+config['seller_prior_strength']*p0)/(features.resolved_orders+config['seller_prior_strength'])

    # Peer benchmarks exclude the focal seller and are shrunk toward the rate
    # among other sellers. This reduces self-benchmarking by large merchants.
    groups=observed.groupby('peer_group').agg(group_n=('late','size'),group_late=('late','sum'))
    seller_groups=observed.groupby(['single_seller_id','peer_group']).agg(sg_n=('late','size'),sg_late=('late','sum')).reset_index()
    peer=seller_groups.merge(groups,on='peer_group',how='left',validate='many_to_one')
    peer=peer.merge(stats[['resolved_orders','late_orders']],on='single_seller_id',how='left',validate='many_to_one')
    peer_global=(global_late-peer.late_orders+1)/(global_n-peer.resolved_orders+2)
    peer['expected_late']=peer.sg_n*(peer.group_late-peer.sg_late+config['peer_prior_strength']*peer_global)/(peer.group_n-peer.sg_n+config['peer_prior_strength'])
    expected=peer.groupby('single_seller_id').expected_late.sum().rename('peer_expected_late_orders')
    features=features.join(expected)
    features['peer_expected_late_orders']=features.peer_expected_late_orders.fillna(0)
    features['smoothed_excess_rate']=(features.late_orders-features.peer_expected_late_orders)/(features.resolved_orders+config['seller_prior_strength'])
    features['forecast_approved_orders']=features.recent_approved_orders/config['recent_volume_days']*(end-cutoff).days
    features['score_volume']=features.forecast_approved_orders
    features['score_late_rate']=features.late_rate
    features['score_expected_late']=features.forecast_approved_orders*features.smoothed_late_rate
    features['score_excess_late']=features.forecast_approved_orders*features.smoothed_excess_rate.clip(lower=0)
    features['eligible']=(features.resolved_orders>=config['minimum_resolved_orders']) & (features.observed_share>=config['minimum_observed_share'])
    features['cutoff']=cutoff.strftime('%Y-%m-%d')
    features['historical_global_late_rate']=p0
    return features.reset_index().rename(columns={'single_seller_id':'seller_id'})


POLICIES={
    'volume':'score_volume',
    'late_rate':'score_late_rate',
    'expected_late':'score_expected_late',
    'excess_late':'score_excess_late',
}


def rank_sellers(snapshot, policy, capacity):
    eligible=snapshot.loc[snapshot.eligible].copy()
    return eligible.sort_values([POLICIES[policy],'recent_approved_orders','seller_id'],
                                ascending=[False,False,True]).head(capacity)
