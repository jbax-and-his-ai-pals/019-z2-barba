"""Extract Barba's Beef (Family Feud) puzzles for the local dev dashboard.

Reads ZELDA2_MAIN_PUZZLES and ZELDA2_FM_PUZZLES directly from tools/pack_feud.py
so the Barba's Beef Puzzles tab in web/local.html always reflects the live ROM
puzzle bank without duplicating data.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from pack_feud import (
    ZELDA2_FM_PUZZLES,
    ZELDA2_MAIN_PUZZLES,
    encode_puzzle,
)

ROOT = Path(__file__).resolve().parent.parent

PREFIXES: list[str] = [
    "",
    "Name the ",
    "Name something ",
    "Name a ",
    "Name an ",
    "Tell me ",
    "How many ",
]

_PAREN_ALT_RE = re.compile(r"\(([^()]+)\)")


def split_top_level_alts(raw: str) -> list[str]:
    """Split `raw` on `/` only when outside `(...)` parentheses."""
    parts: list[str] = []
    cur: list[str] = []
    depth = 0
    for ch in raw:
        if ch == "(":
            depth += 1
            cur.append(ch)
        elif ch == ")":
            depth = max(0, depth - 1)
            cur.append(ch)
        elif ch == "/" and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return [p for p in parts if p]


def format_pattern_display(pat: str) -> str:
    """Convert a 5-bit Family Feud matcher pattern into clean board display text."""
    # Replace parenthesized alternations (A/B/...) with the first branch A
    s = _PAREN_ALT_RE.sub(lambda m: m.group(1).split("/")[0], pat)
    s = s.replace("[", "").replace("]", "").replace("*", "").replace("+", " ")
    s = re.sub(r"\s+", " ", s).strip().upper()
    return s


def _build_puzzle_entry(
    round_name: str,
    index: int,
    prefix_idx: int,
    question: str,
    answers: list[tuple[str, int]],
) -> dict[str, Any]:
    prefix = PREFIXES[prefix_idx] if 0 <= prefix_idx < len(PREFIXES) else ""
    encoded_bytes = len(encode_puzzle(prefix_idx, question, answers))
    formatted_answers: list[dict[str, Any]] = []
    points_sum = 0
    for raw_ans, pts in answers:
        points_sum += pts
        parts = split_top_level_alts(raw_ans)
        primary = format_pattern_display(parts[0]) if parts else format_pattern_display(raw_ans)
        alts = [format_pattern_display(a) for a in parts[1:]]
        formatted_answers.append(
            {
                "raw": raw_ans,
                "display": primary,
                "alts": alts,
                "points": pts,
            }
        )
    return {
        "id": f"{round_name}-{index:02d}",
        "round": round_name,
        "index": index,
        "prefix_idx": prefix_idx,
        "prefix": prefix,
        "question": question,
        "full_question": f"{prefix}{question}",
        "points_sum": points_sum,
        "encoded_bytes": encoded_bytes,
        "answers": formatted_answers,
    }


def build_feud_puzzles_payload() -> dict[str, Any]:
    """Build the complete JSON-serializable payload for Barba's Beef puzzles."""
    puzzles: list[dict[str, Any]] = []
    main_bytes = 0
    fm_bytes = 0
    max_record_bytes = 0
    non_100_count = 0

    for idx, (p_idx, q_str, ans) in enumerate(ZELDA2_MAIN_PUZZLES, start=1):
        entry = _build_puzzle_entry("main", idx, p_idx, q_str, ans)
        puzzles.append(entry)
        main_bytes += entry["encoded_bytes"]
        max_record_bytes = max(max_record_bytes, entry["encoded_bytes"])
        if entry["points_sum"] != 100:
            non_100_count += 1

    for idx, (p_idx, q_str, ans) in enumerate(ZELDA2_FM_PUZZLES, start=1):
        entry = _build_puzzle_entry("fm", idx, p_idx, q_str, ans)
        puzzles.append(entry)
        fm_bytes += entry["encoded_bytes"]
        max_record_bytes = max(max_record_bytes, entry["encoded_bytes"])
        if entry["points_sum"] != 100:
            non_100_count += 1

    total_bytes = main_bytes + fm_bytes
    bank_limit = 4096
    return {
        "version": 1,
        "bank_limit_bytes": bank_limit,
        "record_limit_bytes": 255,
        "prefixes": PREFIXES,
        "summary": {
            "main_count": len(ZELDA2_MAIN_PUZZLES),
            "fm_count": len(ZELDA2_FM_PUZZLES),
            "total_count": len(puzzles),
            "main_bytes": main_bytes,
            "fm_bytes": fm_bytes,
            "total_bytes": total_bytes,
            "free_bytes": bank_limit - total_bytes,
            "max_record_bytes": max_record_bytes,
            "non_100_count": non_100_count,
        },
        "puzzles": puzzles,
    }


def write_feud_puzzles_data_js(out_dir: Path | None = None) -> Path:
    """Write web/local_feud_puzzles_data.js for the local dev dashboard."""
    target_dir = (ROOT / "web") if out_dir is None else out_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / "local_feud_puzzles_data.js"
    payload = build_feud_puzzles_payload()
    out_path.write_text(
        f"window.FEUD_PUZZLES_DATA = {json.dumps(payload, indent=2)};\n",
        encoding="utf-8",
    )
    return out_path
