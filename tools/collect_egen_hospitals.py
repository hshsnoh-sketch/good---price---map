#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E-Gen(중앙응급의료센터 응급의료포털) 「병원.약국 > 병원 찾기」 결과 수집.

E-Gen 병원 찾기 화면(search_hospital.do)의 결과 목록 API
(/egen/retrieve_hospital_list.do)를 천안·아산 전역을 덮는 격자 중심점으로 호출해
원자료(JSON)를 data/source/egen/ 에 그대로 저장한다.

원자료 필드(공식 화면이 쓰는 값 그대로):
  TITLE 이름, CATEGORY 종류, CATEGORY1 응급의료기관 구분, TEL, ADDRROAD, LAT, LON,
  MONDAY..SUNDAY 요일별 진료시간, HOLIDAY 공휴일 진료시간, HOLIDAYYN 공휴일 진료 여부,
  MOONLIGHTYN 달빛어린이병원, EMOGERYN 응급실, OPN_BIGO 진료시간 비고,
  SUN_*_YON 일요일 주차별 운영 여부, EMOGUPDT 정보 갱신일시
"""
import json
import os
import time

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "data", "source", "egen")
URL = "https://www.e-gen.or.kr/egen/retrieve_hospital_list.do"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

# 천안시(36.68~36.94, 127.05~127.35)와 아산시(36.70~36.94, 126.83~127.10)를
# 반경 10km 로 덮는 격자. 화면의 반경 선택지는 1/3km 이지만 서버는 10km 까지 응답한다.
CENTERS = [
    (36.95, 126.87), (36.95, 127.02), (36.95, 127.17), (36.95, 127.32),
    (36.87, 126.87), (36.87, 127.02), (36.87, 127.17), (36.87, 127.32),
    (36.75, 126.87), (36.75, 127.02), (36.75, 127.17), (36.75, 127.32),
]


def fetch(lat, lon):
    data = {
        "lat": f"{lat:.4f}", "lon": f"{lon:.4f}", "radius": "10",
        "order": "accuracy", "currentPageNum": "1",
    }
    headers = {"User-Agent": UA, "Referer": "https://www.e-gen.or.kr/egen/search_hospital.do",
               "X-Requested-With": "XMLHttpRequest",
               "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"}
    res = requests.post(URL, data=data, headers=headers, timeout=90, verify=False)
    res.raise_for_status()
    return res.json()


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    merged = {}
    paging_total = 0
    for i, (lat, lon) in enumerate(CENTERS, 1):
        out = os.path.join(OUT_DIR, f"egen_{lat:.2f}_{lon:.2f}.json")
        payload = None
        if os.path.exists(out):
            try:
                payload = json.load(open(out, encoding="utf-8"))
            except ValueError:
                payload = None
        if payload is None:
            for attempt in range(3):
                try:
                    payload = fetch(lat, lon)
                    break
                except Exception as exc:  # noqa: BLE001
                    print(f"  retry {attempt + 1} {lat},{lon}: {exc}")
                    time.sleep(2)
            if payload is None:
                raise SystemExit(f"수집 실패: {lat},{lon}")
            json.dump(payload, open(out, "w", encoding="utf-8"), ensure_ascii=False)
            time.sleep(0.6)
        rows = payload.get("list") or []
        paging_total += payload.get("paging", {}).get("totalCount") or 0
        print(f"[{i}/{len(CENTERS)}] {lat},{lon} 반경10km → {len(rows)}곳")
        for row in rows:
            code = row.get("EMOGCODE")
            if not code:
                continue
            prev = merged.get(code)
            if prev is None or (row.get("DISTANCE2") or 99) < (prev.get("DISTANCE2") or 99):
                merged[code] = row
    print(f"중복 제거 후 고유 기관 {len(merged)}곳 (응답 합계 {paging_total})")
    json.dump(list(merged.values()), open(os.path.join(OUT_DIR, "egen_merged.json"), "w", encoding="utf-8"),
              ensure_ascii=False)


if __name__ == "__main__":
    main()
