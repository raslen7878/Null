#!/usr/bin/env python3
"""DEEP_CAVES: extra branching caves in the lower part of the world (generator version +1).

Run it AFTER apply_caves_v5.py (flat tunnels). For NEW worlds only; saved worlds keep what they have.
  * Adds a second, independent set of branching worm caves that start only between the
    bottom of the world and height 60 (like Minecraft's "extra underground" caves): about
    9% of source chunks, more rooms, never open to the surface. The depths become denser
    and better connected than the upper rock. Uses the worm carver of apply_caves_v3.py.
  * Adds WorldSave::DeepCaveGeneratorVersion and makes it the current version.
  * WorldSave.cpp: every generator version declared in WorldSave.hpp stays accepted.

Usage: python3 tools/apply_caves_v6.py   (project root)
Idempotent. Makes <file>.before_deep_caves first, restores them if a check fails.
"""
import re
import shutil
import sys
from pathlib import Path

WORLD = Path("src/World.cpp")
HPP = Path("src/WorldSave.hpp")
SAVE = Path("src/WorldSave.cpp")
SUFFIX = ".before_deep_caves"
MARK = "DEEP_CAVES"

CPP_BLOCK = r'''// ----- deep caves (DEEP_CAVES) --------------------------------------------------
//
// A second, independent set of branching worm caves that start only in the lower part
// of the world, like the "extra underground" caves of Minecraft (about 7% of chunks, only
// up to a limited height, no connection to the surface of their own). Together with the
// normal caves this makes the depths denser and more connected than the upper rock.
// They reuse the worm and ball carvers of the branching caves, with their own seed, and
// are never "open": they cannot make mouths. A function of (seed, position) only.
namespace DeepCave {
constexpr float Chance = 0.09f;          // per source chunk
constexpr int HighestStart = 60;         // the worm may still climb above this height
constexpr float RoomChance = 0.30f;
}

void carveDeepCaves(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    const std::uint64_t base = fieldSeed(seed, 192);
    for (int sourceZ = chunk.z - ClassicCave::SourceRadius;
         sourceZ <= chunk.z + ClassicCave::SourceRadius; ++sourceZ) {
        for (int sourceX = chunk.x - ClassicCave::SourceRadius;
             sourceX <= chunk.x + ClassicCave::SourceRadius; ++sourceX) {
            CaveRandom random(base, sourceX, sourceZ);
            if (random.unit() >= DeepCave::Chance) continue;
            const int caves = 1 + random.below(1 + random.below(1 + random.below(3)));
            for (int cave = 0; cave < caves; ++cave) {
                const float x = static_cast<float>(sourceX * ChunkSize) + random.unit() * ChunkSize;
                const float z = static_cast<float>(sourceZ * ChunkSize) + random.unit() * ChunkSize;
                const float y = static_cast<float>(CaveFloor + 8)
                    + random.unit() * static_cast<float>(DeepCave::HighestStart - CaveFloor - 8);
                const float roomDraw = random.unit();
                const float roomSize = random.unit();
                const float roomFlat = random.unit();
                const int extraTunnels = random.below(4);
                int tunnels = 1;
                if (roomDraw < DeepCave::RoomChance) {
                    const float roomRadius = 3.0f + roomSize * 6.5f;
                    carveWormEllipsoid(chunk, grid, x + 1.0f, y, z, roomRadius,
                                       roomRadius * (0.4f + 0.5f * roomFlat), false);
                    tunnels += extraTunnels;
                }
                for (int tunnel = 0; tunnel < tunnels; ++tunnel) {
                    const float yaw = random.unit() * 6.2831853f;
                    const float pitch = (random.unit() - 0.5f) * 0.25f;
                    float width = random.unit() * 2.0f + random.unit();
                    if (random.unit() < 0.10f) width *= random.unit() * random.unit() * 3.0f + 1.0f;
                    const int steps = 85 + random.below(28);
                    const std::uint64_t wormSeed = random.next();
                    carveBranchWorm(chunk, grid, wormSeed, x, y, z, width, yaw, pitch, 0, steps, false);
                }
            }
        }
    }
}
'''

GATE = re.compile(r"([ \t]*)if \(generatorVersion >= WorldSave::FlatTunnelGeneratorVersion\) \{[^\n]*\n"
                  r"[ \t]*carveFlatTunnels\(chunk, seed, grid\);[ \t]*\n[ \t]*\}[ \t]*\n")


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
    if "FlatTunnelGeneratorVersion" not in text:
        return None, "FlatTunnelGeneratorVersion is missing: run apply_caves_v5.py first"
    number = re.search(r"static constexpr std::uint32_t %s = (\d+);" % current, text)
    if not number:
        return None, "the value of %s was not found (expected a plain number)" % current
    indent = match.group(1)
    new_lines = (
        "%sstatic constexpr std::uint32_t DeepCaveGeneratorVersion = %d;   // DEEP_CAVES\n"
        "%sstatic constexpr std::uint32_t GeneratorVersion = DeepCaveGeneratorVersion;\n"
        % (indent, int(number.group(1)) + 1, indent))
    return text[:match.start()] + new_lines + text[match.end():], None


def patch_save(text, header_text):
    anchor = "&& generator != GeneratorVersion)"
    if text.count(anchor) != 1:
        return None, "version list anchor not found exactly once in WorldSave.cpp"
    declared = re.findall(r"static constexpr std::uint32_t (\w+GeneratorVersion) =", header_text)
    missing = [name for name in declared
               if name != "DeepCaveGeneratorVersion"
               and ("generator != WorldSave::%s" % name) not in text]
    position = text.index(anchor)
    line_start = text.rfind("\n", 0, position) + 1
    indent = text[line_start:position]
    added = "".join("%s&& generator != WorldSave::%s\n" % (indent, name) for name in missing)
    return text[:line_start] + added + text[line_start:], missing


def patch_world(text):
    if "carveFlatTunnels(chunk, seed, grid);" not in text:
        return None, "the flat tunnels are missing: run apply_caves_v5.py first"
    if len(GATE.findall(text)) != 1:
        return None, "the flat tunnel gate was not found exactly once in generateChunkData"
    marker = "World::World(std::filesystem::path saveDirectory"
    if text.count(marker) != 1:
        return None, "World::World constructor not found exactly once"
    head = text[:text.index(marker)].rstrip()
    if not head.endswith("}"):
        return None, "the anonymous namespace does not end right before World::World"
    cut = len(head) - 1
    text = text[:cut] + CPP_BLOCK.rstrip("\n") + "\n\n" + text[cut:]

    def add_deep_caves(match):
        indent = match.group(1)
        return (match.group(0)
                + indent + "if (generatorVersion >= WorldSave::DeepCaveGeneratorVersion) {   // DEEP_CAVES\n"
                + indent + "    carveDeepCaves(chunk, seed, grid);\n"
                + indent + "}\n")
    return GATE.sub(add_deep_caves, text, count=1), None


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
    ok = ("carveDeepCaves(chunk, seed, grid);" in WORLD.read_text()
          and "void carveDeepCaves(" in WORLD.read_text()
          and "World::World(std::filesystem::path" in WORLD.read_text()
          and "DeepCaveGeneratorVersion" in HPP.read_text())
    if not ok:
        return fail("verification failed, backups restored", [p for p, _ in changes])
    print("Deep caves applied.")
    if missing:
        print("WorldSave.cpp now also accepts:", ", ".join(missing))
    print("New worlds get deep caves; saved worlds keep their old terrain.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
