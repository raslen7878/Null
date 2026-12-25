#!/usr/bin/env python3
"""apply_held_voxel.py - held tools / food / materials get real thickness in the hand.

Today a held flat item (pickaxe, sword, ingot, apple...) is 5 flat layers stacked on top of
each other. This patch builds the same thing Minecraft does: one small cube per opaque pixel
of the icon (1/16 thick), so you see real edges and the pixel-art silhouette from the side,
exactly like the dropped items already do.

Only src/HandRenderer.hpp changes. The pose, the swing and the equip animation stay the same
(HandRenderer::Pose still controls size and position). Shields, blocks and the bare arm are
not touched. If anything fails to build the model, the old flat layers are used.

Run from the project root:
    python3 apply_held_voxel.py
    python3 apply_held_voxel.py --undo
Backup: src/HandRenderer.hpp.before_held_voxel
"""
import argparse
import shutil
import sys
from pathlib import Path

MARKER = "HELD_VOXEL"

INCLUDE_ANCHOR = "#include <string>\n#include <vector>\n"
INCLUDE_NEW = "#include <string>\n#include <unordered_map>\n#include <vector>\n"

CLEAR_ANCHOR = "        program = 0;\n    }\n"
CLEAR_NEW = ("        program = 0;\n"
             "        // HELD_VOXEL\n"
             "        heldVoxelCache.clear();\n"
             "        heldAtlasPixels.clear();\n"
             "        heldAtlasWidth = 0;\n"
             "        heldAtlasHeight = 0;\n"
             "        heldVoxelAtlas = 0;\n"
             "    }\n")

CALL_ANCHOR = "        const Call call = buildCall(held, swingProgress, equipProgress, skinTexture != 0,\n"
CALL_NEW = "        Call call = buildCall(held, swingProgress, equipProgress, skinTexture != 0,\n"

SWAP_ANCHOR = "        glGetBooleanv(GL_DEPTH_WRITEMASK, &previousDepthMask);\n"
SWAP_NEW = SWAP_ANCHOR + """        // HELD_VOXEL: replace the layered flat sprite by a real extruded model.
        if (call.kind == Kind::Sprite) {
            if (const std::vector<float>* voxel = heldVoxelFor(uiTileForItem(held), uiAtlas)) {
                call.vertices = *voxel;
            }
        }
"""

MEMBER_ANCHOR = "    static std::uint32_t itemKey(const ItemStack& stack) {\n"
MEMBER_NEW = """    // HELD_VOXEL: one cube per opaque icon pixel, cached per icon tile.
    std::unordered_map<int, std::vector<float>> heldVoxelCache;
    GLuint heldVoxelAtlas{0};
    std::vector<unsigned char> heldAtlasPixels;
    int heldAtlasWidth{0};
    int heldAtlasHeight{0};

    // HELD_VOXEL-GEOMETRY-BEGIN
    // The icon is mirrored (handle next to the hand), like the flat sprite it replaces.
    static std::vector<float> buildHeldVoxel(const unsigned char* rgba, int atlasWidth,
                                             int atlasHeight, const AtlasUvRect& uv) {
        std::vector<float> out;
        constexpr float eps = 1e-3f;
        const float vMin = std::min(uv.vTop, uv.vBottom);
        const float vMax = std::max(uv.vTop, uv.vBottom);
        const int left = static_cast<int>(std::floor(uv.u0 * static_cast<float>(atlasWidth) + eps));
        const int right = static_cast<int>(std::ceil(uv.u1 * static_cast<float>(atlasWidth) - eps));
        const int top = static_cast<int>(std::floor(vMin * static_cast<float>(atlasHeight) + eps));
        const int bottom = static_cast<int>(std::ceil(vMax * static_cast<float>(atlasHeight) - eps));
        const int width = right - left;
        const int height = bottom - top;
        if (rgba == nullptr || width < 1 || height < 1 || width > 256 || height > 256
            || left < 0 || top < 0 || right > atlasWidth || bottom > atlasHeight) {
            return out;
        }
        const auto opaque = [&](int column, int row) {
            if (column < 0 || row < 0 || column >= width || row >= height) return false;
            return rgba[(static_cast<std::size_t>(top + row) * atlasWidth
                         + static_cast<std::size_t>(left + column)) * 4 + 3] >= 128;
        };
        const float unit = 1.0f / static_cast<float>(std::max(width, height));
        const float t = 0.5f / 16.0f;  // half thickness: the slab is 1/16 of the item thick
        const float tint[4] = {1.0f, 1.0f, 1.0f, 0.0f};
        constexpr int order[6] = {0, 1, 2, 2, 3, 0};
        const auto quad = [&](const float (&corner)[4][3], float u, float v, float shade) {
            for (int index : order) pushVertex(out, corner[index], u, v, tint, shade);
        };
        for (int row = 0; row < height; ++row) {
            for (int column = 0; column < width; ++column) {
                if (!opaque(column, row)) continue;
                const float u = (static_cast<float>(left + column) + 0.5f)
                    / static_cast<float>(atlasWidth);
                const float v = (static_cast<float>(top + row) + 0.5f)
                    / static_cast<float>(atlasHeight);
                const float xa = (static_cast<float>(column) - static_cast<float>(width) * 0.5f) * unit;
                const float x0 = -(xa + unit);  // mirrored
                const float x1 = -xa;
                const float y1 = (static_cast<float>(height) * 0.5f - static_cast<float>(row)) * unit;
                const float y0 = y1 - unit;
                const float front[4][3] = {{x0, y0, t}, {x1, y0, t}, {x1, y1, t}, {x0, y1, t}};
                const float back[4][3] = {{x1, y0, -t}, {x0, y0, -t}, {x0, y1, -t}, {x1, y1, -t}};
                quad(front, u, v, 1.0f);
                quad(back, u, v, 0.85f);
                // The face at x0 is the original right neighbour, the face at x1 the left one.
                if (!opaque(column + 1, row)) {
                    const float side[4][3] = {{x0, y0, -t}, {x0, y0, t}, {x0, y1, t}, {x0, y1, -t}};
                    quad(side, u, v, 0.8f);
                }
                if (!opaque(column - 1, row)) {
                    const float side[4][3] = {{x1, y0, t}, {x1, y0, -t}, {x1, y1, -t}, {x1, y1, t}};
                    quad(side, u, v, 0.8f);
                }
                if (!opaque(column, row - 1)) {
                    const float side[4][3] = {{x0, y1, t}, {x1, y1, t}, {x1, y1, -t}, {x0, y1, -t}};
                    quad(side, u, v, 0.95f);
                }
                if (!opaque(column, row + 1)) {
                    const float side[4][3] = {{x0, y0, -t}, {x1, y0, -t}, {x1, y0, t}, {x0, y0, t}};
                    quad(side, u, v, 0.7f);
                }
            }
        }
        return out;
    }
    // HELD_VOXEL-GEOMETRY-END

    // Reads the UI atlas back once, then builds (and caches) the model of one icon tile.
    // Returns nullptr when anything is missing: the caller keeps the flat layers.
    const std::vector<float>* heldVoxelFor(int uiTile, GLuint atlas) {
        if (atlas == 0 || uiTile < 0) return nullptr;
        if (atlas != heldVoxelAtlas) {
            heldVoxelCache.clear();
            heldAtlasPixels.clear();
            heldAtlasWidth = 0;
            heldAtlasHeight = 0;
            heldVoxelAtlas = atlas;
            glBindTexture(GL_TEXTURE_2D, atlas);
            GLint width = 0;
            GLint height = 0;
            glGetTexLevelParameteriv(GL_TEXTURE_2D, 0, GL_TEXTURE_WIDTH, &width);
            glGetTexLevelParameteriv(GL_TEXTURE_2D, 0, GL_TEXTURE_HEIGHT, &height);
            if (width > 0 && height > 0 && width <= 8192 && height <= 8192) {
                std::vector<unsigned char> pixels(
                    static_cast<std::size_t>(width) * static_cast<std::size_t>(height) * 4);
                GLint previousAlignment = 4;
                glGetIntegerv(GL_PACK_ALIGNMENT, &previousAlignment);
                glPixelStorei(GL_PACK_ALIGNMENT, 1);
                glGetTexImage(GL_TEXTURE_2D, 0, GL_RGBA, GL_UNSIGNED_BYTE, pixels.data());
                glPixelStorei(GL_PACK_ALIGNMENT, previousAlignment);
                if (glGetError() == GL_NO_ERROR) {
                    heldAtlasPixels = std::move(pixels);
                    heldAtlasWidth = width;
                    heldAtlasHeight = height;
                }
            }
        }
        if (heldAtlasPixels.empty()) return nullptr;
        auto found = heldVoxelCache.find(uiTile);
        if (found == heldVoxelCache.end()) {
            found = heldVoxelCache.emplace(
                uiTile, buildHeldVoxel(heldAtlasPixels.data(), heldAtlasWidth,
                                       heldAtlasHeight,
                                       TextureAtlasLayout::uiTileUv(uiTile))).first;
        }
        return found->second.empty() ? nullptr : &found->second;
    }

"""

EDITS = [
    ("include", INCLUDE_ANCHOR, INCLUDE_NEW),
    ("clear()", CLEAR_ANCHOR, CLEAR_NEW),
    ("draw() call", CALL_ANCHOR, CALL_NEW),
    ("draw() swap", SWAP_ANCHOR, SWAP_NEW),
    ("members", MEMBER_ANCHOR, MEMBER_NEW + MEMBER_ANCHOR),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--undo", action="store_true")
    args = parser.parse_args()
    path = args.root.resolve() / "src" / "HandRenderer.hpp"
    backup = path.with_name("HandRenderer.hpp.before_held_voxel")

    if args.undo:
        if not backup.exists():
            print("Nothing to undo: no backup found.")
            return 1
        shutil.copy2(backup, path)
        print("HandRenderer.hpp restored from", backup.name)
        return 0

    if not path.exists():
        print("src/HandRenderer.hpp not found (run from the project root)")
        return 1
    text = path.read_text(encoding="utf-8")
    if MARKER in text:
        print("Already applied (use --undo first).")
        return 0
    for name, anchor, _ in EDITS:
        if text.count(anchor) != 1:
            print(f"NOTHING CHANGED: the anchor for '{name}' was not found exactly once. "
                  "Send me src/HandRenderer.hpp.")
            return 1
    for _, anchor, new in EDITS:
        text = text.replace(anchor, new)
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(text, encoding="utf-8")
    print("Done. Rebuild:  cmake --build build")
    return 0


if __name__ == "__main__":
    sys.exit(main())
