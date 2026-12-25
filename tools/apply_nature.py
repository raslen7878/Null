#!/usr/bin/env python3
"""
apply_nature.py - tall grass, flowers and biome-coloured grass/leaves.

Run it from the project root (the folder that contains src/), AFTER
apply_atmosphere.py:

    python3 apply_nature.py            # apply
    python3 apply_nature.py --revert   # restore the original files

What it adds
  * Short grass, tall grass (2 blocks high), dandelions and poppies:
    crossed-quad plants, no collision, break instantly, build-over, generated
    in patches per biome.
  * Biome colours: the grey grass texture and the oak leaves are tinted per
    vertex from a smoothed biome colour map (so colours blend between biomes).
  * Atlas: 2 extra rows (5 new tiles) in generate_atlas.py, the layout header
    and the atlas test.
  * World generator version 7 (plants). Existing worlds keep generating
    exactly as before.

Nothing is written unless EVERY patch matches. Originals are saved to
.nature_backup/ so --revert works.
"""
import pathlib
import shutil
import sys

ROOT = pathlib.Path(".")
BACKUP = ROOT / ".nature_backup"


def find_generate_atlas():
    candidates = [p for p in ROOT.rglob("generate_atlas.py")
                  if "build" not in p.parts and ".nature_backup" not in p.parts
                  and ".atmosphere_backup" not in p.parts]
    candidates.sort(key=lambda p: (("textures" not in p.parts), len(p.parts)))
    return candidates[0].as_posix() if candidates else None


ATLAS_SCRIPT = find_generate_atlas()

TOUCHED = [
    "src/Chunk.hpp", "src/Chunk.cpp", "src/World.cpp",
    "src/WorldSave.hpp", "src/WorldSave.cpp",
    "src/TextureAtlasLayout.hpp", "src/Tools.cpp",
    "src/BlockInteraction.cpp", "src/BlockBreakParticles.cpp",
    "src/main.cpp", "tests/TextureAtlasTests.py",
]
if ATLAS_SCRIPT:
    TOUCHED.append(ATLAS_SCRIPT)


class PatchError(Exception):
    pass


class Patcher:
    def __init__(self):
        self.texts = {}

    def load(self, name):
        path = ROOT / name
        if not path.exists():
            raise PatchError(f"missing file: {path}")
        self.texts[name] = path.read_text(encoding="utf-8")

    def sub(self, name, old, new, count=1):
        text = self.texts[name]
        found = text.count(old)
        if found != count:
            first_line = old.strip().splitlines()[0][:80]
            raise PatchError(
                f"{name}: expected {count} match(es) but found {found} for:\n"
                f"    {first_line}")
        self.texts[name] = text.replace(old, new)


# ---------------------------------------------------------------------------
# Chunk.hpp
# ---------------------------------------------------------------------------
def patch_chunk_hpp(p):
    f = "src/Chunk.hpp"
    p.sub(f, "    DirtPath = 26,\n    Cactus = 27\n};",
          "    DirtPath = 26,\n    Cactus = 27,\n"
          "    ShortGrass = 28,\n    TallGrass = 29,      // lower half of a 2-block plant\n"
          "    TallGrassTop = 30,   // upper half\n    Dandelion = 31,\n    Poppy = 32\n};")
    p.sub(f, "    CactusTop,\n    CactusBottom\n};",
          "    CactusTop,\n    CactusBottom,\n    ShortGrass,\n    TallGrassBottom,\n"
          "    TallGrassTop,\n    Dandelion,\n    Poppy\n};")
    p.sub(f,
          "inline float skyLightAfterBlock(Block block, float incomingLight) {\n"
          "    if (block == Block::Air) return incomingLight;\n",
          "// Plants are drawn as crossed quads: no collision, no shadow, light passes.\n"
          "inline bool isPlantBlock(Block block) {\n"
          "    return block >= Block::ShortGrass && block <= Block::Poppy;\n"
          "}\n"
          "\n"
          "inline float skyLightAfterBlock(Block block, float incomingLight) {\n"
          "    if (block == Block::Air || isPlantBlock(block)) return incomingLight;\n")

    # plants never darken the corners of neighbouring blocks
    p.sub(f,
          "        return block != Block::Air && block != Block::Glass\n",
          "        return block != Block::Air && block != Block::Glass && !isPlantBlock(block)\n")

    # public tint API + private storage
    p.sub(f,
          "    static TextureTile textureForBlock(Block block, int face);\n",
          "    static TextureTile textureForBlock(Block block, int face);\n"
          "\n"
          "    // Smoothed biome colours for this chunk's columns plus a 1-block border\n"
          "    // (local coordinates -1 .. Size). Set by the world generator.\n"
          "    static constexpr int TintSpan = Size + 2;\n"
          "    static constexpr int TintCells = TintSpan * TintSpan;\n"
          "    void setTint(int localX, int localZ, const float* grass, const float* foliage);\n")

    p.sub(f,
          "    template <typename BlockLookup>\n"
          "    void rebuildMesh(const BlockLookup& getWorldBlock) {\n",
          "    static constexpr int tintIndex(int localX, int localZ) {\n"
          "        const int x = localX < -1 ? -1 : (localX > Size ? Size : localX);\n"
          "        const int z = localZ < -1 ? -1 : (localZ > Size ? Size : localZ);\n"
          "        return ((z + 1) * TintSpan + (x + 1)) * 3;\n"
          "    }\n"
          "\n"
          "    // Colour for one corner of a block face. out[3] tells the shader how to use it:\n"
          "    // 0 = leave the texture alone, 1 = multiply, 2 = tint only the green fringe\n"
          "    // of a grass side.\n"
          "    void faceCornerTint(Block block, int face, int corner, int localX, int localZ,\n"
          "                        float* out) const {\n"
          "        out[0] = out[1] = out[2] = 1.0f;\n"
          "        out[3] = 0.0f;\n"
          "        const bool grass = block == Block::Grass\n"
          "            && face != static_cast<int>(BlockFace::Bottom);\n"
          "        const bool foliage = block == Block::Leaves;\n"
          "        if (!grass && !foliage) return;\n"
          "        const std::array<float, TintCells * 3>& source = foliage ? foliageTint : grassTint;\n"
          "        const int cornerX = localX + (FaceCornerOffsets[face][corner][0] > 0.5f ? 1 : 0);\n"
          "        const int cornerZ = localZ + (FaceCornerOffsets[face][corner][2] > 0.5f ? 1 : 0);\n"
          "        float sum[3] = {0.0f, 0.0f, 0.0f};\n"
          "        for (int dz = -1; dz <= 0; ++dz) {\n"
          "            for (int dx = -1; dx <= 0; ++dx) {\n"
          "                const int at = tintIndex(cornerX + dx, cornerZ + dz);\n"
          "                sum[0] += source[static_cast<std::size_t>(at)];\n"
          "                sum[1] += source[static_cast<std::size_t>(at + 1)];\n"
          "                sum[2] += source[static_cast<std::size_t>(at + 2)];\n"
          "            }\n"
          "        }\n"
          "        out[0] = sum[0] * 0.25f;\n"
          "        out[1] = sum[1] * 0.25f;\n"
          "        out[2] = sum[2] * 0.25f;\n"
          "        out[3] = (foliage || face == static_cast<int>(BlockFace::Top)) ? 1.0f : 2.0f;\n"
          "    }\n"
          "\n"
          "    void plantTint(Block block, int localX, int localZ, float* out) const {\n"
          "        out[0] = out[1] = out[2] = 1.0f;\n"
          "        out[3] = 0.0f;\n"
          "        if (block != Block::ShortGrass && block != Block::TallGrass\n"
          "            && block != Block::TallGrassTop) return;\n"
          "        const int at = tintIndex(localX, localZ);\n"
          "        out[0] = grassTint[static_cast<std::size_t>(at)];\n"
          "        out[1] = grassTint[static_cast<std::size_t>(at + 1)];\n"
          "        out[2] = grassTint[static_cast<std::size_t>(at + 2)];\n"
          "        out[3] = 1.0f;\n"
          "    }\n"
          "\n"
          "    template <typename BlockLookup>\n"
          "    void rebuildMesh(const BlockLookup& getWorldBlock) {\n")

    # plants: skip the six-face path
    p.sub(f,
          "                    if (block == Block::Air) continue;\n",
          "                    if (block == Block::Air) continue;\n"
          "                    if (isPlantBlock(block)) {\n"
          "                        float tint[4];\n"
          "                        plantTint(block, localX, localZ, tint);\n"
          "                        addPlant(vertices, worldX, y, worldZ, textureForBlock(block, 0),\n"
          "                                 blockFaceLight(BlockFace::Top,\n"
          "                                     columnSkyLight[static_cast<std::size_t>(y)]),\n"
          "                                 tint);\n"
          "                        continue;\n"
          "                    }\n")
    p.sub(f,
          "                        if (neighbor == Block::Air\n"
          "                            || (neighbor == Block::Glass && block != Block::Glass)) {\n",
          "                        if (neighbor == Block::Air || isPlantBlock(neighbor)\n"
          "                            || (neighbor == Block::Glass && block != Block::Glass)) {\n")
    p.sub(f,
          "                            addFace(vertices, static_cast<float>(worldX), static_cast<float>(y),\n"
          "                                    static_cast<float>(worldZ), face,\n"
          "                                    textureForBlock(block, face), cornerLight);\n",
          "                            float cornerTint[4][4];\n"
          "                            for (int corner = 0; corner < 4; ++corner) {\n"
          "                                faceCornerTint(block, face, corner, localX, localZ,\n"
          "                                               cornerTint[corner]);\n"
          "                            }\n"
          "                            addFace(vertices, static_cast<float>(worldX), static_cast<float>(y),\n"
          "                                    static_cast<float>(worldZ), face,\n"
          "                                    textureForBlock(block, face), cornerLight, cornerTint);\n")

    p.sub(f,
          "                        int face, TextureTile tile, const float* cornerLight);\n",
          "                        int face, TextureTile tile, const float* cornerLight,\n"
          "                        const float (*cornerTint)[4]);\n"
          "    static void addPlant(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
          "                         TextureTile tile, float light, const float* tint);\n")
    p.sub(f,
          "    std::array<Block, Size * Size * Height> blocks{};\n",
          "    std::array<Block, Size * Size * Height> blocks{};\n"
          "    std::array<float, TintCells * 3> grassTint{};\n"
          "    std::array<float, TintCells * 3> foliageTint{};\n")


# ---------------------------------------------------------------------------
# Chunk.cpp
# ---------------------------------------------------------------------------
def patch_chunk_cpp(p):
    f = "src/Chunk.cpp"
    p.sub(f,
          "Chunk::Chunk(int chunkX, int chunkZ) : x(chunkX), z(chunkZ) {}\n",
          "Chunk::Chunk(int chunkX, int chunkZ) : x(chunkX), z(chunkZ) {\n"
          "    // Plain green until the generator supplies the real biome colours.\n"
          "    for (int i = 0; i < TintCells; ++i) {\n"
          "        const std::size_t at = static_cast<std::size_t>(i) * 3;\n"
          "        grassTint[at] = 0.57f;\n"
          "        grassTint[at + 1] = 0.74f;\n"
          "        grassTint[at + 2] = 0.35f;\n"
          "        foliageTint[at] = 0.36f;\n"
          "        foliageTint[at + 1] = 0.78f;\n"
          "        foliageTint[at + 2] = 0.24f;\n"
          "    }\n"
          "}\n"
          "\n"
          "void Chunk::setTint(int localX, int localZ, const float* grass, const float* foliage) {\n"
          "    if (localX < -1 || localX > Size || localZ < -1 || localZ > Size) return;\n"
          "    const std::size_t at = static_cast<std::size_t>(tintIndex(localX, localZ));\n"
          "    for (std::size_t i = 0; i < 3; ++i) {\n"
          "        grassTint[at + i] = grass[i];\n"
          "        foliageTint[at + i] = foliage[i];\n"
          "    }\n"
          "}\n")

    p.sub(f,
          "    return TextureTile::Leaves;\n}\n",
          "    if (block == Block::ShortGrass) return TextureTile::ShortGrass;\n"
          "    if (block == Block::TallGrass) return TextureTile::TallGrassBottom;\n"
          "    if (block == Block::TallGrassTop) return TextureTile::TallGrassTop;\n"
          "    if (block == Block::Dandelion) return TextureTile::Dandelion;\n"
          "    if (block == Block::Poppy) return TextureTile::Poppy;\n"
          "    return TextureTile::Leaves;\n}\n")

    p.sub(f,
          "                    int face, TextureTile tile, const float* cornerLight) {\n",
          "                    int face, TextureTile tile, const float* cornerLight,\n"
          "                    const float (*cornerTint)[4]) {\n")
    p.sub(f,
          "            cornerLight[corner]\n        });\n",
          "            cornerLight[corner],\n"
          "            cornerTint[corner][0], cornerTint[corner][1],\n"
          "            cornerTint[corner][2], cornerTint[corner][3]\n"
          "        });\n")

    p.sub(f,
          "void Chunk::upload(const std::vector<float>& vertices) {\n",
          "// Two crossed quads, visible from both sides, nudged randomly like Minecraft.\n"
          "void Chunk::addPlant(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
          "                     TextureTile tile, float light, const float* tint) {\n"
          "    std::uint32_t hash = static_cast<std::uint32_t>(worldX) * 3129871U\n"
          "        ^ static_cast<std::uint32_t>(worldZ) * 116129781U;\n"
          "    hash ^= hash >> 15U;\n"
          "    hash *= 0x2c1b3c6dU;\n"
          "    hash ^= hash >> 12U;\n"
          "    const float offsetX = (static_cast<float>(hash & 0xffU) / 255.0f - 0.5f) * 0.5f;\n"
          "    const float offsetZ = (static_cast<float>((hash >> 8U) & 0xffU) / 255.0f - 0.5f) * 0.5f;\n"
          "    const float baseX = static_cast<float>(worldX) + offsetX;\n"
          "    const float baseZ = static_cast<float>(worldZ) + offsetZ;\n"
          "    const float baseY = static_cast<float>(y);\n"
          "    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));\n"
          "    constexpr float low = 0.1f;\n"
          "    constexpr float high = 0.9f;\n"
          "    // (x0, z0) -> (x1, z1) for the two diagonals.\n"
          "    constexpr float diagonals[2][4] = {{low, low, high, high}, {low, high, high, low}};\n"
          "    for (const auto& d : diagonals) {\n"
          "        const float corners[4][3] = {\n"
          "            {baseX + d[0], baseY, baseZ + d[1]},\n"
          "            {baseX + d[0], baseY + 1.0f, baseZ + d[1]},\n"
          "            {baseX + d[2], baseY + 1.0f, baseZ + d[3]},\n"
          "            {baseX + d[2], baseY, baseZ + d[3]}\n"
          "        };\n"
          "        const float u[4] = {uv.u0, uv.u0, uv.u1, uv.u1};\n"
          "        const float v[4] = {uv.vBottom, uv.vTop, uv.vTop, uv.vBottom};\n"
          "        constexpr int front[6] = {0, 1, 2, 2, 3, 0};\n"
          "        constexpr int back[6] = {2, 1, 0, 0, 3, 2};\n"
          "        for (const int* order : {front, back}) {\n"
          "            for (int i = 0; i < 6; ++i) {\n"
          "                const int corner = order[i];\n"
          "                vertices.insert(vertices.end(), {\n"
          "                    corners[corner][0], corners[corner][1], corners[corner][2],\n"
          "                    u[corner], v[corner], light,\n"
          "                    tint[0], tint[1], tint[2], tint[3]\n"
          "                });\n"
          "            }\n"
          "        }\n"
          "    }\n"
          "}\n"
          "\n"
          "void Chunk::upload(const std::vector<float>& vertices) {\n")

    p.sub(f, "vertexCount = static_cast<GLsizei>(vertices.size() / 6);",
          "vertexCount = static_cast<GLsizei>(vertices.size() / 10);")
    p.sub(f, "6 * sizeof(float)", "10 * sizeof(float)", count=3)
    p.sub(f,
          "    glEnableVertexAttribArray(4);\n#endif",
          "    glEnableVertexAttribArray(4);\n"
          "    glVertexAttribPointer(5, 4, GL_FLOAT, GL_FALSE, 10 * sizeof(float),\n"
          "                          reinterpret_cast<void*>(6 * sizeof(float)));\n"
          "    glEnableVertexAttribArray(5);\n#endif")


# ---------------------------------------------------------------------------
# World generation
# ---------------------------------------------------------------------------
WORLD_HELPERS = r'''namespace {

// ----- biome colours and plants ---------------------------------------------

constexpr std::uint64_t PlantSalt = 21;
constexpr std::uint64_t PlantPatchSalt = 22;
constexpr std::uint64_t FlowerPatchSalt = 23;
constexpr std::uint64_t FlowerKindSalt = 24;
constexpr std::uint64_t FlowerRollSalt = 25;

struct Rgb {
    float r;
    float g;
    float b;
};

// These multiply the grey grass / leaf textures.
Rgb biomeGrassTint(BiomeType biome) {
    switch (biome) {
    case BiomeType::Plains:    return {0.57f, 0.74f, 0.35f};
    case BiomeType::Forest:    return {0.47f, 0.73f, 0.33f};
    case BiomeType::Desert:    return {0.75f, 0.72f, 0.33f};
    case BiomeType::Mountains: return {0.55f, 0.72f, 0.46f};
    case BiomeType::Jungle:    return {0.35f, 0.80f, 0.22f};
    case BiomeType::Savanna:   return {0.75f, 0.72f, 0.33f};
    }
    return {0.57f, 0.74f, 0.35f};
}

Rgb biomeFoliageTint(BiomeType biome) {
    switch (biome) {
    case BiomeType::Plains:    return {0.42f, 0.74f, 0.22f};
    case BiomeType::Forest:    return {0.36f, 0.78f, 0.24f};
    case BiomeType::Desert:    return {0.68f, 0.66f, 0.22f};
    case BiomeType::Mountains: return {0.40f, 0.68f, 0.35f};
    case BiomeType::Jungle:    return {0.25f, 0.82f, 0.10f};
    case BiomeType::Savanna:   return {0.68f, 0.68f, 0.20f};
    }
    return {0.36f, 0.78f, 0.24f};
}

// Box-blurs the biome colours over 7x7 columns so borders fade instead of
// switching abruptly. Pure function of the world coordinates, so neighbouring
// chunks agree on the colour along their shared edge.
void fillBiomeTints(Chunk& chunk, const ColumnGrid& grid) {
    constexpr int Radius = 3;
    for (int localZ = -1; localZ <= ChunkSize; ++localZ) {
        for (int localX = -1; localX <= ChunkSize; ++localX) {
            float grass[3] = {0.0f, 0.0f, 0.0f};
            float foliage[3] = {0.0f, 0.0f, 0.0f};
            int samples = 0;
            for (int dz = -Radius; dz <= Radius; ++dz) {
                for (int dx = -Radius; dx <= Radius; ++dx) {
                    const BiomeType biome = grid.at(localX + dx, localZ + dz).biome;
                    const Rgb g = biomeGrassTint(biome);
                    const Rgb f = biomeFoliageTint(biome);
                    grass[0] += g.r; grass[1] += g.g; grass[2] += g.b;
                    foliage[0] += f.r; foliage[1] += f.g; foliage[2] += f.b;
                    ++samples;
                }
            }
            const float inverse = 1.0f / static_cast<float>(samples);
            for (int i = 0; i < 3; ++i) {
                grass[i] *= inverse;
                foliage[i] *= inverse;
            }
            chunk.setTint(localX, localZ, grass, foliage);
        }
    }
}

struct PlantDensity {
    float shortGrass;
    float tallGrass;
    float flowers;
};

PlantDensity plantDensity(BiomeType biome) {
    switch (biome) {
    case BiomeType::Plains:    return {0.32f, 0.06f, 0.07f};
    case BiomeType::Forest:    return {0.24f, 0.05f, 0.04f};
    case BiomeType::Jungle:    return {0.30f, 0.16f, 0.0f};
    case BiomeType::Savanna:   return {0.20f, 0.14f, 0.0f};
    case BiomeType::Mountains: return {0.08f, 0.0f, 0.0f};
    case BiomeType::Desert:    return {0.0f, 0.0f, 0.0f};
    }
    return {0.0f, 0.0f, 0.0f};
}

// Runs after caves and sinkholes, so a plant only ever stands on a grass block
// that really exists and in a cell that is really empty.
void placePlants(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            if (column.top != Block::Grass) continue;
            const int y = column.height + 1;
            if (y + 1 >= ChunkHeight) continue;
            if (chunk.get(localX, column.height, localZ) != Block::Grass) continue;
            if (chunk.get(localX, y, localZ) != Block::Air) continue;

            const PlantDensity density = plantDensity(column.biome);
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;

            // Flowers grow in clusters of a single kind.
            const float flowerPatch = smoothStep(0.10f, 0.45f, perlin2(
                fieldSeed(seed, FlowerPatchSalt), worldX / 13.0f, worldZ / 13.0f));
            const float flowerRoll = coordinateRandom(seed, worldX, worldZ, FlowerRollSalt);
            if (density.flowers > 0.0f && flowerRoll < density.flowers * flowerPatch * 6.0f) {
                const bool dandelion = perlin2(fieldSeed(seed, FlowerKindSalt),
                                               worldX / 17.0f, worldZ / 17.0f) > 0.0f;
                chunk.set(localX, y, localZ, dandelion ? Block::Dandelion : Block::Poppy);
                continue;
            }

            // Grass grows in meadows: a slow noise decides how dense it is.
            const float meadow = smoothStep(-0.40f, 0.40f, perlin2(
                fieldSeed(seed, PlantPatchSalt), worldX / 10.0f, worldZ / 10.0f));
            const float roll = coordinateRandom(seed, worldX, worldZ, PlantSalt);
            if (roll < density.tallGrass * meadow
                && chunk.get(localX, y + 1, localZ) == Block::Air) {
                chunk.set(localX, y, localZ, Block::TallGrass);
                chunk.set(localX, y + 1, localZ, Block::TallGrassTop);
            } else if (roll < (density.tallGrass + density.shortGrass) * meadow) {
                chunk.set(localX, y, localZ, Block::ShortGrass);
            }
        }
    }
}

}

'''


def patch_world(p):
    f = "src/World.cpp"
    p.sub(f,
          "void World::generateChunkData(Chunk& chunk, std::uint64_t seed,\n"
          "                              std::uint32_t generatorVersion) {\n",
          WORLD_HELPERS +
          "void World::generateChunkData(Chunk& chunk, std::uint64_t seed,\n"
          "                              std::uint32_t generatorVersion) {\n")
    p.sub(f,
          "    const ColumnGrid grid(seed, chunk.x, chunk.z);\n    generateTerrain(",
          "    const ColumnGrid grid(seed, chunk.x, chunk.z);\n"
          "    fillBiomeTints(chunk, grid);\n    generateTerrain(")
    p.sub(f,
          "    if (generatorVersion >= WorldSave::GeneratorVersion) {\n        placeCacti(chunk, seed, grid);",
          "    if (generatorVersion >= WorldSave::CactusGeneratorVersion) {\n        placeCacti(chunk, seed, grid);")
    p.sub(f,
          "    carveSinkholes(chunk, seed, grid);\n}\n",
          "    carveSinkholes(chunk, seed, grid);\n"
          "    if (generatorVersion >= WorldSave::PlantGeneratorVersion) {\n"
          "        placePlants(chunk, seed, grid);\n"
          "    }\n}\n")
    # plants never block the player or mobs
    p.sub(f,
          "    return tryGetBlockAtWorld(worldX, blockY, worldZ, block) && block != Block::Air;\n",
          "    return tryGetBlockAtWorld(worldX, blockY, worldZ, block) && block != Block::Air\n"
          "        && !isPlantBlock(block);\n")

    f = "src/WorldSave.hpp"
    p.sub(f,
          "    static constexpr std::uint32_t GeneratorVersion = 6;\n",
          "    static constexpr std::uint32_t CactusGeneratorVersion = 6;\n"
          "    static constexpr std::uint32_t PlantGeneratorVersion = 7;\n"
          "    static constexpr std::uint32_t GeneratorVersion = 7;\n")
    f = "src/WorldSave.cpp"
    p.sub(f,
          "                && generator != WorldSave::PreviousGeneratorVersion\n",
          "                && generator != WorldSave::PreviousGeneratorVersion\n"
          "                && generator != WorldSave::CactusGeneratorVersion\n")
    p.sub(f, "static_cast<std::uint8_t>(Block::Cactus);",
          "static_cast<std::uint8_t>(Block::Poppy);")


# ---------------------------------------------------------------------------
# Gameplay: breaking, building over, sounds, mining time, particles
# ---------------------------------------------------------------------------
def patch_gameplay(p):
    f = "src/BlockInteraction.cpp"
    p.sub(f,
          '#include "World.hpp"\n#include "Tools.hpp"\n',
          '#include "World.hpp"\n#include "Tools.hpp"\n'
          '\n'
          'namespace {\n'
          '\n'
          '// Removes the plant in this cell together with the other half of a tall plant.\n'
          'void clearPlantCell(World& world, int x, int y, int z) {\n'
          '    Block block = Block::Air;\n'
          '    if (!world.tryGetBlockAtWorld(x, y, z, block) || !isPlantBlock(block)) return;\n'
          '    world.setBlockAtWorld(x, y, z, Block::Air);\n'
          '    if (block == Block::TallGrass) clearPlantCell(world, x, y + 1, z);\n'
          '    else if (block == Block::TallGrassTop) clearPlantCell(world, x, y - 1, z);\n'
          '}\n'
          '\n'
          '}\n')
    p.sub(f,
          "    Block actual = Block::Air;\n"
          "    if (!world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual)\n",
          "    Block actual = Block::Air;\n"
          "    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual)\n"
          "        && isPlantBlock(actual)) {\n"
          "        // Plants drop nothing and break at once.\n"
          "        clearPlantCell(world, hit.block.x, hit.block.y, hit.block.z);\n"
          "        if (actual == Block::Dandelion || actual == Block::Poppy) {\n"
          "            particles.spawnBurst(actual, {static_cast<float>(hit.block.x),\n"
          "                                          static_cast<float>(hit.block.y),\n"
          "                                          static_cast<float>(hit.block.z)});\n"
          "        }\n"
          "        return true;\n"
          "    }\n"
          "    if (!world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual)\n")
    p.sub(f,
          "    if (oreItem != CraftItem::None) {\n        inventory.add(oreItem, 1);\n    }\n",
          "    if (oreItem != CraftItem::None) {\n        inventory.add(oreItem, 1);\n    }\n"
          "    // A plant cannot hang in the air once the block under it is gone.\n"
          "    clearPlantCell(world, hit.block.x, hit.block.y + 1, hit.block.z);\n")
    p.sub(f,
          "    Block destination = Block::Air;\n"
          "    if (!world.tryGetBlockAtWorld(hit.placement.x, hit.placement.y,\n"
          "                                  hit.placement.z, destination)\n"
          "        || destination != Block::Air) {\n"
          "        return false;\n"
          "    }\n"
          "\n"
          "    if (!world.setBlockAtWorld(hit.placement.x, hit.placement.y,\n"
          "                               hit.placement.z, placementBlock)) {\n"
          "        return false;\n"
          "    }\n",
          "    // Plants can be built over: clicking one places the block in its own cell.\n"
          "    BlockPosition placeAt = hit.placement;\n"
          "    if (isPlantBlock(hit.blockType)) placeAt = hit.block;\n"
          "    Block destination = Block::Air;\n"
          "    if (!world.tryGetBlockAtWorld(placeAt.x, placeAt.y, placeAt.z, destination)\n"
          "        || (destination != Block::Air && !isPlantBlock(destination))) {\n"
          "        return false;\n"
          "    }\n"
          "    clearPlantCell(world, placeAt.x, placeAt.y, placeAt.z);\n"
          "\n"
          "    if (!world.setBlockAtWorld(placeAt.x, placeAt.y, placeAt.z, placementBlock)) {\n"
          "        return false;\n"
          "    }\n")

    f = "src/Tools.cpp"
    p.sub(f, "    float duration = 0.22f;\n",
          "    float duration = 0.22f;\n    if (isPlantBlock(block)) return 0.03f;\n")

    f = "src/BlockBreakParticles.cpp"
    p.sub(f, "    if (!Inventory::isValidBlock(type)) return false;\n",
          "    if (!Inventory::isValidBlock(type) && !isPlantBlock(type)) return false;\n")


# ---------------------------------------------------------------------------
# main.cpp: shader inputs and a few call sites
# ---------------------------------------------------------------------------
def patch_main(p):
    f = "src/main.cpp"
    p.sub(f,
          "layout (location = 4) in float surfaceLight;\n",
          "layout (location = 4) in float surfaceLight;\n"
          "layout (location = 5) in vec4 vertexTint;\n")
    p.sub(f,
          "out float fragmentSurfaceLight;\n",
          "out float fragmentSurfaceLight;\nout vec4 fragmentTint;\n")
    p.sub(f,
          "    fragmentSurfaceLight = surfaceLight;\n",
          "    fragmentSurfaceLight = surfaceLight;\n    fragmentTint = vertexTint;\n")
    p.sub(f,
          "in float fragmentSurfaceLight;\n",
          "in float fragmentSurfaceLight;\nin vec4 fragmentTint;\n")
    p.sub(f,
          "uniform vec3 foliageTint;\n",
          "uniform vec3 foliageTint;\n"
          "uniform vec4 grassTopUvBounds;\n"
          "uniform vec4 grassSideUvBounds;\n")
    # helper used by both the biome path and the legacy path
    p.sub(f,
          "void main() {\n    vec4 texel = texture(textureAtlas, fragmentTextureCoordinates);\n",
          "// Tints only the green fringe of a grass side (the dirt stays brown).\n"
          "vec3 tintGrassFringe(vec3 rgb, vec3 tint) {\n"
          "    float luminance = dot(rgb, vec3(0.299, 0.587, 0.114));\n"
          "    float greenness = clamp((rgb.g - max(rgb.r, rgb.b)) * 6.0, 0.0, 1.0);\n"
          "    return mix(rgb, vec3(luminance * 1.4) * tint, greenness);\n"
          "}\n"
          "bool insideBounds(vec4 bounds) {\n"
          "    return fragmentTextureCoordinates.x >= bounds.x\n"
          "        && fragmentTextureCoordinates.x <= bounds.z\n"
          "        && fragmentTextureCoordinates.y >= bounds.y\n"
          "        && fragmentTextureCoordinates.y <= bounds.w;\n"
          "}\n"
          "void main() {\n    vec4 texel = texture(textureAtlas, fragmentTextureCoordinates);\n")
    p.sub(f,
          "        if (oakLeaves) texel.rgb *= foliageTint;\n"
          "        if (jungleLeaves) texel.rgb *= vec3(0.90, 1.0, 0.88);\n"
          "        if (acaciaLeaves) texel.rgb *= vec3(0.62, 1.0, 0.30);\n",
          "    if (fragmentTint.a > 1.5) {\n"
          "        texel.rgb = tintGrassFringe(texel.rgb, fragmentTint.rgb);\n"
          "    } else if (fragmentTint.a > 0.5) {\n"
          "        texel.rgb *= fragmentTint.rgb;\n"
          "    } else {\n"
          "        // Everything that is not world terrain (dropped items, mobs): fixed colours.\n"
          "        if (oakLeaves) texel.rgb *= foliageTint;\n"
          "        if (jungleLeaves) texel.rgb *= vec3(0.90, 1.0, 0.88);\n"
          "        if (acaciaLeaves) texel.rgb *= vec3(0.62, 1.0, 0.30);\n"
          "        if (insideBounds(grassTopUvBounds)) texel.rgb *= vec3(0.57, 0.74, 0.35);\n"
          "        else if (insideBounds(grassSideUvBounds)) {\n"
          "            texel.rgb = tintGrassFringe(texel.rgb, vec3(0.57, 0.74, 0.35));\n"
          "        }\n"
          "    }\n")
    p.sub(f,
          '    setFoliageUvBounds("acaciaFoliageUvBounds", TextureTile::AcaciaLeaves);\n',
          '    setFoliageUvBounds("acaciaFoliageUvBounds", TextureTile::AcaciaLeaves);\n'
          '    setFoliageUvBounds("grassTopUvBounds", TextureTile::GrassTop);\n'
          '    setFoliageUvBounds("grassSideUvBounds", TextureTile::GrassSide);\n')
    # Non-terrain draws must see "no tint" for attribute 5.
    p.sub(f,
          "            glVertexAttrib1f(4, 1.0f);\n",
          "            glVertexAttrib1f(4, 1.0f);\n"
          "            glVertexAttrib4f(5, 1.0f, 1.0f, 1.0f, 0.0f);\n")
    p.sub(f,
          "                    soundManager.playBreak(target.blockType);\n",
          "                    soundManager.playBreak(isPlantBlock(target.blockType)\n"
          "                                               ? Block::Grass : target.blockType);\n")
    p.sub(f,
          "                const bool intersects = player.intersectsBlock(\n"
          "                    target.placement.x, target.placement.y, target.placement.z);\n",
          "                // Plants are built over, so the block goes into the plant's own cell.\n"
          "                const BlockPosition& buildCell = isPlantBlock(target.blockType)\n"
          "                    ? target.block : target.placement;\n"
          "                const bool intersects = player.intersectsBlock(\n"
          "                    buildCell.x, buildCell.y, buildCell.z);\n")


# ---------------------------------------------------------------------------
# Atlas: layout header, generator, test
# ---------------------------------------------------------------------------
ATLAS_PLANT_CODE = r'''PLANT_TILES = {
    "short_grass": ("short_grass.png", "grass.png", "tallgrass.png"),
    "tall_grass_bottom": ("tall_grass_bottom.png", "double_plant_grass_bottom.png"),
    "tall_grass_top": ("tall_grass_top.png", "double_plant_grass_top.png"),
    "dandelion": ("dandelion.png", "flower_dandelion.png"),
    "poppy": ("poppy.png", "flower_poppy.png", "flower_rose.png", "rose.png"),
}


def _find_plant_file(source_dir, names):
    for name in names:
        found = [path for path in sorted(Path(source_dir).rglob(name))
                 if "__pycache__" not in path.parts]
        if found:
            in_blocks = [path for path in found if path.parent.name == "blocks"]
            return (in_blocks or found)[0]
    return None


def _plant_tile(rows):
    return _resize_nearest(rows, len(rows[0]) // 4, len(rows), BLOCK_TILE_SIZE)


def _placeholder_plant(part):
    """Tiny hand-drawn stand-in used only when no texture file can be found."""
    size = BLOCK_TILE_SIZE
    pixels = [[(0, 0, 0, 0) for _ in range(size)] for _ in range(size)]

    def put(x, y, colour):
        if 0 <= x < size and 0 <= y < size:
            pixels[y][x] = colour

    if part in ("dandelion", "poppy"):
        head = (240, 200, 20, 255) if part == "dandelion" else (200, 30, 30, 255)
        centre = (255, 240, 120, 255) if part == "dandelion" else (40, 20, 20, 255)
        for y in range(8, size):
            put(8, y, (60, 140, 40, 255))
        put(7, 12, (60, 140, 40, 255))
        put(9, 11, (60, 140, 40, 255))
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)):
            put(8 + dx, 6 + dy, head)
        put(8, 6, centre)
    else:  # grey blades, tinted green by the shader
        for x, height in ((2, 9), (4, 12), (6, 8), (8, 13), (10, 9), (12, 11), (14, 7)):
            for y in range(size - height, size):
                shade = 120 + (x * 7 + y * 3) % 60
                put(x, y, (shade, shade, shade, 255))
                put(x + 1, y, (shade - 20, shade - 20, shade - 20, 255))
    rows = []
    for row in pixels:
        data = bytearray()
        for pixel in row:
            data.extend(pixel)
        rows.append(data)
    return rows


def plant_rgba(source_dir, part):
    path = _find_plant_file(source_dir, PLANT_TILES[part])
    if path is not None:
        return _plant_tile(read_rgba_png(path))
    if part.startswith("tall_grass"):
        both = _find_plant_file(source_dir, ("tall_grass.png",))
        if both is not None:
            rows = read_rgba_png(both)
            width = len(rows[0]) // 4
            if len(rows) == width * 2:  # one 16x32 sheet: upper half, lower half
                half = len(rows) // 2
                return _plant_tile(rows[:half] if part.endswith("top") else rows[half:])
            return _plant_tile(rows)
        print(f"note: no tall grass texture found for {part}, using short grass")
        return plant_rgba(source_dir, "short_grass")
    print(f"note: no texture found for {part}, drawing a placeholder "
          "(put the real file in blocks/ to replace it)")
    return _placeholder_plant(part)


'''


def patch_atlas(p):
    p.sub("src/TextureAtlasLayout.hpp",
          "constexpr int BlockRows = 7;", "constexpr int BlockRows = 8;")
    p.sub("tests/TextureAtlasTests.py", "(120, 140)", "(120, 160)")
    if ATLAS_SCRIPT is None:
        return
    f = ATLAS_SCRIPT
    p.sub(f, "BLOCK_ROWS = 7\n", "BLOCK_ROWS = 8\n")
    p.sub(f,
          '    ("blocks/cactus_bottom.png", "Cactus bottom"),\n)',
          '    ("blocks/cactus_bottom.png", "Cactus bottom"),\n'
          '    ("composite:short_grass", "Short grass"),\n'
          '    ("composite:tall_grass_bottom", "Tall grass bottom"),\n'
          '    ("composite:tall_grass_top", "Tall grass top"),\n'
          '    ("composite:dandelion", "Dandelion"),\n'
          '    ("composite:poppy", "Poppy"),\n)')
    p.sub(f,
          "def composite_rgba(source_dir, relative_path):\n",
          ATLAS_PLANT_CODE + "def composite_rgba(source_dir, relative_path):\n")
    p.sub(f,
          '    part = relative_path.split(":", 1)[1]\n',
          '    part = relative_path.split(":", 1)[1]\n'
          '    if part in PLANT_TILES:\n'
          '        return plant_rgba(source_dir, part)\n')


# ---------------------------------------------------------------------------
def build_patches(p):
    patch_chunk_hpp(p)
    patch_chunk_cpp(p)
    patch_world(p)
    patch_gameplay(p)
    patch_main(p)
    patch_atlas(p)


def revert():
    if not BACKUP.exists():
        print("No .nature_backup/ folder found - nothing to revert.")
        return 1
    for name in TOUCHED:
        saved = BACKUP / name
        if saved.exists():
            shutil.copy2(saved, ROOT / name)
            print(f"restored  {name}")
    print("Done. Rebuild, and run generate_atlas.py again.")
    return 0


def apply():
    if not (ROOT / "src").is_dir():
        print("Run this from the project root (the folder that contains src/).")
        return 1
    if not (ROOT / "src" / "SkyRenderer.hpp").exists():
        print("Run apply_atmosphere.py first (src/SkyRenderer.hpp is missing).")
        return 1
    if "PlantGeneratorVersion" in (ROOT / "src" / "WorldSave.hpp").read_text(encoding="utf-8"):
        print("This patch looks already applied. Use --revert first to apply it again.")
        return 1

    patcher = Patcher()
    try:
        for name in TOUCHED:
            patcher.load(name)
        build_patches(patcher)
    except PatchError as error:
        print("PATCH ABORTED - no file was changed.\n" + str(error))
        print("\nThe source probably differs from what this script expects; "
              "send me the file named above.")
        return 1

    for name, text in patcher.texts.items():
        target = BACKUP / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)
        (ROOT / name).write_text(text, encoding="utf-8")
        print(f"patched   {name}")
    if ATLAS_SCRIPT is None:
        print("\nWARNING: generate_atlas.py was not found; add the 5 plant tiles to it by hand.")
    print("\nDone. Next:\n"
          "  1. python3 <path>/generate_atlas.py   (rebuilds atlas.png, 8 rows now)\n"
          "  2. rebuild the project\n"
          "  3. new worlds get plants; see the note about worlds/default")
    return 0


if __name__ == "__main__":
    sys.exit(revert() if "--revert" in sys.argv else apply())
