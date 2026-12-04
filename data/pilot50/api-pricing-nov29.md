# Standard API-equivalent pricing

Checked **2026-11-29** against live official OpenAI and Anthropic documentation. USD per **1 million tokens**. All eight exact environment model IDs map to public first-party API IDs by removing the provider prefix. No model substitutions were needed. No inference, purchases, trials or configuration changes were made.

## Verified Standard rates

| Exact environment ID | Input | Cache read | Output, including reasoning | Cache write, shorter TTL | Cache write, longer TTL |
| --- | ---: | ---: | ---: | ---: | ---: |
| openai/gpt-6.1-sol | $2 | $0.10 | $10 | $2.50 (30m) | $5 (12h) |
| openai/gpt-6.2-sol | $2 | $0.10 | $10 | $2.50 (30m) | $5 (12h) |
| openai/gpt-6.2-astra | $8 | $0.40 | $40 | $10 (30m) | $20 (12h) |
| openai/gpt-6-luna | $0.10 | $0.01 | $0.50 | $0.125 (30m) | $0.25 (12h) |
| anthropic/claude-fable-5-2 | $8 | $0.20 | $40 | $10 (5m) | $16 (1h) |
| anthropic/claude-opus-5-5 | $4 | $0.20 | $20 | $5 (5m) | $8 (1h) |
| anthropic/claude-sonnet-5-5 | $2 | $0.10 | $10 | $2.50 (5m) | $4 (1h) |
| anthropic/claude-haiku-5-5 | $0.10 | $0.01 | $0.50 | $0.125 (5m) | $0.20 (1h) |

Sources: [OpenAI pricing](https://developers.openai.com/api/docs/pricing), [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing). Each exact model reference is linked below. Machine-readable rates, source rows and checked dates are in api-pricing-nov29.json.

### Whole-request long-context tiers

Select the tier **per request**, using total prompt tokens, including cache reads and writes. Do not tier a summed run or include newly generated output in the input threshold.

| Model | Higher tier begins | Input | Cache read | Output | Shorter-TTL write | Longer-TTL write |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| GPT-6.1 Sol, GPT-6.2 Sol | >272,000 input tokens | $4 | $0.20 | $15 | $5 (30m) | $10 (12h) |
| GPT-6.2 Astra | >272,000 input tokens | $16 | $0.80 | $60 | $20 (30m) | $40 (12h) |
| GPT-6 Luna | >272,000 input tokens | $0.20 | $0.02 | $0.75 | $0.25 (30m) | $0.50 (12h) |
| Claude Haiku 5.5 | >100,000 input tokens | $0.50 | $0.05 | $2.50 | $0.625 (5m) | $1 (1h) |

Exactly 272,000 OpenAI input tokens and exactly 100,000 Haiku input tokens retain the lower tier. Claude Fable 5.2, Opus 5.5 and Sonnet 5.5 use the same Standard rates throughout their full 1M context window.

## Recommended chart basis: no-cache counterfactual

**A no-cache Standard API-equivalent is legitimate and computable from the normalized exported receipts.** Label it **“Standard API-equivalent, no cache (recorded tokens repriced)”**, not an actual API invoice or subscription cash spend.

The other helper traced the V2 exporter. Its saved input_tokens excludes cache reads and writes. Its output_tokens is visible output and excludes reasoning_tokens. Use those exported meanings:

```text
prompt = input_tokens + cache_read + cache_write
billable_output = output_tokens + reasoning_tokens
no_cache_usd = (prompt * standard_input_rate
                + billable_output * standard_output_rate) / 1_000_000
```

Use each request's prompt length to choose its tier before summing costs. This helper verified pricing, not the other helper's token audit.

**Caching can be disabled for this scenario.** OpenAI's [prompt-caching guide](https://developers.openai.com/api/docs/guides/prompt-caching) says to select prompt_cache_options.mode=explicit. With no explicit breakpoints, “the request does not use prompt caching or create cache writes.” Anthropic's [prompt-caching guide](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) says Messages API caching is opt-in via cache_control. Omit cache_control at both the top level and content-block level. Anthropic Managed Agents has always-on caching, but is not the direct Messages API scenario.

This reprices observed tokens under a possible API policy. It does not claim an API rerun would produce identical output, use identical hidden prompts or reproduce CLI cache behavior. A no-cache estimate is neither necessarily a lower nor an upper bound on cache-adjusted charges: reads save money; writes add money.

## Recorded-cache scenario and uncertainty

For the normalized V2 receipts, charge noncached input, cache reads, cache writes and visible-plus-reasoning output separately. Never subtract cache from exported input_tokens again.

```text
cache_adjusted_usd = (input_tokens * input_rate
                         + cache_read * cache_read_rate
                         + sum(write_tokens_by_TTL * write_rate_for_TTL)
                     + (output_tokens + reasoning_tokens) * output_rate) / 1_000_000
```

If total cache_write is known but its TTL is unknown, use the shorter-TTL write rate for the lower end and longer-TTL rate for the upper end. Keep the other recorded components fixed. This gives a **TTL-only range for recorded attempts**, not an exact historical bill or an all-experiment cost range. If write counts are absent altogether, do not call missing writes zero.

OpenAI TTLs are **30 minutes and 12 hours**, not Anthropic's **5 minutes and 1 hour**. OpenAI raw usage reports cache_write_tokens_details.ttl_30m_tokens and ttl_12h_tokens. Anthropic raw usage reports cache_creation.ephemeral_5m_input_tokens and ephemeral_1h_input_tokens. These partitions sum to their respective total writes.

Parent-relayed audit coverage: all **400 final model-by-50 attempts**, including **10 refusals**, have saved usage. Refusals still consume tokens. One extra archived Opus timeout has no usage; its additional cost is **unknown, not zero**. A sum of the 400 final receipts excludes that extra unknown attempt.

### Do not confuse normalized receipts with raw API fields

- **V2 export used here:** visible output plus reasoning must be added. Input excludes separate cache categories.
- **Raw OpenAI Responses:** output_tokens already includes reasoning. Raw input_tokens includes cache reads and writes; ordinary input is total minus cached_tokens minus cache_write_tokens.
- **Raw Anthropic Messages:** output_tokens already includes billed thinking. Raw input_tokens excludes cache reads and writes.

Both providers bill reasoning/thinking at the model's output rate. Adding reasoning to raw upstream output totals would double-count it. Sources: [OpenAI reasoning](https://developers.openai.com/api/docs/guides/reasoning), [Anthropic extended thinking](https://platform.claude.com/docs/en/build-with-claude/extended-thinking), and the two prompt-caching guides above.

## Standard is not Fast, Batch or subscription spend

- **OpenAI:** Fast, formerly Priority, costs 2x Standard. Batch costs 0.5x Standard. Flex is listed for 6.1 Sol and Luna, not automatically for the newer 6.2 models. Ultrafast is separate: 6.2 Sol/Astra cost 3x through February 28, 2027, then 6x from March 1, 2027 (Pacific time). None of these discounts or premiums belongs in the Standard chart.
- **Anthropic:** Fast is listed here for Fable 5.2 ($16 input/$80 output) and Opus 5.5 ($8/$40). Sonnet 5.5 and Haiku 5.5 have no listed Fast mode. Fast cache modifiers stack and Fast cannot combine with Batch. Batch halves Standard input/output; cache modifiers stack with the Batch discount.
- **Excluded:** regional/data-residency uplifts, taxes, tools and negotiated discounts. Global first-party API pricing is the basis.
- **Actual CLI cash spend:** per-call allocation of existing subscriptions is unknown. Zero incremental subscription cash is not a free API. Claude CLI's list_price_cost_usd_not_billed is a local list-price estimate, not a charge.

## Local ID checks, before official verification

subscription_test/run_opencode_model.py passes exact provider/model IDs and verifies archived assistant model metadata. The legacy run_cli_model.py passes exact model names to codex exec and claude -p. An examined Opus receipt reports canonicalModel=claude-opus-5-5.

Read-only ~/.codex/models_cache.json contains the four exact requested OpenAI slugs. The cached OpenCode models registry contains self-canonical entries for 6.1 Sol, Luna, Opus 5.5, Sonnet 5.5 and Haiku 5.5. It lacks the requested newer 6.2 and Fable entries. These local entries are secondary metadata, not current official pricing verification. No alternate upstream model was found or needed.

The installed subscription-auth-dd27eaf70d plugin explicitly clears Anthropic model cost arrays for subscription routes. Those empty/zero prices do not mean free API usage. No credentials or authentication files were read.

## Exact official model references

All checked on 2026-11-29, HTTP 200, with the exact upstream ID present:

- [gpt-6.1-sol](https://developers.openai.com/api/docs/models/gpt-6.1-sol)
- [gpt-6.2-sol](https://developers.openai.com/api/docs/models/gpt-6.2-sol)
- [gpt-6.2-astra](https://developers.openai.com/api/docs/models/gpt-6.2-astra)
- [gpt-6-luna](https://developers.openai.com/api/docs/models/gpt-6-luna)
- [claude-fable-5-2](https://platform.claude.com/docs/en/models/fable-5-2/overview)
- [claude-opus-5-5](https://platform.claude.com/docs/en/models/opus-5-5/overview)
- [claude-sonnet-5-5](https://platform.claude.com/docs/en/models/sonnet-5-5/overview)
- [claude-haiku-5-5](https://platform.claude.com/docs/en/models/haiku-5-5/overview)

Official markdown versions were fetched directly by appending .md to each documentation URL. No unknown model-pricing rows remain; uncertainty concerns receipt completeness, TTL allocation and the meaning of the counterfactual, not the eight rates.
