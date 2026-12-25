#!/usr/bin/env python3
"""GEODES: amethyst geodes deep in the rock, with 8 new blocks (generator version +1).

Run it after apply_caves_v7.py (it only needs the dripstone version, 15, and the classic-cave
helpers). For NEW worlds only; saved worlds keep what they have. It touches several files:

  * src/Chunk.hpp         8 new blocks appended at the end of the Block enum (saved worlds keep
                          their ids): AmethystBlock, BuddingAmethyst, Calcite, SmoothBasalt and
                          four crystal buds (small, medium, large, cluster) that are drawn like
                          plants (isAmethystBud, part of isPlantBlock); 8 new TextureTile entries.
  * src/Chunk.cpp         textureForBlock() maps the new blocks to their tiles.
  * src/SoundManager.cpp  the four solid blocks use the stone sounds.
  * generate_atlas.py     8 tiles appended after the dripstone ones (the textures
                          amethyst_block.png, budding_amethyst.png, calcite.png, smooth_basalt.png,
                          small_amethyst_bud.png, medium_amethyst_bud.png, large_amethyst_bud.png and
                          amethyst_cluster.png must exist somewhere under its source folder); the
                          atlas gets one more row when it no longer has room.
  * TextureAtlasLayout.hpp  BlockRows raised to match the atlas.
  * src/World.cpp         the geode generator (see its comment) and its call in generateChunkData.
  * src/WorldSave.hpp/.cpp  GeodeGeneratorVersion becomes the current version; every declared
                          version stays accepted.

AFTER applying: run generate_atlas.py again (the atlas image changes), then rebuild.

Usage: python3 tools/apply_geodes.py   (project root)
Idempotent. Makes <file>.before_geodes first, restores every file if a check fails.
"""
import math
import re
import shutil
import sys
from pathlib import Path

SUFFIX = ".before_geodes"
MARK = "GEODES"
SKIP_DIRS = {"build", ".git", "node_modules", "__pycache__", "cmake-build-debug", "cmake-build-release"}

CPP_BLOCK = r'''// ----- geodes (GEODES) ----------------------------------------------------------
//
// Amethyst geodes: a hollow ball of crystal inside the rock, wrapped in layers. Written
// from what the geode feature of Minecraft does (the idea, not its code):
//  * a geode is a handful (3 to 4) of "points" a few blocks apart; for every block we add
//    up 1 / sqrt(distance^2 + offset) over the points, plus a little slow noise, and read
//    the sum as a depth: the higher it is, the nearer to the middle. Thresholds on that
//    sum give the layers, from the middle outwards: air, amethyst, calcite, smooth basalt;
//  * a few of the amethyst blocks are "budding" blocks, and crystal buds grow in the air
//    next to some of them;
//  * most geodes have a crack: a second group of 3 points whose own sum, where it is high
//    enough inside the shell, turns the layers into air, so the cave inside is open;
//  * a geode is rare (about one in 24 chunks), lies deep in solid rock and is skipped
//    when its points would be too close to the surface.
// A geode crosses chunk borders, so nothing here depends on the order of anything: the
// geode only comes from (seed, source chunk), every block is a function of its position
// (random choices are hashes of the position), and every chunk builds the part of every
// geode that lies inside it. Buds only grow on top of a budding block (there are no
// facing directions for blocks in this game).
namespace Geode {
constexpr int SourceRadius = 1;              // chunks: a geode reaches at most 16 blocks
constexpr float Rarity = 1.0f / 24.0f;       // per source chunk
constexpr int LowestY = CaveFloor + 6;
constexpr int HighestY = Depth + SeaLevel - 33;
constexpr int SurfaceMargin = 12;            // points stay this far under the ground
constexpr int Reach = 13;                    // blocks beyond the outer points that can change
constexpr float Filling = 1.7f;              // layer sizes: smaller = bigger layer
constexpr float InnerLayer = 2.2f;
constexpr float MiddleLayer = 3.2f;
constexpr float OuterLayer = 4.2f;
constexpr float BaseCrack = 2.0f;
constexpr float CrackChance = 0.95f;
constexpr float CrackPointOffset = 2.0f;
constexpr float NoiseScale = 0.05f;
constexpr float BuddingChance = 0.083f;      // of the amethyst layer
constexpr float BudChance = 0.6f;            // of the budding blocks that have air above
}

struct GeodeShape {
    int count = 0;
    std::array<int, 4> px{}, py{}, pz{}, offset{};
    bool crack = false;
    std::array<int, 3> cx{}, cy{}, cz{};
    double innerAir = 0.0, innermost = 0.0, innerCrust = 0.0, outerCrust = 0.0, crackSize = 0.0;
    int minX = 0, maxX = 0, minY = 0, maxY = 0, minZ = 0, maxZ = 0;
};

enum class GeodeCell { Outside, Air, Amethyst, Budding, Calcite, Basalt };

namespace geode_detail {
// Where a geode starts; false when this source chunk has none or the spot is bad.
bool makeGeode(std::uint64_t seed, int sourceX, int sourceZ, std::uint32_t generatorVersion,
               GeodeShape& shape) {
    CaveRandom random(fieldSeed(seed, 195), sourceX, sourceZ);
    if (random.unit() >= Geode::Rarity) return false;
    const int originX = sourceX * ChunkSize + random.below(ChunkSize);
    const int originZ = sourceZ * ChunkSize + random.below(ChunkSize);
    const int originY = Geode::LowestY + random.below(Geode::HighestY - Geode::LowestY + 1);
    shape.count = 3 + random.below(2);
    for (int i = 0; i < shape.count; ++i) {
        const std::size_t at = static_cast<std::size_t>(i);
        shape.px[at] = originX + 4 + random.below(3);
        shape.py[at] = originY + 4 + random.below(3);
        shape.pz[at] = originZ + 4 + random.below(3);
        shape.offset[at] = 1 + random.below(2);
    }
    const double adjustment = static_cast<double>(shape.count) / 6.0;
    shape.innerAir = 1.0 / std::sqrt(static_cast<double>(Geode::Filling));
    shape.innermost = 1.0 / std::sqrt(static_cast<double>(Geode::InnerLayer) + adjustment);
    shape.innerCrust = 1.0 / std::sqrt(static_cast<double>(Geode::MiddleLayer) + adjustment);
    shape.outerCrust = 1.0 / std::sqrt(static_cast<double>(Geode::OuterLayer) + adjustment);
    shape.crackSize = 1.0 / std::sqrt(static_cast<double>(Geode::BaseCrack)
        + static_cast<double>(random.unit()) / 2.0 + (shape.count > 3 ? adjustment : 0.0));
    shape.crack = random.unit() < Geode::CrackChance;
    const int crackCorner = random.below(4);
    const int crackOffset = shape.count * 2 + 1;
    const int crackX = (crackCorner == 0 || crackCorner == 2) ? crackOffset : 0;
    const int crackZ = (crackCorner == 1 || crackCorner == 2) ? crackOffset : 0;
    for (int i = 0; i < 3; ++i) {
        const std::size_t at = static_cast<std::size_t>(i);
        shape.cx[at] = originX + crackX;
        shape.cz[at] = originZ + crackZ;
        shape.cy[at] = originY + (i == 0 ? 7 : i == 1 ? 5 : 1);
    }

    // The ground must stay far above every point, and the points must be in rock.
    for (int i = 0; i < shape.count; ++i) {
        const std::size_t at = static_cast<std::size_t>(i);
        const Column column = sampleColumn(seed, shape.px[at], shape.pz[at], generatorVersion);
        if (shape.py[at] + Geode::SurfaceMargin > column.height) return false;
        if (shape.py[at] < CaveFloor + 4) return false;
    }
    shape.minX = shape.maxX = shape.px[0];
    shape.minY = shape.maxY = shape.py[0];
    shape.minZ = shape.maxZ = shape.pz[0];
    for (int i = 1; i < shape.count; ++i) {
        const std::size_t at = static_cast<std::size_t>(i);
        shape.minX = std::min(shape.minX, shape.px[at]); shape.maxX = std::max(shape.maxX, shape.px[at]);
        shape.minY = std::min(shape.minY, shape.py[at]); shape.maxY = std::max(shape.maxY, shape.py[at]);
        shape.minZ = std::min(shape.minZ, shape.pz[at]); shape.maxZ = std::max(shape.maxZ, shape.pz[at]);
    }
    shape.minX -= Geode::Reach; shape.maxX += Geode::Reach;
    shape.minY -= Geode::Reach; shape.maxY += Geode::Reach;
    shape.minZ -= Geode::Reach; shape.maxZ += Geode::Reach;
    return true;
}

float hash01(std::uint64_t salt, int x, int y, int z) {
    return static_cast<float>(seededHash(salt, x, y, z) & 0xffffffU) / 16777216.0f;
}

// What lies at one position of a geode. Only a function of the position.
GeodeCell classify(const GeodeShape& shape, const Perlin3Sampler& noise, std::uint64_t salt,
                   int x, int y, int z) {
    const double slow = static_cast<double>(noise.sample(static_cast<float>(x) / 16.0f,
                                                         static_cast<float>(y) / 16.0f,
                                                         static_cast<float>(z) / 16.0f))
        * static_cast<double>(Geode::NoiseScale);
    double shell = 0.0;
    for (int i = 0; i < shape.count; ++i) {
        const std::size_t at = static_cast<std::size_t>(i);
        const double dx = static_cast<double>(x - shape.px[at]);
        const double dy = static_cast<double>(y - shape.py[at]);
        const double dz = static_cast<double>(z - shape.pz[at]);
        shell += 1.0 / std::sqrt(dx * dx + dy * dy + dz * dz + static_cast<double>(shape.offset[at])) + slow;
    }
    if (shell < shape.outerCrust) return GeodeCell::Outside;
    if (shape.crack && shell < shape.innerAir) {
        double crackSum = 0.0;
        for (int i = 0; i < 3; ++i) {
            const std::size_t at = static_cast<std::size_t>(i);
            const double dx = static_cast<double>(x - shape.cx[at]);
            const double dy = static_cast<double>(y - shape.cy[at]);
            const double dz = static_cast<double>(z - shape.cz[at]);
            crackSum += 1.0 / std::sqrt(dx * dx + dy * dy + dz * dz
                                        + static_cast<double>(Geode::CrackPointOffset)) + slow;
        }
        if (crackSum >= shape.crackSize) return GeodeCell::Air;
    }
    if (shell >= shape.innerAir) return GeodeCell::Air;
    if (shell >= shape.innermost) {
        return hash01(salt, x, y, z) < Geode::BuddingChance ? GeodeCell::Budding : GeodeCell::Amethyst;
    }
    if (shell >= shape.innerCrust) return GeodeCell::Calcite;
    return GeodeCell::Basalt;
}

Block budFor(std::uint64_t salt, int x, int y, int z) {
    const std::uint32_t pick = seededHash(salt + 1, x, y, z) % 4U;
    return pick == 0 ? Block::SmallAmethystBud : pick == 1 ? Block::MediumAmethystBud
         : pick == 2 ? Block::LargeAmethystBud : Block::AmethystCluster;
}
}  // namespace geode_detail

void carveGeodes(Chunk& chunk, std::uint64_t seed, const ColumnGrid& /*grid*/,
                 std::uint32_t generatorVersion) {
    using namespace geode_detail;
    const std::uint64_t salt = fieldSeed(seed, 196);
    const Perlin3Sampler noise(fieldSeed(seed, 197));
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    for (int sourceZ = chunk.z - Geode::SourceRadius; sourceZ <= chunk.z + Geode::SourceRadius; ++sourceZ) {
        for (int sourceX = chunk.x - Geode::SourceRadius; sourceX <= chunk.x + Geode::SourceRadius; ++sourceX) {
            GeodeShape shape;
            if (!makeGeode(seed, sourceX, sourceZ, generatorVersion, shape)) continue;
            const int fromX = std::max(minX, shape.minX);
            const int toX = std::min(minX + ChunkSize - 1, shape.maxX);
            const int fromZ = std::max(minZ, shape.minZ);
            const int toZ = std::min(minZ + ChunkSize - 1, shape.maxZ);
            if (fromX > toX || fromZ > toZ) continue;
            const int fromY = std::max(CaveFloor + 1, shape.minY);
            const int toY = std::min(ChunkHeight - 2, shape.maxY);
            for (int z = fromZ; z <= toZ; ++z) {
                for (int y = fromY; y <= toY; ++y) {
                    for (int x = fromX; x <= toX; ++x) {
                        const int localX = x - minX;
                        const int localZ = z - minZ;
                        const GeodeCell cell = classify(shape, noise, salt, x, y, z);
                        switch (cell) {
                        case GeodeCell::Outside: break;
                        case GeodeCell::Air: {
                            // A bud stands on a budding block when it has air above it.
                            const bool grows = classify(shape, noise, salt, x, y - 1, z) == GeodeCell::Budding
                                && hash01(salt + 2, x, y - 1, z) < Geode::BudChance;
                            chunk.set(localX, y, localZ, grows ? budFor(salt, x, y, z) : Block::Air);
                            break;
                        }
                        case GeodeCell::Amethyst: chunk.set(localX, y, localZ, Block::AmethystBlock); break;
                        case GeodeCell::Budding: chunk.set(localX, y, localZ, Block::BuddingAmethyst); break;
                        case GeodeCell::Calcite: chunk.set(localX, y, localZ, Block::Calcite); break;
                        case GeodeCell::Basalt: chunk.set(localX, y, localZ, Block::SmoothBasalt); break;
                        }
                    }
                }
            }
        }
    }
}
'''

ENUM_OLD = "    PointedDripstoneDownTip, PointedDripstoneDownFrustum    // stalactites\n};"
ENUM_NEW = ("    PointedDripstoneDownTip, PointedDripstoneDownFrustum,   // stalactites\n"
            "    // GEODES: appended last so saved worlds keep their block ids. The four buds are\n"
            "    // drawn like plants (see isAmethystBud / isPlantBlock).\n"
            "    AmethystBlock, BuddingAmethyst, Calcite, SmoothBasalt,\n"
            "    SmallAmethystBud, MediumAmethystBud, LargeAmethystBud, AmethystCluster\n};")
TILE_OLD = "    PointedDripstoneDownTip, PointedDripstoneDownFrustum\n};"
TILE_NEW = ("    PointedDripstoneDownTip, PointedDripstoneDownFrustum,\n"
            "    // GEODES (same order as the tiles appended in generate_atlas.py)\n"
            "    AmethystBlock, BuddingAmethyst, Calcite, SmoothBasalt,\n"
            "    SmallAmethystBud, MediumAmethystBud, LargeAmethystBud, AmethystCluster\n};")
POINTED_OLD = ("inline bool isPointedDripstone(Block block) {\n"
               "    return block >= Block::PointedDripstoneUpTip\n"
               "        && block <= Block::PointedDripstoneDownFrustum;\n}\n")
POINTED_NEW = POINTED_OLD + ("\n// GEODES: crystal buds (small, medium, large, cluster).\n"
                             "inline bool isAmethystBud(Block block) {\n"
                             "    return block >= Block::SmallAmethystBud && block <= Block::AmethystCluster;\n}\n")
PLANT_OLD = "        || isPointedDripstone(block);   // DRIPSTONE"
PLANT_NEW = ("        || isPointedDripstone(block)   // DRIPSTONE\n"
             "        || isAmethystBud(block);   // GEODES")

CHUNK_CPP_OLD = "    if (block == Block::DripstoneBlock) return TextureTile::DripstoneBlock;\n"
CHUNK_CPP_NEW = CHUNK_CPP_OLD + (
    "    // GEODES\n"
    "    if (block == Block::AmethystBlock) return TextureTile::AmethystBlock;\n"
    "    if (block == Block::BuddingAmethyst) return TextureTile::BuddingAmethyst;\n"
    "    if (block == Block::Calcite) return TextureTile::Calcite;\n"
    "    if (block == Block::SmoothBasalt) return TextureTile::SmoothBasalt;\n"
    "    if (block == Block::SmallAmethystBud) return TextureTile::SmallAmethystBud;\n"
    "    if (block == Block::MediumAmethystBud) return TextureTile::MediumAmethystBud;\n"
    "    if (block == Block::LargeAmethystBud) return TextureTile::LargeAmethystBud;\n"
    "    if (block == Block::AmethystCluster) return TextureTile::AmethystCluster;\n")

SOUND_OLD = "    case Block::DripstoneBlock:   // DRIPSTONE\n"
SOUND_NEW = SOUND_OLD + ("    case Block::AmethystBlock:   // GEODES\n"
                         "    case Block::BuddingAmethyst:\n"
                         "    case Block::Calcite:\n"
                         "    case Block::SmoothBasalt:\n")

ATLAS_OLD = '    ("blocks/pointed_dripstone_down_frustum.png", "Pointed dripstone down frustum"),\n)'
ATLAS_NEW = ('    ("blocks/pointed_dripstone_down_frustum.png", "Pointed dripstone down frustum"),\n'
             '    # GEODES (same order as the tiles appended in Chunk.hpp)\n'
             '    ("blocks/amethyst_block.png", "Amethyst block"),\n'
             '    ("blocks/budding_amethyst.png", "Budding amethyst"),\n'
             '    ("blocks/calcite.png", "Calcite"),\n'
             '    ("blocks/smooth_basalt.png", "Smooth basalt"),\n'
             '    ("blocks/small_amethyst_bud.png", "Small amethyst bud"),\n'
             '    ("blocks/medium_amethyst_bud.png", "Medium amethyst bud"),\n'
             '    ("blocks/large_amethyst_bud.png", "Large amethyst bud"),\n'
             '    ("blocks/amethyst_cluster.png", "Amethyst cluster"),\n)')

GATE_OLD = "    if (generatorVersion >= WorldSave::PlantGeneratorVersion) {\n"
GATE_NEW = ("    if (generatorVersion >= WorldSave::GeodeGeneratorVersion) {   // GEODES\n"
            "        carveGeodes(chunk, seed, grid, generatorVersion);\n"
            "    }\n" + GATE_OLD)

NEW_TILES = 8


def fail(message, files=()):
    for path in files:
        backup = Path(str(path) + SUFFIX)
        if backup.exists():
            shutil.copy2(backup, path)
    print("ERROR:", message)
    return 1


def find_files(name, preferred=("src", ".")):
    for folder in preferred:
        candidate = Path(folder) / name
        if candidate.is_file():
            return [candidate]
    found = [p for p in sorted(Path(".").rglob(name))
             if not (set(p.parts) & SKIP_DIRS) and ".before_" not in p.name]
    return found


def patch_header(text):
    match = re.search(r"^([ \t]*)static constexpr std::uint32_t GeneratorVersion = (\w+);[^\n]*\n", text, re.M)
    if not match:
        return None, "GeneratorVersion line not found in WorldSave.hpp"
    if "DripstoneGeneratorVersion" not in text:
        return None, "DripstoneGeneratorVersion is missing from WorldSave.hpp"
    number = re.search(r"static constexpr std::uint32_t %s = (\d+);" % match.group(2), text)
    if not number:
        return None, "the value of %s was not found (expected a plain number)" % match.group(2)
    indent = match.group(1)
    new_lines = ("%sstatic constexpr std::uint32_t GeodeGeneratorVersion = %d;   // GEODES\n"
                 "%sstatic constexpr std::uint32_t GeneratorVersion = GeodeGeneratorVersion;\n"
                 % (indent, int(number.group(1)) + 1, indent))
    return text[:match.start()] + new_lines + text[match.end():], None


def patch_save(text, header_text):
    anchor = "&& generator != GeneratorVersion)"
    if text.count(anchor) != 1:
        return None, "version list anchor not found exactly once in WorldSave.cpp"
    declared = re.findall(r"static constexpr std::uint32_t (\w+GeneratorVersion) =", header_text)
    missing = [n for n in declared if n != "GeodeGeneratorVersion"
               and ("generator != WorldSave::%s" % n) not in text]
    position = text.index(anchor)
    line_start = text.rfind("\n", 0, position) + 1
    indent = text[line_start:position]
    added = "".join("%s&& generator != WorldSave::%s\n" % (indent, n) for n in missing)
    return text[:line_start] + added + text[line_start:], missing


def patch_world(text):
    for needed in ("struct CaveRandom", "class Perlin3Sampler", "Column sampleColumn(",
                   "void carveDripstoneCaves("):
        if needed not in text:
            return None, "%s not found in World.cpp" % needed
    if text.count(GATE_OLD) != 1:
        return None, "the PlantGeneratorVersion gate was not found exactly once in generateChunkData"
    marker = "World::World(std::filesystem::path saveDirectory"
    if text.count(marker) != 1:
        return None, "World::World constructor not found exactly once"
    head = text[:text.index(marker)].rstrip()
    if not head.endswith("}"):
        return None, "the anonymous namespace does not end right before World::World"
    cut = len(head) - 1
    text = text[:cut] + CPP_BLOCK.rstrip("\n") + "\n\n" + text[cut:]
    return text.replace(GATE_OLD, GATE_NEW, 1), None


def replace_once(text, old, new, what):
    if text.count(old) != 1:
        return None, "%s: anchor not found exactly once" % what
    return text.replace(old, new, 1), None


def patch_chunk_hpp(text):
    for old, new, what in ((ENUM_OLD, ENUM_NEW, "Block enum"), (TILE_OLD, TILE_NEW, "TextureTile enum"),
                           (POINTED_OLD, POINTED_NEW, "isPointedDripstone"), (PLANT_OLD, PLANT_NEW, "isPlantBlock")):
        text, error = replace_once(text, old, new, "Chunk.hpp " + what)
        if error:
            return None, error
    return text, None


def tile_count(atlas_text):
    start = atlas_text.index("BLOCK_TILES = (")
    end = atlas_text.index("\n)", start)
    return len(re.findall(r'^\s+\("[^"]+", "[^"]*"\),\s*$', atlas_text[start:end + 2], re.M))


def patch_atlas(text):
    text, error = replace_once(text, ATLAS_OLD, ATLAS_NEW, "generate_atlas.py tiles")
    if error:
        return None, None, error
    columns = re.search(r"^BLOCK_COLUMNS = (\d+)$", text, re.M)
    rows = re.search(r"^BLOCK_ROWS = (\d+)$", text, re.M)
    if not columns or not rows:
        return None, None, "BLOCK_COLUMNS / BLOCK_ROWS not found in generate_atlas.py"
    needed = math.ceil(tile_count(text) / int(columns.group(1)))
    if needed > int(rows.group(1)):
        text = text[:rows.start()] + "BLOCK_ROWS = %d" % needed + text[rows.end():]
    return text, needed, None


def patch_layout(text, needed):
    match = re.search(r"(BlockRows\s*=\s*)(\d+)", text)
    if not match:
        return None, "BlockRows not found in TextureAtlasLayout.hpp"
    if int(match.group(2)) >= needed:
        return text, None
    return text[:match.start(2)] + str(needed) + text[match.end(2):], None


def main():
    world_files = [Path("src/World.cpp"), Path("src/WorldSave.hpp"), Path("src/WorldSave.cpp")]
    for path in world_files:
        if not path.exists():
            return fail("%s not found: run from the project root" % path)
    world, header, save = (p.read_text() for p in world_files)
    if MARK in world and MARK in header:
        print("Already applied, nothing to do.")
        return 0
    if CPP_BLOCK.count("{") != CPP_BLOCK.count("}"):
        return fail("internal error: unbalanced braces in the new C++ block")

    located = {}
    for name in ("Chunk.hpp", "Chunk.cpp", "SoundManager.cpp", "TextureAtlasLayout.hpp"):
        found = find_files(name)
        if len(found) != 1:
            return fail("%s: %s" % (name, "not found" if not found
                                    else "several copies: " + ", ".join(map(str, found))))
        located[name] = found[0]
    atlas_files = [p for p in find_files("generate_atlas.py", ("tools", ".", "assets", "assets/textures"))
                   if ATLAS_OLD in p.read_text()]
    if not atlas_files:
        return fail("generate_atlas.py with the dripstone tiles was not found")

    new_header, error = patch_header(header)
    if error:
        return fail(error)
    new_save, missing = patch_save(save, new_header)
    if new_save is None:
        return fail(missing)
    new_world, error = patch_world(world)
    if error:
        return fail(error)
    new_chunk_hpp, error = patch_chunk_hpp(located["Chunk.hpp"].read_text())
    if error:
        return fail(error)
    new_chunk_cpp, error = replace_once(located["Chunk.cpp"].read_text(), CHUNK_CPP_OLD, CHUNK_CPP_NEW,
                                        "Chunk.cpp textureForBlock")
    if error:
        return fail(error)
    new_sound, error = replace_once(located["SoundManager.cpp"].read_text(), SOUND_OLD, SOUND_NEW,
                                    "SoundManager.cpp")
    if error:
        return fail(error)
    changes = [(world_files[0], new_world), (world_files[1], new_header), (world_files[2], new_save),
               (located["Chunk.hpp"], new_chunk_hpp), (located["Chunk.cpp"], new_chunk_cpp),
               (located["SoundManager.cpp"], new_sound)]
    needed_rows = 0
    for atlas in atlas_files:
        new_atlas, needed, error = patch_atlas(atlas.read_text())
        if error:
            return fail(error)
        needed_rows = max(needed_rows, needed)
        changes.append((atlas, new_atlas))
    new_layout, error = patch_layout(located["TextureAtlasLayout.hpp"].read_text(), needed_rows)
    if error:
        return fail(error)
    changes.append((located["TextureAtlasLayout.hpp"], new_layout))

    for path, _ in changes:
        backup = Path(str(path) + SUFFIX)
        if not backup.exists():
            shutil.copy2(path, backup)
            print("Backup:", backup)
    for path, text in changes:
        path.write_text(text)

    checks = [("carveGeodes(chunk, seed, grid, generatorVersion);", world_files[0]),
              ("void carveGeodes(", world_files[0]),
              ("GeodeGeneratorVersion", world_files[1]),
              ("isAmethystBud(block);", located["Chunk.hpp"]),
              ("TextureTile::AmethystCluster", located["Chunk.cpp"]),
              ("Block::SmoothBasalt", located["SoundManager.cpp"]),
              ("amethyst_cluster.png", atlas_files[0])]
    if not all(token in path.read_text() for token, path in checks):
        return fail("verification failed, backups restored", [p for p, _ in changes])
    print("Geodes applied.")
    if missing:
        print("WorldSave.cpp now also accepts:", ", ".join(missing))
    print("Atlas rows needed: %d (generate_atlas.py and TextureAtlasLayout.hpp are consistent)." % needed_rows)
    print("NEXT: run generate_atlas.py again (needs amethyst_block.png, budding_amethyst.png, calcite.png,")
    print("      smooth_basalt.png and the four bud textures under its source folder), then rebuild.")
    print("New worlds get geodes; saved worlds keep what they have.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
