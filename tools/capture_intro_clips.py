"""Capture 60fps MP4 intro-video clips from build/barba.nes using headless Mesen + Windows Media Foundation.

Reuses the 23 curated Zelda II scene scripts in tools/capture_fe_previews.py,
capturing every frame (60 fps) instead of decimated sprite-sheet frames, and
encodes 4x integer-upscaled, video-only H.264 MP4 clips into build/intro-clips/
using tools/rgba_to_mp4.cs (Windows-native Media Foundation, zero external deps)
or ffmpeg if --use-ffmpeg is passed.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

import capture_fe_previews as fe  # noqa: E402
import emulator_test  # noqa: E402

ROOT = _TOOLS_DIR.parent
RAW_DIR = ROOT / "build" / "intro-clips-raw"
OUT_DIR = ROOT / "build" / "intro-clips"
ENCODER_CS = _TOOLS_DIR / "rgba_to_mp4.cs"
ENCODER_EXE = ROOT / "build" / "rgba_to_mp4.exe"
CSC_EXE = Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe")

SCENE_ORDER = [name for name, _, _, _, _ in fe.SCENES]


def ensure_encoder() -> Path:
    if not CSC_EXE.exists():
        raise SystemExit(f"C# compiler not found at {CSC_EXE}")
    if (
        not ENCODER_EXE.exists()
        or ENCODER_EXE.stat().st_mtime < ENCODER_CS.stat().st_mtime
    ):
        ENCODER_EXE.parent.mkdir(parents=True, exist_ok=True)
        res = subprocess.run(
            [
                str(CSC_EXE),
                "-nologo",
                "-optimize+",
                f"-out:{ENCODER_EXE}",
                "-reference:System.Drawing.dll",
                str(ENCODER_CS),
            ],
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            raise RuntimeError(f"Failed to compile {ENCODER_CS}:\n{res.stdout}\n{res.stderr}")
    return ENCODER_EXE


def find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    winget_root = Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Packages"
    if winget_root.exists():
        for candidate in winget_root.glob("Gyan.FFmpeg*/*/bin/ffmpeg.exe"):
            return str(candidate)
        for candidate in winget_root.glob("**/ffmpeg.exe"):
            return str(candidate)
    raise SystemExit("ffmpeg not found on PATH or in WinGet Packages.")


def build_video_lua(selected: set[str], raw_dir: Path) -> str:
    lua = fe.LUA_TEMPLATE

    old_dump_block = """local function openBuf(name)
    if not buffers[name] then
        buffers[name] = assert(io.open(CAP_DIR..'/'..TAG..'_'..name..'.rgba', 'wb'))
    end
    return buffers[name]
end

local function dumpCrop(name, cx, cy, cw, ch, blankFromY)
    local px = emu.getScreenBuffer()
    local f = openBuf(name)
    local chunks = {}
    local blackRow = string.rep(string.char(0, 0, 0, 255), cw)
    for y = cy, cy + ch - 1 do
        if blankFromY and y >= blankFromY then
            chunks[#chunks + 1] = blackRow
        else
            local row = {}
            local base = y * 256 + 1
            for x = cx, cx + cw - 1 do
                local c = px[base + x]
                local rr = (c >> 16) & 0xFF
                local gg = (c >> 8) & 0xFF
                local bb = c & 0xFF
                row[#row + 1] = string.char(rr, gg, bb, 255)
            end
            chunks[#chunks + 1] = table.concat(row)
        end
    end
    f:write(table.concat(chunks))
end"""

    new_dump_block = """local function openBuf(name)
    if not buffers[name] then
        buffers[name] = assert(io.open(CAP_DIR..'/'..TAG..'_'..name..'.rgba', 'wb'))
        videoCounts[name] = 0
    end
    return buffers[name]
end

closeVideoScene = function()
    if videoActiveName and buffers[videoActiveName] then
        buffers[videoActiveName]:close()
        buffers[videoActiveName] = nil
        logReport(string.format('video_%s_frames=%d', videoActiveName, videoCounts[videoActiveName] or 0))
    end
    videoActiveName = nil
end

local function writeVideoFrame(name, cx, cy, cw, ch, blankFromY)
    local px = emu.getScreenBuffer()
    local f = openBuf(name)
    local chunks = {}
    local blackRow = string.rep(string.char(0, 0, 0, 255), cw)
    for y = cy, cy + ch - 1 do
        if blankFromY and y >= blankFromY then
            chunks[#chunks + 1] = blackRow
        else
            local row = {}
            local base = y * 256 + 1
            for x = cx, cx + cw - 1 do
                local c = px[base + x]
                local rr = (c >> 16) & 0xFF
                local gg = (c >> 8) & 0xFF
                local bb = c & 0xFF
                row[#row + 1] = string.char(rr, gg, bb, 255)
            end
            chunks[#chunks + 1] = table.concat(row)
        end
    end
    f:write(table.concat(chunks))
    videoCounts[name] = (videoCounts[name] or 0) + 1
    dumpedThisFrame = true
end

local function dumpCrop(name, cx, cy, cw, ch, blankFromY)
    videoActiveName = name
    videoCrop = {cx = cx, cy = cy, cw = cw, ch = ch, blankFromY = blankFromY}
    writeVideoFrame(name, cx, cy, cw, ch, blankFromY)
end"""

    if old_dump_block not in lua:
        raise RuntimeError("Could not locate dumpCrop block in capture_fe_previews.LUA_TEMPLATE")
    lua = lua.replace(old_dump_block, new_dump_block, 1)

    old_finish = """local function finishCapture()
    if phase == 'done' then return end
    phase = 'done'"""
    new_finish = """local videoActiveName = nil
local videoCrop = {cx = 0, cy = 8, cw = 256, ch = 224, blankFromY = nil}
local dumpedThisFrame = false
local videoCounts = {}
local closeVideoScene

local function finishCapture()
    if phase == 'done' then return end
    if closeVideoScene then closeVideoScene() end
    phase = 'done'"""
    if old_finish not in lua:
        raise RuntimeError("Could not locate finishCapture in capture_fe_previews.LUA_TEMPLATE")
    lua = lua.replace(old_finish, new_finish, 1)

    old_next = """local function nextScene()
    while true do"""
    new_next = """local function nextScene()
    closeVideoScene()
    while true do"""
    if old_next not in lua:
        raise RuntimeError("Could not locate nextScene in capture_fe_previews.LUA_TEMPLATE")
    lua = lua.replace(old_next, new_next, 1)

    old_title_done = """                bootOffset = frame - 170
                phase = 'boot'"""
    new_title_done = """                closeVideoScene()
                bootOffset = frame - 170
                phase = 'boot'"""
    if old_title_done not in lua:
        raise RuntimeError("Could not locate title->boot transition in LUA_TEMPLATE")
    lua = lua.replace(old_title_done, new_title_done, 1)

    old_endframe_head = """emu.addEventCallback(function()
    frame = frame + 1"""
    new_endframe_head = """emu.addEventCallback(function()
    frame = frame + 1
    dumpedThisFrame = false"""
    if old_endframe_head not in lua:
        raise RuntimeError("Could not locate endFrame start in LUA_TEMPLATE")
    lua = lua.replace(old_endframe_head, new_endframe_head, 1)

    old_endframe_tail = """    end
end, emu.eventType.endFrame)"""
    new_endframe_tail = """    end
    if videoActiveName and not dumpedThisFrame then
        if videoActiveName ~= 'ending' or (r(0x076C) == 4 and r(0x0736) == 5 and r(0x0726) == 0) then
            writeVideoFrame(videoActiveName, videoCrop.cx, videoCrop.cy, videoCrop.cw, videoCrop.ch, videoCrop.blankFromY)
        end
    end
end, emu.eventType.endFrame)"""
    if not lua.rstrip().endswith(old_endframe_tail):
        raise RuntimeError("Could not locate endFrame tail in LUA_TEMPLATE")
    idx = lua.rfind(old_endframe_tail)
    lua = lua[:idx] + new_endframe_tail + lua[idx + len(old_endframe_tail) :]

    lua_selected = "{" + ", ".join(f"[{json.dumps(name)}] = true" for name in sorted(selected)) + "}"
    return (
        lua.replace("__TAG__", json.dumps("barba"))
        .replace("__CAP_DIR__", json.dumps(raw_dir.as_posix()))
        .replace("__SELECTED__", lua_selected)
    )


def encode_mp4_mf(
    encoder_exe: Path,
    raw_path: Path,
    out_mp4: Path,
    w: int,
    h: int,
    scale: int,
    fps: int,
    mbps: int,
) -> int:
    frame_bytes = w * h * 4
    n_frames = raw_path.stat().st_size // frame_bytes
    if n_frames <= 0:
        raise RuntimeError(f"No frames captured in {raw_path}")
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    res = subprocess.run(
        [
            str(encoder_exe),
            str(raw_path),
            str(out_mp4),
            str(w),
            str(h),
            str(scale),
            str(fps),
            str(mbps),
        ],
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        raise RuntimeError(f"Media Foundation encoder failed for {out_mp4.name}:\n{res.stdout}\n{res.stderr}")
    return n_frames


def encode_mp4_ffmpeg(
    ffmpeg_exe: str,
    raw_path: Path,
    out_mp4: Path,
    w: int,
    h: int,
    scale: int,
    fps: int,
    crf: int,
) -> int:
    frame_bytes = w * h * 4
    n_frames = raw_path.stat().st_size // frame_bytes
    if n_frames <= 0:
        raise RuntimeError(f"No frames captured in {raw_path}")
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg_exe,
        "-y",
        "-f",
        "rawvideo",
        "-pixel_format",
        "rgba",
        "-video_size",
        f"{w}x{h}",
        "-framerate",
        str(fps),
        "-i",
        str(raw_path),
        "-an",
        "-vf",
        f"scale={w * scale}:{h * scale}:flags=neighbor",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-preset",
        "slow",
        "-crf",
        str(crf),
        "-movflags",
        "+faststart",
        str(out_mp4),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg failed for {out_mp4.name}:\n{res.stderr}")
    return n_frames


def main() -> None:
    parser = argparse.ArgumentParser(description="Capture 60fps MP4 intro clips from build/barba.nes")
    parser.add_argument("--rom", type=Path, default=ROOT / "build" / "barba.nes")
    parser.add_argument("--scenes", help="Comma-separated subset of scene names")
    parser.add_argument("--scale", type=int, default=4, help="Integer nearest-neighbor scale factor (default 4 -> 1024x896)")
    parser.add_argument("--fps", type=int, default=60, help="Output frame rate (default 60)")
    parser.add_argument("--mbps", type=int, default=12, help="H.264 target bitrate in Mbps for Media Foundation (default 12)")
    parser.add_argument("--crf", type=int, default=14, help="x264 CRF quality if --use-ffmpeg is set (default 14)")
    parser.add_argument("--use-ffmpeg", action="store_true", help="Encode via ffmpeg instead of Windows Media Foundation")
    parser.add_argument("--keep-raw", action="store_true", help="Keep raw .rgba buffers after encoding")
    parser.add_argument("--capture-only", action="store_true", help="Only run Mesen capture (skip encoding)")
    parser.add_argument("--encode-only", action="store_true", help="Encode existing .rgba buffers in build/intro-clips-raw")
    args = parser.parse_args()

    all_names = set(SCENE_ORDER)
    if args.scenes:
        selected = {s.strip() for s in args.scenes.split(",") if s.strip()}
        unknown = selected - all_names
        if unknown:
            raise SystemExit(f"Unknown scene(s): {', '.join(sorted(unknown))}")
    else:
        selected = all_names

    encoder_exe = None
    ffmpeg_exe = None
    if not args.capture_only:
        if args.use_ffmpeg:
            ffmpeg_exe = find_ffmpeg()
        else:
            encoder_exe = ensure_encoder()

    if not args.encode_only:
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        for name in selected:
            raw_path = RAW_DIR / f"barba_{name}.rgba"
            if raw_path.exists():
                raw_path.unlink()

        lua_path = ROOT / "build" / "intro_clips_barba.lua"
        lua_path.write_text(build_video_lua(selected, RAW_DIR), encoding="utf-8")

        rc = emulator_test.run(lua_path, args.rom, timeout=480)
        if rc != 0:
            raise SystemExit(f"Mesen capture failed with exit code {rc}")

        if args.capture_only:
            print("Capture complete (--capture-only).")
            return

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = []
    for idx, (name, w, h, _n, _fps) in enumerate(fe.SCENES, start=1):
        if name not in selected:
            continue
        raw_path = RAW_DIR / f"barba_{name}.rgba"
        out_mp4 = OUT_DIR / f"{idx:02d}_{name}.mp4"
        if args.use_ffmpeg:
            n_frames = encode_mp4_ffmpeg(ffmpeg_exe, raw_path, out_mp4, w, h, args.scale, args.fps, args.crf)
        else:
            n_frames = encode_mp4_mf(encoder_exe, raw_path, out_mp4, w, h, args.scale, args.fps, args.mbps)
        secs = n_frames / float(args.fps)
        size_kb = out_mp4.stat().st_size // 1024
        print(f"Encoded {out_mp4.name}: {n_frames} frames ({secs:.2f}s) -> {size_kb} KB")
        manifest.append(
            {
                "index": idx,
                "scene": name,
                "file": out_mp4.name,
                "width": w * args.scale,
                "height": h * args.scale,
                "fps": args.fps,
                "frames": n_frames,
                "seconds": round(secs, 2),
                "bytes": out_mp4.stat().st_size,
            }
        )
        if not args.keep_raw:
            raw_path.unlink(missing_ok=True)

    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Done: {len(manifest)} clips in {OUT_DIR}")


if __name__ == "__main__":
    main()
