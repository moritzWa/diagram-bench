#!/usr/bin/env python3
"""Five-figure test: put the diagram's explanatory layer into the redraw task.

The layer is what the published figure shows that the paper text does not say.
It is required content, and a sentence in a box does not count. No scores change.
Subscription only. Does not overwrite the full-paper redraws.
"""
import html
import json
from pathlib import Path

import criteria_v3_compare as C

ROOT = C.ROOT
FULL = ROOT / 'runs/criteria_v3_full'
OUT = ROOT / 'runs/criteria_v3_explain'
C.OUT = OUT

LAYERS = {
    'pmc-PMC13670170-f6': """
The prose lists four stages. The figure explains them as one tissue changing from cold to hot, left to right.
- A blood vessel runs under the whole sequence. On the cold side it is leaky and pericyte-deficient, VEGF is high, and immune cells fail to cross. On the hot side the same vessel is normalized, carries red blood cells, and CD8 T cells and dendritic cells cross into the tumor.
- The tumor mass itself changes in place: a cold cluster with immune cells stuck outside, then cells entering, then an infiltrated hot mass.
- Stage 1 is a zoom into one tumor cell: SSd acts at SERCA, cytosolic calcium rises, and CRT, ATP and HMGB1 leave that cell. Later stages are not inside that inset. They are the tissue around the vessel.
- Show the comparison. Do not turn the four stages into four lists of pathway names.
""",
    'pmc-PMC13662648-f4': """
The prose lists lactate associations. The figure explains them as one hypoxic tumor cell and one shared lactate pool.
- Draw the tumor cell as a place: nucleus, autophagosome, and MCT4 channels in the membrane. Lactate and protons leave through those channels into an acidic outside, pH 6.0-6.5.
- That same extracellular lactate splits three ways: back into the tumor nucleus as H3K18la, which feeds RUBCNL binding Beclin 1 and the autophagosome; into a TAM, where H3K18la is tied to VEGF, IL-10 and ARG1; into a Treg, where CD39/CD73 turn ATP into adenosine and H3K18la appears in its nucleus.
- A CD8 T cell sits outside with damaged mitochondria. PD-L1 and B7-H3 on the tumor point at it.
- The loop that sustains the tumor cell stays inside the cell. The suppression happens outside it. Do not collapse this into one box per gene.
""",
    'pmc-PMC13640297-f1': """
The caption states the mechanism. The figure explains it as a gut wall, from lumen down to muscle.
- Bacteria sit in the lumen. A break in the epithelium lets bacteria cross and ATP pour out of the damaged cell into the lamina propria.
- In the lamina propria, CD39 and CD73 turn ATP into ADP, AMP and adenosine. Those ligands meet three different receptors on a membrane: P2X, P2Y and P1, drawn as different channels, not three names.
- Immune cells in the lamina propria, an enteric glial cell, and enteric neurons in the muscle are three depths. Signals run both ways between them. The endpoint is dysfunction of the muscle, not a floating label.
- Show where each event happens. Damage is at the surface, the chemistry is in the lamina propria, the dysfunction is deep.
""",
    'pmc-PMC13646457-f1': """
The prose says a particle is prepared and then combined with ablation. The figure explains both as places and a circuit.
- Preparation is a bench: MnCl2 and H2O2 become MnO2, then PEG-NH2 adds a corona, then 17-AAG loads as distinct dots. Each step is a flask on a stir plate, 12 h, and the particle icon changes.
- One mouse has two tumors. A syringe reaches only the primary. Before treatment the primary still has live cells. After microwave ablation plus the particles it is mostly dead cells and debris, with particles at its edge. The distant tumor is a second mass in the same animal. The needle never touches it.
- Debris from the primary matures a dendritic cell, which primes a CD8 T cell. IFN-γ, IFN-α/β and IL-12 leave that meeting. Cytokines split: one arrow returns to the primary, one reaches the distant tumor.
- The point is that local heat becomes control of a tumor the needle did not touch. Show that split. Do not replace the mouse, the two masses and the flasks with a flowchart of the same words.
""",
    'arxiv-2611.02652-f1': """
The caption names four panels. The figure explains a fabricated die being trimmed, not a list of methods.
- Draw the waveguide that the numbers are about: a LiNbO3 ridge on SiO2, an Sb2S3 strip on the ridge, width W and film thickness T_LN, and the optical mode in the ridge.
- Three Maxwell identities are constraints on one spectral network. They are not three separate results.
- For one die the loop is physical: measure a bare ring and a ring with a strip, infer the die's thickness and width error, then choose 1 of 16 bit patterns.
- That pattern is a 2 mm strip of crystalline and amorphous segments. A 532 nm laser writes only the crystalline bits. An eigenmode check and a 97% in-band score point back at the full-wave data the loop started from.
- Show the object being written and the loop closing on it. Do not replace the ridge, the rings and the segmented strip with boxes that name them.
""",
}


def task_template():
    text = (ROOT / 'prompts/generation_task.md').read_text()
    block = text.split('## Track A (blind, single shot): user message', 1)[1].split('```text', 1)[1].split('```', 1)[0]
    return block.strip('\n')


def prompt_for(brief, layer):
    augmented = brief.rstrip() + '\n\n## Explanatory layer (required content of this figure)\n' + layer.strip() + '\n'
    extra = (
        'EXPLANATORY LAYER\n\n'
        'The BRIEF ends with an Explanatory layer. Those points are required content of this figure. '
        'Each point must be carried by a depicted object, place, comparison or spatial relation. '
        'A sentence or a label inside a box does not count as showing that point. '
        'Do not add claims beyond the BRIEF.\n\n'
    )
    task = task_template()
    task = task.replace('OUTPUT FORMAT (hard requirements)', extra + 'OUTPUT FORMAT (hard requirements)')
    return (task.replace('{{BRIEF}}', augmented).replace('{{CANVAS_W}}', '1600')
            .replace('{{CANVAS_H}}', '1200').replace('{{FLOOR_PX}}', '16').replace('{{SUB_FLOOR_PX}}', '11'))


def draw_one(fig_id):
    folder = OUT / 'draw' / fig_id
    svg_path = folder / 'redraw.svg'
    brief = (FULL / 'source' / fig_id / 'brief.md').read_text()
    layer = LAYERS[fig_id]
    (folder).mkdir(parents=True, exist_ok=True)
    (folder / 'layer.md').write_text(layer.strip() + '\n')
    if svg_path.exists() and '<svg' in svg_path.read_text()[:400]:
        print('skip', fig_id, flush=True)
        return 'skipped'
    text, _ = C.call(folder, C.DRAWER, 'low', prompt_for(brief, layer),
                     'Draw the figure. Reply with SVG only.', [], timeout=900)
    svg = C.extract_svg(text)
    if not svg:
        raise RuntimeError('no svg for ' + fig_id)
    svg_path.write_text(svg)
    print('drew', fig_id, len(svg), flush=True)
    return 'called'


def page(rows):
    cards = []
    for row in rows:
        note = html.escape(LAYERS[row['id']].strip()).replace('\n', '<br>')
        cards.append(
            f'<section><h2>{html.escape(row["id"])}</h2>'
            f'<div class="row">'
            f'<figure><img src="{html.escape(row["pub"])}"><figcaption>Published</figcaption></figure>'
            f'<figure><img src="{html.escape(row["old"])}"><figcaption>Full-paper redraw</figcaption></figure>'
            f'<figure><img src="{html.escape(row["new"])}"><figcaption>With explanatory layer</figcaption></figure>'
            f'</div><p>{note}</p></section>')
    body = f'''<!doctype html><meta charset="utf-8"><title>Explanatory layer, 5 figures</title>
<style>
body{{margin:0;background:#f4f5f6;color:#1c2630;font:15px/1.4 Inter,ui-sans-serif,system-ui}}
main{{max-width:1500px;margin:auto;padding:24px 16px}}
.row{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px}}
img{{width:100%;height:auto;background:#fff;border:1px solid #dde2e6}}
figcaption{{font-size:13px;color:#52606d;margin-top:4px}}
p{{background:#fff;padding:10px 12px;border:1px solid #dde2e6}}
</style>
<main><h1>Does the redraw pick up the explanatory layer?</h1>
<p>Left is the published figure. Middle is the earlier full-paper redraw. Right was told the explanatory points, and told that a sentence in a box does not count.</p>
{''.join(cards)}</main>'''
    path = OUT / 'review.html'
    path.write_text(body)
    return path


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    frozen = {f['id']: f for f in json.loads((ROOT / 'browser/frozen_selection.json').read_text())['figures']}
    rows = []
    for fig_id in LAYERS:
        try:
            draw_one(fig_id)
            png = OUT / 'draw' / fig_id / 'redraw.png'
            C.render(OUT / 'draw' / fig_id / 'redraw.svg', png)
        except Exception as error:
            print('FAIL', fig_id, error, flush=True)
            continue
        fig = frozen[fig_id]
        rows.append({
            'id': fig_id,
            'pub': '../../browser/' + fig['image'],
            'old': '../criteria_v3_full/draw/' + fig_id + '/redraw.png',
            'new': 'draw/' + fig_id + '/redraw.png',
        })
    print('page', page(rows))


if __name__ == '__main__':
    main()
