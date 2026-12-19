#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""응모 탭 스크린샷 — PC 1440 / 모바일 390·320 뷰포트를 찍어 눈으로 확인한다.

실행: LD_LIBRARY_PATH=/workspace/tmp/sysroot/usr/lib/x86_64-linux-gnu python3 tools/shots_entries.py
"""
import functools
import http.server
import os
import socketserver
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT.parent / 'previews'
OUT.mkdir(parents=True, exist_ok=True)
PORT = 8271


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main():
    httpd = serve()
    time.sleep(.3)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=['--no-sandbox', '--disable-dev-shm-usage'])
            for tag, w, h in (('pc1440', 1440, 1100), ('m390', 390, 900), ('m320', 320, 800)):
                ctx = browser.new_context(viewport={'width': w, 'height': h}, locale='ko-KR',
                                          device_scale_factor=1)
                page = ctx.new_page()
                page.goto(f'http://127.0.0.1:{PORT}/entries/index.html', wait_until='networkidle')
                page.wait_for_selector('.entry', timeout=15000)
                page.wait_for_timeout(300)
                path = OUT / f'entries-{tag}-{time.strftime("%Y%m%d")}.png'
                page.screenshot(path=str(path))
                info = page.evaluate('''() => ({
                    count: document.querySelectorAll('.entry').length,
                    sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,
                    updated: document.getElementById('updatedAt').textContent,
                    first: [...document.querySelectorAll('.entry')].slice(0,3).map(li => li.innerText.replace(/\\s+/g,' ').slice(0,90)),
                    completed: document.querySelectorAll('.entry.is-completed').length
                })''')
                print(tag, path, info)
                ctx.close()
            browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()


if __name__ == '__main__':
    main()
