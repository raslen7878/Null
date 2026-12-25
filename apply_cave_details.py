#!/usr/bin/env python3
"""CAVE_DETAILS: details inside caves, using blocks you already have.
 * floors: patches of gravel on dry cave floors, clay on floors under cave water
 * cave mushrooms (brown/red) on dark cave floors in patches
 * giant ore veins: long winding tubes of copper ore in granite (shallower) and iron ore in tuff (deeper),
   with an occasional raw-ore block
Pure function of (seed, position). New generator version, so old worlds do not change.
Patches World.cpp and WorldSave.hpp. Run from the project root. Options: --dry-run.
Marker CAVE_DETAILS, backups <file>.before_cave_details"""
import re
import sys
from pathlib import Path

MARK = "CAVE_DETAILS"
BACKUP = ".before_cave_details"

FUNC = r'''// ----- cave details (CAVE_DETAILS) --------------------------------------------
//
// Gravel / clay patches on cave floors, cave mushrooms and giant ore veins. Everything is a pure
// function of (seed, position) so neighbouring chunks agree.
namespace CaveDetails {
constexpr int FloorMinDepth = 8;          // floors closer to the surface than this are left alone
constexpr float GravelThreshold = 0.30f;
constexpr float ClayThreshold = 0.22f;
constexpr float MushroomPatch = 0.34f;
constexpr float MushroomChance = 0.22f;
constexpr float VeinWidth = 0.05f;        // half width (noise units) of the giant ore tubes
constexpr float VeinOreShare = 0.72f;     // the rest of the vein is filler rock
constexpr float VeinRawShare = 0.025f;
}

bool isCaveRock(Block block) {
    return block == Block::Stone || block == Block::Deepslate || block == Block::Granite
        || block == Block::Diorite || block == Block::Andesite || block == Block::Tuff;
}

void carveCaveDetails(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    const Perlin3Sampler gravelNoise(fieldSeed(seed, 350));
    const Perlin3Sampler clayNoise(fieldSeed(seed, 351));
    const Perlin3Sampler mushroomNoise(fieldSeed(seed, 352));
    const Perlin3Sampler veinA(fieldSeed(seed, 353));
    const Perlin3Sampler veinB(fieldSeed(seed, 354));
    const Perlin3Sampler veinKind(fieldSeed(seed, 355));
    const std::uint64_t veinHash = fieldSeed(seed, 356);
    const std::uint64_t floorHash = fieldSeed(seed, 357);
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const int worldX = minX + localX;
            const int worldZ = minZ + localZ;
            const float wx = static_cast<float>(worldX);
            const float wz = static_cast<float>(worldZ);
            const int surface = grid.at(localX, localZ).height;
            const int top = surface - CaveDetails::FloorMinDepth;

            // --- giant ore veins: the crossing of two noise "sheets" is a winding tube
            for (int y = 12; y <= top; ++y) {
                const float wy = static_cast<float>(y);
                const float a = std::fabs(veinA.sample(wx / 26.0f, wy / 20.0f, wz / 26.0f));
                if (a > CaveDetails::VeinWidth) continue;
                const float b = std::fabs(veinB.sample(wx / 26.0f + 41.0f, wy / 20.0f, wz / 26.0f));
                if (b > CaveDetails::VeinWidth) continue;
                const Block host = chunk.get(localX, y, localZ);
                if (!isCaveRock(host)) continue;
                const int depth = surface - y;
                const bool copper = veinKind.sample(wx / 140.0f, 9.0f, wz / 140.0f) > 0.0f;
                if (copper ? (depth < 12 || depth > 75) : (depth < 45 || depth > 150)) continue;
                const float roll = static_cast<float>(seededHash(veinHash, worldX, y, worldZ) & 0xffffU) / 65536.0f;
                Block block;
                if (roll < CaveDetails::VeinRawShare) {
                    block = copper ? Block::RawCopperBlock : Block::RawIronBlock;
                } else if (roll < CaveDetails::VeinOreShare) {
                    const bool deep = host == Block::Deepslate;
                    block = copper ? (deep ? Block::DeepslateCopperOre : Block::CopperOre)
                                   : (deep ? Block::DeepslateIronOre : Block::IronOre);
                } else {
                    block = copper ? Block::Granite : Block::Tuff;
                }
                chunk.set(localX, y, localZ, block);
            }

            // --- floors
            for (int y = CaveFloor + 2; y <= top; ++y) {
                const Block floor = chunk.get(localX, y, localZ);
                if (!isCaveRock(floor)) continue;
                const Block above = chunk.get(localX, y + 1, localZ);
                if (above != Block::Air && above != Block::Water) continue;
                const float wy = static_cast<float>(y);
                if (above == Block::Water) {
                    if (clayNoise.sample(wx / 8.0f, wy / 6.0f, wz / 8.0f) > CaveDetails::ClayThreshold) {
                        chunk.set(localX, y, localZ, Block::Clay);
                    }
                    continue;
                }
                if (gravelNoise.sample(wx / 7.0f, wy / 6.0f, wz / 7.0f) > CaveDetails::GravelThreshold) {
                    chunk.set(localX, y, localZ, Block::Gravel);
                    continue;
                }
                if (y > 3 && surface - y >= 14
                    && mushroomNoise.sample(wx / 12.0f, wy / 8.0f, wz / 12.0f) > CaveDetails::MushroomPatch
                    && static_cast<float>(seededHash(floorHash, worldX, y, worldZ) & 0xffffU) / 65536.0f
                        < CaveDetails::MushroomChance) {
                    chunk.set(localX, y + 1, localZ,
                              (seededHash(floorHash ^ 0x55ULL, worldX, y, worldZ) & 1U) != 0U
                                  ? Block::BrownMushroom : Block::RedMushroom);
                }
            }
        }
    }
}

'''


def find_root():
    for c in (Path.cwd(), Path(__file__).resolve().parent):
        if (c / "src" / "World.cpp").exists():
            return c
    sys.exit(f"{MARK}: nothing changed. src/World.cpp not found - run from the project root.")


def once(t, anchor, label):
    n = t.count(anchor)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {anchor[:80]!r}")


def t_world(t):
    for need in ("Block::RawCopperBlock", "Block::RawIronBlock", "Block::Clay", "Block::BrownMushroom",
                 "Block::DeepslateCopperOre"):
        pass
    a = "// ----- dripstone caves (DRIPSTONE_CAVES) ---"
    once(t, a, "World.cpp (dripstone section)")
    t = t.replace(a, FUNC + a, 1)
    c = "        carveLushCaves(chunk, seed, grid, generatorVersion);\n    }\n"
    once(t, c, "World.cpp (carveLushCaves call)")
    return t.replace(c, c + f"    if (generatorVersion >= WorldSave::CaveDetailsGeneratorVersion) {{   // {MARK}\n"
                     "        carveCaveDetails(chunk, seed, grid);\n    }\n", 1)


def t_save(t):
    versions = [int(x) for x in re.findall(r"GeneratorVersion\s*=\s*(\d+)\s*;", t)]
    m = re.search(r"([ \t]*)static constexpr std::uint32_t GeneratorVersion\s*=\s*(\w+)\s*;", t)
    if not versions or m is None:
        raise ValueError("WorldSave.hpp: the `GeneratorVersion = <latest>;` line was not found")
    new = (f"{m.group(1)}static constexpr std::uint32_t CaveDetailsGeneratorVersion = {max(versions) + 1};   // {MARK}\n"
           f"{m.group(1)}static constexpr std::uint32_t GeneratorVersion = CaveDetailsGeneratorVersion;")
    return t[:m.start()] + new + t[m.end():]


def main():
    root = find_root()
    dry = "--dry-run" in sys.argv
    jobs = [(root / "src" / "World.cpp", t_world), (root / "src" / "WorldSave.hpp", t_save)]
    for p, _ in jobs:
        if not p.exists():
            sys.exit(f"{MARK}: nothing changed. {p.name} not found.")
    texts = [p.read_text(encoding="utf-8") for p, _ in jobs]
    marked = [MARK in x for x in texts]
    if all(marked):
        print(f"{MARK}: already applied.")
        return
    if any(marked):
        sys.exit(f"{MARK}: nothing changed. Partly applied: restore the .before_cave_details backups.")
    chunk_hpp = root / "src" / "Chunk.hpp"
    if chunk_hpp.exists():
        ch = chunk_hpp.read_text(encoding="utf-8")
        missing = [b for b in ("RawCopperBlock", "RawIronBlock", "Clay", "BrownMushroom", "RedMushroom",
                               "DeepslateCopperOre", "DeepslateIronOre", "Granite", "Tuff") if not re.search(r"\b%s\b" % b, ch)]
        if missing:
            sys.exit(f"{MARK}: nothing changed. Chunk.hpp has no block(s): {missing}")
    plan = []
    for (p, fn), old in zip(jobs, texts):
        try:
            plan.append((p, old, fn(old)))
        except ValueError as e:
            sys.exit(f"{MARK}: nothing changed. {e}\nThe file was edited? Send me {p.name}.")
    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} files")
        return
    for p, old, new in plan:
        b = p.with_name(p.name + BACKUP)
        if not b.exists():
            b.write_text(old, encoding="utf-8")
        p.write_text(new, encoding="utf-8")
        print(f"  {p.relative_to(root)}: patched")
    print(f"{MARK}: done. Rebuild: cbuild. Only NEW worlds get these details (new generator version).")


main()
