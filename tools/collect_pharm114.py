#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""대한약사회 휴일지킴이약국(pharm114.or.kr) 공개 API에서 천안시·아산시 약국 원자료를 수집한다.

- 목록: POST /api/pharm/v1/getPharmList  {pageNum, sido, gugun}
- 상세: POST /api/pharm/v1/getPharmInfo  {pharmacyCode}
수집 결과는 pharm114_raw.json 에 그대로 저장한다(가공 없음).
"""
import json
import time
import urllib.request

BASE = "https://pharm114.or.kr"
HEAD = {
    "Content-Type": "application/json",
    "Origin": "https://www.pharm114.or.kr",
    "Referer": "https://www.pharm114.or.kr/",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
}
REGIONS = [("충남", "천안시 동남구"), ("충남", "천안시 서북구"), ("충남", "아산시")]


def post(path, payload, tries=3):
    data = json.dumps(payload, ensure_ascii=False).encode()
    last = None
    for _ in range(tries):
        try:
            req = urllib.request.Request(BASE + path, data=data, headers=HEAD, method="POST")
            with urllib.request.urlopen(req, timeout=25) as res:
                return json.loads(res.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(1.2)
    raise RuntimeError(f"{path} 실패: {last}")


def main():
    rows = {}
    for sido, gugun in REGIONS:
        page = 1
        while True:
            res = post("/api/pharm/v1/getPharmList", {"pageNum": page, "sido": sido, "gugun": gugun})
            items = res.get("pharmList") or []
            for item in items:
                key = item["pharmacyCode"]
                item["_gugunQuery"] = gugun
                rows.setdefault(key, item)
            total_page = (res.get("paginate") or {}).get("totalPage") or 0
            print(f"{gugun} p{page}/{total_page}: {len(items)} (누적 {len(rows)})", flush=True)
            if page >= total_page:
                break
            page += 1
            time.sleep(0.3)

    details = {}
    for i, key in enumerate(list(rows), 1):
        details[key] = post("/api/pharm/v1/getPharmInfo", {"pharmacyCode": key})
        if i % 25 == 0:
            print(f"상세 {i}/{len(rows)}", flush=True)
        time.sleep(0.08)

    out = {"source": "대한약사회 휴일지킴이약국 pharm114.or.kr 공개 API", "collectedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           "regions": [g for _, g in REGIONS], "list": list(rows.values()), "detail": details}
    with open("pharm114_raw.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print("saved", len(rows), "pharmacies")


if __name__ == "__main__":
    main()
