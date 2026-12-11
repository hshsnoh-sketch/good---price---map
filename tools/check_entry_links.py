#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""URL 도달성 점검 — 응모 피드의 url/applyUrl이 실제로 열리는지 확인한다.

실행: python3 tools/check_entry_links.py data/daily-entries.json
"""
import json
import sys
import urllib.error
import urllib.request

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                    '(KHTML, like Gecko) Chrome/122.0 Safari/537.36',
      'Accept-Language': 'ko-KR,ko;q=0.9'}


def status(url):
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.geturl()
    except urllib.error.HTTPError as e:
        return e.code, url
    except Exception as e:  # noqa: BLE001
        return type(e).__name__, url


def main(path):
    feed = json.load(open(path, encoding='utf-8'))
    bad = 0
    for it in feed['items']:
        for key in ('url', 'applyUrl'):
            code, final = status(it[key])
            ok = code == 200
            if not ok:
                bad += 1
            print(('OK  ' if ok else 'FAIL') + f' {code} {it["id"]:42s} {key:8s} {final}')
    print(f'\n{len(feed["items"])}건 · 실패 {bad}')
    return 1 if bad else 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else 'data/daily-entries.json'))
