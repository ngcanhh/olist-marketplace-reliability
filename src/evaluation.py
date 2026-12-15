"""Evaluate capacity-constrained policies using frozen temporal splits."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.snapshots import POLICIES, build_snapshot, freeze_categories, load_orders, rank_sellers

ROOT=Path(__file__).resolve().parents[1]


def target_cohort(data, cutoff, config):
    cutoff=pd.Timestamp(cutoff)
    end=cutoff+pd.offsets.MonthBegin(1)
    approved=data.loc[data.has_single_seller & data.purchase_at.notna() & data.approved_at.notna()
                      & data.approved_at.ge(data.purchase_at) & data.approved_at.ge(cutoff) & data.approved_at.lt(end)].copy()
    observed=approved.loc[approved.eligible_lateness & approved.delivered_at.ge(approved.approved_at)
                          & approved.delivered_at.lt(end+pd.Timedelta(days=config['followup_days']))].copy()
    return approved, observed


def evaluate_month(data, snapshot, cutoff, config, split):
    approved, observed=target_cohort(data,cutoff,config)
    sellers=set(snapshot.loc[snapshot.eligible,'seller_id'])
    eligible=observed.loc[observed.single_seller_id.isin(sellers)].copy()
    eligible_late=int(eligible.is_late.sum())
    scope=dict(cutoff=cutoff,split=split,active_sellers=len(snapshot),eligible_sellers=len(sellers),
               target_approved_single_seller_orders=len(approved),observed_delivered_target_orders=len(observed),
               eligible_seller_target_orders=len(eligible),eligible_seller_late_orders=eligible_late,
               all_observed_target_late_orders=int(observed.is_late.sum()),
               eligible_order_share_of_observed=len(eligible)/len(observed) if len(observed) else np.nan,
               observed_share_of_approved=len(observed)/len(approved) if len(approved) else np.nan)
    metrics=[]
    selections=[]
    for capacity in config['capacities']:
        for policy in POLICIES:
            ranked=rank_sellers(snapshot,policy,capacity)
            selected=set(ranked.seller_id)
            subset=eligible.loc[eligible.single_seller_id.isin(selected)]
            late=int(subset.is_late.sum())
            metrics.append(dict(cutoff=cutoff,split=split,capacity=capacity,policy=policy,
                reviewed_sellers=len(selected),selected_future_orders=len(subset),captured_late_orders=late,
                eligible_late_orders=eligible_late,capture=late/eligible_late if eligible_late else np.nan,
                all_observed_late_orders=int(observed.is_late.sum()),
                capture_of_all_observed_late_orders=late/int(observed.is_late.sum()) if int(observed.is_late.sum()) else np.nan,
                selected_late_rate=late/len(subset) if len(subset) else np.nan,
                captured_merchandise_value=float(subset.loc[subset.is_late,'merchandise_value'].sum())))
            selection=ranked.copy()
            selection['policy']=policy
            selection['capacity']=capacity
            selection['split']=split
            selection['rank']=np.arange(1,len(selection)+1)
            selections.append(selection)
    return metrics,scope,selections


def pooled_summary(metrics):
    result=metrics.groupby(['split','capacity','policy'],as_index=False).agg(
        captured_late_orders=('captured_late_orders','sum'),eligible_late_orders=('eligible_late_orders','sum'),
        reviewed_sellers=('reviewed_sellers','sum'),selected_future_orders=('selected_future_orders','sum'),
        all_observed_late_orders=('all_observed_late_orders','sum'),
        min_monthly_capture=('capture','min'),max_monthly_capture=('capture','max'))
    result['capture']=result.captured_late_orders/result.eligible_late_orders.replace(0,np.nan)
    result['capture_of_all_observed_late_orders']=result.captured_late_orders/result.all_observed_late_orders.replace(0,np.nan)
    baseline=result.loc[result.policy.eq('volume'),['split','capacity','capture','captured_late_orders']].rename(
        columns={'capture':'volume_capture','captured_late_orders':'volume_late_orders'})
    result=result.merge(baseline,on=['split','capacity'],validate='many_to_one')
    result['capture_difference_pp']=100*(result.capture-result.volume_capture)
    result['relative_lift_vs_volume']=result.captured_late_orders/result.volume_late_orders.replace(0,np.nan)-1
    return result


def validate_protocol(config):
    """All validation labels must mature before the first test decision."""
    capacities=config['capacities']
    if (not capacities or any(type(value) is not int or value<=0 for value in capacities)
            or len(set(capacities))!=len(capacities)
            or config['primary_capacity'] not in capacities):
        raise ValueError('Capacities must be unique positive integers and include primary_capacity')
    for split in ['validation','test']:
        months=[pd.Timestamp(value) for value in config[f'{split}_months']]
        if (not months or any(pd.isna(value) or value!=value.normalize() or value.day!=1 for value in months)
                or months!=sorted(set(months))):
            raise ValueError(f'{split} months must be unique, ordered month-start dates')
    validation_end=max(pd.Timestamp(value)+pd.offsets.MonthBegin(1)
                       +pd.Timedelta(days=config['followup_days']) for value in config['validation_months'])
    if validation_end>min(pd.Timestamp(value) for value in config['test_months']):
        raise ValueError('Validation outcome follow-up overlaps the first test decision')
    if pd.Timestamp(config['category_freeze_date'])>min(pd.Timestamp(value) for value in config['validation_months']):
        raise ValueError('Category groups must be fixed before validation')


def select_policy(summary, capacity):
    """Choose on validation only, resolving ties in declared simplicity order."""
    order={policy:index for index,policy in enumerate(POLICIES)}
    validation=summary.loc[summary.split.eq('validation') & summary.capacity.eq(capacity)].copy()
    validation['complexity']=validation.policy.map(order)
    validation=validation.sort_values(['capture','complexity'],ascending=[False,True])
    return validation.iloc[0].policy,validation.loc[validation.policy.ne('volume')].iloc[0].policy


def weekly_interval(data, snapshots, config, chosen):
    blocks=[]
    for cutoff in config['test_months']:
        _,observed=target_cohort(data,cutoff,config)
        snapshot=snapshots[cutoff]
        eligible=set(snapshot.loc[snapshot.eligible,'seller_id'])
        sample=observed.loc[observed.single_seller_id.isin(eligible) & observed.is_late].copy()
        chosen_ids=set(rank_sellers(snapshot,chosen,config['primary_capacity']).seller_id)
        volume_ids=set(rank_sellers(snapshot,'volume',config['primary_capacity']).seller_id)
        sample['chosen']=sample.single_seller_id.isin(chosen_ids).astype(int)
        sample['volume']=sample.single_seller_id.isin(volume_ids).astype(int)
        sample['week']=sample.approved_at.dt.to_period('W').astype(str)
        for _,group in sample.groupby('week'):
            blocks.append([len(group),int(group.chosen.sum()),int(group.volume.sum())])
    values=np.array(blocks)
    rng=np.random.default_rng(config['random_seed'])
    draws=values[rng.integers(0,len(values),size=(2000,len(values)))].sum(axis=1)
    differences=(draws[:,1]-draws[:,2])/draws[:,0]
    return dict(method='conditional weekly-block bootstrap; fixed fitted shortlists',blocks=len(values),
                lower_difference_pp=float(100*np.quantile(differences,0.025)),
                upper_difference_pp=float(100*np.quantile(differences,0.975)),
                limitation='Does not include policy-selection uncertainty or all cross-week seller dependence; three test months only.')


def run():
    config=json.loads((ROOT/'config/analysis.json').read_text())
    validate_protocol(config)
    data=load_orders()
    categories=freeze_categories(data,config)
    snapshots={}
    metrics,scopes,selections=[],[],[]
    for split in ['validation','test']:
        if split=='test':
            # Lock the rule before computing any held-out target outcomes.
            chosen,challenger=select_policy(pooled_summary(pd.DataFrame(metrics)),config['primary_capacity'])
        for cutoff in config[f'{split}_months']:
            snapshot=build_snapshot(data,cutoff,config,categories)
            snapshots[cutoff]=snapshot
            month,scope,selection=evaluate_month(data,snapshot,cutoff,config,split)
            metrics.extend(month);scopes.append(scope);selections.extend(selection)
    metrics=pd.DataFrame(metrics)
    summary=pooled_summary(metrics)
    output=ROOT/'outputs/evaluation'
    output.mkdir(parents=True,exist_ok=True)
    metrics.to_csv(output/'monthly_policy_results.csv',index=False)
    summary.to_csv(output/'pooled_policy_results.csv',index=False)
    pd.DataFrame(scopes).to_csv(output/'evaluation_scope.csv',index=False)
    pd.concat(snapshots.values(),ignore_index=True).to_csv(output/'seller_snapshots.csv',index=False)
    pd.concat(selections,ignore_index=True).to_csv(output/'policy_selections.csv',index=False)
    decision=dict(selected_policy=chosen,challenger_policy=challenger,
                  selection_basis='Highest pooled validation capture at primary capacity; simpler-policy tie break; validation follow-up matures before test',
                  categories=categories,configuration=config,interval=weekly_interval(data,snapshots,config,challenger))
    (output/'locked_policy.json').write_text(json.dumps(decision,indent=2)+'\n')

    # One-factor-at-a-time sensitivity; the primary policy stays fixed.
    variants=[('baseline',dict(config))]
    for key,values in {'lookback_days':[56,112],'maturity_gap_days':[7,28],
                       'minimum_resolved_orders':[10,30],'seller_prior_strength':[20,100],
                       'minimum_observed_share':[0.85,0.95]}.items():
        for value in values:
            variant=dict(config);variant[key]=value
            variants.append((f'{key}={value}',variant))
    sensitivity=[]
    for label,variant in variants:
        month_rows=[]
        for cutoff in config['test_months']:
            snapshot=build_snapshot(data,cutoff,variant,categories)
            month,_,_=evaluate_month(data,snapshot,cutoff,variant,'test')
            month_rows.extend(month)
        pooled=pooled_summary(pd.DataFrame(month_rows))
        for _,value in pooled.loc[pooled.capacity.eq(config['primary_capacity'])].iterrows():
            row=value.to_dict()
            row['variant']=label
            row['is_locked_policy']=row['policy']==chosen
            sensitivity.append(row)
    pd.DataFrame(sensitivity).to_csv(output/'sensitivity.csv',index=False)

    actions=rank_sellers(snapshots[config['test_months'][-1]],chosen,config['primary_capacity']).copy()
    actions['rank']=np.arange(1,len(actions)+1)
    actions['investigation_hint']=np.where(actions.median_preparation_hours.gt(48),
        'Inspect approval-to-handover coordination; verify timestamps and product mix',
        'Review destination/category mix and carrier handover-to-delivery performance')
    action_dir=ROOT/'outputs/actions';action_dir.mkdir(parents=True,exist_ok=True)
    actions.to_csv(action_dir/'historical_june_2018_shortlist.csv',index=False)
    coverage_queue=snapshots[config['test_months'][-1]].loc[lambda frame:~frame.eligible].copy()
    coverage_queue['monitoring_reason']=np.where(
        coverage_queue.resolved_orders<config['minimum_resolved_orders'],
        'Insufficient resolved history; monitor onboarding and data completeness',
        'Low observed outcome share; investigate unresolved events before performance ranking')
    coverage_queue.to_csv(action_dir/'historical_june_2018_coverage_queue.csv',index=False)
    row=summary.loc[summary.split.eq('test') & summary.capacity.eq(config['primary_capacity']) & summary.policy.eq(chosen)].iloc[0]
    print(f'Validation-selected policy: {chosen}. Test capture: {row.capture:.3%}; volume: {row.volume_capture:.3%}.')
    return decision


if __name__=='__main__':
    run()
