"""ROM-free validation/serialization of narrow PPU timing exceptions."""
import json
from pathlib import Path


def exception_lua(data):
    if not data.get("forced_blank_reason", "").strip():
        raise ValueError("forced blank requires a reason")
    entries = []
    for e in data["intentional"]:
        if (e["kind"] not in ("ppu", "chr") or not e.get("reason", "").strip()
                or not 0 <= e.get("pc", e.get("offset", -1)) <= 65535
                or not 0 <= e["min"] <= e["max"] <= 239
                or ("label" in e and not e["label"].isidentifier())):
            raise ValueError("invalid PPU exception")
        pc = str(e["pc"]) if "pc" in e else "((LABELS.%s or -65536)+%d)" % (e["label"], e["offset"])
        entries.append("{kind=%s,pc=%s,lo=%d,hi=%d,relative=%s}" %
                       (json.dumps(e["kind"]), pc, e["min"], e["max"],
                        "true" if e.get("relative") else "false"))
    return "PPU_EXCEPTIONS={" + ",".join(entries) + "}\n"


def lua_globals(rom, name):
    data = json.loads((Path(__file__).parent / "ppu_exceptions.json").read_text())
    with Path(rom).open("rb") as source:
        header = source.read(16)
    mapper = (header[6] >> 4) | (header[7] & 240)
    if header[7] & 12 == 8:
        mapper |= (header[8] & 15) << 8
    return ("PPU_NAME=" + json.dumps(name) + "\nPPU_MMC3=" +
            ("true" if mapper in (4, 176) else "false") + "\n" + exception_lua(data))
