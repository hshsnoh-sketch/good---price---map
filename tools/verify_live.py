#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""라이브(GitHub Pages) 검증 — 맛있는 지도/우리동네 할인 지도 핀 클릭 후 정보창 유지 + 스크린샷.

배포 후 실행:
  python3 tools/verify_live.py

- 모바일 390×844(터치) · 데스크톱 1440×900
- ?mode=tasty · 기본(우리동네 할인 지도)에서 핀을 눌러 1.2초 뒤 정보창이 열려 있는지 확인
- 모바일 맛있는 지도 화면을 downloads/tasty-pin-popup-fixed.png 로 저장
"""
import json
import os
import sys

_SYSROOT = '/workspace/tmp/sysroot/usr/lib/x86_64-linux-gnu'
if os.path.isdir(_SYSROOT):
    os.environ['LD_LIBRARY_PATH'] = _SYSROOT + ((':' + os.environ['LD_LIBRARY_PATH']) if os.environ.get('LD_LIBRARY_PATH') else '')

BASE = 'https://hshsnoh-sketch.github.io/good---price---map/'
OUT = '/workspace/downloads'
SEL = {
    'tasty': '.t-pin',
    'money': '.pin--chakhan, .pin--both, .pin--onnuri, .pin--family, .pin--market, .pin--zone',
}


def pins(page, sel):
    return page.eval_on_selector_all(sel, """els => els.map(el => {
        const r = el.getBoundingClientRect();
        const x = r.x + r.width / 2, y = r.y + r.height / 2;
        const top = document.elementFromPoint(x, y);
        return {x: x, y: y, hit: !!top && el.contains(top)};})""")


def main():
    from playwright.sync_api import sync_playwright

    os.makedirs(OUT, exist_ok=True)
    fails, summary = [], {}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=['--no-sandbox', '--disable-dev-shm-usage'])
        for mode, sel in SEL.items():
            for label, w, h, mobile in (('mobile', 390, 844, True), ('desktop', 1440, 900, False)):
                ctx = browser.new_context(viewport={'width': w, 'height': h}, has_touch=mobile,
                                          is_mobile=mobile, locale='ko-KR',
                                          device_scale_factor=2 if mobile else 1)
                page = ctx.new_page()
                errors = []
                errors_http = []
                page.on('pageerror', lambda e: errors.append(str(e)))
                page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
                page.on('response', lambda r: errors_http.append(f'{r.status} {r.url}') if r.status >= 400 else None)
                url = BASE + ('?mode=tasty' if mode == 'tasty' else '')
                page.goto(url, wait_until='networkidle')
                page.wait_for_timeout(5000)
                found = [x for x in pins(page, sel) if x['hit']]
                rec = {'url': url, 'pins': len(found), 'errors': errors[:3], 'http': errors_http[:3]}
                if found:
                    pin = found[0]
                    if mobile:
                        page.touchscreen.tap(pin['x'], pin['y'])
                    else:
                        page.mouse.click(pin['x'], pin['y'])
                    page.wait_for_timeout(1200)
                    rec['popup_after_1_2s'] = page.evaluate("() => document.querySelectorAll('.leaflet-popup').length")
                    rec['popup_text'] = (page.evaluate(
                        "() => (document.querySelector('.leaflet-popup-content')||{}).innerText||''").strip()[:40])
                    name = f'tasty-pin-popup-fixed.png' if (mode == 'tasty' and mobile) else f'live-{mode}-{label}.png'
                    page.screenshot(path=os.path.join(OUT, name))
                    rec['screenshot'] = os.path.join(OUT, name)
                summary[f'{mode}-{label}'] = rec
                if not found or rec.get('popup_after_1_2s', 0) < 1 or errors or errors_http:
                    fails.append(f'{mode}-{label}')
                ctx.close()
        browser.close()
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print()
    if fails:
        print('실패:', ', '.join(fails))
        return 1
    print('전체 통과')
    return 0


if __name__ == '__main__':
    sys.exit(main())
