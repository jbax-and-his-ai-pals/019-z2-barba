(() => {
  const data = window.TOWN_SMOKE_DATA;
  if (!data || !window.NesPpu) return;

  const STORAGE_KEY = 'barba_town_smoke_lab_v1';
  const NES_PAL = data.nes_palette;
  const SCENES = {};
  const SCENE_META = {};
  for (const [id, raw] of Object.entries(data.scenes || {})) {
    SCENES[id] = window.NesPpu.decodeScene(raw);
    SCENES[id].chimneys = Array.isArray(raw.chimneys) ? raw.chimneys : [];
    SCENE_META[id] = {
      label: raw.label || id,
      windDir: raw.wind_dir || 1,
    };
  }

  const sets = data.sets || [];
  const setMap = new Map(sets.map(s => [s.id, s]));
  const speedMap = new Map((data.rise_speeds || []).map(s => [s.id, s]));
  const driftMap = new Map((data.drift_profiles || []).map(d => [d.id, d]));
  const presetMap = new Map((data.presets || []).map(p => [p.id, p]));
  const PHASE_OFFS = [0, 11, 22, 5];

  const defaultCfg = Object.assign({}, (presetMap.get('cloud_breeze') || data.presets[0]).cfg);
  const romBaselineCfg = Object.assign({}, (presetMap.get('rom_baseline') || data.presets[data.presets.length - 1]).cfg);

  function loadState() {
    try {
      const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}');
      return {
        sceneId: SCENES[parsed.sceneId] ? parsed.sceneId : (Object.keys(SCENES)[0] || 'smoke_darunia_west'),
        skyOverride: ['authentic', 'west_blue', 'night', 'black'].includes(parsed.skyOverride) ? parsed.skyOverride : 'authentic',
        edited: parsed.edited && typeof parsed.edited === 'object' ? parsed.edited : {},
        cfg: parsed.cfg && typeof parsed.cfg === 'object' ? parsed.cfg : null,
      };
    } catch {
      return {
        sceneId: Object.keys(SCENES)[0] || 'smoke_darunia_west',
        skyOverride: 'authentic',
        edited: {},
        cfg: null,
      };
    }
  }

  const saved = loadState();
  const ui = {
    sceneId: saved.sceneId,
    skyOverride: saved.skyOverride,
    zoom: 2,
    fps: 60,
    playing: true,
    showGrid: false,
    tick: 0,
    sbColor: 3,
    isActiveTab: false,
    edited: saved.edited,
    cfg: Object.assign({}, defaultCfg, saved.cfg || {}),
  };
  if (!Array.isArray(ui.cfg.stageIds) || ui.cfg.stageIds.length !== 3) {
    ui.cfg.stageIds = [ui.cfg.setId || 'cloud_soft', ui.cfg.setId || 'cloud_soft', ui.cfg.setId || 'cloud_soft'];
  }

  function saveState() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({
        sceneId: ui.sceneId,
        skyOverride: ui.skyOverride,
        edited: ui.edited,
        cfg: ui.cfg,
      }));
    } catch {}
  }

  const rgbCss = idx => {
    const [r, g, b] = NES_PAL[idx & 0x3F];
    return `rgb(${r},${g},${b})`;
  };

  const hex2 = v => '$' + (v & 0x3F).toString(16).toUpperCase().padStart(2, '0');

  function showToast(msg) {
    const el = document.getElementById('ts-toast');
    if (!el) return;
    el.textContent = msg;
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => { el.textContent = ''; }, 2400);
  }

  function editKey(stageIdx, setId) {
    return `${stageIdx}:${setId}`;
  }

  function getStagePixels(stageIdx, setId) {
    const key = editKey(stageIdx, setId);
    if (Array.isArray(ui.edited[key]) && ui.edited[key].length === 128) {
      return ui.edited[key];
    }
    const s = setMap.get(setId) || sets[0];
    return (s && s.stages && s.stages[stageIdx]) ? s.stages[stageIdx] : new Array(128).fill(0);
  }

  function sceneSpritePal(palSlot) {
    const sc = SCENES[ui.sceneId];
    if (!sc || !sc.palette) return [0x0F, 0x0F, 0x27, 0x30];
    const base = 16 + (palSlot & 3) * 4;
    return [sc.palette[0], sc.palette[base + 1], sc.palette[base + 2], sc.palette[base + 3]];
  }

  function effectivePaletteOverride(sc) {
    if (!sc || !sc.palette || ui.skyOverride === 'authentic') return null;
    const skyMap = { west_blue: 0x22, night: 0x02, black: 0x0F };
    const sky = skyMap[ui.skyOverride];
    if (sky === undefined) return null;
    const pal = sc.palette.slice();
    pal[0] = sky;
    pal[4] = sky;
    pal[8] = sky;
    pal[12] = sky;
    return pal;
  }

  function emitCandidateSmokeOam(oam, sc, fr, cfg, windDir) {
    const chimneys = sc.chimneys || [];
    const spd = speedMap.get(cfg.riseSpeedId) || speedMap.get('1_2');
    const drift = driftMap.get(cfg.driftId) || driftMap.get('rom_right');
    const climb = Math.max(16, cfg.climbPx | 0);
    const puffsPer = Math.max(1, Math.min(4, cfg.puffsPerChimney | 0));
    const speedPxF = spd.num / spd.den;
    const cycleLen = Math.max(16, Math.round(climb / speedPxF));
    const s1Cut = Math.max(0.1, Math.min(0.85, (cfg.stage1Pct | 0) / 100));
    const s2Cut = Math.max(s1Cut + 0.05, Math.min(0.95, (cfg.stage2Pct | 0) / 100));
    const dirMult = drift.fixedRight ? 1 : (windDir >= 0 ? 1 : -1);
    const prio = cfg.behindBg ? 0x20 : 0x00;
    const pal = (cfg.palSlot | 0) & 3;
    const fadeOut = cfg.fadeOutFlicker | 0;
    const fadeIn = cfg.fadeInFlicker | 0;

    let visibleCount = 0;
    for (let ci = 0; ci < chimneys.length; ci++) {
      const ch = chimneys[ci];
      const scrX = ch.x - fr.cam_x;
      if (scrX < -8 || scrX >= 256) continue;
      visibleCount++;

      for (let pi = 0; pi < puffsPer; pi++) {
        const baseOff = Math.round((PHASE_OFFS[ci & 3] / 32) * cycleLen);
        const puffOff = Math.round((pi / puffsPer) * cycleLen);
        const age = (ui.tick + baseOff + puffOff) % cycleLen;

        if (fadeIn > 0 && age < fadeIn && (age & 1)) continue;
        const rem = cycleLen - age;
        if (fadeOut > 0 && rem <= fadeOut && (rem & 1)) continue;

        const distPx = age * speedPxF;
        const puffY = (ch.y + (cfg.spawnYOff | 0)) - Math.floor(distPx);
        if (puffY < 0x24 || puffY >= 0xEF) continue;

        const frac = distPx / climb;
        const step = Math.min(7, Math.floor(frac * 8));
        const puffX = scrX + (cfg.spawnXOff | 0) + (drift.steps[step] || 0) * dirMult;
        if (puffX < 0 || puffX >= 256) continue;

        let stageIdx = 0;
        if (frac >= s2Cut) stageIdx = 2;
        else if (frac >= s1Cut) stageIdx = 1;

        let hflip = 0;
        if (cfg.hflipMode === 'alt_puff' && (pi & 1)) hflip = 0x40;
        else if (cfg.hflipMode === 'stage1_flip' && stageIdx === 1) hflip = 0x40;

        const pixels8x16 = getStagePixels(stageIdx, cfg.stageIds[stageIdx]);
        oam.push({
          y: puffY,
          x: puffX & 0xFF,
          attr: pal | prio | hflip,
          pixels8x16,
        });
      }
    }
    return visibleCount;
  }

  function drawAll() {
    const romC = document.getElementById('ts-rom-preview');
    const candC = document.getElementById('ts-cand-preview');
    const sc = SCENES[ui.sceneId];
    if (!romC || !candC || !sc) return;

    const clipName = sc.clips.smoke_idle ? 'smoke_idle' : Object.keys(sc.clips)[0];
    const clip = sc.clips[clipName];
    const fIdx = ui.tick % clip.frames.length;
    const fr = clip.frames[fIdx];
    const meta = SCENE_META[ui.sceneId] || { windDir: 1 };
    const palOv = effectivePaletteOverride(sc);

    window.NesPpu.renderFrame(romC, sc, {
      clipName,
      frameIdx: fIdx,
      paletteOverride: palOv,
      scale: ui.zoom,
      showGrid: ui.showGrid,
    });

    const oam = fr.oam.filter(s => s[4] !== 2);
    const visibleChimneys = emitCandidateSmokeOam(oam, sc, fr, ui.cfg, meta.windDir);
    window.NesPpu.renderFrame(candC, sc, {
      clipName,
      frameIdx: fIdx,
      oam,
      paletteOverride: palOv,
      scale: ui.zoom,
      showGrid: ui.showGrid,
    });

    renderTelemetry(visibleChimneys);
  }

  function renderTelemetry(visibleChimneys) {
    const el = document.getElementById('ts-active-summary');
    if (!el) return;
    const cfg = ui.cfg;
    const spd = speedMap.get(cfg.riseSpeedId) || speedMap.get('1_2');
    const pxPerSec = (spd.num / spd.den) * 60;
    const palColors = sceneSpritePal(cfg.palSlot);
    const maxOam = visibleChimneys * (cfg.puffsPerChimney | 0);
    el.textContent =
      `Chimneys: ${visibleChimneys} visible · ${cfg.puffsPerChimney}/chimney (max ${maxOam} OAM) · ` +
      `Rise: ${pxPerSec.toFixed(0)} px/s · Climb: ${cfg.climbPx}px · ` +
      `Stages: <${cfg.stage1Pct}% / <${cfg.stage2Pct}% · ` +
      `Pal ${cfg.palSlot}: ${palColors.slice(1).map(hex2).join('/')}`;
  }

  function draw8x16(ctx, pixels, colors, scale) {
    for (let y = 0; y < 16; y++) {
      const row = y * 8;
      for (let x = 0; x < 8; x++) {
        const c = pixels[row + x] & 3;
        if (c === 0) continue;
        ctx.fillStyle = rgbCss(colors[c]);
        ctx.fillRect(x * scale, y * scale, scale, scale);
      }
    }
  }

  function renderThumb(canvas, pixels, colors) {
    const scale = 3;
    canvas.width = 8 * scale;
    canvas.height = 16 * scale;
    const ctx = canvas.getContext('2d');
    ctx.imageSmoothingEnabled = false;
    ctx.fillStyle = rgbCss(colors[0]);
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    draw8x16(ctx, pixels, colors, scale);
  }

  function renderPills() {
    const sceneWrap = document.getElementById('ts-scene-pills');
    if (sceneWrap) {
      sceneWrap.innerHTML = '';
      for (const [id, meta] of Object.entries(SCENE_META)) {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'filter-btn' + (ui.sceneId === id ? ' active' : '');
        b.textContent = meta.label;
        b.onclick = () => {
          ui.sceneId = id;
          saveState();
          renderAllControls();
        };
        sceneWrap.appendChild(b);
      }
    }

    const presetWrap = document.getElementById('ts-preset-pills');
    if (presetWrap) {
      presetWrap.innerHTML = '';
      for (const p of (data.presets || [])) {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'filter-btn';
        b.title = p.note;
        b.textContent = p.name;
        b.onclick = () => {
          ui.cfg = Object.assign({}, p.cfg, { stageIds: p.cfg.stageIds.slice() });
          saveState();
          renderAllControls();
          showToast(`Applied preset: ${p.name}`);
        };
        presetWrap.appendChild(b);
      }
    }

    const setWrap = document.getElementById('ts-set-pills');
    if (setWrap) {
      setWrap.innerHTML = '';
      for (const s of sets) {
        const active = ui.cfg.stageIds.every(id => id === s.id);
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'filter-btn' + (active ? ' active' : '');
        b.title = s.note;
        b.textContent = s.name;
        b.onclick = () => {
          ui.cfg.setId = s.id;
          ui.cfg.stageIds = [s.id, s.id, s.id];
          saveState();
          renderAllControls();
        };
        setWrap.appendChild(b);
      }
    }
  }

  function renderStageGrids() {
    const colors = sceneSpritePal(ui.cfg.palSlot);
    for (let stageIdx = 0; stageIdx < 3; stageIdx++) {
      const wrap = document.getElementById(`ts-grid-s${stageIdx}`);
      if (!wrap) continue;
      wrap.innerHTML = '';
      for (const s of sets) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'choice-tile' + (ui.cfg.stageIds[stageIdx] === s.id ? ' is-selected' : '');
        btn.title = s.note;
        btn.style.cssText = 'padding:5px 7px;min-width:74px;';
        const c = document.createElement('canvas');
        renderThumb(c, getStagePixels(stageIdx, s.id), colors);
        const lbl = document.createElement('span');
        lbl.className = 'choice-label';
        lbl.textContent = s.name.split(' ')[0];
        btn.appendChild(c);
        btn.appendChild(lbl);
        btn.onclick = () => {
          ui.cfg.stageIds[stageIdx] = s.id;
          saveState();
          renderAllControls();
        };
        wrap.appendChild(btn);
      }
    }
  }

  function makeSelectParam(label, value, options, onChange) {
    const wrap = document.createElement('div');
    wrap.style.cssText = 'display:flex;flex-direction:column;gap:4px;';
    const lbl = document.createElement('label');
    lbl.style.cssText = 'font-size:0.75rem;color:var(--muted);';
    lbl.textContent = label;
    const sel = document.createElement('select');
    for (const o of options) {
      const opt = document.createElement('option');
      opt.value = String(o.id);
      opt.textContent = o.label;
      if (String(o.id) === String(value)) opt.selected = true;
      sel.appendChild(opt);
    }
    sel.onchange = () => onChange(sel.value);
    wrap.appendChild(lbl);
    wrap.appendChild(sel);
    return wrap;
  }

  function makeRangeParam(label, value, min, max, step, unit, onChange) {
    const wrap = document.createElement('div');
    wrap.style.cssText = 'display:flex;flex-direction:column;gap:4px;';
    const head = document.createElement('div');
    head.style.cssText = 'display:flex;justify-content:space-between;font-size:0.75rem;';
    const lbl = document.createElement('span');
    lbl.style.color = 'var(--muted)';
    lbl.textContent = label;
    const valEl = document.createElement('span');
    valEl.className = 'mono';
    valEl.style.color = 'var(--gold)';
    valEl.textContent = `${value}${unit}`;
    head.appendChild(lbl);
    head.appendChild(valEl);
    const inp = document.createElement('input');
    inp.type = 'range';
    inp.min = String(min);
    inp.max = String(max);
    inp.step = String(step);
    inp.value = String(value);
    inp.oninput = () => {
      const n = Number(inp.value);
      valEl.textContent = `${n}${unit}`;
      onChange(n);
    };
    wrap.appendChild(head);
    wrap.appendChild(inp);
    return wrap;
  }

  function renderParamsPanel() {
    const panel = document.getElementById('ts-params');
    if (!panel) return;
    panel.innerHTML = '';
    const cfg = ui.cfg;

    const palOpts = [0, 1, 2, 3].map(slot => {
      const cols = sceneSpritePal(slot).slice(1).map(hex2).join('/');
      const tag = slot === 1 ? ' (Clouds)' : (slot === 0 ? ' (Barba)' : '');
      return { id: String(slot), label: `Pal ${slot}${tag}: ${cols}` };
    });

    panel.appendChild(makeSelectParam('Hardware Sprite Pal', String(cfg.palSlot), palOpts, v => {
      cfg.palSlot = Number(v);
      saveState();
      renderStageGrids();
      renderEditorPalette();
      renderEditors();
      drawAll();
    }));

    panel.appendChild(makeRangeParam('Puffs / Chimney', cfg.puffsPerChimney, 1, 4, 1, '', v => {
      cfg.puffsPerChimney = v;
      saveState();
      drawAll();
    }));

    panel.appendChild(makeSelectParam('Rise Speed', cfg.riseSpeedId, data.rise_speeds, v => {
      cfg.riseSpeedId = v;
      saveState();
      drawAll();
    }));

    panel.appendChild(makeRangeParam('Climb Height', cfg.climbPx, 20, 64, 2, 'px', v => {
      cfg.climbPx = v;
      saveState();
      drawAll();
    }));

    panel.appendChild(makeSelectParam('Drift / Sway', cfg.driftId, data.drift_profiles, v => {
      cfg.driftId = v;
      saveState();
      drawAll();
    }));

    panel.appendChild(makeRangeParam('Stage 0 -> 1', cfg.stage1Pct, 15, 50, 1, '%', v => {
      cfg.stage1Pct = v;
      if (cfg.stage2Pct <= v + 5) cfg.stage2Pct = Math.min(85, v + 5);
      saveState();
      drawAll();
    }));

    panel.appendChild(makeRangeParam('Stage 1 -> 2', cfg.stage2Pct, 45, 85, 1, '%', v => {
      cfg.stage2Pct = Math.max(cfg.stage1Pct + 5, v);
      saveState();
      drawAll();
    }));

    panel.appendChild(makeRangeParam('Spawn X Off', cfg.spawnXOff, -6, 6, 1, 'px', v => {
      cfg.spawnXOff = v;
      saveState();
      drawAll();
    }));

    panel.appendChild(makeRangeParam('Spawn Y Off', cfg.spawnYOff, -8, 8, 1, 'px', v => {
      cfg.spawnYOff = v;
      saveState();
      drawAll();
    }));

    panel.appendChild(makeRangeParam('Fade-Out Flicker', cfg.fadeOutFlicker, 0, 12, 1, 'f', v => {
      cfg.fadeOutFlicker = v;
      saveState();
      drawAll();
    }));

    panel.appendChild(makeRangeParam('Fade-In Flicker', cfg.fadeInFlicker, 0, 8, 1, 'f', v => {
      cfg.fadeInFlicker = v;
      saveState();
      drawAll();
    }));

    panel.appendChild(makeSelectParam('H-Flip Variation', cfg.hflipMode, [
      { id: 'off', label: 'Off (Uniform)' },
      { id: 'alt_puff', label: 'Alternate Per Puff' },
      { id: 'stage1_flip', label: 'Flip Mid Stage' },
    ], v => {
      cfg.hflipMode = v;
      saveState();
      drawAll();
    }));

    panel.appendChild(makeSelectParam('OAM Priority', cfg.behindBg ? 'behind' : 'front', [
      { id: 'behind', label: 'Behind BG ($20)' },
      { id: 'front', label: 'In Front of BG' },
    ], v => {
      cfg.behindBg = (v === 'behind');
      saveState();
      drawAll();
    }));
  }

  function renderEditorPalette() {
    const wrap = document.getElementById('ts-editor-palette');
    if (!wrap) return;
    const colors = sceneSpritePal(ui.cfg.palSlot);
    wrap.innerHTML = '<span style="font-size:0.8rem;color:var(--muted);">Paint Color:</span>';
    for (let c = 0; c < 4; c++) {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'filter-btn' + (ui.sbColor === c ? ' active' : '');
      b.style.cssText = 'display:inline-flex;align-items:center;gap:6px;';
      const sw = document.createElement('span');
      sw.style.cssText = `width:12px;height:12px;border-radius:3px;border:1px solid #fff4;background:${c === 0 ? 'transparent' : rgbCss(colors[c])};`;
      b.appendChild(sw);
      b.appendChild(document.createTextNode(c === 0 ? '0 (Clear)' : `${c} (${hex2(colors[c])})`));
      b.onclick = () => {
        ui.sbColor = c;
        renderEditorPalette();
      };
      wrap.appendChild(b);
    }
  }

  function renderEditorCanvas(stageIdx) {
    const canvas = document.getElementById(`ts-editor-s${stageIdx}`);
    if (!canvas) return;
    const scale = 14;
    canvas.width = 8 * scale;
    canvas.height = 16 * scale;
    const ctx = canvas.getContext('2d');
    const colors = sceneSpritePal(ui.cfg.palSlot);
    const pixels = getStagePixels(stageIdx, ui.cfg.stageIds[stageIdx]);

    ctx.fillStyle = '#0d111a';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    for (let y = 0; y < 16; y++) {
      for (let x = 0; x < 8; x++) {
        const c = pixels[y * 8 + x] & 3;
        if (c !== 0) {
          ctx.fillStyle = rgbCss(colors[c]);
          ctx.fillRect(x * scale, y * scale, scale, scale);
        }
        ctx.strokeStyle = 'rgba(255,255,255,0.08)';
        ctx.strokeRect(x * scale + 0.5, y * scale + 0.5, scale - 1, scale - 1);
      }
    }
    ctx.strokeStyle = 'rgba(255, 210, 90, 0.35)';
    ctx.beginPath();
    ctx.moveTo(0, 8 * scale + 0.5);
    ctx.lineTo(8 * scale, 8 * scale + 0.5);
    ctx.stroke();
  }

  function renderEditors() {
    for (let i = 0; i < 3; i++) renderEditorCanvas(i);
  }

  function bindEditor(stageIdx) {
    const canvas = document.getElementById(`ts-editor-s${stageIdx}`);
    if (!canvas) return;
    let painting = false;
    let erase = false;
    const applyAt = e => {
      const setId = ui.cfg.stageIds[stageIdx];
      const key = editKey(stageIdx, setId);
      const rect = canvas.getBoundingClientRect();
      const x = Math.floor(((e.clientX - rect.left) / rect.width) * 8);
      const y = Math.floor(((e.clientY - rect.top) / rect.height) * 16);
      if (x < 0 || x >= 8 || y < 0 || y >= 16) return;
      if (!Array.isArray(ui.edited[key]) || ui.edited[key].length !== 128) {
        ui.edited[key] = getStagePixels(stageIdx, setId).slice();
      }
      ui.edited[key][y * 8 + x] = erase ? 0 : ui.sbColor;
      saveState();
      renderEditorCanvas(stageIdx);
      renderStageGrids();
      drawAll();
    };
    canvas.oncontextmenu = e => e.preventDefault();
    canvas.onpointerdown = e => {
      painting = true;
      erase = e.button === 2;
      applyAt(e);
    };
    canvas.onpointermove = e => { if (painting) applyAt(e); };
    canvas.onpointerup = () => { painting = false; };
  }

  function renderAllControls() {
    renderPills();
    renderStageGrids();
    renderParamsPanel();
    renderEditorPalette();
    renderEditors();
    const skySel = document.getElementById('ts-sky-pal');
    if (skySel) skySel.value = ui.skyOverride;
    drawAll();
  }

  function toAscii123(pixels) {
    const rows = [];
    for (let y = 0; y < 16; y++) {
      let row = '';
      for (let x = 0; x < 8; x++) row += '.123'[pixels[y * 8 + x] & 3];
      rows.push(row);
    }
    return rows;
  }

  function toBuildPyRows(pixels) {
    const chars = '.#*O';
    const top = [];
    const bot = [];
    for (let y = 0; y < 16; y++) {
      let row = '';
      for (let x = 0; x < 8; x++) row += chars[pixels[y * 8 + x] & 3];
      if (y < 8) top.push(row);
      else bot.push(row);
    }
    return { top, bot };
  }

  const zoomSel = document.getElementById('ts-zoom');
  if (zoomSel) zoomSel.onchange = () => { ui.zoom = Number(zoomSel.value) || 2; drawAll(); };
  const speedSel = document.getElementById('ts-speed');
  if (speedSel) speedSel.onchange = () => { ui.fps = Number(speedSel.value) || 60; };
  const skySel = document.getElementById('ts-sky-pal');
  if (skySel) skySel.onchange = () => { ui.skyOverride = skySel.value; saveState(); drawAll(); };

  const playBtn = document.getElementById('ts-play');
  if (playBtn) {
    playBtn.onclick = () => {
      ui.playing = !ui.playing;
      playBtn.textContent = ui.playing ? 'Pause' : 'Play';
    };
  }
  const stepBtn = document.getElementById('ts-step');
  if (stepBtn) {
    stepBtn.onclick = () => {
      ui.playing = false;
      if (playBtn) playBtn.textContent = 'Play';
      ui.tick++;
      drawAll();
    };
  }
  const resetPhaseBtn = document.getElementById('ts-reset-phase');
  if (resetPhaseBtn) {
    resetPhaseBtn.onclick = () => {
      ui.tick = 0;
      drawAll();
    };
  }
  const gridChk = document.getElementById('ts-grid');
  if (gridChk) gridChk.onchange = () => { ui.showGrid = gridChk.checked; drawAll(); };

  const recolorBtn = document.getElementById('ts-recolor-1to2');
  if (recolorBtn) {
    recolorBtn.onclick = () => {
      for (let s = 0; s < 3; s++) {
        const setId = ui.cfg.stageIds[s];
        const px = getStagePixels(s, setId).slice();
        for (let i = 0; i < 128; i++) {
          if (px[i] === 1) px[i] = 2;
        }
        ui.edited[editKey(s, setId)] = px;
      }
      saveState();
      renderAllControls();
      showToast('Recolored color 1 -> 2 across all 3 stages.');
    };
  }

  const copy01Btn = document.getElementById('ts-copy-s0-s1');
  if (copy01Btn) {
    copy01Btn.onclick = () => {
      ui.edited[editKey(1, ui.cfg.stageIds[1])] = getStagePixels(0, ui.cfg.stageIds[0]).slice();
      saveState();
      renderAllControls();
      showToast('Copied Stage 0 pixels -> Stage 1.');
    };
  }

  const copy12Btn = document.getElementById('ts-copy-s1-s2');
  if (copy12Btn) {
    copy12Btn.onclick = () => {
      ui.edited[editKey(2, ui.cfg.stageIds[2])] = getStagePixels(1, ui.cfg.stageIds[1]).slice();
      saveState();
      renderAllControls();
      showToast('Copied Stage 1 pixels -> Stage 2.');
    };
  }

  const resetPxBtn = document.getElementById('ts-reset-pixels');
  if (resetPxBtn) {
    resetPxBtn.onclick = () => {
      ui.edited = {};
      saveState();
      renderAllControls();
      showToast('Reset edited smoke pixels.');
    };
  }

  const resetRomBtn = document.getElementById('ts-reset-rom');
  if (resetRomBtn) {
    resetRomBtn.onclick = () => {
      ui.cfg = Object.assign({}, romBaselineCfg, { stageIds: romBaselineCfg.stageIds.slice() });
      saveState();
      renderAllControls();
      showToast('Reset candidate to Current ROM Baseline.');
    };
  }

  const copySpecBtn = document.getElementById('ts-copy-spec');
  if (copySpecBtn) {
    copySpecBtn.onclick = async () => {
      const stages123 = {};
      const stagesBuildPy = [];
      for (let i = 0; i < 3; i++) {
        const px = getStagePixels(i, ui.cfg.stageIds[i]);
        stages123[`stage_${i}`] = toAscii123(px);
        stagesBuildPy.push(toBuildPyRows(px));
      }
      const spec = {
        scene: ui.sceneId,
        config: ui.cfg,
        hardware_pal_hex: sceneSpritePal(ui.cfg.palSlot).map(hex2),
        rise_speed: speedMap.get(ui.cfg.riseSpeedId),
        drift_profile: driftMap.get(ui.cfg.driftId),
        stages_ascii_123: stages123,
        stages_build_py: stagesBuildPy,
      };
      try {
        await navigator.clipboard.writeText(JSON.stringify(spec, null, 2));
        showToast('Copied Chimney Smoke spec (JSON + 8x16 ASCII) to clipboard.');
      } catch {
        showToast('Clipboard blocked — check console.');
      }
    };
  }

  bindEditor(0);
  bindEditor(1);
  bindEditor(2);

  let lastTs = 0;
  let accum = 0;
  function loop(ts) {
    if (ui.isActiveTab && ui.playing) {
      if (!lastTs) lastTs = ts;
      const dt = Math.min(100, ts - lastTs);
      lastTs = ts;
      accum += dt;
      const stepMs = 1000 / Math.max(1, ui.fps);
      if (accum >= stepMs) {
        accum %= stepMs;
        ui.tick++;
        drawAll();
      }
    } else {
      lastTs = ts;
    }
    requestAnimationFrame(loop);
  }

  window.addEventListener('barba:tab', e => {
    ui.isActiveTab = Boolean(e.detail && e.detail.tab === 'townsmoke');
    if (ui.isActiveTab) renderAllControls();
  });

  renderAllControls();
  requestAnimationFrame(loop);
})();
