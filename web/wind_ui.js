(() => {
  const data = window.WIND_LAB_DATA;
  if (!data || !window.NesPpu) return;

  const STORAGE_KEY = 'barba_wind_lab_v2';
  const NES_PAL = data.nes_palette;
  const SCENES = {};
  const SCENE_META = {};
  for (const [id, raw] of Object.entries(data.scenes || {})) {
    SCENES[id] = window.NesPpu.decodeScene(raw);
    SCENE_META[id] = {
      label: raw.label || id,
      windDir: raw.wind_dir || -1,
      cloudMode: raw.cloud_mode || 'bg',
    };
  }

  const mainMap = new Map(data.parts.main.map(p => [p.id, p]));
  const fadeMap = new Map(data.parts.fade.map(p => [p.id, p]));
  const speedMap = new Map(data.speed_steps.map(s => [s.id, s]));
  const presetMap = new Map(data.presets.map(p => [p.id, p]));

  const SPR_CLOUD_Y = [56, 39, 89, 72];
  const SPR_CLOUD_X = [24, 128, 224, 336];
  const SPR_CLOUD_TILES = [0xC1, 0xC3, 0xC5];

  const defaultCfg = Object.assign({}, (presetMap.get('producer_multi') || data.presets[0]).cfg);

  function loadState() {
    try {
      const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}');
      return {
        sceneId: SCENES[parsed.sceneId] ? parsed.sceneId : 'wind_east_grass',
        refId: presetMap.has(parsed.refId) || parsed.refId === 'none' ? parsed.refId : 'producer_single',
        editedMain: parsed.editedMain && typeof parsed.editedMain === 'object' ? parsed.editedMain : {},
        editedFade: parsed.editedFade && typeof parsed.editedFade === 'object' ? parsed.editedFade : {},
        cfg: parsed.cfg && typeof parsed.cfg === 'object' ? parsed.cfg : null,
      };
    } catch {
      return {
        sceneId: 'wind_east_grass',
        refId: 'producer_single',
        editedMain: {},
        editedFade: {},
        cfg: null,
      };
    }
  }

  const saved = loadState();
  const ui = {
    sceneId: saved.sceneId,
    refId: saved.refId,
    zoom: 2,
    fps: 60,
    playing: true,
    showGrid: false,
    tick: 0,
    sbColor: 3,
    isActiveTab: false,
    editedMain: saved.editedMain,
    editedFade: saved.editedFade,
    cfg: Object.assign({}, defaultCfg, saved.cfg || {}),
  };

  function saveState() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({
        sceneId: ui.sceneId,
        refId: ui.refId,
        editedMain: ui.editedMain,
        editedFade: ui.editedFade,
        cfg: ui.cfg,
      }));
    } catch {}
  }

  const rgbCss = idx => {
    const [r, g, b] = NES_PAL[idx & 0x3F];
    return `rgb(${r},${g},${b})`;
  };

  function showToast(msg) {
    const el = document.getElementById('wd-toast');
    if (!el) return;
    el.textContent = msg;
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => { el.textContent = ''; }, 2400);
  }

  function getSpritePixels(slot, id) {
    if (slot === 'fade' && id === 'same_as_main') {
      return getSpritePixels('main', ui.cfg.mainId);
    }
    const ed = slot === 'main' ? ui.editedMain : ui.editedFade;
    if (Array.isArray(ed[id]) && ed[id].length === 128) return ed[id];
    const map = slot === 'main' ? mainMap : fadeMap;
    return (map.get(id) || map.values().next().value).pixels;
  }

  function sceneSpritePal(palSlot) {
    const sc = SCENES[ui.sceneId];
    if (!sc || !sc.palette) return [0x0F, 0x0F, 0x10, 0x30];
    const base = 16 + (palSlot & 3) * 4;
    return [sc.palette[0], sc.palette[base + 1], sc.palette[base + 2], sc.palette[base + 3]];
  }

  // Deterministic PRNG so side-by-side sims stay reproducible on Reseed
  function makeRng(seed) {
    let s = seed >>> 0;
    return () => {
      s = (s * 1664525 + 1013904223) >>> 0;
      return s / 4294967296;
    };
  }

  function createSim(seed) {
    return { motes: [], rng: makeRng(seed), subTick: 0, lastSpriteId: null };
  }

  let refSim = createSim(0x1337BEEF);
  let candSim = createSim(0x1337BEEF);

  function getActivePool(cfg) {
    if (cfg.poolMode && Array.isArray(cfg.poolIds) && cfg.poolIds.length) {
      const valid = cfg.poolIds.filter(id => mainMap.has(id));
      if (valid.length) return valid;
    }
    return [cfg.mainId];
  }

  function yRangeForBand(band) {
    if (band === 'high_sky') return [0x24, 0x5F];
    if (band === 'full') return [0x24, 0xB0];
    return [0x24, 0x93];
  }

  function stepSim(sim, cfg, windDir, frameTick) {
    // Move & age existing motes
    const alive = [];
    for (const m of sim.motes) {
      m.age++;
      if (m.age >= m.life) continue;
      m.sub += m.num;
      while (m.sub >= m.den) {
        m.sub -= m.den;
        m.x += windDir;
      }
      alive.push(m);
    }
    sim.motes = alive;

    const cad = Math.max(4, cfg.cadence | 0);
    if ((frameTick % cad) === 0 && sim.motes.length < (cfg.maxActive | 0)) {
      const [yMin, yMax] = yRangeForBand(cfg.yBand);
      const x = 8 + Math.floor(sim.rng() * (0xEF - 8));
      const y = yMin + Math.floor(sim.rng() * (yMax - yMin + 1));
      const life = (cfg.lifeMin | 0) + Math.floor(sim.rng() * ((cfg.lifeSpread | 0) + 1));

      let pool = getActivePool(cfg);
      if (cfg.noRepeat && pool.length > 1 && sim.lastSpriteId) {
        pool = pool.filter(id => id !== sim.lastSpriteId);
      }
      const spriteId = pool[Math.floor(sim.rng() * pool.length)] || cfg.mainId;
      sim.lastSpriteId = spriteId;

      const vFlip = Boolean(cfg.randomVFlip && sim.rng() < 0.5);
      let spdIdx = data.speed_steps.findIndex(s => s.id === cfg.speedId);
      if (spdIdx < 0) spdIdx = 2;
      if (cfg.speedJitter && spdIdx > 0 && sim.rng() < 0.5) spdIdx -= 1;
      const spd = data.speed_steps[spdIdx];

      sim.motes.push({ x, y, age: 0, life, sub: 0, spriteId, vFlip, num: spd.num, den: spd.den });
    }
  }

  function prewarmSims() {
    refSim = createSim(0x1337BEEF);
    candSim = createSim(0x1337BEEF);
    const meta = SCENE_META[ui.sceneId] || { windDir: -1 };
    const refPreset = presetMap.get(ui.refId);
    for (let t = 0; t < 180; t++) {
      if (refPreset) stepSim(refSim, refPreset.cfg, meta.windDir, t);
      stepSim(candSim, ui.cfg, meta.windDir, t);
    }
  }

  function computeLiveSkyScroll(baseSky, windDir, tick) {
    // AdvanceCloudDrift6: 1/16 px/frame. Decreasing sky_scroll_x moves East clouds right.
    const delta = Math.floor(tick / 16) * (windDir > 0 ? -1 : 1);
    return (baseSky + delta) & 0x1FF;
  }

  function emitWindOam(oam, motes, cfg, windDir) {
    const hFlip = windDir > 0 ? 0x40 : 0x00;
    const prio = cfg.behindBg ? 0x20 : 0x00;
    const pal = (cfg.palSlot | 0) & 3;
    const baseAttr = pal | hFlip | prio;
    const fadeOut = cfg.fadeOutFlicker | 0;
    const fadeIn = cfg.fadeInFlicker | 0;
    const fadePx = getSpritePixels('fade', cfg.fadeId);

    for (const m of motes) {
      const rem = m.life - m.age;
      if (fadeOut > 0 && rem <= fadeOut && (rem & 1)) continue;
      if (fadeIn > 0 && m.age < fadeIn && (m.age & 1)) continue;

      let dy = 0;
      if (cfg.waveMode === 'gentle_bob') {
        dy = Math.round(Math.sin(m.age * 0.14) * 2);
      } else if (cfg.waveMode === 'slight_down') {
        dy = Math.floor(m.age / 16);
      } else if (cfg.waveMode === 'slight_up') {
        dy = -Math.floor(m.age / 16);
      }

      let useFade = false;
      if (cfg.swapMode === 'last_half') useFade = m.age >= Math.floor(m.life / 2);
      else if (cfg.swapMode === 'last_quarter') useFade = rem <= Math.max(4, Math.floor(m.life / 4));

      const mainPx = getSpritePixels('main', m.spriteId || cfg.mainId);
      // Omit palColors so NesPpu uses the scene's real hardware PPU sprite palette!
      oam.push({
        y: m.y + dy,
        x: m.x & 0xFF,
        attr: baseAttr | (m.vFlip ? 0x80 : 0x00),
        pixels8x16: useFade ? fadePx : mainPx,
      });
    }
  }

  function renderWindCanvas(canvas, sim, cfgOrNull) {
    const sc = SCENES[ui.sceneId];
    if (!sc) return;
    const meta = SCENE_META[ui.sceneId] || { windDir: -1, cloudMode: 'bg' };
    const clipName = sc.clips.wind_idle ? 'wind_idle' : Object.keys(sc.clips)[0];
    const clip = sc.clips[clipName];
    const fIdx = ui.tick % clip.frames.length;
    const fr = clip.frames[fIdx];

    const liveSky = computeLiveSkyScroll(fr.sky_scroll_x || 0, meta.windDir, ui.tick);
    let oam = fr.oam.filter(s => s[4] !== 1);

    if (meta.cloudMode === 'sprite') {
      oam = oam.filter(s => s[4] < 10);
      for (let ci = 0; ci < 4; ci++) {
        const cy = SPR_CLOUD_Y[ci];
        const cx = SPR_CLOUD_X[ci];
        for (let ti = 0; ti < 3; ti++) {
          const sx = (cx + ti * 8 - liveSky) & 0x1FF;
          if (sx < 256) {
            oam.push([cy, SPR_CLOUD_TILES[ti], 0x23, sx]);
          }
        }
      }
    }

    if (cfgOrNull) {
      emitWindOam(oam, sim.motes, cfgOrNull, meta.windDir);
    }

    const frameOverride = meta.cloudMode === 'bg'
      ? Object.assign({}, fr, { sky_scroll_x: liveSky })
      : fr;

    window.NesPpu.renderFrame(canvas, sc, {
      clipName,
      frameIdx: fIdx,
      frame: frameOverride,
      oam,
      scale: ui.zoom,
      showGrid: ui.showGrid,
    });
  }

  function drawAll() {
    const refC = document.getElementById('wd-ref-preview');
    const candC = document.getElementById('wd-cand-preview');
    if (!refC || !candC) return;
    const refPreset = presetMap.get(ui.refId);
    renderWindCanvas(refC, refSim, refPreset ? refPreset.cfg : null);
    renderWindCanvas(candC, candSim, ui.cfg);
    renderTelemetry();
  }

  function chrPairsNeeded(cfg) {
    const pool = getActivePool(cfg);
    const hasFade = cfg.swapMode !== 'off' && cfg.fadeId !== 'same_as_main';
    return pool.length + (hasFade ? 1 : 0);
  }

  function renderTelemetry() {
    const el = document.getElementById('wd-active-summary');
    if (!el) return;
    const cfg = ui.cfg;
    const spd = speedMap.get(cfg.speedId) || speedMap.get('1_8');
    const pxPerSec = (spd.num / spd.den) * 60;
    const avgLife = (cfg.lifeMin | 0) + (cfg.lifeSpread | 0) * 0.5;
    const avgMotes = Math.min(cfg.maxActive | 0, avgLife / Math.max(4, cfg.cadence | 0));
    const glidePx = pxPerSec * (avgLife / 60);
    const pool = getActivePool(cfg);
    el.textContent =
      `Active: ${candSim.motes.length}/${cfg.maxActive} · Pool: ${pool.length} sprite${pool.length === 1 ? '' : 's'} ` +
      `(${chrPairsNeeded(cfg)} CHR pairs) · Avg onscreen: ${avgMotes.toFixed(2)} · ` +
      `Speed: ${pxPerSec.toFixed(1)} px/s (${(pxPerSec / 3.75).toFixed(1)}x clouds) · ` +
      `Glide: ~${glidePx.toFixed(1)} px`;
  }

  function draw8x16(ctx, pixels, colors, scale) {
    for (let y = 0; y < 16; y++) {
      const row = y * 8;
      for (let x = 0; x < 8; x++) {
        const c = pixels[row + x];
        if (c === 0) continue;
        ctx.fillStyle = rgbCss(colors[c & 3]);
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
    const sceneWrap = document.getElementById('wd-scene-pills');
    if (sceneWrap) {
      sceneWrap.innerHTML = '';
      for (const [id, meta] of Object.entries(SCENE_META)) {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'filter-btn' + (ui.sceneId === id ? ' active' : '');
        b.textContent = meta.label;
        b.onclick = () => {
          ui.sceneId = id;
          prewarmSims();
          saveState();
          renderAllControls();
        };
        sceneWrap.appendChild(b);
      }
    }

    const refWrap = document.getElementById('wd-ref-pills');
    if (refWrap) {
      refWrap.innerHTML = '';
      const opts = [
        { id: 'producer_single', label: 'Producer Single (2x1)' },
        { id: 'prev_b1333', label: 'Prev ROM (b1333)' },
        { id: 'cur_b1344', label: 'Current ROM (b1344)' },
        { id: 'none', label: 'No Wind (Sky Only)' },
      ];
      for (const o of opts) {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'filter-btn' + (ui.refId === o.id ? ' active' : '');
        b.textContent = o.label;
        b.onclick = () => {
          ui.refId = o.id;
          prewarmSims();
          saveState();
          renderAllControls();
        };
        refWrap.appendChild(b);
      }
    }

    const presetWrap = document.getElementById('wd-preset-pills');
    if (presetWrap) {
      presetWrap.innerHTML = '';
      for (const p of data.presets) {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'filter-btn';
        b.title = p.note;
        b.textContent = p.name;
        b.onclick = () => {
          ui.cfg = Object.assign({}, p.cfg);
          prewarmSims();
          saveState();
          renderAllControls();
          showToast(`Applied preset: ${p.name}`);
        };
        presetWrap.appendChild(b);
      }
    }
  }

  function renderPoolBar() {
    const bar = document.getElementById('wd-pool-bar');
    if (!bar) return;
    bar.innerHTML = '';
    const cfg = ui.cfg;

    const addChk = (label, checked, onChange) => {
      const lbl = document.createElement('label');
      lbl.style.cssText = 'display:inline-flex;align-items:center;gap:5px;font-size:0.78rem;color:var(--text);cursor:pointer;';
      const chk = document.createElement('input');
      chk.type = 'checkbox';
      chk.checked = Boolean(checked);
      chk.onchange = () => onChange(chk.checked);
      lbl.appendChild(chk);
      lbl.appendChild(document.createTextNode(label));
      bar.appendChild(lbl);
    };

    addChk('Random Sprite Pool', cfg.poolMode, v => {
      cfg.poolMode = v;
      saveState();
      renderAllControls();
    });
    addChk('Random V-Flip ($80)', cfg.randomVFlip, v => {
      cfg.randomVFlip = v;
      saveState();
      drawAll();
    });
    addChk('No Back-to-Back Repeat', cfg.noRepeat, v => {
      cfg.noRepeat = v;
      saveState();
    });
    addChk('Speed Jitter (-1 step)', cfg.speedJitter, v => {
      cfg.speedJitter = v;
      saveState();
    });

    const addQuickBtn = (label, onClick) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'filter-btn';
      b.textContent = label;
      b.onclick = onClick;
      bar.appendChild(b);
    };

    addQuickBtn('Producer 3', () => {
      cfg.poolMode = true;
      cfg.poolIds = ['prev_2x1_wisp', 'curl_4x2_wisp', 'streak_3x1_bright'];
      saveState();
      renderAllControls();
    });
    addQuickBtn('All', () => {
      cfg.poolMode = true;
      cfg.poolIds = data.parts.main.map(p => p.id);
      saveState();
      renderAllControls();
    });
    addQuickBtn('Only Selected', () => {
      cfg.poolMode = false;
      cfg.poolIds = [cfg.mainId];
      saveState();
      renderAllControls();
    });

    const badge = document.createElement('span');
    badge.style.cssText = 'margin-left:auto;font-size:0.76rem;color:var(--gold);';
    const pool = getActivePool(cfg);
    badge.textContent = `Pool: ${pool.length} enabled · ${chrPairsNeeded(cfg)} CHR pairs`;
    bar.appendChild(badge);
  }

  function renderGrids() {
    const colors = sceneSpritePal(ui.cfg.palSlot);
    const mainWrap = document.getElementById('wd-grid-main');
    const fadeWrap = document.getElementById('wd-grid-fade');
    if (!mainWrap || !fadeWrap) return;

    const poolSet = new Set(Array.isArray(ui.cfg.poolIds) ? ui.cfg.poolIds : [ui.cfg.mainId]);

    mainWrap.innerHTML = '';
    for (const item of data.parts.main) {
      const inPool = poolSet.has(item.id);
      const card = document.createElement('div');
      card.style.cssText = 'display:flex;flex-direction:column;align-items:center;gap:4px;';

      const chkLbl = document.createElement('label');
      chkLbl.style.cssText = 'display:inline-flex;align-items:center;gap:4px;font-size:0.72rem;color:' + (inPool ? 'var(--gold)' : 'var(--muted)') + ';cursor:pointer;';
      const chk = document.createElement('input');
      chk.type = 'checkbox';
      chk.checked = inPool;
      chk.onchange = () => {
        const cur = new Set(Array.isArray(ui.cfg.poolIds) ? ui.cfg.poolIds : [ui.cfg.mainId]);
        if (chk.checked) {
          cur.add(item.id);
          if (cur.size >= 2) ui.cfg.poolMode = true;
        } else if (cur.size > 1) {
          cur.delete(item.id);
        }
        ui.cfg.poolIds = Array.from(cur);
        saveState();
        renderAllControls();
      };
      chkLbl.appendChild(chk);
      chkLbl.appendChild(document.createTextNode('Pool'));
      card.appendChild(chkLbl);

      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'choice-tile' + (ui.cfg.mainId === item.id ? ' is-selected' : '');
      btn.title = item.note;
      btn.style.cssText = 'padding:6px 8px;min-width:84px;' + (inPool && ui.cfg.poolMode ? 'border-color:rgba(0,229,255,0.55);' : '');
      const c = document.createElement('canvas');
      renderThumb(c, getSpritePixels('main', item.id), colors);
      const lbl = document.createElement('span');
      lbl.className = 'choice-label';
      lbl.textContent = item.name;
      btn.appendChild(c);
      btn.appendChild(lbl);
      btn.onclick = () => {
        ui.cfg.mainId = item.id;
        saveState();
        renderAllControls();
      };
      card.appendChild(btn);
      mainWrap.appendChild(card);
    }

    fadeWrap.innerHTML = '';
    for (const item of data.parts.fade) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'choice-tile' + (ui.cfg.fadeId === item.id ? ' is-selected' : '');
      btn.title = item.note;
      btn.style.cssText = 'padding:6px 8px;min-width:84px;';
      const c = document.createElement('canvas');
      renderThumb(c, getSpritePixels('fade', item.id), colors);
      const lbl = document.createElement('span');
      lbl.className = 'choice-label';
      lbl.textContent = item.name;
      btn.appendChild(c);
      btn.appendChild(lbl);
      btn.onclick = () => {
        ui.cfg.fadeId = item.id;
        saveState();
        renderAllControls();
      };
      fadeWrap.appendChild(btn);
    }
  }

  function makeSelectParam(label, value, options, onChange) {
    const wrap = document.createElement('label');
    wrap.style.cssText = 'display:flex;flex-direction:column;gap:4px;font-size:0.78rem;color:var(--muted);';
    wrap.textContent = label;
    const sel = document.createElement('select');
    for (const o of options) {
      const opt = document.createElement('option');
      opt.value = o.id;
      opt.textContent = o.label;
      if (String(o.id) === String(value)) opt.selected = true;
      sel.appendChild(opt);
    }
    sel.onchange = () => onChange(sel.value);
    wrap.appendChild(sel);
    return wrap;
  }

  function makeRangeParam(label, value, min, max, step, unit, onChange) {
    const wrap = document.createElement('label');
    wrap.style.cssText = 'display:flex;flex-direction:column;gap:4px;font-size:0.78rem;color:var(--muted);';
    const top = document.createElement('div');
    top.style.cssText = 'display:flex;justify-content:space-between;';
    const nameSpan = document.createElement('span');
    nameSpan.textContent = label;
    const valSpan = document.createElement('strong');
    valSpan.style.color = 'var(--text)';
    valSpan.textContent = `${value}${unit}`;
    top.appendChild(nameSpan);
    top.appendChild(valSpan);
    const inp = document.createElement('input');
    inp.type = 'range';
    inp.min = min;
    inp.max = max;
    inp.step = step;
    inp.value = value;
    inp.oninput = () => {
      const v = Number(inp.value);
      valSpan.textContent = `${v}${unit}`;
      onChange(v);
    };
    wrap.appendChild(top);
    wrap.appendChild(inp);
    return wrap;
  }

  function renderParamsPanel() {
    const panel = document.getElementById('wd-params-panel');
    if (!panel) return;
    panel.innerHTML = '';
    const cfg = ui.cfg;

    panel.appendChild(makeSelectParam('Speed', cfg.speedId, data.speed_steps, v => {
      cfg.speedId = v;
      saveState();
      renderTelemetry();
      drawAll();
    }));

    panel.appendChild(makeRangeParam('Spawn Cadence', cfg.cadence, 8, 192, 4, 'f', v => {
      cfg.cadence = v;
      saveState();
      renderTelemetry();
    }));

    panel.appendChild(makeRangeParam('Max Simultaneous', cfg.maxActive, 1, 6, 1, '', v => {
      cfg.maxActive = v;
      saveState();
      renderTelemetry();
    }));

    panel.appendChild(makeRangeParam('Min Lifetime', cfg.lifeMin, 12, 160, 4, 'f', v => {
      cfg.lifeMin = v;
      saveState();
      renderTelemetry();
    }));

    panel.appendChild(makeRangeParam('Lifetime Spread', cfg.lifeSpread, 0, 63, 1, 'f', v => {
      cfg.lifeSpread = v;
      saveState();
      renderTelemetry();
    }));

    panel.appendChild(makeSelectParam('Vertical Wave', cfg.waveMode, [
      { id: 'none', label: 'None (Horizontal)' },
      { id: 'gentle_bob', label: 'Gentle Bob (±2 px)' },
      { id: 'slight_down', label: 'Slight Downward' },
      { id: 'slight_up', label: 'Slight Upward' },
    ], v => {
      cfg.waveMode = v;
      saveState();
      drawAll();
    }));

    panel.appendChild(makeSelectParam('Frame-2 Swap', cfg.swapMode, [
      { id: 'off', label: 'Off (Primary Only)' },
      { id: 'last_half', label: 'Last Half' },
      { id: 'last_quarter', label: 'Last Quarter' },
    ], v => {
      cfg.swapMode = v;
      saveState();
      drawAll();
    }));

    panel.appendChild(makeRangeParam('Fade-Out Flicker', cfg.fadeOutFlicker, 0, 12, 1, 'f', v => {
      cfg.fadeOutFlicker = v;
      saveState();
      drawAll();
    }));

    panel.appendChild(makeRangeParam('Fade-In Flicker', cfg.fadeInFlicker, 0, 12, 1, 'f', v => {
      cfg.fadeInFlicker = v;
      saveState();
      drawAll();
    }));

    panel.appendChild(makeSelectParam('OAM Priority', cfg.behindBg ? 'behind' : 'front', [
      { id: 'front', label: 'In Front of BG' },
      { id: 'behind', label: 'Behind BG ($20)' },
    ], v => {
      cfg.behindBg = (v === 'behind');
      saveState();
      drawAll();
    }));

    panel.appendChild(makeSelectParam('Hardware Sprite Pal', String(cfg.palSlot), [
      { id: '3', label: 'Pal 3 (Clouds / Sky)' },
      { id: '2', label: 'Pal 2' },
      { id: '1', label: 'Pal 1' },
      { id: '0', label: 'Pal 0 (Barba)' },
    ], v => {
      cfg.palSlot = Number(v);
      saveState();
      renderGrids();
      renderEditorPalette();
      renderEditorCanvas('wd-editor-main', 'main');
      renderEditorCanvas('wd-editor-fade', 'fade');
      drawAll();
    }));

    panel.appendChild(makeSelectParam('Spawn Y Band', cfg.yBand, [
      { id: 'sky_mid', label: 'Sky + Mid ($24..$93)' },
      { id: 'high_sky', label: 'High Sky ($24..$5F)' },
      { id: 'full', label: 'Full ($24..$B0)' },
    ], v => {
      cfg.yBand = v;
      saveState();
    }));
  }

  function renderEditorPalette() {
    const wrap = document.getElementById('wd-editor-palette');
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
      b.appendChild(document.createTextNode(c === 0 ? '0 (Clear)' : `${c} ($${(colors[c] & 0x3F).toString(16).toUpperCase().padStart(2, '0')})`));
      b.onclick = () => {
        ui.sbColor = c;
        renderEditorPalette();
      };
      wrap.appendChild(b);
    }
  }

  function renderEditorCanvas(canvasId, slot) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    const scale = 14;
    canvas.width = 8 * scale;
    canvas.height = 16 * scale;
    const ctx = canvas.getContext('2d');
    const colors = sceneSpritePal(ui.cfg.palSlot);
    const id = slot === 'main' ? ui.cfg.mainId : ui.cfg.fadeId;
    const pixels = getSpritePixels(slot, id);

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

  function bindEditor(canvasId, slot) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    let painting = false;
    let erase = false;
    const applyAt = e => {
      const id = slot === 'main' ? ui.cfg.mainId : ui.cfg.fadeId;
      if (slot === 'fade' && id === 'same_as_main') return;
      const rect = canvas.getBoundingClientRect();
      const x = Math.floor(((e.clientX - rect.left) / rect.width) * 8);
      const y = Math.floor(((e.clientY - rect.top) / rect.height) * 16);
      if (x < 0 || x >= 8 || y < 0 || y >= 16) return;
      const ed = slot === 'main' ? ui.editedMain : ui.editedFade;
      if (!Array.isArray(ed[id]) || ed[id].length !== 128) {
        ed[id] = getSpritePixels(slot, id).slice();
      }
      ed[id][y * 8 + x] = erase ? 0 : ui.sbColor;
      saveState();
      renderEditorCanvas(canvasId, slot);
      renderGrids();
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
    renderPoolBar();
    renderGrids();
    renderParamsPanel();
    renderEditorPalette();
    renderEditorCanvas('wd-editor-main', 'main');
    renderEditorCanvas('wd-editor-fade', 'fade');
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

  const zoomSel = document.getElementById('wd-zoom');
  if (zoomSel) zoomSel.onchange = () => { ui.zoom = Number(zoomSel.value) || 2; drawAll(); };
  const speedSel = document.getElementById('wd-speed');
  if (speedSel) speedSel.onchange = () => { ui.fps = Number(speedSel.value) || 60; };
  const playBtn = document.getElementById('wd-play');
  if (playBtn) {
    playBtn.onclick = () => {
      ui.playing = !ui.playing;
      playBtn.textContent = ui.playing ? 'Pause' : 'Play';
    };
  }
  const stepBtn = document.getElementById('wd-step');
  if (stepBtn) {
    stepBtn.onclick = () => {
      ui.playing = false;
      if (playBtn) playBtn.textContent = 'Play';
      const meta = SCENE_META[ui.sceneId] || { windDir: -1 };
      const refPreset = presetMap.get(ui.refId);
      if (refPreset) stepSim(refSim, refPreset.cfg, meta.windDir, ui.tick);
      stepSim(candSim, ui.cfg, meta.windDir, ui.tick);
      ui.tick++;
      drawAll();
    };
  }
  const reseedBtn = document.getElementById('wd-reseed');
  if (reseedBtn) {
    reseedBtn.onclick = () => {
      ui.tick = 0;
      prewarmSims();
      drawAll();
    };
  }
  const gridChk = document.getElementById('wd-grid');
  if (gridChk) gridChk.onchange = () => { ui.showGrid = gridChk.checked; drawAll(); };

  const copyMainBtn = document.getElementById('wd-copy-main-to-fade');
  if (copyMainBtn) {
    copyMainBtn.onclick = () => {
      if (ui.cfg.fadeId === 'same_as_main') {
        showToast('Select a Fade slot other than "(Reuse Primary)" first.');
        return;
      }
      ui.editedFade[ui.cfg.fadeId] = getSpritePixels('main', ui.cfg.mainId).slice();
      saveState();
      renderAllControls();
      showToast('Copied Primary pixels into Fade slot.');
    };
  }

  const resetPxBtn = document.getElementById('wd-reset-pixels');
  if (resetPxBtn) {
    resetPxBtn.onclick = () => {
      ui.editedMain = {};
      ui.editedFade = {};
      saveState();
      renderAllControls();
      showToast('Reset edited wind pixels.');
    };
  }

  const resetRomBtn = document.getElementById('wd-reset-rom');
  if (resetRomBtn) {
    resetRomBtn.onclick = () => {
      ui.cfg = Object.assign({}, defaultCfg);
      prewarmSims();
      saveState();
      renderAllControls();
      showToast('Reset candidate to Producer Multi-Pool.');
    };
  }

  const copySpecBtn = document.getElementById('wd-copy-spec');
  if (copySpecBtn) {
    copySpecBtn.onclick = async () => {
      const poolAscii = {};
      for (const id of getActivePool(ui.cfg)) {
        poolAscii[id] = toAscii(getSpritePixels('main', id));
      }
      const spec = {
        scene: ui.sceneId,
        config: ui.cfg,
        speed: speedMap.get(ui.cfg.speedId),
        chr_pairs_needed: chrPairsNeeded(ui.cfg),
        pool_ascii_8x16: poolAscii,
        primary_ascii_8x16: toAscii(getSpritePixels('main', ui.cfg.mainId)),
        fade_ascii_8x16: toAscii(getSpritePixels('fade', ui.cfg.fadeId)),
      };
      try {
        await navigator.clipboard.writeText(JSON.stringify(spec, null, 2));
        showToast('Copied Wind Lab spec (JSON + 8x16 ASCII) to clipboard.');
      } catch {
        showToast('Clipboard blocked — check console.');
      }
    };
  }

  bindEditor('wd-editor-main', 'main');
  bindEditor('wd-editor-fade', 'fade');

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
        const meta = SCENE_META[ui.sceneId] || { windDir: -1 };
        const refPreset = presetMap.get(ui.refId);
        if (refPreset) stepSim(refSim, refPreset.cfg, meta.windDir, ui.tick);
        stepSim(candSim, ui.cfg, meta.windDir, ui.tick);
        ui.tick++;
        drawAll();
      }
    } else {
      lastTs = ts;
    }
    requestAnimationFrame(loop);
  }

  window.addEventListener('barba:tab', e => {
    ui.isActiveTab = Boolean(e.detail && e.detail.tab === 'wind');
    if (ui.isActiveTab) renderAllControls();
  });

  prewarmSims();
  renderAllControls();
  requestAnimationFrame(loop);
})();
