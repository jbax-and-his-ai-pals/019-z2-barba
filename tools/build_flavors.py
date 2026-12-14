"""Build secondary custom-mapper Zelda II: Barba Edition flavors (MMC3x #3840 and MMCX #3841)."""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from bps import write_bps
import build as z2_build

ROOT = _TOOLS_DIR.parent
DEFAULT_PLAY_DIR = ROOT / 'play' / 'flavors'

FLAVORS: dict[str, dict] = {
    'mmc3x': {
        'mapper': 3840,
        'title': 'MMC3x',
        'cmd_name': 'Play Barba MMC3x.cmd',
    },
    'mmcx': {
        'mapper': 3841,
        'title': 'MMCX',
        'cmd_name': 'Play Barba MMCX.cmd',
    },
}


def to_nes2_header(orig_hdr: bytes, mapper: int) -> bytes:
    """Convert an iNES 1.0 MMC3 header to NES 2.0 with the given mapper ID and 8 KB battery WRAM."""
    if len(orig_hdr) != 16 or orig_hdr[:4] != b'NES\x1a':
        raise ValueError('Expected 16-byte iNES header')
    hdr = bytearray(orig_hdr)
    hdr[6] = ((mapper & 0x0F) << 4) | (orig_hdr[6] & 0x0F)
    hdr[7] = (mapper & 0xF0) | 0x08  # NES 2.0 identifier bits 3..2 = 10b
    hdr[8] = (mapper >> 8) & 0x0F
    hdr[9] = 0x00
    hdr[10] = 0x70  # 8 KB battery-backed PRG-NVRAM (64 << 7 = 8192)
    hdr[11] = 0x00  # CHR-ROM only
    hdr[12] = 0x00  # NTSC
    hdr[13] = 0x00
    hdr[14] = 0x00
    hdr[15] = 0x00
    return bytes(hdr)


def read_mapper_id(hdr: bytes) -> int:
    """Decode iNES 1.0 or NES 2.0 mapper ID from a 16-byte header."""
    base = (hdr[6] >> 4) | (hdr[7] & 0xF0)
    if (hdr[7] & 0x0C) == 0x08:
        return base | ((hdr[8] & 0x0F) << 8)
    return base


def write_flavor_cmd(flavor: str, play_dir: Path = DEFAULT_PLAY_DIR) -> Path:
    """Write a Windows launcher .cmd for the flavor using .tools/mesen-custom/Mesen.exe."""
    spec = FLAVORS[flavor]
    cmd_dir = play_dir / 'cmd'
    cmd_dir.mkdir(parents=True, exist_ok=True)
    cmd_path = cmd_dir / spec['cmd_name']
    lines = [
        '@echo off',
        'setlocal EnableExtensions',
        'for %%I in ("%~dp0..\\..\\..") do set "ROOT=%%~fI"',
        'set "MESEN=%ROOT%\\.tools\\mesen-custom\\Mesen.exe"',
        'if not exist "%MESEN%" (',
        '  echo Custom Mesen.exe not found at %MESEN%.',
        '  pause',
        '  exit /b 1',
        ')',
        'set "ROM="',
        f'for /f "delims=" %%F in (\'dir /b /o-n "%ROOT%\\play\\flavors\\nes\\barba-{flavor}-b*.nes" 2^>nul\') do (',
        '  set "ROM=%ROOT%\\play\\flavors\\nes\\%%F"',
        '  goto :found',
        ')',
        ':found',
        'if not defined ROM (',
        f'  echo No barba-{flavor}-b*.nes found. Run: python tools\\build_flavors.py --flavor {flavor}',
        '  pause',
        '  exit /b 1',
        ')',
        'start "" "%MESEN%" "%ROM%"',
    ]
    cmd_path.write_text('\r\n'.join(lines) + '\r\n', encoding='utf-8')
    return cmd_path


def build_flavor(flavor: str, play_dir: Path = DEFAULT_PLAY_DIR) -> Path:
    """Build one custom-mapper Zelda II flavor into build/z2-<flavor>/ and play/flavors/."""
    spec = FLAVORS[flavor]
    mapper = spec['mapper']
    z2_out = ROOT / 'build' / f'z2-{flavor}'
    report = z2_build.build(
        ROOT / 'roms' / 'z2.nes',
        z2_out,
        ROOT / 'assets' / 'roar.wav',
        waldo_portal=False,
    )
    rom_path = z2_out / 'barba.nes'
    rom_bytes = bytearray(rom_path.read_bytes())
    rom_bytes[:16] = to_nes2_header(bytes(rom_bytes[:16]), mapper)
    rom_path.write_bytes(bytes(rom_bytes))

    if read_mapper_id(bytes(rom_bytes[:16])) != mapper:
        raise AssertionError(f'{flavor}: expected Mapper {mapper}, got {read_mapper_id(bytes(rom_bytes[:16]))}')

    nes_dir = play_dir / 'nes'
    bps_dir = play_dir / 'bps'
    nes_dir.mkdir(parents=True, exist_ok=True)
    bps_dir.mkdir(parents=True, exist_ok=True)

    stem = f"barba-{flavor}-b{report['build_number']}"
    for old in nes_dir.glob(f'barba-{flavor}-*.nes'):
        old.unlink()
    for old in bps_dir.glob(f'barba-{flavor}-*.bps'):
        old.unlink()

    out_nes = nes_dir / f'{stem}.nes'
    out_bps = bps_dir / f'{stem}.bps'
    shutil.copyfile(rom_path, out_nes)
    write_bps(
        ROOT / 'roms' / 'z2.nes',
        out_nes,
        out_bps_path=out_bps,
        metadata=f'barba-{flavor} | Barba Edition ({spec["title"]}, Mapper {mapper})',
    )
    write_flavor_cmd(flavor, play_dir)
    return out_nes


def launch_flavor(flavor: str, play_dir: Path = DEFAULT_PLAY_DIR) -> None:
    """Launch the freshest built flavor ROM in .tools/mesen-custom/Mesen.exe."""
    import subprocess
    mesen = ROOT / '.tools' / 'mesen-custom' / 'Mesen.exe'
    if not mesen.is_file():
        raise SystemExit(f'Custom Mesen.exe not found at {mesen}')
    nes_dir = play_dir / 'nes'
    matches = sorted(nes_dir.glob(f'barba-{flavor}-b*.nes'))
    if not matches:
        rom = build_flavor(flavor, play_dir)
    else:
        rom = matches[-1]
    subprocess.Popen([str(mesen), str(rom)])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--flavor',
        action='append',
        choices=tuple(FLAVORS.keys()),
        help='Flavor to build (repeatable; defaults to all)',
    )
    parser.add_argument(
        '--launch',
        choices=tuple(FLAVORS.keys()),
        help='Launch the freshest built ROM for the given flavor in custom Mesen',
    )
    parser.add_argument('--play-dir', type=Path, default=DEFAULT_PLAY_DIR)
    args = parser.parse_args()

    if args.launch:
        launch_flavor(args.launch, args.play_dir)
        return

    targets = args.flavor or list(FLAVORS.keys())
    for flavor in targets:
        out_nes = build_flavor(flavor, args.play_dir)
        hdr = out_nes.read_bytes()[:16]
        mapper = read_mapper_id(hdr)
        prg_kb = hdr[4] * 16
        chr_kb = hdr[5] * 8
        print(f'  {out_nes.relative_to(ROOT)}  Mapper {mapper} (NES 2.0)  {prg_kb}KB PRG  {chr_kb}KB CHR')


if __name__ == '__main__':
    main()
