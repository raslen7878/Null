#!/usr/bin/env python3
"""FLAT_TUNNELS: long, low, winding galleries at constant height (generator version +1).

Run it AFTER apply_caves_v4.py (canyons). For NEW worlds only; saved worlds keep what they have.
  * Adds a gallery carver in the style of Minecraft's "2D spaghetti" caves: the path is the
    zero line of a slow noise field (smooth curves, forks, loops), the height follows another
    slow field (two layers: deep and shallow), size varies from place to place, and a rarity
    field decides where galleries exist at all. Flat floor, low ceiling, rough walls.
    Galleries keep a thick roof: they reach the surface only through other caves.
  * Adds WorldSave::FlatTunnelGeneratorVersion and makes it the current version.
  * WorldSave.cpp: every generator version declared in WorldSave.hpp stays accepted.

Usage: python3 tools/apply_caves_v5.py   (project root)
Idempotent. Makes <file>.before_flat_tunnels first, restores them if a check fails.
"""
import re
import shutil
import sys
from pathlib import Path

WORLD = Path("src/World.cpp")
HPP = Path("src/WorldSave.hpp")
SAVE = Path("src/WorldSave.cpp")
SUFFIX = ".before_flat_tunnels"
MARK = "FLAT_TUNNELS"

CPP_BLOCK = r'''// ----- flat tunnels (FLAT_TUNNELS) ----------------------------------------------
//
// Long, low, winding galleries that stay at one height instead of climbing and diving,
// written from the "2D spaghetti" idea of Minecraft's noise caves (the idea, not its code):
//  * the path of a gallery is the zero line of a slow 2D noise field, so galleries follow
//    smooth curves, fork where lines meet and sometimes close into loops;
//  * the height of the gallery comes from another slow 2D field, so it rises and falls
//    gently over many blocks (there are two layers, a deep one and a shallow one);
//  * a third field changes the size of the gallery from place to place (thin passages
//    and wide halls), and a fourth one decides where galleries exist at all ("rarity");
//  * the wall is made rough by adding a little fine noise to the path field;
//  * the cross-section is a low ellipse with a flat floor.
// Galleries never come closer to the ground than a thick roof, so they only connect to
// the surface through other caves. Only a function of (seed, column): borders match.
namespace FlatTunnel {
constexpr int Layers = 2;
constexpr float PathScale = 42.0f;        // blocks per unit of the path field
constexpr float ElevationScale = 150.0f;
constexpr float SizeScale = 80.0f;
constexpr float CountryScale = 240.0f;
constexpr float HalfWidthMin = 0.028f;    // path-field units; ~3 to ~6 blocks wide
constexpr float HalfWidthMax = 0.070f;
constexpr float HalfHeightMin = 2.0f;
constexpr float HalfHeightMax = 4.0f;
constexpr float FlatFloor = -0.55f;
constexpr int RoofMargin = 9;             // rock left over the gallery under dry land
constexpr int SeabedMargin = 14;
}

void carveFlatTunnels(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    for (int layer = 0; layer < FlatTunnel::Layers; ++layer) {
        const int salt = 200 + layer * 10;
        const std::uint64_t pathSeed = fieldSeed(seed, salt);
        const std::uint64_t roughSeed = fieldSeed(seed, salt + 1);
        const std::uint64_t elevationSeed = fieldSeed(seed, salt + 2);
        const std::uint64_t sizeSeed = fieldSeed(seed, salt + 3);
        const std::uint64_t countrySeed = fieldSeed(seed, salt + 4);
        for (int localZ = 0; localZ < ChunkSize; ++localZ) {
            for (int localX = 0; localX < ChunkSize; ++localX) {
                const float x = static_cast<float>(chunk.x * ChunkSize + localX);
                const float z = static_cast<float>(chunk.z * ChunkSize + localZ);
                const float country = perlin2(countrySeed, x / FlatTunnel::CountryScale,
                                              z / FlatTunnel::CountryScale);
                const float presence = smoothStep(-0.20f, 0.12f, country);
                if (presence <= 0.0f) continue;
                const float size = std::clamp(
                    0.5f + 1.4f * perlin2(sizeSeed, x / FlatTunnel::SizeScale, z / FlatTunnel::SizeScale),
                    0.0f, 1.0f);
                const float halfWidth = (FlatTunnel::HalfWidthMin
                    + (FlatTunnel::HalfWidthMax - FlatTunnel::HalfWidthMin) * size) * presence;
                const float path = perlin2(pathSeed, x / FlatTunnel::PathScale, z / FlatTunnel::PathScale)
                    + 0.03f * perlin2(roughSeed, x / 6.0f, z / 6.0f);
                if (std::abs(path) >= halfWidth) continue;
                const float across = std::abs(path) / halfWidth;

                const Column& column = grid.at(localX, localZ);
                const int surface = column.height;
                const int limit = surface > SeaY + 2 ? surface - FlatTunnel::RoofMargin
                                                     : surface - FlatTunnel::SeabedMargin;
                const int low = layer == 0 ? CaveFloor + 14 : 60;
                const int high = std::max(low + 1, layer == 0 ? 70 : surface - 16);
                const float rise = std::clamp(
                    0.5f + 1.4f * perlin2(elevationSeed, x / FlatTunnel::ElevationScale,
                                          z / FlatTunnel::ElevationScale),
                    0.0f, 1.0f);
                const float center = static_cast<float>(low) + rise * static_cast<float>(high - low);
                const float halfHeight = FlatTunnel::HalfHeightMin
                    + (FlatTunnel::HalfHeightMax - FlatTunnel::HalfHeightMin) * size;
                const int fromY = std::max(CaveFloor + 3, static_cast<int>(std::floor(center - halfHeight)));
                const int toY = std::min(limit, static_cast<int>(std::ceil(center + halfHeight)));
                for (int y = fromY; y <= toY; ++y) {
                    const float dy = (static_cast<float>(y) + 0.5f - center) / halfHeight;
                    if (dy > FlatTunnel::FlatFloor && across * across + dy * dy < 1.0f) {
                        chunk.set(localX, y, localZ, Block::Air);
                    }
                }
            }
        }
    }
}
'''

GATE = re.compile(r"([ \t]*)if \(generatorVersion >= WorldSave::CanyonGeneratorVersion\) \{[^\n]*\n"
                  r"[ \t]*carveCanyons\(chunk, seed, grid, generatorVersion\);[ \t]*\n[ \t]*\}[ \t]*\n")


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
    if "CanyonGeneratorVersion" not in text:
        return None, "CanyonGeneratorVersion is missing: run apply_caves_v4.py first"
    number = re.search(r"static constexpr std::uint32_t %s = (\d+);" % current, text)
    if not number:
        return None, "the value of %s was not found (expected a plain number)" % current
    indent = match.group(1)
    new_lines = (
        "%sstatic constexpr std::uint32_t FlatTunnelGeneratorVersion = %d;   // FLAT_TUNNELS\n"
        "%sstatic constexpr std::uint32_t GeneratorVersion = FlatTunnelGeneratorVersion;\n"
        % (indent, int(number.group(1)) + 1, indent))
    return text[:match.start()] + new_lines + text[match.end():], None


def patch_save(text, header_text):
    anchor = "&& generator != GeneratorVersion)"
    if text.count(anchor) != 1:
        return None, "version list anchor not found exactly once in WorldSave.cpp"
    declared = re.findall(r"static constexpr std::uint32_t (\w+GeneratorVersion) =", header_text)
    missing = [name for name in declared
               if name != "FlatTunnelGeneratorVersion"
               and ("generator != WorldSave::%s" % name) not in text]
    position = text.index(anchor)
    line_start = text.rfind("\n", 0, position) + 1
    indent = text[line_start:position]
    added = "".join("%s&& generator != WorldSave::%s\n" % (indent, name) for name in missing)
    return text[:line_start] + added + text[line_start:], missing


def patch_world(text):
    if "carveCanyons(chunk, seed, grid, generatorVersion);" not in text:
        return None, "the canyons are missing: run apply_caves_v4.py first"
    if len(GATE.findall(text)) != 1:
        return None, "the canyon gate was not found exactly once in generateChunkData"
    marker = "World::World(std::filesystem::path saveDirectory"
    if text.count(marker) != 1:
        return None, "World::World constructor not found exactly once"
    head = text[:text.index(marker)].rstrip()
    if not head.endswith("}"):
        return None, "the anonymous namespace does not end right before World::World"
    cut = len(head) - 1
    text = text[:cut] + CPP_BLOCK.rstrip("\n") + "\n\n" + text[cut:]

    def add_flat_tunnels(match):
        indent = match.group(1)
        return (match.group(0)
                + indent + "if (generatorVersion >= WorldSave::FlatTunnelGeneratorVersion) {   // FLAT_TUNNELS\n"
                + indent + "    carveFlatTunnels(chunk, seed, grid);\n"
                + indent + "}\n")
    return GATE.sub(add_flat_tunnels, text, count=1), None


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
    ok = ("carveFlatTunnels(chunk, seed, grid);" in WORLD.read_text()
          and "void carveFlatTunnels(" in WORLD.read_text()
          and "World::World(std::filesystem::path" in WORLD.read_text()
          and "FlatTunnelGeneratorVersion" in HPP.read_text())
    if not ok:
        return fail("verification failed, backups restored", [p for p, _ in changes])
    print("Flat tunnels applied.")
    if missing:
        print("WorldSave.cpp now also accepts:", ", ".join(missing))
    print("New worlds get flat tunnels; saved worlds keep their old terrain.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
