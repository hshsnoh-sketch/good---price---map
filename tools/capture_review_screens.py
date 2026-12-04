from pathlib import Path
import json
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT.parent / 'previews'
OUT.mkdir(parents=True, exist_ok=True)
URL = 'http://127.0.0.1:8765/'

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path='/usr/bin/chromium', headless=True,
                                args=['--no-sandbox', '--disable-dev-shm-usage'])
    context = browser.new_context(locale='ko-KR', device_scale_factor=1)
    page = context.new_page()
    errors = []
    failed_requests = []
    http_errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.on('console', lambda msg: errors.append('console: ' + msg.text) if msg.type == 'error' else None)
    page.on('requestfailed', lambda req: failed_requests.append({'url': req.url, 'failure': req.failure}))
    page.on('response', lambda res: http_errors.append({'url': res.url, 'status': res.status}) if res.status >= 400 else None)

    def details():
        return page.evaluate('''() => ({
          title: document.title,
          size: {width: innerWidth, height: innerHeight, bodyWidth: document.body.scrollWidth,
                 docWidth: document.documentElement.scrollWidth},
          canvas: (() => {const c=document.querySelector('#map .maplibregl-canvas');
            return c?{width:c.width,height:c.height,cssWidth:c.clientWidth,cssHeight:c.clientHeight}:null})(),
          leafletMarkers: document.querySelectorAll('#map .leaflet-marker-icon').length,
          attribution: [...document.querySelectorAll('#map .maplibregl-ctrl-attrib, #map .leaflet-control-attribution')]
            .map(e=>({text:e.innerText.trim(),visible:!!(e.offsetWidth||e.offsetHeight||e.getClientRects().length)})),
          stamp: document.querySelector('.era')?.innerText,
          activeMode: document.querySelector('.mode.is-on')?.dataset.mode,
          activeTitle: document.querySelector('.banner-lead:not([hidden]) h1')?.innerText,
          listHasPlaceCount: /\\d[\\d,]*\\s*(?:곳|점포)\\b/.test(document.querySelector('#list')?.innerText || ''),
          mapBg: getComputedStyle(document.querySelector('#map')).backgroundColor
        })''')

    def visit(width, height, filename):
        page.set_viewport_size({'width': width, 'height': height})
        page.goto(URL, wait_until='domcontentloaded', timeout=60000)
        page.wait_for_selector('#map .maplibregl-canvas', timeout=45000)
        page.wait_for_timeout(9000)
        result = details()
        page.screenshot(path=str(OUT / filename), full_page=False, animations='disabled')
        return result

    def switch_to_tasty(filename):
        page.locator('.mode[data-mode="tasty"]').click()
        page.wait_for_function("() => document.body.classList.contains('mode-tasty') && !document.querySelector('#controlsTasty').hidden")
        page.wait_for_timeout(800)
        result = details()
        page.screenshot(path=str(OUT / filename), full_page=False, animations='disabled')
        return result

    desktop_money = visit(1440, 1000, 'money-desktop.png')
    popup_open = False
    for _ in range(5):
        singles = page.locator('#map .leaflet-marker-icon:not(.marker-cluster)')
        if singles.count():
            singles.first.click(force=True, timeout=4000)
            page.wait_for_timeout(500)
            popup_open = page.locator('#map .leaflet-popup').count() > 0
            if popup_open:
                break
        else:
            clusters = page.locator('#map .marker-cluster')
            if not clusters.count():
                break
            clusters.first.click(force=True, timeout=4000)
            page.wait_for_timeout(650)
    page.locator('button[data-benefit="onnuri"]').click()
    page.wait_for_timeout(700)
    benefit_filter_works = page.locator('button[data-benefit="onnuri"]').evaluate("e=>e.classList.contains('is-on')")
    desktop_tasty = switch_to_tasty('tasty-desktop.png')

    mobile_money = visit(390, 844, 'money-mobile.png')
    mobile_tasty = switch_to_tasty('tasty-mobile.png')

    result = {
      'desktopMoney': desktop_money,
      'desktopTasty': desktop_tasty,
      'mobileMoney': mobile_money,
      'mobileTasty': mobile_tasty,
      'checks': {
        'vectorCanvasPresent': bool(desktop_money['canvas'] and desktop_money['canvas']['cssWidth'] > 0),
        'attributionVisible': any(x['visible'] and 'OpenFreeMap' in x['text'] and 'OpenStreetMap' in x['text']
                                  for x in desktop_money['attribution']),
        'periodStampVisible': desktop_money['stamp'] == '2026년 12월 · 천안·아산',
        'benefitFilterWorks': benefit_filter_works,
        'tastyModeWorks': desktop_tasty['activeMode'] == 'tasty' and mobile_tasty['activeMode'] == 'tasty',
        'mobileNoHorizontalOverflow': mobile_money['size']['bodyWidth'] <= mobile_money['size']['width']
                                      and mobile_money['size']['docWidth'] <= mobile_money['size']['width'],
        'mobileAttributionVisible': any(x['visible'] and 'OpenFreeMap' in x['text'] for x in mobile_money['attribution']),
        'visibleMarkersDesktop': desktop_money['leafletMarkers'] > 0,
        'leafletPopupOpens': popup_open,
        'noPlaceCountMoney': not desktop_money['listHasPlaceCount'] and not mobile_money['listHasPlaceCount'],
        'noPlaceCountTasty': not desktop_tasty['listHasPlaceCount'] and not mobile_tasty['listHasPlaceCount'],
        'pageErrors': errors,
        'httpErrors': http_errors,
        'cancelledRequests': [r for r in failed_requests if 'ERR_ABORTED' in (r['failure'] or '')],
        'unexpectedFailedRequests': [r for r in failed_requests if 'ERR_ABORTED' not in (r['failure'] or '')],
      },
      'screenshots': [str(OUT / name) for name in
                      ('money-desktop.png', 'money-mobile.png', 'tasty-desktop.png', 'tasty-mobile.png')]
    }
    (OUT / 'discount-tasty-browser-check.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    browser.close()
