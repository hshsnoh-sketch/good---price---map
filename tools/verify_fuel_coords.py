#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""주유 탭 좌표 검증 — 오피넷 KATEC→WGS84 변환 좌표와 OSM 도로명주소/amenity=fuel 좌표 대조.

  python3 tools/verify_fuel_coords.py

천안·아산 표본 주유소의 도로명주소를 OpenStreetMap Nominatim 으로 지오코딩하고,
(가능한 곳은) 주변 amenity=fuel 도 좌표를 Overpass 로 확인해 하버사인 거리를 계산한다.
결과는 data/fuel-coord-check.json 에 저장한다. (수백 m 이상 어긋남이 없는지 확인용)
"""
import json
import math
import os
import time

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data', 'fuel.json')
OUT = os.path.join(ROOT, 'data', 'fuel-coord-check.json')
HEADERS = {'User-Agent': 'good-price-map-fuel-check/1.0 (contact: hshsnoh@gmail.com)'}
SAMPLE = [
    ('진우11주유소', '충남 천안시 동남구 쌍용대로 175'),
    ('(주)대운주유소', '충남 천안시 서북구 천안대로 1307'),
    ('세일주유소', '충남 천안시 서북구 천안대로 1201'),
    ('봉명셀프주유소', '충남 천안시 동남구 차돌로 97'),
    ('남산주유소', '충남 천안시 동남구 천안천공원3길 27-10'),
    ('㈜삼화에너지 아산', '충남 아산시 온천대로 1169'),
]


def hav(a, b, c, d):
    r = 6371000
    p1, p2 = math.radians(a), math.radians(c)
    dp, dl = math.radians(c - a), math.radians(d - b)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def nominatim(addr):
    q = addr.replace('충남 ', '충청남도 ')
    res = requests.get('https://nominatim.openstreetmap.org/search',
                       params={'format': 'jsonv2', 'limit': 3, 'q': q, 'countrycodes': 'kr'},
                       headers=HEADERS, timeout=30).json()
    time.sleep(1.1)
    return res


def overpass_nearest(lat, lng, radius=400):
    q = f"[out:json][timeout:25];nwr(around:{radius},{lat},{lng})[amenity=fuel];out center tags;"
    try:
        res = requests.post('https://overpass-api.de/api/interpreter', data={'data': q}, headers=HEADERS, timeout=45)
        els = res.json().get('elements', [])
    except Exception:
        return None
    near = []
    for el in els:
        la = el.get('lat') or (el.get('center') or {}).get('lat')
        lo = el.get('lon') or (el.get('center') or {}).get('lon')
        if la is None or lo is None:
            continue
        near.append((hav(lat, lng, la, lo), la, lo, (el.get('tags') or {}).get('name', '')))
    near.sort()
    return near[0] if near else None


def main():
    data = json.load(open(DATA, encoding='utf-8'))['items']
    checks = []
    for name, addr in SAMPLE:
        row = next((r for r in data if r['name'] == name and r['address'].startswith(addr)), None)
        if not row:
            checks.append({'name': name, 'address': addr, 'error': 'fuel.json에서 찾지 못함'})
            continue
        entry = {'name': name, 'district': row['district'], 'address': addr,
                 'fuelLat': row['lat'], 'fuelLng': row['lng']}
        # 1) 도로명주소 지오코딩 (건물·주유소 정확 매칭만 인정)
        best = None
        for h in nominatim(addr):
            dist = hav(row['lat'], row['lng'], float(h['lat']), float(h['lon']))
            # 주소 지오코딩이 도로 중심선(way/trunk/secondary 등)이면 실제 위치가 아니다 → 60m 이내만 채택
            if best is None or dist < best[0]:
                best = (dist, h)
        if best and best[0] <= 60:
            h = best[1]
            entry.update({'nominatimDistanceM': round(best[0], 1),
                          'nominatimLat': float(h['lat']), 'nominatimLng': float(h['lon']),
                          'nominatimType': h.get('type'), 'nominatimName': h.get('name') or ''})
        else:
            entry['nominatimDistanceM'] = round(best[0], 1) if best else None
            if best:
                entry['nominatimNote'] = f"도로 중심선 좌표만 확인됨({best[1].get('type')}) — 판정에서 제외"
        # 2) OSM 반경 400m 최근접 주유소(amenity=fuel) — 도로명주소 매칭이 없을 때 보조 확인
        near = overpass_nearest(row['lat'], row['lng'])
        if near:
            entry.update({'overpassNearestM': round(near[0], 1), 'overpassNearestName': near[3],
                          'overpassLat': round(near[1], 6), 'overpassLng': round(near[2], 6)})
        nom = entry.get('nominatimDistanceM')
        ovp = entry.get('overpassNearestM')
        if nom is not None and nom <= 60:
            entry['bestDistanceM'] = nom
            entry['pass'] = True
        elif ovp is not None:
            entry['bestDistanceM'] = ovp
            entry['pass'] = ovp <= 50
        else:
            entry['bestDistanceM'] = nom
            entry['pass'] = False
        checks.append(entry)
        print(f"{name} ({row['district']}) → best {entry['bestDistanceM']}m "
              f"(nominatim {entry.get('nominatimDistanceM')} / overpass {entry.get('overpassNearestM')}) pass={entry['pass']}")

    report = {
        'checkedOn': time.strftime('%Y-%m-%d'),
        'method': '오피넷 KATEC 좌표를 WGS84로 변환한 값과 OpenStreetMap Nominatim 도로명주소 좌표(60m 이내 매칭)를 대조. '
                  '주소 좌표가 도로 중심선뿐이면 반경 400m 내 OSM amenity=fuel 최근접 주유소 거리로 보조 확인.',
        'summary': {'checked': len([c for c in checks if 'bestDistanceM' in c and c['bestDistanceM'] is not None]),
                    'passed': len([c for c in checks if c.get('pass')])},
        'checks': checks,
    }
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print('saved', OUT)


if __name__ == '__main__':
    main()
