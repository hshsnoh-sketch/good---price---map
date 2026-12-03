#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.0: 「맛있는 지도」 별점·리뷰수 수집 (카카오맵 + 구글 지도).

  python3 tools/fetch_ratings_v3.py kakao [--limit N]
  python3 tools/fetch_ratings_v3.py google [--limit N] [--top 200]

· 카카오: 지도 검색 API(search.map.kakao.com)로 업소명·주소 대조 후 리뷰수(reviewCount)를 받습니다.
  카카오 '평점'은 상세페이지가 차단(403)되어 가져오지 못합니다(지어내지 않음).
· 구글: `maps places`로 평점·리뷰수·영업상태를 받습니다. 우선순위 상위 N곳만(기본 200).
· 결과는 GP_WORK/tasty/ratings.json 에 이어서 저장(재실행 시 이어받기).
"""
import json, os, re, subprocess, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.environ.get('GP_WORK', os.path.abspath(os.path.join(ROOT, '..', 'gp-work')))
T = os.path.join(WORK, 'tasty')
CAND = os.path.join(T, 'candidates.json')
OUT = os.path.join(T, 'ratings.json')

PRIORITY = ['blue_ribbon', 'century', 'cheonan_matjip', 'cheonan_bbangso', 'asan_best', 'chakhan', 'mfds_grade', 'mfds_ansim']


def norm(s):
    return re.sub(r'[\s\.\,\-·\'"`()\[\]{}]', '', str(s or '')).lower()


def load():
    return json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {}


def save(d):
    json.dump(d, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)


def key(r):
    return norm(r['name']) + '@' + norm(r['addr'])


def kakao(query):
    url = ('https://search.map.kakao.com/mapsearch/map.daum?callback=&q='
           + urllib.parse.quote(query) + '&msFlag=A&sort=0')
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=15) as f:
        d = json.loads(f.read().decode('utf-8', 'replace'))
    return d.get('place') or []


def run_kakao(limit):
    rows = json.load(open(CAND, encoding='utf-8'))
    cache = load()
    todo = [r for r in rows if key(r) + '|kakao' not in cache and r['lat']]
    print('kakao todo', len(todo), flush=True)
    for i, r in enumerate(todo[:limit] if limit else todo):
        q = f"{r['name']} {r['city']} {r['dong'] or ''}".strip()
        try:
            pl = kakao(q)
        except Exception as e:
            cache[key(r) + '|kakao'] = {'error': str(e)[:80]}
            continue
        best = None
        for p in pl:
            nm = norm(p.get('name'))
            if not nm:
                continue
            if nm == norm(r['name']) or norm(r['name']) in nm or nm in norm(r['name']):
                addr = (p.get('new_address') or '') + ' ' + (p.get('address') or '')
                if r['dong'] and r['dong'] not in addr and r['city'] not in addr:
                    continue
                best = p
                break
        if best:
            cache[key(r) + '|kakao'] = {
                'reviewCount': best.get('reviewCount'), 'id': best.get('confirmid'),
                'name': best.get('name'), 'addr': best.get('new_address') or best.get('address'),
                'cat': best.get('last_cate_name') or '',
                'lat': best.get('lat'), 'lng': best.get('lon'),
            }
        else:
            cache[key(r) + '|kakao'] = {'none': True}
        if i % 25 == 0:
            save(cache)
            print(i, r['name'], flush=True)
        time.sleep(0.15)
    save(cache)
    got = sum(1 for k, v in cache.items() if k.endswith('|kakao') and v.get('reviewCount') is not None)
    print('kakao done. with reviewCount:', got)


def run_google(limit, top):
    rows = json.load(open(CAND, encoding='utf-8'))
    cache = load()

    def score(r):
        return min([PRIORITY.index(c) for c in r['certs']] + [len(PRIORITY)]) * 1000 - len(r['certs'])

    rows = sorted(rows, key=score)
    if top:
        rows = rows[:top]
    todo = [r for r in rows if key(r) + '|google' not in cache and r['lat']]
    print('google todo', len(todo), flush=True)
    for i, r in enumerate(todo[:limit] if limit else todo):
        q = f"{r['name']} {r['dong'] or ''} {r['city']} 충남"
        try:
            p = subprocess.run(['maps', 'places', q, '--limit', '1', '--country', 'KR'],
                               capture_output=True, text=True, timeout=60)
            d = json.loads(p.stdout)
            places = (d.get('data') or {}).get('places') or []
        except Exception as e:
            cache[key(r) + '|google'] = {'error': str(e)[:80]}
            continue
        pl = places[0] if places else None
        if pl and pl.get('latitude') and r['lat']:
            # 300m 이내일 때만 같은 업소로 인정
            import math
            la1, ln1, la2, ln2 = map(math.radians, (r['lat'], r['lng'], pl['latitude'], pl['longitude']))
            h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((ln2 - ln1) / 2) ** 2
            dist = 2 * 6371000 * math.asin(h ** .5)
            if dist > 300:
                pl = None
        cache[key(r) + '|google'] = ({
            'rating': pl.get('rating'), 'ratingCount': pl.get('rating_count'),
            'placeId': pl.get('place_id'), 'name': pl.get('name'),
            'businessStatus': pl.get('business_status'), 'priceLevel': pl.get('price_level'),
            'mapsUrl': pl.get('maps_url'),
        } if pl else {'none': True})
        if i % 10 == 0:
            save(cache)
            print(i, r['name'], flush=True)
        time.sleep(0.5)
    save(cache)
    got = sum(1 for k, v in cache.items() if k.endswith('|google') and v.get('rating') is not None)
    print('google done. with rating:', got)


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'kakao'
    lim = None
    top = 200
    for i, a in enumerate(sys.argv):
        if a == '--limit':
            lim = int(sys.argv[i + 1])
        if a == '--top':
            top = int(sys.argv[i + 1])
    if mode == 'kakao':
        run_kakao(lim)
    else:
        run_google(lim, top)
