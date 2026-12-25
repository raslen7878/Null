#!/usr/bin/env python3
"""AQUIFERS: underground water for deep caves (generator version 14). No lava yet.

Run apply_caves_v2.py and apply_grand_caves.py first. This adds:
  * the underground is divided into irregular cells (a jittered 3D grid, about
    48 x 28 x 48 blocks); about 4 in 10 cells are "wet", each with its own water level
  * cave air below a wet cell's level becomes water: lakes on cave floors, flooded
    tunnels, sometimes a whole flooded cavern
  * where a wet cell touches a dry one (or a wet one with a different level) the cave
    air near the boundary becomes rock, so every body of water is sealed in, like
    Minecraft's aquifer barriers. A wall can therefore block a tunnel: dig through it
  * only deep caves (y <= 84): the surface, the entrances and the grand caves stay dry
  * pure function of (seed, position): no stored state, chunk borders always agree

Existing worlds (generator version <= 13) are not touched. Create a new world, or
delete worlds/default, to see it.

Touches: src/World.cpp, src/WorldSave.hpp, src/WorldSave.cpp  (backups: .before_aquifers)
Usage:   python3 apply_aquifers.py       (project root; idempotent)
"""
import shutil
import sys
from pathlib import Path

MARK = "AQUIFERS"


def find(name):
    direct = Path("src") / name
    if direct.exists():
        return direct
    hits = [p for p in Path(".").rglob(name) if "build" not in p.parts]
    return hits[0] if len(hits) == 1 else None


WORLD_CPP = find("World.cpp")
SAVE_HPP = find("WorldSave.hpp")
SAVE_CPP = find("WorldSave.cpp")

NEW_CODE = r'''// ----- underground water (AQUIFERS) -------------------------------------------
//
// The deep underground is split into irregular cells: one jittered point per
// 48 x 28 x 48 block cell. A point is "wet" or dry; a wet point has a water level.
// Each cave-air block belongs to its nearest point and is flooded when its height is
// at or below that point's level. Where the two nearest points disagree about this
// block (water for one, air for the other) the air becomes rock instead, so water is
// always sealed in. Only a pure function of (seed, position), so every chunk agrees.
namespace Aquifer {
constexpr int CellX = 48;
constexpr int CellY = 28;
constexpr int CellZ = 48;
constexpr int MaxY = 84;               // deeper than the grand caves and their entrances
constexpr int SurfaceMargin = 12;      // never this close to the ground
constexpr float BarrierWidth = 0.065f; // in cell units: about 2.5 blocks of rock
constexpr std::uint32_t WetChance = 100;   // out of 256: roughly 4 cells in 10
}

struct AquiferPoint {
    float x{0}, y{0}, z{0};
    int level{0};
    bool wet{false};
};

void carveAquifers(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const int firstI = floorDiv(minX, Aquifer::CellX) - 1;
    const int lastI = floorDiv(minX + ChunkSize - 1, Aquifer::CellX) + 1;
    const int firstK = floorDiv(minZ, Aquifer::CellZ) - 1;
    const int lastK = floorDiv(minZ + ChunkSize - 1, Aquifer::CellZ) + 1;
    const int firstJ = floorDiv(CaveFloor, Aquifer::CellY) - 1;
    const int lastJ = floorDiv(Aquifer::MaxY, Aquifer::CellY) + 1;
    const int countI = lastI - firstI + 1;
    const int countK = lastK - firstK + 1;
    const int countJ = lastJ - firstJ + 1;
    constexpr int MaxPoints = 4 * 4 * 6;
    if (countI * countK * countJ > MaxPoints) return;

    // Points for every cell that can matter to this chunk, computed once.
    std::array<AquiferPoint, MaxPoints> points{};
    bool anyWet = false;
    for (int j = 0; j < countJ; ++j) {
        for (int k = 0; k < countK; ++k) {
            for (int i = 0; i < countI; ++i) {
                const int cellI = firstI + i;
                const int cellJ = firstJ + j;
                const int cellK = firstK + k;
                const std::uint32_t h = seededHash(fieldSeed(seed, 160), cellI, cellJ, cellK);
                const std::uint32_t g = seededHash(fieldSeed(seed, 161), cellI, cellJ, cellK);
                AquiferPoint& point = points[static_cast<std::size_t>((j * countK + k) * countI + i)];
                point.x = (static_cast<float>(cellI) + 0.15f
                           + 0.7f * static_cast<float>(h & 0x3ffU) / 1023.0f) * Aquifer::CellX;
                point.y = (static_cast<float>(cellJ) + 0.15f
                           + 0.7f * static_cast<float>((h >> 10U) & 0x3ffU) / 1023.0f) * Aquifer::CellY;
                point.z = (static_cast<float>(cellK) + 0.15f
                           + 0.7f * static_cast<float>((h >> 20U) & 0x3ffU) / 1023.0f) * Aquifer::CellZ;
                point.wet = (g & 0xffU) < Aquifer::WetChance;
                // Level: from a little below to a little above the point's own height.
                point.level = static_cast<int>(std::floor(point.y))
                    + static_cast<int>((g >> 8U) % 19U) - 10;
                anyWet = anyWet || point.wet;
            }
        }
    }
    if (!anyWet) return;

    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const int surface = grid.at(localX, localZ).height;
            const int top = std::min(Aquifer::MaxY, surface - Aquifer::SurfaceMargin);
            const int worldX = minX + localX;
            const int worldZ = minZ + localZ;
            const int baseI = floorDiv(worldX, Aquifer::CellX);
            const int baseK = floorDiv(worldZ, Aquifer::CellZ);
            for (int y = CaveFloor; y <= top; ++y) {
                if (chunk.get(localX, y, localZ) != Block::Air) continue;
                const int baseJ = floorDiv(y, Aquifer::CellY);
                // Distance (in cell units) to each of the 27 surrounding points.
                std::array<const AquiferPoint*, 27> near{};
                std::array<float, 27> distances{};
                int nearest = 0;
                int count = 0;
                for (int dj = -1; dj <= 1; ++dj) {
                    for (int dk = -1; dk <= 1; ++dk) {
                        for (int di = -1; di <= 1; ++di) {
                            const AquiferPoint& point = points[static_cast<std::size_t>(
                                ((baseJ + dj - firstJ) * countK + (baseK + dk - firstK)) * countI
                                + (baseI + di - firstI))];
                            const float dx = (static_cast<float>(worldX) - point.x) / Aquifer::CellX;
                            const float dy = (static_cast<float>(y) - point.y) / Aquifer::CellY;
                            const float dz = (static_cast<float>(worldZ) - point.z) / Aquifer::CellZ;
                            near[static_cast<std::size_t>(count)] = &point;
                            distances[static_cast<std::size_t>(count)] = dx * dx + dy * dy + dz * dz;
                            if (distances[static_cast<std::size_t>(count)]
                                < distances[static_cast<std::size_t>(nearest)]) {
                                nearest = count;
                            }
                            ++count;
                        }
                    }
                }
                const AquiferPoint& owner = *near[static_cast<std::size_t>(nearest)];
                const bool water = owner.wet && y <= owner.level;
                // Rock wherever ANY other nearby point (not just the second nearest, so
                // that corners where three cells meet are sealed too) disagrees about
                // this block and is almost as close as the owner.
                const float ownerDistance = std::sqrt(distances[static_cast<std::size_t>(nearest)]);
                bool barrier = false;
                bool anyWater = water;
                for (int c = 0; c < count; ++c) {
                    if (c == nearest) continue;
                    const AquiferPoint& other = *near[static_cast<std::size_t>(c)];
                    const bool otherWater = other.wet && y <= other.level;
                    anyWater = anyWater || otherWater;
                    if (otherWater != water
                        && std::sqrt(distances[static_cast<std::size_t>(c)]) - ownerDistance
                            < Aquifer::BarrierWidth) {
                        barrier = true;
                    }
                }
                if (!anyWater) continue;   // dry on every side: leave the cave as it is
                if (barrier) {
                    chunk.set(localX, y, localZ,
                              surface - y >= 31 ? Block::Deepslate : Block::Stone);
                } else if (water) {
                    chunk.set(localX, y, localZ, Block::Water);
                }
            }
        }
    }
}
'''


def replace_once(text, old, new, label):
    if text.count(old) != 1:
        raise SystemExit("ERROR: anchor for %s not found exactly once (found %d). "
                         "Nothing was changed." % (label, text.count(old)))
    return text.replace(old, new)


def main():
    for label, path in (("World.cpp", WORLD_CPP), ("WorldSave.hpp", SAVE_HPP),
                        ("WorldSave.cpp", SAVE_CPP)):
        if path is None:
            print("ERROR: %s not found - run from the project root" % label)
            return 1

    world = WORLD_CPP.read_text()
    save_hpp = SAVE_HPP.read_text()
    save_cpp = SAVE_CPP.read_text()
    if MARK in world and "AquiferGeneratorVersion" in save_hpp:
        print("Already applied, nothing to do.")
        return 0
    if "GRAND_CAVES" not in world or "GrandCaveGeneratorVersion" not in save_hpp:
        print("ERROR: run apply_caves_v2.py and apply_grand_caves.py first.")
        return 1

    world = replace_once(
        world,
        "}\n\n}\n\nWorld::World(std::filesystem::path saveDirectory",
        "}\n\n" + NEW_CODE + "\n}\n\nWorld::World(std::filesystem::path saveDirectory",
        "end of the cave code")
    sinkholes = ("    { profile::Timer timer(profile::Sinkholes); "
                 "carveSinkholes(chunk, seed, grid, generatorVersion); }")
    world = replace_once(
        world, sinkholes,
        sinkholes + "\n"
        "    if (generatorVersion >= WorldSave::AquiferGeneratorVersion) {   // AQUIFERS\n"
        "        carveAquifers(chunk, seed, grid);\n"
        "    }",
        "sinkhole call")
    save_hpp = replace_once(
        save_hpp,
        "    static constexpr std::uint32_t GeneratorVersion = GrandCaveGeneratorVersion;",
        "    static constexpr std::uint32_t AquiferGeneratorVersion = 14;   // AQUIFERS\n"
        "    static constexpr std::uint32_t GeneratorVersion = AquiferGeneratorVersion;",
        "GeneratorVersion constant")
    save_cpp = replace_once(
        save_cpp,
        "                && generator != WorldSave::CaveGeneratorVersion   // GRAND_CAVES\n",
        "                && generator != WorldSave::CaveGeneratorVersion   // GRAND_CAVES\n"
        "                && generator != WorldSave::GrandCaveGeneratorVersion   // AQUIFERS\n",
        "accepted generator versions")

    pairs = ((WORLD_CPP, world), (SAVE_HPP, save_hpp), (SAVE_CPP, save_cpp))
    backups = []
    for path, _ in pairs:
        backup = Path(str(path) + ".before_aquifers")
        if not backup.exists():
            shutil.copy2(path, backup)
            print("Backup:", backup)
        backups.append(backup)
    for path, text in pairs:
        path.write_text(text)
    ok = (MARK in WORLD_CPP.read_text()
          and "carveAquifers(chunk, seed, grid);" in WORLD_CPP.read_text()
          and "AquiferGeneratorVersion" in SAVE_HPP.read_text()
          and "GrandCaveGeneratorVersion   // AQUIFERS" in SAVE_CPP.read_text())
    if not ok:
        for (path, _), backup in zip(pairs, backups):
            shutil.copy2(backup, path)
        print("ERROR: verification failed, backups restored")
        return 1
    print("Aquifers applied (generator version 14).")
    print("Rebuild, then start a NEW world (or delete worlds/default).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
