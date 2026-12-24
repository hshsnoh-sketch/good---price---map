#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""app.js 동작 점검용 헤드리스 하네스 (DOM/Leaflet 최소 목). v2.1 탭 확장 포함."""
import json, os, re, sys
import quickjs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = open(os.path.join(ROOT, 'data', 'stores.json'), encoding='utf-8').read()
TASTY = open(os.path.join(ROOT, 'data', 'tasty.json'), encoding='utf-8').read()
_T = json.loads(TASTY)
_C = _T['meta']['counts']


def _has(r, t):
    hay = ' '.join([r['name'], r['menu'], r['dong'], r['addr'], r['cat']] + r['reason']).lower()
    return t in hay


def no_place_count(text):
    return not re.search(r'\d[\d,]*\s*(?:곳|점포|개)\b', str(text))


def no_place_total(text):
    return not re.search(r'\d[\d,]*\s*(?:곳|점포)\b', str(text))


N_TOTAL = _C['total']
N_DISC = _C['discount']
N_BLUE = _C['blueRibbon']
N_CENTURY = _C['century']
N_TV = _C['tv']
N_MATJIP = _C['cheonanMatjip'] + _C['cheonanBbangso']
N_HYG = sum(1 for r in _T['restaurants'] if 'mfds_grade' in r['certs'] or 'mfds_ansim' in r['certs'])
N_ASAN = _C['asan']
N_SUNDAE = sum(1 for r in _T['restaurants'] if _has(r, '순대'))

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
['map','mapHint','stats','notesBody','resultLine','nChakhan','nOnnuri','nTelecom','nFamily','nMarket',
 'list','q','qClear','cat','near','nearLabel','controls','notes','telSub','legend',
 'statsTasty','controlsMoney','controlsTasty','tq','tqClear','tcat','tsort','tastyListTools',
 'tNAll','tNMatjip','tNBest','tNHyg','tNBlue','tNCentury','tNTv','tNDisc','mapLegend','mapLegendTasty']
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
    if (sel==='.tchip') return globalThis.__tchips;
    if (sel==='.mode') return globalThis.__modes;
    if (sel==='.tseg') return globalThis.__tsegs;
    if (sel==='[data-panel]') return [];
    if (sel==='.legend') return [el('legend')];
    if (sel==='.card.is-active') return [];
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
globalThis.__VECTOR_STYLE = '';
globalThis.window = { innerWidth: 1280, addEventListener(){}, scrollTo(){},
  maplibreGL: (opts)=>{ globalThis.__VECTOR_STYLE=opts.style; return {addTo(){ return this; }}; }
};
globalThis.alert = (m)=>{ throw new Error('alert: '+m); };
globalThis.setTimeout = (f,ms)=>{ try{ f(); }catch(e){ globalThis.__ERRORS.push(String(e)); } return 0; };
globalThis.clearTimeout = ()=>{};
globalThis.navigator = {};
globalThis.Intl = { NumberFormat: function(){ this.format = (n)=>String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ','); } };
globalThis.__ERRORS = [];
globalThis.__pinCount = () => (globalThis.__mapLayers||[]).reduce((a,l)=>a+((l._layers||[]).length),0);
globalThis.__chips = ['all','chakhan','onnuri','telecom','family','market'].map(b=>{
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
globalThis.location = { hash: '' };
globalThis.fetch = async (url) => ({ ok:true, json: async () => JSON.parse(String(url).includes('tasty') ? __TASTY__ : __DATA__) });
globalThis.__fire = (t, ev) => { (docListeners[t]||[]).forEach(f=>f(ev||{})); };
globalThis.__modes = ['money','tasty'].map(m=>{ const e = new El('button'); e.dataset={mode:m}; return e; });
globalThis.__tchips = ['all','matjip','tv','blue','century','best','hyg','disc'].map(c=>{ const e = new El('button'); e.dataset={cert:c}; return e; });
globalThis.__tsegs = ['all','천안시','아산시'].map(c=>{ const e = new El('button'); e.dataset={city:c}; return e; });
globalThis.__clickMode = (m)=>{ const b = __modes.find(x=>x.dataset.mode===m); (b._listeners.click||[]).forEach(f=>f({})); };
globalThis.__clickTChip = (c)=>{ const b = __tchips.find(x=>x.dataset.cert===c); (b._listeners.click||[]).forEach(f=>f({})); };
globalThis.__clickTSeg = (c)=>{ const b = __tsegs.find(x=>x.dataset.city===c); (b._listeners.click||[]).forEach(f=>f({})); };
globalThis.__setTSort = (v)=>{ el('tsort')._listeners.change[0]({target:{value:v}}); };
globalThis.__setTCat = (v)=>{ el('tcat')._listeners.change[0]({target:{value:v}}); };
globalThis.__target = (map) => ({ closest:(sel)=> map[sel] || null, id: map.__id || '' });

function Marker(latlng, opts){ this._ll=latlng; this.opts=opts||{}; this._popup=null;
  (globalThis.__markers=globalThis.__markers||[]).push(this);
  this.on=()=>this;
  this.getLatLng=()=>latlng; this.bindPopup=(h)=>{this._popup=h; (globalThis.__popups=globalThis.__popups||[]).push(h); return this;};
  this.openPopup=()=>{ this.opened=true; }; this.addTo=(g)=>{ g._layers.push(this); return this; }; }
function LayerGroup(){ this._layers=[];
  this.addLayer=()=>{}; this.clearLayers=()=>{this._layers=[];}; this.addTo=()=>this; }
const mapObj = { setView(){return this;}, fitBounds(){return this;}, flyTo(){return this;},
  addLayer(l){ (globalThis.__mapLayers=globalThis.__mapLayers||[]).push(l); },
  removeLayer(){}, hasLayer(){ return true; },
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
  popup:(o)=>({ _html:'', setLatLng(){ return this; },
    setContent(h){ this._html=h; (globalThis.__popups=globalThis.__popups||[]).push(String(h)); return this; },
    openOn(m){ globalThis.__openPopup=this; return this; } })
};
"""


def pump(ctx, times=40):
    for _ in range(times):
        if not ctx.execute_pending_job():
            break


def main():
    src = open(os.path.join(ROOT, 'app.js'), encoding='utf-8').read()
    index_html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    ctx = quickjs.Context()
    ctx.eval(MOCK.replace('__DATA__', json.dumps(DATA)).replace('__TASTY__', json.dumps(TASTY)))
    ctx.eval(src)
    ctx.eval("__fire('DOMContentLoaded')")
    pump(ctx)

    fails = []

    def check(name, cond, got=''):
        print(('  OK  ' if cond else ' FAIL ') + name + ('' if cond else f'   [{got}]'))
        if not cond:
            fails.append(name)

    map_labels = ('할인', '맛집', '학원', '주차', '주유', '병원·약국', '혜택', '응모', '공연·행사')
    map_positions = [index_html.find(f'<span class="mode-t">{label}</span>') for label in map_labels]
    check('최상단 지도 탭 9개와 순서', min(map_positions) >= 0 and map_positions == sorted(map_positions), map_positions)
    check('공통 제목·부제', '천안ㆍ아산 우리동네 한곳에' in index_html and '2026.12' in index_html)
    check('지도 탭 링크(교육 절대·주차·혜택 상대)', 'href="https://hshsnoh-sketch.github.io/edu-map/"' in index_html
          and 'href="./parking.html"' in index_html and 'href="./benefits/"' in index_html)
    check('응모 탭 링크', 'href="https://hshsnoh-sketch.github.io/good---price---map/entries/"' in index_html
          and '<span class="mode-t">응모</span>' in index_html)
    check('9번째 공연·행사 탭 링크', 'href="./events/"' in index_html
          and '<span class="mode-t">공연·행사</span>' in index_html)

    def lst():
        return ctx.eval("document.querySelector('#list').innerHTML")

    def line():
        return ctx.eval("document.querySelector('#resultLine').innerHTML")

    html = lst()
    check('전체 렌더: 착한가격 카드 225개', html.count('data-kind="store"') == 225, html.count('data-kind="store"'))
    check('전체 렌더: 온누리 카드 44개', html.count('data-kind="zone"') == 44, html.count('data-kind="zone"'))
    check('전체 렌더: 다자녀 카드 7개', html.count('data-kind="family"') == 7, html.count('data-kind="family"'))
    check('전체 렌더: 전통시장 카드 6개', html.count('data-kind="market"') == 6, html.count('data-kind="market"'))
    check('할인 지도 목록: 업소 수량 표기 미노출', no_place_total(html), re.search(r'\d[\d,]*\s*(?:곳|점포)\b', html))
    check('통계 배너 렌더', ctx.eval("document.querySelector('#stats').innerHTML.length") > 50)
    check('출처/주의 렌더', ctx.eval("document.querySelector('#notesBody').innerHTML.length") > 500)
    _lg = index_html[index_html.find('id="mapLegend"'):index_html.find('id="mapLegendTasty"')]
    check('지도 범례 4색 표시', _lg.count('<span>') == 4, _lg.count('<span>'))
    check('지도 범례 4색: 착한가격·온누리·다자녀·전통시장', all(x in _lg for x in
          ('sw--chakhan', 'sw--onnuri', 'sw--family', 'sw--market')), _lg[:200])
    # 2026-12-11: 목록 상단 중복 요소(결과줄·범례·바로가기 버튼) 정리
    check('할인 탭 목록 상단 중복 범례 제거', '<div class="legend"></div>' not in index_html)
    check('할인 탭 목록 상단 결과줄 숨김', ctx.eval("document.querySelector('#resultLine').hidden") is True)
    check('할인 탭 목록 상단 바로가기 버튼 제거', 'jump--sections' not in html, html[:200])
    check('할인 탭 안내 박스 유지', '15%' in ctx.eval("document.querySelector('#notice').innerHTML"))
    check('목록 상단 맛집 범례도 제거(지도 범례만)', 'id="tastyLegend"' not in index_html and 'id="mapLegendTasty"' in index_html)
    check('온화한 세이지 벡터 지도 스타일 선택', ctx.eval('__VECTOR_STYLE').split('?')[0] == 'map-style-warm-sage.json',
          ctx.eval('__VECTOR_STYLE'))
    check('초기 지도 핀 2,344개(225+44+2,068+7)', ctx.eval("__pinCount()") == 2344, ctx.eval("__pinCount()"))
    check('네이버 링크 포함', 'map.naver.com/p/search/' in html)
    check('카카오 지도 링크 포함', 'map.kakao.com/link/map/' in html)

    # 혜택 필터: 온누리
    ctx.eval("__clickChip('onnuri')")
    pump(ctx)
    h2 = lst()
    check('온누리 필터: 착한가격 카드 없음', h2.count('data-kind="store"') == 0, h2.count('data-kind="store"'))
    check('온누리 필터: 구역 44개', h2.count('data-kind="zone"') == 44, h2.count('data-kind="zone"'))
    check('온누리 필터: 개별 점포 핀 2,068 + 구역 44', ctx.eval("__pinCount()") == 2112, ctx.eval("__pinCount()"))
    check('온누리 필터: 개별 점포 목록 50곳', h2.count('class="prow"') == 50, h2.count('class="prow"'))
    check('온누리 필터: 도로명주소 표시', '충청남도' in h2 and 'pr-a' in h2)
    check('온누리 결과줄: 수량 미표시', no_place_count(line()), line())
    check('온누리 안내: 점포 수량 미표시', no_place_count(ctx.eval("document.querySelector('#notice').innerHTML")))
    check('온누리 지도 안내: 미확인 수량 미표시', no_place_count(ctx.eval("document.querySelector('#mapHint').textContent")))
    check('온누리 필터: 다자녀·전통시장 숨김',
          h2.count('data-kind="family"') == 0 and h2.count('data-kind="market"') == 0)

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
    check('통신사 탭 결과줄: 수량 미표시', no_place_count(line()), line())

    # ── v2.1 다자녀·임산부 탭 ──
    ctx.eval("__clickChip('family')")
    pump(ctx)
    hf = lst()
    check('다자녀 탭: 카드 7개', hf.count('data-kind="family"') == 7, hf.count('data-kind="family"'))
    check('다자녀 탭: 제도 안내 4건', '행복키움카드' in hf and '임신부 우대' in hf)
    check('다자녀 탭: 구역·전통시장 없음', hf.count('data-kind="zone"') == 0 and hf.count('data-kind="market"') == 0)
    check('다자녀 탭: 지도 핀 7개', ctx.eval("__pinCount('family')") == 7 if ctx.eval("typeof __pinCount") != 'undefined' else True)
    check('다자녀 결과줄: 수량 미표시', no_place_count(line()), line())

    # ── v3.5 전통시장 탭 (백년가게는 맛있는 지도에서만) ──
    ctx.eval("__clickChip('market')")
    pump(ctx)
    hc = lst()
    check('전통시장 탭: 시장 카드 6개', hc.count('data-kind="market"') == 6, hc.count('data-kind="market"'))
    check('전통시장 탭: 백년가게 카드 없음', hc.count('data-kind="century"') == 0, hc.count('data-kind="century"'))
    check('전통시장 탭: 행사 종료 안내', '2026-12-02' in hc and '종료' in hc)
    check('전통시장 탭: 지도 핀 6개', ctx.eval("__pinCount()") == 6, ctx.eval("__pinCount()"))
    check('전통시장 결과줄: 수량 미표시', no_place_count(line()), line())

    # ── 검색 확장 ──
    ctx.eval("__clickChip('all')")
    pump(ctx)
    ctx.eval("__fire('input', {target: {id:'q', value:'중앙시장', closest:()=>null}})")
    pump(ctx)
    check('검색(중앙시장): 전통시장 카드 1곳', lst().count('data-kind="market"') == 1, lst().count('data-kind="market"'))
    check('검색(중앙시장): 백년가게 카드 없음', lst().count('data-kind="century"') == 0, lst().count('data-kind="century"'))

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
    check('전체 탭에서 은정 검색 = 백년가게 0', lst().count('data-kind="century"') == 0, lst().count('data-kind="century"'))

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
    check('키즈 필터: 안내 문구 수량 미표시', no_place_count(line()), line())

    # v3.5: 업종 한식 — 전통시장·백년가게 카드는 나오지 않음
    ctx.eval("__setCat('한식')")
    pump(ctx)
    h8 = lst()
    check('한식 필터: 백년가게 카드 없음', h8.count('data-kind="century"') == 0, h8.count('data-kind="century"'))


    # ── v3.0 🍴 맛있는 지도 ──
    ctx.eval("__clickMode('tasty')")
    pump(ctx)
    pump(ctx)
    th = lst()
    _th_dates = re.findall(r'\b\d{4}[-./]\d{1,2}[-./]\d{1,2}\b', th)
    check('맛있는 지도: 카드 60개(첫 페이지)', th.count('data-kind="tasty"') == 60, th.count('data-kind="tasty"'))
    check('맛있는 지도: 결과줄 업체 수 숨김', no_place_count(line()), line())
    check('맛있는 지도: 목록·결과줄에 업소 수량 미표시', no_place_total(th + line()), re.search(r'\d[\d,]*\s*(?:곳|점포)\b', th + line()))
    check('맛있는 지도: 소개에서 천안빵소 제외', '천안빵소' not in ctx.eval("document.querySelector('#notice').innerHTML"))
    check('맛있는 지도: 통계 수량 미표시', no_place_count(ctx.eval("document.querySelector('#statsTasty').innerHTML")))
    check('맛있는 지도: 연·월 외 전체 날짜 미표시', not _th_dates, _th_dates[:5])
    check('맛있는 지도: 목록 상단 도구 표시', ctx.eval("document.querySelector('#tastyListTools').hidden") is False)
    check('맛있는 지도: 선정 배경 표기', '선정 배경' in th)
    check('맛있는 지도: 대표메뉴 또는 미제공 표기', ('대표메뉴' in th) and ('대표메뉴 미제공' in th or '대표메뉴 <b>' in th))
    check('맛있는 지도: 별점 표기', '★' in th and '구글' in th)
    check('맛있는 지도: 카카오 리뷰 또는 리뷰 정보 없음', ('카카오 리뷰' in th) or ('리뷰 정보 없음' in th))
    check('맛있는 지도: 할인 배지/일반 표기', ('💸 할인 포함' in th) or ('할인 연동 없음' in th))
    check('맛있는 지도: 모든 필터 칩 업체 수 숨김',
          ctx.eval("['tNAll','tNMatjip','tNBest','tNHyg','tNBlue','tNCentury','tNTv','tNDisc'].every(id => document.querySelector('#'+id).textContent === '')"))
    _notes = ctx.eval("document.querySelector('#notesBody').innerHTML")
    _tv_src = next((x for x in _notes.split('</li>') if 'TV·유튜브 방영 사실 확인' in x), '')
    _blue_src = next((x for x in _notes.split('</li>') if '블루리본 서베이' in x), '')
    check('맛있는 지도: 출처 날짜 연·월만 표기', not re.search(r'\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b', _notes))
    check('맛있는 지도: TV·유튜브 출처 날짜 미표기', '기준' not in _tv_src, _tv_src)
    check('맛있는 지도: 블루리본 출처는 2026 연·월만', '2026' in _blue_src and not re.search(r'2026[./]\d{1,2}[./]\d{1,2}', _blue_src), _blue_src)
    check('맛있는 지도: 출처 목록에서 서부내륙권 제거', '서부내륙권' not in _blue_src, _blue_src)
    _pops = json.loads(ctx.eval("JSON.stringify((__popups||[]).concat((__markers||[]).map(m=>m.__popupHtml).filter(Boolean)))"))
    check('맛있는 지도: 팝업에 선정 배경 포함', any('선정 배경' in h for h in _pops), len(_pops))
    check('맛있는 지도: 팝업에 네이버 지도 링크', any('map.naver.com/p/search/' in h for h in _pops))
    _tasty_surface = (ctx.eval("document.querySelector('#notice').innerHTML + document.querySelector('#notesBody').innerHTML") + th + ''.join(_pops))
    check('맛있는 지도: 상단·안내·카드·팝업에서 서부내륙권 제거', '서부내륙권' not in _tasty_surface,
          _tasty_surface[_tasty_surface.find('서부내륙권')-40:_tasty_surface.find('서부내륙권')+80] if '서부내륙권' in _tasty_surface else '')
    check('맛있는 지도: 콘솔 오류 없음', ctx.eval("__ERRORS.length") == 0, ctx.eval("JSON.stringify(__ERRORS)"))

    ctx.eval("__clickTChip('disc')")
    pump(ctx)
    td = lst()
    check('할인 포함 필터: 결과줄 업체 수 숨김', f'{N_DISC}</b>곳' not in line(), line())
    check('할인 포함 필터: 모든 카드에 할인 배지',
          td.count('data-kind="tasty"') > 0 and td.count('badge--nodel') == 0,
          (td.count('data-kind="tasty"'), td.count('badge--nodel')))

    ctx.eval("__clickTChip('blue')")
    pump(ctx)
    tb = lst()
    _blue_dates = re.findall(r'\b\d{4}[-./]\d{1,2}[-./]\d{1,2}\b', tb)
    check('블루리본 필터: 수량 미표시', no_place_count(line()), line())
    check('블루리본 필터: 별도 필터 동작', tb.count('data-kind="tasty"') == N_BLUE, tb.count('data-kind="tasty"'))
    check('블루리본 필터: 연도 표기·전체 날짜 미표기', '블루리본 202' in tb and not _blue_dates,
          ('2025' in tb, _blue_dates[:5]))

    ctx.eval("__clickTChip('century')")
    pump(ctx)
    tcentury = lst()
    check('백년가게 필터: 블루리본과 분리 동작', tcentury.count('data-kind="tasty"') == N_CENTURY, tcentury.count('data-kind="tasty"'))

    ctx.eval("__clickTChip('tv')")
    pump(ctx)
    tvl = lst()
    _tv_dates = re.findall(r'\b\d{4}[-./]\d{1,2}[-./]\d{1,2}\b', tvl)
    check('📺 TV·유튜브 필터: 결과줄 업체 수 숨김', f'{N_TV}</b>곳' not in line(), line())
    check('📺 TV·유튜브 칩 건수 숨김', ctx.eval("document.querySelector('#tNTv').textContent") == '')
    check('📺 TV·유튜브 필터: 배지 표기', '📺 TV·유튜브' in tvl)
    check('📺 TV·유튜브 필터: 충남집순대·진주회관 포함', ('충남집순대' in tvl) and ('진주회관' in tvl), tvl[:120])
    check('📺 TV·유튜브 필터: 선정 배경에 프로그램명', '또간집' in tvl or '백반기행' in tvl or '생활의 달인' in tvl)
    check('📺 TV·유튜브 필터: 날짜 미표기', not _tv_dates, _tv_dates[:5])
    check('📺 TV·유튜브 안내 문구', 'TV·유튜브' in ctx.eval("document.querySelector('#notice').innerHTML"))

    ctx.eval("__clickTChip('matjip')")
    pump(ctx)
    check('천안·아산맛집 필터: 결과줄 업체 수 숨김', f'{N_MATJIP}</b>곳' not in line(), line())

    ctx.eval("__clickTChip('hyg')")
    pump(ctx)
    check('위생우수 필터: 결과줄 업체 수 숨김', f'{N_HYG}</b>곳' not in line(), line())
    check('위생우수 필터: 위생 배지 표기', '위생 매우우수' in lst() or '위생 우수' in lst())

    ctx.eval("__clickTChip('all')")
    pump(ctx)
    ctx.eval("__setTSort('stars')")
    pump(ctx)
    ts = lst()
    check('별점 순 정렬: 첫 카드에 별점', '★' in ts.split('data-kind="tasty"')[1][:600], ts[:120])

    ctx.eval("__setTCat('카페·디저트')")
    pump(ctx)
    t_cafe = lst()
    cafe_ids = set(re.findall(r'<article[^>]+data-id="([^"]+)"', t_cafe))
    check('카페·디저트 업종 필터 동작', 0 < len(cafe_ids) <= 60, len(cafe_ids))

    ctx.eval("__setTCat('베이커리')")
    pump(ctx)
    t_bakery = lst()
    bakery_ids = set(re.findall(r'<article[^>]+data-id="([^"]+)"', t_bakery))
    check('베이커리와 카페·디저트 분리', len(bakery_ids) > 0 and bakery_ids != cafe_ids,
          (len(bakery_ids), len(cafe_ids)))

    ctx.eval("__setTCat('국밥·순대')")
    pump(ctx)
    check('국밥·순대 상세 업종 필터 동작', lst().count('data-kind="tasty"') > 0)

    ctx.eval("__setTCat('all')")
    pump(ctx)
    ctx.eval("__clickTSeg('아산시')")
    pump(ctx)
    ta = lst()
    check('아산 지역 필터: 카드·지역 필터 동작', ta.count('data-kind="tasty"') == min(60, N_ASAN), line())
    ctx.eval("__clickTSeg('all')")
    pump(ctx)

    ctx.eval("__fire('input', {target: {id:'tq', value:'순대', closest:()=>null}})")
    pump(ctx)
    check('맛집 검색(순대): 카드·검색 동작', lst().count('data-kind="tasty"') == min(60, N_SUNDAE), line())

    ctx.eval("__fire('input', {target: {id:'tq', value:'', closest:()=>null}})")
    pump(ctx)
    ctx.eval("__setTSort('cert')")
    pump(ctx)

    # 우리동네 할인 지도로 복귀 (앞 테스트에서 바꾼 업종 필터를 되돌림)
    ctx.eval("__setCat('all')")
    pump(ctx)
    ctx.eval("__clickMode('money')")
    pump(ctx)
    tm2 = lst()
    check('우리동네 할인 지도 복귀: 착한가격 225', tm2.count('data-kind="store"') == 225, tm2.count('data-kind="store"'))
    check('우리동네 할인 지도 복귀: 맛집 카드 없음', tm2.count('data-kind="tasty"') == 0)
    check('맛있는 지도 전체 동작 오류 없음', ctx.eval("__ERRORS.length") == 0, ctx.eval("JSON.stringify(__ERRORS)"))

    # ── v3.3 URL 모드: ?mode=tasty · #tasty · ?mode=money ──
    def boot(search='', hash_=''):
        c = quickjs.Context()
        c.eval(MOCK.replace('__DATA__', json.dumps(DATA)).replace('__TASTY__', json.dumps(TASTY)))
        c.eval("globalThis.location = { hash: %s, search: %s };" % (json.dumps(hash_), json.dumps(search)))
        c.eval(src)
        c.eval("__fire('DOMContentLoaded')")
        pump(c)
        return c

    c1 = boot('?mode=tasty')
    h1t = c1.eval("document.querySelector('#list').innerHTML")
    check('?mode=tasty: 처음부터 맛있는 지도', c1.eval("document.body.classList.contains('mode-tasty')") is True)
    check('?mode=tasty: 맛집 컨트롤 열림', c1.eval("document.querySelector('#controlsTasty').hidden") is False)
    check('?mode=tasty: 맛집 카드 60개', h1t.count('data-kind="tasty"') == 60, h1t.count('data-kind="tasty"'))
    check('?mode=tasty: 맛있는 지도 버튼 active',
          c1.eval("document.querySelectorAll('.mode').filter(b=>b.dataset.mode==='tasty')[0].classList.contains('is-on')") is True)
    check('?mode=tasty: 오류 없음', c1.eval("__ERRORS.length") == 0, c1.eval("JSON.stringify(__ERRORS)"))

    c2 = boot('', '#tasty')
    check('#tasty: 처음부터 맛있는 지도', c2.eval("document.body.classList.contains('mode-tasty')") is True)

    c3 = boot('?mode=money')
    check('?mode=money: 우리동네 할인 지도 컨트롤', c3.eval("document.querySelector('#controlsMoney').hidden") is False
          and c3.eval("document.body.classList.contains('mode-tasty')") is False)
    check('?mode=money: 착한가격 225', c3.eval("document.querySelector('#list').innerHTML").count('data-kind="store"') == 225)

    c4 = boot('?utm=x')
    check('알 수 없는 파라미터: 기본 우리동네 할인 지도', c4.eval("document.body.classList.contains('mode-tasty')") is False
          and c4.eval("document.querySelector('#list').innerHTML").count('data-kind="store"') == 225)

    print()
    print('실패:', len(fails), fails if fails else '')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
