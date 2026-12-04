# Human-anchored visual explanation calibration v2

This calibrates the evaluator, not the generator. The two comparisons Moritz
criticized (BAFF and spacecraft architecture) are training anchors, not held-out
evaluation cases. Their supplied preference must not be reported as a successful
prediction. The remaining eight pairs are held out from those explicit examples.

Use the four dimensions and 0..4 scale from v1, with these clarifications:

- A **3** means the central explanatory work is visibly done. A missing central
  mechanism is a **2 or below**, not a minor footnote on a 3. Report a boolean
  `central_gap` for every dimension. A true central_gap and score >=3 is invalid.
- On representation, identify what the domain-specific geometry actually
  explains. A few illustrative icons above a mainly verbal flowchart do not make
  the central mechanism graphical. Compare the information conveyed by the
  picture with a hypothetical version using identical generic boxes, keeping the
  labels and arrows. If little is lost for a physical/biological mechanism, the
  mechanism itself has mostly been named, not depicted. That is limited or partial
  representation. For an abstract system or circuit, topology and boundaries may
  themselves be the correct domain representation. Do not demand decorative art.
- On explanatory economy, an orderly reading sequence is not enough for a 3.
  Ask whether the central explanation comes from visible structure or from reading
  prose within otherwise generic cards. A clean specification sheet remains a
  specification sheet.
- Do not lower scores just because an image resembles a nonpreferred example.
  Name the same observable shortcoming in the actual target before penalizing it.
  Conversely, do not prefer a publication-like style. Color quantity, aesthetic
  polish, and absolute detail count remain irrelevant.
- The human anchors establish a qualitative distinction, NOT a numeric target.
  Do not invent a total score or copy particular colors/layouts as requirements.

The first FOUR attached images are calibration examples, not target images:

1. Anchor 1, stronger: the BAFF drawing explains receptor context with membrane
   boundaries, receptor forms, a cleavage depiction, and downstream spatial
   organization. These graphical choices carry biological meaning.
2. Anchor 1, weaker: the other BAFF drawing has useful ligand symbols and arrows,
   but mainly puts receptor/pathway names and descriptions in colored cards. The
   human specifically judged its representation substantially weaker. Listing the
   same facts or drawing a few ligand icons does not close that gap. Do not infer
   that its factual accuracy is worse; that is a separate test.
3. Anchor 2, stronger: the spacecraft architecture drawing uses compact topology,
   component groupings and visible delay/output treatments to expose the system.
4. Anchor 2, weaker: its counterpart adds much prose inside generic outlined
   panels. The human preferred the direct visual explanation of the first. The
   reason is not simply the first drawing's larger palette.

The FINAL TWO images are the anonymous TARGETS A then B. Assess only those two
in the JSON output. Use the supplied target scope, not the facts in the examples.
Return the same object as v1 but version="visual-explanation-v2" and include
`central_gap`: true|false in EVERY dimension entry. Keep evidence and a specific
gap for every score below 4. An example can have strengths and weaknesses; no
image is declared a perfect solution. Never force a winner.
