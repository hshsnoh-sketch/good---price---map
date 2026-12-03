#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.2 배포 전 점검: 제목·색 범례·온누리 2,068 핀·반경 200m 원·콘솔 오류·가로 넘침·스크린샷."""
import json, sys
from playwright.sync_api import sync_playwright

BASE = 'http://localhost:8000/'
SHOT = '/workspace/screenshots'
errors = []


def wire(page):
    page.on('console', lambda m: errors.append('CONSOLE: ' + m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errors.append('PAGEERROR: ' + str(e)))


def wait_map(page):
    page.wait_for_function("() => document.querySelectorAll('.leaflet-tile-loaded').length > 4", timeout=30000)
    page.wait_for_timeout(900)


def state(page):
    return page.evaluate("""() => ({
      title: document.title,
      h1: document.querySelector('.banner h1')?.innerText,
      era: document.querySelector('.era')?.innerText,
      sub: document.querySelector('.sub')?.innerText.replace(/\\n/g, ' '),
      srcbar: document.querySelector('.srcbar')?.innerText.replace(/\\n/g, ' '),
      legend: [...document.querySelectorAll('.map-legend span')].map(e => e.innerText).join(' · '),
      result: document.querySelector('#resultLine')?.innerText,
      stores: document.querySelectorAll('[data-kind=store]').length,
      zones: document.querySelectorAll('[data-kind=zone]').length,
      pror: document.querySelectorAll('.prow').length,
      srow: document.querySelectorAll('.srow').length,
      sw: document.documentElement.scrollWidth,
      cw: document.documentElement.clientWidth
    })""")


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1440, 'height': 900}, locale='ko-KR')
        page = ctx.new_page(); wire(page)
        page.goto(BASE, wait_until='networkidle'); wait_map(page)
        s = state(page)
        print('1 데스크톱', json.dumps(s, ensure_ascii=False))
        assert s['h1'] == '천안·아산 돈아끼는 지도', s['h1']
        assert s['era'] == '2026년 12월 · 천안·아산', s['era']
        assert s['title'].startswith('천안·아산 돈아끼는 지도'), s['title']
        assert '157' not in s['srcbar'], s['srcbar']

        # 2) 온누리 탭: 개별 점포 목록·핀
        page.click('[data-benefit=onnuri]'); page.wait_for_timeout(900)
        s = state(page)
        print('2 온누리 탭', json.dumps(s, ensure_ascii=False))
        assert '개별 확인 2,068' in s['result'], s['result']
        assert s['zones'] == 44, s['zones']
        assert s['pror'] >= 50, s['pror']

        # 3) 온누리 시장 하나로 확대해 개별 핀 확인 (스크린샷)
        page.fill('#q', '온양온천'); page.wait_for_timeout(900)
        first = page.evaluate("""() => {
            const el = document.querySelector('.prow-b');
            if (!el) return null;
            return {name: el.querySelector('.pr-n')?.innerText, addr: el.querySelector('.pr-a')?.innerText};
        }""")
        print('   첫 점포', json.dumps(first, ensure_ascii=False))
        page.evaluate("document.querySelector('.prow-b')?.click()")
        page.wait_for_timeout(2200)
        pop = page.evaluate("() => document.querySelector('.leaflet-popup-content')?.innerText.replace(/\\n/g,' | ').slice(0,220) || 'NONE'")
        print('   점포 팝업', pop)
        pins = page.evaluate("() => document.querySelectorAll('.pin--onnuri').length")
        print('   현재 화면 개별 점포 핀', pins)
        page.screenshot(path=f'{SHOT}/v22-onnuri-pins.png')

        # 4) 구역 핀 클릭 → 반경 200m 원
        page.fill('#q', ''); page.wait_for_timeout(700)
        page.evaluate("document.querySelector('[data-kind=zone] .card-main')?.click()")
        page.wait_for_timeout(2200)
        circle = page.evaluate(r"""() => {
            const paths = [...document.querySelectorAll('path.leaflet-interactive')];
            const p = paths.map(e => e.getAttribute('d') || '');
            const pop = document.querySelector('.leaflet-popup-content')?.innerText.replace(/\\n/g,' | ') || '';
            return {paths: paths.length, hasArc: p.some(d => /[Aa]\d/.test(d)), radiusPx: (p[0]||'').slice(0,40), popup: pop.slice(0, 200)};
        }""")
        print('4 구역 반경 200m', json.dumps(circle, ensure_ascii=False))

        # 5) 착한가격·다자녀·백년가게 탭 색 구분
        for bname in ['chakhan', 'family', 'century']:
            page.click(f'[data-benefit={bname}]'); page.wait_for_timeout(700)
            st = state(page)
            print(f'5 {bname}', 'sw/cw', st['sw'], st['cw'], 'result', st['result'][:60])
        page.click('[data-benefit=all]'); page.wait_for_timeout(800)

        # 6) 기준 모달 (하단 버튼으로 열기)
        page.evaluate("document.querySelector('[data-open-src]')?.click()")
        page.wait_for_timeout(400)
        modal = page.evaluate("() => ({open: !document.getElementById('srcModal').hidden, txt: document.querySelector('.src-diff')?.innerText.slice(0,80)})")
        print('6 모달', json.dumps(modal, ensure_ascii=False))
        page.screenshot(path=f'{SHOT}/v22-modal.png')
        page.click('#srcClose')
        ctx.close()

        # 7) 모바일 390
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True, locale='ko-KR')
        page = ctx.new_page(); wire(page)
        page.goto(BASE, wait_until='networkidle'); wait_map(page)
        s = state(page)
        print('7 모바일', json.dumps(s, ensure_ascii=False))
        page.screenshot(path=f'{SHOT}/v22-mobile.png')
        for bname in ['onnuri', 'chakhan', 'family', 'century']:
            page.tap(f'[data-benefit={bname}]'); page.wait_for_timeout(800)
            st = state(page)
            print(f'   모바일 {bname} overflow', st['sw'] - st['cw'])
        page.tap('[data-benefit=onnuri]'); page.wait_for_timeout(900)
        page.screenshot(path=f'{SHOT}/v22-mobile-onnuri.png')
        ctx.close()

        # 8) 360px 소형 화면 넘침
        ctx = b.new_context(viewport={'width': 360, 'height': 760}, device_scale_factor=2,
                            is_mobile=True, has_touch=True, locale='ko-KR')
        page = ctx.new_page(); wire(page)
        page.goto(BASE, wait_until='networkidle'); wait_map(page)
        st = state(page)
        print('8 360px sw/cw', st['sw'], st['cw'], 'overflow', st['sw'] - st['cw'])
        ctx.close(); b.close()

    print('console errors', json.dumps(errors, ensure_ascii=False)[:2000])
    return 0 if not errors else 1


if __name__ == '__main__':
    sys.exit(main())
