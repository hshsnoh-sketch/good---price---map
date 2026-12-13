#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tasty.json 에 주말 4회차 웨이팅 실측(토·일 점심·저녁)을 반영한다.

- 점심 최대 = 1회차(토 점심)·3회차(일 점심) 중 큰 값, 저녁 최대 = 2회차(토 저녁)·4회차(일 저녁) 중 큰 값
- downloads/waiting-peak-records.json : 155곳 전수 실측(1·3회차 점심, 2·4회차 저녁)
- downloads/waiting-cheonan-asan.json : 캐치테이블 114 + 테이블링 41 매장 주소·좌표·업종·전화
- 좌표·도로명주소는 카카오 place/지오코딩으로 다시 검증한 값으로 덮어쓴다(추정 좌표 금지).
"""
import json, os, re, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DL = os.path.join(os.path.dirname(ROOT), 'downloads')
PEAK = json.load(open(os.path.join(DL, 'waiting-peak-records.json'), encoding='utf-8'))
PLAT = json.load(open(os.path.join(DL, 'waiting-cheonan-asan.json'), encoding='utf-8'))
TASTY_PATH = os.path.join(ROOT, 'data', 'tasty.json')
TASTY = json.load(open(TASTY_PATH, encoding='utf-8'))


def norm(s):
    s = re.sub(r'\s+', '', str(s))
    return re.sub(r'[()\[\]{}·.,\-\'"]', '', s)


def runval(shop, run):
    for h in shop['history']:
        if h.get('run') == run:
            return h.get('waiting')
    return None


REC = {}
for s in PLAT['catchtable']['shops']:
    REC[norm(s['name'])] = ('catchtable', s)
for s in PLAT['tabling']['waiting_shops']:
    REC[norm(s['name'])] = ('tabling', s)

# ── 검증값(카카오 place/지오코딩, 2026-12-12 조회) ─────────────────────────────
# name: (도로명주소, lat, lng, tel, dong, geo)
V = {
    '뉴욕스탠다드': ('천안시 동남구 중앙로 204-1', 36.8167310230098, 127.153461686559, '01034209174', '신부동', 'kakao-place'),
    '킨이로텐': ('천안시 서북구 불당21로 40', 36.811147000763995, 127.10321821845743, '0415227835', '불당동', 'kakao-place'),
    '정돈 갤러리아 천안점': ('천안시 서북구 공원로 227 (갤러리아센터시티 8층)', 36.800564020263, 127.104726252319, '', '불당동', 'geocode'),
    '미카도스시 천안불당점': ('천안시 서북구 불당23로 73-27', 36.82024447973336, 127.10940836484889, '0415678878', '불당동', 'kakao-place'),
    '미카도스시 아산풍기점': ('아산시 남부로 342-6', 36.7716386750045, 127.018373121014, '0415333330', '풍기동', 'kakao-place'),
    '도모도모': ('아산시 신정로 576-5', 36.7699084021792, 126.98081747242, '050714249595', '', 'kakao-place'),
    '고메스퀘어 천안불당점': ('천안시 서북구 불당25로 174', 36.81663651554587, 127.10833850565595, '0414144188', '불당동', 'kakao-place'),
    '미카도스시 아산탕정점': ('아산시 탕정면 탕정면로 54-3', 36.7984313403711, 127.063454883133, '0415413330', '탕정면', 'kakao-place'),
    '쇼쿠지 신부점': ('천안시 동남구 먹거리9길 7', 36.81761710778352, 127.15462570002268, '0416217999', '신부동', 'kakao-place'),
    '미카도스시 서천안IC점': ('천안시 동남구 광풍로 1685', 36.7689260962511, 127.142583482466, '0415654560', '', 'kakao-place'),
    '산카쿠 불당점': ('천안시 서북구 불당22대로 86', 36.81530299396455, 127.1082054994707, '050255535107', '불당동', 'kakao-place'),
    '장원갑칼국수 천안점': ('천안시 동남구 천안대로 502', 36.7930827163328, 127.165230435572, '01046849771', '구성동', 'kakao-place'),
    '장원갑칼국수 아산점': ('아산시 탕정면 이순신대로 743', 36.7942721010867, 127.083405306728, '050714425152', '탕정면', 'kakao-place'),
    '돼지네텃밭 천안청당점': ('천안시 동남구 청당5로 38', 36.7806577175732, 127.152751201958, '', '청당동', 'kakao-place'),
    '진원소우 천안백석점': ('천안시 서북구 한들1로 153', 36.8360950662309, 127.119601063913, '0415679291', '백석동', 'kakao-place'),
    '마음의평화': ('천안시 동남구 중앙로 206', 36.8168560862294, 127.153400182088, '', '신부동', 'geocode'),
    '푸주인 천안 신방점': ('천안시 동남구 서부대로 107', 36.7775969702634, 127.127608219571, '0415749944', '신방동', 'geocode'),
    'VIPS 천안점': ('천안시 서북구 공원로 196', 36.79826462825688, 127.10121429350062, '0415481997', '불당동', 'kakao-place'),
    '샤브20 아산온양점': ('아산시 남부로 246', 36.77049441878754, 127.00919034434467, '0415414920', '용화동', 'kakao-place'),
    '부산에뜬고등어 아산탕정점': ('아산시 탕정면 한들물빛6로 26', 36.7878480965527, 127.085886849308, '', '탕정면', 'geocode'),
    '돼지네텃밭': ('아산시 배방읍 동방로 180-2', 36.7785931151704, 127.094999049434, '', '배방읍', 'geocode'),
    '꽁당보리밥': ('아산시 배방읍 갈매길 159-39', 36.7672359372359, 127.074290451734, '', '배방읍', 'geocode'),
    '백년손님 서서갈비 모종점': ('아산시 모종샛들3길 29', 36.7809347156183, 127.023777261542, '', '모종동', 'geocode'),
    '녹돈집 천안직영점': ('천안시 동남구 청수5로 9', 36.7834507967846, 127.154438282498, '', '청당동', 'kakao-place'),
    '샤브20 천안두정점': ('천안시 서북구 동서대로 118', 36.8257969358592, 127.136191661263, '', '두정동', 'geocode'),
    '로지토라 불당점': ('천안시 서북구 불당30길 7-6', 36.8102123776498, 127.103415322136, '0414151485', '불당동', 'kakao-place'),
    '형님': ('천안시 서북구 노태산로 56', 36.8296158420593, 127.127653979984, '0415656969', '두정동', 'kakao-place'),
    '호르몬치치 천안신부점': ('천안시 동남구 먹거리10길 5', 36.81799587845377, 127.1543910978532, '050255535046', '신부동', 'kakao-place'),
    '동읍리 모종점': ('아산시 모종샛들3길 31', 36.7811617217731, 127.023701491018, '0415458885', '모종동', 'geocode'),
    '진원소우 천안청당점': ('천안시 동남구 청수14로 102', 36.7855221688795, 127.157409015221, '0415583732', '청당동', 'kakao-place'),
    '휘도': ('천안시 서북구 불당32길 25', 36.8089212098834, 127.105225564097, '', '불당동', 'geocode'),
    '동읍리 천안두정점': ('천안시 서북구 천안대로 980-17', 36.83054, 127.15432, '', '두정동', 'kakao-place'),
    '늘보부엌': ('천안시 동남구 먹거리2길 5', 36.8176614306492, 127.153800897702, '0415531217', '신부동', 'kakao-place'),
    '우람낙지': ('천안시 서북구 오성로 92', 36.83011852447799, 127.13747441113699, '01084117078', '성정동', 'kakao-place'),
    '한양고깃집 아산모종점': ('아산시 모종샛들2길 20', 36.78078296665289, 127.02466769375125, '0414272022', '모종동', 'kakao-place'),
    '천안대하구이 두정동 제철이네포차': ('천안시 서북구 원두정8길 32', 36.8323913947194, 127.136843212102, '05079907286', '두정동', 'geocode'),
    'TSG통삼국 성성본점': ('천안시 서북구 성성8로 2-40', 36.8401956, 127.1290895, '0415610392', '성성동', 'kakao-place'),
    '꼭이집 불당동점': ('천안시 서북구 검은들3길 9', 36.81104333622652, 127.1102862117602, '050714771254', '불당동', 'kakao-place'),
    '바르미 심비디움 천안아산점': ('천안시 동남구 만남로 43 (신세계백화점)', 36.8202926, 127.1567545, '0507131655', '신부동', 'kakao-place'),
    '하노이키친1817': ('천안시 서북구 불당3길 17', 36.8027721, 127.10829319999999, '0416211817', '불당동', 'kakao-place'),
    '정통집 천안신부점': ('천안시 동남구 먹거리3길 16', 36.8174585, 127.15497370000001, '050714198993', '신부동', 'kakao-place'),
    '운동장감자탕': ('천안시 서북구 백석로 18', 36.8224957, 127.11389380000001, '0415535242', '백석동', 'kakao-place'),
    '통삼국 본점': ('천안시 서북구 불당9길 30', 36.802875, 127.10956, '0415680392', '불당동', 'kakao-place'),
    '육화미 탕정역점': ('아산시 탕정면 한들물빛5로 17', 36.787130413407404, 127.08518449614714, '0414248053', '탕정면', 'kakao-place'),
    '달빛에구운고등어 천안구성점': ('천안시 동남구 천안대로 500', 36.7924435676232, 127.165417291674, '0415553392', '구성동', 'kakao-place'),
    '육화미 두정점': ('천안시 서북구 두정로 179', 36.8339523855799, 127.136996993192, '0419038053', '두정동', 'kakao-place'),
    '갓잇 아산탕정점': ('아산시 탕정면 매곡한들10길 24', 36.7846866076994, 127.081296601563, '07088778450', '탕정면', 'kakao-place'),
    # ── 3·4회차(일 점심·저녁)에서 3팀 이상으로 새로 확인된 매장 ──
    '원하이': ('아산시 탕정면 매곡한들7길 20', 36.781702636677, 127.08314858954346, '07040486886', '탕정면', 'kakao-place'),
    '콤폰': ('천안시 서북구 불당22대로 86', 36.8154373091406, 127.10815077203593, '', '불당동', 'kakao-place'),
    '방가삼대 얼큰한 뼈해장국 본점': ('아산시 탕정면 삼성로 520-9', 36.8253898, 127.0910245, '0415348223', '탕정면', 'platform-geocode'),
    '꽃피는화덕피자D485아산배방점': ('아산시 배방읍 월천8길 9-11', 36.7706600525088, 127.074066152263, '0415464850', '배방읍', 'kakao-place'),
    '호주에서온회전초밥': ('천안시 서북구 두정로 229', 36.833682640191086, 127.14262846819227, '', '두정동', 'kakao-place'),
    '미카도스시 천안쌍용점': ('천안시 서북구 월봉로 79', 36.79786182693275, 127.11785301765438, '0415788878', '쌍용동', 'kakao-place'),
    '서가장인곱창 본점': ('천안시 동남구 터미널9길 12', 36.8229193955872, 127.153804694041, '0415225595', '신부동', 'kakao-place'),
    'TSG통삼국 신불당점': ('천안시 서북구 불당32길 3-9', 36.8087681, 127.1051745, '', '불당동', 'platform-geocode'),
    '도온돈 본점': ('천안시 서북구 오성로 3', 36.8306618201499, 127.127847403046, '0414170576', '성정동', 'kakao-place'),
}

# 업종(플랫폼 표기) → tasty.json 의 5분류
CAT = {
    '중식': '중식·일식', '일식': '중식·일식', '스시,초밥': '중식·일식', '라멘': '중식·일식',
    '돈가스': '중식·일식', '야키토리': '중식·일식',
    '이자카야': '주점·기타', '요리주점': '주점·기타', '기타': '주점·기타',
    '피자': '양식·분식', '이탈리아음식': '양식·분식', '스테이크': '양식·분식',
    '양식': '양식·분식', '아시아식': '양식·분식', '브런치': '양식·분식', '뷔페': '양식·분식',
    '한식': '한식', '육류': '한식', '육류,고기요리': '한식', '돼지고기구이': '한식',
    '소고기구이': '한식', '국수': '한식', '국수,냉면': '한식', '냉면': '한식',
    '찌개': '한식', '해물탕': '한식', '해물(탕/찜/볶음)': '한식', '해물,생선요리': '한식',
    '샤브샤브': '한식', '한정식': '한식', '회,사시미': '한식', '곱창,막창': '한식',
    '카페': '카페·베이커리', '베이커리': '카페·베이커리', '카페&베이커리': '카페·베이커리',
    '디저트': '카페·베이커리',
}
CAT_FIX = {'VIPS 천안점': '양식·분식', '마음의평화': '한식'}

def _maxvals(vals):
    got = [v for v in vals if v is not None]
    return max(got) if got else None


def lmax_of(s):
    return _maxvals([runval(s, 1), runval(s, 3)]) or 0


def dmax_of(s):
    return _maxvals([runval(s, 2), runval(s, 4)]) or 0


lunch_shops = [s for s in PEAK['shops'] if lmax_of(s) >= 3]
dinner_shops = [s for s in PEAK['shops'] if dmax_of(s) >= 3]
targets = {}
for s in lunch_shops + dinner_shops:
    targets[s['name']] = s
assert len(targets) == 64, len(targets)

LUNCH_WIN = '토 12:37~12:52 · 일 12:33~12:39'
DINNER_WIN = '토 18:36~18:41 · 일 18:33~18:37'

rs = TASTY['restaurants']
by_name = {}
for r in rs:
    by_name.setdefault(norm(r['name']), []).append(r)
used_ids = {r['id'] for r in rs}
next_id = max(int(x[1:]) for x in used_ids) + 1

added, merged = [], []
for name, shop in targets.items():
    pf, rec = REC[norm(name)]
    lmax = _maxvals([runval(shop, 1), runval(shop, 3)])
    dmax = _maxvals([runval(shop, 2), runval(shop, 4)])
    waiting = {
        'lunch_max': lmax,
        'dinner_max': dmax,
        'platform': pf,
        'url': rec.get('url') or '',
        'note': ('점심 3팀 이상 없음' if (lmax or 0) < 3 else '') or
                ('저녁 3팀 이상 없음' if (dmax or 0) < 3 else ''),
        'lunch_at': LUNCH_WIN if lmax else '',
        'dinner_at': DINNER_WIN if dmax else '',
        'unit': '팀',
        'observed_day': '2026-12-12(토)·12-13(일)',
        'runs': {
            'lunch': {'1': runval(shop, 1), '3': runval(shop, 3)},
            'dinner': {'2': runval(shop, 2), '4': runval(shop, 4)},
        },
    }
    hit = by_name.get(norm(name))
    if hit:
        r = hit[0]
        r['waiting'] = waiting
        merged.append(r['name'])
        continue
    road, lat, lng, tel, dong, geo = V[name]
    city = '아산시' if road.startswith('아산시') else '천안시'
    gu = ''
    m = re.match(r'천안시 (동남구|서북구) ', road)
    if m:
        gu = m.group(1)
    addr = road + (f' ({dong})' if dong and '(' not in road else '')
    cat = CAT_FIX.get(name) or CAT.get(rec.get('category') or '', '한식')
    item = {
        'id': f'r{next_id}',
        'name': name,
        'city': city,
        'gu': gu,
        'dong': dong,
        'addr': addr,
        'tel': tel,
        'menu': '',
        'cat': cat,
        'lat': round(lat, 6),
        'lng': round(lng, 6),
        'geo': geo,
        'certs': ['waiting'],
        'certDetail': [],
        'discount': [],
        'reason': ['주말(토·일) 점심·저녁 피크타임 웨이팅 3팀 이상 실측 확인'],
        'stars': None,
        'starsCount': None,
        'kakaoReviews': None,
        'kakaoId': None,
        'closed': False,
        'waiting': waiting,
    }
    rs.append(item)
    by_name.setdefault(norm(name), []).append(item)
    added.append(name)
    next_id += 1

for r in rs:
    if r.get('waiting'):
        r['reason'] = [x.replace('주말 피크타임(토 점심·저녁)', '주말(토·일) 점심·저녁 피크타임') for x in (r.get('reason') or [])]

# ── meta 갱신 ────────────────────────────────────────────────────────────────
m = TASTY['meta']
c = m['counts']
c['total'] = len(rs)
c['cheonan'] = sum(1 for r in rs if r['city'] == '천안시')
c['asan'] = sum(1 for r in rs if r['city'] == '아산시')
c['coord'] = sum(1 for r in rs if r.get('lat') is not None)
c['menu'] = sum(1 for r in rs if r.get('menu'))
c['tel'] = sum(1 for r in rs if r.get('tel'))
c['waitingTotal'] = len(targets)
c['waitingLunch'] = len(lunch_shops)
c['waitingDinner'] = len(dinner_shops)
c['waitingAdded'] = len(added)
m['built'] = '2026-12-13'
m['waiting'] = {
    'title': '주말 피크타임 웨이팅(원격 줄서기) 실측',
    'criteria': '주말(토·일) 점심·저녁 피크타임에 실제 대기 3팀 이상 발생한 매장',
    'method': '캐치테이블·테이블링 천안·아산 웨이팅 매장 155곳(캐치테이블 114 · 테이블링 41)을 2026-12-12(토)·13(일) 점심 12:30 · 저녁 18:30에 4회 전수 조회해 시간대별 최대 대기 팀 수를 기록',
    'runs': [
        {'run': 1, 'label': '2026-12-12(토) 점심', 'observed': '12:37~12:52', 'shops': 155, 'failed': 0},
        {'run': 2, 'label': '2026-12-12(토) 저녁', 'observed': '18:36~18:41', 'shops': 155, 'failed': 0},
        {'run': 3, 'label': '2026-12-13(일) 점심', 'observed': '12:33~12:39', 'shops': 155, 'failed': 0},
        {'run': 4, 'label': '2026-12-13(일) 저녁', 'observed': '18:33~18:37', 'shops': 155, 'failed': 0},
    ],
    'unit': '팀',
    'update': '주말(토·일) 실측 데이터를 누적해 매월 1일 정기 업데이트',
    'sources': [
        {'name': '캐치테이블 웹앱 — 천안/아산 웨이팅 매장 카드의 현재 대기 팀 수', 'url': 'https://app.catchtable.co.kr/ct/map/search-map?location=CAT044001&locationLabel=%EC%B2%9C%EC%95%88%2F%EC%95%84%EC%82%B0&serviceType=WAITING'},
        {'name': '테이블링 매장 API — waitingCount·원격줄서기 상태', 'url': 'https://www.tabling.co.kr/'},
        {'name': '카카오맵 장소·주소 검색 — 신규 매장 좌표·도로명주소 재확인', 'url': 'https://map.kakao.com/'},
    ],
}
m.setdefault('sources', [])

json.dump(TASTY, open(TASTY_PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

print('총', len(rs), '곳 / 천안', c['cheonan'], '· 아산', c['asan'])
print('기존 매장에 웨이팅 추가', len(merged), merged)
print('신규 추가', len(added))
print('점심 3팀+', len(lunch_shops), '/ 저녁 3팀+', len(dinner_shops))
