(() => {
  const data = window.WHEEL_PUZZLES_DATA;
  if (!data) return;

  const catSel = document.getElementById('wp-cat');
  const linesSel = document.getElementById('wp-lines');
  const sortSel = document.getElementById('wp-sort');
  const searchInput = document.getElementById('wp-search');
  const maskChk = document.getElementById('wp-mask');
  const statsEl = document.getElementById('wp-stats');
  const toastEl = document.getElementById('wp-toast');
  const gridEl = document.getElementById('wp-grid');
  const copyMdBtn = document.getElementById('wp-copy-md');
  const copyJsonBtn = document.getElementById('wp-copy-json');
  if (!gridEl) return;

  const revealedIds = new Set();
  const catSlug = (name) =>
    name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  const romBannerByCat = Object.fromEntries(
    (data.categories || []).map((c) => [c.name, c.rom_banner || c.name])
  );

  const setToast = (msg) => {
    if (toastEl) toastEl.textContent = msg;
  };

  if (catSel && Array.isArray(data.categories)) {
    if (catSel.options[0] && data.summary) {
      catSel.options[0].textContent = `All Categories (${data.summary.total_count})`;
    }
    data.categories.forEach((c) => {
      const opt = document.createElement('option');
      opt.value = c.name;
      opt.textContent = `${c.name} (${c.count})`;
      catSel.appendChild(opt);
    });
  }

  const getFilteredPuzzles = () => {
    const catVal = catSel ? catSel.value : 'all';
    const linesVal = linesSel ? linesSel.value : 'all';
    const sortVal = sortSel ? sortSel.value : 'rom';
    const q = (searchInput ? searchInput.value : '').trim().toLowerCase();

    const filtered = data.puzzles.filter((p) => {
      if (catVal !== 'all' && p.category !== catVal) return false;
      if (linesVal !== 'all' && String(p.line_count) !== linesVal) return false;
      if (!q) return true;
      if (p.id.toLowerCase().includes(q)) return true;
      if (p.category.toLowerCase().includes(q)) return true;
      if (p.full_text.toLowerCase().includes(q)) return true;
      return p.lines.some((l) => l.toLowerCase().includes(q));
    });

    if (sortVal === 'letters_desc') {
      filtered.sort((a, b) => b.letter_count - a.letter_count || a.index - b.index);
    } else if (sortVal === 'longest_desc') {
      filtered.sort((a, b) => b.max_line_len - a.max_line_len || a.index - b.index);
    } else if (sortVal === 'alpha') {
      filtered.sort((a, b) => a.full_text.localeCompare(b.full_text));
    }
    return filtered;
  };

  const renderStats = (shownCount) => {
    if (!statsEl || !data.summary) return;
    const s = data.summary;
    const pct = ((s.total_bytes / data.pool_limit_bytes) * 100).toFixed(1);
    const fitBadge =
      s.over_limit_count === 0
        ? `<span class="badge b-ok">All ${s.total_count} fit ${data.max_cols}x${data.max_rows} board</span>`
        : `<span class="badge b-err">${s.over_limit_count} over ${data.max_cols}x${data.max_rows}</span>`;
    statsEl.innerHTML =
      `<span>Showing: <strong>${shownCount}/${s.total_count}</strong></span>` +
      `<span>Bank 2 Pool: <strong>${s.total_bytes}/${data.pool_limit_bytes} B</strong> (${pct}%, ${s.free_bytes} B free)</span>` +
      `<span>Max Line: <strong>${s.max_line_len}/${data.max_cols} chars</strong></span>` +
      `<span>${fitBadge}</span>`;
  };

  const render = () => {
    const puzzles = getFilteredPuzzles();
    const maskAll = maskChk ? maskChk.checked : false;
    renderStats(puzzles.length);
    gridEl.innerHTML = '';

    if (!puzzles.length) {
      const empty = document.createElement('div');
      empty.className = 'card';
      empty.textContent = 'No puzzles match the current filter.';
      gridEl.appendChild(empty);
      return;
    }

    const cols = data.max_cols || 12;
    const frag = document.createDocumentFragment();

    for (const p of puzzles) {
      const isMasked = maskAll && !revealedIds.has(p.id);
      const card = document.createElement('article');
      card.className = `wp-card cat-${catSlug(p.category)}${maskAll ? ' is-clickable' : ''}`;
      if (maskAll) {
        card.title = isMasked ? 'Click to reveal puzzle' : 'Click to mask puzzle';
        card.onclick = () => {
          if (revealedIds.has(p.id)) revealedIds.delete(p.id);
          else revealedIds.add(p.id);
          render();
        };
      }

      const head = document.createElement('div');
      head.className = 'wp-card-head';

      const leftBadges = document.createElement('div');
      leftBadges.className = 'wp-badges';

      const idxPill = document.createElement('span');
      idxPill.className = 'fp-pill';
      idxPill.textContent = `#${String(p.index).padStart(2, '0')}`;
      leftBadges.appendChild(idxPill);

      const catPill = document.createElement('span');
      catPill.className = 'wp-cat-pill';
      catPill.textContent = p.category;
      const banner = romBannerByCat[p.category];
      if (banner && banner !== p.category) {
        catPill.title = `NES OAM banner: ${banner}`;
      }
      leftBadges.appendChild(catPill);

      const rightBadges = document.createElement('div');
      rightBadges.className = 'wp-badges';

      const lettersPill = document.createElement('span');
      lettersPill.className = 'fp-pill';
      lettersPill.textContent = `${p.letter_count}L`;
      rightBadges.appendChild(lettersPill);

      const bytesPill = document.createElement('span');
      bytesPill.className = 'fp-pill';
      bytesPill.textContent = `${p.encoded_bytes} B`;
      rightBadges.appendChild(bytesPill);

      head.appendChild(leftBadges);
      head.appendChild(rightBadges);
      card.appendChild(head);

      const board = document.createElement('div');
      board.className = 'wp-board';
      for (const line of p.lines) {
        const row = document.createElement('div');
        row.className = 'wp-row';
        const padLeft = Math.floor((cols - line.length) / 2);
        for (let c = 0; c < cols; c++) {
          const tile = document.createElement('div');
          const chIdx = c - padLeft;
          const ch = chIdx >= 0 && chIdx < line.length ? line[chIdx] : ' ';
          if (ch === ' ') {
            tile.className = 'wp-tile is-blank';
          } else if (ch >= 'A' && ch <= 'Z') {
            tile.className = isMasked ? 'wp-tile is-masked' : 'wp-tile is-letter';
            tile.textContent = ch;
          } else {
            tile.className = 'wp-tile is-punct';
            tile.textContent = ch;
          }
          row.appendChild(tile);
        }
        board.appendChild(row);
      }
      card.appendChild(board);
      frag.appendChild(card);
    }

    gridEl.appendChild(frag);
  };

  if (catSel) catSel.onchange = render;
  if (linesSel) linesSel.onchange = render;
  if (sortSel) sortSel.onchange = render;
  if (searchInput) searchInput.oninput = render;
  if (maskChk) {
    maskChk.onchange = () => {
      revealedIds.clear();
      render();
    };
  }

  if (copyMdBtn) {
    copyMdBtn.onclick = () => {
      const puzzles = getFilteredPuzzles();
      const lines = puzzles.map(
        (p) => `- **#${String(p.index).padStart(2, '0')} [${p.category}]** ${p.full_text}`
      );
      navigator.clipboard?.writeText(lines.join('\n'));
      setToast(`Copied ${puzzles.length} puzzle(s) as Markdown.`);
    };
  }

  if (copyJsonBtn) {
    copyJsonBtn.onclick = () => {
      const puzzles = getFilteredPuzzles();
      navigator.clipboard?.writeText(JSON.stringify(puzzles, null, 2));
      setToast(`Copied ${puzzles.length} puzzle(s) as JSON.`);
    };
  }

  window.addEventListener('barba:tab', (e) => {
    if (e.detail && e.detail.tab === 'wheelpuzzles') render();
  });

  render();
})();
