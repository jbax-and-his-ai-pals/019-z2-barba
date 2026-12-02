(() => {
  const data = window.ARCADE_MARQUEE_DATA;
  if (!data) return;

  const viewEl = document.getElementById('view-arcademarquee');
  const tickerTrack = document.getElementById('am-ticker-track');
  const tickerToggleBtn = document.getElementById('am-ticker-toggle');
  const kindSel = document.getElementById('am-kind');
  const entrySel = document.getElementById('am-entry');
  const sortSel = document.getElementById('am-sort');
  const searchInput = document.getElementById('am-search');
  const statsEl = document.getElementById('am-stats');
  const toastEl = document.getElementById('am-toast');
  const gridEl = document.getElementById('am-grid');
  const copyMdBtn = document.getElementById('am-copy-md');
  const copyJsonBtn = document.getElementById('am-copy-json');
  if (!gridEl) return;

  const setToast = (msg) => {
    if (toastEl) toastEl.textContent = msg;
  };

  // Live scrolling ticker state
  const tickerItems = data.items.filter((it) => it.kind === 'ticker');
  const fullTickerText = tickerItems.map((it) => it.raw_text).join('');
  if (tickerTrack) {
    tickerTrack.textContent = fullTickerText + fullTickerText;
  }

  let tickerRunning = true;
  let tickerOffsetPx = 0;
  let tickerRaf = 0;
  let lastTs = performance.now();

  const isViewVisible = () =>
    Boolean(viewEl && !viewEl.classList.contains('hidden') && !document.hidden);

  const stepTicker = (now) => {
    tickerRaf = 0;
    if (!tickerRunning || !isViewVisible() || !tickerTrack) return;
    const dt = Math.min(0.1, (now - lastTs) / 1000);
    lastTs = now;
    const halfW = tickerTrack.scrollWidth / 2;
    if (halfW > 0) {
      tickerOffsetPx = (tickerOffsetPx + dt * 55) % halfW;
      tickerTrack.style.transform = `translate3d(-${tickerOffsetPx.toFixed(1)}px, 0, 0)`;
    }
    tickerRaf = requestAnimationFrame(stepTicker);
  };

  const ensureTickerLoop = () => {
    if (!tickerRaf && tickerRunning && isViewVisible()) {
      lastTs = performance.now();
      tickerRaf = requestAnimationFrame(stepTicker);
    }
  };

  if (tickerToggleBtn) {
    tickerToggleBtn.onclick = () => {
      tickerRunning = !tickerRunning;
      tickerToggleBtn.textContent = tickerRunning ? 'Pause Ticker' : 'Play Ticker';
      if (tickerRunning) ensureTickerLoop();
    };
  }

  const jumpTickerToItem = (targetItem) => {
    if (!tickerTrack || !fullTickerText.length) return;
    let charOffset = 0;
    for (const it of tickerItems) {
      if (it.id === targetItem.id) break;
      charOffset += it.raw_text.length;
    }
    const halfW = tickerTrack.scrollWidth / 2;
    if (halfW > 0) {
      tickerOffsetPx = (charOffset / fullTickerText.length) * halfW;
      tickerTrack.style.transform = `translate3d(-${tickerOffsetPx.toFixed(1)}px, 0, 0)`;
      setToast(`Jumped ticker to ${targetItem.label || targetItem.id}`);
    }
  };

  const getFilteredItems = () => {
    const kindVal = kindSel ? kindSel.value : 'all';
    const entryVal = entrySel ? entrySel.value : 'all';
    const sortVal = sortSel ? sortSel.value : 'rom';
    const q = (searchInput ? searchInput.value : '').trim().toLowerCase();

    const filtered = data.items.filter((it) => {
      if (kindVal !== 'all' && it.kind !== kindVal) return false;
      if (entryVal === 'entry' && !it.is_entry_point) return false;
      if (entryVal === 'cont' && (it.kind !== 'ticker' || it.is_entry_point)) return false;
      if (!q) return true;
      return (
        it.id.toLowerCase().includes(q) ||
        (it.label && it.label.toLowerCase().includes(q)) ||
        it.display_text.toLowerCase().includes(q) ||
        it.raw_text.toLowerCase().includes(q)
      );
    });

    if (sortVal === 'len_desc') {
      filtered.sort((a, b) => b.char_count - a.char_count || a.index - b.index);
    } else if (sortVal === 'len_asc') {
      filtered.sort((a, b) => a.char_count - b.char_count || a.index - b.index);
    }
    return filtered;
  };

  const renderStats = (shownCount) => {
    if (!statsEl || !data.summary) return;
    const s = data.summary;
    const healthBadge =
      s.invalid_count === 0
        ? '<span class="badge b-ok">All charset &amp; widths valid</span>'
        : `<span class="badge b-err">${s.invalid_count} issue(s)</span>`;
    statsEl.innerHTML =
      `<span>Showing: <strong>${shownCount}/${s.total_count}</strong></span>` +
      `<span>Ticker: <strong>${s.ticker_count}</strong> (${s.entry_point_count} entry points, ${s.ticker_bytes} B, ~${s.loop_seconds}s loop)</span>` +
      `<span>Booth Signs: <strong>${s.booth_count}</strong></span>` +
      `<span>Clear Signs: <strong>${s.clear_count}</strong></span>` +
      `<span>${healthBadge}</span>`;
  };

  const render = () => {
    const items = getFilteredItems();
    renderStats(items.length);
    gridEl.innerHTML = '';

    if (!items.length) {
      const empty = document.createElement('div');
      empty.className = 'card';
      empty.textContent = 'No marquee strings match the current filter.';
      gridEl.appendChild(empty);
      return;
    }

    const frag = document.createDocumentFragment();
    for (const it of items) {
      const card = document.createElement('article');
      card.className = `am-card kind-${it.kind}`;
      if (it.kind === 'ticker') {
        card.title = 'Click to jump live ticker preview to this message';
        card.onclick = () => jumpTickerToItem(it);
      }

      const head = document.createElement('div');
      head.className = 'am-card-head';

      const leftBadges = document.createElement('div');
      leftBadges.className = 'am-badges';

      const idxPill = document.createElement('span');
      idxPill.className = 'fp-pill';
      idxPill.textContent = `#${String(it.index).padStart(2, '0')}`;
      leftBadges.appendChild(idxPill);

      const kindPill = document.createElement('span');
      kindPill.className = `fp-pill ${it.kind === 'ticker' ? 'is-fm' : it.kind === 'booth' ? 'is-main' : 'is-ok'}`;
      if (it.kind === 'ticker') {
        kindPill.textContent = it.label ? it.label : 'Continuation';
      } else {
        kindPill.textContent = it.label;
      }
      leftBadges.appendChild(kindPill);

      const rightBadges = document.createElement('div');
      rightBadges.className = 'am-badges';

      const lenPill = document.createElement('span');
      lenPill.className = 'fp-pill';
      lenPill.textContent = it.kind === 'ticker' ? `${it.char_count} B · ${it.scroll_seconds}s` : '8x2';
      rightBadges.appendChild(lenPill);

      head.appendChild(leftBadges);
      head.appendChild(rightBadges);
      card.appendChild(head);

      if (it.kind === 'ticker') {
        const led = document.createElement('div');
        led.className = 'am-led';
        led.textContent = it.display_text;
        card.appendChild(led);
      } else {
        const sign = document.createElement('div');
        sign.className = 'am-sign-box';
        sign.textContent = (it.lines || []).join('\n');
        card.appendChild(sign);
      }

      const loc = document.createElement('div');
      loc.className = 'am-loc';
      loc.textContent = `${data.source_file}:${it.line_number}`;
      card.appendChild(loc);

      frag.appendChild(card);
    }

    gridEl.appendChild(frag);
  };

  if (kindSel) kindSel.onchange = render;
  if (entrySel) entrySel.onchange = render;
  if (sortSel) sortSel.onchange = render;
  if (searchInput) searchInput.oninput = render;

  if (copyMdBtn) {
    copyMdBtn.onclick = () => {
      const items = getFilteredItems();
      const lines = items.map((it) => {
        const tag = it.label ? `${it.kind}:${it.label}` : it.kind;
        return `- **#${String(it.index).padStart(2, '0')} [${tag}]** ${it.display_text}`;
      });
      navigator.clipboard?.writeText(lines.join('\n'));
      setToast(`Copied ${items.length} marquee string(s) as Markdown.`);
    };
  }

  if (copyJsonBtn) {
    copyJsonBtn.onclick = () => {
      const items = getFilteredItems();
      navigator.clipboard?.writeText(JSON.stringify(items, null, 2));
      setToast(`Copied ${items.length} marquee string(s) as JSON.`);
    };
  }

  window.addEventListener('barba:tab', (e) => {
    if (e.detail && e.detail.tab === 'arcademarquee') {
      render();
      ensureTickerLoop();
    }
  });
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) ensureTickerLoop();
  });

  render();
  ensureTickerLoop();
})();
