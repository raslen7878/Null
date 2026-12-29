#include "WorldSave.hpp"

#include "Chunk.hpp"

#include <algorithm>
#include <array>
#include <fstream>
#include <limits>
#include <system_error>

namespace {

constexpr std::array<std::uint8_t, 7> WorldMagic{{'M', 'V', 'W', 'O', 'R', 'L', 'D'}};
constexpr std::array<std::uint8_t, 7> ChunkMagic{{'M', 'V', 'C', 'H', 'N', 'K', '1'}};
constexpr std::uint32_t WorldFormatVersion = 1;
constexpr std::uint32_t ChunkFormatVersion = 2;
constexpr std::uint32_t LegacyChunkFormatVersion = 1;
constexpr std::uint32_t GeneratorVersion = WorldSave::GeneratorVersion;
constexpr std::uint32_t MaximumEdits = 16U * 16U * static_cast<std::uint32_t>(Chunk::Height);
constexpr std::size_t WorldFileSize = 7U + 4U + 8U + 4U + 4U + 4U;
constexpr std::size_t ChunkHeaderSize = 7U + 4U + 4U + 4U + 4U;
constexpr std::size_t LegacyChunkEditSize = 5U;
constexpr std::size_t ChunkEditSize = 6U;
constexpr std::uint16_t MaximumBlockId = static_cast<std::uint16_t>(
    BlockCount - 1); // MELON_STEMS: every known block // REDSTONE_COMPONENTS_2

void append32(std::vector<std::uint8_t>& bytes, std::uint32_t value) {
    for (unsigned shift = 0; shift < 32; shift += 8) {
        bytes.push_back(static_cast<std::uint8_t>((value >> shift) & 0xffU));
    }
}

void append16(std::vector<std::uint8_t>& bytes, std::uint16_t value) {
    bytes.push_back(static_cast<std::uint8_t>(value & 0xffU));
    bytes.push_back(static_cast<std::uint8_t>((value >> 8U) & 0xffU));
}

void append64(std::vector<std::uint8_t>& bytes, std::uint64_t value) {
    for (unsigned shift = 0; shift < 64; shift += 8) {
        bytes.push_back(static_cast<std::uint8_t>((value >> shift) & 0xffU));
    }
}

bool read32(const std::vector<std::uint8_t>& bytes, std::size_t& offset, std::uint32_t& value) {
    if (offset + 4U > bytes.size())
        return false;
    value = 0;
    for (unsigned shift = 0; shift < 32; shift += 8) {
        value |= static_cast<std::uint32_t>(bytes[offset++]) << shift;
    }
    return true;
}

bool read16(const std::vector<std::uint8_t>& bytes, std::size_t& offset, std::uint16_t& value) {
    if (offset + 2U > bytes.size())
        return false;
    value = static_cast<std::uint16_t>(bytes[offset]) |
            static_cast<std::uint16_t>(static_cast<std::uint16_t>(bytes[offset + 1]) << 8U);
    offset += 2U;
    return true;
}

bool read64(const std::vector<std::uint8_t>& bytes, std::size_t& offset, std::uint64_t& value) {
    if (offset + 8U > bytes.size())
        return false;
    value = 0;
    for (unsigned shift = 0; shift < 64; shift += 8) {
        value |= static_cast<std::uint64_t>(bytes[offset++]) << shift;
    }
    return true;
}

std::int32_t decodeSigned32(std::uint32_t value) {
    if (value <= static_cast<std::uint32_t>(std::numeric_limits<std::int32_t>::max())) {
        return static_cast<std::int32_t>(value);
    }
    const std::uint32_t distanceFromMaximum = std::numeric_limits<std::uint32_t>::max() - value;
    return -1 - static_cast<std::int32_t>(distanceFromMaximum);
}

bool readFile(const std::filesystem::path& path, std::size_t maximumSize,
              std::vector<std::uint8_t>& bytes, std::string& error) {
    std::error_code ec;
    const std::uintmax_t fileSize = std::filesystem::file_size(path, ec);
    if (ec) {
        error = "Could not determine size of " + path.string() + ": " + ec.message();
        return false;
    }
    if (fileSize > maximumSize || fileSize > std::numeric_limits<std::size_t>::max()) {
        error = "Save file is larger than the supported limit: " + path.string();
        return false;
    }

    std::ifstream input(path, std::ios::binary);
    if (!input) {
        error = "Could not open save file: " + path.string();
        return false;
    }
    bytes.resize(static_cast<std::size_t>(fileSize));
    if (!bytes.empty()) {
        input.read(reinterpret_cast<char*>(bytes.data()),
                   static_cast<std::streamsize>(bytes.size()));
    }
    if (!input || input.peek() != std::char_traits<char>::eof()) {
        error = "Could not read complete save file: " + path.string();
        return false;
    }
    return true;
}

bool hasMagic(const std::vector<std::uint8_t>& bytes, const std::array<std::uint8_t, 7>& magic) {
    return bytes.size() >= magic.size() && std::equal(magic.begin(), magic.end(), bytes.begin());
}

} // namespace

bool WorldSave::initialize(const std::filesystem::path& directory, std::uint64_t requestedSeed,
                           int chunkSize, int chunkHeight, std::string& error) {
    std::lock_guard<std::mutex> lock(fileMutex);
    isEnabled = false;
    worldDirectory = directory;
    worldSeed = requestedSeed;
    worldGeneratorVersion = GeneratorVersion;

    std::error_code ec;
    std::filesystem::create_directories(worldDirectory / "chunks", ec);
    if (ec) {
        error = "Could not create world save directory " + worldDirectory.string() + ": " +
                ec.message();
        return false;
    }

    const std::filesystem::path metadataPath = worldDirectory / "world.dat";
    if (std::filesystem::exists(metadataPath, ec)) {
        if (ec) {
            error = "Could not inspect world metadata: " + ec.message();
            return false;
        }
        std::vector<std::uint8_t> bytes;
        if (!readFile(metadataPath, WorldFileSize, bytes, error))
            return false;
        if (bytes.size() != WorldFileSize || !hasMagic(bytes, WorldMagic)) {
            error = "Invalid world metadata header or length: " + metadataPath.string();
            return false;
        }
        std::size_t offset = WorldMagic.size();
        std::uint32_t version = 0;
        std::uint32_t generator = 0;
        std::uint32_t storedSize = 0;
        std::uint32_t storedHeight = 0;
        std::uint64_t storedSeed = 0;
        if (!read32(bytes, offset, version) || !read64(bytes, offset, storedSeed) ||
            !read32(bytes, offset, generator) || !read32(bytes, offset, storedSize) ||
            !read32(bytes, offset, storedHeight) || version != WorldFormatVersion ||
            (generator != WorldSave::LegacyGeneratorVersion &&
             generator != WorldSave::InitialBiomeGeneratorVersion &&
             generator != WorldSave::PreviousGeneratorVersion &&
             generator != WorldSave::CactusGeneratorVersion &&
             generator != WorldSave::PlantGeneratorVersion &&
             generator != WorldSave::BiomeExpansionGeneratorVersion &&
             generator != WorldSave::BiomeExpansion2GeneratorVersion // RIVERS
             && generator != WorldSave::OceanGeneratorVersion        // CAVE_V2
             && generator != WorldSave::CaveGeneratorVersion         // GRAND_CAVES
             && generator != WorldSave::GrandCaveGeneratorVersion    // AQUIFERS
             && generator != WorldSave::AquiferGeneratorVersion      // DRIPSTONE_CAVES
             && generator != WorldSave::DripstoneGeneratorVersion    // CLASSIC_CAVES
             && generator != WorldSave::ClassicCaveGeneratorVersion  // CLASSIC_CAVES
             && generator != WorldSave::RiverGeneratorVersion &&
             generator != WorldSave::ClimateBiomeGeneratorVersion &&
             generator != WorldSave::BranchingCaveGeneratorVersion &&
             generator != WorldSave::CanyonGeneratorVersion &&
             generator != WorldSave::FlatTunnelGeneratorVersion &&
             generator != WorldSave::DeepCaveGeneratorVersion &&
             generator != WorldSave::LargeDripstoneGeneratorVersion &&
             generator != WorldSave::GeodeGeneratorVersion                // SEA_FLOOR
             && generator != WorldSave::SeaFloorGeneratorVersion          // DRIPSTONE_CLUSTERS
             && generator != WorldSave::DripstoneClusterGeneratorVersion  // LARGE_DRIPSTONE_V2
             && generator != WorldSave::LargeDripstoneV2GeneratorVersion  // DRIPSTONE_ZONES
             && generator != WorldSave::DripstoneZoneGeneratorVersion     // DRIPSTONE_BOOST
             && generator != WorldSave::LargeDripstoneV2GeneratorVersion  // SAVANNA_COARSE_DIRT
             && generator != WorldSave::SavannaCoarseDirtGeneratorVersion // SAVANNA_OAK
             && generator != WorldSave::SavannaOakGeneratorVersion        // SAVANNA_TERRAIN
             && generator != WorldSave::SavannaTerrainGeneratorVersion    // SAVANNA_GRASS
             && generator != WorldSave::SnowyPlainsGeneratorVersion       // SNOWY_PLAINS_ICE
             && generator != WorldSave::FrozenWaterGeneratorVersion       // ICE_SPIKES
             && generator != WorldSave::IceSpikesGeneratorVersion         // GROVE
             && generator != WorldSave::GroveGeneratorVersion             // SNOWY_SLOPES
             && generator != WorldSave::SnowySlopesGeneratorVersion       // FROZEN_PEAKS
             && generator != WorldSave::FrozenPeaksGeneratorVersion       // JAGGED_PEAKS
             && generator != WorldSave::JaggedPeaksGeneratorVersion       // FROZEN_RIVER
             && generator != WorldSave::FrozenRiverGeneratorVersion       // FROZEN_OCEAN
             && generator != WorldSave::FrozenOceanGeneratorVersion       // DEEP_FROZEN_OCEAN
             && generator != WorldSave::SwampGeneratorVersion             // SWAMP_BIOME
             && generator != WorldSave::SwampExpansionGeneratorVersion &&
             generator !=
                 WorldSave::MudGeneratorVersion // MUSHROOM_FIELDS: older worlds keep loading
             && generator != WorldSave::SparseJungleGeneratorVersion    // MUSHROOM_FIELDS: older
                                                                        // worlds keep loading
             && generator != WorldSave::SavannaGrassGeneratorVersion    // WINDSWEPT_HILLS
             && generator != WorldSave::DeepFrozenOceanGeneratorVersion // WINDSWEPT_HILLS
             && generator != WorldSave::ShoreBiomesGeneratorVersion     // WINDSWEPT_HILLS
             && generator != WorldSave::DripstoneBoostGeneratorVersion  // WINDSWEPT_HILLS
             && generator != WorldSave::MushroomFieldsGeneratorVersion  // WINDSWEPT_HILLS
             && generator != WorldSave::WindsweptHillsGeneratorVersion &&
             generator != WorldSave::OldGrowthBirchGeneratorVersion &&
             generator != WorldSave::OldGrowthTaigaGeneratorVersion &&
             generator != WorldSave::MangroveSwampGeneratorVersion &&
             generator != WorldSave::CaveExpansionGeneratorVersion &&
             generator != WorldSave::MangroveSwampGeneratorVersion // CAVES_BIGGER
             && generator != WorldSave::MangroveSwampVisualGeneratorVersion &&
             generator != WorldSave::MangroveSwampFeatureGeneratorVersion &&
             generator !=
                 WorldSave::LavaGeneratorVersion // ERODED_BADLANDS: older worlds keep loading
             && generator != WorldSave::StonyPeaksGeneratorVersion // WINDSWEPT_VARIANTS: older
                                                                   // worlds keep loading
             && generator != WorldSave::WindsweptVariantsGeneratorVersion // WOODED_BADLANDS: older
                                                                          // worlds keep loading
             && generator != WorldSave::WoodedBadlandsGeneratorVersion // STRUCTURES_V1: older worlds keep loading
             && generator != WorldSave::StructuresGeneratorVersion // MORE_STRUCTURES
             && generator != WorldSave::MoreStructuresGeneratorVersion // VILLAGE_SPACING
             && generator != GeneratorVersion) ||
            storedSize != static_cast<std::uint32_t>(chunkSize) ||
            storedHeight != static_cast<std::uint32_t>(chunkHeight)) {
            error = "Unsupported or incompatible world metadata: " + metadataPath.string();
            return false;
        }
        worldSeed = storedSeed;
        worldGeneratorVersion = generator;
    } else {
        if (ec) {
            error = "Could not inspect world metadata: " + ec.message();
            return false;
        }
        std::vector<std::uint8_t> bytes(WorldMagic.begin(), WorldMagic.end());
        append32(bytes, WorldFormatVersion);
        append64(bytes, worldSeed);
        append32(bytes, GeneratorVersion);
        append32(bytes, static_cast<std::uint32_t>(chunkSize));
        append32(bytes, static_cast<std::uint32_t>(chunkHeight));
        if (!writeAtomically(metadataPath, bytes, error))
            return false;
    }

    isEnabled = true;
    return true;
}

bool WorldSave::loadChunkEdits(int chunkX, int chunkZ, std::vector<BlockEdit>& edits,
                               std::string& error) const {
    std::lock_guard<std::mutex> lock(fileMutex);
    edits.clear();
    if (!isEnabled)
        return false;

    const std::filesystem::path path = chunkPath(chunkX, chunkZ);
    std::error_code ec;
    if (!std::filesystem::exists(path, ec)) {
        if (ec) {
            error = "Could not inspect chunk save " + path.string() + ": " + ec.message();
            return false;
        }
        return true;
    }
    if (ec) {
        error = "Could not inspect chunk save " + path.string() + ": " + ec.message();
        return false;
    }

    std::vector<std::uint8_t> bytes;
    const std::size_t maximumSize =
        ChunkHeaderSize + static_cast<std::size_t>(MaximumEdits) * ChunkEditSize;
    if (!readFile(path, maximumSize, bytes, error))
        return false;
    if (bytes.size() < ChunkHeaderSize || !hasMagic(bytes, ChunkMagic)) {
        error = "Invalid chunk save header or length: " + path.string();
        return false;
    }

    std::size_t offset = ChunkMagic.size();
    std::uint32_t version = 0;
    std::uint32_t storedX = 0;
    std::uint32_t storedZ = 0;
    std::uint32_t count = 0;
    if (!read32(bytes, offset, version) || !read32(bytes, offset, storedX) ||
        !read32(bytes, offset, storedZ) || !read32(bytes, offset, count) ||
        (version != LegacyChunkFormatVersion && version != ChunkFormatVersion) ||
        decodeSigned32(storedX) != chunkX || decodeSigned32(storedZ) != chunkZ ||
        count > MaximumEdits ||
        bytes.size() !=
            ChunkHeaderSize +
                static_cast<std::size_t>(count) *
                    (version == LegacyChunkFormatVersion ? LegacyChunkEditSize : ChunkEditSize)) {
        error = "Invalid chunk save version, coordinates, or length: " + path.string();
        return false;
    }

    std::vector<bool> seen(MaximumEdits, false);
    edits.reserve(count);
    for (std::uint32_t i = 0; i < count; ++i) {
        std::uint32_t index = 0;
        std::uint16_t block = 0;
        if (!read32(bytes, offset, index)) {
            error = "Truncated chunk edit data: " + path.string();
            edits.clear();
            return false;
        }
        if (version == LegacyChunkFormatVersion) {
            if (offset >= bytes.size()) {
                error = "Truncated chunk edit data: " + path.string();
                edits.clear();
                return false;
            }
            block = bytes[offset++];
        } else if (!read16(bytes, offset, block)) {
            error = "Truncated chunk edit data: " + path.string();
            edits.clear();
            return false;
        }
        if (index >= MaximumEdits || block > MaximumBlockId || seen[index]) {
            error = "Invalid block edit entry: " + path.string();
            edits.clear();
            return false;
        }
        seen[index] = true;
        edits.push_back({index, block});
    }
    return true;
}

bool WorldSave::saveChunkEdits(int chunkX, int chunkZ, const std::vector<BlockEdit>& edits,
                               std::string& error) {
    std::lock_guard<std::mutex> lock(fileMutex);
    if (!isEnabled) {
        error = "World saving is disabled";
        return false;
    }
    if (edits.size() > MaximumEdits) {
        error = "Too many block edits for chunk";
        return false;
    }

    std::vector<std::uint8_t> bytes(ChunkMagic.begin(), ChunkMagic.end());
    append32(bytes, ChunkFormatVersion);
    append32(bytes, static_cast<std::uint32_t>(static_cast<std::int32_t>(chunkX)));
    append32(bytes, static_cast<std::uint32_t>(static_cast<std::int32_t>(chunkZ)));
    append32(bytes, static_cast<std::uint32_t>(edits.size()));
    for (const BlockEdit& edit : edits) {
        if (edit.index >= MaximumEdits || edit.block > MaximumBlockId) {
            error = "Invalid block edit supplied for chunk save";
            return false;
        }
        append32(bytes, edit.index);
        append16(bytes, edit.block);
    }
    return writeAtomically(chunkPath(chunkX, chunkZ), bytes, error);
}

std::filesystem::path WorldSave::chunkPath(int chunkX, int chunkZ) const {
    return worldDirectory / "chunks" /
           (std::to_string(chunkX) + "_" + std::to_string(chunkZ) + ".dat");
}

bool WorldSave::writeAtomically(const std::filesystem::path& path,
                                const std::vector<std::uint8_t>& bytes, std::string& error) const {
    const std::filesystem::path temporary = path.string() + ".tmp";
    {
        std::ofstream output(temporary, std::ios::binary | std::ios::trunc);
        if (!output) {
            error = "Could not open temporary save file: " + temporary.string();
            return false;
        }
        if (!bytes.empty()) {
            output.write(reinterpret_cast<const char*>(bytes.data()),
                         static_cast<std::streamsize>(bytes.size()));
        }
        output.flush();
        if (!output) {
            error = "Could not write complete temporary save file: " + temporary.string();
            output.close();
            std::error_code ignored;
            std::filesystem::remove(temporary, ignored);
            return false;
        }
        output.close();
        if (!output) {
            error = "Could not close complete temporary save file: " + temporary.string();
            std::error_code ignored;
            std::filesystem::remove(temporary, ignored);
            return false;
        }
    }

    std::error_code ec;
    std::filesystem::rename(temporary, path, ec);
    if (ec) {
        error = "Could not replace save file " + path.string() + ": " + ec.message();
        std::error_code ignored;
        std::filesystem::remove(temporary, ignored);
        return false;
    }
    return true;
}
