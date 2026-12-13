#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""웨이팅맛집(점심·저녁) 미리보기 스크린샷 + 동작 점검 (로컬 전용, 배포 없음).

실행:
  LD_LIBRARY_PATH=/workspace/.local/chromium-deps/usr/lib/x86_64-linux-gnu \
  python3 tools/shots_waiting.py
결과: downloads/map_waiting_preview/*.png + 표준출력 JSON(카드 수·콘솔 오류)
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
OUT = os.path.join('/workspace', 'downloads', 'map_waiting_preview')
PORT = 8302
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

report = {}


def main():
    httpd = serve()
    time.sleep(0.6)
    with sync_playwright() as p:
        browser = p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader'])
        ctx = browser.new_context(viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
        page = ctx.new_page()
        errors = []
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errors.append(str(e)))

        page.goto(f'http://127.0.0.1:{PORT}/index.html?mode=tasty', wait_until='load')
        page.wait_for_selector('#list .card--tasty', timeout=20000)
        page.wait_for_timeout(1200)

        def shot(name):
            page.screenshot(path=os.path.join(OUT, name))

        # 1) PC — 전체 칩 순서
        shot('preview-pc-tasty-all.png')
        report['pc_chip_order'] = page.eval_on_selector_all(
            '.tchip', 'els => els.map(e => e.textContent.trim())')
        report['pc_all_cards'] = page.eval_on_selector_all('#list .card--tasty', 'e => e.length')

        # 2) PC — 웨이팅맛집(점심)
        page.click('.tchip[data-cert="waitlunch"]')
        page.wait_for_timeout(900)
        shot('preview-pc-lunch-waiting.png')
        report['pc_lunch'] = {
            'cards': page.eval_on_selector_all('#list .card--tasty', 'e => e.length'),
            'sub_hidden': page.eval_on_selector('#waitSub', 'e => !!e.hidden'),
            'note_hidden': page.eval_on_selector('#tastySourceNote', 'e => !!e.hidden'),
            'result_line': page.inner_text('#resultLine'),
            'notice': page.inner_text('#notice'),
            'first_cards': page.eval_on_selector_all(
                '#list .card--tasty .c-name', 'e => e.slice(0,6).map(x => x.textContent)'),
            'waits': page.eval_on_selector_all(
                '#list .card--tasty .t-wait', 'e => e.slice(0,6).map(x => x.textContent.trim())'),
            'pins': page.evaluate('document.querySelectorAll(".t-pin--wait").length'),
            'legend': page.inner_text('#mapLegendTasty'),
        }

        # 3) PC — 대기 10팀 이상
        page.click('.wchip[data-wband="10"]')
        page.wait_for_timeout(700)
        report['pc_lunch_10plus'] = {
            'cards': page.eval_on_selector_all('#list .card--tasty', 'e => e.length'),
            'names': page.eval_on_selector_all('#list .card--tasty .c-name', 'e => e.map(x => x.textContent)'),
            'wait_badges': page.eval_on_selector_all('#list .card--tasty .badge--wait',
                                                     'e => e.map(x => x.textContent)'),
            'result_line': page.inner_text('#resultLine'),
        }

        # 4) PC — 웨이팅맛집(저녁) + 5~9팀
        page.click('.tchip[data-cert="waitdinner"]')
        page.wait_for_timeout(700)
        page.click('.wchip[data-wband="5-9"]')
        page.wait_for_timeout(700)
        report['pc_dinner_5_9'] = {
            'cards': page.eval_on_selector_all('#list .card--tasty', 'e => e.length'),
            'wait_badges': page.eval_on_selector_all('#list .card--tasty .badge--wait',
                                                     'e => e.map(x => x.textContent)'),
            'result_line': page.inner_text('#resultLine'),
        }

        # 5) PC — 카드 하나 눌러 팝업(점심·저녁 대기 + 플랫폼 링크)
        page.click('.tchip[data-cert="waitlunch"]')
        page.wait_for_timeout(600)
        page.click('#list .card--tasty .card-main')
        page.wait_for_timeout(1400)
        pop = page.eval_on_selector_all('.leaflet-popup .pop', 'e => e.map(x => x.innerText)')
        report['popup'] = pop[0][:400] if pop else None
        shot('preview-pc-lunch-waiting-popup.png')

        # 6) 안내(모달) — 웨이팅맛집 설명
        page.click('[data-map-footer="guide"]')
        page.wait_for_timeout(700)
        shot('preview-pc-guide.png')
        gtxt = page.eval_on_selector_all('.site-guide-table tr', 'e => e.map(x => x.innerText)')
        report['guide_rows'] = [t for t in gtxt if '웨이팅' in t]
        page.keyboard.press('Escape')
        page.wait_for_timeout(400)

        # 7) 모바일 — 점심 / 저녁
        m = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                                is_mobile=True, has_touch=True)
        mp = m.new_page()
        merr = []
        mp.on('console', lambda x: merr.append(x.text) if x.type == 'error' else None)
        mp.on('pageerror', lambda e: merr.append(str(e)))
        mp.goto(f'http://127.0.0.1:{PORT}/index.html?mode=tasty', wait_until='load')
        mp.wait_for_selector('#list .card--tasty', timeout=20000)
        mp.wait_for_timeout(1200)
        mp.screenshot(path=os.path.join(OUT, 'preview-mobile-tasty-all.png'))
        mp.evaluate('window.scrollTo(0, 0)')
        mp.wait_for_timeout(300)
        mp.click('.tchip[data-cert="waitlunch"]')
        mp.wait_for_timeout(900)
        mp.evaluate('window.scrollTo(0, 0)')
        mp.wait_for_timeout(300)
        mp.screenshot(path=os.path.join(OUT, 'preview-mobile-lunch-waiting.png'))
        mp.eval_on_selector('#listPane', 'e => e.scrollIntoView({block: "start"})')
        mp.wait_for_timeout(600)
        mp.screenshot(path=os.path.join(OUT, 'preview-mobile-lunch-waiting-list.png'))
        report['mobile_lunch'] = {
            'cards': mp.eval_on_selector_all('#list .card--tasty', 'e => e.length'),
            'hscroll': mp.evaluate('''() => {
              const l = document.querySelector('[aria-label="맛집 인증 필터"]');
              return {scrollWidth: l.scrollWidth, clientWidth: l.clientWidth,
                      overflowX: getComputedStyle(l).overflowX,
                      more: !document.querySelector('[aria-label="인증 더 보기"]').hidden};
            }'''),
            'body_overflow': mp.evaluate('document.documentElement.scrollWidth > window.innerWidth'),
        }
        mp.evaluate('window.scrollTo(0, 0)')
        mp.wait_for_timeout(300)
        mp.click('.tchip[data-cert="waitdinner"]')
        mp.wait_for_timeout(900)
        mp.evaluate('window.scrollTo(0, 0)')
        mp.wait_for_timeout(300)
        mp.screenshot(path=os.path.join(OUT, 'preview-mobile-dinner-waiting.png'))
        mp.eval_on_selector('#listPane', 'e => e.scrollIntoView({block: "start"})')
        mp.wait_for_timeout(600)
        mp.screenshot(path=os.path.join(OUT, 'preview-mobile-dinner-waiting-list.png'))
        mp.eval_on_selector('#controls', 'e => e.scrollIntoView({block: "start"})')
        mp.wait_for_timeout(400)
        report['mobile_dinner'] = {
            'cards': mp.eval_on_selector_all('#list .card--tasty', 'e => e.length'),
        }
        mp.click('.wchip[data-wband="10"]')
        mp.wait_for_timeout(700)
        mp.screenshot(path=os.path.join(OUT, 'preview-mobile-dinner-10plus.png'))
        report['mobile_dinner_10plus'] = mp.eval_on_selector_all('#list .card--tasty', 'e => e.length')

        report['console_errors'] = [e for e in (errors + merr) if not any(n in e for n in NOISE)]
        report['console_errors_raw_count'] = len(errors + merr)
        browser.close()
    httpd.shutdown()
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
