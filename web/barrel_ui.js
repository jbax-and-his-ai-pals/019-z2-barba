(() => {
  const data = window.BARREL_DATA;
  if (!data) return;

  const STORAGE_KEY = 'barba_barrel_lab_v1';
  const NES_PAL = data.nes_palette;
  const BGS = data.backgrounds;
  const PALS = data.palettes;

  const baseMap = new Map(data.parts.baseline.map(p => [p.id, p]));
  const wobbleMap = new Map(data.parts.wobble.map(p => [p.id, p]));

  const ANIM_MODES = [
    { id: 'rom_wobble_4p', label: 'ROM 4-Phase (Wobble + V-Flip)' },
    { id: 'wobble_8p_ext', label: '8-Phase Extended Wobble (32f)' },
    { id: 'color_shimmer_8p', label: '8-Phase + Color Shimmer' },
    { id: 'asymmetric_12f', label: 'Asymmetric Lurch (12f/step)' },
    { id: 'base_only_4p', label: 'Baseline Only (4-Phase V-Flip)' },
    { id: 'flip_2f', label: 'Fast 2f Wobble' },
    { id: 'steady', label: 'Steady' },
  ];

  const BOUNCE_STYLES = data.bounce_styles || {
    rom_4px: { label: 'ROM 4px Parabolic', table: data.bounce_table },
  };

  function loadState() {
    try {
      const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}');
      return {
        editedBase: parsed.editedBase && typeof parsed.editedBase === 'object' ? parsed.editedBase : {},
        editedWobble: parsed.editedWobble && typeof parsed.editedWobble === 'object' ? parsed.editedWobble : {},
        builder: parsed.builder && typeof parsed.builder === 'object' ? parsed.builder : null,
      };
    } catch {
      return { editedBase: {}, editedWobble: {}, builder: null };
    }
  }

  function saveState() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({
        editedBase: ui.editedBase,
        editedWobble: ui.editedWobble,
        builder: ui.builder,
      }));
    } catch {}
  }

  const saved = loadState();
  const defaultBuilder = {
    baseId: 'rom_baseline',
    wobbleId: 'derived_auto',
    palId: 'pal1_barrel',
    animMode: 'rom_wobble_4p',
    bounceStyle: 'rom_4px',
    palShimmer: false,
    dir: 1,
  };

  function deriveWobbleFromBase(basePixels) {
    const out = basePixels.slice();
    // 1) Rotate outer tread teeth (col 0 on rows 3..12) by 1px so ribbed barrels spin their ribs
    const teeth = [];
    for (let r = 3; r <= 12; r++) teeth.push(basePixels[r * 8]);
    for (let i = 0; i < teeth.length; i++) {
      const r = 3 + i;
      const prev = teeth[(i - 1 + teeth.length) % teeth.length];
      out[r * 8] = prev;
      // Keep col 1 connected if a tooth shifted away
      if (prev === 0 && out[r * 8 + 1] === 0) out[r * 8 + 1] = 1;
    }
    // 2) Thicken red rim in top half (rows 1..3) without flattening the outer silhouette
    for (let c = 0; c < 8; c++) {
      if (out[1 * 8 + c] === 2) out[1 * 8 + c] = 1;
    }
    for (const r of [2, 3]) {
      let seen = 0;
      for (let c = 0; c < 8; c++) {
        const v = out[r * 8 + c];
        if (v !== 0) {
          if (seen < 2 && v === 2) out[r * 8 + c] = 1;
          seen++;
        }
      }
    }
    return out;
  }

  let randomBounceTbl = [0, 2, 4, 3, 1, 0, 3, 5, 4, 2, 0, 1, 3, 2, 0, 1];
  function regenerateRandomBounce() {
    const out = [];
    for (let i = 0; i < 16; i++) {
      if (i % 5 === 0) out.push(0);
      else out.push(1 + Math.floor(Math.random() * 5));
    }
    randomBounceTbl = out;
  }

  let romBounceBoost = 0;
  let romBounceCycle = -1;
  function getBounceOffset(tick, cfg) {
    if (!ui.bounce) return 0;
    const styleId = cfg.bounceStyle || 'rom_4px';
    if (styleId === 'cobble_random') {
      return randomBounceTbl[tick & 0x0f];
    }
    const entry = BOUNCE_STYLES[styleId] || BOUNCE_STYLES.rom_4px;
    const base = entry.table[tick & 0x0f] || 0;
    if (styleId === 'rom_4px') {
      const cyc = tick >> 4;
      if (cyc !== romBounceCycle) {
        romBounceCycle = cyc;
        romBounceBoost = Math.floor(Math.random() * 3); // +0..+2px per bounce
      }
      if (base >= 4) return base + romBounceBoost;
      if (base === 3) return base + (romBounceBoost > 0 ? 1 : 0);
    }
    return base;
  }

  const ui = {
    bg: 'palace_brick',
    zoom: 8,
    fps: 8,
    playing: true,
    rolling: true,
    bounce: true,
    wallShatter: true,
    showGrid: false,
    tick: 0,
    sbColor: 1,
    editedBase: saved.editedBase,
    editedWobble: saved.editedWobble,
    builder: Object.assign({}, defaultBuilder, saved.builder || {}),
    isActiveTab: false,
  };

  const rgbCss = idx => {
    const [r, g, b] = NES_PAL[idx & 0x3f];
    return `rgb(${r},${g},${b})`;
  };

  function showToast(msg) {
    const el = document.getElementById('br-toast');
    if (!el) return;
    el.textContent = msg;
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => { el.textContent = ''; }, 2400);
  }

  function getPartPixels(kind, id) {
    if (kind === 'wobble' && id === 'derived_auto') {
      if (Array.isArray(ui.editedWobble.derived_auto) && ui.editedWobble.derived_auto.length === 128) {
        return ui.editedWobble.derived_auto;
      }
      return deriveWobbleFromBase(getPartPixels('base', ui.builder.baseId));
    }
    const map = kind === 'base' ? baseMap : wobbleMap;
    const ed = kind === 'base' ? ui.editedBase : ui.editedWobble;
    if (Array.isArray(ed[id]) && ed[id].length === 128) {
      return ed[id];
    }
    const entry = map.get(id) || map.values().next().value;
    return entry.pixels;
  }

  function drawSceneBackground(ctx, wPx, hPx, scale, withWall) {
    const bg = BGS[ui.bg] || BGS.palace_brick;
    ctx.fillStyle = rgbCss(bg.bg_color);
    ctx.fillRect(0, 0, wPx * scale, hPx * scale);

    if (ui.bg !== 'solid_black') {
      if (ui.bg === 'overworld_grass') {
        const groundY = Math.floor(hPx * 0.72);
        ctx.fillStyle = rgbCss(bg.brick_dark);
        ctx.fillRect(0, groundY * scale, wPx * scale, (hPx - groundY) * scale);
        ctx.fillStyle = rgbCss(bg.brick_mid);
        ctx.fillRect(0, groundY * scale, wPx * scale, 2 * scale);
        ctx.fillStyle = rgbCss(bg.brick_hi);
        for (let x = 2; x < wPx; x += 12) {
          ctx.fillRect(x * scale, (groundY - 2) * scale, 2 * scale, 2 * scale);
          ctx.fillRect((x + 4) * scale, (groundY - 3) * scale, 2 * scale, 3 * scale);
        }
      } else {
        const brickW = 16;
        const brickH = 8;
        for (let y = 0; y < hPx; y += brickH) {
          const row = Math.floor(y / brickH);
          const xOff = (row % 2) * (brickW / 2);
          for (let x = -brickW; x < wPx + brickW; x += brickW) {
            const bx = x + xOff;
            ctx.fillStyle = rgbCss(bg.brick_dark);
            ctx.fillRect(bx * scale, y * scale, (brickW - 1) * scale, (brickH - 1) * scale);
            ctx.fillStyle = rgbCss(bg.brick_mid);
            ctx.fillRect(bx * scale, y * scale, (brickW - 2) * scale, 1 * scale);
            ctx.fillRect(bx * scale, y * scale, 1 * scale, (brickH - 2) * scale);
          }
        }
      }
    }

    // Palace floor strip at bottom 8px
    const floorY = hPx - 8;
    ctx.fillStyle = rgbCss(0x0c);
    ctx.fillRect(0, floorY * scale, wPx * scale, 8 * scale);
    ctx.fillStyle = rgbCss(0x2c);
    ctx.fillRect(0, floorY * scale, wPx * scale, 2 * scale);
    ctx.fillStyle = rgbCss(0x1c);
    for (let x = 0; x < wPx; x += 8) {
      ctx.fillRect(x * scale, (floorY + 2) * scale, 1 * scale, 6 * scale);
    }

    // 16px-tall palace ledge/wall on the right for shatter preview
    if (withWall) {
      const wallX = wPx - 16;
      const wallY = floorY - 16;
      ctx.fillStyle = rgbCss(0x0c);
      ctx.fillRect(wallX * scale, wallY * scale, 16 * scale, 16 * scale);
      ctx.fillStyle = rgbCss(0x2c);
      ctx.fillRect(wallX * scale, wallY * scale, 16 * scale, 2 * scale);
      ctx.fillRect(wallX * scale, wallY * scale, 2 * scale, 16 * scale);
      ctx.fillStyle = rgbCss(0x1c);
      ctx.fillRect((wallX + 8) * scale, (wallY + 2) * scale, 1 * scale, 14 * scale);
    }

    if (ui.showGrid) {
      ctx.strokeStyle = 'rgba(255,255,255,0.12)';
      ctx.lineWidth = 1;
      for (let x = 0; x <= wPx; x += 8) {
        ctx.beginPath();
        ctx.moveTo(x * scale + 0.5, 0);
        ctx.lineTo(x * scale + 0.5, hPx * scale);
        ctx.stroke();
      }
      for (let y = 0; y <= hPx; y += 8) {
        ctx.beginPath();
        ctx.moveTo(0, y * scale + 0.5);
        ctx.lineTo(wPx * scale, y * scale + 0.5);
        ctx.stroke();
      }
    }
  }

  function draw8x16(ctx, pixels, palColors, dx, dy, scale, hFlip, vFlip) {
    for (let row = 0; row < 16; row++) {
      const srcY = vFlip ? 15 - row : row;
      for (let col = 0; col < 8; col++) {
        const srcX = hFlip ? 7 - col : col;
        const c = pixels[srcY * 8 + srcX];
        if (!c) continue;
        ctx.fillStyle = rgbCss(palColors[c]);
        ctx.fillRect((dx + col) * scale, (dy + row) * scale, scale, scale);
      }
    }
  }

  function barrelFrameState(tick, cfg, basePixels, wobblePixels) {
    let phase = tick & 0x0c;
    if (cfg.dir < 0) phase ^= 0x0c;

    let useWobble = false;
    let lVFlip = false;
    let rVFlip = false;
    let palOverride = null;

    if (cfg.animMode === 'rom_wobble_4p') {
      useWobble = (phase & 0x04) === 0;
      lVFlip = (phase & 0x08) !== 0;
      rVFlip = ((phase & 0x04) !== 0) !== ((phase & 0x08) !== 0);
    } else if (cfg.animMode === 'wobble_8p_ext') {
      // 8-step (32-frame) cycle: Base -> WobTop -> Base -> WobBot -> Base -> WobL -> WobR -> Base
      const step = (tick >> 2) & 7;
      const p8 = cfg.dir < 0 ? (7 - step) : step;
      useWobble = p8 === 1 || p8 === 3 || p8 === 5 || p8 === 6;
      lVFlip = p8 === 3 || p8 === 4 || p8 === 6;
      rVFlip = p8 === 2 || p8 === 3 || p8 === 5;
    } else if (cfg.animMode === 'color_shimmer_8p') {
      const step = (tick >> 2) & 7;
      useWobble = (step & 1) === 0;
      lVFlip = (step & 4) !== 0;
      rVFlip = ((step & 2) !== 0) !== ((step & 4) !== 0);
      if (step === 0 || step === 4) palOverride = 'pal3_solar';
      else if (step === 2 || step === 6) palOverride = 'pal1_ember';
    } else if (cfg.animMode === 'asymmetric_12f') {
      const m = tick % 24;
      useWobble = m < 5 || (m >= 12 && m < 17);
      lVFlip = m >= 12;
      rVFlip = (m >= 5 && m < 12) || (m >= 12 && m < 17);
    } else if (cfg.animMode === 'base_only_4p') {
      useWobble = false;
      lVFlip = (phase & 0x08) !== 0;
      rVFlip = ((phase & 0x04) !== 0) !== ((phase & 0x08) !== 0);
    } else if (cfg.animMode === 'flip_2f') {
      useWobble = (tick & 0x02) === 0;
      lVFlip = (tick & 0x04) !== 0;
      rVFlip = lVFlip;
    }

    if (cfg.palShimmer && !palOverride) {
      if ((tick & 0x08) !== 0 && useWobble) palOverride = 'pal3_solar';
    }

    return {
      pixels: useWobble ? wobblePixels : basePixels,
      lVFlip,
      rVFlip,
      palId: palOverride || cfg.palId,
      phaseLabel: useWobble ? (lVFlip ? 'Wobble (Bottom)' : 'Wobble (Top)') : 'Baseline',
    };
  }

  function renderInPlace(canvas, cfg, basePixels, wobblePixels) {
    if (!canvas) return;
    const scale = ui.zoom;
    const wPx = 32;
    const hPx = 32;
    canvas.width = wPx * scale;
    canvas.height = hPx * scale;
    const ctx = canvas.getContext('2d');
    drawSceneBackground(ctx, wPx, hPx, scale, false);

    const bounceDy = getBounceOffset(ui.tick, cfg);
    const bx = 8;
    const by = hPx - 8 - 16 - bounceDy;
    const st = barrelFrameState(ui.tick, cfg, basePixels, wobblePixels);
    const palColors = (PALS[st.palId] || PALS.pal1_barrel).colors;

    draw8x16(ctx, st.pixels, palColors, bx, by, scale, false, st.lVFlip);
    draw8x16(ctx, st.pixels, palColors, bx + 8, by, scale, true, st.rVFlip);
    return st;
  }

  function renderStream(canvas, cfg, basePixels, wobblePixels) {
    if (!canvas) return;
    const scale = ui.zoom;
    const wrap = canvas.parentElement;
    const availW = wrap && wrap.clientWidth ? wrap.clientWidth : 640;
    const wPx = Math.max(96, Math.floor(availW / scale));
    const hPx = 32;
    canvas.width = wPx * scale;
    canvas.height = hPx * scale;
    const ctx = canvas.getContext('2d');
    drawSceneBackground(ctx, wPx, hPx, scale, ui.wallShatter);

    const floorY = hPx - 8;
    const baseY = floorY - 16;

    if (!ui.rolling) {
      const bx = Math.floor(wPx / 2) - 8;
      const bounceDy = getBounceOffset(ui.tick, cfg);
      const st = barrelFrameState(ui.tick, cfg, basePixels, wobblePixels);
      const palColors = (PALS[st.palId] || PALS.pal1_barrel).colors;
      draw8x16(ctx, st.pixels, palColors, bx, baseY - bounceDy, scale, false, st.lVFlip);
      draw8x16(ctx, st.pixels, palColors, bx + 8, baseY - bounceDy, scale, true, st.rVFlip);
      return;
    }

    const wallX = ui.wallShatter ? wPx - 16 : wPx + 16;
    const travelDist = Math.max(32, wallX - 16);
    const rollFrames = Math.ceil(travelDist / 2);
    const burstFrames = ui.wallShatter ? 18 : 0;
    const cycle = rollFrames + burstFrames;
    const t = ui.tick % cycle;

    if (t < rollFrames) {
      const bx = cfg.dir > 0 ? t * 2 : (wallX - 16 - t * 2);
      const bounceDy = getBounceOffset(ui.tick, cfg);
      const st = barrelFrameState(ui.tick, cfg, basePixels, wobblePixels);
      const palColors = (PALS[st.palId] || PALS.pal1_barrel).colors;
      draw8x16(ctx, st.pixels, palColors, bx, baseY - bounceDy, scale, false, st.lVFlip);
      draw8x16(ctx, st.pixels, palColors, bx + 8, baseY - bounceDy, scale, true, st.rVFlip);
    } else {
      const palColors = (PALS[cfg.palId] || PALS.pal1_barrel).colors;
      const age = t - rollFrames;
      if (age < 13) {
        const hitX = cfg.dir > 0 ? wallX - 16 : 2;
        const dy = data.burst_y_table[age] || 0;
        const vFlip = (age & 2) !== 0;
        draw8x16(ctx, data.debris_pixels, palColors, hitX - age, baseY - dy, scale, false, vFlip);
        draw8x16(ctx, data.debris_pixels, palColors, hitX + 8 + age, baseY - dy, scale, true, !vFlip);
      }
    }
  }

  function makeTileThumb(pixels, palId) {
    const c = document.createElement('canvas');
    c.width = 16 * 3;
    c.height = 16 * 3;
    c.style.imageRendering = 'pixelated';
    c.style.display = 'block';
    const ctx = c.getContext('2d');
    const palColors = (PALS[palId] || PALS.pal1_barrel).colors;
    draw8x16(ctx, pixels, palColors, 0, 0, 3, false, false);
    draw8x16(ctx, pixels, palColors, 8, 0, 3, true, false);
    return c;
  }

  function renderTileGrids() {
    const gridB = document.getElementById('br-grid-base');
    const gridW = document.getElementById('br-grid-wobble');
    if (gridB) {
      gridB.innerHTML = '';
      for (const item of data.parts.baseline) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'df-part-btn' + (ui.builder.baseId === item.id ? ' active' : '');
        btn.style.cssText = 'display:inline-flex;align-items:center;gap:8px;padding:6px 10px;';
        btn.title = item.note;
        const px = getPartPixels('base', item.id);
        btn.appendChild(makeTileThumb(px, ui.builder.palId));
        const span = document.createElement('span');
        span.textContent = item.name;
        span.style.fontSize = '0.78rem';
        btn.appendChild(span);
        btn.addEventListener('click', () => {
          ui.builder.baseId = item.id;
          // Clear stale derived wobble override so wobble tracks the newly chosen baseline
          if (ui.builder.wobbleId === 'derived_auto') {
            delete ui.editedWobble.derived_auto;
          }
          saveState();
          renderTileGrids();
          renderBuilder();
        });
        gridB.appendChild(btn);
      }
    }
    if (gridW) {
      gridW.innerHTML = '';
      const autoItem = {
        id: 'derived_auto',
        name: 'Auto-Derived from Baseline',
        note: 'Rotates outer tread/ribs and thickens top red rim from the active Baseline.',
      };
      for (const item of [autoItem, ...data.parts.wobble]) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'df-part-btn' + (ui.builder.wobbleId === item.id ? ' active' : '');
        btn.style.cssText = 'display:inline-flex;align-items:center;gap:8px;padding:6px 10px;';
        btn.title = item.note;
        const px = getPartPixels('wobble', item.id);
        btn.appendChild(makeTileThumb(px, ui.builder.palId));
        const span = document.createElement('span');
        span.textContent = item.name;
        span.style.fontSize = '0.78rem';
        btn.appendChild(span);
        btn.addEventListener('click', () => {
          ui.builder.wobbleId = item.id;
          saveState();
          renderTileGrids();
          renderBuilder();
        });
        gridW.appendChild(btn);
      }
    }
  }

  function renderPills() {
    const bgHost = document.getElementById('br-bg-pills');
    if (bgHost) {
      bgHost.innerHTML = '';
      for (const [id, bg] of Object.entries(BGS)) {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = ui.bg === id ? 'primary' : '';
        b.textContent = bg.label;
        b.addEventListener('click', () => { ui.bg = id; renderPills(); renderBuilder(); });
        bgHost.appendChild(b);
      }
    }

    const palHost = document.getElementById('br-pal-pills');
    if (palHost) {
      palHost.innerHTML = '';
      for (const [id, pal] of Object.entries(PALS)) {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = ui.builder.palId === id ? 'primary' : '';
        b.textContent = pal.label;
        b.addEventListener('click', () => {
          ui.builder.palId = id;
          saveState();
          renderPills();
          renderTileGrids();
          renderBuilderPalette();
          renderBuilder();
        });
        palHost.appendChild(b);
      }
    }

    const animHost = document.getElementById('br-anim-pills');
    if (animHost) {
      animHost.innerHTML = '';
      for (const mode of ANIM_MODES) {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = ui.builder.animMode === mode.id ? 'primary' : '';
        b.textContent = mode.label;
        b.addEventListener('click', () => {
          ui.builder.animMode = mode.id;
          saveState();
          renderPills();
          renderBuilder();
        });
        animHost.appendChild(b);
      }
    }

    const bounceHost = document.getElementById('br-bounce-pills');
    if (bounceHost) {
      bounceHost.innerHTML = '';
      for (const [id, bs] of Object.entries(BOUNCE_STYLES)) {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = ui.builder.bounceStyle === id ? 'primary' : '';
        b.textContent = bs.label;
        b.addEventListener('click', () => {
          ui.builder.bounceStyle = id;
          if (id === 'cobble_random') regenerateRandomBounce();
          saveState();
          renderPills();
          renderBuilder();
        });
        bounceHost.appendChild(b);
      }
    }
  }

  function renderBuilderPalette() {
    const host = document.getElementById('br-sb-palette');
    if (!host) return;
    host.innerHTML = '';
    const palColors = (PALS[ui.builder.palId] || PALS.pal1_barrel).colors;
    const labels = ['0: Clear', '1: Red/Rim', '2: Orange/Fill', '3: White/Hi'];
    for (let i = 0; i < 4; i++) {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = ui.sbColor === i ? 'primary' : '';
      b.style.cssText = 'display:inline-flex;align-items:center;gap:6px;padding:4px 10px;font-size:0.78rem;';
      const sw = document.createElement('span');
      sw.style.cssText = `width:12px;height:12px;border-radius:3px;border:1px solid rgba(255,255,255,0.4);background:${i === 0 ? 'transparent' : rgbCss(palColors[i])};`;
      b.appendChild(sw);
      b.appendChild(document.createTextNode(labels[i]));
      b.addEventListener('click', () => { ui.sbColor = i; renderBuilderPalette(); });
      host.appendChild(b);
    }
  }

  function drawEditor(canvas, pixels, palColors) {
    if (!canvas) return;
    const cell = 18;
    // Show 8x16 editable left half + faint 8x16 mirrored right preview
    canvas.width = 16 * cell;
    canvas.height = 16 * cell;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#0f1218';
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    for (let r = 0; r < 16; r++) {
      for (let c = 0; c < 8; c++) {
        const v = pixels[r * 8 + c];
        if (v) {
          ctx.fillStyle = rgbCss(palColors[v]);
          ctx.fillRect(c * cell, r * cell, cell, cell);
          // Mirrored right half preview
          ctx.globalAlpha = 0.65;
          ctx.fillRect((15 - c) * cell, r * cell, cell, cell);
          ctx.globalAlpha = 1;
        }
      }
    }

    ctx.strokeStyle = 'rgba(255,255,255,0.14)';
    ctx.lineWidth = 1;
    for (let x = 0; x <= 16; x++) {
      ctx.beginPath();
      ctx.moveTo(x * cell + 0.5, 0);
      ctx.lineTo(x * cell + 0.5, 16 * cell);
      ctx.stroke();
    }
    for (let y = 0; y <= 16; y++) {
      ctx.beginPath();
      ctx.moveTo(0, y * cell + 0.5);
      ctx.lineTo(16 * cell, y * cell + 0.5);
      ctx.stroke();
    }
    // Center mirror seam
    ctx.strokeStyle = 'rgba(255,215,0,0.5)';
    ctx.beginPath();
    ctx.moveTo(8 * cell + 0.5, 0);
    ctx.lineTo(8 * cell + 0.5, 16 * cell);
    ctx.stroke();
  }

  function wireEditor(canvas, kind) {
    if (!canvas) return;
    let painting = false;
    const paintAt = ev => {
      const rect = canvas.getBoundingClientRect();
      const cell = 18;
      const x = Math.floor((ev.clientX - rect.left) / cell);
      const y = Math.floor((ev.clientY - rect.top) / cell);
      if (x < 0 || x >= 8 || y < 0 || y >= 16) return;
      const id = kind === 'base' ? ui.builder.baseId : ui.builder.wobbleId;
      const ed = kind === 'base' ? ui.editedBase : ui.editedWobble;
      if (!Array.isArray(ed[id]) || ed[id].length !== 128) {
        ed[id] = getPartPixels(kind, id).slice();
      }
      if (ed[id][y * 8 + x] === ui.sbColor) return;
      ed[id][y * 8 + x] = ui.sbColor;
      saveState();
      renderTileGrids();
      renderBuilder();
    };
    canvas.addEventListener('pointerdown', ev => { painting = true; canvas.setPointerCapture(ev.pointerId); paintAt(ev); });
    canvas.addEventListener('pointermove', ev => { if (painting) paintAt(ev); });
    canvas.addEventListener('pointerup', () => { painting = false; });
    canvas.addEventListener('pointercancel', () => { painting = false; });
  }

  function toPyRows(pixels) {
    const out = [];
    for (let r = 0; r < 16; r++) {
      let s = '';
      for (let c = 0; c < 8; c++) s += String(pixels[r * 8 + c]);
      out.push(s);
    }
    return out;
  }

  function renderBuilder() {
    const romBase = getPartPixels('base', 'rom_baseline');
    const romWobble = getPartPixels('wobble', 'rom_wobble');
    const romCfg = { palId: 'pal1_barrel', animMode: 'rom_wobble_4p', dir: ui.builder.dir };
    renderInPlace(document.getElementById('br-og-static'), romCfg, romBase, romWobble);
    renderStream(document.getElementById('br-og-preview'), romCfg, romBase, romWobble);

    const curBase = getPartPixels('base', ui.builder.baseId);
    const curWobble = getPartPixels('wobble', ui.builder.wobbleId);
    const st = renderInPlace(document.getElementById('br-sb-static'), ui.builder, curBase, curWobble);
    renderStream(document.getElementById('br-sb-preview'), ui.builder, curBase, curWobble);

    const palColors = (PALS[ui.builder.palId] || PALS.pal1_barrel).colors;
    drawEditor(document.getElementById('br-sb-editor-base'), curBase, palColors);
    drawEditor(document.getElementById('br-sb-editor-wobble'), curWobble, palColors);

    const sum = document.getElementById('br-active-summary');
    if (sum && st) {
      sum.textContent = `${ui.builder.baseId} + ${ui.builder.wobbleId} | ${st.phaseLabel}`;
    }
  }

  function initControls() {
    document.getElementById('br-zoom')?.addEventListener('change', ev => {
      ui.zoom = Number(ev.target.value) || 8;
      renderBuilder();
    });
    document.getElementById('br-speed')?.addEventListener('change', ev => {
      ui.fps = Number(ev.target.value) || 8;
    });
    document.getElementById('br-play')?.addEventListener('click', ev => {
      ui.playing = !ui.playing;
      ev.target.textContent = ui.playing ? 'Pause' : 'Play';
    });
    document.getElementById('br-step')?.addEventListener('click', () => {
      ui.playing = false;
      const p = document.getElementById('br-play');
      if (p) p.textContent = 'Play';
      ui.tick += 1;
      renderBuilder();
    });
    document.getElementById('br-roll')?.addEventListener('change', ev => {
      ui.rolling = ev.target.checked;
      renderBuilder();
    });
    document.getElementById('br-bounce')?.addEventListener('change', ev => {
      ui.bounce = ev.target.checked;
      renderBuilder();
    });
    document.getElementById('br-shatter')?.addEventListener('change', ev => {
      ui.wallShatter = ev.target.checked;
      renderBuilder();
    });
    document.getElementById('br-grid')?.addEventListener('change', ev => {
      ui.showGrid = ev.target.checked;
      renderBuilder();
    });
    document.getElementById('br-dir-btn')?.addEventListener('click', ev => {
      ui.builder.dir = -ui.builder.dir;
      ev.target.textContent = ui.builder.dir > 0 ? 'Dir: Right →' : 'Dir: ← Left';
      saveState();
      renderBuilder();
    });
    document.getElementById('br-rand-bounce')?.addEventListener('click', () => {
      ui.builder.bounceStyle = 'cobble_random';
      regenerateRandomBounce();
      saveState();
      renderPills();
      renderBuilder();
      showToast('Generated new random bounce curve: [' + randomBounceTbl.join(',') + ']');
    });
    document.getElementById('br-pal-shimmer')?.addEventListener('change', ev => {
      ui.builder.palShimmer = ev.target.checked;
      saveState();
      renderBuilder();
    });

    wireEditor(document.getElementById('br-sb-editor-base'), 'base');
    wireEditor(document.getElementById('br-sb-editor-wobble'), 'wobble');

    document.getElementById('br-sb-reset-parts')?.addEventListener('click', () => {
      delete ui.editedBase[ui.builder.baseId];
      delete ui.editedWobble[ui.builder.wobbleId];
      saveState();
      renderTileGrids();
      renderBuilder();
      showToast('Reset pixel edits for active Baseline & Wobble tiles.');
    });

    document.getElementById('br-sb-copy-spec')?.addEventListener('click', async () => {
      const styleId = ui.builder.bounceStyle || 'rom_4px';
      const bounceCurve = styleId === 'cobble_random'
        ? randomBounceTbl
        : (BOUNCE_STYLES[styleId] || BOUNCE_STYLES.rom_4px).table;
      const spec = {
        ...ui.builder,
        bounce_curve: bounceCurve,
        barrel_rows: toPyRows(getPartPixels('base', ui.builder.baseId)),
        barrel_wobble_rows: toPyRows(getPartPixels('wobble', ui.builder.wobbleId)),
      };
      try {
        await navigator.clipboard.writeText(JSON.stringify(spec, null, 2));
        showToast('Copied barrel spec (JSON + barrel_rows / barrel_wobble_rows) to clipboard.');
      } catch {
        showToast('Clipboard blocked — check console.');
        console.log(spec);
      }
    });
  }

  let rafId = 0;
  let lastTs = 0;
  let acc = 0;
  function loop(ts) {
    if (!ui.isActiveTab) {
      rafId = 0;
      return;
    }
    if (!lastTs) lastTs = ts;
    const dt = Math.min(100, ts - lastTs);
    lastTs = ts;
    if (ui.playing) {
      acc += (dt / 1000) * ui.fps;
      if (acc >= 1) {
        const steps = Math.floor(acc);
        acc -= steps;
        ui.tick += steps;
        renderBuilder();
      }
    }
    rafId = requestAnimationFrame(loop);
  }

  window.addEventListener('barba:tab', ev => {
    const active = ev.detail && ev.detail.tab === 'barrel';
    ui.isActiveTab = active;
    if (active) {
      lastTs = 0;
      renderBuilder();
      if (!rafId) rafId = requestAnimationFrame(loop);
    }
  });

  initControls();
  renderPills();
  renderTileGrids();
  renderBuilderPalette();
  renderBuilder();
})();
