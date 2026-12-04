#!/usr/bin/env python3
"""Reprice saved generation usage. No inference, charges, or guessed SVG tokens."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'runs/defect_pilot50_v1'

def main():
    usage=json.loads((OUT/'generation_token_audit.json').read_text())
    pricing=json.loads((ROOT/'research/costs/api-pricing-nov29.json').read_text())
    assert pricing['no_cache_counterfactual']['legitimate']
    priced=[]
    for r in usage['records']:
        model=r['candidate_id'];price=pricing['models'][model.replace('__','/',1)]
        assert price['official_public_pricing_verified']
        tokens=r['chart_tokens'];entry={'candidate':model,'figure_id':r['figure_id'],'record_kind':r['record_kind'],'status':r['status'],'record_id':r['record_id'],'cohort_membership':r['cohort_membership'],'tokens':tokens}
        if not r['tokens_complete'] or any(tokens.get(k) is None for k in ['input_total_tokens','output_total_tokens']):
            entry.update(usd=None,reason='Missing usage; unknown, not zero')
        else:
            rates=price['standard'];tier='standard';context=price['long_context']
            if context and tokens['input_total_tokens']>context['threshold_input_tokens']:
                rates=context['rates'];tier='long_context'
            input_usd=tokens['input_total_tokens']*rates['input']/1e6
            output_usd=tokens['output_total_tokens']*rates['output']/1e6
            entry.update(usd=input_usd+output_usd,input_usd=input_usd,output_usd=output_usd,tier=tier,input_rate=rates['input'],output_rate=rates['output'])
        priced.append(entry)
    models=list(usage['summaries']['matched42'])
    cohorts={}
    for key in ['matched42','sensitivity41','frozen50']:
        aggregate={}
        for model in models:
            rows=[r for r in priced if r['candidate']==model and r['record_kind']=='final' and key in r['cohort_membership']]
            values=[r['usd'] for r in rows if r['usd'] is not None]
            assert len(values)==len(rows)>0
            aggregate[model]={'n':len(rows),'mean_usd':sum(values)/len(rows),'total_usd':sum(values),'min_usd':min(values),'max_usd':max(values),'mean_total_prompt_tokens':sum(r['tokens']['input_total_tokens'] for r in rows)/len(rows),'mean_visible_output_tokens':sum(r['tokens']['output_tokens'] for r in rows)/len(rows),'mean_reasoning_tokens':sum(r['tokens']['reasoning_tokens'] for r in rows)/len(rows),'mean_billable_output_tokens':sum(r['tokens']['output_total_tokens'] for r in rows)/len(rows),'refusal_attempts':sum(r['status']!='ok' for r in rows),'long_context_requests':sum(r.get('tier')=='long_context' for r in rows)}
        cohorts[key]={'models':aggregate}
    operational={}
    for model in models:
        rows=[r for r in priced if r['candidate']==model and 'frozen50' in r['cohort_membership']]
        values=[r['usd'] for r in rows if r['usd'] is not None]
        operational[model]={'records':len(rows),'unknown_usage_records':len(rows)-len(values),'observed_equivalent_usd':sum(values),'complete_equivalent_usd':sum(values) if len(values)==len(rows) else None,'unknown_records':[r['record_id'] for r in rows if r['usd'] is None]}
    result={'method':'Standard first-party API-equivalent, no-cache counterfactual: recorded total prompt × normal input rate + recorded visible and reasoning output × output rate, tiered per request; divide by1M','pricing_date':pricing['checked_date'],'display_note':'Bubble area shows Standard API-equivalent generation cost, repricing recorded CLI tokens at official prices checked 29 Nov 2026 with caching disabled. It includes recorded reasoning output, not judge calls. These are counterfactual estimates, not subscription invoices; missing retry usage is not zero.','actual_spend_note':'Generation used existing subscriptions. API-equivalent costs are not cash charges, subscription-fee allocation, or a promise that an API rerun would use identical tokens.','cache_note':'All prompt buckets are repriced at normal input rates in a documented no-cache API scenario. No cache discounts or write surcharges are assumed. This is neither necessarily an upper nor lower bound on a cache-adjusted invoice.','coverage':'400 final attempts with recorded normalized token fields; one additional Opus timeout has unknown usage. Historical provider exports were not preserved, and normalized zeros may reflect provider omissions.','price_sources':pricing['sources'],'no_cache_policy':pricing['no_cache_counterfactual'],'cohorts':cohorts,'operational_frozen50':operational,'records':priced}
    (OUT/'generation_cost_analysis.json').write_text(json.dumps(result,indent=2))
    lines=['# Generation cost from saved CLI token receipts','','Standard API-equivalent no-cache counterfactual, not actual subscription spend. Official first-party prices checked '+pricing['checked_date']+'. No new inference.','','## Matched42 generation cost per completed drawing','','| Model | Mean USD | Mean total prompt tokens | Mean visible output | Mean reasoning | Mean billable output |','|---|---:|---:|---:|---:|---:|']
    for model,r in sorted(cohorts['matched42']['models'].items(),key=lambda x:x[1]['mean_usd']):
        lines.append('| '+model+' | $'+format(r['mean_usd'],'.5f')+' | '+format(r['mean_total_prompt_tokens'],'.1f')+' | '+format(r['mean_visible_output_tokens'],'.1f')+' | '+format(r['mean_reasoning_tokens'],'.1f')+' | '+format(r['mean_billable_output_tokens'],'.1f')+' |')
    lines+=['','## Accounting rules','','- Sum disjoint noncached input, cache reads and cache writes for total prompt. Reprice all at the input rate with caching disabled.','- Sum visible output and reasoning for billable output in this receipt schema. Do not add reasoning again to a provider field that already includes it.','- Select the context tier independently for every request, not from model-average prompt length.','- Matched42/41 tables are conditional on completed eligible outputs. Full50 totals also price the ten refusal attempts from their recorded usage.','- One additional archived Opus timeout has no usage. Its cost is unknown; observed operational totals are lower bounds where incomplete.','- Judge calls are excluded from generation cost. Source-original images have no model-generation cost and are N/A, not free competing generations.','- These are saved normalized usage counts. Raw historical exports are absent; provider omissions or normalization may affect zero fields.','- The API no-cache scenario is documented as possible for both providers. Cache-enabled cost needs write TTL details that were not saved. No-cache estimates are not guaranteed upper/lower bounds.','- Formula: (total_prompt_tokens × input_USD_per_M + billable_output_tokens × output_USD_per_M) / 1,000,000.']
    (OUT/'generation_cost_analysis.md').write_text(chr(10).join(lines)+chr(10))
    print(chr(10).join(lines[:17]))

if __name__=='__main__':main()
