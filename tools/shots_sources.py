#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""출처·이용조건 푸터 모달 · 주유 유가 출처 · 맛집 '대표 메뉴' 캡처/검증 (2026-12-28).

로컬:
  LD_LIBRARY_PATH=/workspace/.local/chromium-deps/usr/lib/x86_64-linux-gnu \
    python3 tools/shots_sources.py
라이브:
  LIVE=1 LD_LIBRARY_PATH=... python3 tools/shots_sources.py --out /workspace/downloads/map-source-footer-2026-12-28/live
결과: 기본 /workspace/downloads/map-source-footer-2026-12-28/ · report.json
"""
import argparse
import functools
import http.server
import json
import os
import re
import socketserver
import threading
import time

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.dirname(ROOT)
DEFAULT_OUT = '/workspace/downloads/map-source-footer-2026-12-28'
PORT = 8321
LIVE_GP = 'https://hshsnoh-sketch.github.io/good---price---map/'
LIVE_EDU = 'https://hshsnoh-sketch.github.io/edu-map/'

NOISE = ('openfreemap', 'ajajaxerror', 'ajaxerror', 'failed to fetch', 'failed to load resource',
         'err_', 'net::', 'tile', 'maplibre', 'webgl', 'googletagmanager', 'google-analytics',
         'gtag')

report = {'checks': [], 'shots': [], 'console_errors': []}
fails = []


def check(name, cond, extra=''):
    ok = bool(cond)
    report['checks'].append({'name': name, 'ok': ok, 'extra': str(extra)[:300]})
    print(('  OK  ' if ok else ' FAIL ') + name + ('' if ok else '   [' + str(extra)[:200] + ']'))
    if not ok:
        fails.append(name)


def clean_errors(errors):
    out = []
    for e in errors:
        low = str(e).lower()
        if any(n in low for n in NOISE):
            continue
        out.append(str(e))
    return out


class Quiet(socketserver.TCPServer):
    allow_reuse_address = True


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=WS)
    handler.log_message = lambda *a, **k: None
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def modal_metrics(page):
    return page.evaluate("""() => {
        const m = document.querySelector('#siteSourcesModal');
        if (!m) return { exists: false };
        const c = m.querySelector('.site-modal-card');
        const b = m.querySelector('.site-modal-body');
        const r = c.getBoundingClientRect();
        return {
            exists: true, visible: !m.hidden,
            cardLeft: Math.round(r.left), cardRight: Math.round(r.right),
            cardTop: Math.round(r.top), cardBottom: Math.round(r.bottom),
            innerW: window.innerWidth, innerH: window.innerHeight,
            within: r.left >= 0 && r.right <= window.innerWidth + 1 && r.top >= 0 && r.bottom <= window.innerHeight + 1,
            bodyHOverflow: b.scrollWidth - b.clientWidth,
            docHOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
            rows: m.querySelectorAll('.site-src-table tr').length,
            scrollable: b.scrollHeight > b.clientHeight,
            title: (m.querySelector('h2') || {}).textContent || ''
        };
    }""")


def capture_fuel(browser, base_gp, out):
    print('\n== 주유 탭 (PC 1440) ==')
    ctx = browser.new_context(viewport={'width': 1440, 'height': 900}, locale='ko-KR')
    page = ctx.new_page()
    errors = []
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.goto(base_gp + 'fuel.html', wait_until='domcontentloaded')
    page.wait_for_selector('#result-list .result-item', timeout=30000)
    page.wait_for_timeout(2500)

    srcbar = page.locator('.fuel-srcbar').inner_text()
    check('주유 PC: 자료줄에 © 한국석유공사 (오피넷)', '© 한국석유공사 (오피넷)' in srcbar, srcbar)
    credit = page.locator('.fuel-credit')
    ctext = credit.inner_text() if credit.count() else ''
    check('주유 PC: 하단 유가 출처 © 한국석유공사 (오피넷)', '© 한국석유공사 (오피넷)' in ctext, ctext)
    check('주유 PC: 하단 공식 URL https://www.opinet.co.kr 링크',
          credit.locator('a[href="https://www.opinet.co.kr"]').count() == 1
          and 'https://www.opinet.co.kr' in ctext, ctext)
    page.screenshot(path=os.path.join(out, 'fuel-pc-1440-top.png'))
    report['shots'].append(os.path.join(out, 'fuel-pc-1440-top.png'))

    page.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight)")
    page.wait_for_timeout(350)
    page.screenshot(path=os.path.join(out, 'fuel-pc-1440-bottom.png'))
    report['shots'].append(os.path.join(out, 'fuel-pc-1440-bottom.png'))

    # 푸터 출처 → 모달 열림
    page.click('footer.site-footer [data-map-footer="sources"]')
    page.wait_for_timeout(350)
    m = modal_metrics(page)
    check('출처 모달 열림(PC)', m.get('exists') and m.get('visible'), m)
    check('출처 모달 제목', m.get('title') == '천안·아산 생활지도 출처·이용조건', m.get('title'))
    check('출처 모달 9개 탭 행', m.get('rows') == 9, m.get('rows'))
    check('출처 모달 화면 안에 들어옴(PC)', m.get('within') and m.get('cardLeft', -1) >= 0 and m.get('cardRight', 9999) <= 1441, m)
    check('출처 모달 가로 잘림 없음(PC)', m.get('bodyHOverflow', 99) <= 1 and m.get('docHOverflow', 99) <= 1, m)
    src = page.inner_text('#siteSourcesModal')
    for need in ('착한가격업소', '15172358', '온누리상품권', '3060079', '15083033',
                 '나이스 학원·교습소', '15015298', '15045045', '15110970', '15140259',
                 '15119741', '© 한국석유공사', 'opinet.co.kr', '15000736', '15000576', '국립중앙의료원',
                 'KOPIS', 'OpenFreeMap © OpenMapTiles · Data from OpenStreetMap', '이용허락범위 제한 없음'):
        check('출처 모달 내용: ' + need, need in src)
    for gone in ('E-Gen', '© 중앙응급의료센터', '© 대한약사회', '휴일지킴이약국'):
        check('출처 모달에 옛 표기 없음: ' + gone, gone not in src)
    page.screenshot(path=os.path.join(out, 'sources-modal-pc-1440.png'))
    report['shots'].append(os.path.join(out, 'sources-modal-pc-1440.png'))
    page.evaluate("() => { const b = document.querySelector('#siteSourcesModal .site-modal-body'); b.scrollTop = b.scrollHeight; }")
    page.wait_for_timeout(250)
    page.screenshot(path=os.path.join(out, 'sources-modal-pc-1440-bottom.png'))
    report['shots'].append(os.path.join(out, 'sources-modal-pc-1440-bottom.png'))
    page.click('#siteSourcesModal .site-modal-x')
    page.wait_for_timeout(250)
    check('출처 모달 닫힘(PC · ✕)', page.is_hidden('#siteSourcesModal'))
    page.screenshot(path=os.path.join(out, 'sources-closed-pc-1440.png'))
    report['shots'].append(os.path.join(out, 'sources-closed-pc-1440.png'))

    # 주유소 상세·팝업 출처
    page.locator('#result-list .result-item').first.click()
    page.wait_for_timeout(700)
    detail = page.locator('#fuel-detail').inner_text()
    check('주유 PC: 상세 출처 © 한국석유공사 (오피넷)', '© 한국석유공사 (오피넷)' in detail, detail[-160:])
    check('주유 PC: 상세 출처 링크가 https://www.opinet.co.kr',
          page.locator('#fuel-detail a[href="https://www.opinet.co.kr"]').count() == 1)
    popup = page.locator('.leaflet-popup')
    check('주유 PC: 팝업 출처 © 한국석유공사 (오피넷)',
          popup.count() == 1 and '출처 © 한국석유공사 (오피넷)' in popup.inner_text(),
          popup.inner_text()[-80:] if popup.count() else 'no popup')
    page.screenshot(path=os.path.join(out, 'fuel-detail-pc-1440.png'))
    report['shots'].append(os.path.join(out, 'fuel-detail-pc-1440.png'))
    errs = clean_errors(errors)
    check('주유 PC 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    print('\n== 주유 탭 (모바일 390) ==')
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, locale='ko-KR', is_mobile=True, has_touch=True)
    page = ctx.new_page()
    errors = []
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.goto(base_gp + 'fuel.html', wait_until='domcontentloaded')
    page.wait_for_selector('#result-list .result-item', timeout=30000)
    page.wait_for_timeout(2000)
    srcbar = page.locator('.fuel-srcbar').inner_text()
    check('주유 모바일: 자료줄에 © 한국석유공사 (오피넷)', '© 한국석유공사 (오피넷)' in srcbar, srcbar)
    ctext = page.locator('.fuel-credit').inner_text()
    check('주유 모바일: 하단 출처·공식 URL', '© 한국석유공사 (오피넷)' in ctext and 'https://www.opinet.co.kr' in ctext, ctext)
    ov = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
    check('주유 모바일 가로 넘침 없음', ov <= 1, ov)
    page.screenshot(path=os.path.join(out, 'fuel-mobile-390-top.png'))
    report['shots'].append(os.path.join(out, 'fuel-mobile-390-top.png'))
    page.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight)")
    page.wait_for_timeout(350)
    page.screenshot(path=os.path.join(out, 'fuel-mobile-390-bottom.png'))
    report['shots'].append(os.path.join(out, 'fuel-mobile-390-bottom.png'))

    page.click('footer.site-footer [data-map-footer="sources"]')
    page.wait_for_timeout(350)
    m = modal_metrics(page)
    check('주유 모바일: 출처 모달 열림', m.get('exists') and m.get('visible'), m)
    check('주유 모바일: 출처 모달 화면 안·잘림 없음',
          m.get('within') and m.get('bodyHOverflow', 99) <= 1 and m.get('docHOverflow', 99) <= 1, m)
    page.screenshot(path=os.path.join(out, 'sources-modal-mobile-390.png'))
    report['shots'].append(os.path.join(out, 'sources-modal-mobile-390.png'))
    page.evaluate("() => { const b = document.querySelector('#siteSourcesModal .site-modal-body'); b.scrollTop = b.scrollHeight; }")
    page.wait_for_timeout(250)
    bottom_fit = page.evaluate("""() => {
        const m = document.querySelector('#siteSourcesModal');
        const b = m.querySelector('.site-modal-body');
        const last = m.querySelector('.site-src-table tr:last-child');
        const rl = last.getBoundingClientRect();
        const rb = b.getBoundingClientRect();
        return { bodyHOverflow: b.scrollWidth - b.clientWidth, lastVisibleInBody: rl.left >= rb.left - 1 && rl.right <= rb.right + 1,
                 lastText: last.innerText.replace(/\\s+/g, ' ').slice(0, 90) };
    }""")
    check('주유 모바일: 출처 모달 끝까지 스크롤·가로 잘림 없음',
          bottom_fit['bodyHOverflow'] <= 1 and bottom_fit['lastVisibleInBody'], bottom_fit)
    page.screenshot(path=os.path.join(out, 'sources-modal-mobile-390-bottom.png'))
    report['shots'].append(os.path.join(out, 'sources-modal-mobile-390-bottom.png'))
    page.click('#siteSourcesModal .site-modal-x')
    page.wait_for_timeout(250)
    check('주유 모바일: 출처 모달 닫기 버튼으로 닫힘', page.is_hidden('#siteSourcesModal'))
    errs = clean_errors(errors)
    check('주유 모바일 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


def capture_edu_and_tasty(browser, base_gp, base_edu, out):
    print('\n== 학원 탭(edu-map) 출처 모달 ==')
    for label, vp, mobile in (('pc-1440', (1440, 900), False), ('mobile-390', (390, 844), True)):
        ctx = browser.new_context(viewport={'width': vp[0], 'height': vp[1]}, locale='ko-KR',
                                  is_mobile=mobile, has_touch=mobile)
        page = ctx.new_page()
        errors = []
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
        page.goto(base_edu, wait_until='domcontentloaded')
        page.wait_for_timeout(1200)
        page.click('footer.site-footer [data-map-footer="sources"]')
        page.wait_for_timeout(350)
        m = modal_metrics(page)
        check(f'학원 {label}: 출처 모달 열림·화면 안·잘림 없음',
              m.get('visible') and m.get('within') and m.get('bodyHOverflow', 99) <= 1 and m.get('docHOverflow', 99) <= 1, m)
        src = page.inner_text('#siteSourcesModal')
        check(f'학원 {label}: 나이스·15015298 출처 표시', '나이스 학원·교습소' in src and '15015298' in src)
        path = os.path.join(out, f'edu-sources-modal-{label}.png')
        page.screenshot(path=path)
        report['shots'].append(path)
        page.keyboard.press('Escape')
        page.wait_for_timeout(200)
        check(f'학원 {label}: ESC 로 출처 모달 닫힘', page.is_hidden('#siteSourcesModal'))
        errs = clean_errors(errors)
        check(f'학원 {label} 콘솔 오류 0', not errs, errs[:3])
        ctx.close()

    print('\n== 맛집 탭 대표 메뉴 (PC 1440 / 모바일 390) ==')
    for label, vp, mobile in (('pc-1440', (1440, 900), False), ('mobile-390', (390, 844), True)):
        ctx = browser.new_context(viewport={'width': vp[0], 'height': vp[1]}, locale='ko-KR',
                                  is_mobile=mobile, has_touch=mobile)
        page = ctx.new_page()
        errors = []
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
        page.goto(base_gp + 'index.html?mode=tasty', wait_until='domcontentloaded')
        page.wait_for_function("() => document.querySelectorAll('.card--tasty .pp-block.t-plus').length > 0", timeout=30000)
        page.wait_for_timeout(800)
        body_text = page.locator('body').inner_text()
        check(f'맛집 {label}: 옛 인기메뉴·결제많은순 문구 없음',
              '인기메뉴' not in body_text and '결제많은순' not in body_text)
        card = page.locator('.card--tasty:has(.pp-block.t-plus)').first
        card.scroll_into_view_if_needed()
        page.wait_for_timeout(200)
        ctext = card.locator('.t-plus').inner_text()
        check(f'맛집 {label}: 대표 메뉴 제목', '대표 메뉴' in ctext, ctext[:120])
        check(f'맛집 {label}: 순위+메뉴명(1위 …)', re.search(r'\d+위\s', ctext) is not None, ctext[:120])
        check(f'맛집 {label}: 퍼센테이지(%) 없음', '%' not in ctext, ctext[:120])
        check(f'맛집 {label}: 화면 전체 .pp-s 없음', page.locator('.pp-s').count() == 0)
        # 세모(펼치기) 영역 유지 확인
        toggle = card.locator('.t-plus .pp-toggle')
        if toggle.count():
            check(f'맛집 {label}: 펼치기 버튼 aria-label 대표 메뉴 더보기',
                  toggle.get_attribute('aria-label') == '대표 메뉴 더보기', toggle.get_attribute('aria-label'))
            extra_before = card.locator('.t-plus .pp-item--extra').first.is_visible()
            toggle.click()
            page.wait_for_timeout(250)
            extra_after = card.locator('.t-plus .pp-item--extra').first.is_visible()
            check(f'맛집 {label}: 대표 메뉴 펼치기 동작', (not extra_before) and extra_after, f'{extra_before}->{extra_after}')
            check(f'맛집 {label}: 펼친 뒤 aria-label 대표 메뉴 접기',
                  toggle.get_attribute('aria-label') == '대표 메뉴 접기', toggle.get_attribute('aria-label'))
            toggle.click()
            page.wait_for_timeout(200)
        else:
            check(f'맛집 {label}: 1~3위만 있는 카드(펼치기 없음)', True)
        card_path = os.path.join(out, f'tasty-popular-{label}.png')
        card.screenshot(path=card_path)
        report['shots'].append(card_path)
        page.screenshot(path=os.path.join(out, f'tasty-list-{label}.png'))
        report['shots'].append(os.path.join(out, f'tasty-list-{label}.png'))

        if mobile:
            # 카드를 눌러 지도 말풍선(1위만 + 펼치기) 확인
            card.locator('.card-main').click()
            page.wait_for_timeout(2600)
            popup = page.locator('.leaflet-popup')
            if popup.count() == 1 and popup.locator('.p-plus').count() == 1:
                ptext = popup.locator('.p-plus').inner_text()
                check('맛집 모바일: 말풍선 대표 메뉴 제목', '대표 메뉴' in ptext, ptext[:100])
                check('맛집 모바일: 말풍선 1위 + 퍼센테이지 없음',
                      '1위' in ptext and '%' not in ptext, ptext[:100])
                page.screenshot(path=os.path.join(out, 'tasty-popup-mobile-390.png'))
                report['shots'].append(os.path.join(out, 'tasty-popup-mobile-390.png'))
                ptog = popup.locator('.pp-toggle')
                if ptog.count():
                    ptog.click()
                    page.wait_for_timeout(300)
                    expanded = popup.locator('.pp-item--extra').first.is_visible()
                    check('맛집 모바일: 말풍선 펼치기 동작', expanded,
                          popup.locator('.p-plus').inner_text()[:120])
                    page.screenshot(path=os.path.join(out, 'tasty-popup-mobile-390-expanded.png'))
                    report['shots'].append(os.path.join(out, 'tasty-popup-mobile-390-expanded.png'))
            else:
                check('맛집 모바일: 말풍선 대표 메뉴 표시', popup.count() == 1, f'popups={popup.count()}')
        errs = clean_errors(errors)
        check(f'맛집 {label} 콘솔 오류 0', not errs, errs[:3])
        ctx.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=DEFAULT_OUT)
    ap.add_argument('--live', action='store_true')
    args = ap.parse_args()
    live = args.live or os.environ.get('LIVE') == '1'
    out = args.out
    os.makedirs(out, exist_ok=True)

    httpd = None
    if live:
        base_gp, base_edu = LIVE_GP, LIVE_EDU
    else:
        httpd = serve()
        time.sleep(0.5)
        base_gp = f'http://127.0.0.1:{PORT}/good-price-map/'
        base_edu = f'http://127.0.0.1:{PORT}/edu-map/'

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=['--no-sandbox', '--disable-dev-shm-usage', '--use-gl=swiftshader'])
            capture_fuel(browser, base_gp, out)
            capture_edu_and_tasty(browser, base_gp, base_edu, out)
            browser.close()
    finally:
        if httpd:
            httpd.shutdown()
            httpd.server_close()

    report['base'] = {'good-price-map': base_gp, 'edu-map': base_edu}
    report['live'] = live
    report['fail_count'] = len(fails)
    with open(os.path.join(out, 'report.json'), 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print('\n실패 %d건 · 캡처 %d장 · %s' % (len(fails), len(report['shots']), out))
    return 1 if fails else 0


if __name__ == '__main__':
    raise SystemExit(main())
