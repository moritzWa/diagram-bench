#!/usr/bin/env python3
"""Count frozen PMC figures whose stored figure number is not the labeled figure.

An unlabeled graphical abstract shifts later labels by one. Match by caption words.
Caches XML. No model calls.
"""
import json
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / 'runs/criteria_v3_next/fig_audit'
OUT = CACHE / 'summary.json'


def fetch(pmcid):
    path = CACHE / f'{pmcid}.xml'
    if path.exists() and path.stat().st_size > 200:
        return path.read_bytes(), None
    urls = [
        f'https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML',
        'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&id=' + pmcid + '&rettype=xml',
    ]
    last = 'no response'
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'diagram-bench research'})
            with urllib.request.urlopen(req, timeout=120) as response:
                data = response.read(8_000_001)
            if b'<article' not in data and b'<pmc-articleset' not in data:
                last = 'not article xml'
                continue
            path.write_bytes(data)
            return data, None
        except Exception as error:
            last = str(error)[:120]
    return None, last


def match(fig, data):
    soup = BeautifulSoup(data, 'xml')
    cap = set(re.findall(r'\w+', fig['caption'].lower()))
    best, best_score, unlabeled = None, -1, 0
    for node in soup.find_all('fig'):
        label = node.find('label')
        caption = node.find('caption')
        if not label:
            unlabeled += 1
            continue
        number = re.search(r'(\d+)', label.get_text())
        if not number or not caption:
            continue
        words = set(re.findall(r'\w+', caption.get_text(' ').lower()))
        score = len(cap & words) / max(1, len(cap))
        if score > best_score:
            best, best_score = int(number.group(1)), score
    return {'stored': fig['fig_no'], 'labeled': best, 'overlap': round(best_score, 2),
            'unlabeled_figs': unlabeled, 'mismatch': best is not None and best != fig['fig_no'] and best_score >= .65}


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    frozen = json.loads((ROOT / 'browser/frozen_selection.json').read_text())
    pmc = [f for f in frozen['figures'] if f['source'] == 'pmc']
    rows, errors = [], []
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = {pool.submit(fetch, f['pmcid']): f for f in pmc}
        for done in as_completed(future):
            fig = future[done]
            data, error = done.result()
            if error:
                errors.append({'id': fig['id'], 'error': error})
                continue
            try:
                rows.append({'id': fig['id'], **match(fig, data)})
            except Exception as error:
                errors.append({'id': fig['id'], 'error': str(error)[:120]})
            if len(rows) % 40 == 0:
                print(f'checked {len(rows)}', flush=True)
    mismatch = [r for r in rows if r['mismatch']]
    summary = {'pmc': len(pmc), 'checked': len(rows), 'errors': len(errors),
               'caption_mismatch': len(mismatch),
               'examples': mismatch[:12], 'fetch_errors': errors[:8]}
    OUT.write_text(json.dumps(summary, indent=2) + '\n')
    print(f'pmc {len(pmc)} checked {len(rows)} figure-number mismatches {len(mismatch)} fetch errors {len(errors)}')


if __name__ == '__main__':
    main()
