#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OpenFreeMap Positron 벡터 스타일을 온화한 세이지 팔레트로 만듭니다."""
import json
import os
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = 'https://tiles.openfreemap.org/styles/positron'
OUTPUT = os.path.join(ROOT, 'map-style-warm-sage.json')

PALETTE = {
    'background': '#f4f2e8',
    'park': '#dce8d3',
    'water': '#d5e5df',
    'landcover': '#cadcc9',
    'residential': '#f2efe4',
    'building': '#e8e5d9',
    'building-outline': '#d5d0c3',
    'road-casing': '#d7d3c7',
    'road-inner': '#fffdf7',
    'road-subtle': '#ddd9cc',
    'waterway': '#bdd9d1',
    'rail': '#b8b5aa',
    'boundary': '#c4cbb9',
    'label': '#526956',
    'label-strong': '#354e3d',
    'label-water': '#50796f',
    'label-road': '#607566',
}


def paint(layer, key, value):
    layer.setdefault('paint', {})[key] = value


# 지명은 한글 우선. name:ko → name:nonlatin(한글 등 비라틴) → name:latin(로마자) → name:en → name.
# 원본 Positron은 name:latin을 먼저 보여 줘 'Cheonan-si / 천안시'처럼 영문이 앞섰습니다.
KOREAN_FIRST = [
    'coalesce',
    ['get', 'name:ko'],
    ['get', 'name:nonlatin'],
    ['get', 'name:latin'],
    ['get', 'name:en'],
    ['get', 'name'],
]


def koreanize_labels(style):
    """text-field가 영문(name:latin/name_en)을 앞세운 심볼 레이어를 한글 우선으로 바꿉니다."""
    changed = []
    for layer in style.get('layers', []):
        layout = layer.get('layout')
        if not isinstance(layout, dict) or 'text-field' not in layout:
            continue
        field = layout['text-field']
        raw = json.dumps(field, ensure_ascii=False)
        # 지명 레이어만 대상. 도로 번호(ref) 같은 표지는 그대로 둡니다.
        if 'name:latin' not in raw and 'name:nonlatin' not in raw and 'name_en' not in raw:
            continue
        layout['text-field'] = list(KOREAN_FIRST)
        changed.append(layer.get('id'))
    return changed


def main():
    req = urllib.request.Request(SOURCE, headers={'User-Agent': 'WarmSageMapReview/1.0'})
    with urllib.request.urlopen(req, timeout=30) as response:
        style = json.load(response)

    koreanized = koreanize_labels(style)

    style['name'] = 'Warm Sage · Cheonan & Asan'
    style['attribution'] = (
        '<a href="https://openfreemap.org/" target="_blank" rel="noopener">OpenFreeMap</a> '
        '© <a href="https://openmaptiles.org/" target="_blank" rel="noopener">OpenMapTiles</a> '
        '· Data from <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>'
    )

    for layer in style.get('layers', []):
        name = layer.get('id', '')
        kind = layer.get('type')
        if name == 'background':
            paint(layer, 'background-color', PALETTE['background'])
        elif name == 'park':
            paint(layer, 'fill-color', PALETTE['park'])
        elif name == 'water':
            paint(layer, 'fill-color', PALETTE['water'])
        elif name in ('landcover_ice_shelf', 'landcover_glacier'):
            paint(layer, 'fill-color', '#f3f1e7')
        elif name == 'landuse_residential':
            paint(layer, 'fill-color', PALETTE['residential'])
        elif name == 'landcover_wood':
            paint(layer, 'fill-color', PALETTE['landcover'])
        elif name in ('building', 'building_outline'):
            paint(layer, 'fill-color', PALETTE['building'])
            paint(layer, 'fill-outline-color', PALETTE['building-outline'])
        elif name in ('road_area_pier', 'road_pier'):
            paint(layer, 'fill-color' if kind == 'fill' else 'line-color', '#f1eee3')
        elif name in ('waterway', 'waterway_line'):
            paint(layer, 'line-color', PALETTE['waterway'])
        elif 'railway' in name:
            paint(layer, 'line-color', '#faf8f1' if 'dashline' in name else PALETTE['rail'])
        elif name.startswith('boundary'):
            paint(layer, 'line-color', PALETTE['boundary'])
        elif name.startswith(('highway_', 'tunnel_motorway_', 'bridge_')) and kind == 'line':
            if name.endswith('_casing'):
                paint(layer, 'line-color', PALETTE['road-casing'])
            elif name.endswith('_inner'):
                paint(layer, 'line-color', PALETTE['road-inner'])
            elif name.endswith('_subtle'):
                paint(layer, 'line-color', PALETTE['road-subtle'])
            elif name == 'highway_path':
                paint(layer, 'line-color', '#d4ddcf')
            elif name == 'highway_minor':
                paint(layer, 'line-color', '#fffdf7')
        if kind == 'symbol' and 'text-color' in layer.get('paint', {}):
            if 'water' in name or name.startswith('water_name'):
                color = PALETTE['label-water']
            elif name == 'highway-name-major':
                color = PALETTE['label-strong']
            elif name.startswith('highway-name'):
                color = PALETTE['label-road']
            elif name in ('label_city', 'label_city_capital', 'label_state', 'label_country_1'):
                color = PALETTE['label-strong']
            else:
                color = PALETTE['label']
            paint(layer, 'text-color', color)
            paint(layer, 'text-halo-color', 'rgba(255,253,247,0.97)')
            paint(layer, 'text-halo-width', 1.35)

    with open(OUTPUT, 'w', encoding='utf-8') as f:
        json.dump(style, f, ensure_ascii=False, separators=(',', ':'))
        f.write('\n')
    print(f'Wrote {OUTPUT} ({len(style.get("layers", []))} layers, 한글 우선 {len(koreanized)}개 지명 레이어)')
    for lid in koreanized:
        print('  ·', lid)


if __name__ == '__main__':
    main()
