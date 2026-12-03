#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.1 확장 자료를 data/stores.json에 합칩니다.

  python3 tools/build_v21.py

v2 원본(stores.json)의 stores·zones 는 그대로 두고,
통신사 멤버십(telecom) · 다자녀·임산부(family) · 전통·백년가게(century) 를 더합니다.
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'data', 'v21_source.json')
DST = os.path.join(ROOT, 'data', 'stores.json')


def main():
    data = json.load(open(DST, encoding='utf-8'))
    extra = json.load(open(SRC, encoding='utf-8'))

    data['version'] = extra['version']
    data['telecom'] = extra['telecom']
    data['family'] = extra['family']
    data['familyInfo'] = extra['familyInfo']
    data['century'] = extra['century']
    data['markets'] = extra['markets']
    data['marketNotice'] = extra['marketNotice']

    # 백년가게에 온누리 가맹 여부(구역 명단에 같은 이름) 확인값을 붙입니다. 없으면 null.
    shops = {}
    for z in data['zones']:
        for sh in z['shops']:
            shops.setdefault(sh['n'], []).append(z['name'])
    for c in data['century']:
        hit = shops.get(c['name'])
        c['onnuri'] = {'zone': hit[0]} if hit else None

    tel = data['telecom']
    c = data['meta']['counts']
    c['telecomCarriers'] = len(tel['carriers'])
    c['telecomBrands'] = sum(len(x['brands']) for x in tel['carriers'])
    c['family'] = len(data['family'])
    c['familyPins'] = sum(1 for f in data['family'] if f.get('lat'))
    c['century'] = len(data['century'])
    c['markets'] = len(data['markets'])
    c['familyKids'] = sum(1 for f in data['family'] if '키즈' in (f.get('tags') or []))

    src = data['meta']['sources']
    def add(name, url, asof):
        if not any(s['name'] == name for s in src):
            src.append({'name': name, 'url': url, 'asOf': asof})

    add('SK텔레콤 T멤버십 혜택 브랜드', 'https://m.tworld.co.kr/membership/benefit/brand', tel['asOf'])
    add('KT 멤버십 제휴 브랜드', 'https://membership.kt.com/discount/partner/PartnerList.do', tel['asOf'])
    add('LG유플러스 전체 제휴사(기본 혜택)', 'https://www.lguplus.com/benefit-membership?urcMbspDivsCd=01&urcMbspBnftDivsCd=02', tel['asOf'])
    add('천안시 산림문화·휴양시설 조례·숲나들e(태학산자연휴양림 감면)',
        'https://www.foresttrip.go.kr/pot/rm/ug/selectFcltUseGdncView.do?hmpgId=ID02030040&menuId=004002001&ruleId=201', '2026-04-01')
    add('천안도시공사 국민여가캠핑장·종합체육시설 감면 안내', 'https://www.cauc.or.kr/', '2026-12-03')
    add('아산시청 두 자녀 이상 가정(다자녀 행복키움카드·시설 감면)', 'https://www.asan.go.kr/main/cms/?no=441', '2026-02-05')
    add('천안시청 임신부 우대 스토어·임산부 주차증 안내', 'https://www.cheonan.go.kr/kor/sub06_05_11_01.do', '2026-03-26')
    add('소상공인시장진흥공단 「전국 백년가게 지정리스트 현황」(공공데이터포털 15132695)',
        'https://www.data.go.kr/data/15132695/fileData.do', '2026-08-20')
    add('농림축산식품부·해양수산부 2026 김장재료 수급안정대책 / 중소벤처기업부 온누리상품권',
        'https://www.mafra.go.kr/home/5286/subview.do', '2026-12-03')

    json.dump(data, open(DST, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('wrote', DST, os.path.getsize(DST), 'bytes')
    print('telecom', c['telecomCarriers'], 'carriers /', c['telecomBrands'], 'brands')
    print('family', c['family'], '(pins', c['familyPins'], ') century', c['century'], 'markets', c['markets'])


if __name__ == '__main__':
    sys.exit(main())
