/* 천안·아산 착한가격업소 · 온누리상품권 지도 */
(() => {
  'use strict';

  // ── 설정 ───────────────────────────────────────────────
  // 온누리상품권 디지털(앱) 충전 할인율. 2026-12-03 확인값 7%.
  // (10%는 2026-11-02~06 특별할인 종료, 2027년 전통시장 개편안 5%+5%)
  const ONNURI_RATE = 7;
  const CHAKHAN_RATE = 15;

  const S = {
    benefit: 'all',      // all | chakhan | onnuri
    city: 'all',         // all | 천안시 | 아산시
    cat: 'all',
    q: '',
    near: false,
    pos: null,
    active: null,
    openZone: null,
    zoneFilter: {},      // zoneId -> {q, digital, limit}
    mapMode: 'map'
  };

  let DATA, STORES, ZONES;
  let map, storeLayer, zoneLayer, userLayer;
  const markers = new Map();   // id -> marker
  let didFit = false;

  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const nf = new Intl.NumberFormat('ko-KR');

  const esc = (s) => String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');

  const won = (n) => n == null ? '' : nf.format(n) + '원';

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

  // ── 지도 ───────────────────────────────────────────────
  function initMap() {
    map = L.map('map', {
      center: [36.815, 127.11], zoom: 11,
      scrollWheelZoom: true, zoomControl: true, attributionControl: true
    });
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19, crossOrigin: true,
      attribution: '지도 © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> 기여자'
    }).addTo(map);

    storeLayer = L.markerClusterGroup({
      maxClusterRadius: 44,
      disableClusteringAtZoom: 17,
      showCoverageOnHover: false,
      spiderfyOnMaxZoom: true,
      iconCreateFunction(c) {
        const n = c.getChildCount();
        const size = n < 10 ? 30 : n < 50 ? 34 : 40;
        return L.divIcon({
          html: `<div class="cluster" style="width:${size}px;height:${size}px">${n}</div>`,
          className: '', iconSize: [size, size]
        });
      }
    });
    map.createPane('zonePane');
    map.getPane('zonePane').style.zIndex = 610;
    zoneLayer = L.markerClusterGroup({
      clusterPane: 'zonePane',
      maxClusterRadius: 46,
      disableClusteringAtZoom: 14,
      showCoverageOnHover: false,
      iconCreateFunction(c) {
        const n = c.getChildCount();
        const size = n < 10 ? 32 : 38;
        return L.divIcon({
          html: `<div class="cluster cluster--zone" title="온누리 구역 ${n}곳" style="width:${size}px;height:${size}px">${n}</div>`,
          className: '', iconSize: [size, size]
        });
      }
    });
    userLayer = L.layerGroup();
    map.addLayer(zoneLayer); map.addLayer(storeLayer); map.addLayer(userLayer);

    map.on('click', () => setActive(null));
    map.on('zoomend moveend', hideHintSoon);
  }

  function hideHintSoon() { $('#mapHint')?.classList.add('is-hidden'); }

  function measureControls() {
    const h = $('#controls')?.offsetHeight || 150;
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
      html: `<span>${z.n}</span>`,
      iconSize: [30, 22], iconAnchor: [15, 11], popupAnchor: [0, -11]
    });
  }

  // ── 필터 ───────────────────────────────────────────────
  function matchText(hay, q) { return hay.toLowerCase().includes(q); }

  function filteredStores() {
    const q = S.q.trim().toLowerCase();
    return STORES.filter(s => {
      if (S.benefit === 'onnuri') return false;
      if (S.city !== 'all' && s.city !== S.city) return false;
      if (S.cat !== 'all' && s.cat !== S.cat) return false;
      if (!q) return true;
      return matchText(`${s.name} ${s.dong} ${s.menu} ${s.addr} ${s.induty} ${s.city}`, q);
    });
  }

  function zoneMatches(z, q) {
    if (!q) return true;
    if (matchText(`${z.name} ${z.addr} ${z.items} ${z.cat} ${z.city}`, q)) return true;
    return z.shops.some(s => matchText(s.n, q));
  }

  function filteredZones() {
    const q = S.q.trim().toLowerCase();
    return ZONES.filter(z => {
      if (S.benefit === 'chakhan') return false;
      if (S.city !== 'all' && z.city !== S.city) return false;
      return zoneMatches(z, q);
    });
  }

  function sortItems(arr) {
    if (S.near && S.pos) {
      return arr.slice().sort((a, b) => distTo(a) - distTo(b));
    }
    return arr.slice().sort((a, b) => a.name.localeCompare(b.name, 'ko'));
  }

  // ── 렌더 ───────────────────────────────────────────────
  function render() {
    const stores = sortItems(filteredStores());
    const zones = sortItems(filteredZones());

    renderList(stores, zones);
    renderMarkers(stores, zones);
    renderResultLine(stores, zones);
    renderChipCounts();
  }

  function renderNotice() {
    const c = DATA.meta.counts;
    $('#notice').innerHTML = `<b>천안 15%</b> 천안사랑카드 가맹 등록 착한가격업소 154곳 대상(12.31까지) · `
      + `<b>아산 15%</b> 아산페이 기본 10% + 5%(예산 소진 시 조기 종료) · `
      + `<b>온누리</b> 구역 안 모든 점포가 가맹점은 아닙니다`;
  }

  function renderChipCounts() {
    const cityStores = STORES.filter(s => S.city === 'all' || s.city === S.city);
    const cityZones = ZONES.filter(z => S.city === 'all' || z.city === S.city);
    $('#nChakhan').textContent = nf.format(cityStores.length);
    $('#nOnnuri').textContent = nf.format(cityZones.length) + '구역';
  }

  function renderResultLine(stores, zones) {
    const bits = [];
    if (S.benefit !== 'onnuri') bits.push(`<b>착한가격업소 ${nf.format(stores.length)}</b>곳`);
    if (S.benefit !== 'chakhan') bits.push(`<b>온누리 구역 ${nf.format(zones.length)}</b>곳`);
    let line = bits.join(' · ');
    if (S.q) line += ` — ‘${esc(S.q)}’ 검색`;
    if (S.near && S.pos) line += ' · 가까운 순';
    $('#resultLine').innerHTML = line || '표시할 곳이 없습니다';
  }

  function storeCard(s) {
    const d = distTo(s);
    const both = !!s.onnuri;
    const badges = [];
    badges.push(`<span class="badge ${both ? 'badge--both' : 'badge--chakhan'}">${both ? '중복 · ' : ''}지역화폐 최대 ${CHAKHAN_RATE}%</span>`);
    if (both) badges.push('<span class="badge badge--onnuri">온누리</span>');
    if (s.price == null) badges.push('<span class="badge badge--paper">가격 미확인</span>');

    const nav = naverUrl(s.name, s.addr);
    const kakao = kakaoUrl(s.name, s.lat, s.lng);
    const tel = s.tel ? `tel:${s.tel.replace(/[^0-9+]/g, '')}` : '';

    return `
    <article class="card${S.active === s.id ? ' is-active' : ''}" data-id="${s.id}" data-kind="store">
      <div class="card-main" role="button" tabindex="0" data-focus="${s.id}">
        <div class="c-top">
          <h3 class="c-name">${esc(s.name)}</h3>${badges.join('')}
        </div>
        <p class="c-sub">${esc(s.induty.replace(/_/g, ' '))}${s.dong ? ' · ' + esc(s.dong) : ''} · ${esc(s.pay)}</p>
        <p class="c-meta"><span>${esc(s.addr)}</span>${d != null ? `<span class="c-dist">${fmtDist(d)}</span>` : ''}</p>
        <div class="c-price">${s.price != null ? won(s.price) : '—'}<small>${esc(s.menu || '대표메뉴')}</small></div>
      </div>
      <div class="card-acts">
        <a class="act act--nav" href="${nav}" target="_blank" rel="noopener">네이버 지도</a>
        <a class="act act--kakao" href="${kakao}" target="_blank" rel="noopener">카카오 길찾기</a>
        ${tel ? `<a class="act act--tel" href="${tel}" aria-label="전화"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6.6 10.8c1.4 2.8 3.8 5.1 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.1.4 2.3.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1C10.6 21 3 13.4 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.2.2 2.4.6 3.6.1.3 0 .7-.2 1l-2.3 2.2z"/></svg></a>` : ''}
      </div>
      ${s.onnuri ? `<div class="zone-body"><div class="zone-summary"><button class="zs" data-open-zone="${s.onnuri.zoneId}" style="border:0;cursor:pointer;font-family:inherit">온누리 명단에 같은 이름 · <b>${esc(s.onnuri.zone)}</b> (${s.onnuri.dist}m) →</button></div></div>` : ''}
    </article>`;
  }

  function zoneCard(z) {
    const d = distTo(z);
    const f = S.zoneFilter[z.id] || { q: '', digital: false, limit: 40 };
    const open = S.openZone === z.id;
    const nav = naverUrl(z.name, z.addr);
    const kakao = kakaoUrl(z.name, z.lat, z.lng);
    return `
    <article class="card card--zone${S.active === z.id ? ' is-active' : ''}" data-id="${z.id}" data-kind="zone">
      <div class="card-main" role="button" tabindex="0" data-zone="${z.id}">
        <div class="c-top">
          <h3 class="c-name">${esc(z.name)}</h3>
          <span class="badge badge--onnuri">온누리</span>
          ${z.hasChakhan ? '<span class="badge badge--both">착한가격 포함</span>' : ''}
        </div>
        <p class="c-sub">${esc(z.cat)} · ${esc(z.addr)}</p>
        <p class="c-meta"><span>디지털(앱) 가맹 ${nf.format(z.nd)}곳</span>${d != null ? `<span class="c-dist">${fmtDist(d)}</span>` : ''}</p>
        <div class="c-price">${nf.format(z.n)}<small>가맹점</small></div>
      </div>
      <div class="card-acts">
        <button class="act" data-zone="${z.id}">${open ? '접기' : '점포 목록'}</button>
        <a class="act act--nav" href="${nav}" target="_blank" rel="noopener">네이버 지도</a>
        <a class="act act--kakao" href="${kakao}" target="_blank" rel="noopener">카카오 길찾기</a>
      </div>
      ${open ? zoneBody(z, f) : ''}
    </article>`;
  }

  function zoneBody(z, f) {
    return `
    <div class="zone-body">
      <div class="zone-summary">
        <span class="zs">가맹점 <b>${nf.format(z.n)}</b>곳</span>
        <span class="zs">디지털(앱) <b>${nf.format(z.nd)}</b>곳</span>
        <span class="zs">${esc(z.cat)}</span>
      </div>
      <div class="zone-tools">
        <input type="search" placeholder="이 구역에서 점포명·품목 검색" value="${esc(f.q)}" data-zsearch="${z.id}">
        <button class="toggle${f.digital ? ' is-on' : ''}" data-ztoggle="${z.id}">디지털만</button>
      </div>
      <div class="zone-listwrap" data-zlist="${z.id}">${zoneShopList(z, f)}</div>
      <p class="zs" style="margin:8px 0 0;background:none;padding:0;color:#8b93a1">가맹점 명단은 2026-07-31 기준입니다. 구역 안 모든 점포가 가맹점은 아닙니다.</p>
    </div>`;
  }

  function zoneShopList(z, f) {
    const q = f.q.trim().toLowerCase();
    let list = z.shops;
    if (f.digital) list = list.filter(s => s.d);
    if (q) list = list.filter(s => matchText(s.n, q) || matchText(s.i || '', q));
    const shown = list.slice(0, f.limit);
    const restN = list.length - shown.length;
    const rows = shown.map(s => `
      <li><span class="sn">${esc(s.n)}</span>
        <span class="badge ${s.d ? 'badge--digital' : 'badge--paper'}">${s.d ? '디지털' : '지류만'}</span>
        <span class="si">${esc(s.i || '')}</span></li>`).join('');
    return `<ul class="shop-list">${rows || '<li>조건에 맞는 점포가 없습니다</li>'}</ul>`
      + (restN > 0 ? `<button class="shop-more" data-zmore="${z.id}">${restN}곳 더 보기</button>` : '');
  }

  function renderList(stores, zones) {
    const el = $('#list');
    let html = '';
    if (S.benefit !== 'onnuri' && stores.length) {
      html += `<div class="sec"><h2>착한가격업소</h2><span class="cnt">${nf.format(stores.length)}곳 · 지역화폐 ${CHAKHAN_RATE}%</span></div>`;
      html += stores.map(storeCard).join('');
    }
    if (S.benefit !== 'chakhan' && zones.length) {
      html += `<div class="sec"><h2>온누리상품권 구역</h2><span class="cnt">${nf.format(zones.length)}곳 · 가맹점 ${nf.format(zones.reduce((a, z) => a + z.n, 0))}곳</span></div>`;
      html += zones.map(zoneCard).join('');
    }
    if (!html) {
      html = `<div class="empty"><b>조건에 맞는 곳이 없습니다.</b><br>검색어를 줄이거나 필터를 ‘전체’로 바꿔 보세요.</div>`;
    }
    el.innerHTML = html;
  }

  function renderMarkers(stores, zones) {
    zoneLayer.clearLayers();
    storeLayer.clearLayers();
    markers.clear();

    zones.forEach(z => {
      const m = L.marker([z.lat, z.lng], { icon: zoneIcon(z), title: z.name, pane: 'zonePane' });
      m.bindPopup(zonePopup(z), { maxWidth: 300, minWidth: 260 });
      m.__id = z.id;
      m.addTo(zoneLayer);
      markers.set(z.id, m);
    });

    stores.forEach(s => {
      const m = L.marker([s.lat, s.lng], { icon: storeIcon(s), title: s.name });
      m.bindPopup(storePopup(s), { maxWidth: 300, minWidth: 260 });
      m.__id = s.id;
      m.addTo(storeLayer);
      markers.set(s.id, m);
    });

    if (!didFit) { fitAll(stores, zones); didFit = true; }
  }

  function fitAll(stores, zones) {
    const pts = [...stores, ...zones].map(o => [o.lat, o.lng]);
    if (!pts.length) return;
    if (pts.length === 1) { map.setView(pts[0], 16); return; }
    map.fitBounds(L.latLngBounds(pts), { padding: [34, 34], maxZoom: 15 });
  }

  function storePopup(s) {
    return `
    <div class="pop">
      <h3>${esc(s.name)}</h3>
      <div class="p-badges">
        <span class="badge ${s.onnuri ? 'badge--both' : 'badge--chakhan'}">지역화폐 최대 ${CHAKHAN_RATE}%</span>
        ${s.onnuri ? '<span class="badge badge--onnuri">온누리 가맹</span>' : ''}
      </div>
      <p class="p-sub">${esc(s.induty.replace(/_/g, ' '))}${s.dong ? ' · ' + esc(s.dong) : ''}</p>
      <div class="p-row"><span>대표메뉴</span><b>${esc(s.menu || '—')}${s.price != null ? ' ' + won(s.price) : ''}</b></div>
      <div class="p-row"><span>주소</span><b>${esc(s.addr)}</b></div>
      ${s.tel ? `<div class="p-row"><span>전화</span><b>${esc(s.tel)}</b></div>` : ''}
      <div class="p-acts">
        <a class="act act--nav" href="${naverUrl(s.name, s.addr)}" target="_blank" rel="noopener">네이버</a>
        <a class="act act--kakao" href="${kakaoUrl(s.name, s.lat, s.lng)}" target="_blank" rel="noopener">카카오 길찾기</a>
        ${s.tel ? `<a class="act act--tel" href="tel:${s.tel.replace(/[^0-9+]/g, '')}" aria-label="전화"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6.6 10.8c1.4 2.8 3.8 5.1 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.1.4 2.3.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1C10.6 21 3 13.4 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.2.2 2.4.6 3.6.1.3 0 .7-.2 1l-2.3 2.2z"/></svg></a>` : ''}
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
      </div>
      <p class="p-sub">${esc(z.cat)} · ${esc(z.addr)}</p>
      <div class="p-row"><span>가맹점</span><b>${nf.format(z.n)}곳 (디지털 ${nf.format(z.nd)}곳)</b></div>
      <div class="p-acts">
        <button class="act" data-open-zone="${z.id}">점포 목록 보기</button>
        <a class="act act--nav" href="${naverUrl(z.name, z.addr)}" target="_blank" rel="noopener">네이버</a>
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
    const isStore = STORES.some(s => s.id === id);
    const ll = m.getLatLng();
    const zoom = Math.max(map.getZoom(), isStore ? 17 : 15);
    map.flyTo(ll, zoom, { duration: .6 });

    const open = () => { try { m.openPopup(); } catch (e) { /* noop */ } };
    map.once('moveend', () => setTimeout(open, 120));
    // 애니메이션이 중단된 경우를 위한 안전장치
    setTimeout(() => { if (!m.isPopupOpen || !m.isPopupOpen()) open(); }, 1100);

    if (window.innerWidth <= 900) {
      document.body.classList.remove('map-large');
      $('#map').scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  function setActive(id) {
    S.active = id;
    $$('.card.is-active').forEach(c => c.classList.remove('is-active'));
    if (id) $(`.card[data-id="${id}"]`)?.classList.add('is-active');
  }

  function expandZone(id, scroll = false) {
    const z = ZONES.find(x => x.id === id);
    if (!z) return;
    if (!S.zoneFilter[id]) S.zoneFilter[id] = { q: '', digital: false, limit: 40 };
    const opening = S.openZone !== id;
    S.openZone = opening ? id : null;
    if (opening && S.benefit === 'chakhan') { S.benefit = 'all'; syncChips(); }
    render();
    if (opening && scroll) {
      $(`.card[data-id="${id}"]`)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
    if (opening) focusOn(id);
  }

  function updateZone(id, patch, listOnly = false) {
    S.zoneFilter[id] = Object.assign({ q: '', digital: false, limit: 40 }, S.zoneFilter[id], patch);
    if (patch.q !== undefined) S.zoneFilter[id].limit = 40;
    const z = ZONES.find(x => x.id === id);
    const wrap = document.querySelector(`[data-zlist="${id}"]`);
    if (wrap && z) { wrap.innerHTML = zoneShopList(z, S.zoneFilter[id]); return; }
    const card = document.querySelector(`.card[data-id="${id}"]`);
    const body = card && card.querySelector('.zone-body');
    if (body && z) body.outerHTML = zoneBody(z, S.zoneFilter[id]);
  }

  function bindEvents() {
    document.addEventListener('click', (ev) => {
      const focusBtn = ev.target.closest('[data-focus]');
      if (focusBtn) { focusOn(focusBtn.dataset.focus); return; }

      const zbtn = ev.target.closest('[data-zone]');
      if (zbtn) { ev.preventDefault(); expandZone(zbtn.dataset.zone, true); return; }

      const openZ = ev.target.closest('[data-open-zone]');
      if (openZ) { map.closePopup(); expandZone(openZ.dataset.openZone, true); return; }

      const zt = ev.target.closest('[data-ztoggle]');
      if (zt) {
        const id = zt.dataset.ztoggle;
        const on = !(S.zoneFilter[id] || {}).digital;
        updateZone(id, { digital: on }, true);
        zt.classList.toggle('is-on', on);
        return;
      }
      const zm = ev.target.closest('[data-zmore]');
      if (zm) {
        const id = zm.dataset.zmore;
        updateZone(id, { limit: (S.zoneFilter[id] || {}).limit + 60 }, true);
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
      if (zs) { updateZone(zs.dataset.zsearch, { q: zs.value }, true); return; }
      if (ev.target.id === 'q') {
        S.q = ev.target.value;
        $('#qClear').hidden = !S.q;
        clearTimeout(bindEvents._t);
        bindEvents._t = setTimeout(() => { render(); didFit = false; fitAll(sortItems(filteredStores()), sortItems(filteredZones())); }, 180);
      }
    });

    $$('.chip').forEach(b => b.addEventListener('click', () => {
      S.benefit = b.dataset.benefit;
      syncChips();
      render(); fitAll(sortItems(filteredStores()), sortItems(filteredZones()));
    }));

    $$('.seg-b').forEach(b => b.addEventListener('click', () => {
      S.city = b.dataset.city;
      $$('.seg-b').forEach(x => x.classList.toggle('is-on', x === b));
      render(); fitAll(sortItems(filteredStores()), sortItems(filteredZones()));
    }));

    $('#cat').addEventListener('change', (e) => {
      S.cat = e.target.value;
      render(); fitAll(sortItems(filteredStores()), sortItems(filteredZones()));
    });

    $('#qClear').addEventListener('click', () => {
      S.q = ''; $('#q').value = ''; $('#qClear').hidden = true;
      render(); fitAll(sortItems(filteredStores()), sortItems(filteredZones()));
    });

    $('#near').addEventListener('click', locate);

    $('#viewToggle').addEventListener('click', () => {
      const large = document.body.classList.toggle('map-large');
      $('#viewToggle').textContent = large ? '목록 보기' : '지도 크게';
      setTimeout(() => {
        measureControls();
        map.invalidateSize();
        if (large) fitAll(sortItems(filteredStores()), sortItems(filteredZones()));
      }, 80);
    });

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
      (err) => {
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
      <span class="stat stat--chakhan"><b>${nf.format(c.stores)}</b>곳 착한가격업소</span>
      <span class="stat stat--onnuri"><b>${nf.format(c.zones)}</b>구역 온누리 가맹</span>
      <span class="stat"><b>${nf.format(c.onnuriShops)}</b>점포 가맹 명단</span>
      <span class="stat"><b>${nf.format(c.overlap)}</b>곳 두 혜택 중복</span>`;
  }

  function renderNotes() {
    const m = DATA.meta;
    const src = m.sources.map(s =>
      `<li>${esc(s.name)} — 기준일 ${esc(s.asOf)} · <a href="${s.url}" target="_blank" rel="noopener">원문</a></li>`).join('');
    $('#notesBody').innerHTML = `
      <ul>
        <li><b>착한가격업소 ${nf.format(m.counts.stores)}곳</b> (천안 ${m.counts.storesCheonan} · 아산 ${m.counts.storesAsan}) — 행정안전부 공개 좌표·대표메뉴·가격 그대로.</li>
        <li><b>온누리 구역 ${nf.format(m.counts.zones)}곳 · 가맹점 ${nf.format(m.counts.onnuriShops)}곳</b> (천안 ${m.counts.zonesCheonan}구역/${nf.format(m.counts.onnuriShopsCheonan)}곳 · 아산 ${m.counts.zonesAsan}구역/${nf.format(m.counts.onnuriShopsAsan)}곳, 디지털 가능 ${nf.format(m.counts.onnuriDigital)}곳) — 원본에 점포 주소가 없어 구역 단위로 표시.</li>
        <li>${esc(m.notes[0])}</li>
        <li>${esc(m.notes[1])}</li>
        <li>온누리 디지털(앱) 할인은 <b>2026-12 현재 ${ONNURI_RATE}%</b>(월 100만원 한도)입니다. 10%는 2026-11-02~06 특별할인으로 종료됐고, 2027년 전통시장 5%+5% 개편안은 확정 전입니다.</li>
        <li>${esc(m.notes[2])}</li>
      </ul>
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
      return z;
    });
    const rateEl = $('#onnuriRate');
    if (rateEl) rateEl.textContent = ONNURI_RATE + '%';
    renderStats();
    renderNotes();
    renderNotice();
    render();
    measureControls();
    setTimeout(() => { measureControls(); map.invalidateSize(); }, 200);
  }

  document.addEventListener('DOMContentLoaded', init);
})();
