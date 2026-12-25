"""Subgame portal pool, Barba's Arcade booth layout, and Mapper 176 slot manifest."""
from __future__ import annotations

import json
import random
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class CandidateDoor:
    """An audited Zelda II doorway (inside Barba's Arcade, Rauru room $1C) for subgames."""

    id: str
    town_id: int        # $056B
    town_name: str
    room: int           # $0561
    page: int           # $3B
    x_lo: int           # $4D min
    x_hi: int           # $4D max
    note: str


# 8 arcade booths across Barba's Arcade West Wing (Rauru $1C, pages 0..3) and East Wing (Rauru $2A, pages 0..3).
# One booth sits centered at $80 on each 256 px page (16 metatiles apart = 1 full screen), eliminating marquee competition.
CANDIDATE_DOORS: list[CandidateDoor] = [
    CandidateDoor(
        id='arcade_waldo',
        town_id=0x00,
        town_name="Barba's Arcade",
        room=0x1C,
        page=0x00,
        x_lo=0x78,
        x_hi=0x90,
        note="Barba's Arcade West ($1C) page 0 booth 0 (There's Barba!)",
    ),
    CandidateDoor(
        id='arcade_snake',
        town_id=0x00,
        town_name="Barba's Arcade",
        room=0x1C,
        page=0x01,
        x_lo=0x78,
        x_hi=0x90,
        note="Barba's Arcade West ($1C) page 1 booth 1 (Barba Snake)",
    ),
    CandidateDoor(
        id='arcade_feud',
        town_id=0x00,
        town_name="Barba's Arcade",
        room=0x1C,
        page=0x02,
        x_lo=0x78,
        x_hi=0x90,
        note="Barba's Arcade West ($1C) page 2 booth 2 (Barba's Beef / Family Feud)",
    ),
    CandidateDoor(
        id='arcade_dk',
        town_id=0x00,
        town_name="Barba's Arcade",
        room=0x1C,
        page=0x03,
        x_lo=0x78,
        x_hi=0x90,
        note="Barba's Arcade West ($1C) page 3 booth 3 (Barba Kong)",
    ),
    CandidateDoor(
        id='arcade_duck',
        town_id=0x00,
        town_name="Barba's Arcade",
        room=0x2A,
        page=0x00,
        x_lo=0x78,
        x_hi=0x90,
        note="Barba's Arcade East ($2A) page 0 booth 4 (Barba's Hunt)",
    ),
    CandidateDoor(
        id='arcade_smb',
        town_id=0x00,
        town_name="Barba's Arcade",
        room=0x2A,
        page=0x01,
        x_lo=0x78,
        x_hi=0x90,
        note="Barba's Arcade East ($2A) page 1 booth 5 (Super Barba Bros.)",
    ),
    CandidateDoor(
        id='arcade_wheel',
        town_id=0x00,
        town_name="Barba's Arcade",
        room=0x2A,
        page=0x02,
        x_lo=0x78,
        x_hi=0x90,
        note="Barba's Arcade East ($2A) page 2 booth 6 (Wheel of Barba)",
    ),
    CandidateDoor(
        id='arcade_f13',
        town_id=0x00,
        town_name="Barba's Arcade",
        room=0x2A,
        page=0x03,
        x_lo=0x78,
        x_hi=0x90,
        note="Barba's Arcade East ($2A) page 3 booth 7 (Friday the 13th: Barba Edition)",
    ),
]
CANDIDATE_DOORS_BY_ID: dict[str, CandidateDoor] = {d.id: d for d in CANDIDATE_DOORS}


@dataclass(frozen=True)
class HyruleSpot:
    """A Hyrule progression doorway or hidden spot where a subgame is discovered."""

    id: str
    world: int          # $0707 (0=OW/cave, 1=West town, 2=East town)
    sub_id: int         # $056B for worlds 1/2; $0706 for world 0
    room: int           # $0561
    page: int           # $3B
    x_lo: int           # $4D min
    x_hi: int           # $4D max
    note: str


HYRULE_SPOTS_BY_SUBGAME: dict[str, HyruleSpot] = {
    'waldo': HyruleSpot(
        id='hyrule_rauru_arcade',
        world=0x01, sub_id=0x00, room=0x1C, page=0x00, x_lo=0x58, x_hi=0x70,
        note="Rauru — Barba's Arcade (open immediately)",
    ),
    'f13': HyruleSpot(
        id='hyrule_bagu_cabin',
        world=0x01, sub_id=0x03, room=0x18, page=0x00, x_lo=0xA8, x_hi=0xC0,
        note="Bagu's Hidden Forest Cabin (side booth beside Bagu's door)",
    ),
    'feud': HyruleSpot(
        id='hyrule_saria_house',
        world=0x01, sub_id=0x02, room=0x1B, page=0x00, x_lo=0x68, x_hi=0x80,
        note='Saria — Mini-Arcade (entered via East Saria street R$08 p2 col 12)',
    ),
    'dk': HyruleSpot(
        id='hyrule_ruto_house',
        world=0x01, sub_id=0x01, room=0x19, page=0x00, x_lo=0x68, x_hi=0x80,
        note='Ruto — Mini-Arcade (entered via West Ruto street R$04 p1 col 7)',
    ),
    'smb': HyruleSpot(
        id='hyrule_ocean_island',
        world=0x00, sub_id=0x02, room=0x07, page=0x01, x_lo=0x48, x_hi=0x90,
        note='East Hyrule Ocean Island (Boots-gated Heart Container island, 0 enemies)',
    ),
    'duck': HyruleSpot(
        id='hyrule_mido_house',
        world=0x01, sub_id=0x03, room=0x36, page=0x00, x_lo=0x68, x_hi=0x80,
        note='Mido — Mini-Arcade (entered via West Mido street R$09 p2 col 5)',
    ),
    'mm2': HyruleSpot(
        id='hyrule_darunia_house',
        world=0x02, sub_id=0x05, room=0x3D, page=0x00, x_lo=0x68, x_hi=0x80,
        note='Darunia — Mini-Arcade (entered via Center Darunia street R$10 p2 col 3)',
    ),
    'wheel': HyruleSpot(
        id='hyrule_nabooru_house',
        world=0x02, sub_id=0x04, room=0x3B, page=0x00, x_lo=0x68, x_hi=0x80,
        note='Nabooru — Mini-Arcade (entered via Center Nabooru street R$0D p1 col 5)',
    ),
    'zelda': HyruleSpot(
        id='hyrule_new_kasuto_house',
        world=0x02, sub_id=0x06, room=0x3E, page=0x00, x_lo=0x68, x_hi=0x80,
        note='New Kasuto — Mini-Arcade (entered via Center New Kasuto street R$13 p2 col 11)',
    ),
    'mtpo': HyruleSpot(
        id='hyrule_old_kasuto_house',
        world=0x02, sub_id=0x07, room=0x23, page=0x02, x_lo=0x68, x_hi=0x80,
        note='Old Kasuto — Empty ruined interior R$23 p2 (via open door R$16 p1 col 7)',
    ),
    'snake': HyruleSpot(
        id='hyrule_darunia_snake',
        world=0x02, sub_id=0x05, room=0x3C, page=0x00, x_lo=0x68, x_hi=0x80,
        note='Darunia — Mini-Arcade (entered via West Darunia street R$0F p0 col 11)',
    ),
    'sml': HyruleSpot(
        id='hyrule_new_kasuto_sml',
        world=0x02, sub_id=0x06, room=0x3E, page=0x00, x_lo=0x68, x_hi=0x80,
        note='New Kasuto — Mini-Arcade (entered via New Kasuto street R$13 -> R$3E)',
    ),
}


@dataclass(frozen=True)
class SubgameSpec:
    """Metadata and Mapper 176 boot parameters for a pool subgame."""

    id: str
    name: str
    mapper_class: str       # 'mmc3', 'cnrom', 'unrom', 'mmc1', 'nrom', 'axrom', 'mmc2'
    wram_bank: int          # $A001 value ($A2 = bank 2, $A3 = bank 3, ...)
    reg_5ff0: int           # FK23C outer mode
    reg_5ff1: int           # FK23C PRG outer bank
    reg_5ff2: int           # FK23C CHR outer bank
    r6_bank: int            # MMC3 R6 ($8000-$9FFF) initial bank
    boot_addr: int          # Guest entry address after outer-bank switch
    default_door_id: str
    game_id: int = 1        # Frozen RA ACTIVE_GAME_ID (1..10)
    reward_addr: int = 0x63B0
    name_label: str = 'ArcadeName00'
    status: str = 'greenlit'  # 'candidate' | 'round1' | 'greenlit'


SUBGAME_POOL: list[SubgameSpec] = [
    SubgameSpec(
        id='waldo',
        name="There's Barba! (Where's Waldo?)",
        mapper_class='mmc3',
        wram_bank=0xA2,
        reg_5ff0=0x01,
        reg_5ff1=0x10,
        reg_5ff2=0xE0,
        r6_bank=0x00,
        boot_addr=0xE000,
        default_door_id='arcade_waldo',
        game_id=1,
        reward_addr=0x648B,
        name_label='ArcadeName00',
        status='greenlit',
    ),
    SubgameSpec(
        id='f13',
        name='Friday the 13th: Barba Edition',
        mapper_class='cnrom',
        wram_bank=0xA3,
        reg_5ff0=0x11,
        reg_5ff1=0x20,
        reg_5ff2=0x30,
        r6_bank=0x00,
        boot_addr=0x8000,
        default_door_id='arcade_f13',
        game_id=2,
        reward_addr=0x63B1,
        name_label='ArcadeName01',
        status='greenlit',
    ),
    SubgameSpec(
        id='feud',
        name="Barba's Beef (Family Feud)",
        mapper_class='mmc1',
        wram_bank=0xA3,
        reg_5ff0=0x01,
        reg_5ff1=0x40,
        reg_5ff2=0x80,
        r6_bank=0x04,
        boot_addr=0x8300,
        default_door_id='arcade_feud',
        game_id=3,
        reward_addr=0x63B2,
        name_label='ArcadeName02',
        status='greenlit',
    ),
    SubgameSpec(
        id='dk',
        name='Barba Kong (Donkey Kong)',
        mapper_class='nrom',
        wram_bank=0xA3,
        reg_5ff0=0x01,
        reg_5ff1=0x70,
        reg_5ff2=0x40,
        r6_bank=0x00,
        boot_addr=0x8000,
        default_door_id='arcade_dk',
        game_id=4,
        reward_addr=0x63B3,
        name_label='ArcadeName03',
        status='round1',
    ),
    SubgameSpec(
        id='smb',
        name='Super Barba Bros.',
        mapper_class='nrom',
        wram_bank=0xA3,
        reg_5ff0=0x11,
        reg_5ff1=0x60,
        reg_5ff2=0x50,
        r6_bank=0x00,
        boot_addr=0x8000,
        default_door_id='arcade_smb',
        game_id=5,
        reward_addr=0x63B4,
        name_label='ArcadeName04',
        status='round1',
    ),
    SubgameSpec(
        id='duck',
        name="Barba's Hunt (Duck Hunt)",
        mapper_class='nrom',
        wram_bank=0xA3,
        reg_5ff0=0x09,
        reg_5ff1=0x40,
        reg_5ff2=0x60,
        r6_bank=0x00,
        boot_addr=0x8000,
        default_door_id='arcade_duck',
        game_id=6,
        reward_addr=0x63B5,
        name_label='ArcadeName05',
        status='round1',
    ),
    SubgameSpec(
        id='mm2',
        name='Barba Man 2 (Mega Man 2)',
        mapper_class='mmc1',
        wram_bank=0xA3,
        reg_5ff0=0x21,
        reg_5ff1=0x30,
        reg_5ff2=0x00,
        r6_bank=0x1C,
        boot_addr=0xF450,
        default_door_id='arcade_mm2',
        game_id=7,
        reward_addr=0x63B7,
        name_label='ArcadeName07',
        status='round1',
    ),
    SubgameSpec(
        id='wheel',
        name='Wheel of Barba (Wheel of Fortune)',
        mapper_class='axrom',
        wram_bank=0xA3,
        reg_5ff0=0x29,
        reg_5ff1=0x00,
        reg_5ff2=0x00,
        r6_bank=0x00,
        boot_addr=0x8000,
        default_door_id='arcade_wheel',
        game_id=8,
        reward_addr=0x63B8,
        name_label='ArcadeName08',
        status='round1',
    ),
    SubgameSpec(
        id='zelda',
        name='The Legend of Barba (Zelda 1)',
        mapper_class='mmc1',
        wram_bank=0xA3,
        reg_5ff0=0x29,
        reg_5ff1=0x60,
        reg_5ff2=0x00,
        r6_bank=0x00,
        boot_addr=0x8000,
        default_door_id='arcade_zelda',
        game_id=9,
        reward_addr=0x63B9,
        name_label='ArcadeName09',
        status='candidate',
    ),
    SubgameSpec(
        id='mtpo',
        name="Barba's Punch-Out!!",
        mapper_class='mmc2',
        wram_bank=0xA3,
        reg_5ff0=0x19,
        reg_5ff1=0x70,
        reg_5ff2=0x90,
        r6_bank=0x00,
        boot_addr=0x8000,
        default_door_id='arcade_mtpo',
        game_id=10,
        reward_addr=0x63BA,
        name_label='ArcadeName10',
        status='candidate',
    ),
    SubgameSpec(
        id='snake',
        name='Barba Snake',
        mapper_class='mmc3',
        wram_bank=0xA3,
        reg_5ff0=0x09,
        reg_5ff1=0x50,
        reg_5ff2=0x20,
        r6_bank=0x00,
        boot_addr=0x8000,
        default_door_id='arcade_snake',
        game_id=11,
        reward_addr=0x63BB,
        name_label='ArcadeName11',
        status='greenlit',
    ),
    SubgameSpec(
        id='sml',
        name='Super Mario Land',
        mapper_class='mmc3',
        wram_bank=0xA3,
        reg_5ff0=0x21,
        reg_5ff1=0x30,
        reg_5ff2=0x00,
        r6_bank=0x00,
        boot_addr=0xE000,
        default_door_id='hyrule_new_kasuto_sml',
        game_id=12,
        reward_addr=0x63BC,
        name_label='ArcadeName12',
        status='greenlit',
    ),
]
SUBGAME_POOL_BY_ID: dict[str, SubgameSpec] = {s.id: s for s in SUBGAME_POOL}


@dataclass(frozen=True)
class PortalAssignment:
    """Resolved portal slot pairing a SubgameSpec with a CandidateDoor and HyruleSpot."""

    slot: int
    subgame: SubgameSpec
    door: CandidateDoor
    hyrule: HyruleSpot

    def to_manifest_dict(self) -> dict:
        return {
            'slot': self.slot,
            'game_id': self.subgame.game_id,
            'id': self.subgame.id,
            'name': self.subgame.name,
            'mapper_class': self.subgame.mapper_class,
            'status': self.subgame.status,
            'reward_addr': self.subgame.reward_addr,
            'door': asdict(self.door),
            'hyrule': asdict(self.hyrule),
            'boot': {
                'wram_bank': self.subgame.wram_bank,
                'reg_5ff0': self.subgame.reg_5ff0,
                'reg_5ff1': self.subgame.reg_5ff1,
                'reg_5ff2': self.subgame.reg_5ff2,
                'r6_bank': self.subgame.r6_bank,
                'boot_addr': self.subgame.boot_addr,
            },
        }


MAX_PORTAL_SLOTS = 16
TOOLS_DIR = Path(__file__).resolve().parent


def build_portal_assignments(
    selected_ids: list[str] | None = None,
    *,
    seed: int | None = None,
    include_f13: bool = False,
    roms_dir: Path | None = None,
) -> list[PortalAssignment]:
    """Build ordered portal slot assignments."""
    if selected_ids is None:
        ids = ['waldo']
        if include_f13:
            ids.append('f13')
        if roms_dir is not None:
            for sid in ('feud', 'dk', 'smb', 'duck', 'wheel'):
                if (roms_dir / f'{sid}.nes').is_file() and (TOOLS_DIR / f'pack_{sid}.py').is_file():
                    ids.append(sid)
            if (TOOLS_DIR / 'pack_snake.py').is_file():
                ids.append('snake')
            if (roms_dir / 'sml.gb').is_file() and (TOOLS_DIR / 'pack_sml.py').is_file():
                ids.append('sml')
    else:
        ids = list(selected_ids)

    if len(ids) > MAX_PORTAL_SLOTS:
        raise ValueError(f'At most {MAX_PORTAL_SLOTS} portal slots are supported (got {len(ids)})')

    specs = [SUBGAME_POOL_BY_ID[sid] for sid in ids]

    if seed is None:
        doors = []
        for s in specs:
            if s.default_door_id in CANDIDATE_DOORS_BY_ID:
                doors.append(CANDIDATE_DOORS_BY_ID[s.default_door_id])
            else:
                h = HYRULE_SPOTS_BY_SUBGAME[s.id]
                doors.append(CandidateDoor(
                    id=h.id, town_id=h.sub_id, town_name='New Kasuto',
                    room=h.room, page=h.page, x_lo=h.x_lo, x_hi=h.x_hi, note=h.note,
                ))
    else:
        if len(specs) > len(CANDIDATE_DOORS):
            raise ValueError('Not enough CANDIDATE_DOORS for requested subgame count')
        rng = random.Random(seed)
        doors = rng.sample(CANDIDATE_DOORS, len(specs))

    return [
        PortalAssignment(slot=idx, subgame=spec, door=door, hyrule=HYRULE_SPOTS_BY_SUBGAME[spec.id])
        for idx, (spec, door) in enumerate(zip(specs, doors))
    ]


def patch_portal_tables(
    rom: bytearray,
    labels: dict[str, int],
    assignments: list[PortalAssignment],
    prg_offset_fn,
) -> None:
    """Patch Barba's PortalTbl* and HyruleTbl* arrays in-place from resolved PortalAssignments."""
    if not assignments:
        return
    if len(assignments) > MAX_PORTAL_SLOTS:
        raise ValueError(f'Portal table supports at most {MAX_PORTAL_SLOTS} slots (got {len(assignments)})')

    def put_b8(name: str, data: bytes) -> None:
        off = prg_offset_fn(8, labels[name])
        rom[off : off + len(data)] = data

    n = len(assignments)
    put_b8('PortalCount', bytes([n]))
    put_b8('PortalTblTown', bytes(a.door.town_id for a in assignments))
    put_b8('PortalTblRoom', bytes(a.door.room for a in assignments))
    put_b8('PortalTblPage', bytes(a.door.page for a in assignments))
    put_b8('PortalTblXlo', bytes(a.door.x_lo for a in assignments))
    put_b8('PortalTblXhi', bytes(a.door.x_hi for a in assignments))

    if 'PortalTblGameId' in labels:
        put_b8('PortalTblGameId', bytes(a.subgame.game_id for a in assignments))
    if 'HyruleTblWorld' in labels:
        put_b8('HyruleTblWorld', bytes(a.hyrule.world for a in assignments))
        put_b8('HyruleTblSub', bytes(a.hyrule.sub_id for a in assignments))
        put_b8('HyruleTblRoom', bytes(a.hyrule.room for a in assignments))
        put_b8('HyruleTblPage', bytes(a.hyrule.page for a in assignments))
        put_b8('HyruleTblXlo', bytes(a.hyrule.x_lo for a in assignments))
        put_b8('HyruleTblXhi', bytes(a.hyrule.x_hi for a in assignments))

    put_b8('PortalTblWram', bytes(a.subgame.wram_bank for a in assignments))
    put_b8('PortalTbl5FF0', bytes(a.subgame.reg_5ff0 for a in assignments))
    put_b8('PortalTbl5FF1', bytes(a.subgame.reg_5ff1 for a in assignments))
    put_b8('PortalTbl5FF2', bytes(a.subgame.reg_5ff2 for a in assignments))
    put_b8('PortalTblR6', bytes(a.subgame.r6_bank for a in assignments))
    put_b8('PortalTblBootLo', bytes(a.subgame.boot_addr & 0xFF for a in assignments))
    put_b8('PortalTblBootHi', bytes((a.subgame.boot_addr >> 8) & 0xFF for a in assignments))
    if 'PortalTblNameLo' in labels and 'PortalTblNameHi' in labels:
        name_addrs = [labels[a.subgame.name_label] for a in assignments]
        put_b8('PortalTblNameLo', bytes(addr & 0xFF for addr in name_addrs))
        put_b8('PortalTblNameHi', bytes((addr >> 8) & 0xFF for addr in name_addrs))
    if 'PortalTblSignLo' in labels and 'PortalTblSignHi' in labels:
        sign_addrs = [labels[a.subgame.name_label.replace('Name', 'Sign')] for a in assignments]
        put_b8('PortalTblSignLo', bytes(addr & 0xFF for addr in sign_addrs))
        put_b8('PortalTblSignHi', bytes((addr >> 8) & 0xFF for addr in sign_addrs))


def write_portal_manifest(path: Path, assignments: list[PortalAssignment], *, seed: int | None = None) -> Path:
    """Write build/portal-manifest.json for test-pack generators and tooling."""
    payload = {
        'seed': seed,
        'slots': [a.to_manifest_dict() for a in assignments],
    }
    path.write_text(json.dumps(payload, indent=2) + '\n', encoding='utf-8')
    return path
