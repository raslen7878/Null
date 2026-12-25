#!/usr/bin/env python3
"""CAVE_V2: bigger, more varied, more Minecraft-like caves (generator version 12).

What changes for NEW chunks (generatorVersion >= 12):
  * cheese rooms: ~3x more of them, ~40% wider, with vertical rock pillars inside
  * spaghetti tunnels: width now varies along their length (narrow -> wide)
  * noodle caves: a new network of thin winding tunnels (~2 blocks wide)
  * halls: start 10 blocks higher and are slightly more common
  * surface entrances: in some areas caves may reach the surface (never in oceans,
    rivers or under trees/bushes/boulders/cacti)
  * the same noise seeds as the old caves are reused for rooms/tunnels/halls, so the
    new caves are mostly the old caves grown bigger, not a different map

Existing worlds keep their old caves: chunks of a world created with generator
version <= 11 still use the old carveCaves(). To see the new caves, create a new
world (or delete worlds/default).

Touches: src/World.cpp, src/WorldSave.hpp, src/WorldSave.cpp
Backups: <file>.before_cave_v2
Usage:   python3 apply_caves_v2.py        (from the project root; idempotent)
"""
import shutil
import sys
from pathlib import Path

MARK = "CAVE_V2"


def find(name):
    direct = Path("src") / name
    if direct.exists():
        return direct
    hits = [p for p in Path(".").rglob(name) if "build" not in p.parts]
    return hits[0] if len(hits) == 1 else None


WORLD_CPP = find("World.cpp")
SAVE_HPP = find("WorldSave.hpp")
SAVE_CPP = find("WorldSave.cpp")

NEW_CODE = r'''// ----- caves v2 (CAVE_V2) ---------------------------------------------------
//
// Used for generator version 12 and newer; older worlds keep carveCaves() above.
// Same idea as before (a list of carvers on a 4-block lattice), but:
//   * rooms: lower threshold, larger scale, plus vertical pillars of rock inside them
//   * tunnels: their radius changes along the tunnel (CaveLatticeV2::tubeWidth)
//   * noodles: a second, thinner tunnel network
//   * entrances: where `entrance` is set the caves may reach the surface
// The numbers below are shared by the carvers and by the "can this carver fire in
// this cell" test, so change them here only.
namespace CaveV2 {
constexpr float TubeBase = 0.075f;      // tunnel radius (in noise units) at the surface...
constexpr float TubeDeepen = 0.03f;     // ...plus this much at 96 blocks depth...
constexpr float TubeWiden = 0.05f;      // ...plus up to this much where tubeWidth is high
constexpr float TubeMax = TubeBase + TubeDeepen + TubeWiden;
constexpr float NoodleRadius = 0.055f;
constexpr float CavernBase = 0.36f;     // room threshold near the surface
constexpr float CavernDeepen = 0.05f;   // lowered by this much at 96 blocks depth
constexpr float PillarLimit = 0.30f;    // rooms are not carved where pillar >= this
constexpr float HallThreshold = 0.37f;
constexpr int HallMinDepth = 30;
constexpr int CavernMinDepth = 9;
constexpr int CavernEntranceDepth = 2;
constexpr int NoodleMinDepth = 6;
}

struct CaveLatticeV2 {
    std::array<float, CaveLattice::Count> tubeA{};
    std::array<float, CaveLattice::Count> tubeB{};
    std::array<float, CaveLattice::Count> tubeWidth{};
    std::array<float, CaveLattice::Count> cavern{};
    std::array<float, CaveLattice::Count> pillar{};
    std::array<float, CaveLattice::Count> noodleA{};
    std::array<float, CaveLattice::Count> noodleB{};
    std::array<float, CaveLattice::Count> hall{};
};

struct CaveContextV2 {
    const CaveLatticeV2& lattice;
    int localX;
    int localZ;
    int surface;
    bool entrance;   // caves may open onto the surface in this column

    int depthBelowSurface(int y) const { return surface - y; }
    float depthFraction(int y) const {
        return std::clamp(static_cast<float>(depthBelowSurface(y)) / 96.0f, 0.0f, 1.0f);
    }
    float sample(const std::array<float, CaveLattice::Count>& field, int y) const {
        return CaveLattice::sample(field, localX, y, localZ);
    }
};

bool carveTunnelV2(const CaveContextV2& context, int y) {
    const float a = context.sample(context.lattice.tubeA, y);
    const float b = context.sample(context.lattice.tubeB, y);
    const float width = std::clamp(0.9f * context.sample(context.lattice.tubeWidth, y) + 0.5f,
                                   0.0f, 1.0f);
    const float radius = CaveV2::TubeBase + CaveV2::TubeDeepen * context.depthFraction(y)
        + CaveV2::TubeWiden * width;
    return a * a + b * b < radius * radius;
}

bool carveNoodleV2(const CaveContextV2& context, int y) {
    if (context.depthBelowSurface(y) < (context.entrance ? 0 : CaveV2::NoodleMinDepth)) {
        return false;
    }
    const float a = context.sample(context.lattice.noodleA, y);
    const float b = context.sample(context.lattice.noodleB, y);
    return a * a + b * b < CaveV2::NoodleRadius * CaveV2::NoodleRadius;
}

bool carveCavernV2(const CaveContextV2& context, int y) {
    const int minDepth = context.entrance ? CaveV2::CavernEntranceDepth
                                          : CaveV2::CavernMinDepth;
    if (context.depthBelowSurface(y) < minDepth) return false;
    const float threshold = CaveV2::CavernBase - CaveV2::CavernDeepen * context.depthFraction(y);
    return context.sample(context.lattice.cavern, y) > threshold
        && context.sample(context.lattice.pillar, y) < CaveV2::PillarLimit;
}

bool carveHallV2(const CaveContextV2& context, int y) {
    if (context.depthBelowSurface(y) < CaveV2::HallMinDepth) return false;
    return context.sample(context.lattice.hall, y) > CaveV2::HallThreshold;
}

// Same V-shaped ravine profile as carveRavine().
bool carveRavineV2(float ravine, int surface, int y) {
    if (ravine <= 0.0f) return false;
    const int top = surface - 6;
    const int floor = surface - 70;
    if (y > top || y < floor || y < CaveFloor) return false;
    const float t = static_cast<float>(y - floor) / static_cast<float>(top - floor);
    return ravine > 1.0f - std::sin(t * 3.14159265f);
}

void carveCavesV2(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    int highestSurface = 0;
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            highestSurface = std::max(highestSurface, grid.at(localX, localZ).height);
        }
    }
    // Entrance columns carve up to the surface itself, so one more lattice layer.
    const int layersNeeded = std::min(CaveLattice::Layers,
                                      highestSurface / CaveLattice::Step + 2);

    CaveLatticeV2 lattice;
    const Perlin3Sampler tubeA(fieldSeed(seed, 21));
    const Perlin3Sampler tubeB(fieldSeed(seed, 22));
    const Perlin3Sampler tubeWidth(fieldSeed(seed, 140));
    const Perlin3Sampler cavernLarge(fieldSeed(seed, 23));
    const Perlin3Sampler cavernDetail(fieldSeed(seed, 24));
    const Perlin3Sampler pillar(fieldSeed(seed, 141));
    const Perlin3Sampler noodleA(fieldSeed(seed, 142));
    const Perlin3Sampler noodleB(fieldSeed(seed, 143));
    const Perlin3Sampler hallLarge(fieldSeed(seed, 25));
    const Perlin3Sampler hallDetail(fieldSeed(seed, 26));
    for (int j = 0; j < layersNeeded; ++j) {
        for (int k = 0; k < CaveLattice::Columns; ++k) {
            for (int i = 0; i < CaveLattice::Columns; ++i) {
                const float wx = static_cast<float>(chunk.x * ChunkSize + i * CaveLattice::Step);
                const float wy = static_cast<float>(j * CaveLattice::Step);
                const float wz = static_cast<float>(chunk.z * ChunkSize + k * CaveLattice::Step);
                const std::size_t at = static_cast<std::size_t>(CaveLattice::index(i, k, j));
                lattice.tubeA[at] = tubeA.sample(wx / 26.0f, wy / 17.0f, wz / 26.0f);
                lattice.tubeB[at] = tubeB.sample(wx / 26.0f, wy / 17.0f, wz / 26.0f);
                lattice.tubeWidth[at] = tubeWidth.sample(wx / 70.0f, wy / 50.0f, wz / 70.0f);
                lattice.cavern[at] =
                    cavernLarge.sample(wx / 48.0f, wy / 26.0f, wz / 48.0f) * 0.8f
                    + cavernDetail.sample(wx / 20.0f, wy / 12.0f, wz / 20.0f) * 0.2f;
                // Tall, thin vertical scale: the rock columns left inside big rooms.
                lattice.pillar[at] = pillar.sample(wx / 11.0f, wy / 70.0f, wz / 11.0f);
                lattice.noodleA[at] = noodleA.sample(wx / 15.0f, wy / 10.0f, wz / 15.0f);
                lattice.noodleB[at] = noodleB.sample(wx / 15.0f, wy / 10.0f, wz / 15.0f);
                lattice.hall[at] =
                    hallLarge.sample(wx / 46.0f, wy / 6.0f, wz / 46.0f) * 0.8f
                    + hallDetail.sample(wx / 20.0f, wy / 5.0f, wz / 20.0f) * 0.2f;
            }
        }
    }

    // Which carvers can possibly fire inside each 4x4x4 lattice cell (trilinear
    // interpolation never leaves the range of the 8 corner values).
    struct CellFlags { bool tunnel; bool noodle; bool cavern; bool hall; };
    constexpr float Slack = 1.0e-4f;
    constexpr int CellsPerSide = ChunkSize / CaveLattice::Step;
    std::array<CellFlags, CellsPerSide * CellsPerSide * CaveLattice::Layers> cells{};
    const auto tubeCanFire = [](float lowA, float highA, float lowB, float highB, float radius) {
        return !(lowA >= radius + Slack || highA <= -radius - Slack
                 || lowB >= radius + Slack || highB <= -radius - Slack);
    };
    for (int j = 0; j < layersNeeded - 1; ++j) {
        for (int k = 0; k < CellsPerSide; ++k) {
            for (int i = 0; i < CellsPerSide; ++i) {
                float lowA = 1.0e9f, highA = -1.0e9f, lowB = 1.0e9f, highB = -1.0e9f;
                float lowNA = 1.0e9f, highNA = -1.0e9f, lowNB = 1.0e9f, highNB = -1.0e9f;
                float highCavern = -1.0e9f, highHall = -1.0e9f;
                for (int dj = 0; dj <= 1; ++dj) {
                    for (int dk = 0; dk <= 1; ++dk) {
                        for (int di = 0; di <= 1; ++di) {
                            const std::size_t at = static_cast<std::size_t>(
                                CaveLattice::index(i + di, k + dk, j + dj));
                            lowA = std::min(lowA, lattice.tubeA[at]);
                            highA = std::max(highA, lattice.tubeA[at]);
                            lowB = std::min(lowB, lattice.tubeB[at]);
                            highB = std::max(highB, lattice.tubeB[at]);
                            lowNA = std::min(lowNA, lattice.noodleA[at]);
                            highNA = std::max(highNA, lattice.noodleA[at]);
                            lowNB = std::min(lowNB, lattice.noodleB[at]);
                            highNB = std::max(highNB, lattice.noodleB[at]);
                            highCavern = std::max(highCavern, lattice.cavern[at]);
                            highHall = std::max(highHall, lattice.hall[at]);
                        }
                    }
                }
                CellFlags& flags = cells[static_cast<std::size_t>((j * CellsPerSide + k) * CellsPerSide + i)];
                flags.tunnel = tubeCanFire(lowA, highA, lowB, highB, CaveV2::TubeMax);
                flags.noodle = tubeCanFire(lowNA, highNA, lowNB, highNB, CaveV2::NoodleRadius);
                flags.cavern = highCavern > CaveV2::CavernBase - CaveV2::CavernDeepen - Slack;
                flags.hall = highHall > CaveV2::HallThreshold - Slack;
            }
        }
    }

    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            const Column& column = grid.at(localX, localZ);
            const int surface = column.height;

            // Entrances: only on dry land away from rivers, and never where a tree,
            // bush, boulder or cactus stands on the surface (they are placed first).
            bool entrance = false;
            if (surface > SeaY + 2 && column.river <= 0.0f
                && perlin2(fieldSeed(seed, 144), static_cast<float>(worldX) / 52.0f,
                           static_cast<float>(worldZ) / 52.0f) > 0.12f) {
                entrance = surface + 1 >= ChunkHeight
                    || chunk.get(localX, surface + 1, localZ) == Block::Air;
            }

            const float ravine = ravineStrength(seed, worldX, worldZ);
            const CaveContextV2 context{lattice, localX, localZ, surface, entrance};
            const int cellX = localX / CaveLattice::Step;
            const int cellZ = localZ / CaveLattice::Step;
            const int top = entrance ? surface : surface - 4;
            for (int y = CaveFloor; y <= top; ++y) {
                const CellFlags& flags = cells[static_cast<std::size_t>(
                    ((y / CaveLattice::Step) * CellsPerSide + cellZ) * CellsPerSide + cellX)];
                if ((flags.tunnel && carveTunnelV2(context, y))
                    || (flags.noodle && carveNoodleV2(context, y))
                    || (flags.cavern && carveCavernV2(context, y))
                    || (flags.hall && carveHallV2(context, y))
                    || (ravine > 0.0f && carveRavineV2(ravine, surface, y))) {
                    chunk.set(localX, y, localZ, Block::Air);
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
    if MARK in world and "CaveGeneratorVersion" in save_hpp:
        print("Already applied, nothing to do.")
        return 0

    # --- compute all edits first, so a failure leaves every file untouched ---
    world = replace_once(
        world,
        "}\n\n}\n\nWorld::World(std::filesystem::path saveDirectory",
        "}\n\n" + NEW_CODE + "\n}\n\nWorld::World(std::filesystem::path saveDirectory",
        "end of carveCaves")
    world = replace_once(
        world,
        "{ profile::Timer timer(profile::Caves); carveCaves(chunk, seed, grid); }",
        "{\n        profile::Timer timer(profile::Caves);\n"
        "        if (generatorVersion >= WorldSave::CaveGeneratorVersion) {   // CAVE_V2\n"
        "            carveCavesV2(chunk, seed, grid);\n"
        "        } else {\n"
        "            carveCaves(chunk, seed, grid);\n"
        "        }\n    }",
        "carveCaves call")
    save_hpp = replace_once(
        save_hpp,
        "    static constexpr std::uint32_t GeneratorVersion = OceanGeneratorVersion;",
        "    static constexpr std::uint32_t CaveGeneratorVersion = 12;   // CAVE_V2\n"
        "    static constexpr std::uint32_t GeneratorVersion = CaveGeneratorVersion;",
        "GeneratorVersion constant")
    save_cpp = replace_once(
        save_cpp,
        "                && generator != WorldSave::BiomeExpansion2GeneratorVersion   // RIVERS\n",
        "                && generator != WorldSave::BiomeExpansion2GeneratorVersion   // RIVERS\n"
        "                && generator != WorldSave::OceanGeneratorVersion   // CAVE_V2\n",
        "accepted generator versions")

    # --- backups, write, verify ---
    pairs = ((WORLD_CPP, world), (SAVE_HPP, save_hpp), (SAVE_CPP, save_cpp))
    backups = []
    for path, _ in pairs:
        backup = Path(str(path) + ".before_cave_v2")
        if not backup.exists():
            shutil.copy2(path, backup)
            print("Backup:", backup)
        backups.append(backup)
    for path, text in pairs:
        path.write_text(text)
    ok = (MARK in WORLD_CPP.read_text()
          and "carveCavesV2(chunk, seed, grid);" in WORLD_CPP.read_text()
          and "CaveGeneratorVersion" in SAVE_HPP.read_text()
          and "OceanGeneratorVersion" in SAVE_CPP.read_text())
    if not ok:
        for (path, _), backup in zip(pairs, backups):
            shutil.copy2(backup, path)
        print("ERROR: verification failed, backups restored")
        return 1
    print("Caves v2 applied (generator version 12).")
    print("Rebuild, then start a NEW world (or delete worlds/default) to see the new caves.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
