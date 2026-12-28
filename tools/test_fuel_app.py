#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""주유 탭 브라우저 회귀 테스트 (v1.1: 오피넷 주유소 최저가 + 한국환경공단 전기차충전소).

확인 항목
  · 휘발유/경유 모드: 목록 267곳, 최저가 TOP 5 배지, 셀프·24시간 조건 칩, 지역 세그먼트
  · 전기차충전 모드: 272곳 로드(공동주택시설·초·중·고등학교·오피스텔·아파트 제외), 조건 칩이 급속·완속으로 교체, 충전소 대수·급속 보유 표기,
    지역·검색·급속 필터, 상세 카드·팝업, 헤더 통계, 안내 문구
  · 모드 왕복(전기차충전 → 휘발유) 뒤에도 TOP 5·기존 기능 유지, 콘솔 오류 없음
사용:
  python3 tools/test_fuel_app.py                 # 로컬 HTTP 서버로 실행
  FUEL_SCREENSHOT_DIR=browser python3 tools/test_fuel_app.py   # 스크린샷도 저장
"""
import json
import os
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FUEL = json.load(open(os.path.join(ROOT, 'data', 'fuel.json'), encoding='utf-8'))
EV = json.load(open(os.path.join(ROOT, 'data', 'ev_chargers.json'), encoding='utf-8'))
FUEL_ITEMS = FUEL['items']
EV_ITEMS = EV['items']
EV_COUNTS = (EV.get('meta') or {}).get('counts') or {}
EV_EXCLUDED = (EV.get('meta') or {}).get('excludedFacility') or {}
TOTAL_FUEL = len(FUEL_ITEMS)
TOTAL_EV = len(EV_ITEMS)
EV_FAST = sum(1 for row in EV_ITEMS if row.get('hasFast'))
EV_ASAN = sum(1 for row in EV_ITEMS if row.get('region') == '아산시')
EV_SEOBUK = sum(1 for row in EV_ITEMS if row.get('region') == '서북구')
EV_NAMES = {row.get('name') for row in EV_ITEMS}
EXCLUDED_SAMPLE = ('두정역푸르지오아파트', '천안초등학교', '천안중학교', '설화고등학교', '남경오피스텔')
LEFTOVER_KEYWORDS = ('아파트', '초등학교', '중학교', '고등학교', '오피스텔')
ERRORS = []
FAILS = []


def region_top_ids(fuel):
    """전체 보기 TOP 5 강조 대상 — 서북구·동남구·아산시를 각각 따로 정렬해 지역마다 5곳(총 15곳)."""
    ids = set()
    for region in ('서북구', '동남구', '아산시'):
        pool = [row for row in FUEL_ITEMS
                if (row.get('district') or row.get('region')) == region
                and isinstance((row.get('prices') or {}).get(fuel), (int, float))
                and (row.get('prices') or {}).get(fuel) > 0]
        pool.sort(key=lambda r: (r['prices'][fuel], str(r.get('name') or '')))
        ids.update(row['id'] for row in pool[:5])
    return ids


TOP_GASOLINE_IDS = region_top_ids('gasoline')
SELF_TOP_GASOLINE = sum(1 for row in FUEL_ITEMS if row.get('self') and row['id'] in TOP_GASOLINE_IDS)
MAP_INSTRUMENT = """document.addEventListener('DOMContentLoaded',()=>{
  if(!window.L)return;const factory=window.L.map;
  window.L.map=function(...args){const map=factory.apply(this,args);window.__fuelMap=map;return map;};
},{once:true});"""
MAP_READY = """() => {
  const map=window.__fuelMap;if(!map)return false;
  const layer=Object.values(map._layers).find(x=>x._glMap);
  if(layer)return layer._glMap.isStyleLoaded()&&layer._glMap.isSourceLoaded('openmaptiles');
  return document.querySelectorAll('.leaflet-tile-loaded').length>0;
}"""


def wait_for_map_tiles(page, label):
    try:
        page.wait_for_function(MAP_READY, timeout=30000)
        page.wait_for_timeout(700)
        print('  ✓ ' + label)
        return True
    except Exception as exc:
        print(f'  ! {label} — 외부 타일 응답 지연으로 캡처 생략 ({type(exc).__name__})')
        return False


def serve():
    handler = lambda *args, **kwargs: SimpleHTTPRequestHandler(*args, directory=ROOT, **kwargs)
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def main():
    from playwright.sync_api import sync_playwright

    server = serve()
    base = f'http://127.0.0.1:{server.server_address[1]}/fuel.html'
    shots = os.environ.get('FUEL_SCREENSHOT_DIR')
    if shots:
        os.makedirs(shots, exist_ok=True)

    def check(label, ok, detail=''):
        print(('  ✓ ' if ok else '  ✗ ') + label + (f' — {detail}' if detail else ''))
        if not ok:
            FAILS.append(label)

    try:
        # ── 자료 기준 (2026-12-17: 공동주택시설 + 초·중·고등학교·오피스텔·아파트 제외) ──
        check(f'충전소 {TOTAL_EV}곳(공동주택시설·학교·오피스텔 제외)', TOTAL_EV == 272, f'{TOTAL_EV}곳')
        check('목록에 공동주택시설(아파트·사옥) 없음',
              not any(row.get('facilityType') == '공동주택시설' for row in EV_ITEMS),
              f"{sum(1 for row in EV_ITEMS if row.get('facilityType') == '공동주택시설')}곳")
        leftovers = [row['name'] for row in EV_ITEMS
                     if any(k in str(row.get('name') or '') or k in str(row.get('facilitySub') or '')
                            for k in LEFTOVER_KEYWORDS)]
        check('목록에 아파트·초·중·고등학교·오피스텔 없음', not leftovers, ', '.join(leftovers[:5]))
        check('제외 대상 충전소가 실제로 빠짐(두정역푸르지오·천안초·천안중·설화고·남경오피스텔)',
              not (set(EXCLUDED_SAMPLE) & EV_NAMES), ', '.join(sorted(set(EXCLUDED_SAMPLE) & EV_NAMES)))
        check('제외 613곳 기록(공동주택 575·초 16·중 9·고 8·오피스텔 4·아파트 1)',
              EV_EXCLUDED.get('stations') == 613
              and (EV_EXCLUDED.get('byReason') or {}).get('공동주택시설') == 575
              and (EV_EXCLUDED.get('byReason') or {}).get('고등학교') == 8,
              json.dumps(EV_EXCLUDED.get('byReason') or {}, ensure_ascii=False))
        check('급속 보유 137곳', EV_FAST == 137, f'{EV_FAST}곳')
        check('천안 157·아산 115', TOTAL_EV - EV_ASAN == 157 and EV_ASAN == 115,
              f'{TOTAL_EV - EV_ASAN}/{EV_ASAN}')

        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context(viewport={'width': 1440, 'height': 1000}, locale='ko-KR')
            page = context.new_page()
            page.add_init_script(MAP_INSTRUMENT)
            page.on('console', lambda msg: ERRORS.append('console: ' + msg.text) if msg.type == 'error' else None)
            page.on('pageerror', lambda exc: ERRORS.append('pageerror: ' + str(exc)))
            page.goto(base, wait_until='domcontentloaded')
            page.wait_for_function(f"() => document.querySelectorAll('#result-list .result-item').length === {TOTAL_FUEL}", timeout=30000)
            desktop_tiles_ready = wait_for_map_tiles(page, 'PC Warm Sage 벡터 타일 렌더 완료')

            # ── 휘발유 모드 (기존 기능 유지) ──
            check(f'휘발유 모드 목록 {TOTAL_FUEL}곳', page.locator('#result-list .result-item').count() == TOTAL_FUEL)
            check('유종 칩 3개(휘발유·경유·전기차충전)',
                  page.locator('#fuel-type-chips .chip').count() == 3
                  and page.locator('[data-fuel="ev"]').count() == 1)
            check('휘발유 칩 눌림·전기차충전 칩 해제',
                  page.get_attribute('[data-fuel="gasoline"]', 'aria-pressed') == 'true'
                  and page.get_attribute('[data-fuel="ev"]', 'aria-pressed') == 'false')
            check('주유 조건 칩(셀프·24시간) 표시 · 전기차 조건 칩 숨김',
                  page.locator('#fuel-cond-chips').is_visible() and page.locator('#ev-cond-chips').is_hidden())
            badges = page.locator('#result-list .top-badge')
            badge_texts = badges.all_inner_texts()
            check('지역별 최저가 TOP 5 배지 15곳 표시(서북·동남·아산 각 5곳)',
                  badges.count() == 15
                  and all(sum(1 for t in badge_texts if t.startswith(short + ' ')) == 5
                          for short in ('서북', '동남', '아산')),
                  f"배지 {badges.count()}개")
            check('주유소 통계 표시', '주유소' in page.locator('#fuelStats').inner_text(),
                  page.locator('#fuelStats').inner_text())
            check('자료 출처에 오피넷 표시', '오피넷' in page.locator('.fuel-srcbar').inner_text())
            check('자료 출처에 © 한국석유공사 (오피넷) 표기',
                  '© 한국석유공사 (오피넷)' in page.locator('.fuel-srcbar').inner_text(),
                  page.locator('.fuel-srcbar').inner_text())
            credit = page.locator('.fuel-credit')
            check('하단 유가 출처·공식 URL 표시',
                  credit.count() == 1 and '© 한국석유공사 (오피넷)' in credit.inner_text()
                  and credit.locator('a[href="https://www.opinet.co.kr"]').count() == 1,
                  credit.inner_text() if credit.count() else 'missing')
            cheapest = sorted((row for row in FUEL_ITEMS if (row.get('prices') or {}).get('gasoline')),
                              key=lambda r: r['prices']['gasoline'])[0]
            check('최저가 1위 매장이 TOP 1 배지', cheapest['name'] in page.locator('#result-list .result-item').first.inner_text(),
                  page.locator('#result-list .result-item').first.inner_text()[:60])

            page.click('[data-condition="self"]')
            # 앱의 셀프 조건은 헤더 통계(셀프 186곳)와 같이 휘발유 가격 미신고 셀프 매장(㈜삼화에너지 아산)도 포함한다.
            self_expected = sum(1 for row in FUEL_ITEMS if row.get('self'))
            page.wait_for_timeout(300)
            check('셀프 조건 필터(검색·조건과 무관하게 지역별 TOP 5 강조 유지)',
                  page.locator('#result-list .result-item').count() <= self_expected
                  and page.locator('#result-list .top-badge').count() == SELF_TOP_GASOLINE,
                  f'{page.locator("#result-list .result-item").count()}곳 · 배지 {page.locator("#result-list .top-badge").count()}개')
            page.click('[data-condition="self"]')
            page.click('[data-fuel="diesel"]')
            page.wait_for_timeout(400)
            check('경유 모드 전환', page.get_attribute('[data-fuel="diesel"]', 'aria-pressed') == 'true'
                  and '경유' in page.locator('#fuel-sort-label').inner_text())
            page.click('[data-fuel="gasoline"]')
            page.wait_for_timeout(300)

            # ── 전기차충전 모드 ──
            page.click('[data-fuel="ev"]')
            page.wait_for_function(f"() => document.querySelectorAll('#result-list .result-item').length === {TOTAL_EV}", timeout=30000)
            check(f'전기차충전 모드 목록 {TOTAL_EV}곳', page.locator('#result-list .result-item').count() == TOTAL_EV)
            check('전기차충전 칩 눌림·휘발유 칩 해제',
                  page.get_attribute('[data-fuel="ev"]', 'aria-pressed') == 'true'
                  and page.get_attribute('[data-fuel="gasoline"]', 'aria-pressed') == 'false')
            check('조건 칩이 급속·완속으로 교체',
                  page.locator('#fuel-cond-chips').is_hidden() and page.locator('#ev-cond-chips').is_visible()
                  and page.locator('[data-ev-condition="fast"]').count() == 1
                  and page.locator('[data-ev-condition="slow"]').count() == 1)
            check('헤더 통계가 충전소 기준으로 갱신',
                  f'충전소 {TOTAL_EV:,}곳' in page.locator('#fuelStats').inner_text(),
                  page.locator('#fuelStats').inner_text())
            check('자료 출처에 한국환경공단 표시', '한국환경공단' in page.locator('.fuel-srcbar').inner_text())
            check('실시간 충전 여부 미제공 안내', '실시간' in page.locator('#fuel-data-note').inner_text(),
                  page.locator('#fuel-data-note').inner_text())
            check('공동주택·학교·오피스텔 제외 기준 안내',
                  '제외한 기준' in page.locator('#fuel-data-note').inner_text()
                  and '학교' in page.locator('#fuel-data-note').inner_text(),
                  page.locator('#fuel-data-note').inner_text()[:110])
            check('검색 힌트가 실제 포함 시설로 교체',
                  '공영주차장' in page.get_attribute('#fuel-search', 'placeholder'),
                  page.get_attribute('#fuel-search', 'placeholder'))
            check('지도 범례·목록 제목이 전기차 기준으로 교체',
                  '급속' in page.locator('.map-legend').inner_text()
                  and page.locator('#fuel-list-title').inner_text().strip() == '충전소 목록')
            check('TOP 5 배지 없음(전기차 모드)', page.locator('#result-list .top-badge').count() == 0)
            first_ev = page.locator('#result-list .result-item').first
            check('급속 보유 충전소가 목록 맨 위', '급속' in first_ev.inner_text(), first_ev.inner_text()[:80])

            page.click('[data-ev-condition="fast"]')
            page.wait_for_function(f"() => document.querySelectorAll('#result-list .result-item').length === {EV_FAST}")
            check(f'급속 필터 {EV_FAST}곳', page.locator('#result-list .result-item').count() == EV_FAST)
            page.click('[data-ev-condition="fast"]')
            page.wait_for_function(f"() => document.querySelectorAll('#result-list .result-item').length === {TOTAL_EV}")

            page.click('.seg-b[data-region="아산시"]')
            page.wait_for_function(f"() => document.querySelectorAll('#result-list .result-item').length === {EV_ASAN}")
            check(f'지역 아산 {EV_ASAN}곳', page.locator('#result-list .result-item').count() == EV_ASAN
                  and '아산' in page.locator('#results-summary').inner_text(),
                  page.locator('#results-summary').inner_text()[:70])
            page.click('.seg-b[data-region="서북구"]')
            page.wait_for_function(f"() => document.querySelectorAll('#result-list .result-item').length === {EV_SEOBUK}")
            check(f'지역 천안 서북 {EV_SEOBUK}곳', page.locator('#result-list .result-item').count() == EV_SEOBUK)
            page.click('.seg-b[data-region="all"]')
            page.wait_for_function(f"() => document.querySelectorAll('#result-list .result-item').length === {TOTAL_EV}")

            page.fill('#fuel-search', '공영주차장')
            page.wait_for_timeout(400)
            apt = page.locator('#result-list .result-item').count()
            check('충전소 검색(공영주차장)', 0 < apt < TOTAL_EV, f'{apt}곳')
            page.fill('#fuel-search', '')
            page.wait_for_timeout(300)

            sample = next(row for row in EV_ITEMS if row.get('hasFast') and row.get('chargerCount', 0) >= 2)
            page.locator(f'#result-list .result-item[data-id="{sample["id"]}"]').evaluate('(el) => el.click()')
            page.wait_for_function("name => document.querySelector('#fuel-detail h2')?.innerText === name", arg=sample['name'])
            detail = page.locator('#fuel-detail').inner_text()
            check('충전소 상세: 시설구분·운영기관·충전기 대수·타입',
                  sample['facilityType'] in detail and f"{sample['chargerCount']}대" in detail
                  and '급속' in detail and '완속' in detail and sample['operator'] in detail, detail[:120])
            check('충전소 상세: 출처에 한국환경공단', '한국환경공단' in detail)
            try:
                page.wait_for_selector('.leaflet-popup', timeout=8000)
                popup_ok = page.locator('.leaflet-popup').count() == 1
            except Exception:
                popup_ok = False
            check('충전소 선택 시 지도 팝업 표시', popup_ok)
            check('팝업에 실시간 미제공 안내', '실시간' in page.locator('.leaflet-popup').inner_text())
            if shots and desktop_tiles_ready:
                page.wait_for_timeout(500)
                page.screenshot(path=os.path.join(shots, 'ev-desktop.png'))

            # ── 모드 왕복 ──
            page.click('[data-fuel="gasoline"]')
            page.wait_for_function(f"() => document.querySelectorAll('#result-list .result-item').length === {TOTAL_FUEL}")
            check('휘발유로 돌아오면 기존 목록·TOP 5 복귀',
                  page.locator('#result-list .top-badge').count() == 15
                  and page.locator('#ev-cond-chips').is_hidden()
                  and page.locator('#fuel-cond-chips').is_visible())
            check('휘발유 복귀 시 통계·범례·목록 제목도 복귀',
                  '주유소' in page.locator('#fuelStats').inner_text()
                  and 'TOP 5' in page.locator('.map-legend').inner_text()
                  and page.locator('#fuel-list-title').inner_text().strip() == '주유소 목록')
            page.click('[data-fuel="ev"]')
            page.wait_for_function(f"() => document.querySelectorAll('#result-list .result-item').length === {TOTAL_EV}")
            check('다시 전기차충전으로 전환(자료 재사용)', page.locator('#result-list .result-item').count() == TOTAL_EV)

            page.click('[data-fuel="gasoline"]')
            page.wait_for_function(f"() => document.querySelectorAll('#result-list .result-item').length === {TOTAL_FUEL}")
            page.locator('#result-list .result-item').first.click()
            page.wait_for_timeout(500)
            fuel_detail = page.locator('#fuel-detail').inner_text()
            check('주유소 상세 출처에 © 한국석유공사 (오피넷)', '© 한국석유공사 (오피넷)' in fuel_detail, fuel_detail[-160:])
            check('주유소 상세 출처 링크가 공식 URL',
                  page.locator('#fuel-detail a[href="https://www.opinet.co.kr"]').count() == 1)
            if page.locator('.leaflet-popup').count():
                check('주유소 팝업 출처에 © 한국석유공사 (오피넷)',
                      '© 한국석유공사 (오피넷)' in page.locator('.leaflet-popup').inner_text(),
                      page.locator('.leaflet-popup').inner_text()[-80:])

            if shots:
                page.screenshot(path=os.path.join(shots, 'fuel-desktop.png'))
            context.close()

            # ── 모바일 ──
            mobile_ctx = browser.new_context(viewport={'width': 390, 'height': 844}, locale='ko-KR', is_mobile=True, has_touch=True)
            mobile = mobile_ctx.new_page()
            mobile.add_init_script(MAP_INSTRUMENT)
            mobile.on('console', lambda msg: ERRORS.append('mobile console: ' + msg.text) if msg.type == 'error' else None)
            mobile.on('pageerror', lambda exc: ERRORS.append('mobile pageerror: ' + str(exc)))
            mobile.goto(base, wait_until='domcontentloaded')
            mobile.wait_for_function(f"() => document.querySelectorAll('#result-list .result-item').length === {TOTAL_FUEL}", timeout=30000)
            mobile_tiles_ready = wait_for_map_tiles(mobile, '모바일 Warm Sage 벡터 타일 렌더 완료')
            mobile.click('[data-fuel="ev"]')
            mobile.wait_for_function(f"() => document.querySelectorAll('#result-list .result-item').length === {TOTAL_EV}", timeout=30000)
            mobile_state = mobile.evaluate("""() => ({
              scroll: document.documentElement.scrollWidth, client: document.documentElement.clientWidth,
              map: document.querySelector('#fuel-map').getBoundingClientRect().height,
              pins: document.querySelectorAll('.leaflet-marker-icon').length,
              evChips: [...document.querySelectorAll('#ev-cond-chips .chip')].map(x => x.innerText.trim()),
              stats: document.querySelector('#fuelStats').innerText.replace(/\\s+/g,' ').trim(),
            })""")
            check('모바일 가로 넘침 없음·지도·핀 표시',
                  mobile_state['scroll'] <= mobile_state['client'] + 1 and mobile_state['map'] >= 280
                  and mobile_state['pins'] > 0, str(mobile_state))
            check('모바일 전기차 조건 칩·통계', mobile_state['evChips'] == ['급속', '완속']
                  and '충전소' in mobile_state['stats'], str(mobile_state['evChips']))
            mobile.locator('#result-list .result-item').first.click()
            mobile.wait_for_timeout(600)
            check('모바일 충전소 상세 표시', mobile.locator('#fuel-detail h2').count() == 1)
            if shots and mobile_tiles_ready:
                mobile.screenshot(path=os.path.join(shots, 'ev-mobile.png'), full_page=True)
            mobile_ctx.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()

    check('브라우저 콘솔·페이지 오류 없음', not ERRORS, ' | '.join(ERRORS[:5]))
    print('\n' + ('✓ 전체 통과' if not FAILS else f'✗ 실패 {len(FAILS)}건: {FAILS}'))
    return 1 if FAILS else 0


if __name__ == '__main__':
    raise SystemExit(main())
