#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""전기차충전소 데이터 생성 — 한국환경공단(KECO) 천안·아산 '이용가능' 충전기 → 충전소 단위 집계.

원자료: data/source/keco-ev-cheonan-asan-undated.csv (4,263행 = 충전기 1기당 1행)
출력  : data/ev_chargers.json (충전소 약 272곳, 주유 탭 '전기차충전' 모드가 읽는다)

집계 기준
  · 군구가 천안시/아산시 (고창·진주·공주·남동구 등 타지역 제외)
  · 이용자제한 == '이용가능' 충전기만
  · 시설구분(대) != '공동주택시설' — 외부인 출입이 어려운 아파트·사업장(사옥)·빌라 제외
  · 충전소명 또는 시설구분(소)에 아파트·초등학교·중학교·오피스텔·고등학교가 들어간 곳 제외
    (학교·오피스텔·아파트는 일반 이용객이 상시 쓸 수 있는 곳이 아니라는 판단, 2026-12-17 지정)
  · (군구, 충전소명, 주소) 로 묶어 충전소 1곳으로 집계

좌표
  · 기존 자료(data/parking_cheonansi.json)에 같은 주소·시설이 있으면 좌표 재사용
  · 나머지는 `maps geocode "<주소>" --country KR` 로 확인하고 결과를 캐시에 저장
    (data/source/ev-geocode-cache.json — 재실행 시 같은 주소를 다시 묻지 않는다)
  · 천안·아산 경계(36.6~37.0 / 126.8~127.4) 밖은 오매칭으로 보고 버린다
  · 끝까지 확인되지 않은 소수 충전소는 lat/lng = null (목록에는 표시, 지도 핀 제외)

사용
  python3 tools/build_ev_data.py                # 캐시에 없는 주소만 지오코딩 후 JSON 생성
  python3 tools/build_ev_data.py --max-geocode 120 --no-write   # 지오코딩만 나눠서
  python3 tools/build_ev_data.py --stats        # 집계·좌표 현황만 출력
"""
import argparse
import concurrent.futures
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE_CSV = os.path.join(ROOT, 'data', 'source', 'keco-ev-cheonan-asan-undated.csv')
PARKING_JSON = os.path.join(ROOT, 'data', 'parking_cheonansi.json')
OUT_JSON = os.path.join(ROOT, 'data', 'ev_chargers.json')
CACHE_JSON = os.path.join(ROOT, 'data', 'source', 'ev-geocode-cache.json')

TARGET_GUGU = ('천안시', '아산시')
# 외부인 출입이 어려운 공동주택시설(아파트·사업장(사옥)·빌라)은 일반 이용 가능 충전소가 아니므로 뺀다.
EXCLUDED_FACILITY = '공동주택시설'
# 시설구분(대)만으로는 남는 아파트·학교·오피스텔 충전소를 충전소명·시설구분(소)로 한 번 더 거른다.
EXCLUDED_KEYWORDS = ('아파트', '초등학교', '중학교', '고등학교', '오피스텔')
BOUNDS = {'lat': (36.6, 37.0), 'lng': (126.8, 127.4)}
CACHE_LOCK = threading.Lock()


def norm_text(value):
    return re.sub(r'\s+', ' ', str(value or '')).strip()


def match_excluded_keyword(name, sub):
    """충전소명·시설구분(소)에 걸린 제외 키워드(없으면 빈 문자열)."""
    text = norm_text(name)
    sub = norm_text(sub)
    for keyword in EXCLUDED_KEYWORDS:
        if keyword in text or keyword in sub:
            return keyword
    return ''


def strip_paren(address):
    """주소 꼬리의 (동/아파트명) 메모와 쉼표 뒤 설명을 뺀 기본 주소."""
    text = re.sub(r'\([^)]*\)', ' ', str(address or ''))
    text = text.split(',')[0]
    return norm_text(text)


def region_of(address):
    text = str(address or '')
    if '서북구' in text:
        return '서북구'
    if '동남구' in text:
        return '동남구'
    if '아산시' in text:
        return '아산시'
    # 구 표기 없이 읍·면만 적힌 천안 주소(예: '충청남도 천안시 입장면 …')는 읍·면으로 구를 가른다.
    for name in ('성환읍', '성거읍', '직산읍', '입장면'):
        if name in text:
            return '서북구'
    for name in ('목천읍', '풍세면', '광덕면', '북면', '성남면', '수신면', '병천면', '동면'):
        if name in text:
            return '동남구'
    return ''


def in_bounds(lat, lng):
    try:
        return (lat is not None and lng is not None
                and BOUNDS['lat'][0] <= float(lat) <= BOUNDS['lat'][1]
                and BOUNDS['lng'][0] <= float(lng) <= BOUNDS['lng'][1])
    except (TypeError, ValueError):
        return False


def max_kw(value):
    nums = [int(n) for n in re.findall(r'(\d+)\s*kW', str(value or ''))]
    return max(nums) if nums else None


def station_key(prefix):
    return 'ev-' + hashlib.md5(prefix.encode('utf-8')).hexdigest()[:10]


# ── 1. 원자료 집계 ────────────────────────────────────────────────────────
def load_stations():
    with open(SOURCE_CSV, encoding='utf-8-sig') as fh:
        rows = list(csv.DictReader(fh))
    groups = {}
    excluded = {}
    keyword_excluded = {}
    charger_total = 0
    for row in rows:
        gugu = norm_text(row.get('군구'))
        if gugu not in TARGET_GUGU:
            continue
        if norm_text(row.get('이용자제한')) != '이용가능':
            continue
        address = norm_text(row.get('주소'))
        name = norm_text(row.get('충전소명'))
        key = (gugu, name, address)
        if norm_text(row.get('시설구분(대)')) == EXCLUDED_FACILITY:
            excluded.setdefault(key, []).append(row)
            continue
        sub = norm_text(row.get('시설구분(소)'))
        keyword = match_excluded_keyword(name, sub)
        if keyword:
            keyword_excluded[key] = keyword
            continue
        charger_total += 1
        groups.setdefault(key, []).append(row)

    stations = []
    for (gugu, name, address), chargers in groups.items():
        city = '천안' if gugu == '천안시' else '아산'
        kinds = [norm_text(c.get('기종(대)')) for c in chargers]
        fast = sum(1 for k in kinds if k == '급속')
        slow = sum(1 for k in kinds if k == '완속')
        kw_values = [max_kw(c.get('급속충전량')) for c in chargers if norm_text(c.get('기종(대)')) == '급속']
        kw_values = [v for v in kw_values if v]
        types = []
        for c in chargers:
            for t in str(c.get('충전기타입') or '').split('+'):
                t = norm_text(t)
                if t and t not in types:
                    types.append(t)
        operators = []
        for c in chargers:
            op = norm_text(c.get('운영기관(대)'))
            if op and op not in operators:
                operators.append(op)
        sub = ''
        for c in chargers:
            sub = norm_text(c.get('시설구분(소)'))
            if sub:
                break
        stations.append({
            'id': station_key('|'.join((gugu, name, address))),
            'name': name,
            'city': city,
            'region': region_of(address),
            'address': address,
            'facilityType': norm_text(chargers[0].get('시설구분(대)')) or '시설구분 미확인',
            'facilitySub': sub,
            'operator': ' · '.join(operators) if operators else '운영기관 미확인',
            'chargerCount': len(chargers),
            'fastCount': fast,
            'slowCount': slow,
            'hasFast': fast > 0,
            'hasSlow': slow > 0,
            'maxKw': max(kw_values) if kw_values else None,
            'chargerTypes': types,
            'lat': None,
            'lng': None,
        })
    stations.sort(key=lambda s: (s['city'], s['region'], not s['hasFast'], -s['chargerCount'], s['name']))
    return stations, charger_total, len(rows), excluded, keyword_excluded


def duplicate_names(stations):
    seen = {}
    for s in stations:
        seen.setdefault((s['city'], s['name']), []).append(s)
    return {k: v for k, v in seen.items() if len(v) > 1}


# ── 2. 좌표: 기존 자료 재사용 ────────────────────────────────────────────
def parking_coords():
    """주차 자료에 좌표가 확인된 시설의 {정규화 주소: (lat,lng,출처)}."""
    out = {}
    try:
        data = json.load(open(PARKING_JSON, encoding='utf-8'))
    except (OSError, ValueError):
        return out
    for row in data.get('items') or []:
        lat, lng = row.get('lat'), row.get('lng')
        if not in_bounds(lat, lng):
            continue
        for key in {norm_text(row.get('address')), strip_paren(row.get('address'))}:
            if key:
                out.setdefault(key, (float(lat), float(lng), '주차 자료 좌표 재사용'))
    return out


def match_parking(station, pool):
    for key in (station['address'], strip_paren(station['address'])):
        if key in pool:
            return pool[key]
    return None


# ── 3. 지오코딩 (maps geocode, 결과 캐시) ────────────────────────────────
def load_cache():
    try:
        return json.load(open(CACHE_JSON, encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def save_cache(cache):
    os.makedirs(os.path.dirname(CACHE_JSON), exist_ok=True)
    tmp = CACHE_JSON + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(cache, fh, ensure_ascii=False, indent=0, sort_keys=True)
    os.replace(tmp, CACHE_JSON)


def geocode_query(query):
    try:
        proc = subprocess.run(['maps', 'geocode', query, '--country', 'KR'],
                              capture_output=True, text=True, timeout=45)
    except Exception as exc:  # noqa: BLE001 - 지오코딩 실패는 좌표 미확인으로 둔다
        return {'status': 'error', 'error': type(exc).__name__}
    lines = (proc.stdout or '').strip().splitlines()
    if not lines:
        return {'status': 'error', 'error': (proc.stderr or 'no output').strip()[:120]}
    try:
        payload = json.loads(lines[-1])
    except ValueError:
        return {'status': 'error', 'error': lines[-1][:120]}
    if not payload.get('ok'):
        return {'status': 'fail', 'error': str(payload.get('message') or payload.get('code'))[:120]}
    data = payload.get('data') or {}
    lat, lng = data.get('latitude'), data.get('longitude')
    if not in_bounds(lat, lng):
        return {'status': 'out_of_bounds', 'lat': lat, 'lng': lng,
                'matched': data.get('address'), 'source': data.get('source')}
    return {'status': 'ok', 'lat': float(lat), 'lng': float(lng),
            'matched': data.get('address'), 'source': data.get('source')}


def geocode_place(query):
    """장소 검색(maps places) — 주소만으로 도로명·시 단위까지만 잡힌 충전소 보정용."""
    try:
        proc = subprocess.run(['maps', 'places', query, '--limit', '3', '--country', 'KR'],
                              capture_output=True, text=True, timeout=45)
    except Exception as exc:  # noqa: BLE001
        return {'status': 'error', 'error': type(exc).__name__}
    lines = (proc.stdout or '').strip().splitlines()
    if not lines:
        return {'status': 'error', 'error': (proc.stderr or 'no output').strip()[:120]}
    try:
        payload = json.loads(lines[-1])
    except ValueError:
        return {'status': 'error', 'error': lines[-1][:120]}
    if not payload.get('ok'):
        return {'status': 'fail', 'error': str(payload.get('message') or payload.get('code'))[:120]}
    candidates = [p for p in ((payload.get('data') or {}).get('places') or [])
                  if in_bounds(p.get('latitude'), p.get('longitude'))]
    if not candidates:
        return {'status': 'fail', 'error': 'in-bounds candidate 없음'}
    return {'status': 'ok', 'candidates': [
        {'name': p.get('name'), 'address': p.get('address'), 'source': p.get('source'),
         'lat': float(p['latitude']), 'lng': float(p['longitude'])} for p in candidates]}


def dong_of(address):
    m = re.search(r'(?:서북구|동남구|아산시)\s+(\S+(?:동|읍|면))', strip_paren(address))
    return m.group(1) if m else ''


def refine_place_station(station, cache):
    """주소 지오코딩이 도로명·시 단위로만 잡힌 경우 시설명+동으로 장소 검색해 좌표를 다시 잡는다."""
    base = strip_paren(station['address'])
    dong = dong_of(base)
    city = '천안시' if station['city'] == '천안' else '아산시'
    query = norm_text(f'{station["name"]} {city} {dong}')
    key = 'place::' + query
    entry = cache.get(key)
    if entry is None:
        entry = geocode_place(query)
        with CACHE_LOCK:
            cache[key] = entry
    if entry.get('status') != 'ok':
        return None
    tokens = [t for t in re.split(r'\s+', base) if re.search(r'\d', t) or re.search(r'(로|길)$', t)]
    best = None
    for cand in entry.get('candidates') or []:
        address = str(cand.get('address') or '')
        score = sum(1 for t in tokens if t and t in address)
        if best is None or score > best[0]:
            best = (score, cand)
    if not best or best[0] == 0:
        return None
    cand = best[1]
    return {'lat': cand['lat'], 'lng': cand['lng'],
            'coordSource': f"장소 검색 {cand.get('source') or 'maps'}",
            'coordQuery': query, 'matchedAddress': cand.get('address'), 'coordLevel': 'place',
            'coordPlace': cand.get('name')}


def refine_coarse(stations, cache, results, workers=3):
    """지오코딩이 도로명·시 단위로만 잡힌 항목을 장소 검색으로 보정한다."""
    targets = []
    for station in stations:
        result = results.get(station['id']) or {}
        matched = str(result.get('matchedAddress') or '')
        if result.get('lat') is None or result.get('coordLevel') != 'address':
            continue
        if re.search(r'\d', matched) and matched.strip():
            continue
        targets.append(station)
    print(f'도로명·시 단위로만 잡힌 충전소 {len(targets)}곳 → 장소 검색 보정', flush=True)
    done = 0

    def work(station):
        return station['id'], refine_place_station(station, cache)

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        for sid, improved in ex.map(work, targets):
            done += 1
            if improved:
                results[sid] = improved
        with CACHE_LOCK:
            save_cache(cache)
    print(f'  보정 {done}곳 시도', flush=True)
    return results


def queries_for(station):
    """정확한 순서대로: 기본 주소 → 도명 뺀 주소 → 원문 주소 → 동+시설명 → 시설명+시.

    카카오 지오코딩은 '충청남도'를 붙인 일부 도로명 주소를 찾지 못하지만
    '천안시 서북구 …' 형태는 찾아 주므로 도명을 뺀 변형을 함께 시도한다.
    """
    address = station['address']
    base = strip_paren(address)
    bare = re.sub(r'^(충청남도|충남)\s+', '', base)
    dong = ''
    m = re.search(r'(?:서북구|동남구|아산시)\s+(\S+(?:동|읍|면))', base)
    if m:
        dong = m.group(1)
    city = '천안시' if station['city'] == '천안' else '아산시'
    out = [base]
    if bare != base:
        out.append(bare)
    if base != address:
        out.append(address)
    if dong:
        out.append(f'충청남도 {city} {dong} {station["name"]}')
    out.append(f'{station["name"]} {city}')
    dedup = []
    for q in out:
        q = norm_text(q)
        if q and q not in dedup:
            dedup.append(q)
    return dedup


def resolve_station(station, cache, pool, allow_network=True):
    """충전소 좌표를 캐시·기존자료·지오코딩 순서로 확정. 캐시는 호출자가 저장한다."""
    reused = match_parking(station, pool)
    if reused:
        lat, lng, source = reused
        return {'lat': lat, 'lng': lng, 'coordSource': source, 'coordQuery': 'data/parking_cheonansi.json'}
    for level, query in enumerate(queries_for(station)):
        entry = cache.get(query)
        if entry is None:
            if not allow_network:
                continue
            entry = geocode_query(query)
            with CACHE_LOCK:
                cache[query] = entry
        if entry.get('status') == 'ok':
            return {'lat': entry['lat'], 'lng': entry['lng'],
                    'coordSource': f"지오코딩 {entry.get('source') or 'maps'}",
                    'coordQuery': query, 'matchedAddress': entry.get('matched'),
                    'coordLevel': 'address' if level <= 1 else 'name'}
        if entry.get('status') == 'error':
            continue  # 일시 오류는 캐시에 남겨도 다음 실행에서 다시 시도하도록 ok만 신뢰
    return {'lat': None, 'lng': None, 'coordSource': '좌표 미확인', 'coordQuery': '', 'coordLevel': 'none'}


def needs_geocode(station, cache, pool):
    if match_parking(station, pool):
        return False
    return not any(cache.get(q, {}).get('status') == 'ok' for q in queries_for(station))


def geocode_all(stations, cache, max_geocode=None, workers=3, pool=None):
    pool = pool if pool is not None else parking_coords()
    todo = [s for s in stations if needs_geocode(s, cache, pool)]
    if max_geocode is not None:
        todo = todo[:max_geocode]
    print(f'지오코딩 대상 충전소 {len(todo)}곳 (캐시 {len(cache)}건)', flush=True)
    if not todo:
        return pool
    done = 0

    def work(station):
        return station['name'], resolve_station(station, cache, pool, allow_network=True)

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        for name, result in ex.map(work, todo):
            done += 1
            if done % 25 == 0 or done == len(todo):
                with CACHE_LOCK:
                    save_cache(cache)
                print(f'  {done}/{len(todo)} … {name}', flush=True)
    with CACHE_LOCK:
        save_cache(cache)
    return pool


# ── 4. JSON 작성 ────────────────────────────────────────────────────────
def summarize(stations):
    coords = sum(1 for s in stations if in_bounds(s.get('lat'), s.get('lng')))
    by_city = {}
    for s in stations:
        c = by_city.setdefault(s['city'], {'total': 0, 'coords': 0, 'fast': 0, 'chargers': 0})
        c['total'] += 1
        c['coords'] += 1 if in_bounds(s.get('lat'), s.get('lng')) else 0
        c['fast'] += 1 if s['hasFast'] else 0
        c['chargers'] += s['chargerCount']
    return {
        'total': len(stations),
        'withCoordinates': coords,
        'coordinateRate': round(coords / len(stations), 4) if stations else 0,
        'fastStations': sum(1 for s in stations if s['hasFast']),
        'slowOnlyStations': sum(1 for s in stations if s['hasSlow'] and not s['hasFast']),
        'chargers': sum(s['chargerCount'] for s in stations),
        'byCity': by_city,
        'byRegion': {r or '기타': sum(1 for s in stations if s['region'] == r)
                     for r in ('서북구', '동남구', '아산시', '')},
        'byFacility': {},
        'byOperator': {},
    }


def excluded_summary(excluded, keyword_excluded=None):
    """제외한 충전소 수와 사유별 내역(공동주택시설 시설구분(소) · 이름/시설 키워드)."""
    keyword_excluded = keyword_excluded or {}
    by_sub = {}
    for chargers in excluded.values():
        sub = ''
        for c in chargers:
            sub = norm_text(c.get('시설구분(소)'))
            if sub:
                break
        sub = sub or '시설구분 미확인'
        by_sub[sub] = by_sub.get(sub, 0) + 1
    by_reason = {EXCLUDED_FACILITY: len(excluded)}
    for keyword in EXCLUDED_KEYWORDS:
        hits = [k for k, v in keyword_excluded.items() if v == keyword]
        if hits:
            by_reason[keyword] = len(hits)
    by_keyword = {}
    for (gugu, name, _address), keyword in sorted(keyword_excluded.items(), key=lambda kv: kv[1]):
        by_keyword.setdefault(keyword, []).append(
            {'name': name, 'city': '천안' if gugu == '천안시' else '아산'})
    total = len(excluded) + len(keyword_excluded)
    return {
        'category': f'{EXCLUDED_FACILITY}·초·중·고등학교·오피스텔·아파트',
        'stations': total,
        'byReason': by_reason,
        'byFacilitySub': dict(sorted(by_sub.items(), key=lambda kv: -kv[1])),
        'byKeyword': by_keyword,
        'keywords': list(EXCLUDED_KEYWORDS),
    }


def write_json(stations, excluded=None, keyword_excluded=None):
    summary = summarize(stations)
    for s in stations:
        summary['byFacility'][s['facilityType']] = summary['byFacility'].get(s['facilityType'], 0) + 1
        summary['byOperator'][s['operator']] = summary['byOperator'].get(s['operator'], 0) + 1
    summary['byFacility'] = dict(sorted(summary['byFacility'].items(), key=lambda kv: -kv[1]))
    data = {
        'meta': {
            'title': '천안·아산 전기차충전소 지도',
            'source': '한국환경공단(KECO) 전기차충전소 정보',
            'sourceName': '한국환경공단 전기자동차 충전소 정보 — 천안시·아산시',
            'sourceFile': 'data/source/keco-ev-cheonan-asan-undated.csv',
            'sourceNote': '원자료에 기준일(스냅샷 날짜)이 표기되어 있지 않은 파일입니다.',
            'criteria': '군구가 천안시·아산시이고 이용자제한이 "이용가능"인 충전기를 충전소 단위로 집계하되, 외부인 출입이 어려운 공동주택시설(아파트·사업장(사옥)·빌라)과 충전소명·시설구분(소)에 아파트·초·중·고등학교·오피스텔이 들어간 곳은 제외',
            'excludedFacility': excluded_summary(excluded, keyword_excluded),
            'chargerTotal': summary['chargers'],
            'counts': summary,
            'notes': [
                '충전기 1기당 1행인 원자료를 (군구·충전소명·주소)로 묶어 충전소 단위로 표시합니다.',
                '외부인 출입이 어려운 공동주택시설(아파트·사업장(사옥)·빌라) 충전소는 목록에서 제외했습니다.',
                '충전소명·시설구분에 아파트·초등학교·중학교·고등학교·오피스텔이 들어간 충전소도 함께 제외했습니다.',
                '실시간 충전 중·고장 여부와 충전 요금은 제공하지 않습니다. 방문 전 운영기관 앱에서 확인하세요.',
                '좌표는 도로명·지번 주소를 지오코딩해 확인한 값이며, 확인되지 않은 충전소는 지도 핀 없이 목록에만 표시합니다.',
            ],
            'builtAt': datetime.now(timezone(timedelta(hours=9))).strftime('%Y-%m-%dT%H:%M:%S+09:00'),
        },
        'items': stations,
    }
    tmp = OUT_JSON + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, separators=(',', ':'))
        fh.write('\n')
    os.replace(tmp, OUT_JSON)
    print(f'저장: {OUT_JSON} · 충전소 {summary["total"]}곳 · 좌표 {summary["withCoordinates"]}곳'
          f'({summary["coordinateRate"] * 100:.1f}%) · 충전기 {summary["chargers"]}기')
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--max-geocode', type=int, default=None, help='이번 실행에서 지오코딩할 최대 충전소 수')
    ap.add_argument('--workers', type=int, default=3)
    ap.add_argument('--no-write', action='store_true', help='JSON은 쓰지 않고 지오코딩 캐시만 갱신')
    ap.add_argument('--stats', action='store_true', help='집계 현황만 출력')
    ap.add_argument('--no-refine', action='store_true', help='도로명 단위 지오코딩 보정(장소 검색)을 건너뜀')
    args = ap.parse_args()

    stations, charger_total, row_total, excluded, keyword_excluded = load_stations()
    print(f'원자료 {row_total}행 · 대상 충전기 {charger_total}기 · 충전소 {len(stations)}곳'
          f' · 공동주택시설 제외 {len(excluded)}곳 · 학교·오피스텔·아파트 제외 {len(keyword_excluded)}곳')
    dupes = duplicate_names(stations)
    if dupes:
        print(f'같은 이름·다른 주소 충전소 {len(dupes)}쌍 (별도 항목으로 유지):', list(dupes)[:5])

    cache = load_cache()
    pool = parking_coords()
    if args.stats:
        reuse = sum(1 for s in stations if match_parking(s, pool))
        cached_ok = sum(1 for s in stations if any(cache.get(q, {}).get('status') == 'ok' for q in queries_for(s)))
        print(f'주차 자료 재사용 {reuse}곳 · 지오코딩 캐시로 확정 {cached_ok}곳 · 캐시 {len(cache)}건 · 미확정 {len(stations) - reuse - cached_ok}곳')
        return 0

    geocode_all(stations, cache, args.max_geocode, args.workers, pool)
    results = {s['id']: resolve_station(s, cache, pool, allow_network=False) for s in stations}
    if not args.no_refine:
        refine_coarse(stations, cache, results, args.workers)
    for station in stations:
        station.update(results[station['id']])
    save_cache(cache)
    if args.no_write:
        summary = summarize(stations)
        print(json.dumps(summary, ensure_ascii=False))
        return 0
    write_json(stations, excluded, keyword_excluded)
    return 0


if __name__ == '__main__':
    sys.exit(main())
