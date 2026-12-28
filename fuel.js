/* 천안·아산 주유소 최저가 지도 (v1.1) — 오피넷 주유소 가격 + 한국환경공단(KECO) 전기차충전소
   · 지역 4칸 세그먼트(전체 · 천안 서북 · 천안 동남 · 아산) + 검색 + 유종(휘발유·경유·전기차충전)
   · 휘발유·경유: 유종 기준 최저가 TOP 5를 목록 배지와 지도 핀(진한 오커/골드 #B86B1A)으로 강조
     (전체 보기는 서북구·동남구·아산시를 각각 따로 정렬해 지역마다 1~5위 · 총 15곳)
   · 전기차충전: 조건 칩이 급속·완속으로 바뀌고, 충전소별 이용가능 충전기 대수·급속 보유로 목록·핀을 표시
     (data/ev_chargers.json 은 전기차충전을 처음 고를 때 한 번만 불러온다) */
const DATA_URL = 'data/fuel.json?v=20261216-1';
const EV_DATA_URL = 'data/ev_chargers.json?v=20261217-3';
const STYLE_URL = 'map-style-warm-sage.json?v=20261204-4';
const FUELS = { gasoline: { label: '휘발유' }, diesel: { label: '경유' } };
const ALL_FUELS = [['gasoline', '휘발유'], ['diesel', '경유'], ['premium', '고급휘발유'], ['kerosene', '실내등유']];
const REGION_LABEL = { all: '천안·아산 전체', '서북구': '천안 서북구', '동남구': '천안 동남구', '아산시': '아산' };
const CONDITION_LABEL = { self: '셀프', open24: '24시간' };
const EV_CONDITION_LABEL = { fast: '급속', slow: '완속' };
const TOP_N = 5;
const TOP_REGIONS = ['서북구', '동남구', '아산시'];
const REGION_SHORT = { '서북구': '서북', '동남구': '동남', '아산시': '아산' };
const NUMBER = new Intl.NumberFormat('ko-KR');
const EV_SOURCE_URL = 'https://www.ev.or.kr/';
const EV_EMPTY_HTML = '<div class="detail-top"><div><div class="detail-kicker">EV INFO</div><h2>충전소 상세 정보</h2></div><span class="type-badge">충전소 선택 전</span></div><p class="detail-empty"><b>지도 핀이나 목록에서 충전소를 선택해 보세요.</b><br>한국환경공단에 등록된 천안·아산 ‘이용가능’ 충전소 중 아파트·사옥·학교·오피스텔처럼 외부인이 상시 쓰기 어려운 곳은 뺐습니다.</p>';
const FUEL_EMPTY_HTML = '<div class="detail-top"><div><div class="detail-kicker">FUEL INFO</div><h2>주유소 상세 정보</h2></div><span class="type-badge">주유소 선택 전</span></div><p class="detail-empty"><b>지도 핀이나 목록에서 주유소를 선택해 보세요.</b><br>오피넷에 신고된 가격과 주유소 정보만 표시합니다.</p>';
const state = {
  rows: [], meta: null, region: 'all', fuel: 'gasoline', conditions: new Set(), search: '',
  mode: 'fuel', fuelRows: [], fuelMeta: null, evRows: [], evMeta: null, evConditions: new Set(),
  evPromise: null, evError: '',
  selectedId: null, markers: new Map(), topMarkers: new Map(), cluster: null, topLayer: null,
  map: null, userLayer: null, origin: null, lastPinTapAt: 0, ranks: new Map(), topIds: new Set(), fitOnFilter: false, popup: null,
};
const $ = (selector) => document.querySelector(selector);
const isEv = () => state.mode === 'ev';

function escapeHtml(value) { return String(value ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]); }
function hasCoordinates(row) { return Number.isFinite(row?.lat) && Number.isFinite(row?.lng) && row.lat >= 33 && row.lat <= 39 && row.lng >= 124 && row.lng <= 132; }
function priceOf(row, fuel) { const v = row?.prices?.[fuel]; return Number.isFinite(v) && v > 0 ? v : null; }
function regionKey(row) { return row?.district || row?.region || ''; }
function regionLabel(row) { const key = regionKey(row); return key === '아산시' ? '아산시' : [row.city, key].filter(Boolean).join(' '); }
function telHref(phone) { return `tel:${String(phone || '').replace(/[^\d+]/g, '')}`; }
// 네이버 지도는 바로 길찾기(/p/directions/) 대신 장소 정보가 뜨는 검색(/p/search/)으로 연다.
// 가게명 + 풀 도로명주소(번지·층·호)로 검색하면 표기가 조금만 달라도 "검색 결과가 없습니다"가 떠서
// 가게명 + 시(천안/아산) + 읍·면·동(없으면 구)까지만 짧게 붙인다. 카카오는 좌표 핀 보기(link/map)를 쓴다.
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
  return `https://map.naver.com/p/search/${encodeURIComponent(buildNaverSearchQuery(name, addr, extra))}`;
}
function mapLinks(row) {
  const name = row.name || '';
  const addr = row.address || '';
  const region = `${row.city || ''} ${row.district || row.region || ''}`;
  const query = encodeURIComponent(buildNaverSearchQuery(name, addr, region));
  const safeName = String(name).replace(/,/g, ' ').trim();
  const coords = hasCoordinates(row);
  return {
    naver: naverSearchUrl(name, addr, region),
    kakao: coords ? `https://map.kakao.com/link/map/${encodeURIComponent(safeName)},${row.lat},${row.lng}` : `https://map.kakao.com/link/search/${query}`,
  };
}
function parseTime(value) {
  const m = String(value || '').match(/^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})/);
  return m ? { y: m[1], mo: m[2], d: m[3], h: m[4], mi: m[5] } : null;
}
function fmtShort(value) { const t = parseTime(value); return t ? `${Number(t.mo)}.${Number(t.d)} ${t.h}:${t.mi}` : ''; }
function fmtFull(value) { const t = parseTime(value); return t ? `${t.y}.${t.mo}.${t.d} ${t.h}:${t.mi}` : ''; }
function baseUpdated(row) {
  const list = [row?.priceUpdated?.gasoline, row?.priceUpdated?.diesel].filter(Boolean).sort();
  return list.length ? list[list.length - 1] : null;
}
function distanceKm(row) {
  if (!state.origin || !hasCoordinates(row)) return null;
  const toRad = (v) => (v * Math.PI) / 180;
  const dLat = toRad(row.lat - state.origin.lat), dLng = toRad(row.lng - state.origin.lng);
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(toRad(state.origin.lat)) * Math.cos(toRad(row.lat)) * Math.sin(dLng / 2) ** 2;
  return 6371 * 2 * Math.asin(Math.min(1, Math.sqrt(a)));
}
function distanceText(row) {
  const km = distanceKm(row);
  if (km == null) return '';
  return km < 1 ? `${Math.round(km * 1000)}m` : `${km.toFixed(1)}km`;
}

/* ── 전기차충전소 표기 도우미 ───────────────────────────────────────────── */
function evPowerText(row) {
  if (!row?.hasFast) return '완속만';
  return row.maxKw ? `급속 최대 ${NUMBER.format(row.maxKw)}kW` : '급속(충전량 미확인)';
}
function evTypeText(row) {
  const types = Array.isArray(row?.chargerTypes) ? row.chargerTypes : [];
  return types.length ? types.join(' · ') : '충전기 타입 미확인';
}
function evSpeedTags(row) {
  const tags = [];
  if (row.hasFast) tags.push(`<span class="mini-tag ev-fast">급속${row.fastCount > 1 ? ` ${row.fastCount}` : ''}</span>`);
  if (row.hasSlow) tags.push(`<span class="mini-tag ev-slow">완속${row.slowCount > 1 ? ` ${row.slowCount}` : ''}</span>`);
  return tags;
}
function evCountText(row) { return `충전기 ${NUMBER.format(row.chargerCount)}대`; }
function evBreakdown(row) {
  const parts = [];
  if (row.fastCount) parts.push(`급속 ${NUMBER.format(row.fastCount)}대`);
  if (row.slowCount) parts.push(`완속 ${NUMBER.format(row.slowCount)}대`);
  return parts.join(' · ') || '충전기 대수 미확인';
}

/* ── 순위·필터 ─────────────────────────────────────────────────────────── */
function computeRanks() {
  // 최저가 TOP 5는 '지역 + 유종'만 기준으로 계산한다(검색·조건 칩과 무관).
  // 전체 보기는 서북구·동남구·아산시를 각각 따로 정렬해 지역마다 1~5위(5곳씩, 총 15곳)를 강조한다.
  if (isEv()) { state.ranks = new Map(); state.topIds = new Set(); return; }
  const fuel = state.fuel;
  const regions = state.region === 'all' ? TOP_REGIONS : [state.region];
  const ranks = new Map();
  const topIds = new Set();
  regions.forEach((region) => {
    const pool = state.rows.filter((row) => regionKey(row) === region && priceOf(row, fuel) != null);
    pool.sort((a, b) => priceOf(a, fuel) - priceOf(b, fuel) || String(a.name).localeCompare(String(b.name), 'ko'));
    let rank = 0, prev = null;
    pool.forEach((row, i) => {
      const price = priceOf(row, fuel);
      if (prev === null || price !== prev) { rank = i + 1; prev = price; }
      ranks.set(row.id, rank);
    });
    // 지역별 상위 5곳(동점이면 같은 순위 번호) — 공동 순위가 5위 밖으로 번지지 않게 정확히 5곳만 강조한다.
    pool.slice(0, TOP_N).forEach((row) => topIds.add(row.id));
  });
  state.ranks = ranks;
  state.topIds = topIds;
}
function topRank(row) { return state.topIds.has(row.id) ? state.ranks.get(row.id) : null; }
function topBadgeHtml(row, rank) {
  const short = REGION_SHORT[regionKey(row)] || '';
  return `<em class="top-badge">${short ? `${short} ` : ''}${rank}위</em>`;
}
function matches(row) {
  const query = state.search.trim().toLocaleLowerCase('ko-KR');
  if (state.region !== 'all' && regionKey(row) !== state.region) return false;
  if (isEv()) {
    if (state.evConditions.has('fast') && !row.hasFast) return false;
    if (state.evConditions.has('slow') && !row.hasSlow) return false;
    if (!query) return true;
    return `${row.name || ''} ${row.address || ''} ${row.facilityType || ''} ${row.facilitySub || ''} ${row.operator || ''} ${row.region || ''} ${row.city || ''}`
      .toLocaleLowerCase('ko-KR').includes(query);
  }
  if (state.conditions.has('self') && !row.self) return false;
  if (state.conditions.has('open24') && !row.open24) return false;
  if (!query) return true;
  return `${row.name || ''} ${row.address || ''} ${row.brand || ''} ${row.district || ''} ${row.city || ''}`.toLocaleLowerCase('ko-KR').includes(query);
}
function sortedRows(rows) {
  if (isEv()) {
    return [...rows].sort((a, b) => {
      if (a.hasFast !== b.hasFast) return a.hasFast ? -1 : 1;
      if (b.chargerCount !== a.chargerCount) return b.chargerCount - a.chargerCount;
      return String(a.name || '').localeCompare(String(b.name || ''), 'ko');
    });
  }
  return [...rows].sort((a, b) => {
    const pa = priceOf(a, state.fuel), pb = priceOf(b, state.fuel);
    if (pa != null && pb != null && pa !== pb) return pa - pb;
    if (pa == null && pb != null) return 1;
    if (pa != null && pb == null) return -1;
    return String(a.name || '').localeCompare(String(b.name || ''), 'ko');
  });
}

/* ── 핀 ───────────────────────────────────────────────────────────────── */
function regularIcon(row) {
  const price = priceOf(row, state.fuel);
  const html = price == null
    ? '<span class="fuel-marker is-none">미판매</span>'
    : `<span class="fuel-marker">${NUMBER.format(price)}</span>`;
  return L.divIcon({ className: 'fuel-pin', html, iconSize: [62, 28], iconAnchor: [31, 30], popupAnchor: [0, -27] });
}
function topIcon(row, rank) {
  const price = priceOf(row, state.fuel);
  const html = `<span class="fuel-marker is-top"><span class="fuel-rank">${rank}</span>${NUMBER.format(price)}</span>`;
  return L.divIcon({ className: 'fuel-pin', html, iconSize: [68, 28], iconAnchor: [34, 30], popupAnchor: [0, -27] });
}
function evIcon(row) {
  // 급속 보유 충전소는 ⚡ + 대수, 완속만 있는 곳은 대수만 적어 한눈에 구분한다.
  const html = row.hasFast
    ? `<span class="ev-marker is-fast"><span class="ev-bolt" aria-hidden="true">⚡</span>${NUMBER.format(row.chargerCount)}</span>`
    : `<span class="ev-marker">${NUMBER.format(row.chargerCount)}</span>`;
  return L.divIcon({ className: 'ev-pin', html, iconSize: [46, 26], iconAnchor: [23, 27], popupAnchor: [0, -24] });
}
function refreshIcons() {
  if (isEv()) return;
  const byId = new Map(state.rows.map((row) => [row.id, row]));
  state.markers.forEach((marker, id) => {
    const row = byId.get(id);
    if (row) marker.setIcon(regularIcon(row));
  });
}
/* 같은 주소에 여러 충전소가 있으면 핀이 정확히 겹친다. 표시할 때만 작은 원형으로 흩어 놓는다. */
function pinOffset(index) {
  if (!index) return [0, 0];
  const angle = (index * 137.508) * Math.PI / 180;
  const radius = 0.00018 * (1 + Math.floor(index / 8));
  return [Math.sin(angle) * radius, Math.cos(angle) * radius * 0.8];
}
function makeMarker(row, offsetIndex = 0) {
  if (!hasCoordinates(row)) return null;
  const [dLat, dLng] = pinOffset(offsetIndex);
  const lat = row.lat + dLat, lng = row.lng + dLng;
  const marker = isEv()
    ? L.marker([lat, lng], { icon: evIcon(row), title: row.name, alt: row.name, riseOnHover: true, pane: 'fuelPane' })
    : L.marker([lat, lng], { icon: regularIcon(row), title: row.name, alt: row.name, riseOnHover: true });
  marker.on('click', () => openPopup(row, marker));
  return marker;
}
function makeTopMarker(row, rank) {
  const marker = L.marker([row.lat, row.lng], { icon: topIcon(row, rank), title: row.name, alt: row.name, riseOnHover: true, pane: 'fuelTopPane', zIndexOffset: 400 + (TOP_N - rank) * 30 });
  marker.on('click', () => openPopup(row, marker));
  return marker;
}
function resetMarkers() {
  // 모드(주유 ↔ 전기차충전)나 불러온 자료가 바뀔 때 기본 핀을 다시 만든다.
  if (!state.cluster) return;
  state.cluster.clearLayers();
  state.topLayer.clearLayers();
  state.topMarkers.clear();
  state.markers.clear();
  const seen = new Map();
  state.rows.forEach((row) => {
    if (!hasCoordinates(row)) return;
    const key = `${row.lat.toFixed(6)},${row.lng.toFixed(6)}`;
    const index = seen.get(key) || 0;
    seen.set(key, index + 1);
    const marker = makeMarker(row, index);
    if (marker) state.markers.set(row.id, marker);
  });
}
function rebuildLayers(rows) {
  state.cluster.clearLayers();
  state.topLayer.clearLayers();
  state.topMarkers.clear();
  const normal = [];
  rows.forEach((row) => {
    if (!hasCoordinates(row)) return;
    const rank = topRank(row);
    if (rank != null && priceOf(row, state.fuel) != null) {
      const marker = makeTopMarker(row, rank);
      state.topMarkers.set(row.id, marker);
      state.topLayer.addLayer(marker);
    } else {
      const marker = state.markers.get(row.id);
      if (marker) normal.push(marker);
    }
  });
  state.cluster.addLayers(normal);
}

/* ── 말풍선 ───────────────────────────────────────────────────────────── */
function popupHtml(row) {
  const links = mapLinks(row);
  if (isEv()) {
    const badges = [];
    if (row.hasFast) badges.push(`<span class="popup-badge ev-fast">급속 ${NUMBER.format(row.fastCount)}</span>`);
    if (row.hasSlow) badges.push(`<span class="popup-badge">완속 ${NUMBER.format(row.slowCount)}</span>`);
    return `<div class="popup-head"><div class="popup-title">${escapeHtml(row.name)}</div></div>
    <div class="popup-brand">${escapeHtml(row.facilityType || '시설구분 미확인')}${row.facilitySub ? ` · ${escapeHtml(row.facilitySub)}` : ''} · ${escapeHtml(regionLabel(row))}</div>
    <div class="popup-prices">
      <div class="popup-price-row is-on"><span>이용가능 충전기</span><b>${NUMBER.format(row.chargerCount)}대</b></div>
      <div class="popup-price-row"><span>급속 · 완속</span><span>${NUMBER.format(row.fastCount)} · ${NUMBER.format(row.slowCount)}대</span></div>
      <div class="popup-price-row"><span>최대 충전량</span><span>${row.hasFast && row.maxKw ? `${NUMBER.format(row.maxKw)}kW` : (row.hasFast ? '미확인' : '완속')}</span></div>
    </div>
    <div class="popup-updated">충전기 타입 ${escapeHtml(evTypeText(row))}</div>
    ${badges.length ? `<div class="popup-badges">${badges.join('')}</div>` : ''}
    <div class="popup-sub">${escapeHtml(row.address)}</div>
    <div class="popup-sub">운영기관 ${escapeHtml(row.operator || '미확인')}</div>
    <div class="popup-links"><a class="popup-link naver" href="${links.naver}" target="_blank" rel="noopener noreferrer">네이버 지도</a><a class="popup-link" href="${links.kakao}" target="_blank" rel="noopener noreferrer">카카오 지도</a></div>
    <div class="popup-src">출처 한국환경공단 전기차충전소 정보 · 실시간 충전 여부 미제공</div>`;
  }
  const rank = topRank(row);
  const isTop = rank != null && priceOf(row, state.fuel) != null;
  const priceRows = ALL_FUELS
    .filter(([key]) => key === 'gasoline' || key === 'diesel' || priceOf(row, key) != null)
    .map(([key, label]) => {
      const price = priceOf(row, key);
      return `<div class="popup-price-row${key === state.fuel ? ' is-on' : ''}"><span>${label}</span>${price != null ? `<b>${NUMBER.format(price)}원</b>` : '<span class="is-none">미판매</span>'}</div>`;
    }).join('');
  const badges = [];
  if (row.self) badges.push('<span class="popup-badge">셀프</span>');
  if (row.open24) badges.push('<span class="popup-badge open24">24시간</span>');
  const updated = baseUpdated(row);
  return `<div class="popup-head">${isTop ? topBadgeHtml(row, rank) : ''}<div class="popup-title">${escapeHtml(row.name)}</div></div>
    <div class="popup-brand">${escapeHtml(row.brand || '주유소')} · ${escapeHtml(regionLabel(row))}</div>
    <div class="popup-prices">${priceRows}</div>
    ${updated ? `<div class="popup-updated">가격 기준 ${escapeHtml(fmtShort(updated))}</div>` : ''}
    ${badges.length ? `<div class="popup-badges">${badges.join('')}</div>` : ''}
    ${row.phone ? `<a class="popup-tel" href="${telHref(row.phone)}">☎ ${escapeHtml(row.phone)}</a>` : ''}
    <div class="popup-sub">${escapeHtml(row.address)}</div>
    <div class="popup-links"><a class="popup-link naver" href="${links.naver}" target="_blank" rel="noopener noreferrer">네이버 지도</a><a class="popup-link" href="${links.kakao}" target="_blank" rel="noopener noreferrer">카카오 지도</a></div>
    <div class="popup-src">출처 한국석유공사 오피넷</div>`;
}
function openPopup(row, marker) {
  state.lastPinTapAt = Date.now();
  state.selectedId = row.id;
  renderDetail(row);
  highlightSelectedRow();
  state.popup = L.popup({ closeButton: true, closeOnClick: false, autoPan: true, autoPanPaddingTopLeft: [12, 52], autoPanPaddingBottomRight: [12, 16], maxWidth: 310, className: isEv() ? 'fuel-popup ev-popup' : 'fuel-popup' })
    .setLatLng(marker.getLatLng())
    .setContent(popupHtml(row))
    .openOn(state.map);
}

/* ── 상세 카드 ────────────────────────────────────────────────────────── */
function renderDetail(row) {
  const detail = $('#fuel-detail');
  if (!row) {
    detail.innerHTML = isEv() ? EV_EMPTY_HTML : FUEL_EMPTY_HTML;
    return;
  }
  const links = mapLinks(row);
  if (isEv()) {
    const tags = evSpeedTags(row);
    const coordNote = hasCoordinates(row) ? '' : '<p class="detail-note">이 충전소는 지도 좌표가 확인되지 않아 목록에서만 안내합니다.</p>';
    detail.innerHTML = `<div class="detail-top"><div><div class="detail-kicker">EV INFO</div><h2>${escapeHtml(row.name)}</h2></div><span class="type-badge">${escapeHtml(row.facilityType || '시설구분 미확인')}</span></div>
    ${tags.length ? `<div class="detail-tags">${tags.join('')}</div>` : ''}
    <section class="price-panel ev-panel" aria-label="충전기 정보">
      <div class="price-panel-head"><h3>충전기</h3><span class="price-panel-state">이용가능 ${NUMBER.format(row.chargerCount)}대</span></div>
      <div class="price-grid">
        <div class="price-cell is-on"><div class="price-cell-top"><span class="pl">급속</span><span class="pv">${NUMBER.format(row.fastCount)}<small>대</small></span></div><span class="pt">${row.hasFast ? (row.maxKw ? `최대 ${NUMBER.format(row.maxKw)}kW` : '충전량 미확인') : '없음'}</span></div>
        <div class="price-cell"><div class="price-cell-top"><span class="pl">완속</span><span class="pv">${NUMBER.format(row.slowCount)}<small>대</small></span></div><span class="pt">${row.hasSlow ? 'AC 완속' : '없음'}</span></div>
      </div>
      <p class="price-note">충전기 타입 ${escapeHtml(evTypeText(row))} · 실시간 충전 중·고장 여부와 요금은 제공하지 않습니다.</p>
    </section>
    <div class="detail-grid">
      <div class="detail-field"><span class="detail-label">지역</span><span class="detail-value">${escapeHtml(regionLabel(row))}</span></div>
      <div class="detail-field"><span class="detail-label">시설 구분</span><span class="detail-value">${escapeHtml([row.facilityType, row.facilitySub].filter(Boolean).join(' · ') || '미확인')}</span></div>
      <div class="detail-field"><span class="detail-label">운영기관</span><span class="detail-value">${escapeHtml(row.operator || '미확인')}</span></div>
      <div class="detail-field"><span class="detail-label">충전기 대수</span><span class="detail-value">${escapeHtml(evBreakdown(row))}</span></div>
      <div class="detail-field wide"><span class="detail-label">주소</span><span class="detail-value">${escapeHtml(row.address)}</span></div>
      <div class="detail-field wide"><span class="detail-label">출처</span><span class="detail-value"><a href="${EV_SOURCE_URL}" target="_blank" rel="noopener noreferrer">한국환경공단 전기차충전소 정보 ↗</a></span></div>
    </div>
    ${coordNote}
    <div class="detail-actions">
      <a class="detail-action" href="${links.naver}" target="_blank" rel="noopener noreferrer">네이버 지도</a>
      <a class="detail-action" href="${links.kakao}" target="_blank" rel="noopener noreferrer">카카오 지도</a>
    </div>`;
    return;
  }
  const rank = topRank(row);
  const isTop = rank != null && priceOf(row, state.fuel) != null;
  const tags = [];
  if (row.self) tags.push('<span class="mini-tag">셀프</span>');
  if (row.open24) tags.push('<span class="mini-tag open24">24시간</span>');
  if (row.maintenance) tags.push('<span class="mini-tag">경정비</span>');
  if (row.convenience) tags.push('<span class="mini-tag">편의점</span>');
  const cells = ALL_FUELS.map(([key, label]) => {
    const price = priceOf(row, key);
    const time = row.priceUpdated?.[key];
    return `<div class="price-cell${key === state.fuel ? ' is-on' : ''}"><div class="price-cell-top"><span class="pl">${label}</span>${price != null ? `<span class="pv">${NUMBER.format(price)}<small>원</small></span>` : '<span class="pv is-none">미판매</span>'}</div>${price != null && time ? `<span class="pt">${escapeHtml(fmtShort(time))} 기준</span>` : ''}</div>`;
  }).join('');
  const updated = baseUpdated(row);
  detail.innerHTML = `<div class="detail-top"><div><div class="detail-kicker">FUEL INFO</div><h2>${escapeHtml(row.name)}</h2></div><span class="type-badge">${escapeHtml(row.brand || '주유소')}</span></div>
    ${(isTop || tags.length) ? `<div class="detail-tags">${isTop ? topBadgeHtml(row, rank) : ''}${tags.join('')}</div>` : ''}
    <section class="price-panel" aria-label="유가"><div class="price-panel-head"><h3>유가 (원/ℓ)</h3><span class="price-panel-state">${escapeHtml(FUELS[state.fuel].label)} 최저가순</span></div><div class="price-grid">${cells}</div><p class="price-note">가격은 주유소가 오피넷에 신고한 시점 기준이라 실제 주유 가격과 다를 수 있습니다.</p></section>
    <div class="detail-grid">
      <div class="detail-field"><span class="detail-label">지역</span><span class="detail-value">${escapeHtml(regionLabel(row))}</span></div>
      <div class="detail-field"><span class="detail-label">가격 기준시각</span><span class="detail-value">${updated ? escapeHtml(fmtFull(updated)) : '기준시각 미확인'}</span></div>
      <div class="detail-field wide"><span class="detail-label">주소</span><span class="detail-value">${escapeHtml(row.address)}</span></div>
      ${row.phone ? `<div class="detail-field"><span class="detail-label">전화</span><span class="detail-value"><a href="${telHref(row.phone)}">${escapeHtml(row.phone)}</a></span></div>` : ''}
      <div class="detail-field"><span class="detail-label">출처</span><span class="detail-value"><a href="https://www.opinet.co.kr/searRgSelect.do" target="_blank" rel="noopener noreferrer">한국석유공사 오피넷 ↗</a></span></div>
    </div>
    <div class="detail-actions">
      <a class="detail-action" href="${links.naver}" target="_blank" rel="noopener noreferrer">네이버 지도</a>
      <a class="detail-action" href="${links.kakao}" target="_blank" rel="noopener noreferrer">카카오 지도</a>
      ${row.phone ? `<a class="detail-action detail-action--tel" href="${telHref(row.phone)}">전화 ${escapeHtml(row.phone)}</a>` : ''}
    </div>`;
}
function highlightSelectedRow() {
  document.querySelectorAll('.result-item').forEach((item) => item.classList.toggle('is-selected', item.dataset.id === state.selectedId));
}

/* ── 목록 ─────────────────────────────────────────────────────────────── */
function renderRows(rows) {
  const list = $('#result-list');
  if (!rows.length) {
    list.innerHTML = isEv()
      ? '<div class="empty-results">조건에 맞는 충전소가 없어요.<br>필터를 조금 풀거나 검색어를 바꿔 보세요.</div>'
      : '<div class="empty-results">조건에 맞는 주유소가 없어요.<br>필터를 조금 풀거나 검색어를 바꿔 보세요.</div>';
    return;
  }
  if (isEv()) {
    list.innerHTML = rows.map((row) => {
      const tags = evSpeedTags(row);
      if (row.facilityType) tags.push(`<span class="mini-tag">${escapeHtml(row.facilityType)}</span>`);
      const dist = distanceText(row);
      const power = row.hasFast ? (row.maxKw ? `최대 ${NUMBER.format(row.maxKw)}kW` : '급속') : '완속';
      const aria = `${row.name}, 이용가능 충전기 ${row.chargerCount}대, 급속 ${row.fastCount}대 완속 ${row.slowCount}대`;
      return `<button class="result-item${row.id === state.selectedId ? ' is-selected' : ''}" type="button" data-id="${escapeHtml(row.id)}" aria-label="${escapeHtml(aria)}">
        <span><span class="result-name"><span>${escapeHtml(row.name)}</span></span><span class="result-address">${escapeHtml(row.address)}</span>${tags.length ? `<span class="result-tags">${tags.join('')}</span>` : ''}</span>
        <span class="result-meta"><span class="result-price ev">${NUMBER.format(row.chargerCount)}<small>대</small></span><span class="result-fuel">${escapeHtml(power)}</span>${dist ? `<span class="result-dist">${dist}</span>` : ''}</span>
      </button>`;
    }).join('');
    list.querySelectorAll('.result-item').forEach((button) => button.addEventListener('click', () => selectRow(button.dataset.id)));
    return;
  }
  const fuelLabel = FUELS[state.fuel].label;
  list.innerHTML = rows.map((row) => {
    const price = priceOf(row, state.fuel);
    const rank = topRank(row);
    const isTop = price != null && rank != null;
    const tags = [];
    if (row.self) tags.push('<span class="mini-tag">셀프</span>');
    if (row.open24) tags.push('<span class="mini-tag open24">24시간</span>');
    const dist = distanceText(row);
    const meta = price != null
      ? `<span class="result-price">${NUMBER.format(price)}<small>원</small></span><span class="result-fuel">${fuelLabel}</span>`
      : `<span class="result-price is-none">${fuelLabel} 미판매</span>`;
    const aria = `${row.name}, ${fuelLabel} ${price != null ? NUMBER.format(price) + '원' : '미판매'}${isTop ? `, ${REGION_SHORT[regionKey(row)] || ''} 최저가 ${rank}위` : ''}`;
    return `<button class="result-item${row.id === state.selectedId ? ' is-selected' : ''}" type="button" data-id="${escapeHtml(row.id)}" aria-label="${escapeHtml(aria)}">
      <span><span class="result-name">${isTop ? topBadgeHtml(row, rank) : ''}<span>${escapeHtml(row.name)}</span></span><span class="result-address">${escapeHtml(row.address)}</span>${tags.length ? `<span class="result-tags">${tags.join('')}</span>` : ''}</span>
      <span class="result-meta">${meta}${dist ? `<span class="result-dist">${dist}</span>` : ''}</span>
    </button>`;
  }).join('');
  list.querySelectorAll('.result-item').forEach((button) => button.addEventListener('click', () => selectRow(button.dataset.id)));
}
function updateSummary(rows) {
  const region = REGION_LABEL[state.region] || REGION_LABEL.all;
  const parts = [];
  if (isEv()) {
    parts.push(`${region} · 전기차충전 ${NUMBER.format(rows.length)}곳`);
    const conds = [...state.evConditions].map((key) => EV_CONDITION_LABEL[key]).filter(Boolean);
    if (conds.length) parts.push(conds.join(' · '));
    const fast = rows.filter((row) => row.hasFast).length;
    if (fast) parts.push(`급속 ${NUMBER.format(fast)}곳`);
  } else {
    const fuelLabel = FUELS[state.fuel].label;
    parts.push(`${region} · ${fuelLabel} 최저가순 ${NUMBER.format(rows.length)}곳`);
    const conds = [...state.conditions].map((key) => CONDITION_LABEL[key]).filter(Boolean);
    if (conds.length) parts.push(conds.join(' · '));
    const cheapest = rows.find((row) => priceOf(row, state.fuel) != null);
    if (cheapest) parts.push(`최저 ${NUMBER.format(priceOf(cheapest, state.fuel))}원`);
  }
  const query = state.search.trim();
  if (query) parts.push(`검색 “${query}”`);
  $('#results-summary').textContent = parts.join(' · ');
  const sortLabel = $('#fuel-sort-label');
  if (sortLabel) sortLabel.textContent = isEv() ? '급속 보유 · 충전기 많은 순' : `${FUELS[state.fuel].label} 최저가순 · ${state.region === 'all' ? '구별 TOP 5 강조' : 'TOP 5 강조'}`;
  const searchInput = $('#fuel-search');
  if (searchInput) searchInput.placeholder = isEv() ? '충전소명·주소·동·운영기관 검색 (예: 불당동, 공영주차장)' : '주유소명·주소·동 검색 (예: 불당동, 성환)';
}
function syncChips() {
  document.querySelectorAll('.chip[data-fuel]').forEach((chip) => {
    const key = chip.dataset.fuel;
    const on = key === 'ev' ? isEv() : (!isEv() && key === state.fuel);
    chip.setAttribute('aria-pressed', String(on));
    chip.classList.toggle('is-on', on);
  });
  document.querySelectorAll('.chip[data-condition]').forEach((chip) => chip.setAttribute('aria-pressed', String(state.conditions.has(chip.dataset.condition))));
  document.querySelectorAll('.chip[data-ev-condition]').forEach((chip) => chip.setAttribute('aria-pressed', String(state.evConditions.has(chip.dataset.evCondition))));
}
function syncModeChrome() {
  const ev = isEv();
  const fuelConds = $('#fuel-cond-chips');
  const evConds = $('#ev-cond-chips');
  if (fuelConds) fuelConds.hidden = ev;
  if (evConds) evConds.hidden = !ev;
  const typeLabel = $('#fuel-type-label');
  if (typeLabel) typeLabel.textContent = ev ? '종류' : '유종';
  const listTitle = $('#fuel-list-title');
  if (listTitle) listTitle.textContent = ev ? '충전소 목록' : '주유소 목록';
  const note = $('#fuel-data-note');
  if (note) {
    note.textContent = ev
      ? '한국환경공단에 등록된 천안·아산 이용가능 충전소 중 아파트·사옥·학교·오피스텔을 제외한 기준 · 실시간 충전 중·고장 여부는 제공하지 않아요.'
      : '가격은 오피넷 신고 시점 기준 · 매장마다 기준시각이 달라요. 방문 전에 확인하세요.';
  }
  const asOf = $('#fuelAsOf');
  if (asOf) asOf.hidden = ev;
  const evSrc = $('#fuelEvSrc');
  if (evSrc) evSrc.hidden = !ev;
  const legend = $('#fuel-legend');
  if (legend) {
    legend.innerHTML = ev
      ? '<span class="legend-item"><i class="legend-pin ev-fast">⚡</i>급속 보유(대수)</span><span class="legend-item"><i class="legend-pin ev-slow"></i>완속만(대수)</span>'
      : '<span class="legend-item"><i class="legend-pin"></i>일반 주유소</span><span class="legend-item"><i class="legend-pin is-top"><b>1</b></i>지역별 최저가 TOP 5</span>';
  }
  const mapEl = $('#fuel-map');
  if (mapEl) mapEl.setAttribute('aria-label', ev ? '천안·아산 전기차충전소 위치 지도' : '천안·아산 주유소 위치와 가격 지도');
  const mapCard = document.querySelector('.map-card');
  if (mapCard) mapCard.setAttribute('aria-label', ev ? '천안·아산 전기차충전소 지도' : '천안·아산 주유소 가격 지도');
  const status = $('#map-status');
  if (status) {
    status.textContent = ev
      ? '핀을 누르면 충전기 대수·타입·길찾기가 열립니다. 실시간 충전 여부는 제공하지 않습니다.'
      : '핀을 누르면 유가·전화·길찾기가 열립니다.';
  }
  renderStats();
  document.documentElement.classList.toggle('fuel-mode-ev', ev);
}
function applyFilters() {
  computeRanks();
  state.rows = isEv() ? state.evRows : state.fuelRows;
  const rows = sortedRows(state.rows.filter(matches));
  rebuildLayers(rows);
  if (state.selectedId && !rows.some((row) => row.id === state.selectedId)) {
    state.selectedId = null;
    renderDetail(null);
    state.map?.closePopup();
  } else if (state.selectedId) {
    const row = rows.find((item) => item.id === state.selectedId);
    if (row) {
      renderDetail(row);
      if (state.popup) state.popup.setContent(popupHtml(row));
    }
  }
  if (state.fitOnFilter && state.map) {
    const pts = rows.filter(hasCoordinates);
    if (pts.length) state.map.fitBounds(L.latLngBounds(pts.map((row) => [row.lat, row.lng])), { padding: [26, 26], maxZoom: 13 });
    state.fitOnFilter = false;
  }
  updateSummary(rows);
  renderRows(rows);
  syncChips();
}
function selectRow(id) {
  const row = state.rows.find((item) => item.id === id);
  if (!row) return;
  state.selectedId = id;
  renderDetail(row);
  highlightSelectedRow();
  const rank = topRank(row);
  const topMarker = rank != null ? state.topMarkers.get(row.id) : null;
  const marker = topMarker || state.markers.get(id);
  if (!marker || !hasCoordinates(row)) {
    $('#map-status').textContent = isEv() ? '지도 좌표가 확인되지 않은 충전소입니다.' : '지도 좌표가 확인되지 않은 주유소입니다.';
    return;
  }
  if (topMarker) {
    state.map.setView(topMarker.getLatLng(), Math.max(state.map.getZoom(), 15), { animate: true });
    openPopup(row, topMarker);
    return;
  }
  const show = () => {
    if (state.selectedId !== id) return;
    state.map.setView(marker.getLatLng(), Math.max(state.map.getZoom(), 15), { animate: true });
    openPopup(row, marker);
  };
  state.cluster.zoomToShowLayer(marker, show);
}

/* ── 지도 ─────────────────────────────────────────────────────────────── */
function initMap() {
  state.map = L.map('fuel-map', { center: [36.815, 127.13], zoom: 11, zoomControl: true, maxZoom: 20, preferCanvas: false });
  if (typeof window.maplibreGL === 'function') {
    window.maplibreGL({ style: STYLE_URL }).addTo(state.map);
  } else {
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxNativeZoom: 19, maxZoom: 20, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>' }).addTo(state.map);
  }
  state.map.createPane('fuelPane');
  state.map.getPane('fuelPane').style.zIndex = 640;
  state.map.createPane('fuelTopPane');
  state.map.getPane('fuelTopPane').style.zIndex = 660;
  state.cluster = L.markerClusterGroup({ maxClusterRadius: 44, disableClusteringAtZoom: 17, spiderfyOnMaxZoom: true, chunkedLoading: true, showCoverageOnHover: false, clusterPane: 'fuelPane' });
  state.map.addLayer(state.cluster);
  state.topLayer = L.layerGroup().addTo(state.map);
  state.userLayer = L.layerGroup().addTo(state.map);
  state.map.on('click', () => { if (Date.now() - state.lastPinTapAt < 700) return; state.map.closePopup(); });
  state.map.on('popupclose', () => { state.popup = null; });
  window.setTimeout(() => state.map.invalidateSize(), 280);
}

function locate() {
  const button = $('#locate-me');
  if (!navigator.geolocation) {
    $('#map-status').textContent = '이 브라우저는 현재 위치를 지원하지 않습니다.';
    return;
  }
  if (button?.disabled) return;
  if (button) { button.disabled = true; button.setAttribute('aria-busy', 'true'); }
  $('#map-status').textContent = '현재 위치를 확인하고 있어요…';
  navigator.geolocation.getCurrentPosition((pos) => {
    state.origin = { lat: pos.coords.latitude, lng: pos.coords.longitude };
    state.userLayer.clearLayers();
    const accuracy = Number(pos.coords.accuracy);
    if (Number.isFinite(accuracy) && accuracy > 0) L.circle([state.origin.lat, state.origin.lng], { radius: accuracy, color: '#4d8177', weight: 1, fillColor: '#4d8177', fillOpacity: .12 }).addTo(state.userLayer);
    L.circleMarker([state.origin.lat, state.origin.lng], { radius: 7, color: '#fffefa', weight: 2, fillColor: '#2f6b53', fillOpacity: 1 }).addTo(state.userLayer);
    state.map.flyTo([state.origin.lat, state.origin.lng], 14, { duration: .65 });
    applyFilters();
    $('#map-status').textContent = '내 위치를 표시했어요. 목록에 거리를 함께 보여 줍니다. 위치는 이 기기에서만 사용합니다.';
    if (button) { button.disabled = false; button.removeAttribute('aria-busy'); }
  }, () => {
    $('#map-status').textContent = '위치 권한을 허용하면 현재 위치를 표시하고 거리를 볼 수 있어요.';
    if (button) { button.disabled = false; button.removeAttribute('aria-busy'); }
  }, { enableHighAccuracy: false, timeout: 8000, maximumAge: 300000 });
}

/* ── 전기차충전 자료 (처음 고를 때 한 번만) ─────────────────────────────── */
function ensureEvData() {
  if (state.evRows.length) return Promise.resolve(true);
  if (state.evPromise) return state.evPromise;
  state.evPromise = fetch(EV_DATA_URL, { cache: 'no-cache' })
    .then((response) => {
      if (!response.ok) throw new Error(`전기차충전소 데이터 응답 ${response.status}`);
      return response.json();
    })
    .then((data) => {
      state.evRows = data.items || [];
      state.evMeta = data.meta || {};
      state.evError = '';
      return true;
    })
    .catch((error) => {
      console.error('전기차충전소 자료를 불러오지 못했습니다.', error);
      state.evError = '전기차충전소 자료를 불러오지 못했어요. 페이지를 새로고침해 주세요.';
      return false;
    })
    .finally(() => { state.evPromise = null; });
  return state.evPromise;
}

function switchMode(mode) {
  if (state.mode === mode) return;
  state.mode = mode;
  state.selectedId = null;
  state.map?.closePopup();
  state.fitOnFilter = true;
  state.rows = isEv() ? state.evRows : state.fuelRows;
  syncModeChrome();
  resetMarkers();
  renderDetail(null);
  applyFilters();
  if (isEv() && state.evError) {
    $('#result-list').innerHTML = `<div class="empty-results">${escapeHtml(state.evError)}</div>`;
    $('#results-summary').textContent = state.evError;
  }
}

function wireControls() {
  document.querySelectorAll('.seg-b[data-region]').forEach((button) => button.addEventListener('click', () => {
    state.region = button.dataset.region;
    document.querySelectorAll('.seg-b[data-region]').forEach((other) => {
      const on = other === button;
      other.classList.toggle('is-on', on);
      other.setAttribute('aria-pressed', String(on));
    });
    state.selectedId = null;
    state.map?.closePopup();
    renderDetail(null);
    state.fitOnFilter = true;
    applyFilters();
  }));
  document.querySelectorAll('.chip[data-fuel]').forEach((chip) => chip.addEventListener('click', () => {
    const key = chip.dataset.fuel;
    if (key === 'ev') {
      if (isEv()) return;
      if (state.evRows.length) { switchMode('ev'); return; }
      $('#results-summary').textContent = '전기차충전소 자료를 불러오는 중입니다';
      ensureEvData().then((ok) => {
        if (!ok) {
          $('#result-list').innerHTML = `<div class="empty-results">${escapeHtml(state.evError)}</div>`;
          $('#results-summary').textContent = state.evError;
          return;
        }
        switchMode('ev');
      });
      return;
    }
    if (!isEv() && state.fuel === key) return;
    if (isEv()) {
      state.fuel = key;
      switchMode('fuel');
      return;
    }
    state.fuel = key;
    refreshIcons();
    applyFilters();
  }));
  document.querySelectorAll('.chip[data-condition]').forEach((chip) => chip.addEventListener('click', () => {
    const key = chip.dataset.condition;
    if (state.conditions.has(key)) state.conditions.delete(key); else state.conditions.add(key);
    applyFilters();
  }));
  document.querySelectorAll('.chip[data-ev-condition]').forEach((chip) => chip.addEventListener('click', () => {
    const key = chip.dataset.evCondition;
    if (state.evConditions.has(key)) state.evConditions.delete(key); else state.evConditions.add(key);
    state.fitOnFilter = true;
    applyFilters();
  }));
  $('#fuel-search').addEventListener('input', (event) => {
    state.search = event.target.value;
    state.fitOnFilter = true;   // 검색 결과가 지도에 보이도록 결과 범위로 맞춘다
    applyFilters();
  });
  $('#locate-me').addEventListener('click', locate);
}

function renderStats() {
  const stats = $('#fuelStats');
  if (!stats) return;
  if (isEv()) {
    const counts = state.evMeta?.counts || {};
    const total = counts.total || state.evRows.length;
    const fast = counts.fastStations || 0;
    const slowOnly = counts.slowOnlyStations || 0;
    stats.innerHTML = `<span class="fuel-stat">충전소 ${NUMBER.format(total)}곳</span><span class="fuel-stat">급속 ${NUMBER.format(fast)}곳</span><span class="fuel-stat">완속만 ${NUMBER.format(slowOnly)}곳</span>`;
    return;
  }
  const counts = state.fuelMeta?.counts || {};
  stats.innerHTML = `<span class="fuel-stat">주유소 ${NUMBER.format(counts.total || 0)}곳</span><span class="fuel-stat">셀프 ${NUMBER.format(counts.self || 0)}곳</span><span class="fuel-stat">24시간 ${NUMBER.format(counts.open24 || 0)}곳</span>`;
}

function renderMeta() {
  const meta = state.meta || {};
  const asOf = $('#fuelAsOf');
  if (asOf && meta.priceLatest) asOf.textContent = `가격 기준 ${fmtFull(meta.priceLatest)}`;
  renderStats();
}

async function start() {
  wireControls();
  syncModeChrome();
  try {
    const response = await fetch(DATA_URL, { cache: 'no-cache' });
    if (!response.ok) throw new Error(`주유소 데이터 응답 ${response.status}`);
    const data = await response.json();
    state.fuelRows = data.items || [];
    state.fuelMeta = data.meta || {};
    state.meta = state.fuelMeta;
    state.rows = state.fuelRows;
    renderMeta();
    initMap();
    resetMarkers();
    state.fitOnFilter = true;
    applyFilters();
    renderDetail(null);
  } catch (error) {
    console.error('주유소 자료를 불러오지 못했습니다.', error);
    $('#result-list').innerHTML = '<div class="empty-results">오피넷 주유소 자료를 불러오지 못했어요.<br>페이지를 새로고침해 주세요.</div>';
    $('#results-summary').textContent = '주유소 자료를 불러오지 못했습니다.';
    $('#map-status').textContent = '데이터 연결을 확인해 주세요.';
  }
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start, { once: true });
else start();
