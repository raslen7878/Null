#!/usr/bin/env python3
"""BARS_CHAIN_FIX: iron bars connect to neighbours, iron chain drawn like Minecraft.

Run from the project root (the folder that contains src/), or pass the root as argument.
Backups: <file>.before_bars_chain_fix
"""
import shutil
import sys
from pathlib import Path

MARK = "BARS_CHAIN_FIX"
root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
src = root / "src"


def load(name):
    path = src / name
    if not path.exists():
        sys.exit(f"missing {path}")
    return path, path.read_text(encoding="utf-8")


def replace_once(text, old, new, label):
    if text.count(old) != 1:
        sys.exit(f"[{label}] anchor found {text.count(old)} times (expected 1) - nothing written")
    return text.replace(old, new)


def save(path, text):
    shutil.copy2(path, str(path) + ".before_bars_chain_fix")
    path.write_text(text, encoding="utf-8")
    print("patched", path)


# Read everything first and patch in memory, so a failed anchor writes nothing.
hpp_path, hpp = load("Chunk.hpp")
cpp_path, cpp = load("Chunk.cpp")
drop_path, dropped = load("DroppedItems.cpp")
if MARK in hpp or MARK in cpp or MARK in dropped:
    sys.exit("already applied")

# ---------------------------------------------------------------- Chunk.hpp
hpp = replace_once(hpp,
"""    static void addIronBars(std::vector<float>& vertices, int worldX, int y, int worldZ,
                            TextureTile tile, float light);""",
"""    // BARS_CHAIN_FIX: connections = bit mask 1 north(-z), 2 east(+x), 4 south(+z), 8 west(-x).
    static void addIronBars(std::vector<float>& vertices, int worldX, int y, int worldZ,
                            TextureTile tile, float light, int connections);""",
"hpp decl")

hpp = replace_once(hpp,
"""                    if (block == Block::IronBars) {
                        addIronBars(vertices, worldX, y, worldZ,
                                    cachedTexture(block, 0),
                                    blockFaceLight(BlockFace::Top,
                                        columnSkyLight[static_cast<std::size_t>(y)]));
                        continue;
                    }""",
"""                    if (block == Block::IronBars) {
                        // BARS_CHAIN_FIX: a post in the middle plus one arm towards every
                        // neighbour the bars join: other bars, glass or a solid block.
                        const auto barsJoin = [](Block other) {
                            if (other == Block::IronBars || other == Block::Glass) return true;
                            return Chunk::occludesAmbientLight(other)
                                && !isThinGroundCover(other) && other != Block::FlowerPot
                                && !isOakDoorBlock(other) && !isOakTrapdoorBlock(other);
                        };
                        const int barConnections =
                            (barsJoin(blockAt(worldX, y, worldZ - 1)) ? 1 : 0)
                            | (barsJoin(blockAt(worldX + 1, y, worldZ)) ? 2 : 0)
                            | (barsJoin(blockAt(worldX, y, worldZ + 1)) ? 4 : 0)
                            | (barsJoin(blockAt(worldX - 1, y, worldZ)) ? 8 : 0);
                        addIronBars(vertices, worldX, y, worldZ,
                                    cachedTexture(block, 0),
                                    blockFaceLight(BlockFace::Top,
                                        columnSkyLight[static_cast<std::size_t>(y)]),
                                    barConnections);
                        continue;
                    }""",
"hpp dispatch")

# ---------------------------------------------------------------- Chunk.cpp
start = cpp.find("void Chunk::addIronBars(")
end = cpp.find("// Two crossed quads, visible from both sides, nudged randomly like Minecraft.")
if start < 0 or end < 0 or end < start:
    sys.exit("[cpp] could not find the addIronBars/addIronChain block")
new_block = """// BARS_CHAIN_FIX: a 2/16 post in the middle (full height) plus a 2/16 arm to every
// side listed in `connections`. addTextureBox maps the tile by position, so each arm
// shows the half of the bars texture next to its own edge, like Minecraft.
void Chunk::addIronBars(std::vector<float>& vertices, int worldX, int y, int worldZ,
                        TextureTile tile, float light, int connections) {
    constexpr float lo = 7.0f / 16.0f;
    constexpr float hi = 9.0f / 16.0f;
    addTextureBox(vertices, worldX, y, worldZ, lo, 0.0f, lo, hi, 1.0f, hi, tile, light);
    if (connections & 1) {   // north (-z)
        addTextureBox(vertices, worldX, y, worldZ, lo, 0.0f, 0.0f, hi, 1.0f, lo, tile, light);
    }
    if (connections & 2) {   // east (+x)
        addTextureBox(vertices, worldX, y, worldZ, hi, 0.0f, lo, 1.0f, 1.0f, hi, tile, light);
    }
    if (connections & 4) {   // south (+z)
        addTextureBox(vertices, worldX, y, worldZ, lo, 0.0f, hi, hi, 1.0f, 1.0f, tile, light);
    }
    if (connections & 8) {   // west (-x)
        addTextureBox(vertices, worldX, y, worldZ, 0.0f, 0.0f, lo, lo, 1.0f, hi, tile, light);
    }
}

// BARS_CHAIN_FIX: like Minecraft, two flat strips crossed in an X, each 3/16 wide, visible
// from both sides. The first strip shows pixels 0..3 of the tile, the second pixels 3..6.
void Chunk::addIronChain(std::vector<float>& vertices, int worldX, int y, int worldZ,
                         TextureTile tile, float light) {
    constexpr float halfWidth = 1.5f / 16.0f;
    constexpr float diagonal = 0.70710678f;
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
    const float centerX = static_cast<float>(worldX) + 0.5f;
    const float centerZ = static_cast<float>(worldZ) + 0.5f;
    const float bottom = static_cast<float>(y);
    constexpr int front[6] = {0, 1, 2, 2, 3, 0};
    constexpr int back[6] = {2, 1, 0, 0, 3, 2};
    for (int strip = 0; strip < 2; ++strip) {
        const float dx = diagonal * halfWidth;
        const float dz = (strip == 0 ? diagonal : -diagonal) * halfWidth;
        const float corners[4][3] = {
            {centerX - dx, bottom, centerZ - dz},
            {centerX - dx, bottom + 1.0f, centerZ - dz},
            {centerX + dx, bottom + 1.0f, centerZ + dz},
            {centerX + dx, bottom, centerZ + dz}
        };
        const float uLeft = strip == 0 ? 0.0f : 3.0f / 16.0f;
        const float uRight = uLeft + 3.0f / 16.0f;
        const float cornerU[4] = {uLeft, uLeft, uRight, uRight};
        const float cornerV[4] = {0.0f, 1.0f, 1.0f, 0.0f};   // fraction of the height
        for (const int* order : {front, back}) {
            for (int i = 0; i < 6; ++i) {
                const int corner = order[i];
                vertices.insert(vertices.end(), {
                    corners[corner][0], corners[corner][1], corners[corner][2],
                    uv.u0 + (uv.u1 - uv.u0) * cornerU[corner],
                    uv.vBottom + (uv.vTop - uv.vBottom) * cornerV[corner],
                    light,
                    WhiteTint[corner][0], WhiteTint[corner][1],
                    WhiteTint[corner][2], WhiteTint[corner][3]
                });
            }
        }
    }
}

"""
cpp = cpp[:start] + new_block + cpp[end:]

# ---------------------------------------------------------------- DroppedItems.cpp
dropped = replace_once(dropped,
"""        for (int face = 0; face < 6; ++face) {
            const TextureTile tile = Chunk::textureForBlock(block, face);
            const int tileIndex = static_cast<int>(tile);""",
"""        // BARS_CHAIN_FIX: the chain item is drawn below as two crossed strips.
        for (int face = 0; face < (block == Block::IronChain ? 0 : 6); ++face) {
            const TextureTile tile = Chunk::textureForBlock(block, face);
            const int tileIndex = static_cast<int>(tile);""",
"dropped loop")
dropped = replace_once(dropped,
"""        const std::size_t blockIndex = static_cast<std::size_t>(blockId);
        blockVertexCounts[blockIndex]""",
"""        if (block == Block::IronChain) {   // BARS_CHAIN_FIX
            const AtlasUvRect chainUv = TextureAtlasLayout::blockTileUv(
                static_cast<int>(Chunk::textureForBlock(block, 0)));
            constexpr float chainHalf = 1.5f / 16.0f;
            constexpr float chainDiagonal = 0.70710678f;
            constexpr int chainFront[6] = {0, 1, 2, 2, 3, 0};
            constexpr int chainBack[6] = {2, 1, 0, 0, 3, 2};
            for (int strip = 0; strip < 2; ++strip) {
                const float dx = chainDiagonal * chainHalf;
                const float dz = (strip == 0 ? chainDiagonal : -chainDiagonal) * chainHalf;
                const float chainCorners[4][3] = {
                    {-dx, -0.5f, -dz}, {-dx, 0.5f, -dz}, {dx, 0.5f, dz}, {dx, -0.5f, dz}};
                const float uLeft = strip == 0 ? 0.0f : 3.0f / 16.0f;
                const float uRight = uLeft + 3.0f / 16.0f;
                const float chainU[4] = {uLeft, uLeft, uRight, uRight};
                const float chainV[4] = {0.0f, 1.0f, 1.0f, 0.0f};
                for (const int* order : {chainFront, chainBack}) {
                    for (int i = 0; i < 6; ++i) {
                        const int corner = order[i];
                        vertices.insert(vertices.end(), {
                            chainCorners[corner][0], chainCorners[corner][1],
                            chainCorners[corner][2],
                            chainUv.u0 + (chainUv.u1 - chainUv.u0) * chainU[corner],
                            chainUv.vBottom + (chainUv.vTop - chainUv.vBottom) * chainV[corner]
                        });
                    }
                }
            }
        }
        const std::size_t blockIndex = static_cast<std::size_t>(blockId);
        blockVertexCounts[blockIndex]""",
"dropped chain")

save(hpp_path, hpp)
save(cpp_path, cpp)
save(drop_path, dropped)
print(MARK, "done")
