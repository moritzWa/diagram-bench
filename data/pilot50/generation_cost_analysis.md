# Generation cost from saved CLI token receipts

Standard API-equivalent no-cache counterfactual, not actual subscription spend. Official first-party prices checked 2026-11-29. No new inference.

## Matched42 generation cost per completed drawing

| Model | Mean USD | Mean total prompt tokens | Mean visible output | Mean reasoning | Mean billable output |
|---|---:|---:|---:|---:|---:|
| openai__gpt-6-luna | $0.00232 | 3358.3 | 3960.3 | 0.0 | 3960.3 |
| anthropic__claude-haiku-5-5 | $0.01546 | 5845.9 | 29746.8 | 0.0 | 29746.8 |
| anthropic__claude-sonnet-5-5 | $0.03978 | 5582.2 | 2861.4 | 0.0 | 2861.4 |
| openai__gpt-6.1-sol | $0.04230 | 3361.3 | 3383.5 | 174.1 | 3557.6 |
| openai__gpt-6.2-sol | $0.04732 | 3361.3 | 4007.4 | 52.8 | 4060.2 |
| anthropic__claude-opus-5-5 | $0.11486 | 5578.2 | 4627.5 | 0.0 | 4627.5 |
| openai__gpt-6.2-astra | $0.14345 | 3362.3 | 2905.7 | 8.2 | 2913.9 |
| anthropic__claude-fable-5-2 | $0.66043 | 5578.2 | 15395.0 | 0.0 | 15395.0 |

## Accounting rules

- Sum disjoint noncached input, cache reads and cache writes for total prompt. Reprice all at the input rate with caching disabled.
- Sum visible output and reasoning for billable output in this receipt schema. Do not add reasoning again to a provider field that already includes it.
- Select the context tier independently for every request, not from model-average prompt length.
- Matched42/41 tables are conditional on completed eligible outputs. Full50 totals also price the ten refusal attempts from their recorded usage.
- One additional archived Opus timeout has no usage. Its cost is unknown; observed operational totals are lower bounds where incomplete.
- Judge calls are excluded from generation cost. Source-original images have no model-generation cost and are N/A, not free competing generations.
- These are saved normalized usage counts. Raw historical exports are absent; provider omissions or normalization may affect zero fields.
- The API no-cache scenario is documented as possible for both providers. Cache-enabled cost needs write TTL details that were not saved. No-cache estimates are not guaranteed upper/lower bounds.
- Formula: (total_prompt_tokens × input_USD_per_M + billable_output_tokens × output_USD_per_M) / 1,000,000.
