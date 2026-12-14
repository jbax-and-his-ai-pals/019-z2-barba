(() => {
  const data = window.FALSE_WALLS_DATA;
  if (!data || !window.NesPpu) return;

  const STORAGE_KEY = 'barba_false_walls_lab_v2';
  const SCENES = {};
  for (const [id, raw] of Object.entries(data.scenes || {})) {
    SCENES[id] = window.NesPpu.decodeScene(raw);
  }
  const PRESETS = data.presets || [];
  const FALSE_TILE_SET = new Set([0x9C, 0x9D]);

  const EFFECT_META = {
    band_1px:      { label: '2-Row Traveling Ripple',      hw: 'CHR R1 ($9C/$9D) — False Bricks Only' },
    band_1row:     { label: '1-Row Whisper Ripple',        hw: 'CHR R1 ($9C/$9D) — False Bricks Only' },
    sine_pm1:      { label: '±1px Sine Mirage',           hw: 'CHR R1 ($9C/$9D) — False Bricks Only' },
    alt_haze:      { label: 'Alternating-Line Heat Haze',  hw: 'CHR R1 ($9C/$9D) — False Bricks Only' },
    whole_sway:    { label: 'Whole-Brick Sway',            hw: 'CHR R1 ($9C/$9D) — False Bricks Only' },
    mortar_pulse:  { label: 'Mortar Seam Pulse',           hw: 'CHR R1 ($9C/$9D) — False Bricks Only' },
    irq_full_line: { label: 'Full-Scanline $2005 Wave',    hw: 'Scanline IRQ $2005 — Whole Horizontal Line' },
    irq_band_full: { label: 'Narrow-Band $2005 IRQ',       hw: 'Scanline IRQ $2005 — Whole Horizontal Line' },
    sparkle_79:    { label: 'OAM $79 Sparkles (Old)',      hw: 'OAM Sprite ($79) — Floating Sparkles' },
  };

  function loadState() {
    try { return JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}'); } catch { return {}; }
  }

  function saveState() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({
        sceneId: ui.sceneId,
        zoom: ui.zoom,
        near: ui.near,
        highlight: ui.highlight,
        cand: ui.cand,
      }));
    } catch {}
  }

  const saved = loadState();
  const ui = {
    sceneId: SCENES[saved.sceneId] ? saved.sceneId : (Object.keys(SCENES)[0] || 'fw_p5_wall'),
    zoom: Number(saved.zoom) || 2,
    near: saved.near !== undefined ? Boolean(saved.near) : true,
    highlight: Boolean(saved.highlight),
    playing: true,
    tick: 0,
    isActiveTab: false,
    cand: Object.assign({}, PRESETS[0] || {
      effect: 'band_1px', stepFrames: 16, pauseFrames: 208, burstCount: 1, amp: 1, dir: 'down',
    }, saved.cand || {}),
  };

  function showToast(msg) {
    const el = document.getElementById('fw-toast');
    if (!el) return;
    el.textContent = msg;
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => { el.textContent = ''; }, 2400);
  }

  function getCycleState(cfg, tick) {
    const stepF = Math.max(1, Number(cfg.stepFrames) || 12);
    const numSteps = (cfg.effect === 'band_1px' || cfg.effect === 'band_1row' || cfg.effect === 'mortar_pulse') ? 4 : 6;
    const burst = Math.max(0, Number(cfg.burstCount) || 0);
    const pauseF = burst === 0 ? 0 : Math.max(0, Number(cfg.pauseFrames) || 0);
    const oneWaveF = numSteps * stepF;
    const activeF = (burst === 0 ? 1 : burst) * oneWaveF;
    const totalF = activeF + pauseF;
    const t = totalF > 0 ? (tick % totalF) : 0;
    if (t >= activeF) return { active: false, phase: 0, step: 0, numSteps };
    const waveIdx = Math.floor(t / oneWaveF);
    const inWave = t % oneWaveF;
    let step = Math.floor(inWave / stepF);
    if (cfg.dir === 'up') step = (numSteps - 1) - step;
    else if (cfg.dir === 'bounce' && (waveIdx % 2 === 1)) step = (numSteps - 1) - step;
    return { active: true, phase: step + 1, step, numSteps };
  }

  function getScanlineShift(cfg, state, y) {
    if (!state.active) return 0;
    const amp = Number(cfg.amp) || 1;
    const rowInTile = y & 7;
    const step = state.step;
    switch (cfg.effect) {
      case 'band_1px': {
        const band = step * 2;
        return (rowInTile === band || rowInTile === band + 1) ? amp : 0;
      }
      case 'band_1row':
        return (rowInTile === ((step * 2) & 7)) ? amp : 0;
      case 'sine_pm1':
        return Math.round(Math.sin((rowInTile / 8) * Math.PI * 2 + (step / state.numSteps) * Math.PI * 2) * amp);
      case 'alt_haze': {
        const dir = (y & 1) === 0 ? 1 : -1;
        return (step % 2 === 0 ? dir : -dir) * amp;
      }
      case 'whole_sway':
        return (step >= 1 && step <= 3) ? amp : 0;
      case 'mortar_pulse': {
        const isMortar = (rowInTile === 0 || rowInTile === 3 || rowInTile === 4 || rowInTile === 7);
        return (isMortar && (step === 1 || step === 2)) ? amp : 0;
      }
      case 'irq_full_line':
        return Math.round(Math.sin((y / 16) * Math.PI * 2 + (step / state.numSteps) * Math.PI * 2) * amp);
      case 'irq_band_full': {
        const bandY = 48 + step * 12;
        return (y >= bandY && y < bandY + 12) ? amp : 0;
      }
      default:
        return 0;
    }
  }

  function renderRomBaseline(canvas, scene, tick, zoom, near, highlight) {
    const clip = scene.clips.idle || Object.values(scene.clips)[0];
    if (!clip || !clip.frames.length) return;
    // Authentic ChkPalaceR1_6 256f cycle: frames 0..47 active (v=1,2,3 @ 16f each), 48..255 rest (base bank)
    const t = tick & 255;
    const fIdx = (near && t < 48) ? Math.min(clip.frames.length - 1, t) : Math.min(clip.frames.length - 1, 52);
    window.NesPpu.renderFrame(canvas, scene, {
      clipName: 'idle',
      frameIdx: fIdx,
      scale: zoom,
      highlightTiles: highlight ? FALSE_TILE_SET : null,
    });
  }

  function renderCandidate(canvas, scene, cfg, tick, opts = {}) {
    const zoom = opts.zoom || ui.zoom;
    const near = opts.near !== undefined ? opts.near : ui.near;
    const highlight = opts.highlight !== undefined ? opts.highlight : ui.highlight;
    const clip = scene.clips.idle || Object.values(scene.clips)[0];
    if (!clip || !clip.frames.length) return;

    // Base resting frame (base CHR bank, real 56x48 Barba OAM)
    const baseIdx = Math.min(clip.frames.length - 1, 52);
    const baseFr = clip.frames[baseIdx];
    const state = near ? getCycleState(cfg, tick) : { active: false, step: 0, numSteps: 4 };
    const isIrqFull = cfg.effect === 'irq_full_line' || cfg.effect === 'irq_band_full';

    let chrBgOverride = null;
    let scanlineScrollDx = null;
    let oam = baseFr.oam;

    if (near && state.active && !isIrqFull && cfg.effect !== 'sparkle_79') {
      const t64 = window.NesPpu.getBgTilePixels(scene, baseFr, 0x64);
      const t65 = window.NesPpu.getBgTilePixels(scene, baseFr, 0x65);
      const shifts = [];
      for (let y = 0; y < 8; y++) shifts.push(getScanlineShift(cfg, state, y));
      const shifted = window.NesPpu.shiftTilePair16(t64, t65, shifts);
      chrBgOverride = new Map([[0x9C, shifted.left], [0x9D, shifted.right]]);
    } else if (near && state.active && isIrqFull) {
      scanlineScrollDx = y => getScanlineShift(cfg, state, y);
    } else if (near && cfg.effect === 'sparkle_79' && data.sparkle79) {
      const sp8x16 = new Uint8Array(128);
      sp8x16.set(data.sparkle79, 0);
      const nt = clip.nametables;
      const sxBase = baseFr.scroll_x | 0;
      const hflip = ((tick >> 2) & 1) === 1;
      const vflip = ((tick >> 3) & 1) === 1;
      const attr = 3 | (hflip ? 0x40 : 0) | (vflip ? 0x80 : 0);
      oam = baseFr.oam.slice();
      for (let ty = 4; ty < 28; ty += 2) {
        for (let sx = -(sxBase & 7); sx < 256; sx += 16) {
          const wx = (sxBase + sx) & 0x1FF;
          const ntIdx = (wx >> 8) & 1;
          const tx = (wx >> 3) & 31;
          const tid = nt[ntIdx * 1024 + ty * 32 + tx];
          if ((tid === 0x9C || tid === 0x9D) && (((ty * 7 + tx * 13) % 5) === 0)) {
            oam.push({
              y: ty * 8,
              x: sx + 4,
              attr,
              pixels8x16: sp8x16,
              palColors: data.sparkle_pal,
            });
          }
        }
      }
    }

    window.NesPpu.renderFrame(canvas, scene, {
      clipName: 'idle',
      frameIdx: baseIdx,
      chrBgOverride,
      scanlineScrollDx,
      oam,
      scale: zoom,
      highlightTiles: highlight ? FALSE_TILE_SET : null,
    });
  }

  function renderPresetGrid() {
    const grid = document.getElementById('fw-preset-grid');
    if (!grid) return;
    grid.innerHTML = '';
    PRESETS.forEach(p => {
      const card = document.createElement('button');
      card.type = 'button';
      const isSel = ui.cand.effect === p.effect &&
        Number(ui.cand.stepFrames) === p.stepFrames &&
        Number(ui.cand.pauseFrames) === p.pauseFrames;
      card.style.cssText = `text-align:left;padding:10px;border-radius:8px;border:1px solid ${isSel ? 'var(--cyan)' : 'var(--border)'};background:${isSel ? 'rgba(0,229,255,0.08)' : 'var(--bg-elev, #141923)'};cursor:pointer;display:flex;flex-direction:column;gap:6px;`;
      const title = document.createElement('div');
      title.style.cssText = 'font-size:0.82rem;font-weight:600;color:var(--text);';
      title.textContent = p.label;
      const desc = document.createElement('div');
      desc.style.cssText = 'font-size:0.74rem;color:var(--muted);line-height:1.3;';
      desc.textContent = p.desc;
      const cvs = document.createElement('canvas');
      cvs.dataset.presetId = p.id;
      cvs.style.cssText = 'display:block;width:100%;height:auto;border:1px solid var(--border);border-radius:6px;image-rendering:pixelated;';
      card.append(title, desc, cvs);
      card.onclick = () => {
        ui.cand = Object.assign({}, p);
        ui.tick = 0;
        saveState();
        syncControls();
        renderPresetGrid();
        drawAll();
      };
      grid.appendChild(card);
    });
  }

  function syncControls() {
    const c = ui.cand;
    const setVal = (id, val) => { const el = document.getElementById(id); if (el) el.value = String(val); };
    setVal('fw-scene', ui.sceneId);
    setVal('fw-zoom', ui.zoom);
    setVal('fw-effect', c.effect);
    setVal('fw-step', c.stepFrames);
    setVal('fw-pause', c.pauseFrames);
    setVal('fw-burst', c.burstCount);
    setVal('fw-amp', c.amp);
    setVal('fw-dir', c.dir);

    const nearEl = document.getElementById('fw-near');
    if (nearEl) nearEl.checked = ui.near;
    const hlEl = document.getElementById('fw-highlight');
    if (hlEl) hlEl.checked = ui.highlight;

    const setText = (id, txt) => { const el = document.getElementById(id); if (el) el.textContent = txt; };
    setText('fw-step-val', `${c.stepFrames}f (${(c.stepFrames / 60).toFixed(2)}s)`);
    setText('fw-pause-val', c.burstCount === 0 ? 'Continuous' : `${c.pauseFrames}f (${(c.pauseFrames / 60).toFixed(1)}s)`);
    setText('fw-burst-val', c.burstCount === 0 ? 'Continuous' : `${c.burstCount}x`);
    const meta = EFFECT_META[c.effect] || { label: c.effect, hw: '' };
    setText('fw-hw-badge', meta.hw);
    const scLabel = SCENES[ui.sceneId] ? SCENES[ui.sceneId].label : ui.sceneId;
    setText('fw-summary', `${scLabel} · ${meta.label} · ${c.stepFrames}f/step · ${c.burstCount === 0 ? 'continuous' : c.pauseFrames + 'f pause'}`);
  }

  function drawAll() {
    const scene = SCENES[ui.sceneId] || Object.values(SCENES)[0];
    if (!scene) return;
    renderRomBaseline(document.getElementById('fw-rom-canvas'), scene, ui.tick, ui.zoom, ui.near, ui.highlight);
    renderCandidate(document.getElementById('fw-cand-canvas'), scene, ui.cand, ui.tick);
    document.querySelectorAll('#fw-preset-grid canvas[data-preset-id]').forEach(cvs => {
      const p = PRESETS.find(x => x.id === cvs.dataset.presetId);
      if (p) renderCandidate(cvs, scene, p, ui.tick, { zoom: 1, near: true, highlight: false });
    });
  }

  function wireControls() {
    const on = (id, ev, fn) => { const el = document.getElementById(id); if (el) el.addEventListener(ev, fn); };
    on('fw-scene', 'change', e => { ui.sceneId = e.target.value; saveState(); syncControls(); drawAll(); });
    on('fw-zoom', 'change', e => { ui.zoom = Number(e.target.value) || 2; saveState(); drawAll(); });
    on('fw-near', 'change', e => { ui.near = e.target.checked; saveState(); drawAll(); });
    on('fw-highlight', 'change', e => { ui.highlight = e.target.checked; saveState(); drawAll(); });

    on('fw-effect', 'change', e => { ui.cand.effect = e.target.value; saveState(); syncControls(); renderPresetGrid(); drawAll(); });
    on('fw-step', 'input', e => { ui.cand.stepFrames = Number(e.target.value); saveState(); syncControls(); drawAll(); });
    on('fw-pause', 'input', e => { ui.cand.pauseFrames = Number(e.target.value); saveState(); syncControls(); drawAll(); });
    on('fw-burst', 'input', e => { ui.cand.burstCount = Number(e.target.value); saveState(); syncControls(); drawAll(); });
    on('fw-amp', 'change', e => { ui.cand.amp = Number(e.target.value); saveState(); drawAll(); });
    on('fw-dir', 'change', e => { ui.cand.dir = e.target.value; saveState(); drawAll(); });

    on('fw-play', 'click', e => {
      ui.playing = !ui.playing;
      e.target.textContent = ui.playing ? 'Pause' : 'Play';
    });
    on('fw-step-btn', 'click', () => {
      ui.playing = false;
      const pb = document.getElementById('fw-play');
      if (pb) pb.textContent = 'Play';
      ui.tick++;
      drawAll();
    });
    on('fw-trigger', 'click', () => { ui.tick = 0; drawAll(); });
    on('fw-copy', 'click', async () => {
      try {
        await navigator.clipboard.writeText(JSON.stringify(ui.cand, null, 2));
        showToast('Copied False-Wall Spec (JSON) to clipboard.');
      } catch {
        showToast('Clipboard blocked — check console.');
      }
    });
  }

  let lastTs = 0;
  let accum = 0;
  const stepMs = 1000 / 60;
  function loop(ts) {
    if (ui.isActiveTab && ui.playing) {
      if (!lastTs) lastTs = ts;
      const dt = Math.min(100, ts - lastTs);
      lastTs = ts;
      accum += dt;
      let stepped = false;
      while (accum >= stepMs) {
        accum -= stepMs;
        ui.tick++;
        stepped = true;
      }
      if (stepped) drawAll();
    } else {
      lastTs = ts;
    }
    requestAnimationFrame(loop);
  }

  window.addEventListener('barba:tab', e => {
    ui.isActiveTab = Boolean(e.detail && e.detail.tab === 'falsewalls');
    if (ui.isActiveTab) {
      syncControls();
      renderPresetGrid();
      drawAll();
    }
  });

  wireControls();
  syncControls();
  renderPresetGrid();
  requestAnimationFrame(loop);
})();
