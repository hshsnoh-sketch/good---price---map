#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""공연·행사 9번째 탭 회귀 점검 — 데이터·필터(강연·북토크 이동)·사용자 문구·종료 숨김·9탭 모바일 스크롤.

실행: python3 tools/test_events_app.py
"""
import functools
import http.server
import json
import os
import socketserver
import threading
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8264
BASE = f'http://127.0.0.1:{PORT}'
PAGE = BASE + '/events/'
GPM = 'https://hshsnoh-sketch.github.io/good---price---map/'
EDU = 'https://hshsnoh-sketch.github.io/edu-map/'
LABELS = ['할인', '맛집', '학원', '주차', '주유', '병원·약국', '혜택', '응모', '공연·행사']
LINKS = ['../index.html', '../index.html?mode=tasty', EDU, '../parking.html', '../fuel.html',
         '../medical.html', '../benefits/', '../entries/', './index.html']
EVENTS = os.path.join(ROOT, 'events', 'events.json')
ANALYTICS_HOSTS = ('www.googletagmanager.com', 'www.google-analytics.com',
                   'region1.google-analytics.com', 'analytics.google.com')
fails = []


def check(ok, message):
    print(('  OK  ' if ok else ' FAIL ') + message)
    if not ok:
        fails.append(message)


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def route_request(route):
    """로컬 파일·지도 타일은 실제로 받고, GA4 측정 요청은 빈 응답으로 대신한다."""
    host = urlparse(route.request.url).hostname or ''
    if host in ('127.0.0.1', 'localhost'):
        return route.continue_()
    if host in ANALYTICS_HOSTS:
        return route.fulfill(status=204, body='')
    return route.continue_()


def open_page(browser, width, height=900):
    ctx = browser.new_context(viewport={'width': width, 'height': height}, locale='ko-KR')
    page = ctx.new_page()
    errors = []
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.on('console', lambda m: errors.append('console: ' + m.text) if m.type == 'error' else None)
    page.route('**/*', route_request)
    return ctx, page, errors


def main():
    httpd = serve()
    time.sleep(.3)
    data = json.load(open(EVENTS, encoding='utf-8'))
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ── PC 1440 ──
            ctx, page, errors = open_page(browser, 1440, 900)
            page.goto(PAGE, wait_until='load')
            page.wait_for_function("() => document.querySelectorAll('.ev-card').length === 74", timeout=20000)
            labels = page.locator('.modes .mode-t').evaluate_all(
                "els => els.map(x => x.innerText.replace(/\\s+/g,' ').trim())")
            hrefs = page.locator('.modes .mode').evaluate_all(
                "els => els.map(x => x.getAttribute('href')).filter(Boolean)")
            check(labels == LABELS, f'9개 탭 라벨·순서 {labels}')
            check(hrefs == LINKS, f'공연·행사 탭 상대경로 링크 {hrefs}')
            check(page.locator('.modes .mode.is-on').get_attribute('aria-current') == 'page'
                  and page.locator('.modes .mode.is-on .mode-t').inner_text().strip() == '공연·행사',
                  '공연·행사 탭이 현재 화면(aria-current)으로 표시')
            check(page.locator('.ev-card').count() == 74, 'PC 목록 74건 렌더')
            check('전체 74건' in page.inner_text('#results-summary'), '요약 전체 74건')

            counts = page.evaluate("""() => Object.fromEntries(
                [...document.querySelectorAll('[data-cat-n]')].map(el => [el.dataset.catN, el.textContent.trim()]))""")
            check(counts == {'all': '74', '공연': '28', '전시': '22', '축제·행사': '10', '체험': '6', '아파트 행사': '8'},
                  f'구분별 건수 {counts}')
            hero = page.evaluate("""() => ({
                total: document.getElementById('evHeroTotal').textContent,
                stat: document.getElementById('evStatTotal').textContent,
                region: document.getElementById('evStatRegion').textContent,
                free: document.getElementById('evStatFree').textContent })""")
            check(hero['total'] == '74' and hero['stat'] == '총 74건' and hero['region'] == '천안 53 · 아산 21',
                  f'히어로 건수 표시 {hero}')

            # 강연·북토크가 축제·행사로 이동
            page.locator('#ev-cat-chips .chip[data-cat="축제·행사"]').click()
            page.wait_for_timeout(250)
            titles = page.locator('.ev-card .ev-title').evaluate_all("els => els.map(e => e.textContent)")
            check(len(titles) == 10 and any('이명현' in t for t in titles) and any('정지아' in t for t in titles),
                  f'축제·행사 10건에 강연·북토크 포함 (예: {[t for t in titles if "이명현" in t or "정지아" in t]})')
            page.locator('#ev-cat-chips .chip[data-cat="체험"]').click()
            page.wait_for_timeout(250)
            exp_titles = page.locator('.ev-card .ev-title').evaluate_all("els => els.map(e => e.textContent)")
            check(len(exp_titles) == 6 and not any('이명현' in t or '정지아' in t for t in exp_titles),
                  f'체험 6건 (강연·북토크 제외)')

            # 아파트 행사: 관람료 '현장 확인'
            page.locator('#ev-cat-chips .chip[data-cat="아파트 행사"]').click()
            page.wait_for_timeout(250)
            apt_prices = page.locator('.ev-card .ev-line.is-missing .ev-v').evaluate_all(
                "els => els.map(e => e.textContent.trim())")
            check(len(apt_prices) == 8 and all(x == '현장 확인' for x in apt_prices), f'아파트 행사 관람료 표기 {set(apt_prices)}')
            check(page.locator('#aptBanner').is_visible(), '아파트 행사 안내 배너 표시')
            page.locator('.ev-card').first.click()
            page.wait_for_timeout(350)
            apt_sheet = page.inner_text('#evSheet')
            check('현장 확인' in apt_sheet and 'HTTP' not in apt_sheet, '아파트 행사 상세: 현장 확인 · HTTP 없음')
            page.keyboard.press('Escape')
            page.wait_for_timeout(200)

            # 상세 패널: 내부 검증 용어(HTTP 200) 없음, 출처 문구 사용자용
            page.locator('#ev-cat-chips .chip[data-cat="all"]').click()
            page.wait_for_timeout(250)
            page.locator('.ev-card[data-id="cheonan-sinbuldang-zeronkim-20261230"]').click()
            page.wait_for_timeout(450)
            sheet = page.inner_text('#evSheet')
            check(page.locator('#evSheet').is_visible() and 'HTTP' not in sheet and '403' not in sheet,
                  '상세 패널에 HTTP·403 내부 용어 없음')
            check('공식 페이지 확인' in page.inner_text('.ev-src') and '확인일 2026-12-25' in page.inner_text('.ev-src'),
                  f'출처 박스 사용자용 문구: {page.inner_text(".ev-src").replace(chr(10), " ")}')
            page.keyboard.press('Escape')
            page.wait_for_timeout(200)

            sw = page.evaluate("() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]")
            check(sw[0] <= sw[1] + 1, f'PC 1440 가로 넘침 없음 {sw}')
            check(not errors, f'PC 콘솔·페이지 오류 없음 {errors[:2]}')
            ctx.close()

            # ── 종료 행사 자동 숨김(합성 데이터) ──
            kst = timezone(timedelta(hours=9))
            today = datetime.now(kst).date()
            expired_day = (today - timedelta(days=1)).isoformat()
            today_str = today.isoformat()
            base = dict(data[0])
            expired = dict(base, id='zzz-expired-test', title='테스트 종료 행사', start_date=expired_day, end_date=expired_day)
            alive = dict(base, id='zzz-today-test', title='테스트 오늘 행사', start_date=today_str, end_date=today_str)
            blocked = dict(base, id='zzz-403-test', title='테스트 예매 링크 행사', start_date=today_str, end_date=today_str,
                           booking_url='https://example.com/ticket',
                           booking_link_status='HTTP 403(봇 차단, 브라우저 접속 필요)')
            payload = json.dumps(data + [expired, alive, blocked], ensure_ascii=False)
            ctx, page, errors = open_page(browser, 1440, 900)
            page.route('**/events/events.json', lambda route: route.fulfill(
                status=200, content_type='application/json', body=payload))
            page.goto(PAGE, wait_until='load')
            page.wait_for_function("() => document.querySelectorAll('.ev-card').length === 76", timeout=20000)
            ids = page.evaluate("() => [...document.querySelectorAll('.ev-card')].map(c => c.dataset.id)")
            check('zzz-expired-test' not in ids and 'zzz-today-test' in ids and len(ids) == 76,
                  '종료일이 지난 행사는 기본 목록에서 숨김(오늘 포함은 노출)')
            check(page.inner_text('#evHeroTotal') == '76' and '전체 76건' in page.inner_text('#results-summary'),
                  '숨김 반영 건수 표시 76')
            # 예매 링크 403 안내는 부드럽게 (합성 데이터)
            page.locator('.ev-card[data-id="zzz-403-test"]').click()
            page.wait_for_timeout(400)
            note = page.locator('.ev-cta-note').inner_text() if page.locator('.ev-cta-note').count() else ''
            check('보안 설정' in note and 'HTTP' not in note and '봇' not in note, f'예매 링크 안내 문구 {note}')
            page.keyboard.press('Escape')
            page.wait_for_timeout(200)
            ctx.close()

            # ── 모바일 390 / 320 ──
            for tag, w, h in (('390', 390, 844), ('320', 320, 740)):
                ctx, page, errors = open_page(browser, w, h)
                page.goto(PAGE, wait_until='load')
                page.wait_for_function("() => document.querySelectorAll('.ev-card').length === 74", timeout=20000)
                page.wait_for_timeout(250)
                st = page.evaluate("""() => {
                  const inEl = document.querySelector('.modes-in');
                  const nav = document.querySelector('.modes');
                  const modes = [...document.querySelectorAll('.modes .mode')];
                  const on = document.querySelector('.modes .mode.is-on');
                  const view = inEl.getBoundingClientRect();
                  const ob = on.getBoundingClientRect();
                  const shown = (b) => !!(b && !b.hidden && getComputedStyle(b).display !== 'none');
                  return {sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,
                    tops: modes.map(x => Math.round(x.getBoundingClientRect().top)),
                    trunc: modes.map(x => x.querySelector('.mode-t').scrollWidth - x.querySelector('.mode-t').clientWidth),
                    onVisible: ob.left >= view.left - 1 && ob.right <= view.right + 1,
                    stripSw: inEl.scrollWidth, stripCw: inEl.clientWidth, left: Math.round(inEl.scrollLeft),
                    prevShown: shown(nav.querySelector('.modes-more.is-prev')),
                    nextShown: shown(nav.querySelector('.modes-more.is-next'))};
                }""")
                check(st['sw'] <= st['cw'] + 1, f'{tag}px 가로 넘침 없음 ({st["sw"]}/{st["cw"]})')
                check(len(st['tops']) == 9 and len(set(st['tops'])) == 1 and max(st['trunc']) <= 1,
                      f'{tag}px 아홉 탭 한 줄·잘림 없음')
                check(st['stripSw'] > st['stripCw'] and st['onVisible'], f'{tag}px 탭 가로 스크롤·활성 탭(공연·행사) 보임')
                check(st['prevShown'] and not st['nextShown'], f'{tag}px 끝에서 ‹ 손잡이만 표시')
                if tag == '390':
                    before = st['left']
                    page.locator('.modes .modes-more.is-prev').click()
                    page.wait_for_timeout(750)
                    after = page.evaluate("() => Math.round(document.querySelector('.modes-in').scrollLeft)")
                    check(after < before, f'390px ‹ 손잡이 눌러 스크롤 {before}→{after}')
                    page.locator('.ev-card').first.click()
                    page.wait_for_timeout(450)
                    m = page.evaluate("""() => {
                      const r = document.querySelector('.ev-sheet-card').getBoundingClientRect();
                      return {w: Math.round(r.width), h: Math.round(r.height), inner: window.innerHeight,
                        sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,
                        text: document.getElementById('evSheet').innerText};
                    }""")
                    check(m['w'] <= m['cw'] and m['h'] <= m['inner'] + 1 and m['sw'] <= m['cw'] + 1,
                          f'390px 상세 바텀시트 화면 안에 들어옴 ({m["w"]}x{m["h"]})')
                    check('HTTP' not in m['text'], '390px 상세에 HTTP 없음')
                    page.locator('#evSheetClose').click()
                    page.wait_for_timeout(200)
                check(not errors, f'{tag}px 콘솔 오류 없음 {errors[:2]}')
                ctx.close()

            browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()

    print('\\n' + ('✓ 전체 통과' if not fails else f'✗ 실패 {len(fails)}건'))
    return 1 if fails else 0


if __name__ == '__main__':
    raise SystemExit(main())
