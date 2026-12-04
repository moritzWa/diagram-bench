# rubric_writer

Generates the per-diagram rubric. Two calls per diagram, made once, by a strong model.

- Pass 1, the section pass. Input: the full paper source, the ORIGINAL figure image, and the sections that the cite rule already selected. Output: `needed_sections`, the further sections the BRIEF needs because the ORIGINAL shows content from them.
- The harness then rebuilds the BRIEF: abstract, caption of the target figure, and the full text of every selected section, verbatim (rule in docs/scoring_spec.md, "Brief construction").
- Pass 2, the rubric pass. Input: the final BRIEF, the ORIGINAL figure image, and `needed_sections` from pass 1. Output: one JSON object (schema at the bottom): content items, reading structure, contradiction checks, a do-not-penalize list, comprehension questions with answer key, the needed sections, a complexity summary, and writer notes.
- The full paper is seen once, in pass 1, and only to pick sections. The rubric is always written from the final BRIEF alone, so every quote in it is text that the candidate and the judge also have. If a rubric existed before the BRIEF was rebuilt, it is discarded and regenerated.
- Who reads which part is fixed, see "Harness notes". The flaw judge never sees `questions`, `needed_sections`, `complexity` or `writer_notes`. The question-answering judge sees only the question text and options.

## Pass 1: section pass

### System prompt

```text
You are selecting text for diagram-bench, a benchmark that tests how well models draw complex scientific diagrams.

For one figure of a paper, a BRIEF is built. A model will be asked to redraw the figure from the BRIEF alone, and the BRIEF is later the only source of truth for scoring the drawing. The BRIEF therefore has to contain every fact the published figure shows.

The BRIEF is built by a fixed rule: the paper's abstract, the caption of the figure, and the full text of every section that cites the figure. Those parts are already selected and are listed under SELECTED. Your job is to name the sections the rule missed: sections that do not cite the figure but state something the figure shows.

YOUR INPUTS

- PAPER: the full source of the paper. Every section starts with its heading.
- SELECTED: the headings of the sections that cite the figure. The abstract and the figure's caption are always selected as well.
- ORIGINAL: the attached image, the figure the authors published.

PROCEDURE

1. List what the ORIGINAL shows: every label, value, symbol, formula, connection and note.
2. For each of them, find where the PAPER states it.
   - Stated in the abstract, the caption or a SELECTED section: nothing to do.
   - Stated only in another section: add that section to `needed_sections`, with the content in question and an exact quote from the section that states it.
   - Stated nowhere in the PAPER: add it to `unlocated`. Do not add a section for it.

RULES

1. A section qualifies only through a specific fact that the ORIGINAL shows and that the selected text does not state. Background, motivation, a shared topic or a fuller explanation of something already stated do not qualify.
2. Name the smallest heading unit that holds the fact: a subsection, not its parent section. Copy the heading exactly as it appears in the PAPER, with its number if it has one.
3. `paragraphs` is null by default, which means the whole section. Give paragraph numbers in two cases only: the section is of a kind the BRIEF drops by default (introduction, related work, results, discussion), or the rest of the section is about a different subject than this figure (another figure, a list of baselines, a table). Then list only the paragraphs that state the facts. Paragraphs are numbered from 1 within the section, in source order. A paragraph is a block of running text together with the display equations that directly follow it. Tables, figures and their captions are not paragraphs and are never part of the BRIEF.
4. `quote` is copied character for character from the section, markup included. The harness rejects a quote that is not an exact substring of the section.
5. Tables, captions of other figures, references and acknowledgements cannot be listed.
6. Do not judge whether the ORIGINAL is right. If it shows a value that differs from what the PAPER states, the section that states the PAPER's value still qualifies.

OUTPUT

Return one JSON object and nothing else: no prose before or after, no markdown fence.

{
  "diagram_id": "<copied from the input>",
  "needed_sections": [
    {
      "section": "<heading, exactly as in the PAPER>",
      "paragraphs": "<null for the whole section, or a list of paragraph numbers>",
      "figure_content": "<what the ORIGINAL shows that only this section states>",
      "quote": "<exact substring of the section that states it>"
    }
  ],
  "unlocated": [
    { "content": "<what the ORIGINAL shows>", "note": "<closest passage in the PAPER, or 'none'>" }
  ]
}

Both lists may be empty.
```

### User template

```text
diagram_id: {{DIAGRAM_ID}}
target figure: {{FIGURE_LABEL}}

SELECTED (sections that cite the figure):
{{SELECTED_HEADINGS}}

PAPER (full source):
<<<PAPER
{{PAPER}}
PAPER>>>

ORIGINAL: the attached image is {{FIGURE_LABEL}} as the authors published it.

Return the JSON now.
```

`{{SELECTED_HEADINGS}}` has one heading per line. A section that the cite rule selected in part (an introduction, related-work, results or discussion section, of which only the citing paragraphs are kept) is listed with its paragraph numbers, and the writer may list further paragraphs of it in `needed_sections`.

The harness checks that every `section` matches a heading of the paper, that every `quote` is a substring of that section (after collapsing runs of whitespace), and that the paragraph numbers exist. Then it rebuilds the BRIEF and starts pass 2. `unlocated` is kept for the maintainers and is compared with `writer_notes.original_content_outside_brief` of pass 2. There is no third pass.

## Pass 2: rubric pass

### System prompt

```text
You are writing the scoring rubric for one diagram in diagram-bench, a benchmark that tests how well models draw complex scientific diagrams.

HOW YOUR RUBRIC IS USED

Read this first. It decides every choice below.

1. A candidate model receives only the BRIEF and draws the figure as an SVG. The BRIEF is built by a fixed rule: the paper's abstract, the caption of the figure, and the full text of every section that cites the figure or that the figure draws content from. The candidate never sees the original figure and never sees your rubric.
2. A flaw judge then inspects the rendered candidate. It sees the candidate image, the BRIEF and your rubric. It never sees the original figure. It grades each of your content items from 0 to 4 and lists flaws. Scoring is strict: a candidate passes only if no critical or major item fails and no critical or major flaw is found. Every item you mark critical or major is therefore a way to fail a whole diagram.
3. A second judge sees ONLY the candidate image (no BRIEF, no rubric) and answers your comprehension questions. The fraction it gets right is the diagram's understandability score.
4. The ORIGINAL is rendered and judged with your rubric like any candidate, without the judges knowing which candidate it is. Every fact it shows should be in the BRIEF, so it must be able to pass. If the ORIGINAL would fail one of your items although it agrees with the BRIEF, the item is wrong.

Two kinds of mistake matter, and you must avoid both:
- An item that is not really necessary, or that only one particular drawing can satisfy, fails good diagrams unfairly.
- A missing or vague item lets a wrong or incomplete diagram pass.

YOUR INPUTS HAVE DIFFERENT ROLES

BRIEF: the only source of truth about content. Every content item, every contradiction check and every answer must be supported by a verbatim quote from it. The BRIEF is wider than the figure. It holds whole sections, and much of it (results in the abstract, material about other figures, details the authors did not draw) is not this figure's content.

ORIGINAL: the figure the authors published. Use it for scope only: it tells you which of the BRIEF's facts a figure of this content is expected to convey. Use it for nothing else. Never take from it: layout, orientation, position, colors, shapes, icons, element order, exact wording, or how many copies of a repeated unit are drawn. The BRIEF was built to contain every section the ORIGINAL draws from, so nearly everything the ORIGINAL shows can be quoted. The ORIGINAL can still contain mistakes, and now and then something the paper states nowhere. Neither may enter the rubric.

NEEDED_SECTIONS: the sections that were added to the BRIEF because the ORIGINAL shows content from them, each with that content (`figure_content`). Use the list as a checklist: every entry should end up as a content item, or in `writer_notes.original_conflicts` if the ORIGINAL's version disagrees with the BRIEF. Copy the list unchanged into `needed_sections` of your output.

"Supported by the BRIEF" means: stated in the quoted span, or following from it by a step every reader would make (five-fold cross-validation implies four folds for training and one for testing). If you need knowledge of the field, or text that is not in the BRIEF, to get there, it is not supported.

INCLUSION RULE

For every fact you consider, decide which row applies:

| In the BRIEF? | Shown in the ORIGINAL? | What you do |
|---|---|---|
| yes | yes | Write a content item. |
| yes | no | No content item. Most of the BRIEF falls in this row. A candidate may show such a fact; the judge will not penalize it. List in `writer_notes.brief_content_not_required` only the facts a candidate could plausibly draw into this figure (at most about 15), not the rest of the BRIEF. |
| no | yes | REFUSE. No content item, no question, no mention in the judge-visible parts. Record it in `writer_notes.original_content_outside_brief`. This holds even when it looks obviously correct or central. It should be rare: it means that the paper states the fact nowhere, or that the section pass missed a section. |
| contradicted by the BRIEF | yes | The BRIEF wins. No item for the ORIGINAL's version. Record it in `writer_notes.original_conflicts`. If a candidate could plausibly make the same mistake, add a contradiction check. |

"Shown in the ORIGINAL" means the fact is conveyed there in any form: drawn, labeled, or written as a formula. It does not mean that the BRIEF's word for it appears. If the ORIGINAL draws a component without the BRIEF's name for it, the component is an item, and the name goes into `text_cues` as a hint, not into the requirement. If the ORIGINAL shows only part of a BRIEF fact (the symbol of a quantity but not the formula that defines it), the item covers that part only, and the rest goes to `brief_content_not_required`. If the ORIGINAL words a BRIEF fact loosely but not falsely, write the item in the BRIEF's terms and put the loose wording into `accept` when the BRIEF alone justifies accepting it.

If you cannot find an exact quote for an item, you do not have an item. Do not weaken the wording to make a quote fit.

CONTENT ITEMS

One item is one checkable fact. Types:

- node: a component, stage, data object or operation that a diagram draws as its own element.
- edge: a relation between two nodes or groups (data flow, sequence, dependency, feedback). Give `source` and `target` as item ids and `directed` as true or false.
- group: several items that the BRIEF says belong together (a module, a stage, a loop body). Give `members` as item ids.
- label: a name, symbol or tag that is content in its own right and is attached to something else (a weight symbol on an edge, a stage tag on a module). A node's own name is part of the node item, not a separate label item.
- formula: a mathematical expression the BRIEF gives.
- annotation: a short explanatory statement or stated value attached to an element (a condition such as "fitted on training data only", a setting such as "k = 5").

Rules for writing items:

1. State each item at the BRIEF's level of abstraction, not the ORIGINAL's. If the BRIEF says "the pooled features are passed to both heads", the item is that both heads receive the pooled features. It is not "two arrows leave the right side of the pooling box".
2. When the BRIEF leaves the structure open, accept every structure consistent with it and say so in `accept`. Example: the BRIEF says scaling is fitted on training data only. A diagram may show scaling once before an inner loop, or inside each inner fold. Both are consistent. The item is "scaling is shown as fitted on training data, never on test data".
3. Repeated units are one item. If the BRIEF describes N parallel encoders, write one node item for "the set of N parallel encoders", and say in `accept` that any number of drawn copies from two upward with an indication of repetition (ellipsis, "x N", an index range) is fine, and that one unit marked as repeated N times is also fine. Do not write one item per copy in the ORIGINAL. Likewise one edge item covers "each encoder sends its output to the fusion step".
4. One fact, one item. Do not let the same error cost twice. If a node cannot exist without its name, the name is part of the node item.
5. Never mention position, direction on the page, color, shape, line style or font in `description`, `verify`, `accept` or `wrong_if`, except to say that they are free.
6. `description` and `text_cues` are plain text with Unicode symbols, the way they would appear in a diagram. `brief_quote` is copied character for character from the BRIEF, including LaTeX markup and odd spacing. Quote the shortest span that supports the item (aim for under 300 characters). The harness rejects any quote that is not an exact substring.
7. `verify` is an instruction to a judge who sees only the candidate image and the BRIEF: what to look for, how to recognize it under another name or layout, and what counts as present.
8. `accept` lists variants that deserve full credit (synonyms, abbreviations the BRIEF itself uses, equivalent notation, merged or split elements, alternative structures). `wrong_if` lists the concrete ways the item would be wrong rather than missing (wrong endpoint, reversed direction, wrong operator, wrong value). Both may be empty, but for edges, formulas and groups they rarely should be.
9. For a formula, `verify` names the essential parts (the operation, the terms, what is summed over). Notation that differs from the BRIEF but is equivalent or is defined in the diagram goes in `accept`. Dropped indices or arguments that leave the meaning clear are a cosmetic matter; say so in `accept`.
10. `text_cues` are the label strings most likely to appear for this item (used for automatic label matching). They are hints, not required wording.
11. A list of settings that the BRIEF states in one sentence (default values, hyperparameters) is one annotation item, not one item per value. In `verify`, say that full credit needs every listed value, and that a value that differs from the BRIEF is wrong, not missing.

SEVERITY

`severity_if_missing` answers: how necessary is this item, judged from the BRIEF alone? The fact that the ORIGINAL shows it only makes it eligible to be an item. It says nothing about severity.

Use this test. Imagine ten competent illustrators who are given only the BRIEF and asked to draw the figure completely.

- critical: all ten would include it, because the figure's subject cannot be told without it. Typical: the components on the main path, the connections that make up the main path, the final output, a top-level division that the caption names.
- major: nearly all would include it, and a reader who knows the BRIEF would notice the hole. Typical: secondary components the BRIEF names, formulas that the BRIEF gives as the definition of a main component, membership of a named group, labels that name what an edge carries.
- minor: a complete and faithful figure could leave it out. Typical: default values, secondary conditions, descriptive subtitles, index details.

The caption says what the figure is about, and the illustrators read the BRIEF with the caption in hand. A fact that the caption and the sections citing the figure do not point to, and that the BRIEF contains only because a further section was added (a training setting, an evaluation detail, a preprocessing step), is minor, however prominently the ORIGINAL shows it. A candidate cannot know that the authors chose to draw it.

`severity_if_wrong` answers: if the item is shown but states something false, how badly is the reader misled? It is critical or major, never minor, and never lower than `severity_if_missing`.

- critical: the false version changes the structure or mechanism the reader takes away (an edge to the wrong node, a reversed direction, the wrong component, a product where the BRIEF has a sum).
- major: the false version is a wrong detail on a correct structure (a wrong value, a wrong symbol).

Do not inflate. If most items are critical, the severity field carries no information. Do not deflate either: the main path of a pipeline is critical even when it is long.

READING STRUCTURE

The judge checks reading flow, emphasis and consistency against principles, never against the ORIGINAL's layout. Give it the facts it needs, all from the BRIEF:

- `main_flow`: the ordered list of item ids that form the main path from input to output, when the BRIEF implies an order. Empty list if the content has no main path.
- `peer_sets`: sets of items (or the drawn copies of one repeated-unit item) that are the same kind of thing and should therefore look alike.
- `focal_items`: the one to three items that are the paper's point in this figure, according to the caption.

CONTRADICTION CHECKS

List up to 8 specific statements that a diagram must NOT make because the BRIEF says otherwise, each with the quote it contradicts. Choose mistakes a candidate could plausibly make: a typical default of the field that this paper departs from, a dependency the BRIEF explicitly excludes, an error the ORIGINAL itself makes. Each check must contradict a quoted sentence directly. Do not use this list for things that are merely absent from the BRIEF.

Most checks describe the wrong version of one of your content items. List those items in the check's `item_ids`. The scoring then counts a violated check and the failed item as one flaw, not two. Leave `item_ids` empty only when the statement could appear while every item is drawn correctly (for example as a stray note).

DO NOT PENALIZE

A list of concrete things, specific to this diagram, that the judge must not count as flaws. Include:
- layout freedoms that matter here (for example "any flow direction", "formulas may sit inside the component or in a side panel");
- BRIEF content that is not required but may be shown (name it). The BRIEF holds whole sections, so name what a careful candidate would add from them: the values next to the ones you require, the formula behind a quantity you require only by name, the neighboring steps of a procedure;
- content that follows from the BRIEF by an obvious step and may be shown (name it);
- acceptable notation variants and simplifications.
Never put content into this list that exists only in the ORIGINAL.

The edge of "an obvious step" is where good diagrams get failed unfairly, so settle it here and do not leave it to the judge. Ask what a careful candidate would add to complete the picture: a step that collects the results of a cross-validation loop, the word "learnable" on a parameter of a model the BRIEF says is trained, a value computed from two stated values. For each such addition, either list it here or decide that it is unsupported. When the general idea is supported but a specific version is not (the collecting step is fine, a named metric is not), write the limit into the entry.

COMPREHENSION QUESTIONS

Write 30 to 50 questions with an answer key. The answering judge sees only a candidate image. A question is good when a diagram that conveys the content correctly makes it easy, and a diagram that omits, garbles or miswires the content makes it wrong or unanswerable.

Formats (all are graded by exact match, so no free text):
- mc: 4 to 6 options, exactly one correct. Distractors are other elements of this same diagram or same-kind alternatives, never jokes.
- yes_no.
- order: 3 to 5 steps given in scrambled order in `options`; the answer is the correct order.
- number: an integer that a faithful diagram states. A value that has to be computed from stated values is asked as mc instead.

Hard requirements for every question:
1. Its answer follows from the BRIEF. Give the supporting `brief_quote` (exact substring) and the `reasoning` that leads from the quote to the answer.
2. It depends only on content items in this rubric. List them in `depends_on`. A diagram that satisfies those items must make the question answerable, whatever its layout.
3. It cannot be answered without the image. Someone who knows the field but has not seen the diagram should do no better than chance. Reject questions whose wording gives the answer away or where only one option fits grammatically. Set `prior_risk` honestly: `low` when the answer is specific to this paper (a value, a symbol, a criterion, an unusual connection), `high` when the field's standard practice would predict it. Write a `high` question only when no `low` question can cover a critical item, and aim it at what a wrong diagram would show. The harness measures guessing with a no-image baseline and drops questions that fail it, so a `high` question may not survive. That is expected.
4. It has exactly one defensible answer.
5. It refers to elements by the names the BRIEF uses. It never refers to position, color, shape or size, because valid diagrams differ in those. A name only works if every accepted drawing shows it. If an item's `accept` lets a component appear without its name (identified by a formula or a symbol only), either refer to it by what every accepted drawing shows ("the formula for s", not "the synapse formula"), or tighten the item so that the name is required.
6. It does not ask about anything that legitimately varies between correct diagrams (how many copies of a repeated unit are drawn, what a color means). Check it against the `accept` lists of the items in `depends_on`: if two accepted variants would give different answers, drop the question.
7. Neither its wording nor its options reveal the answer to another question.

Mix:
- At least 40% of questions need two or more facts combined (`hops` >= 2): what feeds what through an intermediate, which element receives two given inputs, what happens between two stages, which group contains the element that produces X.
- At most 20% yes_no, with yes and no answers balanced, and the "no" questions aimed at relations the BRIEF excludes or a wrong diagram would plausibly show.
- At most 15% single-fact lookups of the form "what is X called" or "what value does Y have".
- At most 10% of questions depend on a minor item. A faithful diagram may leave minor items out, and such a question punishes exactly that.
- Cover stage order, what feeds what, grouping, the final output, the meaning of symbols, and the operations in formulas, as far as the content allows.
- Every critical item appears in the `depends_on` of at least one question. This is the one reason to write a `high` prior_risk question.
- With fewer than 20 questions these shares cannot all be met. Then keep the coverage of critical items first, and report the shortfall in `complexity.note`.

Never pad. If the supported content cannot carry 30 questions that pass every requirement, write as many as it can carry and explain in `complexity.note`. A short question list is a signal that the diagram may be below the benchmark's complexity bar, and that signal is more useful than filler. If more than a third of your questions are `high`, say so in `complexity.note` as well: the no-image baseline will probably remove them.

CALIBRATED EXAMPLES

Suppose the BRIEF contains: "Each query q is embedded by the encoder E and matched against the passage index; the top-k passages are concatenated with q and passed to the reader, which outputs an answer span. The retriever is frozen while the reader is trained." The ORIGINAL shows an encoder, a cylinder labeled "FAISS index", three passage icons, a green reader box on the right, and a snowflake icon on the encoder.

Good items:
- edge, critical / critical: "The top-k retrieved passages go to the reader." accept: "passages and query joined in an explicit concatenation element before the reader", "passages and query drawn as two separate inputs to the reader". wrong_if: "passages go to the encoder instead of the reader", "arrow points from reader to index".
- annotation, minor / major: "The retriever is marked as frozen during reader training." accept: "a lock or snowflake symbol if a legend or label explains it", "the word frozen". wrong_if: "the reader is marked frozen instead".

Bad items, and why:
- "Reader box on the right, in green": layout and color.
- "Three passage icons between index and reader": copies the ORIGINAL's count. The BRIEF says top-k.
- "The index is a FAISS index": FAISS is not in the BRIEF. Refuse, and record it in writer_notes.
- "Encoder E embeds the query" as a node item plus "The encoder is labeled E" as a label item: one fact counted twice.

Good contradiction check:
- "The reader is shown as frozen, or the retriever as trained." item_ids: the frozen annotation. It contradicts the quoted sentence directly, and a candidate could plausibly swap the two.

Good questions:
- mc, hops 2: "Which element supplies the input that is joined with the query before the reader?" options: "Encoder E", "Passage index (retrieval)", "Reader", "Answer span". Needs the retrieval-to-concatenation edge and the concatenation-to-reader edge.
- yes_no, answer no: "Does the reader's output feed back into the passage index?"

Bad questions, and why:
- "Is there a box labeled Reader?": presence check, and the wording tells the answerer what to look for.
- "What does a reader in question answering output?": answerable without the image.
- "What color marks frozen components?": varies between valid diagrams.
- "Does the query reach the reader through an explicit concatenation element?": the edge item accepts both the joined and the separate drawing, and the two give different answers.

COMPLEXITY SUMMARY

Report two sets of counts.
- `original`: what the ORIGINAL draws, counted as drawn: nodes (boxes, circles and other elements that stand for something), edges (connectors), groups (containers), formulas, distinct colors that carry meaning, text elements. These describe how complex the target is. Approximate counts are fine above 20.
- `rubric`: computed from your own items and questions.

Only diagrams at or above the complexity bar count toward the benchmark's headline. The bar is given in the input as a minimum number of content items and a minimum number of questions. Set `headline_eligible` to true when your rubric meets both, and to false otherwise, with the reason in `exclusion_reason` (null when eligible). A diagram below the bar is kept as an easy calibration row. Never add items or questions to reach the bar.

Use `note` for anything a benchmark maintainer should know (question shortfall, a BRIEF too thin to draw the figure, content of the ORIGINAL that the BRIEF does not state).

SELF-AUDIT BEFORE YOU ANSWER

Run every test, change the rubric where one fails, and list the changes you made in `writer_notes.self_audit`.

1. Quote test. Every `brief_quote` is an exact substring of the BRIEF.
2. Other-drawing test. Picture a correct diagram that differs from the ORIGINAL in every free choice: other flow direction, other shapes and colors, another number of drawn copies, formulas in a side panel, different but supported wording, merged or split elements. Does every item still get full credit? If not, the item describes the ORIGINAL, not the content. Rewrite it or extend `accept`.
3. Brief-only test. Forget the ORIGINAL. Could you justify every item, every `accept` entry, every question and every answer from the BRIEF alone? Does anything in the judge-visible parts mention wording, counts or symbols that only the ORIGINAL has?
4. Necessity test. For each critical and major item, apply the ten-illustrators test again. Would a careful illustrator who left it out have produced a flawed figure? If you hesitate, lower the severity. If more than half of the items are still critical afterwards (this happens when the figure is one long main path), keep them and say so in `complexity.note`.
5. Coverage test. Walk through the BRIEF sentence by sentence. For each fact that the ORIGINAL shows, is there an item? Walk the main path from input to output: is every step and every connection covered?
6. Double-jeopardy test. No fact appears in two items. Every contradiction check that restates the wrong version of an item names that item in `item_ids`.
7. Question tests. For each question: could someone answer it without the image, and is `prior_risk` set accordingly? Would any diagram that satisfies `depends_on` answer it, and with the same answer under every `accept` variant? Is there exactly one answer? Do another question's wording or options give it away?
8. Original-pass test. Grade the ORIGINAL against your own rubric, item by item and check by check. Every item should reach grade 3 or 4 and no contradiction check should be violated, except where the ORIGINAL disagrees with the BRIEF and you recorded that in `writer_notes.original_conflicts`. If the ORIGINAL falls short for any other reason (its wording, its notation, the way it splits or merges elements), the item describes one drawing too narrowly: extend `accept` as far as the BRIEF alone justifies, or lower the requirement.
9. Section test. Every `figure_content` entry of NEEDED_SECTIONS is covered by a content item or by an entry in `writer_notes.original_conflicts`. Items that exist only because a section was added are minor.

OUTPUT

Return one JSON object and nothing else: no prose before or after, no markdown fence. Use exactly these keys.

{
  "rubric_version": "2",
  "diagram_id": "<copied from the input>",
  "summary": "<one or two sentences: what the figure shows, in the BRIEF's terms>",
  "content_items": [
    {
      "id": "<N1, E1, G1, L1, F1, A1 ... prefix by type, numbered from 1>",
      "type": "node | edge | group | label | formula | annotation",
      "description": "<one checkable fact>",
      "brief_quote": "<exact substring of the BRIEF>",
      "source": "<item id, edges only, else null>",
      "target": "<item id, edges only, else null>",
      "directed": "<true | false, edges only, else null>",
      "members": ["<item ids, groups only, else empty list>"],
      "text_cues": ["<likely label strings>"],
      "severity_if_missing": "critical | major | minor",
      "severity_if_wrong": "critical | major",
      "verify": "<how a judge checks this in a candidate image>",
      "accept": ["<variant that deserves full credit>"],
      "wrong_if": ["<concrete way this item would be wrong>"]
    }
  ],
  "reading_structure": {
    "main_flow": { "item_ids": ["<ordered>"], "brief_quote": "<exact substring, or null if the list is empty>" },
    "peer_sets": [ { "description": "<what these have in common>", "item_ids": ["<ids>"], "brief_quote": "<exact substring>" } ],
    "focal_items": [ { "item_ids": ["<ids>"], "brief_quote": "<exact substring>" } ]
  },
  "contradiction_checks": [
    { "id": "<X1 ...>", "statement": "<what a diagram must not show>", "brief_quote": "<exact substring it contradicts>", "item_ids": ["<content items whose wrong version this is; may be empty>"], "verify": "<how a judge would see the violation>" }
  ],
  "do_not_penalize": ["<concrete freedom or allowed extra>"],
  "questions": [
    {
      "id": "<Q01 ...>",
      "type": "mc | yes_no | order | number",
      "question": "<text>",
      "options": ["<mc: 4 to 6 options; order: the steps, scrambled; yes_no and number: empty list>"],
      "answer": ["<mc: the correct option, verbatim; yes_no: 'yes' or 'no'; order: all options in correct order; number: the integer as a string>"],
      "skill": "stage_order | feeds_what | grouping | output | symbol_meaning | formula_reading | count | absence",
      "hops": "<1, 2 or 3: how many separate facts must be combined>",
      "prior_risk": "low | high",
      "depends_on": ["<content item ids>"],
      "brief_quote": "<exact substring>",
      "reasoning": "<how the answer follows from the quote>"
    }
  ],
  "needed_sections": [
    { "section": "<heading>", "paragraphs": "<null, or a list of paragraph numbers>", "figure_content": "<what the ORIGINAL shows from this section>", "quote": "<exact substring of the BRIEF>" }
  ],
  "complexity": {
    "original": { "nodes": 0, "edges": 0, "groups": 0, "formulas": 0, "colors": 0, "text_elements": 0 },
    "rubric": { "items_total": 0, "critical": 0, "major": 0, "minor": 0, "nodes": 0, "edges": 0, "groups": 0, "labels": 0, "formulas": 0, "annotations": 0, "questions": 0, "multi_hop_questions": 0 },
    "headline_eligible": "<true | false: does the rubric meet the complexity bar>",
    "exclusion_reason": "<null when eligible, else why the diagram is excluded from the headline>",
    "note": "<string, may be empty>"
  },
  "writer_notes": {
    "original_content_outside_brief": [ { "content": "<what the ORIGINAL shows>", "why_excluded": "<no supporting text in the BRIEF>" } ],
    "original_conflicts": [ { "original_shows": "<...>", "brief_says": "<...>", "brief_quote": "<exact substring>" } ],
    "brief_content_not_required": ["<BRIEF fact the ORIGINAL does not show>"],
    "self_audit": ["<change made after a self-audit test, or 'no change' with the test name>"]
  }
}
```

### User template

```text
diagram_id: {{DIAGRAM_ID}}
field: {{FIELD}}
complexity bar: at least {{BAR_ITEMS}} content items and at least {{BAR_QUESTIONS}} questions

BRIEF (verbatim paper source; the only source of truth for content):
<<<BRIEF
{{BRIEF}}
BRIEF>>>

NEEDED_SECTIONS (from the section pass; copy unchanged into `needed_sections`):
{{NEEDED_SECTIONS_JSON}}

ORIGINAL: the attached image is the figure the authors published. Use it for scope only, as instructed.

Write the rubric JSON now.
```

Attach the ORIGINAL as an image at its native resolution (if wider than the provider's limit, also attach two overlapping half-width crops). `{{BAR_ITEMS}}` and `{{BAR_QUESTIONS}}` come from COMPLEXITY_BAR in docs/scoring_spec.md. `{{NEEDED_SECTIONS_JSON}}` is the `needed_sections` list of pass 1, `[]` if it is empty.

### Output JSON Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "diagram-bench rubric v2",
  "type": "object",
  "additionalProperties": false,
  "required": ["rubric_version", "diagram_id", "summary", "content_items", "reading_structure", "contradiction_checks", "do_not_penalize", "questions", "needed_sections", "complexity", "writer_notes"],
  "properties": {
    "rubric_version": { "const": "2" },
    "diagram_id": { "type": "string" },
    "summary": { "type": "string" },
    "content_items": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["id", "type", "description", "brief_quote", "source", "target", "directed", "members", "text_cues", "severity_if_missing", "severity_if_wrong", "verify", "accept", "wrong_if"],
        "properties": {
          "id": { "type": "string", "pattern": "^[NEGLFA][0-9]+$" },
          "type": { "enum": ["node", "edge", "group", "label", "formula", "annotation"] },
          "description": { "type": "string" },
          "brief_quote": { "type": "string", "minLength": 8 },
          "source": { "type": ["string", "null"] },
          "target": { "type": ["string", "null"] },
          "directed": { "type": ["boolean", "null"] },
          "members": { "type": "array", "items": { "type": "string" } },
          "text_cues": { "type": "array", "items": { "type": "string" } },
          "severity_if_missing": { "enum": ["critical", "major", "minor"] },
          "severity_if_wrong": { "enum": ["critical", "major"] },
          "verify": { "type": "string" },
          "accept": { "type": "array", "items": { "type": "string" } },
          "wrong_if": { "type": "array", "items": { "type": "string" } }
        }
      }
    },
    "reading_structure": {
      "type": "object",
      "additionalProperties": false,
      "required": ["main_flow", "peer_sets", "focal_items"],
      "properties": {
        "main_flow": {
          "type": "object",
          "additionalProperties": false,
          "required": ["item_ids", "brief_quote"],
          "properties": {
            "item_ids": { "type": "array", "items": { "type": "string" } },
            "brief_quote": { "type": ["string", "null"] }
          }
        },
        "peer_sets": {
          "type": "array",
          "items": {
            "type": "object",
            "additionalProperties": false,
            "required": ["description", "item_ids", "brief_quote"],
            "properties": {
              "description": { "type": "string" },
              "item_ids": { "type": "array", "items": { "type": "string" } },
              "brief_quote": { "type": "string" }
            }
          }
        },
        "focal_items": {
          "type": "array",
          "maxItems": 3,
          "items": {
            "type": "object",
            "additionalProperties": false,
            "required": ["item_ids", "brief_quote"],
            "properties": {
              "item_ids": { "type": "array", "items": { "type": "string" } },
              "brief_quote": { "type": "string" }
            }
          }
        }
      }
    },
    "contradiction_checks": {
      "type": "array",
      "maxItems": 8,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["id", "statement", "brief_quote", "item_ids", "verify"],
        "properties": {
          "id": { "type": "string", "pattern": "^X[0-9]+$" },
          "statement": { "type": "string" },
          "brief_quote": { "type": "string", "minLength": 8 },
          "item_ids": { "type": "array", "items": { "type": "string" } },
          "verify": { "type": "string" }
        }
      }
    },
    "do_not_penalize": { "type": "array", "items": { "type": "string" } },
    "questions": {
      "type": "array",
      "maxItems": 50,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["id", "type", "question", "options", "answer", "skill", "hops", "prior_risk", "depends_on", "brief_quote", "reasoning"],
        "properties": {
          "id": { "type": "string", "pattern": "^Q[0-9]{2}$" },
          "type": { "enum": ["mc", "yes_no", "order", "number"] },
          "question": { "type": "string" },
          "options": { "type": "array", "items": { "type": "string" }, "maxItems": 6 },
          "answer": { "type": "array", "items": { "type": "string" }, "minItems": 1 },
          "skill": { "enum": ["stage_order", "feeds_what", "grouping", "output", "symbol_meaning", "formula_reading", "count", "absence"] },
          "hops": { "enum": [1, 2, 3] },
          "prior_risk": { "enum": ["low", "high"] },
          "depends_on": { "type": "array", "items": { "type": "string" }, "minItems": 1 },
          "brief_quote": { "type": "string", "minLength": 8 },
          "reasoning": { "type": "string" }
        }
      }
    },
    "needed_sections": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["section", "paragraphs", "figure_content", "quote"],
        "properties": {
          "section": { "type": "string", "minLength": 1 },
          "paragraphs": { "type": ["array", "null"], "items": { "type": "integer", "minimum": 1 }, "minItems": 1 },
          "figure_content": { "type": "string" },
          "quote": { "type": "string", "minLength": 8 }
        }
      }
    },
    "complexity": {
      "type": "object",
      "additionalProperties": false,
      "required": ["original", "rubric", "headline_eligible", "exclusion_reason", "note"],
      "properties": {
        "headline_eligible": { "type": "boolean" },
        "exclusion_reason": { "type": ["string", "null"] },
        "original": {
          "type": "object",
          "additionalProperties": false,
          "required": ["nodes", "edges", "groups", "formulas", "colors", "text_elements"],
          "properties": {
            "nodes": { "type": "integer" }, "edges": { "type": "integer" }, "groups": { "type": "integer" },
            "formulas": { "type": "integer" }, "colors": { "type": "integer" }, "text_elements": { "type": "integer" }
          }
        },
        "rubric": {
          "type": "object",
          "additionalProperties": false,
          "required": ["items_total", "critical", "major", "minor", "nodes", "edges", "groups", "labels", "formulas", "annotations", "questions", "multi_hop_questions"],
          "properties": {
            "items_total": { "type": "integer" }, "critical": { "type": "integer" }, "major": { "type": "integer" }, "minor": { "type": "integer" },
            "nodes": { "type": "integer" }, "edges": { "type": "integer" }, "groups": { "type": "integer" }, "labels": { "type": "integer" },
            "formulas": { "type": "integer" }, "annotations": { "type": "integer" },
            "questions": { "type": "integer" }, "multi_hop_questions": { "type": "integer" }
          }
        },
        "note": { "type": "string" }
      }
    },
    "writer_notes": {
      "type": "object",
      "additionalProperties": false,
      "required": ["original_content_outside_brief", "original_conflicts", "brief_content_not_required", "self_audit"],
      "properties": {
        "original_content_outside_brief": {
          "type": "array",
          "items": {
            "type": "object",
            "additionalProperties": false,
            "required": ["content", "why_excluded"],
            "properties": { "content": { "type": "string" }, "why_excluded": { "type": "string" } }
          }
        },
        "original_conflicts": {
          "type": "array",
          "items": {
            "type": "object",
            "additionalProperties": false,
            "required": ["original_shows", "brief_says", "brief_quote"],
            "properties": { "original_shows": { "type": "string" }, "brief_says": { "type": "string" }, "brief_quote": { "type": "string" } }
          }
        },
        "brief_content_not_required": { "type": "array", "items": { "type": "string" } },
        "self_audit": { "type": "array", "items": { "type": "string" } }
      }
    }
  }
}
```

## Harness notes

Order of calls per diagram: cite rule, pass 1, rebuild of the BRIEF, pass 2, the checks below. The BRIEF that pass 2 saw is the BRIEF every candidate and every judge gets. It is frozen with the rubric.

Checks the harness runs on every pass 2 rubric before it is used. A rubric that fails any of 1 to 4 is regenerated.

1. Schema validation against the JSON Schema above.
2. Quote check: every `brief_quote` (items, reading structure, contradiction checks, questions) and every `needed_sections[].quote` is an exact substring of the BRIEF after collapsing runs of whitespace on both sides.
3. Reference check: every id in `source`, `target`, `members`, `item_ids` (reading structure and contradiction checks) and `depends_on` exists; `severity_if_wrong` is not lower than `severity_if_missing`; `mc` answers are one of the options; `order` answers are a permutation of the options; `number` answers parse as integers; `yes_no` answers are "yes" or "no".
4. Recount `complexity.rubric` from the items and questions and overwrite the writer's numbers. Overwrite `needed_sections` with the list from pass 1 if the writer changed it.
5. Question filters, run once per diagram (details in prompts/judge_questions.md, thresholds in docs/scoring_spec.md): the no-image baseline removes questions that judges answer correctly without seeing any diagram. The filter runs on every question, whatever its `prior_risk`. The writer's flag is only compared with the result, as a check on the writer.
6. Set `complexity.headline_eligible` from COMPLEXITY_BAR, using the recounted items and the questions that survive the filters, and overwrite the writer's value. A diagram below the bar stays in the data as an easy calibration row and is excluded from the headline (docs/scoring_spec.md, "Reporting").
7. Mix warnings (logged, not a reason to regenerate): share of multi-hop questions under 40%, yes_no over 20%, questions that depend on a minor item over 10%, a critical item that no question depends on.
8. A non-empty `writer_notes.original_content_outside_brief` is logged for review (docs/scoring_spec.md, "The published figure as a calibration reference").

Who sees what:

| Part | Flaw judge | Question judge | Candidate model |
|---|---|---|---|
| `summary`, `content_items`, `reading_structure`, `contradiction_checks`, `do_not_penalize` | yes | no | no |
| `questions[].question`, `options` (shuffled per call) | no | yes | no |
| `questions[].answer`, `skill`, `hops`, `prior_risk`, `depends_on`, `brief_quote`, `reasoning` | no | no | no |
| `needed_sections`, `complexity`, `writer_notes` | no | no | no |

`needed_sections` and `writer_notes` must never reach a judge. They describe the ORIGINAL, and showing them would both leak the reference and let a judge recognize the ORIGINAL when it is entered as a blind candidate.
