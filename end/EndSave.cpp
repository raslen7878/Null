#include "EndSave.hpp"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <fstream>
#include <iterator>
#include <system_error>

namespace end_dim {
namespace {

constexpr std::array<unsigned char, 8> BlocksMagic{{'M', 'V', 'E', 'N', 'D', 'B', 'K', '1'}};
constexpr std::array<unsigned char, 8> PlayerMagic{{'M', 'V', 'E', 'N', 'D', 'P', 'L', '1'}};
constexpr std::uint32_t FileVersion = 1;
constexpr std::uint32_t MaximumChunks = 1000000;
constexpr std::uint32_t MaximumShulkers = 100000;
constexpr std::size_t CellsPerChunk =
    static_cast<std::size_t>(Chunk::Size) * Chunk::Height * Chunk::Size;

void append32(std::vector<unsigned char>& data, std::uint32_t value) {
    for (unsigned shift = 0; shift < 32; shift += 8) {
        data.push_back(static_cast<unsigned char>((value >> shift) & 0xffU));
    }
}

void appendFloat(std::vector<unsigned char>& data, float value) {
    std::uint32_t bits = 0;
    std::memcpy(&bits, &value, sizeof(bits));
    append32(data, bits);
}

bool read32(const std::vector<unsigned char>& data, std::size_t& offset, std::uint32_t& value) {
    if (offset > data.size() || data.size() - offset < 4) return false;
    value = 0;
    for (unsigned shift = 0; shift < 32; shift += 8) {
        value |= static_cast<std::uint32_t>(data[offset++]) << shift;
    }
    return true;
}

bool readFloat(const std::vector<unsigned char>& data, std::size_t& offset, float& value) {
    std::uint32_t bits = 0;
    if (!read32(data, offset, bits)) return false;
    std::memcpy(&value, &bits, sizeof(value));
    return std::isfinite(value);
}

bool writeFileAtomically(const std::filesystem::path& worldDirectory, const char* name,
                         const std::vector<unsigned char>& bytes, std::string& error) {
    std::error_code ec;
    std::filesystem::create_directories(worldDirectory, ec);
    if (ec) {
        error = "Could not create the save directory: " + ec.message();
        return false;
    }
    const auto path = worldDirectory / name;
    const auto temporary = std::filesystem::path(path.string() + ".tmp");
    {
        std::ofstream output(temporary, std::ios::binary | std::ios::trunc);
        if (!output) {
            error = std::string("Could not open a temporary file for ") + name;
            return false;
        }
        output.write(reinterpret_cast<const char*>(bytes.data()),
                     static_cast<std::streamsize>(bytes.size()));
        output.flush();
        if (!output) {
            error = std::string("Could not write ") + name;
            output.close();
            std::filesystem::remove(temporary, ec);
            return false;
        }
    }
    std::filesystem::rename(temporary, path, ec);
    if (ec) {
        error = std::string("Could not replace ") + name + ": " + ec.message();
        std::error_code ignored;
        std::filesystem::remove(temporary, ignored);
        return false;
    }
    return true;
}

// 0 = there is no file, 1 = read, -1 = it could not be read.
int readFile(const std::filesystem::path& worldDirectory, const char* name,
             std::vector<unsigned char>& bytes, std::string& error) {
    const auto path = worldDirectory / name;
    std::error_code ec;
    if (!std::filesystem::exists(path, ec)) {
        if (ec) {
            error = std::string("Could not look for ") + name + ": " + ec.message();
            return -1;
        }
        return 0;
    }
    std::ifstream input(path, std::ios::binary);
    if (!input) {
        error = std::string("Could not open ") + name;
        return -1;
    }
    bytes.assign(std::istreambuf_iterator<char>(input), std::istreambuf_iterator<char>());
    return 1;
}

bool headerOk(const std::vector<unsigned char>& bytes, const std::array<unsigned char, 8>& magic,
              std::size_t& offset) {
    if (bytes.size() < magic.size() + 4 || !std::equal(magic.begin(), magic.end(), bytes.begin())) {
        return false;
    }
    offset = magic.size();
    std::uint32_t version = 0;
    return read32(bytes, offset, version) && version == FileVersion;
}

}

std::uint64_t chunkFingerprint(const Chunk& chunk) {
    std::uint64_t hash = 1469598103934665603ULL;
    for (int y = 0; y < Chunk::Height; ++y) {
        for (int z = 0; z < Chunk::Size; ++z) {
            for (int x = 0; x < Chunk::Size; ++x) {
                hash ^= static_cast<std::uint64_t>(static_cast<unsigned char>(chunk.get(x, y, z)));
                hash *= 1099511628211ULL;
            }
        }
    }
    return hash;
}

void WorldEdits::record(const Chunk& current, const Chunk& pristine) {
    std::vector<BlockEdit> edits;
    for (int y = 0; y < Chunk::Height; ++y) {
        for (int z = 0; z < Chunk::Size; ++z) {
            for (int x = 0; x < Chunk::Size; ++x) {
                const Block block = current.get(x, y, z);
                if (block == pristine.get(x, y, z)) continue;
                edits.push_back({static_cast<std::uint8_t>(x), static_cast<std::uint8_t>(y),
                                 static_cast<std::uint8_t>(z), block});
            }
        }
    }
    set(current.chunkX(), current.chunkZ(), std::move(edits));
}

void WorldEdits::apply(Chunk& chunk) const {
    const std::vector<BlockEdit>* edits = find(chunk.chunkX(), chunk.chunkZ());
    if (edits == nullptr) return;
    for (const BlockEdit& edit : *edits) chunk.set(edit.x, edit.y, edit.z, edit.block);
}

void WorldEdits::forget(int chunkX, int chunkZ) {
    chunks.erase({chunkX, chunkZ});
}

const std::vector<BlockEdit>* WorldEdits::find(int chunkX, int chunkZ) const {
    const auto found = chunks.find({chunkX, chunkZ});
    return found == chunks.end() ? nullptr : &found->second;
}

void WorldEdits::set(int chunkX, int chunkZ, std::vector<BlockEdit> edits) {
    if (edits.empty()) {
        forget(chunkX, chunkZ);
    } else {
        chunks[{chunkX, chunkZ}] = std::move(edits);
    }
}

std::size_t WorldEdits::editCount() const {
    std::size_t total = 0;
    for (const auto& entry : chunks) total += entry.second.size();
    return total;
}

bool saveBlockEdits(const std::filesystem::path& worldDirectory, const WorldEdits& edits,
                    std::string& error) {
    std::vector<unsigned char> bytes(BlocksMagic.begin(), BlocksMagic.end());
    append32(bytes, FileVersion);
    append32(bytes, static_cast<std::uint32_t>(edits.all().size()));
    for (const auto& entry : edits.all()) {
        append32(bytes, static_cast<std::uint32_t>(entry.first.first));
        append32(bytes, static_cast<std::uint32_t>(entry.first.second));
        append32(bytes, static_cast<std::uint32_t>(entry.second.size()));
        for (const BlockEdit& edit : entry.second) {
            bytes.push_back(edit.x);
            bytes.push_back(edit.y);
            bytes.push_back(edit.z);
            bytes.push_back(static_cast<unsigned char>(edit.block));
        }
    }
    return writeFileAtomically(worldDirectory, "end_blocks.dat", bytes, error);
}

bool loadBlockEdits(const std::filesystem::path& worldDirectory, WorldEdits& edits,
                    std::string& error) {
    edits.clear();
    std::vector<unsigned char> bytes;
    const int status = readFile(worldDirectory, "end_blocks.dat", bytes, error);
    if (status <= 0) return status == 0;

    std::size_t offset = 0;
    std::uint32_t count = 0;
    if (!headerOk(bytes, BlocksMagic, offset) || !read32(bytes, offset, count)
        || count > MaximumChunks) {
        error = "Unsupported or damaged block file";
        return false;
    }
    WorldEdits loaded;
    for (std::uint32_t i = 0; i < count; ++i) {
        std::uint32_t rawX = 0;
        std::uint32_t rawZ = 0;
        std::uint32_t n = 0;
        if (!read32(bytes, offset, rawX) || !read32(bytes, offset, rawZ) || !read32(bytes, offset, n)
            || n == 0 || n > CellsPerChunk || bytes.size() - offset < static_cast<std::size_t>(n) * 4) {
            error = "Damaged block file";
            return false;
        }
        std::vector<BlockEdit> list;
        list.reserve(n);
        for (std::uint32_t k = 0; k < n; ++k) {
            const BlockEdit edit{bytes[offset], bytes[offset + 1], bytes[offset + 2],
                                 static_cast<Block>(bytes[offset + 3])};
            offset += 4;
            if (edit.x >= Chunk::Size || edit.y >= Chunk::Height || edit.z >= Chunk::Size) {
                error = "Damaged block file";
                return false;
            }
            list.push_back(edit);
        }
        loaded.set(static_cast<int>(rawX), static_cast<int>(rawZ), std::move(list));
    }
    if (offset != bytes.size()) {
        error = "Unexpected trailing data in the block file";
        return false;
    }
    edits = std::move(loaded);
    return true;
}

bool saveEndPlayer(const std::filesystem::path& worldDirectory, const EndPlayerState& state,
                   std::string& error) {
    std::vector<unsigned char> bytes(PlayerMagic.begin(), PlayerMagic.end());
    append32(bytes, FileVersion);
    appendFloat(bytes, state.position.x);
    appendFloat(bytes, state.position.y);
    appendFloat(bytes, state.position.z);
    appendFloat(bytes, state.yaw);
    appendFloat(bytes, state.pitch);
    append32(bytes, state.flying ? 1U : 0U);
    append32(bytes, static_cast<std::uint32_t>(state.gatewaysOpen));
    append32(bytes, state.destroyedCrystals);
    append32(bytes, static_cast<std::uint32_t>(state.killedShulkers.size()));
    for (const auto& cell : state.killedShulkers) {
        for (const int value : cell) append32(bytes, static_cast<std::uint32_t>(value));
    }
    return writeFileAtomically(worldDirectory, "end_player.dat", bytes, error);
}

bool loadEndPlayer(const std::filesystem::path& worldDirectory, EndPlayerState& state,
                   std::string& error) {
    state = EndPlayerState{};
    std::vector<unsigned char> bytes;
    const int status = readFile(worldDirectory, "end_player.dat", bytes, error);
    if (status <= 0) return status == 0;

    std::size_t offset = 0;
    EndPlayerState loaded;
    std::uint32_t flying = 0;
    std::uint32_t gateways = 0;
    std::uint32_t crystals = 0;
    std::uint32_t shulkers = 0;
    if (!headerOk(bytes, PlayerMagic, offset) || !readFloat(bytes, offset, loaded.position.x)
        || !readFloat(bytes, offset, loaded.position.y) || !readFloat(bytes, offset, loaded.position.z)
        || !readFloat(bytes, offset, loaded.yaw) || !readFloat(bytes, offset, loaded.pitch)
        || !read32(bytes, offset, flying) || !read32(bytes, offset, gateways)
        || !read32(bytes, offset, crystals) || !read32(bytes, offset, shulkers)
        || flying > 1 || gateways > 1000 || shulkers > MaximumShulkers
        || bytes.size() - offset != static_cast<std::size_t>(shulkers) * 12) {
        error = "Unsupported or damaged player file";
        return false;
    }
    loaded.flying = flying == 1;
    loaded.gatewaysOpen = static_cast<int>(gateways);
    loaded.destroyedCrystals = crystals;
    for (std::uint32_t i = 0; i < shulkers; ++i) {
        std::array<int, 3> cell{};
        for (int& value : cell) {
            std::uint32_t raw = 0;
            read32(bytes, offset, raw);
            value = static_cast<int>(raw);
        }
        loaded.killedShulkers.push_back(cell);
    }
    loaded.found = true;
    state = std::move(loaded);
    return true;
}

}
