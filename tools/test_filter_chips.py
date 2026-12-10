#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""세부항목 칩 줄 점검 — 학원 탭(edu-map)과 같은 방식 (good-price-map, 2026-12-11).

· 모바일(390×844): 칩 줄이 한 줄 가로 스크롤(nowrap·overflow-x auto)이고,
  오른쪽으로 넘칠 때만 동그란 › 손잡이가 보이며, 누르면 한 화면 옆으로 넘어간다.
· PC(1440×900): 칩이 줄바꿈되어 모두 보이고 › 손잡이는 숨는다.
· 두 폭 모두 페이지 가로 넘침·콘솔 오류가 없다.
"""
import functools
import http.server
import os
import socketserver
import threading
import time
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8291
# (주소, 칩 줄 선택자, 넘칠 때 › 가 떠야 하는지)
TARGETS = [
    ('index.html', 'aria=혜택 필터', True),
    ('index.html?mode=tasty', 'aria=맛집 인증 필터', True),
    ('parking.html', '#parking-filter-chips', False),
    ('medical.html', '#medical-kind-chips', True),
    ('benefits/index.html', '#category-filters', True),
]
ANALYTICS_HOSTS = ('www.googletagmanager.com', 'www.google-analytics.com',
                   'region1.google-analytics.com', 'analytics.google.com')
# 지도 타일은 이 점검에서 일부러 막으므로, 그 실패 알림은 콘솔 오류 집계에서 뺀다.
NET_NOISE = ('openfreemap', 'AJAXError', 'Failed to fetch', 'Failed to load resource', 'ERR_FAILED')

SELECT = """(sel) => sel.startsWith('aria=')
  ? document.querySelector('[aria-label="' + sel.slice(5) + '"]')
  : document.querySelector(sel)"""

MEASURE = """(sel) => {
  const box = sel.startsWith('aria=') ? document.querySelector('[aria-label="' + sel.slice(5) + '"]')
                                       : document.querySelector(sel);
  const line = box && box.closest('.filter-line');
  if (!line) return null;
  const wrap = line.querySelector('.chips-wrap');
  const more = line.querySelector('.chips-more');
  const cs = getComputedStyle(box);
  return {
    label: (line.querySelector('.flabel') || {}).textContent || '',
    wrap: cs.flexWrap, overflowX: cs.overflowX,
    overflow: box.scrollWidth - box.clientWidth - box.scrollLeft,
    hasWrap: !!wrap, hasMore: !!more,
    moreHidden: more ? more.hidden : null,
    moreDisplay: more ? getComputedStyle(more).display : null,
    moreSize: more ? [Math.round(more.getBoundingClientRect().width), Math.round(more.getBoundingClientRect().height)] : null,
    scrollLeft: box.scrollLeft,
    docOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth
  };
}"""


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def route_request(route):
    """로컬 파일만 실제로 받고, 지도 타일·측정 도구는 빈 응답으로 대신한다(콘솔 오류 방지)."""
    host = urlparse(route.request.url).hostname or ''
    if host in ('127.0.0.1', 'localhost'):
        return route.continue_()
    if host in ANALYTICS_HOSTS:
        return route.fulfill(status=204, body='')
    return route.abort()


def main():
    fails = []
    httpd = serve()
    time.sleep(.25)

    def check(ok, message):
        print(('  OK  ' if ok else ' FAIL ') + message)
        if not ok:
            fails.append(message)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={'width': 1440, 'height': 900}, locale='ko-KR')
            page = ctx.new_page()
            errors = []

            def on_console(m):
                if m.type != 'error':
                    return
                if any(noise in m.text for noise in NET_NOISE):
                    return
                errors.append(m.text)

            page.on('console', on_console)
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.route('**/*', route_request)

            for rel, sel, expect_more in TARGETS:
                page.goto(f'http://127.0.0.1:{PORT}/{rel}', wait_until='load')
                page.wait_for_timeout(700)
                st = page.evaluate(MEASURE, sel)
                if not st:
                    check(False, f'{rel} [{sel}] 칩 줄을 찾지 못함')
                    continue

                check(st['hasWrap'] and st['hasMore'], f'{rel} [{st["label"]}] › 손잡이 마크업')
                check(st['wrap'] == 'wrap' and st['overflowX'] == 'visible',
                      f'{rel} [{st["label"]}] PC 줄바꿈 ({st["wrap"]}/{st["overflowX"]})')
                check(st['moreHidden'] is True or st['moreDisplay'] == 'none',
                      f'{rel} [{st["label"]}] PC › 숨김')

                page.set_viewport_size({'width': 390, 'height': 844})
                page.wait_for_timeout(500)
                st = page.evaluate(MEASURE, sel)
                check(st['wrap'] == 'nowrap' and st['overflowX'] == 'auto',
                      f'{rel} [{st["label"]}] 모바일 한 줄 가로 스크롤 ({st["wrap"]}/{st["overflowX"]})')
                check(st['docOverflow'] <= 1, f'{rel} 390px 페이지 가로 넘침 없음 ({st["docOverflow"]}px)')
                check(st['moreHidden'] == (not (st['overflow'] > 8)),
                      f'{rel} [{st["label"]}] 넘칠 때만 › 표시 (넘침 {st["overflow"]}px · hidden {st["moreHidden"]})')
                if st['moreHidden'] is False:
                    check(st['moreSize'] == [24, 24], f'{rel} [{st["label"]}] 동그란 › 버튼 {st["moreSize"]}')
                    if expect_more:
                        before = st['scrollLeft']
                        page.evaluate("""(sel) => {
                          const box = sel.startsWith('aria=') ? document.querySelector('[aria-label="' + sel.slice(5) + '"]')
                                                               : document.querySelector(sel);
                          box.closest('.filter-line').querySelector('.chips-more').click();
                        }""", sel)
                        page.wait_for_timeout(650)
                        after = page.evaluate(MEASURE, sel)
                        moved = after['scrollLeft'] - before
                        check(moved >= 100 or (moved > 0 and after['overflow'] <= 8),
                              f'{rel} [{st["label"]}] › 누르면 한 화면 옆으로 ({after["scrollLeft"]}px)')

                page.set_viewport_size({'width': 1440, 'height': 900})
                page.wait_for_timeout(300)

            check(not errors, f'콘솔 오류 0 ({len(errors)}건) {errors[:3]}')
            browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()

    print('\n' + ('✓ 전체 통과' if not fails else f'✗ 실패 {len(fails)}건'))
    return 1 if fails else 0


if __name__ == '__main__':
    raise SystemExit(main())
