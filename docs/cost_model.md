# diagram-bench cost model (measured)

Written 2026-11-12. Every dollar figure below comes from a file in the repository: the ledger (`runs/ledger.jsonl` for the pilot, `runs/ledger_legacy.jsonl` for the first run), the run files under `runs/A` and `runs/pilot`, or the experiment outputs in `runs/pilot/experiments` and `runs/pilot/rubric`. The scripts that produce each table are in `runs/pilot/scripts`. Where a number is computed from measured parts (not measured as a whole) it says "computed". Section 4 lists what is still unmeasured.

Spend of this study: **$9.64** (141 OpenRouter calls, ledger total, 0 calls with unknown cost). Cap $10. $8.33 of it was spent before the render fix below; $1.31 on the Arial re-judge.

**Rendering caveat (read first).** `harness/render.py` had a font bug: `sans-serif` was replaced and then `serif` was re-matched inside it, so every sans-serif candidate was rendered in Times. It is fixed (single-pass mapping). Everything in sections 1d, 2, 3 and 5 that involves judged pilot candidates, and all first-run judge files in `runs/A`, were produced on the **Times-rendered** images. Those numbers are kept as they are and labelled "Times". Section 2b repeats the key comparison on Arial renders for the subset that the remaining budget allowed. Cost numbers (tokens, dollars per call) are not affected by the font. Pilot text_overflow_container findings went from 77 to 137 and all programmatic findings from 482 to 559 after re-rendering the same 142 pilot candidates (`runs/pilot/times_rendered` has the old judge, score and metrics files).

| Purpose | Calls | $ |
|---|---|---|
| judge (gpt-6.1-sol flaws: pilot candidates, compact-rubric test, Arial re-judge) | 56 | 6.01 |
| generate (pilot, low/medium/none effort) | 72 | 2.51 |
| rubric writer (4 rubrics) | 4 | 0.76 |
| caching tests | 8 | 0.32 |
| rubric item matching | 1 | 0.04 |

## 0. The ledger

`harness/ledger.py`. `generate.py`, `judge.py` and the experiment scripts write three events per request to `runs/ledger.jsonl`: `start` (model, purpose, row, sample, role, judge, max_tokens, effort), `id` (generation id from the first stream chunk) and `end` (full usage including cost and cached tokens, finish reason, seconds). A killed or timed-out request has start and id but no end; `ledger.py reconcile` fetches its cost from `GET /api/v1/generation?id=` and appends a `recon` event. `ledger.py summary` prints cost by purpose, model, row, judge role and effort; `ledger.py import-legacy` turns the usage stored in the first run's files into `runs/ledger_legacy.jsonl`; `ledger.py --self-test` passes.

Verified on a real call: I removed the `end` event of a real gpt-6-luna generation from a copy of the ledger; `reconcile` recovered cost 0.002694425, identical to the usage the call reported. Limits: a request that dies before the first stream chunk has no generation id and cannot be looked up (none occurred in the pilot); the roughly $46 of first-run spend that was never logged (scaling.html) cannot be recovered after the fact. The first-run files account for $115.87 (446 calls); OpenRouter billed about $162.

Other harness changes (all backward compatible, `score.py --self-test` passes): `generate.py --effort none|low|medium|high --root DIR` (default `high`, `runs/A`), the five pilot models are selectable with `--models` but are not in the default roster; `render.py`, `judge.py`, `score.py` take `--root`; `judge.py` runs the flaw judge only by default (`--roles flaws,questions` brings the question judge back) and `--judges gpt-6.1-sol` runs one judge; no published-figure candidate is added under `--root`.

### Re-ask waste found in the first run, and fixed

gpt-6.1-sol needed 79 flaw-judge calls for 56 jobs. All 23 re-asks had one cause: it wrote the grid cell "middle-center" where the schema says "center". Re-asks repeat the whole input. They cost $1.68 of the $7.94 spent on Sol flaw calls (21%). `judge.py` now reads "middle-center" (and four similar spellings) as "center" and logs the repair. All 23 first replies pass the schema after the repair (schema check only). In the 35 pilot flaw calls there were 0 re-asks.

## 1. Cost per call

### 1a. Generation, per call (3 rows x 2 samples per cell at low/medium/none; 9 per cell at high)

High effort is the first run (`runs/A`, max_tokens 48000 or 100000). The others are `runs/pilot/<effort>` with max_tokens 32000. "cap" is finish reason `length`: the reasoning ate the whole budget and no SVG was written (score 0).

| Model | Effort | $/call | output tokens | thinking share | SVG ok / calls | cap zeros | median s |
|---|---|---|---|---|---|---|---|
| gpt-6.1-sol | high | 0.180 | 17,509 | 62% | 9/9 | 0 | 298 |
| gpt-6.1-sol | medium | 0.070 | 6,401 | 29% | 6/6 | 0 | 93 |
| gpt-6.1-sol | low | 0.049 | 4,186 | 7% | 6/6 | 0 | 48 |
| kimi-k3.1-pro | high | 0.235 | 23,863 | 71% | 9/9 | 0 | 149 |
| kimi-k3.1-pro | low | 0.145 | 13,801 | 55% | 5/6 (1 XML error) | 0 | 60 |
| sonnet-5.5 | medium | 0.053 | 3,817 | 13% | 6/6 | 0 | 19 |
| sonnet-5.5 | low | 0.040 | 2,539 | 0% | 6/6 | 0 | 14 |
| haiku-5.5 | medium | 0.0089 | 16,385 | 74% | 6/6 | 0 | 71 |
| haiku-5.5 | low | 0.0065 | 11,627 | 64% | 6/6 | 0 | 40 |
| gpt-6-luna | medium | 0.0040 | 7,409 | 40% | 6/6 | 0 | 64 |
| gpt-6-luna | low | 0.0024 | 4,099 | 6% | 6/6 | 0 | 28 |
| deepseek-v4.1-flash | low | 0.0213 | 31,955 | 94% | 1/6 | 5 | 163 |
| deepseek-v4.1-flash | none | 0.0040 | 5,580 | 0% | 3/3 | 0 | 29 |
| qwen3.8-flash | low | 0.0153 | 32,000 | 98% | 0/6 | 6 | 558 |
| qwen3.8-flash | none | 0.0032 | 5,387 | 0% | 2/3 (1 XML error) | 0 | 67 |
| opus-5.5 | high | 0.544 | 25,751 | 72% | 6/9 (3 refusals) | 0 | 281 |
| gpt-6-astra | high | 1.044 | 20,428 | 64% | 9/9 | 0 | 520 |
| fable-5.2 | high | 1.826 | 44,217 | 85% | 5/9 | 1 (+3 refusals) | 452 |

(Full table, all models: `runs/pilot/gen_table.json`. Qwen slug used: `qwen/qwen3.8-flash`, cheaper than `qwen3.8-max-0902` and vision-capable. All seven slugs exist on OpenRouter and answered.)

Findings:
- Effort is the largest generation lever for the models that think a lot: Sol low costs 27% of Sol high ($0.049 vs $0.180), Kimi low 62%.
- Kimi at low still thinks (55%) and costs 62% of high; Sol and Sonnet barely think at low.
- DeepSeek v4.1 Flash and Qwen3.8 Flash ignore "low": they think until the 32,000 token cap and write nothing (5 of 6 and 6 of 6 calls, $0.02 wasted each). With effort `none` both answer in under 70 s for $0.003 to $0.004. They need `none`.
- Sonnet 5.5 does not expose thinking at low or medium (0% to 13%).
- gpt-6-luna and haiku-5.5 cost under one cent per call at any effort.

### 1b. Flaw-judge call, gpt-6.1-sol, per call

Measured on the 35 pilot flaw calls (no re-asks; no explicit cache breakpoint):

| Item | Value |
|---|---|
| mean cost per call | $0.1185 (scdnm_fig1 0.085, enzymersi_fig1 0.129, reins_clear 0.139) |
| input tokens | 26,449, of which 4,785 read from cache and 21,661 written to cache |
| output tokens | 6,386 (almost all JSON report; reasoning only about 300) |
| prompt cost (computed from list prices and measured tokens) | $0.0546 (46%) |
| output cost (computed) | $0.0639 (54%) |

First-run flaw calls (`runs/ledger_legacy.jsonl`): gpt-6.1-sol $0.101 per call (79 calls), opus-5.5 $0.295 (57 calls; 16 candidates were refused with content_filter), gemini-4-carbon $0.326 (56 calls, 75% reasoning). Input vs output tokens per call: Sol 26.3k in / 5.9k out ($0.041 + $0.059); Opus 36.6k in / 7.4k out ($0.147 + $0.148); Gemini 28.7k in / 28.4k out ($0.043 + $0.284). The question judges cost $0.029 (Sol), $0.079 (Opus), $0.107 (Gemini) per call. All first-run judging together cost $55.94 over 56 model candidates, about $1.00 per candidate; a Sol flaw call alone is $0.119 per candidate in the pilot.

OpenRouter bills gpt-6.1-sol cache writes at 1.25 times the input price on every request, even when the prefix is never read again (documented, and visible in the usage: 21,661 written tokens in every pilot call). Without an explicit breakpoint, calls on different candidates of the same row never hit the cache beyond the 4,785-token system prompt (0 of 35 calls).

### 1c. Prompt caching test (same flaw-judge prompt; max_tokens 400 so that the prompt-side cost is isolated; `runs/pilot/experiments/cache_test.json`, auto-mode rows in the ledger under tag `cache-test:`)

| Call | Prompt cost | Cached tokens |
|---|---|---|
| gpt-6.1-sol, automatic caching, candidate X first | $0.0717 (28,668 tokens written) | 0 |
| gpt-6.1-sol, automatic, X again, identical prompt | **$0.0029** (-96%) | 28,668 |
| gpt-6.1-sol, explicit breakpoint after the rubric (`prompt_cache_options.mode=explicit` plus `prompt_cache_breakpoint`, `session_id`), X first | $0.0703 (25,837 written) | 0 |
| same, **candidate Y (another candidate of the same row)** | **$0.0097** (-86%) | 25,837 |
| same, X again | $0.0083 | 25,837 |
| sonnet-5.5, `cache_control` on the prefix block, X first | $0.1045 (39,293 written; 42,412 input tokens) | 0 |
| same, X again | $0.0102 (-90%) | 39,293 |
| same, candidate Y (same row) | $0.0117 (-89%) | 39,293 |

So: the shared part of the flaw prompt (system prompt, BRIEF, rubric; everything before METRICS) can be cached and re-read for the other candidates of a row at about 14% of the write price (Sol) and 11% (Sonnet). The first call of a row pays the write price. `judge.py --cache` now sends the breakpoint (split of the first user text block at METRICS; prompt text unchanged; OpenAI explicit mode with `session_id` per row, Anthropic `cache_control`). Default is off.

**Measured in the real flow (`judge.py --cache --workers 1`, Arial re-judge, 15 Sol flaw calls, rows in sequence):** the first call of each row wrote the prefix (cost $0.147 reins, $0.124 enzymersi, $0.105 scdnm; mean $0.125, against $0.1185 uncached, the 1.25x write premium). All 12 later calls on the same row hit the whole prefix (22.8k, 25.8k, 17.9k tokens cached) and cost **$0.0784 on average**, against the uncached $0.139 / $0.129 / $0.085 means of the same rows (-41% reins, -45% enzymersi, -35% scdnm; mean of rows $0.1177 to $0.0784, -33%). The saving is smaller than the 2-candidate test above suggests (-86% of prompt cost) because images, metrics and the 6k to 10k output tokens are not cached; output is now 80% of a reused call.

### 1d. Compact rubric view (3 candidates, gpt-6.1-sol, `runs/pilot/experiments/compact_analysis.json`)

Variant B = every content item reduced to id, type, description, brief_quote, source/target/directed/members and the two severities (no `verify`, `accept`, `wrong_if`, `text_cues`). Rubric view size: reins_clear 59.2k to 33.1k characters, enzymersi_fig1 54.9k to 28.2k, scdnm_fig1 40.9k to 19.6k. Variant A (drop the three prose fields only for minor items) saves just 4% to 15% of characters (reins 59.2k to 53.1k) and was not run.

| Candidate | Run | Pass | Graded | Prompt tokens | Item grades equal to first run | Same side of the grade-3 line |
|---|---|---|---|---|---|---|
| scdnm sol/s2 | first run | no | 54.6 | 21,692 | | |
| | repeat, same prompt | yes | 93.0 | 21,692 | 97% | 97% |
| | compact B | yes | 93.0 | 16,102 | 97% | 97% |
| scdnm opus/s1 | first run | yes | 94.5 | 20,620 | | |
| | repeat, same prompt | no (1 critical) | 76.5 | 20,620 | 97% | 97% |
| | compact B | no (1 major) | 86.7 | 15,030 | 97% | 97% |
| reins sol/s1 | first run | no | 86.5 | 28,671 | | |
| | repeat, same prompt | no | 84.0 | 28,671 | 96% | 100% |
| | compact B | yes | 95.2 | 22,289 | 92% | 92% |

Compact B cuts the prompt by 5,590 to 6,390 tokens (22% to 26%). Item grades stay within the repeat-to-repeat noise (92% to 97% exact against the first run, where the identical prompt repeated gives 96% to 97%). Pass/fail is not stable under either change: **two of three candidates flipped flawless_pass between two identical Sol runs**, caused by listed flaws (one critical or one major flaw appearing or disappearing), not by item grades. The saving is about $0.015 per uncached call (6k tokens at $2.5 per M written) and under $0.001 per call when the prefix is cached, so compact B is worth little once caching is on.

## 2. Quality retained at low and medium effort (single judge: gpt-6.1-sol, flaws only; Times-rendered; `runs/pilot/quality_table.json`)

All scores in this section (and the "high" rows, which are the first run's Sol reports) come from Times-rendered images. Section 2b has the Arial re-judge.

Small samples: 2 per cell per row (1 for the cheap models at low and medium judged), 3 rows. A difference of 5 points or one pass is inside the judge's own repeat noise (section 1d). Treat everything here as direction, not as a measurement of a gap.

| Model | Effort | Judged / generated | Pass rate | Graded (mean over judged) |
|---|---|---|---|---|
| gpt-6.1-sol | high (first run, Sol report alone) | 9/9 | 0.67 (6/9) | 89.8 |
| gpt-6.1-sol | medium | 6/6 | 0.50 (3/6) | 81.2 |
| gpt-6.1-sol | low | 6/6 | 0.00 (0/6) | 80.9 |
| kimi-k3.1-pro | high | 9/9 | 0.22 (2/9) | 75.0 |
| kimi-k3.1-pro | low | 5/6 | 0.00 (0/5) | 67.6 |
| sonnet-5.5 | medium / low | 3/6 / 3/6 | 0 / 0 | 59.7 / 53.0 |
| gpt-6-luna | low | 3/6 | 0 | 54.2 |
| haiku-5.5 | low | 3/6 | 0 | 43.6 |
| deepseek-v4.1-flash | none (low: 1 of 6 gave an SVG) | 3/3 | 0 | 17.0 |
| qwen3.8-flash | none (low: 0 of 6) | 2/3 | 0 | 10.2 |

For reference, the same single-judge view of other first-run models: opus-5.5 94.2 (pass 0.50), fable-5.2 91.8 (1.00), gemini-4-carbon 91.7 (0.67), gpt-6-astra 90.0 (0.44), grok-4.7 73.0 (0.11).

Reading: for Sol, going from high to low lost about 9 graded points (89.8 to 80.9, per row: enzymersi 99.2 to 82.5, reins 90.0 to 79.7, scdnm 80.2 to 80.5) and the pass rate fell from 0.67 to 0 at low, 0.50 at medium; with 6 samples this is suggestive, not established. Kimi lost 7 points at low (75.0 to 67.6), driven by one reins sample at 24.1. Cheap models score far below the frontier at any effort: they are cheap to generate, but they sit at the bottom of the scale.

### 2b. Same comparison on Arial renders (`runs/pilot/arial_rejudge.json`)

After the render fix I re-rendered every pilot candidate (all efforts) and copied sample 1 of gpt-6.1-sol and kimi-k3.1-pro from `runs/A` to `runs/pilot/baseline_arial` (runs/A untouched), rendered them with the fixed `render.py`, and judged with Sol alone (`--cache`). Budget allowed 15 calls, not the 30 candidates asked for, so only these candidates are re-judged: Sol and Kimi sample 1 at high (runs/A), Sol sample 1 at low and at medium, Kimi sample 1 at low (sample 2 for reins, whose sample 1 is an XML failure), one per row. **n = 3 per cell; this is a spot check, not a measurement of a gap.** The pilot candidates not listed (Sonnet, Luna, Haiku, DeepSeek, Qwen, the second samples) and the other 47 first-run candidates keep their Times scores only.

| Cell (3 rows, one sample each) | Arial: pass | Arial: graded | Times: pass | Times: graded (same candidates) |
|---|---|---|---|---|
| gpt-6.1-sol high | 1/3 | 87.6 | 2/3 | 93.2 |
| gpt-6.1-sol medium | 1/3 | 75.8 | 1/3 | 71.6 |
| gpt-6.1-sol low | 0/3 | 73.0 | 0/3 | 79.6 |
| kimi-k3.1-pro high | 0/3 | 69.3 | 1/3 | 83.5 |
| kimi-k3.1-pro low | 0/3 | 52.4 | 0/3 | 63.0 |

(Kimi low: the 3 judged candidates are enzymersi s1, reins s2, scdnm s1; the Times column uses the same 3.)

Reading: correct fonts lower graded scores by 6 to 14 points on 4 of the 5 cells (more text overflows its container, as the planning session found) and Kimi high loses the most (14.2); the one cell that rose (Sol medium, by 4 points) is within the judge's repeat noise. The gap between high and low effort is about the same on both renderings: Sol 14.6 points on Arial (87.6 to 73.0) vs 13.6 on Times (93.2 to 79.6); Kimi 16.9 (69.3 to 52.4) vs 20.5 (83.5 to 63.0). Pass counts are 0 to 1 of 3 in every cell and do not separate the efforts. So the Times-based statement of section 2 (low effort loses 9 graded points for Sol and 7 for Kimi on the full samples) holds in direction on Arial, and on these three rows the loss is larger (15 and 17), and the 0.67 to 0 pass-rate drop for Sol is not testable with 3 samples.

## 3. Single judge vs consensus (free analysis of the first run, Times-rendered; `runs/pilot/single_vs_consensus.txt`)

Not redone on Arial: it would need new reports from three judges for the 56 candidates, far above the remaining budget. The agreement figures compare judges on identical images, so a rendering change moves all judges together, but the size of the effect on agreement is unmeasured.

56 candidates (53 model candidates plus 3 published figures) have a flaw report from both gpt-6.1-sol and gemini-4-carbon; 40 of them also have an opus-5.5 report (the other 16 were refused by Opus). The single-judge score is computed from that judge's report alone, with the same rules a single-judge run uses (a geometric flaw needs a confirmed metric finding).

| Reference | n | Sol alone: flawless_pass agrees | kappa | Sol says pass, reference says fail | Sol says fail, reference says pass | Spearman graded per candidate | Mean abs graded difference |
|---|---|---|---|---|---|---|---|
| Sol + Gemini (both must agree) | 56 | 48/56 = 86% | 0.71 | 4/30 | 4/26 | 0.92 | 3.2 |
| Sol + Opus (both must agree; the published consensus) | 40 | 34/40 = 85% | 0.71 | 0/17 | 6/23 | 0.88 | 2.7 |
| 3 judges, 2 of 3 (the designed consensus) | 40 | 32/40 = 80% | 0.58 | 6/27 | 2/13 | 0.79 | 5.0 |

Per model (7 models plus originals), Sol alone vs the Sol+Gemini consensus: Spearman of model mean graded 0.67, of model pass rate 0.79. Against the 3-judge consensus (40 candidates): 0.93 and 0.84. For comparison, Opus alone agrees with the 3-judge consensus on 93% (kappa 0.84), Gemini alone on 90%, and the Sol+Opus pair on only 75% (kappa 0.52; it passes 10 candidates that the 3-judge consensus fails).

Conclusion: Sol alone tracks the consensus on graded_score (rank correlation 0.79 to 0.92) and on pass/fail 80% to 86% of the time. Against the strict two-judge consensus it never says pass when the consensus fails (0/17) but calls 6 of 23 consensus passes failures; against the 2-of-3 consensus it is the lenient side (6 of 27 consensus failures pass). On top of this, the identical-prompt repeats in 1d show Sol disagreeing with itself on 2 of 3 candidates, so part of every disagreement above is judge noise rather than judge bias.

## 4. Rubric writing by an API model (reins_clear; `runs/pilot/rubric/compare.json`, `llm_match.json`)

Same system prompt, user template, BRIEF, `needed_sections` (rows/reins_clear/pass1.json) and ORIGINAL image as the Fable rubric. One sample per cell. Questions are ignored in the comparison. Pass 1 (the section pass, which reads the full paper) was not run: the Fable rubric's own pass-1 result was reused for all four.

| Rubric | Cost | Output tokens | Items (crit/major/minor) | Item brief_quotes byte-exact in the BRIEF | Schema errors | Reference errors | Fable items covered (LLM match) | Fable critical covered |
|---|---|---|---|---|---|---|---|---|
| Fable (subscription, existing) | not billed through OpenRouter | | 52 (23/15/14) | 52/52 | 0 | 0 | | |
| sonnet-5.5 low | **$0.187** | 14,492 | 30 (19/8/3) | 30/30 | 0 | 1 (severity_if_wrong below severity_if_missing, N11) | 52/52 | 23/23 |
| sonnet-5.5 medium | $0.189 | 14,606 | 31 (18/11/2) | 31/31 | 0 | 0 | 51/52 | 23/23 |
| gpt-6.1-sol low | $0.152 | 11,575 | 29 (18/8/3) | 29/29 | 0 | 0 | 44/52 | 22/23 |
| gpt-6.1-sol medium | $0.233 | 19,722 | 45 (18/22/5) | 45/45 | 0 | 0 | 48/52 | 23/23 |

All 37, 38, 35 and 56 quotes (items, reading structure, checks, questions) are byte-exact substrings of the BRIEF in the four rubrics. Free token-overlap check against Fable (description Jaccard of at least 0.35, or the two brief_quotes sharing at least half of the shorter quote's words): 85% to 90% of the Fable items have a counterpart (Sonnet low and medium 90%, Sol medium 90%, Sol low 85%), and 97% to 100% of the API items have a Fable counterpart.

The LLM match (one gpt-6.1-sol call, $0.041) accepts a broader candidate item as a match, so Sonnet's 30 items "cover" all 52 Fable items. That is a coverage statement, not a statement that the rubrics are interchangeable: the API rubrics are coarser (29 to 31 items for Sonnet and Sol low, 45 for Sol medium, vs 52), have 3 to 6 contradiction checks vs Fable's 8, and 7 to 15 do-not-penalize entries vs 17. Whether the coarser rubric ranks candidates the same way has not been measured (section 6).

The questions are 37% of the Sonnet reply by characters and 24% to 25% of the Sol replies. They are being cut, so the cost of the rubric without them is below the figures above; I did not run the prompt without the questions section, so by how much is unmeasured.

Effort barely matters for the rubric: Sonnet low and medium cost the same ($0.187 and $0.189; Sonnet does not expose reasoning), Sol medium costs 54% more than Sol low and writes 1.5 times more items.

## 5. Lean design: cost per row

Computed by `runs/pilot/scripts/cost_table.py` from the measured values above. Design: rubric by sonnet-5.5 low ($0.187, measured, with questions) + K candidates (one sample each, cheapest models first, at the effort measured above) + one gpt-6.1-sol flaw judge per candidate ($0.1185 measured mean) + a second judge (opus-5.5, $0.295 per call, first-run mean) only on the candidates for which Sol says pass.

Roster order for K = 4 to 8: gpt-6-luna low ($0.0024), qwen3.8-flash none ($0.0032), deepseek-v4.1-flash none ($0.0040), haiku-5.5 low ($0.0065), sonnet-5.5 low ($0.0398), gpt-6.1-sol low ($0.049), gpt-6.1-sol medium ($0.070), kimi-k3.1-pro low ($0.145). "Cache" = `judge.py --cache`, explicit breakpoint: the first judge call of a row costs $0.1251 and each of the other K-1 costs $0.0784, both measured in the Arial re-judge (section 1c). The earlier two-candidate test would give a lower number (computed: first call as uncached, the other K-1 save $0.0605 each), shown in brackets for K = 6 only: judge $0.408 instead of the measured-flow $0.517; the measured flow is the one used for totals. Judge prices are Times-render calls and the 15 Arial calls; the font does not change token counts materially.

Second judge: the share of candidates that Sol passes was 0.10 in the pilot (low and medium effort, 31 judged candidates) and 0.47 in the first run (high effort and stronger models, 56 candidates). The table uses 0.10 because the roster is the pilot's roster.

| K | Candidates $ | Judge $ no cache | Judge $ `--cache` (measured flow) | 2nd judge $ (pass share 0.10) | **Row $ no cache** | **Row $ `--cache`** | 100 rows (no cache / cache) | 300 rows | 500 rows |
|---|---|---|---|---|---|---|---|---|---|
| 4 | 0.016 | 0.474 | 0.360 | 0.118 | **0.80** | **0.68** | 80 / 68 | 239 / 205 | 398 / 341 |
| 5 | 0.056 | 0.593 | 0.438 | 0.147 | 0.98 | 0.83 | 98 / 83 | 295 / 249 | 492 / 415 |
| 6 | 0.105 | 0.711 | 0.517 | 0.177 | 1.18 | 0.99 | 118 / 99 | 354 / 296 | 590 / 493 |
| 7 | 0.175 | 0.830 | 0.595 | 0.207 | 1.40 | 1.16 | 140 / 116 | 420 / 349 | 699 / 582 |
| 8 | 0.320 | 0.948 | 0.674 | 0.236 | 1.69 | 1.42 | 169 / 142 | 507 / 425 | 846 / 708 |

Sensitivities (computed, same inputs):
- If the second judge runs on 47% of candidates (the first run's pass share, a stronger roster), it costs 6 x 0.47 x $0.295 = $0.83 per row at K = 6, and the K = 6 row becomes $1.84 without cache and $1.64 with `--cache`. The second judge is the largest line once candidates pass.
- Pass 1 of the rubric writer (full paper in) is not in these rows (not measured).
- The rubric cost is for one attempt; the harness regenerates a rubric that fails checks 1 to 4, and one of the four rubrics had one reference error (N11), so a retry rate above zero exists and is unmeasured.

### What price per row is reached, and which lever did what

First run (files only, `ledger_legacy`): $115.87 over 3 rows = $38.6 per row ($54 per row at the billed $162), made of 78 generation calls ($59.93; $0.77 per call) and 368 judge calls ($55.94; about $1.00 per candidate over 56 candidates).

| Lever | Measured effect | Source |
|---|---|---|
| Question judge off | -$0.23 per candidate (Sol 0.029 + Opus 0.079 + Gemini 0.107 per call, $12.92 over 56) | ledger_legacy |
| Gemini removed as a judge | -$0.33 per candidate ($18.28 flaw calls) | ledger_legacy |
| One judge (Sol) instead of Sol + Opus | -$0.30 per candidate | ledger_legacy |
| "middle-center" repair (no re-asks) | Sol flaw call $0.142 per candidate (first run, with re-asks) to $0.119 (pilot) | 1b |
| `judge.py --cache` | measured: reuse call $0.139/$0.129/$0.085 (reins/enzymersi/scdnm) to $0.080/$0.071/$0.050; K=6 judge $0.711 to $0.517 per row | 1c |
| Compact rubric view | -22% to -26% prompt tokens, about -$0.015 per uncached call, about nothing when cached | 1d |
| Effort low (Sol) | generation $0.180 to $0.049 per call (-73%) | 1a |
| Effort `none` for deepseek and qwen | from 5-6 cap zeros of 6 to 0 of 3 and 1 of 3 XML errors; $0.021 to $0.004 | 1a |
| Model roster | first-run roster averaged $0.77 per candidate; the K = 6 roster averages $0.0175 | 1a |
| Rubric by Sonnet instead of a Fable subscription session | +$0.187 per row of cash cost (Fable session not billed) | 4 |

Per row, K = 6: from $38.6 (first run) to $1.18 without cache (-97%) and $0.99 with `--cache` (-97%; the computed two-candidate figure was $0.88). By component, the K = 6 row without cache is: judging $0.711 (60%), second judge $0.177 (15%), rubric $0.187 (16%), candidates $0.105 (9%). **After the roster and effort changes, judging is where the money is, and in a cached Sol call about 80% of the cost is the 6k to 10k output tokens.**

### Does a design fit $500 for 500 rows?

Yes, under these conditions (all measured, but on three rows and a cheap roster):
- **K = 4 fits without any change:** $0.80 per row, $398 for 500 rows (`--cache`: $341).
- **K = 5 fits at the margin without cache** ($492); with `--cache` $415.
- **K = 6 fits only with `--cache`**, and just: $493 (computed from measured parts); without it $590 does not fit.
- K = 7 and 8 do not fit, with or without the cache ($699 / $582 and $846 / $708).

Two warnings apply to every row of the table. (1) The roster is mostly cheap models whose single-judge scores are 10 to 85 graded (section 2); they are cheap because they are weak, and pass rates near 0 will not rank frontier models. The K = 6 to 8 rows add sol low, sol medium and kimi low. (2) With a stronger roster the second judge dominates (sensitivity above) and K = 6 no longer fits $500 even with the cache ($1.64 per row, $820). All scores behind the roster comments are Times-rendered (section 2b for the Arial spot check, which gives lower scores).

What has to give if a stronger roster is wanted at 500 rows for $500: at about $1 per row the budget buys one rubric ($0.19), six cheap-to-medium candidates, six cached Sol judge calls ($0.125 for the first, $0.078 for the others) and a second judge on about a tenth of the candidates. More candidates per row, a second judge on every pass, or frontier models (Opus at $0.54 per candidate at high effort, Astra at $1.04, Fable at $1.83) each break the budget on their own. What is left to attack is the judge's 6k to 10k output tokens, which are 80% of a cached call; levers for that are not yet measured and are listed below.

## 6. Still unmeasured, and the smallest experiment for each

1. **Cache with concurrency.** `judge.py --cache` is measured with one worker (rows in sequence, 12 of 12 reuse calls hit). With several workers on one row the first call must finish writing before the others start, or they all pay the write; not tested. Smallest: 6 candidates of one row with 3 workers, about $0.6.
2. **Kimi k3.1 pro as the second flaw judge.** Never run as a judge (not in the first run); its cost per call and its agreement with Sol and Opus are unknown. Smallest: 3 flaw calls on the three candidates of section 1d, about $0.5, plus the existing Sol and Opus reports for those candidates.
3. **Second-judge cost on the passes** was priced with the first run's Opus mean ($0.295); Opus content-filtered 16 of 56 candidates, so its effective cost per usable verdict is higher. Unmeasured with caching.
4. **Judge output tokens.** 6.4k per call at $10 per M is the biggest line after caching. Not measured: a shorter report (fewer transcript fields), and batch pricing (`openai/gpt-6.1-sol:batch` is listed at half the price; latency and rate limits untested). Smallest experiment: one batch of 6 calls.
5. **Rubric without questions, and pass 1.** The rubric figures above include the questions; pass 1 was not run. Smallest: one Sonnet low call with the questions section removed from the schema and prompt (about $0.1), and one pass-1 call on a full paper (about $0.1).
6. **Whether a Sonnet rubric ranks candidates like the Fable rubric.** Item coverage is measured (section 4); the effect on scores is not. Smallest: judge the 11 reins_clear Sol/Kimi candidates already generated with the Sonnet rubric and compare ranks and passes with the Fable rubric (about $1.3 at $0.12 per call), plus the published-figure check of the rubric (one judge call).
7. **Quality retained at medium and low effort with real power.** 2 samples per cell, 3 rows, a judge that flips pass/fail on identical repeats (2 of 3 candidates). Smallest: 10 identical Sol judge repeats on one fixed candidate (about $1) to get the noise floor, then 5 samples per cell for Sol and Kimi at low (about $1.5 to generate, $4 to judge).
8. **Kimi at medium effort, and Sonnet/Luna/Haiku/DeepSeek/Qwen at high effort.** Not run (budget). Needed to say how much effort costs those models.
9. **Retry rate of API-written rubrics** (the harness regenerates a rubric that fails checks): 1 reference error in 4 rubrics here; needs about 10 rubrics to estimate.
10. **First-run spend of about $46 that was never logged** cannot be recovered; from now on the ledger plus `reconcile` closes the gap for every request that reaches the first stream chunk.
