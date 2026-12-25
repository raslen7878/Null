#include "SurvivalSave.hpp"

#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iterator>
#include <system_error>
#include <vector>

namespace {

constexpr std::array<unsigned char, 8> Magic{{'M', 'V', 'S', 'U', 'R', 'V', '0', '1'}};
constexpr std::uint32_t Version = 1;
constexpr std::size_t FileSize = Magic.size() + sizeof(Version) + 3 * sizeof(float);
constexpr const char* FileName = "player_survival.dat";

void append32(std::vector<unsigned char>& bytes, std::uint32_t value) {
    for (unsigned shift = 0; shift < 32; shift += 8) {
        bytes.push_back(static_cast<unsigned char>((value >> shift) & 0xffU));
    }
}

bool read32(const std::vector<unsigned char>& bytes, std::size_t& offset, std::uint32_t& value) {
    if (offset > bytes.size() || bytes.size() - offset < 4)
        return false;
    value = 0;
    for (unsigned shift = 0; shift < 32; shift += 8) {
        value |= static_cast<std::uint32_t>(bytes[offset++]) << shift;
    }
    return true;
}

void appendFloat(std::vector<unsigned char>& bytes, float value) {
    std::uint32_t bits = 0;
    std::memcpy(&bits, &value, sizeof(bits));
    append32(bytes, bits);
}

bool readFloat(const std::vector<unsigned char>& bytes, std::size_t& offset, float& value) {
    std::uint32_t bits = 0;
    if (!read32(bytes, offset, bits))
        return false;
    std::memcpy(&value, &bits, sizeof(value));
    return true;
}

} // namespace

bool saveSurvivalStats(const std::filesystem::path& worldDirectory, const SurvivalStats& stats,
                       std::string& error) {
    error.clear();
    std::error_code ec;
    std::filesystem::create_directories(worldDirectory, ec);
    if (ec) {
        error = "Could not create world directory: " + ec.message();
        return false;
    }
    std::vector<unsigned char> bytes(Magic.begin(), Magic.end());
    append32(bytes, Version);
    appendFloat(bytes, stats.health());
    appendFloat(bytes, stats.hunger());
    appendFloat(bytes, stats.saturation());
    std::ofstream output(worldDirectory / FileName, std::ios::binary | std::ios::trunc);
    if (!output || !output.write(reinterpret_cast<const char*>(bytes.data()),
                                 static_cast<std::streamsize>(bytes.size()))) {
        error = "Could not write player survival file";
        return false;
    }
    return true;
}

bool loadSurvivalStats(const std::filesystem::path& worldDirectory, SurvivalStats& stats,
                       std::string& error) {
    error.clear();
    std::ifstream input(worldDirectory / FileName, std::ios::binary);
    if (!input) {
        error = "Could not open player survival file";
        return false;
    }
    std::vector<unsigned char> bytes((std::istreambuf_iterator<char>(input)),
                                     std::istreambuf_iterator<char>());
    if (bytes.size() != FileSize || !std::equal(Magic.begin(), Magic.end(), bytes.begin())) {
        error = "Invalid player survival file header or size";
        return false;
    }
    std::size_t offset = Magic.size();
    std::uint32_t version = 0;
    float health = 0.0f;
    float hunger = 0.0f;
    float saturation = 0.0f;
    if (!read32(bytes, offset, version) || version != Version ||
        !readFloat(bytes, offset, health) || !readFloat(bytes, offset, hunger) ||
        !readFloat(bytes, offset, saturation)) {
        error = "Invalid player survival data";
        return false;
    }
    SurvivalStats loaded;
    if (!loaded.restore(health, hunger, saturation)) {
        error = "Player survival values are out of range";
        return false;
    }
    stats = loaded;
    return true;
}
