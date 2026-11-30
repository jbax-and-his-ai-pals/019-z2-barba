(() => {
  const data = window.BARBA_RELEASE_NOTES;
  if (!data || !Array.isArray(data.releases)) return;

  const container = document.getElementById('view-releases');
  if (!container) return;

  let rendered = false;
  let isTabActive = !container.classList.contains('hidden');
  let activeVersion = 'all';
  let query = '';

  const activeCanvases = [];
  const imgCache = new Map();
  let lastTick = performance.now();
  let tickRaf = 0;

  const canvasObserver = ('IntersectionObserver' in window)
    ? new IntersectionObserver(entries => {
        for (const entry of entries) entry.target._vis = entry.isIntersecting;
      }, { rootMargin: '150px' })
    : null;

  function loadSheetImage(src) {
    if (!imgCache.has(src)) {
      const img = new Image();
      img.decoding = 'async';
      img.src = src;
      imgCache.set(src, img);
    }
    return imgCache.get(src);
  }

  function ensureTicking() {
    if (tickRaf || document.hidden || !isTabActive || activeCanvases.length === 0) return;
    lastTick = performance.now();
    tickRaf = requestAnimationFrame(tickCanvases);
  }

  function tickCanvases(now) {
    tickRaf = 0;
    if (document.hidden || !isTabActive) return;
    const dt = Math.min(0.1, (now - lastTick) / 1000);
    lastTick = now;

    for (let i = activeCanvases.length - 1; i >= 0; i--) {
      const item = activeCanvases[i];
      if (!item.cv.isConnected) {
        if (canvasObserver) canvasObserver.unobserve(item.cv);
        activeCanvases.splice(i, 1);
        continue;
      }
      if (item.cv._vis === false) continue;

      if (!item.img) item.img = loadSheetImage(item.src);
      if (!item.img.complete || item.img.naturalWidth === 0) continue;

      if (item.frames > 1) {
        item.acc += dt;
        const step = 1 / item.fps;
        if (item.acc >= step) {
          item.idx = (item.idx + Math.floor(item.acc / step)) % item.frames;
          item.acc %= step;
        }
      }

      if (item.idx !== item.drawnIdx) {
        const cols = Math.max(1, Math.floor(item.img.naturalWidth / item.w));
        const sx = (item.idx % cols) * item.w;
        const sy = Math.floor(item.idx / cols) * item.h;
        item.ctx.clearRect(0, 0, item.w, item.h);
        item.ctx.drawImage(item.img, sx, sy, item.w, item.h, 0, 0, item.w, item.h);
        item.drawnIdx = item.idx;
      }
    }

    if (activeCanvases.length > 0) {
      tickRaf = requestAnimationFrame(tickCanvases);
    }
  }

  document.addEventListener('visibilitychange', () => {
    if (!document.hidden && isTabActive) ensureTicking();
  });

  function esc(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function matchesQuery(item, groupTitle, rel, q) {
    if (!q) return true;
    const hay = `${rel.version} ${rel.title} ${groupTitle} ${item.name} ${item.text}`.toLowerCase();
    return hay.includes(q);
  }

  function render() {
    for (const item of activeCanvases) {
      if (canvasObserver) canvasObserver.unobserve(item.cv);
    }
    activeCanvases.length = 0;

    const q = query.trim().toLowerCase();
    const visibleReleases = data.releases.filter(
      r => activeVersion === 'all' || r.id === activeVersion
    );

    const filterBtns = [
      `<button type="button" class="filter-btn${activeVersion === 'all' ? ' active' : ''}" data-rn-ver="all">All Releases (${data.releases.length})</button>`,
      ...data.releases.map(r =>
        `<button type="button" class="filter-btn${activeVersion === r.id ? ' active' : ''}" data-rn-ver="${esc(r.id)}">${esc(r.version)}</button>`
      ),
    ].join('');

    let previewIdx = 0;
    const pendingPreviews = [];

    const cardsHtml = visibleReleases.map(rel => {
      const filteredGroups = rel.groups
        .map(g => ({
          title: g.title,
          preview: g.preview || null,
          items: g.items.filter(it => matchesQuery(it, g.title, rel, q)),
        }))
        .filter(g => g.items.length > 0);

      if (q && filteredGroups.length === 0) return '';

      const totalItems = filteredGroups.reduce((n, g) => n + g.items.length, 0);
      const tagsHtml = (rel.tags || [])
        .map(t => `<span class="rn-tag">${esc(t)}</span>`)
        .join('');

      const groupsHtml = filteredGroups.map(g => {
        let previewHtml = '';
        if (g.preview && g.preview.src) {
          const cid = `rn-cv-${previewIdx++}`;
          pendingPreviews.push({ cid, preview: g.preview });
          previewHtml = `
            <figure class="rn-preview">
              <canvas id="${cid}" class="nes-canvas rn-preview-canvas" width="${g.preview.w}" height="${g.preview.h}"></canvas>
              ${g.preview.caption ? `<figcaption>${esc(g.preview.caption)}</figcaption>` : ''}
            </figure>
          `;
        }
        return `
          <section class="rn-group">
            <div class="rn-group-head">
              <h3>${esc(g.title)}</h3>
              <span class="rn-count">${g.items.length}</span>
            </div>
            ${previewHtml}
            <ul class="rn-list">
              ${g.items.map(it => `<li><strong>${esc(it.name)}:</strong> ${esc(it.text)}</li>`).join('')}
            </ul>
          </section>
        `;
      }).join('');

      return `
        <article class="card rn-release" id="rn-${esc(rel.id)}">
          <div class="rn-release-head">
            <div class="rn-release-title-row">
              <span class="rn-version">${esc(rel.version)}</span>
              <h2>${esc(rel.title)}</h2>
              <span class="badge ${esc(rel.badgeClass || 'b-built')}">${esc(rel.status)}</span>
            </div>
            <div class="rn-release-meta">
              <span class="rn-date">${esc(rel.date)}</span>
              <span class="rn-count-pill">${totalItems} items</span>
              ${tagsHtml}
            </div>
          </div>
          <p class="rn-summary">${esc(rel.summary)}</p>
          <div class="rn-groups">${groupsHtml}</div>
        </article>
      `;
    }).filter(Boolean).join('');

    container.innerHTML = `
      <section class="top-box" aria-label="Release Notes Controls">
        <div class="row" style="justify-content:space-between;gap:12px;">
          <div class="filter-bar" id="rn-version-bar">${filterBtns}</div>
          <div class="row" style="gap:8px;">
            <label for="rn-search" style="min-width:auto;">Filter</label>
            <input id="rn-search" type="search" placeholder="Search features, spells, subgames..." value="${esc(query)}" style="min-width:240px;">
          </div>
        </div>
      </section>
      <div class="grid" style="margin-top:0;">
        ${cardsHtml || '<div class="card"><div style="color:var(--muted);">No release notes match that filter.</div></div>'}
      </div>
    `;

    for (const { cid, preview } of pendingPreviews) {
      const cv = document.getElementById(cid);
      if (!cv) continue;
      cv._vis = !canvasObserver;
      if (canvasObserver) canvasObserver.observe(cv);
      const ctx = cv.getContext('2d');
      ctx.imageSmoothingEnabled = false;
      activeCanvases.push({
        cv,
        ctx,
        src: preview.src,
        img: null,
        w: preview.w,
        h: preview.h,
        frames: Math.max(1, preview.frames || 1),
        fps: Math.max(1, preview.fps || 15),
        idx: 0,
        drawnIdx: -1,
        acc: 0,
      });
    }

    container.querySelectorAll('[data-rn-ver]').forEach(btn => {
      btn.onclick = () => {
        activeVersion = btn.dataset.rnVer;
        render();
      };
    });

    const searchInput = document.getElementById('rn-search');
    if (searchInput) {
      searchInput.oninput = e => {
        const pos = e.target.selectionStart;
        query = e.target.value;
        render();
        const nextInput = document.getElementById('rn-search');
        if (nextInput) {
          nextInput.focus();
          if (typeof pos === 'number') nextInput.setSelectionRange(pos, pos);
        }
      };
    }

    ensureTicking();
  }

  function ensureRendered() {
    if (!rendered) {
      rendered = true;
      render();
    } else {
      ensureTicking();
    }
  }

  window.addEventListener('barba:tab', e => {
    isTabActive = Boolean(e.detail && e.detail.tab === 'releases');
    if (isTabActive) {
      ensureRendered();
    } else {
      for (const item of activeCanvases) {
        item.img = null;
        item.drawnIdx = -1;
      }
      imgCache.clear();
    }
  });

  if (isTabActive) {
    ensureRendered();
  }
})();
