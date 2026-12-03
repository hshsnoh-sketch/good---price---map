#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.0: 「🍽️ 맛있는 지도」 데이터셋(data/tasty.json)을 실제 공개자료로 만듭니다.

  python3 tools/build_v3.py

입력(모두 공개 자료, 가짜 데이터 없음)
  GP_WORK/tasty/cn_mat*.html        천안시 공식 '천안맛집'(음식점) + '천안빵소(所)'(베이커리)
                                    (gongyoo.cheonan.go.kr 문화관광) — 업소명·주소·연락처·대표메뉴
  GP_WORK/tasty/cn_best_only.zip    행정안전부 「모범음식점정보」 충남 파일 (2025-11-27)
  GP_WORK/tasty/mfds_grade_old.xlsx 식약처 「음식점 위생등급 지정현황」 (2026-02-20, 매우우수/우수/좋음)
  GP_WORK/tasty/mfds_grade2.xlsx    식약처 「식품안심업소 지정현황」 (2026-08-24, 등급 통합 '적합')
  GP_WORK/tasty/bluer_100.csv       블루리본 서베이 「2025 서부내륙권 맛집 100선」 중 충남 천안 8곳
  good-price-map/data/stores.json   v2.2 (착한가격·온누리·백년가게) — 할인 교차 매칭
  GP_WORK/sangga/…충남_202609.csv   소상공인 상가(상권)정보 — 도로명주소·건물 좌표
  GP_WORK/tasty/cn_best.zip:식품_일반음식점.csv  지방행정 인허가(일반음식점) — 전화번호 보강

출력
  data/tasty.json        { meta, restaurants[], sources[] }
  tools/v3_report.json   소스별 건수·좌표 매칭률 (검증·보고용)
"""
import csv, glob, io, json, math, os, re, sys, collections, unicodedata, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.environ.get('GP_WORK', os.path.abspath(os.path.join(ROOT, '..', 'gp-work')))
T = os.path.join(WORK, 'tasty')
SANGGA = os.path.join(WORK, 'sangga', '소상공인시장진흥공단_상가(상권)정보_충남_202609.csv')
STORES = os.path.join(ROOT, 'data', 'stores.json')
OUT = os.path.join(ROOT, 'data', 'tasty.json')
REPORT = os.path.join(ROOT, 'tools', 'v3_report.json')
TVPICKS = os.path.join(ROOT, 'tools', 'tv_picks.json')

CORP = re.compile(r'주식회사|\(주\)|㈜|\(유\)|유한회사|\(사\)')
DOT = re.compile(r'[\s\.\,\-·\'"`※★☆\[\]\(\)\{\}/~!@#$%^&*_+=|\\:;<>?]')


def norm_name(s):
    s = CORP.sub('', s or '')
    s = re.sub(r'\[[^\]]*\]', '', s)
    return DOT.sub('', s).lower()


def aliases(s):
    out = set()
    for m in re.findall(r'[\(\[]([^\)\]]+)[\)\]]', s or ''):
        a = DOT.sub('', CORP.sub('', m)).lower()
        if a:
            out.add(a)
    return out


FLOOR = re.compile(r'\([^)]*(?:층|호|호수|\d{2,})[^)]*\)')


def clean_addr(a):
    a = unicodedata.normalize('NFKC', a or '')
    a = a.replace('충청남도', '').replace('충남', '').strip()
    a = re.sub(r'\s+', ' ', a)
    return a


def disp_addr(a):
    a = clean_addr(a)
    a = FLOOR.sub('', a)
    a = re.sub(r'\s*,\s*', ' ', a)
    a = re.sub(r'\s+', ' ', a).strip(' ,')
    if a.count(')') > a.count('('):            # 짝이 없는 닫는 괄호만 제거
        a = re.sub(r'\s*\)\s*$', '', a)
    return a.strip(' ,')


ROAD_RE = re.compile(r'([가-힣A-Za-z0-9]+(?:대로|로|길))\s*(\d+)(?:-(\d+))?')


def road_key(a):
    a = clean_addr(a)
    m = ROAD_RE.search(a)
    if not m:
        return None
    return (m.group(1), int(m.group(2)), int(m.group(3) or 0))


DONG_RE = re.compile(r'([가-힣]+(?:동|읍|면))(?:\s|$|,|\)|\d)')


def dong_of(*vals):
    for v in vals:
        v = clean_addr(v)
        m = DONG_RE.search(v)
        if m:
            d = m.group(1)
            if d not in ('충청남도', '천안시', '아산시'):
                return d
    return ''


def gu_of(a):
    a = clean_addr(a)
    for g in ('동남구', '서북구'):
        if g in a:
            return g
    return ''


def city_of(a):
    a = clean_addr(a)
    return '아산시' if '아산시' in a else ('천안시' if '천안시' in a else '')


# ── 1. 소스 읽기 ───────────────────────────────────────────────
def menu_disp(m):
    """'한식(육류): 순대, 한식(탕/국/찌개/전골): 순댓국' → '순대, 순댓국'."""
    m = (m or '').strip()
    if not m:
        return ''
    parts = []
    for seg in re.split(r',\s*', m):
        if ':' in seg:
            seg = seg.split(':', 1)[1]
        parts.append(seg.strip())
    out = ', '.join(p for p in parts if p)
    return out[:120]


def read_cheonan():
    """천안시 공식 '천안맛집'(음식점) + '천안빵소(所)'(베이커리)."""
    out = []
    for f, kind in (('cn_mat', '음식점'), ('cn_bbang', '빵소')):
        for p in sorted(glob.glob(os.path.join(T, f + '.html')) + glob.glob(os.path.join(T, f + '_*.html'))):
            t = open(p, encoding='utf-8', errors='replace').read()
            for b in t.split('<li class="structured-item">')[1:]:
                nm = re.search(r'<p class="c-tit"><span class="span">([^<]*)</span>', b)
                if not nm:
                    continue
                infos = re.findall(
                    r'<strong class="subjact">\s*([^<]+?)\s*</strong>\s*<span class="con">(.*?)</span>', b, re.S)
                d = {k.strip(): re.sub(r'<[^>]+>', '', v).replace('&#40;', '(').replace('&#41;', ')').strip()
                     for k, v in infos}
                name = nm.group(1).strip()
                addr = d.get('주소', '')
                if not name or not addr:
                    continue
                out.append({'name': name, 'addr': addr, 'dong': dong_of(addr),
                            'tel': d.get('연락처') or d.get('업체연락처') or '',
                            'menu': d.get('메뉴', '') or '', 'kind': kind})
    uniq = {}
    for r in out:
        uniq.setdefault(norm_name(r['name']) + '|' + str(road_key(r['addr'])), r)
    return list(uniq.values())


def read_asan_best():
    """행안부 모범음식점정보(충남) → 아산시 영업 중·지정 유지 업소."""
    raw = open(os.path.join(T, 'cn_best_only.zip'), 'rb').read().decode('cp949')
    out = []
    for r in csv.DictReader(io.StringIO(raw)):
        if r['영업상태명'] != '영업' or (r['지정취소일자'] or '').strip():
            continue
        addr = r['도로명주소'] or r['소재지주소']
        if '아산시' not in addr:
            continue
        out.append({'name': r['업소명'].strip(), 'addr': addr, 'dong': dong_of(addr, r['소재지주소']),
                    'tel': r['전화번호'].strip(), 'menu': (r['주된음식종류'] or '').strip(),
                    'ftype': (r['음식의유형'] or '').strip(), 'designated': r['지정일자']})
    return out


# 위생등급 목록에는 기업 구내식당·대형 프랜차이즈가 섞여 있어 '맛집 지도'에서 제외합니다.
SKIP_CAT = re.compile(
    r'웰스토리|아워홈|프레시웨이|그린푸드|동원홈푸드|케이알산업|현대이지푸드|한화호텔|아모제|보림로지스틱스|신세계푸드|'
    r'급식|구내식당|사내식당|휴게소|매점|푸드코트|장례식장|예움|'
    r'씨브웨이|서브웨이|배스킨|던킨|스타벅스|투썸|이디야|메가커피|메가엠지씨|컴포즈|빽다방|파스쿠찌|더벤티|할리스|파리바게|뚜레쥬르|'
    r'맥도날드|롯데리아|버거킹|맘스터치|kfc|노브랜드버거|도미노|피자헛|미스터피자|파파존스|맘스피자|'
    r'교촌|bhc|bbq|처갓집|네네치킨|호식이|멕시카나|굽네|푸라닭|60계|또래오래|지코바|페리카나|자담치킨|노랑통닭|'
    r'김밥천국|본죽|한솥|본도시락|이삭토스트|샐러디|한촌|죽이야기|명가김밥|김가네|이화수|교동면옥|부엉이돈가스|찬합|'
    r'^cu|^gs25|^gs |^세븐일레븐|^이마트24|^스토리웨이|cgv|메가박스|놀숲|'
    r'코인노래|편의점')


def read_mfds(a='mfds_grade_old.xlsx', b='mfds_grade2.xlsx'):
    import openpyxl
    out = []

    def rows(p):
        wb = openpyxl.load_workbook(os.path.join(T, p), read_only=True, data_only=True)
        ws = wb[wb.sheetnames[0]]
        return ws.iter_rows(values_only=True)

    for r in rows(a):
        if not r or not isinstance(r[0], int) or not r[1]:
            continue
        addr = str(r[2] or '')
        if '천안시' not in addr and '아산시' not in addr:
            continue
        out.append({'name': str(r[1]).strip(), 'addr': addr, 'grade': str(r[3] or '').strip(),
                    'no': str(r[4] or ''), 'date': str(r[5] or ''), 'scheme': 'grade'})
    seen = {norm_name(x['name']) + '|' + str(road_key(x['addr'])) for x in out}
    for r in rows(b):
        if not r or not isinstance(r[0], int) or not r[1]:
            continue
        addr = str(r[2] or '')
        if '천안시' not in addr and '아산시' not in addr:
            continue
        k = norm_name(str(r[1])) + '|' + str(road_key(addr))
        if k in seen:
            continue
        seen.add(k)
        out.append({'name': str(r[1]).strip(), 'addr': addr, 'grade': '', 'no': str(r[3] or ''),
                    'date': str(r[4] or ''), 'scheme': 'ansim'})
    return out


def read_blue():
    p = os.path.join(T, 'bluer_100.csv')
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8-sig') as f:
        return [dict(r) for r in csv.DictReader(f) if '천안시' in r['주소']]


def read_tv():
    """TV·유튜브 방영 맛집 (v3.1) — tools/tv_picks.json.

    각 항목은 방송(프로그램·회차·방영일)과 현재 영업 여부·도로명주소·좌표·대표메뉴를
    카카오맵/구글 지도에서 확인한 값만 적었습니다. 확인되지 않은 곳은 넣지 않습니다.
    """
    if not os.path.exists(TVPICKS):
        return []
    d = json.load(open(TVPICKS, encoding='utf-8'))
    out = []
    for r in d.get('picks') or []:
        if not r.get('name') or not r.get('addr') or not r.get('tv'):
            continue
        out.append(r)
    return out


def read_license():
    """지방행정 인허가 일반음식점(충남) — 전화번호 보강용."""
    z = zipfile.ZipFile(os.path.join(T, 'cn_best.zip'))
    raw = z.read('식품_일반음식점.csv').decode('cp949', 'replace')
    idx = collections.defaultdict(list)
    for r in csv.DictReader(io.StringIO(raw)):
        addr = r['도로명주소'] or ''
        if '천안시' not in addr and '아산시' not in addr:
            continue
        if r['영업상태명'] not in ('영업/정상', '영업'):
            continue
        idx[norm_name(r['사업장명'])].append({
            'tel': (r['전화번호'] or '').strip(), 'rk': road_key(addr), 'addr': addr,
            'city': city_of(addr), 'gu': gu_of(addr),
        })
    return idx


# ── 2. 좌표 ────────────────────────────────────────────────────
def load_sangga():
    t = open(SANGGA, encoding='utf-8-sig').read()
    by_name = collections.defaultdict(list)
    by_addr = collections.defaultdict(list)
    for r in csv.DictReader(io.StringIO(t)):
        city = '천안시' if r['시군구명'].startswith('천안시') else ('아산시' if r['시군구명'] == '아산시' else '')
        if not city:
            continue
        try:
            lat, lng = float(r['위도']), float(r['경도'])
        except (TypeError, ValueError):
            continue
        row = {'name': r['상호명'], 'lat': lat, 'lng': lng, 'road': r['도로명주소'],
               'rk': road_key(r['도로명주소']), 'dong': r['행정동명'] or r['법정동명'],
               'mid': r['상권업종중분류명'], 'small': r['상권업종소분류명'],
               'city': city, 'gu': gu_of(r['시군구명'])}
        for k in {norm_name(r['상호명']), norm_name(r['상호명'] + (r['지점명'] or ''))}:
            if k:
                by_name[k].append(row)
        if row['rk']:
            by_addr[(city, row['gu'], row['rk'])].append(row)
    return by_name, by_addr


def hav(a, b):
    R = 6371000.0
    la1, ln1, la2, ln2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((ln2 - ln1) / 2) ** 2
    return 2 * R * math.asin(h ** 0.5)


def addr_point(by_addr, city, gu, rk):
    if not rk:
        return None
    rows = by_addr.get((city, gu, rk)) or by_addr.get((city, '', rk)) or []
    if not rows and gu:                      # 구를 적지 않은 주소
        rows = [x for (c, g, k), v in by_addr.items() if c == city and k == rk for x in v]
    if not rows:
        return None
    lats = sorted(x['lat'] for x in rows)
    lngs = sorted(x['lng'] for x in rows)
    return lats[len(lats) // 2], lngs[len(lngs) // 2]


CAT_RULES = [
    ('카페·베이커리', re.compile(r'카페|커피|베이커리|제과|빵|디저트|호두과자|과자점|브런치|찻집|파티시에')),
    ('주점·기타', re.compile(r'주점|호프|술집|와인|포차|막걸리|뷔페|부페|이자카야|바$')),
    ('중식·일식', re.compile(r'중식|중국|짜장|짬뽕|마라|딤섬|일식|초밥|스시|사시미|라멘|우동|돈가스|돈까스|야키토리|갓포|덮밥|횟집|해물|해산물|복집|장어|참치|조개|굴|회$')),
    ('양식·분식', re.compile(r'양식|경양식|이탈리|파스타|피자|스테이크|프랑스|버거|분식|김밥|떡볶이|토스트|샌드위치|쌀국수|태국|인도|커리')),
    ('한식', re.compile(r'한식|한정식|국밥|순대|탕|찌개|전골|곰탕|설렁탕|갈비|삼겹|고기|구이|냉면|칼국수|막국수|보리밥|비빔밥|정식|백반|두부|족발|보쌈|닭|오리|곱창|대창|해장|추어|백숙|밥집|식당|반점|회관')),
]


def cat_of(text, mid='', small='', ftype=''):
    m = (mid or '') + ' ' + (small or '')
    if '카페' in m or '제과' in m or '베이커리' in m:
        return '카페·베이커리'
    if '중식' in m or '일식' in m:
        return '중식·일식'
    if '양식' in m or '서양식' in m or '패스트푸드' in m or '분식' in m:
        return '양식·분식'
    if '주점' in m or '호프' in m:
        return '주점·기타'
    if '한식' in m:
        return '한식'
    if '구내식당' in m or '뷔페' in m:
        return '주점·기타'
    ft = ftype or ''
    if ft in ('한식', '한정식'):
        return '한식'
    if ft in ('중식', '일식'):
        return '중식·일식'
    if ft in ('양식', '경양식', '분식', '분식(면류)', '패스트푸드'):
        return '양식·분식'
    if ft in ('뷔페', '주점'):
        return '주점·기타'
    for label, rx in CAT_RULES:
        if rx.search(text or ''):
            return label
    return '한식'


# ── 3. 할인 교차 매칭 ─────────────────────────────────────────
def load_discount_index():
    d = json.load(open(STORES, encoding='utf-8'))
    idx = collections.defaultdict(list)
    for s in d['stores']:
        idx[norm_name(s['name'])].append({'lat': s['lat'], 'lng': s['lng'], 'kind': 'chakhan',
                                          'city': s['city'], 'pay': s.get('pay') or '', 'name': s['name']})
    for p in d.get('onnuriPins') or []:
        z = next((z for z in d['zones'] if z['id'] == p['z']), None)
        idx[norm_name(p['n'])].append({'lat': p['la'], 'lng': p['ln'], 'kind': 'onnuri',
                                       'city': z['city'] if z else '', 'zone': z['name'] if z else '',
                                       'name': p['n']})
    for c in d.get('century') or []:
        idx[norm_name(c['name'])].append({'lat': c['lat'], 'lng': c['lng'], 'kind': 'century',
                                          'city': c['city'], 'name': c['name']})
    # 구역 단위(좌표 미확인) 온누리 점포는 이름만으로 매칭하지 않습니다(오탐 방지).
    return idx


def match_discount(idx, name, lat, lng, city):
    best = {}
    for key in {norm_name(name)} | aliases(name):
        for c in idx.get(key, []):
            if city and c['city'] and c['city'] != city:
                continue
            if not (c['lat'] and lat):
                continue
            d = hav((lat, lng), (c['lat'], c['lng']))
            if d > 120:
                continue
            cur = best.get(c['kind'])
            if not cur or d < cur['_d']:
                best[c['kind']] = {k: c.get(k) for k in ('kind', 'pay', 'zone', 'name') if c.get(k)} | {'_d': d}
    for v in best.values():
        v.pop('_d', None)
    return [best[k] for k in ('chakhan', 'onnuri', 'century') if k in best]


# ── 4. 조립 ───────────────────────────────────────────────────
CERT_META = {
    'tv': ('TV·유튜브', 'TV·유튜브 방영'),
    'cheonan_matjip': ('천안맛집', '천안시 공식 지정 「천안맛집」'),
    'cheonan_bbangso': ('천안빵소', '천안시 공식 지정 「천안빵소(所)」'),
    'asan_best': ('모범음식점', '아산시 모범음식점 지정'),
    'mfds_grade': ('위생등급', '식약처 음식점 위생등급'),
    'mfds_ansim': ('식품안심업소', '식약처 식품안심업소'),
    'blue_ribbon': ('블루리본', '블루리본 서베이 2025 서부내륙권 선정'),
    'chakhan': ('착한가격', '행안부 착한가격업소'),
    'century': ('백년가게', '중기부 백년가게'),
}


def main():
    cn, asan, mfds, blue = read_cheonan(), read_asan_best(), read_mfds(), read_blue()
    tv = read_tv()
    by_name, by_addr = load_sangga()
    lic = read_license()
    disc = load_discount_index()
    stores = json.load(open(STORES, encoding='utf-8'))

    stats = collections.Counter()
    recs = {}

    def add(name, addr, city, **kw):
        rk = road_key(addr)
        key = norm_name(name) + '|' + str(rk)
        r = recs.get(key)
        if r is None:
            r = {'name': name.strip(), 'addr': disp_addr(addr), 'city': city or city_of(addr),
                 'gu': gu_of(addr), 'dong': dong_of(addr), 'tel': '', 'menu': '',
                 'certs': [], 'cat': '', 'lat': None, 'lng': None, 'geo': ''}
            recs[key] = r
        for f in ('tel', 'menu'):
            if not r[f] and kw.get(f):
                r[f] = re.sub(r'\s+', ' ', str(kw[f])).strip()
        if kw.get('cert') and kw['cert'] not in [c['code'] for c in r['certs']]:
            r['certs'].append({'code': kw['cert'], 'grade': kw.get('grade', ''), 'date': kw.get('date', '')})
        if kw.get('cat') and not r['cat']:
            r['cat'] = kw['cat']
        if kw.get('lat') and not r['lat']:
            r['lat'], r['lng'], r['geo'] = kw['lat'], kw['lng'], kw.get('geo', 'official')
        return r

    # (1) 천안시 공식 천안맛집 / 천안빵소
    for r in cn:
        add(r['name'], r['addr'], '천안시', tel=r['tel'], menu=r['menu'],
            cert='cheonan_matjip' if r['kind'] == '음식점' else 'cheonan_bbangso',
            cat='카페·베이커리' if r['kind'] == '빵소' else '')
        stats['cheonan_official'] += 1
    # (2) 아산시 모범음식점
    for r in asan:
        add(r['name'], r['addr'], '아산시', tel=r['tel'], menu=r['menu'], cert='asan_best',
            date=r.get('designated', ''), cat=cat_of(r['name'], ftype=r.get('ftype', '')))
        stats['asan_best'] += 1
    # (3) 식약처 위생등급 / 식품안심업소
    for r in mfds:
        if SKIP_CAT.search(r['name'].lower()):
            stats['mfds_skip'] += 1
            continue
        city = city_of(r['addr'])
        if r['scheme'] == 'grade':
            if r['grade'] not in ('매우우수', '우수'):
                stats['mfds_good_skip'] += 1
                continue
            add(r['name'], r['addr'], city, cert='mfds_grade', grade=r['grade'], date=r['date'])
            stats['mfds_grade'] += 1
        else:
            add(r['name'], r['addr'], city, cert='mfds_ansim', date=r['date'])
            stats['mfds_ansim'] += 1
    # (4) 블루리본
    for r in blue:
        add(r['상호'], r['주소'], '천안시', menu=menu_disp(r['음식종류']), cert='blue_ribbon', date='2025-11',
            cat='카페·베이커리' if '카페' in r['테마'] else ('주점·기타' if '주점' in r['테마'] else ''))
        stats['blue'] += 1
    # (5) 착한가격 음식점 · 백년가게 (돈아끼는 지도 연동)
    food_cats = ('한식', '중식·일식·양식', '분식·카페')
    for s in stores['stores']:
        if s.get('cat') not in food_cats:
            continue
        cat = {'한식': '한식', '중식·일식·양식': '중식·일식', '분식·카페': '카페·베이커리'}[s['cat']]
        add(s['name'], s['addr'], s['city'], tel=s.get('tel') or '', menu=s.get('menu') or '',
            cert='chakhan', date='2026-11-30', cat=cat, lat=s['lat'], lng=s['lng'], geo='official')
        stats['chakhan_store'] += 1
    for c in stores.get('century') or []:
        if c.get('cat') == '미용·세탁·기타':      # 백년가게 중 음식점이 아닌 업소(서점·농산물 등)
            stats['century_skip'] += 1
            continue
        add(c['name'], c['addr'], c['city'], tel=c.get('tel') or '', menu=c.get('menu') or '',
            cert='century', date='2026-08-20', cat=cat_of(c['name'], ftype=c.get('cat', '')),
            lat=c['lat'], lng=c['lng'], geo='official')
        stats['century'] += 1

    # (5c) TV·유튜브 방영 맛집 — 방송 확인 + 현재 영업/좌표 확인된 곳만
    for t in tv:
        r = add(t['name'], t['addr'], t['city'], tel=t.get('tel') or '', menu=t.get('menu') or '',
                cert='tv', cat=t.get('cat') or '', lat=t.get('lat'), lng=t.get('lng'),
                geo='tv-verified')
        progs = r.setdefault('tv', [])
        for p in t['tv']:
            if p not in progs:
                progs.append(p)
        if t.get('note') and not r.get('tvNote'):
            r['tvNote'] = t['note']
        stats['tv'] += 1

    # (5b) 같은 건물·같은 이름(표기 차이) 중복 합치기
    import difflib
    groups = collections.defaultdict(list)
    for r in recs.values():
        groups[(r['city'], road_key(r['addr']))].append(r)
    merged = 0
    for key, grp in groups.items():
        if len(grp) < 2:
            continue
        grp = sorted(grp, key=lambda x: -len(x['certs']))
        keep = []
        for r in grp:
            hit = None
            for k in keep:
                if k['lat'] and r['lat'] and hav((k['lat'], k['lng']), (r['lat'], r['lng'])) > 30:
                    continue
                a, b = norm_name(k['name']), norm_name(r['name'])
                if a == b or a in b or b in a or difflib.SequenceMatcher(None, a, b).ratio() >= 0.78:
                    hit = k
                    break
            if hit:
                for c in r['certs']:
                    if c['code'] not in [x['code'] for x in hit['certs']]:
                        hit['certs'].append(c)
                hit['menu'] = hit['menu'] or r['menu']
                hit['tel'] = hit['tel'] or r['tel']
                if r.get('tv'):
                    htv = hit.setdefault('tv', [])
                    for p in r['tv']:
                        if p not in htv:
                            htv.append(p)
                if r.get('tvNote') and not hit.get('tvNote'):
                    hit['tvNote'] = r['tvNote']
                recs.pop(r['certs'][0].get('_k', '') or '', None)
                r['_merged'] = True
                merged += 1
            else:
                keep.append(r)
        for r in grp:
            if r.get('_merged'):
                recs.pop(norm_name(r['name']) + '|' + str(road_key(r['addr'])), None)
    stats['merged'] = merged

    # (6) 좌표·업종·전화 보강
    geo = collections.Counter()
    for r in recs.values():
        rk = road_key(r['addr'])
        cands = []
        for key in {norm_name(r['name'])} | aliases(r['name']):
            cands += [c for c in by_name.get(key, []) if not r['city'] or c['city'] == r['city']]
        pick = None
        if rk:
            for c in cands:
                if c['rk'] == rk:
                    pick = c
                    break
        if not pick and r['dong']:
            for c in cands:
                if c['dong'] == r['dong']:
                    pick = c
                    break
        if not pick and cands:
            pick = cands[0]
        if not r['lat']:
            if pick:
                r['lat'], r['lng'] = round(pick['lat'], 6), round(pick['lng'], 6)
                r['geo'] = 'sangga-name'
            else:
                pt = addr_point(by_addr, r['city'], r['gu'], rk)
                if pt:
                    r['lat'], r['lng'] = round(pt[0], 6), round(pt[1], 6)
                    r['geo'] = 'sangga-addr'
        geo[r['geo'] or 'none'] += 1
        if not r['cat']:
            same = bool(pick) and (not rk or pick['rk'] == rk or (r['dong'] and pick['dong'] == r['dong']))
            r['cat'] = cat_of(r['name'], mid=pick['mid'] if (pick and same) else '',
                              small=pick['small'] if (pick and same) else '')
        if not r['tel']:
            for key in {norm_name(r['name'])} | aliases(r['name']):
                hits = [c for c in lic.get(key, []) if c['city'] == r['city'] and c['tel']]
                if not hits:
                    continue
                exact = [c for c in hits if rk and c['rk'] == rk]
                r['tel'] = (exact or hits)[0]['tel']
                break
        if r['city'] == '천안시' and not r['gu']:
            r['gu'] = gu_of(r['addr'])

    # (6b) 상가·인허가로 못 찾은 주소는 지오코딩 결과(geo_fix.json)로 보완
    gfix = {}
    gfp = os.path.join(T, 'geo_fix.json')
    if os.path.exists(gfp):
        gfix = {re.sub(r'\s+', ' ', k).strip(): v for k, v in json.load(open(gfp, encoding='utf-8')).items()}
    for r in recs.values():
        if r['lat']:
            continue
        base = re.sub(r'\s*\([^)]*\)\s*', ' ', r['addr'])
        base = re.sub(r'\s+', ' ', base).strip()
        for k, v in gfix.items():
            if base.startswith(k) or k.startswith(base):
                if v.get('lat'):
                    r['lat'], r['lng'] = round(float(v['lat']), 6), round(float(v['lng']), 6)
                    r['geo'] = 'geocode'
                    geo['none'] = max(0, geo['none'] - 1)
                    geo['geocode'] += 1
                break

    # (7) 할인 매칭
    for r in recs.values():
        r['discount'] = match_discount(disc, r['name'], r['lat'], r['lng'], r['city']) if r['lat'] else []
        stats['disc_%d' % len(r['discount'])] += 1

    # (8) 별점·리뷰수(카카오·구글) 병합
    rat = {}
    rp = os.path.join(T, 'ratings.json')
    if os.path.exists(rp):
        rat = json.load(open(rp, encoding='utf-8'))
    def rkey(name, addr):
        return norm_name(name) + '@' + norm_name(addr)
    for r in recs.values():
        k = rkey(r['name'], r['addr'])
        kk = rat.get(k + '|kakao') or {}
        gg = rat.get(k + '|google') or {}
        r['kakaoReviews'] = kk.get('reviewCount') if isinstance(kk.get('reviewCount'), int) else None
        r['kakaoId'] = kk.get('id')
        r['stars'] = gg.get('rating')
        r['starsCount'] = gg.get('ratingCount')
        r['closed'] = (gg.get('businessStatus') not in (None, 'OPERATIONAL'))

    # (8b) TV·유튜브 픽의 확인된 평점·리뷰수로 빈 값 보강 (지어내지 않고 확인값만)
    tvstat = {}
    for t in tv:
        tvstat[norm_name(t['name']) + '|' + str(road_key(t['addr']))] = t
    for k, t in tvstat.items():
        r = recs.get(k)
        if not r:
            continue
        if r.get('stars') is None and t.get('stars') is not None:
            r['stars'], r['starsCount'] = t['stars'], t.get('starsCount')
        if r.get('kakaoReviews') is None and t.get('kakaoReviews') is not None:
            r['kakaoReviews'] = t['kakaoReviews']

    # (9) 선정 배경(reason)
    rows = []
    for i, r in enumerate(sorted(recs.values(), key=lambda x: (x['city'], x['name'])), 1):
        certs = sorted(r['certs'], key=lambda c: ['tv', 'cheonan_matjip', 'cheonan_bbangso', 'asan_best',
                                                  'blue_ribbon', 'mfds_grade', 'mfds_ansim',
                                                  'century', 'chakhan'].index(c['code']))
        reason = []
        for c in certs:
            code = c['code']
            if code == 'tv':
                reason.append('📺 ' + ' · '.join(r.get('tv') or []) + ' 방영')
            elif code in ('cheonan_matjip', 'cheonan_bbangso'):
                reason.append(CERT_META[code][1])
            elif code == 'asan_best':
                reason.append('아산시 모범음식점 지정' + (f" ({c['date']})" if c['date'] else ''))
            elif code == 'blue_ribbon':
                reason.append('블루리본 서베이 2025 서부내륙권 맛집 100선 선정')
            elif code == 'mfds_grade':
                reason.append(f"식약처 음식점 위생등급 '{c['grade']}' 지정" + (f" ({c['date']})" if c['date'] else ''))
            elif code == 'mfds_ansim':
                reason.append('식약처 식품안심업소 지정' + (f" ({c['date']})" if c['date'] else ''))
            elif code == 'century':
                reason.append('중기부 인증 백년가게 (30년 이상 명맥 유지)')
            elif code == 'chakhan':
                reason.append('행안부 착한가격업소 지정 (지역화폐 가맹 시 최대 15%)')
        rows.append({
            'id': 'r%d' % i, 'name': r['name'], 'city': r['city'], 'gu': r['gu'], 'dong': r['dong'],
            'addr': r['addr'], 'tel': r['tel'], 'menu': r['menu'], 'cat': r['cat'],
            'lat': r['lat'], 'lng': r['lng'], 'geo': r['geo'],
            'certs': [c['code'] for c in certs],
            'certDetail': certs,
            'discount': [d['kind'] for d in r['discount']],
            'reason': reason,
            'stars': r.get('stars'), 'starsCount': r.get('starsCount'),
            'kakaoReviews': r.get('kakaoReviews'), 'kakaoId': r.get('kakaoId'),
            'closed': r.get('closed') or False,
        })

    withcoord = [r for r in rows if r['lat']]
    rep = {
        'sources': dict(stats), 'total': len(rows), 'with_coord': len(withcoord),
        'coord_rate': round(len(withcoord) / max(1, len(rows)), 4), 'geo': dict(geo),
        'by_city': dict(collections.Counter(r['city'] for r in rows)),
        'by_cat': dict(collections.Counter(r['cat'] for r in rows)),
        'by_cert': dict(collections.Counter(c for r in rows for c in r['certs'])),
        'with_discount': sum(1 for r in rows if r['discount']),
        'with_menu': sum(1 for r in rows if r['menu']),
        'with_tel': sum(1 for r in rows if r['tel']),
        'with_stars': sum(1 for r in rows if r['stars']),
        'with_kakao': sum(1 for r in rows if r['kakaoReviews'] is not None),
        'with_any_rating': sum(1 for r in rows if r['stars'] or r['kakaoReviews'] is not None),
    }
    json.dump(rows, open(os.path.join(T, 'candidates.json'), 'w'), ensure_ascii=False, indent=0)
    json.dump(rep, open(REPORT, 'w'), ensure_ascii=False, indent=1)

    # ── 최종 data/tasty.json ──
    def cnt(code):
        return sum(1 for r in rows if code in r['certs'])
    meta = {
        'title': '천안·아산 맛있는 지도',
        'built': '2026-12-03',
        'counts': {
            'total': len(rows),
            'cheonan': sum(1 for r in rows if r['city'] == '천안시'),
            'asan': sum(1 for r in rows if r['city'] == '아산시'),
            'cheonanMatjip': cnt('cheonan_matjip'),
            'cheonanBbangso': cnt('cheonan_bbangso'),
            'asanBest': cnt('asan_best'),
            'mfdsVeryGood': sum(1 for r in rows if any(c['code'] == 'mfds_grade' and c['grade'] == '매우우수'
                                                        for c in r['certDetail'])),
            'mfdsGood': sum(1 for r in rows if any(c['code'] == 'mfds_grade' and c['grade'] == '우수'
                                                  for c in r['certDetail'])),
            'mfdsAnslim': cnt('mfds_ansim'),
            'blueRibbon': cnt('blue_ribbon'),
            'century': cnt('century'),
            'chakhan': cnt('chakhan'),
            'tv': cnt('tv'),
            'onnuri': sum(1 for r in rows if 'onnuri' in r['discount']),
            'discount': sum(1 for r in rows if r['discount']),
            'menu': sum(1 for r in rows if r['menu']),
            'tel': sum(1 for r in rows if r['tel']),
            'stars': sum(1 for r in rows if r['stars']),
            'kakao': sum(1 for r in rows if r['kakaoReviews'] is not None),
            'coord': len(withcoord),
        },
        'sources': [
            {'name': '천안시 문화관광 「천안맛집」·「천안빵소(所)」 지정 현황',
             'url': 'https://gongyoo.cheonan.go.kr/prog/tuHotfd/tour/sub05_02/list.do', 'asOf': '2026-12-03'},
            {'name': '행정안전부 「모범음식점정보」 (공공데이터포털 15076765, 충남 파일)',
             'url': 'https://www.data.go.kr/data/15076765/fileData.do', 'asOf': '2025-11-27'},
            {'name': '식품의약품안전처 「음식점 위생등급 지정현황」 (매우우수·우수)',
             'url': 'https://www.mfds.go.kr/brd/m_74/view.do?seq=45125', 'asOf': '2026-02-20'},
            {'name': '식품의약품안전처 「식품안심업소 지정현황」 (위생등급 → 적합 통합)',
             'url': 'https://www.mfds.go.kr/brd/m_74/view.do?seq=45219', 'asOf': '2026-08-24'},
            {'name': '블루리본 서베이 「2025 서부내륙권 맛집 100선」 (충남 천안 8곳)',
             'url': 'https://www.bluer.co.kr/magazine/598', 'asOf': '2025-12-22'},
            {'name': '소상공인시장진흥공단 「상가(상권)정보」 충남 (건물 좌표)',
             'url': 'https://www.data.go.kr/data/15012005/fileData.do', 'asOf': '2026-09'},
            {'name': '행정안전부 「착한가격업소」·중기부 「백년가게」·온누리상품권 가맹점 (돈아끼는 지도 v2.2)',
             'url': 'https://goodprice.go.kr/', 'asOf': '2026-11-30'},
            {'name': '카카오맵 장소 검색(리뷰수)', 'url': 'https://map.kakao.com/', 'asOf': '2026-12-03'},            {'name': '구글 지도 장소(평점·리뷰수)', 'url': 'https://maps.google.com/', 'asOf': '2026-12-03'},
            {'name': 'TV·유튜브 방영 사실 확인 (SBS 생활의 달인·백종원의 3대천왕, TV조선 식객 허영만의 백반기행, MBN 전현무계획, 유튜브 성시경의 먹을텐데·풍자 또간집·님아 그 시장을 가오 방송정보·보도)',
             'url': 'https://programs.sbs.co.kr/culture/lifemaster/board/55736', 'asOf': '2026-12-03'},
        ],
        'notes': [
            '수록 기준은 공공·공식 자료로 확인된 곳만입니다. 천안시 「천안맛집·천안빵소」, 아산시 모범음식점, 식약처 위생등급(매우우수·우수)·식품안심업소, 블루리본 2025 서부내륙권, 백년가게, 착한가격업소입니다.',
            '천안시 모범음식점은 2024년 「천안맛집」으로 전환되며 기존 지정이 모두 해제되어(행안부 원본 지정취소일자 존재) 이 지도는 천안시 공식 「천안맛집·천안빵소」 명단을 씁니다.',
            '식약처 위생등급은 2026-03-16부터 「식품안심업소 적합」으로 통합되었습니다. 2026-02-20 기준 등급(매우우수·우수)이 확인되는 곳은 등급을, 그 뒤 신규 지정된 곳은 「식품안심업소」로 표기합니다.',
            '위생등급 원본에는 기업 구내식당·대형 프랜차이즈가 포함되어 있어 맛집 지도 성격에 맞지 않는 구내식당·커피·패스트푸드 대형 체인 일부를 제외했습니다.',
            '별점은 구글 지도, 리뷰수는 카카오맵 기준입니다. 네이버 플레이스는 자동 접근이 차단되어 수집하지 못했고, 값이 없는 곳은 「리뷰 정보 없음」으로 표시합니다.',
            '대표메뉴는 원자료에 있는 값만 실었습니다. 위생등급처럼 메뉴 정보가 없는 원자료는 「대표메뉴 미제공」으로 표시합니다.',
            '📺 TV·유튜브 표시는 방송·유튜브에서 소개된 사실이 확인된 곳만입니다. 프로그램·회차·방영일과 현재 영업 여부·도로명주소·좌표·대표메뉴를 카카오맵/구글 지도로 2026-12-03 다시 확인했고, 폐업했거나 주소를 확정하지 못한 곳은 넣지 않았습니다.',
        ],
    }
    out = {'meta': meta, 'restaurants': rows, 'version': '3.1'}
    json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('wrote', OUT, os.path.getsize(OUT))
    print(json.dumps(rep, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
