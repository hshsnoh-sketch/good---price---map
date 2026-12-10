#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.3 검증 — 최상단 3개 지도 탭(돈아끼는·맛있는·교육) + ?mode=tasty.

데스크톱 1440 · 모바일 390에서
  · 탭 3개가 한 줄에 같은 높이로 들어가고 글자가 잘리지 않는지(줄바꿈·가로 넘침 0)
  · 가로 스크롤이 생기지 않는지
  · 탭 클릭으로 돈아끼는↔맛있는 전환이 되는지, 🎓 탭이 edu-map으로 가는 링크인지
  · ?mode=tasty 로 들어오면 처음부터 맛있는 지도인지
  · 콘솔 오류 0
을 확인하고 모바일 스크린샷을 남긴다.
"""
import functools, json, os, sys, threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

# 이 작업 환경의 Chromium은 sysroot 라이브러리가 필요합니다.
_SYSROOT = '/workspace/tmp/sysroot/usr/lib/x86_64-linux-gnu'
if os.path.isdir(_SYSROOT):
    os.environ['LD_LIBRARY_PATH'] = _SYSROOT + ((':' + os.environ['LD_LIBRARY_PATH']) if os.environ.get('LD_LIBRARY_PATH') else '')

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get('PORT', '8013'))
BASE = os.environ.get('BASE', f'http://127.0.0.1:{PORT}/')
OUT = '/workspace/screenshots'
EDU = 'https://hshsnoh-sketch.github.io/edu-map/'
os.makedirs(OUT, exist_ok=True)


def serve():
    h = functools.partial(SimpleHTTPRequestHandler, directory=ROOT)
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


PROBE = """() => {
  const bar = document.querySelector('.modes');
  const tabs = [...document.querySelectorAll('.modes .mode')];
  const rect = (e) => { const b = e.getBoundingClientRect(); return {top: Math.round(b.top), left: Math.round(b.left),
    right: Math.round(b.right), w: Math.round(b.width), h: Math.round(b.height)}; };
  return {
    n: tabs.length,
    labels: tabs.map(t => t.innerText.replace(/\\s+/g, ' ').trim()),
    hrefs: tabs.map(t => t.getAttribute('href')),
    dataModes: tabs.map(t => t.dataset.mode || null),
    on: document.querySelector('.modes .mode.is-on')?.dataset.mode || null,
    tops: tabs.map(t => Math.round(t.getBoundingClientRect().top)),
    truncated: tabs.map(t => { const s = t.querySelector('.mode-t') || t; return s.scrollWidth - s.clientWidth; }),
    bar: bar ? rect(bar) : null,
    barOverflow: bar ? bar.scrollWidth - bar.clientWidth : null,
    barInBannerFirst: (() => { const b = document.querySelector('.banner'); if (!b) return null;
      return b.firstElementChild === bar; })(),
    h1Top: Math.round(document.querySelector('.banner h1').getBoundingClientRect().top),
    ctrlH: getComputedStyle(document.documentElement).getPropertyValue('--controls-h').trim(),
    scrollW: document.documentElement.scrollWidth, clientW: document.documentElement.clientWidth,
    bodyMode: document.body.className
  };
}"""


MAP_READY = """() => {
  const map = window.__parkingMap;
  if (map) {
    const layer = Object.values(map._layers).find(x => x._glMap);
    if (layer) return layer._glMap.isStyleLoaded() && layer._glMap.isSourceLoaded('openmaptiles');
  }
  return !!document.querySelector('.maplibregl-canvas') || document.querySelectorAll('.leaflet-tile-loaded').length > 3;
}"""


def wait_map(page):
    # 벡터 타일(Warm Sage)이라 leaflet 래스터 타일 대신 스타일·소스 로드를 기다린다.
    try:
        page.wait_for_function(MAP_READY, timeout=30000)
    except Exception:
        pass
    page.wait_for_timeout(900)


def main():
    ok = True
    errors = []

    def check(cond, msg, extra=''):
        nonlocal ok
        print(('  ✓ ' if cond else '  ✗ ') + msg + ('' if cond else f'   [{extra}]'))
        if not cond:
            ok = False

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
        d = page.evaluate(PROBE)
        print('1 데스크톱:', json.dumps(d, ensure_ascii=False))
        # v3.16 이후 7탭 통합. 앞 2개는 모드 버튼, 3번째부터는 링크.
        check(d['n'] == 7, '데스크톱: 최상단 탭 7개', d['n'])
        check(d['labels'] == ['할인', '맛집', '학원', '주차', '병원·약국', '혜택', '응모'],
              '데스크톱: 탭 순서·라벨', d['labels'])
        check(d['hrefs'][2] == EDU, '데스크톱: 학원 탭이 edu-map 링크', d['hrefs'])
        check(d['dataModes'][:2] == ['money', 'tasty'] and d['dataModes'][2] is None,
              '데스크톱: 앞 2개는 모드 버튼, 나머지는 링크', d['dataModes'])
        check(len(set(d['tops'])) == 1, '데스크톱: 탭 7개 한 줄', d['tops'])
        check(max(d['truncated']) <= 1, '데스크톱: 탭 글자 잘림 없음', d['truncated'])
        check(d['scrollW'] <= d['clientW'] + 1, '데스크톱: 가로 넘침 없음', (d['scrollW'], d['clientW']))
        # v3.15 공통 헤더 이후 브랜드 줄이 배너 첫 요소이고, 탭 바는 그 아래·제목 위에 온다.
        check(d['bar']['top'] < d['h1Top'],
              '데스크톱: 탭 바가 제목 위', (d['bar'], d['h1Top']))
        page.screenshot(path=f'{OUT}/v33-tabs-desktop.png')

        page.click('[data-mode=tasty]')
        page.wait_for_timeout(1800)
        wait_map(page)
        t = page.evaluate("() => ({mode: document.body.className, on: document.querySelector('.modes .mode.is-on')?.dataset.mode,"
                          " cards: document.querySelectorAll('[data-kind=tasty]').length})")
        check(t['mode'].split() == ['mode-tasty'] and t['on'] == 'tasty' and t['cards'] > 0,
              '데스크톱: 🍴 눌러 맛있는 지도 전환', t)
        page.click('[data-mode=money]')
        page.wait_for_timeout(1500)
        m = page.evaluate("() => ({mode: document.body.className, on: document.querySelector('.modes .mode.is-on')?.dataset.mode})")
        check(m['mode'].split() == ['mode-money'] and m['on'] == 'money', '데스크톱: 💸 눌러 우리동네 할인 지도 복귀', m)
        ctx.close()

        # ── 모바일 390 ──
        ctx2 = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                             is_mobile=True, has_touch=True, locale='ko-KR')
        page2 = ctx2.new_page()
        page2.on('console', lambda m: errors.append('M-CONSOLE: ' + m.text) if m.type == 'error' else None)
        page2.on('pageerror', lambda e: errors.append('M-PAGEERROR: ' + str(e)))
        page2.goto(BASE, wait_until='networkidle')
        wait_map(page2)
        mo = page2.evaluate(PROBE)
        print('2 모바일:', json.dumps(mo, ensure_ascii=False))
        check(mo['n'] == 7, '모바일 390: 최상단 탭 7개', mo['n'])
        check(len(set(mo['tops'])) == 1, '모바일 390: 탭 7개가 한 줄(줄바꿈 없음)', mo['tops'])
        check(max(mo['truncated']) <= 1, '모바일 390: 탭 글자 잘림 없음', mo['truncated'])
        check(mo['barOverflow'] <= 1, '모바일 390: 탭 바 안쪽 넘침 없음', mo['barOverflow'])
        check(mo['scrollW'] <= mo['clientW'] + 1, '모바일 390: 가로 넘침 없음', (mo['scrollW'], mo['clientW']))
        check(mo['bar']['right'] <= mo['clientW'] + 1, '모바일 390: 탭 바가 화면 안', (mo['bar'], mo['clientW']))
        page2.screenshot(path=f'{OUT}/v33-tabs-mobile.png')

        page2.click('[data-mode=tasty]')
        page2.wait_for_timeout(2000)
        wait_map(page2)
        mo2 = page2.evaluate(PROBE)
        check(mo2['bodyMode'].split() == ['mode-tasty'] and mo2['on'] == 'tasty',
              '모바일 390: 🍴 눌러 맛있는 지도 전환', (mo2['bodyMode'], mo2['on']))
        check(max(mo2['truncated']) <= 1 and len(set(mo2['tops'])) == 1,
              '모바일 390(맛있는 지도): 탭 한 줄·잘림 없음', (mo2['tops'], mo2['truncated']))
        page2.screenshot(path=f'{OUT}/v33-tabs-mobile-tasty.png')

        # ?mode=tasty 로 바로 들어오기
        page2.goto(BASE + '?mode=tasty', wait_until='networkidle')
        page2.wait_for_timeout(2000)
        wait_map(page2)
        u = page2.evaluate("() => ({mode: document.body.className, on: document.querySelector('.modes .mode.is-on')?.dataset.mode,"
                           " cards: document.querySelectorAll('[data-kind=tasty]').length,"
                           " moneyHidden: document.querySelector('#controlsMoney').hidden})")
        check(u['mode'].split() == ['mode-tasty'] and u['on'] == 'tasty' and u['cards'] > 0 and u['moneyHidden'] is True,
              '?mode=tasty: 처음부터 맛있는 지도', u)
        page2.screenshot(path=f'{OUT}/v33-tabs-mobile-mode-tasty.png')

        # 지도 크게 버튼은 제거 — 지도 위에는 '현재 내 위치'만 남긴다
        page2.goto(BASE, wait_until='networkidle')
        wait_map(page2)
        gone = page2.evaluate("() => ({viewToggle: !!document.querySelector('#viewToggle'), mapLarge: document.body.classList.contains('map-large'), locate: !!document.querySelector('#mapLocate')})")
        check(gone['viewToggle'] is False and gone['mapLarge'] is False and gone['locate'] is True,
              '지도 위 버튼은 현재 내 위치만(지도 크게 제거)', gone)
        page2.screenshot(path=f'{OUT}/v33-tabs-mobile-maptoolbar.png')
        ctx2.close()
        b.close()
    srv.shutdown()

    check(len(errors) == 0, '콘솔 오류 0' + ('' if not errors else ' → ' + ' | '.join(errors[:3])))
    print('\n' + ('✓ 전체 통과' if ok else '✗ 실패 항목 있음'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
