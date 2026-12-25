#!/usr/bin/env python3
"""LARGE_DRIPSTONE: thick dripstone columns from floor and ceiling (generator version +1).

Run it after apply_caves_v6.py (any order after the dripstone caves, version 15, works).
For NEW worlds only; saved worlds keep what they have.
  * Adds a large-dripstone carver in the style of Minecraft's large dripstone feature:
    inside the dripstone zones, in vertical cave gaps 4 to 30 blocks high, a stalactite
    from the ceiling and a stalagmite from the floor, thick at the root and thin at the
    tip (a concave horn profile; blunt ones end flat), often meeting into one column.
    Thick blunt columns lean sideways with the height. A root must stand on mostly solid
    stone or its radius is halved. Radius 2 to 6, at most a third of the gap height.
    No new block: the columns are made of the existing DripstoneBlock.
  * Adds WorldSave::LargeDripstoneGeneratorVersion and makes it the current version.
  * WorldSave.cpp: every generator version declared in WorldSave.hpp stays accepted.

Usage: python3 tools/apply_caves_v7.py   (project root)
Idempotent. Makes <file>.before_large_dripstone first, restores them if a check fails.
"""
import re
import shutil
import sys
from pathlib import Path

WORLD = Path("src/World.cpp")
HPP = Path("src/WorldSave.hpp")
SAVE = Path("src/WorldSave.cpp")
SUFFIX = ".before_large_dripstone"
MARK = "LARGE_DRIPSTONE"

CPP_BLOCK = r'''// ----- large dripstone (LARGE_DRIPSTONE) ----------------------------------------
//
// Thick dripstone columns that hang from the ceiling and rise from the floor of a cave,
// often meeting in the middle, written from what the large-dripstone feature of
// Minecraft does (the idea, not its code):
//  * inside a dripstone zone, pick a vertical air gap 4 to 30 blocks high; the root
//    radius is random but limited to a third of the gap, so low caves get thin columns;
//  * a stalactite (from the ceiling) and a stalagmite (from the floor) are built from
//    the same radius, each with its own height scale and "bluntness" (how wide the tip
//    stays: a blunt one ends flat, a sharp one ends in a point);
//  * the height at each distance from the axis follows a concave horn profile, so the
//    column is thick at the root and thin at the tip; a fifth of the cells are shortened;
//  * thick, blunt columns lean sideways with the height (a "wind" offset), so they are
//    not all plumb;
//  * a root is only built when most of the stone layer it grows from is really solid;
//    otherwise its radius is halved, and below radius 2 it is dropped.
// Every column lies completely inside its own chunk (a margin of the radius plus the
// lean), and only uses that chunk's blocks, so chunk borders always agree.
namespace LargeDripstone {
constexpr int BaseAttempts = 20;
constexpr int ExtraAttempts = 20;
constexpr float MinZone = 0.25f;         // zone strength (0..1) needed here
constexpr int MinGap = 4;
constexpr int MaxGap = 30;
constexpr int MinRadius = 2;
constexpr int MaxRadius = 6;
constexpr float RadiusToGap = 0.33f;
constexpr int MaxLean = 3;
constexpr float MinRadiusForLean = 4.0f;
constexpr float MinBluntnessForLean = 0.6f;
constexpr float EmbeddedShare = 0.7f;
}

namespace large_dripstone_detail {
bool isEmpty(Block block) {
    return block == Block::Air || isPointedDripstone(block) || isAnyWater(block);
}
bool isRock(Block block) {
    return !isEmpty(block) && !isPlantBlock(block) && !isSeagrassBlock(block);
}

struct Lean {
    float x = 0.0f;
    float z = 0.0f;
    int originY = 0;
    int limit = 0;
    int dx(int y) const {
        return std::clamp(static_cast<int>(std::floor(x * static_cast<float>(originY - y))), -limit, limit);
    }
    int dz(int y) const {
        return std::clamp(static_cast<int>(std::floor(z * static_cast<float>(originY - y))), -limit, limit);
    }
};

struct Horn {
    int rootY;          // first cell of the column, next to the rock it grows from
    bool up;            // stalagmite when true
    int radius;
    float bluntness;
    float scale;

    // Height of the horn at distance `distance` from its axis: tall in the middle,
    // zero at the root radius. A blunt horn stops growing taller inside its tip radius.
    int heightAt(float distance) const {
        const float effective = std::max(distance, bluntness * 0.7f);
        const float t = effective / static_cast<float>(radius);
        if (t >= 1.0f) return 0;
        return static_cast<int>(scale * static_cast<float>(radius) * 2.2f * std::pow(1.0f - t, 1.8f));
    }
    bool suitableForLean() const {
        return static_cast<float>(radius) >= LargeDripstone::MinRadiusForLean
            && bluntness >= LargeDripstone::MinBluntnessForLean;
    }
};

// Most of the stone layer under the root (over a stalagmite) or over it (under a
// stalactite) must be solid, or the column would stand on air.
bool embedded(const Chunk& chunk, const Horn& horn, int centerX, int centerZ, const Lean& lean) {
    const int layer = horn.up ? horn.rootY - 1 : horn.rootY + 1;
    int solid = 0;
    int total = 0;
    for (int dz = -horn.radius; dz <= horn.radius; ++dz) {
        for (int dx = -horn.radius; dx <= horn.radius; ++dx) {
            if (dx * dx + dz * dz > horn.radius * horn.radius) continue;
            ++total;
            if (isRock(chunk.get(centerX + dx + lean.dx(horn.rootY), layer,
                                 centerZ + dz + lean.dz(horn.rootY)))) {
                ++solid;
            }
        }
    }
    return static_cast<float>(solid) >= LargeDripstone::EmbeddedShare * static_cast<float>(total);
}

void build(Chunk& chunk, const Horn& horn, int centerX, int centerZ, const Lean& lean,
           int highest, CaveRandom& random) {
    for (int dz = -horn.radius; dz <= horn.radius; ++dz) {
        for (int dx = -horn.radius; dx <= horn.radius; ++dx) {
            const float distance = std::sqrt(static_cast<float>(dx * dx + dz * dz));
            if (distance > static_cast<float>(horn.radius)) continue;
            int height = horn.heightAt(distance);
            if (height <= 0) continue;
            if (random.unit() < 0.2f) {
                height = static_cast<int>(static_cast<float>(height) * (0.8f + 0.2f * random.unit()));
            }
            bool leftRock = false;
            for (int i = 0; i < height; ++i) {
                const int y = horn.up ? horn.rootY + i : horn.rootY - i;
                if (y < CaveFloor + 1 || y > highest) break;
                const int x = centerX + dx + lean.dx(y);
                const int z = centerZ + dz + lean.dz(y);
                const Block block = chunk.get(x, y, z);
                if (isEmpty(block)) {
                    chunk.set(x, y, z, Block::DripstoneBlock);
                    leftRock = true;
                } else if (leftRock && isRock(block)) {
                    break;   // ran into the far wall
                }
            }
        }
    }
}
}  // namespace large_dripstone_detail

void carveLargeDripstone(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    using namespace large_dripstone_detail;
    CaveRandom random(fieldSeed(seed, 193), chunk.x, chunk.z);
    const std::uint64_t zoneSeed = fieldSeed(seed, 170);   // the zones of the dripstone caves
    const int attempts = LargeDripstone::BaseAttempts + random.below(LargeDripstone::ExtraAttempts + 1);
    for (int attempt = 0; attempt < attempts; ++attempt) {
        const int radiusWanted = LargeDripstone::MinRadius
            + random.below(LargeDripstone::MaxRadius - LargeDripstone::MinRadius + 1);
        const int low = radiusWanted;
        const int high = ChunkSize - 1 - radiusWanted;
        const int lean = std::min(LargeDripstone::MaxLean, (high - low) / 2);
        const int centerX = low + lean + random.below(high - low - 2 * lean + 1);
        const int centerZ = low + lean + random.below(high - low - 2 * lean + 1);
        const float gapDraw = random.unit();
        const float scaleDraw[2] = {random.unit(), random.unit()};
        const float bluntDraw[2] = {random.unit(), random.unit()};
        const float windSpeed = random.unit() * 0.3f;
        const float windAngle = random.unit() * 3.14159265f;

        const float zone = perlin2(zoneSeed,
                                   static_cast<float>(chunk.x * ChunkSize + centerX) / DripstoneCave::ZoneScale,
                                   static_cast<float>(chunk.z * ChunkSize + centerZ) / DripstoneCave::ZoneScale);
        const float strength = std::clamp((zone - DripstoneCave::ZoneThreshold) / DripstoneCave::ZoneRamp,
                                          0.0f, 1.0f);
        if (strength < LargeDripstone::MinZone) continue;

        // Vertical air gaps of the centre column: rock below, rock above.
        const int top = std::min(grid.at(centerX, centerZ).height - DripstoneCave::MinDepth, ChunkHeight - 3);
        struct Gap { int floor; int ceiling; };
        std::array<Gap, 16> gaps{};
        int gapCount = 0;
        int floorY = -1;
        for (int y = CaveFloor + 2; y <= top && gapCount < 16; ++y) {
            const Block block = chunk.get(centerX, y, centerZ);
            if (isRock(block)) {
                if (floorY >= 0) {
                    const int height = y - floorY - 1;
                    if (height >= LargeDripstone::MinGap && height <= LargeDripstone::MaxGap) {
                        gaps[static_cast<std::size_t>(gapCount++)] = {floorY, y};
                    }
                }
                floorY = y;
            } else if (!isEmpty(block)) {
                floorY = -1;   // a plant or something else: not a clean gap
            }
        }
        if (gapCount == 0) continue;
        const Gap gap = gaps[static_cast<std::size_t>(std::min(gapCount - 1, static_cast<int>(gapDraw * static_cast<float>(gapCount))))];
        const int gapHeight = gap.ceiling - gap.floor - 1;

        const int byHeight = static_cast<int>(static_cast<float>(gapHeight) * LargeDripstone::RadiusToGap);
        const int radius = std::min(radiusWanted, std::max(LargeDripstone::MinRadius, byHeight));

        Horn stalactite{gap.ceiling - 1, false, radius, 0.3f + 0.6f * bluntDraw[0], 0.4f + 1.6f * scaleDraw[0]};
        Horn stalagmite{gap.floor + 1, true, radius, 0.4f + 0.6f * bluntDraw[1], 0.4f + 1.6f * scaleDraw[1]};
        Lean wind;
        if (stalactite.suitableForLean() && stalagmite.suitableForLean() && lean > 0) {
            wind.x = std::cos(windAngle) * windSpeed;
            wind.z = std::sin(windAngle) * windSpeed;
            wind.originY = (gap.floor + gap.ceiling) / 2;
            wind.limit = lean;
        }
        for (Horn* horn : {&stalactite, &stalagmite}) {
            while (horn->radius > 1 && !embedded(chunk, *horn, centerX, centerZ, wind)) {
                horn->radius /= 2;
            }
            if (horn->radius <= 1) continue;
            build(chunk, *horn, centerX, centerZ, wind, top, random);
        }
    }
}
'''

GATE = re.compile(r"([ \t]*)if \(generatorVersion >= WorldSave::DripstoneGeneratorVersion\) \{[^\n]*\n"
                  r"[ \t]*carveDripstoneCaves\(chunk, seed, grid\);[ \t]*\n[ \t]*\}[ \t]*\n")


def fail(message, restore=()):
    for path in restore:
        backup = Path(str(path) + SUFFIX)
        if backup.exists():
            shutil.copy2(backup, path)
    print("ERROR:", message)
    return 1


def patch_header(text):
    match = re.search(r"^([ \t]*)static constexpr std::uint32_t GeneratorVersion = (\w+);[^\n]*\n",
                      text, re.M)
    if not match:
        return None, "GeneratorVersion line not found in WorldSave.hpp"
    current = match.group(2)
    if "DripstoneGeneratorVersion" not in text:
        return None, "DripstoneGeneratorVersion is missing from WorldSave.hpp"
    number = re.search(r"static constexpr std::uint32_t %s = (\d+);" % current, text)
    if not number:
        return None, "the value of %s was not found (expected a plain number)" % current
    indent = match.group(1)
    new_lines = (
        "%sstatic constexpr std::uint32_t LargeDripstoneGeneratorVersion = %d;   // LARGE_DRIPSTONE\n"
        "%sstatic constexpr std::uint32_t GeneratorVersion = LargeDripstoneGeneratorVersion;\n"
        % (indent, int(number.group(1)) + 1, indent))
    return text[:match.start()] + new_lines + text[match.end():], None


def patch_save(text, header_text):
    anchor = "&& generator != GeneratorVersion)"
    if text.count(anchor) != 1:
        return None, "version list anchor not found exactly once in WorldSave.cpp"
    declared = re.findall(r"static constexpr std::uint32_t (\w+GeneratorVersion) =", header_text)
    missing = [name for name in declared
               if name != "LargeDripstoneGeneratorVersion"
               and ("generator != WorldSave::%s" % name) not in text]
    position = text.index(anchor)
    line_start = text.rfind("\n", 0, position) + 1
    indent = text[line_start:position]
    added = "".join("%s&& generator != WorldSave::%s\n" % (indent, name) for name in missing)
    return text[:line_start] + added + text[line_start:], missing


def patch_world(text):
    if "void carveDripstoneCaves(" not in text or "struct CaveRandom" not in text:
        return None, "carveDripstoneCaves or CaveRandom not found in World.cpp (needs versions 15 and 16 or newer)"
    if len(GATE.findall(text)) != 1:
        return None, "the carveDripstoneCaves gate was not found exactly once in generateChunkData"
    marker = "World::World(std::filesystem::path saveDirectory"
    if text.count(marker) != 1:
        return None, "World::World constructor not found exactly once"
    head = text[:text.index(marker)].rstrip()
    if not head.endswith("}"):
        return None, "the anonymous namespace does not end right before World::World"
    cut = len(head) - 1
    text = text[:cut] + CPP_BLOCK.rstrip("\n") + "\n\n" + text[cut:]

    def add_large_dripstone(match):
        indent = match.group(1)
        return (match.group(0)
                + indent + "if (generatorVersion >= WorldSave::LargeDripstoneGeneratorVersion) {   // LARGE_DRIPSTONE\n"
                + indent + "    carveLargeDripstone(chunk, seed, grid);\n"
                + indent + "}\n")
    return GATE.sub(add_large_dripstone, text, count=1), None


def main():
    for path in (WORLD, HPP, SAVE):
        if not path.exists():
            return fail("%s not found: run from the project root" % path)
    world, header, save = WORLD.read_text(), HPP.read_text(), SAVE.read_text()
    if MARK in world and MARK in header:
        print("Already applied, nothing to do.")
        return 0
    if CPP_BLOCK.count("{") != CPP_BLOCK.count("}"):
        return fail("internal error: unbalanced braces in the new C++ block")
    new_header, error = patch_header(header)
    if error:
        return fail(error)
    new_save, missing = patch_save(save, new_header)
    if new_save is None:
        return fail(missing)
    new_world, error = patch_world(world)
    if error:
        return fail(error)
    changes = [(WORLD, new_world), (HPP, new_header), (SAVE, new_save)]
    for path, _ in changes:
        backup = Path(str(path) + SUFFIX)
        if not backup.exists():
            shutil.copy2(path, backup)
            print("Backup:", backup)
    for path, text in changes:
        path.write_text(text)
    ok = ("carveLargeDripstone(chunk, seed, grid);" in WORLD.read_text()
          and "void carveLargeDripstone(" in WORLD.read_text()
          and "World::World(std::filesystem::path" in WORLD.read_text()
          and "LargeDripstoneGeneratorVersion" in HPP.read_text())
    if not ok:
        return fail("verification failed, backups restored", [p for p, _ in changes])
    print("Large dripstone applied.")
    if missing:
        print("WorldSave.cpp now also accepts:", ", ".join(missing))
    print("New worlds get large dripstone columns; saved worlds keep their old terrain.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
