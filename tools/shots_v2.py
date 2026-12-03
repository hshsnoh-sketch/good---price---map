#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Playwright 검증: 데스크톱/모바일/고배율 줌/검색 결과 스크린샷 + 콘솔 오류 확인."""
import json, sys, time
from playwright.sync_api import sync_playwright

BASE = 'http://localhost:8000/'
OUT = '/workspace/downloads'


def wait_map(page):
    page.wait_for_function("() => document.querySelectorAll('.leaflet-tile-loaded').length > 4", timeout=25000)
    page.wait_for_timeout(1200)


def main():
    errors = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1440, 'height': 900}, device_scale_factor=1, locale='ko-KR')
        page = ctx.new_page()
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errors.append('PAGEERROR: ' + str(e)))
        page.goto(BASE, wait_until='networkidle')
        wait_map(page)

        # 1) 데스크톱 기본
        page.screenshot(path=f'{OUT}/good-price-map-v2-desktop.png')
        info = page.evaluate("""() => ({
            cardsStores: document.querySelectorAll('[data-kind=store]').length,
            cardsZones: document.querySelectorAll('[data-kind=zone]').length,
            srcbar: document.querySelector('.srcbar')?.innerText,
            result: document.querySelector('#resultLine')?.innerText,
            badge: document.querySelector('.badge')?.innerText
        })""")
        print('desktop', json.dumps(info, ensure_ascii=False))

        # 2) 검색: 국밥
        page.fill('#q', '국밥')
        page.wait_for_timeout(900)
        info = page.evaluate("""() => ({
            result: document.querySelector('#resultLine')?.innerText,
            stores: document.querySelectorAll('[data-kind=store]').length,
            groups: document.querySelectorAll('.sgroup').length,
            rows: document.querySelectorAll('.srow').length,
            firstRows: [...document.querySelectorAll('.srow')].slice(0,5).map(e=>e.innerText.replace(/\\n/g,' '))
        })""")
        print('search 국밥', json.dumps(info, ensure_ascii=False))
        page.screenshot(path=f'{OUT}/good-price-map-v2-search.png')
        # 검색 결과의 온누리 점포 목록이 실제로 펼쳐진 화면
        page.evaluate("document.getElementById('sec-shops')?.scrollIntoView({block:'start'})")
        page.wait_for_timeout(600)
        page.screenshot(path=f'{OUT}/good-price-map-v2-search-shops.png')
        # 구역 머리글 클릭 → 구역 카드 열림 확인
        page.evaluate("document.querySelector('.sgroup-h')?.click()")
        page.wait_for_timeout(1200)
        opened = page.evaluate("() => ({q: document.querySelector('#q').value, zoneCards: document.querySelectorAll('[data-kind=zone]').length, openBody: document.querySelectorAll('.zone-body').length})")
        print('open zone from search', json.dumps(opened, ensure_ascii=False))

        # 3) 업종 키즈
        page.fill('#q', '')
        page.wait_for_timeout(500)
        page.select_option('#cat', '키즈')
        page.wait_for_timeout(800)
        info = page.evaluate("""() => ({
            result: document.querySelector('#resultLine')?.innerText,
            rows: document.querySelectorAll('.srow').length,
            groups: document.querySelectorAll('.sgroup').length
        })""")
        print('cat 키즈', json.dumps(info, ensure_ascii=False))
        page.screenshot(path=f'{OUT}/good-price-map-v2-kids.png')

        # 4) 고배율 줌 (건물 보이는 화면) — 새로 열어 매장 하나를 선택한 뒤 확대
        page.reload(wait_until='networkidle')
        wait_map(page)
        page.evaluate("""() => {
            const c = [...document.querySelectorAll('.card[data-kind=store]')]
              .find(e => e.innerText.includes('짜글짜글'));
            if (c) c.querySelector('[data-focus]').click();
        }""")
        page.wait_for_timeout(1800)
        page.evaluate("document.querySelector('.card.is-active')?.scrollIntoView({block:'center'})")
        page.wait_for_timeout(500)
        for _ in range(1):
            page.evaluate("document.querySelector('.leaflet-control-zoom-in').click()")
            page.wait_for_timeout(700)
        page.wait_for_timeout(2500)
        z = page.evaluate("document.querySelector('.leaflet-control-zoom-in') && true")
        page.screenshot(path=f'{OUT}/good-price-map-v2-zoom.png')
        print('zoom shot ok', z)

        # 5) 기준 모달
        page.click('#srcMore')
        page.wait_for_timeout(400)
        page.screenshot(path=f'{OUT}/good-price-map-v2-source.png')
        page.click('#srcClose')

        ctx.close()

        # 6) 모바일 390
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True, locale='ko-KR')
        page = ctx.new_page()
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errors.append('PAGEERROR: ' + str(e)))
        page.goto(BASE, wait_until='networkidle')
        wait_map(page)
        page.screenshot(path=f'{OUT}/good-price-map-v2-mobile.png', full_page=False)
        over = page.evaluate("() => ({sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth})")
        print('mobile overflow', over)
        ctx.close()
        b.close()

    print('errors', json.dumps(errors, ensure_ascii=False)[:2000])
    return 0


if __name__ == '__main__':
    sys.exit(main())
