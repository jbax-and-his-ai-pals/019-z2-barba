"""Extract Wheel of Barba puzzles for the local dev dashboard.

Reads WHEEL_BARBA_CATEGORIES and WHEEL_BARBA_PUZZLES directly from
tools/wheel_puzzles.py so the Wheel of Barba Puzzles tab in web/local.html
always reflects the live ROM puzzle bank without duplicating data.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from wheel_puzzles import (
    WHEEL_BARBA_CATEGORIES,
    WHEEL_BARBA_PUZZLES,
    _encode_puzzle,
)

ROOT = Path(__file__).resolve().parent.parent

POOL_LIMIT_BYTES = 0x4B00  # 19,200 bytes (Bank 2 $8FDF..$DAE0)
MAX_COLS = 12
MAX_ROWS = 4


def _category_display_name(cat_id: int) -> str:
    """Return human-readable category name (cat 3 is 2-line SPELLS / ABILITY)."""
    if cat_id == 3:
        return "SPELLS & ABILITIES"
    return WHEEL_BARBA_CATEGORIES[cat_id]


def _category_rom_banner(cat_id: int) -> str:
    """Return exact NES OAM banner text for `cat_id`."""
    if cat_id == 3:
        return f"{WHEEL_BARBA_CATEGORIES[3]} / {WHEEL_BARBA_CATEGORIES[10]}"
    return WHEEL_BARBA_CATEGORIES[cat_id]


def build_wheel_puzzles_payload() -> dict[str, Any]:
    """Build the complete JSON-serializable payload for Wheel of Barba puzzles."""
    puzzles: list[dict[str, Any]] = []
    cat_counts: dict[int, int] = {}
    cat_order: list[int] = []
    total_bytes = 0
    max_line_len = 0
    over_limit_count = 0

    for idx, (cat_id, lines) in enumerate(WHEEL_BARBA_PUZZLES, start=1):
        if cat_id not in cat_counts:
            cat_counts[cat_id] = 0
            cat_order.append(cat_id)
        cat_counts[cat_id] += 1

        cat_name = _category_display_name(cat_id)
        line_len = max((len(line) for line in lines), default=0)
        max_line_len = max(max_line_len, line_len)
        if line_len > MAX_COLS or len(lines) > MAX_ROWS:
            over_limit_count += 1

        letter_count = sum(1 for line in lines for ch in line if "A" <= ch <= "Z")
        encoded_bytes = len(_encode_puzzle(cat_id, lines))
        total_bytes += encoded_bytes

        puzzles.append(
            {
                "id": f"wheel-{idx:02d}",
                "index": idx,
                "cat_id": cat_id,
                "category": cat_name,
                "lines": list(lines),
                "full_text": " ".join(lines),
                "line_count": len(lines),
                "max_line_len": line_len,
                "letter_count": letter_count,
                "encoded_bytes": encoded_bytes,
            }
        )

    categories = [
        {
            "id": cid,
            "name": _category_display_name(cid),
            "rom_banner": _category_rom_banner(cid),
            "count": cat_counts[cid],
        }
        for cid in cat_order
    ]

    by_category = {
        _category_display_name(cid): cat_counts[cid]
        for cid in cat_order
    }

    return {
        "version": 1,
        "pool_limit_bytes": POOL_LIMIT_BYTES,
        "max_cols": MAX_COLS,
        "max_rows": MAX_ROWS,
        "categories": categories,
        "summary": {
            "total_count": len(puzzles),
            "total_bytes": total_bytes,
            "free_bytes": POOL_LIMIT_BYTES - total_bytes,
            "max_line_len": max_line_len,
            "over_limit_count": over_limit_count,
            "by_category": by_category,
        },
        "puzzles": puzzles,
    }


def write_wheel_puzzles_data_js(out_dir: Path | None = None) -> Path:
    """Write web/local_wheel_puzzles_data.js for the local dev dashboard."""
    target_dir = (ROOT / "web") if out_dir is None else out_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / "local_wheel_puzzles_data.js"
    payload = build_wheel_puzzles_payload()
    out_path.write_text(
        f"window.WHEEL_PUZZLES_DATA = {json.dumps(payload, indent=2)};\n",
        encoding="utf-8",
    )
    return out_path
