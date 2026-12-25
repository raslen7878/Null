#!/usr/bin/env python3
"""apply_swamp_v2.py  (SWAMP_DECOR / WATER_TINT)  - run AFTER apply_swamp.py

1. Lily pads on swamp ponds and hanging vines under swamp oak leaves.
2. Water colour per biome (swamp green-brown, cold / frozen / lukewarm / warm oceans).
   The water texture is baked with the ocean blue (63,118,228); the new per-column
   water tint MULTIPLIES it, so ordinary ocean and rivers look exactly as before.
   Files: Chunk.hpp (tint storage + mesh job + water face), Chunk.cpp, World.cpp.
3. FIX for a regression of apply_shore_biomes.py: the sea-floor pass decided
   "warm sea -> coral reefs and sea pickles" from the old land biomes
   (Desert/Jungle/Savanna/Badlands). Sea columns are now WarmOcean, so reefs vanished.

Usage: python3 apply_swamp_v2.py [project_root]       Backups: <file>.before_swamp2
"""
import re
import sys
from pathlib import Path

TAG = "SWAMP_DECOR"
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
SKIP = {"__pycache__", ".git"}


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


def backup(path):
    target = path.with_name(path.name + ".before_swamp2")
    if not target.exists():
        target.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")


def sub_once(text, pattern, replacement, label, flags=re.S):
    new, count = re.subn(pattern, replacement, text, count=1, flags=flags)
    if count != 1:
        fail(f"anchor not found for: {label}")
    return new


# =================================================================== Chunk.hpp
hpp = find_one("Chunk.hpp", "static void addWaterFace")
text = hpp.read_text(encoding="utf-8")
if "WATER_TINT" in text:
    print("Chunk.hpp: already patched")
else:
    backup(hpp)
    text = sub_once(
        text, r"(void setTint\(int localX, int localZ, const float\* grass, const float\* foliage\);)",
        r"\1\n    void setWaterTint(int localX, int localZ, const float* water);   // WATER_TINT",
        "Chunk.hpp setTint declaration")
    text = sub_once(
        text, r"(struct MeshJob \{.*?std::array<float, TintCells \* 3> foliageTint\{\};)",
        r"\1\n        std::array<float, TintCells * 3> waterTint{};   // WATER_TINT",
        "MeshJob members")
    text = sub_once(text, r"(job\.foliageTint = foliageTint;)",
                    r"\1\n        job.waterTint = waterTint;   // WATER_TINT", "makeMeshJob")
    text = sub_once(
        text, r"(cornerHeight\(worldX \+ 1, worldZ \+ 1\)\};)",
        r"""\1
                        // WATER_TINT: colour multiplier of this water cell (alpha 1 = multiply).
                        const std::size_t waterAt =
                            static_cast<std::size_t>(tintIndex(localX, localZ));
                        const float waterColor[4] = {job.waterTint[waterAt],
                                                     job.waterTint[waterAt + 1],
                                                     job.waterTint[waterAt + 2], 1.0f};""",
        "water colour in buildMesh")
    text = sub_once(text, r"(addWaterFace\(waterVertices.*?)cornerHeights\);",
                    r"\1cornerHeights, waterColor);", "addWaterFace call")
    text = sub_once(text, r"(static void addWaterFace\([^;]*?const float\* cornerHeights)\);",
                    r"\1, const float* tint);", "addWaterFace declaration")
    text = sub_once(
        text,
        r"(std::array<Block, Size \* Size \* Height> blocks\{\};\s*"
        r"std::array<float, TintCells \* 3> grassTint\{\};\s*"
        r"std::array<float, TintCells \* 3> foliageTint\{\};)",
        r"\1\n    std::array<float, TintCells * 3> waterTint{};   // WATER_TINT", "Chunk members")
    hpp.write_text(text, encoding="utf-8")
    print("Chunk.hpp: patched")

# =================================================================== Chunk.cpp
cpp = find_one("Chunk.cpp", "void Chunk::addWaterFace")
text = cpp.read_text(encoding="utf-8")
if "WATER_TINT" in text:
    print("Chunk.cpp: already patched")
else:
    backup(cpp)
    text = sub_once(
        text, r"(foliageTint\[at \+ 2\] = 0\.24f;)",
        r"\1\n        waterTint[at] = waterTint[at + 1] = waterTint[at + 2] = 1.0f;   // WATER_TINT",
        "Chunk constructor")
    text = sub_once(
        text, r"(\nChunk::~Chunk\(\) \{)",
        "\nvoid Chunk::setWaterTint(int localX, int localZ, const float* water) {   // WATER_TINT\n"
        "    if (localX < -1 || localX > Size || localZ < -1 || localZ > Size) return;\n"
        "    const std::size_t at = static_cast<std::size_t>(tintIndex(localX, localZ));\n"
        "    for (std::size_t i = 0; i < 3; ++i) waterTint[at + i] = water[i];\n"
        "}\n" + r"\1", "setWaterTint definition")
    start = text.index("void Chunk::addWaterFace")
    end = text.index("// SLICED_UPLOAD-BEGIN", start)
    body = text[start:end]
    body, n1 = re.subn(r"(const float\* cornerHeights)\) \{", r"\1, const float* tint) {", body, count=1)
    body, n2 = re.subn(r"1\.0f, 1\.0f, 1\.0f, 0\.0f", "tint[0], tint[1], tint[2], tint[3]", body, count=1)
    if n1 != 1 or n2 != 1:
        fail("anchor not found for: Chunk.cpp addWaterFace")
    text = text[:start] + body + text[end:]
    cpp.write_text(text, encoding="utf-8")
    print("Chunk.cpp: patched")

# =================================================================== World.cpp
world = find_one("World.cpp", "Column sampleColumn(")
text = world.read_text(encoding="utf-8")
if TAG in text:
    print("World.cpp: already patched")
else:
    if "SWAMP_BIOME" not in text:
        fail("World.cpp is missing SWAMP_BIOME: run apply_swamp.py first")
    backup(world)

    # 3. coral-reef regression -----------------------------------------------
    text = sub_once(
        text,
        r"(bool isWarmSea\(BiomeType biome\) \{\s*return biome == BiomeType::Desert \|\| biome == BiomeType::Jungle\s*"
        r"\|\| biome == BiomeType::Savanna \|\| biome == BiomeType::Badlands)(;)",
        r"\1\n        || biome == BiomeType::WarmOcean\2   // " + TAG, "isWarmSea")

    # 2. water tint per biome -----------------------------------------------------
    water_function = """// WATER_TINT: multiplies the baked ocean blue (63, 118, 228) of the water texture, so the
// ordinary ocean and river look as before. Targets: vanilla water colours.
Rgb biomeWaterTint(BiomeType biome) {
    switch (biome) {
    case BiomeType::Swamp: return {1.54f, 1.04f, 0.44f};              // #617B64
    case BiomeType::ColdOcean:
    case BiomeType::DeepColdOcean: return {0.97f, 0.74f, 0.94f};       // #3D57D6
    case BiomeType::FrozenOcean:
    case BiomeType::DeepFrozenOcean:
    case BiomeType::FrozenRiver: return {0.90f, 0.47f, 0.88f};         // #3938C9
    case BiomeType::LukewarmOcean:
    case BiomeType::DeepLukewarmOcean: return {1.10f, 1.47f, 1.06f};   // #45ADF2
    case BiomeType::WarmOcean: return {1.06f, 1.80f, 1.04f};           // #43D5EE
    default: return {1.0f, 1.0f, 1.0f};
    }
}

"""
    text = sub_once(text, r"(// These multiply the grey grass / leaf textures\.\n)",
                    lambda m: water_function + m.group(1), "biomeWaterTint")
    text = sub_once(
        text, r"(float foliage\[3\] = \{0\.0f, 0\.0f, 0\.0f\};\s*int samples = 0;)",
        r"\1\n            float water[3] = {0.0f, 0.0f, 0.0f};   // WATER_TINT", "water accumulator")
    text = sub_once(
        text, r"(foliage\[0\] \+= f\.r; foliage\[1\] \+= f\.g; foliage\[2\] \+= f\.b;)",
        r"\1\n                    const Rgb w = biomeWaterTint(biome);\n"
        r"                    water[0] += w.r; water[1] += w.g; water[2] += w.b;",
        "water sum")
    text = sub_once(text, r"(foliage\[i\] \*= inverse;)", r"\1\n                water[i] *= inverse;",
                    "water average")
    text = sub_once(text, r"(chunk\.setTint\(localX, localZ, grass, foliage\);)",
                    r"\1\n            chunk.setWaterTint(localX, localZ, water);", "setWaterTint call")

    # 1. lily pads and vines ----------------------------------------------------
    decor = """
// SWAMP_DECOR: lily pads replace the top water cell of swamp ponds (like Minecraft they
// grow in clusters), and vines hang under the leaves of swamp trees.
constexpr std::uint64_t SwampLilySalt = 242;
constexpr std::uint64_t SwampVineSalt = 243;
constexpr std::uint64_t SwampVineLengthSalt = 244;

void placeSwampLilyPads(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    if (SeaY < 1 || SeaY + 1 >= ChunkHeight) return;
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            if (grid.at(localX, localZ).biome != BiomeType::Swamp) continue;
            if (chunk.get(localX, SeaY, localZ) != Block::Water
                || chunk.get(localX, SeaY + 1, localZ) != Block::Air) {
                continue;
            }
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            const float patch = smoothStep(-0.10f, 0.40f, perlin2(
                fieldSeed(seed, SwampLilySalt), worldX / 9.0f, worldZ / 9.0f));
            if (coordinateRandom(seed, worldX, worldZ, SwampLilySalt) < 0.04f + 0.32f * patch) {
                chunk.set(localX, SeaY, localZ, Block::LilyPad);
            }
        }
    }
}

void placeSwampVines(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            if (column.biome != BiomeType::Swamp) continue;
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            const int top = std::min(ChunkHeight - 2, column.height + 24);
            for (int y = column.height + 2; y <= top; ++y) {
                if (chunk.get(localX, y, localZ) != Block::Leaves
                    || chunk.get(localX, y - 1, localZ) != Block::Air) {
                    continue;
                }
                if (coordinateRandom(seed, worldX, worldZ + y * 4099, SwampVineSalt) >= 0.20f) {
                    continue;
                }
                const int length = 1 + static_cast<int>(
                    coordinateRandom(seed, worldX + y * 17, worldZ, SwampVineLengthSalt) * 3.0f);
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
    text = sub_once(
        text, r"(Block::Seagrass\);\s*\}\s*\}\s*\}\s*\}\n)",
        lambda m: m.group(1) + decor, "after placeSeagrass")
    text = sub_once(
        text, r"(placeSeagrass\(chunk, seed, grid\); \}\n    \}\n)",
        lambda m: m.group(1) +
        "    if (generatorVersion >= WorldSave::SwampGeneratorVersion) {   // " + TAG + "\n"
        "        placeSwampLilyPads(chunk, seed, grid);\n"
        "        placeSwampVines(chunk, seed, grid);\n"
        "    }\n", "decor call")
    world.write_text(text, encoding="utf-8")
    print("World.cpp: patched")

print("\nDone. Rebuild and create a NEW world.")
