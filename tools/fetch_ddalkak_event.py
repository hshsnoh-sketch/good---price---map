#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""딸깍 이벤트 페이지에서 응모 정보를 읽어 출력한다(검증용 임시 도구).

실행: python3 tools/fetch_ddalkak_event.py {slug} [{slug} ...]
"""
import re
import sys
import urllib.request

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                    '(KHTML, like Gecko) Chrome/122.0 Safari/537.36'}


def fetch(slug):
    url = 'https://ddalkak.work/events/' + slug
    req = urllib.request.Request(url, headers=UA)
    html = urllib.request.urlopen(req, timeout=30).read().decode('utf-8', 'replace')
    body = re.sub(r'(?s)<(script|style)[^>]*>.*?</\1>', ' ', html)
    text = re.sub(r'<[^>]+>', '\n', body)
    for a, b in ((r'&nbsp;', ' '), (r'&amp;', '&'), (r'&lt;', '<'), (r'&gt;', '>'),
                 (r'&#x27;|&quot;', "'")):
        text = re.sub(a, b, text)
    lines = [l.strip() for l in text.split('\n')]
    print('=' * 20, slug)
    print('\n'.join(l for l in lines if l))
    print()


if __name__ == '__main__':
    for s in sys.argv[1:]:
        fetch(s)
