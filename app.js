/* 천안·아산 우리동네 할인 지도 (v2.2) — 착한가격 · 온누리(개별 좌표) · 통신사 · 다자녀·임산부 · 전통·백년가게 */
(() => {
  'use strict';

  // ── 설정 ───────────────────────────────────────────────
  // 온누리상품권 디지털(앱) 충전 할인율. 2026-12-03 확인값 7%.
  const ONNURI_RATE = 7;
  const CHAKHAN_RATE = 15;
  const LIST_PAGE = 50;          // 검색 결과 한 번에 보여 줄 최대 건수

  const S = {
    mode: 'money',       // money | tasty  (상단 2대 모드)
    benefit: 'all',      // all | chakhan | onnuri | telecom | family | century
    carrier: 'all',      // all | skt | kt | lgu  (통신사 서브탭)
    city: 'all',         // all | 천안시 | 아산시
    cat: 'all',
    q: '',
    near: false,
    pos: null,
    active: null,
    openZone: null,
    zoneFilter: {},      // zoneId -> {q, digital, limit}
    storeLimit: LIST_PAGE,
    shopLimit: LIST_PAGE,
    famLimit: LIST_PAGE,
    cenLimit: LIST_PAGE
  };

  let DATA, STORES, ZONES, FAMILY, CENTURY, MARKETS, TEL, PINS;
  let map, storeLayer, zoneLayer, onnuriLayer, familyLayer, centuryLayer, userLayer, zoneCircleLayer;
  const markers = new Map();   // id -> marker
  const ZONE_BY_ID = new Map();
  const PIN_BY_ID = new Map();
  let zoneCircle = null;
  let didFit = false;

  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const nf = new Intl.NumberFormat('ko-KR');

  const esc = (s) => String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');

  const won = (n) => n == null ? '' : nf.format(n) + '원';
  const norm = (s) => String(s == null ? '' : s).toLowerCase();
  const tokens = () => norm(S.q).trim().split(/\s+/).filter(Boolean);

  function dist(a, b) {
    const R = 6371000, d = Math.PI / 180;
    const dLat = (b[0] - a[0]) * d, dLng = (b[1] - a[1]) * d;
    const h = Math.sin(dLat / 2) ** 2 + Math.cos(a[0] * d) * Math.cos(b[0] * d) * Math.sin(dLng / 2) ** 2;
    return 2 * R * Math.asin(Math.sqrt(h));
  }
  function fmtDist(m) {
    if (m == null) return '';
    return m < 1000 ? Math.round(m / 10) * 10 + 'm' : (m / 1000).toFixed(m < 10000 ? 1 : 0) + 'km';
  }
  const distTo = (it) => S.pos ? dist(S.pos, [it.lat, it.lng]) : null;

  function sArea(s) {
    return [s.region || (s.city === '아산시' ? '아산' : '천안'), s.dong].filter(Boolean).join(' ');
  }
  function zArea(z) {
    return [z.city === '아산시' ? '아산' : (z.gu ? '천안 ' + z.gu : '천안'), z.dong].filter(Boolean).join(' ');
  }
  function cArea(c) {
    return [c.city === '아산시' ? '아산' : '천안', c.dong].filter(Boolean).join(' ');
  }
  function telHref(tel) { return 'tel:' + tel.replace(/[^0-9+]/g, ''); }
  const telIcon = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6.6 10.8c1.4 2.8 3.8 5.1 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.1.4 2.3.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1C10.6 21 3 13.4 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.2.2 2.4.6 3.6.1.3 0 .7-.2 1l-2.3 2.2z"/></svg>';

  // ── 지도 ───────────────────────────────────────────────
  function initMap() {
    map = L.map('map', {
      center: [36.815, 127.11], zoom: 11, maxZoom: 20,
      scrollWheelZoom: true, zoomControl: true, attributionControl: true
    });
    // OpenFreeMap Positron 벡터 지도를 크림·세이지 팔레트로 재색칠합니다.
    // 스타일 attribution에 OpenFreeMap·OpenMapTiles·OpenStreetMap을 명시합니다.
    const warmSageStyle = 'map-style-warm-sage.json';
    if (typeof window.maplibreGL === 'function') {
      window.maplibreGL({ style: warmSageStyle }).addTo(map);
    } else {
      // 번들을 사용할 수 없는 환경에서도 지도 기능은 유지합니다.
      L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxNativeZoom: 19, maxZoom: 20, crossOrigin: true,
        attribution: '지도 © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> 기여자'
      }).addTo(map);
    }

    storeLayer = L.markerClusterGroup(Object.assign(clusterOpts(''), { clusterPane: 'storePane' }));
    map.createPane('storePane');
    map.getPane('storePane').style.zIndex = 640;
    map.createPane('zonePane');
    map.getPane('zonePane').style.zIndex = 616;
    zoneLayer = L.markerClusterGroup(Object.assign(clusterOpts(' cluster--zone'), {
      clusterPane: 'zonePane', maxClusterRadius: 46, disableClusteringAtZoom: 14
    }));
    map.createPane('onnuriPane');
    map.getPane('onnuriPane').style.zIndex = 615;
    onnuriLayer = L.markerClusterGroup(Object.assign(clusterOpts(' cluster--onnuri'), {
      clusterPane: 'onnuriPane', maxClusterRadius: 46, disableClusteringAtZoom: 18
    }));
    map.createPane('familyPane');
    map.getPane('familyPane').style.zIndex = 620;
    familyLayer = L.markerClusterGroup(Object.assign(clusterOpts(' cluster--family'), {
      clusterPane: 'familyPane', maxClusterRadius: 44
    }));
    map.createPane('centuryPane');
    map.getPane('centuryPane').style.zIndex = 630;
    centuryLayer = L.markerClusterGroup(Object.assign(clusterOpts(' cluster--century'), {
      clusterPane: 'centuryPane', maxClusterRadius: 44
    }));
    userLayer = L.layerGroup();
    zoneCircleLayer = L.layerGroup();
    map.addLayer(zoneLayer);
    map.addLayer(onnuriLayer);
    map.addLayer(centuryLayer);
    map.addLayer(familyLayer);
    map.addLayer(storeLayer);
    map.addLayer(zoneCircleLayer);
    map.addLayer(userLayer);

    map.on('click', () => { setActive(null); hideZoneCircle(); });
    map.on('zoomend moveend', hideHintSoon);
  }

  function clusterOpts(extra) {
    return {
      maxClusterRadius: 44,
      disableClusteringAtZoom: 17,
      showCoverageOnHover: false,
      spiderfyOnMaxZoom: true,
      iconCreateFunction(c) {
        const n = c.getChildCount();
        const size = n < 10 ? 30 : n < 50 ? 34 : 40;
        return L.divIcon({
          html: `<div class="cluster${extra}" style="width:${size}px;height:${size}px">${n}</div>`,
          className: '', iconSize: [size, size]
        });
      }
    };
  }

  function hideHintSoon() { $('#mapHint')?.classList.add('is-hidden'); }

  function measureControls() {
    // '지도 크게'(map-large)에서 지도 상단 고정 위치 = 시기 배지 + 모드 바 + 필터 영역
    const stampH = document.querySelector('.banner-stamp')?.offsetHeight || 0;
    const barH = document.querySelector('.modes')?.offsetHeight || 0;
    const h = ($('#controls')?.offsetHeight || 150) + barH + stampH;
    document.documentElement.style.setProperty('--controls-h', h + 'px');
  }

  function storeIcon(st) {
    const both = !!st.onnuri;
    return L.divIcon({
      className: 'pin ' + (both ? 'pin--both' : 'pin--chakhan'),
      html: '<i></i>', iconSize: [16, 16], iconAnchor: [8, 8], popupAnchor: [0, -8]
    });
  }
  function zoneIcon(z) {
    const gold = z.hasChakhan ? ' pin--gold' : '';
    return L.divIcon({
      className: 'pin pin--zone' + gold,
      html: `<span>${z.pu != null ? z.pu : z.n}</span>`,
      iconSize: [30, 22], iconAnchor: [15, 11], popupAnchor: [0, -11]
    });
  }
  const onnuriIcon = () => L.divIcon({
    className: 'pin pin--onnuri', html: '<i></i>', iconSize: [12, 12], iconAnchor: [6, 6], popupAnchor: [0, -6]
  });
  const familyIcon = () => L.divIcon({
    className: 'pin pin--family', html: '<i></i>', iconSize: [16, 16], iconAnchor: [8, 8], popupAnchor: [0, -8]
  });
  const centuryIcon = () => L.divIcon({
    className: 'pin pin--century', html: '<i></i>', iconSize: [16, 16], iconAnchor: [8, 8], popupAnchor: [0, -8]
  });

  // ── 검색 ───────────────────────────────────────────────
  // 공백으로 나눈 단어 중 '하나라도' 걸리면 결과에 넣고, 많이·이름에 직접 걸린 순으로 정렬.
  function hitScore(hay, t) {
    if (!hay.includes(t)) return 0;
    if (hay === t) return 100;
    if (hay.startsWith(t)) return 70;
    return 45;
  }

  function storeMatch(s, T) {
    const name = norm(s.name);
    const fields = [
      [norm(s.menu), 30], [norm(s.induty.replace(/_/g, ' ')), 22], [norm(s.dong), 20],
      [norm(s.addr), 12], [norm(s.cat), 10], [norm(s.pay), 8], [norm(s.region), 6]
    ];
    let hits = 0, score = 0;
    for (const t of T) {
      const nsc = hitScore(name, t);
      if (nsc) { hits++; score += nsc; continue; }
      for (const [h, w] of fields) {
        if (h.includes(t)) { hits++; score += w; break; }
      }
    }
    return { hits, score };
  }

  function zoneMatch(z, T) {
    const fields = [norm(z.name), norm(z.addr), norm(z.cat), norm(z.items)];
    let hits = 0, score = 0;
    for (const t of T) {
      const nsc = hitScore(norm(z.name), t);
      if (nsc) { hits++; score += nsc; continue; }
      if (fields.slice(1).some(h => h.includes(t))) { hits++; score += 20; }
    }
    return { hits, score };
  }

  const textMatch = (item, T, fields) => {
    let hits = 0, score = 0;
    for (const t of T) {
      const nsc = hitScore(norm(item.name), t);
      if (nsc) { hits++; score += nsc; continue; }
      for (const [h, w] of fields) {
        if (norm(h).includes(t)) { hits++; score += w; break; }
      }
    }
    return { hits, score };
  };
  const familyMatch = (f, T) => textMatch(f, T, [
    [f.benefit, 34], [f.menu, 30], [f.cat, 24], [f.area, 20], [f.addr, 14], [f.detail, 8], [f.for, 6]
  ]);
  const centuryMatch = (c, T) => textMatch(c, T, [
    ['백년가게', 60], [c.menu, 32], [c.cat, 22], [c.dong, 20], [c.addr, 14], [c.city, 6]
  ]);
  const telMatch = (b, T) => textMatch({ name: b.n }, T, [[b.c, 26], [b.b, 22], [b.q, 6]]);

  function shopMatch(z, sh, T) {
    const n = norm(sh.n), item = norm(sh.i || ''), zn = norm(z.name);
    let hits = 0, score = 0;
    for (const t of T) {
      const nsc = hitScore(n, t);
      if (nsc) { hits++; score += nsc; continue; }
      if (item.includes(t)) { hits++; score += 30; continue; }
      if (zn.includes(t)) { hits++; score += 8; }
    }
    return { hits, score };
  }

  // 개별 좌표(온누리 점포 핀) 검색: 가게명·품목·도로명주소·상점가
  function pinMatch(p, T) {
    const name = norm(p.name);
    const fields = [[norm(p.item), 30], [norm(p.addr), 18], [norm(p.zone.name), 12], [norm(p.zone.cat), 8]];
    let hits = 0, score = 0;
    for (const t of T) {
      const nsc = hitScore(name, t);
      if (nsc) { hits++; score += nsc; continue; }
      for (const [h, w] of fields) {
        if (h.includes(t)) { hits++; score += w; break; }
      }
    }
    return { hits, score };
  }

  // 온누리 점포명·품목 키워드 분류(빌드 스크립트와 같은 규칙)
  const KID_RE = /키즈|어린이|유아|아동/;
  const FUEL_RE = /주유소|주유|충전소|LPG/;
  function TagsOfPin(p) {
    const t = [];
    const text = (p.name || '') + ' ' + (p.item || '');
    if (!/유아산|포유/.test(text) && KID_RE.test(text)) t.push('키즈');
    if (FUEL_RE.test(text)) t.push('주유소');
    return t;
  }

  // ── 필터 ───────────────────────────────────────────────
  const isTagCat = (c) => c === '키즈' || c === '주유소';
  const storeCatOk = (s) => S.cat === 'all' || s.cat === S.cat || (s.tags || []).includes(S.cat);
  const familyCatOk = (f) => S.cat === 'all'
    || (S.cat === '키즈' ? (f.tags || []).includes('키즈') : f.cat === S.cat);
  const centuryCatOk = (c) => S.cat === 'all' || c.cat === S.cat;

  function sortByNearOrName(arr, key = 'name') {
    if (S.near && S.pos) return arr.slice().sort((a, b) => distTo(a) - distTo(b));
    return arr.slice().sort((a, b) => String(a[key]).localeCompare(String(b[key]), 'ko'));
  }

  const showStores = () => S.benefit === 'all' || S.benefit === 'chakhan';
  const showZones = () => S.benefit === 'all' || S.benefit === 'onnuri';
  const showFamily = () => S.benefit === 'all' || S.benefit === 'family';
  const showCentury = () => S.benefit === 'all' || S.benefit === 'century';

  function compute() {
    const T = tokens();
    const searching = T.length > 0;

    const stores = STORES
      .filter(s => {
        if (!showStores()) return false;
        if (S.city !== 'all' && s.city !== S.city) return false;
        return storeCatOk(s);
      })
      .map(s => ({ s, m: searching ? storeMatch(s, T) : { hits: 0, score: 0 } }))
      .filter(o => !searching || o.m.hits > 0);

    const zones = ZONES
      .filter(z => {
        if (!showZones()) return false;
        if (S.city !== 'all' && z.city !== S.city) return false;
        if (isTagCat(S.cat) && !(S.cat === '키즈' ? z.nk : z.nf)) return false;
        return true;
      })
      .map(z => ({ z, m: searching ? zoneMatch(z, T) : { hits: 0, score: 0 } }))
      .filter(o => !searching || o.m.hits > 0);

    const family = FAMILY
      .filter(f => {
        if (!showFamily()) return false;
        if (S.city !== 'all' && f.city !== S.city) return false;
        return familyCatOk(f);
      })
      .map(f => ({ s: f, m: searching ? familyMatch(f, T) : { hits: 0, score: 0 } }))
      .filter(o => !searching || o.m.hits > 0);

    const century = CENTURY
      .filter(c => {
        if (!showCentury()) return false;
        if (S.city !== 'all' && c.city !== S.city) return false;
        return centuryCatOk(c);
      })
      .map(c => ({ s: c, m: searching ? centuryMatch(c, T) : { hits: 0, score: 0 } }))
      .filter(o => !searching || o.m.hits > 0);

    let telHits = [];
    if (S.benefit === 'telecom') {
      for (const car of TEL.carriers) {
        if (S.carrier !== 'all' && car.id !== S.carrier) continue;
        for (const b of car.brands) {
          const m = searching ? telMatch(b, T) : { hits: 0, score: 0 };
          if (searching && !m.hits) continue;
          telHits.push({ car, b, m });
        }
      }
      if (searching) telHits.sort((a, b) => b.m.hits - a.m.hits || b.m.score - a.m.score);
    }

    for (const group of [stores, zones, family, century]) {
      if (searching) {
        group.sort((a, b) => b.m.hits - a.m.hits || b.m.score - a.m.score
          || String(a.s ? a.s.name : a.z.name).localeCompare(String(b.s ? b.s.name : b.z.name), 'ko'));
      } else {
        const items = group.map(o => o.s || o.z);
        const sorted = sortByNearOrName(items);
        const pos = new Map(sorted.map((x, i) => [x.id, i]));
        group.sort((a, b) => pos.get((a.s || a.z).id) - pos.get((b.s || b.z).id));
      }
    }

    const pins = PINS
      .filter(p => {
        if (!showZones()) return false;
        if (S.city !== 'all' && p.zone.city !== S.city) return false;
        if (isTagCat(S.cat) && !(p.tags || []).includes(S.cat)) return false;
        return true;
      })
      .map(p => ({ p, m: searching ? pinMatch(p, T) : { hits: 0, score: 0 } }))
      .filter(o => !searching || o.m.hits > 0);

    // 온누리 점포 단위 결과: 검색어가 있거나 키즈/주유소 업종일 때
    const shopMode = searching || isTagCat(S.cat);
    let shopHits = [];
    if (shopMode && showZones()) {
      for (const z of ZONES) {
        if (S.city !== 'all' && z.city !== S.city) continue;
        if (S.cat === '키즈' && !z.nk) continue;
        if (S.cat === '주유소' && !z.nf) continue;
        for (const sh of z.shops) {
          if (sh.m) continue;                       // 개별 좌표가 있는 점포는 핀으로
          if (S.cat === '키즈' && !(sh.t || []).includes('키즈')) continue;
          if (S.cat === '주유소' && !(sh.t || []).includes('주유소')) continue;
          const m = searching ? shopMatch(z, sh, T) : { hits: 0, score: 0 };
          if (searching && !m.hits) continue;
          shopHits.push({ z, sh, m });
        }
      }
      shopHits.sort((a, b) => b.m.hits - a.m.hits || b.m.score - a.m.score
        || a.sh.n.localeCompare(b.sh.n, 'ko'));
    }

    if (searching) {
      pins.sort((a, b) => b.m.hits - a.m.hits || b.m.score - a.m.score
        || a.p.name.localeCompare(b.p.name, 'ko'));
    } else {
      pins.sort((a, b) => a.p.name.localeCompare(b.p.name, 'ko'));
    }

    const zoneMap = new Map(zones.map(o => [o.z.id, o.z]));
    shopHits.forEach(h => { if (!zoneMap.has(h.z.id)) zoneMap.set(h.z.id, h.z); });
    pins.forEach(o => { if (!zoneMap.has(o.p.zone.id)) zoneMap.set(o.p.zone.id, o.p.zone); });

    return { T, searching, stores, zones, family, century, telHits, shopHits, pins, mapZones: [...zoneMap.values()] };
  }

  // ── 렌더 ───────────────────────────────────────────────
  function render() {
    if (S.mode !== 'money') return;
    const R = compute();
    renderList(R);
    renderMarkers(R);
    renderResultLine(R);
    renderChipCounts();
    renderLegend();
    renderNotice();
  }

  function renderNotice() {
    const map = {
      all: '<b>15%</b>는 카드 가맹 등록 업소만 · <b>온누리</b> 2,068곳은 건물 위치 · 주소 미확인 1,057곳은 구역 핀 + 반경 200m · <b>다자녀·백년가게</b>는 방문 전 확인',
      chakhan: '<b>15%</b>는 천안사랑카드·아산페이 가맹 등록 업소만 받습니다(조건부).',
      onnuri: '<b>온누리</b> 2,068곳은 건물 단위 핀 · 주소를 확인하지 못한 1,057곳은 구역 핀(반경 200m 원)으로 안내합니다. 점포 명단은 2026-07-31 기준.',
      telecom: '<b>등급별 할인율·조건</b>은 2026-12-03 공식 멤버십 페이지 기준입니다. 결제 전 앱에서 내 등급 기준을 확인하세요.',
      family: '<b>다자녀·임산부</b> 할인은 대부분 증빙서류(주민등록등본·가족관계증명서·산모수첩)가 필요합니다.',
      century: '<b>백년가게 12곳</b>은 2026-08-20 지정 명단입니다. 20~30% 할인 행사(농할·수산대전)는 12-02 종료되어 지금은 온누리 7%만 적용됩니다.'
    };
    $('#notice').innerHTML = map[S.benefit] || '';
    const hint = {
      telecom: '통신사 혜택은 전국 브랜드라 지도에 찍지 않습니다',
      onnuri: '주황 점 = 점포 위치 · 숫자 = 주소 미확인 점포 수(반경 200m)',
      family: '분홍 핀 = 다자녀·임산부 우대 시설',
      century: '초록 핀 = 중기부 지정 백년가게'
    }[S.benefit];
    if (hint) {
      const h = $('#mapHint');
      if (h) { h.textContent = hint; h.classList.remove('is-hidden'); }
    }
  }

  function renderLegend() {
    const on = [];
    if (S.benefit === 'all' || S.benefit === 'chakhan') {
      on.push('<span><i class="sw sw--chakhan"></i>착한가격(조건부 15%)</span>');
    }
    if (S.benefit === 'all' || S.benefit === 'onnuri') {
      on.push('<span><i class="sw sw--onnuri"></i>온누리 점포·구역</span>');
    }
    if (S.benefit === 'all' || S.benefit === 'family') {
      on.push('<span><i class="sw sw--family"></i>다자녀·임산부</span>');
    }
    if (S.benefit === 'all' || S.benefit === 'century') {
      on.push('<span><i class="sw sw--century"></i>백년가게</span>');
    }
    $('.legend').innerHTML = (S.benefit === 'telecom') ? '' : on.join('');
  }

  function renderChipCounts() {
    const cityStores = STORES.filter(s => S.city === 'all' || s.city === S.city);
    const cityZones = ZONES.filter(z => S.city === 'all' || z.city === S.city);
    const cityPins = PINS.filter(p => S.city === 'all' || p.zone.city === S.city);
    const cityFam = FAMILY.filter(f => S.city === 'all' || f.city === S.city);
    const cityCen = CENTURY.filter(c => S.city === 'all' || c.city === S.city);
    $('#nChakhan').textContent = nf.format(cityStores.length);
    $('#nOnnuri').textContent = nf.format(cityPins.length) + '곳';
    $('#nTelecom').textContent = nf.format(DATA.meta.counts.telecomBrands) + '브랜드';
    $('#nFamily').textContent = nf.format(cityFam.length) + '곳';
    $('#nCentury').textContent = nf.format(cityCen.length) + '곳';
  }

  function renderResultLine(R) {
    const bits = [];
    const keep = (n) => n > 0 || !R.searching;   // 검색 중에는 0건 항목을 숨깁니다
    if (showStores() && keep(R.stores.length)) bits.push(`<b>착한가격 ${nf.format(R.stores.length)}</b>곳`);
    if (showZones() && keep(R.shopHits.length || R.pins.length || R.zones.length)) {
      if (R.searching || isTagCat(S.cat)) {
        bits.push(`<b>온누리 점포 ${nf.format(R.pins.length + R.shopHits.length)}</b>곳`);
      } else {
        bits.push(`<b>온누리 ${nf.format(R.zones.length)}</b>구역 · 점포 ${nf.format(R.zones.reduce((a, o) => a + o.z.n, 0))} (개별 확인 ${nf.format(R.pins.length)})`);
      }
    }
    if (showFamily() && keep(R.family.length)) bits.push(`<b>다자녀·임산부 ${nf.format(R.family.length)}</b>곳`);
    if (showCentury() && keep(R.century.length)) bits.push(`<b>백년가게 ${nf.format(R.century.length)}</b>곳`);
    if (S.benefit === 'telecom') bits.push(`<b>${esc(carrierLabel(S.carrier))} ${nf.format(R.telHits.length)}</b>개 혜택`);

    let line = bits.join(' · ');
    if (S.q && !bits.length) line = `‘${esc(S.q)}’ 검색 결과가 없습니다`;
    else if (S.q) line += ` — ‘${esc(S.q)}’ 검색`;
    else if (isTagCat(S.cat)) line += ` — ${esc(S.cat)}`;
    if (S.near && S.pos) line += ' · 가까운 순';
    $('#resultLine').innerHTML = line || '표시할 곳이 없습니다';
  }

  const carrierLabel = (id) => id === 'all' ? '통신사 전체' : (TEL.carriers.find(c => c.id === id)?.name || '');

  // ── 카드 ───────────────────────────────────────────────
  function storeCard(s) {
    const d = distTo(s);
    const both = !!s.onnuri;
    const badges = [];
    badges.push(`<span class="badge ${both ? 'badge--both' : 'badge--chakhan'}" title="${esc(s.pay)} 가맹 등록 업소만 15% (조건부)">${both ? '중복 · ' : ''}착한가격 · 조건부 최대 ${CHAKHAN_RATE}%</span>`);
    if (both) badges.push('<span class="badge badge--onnuri">온누리</span>');
    if (s.price == null) badges.push('<span class="badge badge--paper">가격 미확인</span>');

    const tel = s.tel ? telHref(s.tel) : '';
    return `
    <article class="card${S.active === s.id ? ' is-active' : ''}" data-id="${s.id}" data-kind="store">
      <div class="card-main" role="button" tabindex="0" data-focus="${s.id}">
        <div class="c-top">
          <h3 class="c-name">${esc(s.name)}</h3>${badges.join('')}
        </div>
        <p class="c-sub">${esc(s.induty.replace(/_/g, ' '))} · ${esc(sArea(s))}</p>
        <p class="c-meta"><span>${esc(s.addr)}</span>${d != null ? `<span class="c-dist">${fmtDist(d)}</span>` : ''}</p>
        <p class="c-hours">영업시간 미제공${tel ? ` · <a href="${tel}">방문 전 전화 확인</a>` : ' · 방문 전 확인'}</p>
        <div class="c-price">${s.price != null ? won(s.price) : '—'}<small>${esc(s.menu || '대표메뉴')}</small></div>
      </div>
      <div class="card-acts">
        <a class="act act--nav" href="${naverUrl(s.name, s.addr)}" target="_blank" rel="noopener">네이버 지도</a>
        <a class="act act--kakao" href="${kakaoUrl(s.name, s.lat, s.lng)}" target="_blank" rel="noopener">카카오 길찾기</a>
        ${tel ? `<a class="act act--tel" href="${tel}" aria-label="전화">${telIcon}</a>` : ''}
      </div>
      ${s.onnuri ? `<div class="zone-body"><div class="zone-summary"><button class="zs" data-open-zone="${s.onnuri.zoneId}" style="border:0;cursor:pointer;font-family:inherit">온누리 명단에 같은 이름 · <b>${esc(s.onnuri.zone)}</b> (${s.onnuri.dist}m) →</button></div></div>` : ''}
    </article>`;
  }

  function zoneCard(z) {
    const d = distTo(z);
    const f = S.zoneFilter[z.id] || { q: '', digital: false, limit: 40 };
    const open = S.openZone === z.id;
    return `
    <article class="card card--zone${S.active === z.id ? ' is-active' : ''}" data-id="${z.id}" data-kind="zone">
      <div class="card-main" role="button" tabindex="0" data-zone="${z.id}">
        <div class="c-top">
          <h3 class="c-name">${esc(z.name)}</h3>
          <span class="badge badge--onnuri">온누리</span>
          ${z.hasChakhan ? '<span class="badge badge--both">착한가격 포함</span>' : ''}
          ${z.nk ? `<span class="badge badge--digital">키즈 ${z.nk}</span>` : ''}
          ${z.nf ? `<span class="badge badge--digital">주유소 ${z.nf}</span>` : ''}
        </div>
        <p class="c-sub">${esc(zArea(z))} · ${esc(z.cat)}</p>
        <p class="c-meta"><span>${esc(z.addr)}</span>${d != null ? `<span class="c-dist">${fmtDist(d)}</span>` : ''}</p>
        <div class="c-price">${nf.format(z.n)}<small>가맹점 · 디지털 ${nf.format(z.nd)}</small></div>
      </div>
      <p class="warn">${z.pu ? `개별 주소 미확인 ${nf.format(z.pu)}곳 · 상권 중심 반경 200m 범위` : '모든 점포 위치 확인됨'} · 구역 안 모든 점포가 가맹점은 아닙니다</p>
      <div class="card-acts">
        <button class="act" data-zone="${z.id}">${open ? '접기' : '점포 목록'}</button>
        <a class="act act--nav" href="${naverUrl(z.name, z.addr)}" target="_blank" rel="noopener">네이버 지도</a>
        <a class="act act--kakao" href="${kakaoUrl(z.name, z.lat, z.lng)}" target="_blank" rel="noopener">카카오 길찾기</a>
      </div>
      ${open ? zoneBody(z, f) : ''}
    </article>`;
  }

  function familyCard(f) {
    const d = distTo(f);
    const tel = f.tel ? telHref(f.tel) : '';
    return `
    <article class="card card--family${S.active === f.id ? ' is-active' : ''}" data-id="${f.id}" data-kind="family">
      <div class="card-main" role="button" tabindex="0" data-focus="${f.id}">
        <div class="c-top">
          <h3 class="c-name">${esc(f.name)}</h3>
          <span class="badge badge--family">${esc(f.for)}</span>
          <span class="badge badge--paper">${esc(f.cat)}</span>
          ${(f.tags || []).includes('키즈') ? '<span class="badge badge--digital">키즈</span>' : ''}
        </div>
        <p class="c-sub">${esc(f.area)} · ${esc(f.cat)}</p>
        <p class="c-meta"><span>${esc(f.addr)}</span>${d != null ? `<span class="c-dist">${fmtDist(d)}</span>` : ''}</p>
        <p class="c-hours">${esc(f.cond)}</p>
        <div class="c-price c-price--text">${esc(f.benefit)}<small>대표 혜택</small></div>
      </div>
      <div class="card-acts">
        <a class="act act--nav" href="${naverUrl(f.name, f.addr)}" target="_blank" rel="noopener">네이버 지도</a>
        <a class="act act--kakao" href="${kakaoUrl(f.name, f.lat, f.lng)}" target="_blank" rel="noopener">카카오 길찾기</a>
        ${tel ? `<a class="act act--tel" href="${tel}" aria-label="전화">${telIcon}</a>` : ''}
      </div>
    </article>`;
  }

  function centuryCard(c) {
    const d = distTo(c);
    const tel = c.tel ? telHref(c.tel) : '';
    return `
    <article class="card card--century${S.active === c.id ? ' is-active' : ''}" data-id="${c.id}" data-kind="century">
      <div class="card-main card-main--full" role="button" tabindex="0" data-focus="${c.id}">
        <div class="c-top">
          <h3 class="c-name">${esc(c.name)}</h3>
          <span class="badge badge--century">백년가게</span>
          <span class="badge badge--paper">${esc(c.cat)}</span>
        </div>
        <p class="c-sub">${esc(c.menu)} · ${esc(cArea(c))}</p>
        <p class="c-meta"><span>${esc(c.addr)}</span>${d != null ? `<span class="c-dist">${fmtDist(d)}</span>` : ''}</p>
        <p class="c-hours">${c.note ? esc(c.note) : '중기부·소상공인시장진흥공단 지정(2026-08-20 명단)'}</p>
        ${c.onnuri ? '<p class="c-hours c-hours--ok">온누리 명단에 같은 이름이 있습니다 · 가맹 여부는 점포에서 확인</p>' : ''}
      </div>
      <div class="card-acts">
        <a class="act act--nav" href="${naverUrl(c.name, c.addr)}" target="_blank" rel="noopener">네이버 지도</a>
        <a class="act act--kakao" href="${kakaoUrl(c.name, c.lat, c.lng)}" target="_blank" rel="noopener">카카오 길찾기</a>
        ${tel ? `<a class="act act--tel" href="${tel}" aria-label="전화">${telIcon}</a>` : ''}
      </div>
    </article>`;
  }

  function telCard(car, b) {
    const tiers = b.t.map(([g, t]) => `<li><b>${esc(g)}</b><span>${esc(t)}</span></li>`).join('');
    return `
    <article class="card card--tel" data-id="tel-${car.id}-${encodeURIComponent(b.n)}" data-kind="tel">
      <div class="c-top">
        <h3 class="c-name">${esc(b.n)}</h3>
        <span class="badge badge--tel-${car.id}">${esc(car.name)}</span>
        <span class="badge badge--paper">${esc(b.c)}</span>
      </div>
      <p class="c-sub">${esc(b.b)}</p>
      <ul class="tiers">${tiers}</ul>
      ${b.q ? `<p class="c-hours">${esc(b.q)}</p>` : ''}
      <div class="card-acts">
        <a class="act act--nav" href="${naverUrl(b.n + ' ' + (S.city === '아산시' ? '아산' : S.city === '천안시' ? '천안' : '천안'), '')}" target="_blank" rel="noopener">천안·아산 매장 찾기</a>
      </div>
    </article>`;
  }

  function infoCard(p) {
    return `
    <article class="card card--info">
      <div class="c-top"><h3 class="c-name">${esc(p.n)}</h3><span class="badge badge--family">${esc(p.b)}</span></div>
      <p class="c-sub c-sub--wrap">${esc(p.d)}</p>
      ${p.q ? `<p class="c-hours">${esc(p.q)}</p>` : ''}
    </article>`;
  }

  function marketCard(m) {
    const z = ZONES.find(x => x.id === m.zoneId);
    if (!z) return '';
    return `
    <article class="card card--zone card--market" data-id="${z.id}" data-kind="market">
      <div class="card-main" role="button" tabindex="0" data-zone="${z.id}">
        <div class="c-top">
          <h3 class="c-name">${esc(m.name)}</h3>
          <span class="badge badge--onnuri">온누리 ${ONNURI_RATE}%</span>
          <span class="badge badge--paper">${esc(z.cat)}</span>
        </div>
        <p class="c-sub">${esc(zArea(z))} · ${esc(m.note)}</p>
        <p class="c-meta"><span>${esc(z.addr)}</span></p>
        <div class="c-price">${nf.format(z.n)}<small>가맹점</small></div>
      </div>
      <p class="warn">농할·수산대전 환급 행사는 2026-12-02·11-29 종료 · 지금은 상시 7%만</p>
      <div class="card-acts">
        <button class="act" data-zone="${z.id}">점포 목록</button>
        <a class="act act--nav" href="${naverUrl(z.name, z.addr)}" target="_blank" rel="noopener">네이버 지도</a>
      </div>
    </article>`;
  }

  function zoneBody(z, f) {
    return `
    <div class="zone-body">
      <div class="zone-summary">
        <span class="zs">가맹점 <b>${nf.format(z.n)}</b>곳</span>
        <span class="zs">디지털(앱) <b>${nf.format(z.nd)}</b>곳</span>
        <span class="zs">개별 위치 <b>${nf.format(z.pm)}</b>곳</span>
        <span class="zs">미확인 <b>${nf.format(z.pu)}</b>곳</span>
      </div>
      <div class="zone-tools">
        <input type="search" placeholder="이 구역에서 점포명·품목 검색" value="${esc(f.q)}" data-zsearch="${z.id}">
        <button class="toggle${f.digital ? ' is-on' : ''}" data-ztoggle="${z.id}">디지털만</button>
      </div>
      <div class="zone-listwrap" data-zlist="${z.id}">${zoneShopList(z, f)}</div>
      <p class="zs zs--note">‘좌표’ 점포는 도로명주소·건물 위치가 확인된 곳입니다. ‘반경 200m’ 점포는 구역 중심에서 200m 범위로만 안내합니다. 가맹점 명단은 2026-07-31 기준이며 구역 안 모든 점포가 가맹점은 아닙니다.</p>
    </div>`;
  }

  function zoneShopList(z, f) {
    const q = norm(f.q).trim();
    let list = z.shops;
    if (f.digital) list = list.filter(s => s.d);
    if (q) list = list.filter(s => norm(s.n).includes(q) || norm(s.i || '').includes(q));
    const shown = list.slice(0, f.limit);
    const restN = list.length - shown.length;
    const rows = shown.map(s => {
      const inner = `<span class="sn">${esc(s.n)}</span>
        <span class="badge ${s.d ? 'badge--digital' : 'badge--paper'}">${s.d ? '디지털' : '지류만'}</span>
        <span class="badge ${s.m ? 'badge--pin' : 'badge--zoneonly'}">${s.m ? '좌표' : '반경 200m'}</span>
        <span class="si">${esc(s.i || '')}</span>`;
      return s.m
        ? `<li><button class="shop-pin" type="button" data-pin="${s.pid}" title="지도에서 이 점포 위치 보기">${inner}</button></li>`
        : `<li>${inner}</li>`;
    }).join('');
    return `<ul class="shop-list">${rows || '<li>조건에 맞는 점포가 없습니다</li>'}</ul>`
      + (restN > 0 ? `<button class="shop-more" data-zmore="${z.id}">${restN}곳 더 보기</button>` : '');
  }

  function pinRows(hits) {
    return `<ul class="pin-list">${hits.map(o => {
      const p = o.p;
      return `<li class="prow">
        <button class="prow-b" type="button" data-pin="${p.id}" title="지도에서 이 점포 위치 보기">
          <span class="pr-n">${esc(p.name)}</span>
          <span class="badge ${p.digital ? 'badge--digital' : 'badge--paper'}">${p.digital ? '디지털' : '지류만'}</span>
          <span class="pr-i">${esc(p.item || '')}</span>
          <span class="pr-go" aria-hidden="true">지도</span>
        </button>
        <span class="pr-a">${p.kind === 'jibun' ? '지번 ' : ''}${esc(p.addr || '주소 미확인')} · ${esc(p.zone.name)}</span>
      </li>`;
    }).join('')}</ul>`;
  }

  function shopGroups(hits) {
    const groups = [], at = new Map();
    for (const h of hits) {
      if (!at.has(h.z.id)) { at.set(h.z.id, { z: h.z, items: [] }); groups.push(at.get(h.z.id)); }
      at.get(h.z.id).items.push(h);
    }
    return groups.map(g => `
      <div class="sgroup">
        <button class="sgroup-h" data-open-zone="${g.z.id}" title="구역 카드 열기">
          <span class="sg-name">${esc(g.z.name)}</span>
          <span class="sg-meta">${esc(zArea(g.z))} · ${g.items.length}곳</span>
        </button>
        <ul class="srows">${g.items.map(h => `
          <li class="srow">
            <span class="sr-n">${esc(h.sh.n)}</span>
            <span class="badge ${h.sh.d ? 'badge--digital' : 'badge--paper'}">${h.sh.d ? '디지털' : '지류만'}</span>
            <span class="sr-i">${esc(h.sh.i || '')}</span>
          </li>`).join('')}</ul>
      </div>`).join('');
  }

  function telList(R) {
    const cars = TEL.carriers.filter(c => S.carrier === 'all' || c.id === S.carrier);
    let html = `<div class="tel-guide">
      전국 브랜드 공통 혜택입니다. 매장은 카드의 ‘천안·아산 매장 찾기’로 확인하세요.
      <span class="tel-asof">기준 ${esc(TEL.asOf)} · 공식 멤버십 페이지</span>
    </div>`;
    for (const car of cars) {
      const list = R.telHits.filter(h => h.car.id === car.id);
      if (!list.length) continue;
      html += `<div class="sec"><h2>${esc(car.name)} · ${esc(car.program)}</h2><span class="cnt">${nf.format(list.length)}개</span></div>`;
      html += `<p class="tel-grades">등급 ${car.grades.map(g => `<span>${esc(g)}</span>`).join('')}</p>`;
      html += list.map(h => telCard(car, h.b)).join('');
    }
    if (!R.telHits.length) html = `<div class="empty"><b>조건에 맞는 제휴 브랜드가 없습니다.</b><br>다른 통신사를 골라 보세요.</div>`;
    return html;
  }

  function renderList(R) {
    const el = $('#list');
    let html = '';

    if (S.benefit === 'telecom') {
      el.innerHTML = telList(R);
      return;
    }

    if (S.benefit === 'family') {
      html += `<div class="sec"><h2>다자녀·임산부 공공시설</h2><span class="cnt">${nf.format(R.family.length)}곳</span></div>`;
      html += R.family.map(o => familyCard(o.s)).join('') || emptyBox('조건에 맞는 시설이 없습니다.');
      html += `<div class="sec"><h2>제도·카드 안내</h2></div>`;
      html += `<p class="info-note">${esc(DATA.familyInfo.note)}</p>`;
      html += DATA.familyInfo.programs.map(infoCard).join('');
      el.innerHTML = html;
      return;
    }

    if (S.benefit === 'century') {
      html += `<div class="sec"><h2>천안·아산 백년가게</h2><span class="cnt">${nf.format(R.century.length)}곳</span></div>`;
      html += R.century.map(o => centuryCard(o.s)).join('') || emptyBox('조건에 맞는 백년가게가 없습니다.');
      html += `<div class="sec"><h2>온누리 가맹 전통시장</h2><span class="cnt">${nf.format(MARKETS.length)}곳</span></div>`;
      html += `<p class="info-note">${esc(DATA.marketNotice.text)}</p>`;
      html += MARKETS.map(marketCard).join('');
      el.innerHTML = html;
      return;
    }

    // all / chakhan / onnuri
    const shopMode = R.searching || isTagCat(S.cat);
    const limited = shopMode;
    const listPins = shopMode || S.benefit === 'onnuri';

    if (S.benefit === 'all' && !R.searching) {
      html += `<div class="jump jump--sections">
        <button type="button" data-jump="sec-stores">착한가격 <b>${nf.format(R.stores.length)}</b></button>
        <button type="button" data-jump="sec-zones">온누리 <b>${nf.format(R.zones.length)}</b></button>
        <button type="button" data-jump="sec-family">다자녀 <b>${nf.format(R.family.length)}</b></button>
        <button type="button" data-jump="sec-century">백년가게 <b>${nf.format(R.century.length)}</b></button>
      </div>`;
    }

    if (R.searching || (S.benefit === 'onnuri' && !R.searching)) {
      const parts = [];
      if (R.stores.length && R.searching) parts.push(`<button type="button" data-jump="sec-stores">착한가격 <b>${nf.format(R.stores.length)}</b></button>`);
      if (R.pins.length) parts.push(`<button type="button" data-jump="sec-pins">온누리 점포 <b>${nf.format(R.pins.length)}</b></button>`);
      if (R.shopHits.length) parts.push(`<button type="button" data-jump="sec-shops">구역 단위 <b>${nf.format(R.shopHits.length)}</b></button>`);
      if (R.zones.length) parts.push(`<button type="button" data-jump="sec-zones">구역 <b>${nf.format(R.zones.length)}</b></button>`);
      if (R.family.length && R.searching) parts.push(`<button type="button" data-jump="sec-family">다자녀 <b>${nf.format(R.family.length)}</b></button>`);
      if (R.century.length && R.searching) parts.push(`<button type="button" data-jump="sec-century">백년가게 <b>${nf.format(R.century.length)}</b></button>`);
      if (parts.length > 1) html += `<div class="jump jump--sections">${parts.join('')}</div>`;
    }

    if (showStores() && R.stores.length) {
      const title = R.searching ? '착한가격업소 검색 결과' : (isTagCat(S.cat) ? `착한가격업소 · ${S.cat}` : '착한가격업소');
      html += `<div class="sec" id="sec-stores"><h2>${esc(title)}</h2><span class="cnt">${nf.format(R.stores.length)}곳</span></div>`;
      const shown = limited ? R.stores.slice(0, S.storeLimit) : R.stores;
      html += shown.map(o => storeCard(o.s)).join('');
      const rest = R.stores.length - shown.length;
      if (rest > 0) html += `<button class="more" data-more-store>${nf.format(rest)}곳 더 보기</button>`;
    }

    if (listPins && R.pins.length) {
      const title = isTagCat(S.cat) && !R.searching ? `온누리 점포 · ${S.cat}` : '온누리 점포 · 개별 위치 확인';
      html += `<div class="sec" id="sec-pins"><h2>${esc(title)}</h2><span class="cnt">${nf.format(R.pins.length)}곳</span></div>`;
      html += `<p class="info-note">도로명주소·건물 좌표가 확인된 점포입니다. 이름을 누르면 지도에서 정확한 위치로 이동합니다.</p>`;
      const shown = R.pins.slice(0, S.shopLimit);
      html += pinRows(shown);
      const rest = R.pins.length - shown.length;
      if (rest > 0) html += `<button class="more" data-more-pin>${nf.format(rest)}곳 더 보기</button>`;
    }

    if (shopMode && R.shopHits.length) {
      const title = isTagCat(S.cat) && !R.searching ? `구역 단위 점포 · ${S.cat}` : '온누리 점포 · 구역 단위 (주소 미확인)';
      html += `<div class="sec" id="sec-shops"><h2>${esc(title)}</h2><span class="cnt">${nf.format(R.shopHits.length)}곳</span></div>`;
      html += `<p class="info-note">개별 주소를 확인하지 못한 점포입니다. 구역 이름을 눌러 지도에서 <b>반경 200m 원</b>을 확인하세요.</p>`;
      const shown = R.shopHits.slice(0, S.shopLimit);
      html += shopGroups(shown);
      const rest = R.shopHits.length - shown.length;
      if (rest > 0) html += `<button class="more" data-more-shop>${nf.format(rest)}곳 더 보기</button>`;
    }

    if (showZones() && R.zones.length) {
      const title = R.searching ? '온누리 구역' : '온누리상품권 구역';
      html += `<div class="sec" id="sec-zones"><h2>${esc(title)}</h2><span class="cnt">${nf.format(R.zones.length)}곳 · 가맹점 ${nf.format(R.zones.reduce((a, o) => a + o.z.n, 0))}곳</span></div>`;
      html += R.zones.map(o => zoneCard(o.z)).join('');
    }

    if (showFamily() && R.family.length) {
      const title = R.searching ? '다자녀·임산부 검색 결과' : '다자녀·임산부 우대';
      html += `<div class="sec" id="sec-family"><h2>${esc(title)}</h2><span class="cnt">${nf.format(R.family.length)}곳</span></div>`;
      const shown = limited ? R.family.slice(0, S.famLimit) : R.family;
      html += shown.map(o => familyCard(o.s)).join('');
      const rest = R.family.length - shown.length;
      if (rest > 0) html += `<button class="more" data-more-family>${nf.format(rest)}곳 더 보기</button>`;
    }

    if (showCentury() && R.century.length) {
      const title = R.searching ? '백년가게 검색 결과' : '전통·백년가게';
      html += `<div class="sec" id="sec-century"><h2>${esc(title)}</h2><span class="cnt">${nf.format(R.century.length)}곳</span></div>`;
      const shown = limited ? R.century.slice(0, S.cenLimit) : R.century;
      html += shown.map(o => centuryCard(o.s)).join('');
      const rest = R.century.length - shown.length;
      if (rest > 0) html += `<button class="more" data-more-century>${nf.format(rest)}곳 더 보기</button>`;
    }

    if (!html) {
      let msg = `<b>조건에 맞는 곳이 없습니다.</b><br>검색어를 줄이거나 필터를 ‘전체’로 바꿔 보세요.`;
      if (isTagCat(S.cat)) {
        msg = `<b>착한가격업소에는 ${esc(S.cat)} 업종이 없습니다.</b><br>`
          + `온누리 가맹점 명단 기준 ${nf.format(S.cat === '키즈' ? DATA.meta.counts.onnuriKids : DATA.meta.counts.onnuriFuel)}곳이 있습니다. `
          + `혜택 필터를 ‘전체’로 바꾸면 보입니다.`;
      }
      html = `<div class="empty">${msg}</div>`;
    }
    el.innerHTML = html;
  }

  function emptyBox(msg) {
    return `<div class="empty">${esc(msg)}<br>필터를 ‘전체’로 바꿔 보세요.</div>`;
  }

  // ── 지도 마커 ──────────────────────────────────────────
  function renderMarkers(R) {
    hideZoneCircle();
    zoneLayer.clearLayers();
    onnuriLayer.clearLayers();
    storeLayer.clearLayers();
    familyLayer.clearLayers();
    centuryLayer.clearLayers();
    markers.clear();

    R.mapZones.forEach(z => {
      const m = L.marker([z.lat, z.lng], { icon: zoneIcon(z), title: z.name, pane: 'zonePane' });
      m.bindPopup(zonePopup(z), { maxWidth: 300, minWidth: 260 });
      m.__id = z.id;
      m.on && m.on('click', () => showZoneCircle(z));
      m.addTo(zoneLayer);
      markers.set(z.id, m);
    });

    R.pins.forEach(o => {
      const p = o.p;
      const m = L.marker([p.lat, p.lng], { icon: onnuriIcon(), title: p.name, pane: 'onnuriPane' });
      m.bindPopup(pinPopup(p), { maxWidth: 300, minWidth: 260 });
      m.__id = p.id;
      m.addTo(onnuriLayer);
      markers.set(p.id, m);
    });

    R.stores.forEach(o => {
      const s = o.s;
      const m = L.marker([s.lat, s.lng], { icon: storeIcon(s), title: s.name });
      m.bindPopup(storePopup(s), { maxWidth: 300, minWidth: 260 });
      m.__id = s.id;
      m.addTo(storeLayer);
      markers.set(s.id, m);
    });

    R.family.forEach(o => {
      const f = o.s;
      const m = L.marker([f.lat, f.lng], { icon: familyIcon(), title: f.name, pane: 'familyPane' });
      m.bindPopup(familyPopup(f), { maxWidth: 300, minWidth: 260 });
      m.__id = f.id;
      m.addTo(familyLayer);
      markers.set(f.id, m);
    });

    R.century.forEach(o => {
      const c = o.s;
      const m = L.marker([c.lat, c.lng], { icon: centuryIcon(), title: c.name, pane: 'centuryPane' });
      m.bindPopup(centuryPopup(c), { maxWidth: 300, minWidth: 260 });
      m.__id = c.id;
      m.addTo(centuryLayer);
      markers.set(c.id, m);
    });

    if (!didFit) {
      fitAll({
        stores: R.stores.map(o => o.s),
        zones: R.mapZones,
        family: R.family.map(o => o.s),
        century: R.century.map(o => o.s)
      });
      didFit = true;
    }
  }

  function fitAll({ stores = [], zones = [], family = [], century = [] }) {
    const pts = [...stores, ...zones, ...family, ...century].map(o => [o.lat, o.lng]);
    if (!pts.length) return;
    if (pts.length === 1) { map.setView(pts[0], 16); return; }
    map.fitBounds(L.latLngBounds(pts), { padding: [34, 34], maxZoom: 15 });
  }

  // 구역 대표 핀: 개별 주소를 모르는 점포 안내용 반경 200m 원
  function showZoneCircle(z) {
    hideZoneCircle();
    if (!z || !z.pu) return;
    zoneCircle = L.circle([z.lat, z.lng], {
      radius: 200, color: '#ea580c', weight: 2, opacity: .85,
      fillColor: '#ea580c', fillOpacity: .1, dashArray: '5 4'
    });
    zoneCircleLayer.addLayer(zoneCircle);
  }

  function hideZoneCircle() {
    if (zoneCircleLayer) zoneCircleLayer.clearLayers();
    zoneCircle = null;
  }

  function storePopup(s) {
    const tel = s.tel ? telHref(s.tel) : '';
    return `
    <div class="pop">
      <h3>${esc(s.name)}</h3>
      <div class="p-badges">
        <span class="badge ${s.onnuri ? 'badge--both' : 'badge--chakhan'}">착한가격 · 조건부 최대 ${CHAKHAN_RATE}%</span>
        ${s.onnuri ? '<span class="badge badge--onnuri">온누리 가맹</span>' : ''}
      </div>
      <p class="p-sub">${esc(s.induty.replace(/_/g, ' '))} · ${esc(sArea(s))}</p>
      <div class="p-row"><span>대표메뉴</span><b>${esc(s.menu || '—')}${s.price != null ? ' ' + won(s.price) : ''}</b></div>
      <div class="p-row"><span>결제</span><b>${esc(s.pay)}</b></div>
      <div class="p-row"><span>주소</span><b>${esc(s.addr)}</b></div>
      ${s.tel ? `<div class="p-row"><span>전화</span><b><a href="${tel}">${esc(s.tel)}</a></b></div>` : ''}
      <div class="p-row"><span>영업시간</span><b>${s.hours ? esc(s.hours) : '미제공 · 방문 전 확인'}</b></div>
      ${s.onnuri ? '<p class="p-warn">온누리 명단에 같은 이름이 있는 곳입니다(구역 단위 표시)</p>' : ''}
      <div class="p-acts">
        <a class="act act--nav" href="${naverUrl(s.name, s.addr)}" target="_blank" rel="noopener">네이버</a>
        <a class="act act--kakao" href="${kakaoUrl(s.name, s.lat, s.lng)}" target="_blank" rel="noopener">카카오 길찾기</a>
        ${tel ? `<a class="act act--tel" href="${tel}" aria-label="전화">${telIcon}</a>` : ''}
      </div>
    </div>`;
  }

  function zonePopup(z) {
    return `
    <div class="pop">
      <h3>${esc(z.name)}</h3>
      <div class="p-badges">
        <span class="badge badge--onnuri">온누리 구역</span>
        ${z.hasChakhan ? '<span class="badge badge--both">착한가격 포함</span>' : ''}
        ${z.nk ? `<span class="badge badge--digital">키즈 ${z.nk}</span>` : ''}
        ${z.nf ? `<span class="badge badge--digital">주유소 ${z.nf}</span>` : ''}
      </div>
      <p class="p-sub">${esc(zArea(z))} · ${esc(z.cat)} · ${esc(z.addr)}</p>
      <div class="p-row"><span>가맹점</span><b>${nf.format(z.n)}곳 (디지털 ${nf.format(z.nd)}곳)</b></div>
      <div class="p-row"><span>개별 위치 확인</span><b>${nf.format(z.pm)}곳</b></div>
      <p class="p-warn">${z.pu ? `개별 주소 미확인 점포 ${nf.format(z.pu)}곳 · 상권 중심 반경 200m 범위` : '모든 점포 위치 확인됨'} · 구역 안 모든 점포가 가맹점은 아닙니다</p>
      <div class="p-acts">
        <button class="act" data-open-zone="${z.id}">점포 목록 보기</button>
        <a class="act act--nav" href="${naverUrl(z.name, z.addr)}" target="_blank" rel="noopener">네이버</a>
      </div>
    </div>`;
  }

  function pinPopup(p) {
    const z = p.zone;
    const srcName = p.src === 'ledger' ? '소상공인 상가(상권)정보 2026-09'
      : p.src === 'poi' ? '지도 POI 대조'
      : p.src === 'coupon' ? '온누리 전자상품권 가맹점' : '온누리 가맹점 명단';
    return `
    <div class="pop">
      <h3>${esc(p.name)}</h3>
      <div class="p-badges">
        <span class="badge badge--onnuri">온누리 ${ONNURI_RATE}%</span>
        <span class="badge ${p.digital ? 'badge--digital' : 'badge--paper'}">${p.digital ? '디지털(앱)' : '지류만'}</span>
        ${p.item ? `<span class="badge badge--paper">${esc(p.item)}</span>` : ''}
      </div>
      <div class="p-row"><span>소속 상점가</span><b>${esc(z ? z.name : '')}</b></div>
      <div class="p-row"><span>${p.kind === 'jibun' ? '지번주소' : '도로명주소'}</span><b>${esc(p.addr || '확인 안 됨')}</b></div>
      <div class="p-row"><span>출처</span><b>${esc(srcName)}</b></div>
      <p class="p-warn">건물 좌표로 표시합니다. 가맹 여부·영업은 결제 전 확인하세요.</p>
      <div class="p-acts">
        <a class="act act--nav" href="${naverUrl(p.name, p.addr)}" target="_blank" rel="noopener">네이버</a>
        <a class="act act--kakao" href="${kakaoUrl(p.name, p.lat, p.lng)}" target="_blank" rel="noopener">카카오 길찾기</a>
        ${z ? `<button class="act" data-open-zone="${z.id}">구역 점포</button>` : ''}
      </div>
    </div>`;
  }

  function familyPopup(f) {
    return `
    <div class="pop">
      <h3>${esc(f.name)}</h3>
      <div class="p-badges">
        <span class="badge badge--family">${esc(f.for)}</span>
        <span class="badge badge--paper">${esc(f.cat)}</span>
      </div>
      <p class="p-sub">${esc(f.area)} · ${esc(f.addr)}</p>
      <div class="p-row"><span>혜택</span><b>${esc(f.benefit)}</b></div>
      <p class="p-sub">${esc(f.detail)}</p>
      <p class="p-warn">${esc(f.cond)}</p>
      <div class="p-acts">
        <a class="act act--nav" href="${naverUrl(f.name, f.addr)}" target="_blank" rel="noopener">네이버</a>
        <a class="act act--kakao" href="${kakaoUrl(f.name, f.lat, f.lng)}" target="_blank" rel="noopener">카카오</a>
      </div>
    </div>`;
  }

  function centuryPopup(c) {
    return `
    <div class="pop">
      <h3>${esc(c.name)}</h3>
      <div class="p-badges">
        <span class="badge badge--century">백년가게</span>
        <span class="badge badge--paper">${esc(c.cat)}</span>
      </div>
      <p class="p-sub">${esc(c.menu)} · ${esc(cArea(c))}</p>
      <div class="p-row"><span>주소</span><b>${esc(c.addr)}</b></div>
      ${c.tel ? `<div class="p-row"><span>전화</span><b><a href="${telHref(c.tel)}">${esc(c.tel)}</a></b></div>` : ''}
      <div class="p-row"><span>온누리</span><b>${c.onnuri ? '명단에 같은 이름 있음' : '가맹 여부 미확인'}</b></div>
      <p class="p-warn">2026-08-20 지정 명단 · 영업 여부는 방문 전 확인</p>
      <div class="p-acts">
        <a class="act act--nav" href="${naverUrl(c.name, c.addr)}" target="_blank" rel="noopener">네이버</a>
        <a class="act act--kakao" href="${kakaoUrl(c.name, c.lat, c.lng)}" target="_blank" rel="noopener">카카오 길찾기</a>
      </div>
    </div>`;
  }

  // ── 외부 지도 링크 ─────────────────────────────────────
  function naverUrl(name, addr) {
    return 'https://map.naver.com/p/search/' + encodeURIComponent(name + ' ' + (addr || ''));
  }
  function kakaoUrl(name, lat, lng) {
    return `https://map.kakao.com/link/to/${encodeURIComponent(name)},${lat},${lng}`;
  }

  // ── 상호작용 ───────────────────────────────────────────
  function focusOn(id) {
    const m = markers.get(id);
    if (!m) return;
    setActive(id);
    const zone = ZONE_BY_ID.get(id);
    if (zone) showZoneCircle(zone); else hideZoneCircle();
    const isSmall = FAMILY.some(f => f.id === id) || CENTURY.some(c => c.id === id);
    const isStore = STORES.some(s => s.id === id);
    const isPin = PIN_BY_ID.has(id);
    const ll = m.getLatLng();
    const zoom = Math.max(map.getZoom(), (isStore || isPin) ? 18 : isSmall ? 17 : 16);
    map.flyTo(ll, zoom, { duration: .6 });

    const open = () => { try { m.openPopup(); } catch (e) { /* noop */ } };
    map.once('moveend', () => setTimeout(open, 120));
    setTimeout(() => { if (!m.isPopupOpen || !m.isPopupOpen()) open(); }, 1100);

    if (window.innerWidth <= 900) {
      document.body.classList.remove('map-large');
      $('#map').scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  function setActive(id) {
    S.active = id;
    $$('.card.is-active').forEach(c => c.classList.remove('is-active'));
    $$('.prow.is-active').forEach(c => c.classList.remove('is-active'));
    const key = (typeof CSS !== 'undefined' && CSS.escape) ? CSS.escape(id) : id;
    if (id) {
      $(`.card[data-id="${key}"]`)?.classList.add('is-active');
      $(`.prow[data-id="${key}"]`)?.classList.add('is-active');
    }
  }

  function clearSearch() {
    if (!S.q) return;
    S.q = '';
    const qi = $('#q'); if (qi) qi.value = '';
    const qc = $('#qClear'); if (qc) qc.hidden = true;
  }

  function expandZone(id, scroll = false) {
    const z = ZONES.find(x => x.id === id);
    if (!z) return;
    if (!S.zoneFilter[id]) S.zoneFilter[id] = { q: '', digital: false, limit: 40 };
    const opening = S.openZone !== id;
    clearSearch();
    S.openZone = opening ? id : null;
    if (opening && (S.benefit === 'chakhan' || S.benefit === 'family' || S.benefit === 'century' || S.benefit === 'telecom')) {
      S.benefit = 'all'; syncChips();
    }
    render();
    if (opening && scroll) {
      $(`.card[data-id="${id}"]`)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
    if (opening) focusOn(id); else hideZoneCircle();
  }

  function updateZone(id, patch) {
    S.zoneFilter[id] = Object.assign({ q: '', digital: false, limit: 40 }, S.zoneFilter[id], patch);
    if (patch.q !== undefined) S.zoneFilter[id].limit = 40;
    const z = ZONES.find(x => x.id === id);
    const wrap = document.querySelector(`[data-zlist="${id}"]`);
    if (wrap && z) { wrap.innerHTML = zoneShopList(z, S.zoneFilter[id]); return; }
    const card = document.querySelector(`.card[data-id="${id}"]`);
    const body = card && card.querySelector('.zone-body');
    if (body && z) body.outerHTML = zoneBody(z, S.zoneFilter[id]);
  }

  function resetLimits() {
    S.storeLimit = LIST_PAGE; S.shopLimit = LIST_PAGE;
    S.famLimit = LIST_PAGE; S.cenLimit = LIST_PAGE;
  }

  function refit() {
    if (S.mode === 'tasty') { fitTasty(); return; }
    const R = compute();
    fitAll({
      stores: R.stores.map(o => o.s),
      zones: R.mapZones,
      family: R.family.map(o => o.s),
      century: R.century.map(o => o.s)
    });
  }

  function setBenefit(b) {
    S.benefit = b;
    if (b !== 'telecom') S.carrier = 'all';
    $('#telSub').hidden = b !== 'telecom';
    document.body.classList.toggle('is-list', b === 'telecom');
    syncChips();
    resetLimits();
    S.openZone = null;
    render();
    if (b === 'telecom') return;
    // 지도 영역이 돌아온 뒤 크기를 다시 잡아야 핀이 제자리에 찍힌다
    setTimeout(() => { map.invalidateSize(); refit(); }, 80);
  }

  function bindEvents() {
    document.addEventListener('click', (ev) => {
      const focusBtn = ev.target.closest('[data-focus]');
      if (focusBtn) { focusOn(focusBtn.dataset.focus); return; }

      const pinBtn = ev.target.closest('[data-pin]');
      if (pinBtn) { ev.preventDefault(); focusOn(pinBtn.dataset.pin); return; }

      const zbtn = ev.target.closest('[data-zone]');
      if (zbtn) { ev.preventDefault(); expandZone(zbtn.dataset.zone, true); return; }

      const openZ = ev.target.closest('[data-open-zone]');
      if (openZ) { map.closePopup(); expandZone(openZ.dataset.openZone, true); return; }

      if (ev.target.closest('[data-open-src]')) { openModal(); return; }

      const zt = ev.target.closest('[data-ztoggle]');
      if (zt) {
        const id = zt.dataset.ztoggle;
        const on = !(S.zoneFilter[id] || {}).digital;
        updateZone(id, { digital: on });
        zt.classList.toggle('is-on', on);
        return;
      }
      const zm = ev.target.closest('[data-zmore]');
      if (zm) {
        const id = zm.dataset.zmore;
        updateZone(id, { limit: (S.zoneFilter[id] || {}).limit + 60 });
        return;
      }
      if (ev.target.closest('[data-more-store]')) { S.storeLimit += LIST_PAGE; render(); return; }
      if (ev.target.closest('[data-more-shop]')) { S.shopLimit += LIST_PAGE; render(); return; }
      if (ev.target.closest('[data-more-pin]')) { S.shopLimit += LIST_PAGE; render(); return; }
      if (ev.target.closest('[data-more-family]')) { S.famLimit += LIST_PAGE; render(); return; }
      if (ev.target.closest('[data-more-century]')) { S.cenLimit += LIST_PAGE; render(); return; }
      const jump = ev.target.closest('[data-jump]');
      if (jump) {
        const t = document.getElementById(jump.dataset.jump);
        if (t) t.scrollIntoView({ behavior: 'auto', block: 'start' });
        return;
      }
    });

    document.addEventListener('keydown', (ev) => {
      if (ev.key !== 'Enter' && ev.key !== ' ') return;
      const t = ev.target.closest('.card-main');
      if (!t) return;
      ev.preventDefault();
      if (t.dataset.focus) focusOn(t.dataset.focus);
      else if (t.dataset.zone) expandZone(t.dataset.zone, true);
    });

    document.addEventListener('input', (ev) => {
      const zs = ev.target.closest('[data-zsearch]');
      if (zs) { updateZone(zs.dataset.zsearch, { q: zs.value }); return; }
      if (ev.target.id === 'q') {
        S.q = ev.target.value;
        $('#qClear').hidden = !S.q;
        resetLimits();
        clearTimeout(bindEvents._t);
        bindEvents._t = setTimeout(() => { render(); refit(); }, 180);
      }
    });

    $$('.chip').forEach(b => b.addEventListener('click', () => {
      setBenefit(b.dataset.benefit);
      if (window.innerWidth <= 900) b.scrollIntoView({ behavior: 'smooth', inline: 'center', block: 'nearest' });
    }));

    $$('.tel-b').forEach(b => b.addEventListener('click', () => {
      S.carrier = b.dataset.carrier;
      $$('.tel-b').forEach(x => x.classList.toggle('is-on', x === b));
      S.openZone = null;
      render();
    }));

    $$('.seg-b').forEach(b => b.addEventListener('click', () => {
      S.city = b.dataset.city;
      $$('.seg-b').forEach(x => x.classList.toggle('is-on', x === b));
      resetLimits();
      render(); refit();
    }));

    $('#cat').addEventListener('change', (e) => {
      S.cat = e.target.value;
      if (isTagCat(S.cat) && (S.benefit === 'chakhan' || S.benefit === 'telecom' || S.benefit === 'century')) {
        S.benefit = 'all'; syncChips(); $('#telSub').hidden = true;
      }
      resetLimits();
      render(); refit();
    });

    $('#qClear').addEventListener('click', () => {
      clearSearch();
      resetLimits();
      render(); refit();
    });

    $('#near').addEventListener('click', locate);

    $('#viewToggle').addEventListener('click', () => {
      const large = document.body.classList.toggle('map-large');
      $('#viewToggle').textContent = large ? '목록 보기' : '지도 크게';
      setTimeout(() => {
        measureControls();
        map.invalidateSize();
        if (large) refit();
      }, 80);
    });

    const modal = $('#srcModal');
    const openModal = () => { if (!modal) return; modal.hidden = false; $('#srcClose')?.focus(); };
    const closeModal = () => { if (modal) modal.hidden = true; };
    $('#srcMore')?.addEventListener('click', openModal);
    $('#srcClose')?.addEventListener('click', closeModal);
    modal?.addEventListener('click', (e) => { if (e.target === modal) closeModal(); });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && modal && !modal.hidden) closeModal(); });

    window.addEventListener('resize', () => { measureControls(); map && map.invalidateSize(); });
    if (window.ResizeObserver && $('#controls')) {
      new ResizeObserver(measureControls).observe($('#controls'));
    }
  }

  function syncChips() {
    $$('.chip').forEach(x => {
      const on = x.dataset.benefit === S.benefit;
      x.classList.toggle('is-on', on);
      x.setAttribute('aria-selected', on ? 'true' : 'false');
    });
  }

  function locate() {
    const btn = $('#near');
    if (S.near && S.pos) {
      S.near = false; btn.classList.remove('is-on');
      $('#nearLabel').textContent = '내 주변 거리순';
      userLayer.clearLayers();
      render(); return;
    }
    if (!navigator.geolocation) { alert('이 브라우저에서는 위치를 쓸 수 없습니다.'); return; }
    btn.disabled = true; $('#nearLabel').textContent = '위치 확인 중…';
    navigator.geolocation.getCurrentPosition(
      (p) => {
        S.pos = [p.coords.latitude, p.coords.longitude];
        S.near = true; btn.disabled = false; btn.classList.add('is-on');
        $('#nearLabel').textContent = '거리순 정렬됨';
        userLayer.clearLayers();
        L.circle(S.pos, { radius: Math.min(p.coords.accuracy || 50, 300), color: '#2563eb', weight: 1, fillColor: '#2563eb', fillOpacity: .1 }).addTo(userLayer);
        L.marker(S.pos, { icon: L.divIcon({ className: 'pin pin--user', html: '', iconSize: [16, 16], iconAnchor: [8, 8] }), title: '내 위치' })
          .bindPopup('내 위치').addTo(userLayer);
        render();
      },
      () => {
        btn.disabled = false; $('#nearLabel').textContent = '내 주변 거리순';
        alert('위치를 가져오지 못했습니다. 브라우저의 위치 권한을 허용해 주세요.');
      },
      { enableHighAccuracy: true, timeout: 8000, maximumAge: 60000 }
    );
  }

  // ── 초기화 ─────────────────────────────────────────────
  function renderStats() {
    const c = DATA.meta.counts;
    $('#stats').innerHTML = `
      <span class="stat stat--chakhan"><b>${nf.format(c.stores)}</b>곳 착한가격</span>
      <span class="stat stat--onnuri"><b>${nf.format(c.onnuriMatched != null ? c.onnuriMatched : c.onnuriShops)}</b>곳 온누리 점포</span>
      <span class="stat stat--tel"><b>${nf.format(c.telecomBrands)}</b>개 통신사 혜택</span>
      <span class="stat stat--family"><b>${nf.format(c.family + c.century)}</b>곳 다자녀·백년가게</span>`;
  }

  function renderNotes() {
    const m = DATA.meta;
    const c = m.counts;
    const src = m.sources.map(s =>
      `<li>${esc(s.name)} — 기준일 ${esc(s.asOf)} · <a href="${s.url}" target="_blank" rel="noopener">원문</a></li>`).join('');
    $('#notesBody').innerHTML = `
      <ul>
        <li><b>착한가격업소 ${nf.format(c.stores)}곳</b> (천안 ${c.storesCheonan} · 아산 ${c.storesAsan}) — 행정안전부 공개 좌표·대표메뉴·가격 그대로.</li>
        <li><b>온누리 구역 ${nf.format(c.zones)}곳 · 가맹점 ${nf.format(c.onnuriShops)}곳</b> (천안 ${c.zonesCheonan}구역/${nf.format(c.onnuriShopsCheonan)}곳 · 아산 ${c.zonesAsan}구역/${nf.format(c.onnuriShopsAsan)}곳, 디지털 ${nf.format(c.onnuriDigital)}곳) — 그중 <b>${nf.format(c.onnuriMatched)}곳</b>은 도로명주소·건물 좌표를 확인해 개별 핀으로(천안 ${nf.format(c.onnuriMatchedCheonan)} · 아산 ${nf.format(c.onnuriMatchedAsan)}), <b>${nf.format(c.onnuriUnmatched)}곳</b>은 구역 대표 핀의 <b>반경 200m 원</b>으로 안내합니다.</li>
        <li><b>통신사 제휴 ${nf.format(c.telecomBrands)}개</b> (SKT·KT·LG U+ 각 14~16개) — 2026-12-03 공식 멤버십 페이지에서 확인한 대표 오프라인 브랜드만 실었습니다. 전국 공통이라 지도에 점을 찍지 않습니다.</li>
        <li><b>다자녀·임산부 ${c.family}곳</b> — 천안시·아산시가 할인율을 공개한 공공시설만 지도에 표시. 카드 가맹점(행복키움카드·임신부 우대 스토어)은 개별 명단이 공개되지 않아 제도 안내로만 실었습니다.</li>
        <li><b>백년가게 ${c.century}곳</b> (천안 6 · 아산 6) — 소상공인시장진흥공단 2026-08-20 지정 명단(전국 1,512곳)에서 주소로 골랐습니다. 원본에 업종·좌표·전화가 없어 지도에서 확인한 값을 붙였습니다.</li>
        <li>${esc(m.notes[0])}</li>
        <li>${esc(m.notes[1])}</li>
        <li>온누리 디지털(앱) 할인은 <b>2026-12 현재 ${ONNURI_RATE}%</b>(월 100만원 한도). 10%는 2026-11-02~06 특별할인으로 종료됐고, 2027년 전통시장 5%+5% 개편안은 확정 전입니다.</li>
        <li>${esc(m.notes[3] || '')}</li>
        <li>${esc(m.notes[4] || '')}</li>
      </ul>
      <p style="margin:10px 0 0"><button type="button" class="open-src" data-open-src>157·158·154 숫자 차이 · 기준 표 보기</button></p>
      <p style="margin:10px 0 0"><b>출처</b></p>
      <ul>${src}</ul>`;
  }

  async function init() {
    initMap();
    bindEvents();
    try {
      const res = await fetch('data/stores.json', { cache: 'no-cache' });
      if (!res.ok) throw new Error(res.status);
      DATA = await res.json();
    } catch (e) {
      $('#list').innerHTML = '<div class="empty"><b>데이터를 불러오지 못했습니다.</b><br>'
        + '인터넷 주소(http)로 열었는지 확인해 주세요. 파일을 직접 열었다면 <code>python3 server.py</code>로 실행한 뒤 접속하면 됩니다.</div>';
      return;
    }
    STORES = DATA.stores.map(s => s);
    ZONES = DATA.zones.map(z => {
      z.hasChakhan = STORES.some(s => s.onnuri && s.onnuri.zoneId === z.id);
      if (z.pm == null) z.pm = 0;
      if (z.pu == null) z.pu = z.n;
      ZONE_BY_ID.set(z.id, z);
      return z;
    });
    PINS = (DATA.onnuriPins || []).map(p => {
      const pin = {
        id: p.id, zoneId: p.z, name: p.n, item: p.i, digital: !!p.d,
        lat: p.la, lng: p.ln, addr: p.a, kind: p.k || 'road', src: p.s, zone: ZONE_BY_ID.get(p.z)
      };
      pin.tags = TagsOfPin(pin);
      PIN_BY_ID.set(pin.id, pin);
      return pin;
    });
    FAMILY = DATA.family || [];
    CENTURY = DATA.century || [];
    MARKETS = DATA.markets || [];
    TEL = DATA.telecom || { carriers: [], asOf: '', note: '' };
    const rateEl = $('#onnuriRate');
    if (rateEl) rateEl.textContent = String(ONNURI_RATE);
    renderStats();
    renderNotes();
    render();
    measureControls();
    initModes();
    setTimeout(() => { measureControls(); map.invalidateSize(); }, 200);
  }

  // ════════════════════════════════════════════════════════
  // 🍴 맛있는 지도 (v3.0) — 천안·아산 검증 맛집
  // ════════════════════════════════════════════════════════
  const TS = {
    cert: 'all', city: 'all', cat: 'all', sort: 'cert', q: '',
    near: false, pos: null, limit: 60, active: null, reason: null
  };
  let TASTY = null, tastyMeta = null, tastyLayer = null, tastyReady = false;
  const TASTY_ID = new Map();

  const CERT_BADGE = {
    tv: ['badge--tv', '📺 TV·유튜브'],
    cheonan_matjip: ['badge--matjip', '천안맛집'],
    cheonan_bbangso: ['badge--matjip', '천안빵소'],
    asan_best: ['badge--best', '모범음식점'],
    blue_ribbon: ['badge--blue', '블루리본'],
    century: ['badge--blue', '백년가게'],
    mfds_grade: ['badge--hyg', '위생등급'],
    mfds_ansim: ['badge--ansim', '식품안심업소'],
    chakhan: ['badge--chakhan', '착한가격']
  };
  const DISC_LABEL = {
    chakhan: '착한가격업소 (지역화폐 가맹 시 최대 15%)',
    onnuri: '온누리상품권 가맹 (7%)',
    century: '백년가게 (온누리 가맹 시 7%)'
  };

  function hmatch(hay, t) { return String(hay || '').toLowerCase().includes(t); }

  function tTokens() { return norm(TS.q).trim().split(/\s+/).filter(Boolean); }

  function tHits(r, T) {
    let hits = 0;
    for (const t of T) {
      const hay = [r.name, r.menu, r.dong, r.addr, r.cat, (r.reason || []).join(' ')].map(norm).join(' ');
      if (hay.includes(t)) hits++;
    }
    return hits;
  }

  function tCertOk(r, c) {
    if (c === 'all') return true;
    if (c === 'matjip') return r.certs.includes('cheonan_matjip') || r.certs.includes('cheonan_bbangso');
    if (c === 'best') return r.certs.includes('asan_best');
    if (c === 'hyg') return r.certs.includes('mfds_grade') || r.certs.includes('mfds_ansim');
    if (c === 'blue') return r.certs.includes('blue_ribbon') || r.certs.includes('century');
    if (c === 'tv') return r.certs.includes('tv');
    if (c === 'disc') return (r.discount || []).length > 0;
    return true;
  }

  const tDist = (r) => (TS.pos && r.lat) ? dist(TS.pos, [r.lat, r.lng]) : null;

  function computeTasty() {
    const T = tTokens();
    let list = TASTY.filter(r => tCertOk(r, TS.cert));
    if (TS.city !== 'all') list = list.filter(r => r.city === TS.city);
    if (TS.cat !== 'all') list = list.filter(r => r.cat === TS.cat);
    if (T.length) list = list.filter(r => tHits(r, T) > 0);

    const byName = (a, b) => a.name.localeCompare(b.name, 'ko');
    const st = (r) => (r.stars == null ? -1 : r.stars);
    const rv = (r) => Math.max(r.kakaoReviews || 0, r.starsCount || 0);
    const sorted = list.slice();
    if (T.length && TS.sort === 'cert') {
      sorted.sort((a, b) => tHits(b, T) - tHits(a, T) || b.certs.length - a.certs.length || byName(a, b));
    } else if (TS.sort === 'stars') {
      sorted.sort((a, b) => st(b) - st(a) || rv(b) - rv(a) || byName(a, b));
    } else if (TS.sort === 'reviews') {
      sorted.sort((a, b) => rv(b) - rv(a) || st(b) - st(a) || byName(a, b));
    } else if (TS.sort === 'near' && TS.pos) {
      sorted.sort((a, b) => (tDist(a) ?? 1e12) - (tDist(b) ?? 1e12) || byName(a, b));
    } else {
      sorted.sort((a, b) => b.certs.length - a.certs.length || st(b) - st(a) || byName(a, b));
    }
    return { list: sorted, searching: T.length > 0, T };
  }

  function tBadges(r, max = 4) {
    const out = [];
    const seen = new Set();
    for (const c of r.certs) {
      const m = CERT_BADGE[c];
      if (!m || seen.has(m[1])) continue;
      seen.add(m[1]);
      let label = m[1];
      let title = '';
      if (c === 'tv') {
        title = (r.reason || []).join(' · ');
      }
      if (c === 'mfds_grade') {
        const g = (r.certDetail || []).find(x => x.code === 'mfds_grade');
        label = g && g.grade ? `위생 ${g.grade}` : '위생등급';
      }
      out.push(`<span class="badge ${m[0]}"${title ? ` title="${esc(title)}"` : ''}>${esc(label)}</span>`);
    }
    if ((r.discount || []).length) {
      out.unshift('<span class="badge badge--disc" title="우리동네 할인 지도 연동">💸 할인 포함</span>');
    }
    if (out.length > max) {
      const rest = out.length - max;
      return out.slice(0, max).join('') + `<span class="badge badge--paper">+${rest}</span>`;
    }
    return out.join('');
  }

  function tReason(r) {
    const lines = (r.reason || []).slice(0, 2);
    if (!lines.length) return '<p class="t-reason">선정 배경 정보 없음</p>';
    return `<div class="t-reason"><b>선정 배경</b> · ${esc(lines.join(' · '))}</div>`;
  }

  function tMenu(r) {
    return r.menu
      ? `<p class="t-menu">대표메뉴 <b>${esc(r.menu)}</b></p>`
      : '<p class="t-menu t-menu--none">대표메뉴 미제공 · 네이버 지도에서 확인</p>';
  }

  function tRate(r) {
    const bits = [];
    if (r.stars != null) {
      bits.push(`<span class="stars">★</span><span class="st">${r.stars.toFixed(1)}</span>`
        + ` <span class="muted">구글 ${nf.format(r.starsCount || 0)}</span>`);
    }
    if (r.kakaoReviews != null) {
      bits.push(`<span class="muted">카카오 리뷰 ${nf.format(r.kakaoReviews)}</span>`);
    }
    if (!bits.length) {
      return `<p class="t-rate"><span class="muted">리뷰 정보 없음 ·</span>`
        + ` <a href="${naverUrl(r.name, r.addr)}" target="_blank" rel="noopener">네이버에서 보기</a></p>`;
    }
    return `<p class="t-rate">${bits.join('<span class="muted">·</span>')}</p>`;
  }

  function tDisc(r) {
    const ds = r.discount || [];
    if (!ds.length) {
      return '<p class="t-disc"><span class="badge badge--nodel">할인 연동 없음 (일반 맛집)</span></p>';
    }
    const label = {
      chakhan: '💸 착한가격 (최대 15%)',
      onnuri: '💸 온누리 (7%)',
      century: '💸 백년가게 (온누리 7%)'
    };
    return `<p class="t-disc">${ds.map(d => `<span class="badge badge--disc">${esc(label[d] || d)}</span>`).join('')}</p>`;
  }

  function tCard(r) {
    const d = tDist(r);
    const tel = r.tel ? telHref(r.tel) : '';
    const area = [r.city === '아산시' ? '아산' : '천안', r.gu, r.dong].filter(Boolean).join(' ');
    return `
    <article class="card card--tasty${TS.active === r.id ? ' is-active' : ''}" data-id="${r.id}" data-kind="tasty">
      <div class="card-main" role="button" tabindex="0" data-tfocus="${r.id}">
        <div class="c-top">
          <h3 class="c-name">${esc(r.name)}</h3>${tBadges(r)}
        </div>
        <p class="c-sub">${esc(r.cat)} · ${esc(area)}</p>
        <p class="c-meta"><span>${esc(r.addr)}</span>${d != null ? `<span class="c-dist">${fmtDist(d)}</span>` : ''}</p>
        ${tMenu(r)}
        ${tReason(r)}
        ${tRate(r)}
        ${tDisc(r)}
      </div>
      <div class="card-acts">
        <a class="act act--nav" href="${naverUrl(r.name, r.addr)}" target="_blank" rel="noopener">네이버 지도</a>
        <a class="act act--kakao" href="${kakaoUrl(r.name, r.lat, r.lng)}" target="_blank" rel="noopener">카카오 길찾기</a>
        ${tel ? `<a class="act act--tel" href="${tel}" aria-label="전화">${telIcon}</a>` : ''}
      </div>
    </article>`;
  }

  function tPopup(r) {
    const tel = r.tel ? telHref(r.tel) : '';
    const area = [r.city === '아산시' ? '아산' : '천안', r.gu, r.dong].filter(Boolean).join(' ');
    return `
    <div class="pop">
      <h3>${esc(r.name)}</h3>
      <div class="p-badges">${tBadges(r, 6)}</div>
      <p class="p-sub">${esc(r.cat)} · ${esc(area)}</p>
      <div class="p-row"><span>대표메뉴</span><b>${r.menu ? esc(r.menu) : '미제공'}</b></div>
      <div class="p-row"><span>주소</span><b>${esc(r.addr)}</b></div>
      ${tel ? `<div class="p-row"><span>전화</span><b><a href="${tel}">${esc(r.tel)}</a></b></div>` : ''}
      <div class="p-row"><span>평점</span><b>${r.stars != null ? '★ ' + r.stars.toFixed(1) + ' (구글 ' + nf.format(r.starsCount || 0) + ')' : '구글 정보 없음'}</b></div>
      <div class="p-row"><span>카카오 리뷰</span><b>${r.kakaoReviews != null ? nf.format(r.kakaoReviews) + '건' : '정보 없음'}</b></div>
      ${(r.reason || []).length ? `<p class="p-warn p-warn--reason"><b>선정 배경</b><br>${r.reason.slice(0, 3).map(esc).join('<br>')}</p>` : ''}
      ${(r.discount || []).length
        ? `<p class="p-warn p-warn--ok">💸 우리동네 할인 지도 연동 · ${r.discount.map(x => esc(DISC_LABEL[x] || x)).join(' · ')}</p>`
        : '<p class="p-warn">💸 할인 연동 없음 (일반 맛집) · 지역화폐 가맹 여부는 현장 확인</p>'}
      <div class="p-acts">
        <a class="act act--nav" href="${naverUrl(r.name, r.addr)}" target="_blank" rel="noopener">네이버 지도</a>
        <a class="act act--kakao" href="${kakaoUrl(r.name, r.lat, r.lng)}" target="_blank" rel="noopener">카카오 길찾기</a>
        ${tel ? `<a class="act act--tel" href="${tel}" aria-label="전화">${telIcon}</a>` : ''}
      </div>
    </div>`;
  }

  function tastyPinIcon(r) {
    let cls = 't-pin--hyg';
    if (r.certs.includes('blue_ribbon') || r.certs.includes('century')) cls = 't-pin--blue';
    else if (r.certs.includes('tv')) cls = 't-pin--tv';
    else if (r.certs.includes('cheonan_matjip') || r.certs.includes('cheonan_bbangso')) cls = 't-pin--matjip';
    else if (r.certs.includes('asan_best')) cls = 't-pin--best';
    else if ((r.discount || []).length) cls = 't-pin--disc';
    return L.divIcon({
      className: '', html: `<span class="t-pin ${cls}"></span>`,
      iconSize: [15, 15], iconAnchor: [7, 15], popupAnchor: [0, -14]
    });
  }

  function fitTasty() {
    if (!TASTY) return;
    const list = computeTasty().list.filter(r => r.lat);
    if (!list.length) return;
    const pts = list.map(r => [r.lat, r.lng]);
    if (pts.length === 1) { map.setView(pts[0], 16); return; }
    map.fitBounds(L.latLngBounds(pts), { padding: [34, 34], maxZoom: 15 });
  }

  function renderTasty() {
    const R = computeTasty();
    const el = $('#list');
    const shown = R.list.slice(0, TS.limit);
    let html = '';
    if (!R.list.length) {
      html = `<div class="empty"><b>조건에 맞는 맛집이 없습니다.</b><br>`
        + `검색어를 줄이거나 필터를 ‘전체’로 바꿔 보세요.</div>`;
    } else {
      html += `<div class="tsec"><h2>${R.searching ? '검색 결과' : '검증 맛집'}</h2>`
        + `<span class="cnt">${nf.format(R.list.length)}곳</span></div>`;
      html += shown.map(tCard).join('');
      if (R.list.length > shown.length) {
        html += `<button class="tmore" type="button" data-tmore>${nf.format(R.list.length - shown.length)}곳 더 보기</button>`;
      }
    }
    el.innerHTML = html;
    renderTastyMarkers(R);
    renderTastyLine(R);
    renderTastyCounts();
  }

  function renderTastyMarkers(R) {
    if (!tastyLayer) {
      tastyLayer = L.markerClusterGroup(Object.assign(clusterOpts(' cluster--tasty'), {
        maxClusterRadius: 46, disableClusteringAtZoom: 18
      }));
    }
    tastyLayer.clearLayers();
    TASTY_ID.clear();
    R.list.forEach(r => {
      if (!r.lat) return;
      const m = L.marker([r.lat, r.lng], { icon: tastyPinIcon(r), title: r.name });
      m.bindPopup(tPopup(r), { maxWidth: 310, minWidth: 270 });
      m.__id = r.id;
      tastyLayer.addLayer(m);
      TASTY_ID.set(r.id, m);
    });
    if (!map.hasLayer(tastyLayer)) map.addLayer(tastyLayer);
    if (!TS._fit && R.list.length) {
      const pts = R.list.filter(r => r.lat).map(r => [r.lat, r.lng]);
      if (pts.length === 1) map.setView(pts[0], 16);
      else if (pts.length) map.fitBounds(L.latLngBounds(pts), { padding: [34, 34], maxZoom: 15 });
      TS._fit = true;
    }
  }

  function renderTastyLine(R) {
    const c = tastyMeta.counts;
    let line = TS.q
      ? `🍴 <b>${nf.format(R.list.length)}</b>곳 — ‘${esc(TS.q)}’ 검색`
      : `🍴 <b>${nf.format(R.list.length)}</b>곳${TS.city === 'all' ? ` · 천안 ${nf.format(R.list.filter(r => r.city === '천안시').length)} · 아산 ${nf.format(R.list.filter(r => r.city === '아산시').length)}` : ''}`;
    if (TS.near && TS.pos) line += ' · 가까운 순';
    $('#resultLine').innerHTML = line;
    const notice = {
      all: `공식·공공 자료로 확인된 곳만 실었습니다. <b>선정 배경</b>은 원자료에 적힌 지정 사실만 표시합니다.`,
      matjip: '천안시가 공식 지정한 <b>「천안맛집」62곳 + 「천안빵소」23곳</b>입니다.',
      best: '아산시가 지정한 <b>모범음식점</b> 가운데 현재 영업 중·지정 유지 중인 곳입니다.',
      hyg: '식약처 <b>위생등급(매우우수·우수)</b>과 2026년 통합된 <b>식품안심업소</b> 지정 업소입니다.',
      blue: '<b>블루리본 서베이 2025 서부내륙권 100선</b> 천안 8곳과 <b>중기부 백년가게</b> 음식점입니다.',
      tv: '<b>TV·유튜브</b> 방송에서 소개된 천안·아산 맛집입니다. 프로그램·회차·방영일은 <b>선정 배경</b>에, 현재 영업 여부·주소·좌표는 카카오맵·구글 지도로 2026-12-03 다시 확인했습니다.',
      disc: '<b>우리동네 할인 지도</b>의 착한가격·온누리·백년가게와 이름·좌표(120m 이내)로 맞은 곳만 표시합니다.'
    }[TS.cert] || '';
    $('#notice').innerHTML = notice;
    const h = $('#mapHint');
    if (h) {
      if (!R.list.length) { h.textContent = '핀을 누르면 상세 정보가 열립니다'; h.classList.remove('is-hidden'); }
    }
    $('#tastyLegend').innerHTML = '<span><i class="sw sw--blue"></i>블루리본·백년가게</span>'
      + '<span><i class="sw sw--tv"></i>TV·유튜브</span>'
      + '<span><i class="sw sw--matjip"></i>천안맛집</span><span><i class="sw sw--best"></i>모범음식점</span>'
      + '<span><i class="sw sw--hyg"></i>위생등급</span><span><i class="sw sw--disc"></i>할인 포함</span>';
  }

  function renderTastyCounts() {
    const cnt = (f) => TASTY.filter(f).length;
    $('#tNAll').textContent = nf.format(TASTY.length);
    $('#tNMatjip').textContent = nf.format(cnt(r => r.certs.includes('cheonan_matjip') || r.certs.includes('cheonan_bbangso')));
    $('#tNBest').textContent = nf.format(cnt(r => r.certs.includes('asan_best')));
    $('#tNHyg').textContent = nf.format(cnt(r => r.certs.includes('mfds_grade') || r.certs.includes('mfds_ansim')));
    $('#tNBlue').textContent = nf.format(cnt(r => r.certs.includes('blue_ribbon') || r.certs.includes('century')));
    $('#tNTv').textContent = nf.format(cnt(r => r.certs.includes('tv')));
    $('#tNDisc').textContent = nf.format(cnt(r => (r.discount || []).length));
  }

  function renderTastyStats() {
    const c = tastyMeta.counts;
    $('#statsTasty').innerHTML = `
      <span class="stat stat--chakhan"><b>${nf.format(c.total)}</b>곳 검증 맛집</span>
      <span class="stat stat--family"><b>${nf.format(c.cheonanMatjip + c.cheonanBbangso + c.asanBest)}</b>곳 공식 지정</span>
      <span class="stat stat--tel"><b>${nf.format(c.mfdsVeryGood + c.mfdsGood + c.mfdsAnslim)}</b>곳 위생 인증</span>
      <span class="stat stat--onnuri"><b>${nf.format(c.discount)}</b>곳 할인 연동</span>`;
  }

  function renderTastyNotes() {
    const m = tastyMeta;
    const c = m.counts;
    const src = m.sources.map(s => `<li>${esc(s.name)} — 기준 ${esc(s.asOf)} · <a href="${s.url}" target="_blank" rel="noopener">원문</a></li>`).join('');
    $('#notesBody').innerHTML = `
      <ul>
        <li><b>전체 ${nf.format(c.total)}곳</b> (천안 ${nf.format(c.cheonan)} · 아산 ${nf.format(c.asan)}) — 중복 제거 후 좌표 확인 <b>${nf.format(c.coord)}곳</b>(${Math.round(c.coord / c.total * 1000) / 10}%).</li>
        <li><b>천안맛집 ${c.cheonanMatjip}곳 · 천안빵소 ${c.cheonanBbangso}곳</b> — 천안시 공식 지정(업소명·주소·연락처·대표메뉴).</li>
        <li><b>아산 모범음식점 ${c.asanBest}곳</b> — 행안부 모범음식점정보(2025-11-27) 중 영업 중·지정 유지 업소.</li>
        <li><b>위생등급 ${c.mfdsVeryGood + c.mfdsGood}곳</b>(매우우수 ${c.mfdsVeryGood} · 우수 ${c.mfdsGood}) + <b>식품안심업소 ${c.mfdsAnslim}곳</b> — 식약처 공개 명단.</li>
        <li><b>블루리본 ${c.blueRibbon}곳 · 백년가게 ${c.century}곳</b> — 2025 서부내륙권 100선(천안 8곳), 중기부 지정.</li>
        <li><b>할인 연동 ${c.discount}곳</b>(착한가격 ${c.chakhan} · 온누리 ${c.onnuri} · 백년가게 포함) — 이름과 좌표(120m 이내)로 교차 확인.</li>
        <li><b>대표메뉴 ${nf.format(c.menu)}곳 · 전화 ${nf.format(c.tel)}곳</b> — 원자료에 있는 값만. 없으면 ‘대표메뉴 미제공’.</li>
        <li><b>별점 ${c.stars}곳(구글) · 리뷰수 ${nf.format(c.kakao)}곳(카카오)</b> — 네이버 플레이스는 자동 접근 차단으로 미수집.</li>
      </ul>
      <p style="margin:10px 0 0"><b>출처</b></p><ul>${src}</ul>`;
  }

  function tFocusOn(id) {
    const m = TASTY_ID.get(id);
    if (!m) return;
    TS.active = id;
    $$('.card.is-active').forEach(c => c.classList.remove('is-active'));
    const card = document.querySelector(`.card[data-id="${id}"]`);
    if (card) card.classList.add('is-active');
    const ll = m.getLatLng();
    map.flyTo(ll, Math.max(map.getZoom(), 18), { duration: .6 });
    const open = () => { try { m.openPopup(); } catch (e) { /* noop */ } };
    map.once('moveend', () => setTimeout(open, 120));
    setTimeout(() => { if (!m.isPopupOpen || !m.isPopupOpen()) open(); }, 1100);
    if (window.innerWidth <= 900) {
      document.body.classList.remove('map-large');
      $('#map').scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  function tLocate() {
    if (!navigator.geolocation) {
      alert('이 브라우저에서는 위치를 쓸 수 없습니다.');
      TS.sort = 'cert'; const s = $('#tsort'); if (s) s.value = 'cert';
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (p) => {
        TS.pos = [p.coords.latitude, p.coords.longitude];
        TS.near = true;
        if (userLayer) {
          userLayer.clearLayers();
          L.circle(TS.pos, { radius: Math.min(p.coords.accuracy || 50, 300), color: '#2563eb', weight: 1, fillColor: '#2563eb', fillOpacity: .1 }).addTo(userLayer);
          L.marker(TS.pos, { icon: L.divIcon({ className: 'pin pin--user', html: '', iconSize: [16, 16], iconAnchor: [8, 8] }), title: '내 위치' }).addTo(userLayer);
        }
        TS._fit = false;
        renderTasty();
      },
      () => {
        alert('위치를 가져오지 못했습니다. 브라우저의 위치 권한을 허용해 주세요.');
        TS.sort = 'cert'; const s = $('#tsort'); if (s) s.value = 'cert';
      },
      { enableHighAccuracy: true, timeout: 8000, maximumAge: 60000 }
    );
  }

  function bindTasty() {
    document.addEventListener('click', (ev) => {
      const tf = ev.target.closest('[data-tfocus]');
      if (tf) { tFocusOn(tf.dataset.tfocus); return; }
      if (ev.target.closest('[data-tmore]')) { TS.limit += 60; renderTasty(); return; }
    });
    document.addEventListener('keydown', (ev) => {
      if (ev.key !== 'Enter' && ev.key !== ' ') return;
      const t = ev.target.closest('.card-main');
      if (!t || !t.dataset.tfocus) return;
      ev.preventDefault();
      tFocusOn(t.dataset.tfocus);
    });
    document.addEventListener('input', (ev) => {
      if (ev.target.id !== 'tq') return;
      TS.q = ev.target.value;
      $('#tqClear').hidden = !TS.q;
      TS.limit = 60;
      clearTimeout(bindTasty._t);
      bindTasty._t = setTimeout(() => { renderTasty(); }, 180);
    });
    $$('.tchip').forEach(b => b.addEventListener('click', () => {
      TS.cert = b.dataset.cert;
      $$('.tchip').forEach(x => {
        const on = x === b;
        x.classList.toggle('is-on', on);
        x.setAttribute('aria-selected', on ? 'true' : 'false');
      });
      TS.limit = 60; TS._fit = false;
      renderTasty();
      if (window.innerWidth <= 900) b.scrollIntoView({ behavior: 'smooth', inline: 'center', block: 'nearest' });
    }));
    $$('.tseg').forEach(b => b.addEventListener('click', () => {
      TS.city = b.dataset.city;
      $$('.tseg').forEach(x => {
        const on = x === b;
        x.classList.toggle('is-on', on);
        x.setAttribute('aria-selected', on ? 'true' : 'false');
      });
      TS.limit = 60; TS._fit = false;
      renderTasty();
    }));
    $('#tcat').addEventListener('change', (e) => { TS.cat = e.target.value; TS.limit = 60; TS._fit = false; renderTasty(); });
    $('#tsort').addEventListener('change', (e) => {
      TS.sort = e.target.value;
      TS.limit = 60;
      if (TS.sort === 'near') { tLocate(); return; }
      renderTasty();
    });
    $('#tqClear').addEventListener('click', () => {
      TS.q = ''; $('#tq').value = ''; $('#tqClear').hidden = true;
      TS.limit = 60; renderTasty();
    });
  }

  async function loadTasty() {
    if (tastyReady) return;
    const res = await fetch('data/tasty.json', { cache: 'no-cache' });
    if (!res.ok) throw new Error(res.status);
    const d = await res.json();
    TASTY = d.restaurants;
    tastyMeta = d.meta;
    tastyReady = true;
    renderTastyStats();
    renderTastyNotes();
    renderTastyCounts();
    const row = $('#srcTastyRow');
    if (row) {
      const c = tastyMeta.counts;
      const hyg = TASTY.filter(r => r.certs.includes('mfds_grade') || r.certs.includes('mfds_ansim')).length;
      row.innerHTML = `<b>천안맛집 ${c.cheonanMatjip} · 천안빵소 ${c.cheonanBbangso} · 아산 모범음식점 ${c.asanBest}`
        + ` · 위생등급(매우우수·우수) ${c.mfdsVeryGood + c.mfdsGood} · 식품안심업소 ${c.mfdsAnslim}`
        + ` · 블루리본 ${c.blueRibbon} · 백년가게 ${c.century} · 착한가격 ${c.chakhan}</b>`
        + `<br>중복 제거 후 <b>${nf.format(c.total)}곳</b> · 좌표 확인 ${nf.format(c.coord)}곳(${Math.round(c.coord / c.total * 1000) / 10}%)`
        + ` · 위생 인증 ${nf.format(hyg)}곳`;
    }
  }

  function setMode(mode) {
    if (S.mode === mode) return;
    S.mode = mode;
    const tasty = mode === 'tasty';
    document.body.classList.toggle('mode-tasty', tasty);
    document.body.classList.toggle('mode-money', !tasty);
    $$('.mode').forEach(b => {
      if (!b.dataset.mode) return;   // 🎓 내 아이 교육지도 — 다른 사이트로 가는 링크
      const on = b.dataset.mode === mode;
      b.classList.toggle('is-on', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    $$('[data-panel]').forEach(p => { p.hidden = p.dataset.panel !== mode; });
    $('#stats').hidden = tasty;
    $('#statsTasty').hidden = !tasty;
    $('#controlsMoney').hidden = tasty;
    $('#controlsTasty').hidden = !tasty;
    $('.legend').hidden = tasty;
    $('#tastyLegend').hidden = !tasty;
    $('#mapLegend').hidden = tasty;
    $('#mapLegendTasty').hidden = !tasty;
    document.body.classList.remove('is-list', 'map-large');
    const vt = $('#viewToggle'); if (vt) vt.textContent = '지도 크게';
    hideZoneCircle();

    const moneyLayers = [storeLayer, zoneLayer, onnuriLayer, familyLayer, centuryLayer, userLayer];
    if (tasty) {
      moneyLayers.forEach(l => l && map.removeLayer(l));
      map.closePopup();
      (async () => {
        try { await loadTasty(); }
        catch (e) {
          $('#list').innerHTML = '<div class="empty"><b>맛있는 지도 데이터를 불러오지 못했습니다.</b><br>'
            + '인터넷 주소(http)로 열었는지 확인해 주세요.</div>';
          return;
        }
        TS._fit = false;
        renderTasty();
        setTimeout(() => { measureControls(); map.invalidateSize(); }, 60);
      })();
    } else {
      if (tastyLayer) map.removeLayer(tastyLayer);
      map.closePopup();
      moneyLayers.forEach(l => l && map.addLayer(l));
      render();
      setTimeout(() => { measureControls(); map.invalidateSize(); refit(); }, 80);
    }
    setTimeout(measureControls, 60);
  }

  // 다른 지도에서 건너올 때 ?mode=tasty · ?mode=money · #tasty 로 바로 열기
  function modeFromUrl() {
    if (typeof location === 'undefined') return null;
    const q = String(location.search || '');
    const h = String(location.hash || '');
    const raw = q.replace(/^\?/, '') + '&' + h.replace(/^#/, '');
    for (const kv of raw.split('&')) {
      const i = kv.indexOf('=');
      const k = decodeURIComponent(i < 0 ? kv : kv.slice(0, i)).toLowerCase();
      const v = i < 0 ? '' : decodeURIComponent(kv.slice(i + 1)).toLowerCase();
      if (k === 'mode' && (v === 'tasty' || v === 'money')) return v;
      if (k === 'tasty' || k === 'money') return k;   // #tasty · #money
    }
    return null;
  }

  function initModes() {
    $$('.mode').forEach(b => {
      if (!b.dataset.mode) return;   // 링크 탭은 눌리면 그냥 이동
      b.addEventListener('click', () => setMode(b.dataset.mode));
    });
    bindTasty();
    const fromUrl = modeFromUrl();
    if (fromUrl) setMode(fromUrl);
  }

  document.addEventListener('DOMContentLoaded', init);
})();
