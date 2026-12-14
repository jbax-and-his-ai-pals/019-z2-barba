"""Build standalone Mapper 4 (MMC3) subgame ROMs into play/compat/nes/<game>-compat.nes."""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from bps import write_bps
from build_history import HISTORY_FILE, build_subgame_if_changed

ROOT = _TOOLS_DIR.parent
DEFAULT_OUT_DIR = ROOT / 'play' / 'compat' / 'nes'

# Subgames that run on standard Mapper 4 (MMC3) without FK23C ($5FF0/$5FF1) extensions.
MMC3_GAMES: tuple[str, ...] = (
    'dk',
    'duck',
    'f13',
    'feud',
    'smb',
    'snake',
    'waldo',
    'wheel',
)

FK23C_ONLY_GAMES: dict[str, str] = {}


def build_game_mmc3(game: str, out_dir: Path = DEFAULT_OUT_DIR) -> Path:
    """Build one subgame as a Mapper 4 (MMC3) ROM at <out_dir>/<game>-compat.nes."""
    if game not in MMC3_GAMES:
        reason = FK23C_ONLY_GAMES.get(game, 'unknown game')
        raise ValueError(f'{game!r} cannot be built as standard MMC3 ({reason})')

    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f'{game}-compat.nes'

    def _build_bytes(bnum: int) -> bytes:
        if game == 'dk':
            import pack_dk
            pack_dk.build_standalone(out_path, ROOT / 'roms/dk.nes', ROOT / 'roms/z2.nes', mapper='mmc3', build_number=bnum)
        elif game == 'duck':
            import pack_duck
            pack_duck.build_standalone(out_path, ROOT / 'roms/duck.nes', ROOT / 'roms/z2.nes', mapper='mmc3', build_number=bnum)
        elif game == 'f13':
            import f13_build
            built = f13_build.build(count_build=False, build_number=bnum, write_play=False)
            out_path.write_bytes(built.read_bytes())
        elif game == 'feud':
            import pack_feud
            pack_feud.build_standalone(
                out_path,
                ROOT / 'roms/feud.nes',
                ROOT / 'roms/z2.nes',
                ROOT / 'assets/barba.json',
                mapper='mmc3',
                build_number=bnum,
            )
        elif game == 'smb':
            import pack_smb
            pack_smb.build_standalone(out_path, ROOT / 'roms/smb.nes', ROOT / 'roms/z2.nes', mapper='mmc3', build_number=bnum)
        elif game == 'snake':
            import pack_snake
            pack_snake.build_standalone(out_path, ROOT / 'roms/z2.nes', mapper='mmc3', build_number=bnum)
        elif game == 'waldo':
            import build_waldo
            out_path.write_bytes(build_waldo.patch_waldo(build_number=bnum))
        elif game == 'wheel':
            import pack_wheel
            pack_wheel.build_standalone(out_path, ROOT / 'roms/wheel.nes', ROOT / 'roms/z2.nes', mapper='mmc3', build_number=bnum)
        return out_path.read_bytes()

    is_compat = (game != 'waldo') or ('compat' in out_path.as_posix())
    _build_num, rom, _changed = build_subgame_if_changed(
        HISTORY_FILE, game, 'mmc3', _build_bytes, out_path, compat=is_compat,
    )
    mapper_num = (rom[6] >> 4) | (rom[7] & 0xF0)
    if mapper_num != 4:
        raise AssertionError(f'{out_path}: expected Mapper 4 (MMC3), got Mapper {mapper_num}')
    bps_path = (
        ROOT / 'play' / 'compat' / 'bps' / f'{game}-compat.bps'
        if out_dir.resolve() == DEFAULT_OUT_DIR.resolve()
        else None
    )
    base_rom_name = 'z2.nes' if game == 'snake' else f'{game}.nes'
    write_bps(
        ROOT / 'roms' / base_rom_name,
        out_path,
        out_bps_path=bps_path,
        metadata=f'{game}-compat | Barba Edition (MMC3)',
    )
    return out_path


def build_z2_mmc3(out_dir: Path = DEFAULT_OUT_DIR) -> Path:
    """Build standalone Zelda II: Barba Edition as a Mapper 4 (MMC3) ROM at <out_dir>/barba-z2-compat-b<N>.nes."""
    import build as z2_build
    out_dir.mkdir(parents=True, exist_ok=True)
    z2_out = ROOT / 'build' / 'z2-mmc3'
    report = z2_build.build(
        ROOT / 'roms' / 'z2.nes',
        z2_out,
        ROOT / 'assets' / 'roar.wav',
        waldo_portal=False,
    )
    # Name the ROM with its own recorded build number and remove older copies,
    # so the launcher never picks a stale numbered compat Z2 ROM.
    stem = f"barba-z2-compat-b{report['build_number']}"

    def _replace(directory: Path, suffix: str, source: Path) -> Path:
        for old in [*directory.glob(f'barba-z2-compat*{suffix}'), *directory.glob(f'barba-z2-mmc3*{suffix}')]:
            old.unlink()
        target = directory / f'{stem}{suffix}'
        shutil.copyfile(source, target)
        return target

    out_path = _replace(out_dir, '.nes', z2_out / 'barba.nes')
    if out_dir.resolve() == DEFAULT_OUT_DIR.resolve():
        bps_dir = ROOT / 'play' / 'compat' / 'bps'
        bps_dir.mkdir(parents=True, exist_ok=True)
        _replace(bps_dir, '.bps', z2_out / 'barba.bps')
    return out_path


def build_all_mmc3(
    games: list[str] | None = None,
    out_dir: Path = DEFAULT_OUT_DIR,
    *,
    include_z2: bool = False,
) -> list[Path]:
    """Build all requested (or all supported) MMC3 subgame ROMs (and optionally standalone Z2) into out_dir."""
    targets = [] if (include_z2 and games is None) else (list(MMC3_GAMES) if not games else games)
    built = [build_game_mmc3(game, out_dir) for game in targets]
    if include_z2:
        built.append(build_z2_mmc3(out_dir))
    return built


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--game',
        action='append',
        choices=MMC3_GAMES,
        help='Subgame to build (repeatable; defaults to all MMC3-compatible subgames)',
    )
    parser.add_argument('--with-z2', action='store_true', help='Also build standalone barba-z2-compat-b<N>.nes/.bps')
    parser.add_argument('--z2-only', action='store_true', help='Only build standalone barba-z2-compat-b<N>.nes/.bps')
    parser.add_argument('--out-dir', type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()

    if args.z2_only:
        built = [build_z2_mmc3(args.out_dir)]
    else:
        built = build_all_mmc3(args.game, args.out_dir, include_z2=args.with_z2)
    for path in built:
        hdr = path.read_bytes()[:16]
        mapper_num = (hdr[6] >> 4) | (hdr[7] & 0xF0)
        prg_kb = hdr[4] * 16
        chr_kb = hdr[5] * 8
        nes2 = (hdr[7] & 0x0C) == 0x08
        chr_ram_kb = (64 << (hdr[11] & 0x0F)) // 1024 if nes2 and (hdr[11] & 0x0F) else 0
        chr_desc = f'{chr_kb}KB CHR-ROM' if chr_kb else f'{chr_ram_kb}KB CHR-RAM (NES 2.0)'
        print(f'  {path.relative_to(ROOT)}  Mapper {mapper_num}  {prg_kb}KB PRG  {chr_desc}')

    if not args.game:
        for game, reason in FK23C_ONLY_GAMES.items():
            print(f'  [skipped] {game}: Mapper 176 only ({reason})')


if __name__ == '__main__':
    main()
