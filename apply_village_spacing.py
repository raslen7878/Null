#!/usr/bin/env python3
"""VILLAGE_SPACING: village positions like Java Edition (random spread: 34 / 8 / 10387312).

    python3 apply_village_spacing.py      (from the project root)

Only new worlds (generator 78) change; older worlds keep their villages.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
files = {}


def edit(name, old, new):
    text = files.setdefault(name, (ROOT / name).read_text(encoding="utf-8"))
    if text.count(old) != 1:
        raise SystemExit(f"ERROR: {name}: expected once, found {text.count(old)}: {old!r}. Nothing written.")
    files[name] = text.replace(old, new)


if (ROOT / "src/StructurePlacement.hpp").exists():
    raise SystemExit("already applied")

HEADER = r'''#pragma once
// VILLAGE_SPACING: where Java Edition puts the candidates of a "random spread" structure set.
#include <cstdint>

namespace placement {

constexpr int VillageSpacing = 34;   // chunks: the side of a region
constexpr int VillageSeparation = 8; // chunks
constexpr std::uint64_t VillageSalt = 10387312;

// java.util.Random (the same generator as Minecraft's LegacyRandomSource)
class JavaRandom {
  public:
    explicit JavaRandom(std::uint64_t seed) : state((seed ^ Multiplier) & Mask) {}

    int nextInt(int bound) { // bound > 0
        if ((bound & (bound - 1)) == 0)
            return static_cast<int>((static_cast<std::int64_t>(bound) * next31()) >> 31);
        std::int64_t bits = 0;
        std::int64_t value = 0;
        do {
            bits = next31();
            value = bits % bound;
        } while (bits - value + (bound - 1) > INT32_MAX);
        return static_cast<int>(value);
    }

  private:
    static constexpr std::uint64_t Multiplier = 0x5DEECE66DULL;
    static constexpr std::uint64_t Mask = (1ULL << 48) - 1;
    std::uint64_t state;

    std::int64_t next31() {
        state = (state * Multiplier + 0xBULL) & Mask;
        return static_cast<std::int64_t>(state >> 17);
    }
};

struct ChunkPos {
    int x;
    int z;
};

// The candidate chunk of one region (linear spread). Unsigned math wraps like Java's long.
inline ChunkPos randomSpreadChunk(std::uint64_t worldSeed, int regionX, int regionZ, int spacing,
                                  int separation, std::uint64_t salt) {
    const std::uint64_t seed =
        static_cast<std::uint64_t>(static_cast<std::int64_t>(regionX)) * 341873128712ULL +
        static_cast<std::uint64_t>(static_cast<std::int64_t>(regionZ)) * 132897987541ULL +
        worldSeed + salt;
    JavaRandom random(seed);
    const int offsetX = random.nextInt(spacing - separation);
    const int offsetZ = random.nextInt(spacing - separation);
    return {regionX * spacing + offsetX, regionZ * spacing + offsetZ};
}

} // namespace placement
'''

TEST = r'''// VILLAGE_SPACING: village candidates must match Java Edition.
// Expected values: cubiomes, getFeaturePos(Village, MC 1.21) - an independent implementation.
#include "StructurePlacement.hpp"
#include <cstdio>

int main() {
    struct Case {
        long long seed;
        int regionX, regionZ, blockX, blockZ;
    };
    const Case cases[] = {
        {0LL, 0, 0, 240, 32},
        {0LL, -1, -1, -144, -544},
        {1337LL, 0, 0, 288, 352},
        {1337LL, 1, -2, 800, -784},
        {1337LL, -7, 5, -3440, 2784},
        {-1LL, 0, 0, 48, 352},
        {123456789LL, -1, -1, -352, -352},
        {123456789LL, 1000, -1000, 544064, -543824},
        {-4172144997902289642LL, -7, 5, -3680, 2768},
        {9223372036854775807LL, 1, -2, 928, -768},
    };
    int failed = 0;
    for (const Case& c : cases) {
        const placement::ChunkPos p = placement::randomSpreadChunk(
            static_cast<std::uint64_t>(c.seed), c.regionX, c.regionZ, placement::VillageSpacing,
            placement::VillageSeparation, placement::VillageSalt);
        if (p.x * 16 != c.blockX || p.z * 16 != c.blockZ) {
            std::printf("FAIL seed %lld region %d %d: got %d %d, expected %d %d\n", c.seed,
                        c.regionX, c.regionZ, p.x * 16, p.z * 16, c.blockX, c.blockZ);
            ++failed;
        }
    }
    if (failed == 0)
        std::printf("village placement: all cases match\n");
    return failed == 0 ? 0 : 1;
}
'''

W = "src/World.cpp"
edit(W, '#include "VillageStructure.hpp"\n', '#include "VillageStructure.hpp"\n#include "StructurePlacement.hpp"\n')
edit(W, "    StructureGround ground{StructureGround::Land};\n};\n",
     "    StructureGround ground{StructureGround::Land};\n"
     "    std::uint32_t until{UINT32_MAX}; // VILLAGE_SPACING: last generator with this rule\n"
     "    bool javaSpread{false};          // VILLAGE_SPACING: cells are Java's regions\n};\n\n"
     "bool ruleActive(const StructureRule& rule, std::uint32_t generatorVersion) {\n"
     "    return generatorVersion >= rule.since && generatorVersion <= rule.until;\n}\n")
edit(W, '    {"village", 6301, 384, 64, 0.7f, 96, 8, 48}, // VILLAGE_V1\n',
     '    {"village", 6301, 384, 64, 0.7f, 96, 8, 48, WorldSave::StructuresGeneratorVersion,\n'
     '     StructureGround::Land, WorldSave::MoreStructuresGeneratorVersion}, // VILLAGE_V1\n'
     '    {"village", 6301, placement::VillageSpacing * ChunkSize, 0, 1.0f, 0, 8, 48,\n'
     '     WorldSave::VillageSpacingGeneratorVersion, StructureGround::Land, UINT32_MAX, true},\n')
edit(W, "    if (generatorVersion < rule.since)\n", "    if (!ruleActive(rule, generatorVersion))\n")
edit(W, "    const int centerX = cellX * rule.cellSize + rule.margin + static_cast<int>(hx % static_cast<std::uint32_t>(span));\n"
        "    const int centerZ = cellZ * rule.cellSize + rule.margin + static_cast<int>(hz % static_cast<std::uint32_t>(span));\n",
     "    int centerX = cellX * rule.cellSize + rule.margin + static_cast<int>(hx % static_cast<std::uint32_t>(span));\n"
     "    int centerZ = cellZ * rule.cellSize + rule.margin + static_cast<int>(hz % static_cast<std::uint32_t>(span));\n"
     "    if (rule.javaSpread) { // VILLAGE_SPACING: the position /locate shows in Java\n"
     "        const placement::ChunkPos chunk = placement::randomSpreadChunk(\n"
     "            seed, cellX, cellZ, placement::VillageSpacing, placement::VillageSeparation,\n"
     "            placement::VillageSalt);\n"
     "        centerX = chunk.x * ChunkSize;\n"
     "        centerZ = chunk.z * ChunkSize;\n"
     "    }\n")
# the two look-ups by name must skip the rule of the other generator
text = files[W]
old = "        if (std::strcmp(candidate.kind, kindName) == 0)\n"
if text.count(old) != 2:
    raise SystemExit("ERROR: World.cpp: name look-ups not found. Nothing written.")
files[W] = text.replace(old, "        if (std::strcmp(candidate.kind, kindName) == 0 &&\n"
                             "            ruleActive(candidate, worldGeneratorVersion))\n")

H = "src/WorldSave.hpp"
edit(H, "    static constexpr std::uint32_t GeneratorVersion = MoreStructuresGeneratorVersion;\n",
     "    static constexpr std::uint32_t VillageSpacingGeneratorVersion = 78; // VILLAGE_SPACING\n"
     "    static constexpr std::uint32_t GeneratorVersion = VillageSpacingGeneratorVersion;\n")
edit("src/WorldSave.cpp", "             && generator != GeneratorVersion) ||\n",
     "             && generator != WorldSave::MoreStructuresGeneratorVersion // VILLAGE_SPACING\n"
     "             && generator != GeneratorVersion) ||\n")
# negative seeds, as in Java (strtoull wraps them to the same 64 bits)
edit("src/main.cpp", "if (configuredSeed[0] != '-' && errno", "if (errno")
edit("CMakeLists.txt", "enable_testing()\n",
     "enable_testing()\n\n"
     "add_executable(village_placement_tests tests/VillagePlacementTests.cpp) # VILLAGE_SPACING\n"
     "target_include_directories(village_placement_tests PRIVATE src)\n"
     "add_test(NAME village_placement_tests COMMAND village_placement_tests)\n")

for name, text in files.items():
    (ROOT / name).write_text(text, encoding="utf-8")
(ROOT / "src/StructurePlacement.hpp").write_text(HEADER, encoding="utf-8")
(ROOT / "tests/VillagePlacementTests.cpp").write_text(TEST, encoding="utf-8")
print("VILLAGE_SPACING applied: run cmake again, then ctest -R village_placement")
