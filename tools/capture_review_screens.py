from pathlib import Path
import json
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT.parent.parent / 'preview'
OUT.mkdir(parents=True, exist_ok=True)
URL = 'http://127.0.0.1:8765/'

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path='/usr/bin/chromium', headless=True, args=['--no-sandbox', '--disable-dev-shm-usage'])
    context = browser.new_context(locale='ko-KR', device_scale_factor=1)
    page = context.new_page()
    errors = []
    failed_requests = []
    http_errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.on('console', lambda msg: errors.append('console: ' + msg.text) if msg.type == 'error' else None)
    page.on('requestfailed', lambda req: failed_requests.append({'url': req.url, 'failure': req.failure}))
    page.on('response', lambda res: http_errors.append({'url': res.url, 'status': res.status}) if res.status >= 400 else None)

    def visit(width, height, filename):
        page.set_viewport_size({'width': width, 'height': height})
        page.goto(URL, wait_until='domcontentloaded', timeout=60000)
        page.wait_for_selector('#map .maplibregl-canvas', timeout=45000)
        page.wait_for_timeout(9000)
        details = page.evaluate('''() => ({
          title: document.title,
          size: {width: innerWidth, height: innerHeight, bodyWidth: document.body.scrollWidth, docWidth: document.documentElement.scrollWidth},
          canvas: (() => {const c=document.querySelector('#map .maplibregl-canvas');return c?{width:c.width,height:c.height,cssWidth:c.clientWidth,cssHeight:c.clientHeight}:null})(),
          mapTiles: document.querySelectorAll('#map .maplibregl-canvas').length,
          leafletMarkers: document.querySelectorAll('#map .leaflet-marker-icon').length,
          attribution: [...document.querySelectorAll('#map .maplibregl-ctrl-attrib, #map .leaflet-control-attribution')].map(e=>({text:e.innerText.trim(),visible:!!(e.offsetWidth||e.offsetHeight||e.getClientRects().length)})),
          stamp: document.querySelector('.era')?.innerText,
          activeMode: document.querySelector('.mode.is-on .mode-t')?.innerText,
          mapBg: getComputedStyle(document.querySelector('#map')).backgroundColor
        })''')
        page.screenshot(path=str(OUT / filename), full_page=False, animations='disabled')
        return details

    desktop = visit(1440, 1000, 'desktop-warm-sage.png')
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
    # Exercise an existing category filter and the alternate mode in the live DOM.
    page.locator('button[data-benefit="onnuri"]').click()
    page.wait_for_timeout(700)
    filter_ok = page.locator('button[data-benefit="onnuri"]').evaluate("e=>e.classList.contains('is-on')")
    page.locator('.mode[data-mode="tasty"]').click()
    page.wait_for_timeout(700)
    tasty_ok = page.locator('.banner-lead[data-panel="tasty"]').is_visible()
    mobile = visit(390, 844, 'mobile-warm-sage.png')
    page.locator('.mode[data-mode="tasty"]').click()
    page.wait_for_timeout(500)
    mobile_tasty_ok = page.locator('.banner-lead[data-panel="tasty"]').is_visible()
    result = {
      'desktop': desktop,
      'mobile': mobile,
      'checks': {
        'vectorCanvasPresent': bool(desktop['canvas'] and desktop['canvas']['cssWidth'] > 0),
        'attributionVisible': any(x['visible'] and 'OpenFreeMap' in x['text'] and 'OpenStreetMap' in x['text'] for x in desktop['attribution']),
        'periodStampVisible': desktop['stamp'] == '2026년 12월 · 천안·아산',
        'benefitFilterWorks': filter_ok,
        'tastyModeWorks': tasty_ok and mobile_tasty_ok,
        'mobileNoHorizontalOverflow': mobile['size']['bodyWidth'] <= mobile['size']['width'] and mobile['size']['docWidth'] <= mobile['size']['width'],
        'mobileAttributionVisible': any(x['visible'] and 'OpenFreeMap' in x['text'] for x in mobile['attribution']),
        'visibleMarkersDesktop': desktop['leafletMarkers'] > 0,
        'leafletPopupOpens': popup_open,
        'pageErrors': errors,
        'httpErrors': http_errors,
        'cancelledRequests': [r for r in failed_requests if 'ERR_ABORTED' in (r['failure'] or '')],
        'unexpectedFailedRequests': [r for r in failed_requests if 'ERR_ABORTED' not in (r['failure'] or '')],
      },
      'screenshots': [str(OUT / 'desktop-warm-sage.png'), str(OUT / 'mobile-warm-sage.png')]
    }
    (OUT / 'browser-check.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    browser.close()
