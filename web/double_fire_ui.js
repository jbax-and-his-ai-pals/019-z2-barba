(() => {
  const data = window.DOUBLE_FIRE_DATA;
  if (!data) return;

  const STORAGE_KEY = 'barba_double_fire_lab_v2';
  const NES_PAL = data.nes_palette;
  const BGS = data.backgrounds;
  const PALS = data.palettes;

  const partsA = new Map(data.parts.partA.map(p => [p.id, p]));
  const partsB = new Map(data.parts.partB.map(p => [p.id, p]));

  const ANIM_A_MODES = [
    { id: 'rom_vflip', label: 'ROM V-Flip (4f)' },
    { id: 'vflip_2f', label: '2f V-Flip' },
    { id: 'hv_rotate_4f', label: '4f H/V Rotate' },
    { id: 'steady', label: 'Steady' },
  ];

  const ANIM_MODES = [
    { id: 'rom_current', label: 'ROM Current' },
    { id: 'hv_rotate_4f', label: '4f Rotate' },
    { id: 'orbit_1px', label: '1px Orbit' },
    { id: 'tail_flicker', label: 'Tail Flicker' },
    { id: 'weave_y', label: 'Weave Y' },
    { id: 'flicker_2f', label: '2f Flicker' },
    { id: 'pal_shimmer', label: 'Pal Shimmer' },
    { id: 'steady', label: 'Steady' },
  ];

  function loadState() {
    try {
      const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}');
      return {
        editedA: parsed.editedA && typeof parsed.editedA === 'object' ? parsed.editedA : {},
        editedB: parsed.editedB && typeof parsed.editedB === 'object' ? parsed.editedB : {},
        builder: parsed.builder && typeof parsed.builder === 'object' ? parsed.builder : null,
      };
    } catch {
      return { editedA: {}, editedB: {}, builder: null };
    }
  }

  function saveState() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({
        editedA: ui.editedA,
        editedB: ui.editedB,
        builder: ui.builder,
      }));
    } catch {}
  }

  const saved = loadState();
  const defaultBuilder = {
    partA: 'rom_fireball',
    partB: 'rom_halo',
    palA: 'pal0_fire',
    palB: 'pal0_fire',
    dx: 0,
    dy: 0,
    layerOrder: 'a_front',
    aHFlip: true,
    bHFlip: false,
    animA: 'rom_vflip',
    animMode: 'rom_current',
  };

  const ui = {
    bg: 'palace_brick',
    zoom: 8,
    fps: 8,
    playing: true,
    flying: true,
    stacked: true,
    busyFlicker: false,
    showGrid: false,
    tick: 0,
    sbColor: 3,
    editedA: saved.editedA,
    editedB: saved.editedB,
    builder: Object.assign({}, defaultBuilder, saved.builder || {}),
    isActiveTab: false,
  };

  const rgbCss = idx => {
    const [r, g, b] = NES_PAL[idx & 0x3f];
    return `rgb(${r},${g},${b})`;
  };

  function showToast(msg) {
    const el = document.getElementById('df-toast');
    if (!el) return;
    el.textContent = msg;
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => { el.textContent = ''; }, 2400);
  }

  function getPartPixels(side, id) {
    const map = side === 'A' ? partsA : partsB;
    const ed = side === 'A' ? ui.editedA : ui.editedB;
    if (Array.isArray(ed[id]) && ed[id].length === 128) {
      return ed[id];
    }
    const entry = map.get(id) || map.values().next().value;
    return entry.pixels;
  }

  function drawSceneBackground(ctx, wPx, hPx, scale) {
    const bg = BGS[ui.bg] || BGS.palace_brick;
    ctx.fillStyle = rgbCss(bg.bg_color);
    ctx.fillRect(0, 0, wPx * scale, hPx * scale);

    if (ui.bg === 'solid_black') return;

    if (ui.bg === 'overworld_grass') {
      const groundY = Math.floor(hPx * 0.72);
      ctx.fillStyle = rgbCss(bg.brick_dark);
      ctx.fillRect(0, groundY * scale, wPx * scale, (hPx - groundY) * scale);
      ctx.fillStyle = rgbCss(bg.brick_mid);
      ctx.fillRect(0, groundY * scale, wPx * scale, 2 * scale);
      ctx.fillStyle = rgbCss(bg.brick_hi);
      for (let x = 2; x < wPx; x += 6) {
        ctx.fillRect(x * scale, (groundY + 3) * scale, 2 * scale, 1 * scale);
      }
      return;
    }

    const bw = 16;
    const bh = 8;
    for (let row = 0; row * bh < hPx; row++) {
      const y = row * bh;
      const offset = (row & 1) ? 8 : 0;
      for (let x = -offset; x < wPx; x += bw) {
        ctx.fillStyle = rgbCss(bg.brick_dark);
        ctx.fillRect((x + 1) * scale, (y + 1) * scale, (bw - 2) * scale, (bh - 2) * scale);
        ctx.fillStyle = rgbCss(bg.brick_mid);
        ctx.fillRect((x + 1) * scale, (y + 1) * scale, (bw - 2) * scale, 1 * scale);
        ctx.fillRect((x + 1) * scale, (y + 1) * scale, 1 * scale, (bh - 2) * scale);
        ctx.fillStyle = rgbCss(bg.brick_hi);
        ctx.fillRect((x + 1) * scale, (y + 1) * scale, 2 * scale, 1 * scale);
      }
    }
  }

  function drawSprite8x16(ctx, pixels, ox, oy, scale, colors, hFlip = false, vFlip = false) {
    for (let y = 0; y < 16; y++) {
      const sy = vFlip ? (15 - y) : y;
      const row = sy * 8;
      for (let x = 0; x < 8; x++) {
        const sx = hFlip ? (7 - x) : x;
        const c = pixels[row + sx];
        if (c === 0) continue;
        ctx.fillStyle = rgbCss(colors[c & 3]);
        ctx.fillRect((ox + x) * scale, (oy + y) * scale, scale, scale);
      }
    }
  }

  function drawGrid(ctx, wPx, hPx, scale) {
    if (!ui.showGrid || scale < 3) return;
    ctx.save();
    ctx.strokeStyle = 'rgba(255,255,255,0.12)';
    ctx.lineWidth = 1;
    for (let x = 1; x < wPx; x++) {
      ctx.beginPath();
      ctx.moveTo(x * scale + 0.5, 0);
      ctx.lineTo(x * scale + 0.5, hPx * scale);
      ctx.stroke();
    }
    for (let y = 1; y < hPx; y++) {
      ctx.beginPath();
      ctx.moveTo(0, y * scale + 0.5);
      ctx.lineTo(wPx * scale, y * scale + 0.5);
      ctx.stroke();
    }
    ctx.restore();
  }

  function evalAnim(spec, tick) {
    const t = tick | 0;
    const palA = (PALS[spec.palA] || PALS.pal0_fire).colors;
    let palB = (PALS[spec.palB] || PALS.pal0_fire).colors;
    let aHFlip = Boolean(spec.aHFlip);
    let aVFlip = false;
    let bx = 0;
    let by = 0;
    let bHFlip = Boolean(spec.bHFlip);
    let bVFlip = false;
    let showB = true;

    switch (spec.animA || 'rom_vflip') {
      case 'rom_vflip':
        aVFlip = Boolean((t >> 2) & 1);
        break;
      case 'vflip_2f':
        aVFlip = Boolean((t >> 1) & 1);
        break;
      case 'hv_rotate_4f':
        aHFlip = aHFlip !== Boolean((t >> 2) & 1);
        aVFlip = Boolean((t >> 3) & 1);
        break;
      case 'steady':
      default:
        break;
    }

    switch (spec.animMode) {
      case 'rom_current': {
        const phase = (t >> 1) & 3;
        const orbit = [[-1, 0], [0, -1], [1, 0], [0, 1]][phase];
        bx = orbit[0];
        by = orbit[1];
        bHFlip = bHFlip !== Boolean((t >> 1) & 1);
        bVFlip = Boolean((t >> 2) & 1);
        palB = ((t >> 1) & 1) ? PALS.pal1_ember.colors : PALS.pal0_fire.colors;
        break;
      }
      case 'hv_rotate_4f': {
        bHFlip = bHFlip !== Boolean((t >> 2) & 1);
        bVFlip = Boolean((t >> 3) & 1);
        break;
      }
      case 'orbit_1px': {
        const phase = (t >> 2) & 3;
        const orbit = [[-1, 0], [0, -1], [1, 0], [0, 1]][phase];
        bx = orbit[0];
        by = orbit[1];
        break;
      }
      case 'tail_flicker': {
        by = ((t >> 2) & 1) ? -1 : 0;
        bVFlip = Boolean((t >> 2) & 1);
        break;
      }
      case 'weave_y': {
        by = [0, 1, 2, 1, 0, -1, -2, -1][(t >> 1) & 7];
        break;
      }
      case 'flicker_2f': {
        showB = ((t >> 1) & 1) === 0;
        break;
      }
      case 'pal_shimmer': {
        palB = ((t >> 2) & 1) ? PALS.pal0_fire.colors : palB;
        break;
      }
      case 'steady':
      default:
        break;
    }

    if (ui.busyFlicker && (t & 1)) {
      showB = false;
    }

    return { palA, palB, aHFlip, aVFlip, bx, by, bHFlip, bVFlip, showB };
  }

  function renderCompositeScene(canvas, spec, tick, pxA, pxB, stationary = false) {
    const scale = ui.zoom;
    const availW = (canvas.parentElement && canvas.parentElement.clientWidth > 100)
      ? canvas.parentElement.clientWidth
      : 960;
    const wPx = stationary ? 24 : Math.max(48, Math.floor(availW / scale));
    const hPx = ui.stacked ? 40 : 28;
    const cw = wPx * scale;
    const ch = hPx * scale;
    if (canvas.width !== cw || canvas.height !== ch) {
      canvas.width = cw;
      canvas.height = ch;
    }
    const ctx = canvas.getContext('2d');
    ctx.imageSmoothingEnabled = false;
    drawSceneBackground(ctx, wPx, hPx, scale);

    const anim = evalAnim(spec, tick);

    const drawOne = (ox, oy) => {
      const bx = ox + (spec.dx || 0) + anim.bx;
      const by = oy + (spec.dy || 0) + anim.by;
      if (spec.layerOrder === 'b_front') {
        drawSprite8x16(ctx, pxA, ox, oy, scale, anim.palA, anim.aHFlip, anim.aVFlip);
        if (anim.showB) drawSprite8x16(ctx, pxB, bx, by, scale, anim.palB, anim.bHFlip, anim.bVFlip);
      } else {
        if (anim.showB) drawSprite8x16(ctx, pxB, bx, by, scale, anim.palB, anim.bHFlip, anim.bVFlip);
        drawSprite8x16(ctx, pxA, ox, oy, scale, anim.palA, anim.aHFlip, anim.aVFlip);
      }
    };

    if (!stationary && ui.flying) {
      const spacing = 36;
      const shift = (tick * 1.5) % spacing;
      for (let base = -16 + shift; base < wPx + 8; base += spacing) {
        const x = Math.round(base);
        if (ui.stacked) {
          drawOne(x, 4);
          drawOne(x - 3, 20);
        } else {
          drawOne(x, 6);
        }
      }
    } else {
      const cx = Math.floor((wPx - 8) / 2);
      if (ui.stacked) {
        drawOne(cx, 4);
        drawOne(cx - 1, 20);
      } else {
        drawOne(cx, 6);
      }
    }

    drawGrid(ctx, wPx, hPx, scale);
  }

  function renderTileGrids() {
    const buildGrid = (containerId, side, list, activeId, palKey) => {
      const el = document.getElementById(containerId);
      if (!el) return;
      el.innerHTML = '';
      const pal = (PALS[palKey] || PALS.pal0_fire).colors;
      for (const item of list) {
        const btn = document.createElement('button');
        btn.type = 'button';
        const isActive = item.id === activeId;
        btn.className = isActive ? 'active' : '';
        btn.title = item.note || item.name;
        btn.style.cssText = 'display:flex;flex-direction:column;align-items:center;gap:4px;padding:6px 8px;min-width:74px;';

        const cv = document.createElement('canvas');
        cv.width = 32;
        cv.height = 64;
        cv.style.cssText = 'image-rendering:pixelated;background:#0b0d13;border-radius:4px;border:1px solid rgba(255,255,255,0.08);';
        const ctx = cv.getContext('2d');
        ctx.imageSmoothingEnabled = false;
        drawSprite8x16(ctx, getPartPixels(side, item.id), 0, 0, 4, pal, false, false);

        const lbl = document.createElement('span');
        lbl.style.cssText = 'font-size:0.70rem;line-height:1.15;text-align:center;max-width:72px;';
        lbl.textContent = item.name.replace(/\s*\([^)]*\)/g, '');

        btn.appendChild(cv);
        btn.appendChild(lbl);
        btn.onclick = () => {
          if (side === 'A') ui.builder.partA = item.id;
          else ui.builder.partB = item.id;
          saveState();
          renderTileGrids();
          renderBuilder();
        };
        el.appendChild(btn);
      }
    };

    buildGrid('df-grid-a', 'A', data.parts.partA, ui.builder.partA, ui.builder.palA);
    buildGrid('df-grid-b', 'B', data.parts.partB, ui.builder.partB, ui.builder.palB);
  }

  function renderPills() {
    // Scene BG pills
    const bgEl = document.getElementById('df-bg-pills');
    if (bgEl) {
      bgEl.innerHTML = '';
      for (const [id, bg] of Object.entries(BGS)) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = ui.bg === id ? 'active' : '';
        btn.style.padding = '5px 10px';
        btn.style.fontSize = '0.8rem';
        btn.textContent = bg.label.replace(/\s*\([^)]*\)/g, '');
        btn.onclick = () => {
          ui.bg = id;
          renderPills();
          renderBuilder();
        };
        bgEl.appendChild(btn);
      }
    }

    // Palette swatch pills for A and B
    const buildPalPills = (elId, key) => {
      const el = document.getElementById(elId);
      if (!el) return;
      el.innerHTML = '';
      for (const [id, pal] of Object.entries(PALS)) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = ui.builder[key] === id ? 'active' : '';
        btn.style.cssText = 'display:inline-flex;align-items:center;gap:4px;padding:4px 8px;font-size:0.76rem;';
        btn.title = pal.label;
        const dots = [1, 2, 3].map(i =>
          `<span style="display:inline-block;width:10px;height:10px;border-radius:2px;background:${rgbCss(pal.colors[i])};border:1px solid rgba(255,255,255,0.2);"></span>`
        ).join('');
        const shortName = pal.label.split(':')[1]?.split('(')[0]?.trim() || id;
        btn.innerHTML = `${dots}<span>${shortName}</span>`;
        btn.onclick = () => {
          ui.builder[key] = id;
          saveState();
          renderPills();
          renderTileGrids();
          renderBuilderPalette();
          renderBuilder();
        };
        el.appendChild(btn);
      }
    };
    buildPalPills('df-pala-pills', 'palA');
    buildPalPills('df-palb-pills', 'palB');

    // Layer order pills
    const orderEl = document.getElementById('df-order-pills');
    if (orderEl) {
      orderEl.innerHTML = '';
      for (const [id, label] of [['a_front', 'A in Front'], ['b_front', 'B in Front']]) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = ui.builder.layerOrder === id ? 'active' : '';
        btn.style.cssText = 'padding:4px 10px;font-size:0.78rem;';
        btn.textContent = label;
        btn.onclick = () => {
          ui.builder.layerOrder = id;
          saveState();
          renderPills();
          renderBuilder();
        };
        orderEl.appendChild(btn);
      }
    }

    // Animation mode pills (Part A)
    const animAEl = document.getElementById('df-anima-pills');
    if (animAEl) {
      animAEl.innerHTML = '';
      for (const m of ANIM_A_MODES) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = (ui.builder.animA || 'rom_vflip') === m.id ? 'active' : '';
        btn.style.cssText = 'padding:4px 10px;font-size:0.78rem;';
        btn.textContent = m.label;
        btn.onclick = () => {
          ui.builder.animA = m.id;
          saveState();
          renderPills();
          renderBuilder();
        };
        animAEl.appendChild(btn);
      }
    }

    // Animation mode pills (Part B)
    const animEl = document.getElementById('df-anim-pills');
    if (animEl) {
      animEl.innerHTML = '';
      for (const m of ANIM_MODES) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = ui.builder.animMode === m.id ? 'active' : '';
        btn.style.cssText = 'padding:4px 10px;font-size:0.78rem;';
        btn.textContent = m.label;
        btn.onclick = () => {
          ui.builder.animMode = m.id;
          saveState();
          renderPills();
          renderBuilder();
        };
        animEl.appendChild(btn);
      }
    }

    const dxEl = document.getElementById('df-dx-val');
    const dyEl = document.getElementById('df-dy-val');
    if (dxEl) dxEl.textContent = String(ui.builder.dx);
    if (dyEl) dyEl.textContent = String(ui.builder.dy);
    document.getElementById('df-flip-a')?.classList.toggle('active', Boolean(ui.builder.aHFlip));
    document.getElementById('df-flip-b')?.classList.toggle('active', Boolean(ui.builder.bHFlip));
  }

  function renderEditorCanvas(canvasId, side, partId, palKey) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    const scale = 16;
    const cw = 8 * scale;
    const ch = 16 * scale;
    if (canvas.width !== cw || canvas.height !== ch) {
      canvas.width = cw;
      canvas.height = ch;
    }
    const ctx = canvas.getContext('2d');
    ctx.imageSmoothingEnabled = false;
    const px = getPartPixels(side, partId);
    const pal = (PALS[palKey] || PALS.pal0_fire).colors;

    for (let y = 0; y < 16; y++) {
      for (let x = 0; x < 8; x++) {
        const c = px[y * 8 + x];
        ctx.fillStyle = c === 0 ? (((x + y) & 1) ? '#151923' : '#1b202d') : rgbCss(pal[c & 3]);
        ctx.fillRect(x * scale, y * scale, scale, scale);
      }
    }

    ctx.strokeStyle = 'rgba(255,255,255,0.14)';
    ctx.lineWidth = 1;
    for (let x = 1; x < 8; x++) {
      ctx.beginPath();
      ctx.moveTo(x * scale + 0.5, 0);
      ctx.lineTo(x * scale + 0.5, ch);
      ctx.stroke();
    }
    for (let y = 1; y < 16; y++) {
      ctx.beginPath();
      ctx.moveTo(0, y * scale + 0.5);
      ctx.lineTo(cw, y * scale + 0.5);
      ctx.stroke();
    }
  }

  function renderBuilderPalette() {
    const el = document.getElementById('df-sb-palette');
    if (!el) return;
    const pal = (PALS[ui.builder.palA] || PALS.pal0_fire).colors;
    el.innerHTML = '<span style="font-size:0.82rem;color:var(--muted);">Paint Brush:</span>';
    const labels = ['0: Clear', '1: Outer', '2: Mid', '3: Core'];
    for (let i = 0; i < 4; i++) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = ui.sbColor === i ? 'active' : '';
      btn.style.cssText = 'padding:4px 9px;font-size:0.78rem;';
      const swatch = i === 0
        ? '<span style="display:inline-block;width:10px;height:10px;border:1px solid #666;background:repeating-conic-gradient(#222 0% 25%, #444 0% 50%) 50% / 6px 6px;vertical-align:middle;margin-right:5px;"></span>'
        : `<span style="display:inline-block;width:10px;height:10px;border:1px solid #666;background:${rgbCss(pal[i])};vertical-align:middle;margin-right:5px;"></span>`;
      btn.innerHTML = swatch + labels[i];
      btn.onclick = () => {
        ui.sbColor = i;
        renderBuilderPalette();
      };
      el.appendChild(btn);
    }
  }

  function attachEditorPaint(canvasId, side) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    let painting = false;
    const paintAt = ev => {
      const rect = canvas.getBoundingClientRect();
      const x = Math.floor(((ev.clientX - rect.left) / rect.width) * 8);
      const y = Math.floor(((ev.clientY - rect.top) / rect.height) * 16);
      if (x < 0 || x >= 8 || y < 0 || y >= 16) return;
      const partId = side === 'A' ? ui.builder.partA : ui.builder.partB;
      const ed = side === 'A' ? ui.editedA : ui.editedB;
      if (!Array.isArray(ed[partId])) {
        ed[partId] = getPartPixels(side, partId).slice();
      }
      ed[partId][y * 8 + x] = ui.sbColor;
      saveState();
      renderTileGrids();
      renderBuilder();
    };
    canvas.addEventListener('pointerdown', ev => {
      painting = true;
      canvas.setPointerCapture(ev.pointerId);
      paintAt(ev);
    });
    canvas.addEventListener('pointermove', ev => { if (painting) paintAt(ev); });
    canvas.addEventListener('pointerup', () => { painting = false; });
    canvas.addEventListener('pointercancel', () => { painting = false; });
  }

  function renderBuilder() {
    renderEditorCanvas('df-sb-editor-a', 'A', ui.builder.partA, ui.builder.palA);
    renderEditorCanvas('df-sb-editor-b', 'B', ui.builder.partB, ui.builder.palB);
    const pxA = getPartPixels('A', ui.builder.partA);
    const pxB = getPartPixels('B', ui.builder.partB);
    const staticCv = document.getElementById('df-sb-static');
    if (staticCv) renderCompositeScene(staticCv, ui.builder, ui.tick, pxA, pxB, true);
    const preview = document.getElementById('df-sb-preview');
    if (preview) renderCompositeScene(preview, ui.builder, ui.tick, pxA, pxB, false);

    const ogSpec = {
      partA: 'rom_fireball',
      partB: 'blank',
      palA: 'pal0_fire',
      palB: 'pal0_fire',
      dx: 0,
      dy: 0,
      layerOrder: 'a_front',
      aHFlip: true,
      bHFlip: false,
      animA: 'rom_vflip',
      animMode: 'steady',
    };
    const ogPxA = (partsA.get('rom_fireball') || {}).pixels || pxA;
    const ogPxB = (partsB.get('blank') || {}).pixels || pxB;
    const ogStaticCv = document.getElementById('df-og-static');
    if (ogStaticCv) renderCompositeScene(ogStaticCv, ogSpec, ui.tick, ogPxA, ogPxB, true);
    const ogPreview = document.getElementById('df-og-preview');
    if (ogPreview) renderCompositeScene(ogPreview, ogSpec, ui.tick, ogPxA, ogPxB, false);
    const sum = document.getElementById('df-active-summary');
    if (sum) {
      const aName = (partsA.get(ui.builder.partA) || {}).name || ui.builder.partA;
      const bName = (partsB.get(ui.builder.partB) || {}).name || ui.builder.partB;
      sum.textContent = `A: ${aName} | B: ${bName} (dx=${ui.builder.dx}, dy=${ui.builder.dy})`;
    }
  }

  function toAsciiRows(pixels) {
    const ch = '.123';
    const rows = [];
    for (let y = 0; y < 16; y++) {
      let s = '';
      for (let x = 0; x < 8; x++) s += ch[pixels[y * 8 + x] & 3];
      rows.push(s);
    }
    return rows;
  }

  function initControls() {
    const zoomEl = document.getElementById('df-zoom');
    const speedEl = document.getElementById('df-speed');
    if (zoomEl) ui.zoom = Number(zoomEl.value) || 8;
    if (speedEl) ui.fps = Number(speedEl.value) || 8;
    zoomEl?.addEventListener('change', e => { ui.zoom = Number(e.target.value) || 8; renderBuilder(); });
    speedEl?.addEventListener('change', e => { ui.fps = Number(e.target.value) || 8; });
    document.getElementById('df-fly')?.addEventListener('change', e => { ui.flying = e.target.checked; renderBuilder(); });
    document.getElementById('df-stacked')?.addEventListener('change', e => { ui.stacked = e.target.checked; renderBuilder(); });
    document.getElementById('df-busy-flicker')?.addEventListener('change', e => { ui.busyFlicker = e.target.checked; renderBuilder(); });
    document.getElementById('df-grid')?.addEventListener('change', e => { ui.showGrid = e.target.checked; renderBuilder(); });

    const playBtn = document.getElementById('df-play');
    playBtn?.addEventListener('click', () => {
      ui.playing = !ui.playing;
      playBtn.textContent = ui.playing ? 'Pause' : 'Play';
      playBtn.classList.toggle('primary', ui.playing);
    });
    document.getElementById('df-step')?.addEventListener('click', () => {
      ui.playing = false;
      if (playBtn) {
        playBtn.textContent = 'Play';
        playBtn.classList.remove('primary');
      }
      ui.tick += 1;
      renderBuilder();
    });

    const clamp = v => Math.max(-8, Math.min(8, v));
    document.getElementById('df-dx-dec')?.addEventListener('click', () => { ui.builder.dx = clamp(ui.builder.dx - 1); saveState(); renderPills(); renderBuilder(); });
    document.getElementById('df-dx-inc')?.addEventListener('click', () => { ui.builder.dx = clamp(ui.builder.dx + 1); saveState(); renderPills(); renderBuilder(); });
    document.getElementById('df-dy-dec')?.addEventListener('click', () => { ui.builder.dy = clamp(ui.builder.dy - 1); saveState(); renderPills(); renderBuilder(); });
    document.getElementById('df-dy-inc')?.addEventListener('click', () => { ui.builder.dy = clamp(ui.builder.dy + 1); saveState(); renderPills(); renderBuilder(); });
    document.getElementById('df-offset-zero')?.addEventListener('click', () => { ui.builder.dx = 0; ui.builder.dy = 0; saveState(); renderPills(); renderBuilder(); });
    document.getElementById('df-flip-a')?.addEventListener('click', () => { ui.builder.aHFlip = !ui.builder.aHFlip; saveState(); renderPills(); renderBuilder(); });
    document.getElementById('df-flip-b')?.addEventListener('click', () => { ui.builder.bHFlip = !ui.builder.bHFlip; saveState(); renderPills(); renderBuilder(); });

    attachEditorPaint('df-sb-editor-a', 'A');
    attachEditorPaint('df-sb-editor-b', 'B');

    document.getElementById('df-sb-reset-parts')?.addEventListener('click', () => {
      delete ui.editedA[ui.builder.partA];
      delete ui.editedB[ui.builder.partB];
      saveState();
      renderTileGrids();
      renderBuilder();
      showToast('Reset pixel edits for active Part A & Part B.');
    });

    document.getElementById('df-sb-copy-spec')?.addEventListener('click', async () => {
      const spec = {
        ...ui.builder,
        partA_ascii: toAsciiRows(getPartPixels('A', ui.builder.partA)),
        partB_ascii: toAsciiRows(getPartPixels('B', ui.builder.partB)),
      };
      try {
        await navigator.clipboard.writeText(JSON.stringify(spec, null, 2));
        showToast('Copied 2-part spec (JSON + 8x16 ASCII) to clipboard.');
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
    const active = ev.detail && ev.detail.tab === 'doublefire';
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
