/* 응모 탭 — data/daily-entries.json 을 읽어 목록을 그립니다. 항목은 코드에 넣지 않습니다. */
(function () {
  'use strict';

  var FEED_URL = '../data/daily-entries.json';
  var KST = 'Asia/Seoul';
  var TYPES = { quiz: '퀴즈', survey: '설문' };

  var listEl = document.getElementById('entriesList');
  var emptyEl = document.getElementById('entriesEmpty');
  var emptyTextEl = document.getElementById('entriesEmptyText');
  var retryEl = document.getElementById('entriesRetry');
  var updatedEl = document.getElementById('updatedAt');
  var stats = {
    all: document.getElementById('statAll'),
    done: document.getElementById('statDone'),
    quiz: document.getElementById('statQuiz'),
    survey: document.getElementById('statSurvey'),
    hot: document.getElementById('statHot')
  };
  var counts = {
    all: document.getElementById('nAll'),
    quiz: document.getElementById('nQuiz'),
    survey: document.getElementById('nSurvey')
  };

  var feed = null;          // 마지막으로 읽은 피드
  var visible = [];         // 마감 지난 항목을 뺀 목록
  var filter = 'all';

  /* ── 날짜 도우미 (모두 한국시간 기준) ── */
  function kstParts(date) {
    var fmt = new Intl.DateTimeFormat('en-CA', {
      timeZone: KST, year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', hour12: false
    });
    var out = {};
    fmt.formatToParts(date).forEach(function (p) { out[p.type] = p.value; });
    return { date: out.year + '-' + out.month + '-' + out.day, hm: out.hour + ':' + out.minute };
  }
  function dayDiff(fromYmd, toYmd) {
    var a = fromYmd.split('-').map(Number);
    var b = toYmd.split('-').map(Number);
    return Math.round((Date.UTC(b[0], b[1] - 1, b[2]) - Date.UTC(a[0], a[1] - 1, a[2])) / 86400000);
  }
  // "YYYY-MM-DD" 또는 "YYYY-MM-DDTHH:MM..." → { ymd, hm } / 해석 불가면 null
  function parseDeadline(value) {
    if (typeof value !== 'string') return null;
    var m = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?/.exec(value.trim());
    if (!m) return null;
    return { ymd: m[1] + '-' + m[2] + '-' + m[3], hm: m[4] ? m[4] + ':' + m[5] : null };
  }
  function deadlineState(item, now) {
    var d = parseDeadline(item.deadline);
    if (!d) return { open: true, dday: null, unknown: true };
    var today = kstParts(now);
    var diff = dayDiff(today.date, d.ymd);
    if (diff < 0) return { open: false, dday: diff };
    if (diff === 0 && d.hm && kstParts(now).hm >= d.hm) return { open: false, dday: 0 };
    return { open: true, dday: diff, unknown: false };
  }
  function thisYear() { return kstParts(new Date()).date.slice(0, 4); }
  function md(ymd) {
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(ymd || '');
    if (!m) return '';
    return (m[1] === thisYear() ? m[2] + '.' + m[3] : m[1].slice(2) + '.' + m[2] + '.' + m[3]);
  }
  function mdFromIso(value) {
    if (typeof value !== 'string') return '';
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(value);
    if (!m) return '';
    return (m[1] === thisYear() ? m[2] + '.' + m[3] : m[1] + '.' + m[2] + '.' + m[3]);
  }
  function fmtUpdated(value) {
    if (typeof value !== 'string') return '갱신 시각 미확인';
    var m = /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/.exec(value);
    return m ? m[1] + '.' + m[2] + '.' + m[3] : value;
  }

  function safeUrl(value) {
    return typeof value === 'string' && /^https?:\/\//i.test(value) ? value : '';
  }

  /* ── 목록 만들기 ── */
  function prepare(items, now) {
    var out = [];
    (Array.isArray(items) ? items : []).forEach(function (raw) {
      if (!raw || typeof raw !== 'object') return;
      var applyUrl = safeUrl(raw.applyUrl);
      var noticeUrl = safeUrl(raw.url);
      if (!applyUrl && !noticeUrl) return;
      if (!raw.title && !raw.event) return;
      var state = deadlineState(raw, now);
      if (!state.open) return; // 마감된 항목은 넣지 않음
      out.push({
        id: String(raw.id || raw.title || raw.event),
        title: String(raw.title || raw.event),
        event: String(raw.event || raw.title),
        org: raw.org ? String(raw.org) : '',
        type: TYPES[raw.type] ? raw.type : '',
        eligibility: raw.eligibility ? String(raw.eligibility) : '',
        prize: raw.prize ? String(raw.prize) : '',
        deadline: raw.deadline ? String(raw.deadline) : null,
        deadlineNote: raw.deadlineNote ? String(raw.deadlineNote) : '',
        url: noticeUrl,
        applyUrl: applyUrl,
        announceDate: raw.announceDate ? String(raw.announceDate) : null,
        announceNote: raw.announceNote ? String(raw.announceNote) : '',
        completed: raw.completed === true,
        dday: state.dday,
        unknownDeadline: !!state.unknown
      });
    });
    out.sort(function (a, b) {
      if (a.dday === null && b.dday === null) return a.title.localeCompare(b.title, 'ko');
      if (a.dday === null) return 1;
      if (b.dday === null) return -1;
      if (a.dday !== b.dday) return a.dday - b.dday;
      return a.title.localeCompare(b.title, 'ko');
    });
    return out;
  }

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text;
    return node;
  }

  function renderCard(item) {
    var li = el('li', 'entry');
    li.setAttribute('data-type', item.type || 'other');
    li.setAttribute('data-id', item.id);
    if (item.completed) li.classList.add('is-completed');
    if (!item.unknownDeadline && item.dday !== null) {
      if (item.dday === 0) li.classList.add('is-today');
      else if (item.dday <= 3) li.classList.add('is-hot');
    }

    var flag = el('div', 'entry-flag');
    var dday = el('span', 'ent-dday');
    if (item.unknownDeadline) {
      dday.classList.add('is-unknown');
      dday.textContent = '마감 미확인';
    } else if (item.dday === 0) {
      dday.classList.add('is-today');
      dday.textContent = '오늘 마감';
    } else {
      if (item.dday <= 3) dday.classList.add('is-hot');
      dday.textContent = 'D-' + item.dday;
    }
    flag.appendChild(dday);
    var date = el('span', 'ent-date', parseDeadline(item.deadline) ? md(parseDeadline(item.deadline).ymd) : '—');
    flag.appendChild(date);
    var tags = el('div', 'entry-tags');
    if (item.type) {
      var t = el('span', 'ent-tag ent-tag--' + item.type, TYPES[item.type]);
      tags.appendChild(t);
    }
    if (item.completed) tags.appendChild(el('span', 'ent-tag ent-tag--done', '✓ 응모 완료'));
    if (tags.children.length) flag.appendChild(tags);

    var main = el('div', 'entry-main');
    var h = el('h2', 'entry-title');
    var link = el('a', null, item.event);
    link.href = item.url || item.applyUrl;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.title = item.title + ' 공식 공고 열기';
    h.appendChild(link);
    main.appendChild(h);

    var line = el('p', 'entry-line');
    if (item.org) line.appendChild(el('span', 'entry-org', item.org));
    if (item.prize) line.appendChild(el('span', 'entry-prize', '경품 ' + item.prize));
    line.appendChild(el('span', 'entry-due', item.deadlineNote || (item.deadline ? item.deadline + ' 마감' : '마감 시각 미확인')));
    main.appendChild(line);

    var subBits = [];
    if (item.eligibility) subBits.push(item.eligibility);
    if (item.announceDate) subBits.push('발표 ' + mdFromIso(item.announceDate));
    else if (item.announceNote) subBits.push(item.announceNote === '공지에 없음' ? '발표 미공지' : '발표 ' + item.announceNote);
    if (subBits.length) main.appendChild(el('p', 'entry-sub', subBits.join(' · ')));

    var act = el('div', 'entry-act');
    if (item.applyUrl) {
      var apply = el('a', 'ent-btn ent-btn--apply' + (item.completed ? ' is-done' : ''), item.completed ? '다시 보기 ↗' : '응모하기 ↗');
      apply.href = item.applyUrl;
      apply.target = '_blank';
      apply.rel = 'noopener noreferrer';
      apply.setAttribute('aria-label', item.title + (item.completed ? ' 응모 페이지 다시 열기' : ' 응모 페이지 새 창에서 열기'));
      act.appendChild(apply);
    }
    if (item.url) {
      var notice = el('a', 'ent-btn ent-btn--notice', '공고');
      notice.href = item.url;
      notice.target = '_blank';
      notice.rel = 'noopener noreferrer';
      notice.setAttribute('aria-label', item.title + ' 공식 공고 새 창에서 열기');
      act.appendChild(notice);
    }
    li.appendChild(flag);
    li.appendChild(main);
    if (act.children.length) li.appendChild(act);
    return li;
  }

  function render() {
    var shown = visible.filter(function (it) { return filter === 'all' || it.type === filter; });
    listEl.textContent = '';
    if (!shown.length) {
      listEl.hidden = true;
      emptyEl.hidden = false;
      if (feed && visible.length && !shown.length) {
        emptyTextEl.textContent = '선택한 종류의 응모가 지금은 없습니다. 다른 종류를 눌러 보세요.';
      } else {
        emptyTextEl.textContent = '마감이 지난 항목은 목록에서 자동으로 빠집니다. 다음 갱신(매일 07:30) 뒤 다시 확인해 주세요.';
      }
      return;
    }
    emptyEl.hidden = true;
    listEl.hidden = false;
    var frag = document.createDocumentFragment();
    shown.forEach(function (item) { frag.appendChild(renderCard(item)); });
    listEl.appendChild(frag);
  }

  function updateCounts() {
    var now = new Date();
    var hot = visible.filter(function (it) { return !it.unknownDeadline && it.dday !== null && it.dday <= 3; }).length;
    var done = visible.filter(function (it) { return it.completed; }).length;
    var q = visible.filter(function (it) { return it.type === 'quiz'; }).length;
    var s = visible.filter(function (it) { return it.type === 'survey'; }).length;
    counts.all.textContent = String(visible.length);
    counts.quiz.textContent = String(q);
    counts.survey.textContent = String(s);
    stats.all.textContent = String(visible.length);
    stats.done.textContent = String(done);
    stats.quiz.textContent = String(q);
    stats.survey.textContent = String(s);
    stats.hot.textContent = String(hot);
  }

  function applyFilter(next) {
    filter = next;
    Array.prototype.forEach.call(document.querySelectorAll('.ent-seg button'), function (b) {
      var on = b.getAttribute('data-filter') === filter;
      b.classList.toggle('is-on', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    render();
  }

  function showError(message) {
    listEl.hidden = true;
    emptyEl.hidden = false;
    emptyTextEl.textContent = message;
    emptyEl.querySelector('b').textContent = '응모 목록을 불러오지 못했습니다';
    ['all', 'done', 'quiz', 'survey'].forEach(function (k) { stats[k].textContent = '–'; });
  }

  function load() {
    emptyEl.hidden = true;
    listEl.hidden = false;
    listEl.textContent = '';
    listEl.appendChild(el('li', 'entries-loading', '응모 목록을 불러오는 중입니다…'));
    fetch(FEED_URL, { cache: 'no-cache' })
      .then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
      })
      .then(function (data) {
        if (!data || !Array.isArray(data.items)) throw new Error('items 배열이 없습니다');
        feed = data;
        updatedEl.textContent = fmtUpdated(data.updatedAt);
        visible = prepare(data.items, new Date());
        updateCounts();
        render();
      })
      .catch(function (err) {
        showError('목록 파일(data/daily-entries.json)을 읽지 못했습니다. 잠시 뒤 다시 시도해 주세요. (' + err.message + ')');
      });
  }

  Array.prototype.forEach.call(document.querySelectorAll('.ent-seg button'), function (b) {
    b.addEventListener('click', function () { applyFilter(b.getAttribute('data-filter')); });
  });
  retryEl.addEventListener('click', load);

  load();
})();
