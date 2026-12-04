#!/usr/bin/env python3
"""Headless local-file UI smoke test. Run through the heavy-job queue."""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
RUN = ROOT / 'runs/subscription_10'

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless=True)
    try:
        page = browser.new_page(viewport={'width': 1600, 'height': 1100})
        page.goto((RUN / 'overview.html').as_uri())
        assert page.locator('article').count() == 10
        assert page.locator('meter').count() == 0
        assert page.locator('.retired-ratings').count() == 10
        assert page.locator('.retired-ratings[open]').count() == 0
        assert page.locator('article[data-id="pmc-PMC13744791-f3"]').inner_text().count('FAIL') >= 2
        grade = page.locator('article[data-id="pmc-PMC13744791-f3"] .quality-grade[data-kind="candidate"]')
        assert grade.inner_text().startswith('20/100')
        assert '100/100' not in page.locator('article[data-id="pmc-PMC13744791-f3"]').inner_text()
        page.locator('img[src]').evaluate_all('(imgs)=>imgs.forEach(i=>i.loading="eager")')
        page.wait_for_function('Array.from(document.querySelectorAll("img[src]")).every(i=>i.complete && i.naturalWidth>0)')
        page.locator('[data-filter="flagged"]').click()
        assert page.locator('article:visible').count() == 4
        page.locator('[data-filter="all"]').click()
        assert page.locator('article:visible').count() == 10
        page.locator('[data-image]').first.click()
        assert page.locator('dialog[open]').count() == 1
        page.locator('#close').click()
        assert page.locator('dialog[open]').count() == 0
        # This isolated browser context has no user's audit notes.
        details = page.locator('article').first.locator('details').last
        details.locator('summary').click()
        details.locator('textarea').fill('headless persistence check')
        page.reload()
        assert page.locator('textarea').first.input_value() == 'headless persistence check'
        print('PASS: 10 rows, no meters, historical ratings collapsed, explicit H3 failure, 20 images, filtering, enlargement and note persistence.')
    finally:
        browser.close()
