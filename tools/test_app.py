#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""app.js 동작 점검용 헤드리스 하네스 (DOM/Leaflet 최소 목)."""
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
['map','mapHint','stats','notesBody','resultLine','nChakhan','nOnnuri','list','q','qClear','cat','near','nearLabel','viewToggle','controls','notes']
  .forEach(id=>el(id));
el('qClear').hidden = true;

const docListeners = {};
globalThis.document = {
  querySelector(sel){
    if (sel[0]==='#') return el(sel.slice(1));
    return null;
  },
  querySelectorAll(sel){
    if (sel==='.chip') return globalThis.__chips;
    if (sel==='.seg-b') return globalThis.__segs;
    return [];
  },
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
globalThis.__chips = ['all','chakhan','onnuri'].map(b=>{
  const e = new El('button'); e.dataset = {benefit:b}; return e;
});
globalThis.__segs = ['all','천안시','아산시'].map(c=>{
  const e = new El('button'); e.dataset = {city:c}; return e;
});
globalThis.__clickChip = (name)=>{ const c = __chips.find(x=>x.dataset.benefit===name);
  (c._listeners.click||[]).forEach(f=>f({target:{closest:(s)=> s==='.chip'? c : null}})); };
globalThis.__clickSeg = (name)=>{ const c = __segs.find(x=>x.dataset.city===name);
  (c._listeners.click||[]).forEach(f=>f({})); };
globalThis.fetch = async () => ({ ok:true, json: async () => JSON.parse(__DATA__) });
globalThis.__fire = (t, ev) => { (docListeners[t]||[]).forEach(f=>f(ev||{})); };
globalThis.__target = (map) => ({ closest:(sel)=> map[sel] || null, id: map.__id || '' });

function Marker(latlng, opts){ this._ll=latlng; this.opts=opts||{}; this._popup=null;
  this.getLatLng=()=>latlng; this.bindPopup=(h)=>{this._popup=h; return this;};
  this.openPopup=()=>{ this.opened=true; }; this.addTo=(g)=>{ g._layers.push(this); return this; }; }
function LayerGroup(){ this._layers=[];
  this.addLayer=()=>{}; this.clearLayers=()=>{this._layers=[];}; this.addTo=()=>this; }
const mapObj = { setView(){return this;}, fitBounds(){return this;}, flyTo(){return this;}, addLayer(){},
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


def pump(ctx, times=20):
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

    html = ctx.eval("document.querySelector('#list').innerHTML")
    check('전체 렌더: 착한가격 카드 225개', html.count('data-kind="store"') == 225, html.count('data-kind="store"'))
    check('전체 렌더: 온누리 카드 44개', html.count('data-kind="zone"') == 44, html.count('data-kind="zone"'))
    check('통계 배너 렌더', ctx.eval("document.querySelector('#stats').innerHTML.length") > 50)
    check('출처/주의 렌더', ctx.eval("document.querySelector('#notesBody').innerHTML.length") > 300)
    check('네이버 링크 포함', 'map.naver.com/p/search/' in html)
    check('카카오 길찾기 링크 포함', 'map.kakao.com/link/to/' in html)

    # 혜택 필터: 온누리
    ctx.eval("__clickChip('onnuri')")
    pump(ctx)
    h2 = ctx.eval("document.querySelector('#list').innerHTML")
    check('온누리 필터: 착한가격 카드 없음', h2.count('data-kind="store"') == 0, h2.count('data-kind="store"'))
    check('온누리 필터: 구역 44개', h2.count('data-kind="zone"') == 44, h2.count('data-kind="zone"'))

    # 혜택 필터: 착한가격
    ctx.eval("__clickChip('chakhan')")
    pump(ctx)
    h3 = ctx.eval("document.querySelector('#list').innerHTML")
    check('착한가격 필터: 225개', h3.count('data-kind="store"') == 225, h3.count('data-kind="store"'))
    check('착한가격 필터: 구역 없음', h3.count('data-kind="zone"') == 0, h3.count('data-kind="zone"'))

    # 검색
    ctx.eval("__fire('input', {target: {id:'q', value:'성성동', closest:()=>null}})")
    pump(ctx)
    h4 = ctx.eval("document.querySelector('#list').innerHTML")
    n4 = h4.count('data-kind="store"')
    check('검색(성성동) 결과 1~25곳', 0 < n4 <= 25, n4)
    check('검색 결과에 성성동 포함', '성성동' in h4)

    # 검색 초기화 + 구역 펼치기
    ctx.eval("__fire('input', {target:{id:'q', value:'', closest:()=>null}})")
    pump(ctx)
    ctx.eval("__clickChip('all')")
    pump(ctx)
    zid = json.loads(DATA)['zones'][0]['id']
    ctx.eval("__fire('click', {target: __target({'[data-zone]': {dataset:{zone:'%s'}}}), preventDefault(){}})" % zid)
    pump(ctx)
    h5 = ctx.eval("document.querySelector('#list').innerHTML")
    check('구역 펼치면 점포 목록 표시', 'shop-list' in h5 and 'zone-tools' in h5)

    # 디지털만 토글
    ctx.eval("__fire('click', {target: __target({'[data-ztoggle]': {dataset:{ztoggle:'%s'}, classList:{toggle(){},add(){},remove(){}}}}), preventDefault(){}})" % zid)
    pump(ctx)
    check('토글·검색 동작 중 오류 없음', ctx.eval("__ERRORS.length") == 0, ctx.eval("JSON.stringify(__ERRORS)"))
    check('--controls-h 설정', '--controls-h' in (ctx.eval("JSON.stringify(__CSS||{})") and json.loads(ctx.eval("JSON.stringify(__CSS||{})"))), ctx.eval("JSON.stringify(__CSS||{})"))

    print()
    print('실패:', len(fails), fails if fails else '')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
