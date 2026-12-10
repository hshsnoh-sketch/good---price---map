#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.1 검증 스크린샷: 📺 TV·유튜브 필터 — 데스크톱·모바일 콘솔 오류 0, 가로 넘침 0 확인."""
import json, os, sys

from playwright.sync_api import sync_playwright

BASE = os.environ.get('BASE', 'http://localhost:8000/')
OUT = '/workspace/screenshots'
os.makedirs(OUT, exist_ok=True)


def wait_map(page):
    page.wait_for_function("() => document.querySelectorAll('.leaflet-tile-loaded').length > 4", timeout=30000)
    page.wait_for_timeout(1200)


def main():
    errors, overflow = [], []
    with sync_playwright() as p:
        b = p.chromium.launch()

        # ── 데스크톱 ──
        ctx = b.new_context(viewport={'width': 1440, 'height': 900}, locale='ko-KR')
        page = ctx.new_page()
        page.on('console', lambda m: errors.append('CONSOLE: ' + m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errors.append('PAGEERROR: ' + str(e)))
        page.goto(BASE, wait_until='networkidle')
        wait_map(page)

        page.click('[data-mode=tasty]')
        page.wait_for_timeout(2200)
        wait_map(page)
        page.click('[data-cert=tv]')
        page.wait_for_timeout(1600)
        info = page.evaluate("""() => ({
            cert: document.querySelector('.tchip.is-on')?.dataset.cert,
            result: document.querySelector('#resultLine')?.innerText,
            cards: document.querySelectorAll('[data-kind=tasty]').length,
            first: document.querySelector('[data-kind=tasty]')?.innerText.replace(/\\n/g,' | ').slice(0,320),
            notice: document.querySelector('#notice')?.innerText.slice(0,120),
            chipTV: document.querySelector('#tNTv')?.innerText,
            chips: [...document.querySelectorAll('.tchip')].map(b=>b.innerText.replace(/\\n/g,' ')),
            pins: document.querySelectorAll('.t-pin--tv').length,
            legend: document.querySelector('#mapLegendTasty')?.innerText.replace(/\\n/g,' '),
            scrollW: document.documentElement.scrollWidth,
            clientW: document.documentElement.clientWidth
        })""")
        print('desktop tv', json.dumps(info, ensure_ascii=False))
        if info['scrollW'] > info['clientW'] + 1:
            overflow.append(('desktop', info['scrollW'], info['clientW']))
        page.screenshot(path=f'{OUT}/v31-tasty-tv.png')
        page.screenshot(path=f'{OUT}/v31-tasty-tv-full.png', full_page=True)

        # 팝업(TV 업소 상세)
        page.evaluate("() => { const b = document.querySelector('[data-tfocus]'); b && b.click(); }")
        page.wait_for_timeout(1600)
        pop = page.evaluate("""() => ({pop: document.querySelector('.leaflet-popup-content')?.innerText.replace(/\\n/g,' | ').slice(0,320)})""")
        print('popup', json.dumps(pop, ensure_ascii=False))
        page.screenshot(path=f'{OUT}/v31-tasty-tv-popup.png')
        ctx.close()

        # ── 모바일 ──
        ctx2 = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                             is_mobile=True, has_touch=True, locale='ko-KR')
        page2 = ctx2.new_page()
        page2.on('console', lambda m: errors.append('M-CONSOLE: ' + m.text) if m.type == 'error' else None)
        page2.on('pageerror', lambda e: errors.append('M-PAGEERROR: ' + str(e)))
        page2.goto(BASE + '#tasty', wait_until='networkidle')
        page2.wait_for_timeout(2600)
        wait_map(page2)
        page2.click('[data-cert=tv]')
        page2.wait_for_timeout(1500)
        info2 = page2.evaluate("""() => ({
            result: document.querySelector('#resultLine')?.innerText,
            cards: document.querySelectorAll('[data-kind=tasty]').length,
            chipTV: document.querySelector('#tNTv')?.innerText,
            chipVisible: !!document.querySelector('[data-cert=tv]')?.offsetParent,
            scrollW: document.documentElement.scrollWidth,
            clientW: document.documentElement.clientWidth,
            bodyW: document.body.scrollWidth
        })""")
        print('mobile tv', json.dumps(info2, ensure_ascii=False))
        if info2['scrollW'] > info2['clientW'] + 1:
            overflow.append(('mobile', info2['scrollW'], info2['clientW']))
        page2.screenshot(path=f'{OUT}/v31-tasty-tv-mobile.png')
        page2.evaluate("document.querySelector('[data-kind=tasty]')?.scrollIntoView({block:'start'})")
        page2.wait_for_timeout(600)
        page2.screenshot(path=f'{OUT}/v31-tasty-tv-mobile-card.png')
        ctx2.close()
        b.close()

    print('errors', len(errors))
    for e in errors[:12]:
        print('  ', e[:300])
    print('overflow', overflow)
    return 1 if errors or overflow else 0


if __name__ == '__main__':
    sys.exit(main())
