(() => {
  const data = window.FEUD_PUZZLES_DATA;
  if (!data) return;

  const roundSel = document.getElementById('fp-round');
  const prefixSel = document.getElementById('fp-prefix');
  const sortSel = document.getElementById('fp-sort');
  const searchInput = document.getElementById('fp-search');
  const showRawChk = document.getElementById('fp-show-raw');
  const statsEl = document.getElementById('fp-stats');
  const toastEl = document.getElementById('fp-toast');
  const gridEl = document.getElementById('fp-grid');
  const copyMdBtn = document.getElementById('fp-copy-md');
  const copyJsonBtn = document.getElementById('fp-copy-json');
  if (!gridEl) return;

  const setToast = (msg) => {
    if (toastEl) toastEl.textContent = msg;
  };

  if (prefixSel && Array.isArray(data.prefixes)) {
    data.prefixes.forEach((p, idx) => {
      const opt = document.createElement('option');
      opt.value = String(idx);
      opt.textContent = p ? `${idx}: "${p.trim()}"` : `${idx}: (No prefix)`;
      prefixSel.appendChild(opt);
    });
  }

  const getFilteredPuzzles = () => {
    const roundVal = roundSel ? roundSel.value : 'all';
    const prefixVal = prefixSel ? prefixSel.value : 'all';
    const sortVal = sortSel ? sortSel.value : 'rom';
    const q = (searchInput ? searchInput.value : '').trim().toLowerCase();

    const filtered = data.puzzles.filter((p) => {
      if (roundVal !== 'all' && p.round !== roundVal) return false;
      if (prefixVal !== 'all' && String(p.prefix_idx) !== prefixVal) return false;
      if (!q) return true;
      if (p.id.toLowerCase().includes(q)) return true;
      if (p.full_question.toLowerCase().includes(q)) return true;
      if (p.question.toLowerCase().includes(q)) return true;
      return p.answers.some(
        (a) =>
          a.display.toLowerCase().includes(q) ||
          a.raw.toLowerCase().includes(q) ||
          (Array.isArray(a.alts) && a.alts.some((alt) => alt.toLowerCase().includes(q)))
      );
    });

    if (sortVal === 'bytes_desc') {
      filtered.sort((a, b) => b.encoded_bytes - a.encoded_bytes || a.index - b.index);
    } else if (sortVal === 'answers_desc') {
      filtered.sort((a, b) => b.answers.length - a.answers.length || a.index - b.index);
    }
    return filtered;
  };

  const renderStats = (shownCount) => {
    if (!statsEl || !data.summary) return;
    const s = data.summary;
    const pct = ((s.total_bytes / data.bank_limit_bytes) * 100).toFixed(1);
    const sumBadge =
      s.non_100_count === 0
        ? '<span class="badge b-ok">All 62 sum to 100 pts</span>'
        : `<span class="badge b-err">${s.non_100_count} puzzle(s) != 100 pts</span>`;
    statsEl.innerHTML =
      `<span>Showing: <strong>${shownCount}/${s.total_count}</strong></span>` +
      `<span>Main Round: <strong>${s.main_count}</strong> (${s.main_bytes} B)</span>` +
      `<span>Fast Money: <strong>${s.fm_count}</strong> (${s.fm_bytes} B)</span>` +
      `<span>CHR Bank 16: <strong>${s.total_bytes}/${data.bank_limit_bytes} B</strong> (${pct}%, ${s.free_bytes} B free)</span>` +
      `<span>Max Record: <strong>${s.max_record_bytes}/${data.record_limit_bytes} B</strong></span>` +
      `<span>${sumBadge}</span>`;
  };

  const render = () => {
    const puzzles = getFilteredPuzzles();
    const showRaw = showRawChk ? showRawChk.checked : true;
    renderStats(puzzles.length);
    gridEl.innerHTML = '';

    if (!puzzles.length) {
      const empty = document.createElement('div');
      empty.className = 'card';
      empty.textContent = 'No puzzles match the current filter.';
      gridEl.appendChild(empty);
      return;
    }

    const frag = document.createDocumentFragment();
    for (const p of puzzles) {
      const card = document.createElement('article');
      card.className = `fp-card ${p.round === 'fm' ? 'is-fm' : 'is-main'}`;

      const head = document.createElement('div');
      head.className = 'fp-card-head';

      const leftBadges = document.createElement('div');
      leftBadges.className = 'fp-badges';

      const roundPill = document.createElement('span');
      roundPill.className = `fp-pill ${p.round === 'fm' ? 'is-fm' : 'is-main'}`;
      roundPill.textContent = `${p.round === 'fm' ? 'FM' : 'Main'} #${String(p.index).padStart(2, '0')}`;
      leftBadges.appendChild(roundPill);

      const ansPill = document.createElement('span');
      ansPill.className = 'fp-pill';
      ansPill.textContent = `${p.answers.length} ans`;
      leftBadges.appendChild(ansPill);

      const bytesPill = document.createElement('span');
      bytesPill.className = 'fp-pill';
      bytesPill.textContent = `${p.encoded_bytes} B`;
      leftBadges.appendChild(bytesPill);

      const sumPill = document.createElement('span');
      sumPill.className = `fp-pill ${p.points_sum === 100 ? 'is-ok' : 'is-warn'}`;
      sumPill.textContent = `${p.points_sum} pts`;

      head.appendChild(leftBadges);
      head.appendChild(sumPill);
      card.appendChild(head);

      const qBox = document.createElement('div');
      qBox.className = 'fp-question';
      if (p.prefix) {
        const preSpan = document.createElement('span');
        preSpan.className = 'fp-prefix';
        preSpan.textContent = p.prefix;
        qBox.appendChild(preSpan);
      }
      const qSpan = document.createElement('span');
      qSpan.className = 'fp-qtext';
      qSpan.textContent = p.question;
      qBox.appendChild(qSpan);
      card.appendChild(qBox);

      const board = document.createElement('div');
      board.className = 'fp-board';
      p.answers.forEach((ans, i) => {
        const row = document.createElement('div');
        row.className = 'fp-ans-row';

        const main = document.createElement('div');
        main.className = 'fp-ans-main';

        const rank = document.createElement('span');
        rank.className = 'fp-rank';
        rank.textContent = String(i + 1);
        main.appendChild(rank);

        const text = document.createElement('span');
        text.className = 'fp-ans-text';
        text.textContent = ans.display;
        main.appendChild(text);

        const track = document.createElement('div');
        track.className = 'fp-bar-track';
        const fill = document.createElement('div');
        fill.className = 'fp-bar-fill';
        fill.style.width = `${Math.max(2, Math.min(100, ans.points))}%`;
        track.appendChild(fill);
        main.appendChild(track);

        const pts = document.createElement('span');
        pts.className = 'fp-pts';
        pts.textContent = String(ans.points);
        main.appendChild(pts);

        row.appendChild(main);

        if (showRaw && ans.raw !== ans.display) {
          const rawEl = document.createElement('div');
          rawEl.className = 'fp-raw';
          rawEl.textContent = ans.raw;
          row.appendChild(rawEl);
        }

        board.appendChild(row);
      });
      card.appendChild(board);
      frag.appendChild(card);
    }

    gridEl.appendChild(frag);
  };

  if (roundSel) roundSel.onchange = render;
  if (prefixSel) prefixSel.onchange = render;
  if (sortSel) sortSel.onchange = render;
  if (searchInput) searchInput.oninput = render;
  if (showRawChk) showRawChk.onchange = render;

  if (copyMdBtn) {
    copyMdBtn.onclick = () => {
      const puzzles = getFilteredPuzzles();
      const lines = puzzles.map((p) => {
        const ansList = p.answers
          .map((a, i) => `  ${i + 1}. ${a.display} (${a.points})`)
          .join('\n');
        return `### ${p.round === 'fm' ? 'FM' : 'Main'} #${String(p.index).padStart(2, '0')}: ${p.full_question}\n${ansList}`;
      });
      navigator.clipboard?.writeText(lines.join('\n\n'));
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
    if (e.detail && e.detail.tab === 'feudpuzzles') render();
  });

  render();
})();
