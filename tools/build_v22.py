#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.2: 온누리 가맹점 3,125곳의 개별 좌표(2,068곳)를 data/stores.json에 넣습니다.

  python3 tools/build_v22.py

입력:
  data/stores.json                       v2.1 결과(구역 44 · 점포 3,125)
  GP_WORK/onnuri_matched_shops.json      점포명·도로명주소 매칭 결과
                                         (status: matched 2,068 / unmatched·ambiguous 1,057)

출력:
  data/stores.json
    · zones[].shops[]  각 점포에 m=1(개별 좌표 확인) 표시, pid(핀 id) 부여
    · onnuriPins[]     개별 좌표 점포 2,068곳 (좌표·도로명주소·출처)
    · zones[].pm/pu    구역별 좌표 확인/미확인 점포 수
    · meta.counts      onnuriMatched / onnuriUnmatched 등
"""
import json, os, sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DST = os.path.join(ROOT, 'data', 'stores.json')
SRC = os.environ.get('GP_WORK', os.path.abspath(os.path.join(ROOT, '..', 'gp-work')))
MATCH = os.path.join(SRC, 'onnuri_matched_shops.json')

SRC_CODE = {
    'store-ledger': 'ledger',
    'map-poi': 'poi',
    'ecoupon': 'coupon',
}


def key(name, item):
    return (str(name or '').strip(), str(item or '').strip())


def main():
    data = json.load(open(DST, encoding='utf-8'))
    rows = json.load(open(MATCH, encoding='utf-8'))

    zones = {z['id']: z for z in data['zones']}
    matched = [r for r in rows if r.get('status') == 'matched']
    rest = [r for r in rows if r.get('status') != 'matched']

    # 같은 이름·품목이 한 구역에 여러 번 나오므로 큐로 하나씩 소진합니다.
    queue = defaultdict(list)
    for r in matched:
        queue[(r['zoneId'], key(r['name'], r.get('item')))].append(r)

    pins = []
    pid = 0
    for z in data['zones']:
        z['pm'] = 0
        z['pu'] = 0
        for sh in z['shops']:
            sh.pop('m', None)
            sh.pop('pid', None)
            bucket = queue.get((z['id'], key(sh['n'], sh.get('i'))))
            if bucket:
                r = bucket.pop(0)
                pid += 1
                sh['m'] = 1
                sh['pid'] = 'p%d' % pid
                z['pm'] += 1
                addr = (r.get('roadAddr') or '').strip()
                kind = 'road'
                if not addr:
                    addr = (r.get('jibunAddr') or '').strip()
                    kind = 'jibun'
                pins.append({
                    'id': 'p%d' % pid,
                    'z': z['id'],
                    'n': sh['n'],
                    'i': sh.get('i') or '',
                    'd': bool(sh.get('d')),
                    'la': round(float(r['lat']), 6),
                    'ln': round(float(r['lng']), 6),
                    'a': addr,
                    'k': kind,
                    's': SRC_CODE.get(r.get('src'), ''),
                })
            else:
                z['pu'] += 1

    left = sum(len(b) for b in queue.values())
    if left:
        print('주의: 구역 명단과 짝이 맞지 않은 매칭 점포', left, '곳이 있습니다.')
        return 1

    data['onnuriPins'] = pins
    data['version'] = '2.2'
    data['meta']['title'] = '천안·아산 돈아끼는 지도'
    data['meta']['built'] = '2026-12-03'
    data['meta']['subtitle'] = '천안사랑카드 · 아산페이(최대 15%) · 온누리(7%) · 통신사(SKT·KT·LG) · 다자녀·백년가게 한눈에'

    c = data['meta']['counts']
    c['onnuriMatched'] = len(pins)
    c['onnuriUnmatched'] = sum(z['pu'] for z in data['zones'])
    c['onnuriMatchedCheonan'] = sum(1 for p in pins if zones[p['z']]['city'] == '천안시')
    c['onnuriMatchedAsan'] = sum(1 for p in pins if zones[p['z']]['city'] == '아산시')
    c['onnuriUnmatchedCheonan'] = sum(z['pu'] for z in data['zones'] if z['city'] == '천안시')
    c['onnuriUnmatchedAsan'] = sum(z['pu'] for z in data['zones'] if z['city'] == '아산시')
    c['onnuriPins'] = len(pins)
    c['onnuriShops'] = sum(z['n'] for z in data['zones'])
    c['onnuriAmbiguous'] = sum(1 for r in rest if r.get('status') == 'ambiguous')

    assert c['onnuriMatched'] + c['onnuriUnmatched'] == c['onnuriShops'], (
        c['onnuriMatched'], c['onnuriUnmatched'], c['onnuriShops'])

    # 출처에 상가정보·지도 POI·전자상품권 매칭 자료를 더합니다.
    src = data['meta']['sources']
    def add(name, url, asof):
        if not any(s['name'] == name for s in src):
            src.append({'name': name, 'url': url, 'asOf': asof})
    add('소상공인시장진흥공단 「소상공인 상가(상권)정보」 상가업소 (점포 도로명주소·건물 좌표)',
        'https://www.data.go.kr/data/15012005/fileData.do', '2026-09')
    add('온누리상품권 점포명·주소 대조(점포명 정확일치 우선, 지도 POI·전자상품권 가맹점 보조 확인)',
        'https://www.data.go.kr/data/3060079/fileData.do', '2026-07-31')

    json.dump(data, open(DST, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('pins', len(pins), '/ shops', c['onnuriShops'],
          '(미확인', c['onnuriUnmatched'], ') ·', os.path.getsize(DST) // 1024, 'KB')
    print('  천안', c['onnuriMatchedCheonan'], '· 아산', c['onnuriMatchedAsan'])
    print('  구역별 pm+pu==n:', all(z['pm'] + z['pu'] == z['n'] for z in data['zones']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
