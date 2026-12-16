/* 천안·아산 주유소 최저가 지도 (v1.0) — 한국석유공사 오피넷 지역별 조회 데이터 기반
   · 지역 4칸 세그먼트(전체 · 천안 서북 · 천안 동남 · 아산) + 검색 + 유종(휘발유·경유) + 조건(셀프·24시간)
   · 선택한 지역·유종 기준 최저가 TOP 5를 목록 배지와 지도 핀(딥그린 #467358)으로 강조 */
const DATA_URL = 'data/fuel.json?v=20261216-1';
const STYLE_URL = 'map-style-warm-sage.json?v=20261204-4';
const FUELS = { gasoline: { label: '휘발유' }, diesel: { label: '경유' } };
const ALL_FUELS = [['gasoline', '휘발유'], ['diesel', '경유'], ['premium', '고급휘발유'], ['kerosene', '실내등유']];
const REGION_LABEL = { all: '천안·아산 전체', '서북구': '천안 서북구', '동남구': '천안 동남구', '아산시': '아산' };
const CONDITION_LABEL = { self: '셀프', open24: '24시간' };
const TOP_N = 5;
const NUMBER = new Intl.NumberFormat('ko-KR');
const state = {
  rows: [], meta: null, region: 'all', fuel: 'gasoline', conditions: new Set(), search: '',
  selectedId: null, markers: new Map(), topMarkers: new Map(), cluster: null, topLayer: null,
  map: null, userLayer: null, origin: null, lastPinTapAt: 0, ranks: new Map(), topIds: new Set(), fitOnFilter: false, popup: null,
};
const $ = (selector) => document.querySelector(selector);

function escapeHtml(value) { return String(value ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]); }
function hasCoordinates(row) { return Number.isFinite(row?.lat) && Number.isFinite(row?.lng) && row.lat >= 33 && row.lat <= 39 && row.lng >= 124 && row.lng <= 132; }
function priceOf(row, fuel) { const v = row?.prices?.[fuel]; return Number.isFinite(v) && v > 0 ? v : null; }
function regionLabel(row) { return row.district === '아산시' ? '아산시' : [row.city, row.district].filter(Boolean).join(' '); }
function telHref(phone) { return `tel:${String(phone || '').replace(/[^\d+]/g, '')}`; }
function mapLinks(row) {
  const query = encodeURIComponent(`${row.name || ''} ${row.address || ''}`);
  return {
    naver: `https://map.naver.com/p/search/${query}`,
    kakao: `https://map.kakao.com/link/search/${query}`,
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

/* ── 순위·필터 ─────────────────────────────────────────────────────────── */
function computeRanks() {
  // 최저가 TOP 5는 '선택한 지역 + 유종'만 기준으로 계산한다(검색·조건 칩과 무관).
  const fuel = state.fuel;
  const pool = state.rows.filter((row) => (state.region === 'all' || row.district === state.region) && priceOf(row, fuel) != null);
  pool.sort((a, b) => priceOf(a, fuel) - priceOf(b, fuel) || String(a.name).localeCompare(String(b.name), 'ko'));
  const ranks = new Map();
  let rank = 0, prev = null;
  pool.forEach((row, i) => {
    const price = priceOf(row, fuel);
    if (prev === null || price !== prev) { rank = i + 1; prev = price; }
    ranks.set(row.id, rank);
  });
  state.ranks = ranks;
  // 상위 5곳(동점이면 같은 순위 번호) — 공동 순위가 5위 밖으로 번지지 않게 정확히 5곳만 강조한다.
  state.topIds = new Set(pool.slice(0, TOP_N).map((row) => row.id));
}
function topRank(row) { return state.topIds.has(row.id) ? state.ranks.get(row.id) : null; }
function matches(row) {
  if (state.region !== 'all' && row.district !== state.region) return false;
  if (state.conditions.has('self') && !row.self) return false;
  if (state.conditions.has('open24') && !row.open24) return false;
  const query = state.search.trim().toLocaleLowerCase('ko-KR');
  if (!query) return true;
  return `${row.name || ''} ${row.address || ''} ${row.brand || ''} ${row.district || ''} ${row.city || ''}`.toLocaleLowerCase('ko-KR').includes(query);
}
function sortedRows(rows) {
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
function refreshIcons() {
  const byId = new Map(state.rows.map((row) => [row.id, row]));
  state.markers.forEach((marker, id) => {
    const row = byId.get(id);
    if (row) marker.setIcon(regularIcon(row));
  });
}
function makeMarker(row) {
  if (!hasCoordinates(row)) return null;
  const marker = L.marker([row.lat, row.lng], { icon: regularIcon(row), title: row.name, alt: row.name, riseOnHover: true });
  marker.on('click', () => openPopup(row, marker));
  state.markers.set(row.id, marker);
  return marker;
}
function makeTopMarker(row, rank) {
  const marker = L.marker([row.lat, row.lng], { icon: topIcon(row, rank), title: row.name, alt: row.name, riseOnHover: true, pane: 'fuelTopPane', zIndexOffset: 400 + (TOP_N - rank) * 30 });
  marker.on('click', () => openPopup(row, marker));
  return marker;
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
  const links = mapLinks(row);
  return `<div class="popup-head">${isTop ? `<em class="top-badge">TOP ${rank}</em>` : ''}<div class="popup-title">${escapeHtml(row.name)}</div></div>
    <div class="popup-brand">${escapeHtml(row.brand || '주유소')} · ${escapeHtml(regionLabel(row))}</div>
    <div class="popup-prices">${priceRows}</div>
    ${updated ? `<div class="popup-updated">가격 기준 ${escapeHtml(fmtShort(updated))}</div>` : ''}
    ${badges.length ? `<div class="popup-badges">${badges.join('')}</div>` : ''}
    ${row.phone ? `<a class="popup-tel" href="${telHref(row.phone)}">☎ ${escapeHtml(row.phone)}</a>` : ''}
    <div class="popup-sub">${escapeHtml(row.address)}</div>
    <div class="popup-links"><a class="popup-link naver" href="${links.naver}" target="_blank" rel="noopener noreferrer">네이버 길찾기</a><a class="popup-link" href="${links.kakao}" target="_blank" rel="noopener noreferrer">카카오 길찾기</a></div>
    <div class="popup-src">출처 한국석유공사 오피넷</div>`;
}
function openPopup(row, marker) {
  state.lastPinTapAt = Date.now();
  state.selectedId = row.id;
  renderDetail(row);
  highlightSelectedRow();
  state.popup = L.popup({ closeButton: true, closeOnClick: false, autoPan: true, autoPanPaddingTopLeft: [12, 52], autoPanPaddingBottomRight: [12, 16], maxWidth: 310, className: 'fuel-popup' })
    .setLatLng(marker.getLatLng())
    .setContent(popupHtml(row))
    .openOn(state.map);
}

/* ── 상세 카드 ────────────────────────────────────────────────────────── */
function renderDetail(row) {
  const detail = $('#fuel-detail');
  if (!row) {
    detail.innerHTML = '<div class="detail-top"><div><div class="detail-kicker">FUEL INFO</div><h2>주유소 상세 정보</h2></div><span class="type-badge">주유소 선택 전</span></div><p class="detail-empty"><b>지도 핀이나 목록에서 주유소를 선택해 보세요.</b><br>오피넷에 신고된 가격과 주유소 정보만 표시합니다.</p>';
    return;
  }
  const links = mapLinks(row);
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
    ${(isTop || tags.length) ? `<div class="detail-tags">${isTop ? `<em class="top-badge">최저가 ${rank}위</em>` : ''}${tags.join('')}</div>` : ''}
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
      <a class="detail-action" href="${links.kakao}" target="_blank" rel="noopener noreferrer">카카오 길찾기</a>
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
    list.innerHTML = '<div class="empty-results">조건에 맞는 주유소가 없어요.<br>필터를 조금 풀거나 검색어를 바꿔 보세요.</div>';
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
    const aria = `${row.name}, ${fuelLabel} ${price != null ? NUMBER.format(price) + '원' : '미판매'}${isTop ? `, 최저가 ${rank}위` : ''}`;
    return `<button class="result-item${row.id === state.selectedId ? ' is-selected' : ''}" type="button" data-id="${escapeHtml(row.id)}" aria-label="${escapeHtml(aria)}">
      <span><span class="result-name">${isTop ? `<em class="top-badge">TOP ${rank}</em>` : ''}<span>${escapeHtml(row.name)}</span></span><span class="result-address">${escapeHtml(row.address)}</span>${tags.length ? `<span class="result-tags">${tags.join('')}</span>` : ''}</span>
      <span class="result-meta">${meta}${dist ? `<span class="result-dist">${dist}</span>` : ''}</span>
    </button>`;
  }).join('');
  list.querySelectorAll('.result-item').forEach((button) => button.addEventListener('click', () => selectRow(button.dataset.id)));
}
function updateSummary(rows) {
  const region = REGION_LABEL[state.region] || REGION_LABEL.all;
  const fuelLabel = FUELS[state.fuel].label;
  const parts = [`${region} · ${fuelLabel} 최저가순 ${NUMBER.format(rows.length)}곳`];
  const conds = [...state.conditions].map((key) => CONDITION_LABEL[key]).filter(Boolean);
  if (conds.length) parts.push(conds.join(' · '));
  const query = state.search.trim();
  if (query) parts.push(`검색 “${query}”`);
  const cheapest = rows.find((row) => priceOf(row, state.fuel) != null);
  if (cheapest) parts.push(`최저 ${NUMBER.format(priceOf(cheapest, state.fuel))}원`);
  $('#results-summary').textContent = parts.join(' · ');
  const sortLabel = $('#fuel-sort-label');
  if (sortLabel) sortLabel.textContent = `${fuelLabel} 최저가순 · TOP 5 강조`;
}
function syncChips() {
  document.querySelectorAll('.chip[data-fuel]').forEach((chip) => chip.setAttribute('aria-pressed', String(chip.dataset.fuel === state.fuel)));
  document.querySelectorAll('.chip[data-condition]').forEach((chip) => chip.setAttribute('aria-pressed', String(state.conditions.has(chip.dataset.condition))));
}
function applyFilters() {
  computeRanks();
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
    $('#map-status').textContent = '지도 좌표가 확인되지 않은 주유소입니다.';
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
function initMap(rows) {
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
  rows.forEach((row) => { makeMarker(row); });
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
    if (state.fuel === chip.dataset.fuel) return;
    state.fuel = chip.dataset.fuel;
    refreshIcons();
    applyFilters();
  }));
  document.querySelectorAll('.chip[data-condition]').forEach((chip) => chip.addEventListener('click', () => {
    const key = chip.dataset.condition;
    if (state.conditions.has(key)) state.conditions.delete(key); else state.conditions.add(key);
    applyFilters();
  }));
  $('#fuel-search').addEventListener('input', (event) => {
    state.search = event.target.value;
    state.fitOnFilter = true;   // 검색 결과가 지도에 보이도록 결과 범위로 맞춘다
    applyFilters();
  });
  $('#locate-me').addEventListener('click', locate);
}

function renderMeta() {
  const meta = state.meta || {};
  const counts = meta.counts || {};
  const stats = $('#fuelStats');
  if (stats) {
    stats.innerHTML = `<span class="fuel-stat">주유소 ${NUMBER.format(counts.total || 0)}곳</span><span class="fuel-stat">셀프 ${NUMBER.format(counts.self || 0)}곳</span><span class="fuel-stat">24시간 ${NUMBER.format(counts.open24 || 0)}곳</span>`;
  }
  const asOf = $('#fuelAsOf');
  if (asOf && meta.priceLatest) asOf.textContent = `가격 기준 ${fmtFull(meta.priceLatest)}`;
}

async function start() {
  wireControls();
  try {
    const response = await fetch(DATA_URL, { cache: 'no-store' });
    if (!response.ok) throw new Error(`주유소 데이터 응답 ${response.status}`);
    const data = await response.json();
    state.rows = data.items || [];
    state.meta = data.meta || {};
    renderMeta();
    initMap(state.rows);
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
