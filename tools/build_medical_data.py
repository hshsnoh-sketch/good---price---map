#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""천안·아산 '병원·약국' 지도 데이터 생성 — 공식 원자료만 사용.

입력
- ER / MOON 상수          : 응급의료기관·달빛어린이병원 (공식 명단에서 옮겨 적은 값 + 카카오 좌표)
- pharm114_raw.json      : 대한약사회 휴일지킴이약국 공개 API 원본
- egen/egen_merged.json  : 응급의료포털 E-Gen 병원 찾기 원본(collect_egen_hospitals.py 수집)
출력
- data/medical_cheonansi.json
"""
import json
import os
import re
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "source", "pharm114_raw.json")
EGEN = os.path.join(ROOT, "data", "source", "egen", "egen_merged.json")
OUT = os.path.join(ROOT, "data", "medical_cheonansi.json")

# ── 응급의료기관: 충청남도 응급의료지원단 「응급의료기관 현황」(자료 추출일 2026.9.2)
# ── 24시간 운영: 천안시 보건소 응급실 현황(최종수정 2026-02), 충청남도 24시간 응급의료체계 안내(2026-02)
ER = [
    dict(name="단국대학교병원", city="천안시", district="동남구", address="충남 천안시 동남구 망향로 201",
         phone="041-550-7114", altPhone="1588-0063", kind="er", grade="권역응급의료센터",
         hours=["응급실 24시간 연중무휴"],
         note="권역응급의료센터. 응급실 직통 041-550-7114, 대표 1588-0063.",
         lat=36.841909, lng=127.172363, source="er"),
    dict(name="순천향대학교 부속 천안병원", city="천안시", district="동남구", address="충남 천안시 동남구 순천향6길 31",
         phone="041-570-2114", kind="er", grade="권역응급의료센터",
         hours=["응급실 24시간 연중무휴", "소아전문응급의료센터 운영"],
         note="권역응급의료센터이자 천안시 소아전문응급의료센터(041-570-3911)입니다.",
         lat=36.803404, lng=127.135970, source="er"),
    dict(name="천안충무병원", city="천안시", district="서북구", address="충남 천안시 서북구 다가말3길 8",
         phone="041-570-7555", kind="er", grade="지역응급의료센터",
         hours=["응급실 24시간 연중무휴"], note="응급진료센터 041-570-7519.",
         lat=36.797380, lng=127.131587, source="er"),
    dict(name="충청남도 천안의료원", city="천안시", district="동남구", address="충남 천안시 동남구 충절로 537",
         phone="041-570-7200", kind="er", grade="지역응급의료기관",
         hours=["응급실 24시간 연중무휴"], note="응급실 041-570-7119.",
         lat=36.775663, lng=127.179153, source="er"),
    dict(name="나은필병원", city="천안시", district="동남구", address="충남 천안시 동남구 만남로 64",
         phone="041-417-0001", kind="er", grade="응급의료시설",
         hours=["응급실 24시간 연중무휴"], note="법정 응급의료기관은 아니고 응급의료시설로 지정된 병원입니다.",
         lat=36.819150, lng=127.159326, source="er"),
    dict(name="아산충무병원", city="아산시", district="", address="충남 아산시 문화로 381",
         phone="041-536-6666", kind="er moonlight", grade="지역응급의료센터",
         hours=["응급실 24시간 연중무휴", "달빛어린이병원 평일 18:00~23:00", "달빛어린이병원 토 08:30~18:00",
                "달빛어린이병원 일·공휴일 09:00~18:00"],
         note="응급실은 365일 24시간이고, 소아 경증은 달빛어린이병원(041-536-6678)에서 봅니다. 설·추석 당일은 달빛어린이병원 휴진.",
         lat=36.779311, lng=127.020043, source="er"),
    dict(name="현대병원", city="아산시", district="", address="충남 아산시 온천대로 1442",
         phone="041-546-3636", kind="er", grade="지역응급의료기관",
         hours=["응급실 24시간 연중무휴"], note="응급실 041-546-7744. 2025-11-17 온천대로 1442로 이전한 주소입니다.",
         lat=36.782437, lng=126.998217, source="er"),
]

# 달빛어린이병원: E-Gen 달빛어린이병원 목록(2026.12 기준 전국 157곳) 충남 천안·아산 4곳 +
# 운영시간은 천안시 서북구보건소 안내, 아산충무병원 공지(2026-11-09 시행), 신도시이진병원 홈페이지
MOON = [
    dict(name="두정이진병원", city="천안시", district="서북구", address="충남 천안시 서북구 동서대로 65",
         phone="041-562-2021", kind="moonlight", grade="달빛어린이병원",
         hours=["평일 08:30~23:00", "토 08:30~18:00", "일 08:30~18:00"],
         note="천안시 서북구보건소가 안내하는 달빛어린이병원입니다. 공휴일 세부 시간은 병원에 확인하세요.",
         lat=36.826067, lng=127.130613, source="moon"),
    dict(name="김종인소아청소년과의원", city="천안시", district="서북구", address="충남 천안시 서북구 충무로 174",
         phone="041-577-3373", kind="moonlight", grade="달빛어린이병원",
         hours=["평일 08:30~23:00", "토 08:30~18:00", "일 09:00~18:00", "점심 13:00~14:00"],
         note="천안시 서북구보건소 안내 기준입니다. 공휴일도 09:00~18:00 진료로 게시되어 있습니다.",
         lat=36.794091, lng=127.126750, source="moon"),
    dict(name="신도시이진병원", city="아산시", district="", address="충남 아산시 배방읍 희망로46번길 45-9",
         phone="041-546-9800", kind="moonlight", grade="달빛어린이병원",
         hours=["월~금 09:00~23:00", "토 09:00~22:00", "일 09:00~18:00", "점심 13:00~14:00"],
         note="병원 홈페이지에 게시된 진료시간입니다. 공휴일은 09:00~18:00으로 안내됩니다.",
         lat=36.789670, lng=127.107354, source="moon"),
]

HOSPITAL_SOURCES = {
    "er": dict(label="충남 응급의료지원단 「응급의료기관 현황」(자료 추출일 2026.9.2)",
               url="https://chnet4u.org/?page_id=43",
               extra=[("천안시 보건소 응급실 현황", "https://www.cheonan.go.kr/dhealth/sub02_06_01.do"),
                      ("충청남도 24시간 응급의료체계 안내", "https://www.chungnam.go.kr/cnportal/media/article/view.do?articleNo=MD0003334210&menuNo=500170")]),
    "moon": dict(label="응급의료포털 E-Gen 달빛어린이병원 목록(2026.12)",
                 url="https://www.e-gen.or.kr/moonlight/main.do",
                 extra=[("천안시 서북구보건소 달빛어린이병원 운영", "https://www.cheonan.go.kr/shealth/sub03_18.do"),
                        ("아산충무병원 달빛어린이병원 진료시간 변경 안내(2026-11-04)", "https://asancm.co.kr/board/notice/741/")]),
}
PHARM_SOURCE = dict(label="대한약사회 휴일지킴이약국(팜114) 공개 데이터",
                    url="https://www.pharm114.or.kr/main/",
                    extra=[("천안시 보건소 공공심야약국 운영", "https://mng.cheonan.go.kr/dhealth/sub03_17.do")])
EGEN_SOURCE = dict(label="응급의료포털 E-Gen 병원·약국 찾기(중앙응급의료센터, 2026.12 조회)",
                   url="https://www.e-gen.or.kr/egen/search_hospital.do",
                   extra=[("E-Gen 달빛어린이병원", "https://www.e-gen.or.kr/moonlight/main.do"),
                          ("천안시 보건소 휴일·야간 진료 안내", "https://www.cheonan.go.kr/dhealth/sub02_06_01.do")])

# ── 휴일·야간 진료 병·의원 (E-Gen 병원 찾기 원자료) ──
# E-Gen 은 요일별(MONDAY~SUNDAY)·공휴일(HOLIDAY) 진료시간과 HOLIDAYYN 을 기관별로 등록해 둔다.
# 아래 기준으로 '일요일·공휴일 진료' 또는 '평일 20시 이후까지 진료'가 원자료에 있는 기관만 담는다.
NIGHT_CUTOFF = 20 * 60  # 평일 마감 20:00 이후 = 야간 진료
SKIP_CATEGORIES = {"요양병원", "정신병원", "보건소", "보건지소", "보건진료소", "보건의료원"}
# 기관 이름에 들어 있는 진료과목만 표시한다(원자료에 진료과 필드가 없어 이름에서 확인되는 값만 씀).
SPECIALTY_TOKENS = [
    ("소아청소년과", "소아청소년과"), ("소아과", "소아청소년과"), ("이비인후과", "이비인후과"),
    ("정형외과", "정형외과"), ("신경외과", "신경외과"), ("흉부외과", "흉부외과"),
    ("성형외과", "성형외과"), ("가정의학과", "가정의학과"), ("재활의학과", "재활의학과"),
    ("마취통증의학과", "마취통증의학과"), ("정신건강의학과", "정신건강의학과"), ("신경과", "신경과"),
    ("피부과", "피부과"), ("비뇨의학과", "비뇨의학과"), ("비뇨기과", "비뇨의학과"),
    ("산부인과", "산부인과"), ("안과", "안과"), ("결핵과", "결핵과"),
    ("한방내과", "한방내과"), ("내과", "내과"), ("외과", "외과"),
]
DAY_KEYS = (("월", "MONDAY"), ("화", "TUESDAY"), ("수", "WEDNESDAY"), ("목", "THURSDAY"), ("금", "FRIDAY"))


def format_phone(raw):
    digits = re.sub(r"\D", "", str(raw or ""))
    if not digits:
        return ""
    if digits.startswith("02"):
        parts = [digits[:2], digits[2:-4], digits[-4:]] if len(digits) > 7 else [digits]
    elif digits.startswith("0"):
        parts = [digits[:3], digits[3:-4], digits[-4:]] if len(digits) > 7 else [digits]
    else:
        return digits
    return "-".join(p for p in parts if p)


def split_region(address):
    if "천안시" in address:
        return "천안시", ("서북구" if "서북구" in address else "동남구" if "동남구" in address else "")
    if "아산시" in address:
        return "아산시", ""
    return "", ""


def clean_address(addr1, addr2, name):
    base = re.sub(r"\s+", " ", str(addr1 or "")).strip()
    base = re.sub(r"^(충청남도|충남)\s*", "", base)
    extra = re.sub(r"\s+", " ", str(addr2 or "")).strip()
    extra = extra.replace(name, "").strip(" ,()")
    if extra and extra != name and extra not in base and not re.fullmatch(r"[가-힣A-Za-z0-9]+약국", extra):
        base = f"{base} {extra}"
    return f"충남 {base}".strip()


def fmt_hm(value):
    text = str(value or "").strip()
    if not text:
        return ""
    if text.startswith("25:"):
        return "익일 01" + text[2:]
    return text


def pharmacy_rows():
    raw = json.load(open(RAW, encoding="utf-8"))
    listing = {x["pharmacyCode"]: x for x in raw["list"]}
    detail = raw["detail"]
    rows = []
    for code, item in listing.items():
        info = (detail.get(code) or {}).get("pharmInfo") or {}
        sunday = [s for s in (detail.get(code) or {}).get("sundayList") or [] if s.get("isOpen") == "Y"]
        holidays = [s for s in (detail.get(code) or {}).get("holidayList") or [] if s.get("isOpen") == "Y"]
        public_midnight = item.get("publicMidnightYn") == "Y"
        if not public_midnight and not sunday and not holidays:
            continue
        name = item["employmentName"].strip()
        address = clean_address(item.get("employmentAddress1"), item.get("employmentAddress2"), name)
        city, district = split_region(address)
        if not city:
            continue
        kinds = []
        hours = []
        if public_midnight:
            kinds.append("midnight")
            hours.append("심야 22:00~익일 01:00")
            hours.append("연중무휴 운영")
        sunday_real = [s for s in sunday if (s.get("startTime") not in (None, "00:00") or s.get("endTime") not in (None, "00:00"))]
        if sunday_real:
            s = sunday_real[0]
            hours.append(f"일요일 {fmt_hm(s.get('startTime'))}~{fmt_hm(s.get('endTime'))}")
        elif sunday:
            hours.append("일요일 운영 등록 · 시간 미확인")
        if sunday or holidays:
            kinds.append("holiday")
        if holidays and not sunday_real:
            h = holidays[0]
            label = f"{h.get('startTime')}~{h.get('endTime')}" if h.get("startTime") else "시간 미확인"
            hours.append(f"공휴일({str(h.get('date'))[5:].replace('-', '/')} {h.get('dateName') or ''}) {label}".replace(" )", ")"))
        upcoming = ""
        for h in holidays:
            if h.get("date") == "2026-12-25" and h.get("startTime"):
                upcoming = f"12/25(성탄절) {fmt_hm(h['startTime'])}~{fmt_hm(h['endTime'])}"
                break
        updated = ""
        for group in (sunday_real, holidays):
            for s in group:
                stamp = str(s.get("updateDt") or "")[:10]
                if stamp > updated:
                    updated = stamp
        lat, lng = item.get("coordinateX"), item.get("coordinateY")
        try:
            lat, lng = float(lat), float(lng)
        except (TypeError, ValueError):
            lat = lng = None
        note_parts = []
        if upcoming:
            note_parts.append(upcoming)
        if updated:
            note_parts.append(f"약사회 등록 갱신 {updated}")
        rows.append(dict(
            id=f"ph-{code}", name=name, kinds=kinds, city=city, district=district, address=address,
            phone=format_phone(item.get("employmentPhone")), hours=hours,
            note=" · ".join(note_parts), lat=lat, lng=lng,
            grade="공공심야약국" if public_midnight else "휴일지킴이약국",
            source="pharmacy", updated=updated, stale=bool(updated and updated < "2025-12-01"),
        ))
    return rows


def _minutes(value):
    """'09:00~18:00' → (540, 1080). 값이 없거나 형식이 다르면 None."""
    if not value or "~" not in str(value):
        return None
    start, end = str(value).split("~")[:2]
    try:
        return int(start[:2]) * 60 + int(start[3:]), int(end[:2]) * 60 + int(end[3:])
    except ValueError:
        return None


def _hours_text(value):
    if value == "00:00~24:00":
        return "24시간"
    return str(value or "")


def _weekday_hours(row):
    """월~금 진료시간을 같은 시간끼리 묶어 '월~목 09:00~18:00' 형태로 만든다."""
    names = [day for day, _ in DAY_KEYS]
    groups = {}  # 시간문구 → [요일들]
    for day, key in DAY_KEYS:
        value = row.get(key)
        text = _hours_text(value) if _minutes(value) else ""
        groups.setdefault((text != "", text), []).append(day)
    out = [(names.index(days[0]), text, days) for (_, text), days in groups.items() if text]
    result = []
    for _, text, days in sorted(out):
        idx = [names.index(d) for d in days]
        if len(days) == 1:
            label = days[0]
        elif len(days) == 2:
            label = "·".join(days)
        elif idx[-1] - idx[0] == len(days) - 1:
            label = f"{days[0]}~{days[-1]}"
        else:
            label = "·".join(days)
        result.append(f"{label} {text}")
    return result


def _sunday_weeks(row):
    flags = [("1", "SUN_FRT_YON"), ("2", "SUN_SCD_YON"), ("3", "SUN_THI_YON"), ("4", "SUN_FUR_YON"), ("5", "SUN_FIF_YON")]
    on = [w for w, key in flags if row.get(key) == "Y"]
    if len(on) == 5:
        return ""
    return "·".join(on) + "주 일요일 진료" if on else ""


def _dong(address, city, district):
    """주소에서 읍·면·동 이름을 뽑아 같은 이름의 다른 지점을 구분한다."""
    ahead = address.replace("충청남도", "").replace(city, " ")
    matches = re.findall(r"([가-힣]+(?:읍|면|동))", ahead)
    if not matches:
        return city
    return f"{city[:2]} {matches[-1]}"


def egen_rows(existing_names):
    """E-Gen 병원 찾기 원자료에서 휴일·야간 진료 병·의원을 만든다."""
    if not os.path.exists(EGEN):
        return []
    raw = json.load(open(EGEN, encoding="utf-8"))
    rows = []
    for item in raw:
        address = re.sub(r"\s+", " ", str(item.get("ADDRROAD") or "")).strip()
        if "천안시" not in address and "아산시" not in address:
            continue
        if item.get("CATEGORY2") in SKIP_CATEGORIES:
            continue
        name = re.sub(r"\s+", "", str(item.get("TITLE") or ""))
        if not name or name in existing_names:
            continue
        sunday = _minutes(item.get("SUNDAY"))
        holiday = _minutes(item.get("HOLIDAY")) if item.get("HOLIDAYYN") == "Y" else None
        weekday_ends = [_minutes(item.get(key)) for _, key in DAY_KEYS]
        weekday_ends = [end for pair in weekday_ends if pair for end in [pair[1]]]
        last = max(weekday_ends) if weekday_ends else None
        night = last is not None and NIGHT_CUTOFF <= last < 24 * 60
        if not (sunday or holiday or night):
            continue
        hours = []
        if sunday:
            hours.append(f"일요일 {_hours_text(item.get('SUNDAY'))}")
        if holiday:
            hours.append(f"공휴일 {_hours_text(item.get('HOLIDAY'))}")
        hours.extend(_weekday_hours(item))
        saturday = item.get("SATURDAY")
        if _minutes(saturday):
            hours.append(f"토 {_hours_text(saturday)}")
        note = re.sub(r"\s+", " ", str(item.get("OPN_BIGO") or "").replace("\r", " ").replace("\n", " ")).strip(" ·")
        weeks = _sunday_weeks(item) if sunday else ""
        if weeks:
            note = (note + " · " + weeks).strip(" ·")
        city, district = split_region(address)
        category = str(item.get("CATEGORY2") or "")
        specialty = ""
        for token, label in SPECIALTY_TOKENS:
            if token in name:
                specialty = label
                break
        if not specialty:
            specialty = "치과" if "치과" in category else "한방" if "한" in category else ""
        stamp = str(item.get("EMOGUPDT") or "")[:8]
        updated = f"{stamp[:4]}.{stamp[4:6]}" if len(stamp) == 8 else ""
        try:
            lat, lng = float(item.get("LAT")), float(item.get("LON"))
        except (TypeError, ValueError):
            lat = lng = None
        labels = [t for t, ok in (("일요일", sunday), ("공휴일", holiday), ("야간", night)) if ok]
        rows.append(dict(
            id=f"eg-{item.get('EMOGCODE')}", name=str(item.get("TITLE")).strip(), kinds=["night"],
            city=city, district=district,
            address=re.sub(r"^충청남도", "충남", address), phone=format_phone(item.get("TEL")),
            hours=hours, note=note,
            grade="휴일·야간 진료(" + "·".join(labels) + ")",
            specialty=specialty, category=category, updated=updated,
            lat=lat, lng=lng, source="egen", _dong=_dong(address, city, district),
        ))
    # 같은 이름의 다른 지점(천안·아산 각 1곳)은 동네를 붙여 구분하고, 목록에서 뺄 정보는 남기지 않는다.
    counts = {}
    for row in rows:
        counts[re.sub(r"\s+", "", row["name"])] = counts.get(re.sub(r"\s+", "", row["name"]), 0) + 1
    for row in rows:
        if counts[re.sub(r"\s+", "", row["name"])] > 1:
            row["name"] = f"{row['name']} ({row['_dong']})"
        row.pop("_dong", None)
    return rows


def hospital_rows():
    rows = []
    for group in (ER, MOON):
        for i, src in enumerate(group):
            item = dict(src)
            item["id"] = f"{src['source']}-{i}"
            item["kinds"] = src["kind"].split()
            item.pop("kind", None)
            rows.append(item)
    return rows


def main():
    hospitals = hospital_rows()
    pharmacies = pharmacy_rows()
    # 같은 이름·주소 중복 제거(응급실+달빛이 한 병원인 경우는 이미 합쳐 둠)
    seen, items = set(), []
    for row in hospitals + pharmacies:
        key = (row["name"], row["address"])
        if key in seen:
            continue
        seen.add(key)
        items.append(row)

    # 휴일·야간 병·의원: 응급실·달빛어린이병원·약국으로 이미 담은 기관은 기존 분류를 그대로 둔다.
    existing = {re.sub(r"\s+", "", r["name"]) for r in items}
    night_items = egen_rows(existing)
    items.extend(night_items)

    grade_rank = {"권역응급의료센터": 0, "지역응급의료센터": 1, "지역응급의료기관": 2, "응급의료시설": 3, "달빛어린이병원": 0}
    for row in items:
        row["rank"] = grade_rank.get(row.get("grade"), 9) if row["source"] != "pharmacy" else 9
        if row.get("lat") is not None:
            row["coordSource"] = ("카카오맵 장소 좌표" if row["source"] not in ("pharmacy", "egen")
                                  else "대한약사회 등록 좌표" if row["source"] == "pharmacy" else "E-Gen 등록 좌표")
        else:
            row["coordSource"] = "좌표 미확인(목록에만 표시)"
        if row["source"] == "egen":
            row["sourceInfo"] = EGEN_SOURCE
        elif row["source"] in HOSPITAL_SOURCES:
            row["sourceInfo"] = HOSPITAL_SOURCES[row["source"]]
        else:
            row["sourceInfo"] = PHARM_SOURCE

    counts = {
        "er": sum(1 for r in items if "er" in r["kinds"]),
        "moonlight": sum(1 for r in items if "moonlight" in r["kinds"]),
        "night": sum(1 for r in items if "night" in r["kinds"]),
        "midnight": sum(1 for r in items if "midnight" in r["kinds"]),
        "holiday": sum(1 for r in items if "holiday" in r["kinds"]),
        "pharmacy": sum(1 for r in items if "midnight" in r["kinds"] or "holiday" in r["kinds"]),
        "cheonan": sum(1 for r in items if r["city"] == "천안시"),
        "asan": sum(1 for r in items if r["city"] == "아산시"),
        "total": len(items),
    }
    data = {
        "version": "v1.1",
        "asOf": "2026.12",
        "generatedAt": time.strftime("%Y-%m-%d"),
        "counts": counts,
        "items": items,
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    print(json.dumps(counts, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
