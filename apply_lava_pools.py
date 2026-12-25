#!/usr/bin/env python3
"""LAVA_POOLS: lava lakes on the floors of deep caves (y <= 14) and the occasional lava "pool" mouth in tunnels.
A pure function of (seed, position), so every chunk agrees. Uses a new generator version, so existing worlds do
not change; new worlds get the pools. Patches World.cpp and WorldSave.hpp.
Run from the project root. Options: --dry-run. Marker LAVA_POOLS, backups <file>.before_lava_pools"""
import re
import sys
from pathlib import Path

MARK = "LAVA_POOLS"
BACKUP = ".before_lava_pools"

FUNC = r'''// ----- lava pools (LAVA_POOLS) -----------------------------------------------
//
// Deep caves get lakes of lava. A slow noise decides where a lake is (and that there is a
// lake at all in this part of the world), a second hash decides its surface level. Every
// cave-air block under the level in a lake column becomes lava; stone is never touched, so
// the lake simply follows the cave floor. Depends only on (seed, position).
namespace LavaPools {
constexpr int MaxLevel = 14;     // highest lava surface
constexpr int MinLevel = 6;      // lowest lava surface
constexpr int SurfaceMargin = 10;
constexpr float Threshold = 0.16f;
}

void carveLavaPools(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    const Perlin3Sampler shapeLarge(fieldSeed(seed, 340));
    const Perlin3Sampler shapeDetail(fieldSeed(seed, 341));
    const Perlin3Sampler regionNoise(fieldSeed(seed, 342));
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const float wx = static_cast<float>(minX + localX);
            const float wz = static_cast<float>(minZ + localZ);
            // Is this "lava country"? (slow field, about 1 part in 3 of the world)
            if (regionNoise.sample(wx / 110.0f, 3.0f, wz / 110.0f) < 0.05f) continue;
            const float shape = shapeLarge.sample(wx / 24.0f, 7.0f, wz / 24.0f) * 0.75f
                + shapeDetail.sample(wx / 9.0f, 11.0f, wz / 9.0f) * 0.25f;
            if (shape < LavaPools::Threshold) continue;
            // Lava level: constant over 48 x 48 blocks, so a lake has one flat surface.
            const std::uint32_t h = seededHash(fieldSeed(seed, 343), floorDiv(minX + localX, 48), 0,
                                               floorDiv(minZ + localZ, 48));
            const int level = LavaPools::MinLevel
                + static_cast<int>(h % static_cast<std::uint32_t>(LavaPools::MaxLevel - LavaPools::MinLevel + 1));
            const int top = std::min(level, grid.at(localX, localZ).height - LavaPools::SurfaceMargin);
            for (int y = CaveFloor + 1; y <= top; ++y) {
                if (chunk.get(localX, y, localZ) == Block::Air) {
                    chunk.set(localX, y, localZ, Block::Lava);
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
    a = "// ----- dripstone caves (DRIPSTONE_CAVES) ---"
    once(t, a, "World.cpp (dripstone section)")
    t = t.replace(a, FUNC + a, 1)
    c = ("        carveAquifers(chunk, seed, grid, generatorVersion);\n    }\n")
    once(t, c, "World.cpp (carveAquifers call)")
    t = t.replace(c, c + f"    if (generatorVersion >= WorldSave::LavaPoolsGeneratorVersion) {{   // {MARK}\n"
                  "        carveLavaPools(chunk, seed, grid);\n    }\n", 1)
    if "Block::Lava" not in t:
        raise ValueError("World.cpp: Block::Lava not found - apply apply_lava.py first")
    return t


def t_save(t):
    if "LavaGeneratorVersion" not in t:
        raise ValueError("WorldSave.hpp: LavaGeneratorVersion not found - apply apply_lava.py first")
    versions = [int(x) for x in re.findall(r"GeneratorVersion\s*=\s*(\d+)\s*;", t)]
    m = re.search(r"([ \t]*)static constexpr std::uint32_t GeneratorVersion\s*=\s*(\w+)\s*;", t)
    if not versions or m is None:
        raise ValueError("WorldSave.hpp: the `GeneratorVersion = <latest>;` line was not found")
    new = (f"{m.group(1)}static constexpr std::uint32_t LavaPoolsGeneratorVersion = {max(versions) + 1};   // {MARK}\n"
           f"{m.group(1)}static constexpr std::uint32_t GeneratorVersion = LavaPoolsGeneratorVersion;")
    return t[:m.start()] + new + t[m.end():]


def main():
    root = find_root()
    dry = "--dry-run" in sys.argv
    jobs = []
    for rel, fn in (("src/World.cpp", t_world), ("src/WorldSave.hpp", t_save)):
        p = root / rel
        if not p.exists():
            sys.exit(f"{MARK}: nothing changed. {rel} not found.")
        jobs.append((p, fn))
    texts = [p.read_text(encoding="utf-8") for p, _ in jobs]
    marked = [MARK in x for x in texts]
    if all(marked):
        print(f"{MARK}: already applied.")
        return
    if any(marked):
        sys.exit(f"{MARK}: nothing changed. Partly applied: restore the .before_lava_pools backups.")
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
    print(f"{MARK}: done. Rebuild: cbuild. Only NEW worlds get lava pools (new generator version).")


main()
