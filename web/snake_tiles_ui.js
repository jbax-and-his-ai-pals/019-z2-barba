(() => {
  const data = window.SNAKE_TILES_DATA;
  if (!data) return;

  const STORAGE_KEY = 'barba_snake_lab_16x16_v1';
  const NES_PAL = data.nes_palette;
  const PALETTES = data.palettes;

  const TILE_META = [
    { id: 'head_closed_l', label: 'Head Closed (L)', src: 'head_closed_16x16', hint: 'Flipped H for Right; rotated CW for Up (+V-flip Down)' },
    { id: 'head_open_l', label: 'Head Open (L)', src: 'head_open_16x16', hint: 'Open-mouth lunge when within 2 cells of food' },
    { id: 'torso_v', label: 'Torso Vertical', src: 'torso_v_16x16', hint: 'Direct 16x16 Palace 6 Barba neck/torso ($A0/$A2)' },
    { id: 'torso_h', label: 'Torso Horizontal', src: 'torso_h_16x16', hint: 'Full 16x16 encounter turned torso (spines on top)' },
    { id: 'corner_ur', label: 'Elbow Corner (UR)', src: 'elbow_ur_16x16', hint: 'Full 16x16 encounter elbow (flipped for UL/DL/DR)' },
    { id: 'tail_r', label: 'Tail Tip (R)', src: 'tail_r_16x16', hint: 'Full 16x16 encounter spiked tip (rotated for U/D/L)' },
  ];

  function cloneTiles(src) {
    const out = {};
    for (const m of TILE_META) out[m.id] = (src[m.id] || []).slice();
    return out;
  }

  function loadState() {
    try {
      const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}');
      return {
        tiles: parsed.tiles && typeof parsed.tiles === 'object' ? parsed.tiles : null,
        palId: parsed.palId || 'p6_barba',
        headPreset: parsed.headPreset || 'lit_16',
        selectedId: parsed.selectedId || 'head_closed_l',
        brush: typeof parsed.brush === 'number' ? parsed.brush : 2,
        jawOpen: !!parsed.jawOpen,
      };
    } catch {
      return { tiles: null, palId: 'p6_barba', headPreset: 'lit_16', selectedId: 'head_closed_l', brush: 2, jawOpen: false };
    }
  }

  const saved = loadState();
  const state = {
    tiles: cloneTiles(saved.tiles ? Object.assign({}, data.tiles, saved.tiles) : data.tiles),
    palId: PALETTES[saved.palId] ? saved.palId : 'p6_barba',
    headPreset: data.head_presets[saved.headPreset] ? saved.headPreset : 'lit_16',
    selectedId: TILE_META.some(m => m.id === saved.selectedId) ? saved.selectedId : 'head_closed_l',
    brush: saved.brush,
    jawOpen: saved.jawOpen,
    animating: true,
    tick: 0,
  };

  function saveState() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({
        tiles: state.tiles,
        palId: state.palId,
        headPreset: state.headPreset,
        selectedId: state.selectedId,
        brush: state.brush,
        jawOpen: state.jawOpen,
      }));
    } catch {}
  }

  const flipH = rows => rows.map(r => r.split('').reverse().join(''));
  const flipV = rows => rows.slice().reverse();
  const rotCw = rows => {
    const h = rows.length, w = rows[0].length;
    const out = [];
    for (let x = 0; x < w; x++) {
      let line = '';
      for (let y = h - 1; y >= 0; y--) line += rows[y][x];
      out.push(line);
    }
    return out;
  };

  function drawGrid(ctx, rows, gx, gy, scale, palColors) {
    const h = rows.length, w = rows[0].length;
    for (let y = 0; y < h; y++) {
      const line = rows[y];
      for (let x = 0; x < w; x++) {
        const ci = parseInt(line[x], 10) || 0;
        if (ci === 0) continue;
        const rgb = NES_PAL[palColors[ci]];
        ctx.fillStyle = `rgb(${rgb[0]},${rgb[1]},${rgb[2]})`;
        ctx.fillRect(gx + x * scale, gy + y * scale, scale, scale);
      }
    }
  }

  function renderPaletteSwatches(palColors) {
    const host = document.getElementById('snk-swatches');
    if (!host) return;
    host.innerHTML = '';
    const names = ['0: Trans', '1: Outline', '2: Amber', '3: Ivory'];
    for (let i = 0; i < 4; i++) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'btn' + (state.brush === i ? ' active' : '');
      btn.style.cssText = 'display:inline-flex;align-items:center;gap:6px;padding:4px 9px;font-size:0.78rem;';
      if (state.brush === i) btn.style.outline = '2px solid var(--gold)';
      const sw = document.createElement('span');
      const rgb = NES_PAL[palColors[i]];
      sw.style.cssText = `width:14px;height:14px;border-radius:3px;border:1px solid rgba(255,255,255,0.35);background:rgb(${rgb[0]},${rgb[1]},${rgb[2]});`;
      btn.appendChild(sw);
      btn.appendChild(document.createTextNode(names[i]));
      btn.addEventListener('click', () => {
        state.brush = i;
        saveState();
        renderAll();
      });
      host.appendChild(btn);
    }
  }

  function renderTileList(palColors) {
    const host = document.getElementById('snk-tile-list');
    if (!host) return;
    host.innerHTML = '';
    for (const meta of TILE_META) {
      const card = document.createElement('button');
      card.type = 'button';
      card.className = 'choice-tile' + (state.selectedId === meta.id ? ' is-selected' : '');
      card.style.cssText = 'display:flex;align-items:center;gap:10px;padding:8px;text-align:left;cursor:pointer;width:100%;';

      const srcCv = document.createElement('canvas');
      const srcRows = data.sources[meta.src] || [];
      srcCv.width = 32; srcCv.height = 32;
      srcCv.style.imageRendering = 'pixelated';
      const sctx = srcCv.getContext('2d');
      sctx.fillStyle = '#0f0f12';
      sctx.fillRect(0, 0, 32, 32);
      if (srcRows.length) drawGrid(sctx, srcRows, 0, 0, 2, palColors);

      const dstCv = document.createElement('canvas');
      dstCv.width = 32; dstCv.height = 32;
      dstCv.style.imageRendering = 'pixelated';
      const dctx = dstCv.getContext('2d');
      dctx.fillStyle = '#0f0f12';
      dctx.fillRect(0, 0, 32, 32);
      drawGrid(dctx, state.tiles[meta.id], 0, 0, 2, palColors);

      const info = document.createElement('div');
      info.innerHTML = `<div style="font-size:0.82rem;font-weight:600;color:var(--text)">${meta.label}</div>`
        + `<div style="font-size:0.72rem;color:var(--muted)">16x16 source -> 16x16 metatile</div>`;

      card.appendChild(srcCv);
      card.appendChild(dstCv);
      card.appendChild(info);
      card.addEventListener('click', () => {
        state.selectedId = meta.id;
        saveState();
        renderAll();
      });
      host.appendChild(card);
    }
  }

  function renderEditor(palColors) {
    const cv = document.getElementById('snk-editor-canvas');
    if (!cv) return;
    const ctx = cv.getContext('2d');
    const rows = state.tiles[state.selectedId];
    const cell = 16;
    ctx.fillStyle = '#0f0f12';
    ctx.fillRect(0, 0, 256, 256);
    drawGrid(ctx, rows, 0, 0, cell, palColors);

    ctx.strokeStyle = 'rgba(255,255,255,0.12)';
    ctx.lineWidth = 1;
    for (let i = 1; i < 16; i++) {
      ctx.beginPath(); ctx.moveTo(i * cell + 0.5, 0); ctx.lineTo(i * cell + 0.5, 256); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(0, i * cell + 0.5); ctx.lineTo(256, i * cell + 0.5); ctx.stroke();
    }
    // 8x8 NES tile quadrant crosshairs
    ctx.strokeStyle = 'rgba(255,215,100,0.35)';
    ctx.beginPath(); ctx.moveTo(128.5, 0); ctx.lineTo(128.5, 256); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(0, 128.5); ctx.lineTo(256, 128.5); ctx.stroke();

    const hintEl = document.getElementById('snk-editor-hint');
    const meta = TILE_META.find(m => m.id === state.selectedId);
    if (hintEl && meta) hintEl.textContent = `${meta.label} — ${meta.hint}`;

    const outEl = document.getElementById('snk-export-text');
    if (outEl) {
      const blocks = TILE_META.map(m => {
        const lines = state.tiles[m.id].map(r => `    '${r}',`).join('\n');
        return `${m.id} = [\n${lines}\n]`;
      });
      outEl.value = blocks.join('\n\n');
    }
  }

  function renderArenaPreview() {
    const cv = document.getElementById('snk-arena-canvas');
    if (!cv) return;
    const ctx = cv.getContext('2d');
    const palColors = (PALETTES[state.palId] || PALETTES.p6_barba).colors;
    const T = state.tiles;

    ctx.fillStyle = '#0b0b0e';
    ctx.fillRect(0, 0, cv.width, cv.height);

    // Draw 16x16 metatile grid scaled 2x (32px per cell) on a 12x9 mini-arena (384x288)
    const S = 2;
    const cell = 16 * S;
    ctx.strokeStyle = 'rgba(255,255,255,0.05)';
    for (let x = 0; x <= cv.width; x += cell) {
      ctx.beginPath(); ctx.moveTo(x + 0.5, 0); ctx.lineTo(x + 0.5, cv.height); ctx.stroke();
    }
    for (let y = 0; y <= cv.height; y += cell) {
      ctx.beginPath(); ctx.moveTo(0, y + 0.5); ctx.lineTo(cv.width, y + 0.5); ctx.stroke();
    }

    const corner_ur = T.corner_ur;
    const corner_ul = flipH(corner_ur);
    const corner_dl = flipV(corner_ul);
    const corner_dr = flipV(corner_ur);
    const tail_r = T.tail_r;
    const tail_l = flipH(tail_r);
    const tail_u = rotCw(tail_l);
    const tail_d = flipV(tail_u);

    const open = state.jawOpen || (state.animating && ((state.tick >> 4) & 1) === 1);
    const hl = open ? T.head_open_l : T.head_closed_l;
    const hr = flipH(hl);
    const hu = rotCw(hl);
    const hd = flipV(hu);

    // Draw winding snake in center-left + 4 heading orientations at bottom
    const placements = [
      // S-curve Barba moving left toward food
      [3, 2, hl], [4, 2, T.torso_h], [5, 2, corner_dl],
      [5, 3, T.torso_v],
      [5, 4, corner_ur], [6, 4, T.torso_h], [7, 4, tail_r],
      // Upward mini-snake on right
      [9, 2, hu], [9, 3, T.torso_v], [9, 4, tail_d],
      // Downward mini-snake on left
      [1, 2, tail_u], [1, 3, T.torso_v], [1, 4, hd],
      // Straight right-facing snake along bottom
      [2, 7, tail_l], [3, 7, T.torso_h], [4, 7, corner_ul], [4, 6, T.torso_v],
      [6, 7, tail_l], [7, 7, T.torso_h], [8, 7, T.torso_h], [9, 7, hr],
    ];
    for (const [cx, cy, tile] of placements) {
      drawGrid(ctx, tile, cx * cell, cy * cell, S, palColors);
    }

    // Draw food jar ahead of main left-facing head at (3, 2) -> put food at (2, 2)
    ctx.fillStyle = '#ea9e22';
    ctx.fillRect(2 * cell + 8, 2 * cell + 10, 16, 16);
    ctx.fillStyle = '#f7d8a5';
    ctx.fillRect(2 * cell + 12, 2 * cell + 6, 8, 4);
  }

  function renderAll() {
    const palColors = (PALETTES[state.palId] || PALETTES.p6_barba).colors;
    renderPaletteSwatches(palColors);
    renderTileList(palColors);
    renderEditor(palColors);
    renderArenaPreview();
  }

  function wire() {
    const palSel = document.getElementById('snk-pal');
    if (palSel) {
      palSel.innerHTML = '';
      for (const [id, info] of Object.entries(PALETTES)) {
        const opt = document.createElement('option');
        opt.value = id; opt.textContent = info.label;
        palSel.appendChild(opt);
      }
      palSel.value = state.palId;
      palSel.addEventListener('change', () => { state.palId = palSel.value; saveState(); renderAll(); });
    }

    const presetSel = document.getElementById('snk-head-preset');
    if (presetSel) {
      presetSel.innerHTML = '';
      for (const [id, info] of Object.entries(data.head_presets)) {
        const opt = document.createElement('option');
        opt.value = id; opt.textContent = info.label;
        presetSel.appendChild(opt);
      }
      presetSel.value = state.headPreset;
      presetSel.addEventListener('change', () => {
        const p = data.head_presets[presetSel.value];
        if (!p) return;
        state.headPreset = presetSel.value;
        state.tiles.head_closed_l = p.head_closed_l.slice();
        state.tiles.head_open_l = p.head_open_l.slice();
        saveState();
        renderAll();
      });
    }

    const jawBtn = document.getElementById('snk-jaw-btn');
    if (jawBtn) {
      jawBtn.addEventListener('click', () => {
        state.animating = false;
        state.jawOpen = !state.jawOpen;
        saveState();
        renderAll();
      });
    }

    const animBtn = document.getElementById('snk-anim-btn');
    if (animBtn) {
      animBtn.addEventListener('click', () => {
        state.animating = !state.animating;
        animBtn.textContent = state.animating ? 'Pause Jaw Chomp' : 'Animate Jaw Chomp';
        renderAll();
      });
    }

    const resetBtn = document.getElementById('snk-reset-btn');
    if (resetBtn) {
      resetBtn.addEventListener('click', () => {
        state.tiles = cloneTiles(data.tiles);
        state.headPreset = 'lit_16';
        if (presetSel) presetSel.value = 'lit_16';
        saveState();
        renderAll();
      });
    }

    const copyBtn = document.getElementById('snk-copy-btn');
    if (copyBtn) {
      copyBtn.addEventListener('click', () => {
        const outEl = document.getElementById('snk-export-text');
        if (!outEl) return;
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(outEl.value);
        }
        copyBtn.textContent = 'Copied!';
        setTimeout(() => { copyBtn.textContent = 'Copy Python Tiles'; }, 1200);
      });
    }

    const cv = document.getElementById('snk-editor-canvas');
    if (cv) {
      let painting = false;
      const paintAt = evt => {
        const rect = cv.getBoundingClientRect();
        const x = Math.floor(((evt.clientX - rect.left) / rect.width) * 16);
        const y = Math.floor(((evt.clientY - rect.top) / rect.height) * 16);
        if (x < 0 || x >= 16 || y < 0 || y >= 16) return;
        const rows = state.tiles[state.selectedId].slice();
        const ch = String(evt.button === 2 ? 0 : state.brush);
        const row = rows[y];
        if (row[x] === ch) return;
        rows[y] = row.slice(0, x) + ch + row.slice(x + 1);
        state.tiles[state.selectedId] = rows;
        saveState();
        renderAll();
      };
      cv.addEventListener('mousedown', e => { painting = true; paintAt(e); });
      window.addEventListener('mouseup', () => { painting = false; });
      cv.addEventListener('mousemove', e => { if (painting) paintAt(e); });
      cv.addEventListener('contextmenu', e => { e.preventDefault(); paintAt(e); });
    }

    renderAll();
    setInterval(() => {
      if (!state.animating) return;
      state.tick++;
      renderArenaPreview();
    }, 35);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', wire);
  } else {
    wire();
  }
})();
