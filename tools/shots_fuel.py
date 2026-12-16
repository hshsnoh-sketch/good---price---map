#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""주유 탭 로컬 시안 스크린샷 + 동작 점검 (로컬 전용, 배포 없음).

실행:
  LD_LIBRARY_PATH=/workspace/.local/chromium-deps/usr/lib/x86_64-linux-gnu \
    python3 tools/shots_fuel.py
결과: /workspace/browser/fuel-*.png + 표준출력 JSON 요약
"""
import functools
import http.server
import json
import os
import socketserver
import threading
import time

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = '/workspace/browser'
PORT = 8311
os.makedirs(OUT, exist_ok=True)

Handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
Handler.log_message = lambda *a, **k: None


class Quiet(socketserver.TCPServer):
    allow_reuse_address = True


def serve():
    httpd = Quiet(('127.0.0.1', PORT), Handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd


NOISE = ('openfreemap', 'AJAXError', 'Failed to fetch', 'Failed to load resource',
         'ERR_', 'net::', 'tile', 'maplibre', 'webgl', 'WebGL')


def clean_errors(errors):
    out = []
    for e in errors:
        if any(n.lower() in e.lower() for n in NOISE):
            continue
        out.append(e)
    return out


report = {}


def main():
    external = os.environ.get('FUEL_BASE_URL')
    httpd = None
    if external:
        base = external.rstrip('/')
    else:
        httpd = serve()
        time.sleep(0.6)
        base = f'http://127.0.0.1:{PORT}'
    with sync_playwright() as p:
        browser = p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader'])
        ctx = browser.new_context(viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
        page = ctx.new_page()
        errors = []
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(f'{base}/fuel.html', wait_until='load')
        page.wait_for_selector('#result-list .result-item', timeout=20000)
        page.wait_for_timeout(2500)

        def shot(name, full=False):
            path = os.path.join(OUT, name)
            page.screenshot(path=path, full_page=full)
            return path

        shots = {}
        shots['pc_all_gasoline'] = shot('fuel-pc-01-all-gasoline.png')
        report['initial_summary'] = page.inner_text('#results-summary')
        report['initial_stats'] = page.inner_text('#fuelStats')
        report['initial_sort_label'] = page.inner_text('#fuel-sort-label')
        report['initial_top_rows'] = page.eval_on_selector_all(
            '#result-list .result-item',
            "els => els.slice(0,8).map(e => e.innerText.replace(/\\n/g,' | '))")
        report['top_pins_initial'] = page.eval_on_selector_all(
            '.fuel-marker.is-top', 'els => els.map(e => e.textContent.trim())')
        report['normal_pins_initial'] = page.evaluate("document.querySelectorAll('.fuel-marker:not(.is-top)').length")
        report['legend'] = page.inner_text('.map-legend')
        report['nav_tabs_pc'] = page.eval_on_selector_all('.modes-in .mode', 'els => els.map(e => e.textContent.trim())')

        # PC — 아산 + 경유
        page.click('.seg-b[data-region="아산시"]')
        page.wait_for_timeout(1200)
        page.click('.chip[data-fuel="diesel"]')
        page.wait_for_timeout(1200)
        shots['pc_asan_diesel'] = shot('fuel-pc-02-asan-diesel.png')
        report['asan_diesel_summary'] = page.inner_text('#results-summary')
        report['asan_diesel_top'] = page.eval_on_selector_all(
            '#result-list .result-item',
            "els => els.slice(0,7).map(e => e.innerText.replace(/\\n/g,' | '))")
        report['asan_diesel_top_pins'] = page.eval_on_selector_all(
            '.fuel-marker.is-top', 'els => els.map(e => e.textContent.trim())')

        # PC — 전체 + 휘발유로 돌아와 첫 목록(TOP1) 클릭 → 팝업
        page.click('.seg-b[data-region="all"]')
        page.wait_for_timeout(1200)
        page.click('.chip[data-fuel="gasoline"]')
        page.wait_for_timeout(1000)
        page.click('#result-list .result-item')
        page.wait_for_timeout(1600)
        shots['pc_popup'] = shot('fuel-pc-03-popup-top1.png')
        shots['pc_full'] = shot('fuel-pc-06-full.png', full=True)
        pop = page.query_selector('.fuel-popup .leaflet-popup-content')
        report['popup_text'] = pop.inner_text() if pop else None
        report['popup_scroll'] = page.evaluate("""() => { const el=document.querySelector('.fuel-popup .leaflet-popup-content'); if(!el) return null; const cs=getComputedStyle(el); return {maxHeight:cs.maxHeight, overflowY:cs.overflowY, scrollH:el.scrollHeight, clientH:el.clientHeight}; }""")
        report['detail_text'] = page.inner_text('#fuel-detail')[:500]

        # PC — 조건(셀프) + 검색 (지역을 천안 서북으로 바꿔 지도도 결과에 맞추기)
        page.click('.seg-b[data-region="서북구"]')
        page.wait_for_timeout(1200)
        report['after_region_popup_closed'] = page.evaluate("!!document.querySelector('.fuel-popup')")
        page.click('.chip[data-condition="self"]')
        page.wait_for_timeout(800)
        page.fill('#fuel-search', '불당')
        page.wait_for_timeout(900)
        shots['pc_self_search'] = shot('fuel-pc-04-self-search.png')
        report['self_search_summary'] = page.inner_text('#results-summary')
        report['self_search_rows'] = page.eval_on_selector_all(
            '#result-list .result-item', "els => els.slice(0,5).map(e => e.innerText.replace(/\\n/g,' | '))")

        # PC — 비(非)TOP 목록 클릭 → 클러스터에서 핀 열기 확인
        page.fill('#fuel-search', '')
        page.wait_for_timeout(500)
        page.click('.chip[data-condition="self"]')
        page.wait_for_timeout(500)
        page.click('.chip[data-condition="self"]')
        page.wait_for_timeout(700)
        page.eval_on_selector_all('#result-list .result-item', "els => els[8] && els[8].click()")
        page.wait_for_timeout(2000)
        shots['pc_normal_popup'] = shot('fuel-pc-07-normal-popup.png')
        npop = page.query_selector('.fuel-popup .leaflet-popup-content')
        report['normal_popup_text'] = npop.inner_text()[:200] if npop else None

        # PC — 안내(모달)
        page.click('[data-map-footer="guide"]')
        page.wait_for_timeout(600)
        shots['pc_guide'] = shot('fuel-pc-05-guide.png')
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)

        report['pc_errors'] = clean_errors(errors)
        report['pc_console_all'] = errors
        report['shots'] = shots

        # 모바일 390×844
        m = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        mp = m.new_page()
        merr = []
        mp.on('console', lambda x: merr.append(x.text) if x.type == 'error' else None)
        mp.on('pageerror', lambda e: merr.append(str(e)))
        mp.goto(f'{base}/fuel.html', wait_until='load')
        mp.wait_for_selector('#result-list .result-item', timeout=20000)
        mp.wait_for_timeout(2500)
        mshots = {}
        mp.screenshot(path=os.path.join(OUT, 'fuel-mobile-01-top.png')); mshots['mobile_top'] = os.path.join(OUT, 'fuel-mobile-01-top.png')
        report['mobile_nav_fit'] = mp.evaluate("""() => {
          const tabs=[...document.querySelectorAll('.modes-in .mode-t')];
          return tabs.map(t => ({text:t.textContent, sw:t.scrollWidth, cw:t.clientWidth, fits:t.scrollWidth<=t.clientWidth, rect:Math.round(t.getBoundingClientRect().width)}));
        }""")
        report['mobile_nav_overflow'] = mp.evaluate("""() => { const el=document.querySelector('.modes-in'); return {sw:el.scrollWidth, cw:el.clientWidth}; }""")
        report['mobile_seg_fit'] = mp.evaluate("""() => { const el=document.querySelector('.fbar .seg'); const bs=[...el.querySelectorAll('.seg-b')]; return {segW:Math.round(el.getBoundingClientRect().width), sw:el.scrollWidth, cw:el.clientWidth, buttons:bs.map(b=>({t:b.textContent.trim(), w:Math.round(b.getBoundingClientRect().width), sw:b.scrollWidth, cw:b.clientWidth, h:Math.round(b.getBoundingClientRect().height)}))}; }""")
        report['mobile_map_height'] = mp.evaluate("""() => { const el=document.querySelector('.map-card'); return {h:Math.round(el.getBoundingClientRect().height), vh: window.innerHeight}; }""")
        report['mobile_legend_display'] = mp.evaluate("""() => getComputedStyle(document.querySelector('.map-legend')).display""")
        report['mobile_summary'] = mp.inner_text('#results-summary')

        # 모바일 — 목록 첫 카드 클릭 → 팝업
        mp.eval_on_selector('#result-list .result-item', 'el => el.click()')
        mp.wait_for_timeout(1800)
        mp.evaluate('window.scrollTo(0, 0)')
        mp.wait_for_timeout(400)
        mp.screenshot(path=os.path.join(OUT, 'fuel-mobile-02-popup.png')); mshots['mobile_popup'] = os.path.join(OUT, 'fuel-mobile-02-popup.png')
        mp_pop = mp.query_selector('.fuel-popup .leaflet-popup-content')
        report['mobile_popup_text'] = mp_pop.inner_text() if mp_pop else None
        report['mobile_popup_scroll'] = mp.evaluate("""() => { const el=document.querySelector('.fuel-popup .leaflet-popup-content'); if(!el) return null; const cs=getComputedStyle(el); return {maxHeight:cs.maxHeight, overflowY:cs.overflowY, scrollH:el.scrollHeight, clientH:el.clientHeight}; }""")

        # 모바일 — 상세/목록 보기까지 스크롤
        mp.evaluate('window.scrollTo(0, 620)')
        mp.wait_for_timeout(600)
        mp.screenshot(path=os.path.join(OUT, 'fuel-mobile-03-detail.png')); mshots['mobile_detail'] = os.path.join(OUT, 'fuel-mobile-03-detail.png')
        mp.evaluate('window.scrollTo(0, 1400)')
        mp.wait_for_timeout(500)
        mp.screenshot(path=os.path.join(OUT, 'fuel-mobile-04-list.png')); mshots['mobile_list'] = os.path.join(OUT, 'fuel-mobile-04-list.png')

        # 모바일 — 아산 선택(4칸 세그먼트 확인)
        mp.evaluate('window.scrollTo(0, 0)')
        mp.wait_for_timeout(300)
        mp.tap('.seg-b[data-region="아산시"]')
        mp.wait_for_timeout(1500)
        mp.screenshot(path=os.path.join(OUT, 'fuel-mobile-05-asan.png')); mshots['mobile_asan'] = os.path.join(OUT, 'fuel-mobile-05-asan.png')
        report['mobile_asan_summary'] = mp.inner_text('#results-summary')
        report['mobile_asan_top_pins'] = mp.eval_on_selector_all('.fuel-marker.is-top', 'els => els.map(e => e.textContent.trim())')

        # 360px 폭 확인 (작은 폰)
        s = browser.new_context(viewport={'width': 360, 'height': 740}, device_scale_factor=2, is_mobile=True, has_touch=True)
        sp = s.new_page()
        sp.goto(f'{base}/fuel.html', wait_until='load')
        sp.wait_for_selector('#result-list .result-item', timeout=20000)
        sp.wait_for_timeout(1500)
        sp.screenshot(path=os.path.join(OUT, 'fuel-small-360-top.png'))
        report['small360_nav_fit'] = sp.evaluate("""() => [...document.querySelectorAll('.modes-in .mode-t')].map(t => ({text:t.textContent, sw:t.scrollWidth, cw:t.clientWidth, fits:t.scrollWidth<=t.clientWidth}))""")
        report['small360_seg'] = sp.evaluate("""() => { const el=document.querySelector('.fbar .seg'); return {sw:el.scrollWidth, cw:el.clientWidth}; }""")

        report['mobile_errors'] = clean_errors(merr)
        report['mobile_shots'] = mshots
        browser.close()
    if httpd:
        httpd.shutdown()
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
