#!/usr/bin/env python3
"""SEA_FLOOR: kelp forests, clay, sea pickles and warm-sea coral reefs, plus a simple block-light
system so sea pickles glow (also at night).

New blocks (appended after the geode blocks, so saved worlds keep their block ids):
  Clay, 5 coral blocks (solid), Kelp + KelpPlant, SeaPickle, 5 corals, 5 coral fans.
  The last 13 are plants that stand in water cells (they count as water, like seagrass).
Generation (new worlds only; generator version 24):
  kelp in cool seas at least 4 deep, clay in shallow beds, coral reefs and sea pickles in warm seas
  (Desert, Jungle, Savanna and Badlands climates).
Light: every block-light source (sea pickle) lights its surroundings up to 4 blocks away.

Run from the project root. Backups: <file>.before_sea_floor
Afterwards put the textures anywhere under assets/textures (the generator finds files by name)
and run: python3 assets/textures/generate_atlas.py
Textures: blocks: clay, {tube,brain,bubble,fire,horn}_coral_block
          plants: kelp, kelp_plant, sea_pickle (use the ITEM icon), {tube,brain,bubble,fire,horn}_coral,
                  {tube,brain,bubble,fire,horn}_coral_fan
"""
import os, re, shutil, sys

MARK = "SEA_FLOOR"
CORALS = ("Tube", "Brain", "Bubble", "Fire", "Horn")
BLOCK_NAMES = (["Clay"] + [c + "CoralBlock" for c in CORALS] + ["Kelp", "KelpPlant", "SeaPickle"]
               + [c + "Coral" for c in CORALS] + [c + "CoralFan" for c in CORALS])

def load(p): return open(p, encoding="utf-8").read()
def save(p, t):
    if not os.path.exists(p + ".before_sea_floor"):
        shutil.copyfile(p, p + ".before_sea_floor")
    open(p, "w", encoding="utf-8").write(t)
def sub(text, old, new, what):
    assert text.count(old) == 1, "anchor missing or not unique: %s" % what
    return text.replace(old, new, 1)
def exists(*paths):
    for p in paths:
        if not os.path.exists(p):
            print("ERROR: missing", p, "(run from the project root)")
            sys.exit(1)

exists("src/Chunk.hpp", "src/Chunk.cpp", "src/World.cpp", "src/Inventory.cpp", "src/Tools.cpp",
       "src/DroppedItems.hpp", "src/DroppedItems.cpp", "src/WorldSave.hpp", "src/WorldSave.cpp",
       "src/TextureAtlasLayout.hpp", "src/main.cpp", "assets/textures/generate_atlas.py")

# ============================================================ Chunk.hpp
path = "src/Chunk.hpp"
t = load(path)
if MARK not in t:
    t = sub(t,
        "    // GEODES: appended last so saved worlds keep their block ids. The four buds are\n"
        "    // drawn like plants (see isAmethystBud / isPlantBlock).\n"
        "    AmethystBlock, BuddingAmethyst, Calcite, SmoothBasalt,\n"
        "    SmallAmethystBud, MediumAmethystBud, LargeAmethystBud, AmethystCluster\n};",
        "    // GEODES: appended last so saved worlds keep their block ids. The four buds are\n"
        "    // drawn like plants (see isAmethystBud / isPlantBlock).\n"
        "    AmethystBlock, BuddingAmethyst, Calcite, SmoothBasalt,\n"
        "    SmallAmethystBud, MediumAmethystBud, LargeAmethystBud, AmethystCluster,\n"
        "    // SEA_FLOOR: appended last so saved worlds keep their block ids. Kelp .. HornCoralFan\n"
        "    // are plants standing in water cells (see isSeaFloorPlant).\n"
        "    Clay,\n"
        "    TubeCoralBlock, BrainCoralBlock, BubbleCoralBlock, FireCoralBlock, HornCoralBlock,\n"
        "    Kelp, KelpPlant, SeaPickle,\n"
        "    TubeCoral, BrainCoral, BubbleCoral, FireCoral, HornCoral,\n"
        "    TubeCoralFan, BrainCoralFan, BubbleCoralFan, FireCoralFan, HornCoralFan\n};",
        "Block enum")
    t = sub(t,
        "    // GEODES (same order as the tiles appended in generate_atlas.py)\n"
        "    AmethystBlock, BuddingAmethyst, Calcite, SmoothBasalt,\n"
        "    SmallAmethystBud, MediumAmethystBud, LargeAmethystBud, AmethystCluster\n};",
        "    // GEODES (same order as the tiles appended in generate_atlas.py)\n"
        "    AmethystBlock, BuddingAmethyst, Calcite, SmoothBasalt,\n"
        "    SmallAmethystBud, MediumAmethystBud, LargeAmethystBud, AmethystCluster,\n"
        "    // SEA_FLOOR (same order as the Block enum and as generate_atlas.py)\n"
        "    Clay,\n"
        "    TubeCoralBlock, BrainCoralBlock, BubbleCoralBlock, FireCoralBlock, HornCoralBlock,\n"
        "    Kelp, KelpPlant, SeaPickle,\n"
        "    TubeCoral, BrainCoral, BubbleCoral, FireCoral, HornCoral,\n"
        "    TubeCoralFan, BrainCoralFan, BubbleCoralFan, FireCoralFan, HornCoralFan\n};",
        "TextureTile enum")
    t = sub(t,
        "inline bool isSeagrassBlock(Block block) {\n"
        "    return block >= Block::Seagrass && block <= Block::TallSeagrassTop;\n}\n",
        "// SEA_FLOOR: kelp, sea pickles, corals and coral fans stand in water cells like seagrass.\n"
        "inline bool isSeaFloorPlant(Block block) {\n"
        "    return block >= Block::Kelp && block <= Block::HornCoralFan;\n}\n"
        "inline bool isCoralFan(Block block) {\n"
        "    return block >= Block::TubeCoralFan && block <= Block::HornCoralFan;\n}\n"
        "// SEA_FLOOR: simple block light (0 = none, 1 = brightest) that a block gives off.\n"
        "inline float blockLightEmission(Block block) {\n"
        "    return block == Block::SeaPickle ? 1.0f : 0.0f;\n}\n"
        "inline bool isSeagrassBlock(Block block) {\n"
        "    return (block >= Block::Seagrass && block <= Block::TallSeagrassTop)\n"
        "        || isSeaFloorPlant(block);\n}\n", "isSeagrassBlock")
    if "#include <cmath>" not in t:
        t = sub(t, "#include <array>\n", "#include <array>\n#include <cmath>\n", "cmath include")
    # --- block light grid, built right after the sky-light flood fill
    t = sub(t,
        "        // MESH_FAST: cache index step of one block in each direction (x, y, z).\n",
r'''        // SEA_FLOOR / BLOCK_LIGHT: simple light sources (sea pickles). A source lights the open
        // cells around it, losing BlockLightFalloff per block for up to LightBorder blocks. The
        // result is encoded into the light value of the vertices (+8 per level, 0..7); the
        // vertex shader decodes it and the fragment shader keeps it independent of daylight.
        static thread_local std::vector<float> blockGrid;
        bool hasBlockLight = false;
        {
            constexpr float BlockLightFalloff = 0.22f;
            struct LightCell { int lx; int cellY; int lz; };
            std::vector<LightCell> frontier;
            for (std::size_t at = 0; at < gridCells; ++at) {
                if (blockLightEmission(cache[at]) <= 0.0f) continue;
                if (!hasBlockLight) {
                    blockGrid.assign(gridCells, 0.0f);
                    hasBlockLight = true;
                }
                const int cellY = static_cast<int>(at % Height);
                const std::size_t column = at / Height;
                const int lx = static_cast<int>(column % LightSpan) - LightBorder;
                const int lz = static_cast<int>(column / LightSpan) - LightBorder;
                blockGrid[at] = std::max(blockGrid[at], blockLightEmission(cache[at]));
                frontier.push_back({lx, cellY, lz});
            }
            std::vector<LightCell> next;
            for (int depth = 1; depth <= LightBorder && !frontier.empty(); ++depth) {
                const float level = 1.0f - static_cast<float>(depth) * BlockLightFalloff;
                if (level <= 0.0f) break;
                next.clear();
                for (const LightCell& cell : frontier) {
                    constexpr int Steps[6][3] = {
                        {-1, 0, 0}, {1, 0, 0}, {0, -1, 0}, {0, 1, 0}, {0, 0, -1}, {0, 0, 1}};
                    for (const auto& step : Steps) {
                        const int lx = cell.lx + step[0];
                        const int cellY = cell.cellY + step[1];
                        const int lz = cell.lz + step[2];
                        if (cellY < 0 || cellY >= Height || lx < -LightBorder
                            || lx >= Size + LightBorder || lz < -LightBorder
                            || lz >= Size + LightBorder) continue;
                        const std::size_t at = skyIndex(lx, cellY, lz);
                        if (!isOpen(cache[at]) || blockGrid[at] >= level) continue;
                        blockGrid[at] = level;
                        next.push_back({lx, cellY, lz});
                    }
                }
                frontier.swap(next);
            }
        }
        const auto blockLightCode = [](float emitted) {
            return emitted > 0.0f ? 8.0f * std::floor(emitted * 7.0f + 0.5f) : 0.0f;
        };

        // MESH_FAST: cache index step of one block in each direction (x, y, z).
''', "block light grid")
    # --- plants: own cell light + heights
    t = sub(t,
        "                        addPlant(vertices, worldX, y, worldZ,\n"
        "                                 block == Block::Fire && ((worldX + worldZ) & 1) != 0\n"
        "                                     ? TextureTile::Fire2 : cachedTexture(block, 0),\n"
        "                                 block == Block::Fire ? 1.0f\n"
        "                                     : blockFaceLight(BlockFace::Top,\n"
        "                                           columnSkyLight[static_cast<std::size_t>(y)]),\n",
        "                        const float plantEmission = hasBlockLight\n"
        "                            ? blockLightCode(blockGrid[columnBase + static_cast<std::size_t>(y)])\n"
        "                            : 0.0f;   // SEA_FLOOR\n"
        "                        addPlant(vertices, worldX, y, worldZ,\n"
        "                                 block == Block::Fire && ((worldX + worldZ) & 1) != 0\n"
        "                                     ? TextureTile::Fire2 : cachedTexture(block, 0),\n"
        "                                 plantEmission + (block == Block::Fire ? 1.0f\n"
        "                                     : blockFaceLight(BlockFace::Top,\n"
        "                                           columnSkyLight[static_cast<std::size_t>(y)])),\n",
        "plant light")
    t = sub(t,
        "                                         ? 0.15f + 0.1f * cropGrowthStage(block)\n"
        "                                         : 1.0f);\n",
        "                                         ? 0.15f + 0.1f * cropGrowthStage(block)\n"
        "                                         : isCoralFan(block) ? 0.8f   // SEA_FLOOR\n"
        "                                         : block == Block::SeaPickle ? 0.55f : 1.0f);\n",
        "plant height")
    # --- regular faces: light of the cell in front of the face
    t = sub(t,
        "                            float cornerTint[4][4];\n",
        "                            if (hasBlockLight && !nearEdge) {   // SEA_FLOOR\n"
        "                                const float emitted = blockGrid[static_cast<std::size_t>(\n"
        "                                    here + faceStep[face])];\n"
        "                                const float code = blockLightCode(emitted);\n"
        "                                if (code > 0.0f) {\n"
        "                                    for (int corner = 0; corner < 4; ++corner) {\n"
        "                                        cornerLight[corner] += code;\n"
        "                                    }\n"
        "                                }\n"
        "                            }\n"
        "                            float cornerTint[4][4];\n", "face light")
    save(path, t); print("patched", path)
else:
    print(path, "already patched")

# ============================================================ Chunk.cpp
path = "src/Chunk.cpp"
t = load(path)
if MARK not in t:
    t = sub(t, "    if (block == Block::AmethystCluster) return TextureTile::AmethystCluster;\n",
        "    if (block == Block::AmethystCluster) return TextureTile::AmethystCluster;\n"
        "    // SEA_FLOOR: block ids and tiles are in the same order\n"
        "    if (block == Block::Clay) return TextureTile::Clay;\n"
        "    if (block >= Block::TubeCoralBlock && block <= Block::HornCoralBlock) {\n"
        "        return static_cast<TextureTile>(static_cast<int>(TextureTile::TubeCoralBlock)\n"
        "            + static_cast<int>(block) - static_cast<int>(Block::TubeCoralBlock));\n"
        "    }\n"
        "    if (block >= Block::Kelp && block <= Block::HornCoralFan) {\n"
        "        return static_cast<TextureTile>(static_cast<int>(TextureTile::Kelp)\n"
        "            + static_cast<int>(block) - static_cast<int>(Block::Kelp));\n"
        "    }\n", "textureForBlock")
    old = "    const bool sways = tile != TextureTile::Fire && tile != TextureTile::Fire2;\n"
    if t.count(old) == 1:   # only present when the atmosphere pack (wind) is installed
        t = t.replace(old,
            "    const bool sways = tile != TextureTile::Fire && tile != TextureTile::Fire2\n"
            "        && !(tile >= TextureTile::SeaPickle && tile <= TextureTile::HornCoralFan);   // SEA_FLOOR\n", 1)
    save(path, t); print("patched", path)
else:
    print(path, "already patched")

# ============================================================ World.cpp
path = "src/World.cpp"
t = load(path)
if MARK not in t:
    t = sub(t,
        "void World::generateChunkData(Chunk& chunk, std::uint64_t seed,\n"
        "                              std::uint32_t generatorVersion) {\n",
r'''namespace {

constexpr std::uint64_t ClaySalt = 120;
constexpr std::uint64_t KelpSalt = 121;
constexpr std::uint64_t KelpHeightSalt = 122;
constexpr std::uint64_t ReefSalt = 123;
constexpr std::uint64_t ReefTypeSalt = 124;
constexpr std::uint64_t ReefDetailSalt = 125;
constexpr std::uint64_t PickleSalt = 126;

// SEA_FLOOR: the ocean has no biome of its own, so the climate of the column decides.
bool isWarmSea(BiomeType biome) {
    return biome == BiomeType::Desert || biome == BiomeType::Jungle
        || biome == BiomeType::Savanna || biome == BiomeType::Badlands;
}

// SEA_FLOOR: clay in shallow beds, kelp forests in cool seas, coral reefs and sea pickles in
// warm seas. Runs before the seagrass pass, which then fills the free sand with seagrass.
void placeSeaFloor(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    constexpr Block CoralBlocks[5] = {Block::TubeCoralBlock, Block::BrainCoralBlock,
        Block::BubbleCoralBlock, Block::FireCoralBlock, Block::HornCoralBlock};
    constexpr Block Corals[5] = {Block::TubeCoral, Block::BrainCoral, Block::BubbleCoral,
        Block::FireCoral, Block::HornCoral};
    constexpr Block Fans[5] = {Block::TubeCoralFan, Block::BrainCoralFan,
        Block::BubbleCoralFan, Block::FireCoralFan, Block::HornCoralFan};
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            const int bed = column.height;
            if (bed + 2 > SeaY) continue;
            Block ground = chunk.get(localX, bed, localZ);
            if (ground != Block::Sand && ground != Block::Gravel && ground != Block::Dirt) {
                continue;
            }
            if (chunk.get(localX, bed + 1, localZ) != Block::Water) continue;
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            const int depth = SeaY - bed;   // water cells above the bed

            // Clay: patches on shallow lake, river and sea beds.
            if (depth <= 6) {
                const float clay = perlin2(fieldSeed(seed, ClaySalt),
                                           worldX / 6.0f, worldZ / 6.0f);
                if (clay > 0.42f) {
                    chunk.set(localX, bed, localZ, Block::Clay);
                    ground = Block::Clay;
                    const Block below = chunk.get(localX, bed - 1, localZ);
                    if (clay > 0.60f && (below == Block::Sand || below == Block::Gravel
                                         || below == Block::Dirt)) {
                        chunk.set(localX, bed - 1, localZ, Block::Clay);
                    }
                    continue;
                }
            }

            if (!isWarmSea(column.biome)) {
                // Kelp forests: columns of 2 .. 10 blocks that stop below the surface.
                if (depth < 4) continue;
                const float patch = smoothStep(0.0f, 0.5f, perlin2(
                    fieldSeed(seed, KelpSalt), worldX / 14.0f, worldZ / 14.0f));
                if (coordinateRandom(seed, worldX, worldZ, KelpSalt) >= 0.02f + 0.30f * patch) {
                    continue;
                }
                const int most = std::min(depth - 1, 10);
                const int height = 2 + static_cast<int>(
                    coordinateRandom(seed, worldX, worldZ, KelpHeightSalt)
                    * static_cast<float>(most - 1));
                for (int i = 1; i <= height; ++i) {
                    if (chunk.get(localX, bed + i, localZ) != Block::Water) break;
                    chunk.set(localX, bed + i, localZ,
                              i == height ? Block::Kelp : Block::KelpPlant);
                }
                continue;
            }

            // Warm sea: coral reefs, with a few lone sea pickles outside them.
            const float reef = perlin2(fieldSeed(seed, ReefSalt),
                                       worldX / 10.0f, worldZ / 10.0f);
            if (depth >= 3 && reef > 0.30f) {
                const float typeNoise = perlin2(fieldSeed(seed, ReefTypeSalt),
                                                worldX / 5.0f, worldZ / 5.0f);
                int type = static_cast<int>(
                    std::clamp((typeNoise * 0.5f + 0.5f) * 5.0f, 0.0f, 4.999f));
                if (coordinateRandom(seed, worldX, worldZ, ReefTypeSalt) < 0.25f) {
                    type = static_cast<int>(coordinateRandom(
                        seed, worldX, worldZ, ReefDetailSalt) * 5.0f) % 5;
                }
                chunk.set(localX, bed, localZ, CoralBlocks[type]);
                int top = bed;
                if (reef > 0.50f && depth >= 4
                    && coordinateRandom(seed, worldX, worldZ, ReefDetailSalt + 1) < 0.45f) {
                    chunk.set(localX, bed + 1, localZ, CoralBlocks[type]);
                    top = bed + 1;
                    if (reef > 0.65f && depth >= 5
                        && coordinateRandom(seed, worldX, worldZ, ReefDetailSalt + 2) < 0.35f) {
                        chunk.set(localX, bed + 2, localZ, CoralBlocks[type]);
                        top = bed + 2;
                    }
                }
                if (top + 1 <= SeaY && chunk.get(localX, top + 1, localZ) == Block::Water) {
                    const float pick = coordinateRandom(seed, worldX, worldZ, ReefSalt);
                    if (pick < 0.45f) chunk.set(localX, top + 1, localZ, Corals[type]);
                    else if (pick < 0.70f) chunk.set(localX, top + 1, localZ, Fans[type]);
                    else if (pick < 0.78f) chunk.set(localX, top + 1, localZ, Block::SeaPickle);
                }
            } else if (depth >= 2
                       && coordinateRandom(seed, worldX, worldZ, PickleSalt) < 0.012f) {
                chunk.set(localX, bed + 1, localZ, Block::SeaPickle);
            }
        }
    }
}

}

void World::generateChunkData(Chunk& chunk, std::uint64_t seed,
                              std::uint32_t generatorVersion) {
''', "generateChunkData header")
    t = sub(t,
        "    if (generatorVersion >= WorldSave::RiverGeneratorVersion) {   // SEAGRASS\n",
        "    if (generatorVersion >= WorldSave::SeaFloorGeneratorVersion) {   // SEA_FLOOR\n"
        "        placeSeaFloor(chunk, seed, grid);\n"
        "    }\n"
        "    if (generatorVersion >= WorldSave::RiverGeneratorVersion) {   // SEAGRASS\n", "generation call")
    save(path, t); print("patched", path)
else:
    print(path, "already patched")

# ============================================================ WorldSave
path = "src/WorldSave.hpp"
t = load(path)
if MARK not in t:
    t = sub(t, "    static constexpr std::uint32_t GeneratorVersion = GeodeGeneratorVersion;\n",
        "    static constexpr std::uint32_t SeaFloorGeneratorVersion = 24;   // SEA_FLOOR\n"
        "    static constexpr std::uint32_t GeneratorVersion = SeaFloorGeneratorVersion;\n", "generator version")
    save(path, t); print("patched", path)
path = "src/WorldSave.cpp"
t = load(path)
if MARK not in t:
    t = sub(t, "static_cast<std::uint8_t>(Block::PointedDripstoneDownFrustum);   // DRIPSTONE",
            "static_cast<std::uint8_t>(Block::HornCoralFan);   // SEA_FLOOR", "max block id")
    t = sub(t, "                && generator != WorldSave::LargeDripstoneGeneratorVersion\n"
               "                && generator != GeneratorVersion)",
            "                && generator != WorldSave::LargeDripstoneGeneratorVersion\n"
            "                && generator != WorldSave::GeodeGeneratorVersion   // SEA_FLOOR\n"
            "                && generator != GeneratorVersion)", "accepted versions")
    save(path, t); print("patched", path)

# ============================================================ Inventory / Tools / DroppedItems
path = "src/Inventory.cpp"
t = load(path)
if MARK not in t:
    t = sub(t, "        || type == Block::DripstoneBlock;   // DRIPSTONE\n}",
        "        || type == Block::DripstoneBlock   // DRIPSTONE\n"
        "        || type == Block::Clay   // SEA_FLOOR\n"
        "        || (type >= Block::TubeCoralBlock && type <= Block::HornCoralBlock);\n}", "isValidBlock")
    names = "".join('    case Block::%sCoralBlock: return "%s Coral Block";\n' % (c, c) for c in CORALS)
    t = sub(t, '    case Block::DripstoneBlock: return "Dripstone Block";   // DRIPSTONE\n',
        '    case Block::DripstoneBlock: return "Dripstone Block";   // DRIPSTONE\n'
        '    case Block::Clay: return "Clay";   // SEA_FLOOR\n' + names, "display names")
    save(path, t); print("patched", path)
path = "src/Tools.cpp"
t = load(path)
if MARK not in t:
    t = sub(t, "        || block == Block::DripstoneBlock) {   // DRIPSTONE\n        return BlockCategory::Stone;",
        "        || block == Block::DripstoneBlock   // DRIPSTONE\n"
        "        || (block >= Block::TubeCoralBlock && block <= Block::HornCoralBlock)) {   // SEA_FLOOR\n"
        "        return BlockCategory::Stone;", "stone category")
    t = sub(t, "        || block == Block::DirtPath) {\n        return BlockCategory::Soil;",
        "        || block == Block::DirtPath || block == Block::Clay) {   // SEA_FLOOR\n"
        "        return BlockCategory::Soil;", "soil category")
    t = sub(t, "    case Block::Grass:\n    case Block::SnowyGrass: return 0.6f;",
        "    case Block::Grass:\n    case Block::Clay:   // SEA_FLOOR\n    case Block::SnowyGrass: return 0.6f;", "clay hardness")
    t = sub(t, "    case Block::Stone:\n    case Block::DripstoneBlock:   // DRIPSTONE\n",
        "    case Block::Stone:\n    case Block::DripstoneBlock:   // DRIPSTONE\n"
        "    case Block::TubeCoralBlock:   // SEA_FLOOR\n    case Block::BrainCoralBlock:\n"
        "    case Block::BubbleCoralBlock:\n    case Block::FireCoralBlock:\n    case Block::HornCoralBlock:\n",
        "coral hardness")
    save(path, t); print("patched", path)
path = "src/DroppedItems.hpp"
t = load(path)
if MARK not in t:
    t = sub(t, "        static_cast<std::size_t>(Block::DripstoneBlock) + 1;   // DRIPSTONE",
        "        static_cast<std::size_t>(Block::HornCoralBlock) + 1;   // DRIPSTONE, SEA_FLOOR", "ModelCount")
    save(path, t); print("patched", path)
path = "src/DroppedItems.cpp"
t = load(path)
if MARK not in t:
    t = sub(t, "         blockId <= static_cast<int>(Block::DripstoneBlock); ++blockId) {",
        "         blockId <= static_cast<int>(Block::HornCoralBlock); ++blockId) {   // SEA_FLOOR", "model loop")
    save(path, t); print("patched", path)

# ============================================================ sounds (optional)
path = "src/SoundManager.cpp"
if os.path.exists(path):
    t = load(path)
    if MARK not in t:
        done = []
        for old, new, label in (
            ("    case Block::Sand:\n    case Block::RedSand:\n",
             "    case Block::Sand:\n    case Block::RedSand:\n    case Block::Clay:   // SEA_FLOOR\n", "clay"),
            ("    case Block::Glass:\n    case Block::MossyCobblestone:\n",
             "    case Block::Glass:\n    case Block::TubeCoralBlock:   // SEA_FLOOR\n"
             "    case Block::BrainCoralBlock:\n    case Block::BubbleCoralBlock:\n"
             "    case Block::FireCoralBlock:\n    case Block::HornCoralBlock:\n"
             "    case Block::MossyCobblestone:\n", "coral blocks")):
            if t.count(old) == 1:
                t = t.replace(old, new, 1); done.append(label)
        if done:
            save(path, t); print("patched", path, "(" + ", ".join(done) + ")")
        else:
            print("note: SoundManager.cpp anchors not found; clay and coral blocks stay silent")

# ============================================================ atlas
path = "src/TextureAtlasLayout.hpp"
t = load(path)
if "BlockRows = 27" not in t:
    t = sub(t, "constexpr int BlockRows = 24;", "constexpr int BlockRows = 27;   // SEA_FLOOR", "BlockRows")
    save(path, t); print("patched", path)
path = "assets/textures/generate_atlas.py"
t = load(path)
if MARK not in t:
    t = sub(t, "BLOCK_ROWS = 24\n", "BLOCK_ROWS = 27   # SEA_FLOOR\n", "BLOCK_ROWS")
    tiles = ['    # SEA_FLOOR (same order as the tiles appended in Chunk.hpp)\n',
             '    ("blocks/clay.png", "Clay"),\n']
    tiles += ['    ("blocks/%s_coral_block.png", "%s coral block"),\n' % (c.lower(), c) for c in CORALS]
    tiles += ['    ("plants/kelp.png", "Kelp"),\n', '    ("plants/kelp_plant.png", "Kelp plant"),\n',
              '    ("plants/sea_pickle.png", "Sea pickle"),\n']
    tiles += ['    ("plants/%s_coral.png", "%s coral"),\n' % (c.lower(), c) for c in CORALS]
    tiles += ['    ("plants/%s_coral_fan.png", "%s coral fan"),\n' % (c.lower(), c) for c in CORALS]
    t = sub(t, '    ("blocks/amethyst_cluster.png", "Amethyst cluster"),\n)\n',
            '    ("blocks/amethyst_cluster.png", "Amethyst cluster"),\n' + "".join(tiles) + ")\n", "tile list")
    t = sub(t, '    if "seagrass" in relative_path:   # SEAGRASS: animated strip -> first frame\n',
            '    if "seagrass" in relative_path or "kelp" in relative_path:   # animated strip -> first frame\n',
            "animated strips")
    save(path, t); print("patched", path)
path = "tests/TextureAtlasTests.py"
if os.path.exists(path):
    t = load(path)
    if "(120, 540)" not in t and "(120, 460)" in t:
        t = t.replace("(120, 460)", "(120, 540)")
        t = t.replace("self.assertEqual(len(ATLAS.BLOCK_TILES), 133)", "self.assertEqual(len(ATLAS.BLOCK_TILES), 160)")
        save(path, t); print("patched", path)

# ============================================================ main.cpp: shader light decode
path = "src/main.cpp"
t = load(path)
if "fragmentBlockLight" not in t:
    t = sub(t, "out float fragmentSurfaceLight;\n",
            "out float fragmentSurfaceLight;\nout float fragmentBlockLight;   // SEA_FLOOR\n", "vertex out")
    t = sub(t, "in float fragmentSurfaceLight;\n",
            "in float fragmentSurfaceLight;\nin float fragmentBlockLight;   // SEA_FLOOR\n", "fragment in")
    decode = ("    float blockLevel = floor(lightValue / 8.0);   // SEA_FLOOR: block light, +8 per level\n"
              "    lightValue -= blockLevel * 8.0;\n"
              "    fragmentBlockLight = blockLevel / 7.0;\n")
    if "    float lightValue = surfaceLight;\n" in t:       # wind shader (atmosphere pack)
        t = sub(t, "    float lightValue = surfaceLight;\n",
                "    float lightValue = surfaceLight;\n" + decode, "light decode (wind shader)")
    else:
        t = sub(t, "    fragmentSurfaceLight = surfaceLight;\n",
                "    float lightValue = surfaceLight;\n" + decode + "    fragmentSurfaceLight = lightValue;\n",
                "light decode")
    t = sub(t, "    float surfaceBrightness = daylight * fragmentSurfaceLight * shadow;\n",
            "    float surfaceBrightness = daylight * fragmentSurfaceLight * shadow;\n"
            "    // SEA_FLOOR: block light (sea pickles) does not depend on the time of day.\n"
            "    surfaceBrightness = max(surfaceBrightness, fragmentBlockLight * 0.95);\n",
            "fragment brightness")
    save(path, t); print("patched", path)
print("OK: sea floor installed. Now add the textures and run assets/textures/generate_atlas.py")
