(() => {
  const data = window.LAVA_FX_DATA;
  if (!data || !window.NesPpu) return;

  const STORAGE_KEY = 'barba_lava_fx_lab_v2';
  const SCENES = {};
  for (const [id, raw] of Object.entries(data.scenes || {})) {
    SCENES[id] = window.NesPpu.decodeScene(raw);
  }
  const PALETTES = data.palettes;
  const STEAM_SPRITES = data.steam_sprites || [];
  const SPLASH_SPRITES = data.splash_sprites || {};
  const PRESETS = data.presets || [];
  const ROM_TILES = data.rom_tiles;

  function loadState() {
    try { return JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}'); } catch { return {}; }
  }

  const saved = loadState();
  const ui = {
    scene: SCENES[saved.scene] ? saved.scene : (Object.keys(SCENES)[0] || 'p6_ledge'),
    pose: saved.pose === 'liquid' ? 'liquid' : 'ledge',
    zoom: Number(saved.zoom) || 2,
    playing: true,
    tick: 0,
    isActiveTab: false,
    cand: Object.assign({}, PRESETS[0] || {}, saved.cand || {}),
    dropFrame: null, // null or 0..dropLen-1
  };

  function saveState() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({
        scene: ui.scene,
        pose: ui.pose,
        zoom: ui.zoom,
        cand: ui.cand,
      }));
    } catch {}
  }

  function showToast(msg) {
    const el = document.getElementById('lv-toast');
    if (!el) return;
    el.textContent = msg;
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => { el.textContent = ''; }, 2400);
  }

  function makeRng(seed) {
    let s = (seed >>> 0) || 1;
    return () => {
      s = (s * 1664525 + 1013904223) >>> 0;
      return s;
    };
  }

  const candSim = { particles: [], rng: makeRng(0x9E37) };

  function resetSims() {
    candSim.particles = [];
    candSim.rng = makeRng(0x9E37);
  }

  function getActiveClipAndFrame() {
    const sc = SCENES[ui.scene] || Object.values(SCENES)[0];
    if (!sc) return null;
    if (ui.dropFrame !== null && sc.clips.drop) {
      const len = sc.clips.drop.frames.length;
      const fIdx = Math.min(len - 1, ui.dropFrame);
      return { sc, clipName: 'drop', clip: sc.clips.drop, fIdx, fr: sc.clips.drop.frames[fIdx] };
    }
    const cname = (ui.pose === 'liquid' || !sc.clips.ledge) ? 'liquid' : 'ledge';
    const clip = sc.clips[cname] || Object.values(sc.clips)[0];
    const fIdx = ui.tick % clip.frames.length;
    return { sc, clipName: cname, clip, fIdx, fr: clip.frames[fIdx] };
  }

  function spawnEntrySplash(sim, fr) {
    const cfg = ui.cand;
    if (cfg.splashStyle === 'none' || cfg.splashCount <= 0) return;
    const cx = (fr ? (fr.barba_x - fr.cam_x) : 160) + 12;
    const cy = 166;
    const count = Math.max(1, Number(cfg.splashCount) || 4);
    for (let i = 0; i < count; i++) {
      const spread = count === 1 ? 0 : (i / (count - 1)) * 2 - 1;
      if (cfg.splashStyle === 'lava_droplets') {
        sim.particles.push({
          kind: 'splash_droplet', x: cx + spread * 6, y: cy,
          vx: spread * 1.15, vy: -1.9 - (i % 2) * 0.5, gravity: 0.14,
          age: 0, life: 24 + (i % 2) * 4, palKey: cfg.splashPal || 'lava_glow',
        });
      } else if (cfg.splashStyle === 'hiss_plume') {
        sim.particles.push({
          kind: 'splash_hiss', x: cx + spread * 10, y: cy - 2,
          vx: spread * 0.55, vy: -0.35, gravity: 0,
          age: 0, life: 26, palKey: cfg.splashPal || 'cool_mist',
        });
      } else {
        sim.particles.push({
          kind: 'steam', x: cx + spread * 8, y: cy - 2,
          vx: spread * 0.45, vy: -0.65 - (i % 2) * 0.2, gravity: 0,
          age: 0, life: 28 + (i % 2) * 6, palKey: cfg.splashPal || 'ash_steam',
          styleId: cfg.ambientStyle || 'wisp_curl',
        });
      }
    }
  }

  function stepSims() {
    const info = getActiveClipAndFrame();
    if (!info) return;
    const { clip, fIdx, fr } = info;
    const cfg = ui.cand;
    const ev = clip.events || {};

    if (ui.dropFrame !== null) {
      if (ev.liquid_entry_frame !== null && ev.liquid_entry_frame !== undefined && ui.dropFrame === ev.liquid_entry_frame) {
        spawnEntrySplash(candSim, fr);
      }
      ui.dropFrame++;
      if (ui.dropFrame >= clip.frames.length) {
        ui.dropFrame = null;
        ui.pose = 'liquid';
        saveState();
        syncControls();
      }
    }

    const cadence = Math.max(8, Number(cfg.cadence) || 28);
    const maxAct = Math.max(1, Number(cfg.maxActive) || 3);
    const life = Math.max(12, Number(cfg.lifetime) || 36);
    const rise = Number(cfg.riseSpeed) || 0.35;
    const cols = ev.liquid_columns || [128, 256];
    const lavaMinX = cols[0];
    const lavaMaxX = cols[1];
    const lavaWidth = Math.max(16, lavaMaxX - lavaMinX - 8);
    const barbaScrX = fr.barba_x - fr.cam_x;
    const inLiquid = ui.pose === 'liquid' || fr.barba_y >= 166;

    if (cfg.spawnZone !== 'off' && ui.tick % cadence === 0) {
      const ambientCount = candSim.particles.filter(p => p.kind === 'steam').length;
      if (ambientCount < maxAct) {
        let spawnX = null;
        if (cfg.spawnZone === 'near_barba') {
          const offset = ((candSim.rng() % 33) - 16);
          spawnX = Math.max(lavaMinX + 2, Math.min(lavaMaxX - 10, barbaScrX + 8 + offset));
        } else {
          spawnX = lavaMinX + 4 + (candSim.rng() % lavaWidth);
        }
        candSim.particles.push({
          kind: 'steam', x: spawnX, y: 164, vx: 0, vy: -rise, gravity: 0,
          age: 0, life, palKey: cfg.ambientPal || 'ash_steam',
          styleId: cfg.ambientStyle || 'wisp_curl', phase: (candSim.rng() & 0x0F),
        });
      }
    }

    if (cfg.wadeSteam !== 'off' && inLiquid && ui.tick % 22 === 0) {
      if (cfg.wadeSteam === 'always' || (ui.tick % 44 === 0)) {
        candSim.particles.push({
          kind: 'steam', x: barbaScrX + 6 + ((candSim.rng() % 9) - 4), y: 162,
          vx: 0, vy: -rise * 1.1, gravity: 0, age: 0, life: Math.round(life * 0.75),
          palKey: cfg.ambientPal || 'ash_steam', styleId: cfg.ambientStyle || 'wisp_curl',
          phase: (candSim.rng() & 0x0F),
        });
      }
    }

    for (const p of candSim.particles) {
      p.age++;
      p.x += p.vx || 0;
      p.y += p.vy || 0;
      if (p.gravity) p.vy += p.gravity;
      if (p.kind === 'steam' && cfg.sway !== 'off') {
        const amp = cfg.sway === 'curl' ? 0.22 : 0.10;
        p.x += Math.sin((p.age + (p.phase || 0)) * 0.22) * amp;
      }
    }
    candSim.particles = candSim.particles.filter(p => p.age < p.life && p.y < 224);
  }

  function drawScene(canvas, isRom) {
    const info = getActiveClipAndFrame();
    if (!canvas || !info) return;
    const { sc, clipName, fIdx, fr } = info;

    if (isRom) {
      window.NesPpu.renderFrame(canvas, sc, {
        clipName,
        frameIdx: fIdx,
        scale: ui.zoom,
      });
      return;
    }

    const cfg = ui.cand;
    const oam = fr.oam.filter(s => s[4] !== 1);
    for (const p of candSim.particles) {
      if (cfg.flickerFade && p.life - p.age <= 4 && (p.age & 1) === 1) continue;
      const pal = (PALETTES[p.palKey] || PALETTES.ash_steam).colors;
      let pixels = ROM_TILES.dust7b;
      if (p.kind === 'splash_droplet') {
        const frames = SPLASH_SPRITES.droplet || [ROM_TILES.dust7b];
        pixels = frames[p.age > p.life * 0.55 ? 1 : 0] || frames[0];
      } else if (p.kind === 'splash_hiss') {
        const frames = SPLASH_SPRITES.hiss || [ROM_TILES.dust7b];
        pixels = frames[p.age > p.life * 0.5 ? 1 : 0] || frames[0];
      } else {
        const set = STEAM_SPRITES.find(s => s.id === (p.styleId || cfg.ambientStyle)) || STEAM_SPRITES[0];
        const frac = p.age / Math.max(1, p.life);
        const idx = Math.min(set.frames.length - 1, Math.floor(frac * set.frames.length));
        pixels = set.frames[idx];
      }
      oam.push({ y: Math.round(p.y), x: Math.round(p.x), attr: 1, pixels8x16: pixels, palColors: pal });
    }

    window.NesPpu.renderFrame(canvas, sc, {
      clipName,
      frameIdx: fIdx,
      oam,
      scale: ui.zoom,
    });
  }

  function renderPresetGrid() {
    const grid = document.getElementById('lv-preset-grid');
    if (!grid) return;
    grid.innerHTML = '';
    for (const p of PRESETS) {
      const card = document.createElement('button');
      card.type = 'button';
      card.className = 'preset-card';
      card.style.cssText = 'text-align:left;padding:10px;border:1px solid var(--border);border-radius:8px;background:var(--bg2);cursor:pointer;display:flex;flex-direction:column;gap:4px;';
      if (ui.cand.id === p.id) card.style.borderColor = 'var(--gold)';
      card.innerHTML =
        `<div style="font-size:0.82rem;font-weight:600;color:var(--text);">${p.label}</div>` +
        `<div style="font-size:0.74rem;color:var(--muted);line-height:1.35;">${p.desc}</div>`;
      card.addEventListener('click', () => {
        ui.cand = Object.assign({}, p);
        saveState();
        syncControls();
        renderPresetGrid();
        resetSims();
        drawAll();
      });
      grid.appendChild(card);
    }
  }

  function syncControls() {
    const c = ui.cand;
    const setVal = (id, v) => { const el = document.getElementById(id); if (el) el.value = String(v); };
    const setChk = (id, v) => { const el = document.getElementById(id); if (el) el.checked = Boolean(v); };
    const setText = (id, t) => { const el = document.getElementById(id); if (el) el.textContent = t; };

    setVal('lv-scene', ui.scene);
    setVal('lv-pose', ui.pose);
    setVal('lv-zoom', ui.zoom);
    setVal('lv-style', c.ambientStyle);
    setVal('lv-pal', c.ambientPal);
    setVal('lv-zone', c.spawnZone);
    setVal('lv-cadence', c.cadence);
    setVal('lv-rise', c.riseSpeed);
    setVal('lv-sway', c.sway);
    setVal('lv-life', c.lifetime);
    setVal('lv-max', c.maxActive);
    setChk('lv-flicker', c.flickerFade);
    setVal('lv-splash-style', c.splashStyle);
    setVal('lv-splash-count', c.splashCount);
    setVal('lv-splash-pal', c.splashPal);
    setVal('lv-wade', c.wadeSteam);

    setText('lv-cadence-val', `${c.cadence}f`);
    setText('lv-life-val', `${c.lifetime}f`);
    setText('lv-max-val', `${c.maxActive}`);
    setText('lv-splash-count-val', `${c.splashCount}`);
    const scLabel = SCENES[ui.scene] ? SCENES[ui.scene].label : ui.scene;
    setText('lv-summary', `${scLabel} · ${c.ambientStyle} · ${c.spawnZone} · splash: ${c.splashStyle}`);
  }

  function drawAll() {
    drawScene(document.getElementById('lv-rom-canvas'), true);
    drawScene(document.getElementById('lv-cand-canvas'), false);
  }

  function wireControls() {
    const on = (id, ev, fn) => { const el = document.getElementById(id); if (el) el.addEventListener(ev, fn); };
    on('lv-scene', 'change', e => { ui.scene = e.target.value; ui.dropFrame = null; saveState(); syncControls(); resetSims(); drawAll(); });
    on('lv-pose', 'change', e => {
      ui.pose = e.target.value;
      ui.dropFrame = null;
      saveState();
      if (ui.pose === 'liquid') {
        const info = getActiveClipAndFrame();
        spawnEntrySplash(candSim, info ? info.fr : null);
      }
      drawAll();
    });
    on('lv-zoom', 'change', e => { ui.zoom = Number(e.target.value) || 2; saveState(); drawAll(); });
    on('lv-drop-btn', 'click', () => {
      ui.dropFrame = 0;
      ui.playing = true;
      const pb = document.getElementById('lv-play');
      if (pb) pb.textContent = 'Pause';
    });

    on('lv-style', 'change', e => { ui.cand.ambientStyle = e.target.value; saveState(); syncControls(); drawAll(); });
    on('lv-pal', 'change', e => { ui.cand.ambientPal = e.target.value; saveState(); syncControls(); drawAll(); });
    on('lv-zone', 'change', e => { ui.cand.spawnZone = e.target.value; saveState(); syncControls(); resetSims(); drawAll(); });
    on('lv-cadence', 'input', e => { ui.cand.cadence = Number(e.target.value); saveState(); syncControls(); });
    on('lv-rise', 'change', e => { ui.cand.riseSpeed = Number(e.target.value); saveState(); syncControls(); });
    on('lv-sway', 'change', e => { ui.cand.sway = e.target.value; saveState(); syncControls(); });
    on('lv-life', 'input', e => { ui.cand.lifetime = Number(e.target.value); saveState(); syncControls(); });
    on('lv-max', 'input', e => { ui.cand.maxActive = Number(e.target.value); saveState(); syncControls(); });
    on('lv-flicker', 'change', e => { ui.cand.flickerFade = e.target.checked; saveState(); });
    on('lv-splash-style', 'change', e => { ui.cand.splashStyle = e.target.value; saveState(); syncControls(); });
    on('lv-splash-count', 'input', e => { ui.cand.splashCount = Number(e.target.value); saveState(); syncControls(); });
    on('lv-splash-pal', 'change', e => { ui.cand.splashPal = e.target.value; saveState(); syncControls(); });
    on('lv-wade', 'change', e => { ui.cand.wadeSteam = e.target.value; saveState(); syncControls(); });

    on('lv-play', 'click', e => {
      ui.playing = !ui.playing;
      e.target.textContent = ui.playing ? 'Pause' : 'Play';
    });
    on('lv-step-btn', 'click', () => {
      ui.playing = false;
      const pb = document.getElementById('lv-play');
      if (pb) pb.textContent = 'Play';
      ui.tick++;
      stepSims();
      drawAll();
    });
    on('lv-copy', 'click', async () => {
      try {
        await navigator.clipboard.writeText(JSON.stringify(ui.cand, null, 2));
        showToast('Copied Lava & Steam Spec (JSON) to clipboard.');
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
        stepSims();
        stepped = true;
      }
      if (stepped) drawAll();
    } else {
      lastTs = ts;
    }
    requestAnimationFrame(loop);
  }

  window.addEventListener('barba:tab', e => {
    ui.isActiveTab = Boolean(e.detail && e.detail.tab === 'lavafx');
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
