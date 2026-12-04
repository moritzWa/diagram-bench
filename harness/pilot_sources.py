"""Normalize public article text for the isolated subscription pilot.

Requires beautifulsoup4. Keeps paragraph text, math alt text and section ancestry;
never substitutes a model summary for the paper. Raw source is saved alongside it.
"""
import re
from bs4 import BeautifulSoup


def norm(text):
    return ' '.join(text.split())


def article(raw, source, figure_number):
    soup = BeautifulSoup(raw, 'xml' if source == 'pmc' else 'html.parser')
    if source == 'pmc':
        root = soup.find('body')
        abstract = soup.find('abstract')
        figures = soup.find_all('fig')
        target = next((f for f in figures if re.fullmatch(
            rf'(?:Figure|Fig\.?)\s*{figure_number}\s*[.:]?', norm(f.find('label').get_text(' ', strip=True)), re.I)
            if f.find('label')), None)
        if target is None:
            raise ValueError('target figure label not found in JATS')
        caption = target.find('caption')
        caption = norm(caption.get_text(' ', strip=True)) if caption else ''
        for tag in soup.find_all(['inline-formula', 'disp-formula']):
            alt = tag.find('tex-math')
            if alt:
                tag.replace_with(alt.get_text())
        for tag in root.find_all(['fig', 'table-wrap', 'ref-list']):
            tag.decompose()
        section_tags, p_name, heading_name = 'sec', 'p', 'title'
    else:
        root = soup.find('article')
        abstract = soup.select_one('.ltx_abstract')
        target = None
        for f in soup.select('figure.ltx_figure'):
            label = f.select_one('.ltx_tag_figure')
            if label and re.fullmatch(rf'(?:Figure|Fig\.?)\s*{figure_number}\s*[.:]?', norm(label.get_text(' ', strip=True)), re.I):
                target = f
                break
        if target is None:
            raise ValueError('target figure label not found in arXiv HTML')
        cap = target.find('figcaption')
        caption = norm(cap.get_text(' ', strip=True)) if cap else ''
        for tag in soup.find_all('math'):
            tag.replace_with(tag.get('alttext') or tag.get_text(' ', strip=True))
        for tag in root.select('figure, .ltx_bibliography'):
            tag.decompose()
        section_tags, p_name, heading_name = 'section', 'p', re.compile(r'^h[1-6]$')
    if not root or not abstract or not caption:
        raise ValueError('missing article body, abstract or caption')
    abstract_text = norm(abstract.get_text(' ', strip=True))
    sections = []
    # Assign each paragraph only to its nearest section. Parentage is retained
    # so an Introduction subsection still uses the paragraph-only cite rule.
    for i, sec in enumerate(root.find_all(section_tags)):
        heading = sec.find(heading_name, recursive=False)
        if not heading:
            continue
        title = norm(heading.get_text(' ', strip=True))
        parents = []
        for parent in sec.find_parents(section_tags):
            h = parent.find(heading_name, recursive=False)
            if h:
                parents.append(norm(h.get_text(' ', strip=True)))
        paragraphs = [norm(p.get_text(' ', strip=True)) for p in sec.find_all(p_name)
                      if p.find_parent(section_tags) is sec and p.get_text(strip=True)]
        if paragraphs:
            sections.append({'section': f'S{i + 1}: {title}', 'title': title,
                             'parents': parents, 'paragraphs': paragraphs})
    if not sections or len(abstract_text) < 80:
        raise ValueError('empty normalized source')
    return {'abstract': abstract_text, 'caption': caption, 'sections': sections}


def dropped(section):
    return any(re.match(r'^(?:\d+[.\s]*)*(?:introduction|related works?|results|discussion)\b',
                        title, re.I) for title in [section['title']] + section.get('parents', []))


def cited_sections(paper, figure_number):
    # Supports Figure 2, Fig. 2 and ranges such as Figures 1 and 2 / Figs. 2-4.
    pattern = re.compile(r'\bFig(?:ure)?s?\.?\s*([\d\s,–\-and]+)', re.I)
    selected = {}
    for sec in paper['sections']:
        hits = []
        for i, text in enumerate(sec['paragraphs'], 1):
            for match in pattern.finditer(text):
                spec = match.group(1)
                numbers = set(map(int, re.findall(r'\d+', spec)))
                for a, b in re.findall(r'(\d+)\s*[-–]\s*(\d+)', spec):
                    numbers.update(range(int(a), int(b) + 1))
                if figure_number in numbers:
                    hits.append(i)
                    break
        if hits:
            selected[sec['section']] = hits if dropped(sec) else None
    return selected


def build(paper, selected, needed):
    chosen = {key: value[:] if value is not None else None for key, value in selected.items()}
    by_name = {sec['section']: sec for sec in paper['sections']}
    for entry in needed:
        sec = by_name.get(entry['section'])
        if sec is None:
            raise ValueError('unknown needed section')
        quote = norm(entry['quote'])
        if not quote or quote not in norm('\n\n'.join(sec['paragraphs'])):
            raise ValueError('needed section quote is not in source')
        numbers = entry['paragraphs']
        if numbers is None and dropped(sec):
            raise ValueError('dropped section needs paragraph numbers')
        if numbers is not None:
            if not numbers or any(type(n) is not int or not 1 <= n <= len(sec['paragraphs']) for n in numbers):
                raise ValueError('invalid paragraph selection')
            if quote not in norm('\n\n'.join(sec['paragraphs'][n - 1] for n in sorted(set(numbers)))):
                raise ValueError('quote not in selected paragraphs')
        if entry['section'] not in chosen:
            chosen[entry['section']] = numbers
        elif chosen[entry['section']] is not None:
            chosen[entry['section']] = None if numbers is None else sorted(set(chosen[entry['section']]) | set(numbers))
    parts = ['## Abstract\n\n' + paper['abstract'], '## Caption of the target figure\n\n' + paper['caption']]
    for sec in paper['sections']:
        if sec['section'] not in chosen:
            continue
        numbers = chosen[sec['section']]
        paragraphs = sec['paragraphs'] if numbers is None else [sec['paragraphs'][n - 1] for n in numbers]
        parts.append('## ' + sec['section'] + '\n\n' + '\n\n'.join(paragraphs))
    return '\n\n'.join(parts) + '\n'
