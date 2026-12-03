#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.0 검증 스크린샷: 데스크톱·모바일에서 🍽️ 맛있는 지도 화면과 콘솔 오류/가로 넘침 확인."""
import json, os, sys

from playwright.sync_api import sync_playwright

BASE = os.environ.get('BASE', 'http://localhost:8000/')
OUT = '/workspace/screenshots'
os.makedirs(OUT, exist_ok=True)


def wait_map(page):
    page.wait_for_function("() => document.querySelectorAll('.leaflet-tile-loaded').length > 4", timeout=30000)
    page.wait_for_timeout(1200)


def main():
    errors = []
    overflow = []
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
        page.wait_for_timeout(2500)
        wait_map(page)
        info = page.evaluate("""() => ({
            cards: document.querySelectorAll('[data-kind=tasty]').length,
            result: document.querySelector('#resultLine')?.innerText,
            first: document.querySelector('[data-kind=tasty]')?.innerText.replace(/\\n/g,' | ').slice(0,260),
            pins: document.querySelectorAll('.t-pin').length,
            chips: [...document.querySelectorAll('.tchip')].map(b=>b.innerText.replace(/\\n/g,' ')),
            stats: document.querySelector('#statsTasty')?.innerText.replace(/\\n/g,' '),
            scrollW: document.documentElement.scrollWidth,
            clientW: document.documentElement.clientWidth
        })""")
        print('desktop tasty', json.dumps(info, ensure_ascii=False))
        if info['scrollW'] > info['clientW'] + 1:
            overflow.append(('desktop', info['scrollW'], info['clientW']))
        page.screenshot(path=f'{OUT}/v3-tasty-desktop.png')

        # 팝업 확인
        page.evaluate("""() => {
            const b = document.querySelector('[data-tfocus]');
            b && b.click();
        }""")
        page.wait_for_timeout(2000)
        pop = page.evaluate("""() => ({
            pop: document.querySelector('.leaflet-popup-content')?.innerText.replace(/\\n/g,' | ').slice(0,300)
        })""")
        print('popup', json.dumps(pop, ensure_ascii=False))
        page.screenshot(path=f'{OUT}/v3-tasty-popup.png')

        # 필터: 할인 포함만
        page.click('[data-cert=disc]')
        page.wait_for_timeout(1200)
        d = page.evaluate("""() => ({
            result: document.querySelector('#resultLine')?.innerText,
            cards: document.querySelectorAll('[data-kind=tasty]').length
        })""")
        print('filter disc', json.dumps(d, ensure_ascii=False))
        page.screenshot(path=f'{OUT}/v3-tasty-discount.png')

        # 정렬: 별점 순
        page.click('[data-cert=all]')
        page.select_option('#tsort', 'stars')
        page.wait_for_timeout(900)
        s = page.evaluate("""() => ({
            first: [...document.querySelectorAll('[data-kind=tasty] .c-name')].slice(0,3).map(e=>e.innerText)
        })""")
        print('sort stars', json.dumps(s, ensure_ascii=False))

        # 검색
        page.fill('#tq', '순대')
        page.wait_for_timeout(1000)
        q = page.evaluate("() => ({result: document.querySelector('#resultLine')?.innerText, cards: document.querySelectorAll('[data-kind=tasty]').length})")
        print('search 순대', json.dumps(q, ensure_ascii=False))
        page.screenshot(path=f'{OUT}/v3-tasty-search.png')

        # 돈아끼는 지도로 복귀 확인
        page.click('[data-mode=money]')
        page.wait_for_timeout(1500)
        m = page.evaluate("""() => ({
            stores: document.querySelectorAll('[data-kind=store]').length,
            zones: document.querySelectorAll('[data-kind=zone]').length,
            title: document.querySelector('h1')?.innerText
        })""")
        print('back to money', json.dumps(m, ensure_ascii=False))
        page.screenshot(path=f'{OUT}/v3-money-desktop.png')
        ctx.close()

        # ── 모바일 ──
        ctx2 = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                             is_mobile=True, has_touch=True, locale='ko-KR')
        page2 = ctx2.new_page()
        page2.on('console', lambda m: errors.append('M-CONSOLE: ' + m.text) if m.type == 'error' else None)
        page2.on('pageerror', lambda e: errors.append('M-PAGEERROR: ' + str(e)))
        page2.goto(BASE + '#tasty', wait_until='networkidle')
        page2.wait_for_timeout(3000)
        wait_map(page2)
        info2 = page2.evaluate("""() => ({
            cards: document.querySelectorAll('[data-kind=tasty]').length,
            result: document.querySelector('#resultLine')?.innerText,
            scrollW: document.documentElement.scrollWidth,
            clientW: document.documentElement.clientWidth,
            bodyW: document.body.scrollWidth,
            modes: [...document.querySelectorAll('.mode')].map(b=>b.getBoundingClientRect().width|0)
        })""")
        print('mobile tasty', json.dumps(info2, ensure_ascii=False))
        if info2['scrollW'] > info2['clientW'] + 1:
            overflow.append(('mobile', info2['scrollW'], info2['clientW']))
        page2.screenshot(path=f'{OUT}/v3-tasty-mobile.png')

        # 모바일 카드 상세(스크롤)
        page2.evaluate("document.querySelector('[data-kind=tasty]')?.scrollIntoView({block:'start'})")
        page2.wait_for_timeout(600)
        page2.screenshot(path=f'{OUT}/v3-tasty-mobile-card.png')
        ctx2.close()
        b.close()

    print('errors', len(errors))
    for e in errors[:12]:
        print('  ', e[:300])
    print('overflow', overflow)
    return 1 if errors or overflow else 0


if __name__ == '__main__':
    sys.exit(main())
