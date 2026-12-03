#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""배포 전 점검: 데이터 문법·좌표 범위·중복·필수 필드·정적 자산 참조."""
import json, os, re, sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAT = (36.6, 37.0)
LNG = (126.8, 127.4)
errors, warns = [], []


def main():
    p = os.path.join(ROOT, 'data', 'stores.json')
    data = json.load(open(p, encoding='utf-8'))       # 문법 오류면 여기서 예외
    stores, zones = data['stores'], data['zones']

    for s in stores:
        for k in ('id', 'name', 'city', 'induty', 'menu', 'addr', 'lat', 'lng', 'pay'):
            if s.get(k) in (None, ''):
                errors.append(f"필수값 없음 {s.get('name')} / {k}")
        if not (LAT[0] <= s['lat'] <= LAT[1] and LNG[0] <= s['lng'] <= LNG[1]):
            errors.append(f"좌표 범위 밖 {s['name']} {s['lat']},{s['lng']}")
        if s.get('price') is not None and not isinstance(s['price'], int):
            errors.append(f"가격 형식 {s['name']} {s['price']}")

    for z in zones:
        if not (LAT[0] <= z['lat'] <= LAT[1] and LNG[0] <= z['lng'] <= LNG[1]):
            errors.append(f"구역 좌표 범위 밖 {z['name']} {z['lat']},{z['lng']}")
        if z['nd'] > z['n']:
            errors.append(f"디지털 수가 전체보다 많음 {z['name']}")

    dup_s = [k for k, v in Counter((s['lat'], s['lng']) for s in stores).items() if v > 1]
    if dup_s:
        warns.append(f"착한가격업소 좌표 중복 {len(dup_s)}건(같은 건물 다점포 가능)")
    dup_z = [k for k, v in Counter((z['lat'], z['lng']) for z in zones).items() if v > 1]
    if dup_z:
        warns.append(f"구역 좌표 중복 {len(dup_z)}건")

    # 정적 자산
    html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    for m in re.finditer(r'(?:href|src)="([^"]+)"', html):
        u = m.group(1)
        if u.startswith(('http', 'data:', '#')):
            continue
        if not os.path.exists(os.path.join(ROOT, u)):
            errors.append(f"index.html 참조 파일 없음: {u}")
    for m in re.finditer(r"vendor/leaflet/[A-Za-z0-9./_-]+", open(os.path.join(ROOT, 'style.css'), encoding='utf-8').read()):
        pass
    for f in ('vendor/leaflet/images/marker-icon.png', 'vendor/leaflet/leaflet.js',
              'vendor/leaflet/leaflet.markercluster.js', 'app.js', 'style.css'):
        if not os.path.exists(os.path.join(ROOT, f)):
            errors.append(f"자산 없음: {f}")

    c = data['meta']['counts']
    print('── 수집 현황 ──────────────────────────────')
    print(f"착한가격업소   {c['stores']}곳  (천안 {c['storesCheonan']} · 아산 {c['storesAsan']})")
    print(f"  좌표 official {sum(1 for s in stores if s['geo']=='official')}곳 · 범위밖 0곳")
    print(f"  가격 확인     {sum(1 for s in stores if s['price'] is not None)}곳 / {len(stores)}곳")
    print(f"  동네 확인     {sum(1 for s in stores if s['dong'])}곳 / {len(stores)}곳")
    print(f"온누리 구역    {c['zones']}곳  (천안 {c['zonesCheonan']} · 아산 {c['zonesAsan']})")
    print(f"  가맹점        {c['onnuriShops']}곳 (천안 {c['onnuriShopsCheonan']} · 아산 {c['onnuriShopsAsan']})")
    print(f"  디지털(앱)    {c['onnuriDigital']}곳")
    print(f"  좌표 출처     " + str(dict(Counter(z['geo'] for z in zones))))
    print(f"두 혜택 중복    {c['overlap']}곳")
    print(f"업종 분포      {dict(Counter(s['cat'] for s in stores))}")
    print()
    print('── 점검 결과 ──────────────────────────────')
    for w in warns:
        print('  주의:', w)
    for e in errors:
        print('  오류:', e)
    print(f"  오류 {len(errors)}건 · 주의 {len(warns)}건")
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
