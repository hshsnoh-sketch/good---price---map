#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""배포 전 점검: 데이터 문법·좌표 범위·중복·필수 필드·정적 자산 참조. (v2.1 · 주차요금 v3.10)"""
import json, os, re, sys
from datetime import datetime, timedelta, timezone
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAT = (36.6, 37.0)
LNG = (126.8, 127.45)   # 천안 동면 화덕리(127.4146)·아산 서쪽 끝(126.88)까지 포함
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

    # ── v2.2: 온누리 개별 좌표 ──
    if data.get('version') not in ('2.2', '3'):
        errors.append(f"버전이 2.2/3이 아님({data.get('version')})")
    if (data.get('meta') or {}).get('title') != '천안·아산 우리동네 할인 지도':
        errors.append(f"meta.title 오류({(data.get('meta') or {}).get('title')})")
    pins = data.get('onnuriPins') or []
    if len(pins) != c.get('onnuriMatched'):
        errors.append(f"onnuriPins 수 불일치 {len(pins)} != {c.get('onnuriMatched')}")
    if c.get('onnuriMatched', 0) + c.get('onnuriUnmatched', 0) != c.get('onnuriShops'):
        errors.append("온누리 좌표 확인+미확인 합이 전체 점포 수와 다름")
    zids = {z['id'] for z in zones}
    pin_ids = set()
    for p in pins:
        for k in ('id', 'z', 'n', 'la', 'ln', 'a'):
            if p.get(k) in (None, ''):
                errors.append(f"온누리 핀 필수값 없음 {p.get('n')} / {k}")
        if p.get('z') not in zids:
            errors.append(f"온누리 핀 구역 id 없음 {p.get('n')} {p.get('z')}")
        if not coord_ok({'lat': p['la'], 'lng': p['ln']}):
            errors.append(f"온누리 핀 좌표 범위 밖 {p['n']} {p['la']},{p['ln']}")
        if p.get('k') not in ('road', 'jibun'):
            errors.append(f"온누리 핀 주소 종류 오류 {p.get('n')} {p.get('k')}")
        if p.get('id') in pin_ids:
            errors.append(f"온누리 핀 id 중복 {p.get('id')}")
        pin_ids.add(p.get('id'))
    shop_pids = set()
    for z in zones:
        pm = sum(1 for s in z['shops'] if s.get('m'))
        if z.get('pm') != pm:
            errors.append(f"구역 개별 위치 수 불일치 {z['name']} {z.get('pm')} != {pm}")
        if z.get('pu') != z['n'] - pm or (z.get('pm', 0) + z.get('pu', 0)) != z['n']:
            errors.append(f"구역 미확인 수 불일치 {z['name']} pm={z.get('pm')} pu={z.get('pu')} n={z['n']}")
        for s in z['shops']:
            if s.get('m') and not s.get('pid'):
                errors.append(f"좌표 점포에 pid 없음 {z['name']} {s['n']}")
            if s.get('pid'):
                if s['pid'] not in pin_ids:
                    errors.append(f"pid에 해당하는 핀 없음 {s['pid']} {s['n']}")
                if s['pid'] in shop_pids:
                    errors.append(f"pid 중복 {s['pid']}")
                shop_pids.add(s['pid'])
    if len(shop_pids) != len(pins):
        errors.append(f"점포 pid와 핀 수 불일치 {len(shop_pids)} != {len(pins)}")
    for k in ('onnuriMatchedCheonan', 'onnuriMatchedAsan'):
        if not isinstance(c.get(k), int):
            errors.append(f"meta.{k} 없음")
    if c.get('onnuriMatchedCheonan', 0) + c.get('onnuriMatchedAsan', 0) != len(pins):
        errors.append("meta 천안·아산 개별 위치 합이 전체와 다름")


    # ── v3.0: 🍽️ 맛있는 지도 ──
    tp = os.path.join(ROOT, 'data', 'tasty.json')
    if not os.path.exists(tp):
        errors.append('data/tasty.json 없음')
        tasty = None
    else:
        tasty = json.load(open(tp, encoding='utf-8'))
    if tasty:
        rs = tasty.get('restaurants') or []
        tm = tasty.get('meta') or {}
        tc = tm.get('counts') or {}
        if tasty.get('version') != '3.1':
            errors.append(f"맛있는 지도 버전이 3.1이 아님({tasty.get('version')})")
        if tm.get('title') != '천안·아산 맛있는 지도':
            errors.append(f"맛있는 지도 제목 오류({tm.get('title')})")
        if len(rs) < 300:
            errors.append(f"맛있는 지도 수록이 너무 적음({len(rs)})")
        CERT_OK = {'tv', 'cheonan_matjip', 'cheonan_bbangso', 'asan_best', 'mfds_grade',
                   'mfds_ansim', 'blue_ribbon', 'century', 'chakhan', 'waiting'}
        DISC_OK = {'chakhan', 'onnuri', 'century'}
        seen = set()
        coord_n = menu_n = tel_n = star_n = kakao_n = 0
        for r in rs:
            nm = r.get('name')
            for k in ('id', 'name', 'city', 'cat', 'addr'):
                if r.get(k) in (None, ''):
                    errors.append(f"맛집 필수값 없음 {nm} / {k}")
            if r.get('id') in seen:
                errors.append(f"맛집 id 중복 {r.get('id')}")
            seen.add(r.get('id'))
            if r.get('city') not in ('천안시', '아산시'):
                errors.append(f"맛집 지역 값 오류 {nm} {r.get('city')}")
            if r.get('cat') not in ('한식', '중식·일식', '양식·분식', '카페·베이커리', '주점·기타'):
                errors.append(f"맛집 업종 값 오류 {nm} {r.get('cat')}")
            if not (r.get('certs') or []):
                errors.append(f"맛집 인증 없음 {nm}")
            for _c in r.get('certs') or []:
                if _c not in CERT_OK:
                    errors.append(f"알 수 없는 인증 {nm} {_c}")
            for _d in r.get('discount') or []:
                if _d not in DISC_OK:
                    errors.append(f"알 수 없는 할인 연동 {nm} {_d}")
            if not (r.get('reason') or []):
                errors.append(f"선정 배경 없음 {nm}")
            if r.get('lat') is not None:
                coord_n += 1
                if not coord_ok(r):
                    errors.append(f"맛집 좌표 범위 밖 {nm} {r.get('lat')},{r.get('lng')}")
            if r.get('menu'):
                menu_n += 1
            if r.get('tel'):
                tel_n += 1
            if r.get('stars') is not None:
                star_n += 1
                if not (0 <= float(r['stars']) <= 5):
                    errors.append(f"별점 범위 오류 {nm} {r.get('stars')}")
            if r.get('kakaoReviews') is not None:
                kakao_n += 1
                if int(r['kakaoReviews']) < 0:
                    errors.append(f"카카오 리뷰수 오류 {nm}")
        checks_t = [
            ('total', len(rs)),
            ('cheonan', sum(1 for r in rs if r['city'] == '천안시')),
            ('asan', sum(1 for r in rs if r['city'] == '아산시')),
            ('cheonanMatjip', sum(1 for r in rs if 'cheonan_matjip' in r['certs'])),
            ('cheonanBbangso', sum(1 for r in rs if 'cheonan_bbangso' in r['certs'])),
            ('asanBest', sum(1 for r in rs if 'asan_best' in r['certs'])),
            ('blueRibbon', sum(1 for r in rs if 'blue_ribbon' in r['certs'])),
            ('century', sum(1 for r in rs if 'century' in r['certs'])),
            ('chakhan', sum(1 for r in rs if 'chakhan' in r['certs'])),
            ('tv', sum(1 for r in rs if 'tv' in r['certs'])),
            ('onnuri', sum(1 for r in rs if 'onnuri' in (r.get('discount') or []))),
            ('discount', sum(1 for r in rs if (r.get('discount') or []))),
            ('coord', coord_n), ('menu', menu_n), ('tel', tel_n),
            ('stars', star_n), ('kakao', kakao_n),
        ]
        for k, v in checks_t:
            if tc.get(k) != v:
                errors.append(f"맛집 meta.{k} 불일치 {tc.get(k)} != {v}")
        if tc.get('cheonan', 0) + tc.get('asan', 0) != tc.get('total'):
            errors.append('맛집 천안·아산 합이 전체와 다름')
        if tc.get('coord', 0) / max(1, tc.get('total', 1)) < 0.9:
            errors.append(f"맛집 좌표 확인률 낮음({tc.get('coord')}/{tc.get('total')})")
        for s in tm.get('sources') or []:
            if not str(s.get('url', '')).startswith('https://'):
                errors.append(f"맛집 출처 URL 오류 {s.get('name')}")
        if len(tm.get('sources') or []) < 6:
            errors.append('맛집 출처가 6개 미만')
        # v3.1: 📺 TV·유튜브 — 방송 확인 업소는 선정 배경이 📺로 시작하고 좌표가 있어야 함
        tvrs = [r for r in rs if 'tv' in (r.get('certs') or [])]
        if len(tvrs) < 10:
            errors.append(f"TV·유튜브 맛집이 너무 적음({len(tvrs)})")
        progs = ('생활의 달인', '백반기행', '또간집', '먹을텐데', '전현무계획', '3대천왕', '님아 그 시장을 가오',
                 '생생정보', '생방송 투데이', '모닝와이드', '동네 한 바퀴', '6시 내고향', '최자로드', '줄서는식당',
                 '수미산장', '맛있는 녀석들')
        for r in tvrs:
            rr = r.get('reason') or []
            if not rr or not rr[0].startswith('📺 '):
                errors.append(f"TV·유튜브 선정 배경이 📺로 시작하지 않음 {r['name']}")
                continue
            if not any(p in rr[0] for p in progs):
                errors.append(f"TV·유튜브 프로그램명 없음 {r['name']}")
            if r.get('lat') is None:
                errors.append(f"TV·유튜브 좌표 없음 {r['name']}")
        if len({r['city'] for r in tvrs}) < 2:
            errors.append('TV·유튜브가 천안·아산 두 지역에 모두 없음')

    # 정적 자산
    html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    for m in re.finditer(r'(?:href|src)="([^"]+)"', html):
        u = m.group(1)
        if u.startswith(('http', 'data:', '#')):
            continue
        path = u.split('?')[0].split('#')[0]      # 캐시 무력화용 ?v= 쿼리는 파일 경로에서 뺀다
        if not os.path.exists(os.path.join(ROOT, path)):
            errors.append(f"index.html 참조 파일 없음: {u}")
    for f in ('vendor/leaflet/images/marker-icon.png', 'vendor/leaflet/leaflet.js',
              'vendor/leaflet/leaflet.markercluster.js', 'vendor/maplibre/maplibre-gl.css',
              'vendor/maplibre/maplibre-leaflet.js', 'map-style-warm-sage.json', 'app.js', 'style.css'):
        if not os.path.exists(os.path.join(ROOT, f)):
            errors.append(f"자산 없음: {f}")
    worker_dir = os.path.join(ROOT, 'vendor', 'maplibre', 'assets')
    if not os.path.isdir(worker_dir) or not any(x.startswith('maplibre-gl-worker-') and x.endswith('.js')
                                                for x in os.listdir(worker_dir)):
        errors.append('MapLibre 벡터 지도 worker 자산 없음')

    # v3.0: 2대 모드 탭·맛있는 지도 컨트롤
    for need in ('data-mode="money"', 'data-mode="tasty"', '우리동네 할인 지도', '맛있는 지도',
                 'id="controlsMoney"', 'id="controlsTasty"', 'id="tq"', 'id="tcat"', 'id="tsort"',
                 'id="tastyListTools"', 'id="tNCentury"',
                 'data-cert="matjip"', 'data-cert="best"', 'data-cert="hyg"', 'data-cert="blue"',
                 'data-cert="century"', 'data-cert="tv"', 'id="mapLegendTasty"', 'id="mapLocate"'):
        if need not in html:
            errors.append(f"index.html 맛있는 지도 UI 없음: {need}")
    if '서부내륙권' in html:
        errors.append('맛있는 지도 상단 표기에 서부내륙권이 남아 있음')
    if 'id="tastyLegend"' in html or '<div class="legend' in html:
        errors.append('목록 상단 중복 맛집 범례(#tastyLegend)가 남아 있음 — 지도 범례(#mapLegendTasty)만 사용')
    cert_order = [html.find(f'data-cert="{key}"') for key in ('matjip', 'tv', 'blue', 'century', 'best', 'hyg')]
    if min(cert_order) < 0 or cert_order != sorted(cert_order):
        errors.append('맛집 인증 필터 순서가 천안·아산맛집 → TV·유튜브 → 블루리본 → 백년가게 → 모범음식점 → 위생우수와 다름')
    for lab in ('기본 순', '별점 순', '리뷰 많은 순', '가까운 순'):
        if lab not in html:
            errors.append(f"index.html 정렬 옵션 없음: {lab}")
    _result = html.find('id="resultLine"')
    _tools = html.find('id="tastyListTools"')
    _notice = html.find('id="notice"')
    if not (_result >= 0 and _result < _tools < _notice):
        errors.append('음식 종류·정렬 선택이 음식점 목록 우측 상단에 있지 않음')
    for category in ('국밥·순대', '고기·구이', '백반·한정식', '찌개·전골', '면·칼국수',
                     '해산물·회', '중식', '일식·초밥', '양식·피자·파스타', '분식·김밥',
                     '치킨·족발', '카페·디저트', '베이커리'):
        if f'value="{category}"' not in html:
            errors.append(f'상세 음식 종류 옵션 없음: {category}')

    # 탭 라벨이 index.html에 모두 있는지(요약본이 빠지지 않게)
    for label in ('착한가격 (지역화폐 최대 11%)', '온누리 앱 (구매 5%+환급)', '통신사 할인',
                  '다자녀·임산부 (5~50%·무료)', '전통시장 (온누리 10%)'):
        if label not in html:
            errors.append(f"index.html 탭 라벨 없음: {label}")

    # ── v3.3: 최상단 3개 지도 탭 + ?mode=tasty ──
    js = open(os.path.join(ROOT, 'app.js'), encoding='utf-8').read()
    if '블루리본 서베이 2025 서부내륙권' in js:
        errors.append('맛있는 지도 안내문에 서부내륙권이 남아 있음')
    if "if (blue) name = name.replace(/\\s*서부내륙권/g, '').trim();" not in js:
        errors.append('블루리본 출처 목록에서 서부내륙권을 제외하는 표시 처리가 없음')
    if 'href="https://hshsnoh-sketch.github.io/edu-map/"' not in html:
        errors.append('index.html 상단 탭에 학원 지도 링크 없음')
    if '<span class="mode-t">학원</span>' not in html or '<span class="mode-t">혜택</span>' not in html \
            or '<span class="mode-t">응모</span>' not in html or '<span class="mode-t">공연·행사</span>' not in html:
        errors.append('index.html 상단 탭에 학원·혜택·응모·공연·행사 라벨 없음')
    if 'href="https://hshsnoh-sketch.github.io/good---price---map/entries/"' not in html:
        errors.append('index.html 상단 탭에 응모 지도 링크 없음')
    if 'href="./events/"' not in html:
        errors.append('index.html 상단 탭에 공연·행사 지도 링크 없음')
    if '<span class="unified-brand-title">천안ㆍ아산 우리동네 한곳에</span>' not in html \
            or '<span class="unified-brand-meta">2027.01</span>' not in html:
        errors.append('index.html 공통 제목(천안ㆍ아산 우리동네 한곳에 · 2027.01) 없음')
    if 'href="site.css?v=' not in html:
        errors.append('index.html 공통 탭 스타일(site.css) 링크 없음')
    _i_money = html.find('data-mode="money"')
    _i_tasty = html.find('data-mode="tasty"')
    _i_edu = html.find('https://hshsnoh-sketch.github.io/edu-map/')
    _i_parking = html.find('<span class="mode-t">주차</span>')
    _i_fuel = html.find('<span class="mode-t">주유</span>')
    _i_medical = html.find('<span class="mode-t">병원·약국</span>')
    _i_benefits = html.find('<span class="mode-t">혜택</span>')
    _i_entries = html.find('<span class="mode-t">응모</span>')
    _i_events = html.find('<span class="mode-t">공연·행사</span>')
    if min(_i_money, _i_tasty, _i_edu, _i_parking, _i_fuel, _i_medical, _i_benefits, _i_entries, _i_events) < 0 or not (
            _i_money < _i_tasty < _i_edu < _i_parking < _i_fuel < _i_medical < _i_benefits < _i_entries < _i_events):
        errors.append('9개 지도 탭 순서가 할인 → 맛집 → 학원 → 주차 → 주유 → 병원·약국 → 혜택 → 응모 → 공연·행사가 아님')
    if 'href="./parking.html"' not in html or 'href="./fuel.html"' not in html or 'href="./benefits/"' not in html or 'href="./medical.html"' not in html:
        errors.append('index.html 주차·주유·병원·약국·혜택 상대경로 링크 없음')
    # 주유 탭 (로컬 시안) — 파일·데이터 존재와 좌표 범위
    for required in ('fuel.html', 'fuel.css', 'fuel.js', 'data/fuel.json', 'tools/collect_opinet_fuel.py'):
        if not os.path.exists(os.path.join(ROOT, required)):
            errors.append(f'주유지도 필수 파일 없음: {required}')
    try:
        fuel_data = json.load(open(os.path.join(ROOT, 'data', 'fuel.json'), encoding='utf-8'))
        fuel_items = fuel_data.get('items', [])
        if len(fuel_items) < 200:
            errors.append(f'주유 데이터 건수가 너무 적음: {len(fuel_items)}')
        seen_fuel = set()
        no_price_fuel = []
        for row in fuel_items:
            fid = row.get('id')
            if not fid or fid in seen_fuel:
                errors.append(f'주유 데이터 id 누락·중복: {fid}')
            seen_fuel.add(fid)
            if row.get('district') not in ('서북구', '동남구', '아산시'):
                errors.append(f'주유 데이터 district 오류: {row.get("name")} {row.get("district")}')
            if not (36.5 <= float(row.get('lat', 0)) <= 37.1 and 126.7 <= float(row.get('lng', 0)) <= 127.5):
                errors.append(f'주유 좌표 범위 밖: {row.get("name")} {row.get("lat")},{row.get("lng")}')
            if not row.get('prices', {}).get('gasoline') and not row.get('prices', {}).get('diesel'):
                no_price_fuel.append(row.get('name'))
        # 2026-12-21: 오피넷이 주유소 하나의 가격을 99999·기준시각 공백(미등록)으로 내려보내는 경우가 실제로 생긴다.
        # 1~2곳은 원자료 그대로 두고 주의로만 알리며, 그 이상이면 수집·파싱 이상으로 본다.
        if len(no_price_fuel) > 2:
            errors.append(f'주유 가격 모두 없는 곳이 {len(no_price_fuel)}곳: ' + ', '.join(str(x) for x in no_price_fuel[:5]))
        else:
            for nm in no_price_fuel:
                warns.append(f'주유 가격 모두 없음(오피넷 미등록·미판매): {nm}')
    except Exception as exc:
        errors.append(f'주유 데이터 확인 실패: {exc}')
    # 2026-12-16: 세차장 정보는 화면에서 빼기로 했다. 원자료(data/fuel.json)에는 남겨도 사용자 화면 표기는 없어야 한다.
    for rel in ('fuel.html', 'fuel.js', 'fuel.css'):
        fp = os.path.join(ROOT, rel)
        if os.path.exists(fp):
            if '세차' in open(fp, encoding='utf-8').read():
                errors.append(f'주유 화면에 세차장 표기가 남아 있음: {rel}')
    # ── 2026-12-17: 전기차충전소를 주유 탭으로 이동·확장 (KECO 천안·아산 이용가능) ──
    for required in ('data/ev_chargers.json', 'tools/build_ev_data.py', 'data/source/keco-ev-cheonan-asan-undated.csv'):
        if not os.path.exists(os.path.join(ROOT, required)):
            errors.append(f'전기차충전 자료 필수 파일 없음: {required}')
    ev_path = os.path.join(ROOT, 'data', 'ev_chargers.json')
    if os.path.exists(ev_path):
        try:
            ev_data = json.load(open(ev_path, encoding='utf-8'))
            ev_items = ev_data.get('items') or []
            ev_meta = ev_data.get('meta') or {}
            if len(ev_items) < 265:
                errors.append(f'전기차충전소 건수가 너무 적음: {len(ev_items)}')
            if len(ev_items) != 272:
                errors.append(f'전기차충전소 272곳(공동주택시설·학교·오피스텔 제외)과 다름: {len(ev_items)}')
            if any(x.get('facilityType') == '공동주택시설' for x in ev_items):
                errors.append('전기차충전소에 제외 대상인 공동주택시설(아파트·사옥)이 남아 있음')
            leftover_keywords = ('아파트', '초등학교', '중학교', '고등학교', '오피스텔')
            for row in ev_items:
                hit = [k for k in leftover_keywords if k in str(row.get('name') or '') or k in str(row.get('facilitySub') or '')]
                if hit:
                    errors.append(f'전기차충전소에 제외 대상({hit[0]})이 남아 있음: {row.get("name")}')
                    break
            ev_excluded = ev_meta.get('excludedFacility') or {}
            if ev_excluded.get('stations') != 613:
                errors.append(f'전기차충전소 제외 건수(613)와 다름: {ev_excluded.get("stations")}')
            by_reason = ev_excluded.get('byReason') or {}
            for reason, expected in (('공동주택시설', 575), ('아파트', 1), ('초등학교', 16),
                                     ('중학교', 9), ('고등학교', 8), ('오피스텔', 4)):
                if by_reason.get(reason) != expected:
                    errors.append(f'전기차충전소 제외 내역 {reason}({expected})과 다름: {by_reason.get(reason)}')
            if sum(by_reason.values()) != ev_excluded.get('stations'):
                errors.append('전기차충전소 제외 내역 합계가 전체 제외 수와 다름')
            if len({x.get('id') for x in ev_items}) != len(ev_items):
                errors.append('전기차충전소 id 중복')
            cheonan_ev = [x for x in ev_items if x.get('city') == '천안']
            asan_ev = [x for x in ev_items if x.get('city') == '아산']
            if len(cheonan_ev) != 157 or len(asan_ev) != 115:
                errors.append(f'전기차충전소 천안 157·아산 115와 다름: {len(cheonan_ev)}/{len(asan_ev)}')
            bad_region = [x for x in ev_items if x.get('region') not in ('서북구', '동남구', '아산시')]
            if bad_region:
                errors.append(f'전기차충전소 지역 구분 오류: {bad_region[0].get("name")} {bad_region[0].get("region")}')
            fields_needed = ('id', 'name', 'city', 'region', 'address', 'facilityType', 'operator',
                             'chargerCount', 'hasFast', 'hasSlow', 'chargerTypes')
            for row in ev_items:
                if any(k not in row for k in fields_needed):
                    errors.append(f'전기차충전소 필수 필드 누락: {row.get("name")}')
                    break
                if (row['city'] == '천안' and row['region'] == '아산시') or (row['city'] == '아산' and row['region'] != '아산시'):
                    errors.append(f'전기차충전소 시·구 불일치: {row.get("name")}')
                    break
                if row.get('lat') is None or row.get('lng') is None:
                    continue
                if not (36.6 <= row['lat'] <= 37.0 and 126.8 <= row['lng'] <= 127.4):
                    errors.append(f'전기차충전소 좌표 범위 밖: {row.get("name")} {row["lat"]},{row["lng"]}')
                    break
                if not row.get('coordSource'):
                    errors.append(f'전기차충전소 좌표 출처 없음: {row.get("name")}')
                    break
            counts = ev_meta.get('counts') or {}
            mapped = sum(1 for x in ev_items if x.get('lat') is not None and x.get('lng') is not None)
            if counts.get('total') != len(ev_items) or counts.get('withCoordinates') != mapped:
                errors.append(f'전기차충전 meta 집계 불일치: {counts.get("total")}/{counts.get("withCoordinates")} · 실제 {len(ev_items)}/{mapped}')
            if counts.get('chargers') != sum(x.get('chargerCount', 0) for x in ev_items):
                errors.append('전기차충전 meta 충전기 대수 불일치')
            if not (counts.get('coordinateRate') or 0) >= 0.9:
                errors.append(f'전기차충전 좌표 확보율 90% 미만: {counts.get("coordinateRate")}')
            if '한국환경공단' not in str(ev_meta.get('source')):
                errors.append('전기차충전 데이터 출처(한국환경공단) 없음')
        except Exception as exc:
            errors.append(f'전기차충전 데이터 확인 실패: {exc}')
    fuel_html_path = os.path.join(ROOT, 'fuel.html')
    fuel_js_path = os.path.join(ROOT, 'fuel.js')
    if os.path.exists(fuel_html_path) and os.path.exists(fuel_js_path):
        fuel_html = open(fuel_html_path, encoding='utf-8').read()
        fuel_js = open(fuel_js_path, encoding='utf-8').read()
        for need in ('data-fuel="ev"', '전기차충전', 'ev-cond-chips', 'ev-condition="fast"', 'ev-condition="slow"',
                     'fuelEvSrc', 'id="fuel-legend"'):
            if need not in fuel_html:
                errors.append(f'주유 탭 전기차충전 UI 누락: {need}')
        for need in ('data/ev_chargers.json', 'EV_DATA_URL', 'hasFast', 'chargerCount', '한국환경공단'):
            if need not in fuel_js:
                errors.append(f'주유 탭 전기차충전 코드 누락: {need}')
    if 'modeFromUrl' not in js or "location.search" not in js:
        errors.append('app.js에 ?mode=tasty URL 지원 없음')
    if js.count('if (!b.dataset.mode) return;') < 2:
        errors.append('app.js가 링크 탭(🎓)을 모드 전환으로 착각함')
    parking_html_path = os.path.join(ROOT, 'parking.html')
    parking_js_path = os.path.join(ROOT, 'parking.js')
    parking_css_path = os.path.join(ROOT, 'parking.css')
    parking_data_path = os.path.join(ROOT, 'data', 'parking_cheonansi.json')
    for required in ('parking.html', 'parking.css', 'parking.js', 'tools/build_parking_union.py',
                     'data/parking_cheonansi.json', 'data/source/cheonan-city-corporation-parking-20260731.csv',
                     'data/source/asan-facilities-public-parking-20251231.csv',
                     'data/source/cheonan-parking-20260731-v311.json',
                     'benefits/index.html', 'site.css'):
        if not os.path.exists(os.path.join(ROOT, required)):
            errors.append(f'주차지도 필수 파일 없음: {required}')
    if os.path.exists(parking_data_path):
        parking_data = json.load(open(parking_data_path, encoding='utf-8'))
        parking_items = parking_data.get('items') or []
        parking_meta = parking_data.get('meta') or {}
        parking_counts = parking_meta.get('csvSummary') or {}
        if parking_counts.get('rowCount') != 57:
            errors.append('천안 CSV 기준 행 수(57)가 meta에 없음')
        if parking_meta.get('sourceUrl') != 'https://www.data.go.kr/data/15110970/fileData.do':
            errors.append('주차 데이터 공식 출처 URL 오류')
        cheonan_rows = [x for x in parking_items if str(x.get('id', '')).startswith('cheon-an-')]
        asan_rows = [x for x in parking_items if str(x.get('id', '')).startswith('asan-public-')]
        operator_rows = [x for x in parking_items if x not in cheonan_rows and x not in asan_rows]
        if len(parking_items) != 84 or len(cheonan_rows) != 57 or len(asan_rows) != 26 or len(operator_rows) != 1:
            errors.append(f'주차 데이터 구성이 천안 57·아산 26·운영자 확인 1과 다름: 전체 {len(parking_items)} · '
                          f'{len(cheonan_rows)}/{len(asan_rows)}/{len(operator_rows)}')
        for key, value in (('totalSpaces', sum(x.get('totalSpaces', 0) for x in cheonan_rows)),
                           ('evSpaces', sum(x.get('evSpaces', 0) or 0 for x in cheonan_rows)),
                           ('accessibleSpaces', sum(x.get('accessibleSpaces', 0) or 0 for x in cheonan_rows))):
            if parking_counts.get(key) != value:
                errors.append(f'천안 CSV 집계 {key} 불일치')
        summary = parking_meta.get('datasetSummary') or {}
        mapped = sum(1 for x in parking_items if x.get('lat') is not None and x.get('lng') is not None)
        if summary.get('total') != len(parking_items) or summary.get('withCoordinates') != mapped \
                or summary.get('asanPublic') != len(asan_rows) or summary.get('evStationConfirmed') != 22:
            errors.append(f'주차 datasetSummary 불일치: {summary} · 좌표 {mapped}')
        for row in parking_items:
            if not row.get('name') or not row.get('address'):
                errors.append(f"주차 필수값 없음: {row.get('name')}")
                break
            if row.get('lat') is None and row.get('lng') is None:
                continue
            if not (36.6 <= row.get('lat', 0) <= 37.0 and 126.8 <= row.get('lng', 0) <= 127.45):
                errors.append(f"주차 좌표 범위 밖: {row.get('name')}")
                break
        for row in asan_rows:
            # 좌표는 카카오맵에서 확인한 26곳. 아산 범위를 벗어나면 추정·오타로 본다.
            if row.get('lat') is None or row.get('lng') is None:
                errors.append(f"아산 좌표 누락: {row.get('name')}")
                break
            if not (36.68 <= row['lat'] <= 36.93 and 126.85 <= row['lng'] <= 127.12):
                errors.append(f"아산 좌표 범위 밖: {row.get('name')} {row['lat']},{row['lng']}")
                break
            if not str(row.get('coordinateSource') or '').strip():
                errors.append(f"아산 좌표 출처 없음: {row.get('name')}")
                break
            if row.get('region') != '아산':
                errors.append(f"아산 시설 지역 표기 오류: {row.get('name')}")
                break
        # ── 공식 주차요금 보강 검증 (v3.10) ──
        FEE_UNLISTED = '공식 자료에 미기재'
        FEE_CONFIRMED = {'cheon-an-001', 'cheon-an-003', 'cheon-an-004', 'cheon-an-005', 'cheon-an-006', 'cheon-an-009', 'cheon-an-011', 'cheon-an-056', 'cheon-an-058'}
        FEE_UNMATCHED = {'cheon-an-002', 'cheon-an-007', 'cheon-an-008', 'cheon-an-010', 'cheon-an-015', 'cheon-an-057'}
        FEE_SOURCES = {'https://www.cauc.or.kr/_parking/main.asp?no=2', 'https://parking.cauc.or.kr/views/parkinglot/fee/fee.html'}
        paid_rows = [x for x in cheonan_rows if x.get('priceType') == '유료']
        free_rows = [x for x in cheonan_rows if x.get('priceType') == '무료']
        if len(paid_rows) != 15 or len(free_rows) != 42:
            errors.append(f'주차 CSV 무료·유료 구분이 원자료(무료 42·유료 15)와 다름: 무료 {len(free_rows)}·유료 {len(paid_rows)}')
        if any('feeInfo' in x for x in free_rows):
            errors.append('무료 주차장에 요금 정보가 임의로 붙음')
        fee_confirmed = {x['id'] for x in paid_rows if (x.get('feeInfo') or {}).get('status') == 'confirmed'}
        fee_unmatched = {x['id'] for x in paid_rows if (x.get('feeInfo') or {}).get('status') == 'unmatched'}
        if fee_confirmed != FEE_CONFIRMED or fee_unmatched != FEE_UNMATCHED:
            errors.append(f'요금 매칭 시설이 공식 대조 결과와 다름: 확인 {sorted(fee_confirmed)} · 미매칭 {sorted(fee_unmatched)}')
        fee_meta = parking_meta.get('feeEnrichment') or {}
        if fee_meta.get('confirmedSchedules') != 9 or fee_meta.get('unmatchedSchedules') != 6:
            errors.append('요금 보강 요약 수치(9곳 확인·6곳 미매칭) 오류')
        if not FEE_SOURCES.issubset(set(fee_meta.get('officialSources') or [])):
            errors.append('주차 데이터에 공식 요금 출처 링크 누락')
        for row in paid_rows:
            fee = row.get('feeInfo') or {}
            if not fee.get('sources') or not fee.get('matchNote') or not fee.get('schedule'):
                errors.append(f'요금 근거·출처 누락: {row.get("name")}')
            if fee.get('status') == 'unmatched' and any(fee.get(k) != FEE_UNLISTED for k in ('hourlyFee', 'dailyFee', 'monthlyFee')):
                errors.append(f'미매칭 시설에 추정 금액이 들어감: {row.get("name")}')
        by_id = {x['id']: x for x in parking_items}
        if '21:00' not in ((by_id.get('cheon-an-007') or {}).get('feeInfo') or {}).get('notice', '') \
                or '익일 09:00' not in ((by_id.get('cheon-an-007') or {}).get('feeInfo') or {}).get('notice', ''):
            errors.append('신부 제4 야간 무료 개방 시간(21:00~익일 09:00) 안내 누락')
        if ((by_id.get('cheon-an-011') or {}).get('feeInfo') or {}).get('monthlyFee') != FEE_UNLISTED:
            errors.append('노태공원 월 정기권은 원자료에 없어 미기재로 남겨야 함')
    if os.path.exists(parking_html_path) and os.path.exists(parking_js_path) and os.path.exists(parking_css_path):
        parking_html = open(parking_html_path, encoding='utf-8').read()
        parking_js = open(parking_js_path, encoding='utf-8').read()
        parking_css = open(parking_css_path, encoding='utf-8').read()
        for need in ('편한 주차지도', 'data-filter="free"', 'data-filter="paid"',
                     'href="parking.css?v=', 'src="parking.js?v=',
                     'href="site.css?v='):
            if need not in parking_html:
                errors.append(f'주차지도 화면 필수 UI·캐시 항목 없음: {need}')
        # 2026-12-17: 전기차충전소는 주유 탭으로 옮겼다. 주차 탭에는 EV 필터·하위 필터가 남으면 안 된다.
        for gone in ('data-filter="ev"', 'charger-subfilters', 'charger-filter-options', '전기차충전소 확인'):
            if gone in parking_html:
                errors.append(f'주차지도에 옮긴 전기차충전 UI가 남아 있음: {gone}')
        if '주유 탭' not in parking_html:
            errors.append('주차지도에서 전기차충전소가 주유 탭으로 갔다는 안내 없음')
        if 'data/parking_cheonansi.json?v=' not in parking_js or 'L.popup(' not in parking_js:
            errors.append('주차지도 JSON 캐시 경로 또는 L.popup 누락')
        if 'Date.now() - state.lastPinTapAt < 700' not in parking_js or 'state.selected.add(key)' not in parking_js:
            errors.append('주차지도 700ms 고스트 탭 가드 또는 다중 선택 로직 누락')
        if '.park-marker{position:relative' not in parking_css:
            errors.append('주차 핀 위치 기준 CSS 누락')
        for marker in ('renderFeePanel(row)', 'feeShortLabel(row)', "const CSV =", "const GUIDE =", "const LIST =",
                       'hasCoordinates(row)'):
            if marker not in parking_js:
                errors.append(f'주차 요금 표시 코드 누락: {marker}')
        if '있음 (원자료 값' not in parking_js:
            errors.append('이용 제한 원자료 값 표기(있음 (원자료 값 N)) 누락')
        if '요금·정기권 운영 목록' not in parking_html or '아산시 주차포털' not in parking_html:
            errors.append('주차 요금 출처 안내 UI 누락')
        if any(url not in parking_js and url not in parking_html for url in FEE_SOURCES):
            errors.append('주차 요금 공식 출처 링크가 화면·코드에 없음')
        if '.fee-panel' not in parking_css or '.result-fee' not in parking_css:
            errors.append('주차 요금 카드·목록 요약 CSS 누락')
    # ── v3.13: 병원·약국(응급·야간·휴일) 탭 ──
    medical_files = ('medical.html', 'medical.css', 'medical.js', 'data/medical_cheonansi.json',
                     'tools/build_medical_data.py', 'tools/collect_egen_hospitals.py')
    for required in medical_files:
        if not os.path.exists(os.path.join(ROOT, required)):
            errors.append(f'병원·약국 탭 필수 파일 없음: {required}')
    med_html_path = os.path.join(ROOT, 'medical.html')
    if os.path.exists(med_html_path):
        med_html = open(med_html_path, encoding='utf-8').read()
        med_js = open(os.path.join(ROOT, 'medical.js'), encoding='utf-8').read()
        med_css = open(os.path.join(ROOT, 'medical.css'), encoding='utf-8').read()
        for need in ('천안·아산 문 연 병원·약국 (휴일·야간)', '휴일·야간 전용', '방문 전 꼭 전화하세요', '평일 낮에만 여는 병·의원은 넣지 않고',
                     'data-kind="er"', 'data-kind="moonlight"', 'data-kind="night"', 'data-kind="pharmacy"', 'data-city="천안시"',
                     'data-city="아산시"', 'id="medical-specialty"', 'medical.css?v=', 'medical.js?v=', 'site.css?v=',
                     '국립중앙의료원', '15000736', '15000576', '이용허락범위 제한 없음', '방문 전 전화 확인'):
            if need not in med_html:
                errors.append(f'병원·약국 화면 필수 항목 없음: {need}')
        for need in ('data/medical_cheonansi.json?v=', 'L.popup(', 'openOn(', '< 700', 'medical.css?v=',
                     'map-style-warm-sage.json?v=', '일요일·공휴일 운영 약국', '방문 전 전화 확인'):
            if need not in med_html + med_js:
                errors.append(f'병원·약국 코드 필수 항목 없음: {need}')
        for bad in ('E-Gen', 'e-gen.or.kr', '휴일지킴이약국', '약사회', 'pharm114'):
            if bad in med_html or bad in med_js:
                errors.append(f'병원·약국 화면·코드에 옛 출처 표기 남음: {bad}')
        for need in ('.med-marker', '.leaflet-bottom', 'z-index:800', '@media(max-width:640px)'):
            if need not in med_css:
                errors.append(f'병원·약국 스타일 필수 항목 없음: {need}')
        if 'tel:' not in med_js:
            errors.append('병원·약국 상세에 전화 걸기(tel:) 링크 없음')
        if '카카오' not in med_js or 'map.kakao.com' not in med_js or '네이버' not in med_js:
            errors.append('병원·약국 상세에 네이버 지도·카카오 길찾기 링크 없음')
    med_data_path = os.path.join(ROOT, 'data', 'medical_cheonansi.json')
    if os.path.exists(med_data_path):
        md = json.load(open(med_data_path, encoding='utf-8'))
        items = md.get('items') or []
        counts = md.get('counts') or {}
        ids = set()
        for row in items:
            nm = row.get('name')
            for key in ('id', 'name', 'kinds', 'city', 'address', 'hours', 'coordSource', 'sourceInfo'):
                if row.get(key) in (None, '', []):
                    errors.append(f"병원·약국 필수값 없음 {nm} / {key}")
            if row['id'] in ids:
                errors.append(f"병원·약국 id 중복 {row['id']}")
            ids.add(row['id'])
            if row['city'] not in ('천안시', '아산시'):
                errors.append(f"병원·약국 지역 값 오류 {nm} {row['city']}")
            kinds = set(row.get('kinds') or [])
            if not kinds <= {'er', 'moonlight', 'night', 'midnight', 'holiday'}:
                errors.append(f"병원·약국 구분 값 오류 {nm} {kinds}")
            if row.get('lat') is not None and not coord_ok(row):
                errors.append(f"병원·약국 좌표 범위 밖 {nm} {row.get('lat')},{row.get('lng')}")
            if row.get('lat') is None and '미확인' not in row.get('coordSource', ''):
                errors.append(f"병원·약국 좌표 미확인 표기 누락 {nm}")
            src = row.get('sourceInfo') or {}
            if not str(src.get('url', '')).startswith('http'):
                errors.append(f"병원·약국 출처 URL 오류 {nm}")
            blob = json.dumps(row, ensure_ascii=False)
            for bad in ('e-gen.or.kr', 'pharm114', '휴일지킴이', '약사회'):
                if bad in blob:
                    errors.append(f"병원·약국 데이터에 옛 출처 문구 남음: {nm} / {bad}")
        for alias in ('단국대학교의과대학부속병원', '학교법인동은학원순천향대학교부속천안병원',
                      '의료법인영서의료재단천안충무병원', '충청남도천안의료원'):
            if any(r.get('name') == alias for r in items):
                errors.append(f'응급실 표시명 별칭 미적용: {alias}')
        _chungmu = next((r for r in items if r.get('name') == '아산충무병원'), None)
        if not _chungmu or not any(h.startswith('달빛어린이병원') for h in (_chungmu.get('hours') or [])):
            errors.append('아산충무병원 달빛어린이병원 진료시간 줄 없음')
        _big = next((r for r in items if r.get('name') == '천안제일큰약국'), None)
        if not _big or not _big.get('hours'):
            errors.append('천안제일큰약국 운영시간 없음')
        _ph_keys = {}
        for row in items:
            if row.get('source') == 'pharmacy':
                _k = (re.sub(r'\D', '', row.get('phone') or ''), re.sub(r'\s+', '', row.get('address') or ''))
                if _k[0] and _k in _ph_keys:
                    errors.append(f"병원·약국 동일 전화·주소 약국 중복: {row['name']} / {_ph_keys[_k]}")
                _ph_keys[_k] = row['name']
        if counts.get('er', 0) < 6 or counts.get('moonlight', 0) < 4:
            errors.append(f"병원·약국 응급실/달빛 수 부족: {counts}")
        if counts.get('night', 0) != sum(1 for r in items if 'night' in r['kinds']):
            errors.append('병원·약국 휴일·야간 병·의원 수 집계 불일치')
        if counts.get('night', 0) < 300:
            errors.append(f"병원·약국 휴일·야간 병·의원 수 부족: {counts.get('night')}")
        if counts.get('pharmacy', 0) != sum(1 for r in items if 'midnight' in r['kinds'] or 'holiday' in r['kinds']):
            errors.append('병원·약국 약국 수 집계 불일치')
        if counts.get('total') != len(items):
            errors.append('병원·약국 전체 수 집계 불일치')
        # 평일 낮만 보는 병원이 섞이지 않았는지: 병원 항목은 응급실·달빛어린이·휴일·야간 중 하나여야 한다
        for row in items:
            if row['source'] != 'pharmacy' and not ({'er', 'moonlight', 'night'} & set(row['kinds'])):
                errors.append(f"휴일·야간 대상이 아닌 기관이 섞임: {row['name']}")
        # 휴일·야간 병·의원은 E-Gen 원자료의 일요일·공휴일 또는 평일 20시 이후 시간이 있어야 한다
        names_seen = {}
        for row in items:
            if row.get('source') == 'egen':
                if 'night' not in row['kinds']:
                    errors.append(f"휴일·야간 병·의원 구분 누락: {row['name']}")
                if not row.get('specialty') and not row.get('category'):
                    errors.append(f"휴일·야간 병·의원 진료과목·종류 누락: {row['name']}")
                hours = row.get('hours') or []
                day_end = []
                for line in hours:
                    m = re.match(r'^(?:월|화|수|목|금)(?:[~·](?:월|화|수|목|금))*\s+(\d{2}):(\d{2})~(\d{2}):(\d{2})', line)
                    if m:
                        day_end.append(int(m.group(3)) * 60 + int(m.group(4)))
                weekend = any(l.startswith('일요일') or l.startswith('공휴일') for l in hours)
                if not weekend and not any(e >= 20 * 60 for e in day_end):
                    errors.append(f"휴일·야간 근거 없는 기관: {row['name']} {hours}")
        base_names = {re.sub(r'\s+', '', r['name']) for r in items if r.get('source') != 'egen'}
        for row in items:
            if row.get('source') == 'egen':
                base = re.sub(r'\s+', '', re.sub(r'\s*\([^()]*\)$', '', row['name']))
                if base in base_names:
                    errors.append(f"응급실·달빛·약국과 중복된 휴일·야간 기관: {row['name']}")
        if not any('응급실 24시간' in ' '.join(r['hours']) for r in items):
            errors.append('병원·약국 응급실 24시간 표기 없음')

    # ── v2.2: 제목·배지·부제·범례 ──
    if '<title>천안·아산 우리동네 할인 지도' not in html:
        errors.append('index.html <title>에 새 제목 없음')
    if '<h1 class="unified-page-title">천안·아산 우리동네 할인 지도</h1>' not in html:
        errors.append('index.html 헤더 제목 오류')
    if '2027.01' not in html:
        errors.append('index.html 상단 2027.01 부제 없음')
    if '천안사랑카드(11%) · 아산페이(10%·1월 +1%) · 온누리(' not in html:
        errors.append('index.html 부제(할인 항목) 없음')
    if '통신사(SKT·KT·LG) · 다자녀·임산부' not in html:
        errors.append('index.html 부제 뒷부분 없음')
    if '다자녀·임산부 한눈에' in html:
        errors.append('index.html 부제에 정리한 꼬리말(한눈에)이 남아 있음')
    if '<b id="onnuriRate">' in html or '<span id="onnuriRate">5</span>%' not in html:
        errors.append('index.html 부제 온누리 요율이 주변 글자와 같은 굵기로 표기되지 않음')
    head = html.split('<section class="controls"')[0]
    if '157·158·154' in head:
        errors.append('메인 상단에 157·158·154 버튼이 남아 있음')
    modal_part = html.split('<div class="modal" id="srcModal"')[1] if 'id="srcModal"' in html else ''
    if any(term in modal_part for term in ('157 · 158 · 154 차이', '2,068', '1,057')):
        errors.append('기준·출처 모달에 사업장/좌표 수 안내가 남아 있음')
    notice_js = js.split('function renderNotice()')[1].split('function renderLegend()')[0]
    if re.search(r'\d[\d,]*\s*(?:곳|점포|개)\b', notice_js):
        errors.append('할인 지도 안내문에 점포 수량이 남아 있음')
    money_ui = js.split('function zoneCard(z)')[1].split('function renderMarkers(R)')[0]
    zone_popup = js.split('function zonePopup(z)')[1].split('function pinPopup(p)')[0]
    if 'nf.format(' in money_ui or 'nf.format(' in zone_popup:
        errors.append('할인 지도 목록·구역 안내에 집계 숫자 표기 코드가 남아 있음')
    if re.search(r'<span class="cnt">\$\{(?:nf\.)?format\(', js):
        errors.append('지도 목록 헤더에 숫자 집계 표기가 남아 있음')
    tasty_count_render = js.split('function renderTastyCounts()')[1].split('function renderTastyStats()')[0]
    if 'textContent = \'\'' not in tasty_count_render:
        errors.append('맛있는 지도 인증 필터의 업체 수 숨김 처리가 없음')
    if '키워드 구분' in html:
        errors.append('할인 지도에 삭제 요청한 키워드 구분이 남아 있음')
    for cls in ('sw--chakhan', 'sw--onnuri', 'sw--family', 'sw--market'):
        if html.count(cls) < 1:
            errors.append(f"index.html 범례 색상 없음: {cls}")
    if 'class="map-legend"' not in html:
        errors.append('index.html 지도 색상 범례 없음')
    css = open(os.path.join(ROOT, 'style.css'), encoding='utf-8').read()
    style_json = json.load(open(os.path.join(ROOT, 'map-style-warm-sage.json'), encoding='utf-8'))
    if 'window.maplibreGL({ style: warmSageStyle })' not in js:
        errors.append('app.js가 온화한 세이지 벡터 스타일을 사용하지 않음')
    sage_layers = {x.get('id'): x for x in style_json.get('layers', [])}
    for layer_id, prop, expected in (
        ('background', 'background-color', '#f4f2e8'),
        ('park', 'fill-color', '#dce8d3'), ('water', 'fill-color', '#d5e5df'),
        ('landcover_wood', 'fill-color', '#cadcc9'), ('building', 'fill-color', '#e8e5d9')):
        actual = sage_layers.get(layer_id, {}).get('paint', {}).get(prop)
        if actual != expected:
            errors.append(f'Warm Sage 지도 색상 오류: {layer_id} {actual}')
    if 'tiles.openfreemap.org/planet' not in json.dumps(style_json.get('sources', {})):
        errors.append('온화한 세이지 스타일에 OpenFreeMap 벡터 타일 출처 없음')
    attribution = style_json.get('attribution', '')
    for provider in ('OpenFreeMap', 'OpenMapTiles', 'OpenStreetMap'):
        if provider not in attribution:
            errors.append(f'온화한 세이지 스타일 attribution에 {provider} 없음')
    # 브라우저 캐시 때문에 예전 디자인이 보이지 않도록 자산에 버전 쿼리를 붙인다
    for need in ('style.css?v=', 'app.js?v='):
        if need not in html:
            errors.append(f"index.html 캐시 무력화 쿼리 없음: {need}")
    if "map-style-warm-sage.json?v=" not in js:
        errors.append('app.js 벡터 스타일 경로에 캐시 무력화 쿼리 없음')
    if 'filter:saturate(.68)' in css:
        errors.append('기존 OSM 타일에 약한 색 필터가 남아 있음')
    for name, hexv in (('--chakhan', '#2f6b53'), ('--onnuri', '#c98240'),
                       ('--family', '#4f9186'), ('--market', '#8a6a3f')):
        if f'{name}:{hexv}' not in css:
            errors.append(f"style.css 색상 값 오류: {name} {hexv}")

    print('── 수집 현황 ──────────────────────────────')
    print(f"착한가격업소   {c['stores']}곳  (천안 {c['storesCheonan']} · 아산 {c['storesAsan']})")
    print(f"  가격 확인     {sum(1 for s in stores if s['price'] is not None)}곳 / {len(stores)}곳")
    print(f"  영업시간 보유  {sum(1 for s in stores if s['hours'])}곳 (원본에 값 없으면 미제공 표기)")
    print(f"온누리 구역    {c['zones']}곳  (천안 {c['zonesCheonan']} · 아산 {c['zonesAsan']}) · 가맹점 {c['onnuriShops']}곳")
    print(f"  개별 좌표 확인 {c['onnuriMatched']}곳 (천안 {c['onnuriMatchedCheonan']} · 아산 {c['onnuriMatchedAsan']})")
    print(f"  구역 반경 200m {c['onnuriUnmatched']}곳 (천안 {c['onnuriUnmatchedCheonan']} · 아산 {c['onnuriUnmatchedAsan']} · 모호 {c.get('onnuriAmbiguous', 0)})")
    print(f"  키즈/주유소    {c.get('onnuriKids', 0)}곳 / {c.get('onnuriFuel', 0)}곳 (온누리 명단 키워드)")
    print(f"통신사 제휴    {len(carriers)}사 {total_brands}개 브랜드  " +
          ' · '.join(f"{x['name']} {len(x['brands'])}" for x in carriers))
    print(f"다자녀·임산부  {len(family)}곳 (키즈 {c.get('familyKids', 0)})  " +
          str(dict(Counter(f['city'] for f in family))))
    print(f"백년가게 자료   {len(century)}곳 (우리동네 할인 지도에서는 숨김 · 맛있는 지도에서만 표시)")
    print(f"온누리 시장    {len(markets)}곳 연결")
    print(f"두 혜택 중복    {c['overlap']}곳")
    print()
    if tasty:
        _rs = tasty['restaurants']
        _tc = tasty['meta']['counts']
        print(f"맛있는 지도    {_tc['total']}곳  (천안 {_tc['cheonan']} · 아산 {_tc['asan']})")
        print(f"  공식 지정     천안맛집 {_tc['cheonanMatjip']} · 천안빵소 {_tc['cheonanBbangso']} · 아산모범 {_tc['asanBest']}")
        print(f"  위생 인증     매우우수 {_tc['mfdsVeryGood']} · 우수 {_tc['mfdsGood']} · 식품안심 {_tc['mfdsAnslim']}")
        print(f"  블루리본/백년  {_tc['blueRibbon']} / {_tc['century']}곳 · 착한가격 연동 {_tc['chakhan']}곳")
        print(f"  📺 TV·유튜브   {_tc.get('tv', 0)}곳 · 할인 연동 {_tc['discount']}곳")
        print(f"  좌표 확인     {_tc['coord']}곳 ({round(_tc['coord'] / _tc['total'] * 100, 1)}%)")
        print(f"  대표메뉴      {_tc['menu']}곳 · 전화 {_tc['tel']}곳")
        print(f"  별점(구글)    {_tc['stars']}곳 · 리뷰수(카카오) {_tc['kakao']}곳")
    if os.path.exists(os.path.join(ROOT, 'data', 'medical_cheonansi.json')):
        _md = json.load(open(os.path.join(ROOT, 'data', 'medical_cheonansi.json'), encoding='utf-8'))
        _mc = _md.get('counts') or {}
        _coords = sum(1 for r in _md['items'] if r.get('lat') is not None)
        print(f"병원·약국 지도  {_mc.get('total', 0)}곳  (응급실 {_mc.get('er', 0)} · 달빛어린이 {_mc.get('moonlight', 0)} · 휴일·야간 "
              f"병·의원 {_mc.get('night', 0)} · 심야·휴일 약국 {_mc.get('pharmacy', 0)})  좌표 {_coords}/{_mc.get('total', 0)}")
    check_entries()
    check_events()
    check_footer_sources()

    print('── 점검 결과 ──────────────────────────────')
    for w in warns:
        print('  주의:', w)
    for e in errors:
        print('  오류:', e)
    print(f"  오류 {len(errors)}건 · 주의 {len(warns)}건")
    return 1 if errors else 0



def check_footer_sources():
    """전 화면 공통 푸터의 '출처' 버튼·출처·이용조건 창·주유·맛집 표기 점검 (2026-12-28)."""
    js = open(os.path.join(ROOT, 'footer.js'), encoding='utf-8').read()
    css = open(os.path.join(ROOT, 'footer.css'), encoding='utf-8').read()
    for need in ('siteSourcesModal', '천안·아산 생활지도 출처·이용조건', "which === 'sources'"):
        if need not in js:
            errors.append('footer.js 출처·이용조건 창 누락: ' + need)
    for need in ('15172358', '3060079', '15083033', '15015298', '15045045', '15110970', '15140259',
                 '15119741', '© 한국석유공사', '15000736', '15000576', '국립중앙의료원', '이용허락범위 제한 없음', 'KOPIS',
                 'OpenFreeMap © OpenMapTiles · Data from OpenStreetMap'):
        if need not in js:
            errors.append('출처·이용조건 창에 빠진 출처: ' + need)
    for bad in ('E-Gen', 'e-gen.or.kr', '휴일지킴이약국', '© 대한약사회', '© 중앙응급의료센터', 'pharm114'):
        if bad in js:
            errors.append('footer.js에 옛 병원·약국 출처 표기 남음: ' + bad)
    if '.site-src-list' not in css:
        errors.append('footer.css 출처 목록 스타일 누락')
    pages = ('index.html', 'parking.html', 'fuel.html', 'medical.html', 'events/index.html',
             'entries/index.html', 'benefits/index.html')
    for rel in pages:
        ph = open(os.path.join(ROOT, rel), encoding='utf-8').read()
        if 'data-map-footer="sources" aria-haspopup="dialog">출처<' not in ph:
            errors.append('푸터 출처 버튼 누락: ' + rel)
        for pat, label in ((r'footer\.js\?v=\d{8}-\d+', 'footer.js'), (r'footer\.css\?v=\d{8}-\d+', 'footer.css')):
            if not re.search(pat, ph):
                errors.append(f'{rel} {label} 캐시버스터 누락')
    # 주유 탭 — © 한국석유공사 (오피넷) + 공식 URL
    fuel_html = open(os.path.join(ROOT, 'fuel.html'), encoding='utf-8').read()
    fuel_js = open(os.path.join(ROOT, 'fuel.js'), encoding='utf-8').read()
    if '© 한국석유공사 (오피넷)' not in fuel_html or 'https://www.opinet.co.kr' not in fuel_html:
        errors.append('주유 탭(HTML)에 © 한국석유공사 (오피넷)·공식 URL 표기 누락')
    if '© 한국석유공사 (오피넷)' not in fuel_js or 'https://www.opinet.co.kr' not in fuel_js:
        errors.append('주유 탭(JS)에 © 한국석유공사 (오피넷)·공식 URL 표기 누락')
    # 맛집 탭 — '대표 메뉴'(순위+메뉴명만, 퍼센테이지 없음)
    app = open(os.path.join(ROOT, 'app.js'), encoding='utf-8').read()
    if '인기메뉴' in app or '결제많은순' in app:
        errors.append('맛집 탭에 옛 인기메뉴 표기가 남음')
    if '<span class="pp-title">대표 메뉴</span>' not in app:
        errors.append('맛집 탭 대표 메뉴 제목 누락')
    if 'orderShare}%' in app:
        errors.append('맛집 탭 대표 메뉴에 퍼센테이지 표기가 남음')
    if '}위</span>' not in app:
        errors.append('맛집 탭 대표 메뉴 순위(1위) 표기 누락')


ENTRY_FIELDS = ('id', 'title', 'event', 'org', 'type', 'eligibility', 'prize', 'deadline',
                'deadlineNote', 'url', 'applyUrl', 'announceDate', 'announceNote',
                'completed', 'verifiedAt', 'source')


def check_entries():
    """응모 7번째 탭 — 데이터·페이지 분리, 피드 계약, 개인정보 미포함 점검."""
    for f in ('entries/index.html', 'entries/entries.css', 'entries/entries.js',
              'entries/DAILY-ENTRIES-FEED.md', 'data/daily-entries.json'):
        if not os.path.exists(os.path.join(ROOT, f)):
            errors.append('응모 탭 필수 파일 없음: ' + f)
            return
    html = open(os.path.join(ROOT, 'entries', 'index.html'), encoding='utf-8').read()
    js = open(os.path.join(ROOT, 'entries', 'entries.js'), encoding='utf-8').read()
    doc = open(os.path.join(ROOT, 'entries', 'DAILY-ENTRIES-FEED.md'), encoding='utf-8').read()
    feed = json.load(open(os.path.join(ROOT, 'data', 'daily-entries.json'), encoding='utf-8'))

    if 'entries.css?v=' not in html or 'entries.js?v=' not in html:
        errors.append('entries/index.html 로컬 자산(entries.css·entries.js) 링크 없음')
    if 'daily-entries.json' not in js:
        errors.append('entries.js가 data/daily-entries.json을 읽지 않음(페이지·데이터 분리 실패)')
    for m in re.finditer(r'(?:href|src)="([^"]+)"', html):
        u = m.group(1)
        if u.startswith(('http', 'data:', '#', '../', './', 'entries.')):
            continue
        if not os.path.exists(os.path.join(ROOT, 'entries', u.split('?')[0])):
            errors.append('entries/index.html 참조 파일 없음: ' + u)

    for key in ('updatedAt', 'items') + ENTRY_FIELDS:
        if key not in doc:
            errors.append('피드 계약 문서에 필드 설명 없음: ' + key)

    if not isinstance(feed, dict) or not isinstance(feed.get('items'), list):
        errors.append('daily-entries.json 형식 오류(items 배열 없음)')
        return
    if not re.match(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}', str(feed.get('updatedAt', ''))):
        errors.append('daily-entries.json updatedAt이 ISO 시각이 아님: %r' % feed.get('updatedAt'))
    items = feed['items']
    if not items:
        errors.append('daily-entries.json 항목이 비어 있음')
    if not (8 <= len(items) <= 15):
        warns.append('응모 항목이 지침(8~15건) 밖: %d건' % len(items))

    kst = timezone(timedelta(hours=9))
    today = datetime.now(kst).date()
    ids = set()
    for it in items:
        if not isinstance(it, dict):
            errors.append('응모 항목이 객체가 아님: %r' % (it,))
            continue
        miss = [k for k in ENTRY_FIELDS if k not in it]
        if miss:
            errors.append('응모 항목 필드 누락 %s: %s' % (it.get('id'), ','.join(miss)))
        iid = str(it.get('id', ''))
        if not iid or iid in ids:
            errors.append('응모 항목 id 없음·중복: %r' % iid)
        ids.add(iid)
        if it.get('type') not in ('quiz', 'survey'):
            errors.append('응모 type 값 오류 %s: %r' % (iid, it.get('type')))
        if it.get('org') and it.get('org') not in str(it.get('title', '')):
            errors.append('응모 title에 기관명이 없음: %s' % iid)
        for k in ('url', 'applyUrl'):
            if not str(it.get(k, '')).startswith('https://'):
                errors.append('응모 %s가 https가 아님 %s: %r' % (k, iid, it.get(k)))
        if not isinstance(it.get('completed'), bool):
            errors.append('응모 completed가 불리언이 아님: %s' % iid)
        if not re.match(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}', str(it.get('verifiedAt', ''))):
            errors.append('응모 verifiedAt이 ISO 시각이 아님: %s' % iid)
        dl = it.get('deadline')
        if dl is not None:
            m = re.match(r'^(\d{4})-(\d{2})-(\d{2})', str(dl))
            if not m:
                errors.append('응모 deadline 형식 오류 %s: %r' % (iid, dl))
                continue
            try:
                d = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3))).date()
            except ValueError:
                errors.append('응모 deadline 날짜 오류 %s: %r' % (iid, dl))
                continue
            if d < today - timedelta(days=1):
                errors.append('마감이 지난 응모 항목이 남음 %s (%s)' % (iid, dl))
            elif d < today:
                warns.append('마감이 하루 지난 응모 항목 %s (%s)' % (iid, dl))
        elif not it.get('deadlineNote'):
            warns.append('마감 미확인 항목에 deadlineNote도 없음: %s' % iid)

        # 페이지가 항목을 하드코딩하지 않았는지(데이터만 바꿔도 화면이 따라오는지)
        title = str(it.get('title', ''))
        if title and (title in html or title in js):
            errors.append('응모 항목이 페이지 코드에 하드코딩됨: ' + title)

    blob = json.dumps(feed, ensure_ascii=False) + html + js
    for secret in ('010-7457-5252', '01074575252', '노형석', 'hshsnoh@gmail.com'):
        if secret in blob:
            errors.append('응모 탭에 개인정보가 들어감: ' + secret)


def check_events():
    """9번째 탭 공연·행사 — 배포 메타 포함, 데이터 분포, 사용자 노출 문구, 종료 숨김 코드 점검."""
    for f in ('events/index.html', 'events/events.css', 'events/events.js', 'events/events.json'):
        if not os.path.exists(os.path.join(ROOT, f)):
            errors.append('공연·행사 탭 필수 파일 없음: ' + f)
            return
    html = open(os.path.join(ROOT, 'events', 'index.html'), encoding='utf-8').read()
    js = open(os.path.join(ROOT, 'events', 'events.js'), encoding='utf-8').read()
    css = open(os.path.join(ROOT, 'events', 'events.css'), encoding='utf-8').read()
    data = json.load(open(os.path.join(ROOT, 'events', 'events.json'), encoding='utf-8'))
    # 배포 메타: 초안 표기(noindex·초안) 제거, canonical·OG·JSON-LD·GA4 연결
    if 'noindex' in html or '초안' in html:
        errors.append('events/index.html에 초안·noindex 표기가 남음')
    for need in ('rel="canonical"', 'property="og:title"', 'property="og:image"', 'application/ld+json',
                 'G-WZ8F4ZRRYD', 'gtag(', 'site.css?v=', 'footer.js?v='):
        if need not in html:
            errors.append('events/index.html 배포 메타·공통 자산 누락: ' + need)
    for need in ("href=\"../index.html\"", "href=\"../parking.html\"", "href=\"../fuel.html\"",
                 "href=\"../medical.html\"", "href=\"../benefits/\"", "href=\"../entries/\"",
                 'href="https://hshsnoh-sketch.github.io/edu-map/"', 'href="./index.html"',
                 'aria-current="page"', '<span class="mode-t">공연·행사</span>'):
        if need not in html:
            errors.append('events/index.html 9탭 링크·현재 탭 표시 누락: ' + need)
    # 다른 탭 페이지에도 9번째 탭이 있어야 한다.
    pages = [('index.html', 'href="./events/"'), ('parking.html', 'href="./events/"'),
             ('fuel.html', 'href="./events/"'), ('medical.html', 'href="./events/"'),
             ('benefits/index.html', 'href="../events/"'), ('entries/index.html', 'href="../events/"')]
    for rel, href in pages:
        ph = open(os.path.join(ROOT, rel), encoding='utf-8').read()
        if href not in ph or '<span class="mode-t">공연·행사</span>' not in ph:
            errors.append('공연·행사 탭 링크 누락: ' + rel)
    # 공용 모바일 가로 스크롤(≤900px) 스타일
    site_css = open(os.path.join(ROOT, 'site.css'), encoding='utf-8').read()
    for need in ('.modes-more', 'overflow-x: auto', '@media (max-width: 900px)'):
        if need not in site_css:
            errors.append('site.css 9탭 모바일 가로 스크롤 스타일 누락: ' + need)
    if 'repeat(8,' in site_css or 'repeat(8,' in css:
        errors.append('8탭 그리드 규칙이 남아 있음')
    # 데이터 분포: 전체 68 / 공연 27 · 전시 17 · 축제·행사 8(+아파트 8) · 체험 8 (2027-01-01: 12-31 종료 9건 정리 · 뮤지컬 넌 특별하단다·천안박물관 어반스케치 특별전·신방도서관 창의공간 전시·박물관 스탬프 투어·연극 미안해 아빠 추가)
    if not isinstance(data, list) or len(data) != 68:
        errors.append('events.json 항목 수가 68이 아님: %r' % (len(data) if isinstance(data, list) else type(data)))
    counts = Counter(x.get('category') for x in data)
    apt = [x for x in data if x.get('sub_category') == '아파트 행사']
    if counts.get('공연') != 27 or counts.get('전시') != 17 or counts.get('축제·행사') != 16 or counts.get('체험') != 8:
        errors.append('events.json 구분 분포 오류: %r' % dict(counts))
    if len(apt) != 8:
        errors.append('아파트 행사 수가 8이 아님: %d' % len(apt))
    for x in data:
        if x.get('sub_category') in ('강연', '북토크') and x.get('category') != '축제·행사':
            errors.append('강연·북토크가 축제·행사로 분류되지 않음: ' + str(x.get('id')))
    # 사용자 노출 문구: HTTP 200 같은 내부 검증 용어 제거, 아파트 관람료 '현장 확인'
    for name, blob in (('events/index.html', html), ('events/events.js', js)):
        for gone in ('HTTP 200', 'HTTP 403', '봇 차단'):
            if gone in blob:
                errors.append(f'{name}에 내부 검증 용어가 남음: {gone}')
    if '현장 확인' not in js or "아파트 행사' ? '현장 확인'" not in js:
        errors.append('아파트 행사 관람료 현장 확인 표기 누락')
    # 종료 행사 자동 숨김
    if "row.end_date >= TODAY" not in js or "timeZone: 'Asia/Seoul'" not in js:
        errors.append('종료 행사(end_date < 오늘) 기본 숨김 처리가 없음')
    # sitemap에 events 포함
    sm = open(os.path.join(ROOT, 'sitemap.xml'), encoding='utf-8').read()
    if 'https://hshsnoh-sketch.github.io/good---price---map/events/' not in sm:
        errors.append('sitemap.xml에 공연·행사 URL 없음')
    print(f"공연·행사 지도  {len(data)}건  (공연 {counts.get('공연', 0)} · 전시 {counts.get('전시', 0)} · "
          f"축제·행사 {counts.get('축제·행사', 0) - len(apt)} · 체험 {counts.get('체험', 0)} · 아파트 행사 {len(apt)})")


if __name__ == '__main__':
    sys.exit(main())
