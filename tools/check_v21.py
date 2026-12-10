#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.1 상호작용·스크린샷 점검: 새 탭 3종·통신사 서브탭·콘솔 오류·모바일 390 넘침."""
import json, sys
from playwright.sync_api import sync_playwright

BASE = 'http://localhost:8000/'
OUT = '/workspace/downloads'
errors = []


def wire(page):
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errors.append('PAGEERROR: ' + str(e)))


def wait_map(page):
    page.wait_for_function("() => document.querySelectorAll('.leaflet-tile-loaded').length > 4", timeout=30000)
    page.wait_for_timeout(900)


def state(page):
    return page.evaluate("""() => ({
      result: document.querySelector('#resultLine').innerText,
      stores: document.querySelectorAll('[data-kind=store]').length,
      zones: document.querySelectorAll('[data-kind=zone]').length,
      family: document.querySelectorAll('[data-kind=family]').length,
      century: document.querySelectorAll('[data-kind=century]').length,
      tel: document.querySelectorAll('[data-kind=tel]').length,
      market: document.querySelectorAll('[data-kind=market]').length,
      pins: document.querySelectorAll('.pin').length,
      legend: document.querySelector('#mapLegend').innerText.replace(/\\n/g,' '),
      sw: document.documentElement.scrollWidth,
      cw: document.documentElement.clientWidth
    })""")


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1440, 'height': 900}, locale='ko-KR')
        page = ctx.new_page(); wire(page)
        page.goto(BASE, wait_until='networkidle'); wait_map(page)

        print('1 전체', json.dumps(state(page), ensure_ascii=False))

        page.click('[data-benefit=chakhan]'); page.wait_for_timeout(700)
        print('2 착한가격', json.dumps(state(page), ensure_ascii=False))

        page.click('[data-benefit=onnuri]'); page.wait_for_timeout(700)
        print('3 온누리', json.dumps(state(page), ensure_ascii=False))

        page.click('[data-benefit=telecom]'); page.wait_for_timeout(700)
        sub = page.evaluate("!document.getElementById('telSub').hidden")
        print('4 통신사', json.dumps(state(page), ensure_ascii=False), 'subtab', sub)
        for cid, name in [('skt', 'SKT'), ('kt', 'KT'), ('lgu', 'LG U+')]:
            page.click(f'[data-carrier={cid}]'); page.wait_for_timeout(500)
            r = page.evaluate("""() => ({tel: document.querySelectorAll('[data-kind=tel]').length,
                badges: [...new Set([...document.querySelectorAll('.badge[class*=badge--tel]')].map(e=>e.innerText))],
                result: document.querySelector('#resultLine').innerText})""")
            print('   서브탭', name, json.dumps(r, ensure_ascii=False))
        page.screenshot(path=f'{OUT}/good-price-map-v21-telecom.png')
        # 매장 찾기 링크가 네이버 검색으로 열리는지(새 탭 URL만 확인)
        href = page.evaluate("document.querySelector('[data-kind=tel] .act--nav').href")
        print('   매장찾기 href', href[:90])

        page.click('[data-carrier=all]'); page.wait_for_timeout(300)
        page.click('[data-benefit=family]'); page.wait_for_timeout(900)
        print('5 다자녀', json.dumps(state(page), ensure_ascii=False))
        fam = page.evaluate("""() => ({
            first: document.querySelector('[data-kind=family] .c-name')?.innerText,
            benefit: document.querySelector('[data-kind=family] .c-price')?.innerText.replace(/\\n/g,' '),
            programs: [...document.querySelectorAll('.card--info .c-name')].map(e=>e.innerText)})""")
        print('   다자녀 상세', json.dumps(fam, ensure_ascii=False))
        page.screenshot(path=f'{OUT}/good-price-map-v21-family.png')
        # 핀 클릭 → 팝업
        page.evaluate("document.querySelector('[data-kind=family] .card-main').click()")
        page.wait_for_timeout(1800)
        pop = page.evaluate("() => document.querySelector('.leaflet-popup-content')?.innerText.slice(0,120) || 'NONE'")
        print('   다자녀 핀 팝업', pop.replace('\n', ' | '))

        page.click('[data-benefit=century]'); page.wait_for_timeout(900)
        print('6 백년가게', json.dumps(state(page), ensure_ascii=False))
        page.screenshot(path=f'{OUT}/good-price-map-v21-century.png')
        page.evaluate("document.querySelector('[data-kind=century] .card-main').click()")
        page.wait_for_timeout(1800)
        pop = page.evaluate("() => document.querySelector('.leaflet-popup-content')?.innerText.slice(0,140) || 'NONE'")
        print('   백년가게 핀 팝업', pop.replace('\n', ' | '))

        # 검색: 통신사 브랜드
        page.click('[data-benefit=telecom]'); page.wait_for_timeout(400)
        page.fill('#q', '배스킨'); page.wait_for_timeout(700)
        print('7 통신사 검색(배스킨)', page.evaluate("""() => ({
            n: document.querySelectorAll('[data-kind=tel]').length,
            names: [...document.querySelectorAll('[data-kind=tel] .c-name')].map(e=>e.innerText),
            result: document.querySelector('#resultLine').innerText})"""))
        page.fill('#q', ''); page.wait_for_timeout(400)

        # 키즈 업종 필터 (다자녀·백년가게 연동)
        page.click('[data-benefit=all]'); page.wait_for_timeout(500)
        page.select_option('#cat', '키즈'); page.wait_for_timeout(900)
        print('8 키즈 필터', json.dumps(state(page), ensure_ascii=False))
        page.select_option('#cat', 'all'); page.wait_for_timeout(400)

        # 모바일 390
        ctx.close()
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True, locale='ko-KR')
        page = ctx.new_page(); wire(page)
        page.goto(BASE, wait_until='networkidle'); wait_map(page)
        print('9 모바일 전체', json.dumps(state(page), ensure_ascii=False))
        page.screenshot(path=f'{OUT}/good-price-map-v21-mobile.png')
        for bname in ['telecom', 'family', 'century', 'onnuri', 'chakhan']:
            page.tap(f'[data-benefit={bname}]'); page.wait_for_timeout(700)
            s = state(page)
            print(f'   모바일 {bname} sw/cw', s['sw'], s['cw'], 'overflow', s['sw'] - s['cw'])
        page.tap('[data-benefit=telecom]'); page.wait_for_timeout(600)
        page.screenshot(path=f'{OUT}/good-price-map-v21-mobile-telecom.png')
        ctx.close(); b.close()

    print('console errors', json.dumps(errors, ensure_ascii=False)[:1500])
    return 0 if not errors else 1


if __name__ == '__main__':
    sys.exit(main())
