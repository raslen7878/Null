#!/usr/bin/env python3
"""WOOD_SIGN_TEXT (stage 2): the text of the signs: 4 lines, typed in an editor, saved with the world.

Run from the project root, after apply_signs.py:
    python3 apply_sign_text.py [root]

* Placing a sign opens the editor on it; right-clicking a sign opens it again.
* Typing: letters, digits and symbols (printable ASCII), 15 characters and 90 pixels per line.
  Enter = next line (on the last line it finishes), Backspace, Up / Down = change line,
  Esc = finish. The text is kept when you leave the editor.
* The text is drawn on the front of the board (black, centred, 4 lines) up to 32 blocks away.
* signs.dat is saved in the world folder at exit and every time the editor closes. A sign whose
  block is gone is forgotten.
* While the editor is open the player does not move or mine and the keys do not trigger anything.
* New files (headers only, no CMake change): Sign.hpp, SignText.hpp, SignRenderer.hpp.
* Nothing is written unless every anchor is found. Backups: <file>.before_sign_text
"""
import re
import shutil
import sys
from pathlib import Path

MARK = "WOOD_SIGN_TEXT"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
root = Path(args[0]) if args else Path(".")
src = root / "src"

SNAKE = ["oak", "spruce", "birch", "jungle", "acacia", "dark_oak", "mangrove", "cherry",
         "pale_oak", "bamboo", "crimson", "warped", "poplar"]
PASCAL = ["Oak", "Spruce", "Birch", "Jungle", "Acacia", "DarkOak", "Mangrove", "Cherry",
          "PaleOak", "Bamboo", "Crimson", "Warped", "Poplar"]
ICON_FILES = [f"{s}_fence" for s in SNAKE] + [f"{s}_fence_gate" for s in SNAKE]
UI_TILES = [f"{p}Fence" for p in PASCAL] + [f"{p}FenceGate" for p in PASCAL]

# ------------------------------------------------------------------ plumbing
files = {}
new_files = {}
failures = []


def get(name):
    if name in files:
        return files[name]
    path = src / name
    if not path.exists():
        sys.exit(f"missing {path}")
    text = path.read_text(encoding="utf-8")
    if MARK in text:
        sys.exit(f"{name}: already patched ({MARK})")
    files[name] = text
    return text


def put(name, text):
    files[name] = text


def fail(name, label, detail):
    failures.append(f"[{name}] {label}: {detail}")


def rep(name, old, new, label=None):
    text = get(name)
    n = text.count(old)
    if n != 1:
        fail(name, label or repr(old[:60]), f"anchor found {n} times (expected 1)")
        return
    put(name, text.replace(old, new))


def rep_first(name, options, label):
    """Tries several (old, new) anchors in order; the first one that is found once is used."""
    text = get(name)
    for old, new in options:
        if text.count(old) == 1:
            put(name, text.replace(old, new))
            return
    fail(name, label, "none of the %d known forms of this code was found exactly once" % len(options))


def rep_regex(name, pattern, replacement, label):
    text = get(name)
    found = re.findall(pattern, text)
    if len(found) != 1:
        fail(name, label, f"pattern found {len(found)} times (expected 1)")
        return
    put(name, re.sub(pattern, replacement, text))


def rep_regex_n(name, pattern, replacement, expected, label):
    text = get(name)
    found = re.findall(pattern, text)
    if len(found) != expected:
        fail(name, label, f"pattern found {len(found)} times (expected {expected})")
        return
    put(name, re.sub(pattern, replacement, text))


def rep_between(name, start, end, new, label):
    """Replaces the text from `start` up to (not including) `end`."""
    text = get(name)
    a = text.find(start)
    b = text.find(end, a + 1) if a >= 0 else -1
    if text.count(start) != 1 or b < 0:
        fail(name, label, f"start found {text.count(start)} times / end {'found' if b >= 0 else 'missing'}")
        return
    put(name, text[:a] + new + text[b:])


def enum_span(text, header):
    m = re.search(header, text)
    if not m:
        return None
    end = text.find("\n};", m.end())
    return (m.end(), end) if end >= 0 else None


def append_enumerators(name, header, items, label):
    text = get(name)
    span = enum_span(text, header)
    if span is None:
        fail(name, label, "enum not found")
        return
    body = text[:span[1]].rstrip()
    comma = "" if body.endswith(",") else ","
    put(name, body + comma + "\n" + items + text[span[1]:])


def count_enumerators(text, header):
    span = enum_span(text, header)
    if span is None:
        return 0
    body = re.sub(r"//[^\n]*", "", text[span[0]:span[1]])
    return len([x for x in body.split(",") if x.strip()])


def append_table(name, header, entries, label):
    text = get(name)
    m = re.search(header, text)
    end = text.find("\n}};", m.end()) if m else -1
    if end < 0:
        fail(name, label, "table not found")
        return
    body = text[:end].rstrip()
    comma = "" if body.endswith(",") else ","
    put(name, body + comma + "\n    // WOOD_FENCES\n" + entries + text[end:])


def join_lines(items, per=4, indent="    "):
    return ",\n".join(indent + ", ".join(items[i:i + per]) for i in range(0, len(items), per))




for needed in ("SignShape.hpp", "BlockShapes.hpp"):
    if not (src / needed).exists():
        sys.exit(f"src/{needed} is missing - run apply_signs.py first")
for new in ("Sign.hpp", "SignText.hpp", "SignRenderer.hpp"):
    if (src / new).exists():
        sys.exit(f"src/{new} already exists - {MARK} looks applied")

new_files["Sign.hpp"] = r'''#pragma once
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
constexpr std::size_t SignMaxLineLength = 15;   // characters per line
constexpr float SignMaxLineWidth = 90.0f;       // glyph pixels; the board is 96 pixels wide

struct SignText {
    std::array<std::string, SignLineCount> lines;
    bool empty() const {
        for (const std::string& line : lines) {
            if (!line.empty()) return false;
        }
        return true;
    }
};

struct SignKey {
    int x{0};
    int y{0};
    int z{0};
    bool operator<(const SignKey& other) const {
        if (x != other.x) return x < other.x;
        if (y != other.y) return y < other.y;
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
        if (text.empty()) signs.erase(SignKey{x, y, z});
        else signs[SignKey{x, y, z}] = text;
    }
    void erase(int x, int y, int z) { signs.erase(SignKey{x, y, z}); }
    void clear() { signs.clear(); }
    const std::map<SignKey, SignText>& all() const { return signs; }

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
    if (codepoint < 32 || codepoint > 126) return false;
    if (state.line < 0 || state.line >= SignLineCount) return false;
    std::string& line = state.text.lines[static_cast<std::size_t>(state.line)];
    if (line.size() >= SignMaxLineLength) return false;
    line.push_back(static_cast<char>(codepoint));
    if (state.measure && state.measure(line) > SignMaxLineWidth) {
        line.pop_back();
        return false;
    }
    return true;
}

// Backspace: deletes a character; on an empty line it goes up to the line above.
inline bool signEditBackspace(SignEditState& state) {
    if (state.line < 0 || state.line >= SignLineCount) return false;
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
    if (state.line + 1 >= SignLineCount) return true;
    ++state.line;
    return false;
}

inline void signEditMove(SignEditState& state, int delta) {
    state.line += delta;
    if (state.line < 0) state.line = 0;
    if (state.line >= SignLineCount) state.line = SignLineCount - 1;
}

// ---------------------------------------------------------------- the save file (signs.dat)
namespace signsave {

constexpr std::array<unsigned char, 8> Magic{{'M', 'V', 'S', 'I', 'G', 'N', 'S', '1'}};
constexpr std::uint32_t FileVersion = 1;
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
    if (offset > data.size() || data.size() - offset < 4) return false;
    value = 0;
    for (unsigned shift = 0; shift < 32; shift += 8) {
        value |= static_cast<std::uint32_t>(data[offset++]) << shift;
    }
    return true;
}

inline bool validLine(const std::string& line) {
    if (line.size() > MaximumStoredLine) return false;
    for (const char c : line) {
        if (c < 32 || c > 126) return false;
    }
    return true;
}

}  // namespace signsave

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
    if (!std::filesystem::exists(path, ec)) return !ec;
    std::ifstream input(path, std::ios::binary);
    if (!input) {
        error = "Could not open sign file";
        return false;
    }
    const std::vector<unsigned char> bytes((std::istreambuf_iterator<char>(input)),
                                           std::istreambuf_iterator<char>());
    if (bytes.size() < HeaderSize
        || !std::equal(Magic.begin(), Magic.end(), bytes.begin())) {
        error = "Invalid sign file header";
        return false;
    }
    std::size_t offset = Magic.size();
    std::uint32_t version = 0;
    std::uint32_t count = 0;
    if (!read32(bytes, offset, version) || !read32(bytes, offset, count)
        || version != FileVersion || count > MaximumSigns) {
        error = "Unsupported or damaged sign file";
        return false;
    }
    SignManager loaded;
    for (std::uint32_t index = 0; index < count; ++index) {
        std::uint32_t rawX = 0;
        std::uint32_t rawY = 0;
        std::uint32_t rawZ = 0;
        if (!read32(bytes, offset, rawX) || !read32(bytes, offset, rawY)
            || !read32(bytes, offset, rawZ)) {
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
        loaded.set(static_cast<int>(rawX), static_cast<int>(rawY), static_cast<int>(rawZ), text);
    }
    if (offset != bytes.size()) {
        error = "Damaged sign file";
        return false;
    }
    signs = std::move(loaded);
    return true;
}
'''
new_files["SignText.hpp"] = r'''#pragma once
// WOOD_SIGN_TEXT: the quads of the text of the signs, as plain vertex data (no OpenGL here).
// A vertex is 9 floats: x, y, z, u, v, red, green, blue, alpha. u < 0 means a flat colour (no glyph).
// `advance` is the width table of the font (256 entries, glyph pixels, spacing included), the same
// one the rest of the interface uses; a glyph is 8 pixels high.
#include "Chunk.hpp"
#include "Sign.hpp"
#include "SignShape.hpp"

#include <cmath>
#include <string>
#include <vector>

constexpr int SignVertexFloats = 9;

inline unsigned char signGlyphCode(const float* advance, unsigned char code) {
    return (advance[code] <= 0.0f && code != ' ') ? static_cast<unsigned char>('?') : code;
}

// Width of a line in glyph pixels (the spacing after the last glyph does not count).
inline float signLineWidth(const float* advance, const std::string& line) {
    float width = 0.0f;
    for (const unsigned char c : line) width += advance[signGlyphCode(advance, c)];
    return width > 0.0f ? width - 1.0f : 0.0f;
}

inline void signPushVertex(std::vector<float>& out, float x, float y, float z, float u, float v,
                           const float color[4]) {
    out.insert(out.end(), {x, y, z, u, v, color[0], color[1], color[2], color[3]});
}

// A quad from its four corners (bottom left, bottom right, top right, top left) as two triangles.
inline void signPushQuad(std::vector<float>& out, const float corners[4][3], float u0, float v0,
                         float u1, float v1, const float color[4]) {
    const float us[4] = {u0, u1, u1, u0};
    const float vs[4] = {v1, v1, v0, v0};
    for (const int index : {0, 1, 2, 2, 3, 0}) {
        signPushVertex(out, corners[index][0], corners[index][1], corners[index][2], us[index],
                       vs[index], color);
    }
}

inline void signPushRect(std::vector<float>& out, float x, float y, float width, float height,
                         const float color[4]) {
    const float corners[4][3] = {{x, y + height, 0.0f}, {x + width, y + height, 0.0f},
                                 {x + width, y, 0.0f}, {x, y, 0.0f}};
    signPushQuad(out, corners, -1.0f, -1.0f, -1.0f, -1.0f, color);
}

// Text on the front of the sign at `key`: 4 lines of 8 pixels, 10 apart, centred on the board,
// 1/96 of a block per pixel (the board is 96 pixels wide), a hair in front of the board.
inline void appendSignWorldText(std::vector<float>& out, const SignKey& key, Block block,
                                const SignText& text, const float* advance) {
    const bool standing = isStandingSignBlock(block);
    const int steps = signRotation(block);
    const BlockBox board = signBoardLocalBox(standing);
    constexpr float unit = 1.0f / 96.0f;
    constexpr float color[4] = {0.04f, 0.04f, 0.04f, 1.0f};
    const float frontZ = board.maxZ + 0.003f;
    for (int lineIndex = 0; lineIndex < SignLineCount; ++lineIndex) {
        const std::string& line = text.lines[static_cast<std::size_t>(lineIndex)];
        if (line.empty()) continue;
        const float top = board.maxY - (4.0f + 10.0f * static_cast<float>(lineIndex)) * unit;
        const float bottom = top - 8.0f * unit;
        float x = 0.5f - signLineWidth(advance, line) * unit * 0.5f;
        for (const unsigned char c : line) {
            const unsigned char code = signGlyphCode(advance, c);
            const float step = advance[code];
            if (code != ' ' && step > 1.0f) {
                const float glyph = step - 1.0f;
                const float column = static_cast<float>(code % 16);
                const float row = static_cast<float>(code / 16);
                const float localX[2] = {x, x + glyph * unit};
                float corners[4][3];
                const int sides[4] = {0, 1, 1, 0};
                const float heights[4] = {bottom, bottom, top, top};
                for (int corner = 0; corner < 4; ++corner) {
                    float worldX = 0.0f;
                    float worldZ = 0.0f;
                    signRotatePoint(steps, localX[sides[corner]], frontZ, worldX, worldZ);
                    corners[corner][0] = static_cast<float>(key.x) + worldX;
                    corners[corner][1] = static_cast<float>(key.y) + heights[corner];
                    corners[corner][2] = static_cast<float>(key.z) + worldZ;
                }
                signPushQuad(out, corners, column / 16.0f, row / 16.0f,
                             (column + glyph / 8.0f) / 16.0f, (row + 1.0f) / 16.0f, color);
            }
            x += step * unit;
        }
    }
}

// A line of text on the screen (pixels, y down): `scale` screen pixels per glyph pixel.
inline void appendSignScreenText(std::vector<float>& out, const float* advance,
                                 const std::string& line, float x, float y, float scale,
                                 const float color[4]) {
    for (const unsigned char c : line) {
        const unsigned char code = signGlyphCode(advance, c);
        const float step = advance[code];
        if (code != ' ' && step > 1.0f) {
            const float glyph = step - 1.0f;
            const float column = static_cast<float>(code % 16);
            const float row = static_cast<float>(code / 16);
            const float corners[4][3] = {{x, y + 8.0f * scale, 0.0f},
                                         {x + glyph * scale, y + 8.0f * scale, 0.0f},
                                         {x + glyph * scale, y, 0.0f}, {x, y, 0.0f}};
            signPushQuad(out, corners, column / 16.0f, row / 16.0f,
                         (column + glyph / 8.0f) / 16.0f, (row + 1.0f) / 16.0f, color);
        }
        x += step * scale;
    }
}

// The screen of the editor: the world dimmed, a big board with the four lines and a blinking
// caret on the line that is being typed.
inline void appendSignEditor(std::vector<float>& out, int width, int height,
                             const SignEditState& state, double time, const float* advance) {
    constexpr float dim[4] = {0.0f, 0.0f, 0.0f, 0.55f};
    constexpr float border[4] = {0.25f, 0.17f, 0.08f, 1.0f};
    constexpr float wood[4] = {0.77f, 0.62f, 0.38f, 1.0f};
    constexpr float ink[4] = {0.04f, 0.04f, 0.04f, 1.0f};
    constexpr float white[4] = {1.0f, 1.0f, 1.0f, 1.0f};
    constexpr float grey[4] = {0.75f, 0.75f, 0.75f, 1.0f};
    const float w = static_cast<float>(width);
    const float h = static_cast<float>(height);
    signPushRect(out, 0.0f, 0.0f, w, h, dim);

    const float unit = std::fmax(2.0f, std::floor(h / 130.0f));
    const float boardW = 96.0f * unit;
    const float boardH = 48.0f * unit;
    const float boardX = std::floor((w - boardW) * 0.5f);
    const float boardY = std::floor(h * 0.40f - boardH * 0.5f);
    signPushRect(out, boardX - unit, boardY - unit, boardW + 2.0f * unit, boardH + 2.0f * unit, border);
    signPushRect(out, boardX, boardY, boardW, boardH, wood);

    const std::string title = "Edit sign message";
    const float titleScale = unit * 0.75f;
    appendSignScreenText(out, advance, title,
                         std::floor((w - signLineWidth(advance, title) * titleScale) * 0.5f),
                         boardY - 16.0f * titleScale, titleScale, white);
    for (int lineIndex = 0; lineIndex < SignLineCount; ++lineIndex) {
        const std::string& line = state.text.lines[static_cast<std::size_t>(lineIndex)];
        const float lineWidth = signLineWidth(advance, line);
        const float lineX = std::floor(boardX + (boardW - lineWidth * unit) * 0.5f);
        const float lineY = boardY + (4.0f + 10.0f * static_cast<float>(lineIndex)) * unit;
        appendSignScreenText(out, advance, line, lineX, lineY, unit, ink);
        if (lineIndex == state.line && std::fmod(time, 1.0) < 0.5) {
            const float caretX = line.empty() ? lineX : lineX + (lineWidth + 1.0f) * unit;
            signPushRect(out, caretX, lineY, unit, 8.0f * unit, ink);
        }
    }
    const std::string hint = "Enter: next line     Esc: done";
    const float hintScale = unit * 0.6f;
    appendSignScreenText(out, advance, hint,
                         std::floor((w - signLineWidth(advance, hint) * hintScale) * 0.5f),
                         boardY + boardH + 10.0f * hintScale, hintScale, grey);
}
'''
new_files["SignRenderer.hpp"] = r'''#pragma once
// WOOD_SIGN_TEXT: draws the text of the signs in the world and the screen of the editor.
// It has its own small shader; the quads come from SignText.hpp. The OpenGL state it touches is
// put back when it is done.
#include "Math.hpp"
#include "Sign.hpp"
#include "SignText.hpp"
#include "UiAssets.hpp"
#include "World.hpp"

#include <GL/glew.h>

#include <iostream>
#include <vector>

class SignRenderer {
public:
    SignRenderer() = default;
    ~SignRenderer() { clear(); }
    SignRenderer(const SignRenderer&) = delete;
    SignRenderer& operator=(const SignRenderer&) = delete;

    bool initialize() {
        clear();
        program = createProgram();
        if (program == 0) return false;
        glGenVertexArrays(1, &vao);
        glGenBuffers(1, &vbo);
        glBindVertexArray(vao);
        glBindBuffer(GL_ARRAY_BUFFER, vbo);
        const GLsizei stride = SignVertexFloats * static_cast<GLsizei>(sizeof(float));
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, stride, nullptr);
        glEnableVertexAttribArray(0);
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<const void*>(3 * sizeof(float)));
        glEnableVertexAttribArray(1);
        glVertexAttribPointer(2, 4, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<const void*>(5 * sizeof(float)));
        glEnableVertexAttribArray(2);
        glBindVertexArray(0);
        glBindBuffer(GL_ARRAY_BUFFER, 0);
        return true;
    }

    void clear() {
        if (vbo != 0) glDeleteBuffers(1, &vbo);
        if (vao != 0) glDeleteVertexArrays(1, &vao);
        if (program != 0) glDeleteProgram(program);
        vbo = 0;
        vao = 0;
        program = 0;
    }

    bool isValid() const { return program != 0 && vao != 0 && vbo != 0; }

    // The width table of the font as a plain array (256 entries).
    static void fontTable(const UiAssets& assets, float* table) {
        for (int code = 0; code < 256; ++code) {
            table[code] = assets.advance[code];
        }
    }

    // The text of the signs within 32 blocks of `camera`. A sign whose block is gone is forgotten.
    void drawWorldText(const World& world, SignManager& signs, const UiAssets& assets,
                       const Mat4& projection, const Mat4& view, Vec3 camera) {
        if (!isValid() || !assets.hasFont() || signs.all().empty()) return;
        float table[256];
        fontTable(assets, table);
        constexpr float radius = 32.0f;
        std::vector<float> vertices;
        std::vector<SignKey> gone;
        for (const auto& entry : signs.all()) {
            const SignKey& key = entry.first;
            const float dx = static_cast<float>(key.x) + 0.5f - camera.x;
            const float dy = static_cast<float>(key.y) + 0.5f - camera.y;
            const float dz = static_cast<float>(key.z) + 0.5f - camera.z;
            if (dx * dx + dy * dy + dz * dz > radius * radius) continue;
            Block block = Block::Air;
            if (!world.tryGetBlockAtWorld(key.x, key.y, key.z, block)) continue;   // not loaded
            if (!isSignBlock(block)) {
                gone.push_back(key);
                continue;
            }
            appendSignWorldText(vertices, key, block, entry.second, table);
        }
        for (const SignKey& key : gone) signs.erase(key.x, key.y, key.z);
        if (!vertices.empty()) draw(vertices, projection, view, assets.font, true);
    }

    // The editor screen over the world (pixels, 0 0 at the top left).
    void drawEditor(const UiAssets& assets, int width, int height, const SignEditState& state,
                    double time) {
        if (!isValid() || !assets.hasFont() || width <= 0 || height <= 0) return;
        float table[256];
        fontTable(assets, table);
        std::vector<float> vertices;
        appendSignEditor(vertices, width, height, state, time, table);
        Mat4 screen = Mat4::identity();
        const float w = static_cast<float>(width);
        const float h = static_cast<float>(height);
        screen.value = {2.0f / w, 0.0f, 0.0f, 0.0f,
                        0.0f, -2.0f / h, 0.0f, 0.0f,
                        0.0f, 0.0f, -1.0f, 0.0f,
                        -1.0f, 1.0f, 0.0f, 1.0f};
        draw(vertices, screen, Mat4::identity(), assets.font, false);
    }

private:
    GLuint program{0};
    GLuint vao{0};
    GLuint vbo{0};

    static GLuint compile(GLenum type, const char* source) {
        const GLuint shader = glCreateShader(type);
        glShaderSource(shader, 1, &source, nullptr);
        glCompileShader(shader);
        GLint success = GL_FALSE;
        glGetShaderiv(shader, GL_COMPILE_STATUS, &success);
        if (success == GL_FALSE) {
            char message[1024]{};
            glGetShaderInfoLog(shader, sizeof(message), nullptr, message);
            std::cerr << "Sign text shader compilation failed: " << message << '\n';
            glDeleteShader(shader);
            return 0;
        }
        return shader;
    }

    static GLuint createProgram() {
        constexpr const char* vertexSource = R"(#version 330 core
layout (location = 0) in vec3 position;
layout (location = 1) in vec2 uv;
layout (location = 2) in vec4 color;
uniform mat4 projection;
uniform mat4 view;
out vec2 vUv;
out vec4 vColor;
void main() {
    vUv = uv;
    vColor = color;
    gl_Position = projection * view * vec4(position, 1.0);
})";
        constexpr const char* fragmentSource = R"(#version 330 core
in vec2 vUv;
in vec4 vColor;
uniform sampler2D font;
out vec4 fragmentColor;
void main() {
    // u < 0: a flat colour; otherwise a glyph of the font (only its shape counts)
    if (vUv.x >= 0.0 && texture(font, vUv).a < 0.5) discard;
    fragmentColor = vColor;
})";
        const GLuint vertex = compile(GL_VERTEX_SHADER, vertexSource);
        if (vertex == 0) return 0;
        const GLuint fragment = compile(GL_FRAGMENT_SHADER, fragmentSource);
        if (fragment == 0) {
            glDeleteShader(vertex);
            return 0;
        }
        const GLuint result = glCreateProgram();
        glAttachShader(result, vertex);
        glAttachShader(result, fragment);
        glLinkProgram(result);
        glDeleteShader(vertex);
        glDeleteShader(fragment);
        GLint success = GL_FALSE;
        glGetProgramiv(result, GL_LINK_STATUS, &success);
        if (success == GL_FALSE) {
            char message[1024]{};
            glGetProgramInfoLog(result, sizeof(message), nullptr, message);
            std::cerr << "Sign text shader linking failed: " << message << '\n';
            glDeleteProgram(result);
            return 0;
        }
        return result;
    }

    void draw(const std::vector<float>& vertices, const Mat4& projection, const Mat4& view,
              GLuint font, bool worldSpace) {
        GLint previousProgram = 0;
        GLint previousArrayBuffer = 0;
        GLint previousVertexArray = 0;
        GLint previousActiveTexture = 0;
        GLint previousTexture = 0;
        GLboolean previousDepthMask = GL_TRUE;
        glGetIntegerv(GL_CURRENT_PROGRAM, &previousProgram);
        glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &previousArrayBuffer);
        glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &previousVertexArray);
        glGetIntegerv(GL_ACTIVE_TEXTURE, &previousActiveTexture);
        glActiveTexture(GL_TEXTURE0);
        glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
        glGetBooleanv(GL_DEPTH_WRITEMASK, &previousDepthMask);
        const GLboolean depthTest = glIsEnabled(GL_DEPTH_TEST);
        const GLboolean blend = glIsEnabled(GL_BLEND);
        const GLboolean cull = glIsEnabled(GL_CULL_FACE);
        const GLboolean offset = glIsEnabled(GL_POLYGON_OFFSET_FILL);

        if (worldSpace) glEnable(GL_DEPTH_TEST); else glDisable(GL_DEPTH_TEST);
        glDepthMask(worldSpace ? GL_TRUE : GL_FALSE);
        glEnable(GL_BLEND);
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
        glDisable(GL_CULL_FACE);
        if (worldSpace) {
            glEnable(GL_POLYGON_OFFSET_FILL);
            glPolygonOffset(-1.0f, -1.0f);
        } else {
            glDisable(GL_POLYGON_OFFSET_FILL);
        }

        glUseProgram(program);
        glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE,
                           projection.value.data());
        glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE,
                           view.value.data());
        glUniform1i(glGetUniformLocation(program, "font"), 0);
        glBindTexture(GL_TEXTURE_2D, font);
        glBindVertexArray(vao);
        glBindBuffer(GL_ARRAY_BUFFER, vbo);
        glBufferData(GL_ARRAY_BUFFER,
                     static_cast<GLsizeiptr>(vertices.size() * sizeof(float)), vertices.data(),
                     GL_STREAM_DRAW);
        glDrawArrays(GL_TRIANGLES, 0, static_cast<GLsizei>(vertices.size() / SignVertexFloats));

        glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
        glActiveTexture(static_cast<GLenum>(previousActiveTexture));
        glBindBuffer(GL_ARRAY_BUFFER, static_cast<GLuint>(previousArrayBuffer));
        glBindVertexArray(static_cast<GLuint>(previousVertexArray));
        glUseProgram(static_cast<GLuint>(previousProgram));
        glDepthMask(previousDepthMask);
        if (depthTest == GL_FALSE) glDisable(GL_DEPTH_TEST); else glEnable(GL_DEPTH_TEST);
        if (blend == GL_FALSE) glDisable(GL_BLEND); else glEnable(GL_BLEND);
        if (cull == GL_FALSE) glDisable(GL_CULL_FACE); else glEnable(GL_CULL_FACE);
        if (offset == GL_FALSE) glDisable(GL_POLYGON_OFFSET_FILL); else glEnable(GL_POLYGON_OFFSET_FILL);
    }
};
'''

# ============================================================ main.cpp
rep("main.cpp", '#include "BlockShapes.hpp"   // WOOD_FENCES\n',
    '#include "BlockShapes.hpp"   // WOOD_FENCES\n'
    '#include "Sign.hpp"   // WOOD_SIGN_TEXT\n#include "SignRenderer.hpp"\n', "include")
rep("main.cpp", "bool chestOpen = false;\n",
    "bool chestOpen = false;\n"
    "bool signEditorOpen = false;   // WOOD_SIGN_TEXT: the sign editor is on the screen\n"
    "SignEditState signEdit;\n", "globals")
rep("main.cpp", "void characterCallback(GLFWwindow*, unsigned int codepoint) {\n",
    "void characterCallback(GLFWwindow*, unsigned int codepoint) {\n"
    "    if (signEditorOpen) {   // WOOD_SIGN_TEXT\n"
    "        signEditAppend(signEdit, codepoint);\n"
    "        return;\n"
    "    }\n", "characterCallback")
rep("main.cpp", "void mouseCallback(GLFWwindow*, double x, double y) {\n    if (inventoryOpen || craftingOpen) return;\n",
    "void mouseCallback(GLFWwindow*, double x, double y) {\n"
    "    if (inventoryOpen || craftingOpen || signEditorOpen) return;   // WOOD_SIGN_TEXT\n", "mouseCallback")
rep("main.cpp", "    if (inventoryOpen || craftingOpen || activeInventory == nullptr) return;\n",
    "    if (inventoryOpen || craftingOpen || signEditorOpen || activeInventory == nullptr) return;   // WOOD_SIGN_TEXT\n",
    "scrollCallback")

# every place that lets the player act on the world only while no screen is open
text = get("main.cpp")
gate = re.compile(r"!inventoryOpen\s*&&\s*!craftingOpen")
gates = len(gate.findall(text))
if gates < 10:
    fail("main.cpp", "screen gates", f"only {gates} places with '!inventoryOpen && !craftingOpen' (expected dozens)")
else:
    put("main.cpp", gate.sub("!inventoryOpen && !craftingOpen && !signEditorOpen", text))

rep("main.cpp", "    BlockOutline outline;\n",
    "    SignRenderer signRenderer;   // WOOD_SIGN_TEXT\n"
    "    if (!signRenderer.initialize()) {\n"
    "        std::cerr << \"Warning: the text of the signs cannot be drawn\\n\";\n"
    "    }\n"
    "    BlockOutline outline;\n", "signRenderer")
rep("main.cpp", "    ChestManager chests;\n",
    "    SignManager signs;   // WOOD_SIGN_TEXT\n"
    "    {\n"
    "        std::string signLoadError;\n"
    "        if (!loadSigns(worldDirectory, signs, signLoadError)) {\n"
    "            std::cerr << \"Could not load signs: \" << signLoadError << '\\n';\n"
    "        }\n"
    "    }\n"
    "    // The sign editor: `fresh` starts with an empty text, otherwise the text of the sign is edited.\n"
    "    const auto openSignEditor = [&](int signX, int signY, int signZ, bool fresh) {\n"
    "        signEdit = SignEditState{};\n"
    "        signEdit.x = signX;\n"
    "        signEdit.y = signY;\n"
    "        signEdit.z = signZ;\n"
    "        if (!fresh) {\n"
    "            if (const SignText* existing = signs.find(signX, signY, signZ)) {\n"
    "                signEdit.text = *existing;\n"
    "            }\n"
    "        }\n"
    "        signEdit.measure = [&uiAssets](const std::string& line) {\n"
    "            float table[256];\n"
    "            SignRenderer::fontTable(uiAssets, table);\n"
    "            return signLineWidth(table, line);\n"
    "        };\n"
    "        signEditorOpen = true;\n"
    "    };\n"
    "    const auto closeSignEditor = [&]() {\n"
    "        signs.set(signEdit.x, signEdit.y, signEdit.z, signEdit.text);\n"
    "        std::string signSaveError;\n"
    "        if (!saveSigns(worldDirectory, signs, signSaveError)) {\n"
    "            std::cerr << \"Could not save signs: \" << signSaveError << '\\n';\n"
    "        }\n"
    "        signEditorOpen = false;\n"
    "        signEdit = SignEditState{};\n"
    "        firstMouse = true;\n"
    "    };\n"
    "    ChestManager chests;\n", "signs + editor")

# keys of the editor, Escape, and the hotkeys that must not fire while typing
rep("main.cpp", "        const bool escapeKeyDown = glfwGetKey(window, GLFW_KEY_ESCAPE) == GLFW_PRESS;\n",
    "        // WOOD_SIGN_TEXT: Backspace, Enter and the arrows of the sign editor (the letters come\n"
    "        // from characterCallback).\n"
    "        if (signEditorOpen) {\n"
    "            static bool signBackspaceWasDown = false;\n"
    "            static bool signEnterWasDown = false;\n"
    "            static bool signUpWasDown = false;\n"
    "            static bool signDownWasDown = false;\n"
    "            const bool signBackspaceDown = glfwGetKey(window, GLFW_KEY_BACKSPACE) == GLFW_PRESS;\n"
    "            const bool signEnterDown = glfwGetKey(window, GLFW_KEY_ENTER) == GLFW_PRESS\n"
    "                || glfwGetKey(window, GLFW_KEY_KP_ENTER) == GLFW_PRESS;\n"
    "            const bool signUpDown = glfwGetKey(window, GLFW_KEY_UP) == GLFW_PRESS;\n"
    "            const bool signDownDown = glfwGetKey(window, GLFW_KEY_DOWN) == GLFW_PRESS;\n"
    "            if (signBackspaceDown && !signBackspaceWasDown) signEditBackspace(signEdit);\n"
    "            if (signUpDown && !signUpWasDown) signEditMove(signEdit, -1);\n"
    "            if (signDownDown && !signDownWasDown) signEditMove(signEdit, 1);\n"
    "            const bool finishEditing =\n"
    "                signEnterDown && !signEnterWasDown && signEditEnter(signEdit);\n"
    "            signBackspaceWasDown = signBackspaceDown;\n"
    "            signEnterWasDown = signEnterDown;\n"
    "            signUpWasDown = signUpDown;\n"
    "            signDownWasDown = signDownDown;\n"
    "            if (finishEditing) closeSignEditor();\n"
    "        }\n"
    "        const bool escapeKeyDown = glfwGetKey(window, GLFW_KEY_ESCAPE) == GLFW_PRESS;\n", "editor keys")
rep("main.cpp", "        const bool typingSearch = recipeBook.searchFocused;\n",
    "        const bool typingSearch = recipeBook.searchFocused || signEditorOpen;   // WOOD_SIGN_TEXT\n",
    "typingSearch")
rep("main.cpp",
    "            if (typingSearch) recipeBook.searchFocused = false;\n            else if (inventoryOpen || craftingOpen) closeScreens();\n",
    "            if (signEditorOpen) closeSignEditor();   // WOOD_SIGN_TEXT\n"
    "            else if (typingSearch) recipeBook.searchFocused = false;\n"
    "            else if (inventoryOpen || craftingOpen) closeScreens();\n", "escape")

# open the editor: after placing a sign, and on a right click on a sign
rep("main.cpp",
    "                    if (placeSign(world, inventory, target, camera.forward())) {\n"
    "                        soundManager.playPlace(Block::Wood);\n",
    "                    if (placeSign(world, inventory, target, camera.forward())) {\n"
    "                        soundManager.playPlace(Block::Wood);\n"
    "                        // WOOD_SIGN_TEXT: the editor opens on the new sign\n"
    "                        BlockPosition signCell = target.placement;\n"
    "                        Block placedSign = Block::Air;\n"
    "                        if (!world.tryGetBlockAtWorld(signCell.x, signCell.y, signCell.z, placedSign)\n"
    "                            || !isSignBlock(placedSign)) {\n"
    "                            signCell = target.block;   // it replaced a plant\n"
    "                        }\n"
    "                        openSignEditor(signCell.x, signCell.y, signCell.z, true);\n", "open after placing")
rep("main.cpp", "            } else if (isFenceGateBlock(target.blockType)) {   // WOOD_FENCES\n",
    "            } else if (isSignBlock(target.blockType)) {   // WOOD_SIGN_TEXT\n"
    "                openSignEditor(target.block.x, target.block.y, target.block.z, false);\n"
    "            } else if (isFenceGateBlock(target.blockType)) {   // WOOD_FENCES\n", "open on a click")

# drawing, saving, cleaning up
rep("main.cpp", '            entityManager.draw(program);\n            debugOverlay.passMark("items+mobs");\n',
    "            entityManager.draw(program);\n"
    "            signRenderer.drawWorldText(world, signs, uiAssets, projection, view,\n"
    "                                       camera.position);   // WOOD_SIGN_TEXT\n"
    '            debugOverlay.passMark("items+mobs");\n', "world text")
rep("main.cpp", '            debugOverlay.passMark("hud");\n',
    "            if (signEditorOpen) {   // WOOD_SIGN_TEXT\n"
    "                signRenderer.drawEditor(uiAssets, width, height, signEdit, glfwGetTime());\n"
    "            }\n"
    '            debugOverlay.passMark("hud");\n', "editor screen")
rep("main.cpp",
    "    {\n        std::string chestSaveError;\n        if (!saveChests(worldDirectory, chests, chestSaveError)) {\n",
    "    {\n        // WOOD_SIGN_TEXT: a sign that is still being edited keeps what was typed\n"
    "        if (signEditorOpen) signs.set(signEdit.x, signEdit.y, signEdit.z, signEdit.text);\n"
    "        std::string signSaveError;\n"
    "        if (!saveSigns(worldDirectory, signs, signSaveError)) {\n"
    "            std::cerr << \"Could not save signs: \" << signSaveError << '\\n';\n"
    "        }\n"
    "    }\n"
    "    {\n        std::string chestSaveError;\n        if (!saveChests(worldDirectory, chests, chestSaveError)) {\n", "save")
rep("main.cpp", "    outline.clear();\n    entityManager.clear();\n",
    "    outline.clear();\n    signRenderer.clear();   // WOOD_SIGN_TEXT\n    entityManager.clear();\n", "cleanup")

# ============================================================ check, then write
if failures:
    print("NOTHING WAS CHANGED. These places were not found as expected:\n")
    for line in failures:
        print("  " + line)
    print("\nSend me the lines around them and I will adjust the script.")
    sys.exit(1)
for name, text in files.items():
    path = src / name
    shutil.copyfile(path, str(path) + ".before_sign_text")
    path.write_text(text, encoding="utf-8")
for name, text in new_files.items():
    (src / name).write_text(text, encoding="utf-8")
print("Done. Patched: " + ", ".join(sorted(files)))
print("New files: " + ", ".join(sorted(new_files)))
print("Backups: <file>.before_sign_text")
print("Screen gates changed in main.cpp: %d" % gates)
