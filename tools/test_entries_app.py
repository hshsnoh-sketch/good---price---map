#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""응모 8번째 탭 회귀 점검 — 데이터 분리·마감 필터·9탭 링크·모바일 넘침(가로 스크롤).

실행: python3 tools/test_entries_app.py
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
PORT = 8263
BASE = f'http://127.0.0.1:{PORT}'
PAGE = BASE + '/entries/index.html'
GPM = 'https://hshsnoh-sketch.github.io/good---price---map/'
EDU = 'https://hshsnoh-sketch.github.io/edu-map/'
ENTRIES = GPM + 'entries/'
LABELS = ['할인', '맛집', '학원', '주차', '주유', '병원·약국', '혜택', '응모', '공연·행사']
LINKS = [GPM, GPM + '?mode=tasty', EDU, '../parking.html', '../fuel.html', '../medical.html', '../benefits/', './', '../events/']
FEED = os.path.join(ROOT, 'data', 'daily-entries.json')


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


ANALYTICS_HOSTS = ('www.googletagmanager.com', 'www.google-analytics.com',
                   'region1.google-analytics.com', 'analytics.google.com')


def route_request(route):
    """로컬 파일만 실제로 받고, GA4 측정 요청은 빈 응답으로 대신한다.

    외부 요청을 abort하면 브라우저가 net::ERR_FAILED를 콘솔 오류로 남겨서
    '콘솔 오류 0' 점검이 GA4 태그 때문에 실패한다. 화면 동작 점검에는 영향이 없다.
    """
    host = urlparse(route.request.url).hostname or ''
    if host in ('127.0.0.1', 'localhost'):
        return route.continue_()
    if host in ANALYTICS_HOSTS:
        return route.fulfill(status=204, body='')
    return route.abort()


def open_page(browser, width, height=900, block_external=True):
    ctx = browser.new_context(viewport={'width': width, 'height': height}, locale='ko-KR')
    page = ctx.new_page()
    errors = []
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.on('console', lambda m: errors.append('console: ' + m.text) if m.type == 'error' else None)
    if block_external:
        page.route('**/*', route_request)
    return ctx, page, errors


def main():
    fails = []

    def check(ok, message):
        print(('  OK  ' if ok else ' FAIL ') + message)
        if not ok:
            fails.append(message)

    httpd = serve()
    time.sleep(.3)
    feed = json.load(open(FEED, encoding='utf-8'))
    total = len(feed['items'])
    quizzes = sum(1 for i in feed['items'] if i['type'] == 'quiz')
    surveys = sum(1 for i in feed['items'] if i['type'] == 'survey')

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ── PC 1440 ──
            ctx, page, errors = open_page(browser, 1440, 1000)
            page.goto(PAGE, wait_until='networkidle')
            page.wait_for_selector('.entry', timeout=15000)
            labels = page.locator('.modes .mode-t').evaluate_all(
                "els => els.map(x => x.innerText.replace(/\\s+/g,' ').trim())")
            hrefs = page.locator('.modes .mode').evaluate_all(
                "els => els.map(x => x.getAttribute('href')).filter(Boolean)")
            check(labels == LABELS, f'9개 탭 라벨·순서 {labels}')
            check(hrefs == LINKS, f'응모 포함 탭 링크 {hrefs}')
            check(page.locator('.modes .mode.is-on').first.get_attribute('aria-current') == 'page'
                  and page.locator('.modes .mode.is-on .mode-t').inner_text().strip() == '응모',
                  '응모 탭이 현재 화면(aria-current)으로 표시')
            h1 = page.locator('h1.unified-page-title').inner_text().strip()
            h1css = page.evaluate("() => { const s = getComputedStyle(document.querySelector('h1.unified-page-title'));"
                                  " return [s.fontSize, s.fontWeight]; }")
            check(h1 == '공공기관 응모' and h1css == ['34px', '850'], f'한 줄 제목·글꼴 {h1} / {h1css}')
            check(page.locator('.entry').count() == total, f'PC 목록 {total}건 렌더')
            check(page.locator('.ent-seg button[data-filter="quiz"] b').inner_text() == str(quizzes)
                  and page.locator('.ent-seg button[data-filter="survey"] b').inner_text() == str(surveys),
                  f'필터 건수 퀴즈 {quizzes} · 설문 {surveys}')

            order = page.evaluate("""() => [...document.querySelectorAll('.entry')].map(li => {
                const t = li.querySelector('.ent-dday').innerText.trim();
                return t === '마감 미확인' ? 99999 : (t === '오늘 마감' ? 0 : parseInt(t.replace('D-', ''), 10));
            })""")
            check(order == sorted(order), f'마감 임박순 정렬 {order[:6]}…')
            dates = page.evaluate("""() => [...document.querySelectorAll('.entry')].map(li => li.querySelector('.ent-date').innerText.trim())""")
            check(all(d == '—' or (len(d) >= 5 and d[2] == '.') for d in dates), f'마감일 표기 {dates[:4]}…')

            # 링크: 전부 https·새 창·noopener
            links = page.evaluate("""() => [...document.querySelectorAll('.entry a')].map(a => ({
                href: a.getAttribute('href'), target: a.getAttribute('target'), rel: a.getAttribute('rel')}))""")
            check(links and all(x['href'].startswith('https://') and x['target'] == '_blank'
                                and 'noopener' in (x['rel'] or '') for x in links),
                  f'카드 링크 {len(links)}개 https·새 창')
            check(page.locator('.entry .ent-btn--apply').count() == sum(
                1 for i in feed['items'] if i.get('applyUrl')), '응모하기 버튼 수 = applyUrl 보유 항목 수')

            # 개인정보·입력폼 없음
            body = page.inner_text('body')
            text_ok = all(s not in body for s in ('010-7457-5252', '01074575252', '노형석', 'hshsnoh@gmail.com'))
            check(text_ok, '페이지에 개인정보 없음')
            check(page.locator('input, textarea, form').count() == 0, '입력 폼·전송 요소 없음')

            # 필터 동작
            page.click('.ent-seg button[data-filter="quiz"]')
            page.wait_for_timeout(120)
            check(page.locator('.entry').count() == quizzes
                  and page.locator('.entry[data-type="quiz"]').count() == quizzes, '퀴즈 필터')
            page.click('.ent-seg button[data-filter="survey"]')
            page.wait_for_timeout(120)
            check(page.locator('.entry').count() == surveys
                  and page.locator('.entry[data-type="survey"]').count() == surveys, '설문 필터')
            page.click('.ent-seg button[data-filter="all"]')
            page.wait_for_timeout(120)
            check(page.locator('.entry').count() == total, '전체 필터 복귀')

            sw = page.evaluate("() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]")
            check(sw[0] <= sw[1] + 1, f'PC 1440 가로 넘침 없음 {sw}')
            check(not errors, f'PC 콘솔·페이지 오류 없음 {errors[:2]}')
            ctx.close()

            # ── 데이터만 바꿔도 화면이 따라오는지(합성 피드) ──
            ctx, page, errors = open_page(browser, 1440, 1000)
            kst_today = datetime.now(timezone(timedelta(hours=9))).date()
            synthetic = {
                'updatedAt': '2026-12-08T07:30:00+09:00',
                'items': [
                    {'id': 'past', 'title': '테스트기관 · 지난 퀴즈', 'event': '지난 퀴즈', 'org': '테스트기관',
                     'type': 'quiz', 'prize': None, 'deadline': (kst_today - timedelta(days=30)).isoformat(), 'deadlineNote': '지난 마감',
                     'url': 'https://example.com/notice', 'applyUrl': 'https://example.com/apply',
                     'completed': False, 'verifiedAt': '2026-12-08T07:00:00+09:00'},
                    {'id': 'today-past', 'title': '테스트기관 · 오늘 지난 설문', 'event': '오늘 지난 설문', 'org': '테스트기관',
                     'type': 'survey', 'deadline': kst_today.isoformat() + 'T00:01+09:00', 'deadlineNote': '오늘 00:01 마감',
                     'url': 'https://example.com/notice2', 'applyUrl': 'https://example.com/apply2',
                     'completed': False, 'verifiedAt': '2026-12-08T07:00:00+09:00'},
                    {'id': 'future', 'title': '테스트기관 · 살아 있는 설문', 'event': '살아 있는 설문', 'org': '테스트기관',
                     'type': 'survey', 'prize': '커피 (10명)', 'deadline': (kst_today + timedelta(days=5)).isoformat(),
                     'deadlineNote': '5일 뒤까지', 'url': 'https://example.com/notice3',
                     'applyUrl': 'https://example.com/apply3', 'completed': True,
                     'verifiedAt': '2026-12-08T07:00:00+09:00'},
                    {'id': 'nodeadline', 'title': '테스트기관 · 마감 미확인 퀴즈', 'event': '마감 미확인 퀴즈', 'org': '테스트기관',
                     'type': 'quiz', 'deadline': None, 'deadlineNote': None,
                     'url': 'https://example.com/notice4', 'applyUrl': 'https://example.com/apply4',
                     'completed': False, 'verifiedAt': '2026-12-08T07:00:00+09:00'},
                    {'id': 'broken', 'title': '테스트기관 · 링크 없는 항목', 'event': '링크 없는 항목', 'org': '테스트기관',
                     'type': 'quiz', 'deadline': (kst_today + timedelta(days=30)).isoformat(), 'completed': False,
                     'verifiedAt': '2026-12-08T07:00:00+09:00'},
                ],
            }
            page.route('**/data/daily-entries.json', lambda route: route.fulfill(
                status=200, content_type='application/json', body=json.dumps(synthetic, ensure_ascii=False)))
            page.goto(PAGE, wait_until='networkidle')
            page.wait_for_selector('.entry', timeout=15000)
            ids = page.evaluate("() => [...document.querySelectorAll('.entry')].map(li => li.dataset.id)")
            check(ids == ['future', 'nodeadline'], f'합성 피드: 마감 지난 항목 제외·미확인 마지막 {ids}')
            check(page.locator('.entry .ent-dday.is-unknown').inner_text().strip() == '마감 미확인', '마감 미확인 배지')
            check(page.locator('.entry.is-completed').count() == 1, '응모 완료 표시')
            check('갱신 2026.12.08' in page.inner_text('.entries-srcbar')
                  and '07:30' not in page.inner_text('.entries-srcbar'), 'updatedAt 표시(날짜만)')
            check(not errors, f'합성 피드 콘솔 오류 없음 {errors[:2]}')
            ctx.close()

            # ── 피드 없음(404) ──
            ctx, page, errors = open_page(browser, 390, 844)
            page.route('**/data/daily-entries.json', lambda route: route.fulfill(status=404, body='not found'))
            page.goto(PAGE, wait_until='networkidle')
            page.wait_for_selector('#entriesEmpty:not([hidden])', timeout=15000)
            check('불러오지 못했습니다' in page.inner_text('#entriesEmpty'), '피드 실패 안내 표시')
            check(page.locator('#entriesRetry').is_visible(), '다시 불러오기 버튼')
            ctx.close()

            # ── 모바일 390 / 320 ──
            for tag, w, h in (('390', 390, 844), ('320', 320, 740)):
                ctx, page, errors = open_page(browser, w, h)
                page.goto(PAGE, wait_until='networkidle')
                page.wait_for_selector('.entry', timeout=15000)
                page.wait_for_timeout(200)
                st = page.evaluate("""() => {
                  const inEl = document.querySelector('.modes-in');
                  const nav = document.querySelector('.modes');
                  const modes = [...document.querySelectorAll('.modes .mode')];
                  const on = document.querySelector('.modes .mode.is-on');
                  const view = inEl.getBoundingClientRect();
                  const ob = on ? on.getBoundingClientRect() : null;
                  const card = document.querySelector('.entry');
                  const btn = card.querySelector('.ent-btn--apply');
                  const cs = getComputedStyle(document.querySelector('h1.unified-page-title'));
                  const shown = (b) => !!(b && !b.hidden && getComputedStyle(b).display !== 'none');
                  return {sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,
                    tops: modes.map(x => Math.round(x.getBoundingClientRect().top)),
                    trunc: modes.map(x => x.querySelector('.mode-t').scrollWidth - x.querySelector('.mode-t').clientWidth),
                    h1: cs.fontSize,
                    onText: on ? on.querySelector('.mode-t').innerText.trim() : null,
                    onVisible: ob ? (ob.left >= view.left - 1 && ob.right <= view.right + 1) : false,
                    stripSw: inEl.scrollWidth, stripCw: inEl.clientWidth, left: Math.round(inEl.scrollLeft),
                    prevShown: shown(nav.querySelector('.modes-more.is-prev')), nextShown: shown(nav.querySelector('.modes-more.is-next')),
                    cardW: Math.round(card.getBoundingClientRect().width),
                    left: Math.round(card.getBoundingClientRect().left),
                    btnH: Math.round(btn.getBoundingClientRect().height),
                    ddayW: Math.round(card.querySelector('.ent-dday').getBoundingClientRect().width)};
                }""")
                check(st['sw'] <= st['cw'] + 1, f'{tag}px 가로 넘침 없음 ({st["sw"]}/{st["cw"]})')
                check(len(st['tops']) == 9 and len(set(st['tops'])) == 1 and max(st['trunc']) <= 1,
                      f'{tag}px 아홉 탭 한 줄·잘림 없음')
                check(st['stripSw'] > st['stripCw'], f'{tag}px 탭 가로 스크롤 ({st["stripSw"]}>{st["stripCw"]})')
                check(st['onText'] == '응모' and st['onVisible'], f'{tag}px 활성 탭(응모) 보임')
                check(st['prevShown'] and st['nextShown'], f'{tag}px ‹/› 손잡이 표시')
                if tag == '390':
                    before = st['left']
                    page.locator('.modes .modes-more.is-next').click()
                    page.wait_for_timeout(750)
                    after = page.evaluate("() => Math.round(document.querySelector('.modes-in').scrollLeft)")
                    check(after > before, f'390px 탭 손잡이 눌러 스크롤 {before}→{after}')
                check(st['h1'] == '24px', f'{tag}px 제목 글꼴 {st["h1"]}')
                check(st['left'] >= 10 and st['cardW'] <= st['cw'] - 20, f'{tag}px 카드 폭 {st["cardW"]}')
                check(st['btnH'] >= 40, f'{tag}px 응모 버튼 높이 {st["btnH"]}px')
                check(not errors, f'{tag}px 콘솔 오류 없음 {errors[:2]}')
                ctx.close()

            browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()

    print('\n' + ('✓ 전체 통과' if not fails else f'✗ 실패 {len(fails)}건'))
    return 1 if fails else 0


if __name__ == '__main__':
    raise SystemExit(main())
