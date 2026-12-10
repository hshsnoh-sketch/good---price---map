/* 세부항목 칩 줄 도우미 (2026-12-11, 기준: 학원 탭 edu-map의 .chips-more)
   - 모바일(≤899px): 칩 줄을 한 줄 가로 스크롤로 두고, 오른쪽으로 더 넘칠 때만 동그란 › 손잡이를 띄운다.
     손잡이를 누르면 한 화면(칩 줄 폭의 70%, 최소 160px)씩 옆으로 넘어간다.
   - PC(≥900px): CSS가 줄바꿈으로 모두 보여 주고 손잡이는 숨긴다.
   창 크기 변화·칩 다시 그리기(동적 생성)·줄 표시/숨김에도 손잡이 상태를 다시 계산한다.
   .chips-wrap 마크업이 없는 칩 줄은 여기서 감싸 주므로, 새 칩 줄을 추가해도 그대로 동작한다. */
(function () {
  'use strict';

  var OVERFLOW_SLACK = 8;   // 8px 남짓은 '다 보임'으로 본다(반올림·여백 오차)
  var MIN_STEP = 160;       // 손잡이 한 번에 넘기는 최소 폭
  var WRAPPED = '__chipsWrapped';

  function makeWrap(list, label) {
    var wrap = document.createElement('div');
    wrap.className = 'chips-wrap';
    var more = document.createElement('button');
    more.type = 'button';
    more.className = 'chips-more';
    more.setAttribute('aria-label', (label ? label + ' ' : '') + '더 보기');
    more.textContent = '›';
    more.hidden = true;
    list.parentNode.insertBefore(wrap, list);
    wrap.appendChild(list);
    wrap.appendChild(more);
    return wrap;
  }

  function bind(wrap) {
    var list = wrap.querySelector('.chip-list');
    var more = wrap.querySelector('.chips-more');
    if (!list || !more) return;

    function sync() {
      var rest = list.scrollWidth - list.clientWidth - list.scrollLeft;
      more.hidden = !(rest > OVERFLOW_SLACK);
    }

    more.addEventListener('click', function () {
      var step = Math.max(MIN_STEP, Math.round(list.clientWidth * 0.7));
      if (list.scrollBy) list.scrollBy({ left: step, behavior: 'smooth' });
      else list.scrollLeft = list.scrollLeft + step;
    });
    list.addEventListener('scroll', sync, { passive: true });

    if (window.ResizeObserver) {
      try { new ResizeObserver(sync).observe(list); } catch (e) { /* 구형 브라우저는 resize 이벤트로 처리 */ }
    }

    if (window.MutationObserver) {
      // 칩을 다시 그리거나(동적 생성) 줄 자체를 숨겼다 보여 줄 때
      try {
        new MutationObserver(sync).observe(list, { childList: true, subtree: true, characterData: true });
        if (wrap.parentNode) new MutationObserver(sync).observe(wrap.parentNode, { attributes: true, attributeFilter: ['hidden'] });
      } catch (e) {}
    }

    sync();
    wrap[WRAPPED] = true;
  }

  function init() {
    var lists = document.querySelectorAll('.filter-line .chip-list');
    Array.prototype.forEach.call(lists, function (list) {
      var wrap = list.closest('.chips-wrap');
      if (!wrap) {
        var labelEl = list.closest('.filter-line') && list.closest('.filter-line').querySelector('.flabel');
        wrap = makeWrap(list, labelEl ? labelEl.textContent.trim() : '');
      }
      if (!wrap[WRAPPED]) bind(wrap);
    });
  }

  function syncAll() {
    Array.prototype.forEach.call(document.querySelectorAll('.filter-line .chips-wrap'), function (wrap) {
      var list = wrap.querySelector('.chip-list');
      var more = wrap.querySelector('.chips-more');
      if (!list || !more) return;
      var rest = list.scrollWidth - list.clientWidth - list.scrollLeft;
      more.hidden = !(rest > OVERFLOW_SLACK);
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();

  window.addEventListener('resize', syncAll);
  window.addEventListener('orientationchange', syncAll);
  // 웹폰트가 늦게 붙으면 칩 폭이 달라진다.
  if (document.fonts && document.fonts.ready && document.fonts.ready.then) {
    document.fonts.ready.then(syncAll).catch(function () {});
  }
  window.addEventListener('load', syncAll);
})();
