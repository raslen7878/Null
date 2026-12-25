#include "World.hpp"
#include "WorldSave.hpp"

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <thread>
#include <vector>

namespace {

class TemporaryDirectory {
public:
    TemporaryDirectory() {
        const auto stamp = std::chrono::steady_clock::now().time_since_epoch().count();
        path = std::filesystem::temp_directory_path()
            / ("mini_voxel_tests_" + std::to_string(stamp));
        std::filesystem::create_directories(path);
    }

    ~TemporaryDirectory() {
        std::error_code ignored;
        std::filesystem::remove_all(path, ignored);
    }

    std::filesystem::path path;
};

bool expect(bool condition, const std::string& message) {
    if (!condition) std::cerr << "FAILED: " << message << '\n';
    return condition;
}

bool waitForChunk(World& world, int chunkX, int chunkZ) {
    const int playerX = chunkX * Chunk::Size;
    const int playerZ = chunkZ * Chunk::Size;
    for (int attempt = 0; attempt < 4000; ++attempt) {
        world.update(playerX, playerZ);
        if (world.isChunkLoadedAt(playerX, playerZ)) return true;
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    return false;
}

std::vector<Block> chunkSnapshot(Chunk& chunk, std::uint64_t seed) {
    World::generateChunkData(chunk, seed);
    std::vector<Block> blocks;
    blocks.reserve(static_cast<std::size_t>(Chunk::Size * Chunk::Size * Chunk::Height));
    for (int y = 0; y < Chunk::Height; ++y) {
        for (int z = 0; z < Chunk::Size; ++z) {
            for (int x = 0; x < Chunk::Size; ++x) {
                blocks.push_back(chunk.get(x, y, z));
            }
        }
    }
    return blocks;
}

void writeU32(std::fstream& file, std::streamoff offset, std::uint32_t value) {
    file.seekp(offset);
    const std::array<char, 4> bytes{{
        static_cast<char>(value & 0xffU),
        static_cast<char>((value >> 8U) & 0xffU),
        static_cast<char>((value >> 16U) & 0xffU),
        static_cast<char>((value >> 24U) & 0xffU)
    }};
    file.write(bytes.data(), static_cast<std::streamsize>(bytes.size()));
}

}

int main() {
    TemporaryDirectory temporary;
    bool passed = true;
    const std::uint64_t seed = 0x123456789abcdef0ULL;
    const auto savePath = temporary.path / "save-round-trip";
    std::string error;

    WorldSave save;
    passed &= expect(save.initialize(savePath, seed, Chunk::Size, Chunk::Height, error),
                     "new save initializes with a known seed");
    passed &= expect(save.seed() == seed, "new save keeps the requested seed");

    WorldSave reopenedMetadata;
    error.clear();
    passed &= expect(reopenedMetadata.initialize(savePath, 42, Chunk::Size,
                                                 Chunk::Height, error),
                     "world metadata reopens");
    passed &= expect(reopenedMetadata.seed() == seed,
                     "reopening preserves the original seed");

    std::vector<WorldSave::BlockEdit> loaded;
    error.clear();
    passed &= expect(reopenedMetadata.loadChunkEdits(-2, -1, loaded, error)
                     && loaded.empty(), "missing chunk save loads as no edits");

    const std::vector<WorldSave::BlockEdit> edits{
        {0U, 0U}, {1U, 1U}, {2U, 2U}, {3U, 3U}, {4U, 4U},
        {5U, 5U}, {6U, 6U}, {16381U, 27U}, {16382U, 26U}, {16383U, 8U},
        {16380U, static_cast<std::uint8_t>(Block::Farmland)},
        {16379U, static_cast<std::uint8_t>(Block::MoistFarmland)},
        {16378U, static_cast<std::uint8_t>(Block::WheatStage7)},
        {16377U, static_cast<std::uint8_t>(Block::CarrotStage7)},
        {16376U, static_cast<std::uint8_t>(Block::PotatoStage7)}
    };
    passed &= expect(save.saveChunkEdits(-2, -1, edits, error),
                     "negative-coordinate chunk edits save");
    error.clear();
    passed &= expect(save.loadChunkEdits(-2, -1, loaded, error),
                     "negative-coordinate chunk edits load");
    passed &= expect(loaded.size() == edits.size(), "all saved edits load");
    for (std::size_t i = 0; i < edits.size() && i < loaded.size(); ++i) {
        passed &= expect(loaded[i].index == edits[i].index
                         && loaded[i].block == edits[i].block,
                         "saved block edit values match");
    }
    const std::vector<WorldSave::BlockEdit> invalidBlockId{{12U, 255U}};
    error.clear();
    passed &= expect(!save.saveChunkEdits(-2, -1, invalidBlockId, error),
                     "unknown block IDs above the farming blocks are rejected by the save API");

    const auto chunkFile = savePath / "chunks" / "-2_-1.dat";
    const auto previousValidEdits = loaded;
    const auto temporaryChunkPath = std::filesystem::path(chunkFile.string() + ".tmp");
    std::filesystem::create_directory(temporaryChunkPath);
    const std::vector<WorldSave::BlockEdit> replacement{{17U, 2U}};
    error.clear();
    passed &= expect(!save.saveChunkEdits(-2, -1, replacement, error),
                     "a failed temporary-file write is reported");
    std::filesystem::remove(temporaryChunkPath);
    error.clear();
    passed &= expect(save.loadChunkEdits(-2, -1, loaded, error)
                     && loaded.size() == previousValidEdits.size()
                     && loaded[1].index == previousValidEdits[1].index
                     && loaded[1].block == previousValidEdits[1].block,
                     "failed save preserves the previous valid chunk file");

    {
        std::ofstream corrupt(chunkFile, std::ios::binary | std::ios::trunc);
        corrupt << "bad";
    }
    error.clear();
    passed &= expect(!save.loadChunkEdits(-2, -1, loaded, error),
                     "truncated chunk save is rejected");
    passed &= expect(loaded.empty(), "invalid chunk save yields no partial edits");

    passed &= expect(save.saveChunkEdits(-2, -1, edits, error),
                     "valid chunk file can be rewritten after corruption test");
    {
        std::fstream malformed(chunkFile, std::ios::binary | std::ios::in | std::ios::out);
        writeU32(malformed, 7, 99U);
    }
    error.clear();
    passed &= expect(!save.loadChunkEdits(-2, -1, loaded, error),
                     "unsupported chunk format version is rejected");
    passed &= expect(save.saveChunkEdits(-2, -1, edits, error),
                     "valid chunk file can be rewritten after version test");
    {
        std::fstream malformed(chunkFile, std::ios::binary | std::ios::in | std::ios::out);
        malformed.seekp(27);
        const char invalidBlock = static_cast<char>(255);
        malformed.write(&invalidBlock, 1);
    }
    error.clear();
    passed &= expect(!save.loadChunkEdits(-2, -1, loaded, error),
                     "invalid block IDs in chunk files are rejected");

    const auto invalidWorld = temporary.path / "invalid-world";
    std::filesystem::create_directories(invalidWorld / "chunks");
    {
        std::ofstream corrupt(invalidWorld / "world.dat", std::ios::binary);
        corrupt << "bad";
    }
    WorldSave invalid;
    error.clear();
    passed &= expect(!invalid.initialize(invalidWorld, 77, Chunk::Size,
                                         Chunk::Height, error),
                     "invalid world metadata is rejected without overwrite");
    passed &= expect(std::filesystem::file_size(invalidWorld / "world.dat") == 3,
                     "invalid world metadata remains unchanged");

    const auto unsupportedWorld = temporary.path / "unsupported-world";
    WorldSave supported;
    error.clear();
    passed &= expect(supported.initialize(unsupportedWorld, seed, Chunk::Size,
                                          Chunk::Height, error),
                     "world metadata is written before version validation");
    {
        std::fstream metadata(unsupportedWorld / "world.dat",
                              std::ios::binary | std::ios::in | std::ios::out);
        writeU32(metadata, 7, 99U);
    }
    error.clear();
    passed &= expect(!invalid.initialize(unsupportedWorld, 77, Chunk::Size,
                                         Chunk::Height, error),
                     "unsupported world format version is rejected");
    passed &= expect(std::filesystem::file_size(unsupportedWorld / "world.dat") == 31,
                     "unsupported world metadata remains unchanged");

    const auto unsupportedGenerator = temporary.path / "unsupported-generator";
    WorldSave generatorMetadata;
    error.clear();
    passed &= expect(generatorMetadata.initialize(unsupportedGenerator, seed,
                                                  Chunk::Size, Chunk::Height, error),
                     "world metadata with current generator version is written");
    passed &= expect(generatorMetadata.generatorVersion() == WorldSave::GeneratorVersion,
                     "new saves record the current terrain generator version");
    const auto legacyGeneratorWorld = temporary.path / "legacy-generator";
    WorldSave legacyMetadata;
    error.clear();
    passed &= expect(legacyMetadata.initialize(legacyGeneratorWorld, seed,
                                               Chunk::Size, Chunk::Height, error),
                     "legacy compatibility test metadata initializes");
    {
        std::fstream metadata(legacyGeneratorWorld / "world.dat",
                             std::ios::binary | std::ios::in | std::ios::out);
        writeU32(metadata, 19, WorldSave::LegacyGeneratorVersion);
    }
    WorldSave reopenedLegacy;
    error.clear();
    passed &= expect(reopenedLegacy.initialize(legacyGeneratorWorld, seed + 1,
                                               Chunk::Size, Chunk::Height, error)
                     && reopenedLegacy.generatorVersion()
                         == WorldSave::LegacyGeneratorVersion,
                     "version 3 worlds remain loadable without changing their generator");
    const auto previousGeneratorWorld = temporary.path / "previous-generator";
    WorldSave previousMetadata;
    error.clear();
    passed &= expect(previousMetadata.initialize(previousGeneratorWorld, seed,
                                                  Chunk::Size, Chunk::Height, error),
                     "previous-generator compatibility test metadata initializes");
    {
        std::fstream metadata(previousGeneratorWorld / "world.dat",
                             std::ios::binary | std::ios::in | std::ios::out);
        writeU32(metadata, 19, WorldSave::PreviousGeneratorVersion);
    }
    WorldSave reopenedPrevious;
    error.clear();
    passed &= expect(reopenedPrevious.initialize(previousGeneratorWorld, seed + 1,
                                                  Chunk::Size, Chunk::Height, error)
                     && reopenedPrevious.generatorVersion()
                         == WorldSave::PreviousGeneratorVersion,
                     "version 5 worlds remain loadable with their generator");
    const auto initialBiomeWorld = temporary.path / "initial-biome-generator";
    WorldSave initialBiomeMetadata;
    error.clear();
    passed &= expect(initialBiomeMetadata.initialize(initialBiomeWorld, seed,
                                                     Chunk::Size, Chunk::Height, error),
                     "initial-biome compatibility metadata initializes");
    {
        std::fstream metadata(initialBiomeWorld / "world.dat",
                             std::ios::binary | std::ios::in | std::ios::out);
        writeU32(metadata, 19, WorldSave::InitialBiomeGeneratorVersion);
    }
    WorldSave reopenedInitialBiome;
    error.clear();
    passed &= expect(reopenedInitialBiome.initialize(initialBiomeWorld, seed + 1,
                                                     Chunk::Size, Chunk::Height, error)
                     && reopenedInitialBiome.generatorVersion()
                         == WorldSave::InitialBiomeGeneratorVersion,
                     "version 4 worlds remain loadable with their generator");
    {
        std::fstream metadata(unsupportedGenerator / "world.dat",
                              std::ios::binary | std::ios::in | std::ios::out);
        writeU32(metadata, 19, 99U);
    }
    error.clear();
    passed &= expect(!invalid.initialize(unsupportedGenerator, 77, Chunk::Size,
                                         Chunk::Height, error),
                     "unsupported generator version is rejected");

    constexpr std::uint64_t terrainSeed = 987654321ULL;
    std::array<int, 8> sampleHeights{};
    const std::array<std::array<int, 2>, 8> positions{{
        {{-17, -1}}, {{-16, 0}}, {{-1, -16}}, {{0, 0}},
        {{15, 15}}, {{16, 16}}, {{31, -32}}, {{32, -31}}
    }};
    const auto terrainPath = temporary.path / "terrain";
    {
        World world(terrainPath, terrainSeed);
        passed &= expect(world.seed() == terrainSeed, "world uses requested initial seed");
        for (std::size_t i = 0; i < positions.size(); ++i) {
            sampleHeights[i] = world.terrainHeightAt(positions[i][0], positions[i][1]);
            passed &= expect(sampleHeights[i] >= 4 && sampleHeights[i] < Chunk::Height,
                             "terrain heights stay within chunk bounds");
        }
        for (int x = 12; x <= 20; ++x) {
            const int left = world.terrainHeightAt(x - 1, -16);
            const int right = world.terrainHeightAt(x, -16);
            passed &= expect(std::abs(left - right) < 8,
                             "terrain remains coherent across a chunk edge");
        }
        int lowest = Chunk::Height;
        int highest = 0;
        for (int x = -256; x <= 256; x += 16) {
            for (int z = -256; z <= 256; z += 16) {
                const int height = world.terrainHeightAt(x, z);
                lowest = std::min(lowest, height);
                highest = std::max(highest, height);
            }
        }
        passed &= expect(highest - lowest >= 15,
                         "terrain includes varied elevations and peaks");
    }
    {
        World reopened(terrainPath, 42);
        passed &= expect(reopened.seed() == terrainSeed,
                         "saved seed overrides a later requested seed");
        for (std::size_t i = 0; i < positions.size(); ++i) {
            passed &= expect(reopened.terrainHeightAt(positions[i][0], positions[i][1])
                             == sampleHeights[i],
                             "same seed regenerates identical terrain samples");
        }
    }
    {
        World differentSeed(temporary.path / "different-seed", 123);
        bool differs = false;
        for (std::size_t i = 0; i < positions.size(); ++i) {
            differs = differs || differentSeed.terrainHeightAt(positions[i][0], positions[i][1])
                != sampleHeights[i];
        }
        passed &= expect(differs, "different seeds change terrain samples");
    }

    const std::uint64_t generationSeed = 33445566;
    Chunk chunkA(-1, 0);
    Chunk chunkB(0, 0);
    const std::vector<Block> expectedA = chunkSnapshot(chunkA, generationSeed);
    const std::vector<Block> expectedB = chunkSnapshot(chunkB, generationSeed);
    Chunk reverseB(0, 0);
    Chunk reverseA(-1, 0);
    passed &= expect(chunkSnapshot(reverseB, generationSeed) == expectedB
                     && chunkSnapshot(reverseA, generationSeed) == expectedA,
                     "chunk contents are independent of generation order");
    Chunk otherSeed(0, 0);
    passed &= expect(chunkSnapshot(otherSeed, generationSeed + 1) != expectedB,
                     "different seeds change generated chunk contents");

    bool foundDesertCactus = false;
    bool cactusUsesSandAndExpectedHeight = true;
    for (int chunkZ = -12; chunkZ <= 12; chunkZ += 3) {
        for (int chunkX = -12; chunkX <= 12; chunkX += 3) {
            Chunk desertSample(chunkX, chunkZ);
            World::generateChunkData(desertSample, generationSeed);
            for (int z = 0; z < Chunk::Size; ++z) {
                for (int x = 0; x < Chunk::Size; ++x) {
                    for (int y = 1; y < Chunk::Height; ++y) {
                        if (desertSample.get(x, y, z) != Block::Cactus
                            || desertSample.get(x, y - 1, z) != Block::Sand) {
                            continue;
                        }
                        foundDesertCactus = true;
                        int height = 0;
                        while (y + height < Chunk::Height
                               && desertSample.get(x, y + height, z) == Block::Cactus) {
                            ++height;
                        }
                        cactusUsesSandAndExpectedHeight =
                            cactusUsesSandAndExpectedHeight && height >= 1 && height <= 3;
                    }
                }
            }
        }
    }
    passed &= expect(foundDesertCactus && cactusUsesSandAndExpectedHeight,
                     "new desert terrain generates cactus columns on sand");
    for (const std::uint32_t oldVersion : {
             WorldSave::LegacyGeneratorVersion,
             WorldSave::InitialBiomeGeneratorVersion,
             WorldSave::PreviousGeneratorVersion}) {
        Chunk oldGeneratorChunk(-5, 6);
        World::generateChunkData(oldGeneratorChunk, generationSeed, oldVersion);
        bool containsCactus = false;
        for (int y = 0; y < Chunk::Height; ++y) {
            for (int z = 0; z < Chunk::Size; ++z) {
                for (int x = 0; x < Chunk::Size; ++x) {
                    containsCactus = containsCactus
                        || oldGeneratorChunk.get(x, y, z) == Block::Cactus;
                }
            }
        }
        passed &= expect(!containsCactus,
                         "saved generator versions keep cactus out of old worlds");
    }

    int caveVoxels = 0;
    int undergroundVoxels = 0;
    int connectedCaveBoundaryVoxels = 0;
    int shallowStoneVoxels = 0;
    int deepDeepslateVoxels = 0;
    int transitionStoneVoxels = 0;
    int transitionDeepslateVoxels = 0;
    World caveTerrain(temporary.path / "cave-samples", generationSeed);
    int peakX = 0;
    int peakZ = 0;
    int peakHeight = 0;
    for (int z = -512; z <= 512; z += 8) {
        for (int x = -512; x <= 512; x += 8) {
            const int height = caveTerrain.terrainHeightAt(x, z);
            if (height > peakHeight) {
                peakHeight = height;
                peakX = x;
                peakZ = z;
            }
        }
    }
    const int deepChunkX = static_cast<int>(std::floor(
        static_cast<double>(peakX) / Chunk::Size));
    const int deepChunkZ = static_cast<int>(std::floor(
        static_cast<double>(peakZ) / Chunk::Size));
    Chunk depthSample(deepChunkX, deepChunkZ);
    World::generateChunkData(depthSample, generationSeed);
    for (int z = 0; z < Chunk::Size; ++z) {
        for (int x = 0; x < Chunk::Size; ++x) {
            const int worldX = depthSample.x * Chunk::Size + x;
            const int worldZ = depthSample.z * Chunk::Size + z;
            const int surface = caveTerrain.terrainHeightAt(worldX, worldZ);
            for (int depth = 5; depth < surface - 4; ++depth) {
                const Block block = depthSample.get(x, surface - depth, z);
                if (depth <= 12 && block == Block::Stone) ++shallowStoneVoxels;
                if (depth >= 31 && block == Block::Deepslate) ++deepDeepslateVoxels;
                if (depth >= 19 && depth <= 29) {
                    if (block == Block::Stone) ++transitionStoneVoxels;
                    if (block == Block::Deepslate) ++transitionDeepslateVoxels;
                }
                ++undergroundVoxels;
                if (block == Block::Air) ++caveVoxels;
            }
        }
    }
    for (int z = 0; z < Chunk::Size; ++z) {
        for (int x = 0; x < Chunk::Size; ++x) {
            const int worldX = depthSample.x * Chunk::Size + x;
            const int worldZ = depthSample.z * Chunk::Size + z;
            const int surface = caveTerrain.terrainHeightAt(worldX, worldZ);
            if (surface > 0) {
                // BRANCHING_CAVES: a cave mouth is fine, a pit that leads nowhere is not.
                passed &= expect(depthSample.get(x, surface, z) != Block::Air
                                 || depthSample.get(x, surface - 1, z) == Block::Air,
                                 "terrain generation preserves the surface above caves");
            }
        }
    }
    for (int z = 0; z < Chunk::Size; ++z) {
        const int leftSurface = caveTerrain.terrainHeightAt(-1, z);
        const int rightSurface = caveTerrain.terrainHeightAt(0, z);
        for (int y = 5; y < std::min(leftSurface, rightSurface) - 4; ++y) {
            if (chunkA.get(Chunk::Size - 1, y, z) == Block::Air
                && chunkB.get(0, y, z) == Block::Air) {
                ++connectedCaveBoundaryVoxels;
            }
        }
    }
    passed &= expect(shallowStoneVoxels > 0 && deepDeepslateVoxels > 0,
                     "shallow rock remains stone and deeper rock becomes deepslate");
    passed &= expect(transitionStoneVoxels > 0 && transitionDeepslateVoxels > 0,
                     "stone transitions gradually into deepslate in the depth band");
    passed &= expect(connectedCaveBoundaryVoxels > 0,
                     "caves connect across adjacent chunks at shared world boundaries");
    passed &= expect(caveVoxels * 2 < undergroundVoxels,
                     "cave carving does not hollow out most underground terrain");

    Chunk spawnChunk(0, 1);
    World::generateChunkData(spawnChunk, 1337);
    World spawnTerrain(temporary.path / "spawn-samples", 1337);
    const int spawnSurface = spawnTerrain.terrainHeightAt(8, 20);
    passed &= expect(spawnChunk.get(8, spawnSurface + 1, 4) == Block::Air
                     && spawnChunk.get(8, spawnSurface + 2, 4) == Block::Air,
                     "default first-person spawn column is clear above solid terrain");

    const auto editWorldPath = temporary.path / "world-edit-round-trip";
    constexpr int editedChunkX = -2;
    constexpr int editedChunkZ = 1;
    constexpr int firstX = editedChunkX * Chunk::Size;
    constexpr int firstZ = editedChunkZ * Chunk::Size;
    // The current deep-world generator already produces Deepslate at y=12.  Use
    // the guaranteed-air ceiling so this is a real edit, not an accidental no-op.
    constexpr int firstY = Chunk::Height - 1;
    const int secondX = firstX + Chunk::Size - 1;
    const int secondZ = firstZ + Chunk::Size - 1;
    Block firstExpected = Block::Air;
    Block secondExpected = Block::Air;
    {
        World world(editWorldPath, terrainSeed);
        passed &= expect(waitForChunk(world, editedChunkX, editedChunkZ),
                         "target chunk loads for world edit integration");
        Block oldFirst = Block::Air;
        Block oldSecond = Block::Air;
        passed &= expect(world.tryGetBlockAtWorld(firstX, firstY, firstZ, oldFirst)
                         && world.tryGetBlockAtWorld(secondX, 18, secondZ, oldSecond),
                         "loaded world block queries succeed");
        passed &= expect(oldFirst != Block::Deepslate,
                         "deepslate persistence target starts as a different block");
        firstExpected = Block::Deepslate;
        secondExpected = Block::CraftingTable;
        passed &= expect(world.setBlockAtWorld(firstX, firstY, firstZ, firstExpected),
                         "deepslate block edit is accepted");
        passed &= expect(world.setBlockAtWorld(secondX, 18, secondZ, secondExpected),
                         "crafting table block edit is accepted");
        world.update((editedChunkX + World::RenderRadius + 2) * Chunk::Size,
                     editedChunkZ * Chunk::Size);
        passed &= expect(!world.isChunkLoadedAt(firstX, firstZ),
                         "modified chunk unloads outside the render radius");
        passed &= expect(waitForChunk(world, editedChunkX, editedChunkZ),
                         "modified chunk reloads");
        Block reloadedFirst = Block::Air;
        Block reloadedSecond = Block::Air;
        passed &= expect(world.tryGetBlockAtWorld(firstX, firstY, firstZ, reloadedFirst)
                         && reloadedFirst == firstExpected,
                         "deepslate survives chunk unload and reload");
        passed &= expect(world.tryGetBlockAtWorld(secondX, 18, secondZ, reloadedSecond)
                         && reloadedSecond == secondExpected,
                         "crafting table edit remains intact after chunk reload");
    }
    {
        World reopened(editWorldPath, 7);
        passed &= expect(reopened.seed() == terrainSeed,
                         "world seed and generator configuration remain stable on reopen");
        passed &= expect(waitForChunk(reopened, editedChunkX, editedChunkZ),
                         "edited chunk loads after reconstructing the world");
        Block restoredFirst = Block::Air;
        Block restoredSecond = Block::Air;
        passed &= expect(reopened.tryGetBlockAtWorld(firstX, firstY, firstZ, restoredFirst)
                         && restoredFirst == firstExpected,
                         "deepslate edit survives world reconstruction");
        passed &= expect(reopened.tryGetBlockAtWorld(secondX, 18, secondZ, restoredSecond)
                         && restoredSecond == secondExpected,
                         "crafting table survives world reconstruction");
    }

    return passed ? 0 : 1;
}
