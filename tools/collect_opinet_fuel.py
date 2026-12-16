#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""오피넷(한국석유공사) 주유소 가격 수집 → data/fuel.json

  LD_LIBRARY_PATH=/workspace/.local/chromium-deps/usr/lib/x86_64-linux-gnu \
    python3 tools/collect_opinet_fuel.py
  python3 tools/collect_opinet_fuel.py --out data/fuel.json

동작
  1) Playwright(Chromium)로 https://www.opinet.co.kr/searRgSelect.do 를 연다.
  2) 시/도 '충청남도' → 시/군/구 '천안시' · '아산시'를 차례로 고른다.
     (시/군/구를 바꾸면 오피넷이 곧바로 '지역별' 조회 결과를 돌려준다. NetFunnel 대기로 20~40초 걸릴 수 있다.)
  3) 결과 HTML에 박힌 주유소별 값(var B027_P = "1778"; … / fn_osPop 인자와 같은 값)을 파싱한다.
  4) 오피넷 KATEC(TM128, Bessel 1841, lat0=38, lon0=128, k=0.9999, x0=400000, y0=600000)
     좌표를 WGS84(lat, lng)로 변환해 items에 담는다.
  5) data/fuel.json 으로 저장한다. (매일 자동 갱신 루틴에서 그대로 재사용)

값 규칙
  - 보통휘발유 B027_P, 경유 D047_P, 고급휘발유 B034_P, 실내등유 C004_P, LPG K015_P
  - 99999 · 빈값 · 0 이하는 미판매(null)
  - SELF_DIV_CD=Y 셀프, CWSH_YN=Y 세차장, SEL24_YN=Y 24시간, MAINT_YN=Y 경정비, CVS_YN=Y 편의점
  - district: 주소의 '천안시 서북구' → 서북구, '천안시 동남구' → 동남구, '아산시' → 아산시
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import re
import sys
import time

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_OUT = os.path.join(ROOT, 'data', 'fuel.json')
SOURCE_URL = 'https://www.opinet.co.kr/searRgSelect.do'
SIDO = '충청남도'
CITIES = ['천안시', '아산시']
CITY_LABEL = {'천안시': '천안', '아산시': '아산'}

# ── KATEC(TM128, Bessel) → WGS84 ────────────────────────────────────────────
# KATEC: Bessel 1841 / TM, lat0 38N, lon0 128E, k0 .9999, FE 400000, FN 600000
# Bessel→WGS84: 7-parameter Helmert (position vector), EPSG/Korea 관용값
_A = 6377397.155
_RF = 299.1528128
_F = 1.0 / _RF
_E2 = 2 * _F - _F * _F
_EP2 = _E2 / (1 - _E2)
_K0 = 0.9999
_LAT0 = math.radians(38.0)
_LON0 = math.radians(128.0)
_X0 = 400000.0
_Y0 = 600000.0
_DX, _DY, _DZ = -115.80, 474.99, 674.11
_RX, _RY, _RZ = 1.16, -2.31, -1.63        # arc-seconds
_SCALE = 6.43                              # ppm
_WGS_A = 6378137.0
_WGS_F = 1 / 298.257223563
_WGS_E2 = 2 * _WGS_F - _WGS_F * _WGS_F


def _meridional_arc(phi: float) -> float:
    e2 = _E2
    e4 = e2 * e2
    e6 = e4 * e2
    return _A * (
        (1 - e2 / 4 - 3 * e4 / 64 - 5 * e6 / 256) * phi
        - (3 * e2 / 8 + 3 * e4 / 32 + 45 * e6 / 1024) * math.sin(2 * phi)
        + (15 * e4 / 256 + 45 * e6 / 1024) * math.sin(4 * phi)
        - (35 * e6 / 3072) * math.sin(6 * phi)
    )


def katec_to_wgs84(x: float, y: float) -> tuple[float, float]:
    """오피넷 GIS_X_COOR/GIS_Y_COOR(KATEC) → (lat, lng) WGS84."""
    m0 = _meridional_arc(_LAT0)
    m = m0 + (y - _Y0) / _K0
    mu = m / (_A * (1 - _E2 / 4 - 3 * _E2 ** 2 / 64 - 5 * _E2 ** 3 / 256))
    e1 = (1 - math.sqrt(1 - _E2)) / (1 + math.sqrt(1 - _E2))
    phi1 = (
        mu
        + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * math.sin(2 * mu)
        + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * math.sin(4 * mu)
        + (151 * e1 ** 3 / 96) * math.sin(6 * mu)
        + (1097 * e1 ** 4 / 512) * math.sin(8 * mu)
    )
    sin1, cos1, tan1 = math.sin(phi1), math.cos(phi1), math.tan(phi1)
    c1 = _EP2 * cos1 * cos1
    t1 = tan1 * tan1
    n1 = _A / math.sqrt(1 - _E2 * sin1 * sin1)
    r1 = _A * (1 - _E2) / (1 - _E2 * sin1 * sin1) ** 1.5
    d = (x - _X0) / (n1 * _K0)
    phi = phi1 - (n1 * tan1 / r1) * (
        d ** 2 / 2
        - (5 + 3 * t1 + 10 * c1 - 4 * c1 ** 2 - 9 * _EP2) * d ** 4 / 24
        + (61 + 90 * t1 + 298 * c1 + 45 * t1 ** 2 - 252 * _EP2 - 3 * c1 ** 2) * d ** 6 / 720
    )
    lam = _LON0 + (
        d
        - (1 + 2 * t1 + c1) * d ** 3 / 6
        + (5 - 2 * c1 + 28 * t1 - 3 * c1 ** 2 + 8 * _EP2 + 24 * t1 ** 2) * d ** 5 / 120
    ) / cos1

    # geodetic (Bessel) → ECEF
    sp, cp = math.sin(phi), math.cos(phi)
    sl, cl = math.sin(lam), math.cos(lam)
    nu = _A / math.sqrt(1 - _E2 * sp * sp)
    xe = (nu) * cp * cl
    ye = (nu) * cp * sl
    ze = (nu * (1 - _E2)) * sp

    # Helmert 7-param (position vector) → WGS84 ECEF
    rx, ry, rz = (math.radians(v / 3600.0) for v in (_RX, _RY, _RZ))
    s = 1.0 + _SCALE * 1e-6
    x2 = _DX + s * (xe - rz * ye + ry * ze)
    y2 = _DY + s * (rz * xe + ye - rx * ze)
    z2 = _DZ + s * (-ry * xe + rx * ye + ze)

    # ECEF → WGS84 geodetic (iterative)
    lon = math.atan2(y2, x2)
    p = math.hypot(x2, y2)
    lat = math.atan2(z2, p * (1 - _WGS_E2))
    for _ in range(8):
        nu2 = _WGS_A / math.sqrt(1 - _WGS_E2 * math.sin(lat) ** 2)
        lat = math.atan2(z2 + _WGS_E2 * nu2 * math.sin(lat), p)
    return math.degrees(lat), math.degrees(lon)


# ── 수집 ────────────────────────────────────────────────────────────────────
def _station_blocks(text: str) -> list[dict]:
    blocks = re.split(r'(?=\bvar\s+B027_P\s*=)', text)
    items = []
    for blk in blocks[1:]:
        blk = blk.split('fn_marker0', 1)[0]
        d = {}
        for m in re.finditer(r'var\s+([A-Z0-9_]+)\s*=\s*"([^"]*)"\s*;', blk):
            d[m.group(1)] = m.group(2)
        if 'OS_NM' in d and 'GIS_X_COOR' in d:
            items.append(d)
    return items


def fetch_pages(cities: list[str], timeout_ms: int = 240000) -> dict[str, str]:
    """오피넷 지역별 조회 결과 HTML을 도시별로 받아 온다.

    시/군/구 select를 바꾸면 페이지가 /searRgSelect.do 로 폼을 제출해 결과 페이지로 이동한다.
    (NetFunnel 대기 때문에 응답까지 수십 초 걸릴 수 있어 넉넉히 기다린다.)
    """
    from playwright.sync_api import sync_playwright

    out: dict[str, str] = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader'])
        ctx = browser.new_context(
            viewport={'width': 1440, 'height': 900},
            user_agent=('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                        '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'),
        )
        page = ctx.new_page()
        page.goto(SOURCE_URL, wait_until='domcontentloaded', timeout=120000)
        page.wait_for_selector('#SIDO_NM0', timeout=60000)
        page.select_option('#SIDO_NM0', SIDO)
        page.wait_for_function(
            "(name) => [...document.querySelectorAll('#SIGUNGU_NM0 option')].some(o => o.value === name)",
            arg='천안시', timeout=30000)

        for city in cities:
            t0 = time.time()
            # 선택 즉시 폼이 제출되며 결과 페이지로 이동한다.
            with page.expect_navigation(wait_until='domcontentloaded', timeout=timeout_ms):
                page.select_option('#SIGUNGU_NM0', city)
            page.wait_for_selector('#SIDO_NM0', timeout=60000)
            txt = page.content()
            blocks = _station_blocks(txt)
            if not blocks or not all(city in (b.get('RD_ADDR') or '') for b in blocks[:1]):
                # 결과가 비었거나 다른 지역이면 한 번 더 기다려 본다.
                page.wait_for_timeout(3000)
                txt = page.content()
            out[city] = txt
            print(f'  · {city}: {len(_station_blocks(txt))}곳 ({time.time() - t0:.1f}s)', flush=True)
            # 다음 도시 선택을 위해 시/도 목록이 다시 붙을 때까지 잠깐 기다린다.
            page.wait_for_selector('#SIDO_NM0', timeout=30000)
        browser.close()
    return out


# ── 변환 ────────────────────────────────────────────────────────────────────
def _price(v) -> int | None:
    s = str(v if v is not None else '').strip()
    if not re.fullmatch(r'\d+', s):
        return None
    n = int(s)
    if n <= 0 or n >= 99999:
        return None
    return n


def _dt(v) -> str | None:
    s = str(v or '').strip()
    return s if re.match(r'\d{4}-\d{2}-\d{2}', s) else None


def _yn(v) -> bool:
    return str(v or '').strip().upper() == 'Y'


def _phone(v) -> str | None:
    s = str(v or '').strip()
    if not s or re.search(r'0000-0000', s):
        return None
    return s


def _district(address: str, city: str) -> str:
    if city == '아산시':
        return '아산시'
    if '서북구' in address:
        return '서북구'
    if '동남구' in address:
        return '동남구'
    return '동남구' if city == '천안시' else city


def build(data_pages: dict[str, str], collected_at: str) -> dict:
    items = []
    seen = set()
    for city, text in data_pages.items():
        for d in _station_blocks(text):
            uid = (d.get('UNI_ID') or '').strip()
            name = (d.get('OS_NM') or '').strip()
            addr = (d.get('RD_ADDR') or '').strip()
            if not name:
                continue
            key = uid or f"{name}|{addr}"
            if key in seen:
                continue
            seen.add(key)
            try:
                x, y = float(d['GIS_X_COOR']), float(d['GIS_Y_COOR'])
            except (KeyError, ValueError):
                continue
            if not (x > 0 and y > 0):
                continue
            lat, lng = katec_to_wgs84(x, y)
            items.append({
                'id': uid or key,
                'name': name,
                'brand': (d.get('POLL_DIV_NM') or '').strip() or '기타',
                'brandCode': (d.get('POLL_DIV_CD') or '').strip() or 'ETC',
                'city': CITY_LABEL.get(city, city.replace('시', '')),
                'district': _district(addr, city),
                'address': addr,
                'phone': _phone(d.get('PHN_NO')),
                'prices': {
                    'gasoline': _price(d.get('B027_P')),
                    'diesel': _price(d.get('D047_P')),
                    'premium': _price(d.get('B034_P')),
                    'kerosene': _price(d.get('C004_P')),
                },
                'priceUpdated': {
                    'gasoline': _dt(d.get('B027_DT')),
                    'diesel': _dt(d.get('D047_DT')),
                    'premium': _dt(d.get('B034_DT')),
                    'kerosene': _dt(d.get('C004_DT')),
                },
                'self': _yn(d.get('SELF_DIV_CD')),
                'carWash': _yn(d.get('CWSH_YN')),
                'open24': _yn(d.get('SEL24_YN')),
                'maintenance': _yn(d.get('MAINT_YN')),
                'convenience': _yn(d.get('CVS_YN')),
                'kpetro': _yn(d.get('KPETRO_YN')),
                'lat': round(lat, 6),
                'lng': round(lng, 6),
            })

    # 정렬: 지역(서북구→동남구→아산시) → 휘발유가 오름차순 → 이름
    order = {'서북구': 0, '동남구': 1, '아산시': 2}
    items.sort(key=lambda r: (
        order.get(r['district'], 9),
        r['prices']['gasoline'] if r['prices']['gasoline'] is not None else 10 ** 6,
        r['name'],
    ))

    def stats(vals):
        vals = [v for v in vals if v is not None]
        if not vals:
            return {'count': 0, 'min': None, 'avg': None, 'max': None}
        return {
            'count': len(vals),
            'min': min(vals),
            'avg': round(sum(vals) / len(vals), 1),
            'max': max(vals),
        }

    gas = [r['prices']['gasoline'] for r in items]
    diesel = [r['prices']['diesel'] for r in items]
    premium = [r['prices']['premium'] for r in items]
    kerosene = [r['prices']['kerosene'] for r in items]
    updated = [t for r in items for t in r['priceUpdated'].values() if t]
    latest = max(updated) if updated else collected_at

    districts = {}
    for dist in ('서북구', '동남구', '아산시'):
        sub = [r for r in items if r['district'] == dist]
        districts[dist] = {
            'count': len(sub),
            'gasoline': stats([r['prices']['gasoline'] for r in sub]),
            'diesel': stats([r['prices']['diesel'] for r in sub]),
            'self': sum(1 for r in sub if r['self']),
            'carWash': sum(1 for r in sub if r['carWash']),
            'open24': sum(1 for r in sub if r['open24']),
        }

    return {
        'version': '1',
        'meta': {
            'title': '천안·아산 주유소 가격 지도',
            'source': '한국석유공사 오피넷',
            'sourceName': '오피넷 싼 주유소 찾기 (지역별 조회)',
            'sourceUrl': SOURCE_URL,
            'collectedAt': collected_at,
            'priceLatest': latest,
            'counts': {
                'total': len(items),
                '서북구': districts['서북구']['count'],
                '동남구': districts['동남구']['count'],
                '아산시': districts['아산시']['count'],
                'gasoline': sum(1 for v in gas if v is not None),
                'diesel': sum(1 for v in diesel if v is not None),
                'premium': sum(1 for v in premium if v is not None),
                'kerosene': sum(1 for v in kerosene if v is not None),
                'self': sum(1 for r in items if r['self']),
                'carWash': sum(1 for r in items if r['carWash']),
                'open24': sum(1 for r in items if r['open24']),
            },
            'stats': {
                'gasoline': stats(gas),
                'diesel': stats(diesel),
                'premium': stats(premium),
                'kerosene': stats(kerosene),
            },
            'districts': districts,
            'notes': [
                '가격은 오피넷에 신고된 기준시각의 값이며 주유소마다 기준시각이 다를 수 있습니다.',
                '99999 등 미판매 값은 null로 두고 목록·최저가 계산에서 제외합니다.',
                '오피넷 좌표(KATEC/TM128, Bessel)를 WGS84로 변환해 수록했습니다.',
            ],
        },
        'items': items,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='오피넷 주유소 가격 수집 → data/fuel.json')
    ap.add_argument('--out', default=DEFAULT_OUT)
    ap.add_argument('--from-html', nargs='*', metavar='CITY=FILE',
                    help='(디버그) 저장해 둔 오피넷 결과 HTML로만 변환')
    args = ap.parse_args(argv)

    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat(timespec='seconds')
    if args.from_html:
        pages = {}
        for spec in args.from_html:
            city, path = spec.split('=', 1)
            pages[city] = open(path, encoding='utf-8', errors='replace').read()
    else:
        pages = fetch_pages(CITIES)
        if os.environ.get('OPINET_RAW_DIR'):
            os.makedirs(os.environ['OPINET_RAW_DIR'], exist_ok=True)
            for city, html in pages.items():
                with open(os.path.join(os.environ['OPINET_RAW_DIR'], f'{city}.html'), 'w', encoding='utf-8') as f:
                    f.write(html)

    data = build(pages, now)
    out_path = args.out if os.path.isabs(args.out) else os.path.join(os.getcwd(), args.out)
    os.makedirs(os.path.dirname(out_path) or '.', exist_ok=True)
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    c = data['meta']['counts']
    print(f"saved {out_path}: total {c['total']} (서북구 {c['서북구']} · 동남구 {c['동남구']} · 아산시 {c['아산시']})")
    print('gasoline', data['meta']['stats']['gasoline'])
    print('diesel  ', data['meta']['stats']['diesel'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
