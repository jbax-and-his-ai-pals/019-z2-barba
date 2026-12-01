(() => {
  const data = window.OW_TILES_DATA;
  if (!data) return;

  const STORAGE_KEY = 'barba_ow_tiles_lab_v4';
  const NES_PAL = data.nes_palette;
  const PALS = data.palettes;

  const DISTRIBUTIONS = [
    { id: 'ingame', label: 'In-Game (6 Slots)' },
    { id: 'random', label: 'Random' },
    { id: 'uniform', label: 'Uniform' },
    { id: 'ltr', label: 'LTR' },
    { id: 'rtl', label: 'RTL' },
    { id: 'ttb', label: 'TTB' },
    { id: 'btt', label: 'BTT' },
    { id: 'diag', label: 'Diagonal' },
    { id: 'checker', label: 'Checker' },
  ];

  const ANIM_STYLES = [
    { id: 'loop', label: 'Loop' },
    { id: 'pingpong', label: 'Ping-Pong' },
    { id: 'pulse', label: 'Pulse' },
    { id: 'flicker', label: 'Flicker' },
  ];

  const FPS_PRESETS = [1, 2, 3, 4, 6, 10, 15, 30, 60];

  const SCENE_MAP = [
    'DDDDDDDDDDWWWWWD',
    'DDGGGGGGDDWWWWDD',
    'GGGGGGGGGGWWMMMM',
    'GGGGGGFGGGMMMMMM',
    'RRRRRRRRGGMMMMMM',
    'GGGGGGRRRRRMMMMM',
    'GGGGGGGGGGRRRRRF',
    'GGGGGGGRRRRGGGGG',
    'GGGGGGRRGGGGGGGG',
    'GGGGGGRRGGGFFFFF',
    'GGGGGRRGGFFFFFFF',
    'GGGGRRGGFFFFFFFG',
    'GGGRRGGFFFFFFFFG',
    'RRRRGGGFFFFFFFGG',
    'GGGGGGGFFFFFGGGG',
  ];

  function defaultPresetFor(opt, groupKey) {
    if (groupKey === 'grass' || (opt.id && opt.id.startsWith('grass_'))) {
      const isRom = opt.id === 'grass_rom_current';
      return {
        activeId: opt.id,
        fps: isRom ? 1 : Math.max(1, Math.min(60, Math.round(60 / (opt.frames_per_step || 20)))),
        activePct: 18,
        restPct: 5,
        patchZoom: 3,
        distribution: 'diag',
        animStyle: isRom ? 'flicker' : 'loop',
      };
    }
    return {
      activeId: opt.id,
      fps: 2,
      activePct: 34,
      restPct: 50,
      patchZoom: 3,
      distribution: 'diag',
      animStyle: 'pulse',
    };
  }

  function loadState() {
    try {
      const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}');
      return {
        stars: parsed.stars && typeof parsed.stars === 'object' ? parsed.stars : {},
        notes: parsed.notes && typeof parsed.notes === 'object' ? parsed.notes : {},
        sandbox: parsed.sandbox && typeof parsed.sandbox === 'object' ? parsed.sandbox : {},
        wb: parsed.wb && typeof parsed.wb === 'object' ? parsed.wb : {},
      };
    } catch {
      return { stars: {}, notes: {}, sandbox: {}, wb: {} };
    }
  }

  function saveState() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({
        stars: ui.stars,
        notes: ui.notes,
        sandbox: ui.sandbox,
        wb: ui.wb,
      }));
    } catch {}
  }

  const saved = loadState();
  const grassInit = data.grass_possibilities[0];
  const forestInit = data.forest_possibilities[0];

  const ui = {
    filter: 'all',
    region: 'west',
    zoom: 6,
    sceneZoom: 2,
    scenePollen: true,
    speed: 1,
    playing: true,
    showGrid: true,
    tick: 0,
    stars: saved.stars,
    notes: saved.notes,
    sandbox: saved.sandbox,
    wb: {
      grass: { ...defaultPresetFor(grassInit, 'grass'), ...(saved.wb.grass || {}) },
      forest: { ...defaultPresetFor(forestInit, 'forest'), ...(saved.wb.forest || {}) },
    },
    sbTarget: 'grass',
    sbFrame: 1,
    sbColor: 3,
    sbFps: 4,
    isActiveTab: false,
  };

  const canvases = [];
  const tileSpriteCache = new WeakMap();

  const rgbCss = idx => {
    const [r, g, b] = NES_PAL[idx & 0x3f];
    return `rgb(${r},${g},${b})`;
  };

  function resolvePal(palKey) {
    if (ui.region === 'east' && palKey === 'saria_swamp') {
      return PALS.mountain_grave.colors;
    }
    if (ui.region === 'east' && palKey === 'west_foliage') {
      return PALS.east_foliage.colors;
    }
    return (PALS[palKey] || PALS.west_foliage).colors;
  }

  function getCachedTileCanvas(flat, colors) {
    let byPal = tileSpriteCache.get(flat);
    const palKey = colors.join(',');
    if (!byPal) {
      byPal = new Map();
      tileSpriteCache.set(flat, byPal);
    }
    let c = byPal.get(palKey);
    if (!c) {
      c = document.createElement('canvas');
      c.width = 8;
      c.height = 8;
      const ctx = c.getContext('2d');
      const img = ctx.createImageData(8, 8);
      for (let i = 0; i < 64; i++) {
        const [r, g, b] = NES_PAL[colors[flat[i] & 3] & 0x3f];
        const p = i * 4;
        img.data[p] = r;
        img.data[p + 1] = g;
        img.data[p + 2] = b;
        img.data[p + 3] = 255;
      }
      ctx.putImageData(img, 0, 0);
      byPal.set(palKey, c);
    }
    return c;
  }

  function drawTile8(ctx, flat, ox, oy, scale, colors, transparentZero = false) {
    if (!transparentZero) {
      const sprite = getCachedTileCanvas(flat, colors);
      ctx.drawImage(sprite, ox, oy, 8 * scale, 8 * scale);
      return;
    }
    for (let y = 0; y < 8; y++) {
      const row = y * 8;
      for (let x = 0; x < 8; x++) {
        const c = flat[row + x];
        if (c === 0) continue;
        ctx.fillStyle = rgbCss(colors[c & 3]);
        ctx.fillRect(ox + x * scale, oy + y * scale, scale, scale);
      }
    }
  }

  function drawGridOverlay(ctx, w, h, stepPx) {
    if (!ui.showGrid || stepPx < 6) return;
    ctx.save();
    ctx.strokeStyle = 'rgba(255,255,255,0.12)';
    ctx.lineWidth = 1;
    for (let x = stepPx; x < w; x += stepPx) {
      ctx.beginPath();
      ctx.moveTo(x + 0.5, 0);
      ctx.lineTo(x + 0.5, h);
      ctx.stroke();
    }
    for (let y = stepPx; y < h; y += stepPx) {
      ctx.beginPath();
      ctx.moveTo(0, y + 0.5);
      ctx.lineTo(w, y + 0.5);
      ctx.stroke();
    }
    ctx.restore();
  }

  function showToast(msg) {
    const el = document.getElementById('owt-toast');
    if (!el) return;
    el.textContent = msg;
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => { el.textContent = ''; }, 2400);
  }

  // Deterministic pseudo-random helper for repeatable async patch demos
  function hash2d(x, y, seed = 17) {
    let n = (x * 73856093) ^ (y * 19349663) ^ (seed * 83492791);
    n = ((n >> 13) ^ n) * 1274126177;
    return ((n >> 16) ^ n) >>> 0;
  }

  function fpsToFrameSteps(fps) {
    return Math.max(1, Math.round(60 / Math.max(1, fps)));
  }

  function buildStyledSequence(rawSeq, animStyle, restPct) {
    const seq = (rawSeq && rawSeq.length) ? rawSeq : ['base'];
    let out;
    if (animStyle === 'pingpong') {
      out = seq.length >= 3 ? [...seq, ...seq.slice(1, -1).reverse()] : [...seq];
    } else if (animStyle === 'pulse') {
      const nonBase = seq.filter(k => k !== 'base');
      out = nonBase.length ? ['base', ...nonBase, 'base', 'base'] : ['base'];
    } else if (animStyle === 'flicker') {
      const firstNon = seq.find(k => k !== 'base') || seq[0];
      out = ['base', firstNon];
    } else {
      out = [...seq];
    }
    const extraRest = Math.round((restPct / 100) * 8);
    for (let i = 0; i < extraRest; i++) {
      out.push('base');
    }
    return out;
  }

  function cellStepIndex(tick, gx, gy, maxX, maxY, wbState, seqLen, seedBase) {
    const stepFrames = fpsToFrameSteps(wbState.fps);
    const dist = wbState.distribution;
    const h = hash2d(gx, gy, seedBase);
    let phaseTicks = 0;
    let period = stepFrames;

    if (dist === 'uniform') {
      phaseTicks = 0;
    } else if (dist === 'ltr') {
      phaseTicks = -gx * Math.max(1, Math.floor(stepFrames * 0.4));
    } else if (dist === 'rtl') {
      phaseTicks = -(maxX - gx) * Math.max(1, Math.floor(stepFrames * 0.4));
    } else if (dist === 'ttb') {
      phaseTicks = -gy * Math.max(1, Math.floor(stepFrames * 0.4));
    } else if (dist === 'btt') {
      phaseTicks = -(maxY - gy) * Math.max(1, Math.floor(stepFrames * 0.4));
    } else if (dist === 'diag') {
      phaseTicks = -(gx + gy) * Math.max(1, Math.floor(stepFrames * 0.3));
    } else if (dist === 'checker') {
      phaseTicks = ((gx + gy) & 1) * Math.max(1, Math.floor(stepFrames * 0.5));
    } else {
      // random
      phaseTicks = h % (stepFrames * Math.max(2, seqLen));
      period = stepFrames + (h % Math.max(2, Math.floor(stepFrames * 0.55)));
    }

    const t = Math.max(0, tick + phaseTicks + 10000 * period);
    return Math.floor(t / period) % seqLen;
  }

  // Simulate ow_foliage.inc's independent active slots across the patch grid.
  function computeInGameSlots(tick, gridW, gridH, sequences, wbState, seedBase, validCells) {
    const activeMap = new Map();
    const stepFrames = fpsToFrameSteps(wbState.fps);
    const maxSlots = Math.max(6, Math.floor((gridW * gridH) / 4));
    const numSlots = wbState.exactSlots
      ? Math.max(1, Math.min(maxSlots, wbState.exactSlots))
      : Math.max(1, Math.min(maxSlots, Math.round(((wbState.activePct ?? 10) / 100) * maxSlots)));
    for (let slot = 0; slot < numSlots; slot++) {
      const slotRaw = sequences[slot % sequences.length];
      const slotSeq = buildStyledSequence(slotRaw, wbState.animStyle, wbState.restPct);
      const slotPeriod = Math.max(1, stepFrames + ((slot * 3) % Math.max(2, Math.ceil(stepFrames * 0.4))));
      const cycleLen = slotSeq.length * slotPeriod;
      const offsetTick = tick + slot * Math.floor(cycleLen * 0.37);
      const cycleIdx = Math.floor(offsetTick / cycleLen);
      const localTick = offsetTick % cycleLen;
      const stepIdx = Math.floor(localTick / slotPeriod) % slotSeq.length;
      const h = hash2d(slot, cycleIdx, seedBase);
      let gx, gy;
      if (validCells && validCells.length) {
        [gx, gy] = validCells[h % validCells.length];
      } else {
        gx = h % gridW;
        gy = (h >> 8) % gridH;
      }
      activeMap.set(`${gx},${gy}`, slotSeq[stepIdx]);
    }
    return activeMap;
  }

  function drawSettledCardCanvas(item, tick) {
    const { kind, env, singleCanvas, patchCanvas } = item;
    const scale = Math.max(3, Math.min(6, Math.round((ui.zoom || 6) * 0.67)));
    const colors = resolvePal(env.pal);

    const sw = 16 * scale;
    const sh = 16 * scale;
    if (singleCanvas.width !== sw) singleCanvas.width = sw;
    if (singleCanvas.height !== sh) singleCanvas.height = sh;
    const sctx = singleCanvas.getContext('2d');
    sctx.imageSmoothingEnabled = false;

    const grassSeq = ['base', '$9E', 'base', '$A0', 'base', '$A2', 'base', '$9F'];
    const forestTlSeq = ['base', '$A4', 'base', 'base'];
    const forestTrSeq = ['base', '$AA', 'base', 'base'];

    if (kind === 'water' || kind === 'swamp') {
      const step = Math.floor(tick / 16) % env.frames.length;
      for (let qr = 0; qr < 2; qr++) {
        for (let qc = 0; qc < 2; qc++) {
          drawTile8(sctx, env.frames[step], qc * 8 * scale, qr * 8 * scale, scale, colors);
        }
      }
    } else if (kind === 'desert') {
      for (let qr = 0; qr < 2; qr++) {
        for (let qc = 0; qc < 2; qc++) {
          drawTile8(sctx, env.frames[0], qc * 8 * scale, qr * 8 * scale, scale, colors);
        }
      }
      const p = data.particles.desert_glint;
      const f = Math.floor(tick / 10) % (p.frames.length + 3);
      if (f < p.frames.length) {
        drawTile8(sctx, p.frames[f], 4 * scale, 4 * scale, scale, resolvePal(p.pal), true);
      }
    } else if (kind === 'mountain') {
      drawTile8(sctx, env.frames[0], 0, 0, scale, colors);
      drawTile8(sctx, env.frames[1], 0, 8 * scale, scale, colors);
      drawTile8(sctx, env.frames[2], 8 * scale, 0, scale, colors);
      drawTile8(sctx, env.frames[3], 8 * scale, 8 * scale, scale, colors);
    } else if (kind === 'graveyard') {
      sctx.fillStyle = rgbCss(colors[0]);
      sctx.fillRect(0, 0, sw, sh);
      drawTile8(sctx, env.frames[0], 0, 0, scale, colors);
      drawTile8(sctx, env.frames[1], 0, 8 * scale, scale, colors);
      drawTile8(sctx, env.frames[0], 8 * scale, 0, scale, colors);
      drawTile8(sctx, env.frames[1], 8 * scale, 8 * scale, scale, colors);
    } else if (kind === 'forest') {
      const step = Math.floor(tick / 30) % forestTlSeq.length;
      const kl = forestTlSeq[step];
      const kr = forestTrSeq[step];
      const tl = (env.variants_tl && env.variants_tl[kl]) || env.frames[0];
      const tr = (env.variants_tr && env.variants_tr[kr]) || env.frames[2];
      drawTile8(sctx, tl, 0, 0, scale, colors);
      drawTile8(sctx, env.frames[1], 0, 8 * scale, scale, colors);
      drawTile8(sctx, tr, 8 * scale, 0, scale, colors);
      drawTile8(sctx, env.frames[3], 8 * scale, 8 * scale, scale, colors);
    } else if (kind === 'grass') {
      for (let qr = 0; qr < 2; qr++) {
        for (let qc = 0; qc < 2; qc++) {
          let tile = env.frames[0];
          if ((qc === 0 && qr === 0) || (qc === 1 && qr === 1)) {
            const offset = qc === 1 ? 180 : 0;
            const step = Math.floor((tick + offset) / 60) % grassSeq.length;
            const k = grassSeq[step];
            tile = (env.variants && env.variants[k]) || env.frames[0];
          }
          drawTile8(sctx, tile, qc * 8 * scale, qr * 8 * scale, scale, colors);
        }
      }
    }
    drawGridOverlay(sctx, sw, sh, 8 * scale);

    // 8x8 tile patch (double width and length of previous 4x4)
    const pScale = 3;
    const cols = 8;
    const rows = 8;
    const pw = cols * 8 * pScale;
    const ph = rows * 8 * pScale;
    if (patchCanvas.width !== pw) patchCanvas.width = pw;
    if (patchCanvas.height !== ph) patchCanvas.height = ph;
    const pctx = patchCanvas.getContext('2d');
    pctx.imageSmoothingEnabled = false;

    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        let tile = env.frames[0];
        if (kind === 'water' || kind === 'swamp') {
          const step = Math.floor(tick / 16) % env.frames.length;
          tile = env.frames[step];
        } else if (kind === 'mountain') {
          const idx = ((c & 1) << 1) | (r & 1);
          tile = env.frames[idx];
        } else if (kind === 'graveyard') {
          tile = env.frames[r & 1];
        } else if (kind === 'forest') {
          const idx = ((c & 1) << 1) | (r & 1);
          tile = env.frames[idx];
          if ((r & 1) === 0) {
            const treeIdx = (r >> 1) * 4 + (c >> 1);
            const step = Math.floor((tick + treeIdx * 17) / 30) % forestTlSeq.length;
            if ((c & 1) === 0) {
              tile = (env.variants_tl && env.variants_tl[forestTlSeq[step]]) || env.frames[0];
            } else {
              tile = (env.variants_tr && env.variants_tr[forestTrSeq[step]]) || env.frames[2];
            }
          }
        } else if (kind === 'grass') {
          const h = hash2d(c, r, 13);
          if ((h % 100) < 20) {
            const step = Math.floor((tick + (h % 240)) / 60) % grassSeq.length;
            tile = (env.variants && env.variants[grassSeq[step]]) || env.frames[0];
          }
        }
        drawTile8(pctx, tile, c * 8 * pScale, r * 8 * pScale, pScale, colors);
      }
    }

    if (env.particle && data.particles[env.particle]) {
      const part = data.particles[env.particle];
      const pPal = resolvePal(part.pal);
      const dur = part.duration;
      for (let slot = 0; slot < 3; slot++) {
        const localT = (tick + slot * Math.floor(dur * 0.7)) % (dur + 24);
        if (localT >= dur) continue;
        const cycle = Math.floor((tick + slot * Math.floor(dur * 0.7)) / (dur + 24));
        const h = hash2d(slot, cycle, 42);
        const px = 4 + (h % (cols * 8 - 10));
        let py = 4 + ((h >> 8) % (rows * 8 - 10));
        if (kind === 'swamp' || kind === 'graveyard') {
          py -= Math.floor(localT / 8);
        } else if (kind === 'mountain') {
          py -= Math.floor(localT / 4);
        }
        const fIdx = Math.min(
          part.frames.length - 1,
          Math.floor((localT / dur) * part.frames.length)
        );
        if (py >= 0 && py < rows * 8 - 4) {
          drawTile8(pctx, part.frames[fIdx], px * pScale, py * pScale, pScale, pPal, true);
        }
      }
    }
    drawGridOverlay(pctx, pw, ph, 8 * pScale);
  }

  function drawWorkbenchGrass(item, tick) {
    const { opt, wbState, singleCanvas, patchCanvas } = item;
    const colors = resolvePal('west_foliage');
    const stepFrames = fpsToFrameSteps(wbState.fps);

    const zoomScale = ui.zoom;
    const sw = 8 * zoomScale;
    const sh = 8 * zoomScale;
    if (singleCanvas.width !== sw) singleCanvas.width = sw;
    if (singleCanvas.height !== sh) singleCanvas.height = sh;
    const sctx = singleCanvas.getContext('2d');
    sctx.imageSmoothingEnabled = false;

    const seq = buildStyledSequence(opt.sequences[0], wbState.animStyle, wbState.restPct);
    const step = Math.floor(tick / stepFrames) % seq.length;
    const tile = opt.tiles[seq[step]] || opt.tiles.base;
    drawTile8(sctx, tile, 0, 0, zoomScale, colors);
    if (opt.mode === 'oam_meadow' && opt.oam_frames) {
      const f = Math.floor(tick / Math.max(2, Math.floor(stepFrames * 0.8))) % (opt.oam_frames.length + 2);
      if (f < opt.oam_frames.length) {
        drawTile8(sctx, opt.oam_frames[f], zoomScale, zoomScale, zoomScale, resolvePal('spr0'), true);
      }
    }
    drawGridOverlay(sctx, sw, sh, 8 * zoomScale);

    // 16x16 tile patch preview (128x128 NES px)
    const pScale = wbState.patchZoom;
    const cols = 16;
    const rows = 16;
    const pw = cols * 8 * pScale;
    const ph = rows * 8 * pScale;
    if (patchCanvas.width !== pw) patchCanvas.width = pw;
    if (patchCanvas.height !== ph) patchCanvas.height = ph;
    const pctx = patchCanvas.getContext('2d');
    pctx.imageSmoothingEnabled = false;

    const ingameSlots = wbState.distribution === 'ingame'
      ? computeInGameSlots(tick, cols, rows, opt.sequences, wbState, 101)
      : null;

    const activePct = wbState.activePct ?? 100;
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        let cellTile = opt.tiles.base;
        if (ingameSlots) {
          const key = ingameSlots.get(`${c},${r}`);
          if (key && opt.tiles[key]) cellTile = opt.tiles[key];
        } else {
          const h = hash2d(c, r, 13);
          const participates = (hash2d(c, r, 99) % 100) < activePct;
          if (participates) {
            const cellRawSeq = (wbState.distribution === 'random' && opt.sequences.length > 1)
              ? opt.sequences[h % opt.sequences.length]
              : opt.sequences[0];
            const cellSeq = buildStyledSequence(cellRawSeq, wbState.animStyle, wbState.restPct);
            const idx = cellStepIndex(tick, c, r, cols - 1, rows - 1, wbState, cellSeq.length, 13);
            cellTile = opt.tiles[cellSeq[idx]] || opt.tiles.base;
          }
        }
        drawTile8(pctx, cellTile, c * 8 * pScale, r * 8 * pScale, pScale, colors);
      }
    }

    if (opt.mode === 'oam_meadow' && opt.oam_frames) {
      const sprPal = resolvePal('spr0');
      for (let slot = 0; slot < 6; slot++) {
        const localT = (tick + slot * 17) % 48;
        if (localT >= 28) continue;
        const cyc = Math.floor((tick + slot * 17) / 48);
        const h = hash2d(slot, cyc, 77);
        const px = 4 + (h % (cols * 8 - 10));
        const py = 4 + ((h >> 8) % (rows * 8 - 10)) - Math.floor(localT / 10);
        const f = Math.floor(localT / 8) % opt.oam_frames.length;
        if (py >= 0) {
          drawTile8(pctx, opt.oam_frames[f], px * pScale, py * pScale, pScale, sprPal, true);
        }
      }
    }
    drawGridOverlay(pctx, pw, ph, 8 * pScale);
  }

  function drawWorkbenchForest(item, tick) {
    const { opt, wbState, singleCanvas, patchCanvas } = item;
    const colors = resolvePal('west_foliage');
    const stepFrames = fpsToFrameSteps(wbState.fps);

    const zoomScale = ui.zoom;
    const sw = 16 * zoomScale;
    const sh = 16 * zoomScale;
    if (singleCanvas.width !== sw) singleCanvas.width = sw;
    if (singleCanvas.height !== sh) singleCanvas.height = sh;
    const sctx = singleCanvas.getContext('2d');
    sctx.imageSmoothingEnabled = false;

    const tlSeq = buildStyledSequence(opt.tl_sequences[0], wbState.animStyle, wbState.restPct);
    const trSeq = buildStyledSequence(opt.tr_sequences[0], wbState.animStyle, wbState.restPct);
    const stepL = Math.floor(tick / stepFrames) % tlSeq.length;
    const stepR = Math.floor(tick / stepFrames) % trSeq.length;
    const tl = opt.tl_variants[tlSeq[stepL]] || opt.base.tl;
    const tr = opt.tr_variants[trSeq[stepR]] || opt.base.tr;

    drawTile8(sctx, tl, 0, 0, zoomScale, colors);
    drawTile8(sctx, opt.base.bl, 0, 8 * zoomScale, zoomScale, colors);
    drawTile8(sctx, tr, 8 * zoomScale, 0, zoomScale, colors);
    drawTile8(sctx, opt.base.br, 8 * zoomScale, 8 * zoomScale, zoomScale, colors);
    if (opt.mode === 'oam_forest' && opt.oam_frames) {
      const f = Math.floor(tick / 10) % opt.oam_frames.length;
      const fallY = Math.floor((tick % 36) / 6);
      drawTile8(sctx, opt.oam_frames[f], 4 * zoomScale, (3 + fallY) * zoomScale, zoomScale, resolvePal('spr0'), true);
    }
    drawGridOverlay(sctx, sw, sh, 8 * zoomScale);

    // 16x16 tile patch preview (8x8 2x2 trees)
    const pScale = wbState.patchZoom;
    const cols = 16;
    const rows = 16;
    const pw = cols * 8 * pScale;
    const ph = rows * 8 * pScale;
    if (patchCanvas.width !== pw) patchCanvas.width = pw;
    if (patchCanvas.height !== ph) patchCanvas.height = ph;
    const pctx = patchCanvas.getContext('2d');
    pctx.imageSmoothingEnabled = false;

    const ingameTl = wbState.distribution === 'ingame'
      ? computeInGameSlots(tick, 8, 8, opt.tl_sequences, wbState, 202)
      : null;
    const ingameTr = wbState.distribution === 'ingame'
      ? computeInGameSlots(tick, 8, 8, opt.tr_sequences, wbState, 202)
      : null;

    const activePct = wbState.activePct ?? 100;
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const idx = ((c & 1) << 1) | (r & 1);
        const tx = Math.floor(c / 2);
        const ty = Math.floor(r / 2);
        const treeId = tx + ty * 8;
        const participates = (hash2d(tx, ty, 99) % 100) < activePct;
        let tile = [opt.base.tl, opt.base.bl, opt.base.tr, opt.base.br][idx];
        if (ingameTl && idx === 0) {
          const k = ingameTl.get(`${tx},${ty}`);
          if (k && opt.tl_variants[k]) tile = opt.tl_variants[k];
        } else if (ingameTr && idx === 2) {
          const k = ingameTr.get(`${tx},${ty}`);
          if (k && opt.tr_variants[k]) tile = opt.tr_variants[k];
        } else if (!ingameTl && idx === 0 && participates) {
          const raw = (wbState.distribution === 'random' && opt.tl_sequences.length > 1)
            ? opt.tl_sequences[treeId % opt.tl_sequences.length]
            : opt.tl_sequences[0];
          const seq = buildStyledSequence(raw, wbState.animStyle, wbState.restPct);
          const sIdx = cellStepIndex(tick, tx, ty, 7, 7, wbState, seq.length, 29);
          const k = seq[sIdx];
          if (k && opt.tl_variants[k]) tile = opt.tl_variants[k];
        } else if (!ingameTr && idx === 2 && participates) {
          const raw = (wbState.distribution === 'random' && opt.tr_sequences.length > 1)
            ? opt.tr_sequences[treeId % opt.tr_sequences.length]
            : opt.tr_sequences[0];
          const seq = buildStyledSequence(raw, wbState.animStyle, wbState.restPct);
          const sIdx = cellStepIndex(tick, tx, ty, 7, 7, wbState, seq.length, 29);
          const k = seq[sIdx];
          if (k && opt.tr_variants[k]) tile = opt.tr_variants[k];
        }
        drawTile8(pctx, tile, c * 8 * pScale, r * 8 * pScale, pScale, colors);
      }
    }

    if (opt.mode === 'oam_forest' && opt.oam_frames) {
      const sprPal = resolvePal('spr0');
      for (let slot = 0; slot < 6; slot++) {
        const localT = (tick + slot * 23) % 44;
        if (localT >= 32) continue;
        const cyc = Math.floor((tick + slot * 23) / 44);
        const h = hash2d(slot, cyc, 51);
        const px = 4 + (h % (cols * 8 - 10));
        const py = 2 + ((h >> 8) % (rows * 8 - 12)) + Math.floor(localT / 6);
        const f = Math.floor(localT / 8) % opt.oam_frames.length;
        if (py < rows * 8 - 4) {
          drawTile8(pctx, opt.oam_frames[f], px * pScale, py * pScale, pScale, sprPal, true);
        }
      }
    }
    drawGridOverlay(pctx, pw, ph, 8 * pScale);
  }

  function drawThumbCanvas(item, tick) {
    const { group, opt, canvas } = item;
    const colors = resolvePal('west_foliage');
    if (group === 'grass') {
      const scale = 3;
      if (canvas.width !== 24) canvas.width = 24;
      if (canvas.height !== 24) canvas.height = 24;
      const ctx = canvas.getContext('2d');
      ctx.imageSmoothingEnabled = false;
      const seq = opt.sequences[0] || ['base'];
      const step = Math.floor(tick / (opt.frames_per_step || 16)) % seq.length;
      const tile = opt.tiles[seq[step]] || opt.tiles.base;
      drawTile8(ctx, tile, 0, 0, scale, colors);
      if (opt.mode === 'oam_meadow' && opt.oam_frames) {
        const f = Math.floor(tick / 12) % (opt.oam_frames.length + 2);
        if (f < opt.oam_frames.length) {
          drawTile8(ctx, opt.oam_frames[f], scale, scale, scale, resolvePal('spr0'), true);
        }
      }
    } else {
      const scale = 2;
      if (canvas.width !== 32) canvas.width = 32;
      if (canvas.height !== 32) canvas.height = 32;
      const ctx = canvas.getContext('2d');
      ctx.imageSmoothingEnabled = false;
      const tlSeq = opt.tl_sequences[0] || ['base'];
      const trSeq = opt.tr_sequences[0] || ['base'];
      const stepL = Math.floor(tick / (opt.frames_per_step || 16)) % tlSeq.length;
      const stepR = Math.floor(tick / (opt.frames_per_step || 16)) % trSeq.length;
      const tl = opt.tl_variants[tlSeq[stepL]] || opt.base.tl;
      const tr = opt.tr_variants[trSeq[stepR]] || opt.base.tr;
      drawTile8(ctx, tl, 0, 0, scale, colors);
      drawTile8(ctx, opt.base.bl, 0, 8 * scale, scale, colors);
      drawTile8(ctx, tr, 8 * scale, 0, scale, colors);
      drawTile8(ctx, opt.base.br, 8 * scale, 8 * scale, scale, colors);
      if (opt.mode === 'oam_forest' && opt.oam_frames) {
        const f = Math.floor(tick / 10) % opt.oam_frames.length;
        const fallY = Math.floor((tick % 36) / 6);
        drawTile8(ctx, opt.oam_frames[f], 4 * scale, (3 + fallY) * scale, scale, resolvePal('spr0'), true);
      }
    }
  }

  // ---- Sandbox state & helpers ----
  function getSandboxFrames(target) {
    if (!ui.sandbox[target]) {
      let base;
      if (target === 'grass') {
        base = data.environments.find(e => e.id === 'grass').frames[0];
      } else if (target === 'forest_tl') {
        base = data.environments.find(e => e.id === 'forest').frames[0];
      } else {
        base = data.environments.find(e => e.id === 'forest').frames[2];
      }
      ui.sandbox[target] = [
        [...base],
        [...base],
        [...base],
      ];
    }
    return ui.sandbox[target];
  }

  function loadCandidateIntoSandbox(group, opt) {
    if (group === 'grass') {
      ui.sbTarget = 'grass';
      const base = opt.tiles.base || data.environments.find(e => e.id === 'grass').frames[0];
      const keys = Object.keys(opt.tiles).filter(k => k !== 'base');
      const f1 = keys[0] ? opt.tiles[keys[0]] : base;
      const f2 = keys[1] ? opt.tiles[keys[1]] : f1;
      ui.sandbox.grass = [[...base], [...f1], [...f2]];
    } else {
      ui.sbTarget = 'forest_tl';
      const base = opt.base.tl;
      const keys = Object.keys(opt.tl_variants).filter(k => k !== 'base');
      const f1 = keys[0] ? opt.tl_variants[keys[0]] : base;
      const f2 = keys[1] ? opt.tl_variants[keys[1]] : f1;
      ui.sandbox.forest_tl = [[...base], [...f1], [...f2]];
    }
    const sel = document.getElementById('owt-sb-target');
    if (sel) sel.value = ui.sbTarget;
    saveState();
    renderSandbox();
    drawSandboxPreview(ui.tick);
    const sbSection = document.getElementById('owt-sandbox-section');
    if (sbSection) sbSection.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    showToast(`Loaded "${opt.name}" into 8x8 Sandbox`);
  }

  function renderSandbox() {
    const editorCanvas = document.getElementById('owt-sb-editor');
    const previewCanvas = document.getElementById('owt-sb-preview');
    const palBar = document.getElementById('owt-sb-palette');
    const frameTabs = document.getElementById('owt-sb-frames');
    if (!editorCanvas || !previewCanvas || !palBar || !frameTabs) return;

    const colors = resolvePal('west_foliage');
    const frames = getSandboxFrames(ui.sbTarget);

    palBar.innerHTML = colors.map((nesIdx, cIdx) => {
      const active = ui.sbColor === cIdx ? ' active' : '';
      return `<button type="button" class="filter-btn${active}" data-sb-col="${cIdx}" style="display:inline-flex;align-items:center;gap:6px;">` +
        `<span style="display:inline-block;width:14px;height:14px;border-radius:3px;border:1px solid #fff3;background:${rgbCss(nesIdx)};"></span>` +
        `Idx ${cIdx} ($${nesIdx.toString(16).toUpperCase().padStart(2, '0')})</button>`;
    }).join('');
    palBar.querySelectorAll('[data-sb-col]').forEach(btn => {
      btn.onclick = () => {
        ui.sbColor = Number(btn.dataset.sbCol);
        renderSandbox();
      };
    });

    frameTabs.innerHTML = frames.map((_, idx) => {
      const label = idx === 0 ? 'Frame 0 (Base)' : `Frame ${idx}`;
      const active = ui.sbFrame === idx ? ' active' : '';
      return `<button type="button" class="filter-btn${active}" data-sb-frame="${idx}">${label}</button>`;
    }).join('');
    frameTabs.querySelectorAll('[data-sb-frame]').forEach(btn => {
      btn.onclick = () => {
        ui.sbFrame = Number(btn.dataset.sbFrame);
        renderSandbox();
      };
    });

    const cell = 24;
    editorCanvas.width = 8 * cell;
    editorCanvas.height = 8 * cell;
    const ectx = editorCanvas.getContext('2d');
    ectx.imageSmoothingEnabled = false;
    drawTile8(ectx, frames[ui.sbFrame], 0, 0, cell, colors);
    ectx.strokeStyle = 'rgba(255,255,255,0.22)';
    ectx.lineWidth = 1;
    for (let i = 1; i < 8; i++) {
      ectx.beginPath();
      ectx.moveTo(i * cell + 0.5, 0);
      ectx.lineTo(i * cell + 0.5, 192);
      ectx.stroke();
      ectx.beginPath();
      ectx.moveTo(0, i * cell + 0.5);
      ectx.lineTo(192, i * cell + 0.5);
      ectx.stroke();
    }

    const paintAt = ev => {
      const rect = editorCanvas.getBoundingClientRect();
      const x = Math.floor(((ev.clientX - rect.left) / rect.width) * 8);
      const y = Math.floor(((ev.clientY - rect.top) / rect.height) * 8);
      if (x >= 0 && x < 8 && y >= 0 && y < 8) {
        frames[ui.sbFrame][y * 8 + x] = ui.sbColor;
        saveState();
        drawTile8(ectx, frames[ui.sbFrame], 0, 0, cell, colors);
        ectx.strokeStyle = 'rgba(255,255,255,0.22)';
        for (let i = 1; i < 8; i++) {
          ectx.beginPath();
          ectx.moveTo(i * cell + 0.5, 0);
          ectx.lineTo(i * cell + 0.5, 192);
          ectx.stroke();
          ectx.beginPath();
          ectx.moveTo(0, i * cell + 0.5);
          ectx.lineTo(192, i * cell + 0.5);
          ectx.stroke();
        }
      }
    };
    let drawing = false;
    editorCanvas.onmousedown = ev => { drawing = true; paintAt(ev); };
    window.addEventListener('mouseup', () => { drawing = false; });
    editorCanvas.onmousemove = ev => { if (drawing) paintAt(ev); };
  }

  function drawSandboxPreview(tick) {
    const previewCanvas = document.getElementById('owt-sb-preview');
    if (!previewCanvas) return;
    const colors = resolvePal('west_foliage');
    const frames = getSandboxFrames(ui.sbTarget);
    const stepFrames = Math.max(1, Math.round(60 / ui.sbFps));
    const fIdx = Math.floor(tick / stepFrames) % frames.length;
    const pScale = 4;
    const cols = 8;
    const rows = 8;
    const pw = cols * 8 * pScale;
    const ph = rows * 8 * pScale;
    if (previewCanvas.width !== pw) previewCanvas.width = pw;
    if (previewCanvas.height !== ph) previewCanvas.height = ph;
    const pctx = previewCanvas.getContext('2d');
    pctx.imageSmoothingEnabled = false;

    const forestEnv = data.environments.find(e => e.id === 'forest');
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        let tile = frames[0];
        if (ui.sbTarget === 'grass') {
          const h = hash2d(c, r, 19);
          const localIdx = Math.floor((tick + (h % 23)) / stepFrames) % frames.length;
          tile = ((h % 3) !== 0) ? frames[localIdx] : frames[0];
        } else {
          const idx = ((c & 1) << 1) | (r & 1);
          if (idx === 0) {
            tile = ui.sbTarget === 'forest_tl' ? frames[fIdx] : forestEnv.frames[0];
          } else if (idx === 1) {
            tile = forestEnv.frames[1];
          } else if (idx === 2) {
            tile = ui.sbTarget === 'forest_tr' ? frames[fIdx] : forestEnv.frames[2];
          } else {
            tile = forestEnv.frames[3];
          }
        }
        drawTile8(pctx, tile, c * 8 * pScale, r * 8 * pScale, pScale, colors);
      }
    }
    drawGridOverlay(pctx, pw, ph, 8 * pScale);
  }

  function renderWorkbenchCard(container, groupKey, title, tileIds, list) {
    const wbState = ui.wb[groupKey];
    const activeOpt = list.find(o => o.id === wbState.activeId) || list[0];
    wbState.activeId = activeOpt.id;

    const starred = Boolean(ui.stars[activeOpt.id]);
    const noteVal = ui.notes[activeOpt.id] || '';
    const statusBadge = activeOpt.status === 'current'
      ? '<span class="badge b-planned">Current ROM</span>'
      : activeOpt.status === 'baseline'
        ? '<span class="badge" style="background:rgba(52,211,153,0.16);color:#6ee7b7;border:1px solid rgba(52,211,153,0.4);">Baseline</span>'
        : '<span class="badge b-local">Candidate</span>';

    const card = document.createElement('section');
    card.className = 'owt-workbench';

    const distPillsHtml = DISTRIBUTIONS.map(d =>
      `<button type="button" class="owt-pill${wbState.distribution === d.id ? ' active' : ''}" data-dist="${d.id}">${d.label}</button>`
    ).join('');

    const stylePillsHtml = ANIM_STYLES.map(s =>
      `<button type="button" class="owt-pill${wbState.animStyle === s.id ? ' active' : ''}" data-style="${s.id}">${s.label}</button>`
    ).join('');

    const gameFps = Math.max(1, Math.min(60, Math.round(60 / (activeOpt.frames_per_step || 20))));
    const gameRangeLabel = groupKey === 'forest'
      ? '1x Game: 2–6 fps (10–32f/step)'
      : '1x Game: 1.4–5 fps (12–43f/step)';

    const fpsPillsHtml = FPS_PRESETS.map(f => {
      const isGame = f === gameFps;
      const label = isGame ? `${f}fps (1x Game)` : `${f}fps`;
      return `<button type="button" class="owt-pill${wbState.fps === f ? ' active' : ''}" data-fps="${f}" title="${isGame ? '1x actual in-game tile step rate' : ''}">${label}</button>`;
    }).join('');

    const stepFrames = fpsToFrameSteps(wbState.fps);
    const speedRatio = (wbState.fps / gameFps);
    const formatActiveVal = () => {
      const pct = wbState.activePct ?? 100;
      if (wbState.distribution === 'ingame') {
        const maxSlots = groupKey === 'forest' ? 16 : 64;
        const slots = Math.max(1, Math.min(maxSlots, Math.round((pct / 100) * maxSlots)));
        return `${slots} slots (${pct}%)`;
      }
      const total = groupKey === 'forest' ? 64 : 256;
      const count = Math.round((pct / 100) * total);
      return `${pct}% (${count}/${total})`;
    };

    card.innerHTML = `
      <div class="owt-wb-head">
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
          <h2>${title} <span class="mono" style="font-size:0.78rem;color:var(--muted);">${tileIds}</span></h2>
          <span class="badge b-local">Iterating (Not Settled)</span>
        </div>
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
          ${statusBadge}
          <strong style="font-size:0.88rem;color:var(--text);">${activeOpt.name}</strong>
          <button type="button" class="filter-btn${starred ? ' active' : ''}" data-star="${activeOpt.id}">${starred ? '★ Shortlisted' : '☆ Shortlist'}</button>
          <button type="button" data-to-sandbox>Send to Sandbox</button>
        </div>
      </div>

      <div class="owt-wb-main">
        <div class="owt-wb-stage">
          <div>
            <div style="font-size:0.74rem;color:var(--muted);margin-bottom:4px;">16x16 Tile Patch (128x128 px)</div>
            <canvas data-role="patch" style="image-rendering:pixelated;border:1px solid var(--border);border-radius:6px;display:block;max-width:100%;height:auto;"></canvas>
          </div>
          <div>
            <div style="font-size:0.74rem;color:var(--muted);margin-bottom:4px;">Zoomed ${groupKey === 'forest' ? '2x2' : '8x8'}</div>
            <canvas data-role="single" style="image-rendering:pixelated;border:1px solid var(--border);border-radius:6px;display:block;"></canvas>
          </div>
        </div>

        <div class="owt-wb-controls">
          <div class="owt-ctrl-box">
            <div class="owt-ctrl-label">
              <span>Tile Anim Speed <span style="color:var(--green);font-weight:600;text-transform:none;letter-spacing:0;margin-left:6px;">(${gameRangeLabel})</span></span>
              <button type="button" data-reset-preset style="font-size:0.7rem;padding:2px 7px;">Reset to 1x Preset</button>
            </div>
            <div class="owt-pill-group" style="margin-bottom:4px;">${fpsPillsHtml}</div>
            <label class="owt-slider-row">
              <span>Anim FPS</span>
              <input type="range" min="1" max="60" step="1" value="${wbState.fps}" data-slider="fps">
              <span class="owt-slider-val" data-val="fps">${wbState.fps} fps (${stepFrames}f · ${Math.abs(speedRatio - 1) < 0.08 ? '1x Game' : (speedRatio >= 1 ? `${speedRatio.toFixed(1).replace(/\.0$/, '')}x` : `${speedRatio.toFixed(2).replace(/0$/, '')}x`)})</span>
            </label>
            <label class="owt-slider-row">
              <span>Active Tiles</span>
              <input type="range" min="2" max="100" step="2" value="${wbState.activePct ?? 100}" data-slider="activePct">
              <span class="owt-slider-val" data-val="activePct">${formatActiveVal()}</span>
            </label>
            <label class="owt-slider-row">
              <span>Rest / Pause</span>
              <input type="range" min="0" max="80" step="5" value="${wbState.restPct}" data-slider="restPct">
              <span class="owt-slider-val" data-val="restPct">${wbState.restPct}%</span>
            </label>
            <label class="owt-slider-row">
              <span>Patch Zoom</span>
              <input type="range" min="2" max="5" step="1" value="${wbState.patchZoom}" data-slider="patchZoom">
              <span class="owt-slider-val" data-val="patchZoom">${wbState.patchZoom}x</span>
            </label>
          </div>

          <div class="owt-ctrl-box">
            <div class="owt-ctrl-label"><span>Distribution</span></div>
            <div class="owt-pill-group">${distPillsHtml}</div>
          </div>

          <div class="owt-ctrl-box">
            <div class="owt-ctrl-label"><span>Animation Style</span></div>
            <div class="owt-pill-group">${stylePillsHtml}</div>
          </div>

          <div style="font-size:0.8rem;color:var(--muted);line-height:1.4;padding:2px 2px;">
            <div><strong>How:</strong> ${activeOpt.mechanism}</div>
            <div><strong>Pros:</strong> ${activeOpt.pros}</div>
            <div>${activeOpt.notes}</div>
          </div>

          <input type="text" data-note="${activeOpt.id}" placeholder="Iteration notes for ${activeOpt.name}..." value="${noteVal.replace(/"/g, '&quot;')}" style="width:100%;font-size:0.82rem;background:#0e121a;color:var(--text);border:1px solid var(--border);border-radius:6px;padding:6px 8px;">
        </div>
      </div>

      <div>
        <div class="owt-ctrl-label" style="margin-bottom:6px;">
          <span>Candidates (${list.length}) — Click thumbnail to switch 16x16 preview</span>
        </div>
        <div class="owt-thumb-strip" data-thumbs></div>
      </div>
    `;

    const patchCanvas = card.querySelector('canvas[data-role="patch"]');
    const singleCanvas = card.querySelector('canvas[data-role="single"]');
    canvases.push({ type: `wb_${groupKey}`, opt: activeOpt, wbState, singleCanvas, patchCanvas });

    // Thumbnails
    const thumbStrip = card.querySelector('[data-thumbs]');
    for (const opt of list) {
      const isSelected = opt.id === activeOpt.id;
      const isStar = Boolean(ui.stars[opt.id]);
      const thumb = document.createElement('button');
      thumb.type = 'button';
      thumb.className = `owt-thumb${isSelected ? ' active' : ''}`;
      const badge = opt.status === 'current'
        ? '<span class="badge b-planned" style="font-size:0.62rem;padding:1px 5px;">ROM</span>'
        : opt.status === 'baseline'
          ? '<span class="badge" style="font-size:0.62rem;padding:1px 5px;background:rgba(52,211,153,0.16);color:#6ee7b7;border:1px solid rgba(52,211,153,0.4);">Base</span>'
          : '<span class="badge b-local" style="font-size:0.62rem;padding:1px 5px;">Cand</span>';
      const starHtml = isStar ? '<span style="color:var(--gold);font-size:0.75rem;">★</span>' : '';
      thumb.innerHTML = `
        <canvas style="image-rendering:pixelated;border:1px solid var(--border);border-radius:4px;flex-shrink:0;"></canvas>
        <div class="owt-thumb-meta">
          <div class="owt-thumb-title" title="${opt.name}">${opt.name}</div>
          <div class="owt-thumb-badges">${badge}${starHtml}</div>
        </div>
      `;
      const thumbCanvas = thumb.querySelector('canvas');
      canvases.push({ type: 'thumb', group: groupKey, opt, canvas: thumbCanvas });
      thumb.onclick = () => {
        const preset = defaultPresetFor(opt, groupKey);
        ui.wb[groupKey] = { ...preset, patchZoom: wbState.patchZoom };
        saveState();
        renderAll();
      };
      thumbStrip.appendChild(thumb);
    }

    // Bind workbench controls
    card.querySelector('[data-star]').onclick = () => {
      ui.stars[activeOpt.id] = !ui.stars[activeOpt.id];
      saveState();
      renderAll();
    };
    card.querySelector('[data-note]').oninput = ev => {
      ui.notes[activeOpt.id] = ev.target.value;
      saveState();
    };
    card.querySelector('[data-to-sandbox]').onclick = () => {
      loadCandidateIntoSandbox(groupKey, activeOpt);
    };
    card.querySelector('[data-reset-preset]').onclick = () => {
      ui.wb[groupKey] = defaultPresetFor(activeOpt, groupKey);
      saveState();
      renderAll();
    };

    const syncFpsUi = val => {
      wbState.fps = val;
      const sf = fpsToFrameSteps(val);
      const sr = val / gameFps;
      const rStr = Math.abs(sr - 1) < 0.08
        ? '1x Game'
        : (sr >= 1 ? `${sr.toFixed(1).replace(/\.0$/, '')}x` : `${sr.toFixed(2).replace(/0$/, '')}x`);
      const valEl = card.querySelector('[data-val="fps"]');
      if (valEl) valEl.textContent = `${val} fps (${sf}f · ${rStr})`;
      const sliderEl = card.querySelector('[data-slider="fps"]');
      if (sliderEl) sliderEl.value = String(val);
      card.querySelectorAll('[data-fps]').forEach(b => b.classList.toggle('active', Number(b.dataset.fps) === val));
    };

    card.querySelectorAll('[data-fps]').forEach(btn => {
      btn.onclick = () => {
        syncFpsUi(Number(btn.dataset.fps));
        saveState();
        drawFrame(ui.tick);
      };
    });

    card.querySelectorAll('[data-slider]').forEach(slider => {
      slider.oninput = () => {
        const key = slider.dataset.slider;
        const val = Number(slider.value);
        if (key === 'fps') {
          syncFpsUi(val);
        } else {
          wbState[key] = val;
          const valEl = card.querySelector(`[data-val="${key}"]`);
          if (valEl) {
            if (key === 'activePct') valEl.textContent = formatActiveVal();
            else valEl.textContent = key === 'restPct' ? `${val}%` : `${val}x`;
          }
        }
        saveState();
        drawFrame(ui.tick);
      };
    });

    card.querySelectorAll('[data-dist]').forEach(btn => {
      btn.onclick = () => {
        wbState.distribution = btn.dataset.dist;
        const activeEl = card.querySelector('[data-val="activePct"]');
        if (activeEl) activeEl.textContent = formatActiveVal();
        saveState();
        card.querySelectorAll('[data-dist]').forEach(b => b.classList.toggle('active', b === btn));
        drawFrame(ui.tick);
      };
    });

    card.querySelectorAll('[data-style]').forEach(btn => {
      btn.onclick = () => {
        wbState.animStyle = btn.dataset.style;
        saveState();
        card.querySelectorAll('[data-style]').forEach(b => b.classList.toggle('active', b === btn));
        drawFrame(ui.tick);
      };
    });

    container.appendChild(card);
  }

  function renderAll() {
    canvases.length = 0;
    const envGrid = document.getElementById('owt-env-grid');
    const statsEl = document.getElementById('owt-stats');
    if (!envGrid) return;

    const settledEnvs = data.environments.filter(e => e.status === 'settled');

    if (statsEl) {
      statsEl.innerHTML =
        `<span>Source: <strong>${data.source}</strong></span>` +
        `<span>Settled Environment Types: <strong>${settledEnvs.length}</strong></span>`;
    }

    envGrid.innerHTML = '';
    for (const env of settledEnvs) {
      const card = document.createElement('section');
      card.className = 'owt-settled-card';
      card.innerHTML = `
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;">
          <h3>${env.name} <span class="mono" style="font-size:0.74rem;color:var(--muted);font-weight:500;">${env.tile_ids}</span></h3>
          <span class="badge b-built">Settled</span>
        </div>
        <div class="owt-settled-stage">
          <div class="owt-preview-col">
            <span class="owt-preview-label">2x2 Tile</span>
            <canvas class="owt-canvas"></canvas>
          </div>
          <div class="owt-preview-col">
            <span class="owt-preview-label">8x8 Patch</span>
            <canvas class="owt-canvas"></canvas>
          </div>
        </div>
        <div class="owt-settled-meta">
          <div><strong>How:</strong> ${env.mechanism}</div>
          <div><strong>Timing:</strong> ${env.timing}</div>
        </div>
      `;
      const [singleCanvas, patchCanvas] = card.querySelectorAll('canvas');
      canvases.push({ type: 'settled_env', kind: env.kind, env, singleCanvas, patchCanvas });
      envGrid.appendChild(card);
    }

    drawFrame(ui.tick);
  }

  function drawFrame(tick) {
    for (const item of canvases) {
      if (item.type === 'settled_env') {
        drawSettledCardCanvas(item, tick);
      }
    }
    drawSceneCanvas(tick);
  }

  function drawSceneCanvas(tick) {
    const canvas = document.getElementById('owt-scene-canvas');
    if (!canvas) return;
    const scale = ui.sceneZoom || 2;
    const mCols = 16;
    const mRows = 15;
    const pw = mCols * 16 * scale;
    const ph = mRows * 16 * scale;
    if (canvas.width !== pw) canvas.width = pw;
    if (canvas.height !== ph) canvas.height = ph;
    const ctx = canvas.getContext('2d');
    ctx.imageSmoothingEnabled = false;

    const palFoliage = resolvePal('west_foliage');
    const palWater = resolvePal('water_desert');
    const palMtn = resolvePal('mountain_grave');
    const palRoad = resolvePal('road');
    const palSpr0 = resolvePal('spr0');

    const waterEnv = data.environments.find(e => e.id === 'water');
    const desertEnv = data.environments.find(e => e.id === 'desert');
    const mtnEnv = data.environments.find(e => e.id === 'mountain');
    const roadTile = data.road_tile || desertEnv.frames[0];

    const grassOpt = data.grass_possibilities[0];
    const grassWb = {
      ...defaultPresetFor(grassOpt, 'grass'),
      fps: 1,
      distribution: 'ingame',
      exactSlots: 5,
      animStyle: 'loop',
      restPct: 0,
    };
    const forestOpt = data.forest_possibilities[0];
    const forestWb = {
      ...defaultPresetFor(forestOpt, 'forest'),
      fps: 2,
      distribution: 'ingame',
      exactSlots: 6,
      animStyle: 'pulse',
      restPct: 0,
    };

    const grassCells = [];
    const forestCells = [];
    const desertCells = [];
    for (let mr = 0; mr < mRows; mr++) {
      const rowStr = SCENE_MAP[mr];
      for (let mc = 0; mc < mCols; mc++) {
        const ch = rowStr[mc];
        if (ch === 'G') {
          for (let qr = 0; qr < 2; qr++) {
            for (let qc = 0; qc < 2; qc++) {
              grassCells.push([mc * 2 + qc, mr * 2 + qr]);
            }
          }
        } else if (ch === 'F') {
          forestCells.push([mc, mr]);
        } else if (ch === 'D') {
          desertCells.push([mc, mr]);
        }
      }
    }

    const waterStep = Math.floor(tick / 16) % waterEnv.frames.length;
    const waterTile = waterEnv.frames[waterStep];

    const grassActivePct = grassWb.activePct ?? 18;
    const forestActivePct = forestWb.activePct ?? 34;

    const grassSlotSeqs = [['$9E'], ['$A0'], ['$A2'], ['$9F']];
    const gIngame = grassWb.distribution === 'ingame'
      ? computeInGameSlots(tick, 32, 30, grassSlotSeqs, grassWb, 101, grassCells)
      : null;
    const fIngameTl = forestWb.distribution === 'ingame'
      ? computeInGameSlots(tick, 16, 15, forestOpt.tl_sequences, forestWb, 202, forestCells)
      : null;
    const fIngameTr = forestWb.distribution === 'ingame'
      ? computeInGameSlots(tick, 16, 15, forestOpt.tr_sequences, forestWb, 202, forestCells)
      : null;

    for (let mr = 0; mr < mRows; mr++) {
      const rowStr = SCENE_MAP[mr];
      for (let mc = 0; mc < mCols; mc++) {
        const ch = rowStr[mc];
        const mx = mc * 16 * scale;
        const my = mr * 16 * scale;

        if (ch === 'W') {
          for (let q = 0; q < 4; q++) {
            drawTile8(ctx, waterTile, mx + (q & 1) * 8 * scale, my + (q >> 1) * 8 * scale, scale, palWater);
          }
        } else if (ch === 'D') {
          for (let q = 0; q < 4; q++) {
            drawTile8(ctx, desertEnv.frames[0], mx + (q & 1) * 8 * scale, my + (q >> 1) * 8 * scale, scale, palWater);
          }
        } else if (ch === 'M') {
          drawTile8(ctx, mtnEnv.frames[0], mx, my, scale, palMtn);
          drawTile8(ctx, mtnEnv.frames[1], mx, my + 8 * scale, scale, palMtn);
          drawTile8(ctx, mtnEnv.frames[2], mx + 8 * scale, my, scale, palMtn);
          drawTile8(ctx, mtnEnv.frames[3], mx + 8 * scale, my + 8 * scale, scale, palMtn);
        } else if (ch === 'R') {
          for (let q = 0; q < 4; q++) {
            drawTile8(ctx, roadTile, mx + (q & 1) * 8 * scale, my + (q >> 1) * 8 * scale, scale, palRoad);
          }
        } else if (ch === 'G') {
          for (let qr = 0; qr < 2; qr++) {
            for (let qc = 0; qc < 2; qc++) {
              const tc = mc * 2 + qc;
              const tr = mr * 2 + qr;
              let tile = grassOpt.tiles.base;
              if (gIngame) {
                const k = gIngame.get(`${tc},${tr}`);
                if (k && grassOpt.tiles[k]) tile = grassOpt.tiles[k];
              } else if ((hash2d(tc, tr, 99) % 100) < grassActivePct) {
                const h = hash2d(tc, tr, 13);
                const rawSeq = (grassWb.distribution === 'random' && grassOpt.sequences.length > 1)
                  ? grassOpt.sequences[h % grassOpt.sequences.length]
                  : grassOpt.sequences[0];
                const seq = buildStyledSequence(rawSeq, grassWb.animStyle, grassWb.restPct);
                const sIdx = cellStepIndex(tick, tc, tr, 31, 29, grassWb, seq.length, 13);
                tile = grassOpt.tiles[seq[sIdx]] || grassOpt.tiles.base;
              }
              drawTile8(ctx, tile, mx + qc * 8 * scale, my + qr * 8 * scale, scale, palFoliage);
            }
          }
        } else if (ch === 'F') {
          let tl = forestOpt.base.tl;
          let tr = forestOpt.base.tr;
          const treeId = mc + mr * 16;
          if (fIngameTl) {
            const kl = fIngameTl.get(`${mc},${mr}`);
            const kr = fIngameTr.get(`${mc},${mr}`);
            if (kl && forestOpt.tl_variants[kl]) tl = forestOpt.tl_variants[kl];
            if (kr && forestOpt.tr_variants[kr]) tr = forestOpt.tr_variants[kr];
          } else if ((hash2d(mc, mr, 99) % 100) < forestActivePct) {
            const rawL = (forestWb.distribution === 'random' && forestOpt.tl_sequences.length > 1)
              ? forestOpt.tl_sequences[treeId % forestOpt.tl_sequences.length]
              : forestOpt.tl_sequences[0];
            const rawR = (forestWb.distribution === 'random' && forestOpt.tr_sequences.length > 1)
              ? forestOpt.tr_sequences[treeId % forestOpt.tr_sequences.length]
              : forestOpt.tr_sequences[0];
            const seqL = buildStyledSequence(rawL, forestWb.animStyle, forestWb.restPct);
            const seqR = buildStyledSequence(rawR, forestWb.animStyle, forestWb.restPct);
            const sIdxL = cellStepIndex(tick, mc, mr, 15, 14, forestWb, seqL.length, 29);
            const sIdxR = cellStepIndex(tick, mc, mr, 15, 14, forestWb, seqR.length, 29);
            if (forestOpt.tl_variants[seqL[sIdxL]]) tl = forestOpt.tl_variants[seqL[sIdxL]];
            if (forestOpt.tr_variants[seqR[sIdxR]]) tr = forestOpt.tr_variants[seqR[sIdxR]];
          }
          drawTile8(ctx, tl, mx, my, scale, palFoliage);
          drawTile8(ctx, forestOpt.base.bl, mx, my + 8 * scale, scale, palFoliage);
          drawTile8(ctx, tr, mx + 8 * scale, my, scale, palFoliage);
          drawTile8(ctx, forestOpt.base.br, mx + 8 * scale, my + 8 * scale, scale, palFoliage);
        }
      }
    }

    // Subtle desert glint & rare grass pollen specks
    const glint = data.particles.desert_glint;
    if (desertCells.length) {
      for (let slot = 0; slot < 2; slot++) {
        const lt = (tick + slot * 31) % 64;
        if (lt < glint.duration) {
          const cyc = Math.floor((tick + slot * 31) / 64);
          const h = hash2d(slot, cyc, 42);
          const [dmc, dmr] = desertCells[h % desertCells.length];
          const gx = dmc * 16 + 2 + ((h >> 8) % 10);
          const gy = dmr * 16 + 2 + ((h >> 12) % 10);
          const f = Math.min(glint.frames.length - 1, Math.floor((lt / glint.duration) * glint.frames.length));
          drawTile8(ctx, glint.frames[f], gx * scale, gy * scale, scale, palSpr0, true);
        }
      }
    }
    if (ui.scenePollen) {
      const speck = glint.frames[0];
      for (let slot = 0; slot < 2; slot++) {
        const lt = (tick + slot * 53) % 120;
        if (lt < 24) {
          const cyc = Math.floor((tick + slot * 53) / 120);
          const h = hash2d(slot, cyc, 88);
          const mc = h % 16;
          const mr = 2 + ((h >> 8) % 12);
          if (SCENE_MAP[mr] && SCENE_MAP[mr][mc] === 'G') {
            const px = mc * 16 + 4 + ((h >> 12) % 8);
            const py = mr * 16 + 10 - Math.floor(lt / 4);
            drawTile8(ctx, speck, px * scale, py * scale, scale, palSpr0, true);
          }
        }
      }
    }
  }

  function bindControls() {
    const filterEl = document.getElementById('owt-filter');
    const regionEl = document.getElementById('owt-region');
    const zoomEl = document.getElementById('owt-zoom');
    const speedEl = document.getElementById('owt-speed');
    const playEl = document.getElementById('owt-play');
    const stepEl = document.getElementById('owt-step');
    const gridEl = document.getElementById('owt-grid');
    const sbTargetEl = document.getElementById('owt-sb-target');
    const sbCloneEl = document.getElementById('owt-sb-clone');
    const sbShiftLEl = document.getElementById('owt-sb-shiftl');
    const sbShiftREl = document.getElementById('owt-sb-shiftr');
    const sbResetEl = document.getElementById('owt-sb-reset');
    const sbCopyEl = document.getElementById('owt-sb-copy');
    const copyMdEl = document.getElementById('owt-copy-md');

    const sceneZoomEl = document.getElementById('owt-scene-zoom');
    const scenePollenEl = document.getElementById('owt-scene-pollen');
    if (sceneZoomEl) sceneZoomEl.onchange = () => { ui.sceneZoom = Number(sceneZoomEl.value); drawSceneCanvas(ui.tick); };
    if (scenePollenEl) scenePollenEl.onchange = () => { ui.scenePollen = scenePollenEl.checked; drawSceneCanvas(ui.tick); };

    if (filterEl) filterEl.onchange = () => { ui.filter = filterEl.value; renderAll(); };
    if (regionEl) regionEl.onchange = () => { ui.region = regionEl.value; drawFrame(ui.tick); };
    if (zoomEl) zoomEl.onchange = () => { ui.zoom = Number(zoomEl.value); drawFrame(ui.tick); };
    if (speedEl) speedEl.onchange = () => { ui.speed = Number(speedEl.value); };
    if (playEl) {
      playEl.onclick = () => {
        ui.playing = !ui.playing;
        playEl.textContent = ui.playing ? 'Pause' : 'Play';
      };
    }
    if (stepEl) {
      stepEl.onclick = () => {
        ui.playing = false;
        if (playEl) playEl.textContent = 'Play';
        ui.tick += 1;
        drawFrame(ui.tick);
      };
    }
    if (gridEl) {
      gridEl.onchange = () => {
        ui.showGrid = gridEl.checked;
        drawFrame(ui.tick);
      };
    }
    if (sbTargetEl) {
      sbTargetEl.onchange = () => {
        ui.sbTarget = sbTargetEl.value;
        renderSandbox();
        drawSandboxPreview(ui.tick);
      };
    }
    if (sbCloneEl) {
      sbCloneEl.onclick = () => {
        const frames = getSandboxFrames(ui.sbTarget);
        frames[ui.sbFrame] = [...frames[0]];
        saveState();
        renderSandbox();
      };
    }
    const shiftSandboxRow = dir => {
      const frames = getSandboxFrames(ui.sbTarget);
      const cur = frames[ui.sbFrame];
      const next = [...cur];
      for (let r = 0; r < 8; r++) {
        for (let c = 0; c < 8; c++) {
          const nc = (c - dir + 8) % 8;
          next[r * 8 + c] = cur[r * 8 + nc];
        }
      }
      frames[ui.sbFrame] = next;
      saveState();
      renderSandbox();
    };
    if (sbShiftLEl) sbShiftLEl.onclick = () => shiftSandboxRow(-1);
    if (sbShiftREl) sbShiftREl.onclick = () => shiftSandboxRow(1);
    if (sbResetEl) {
      sbResetEl.onclick = () => {
        delete ui.sandbox[ui.sbTarget];
        saveState();
        renderSandbox();
        showToast('Sandbox reset to base ROM tile');
      };
    }
    if (sbCopyEl) {
      sbCopyEl.onclick = async () => {
        const frames = getSandboxFrames(ui.sbTarget);
        const lines = frames.map((f, idx) => {
          const rows = [];
          for (let r = 0; r < 8; r++) {
            rows.push("'" + f.slice(r * 8, (r + 1) * 8).join('') + "'");
          }
          return `    # ${ui.sbTarget} frame ${idx}\n    encode_tile([\n        ${rows.join(',\n        ')},\n    ]),`;
        });
        const text = `[\n${lines.join('\n')}\n]`;
        try {
          await navigator.clipboard.writeText(text);
          showToast('Copied Python encode_tile() snippet');
        } catch {
          showToast('Clipboard blocked; check console');
          console.log(text);
        }
      };
    }
    if (copyMdEl) {
      copyMdEl.onclick = async () => {
        const lines = ['# Overworld Tile Animation Notes', ''];
        for (const group of [
          ['Grass ($6D)', data.grass_possibilities],
          ['Forest ($68-$6B)', data.forest_possibilities],
        ]) {
          lines.push(`## ${group[0]}`);
          for (const opt of group[1]) {
            const star = ui.stars[opt.id] ? ' [SHORTLISTED]' : '';
            const note = ui.notes[opt.id] ? ` — ${ui.notes[opt.id]}` : '';
            lines.push(`- **${opt.name}**${star}${note}`);
          }
          lines.push('');
        }
        try {
          await navigator.clipboard.writeText(lines.join('\n'));
          showToast('Copied Markdown iteration notes');
        } catch {
          showToast('Clipboard blocked');
        }
      };
    }
  }

  let rafId = null;
  let lastTs = 0;
  let accum = 0;
  function loop(ts) {
    if (!ui.isActiveTab) {
      rafId = null;
      return;
    }
    if (!lastTs) lastTs = ts;
    const dt = Math.min(100, ts - lastTs);
    lastTs = ts;
    if (ui.playing) {
      accum += dt * ui.speed;
      const stepMs = 1000 / 60;
      if (accum >= stepMs) {
        const steps = Math.floor(accum / stepMs);
        accum -= steps * stepMs;
        ui.tick += steps;
        drawFrame(ui.tick);
      }
    }
    rafId = requestAnimationFrame(loop);
  }

  window.addEventListener('barba:tab', ev => {
    const active = ev.detail && ev.detail.tab === 'owtiles';
    ui.isActiveTab = active;
    if (active && !rafId) {
      lastTs = 0;
      rafId = requestAnimationFrame(loop);
    }
  });

  bindControls();
  renderAll();
})();
