#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.2 검증: 모드 전환 탭을 히어로 최상단으로 이동 — 데스크톱·모바일 콘솔 오류 0, 가로 넘침 0."""
import functools, json, os, sys, threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get('PORT', '8012'))
BASE = os.environ.get('BASE', f'http://127.0.0.1:{PORT}/')
OUT = '/workspace/screenshots'
os.makedirs(OUT, exist_ok=True)


def wait_map(page):
    page.wait_for_function("() => document.querySelectorAll('.leaflet-tile-loaded').length > 4", timeout=30000)
    page.wait_for_timeout(1200)


def probe(page):
    return page.evaluate("""() => {
      const r = (s) => { const e = document.querySelector(s); if (!e) return null;
        const b = e.getBoundingClientRect(); return {top: Math.round(b.top), left: Math.round(b.left),
          w: Math.round(b.width), h: Math.round(b.height)}; };
      const cs = (s) => { const e = document.querySelector(s); if (!e) return null;
        const c = getComputedStyle(e); return {bg: c.backgroundColor, color: c.color, border: c.borderColor,
          radius: c.borderRadius, size: c.fontSize, weight: c.fontWeight}; };
      return {
        bar: r('.modes'), badge: r('.banner .era'), h1: r('.banner h1'),
        controls: r('#controls'), map: r('#map'),
        tabMoney: r('[data-mode=money]'), tabTasty: r('[data-mode=tasty]'),
        styleOn: cs('[data-mode=money]'), styleOff: cs('[data-mode=tasty]'),
        on: document.querySelector('.mode.is-on')?.dataset.mode,
        modeS: getComputedStyle(document.querySelector('.mode-s')).display,
        modeBarInBanner: !!document.querySelector('.banner > .modes'),
        modesBeforeBadge: (() => { const m = document.querySelector('.modes'), b = document.querySelector('.banner .era');
          return !!(m && b && (m.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING)); })(),
        ctrlH: getComputedStyle(document.documentElement).getPropertyValue('--controls-h').trim(),
        scrollW: document.documentElement.scrollWidth, clientW: document.documentElement.clientWidth,
        bodyScrollW: document.body.scrollWidth, docH: document.documentElement.scrollHeight
      };
    }""")


def serve():
    h = functools.partial(SimpleHTTPRequestHandler, directory=ROOT)
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def main():
    errors, overflow, info = [], [], {}
    srv = serve()
    with sync_playwright() as p:
        b = p.chromium.launch()

        # ── 데스크톱 1440 ──
        ctx = b.new_context(viewport={'width': 1440, 'height': 900}, locale='ko-KR')
        page = ctx.new_page()
        page.on('console', lambda m: errors.append('D-CONSOLE: ' + m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errors.append('D-PAGEERROR: ' + str(e)))
        page.goto(BASE, wait_until='networkidle')
        wait_map(page)
        info['desktop'] = probe(page)
        page.screenshot(path=f'{OUT}/v32-top-tabs-desktop.png')
        page.click('[data-mode=tasty]')
        page.wait_for_timeout(2200)
        wait_map(page)
        info['desktopTasty'] = probe(page)
        page.screenshot(path=f'{OUT}/v32-top-tabs-desktop-tasty.png')
        page.click('[data-mode=money]')
        page.wait_for_timeout(1600)
        ctx.close()

        # ── 모바일 390 ──
        ctx2 = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                             is_mobile=True, has_touch=True, locale='ko-KR')
        page2 = ctx2.new_page()
        page2.on('console', lambda m: errors.append('M-CONSOLE: ' + m.text) if m.type == 'error' else None)
        page2.on('pageerror', lambda e: errors.append('M-PAGEERROR: ' + str(e)))
        page2.goto(BASE, wait_until='networkidle')
        wait_map(page2)
        info['mobile'] = probe(page2)
        page2.screenshot(path=f'{OUT}/v32-top-tabs-mobile.png')
        # 탭 전환 + 스크롤 시 상단 고정 확인
        page2.click('[data-mode=tasty]')
        page2.wait_for_timeout(2200)
        wait_map(page2)
        info['mobileTasty'] = probe(page2)
        page2.screenshot(path=f'{OUT}/v32-top-tabs-mobile-tasty.png')
        # 지도 크게(맵 상단이 모드 바+필터 아래로)
        page2.click('[data-mode=money]')
        page2.wait_for_timeout(1500)
        page2.click('#viewToggle')
        page2.wait_for_timeout(900)
        info['mobileMapLarge'] = page2.evaluate("""() => {
          const mp = document.querySelector('.map-pane').getBoundingClientRect();
          const ct = document.querySelector('#controls').getBoundingClientRect();
          const md = document.querySelector('.modes').getBoundingClientRect();
          return {mapTop: Math.round(mp.top), controlsBottom: Math.round(ct.bottom),
                  modesTop: Math.round(md.top), modesBottom: Math.round(md.bottom),
                  ctrlH: getComputedStyle(document.documentElement).getPropertyValue('--controls-h').trim()};
        }""")
        page2.screenshot(path=f'{OUT}/v32-top-tabs-mobile-maplarge.png')
        page2.click('#viewToggle')
        page2.wait_for_timeout(700)
        ctx2.close()
        b.close()
    srv.shutdown()

    for k, v in info.items():
        print(k, json.dumps(v, ensure_ascii=False))
        if isinstance(v, dict) and v.get('scrollW') and v['scrollW'] > v['clientW'] + 1:
            overflow.append((k, v['scrollW'], v['clientW']))
    print('errors', len(errors))
    for e in errors[:12]:
        print('  ', e[:300])
    print('overflow', overflow)
    return 1 if errors or overflow else 0


if __name__ == '__main__':
    sys.exit(main())
