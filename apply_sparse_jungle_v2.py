#!/usr/bin/env python3
"""apply_sparse_jungle_v2.py  (SPARSE_JUNGLE_V2)  - run AFTER apply_sparse_jungle.py

Brings Sparse Jungle in line with the Minecraft Wiki page (checked Nov 2026):
* ONLY small jungle trees (no giant 2x2 trees), at roughly the rate of a savanna;
* vegetation like a lush plains: short grass, ferns, dandelions and poppies;
* grass / foliage a bit less vibrant (yellower) than the main jungle;
* jungle bushes (a jungle log wrapped in leaves) on the ground, in jungle and sparse jungle;
* vines hanging under the jungle leaves, in jungle and sparse jungle.
Everything is gated by SparseJungleGeneratorVersion (older chunks/worlds are untouched).
Not included (needs new blocks): melon patches.

Usage: python3 apply_sparse_jungle_v2.py [project_root]     Backups: <file>.before_sparse2
Nothing is written unless every edit could be applied.
"""
import re
import sys
from pathlib import Path

TAG = "SPARSE_JUNGLE_V2"
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
SKIP = {"__pycache__", ".git"}
STAGED = {}


def fail(message):
    print("ERROR:", message)
    sys.exit(1)


def find_one(name, must_contain):
    found = []
    for path in ROOT.rglob(name):
        if not path.is_file() or SKIP & set(path.parts) or ".before_" in path.name:
            continue
        if any(p.startswith("build") for p in path.relative_to(ROOT).parts):
            continue
        if must_contain in path.read_text(encoding="utf-8", errors="ignore"):
            found.append(path)
    if not found:
        fail(f"{name} (containing '{must_contain}') not found under {ROOT}")
    if len(found) > 1:
        fail(f"several {name} found:\n  " + "\n  ".join(map(str, found)))
    return found[0]


def sub_once(text, pattern, replacement, label, flags=re.S):
    new, count = re.subn(pattern, replacement, text, count=1, flags=flags)
    if count != 1:
        fail(f"anchor not found for: {label}")
    return new


# ----------------------------------------------------------------- Biome.cpp
cpp = find_one("Biome.cpp", "biomeProfile")
text = cpp.read_text(encoding="utf-8")
if TAG in text:
    print("Biome.cpp: already patched")
else:
    if "SPARSE_JUNGLE" not in text:
        fail("run apply_sparse_jungle.py first")
    text = sub_once(
        text,
        r"(// SPARSE_JUNGLE: Sparse Jungle:[^\n]*\n\s*)\{0\.004f, TreeKind::Giant, 0\.016f, TreeKind::Oak, 2, 1,(\s*Block::JungleLog, Block::JungleLeaves\})",
        lambda m: "// " + TAG + ": Sparse Jungle: only small jungle trees (no giant ones), about the\n"
        "        // density of a savanna\n        "
        "{0.010f, TreeKind::Oak, 0.0f, TreeKind::None, 1, 1," + m.group(2),
        "Sparse Jungle profile row")
    STAGED[cpp] = text
    print("Biome.cpp: patched")

# ----------------------------------------------------------------- World.cpp
world = find_one("World.cpp", "Column sampleColumn(")
text = world.read_text(encoding="utf-8")
if TAG in text:
    print("World.cpp: already patched")
else:
    if "SparseJungleGeneratorVersion" not in text:
        fail("run apply_sparse_jungle.py first")

    # plant density: lush-plains-like (short grass, ferns, dandelions / poppies)
    text = sub_once(
        text,
        r"case BiomeType::Jungle:\s*case BiomeType::SparseJungle:(\s+)return (\{[-0-9.f]+, [-0-9.f]+, [-0-9.f]+, [-0-9.f]+\});",
        lambda m: "case BiomeType::Jungle:" + m.group(1) + "return " + m.group(2) + ";\n"
        "    case BiomeType::SparseJungle: return {0.36f, 0.12f, 0.06f, 0.08f};   // " + TAG,
        "plant density (Jungle + SparseJungle share one case)")

    # tints: a bit less vibrant than the jungle (grass first, foliage second in the file)
    pattern = (r"case BiomeType::Jungle:\s*case BiomeType::SparseJungle:(\s+)return "
               r"(\{[-0-9.f]+, [-0-9.f]+, [-0-9.f]+\});")
    matches = list(re.finditer(pattern, text, re.S))
    if len(matches) == 2:
        values = ["{0.39f, 0.79f, 0.23f}", "{0.30f, 0.80f, 0.12f}"]
        for match, value in reversed(list(zip(matches, values))):
            text = (text[:match.start()] + "case BiomeType::Jungle:" + match.group(1) + "return "
                    + match.group(2) + ";\n    case BiomeType::SparseJungle: return " + value + ";"
                    + text[match.end():])
    else:
        print(f"  note: found {len(matches)} jungle tint switch(es) instead of 2: tints left as they are")

    functions = """
// SPARSE_JUNGLE_V2: jungle bushes (a jungle log wrapped in leaves) and vines under the jungle
// leaves, in jungle and sparse jungle.
constexpr std::uint64_t JungleBushSalt = 245;
constexpr std::uint64_t JungleVineSalt = 246;
constexpr std::uint64_t JungleVineLengthSalt = 247;

bool isJungleLike(BiomeType biome) {
    return biome == BiomeType::Jungle || biome == BiomeType::SparseJungle;
}

void placeJungleBushes(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            if (!isJungleLike(column.biome) || column.top != Block::Grass) continue;
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            if (std::abs(worldX - SpawnX) <= 4 && std::abs(worldZ - SpawnZ) <= 4) continue;
            const float chance = column.biome == BiomeType::SparseJungle ? 0.012f : 0.020f;
            if (coordinateRandom(seed, worldX, worldZ, JungleBushSalt) >= chance) continue;
            const int y = column.height + 1;
            if (y + 2 >= ChunkHeight || chunk.get(localX, y, localZ) != Block::Air) continue;
            chunk.set(localX, y, localZ, Block::JungleLog);
            for (int dz = -2; dz <= 2; ++dz) {
                for (int dx = -2; dx <= 2; ++dx) {
                    const int distance = std::abs(dx) + std::abs(dz);
                    const int x = localX + dx;
                    const int z = localZ + dz;
                    if (x < 0 || x >= ChunkSize || z < 0 || z >= ChunkSize) continue;
                    if (distance <= 2 && !(dx == 0 && dz == 0)
                        && chunk.get(x, y, z) == Block::Air) {
                        chunk.set(x, y, z, Block::Leaves);
                    }
                    if (distance <= 1 && chunk.get(x, y + 1, z) == Block::Air) {
                        chunk.set(x, y + 1, z, Block::Leaves);
                    }
                }
            }
        }
    }
}

void placeJungleVines(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            if (!isJungleLike(column.biome)) continue;
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            const int top = std::min(ChunkHeight - 2, column.height + 40);
            for (int y = column.height + 3; y <= top; ++y) {
                if (chunk.get(localX, y, localZ) != Block::JungleLeaves
                    || chunk.get(localX, y - 1, localZ) != Block::Air) {
                    continue;
                }
                if (coordinateRandom(seed, worldX, worldZ + y * 4099, JungleVineSalt) >= 0.15f) {
                    continue;
                }
                const int length = 1 + static_cast<int>(
                    coordinateRandom(seed, worldX + y * 17, worldZ, JungleVineLengthSalt) * 4.0f);
                for (int step = 0; step < length; ++step) {
                    const int vineY = y - 1 - step;
                    if (vineY <= 0 || chunk.get(localX, vineY, localZ) != Block::Air) break;
                    chunk.set(localX, vineY, localZ, Block::Vine);
                }
            }
        }
    }
}
"""
    text = sub_once(text, r"(Block::Seagrass\);\s*\}\s*\}\s*\}\s*\}\n)",
                    lambda m: m.group(1) + functions, "after placeSeagrass")
    text = sub_once(
        text, r"(placeSeagrass\(chunk, seed, grid\); \}\n    \}\n)",
        lambda m: m.group(1) +
        "    if (generatorVersion >= WorldSave::SparseJungleGeneratorVersion) {   // " + TAG + "\n"
        "        placeJungleBushes(chunk, seed, grid);\n"
        "        placeJungleVines(chunk, seed, grid);\n"
        "    }\n", "decor call")
    STAGED[world] = text
    print("World.cpp: patched")

for path, new_text in STAGED.items():
    backup = path.with_name(path.name + ".before_sparse2")
    if not backup.exists():
        backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.write_text(new_text, encoding="utf-8")
print(f"\n{len(STAGED)} file(s) written. Rebuild and create a NEW world.")
