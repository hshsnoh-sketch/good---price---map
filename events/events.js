/* 천안·아산 공연·행사 탭 초안 — events.json(74건)을 그대로 읽어 필터·지도 핀·상세 패널을 그린다. */
const DATA_URL = 'events.json';
const STYLE_URL = '../map-style-warm-sage.json';

const CATS = ['공연', '전시', '축제·행사', '체험', '아파트 행사'];
const CAT_META = {
  '공연': { cls: 'cat-show', dot: '#7c5fa3', glyph: '공' },
  '전시': { cls: 'cat-exhibit', dot: '#4d8177', glyph: '전' },
  '축제·행사': { cls: 'cat-festival', dot: '#b8904a', glyph: '축' },
  '체험': { cls: 'cat-exp', dot: '#668b67', glyph: '체' },
  '아파트 행사': { cls: 'cat-apt', dot: '#a56a5a', glyph: '집' }
};
const WEEK = ['일', '월', '화', '수', '목', '금', '토'];

const $ = (sel) => document.querySelector(sel);

function esc(value) {
  return String(value ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

/* 오늘 날짜는 천안·아산 기준(Asia/Seoul)으로 계산한다 — 기기 시간대와 무관하게 같게. */
const TODAY = (() => {
  const parts = new Intl.DateTimeFormat('en-US', { timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(new Date());
  const get = (t) => parts.find((p) => p.type === t).value;
  return `${get('year')}-${get('month')}-${get('day')}`;
})();
const TODAY_YEAR = Number(TODAY.slice(0, 4));

function utcOf(iso) { const [y, m, d] = iso.split('-').map(Number); return Date.UTC(y, m - 1, d); }
function dateParts(iso) {
  const [y, m, d] = iso.split('-').map(Number);
  return { y, m, d, wd: WEEK[new Date(Date.UTC(y, m - 1, d)).getUTCDay()] };
}
function fmtDate(iso, forceYear) {
  const p = dateParts(iso);
  const y = forceYear || p.y !== TODAY_YEAR ? `${p.y}.` : '';
  return `${y}${p.m}.${p.d}(${p.wd})`;
}
function fmtRangeCompact(row) {
  if (row.start_date === row.end_date) return fmtDate(row.start_date);
  const a = dateParts(row.start_date), b = dateParts(row.end_date);
  const y1 = a.y !== TODAY_YEAR ? `${a.y}.` : '';
  const y2 = (b.y !== a.y || b.y !== TODAY_YEAR) ? `${b.y}.` : '';
  return `${y1}${a.m}.${a.d}(${a.wd}) ~ ${y2}${b.m}.${b.d}(${b.wd})`;
}
function fmtRangeLong(row) {
  if (row.start_date === row.end_date) return fmtDate(row.start_date, true);
  const a = dateParts(row.start_date), b = dateParts(row.end_date);
  return `${a.y}.${a.m}.${a.d}(${a.wd}) ~ ${b.y}.${b.m}.${b.d}(${b.wd})`;
}

function catOf(row) { return row.sub_category === '아파트 행사' ? '아파트 행사' : row.category; }
function catMeta(row) { return CAT_META[catOf(row)] || CAT_META['축제·행사']; }
function isFree(row) { return /^무료/.test(String(row.price || '').trim()); }
function priceLabel(row) {
  const raw = String(row.price ?? '').trim();
  if (raw) return raw;
  return catOf(row) === '아파트 행사' ? '현장 확인' : '요금 확인 필요';
}
function hasCoords(row) {
  return row.lat != null && row.lng != null && Number.isFinite(Number(row.lat)) && Number.isFinite(Number(row.lng));
}

function statusOf(row) {
  if (row.recurrence) return { kind: 'repeat', badge: `반복 · ${row.recurrence}`, cls: 'is-repeat' };
  const s = row.start_date, e = row.end_date;
  if (s > TODAY) {
    const n = Math.round((utcOf(s) - utcOf(TODAY)) / 86400000);
    return { kind: 'soon', badge: `D-${n}`, cls: 'is-soon', days: n };
  }
  if (e < TODAY) return { kind: 'ended', badge: '종료', cls: 'is-ended' };
  if (e === TODAY) return { kind: 'ongoing', badge: '오늘 마감', cls: 'is-last' };
  if (s === TODAY) return { kind: 'ongoing', badge: '오늘 시작', cls: 'is-ongoing' };
  return { kind: 'ongoing', badge: '진행중', cls: 'is-ongoing' };
}

function naverUrl(row) {
  return 'https://map.naver.com/p/search/' + encodeURIComponent(`${row.venue || row.title} ${row.region || ''}`.trim());
}
function kakaoUrl(row) {
  const name = String(row.venue || row.title || '').replace(/,/g, ' ').trim();
  if (hasCoords(row)) return `https://map.kakao.com/link/map/${encodeURIComponent(name)},${row.lat},${row.lng}`;
  return 'https://map.kakao.com/link/search/' + encodeURIComponent(name);
}

const state = {
  rows: [], region: 'all', cat: 'all', conds: new Set(), search: '',
  selectedId: null, markers: new Map(), cluster: null, map: null, userLayer: null, lastFocus: null
};

/* ── 필터 ─────────────────────────────────────────────────────────────── */
function matches(row, skipCat) {
  if (state.region !== 'all' && row.region !== state.region) return false;
  if (!skipCat && state.cat !== 'all' && catOf(row) !== state.cat) return false;
  if (state.conds.has('ongoing')) {
    const k = statusOf(row).kind;
    if (k !== 'ongoing' && k !== 'repeat') return false;
  }
  if (state.conds.has('free') && !isFree(row)) return false;
  const q = state.search.trim().toLocaleLowerCase('ko-KR');
  if (!q) return true;
  const hay = [row.title, row.venue, row.address, row.organizer, row.sub_category].filter(Boolean).join(' ').toLocaleLowerCase('ko-KR');
  return hay.includes(q);
}

function sortRows(rows) {
  return rows.slice().sort((a, b) => {
    const ra = a.recurrence ? 1 : 0, rb = b.recurrence ? 1 : 0;
    if (ra !== rb) return ra - rb;
    if (!ra) {
      return a.end_date.localeCompare(b.end_date) || a.start_date.localeCompare(b.start_date) || a.title.localeCompare(b.title, 'ko');
    }
    return a.title.localeCompare(b.title, 'ko');
  });
}

function visibleRows() { return sortRows(state.rows.filter((row) => matches(row, false))); }

function updateChipCounts() {
  const base = state.rows.filter((row) => matches(row, true));
  const counts = { all: base.length };
  CATS.forEach((c) => { counts[c] = base.filter((row) => catOf(row) === c).length; });
  document.querySelectorAll('[data-cat-n]').forEach((el) => {
    const key = el.getAttribute('data-cat-n');
    el.textContent = String(counts[key] ?? 0);
  });
}

function updateFilterUI() {
  document.querySelectorAll('.seg-b[data-region]').forEach((b) => {
    const on = b.dataset.region === state.region;
    b.classList.toggle('is-on', on);
    b.setAttribute('aria-pressed', String(on));
  });
  document.querySelectorAll('#ev-cat-chips .chip').forEach((b) => {
    b.setAttribute('aria-pressed', String(b.dataset.cat === state.cat));
  });
  document.querySelectorAll('#ev-cond-chips .chip').forEach((b) => {
    b.setAttribute('aria-pressed', String(state.conds.has(b.dataset.cond)));
  });
}

function summaryText(count) {
  const labels = [];
  if (state.region !== 'all') labels.push(`지역 ${state.region}`);
  if (state.cat !== 'all') labels.push(`구분 ${state.cat}`);
  if (state.conds.has('ongoing')) labels.push('진행중');
  if (state.conds.has('free')) labels.push('무료');
  if (state.search.trim()) labels.push(`검색 ‘${state.search.trim()}’`);
  return labels.length
    ? `선택 조건: ${labels.join(' · ')} — ${count}건`
    : `전체 ${count}건 · 마감 임박순으로 정렬했습니다`;
}

function applyFilters() {
  const rows = visibleRows();
  if (state.cluster) {
    state.cluster.clearLayers();
    const markers = rows.map((row) => state.markers.get(row.id)).filter(Boolean);
    if (markers.length) state.cluster.addLayers(markers);
  }
  if (state.selectedId) {
    const sel = state.rows.find((r) => r.id === state.selectedId);
    if (sel && !rows.some((r) => r.id === sel.id)) {
      /* 상세 창을 열어 둔 채 필터가 바뀌어도 창은 그대로 둔다. 목록 선택 표시만 해제 */
    }
  }
  $('#aptBanner').hidden = state.cat !== '아파트 행사';
  $('#results-summary').textContent = summaryText(rows.length);
  if ($('#map-status')) $('#map-status').textContent = `보이는 곳 ${rows.length}곳 · 핀을 누르면 상세 정보가 열립니다.`;
  updateChipCounts();
  updateFilterUI();
  renderRows(rows);
}

/* ── 목록 카드 ────────────────────────────────────────────────────────── */
function badgesHtml(row, st, withRegion) {
  const meta = catMeta(row);
  const sub = row.sub_category && row.sub_category !== catOf(row)
    ? `<span class="ev-subgenre">${esc(row.sub_category)}</span>` : '';
  const region = withRegion ? `<span class="ev-badge region">${esc(row.region)}</span>` : '';
  return `<span class="ev-badge cat ${meta.cls}"><i class="ev-bdot"></i>${esc(catOf(row))}</span>${sub}` +
    `<span class="ev-badge org ${row.organizer_type === '공공' ? 'is-public' : 'is-private'}">${esc(row.organizer_type)}</span>` + region +
    `<span class="ev-badge status ${st.cls}">${esc(st.badge)}</span>`;
}

function cardHtml(row) {
  const st = statusOf(row);
  const meta = catMeta(row);
  const priceText = priceLabel(row);
  const priceCls = row.price && String(row.price).trim() ? 'is-price' : 'is-missing';
  const when = fmtRangeCompact(row) + (row.recurrence ? ` · ${row.recurrence}` : '');
  const book = row.booking_url
    ? `<a class="ev-link is-book" href="${esc(row.booking_url)}" target="_blank" rel="noopener noreferrer">예매하기 ↗</a>` : '';
  return `<article class="ev-card${row.id === state.selectedId ? ' is-selected' : ''}" tabindex="0" role="button" data-id="${esc(row.id)}" aria-label="${esc(row.title)}, ${esc(catOf(row))}, ${esc(st.badge)}">
    <div class="ev-card-top">${badgesHtml(row, st)}</div>
    <h3 class="ev-title">${esc(row.title)}</h3>
    <div class="ev-lines">
      <p class="ev-line"><span class="ev-k">일시</span><span class="ev-v">${esc(when)}</span></p>
      <p class="ev-line is-where"><span class="ev-k">장소</span><span class="ev-v">${esc(row.venue)}</span></p>
      <p class="ev-line ${priceCls}"><span class="ev-k">관람료</span><span class="ev-v">${esc(priceText)}</span></p>
    </div>
    <div class="ev-card-actions">
      <a class="ev-link" href="${esc(row.official_url)}" target="_blank" rel="noopener noreferrer">공식 안내 ↗</a>${book}
    </div>
  </article>`;
}

function renderRows(rows) {
  const list = $('#result-list');
  if (!rows.length) {
    list.innerHTML = '<div class="empty-results">조건에 맞는 공연·행사가 없어요.<br>필터를 조금 풀거나 검색어를 바꿔 보세요.</div>';
    return;
  }
  list.innerHTML = rows.map(cardHtml).join('');
  list.scrollTop = 0;
  list.querySelectorAll('.ev-card').forEach((card) => {
    card.addEventListener('click', (e) => {
      if (e.target.closest('a')) return;
      selectEvent(card.dataset.id, { openSheet: true, fromList: true });
    });
    card.addEventListener('keydown', (e) => {
      if (e.key !== 'Enter' && e.key !== ' ') return;
      if (e.target.closest('a')) return;
      e.preventDefault();
      selectEvent(card.dataset.id, { openSheet: true, fromList: true });
    });
  });
}

function highlightSelectedRow() {
  document.querySelectorAll('.ev-card').forEach((card) => card.classList.toggle('is-selected', card.dataset.id === state.selectedId));
}

/* ── 지도 ─────────────────────────────────────────────────────────────── */
function markerIcon(row, selected) {
  const meta = catMeta(row);
  return L.divIcon({
    className: '',
    html: `<span class="ev-marker ${meta.cls}${selected ? ' is-selected' : ''}" aria-hidden="true"><span>${meta.glyph}</span></span>`,
    iconSize: [30, 37], iconAnchor: [15, 34], popupAnchor: [0, -28]
  });
}

function makeMarker(row) {
  const marker = L.marker([Number(row.lat), Number(row.lng)], {
    icon: markerIcon(row, false), title: row.title, alt: row.title, riseOnHover: true
  });
  marker.on('click', () => selectEvent(row.id, { openSheet: true }));
  return marker;
}

function fitTo(rows) {
  if (!state.map) return;
  const pts = rows.filter(hasCoords).map((r) => [Number(r.lat), Number(r.lng)]);
  if (pts.length) state.map.fitBounds(L.latLngBounds(pts), { padding: [30, 30], maxZoom: 12 });
}

function initMap() {
  state.map = L.map('ev-map', { center: [36.815, 127.15], zoom: 11, zoomControl: true, maxZoom: 20, preferCanvas: false });
  if (typeof window.maplibreGL === 'function') window.maplibreGL({ style: STYLE_URL }).addTo(state.map);
  else L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxNativeZoom: 19, maxZoom: 20, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>' }).addTo(state.map);
  state.map.createPane('evPane');
  state.map.getPane('evPane').style.zIndex = 640;
  state.cluster = L.markerClusterGroup({
    maxClusterRadius: 44, disableClusteringAtZoom: 17, spiderfyOnMaxZoom: true,
    chunkedLoading: true, showCoverageOnHover: false, clusterPane: 'evPane'
  });
  state.map.addLayer(state.cluster);
  state.userLayer = L.layerGroup().addTo(state.map);
  state.rows.forEach((row) => {
    if (!hasCoords(row)) return;
    const marker = makeMarker(row);
    state.markers.set(row.id, marker);
    state.cluster.addLayer(marker);
  });
  fitTo(state.rows);
  window.setTimeout(() => state.map && state.map.invalidateSize(), 280);
  window.setTimeout(() => state.map && state.map.invalidateSize(), 900);
}

/* ── 선택 · 상세 패널/바텀시트 ─────────────────────────────────────────── */
function selectEvent(id, opts = {}) {
  const row = state.rows.find((r) => r.id === id);
  if (!row) return;
  if (state.selectedId && state.selectedId !== id) {
    const prevRow = state.rows.find((r) => r.id === state.selectedId);
    const prevMarker = state.markers.get(state.selectedId);
    if (prevRow && prevMarker) prevMarker.setIcon(markerIcon(prevRow, false));
  }
  state.selectedId = id;
  highlightSelectedRow();
  const marker = state.markers.get(id);
  if (marker) {
    marker.setIcon(markerIcon(row, true));
    if (opts.fromList && state.cluster) {
      try {
        state.cluster.zoomToShowLayer(marker, () => {
          if (state.selectedId === id) marker.setIcon(markerIcon(row, true));
        });
      } catch (err) { /* 클러스터에 없는 마커면 그냥 둔다 */ }
    }
  }
  if (opts.openSheet) openSheet(row);
}

function missingParts(row) {
  const parts = String(row.missing_note || '').split(/;\s*/).filter(Boolean);
  const pick = (key) => parts.filter((p) => new RegExp('^' + key + '\\s*:', 'i').test(p)).map((p) => p.replace(new RegExp('^' + key + '\\s*:\\s*', 'i'), '')).join(' ');
  const rest = parts.filter((p) => !/^(price|age_limit)\s*:/i.test(p)).join(' ');
  return { price: pick('price'), age: pick('age_limit'), rest };
}

function sheetContent(row) {
  const st = statusOf(row);
  const miss = missingParts(row);
  const hasPrice = row.price && String(row.price).trim();
  const priceValue = priceLabel(row);
  const isOfficial = row.link_type === '공식';
  const ageValue = row.age_limit && String(row.age_limit).trim() ? row.age_limit : '원문에 표기 없음';
  const whenSub = [];
  if (row.time_info) whenSub.push(`<span class="ev-fsub">${esc(row.time_info)}</span>`);
  if (row.date_note) whenSub.push(`<span class="ev-fmiss">${esc(row.date_note)}</span>`);

  const body = `
    ${row.summary ? `<p class="ev-lede">${esc(row.summary)}</p>` : ''}
    <div class="ev-detail-grid">
      <div class="ev-field wide">
        <span class="ev-flabel">일시·기간</span>
        <span class="ev-fvalue">${esc(fmtRangeLong(row))}</span>
        ${whenSub.join('')}
      </div>
      <div class="ev-field wide">
        <span class="ev-flabel">장소</span>
        <span class="ev-fvalue">${esc(row.venue)}</span>
        ${row.address ? `<span class="ev-fsub">${esc(row.address)}</span>` : ''}
        <div class="ev-maplinks">
          <a class="ev-mapbtn is-naver" href="${esc(naverUrl(row))}" target="_blank" rel="noopener noreferrer">네이버 지도 ↗</a>
          <a class="ev-mapbtn is-kakao" href="${esc(kakaoUrl(row))}" target="_blank" rel="noopener noreferrer">카카오맵 ↗</a>
        </div>
      </div>
      <div class="ev-field">
        <span class="ev-flabel">관람료</span>
        <span class="ev-fvalue${hasPrice ? '' : ' is-missing'}">${esc(priceValue)}</span>
        ${miss.price ? `<span class="ev-fmiss">${esc(miss.price)}</span>` : ''}
      </div>
      <div class="ev-field">
        <span class="ev-flabel">관람 연령</span>
        <span class="ev-fvalue${row.age_limit ? '' : ' is-missing'}">${esc(ageValue)}</span>
        ${miss.age ? `<span class="ev-fmiss">${esc(miss.age)}</span>` : ''}
      </div>
      <div class="ev-field wide">
        <span class="ev-flabel">주최·주관</span>
        <span class="ev-fvalue">${esc(row.organizer || '원문에 표기 없음')}</span>
      </div>
    </div>
    ${miss.rest ? `<p class="ev-fmiss">${esc(miss.rest)}</p>` : ''}
    ${row.note ? `<div class="ev-note"><b>주의 메모</b>${esc(row.note)}</div>` : ''}
    <div class="ev-src">
      <b>출처</b> ${esc(row.source_name || '출처 미표기')}<br>
      ${isOfficial ? '공식 페이지 확인' : '재정리 페이지 확인'} · 확인일 ${esc(row.verified_at || '미표기')}
    </div>`;

  const book = row.booking_url
    ? `<a class="ev-cta is-book" href="${esc(row.booking_url)}" target="_blank" rel="noopener noreferrer">예매하기 ↗</a>` : '';
  const bookingNote = row.booking_url && /403/.test(String(row.booking_link_status || ''))
    ? '<p class="ev-cta-note">예매 페이지 보안 설정으로 일부 환경에서 바로 안 열릴 수 있어요. 열리지 않으면 공식 안내 페이지에서 예매처를 확인해 주세요.</p>' : '';
  const foot = `
    <div class="ev-cta-row">
      <a class="ev-cta is-official" href="${esc(row.official_url)}" target="_blank" rel="noopener noreferrer">공식 안내 ↗</a>${book}
    </div>
    ${bookingNote}
    <p class="ev-cta-src"><span>출처 표기</span><span class="ev-src-chip">${esc(isOfficial ? '공식' : '재정리')}</span><span>· ${esc(isOfficial ? '주최·주관 기관 공식 페이지' : '공식 공고·안내를 정리한 페이지')} · ${esc(row.verified_at || '확인일 미표기')} 확인</span></p>`;

  return { badges: badgesHtml(row, st, true), title: row.title, body, foot };
}

function openSheet(row) {
  const data = sheetContent(row);
  $('#evSheetBadges').innerHTML = data.badges;
  $('#evSheetTitle').textContent = data.title;
  $('#evSheetBody').innerHTML = data.body;
  $('#evSheetFoot').innerHTML = data.foot;
  $('#evSheetBody').scrollTop = 0;
  state.lastFocus = document.activeElement;
  const sheet = $('#evSheet');
  sheet.hidden = false;
  document.body.classList.add('ev-sheet-open');
  window.setTimeout(() => { const card = $('#evSheetCard'); if (card) card.focus({ preventScroll: true }); }, 40);
}

function closeSheet() {
  const sheet = $('#evSheet');
  if (sheet.hidden) return;
  sheet.hidden = true;
  document.body.classList.remove('ev-sheet-open');
  if (state.lastFocus && state.lastFocus.focus) { try { state.lastFocus.focus(); } catch (err) { /* ignore */ } }
}

/* ── 필터 컨트롤 연결 ─────────────────────────────────────────────────── */
function wireControls() {
  document.querySelectorAll('.seg-b[data-region]').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.region = btn.dataset.region;
      applyFilters();
      fitTo(visibleRows());
    });
  });
  document.querySelectorAll('#ev-cat-chips .chip').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.cat = btn.dataset.cat;
      applyFilters();
      fitTo(visibleRows());
      if (state.cat !== '아파트 행사') closeSheetIfApt();
    });
  });
  document.querySelectorAll('#ev-cond-chips .chip').forEach((btn) => {
    btn.addEventListener('click', () => {
      const key = btn.dataset.cond;
      if (state.conds.has(key)) state.conds.delete(key); else state.conds.add(key);
      applyFilters();
    });
  });
  $('#ev-search').addEventListener('input', (e) => { state.search = e.target.value; applyFilters(); });
  $('#locate-me').addEventListener('click', () => {
    if (!navigator.geolocation) { $('#map-status').textContent = '이 브라우저는 현재 위치를 지원하지 않습니다.'; return; }
    $('#map-status').textContent = '현재 위치를 확인하고 있어요…';
    navigator.geolocation.getCurrentPosition((p) => {
      const ll = [p.coords.latitude, p.coords.longitude];
      state.userLayer.clearLayers();
      if (Number.isFinite(p.coords.accuracy) && p.coords.accuracy > 0) {
        L.circle(ll, { radius: p.coords.accuracy, color: '#4d8177', weight: 1, fillColor: '#4d8177', fillOpacity: .12 }).addTo(state.userLayer);
      }
      L.circleMarker(ll, { radius: 7, color: '#fffefa', weight: 2, fillColor: '#2f6b53', fillOpacity: 1, title: '내 위치' }).addTo(state.userLayer);
      state.map.flyTo(ll, 14, { duration: .65 });
      $('#map-status').textContent = '내 위치로 이동했어요. 위치는 이 기기에서만 사용합니다.';
    }, () => { $('#map-status').textContent = '위치 권한을 허용하면 현재 위치로 이동할 수 있어요.'; }, { enableHighAccuracy: false, timeout: 8000, maximumAge: 300000 });
  });
  $('#evSheetClose').addEventListener('click', closeSheet);
  document.querySelectorAll('[data-sheet-close]').forEach((el) => el.addEventListener('click', closeSheet));
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !$('#evSheet').hidden) { e.preventDefault(); closeSheet(); }
  });
}

function closeSheetIfApt() {
  const sheet = $('#evSheet');
  if (sheet.hidden) return;
  const sel = state.rows.find((r) => r.id === state.selectedId);
  if (sel && catOf(sel) === '아파트 행사') closeSheet();
}

function updateHeroStats() {
  const rows = state.rows;
  const total = rows.length;
  const cheonan = rows.filter((r) => r.region === '천안').length;
  const asan = rows.filter((r) => r.region === '아산').length;
  const free = rows.filter(isFree).length;
  const set = (sel, text) => { const el = $(sel); if (el) el.textContent = text; };
  set('#evHeroTotal', String(total));
  set('#evStatTotal', `총 ${total}건`);
  set('#evStatRegion', `천안 ${cheonan} · 아산 ${asan}`);
  set('#evStatFree', `무료 ${free}건`);
}

async function start() {
  wireControls();
  try {
    const res = await fetch(DATA_URL, { cache: 'no-cache' });
    if (!res.ok) throw new Error(`행사 데이터 응답 ${res.status}`);
    const data = await res.json();
    const all = Array.isArray(data) ? data : (data.items || data.events || []);
    /* 종료일(end_date)가 오늘(Asia/Seoul)보다 이전인 행사는 기본 목록·지도에서 숨긴다. */
    state.rows = all.filter((row) => !row.end_date || row.end_date >= TODAY);
    updateHeroStats();
    initMap();
    applyFilters();
  } catch (err) {
    console.error('공연·행사 자료를 불러오지 못했습니다.', err);
    $('#result-list').innerHTML = '<div class="empty-results">공연·행사 자료를 불러오지 못했어요.<br>페이지를 새로고침해 주세요.</div>';
    $('#results-summary').textContent = '공연·행사 자료를 불러오지 못했습니다.';
    $('#map-status').textContent = '공연·행사 데이터 연결을 확인해 주세요.';
  }
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start, { once: true });
else start();
