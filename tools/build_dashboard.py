"""Standardized builder for both Barba Enterprise dashboard flavors.

Generates:
  - public (`web/index.html`): GitHub Pages presentation build (Flags & Showcase,
    Title Screens showcase, and 10 visual-only Vanilla vs. Modded subgame tabs).
  - local  (`web/local.html` + `web/local_state.js`, gitignored): Internal dev
    dashboard with Build State bar, CLI Build command, Title Screen Review
    (status/notes/export), 10 subgame showcase tabs, Where's Barba? Tile Tagger,
    Family Feud Cast, and Barba's Hunt Tiles / CHR Inspector.
"""
from __future__ import annotations

import argparse
import functools
import html
import http.server
import json
import re
import shutil
import sqlite3
import sys
from pathlib import Path
from typing import Any

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

import arcade_marquee_dashboard  # noqa: E402
import arcade_rugs_dashboard  # noqa: E402
import barrel_dashboard  # noqa: E402
import capture_subgame_previews  # noqa: E402
import double_fire_dashboard  # noqa: E402
import false_walls_dashboard  # noqa: E402
import fe_catalog  # noqa: E402
import feud_puzzles_dashboard  # noqa: E402
import ow_tiles_dashboard  # noqa: E402
import lava_fx_dashboard  # noqa: E402
import particles_dashboard  # noqa: E402
import snake_tiles_dashboard  # noqa: E402
import title_dashboard  # noqa: E402
import town_smoke_dashboard  # noqa: E402
import wheel_puzzles_dashboard  # noqa: E402
import wind_dashboard  # noqa: E402
import z2_strings_dashboard  # noqa: E402

ROOT = _TOOLS_DIR.parent
TEMPLATE_PATH = _TOOLS_DIR / "dashboard_template.html"
WEB_DIR = ROOT / "web"

SUBGAME_TABS: list[tuple[str, str]] = [
    (g["id"], g["tab_label"]) for g in capture_subgame_previews.SUBGAMES
]


def subgame_tabs_for_flavor(
    flavor: str, games: list[dict[str, Any]] | None = None
) -> list[dict[str, Any]]:
    """Return subgame tab metadata visible for `flavor` ('public' or 'local')."""
    if flavor not in ("public", "local"):
        raise ValueError(f"Unknown flavor: {flavor}")
    include_local = flavor == "local"
    payload = capture_subgame_previews.build_subgames_payload(
        include_local=include_local, games=games
    )
    return payload["games"]


def _subgame_tab_bucket(g: dict[str, Any]) -> int:
    """Order bucket: 0=published, 1=local active, 2=unfinished, 3=archived."""
    if g.get("archived"):
        return 3
    if g.get("unfinished"):
        return 2
    if g.get("visibility") == "local":
        return 1
    return 0


def _render_tab_button(
    data_tab: str,
    label: str,
    *,
    is_local: bool,
    is_archived: bool,
    is_unfinished: bool = False,
) -> str:
    cls = "tab-btn is-local-only" if is_local else "tab-btn"
    title_attr = ' title="Local only — not published on GitHub Pages"' if is_local else ""
    pill = '<span class="tab-local-pill">Local</span>' if is_local else ""
    unfinished_pill = '<span class="tab-unfinished-pill">Unfinished</span>' if is_unfinished else ""
    archived_pill = '<span class="tab-archived-pill">Archived</span>' if is_archived else ""
    return (
        f'      <button type="button" class="{cls}" data-tab="{data_tab}"{title_attr}>'
        f"{html.escape(label)}{pill}{unfinished_pill}{archived_pill}</button>"
    )


def _render_subgame_tab_button(g: dict[str, Any], include_local: bool) -> str:
    return _render_tab_button(
        f'sub-{g["id"]}',
        g["tab_label"],
        is_local=include_local and g.get("visibility") == "local",
        is_unfinished=include_local and bool(g.get("unfinished")),
        is_archived=include_local and bool(g.get("archived")),
    )


DEV_TABS: tuple[tuple[str, str, bool], ...] = (
    ("feudpuzzles", "Barba's Beef Puzzles", False),
    ("wheelpuzzles", "Wheel of Barba Puzzles", False),
    ("arcademarquee", "Arcade Marquee Strings", False),
    ("arcaderugs", "Arcade Room Lab", False),
    ("barrel", "Barrel Lab", True),
    ("doublefire", "Double Fireball Lab", True),
    ("z2strings", "Z2 String Review", True),
    ("owtiles", "Overworld Tiles Lab", False),
    ("particles", "Poof & Dust Lab", False),
    ("wind", "Wind Lab", False),
    ("lavafx", "Lava & Steam Lab", False),
    ("townsmoke", "Chimney Smoke Lab", False),
    ("falsewalls", "False Walls Lab", False),
    ("snaketiles", "Barba Snake Lab", False),
    ("waldo", "Where's Barba? Tile Tagger", True),
    ("feud", "Family Feud Cast", True),
    ("duck", "Barba's Hunt Tiles", True),
)


def render_subgame_tabs_html(flavor: str, games: list[dict[str, Any]] | None = None) -> str:
    include_local = flavor == "local"
    ordered_games = sorted(
        subgame_tabs_for_flavor(flavor, games=games),
        key=_subgame_tab_bucket,
    )
    return "\n".join(_render_subgame_tab_button(g, include_local) for g in ordered_games)


def render_workspace_tabs_html(flavor: str, games: list[dict[str, Any]] | None = None) -> str:
    include_local = flavor == "local"
    subgames = subgame_tabs_for_flavor(flavor, games=games)
    fe_label = "Barba Enterprise (Flags &amp; Seed)" if include_local else "Zelda 2"
    titles_label = "Title Screen Review" if include_local else "All Title Screens"

    pub_subgame_tabs = [
        _render_subgame_tab_button(g, include_local)
        for g in subgames
        if not include_local or _subgame_tab_bucket(g) == 0
    ]
    public_tabs = [
        '      <button type="button" class="tab-btn active" data-tab="overview">Overview</button>',
        '      <button type="button" class="tab-btn" data-tab="releases">Release Notes</button>',
        f'      <button type="button" class="tab-btn" data-tab="fe">{fe_label}</button>',
        *pub_subgame_tabs,
        f'      <button type="button" class="tab-btn" data-tab="titles">{titles_label}</button>',
    ]
    if not include_local:
        return "\n".join(public_tabs)

    local_active_tabs = [
        _render_subgame_tab_button(g, True)
        for g in subgames
        if _subgame_tab_bucket(g) == 1
    ]
    dev_active_tabs = [
        _render_tab_button(tab_id, label, is_local=True, is_archived=False)
        for tab_id, label, archived in DEV_TABS
        if not archived
    ]
    local_unfinished_tabs = [
        _render_subgame_tab_button(g, True)
        for g in subgames
        if _subgame_tab_bucket(g) == 2
    ]
    dev_archived_tabs = [
        _render_tab_button(tab_id, label, is_local=True, is_archived=True)
        for tab_id, label, archived in DEV_TABS
        if archived
    ]
    local_archived_tabs = [
        _render_subgame_tab_button(g, True)
        for g in subgames
        if _subgame_tab_bucket(g) == 3
    ]
    local_tabs = [
        p
        for p in (
            *local_active_tabs,
            *dev_active_tabs,
            *local_unfinished_tabs,
            *dev_archived_tabs,
            *local_archived_tabs,
        )
        if p
    ]
    pub_row = "\n".join([
        '      <section class="tab-group-card" aria-label="Public Showcase Tabs">',
        '        <div class="tab-group-title">Public Showcase Tabs</div>',
        '        <div class="tab-row" role="group" aria-label="Public Tabs">',
        *public_tabs,
        "        </div>",
        "      </section>",
    ])
    loc_row = "\n".join([
        '      <section class="tab-group-card tab-group-local" aria-label="Local-Only and Internal Dev Tabs">',
        '        <div class="tab-group-title">Local-Only &amp; Internal Dev Tabs</div>',
        '        <div class="tab-row tab-row-local" role="group" aria-label="Local &amp; Internal Tabs">',
        *local_tabs,
        "        </div>",
        "      </section>",
    ])
    return f"{pub_row}\n{loc_row}"


def render_subgame_views_html(flavor: str, games: list[dict[str, Any]] | None = None) -> str:
    views = [
        f'    <div id="view-sub-{g["id"]}" class="hidden"></div>'
        for g in subgame_tabs_for_flavor(flavor, games=games)
    ]
    return "\n".join(views)

PRESET_BAR_HTML = '<div class="preset-bar" id="presets"></div>'

CLI_ROW_HTML = """\
      <div class="row">
        <label for="cli-cmd">CLI Build</label>
        <input id="cli-cmd" class="mono" readonly>
        <button id="copy-cli" type="button">Copy CLI</button>
      </div>"""

SEED_FLAGSTRING_BOX_HTML = f"""\
    <section class="top-box" aria-label="Seed and Flagstring">
      <div class="row">
        <label for="seed-input">Seed</label>
        <input id="seed-input" class="mono" value="BARBA2026" style="max-width: 220px;">
        <button id="roll-seed" type="button">Roll Seed</button>
        <div class="filter-bar" style="margin-left: auto;">
          <span style="font-size:0.84rem;color:var(--muted)">Show:</span>
          <button type="button" class="filter-btn active" data-filter="all">All</button>
          <button type="button" class="filter-btn" data-filter="ready">Built &amp; Toggleable</button>
          <button type="button" class="filter-btn" data-filter="planned">Unbuilt / Planned</button>
        </div>
      </div>
      <div class="row">
        <label for="flagstring">Flagstring</label>
        <input id="flagstring" class="mono" spellcheck="false">
        <button id="apply-flagstring" type="button">Apply</button>
        <button id="copy-flagstring" class="primary" type="button">Copy Flags</button>
      </div>
{CLI_ROW_HTML}
      <div class="stats" id="stats"></div>
      <div class="toast" id="toast" role="status" aria-live="polite"></div>
    </section>"""

TITLES_EXPORT_HTML = """\
          <div style="margin-left:auto;display:flex;gap:8px;flex-wrap:wrap;">
            <button id="titles-copy-md" class="primary" type="button">Copy Feedback (Markdown)</button>
            <button id="titles-copy-json" type="button">Copy Feedback (JSON)</button>
          </div>"""

LOCAL_STATE_BAR_HTML = """\
    <section class="top-box local-state-bar" id="local-build-bar" aria-label="Current Local Build State" style="padding:10px 14px;margin-bottom:14px;gap:6px;">
      <div class="row" style="justify-content:space-between;">
        <div class="stats" id="local-build-stats">Loading local build state...</div>
        <a href="index.html" style="font-size:0.82rem;color:var(--cyan);text-decoration:none;">Open Public Presentation View &rarr;</a>
      </div>
    </section>"""

LOCAL_SCRIPTS_HTML = """\
  <script src="local_state.js"></script>
  <script src="nes_ppu.js"></script>
  <script src="local_z2_strings_data.js"></script>
  <script src="z2_strings_ui.js"></script>
  <script src="local_ow_tiles_data.js"></script>
  <script src="ow_tiles_ui.js"></script>
  <script src="local_arcade_rugs_data.js"></script>
  <script src="arcade_rugs_ui.js"></script>
  <script src="local_barrel_data.js"></script>
  <script src="barrel_ui.js"></script>
  <script src="local_double_fire_data.js"></script>
  <script src="double_fire_ui.js"></script>
  <script src="local_particles_data.js"></script>
  <script src="particles_ui.js"></script>
  <script src="local_wind_data.js"></script>
  <script src="wind_ui.js"></script>
  <script src="local_lava_fx_data.js"></script>
  <script src="lava_fx_ui.js"></script>
  <script src="local_smoke_data.js"></script>
  <script src="town_smoke_ui.js"></script>
  <script src="local_false_walls_data.js"></script>
  <script src="false_walls_ui.js"></script>
  <script src="waldo_tagger.js"></script>
  <script src="feud_cast_data.js"></script>
  <script src="feud_cast_ui.js"></script>
  <script src="local_feud_puzzles_data.js"></script>
  <script src="feud_puzzles_ui.js"></script>
  <script src="local_wheel_puzzles_data.js"></script>
  <script src="wheel_puzzles_ui.js"></script>
  <script src="local_arcade_marquee_data.js"></script>
  <script src="arcade_marquee_ui.js"></script>
  <script src="duck_tiles_data.js"></script>
  <script src="duck_tiles_ui.js"></script>
  <script src="local_snake_tiles_data.js"></script>
  <script src="snake_tiles_ui.js"></script>"""

LOCAL_STATE_RENDER_JS = """\
    // Internal Local Build State Bar
    (() => {
      const st = window.BARBA_LOCAL_STATE;
      const el = document.getElementById('local-build-stats');
      if (!st || !el) return;
      const bnum = st.build_number != null ? `#${st.build_number}` : 'n/a';
      const sha = st.sha256 ? st.sha256.slice(0, 12) : 'n/a';
      const ts = st.built_at || 'unknown';
      const wired = Array.isArray(st.wired_flags) ? st.wired_flags.join(', ') : '';
      const lo = st.local_only;
      let localHtml = '';
      if (lo && lo.total > 0) {
        const items = [...(lo.games || []), ...(lo.scenes || []), ...(lo.flags || []), ...(lo.titles || [])];
        const tip = items.join(', ').replace(/"/g, '&quot;');
        localHtml = `<span>Hidden from GitHub Pages: <span class="badge b-local" title="${tip}">${lo.total} local-only (${items.join(', ')})</span></span>`;
      }
      el.innerHTML =
        `<span>Latest Build: <strong>${bnum}</strong></span>` +
        `<span>SHA-256: <code>${sha}</code></span>` +
        `<span>Built: <strong>${ts}</strong></span>` +
        (wired ? `<span>Wired CLI Toggles: <strong>${wired}</strong></span>` : '') +
        localHtml;
    })();"""


def collect_local_only_inventory(
    subgames_payload: dict[str, Any] | None = None,
    catalog_payload_all: dict[str, Any] | None = None,
    titles_payload_all: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Summarize all items marked visibility='local' across dashboard surfaces."""
    sub_data = (
        capture_subgame_previews.build_subgames_payload(include_local=True)
        if subgames_payload is None
        else subgames_payload
    )
    fe_data = (
        fe_catalog.catalog_payload(include_local=True)
        if catalog_payload_all is None
        else catalog_payload_all
    )
    title_data = (
        title_dashboard.title_catalog_payload(include_local=True)
        if titles_payload_all is None
        else titles_payload_all
    )

    games: list[str] = []
    scenes: list[str] = []
    for g in sub_data.get("games", []):
        if g.get("visibility") == "local":
            games.append(g["id"])
        else:
            for sc in g.get("scenes", []):
                if sc.get("visibility") == "local":
                    scenes.append(f"{g['id']}/{sc['id']}")

    flags = [f["id"] for f in fe_data.get("flags", []) if f.get("visibility") == "local"]

    titles: list[str] = []
    for g in title_data.get("games", []):
        if g.get("visibility") == "local":
            titles.append(f"title:{g['id']}")
        else:
            for scr in g.get("screens", []):
                if scr.get("visibility") == "local":
                    titles.append(f"title:{g['id']}/{scr['id']}")

    total = len(games) + len(scenes) + len(flags) + len(titles)
    return {
        "games": games,
        "scenes": scenes,
        "flags": flags,
        "titles": titles,
        "total": total,
    }


def collect_local_state() -> dict[str, Any]:
    """Read current build-report.json and .build-history.sqlite3 if available."""
    state: dict[str, Any] = {
        "build_number": None,
        "sha256": None,
        "built_at": None,
        "wired_flags": list(fe_catalog.WIRED_FLAG_IDS),
        "flag_count": len(fe_catalog.FLAGS),
        "local_only": collect_local_only_inventory(),
    }
    report_path = ROOT / "build" / "build-report.json"
    if report_path.exists():
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
            state["build_number"] = report.get("build_number", state["build_number"])
            state["sha256"] = report.get("sha256") or report.get("rom_sha256")
            state["built_at"] = report.get("built_at") or report.get("timestamp")
        except (OSError, json.JSONDecodeError):
            pass

    history_db = ROOT / ".build-history.sqlite3"
    if history_db.exists():
        try:
            conn = sqlite3.connect(history_db)
            row = conn.execute(
                "SELECT build_number, sha256, built_at FROM builds ORDER BY build_number DESC LIMIT 1"
            ).fetchone()
            conn.close()
            if row:
                if state["build_number"] is None:
                    state["build_number"] = row[0]
                if not state["sha256"]:
                    state["sha256"] = row[1]
                if not state["built_at"]:
                    state["built_at"] = row[2]
        except sqlite3.Error:
            pass
    return state


def write_web_catalog(
    out_dir: Path | None = None, flavor: str = "all"
) -> list[Path]:
    target_dir = WEB_DIR if out_dir is None else out_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    if flavor in ("public", "all"):
        pub_payload = json.dumps(fe_catalog.catalog_payload(include_local=False), indent=2)
        pub_json = target_dir / "catalog.json"
        pub_js = target_dir / "catalog.js"
        pub_json.write_text(pub_payload + "\n", encoding="utf-8")
        pub_js.write_text(f"window.BARBA_FE_CATALOG = {pub_payload};\n", encoding="utf-8")
        written.extend([pub_json, pub_js])
    if flavor in ("local", "all"):
        loc_payload = json.dumps(fe_catalog.catalog_payload(include_local=True), indent=2)
        loc_js = target_dir / "local_catalog.js"
        loc_js.write_text(f"window.BARBA_FE_CATALOG = {loc_payload};\n", encoding="utf-8")
        written.append(loc_js)
    return written


RELEASE_MANIFEST_PATH = _TOOLS_DIR / "release_manifest.json"
DEFAULT_RELEASE_REPO = "jbax-and-his-ai-pals/019-z2-barba"


def load_release_manifest(path: Path = RELEASE_MANIFEST_PATH) -> dict[str, Any]:
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except (OSError, json.JSONDecodeError):
            pass
    return {
        "repo": DEFAULT_RELEASE_REPO,
        "tag": "",
        "published": False,
        "collections": [],
        "patches": [],
    }


def _fmt_bytes(size: int | None) -> str:
    if not size:
        return ""
    if size >= 1024 * 1024:
        return f"{size / (1024 * 1024):.2f} MB"
    return f"{max(1, round(size / 1024))} KB"


def _release_asset_url(repo: str, tag: str, filename: str) -> str:
    return f"https://github.com/{repo}/releases/download/{tag}/{filename}"


RELEASE_GAME_ORDER: tuple[str, ...] = ("waldo", "feud", "dk", "duck", "wheel")

RELEASE_GAME_SUMMARIES: dict[str, str] = {
    "barba": (
        "Full Zelda II: The Adventure of Link overhaul starring Barba (24\u00d748 dragon movement, "
        "5-shot diagonal fire breath, dragon spells, fleeing/burning townsfolk, and MMC3 scanline-IRQ "
        "scenery), plus all 5 crossover subgame ROM hacks accessible in-game with persistent rewards "
        "unlocked back in Hyrule."
    ),
    "waldo": (
        "Replaces Waldo with Barba across the postcard title, Wyrmling Skill Select cursor, fleeing and "
        "shouting crowds, The Subway maze (Barba, Link & Flame), and the Rocket Slots Moon ending. "
        "Completing it unlocks Barba's Waldo Hat & Glasses in Zelda II."
    ),
    "feud": (
        "Barba variants square off against Zelda II bosses, enemies, and villagers across randomized "
        "stage lineups, Z2 survey questions, ordinal FIRST\u2013FIFTH FEUD floor banners, and Fast Money."
    ),
    "dk": (
        "Lil' Barba climbs construction girders to rescue Princess Zelda from Big Bad Link, wielding "
        "Flame Fury dragon breath against Z2 Shields, Bombs, and Bubbles."
    ),
    "duck": (
        "Zelda II forest, grass, and desert biomes replace the meadow while flying villagers, Fokka, "
        "Octoroks, and Moas take flight\u2014plus smooth D-pad fireball bursts, Barba P-Bag catches, "
        "and Villainous Link laughs."
    ),
    "wheel": (
        "Full-body Barba hosts against Dark Link across Zelda II trivia puzzles, with custom Hyrule "
        "Palace Studios credits and 6 Zelda II bonus prizes."
    ),
}


RELEASE_BASE_ROM_HASHES: dict[str, dict[str, str]] = {
    "barba": {
        "crc32": "e3c788b0",
        "sha1": "353489a57f24a429572e76bd455bc51d821f7036",
        "sha256": "ad8c0fbcf092bf84b48e69fd3964eea4ed91bfe62abc352943d537979782680c",
    },
    "waldo": {
        "crc32": "e9d532af",
        "sha1": "caae9aa835c70d5ee3a376d9dcc461eb039a5df0",
        "sha256": "b0f637d804eeaf86946783323ed48e6a46617fc6190db30eb9ae4a83603bc305",
    },
    "feud": {
        "crc32": "e985fe6c",
        "sha1": "c346f0df6332e288fb4216ba320b2a6b91699668",
        "sha256": "a36c35369e58ceda939a45393587cb5ce5cb0e352de0ee158625eaeea0dff904",
    },
    "dk": {
        "crc32": "e40b593b",
        "sha1": "d8dfacbfec34cdc871d73c901811551fe1706923",
        "sha256": "f9f026fd3560eeb03be9f6d1efa329b4c71d562caf06d4a5a691e5342f8da8e6",
    },
    "duck": {
        "crc32": "4644085e",
        "sha1": "8e18068823635a115e2fc0925ff3bda209ec6a42",
        "sha256": "ca0d31e6f3aa70204fa5af67803c6533851a28fa48a133e15d772d3667fa675a",
    },
    "wheel": {
        "crc32": "f0359ee1",
        "sha1": "cbe5eaaf9a37c7f6e1e7dfcb79c48a50dee815d9",
        "sha256": "6bc57133445291f69874af4b7539b96906369a3c50e50512985b43147fbe1e17",
    },
}


RELEASE_TITLE_THUMBS: dict[str, str] = {
    "barba": "previews/titles/z2_modded_title.png",
    "waldo": "previews/titles/waldo_modded_title.png",
    "feud": "previews/titles/feud_modded_s1.png",
    "dk": "previews/titles/dk_modded_title.png",
    "duck": "previews/titles/duck_modded_title.png",
    "wheel": "previews/titles/wheel_modded_s2.png",
}


def _render_release_thumb_html(game_key: str, title: str) -> str:
    src = RELEASE_TITLE_THUMBS.get(game_key)
    if not src:
        return ""
    return (
        f'<img class="release-game-thumb" src="{html.escape(src)}" '
        f'alt="{html.escape(title)} title screen" width="256" height="240" loading="lazy">'
    )


def _render_base_rom_hashes_html(game_key: str) -> str:
    hashes = RELEASE_BASE_ROM_HASHES.get(game_key)
    if not hashes:
        return ""
    crc = html.escape(hashes["crc32"])
    sha1 = html.escape(hashes["sha1"])
    sha256 = html.escape(hashes["sha256"])
    return (
        '<details class="release-hashes">'
        f'<summary>Base ROM Checksums &middot; CRC32: <code>{crc}</code></summary>'
        '<div class="release-hashes-body">'
        f'<span>CRC32: <code>{crc}</code></span>'
        f'<span>SHA-1: <code>{sha1}</code></span>'
        f'<span>SHA-256: <code>{sha256}</code></span>'
        "</div>"
        "</details>"
    )


def _render_patch_dl_button(
    patch: dict[str, Any],
    *,
    label: str,
    repo: str,
    tag: str,
    published: bool,
    primary: bool = False,
    note: str = "",
) -> str:
    fname = str(patch.get("filename") or "")
    mapper = html.escape(str(patch.get("mapper") or ""))
    size_txt = _fmt_bytes(patch.get("size_bytes"))
    meta_parts = [p for p in (size_txt, mapper) if p]
    meta_html = (
        f'<span class="release-dl-meta">{" &middot; ".join(meta_parts)}</span>'
        if meta_parts
        else ""
    )
    note_html = (
        f'<span class="release-dl-note">{"<br>".join(html.escape(line) for line in note.splitlines())}</span>'
        if note
        else ""
    )
    cls = "release-dl-btn primary" if primary else "release-dl-btn"
    if published and fname:
        url = html.escape(_release_asset_url(repo, tag, fname))
        return (
            f'<a class="{cls}" href="{url}" title="{html.escape(fname)}">'
            f'<span class="release-dl-title">Download {html.escape(label)} &darr;</span>'
            f"{meta_html}"
            f"{note_html}"
            "</a>"
        )
    return (
        f'<span class="{cls} is-pending" aria-disabled="true" '
        f'title="Pending upload: {html.escape(fname)}">'
        f'<span class="release-dl-title">{html.escape(label)}</span>'
        f"{meta_html}"
        f"{note_html}"
        "</span>"
    )


def render_release_sections(
    manifest: dict[str, Any], is_local: bool
) -> tuple[str, str, str, str, str]:
    """Return (hero_combined_html, notice_html, downloads_html, local_note_html, base_rom_html) for Overview."""
    repo = str(manifest.get("repo") or DEFAULT_RELEASE_REPO)
    tag = str(manifest.get("tag") or "")
    published = bool(manifest.get("published")) and bool(tag)
    collections = manifest.get("collections") or []
    patches = manifest.get("patches") or []

    mapper_warning_html = (
        '<div class="overview-notice">'
        "<strong>&#9888; Warning &mdash; Barba 2.0 Mapper Change:</strong> "
        "Barba 2.0 moves from MMC1 to <strong>NES 2.0 Mapper 176 (FK23C)</strong>, "
        "which is not supported by older flash carts, EverDrives, or legacy emulators:"
        '<ul class="overview-notice-list">'
        "<li><strong>Newer emulators &amp; Mapper 176 hardware:</strong> "
        "Use the standard <code>.bps</code> patches (i.e. not compat).</li>"
        "<li><strong>Older flash carts, EverDrives &amp; legacy emulators:</strong> "
        "Use the <code>Compat .bps</code> patches.</li>"
        "</ul>"
        '<details class="release-hashes" style="margin-top:8px;">'
        "<summary>What&apos;s different in Compat?</summary>"
        '<div class="release-hashes-body">'
        "<span><strong>No in-game subgames or arcade portals:</strong> Rauru&apos;s Arcade and town Mini-Arcade houses are omitted (play the 5 standalone <code>Compat .bps</code> patches below instead).</span>"
        "<span><strong>No cross-game unlockable cosmetics:</strong> Subgame completion gear (Waldo Hat &amp; Glasses) is omitted.</span>"
        "<span><strong>Compact sampled audio:</strong> Uses shorter roar and shared-tail Game Over laugh samples instead of Mapper 176&apos;s full banked audio.</span>"
        "</div>"
        "</details>"
        "</div>"
    )

    if published:
        bnum = manifest.get("build_number")
        btxt = f" (Build #{bnum})" if bnum is not None else ""
        notice_html = (
            '<div class="overview-notice" style="background:rgba(46, 204, 113, 0.10);'
            'border-color:rgba(46, 204, 113, 0.42);">'
            f'<strong style="color:#6ee7b7;">Current Release: <code>{html.escape(tag)}</code>{html.escape(btxt)}</strong> '
            "&mdash; Download the combined ROM patch, individual subgame <code>.bps</code> / <code>-compat.bps</code> patches, "
            "or a full <code>.zip</code> bundle below, and apply to a clean headered USA ROM using Flips or RomPatcher.js.</div>"
            + mapper_warning_html
        )
    else:
        notice_html = mapper_warning_html

    hero_combined_html = (
        '<p class="overview-lead">'
        "Play as <strong>Barba</strong>, the Palace 6 dragon, across <em>Zelda II: The Adventure of Link</em>. "
        "Hyrule&apos;s map, palace order, and item gates remain familiar, while 24&times;48 dragon movement, "
        "five-shot diagonal fire breath, dragon spells, fleeing/burning townsfolk, animated scenery, and a "
        "playable crossover arcade transform how you explore."
        "</p>"
    )
    parts: list[str] = []

    main_patches = [
        p
        for p in patches
        if p.get("tier") == "main" or str(p.get("game") or "") in ("barba", "barba-z2", "barba-z2-mmc3")
    ]
    main_flagship = next((p for p in main_patches if not str(p.get("id", "")).endswith("-compat")), None)
    main_compat = next((p for p in main_patches if str(p.get("id", "")).endswith("-compat")), None)
    if main_flagship or main_compat:
        summary = html.escape(RELEASE_GAME_SUMMARIES["barba"])
        btn_list: list[str] = []
        if main_flagship:
            btn_list.append(
                _render_patch_dl_button(
                    main_flagship,
                    label=f"Combined .bps ({main_flagship.get('filename', '')})",
                    repo=repo,
                    tag=tag,
                    published=published,
                    primary=True,
                    note="Full flagship build with extras & all 5 subgames.",
                )
            )
        if main_compat:
            btn_list.append(
                _render_patch_dl_button(
                    main_compat,
                    label=f"Compat .bps ({main_compat.get('filename', '')})",
                    repo=repo,
                    tag=tag,
                    published=published,
                    note="For EverDrives & older emulators.\nContains fewer extras and no subgames.",
                )
            )
        compat_note_html = (
            ""
            if main_compat
            else '<div class="release-compat-note">Note: The combined multi-game ROM requires NES 2.0 Mapper 176 (no MMC3 compat build).</div>'
        )
        thumb_html = _render_release_thumb_html("barba", "Barba I - The Adventure of Barba")
        hero_combined_html = (
            '<div class="release-combined-card">'
            f"{thumb_html}"
            '<div class="release-combined-info">'
            "<h3>Main Game Patch</h3>"
            f"<p>{summary}</p>"
            f"{compat_note_html}"
            "</div>"
            f'<div class="release-game-actions">{"".join(btn_list)}</div>'
            "</div>"
        )

    sub_by_game: dict[str, dict[str, dict[str, Any]]] = {}
    for p in patches:
        tier = p.get("tier")
        if tier not in ("subgames", "compat"):
            continue
        gkey = str(p.get("game") or p.get("id") or "").removesuffix("-compat")
        if not gkey or gkey in ("barba", "barba-z2", "barba-z2-mmc3"):
            continue
        slot = "compat" if tier == "compat" else "flagship"
        sub_by_game.setdefault(gkey, {})[slot] = p

    if sub_by_game:
        ordered_keys = [k for k in RELEASE_GAME_ORDER if k in sub_by_game]
        for k in sorted(sub_by_game):
            if k not in ordered_keys:
                ordered_keys.append(k)
        parts.append('<section class="overview-releases" aria-label="Individual Standalone Subgames">')
        parts.append('<h2>Individual Standalone Subgames (.bps &amp; Compat .bps)</h2>')
        parts.append('<div class="release-game-list">')
        for gkey in ordered_keys:
            pair = sub_by_game[gkey]
            flagship = pair.get("flagship")
            compat = pair.get("compat")
            ref = flagship or compat
            raw_title = str(ref.get("title") or gkey.upper())
            if raw_title.endswith(" (MMC3 Compat)"):
                raw_title = raw_title[: -len(" (MMC3 Compat)")]
            title = html.escape(raw_title)
            base_rom = html.escape(str(ref.get("base_rom") or ""))
            changes = html.escape(RELEASE_GAME_SUMMARIES.get(gkey, ""))
            btns: list[str] = []
            if flagship:
                btns.append(
                    _render_patch_dl_button(
                        flagship,
                        label=f".bps ({flagship.get('filename', '')})",
                        repo=repo,
                        tag=tag,
                        published=published,
                    )
                )
            if compat:
                btns.append(
                    _render_patch_dl_button(
                        compat,
                        label=f"Compat .bps ({compat.get('filename', '')})",
                        repo=repo,
                        tag=tag,
                        published=published,
                    )
                )
            hashes = RELEASE_BASE_ROM_HASHES.get(gkey)
            if hashes:
                base_subcard_html = (
                    '<div class="release-base-subcard">'
                    '<div class="release-base-subcard-head">'
                    '<strong>Base ROM Verification</strong>'
                    f'<span class="release-base-subcard-rom">{base_rom or html.escape(gkey.upper())}</span>'
                    '<span class="release-base-subcard-spec">Headered iNES (<code>.nes</code>)</span>'
                    '</div>'
                    '<div class="release-base-subcard-hashes">'
                    f'<span>CRC32: <code>{html.escape(hashes["crc32"])}</code></span>'
                    f'<span>SHA-1: <code>{html.escape(hashes["sha1"])}</code></span>'
                    f'<span>SHA-256: <code>{html.escape(hashes["sha256"])}</code></span>'
                    '</div>'
                    '</div>'
                )
            else:
                base_subcard_html = ""
            thumb_html = _render_release_thumb_html(gkey, raw_title)
            changes_html = f'<p class="release-game-changes">{changes}</p>' if changes else ""
            subgame_tab_ids = {g["id"] for g in capture_subgame_previews.SUBGAMES}
            explore_html = (
                f'<button type="button" class="release-explore-btn" data-jump-tab="sub-{html.escape(gkey)}">View Showcase &rarr;</button>'
                if gkey in subgame_tab_ids
                else ""
            )
            parts.append(
                '<div class="release-game-row">'
                f"{thumb_html}"
                '<div class="release-game-info">'
                f'<div class="release-game-head"><strong>{title}</strong></div>'
                f"{changes_html}"
                "</div>"
                f"{base_subcard_html}"
                f'<div class="release-game-actions">{"".join(btns)}{explore_html}</div>'
                "</div>"
            )
        parts.append("</div>")
        parts.append("</section>")

    if collections:
        parts.append('<section class="overview-releases" aria-label="Combined Patch Bundles">')
        parts.append('<h2>Combined Patch Bundles (.zip)</h2>')
        parts.append('<div class="release-zips-grid">')
        for col in collections:
            fname = str(col.get("filename") or "")
            title = html.escape(str(col.get("title") or fname))
            desc = html.escape(str(col.get("description") or ""))
            fcount = col.get("file_count")
            size_txt = _fmt_bytes(col.get("size_bytes"))
            meta_bits = [f"<code>{html.escape(fname)}</code>"]
            if fcount:
                meta_bits.append(f"{int(fcount)} patches")
            if size_txt:
                meta_bits.append(size_txt)
            if published and fname:
                url = html.escape(_release_asset_url(repo, tag, fname))
                btn = f'<a class="btn-link primary" href="{url}" style="align-self:flex-start;">Download .zip &darr;</a>'
            else:
                btn = '<span class="btn-link is-pending" aria-disabled="true" title="Upload release assets to enable direct download" style="align-self:flex-start;">Pending Upload</span>'
            parts.append(
                '<div class="release-zip-card">'
                f"<div><h3>{title}</h3><p>{desc}</p></div>"
                f'<div class="release-meta">{" &middot; ".join(meta_bits)}</div>'
                f"{btn}"
                "</div>"
            )
        parts.append("</div>")
        parts.append("</section>")

    downloads_html = "\n".join(parts)

    if is_local:
        tag_hint = html.escape(tag or "v2.0.0")
        local_note_html = (
            '<div class="local-only-banner" id="overview-local-release" style="flex-direction:column;align-items:flex-start;gap:4px;">'
            '<span><strong>Local Release Packaging:</strong> <span class="local-sub">'
            '1) Stage individual <code>.bps</code> + collection <code>.zip</code>s: '
            f'<code>python tools/package_bps.py --build-number &lt;N&gt; --version {tag_hint} --stage-release --write-manifest</code>'
            '</span></span>'
            '<span class="local-sub">'
            f'2) Upload all files in <code>dist/release-{tag_hint}/</code> to GitHub Release <code>{tag_hint}</code> '
            f'(e.g. <code>gh release create {tag_hint} dist/release-{tag_hint}/* --title "Barba Edition {tag_hint}"</code>), '
            'then run <code>python tools/package_bps.py --publish</code> &amp; <code>python tools/build_dashboard.py</code>.'
            '</span></div>'
        )
    else:
        local_note_html = ""

    hashes = RELEASE_BASE_ROM_HASHES["barba"]
    base_rom_html = (
        '<div class="release-base-subcard" aria-label="Base ROM Verification">'
        '<div class="release-base-subcard-head">'
        '<strong>Base ROM Verification</strong>'
        '<span class="release-base-subcard-rom">Zelda II: The Adventure of Link (USA PRG0)</span>'
        '<span class="release-base-subcard-spec">Headered iNES (<code>.nes</code>) &middot; 262,160 bytes &middot; Mapper 1 (MMC1)</span>'
        '</div>'
        '<div class="release-base-subcard-hashes">'
        f'<span>CRC32: <code>{html.escape(hashes["crc32"])}</code></span>'
        f'<span>SHA-1: <code>{html.escape(hashes["sha1"])}</code></span>'
        f'<span>SHA-256: <code>{html.escape(hashes["sha256"])}</code></span>'
        '</div>'
        '</div>'
    )

    return hero_combined_html, notice_html, downloads_html, local_note_html, base_rom_html


def render_flavor(
    template: str,
    flavor: str,
    subgames: list[dict[str, Any]] | None = None,
    release_manifest: dict[str, Any] | None = None,
) -> str:
    if flavor not in ("public", "local"):
        raise ValueError(f"Unknown flavor: {flavor}")
    is_local = flavor == "local"
    manifest = load_release_manifest() if release_manifest is None else release_manifest
    hero_combined_card, release_notice, release_downloads, overview_local_note, base_rom_verification = render_release_sections(
        manifest, is_local
    )

    replacements = {
        "{{FLAVOR}}": flavor,
        "{{PAGE_TITLE}}": (
            "Zelda II: Barba Enterprise (Internal Dev) — Flags, Graphics & State"
            if is_local
            else "Barba I - The Adventure of Barba v2.0"
        ),
        "{{HEADER_TITLE}}": (
            "Zelda II: <span>Barba Enterprise</span>"
            if is_local
            else "Barba I - <span>The Adventure of Barba</span>"
        ),
        "{{HEADER_BADGE}}": (
            ' <span class="badge b-coupled" style="vertical-align:middle;margin-left:8px;">Internal Dev</span>'
            if is_local
            else ""
        ),
        "{{HEADER_SUBTITLE}}": (
            "Internal dev workspace — flag/seed builder, build state, title review, and graphics/tile iteration"
            if is_local
            else "version 2.0"
        ),
        "{{LOCAL_STATE_BAR}}": LOCAL_STATE_BAR_HTML if is_local else "",
        "{{HERO_COMBINED_CARD}}": hero_combined_card,
        "{{RELEASE_NOTICE}}": release_notice,
        "{{RELEASE_DOWNLOADS}}": release_downloads,
        "{{OVERVIEW_LOCAL_NOTE}}": overview_local_note,
        "{{BASE_ROM_VERIFICATION}}": base_rom_verification,
        "{{TAB_BAR_EXTRA_CLASS}}": " tab-bar-grouped" if is_local else "",
        "{{WORKSPACE_TABS}}": render_workspace_tabs_html(flavor, games=subgames),
        "{{SUBGAME_VIEWS}}": render_subgame_views_html(flavor, games=subgames),
        "{{PRESET_BAR}}": PRESET_BAR_HTML if is_local else "",
        "{{SEED_FLAGSTRING_BOX}}": SEED_FLAGSTRING_BOX_HTML if is_local else "",
        "{{TITLES_EXPORT_ACTIONS}}": TITLES_EXPORT_HTML if is_local else "",
        "{{CATALOG_JS}}": "local_catalog.js" if is_local else "catalog.js",
        "{{TITLE_DATA_JS}}": "local_title_review_data.js" if is_local else "title_review_data.js",
        "{{SUBGAMES_DATA_JS}}": "local_subgames_data.js" if is_local else "subgames_data.js",
        "{{DEV_SCRIPTS}}": LOCAL_SCRIPTS_HTML if is_local else "",
        "{{LOCAL_STATE_RENDER_JS}}": LOCAL_STATE_RENDER_JS if is_local else "",
    }
    out = template
    for key, val in replacements.items():
        if key not in out:
            raise ValueError(f"Template missing placeholder: {key}")
        out = out.replace(key, val)

    # Strip internal dev views (#view-waldo, #view-feud, #view-duck) and Waldo inline JS from public
    start_marker = "<!-- DEV_VIEWS_START -->"
    end_marker = "<!-- DEV_VIEWS_END -->"
    if start_marker in out and end_marker in out and not is_local:
        pre, rest = out.split(start_marker, 1)
        _, post = rest.split(end_marker, 1)
        out = pre + post

    waldo_start = "// DEV_WALDO_JS_START"
    waldo_end = "// DEV_WALDO_JS_END"
    if waldo_start in out and waldo_end in out and not is_local:
        pre, rest = out.split(waldo_start, 1)
        _, post = rest.split(waldo_end, 1)
        out = pre + post

    out = out.replace(start_marker, "").replace(end_marker, "")
    out = out.replace(waldo_start, "").replace(waldo_end, "")

    return out


def build_flavors(
    flavor: str = "all", refresh_catalog: bool = True, out_dir: Path | None = None
) -> list[Path]:
    target_dir = WEB_DIR if out_dir is None else out_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    if refresh_catalog:
        written.extend(write_web_catalog(out_dir=target_dir, flavor=flavor))
        written.extend(capture_subgame_previews.write_subgames_data_js(out_dir=target_dir, flavor=flavor))
        written.extend(title_dashboard.write_title_review_data_js(out_dir=target_dir, flavor=flavor))
        if flavor in ("local", "all"):
            written.append(z2_strings_dashboard.write_z2_strings_data_js(out_dir=target_dir))
            written.append(ow_tiles_dashboard.write_ow_tiles_data_js(out_dir=target_dir))
            written.append(double_fire_dashboard.write_double_fire_data_js(out_dir=target_dir))
            written.append(barrel_dashboard.write_barrel_data_js(out_dir=target_dir))
            written.append(particles_dashboard.write_particles_data_js(out_dir=target_dir))
            written.append(wind_dashboard.write_wind_data_js(out_dir=target_dir))
            written.append(lava_fx_dashboard.write_lava_fx_data_js(out_dir=target_dir))
            written.append(town_smoke_dashboard.write_town_smoke_data_js(out_dir=target_dir))
            written.append(false_walls_dashboard.write_false_walls_data_js(out_dir=target_dir))
            written.append(arcade_rugs_dashboard.write_arcade_rugs_data_js(out_dir=target_dir))
            written.append(feud_puzzles_dashboard.write_feud_puzzles_data_js(out_dir=target_dir))
            written.append(wheel_puzzles_dashboard.write_wheel_puzzles_data_js(out_dir=target_dir))
            written.append(arcade_marquee_dashboard.write_arcade_marquee_data_js(out_dir=target_dir))
            written.append(snake_tiles_dashboard.write_snake_tiles_data_js(out_dir=target_dir))
    template = TEMPLATE_PATH.read_text(encoding="utf-8")

    if flavor in ("public", "all"):
        pub_path = target_dir / "index.html"
        pub_path.write_text(render_flavor(template, "public"), encoding="utf-8")
        written.append(pub_path)

    if flavor in ("local", "all"):
        state_path = target_dir / "local_state.js"
        state_payload = json.dumps(collect_local_state(), indent=2)
        state_path.write_text(f"window.BARBA_LOCAL_STATE = {state_payload};\n", encoding="utf-8")
        written.append(state_path)

        loc_path = target_dir / "local.html"
        loc_path.write_text(render_flavor(template, "local"), encoding="utf-8")
        written.append(loc_path)

    return written


def collect_public_asset_paths(
    public_html: str,
    catalog_payload: dict[str, Any],
    subgames_payload: dict[str, Any],
    titles_payload: dict[str, Any],
) -> set[str]:
    """Return every relative `previews/...` asset referenced by the public build."""
    assets: set[str] = set()

    for f in catalog_payload.get("flags", []):
        prev = f.get("preview")
        if isinstance(prev, dict):
            for k in ("off", "on"):
                if prev.get(k):
                    assets.add(prev[k])
        aud = f.get("audio")
        if isinstance(aud, dict):
            for k in ("off_wav", "on_wav"):
                if aud.get(k):
                    assets.add(aud[k])

    for g in subgames_payload.get("games", []):
        for sc in g.get("scenes", []):
            for side in ("vanilla", "modded"):
                if isinstance(sc.get(side), dict) and sc[side].get("img"):
                    assets.add(sc[side]["img"])

    for g in titles_payload.get("games", []):
        for scr in g.get("screens", []):
            for side in ("vanilla", "ours"):
                if isinstance(scr.get(side), dict) and scr[side].get("img"):
                    assets.add(scr[side]["img"])

    for m in re.finditer(r"previews/[A-Za-z0-9_./-]+", public_html):
        assets.add(m.group(0))

    return assets


def stage_pages_bundle(out_dir: Path, web_dir: Path = WEB_DIR) -> Path:
    """Build a clean GitHub Pages bundle with zero local-only data, scripts, or previews."""
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    pub_html = render_flavor(template, "public")
    cat_pub = fe_catalog.catalog_payload(include_local=False)
    sub_pub = capture_subgame_previews.build_subgames_payload(include_local=False)
    tit_pub = title_dashboard.title_catalog_payload(include_local=False)

    (out_dir / "index.html").write_text(pub_html, encoding="utf-8")
    cat_json = json.dumps(cat_pub, indent=2)
    (out_dir / "catalog.json").write_text(cat_json + "\n", encoding="utf-8")
    (out_dir / "catalog.js").write_text(f"window.BARBA_FE_CATALOG = {cat_json};\n", encoding="utf-8")
    (out_dir / "subgames_data.js").write_text(
        f"window.BARBA_SUBGAMES_DATA = {json.dumps(sub_pub, indent=2)};\n",
        encoding="utf-8",
    )
    (out_dir / "title_review_data.js").write_text(
        f"window.TITLE_REVIEW_DATA = {json.dumps(tit_pub, indent=2)};\n",
        encoding="utf-8",
    )

    for script_name in ("subgames_ui.js", "title_review_ui.js", "release_notes_data.js", "release_notes_ui.js"):
        src_script = web_dir / script_name
        if src_script.is_file():
            shutil.copy2(src_script, out_dir / script_name)

    for rel_asset in sorted(collect_public_asset_paths(pub_html, cat_pub, sub_pub, tit_pub)):
        src_asset = web_dir / rel_asset
        if not src_asset.is_file():
            print(f"[warn] Missing referenced public asset: {src_asset}", file=sys.stderr)
            continue
        dest_asset = out_dir / rel_asset
        dest_asset.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_asset, dest_asset)

    return out_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Barba Enterprise public & local dashboard flavors")
    parser.add_argument("--flavor", choices=["public", "local", "all"], default="all")
    parser.add_argument("--no-catalog", action="store_true", help="Skip regenerating web/catalog.{json,js}")
    parser.add_argument("--stage-pages", type=Path, help="Write a minimal public-only GitHub Pages bundle to DIR")
    parser.add_argument("--serve", action="store_true", help="Serve web/ locally after building")
    parser.add_argument("--port", type=int, default=8765, help="Port for --serve (default 8765)")
    args = parser.parse_args()

    if args.stage_pages:
        staged = stage_pages_bundle(args.stage_pages)
        print(f"Staged public GitHub Pages bundle in {staged}")
        return

    written = build_flavors(flavor=args.flavor, refresh_catalog=not args.no_catalog)
    for p in written:
        try:
            print(f"Wrote {p.relative_to(ROOT)}")
        except ValueError:
            print(f"Wrote {p}")

    if args.serve:
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(WEB_DIR))
        server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler)
        print(f"Serving web/ at http://127.0.0.1:{args.port}/local.html (public: /index.html)")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
