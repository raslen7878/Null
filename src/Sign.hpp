#pragma once
// WOOD_SIGN_TEXT: the text of the signs (4 lines each), what the editor changes, and the save file.
#include <array>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iterator>
#include <map>
#include <string>
#include <system_error>
#include <vector>

constexpr int SignLineCount = 4;
constexpr std::size_t SignMaxLineLength = 15; // characters per line
constexpr float SignMaxLineWidth = 90.0f;     // glyph pixels; the board is 96 pixels wide

struct SignText {
    std::array<std::string, SignLineCount> lines;
    bool glowing{false}; // GLOW_INK
    bool empty() const {
        for (const std::string& line : lines) {
            if (!line.empty())
                return false;
        }
        return true;
    }
};

struct SignKey {
    int x{0};
    int y{0};
    int z{0};
    bool operator<(const SignKey& other) const {
        if (x != other.x)
            return x < other.x;
        if (y != other.y)
            return y < other.y;
        return z < other.z;
    }
};

class SignManager {
  public:
    const SignText* find(int x, int y, int z) const {
        const auto it = signs.find(SignKey{x, y, z});
        return it == signs.end() ? nullptr : &it->second;
    }
    // An empty text removes the entry: a blank sign needs no data.
    void set(int x, int y, int z, const SignText& text) {
        if (text.empty())
            signs.erase(SignKey{x, y, z});
        else
            signs[SignKey{x, y, z}] = text;
    }
    void erase(int x, int y, int z) {
        signs.erase(SignKey{x, y, z});
    }
    void clear() {
        signs.clear();
    }
    const std::map<SignKey, SignText>& all() const {
        return signs;
    }

  private:
    std::map<SignKey, SignText> signs;
};

// ---------------------------------------------------------------- the editor
struct SignEditState {
    int x{0};
    int y{0};
    int z{0};
    SignText text;
    int line{0};
    // Width of a line in glyph pixels (set when the editor opens). Empty = no width limit.
    std::function<float(const std::string&)> measure;
};

// A typed character (printable ASCII only). False when it does not fit.
inline bool signEditAppend(SignEditState& state, unsigned int codepoint) {
    if (codepoint < 32 || codepoint > 126)
        return false;
    if (state.line < 0 || state.line >= SignLineCount)
        return false;
    std::string& line = state.text.lines[static_cast<std::size_t>(state.line)];
    if (line.size() >= SignMaxLineLength)
        return false;
    line.push_back(static_cast<char>(codepoint));
    if (state.measure && state.measure(line) > SignMaxLineWidth) {
        line.pop_back();
        return false;
    }
    return true;
}

// Backspace: deletes a character; on an empty line it goes up to the line above.
inline bool signEditBackspace(SignEditState& state) {
    if (state.line < 0 || state.line >= SignLineCount)
        return false;
    std::string& line = state.text.lines[static_cast<std::size_t>(state.line)];
    if (!line.empty()) {
        line.pop_back();
        return true;
    }
    if (state.line > 0) {
        --state.line;
        return true;
    }
    return false;
}

// Enter: next line. True when it was the last line: the editor should close.
inline bool signEditEnter(SignEditState& state) {
    if (state.line + 1 >= SignLineCount)
        return true;
    ++state.line;
    return false;
}

inline void signEditMove(SignEditState& state, int delta) {
    state.line += delta;
    if (state.line < 0)
        state.line = 0;
    if (state.line >= SignLineCount)
        state.line = SignLineCount - 1;
}

// ---------------------------------------------------------------- the save file (signs.dat)
namespace signsave {

constexpr std::array<unsigned char, 8> Magic{{'M', 'V', 'S', 'I', 'G', 'N', 'S', '1'}};
constexpr std::uint32_t FileVersion = 2; // GLOW_INK: one flag byte after the lines; 1 still loads
constexpr std::size_t HeaderSize = 8 + 4 + 4;
constexpr std::uint32_t MaximumSigns = 1000000;
constexpr std::size_t MaximumStoredLine = 32;

inline void append32(std::vector<unsigned char>& data, std::uint32_t value) {
    for (unsigned shift = 0; shift < 32; shift += 8) {
        data.push_back(static_cast<unsigned char>((value >> shift) & 0xffU));
    }
}

inline bool read32(const std::vector<unsigned char>& data, std::size_t& offset,
                   std::uint32_t& value) {
    if (offset > data.size() || data.size() - offset < 4)
        return false;
    value = 0;
    for (unsigned shift = 0; shift < 32; shift += 8) {
        value |= static_cast<std::uint32_t>(data[offset++]) << shift;
    }
    return true;
}

inline bool validLine(const std::string& line) {
    if (line.size() > MaximumStoredLine)
        return false;
    for (const char c : line) {
        if (c < 32 || c > 126)
            return false;
    }
    return true;
}

} // namespace signsave

inline bool saveSigns(const std::filesystem::path& worldDirectory, const SignManager& signs,
                      std::string& error) {
    using namespace signsave;
    std::vector<unsigned char> bytes(Magic.begin(), Magic.end());
    append32(bytes, FileVersion);
    append32(bytes, static_cast<std::uint32_t>(signs.all().size()));
    for (const auto& entry : signs.all()) {
        append32(bytes, static_cast<std::uint32_t>(entry.first.x));
        append32(bytes, static_cast<std::uint32_t>(entry.first.y));
        append32(bytes, static_cast<std::uint32_t>(entry.first.z));
        for (const std::string& line : entry.second.lines) {
            if (!validLine(line)) {
                error = "Invalid sign text";
                return false;
            }
            bytes.push_back(static_cast<unsigned char>(line.size()));
            bytes.insert(bytes.end(), line.begin(), line.end());
        }
        bytes.push_back(entry.second.glowing ? 1 : 0);
    }
    std::error_code ec;
    std::filesystem::create_directories(worldDirectory, ec);
    if (ec) {
        error = "Could not create sign save directory: " + ec.message();
        return false;
    }
    const auto path = worldDirectory / "signs.dat";
    const auto temporary = std::filesystem::path(path.string() + ".tmp");
    {
        std::ofstream output(temporary, std::ios::binary | std::ios::trunc);
        if (!output) {
            error = "Could not open temporary sign file";
            return false;
        }
        output.write(reinterpret_cast<const char*>(bytes.data()),
                     static_cast<std::streamsize>(bytes.size()));
        output.flush();
        if (!output) {
            error = "Could not write sign file";
            output.close();
            std::filesystem::remove(temporary, ec);
            return false;
        }
    }
    std::filesystem::rename(temporary, path, ec);
    if (ec) {
        error = "Could not replace sign file: " + ec.message();
        std::error_code ignored;
        std::filesystem::remove(temporary, ignored);
        return false;
    }
    return true;
}

inline bool loadSigns(const std::filesystem::path& worldDirectory, SignManager& signs,
                      std::string& error) {
    using namespace signsave;
    signs.clear();
    const auto path = worldDirectory / "signs.dat";
    std::error_code ec;
    if (!std::filesystem::exists(path, ec))
        return !ec;
    std::ifstream input(path, std::ios::binary);
    if (!input) {
        error = "Could not open sign file";
        return false;
    }
    const std::vector<unsigned char> bytes((std::istreambuf_iterator<char>(input)),
                                           std::istreambuf_iterator<char>());
    if (bytes.size() < HeaderSize || !std::equal(Magic.begin(), Magic.end(), bytes.begin())) {
        error = "Invalid sign file header";
        return false;
    }
    std::size_t offset = Magic.size();
    std::uint32_t version = 0;
    std::uint32_t count = 0;
    if (!read32(bytes, offset, version) || !read32(bytes, offset, count) ||
        (version != 1 && version != FileVersion) || count > MaximumSigns) {
        error = "Unsupported or damaged sign file";
        return false;
    }
    SignManager loaded;
    for (std::uint32_t index = 0; index < count; ++index) {
        std::uint32_t rawX = 0;
        std::uint32_t rawY = 0;
        std::uint32_t rawZ = 0;
        if (!read32(bytes, offset, rawX) || !read32(bytes, offset, rawY) ||
            !read32(bytes, offset, rawZ)) {
            error = "Invalid sign data";
            return false;
        }
        SignText text;
        for (std::string& line : text.lines) {
            if (offset >= bytes.size()) {
                error = "Invalid sign data";
                return false;
            }
            const std::size_t length = bytes[offset++];
            if (length > MaximumStoredLine || bytes.size() - offset < length) {
                error = "Invalid sign data";
                return false;
            }
            line.assign(reinterpret_cast<const char*>(bytes.data() + offset), length);
            offset += length;
            if (!validLine(line)) {
                error = "Invalid sign data";
                return false;
            }
        }
        if (version >= 2) {
            if (offset >= bytes.size()) {
                error = "Invalid sign data";
                return false;
            }
            text.glowing = bytes[offset++] != 0;
        }
        loaded.set(static_cast<int>(rawX), static_cast<int>(rawY), static_cast<int>(rawZ), text);
    }
    if (offset != bytes.size()) {
        error = "Damaged sign file";
        return false;
    }
    signs = std::move(loaded);
    return true;
}
