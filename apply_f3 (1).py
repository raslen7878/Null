#!/usr/bin/env python3
"""apply_f3.py - an F3 debug screen, like Minecraft's.

Press F3 in game to show / hide it. Left side: FPS and frame time, XYZ, block and chunk
coordinates, facing, biome, surface height, the block you look at, day/night, world seed,
entities, dropped items, queued water updates, camera mode. Right side: OpenGL version, GPU,
window size and render distance.

It needs no asset and no other project file: the new header src/DebugOverlay.hpp has its own
pixel font and shader (a few ms of work only while F3 is on). main.cpp gets small edits.

Run from the project root:
    python3 apply_f3.py
    python3 apply_f3.py --undo
Backup: src/main.cpp.before_f3 (undo also removes src/DebugOverlay.hpp)
"""
import argparse
import shutil
import sys
from pathlib import Path

MARKER = "DEBUG_F3"

HEADER = r'''#pragma once

// DEBUG_F3: the F3 debug screen.
//
// Self-contained: its own 5x7 pixel font (turned into a small texture at startup), its own
// shader and its own buffers, so it does not depend on InventoryUI or any asset file.
// Needs an OpenGL 3.3 core context. Call draw() only while the context is current, and
// clear() before the context is destroyed.

#include <GL/glew.h>

#include <algorithm>
#include <array>
#include <cstdarg>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>

class DebugOverlay {
public:
    // printf into a std::string.
#if defined(__GNUC__)
    __attribute__((format(printf, 1, 2)))
#endif
    static std::string format(const char* pattern, ...) {
        char text[256];
        va_list arguments;
        va_start(arguments, pattern);
        std::vsnprintf(text, sizeof(text), pattern, arguments);
        va_end(arguments);
        return std::string(text);
    }

    // Call once per frame while the screen is shown, with the current time in seconds.
    void tick(double now) {
        if (windowStart < 0.0) windowStart = now;
        ++windowFrames;
        const double elapsed = now - windowStart;
        if (elapsed >= 0.5) {
            shownFps = static_cast<float>(windowFrames / elapsed);
            shownFrameMs = static_cast<float>(1000.0 * elapsed / windowFrames);
            windowStart = now;
            windowFrames = 0;
        }
    }
    float fps() const { return shownFps; }
    float frameMilliseconds() const { return shownFrameMs; }

    void clear() {
        if (vbo != 0) glDeleteBuffers(1, &vbo);
        if (vao != 0) glDeleteVertexArrays(1, &vao);
        if (texture != 0) glDeleteTextures(1, &texture);
        if (program != 0) glDeleteProgram(program);
        vbo = 0;
        vao = 0;
        texture = 0;
        program = 0;
        failed = false;
    }

    void draw(int width, int height, const std::vector<std::string>& left,
              const std::vector<std::string>& right) {
        if (width <= 0 || height <= 0 || failed) return;

        GLint previousProgram = 0;
        GLint previousVao = 0;
        GLint previousArrayBuffer = 0;
        GLint previousActiveTexture = GL_TEXTURE0;
        GLint previousTexture = 0;
        GLint previousBlendSrcRgb = GL_SRC_ALPHA;
        GLint previousBlendDstRgb = GL_ONE_MINUS_SRC_ALPHA;
        GLint previousBlendSrcAlpha = GL_SRC_ALPHA;
        GLint previousBlendDstAlpha = GL_ONE_MINUS_SRC_ALPHA;
        glGetIntegerv(GL_CURRENT_PROGRAM, &previousProgram);
        glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &previousVao);
        glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &previousArrayBuffer);
        glGetIntegerv(GL_ACTIVE_TEXTURE, &previousActiveTexture);
        glActiveTexture(GL_TEXTURE0);
        glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
        glGetIntegerv(GL_BLEND_SRC_RGB, &previousBlendSrcRgb);
        glGetIntegerv(GL_BLEND_DST_RGB, &previousBlendDstRgb);
        glGetIntegerv(GL_BLEND_SRC_ALPHA, &previousBlendSrcAlpha);
        glGetIntegerv(GL_BLEND_DST_ALPHA, &previousBlendDstAlpha);
        const GLboolean depthWasEnabled = glIsEnabled(GL_DEPTH_TEST);
        const GLboolean cullWasEnabled = glIsEnabled(GL_CULL_FACE);
        const GLboolean blendWasEnabled = glIsEnabled(GL_BLEND);

        if (program == 0 && !initialize()) failed = true;
        if (!failed) {
            const std::vector<float> vertices = buildGeometry(width, height, left, right);
            if (!vertices.empty()) {
                glDisable(GL_DEPTH_TEST);
                glDisable(GL_CULL_FACE);
                glEnable(GL_BLEND);
                glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
                glUseProgram(program);
                glUniform2f(screenLocation, static_cast<float>(width),
                            static_cast<float>(height));
                glUniform1i(fontLocation, 0);
                glBindTexture(GL_TEXTURE_2D, texture);
                glBindVertexArray(vao);
                glBindBuffer(GL_ARRAY_BUFFER, vbo);
                glBufferData(GL_ARRAY_BUFFER,
                             static_cast<GLsizeiptr>(vertices.size() * sizeof(float)),
                             vertices.data(), GL_STREAM_DRAW);
                glDrawArrays(GL_TRIANGLES, 0,
                             static_cast<GLsizei>(vertices.size() / FloatsPerVertex));
            }
        }

        glBindBuffer(GL_ARRAY_BUFFER, static_cast<GLuint>(previousArrayBuffer));
        glBindVertexArray(static_cast<GLuint>(previousVao));
        glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
        glActiveTexture(static_cast<GLenum>(previousActiveTexture));
        glUseProgram(static_cast<GLuint>(previousProgram));
        glBlendFuncSeparate(static_cast<GLenum>(previousBlendSrcRgb),
                            static_cast<GLenum>(previousBlendDstRgb),
                            static_cast<GLenum>(previousBlendSrcAlpha),
                            static_cast<GLenum>(previousBlendDstAlpha));
        if (depthWasEnabled) glEnable(GL_DEPTH_TEST); else glDisable(GL_DEPTH_TEST);
        if (cullWasEnabled) glEnable(GL_CULL_FACE); else glDisable(GL_CULL_FACE);
        if (blendWasEnabled) glEnable(GL_BLEND); else glDisable(GL_BLEND);
    }

    // ---- GL-free parts (also used by the tests) ----------------------------------------

    static constexpr int FloatsPerVertex = 8;   // x, y, u, v, r, g, b, a
    static constexpr int AtlasColumns = 16;
    static constexpr int CellWidth = 6;         // 5 pixel columns + 1 blank
    static constexpr int CellHeight = 8;        // 7 pixel rows + 1 blank
    static constexpr int GlyphCount = 95;       // ASCII 32..126
    static constexpr int WhiteCell = GlyphCount;
    static constexpr int AtlasRows = (GlyphCount + 1 + AtlasColumns - 1) / AtlasColumns;
    static constexpr int AtlasWidth = AtlasColumns * CellWidth;
    static constexpr int AtlasHeight = AtlasRows * CellHeight;

    // One byte per texel (255 = ink). The last cell is solid, for the dark background.
    static std::vector<unsigned char> buildAtlas() {
        std::vector<unsigned char> pixels(static_cast<std::size_t>(AtlasWidth) * AtlasHeight, 0);
        for (int cell = 0; cell <= GlyphCount; ++cell) {
            const int originX = (cell % AtlasColumns) * CellWidth;
            const int originY = (cell / AtlasColumns) * CellHeight;
            for (int row = 0; row < CellHeight; ++row) {
                for (int column = 0; column < CellWidth; ++column) {
                    bool ink = false;
                    if (cell == WhiteCell) {
                        ink = true;
                    } else if (column < 5 && row < 7) {
                        ink = ((font()[static_cast<std::size_t>(cell) * 5 + column] >> row) & 1) != 0;
                    }
                    pixels[static_cast<std::size_t>(originY + row) * AtlasWidth
                           + static_cast<std::size_t>(originX + column)] = ink ? 255 : 0;
                }
            }
        }
        return pixels;
    }

    // Triangles for the whole screen: backgrounds first, then the text shadows, then the text.
    static std::vector<float> buildGeometry(int width, int height,
                                            const std::vector<std::string>& left,
                                            const std::vector<std::string>& right) {
        std::vector<float> out;
        if (width <= 0 || height <= 0) return out;
        const int scale = std::max(1, (height + 150) / 300);
        const int pitch = 9 * scale;
        const int margin = 2 * scale;

        struct Line {
            const std::string* text;
            int x;
            int y;
        };
        std::vector<Line> lines;
        for (std::size_t index = 0; index < left.size(); ++index) {
            lines.push_back({&left[index], margin, margin + static_cast<int>(index) * pitch});
        }
        for (std::size_t index = 0; index < right.size(); ++index) {
            const int textWidth = static_cast<int>(right[index].size()) * CellWidth * scale;
            lines.push_back({&right[index], width - margin - textWidth,
                             margin + static_cast<int>(index) * pitch});
        }

        const float backgroundColor[4] = {0.31f, 0.31f, 0.31f, 0.56f};
        for (const Line& line : lines) {
            if (line.text->empty()) continue;
            const int textWidth = static_cast<int>(line.text->size()) * CellWidth * scale;
            appendCell(out, WhiteCell, static_cast<float>(line.x - scale),
                       static_cast<float>(line.y - scale),
                       static_cast<float>(textWidth + scale), static_cast<float>(pitch),
                       backgroundColor);
        }
        const float shadowColor[4] = {0.24f, 0.24f, 0.24f, 1.0f};
        const float textColor[4] = {0.88f, 0.88f, 0.88f, 1.0f};
        for (int pass = 0; pass < 2; ++pass) {
            const float* color = pass == 0 ? shadowColor : textColor;
            const int offset = pass == 0 ? scale : 0;
            for (const Line& line : lines) {
                int x = line.x + offset;
                for (const char character : *line.text) {
                    int glyph = static_cast<unsigned char>(character) - 32;
                    if (glyph < 0 || glyph >= GlyphCount) glyph = '?' - 32;
                    if (character != ' ') {
                        appendCell(out, glyph, static_cast<float>(x),
                                   static_cast<float>(line.y + offset),
                                   static_cast<float>(CellWidth * scale),
                                   static_cast<float>(CellHeight * scale), color);
                    }
                    x += CellWidth * scale;
                }
            }
        }
        return out;
    }

private:
    GLuint program{0};
    GLuint vao{0};
    GLuint vbo{0};
    GLuint texture{0};
    GLint screenLocation{-1};
    GLint fontLocation{-1};
    bool failed{false};
    double windowStart{-1.0};
    int windowFrames{0};
    float shownFps{0.0f};
    float shownFrameMs{0.0f};

    static void appendCell(std::vector<float>& out, int cell, float x, float y, float width,
                           float height, const float color[4]) {
        const float u0 = static_cast<float>((cell % AtlasColumns) * CellWidth) / AtlasWidth;
        const float v0 = static_cast<float>((cell / AtlasColumns) * CellHeight) / AtlasHeight;
        const float u1 = u0 + static_cast<float>(CellWidth) / AtlasWidth;
        const float v1 = v0 + static_cast<float>(CellHeight) / AtlasHeight;
        const float corners[6][4] = {
            {x, y, u0, v0},          {x + width, y, u1, v0},          {x + width, y + height, u1, v1},
            {x, y, u0, v0},          {x + width, y + height, u1, v1}, {x, y + height, u0, v1}};
        for (const auto& corner : corners) {
            out.insert(out.end(), {corner[0], corner[1], corner[2], corner[3],
                                   color[0], color[1], color[2], color[3]});
        }
    }

    // The classic 5x7 ASCII font: 5 columns per glyph, bit 0 = top row. ASCII 32..126.
    static const std::array<unsigned char, GlyphCount * 5>& font() {
        static const std::array<unsigned char, GlyphCount * 5> table = {{
            0x00, 0x00, 0x00, 0x00, 0x00,   // space
            0x00, 0x00, 0x5F, 0x00, 0x00,   // !
            0x00, 0x07, 0x00, 0x07, 0x00,   // "
            0x14, 0x7F, 0x14, 0x7F, 0x14,   // #
            0x24, 0x2A, 0x7F, 0x2A, 0x12,   // $
            0x23, 0x13, 0x08, 0x64, 0x62,   // %
            0x36, 0x49, 0x55, 0x22, 0x50,   // &
            0x00, 0x05, 0x03, 0x00, 0x00,   // '
            0x00, 0x1C, 0x22, 0x41, 0x00,   // (
            0x00, 0x41, 0x22, 0x1C, 0x00,   // )
            0x14, 0x08, 0x3E, 0x08, 0x14,   // *
            0x08, 0x08, 0x3E, 0x08, 0x08,   // +
            0x00, 0x50, 0x30, 0x00, 0x00,   // ,
            0x08, 0x08, 0x08, 0x08, 0x08,   // -
            0x00, 0x60, 0x60, 0x00, 0x00,   // .
            0x20, 0x10, 0x08, 0x04, 0x02,   // /
            0x3E, 0x51, 0x49, 0x45, 0x3E,   // 0
            0x00, 0x42, 0x7F, 0x40, 0x00,   // 1
            0x42, 0x61, 0x51, 0x49, 0x46,   // 2
            0x21, 0x41, 0x45, 0x4B, 0x31,   // 3
            0x18, 0x14, 0x12, 0x7F, 0x10,   // 4
            0x27, 0x45, 0x45, 0x45, 0x39,   // 5
            0x3C, 0x4A, 0x49, 0x49, 0x30,   // 6
            0x01, 0x71, 0x09, 0x05, 0x03,   // 7
            0x36, 0x49, 0x49, 0x49, 0x36,   // 8
            0x06, 0x49, 0x49, 0x29, 0x1E,   // 9
            0x00, 0x36, 0x36, 0x00, 0x00,   // :
            0x00, 0x56, 0x36, 0x00, 0x00,   // ;
            0x08, 0x14, 0x22, 0x41, 0x00,   // <
            0x14, 0x14, 0x14, 0x14, 0x14,   // =
            0x00, 0x41, 0x22, 0x14, 0x08,   // >
            0x02, 0x01, 0x51, 0x09, 0x06,   // ?
            0x32, 0x49, 0x79, 0x41, 0x3E,   // @
            0x7E, 0x11, 0x11, 0x11, 0x7E,   // A
            0x7F, 0x49, 0x49, 0x49, 0x36,   // B
            0x3E, 0x41, 0x41, 0x41, 0x22,   // C
            0x7F, 0x41, 0x41, 0x22, 0x1C,   // D
            0x7F, 0x49, 0x49, 0x49, 0x41,   // E
            0x7F, 0x09, 0x09, 0x09, 0x01,   // F
            0x3E, 0x41, 0x49, 0x49, 0x7A,   // G
            0x7F, 0x08, 0x08, 0x08, 0x7F,   // H
            0x00, 0x41, 0x7F, 0x41, 0x00,   // I
            0x20, 0x40, 0x41, 0x3F, 0x01,   // J
            0x7F, 0x08, 0x14, 0x22, 0x41,   // K
            0x7F, 0x40, 0x40, 0x40, 0x40,   // L
            0x7F, 0x02, 0x0C, 0x02, 0x7F,   // M
            0x7F, 0x04, 0x08, 0x10, 0x7F,   // N
            0x3E, 0x41, 0x41, 0x41, 0x3E,   // O
            0x7F, 0x09, 0x09, 0x09, 0x06,   // P
            0x3E, 0x41, 0x51, 0x21, 0x5E,   // Q
            0x7F, 0x09, 0x19, 0x29, 0x46,   // R
            0x46, 0x49, 0x49, 0x49, 0x31,   // S
            0x01, 0x01, 0x7F, 0x01, 0x01,   // T
            0x3F, 0x40, 0x40, 0x40, 0x3F,   // U
            0x1F, 0x20, 0x40, 0x20, 0x1F,   // V
            0x3F, 0x40, 0x38, 0x40, 0x3F,   // W
            0x63, 0x14, 0x08, 0x14, 0x63,   // X
            0x07, 0x08, 0x70, 0x08, 0x07,   // Y
            0x61, 0x51, 0x49, 0x45, 0x43,   // Z
            0x00, 0x7F, 0x41, 0x41, 0x00,   // [
            0x02, 0x04, 0x08, 0x10, 0x20,   // backslash
            0x00, 0x41, 0x41, 0x7F, 0x00,   // ]
            0x04, 0x02, 0x01, 0x02, 0x04,   // ^
            0x40, 0x40, 0x40, 0x40, 0x40,   // _
            0x00, 0x01, 0x02, 0x04, 0x00,   // `
            0x20, 0x54, 0x54, 0x54, 0x78,   // a
            0x7F, 0x48, 0x44, 0x44, 0x38,   // b
            0x38, 0x44, 0x44, 0x44, 0x20,   // c
            0x38, 0x44, 0x44, 0x48, 0x7F,   // d
            0x38, 0x54, 0x54, 0x54, 0x18,   // e
            0x08, 0x7E, 0x09, 0x01, 0x02,   // f
            0x08, 0x14, 0x54, 0x54, 0x3C,   // g
            0x7F, 0x08, 0x04, 0x04, 0x78,   // h
            0x00, 0x44, 0x7D, 0x40, 0x00,   // i
            0x20, 0x40, 0x44, 0x3D, 0x00,   // j
            0x00, 0x7F, 0x10, 0x28, 0x44,   // k
            0x00, 0x41, 0x7F, 0x40, 0x00,   // l
            0x7C, 0x04, 0x18, 0x04, 0x78,   // m
            0x7C, 0x08, 0x04, 0x04, 0x78,   // n
            0x38, 0x44, 0x44, 0x44, 0x38,   // o
            0x7C, 0x14, 0x14, 0x14, 0x08,   // p
            0x08, 0x14, 0x14, 0x18, 0x7C,   // q
            0x7C, 0x08, 0x04, 0x04, 0x08,   // r
            0x48, 0x54, 0x54, 0x54, 0x20,   // s
            0x04, 0x3F, 0x44, 0x40, 0x20,   // t
            0x3C, 0x40, 0x40, 0x20, 0x7C,   // u
            0x1C, 0x20, 0x40, 0x20, 0x1C,   // v
            0x3C, 0x40, 0x30, 0x40, 0x3C,   // w
            0x44, 0x28, 0x10, 0x28, 0x44,   // x
            0x0C, 0x50, 0x50, 0x50, 0x3C,   // y
            0x44, 0x64, 0x54, 0x4C, 0x44,   // z
            0x00, 0x08, 0x36, 0x41, 0x00,   // {
            0x00, 0x00, 0x7F, 0x00, 0x00,   // |
            0x00, 0x41, 0x36, 0x08, 0x00,   // }
            0x10, 0x08, 0x08, 0x10, 0x08    // ~
        }};
        return table;
    }

    static GLuint compile(GLenum kind, const char* source) {
        const GLuint shader = glCreateShader(kind);
        glShaderSource(shader, 1, &source, nullptr);
        glCompileShader(shader);
        GLint ok = 0;
        glGetShaderiv(shader, GL_COMPILE_STATUS, &ok);
        if (ok == GL_FALSE) {
            char log[512];
            glGetShaderInfoLog(shader, sizeof(log), nullptr, log);
            std::fprintf(stderr, "DebugOverlay shader error: %s\n", log);
            glDeleteShader(shader);
            return 0;
        }
        return shader;
    }

    bool initialize() {
        constexpr const char* vertexSource = R"(#version 330 core
layout(location = 0) in vec2 aPosition;
layout(location = 1) in vec2 aUv;
layout(location = 2) in vec4 aColor;
uniform vec2 uScreen;
out vec2 vUv;
out vec4 vColor;
void main() {
    vUv = aUv;
    vColor = aColor;
    gl_Position = vec4(aPosition.x / uScreen.x * 2.0 - 1.0,
                       1.0 - aPosition.y / uScreen.y * 2.0, 0.0, 1.0);
}
)";
        constexpr const char* fragmentSource = R"(#version 330 core
in vec2 vUv;
in vec4 vColor;
uniform sampler2D uFont;
out vec4 fragColor;
void main() {
    fragColor = vec4(vColor.rgb, vColor.a * texture(uFont, vUv).r);
}
)";
        const GLuint vertex = compile(GL_VERTEX_SHADER, vertexSource);
        const GLuint fragment = compile(GL_FRAGMENT_SHADER, fragmentSource);
        if (vertex == 0 || fragment == 0) {
            if (vertex != 0) glDeleteShader(vertex);
            if (fragment != 0) glDeleteShader(fragment);
            return false;
        }
        program = glCreateProgram();
        glAttachShader(program, vertex);
        glAttachShader(program, fragment);
        glLinkProgram(program);
        glDeleteShader(vertex);
        glDeleteShader(fragment);
        GLint linked = 0;
        glGetProgramiv(program, GL_LINK_STATUS, &linked);
        if (linked == GL_FALSE) {
            glDeleteProgram(program);
            program = 0;
            return false;
        }
        screenLocation = glGetUniformLocation(program, "uScreen");
        fontLocation = glGetUniformLocation(program, "uFont");

        const std::vector<unsigned char> atlas = buildAtlas();
        GLint previousAlignment = 4;
        glGetIntegerv(GL_UNPACK_ALIGNMENT, &previousAlignment);
        glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
        glGenTextures(1, &texture);
        glBindTexture(GL_TEXTURE_2D, texture);
        glTexImage2D(GL_TEXTURE_2D, 0, GL_R8, AtlasWidth, AtlasHeight, 0, GL_RED,
                     GL_UNSIGNED_BYTE, atlas.data());
        glPixelStorei(GL_UNPACK_ALIGNMENT, previousAlignment);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);

        glGenVertexArrays(1, &vao);
        glGenBuffers(1, &vbo);
        glBindVertexArray(vao);
        glBindBuffer(GL_ARRAY_BUFFER, vbo);
        const GLsizei stride = FloatsPerVertex * static_cast<GLsizei>(sizeof(float));
        glEnableVertexAttribArray(0);
        glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, stride, nullptr);
        glEnableVertexAttribArray(1);
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<void*>(2 * sizeof(float)));
        glEnableVertexAttribArray(2);
        glVertexAttribPointer(2, 4, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<void*>(4 * sizeof(float)));
        return true;
    }
};
'''

EDITS = []

EDITS.append(("include",
'#include "DayNightCycle.hpp"\n',
'#include "DayNightCycle.hpp"\n#include "DebugOverlay.hpp"   // DEBUG_F3\n'))

EDITS.append(("flags",
"    bool nightVisionKeyWasDown = false;\n",
"    bool nightVisionKeyWasDown = false;\n"
"    bool debugScreen = false;   // DEBUG_F3 (F3)\n"
"    bool debugKeyWasDown = false;\n"
"    DebugOverlay debugOverlay;\n"))

EDITS.append(("key",
"        nightVisionKeyWasDown = nightVisionKeyDown;\n",
"        nightVisionKeyWasDown = nightVisionKeyDown;\n"
"        // DEBUG_F3: F3 shows / hides the debug screen.\n"
"        const bool debugKeyDown = glfwGetKey(window, GLFW_KEY_F3) == GLFW_PRESS;\n"
"        if (debugKeyDown && !debugKeyWasDown && !typingSearch) debugScreen = !debugScreen;\n"
"        debugKeyWasDown = debugKeyDown;\n"))

DRAW = r'''            // DEBUG_F3: the F3 debug screen (own font and shader, see DebugOverlay.hpp).
            if (debugScreen) {
                debugOverlay.tick(now);
                const Vec3 feet = player.position();
                const Vec3 look = camera.forward();
                const int blockX = static_cast<int>(std::floor(feet.x));
                const int blockY = static_cast<int>(std::floor(feet.y));
                const int blockZ = static_cast<int>(std::floor(feet.z));
                const int chunkSize = static_cast<int>(Chunk::Size);
                const auto floorDivide = [](int value, int divisor) {
                    int quotient = value / divisor;
                    if (value % divisor != 0 && ((value < 0) != (divisor < 0))) --quotient;
                    return quotient;
                };
                const int chunkX = floorDivide(blockX, chunkSize);
                const int chunkZ = floorDivide(blockZ, chunkSize);
                const BiomeType biome = world.biomeAtWorld(blockX, blockZ);
                const char* biomeName = "Other";
                switch (biome) {
                    case BiomeType::Plains: biomeName = "Plains"; break;
                    case BiomeType::Forest: biomeName = "Forest"; break;
                    case BiomeType::FlowerForest: biomeName = "Flower Forest"; break;
                    case BiomeType::BirchForest: biomeName = "Birch Forest"; break;
                    case BiomeType::Taiga: biomeName = "Taiga"; break;
                    case BiomeType::OldGrowthTaiga: biomeName = "Old Growth Taiga"; break;
                    case BiomeType::SnowyTaiga: biomeName = "Snowy Taiga"; break;
                    case BiomeType::SnowyTundra: biomeName = "Snowy Tundra"; break;
                    case BiomeType::Desert: biomeName = "Desert"; break;
                    case BiomeType::Badlands: biomeName = "Badlands"; break;
                    case BiomeType::Savanna: biomeName = "Savanna"; break;
                    case BiomeType::Jungle: biomeName = "Jungle"; break;
                    case BiomeType::Meadow: biomeName = "Meadow"; break;
                    case BiomeType::Mountains: biomeName = "Mountains"; break;
                    case BiomeType::CherryGrove: biomeName = "Cherry Grove"; break;
                    default: break;
                }
                const char* facing = std::fabs(look.x) > std::fabs(look.z)
                    ? (look.x > 0.0f ? "east (+X)" : "west (-X)")
                    : (look.z > 0.0f ? "south (+Z)" : "north (-Z)");
                unsigned long long entityCount = 0;
                for (const auto& entity : entityManager.entities()) {
                    (void)entity;
                    ++entityCount;
                }
                std::vector<std::string> debugLeft;
                debugLeft.push_back(DebugOverlay::format("Mini Voxel (%.0f fps, %.1f ms)",
                                                         debugOverlay.fps(),
                                                         debugOverlay.frameMilliseconds()));
                debugLeft.push_back(DebugOverlay::format("XYZ: %.3f / %.3f / %.3f",
                                                         feet.x, feet.y, feet.z));
                debugLeft.push_back(DebugOverlay::format("Block: %d %d %d", blockX, blockY, blockZ));
                debugLeft.push_back(DebugOverlay::format(
                    "Chunk: %d %d in %d %d", chunkX, chunkZ,
                    blockX - chunkX * chunkSize, blockZ - chunkZ * chunkSize));
                debugLeft.push_back(DebugOverlay::format("Facing: %s (yaw %.1f, pitch %.1f)",
                                                         facing, camera.yaw, camera.pitch));
                debugLeft.push_back(DebugOverlay::format("Biome: %s (#%d)", biomeName,
                                                         static_cast<int>(biome)));
                debugLeft.push_back(DebugOverlay::format("Surface height: %d",
                                                         world.terrainHeightAt(blockX, blockZ)));
                if (hasTarget) {
                    const char* targetName = blockDisplayName(target.blockType);
                    debugLeft.push_back(DebugOverlay::format(
                        "Looking at: %s (%d %d %d), %.1f m", targetName != nullptr ? targetName : "?",
                        target.block.x, target.block.y, target.block.z, target.distance));
                } else {
                    debugLeft.push_back("Looking at: nothing");
                }
                debugLeft.push_back(DebugOverlay::format("Time: %s (phase %.2f)",
                                                         dayNight.isNight() ? "night" : "day",
                                                         dayNight.phase()));
                debugLeft.push_back(DebugOverlay::format(
                    "Entities: %llu   Dropped items: %llu", entityCount,
                    static_cast<unsigned long long>(droppedItems.items().size())));
                debugLeft.push_back(DebugOverlay::format(
                    "Water updates queued: %llu",
                    static_cast<unsigned long long>(waterFlow.pending())));
                debugLeft.push_back(DebugOverlay::format(
                    "Camera: %s   Night vision: %s", thirdPerson ? "third person" : "first person",
                    nightVision ? "on" : "off"));
                debugLeft.push_back(DebugOverlay::format(
                    "Seed: %llu", static_cast<unsigned long long>(world.seed())));
                const auto glText = [](GLenum name) {
                    const GLubyte* text = glGetString(name);
                    return std::string(text != nullptr ? reinterpret_cast<const char*>(text) : "?");
                };
                std::vector<std::string> debugRight;
                debugRight.push_back("OpenGL " + glText(GL_VERSION));
                debugRight.push_back(glText(GL_RENDERER));
                debugRight.push_back(DebugOverlay::format("Display: %dx%d", width, height));
                debugRight.push_back(DebugOverlay::format("Render distance: %d chunks",
                                                          static_cast<int>(World::RenderRadius)));
                debugOverlay.draw(width, height, debugLeft, debugRight);
            }
'''
EDITS.append(("draw", "            glfwSwapBuffers(window);\n", DRAW + "            glfwSwapBuffers(window);\n"))

EDITS.append(("clear",
"    inventoryUI.clear();\n    releaseUiAssets(uiAssets);\n",
"    inventoryUI.clear();\n    debugOverlay.clear();   // DEBUG_F3\n    releaseUiAssets(uiAssets);\n"))


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--undo", action="store_true")
    args = parser.parse_args()
    src = args.root.resolve() / "src"
    main_cpp = src / "main.cpp"
    header = src / "DebugOverlay.hpp"
    backup = src / "main.cpp.before_f3"

    if args.undo:
        if not backup.exists():
            print("Nothing to undo: no backup found.")
            return 1
        shutil.copy2(backup, main_cpp)
        if header.exists() and MARKER in header.read_text(encoding="utf-8"):
            header.unlink()
        print("main.cpp restored from", backup.name, "and DebugOverlay.hpp removed")
        return 0

    if not main_cpp.exists():
        print("src/main.cpp not found (run from the project root)")
        return 1
    text = main_cpp.read_text(encoding="utf-8")
    if MARKER in text:
        print("Already applied (use --undo first).")
        return 0
    for name, anchor, _ in EDITS:
        if text.count(anchor) != 1:
            print(f"NOTHING CHANGED: the anchor '{name}' was not found exactly once in "
                  "src/main.cpp. Send me src/main.cpp.")
            return 1
    for _, anchor, new in EDITS:
        text = text.replace(anchor, new)
    if not backup.exists():
        shutil.copy2(main_cpp, backup)
    header.write_text(HEADER, encoding="utf-8")
    main_cpp.write_text(text, encoding="utf-8")
    print("Done. Rebuild:  cmake --build build     (press F3 in game)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
