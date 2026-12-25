#!/usr/bin/env python3
"""WATER_ANIM: animated water (all 32 frames of water_still.png).

generate_atlas.py also writes assets/textures/water_frames.bin (every frame as a padded
20x20 atlas cell). The game copies the next frame into the water cell of the block
atlas every 0.1 s: no shader, mesh or UV change.

Usage: python3 tools/apply_water_anim.py   (project root; apply_water_tile.py first)
Idempotent; makes *.before_water_anim backups first.
"""
import shutil
import sys
from pathlib import Path

MARK = "WATER_ANIM"

WATER_HPP = '''#pragma once

// WATER_ANIM: plays the water animation inside the block atlas.

#include <GL/glew.h>

#include <string>
#include <vector>

class WaterAnimation {
public:
    // The atlas must already hold frame 0 in the water tile (generate_atlas.py does).
    // Call only while the OpenGL context is current.
    bool initialize(GLuint blockAtlas, const std::string& framesPath);
    void update(float deltaTime);
    bool isActive() const { return frameCount > 1; }

private:
    GLuint atlas{0};
    std::vector<unsigned char> frames;
    int frameCount{0};
    int currentFrame{0};
    int cellX{0};
    int cellY{0};
    float timer{0.0f};
    bool regenerateMipmaps{false};

    void upload() const;
};
'''

WATER_CPP = '''#include "WaterAnimation.hpp"

#include "Chunk.hpp"
#include "TextureAtlasLayout.hpp"

#include <algorithm>
#include <fstream>

namespace {

constexpr int Cell = TextureAtlasLayout::BlockCellSize;
constexpr std::size_t FrameBytes = static_cast<std::size_t>(Cell) * Cell * 4;
constexpr float FrameSeconds = 0.1f;   // Minecraft: 2 ticks per water frame

}

bool WaterAnimation::initialize(GLuint blockAtlas, const std::string& framesPath) {
    frames.clear();
    frameCount = 0;
    currentFrame = 0;
    timer = 0.0f;
    atlas = 0;

    std::ifstream file(framesPath, std::ios::binary | std::ios::ate);
    if (!file) return false;
    const std::streamsize size = file.tellg();
    if (size < static_cast<std::streamsize>(FrameBytes)
        || static_cast<std::size_t>(size) % FrameBytes != 0) {
        return false;
    }
    frames.resize(static_cast<std::size_t>(size));
    file.seekg(0);
    file.read(reinterpret_cast<char*>(frames.data()), size);
    if (!file) {
        frames.clear();
        return false;
    }
    frameCount = static_cast<int>(static_cast<std::size_t>(size) / FrameBytes);

    const int tile = static_cast<int>(TextureTile::Water);
    cellX = (tile % TextureAtlasLayout::BlockColumns) * Cell;
    cellY = (tile / TextureAtlasLayout::BlockColumns) * Cell;
    atlas = blockAtlas;

    GLint previous = 0;
    GLint minFilter = GL_NEAREST;
    glActiveTexture(GL_TEXTURE0);
    glGetIntegerv(GL_TEXTURE_BINDING_2D, &previous);
    glBindTexture(GL_TEXTURE_2D, atlas);
    glGetTexParameteriv(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, &minFilter);
    glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previous));
    regenerateMipmaps = minFilter != GL_NEAREST && minFilter != GL_LINEAR;
    return true;
}

void WaterAnimation::update(float deltaTime) {
    if (frameCount <= 1 || atlas == 0) return;
    timer += std::clamp(deltaTime, 0.0f, 0.25f);
    if (timer < FrameSeconds) return;
    const int steps = static_cast<int>(timer / FrameSeconds);
    timer -= static_cast<float>(steps) * FrameSeconds;
    currentFrame = (currentFrame + steps) % frameCount;
    upload();
}

void WaterAnimation::upload() const {
    GLint previous = 0;
    glActiveTexture(GL_TEXTURE0);
    glGetIntegerv(GL_TEXTURE_BINDING_2D, &previous);
    glBindTexture(GL_TEXTURE_2D, atlas);
    glTexSubImage2D(GL_TEXTURE_2D, 0, cellX, cellY, Cell, Cell, GL_RGBA,
                    GL_UNSIGNED_BYTE,
                    frames.data() + static_cast<std::size_t>(currentFrame) * FrameBytes);
    if (regenerateMipmaps) glGenerateMipmap(GL_TEXTURE_2D);
    glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previous));
}
'''

FRAMES_FUNCTION = '''def write_water_frames(source_dir, output_dir):
    """WATER_ANIM: every frame of water_still.png as a padded, tinted atlas cell
    (20x20 RGBA, same padding as atlas.png) in water_frames.bin."""
    path = resolve_tile_path(source_dir, "blocks/water_still.png")
    if path is None:
        return
    rows = read_rgba_png(path)
    width = len(rows[0]) // 4
    if width <= 0 or len(rows) % width != 0:
        return
    count = len(rows) // width
    out = bytearray()
    for index in range(count):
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
        for y in range(-PADDING, BLOCK_TILE_SIZE + PADDING):
            source_y = min(max(y, 0), BLOCK_TILE_SIZE - 1)
            for x in range(-PADDING, BLOCK_TILE_SIZE + PADDING):
                source_x = min(max(x, 0), BLOCK_TILE_SIZE - 1)
                out += frame[source_y][source_x * 4:source_x * 4 + 4]
    target = Path(output_dir) / "water_frames.bin"
    target.write_bytes(bytes(out))
    print(f"Wrote {target} ({count} water frames)")


def main():
'''

EDITS = {
    "assets/textures/generate_atlas.py": [
        ("def main():\n", FRAMES_FUNCTION),
        ('        print(f"Wrote {output_path} ({width}x{len(rows)}, RGBA)")\n',
         '        print(f"Wrote {output_path} ({width}x{len(rows)}, RGBA)")\n'
         "    write_water_frames(source_dir, output_dir)   # WATER_ANIM\n"),
    ],
    "CMakeLists.txt": [
        ("    src/ShadowMap.cpp\n",
         "    src/ShadowMap.cpp\n    src/WaterAnimation.cpp   # WATER_ANIM\n"),
    ],
    "src/main.cpp": [
        ('#include "ShadowMap.hpp"\n',
         '#include "ShadowMap.hpp"\n#include "WaterAnimation.hpp"   // WATER_ANIM\n'),
        ('    if (!shadowMap.initialize()) {\n'
         '        std::cerr << "Warning: dynamic shadows are disabled\\n";\n'
         '    }\n',
         '    if (!shadowMap.initialize()) {\n'
         '        std::cerr << "Warning: dynamic shadows are disabled\\n";\n'
         '    }\n'
         '    // WATER_ANIM: frames are written next to the atlas by generate_atlas.py.\n'
         '    WaterAnimation waterAnimation;\n'
         '    if (!waterAnimation.initialize(\n'
         '            textureAtlas,\n'
         '            (std::filesystem::path(blockAtlasPath).parent_path()\n'
         '             / "water_frames.bin").string())) {\n'
         '        std::cerr << "Warning: water animation unavailable (run "\n'
         '                     "assets/textures/generate_atlas.py); water stays still\\n";\n'
         '    }\n'),
        ("        dayNight.update(deltaTime);\n",
         "        dayNight.update(deltaTime);\n        waterAnimation.update(deltaTime);   // WATER_ANIM\n"),
    ],
}


def main():
    texts = {}
    for name in EDITS:
        path = Path(name)
        if not path.exists():
            print("ERROR: missing", name, "(run from the project root)")
            return 1
        texts[name] = path.read_text()
    if any(MARK in t for t in texts.values()):
        print("Already applied, nothing to do.")
        return 0
    if "WATER_ALPHA" not in texts["assets/textures/generate_atlas.py"]:
        print("ERROR: run tools/apply_water_tile.py first")
        return 1
    for name, edits in EDITS.items():
        for old, _ in edits:
            if texts[name].count(old) != 1:
                print("ERROR: anchor not found exactly once in", name, ":", old.strip()[:70])
                return 1
    for name in EDITS:
        backup = Path(name + ".before_water_anim")
        if not backup.exists():
            shutil.copy2(name, backup)
            print("Backup:", backup)
    Path("src/WaterAnimation.hpp").write_text(WATER_HPP)
    Path("src/WaterAnimation.cpp").write_text(WATER_CPP)
    for name, edits in EDITS.items():
        text = texts[name]
        for old, new in edits:
            text = text.replace(old, new, 1)
        Path(name).write_text(text)
    for name in EDITS:
        if MARK not in Path(name).read_text():
            for other in EDITS:
                shutil.copy2(other + ".before_water_anim", other)
            print("ERROR: verification failed, backups restored")
            return 1
    print("Water animation applied. Now run: python3 assets/textures/generate_atlas.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
