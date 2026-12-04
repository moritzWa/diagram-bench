#!/usr/bin/env python3
"""List hint batches whose briefs all exist and that were not launched yet. usage: hints_ready.py [N] [--mark]"""
import json
import sys
from pathlib import Path

H = Path(__file__).resolve().parent.parent / 'runs/hints_v5'
launched_file = H / 'launched.txt'
launched = set(launched_file.read_text().split()) if launched_file.exists() else set()
limit = next((int(a) for a in sys.argv[1:] if a.isdigit()), 10_000)
ready = []
for path in sorted((H / 'batches').glob('batch_*.json')):
    spec = json.loads(path.read_text())
    n = f'{spec["batch"]:03d}'
    if n in launched:
        continue
    if all(Path(r['brief']).exists() and Path(r['image']).exists() for r in spec['rows']):
        ready.append(n)
ready = ready[:limit]
if '--mark' in sys.argv:
    with launched_file.open('a') as handle:
        handle.write(''.join(n + '\n' for n in ready))
print(' '.join(ready))
print(f'ready {len(ready)} launched {len(launched)} total {len(list((H / "batches").glob("batch_*.json")))}', file=sys.stderr)
