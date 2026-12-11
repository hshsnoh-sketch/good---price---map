#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""맛집 탭 2026-12-11 갱신 — 블루리본서베이 2026 수록분 + TV·유튜브 2025~2026 방영분.

  python3 tools/build_tasty_2026_update.py resolve   # 카카오/구글에서 주소·좌표·별점·리뷰 수집
  python3 tools/build_tasty_2026_update.py apply     # data/tasty.json 에 병합
  python3 tools/build_tasty_2026_update.py check     # 병합 결과 요약

근거
 · 블루리본서베이 2026: bluer.co.kr 2026년판 선정 표기(직접 확인분) + 2026년 5월 이후
   방문기·매장 안내로 '블루리본 2026'이 확인된 곳.
 · TV: 방송사 보도자료·방송정보·기사로 회차·방영일을 확인하고, 카카오맵으로 현재
   영업·도로명주소·좌표를 대조한 곳만.
"""
import json, os, re, subprocess, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data', 'tasty.json')
CACHE = os.path.join(ROOT, '..', 'gp-work', 'tasty', 'update2026-resolve.json')

# ── 추가/보강 대상 ────────────────────────────────────────────────
# kind: 'blue' | 'tv' | 'merge_tv'(기존 행에 TV 인증 보강)
ROWS = [
    # ── 블루리본서베이: 전국의 맛집 2026 ─────────────────────────
    dict(kind='blue', q='생생이두부보쌈 천안', name='생생이두부보쌈', city='천안시',
         menu='모둠두부정식, 순두부정식', cat='한식', when='2026',
         reason='블루리본서베이: 전국의 맛집 2026 선정 (bluer.co.kr 2026년판 선정 표기 확인)'),
    dict(kind='blue', q='냉삼맨션 천안', name='냉삼맨션', city='천안시',
         menu='냉삼, 생삼겹살', cat='한식', when='2026', new=True,
         reason='블루리본서베이: 전국의 맛집 2026 신규 선정 (bluer.co.kr 신규 표기 확인)'),
    dict(kind='blue', q='용곡눈꽃한우 천안', name='용곡눈꽃한우', city='천안시',
         menu='눈꽃한우, 한우구이', cat='한식', when='2026', new=True,
         reason='블루리본서베이: 전국의 맛집 2026 신규 선정 (bluer.co.kr 신규 표기 확인)'),
    dict(kind='blue', q='소나무집 아산 충무로', name='소나무집', city='아산시',
         menu='소나무정식, 한정식', cat='한식', when='2026',
         reason='블루리본서베이: 전국의 맛집 2026 선정 (2025·2026 2년 연속)'),
    dict(kind='blue', q='온기 아산 충무로', name='온기', city='아산시',
         menu='파스타, 뇨끼, 김치필라프', cat='양식·분식', when='2026',
         reason='블루리본서베이: 전국의 맛집 2026 선정'),
    dict(kind='blue', q='염치정육점식당 아산', name='염치정육점식당', city='아산시',
         menu='한우 생등심, 육회, 육개장', cat='한식', when='2026',
         reason='블루리본서베이: 전국의 맛집 2026 선정'),
    dict(kind='blue', q='대황하 아산', name='대황하', city='아산시',
         menu='중식 한상차림, 수비드 동파육', cat='중식·일식', when='2026',
         reason='블루리본서베이: 전국의 맛집 2026 선정 (2025·2026 2년 연속)'),
    # ── TV·유튜브 (2025~2026 방영) ───────────────────────────────
    dict(kind='tv', q='오미영 피자 천안', name='오미영피자', city='천안시',
         menu='수제 호두도우 피자', cat='양식·분식',
         tv='SBS 생활의 달인 1053회 (2026-11-02) 「전국에서 가장 핫한 천안 피자 달인」'),
    dict(kind='tv', q='상야식당 천안 성환', name='상야식당', city='천안시',
         menu='오므라이스, 오므라이스&함바그', cat='중식·일식',
         tv='SBS 생활의 달인 975회 (2025-03-24) 「일본 오므라이스 달인」'),
    dict(kind='tv', q='한결가치칼국수 천안', name='한결가치칼국수 본점', city='천안시',
         menu='닭칼국수, 수육', cat='한식',
         tv='KBS2 2TV 생생정보 (2025-12-19)'),
    dict(kind='tv', q='궁서체 천안 업성', name='궁서체 천안본점', city='천안시',
         menu='굴림만두 전골', cat='한식',
         tv='SBS 생방송 투데이 (2026-01-19) 「맛있는 퇴근 - 오늘은 굴림만두 전골 편」'),
    dict(kind='tv', q='오리마루 천안', name='오리마루', city='천안시',
         menu='오리 보양식', cat='한식',
         tv='SBS 생방송 투데이 (2026-07-13) 「투데이 ISSUE - 더위 식히는 여름 보양식 오리 편」'),
    dict(kind='tv', q='김평화의한우마을 천안 성환', name='김평화의한우마을', city='천안시',
         menu='한우 정육식당', cat='한식',
         tv='KBS2 2TV 생생정보 (2025-11-07)'),
    dict(kind='tv', q='왕꼬막나라 천안 목천', name='왕꼬막나라', city='천안시',
         menu='피조개 정식, 꼬막', cat='한식',
         tv='SBS 생방송 투데이 (2025-05-05) 「막 퍼주는 집, 얼만데요? - 12첩 피조개 정식 편」'),
    dict(kind='tv', q='병천순대빵 천안', name='병천순대빵', city='천안시',
         menu='순대빵, 디저트', cat='카페·베이커리',
         tv='KBS2 2TV 생생정보 (2026-08-14) 「눈과 입이 즐거운 반전 디저트 편」'),
    dict(kind='tv', q='첫번째집 천안 성환 순대', name='첫번째국밥집(성환 순대)', city='천안시',
         menu='순대국밥, 순대', cat='한식',
         tv='KBS1 동네 한 바퀴 (2025-04-12)'),
    dict(kind='tv', q='포니벨라 천안', name='포니벨라', city='천안시',
         menu='카페 디저트', cat='카페·베이커리',
         tv='SBS 생방송 투데이 (2025-12-12) 「카페IN - 미리 크리스마스 카페 편」'),
    dict(kind='tv', q='오늘도풍년 아산 음봉', name='오늘도풍년 천안아산점', city='아산시',
         menu='한식 백반', cat='한식', kakao_pick='오늘도풍년 천안아산점',
         tv='KBS2 2TV 생생정보 (2026-09-04)'),
    dict(kind='tv', q='은행나무길 국수집 아산 염치', name='은행나무길 국수집', city='아산시',
         menu='국수', cat='한식',
         tv='KBS2 2TV 생생정보 (2025-11-12)'),
    dict(kind='tv', q='또바기수구레 아산 배방', name='또바기수구레', city='아산시',
         menu='수구레국밥, 수구레무침', cat='한식',
         tv='KBS2 2TV 생생정보 (2025-05-11)'),
    dict(kind='tv', q='상전 아산 송악 외암', name='외암파전상전', city='아산시',
         menu='파전, 빈대떡', cat='한식',
         tv='SBS 모닝와이드 (2025-09-11) 「파전 뒤집기 달인」'),
    dict(kind='tv', q='바른찜갈비 아산', name='바른찜갈비', city='아산시',
         menu='찜갈비', cat='한식',
         tv='KBS2 2TV 생생정보 (2025-02-19)'),
    dict(kind='tv', q='백가네 진 코다리 아산 둔포', name='백가네진코다리', city='아산시',
         menu='코다리찜, 코다리 요리', cat='한식',
         tv='KBS2 2TV 생생정보 (2025-07-22)'),
    dict(kind='tv', q='아산짚불장어 아산', name='아산짚불장어', city='아산시',
         menu='짚불장어', cat='한식',
         tv='KBS2 2TV 생생정보 (2025-03-14) 「한 우물 전성시대」'),
    dict(kind='tv', q='장금이꽃게장 아산', name='장금이꽃게장 아산풍기1000호점', city='아산시',
         menu='꽃게장, 게요리', cat='한식',
         tv='KBS2 2TV 생생정보 (2026-08-14)'),
    # ── 기존 행 보강(이미 635곳에 있음) ──────────────────────────
    dict(kind='merge_tv', match='부흥만두',
         tv='KBS2 2TV 생생정보 (2026-02-25) 「대박신화 어느 날 - 하루 120판 완판! 천안 명물 만두 편」'),
    dict(kind='merge_tv', match='고운육회방앗간',
         tv='KBS2 2TV 생생정보 (2025-06-26)'),
]


def norm(s):
    return re.sub(r'[\s\.\,\-·\'"`()\[\]{}]', '', str(s or '')).lower()


def kakao(q):
    url = ('https://search.map.kakao.com/mapsearch/map.daum?callback=&q='
           + urllib.parse.quote(q) + '&msFlag=A&sort=0')
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=15) as f:
        return json.loads(f.read().decode('utf-8', 'replace')).get('place') or []


def google(q):
    try:
        p = subprocess.run(['maps', 'places', q, '--limit', '3', '--country', 'KR'],
                           capture_output=True, text=True, timeout=60)
        cands = ((json.loads(p.stdout).get('data') or {}).get('places') or [])
        for c in cands:
            if 'Google' in str(c.get('source')):
                return c
        return cands[0] if cands else None
    except Exception:
        return None


def load_cache():
    return json.load(open(CACHE, encoding='utf-8')) if os.path.exists(CACHE) else {}


def save_cache(d):
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    json.dump(d, open(CACHE, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)


def dong_of(p):
    for field in ('address', 'new_address'):
        a = p.get(field) or ''
        m = re.search(r'([가-힣]+(?:읍|면|[동리가]))\s', a + ' ')
        if m:
            return m.group(1)
    return ''


def resolve():
    cache = load_cache()
    for r in ROWS:
        if r['kind'] == 'merge_tv':
            continue
        key = r['name']
        if key in cache:
            continue
        try:
            pl = kakao(r['q'])
        except Exception as e:
            cache[key] = {'error': str(e)[:80]}
            continue
        best = None
        want = norm(re.sub(r'\([^)]*\)', '', r['name']))
        pick = norm(r.get('kakao_pick') or '')
        for p in pl:
            have = norm(p.get('name'))
            if pick and have == pick:
                best = p
                break
            if have and (have == want or want in have or have in want):
                best = p
                break
        if not best:
            cache[key] = {'none': True, 'cands': [p.get('name') for p in pl[:3]]}
            print('! 미확인', r['name'], [p.get('name') for p in pl[:3]], flush=True)
            continue
        g = google(f"{r['name']} {dong_of(best)} {r['city']} 충남")
        rec = {
            'kakao_name': best.get('name'),
            'new_address': best.get('new_address') or best.get('address'),
            'jibun': best.get('address') or '',
            'lat': best.get('lat'), 'lng': best.get('lon'),
            'tel': best.get('tel') or '',
            'cat': best.get('last_cate_name') or '',
            'kakaoReviews': best.get('reviewCount'),
            'kakaoId': best.get('confirmid'),
            'dong': dong_of(best),
            'google': {'rating': (g or {}).get('rating'),
                       'rating_count': (g or {}).get('rating_count'),
                       'business_status': (g or {}).get('business_status'),
                       'name': (g or {}).get('name')},
        }
        cache[key] = rec
        print('·', r['name'], '→', rec['new_address'], rec['dong'], rec['tel'], rec['kakaoReviews'],
              rec['google']['rating'], rec['google']['rating_count'], flush=True)
        save_cache(cache)
        time.sleep(0.3)
    save_cache(cache)
    print('resolve done', len(cache))




# ── 병합 ────────────────────────────────────────────────────────
def norm_name(s):
    return norm(re.sub(r'\([^)]*\)', '', str(s or '')))


def addr_short(new_address, city, dong):
    a = str(new_address or '').strip()
    a = re.sub(r'^충청남도\s*', '', a)
    a = re.sub(r'^충남\s*', '', a)
    if dong and dong not in a:
        a = f"{a} ({dong})"
    return a


def gu_of(addr, city):
    if city != '천안시':
        return ''
    m = re.search(r'(서북구|동남구)', addr)
    return m.group(1) if m else ''


def apply_changes():
    data = json.load(open(DATA, encoding='utf-8'))
    rs = data['restaurants']
    cache = load_cache()
    by_name = {}
    for r in rs:
        by_name.setdefault(norm_name(r['name']), []).append(r)
    next_id = max(int(re.sub(r'\D', '', r['id']) or 0) for r in rs) + 1
    added, merged = [], []

    for row in ROWS:
        if row['kind'] == 'merge_tv':
            hits = by_name.get(norm_name(row['match'])) or []
            if not hits:
                print('! 병합 실패(기존 없음)', row['match'])
                continue
            r = hits[0]
            reason = '📺 ' + row['tv'] + ' 방영'
            if reason not in r['reason']:
                r['reason'].insert(0, reason)
            if 'tv' not in r['certs']:
                r['certs'].append('tv')
                r['certDetail'].append({'code': 'tv', 'grade': '', 'date': ''})
            merged.append((r['name'], reason))
            continue

        rec = cache.get(row['name']) or {}
        if not rec or rec.get('none') or rec.get('error'):
            print('! 좌표 미확보로 건너뜀', row['name'], rec)
            continue

        addr = addr_short(rec['new_address'], row['city'], rec.get('dong'))
        cert = 'blue_ribbon' if row['kind'] == 'blue' else 'tv'
        if row['kind'] == 'blue':
            reason = row['reason']
            detail = {'code': 'blue_ribbon', 'grade': '', 'date': '2026-05'}
            geo = 'kakao-place'
        else:
            reason = '📺 ' + row['tv'] + ' 방영'
            detail = {'code': 'tv', 'grade': '', 'date': ''}
            geo = 'tv-verified'

        hits = by_name.get(norm_name(row['name'])) or []
        if hits:
            r = hits[0]
            changed = False
            if reason not in r['reason']:
                if row['kind'] == 'tv':
                    r['reason'].insert(0, reason)
                else:
                    r['reason'].append(reason)
                changed = True
            if cert not in r['certs']:
                r['certs'].append(cert)
                r['certDetail'].append(detail)
                changed = True
            for k, v in (('menu', row['menu']), ('tel', rec.get('tel')),
                         ('kakaoReviews', rec.get('kakaoReviews')),
                         ('kakaoId', rec.get('kakaoId'))):
                if not r.get(k) and v:
                    r[k] = v
                    changed = True
            if r.get('stars') is None and (rec.get('google') or {}).get('rating'):
                r['stars'] = rec['google']['rating']
                r['starsCount'] = rec['google'].get('rating_count')
                changed = True
            if changed:
                merged.append((r['name'], reason))
            continue

        g = rec.get('google') or {}
        entry = {
            'id': f'r{next_id}',
            'name': row['name'],
            'city': row['city'],
            'gu': gu_of(addr, row['city']),
            'dong': rec.get('dong') or '',
            'addr': addr,
            'tel': rec.get('tel') or '',
            'menu': row['menu'],
            'cat': row['cat'],
            'lat': rec['lat'],
            'lng': rec['lng'],
            'geo': geo,
            'certs': [cert],
            'certDetail': [detail],
            'discount': [],
            'reason': [reason],
            'stars': g.get('rating'),
            'starsCount': g.get('rating_count'),
            'kakaoReviews': rec.get('kakaoReviews'),
            'kakaoId': rec.get('kakaoId'),
            'closed': False,
        }
        rs.append(entry)
        by_name.setdefault(norm_name(entry['name']), []).append(entry)
        added.append((entry['id'], entry['name'], entry['addr'], reason))
        next_id += 1

    meta = data['meta']
    meta['built'] = '2026-12-11'
    meta['counts'] = {
        'total': len(rs),
        'cheonan': sum(1 for r in rs if r['city'] == '천안시'),
        'asan': sum(1 for r in rs if r['city'] == '아산시'),
        'cheonanMatjip': sum(1 for r in rs if 'cheonan_matjip' in r['certs']),
        'cheonanBbangso': sum(1 for r in rs if 'cheonan_bbangso' in r['certs']),
        'asanBest': sum(1 for r in rs if 'asan_best' in r['certs']),
        'mfdsVeryGood': meta['counts'].get('mfdsVeryGood', 227),
        'mfdsGood': meta['counts'].get('mfdsGood', 33),
        'mfdsAnslim': meta['counts'].get('mfdsAnslim', 35),
        'blueRibbon': sum(1 for r in rs if 'blue_ribbon' in r['certs']),
        'century': sum(1 for r in rs if 'century' in r['certs']),
        'chakhan': sum(1 for r in rs if 'chakhan' in r['certs']),
        'tv': sum(1 for r in rs if 'tv' in r['certs']),
        'onnuri': sum(1 for r in rs if 'onnuri' in (r.get('discount') or [])),
        'discount': sum(1 for r in rs if (r.get('discount') or [])),
        'menu': sum(1 for r in rs if r.get('menu')),
        'tel': sum(1 for r in rs if r.get('tel')),
        'stars': sum(1 for r in rs if r.get('stars') is not None),
        'kakao': sum(1 for r in rs if r.get('kakaoReviews') is not None),
        'coord': sum(1 for r in rs if r.get('lat') is not None),
    }

    # 출처·설명 최신화
    src = meta['sources']
    for s in src:
        if '블루리본' in s['name']:
            s['name'] = '블루리본 서베이 「전국의 맛집 2026」 수록 맛집'
            s['url'] = 'https://www.bluer.co.kr/products/53'
            s['asOf'] = '2026-05-22'
        if 'TV·유튜브' in s['name']:
            s['name'] = ('TV·유튜브 방영 사실 확인 (SBS 생활의 달인·생방송 투데이·모닝와이드, TV조선 식객 허영만의 백반기행, '
                         'KBS2 2TV 생생정보, MBN 전현무계획, KBS1 동네 한 바퀴, 유튜브 성시경의 먹을텐데·'
                         '풍자 또간집·님아 그 시장을 가오)')
            s['asOf'] = '2026-12-11'
    if not any('맛피디' in s['name'] for s in src):
        src.append({
            'name': 'TV 방송 출연 맛집 집계 (맛피디 충남·천안·아산)',
            'url': 'https://matpd.antlog.kr/chungnam/',
            'asOf': '2026-12-11',
        })

    notes = meta['notes']
    notes = [n for n in notes if not n.startswith('📺 TV·유튜브')]
    notes = [n.replace('블루리본 2025 서부내륙권', '블루리본 2025 서부내륙권') for n in notes]
    notes.append('📺 TV·유튜브 표시는 방송·유튜브에서 소개된 사실이 확인된 곳만입니다. 프로그램·회차·방영일은 방송사 '
                 '공식 방송정보와 보도로, 현재 영업 여부·도로명주소·좌표는 카카오맵으로 2026-12-11 다시 확인했습니다. '
                 '2025~2026년 방영분 가운데 폐업했거나 상호·주소를 확정하지 못한 곳은 넣지 않았습니다.')
    notes.append('블루리본 표시는 「블루리본서베이: 전국의 맛집 2026」 수록분입니다. 2026년판은 2026-05-15 발행이며, '
                 'bluer.co.kr의 2026년판 선정 표기로 직접 확인한 곳과 2026년 5월 이후 방문기·매장 안내로 선정이 확인된 '
                 '곳을 실었습니다. 2025년 서부내륙권 선정 8곳은 선정 연도를 그대로 표시합니다.')
    meta['notes'] = notes

    json.dump(data, open(DATA, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'추가 {len(added)}곳 / 보강 {len(merged)}곳 / 총 {len(rs)}곳')
    for a in added:
        print('  +', *a)
    for m in merged:
        print('  ~', m[0], '|', m[1][:60])


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'resolve'
    if cmd == 'resolve':
        resolve()
    elif cmd == 'apply':
        apply_changes()
