"""Create charts, a standalone decision report and explicit what-if scenarios."""

import base64
import html
import itertools
import json
import os
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'work/matplotlib'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd

LABELS={'volume':'Recent volume','late_rate':'Raw late rate','expected_late':'Expected late volume','excess_late':'Peer-adjusted excess'}
COLORS={'volume':'#137c86','late_rate':'#bd7552','expected_late':'#465fb1','excess_late':'#8b679e'}


def read(path):
    return pd.read_csv(ROOT/'outputs'/path)


def month_label(values):
    dates=pd.to_datetime(values)
    start,end=dates.min(),dates.max()
    return f'{start:%b}–{end:%b %Y}' if start.year==end.year else f'{start:%b %Y}–{end:%b %Y}'


def markdown_table(frame):
    """Render portable GitHub tables without an optional tabulate dependency."""
    def cell(value):
        return str(value).replace('|','\\|').replace('\n',' ')
    rows=[list(frame.columns),['---']*len(frame.columns),*frame.itertuples(index=False,name=None)]
    return '\n'.join('| '+' | '.join(cell(value) for value in row)+' |' for row in rows)


def run():
    output=ROOT/'outputs'
    figures=output/'figures';figures.mkdir(parents=True,exist_ok=True)
    decision=json.loads((output/'evaluation/locked_policy.json').read_text())
    chosen=decision['selected_policy'];challenger=decision['challenger_policy']
    config=decision['configuration']
    capacity=config['primary_capacity']
    validation_label=month_label(config['validation_months'])
    test_label=month_label(config['test_months'])
    test_month_count=len(config['test_months'])
    latest_date=pd.Timestamp(config['test_months'][-1])
    latest_label=f'{latest_date:%B %Y}'
    metrics=read('evaluation/pooled_policy_results.csv')
    test=metrics.loc[metrics.split.eq('test') & metrics.capacity.eq(capacity)].set_index('policy')
    scope=read('evaluation/evaluation_scope.csv').query('split == "test"')
    primary=test.loc[chosen];volume=test.loc['volume'];challenge=test.loc[challenger]
    if chosen=='volume':
        headline='Keep the simple baseline.<br>Make its limits visible.'
        recommendation='Retain'
        interpretation='The results do not justify added targeting complexity for this objective and sample.'
    else:
        headline='Prioritise seller investigations.<br>Make the trade-offs visible.'
        recommendation='Use'
        interpretation='The validation-selected rule remains fixed; test performance does not establish an intervention effect.'
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,
                         'axes.titleweight':'bold','axes.labelcolor':'#344456','text.color':'#172c3d','figure.facecolor':'white'})

    def save(fig,name):
        fig.savefig(figures/f'{name}.png',dpi=160,bbox_inches='tight',facecolor='white')
        plt.close(fig)

    policies=['volume','expected_late','excess_late','late_rate']
    fig,ax=plt.subplots(figsize=(8,4.2))
    bars=ax.barh([LABELS[p] for p in policies],[test.loc[p,'capture'] for p in policies],color=[COLORS[p] for p in policies])
    for bar,policy in zip(bars,policies):
        ax.text(bar.get_width()+0.006,bar.get_y()+bar.get_height()/2,
                f"{test.loc[policy,'capture']:.1%}  ({int(test.loc[policy,'captured_late_orders'])} late orders)",va='center',fontsize=10)
    ax.invert_yaxis();ax.set_xlim(0,max(0.39,test.capture.max()*1.5));ax.xaxis.set_major_formatter(PercentFormatter(1))
    ax.set_title(f'Temporal test policy comparison | {test_label}',loc='left',pad=18)
    ax.set_xlabel('Share of late orders captured within the common eligible seller pool')
    fig.text(0.125,-0.035,f'{capacity} seller reviews per month; not a measured reduction in late deliveries.',fontsize=9,color='#536575')
    save(fig,'policy_comparison')

    monthly=read('evaluation/monthly_policy_results.csv').loc[lambda frame:frame.split.eq('test') & frame.capacity.eq(capacity)]
    fig,ax=plt.subplots(figsize=(8,3.9))
    for policy in policies:
        part=monthly.loc[monthly.policy.eq(policy)].sort_values('cutoff')
        ax.plot(pd.to_datetime(part.cutoff).dt.strftime('%b %Y'),part.capture,marker='o',label=LABELS[policy],color=COLORS[policy])
    ax.yaxis.set_major_formatter(PercentFormatter(1));ax.set_ylim(0,max(0.36,monthly.capture.max()*1.2))
    ax.set_title('Performance varies by month',loc='left',pad=14)
    ax.set_ylabel('Capture within eligible pool');ax.legend(loc='upper left',bbox_to_anchor=(1.01,1),frameon=False)
    save(fig,'monthly_capture')

    shares=[scope.eligible_sellers.sum()/scope.active_sellers.sum(),
            scope.eligible_seller_target_orders.sum()/scope.observed_delivered_target_orders.sum(),
            scope.eligible_seller_late_orders.sum()/scope.all_observed_target_late_orders.sum(),
            primary.capture_of_all_observed_late_orders]
    fig,ax=plt.subplots(figsize=(8,4))
    names=['Active seller-months eligible','Observed target orders in eligible sellers',
           'Observed target late orders in eligible sellers',f'Observed target late orders captured by {LABELS[chosen].lower()}']
    bars=ax.barh(names,shares,color=['#829ba8','#829ba8','#137c86','#465fb1'])
    for bar,value in zip(bars,shares):ax.text(value+0.01,bar.get_y()+bar.get_height()/2,f'{value:.1%}',va='center')
    ax.set_xlim(0,max(0.72,max(shares)*1.15));ax.invert_yaxis();ax.xaxis.set_major_formatter(PercentFormatter(1))
    ax.set_title(f'Coverage boundary | {test_month_count} test months',loc='left',pad=18)
    save(fig,'coverage_boundary')

    sensitivity=read('evaluation/sensitivity.csv')
    fig,ax=plt.subplots(figsize=(8,4))
    for index,policy in enumerate(['expected_late','excess_late','late_rate']):
        values=sensitivity.loc[sensitivity.policy.eq(policy),'capture_difference_pp'].to_numpy()
        offset=np.linspace(-0.12,0.12,len(values))
        ax.scatter(np.full(len(values),index)+offset,values,color=COLORS[policy],alpha=0.8,s=34)
    ax.axhline(0,color='#137c86',linestyle='--',label='Volume baseline')
    ax.set_xticks(range(3),[LABELS[p] for p in ['expected_late','excess_late','late_rate']])
    ax.set_ylabel('Capture difference vs volume (percentage points)')
    ax.set_title('One-factor sensitivity | locked test period',loc='left',pad=14)
    ax.legend(frameon=False)
    save(fig,'sensitivity')

    reviews=read('analysis/review_association.csv')
    fig,ax=plt.subplots(figsize=(6.8,3.6))
    rates=reviews.low_review_rate_among_rated.tolist()
    bars=ax.bar(['On time','Late'],rates,color=['#137c86','#bd7552'],width=0.5)
    for bar,rate in zip(bars,rates):ax.text(bar.get_x()+bar.get_width()/2,rate+0.015,f'{rate:.1%}',ha='center')
    ax.set_ylim(0,0.78);ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.set_title('Low reviews are associated with late delivery',loc='left',pad=14)
    ax.set_ylabel('Score 1–2 among rated orders')
    fig.text(0.125,-0.035,'Historical, single-seller delivered orders; association, not a causal estimate.',fontsize=9,color='#536575')
    save(fig,'review_association')

    scenario_rows=[]
    for policy,effectiveness,benefit,cost in itertools.product(policies,[0.1,0.25,0.5],[10,25,50],[10,25,50]):
        row=test.loc[policy]
        gross=row.captured_late_orders*effectiveness*benefit
        expense=row.reviewed_sellers*cost
        scenario_rows.append(dict(policy=policy,captured_late_orders=int(row.captured_late_orders),
            review_slots=int(row.reviewed_sellers),effectiveness_assumption=effectiveness,
            benefit_per_avoided_late_event_CU=benefit,cost_per_review_CU=cost,
            potential_gross_benefit_CU=gross,review_cost_CU=expense,potential_net_benefit_CU=gross-expense,
            break_even_effectiveness=expense/(row.captured_late_orders*benefit) if row.captured_late_orders else np.nan,
            basis='Illustrative CU assumptions; no intervention effect or realised savings measured'))
    scenarios=pd.DataFrame(scenario_rows)
    scenarios.to_csv(output/'actions/benefit_scenarios.csv',index=False)
    default=scenarios.loc[scenarios.policy.eq(chosen) & scenarios.effectiveness_assumption.eq(0.25)
                          & scenarios.benefit_per_avoided_late_event_CU.eq(25) & scenarios.cost_per_review_CU.eq(25)].iloc[0]
    interval=decision['interval']
    observed_late=int(scope.all_observed_target_late_orders.sum())
    eligible_late=int(scope.eligible_seller_late_orders.sum())
    observed_orders=int(scope.observed_delivered_target_orders.sum())
    eligible_orders=int(scope.eligible_seller_target_orders.sum())

    def table(frame):return frame.to_html(index=False,border=0,float_format=lambda value:f'{value:,.3f}',classes='data')
    def img(name):return '<img alt="'+name.replace('_',' ')+'" src="data:image/png;base64,'+base64.b64encode((figures/f'{name}.png').read_bytes()).decode()+'">'
    comparison=test.reset_index()[['policy','captured_late_orders','capture','capture_difference_pp','selected_future_orders']].copy()
    comparison['policy']=comparison.policy.map(LABELS)
    comparison['captured_late_orders']=comparison.captured_late_orders.astype(int)
    comparison['capture']=comparison['capture'].map(lambda value:f'{value:.1%}')
    comparison['capture_difference_pp']=comparison.capture_difference_pp.map(lambda value:f'{value:+.2f}')
    comparison=comparison.rename(columns={'policy':'Policy','captured_late_orders':'Late orders captured',
        'capture':'Eligible-pool capture','capture_difference_pp':'Difference vs volume (pp)',
        'selected_future_orders':'Selected target orders'})
    # Build the operational example from saved selections at the declared capacity,
    # rather than relying on a filename for one particular month.
    selections=read('evaluation/policy_selections.csv')
    shortlist=selections.loc[selections.split.eq('test') & selections.policy.eq(chosen)
        & selections.capacity.eq(capacity) & selections.cutoff.eq(str(latest_date.date()))].sort_values('rank')
    actions=shortlist[['rank','seller_id','recent_approved_orders','resolved_orders','late_rate',
                      'median_preparation_hours']].copy()
    actions['late_rate']=actions.late_rate.map(lambda value:f'{value:.1%}')
    actions['median_preparation_hours']=actions.median_preparation_hours.map(lambda value:f'{value:.1f}' if pd.notna(value) else 'Unknown')
    actions=actions.rename(columns={'rank':'Rank','seller_id':'Seller ID','recent_approved_orders':'Recent approvals',
        'resolved_orders':'Resolved history','late_rate':'Historical late rate','median_preparation_hours':'Median preparation (h)'})
    overview=f'''<div class="eyebrow">OLIST / HISTORICAL DECISION STUDY</div>
    <h1>{headline}</h1>
    <p class="lede">A reproducible SQL and pandas study of which sellers to investigate under a fixed review capacity.
    Four prioritisation policies were specified and evaluated through a time-ordered protocol.</p>
    <div class="cards"><div><b>99,441</b><span>source orders preserved</span></div>
    <div><b>{int(primary.captured_late_orders)} / {eligible_late}</b><span>eligible-pool late orders captured</span></div>
    <div><b>{primary.capture:.1%}</b><span>test capture at {capacity} reviews/month</span></div></div>
    <nav aria-label="Report sections"><a href="#decision">Decision</a> · <a href="#comparison">Policy comparison</a> · <a href="#coverage">Coverage</a> · <a href="#actions">Seller shortlist</a> · <a href="#economics">Break-even scenario</a></nav>
    <section id="decision"><h2>The decision</h2><p><strong>{html.escape(LABELS[chosen])}</strong> was selected using {validation_label} validation only.
    On {test_label}, it captured <strong>{int(primary.captured_late_orders)} late orders</strong> in {int(primary.reviewed_sellers)} seller-month review slots.
    Expected-late-volume targeting captured {int(test.loc['expected_late','captured_late_orders'])}; peer-adjusted targeting captured {int(test.loc['excess_late','captured_late_orders'])}.
    {interpretation}</p>
    <p class="note">This is a historical targeting evaluation, not a reduction in delays, an estimate of seller fault or a current Olist recommendation.</p></section>
    <section><h2>How the evidence was built</h2><div class="pipeline">Original CSVs → checksummed raw tables → one-row-per-order mart → as-of seller snapshots → temporal policy evaluation</div>
    <p>Items, payments and reviews are aggregated separately before joining. KPI-specific eligibility preserves usable records without inventing missing dates.
    Monthly snapshots use approved orders known before the cutoff and a 12-week promised-date history ending 14 days before it. Outcomes count only when delivery occurred before the cutoff.
    Final status and reviews are never seller-scoring features.</p></section>
    <section id="comparison"><h2>Temporal test policy comparison</h2>{img('policy_comparison')}{table(comparison)}
    <p>Capacity, seller eligibility and target cohorts are common across policies. Tie breaks use recent approved volume, then seller ID.
    {html.escape(LABELS[chosen])} won validation; test results did not change the selection.</p>{img('monthly_capture')}</section>
    <section id="coverage"><h2>The denominator matters</h2><p>Of {observed_orders:,} observed delivered target orders, {eligible_orders:,} ({eligible_orders/observed_orders:.1%})
    belonged to sellers meeting the historical evidence rules. The headline {primary.capture:.1%} capture is conditional on that pool.
    Across all {observed_late:,} observed late target orders, the selected shortlist captured <strong>{primary.capture_of_all_observed_late_orders:.1%}</strong>.</p>
    {img('coverage_boundary')}<p>Target orders require valid approval chronology and a final delivered outcome observed within 60 days after the target month ends.
    Canceled, unresolved, multi-seller and insufficient-history cases are not silently labelled on time.</p>{table(scope[['cutoff','active_sellers','eligible_sellers','observed_delivered_target_orders','eligible_seller_target_orders']])}</section>
    <section><h2>Robustness and limits</h2>{img('sensitivity')}
    <p>The validation-leading challenger ({html.escape(LABELS[challenger])}) differed from volume by {challenge.capture_difference_pp:.2f} percentage points on test.
    A conditional weekly-block bootstrap interval spans {interval['lower_difference_pp']:.2f} to {interval['upper_difference_pp']:.2f} points.
    This descriptive interval holds fitted shortlists fixed; it omits selection uncertainty and some cross-week seller dependence.
    {test_month_count} test months and historical Brazilian operations limit generalisation.</p>
    <p>The source is a final snapshot, not an event-sourced history. Event availability is reconstructed from timestamps; historical metadata changes and cancellation times are unavailable.
    Completed-event histories and the observed-share threshold introduce a selection boundary. There is no carrier identifier, margin ledger or intervention experiment.</p>
    <p>The validation split was corrected during development to allow outcome labels to mature before test decisions. This is a development backtest, not a preregistered independent replication.</p></section>
    <section><h2>Business interpretation</h2>{img('review_association')}
    <p>The review pattern establishes an association within rated orders. It does not identify the revenue caused by delays or the benefit of an audit.</p>
    <p>Use the historical {latest_label} shortlist as an investigation example: verify event quality, inspect approval-to-handover coordination and compare destination/category mix.
    Do not penalise a seller solely on this score. Keep sparse/new/unresolved sellers visible in a separate coverage queue.</p></section>
    <section id="actions"><h2>Historical investigation shortlist | {latest_label}</h2>
    <p>Selected with <strong>{html.escape(LABELS[chosen])}</strong> at {capacity} reviews/month. These inputs were observable before the decision cutoff, subject to the source's metadata assumptions. Rates describe resolved history; selection does not establish seller fault.</p>
    {table(actions)}<p>Check event completeness first, then approval-to-handover coordination and destination/category mix. Sellers without sufficient resolved history remain in the separate coverage queue.</p></section>
    <section id="economics"><h2>Editable break-even scenario</h2><p class="note">Assumptions only. CU means illustrative currency units. Captured late orders are observed; prevention effectiveness and event value are not.</p>
    <div class="inputs"><label>Effectiveness (%)<input id="eff" type="number" min="0" max="100" value="25"></label>
    <label>Benefit per avoided event (CU)<input id="benefit" type="number" min="0" value="25"></label>
    <label>Cost per seller review (CU)<input id="cost" type="number" min="0" value="25"></label></div>
    <div id="scenario" class="scenario"></div>
    <p>To establish actual value, run a seller-level controlled pilot, measure subsequent delivery outcomes and guard against mechanically improving on-time rates by extending promises.</p></section>
    <footer>Source: <a href="https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce">Olist Brazilian E-Commerce Public Dataset</a>, CC BY-NC-SA 4.0.
    Source orders: 2016–2018. No source CSVs or personal learning notes are distributed in this report. Reproduction and assumptions are documented in the repository.</footer>'''
    script=f'''const observed={{late:{int(primary.captured_late_orders)},reviews:{int(primary.reviewed_sellers)}}};
    function update(){{const el=document.getElementById('scenario');const inputs=['eff','benefit','cost'].map(id=>document.getElementById(id));
    if(inputs.some(x=>x.value===''||!Number.isFinite(Number(x.value)))){{el.textContent='Enter all three numeric assumptions.';return;}}
    const [pct,b,c]=inputs.map(x=>Number(x.value));if(pct<0||pct>100||b<0||c<0){{el.textContent='Use effectiveness 0–100% and nonnegative costs/benefits.';return;}}
    const gross=observed.late*pct/100*b,expense=observed.reviews*c,threshold=b>0?100*expense/(observed.late*b):null;
    el.innerHTML='<b>Potential net benefit: '+(gross-expense).toFixed(2)+' CU</b><br>Gross benefit '+gross.toFixed(2)+' − review cost '+expense.toFixed(2)+
    '. Break-even effectiveness: '+(threshold===null?'undefined when benefit is zero':threshold.toFixed(1)+'%')+'.';}}
    document.querySelectorAll('input').forEach(x=>x.addEventListener('input',update));update();'''
    css='''body{margin:0;background:#f2f5f7;color:#172c3d;font:16px/1.65 system-ui,-apple-system,sans-serif}main{max-width:1040px;margin:auto;padding:56px 30px}.eyebrow{letter-spacing:.16em;color:#137c86;font-size:12px;font-weight:750}h1{font-size:clamp(34px,5vw,58px);line-height:1.13;letter-spacing:-.04em;margin:20px 0}h2{font-size:25px;letter-spacing:-.025em}.lede{font-size:20px;color:#536575;max-width:850px}.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:32px 0}.cards div,section{background:white;border:1px solid #dce5e9;border-radius:12px;padding:24px}.cards b{display:block;font-size:30px;color:#137c86}.cards span{font-size:13px;color:#536575}section{margin:22px 0}img{width:100%;height:auto;display:block;margin:22px auto}.note{background:#eef5f5;border-left:4px solid #137c86;padding:15px;font-size:14px}.pipeline{font-weight:650;color:#137c86;padding:16px 0}.data{font-size:12px;width:100%;border-collapse:collapse;display:block;overflow-x:auto}.data th,.data td{padding:10px;text-align:left;border-bottom:1px solid #e3eaee;white-space:nowrap}.data th{background:#f2f5f7}.inputs{display:flex;flex-wrap:wrap;gap:18px}label{font-size:13px;flex:1;min-width:180px}input{display:block;width:90%;font:inherit;padding:9px;border:1px solid #b7c9d1;border-radius:5px;margin-top:5px}.scenario{margin-top:20px;padding:18px;background:#eef5f5;border-radius:8px}footer{font-size:12px;color:#536575;padding:24px 0}a{color:#137c86}@media(max-width:640px){main{padding:25px 14px}.cards{grid-template-columns:1fr}section{padding:18px}h1{font-size:36px}}'''
    (output/'decision_report.html').write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Olist Marketplace Reliability</title><style>'+css+'</style><main>'+overview+'</main><script>'+script+'</script></html>')

    # GitHub renders Markdown directly; the standalone HTML remains downloadable.
    # Both versions use the same selected policy, tables and scenario calculation.
    report=f'''# Olist Marketplace Reliability — Decision Report

**Historical decision study · SQL / Python · {test_label} test period**

Read this report directly on GitHub. For editable assumptions, download the [Excel scenario workbook](scenario/intervention_scenarios.xlsx), or download the [standalone HTML file](decision_report.html) and open it in a browser. GitHub's HTML file view shows source code.

## The decision

Which sellers should an operations team investigate when it can review **{capacity} sellers per month**?

{recommendation} **{LABELS[chosen]}**, selected on {validation_label} validation. On {test_label}, it captured **{int(primary.captured_late_orders)} of {eligible_late} late orders ({primary.capture:.1%})** within the common eligible seller pool, using **{int(primary.reviewed_sellers)} seller-month review slots**. {interpretation}

These are historical targeting results. They do not measure prevented delays, seller fault, realised savings or current Olist performance.

## How the evidence was built

Original CSVs → checksummed raw tables → one-row-per-order mart → as-of seller snapshots → temporal policy evaluation.

All 99,441 source orders are preserved. Items, payments and reviews are aggregated separately before joining. KPI-specific eligibility keeps usable records without inventing missing dates. Seller features use events before the decision cutoff; final status and reviews are excluded from scoring.

See the [join model](../docs/order_mart_contract.md#join-model) and [methodology](../docs/methodology.md) for definitions and assumptions.

## Temporal test policy comparison

![Policy comparison](figures/policy_comparison.png)

{markdown_table(comparison)}

All policies share seller eligibility, target cohorts and review capacity. The rule is chosen on validation; test results do not change that selection.

![Monthly capture](figures/monthly_capture.png)

## Coverage: the denominator matters

Of **{observed_orders:,} observed delivered target orders**, **{eligible_orders:,} ({eligible_orders/observed_orders:.1%})** belonged to eligible sellers. The headline {primary.capture:.1%} capture is conditional on that pool.

Across all **{observed_late} observed late target orders**, the selected shortlist captures **{primary.capture_of_all_observed_late_orders:.1%}**. Canceled, unresolved, multi-seller and insufficient-history cases are not silently classified as on time. Even the broader denominator is conditional on observed delivered single-seller targets.

![Coverage boundary](figures/coverage_boundary.png)

## Robustness and limits

![Sensitivity](figures/sensitivity.png)

The validation-leading challenger, **{LABELS[challenger]}**, differs from volume by **{challenge.capture_difference_pp:.2f} percentage points** on test. The conditional weekly-block bootstrap interval spans **{interval['lower_difference_pp']:.2f} to {interval['upper_difference_pp']:.2f} points**. It holds shortlists fixed and omits policy-selection uncertainty and some cross-week seller dependence.

The source is a final historical snapshot with no metadata change logs or cancellation times. Event-time availability relies on recorded timestamps and metadata assumptions. Completed histories and evidence thresholds limit coverage. There are only {test_month_count} test months.

The validation protocol was corrected during development to allow labels to mature before test decisions. This is a development backtest, not a preregistered independent replication.

## Business interpretation

![Review association](figures/review_association.png)

Low reviews are associated with late delivery among rated orders. This does not establish the revenue caused by delays or the benefit of investigating a seller.

## Historical investigation shortlist — {latest_label}

Selected using **{LABELS[chosen]}** at **{capacity} reviews/month**, based on evidence before the decision cutoff, subject to the source metadata assumptions.

{markdown_table(actions)}

Verify event completeness, inspect approval-to-handover coordination, and compare destination/category mix. Historical late rates describe resolved history; the list does not establish seller fault. Active sellers without sufficient resolved history remain in a separate coverage queue.

## Break-even scenario

**Assumptions, not observed business impact.** CU means illustrative currency units.

| Input or result | Value |
| --- | ---: |
| Historical late orders captured | {int(primary.captured_late_orders)} |
| Seller-month review slots | {int(primary.reviewed_sellers)} |
| Assumed prevention effectiveness | 25% |
| Assumed benefit per avoided event | 25 CU |
| Assumed cost per review | 25 CU |
| Potential net benefit | {default.potential_net_benefit_CU:,.2f} CU |
| Break-even effectiveness | {default.break_even_effectiveness:.1%} |

Potential net benefit = captured late events × prevention effectiveness × benefit per avoided event − review slots × cost per review.

Change assumptions in the [Excel workbook](scenario/intervention_scenarios.xlsx) or download and open the [interactive HTML report](decision_report.html). The [scenario CSV](actions/benefit_scenarios.csv) contains the pipeline-generated scenarios. Inputs are editable in those downloaded files; this GitHub report is a readable static view.

## Next business step

Run a seller-level controlled pilot, stratified by volume and historical performance. Define treatment and follow-up before launch, determine sample size from a useful effect, and track lateness alongside cancellations, unresolved outcomes, effort, promised-window length and delivery lead times. Record actual costs. Only intervention evidence can establish realised value.

Source: [Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), 2016–2018, CC BY-NC-SA 4.0. See the [decision memo](../docs/decision_memo.md) and [executed notebook](../notebooks/01_results.ipynb).
'''
    (output/'decision_report.md').write_text(report,encoding='utf-8')

    memo=f'''# Decision Memo: Historical Seller Prioritisation

## Recommendation

{recommendation} **{LABELS[chosen]}** at {capacity} seller reviews per month for the studied objective. It was selected on {validation_label} validation, with all validation follow-up complete before the first test decision. On {test_label} it captured **{int(primary.captured_late_orders)} of {eligible_late}** late orders in the common eligible seller pool (**{primary.capture:.2%}**). Expected-late-volume targeting captured {int(test.loc['expected_late','captured_late_orders'])}; peer-adjusted targeting captured {int(test.loc['excess_late','captured_late_orders'])}. {interpretation}

## Coverage and practical use

The evidence-based seller pool covers {eligible_orders:,} of {observed_orders:,} observed delivered target orders ({eligible_orders/observed_orders:.1%}). The shortlist captures {primary.capture_of_all_observed_late_orders:.1%} of all {observed_late} observed late target orders, not {primary.capture:.1%} of the whole marketplace. Use the shortlist to direct investigation, not establish blame. Maintain a separate onboarding/unresolved-data monitoring queue.

## Economics

At illustrative assumptions of 25 CU per review and 25 CU benefit per avoided late event, break-even effectiveness is {default.break_even_effectiveness:.1%}. At 25% effectiveness, potential net benefit is {default.potential_net_benefit_CU:,.2f} CU over the {test_month_count} test months. These are assumptions, not observed costs, causal effects or realised savings. Full scenario rows are in `outputs/actions/benefit_scenarios.csv`.

## Controlled pilot

Randomise eligible sellers to intervention and control, stratifying by recent volume and historical performance. Define the intervention and a follow-up window before launch. Measure the late rate on subsequent orders alongside cancellations, unresolved outcomes, delivery lead times and promised-window length. Calculate required sample size from the baseline rate and the minimum useful effect; do not promise significance from an arbitrary pilot size. Record actual review costs and support effort.

## Limitations

- Historical 2016–2018 source; no evidence of current Olist seller performance.
- {test_month_count} test months; conditional outcomes and seller evidence thresholds limit coverage.
- The final snapshot lacks event-update and cancellation history. As-of event availability relies on recorded event timestamps and static metadata assumptions.
- Reviews and stage durations are diagnostic associations; no carrier allocation, intervention responsiveness or profit is identified.
- The weekly-block interval is descriptive and conditional on fixed shortlists. Sensitivity is not post-test tuning.
- During development, the protocol was corrected to separate validation label maturity from the first test decision. This is a development backtest, not a preregistered independent replication.
'''
    (ROOT/'docs/decision_memo.md').write_text(memo)
    print('GitHub-readable and standalone HTML reports, five charts, scenario table and decision memo generated.')


if __name__=='__main__':
    run()
