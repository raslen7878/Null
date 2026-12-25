#!/usr/bin/env python3
"""Minecraft-style light (15 levels, stored per chunk, crosses chunk borders).

Adds src/LightEngine.hpp and src/LightRules.hpp, and changes World.hpp, World.cpp, Chunk.hpp and
main.cpp (the shader decodes 15 block light levels instead of 7).

Run from the project root:  python3 apply_light_engine.py          (apply)
                            python3 apply_light_engine.py --undo   (restore)
"""
import re
import shutil
import sys
from pathlib import Path

MARK = "LIGHT_ENGINE"
SUFFIX = ".before_light_engine"
NAMES = ["World.hpp", "World.cpp", "Chunk.hpp", "main.cpp"]
NEW_FILES = {"LightEngine.hpp": r'''#pragma once
// LIGHT_ENGINE: Minecraft-style light, 15 levels, for sky light and block light.
//  - Block light: an emitter gives its level, every block away loses max(1, opacity of the cell).
//  - Sky light: 15 straight down through clear cells (opacity 0), then it spreads like block light.
// Light is stored per chunk, crosses chunk borders, and is updated in place when a block changes.
// Works on CELL coordinates (y = 0 .. height-1). Main thread only (like World::setBlockAtWorld).
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <unordered_map>
#include <unordered_set>
#include <vector>

class LightEngine {
  public:
    static constexpr int Size = 16;
    struct Rules {
        std::function<int(int, int, int)> opacity;   // 0 = clear ... 15 = solid
        std::function<int(int, int, int)> emission;  // 0 ... 15
    };
    struct ChunkKey {
        int x;
        int z;
        bool operator==(const ChunkKey& o) const { return x == o.x && z == o.z; }
    };
    struct ChunkKeyHash {
        std::size_t operator()(const ChunkKey& k) const {
            return static_cast<std::size_t>(k.x) * 73856093u ^ static_cast<std::size_t>(k.z) * 19349663u;
        }
    };

    LightEngine(int height, Rules rules) : height(height), rules(std::move(rules)) {}

    // The chunk's blocks must already be readable through `rules`.
    void chunkLoaded(int cx, int cz) {
        Layers& layers = chunks[{cx, cz}];
        const std::size_t cells = static_cast<std::size_t>(Size) * Size * height;
        layers.light[0].assign(cells, 0);
        layers.light[1].assign(cells, 0);
        const int baseX = cx * Size;
        const int baseZ = cz * Size;
        std::vector<Node> seeds[2];
        for (int lz = 0; lz < Size; ++lz) {
            for (int lx = 0; lx < Size; ++lx) {
                const int x = baseX + lx;
                const int z = baseZ + lz;
                for (int y = height - 1; y >= 0 && rules.opacity(x, y, z) == 0; --y) {
                    layers.light[Sky][index(lx, y, lz)] = 15;
                }
                for (int y = 0; y < height; ++y) {
                    const int e = rules.emission(x, y, z);
                    if (e > 0) layers.light[Block][index(lx, y, lz)] = static_cast<std::uint8_t>(e);
                }
            }
        }
        for (int ch = 0; ch < 2; ++ch) {
            const std::vector<std::uint8_t>& own = layers.light[ch];
            for (int lz = 0; lz < Size; ++lz)
                for (int lx = 0; lx < Size; ++lx)
                    for (int y = 0; y < height; ++y) {
                        const std::size_t at = index(lx, y, lz);
                        const int level = own[at];
                        if (level < 2) continue;
                        // quick test inside the chunk: nothing darker next to it, nothing to spread
                        if (lx > 0 && lx < Size - 1 && lz > 0 && lz < Size - 1 && y > 0 &&
                            y < height - 1 && own[at - 1] >= level && own[at + 1] >= level &&
                            own[at - Size] >= level && own[at + Size] >= level &&
                            own[at - Size * Size] >= level && own[at + Size * Size] >= level)
                            continue;
                        seedIfUseful(ch, baseX + lx, y, baseZ + lz, seeds[ch]);
                    }
            // light waiting in the loaded neighbours' edge cells
            for (int side = 0; side < 4; ++side) {
                static constexpr int Dx[4] = {-1, 1, 0, 0};
                static constexpr int Dz[4] = {0, 0, -1, 1};
                const auto other = chunks.find({cx + Dx[side], cz + Dz[side]});
                if (other == chunks.end()) continue;
                for (int i = 0; i < Size; ++i) {
                    const int lx = Dx[side] != 0 ? (Dx[side] < 0 ? Size - 1 : 0) : i;
                    const int lz = Dz[side] != 0 ? (Dz[side] < 0 ? Size - 1 : 0) : i;
                    for (int y = 0; y < height; ++y)
                        if (other->second.light[ch][index(lx, y, lz)] >= 2)
                            seedIfUseful(ch, (cx + Dx[side]) * Size + lx, y,
                                         (cz + Dz[side]) * Size + lz, seeds[ch]);
                }
            }
            increase(ch, seeds[ch]);
        }
        dirty.insert({cx, cz});
    }

    void chunkUnloaded(int cx, int cz) {
        chunks.erase({cx, cz});
        dirty.erase({cx, cz});
    }

    // Call after the block at (x, y, z) changed (rules must already give the new block).
    void blockChanged(int x, int y, int z) {
        if (cellPtr(0, x, y, z) == nullptr) return;
        for (int ch = 0; ch < 2; ++ch) {
            const int old = get(ch, x, y, z);
            set(ch, x, y, z, 0);
            std::vector<Rem> removed;
            std::vector<Node> sources;
            removed.push_back({x, y, z, static_cast<std::uint8_t>(old)});
            if (old > 0) decrease(ch, removed, sources);
            // cells that were emptied start again from what they are on their own
            std::stable_sort(removed.begin(), removed.end(),
                             [](const Rem& a, const Rem& b) { return a.y > b.y; });
            for (const Rem& cell : removed) {
                const int base = ch == Block ? rules.emission(cell.x, cell.y, cell.z)
                                 : (rules.opacity(cell.x, cell.y, cell.z) == 0 &&
                                    get(Sky, cell.x, cell.y + 1, cell.z) == 15) ? 15 : 0;
                if (base > get(ch, cell.x, cell.y, cell.z)) {
                    set(ch, cell.x, cell.y, cell.z, base);
                    sources.push_back({cell.x, cell.y, cell.z});
                }
            }
            for (const auto& d : Directions) sources.push_back({x + d[0], y + d[1], z + d[2]});
            increase(ch, sources);
        }
    }

    // Copies the light of one column (cells 0 .. height-1). A column that is not loaded gets
    // `unloadedSky` and no block light.
    void column(int x, int z, unsigned char* sky, unsigned char* block, int unloadedSky) const {
        const int cx = floorDiv(x);
        const int cz = floorDiv(z);
        const auto it = chunks.find({cx, cz});
        if (it == chunks.end()) {
            std::fill(sky, sky + height, static_cast<unsigned char>(unloadedSky));
            std::fill(block, block + height, static_cast<unsigned char>(0));
            return;
        }
        const std::size_t start = index(x - cx * Size, 0, z - cz * Size);
        const std::size_t step = static_cast<std::size_t>(Size) * Size;
        for (int y = 0; y < height; ++y) {
            sky[y] = it->second.light[Sky][start + y * step];
            block[y] = it->second.light[Block][start + y * step];
        }
    }
    void clear() {
        chunks.clear();
        dirty.clear();
    }

    int skyLight(int x, int y, int z) const { return get(Sky, x, y, z); }
    int blockLight(int x, int y, int z) const { return get(Block, x, y, z); }
    bool hasChunk(int cx, int cz) const { return chunks.count({cx, cz}) != 0; }

    // Chunks whose light (or whose neighbour's edge light) changed since the last call.
    std::vector<ChunkKey> takeDirtyChunks() {
        std::vector<ChunkKey> out(dirty.begin(), dirty.end());
        dirty.clear();
        return out;
    }

  private:
    enum Channel { Sky = 0, Block = 1 };
    struct Node { int x, y, z; };
    struct Rem { int x, y, z; std::uint8_t level; };
    struct Layers { std::vector<std::uint8_t> light[2]; };
    static constexpr int Directions[6][3] = {{-1, 0, 0}, {1, 0, 0}, {0, 0, -1},
                                             {0, 0, 1},  {0, 1, 0}, {0, -1, 0}};
    static constexpr int Down = 5;

    int height;
    Rules rules;
    std::unordered_map<ChunkKey, Layers, ChunkKeyHash> chunks;
    std::unordered_set<ChunkKey, ChunkKeyHash> dirty;

    static int floorDiv(int a) { return a >= 0 ? a / Size : -((-a + Size - 1) / Size); }
    std::size_t index(int lx, int y, int lz) const {
        return (static_cast<std::size_t>(y) * Size + lz) * Size + lx;
    }
    std::uint8_t* cellPtr(int ch, int x, int y, int z) {
        if (y < 0 || y >= height) return nullptr;
        const auto it = chunks.find({floorDiv(x), floorDiv(z)});
        if (it == chunks.end()) return nullptr;
        return &it->second.light[ch][index(x - floorDiv(x) * Size, y, z - floorDiv(z) * Size)];
    }
    int get(int ch, int x, int y, int z) const {
        if (y >= height) return ch == Sky ? 15 : 0;
        const std::uint8_t* p = const_cast<LightEngine*>(this)->cellPtr(ch, x, y, z);
        return p ? *p : 0;
    }
    void set(int ch, int x, int y, int z, int value) {
        if (std::uint8_t* p = cellPtr(ch, x, y, z)) {
            *p = static_cast<std::uint8_t>(value);
            const int cx = floorDiv(x);
            const int cz = floorDiv(z);
            dirty.insert({cx, cz});
            const int lx = x - cx * Size;
            const int lz = z - cz * Size;   // neighbours' meshes read this light too
            if (lx == 0) dirty.insert({cx - 1, cz});
            if (lx == Size - 1) dirty.insert({cx + 1, cz});
            if (lz == 0) dirty.insert({cx, cz - 1});
            if (lz == Size - 1) dirty.insert({cx, cz + 1});
        }
    }
    bool loaded(int x, int y, int z) { return cellPtr(0, x, y, z) != nullptr; }

    int spreadTo(int ch, int dir, int level, int nx, int ny, int nz) {
        const int op = rules.opacity(nx, ny, nz);
        if (op >= 15) return 0;
        if (ch == Sky && dir == Down && level == 15 && op == 0) return 15;
        return level - std::max(1, op);
    }
    void seedIfUseful(int ch, int x, int y, int z, std::vector<Node>& seeds) {
        const int level = get(ch, x, y, z);
        for (int d = 0; d < 6; ++d) {
            const int nx = x + Directions[d][0], ny = y + Directions[d][1], nz = z + Directions[d][2];
            if (!loaded(nx, ny, nz) || get(ch, nx, ny, nz) >= level) continue;
            if (spreadTo(ch, d, level, nx, ny, nz) > get(ch, nx, ny, nz)) {
                seeds.push_back({x, y, z});
                return;
            }
        }
    }
    void increase(int ch, std::vector<Node>& queue) {
        for (std::size_t i = 0; i < queue.size(); ++i) {
            const Node n = queue[i];
            const int level = get(ch, n.x, n.y, n.z);
            if (level <= 1) continue;
            for (int d = 0; d < 6; ++d) {
                const int nx = n.x + Directions[d][0], ny = n.y + Directions[d][1],
                          nz = n.z + Directions[d][2];
                if (!loaded(nx, ny, nz)) continue;
                const int next = spreadTo(ch, d, level, nx, ny, nz);
                if (next > get(ch, nx, ny, nz)) {
                    set(ch, nx, ny, nz, next);
                    queue.push_back({nx, ny, nz});
                }
            }
        }
        queue.clear();
    }
    // `removed[0]` is the cell that was just emptied. Neighbours that were lit by it are emptied
    // too; neighbours that were lit by something else become sources.
    void decrease(int ch, std::vector<Rem>& removed, std::vector<Node>& sources) {
        for (std::size_t i = 0; i < removed.size(); ++i) {
            const Rem cur = removed[i];
            for (int d = 0; d < 6; ++d) {
                const int nx = cur.x + Directions[d][0], ny = cur.y + Directions[d][1],
                          nz = cur.z + Directions[d][2];
                const int v = get(ch, nx, ny, nz);
                if (v == 0 || !loaded(nx, ny, nz)) continue;
                const bool lit = v < cur.level ||
                    (ch == Sky && d == Down && cur.level == 15 && v == 15 &&
                     rules.opacity(nx, ny, nz) == 0);
                if (lit) {
                    set(ch, nx, ny, nz, 0);
                    removed.push_back({nx, ny, nz, static_cast<std::uint8_t>(v)});
                } else {
                    sources.push_back({nx, ny, nz});
                }
            }
        }
    }
};
''', "LightRules.hpp": r'''#pragma once
// LIGHT_ENGINE: how much each block stops light (opacity) and how much it gives (emission).
//   opacity 0  = clear (air, plants, glass, doors, fences): light passes, sky light goes straight down
//   opacity 1  = leaves, water, lava: light passes but loses one more level
//   opacity 15 = everything else (stone, slabs, stairs ...)
#include "Chunk.hpp"

#include <algorithm>
#include <array>
#include <cmath>

namespace lightrules {

inline unsigned char computeOpacity(Block block) {
    const float passes = skyLightAfterBlock(block, 1.0f);
    if (passes >= 1.0f || block == Block::Glass) return 0;
    if (passes > 0.0f) return 1;
    return 15;
}

inline unsigned char computeEmission(Block block) {
    const int level = static_cast<int>(std::lround(blockLightEmission(block) * 15.0f));
    return static_cast<unsigned char>(std::clamp(level, 0, 15));
}

inline unsigned char opacity(Block block) {
    static const std::array<unsigned char, BlockCount> table = [] {
        std::array<unsigned char, BlockCount> result{};
        for (std::size_t id = 0; id < BlockCount; ++id) result[id] = computeOpacity(static_cast<Block>(id));
        return result;
    }();
    return table[static_cast<std::size_t>(block)];
}

inline unsigned char emission(Block block) {
    static const std::array<unsigned char, BlockCount> table = [] {
        std::array<unsigned char, BlockCount> result{};
        for (std::size_t id = 0; id < BlockCount; ++id) result[id] = computeEmission(static_cast<Block>(id));
        return result;
    }();
    return table[static_cast<std::size_t>(block)];
}

}  // namespace lightrules
'''}


def one(name):
    found = [p for p in Path("src").rglob(name) if not p.name.endswith(SUFFIX)]
    if len(found) != 1:
        sys.exit(f"Run from the project root ({name}: {len(found)} found).")
    return found[0]


paths = {name: one(name) for name in NAMES}

if "--undo" in sys.argv:
    for path in paths.values():
        backup = Path(str(path) + SUFFIX)
        if backup.is_file():
            shutil.move(backup, path)
            path.touch()
            print("restored", path)
    for name in NEW_FILES:
        (paths["World.hpp"].parent / name).unlink(missing_ok=True)
    sys.exit()

text = {name: p.read_text(encoding="utf-8") for name, p in paths.items()}
if any(MARK in t for t in text.values()):
    sys.exit("Already applied.")


def replace(name, old, new):
    if text[name].count(old) != 1:
        sys.exit(f"{name}: expected 1 match, found {text[name].count(old)}: {old[:70]!r}\nNothing was changed.")
    text[name] = text[name].replace(old, new)


def regex(name, pattern, new):
    text[name], count = re.subn(pattern, lambda m: new, text[name], flags=re.S)
    if count != 1:
        sys.exit(f"{name}: {count} matches for {pattern[:60]!r}\nNothing was changed.")


# ---------------------------------------------------------------- World.hpp
replace("World.hpp", '#include "Chunk.hpp"\n',
        '#include "Chunk.hpp"\n#include "LightEngine.hpp"   // LIGHT_ENGINE\n#include "LightRules.hpp"\n')
replace("World.hpp", "    ChunkMap chunks;\n",
        """    // LIGHT_ENGINE: 15-level sky and block light, kept per chunk (main thread only).
    LightEngine lightEngine{
        Chunk::Height,
        LightEngine::Rules{
            [this](int x, int y, int z) {
                return static_cast<int>(lightrules::opacity(lightBlock(x, y, z)));
            },
            [this](int x, int y, int z) {
                return static_cast<int>(lightrules::emission(lightBlock(x, y, z)));
            }}};
    mutable const Chunk* lightCacheChunk{nullptr};
    mutable int lightCacheX{0};
    mutable int lightCacheZ{0};
    Block lightBlock(int worldX, int y, int worldZ) const;
    void fillMeshLight(Chunk::MeshJob& job) const;
    void flushLightDirty();

    ChunkMap chunks;
""")

# ---------------------------------------------------------------- World.cpp
replace("World.cpp", "                meshSequence.erase(it->first); // MESH_ASYNC\n                it = chunks.erase(it);\n",
        "                meshSequence.erase(it->first); // MESH_ASYNC\n"
        "                lightEngine.chunkUnloaded(it->first.x, it->first.z); // LIGHT_ENGINE\n"
        "                lightCacheChunk = nullptr;\n"
        "                it = chunks.erase(it);\n")
replace("World.cpp", "    constexpr int MaxIntegratedPerFrame = 3;\n",
        "    constexpr int MaxIntegratedPerFrame = 2; // LIGHT_ENGINE: each new chunk also needs its light\n")
replace("World.cpp", "        chunks.emplace(pos, std::move(completed.chunk));\n",
        "        chunks.emplace(pos, std::move(completed.chunk));\n"
        "        lightCacheChunk = nullptr; // LIGHT_ENGINE\n"
        "        lightEngine.chunkLoaded(pos.x, pos.z);\n"
        "        flushLightDirty();\n")
replace("World.cpp", "    chunk->set(localX, blockY, localZ, block);\n    const std::size_t blockIndex =",
        "    chunk->set(localX, blockY, localZ, block);\n"
        "    lightEngine.blockChanged(worldX, blockY, worldZ); // LIGHT_ENGINE\n"
        "    flushLightDirty();\n"
        "    const std::size_t blockIndex =")
replace("World.cpp", "    chunk->set(localX, blockY, localZ, block);\n    queueMesh({chunkX, chunkZ});\n",
        "    chunk->set(localX, blockY, localZ, block);\n"
        "    lightEngine.blockChanged(worldX, blockY, worldZ); // LIGHT_ENGINE\n"
        "    flushLightDirty();\n"
        "    queueMesh({chunkX, chunkZ});\n")
replace("World.cpp", "    cleared = true;\n",
        "    cleared = true;\n    lightCacheChunk = nullptr; // LIGHT_ENGINE\n    lightEngine.clear();\n")
replace("World.cpp", "    return chunk.makeMeshJob([&around, baseX, baseZ](int worldX, int y, int worldZ) -> Block {",
        "    Chunk::MeshJob job = chunk.makeMeshJob([&around, baseX, baseZ](int worldX, int y, int worldZ) -> Block {")
replace("World.cpp", "    });\n}\n\nvoid World::rebuildMesh(Chunk& chunk) const {",
        "    });\n    fillMeshLight(job); // LIGHT_ENGINE\n    return job;\n}\n\nvoid World::rebuildMesh(Chunk& chunk) const {")
replace("World.cpp", "Block World::getBlock(int worldX, int y, int worldZ) const {",
        """// LIGHT_ENGINE: block lookup for the light rules (remembers the last chunk it was in).
Block World::lightBlock(int worldX, int y, int worldZ) const {
    static_assert(Chunk::Size == 16, "the lookup below assumes 16-block chunks");
    const int chunkX = worldX >> 4;
    const int chunkZ = worldZ >> 4;
    if (lightCacheChunk == nullptr || chunkX != lightCacheX || chunkZ != lightCacheZ) {
        const Chunk* chunk = findChunk(chunkX, chunkZ);
        if (chunk == nullptr)
            return Block::Air;
        lightCacheChunk = chunk;
        lightCacheX = chunkX;
        lightCacheZ = chunkZ;
    }
    return lightCacheChunk->get(worldX & 15, y, worldZ & 15);
}

// LIGHT_ENGINE: a copy of the light around the chunk, laid out like job.cache.
void World::fillMeshLight(Chunk::MeshJob& job) const {
    constexpr int Height = Chunk::Height;
    int span = 1;
    while (static_cast<std::size_t>(span) * static_cast<std::size_t>(span) * Height <
           job.cache.size()) {
        ++span;
    }
    const int border = (span - Chunk::Size) / 2;
    job.skyLight.assign(job.cache.size(), 15);
    job.blockLight.assign(job.cache.size(), 0);
    for (int lz = -border; lz < Chunk::Size + border; ++lz) {
        for (int lx = -border; lx < Chunk::Size + border; ++lx) {
            const std::size_t base =
                (static_cast<std::size_t>(lz + border) * static_cast<std::size_t>(span) +
                 static_cast<std::size_t>(lx + border)) * Height;
            lightEngine.column(job.chunkX * Chunk::Size + lx, job.chunkZ * Chunk::Size + lz,
                               &job.skyLight[base], &job.blockLight[base], 15);
        }
    }
}

// LIGHT_ENGINE: remesh the chunks whose light changed.
void World::flushLightDirty() {
    for (const LightEngine::ChunkKey& key : lightEngine.takeDirtyChunks()) {
        if (findChunk(key.x, key.z) != nullptr)
            queueMesh({key.x, key.z});
    }
}

Block World::getBlock(int worldX, int y, int worldZ) const {""")

# ---------------------------------------------------------------- Chunk.hpp
replace("Chunk.hpp", "        std::vector<Block> cache; // MeshSpan x MeshSpan columns of Height blocks\n",
        "        std::vector<Block> cache; // MeshSpan x MeshSpan columns of Height blocks\n"
        "        // LIGHT_ENGINE: 0..15, same layout as `cache`\n"
        "        std::vector<unsigned char> skyLight;\n"
        "        std::vector<unsigned char> blockLight;\n")
replace("Chunk.hpp", "    constexpr float CaveFloor = 0.56f;",
        "    constexpr float CaveFloor = 0.05f; // LIGHT_ENGINE: caves are dark now (was 0.56)")
replace("Chunk.hpp", "8.0f * std::floor(emitted * 7.0f + 0.5f)", "8.0f * std::floor(emitted * 15.0f + 0.5f)")
regex("Chunk.hpp",
      r"        // 2\. Sky light from above\..*?(?=        const auto blockLightCode = \[\]\(float emitted\) \{)",
      """        // LIGHT_ENGINE: World's LightEngine worked the light out (15 levels, across chunk
        // borders); here it is only turned into the floats the rest of the mesher expects.
        static thread_local std::vector<float> blockGrid;
        bool hasBlockLight = false;
        if (job.skyLight.size() == gridCells && job.blockLight.size() == gridCells) {
            constexpr float PerLevel = 1.0f / 15.0f;
            for (std::size_t at = 0; at < gridCells; ++at)
                skyGrid[at] = static_cast<float>(job.skyLight[at]) * PerLevel;
            for (std::size_t at = 0; at < gridCells; ++at) {
                if (job.blockLight[at] != 0) {
                    hasBlockLight = true;
                    break;
                }
            }
            if (hasBlockLight) {
                blockGrid.resize(gridCells);
                for (std::size_t at = 0; at < gridCells; ++at)
                    blockGrid[at] = static_cast<float>(job.blockLight[at]) * PerLevel;
            }
        } else {
            skyGrid.assign(gridCells, 1.0f); // no light data: everything is lit
        }

""")
regex("Chunk.hpp",
      r"                // Light that enters each cell from above \(zero below the first solid block\)\.\n"
      r"                \{.*?\n                \}\n(?=                int topCell = Height - 1;)",
      """                // LIGHT_ENGINE: the light of each cell, or of the cell above it (a slab or a
                // plant keeps the light of the air it stands in).
                {
                    const std::size_t columnStart = skyIndex(localX, 0, localZ);
                    for (int cellY = 0; cellY < Height; ++cellY) {
                        float here = skyGrid[columnStart + static_cast<std::size_t>(cellY)];
                        here = cellY + 1 < Height
                                   ? std::max(here, skyGrid[columnStart +
                                                            static_cast<std::size_t>(cellY) + 1])
                                   : 1.0f;
                        columnSkyLight[static_cast<std::size_t>(cellY)] = here;
                    }
                }
""")

# ---------------------------------------------------------------- main.cpp (shader)
replace("main.cpp", "    fragmentBlockLight = blockLevel / 7.0;", "    fragmentBlockLight = blockLevel / 15.0;")

# ---------------------------------------------------------------- write
folder = paths["World.hpp"].parent
for name, path in paths.items():
    shutil.copy2(path, str(path) + SUFFIX)
    path.write_text(text[name], encoding="utf-8")
    print("patched", path)
for name, content in NEW_FILES.items():
    (folder / name).write_text(content, encoding="utf-8")
    print("wrote", folder / name)
print("Rebuild. Tell me the build errors, the FPS and the F3 frame time.")
