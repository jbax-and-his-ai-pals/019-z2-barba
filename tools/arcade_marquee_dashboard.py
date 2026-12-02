"""Extract Arcade Marquee strings (scrolling ticker, booth signs, clear signs) for web/local.html.

Parses src/waldo_portal.inc live so the Arcade Marquee Strings tab always
reflects the actual ROM strings without duplicating them by hand.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SRC = ROOT / "src" / "waldo_portal.inc"

ALLOWED_CHARS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 ./,!?'")

_TICKER_RE = re.compile(r'^\s*(?:(AdMsg\d+):\s*)?ArcadeScrollText\s+"([^"]*)"')
_SIGN_LABEL_RE = re.compile(r'^(ArcadeSign(?:\d+|Default|OutOfOrder)):\s*(?:;.*)?$')
_SIGN_LINE_RE = re.compile(r'^\s*ArcadeSignLine\s+"([^"]*)"(?:\s*;\s*(.*))?$')


def _find_invalid_chars(text: str) -> list[str]:
    bad: list[str] = []
    for ch in text:
        if ch not in ALLOWED_CHARS and ch not in bad:
            bad.append(ch)
    return bad


def build_arcade_marquee_payload(src_path: Path | None = None) -> dict[str, Any]:
    """Parse src/waldo_portal.inc and return the Arcade Marquee Strings payload."""
    path = DEFAULT_SRC if src_path is None else src_path
    lines = path.read_text(encoding="utf-8").splitlines()

    ticker_items: list[dict[str, Any]] = []
    booth_items: list[dict[str, Any]] = []
    clear_items: list[dict[str, Any]] = []

    # 1. Scrolling Marquee Ticker (ArcadeAdScrollStr .. ArcadeAdScrollEnd)
    in_ticker = False
    for lineno, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        if stripped.startswith("ArcadeAdScrollStr:"):
            in_ticker = True
            continue
        if stripped.startswith("ArcadeAdScrollEnd:"):
            in_ticker = False
            continue
        if in_ticker:
            m = _TICKER_RE.match(raw)
            if m:
                label = m.group(1) or ""
                text = m.group(2)
                idx = len(ticker_items) + 1
                ticker_items.append(
                    {
                        "id": f"ticker-{idx:02d}",
                        "index": idx,
                        "kind": "ticker",
                        "label": label,
                        "is_entry_point": bool(label),
                        "raw_text": text,
                        "display_text": text.strip(),
                        "char_count": len(text),
                        "scroll_seconds": round(len(text) * 8 / 30.0, 1),
                        "line_number": lineno,
                        "invalid_chars": _find_invalid_chars(text),
                    }
                )

    # 2. Booth Marquee Signs (ArcadeSign00 .. ArcadeSignOutOfOrder)
    i = 0
    while i < len(lines):
        m_lbl = _SIGN_LABEL_RE.match(lines[i].strip())
        if m_lbl:
            label = m_lbl.group(1)
            sign_lines: list[str] = []
            j = i + 1
            while j < len(lines) and len(sign_lines) < 2:
                m_line = _SIGN_LINE_RE.match(lines[j])
                if m_line:
                    sign_lines.append(m_line.group(1))
                elif lines[j].strip() and not lines[j].strip().startswith(";"):
                    break
                j += 1
            if len(sign_lines) == 2:
                idx = len(booth_items) + 1
                combined = "".join(sign_lines)
                booth_items.append(
                    {
                        "id": f"sign-{idx:02d}",
                        "index": idx,
                        "kind": "booth",
                        "label": label,
                        "is_entry_point": False,
                        "lines": sign_lines,
                        "raw_text": "\n".join(sign_lines),
                        "display_text": " / ".join(s.strip() for s in sign_lines),
                        "char_count": sum(len(s) for s in sign_lines),
                        "width_ok": all(len(s) == 8 for s in sign_lines),
                        "line_number": i + 1,
                        "invalid_chars": _find_invalid_chars(combined),
                    }
                )
            i = j
            continue
        i += 1

    # 3. Clear Signs (ClearSignRow1Tbl)
    in_clear = False
    clear_row2 = " CLEAR! "
    for raw in lines:
        if raw.strip().startswith("ClearSignRow2Town:"):
            idx_next = lines.index(raw) + 1
            if idx_next < len(lines):
                m_r2 = _SIGN_LINE_RE.match(lines[idx_next])
                if m_r2:
                    clear_row2 = m_r2.group(1)
            break

    for lineno, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        if stripped.startswith("ClearSignRow1Tbl:"):
            in_clear = True
            continue
        if in_clear:
            m_line = _SIGN_LINE_RE.match(raw)
            if m_line:
                row1 = m_line.group(1)
                comment = (m_line.group(2) or "").strip()
                idx = len(clear_items) + 1
                sign_lines = [row1, clear_row2]
                clear_items.append(
                    {
                        "id": f"clear-{idx:02d}",
                        "index": idx,
                        "kind": "clear",
                        "label": comment or f"clear_{idx:02d}",
                        "is_entry_point": False,
                        "lines": sign_lines,
                        "raw_text": "\n".join(sign_lines),
                        "display_text": " / ".join(s.strip() for s in sign_lines),
                        "char_count": len(row1),
                        "width_ok": len(row1) == 8 and len(clear_row2) == 8,
                        "line_number": lineno,
                        "invalid_chars": _find_invalid_chars(row1 + clear_row2),
                    }
                )
            elif stripped and not stripped.startswith(";"):
                break

    items = [*ticker_items, *booth_items, *clear_items]
    ticker_bytes = sum(it["char_count"] for it in ticker_items)
    invalid_count = sum(
        1
        for it in items
        if it["invalid_chars"] or (it["kind"] in ("booth", "clear") and not it.get("width_ok", True))
    )

    return {
        "version": 1,
        "source_file": "src/waldo_portal.inc",
        "allowed_chars": "A-Z 0-9 . / , ! ? '",
        "summary": {
            "ticker_count": len(ticker_items),
            "entry_point_count": sum(1 for it in ticker_items if it["is_entry_point"]),
            "booth_count": len(booth_items),
            "clear_count": len(clear_items),
            "total_count": len(items),
            "ticker_bytes": ticker_bytes,
            "loop_seconds": round(ticker_bytes * 8 / 30.0, 1),
            "invalid_count": invalid_count,
        },
        "items": items,
    }


def write_arcade_marquee_data_js(out_dir: Path | None = None) -> Path:
    """Write web/local_arcade_marquee_data.js for the local dev dashboard."""
    target_dir = (ROOT / "web") if out_dir is None else out_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / "local_arcade_marquee_data.js"
    payload = build_arcade_marquee_payload()
    out_path.write_text(
        f"window.ARCADE_MARQUEE_DATA = {json.dumps(payload, indent=2)};\n",
        encoding="utf-8",
    )
    return out_path
