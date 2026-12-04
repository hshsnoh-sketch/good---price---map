#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PC 해상도(1280×800 · 1440×900)에서 세이지 디자인·캐시 무력화가 실제로 적용되는지 확인.

사용:
  python3 tools/check_design.py                 # 로컬(localhost) 두 사이트
  python3 tools/check_design.py --live          # GitHub Pages 라이브 두 사이트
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

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PORT = 8799
EDU_PORT = 8800
SAGE_BG = 'rgb(242, 242, 233)'      # #f2f2e9
SAGE_GREEN = 'rgb(47, 107, 83)'     # #2f6b53

PAGES = [
    ('good-price-map', '/', {'local': f'http://127.0.0.1:{PORT}/',
                             'live': 'https://hshsnoh-sketch.github.io/good---price---map/'}),
    ('good-price-map tasty', '/?mode=tasty', {'local': f'http://127.0.0.1:{PORT}/?mode=tasty',
                                              'live': 'https://hshsnoh-sketch.github.io/good---price---map/?mode=tasty'}),
    ('edu-map', '/', {'local': f'http://127.0.0.1:{EDU_PORT}/',
                      'live': 'https://hshsnoh-sketch.github.io/edu-map/'}),
]


def serve(root, port):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(('127.0.0.1', port), functools.partial(Quiet, directory=root))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


PROBE = """() => {
  const cs = (el) => el ? getComputedStyle(el) : null;
  const css = [...document.querySelectorAll('link[rel=stylesheet]')].map(l => l.getAttribute('href'));
  const scripts = [...document.querySelectorAll('script[src]')].map(s => s.getAttribute('src'));
  const mode = document.querySelector('.mode.is-on') || document.querySelector('.mode');
  const chip = document.querySelector('.chip.is-on, .tchip.is-on, .chip');
  const canvas = document.querySelector('#map .maplibregl-canvas');
  const stylesheetLoaded = css.some(h => (h || '').includes('style.css'));
  return {
    bodyBg: cs(document.body).backgroundColor,
    bannerBg: cs(document.querySelector('.banner')).backgroundColor,
    bannerImage: cs(document.querySelector('.banner')).backgroundImage.slice(0, 120),
    modeBg: mode ? cs(mode).backgroundColor : null,
    modeColor: mode ? cs(mode).color : null,
    chipColor: chip ? cs(chip).color : null,
    chipBorder: chip ? cs(chip).borderColor : null,
    cssHrefs: css,
    scripts: scripts,
    hasVectorCanvas: !!canvas,
    canvasSize: canvas ? [canvas.clientWidth, canvas.clientHeight] : null,
    title: document.title,
    h1Color: (document.querySelector('h1') ? cs(document.querySelector('h1')).color : null),
  };
}"""


def main():
    live = '--live' in sys.argv
    from playwright.sync_api import sync_playwright

    servers = []
    if not live:
        servers.append(serve(ROOT, PORT))
        servers.append(serve('/workspace/edu-map', EDU_PORT))

    fails = []
    info = {}

    def check(name, cond, got=''):
        print(('  OK  ' if cond else ' FAIL ') + name + ('' if cond else f'   [{got}]'))
        if not cond:
            fails.append(name)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=['--no-sandbox', '--disable-dev-shm-usage'])
            for label, path, urls in PAGES:
                url = urls['live' if live else 'local']
                if not url:
                    continue
                for w, h, shot in ((1280, 800, '1280x800'), (1440, 900, '1440x900')):
                    ctx = browser.new_context(viewport={'width': w, 'height': h}, locale='ko-KR')
                    page = ctx.new_page()
                    errors = []
                    page.on('pageerror', lambda e: errors.append(str(e)))
                    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
                    page.goto(url, wait_until='networkidle')
                    page.wait_for_timeout(4500)
                    d = page.evaluate(PROBE)
                    info[f'{label} {shot}'] = d
                    print(f'[{label} {w}×{h}] body={d["bodyBg"]} banner={d["bannerBg"]} mode={d["modeBg"]} chip={d["chipColor"]} canvas={d["hasVectorCanvas"]}')
                    check(f'[{label} {w}×{h}] 배경 세이지 #f2f2e9', d['bodyBg'] == SAGE_BG, d['bodyBg'])
                    check(f'[{label} {w}×{h}] style.css 캐시 무력화(?v=)', any('style.css?v=' in (x or '') for x in d['cssHrefs']), d['cssHrefs'])
                    check(f'[{label} {w}×{h}] app.js 캐시 무력화(?v=)', any('app.js?v=' in (x or '') for x in d['scripts']), d['scripts'])
                    check(f'[{label} {w}×{h}] OpenFreeMap 벡터 지도 캔버스', d['hasVectorCanvas'], d['canvasSize'])
                    check(f'[{label} {w}×{h}] 콘솔 오류 0', len(errors) == 0, errors[:2])
                    out = os.path.join('/workspace/downloads', f'design-{"live" if live else "local"}-{label.split()[0]}-{shot}.png')
                    page.screenshot(path=out)
                    ctx.close()
            browser.close()
    finally:
        for s in servers:
            s.shutdown()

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
