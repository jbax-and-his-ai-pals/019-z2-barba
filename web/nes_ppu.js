/**
 * Shared Authentic NES 2C02 PPU Renderer for Barba Edition Dev Labs.
 *
 * Renders captured PPU scene bundles (`tools/ppu_scene.py`) with exact:
 *   - Horizontal-mirrored nametable + attribute table decoding
 *   - Per-scanline horizontal scroll splits (`ow_parallax_line`, `scanlineScrollDx`)
 *   - 8x16 OAM sprite compositing in index order with `$20` behind-BG priority
 *   - Live CHR bank swaps & per-tile `chrBgOverride` (e.g. `$9C/$9D` false-brick waves)
 */
(() => {
  const b64ToBytes = b64 => {
    const bin = atob(b64);
    const out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  };

  function decodeChr1KB(bytes) {
    const bank = new Uint8Array(64 * 64);
    for (let t = 0; t < 64; t++) {
      const off = t * 16;
      const dstBase = t * 64;
      for (let y = 0; y < 8; y++) {
        const p0 = bytes[off + y];
        const p1 = bytes[off + 8 + y];
        const rowOff = dstBase + y * 8;
        for (let x = 0; x < 8; x++) {
          const bit = 7 - x;
          bank[rowOff + x] = ((p0 >> bit) & 1) | (((p1 >> bit) & 1) << 1);
        }
      }
    }
    return bank;
  }

  function decodeScene(raw) {
    const nesPal = raw.nes_palette || [];
    const palRgba = new Uint32Array(64);
    for (let i = 0; i < 64; i++) {
      const [r, g, b] = nesPal[i] || [0, 0, 0];
      palRgba[i] = (255 << 24) | (b << 16) | (g << 8) | r;
    }

    const chrPool = (raw.chr_pool || []).map(b64 => decodeChr1KB(b64ToBytes(b64)));
    const clips = {};
    for (const [cname, cdata] of Object.entries(raw.clips || {})) {
      const baseNt = b64ToBytes(cdata.nametables);
      // Pre-compute cumulative nametables? Clips are short (~64-130 frames),
      // so we keep baseNt and apply patches on demand or cache per frame.
      clips[cname] = {
        nametables: baseNt,
        frames: cdata.frames || [],
        events: cdata.events || {},
      };
    }

    return {
      id: raw.id,
      label: raw.label,
      kind: raw.kind,
      palette: raw.palette || [],
      palRgba,
      chrPool,
      clips,
    };
  }

  function shiftTilePair16(tileL, tileR, rowShifts) {
    const outL = new Uint8Array(64);
    const outR = new Uint8Array(64);
    for (let y = 0; y < 8; y++) {
      const s = rowShifts[y] || 0;
      const rowOff = y * 8;
      for (let x = 0; x < 16; x++) {
        const srcX = ((x - s) % 16 + 16) % 16;
        const val = srcX < 8 ? tileL[rowOff + srcX] : tileR[rowOff + srcX - 8];
        if (x < 8) outL[rowOff + x] = val;
        else outR[rowOff + x - 8] = val;
      }
    }
    return { left: outL, right: outR };
  }

  function getBgTilePixels(scene, frame, tileId) {
    const bankIdx = frame.chr_map[tileId >> 6];
    const bank = scene.chrPool[bankIdx];
    const off = (tileId & 0x3F) * 64;
    return bank.subarray(off, off + 64);
  }

  function renderFrame(canvas, scene, opts = {}) {
    if (!canvas || !scene) return;
    const clipName = opts.clipName || Object.keys(scene.clips)[0];
    const clip = scene.clips[clipName];
    if (!clip || !clip.frames.length) return;
    const fIdx = Math.max(0, Math.min(clip.frames.length - 1, opts.frameIdx || 0));
    const fr = opts.frame || clip.frames[fIdx];

    const cropX = opts.cropX || 0;
    const cropY = opts.cropY !== undefined ? opts.cropY : 32;
    const cropW = opts.cropW || 256;
    const cropH = opts.cropH !== undefined ? opts.cropH : 192;
    const scale = opts.scale || 2;

    if (canvas.width !== cropW || canvas.height !== cropH) {
      canvas.width = cropW;
      canvas.height = cropH;
    }
    canvas.style.width = `${cropW * scale}px`;
    canvas.style.height = `${cropH * scale}px`;

    // Build effective nametable (base + patches up to fIdx, or explicit ntPatches)
    const nt = new Uint8Array(clip.nametables);
    if (opts.ntPatches) {
      for (const [off, val] of opts.ntPatches) nt[off] = val;
    } else {
      for (let i = 0; i <= fIdx; i++) {
        const patches = clip.frames[i].nt_patches;
        if (!patches) continue;
        for (let p = 0; p < patches.length; p++) {
          nt[patches[p][0]] = patches[p][1];
        }
      }
    }

    const ctx = canvas.getContext('2d');
    const img = ctx.createImageData(cropW, cropH);
    const out32 = new Uint32Array(img.data.buffer);
    const bgOpaque = new Uint8Array(cropW * cropH);
    const pal = opts.paletteOverride || scene.palette;
    const palRgba = scene.palRgba;
    const backdrop = palRgba[pal[0] & 0x3F];
    out32.fill(backdrop);

    const chrPool = scene.chrPool;
    const chrMap = fr.chr_map;
    const chrBgOverride = opts.chrBgOverride || null;
    const scrollX = fr.scroll_x | 0;
    const skyScrollX = fr.sky_scroll_x | 0;
    const owLine = fr.ow_parallax_line | 0;
    const scanlineDx = opts.scanlineScrollDx || null;

    // 1. Background nametable pass
    for (let sy = 0; sy < cropH; sy++) {
      const y = cropY + sy;
      let sxBase = (owLine > 32 && y < owLine) ? skyScrollX : scrollX;
      if (scanlineDx) sxBase += (scanlineDx(y) | 0);
      const ty = (y >> 3) & 31;
      const py = y & 7;
      const attrRow = (ty >> 2) * 8;
      const rowOut = sy * cropW;
      for (let sx = 0; sx < cropW; sx++) {
        const x = cropX + sx;
        const wx = (sxBase + x) & 0x1FF;
        const ntIdx = (wx >> 8) & 1;
        const tx = (wx >> 3) & 31;
        const px = wx & 7;
        const ntBase = ntIdx * 1024;
        const tileId = nt[ntBase + ty * 32 + tx];
        const attrByte = nt[ntBase + 960 + attrRow + (tx >> 2)];
        const shift = ((ty & 2) << 1) | (tx & 2);
        const palIdx = (attrByte >> shift) & 3;

        let c;
        if (chrBgOverride && chrBgOverride.has(tileId)) {
          c = chrBgOverride.get(tileId)[py * 8 + px];
        } else {
          const bank = chrPool[chrMap[tileId >> 6]];
          c = bank[((tileId & 0x3F) * 64) + py * 8 + px];
        }
        if (c !== 0) {
          bgOpaque[rowOut + sx] = 1;
          out32[rowOut + sx] = palRgba[pal[palIdx * 4 + c] & 0x3F];
        }
      }
    }

    // 2. 8x16 OAM sprite pass (index order 0..N-1, with $20 behind-BG priority)
    const oam = opts.oam || fr.oam || [];
    const sprDrawn = new Uint8Array(cropW * cropH);
    for (let i = 0; i < oam.length; i++) {
      const spr = oam[i];
      let oy, tile, attr, ox, customPx, customPal;
      if (Array.isArray(spr)) {
        oy = spr[0]; tile = spr[1]; attr = spr[2]; ox = spr[3];
      } else {
        oy = spr.y; tile = spr.tile; attr = spr.attr; ox = spr.x;
        customPx = spr.pixels8x16; customPal = spr.palColors;
      }
      const scrY = oy + 1;
      if (scrY >= cropY + cropH || scrY + 16 <= cropY) continue;
      if (ox >= cropX + cropW || ox + 8 <= cropX) continue;

      const hflip = (attr & 0x40) !== 0;
      const vflip = (attr & 0x80) !== 0;
      const behindBg = (attr & 0x20) !== 0;
      const palBase = 16 + (attr & 3) * 4;

      let topBank = null, topOff = 0, botBank = null, botOff = 0;
      if (!customPx) {
        const ptBase = (tile & 1) ? 4 : 0;
        const topTile = tile & 0xFE;
        const botTile = topTile + 1;
        topBank = chrPool[chrMap[ptBase + (topTile >> 6)]];
        topOff = (topTile & 0x3F) * 64;
        botBank = chrPool[chrMap[ptBase + (botTile >> 6)]];
        botOff = (botTile & 0x3F) * 64;
      }

      for (let py = 0; py < 16; py++) {
        const y = scrY + py;
        if (y < cropY || y >= cropY + cropH) continue;
        const sy = y - cropY;
        const srcPy = vflip ? (15 - py) : py;
        const rowOut = sy * cropW;
        const tileRow = (srcPy & 7) * 8;
        const bank = !customPx ? (srcPy >= 8 ? botBank : topBank) : null;
        const tOff = !customPx ? ((srcPy >= 8 ? botOff : topOff) + tileRow) : (srcPy * 8);

        for (let px = 0; px < 8; px++) {
          const x = ox + px;
          if (x < cropX || x >= cropX + cropW) continue;
          const sx = x - cropX;
          const pIdx = rowOut + sx;
          if (sprDrawn[pIdx]) continue;
          const srcPx = hflip ? (7 - px) : px;
          const c = customPx ? (customPx[tOff + srcPx] & 3) : bank[tOff + srcPx];
          if (c === 0) continue;
          sprDrawn[pIdx] = 1;
          if (behindBg && bgOpaque[pIdx]) continue;
          const colorIdx = customPal ? customPal[c] : pal[palBase + c];
          out32[pIdx] = palRgba[colorIdx & 0x3F];
        }
      }
    }

    ctx.putImageData(img, 0, 0);

    // 3. Optional tile highlight overlay (e.g. False Walls Lab $9C/$9D)
    if (opts.highlightTiles && opts.highlightTiles.size > 0) {
      ctx.save();
      ctx.strokeStyle = 'rgba(0, 229, 255, 0.85)';
      ctx.lineWidth = 1;
      for (let sy = 0; sy < cropH; sy += 8) {
        const y = cropY + sy;
        const ty = (y >> 3) & 31;
        const sxBase = (owLine > 32 && y < owLine) ? skyScrollX : scrollX;
        const xOff = sxBase & 7;
        for (let sx = -xOff; sx < cropW; sx += 8) {
          const wx = (sxBase + sx) & 0x1FF;
          const ntIdx = (wx >> 8) & 1;
          const tx = (wx >> 3) & 31;
          const tileId = nt[ntIdx * 1024 + ty * 32 + tx];
          if (opts.highlightTiles.has(tileId)) {
            ctx.strokeRect(sx + 0.5, sy + 0.5, 7, 7);
          }
        }
      }
      ctx.restore();
    }

    if (opts.showGrid) {
      ctx.save();
      ctx.strokeStyle = 'rgba(255, 255, 255, 0.12)';
      ctx.lineWidth = 1;
      for (let x = 0; x <= cropW; x += 8) {
        ctx.beginPath(); ctx.moveTo(x + 0.5, 0); ctx.lineTo(x + 0.5, cropH); ctx.stroke();
      }
      for (let y = 0; y <= cropH; y += 8) {
        ctx.beginPath(); ctx.moveTo(0, y + 0.5); ctx.lineTo(cropW, y + 0.5); ctx.stroke();
      }
      ctx.restore();
    }
  }

  window.NesPpu = {
    decodeScene,
    shiftTilePair16,
    getBgTilePixels,
    renderFrame,
  };
})();
