(() => {
  const data = window.WHEEL_PUZZLES_DATA;
  if (!data) return;

  const NOTES_KEY = 'barba_wheel_puzzle_notes_v1';

  const catBarEl = document.getElementById('wp-cat-bar');
  const catSel = document.getElementById('wp-cat');
  const linesSel = document.getElementById('wp-lines');
  const sortSel = document.getElementById('wp-sort');
  const searchInput = document.getElementById('wp-search');
  const maskChk = document.getElementById('wp-mask');
  const onlyNotedChk = document.getElementById('wp-only-noted');
  const expandAllBtn = document.getElementById('wp-expand-all');
  const collapseAllBtn = document.getElementById('wp-collapse-all');
  const statsEl = document.getElementById('wp-stats');
  const toastEl = document.getElementById('wp-toast');
  const gridEl = document.getElementById('wp-grid');
  const copyFeedbackBtn = document.getElementById('wp-copy-feedback');
  const copyMdBtn = document.getElementById('wp-copy-md');
  const copyJsonBtn = document.getElementById('wp-copy-json');
  const clearNotesBtn = document.getElementById('wp-clear-notes');
  if (!gridEl) return;

  const loadNotes = () => {
    try {
      const parsed = JSON.parse(localStorage.getItem(NOTES_KEY) || '{}');
      return parsed && typeof parsed === 'object' ? parsed : {};
    } catch {
      return {};
    }
  };

  const saveNotes = (notesObj) => {
    try {
      localStorage.setItem(NOTES_KEY, JSON.stringify(notesObj));
    } catch {}
  };

  const notes = loadNotes();
  const revealedIds = new Set();
  const collapsedCats = new Set();

  const getNote = (id) => (typeof notes[id] === 'string' ? notes[id] : '');
  const hasNote = (id) => getNote(id).trim().length > 0;
  const setNote = (id, val) => {
    if (val.trim().length > 0) {
      notes[id] = val;
    } else {
      delete notes[id];
    }
    saveNotes(notes);
  };

  const catSlug = (name) =>
    name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

  const romBannerByCat = Object.fromEntries(
    (data.categories || []).map((c) => [c.name, c.rom_banner || c.name])
  );
  const totalByCat = Object.fromEntries(
    (data.categories || []).map((c) => [c.name, c.count])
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

  const countNotedTotal = () =>
    data.puzzles.reduce((acc, p) => acc + (hasNote(p.id) ? 1 : 0), 0);

  const countNotedByCat = () => {
    const counts = {};
    for (const p of data.puzzles) {
      if (hasNote(p.id)) {
        counts[p.category] = (counts[p.category] || 0) + 1;
      }
    }
    return counts;
  };

  const sortPuzzles = (list, sortVal) => {
    if (sortVal === 'letters_desc') {
      list.sort((a, b) => b.letter_count - a.letter_count || a.index - b.index);
    } else if (sortVal === 'longest_desc') {
      list.sort((a, b) => b.max_line_len - a.max_line_len || a.index - b.index);
    } else if (sortVal === 'alpha') {
      list.sort((a, b) => a.full_text.localeCompare(b.full_text));
    } else {
      list.sort((a, b) => a.index - b.index);
    }
    return list;
  };

  const getFilteredPuzzles = () => {
    const catVal = catSel ? catSel.value : 'all';
    const linesVal = linesSel ? linesSel.value : 'all';
    const sortVal = sortSel ? sortSel.value : 'rom';
    const onlyNoted = onlyNotedChk ? onlyNotedChk.checked : false;
    const q = (searchInput ? searchInput.value : '').trim().toLowerCase();

    const filtered = data.puzzles.filter((p) => {
      if (catVal !== 'all' && p.category !== catVal) return false;
      if (linesVal !== 'all' && String(p.line_count) !== linesVal) return false;
      if (onlyNoted && !hasNote(p.id)) return false;
      if (!q) return true;
      if (p.id.toLowerCase().includes(q)) return true;
      if (p.category.toLowerCase().includes(q)) return true;
      if (p.full_text.toLowerCase().includes(q)) return true;
      if (getNote(p.id).toLowerCase().includes(q)) return true;
      return p.lines.some((l) => l.toLowerCase().includes(q));
    });

    return sortPuzzles(filtered, sortVal);
  };

  const renderCatBar = () => {
    if (!catBarEl || !Array.isArray(data.categories)) return;
    const activeCat = catSel ? catSel.value : 'all';
    const notedCounts = countNotedByCat();
    const totalNoted = Object.values(notedCounts).reduce((a, b) => a + b, 0);

    catBarEl.innerHTML = '';
    const frag = document.createDocumentFragment();

    const makeChip = (value, label, count, notedCount, slugClass) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `wp-cat-chip${slugClass ? ` ${slugClass}` : ''}${activeCat === value ? ' is-active' : ''}`;
      btn.setAttribute('aria-pressed', activeCat === value ? 'true' : 'false');

      if (slugClass) {
        const dot = document.createElement('span');
        dot.className = 'wp-cat-dot';
        btn.appendChild(dot);
      }

      const text = document.createElement('span');
      text.textContent = label;
      btn.appendChild(text);

      const countSpan = document.createElement('span');
      countSpan.className = 'wp-cat-count';
      countSpan.textContent = String(count);
      btn.appendChild(countSpan);

      if (notedCount > 0) {
        const noteBadge = document.createElement('span');
        noteBadge.className = 'wp-cat-note-badge';
        noteBadge.textContent = `${notedCount} noted`;
        btn.appendChild(noteBadge);
      }

      btn.onclick = () => {
        if (catSel) catSel.value = value;
        render();
      };
      return btn;
    };

    frag.appendChild(
      makeChip('all', 'All', data.summary ? data.summary.total_count : data.puzzles.length, totalNoted, '')
    );

    for (const c of data.categories) {
      frag.appendChild(
        makeChip(c.name, c.name, c.count, notedCounts[c.name] || 0, `cat-${catSlug(c.name)}`)
      );
    }

    catBarEl.appendChild(frag);
  };

  const renderStats = (shownCount) => {
    if (!statsEl || !data.summary) return;
    const s = data.summary;
    const pct = ((s.total_bytes / data.pool_limit_bytes) * 100).toFixed(1);
    const totalNoted = countNotedTotal();
    const fitBadge =
      s.over_limit_count === 0
        ? `<span class="badge b-ok">All ${s.total_count} fit ${data.max_cols}x${data.max_rows} board</span>`
        : `<span class="badge b-err">${s.over_limit_count} over ${data.max_cols}x${data.max_rows}</span>`;
    statsEl.innerHTML =
      `<span>Showing: <strong>${shownCount}/${s.total_count}</strong></span>` +
      `<span>Notes: <strong>${totalNoted}</strong></span>` +
      `<span>Bank 2 Pool: <strong>${s.total_bytes}/${data.pool_limit_bytes} B</strong> (${pct}%, ${s.free_bytes} B free)</span>` +
      `<span>Max Line: <strong>${s.max_line_len}/${data.max_cols} chars</strong></span>` +
      `<span>${fitBadge}</span>`;
  };

  const groupPuzzlesByCategory = (puzzles) => {
    const byCat = new Map();
    for (const c of data.categories || []) {
      byCat.set(c.name, []);
    }
    for (const p of puzzles) {
      if (!byCat.has(p.category)) byCat.set(p.category, []);
      byCat.get(p.category).push(p);
    }
    const groups = [];
    for (const [catName, list] of byCat.entries()) {
      if (list.length > 0) groups.push({ category: catName, puzzles: list });
    }
    return groups;
  };

  const buildBoard = (p, cols, isMasked, maskAll) => {
    const board = document.createElement('div');
    board.className = `wp-board${maskAll ? ' is-clickable' : ''}`;
    if (maskAll) {
      board.setAttribute('role', 'button');
      board.tabIndex = 0;
      board.setAttribute(
        'aria-label',
        isMasked ? `Reveal puzzle #${p.index}` : `Mask puzzle #${p.index}`
      );
      board.title = isMasked ? 'Click board to reveal puzzle' : 'Click board to mask puzzle';
      const toggleMask = () => {
        if (revealedIds.has(p.id)) revealedIds.delete(p.id);
        else revealedIds.add(p.id);
        render();
      };
      board.onclick = toggleMask;
      board.onkeydown = (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          toggleMask();
        }
      };
    }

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
    return board;
  };

  const render = () => {
    const puzzles = getFilteredPuzzles();
    const maskAll = maskChk ? maskChk.checked : false;
    renderCatBar();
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
    const groups = groupPuzzlesByCategory(puzzles);
    const frag = document.createDocumentFragment();

    for (const grp of groups) {
      const slug = catSlug(grp.category);
      const details = document.createElement('details');
      details.className = `wp-group cat-${slug}`;
      details.dataset.category = grp.category;
      details.open = !collapsedCats.has(grp.category);
      details.ontoggle = () => {
        if (details.open) collapsedCats.delete(grp.category);
        else collapsedCats.add(grp.category);
      };

      const summary = document.createElement('summary');
      summary.className = 'wp-group-head';

      const titleWrap = document.createElement('div');
      titleWrap.className = 'wp-group-title-wrap';

      const chevron = document.createElement('span');
      chevron.className = 'wp-chevron';
      chevron.textContent = '▶';
      titleWrap.appendChild(chevron);

      const dot = document.createElement('span');
      dot.className = 'wp-cat-dot';
      titleWrap.appendChild(dot);

      const title = document.createElement('span');
      title.className = 'wp-group-title';
      title.textContent = grp.category;
      titleWrap.appendChild(title);

      const banner = romBannerByCat[grp.category];
      if (banner && banner !== grp.category) {
        const oamPill = document.createElement('span');
        oamPill.className = 'fp-pill';
        oamPill.textContent = `OAM: ${banner}`;
        titleWrap.appendChild(oamPill);
      }

      const metaWrap = document.createElement('div');
      metaWrap.className = 'wp-group-meta';

      const totalCatCount = totalByCat[grp.category] || grp.puzzles.length;
      const countPill = document.createElement('span');
      countPill.className = 'fp-pill';
      countPill.textContent =
        grp.puzzles.length === totalCatCount
          ? `${totalCatCount} puzzles`
          : `${grp.puzzles.length}/${totalCatCount} shown`;
      metaWrap.appendChild(countPill);

      const groupNotePill = document.createElement('span');
      groupNotePill.className = 'wp-cat-note-badge';
      const updateGroupNotePill = () => {
        const n = grp.puzzles.reduce((acc, p) => acc + (hasNote(p.id) ? 1 : 0), 0);
        groupNotePill.textContent = `${n} ${n === 1 ? 'note' : 'notes'}`;
        groupNotePill.classList.toggle('hidden', n === 0);
      };
      updateGroupNotePill();
      metaWrap.appendChild(groupNotePill);

      summary.appendChild(titleWrap);
      summary.appendChild(metaWrap);
      details.appendChild(summary);

      const groupGrid = document.createElement('div');
      groupGrid.className = 'wp-group-grid';

      for (const p of grp.puzzles) {
        const isMasked = maskAll && !revealedIds.has(p.id);
        const noted = hasNote(p.id);

        const card = document.createElement('article');
        card.className = `wp-card cat-${slug}${noted ? ' has-note' : ''}`;

        const head = document.createElement('div');
        head.className = 'wp-card-head';

        const leftBadges = document.createElement('div');
        leftBadges.className = 'wp-badges';

        const idxPill = document.createElement('span');
        idxPill.className = 'fp-pill';
        idxPill.textContent = `#${String(p.index).padStart(2, '0')}`;
        leftBadges.appendChild(idxPill);

        const catPill = document.createElement('span');
        catPill.className = `wp-cat-pill cat-${slug}`;
        catPill.textContent = p.category;
        if (banner && banner !== p.category) {
          catPill.title = `NES OAM banner: ${banner}`;
        }
        leftBadges.appendChild(catPill);

        const notedPill = document.createElement('span');
        notedPill.className = `wp-noted-pill${noted ? '' : ' hidden'}`;
        notedPill.textContent = 'Noted';
        leftBadges.appendChild(notedPill);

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

        card.appendChild(buildBoard(p, cols, isMasked, maskAll));

        const noteWrap = document.createElement('div');
        noteWrap.className = 'wp-note-wrap';

        const noteBox = document.createElement('textarea');
        noteBox.className = 'wp-note';
        noteBox.rows = 2;
        noteBox.placeholder = 'Leave feedback or replacement idea...';
        noteBox.setAttribute('aria-label', `Feedback note for #${p.index} ${p.full_text}`);
        noteBox.value = getNote(p.id);
        noteBox.oninput = () => {
          setNote(p.id, noteBox.value);
          const nowNoted = hasNote(p.id);
          card.classList.toggle('has-note', nowNoted);
          notedPill.classList.toggle('hidden', !nowNoted);
          updateGroupNotePill();
          renderCatBar();
          renderStats(puzzles.length);
        };
        noteWrap.appendChild(noteBox);
        card.appendChild(noteWrap);

        groupGrid.appendChild(card);
      }

      details.appendChild(groupGrid);
      frag.appendChild(details);
    }

    gridEl.appendChild(frag);
  };

  if (catSel) catSel.onchange = render;
  if (linesSel) linesSel.onchange = render;
  if (sortSel) sortSel.onchange = render;
  if (searchInput) searchInput.oninput = render;
  if (onlyNotedChk) onlyNotedChk.onchange = render;
  if (maskChk) {
    maskChk.onchange = () => {
      revealedIds.clear();
      render();
    };
  }

  if (expandAllBtn) {
    expandAllBtn.onclick = () => {
      collapsedCats.clear();
      gridEl.querySelectorAll('details.wp-group').forEach((d) => {
        d.open = true;
      });
    };
  }

  if (collapseAllBtn) {
    collapseAllBtn.onclick = () => {
      gridEl.querySelectorAll('details.wp-group').forEach((d) => {
        if (d.dataset.category) collapsedCats.add(d.dataset.category);
        d.open = false;
      });
    };
  }

  if (copyFeedbackBtn) {
    copyFeedbackBtn.onclick = () => {
      const noted = data.puzzles.filter((p) => hasNote(p.id));
      if (!noted.length) {
        setToast('No puzzle notes yet — type in any puzzle note box first.');
        return;
      }
      const groups = groupPuzzlesByCategory(sortPuzzles(noted, 'rom'));
      const out = ['# Wheel of Barba Puzzle Feedback', ''];
      for (const grp of groups) {
        out.push(`## ${grp.category} (${grp.puzzles.length})`);
        for (const p of grp.puzzles) {
          const cleanNote = getNote(p.id).trim().replace(/\s+/g, ' ');
          out.push(`- **#${String(p.index).padStart(2, '0')}** \`${p.full_text}\` — ${cleanNote}`);
        }
        out.push('');
      }
      navigator.clipboard?.writeText(out.join('\n'));
      setToast(`Copied feedback for ${noted.length} noted puzzle(s) as Markdown.`);
    };
  }

  if (copyMdBtn) {
    copyMdBtn.onclick = () => {
      const puzzles = getFilteredPuzzles();
      const groups = groupPuzzlesByCategory(puzzles);
      const out = [];
      for (const grp of groups) {
        out.push(`## ${grp.category} (${grp.puzzles.length})`);
        for (const p of grp.puzzles) {
          const note = getNote(p.id).trim().replace(/\s+/g, ' ');
          out.push(
            `- **#${String(p.index).padStart(2, '0')}** \`${p.full_text}\`${note ? ` — Note: ${note}` : ''}`
          );
        }
        out.push('');
      }
      navigator.clipboard?.writeText(out.join('\n'));
      setToast(`Copied ${puzzles.length} puzzle(s) as Markdown.`);
    };
  }

  if (copyJsonBtn) {
    copyJsonBtn.onclick = () => {
      const puzzles = getFilteredPuzzles().map((p) => ({
        ...p,
        note: getNote(p.id).trim(),
      }));
      navigator.clipboard?.writeText(JSON.stringify(puzzles, null, 2));
      setToast(`Copied ${puzzles.length} puzzle(s) as JSON.`);
    };
  }

  if (clearNotesBtn) {
    clearNotesBtn.onclick = () => {
      const totalNoted = countNotedTotal();
      if (!totalNoted) {
        setToast('No saved puzzle notes to clear.');
        return;
      }
      if (!window.confirm(`Clear all ${totalNoted} saved Wheel of Barba puzzle note(s)?`)) {
        return;
      }
      for (const k of Object.keys(notes)) delete notes[k];
      saveNotes(notes);
      render();
      setToast(`Cleared ${totalNoted} puzzle note(s).`);
    };
  }

  window.addEventListener('barba:tab', (e) => {
    if (e.detail && e.detail.tab === 'wheelpuzzles') render();
  });

  render();
})();
