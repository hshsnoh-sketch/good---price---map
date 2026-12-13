#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""지도 핀 클릭 → 정보창(팝업) 유지 회귀 테스트 (Playwright).

배경: 정보창을 마커에 bindPopup으로 매달면, 정보창이 열리며 지도가 autoPan으로 움직일 때
Leaflet.MarkerCluster가 화면 밖으로 밀린 마커를 removeLayer 하면서 팝업까지 닫혀
"핀을 누르면 정보창이 열리자마자 꺼지는" 증상이 났다(2026-12-04 제보).
정보창을 지도에 직접 띄우도록 고친 뒤, 아래를 실제 브라우저로 확인한다.

  1) 모바일 390×844(터치) · 데스크톱 1280×900, 우리동네 할인 지도 · 맛있는 지도
  2) 핀을 누르고 1초 뒤에도 정보창이 열려 있는지 (핵심 회귀 항목)
  3) 핀을 누른 직후(300ms) 들어오는 지도 클릭(모바일 고스트 탭)으로 닫히지 않는지
  4) 일부러 지도 빈 곳을 누르면(900ms 뒤) 닫히는지 — 닫기 동작은 유지
  5) 클러스터를 눌러 확대한 뒤 핀을 눌러도 정보창이 유지되는지
  6) 콘솔 오류 0

실행: python3 tools/test_pin_popup.py
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

_SYSROOT = '/workspace/tmp/sysroot/usr/lib/x86_64-linux-gnu'
if os.path.isdir(_SYSROOT):
    os.environ['LD_LIBRARY_PATH'] = _SYSROOT + ((':' + os.environ['LD_LIBRARY_PATH']) if os.environ.get('LD_LIBRARY_PATH') else '')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8792
SEL = {
    'money': '.pin--chakhan, .pin--both, .pin--onnuri, .pin--family, .pin--market, .pin--zone',
    'tasty': '.t-pin',
}


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(('127.0.0.1', PORT), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def pins(page, sel):
    return page.eval_on_selector_all(sel, """els => els.map(el => {
        const r = el.getBoundingClientRect();
        const x = r.x + r.width / 2, y = r.y + r.height / 2;
        const top = document.elementFromPoint(x, y);
        return {x: x, y: y, hit: !!top && el.contains(top), title: el.getAttribute('title') || ''};
    })""")


def popup_count(page):
    return page.evaluate("() => document.querySelectorAll('.leaflet-popup').length")


def popup_text(page):
    return page.evaluate("() => (document.querySelector('.leaflet-popup-content') || {}).innerText || ''")


def main():
    from playwright.sync_api import sync_playwright

    httpd = serve()
    fails = []

    def check(name, cond, got=''):
        print(('  OK  ' if cond else ' FAIL ') + name + ('' if cond else f'   [{got}]'))
        if not cond:
            fails.append(name)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=['--no-sandbox', '--disable-dev-shm-usage'])
            for mode, sel in SEL.items():
                for label, w, h, mobile in (('mobile', 390, 844, True), ('desktop', 1280, 900, False)):
                    ctx = browser.new_context(viewport={'width': w, 'height': h}, has_touch=mobile,
                                              is_mobile=mobile, locale='ko-KR',
                                              device_scale_factor=2 if mobile else 1)
                    page = ctx.new_page()
                    errors = []
                    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
                    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
                    url = f'http://127.0.0.1:{PORT}/?mode={mode}'
                    tag = f'[{mode} · {label}]'

                    def open_page():
                        page.goto(url, wait_until='domcontentloaded')
                        page.wait_for_function('selector => document.querySelectorAll(selector).length > 0', arg=sel, timeout=30000)
                        page.wait_for_timeout(2200)

                    def tap(x, y):
                        if mobile:
                            page.touchscreen.tap(x, y)
                        else:
                            page.mouse.click(x, y)

                    def first_pin():
                        found = [x for x in pins(page, sel) if x['hit']]
                        return found[0] if found else None

                    def empty_point():
                        # 정보창·핀·범례·힌트가 아닌 '진짜 지도' 위의 빈 지점을 찾는다 (정보창이 지도를
                        # 거의 덮는 모바일 390px에서도 지도 클릭 지점을 확보하기 위해 격자로 훑는다)
                        return page.eval_on_selector('#map', """el => {
                            const r = el.getBoundingClientRect();
                            for (let fy = 0.12; fy <= 0.9; fy += 0.1) {
                                for (let fx = 0.1; fx <= 0.92; fx += 0.1) {
                                    const x = r.x + r.width * fx, y = r.y + r.height * fy;
                                    const t = document.elementFromPoint(x, y);
                                    if (!t) continue;
                                    if (t.closest('.leaflet-popup, .leaflet-marker-icon, .cluster, .map-legend, .map-hint, .map-fab, button, a')) continue;
                                    if (t.closest('#map')) return {x: x, y: y};
                                }
                            }
                            return null;
                        }""")

                    # 1) 핀 탭 → 1초 뒤에도 정보창이 열려 있는가
                    open_page()
                    pin = first_pin()
                    check(f'{tag} 핀을 누를 수 있음', pin is not None, 'no visible pin')
                    if pin:
                        tap(pin['x'], pin['y'])
                        page.wait_for_timeout(150)
                        early = popup_count(page)
                        page.wait_for_timeout(900)
                        after1s = popup_count(page)
                        page.wait_for_timeout(600)
                        after15s = popup_count(page)
                        txt = popup_text(page).strip()
                        check(f'{tag} 핀 탭 → 정보창 열림', early >= 1, early)
                        check(f'{tag} 핀 탭 1초 뒤에도 정보창 유지', after1s >= 1, after1s)
                        check(f'{tag} 핀 탭 1.5초 뒤에도 정보창 유지', after15s >= 1, after15s)
                        check(f'{tag} 정보창에 내용이 보임', len(txt) > 3, txt[:40])

                    # 2) 핀 탭 직후(300ms) 같은 자리에 한 번 더 — 모바일에서 한 번 탭이 두 번의
                    #    click(터치 + 고스트 탭)으로 들어와도 정보창이 닫히지 않아야 함
                    open_page()
                    pin = first_pin()
                    if pin:
                        tap(pin['x'], pin['y'])
                        page.wait_for_timeout(300)
                        tap(pin['x'], pin['y'])
                        page.wait_for_timeout(900)
                        check(f'{tag} 핀 직후 같은 자리 재탭(고스트 탭)에도 정보창 유지',
                              popup_count(page) >= 1, popup_count(page))

                    # 3) 핀 탭 후 900ms 뒤 지도 빈 곳 클릭 — 닫히는 것이 정상
                    open_page()
                    pin = first_pin()
                    if pin:
                        tap(pin['x'], pin['y'])
                        page.wait_for_timeout(900)
                        opened = popup_count(page)
                        empty = empty_point() or {'x': pin['x'] + 60, 'y': pin['y'] - 80}
                        tap(empty['x'], empty['y'])
                        page.wait_for_timeout(700)
                        check(f'{tag} 지도 빈 곳을 누르면 정보창이 닫힘', opened >= 1 and popup_count(page) == 0,
                              f'opened={opened} now={popup_count(page)}')

                    # 4) 클러스터 클릭 → 확대 → 핀 클릭 → 정보창 유지
                    open_page()
                    clusters = page.eval_on_selector_all('.cluster', """els => els.map(el => {
                        const r = el.getBoundingClientRect();
                        return {x: r.x + r.width / 2, y: r.y + r.height / 2};
                    })""")
                    if clusters:
                        c = clusters[len(clusters) // 2]
                        page.mouse.click(c['x'], c['y'])
                        page.wait_for_timeout(1400)
                    pin = first_pin()
                    if pin:
                        tap(pin['x'], pin['y'])
                        page.wait_for_timeout(1000)
                        check(f'{tag} 클러스터 확대 후 핀 탭 → 정보창 유지', popup_count(page) >= 1, popup_count(page))
                    else:
                        check(f'{tag} 클러스터 확대 후 핀 탭 → 정보창 유지', False, 'no pin after cluster')

                    # 범례 표시 여부 확인: 모바일은 숨김, 데스크톱은 유지
                    legend_shown = page.evaluate(
                        "() => [...document.querySelectorAll('.map-legend')].some(e => e.offsetParent !== null)")
                    if mobile:
                        check(f'{tag} 모바일: 지도 안 범례 숨김', legend_shown is False, legend_shown)
                    else:
                        check(f'{tag} 데스크톱: 지도 안 범례 유지', legend_shown is True, legend_shown)

                    check(f'{tag} 콘솔 오류 0', len(errors) == 0, errors[:2])
                    ctx.close()
            browser.close()
    finally:
        httpd.shutdown()

    print()
    if fails:
        print(f'실패: {len(fails)}')
        for f in fails:
            print('  -', f)
        return 1
    print('전체 통과')
    return 0


if __name__ == '__main__':
    sys.exit(main())
