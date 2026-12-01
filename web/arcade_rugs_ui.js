(() => {
  const data = window.ARCADE_RUGS_DATA;
  if (!data) return;

  const STORAGE_KEY = 'barba_arcade_booth_combos_v1';
  const PAL_STORAGE_KEY = 'barba_arcade_palettes_v1';
  const ROOM_BG_STORAGE_KEY = 'barba_arcade_room_bg_v1';
  const zoomSelect = document.getElementById('ar-zoom');
  const bugCheck = document.getElementById('ar-attr-bug');
  const progressEl = document.getElementById('ar-progress');
  const copyCombosBtn = document.getElementById('ar-copy-combos');
  const gamePillsEl = document.getElementById('ar-game-pills');
  const palEditorEl = document.getElementById('ar-pal-editor');

  const activeTitleEl = document.getElementById('ar-active-game-title');
  const activeMetaEl = document.getElementById('ar-active-game-meta');
  const markDoneBtn = document.getElementById('ar-mark-done');
  const doneNextBtn = document.getElementById('ar-done-next');
  const liveBoothCanvas = document.getElementById('ar-live-booth');
  const comboSummaryEl = document.getElementById('ar-combo-summary');

  const marqueeStripEl = document.getElementById('ar-marquee-strip');
  const doorStripEl = document.getElementById('ar-door-strip');
  const rugStripEl = document.getElementById('ar-rug-strip');
  const wallStripEl = document.getElementById('ar-wall-strip');
  const floorStripEl = document.getElementById('ar-floor-strip');
  const signPalPillsEl = document.getElementById('ar-sign-pal-pills');
  const doorPalPillsEl = document.getElementById('ar-door-pal-pills');
  const rugPalPillsEl = document.getElementById('ar-rug-pal-pills');
  const allBoothsEl = document.getElementById('ar-all-booths');

  const sbTargetLabel = document.getElementById('ar-sb-target');
  const sbTileCount = document.getElementById('ar-sb-tile-count');
  const sbGridToggle = document.getElementById('ar-sb-grid-toggle');
  const sbMirrorBtn = document.getElementById('ar-sb-mirror');
  const sbResetBtn = document.getElementById('ar-sb-reset');
  const sbCopyBtn = document.getElementById('ar-sb-copy');
  const sbPalEl = document.getElementById('ar-sb-palette');
  const sbEditor = document.getElementById('ar-sb-editor');
  const sbPreview = document.getElementById('ar-sb-preview');
  if (!liveBoothCanvas || !marqueeStripEl || !doorStripEl || !rugStripEl) return;

  const RUG_W = 48;
  const RUG_H = 16;

  let zoom = 3;
  let simAttrBug = false;
  let activeGameId = data.games[0].id;
  let activeBrush = 2;
  let showTileGrid = true;
  let painting = false;
  let editingPalId = data.palettes[0].id;
  let editingColorIdx = 1; // 1 = Primary, 2 = White/Accent, 3 = Secondary

  // Curated NES 2C02 master palette swatches (rows: $0x, $1x, $2x, $3x; cols: $x0..$xC)
  const NES_SWATCHES = [
    ['$00', '#545454'], ['$01', '#001E74'], ['$02', '#081090'], ['$03', '#300088'], ['$04', '#440064'], ['$05', '#5C0030'], ['$06', '#540400'], ['$07', '#3C1800'], ['$08', '#202A00'], ['$09', '#083A00'], ['$0A', '#004000'], ['$0B', '#003C00'], ['$0C', '#00323C'],
    ['$10', '#989698'], ['$11', '#084CC4'], ['$12', '#3032EC'], ['$13', '#5C1EE4'], ['$14', '#8814B0'], ['$15', '#A01464'], ['$16', '#982220'], ['$17', '#783C00'], ['$18', '#545A00'], ['$19', '#287200'], ['$1A', '#087C00'], ['$1B', '#007628'], ['$1C', '#006678'],
    ['$20', '#ECEEEC'], ['$21', '#4C9AEC'], ['$22', '#787CEC'], ['$23', '#B062EC'], ['$24', '#E454EC'], ['$25', '#EC58B4'], ['$26', '#EC6A64'], ['$27', '#D48820'], ['$28', '#A0AA00'], ['$29', '#74C400'], ['$2A', '#4CD020'], ['$2B', '#38CC6C'], ['$2C', '#38B4CC'],
    ['$30', '#FFFEFF'], ['$31', '#A8CCEC'], ['$32', '#BCBCEC'], ['$33', '#D4B2EC'], ['$34', '#ECAEEC'], ['$35', '#ECAED4'], ['$36', '#ECB4B0'], ['$37', '#E4C490'], ['$38', '#CCD278'], ['$39', '#B4DE78'], ['$3A', '#A8E290'], ['$3B', '#98E2B4'], ['$3C', '#A0D6E4'],
  ];

  // Load saved custom palettes (Pal 0 / Pal 1 / Pal 2 / Pal 3)
  function defaultPalettes() {
    const list = data.palettes.map((p) => ({ ...p, colors: p.colors.slice() }));
    list.push({
      id: 'pal3',
      idx: 3,
      label: 'Pal 3 (Wall & Floor)',
      colors: (data.brick_palette || ['#000000', '#B53120', '#FF866D', '#FFFEFF']).slice(),
    });
    return list;
  }
  let palettes = defaultPalettes();
  try {
    const savedPals = JSON.parse(localStorage.getItem(PAL_STORAGE_KEY) || 'null');
    if (Array.isArray(savedPals)) {
      for (const sp of savedPals) {
        const target = palettes.find((p) => p.id === sp.id);
        if (target && Array.isArray(sp.colors) && sp.colors.length === 4) {
          target.colors = sp.colors.slice();
        }
      }
    }
  } catch {
    palettes = defaultPalettes();
  }

  function savePalettes() {
    try {
      localStorage.setItem(PAL_STORAGE_KEY, JSON.stringify(palettes.map((p) => ({ id: p.id, colors: p.colors }))));
    } catch {
      // ignore storage quota errors
    }
  }

  let roomBg = { wall: 'current_brick', floor: 'current_floor' };
  try {
    const savedBg = JSON.parse(localStorage.getItem(ROOM_BG_STORAGE_KEY) || 'null');
    if (savedBg && typeof savedBg === 'object') {
      if (savedBg.wall) roomBg.wall = savedBg.wall;
      if (savedBg.floor) roomBg.floor = savedBg.floor;
    }
  } catch {
    roomBg = { wall: 'current_brick', floor: 'current_floor' };
  }

  function saveRoomBg() {
    try {
      localStorage.setItem(ROOM_BG_STORAGE_KEY, JSON.stringify(roomBg));
    } catch {
      // ignore storage quota errors
    }
  }

  function findWall(id) {
    return (data.walls || []).find((w) => w.id === id) || (data.walls && data.walls[0]);
  }
  function findFloor(id) {
    return (data.floors || []).find((f) => f.id === id) || (data.floors && data.floors[0]);
  }

  // Load saved per-game combos
  let combos = {};
  try {
    combos = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}') || {};
  } catch {
    combos = {};
  }
  for (const g of data.games) {
    if (!combos[g.id]) {
      combos[g.id] = {
        marquee: 'current_marquee',
        door: 'current_door',
        rug: 'current_rom',
        sign_pal: g.sign_pal,
        door_pal: g.door_pal,
        rug_pal: g.rug_pal,
        done: false,
      };
    } else {
      if (!combos[g.id].sign_pal) combos[g.id].sign_pal = g.sign_pal;
      if (!combos[g.id].door_pal) combos[g.id].door_pal = g.door_pal;
      if (!combos[g.id].rug_pal) combos[g.id].rug_pal = g.rug_pal;
    }
  }

  function saveCombos() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(combos));
    } catch {
      // ignore storage quota errors
    }
  }

  function findGame(id) {
    return data.games.find((g) => g.id === id) || data.games[0];
  }
  function findPal(id) {
    return palettes.find((p) => p.id === id) || palettes[0];
  }
  function findRug(id) {
    return data.candidates.find((c) => c.id === id) || data.candidates[0];
  }
  function findDoor(id) {
    return data.doors.find((d) => d.id === id) || data.doors[0];
  }
  function findMarquee(id) {
    return data.marquees.find((m) => m.id === id) || data.marquees[0];
  }

  function cloneGrid(grid) {
    return grid.map((r) => r.slice());
  }

  let sandboxGrid = cloneGrid(findRug(combos[activeGameId].rug).grid);

  // Load real 1x NES booth backdrop image
  const bgImg = new Image();
  let bgReady = false;
  if (data.booth_bg && data.booth_bg.data_uri) {
    bgImg.onload = () => {
      bgReady = true;
      renderAll();
    };
    bgImg.src = data.booth_bg.data_uri;
  }

  function countUniqueTiles(grid) {
    const seen = new Set();
    for (let ty = 0; ty < 2; ty++) {
      for (let tx = 0; tx < 6; tx++) {
        let key = '';
        for (let r = 0; r < 8; r++) {
          key += grid[ty * 8 + r].slice(tx * 8, (tx + 1) * 8) + '|';
        }
        seen.add(key);
      }
    }
    return seen.size;
  }

  function drawTile8x8(ctx, tileRows, ox, oy, scale, palette, flipX = false, flipY = false) {
    for (let y = 0; y < 8; y++) {
      const row = tileRows[flipY ? 7 - y : y];
      for (let x = 0; x < 8; x++) {
        const ci = parseInt(row[flipX ? 7 - x : x], 10) || 0;
        ctx.fillStyle = palette[ci];
        ctx.fillRect(ox + x * scale, oy + y * scale, scale, scale);
      }
    }
  }

  function drawGrid(ctx, grid, ox, oy, scale, palette) {
    for (let y = 0; y < grid.length; y++) {
      const row = grid[y];
      for (let x = 0; x < row.length; x++) {
        const ci = parseInt(row[x], 10) || 0;
        ctx.fillStyle = palette[ci];
        ctx.fillRect(ox + x * scale, oy + y * scale, scale, scale);
      }
    }
  }

  function drawMarqueeFrame(ctx, marquee, ox, oy, scale, palette) {
    // 10 tiles wide x 4 tiles tall outer border (corners at 0,9; h_rail at 1..8 top & bottom; v_bar at rows 1..2 cols 0 & 9)
    // Mirror corners/rails/bars across X and Y so asymmetric bevels, trims, and bulbs face inward on all 4 sides.
    for (let tx = 0; tx < 10; tx++) {
      const isCorner = tx === 0 || tx === 9;
      const topTile = isCorner ? marquee.corner : marquee.h_rail;
      const flipX = tx === 9;
      drawTile8x8(ctx, topTile, ox + tx * 8 * scale, oy, scale, palette, flipX, false);
      drawTile8x8(ctx, topTile, ox + tx * 8 * scale, oy + 24 * scale, scale, palette, flipX, true);
    }
    for (let ty = 1; ty <= 2; ty++) {
      drawTile8x8(ctx, marquee.v_bar, ox, oy + ty * 8 * scale, scale, palette, false, false);
      drawTile8x8(ctx, marquee.v_bar, ox + 72 * scale, oy + ty * 8 * scale, scale, palette, true, false);
    }
  }

  function renderBooth(canvas, game, combo, scale, customRugGrid) {
    const bg = data.booth_bg;
    const W = bg.w;
    const H = bg.h;
    canvas.width = W * scale;
    canvas.height = H * scale;
    const ctx = canvas.getContext('2d');
    ctx.imageSmoothingEnabled = false;

    const pal3 = findPal('pal3').colors;
    const defaultPal3 = data.brick_palette || ['#000000', '#B53120', '#FF866D', '#FFFEFF'];
    const isDefaultBg =
      roomBg.wall === 'current_brick' &&
      roomBg.floor === 'current_floor' &&
      pal3.every((c, i) => c.toUpperCase() === defaultPal3[i].toUpperCase());

    if (isDefaultBg && bgReady) {
      ctx.drawImage(bgImg, 0, 0, W * scale, H * scale);
    } else {
      ctx.fillStyle = '#000000';
      ctx.fillRect(0, 0, W * scale, H * scale);
      const wallObj = findWall(roomBg.wall);
      const floorObj = findFloor(roomBg.floor);
      if (wallObj) {
        for (let wy = 0; wy < bg.rug_y; wy += 8) {
          for (let wx = 0; wx < W; wx += 16) {
            drawGrid(ctx, wallObj.tile, wx * scale, wy * scale, scale, pal3);
          }
        }
      }
      if (floorObj) {
        for (let fy = bg.rug_y; fy < H; fy += 8) {
          for (let fx = 0; fx < W; fx += 16) {
            drawGrid(ctx, floorObj.tile, fx * scale, fy * scale, scale, pal3);
          }
        }
      }
      // Clear sign & door backdrop to black before drawing marquee/text/door
      ctx.fillStyle = '#000000';
      ctx.fillRect(bg.sign_x * scale, bg.sign_y * scale, 80 * scale, 32 * scale);
      ctx.fillRect(bg.door_x * scale, bg.door_y * scale, 16 * scale, 48 * scale);
    }

    const signPal = findPal(combo.sign_pal || game.sign_pal).colors;
    const doorPal = findPal(combo.door_pal || game.door_pal).colors;
    const rugPal = findPal(combo.rug_pal || game.rug_pal).colors;

    // 1) Marquee frame + game title text (8x2 tiles inside frame)
    const marquee = findMarquee(combo.marquee);
    drawMarqueeFrame(ctx, marquee, bg.sign_x * scale, bg.sign_y * scale, scale, signPal);
    if (data.font_tiles && Array.isArray(game.sign_lines)) {
      const blankTile = data.font_tiles[' '] || [
        '00000000', '00000000', '00000000', '00000000',
        '00000000', '00000000', '00000000', '00000000',
      ];
      for (let ty = 0; ty < 2; ty++) {
        const line = (game.sign_lines[ty] || '').padEnd(8, ' ');
        for (let tx = 0; tx < 8; tx++) {
          const ch = line[tx];
          const tile = data.font_tiles[ch] || blankTile;
          drawTile8x8(
            ctx,
            tile,
            (bg.sign_x + 8 + tx * 8) * scale,
            (bg.sign_y + 8 + ty * 8) * scale,
            scale,
            signPal
          );
        }
      }
    }

    // 2) Door (16x48)
    const door = findDoor(combo.door);
    drawGrid(ctx, door.grid, bg.door_x * scale, bg.door_y * scale, scale, doorPal);

    // 3) Rug (48x16)
    const rugGrid = customRugGrid || findRug(combo.rug).grid;
    const useBug = simAttrBug || (combo.rug === 'current_rom' && !customRugGrid);
    const brickPal = pal3;
    for (let y = 0; y < RUG_H; y++) {
      const row = rugGrid[y];
      for (let x = 0; x < RUG_W; x++) {
        const ci = parseInt(row[x], 10) || 0;
        const pal = useBug && x >= 32 ? brickPal : rugPal;
        ctx.fillStyle = pal[ci];
        ctx.fillRect((bg.rug_x + x) * scale, (bg.rug_y + y) * scale, scale, scale);
      }
    }
  }

  function renderGamePills() {
    if (!gamePillsEl) return;
    gamePillsEl.innerHTML = '';
    let doneCount = 0;
    for (const g of data.games) {
      const c = combos[g.id];
      if (c.done) doneCount++;
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.textContent = `#${String(g.id).padStart(2, '0')} ${g.name}` + (c.done ? ' ✓' : '');
      if (g.id === activeGameId) {
        btn.className = 'primary';
      } else if (c.done) {
        btn.style.borderColor = '#3fb950';
      }
      btn.addEventListener('click', () => {
        activeGameId = g.id;
        sandboxGrid = cloneGrid(findRug(combos[g.id].rug).grid);
        renderAll();
      });
      gamePillsEl.appendChild(btn);
    }
    if (progressEl) {
      progressEl.textContent = `${doneCount} / ${data.games.length} Done`;
    }
  }

  function renderPalPills(container, currentPalId, onSelect) {
    if (!container) return;
    container.innerHTML = '';
    const orderedIds = ['pal0', 'pal1', 'pal2'];
    for (const pid of orderedIds) {
      const p = findPal(pid);
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.style.display = 'inline-flex';
      btn.style.alignItems = 'center';
      btn.style.gap = '3px';
      btn.style.padding = '2px 7px';
      btn.style.fontSize = '0.72rem';
      if (currentPalId === p.id) btn.className = 'primary';
      const lbl = document.createElement('span');
      lbl.textContent = `Pal ${p.idx}`;
      btn.appendChild(lbl);
      for (const ci of [1, 2, 3]) {
        const sw = document.createElement('span');
        sw.style.width = '8px';
        sw.style.height = '8px';
        sw.style.borderRadius = '2px';
        sw.style.border = '1px solid rgba(255,255,255,0.35)';
        sw.style.background = p.colors[ci];
        btn.appendChild(sw);
      }
      btn.addEventListener('click', () => {
        onSelect(p.id);
        saveCombos();
        renderAll();
      });
      container.appendChild(btn);
    }
  }

  function renderPaletteEditor() {
    if (!palEditorEl) return;
    palEditorEl.innerHTML = '';

    const palRows = document.createElement('div');
    palRows.style.display = 'flex';
    palRows.style.gap = '12px';
    palRows.style.flexWrap = 'wrap';
    palRows.style.alignItems = 'center';

    const slotNames = ['0: Black', '1: Primary', '2: White', '3: Secondary'];
    for (const p of palettes) {
      const box = document.createElement('div');
      box.style.display = 'flex';
      box.style.alignItems = 'center';
      box.style.gap = '6px';
      box.style.padding = '4px 8px';
      box.style.border = '1px solid var(--border)';
      box.style.borderRadius = '6px';
      if (p.id === editingPalId) {
        box.style.borderColor = 'var(--ember)';
      }

      const title = document.createElement('span');
      title.textContent = `Pal ${p.idx}:`;
      title.style.fontSize = '0.78rem';
      title.style.fontWeight = '600';
      box.appendChild(title);

      for (const ci of [1, 2, 3]) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.title = `Edit Pal ${p.idx} ${slotNames[ci]}`;
        btn.style.display = 'inline-flex';
        btn.style.alignItems = 'center';
        btn.style.gap = '4px';
        btn.style.padding = '2px 6px';
        btn.style.fontSize = '0.72rem';
        if (p.id === editingPalId && ci === editingColorIdx) {
          btn.className = 'primary';
        }
        const sw = document.createElement('span');
        sw.style.width = '12px';
        sw.style.height = '12px';
        sw.style.borderRadius = '3px';
        sw.style.border = '1px solid rgba(255,255,255,0.4)';
        sw.style.background = p.colors[ci];
        btn.appendChild(sw);
        btn.appendChild(document.createTextNode(ci === 1 ? 'Pri' : ci === 2 ? 'Wht' : 'Sec'));
        btn.addEventListener('click', () => {
          editingPalId = p.id;
          editingColorIdx = ci;
          renderPaletteEditor();
        });
        box.appendChild(btn);
      }
      palRows.appendChild(box);
    }

    const resetPalsBtn = document.createElement('button');
    resetPalsBtn.type = 'button';
    resetPalsBtn.textContent = 'Reset Palettes';
    resetPalsBtn.style.fontSize = '0.76rem';
    resetPalsBtn.addEventListener('click', () => {
      palettes = defaultPalettes();
      savePalettes();
      renderAll();
    });
    palRows.appendChild(resetPalsBtn);

    const resetAssignmentsBtn = document.createElement('button');
    resetAssignmentsBtn.type = 'button';
    resetAssignmentsBtn.textContent = 'Reset Game Pal Assignments';
    resetAssignmentsBtn.style.fontSize = '0.76rem';
    resetAssignmentsBtn.addEventListener('click', () => {
      for (const g of data.games) {
        combos[g.id].sign_pal = g.sign_pal;
        combos[g.id].door_pal = g.door_pal;
        combos[g.id].rug_pal = g.rug_pal;
      }
      saveCombos();
      renderAll();
    });
    palRows.appendChild(resetAssignmentsBtn);
    palEditorEl.appendChild(palRows);

    const activeEditPal = findPal(editingPalId);
    const hint = document.createElement('div');
    hint.style.fontSize = '0.75rem';
    hint.style.color = 'var(--muted)';
    hint.textContent = `Picking NES color for Pal ${activeEditPal.idx} — ${slotNames[editingColorIdx]} (current: ${activeEditPal.colors[editingColorIdx]}):`;
    palEditorEl.appendChild(hint);

    const grid = document.createElement('div');
    grid.style.display = 'grid';
    grid.style.gridTemplateColumns = 'repeat(13, 22px)';
    grid.style.gap = '3px';
    for (const [nesCode, hex] of NES_SWATCHES) {
      const swBtn = document.createElement('button');
      swBtn.type = 'button';
      swBtn.title = `${nesCode} (${hex})`;
      swBtn.style.width = '22px';
      swBtn.style.height = '18px';
      swBtn.style.padding = '0';
      swBtn.style.borderRadius = '3px';
      swBtn.style.background = hex;
      swBtn.style.border = activeEditPal.colors[editingColorIdx].toUpperCase() === hex.toUpperCase()
        ? '2px solid #FFFEFF'
        : '1px solid rgba(255,255,255,0.22)';
      swBtn.addEventListener('click', () => {
        activeEditPal.colors[editingColorIdx] = hex;
        savePalettes();
        renderAll();
      });
      grid.appendChild(swBtn);
    }
    palEditorEl.appendChild(grid);
  }

  function renderActiveComposer() {
    const game = findGame(activeGameId);
    const combo = combos[game.id];
    const signPal = findPal(combo.sign_pal || game.sign_pal);
    const doorPal = findPal(combo.door_pal || game.door_pal);
    const rugPal = findPal(combo.rug_pal || game.rug_pal);

    if (activeTitleEl) {
      activeTitleEl.textContent = `#${String(game.id).padStart(2, '0')} — ${game.name}` + (combo.done ? ' (Done ✓)' : '');
    }
    if (activeMetaEl) {
      activeMetaEl.textContent = `Sign: Pal ${signPal.idx} · Door: Pal ${doorPal.idx} · Rug: Pal ${rugPal.idx}`;
    }
    if (markDoneBtn) {
      markDoneBtn.textContent = combo.done ? 'Reopen (Mark Pending)' : 'Mark Done';
    }

    renderPalPills(signPalPillsEl, signPal.id, (pid) => { combo.sign_pal = pid; });
    renderPalPills(doorPalPillsEl, doorPal.id, (pid) => { combo.door_pal = pid; });
    renderPalPills(rugPalPillsEl, rugPal.id, (pid) => { combo.rug_pal = pid; });

    renderBooth(liveBoothCanvas, game, combo, zoom);

    if (comboSummaryEl) {
      const m = findMarquee(combo.marquee);
      const d = findDoor(combo.door);
      const r = findRug(combo.rug);
      comboSummaryEl.textContent = `Combo: ${m.label} + ${d.label} + ${r.label}`;
    }

    // 1. Marquee strip
    marqueeStripEl.innerHTML = '';
    for (const m of data.marquees) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.style.display = 'flex';
      btn.style.flexDirection = 'column';
      btn.style.alignItems = 'center';
      btn.style.gap = '4px';
      btn.style.padding = '6px 8px';
      if (combo.marquee === m.id) btn.className = 'primary';

      const cv = document.createElement('canvas');
      cv.width = 24 * 2;
      cv.height = 16 * 2;
      cv.style.imageRendering = 'pixelated';
      const ctx = cv.getContext('2d');
      drawTile8x8(ctx, m.corner, 0, 0, 2, signPal.colors);
      drawTile8x8(ctx, m.h_rail, 16, 0, 2, signPal.colors);
      drawTile8x8(ctx, m.h_rail, 32, 0, 2, signPal.colors);
      drawTile8x8(ctx, m.v_bar, 0, 16, 2, signPal.colors);
      btn.appendChild(cv);

      const lbl = document.createElement('span');
      lbl.textContent = m.label.replace(/^Marquee [A-Z]: /, '').replace('Current ROM Marquee ($CA-$CC)', 'Current');
      lbl.style.fontSize = '0.72rem';
      btn.appendChild(lbl);

      btn.addEventListener('click', () => {
        combo.marquee = m.id;
        saveCombos();
        renderAll();
      });
      marqueeStripEl.appendChild(btn);
    }

    // 2. Door strip
    doorStripEl.innerHTML = '';
    for (const d of data.doors) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.style.display = 'flex';
      btn.style.flexDirection = 'column';
      btn.style.alignItems = 'center';
      btn.style.gap = '4px';
      btn.style.padding = '6px 8px';
      if (combo.door === d.id) btn.className = 'primary';

      const cv = document.createElement('canvas');
      cv.width = 16 * 2;
      cv.height = 48 * 2;
      cv.style.imageRendering = 'pixelated';
      drawGrid(cv.getContext('2d'), d.grid, 0, 0, 2, doorPal.colors);
      btn.appendChild(cv);

      const lbl = document.createElement('span');
      lbl.textContent = d.label.replace(/^Door [A-Z]: /, '').replace('Current ROM Door', 'Current');
      lbl.style.fontSize = '0.72rem';
      btn.appendChild(lbl);

      btn.addEventListener('click', () => {
        combo.door = d.id;
        saveCombos();
        renderAll();
      });
      doorStripEl.appendChild(btn);
    }

    // 3. Rug strip
    rugStripEl.innerHTML = '';
    for (const r of data.candidates) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.style.display = 'flex';
      btn.style.flexDirection = 'column';
      btn.style.alignItems = 'center';
      btn.style.gap = '4px';
      btn.style.padding = '6px 8px';
      if (combo.rug === r.id) btn.className = 'primary';

      const cv = document.createElement('canvas');
      cv.width = 48 * 2;
      cv.height = 16 * 2;
      cv.style.imageRendering = 'pixelated';
      drawGrid(cv.getContext('2d'), r.grid, 0, 0, 2, rugPal.colors);
      btn.appendChild(cv);

      const lbl = document.createElement('span');
      lbl.textContent = r.label.replace(/^Rug [A-Z]: /, '').replace('Current ROM ($A5 / $A6)', 'Current');
      lbl.style.fontSize = '0.72rem';
      btn.appendChild(lbl);

      btn.addEventListener('click', () => {
        combo.rug = r.id;
        sandboxGrid = cloneGrid(r.grid);
        saveCombos();
        renderAll();
      });
      rugStripEl.appendChild(btn);
    }

    const pal3Colors = findPal('pal3').colors;

    // 4. Wall strip (room-wide)
    if (wallStripEl && Array.isArray(data.walls)) {
      wallStripEl.innerHTML = '';
      for (const w of data.walls) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.style.display = 'flex';
        btn.style.flexDirection = 'column';
        btn.style.alignItems = 'center';
        btn.style.gap = '4px';
        btn.style.padding = '6px 8px';
        if (roomBg.wall === w.id) btn.className = 'primary';

        const cv = document.createElement('canvas');
        cv.width = 32 * 2;
        cv.height = 16 * 2;
        cv.style.imageRendering = 'pixelated';
        const wctx = cv.getContext('2d');
        drawGrid(wctx, w.tile, 0, 0, 2, pal3Colors);
        drawGrid(wctx, w.tile, 32, 0, 2, pal3Colors);
        drawGrid(wctx, w.tile, 0, 16, 2, pal3Colors);
        drawGrid(wctx, w.tile, 32, 16, 2, pal3Colors);
        btn.appendChild(cv);

        const lbl = document.createElement('span');
        lbl.textContent = w.label.replace(/^Wall [A-Z]: /, '');
        lbl.style.fontSize = '0.72rem';
        btn.appendChild(lbl);

        btn.addEventListener('click', () => {
          roomBg.wall = w.id;
          saveRoomBg();
          renderAll();
        });
        wallStripEl.appendChild(btn);
      }
    }

    // 5. Floor strip (room-wide)
    if (floorStripEl && Array.isArray(data.floors)) {
      floorStripEl.innerHTML = '';
      for (const f of data.floors) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.style.display = 'flex';
        btn.style.flexDirection = 'column';
        btn.style.alignItems = 'center';
        btn.style.gap = '4px';
        btn.style.padding = '6px 8px';
        if (roomBg.floor === f.id) btn.className = 'primary';

        const cv = document.createElement('canvas');
        cv.width = 32 * 2;
        cv.height = 16 * 2;
        cv.style.imageRendering = 'pixelated';
        const fctx = cv.getContext('2d');
        drawGrid(fctx, f.tile, 0, 0, 2, pal3Colors);
        drawGrid(fctx, f.tile, 32, 0, 2, pal3Colors);
        drawGrid(fctx, f.tile, 0, 16, 2, pal3Colors);
        drawGrid(fctx, f.tile, 32, 16, 2, pal3Colors);
        btn.appendChild(cv);

        const lbl = document.createElement('span');
        lbl.textContent = f.label.replace(/^Floor [A-Z]: /, '');
        lbl.style.fontSize = '0.72rem';
        btn.appendChild(lbl);

        btn.addEventListener('click', () => {
          roomBg.floor = f.id;
          saveRoomBg();
          renderAll();
        });
        floorStripEl.appendChild(btn);
      }
    }
  }

  function renderAllBooths() {
    if (!allBoothsEl) return;
    allBoothsEl.innerHTML = '';
    for (const g of data.games) {
      const combo = combos[g.id];
      const card = document.createElement('article');
      card.className = 'card local-only-card';
      card.style.cursor = 'pointer';
      card.style.padding = '12px';
      card.style.gap = '8px';
      if (g.id === activeGameId) {
        card.style.outline = '2px solid var(--ember)';
      }

      const hdr = document.createElement('div');
      hdr.style.display = 'flex';
      hdr.style.justifyContent = 'space-between';
      hdr.style.alignItems = 'center';
      hdr.style.marginBottom = '2px';
      const t = document.createElement('strong');
      t.textContent = `#${String(g.id).padStart(2, '0')} ${g.name}`;
      t.style.fontSize = '0.84rem';
      const st = document.createElement('span');
      st.className = 'local-pill';
      st.textContent = combo.done ? 'Done ✓' : 'Pending';
      if (combo.done) st.style.borderColor = '#3fb950';
      hdr.appendChild(t);
      hdr.appendChild(st);
      card.appendChild(hdr);

      const cv = document.createElement('canvas');
      cv.style.imageRendering = 'pixelated';
      cv.style.borderRadius = '6px';
      cv.style.border = '1px solid var(--border)';
      cv.style.display = 'block';
      cv.style.maxWidth = '100%';
      cv.style.height = 'auto';
      renderBooth(cv, g, combo, 2);
      card.appendChild(cv);

      const sub = document.createElement('div');
      sub.style.fontSize = '0.74rem';
      sub.style.color = 'var(--muted)';
      sub.textContent =
        `${findMarquee(combo.marquee).label.split(':')[0]} · ` +
        `${findDoor(combo.door).label.split(':')[0]} · ` +
        `${findRug(combo.rug).label.split(':')[0]}`;
      card.appendChild(sub);

      card.addEventListener('click', () => {
        activeGameId = g.id;
        sandboxGrid = cloneGrid(findRug(combos[g.id].rug).grid);
        renderAll();
        liveBoothCanvas.scrollIntoView({ behavior: 'smooth', block: 'center' });
      });
      allBoothsEl.appendChild(card);
    }
  }

  function renderPaletteBar() {
    if (!sbPalEl) return;
    sbPalEl.innerHTML = '';
    const game = findGame(activeGameId);
    const combo = combos[game.id];
    const pal = findPal(combo.rug_pal || game.rug_pal);
    const names = ['0: Black', '1: Primary', '2: White', '3: Secondary'];
    pal.colors.forEach((hex, idx) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.style.display = 'inline-flex';
      btn.style.alignItems = 'center';
      btn.style.gap = '6px';
      if (idx === activeBrush) btn.className = 'primary';
      const swatch = document.createElement('span');
      swatch.style.width = '14px';
      swatch.style.height = '14px';
      swatch.style.borderRadius = '3px';
      swatch.style.border = '1px solid rgba(255,255,255,0.35)';
      swatch.style.background = hex;
      btn.appendChild(swatch);
      btn.appendChild(document.createTextNode(names[idx]));
      btn.addEventListener('click', () => {
        activeBrush = idx;
        renderPaletteBar();
      });
      sbPalEl.appendChild(btn);
    });
  }

  function renderSandbox() {
    if (!sbEditor || !sbPreview) return;
    const cell = 14;
    sbEditor.width = RUG_W * cell;
    sbEditor.height = RUG_H * cell;
    const ctx = sbEditor.getContext('2d');
    const game = findGame(activeGameId);
    const combo = combos[game.id];
    const pal = findPal(combo.rug_pal || game.rug_pal).colors;

    for (let y = 0; y < RUG_H; y++) {
      const row = sandboxGrid[y];
      for (let x = 0; x < RUG_W; x++) {
        const ci = parseInt(row[x], 10) || 0;
        ctx.fillStyle = pal[ci];
        ctx.fillRect(x * cell, y * cell, cell, cell);
      }
    }

    if (showTileGrid) {
      ctx.strokeStyle = 'rgba(255,255,255,0.12)';
      ctx.lineWidth = 1;
      for (let x = 1; x < RUG_W; x++) {
        ctx.beginPath();
        ctx.moveTo(x * cell + 0.5, 0);
        ctx.lineTo(x * cell + 0.5, RUG_H * cell);
        ctx.stroke();
      }
      for (let y = 1; y < RUG_H; y++) {
        ctx.beginPath();
        ctx.moveTo(0, y * cell + 0.5);
        ctx.lineTo(RUG_W * cell, y * cell + 0.5);
        ctx.stroke();
      }
      ctx.strokeStyle = 'rgba(255,210,90,0.65)';
      ctx.lineWidth = 1.5;
      for (let tx = 8; tx < RUG_W; tx += 8) {
        ctx.beginPath();
        ctx.moveTo(tx * cell, 0);
        ctx.lineTo(tx * cell, RUG_H * cell);
        ctx.stroke();
      }
      ctx.beginPath();
      ctx.moveTo(0, 8 * cell);
      ctx.lineTo(RUG_W * cell, 8 * cell);
      ctx.stroke();
    }

    renderBooth(sbPreview, game, combo, 3, sandboxGrid);
    if (sbTargetLabel) sbTargetLabel.textContent = findRug(combo.rug).label;
    if (sbTileCount) {
      const n = countUniqueTiles(sandboxGrid);
      sbTileCount.textContent = `${n} unique 8x8 tile${n === 1 ? '' : 's'}`;
    }
  }

  function renderAll() {
    renderGamePills();
    renderPaletteEditor();
    renderActiveComposer();
    renderAllBooths();
    renderPaletteBar();
    renderSandbox();
    renderSideWallLab();
  }

  // --- Left & Right Side Wall Perspective Lab ---
  const swLeftCanvas = document.getElementById('ar-sw-left-canvas');
  const swRightCanvas = document.getElementById('ar-sw-right-canvas');
  const swStripEl = document.getElementById('ar-sw-strip');
  const swNoteEl = document.getElementById('ar-sw-note');
  const swEditor = document.getElementById('ar-sw-editor');
  const swBrushBar = document.getElementById('ar-sw-brush-bar');
  const swResetBtn = document.getElementById('ar-sw-reset');
  const swCopyBtn = document.getElementById('ar-sw-copy');
  const SW_STORAGE_KEY = 'barba_arcade_side_wall_v1';

  const sideWalls = Array.isArray(data.side_walls) ? data.side_walls : [];
  let activeSideWallId = sideWalls.length ? sideWalls[0].id : null;
  let customSideTile = null; // optional 8x8 override for t56
  let swBrush = 1;
  let swPainting = false;

  try {
    const savedSw = JSON.parse(localStorage.getItem(SW_STORAGE_KEY) || 'null');
    if (savedSw && typeof savedSw === 'object') {
      if (savedSw.id && sideWalls.some((w) => w.id === savedSw.id)) {
        activeSideWallId = savedSw.id;
      }
      if (Array.isArray(savedSw.custom) && savedSw.custom.length === 8) {
        customSideTile = savedSw.custom.slice();
      }
    }
  } catch {
    // ignore
  }

  function saveSideWall() {
    try {
      localStorage.setItem(
        SW_STORAGE_KEY,
        JSON.stringify({ id: activeSideWallId, custom: customSideTile })
      );
    } catch {
      // ignore
    }
  }

  function getActiveSideWall() {
    const base = sideWalls.find((w) => w.id === activeSideWallId) || sideWalls[0];
    if (!base) return null;
    if (!customSideTile) return base;
    const flipX = (t) => t.map((r) => r.split('').reverse().join(''));
    const maskWith = (t, mask) =>
      t.map((row, y) =>
        row
          .split('')
          .map((ch, x) => (mask[y][x] === '0' ? '0' : ch))
          .join('')
      );
    const t56 = customSideTile.slice();
    const t5a = flipX(t56);
    return {
      ...base,
      t56,
      t57: maskWith(t56, base.t57),
      t58: maskWith(t56, base.t58),
      t59: maskWith(t56, base.t59),
      t5a,
      t5b: maskWith(t5a, base.t5b),
    };
  }

  function getArcadePal3() {
    return data.arcade_pal3 || ['#000000', '#202A00', '#D48820', '#FFFEFF'];
  }

  function getBackWallTile8() {
    const w = findWall('arcade_grid');
    return w ? w.tile.map((r) => r.slice(0, 8)) : [
      '00000000', '01111110', '01000010', '01000010',
      '01000010', '01000010', '01111110', '00000000',
    ];
  }

  function getArcadeFloorTile8() {
    const f = findFloor('wood_planks');
    return f ? f.tile.map((r) => r.slice(0, 8)) : [
      '22222222', '01111110', '00000000', '22222222',
      '11100111', '00000000', '22222222', '01111110',
    ];
  }

  const BLANK_8X8 = Array(8).fill('00000000');

  function renderSideWallScene(canvas, side, sw, scale) {
    if (!canvas || !sw) return;
    const COLS = 12;
    const ROWS = 24; // nametable rows 4..27
    canvas.width = COLS * 8 * scale;
    canvas.height = ROWS * 8 * scale;
    const ctx = canvas.getContext('2d');
    const pal3 = getArcadePal3();
    const t54 = getBackWallTile8();
    const t5e = getArcadeFloorTile8();

    ctx.fillStyle = '#000000';
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    for (let rIdx = 0; rIdx < ROWS; rIdx++) {
      const r = rIdx + 4; // nametable row 4..27
      for (let c = 0; c < COLS; c++) {
        let tile = t54;
        if (r <= 7) {
          tile = t54;
        } else if (r >= 26) {
          tile = t5e;
        } else if (side === 'left') {
          const diagCol = r - 8; // r=8 -> 0, r=13 -> 5
          if (r <= 13) {
            if (c < diagCol) tile = sw.t56;
            else if (c === diagCol) tile = sw.t57;
            else tile = BLANK_8X8;
          } else if (r <= 17) {
            tile = c < 6 ? sw.t56 : t54;
          } else if (r === 18) {
            tile = c === 0 ? sw.t58 : c === 1 ? sw.t59 : c < 6 ? sw.t56 : t54;
          } else if (r === 19) {
            tile = c < 2 ? BLANK_8X8 : c === 2 ? sw.t58 : c === 3 ? sw.t59 : c < 6 ? sw.t56 : t54;
          } else {
            // r 20..25: 4-col tapered black exit door on cols 0..3, side wall trapezoid cols 4..5
            tile = c < 4 ? BLANK_8X8 : c < 6 ? sw.t56 : t54;
          }
        } else {
          // right side: cols 0..11 map to nametable cols 20..31
          const diagCol = 11 - (r - 8); // r=8 -> 11, r=13 -> 6
          if (r <= 13) {
            if (c < diagCol) tile = BLANK_8X8;
            else if (c === diagCol) tile = sw.t5b;
            else tile = sw.t5a;
          } else {
            tile = c >= 6 ? sw.t5a : t54;
          }
        }
        drawTile8x8(ctx, tile, c * 8 * scale, rIdx * 8 * scale, scale, pal3);
      }
    }

    // Overlay Booth 1's left edge on the Left Wall view (cols 6..11) for real scale
    if (side === 'left') {
      const g1 = data.games[0];
      const c1 = combos[g1.id] || g1;
      const signPal = findPal(c1.sign_pal || g1.sign_pal).colors;
      const doorPal = findPal(c1.door_pal || g1.door_pal).colors;
      const rugPal = findPal(c1.rug_pal || g1.rug_pal).colors;
      // Sign at col 6, row 16 (rIdx=12) -> clipped to cols 6..11
      const marquee = findMarquee(c1.marquee);
      ctx.fillStyle = '#000000';
      ctx.fillRect(6 * 8 * scale, 12 * 8 * scale, 6 * 8 * scale, 4 * 8 * scale);
      drawMarqueeFrame(ctx, marquee, 6 * 8 * scale, 12 * 8 * scale, scale, signPal);
      if (data.font_tiles && Array.isArray(g1.sign_lines)) {
        for (let ty = 0; ty < 2; ty++) {
          const line = (g1.sign_lines[ty] || '').padEnd(8, ' ');
          for (let tx = 0; tx < 5; tx++) {
            const tile = data.font_tiles[line[tx]] || BLANK_8X8;
            drawTile8x8(ctx, tile, (7 + tx) * 8 * scale, (13 + ty) * 8 * scale, scale, signPal);
          }
        }
      }
      // Door at col 10, row 20 (rIdx=16)
      const door = findDoor(c1.door);
      drawGrid(ctx, door.grid, 10 * 8 * scale, 16 * 8 * scale, scale, doorPal);
      // Rug at col 8, row 26 (rIdx=22)
      const rug = findRug(c1.rug);
      drawGrid(ctx, rug.grid, 8 * 8 * scale, 22 * 8 * scale, scale, rugPal);
    }
  }

  function renderSideWallEditor(sw) {
    if (!swEditor || !sw) return;
    const pal3 = getArcadePal3();
    const cell = 18;
    swEditor.width = 8 * cell;
    swEditor.height = 8 * cell;
    const ctx = swEditor.getContext('2d');
    for (let y = 0; y < 8; y++) {
      for (let x = 0; x < 8; x++) {
        const ci = parseInt(sw.t56[y][x], 10) || 0;
        ctx.fillStyle = pal3[ci];
        ctx.fillRect(x * cell, y * cell, cell, cell);
        ctx.strokeStyle = 'rgba(255,255,255,0.14)';
        ctx.strokeRect(x * cell + 0.5, y * cell + 0.5, cell - 1, cell - 1);
      }
    }
    if (swBrushBar) {
      swBrushBar.innerHTML = '';
      const labels = ['0: Black', '1: Olive', '2: Amber', '3: White'];
      for (let i = 0; i < 4; i++) {
        const b = document.createElement('button');
        b.type = 'button';
        b.style.display = 'inline-flex';
        b.style.alignItems = 'center';
        b.style.gap = '5px';
        b.style.padding = '3px 7px';
        b.style.fontSize = '0.75rem';
        if (swBrush === i) b.className = 'primary';
        const swEl = document.createElement('span');
        swEl.style.width = '11px';
        swEl.style.height = '11px';
        swEl.style.borderRadius = '3px';
        swEl.style.background = pal3[i];
        swEl.style.border = '1px solid rgba(255,255,255,0.4)';
        b.appendChild(swEl);
        b.appendChild(document.createTextNode(labels[i]));
        b.addEventListener('click', () => {
          swBrush = i;
          renderSideWallEditor(getActiveSideWall());
        });
        swBrushBar.appendChild(b);
      }
    }
  }

  function renderSideWallLab() {
    if (!swLeftCanvas || !swRightCanvas || !swStripEl || !sideWalls.length) return;
    const sw = getActiveSideWall();
    const pal3 = getArcadePal3();
    const previewScale = Math.max(2, Math.min(3, zoom));
    renderSideWallScene(swLeftCanvas, 'left', sw, previewScale);
    renderSideWallScene(swRightCanvas, 'right', sw, previewScale);
    renderSideWallEditor(sw);
    if (swNoteEl && sw) {
      swNoteEl.textContent = customSideTile
        ? `${sw.label} (custom pixel tweak active) — ${sw.note}`
        : `${sw.label} — ${sw.note}`;
    }

    swStripEl.innerHTML = '';
    for (const cand of sideWalls) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.style.display = 'flex';
      btn.style.alignItems = 'center';
      btn.style.gap = '10px';
      btn.style.padding = '8px 10px';
      btn.style.textAlign = 'left';
      if (cand.id === activeSideWallId) btn.className = 'primary';

      // 32x16 swatch: 16x16 Left ($56) + 16x16 Right ($5A) at 2x
      const cv = document.createElement('canvas');
      cv.width = 34 * 2;
      cv.height = 16 * 2;
      cv.style.imageRendering = 'pixelated';
      cv.style.flex = '0 0 auto';
      cv.style.border = '1px solid rgba(255,255,255,0.2)';
      const cctx = cv.getContext('2d');
      cctx.fillStyle = '#000000';
      cctx.fillRect(0, 0, cv.width, cv.height);
      for (let ty = 0; ty < 2; ty++) {
        for (let tx = 0; tx < 2; tx++) {
          drawTile8x8(cctx, cand.t56, tx * 16, ty * 16, 2, pal3);
          drawTile8x8(cctx, cand.t5a, (tx * 8 + 18) * 2, ty * 16, 2, pal3);
        }
      }
      btn.appendChild(cv);

      const meta = document.createElement('div');
      meta.style.minWidth = '0';
      const title = document.createElement('div');
      title.style.fontSize = '0.8rem';
      title.style.fontWeight = '600';
      title.textContent = cand.label;
      const desc = document.createElement('div');
      desc.style.fontSize = '0.72rem';
      desc.style.opacity = '0.8';
      desc.textContent = cand.note;
      meta.appendChild(title);
      meta.appendChild(desc);
      btn.appendChild(meta);

      btn.addEventListener('click', () => {
        activeSideWallId = cand.id;
        customSideTile = null;
        saveSideWall();
        renderSideWallLab();
      });
      swStripEl.appendChild(btn);
    }
  }

  function paintSideWallAt(ev) {
    if (!swEditor) return;
    const sw = getActiveSideWall();
    if (!sw) return;
    if (!customSideTile) customSideTile = sw.t56.slice();
    const rect = swEditor.getBoundingClientRect();
    const px = Math.floor(((ev.clientX - rect.left) / rect.width) * 8);
    const py = Math.floor(((ev.clientY - rect.top) / rect.height) * 8);
    if (px < 0 || px >= 8 || py < 0 || py >= 8) return;
    const row = customSideTile[py];
    if (row[px] === String(swBrush)) return;
    customSideTile[py] = row.slice(0, px) + String(swBrush) + row.slice(px + 1);
    saveSideWall();
    renderSideWallLab();
  }

  if (swEditor) {
    swEditor.addEventListener('mousedown', (ev) => {
      swPainting = true;
      paintSideWallAt(ev);
    });
    window.addEventListener('mousemove', (ev) => {
      if (swPainting) paintSideWallAt(ev);
    });
    window.addEventListener('mouseup', () => {
      swPainting = false;
    });
  }

  if (swResetBtn) {
    swResetBtn.addEventListener('click', () => {
      customSideTile = null;
      saveSideWall();
      renderSideWallLab();
    });
  }

  if (swCopyBtn) {
    swCopyBtn.addEventListener('click', async () => {
      const sw = getActiveSideWall();
      if (!sw) return;
      const out = { id: sw.id, label: sw.label, t56: sw.t56, t5a: sw.t5a };
      const txt = JSON.stringify(out, null, 2);
      try {
        await navigator.clipboard.writeText(txt);
        swCopyBtn.textContent = 'Copied!';
        setTimeout(() => {
          swCopyBtn.textContent = 'Copy Wall Grid (JSON)';
        }, 1200);
      } catch {
        window.prompt('Copy wall grid:', txt);
      }
    });
  }

  function paintAt(ev) {
    const rect = sbEditor.getBoundingClientRect();
    const x = Math.floor(((ev.clientX - rect.left) / rect.width) * RUG_W);
    const y = Math.floor(((ev.clientY - rect.top) / rect.height) * RUG_H);
    if (x < 0 || x >= RUG_W || y < 0 || y >= RUG_H) return;
    const row = sandboxGrid[y];
    const ch = String(activeBrush);
    if (row[x] === ch) return;
    sandboxGrid[y] = row.slice(0, x) + ch + row.slice(x + 1);
    renderSandbox();
  }

  if (sbEditor) {
    sbEditor.addEventListener('pointerdown', (ev) => {
      painting = true;
      sbEditor.setPointerCapture(ev.pointerId);
      paintAt(ev);
    });
    sbEditor.addEventListener('pointermove', (ev) => {
      if (painting) paintAt(ev);
    });
    window.addEventListener('pointerup', () => {
      painting = false;
    });
  }

  if (zoomSelect) {
    zoomSelect.value = String(zoom);
    zoomSelect.addEventListener('change', () => {
      zoom = parseInt(zoomSelect.value, 10) || 3;
      renderActiveComposer();
    });
  }

  if (bugCheck) {
    bugCheck.checked = simAttrBug;
    bugCheck.addEventListener('change', () => {
      simAttrBug = bugCheck.checked;
      renderAll();
    });
  }

  if (markDoneBtn) {
    markDoneBtn.addEventListener('click', () => {
      combos[activeGameId].done = !combos[activeGameId].done;
      saveCombos();
      renderAll();
    });
  }

  if (doneNextBtn) {
    doneNextBtn.addEventListener('click', () => {
      combos[activeGameId].done = true;
      saveCombos();
      const idx = data.games.findIndex((g) => g.id === activeGameId);
      const next = data.games[(idx + 1) % data.games.length];
      activeGameId = next.id;
      sandboxGrid = cloneGrid(findRug(combos[activeGameId].rug).grid);
      renderAll();
    });
  }

  if (copyCombosBtn) {
    copyCombosBtn.addEventListener('click', async () => {
      const out = {
        palettes: palettes.map((p) => ({ id: p.id, idx: p.idx, colors: p.colors })),
        room_bg: { wall: roomBg.wall, floor: roomBg.floor },
        games: data.games.map((g) => ({
          id: g.id,
          name: g.name,
          ...combos[g.id],
        })),
      };
      const txt = JSON.stringify(out, null, 2);
      try {
        await navigator.clipboard.writeText(txt);
        copyCombosBtn.textContent = 'Copied!';
        setTimeout(() => {
          copyCombosBtn.textContent = 'Copy All 10 Combos (JSON)';
        }, 1200);
      } catch {
        window.prompt('Copy 10-game combos:', txt);
      }
    });
  }

  if (sbGridToggle) {
    sbGridToggle.checked = showTileGrid;
    sbGridToggle.addEventListener('change', () => {
      showTileGrid = sbGridToggle.checked;
      renderSandbox();
    });
  }

  if (sbMirrorBtn) {
    sbMirrorBtn.addEventListener('click', () => {
      sandboxGrid = sandboxGrid.map((row) => {
        const left = row.slice(0, RUG_W / 2);
        return left + left.split('').reverse().join('');
      });
      renderSandbox();
    });
  }

  if (sbResetBtn) {
    sbResetBtn.addEventListener('click', () => {
      sandboxGrid = cloneGrid(findRug(combos[activeGameId].rug).grid);
      renderSandbox();
    });
  }

  if (sbCopyBtn) {
    sbCopyBtn.addEventListener('click', async () => {
      const lines = sandboxGrid.map((r) => `    "${r}",`).join('\n');
      const snippet = `rug_rows = [\n${lines}\n]`;
      try {
        await navigator.clipboard.writeText(snippet);
        sbCopyBtn.textContent = 'Copied!';
        setTimeout(() => {
          sbCopyBtn.textContent = 'Copy Python Grid';
        }, 1200);
      } catch {
        window.prompt('Copy Python grid:', snippet);
      }
    });
  }

  renderAll();
})();
