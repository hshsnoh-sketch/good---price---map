#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
천안·아산 착한가격업소 + 온누리상품권 가맹점 데이터 빌드 스크립트.

입력(원본, 저장소에는 동봉하지 않음):
  - goodprice_map.json : https://goodprice.go.kr/bssh/selectMapData.json (POST,
        swLat=36.55&swLng=126.75&neLat=37.05&neLng=127.45&level=1) 원본 응답
  - onnuri.csv         : 공공데이터포털 3060079 소상공인시장진흥공단_전국 온누리상품권 가맹점 현황
  - markets.json       : 위 온누리 가맹점을 시장·상점가 단위로 묶은 구역 목록(주소·좌표 포함)
                         (python-choigosu.com/onnuri/{44130,44131,44133,44200} 표에서 추출)

출력: data/stores.json
"""
import csv, json, math, re, sys, os, html as htmllib
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, '..', 'data', 'stores.json'))
SRC = os.environ.get('GP_SRC', os.path.abspath(os.path.join(HERE, '..', '..', 'gp-work')))

CITY_PREFIX = ('충청남도 천안시', '충청남도 아산시')

# 업종 필터에 추가하는 키워드 분류 (원본에 업종 코드가 따로 없어 이름·품목으로만 판별)
KID_RE = re.compile(r'키즈|어린이|유아|아동')
FUEL_RE = re.compile(r'주유소|주유|충전소|LPG')

# 주소에 없는 구역 동 이름 보완(원본 지번주소 기준). '아산시장'은 아산시가 아니라
# 천안시 서북구 쌍용동 254에 있는 전통시장이라 이름만으로는 오해하기 쉽다.
ZONE_ENRICH = {
    '아산시장': {'dong': '쌍용동', 'gu': '서북구'},
}


def kid_match(text):
    if '유아산' in text or '포유' in text:   # 씨유아산점·올포유아산 같은 상호 오검출 방지
        return False
    return bool(KID_RE.search(text))


def tags_of(name, item=''):
    t = []
    if kid_match(f'{name} {item}'):
        t.append('키즈')
    if FUEL_RE.search(f'{name} {item}'):
        t.append('주유소')
    return t

# 업종 → 앱 필터 카테고리
CATEGORY = {
    '한식_일반': '한식', '한식_육류': '한식', '한식_면류': '한식', '한식_기타': '한식',
    '한식_찌개류': '한식', '한식_분식': '분식·카페',
    '중식': '중식·일식·양식', '일식': '중식·일식·양식', '양식': '중식·일식·양식',
    '기타요식업': '분식·카페', '베이커리': '분식·카페',
    '미용업': '미용·세탁·기타', '이용업': '미용·세탁·기타', '세탁업': '미용·세탁·기타',
    '숙박업': '미용·세탁·기타', '기타비요식업': '미용·세탁·기타',
}


def norm_name(s: str) -> str:
    s = re.sub(r'\([^)]*\)', '', s or '')
    s = re.sub(r'[\s\.\,\-\'"]', '', s)
    return s.lower()


def parse_dong_map(fn):
    """착한가격업소 표(동별 묶음)에서 이름→동 이름을 얻는다. 주소에 동이 없는 건의 보완용."""
    out = defaultdict(list)
    if not os.path.exists(fn):
        return out
    h = open(fn, encoding='utf-8').read()
    grp = ''
    for m in re.finditer(r'<tr role="row"([^>]*)>(.*?)</tr>', h, re.S):
        attrs, body = m.group(1), m.group(2)
        if 'class="grp"' in attrs:
            g = re.search(r'<th[^>]*>(.*?)</th>', body, re.S)
            if g:
                grp = re.sub(r'<[^>]+>', '', g.group(1)).strip()
                grp = re.sub(r'\s*\d+곳$', '', grp).strip()
            continue
        nm = re.search(r'class="nm" title="([^"]*)"', body)
        ad = re.search(r'data-label="주소" title="([^"]*)"', body)
        if nm and grp:
            out[htmllib.unescape(nm.group(1)).strip()].append(
                (htmllib.unescape(ad.group(1)).strip() if ad else '', grp))
    return out


def norm_addr(a):
    a = a.replace('충청남도 ', '').replace('천안시 ', '').replace('아산시 ', '')
    return re.sub(r'[\s,]', '', a)


def lookup_dong(dongmap, name, addr):
    cands = dongmap.get(name) or []
    if not cands:
        return ''
    na = norm_addr(addr)
    for a, d in cands:
        pa = norm_addr(a)
        if pa and (na.endswith(pa) or pa.endswith(na)):
            return d
    return cands[0][1] if len(cands) == 1 else ''


def haversine(a, b):
    lat1, lng1, lat2, lng2 = map(math.radians, [a[0], a[1], b[0], b[1]])
    dlat, dlng = lat2 - lat1, lng2 - lng1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2) ** 2
    return 6371000 * 2 * math.asin(math.sqrt(h))


def main():
    gp = json.load(open(os.path.join(SRC, 'map.json'), encoding='utf-8'))
    std_path = os.path.join(SRC, 'markets_std.csv')
    std = {}
    if os.path.exists(std_path):
        for r in csv.DictReader(open(std_path, encoding='utf-8-sig')):
            addr = r.get('소재지도로명주소') or r.get('소재지지번주소') or ''
            if '천안' not in addr and '아산' not in addr:
                continue
            try:
                lat, lng = float(r['위도']), float(r['경도'])
            except (TypeError, ValueError):
                continue
            key = re.sub(r'\(.*', '', r['시장명']).strip()
            std[key] = (lat, lng, addr)

    rows = list(csv.DictReader(open(os.path.join(SRC, 'onnuri_20260731.csv'), encoding='utf-8-sig')))
    markets = json.load(open(os.path.join(SRC, 'markets_site.json'), encoding='utf-8'))

    # ---------- 온누리 구역 ----------
    by_market = defaultdict(list)
    for r in rows:
        if r['소재지'].strip() == '충남':
            by_market[r['소속 시장명(또는 상점가)'].strip()].append(r)

    zones = []
    for m in markets:
        name = m['name']
        city = '아산시' if '아산' in m['addr'] else '천안시'
        items = by_market.get(name, [])
        shops = [{'n': x['가맹점명'].strip(),
                  'i': (x['취급품목'] or '').strip(),
                  'd': x['디지털형 가맹 여부'] == 'Y',
                  'y': x['가맹 등록년도']} for x in items]
        for sh in shops:
            tg = tags_of(sh['n'], sh['i'])
            if tg:
                sh['t'] = tg
        shops.sort(key=lambda x: x['n'])
        display_name = re.sub(r',\s*전통시장\s*\)', ')', name).replace('  ', ' ').strip()
        core = re.sub(r'\(.*', '', display_name).strip()
        lat, lng, geo, addr = m['lat'], m['lng'], 'kakao', m['addr']
        if core in std:
            lat, lng, saddr = std[core]
            geo = '표준데이터'
            if saddr:
                addr = saddr
        gm = re.search(r'(동남구|서북구)', addr)
        dm = re.search(r'\s([가-힣0-9]+(?:동|읍|면))\s', addr)
        en = ZONE_ENRICH.get(core, {})
        zones.append({
            'id': 'z' + m['id'],
            'name': display_name,
            'city': city,
            'gu': en.get('gu') or (gm.group(1) if gm else ''),
            'dong': en.get('dong') or (dm.group(1) if dm else ''),
            'cat': m['cat'],
            'addr': addr,
            'geo': geo,
            'lat': round(lat, 6),
            'lng': round(lng, 6),
            'n': len(shops),
            'nd': sum(1 for s in shops if s['d']),
            'nk': sum(1 for s in shops if '키즈' in (s.get('t') or [])),
            'nf': sum(1 for s in shops if '주유소' in (s.get('t') or [])),
            'items': m['items'],
            'shops': shops,
            'src': 'market',
        })

    # ---------- 착한가격업소 ----------
    dongmap = {}
    dongmap.update(parse_dong_map(os.path.join(SRC, 'cn.html')))
    dongmap.update(parse_dong_map(os.path.join(SRC, 'asan.html')))

    items = [i for i in gp['items'] if i['roadNmAddr'].startswith(CITY_PREFIX)]
    stores = []
    for i in items:
        addr = i['roadNmAddr']
        city = '천안시' if addr.startswith('충청남도 천안시') else '아산시'
        rest = addr[len('충청남도 '):]
        parts = rest.split()
        district = parts[1] if len(parts) > 2 and parts[1] in ('동남구', '서북구') else ''
        m = re.search(r'\(([^)]+동|[^)]+읍|[^)]+면)\)', i.get('roadNm') or '')
        dong = m.group(1) if m else lookup_dong(dongmap, htmllib.unescape(htmllib.unescape(i['bsshNm'].strip())), addr)
        if not dong and len(parts) > 2 and re.match(r'^.+[읍면동]$', parts[2]):
            dong = parts[2]
        price = None
        if i.get('menuPc'):
            digits = re.sub(r'[^0-9]', '', i['menuPc'])
            price = int(digits) if digits else None
        name = htmllib.unescape(htmllib.unescape(i['bsshNm'].strip()))
        menu = htmllib.unescape((i.get('menuNm') or '').strip())
        stores.append({
            'id': 's' + i['bsshSn'],
            'name': name,
            'city': city,
            'district': district,
            'region': ('천안 ' + district) if district else ('천안' if city == '천안시' else '아산'),
            'dong': dong,
            'hours': None,   # goodprice 원본 bsnHr 225곳 전부 빈 값(2026-12-03 확인) → 지어내지 않음
            'tags': tags_of(name, menu),
            'induty': i['indutyNm'],
            'cat': CATEGORY.get(i['indutyNm'], '미용·세탁·기타'),
            'menu': menu,
            'price': price,
            'tel': (i.get('bsshTelno') or '').strip(),
            'addr': addr,
            'lat': round(float(i['lat']), 6),
            'lng': round(float(i['lot']), 6),
            'geo': 'official',
            'pay': '천안사랑카드' if city == '천안시' else '아산페이',
            'onnuri': None,
        })

    # ---------- 착한가격업소 ↔ 온누리 가맹점 중복 ----------
    idx = defaultdict(list)
    for z in zones:
        for s in z['shops']:
            idx[norm_name(s['n'])].append((z, s))

    matched = 0
    for st in stores:
        cands = idx.get(norm_name(st['name']), [])
        best = None
        for z, s in cands:
            d = haversine((st['lat'], st['lng']), (z['lat'], z['lng']))
            if d <= 600 and (best is None or d < best[0]):
                best = (d, z, s)
        if best:
            st['onnuri'] = {'zone': best[1]['name'], 'zoneId': best[1]['id'],
                            'digital': best[2]['d'], 'dist': round(best[0])}
            matched += 1

    stores.sort(key=lambda s: (s['city'], s['name']))
    zones.sort(key=lambda z: (z['city'], -z['n']))

    data = {
        'meta': {
            'title': '2026년 12월 천안·아산 착한가격업소 · 온누리상품권 지도',
            'built': '2026-12-03',
            'sources': [
                {'name': '행정안전부 착한가격업소 누리집(좌표·대표메뉴·가격)',
                 'url': 'https://goodprice.go.kr/', 'asOf': '2026-11-30'},
                {'name': '소상공인시장진흥공단 「전국 온누리상품권 가맹점 현황」(공공데이터포털 3060079)',
                 'url': 'https://www.data.go.kr/data/3060079/fileData.do', 'asOf': '2026-07-31'},
                {'name': '온누리상품권 가맹 구역 주소·좌표(시장·상점가 단위 정리)',
                 'url': 'https://python-choigosu.com/onnuri/', 'asOf': '2026-07-31'},
            ],
            'counts': {
                'stores': len(stores),
                'storesCheonan': sum(1 for s in stores if s['city'] == '천안시'),
                'storesAsan': sum(1 for s in stores if s['city'] == '아산시'),
                'zones': len(zones),
                'zonesCheonan': sum(1 for z in zones if z['city'] == '천안시'),
                'zonesAsan': sum(1 for z in zones if z['city'] == '아산시'),
                'onnuriShops': sum(z['n'] for z in zones),
                'onnuriShopsCheonan': sum(z['n'] for z in zones if z['city'] == '천안시'),
                'onnuriShopsAsan': sum(z['n'] for z in zones if z['city'] == '아산시'),
                'onnuriDigital': sum(z['nd'] for z in zones),
                'onnuriKids': sum(z['nk'] for z in zones),
                'onnuriFuel': sum(z['nf'] for z in zones),
                'overlap': matched,
            },
            'notes': [
                '착한가격업소 15%: 천안은 천안사랑카드 기본 10% + 착한가격업소 5%(2026.12.31까지, 시 발표 기준 가맹 등록 업소 154곳 대상, 월 50만원 한도), 아산은 아산페이 기본 10% 선할인 + 착한가격업소 5%(2026.12.31까지, 예산 소진 시 조기 종료).',
                '온누리상품권: 원본 가맹점 자료에는 점포별 주소가 없어 시장·상점가 구역 단위로 지도에 표시했습니다. 구역 안의 모든 점포가 가맹점은 아닙니다.',
                '대표메뉴·가격은 지정 당시 값이며 영업 여부와 가격은 바뀔 수 있습니다.',
                '영업시간: 착한가격업소 원본(goodprice.go.kr)의 영업시간(bsnHr) 항목이 225곳 모두 비어 있어, 영업시간을 지어내지 않고 "미제공"으로 표시합니다.',
                '아산시장: 아산시가 아니라 천안시 서북구 쌍용동 254(서부대로 405)에 있는 전통시장입니다.',
            ],
        },
        'stores': stores,
        'zones': zones,
    }
    json.dump(data, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('stores', len(stores), 'zones', len(zones),
          'onnuri shops', data['meta']['counts']['onnuriShops'], 'overlap', matched)
    print('out', OUT, os.path.getsize(OUT) // 1024, 'KB')


if __name__ == '__main__':
    main()
