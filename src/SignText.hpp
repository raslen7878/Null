#pragma once
// WOOD_SIGN_TEXT: the quads of the text of the signs, as plain vertex data (no OpenGL here).
// A vertex is 9 floats: x, y, z, u, v, red, green, blue, alpha. u < 0 means a flat colour (no
// glyph). `advance` is the width table of the font (256 entries, glyph pixels, spacing included),
// the same one the rest of the interface uses; a glyph is 8 pixels high.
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
    for (const unsigned char c : line)
        width += advance[signGlyphCode(advance, c)];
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
    const float corners[4][3] = {
        {x, y + height, 0.0f}, {x + width, y + height, 0.0f}, {x + width, y, 0.0f}, {x, y, 0.0f}};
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
        if (line.empty())
            continue;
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
                if (text.glowing) { // GLOW_INK: a bright outline just behind the letter
                    constexpr float glow[4] = {0.55f, 1.0f, 0.9f, 1.0f};
                    constexpr float shift[4][2] = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};
                    for (const auto& offset : shift) {
                        float outline[4][3];
                        for (int corner = 0; corner < 4; ++corner) {
                            float worldX = 0.0f;
                            float worldZ = 0.0f;
                            signRotatePoint(steps, localX[sides[corner]] + offset[0] * unit,
                                            frontZ - 0.001f, worldX, worldZ);
                            outline[corner][0] = static_cast<float>(key.x) + worldX;
                            outline[corner][1] = static_cast<float>(key.y) + heights[corner] +
                                                 offset[1] * unit;
                            outline[corner][2] = static_cast<float>(key.z) + worldZ;
                        }
                        signPushQuad(out, outline, column / 16.0f, row / 16.0f,
                                     (column + glyph / 8.0f) / 16.0f, (row + 1.0f) / 16.0f, glow);
                    }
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
                                         {x + glyph * scale, y, 0.0f},
                                         {x, y, 0.0f}};
            signPushQuad(out, corners, column / 16.0f, row / 16.0f, (column + glyph / 8.0f) / 16.0f,
                         (row + 1.0f) / 16.0f, color);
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
    signPushRect(out, boardX - unit, boardY - unit, boardW + 2.0f * unit, boardH + 2.0f * unit,
                 border);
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
