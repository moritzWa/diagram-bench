# 50-row pilot leaderboard

Existing reports only. Rank by mean unweighted minor+major broad incidents on the same42 successfully rendered rows. Not an overall quality score. Two broad passes averaged; focused findings excluded.

## Matched42 ranking

| Rank | Model | Minor/image | Major/image | Total/image |
|---|---|---:|---:|---:|
| 1 | Claude Haiku 5.5 | 2.10 | 0.27 | 2.37 |
| 2 | Claude Fable 5.2 | 2.60 | 0.05 | 2.64 |
| 3 | GPT-6.2 Astra | 3.05 | 0.21 | 3.26 |
| 4 | GPT-6.2 Sol | 4.70 | 0.43 | 5.13 |
| 5 | GPT-6.1 Sol | 4.60 | 0.80 | 5.39 |
| 6 | Claude Opus 5.5 | 6.12 | 0.83 | 6.95 |
| 7 | Claude Sonnet 5.5 | 5.98 | 1.23 | 7.20 |
| 8 | GPT-6 Luna | 14.15 | 3.62 | 17.77 |
| Baseline | Published original | 7.51 | 0.27 | 7.79 |

## Full50 output accounting and valid-render means

| Model | Valid renders | Refusals | Invalid SVG | Minor/image | Major/image |
|---|---:|---:|---:|---:|---:|
| Claude Haiku 5.5 | 50/50 | 0 | 0 | 2.15 | 0.29 |
| Claude Fable 5.2 | 44/50 | 6 | 0 | 2.56 | 0.05 |
| GPT-6.2 Astra | 50/50 | 0 | 0 | 2.96 | 0.18 |
| GPT-6.2 Sol | 50/50 | 0 | 0 | 4.66 | 0.38 |
| GPT-6.1 Sol | 50/50 | 0 | 0 | 4.43 | 0.74 |
| Claude Opus 5.5 | 45/50 | 4 | 1 | 6.41 | 0.87 |
| Claude Sonnet 5.5 | 49/50 | 0 | 1 | 5.66 | 1.14 |
| GPT-6 Luna | 50/50 | 0 | 0 | 13.97 | 3.62 |
| Published original | 50/50 | 0 | 0 | 7.31 | 0.35 |

## Both broad passes: matched42 mean counting estimates

Each cell is minor/major incidents or estimated labels/connectors per image.

| Model | Pass1 minor/major | Pass2 minor/major | Pass1 labels/connectors | Pass2 labels/connectors |
|---|---:|---:|---:|---:|
| Claude Haiku 5.5 | 2.14/0.24 | 2.05/0.31 | 45.93/20.00 | 45.90/20.12 |
| Claude Fable 5.2 | 2.40/0.05 | 2.79/0.05 | 66.60/27.19 | 67.26/27.26 |
| GPT-6.2 Astra | 3.00/0.26 | 3.10/0.17 | 50.79/16.52 | 50.69/16.62 |
| GPT-6.2 Sol | 4.88/0.36 | 4.52/0.50 | 60.76/23.02 | 60.57/23.10 |
| GPT-6.1 Sol | 4.62/0.74 | 4.57/0.86 | 57.45/19.29 | 56.55/19.26 |
| Claude Opus 5.5 | 6.07/0.79 | 6.17/0.88 | 49.88/17.71 | 49.93/17.64 |
| Claude Sonnet 5.5 | 6.00/1.21 | 5.95/1.24 | 35.71/14.29 | 35.74/14.21 |
| GPT-6 Luna | 13.74/3.95 | 14.57/3.29 | 57.24/20.24 | 58.02/20.38 |
| Published original | 7.71/0.33 | 7.31/0.21 | 57.38/32.07 | 57.02/31.69 |

## Matched42 estimated affected-item percentages

Each affected label/connector counted once at its highest severity in each pass. Average affected counts divided by average estimated inventories, then macro-average over images with nonzero inventories. Connector-rate n is41 for Fable, Astra, both Sol models and Sonnet;42 for others.

| Model | Labels minor/major % | Connectors minor/major % |
|---|---:|---:|
| Claude Haiku 5.5 | 3.32/1.21 | 9.80/1.27 |
| Claude Fable 5.2 | 2.42/0.14 | 9.42/0.11 |
| GPT-6.2 Astra | 3.24/0.53 | 14.72/1.01 |
| GPT-6.2 Sol | 4.65/0.90 | 17.47/1.94 |
| GPT-6.1 Sol | 5.05/1.73 | 17.30/4.75 |
| Claude Opus 5.5 | 8.56/2.01 | 23.36/4.87 |
| Claude Sonnet 5.5 | 11.82/4.01 | 25.76/8.55 |
| GPT-6 Luna | 16.04/6.55 | 31.54/17.48 |
| Published original | 13.07/0.72 | 11.63/0.78 |

## Separate focused results: all valid pilot images

Raw supplemental finding totals, not counts of unique additional incidents.

| Model | Minor | Major | Uncertain | Audited open-head entries |
|---|---:|---:|---:|---:|
| Claude Haiku 5.5 | 1 | 0 | 0 | 16 |
| Claude Fable 5.2 | 1 | 0 | 0 | 4 |
| GPT-6.2 Astra | 2 | 0 | 1 | 24 |
| GPT-6.2 Sol | 3 | 0 | 0 | 5 |
| GPT-6.1 Sol | 15 | 1 | 1 | 110 |
| Claude Opus 5.5 | 5 | 0 | 1 | 51 |
| Claude Sonnet 5.5 | 7 | 2 | 0 | 0 |
| GPT-6 Luna | 17 | 2 | 0 | 18 |
| Published original | 0 | 0 | 0 | 168 |

## Caveats

- The raw availability intersection has44 IDs, but two invalid SVG rows are removed for the42-ID conditional successful-render comparison. Refusals and invalid outputs are separate outcomes, not zero-defect rows.
- No severity weights or combined content/visual score selected. An equal incident-count ordering favors Haiku; Fable has fewer major incidents and lower estimated affected-item rates.
- Affected rates use uncertain denominators. Across all440 submitted images label estimates differed on125 images, connector estimates on42, severity-count vectors on222.
- Across both broad passes,523/5659 incidents were uncertain (9.2%);738 clarity observations remain unscored.
- Focused outputs contain51 minor and5 major findings.51/56 overlap broad findings at bbox IoU>=0.5, only duplicate candidates. Do not add to broad totals.396 head-audit entries include five nonstandard connector IDs;12 are marked defective. Many focused findings concern filled heads despite no open-head entries, so this is not a clean open-head defect-rate estimate.
- One judge, including judging its own model family, no human-calibrated accuracy or significance intervals. Some pilot images participated in calibration.
- Published originals are content-rich baselines, not flawless gold. Lower defect counts do not measure content retention, explanatory power, completeness or overall superiority.
- No new evaluations, repair passes, full422 run or paid calls performed for this report.


## Detailed criterion/severity grouping

# Broad defect families: 42 matched successful-render rows

**Post-hoc text grouping, not judge-issued criterion ratings.** Each cell is mean incidents per image. Raw counts are divided by 84 (42 rows times two broad passes). Lower counts do not measure content completeness or explanatory quality.

## Mean incidents by family

Each cell is **minor / major**. Source-summary model order, not rank.

| Model | Text | Clip/spill | Connectors | Clearance | Construction | Stray | Label gaps | Other/mixed | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| original | 2.345 / 0.107 | 0.214 / 0.000 | 1.464 / 0.167 | 3.369 / 0.000 | 0.024 / 0.000 | 0.083 / 0.000 | 0.000 / 0.000 | 0.012 / 0.000 | 7.512 / 0.274 |
| openai__gpt-6.1-sol | 1.369 / 0.131 | 0.250 / 0.024 | 0.786 / 0.643 | 0.976 / 0.000 | 1.048 / 0.000 | 0.048 / 0.000 | 0.095 / 0.000 | 0.024 / 0.000 | 4.595 / 0.798 |
| openai__gpt-6.2-astra | 0.488 / 0.083 | 0.119 / 0.000 | 0.321 / 0.083 | 0.452 / 0.000 | 1.655 / 0.048 | 0.012 / 0.000 | 0.000 / 0.000 | 0.000 / 0.000 | 3.048 / 0.214 |
| openai__gpt-6.2-sol | 1.024 / 0.048 | 0.393 / 0.024 | 0.333 / 0.345 | 0.857 / 0.012 | 1.929 / 0.000 | 0.060 / 0.000 | 0.083 / 0.000 | 0.024 / 0.000 | 4.702 / 0.429 |
| openai__gpt-6-luna | 5.190 / 1.119 | 1.619 / 0.440 | 2.310 / 1.762 | 2.357 / 0.060 | 2.321 / 0.167 | 0.119 / 0.012 | 0.000 / 0.000 | 0.238 / 0.060 | 14.155 / 3.619 |
| anthropic__claude-fable-5-2 | 0.321 / 0.000 | 0.083 / 0.000 | 0.464 / 0.048 | 1.036 / 0.000 | 0.655 / 0.000 | 0.036 / 0.000 | 0.000 / 0.000 | 0.000 / 0.000 | 2.595 / 0.048 |
| anthropic__claude-opus-5-5 | 2.488 / 0.345 | 0.405 / 0.036 | 0.786 / 0.417 | 1.000 / 0.000 | 1.321 / 0.036 | 0.036 / 0.000 | 0.012 / 0.000 | 0.071 / 0.000 | 6.119 / 0.833 |
| anthropic__claude-sonnet-5-5 | 2.060 / 0.286 | 0.357 / 0.036 | 1.071 / 0.738 | 1.190 / 0.000 | 1.143 / 0.119 | 0.095 / 0.048 | 0.000 / 0.000 | 0.060 / 0.000 | 5.976 / 1.226 |
| anthropic__claude-haiku-5-5 | 0.083 / 0.000 | 0.048 / 0.012 | 0.881 / 0.214 | 0.714 / 0.000 | 0.369 / 0.048 | 0.000 / 0.000 | 0.000 / 0.000 | 0.000 / 0.000 | 2.095 / 0.274 |

Cells are rounded independently. Exact raw counts and means are in the JSON.

## Exact raw severity matrices

### Minor

| Model | Text | Clip/spill | Connectors | Clearance | Construction | Stray | Label gaps | Other/mixed | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| original | 197 | 18 | 123 | 283 | 2 | 7 | 0 | 1 | 631 |
| openai__gpt-6.1-sol | 115 | 21 | 66 | 82 | 88 | 4 | 8 | 2 | 386 |
| openai__gpt-6.2-astra | 41 | 10 | 27 | 38 | 139 | 1 | 0 | 0 | 256 |
| openai__gpt-6.2-sol | 86 | 33 | 28 | 72 | 162 | 5 | 7 | 2 | 395 |
| openai__gpt-6-luna | 436 | 136 | 194 | 198 | 195 | 10 | 0 | 20 | 1189 |
| anthropic__claude-fable-5-2 | 27 | 7 | 39 | 87 | 55 | 3 | 0 | 0 | 218 |
| anthropic__claude-opus-5-5 | 209 | 34 | 66 | 84 | 111 | 3 | 1 | 6 | 514 |
| anthropic__claude-sonnet-5-5 | 173 | 30 | 90 | 100 | 96 | 8 | 0 | 5 | 502 |
| anthropic__claude-haiku-5-5 | 7 | 4 | 74 | 60 | 31 | 0 | 0 | 0 | 176 |

### Major

| Model | Text | Clip/spill | Connectors | Clearance | Construction | Stray | Label gaps | Other/mixed | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| original | 9 | 0 | 14 | 0 | 0 | 0 | 0 | 0 | 23 |
| openai__gpt-6.1-sol | 11 | 2 | 54 | 0 | 0 | 0 | 0 | 0 | 67 |
| openai__gpt-6.2-astra | 7 | 0 | 7 | 0 | 4 | 0 | 0 | 0 | 18 |
| openai__gpt-6.2-sol | 4 | 2 | 29 | 1 | 0 | 0 | 0 | 0 | 36 |
| openai__gpt-6-luna | 94 | 37 | 148 | 5 | 14 | 1 | 0 | 5 | 304 |
| anthropic__claude-fable-5-2 | 0 | 0 | 4 | 0 | 0 | 0 | 0 | 0 | 4 |
| anthropic__claude-opus-5-5 | 29 | 3 | 35 | 0 | 3 | 0 | 0 | 0 | 70 |
| anthropic__claude-sonnet-5-5 | 24 | 3 | 62 | 0 | 10 | 4 | 0 | 0 | 103 |
| anthropic__claude-haiku-5-5 | 0 | 1 | 18 | 0 | 4 | 0 | 0 | 0 | 23 |

## Rules and mixed matches

Normalize by lowercasing, replacing every run of non-ASCII-alphanumeric characters with one space, then stripping whitespace. Apply Python re.search without flags. First match wins. No match goes to other/mixed. The exact normalization expression and regexes are also in the JSON.

1. **Excessive inline-label gaps**: `cutout|inline.*gap|gap.*(?:inline|label)|(?:excessive|oversized|overlong|large|wide).*gap`
2. **Stray/extra marks**: `stray|extra|duplicat|orphan.*(?:mark|glyph)|isolated.*(?:mark|glyph)`
3. **Clipping/spill**: `clip|spill|crop|overflow|cut off`
4. **Clearance/padding**: `clearance|padding|cramp|crowd|tight|near touch|near contact|box overlap|shape overlap|box.*touch|container.*touch`
5. **Arrowhead/shaft construction**: `construction|shaft.*head|head.*shaft|side entr|side join|head.*join|join.*head|bend.*head|head.*bend|inconsistent|consistency|missing.*(?:head|shaft)|(?:head|shaft).*missing`
6. **Text/legibility**: `text|legib|readab|contrast|font|letter|glyph|typograph|label.*(?:overlap|cross|intersect|interfer|occlu|obscur|collision)|(?:overlap|cross|intersect|interfer|occlu|obscur|collision).*label`
7. **Connector routing/attachment/visibility**: `connector|arrow|head|shaft|endpoint|attachment|junction|routing|source|target|termination|disconn|branch|stub|direction|route|line.*(?:visib|occlu|overlap|cross|interfer)|(?:visib|occlu).*line`

The 42-row cohort has 893 distinct kind strings and 4915 raw incidents. All available broad reports have 997 distinct kinds. The JSON preserves each exact kind, normalized string, bucket, every matched tag, cohort frequency and all-available frequency.

2459 cohort incidents (367 kinds) match multiple rules. They count once under the first rule. Other/mixed has 41 unmatched incidents. Mixed lexical matches with a priority winner are not moved there.

## Ten most common other/mixed types

Counts pool models and both broad passes in the 42-row cohort. Ties sort by exact kind.

| Exact kind | Raw incidents |
|---|---:|
| unattached inhibitory stem | 6 |
| annotation/border interference | 2 |
| legend / annotation overlap | 2 |
| legend symbol / border interference | 2 |
| legend symbol/border overlap | 2 |
| overlapping inhibition terminals | 2 |
| ambiguous line continuation | 1 |
| ambiguous shared line | 1 |
| annotation interference | 1 |
| annotation overlap | 1 |

## Reconciliation and limits

All nine model/baseline totals match the minor and major incident means in common_row_summary.json, successful_render_common_rows.models (tolerance 1e-12). All 756 broad reports cover exactly 42 IDs per candidate and two passes per ID. All 4915 incidents have exactly one bucket. The JSON includes source report hashes and job/defect assignments.

- These are deterministic post-hoc groups of freeform defect.kind strings, not standardized criterion ratings emitted by the judge.
- Only kind is used for grouping. No pixels, evidence, affected IDs, model identity or new judgments affect the bucket.
- A string can match several regexes. Its first match wins; all matching tags are retained. Multiple lexical matches do not prove multiple distinct flaws.
- Priority puts cutouts before clearance, stray marks before construction, clipping before text, clearance before text, and construction before generic connector words. Head/text clearance goes to clearance; clipped arrowhead goes to clipping.
- Broad lexical rules can misgroup ambiguous descriptions. Unmatched kinds remain other/mixed; no manual semantic rescue was applied.
- Raw minor/major and uncertainty are unchanged. Uncertain incidents are included, not filtered or downweighted. Findings without affected IDs remain incidents, not affected-item rates.
- Each raw broad incident counts exactly once per pass. Two passes are averaged, not deduplicated across passes. A grouped finding with multiple affected IDs still counts once.
- Focused checks and clarity_observations are excluded. Organization and visual-explanatory power are not rated.
- The 42-ID comparison is conditional on successful rendering. Refusal and invalid-render penalties are not included.

Unassigned and uncertain incidents are retained as subsets per model, family and severity in the JSON.

Sensitivity: on the matched42 data, Fable overtakes Haiku if a major incident is valued at more than2.210526 times a minor one. This illustrates sensitivity only; no such severity weighting is adopted.
