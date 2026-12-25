#!/usr/bin/env python3
"""LAVA_ANIM: animated lava (still + flowing look), from your lava_still.png (16x320) and lava_flow.png (32x512).
 * Needs apply_lava.py applied first.
 * The tops of lava use the still animation, the sides the flowing one (a second block tile `LavaFlowTile`).
 * The frames are written next to your atlas (lava_still_frames.bin / lava_flow_frames.bin, 4 steps between
   frames blended = smooth like Minecraft's interpolated lava) by this script, which needs Pillow (you have it).
 * New header src/LavaAnimation.hpp (like WaterFlowAnimation) + main.cpp (include, 2 animators, update).
Put lava_flow.png (the 32x512 picture) in assets/textures/blocks/ (lava_still.png is already used).
Run from the project root:  python3 apply_lava_anim.py [--dry-run]   then cbuild.
Marker LAVA_ANIM, backups <file>.before_lava_anim. Nothing is written unless every edit applies."""
import math
import re
import sys
from pathlib import Path

MARK = "LAVA_ANIM"
BACKUP = ".before_lava_anim"
STATE = {}


def find_root():
    here = Path(__file__).resolve().parent
    for c in (Path.cwd(), here, here.parent):
        if (c / "src" / "Chunk.hpp").exists():
            return c
    sys.exit("src/Chunk.hpp not found - run from the project root.")


def rep(t, old, new, label, count=1):
    n = t.count(old)
    if n != count:
        raise ValueError(f"{label}: anchor found {n} times (expected {count}): {old.strip()[:90]!r}")
    return t.replace(old, new)


def t_chunk(t):
    if "LavaStill" not in t:
        raise ValueError("apply_lava.py was not applied (no LavaStill tile)")
    t = rep(t, "    LavaStill\n};", f"    LavaStill,\n    LavaFlowTile   // {MARK}\n}};", "tile enum")
    t = rep(t, "                                         face, lavaCell ? TextureTile::LavaStill\n",
            f"                                         face, lavaCell ? (flat ? TextureTile::LavaStill\n"
            f"                                                                : TextureTile::LavaFlowTile)   // {MARK}\n",
            "face tile")
    return t


def t_atlas_cpp(t):
    anchor = ("            std::cerr << \"Could not add block texture '\" << lavaPath << \"'\\n\";\n"
              "        }\n    }\n")
    code = (f"    // {MARK}: the side look of lava, by enum index.\n"
            "    {\n"
            "        LoadedImage lavaSide;\n"
            "        const std::filesystem::path sidePath = directory / \"lava_side.png\";\n"
            "        if (!loadPngRgba(sidePath.string(), lavaSide)\n"
            "            || !copyAtlasTile(atlas, lavaSide, static_cast<int>(TextureTile::LavaFlowTile),\n"
            "                              TextureAtlasLayout::BlockTileSize, TextureAtlasLayout::BlockPadding,\n"
            "                              TextureAtlasLayout::BlockColumns)) {\n"
            "            std::cerr << \"Could not add block texture '\" << sidePath << \"'\\n\";\n"
            "        }\n    }\n")
    return rep(t, anchor, anchor + code, "atlas code")


def t_layout(t):
    m = re.search(r"constexpr int BlockRows = (\d+);", t)
    if m is None:
        raise ValueError("BlockRows not found")
    if int(m.group(1)) < STATE["block_rows"]:
        t = t.replace(m.group(0), f"constexpr int BlockRows = {STATE['block_rows']};   // {MARK} (was {m.group(1)})", 1)
    return t


def t_main(t):
    t = rep(t, '#include "WaterFlowAnimation.hpp"   // WATER_FLOW_LOOK\n',
            '#include "WaterFlowAnimation.hpp"   // WATER_FLOW_LOOK\n#include "LavaAnimation.hpp"   // LAVA_ANIM\n',
            "include")
    t = rep(t, "    CelestialRenderer celestialRenderer;\n    if (!celestialRenderer.initialize(\"assets/textures/gui\")) {",
            "    // LAVA_ANIM: animated lava tiles (frames written next to the atlas by apply_lava_anim.py).\n"
            "    LavaAnimation lavaStillAnimation;\n    LavaAnimation lavaFlowAnimation;\n"
            "    {\n"
            "        const std::string atlasDirectory = std::filesystem::path(blockAtlasPath).parent_path().string();\n"
            "        if (!lavaStillAnimation.initialize(textureAtlas, atlasDirectory + \"/lava_still_frames.bin\",\n"
            "                                           static_cast<int>(TextureTile::LavaStill))\n"
            "            || !lavaFlowAnimation.initialize(textureAtlas, atlasDirectory + \"/lava_flow_frames.bin\",\n"
            "                                             static_cast<int>(TextureTile::LavaFlowTile))) {\n"
            "            std::cerr << \"Warning: lava animation unavailable (run apply_lava_anim.py); lava stays still\\n\";\n"
            "        }\n    }\n"
            "    CelestialRenderer celestialRenderer;\n    if (!celestialRenderer.initialize(\"assets/textures/gui\")) {",
            "init")
    t = rep(t, "        waterFlowAnimation.update(deltaTime);   // WATER_FLOW_LOOK\n",
            "        waterFlowAnimation.update(deltaTime);   // WATER_FLOW_LOOK\n"
            "        lavaStillAnimation.update(deltaTime);   // LAVA_ANIM\n        lavaFlowAnimation.update(deltaTime);\n",
            "update")
    return t


HEADER = r'''#pragma once

// LAVA_ANIM: plays an animation inside one tile of the block atlas (like WaterFlowAnimation).
// The file holds: uint32 little endian = milliseconds per step, then one padded cell (RGBA) per step.

#include <GL/glew.h>

#include "TextureAtlasLayout.hpp"

#include <cstddef>
#include <cstdint>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>

class LavaAnimation {
public:
    bool initialize(GLuint atlasTexture, const std::string& framesPath, int tileIndex) {
        atlas = atlasTexture;
        tile = tileIndex;
        std::ifstream input(framesPath, std::ios::binary);
        if (!input) return false;
        const std::vector<unsigned char> bytes((std::istreambuf_iterator<char>(input)),
                                               std::istreambuf_iterator<char>());
        if (bytes.size() < 4 + CellBytes || (bytes.size() - 4) % CellBytes != 0) return false;
        const std::uint32_t milliseconds = static_cast<std::uint32_t>(bytes[0])
            | static_cast<std::uint32_t>(bytes[1]) << 8
            | static_cast<std::uint32_t>(bytes[2]) << 16
            | static_cast<std::uint32_t>(bytes[3]) << 24;
        if (milliseconds == 0 || milliseconds > 5000) return false;
        stepSeconds = static_cast<float>(milliseconds) / 1000.0f;
        frames.assign(bytes.begin() + 4, bytes.end());
        count = frames.size() / CellBytes;
        return true;
    }

    void update(float deltaTime) {
        if (count == 0 || deltaTime <= 0.0f) return;
        elapsed += deltaTime;
        const std::size_t frame = static_cast<std::size_t>(elapsed / stepSeconds) % count;
        if (frame == shown) return;
        shown = frame;
        GLint previousActive = 0;
        GLint previousTexture = 0;
        GLint previousAlignment = 4;
        glGetIntegerv(GL_ACTIVE_TEXTURE, &previousActive);
        glActiveTexture(GL_TEXTURE0);
        glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
        glGetIntegerv(GL_UNPACK_ALIGNMENT, &previousAlignment);
        glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
        glBindTexture(GL_TEXTURE_2D, atlas);
        const int column = tile % TextureAtlasLayout::BlockColumns;
        const int row = tile / TextureAtlasLayout::BlockColumns;
        glTexSubImage2D(GL_TEXTURE_2D, 0, column * Cell, row * Cell, Cell, Cell,
                        GL_RGBA, GL_UNSIGNED_BYTE, frames.data() + shown * CellBytes);
        glPixelStorei(GL_UNPACK_ALIGNMENT, previousAlignment);
        glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
        glActiveTexture(static_cast<GLenum>(previousActive));
    }

private:
    static constexpr int Cell = TextureAtlasLayout::BlockCellSize;
    static constexpr std::size_t CellBytes = static_cast<std::size_t>(Cell) * Cell * 4;

    GLuint atlas{0};
    int tile{0};
    float stepSeconds{0.05f};
    float elapsed{0.0f};
    std::size_t count{0};
    std::size_t shown{static_cast<std::size_t>(-1)};
    std::vector<unsigned char> frames;
};
'''

TILE = 16
PAD = 2
SUBSTEPS = 4          # blended steps between two frames
STEP_MS = 25          # 4 blended steps x 25 ms = 100 ms per frame, like Minecraft (2 ticks)


def find_png(root, name):
    cands = [root / "assets" / "textures" / "blocks" / name, root / "nether" / "assets" / "textures" / "block" / name]
    cands += [h for h in root.rglob(name) if not any(p.startswith("build") for p in h.parts)]
    return next((c for c in cands if c.exists()), None)


def make_cells(strip_path, frame_size, Image):
    strip = Image.open(strip_path).convert("RGBA")
    if strip.width != frame_size or strip.height % frame_size != 0:
        raise ValueError(f"{strip_path.name}: expected a {frame_size}-wide strip of square frames, got {strip.size}")
    count = strip.height // frame_size
    frames = [strip.crop((0, i * frame_size, frame_size, (i + 1) * frame_size)).resize((TILE, TILE), Image.NEAREST)
              for i in range(count)]
    cells = []
    for i in range(count):
        a, b = frames[i], frames[(i + 1) % count]
        for k in range(SUBSTEPS):
            blended = Image.blend(a, b, k / SUBSTEPS)
            cell = Image.new("RGBA", (TILE + 2 * PAD, TILE + 2 * PAD))
            cell.paste(blended, (PAD, PAD))
            px = cell.load()
            bp = blended.load()
            for y in range(-PAD, TILE + PAD):
                for x in range(-PAD, TILE + PAD):
                    px[x + PAD, y + PAD] = bp[min(max(x, 0), TILE - 1), min(max(y, 0), TILE - 1)]
            cells.append(cell.tobytes())
    return frames[0], b"".join(cells)


def main():
    root = find_root()
    dry = "--dry-run" in sys.argv
    chunk_path = root / "src" / "Chunk.hpp"
    chunk_old = chunk_path.read_text(encoding="utf-8")
    if MARK in chunk_old:
        print(f"{MARK}: already applied.")
        return
    still = find_png(root, "lava_still.png")
    flow = find_png(root, "lava_flow.png")
    if still is None or flow is None:
        sys.exit(f"{MARK}: nothing changed. Missing {'lava_still.png' if still is None else 'lava_flow.png'}: "
                 "put it in assets/textures/blocks/")
    try:
        from PIL import Image
    except ImportError:
        sys.exit(f"{MARK}: nothing changed. Pillow is missing.")
    try:
        first_still, still_cells = make_cells(still, 16, Image)
        first_flow, flow_cells = make_cells(flow, 32, Image)
    except ValueError as error:
        sys.exit(f"{MARK}: nothing changed. {error}")

    em = re.search(r"enum class TextureTile\s*(?::\s*[\w:]+\s*)?\{(.*?)\n\};", chunk_old, re.S)
    body = re.sub(r"//[^\n]*|/\*.*?\*/|^[ \t]*#[^\n]*", "", em.group(1), flags=re.S | re.M)
    STATE["block_rows"] = math.ceil((len([x for x in body.split(",") if x.strip()]) + 3) / 6)

    jobs = [("src/Chunk.hpp", t_chunk), ("src/TextureAtlas.cpp", t_atlas_cpp),
            ("src/TextureAtlasLayout.hpp", t_layout), ("src/main.cpp", t_main)]
    plan = []
    for rel, fn in jobs:
        path = root / rel
        if not path.exists():
            sys.exit(f"{MARK}: nothing changed. {rel} not found.")
        old = path.read_text(encoding="utf-8")
        try:
            new = fn(old)
        except ValueError as error:
            sys.exit(f"{MARK}: nothing changed. {rel}: {error}\nThe file was edited? Send it to me.")
        plan.append((path, old, new))

    blocks_dir = root / "assets" / "textures" / "blocks"
    atlas_dirs = {h.parent for h in root.rglob("water_flow_frames.bin")}
    if not atlas_dirs:
        sys.exit(f"{MARK}: nothing changed. water_flow_frames.bin not found: where is the atlas folder? "
                 "Run assets/textures/generate_atlas.py once.")
    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} files, tiles, frames for {len(atlas_dirs)} atlas folder(s)")
        return
    for path, old, new in plan:
        backup = path.with_name(path.name + BACKUP)
        if not backup.exists():
            backup.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"  {path.relative_to(root)}: patched")
    (root / "src" / "LavaAnimation.hpp").write_text(HEADER, encoding="utf-8")
    first_flow.save(blocks_dir / "lava_side.png")
    first_still.save(blocks_dir / "lava.png")
    print("  assets/textures/blocks/lava.png and lava_side.png: first frames")
    for directory in sorted(atlas_dirs):
        (directory / "lava_still_frames.bin").write_bytes(STEP_MS.to_bytes(4, "little") + still_cells)
        (directory / "lava_flow_frames.bin").write_bytes(STEP_MS.to_bytes(4, "little") + flow_cells)
        print(f"  frames written in {directory.relative_to(root)}")
    # the side tile must exist in build copies of the block pictures too
    for build in root.glob("build*"):
        target = build / "assets" / "textures" / "blocks"
        if target.is_dir():
            first_flow.save(target / "lava_side.png")
            first_still.save(target / "lava.png")
    print(f"{MARK}: done. Rebuild: cbuild")


main()
