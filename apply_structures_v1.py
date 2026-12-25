#!/usr/bin/env python3
"""apply_structures_v1.py  (STRUCTURES_V1) - desert wells and pillager outposts in the overworld.

Steps (from the project root, the folder that contains src/):
    python3 tools/convert_structures.py        # makes src/StructureData.hpp and src/StructureData.cpp
    python3 apply_structures_v1.py             # this script
    (rebuild, then make a NEW world: old worlds keep their generator version)

What it patches
  src/WorldSave.hpp / .cpp : a new generator version, older worlds keep loading
  src/World.cpp            : the site finder and the stamping code, and one call at the end of
                             World::generateChunkData (after the caves, so nothing cuts through them)
  CMakeLists.txt           : src/StructureData.cpp is added next to every src/World.cpp
                             (nothing happens when the file uses file(GLOB ...))

Rules (change the numbers in StructureRules in World.cpp if you want more or fewer)
  desert well       Desert only, about one per 120 desert chunks, ground nearly flat, far from spawn
  pillager outpost  plains, desert, savanna, snowy plains, taiga, meadow, cherry grove ...
                    one site per 16 x 16 chunks with a 55% chance, ground fairly flat, 160+ blocks from spawn

Backups: <file>.before_structures_v1      Undo: python3 apply_structures_v1.py --undo
Nothing is written unless every edit could be applied.
"""
import re
import shutil
import sys
from pathlib import Path

TAG = "STRUCTURES_V1"
SUFFIX = ".before_structures_v1"
ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "src").is_dir() else ROOT.parent

RUNTIME = r'''// STRUCTURES_V1: desert wells and pillager outposts. The blocks come from src/StructureData.cpp
// (made by tools/convert_structures.py). Every structure has one site per grid cell; the site is
// found again from the seed in every chunk it reaches, so it needs no neighbour chunk.
namespace {

struct StructureRule {
    const char* kind;
    std::uint64_t salt; // hashing salt (also +1, +2)
    int cellSize;       // one site per cell of cellSize x cellSize blocks
    int margin;         // the site stays this far from the border of its cell
    float chance;       // chance that a cell has a site
    int spawnDistance;  // no site this close to the spawn
    int maxSpread;      // highest minus lowest ground under the footprint
    int reach;          // how far (blocks) from the site centre a structure may reach
};

constexpr StructureRule StructureRules[] = {
    {"desert_well", 6101, 64, 12, 0.14f, 48, 2, 12},
    {"pillager_outpost", 6201, 256, 48, 0.55f, 160, 5, 48},
};

bool structureBiomeAllowed(const char* kind, BiomeType biome) {
    if (std::strcmp(kind, "desert_well") == 0)
        return biome == BiomeType::Desert;
    switch (biome) { // pillager outpost
    case BiomeType::Plains:
    case BiomeType::SunflowerPlains:
    case BiomeType::Desert:
    case BiomeType::Savanna:
    case BiomeType::SavannaPlateau:
    case BiomeType::SnowyPlains:
    case BiomeType::Taiga:
    case BiomeType::SnowyTaiga:
    case BiomeType::Meadow:
    case BiomeType::CherryGrove:
        return true;
    default:
        return false;
    }
}

struct StructureSite {
    const structures::Variant* variant{nullptr};
    int turn{0};
    int minX{0};
    int minZ{0};
    int y0{0};
};

bool findStructureSite(std::uint64_t seed, std::uint32_t generatorVersion, const StructureRule& rule,
                       const structures::Kind& kind, int cellX, int cellZ, StructureSite& site) {
    const std::uint64_t base = fieldSeed(seed, rule.salt);
    const std::uint32_t h = seededHash(base, cellX, 0, cellZ);
    if (static_cast<float>(h & 0xFFFFU) / 65536.0f >= rule.chance)
        return false;
    const std::uint32_t hx = seededHash(base + 1, cellX, 1, cellZ);
    const std::uint32_t hz = seededHash(base + 2, cellX, 2, cellZ);
    const int span = rule.cellSize - 2 * rule.margin;
    const int centerX = cellX * rule.cellSize + rule.margin + static_cast<int>(hx % static_cast<std::uint32_t>(span));
    const int centerZ = cellZ * rule.cellSize + rule.margin + static_cast<int>(hz % static_cast<std::uint32_t>(span));
    const int turn = static_cast<int>((h >> 16U) & 3U);
    const structures::Variant& variant =
        kind.variants[(h >> 18U) % static_cast<std::uint32_t>(kind.variantCount)];
    if (std::abs(centerX - SpawnX) < rule.spawnDistance && std::abs(centerZ - SpawnZ) < rule.spawnDistance)
        return false;

    const int width = structures::footprintWidth(variant, turn);
    const int depth = structures::footprintDepth(variant, turn);
    const int minX = centerX - width / 2;
    const int minZ = centerZ - depth / 2;
    const int maxX = minX + width - 1;
    const int maxZ = minZ + depth - 1;

    // The ground under the structure: five samples (the corners and the middle).
    const int sampleX[5] = {minX, maxX, minX, maxX, centerX};
    const int sampleZ[5] = {minZ, minZ, maxZ, maxZ, centerZ};
    int lowest = 1 << 20;
    int highest = -(1 << 20);
    int centerHeight = 0;
    for (int i = 0; i < 5; ++i) {
        const Column column = sampleColumn(seed, sampleX[i], sampleZ[i], generatorVersion);
        if (!structureBiomeAllowed(rule.kind, column.biome) || column.river >= 0.05f ||
            column.height <= SeaLevel + 1) {
            return false;
        }
        lowest = std::min(lowest, column.height);
        highest = std::max(highest, column.height);
        if (i == 4)
            centerHeight = column.height;
    }
    if (highest - lowest > rule.maxSpread)
        return false;

    site.variant = &variant;
    site.turn = turn;
    site.minX = minX;
    site.minZ = minZ;
    site.y0 = centerHeight + 1 - variant.embed;
    return site.y0 >= 1 && site.y0 + variant.sizeY < ChunkHeight;
}

void stampStructure(Chunk& chunk, const ColumnGrid& grid, const StructureSite& site) {
    const structures::Variant& v = *site.variant;
    const int chunkMinX = chunk.x * ChunkSize;
    const int chunkMinZ = chunk.z * ChunkSize;
    const int width = structures::footprintWidth(v, site.turn);
    const int depth = structures::footprintDepth(v, site.turn);
    const int fromX = std::max(site.minX, chunkMinX);
    const int toX = std::min(site.minX + width, chunkMinX + ChunkSize);
    const int fromZ = std::max(site.minZ, chunkMinZ);
    const int toZ = std::min(site.minZ + depth, chunkMinZ + ChunkSize);
    for (int worldZ = fromZ; worldZ < toZ; ++worldZ) {
        for (int worldX = fromX; worldX < toX; ++worldX) {
            int localCellX = 0;
            int localCellZ = 0;
            structures::toLocal(v, site.turn, worldX - site.minX, worldZ - site.minZ, localCellX, localCellZ);
            const int localX = worldX - chunkMinX;
            const int localZ = worldZ - chunkMinZ;
            int bottomLayer = -1;
            Block bottom = Block::Air;
            for (int layer = 0; layer < v.sizeY; ++layer) {
                const Block block = structures::blockAt(v, site.turn, localCellX, layer, localCellZ);
                if (block == structures::IgnoreBlock)
                    continue;
                if (bottomLayer < 0 && block != Block::Air && block != Block::Water) {
                    bottomLayer = layer;
                    bottom = block;
                }
                const int y = site.y0 + layer;
                if (y >= 1 && y < ChunkHeight)
                    chunk.set(localX, y, localZ, block);
            }
            // Ground lower than the structure: its lowest block goes down to the terrain.
            if (bottomLayer >= 0) {
                const int top = site.y0 + bottomLayer - 1;
                const int ground = grid.at(localX, localZ).height;
                const Block fill = shapedBaseBlock(bottom);
                for (int y = std::max(ground + 1, top - 24); y <= top; ++y) {
                    if (y >= 1 && y < ChunkHeight)
                        chunk.set(localX, y, localZ, fill);
                }
            }
        }
    }
}

void placeStructures(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                     std::uint32_t generatorVersion) {
    const int chunkMinX = chunk.x * ChunkSize;
    const int chunkMinZ = chunk.z * ChunkSize;
    for (const StructureRule& rule : StructureRules) {
        const structures::Kind* kind = structures::findKind(rule.kind);
        if (kind == nullptr || kind->variantCount <= 0)
            continue;
        const int firstCellX = floorDiv(chunkMinX - rule.reach, rule.cellSize);
        const int lastCellX = floorDiv(chunkMinX + ChunkSize + rule.reach, rule.cellSize);
        const int firstCellZ = floorDiv(chunkMinZ - rule.reach, rule.cellSize);
        const int lastCellZ = floorDiv(chunkMinZ + ChunkSize + rule.reach, rule.cellSize);
        for (int cellZ = firstCellZ; cellZ <= lastCellZ; ++cellZ) {
            for (int cellX = firstCellX; cellX <= lastCellX; ++cellX) {
                StructureSite site;
                if (findStructureSite(seed, generatorVersion, rule, *kind, cellX, cellZ, site))
                    stampStructure(chunk, grid, site);
            }
        }
    }
}

} // namespace

'''

CALL = '''    if (generatorVersion >= WorldSave::StructuresGeneratorVersion) { // STRUCTURES_V1
        placeStructures(chunk, seed, grid, generatorVersion);
    }
'''


def fail(message):
    print("ERROR:", message)
    sys.exit(1)


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        fail(f"[{label}] expected exactly 1 match, found {count}. Nothing was written.")
    return text.replace(old, new)


def find(relative_options):
    for relative in relative_options:
        path = ROOT / relative
        if path.is_file():
            return path
    fail("cannot find " + " or ".join(relative_options))


def main():
    if "--undo" in sys.argv:
        restored = 0
        for backup in ROOT.rglob("*" + SUFFIX):
            original = backup.with_name(backup.name[: -len(SUFFIX)])
            shutil.copy2(backup, original)
            backup.unlink()
            restored += 1
            print("restored", original)
        print(f"{restored} file(s) restored. (src/StructureData.* are left alone.)")
        return

    data_header = ROOT / "src" / "StructureData.hpp"
    if not data_header.is_file() or not (ROOT / "src" / "StructureData.cpp").is_file():
        fail("run  python3 tools/convert_structures.py  first (src/StructureData.* are missing).")

    save_hpp = find(["src/WorldSave.hpp"])
    save_cpp = find(["src/WorldSave.cpp"])
    world_cpp = find(["src/World.cpp"])
    staged = {}

    # ---- WorldSave.hpp: a new generator version
    text = save_hpp.read_text(encoding="utf-8")
    if TAG in text:
        print("Already applied. Nothing to do.")
        return
    match = re.search(r"static constexpr std::uint32_t GeneratorVersion = (\w+);", text)
    if not match:
        fail("GeneratorVersion line not found in WorldSave.hpp")
    previous = match.group(1)
    numbers = [int(n) for n in re.findall(r"GeneratorVersion\s*=\s*(\d+);", text)]
    new_number = max(numbers) + 1
    text = replace_once(
        text, match.group(0),
        f"static constexpr std::uint32_t StructuresGeneratorVersion = {new_number}; // {TAG}\n"
        "    static constexpr std::uint32_t GeneratorVersion = StructuresGeneratorVersion;",
        "WorldSave.hpp version")
    staged[save_hpp] = text

    # ---- WorldSave.cpp: worlds of the previous version still load
    text = save_cpp.read_text(encoding="utf-8")
    text = replace_once(
        text, "&& generator != GeneratorVersion) ||",
        f"&& generator != WorldSave::{previous} // {TAG}: older worlds keep loading\n"
        "             && generator != GeneratorVersion) ||",
        "WorldSave.cpp accepted versions")
    staged[save_cpp] = text

    # ---- World.cpp
    text = world_cpp.read_text(encoding="utf-8")
    include = re.search(r'#include "World\.hpp"\n', text)
    if not include:
        fail('#include "World.hpp" not found in World.cpp')
    extra = '#include "StructureData.hpp"\n'
    if "<cstring>" not in text:
        extra += "#include <cstring>\n"
    if "<algorithm>" not in text:
        extra += "#include <algorithm>\n"
    text = text[:include.end()] + extra + text[include.end():]
    text = replace_once(
        text,
        "void World::generateChunkData(Chunk& chunk, std::uint64_t seed, std::uint32_t generatorVersion) {",
        RUNTIME + "void World::generateChunkData(Chunk& chunk, std::uint64_t seed, std::uint32_t generatorVersion) {",
        "World.cpp runtime")
    text = replace_once(
        text,
        "    if (generatorVersion >= WorldSave::FrozenOceanGeneratorVersion) {\n"
        "        placeFrozenOceanIcebergs(chunk, seed, generatorVersion);\n"
        "    }\n}",
        "    if (generatorVersion >= WorldSave::FrozenOceanGeneratorVersion) {\n"
        "        placeFrozenOceanIcebergs(chunk, seed, generatorVersion);\n"
        "    }\n" + CALL + "}",
        "World.cpp call")
    staged[world_cpp] = text

    # ---- CMakeLists.txt: the new source next to every World.cpp
    cmake_notes = []
    for cmake in ROOT.rglob("CMakeLists.txt"):
        if any(part.startswith(("build", "cmake-build")) for part in cmake.relative_to(ROOT).parts):
            continue
        content = cmake.read_text(encoding="utf-8")
        if "StructureData.cpp" in content:
            continue
        updated, count = re.subn(r"(?<![\w.])((?:[\w./${}-]*/)?)World\.cpp(?![\w.])",
                                 lambda m: m.group(0) + " " + m.group(1) + "StructureData.cpp", content)
        if count:
            staged[cmake] = updated
            cmake_notes.append(f"{cmake.relative_to(ROOT)}: {count} place(s)")
        elif "GLOB" in content:
            cmake_notes.append(f"{cmake.relative_to(ROOT)}: uses GLOB (re-run cmake to pick up the new file)")

    for path, content in staged.items():
        backup = path.with_name(path.name + SUFFIX)
        if not backup.exists():
            shutil.copy2(path, backup)
    for path, content in staged.items():
        path.write_text(content, encoding="utf-8")
        print("patched", path.relative_to(ROOT))
    for note in cmake_notes:
        print("cmake:", note)
    if not cmake_notes:
        print("cmake: no CMakeLists.txt mentions World.cpp - add src/StructureData.cpp to the game's sources yourself.")
    print(f"\nDone (generator version {new_number}). Rebuild, then make a NEW world.")
    print("Wells are in deserts (about one per 120 desert chunks); outposts are about one per 16 x 16 chunks.")


if __name__ == "__main__":
    main()
