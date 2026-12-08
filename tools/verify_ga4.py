#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GA4(G-WZ8F4ZRRYD) 태그 점검 — 7개 화면의 gtag 적재·전화/길찾기 이벤트·콘솔 오류·가로 넘침.

사용:
  python3 tools/verify_ga4.py           # 로컬 7개 화면
  python3 tools/verify_ga4.py --live    # GitHub Pages 라이브 7개 화면
"""
import functools
import http.server
import os
import socketserver
import sys
import threading
import time

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKSPACE = os.path.dirname(ROOT)
PORT = 8289
LIVE = '--live' in sys.argv

LOCAL_PAGES = [
    ('할인', 'good-price-map/index.html'),
    ('맛집', 'good-price-map/index.html?mode=tasty'),
    ('주차', 'good-price-map/parking.html'),
    ('병원·약국', 'good-price-map/medical.html'),
    ('응모', 'good-price-map/entries/index.html'),
    ('혜택', 'good-price-map/benefits/index.html'),
    ('학원(edu)', 'edu-map/index.html'),
]
LIVE_PAGES = [
    ('할인', 'https://hshsnoh-sketch.github.io/good---price---map/'),
    ('맛집', 'https://hshsnoh-sketch.github.io/good---price---map/?mode=tasty'),
    ('주차', 'https://hshsnoh-sketch.github.io/good---price---map/parking.html'),
    ('병원·약국', 'https://hshsnoh-sketch.github.io/good---price---map/medical.html'),
    ('응모', 'https://hshsnoh-sketch.github.io/good---price---map/entries/'),
    ('혜택', 'https://hshsnoh-sketch.github.io/good---price---map/benefits/'),
    ('학원(edu)', 'https://hshsnoh-sketch.github.io/edu-map/'),
]
PAGES = LIVE_PAGES if LIVE else LOCAL_PAGES


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=WORKSPACE)
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def url_of(rel):
    if rel.startswith('http'):
        return rel
    return f'http://127.0.0.1:{PORT}/{rel}'


PROBE = """
() => {
  const out = {script: null, gtag: typeof window.gtag, layers: []};
  const s = document.querySelector('script[src*="googletagmanager.com/gtag/js?id=G-WZ8F4ZRRYD"]');
  out.script = !!s;
  // 전화·길찾기 클릭 이벤트 위임 확인 (합성 클릭 — 실제 이동은 하지 않음)
  const fire = (href) => {
    const a = document.createElement('a');
    a.href = href;
    a.textContent = 'probe';
    document.body.appendChild(a);
    a.dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true, view: window}));
    a.remove();
  };
  fire('tel:041-000-0000');
  fire('https://map.naver.com/p/search/probe');
  fire('https://map.kakao.com/link/search/probe');
  out.layers = (window.dataLayer || []).map(a => Array.prototype.slice.call(a).map(String));
  out.scroll = [document.documentElement.scrollWidth, window.innerWidth];
  return out;
}
"""


def main():
    httpd = None if LIVE else serve()
    if httpd:
        time.sleep(.3)
    fails, rows = [], []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for label, rel in PAGES:
                url = url_of(rel)
                for width, height in ((1440, 1000), (390, 844)):
                    ctx = browser.new_context(viewport={'width': width, 'height': height}, locale='ko-KR')
                    page = ctx.new_page()
                    errs = []
                    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
                    page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
                    try:
                        page.goto(url, wait_until='networkidle', timeout=45000)
                        page.wait_for_timeout(1200)
                        probe = page.evaluate(PROBE)
                    except Exception as e:                      # noqa: BLE001
                        fails.append(f'{label} {width}px 열기 실패: {e}')
                        ctx.close()
                        continue
                    layered = any(row[:2] == ['config', 'G-WZ8F4ZRRYD'] for row in probe['layers'])
                    evs = set(probe['layers'][i][1] for i in range(len(probe['layers']))
                              if probe['layers'][i][:1] == ['event'])
                    overflow = probe['scroll'][0] - probe['scroll'][1]
                    ok = (probe['script'] and probe['gtag'] == 'function' and layered
                          and {'tel_click', 'directions_click'} <= evs
                          and not errs and overflow <= 0)
                    rows.append((label, width, probe['script'], layered, sorted(
                        e for e in evs if e in ('tel_click', 'directions_click')), overflow, errs))
                    if not ok:
                        fails.append(f'{label} {width}px: script={probe["script"]} gtag={probe["gtag"]} '
                                     f'config={layered} events={sorted(evs)} overflow={overflow} errs={errs}')
                    ctx.close()
            browser.close()
    finally:
        if httpd:
            httpd.shutdown()

    print(('── 라이브 점검 ──' if LIVE else '── 로컬 점검 ──'))
    for label, width, script, layered, evs, overflow, errs in rows:
        print(f"  {label:<9} {width}px  스크립트={'O' if script else 'X'} config={'O' if layered else 'X'} "
              f"이벤트={','.join(evs) or '-'} 넘침={overflow} 콘솔오류={len(errs)}")
    print()
    if fails:
        for f in fails:
            print('  ✗', f)
        print(f'✗ 실패 {len(fails)}건')
        return 1
    print('✓ 7개 화면 GA4 점검 통과')
    return 0


if __name__ == '__main__':
    sys.exit(main())
