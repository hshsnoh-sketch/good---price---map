#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""배포 전 점검: 데이터 문법·좌표 범위·중복·필수 필드·정적 자산 참조. (v2.1)"""
import json, os, re, sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAT = (36.6, 37.0)
LNG = (126.8, 127.4)
errors, warns = [], []


def coord_ok(o):
    return LAT[0] <= o['lat'] <= LAT[1] and LNG[0] <= o['lng'] <= LNG[1]


def main():
    p = os.path.join(ROOT, 'data', 'stores.json')
    data = json.load(open(p, encoding='utf-8'))       # 문법 오류면 여기서 예외
    stores, zones = data['stores'], data['zones']
    family = data.get('family') or []
    century = data.get('century') or []
    markets = data.get('markets') or []
    tel = data.get('telecom') or {}

    for s in stores:
        for k in ('id', 'name', 'city', 'induty', 'menu', 'addr', 'lat', 'lng', 'pay'):
            if s.get(k) in (None, ''):
                errors.append(f"필수값 없음 {s.get('name')} / {k}")
        if not coord_ok(s):
            errors.append(f"좌표 범위 밖 {s['name']} {s['lat']},{s['lng']}")
        if s.get('price') is not None and not isinstance(s['price'], int):
            errors.append(f"가격 형식 {s['name']} {s['price']}")
        if not s.get('region'):
            errors.append(f"지역(region) 없음 {s['name']}")
        for t in s.get('tags') or []:
            if t not in ('키즈', '주유소'):
                errors.append(f"알 수 없는 태그 {s['name']} {t}")
        if 'hours' not in s:
            errors.append(f"영업시간 필드 없음 {s['name']}")

    for z in zones:
        if not coord_ok(z):
            errors.append(f"구역 좌표 범위 밖 {z['name']} {z['lat']},{z['lng']}")
        if z['nd'] > z['n']:
            errors.append(f"디지털 수가 전체보다 많음 {z['name']}")
        if z['nk'] != sum(1 for x in z['shops'] if '키즈' in (x.get('t') or [])):
            errors.append(f"키즈 수 불일치 {z['name']}")
        if z['nf'] != sum(1 for x in z['shops'] if '주유소' in (x.get('t') or [])):
            errors.append(f"주유소 수 불일치 {z['name']}")
        if z['city'] == '천안시' and not z['gu']:
            warns.append(f"천안 구역인데 구 이름 없음 {z['name']}")

    # ── v2.1: 다자녀·임산부 ──
    for f in family:
        for k in ('id', 'name', 'city', 'cat', 'for', 'benefit', 'detail', 'cond', 'addr', 'lat', 'lng', 'src', 'asOf'):
            if f.get(k) in (None, ''):
                errors.append(f"다자녀 필수값 없음 {f.get('name')} / {k}")
        if not coord_ok(f):
            errors.append(f"다자녀 좌표 범위 밖 {f['name']} {f['lat']},{f['lng']}")
        if f.get('city') not in ('천안시', '아산시'):
            errors.append(f"다자녀 지역 값 오류 {f['name']} {f.get('city')}")
        if f.get('for') not in ('다자녀', '임산부', '다자녀·임산부'):
            errors.append(f"다자녀 대상 구분 오류 {f['name']} {f.get('for')}")
        for t in f.get('tags') or []:
            if t not in ('키즈',):
                errors.append(f"다자녀 알 수 없는 태그 {f['name']} {t}")
        # 혜택 문구에 숫자나 '무료'가 있어야 실제 혜택으로 볼 수 있음
        if not re.search(r'\d|무료|면제', f.get('benefit', '')):
            errors.append(f"다자녀 혜택에 할인율·무료 표기 없음 {f['name']}")
    if not family:
        errors.append('다자녀·임산부 데이터 없음')

    # ── v2.1: 백년가게 ──
    for c in century:
        for k in ('id', 'name', 'city', 'cat', 'menu', 'addr', 'lat', 'lng'):
            if c.get(k) in (None, ''):
                errors.append(f"백년가게 필수값 없음 {c.get('name')} / {k}")
        if not coord_ok(c):
            errors.append(f"백년가게 좌표 범위 밖 {c['name']} {c['lat']},{c['lng']}")
        if 'onnuri' not in c:
            errors.append(f"백년가게 온누리 필드 없음 {c['name']}")
    if len(century) < 5:
        errors.append(f'백년가게 데이터 부족({len(century)}곳)')

    ids = [x['id'] for x in family] + [x['id'] for x in century]
    if len(ids) != len(set(ids)):
        errors.append('신규 데이터 id 중복')

    # ── v2.1: 통신사 ──
    carriers = tel.get('carriers') or []
    if len(carriers) != 3:
        errors.append(f"통신사 3사가 아님({len(carriers)})")
    for car in carriers:
        if car.get('id') not in ('skt', 'kt', 'lgu'):
            errors.append(f"통신사 id 오류 {car.get('id')}")
        if not car.get('url', '').startswith('https://'):
            errors.append(f"통신사 출처 URL 오류 {car.get('name')}")
        if len(car.get('brands') or []) < 10:
            warns.append(f"{car.get('name')} 브랜드 {len(car.get('brands') or [])}개(10개 미만)")
        for b in car.get('brands') or []:
            if not b.get('n') or not b.get('b'):
                errors.append(f"통신사 브랜드 필수값 없음 {car.get('name')} {b}")
            if not b.get('t') or not all(len(x) == 2 for x in b['t']):
                errors.append(f"통신사 등급 조건 형식 오류 {car.get('name')} {b.get('n')}")
            if len(b.get('t', [])) > 4:
                warns.append(f"통신사 등급 조건이 많음 {b.get('n')}")
    total_brands = sum(len(c.get('brands') or []) for c in carriers)
    if total_brands < 30:
        errors.append(f'통신사 브랜드 합계 부족({total_brands})')

    # ── v2.1: 시장 연결 ──
    zids = {z['id'] for z in zones}
    for m in markets:
        if m.get('zoneId') not in zids:
            errors.append(f"시장 구역 id 없음 {m.get('name')} {m.get('zoneId')}")
    if not (data.get('marketNotice') or {}).get('text'):
        errors.append('시장 행사 안내 문구 없음')

    # ── meta counts ──
    c = data['meta']['counts']
    checks = [
        ('onnuriKids', sum(z['nk'] for z in zones)),
        ('onnuriFuel', sum(z['nf'] for z in zones)),
        ('family', len(family)),
        ('century', len(century)),
        ('markets', len(markets)),
        ('telecomBrands', total_brands),
        ('telecomCarriers', len(carriers)),
        ('familyKids', sum(1 for f in family if '키즈' in (f.get('tags') or []))),
    ]
    for k, v in checks:
        if c.get(k) != v:
            errors.append(f"meta.{k} 불일치 {c.get(k)} != {v}")

    asan = [z for z in zones if z['name'] == '아산시장']
    if asan and (asan[0]['city'] != '천안시' or asan[0]['dong'] != '쌍용동'):
        errors.append("'아산시장' 위치 표기 오류(천안시 쌍용동이어야 함)")

    dup_s = [k for k, v in Counter((s['lat'], s['lng']) for s in stores).items() if v > 1]
    if dup_s:
        warns.append(f"착한가격업소 좌표 중복 {len(dup_s)}건(같은 건물 다점포 가능)")

    # 정적 자산
    html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    for m in re.finditer(r'(?:href|src)="([^"]+)"', html):
        u = m.group(1)
        if u.startswith(('http', 'data:', '#')):
            continue
        if not os.path.exists(os.path.join(ROOT, u)):
            errors.append(f"index.html 참조 파일 없음: {u}")
    for f in ('vendor/leaflet/images/marker-icon.png', 'vendor/leaflet/leaflet.js',
              'vendor/leaflet/leaflet.markercluster.js', 'app.js', 'style.css'):
        if not os.path.exists(os.path.join(ROOT, f)):
            errors.append(f"자산 없음: {f}")

    # 탭 라벨이 index.html에 모두 있는지(요약본이 빠지지 않게)
    for label in ('착한가격 (최대 15%)', '온누리 앱 (7%)', '통신사 할인',
                  '다자녀·임산부 (5~50%·무료)', '전통·백년가게 (7~30%)'):
        if label not in html:
            errors.append(f"index.html 탭 라벨 없음: {label}")

    print('── 수집 현황 ──────────────────────────────')
    print(f"착한가격업소   {c['stores']}곳  (천안 {c['storesCheonan']} · 아산 {c['storesAsan']})")
    print(f"  가격 확인     {sum(1 for s in stores if s['price'] is not None)}곳 / {len(stores)}곳")
    print(f"  영업시간 보유  {sum(1 for s in stores if s['hours'])}곳 (원본에 값 없으면 미제공 표기)")
    print(f"온누리 구역    {c['zones']}곳  (천안 {c['zonesCheonan']} · 아산 {c['zonesAsan']}) · 가맹점 {c['onnuriShops']}곳")
    print(f"  키즈/주유소    {c.get('onnuriKids', 0)}곳 / {c.get('onnuriFuel', 0)}곳 (온누리 명단 키워드)")
    print(f"통신사 제휴    {len(carriers)}사 {total_brands}개 브랜드  " +
          ' · '.join(f"{x['name']} {len(x['brands'])}" for x in carriers))
    print(f"다자녀·임산부  {len(family)}곳 (키즈 {c.get('familyKids', 0)})  " +
          str(dict(Counter(f['city'] for f in family))))
    print(f"백년가게      {len(century)}곳  " + str(dict(Counter(x['city'] for x in century))))
    print(f"온누리 시장    {len(markets)}곳 연결")
    print(f"두 혜택 중복    {c['overlap']}곳")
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
