#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2 상호작용 점검: 한 글자 검색·구역명 검색·더보기·키즈/주유소·모달·모바일 320."""
import json, sys
from playwright.sync_api import sync_playwright

BASE = 'http://localhost:8000/'
OUT = '/workspace/downloads'


def main():
    errors = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1440, 'height': 900}, locale='ko-KR')
        page = ctx.new_page()
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errors.append('PAGEERROR: ' + str(e)))
        page.goto(BASE, wait_until='networkidle')
        page.wait_for_function("() => document.querySelectorAll('.leaflet-tile-loaded').length > 4", timeout=25000)

        def search(q):
            page.fill('#q', q)
            page.wait_for_timeout(700)
            return page.evaluate("""() => ({
                result: document.querySelector('#resultLine').innerText,
                stores: document.querySelectorAll('[data-kind=store]').length,
                rows: document.querySelectorAll('.srow').length,
                more: [...document.querySelectorAll('.more')].map(e=>e.innerText)
            })""")

        print('1자 김', json.dumps(search('김'), ensure_ascii=False))
        print('한 단어 시장', json.dumps(search('시장'), ensure_ascii=False))
        r = search('천안중앙시장')
        print('구역명 천안중앙시장', json.dumps(r, ensure_ascii=False))
        page.click('[data-more-shop]')
        page.wait_for_timeout(500)
        print('더보기 후 rows', page.evaluate("document.querySelectorAll('.srow').length"))

        page.fill('#q', '')
        page.wait_for_timeout(600)
        page.select_option('#cat', '주유소')
        page.wait_for_timeout(700)
        print('주유소', page.evaluate("""() => ({result: document.querySelector('#resultLine').innerText,
            rows: [...document.querySelectorAll('.srow')].map(e=>e.innerText.replace(/\\n/g,' ')),
            jump: !!document.querySelector('.jump')})"""))

        # 모달 ESC
        page.click('#srcMore')
        page.wait_for_timeout(300)
        vis1 = page.evaluate("!document.getElementById('srcModal').hidden")
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)
        vis2 = page.evaluate("!document.getElementById('srcModal').hidden")
        print('모달 열림/ESC 닫힘', vis1, vis2)

        # 320px 가로 넘침
        ctx.close()
        ctx = b.new_context(viewport={'width': 320, 'height': 720}, is_mobile=True, has_touch=True, locale='ko-KR')
        page = ctx.new_page()
        page.on('pageerror', lambda e: errors.append('PAGEERROR: ' + str(e)))
        page.goto(BASE, wait_until='networkidle')
        page.wait_for_timeout(1200)
        print('320px', page.evaluate("() => ({sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth})"))
        page.screenshot(path=f'{OUT}/good-price-map-v2-mobile320.png')
        ctx.close()
        b.close()
    print('errors', json.dumps(errors, ensure_ascii=False)[:1000])


if __name__ == '__main__':
    main()
