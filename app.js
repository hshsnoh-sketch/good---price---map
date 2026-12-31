/* 천안·아산 우리동네 할인 지도 (v3.11) — 착한가격 · 온누리(개별 좌표) · 통신사 · 다자녀·임산부 · 전통시장 */
(() => {
  'use strict';

  // ── 설정 ───────────────────────────────────────────────
  // 온누리상품권 디지털(앱·카드) 구매 할인율 — 2027.01.01 중기부 제도 개편.
  // 구매 할인 5% + 사용처별 자동 환급(전통시장 5%·비수도권 골목상권 3%·수도권 골목상권 2%) → 합산 전통시장 10%·비수도권 8%·수도권 7%. 지류는 환급 없음.
  const ONNURI_RATE = 5;
  const ONNURI_MARKET_TOTAL = 10;
  // 천안사랑카드 2027년 캐시백 11%(월 40만원까지) · 아산페이 10% 선할인 + 2027년 1월 1% 추가 캐시백.
  const CHAKHAN_RATE = 11;
  const LIST_PAGE = 50;          // 검색 결과 한 번에 보여 줄 최대 건수

  const S = {
    mode: 'money',       // money | tasty  (상단 2대 모드)
    benefit: 'all',      // all | chakhan | onnuri | telecom | family | market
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
    famLimit: LIST_PAGE
  };

  let DATA, STORES, ZONES, FAMILY, MARKETS, TEL, PINS;
  let map, storeLayer, zoneLayer, onnuriLayer, familyLayer, marketLayer, userLayer, zoneCircleLayer;
  const markers = new Map();   // id -> marker
  const ZONE_BY_ID = new Map();
  const PIN_BY_ID = new Map();
  let zoneCircle = null;
  let didFit = false;

  // 핀 정보창(팝업) 설정 — 지도 클릭으로 닫히는 처리는 app 쪽에서 직접(핀 탭 직후 오는
  // 모바일 고스트 탭/중복 클릭에 닫히지 않도록) 한다.
  const POPUP_OPTS = { maxWidth: 310, minWidth: 250, closeOnClick: false, autoPan: true, autoPanPaddingTopLeft: [12, 52], autoPanPaddingBottomRight: [12, 16] };
  let lastPinTapAt = 0;   // 마지막으로 핀을 누른 시각 (ms)
  let activePopup = null; // { id, popup } — 지도에 직접 띄운 정보창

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
    const warmSageStyle = 'map-style-warm-sage.json?v=20261204-4';   // 캐시 무력화(디자인 갱신 즉시 반영)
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
    map.createPane('marketPane');
    map.getPane('marketPane').style.zIndex = 630;
    marketLayer = L.markerClusterGroup(Object.assign(clusterOpts(' cluster--market'), {
      clusterPane: 'marketPane', maxClusterRadius: 44
    }));
    userLayer = L.layerGroup();
    zoneCircleLayer = L.layerGroup();
    map.addLayer(zoneLayer);
    map.addLayer(onnuriLayer);
    map.addLayer(marketLayer);
    map.addLayer(familyLayer);
    map.addLayer(storeLayer);
    map.addLayer(zoneCircleLayer);
    map.addLayer(userLayer);

    map.on('click', () => {
      // 핀을 누른 직후 도착하는 지도 클릭(모바일 고스트 탭·중복 클릭)은 무시한다.
      // 그대로 닫아 버리면 방금 연 정보창이 곧바로 사라진다.
      if (Date.now() - lastPinTapAt < 700) return;
      map.closePopup();
      setActive(null);
      hideZoneCircle();
    });
    map.on('popupclose', (e) => {
      if (!activePopup || !e || e.popup === activePopup.popup) activePopup = null;
    });
    map.on('zoomend moveend', hideHintSoon);
  }

  // ── 핀 정보창 ─────────────────────────────────────────
  // 정보창을 마커에 bindPopup으로 매달면, 정보창이 열리며 지도가 autoPan으로 움직일 때
  // Leaflet.MarkerCluster가 화면 밖으로 밀린 마커를 지도에서 removeLayer 하면서
  // (markercluster _moveEnd → _recursivelyRemoveChildrenFromMap) 팝업까지 같이 닫힌다.
  // 그래서 정보창은 마커가 아니라 지도에 직접 띄워(L.popup().openOn(map)) 마커 수명과 분리한다.
  function bindPinPopup(m, html, opts) {
    m.__popupHtml = html;
    m.__popupOpts = opts || null;
    m.on('click', () => {
      lastPinTapAt = Date.now();
      showPinPopup(m);
    });
  }

  function showPinPopup(m, html) {
    if (!m) return;
    const id = m.__id;
    if (activePopup && activePopup.id === id && map.hasLayer(activePopup.popup)) return;  // 이미 열려 있으면 그대로
    const opts = Object.assign({}, POPUP_OPTS, m.__popupOpts || {});
    map.closePopup();
    const popup = L.popup(opts)
      .setLatLng(m.getLatLng())
      .setContent(html != null ? html : m.__popupHtml);
    popup.openOn(map);
    activePopup = { id: id, popup: popup };
  }

  // 다시 그리기(render) 뒤: 열려 있던 정보창의 마커가 사라졌으면 닫고, 아니면 그대로 둔다.
  function prunePopup() {
    if (!activePopup) return;
    if (!map.hasLayer(activePopup.popup)) { activePopup = null; return; }
    if (!markers.has(activePopup.id) && !TASTY_ID.has(activePopup.id)) {
      map.closePopup(activePopup.popup);
      activePopup = null;
    }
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
    // 지도 상단 고정 위치 계산용 = 시기 배지 + 모드 바 + 필터 영역 높이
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
  const marketIcon = () => L.divIcon({
    className: 'pin pin--market', html: '<i></i>', iconSize: [16, 16], iconAnchor: [8, 8], popupAnchor: [0, -8]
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
  const marketMatch = (mk, T) => textMatch(mk, T, [
    ['전통시장', 60], [mk.note, 30]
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
  const storeCatOk = (s) => S.cat === 'all' || s.induty === S.cat || s.cat === S.cat || (s.tags || []).includes(S.cat);
  const familyCatOk = (f) => S.cat === 'all'
    || (S.cat === '키즈' ? (f.tags || []).includes('키즈') : f.cat === S.cat);

  function sortByNearOrName(arr, key = 'name') {
    if (S.near && S.pos) return arr.slice().sort((a, b) => distTo(a) - distTo(b));
    return arr.slice().sort((a, b) => String(a[key]).localeCompare(String(b[key]), 'ko'));
  }

  const showStores = () => S.benefit === 'all' || S.benefit === 'chakhan';
  const showZones = () => S.benefit === 'all' || S.benefit === 'onnuri';
  const showFamily = () => S.benefit === 'all' || S.benefit === 'family';
  const showMarket = () => S.benefit === 'all' || S.benefit === 'market';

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

    // 온누리 가맹 전통시장 (시장·상점가 6곳) — 구역 정보와 연결해 보여 줍니다.
    const market = MARKETS
      .filter(() => showMarket())
      .map(mk => ({ mk, z: ZONE_BY_ID.get(mk.zoneId) }))
      .filter(o => o.z && (S.city === 'all' || o.z.city === S.city))
      .map(o => Object.assign(o, { m: searching ? marketMatch(o.mk, T) : { hits: 0, score: 0 } }))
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

    for (const group of [stores, zones, family]) {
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

    market.sort((a, b) => (searching ? (b.m.hits - a.m.hits || b.m.score - a.m.score) : 0)
      || a.mk.name.localeCompare(b.mk.name, 'ko'));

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

    return { T, searching, stores, zones, family, market, telHits, shopHits, pins, mapZones: [...zoneMap.values()] };
  }

  // ── 렌더 ───────────────────────────────────────────────
  function render() {
    if (S.mode !== 'money') return;
    const R = compute();
    renderList(R);
    renderMarkers(R);
    renderChipCounts();
    renderNotice();
  }

  function renderNotice() {
    const map = {
      all: '<b>최대 11%</b>는 천안사랑카드(11%)·아산페이(10%, 1월 +1% 캐시백) 가맹 등록 업소만 · <b>온누리</b> 점포는 건물 위치 · 주소 미확인 점포는 구역 핀 + 반경 200m · <b>다자녀·임산부</b>는 방문 전 확인',
      chakhan: '<b>최대 11%</b>는 천안사랑카드(11%)·아산페이(10% + 1월 한 달 1% 캐시백) 가맹 등록 업소만 받습니다(조건부). 착한가격업소 추가 5% 캐시백은 2026.12.31까지로, 2027년 연장 여부는 미확인입니다.',
      onnuri: '<b>온누리</b> 점포는 건물 단위 핀 · 주소를 확인하지 못한 점포는 구역 핀(반경 200m 원)으로 안내합니다. 2027.01.01부터 디지털 온누리상품권은 <b>구매 할인 5% + 사용처별 자동 환급</b>(전통시장 +5% → 합산 10% · 비수도권 골목상권 +3% → 8% · 수도권 골목상권 +2% → 7%)입니다. 설·추석에는 전통시장 환급률이 10%로 올라 최대 15%, 지류는 환급 대상이 아닙니다.',
      telecom: '<b>등급별 할인율·조건</b>은 2026-12-03 공식 멤버십 페이지 기준입니다. 결제 전 앱에서 내 등급 기준을 확인하세요.',
      family: '<b>다자녀·임산부</b> 할인은 대부분 증빙서류(주민등록등본·가족관계증명서·산모수첩)가 필요합니다.',
      market: '<b>온누리 가맹 전통시장</b>입니다. 시장 안 모든 점포가 가맹점은 아니며, 2027년 디지털 온누리상품권은 구매 할인 5% + 전통시장 환급 5%(합산 10%, 설·추석 최대 15%)입니다. 지류 사용 여부는 점포에서 확인하세요.'
    };
    $('#notice').innerHTML = map[S.benefit] || '';
    const hint = {
      telecom: '통신사 혜택은 전국 브랜드라 지도에 찍지 않습니다',
      onnuri: '주황 점 = 점포 위치 · 주황 원 = 주소 미확인 구역(반경 200m)',
      family: '분홍 핀 = 다자녀·임산부 우대 시설',
      market: '갈색 핀 = 온누리 가맹 전통시장'
    }[S.benefit];
    if (hint) {
      const h = $('#mapHint');
      if (h) { h.textContent = hint; h.classList.remove('is-hidden'); }
    }
  }

  function renderChipCounts() {
    ['nChakhan', 'nOnnuri', 'nTelecom', 'nFamily', 'nMarket']
      .forEach(id => { const node = $('#' + id); if (node) node.textContent = ''; });
  }

  // ── 카드 ───────────────────────────────────────────────
  function storeCard(s) {
    const d = distTo(s);
    const both = !!s.onnuri;
    const badges = [];
    badges.push(`<span class="badge ${both ? 'badge--both' : 'badge--chakhan'}" title="${esc(s.pay)} 가맹 등록 업소만 최대 ${CHAKHAN_RATE}% (조건부)">${both ? '중복 · ' : ''}착한가격 · 조건부 최대 ${CHAKHAN_RATE}%</span>`);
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
        <a class="act act--nav" href="${naverUrl(s.name, s.addr, s.lat, s.lng, null, `${s.district || ''} ${s.dong || ''}`)}" target="_blank" rel="noopener">네이버 지도</a>
        <a class="act act--kakao" href="${kakaoUrl(s.name, s.lat, s.lng, s.addr)}" target="_blank" rel="noopener">카카오 지도</a>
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
          ${z.nk ? '<span class="badge badge--digital">키즈 점포 포함</span>' : ''}
          ${z.nf ? '<span class="badge badge--digital">주유소 점포 포함</span>' : ''}
        </div>
        <p class="c-sub">${esc(zArea(z))} · ${esc(z.cat)}</p>
        <p class="c-meta"><span>${esc(z.addr)}</span>${d != null ? `<span class="c-dist">${fmtDist(d)}</span>` : ''}</p>
        <div class="c-price c-price--text">온누리 구역<small>점포 목록 확인</small></div>
      </div>
      <p class="warn">${z.pu ? '일부 점포의 개별 주소 미확인 · 상권 중심 반경 200m 범위' : '모든 점포 위치 확인됨'} · 구역 안 모든 점포가 가맹점은 아닙니다</p>
      <div class="card-acts">
        <button class="act" data-zone="${z.id}">${open ? '접기' : '점포 목록'}</button>
        <a class="act act--nav" href="${naverUrl(z.name, z.addr, z.lat, z.lng, null, `${z.gu || ''} ${z.dong || ''}`)}" target="_blank" rel="noopener">네이버 지도</a>
        <a class="act act--kakao" href="${kakaoUrl(z.name, z.lat, z.lng, z.addr)}" target="_blank" rel="noopener">카카오 지도</a>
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
        <a class="act act--nav" href="${naverUrl(f.name, f.addr, f.lat, f.lng, null, f.area || '')}" target="_blank" rel="noopener">네이버 지도</a>
        <a class="act act--kakao" href="${kakaoUrl(f.name, f.lat, f.lng, f.addr)}" target="_blank" rel="noopener">카카오 지도</a>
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

  function marketCard(m, zone) {
    const z = zone || ZONES.find(x => x.id === m.zoneId);
    if (!z) return '';
    return `
    <article class="card card--zone card--market" data-id="${z.id}" data-kind="market">
      <div class="card-main" role="button" tabindex="0" data-zone="${z.id}">
        <div class="c-top">
          <h3 class="c-name">${esc(m.name)}</h3>
          <span class="badge badge--onnuri">온누리 ${ONNURI_MARKET_TOTAL}%</span>
          <span class="badge badge--paper">${esc(z.cat)}</span>
        </div>
        <p class="c-sub">${esc(zArea(z))} · ${esc(m.note)}</p>
        <p class="c-meta"><span>${esc(z.addr)}</span></p>
        <div class="c-price c-price--text">전통시장<small>구역 내 점포 목록</small></div>
      </div>
      <p class="warn">농할·수산대전 환급 행사는 2026-12-02·11-29 종료 · 2027년 온누리 디지털은 구매 5% + 전통시장 환급 5%(합산 10%)</p>
      <div class="card-acts">
        <button class="act" data-zone="${z.id}">점포 목록</button>
        <a class="act act--nav" href="${naverUrl(z.name, z.addr, z.lat, z.lng, null, `${z.gu || ''} ${z.dong || ''}`)}" target="_blank" rel="noopener">네이버 지도</a>
      </div>
    </article>`;
  }

  function zoneBody(z, f) {
    return `
    <div class="zone-body">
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
      + (restN > 0 ? `<button class="shop-more" data-zmore="${z.id}">더 보기</button>` : '');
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
          <span class="sg-meta">${esc(zArea(g.z))}</span>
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
      html += `<div class="sec"><h2>${esc(car.name)} · ${esc(car.program)}</h2></div>`;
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
      html += `<div class="sec"><h2>다자녀·임산부 공공시설</h2></div>`;
      html += R.family.map(o => familyCard(o.s)).join('') || emptyBox('조건에 맞는 시설이 없습니다.');
      html += `<div class="sec"><h2>제도·카드 안내</h2></div>`;
      html += `<p class="info-note">${esc(DATA.familyInfo.note)}</p>`;
      html += DATA.familyInfo.programs.map(infoCard).join('');
      el.innerHTML = html;
      return;
    }

    if (S.benefit === 'market') {
      html += `<div class="sec"><h2>온누리 가맹 전통시장</h2></div>`;
      html += `<p class="info-note">${esc(DATA.marketNotice.text)}</p>`;
      html += R.market.map(o => marketCard(o.mk, o.z)).join('') || emptyBox('조건에 맞는 전통시장이 없습니다.');
      el.innerHTML = html;
      return;
    }

    // all / chakhan / onnuri
    const shopMode = R.searching || isTagCat(S.cat);
    const limited = shopMode;
    const listPins = shopMode || S.benefit === 'onnuri';

    if (R.searching || (S.benefit === 'onnuri' && !R.searching)) {
      const parts = [];
      if (R.stores.length && R.searching) parts.push(`<button type="button" data-jump="sec-stores">착한가격</button>`);
      if (R.pins.length) parts.push(`<button type="button" data-jump="sec-pins">온누리 점포</button>`);
      if (R.shopHits.length) parts.push(`<button type="button" data-jump="sec-shops">구역 단위</button>`);
      if (R.zones.length) parts.push(`<button type="button" data-jump="sec-zones">구역</button>`);
      if (R.family.length && R.searching) parts.push(`<button type="button" data-jump="sec-family">다자녀</button>`);
      if (R.market.length && R.searching) parts.push(`<button type="button" data-jump="sec-market">전통시장</button>`);
      if (parts.length > 1) html += `<div class="jump jump--sections">${parts.join('')}</div>`;
    }

    if (showStores() && R.stores.length) {
      const title = R.searching ? '착한가격업소 검색 결과' : (isTagCat(S.cat) ? `착한가격업소 · ${S.cat}` : '착한가격업소');
      html += `<div class="sec" id="sec-stores"><h2>${esc(title)}</h2></div>`;
      const shown = limited ? R.stores.slice(0, S.storeLimit) : R.stores;
      html += shown.map(o => storeCard(o.s)).join('');
      const rest = R.stores.length - shown.length;
      if (rest > 0) html += `<button class="more" data-more-store>더 보기</button>`;
    }

    if (listPins && R.pins.length) {
      const title = isTagCat(S.cat) && !R.searching ? `온누리 점포 · ${S.cat}` : '온누리 점포 · 개별 위치 확인';
      html += `<div class="sec" id="sec-pins"><h2>${esc(title)}</h2></div>`;
      html += `<p class="info-note">도로명주소·건물 좌표가 확인된 점포입니다. 이름을 누르면 지도에서 정확한 위치로 이동합니다.</p>`;
      const shown = R.pins.slice(0, S.shopLimit);
      html += pinRows(shown);
      const rest = R.pins.length - shown.length;
      if (rest > 0) html += `<button class="more" data-more-pin>더 보기</button>`;
    }

    if (shopMode && R.shopHits.length) {
      const title = isTagCat(S.cat) && !R.searching ? `구역 단위 점포 · ${S.cat}` : '온누리 점포 · 구역 단위 (주소 미확인)';
      html += `<div class="sec" id="sec-shops"><h2>${esc(title)}</h2></div>`;
      html += `<p class="info-note">개별 주소를 확인하지 못한 점포입니다. 구역 이름을 눌러 지도에서 <b>반경 200m 원</b>을 확인하세요.</p>`;
      const shown = R.shopHits.slice(0, S.shopLimit);
      html += shopGroups(shown);
      const rest = R.shopHits.length - shown.length;
      if (rest > 0) html += `<button class="more" data-more-shop>더 보기</button>`;
    }

    if (showZones() && R.zones.length) {
      const title = R.searching ? '온누리 구역' : '온누리상품권 구역';
      html += `<div class="sec" id="sec-zones"><h2>${esc(title)}</h2></div>`;
      html += R.zones.map(o => zoneCard(o.z)).join('');
    }

    if (showFamily() && R.family.length) {
      const title = R.searching ? '다자녀·임산부 검색 결과' : '다자녀·임산부 우대';
      html += `<div class="sec" id="sec-family"><h2>${esc(title)}</h2></div>`;
      const shown = limited ? R.family.slice(0, S.famLimit) : R.family;
      html += shown.map(o => familyCard(o.s)).join('');
      const rest = R.family.length - shown.length;
      if (rest > 0) html += `<button class="more" data-more-family>더 보기</button>`;
    }

    if (showMarket() && R.market.length) {
      const title = R.searching ? '전통시장 검색 결과' : '온누리 가맹 전통시장';
      html += `<div class="sec" id="sec-market"><h2>${esc(title)}</h2></div>`;
      html += R.market.map(o => marketCard(o.mk, o.z)).join('');
    }

    if (!html) {
      let msg = `<b>조건에 맞는 곳이 없습니다.</b><br>검색어를 줄이거나 필터를 ‘전체’로 바꿔 보세요.`;
      if (isTagCat(S.cat)) {
        msg = `<b>착한가격업소에는 ${esc(S.cat)} 업종이 없습니다.</b><br>`
          + `온누리 가맹점 명단 기준 분류된 점포가 있습니다. `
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
    marketLayer.clearLayers();
    markers.clear();

    R.mapZones.forEach(z => {
      const m = L.marker([z.lat, z.lng], { icon: zoneIcon(z), title: z.name, pane: 'zonePane' });
      bindPinPopup(m, zonePopup(z));
      m.__id = z.id;
      m.on && m.on('click', () => showZoneCircle(z));
      m.addTo(zoneLayer);
      markers.set(z.id, m);
    });

    R.pins.forEach(o => {
      const p = o.p;
      const m = L.marker([p.lat, p.lng], { icon: onnuriIcon(), title: p.name, pane: 'onnuriPane' });
      bindPinPopup(m, pinPopup(p));
      m.__id = p.id;
      m.addTo(onnuriLayer);
      markers.set(p.id, m);
    });

    R.stores.forEach(o => {
      const s = o.s;
      const m = L.marker([s.lat, s.lng], { icon: storeIcon(s), title: s.name });
      bindPinPopup(m, storePopup(s));
      m.__id = s.id;
      m.addTo(storeLayer);
      markers.set(s.id, m);
    });

    R.family.forEach(o => {
      const f = o.s;
      const m = L.marker([f.lat, f.lng], { icon: familyIcon(), title: f.name, pane: 'familyPane' });
      bindPinPopup(m, familyPopup(f));
      m.__id = f.id;
      m.addTo(familyLayer);
      markers.set(f.id, m);
    });

    // 전통시장 핀은 전통시장 탭에서만 (전체 보기에서는 온누리 구역 핀과 겹치지 않게)
    if (S.benefit === 'market') {
      R.market.forEach(o => {
        const z = o.z;
        const pm = L.marker([z.lat, z.lng], { icon: marketIcon(), title: o.mk.name, pane: 'marketPane' });
        bindPinPopup(pm, zonePopup(z));
        pm.__id = z.id;
        pm.on && pm.on('click', () => showZoneCircle(z));
        pm.addTo(marketLayer);
        markers.set(z.id, pm);
      });
    }

    if (!didFit) {
      fitAll({
        stores: R.stores.map(o => o.s),
        zones: R.mapZones,
        family: R.family.map(o => o.s),
        market: R.market.map(o => o.z)
      });
      didFit = true;
    }
    prunePopup();
  }

  function fitAll({ stores = [], zones = [], family = [], market = [] }) {
    const pts = [...stores, ...zones, ...family, ...market].map(o => [o.lat, o.lng]);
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
    const hasMenu = s.menu && s.menu !== '—' && s.menu !== '미제공';
    const hasHours = s.hours && !s.hours.includes('미제공');
    return `
    <div class="pop">
      <h3>${esc(s.name)}</h3>
      <div class="p-badges">
        <span class="badge ${s.onnuri ? 'badge--both' : 'badge--chakhan'}">착한가격 · 조건부 최대 ${CHAKHAN_RATE}%</span>
        ${s.onnuri ? '<span class="badge badge--onnuri">온누리 가맹</span>' : ''}
      </div>
      <p class="p-sub">${esc(s.induty.replace(/_/g, ' '))} · ${esc(sArea(s))}</p>
      ${hasMenu ? `<div class="p-row"><span>대표메뉴</span><b>${esc(s.menu)}${s.price != null ? ' ' + won(s.price) : ''}</b></div>` : ''}
      ${tel ? `<div class="p-row"><span>전화</span><b><a href="${tel}">${esc(s.tel)}</a></b></div>` : ''}
      <div class="p-row"><span>주소</span><b>${esc(s.addr)}</b></div>
      ${hasHours ? `<div class="p-row"><span>영업시간</span><b>${esc(s.hours)}</b></div>` : ''}
      <div class="p-row"><span>결제</span><b>${esc(s.pay)}</b></div>
      ${s.onnuri ? '<p class="p-warn">온누리 명단에 같은 이름이 있는 곳입니다(구역 단위 표시)</p>' : ''}
      <div class="p-acts">
        <a class="act act--nav" href="${naverUrl(s.name, s.addr, s.lat, s.lng, null, `${s.district || ''} ${s.dong || ''}`)}" target="_blank" rel="noopener">네이버</a>
        <a class="act act--kakao" href="${kakaoUrl(s.name, s.lat, s.lng, s.addr)}" target="_blank" rel="noopener">카카오 지도</a>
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
        ${z.nk ? '<span class="badge badge--digital">키즈 점포 포함</span>' : ''}
        ${z.nf ? '<span class="badge badge--digital">주유소 점포 포함</span>' : ''}
      </div>
      <p class="p-sub">${esc(zArea(z))} · ${esc(z.cat)} · ${esc(z.addr)}</p>
      <div class="p-row"><span>점포 위치</span><b>개별 위치·구역 안내</b></div>
      <p class="p-warn">${z.pu ? '일부 점포의 개별 주소 미확인 · 상권 중심 반경 200m 범위' : '모든 점포 위치 확인됨'} · 구역 안 모든 점포가 가맹점은 아닙니다</p>
      <div class="p-acts">
        <button class="act" data-open-zone="${z.id}">점포 목록 보기</button>
        <a class="act act--nav" href="${naverUrl(z.name, z.addr, z.lat, z.lng, null, `${z.gu || ''} ${z.dong || ''}`)}" target="_blank" rel="noopener">네이버</a>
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
        <span class="badge badge--onnuri">온누리 ${ONNURI_RATE}%+환급</span>
        <span class="badge ${p.digital ? 'badge--digital' : 'badge--paper'}">${p.digital ? '디지털(앱)' : '지류만'}</span>
        ${p.item ? `<span class="badge badge--paper">${esc(p.item)}</span>` : ''}
      </div>
      <div class="p-row"><span>소속 상점가</span><b>${esc(z ? z.name : '')}</b></div>
      <div class="p-row"><span>${p.kind === 'jibun' ? '지번주소' : '도로명주소'}</span><b>${esc(p.addr || '확인 안 됨')}</b></div>
      <div class="p-row"><span>출처</span><b>${esc(srcName)}</b></div>
      <p class="p-warn">건물 좌표로 표시합니다. 가맹 여부·영업은 결제 전 확인하세요.</p>
      <div class="p-acts">
        <a class="act act--nav" href="${naverUrl(p.name, p.addr, p.lat, p.lng, null, p.zone ? `${p.zone.gu || ''} ${p.zone.dong || ''}` : '')}" target="_blank" rel="noopener">네이버</a>
        <a class="act act--kakao" href="${kakaoUrl(p.name, p.lat, p.lng, p.addr)}" target="_blank" rel="noopener">카카오 지도</a>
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
        <a class="act act--nav" href="${naverUrl(f.name, f.addr, f.lat, f.lng, null, f.area || '')}" target="_blank" rel="noopener">네이버</a>
        <a class="act act--kakao" href="${kakaoUrl(f.name, f.lat, f.lng, f.addr)}" target="_blank" rel="noopener">카카오</a>
      </div>
    </div>`;
  }


  // ── 외부 지도 링크 ─────────────────────────────────────
  // 네이버 지도는 바로 길찾기(/p/directions/) 대신 장소 정보가 뜨는 검색(/p/search/)으로 연다.
  // 가게명 + 풀 도로명주소(번지·층·호)로 검색하면 표기가 조금만 달라도 "검색 결과가 없습니다"가 떠서
  // 가게명 + 시(천안/아산) + 읍·면·동(없으면 구)까지만 짧게 붙인다. 카카오는 좌표 핀 보기(link/map)를 쓴다.
  function hasValidCoords(lat, lng) {
    if (lat === null || lat === undefined || lat === '' || lng === null || lng === undefined || lng === '') return false;
    const y = Number(lat), x = Number(lng);
    return Number.isFinite(y) && Number.isFinite(x) && y >= 33 && y <= 39 && x >= 124 && x <= 132;
  }
  function buildNaverSearchQuery(name, addr, extra) {
    const clean = (v) => String(v == null ? '' : v).replace(/\s+/g, ' ').trim();
    const nm = clean(name);
    const addrText = clean(addr);
    const extraText = clean(extra);
    const all = [addrText, extraText].filter(Boolean).join(' ');
    const cityMatch = all.match(/(천안|아산)시/) || all.match(/(천안|아산)/);
    const city = cityMatch ? cityMatch[1] : '';
    const dongFrom = (text) => {
      const re = /(?:^|[\s,(·])([가-힣]{1,4}\d{0,2}[가-힣]{0,2}(?:읍|면|동|리))(?=$|[\s,)·])/g;
      let m;
      while ((m = re.exec(text))) {
        if (!/(상가|시설|아파트|빌딩|근생|주차|호점|아울렛)/.test(m[1])) return m[1];
      }
      return '';
    };
    const dong = dongFrom(extraText) || dongFrom(addrText);
    const guMatch = all.match(/(서북구|동남구)/);
    const tokens = [nm];
    if (city) tokens.push(city);
    if (dong) tokens.push(dong);
    else if (guMatch) tokens.push(guMatch[1]);
    return tokens.filter(Boolean).join(' ');
  }
  function naverSearchUrl(name, addr, extra) {
    return 'https://map.naver.com/p/search/' + encodeURIComponent(buildNaverSearchQuery(name, addr, extra));
  }
  function naverUrl(name, addr, lat, lng, naverId, extra) {
    if (naverId) return 'https://map.naver.com/p/entry/place/' + encodeURIComponent(naverId);
    return naverSearchUrl(name, addr, extra);
  }
  function kakaoUrl(name, lat, lng, addr) {
    const safeName = String(name == null ? '' : name).replace(/,/g, ' ').trim();
    if (hasValidCoords(lat, lng)) return `https://map.kakao.com/link/map/${encodeURIComponent(safeName)},${lat},${lng}`;
    return 'https://map.kakao.com/link/search/' + encodeURIComponent(safeName + ' ' + (addr || ''));
  }

  // ── 상호작용 ───────────────────────────────────────────
  function focusOn(id) {
    const m = markers.get(id);
    if (!m) return;
    setActive(id);
    const zone = ZONE_BY_ID.get(id);
    if (zone) showZoneCircle(zone); else hideZoneCircle();
    const isSmall = FAMILY.some(f => f.id === id);
    const isStore = STORES.some(s => s.id === id);
    const isPin = PIN_BY_ID.has(id);
    const ll = m.getLatLng();
    const zoom = Math.max(map.getZoom(), (isStore || isPin) ? 18 : isSmall ? 17 : 16);
    map.flyTo(ll, zoom, { duration: .6 });

    // 정보창은 마커가 아니라 지도에 직접 띄운다(마커가 클러스터로 바뀌어도 창이 유지되도록)
    const open = () => showPinPopup(m);
    map.once('moveend', () => setTimeout(open, 120));
    setTimeout(() => { if (!activePopup || activePopup.id !== id) open(); }, 1100);

    if (window.innerWidth <= 900) {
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
    if (opening && (S.benefit === 'chakhan' || S.benefit === 'family' || S.benefit === 'market' || S.benefit === 'telecom')) {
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
    S.famLimit = LIST_PAGE;
  }

  function refit() {
    if (S.mode === 'tasty') { fitTasty(); return; }
    const R = compute();
    fitAll({
      stores: R.stores.map(o => o.s),
      zones: R.mapZones,
      family: R.family.map(o => o.s),
      market: R.market.map(o => o.z)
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
      if (isTagCat(S.cat) && (S.benefit === 'chakhan' || S.benefit === 'telecom' || S.benefit === 'market')) {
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

    $('#mapLocate').addEventListener('click', () => S.mode === 'tasty' ? tLocate() : locate());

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
    const btn = $('#mapLocate');
    if (S.near && S.pos) {
      S.near = false; btn.classList.remove('is-on');
      btn.textContent = '현재 내 위치'; btn.title = '현재 위치로 이동하고 거리순 정렬'; btn.setAttribute('aria-pressed', 'false');
      userLayer.clearLayers();
      render(); return;
    }
    if (!navigator.geolocation) { alert('이 브라우저에서는 위치를 쓸 수 없습니다.'); return; }
    btn.disabled = true;
    navigator.geolocation.getCurrentPosition(
      (p) => {
        S.pos = [p.coords.latitude, p.coords.longitude];
        S.near = true; btn.disabled = false; btn.classList.add('is-on');
        btn.textContent = '거리순 해제'; btn.title = '현재 위치와 거리순 정렬 해제'; btn.setAttribute('aria-pressed', 'true');
        userLayer.clearLayers();
        L.circle(S.pos, { radius: Math.min(p.coords.accuracy || 50, 300), color: '#2563eb', weight: 1, fillColor: '#2563eb', fillOpacity: .1 }).addTo(userLayer);
        L.marker(S.pos, { icon: L.divIcon({ className: 'pin pin--user', html: '', iconSize: [16, 16], iconAnchor: [8, 8] }), title: '내 위치' })
          .bindPopup('내 위치').addTo(userLayer);
        render();
        map.setView(S.pos, Math.max(map.getZoom(), 15));
      },
      () => {
        btn.disabled = false;
        alert('위치를 가져오지 못했습니다. 브라우저의 위치 권한을 허용해 주세요.');
      },
      { enableHighAccuracy: true, timeout: 8000, maximumAge: 60000 }
    );
  }

  // ── 초기화 ─────────────────────────────────────────────
  function renderStats() {
    $('#stats').innerHTML = `
      <span class="stat stat--chakhan">착한가격</span>
      <span class="stat stat--onnuri">온누리</span>
      <span class="stat stat--tel">통신사 혜택</span>
      <span class="stat stat--family">다자녀·임산부</span>`;
  }

  function renderNotes() {
    const m = DATA.meta;
    const src = m.sources.map(s => {
      const name = String(s.name || '').replace(/\s*\d[\d,]*\s*(?:곳|점포|개|건|구역|명)/g, '').trim();
      return `<li>${esc(name)} — 기준일 ${esc(s.asOf)} · <a href="${s.url}" target="_blank" rel="noopener">원문</a></li>`;
    }).join('');
    $('#notesBody').innerHTML = `
      <ul>
        <li><b>착한가격업소</b> — 행정안전부 공개 정보를 바탕으로 상호·업종·대표메뉴·가격·위치를 표시합니다. 가격과 영업 여부는 방문 전에 확인해 주세요.</li>
        <li><b>온누리</b> — 주소·건물 위치가 확인된 점포와 시장·상점가 구역 위치를 구분해 표시합니다. 구역 안 모든 점포가 가맹점은 아닙니다.</li>
        <li><b>통신사 혜택</b> — 브랜드·등급별 조건이 다르므로 결제 전 멤버십 앱에서 확인해 주세요.</li>
        <li><b>다자녀·임산부 혜택</b> — 증빙 조건이 있을 수 있으며, 방문 전 시설에 확인해 주세요.</li>
        <li>2027.01.01부터 디지털 온누리상품권은 구매 할인 ${ONNURI_RATE}% + 사용처별 자동 환급(전통시장 +5% → 합산 10% · 비수도권 골목상권 +3% → 8% · 수도권 골목상권 +2% → 7%)입니다. 설·추석에는 전통시장 최대 15%, 지류는 환급 대상이 아닙니다. 환급률과 한도는 바뀔 수 있습니다.</li>
        <li>영업시간은 공개 원자료에 없어 화면에 표시하지 않습니다.</li>
        <li>지역화폐 가맹 여부는 업소별로 다를 수 있으니 결제 전에 확인해 주세요.</li>
      </ul>
      <p style="margin:10px 0 0"><button type="button" class="open-src" data-open-src>데이터 기준 안내 보기</button></p>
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
    near: false, pos: null, limit: 60, active: null, reason: null,
    wband: 'all'   // 웨이팅맛집 선택 시 대기 팀 수 구간(all · 10 · 5-9 · 3-4)
  };
  const WBAND_LABEL = { all: '전체', '10': '대기 10팀 이상', '5-9': '5~9팀', '3-4': '3~4팀' };
  const PLATFORM_LABEL = { catchtable: '캐치테이블', tabling: '테이블링' };
  const wIsWait = (c) => c === 'waitlunch' || c === 'waitdinner';
  const wValue = (r, kind) => {
    const w = r.waiting;
    if (!w) return null;
    const v = kind === 'dinner' ? w.dinner_max : w.lunch_max;
    return (v === undefined) ? null : v;
  };
  const wKind = () => (TS.cert === 'waitdinner' ? 'dinner' : 'lunch');
  function wBandOk(r) {
    if (TS.wband === 'all') return true;
    const v = wValue(r, wKind());
    if (v == null) return false;
    if (TS.wband === '10') return v >= 10;
    if (TS.wband === '5-9') return v >= 5 && v <= 9;
    if (TS.wband === '3-4') return v >= 3 && v <= 4;
    return true;
  }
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
    chakhan: '착한가격업소 (지역화폐 가맹 시 최대 11%)',
    onnuri: `온누리상품권 가맹 (구매 ${ONNURI_RATE}% + 사용처별 환급)`,
    century: `백년가게 (온누리 가맹 시 구매 ${ONNURI_RATE}% + 환급)`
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
    if (c === 'waitlunch') return (wValue(r, 'lunch') ?? 0) >= 3;
    if (c === 'waitdinner') return (wValue(r, 'dinner') ?? 0) >= 3;
    if (c === 'matjip') return r.certs.includes('cheonan_matjip') || r.certs.includes('cheonan_bbangso');
    if (c === 'best') return r.certs.includes('asan_best');
    if (c === 'hyg') return r.certs.includes('mfds_grade') || r.certs.includes('mfds_ansim');
    if (c === 'blue') return r.certs.includes('blue_ribbon');
    if (c === 'century') return r.certs.includes('century');
    if (c === 'tv') return r.certs.includes('tv');
    if (c === 'disc') return (r.discount || []).length > 0;
    return true;
  }

  function foodCategory(r) {
    const text = `${r.name || ''} ${r.menu || ''}`.replace(/\s+/g, '');
    const has = (re) => re.test(text);
    if (r.cat === '카페·베이커리') return has(/베이커리|제과|빵|베이글|도넛|만주|떡집/) ? '베이커리' : '카페·디저트';
    if (r.cat === '주점·기타') return '주점·기타';
    if (has(/중국|중화|짜장|짬뽕|탕수육|마라|양꼬치|딤섬/)) return '중식';
    if (has(/초밥|스시|돈까스|돈가스|라멘|우동|일식|회전초밥/)) return '일식·초밥';
    if (has(/파스타|피자|스테이크|브런치|양식|햄버거|버거/)) return '양식·피자·파스타';
    if (has(/김밥|떡볶이|분식|튀김|라볶이|쫄면/)) return '분식·김밥';
    if (has(/치킨|족발|보쌈|찜닭|닭갈비|닭강정/)) return '치킨·족발';
    if (has(/국밥|순대|곰탕|설렁탕|갈비탕|해장국|순댓국/)) return '국밥·순대';
    if (has(/갈비|삼겹|고기|구이|오리|숯불|불고기|곱창/)) return '고기·구이';
    if (has(/백반|한정식|정식/)) return '백반·한정식';
    if (has(/찌개|전골|감자탕|부대찌개|샤브/)) return '찌개·전골';
    if (has(/칼국수|냉면|막국수|국수|우동|라멘|면요리/)) return '면·칼국수';
    if (has(/회|횟집|해물|아구|아귀|장어|쭈꾸미|주꾸미/)) return '해산물·회';
    if (r.cat === '한식') return '한식 기타';
    return '기타 식사';
  }

  const tDist = (r) => (TS.pos && r.lat) ? dist(TS.pos, [r.lat, r.lng]) : null;

  function computeTasty() {
    const T = tTokens();
    const waitingMode = wIsWait(TS.cert);
    let list = TASTY.filter(r => tCertOk(r, TS.cert));
    if (waitingMode) list = list.filter(wBandOk);
    if (TS.city !== 'all') list = list.filter(r => r.city === TS.city);
    if (TS.cat !== 'all') list = list.filter(r => foodCategory(r) === TS.cat);
    if (T.length) list = list.filter(r => tHits(r, T) > 0);

    const byName = (a, b) => a.name.localeCompare(b.name, 'ko');
    const st = (r) => (r.stars == null ? -1 : r.stars);
    const rv = (r) => Math.max(r.kakaoReviews || 0, r.starsCount || 0);
    const sorted = list.slice();
    if (waitingMode && TS.sort === 'cert') {
      const k = wKind();
      sorted.sort((a, b) => ((wValue(b, k) ?? -1) - (wValue(a, k) ?? -1)) || byName(a, b));
    } else if (T.length && TS.sort === 'cert') {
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
        title = (r.reason || []).map(displayReason).join(' · ');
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

  function displayReason(text) {
    let x = String(text || '');
    if (/^📺|TV·유튜브|유튜브/.test(x)) {
      return x.replace(/\s*\([^)]*\d{4}[-./]\d{1,2}(?:[-./]\d{1,2})?[^)]*\)/g, '')
        .replace(/\s*\d{4}[-./]\d{1,2}(?:[-./]\d{1,2})?/g, '').replace(/\s{2,}/g, ' ').trim();
    }
    if (/블루리본/.test(x)) {
      const y = (x.match(/블루리본[^0-9]{0,20}(20\d\d)/) || [])[1];
      return y ? `블루리본 ${y}` : '블루리본';
    }
    return x.replace(/(\d{4})[-./](\d{1,2})[-./]\d{1,2}/g, '$1.$2');
  }

  function tReason(r) {
    const lines = (r.reason || []).slice(0, 2).map(displayReason);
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
        + ` <a href="${naverUrl(r.name, r.addr, r.lat, r.lng, r.naverPlaceId, `${r.city || ''} ${r.gu || ''} ${r.dong || ''}`)}" target="_blank" rel="noopener">네이버에서 보기</a></p>`;
    }
    return `<p class="t-rate">${bits.join('<span class="muted">·</span>')}</p>`;
  }

  function wText(v) {
    if (v == null) return '대기 없음';
    return v === 0 ? '대기 없음' : `최대 ${v}팀`;
  }

  function tWaiting(r) {
    const w = r.waiting;
    if (!w) return '';
    const bits = [];
    if ((w.lunch_max ?? 0) >= 3) bits.push(`<span class="badge badge--wait">점심 최대 ${w.lunch_max}팀</span>`);
    if ((w.dinner_max ?? 0) >= 3) bits.push(`<span class="badge badge--wait badge--wait-d">저녁 최대 ${w.dinner_max}팀</span>`);
    if (!bits.length) return '';
    const pf = PLATFORM_LABEL[w.platform] || '웨이팅';
    const link = w.url
      ? `<a class="wait-go" href="${esc(w.url)}" target="_blank" rel="noopener">${esc(pf)}</a>`
      : `<span class="wait-go">${esc(pf)}</span>`;
    return `<p class="t-wait">${bits.join('')}<span class="wait-meta">${link} · 토·일 실측</span></p>`;
  }

  // 🔥 대표 메뉴 — 가게설명(리스트 카드)과 지도 말풍선에 같은 블록
  //   가게 카드: 기본 1~3위 노출(4위 이상이 있으면 ‘내용 늘리기 ▼/접기 ▲’ 토글)
  //   지도 말풍선: 기본 1위만 노출(2위 이상이 있으면 같은 토글로 5위까지 펼침, 1개인 매장은 토글 없음)
  function tPlusBlock(pp, cls, baseCount = 3) {
    if (!pp) return '';
    const ms = (pp.popularMenus || []).slice().sort((a, b) => (a.rank ?? 99) - (b.rank ?? 99));
    if (!ms.length) return '';
    const extra = ms.length > baseCount;
    const rows = ms.map((m, i) => `<li class="pp-item${i >= baseCount ? ' pp-item--extra' : ''}">`
      + `<span class="pp-r">${m.rank ?? i + 1}위</span>`
      + `<span class="pp-n">${esc(m.name)}</span>`
      + `</li>`).join('');
    return `<div class="pp-block ${cls}">
      <div class="pp-head">
        <span class="pp-title">대표 메뉴</span>
        ${extra ? `<button type="button" class="pp-toggle" data-pp-toggle aria-expanded="false" aria-label="대표 메뉴 더보기"><span class="pp-toggle-txt">내용 늘리기</span><span class="pp-caret" aria-hidden="true">▼</span></button>` : ''}
      </div>
      <ol class="pp-list">${rows}</ol>
    </div>`;
  }
  const tPlus = (r) => tPlusBlock(r.placePlus, 't-plus', 3);
  const tPlusPopup = (r) => tPlusBlock(r.placePlus, 'p-plus', 1);
  function togglePpBlock(btn) {
    const box = btn.closest('.pp-block');
    if (!box) return;
    const open = box.classList.toggle('is-open');
    btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    btn.setAttribute('aria-label', open ? '대표 메뉴 접기' : '대표 메뉴 더보기');
    const txt = btn.querySelector('.pp-toggle-txt');
    if (txt) txt.textContent = open ? '접기' : '내용 늘리기';
    const caret = btn.querySelector('.pp-caret');
    if (caret) caret.textContent = open ? '▲' : '▼';
  }
  function bindPpToggle() {
    // 말풍선은 Leaflet이 팝업 안 클릭의 전파를 막으므로(document까지 오지 않음) 캡처 단계에서 받는다.
    // 카드에서는 이 버튼 클릭이 가게 선택(tFocusOn)으로 번지지 않게 여기서 끊는다.
    document.addEventListener('click', (ev) => {
      const tg = ev.target.closest('[data-pp-toggle]');
      if (!tg) return;
      ev.preventDefault();
      ev.stopPropagation();
      togglePpBlock(tg);
    }, true);
    document.addEventListener('keydown', (ev) => {
      if (ev.key !== 'Enter' && ev.key !== ' ') return;
      const tg = ev.target.closest('[data-pp-toggle]');
      if (!tg) return;
      ev.preventDefault();
      ev.stopPropagation();
      togglePpBlock(tg);
    }, true);
  }

  function tDisc(r) {
    const ds = r.discount || [];
    if (!ds.length) {
      return '<p class="t-disc"><span class="badge badge--nodel">할인 연동 없음 (일반 맛집)</span></p>';
    }
    const label = {
      chakhan: '💸 착한가격 (최대 11%)',
      onnuri: `💸 온누리 (구매 ${ONNURI_RATE}% + 환급)`,
      century: `💸 백년가게 (온누리 구매 ${ONNURI_RATE}% + 환급)`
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
        ${tWaiting(r)}
        ${tPlus(r)}
        ${tMenu(r)}
        ${tReason(r)}
        ${tRate(r)}
        ${tDisc(r)}
      </div>
      <div class="card-acts">
        <a class="act act--nav" href="${naverUrl(r.name, r.addr, r.lat, r.lng, r.naverPlaceId, `${r.city || ''} ${r.gu || ''} ${r.dong || ''}`)}" target="_blank" rel="noopener">네이버 지도</a>
        <a class="act act--kakao" href="${kakaoUrl(r.name, r.lat, r.lng, r.addr)}" target="_blank" rel="noopener">카카오 지도</a>
        ${tel ? `<a class="act act--tel" href="${tel}" aria-label="전화">${telIcon}</a>` : ''}
      </div>
    </article>`;
  }

  function tPopup(r) {
    const tel = r.tel ? telHref(r.tel) : '';
    const area = [r.city === '아산시' ? '아산' : '천안', r.gu, r.dong].filter(Boolean).join(' ');
    const hasDiscount = (r.discount || []).length > 0;
    const hasStars = r.stars != null;
    const hasKakao = r.kakaoReviews != null;
    const hasReason = (r.reason || []).length > 0;
    const hasMenu = r.menu && r.menu !== '미제공' && r.menu !== '—';

    // 웨이팅 정보 (대기 있는 경우 최우선 배치)
    let waitHtml = '';
    if (r.waiting) {
      const w = r.waiting;
      const l = w.lunch_max;
      const d = w.dinner_max;
      const lStr = (l != null && l > 0) ? `최대 ${l}팀` : '대기 없음';
      const dStr = (d != null && d > 0) ? `최대 ${d}팀` : '대기 없음';
      const pf = PLATFORM_LABEL[w.platform] || '웨이팅';
      waitHtml = `
      <div class="p-row p-row--wait"><span>주말 저녁 대기</span><b>${dStr}</b></div>
      <div class="p-row p-row--wait"><span>주말 점심 대기</span><b>${lStr}</b></div>
      ${w.url ? `<div class="p-row"><span>웨이팅 링크</span><b><a href="${esc(w.url)}" target="_blank" rel="noopener">${esc(pf)}에서 보기 ↗</a></b></div>` : ''}`;
    }

    // 평점·리뷰 (데이터 있는 것만 간결하게)
    let rateHtml = '';
    if (hasStars && hasKakao) {
      rateHtml = `<div class="p-row"><span>평점·리뷰</span><b>★ ${r.stars.toFixed(1)} · 카카오 ${nf.format(r.kakaoReviews)}건</b></div>`;
    } else if (hasStars) {
      rateHtml = `<div class="p-row"><span>구글 평점</span><b>★ ${r.stars.toFixed(1)} (${nf.format(r.starsCount || 0)})</b></div>`;
    } else if (hasKakao) {
      rateHtml = `<div class="p-row"><span>카카오 리뷰</span><b>${nf.format(r.kakaoReviews)}건</b></div>`;
    }

    return `
    <div class="pop">
      <h3>${esc(r.name)}</h3>
      <div class="p-badges">${tBadges(r, 6)}</div>
      <p class="p-sub">${esc(r.cat)} · ${esc(area)}</p>
      ${waitHtml}
      ${tel ? `<div class="p-row"><span>전화</span><b><a href="${tel}">${esc(r.tel)}</a></b></div>` : ''}
      <div class="p-row"><span>주소</span><b>${esc(r.addr)}</b></div>
      ${hasMenu ? `<div class="p-row"><span>대표메뉴</span><b>${esc(r.menu)}</b></div>` : ''}
      ${rateHtml}
      ${tPlusPopup(r)}
      ${hasReason ? `<p class="p-warn p-warn--reason"><b>선정 배경</b><br>${r.reason.slice(0, 3).map(displayReason).map(esc).join('<br>')}</p>` : ''}
      ${hasDiscount ? `<p class="p-warn p-warn--ok">💸 우리동네 할인 지도 연동 · ${r.discount.map(x => esc(DISC_LABEL[x] || x)).join(' · ')}</p>` : ''}
      <div class="p-acts">
        <a class="act act--nav" href="${naverUrl(r.name, r.addr, r.lat, r.lng, r.naverPlaceId, `${r.city || ''} ${r.gu || ''} ${r.dong || ''}`)}" target="_blank" rel="noopener">네이버 지도</a>
        <a class="act act--kakao" href="${kakaoUrl(r.name, r.lat, r.lng, r.addr)}" target="_blank" rel="noopener">카카오 지도</a>
        ${tel ? `<a class="act act--tel" href="${tel}" aria-label="전화">${telIcon}</a>` : ''}
      </div>
    </div>`;
  }

  function tastyPinIcon(r, waitMode) {
    let cls = 't-pin--hyg';
    if (waitMode && r.waiting) cls = 't-pin--wait';
    else if (r.certs.includes('blue_ribbon') || r.certs.includes('century')) cls = 't-pin--blue';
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
      html += `<div class="tsec"><h2>${R.searching ? '검색 결과' : (wIsWait(TS.cert) ? (TS.cert === 'waitlunch' ? '웨이팅맛집(점심)' : '웨이팅맛집(저녁)') : '검증 맛집')}</h2>`
        + `<span class="cnt" aria-hidden="true"></span></div>`;
      html += shown.map(tCard).join('');
      if (R.list.length > shown.length) {
        html += `<button class="tmore" type="button" data-tmore>더 보기</button>`;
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
    const waitMode = wIsWait(TS.cert);
    R.list.forEach(r => {
      if (!r.lat) return;
      const m = L.marker([r.lat, r.lng], { icon: tastyPinIcon(r, waitMode), title: r.name });
      bindPinPopup(m, tPopup(r), { minWidth: 270 });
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
    prunePopup();
  }

  function renderTastyLine(R) {
    const waitingMode = wIsWait(TS.cert);
    let line = TS.q
      ? `🍴 ‘${esc(TS.q)}’ 검색`
      : '🍴 검증 맛집';
    if (waitingMode) {
      line = TS.cert === 'waitlunch' ? '🍴 웨이팅맛집(점심)' : '🍴 웨이팅맛집(저녁)';
      if (TS.wband !== 'all') line += ` · ${WBAND_LABEL[TS.wband]}`;
    } else if (TS.near && TS.pos) line += ' · 가까운 순';
    if (waitingMode && TS.near && TS.pos && TS.sort === 'near') line += ' · 가까운 순';
    $('#resultLine').innerHTML = line;
    const sub = $('#waitSub');
    if (sub) sub.hidden = !waitingMode;
    const srcNote = $('#tastySourceNote');
    if (srcNote) srcNote.hidden = !waitingMode;
    const notice = {
      all: `공식·공공 자료로 확인된 곳만 실었습니다. <b>선정 배경</b>은 원자료에 적힌 지정 사실만 표시합니다.`,
      matjip: '천안시가 공식 지정한 <b>「천안맛집」</b>입니다.',
      best: '아산시가 지정한 <b>모범음식점</b> 가운데 현재 영업 중·지정 유지 중인 곳입니다.',
      hyg: '식약처 <b>위생등급(매우우수·우수)</b>과 2026년 통합된 <b>식품안심업소</b> 지정 업소입니다.',
      blue: '<b>블루리본서베이: 전국의 맛집 2026</b> 수록 천안·아산 맛집과 <b>중기부 백년가게</b> 음식점입니다. 2025년 서부내륙권 선정 업소는 그 연도를 함께 표시합니다.',
      tv: '<b>TV·유튜브</b> 방송에서 소개된 천안·아산 맛집입니다. 프로그램·회차·방영 정보는 <b>선정 배경</b>에, 현재 영업 여부·주소·좌표는 지도에서 확인했습니다.',
      disc: '<b>우리동네 할인 지도</b>의 착한가격·온누리와 이름·좌표(120m 이내)로 맞은 곳, 백년가게 지정 음식점을 표시합니다.',
      waitlunch: '토·일 점심(12:30) 실측 기준 <b>3팀 이상</b> 대기 매장입니다. 방문 직전 플랫폼에서 실시간 대기를 확인하세요.',
      waitdinner: '토·일 저녁(18:30) 실측 기준 <b>3팀 이상</b> 대기 매장입니다. 방문 직전 플랫폼에서 실시간 대기를 확인하세요.'
    }[TS.cert] || '';
    $('#notice').innerHTML = notice;
    const h = $('#mapHint');
    if (h) {
      if (!R.list.length) { h.textContent = '핀을 누르면 상세 정보가 열립니다'; h.classList.remove('is-hidden'); }
    }
  }

  function renderTastyCounts() {
    ['tNAll', 'tNMatjip', 'tNBest', 'tNHyg', 'tNBlue', 'tNCentury', 'tNTv', 'tNDisc']
      .forEach(id => { const node = $('#' + id); if (node) node.textContent = ''; });
  }

  function renderTastyStats() {
    const c = tastyMeta.counts;
    $('#statsTasty').innerHTML = `
      <span class="stat stat--chakhan">검증 맛집</span>
      <span class="stat stat--family">공식 지정</span>
      <span class="stat stat--tel">위생 인증</span>
      <span class="stat stat--onnuri">할인 연동</span>`;
  }

  function renderTastyNotes() {
    const m = tastyMeta;
    const src = m.sources.map(s => {
      let name = String(s.name || '').replace(/\s*\d[\d,]*\s*(?:곳|점포|개|건|명)/g, '').trim();
      const tv = /tv|유튜브|방송|방영/i.test(name);
      const blue = /블루리본/i.test(name);
      if (blue) name = name.replace(/\s*서부내륙권/g, '').trim();
      if (tv) name = name.replace(/\s*\([^)]*\d{4}[-./]\d{1,2}(?:[-./]\d{1,2})?[^)]*\)/g, '')
        .replace(/\s*\d{4}[-./]\d{1,2}(?:[-./]\d{1,2})?/g, '').trim();
      const asOf = tv ? '' : (blue ? String(s.asOf || '').slice(0, 7).replace('-', '.') : String(s.asOf || '').replace(/(\d{4})[-./](\d{1,2})[-./]\d{1,2}/g, '$1.$2').replace(/(\d{4})-(\d{2})/g, '$1.$2'));
      return `<li>${esc(name)}${asOf ? ` — 기준 ${esc(asOf)}` : ''} · <a href="${s.url}" target="_blank" rel="noopener">원문</a></li>`;
    }).join('');
    $('#notesBody').innerHTML = `
      <ul>
        <li><b>천안·아산 공식 맛집</b> — 천안시 지정 맛집과 아산시 모범음식점 자료를 바탕으로 정리했습니다.</li>
        <li><b>TV·유튜브</b> — 방송·영상에서 소개된 곳이며, 방송 날짜는 화면에 표시하지 않습니다.</li>
        <li><b>블루리본 2026 · 백년가게</b> — 블루리본서베이 전국의 맛집 2026 수록분과 중기부 지정 자료를 표시합니다.</li>
        <li><b>모범음식점 · 위생우수</b> — 행안부·식약처 공개 자료를 바탕으로 정리했습니다.</li>
        <li><b>별점·리뷰</b> — 별점은 구글 지도, 리뷰 수는 카카오맵 자료이며, 값이 없는 곳은 별도로 안내합니다.</li>
        <li><b>웨이팅맛집</b> — 캐치테이블·테이블링 천안·아산 매장의 매주 토·일 점심(12:30)·저녁(18:30) 실측 기준 3팀 이상 대기 매장을 반영합니다.</li>
      </ul>
      <p style="margin:10px 0 0"><b>출처</b></p><ul>${src}</ul>`;
  }

  function setWBand(band) {
    TS.wband = band || 'all';
    $$('.wchip').forEach(x => {
      const on = x.dataset.wband === TS.wband;
      x.classList.toggle('is-on', on);
      x.setAttribute('aria-selected', on ? 'true' : 'false');
    });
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
    // 정보창은 마커가 아니라 지도에 직접 띄운다(마커가 클러스터로 바뀌어도 창이 유지되도록)
    const open = () => showPinPopup(m);
    map.once('moveend', () => setTimeout(open, 120));
    setTimeout(() => { if (!activePopup || activePopup.id !== id) open(); }, 1100);
    if (window.innerWidth <= 900) {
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
        TS.sort = 'near';
        const sortSelect = $('#tsort'); if (sortSelect) sortSelect.value = 'near';
        if (userLayer) {
          if (map && !map.hasLayer(userLayer)) map.addLayer(userLayer);
          userLayer.clearLayers();
          L.circle(TS.pos, { radius: Math.min(p.coords.accuracy || 50, 300), color: '#2563eb', weight: 1, fillColor: '#2563eb', fillOpacity: .1 }).addTo(userLayer);
          L.marker(TS.pos, { icon: L.divIcon({ className: 'pin pin--user', html: '', iconSize: [16, 16], iconAnchor: [8, 8] }), title: '내 위치' }).addTo(userLayer);
        }
        TS._fit = true;
        renderTasty();
        if (map) map.setView(TS.pos, Math.max(map.getZoom(), 15));
      },
      () => {
        alert('위치를 가져오지 못했습니다. 브라우저의 위치 권한을 허용해 주세요.');
        TS.sort = 'cert'; const s = $('#tsort'); if (s) s.value = 'cert';
      },
      { enableHighAccuracy: true, timeout: 8000, maximumAge: 60000 }
    );
  }

  function bindTasty() {
    bindPpToggle();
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
      // 웨이팅맛집을 벗어나면 대기 구간은 '전체'로 돌린다
      if (!wIsWait(TS.cert)) setWBand('all');
      TS.limit = 60; TS._fit = false;
      renderTasty();
      if (window.innerWidth <= 900) b.scrollIntoView({ behavior: 'smooth', inline: 'center', block: 'nearest' });
    }));
    $$('.wchip').forEach(b => b.addEventListener('click', () => {
      setWBand(b.dataset.wband);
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
    try {
      const ppRes = await fetch('data/tasty_place_plus_all.json', { cache: 'no-cache' });
      if (ppRes.ok) {
        const ppData = await ppRes.json();
        const ppMap = new Map((ppData.restaurants || []).filter(x => x.hasPlacePlus && x.placePlus).map(x => [x.id, x.placePlus]));
        const npMap = new Map((ppData.restaurants || []).filter(x => x.naverPlaceId).map(x => [x.id, x.naverPlaceId]));
        TASTY.forEach(x => {
          if (ppMap.has(x.id)) x.placePlus = ppMap.get(x.id);
          if (npMap.has(x.id)) x.naverPlaceId = npMap.get(x.id);
        });
      }
    } catch (e) { /* 데이터가 없으면 기존 화면 그대로 표시 */ }
    tastyMeta = d.meta;
    tastyReady = true;
    renderTastyStats();
    renderTastyNotes();
    renderTastyCounts();
    const row = $('#srcTastyRow');
    if (row) row.textContent = '천안·아산맛집 · TV·유튜브 · 블루리본 2026 · 백년가게 · 모범음식점 · 위생우수 · 웨이팅 실측';
  }

  function setMode(mode) {
    if (S.mode === mode) return;
    S.mode = mode;
    const tasty = mode === 'tasty';
    const mapLocate = $('#mapLocate');
    if (mapLocate) {
      const active = !tasty && S.near && !!S.pos;
      mapLocate.classList.toggle('is-on', active);
      mapLocate.textContent = active ? '거리순 해제' : '현재 내 위치';
      mapLocate.title = active ? '현재 위치와 거리순 정렬 해제' : '현재 내 위치';
      mapLocate.setAttribute('aria-pressed', String(active));
    }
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
    $('#tastyListTools').hidden = !tasty;
    $('#resultLine').hidden = !tasty;   // 할인 탭 결과줄은 위 혜택 칩과 겹쳐 숨김(맛집 탭은 사용)
    $('#mapLegend').hidden = tasty;
    $('#mapLegendTasty').hidden = !tasty;
    document.body.classList.remove('is-list');
    hideZoneCircle();

    const moneyLayers = [storeLayer, zoneLayer, onnuriLayer, familyLayer, marketLayer, userLayer];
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

  // 탭 클릭으로 모드를 바꾸면 주소창도 함께 맞춘다(새로고침·공유 시 맛집 유지).
  function syncModeUrl(mode) {
    try {
      const url = new URL(location.href);
      if (mode === 'tasty') url.searchParams.set('mode', 'tasty');
      else url.searchParams.delete('mode');
      if (url.hash === '#tasty' || url.hash === '#money') url.hash = '';
      history.replaceState(null, '', url.pathname + url.search + url.hash);
    } catch (e) { /* 주소 갱신이 막혀도 모드 전환은 유지 */ }
  }

  function initModes() {
    $$('.mode').forEach(b => {
      if (!b.dataset.mode) return;   // 링크 탭은 눌리면 그냥 이동
      b.addEventListener('click', () => {
        setMode(b.dataset.mode);
        syncModeUrl(b.dataset.mode);
      });
    });
    bindTasty();
    const fromUrl = modeFromUrl();
    if (fromUrl) setMode(fromUrl);
    else $('#resultLine').hidden = true;   // 할인 탭 첫 화면: 결과줄 숨김
  }

  document.addEventListener('DOMContentLoaded', init);
})();
