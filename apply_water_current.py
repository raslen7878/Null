#!/usr/bin/env python3
"""apply_water_current.py - flowing water pushes you, and looks like flowing water.
Needs apply_water_flow.py first.

1) CURRENT: standing / swimming in flowing water pushes you towards the lower side of the
   flow (the way Minecraft computes it from the water levels around you), also towards a
   drop where water pours over an edge. Still water and the middle of a lake do nothing.
   Strength: WaterCurrentAcceleration = 7 in main.cpp (about 1.4 blocks per second).
2) LOOK: your water_flow.png is used for flowing water.
     - side faces of ALL water, and the top of flowing / falling water -> the flow texture
     - the top of a source block keeps the still texture
   The flow texture is animated like your still water (frames from water_flow.png and its
   .mcmeta, tinted blue like the still water): generate_atlas.py writes
   water_flow_frames.bin and src/WaterFlowAnimation.hpp (new, header only) plays it.
Edits: Chunk.hpp, Chunk.cpp, WaterFlow.hpp, main.cpp, TextureAtlasLayout.hpp (only if the
block atlas is full), generate_atlas.py, and the new WaterFlowAnimation.hpp.

Run from the project root:
    python3 apply_water_current.py --dry-run
    python3 apply_water_current.py
Backups: <name>.before_water_current. Nothing is written unless ALL anchors are found.
"""
import argparse
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

TAG = "before_water_current"


class Edit:
    def __init__(self, label, kind, find, replace, marker, required=True):
        self.label, self.kind, self.find, self.replace = label, kind, find, replace
        self.marker, self.required = marker, required


def lit(label, find, replace, marker, required=True):
    return Edit(label, "lit", find, replace, marker, required)


def rx(label, pattern, replace, marker, required=True):
    return Edit(label, "rx", pattern, replace, marker, required)


def fn(label, function, marker):
    return Edit(label, "fn", None, function, marker, True)


def append_to_enum(enum_regex, lines):
    def run(text):
        match = re.search(enum_regex + r"(.*?)(\n\};)", text, re.S)
        if not match:
            return None
        group = match.lastindex - 1
        body_lines = match.group(group).rstrip().split("\n")
        for index in range(len(body_lines) - 1, -1, -1):
            code, separator, comment = body_lines[index].partition("//")
            if code.strip():
                code = code.rstrip()
                if not code.endswith(","):
                    code += ","
                body_lines[index] = code + ((" " + separator + comment) if separator else "")
                break
        else:
            return None
        body = "\n".join(body_lines) + "\n" + "\n".join(lines)
        return text[:match.start(group)] + body + text[match.end(group):]
    return run


def block_tiles_edit(text):
    match = re.search(r"(BLOCK_TILES\s*=\s*\()(.*?)(\n\))", text, re.S)
    if not match:
        return None
    body = match.group(2).rstrip()
    if not body.endswith(","):
        body += ","
    body += '\n    ("blocks/water_flow.png", "Water flow"),'
    return text[:match.start(2)] + body + text[match.end(2):]


WRITE_FLOW_FRAMES = '''def write_water_flow_frames(source_dir, output_dir):
    """WATER_FLOW_LOOK: the animation of water_flow.png (strip of square frames, tinted like
    the still water) as padded atlas cells in water_flow_frames.bin. Layout: uint32 little
    endian = milliseconds per step, then one 20x20 RGBA cell per step (order and speed from
    the .mcmeta, default 1 tick = 50 ms per frame)."""
    import json
    path = resolve_tile_path(source_dir, "blocks/water_flow.png")
    if path is None:
        return
    rows = read_rgba_png(path)
    width = len(rows[0]) // 4
    if width <= 0 or len(rows) % width != 0:
        return
    count = len(rows) // width
    animation = {}
    meta = Path(str(path) + ".mcmeta")
    if meta.exists():
        try:
            animation = json.loads(meta.read_text(encoding="utf-8")).get("animation", {})
        except ValueError:
            animation = {}
    base_ticks = max(1, int(animation.get("frametime", 1)))
    steps = []
    for entry in animation.get("frames") or list(range(count)):
        if isinstance(entry, dict):
            index = int(entry.get("index", 0))
            ticks = max(1, int(entry.get("time", base_ticks)))
        else:
            index, ticks = int(entry), base_ticks
        if 0 <= index < count:
            steps.extend([index] * ticks)
    if not steps:
        steps = list(range(count))
    cells = {}
    for index in sorted(set(steps)):
        frame = _resize_nearest(rows[index * width:(index + 1) * width],
                                width, width, BLOCK_TILE_SIZE)
        if _is_grey(frame):
            tinted = []
            for row in frame:
                new_row = bytearray(row)
                for i in range(0, len(new_row), 4):
                    for channel in range(3):
                        new_row[i + channel] = (new_row[i + channel]
                                                * WATER_TINT[channel] // 255)
                    new_row[i + 3] = WATER_ALPHA
                tinted.append(new_row)
            frame = tinted
        cell = bytearray()
        for y in range(-PADDING, BLOCK_TILE_SIZE + PADDING):
            source_y = min(max(y, 0), BLOCK_TILE_SIZE - 1)
            for x in range(-PADDING, BLOCK_TILE_SIZE + PADDING):
                source_x = min(max(x, 0), BLOCK_TILE_SIZE - 1)
                cell += frame[source_y][source_x * 4:source_x * 4 + 4]
        cells[index] = bytes(cell)
    out = bytearray((50).to_bytes(4, "little"))
    for index in steps:
        out += cells[index]
    target = Path(output_dir) / "water_flow_frames.bin"
    target.write_bytes(bytes(out))
    print(f"Wrote {target} ({len(steps)} flowing-water steps)")


def main():'''

CURRENT_AT = '''    // WATER_CURRENT: the horizontal direction (unit length, or zero) in which the water in
    // cell (x, y, z) pushes things. Minecraft's rule: towards the lower neighbouring water
    // levels, and towards a drop where the water pours over an edge.
    static Vec3 currentAt(const World& world, int x, int y, int z) {
        Block here = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, here) || !isAnyWater(here)) {
            return {0.0f, 0.0f, 0.0f};
        }
        const auto height = [&](int cellX, int cellY, int cellZ, Block cell) {
            Block above = Block::Air;
            return world.tryGetBlockAtWorld(cellX, cellY + 1, cellZ, above) && isAnyWater(above)
                ? 1.0f : waterSurfaceHeight(cell);
        };
        const float own = height(x, y, z, here);
        float sumX = 0.0f;
        float sumZ = 0.0f;
        for (const auto& direction : Horizontal) {
            const int nx = x + direction[0];
            const int nz = z + direction[1];
            Block neighbour = Block::Air;
            if (!world.tryGetBlockAtWorld(nx, y, nz, neighbour)) continue;
            float difference = 0.0f;
            if (isAnyWater(neighbour)) {
                difference = own - height(nx, y, nz, neighbour);
            } else if (!world.isSolidAtBlock(nx, y, nz)) {
                Block below = Block::Air;
                if (world.tryGetBlockAtWorld(nx, y - 1, nz, below) && isAnyWater(below)) {
                    difference = own - (height(nx, y - 1, nz, below) - 0.8889f);
                }
            }
            sumX += static_cast<float>(direction[0]) * difference;
            sumZ += static_cast<float>(direction[1]) * difference;
        }
        const float length = std::sqrt(sumX * sumX + sumZ * sumZ);
        if (length < 0.0001f) return {0.0f, 0.0f, 0.0f};
        return {sumX / length, 0.0f, sumZ / length};
    }

    std::size_t pending() const { return queue.size(); }'''

PUSH = '''// WATER_CURRENT: flowing water pushes the player towards the lower side of the flow.
        if (playerUpdated) {
            constexpr float WaterCurrentAcceleration = 7.0f;   // about 1.4 blocks per second
            const Vec3 feet = player.position();
            float pushX = 0.0f;
            float pushZ = 0.0f;
            for (const float lift : {0.4f, 1.1f}) {
                const Vec3 current = WaterFlow::currentAt(
                    world, static_cast<int>(std::floor(feet.x)),
                    static_cast<int>(std::floor(feet.y + lift)),
                    static_cast<int>(std::floor(feet.z)));
                pushX += current.x;
                pushZ += current.z;
            }
            const float pushLength = std::sqrt(pushX * pushX + pushZ * pushZ);
            if (pushLength > 0.001f) {
                const float scale = WaterCurrentAcceleration * deltaTime / pushLength;
                player.addImpulse({pushX * scale, 0.0f, pushZ * scale});
            }
        }
        droppedItems.update(world, inventory, player.position(), deltaTime);'''

MAIN_INIT = '''// WATER_FLOW_LOOK: animated flowing-water tile (frames written by generate_atlas.py).
    WaterFlowAnimation waterFlowAnimation;
    if (!waterFlowAnimation.initialize(
            textureAtlas,
            std::filesystem::path(blockAtlasPath).parent_path().string())) {
        std::cerr << "Warning: flowing water animation unavailable (run "
                     "assets/textures/generate_atlas.py); flowing water stays still\\n";
    }
    CelestialRenderer celestialRenderer;'''

ANIMATION_HPP = '''#pragma once

// WATER_FLOW_LOOK: animates the flowing-water tile of the block atlas (like WaterAnimation).
// generate_atlas.py writes water_flow_frames.bin next to the atlas.

#include <GL/glew.h>

#include "Chunk.hpp"
#include "TextureAtlasLayout.hpp"

#include <cstddef>
#include <cstdint>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>

class WaterFlowAnimation {
public:
    // `directory` is the folder of the atlas (it holds water_flow_frames.bin).
    bool initialize(GLuint atlasTexture, const std::string& directory) {
        atlas = atlasTexture;
        tile = static_cast<int>(TextureTile::WaterFlow);
        std::ifstream input(directory + "/water_flow_frames.bin", std::ios::binary);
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


def apply_edit(text, edit):
    if edit.marker in text:
        return text, "skipped"
    if edit.kind == "fn":
        result = edit.replace(text)
        return (text, "missing") if result is None else (result, "applied")
    if edit.kind == "rx":
        if len(re.findall(edit.find, text)) != 1:
            return text, "missing"
        return re.sub(edit.find, lambda m: edit.replace.replace("@@", m.group(0)), text), "applied"
    if text.count(edit.find) != 1:
        return text, "missing"
    return text.replace(edit.find, edit.replace), "applied"


def count_block_tiles(text):
    match = re.search(r"BLOCK_TILES\s*=\s*\((.*?)\n\)", text, re.S)
    return len(re.findall(r"^\s*\(\s*\"", match.group(1), re.M)) if match else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-atlas", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    textures = root / "assets" / "textures"
    problems = []

    chunk = root / "src" / "Chunk.hpp"
    if not chunk.exists() or "isAnyWater" not in chunk.read_text(encoding="utf-8"):
        problems.append("src/Chunk.hpp has no isAnyWater - run apply_water_flow.py first")
    if not (textures / "blocks" / "water_flow.png").exists():
        problems.append("assets/textures/blocks/water_flow.png not found")

    edits = {
        "src/Chunk.hpp": [
            fn("tile WaterFlow", append_to_enum(r"enum class TextureTile[^{]*\{", ["    WaterFlow"]),
               "    WaterFlow\n};"),
            lit("flow texture on water faces", "face, TextureTile::Water,",
                "face, (block == Block::Water\n"
                "                                                && (face == static_cast<int>(BlockFace::Top)\n"
                "                                                    || face == static_cast<int>(BlockFace::Bottom)))\n"
                "                                         ? TextureTile::Water : TextureTile::WaterFlow,",
                "? TextureTile::Water : TextureTile::WaterFlow,"),
        ],
        "src/Chunk.cpp": [
            rx("flowing water tile", r"if \(isAnyWater\(block\)\) return TextureTile::Water;",
               "if (block == Block::Water) return TextureTile::Water;\n"
               "    if (isFlowingWater(block)) return TextureTile::WaterFlow;",
               "if (isFlowingWater(block)) return TextureTile::WaterFlow;"),
        ],
        "src/WaterFlow.hpp": [
            lit("include cmath", "#include <cstddef>", "#include <cmath>\n#include <cstddef>",
                "#include <cmath>"),
            lit("currentAt", "    std::size_t pending() const { return queue.size(); }", CURRENT_AT,
                "static Vec3 currentAt("),
        ],
        "assets/textures/generate_atlas.py": [
            fn("BLOCK_TILES", block_tiles_edit, '("blocks/water_flow.png", "Water flow")'),
            lit("tint the flow texture like the still water",
                'if not relative_path.endswith("water_still.png"):',
                'if not (relative_path.endswith("water_still.png")\n'
                '            or relative_path.endswith("water_flow.png")):',
                'relative_path.endswith("water_flow.png")'),
            lit("flow frames function", "def main():", WRITE_FLOW_FRAMES, "def write_water_flow_frames("),
            rx("call it", r"\n    write_water_frames\(source_dir, output_dir\)[^\n]*\n",
               "@@    write_water_flow_frames(source_dir, output_dir)   # WATER_FLOW_LOOK\n",
               "write_water_flow_frames(source_dir, output_dir)   # WATER_FLOW_LOOK"),
        ],
        "src/main.cpp": [
            rx("include", r'#include "WaterAnimation\.hpp"[^\n]*',
               '@@\n#include "WaterFlowAnimation.hpp"   // WATER_FLOW_LOOK',
               '#include "WaterFlowAnimation.hpp"'),
            lit("initialise the animation", "CelestialRenderer celestialRenderer;", MAIN_INIT,
                "WaterFlowAnimation waterFlowAnimation;"),
            rx("update the animation", r"waterAnimation\.update\(deltaTime\);[^\n]*",
               "@@\n        waterFlowAnimation.update(deltaTime);   // WATER_FLOW_LOOK",
               "waterFlowAnimation.update(deltaTime);"),
            lit("push the player", "droppedItems.update(world, inventory, player.position(), deltaTime);",
                PUSH, "WaterFlow::currentAt("),
        ],
    }

    new_contents = {}
    print("Checking anchors...")
    for relative, file_edits in edits.items():
        path = root / relative
        if not path.exists():
            problems.append(f"{relative}: file not found")
            continue
        text = original = path.read_text(encoding="utf-8")
        for edit in file_edits:
            text, status = apply_edit(text, edit)
            print(f"  {status:8} {relative}: {edit.label}")
            if status == "missing":
                problems.append(f"{relative}: anchor '{edit.label}' not found as expected")
        if relative == "assets/textures/generate_atlas.py" and text != original:
            columns = re.search(r"\bBLOCK_COLUMNS = (\d+)", text)
            rows = re.search(r"\bBLOCK_ROWS = (\d+)", text)
            if columns and rows:
                tiles = count_block_tiles(text)
                needed = math.ceil(tiles / int(columns.group(1)))
                if needed > int(rows.group(1)):
                    text = re.sub(r"\bBLOCK_ROWS = \d+", f"BLOCK_ROWS = {needed}", text)
                    layout = root / "src" / "TextureAtlasLayout.hpp"
                    layout_text = layout.read_text(encoding="utf-8") if layout.exists() else ""
                    if re.search(r"\bBlockRows = \d+;", layout_text):
                        new_contents[layout] = re.sub(r"\bBlockRows = \d+;",
                                                      f"BlockRows = {needed};", layout_text)
                        print(f"  applied  src/TextureAtlasLayout.hpp: BlockRows = {needed} "
                              f"({tiles} tiles)")
                    else:
                        problems.append("src/TextureAtlasLayout.hpp: BlockRows not found "
                                        "(the block atlas must grow)")
        if text != original:
            new_contents[path] = text

    if problems:
        print("\nNOTHING WAS CHANGED. Problems:")
        for p in problems:
            print("  - " + p)
        print("\nSend me the files named above (current version) and I will fix the anchors.")
        return 1
    if args.dry_run:
        print(f"\nDry run OK: {len(new_contents)} file(s) would change, "
              "WaterFlowAnimation.hpp would be created.")
        return 0

    for path, text in new_contents.items():
        backup = path.with_name(path.name + "." + TAG)
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"  wrote {path.relative_to(root)}")
    (root / "src" / "WaterFlowAnimation.hpp").write_text(ANIMATION_HPP, encoding="utf-8")
    print("  wrote src/WaterFlowAnimation.hpp")
    if not args.no_atlas:
        atlas = textures / "atlas.png"
        backup = atlas.with_name("atlas.png." + TAG)
        if atlas.exists() and not backup.exists():
            shutil.copy2(atlas, backup)
        print("Regenerating atlases...")
        if subprocess.run([sys.executable, "generate_atlas.py"], cwd=textures).returncode != 0:
            print("generate_atlas.py failed (message above). The C++ edits are already applied.")
            return 1
    print("\nDone. Rebuild:  cmake --build build")
    print("Test: dig the shore of a lake and swim in the flow: it carries you; flowing water")
    print("      uses the flow texture and moves.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
