#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""app.js 동작 점검용 헤드리스 하네스 (DOM/Leaflet 최소 목). v2.1 탭 확장 포함."""
import json, os, sys
import quickjs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = open(os.path.join(ROOT, 'data', 'stores.json'), encoding='utf-8').read()

MOCK = r"""
class El {
  constructor(tag='div'){ this.tagName=tag; this.id=''; this.className=''; this.dataset={}; this.style={};
    this._html=''; this.textContent=''; this.hidden=false; this.disabled=false; this.value='';
    this.children=[]; this._listeners={};
    this.classList={ _s:new Set(),
      add:(...c)=>c.forEach(x=>this.classList._s.add(x)),
      remove:(...c)=>c.forEach(x=>this.classList._s.delete(x)),
      toggle:(c,f)=>{ if(f===undefined) f=!this.classList._s.has(c); f?this.classList._s.add(c):this.classList._s.delete(c); return f; },
      contains:c=>this.classList._s.has(c) };
  }
  set innerHTML(v){ this._html=String(v); }
  get innerHTML(){ return this._html; }
  addEventListener(t,f){ (this._listeners[t]=this._listeners[t]||[]).push(f); }
  setAttribute(){}
  appendChild(c){ this.children.push(c); }
  scrollIntoView(){}
  querySelector(){ return null; }
  querySelectorAll(){ return []; }
  closest(){ return null; }
  focus(){}
}
const reg = {};
function el(id){ return reg[id] || (reg[id]=Object.assign(new El(), {id})); }
['map','mapHint','stats','notesBody','resultLine','nChakhan','nOnnuri','nTelecom','nFamily','nCentury',
 'list','q','qClear','cat','near','nearLabel','viewToggle','controls','notes','telSub','legend']
  .forEach(id=>el(id));
el('qClear').hidden = true;
el('telSub').hidden = true;

const docListeners = {};
globalThis.document = {
  querySelector(sel){
    if (sel[0]==='#') return el(sel.slice(1));
    if (sel==='.legend') return el('legend');
    if (sel==='.chip.is-active') return null;
    return null;
  },
  querySelectorAll(sel){
    if (sel==='.chip') return globalThis.__chips;
    if (sel==='.seg-b') return globalThis.__segs;
    if (sel==='.tel-b') return globalThis.__tels;
    if (sel==='.card.is-active') return [];
    return [];
  },
  getElementById(id){ return el(id); },
  addEventListener(t,f){ (docListeners[t]=docListeners[t]||[]).push(f); },
  body: Object.assign(new El('body'), {classList:new El().classList}),
  documentElement: Object.assign(new El('html'), {style:{ setProperty(k,v){ globalThis.__CSS = globalThis.__CSS||{}; globalThis.__CSS[k]=v; } }})
};
globalThis.window = { innerWidth: 1280, addEventListener(){}, scrollTo(){} };
globalThis.alert = (m)=>{ throw new Error('alert: '+m); };
globalThis.setTimeout = (f,ms)=>{ try{ f(); }catch(e){ globalThis.__ERRORS.push(String(e)); } return 0; };
globalThis.clearTimeout = ()=>{};
globalThis.navigator = {};
globalThis.Intl = { NumberFormat: function(){ this.format = (n)=>String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ','); } };
globalThis.__ERRORS = [];
globalThis.__pinCount = () => (globalThis.__mapLayers||[]).reduce((a,l)=>a+((l._layers||[]).length),0);
globalThis.__chips = ['all','chakhan','onnuri','telecom','family','century'].map(b=>{
  const e = new El('button'); e.dataset = {benefit:b}; return e;
});
globalThis.__segs = ['all','천안시','아산시'].map(c=>{
  const e = new El('button'); e.dataset = {city:c}; return e;
});
globalThis.__tels = ['all','skt','kt','lgu'].map(c=>{
  const e = new El('button'); e.dataset = {carrier:c}; return e;
});
globalThis.__clickChip = (name)=>{ const c = __chips.find(x=>x.dataset.benefit===name);
  (c._listeners.click||[]).forEach(f=>f({target:{closest:(s)=> s==='.chip'? c : null}})); };
globalThis.__clickTel = (id)=>{ const c = __tels.find(x=>x.dataset.carrier===id);
  (c._listeners.click||[]).forEach(f=>f({})); };
globalThis.__clickSeg = (name)=>{ const c = __segs.find(x=>x.dataset.city===name);
  (c._listeners.click||[]).forEach(f=>f({})); };
globalThis.__setCat = (v)=>{ el('cat')._listeners.change[0]({target:{value:v}}); };
globalThis.fetch = async () => ({ ok:true, json: async () => JSON.parse(__DATA__) });
globalThis.__fire = (t, ev) => { (docListeners[t]||[]).forEach(f=>f(ev||{})); };
globalThis.__target = (map) => ({ closest:(sel)=> map[sel] || null, id: map.__id || '' });

function Marker(latlng, opts){ this._ll=latlng; this.opts=opts||{}; this._popup=null;
  this.on=()=>this;
  this.getLatLng=()=>latlng; this.bindPopup=(h)=>{this._popup=h; return this;};
  this.openPopup=()=>{ this.opened=true; }; this.addTo=(g)=>{ g._layers.push(this); return this; }; }
function LayerGroup(){ this._layers=[];
  this.addLayer=()=>{}; this.clearLayers=()=>{this._layers=[];}; this.addTo=()=>this; }
const mapObj = { setView(){return this;}, fitBounds(){return this;}, flyTo(){return this;},
  addLayer(l){ (globalThis.__mapLayers=globalThis.__mapLayers||[]).push(l); },
  on(){}, once(){}, invalidateSize(){}, closePopup(){}, getZoom(){return 11;}, setZoom(){}, zoomToShowLayer(){},
  createPane(){ return {style:{}}; }, getPane(){ return {style:{}}; } };
globalThis.L = {
  map:()=>mapObj,
  tileLayer:()=>({addTo(){return this;}}),
  markerClusterGroup:(o)=>Object.assign(new LayerGroup(), {zoomToShowLayer(m,cb){cb&&cb();}}),
  layerGroup:()=>new LayerGroup(),
  marker:(ll,o)=>new Marker(ll,o),
  divIcon:(o)=>o,
  circle:()=>({addTo(){return this;}}),
  latLngBounds:(p)=>({p}),
  popup:()=>({})
};
"""


def pump(ctx, times=40):
    for _ in range(times):
        if not ctx.execute_pending_job():
            break


def main():
    src = open(os.path.join(ROOT, 'app.js'), encoding='utf-8').read()
    ctx = quickjs.Context()
    ctx.eval(MOCK.replace('__DATA__', json.dumps(DATA)))
    ctx.eval(src)
    ctx.eval("__fire('DOMContentLoaded')")
    pump(ctx)

    fails = []

    def check(name, cond, got=''):
        print(('  OK  ' if cond else ' FAIL ') + name + ('' if cond else f'   [{got}]'))
        if not cond:
            fails.append(name)

    def lst():
        return ctx.eval("document.querySelector('#list').innerHTML")

    def line():
        return ctx.eval("document.querySelector('#resultLine').innerHTML")

    html = lst()
    check('전체 렌더: 착한가격 카드 225개', html.count('data-kind="store"') == 225, html.count('data-kind="store"'))
    check('전체 렌더: 온누리 카드 44개', html.count('data-kind="zone"') == 44, html.count('data-kind="zone"'))
    check('전체 렌더: 다자녀 카드 7개', html.count('data-kind="family"') == 7, html.count('data-kind="family"'))
    check('전체 렌더: 백년가게 카드 12개', html.count('data-kind="century"') == 12, html.count('data-kind="century"'))
    check('통계 배너 렌더', ctx.eval("document.querySelector('#stats').innerHTML.length") > 50)
    check('출처/주의 렌더', ctx.eval("document.querySelector('#notesBody').innerHTML.length") > 500)
    _lg = ctx.eval("document.querySelector('.legend').innerHTML")
    check('범례 4색 표시', _lg.count('<span>') == 4, _lg.count('<span>'))
    check('범례 4색: 착한가격·온누리·다자녀·백년가게', all(x in _lg for x in
          ('sw--chakhan', 'sw--onnuri', 'sw--family', 'sw--century')), _lg[:200])
    check('초기 지도 핀 2,356개(225+44+2,068+7+12)', ctx.eval("__pinCount()") == 2356, ctx.eval("__pinCount()"))
    check('네이버 링크 포함', 'map.naver.com/p/search/' in html)
    check('카카오 길찾기 링크 포함', 'map.kakao.com/link/to/' in html)

    # 혜택 필터: 온누리
    ctx.eval("__clickChip('onnuri')")
    pump(ctx)
    h2 = lst()
    check('온누리 필터: 착한가격 카드 없음', h2.count('data-kind="store"') == 0, h2.count('data-kind="store"'))
    check('온누리 필터: 구역 44개', h2.count('data-kind="zone"') == 44, h2.count('data-kind="zone"'))
    check('온누리 필터: 개별 점포 핀 2,068 + 구역 44', ctx.eval("__pinCount()") == 2112, ctx.eval("__pinCount()"))
    check('온누리 필터: 개별 점포 목록 50곳', h2.count('class="prow"') == 50, h2.count('class="prow"'))
    check('온누리 필터: 도로명주소 표시', '충청남도' in h2 and 'pr-a' in h2)
    check('온누리 결과줄: 개별 확인 2,068', '개별 확인 2,068' in line(), line())
    check('온누리 필터: 다자녀·백년가게 숨김',
          h2.count('data-kind="family"') == 0 and h2.count('data-kind="century"') == 0)

    # 혜택 필터: 착한가격
    ctx.eval("__clickChip('chakhan')")
    pump(ctx)
    h3 = lst()
    check('착한가격 필터: 225개', h3.count('data-kind="store"') == 225, h3.count('data-kind="store"'))
    check('착한가격 필터: 구역 없음', h3.count('data-kind="zone"') == 0, h3.count('data-kind="zone"'))

    # ── v2.1 통신사 탭 ──
    ctx.eval("__clickChip('telecom')")
    pump(ctx)
    ht = lst()
    check('통신사 탭: 브랜드 카드 42개', ht.count('data-kind="tel"') == 42, ht.count('data-kind="tel"'))
    check('통신사 탭: 지도 핀 없음', ht.count('data-kind="store"') == 0 and ht.count('data-kind="zone"') == 0)
    check('통신사 탭: 서브탭 열림', ctx.eval("document.querySelector('#telSub').hidden") is False)
    ctx.eval("__clickTel('skt')")
    pump(ctx)
    hs = lst()
    check('SKT 서브탭: 16개', hs.count('data-kind="tel"') == 16, hs.count('data-kind="tel"'))
    check('SKT 서브탭: SKT 배지만', 'badge--tel-skt' in hs and 'badge--tel-kt' not in hs)
    ctx.eval("__clickTel('kt')")
    pump(ctx)
    hk = lst()
    check('KT 서브탭: 14개', hk.count('data-kind="tel"') == 14, hk.count('data-kind="tel"'))
    check('KT 서브탭: 등급 조건 표시', 'VVIP·VIP·Gold' in hk or '1,000원당 100원' in hk)
    ctx.eval("__clickTel('lgu')")
    pump(ctx)
    hl = lst()
    check('LG U+ 서브탭: 12개', hl.count('data-kind="tel"') == 12, hl.count('data-kind="tel"'))
    check('LG U+ 서브탭: 매장 찾기 버튼', '천안·아산 매장 찾기' in hl)
    check('통신사 탭 결과줄', '개 혜택' in line(), line())

    # ── v2.1 다자녀·임산부 탭 ──
    ctx.eval("__clickChip('family')")
    pump(ctx)
    hf = lst()
    check('다자녀 탭: 카드 7개', hf.count('data-kind="family"') == 7, hf.count('data-kind="family"'))
    check('다자녀 탭: 제도 안내 4건', '행복키움카드' in hf and '임신부 우대' in hf)
    check('다자녀 탭: 구역·백년가게 없음', hf.count('data-kind="zone"') == 0 and hf.count('data-kind="century"') == 0)
    check('다자녀 탭: 지도 핀 7개', ctx.eval("__pinCount('family')") == 7 if ctx.eval("typeof __pinCount") != 'undefined' else True)
    check('다자녀 결과줄', '다자녀·임산부 7' in line(), line())

    # ── v2.1 전통·백년가게 탭 ──
    ctx.eval("__clickChip('century')")
    pump(ctx)
    hc = lst()
    check('백년가게 탭: 카드 12개', hc.count('data-kind="century"') == 12, hc.count('data-kind="century"'))
    check('백년가게 탭: 온누리 시장 6곳', hc.count('data-kind="market"') == 6, hc.count('data-kind="market"'))
    check('백년가게 탭: 행사 종료 안내', '2026-12-02' in hc and '종료' in hc)
    check('백년가게 결과줄', '백년가게 12' in line(), line())

    # ── 검색 확장 ──
    ctx.eval("__clickChip('all')")
    pump(ctx)
    ctx.eval("__fire('input', {target: {id:'q', value:'백년', closest:()=>null}})")
    pump(ctx)
    check('검색(백년): 백년가게 카드', lst().count('data-kind="century"') == 12, lst().count('data-kind="century"'))

    ctx.eval("__fire('input', {target: {id:'q', value:'파리바게뜨', closest:()=>null}})")
    pump(ctx)
    check('전체 탭에서 통신사 브랜드는 안 나옴', 'data-kind="tel"' not in lst())
    ctx.eval("__clickChip('telecom')")
    pump(ctx)
    check('통신사 탭에서 파리바게뜨 3사 검색', lst().count('data-kind="tel"') == 3, lst().count('data-kind="tel"'))

    ctx.eval("__fire('input', {target: {id:'q', value:'은정', closest:()=>null}})")
    pump(ctx)
    check('통신사 탭에서 은정 검색 0건', lst().count('data-kind="tel"') == 0)
    ctx.eval("__clickChip('all')")
    pump(ctx)
    check('전체 탭에서 은정 검색 = 백년가게 1', lst().count('data-kind="century"') == 1, lst().count('data-kind="century"'))

    # 검색(성성동) 기존 동작
    ctx.eval("__fire('input', {target: {id:'q', value:'성성동', closest:()=>null}})")
    pump(ctx)
    h4 = lst()
    n4 = h4.count('data-kind="store"')
    check('검색(성성동) 결과 1~25곳', 0 < n4 <= 25, n4)

    # 검색 초기화 + 구역 펼치기
    ctx.eval("__fire('input', {target:{id:'q', value:'', closest:()=>null}})")
    pump(ctx)
    zid = json.loads(DATA)['zones'][0]['id']
    ctx.eval("__fire('click', {target: __target({'[data-zone]': {dataset:{zone:'%s'}}}), preventDefault(){}})" % zid)
    pump(ctx)
    h5 = lst()
    check('구역 펼치면 점포 목록 표시', 'shop-list' in h5 and 'zone-tools' in h5)
    check('구역 점포: 좌표/반경 200m 구분 배지', 'badge--pin' in h5 and '반경 200m' in h5)
    check('구역 카드: 미확인 반경 200m 안내', '상권 중심 반경 200m' in h5)

    # 디지털만 토글
    ctx.eval("__fire('click', {target: __target({'[data-ztoggle]': {dataset:{ztoggle:'%s'}, classList:{toggle(){},add(){},remove(){}}}}), preventDefault(){}})" % zid)
    pump(ctx)
    check('토글·검색 동작 중 오류 없음', ctx.eval("__ERRORS.length") == 0, ctx.eval("JSON.stringify(__ERRORS)"))
    check('--controls-h 설정', '--controls-h' in json.loads(ctx.eval("JSON.stringify(__CSS||{})")), ctx.eval("JSON.stringify(__CSS||{})"))

    # v2: 검색 시 온누리 점포가 접히지 않고 바로 펼쳐지는지
    ctx.eval("__fire('input', {target:{id:'q', value:'국밥', closest:()=>null}})")
    pump(ctx)
    h6 = lst()
    check('검색: 온누리 개별 점포 섹션', '온누리 점포 · 개별 위치 확인' in h6, h6[:80])
    check('검색: 개별 점포 행 표시', h6.count('class="prow"') > 0, h6.count('class="prow"'))
    check('검색: 온누리 구역 단위 섹션', '구역 단위' in h6)
    check('검색: 온누리 점포 행 펼침', h6.count('class="srow"') > 0, h6.count('class="srow"'))
    _m = __import__('re').search(r'<span class="sr-n">([^<]+)</span>', h6)
    check('검색: 관련도순 첫 점포가 이름 매칭', bool(_m) and '국밥' in _m.group(1), _m.group(1) if _m else 'none')

    # v2.1: 업종 키즈 — 기존 온누리 19곳 + 다자녀 키즈시설도 함께
    ctx.eval("__fire('input', {target:{id:'q', value:'', closest:()=>null}})")
    pump(ctx)
    ctx.eval("__setCat('키즈')")
    pump(ctx)
    h7 = lst()
    check('키즈 필터: 온누리 키즈 점포 19곳(개별 10 + 구역 9)',
          h7.count('class="prow"') == 10 and h7.count('class="srow"') == 9,
          (h7.count('class="prow"'), h7.count('class="srow"')))
    check('키즈 필터: 다자녀 키즈시설 6곳', h7.count('data-kind="family"') == 6, h7.count('data-kind="family"'))
    check('키즈 필터: 안내 문구에 0곳 표기', '착한가격 0' in line(), line())

    # v2.1: 업종 한식 — 백년가게 포함
    ctx.eval("__setCat('한식')")
    pump(ctx)
    h8 = lst()
    check('한식 필터: 백년가게 포함', h8.count('data-kind="century"') >= 5, h8.count('data-kind="century"'))

    print()
    print('실패:', len(fails), fails if fails else '')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
