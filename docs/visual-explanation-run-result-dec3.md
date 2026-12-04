# Visual-explanation run result (2026-12-03)

Status: complete. 876 of 876 judge calls saved, 438 drawings scored, protocol hash unchanged since prepare.

Gate: prompt v1 failed (strict 3/4: atlas tied; supporting 1/2: h3k18 inverted; mean margin 0.146, needs 0.15). One revision recorded in prompt_revision.json (v2). v2 passed: strict 4/4, supporting 1/2, mean margin 0.250. The revision was informed by the v1 results, so the pass is calibration, not independent validation. No threshold or pair changed.

Reruns: the runner stops at the first failed call. Failures were rerun as fresh calls with the failed attempt preserved. Kinds: judge omitted a required descriptive flag (relevant or uncertain), one malformed JSON reply, one provider overload (retry-after honoured). No rating was edited. harness/visual_explain_supervisor.py automates only these reruns, bounded, and stops on any other failure or a quota block.

Mean visual explanation (all available drawings, 0 to 1): original 0.881, Fable 0.778 (n 44), Sol 6.2 0.752, Astra 0.734, Sol 6.1 0.733, Opus 0.719 (n 45), Luna 0.638, Haiku 0.636, Sonnet 0.607 (n 49).

Combined (matched 42, equal weights): Fable 85.4, Sol 6.2 82.6, Astra 82.4, Sol 6.1 80.6, Opus 78.1, Haiku 77.2, Sonnet 68.4, Luna 64.9. First place across declared views: Fable in all but the all-50 failures-score-0 view (Sol 6.2). Weight grid first-place share: Fable 97%. Bootstrap over tasks first-place share: Fable 99.95%. The spread covers task sampling only, not judge error.

Limits: one judge family that also judges its own family's drawings; estimated inventories; some pilot figures were calibration examples; visual explanation is correlated with facts kept by design (anti-sparse clause).
