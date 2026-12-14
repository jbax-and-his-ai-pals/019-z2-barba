"""Stamp build numbers on play/ artifacts and package flat .bps release zips."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import zipfile
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
_BUILD_SUFFIX_RE = re.compile(r'-b(\d+)$')
DEFAULT_REPO = 'jbax-and-his-ai-pals/019-z2-barba'
MANIFEST_PATH = ROOT / 'tools' / 'release_manifest.json'

PATCH_METADATA: dict[str, dict[str, str]] = {
    'barba': {
        'title': 'Zelda II: Barba Edition (Combined)',
        'base_rom': 'Zelda II: The Adventure of Link (USA PRG0)',
        'mapper': 'NES 2.0 Mapper 176 (FK23C)',
    },
    'barba-z2-mmc3': {
        'title': 'Zelda II: Barba Edition (Standalone MMC3)',
        'base_rom': 'Zelda II: The Adventure of Link (USA PRG0)',
        'mapper': 'Mapper 4 (MMC3)',
        'compat_mapper': 'Mapper 4 (MMC3)',
    },
    'waldo': {
        'title': "There's Barba!",
        'base_rom': "Where's Waldo? (USA)",
        'mapper': 'NES 2.0 Mapper 176',
        'compat_mapper': 'Mapper 4 (MMC3)',
    },
    'f13': {
        'title': 'Friday the 13th: Barba Edition',
        'base_rom': 'Friday the 13th (USA)',
        'mapper': 'Mapper 4 (MMC3)',
        'compat_mapper': 'Mapper 4 (MMC3)',
    },
    'feud': {
        'title': "Barba's Beef",
        'base_rom': 'Family Feud (USA)',
        'mapper': 'NES 2.0 Mapper 176',
        'compat_mapper': 'Mapper 4 (MMC3)',
    },
    'smb': {
        'title': 'Super Barba Bros.',
        'base_rom': 'Super Mario Bros. (World)',
        'mapper': 'NES 2.0 Mapper 176',
        'compat_mapper': 'Mapper 4 (MMC3)',
    },
    'dk': {
        'title': 'Barba Kong',
        'base_rom': 'Donkey Kong (USA / Rev A)',
        'mapper': 'NES 2.0 Mapper 176',
        'compat_mapper': 'Mapper 4 (MMC3)',
    },
    'duck': {
        'title': "Barba's Hunt",
        'base_rom': 'Duck Hunt (World)',
        'mapper': 'NES 2.0 Mapper 176',
        'compat_mapper': 'Mapper 4 (MMC3)',
    },
    'wheel': {
        'title': 'Wheel of Barba',
        'base_rom': 'Wheel of Fortune (USA)',
        'mapper': 'NES 2.0 Mapper 176',
        'compat_mapper': 'Mapper 4 (MMC3)',
    },
    'snake': {
        'title': 'Barba Snake',
        'base_rom': 'Zelda II: The Adventure of Link (USA PRG0)',
        'mapper': 'NES 2.0 Mapper 176',
        'compat_mapper': 'Mapper 4 (MMC3)',
    },
}


def _strip_build_suffix(stem: str) -> str:
    return _BUILD_SUFFIX_RE.sub('', stem)


def _extract_build_num(stem: str) -> int:
    match = _BUILD_SUFFIX_RE.search(stem)
    return int(match.group(1)) if match else -1


def _normalize_subgame_base(base: str) -> str:
    if base.endswith('-barba'):
        return base[:-len('-barba')]
    if base.endswith('-mmc3'):
        return base[:-len('-mmc3')] + '-compat'
    return base


def _stamp_dir(
    directory: Path,
    suffix: str,
    default_build: int,
    subgame_builds: dict[str, int] | None = None,
    *,
    only_bases: set[str] | None = None,
    normalize_legacy: bool = False,
    sha256_builds: dict[str, int] | None = None,
    resolved_builds: dict[str, int] | None = None,
) -> dict[str, int]:
    if not directory.is_dir():
        return {}
    by_base: dict[str, list[Path]] = {}
    for path in sorted(directory.iterdir()):
        if path.is_file() and path.suffix.lower() == suffix:
            base = _strip_build_suffix(path.stem)
            if normalize_legacy:
                base = _normalize_subgame_base(base)
            if only_bases is not None and base not in only_bases:
                continue
            by_base.setdefault(base, []).append(path)
    out_builds: dict[str, int] = {}
    for base, paths in by_base.items():
        # Prefer canonical un-numbered, then legacy un-numbered, then highest numeric build.
        unnumbered_canonical = [p for p in paths if p.stem == base]
        unnumbered_legacy = [p for p in paths if _extract_build_num(p.stem) == -1]
        if unnumbered_canonical:
            source = unnumbered_canonical[-1]
        elif unnumbered_legacy:
            source = unnumbered_legacy[-1]
        else:
            source = max(paths, key=lambda p: (_extract_build_num(p.stem), p.stem.startswith(f'{base}-b')))
        game_key = base.split('-', 1)[0]
        build_number: int | None = None
        if sha256_builds and suffix == '.nes':
            sha = hashlib.sha256(source.read_bytes()).hexdigest()
            build_number = sha256_builds.get(sha)
        if build_number is None and resolved_builds and base in resolved_builds:
            build_number = resolved_builds[base]
        if build_number is None:
            if subgame_builds and base in subgame_builds:
                build_number = subgame_builds[base]
            elif subgame_builds and game_key in subgame_builds:
                build_number = subgame_builds[game_key]
            elif sha256_builds and _extract_build_num(source.stem) >= 0:
                # Unrecorded content with no build of its own (e.g. an old
                # barba-z2-compat ROM): keep its number. Restamping it with the
                # current Z2 build would make a stale ROM look fresh.
                build_number = _extract_build_num(source.stem)
            else:
                build_number = default_build
        out_builds[base] = build_number
        target = directory / f'{base}-b{build_number}{suffix}'
        if source != target:
            if target.exists():
                target.unlink()
            source.rename(target)
        for stale in paths:
            if stale != source and stale != target and stale.exists():
                stale.unlink()
    return out_builds


def stamp_play_artifacts(
    root: Path,
    build_number: int,
    subgame_builds: dict[str, int] | None = None,
    sha256_builds: dict[str, int] | None = None,
) -> None:
    """Ensure all .nes and .bps files in play/, play/nes/, play/bps/, and play/compat/{nes,bps}/ carry -b<N>."""
    play_dir = root / 'play'
    for ext in ('.nes', '.bps'):
        _stamp_dir(play_dir, ext, build_number, only_bases={'barba'})
    nes_builds = _stamp_dir(
        play_dir / 'nes', '.nes', build_number, subgame_builds,
        normalize_legacy=True, sha256_builds=sha256_builds,
    )
    _stamp_dir(
        play_dir / 'bps', '.bps', build_number, subgame_builds,
        normalize_legacy=True, resolved_builds=nes_builds,
    )
    compat_builds = _stamp_dir(
        play_dir / 'compat' / 'nes', '.nes', build_number, subgame_builds,
        normalize_legacy=True, sha256_builds=sha256_builds,
    )
    _stamp_dir(
        play_dir / 'compat' / 'bps', '.bps', build_number, subgame_builds,
        normalize_legacy=True, resolved_builds=compat_builds,
    )


def _collect_dir_bps(bps_dir: Path) -> list[Path]:
    if not bps_dir.is_dir():
        return []
    by_base: dict[str, list[Path]] = {}
    for path in sorted(p for p in bps_dir.iterdir() if p.is_file() and p.suffix.lower() == '.bps'):
        by_base.setdefault(_strip_build_suffix(path.stem), []).append(path)
    out: list[Path] = []
    for k in sorted(by_base):
        paths = by_base[k]
        unnumbered = [p for p in paths if p.stem == k]
        out.append(unnumbered[-1] if unnumbered else max(paths, key=lambda p: _extract_build_num(p.stem)))
    return out


def collect_bps_groups(root: Path = ROOT, *, include_combined: bool = True) -> dict[str, list[Path]]:
    """Return .bps paths grouped into main, subgames, compat, and all."""
    play_dir = root / 'play'
    main_list: list[Path] = []
    if include_combined and play_dir.is_dir():
        barba_bps = [
            p for p in play_dir.iterdir()
            if p.is_file() and p.suffix.lower() == '.bps' and _strip_build_suffix(p.stem) == 'barba'
        ]
        if barba_bps:
            unnumbered = [p for p in barba_bps if p.stem == 'barba']
            main_list.append(unnumbered[-1] if unnumbered else max(barba_bps, key=lambda p: _extract_build_num(p.stem)))
    subgames_list = _collect_dir_bps(play_dir / 'bps')
    compat_list = _collect_dir_bps(play_dir / 'compat' / 'bps')
    return {
        'main': main_list,
        'subgames': subgames_list,
        'compat': compat_list,
        'all': [*main_list, *subgames_list, *compat_list],
    }


def collect_bps_files(root: Path = ROOT, *, include_combined: bool = True) -> list[Path]:
    """Return sorted .bps paths from play/barba*.bps, play/bps/*.bps, and play/compat/bps/*.bps (latest per base)."""
    groups = collect_bps_groups(root, include_combined=include_combined)
    return [*groups['main'], *sorted([*groups['subgames'], *groups['compat']], key=lambda p: _strip_build_suffix(p.stem))]


def build_flat_zip(out_path: Path, bps_files: list[Path]) -> Path:
    """Write a flat zip containing only the basename of each .bps file."""
    if not bps_files:
        raise FileNotFoundError('No .bps files found under play/, play/bps/, or play/compat/bps/')
    seen: dict[str, Path] = {}
    for path in bps_files:
        if path.name in seen:
            raise ValueError(f'Duplicate .bps filename {path.name}: {seen[path.name]} and {path}')
        seen[path.name] = path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        for path in bps_files:
            zf.write(path, arcname=path.name)
    return out_path


def build_public_flat_zip(out_path: Path, root: Path = ROOT) -> list[Path]:
    """Write the flat zip from public-safe patches only.

    The combined barba-b<N>.bps carries guest ROM literals, so it stays in
    play/ as a local artifact and never enters the flat zip. The same
    third-party-literal audit as --stage-release runs first.
    """
    bps_files = collect_bps_files(root, include_combined=False)
    audit_bps_no_third_party_literals(bps_files, root / 'roms')
    build_flat_zip(out_path, bps_files)
    return bps_files


def _display_path(path: Path) -> str:
    resolved = path.resolve()
    return str(resolved.relative_to(ROOT)) if resolved.is_relative_to(ROOT) else str(path)


def _zip_name(prefix: str, version: str | None, build_number: int | None) -> str:
    parts = [prefix]
    if version:
        parts.append(version)
    if build_number is not None:
        parts.append(f'b{build_number}')
    return f"{'-'.join(parts)}.zip"


def _patch_entry(path: Path, tier: str) -> dict[str, Any]:
    base = _strip_build_suffix(path.stem)
    if base in PATCH_METADATA or base == 'barba-z2-compat':
        game_key = 'barba-z2-mmc3' if base == 'barba-z2-compat' else base
        is_compat = tier == 'compat'
    else:
        game_key = base[:-len('-compat')] if base.endswith('-compat') else base
        is_compat = tier == 'compat' or base.endswith('-compat')
    meta = PATCH_METADATA.get(game_key, {})
    title = meta.get('title', game_key.upper())
    if is_compat and game_key != 'barba-z2-mmc3':
        title = f'{title} (MMC3 Compat)'
    mapper = meta.get('compat_mapper' if is_compat else 'mapper', 'Mapper 4 (MMC3)' if is_compat else 'NES 2.0 Mapper 176')
    return {
        'id': base,
        'game': game_key,
        'tier': tier,
        'title': title,
        'filename': path.name,
        'size_bytes': path.stat().st_size,
        'mapper': mapper,
        'base_rom': meta.get('base_rom', ''),
    }


def _extract_bps_literals(patch: bytes) -> bytes:
    """Return concatenated BPS1 mode-1 (TargetRead) literal bytes from a BPS patch."""
    if len(patch) < 16 or patch[:4] != b'BPS1':
        raise ValueError('Not a BPS1 patch')
    pos = 4
    def read_num() -> int:
        nonlocal pos
        res, shift = 0, 1
        while True:
            b = patch[pos]; pos += 1
            res += (b & 127) * shift
            if b & 128:
                return res
            shift <<= 7
            res += shift
    _, dst_sz, meta_sz = read_num(), read_num(), read_num()
    pos += meta_sz
    lits = bytearray()
    tgt_len = 0
    while tgt_len < dst_sz:
        act = read_num()
        ln, mode = (act >> 2) + 1, act & 3
        tgt_len += ln
        if mode == 1:
            lits.extend(patch[pos:pos + ln])
            pos += ln
        elif mode in (2, 3):
            read_num()
    return bytes(lits)


def audit_bps_no_third_party_literals(
    bps_paths: list[Path],
    roms_dir: Path,
    *,
    max_match_bytes: int = 256,
) -> None:
    """Verify staged public .bps patches contain zero third-party ROM literal runs."""
    if not roms_dir.is_dir():
        return
    roms = {p.stem: p.read_bytes()[16:] for p in sorted(roms_dir.glob('*.nes'))}
    if not roms:
        return
    for path in bps_paths:
        raw = path.read_bytes()
        if not raw.startswith(b'BPS1'):
            continue
        base = _strip_build_suffix(path.stem)
        own_rom = 'z2' if (base.startswith('barba') or base.split('-', 1)[0] == 'snake') else base.split('-', 1)[0]
        own_bytes = roms.get(own_rom, b'')
        lits = _extract_bps_literals(raw)
        for rname, rbytes in roms.items():
            if rname == own_rom:
                continue
            matched = 0
            for i in range(0, len(lits) - 64, 64):
                chunk = lits[i:i + 64]
                if len(set(chunk)) < 12:
                    continue
                if own_bytes and chunk in own_bytes:
                    continue
                if chunk in rbytes:
                    matched += 64
                    if matched > max_match_bytes:
                        raise ValueError(
                            f'Public BPS leak: {path.name} contains >{max_match_bytes}B of high-entropy '
                            f'literals from third-party ROM {rname}.nes'
                        )


def stage_release_assets(
    root: Path = ROOT,
    release_dir: Path | None = None,
    *,
    version: str | None = None,
    build_number: int | None = None,
    tag: str | None = None,
    repo: str = DEFAULT_REPO,
    published: bool = False,
    include_combined: bool = False,
) -> tuple[Path, dict[str, Any]]:
    """Copy individual .bps patches and build collection .zip archives in a release staging directory."""
    groups = collect_bps_groups(root, include_combined=include_combined)
    all_bps = groups['all']
    if not all_bps:
        raise FileNotFoundError('No .bps files found under play/, play/bps/, or play/compat/bps/')
    audit_bps_no_third_party_literals(all_bps, root / 'roms')

    resolved_tag = tag or version or (f'b{build_number}' if build_number is not None else 'dev')
    target_dir = release_dir or (root / 'dist' / f'release-{resolved_tag}')
    target_dir.mkdir(parents=True, exist_ok=True)

    # Copy individual .bps files flat into target_dir
    for path in all_bps:
        shutil.copy2(path, target_dir / path.name)

    # Build collection zips
    collection_specs = [
        ('all', 'Complete BPS Collection', 'Zelda II: Barba Edition + all standalone subgames (Flagship + MMC3 Compat).', 'barba-bps', groups['all']),
        ('subgames', 'Standalone Subgames', 'All 5 standalone Barba subgame .bps patches (Mapper 176).', 'barba-subgames-bps', groups['subgames']),
        ('compat', 'Standalone Subgames (Compat)', 'Universal Mapper 4 / MMC3 compatibility .bps patches for standalone subgames.', 'barba-compat-bps', groups['compat']),
    ]
    collections: list[dict[str, Any]] = []
    for cid, title, desc, prefix, files in collection_specs:
        if not files:
            continue
        zip_filename = _zip_name(prefix, version, build_number)
        zip_path = target_dir / zip_filename
        build_flat_zip(zip_path, files)
        collections.append({
            'id': cid,
            'title': title,
            'description': desc,
            'filename': zip_filename,
            'size_bytes': zip_path.stat().st_size,
            'file_count': len(files),
            'files': [p.name for p in files],
        })

    patches: list[dict[str, Any]] = []
    for tier in ('main', 'subgames', 'compat'):
        for path in groups[tier]:
            patches.append(_patch_entry(path, tier))

    manifest = {
        'repo': repo,
        'tag': resolved_tag,
        'version': version,
        'build_number': build_number,
        'published': published,
        'collections': collections,
        'patches': patches,
    }
    return target_dir, manifest


def write_release_manifest(manifest: dict[str, Any], path: Path = MANIFEST_PATH) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description='Create flat .bps zip(s) and stage GitHub release assets.')
    parser.add_argument('--out', type=Path, help='Output zip path (default: dist/barba-bps[-bN].zip)')
    parser.add_argument('--build-number', type=int, help='Stamp -b<N> on play/ artifacts and zip filename')
    parser.add_argument('--version', help='Optional release version tag, e.g. v2.0.0')
    parser.add_argument('--tag', help='GitHub release tag for manifest links (defaults to --version or b<N>)')
    parser.add_argument('--stage-release', action='store_true', help='Stage individual .bps files and collection .zips into dist/release-<tag>/')
    parser.add_argument('--release-dir', type=Path, help='Custom output directory for --stage-release')
    parser.add_argument('--write-manifest', action='store_true', help='Write tools/release_manifest.json for the dashboard')
    parser.add_argument('--publish', action='store_true', help='Mark tools/release_manifest.json as published=true')
    args = parser.parse_args()

    if args.publish and not args.stage_release and not args.write_manifest:
        if not MANIFEST_PATH.is_file():
            raise FileNotFoundError(f'No manifest found at {MANIFEST_PATH}; run with --stage-release --write-manifest first')
        manifest = json.loads(MANIFEST_PATH.read_text(encoding='utf-8'))
        manifest['published'] = True
        if args.tag:
            manifest['tag'] = args.tag
        write_release_manifest(manifest, MANIFEST_PATH)
        print(f'Marked {MANIFEST_PATH.relative_to(ROOT)} as published=true (tag={manifest.get("tag")})')
        return 0

    if args.build_number is not None:
        from build_history import (
            HISTORY_FILE,
            get_all_subgame_variant_build_numbers,
            get_subgame_sha256_builds,
        )
        subgame_builds = get_all_subgame_variant_build_numbers(HISTORY_FILE) if HISTORY_FILE.is_file() else None
        sha256_builds = get_subgame_sha256_builds(HISTORY_FILE) if HISTORY_FILE.is_file() else None
        stamp_play_artifacts(ROOT, args.build_number, subgame_builds, sha256_builds=sha256_builds)

    if args.stage_release or args.write_manifest:
        release_dir, manifest = stage_release_assets(
            ROOT,
            args.release_dir,
            version=args.version,
            build_number=args.build_number,
            tag=args.tag,
            published=args.publish,
        )
        print(f'Staged release assets in {release_dir.relative_to(ROOT) if release_dir.is_relative_to(ROOT) else release_dir}:')
        for col in manifest['collections']:
            print(f"  [zip] {col['filename']} ({col['file_count']} files, {col['size_bytes']:,} bytes)")
        for patch in manifest['patches']:
            print(f"  [bps] {patch['filename']} ({patch['size_bytes']:,} bytes)")
        if args.write_manifest:
            mpath = write_release_manifest(manifest, MANIFEST_PATH)
            print(f'Wrote {mpath.relative_to(ROOT)} (published={manifest["published"]}, tag={manifest["tag"]})')
        return 0

    out_path = args.out
    if out_path is None:
        out_path = ROOT / 'dist' / _zip_name('barba-bps', args.version, args.build_number)

    bps_files = build_public_flat_zip(out_path)
    print(f'Wrote {_display_path(out_path)} ({len(bps_files)} public .bps files, flat; combined barba BPS stays local in play/):')
    for path in bps_files:
        print(f'  {path.name} ({path.stat().st_size:,} bytes)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
