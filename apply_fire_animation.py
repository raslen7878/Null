#!/usr/bin/env python3
"""apply_fire_animation.py - animated fire.  Needs apply_fire.py and apply_fire_textures.py.

Works like your water animation: generate_atlas.py writes the animation frames of your
fire_0.png / fire_1.png strips (in the order and speed of their .mcmeta) to
assets/textures/fire_frames_0.bin / fire_frames_1.bin, and at run time a small class
(src/FireAnimation.hpp, header only - no CMake change) copies the current frame into the
two fire tiles of the block atlas 20 times a second.

What it does
  * copies your two strips (+ .mcmeta) into assets/textures/fire_source/
  * adds write_fire_frames() to generate_atlas.py and runs it
  * creates src/FireAnimation.hpp
  * main.cpp: include, initialise next to the water animation, update every frame

Run from the project root:
    python3 apply_fire_animation.py --source ~/Templates/tests --dry-run
    python3 apply_fire_animation.py --source ~/Templates/tests
(no --source needed if the strips are already below assets/textures/)
Backups: <name>.before_fire_anim.  Nothing is written unless everything is found.
"""
import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

TAG = "before_fire_anim"
MARKER_PY = "def write_fire_frames("

WRITE_FIRE_FRAMES = '''def write_fire_frames(source_dir, output_dir):
    """FIRE_ANIM: the animation of fire_0.png / fire_1.png (strips of 16x16 frames) as
    padded atlas cells (20x20 RGBA) in fire_frames_0.bin / fire_frames_1.bin. File layout:
    uint32 little endian = milliseconds per step, then one cell per step (the order and
    the speed come from the .mcmeta, default 1 tick = 50 ms per frame)."""
    import json
    for slot, name in enumerate(("fire_0.png", "fire_1.png")):
        path = Path(source_dir) / "fire_source" / name
        if not path.exists():
            continue
        rows = read_rgba_png(path)
        width = len(rows[0]) // 4
        if width <= 0 or len(rows) % width != 0:
            continue
        count = len(rows) // width
        animation = {}
        meta = path.with_name(name + ".mcmeta")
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
        target = Path(output_dir) / f"fire_frames_{slot}.bin"
        target.write_bytes(bytes(out))
        print(f"Wrote {target} ({len(steps)} fire steps)")


def main():'''

FIRE_ANIMATION_HPP = '''#pragma once

// FIRE_ANIM: animates the two fire tiles of the block atlas (like WaterAnimation).
// generate_atlas.py writes fire_frames_0.bin / fire_frames_1.bin next to the atlas.

#include <GL/glew.h>

#include "Chunk.hpp"
#include "TextureAtlasLayout.hpp"

#include <cstddef>
#include <cstdint>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>

class FireAnimation {
public:
    // `directory` is the folder of the atlas (it holds fire_frames_0.bin and _1.bin).
    bool initialize(GLuint atlasTexture, const std::string& directory) {
        atlas = atlasTexture;
        const TextureTile tiles[2] = {TextureTile::Fire, TextureTile::Fire2};
        for (int i = 0; i < 2; ++i) {
            Track& track = tracks[i];
            track.tile = static_cast<int>(tiles[i]);
            std::ifstream input(directory + "/fire_frames_" + std::to_string(i) + ".bin",
                                std::ios::binary);
            if (!input) continue;
            const std::vector<unsigned char> bytes((std::istreambuf_iterator<char>(input)),
                                                   std::istreambuf_iterator<char>());
            if (bytes.size() < 4 + CellBytes || (bytes.size() - 4) % CellBytes != 0) continue;
            const std::uint32_t milliseconds = static_cast<std::uint32_t>(bytes[0])
                | static_cast<std::uint32_t>(bytes[1]) << 8
                | static_cast<std::uint32_t>(bytes[2]) << 16
                | static_cast<std::uint32_t>(bytes[3]) << 24;
            if (milliseconds == 0 || milliseconds > 5000) continue;
            track.stepSeconds = static_cast<float>(milliseconds) / 1000.0f;
            track.frames.assign(bytes.begin() + 4, bytes.end());
            track.count = track.frames.size() / CellBytes;
            ready = true;
        }
        return ready;
    }

    void update(float deltaTime) {
        if (!ready || deltaTime <= 0.0f) return;
        elapsed += deltaTime;
        for (Track& track : tracks) {
            if (track.count == 0) continue;
            const std::size_t frame =
                static_cast<std::size_t>(elapsed / track.stepSeconds) % track.count;
            if (frame == track.shown) continue;
            track.shown = frame;
            upload(track);
        }
    }

private:
    static constexpr int Cell = TextureAtlasLayout::BlockCellSize;
    static constexpr std::size_t CellBytes = static_cast<std::size_t>(Cell) * Cell * 4;

    struct Track {
        int tile{0};
        float stepSeconds{0.05f};
        std::size_t count{0};
        std::size_t shown{static_cast<std::size_t>(-1)};
        std::vector<unsigned char> frames;
    };

    void upload(const Track& track) {
        GLint previousActive = 0;
        GLint previousTexture = 0;
        GLint previousAlignment = 4;
        glGetIntegerv(GL_ACTIVE_TEXTURE, &previousActive);
        glActiveTexture(GL_TEXTURE0);
        glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
        glGetIntegerv(GL_UNPACK_ALIGNMENT, &previousAlignment);
        glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
        glBindTexture(GL_TEXTURE_2D, atlas);
        const int column = track.tile % TextureAtlasLayout::BlockColumns;
        const int row = track.tile / TextureAtlasLayout::BlockColumns;
        glTexSubImage2D(GL_TEXTURE_2D, 0, column * Cell, row * Cell, Cell, Cell,
                        GL_RGBA, GL_UNSIGNED_BYTE,
                        track.frames.data() + track.shown * CellBytes);
        glPixelStorei(GL_UNPACK_ALIGNMENT, previousAlignment);
        glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
        glActiveTexture(static_cast<GLenum>(previousActive));
    }

    GLuint atlas{0};
    bool ready{false};
    float elapsed{0.0f};
    Track tracks[2];
};
'''

MAIN_INIT = '''// FIRE_ANIM: frames are written next to the atlas by generate_atlas.py.
    FireAnimation fireAnimation;
    if (!fireAnimation.initialize(
            textureAtlas,
            std::filesystem::path(blockAtlasPath).parent_path().string())) {
        std::cerr << "Warning: fire animation unavailable (run "
                     "assets/textures/generate_atlas.py); fire stays still\\n";
    }
    CelestialRenderer celestialRenderer;'''


def apply_text(text, find, replace, marker, regex=False):
    if marker in text:
        return text, "skipped"
    if regex:
        if len(re.findall(find, text)) != 1:
            return text, "missing"
        return re.sub(find, lambda m: replace.replace("@@", m.group(0)), text), "applied"
    if text.count(find) != 1:
        return text, "missing"
    return text.replace(find, replace), "applied"


def find_strip(name, roots):
    for base in roots:
        if base is None or not base.exists():
            continue
        if (base / name).is_file():
            return base / name
        for candidate in sorted(base.rglob(name)):
            if candidate.is_file():
                return candidate
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--source", type=Path, default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-atlas", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    textures = root / "assets" / "textures"
    problems = []

    chunk = root / "src/Chunk.hpp"
    if not chunk.exists() or "Fire2" not in chunk.read_text(encoding="utf-8"):
        problems.append("src/Chunk.hpp has no Fire2 tile - run apply_fire.py and "
                        "apply_fire_textures.py first")

    keep = textures / "fire_source"
    search = [args.source.expanduser().resolve() if args.source else None, keep, textures]
    strips = {}
    for name in ("fire_0.png", "fire_1.png"):
        found = find_strip(name, search)
        if found is None:
            problems.append(f"{name} not found (use --source DIR)")
        else:
            strips[name] = found
            print(f"  found {name}: {found}")

    changes = {}
    for relative, edits in (
        ("assets/textures/generate_atlas.py", [
            ("write_fire_frames function", "def main():", WRITE_FIRE_FRAMES, MARKER_PY, False),
            ("call it", r"\n    write_water_frames\(source_dir, output_dir\)[^\n]*\n",
             "@@    write_fire_frames(source_dir, output_dir)   # FIRE_ANIM\n",
             "write_fire_frames(source_dir, output_dir)   # FIRE_ANIM", True),
        ]),
        ("src/main.cpp", [
            ("include", r'#include "WaterAnimation\.hpp"[^\n]*',
             '@@\n#include "FireAnimation.hpp"   // FIRE_ANIM', '#include "FireAnimation.hpp"', True),
            ("initialise", "CelestialRenderer celestialRenderer;", MAIN_INIT,
             "FireAnimation fireAnimation;", False),
            ("update", r"waterAnimation\.update\(deltaTime\);[^\n]*",
             "@@\n        fireAnimation.update(deltaTime);   // FIRE_ANIM",
             "fireAnimation.update(deltaTime);", True),
        ]),
    ):
        path = root / relative
        if not path.exists():
            problems.append(f"{relative}: file not found")
            continue
        text = original = path.read_text(encoding="utf-8")
        for label, find, replace, marker, is_regex in edits:
            text, status = apply_text(text, find, replace, marker, is_regex)
            print(f"  {status:8} {relative}: {label}")
            if status == "missing":
                problems.append(f"{relative}: anchor '{label}' not found exactly once")
        if text != original:
            changes[path] = text

    if problems:
        print("\nNOTHING WAS CHANGED. Problems:")
        for p in problems:
            print("  - " + p)
        return 1
    if args.dry_run:
        print(f"\nDry run OK: {len(changes)} file(s) would change, FireAnimation.hpp would "
              "be created.")
        return 0

    keep.mkdir(parents=True, exist_ok=True)
    for name, source in strips.items():
        for suffix in ("", ".mcmeta"):
            origin = source.with_name(name + suffix)
            if origin.exists() and origin.resolve() != (keep / (name + suffix)).resolve():
                shutil.copy2(origin, keep / (name + suffix))
    print(f"  strips are in {keep.relative_to(root)}/")

    header = root / "src" / "FireAnimation.hpp"
    header.write_text(FIRE_ANIMATION_HPP, encoding="utf-8")
    print("  wrote src/FireAnimation.hpp")
    for path, text in changes.items():
        backup = path.with_name(path.name + "." + TAG)
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"  wrote {path.relative_to(root)}")

    if not args.no_atlas:
        print("Regenerating atlases...")
        if subprocess.run([sys.executable, "generate_atlas.py"], cwd=textures).returncode != 0:
            print("generate_atlas.py failed (message above). The C++ edits are already applied.")
            return 1
    print("\nDone. Rebuild:  cmake --build build")
    return 0


if __name__ == "__main__":
    sys.exit(main())
