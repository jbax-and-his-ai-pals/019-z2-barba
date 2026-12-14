(() => {
  const data = window.PARTICLES_DATA;
  if (!data || !window.NesPpu) return;

  const STORAGE_KEY = 'barba_particles_lab_v1';
  const NES_PAL = data.nes_palette;
  const SCENES = {};
  for (const [id, raw] of Object.entries(data.scenes || {})) {
    SCENES[id] = window.NesPpu.decodeScene(raw);
  }
  const PALS = data.palettes;

  const poofMainMap = new Map(data.poof_parts.main.map(p => [p.id, p]));
  const poofFadeMap = new Map(data.poof_parts.fade.map(p => [p.id, p]));
  const dustMainMap = new Map(data.dust_parts.main.map(p => [p.id, p]));
  const dustFadeMap = new Map(data.dust_parts.fade.map(p => [p.id, p]));

  const ANIM_MODES = [
    { id: 'steady', label: 'Steady' },
    { id: 'swap_2f', label: '2-Frame Swap' },
    { id: 'hflip', label: 'H-Flip' },
    { id: 'vflip', label: 'V-Flip' },
    { id: 'hv_rotate', label: 'HV-Rotate' },
    { id: 'swap_hflip', label: 'Swap + H-Flip' },
    { id: 'swap_vflip', label: 'Swap + V-Flip' },
  ];

  const defaultPoofCfg = {
    mainId: 'soft_puffball',
    fadeId: 'dissolve_dots',
    palId: 'pal3_cloud_white',
    presetId: 'radial_burst',
    triggerMode: 'auto_fireball',
    count: 4,
    spread: 10,
    outSpeed: 0.5,
    vyDrift: 0.0,
    life: 20,
    destabDelay: 4,
    animMode: 'swap_2f',
    cadence: 10,
    flicker: 4,
  };

  const defaultDustCfg = {
    mainId: 'kick_plume',
    fadeId: 'small_curl',
    palId: 'pal1_dust_warm',
    presetId: 'snappy_skid',
    triggerMode: 'patrol',
    vxInit: 2.0,
    decelTmr: 16,
    riseEvery: 6,
    life: 20,
    spread: 3,
    animMode: 'swap_2f',
    cadence: 10,
    flicker: 4,
  };

  function loadState() {
    try {
      const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}');
      return {
        mode: parsed.mode === 'dust' ? 'dust' : 'poof',
        editedPoofMain: parsed.editedPoofMain && typeof parsed.editedPoofMain === 'object' ? parsed.editedPoofMain : {},
        editedPoofFade: parsed.editedPoofFade && typeof parsed.editedPoofFade === 'object' ? parsed.editedPoofFade : {},
        editedDustMain: parsed.editedDustMain && typeof parsed.editedDustMain === 'object' ? parsed.editedDustMain : {},
        editedDustFade: parsed.editedDustFade && typeof parsed.editedDustFade === 'object' ? parsed.editedDustFade : {},
        poofCfg: parsed.poofCfg && typeof parsed.poofCfg === 'object' ? parsed.poofCfg : null,
        dustCfg: parsed.dustCfg && typeof parsed.dustCfg === 'object' ? parsed.dustCfg : null,
      };
    } catch {
      return {
        mode: 'poof',
        editedPoofMain: {},
        editedPoofFade: {},
        editedDustMain: {},
        editedDustFade: {},
        poofCfg: null,
        dustCfg: null,
      };
    }
  }

  const saved = loadState();
  const ui = {
    mode: saved.mode,
    bg: 'palace_outdoor',
    zoom: 2,
    fps: 60,
    playing: true,
    showGrid: false,
    tick: 0,
    sbColor: 3,
    isActiveTab: false,
    editedPoofMain: saved.editedPoofMain,
    editedPoofFade: saved.editedPoofFade,
    editedDustMain: saved.editedDustMain,
    editedDustFade: saved.editedDustFade,
    poofCfg: Object.assign({}, defaultPoofCfg, saved.poofCfg || {}),
    dustCfg: Object.assign({}, defaultDustCfg, saved.dustCfg || {}),
  };

  function saveState() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({
        mode: ui.mode,
        editedPoofMain: ui.editedPoofMain,
        editedPoofFade: ui.editedPoofFade,
        editedDustMain: ui.editedDustMain,
        editedDustFade: ui.editedDustFade,
        poofCfg: ui.poofCfg,
        dustCfg: ui.dustCfg,
      }));
    } catch {}
  }

  const rgbCss = idx => {
    const [r, g, b] = NES_PAL[idx & 0x3f];
    return `rgb(${r},${g},${b})`;
  };

  function showToast(msg) {
    const el = document.getElementById('pt-toast');
    if (!el) return;
    el.textContent = msg;
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => { el.textContent = ''; }, 2400);
  }

  function activeCfg() {
    return ui.mode === 'poof' ? ui.poofCfg : ui.dustCfg;
  }

  function getSpritePixels(mode, slot, id) {
    const ed = mode === 'poof'
      ? (slot === 'main' ? ui.editedPoofMain : ui.editedPoofFade)
      : (slot === 'main' ? ui.editedDustMain : ui.editedDustFade);
    if (slot === 'fade' && id === 'same_as_main') {
      return getSpritePixels(mode, 'main', mode === 'poof' ? ui.poofCfg.mainId : ui.dustCfg.mainId);
    }
    if (Array.isArray(ed[id]) && ed[id].length === 128) {
      return ed[id];
    }
    const map = mode === 'poof'
      ? (slot === 'main' ? poofMainMap : poofFadeMap)
      : (slot === 'main' ? dustMainMap : dustFadeMap);
    const entry = map.get(id) || map.values().next().value;
    return entry.pixels;
  }

  function evalParticleFrame(animMode, age, life, cadence, baseHFlip) {
    const half = Math.max(1, Math.floor(life / 2));
    const step = Math.max(1, cadence | 0);
    const useFade = (animMode === 'swap_2f' || animMode === 'swap_hflip' || animMode === 'swap_vflip') && age >= half;
    let hFlip = baseHFlip;
    let vFlip = false;
    if (animMode === 'hflip' || animMode === 'swap_hflip') {
      hFlip = hFlip !== (((Math.floor(age / step)) & 1) === 1);
    } else if (animMode === 'vflip' || animMode === 'swap_vflip') {
      vFlip = ((Math.floor(age / step)) & 1) === 1;
    } else if (animMode === 'hv_rotate') {
      hFlip = hFlip !== (((Math.floor(age / step)) & 1) === 1);
      vFlip = ((Math.floor(age / (step * 2))) & 1) === 1;
    }
    return { useFade, hFlip, vFlip };
  }

  function renderPoofCanvas(canvas, isRom) {
    const scene = SCENES[ui.bg] || SCENES.palace_outdoor || Object.values(SCENES)[0];
    if (!scene) return;
    const clipName = scene.clips.poof ? 'poof' : Object.keys(scene.clips)[0];
    const clip = scene.clips[clipName];
    const frames = clip.frames;
    const fIdx = ui.tick % frames.length;
    const fr = frames[fIdx];

    if (isRom) {
      window.NesPpu.renderFrame(canvas, scene, {
        clipName,
        frameIdx: fIdx,
        scale: ui.zoom,
        showGrid: ui.showGrid,
      });
      return;
    }

    const cfg = ui.poofCfg;
    const mainPx = getSpritePixels('poof', 'main', cfg.mainId);
    const fadePx = getSpritePixels('poof', 'fade', cfg.fadeId);
    const colors = (PALS[cfg.palId] || PALS.pal3_cloud_white).colors;
    const destabDelay = cfg.destabDelay | 0;
    const life = cfg.life | 0;
    const ev = clip.events || {};
    const destab = ev.cloud_destab;

    // Filter out ROM poof particles (role === 1)
    let oam = fr.oam.filter(s => s[4] !== 1);
    let ntPatches = null;

    if (destab) {
      const df = destab.frame;
      const popF = df + destabDelay;
      const cloudRole = 10 + destab.cloud_idx;
      if (fIdx >= df && fIdx < popF) {
        if ((ui.tick & 1) === 1) oam = oam.filter(s => s[4] !== cloudRole);
        const sx = destab.world_x - fr.cam_x;
        oam.push({ y: destab.y - 2, x: sx + 4, attr: 3, pixels8x16: mainPx, palColors: colors });
        oam.push({ y: destab.y + 6, x: sx + 14, attr: 3, pixels8x16: mainPx, palColors: colors });
      } else if (fIdx >= popF) {
        oam = oam.filter(s => s[4] !== cloudRole);
        if (destab.is_bg && ev.cloud_pop && ev.cloud_pop.nt_patches) {
          ntPatches = ev.cloud_pop.nt_patches;
        }
        const age = fIdx - popF;
        if (age < life) {
          const sx = destab.world_x - fr.cam_x;
          const angles = [Math.PI, -Math.PI * 0.5, Math.PI * 0.5, 0, -Math.PI * 0.75, Math.PI * 0.25];
          const count = cfg.count | 0;
          for (let i = 0; i < count; i++) {
            const rem = life - age;
            if (cfg.flicker > 0 && rem < cfg.flicker && (rem & 1)) continue;
            const ang = angles[i % angles.length];
            const bx = Math.round(sx + 8 + Math.cos(ang) * (cfg.spread * 0.7) + Math.cos(ang) * cfg.outSpeed * age);
            const by = Math.round(destab.y + 2 + Math.sin(ang) * (cfg.spread * 0.45) + Math.sin(ang) * cfg.outSpeed * age + cfg.vyDrift * age);
            const pfr = evalParticleFrame(cfg.animMode, age, life, cfg.cadence, false);
            const px = pfr.useFade ? fadePx : mainPx;
            const attr = 3 | (pfr.hFlip ? 0x40 : 0) | (pfr.vFlip ? 0x80 : 0);
            oam.push({ y: by, x: bx, attr, pixels8x16: px, palColors: colors });
          }
        }
      }
    }

    window.NesPpu.renderFrame(canvas, scene, {
      clipName,
      frameIdx: fIdx,
      oam,
      ntPatches,
      scale: ui.zoom,
      showGrid: ui.showGrid,
    });
  }

  function appendDustBurstOam(oam, camX, footWorldX, floorY, isStomp, age, life, mainPx, fadePx, colors) {
    const cfg = ui.dustCfg;
    const vxInit = cfg.vxInit;
    const decelTmr = cfg.decelTmr | 0;
    const riseEvery = cfg.riseEvery | 0;
    const spread = cfg.spread | 0;
    const flicker = cfg.flicker | 0;
    const animMode = cfg.animMode;
    const cadence = cfg.cadence;

    const puffs = isStomp
      ? [
          { ox: footWorldX - 4, oy: 17, dir: -1, spd: vxInit, pLife: life },
          { ox: footWorldX + 20, oy: 17, dir: 1, spd: vxInit, pLife: life },
          { ox: footWorldX + 2 - spread, oy: 15, dir: -1, spd: vxInit * 0.5, pLife: Math.max(8, life - 6) },
          { ox: footWorldX + 16 + spread, oy: 15, dir: 1, spd: vxInit * 0.5, pLife: Math.max(8, life - 6) },
        ]
      : [
          { ox: footWorldX + 12, oy: 17, dir: 1, spd: vxInit, pLife: life },
          { ox: footWorldX + 14 + spread, oy: 14, dir: 1, spd: vxInit, pLife: Math.max(8, life - 6) },
          { ox: footWorldX + 10, oy: 16, dir: 1, spd: vxInit * 0.5, pLife: Math.max(8, life - 4) },
        ];

    for (const p of puffs) {
      if (age < 0 || age >= p.pLife) continue;
      const rem = p.pLife - age;
      if (flicker > 0 && rem < flicker && (rem & 1)) continue;
      let px = p.ox;
      let py = floorY + p.oy;
      for (let t = 0; t < age; t++) {
        const tRem = p.pLife - t;
        const curSpd = (tRem < decelTmr && p.spd > 1) ? p.spd * 0.5 : p.spd;
        px += p.dir * curSpd;
        if (riseEvery > 0 && (t % riseEvery) === 0) py -= 1;
      }
      const pfr = evalParticleFrame(animMode, age, p.pLife, cadence, p.dir > 0);
      const attr = 1 | (pfr.hFlip ? 0x40 : 0) | (pfr.vFlip ? 0x80 : 0);
      oam.push({
        y: Math.round(py),
        x: Math.round(px - camX),
        attr,
        pixels8x16: pfr.useFade ? fadePx : mainPx,
        palColors: colors,
      });
    }
  }

  function renderDustCanvas(canvas, isRom) {
    const scene = SCENES[ui.bg] || SCENES.palace_outdoor || Object.values(SCENES)[0];
    if (!scene) return;
    const clipName = scene.clips.dust ? 'dust' : Object.keys(scene.clips)[0];
    const clip = scene.clips[clipName];
    const frames = clip.frames;
    const fIdx = ui.tick % frames.length;
    const fr = frames[fIdx];

    if (isRom) {
      window.NesPpu.renderFrame(canvas, scene, {
        clipName,
        frameIdx: fIdx,
        scale: ui.zoom,
        showGrid: ui.showGrid,
      });
      return;
    }

    const cfg = ui.dustCfg;
    const mainPx = getSpritePixels('dust', 'main', cfg.mainId);
    const fadePx = getSpritePixels('dust', 'fade', cfg.fadeId);
    const colors = (PALS[cfg.palId] || PALS.pal1_dust_warm).colors;
    const life = cfg.life | 0;
    const ev = clip.events || {};
    const oam = fr.oam.filter(s => s[4] !== 1);

    for (const sk of (ev.dust_skid || [])) {
      if (fIdx >= sk.frame && fIdx < sk.frame + life) {
        appendDustBurstOam(oam, fr.cam_x, sk.world_x, sk.y, false, fIdx - sk.frame, life, mainPx, fadePx, colors);
      }
    }
    for (const st of (ev.dust_stomp || [])) {
      if (fIdx >= st.frame && fIdx < st.frame + life) {
        appendDustBurstOam(oam, fr.cam_x, st.world_x, st.y, true, fIdx - st.frame, life, mainPx, fadePx, colors);
      }
    }

    window.NesPpu.renderFrame(canvas, scene, {
      clipName,
      frameIdx: fIdx,
      oam,
      scale: ui.zoom,
      showGrid: ui.showGrid,
    });
  }

  function drawAll() {
    const romC = document.getElementById('pt-rom-preview');
    const candC = document.getElementById('pt-cand-preview');
    if (!romC || !candC) return;
    if (ui.mode === 'poof') {
      renderPoofCanvas(romC, true);
      renderPoofCanvas(candC, false);
    } else {
      renderDustCanvas(romC, true);
      renderDustCanvas(candC, false);
    }
  }

  function draw8x16(ctx, pixels, colors, ox, oy, scale, hFlip = false, vFlip = false) {
    const px = Math.round(ox);
    const py = Math.round(oy);
    for (let y = 0; y < 16; y++) {
      const sy = vFlip ? 15 - y : y;
      const row = sy * 8;
      for (let x = 0; x < 8; x++) {
        const sx = hFlip ? 7 - x : x;
        const c = pixels[row + sx];
        if (c === 0) continue;
        ctx.fillStyle = rgbCss(colors[c & 3]);
        ctx.fillRect((px + x) * scale, (py + y) * scale, scale, scale);
      }
    }
  }

  function renderThumb(canvas, pixels, colors) {
    const scale = 3;
    canvas.width = 8 * scale;
    canvas.height = 16 * scale;
    const ctx = canvas.getContext('2d');
    ctx.imageSmoothingEnabled = false;
    ctx.fillStyle = '#0e1118';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    draw8x16(ctx, pixels, colors, 0, 0, scale, false, false);
  }

  function renderGrids() {
    const cfg = activeCfg();
    const colors = (PALS[cfg.palId] || PALS.pal3_cloud_white).colors;
    const parts = ui.mode === 'poof' ? data.poof_parts : data.dust_parts;

    const mainWrap = document.getElementById('pt-grid-main');
    const fadeWrap = document.getElementById('pt-grid-fade');
    if (!mainWrap || !fadeWrap) return;

    mainWrap.innerHTML = '';
    for (const item of parts.main) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'choice-tile' + (cfg.mainId === item.id ? ' is-selected' : '');
      btn.title = item.note;
      btn.style.cssText = 'padding:6px 8px;min-width:84px;';
      const c = document.createElement('canvas');
      renderThumb(c, getSpritePixels(ui.mode, 'main', item.id), colors);
      const lbl = document.createElement('span');
      lbl.className = 'choice-label';
      lbl.textContent = item.name;
      btn.appendChild(c);
      btn.appendChild(lbl);
      btn.onclick = () => {
        cfg.mainId = item.id;
        saveState();
        renderAllControls();
      };
      mainWrap.appendChild(btn);
    }

    fadeWrap.innerHTML = '';
    for (const item of parts.fade) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'choice-tile' + (cfg.fadeId === item.id ? ' is-selected' : '');
      btn.title = item.note;
      btn.style.cssText = 'padding:6px 8px;min-width:84px;';
      const c = document.createElement('canvas');
      renderThumb(c, getSpritePixels(ui.mode, 'fade', item.id), colors);
      const lbl = document.createElement('span');
      lbl.className = 'choice-label';
      lbl.textContent = item.name;
      btn.appendChild(c);
      btn.appendChild(lbl);
      btn.onclick = () => {
        cfg.fadeId = item.id;
        saveState();
        renderAllControls();
      };
      fadeWrap.appendChild(btn);
    }
  }

  function renderPills() {
    const cfg = activeCfg();

    document.querySelectorAll('[data-pt-mode]').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.ptMode === ui.mode);
    });

    const bgWrap = document.getElementById('pt-bg-pills');
    if (bgWrap) {
      bgWrap.innerHTML = '';
      for (const [id, sc] of Object.entries(SCENES)) {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'filter-btn' + (ui.bg === id ? ' active' : '');
        b.textContent = sc.label;
        b.onclick = () => {
          ui.bg = id;
          renderPills();
          drawAll();
        };
        bgWrap.appendChild(b);
      }
    }

    const palWrap = document.getElementById('pt-pal-pills');
    if (palWrap) {
      palWrap.innerHTML = '';
      for (const [id, pal] of Object.entries(PALS)) {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'filter-btn' + (cfg.palId === id ? ' active' : '');
        b.textContent = pal.label;
        b.onclick = () => {
          cfg.palId = id;
          saveState();
          renderAllControls();
        };
        palWrap.appendChild(b);
      }
    }

    const presetWrap = document.getElementById('pt-preset-pills');
    if (presetWrap) {
      presetWrap.innerHTML = '';
      const presets = ui.mode === 'poof' ? data.poof_presets : data.dust_presets;
      for (const [id, p] of Object.entries(presets)) {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'filter-btn' + (cfg.presetId === id ? ' active' : '');
        b.textContent = p.label;
        b.onclick = () => {
          Object.assign(cfg, p, { presetId: id });
          delete cfg.label;
          saveState();
          renderAllControls();
        };
        presetWrap.appendChild(b);
      }
    }
  }

  function makeSlider(label, value, min, max, step, unit, onChange) {
    const wrap = document.createElement('label');
    wrap.style.cssText = 'display:flex;flex-direction:column;gap:4px;font-size:0.78rem;color:var(--muted);';
    const top = document.createElement('div');
    top.style.cssText = 'display:flex;justify-content:space-between;gap:8px;';
    const nameEl = document.createElement('span');
    nameEl.textContent = label;
    const valEl = document.createElement('strong');
    valEl.style.color = 'var(--text)';
    valEl.textContent = `${value}${unit}`;
    top.appendChild(nameEl);
    top.appendChild(valEl);

    const inp = document.createElement('input');
    inp.type = 'range';
    inp.min = String(min);
    inp.max = String(max);
    inp.step = String(step);
    inp.value = String(value);
    inp.style.cssText = 'width:100%;padding:0;accent-color:var(--ember);';
    inp.oninput = () => {
      const v = Number(inp.value);
      valEl.textContent = `${v}${unit}`;
      onChange(v);
    };
    wrap.appendChild(top);
    wrap.appendChild(inp);
    return wrap;
  }

  function renderParamsPanel() {
    const panel = document.getElementById('pt-params-panel');
    if (!panel) return;
    panel.innerHTML = '';
    const cfg = activeCfg();

    // Trigger mode select
    const trigWrap = document.createElement('label');
    trigWrap.style.cssText = 'display:flex;flex-direction:column;gap:4px;font-size:0.78rem;color:var(--muted);';
    trigWrap.textContent = 'Trigger Preview';
    const trigSel = document.createElement('select');
    const trigOpts = ui.mode === 'poof'
      ? [['auto_fireball', 'Auto-Loop Fireball Volley'], ['continuous', 'Continuous Poof Only']]
      : [['patrol', 'Patrol (Walk + Skid + Jump/Land)'], ['stomp', 'Landing / Stomp (4 puffs)'], ['skid', 'Turn Skid (3 puffs)']];
    for (const [val, txt] of trigOpts) {
      const o = document.createElement('option');
      o.value = val;
      o.textContent = txt;
      if (cfg.triggerMode === val) o.selected = true;
      trigSel.appendChild(o);
    }
    trigSel.onchange = () => {
      cfg.triggerMode = trigSel.value;
      saveState();
      drawAll();
    };
    trigWrap.appendChild(trigSel);
    panel.appendChild(trigWrap);

    // Anim mode select
    const animWrap = document.createElement('label');
    animWrap.style.cssText = 'display:flex;flex-direction:column;gap:4px;font-size:0.78rem;color:var(--muted);';
    animWrap.textContent = 'Frame Animation';
    const animSel = document.createElement('select');
    for (const m of ANIM_MODES) {
      const o = document.createElement('option');
      o.value = m.id;
      o.textContent = m.label;
      if (cfg.animMode === m.id) o.selected = true;
      animSel.appendChild(o);
    }
    animSel.onchange = () => {
      cfg.animMode = animSel.value;
      cfg.presetId = 'custom';
      saveState();
      renderPills();
      drawAll();
    };
    animWrap.appendChild(animSel);
    panel.appendChild(animWrap);

    if (ui.mode === 'poof') {
      panel.appendChild(makeSlider('Particle Count', cfg.count, 2, 6, 1, '', v => { cfg.count = v; cfg.presetId = 'custom'; saveState(); }));
      panel.appendChild(makeSlider('Spread Radius', cfg.spread, 4, 24, 1, ' px', v => { cfg.spread = v; cfg.presetId = 'custom'; saveState(); }));
      panel.appendChild(makeSlider('Outward Speed', cfg.outSpeed, 0, 2.0, 0.25, ' px/f', v => { cfg.outSpeed = v; cfg.presetId = 'custom'; saveState(); }));
      panel.appendChild(makeSlider('Vertical Drift', cfg.vyDrift, -1.0, 1.0, 0.25, ' px/f', v => { cfg.vyDrift = v; cfg.presetId = 'custom'; saveState(); }));
      panel.appendChild(makeSlider('Lifetime', cfg.life, 8, 40, 1, ' f', v => { cfg.life = v; cfg.presetId = 'custom'; saveState(); }));
      panel.appendChild(makeSlider('Destabilize Delay', cfg.destabDelay, 0, 12, 1, ' f', v => { cfg.destabDelay = v; cfg.presetId = 'custom'; saveState(); }));
    } else {
      panel.appendChild(makeSlider('Initial Speed (vx)', cfg.vxInit, 0.5, 3.0, 0.5, ' px/f', v => { cfg.vxInit = v; cfg.presetId = 'custom'; saveState(); }));
      panel.appendChild(makeSlider('Air-Drag Decel (tmr <)', cfg.decelTmr, 0, 28, 1, ' f', v => { cfg.decelTmr = v; cfg.presetId = 'custom'; saveState(); }));
      panel.appendChild(makeSlider('Rise Cadence (1px / N f)', cfg.riseEvery, 0, 8, 1, ' f', v => { cfg.riseEvery = v; cfg.presetId = 'custom'; saveState(); }));
      panel.appendChild(makeSlider('Lifetime', cfg.life, 10, 40, 1, ' f', v => { cfg.life = v; cfg.presetId = 'custom'; saveState(); }));
      panel.appendChild(makeSlider('Spawn Spread', cfg.spread, 0, 12, 1, ' px', v => { cfg.spread = v; cfg.presetId = 'custom'; saveState(); }));
    }

    panel.appendChild(makeSlider('Swap/Flip Cadence', cfg.cadence, 2, 16, 1, ' f', v => { cfg.cadence = v; cfg.presetId = 'custom'; saveState(); }));
    panel.appendChild(makeSlider('Flicker Fade (< N f)', cfg.flicker, 0, 8, 1, ' f', v => { cfg.flicker = v; cfg.presetId = 'custom'; saveState(); }));
  }

  function renderEditorPalette() {
    const wrap = document.getElementById('pt-editor-palette');
    if (!wrap) return;
    wrap.innerHTML = '<span style="font-size:0.8rem;color:var(--muted);">Paint:</span>';
    const cfg = activeCfg();
    const colors = (PALS[cfg.palId] || PALS.pal3_cloud_white).colors;
    for (let i = 0; i < 4; i++) {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'filter-btn' + (ui.sbColor === i ? ' active' : '');
      b.style.cssText = 'display:inline-flex;align-items:center;gap:6px;padding:4px 9px;';
      const sw = document.createElement('span');
      sw.style.cssText = `width:12px;height:12px;border-radius:3px;border:1px solid #666;background:${i === 0 ? 'transparent' : rgbCss(colors[i])};`;
      b.appendChild(sw);
      b.appendChild(document.createTextNode(i === 0 ? '0 (Erase)' : String(i)));
      b.onclick = () => {
        ui.sbColor = i;
        renderEditorPalette();
      };
      wrap.appendChild(b);
    }
  }

  function renderEditorCanvas(canvasId, slot) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    const cell = 14;
    canvas.width = 8 * cell;
    canvas.height = 16 * cell;
    const ctx = canvas.getContext('2d');
    const cfg = activeCfg();
    const id = slot === 'main' ? cfg.mainId : cfg.fadeId;
    const pixels = getSpritePixels(ui.mode, slot, id);
    const colors = (PALS[cfg.palId] || PALS.pal3_cloud_white).colors;

    for (let y = 0; y < 16; y++) {
      for (let x = 0; x < 8; x++) {
        const c = pixels[y * 8 + x];
        ctx.fillStyle = c === 0 ? (((x + y) & 1) ? '#151923' : '#1b202d') : rgbCss(colors[c & 3]);
        ctx.fillRect(x * cell, y * cell, cell, cell);
      }
    }
    ctx.strokeStyle = 'rgba(255,255,255,0.08)';
    ctx.lineWidth = 1;
    for (let x = 1; x < 8; x++) {
      ctx.beginPath(); ctx.moveTo(x * cell + 0.5, 0); ctx.lineTo(x * cell + 0.5, 16 * cell); ctx.stroke();
    }
    for (let y = 1; y < 16; y++) {
      ctx.beginPath(); ctx.moveTo(0, y * cell + 0.5); ctx.lineTo(8 * cell, y * cell + 0.5); ctx.stroke();
    }
  }

  function bindEditor(canvasId, slot) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    let painting = false;
    let paintVal = 0;

    const applyAt = e => {
      const rect = canvas.getBoundingClientRect();
      const x = Math.floor(((e.clientX - rect.left) / rect.width) * 8);
      const y = Math.floor(((e.clientY - rect.top) / rect.height) * 16);
      if (x < 0 || x >= 8 || y < 0 || y >= 16) return;
      const cfg = activeCfg();
      const id = slot === 'main' ? cfg.mainId : cfg.fadeId;
      if (slot === 'fade' && id === 'same_as_main') return;
      const ed = ui.mode === 'poof'
        ? (slot === 'main' ? ui.editedPoofMain : ui.editedPoofFade)
        : (slot === 'main' ? ui.editedDustMain : ui.editedDustFade);
      const base = getSpritePixels(ui.mode, slot, id).slice();
      base[y * 8 + x] = paintVal;
      ed[id] = base;
      saveState();
      renderEditorCanvas(canvasId, slot);
      renderGrids();
      drawAll();
    };

    canvas.oncontextmenu = e => e.preventDefault();
    canvas.onpointerdown = e => {
      e.preventDefault();
      painting = true;
      paintVal = e.button === 2 ? 0 : ui.sbColor;
      canvas.setPointerCapture(e.pointerId);
      applyAt(e);
    };
    canvas.onpointermove = e => { if (painting) applyAt(e); };
    canvas.onpointerup = () => { painting = false; };
  }

  function renderSummary() {
    const el = document.getElementById('pt-active-summary');
    if (!el) return;
    const cfg = activeCfg();
    el.textContent = `${ui.mode === 'poof' ? 'Cloud Poof' : 'Movement Dust'} · Primary: ${cfg.mainId} · Fade: ${cfg.fadeId} · Anim: ${cfg.animMode}`;
  }

  function renderAllControls() {
    renderPills();
    renderGrids();
    renderParamsPanel();
    renderEditorPalette();
    renderEditorCanvas('pt-editor-main', 'main');
    renderEditorCanvas('pt-editor-fade', 'fade');
    renderSummary();
    drawAll();
  }

  function toAscii(pixels) {
    const rows = [];
    for (let y = 0; y < 16; y++) {
      let row = '';
      for (let x = 0; x < 8; x++) row += '.123'[pixels[y * 8 + x] & 3];
      rows.push(row);
    }
    return rows;
  }

  // Wire static controls
  document.querySelectorAll('[data-pt-mode]').forEach(btn => {
    btn.onclick = () => {
      ui.mode = btn.dataset.ptMode;
      ui.tick = 0;
      saveState();
      renderAllControls();
    };
  });

  const zoomSel = document.getElementById('pt-zoom');
  if (zoomSel) zoomSel.onchange = () => { ui.zoom = Number(zoomSel.value) || 4; drawAll(); };
  const speedSel = document.getElementById('pt-speed');
  if (speedSel) speedSel.onchange = () => { ui.fps = Number(speedSel.value) || 60; };
  const playBtn = document.getElementById('pt-play');
  if (playBtn) {
    playBtn.onclick = () => {
      ui.playing = !ui.playing;
      playBtn.textContent = ui.playing ? 'Pause' : 'Play';
    };
  }
  const stepBtn = document.getElementById('pt-step');
  if (stepBtn) {
    stepBtn.onclick = () => {
      ui.playing = false;
      if (playBtn) playBtn.textContent = 'Play';
      ui.tick++;
      drawAll();
    };
  }
  const replayBtn = document.getElementById('pt-replay');
  if (replayBtn) replayBtn.onclick = () => { ui.tick = 0; drawAll(); };
  const gridChk = document.getElementById('pt-grid');
  if (gridChk) gridChk.onchange = () => { ui.showGrid = gridChk.checked; drawAll(); };

  const copyMainBtn = document.getElementById('pt-copy-main-to-fade');
  if (copyMainBtn) {
    copyMainBtn.onclick = () => {
      const cfg = activeCfg();
      if (cfg.fadeId === 'same_as_main') {
        showToast('Select a Fade slot other than "(Reuse Primary)" first.');
        return;
      }
      const ed = ui.mode === 'poof' ? ui.editedPoofFade : ui.editedDustFade;
      ed[cfg.fadeId] = getSpritePixels(ui.mode, 'main', cfg.mainId).slice();
      saveState();
      renderAllControls();
      showToast('Copied Primary pixels into Fade slot.');
    };
  }

  const resetPxBtn = document.getElementById('pt-reset-pixels');
  if (resetPxBtn) {
    resetPxBtn.onclick = () => {
      if (ui.mode === 'poof') { ui.editedPoofMain = {}; ui.editedPoofFade = {}; }
      else { ui.editedDustMain = {}; ui.editedDustFade = {}; }
      saveState();
      renderAllControls();
      showToast('Reset edited pixels for active mode.');
    };
  }

  const resetModeBtn = document.getElementById('pt-reset-mode');
  if (resetModeBtn) {
    resetModeBtn.onclick = () => {
      if (ui.mode === 'poof') ui.poofCfg = Object.assign({}, defaultPoofCfg);
      else ui.dustCfg = Object.assign({}, defaultDustCfg);
      saveState();
      renderAllControls();
      showToast('Reset active mode parameters to defaults.');
    };
  }

  const copySpecBtn = document.getElementById('pt-copy-spec');
  if (copySpecBtn) {
    copySpecBtn.onclick = async () => {
      const cfg = activeCfg();
      const spec = {
        mode: ui.mode,
        config: cfg,
        primary_ascii_8x16: toAscii(getSpritePixels(ui.mode, 'main', cfg.mainId)),
        fade_ascii_8x16: toAscii(getSpritePixels(ui.mode, 'fade', cfg.fadeId)),
      };
      try {
        await navigator.clipboard.writeText(JSON.stringify(spec, null, 2));
        showToast('Copied spec (JSON + 8x16 ASCII) to clipboard.');
      } catch {
        showToast('Clipboard blocked — check console.');
      }
    };
  }

  bindEditor('pt-editor-main', 'main');
  bindEditor('pt-editor-fade', 'fade');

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
    ui.isActiveTab = Boolean(e.detail && e.detail.tab === 'particles');
    if (ui.isActiveTab) renderAllControls();
  });

  renderAllControls();
  requestAnimationFrame(loop);
})();
