#include "BitmapFont.hpp"

#include <cmath>
#include <iostream>
#include <string>
#include <vector>

namespace {

int failures = 0;

void check(bool condition, const char* message) {
    if (!condition) {
        std::cerr << "FAILED: " << message << '\n';
        ++failures;
    }
}

// A 128x128 font sheet with just three glyphs: 'E' five pixels wide, 'i' one
// pixel wide (at x = 2 of its cell), and a blank space.
std::vector<unsigned char> sheet() {
    std::vector<unsigned char> pixels(128u * 128u * 4u, 0);
    const auto light = [&pixels](int code, int x, int y) {
        const int px = (code % 16) * 8 + x;
        const int py = (code / 16) * 8 + y;
        const std::size_t index = (static_cast<std::size_t>(py) * 128u + static_cast<std::size_t>(px)) * 4u;
        pixels[index] = pixels[index + 1] = pixels[index + 2] = pixels[index + 3] = 255;
    };
    for (int y = 0; y < 7; ++y) light('E', 0, y);
    for (int x = 0; x < 5; ++x) {
        light('E', x, 0);
        light('E', x, 3);
        light('E', x, 6);
    }
    for (int y = 0; y < 7; ++y) light('i', 2, y);
    return pixels;
}

}

int main() {
    end_dim::BitmapFont font;
    check(!font.ready(), "a font is not ready before it is built");
    check(!font.build(std::vector<unsigned char>(100, 0), 10, 10), "a sheet that is not 16x16 cells is refused");
    check(font.build(sheet(), 128, 128) && font.ready(), "the sheet is accepted");

    check(font.advance('E') == 6.0f, "a five-pixel glyph advances six");
    check(font.advance('i') == 4.0f, "a glyph's width counts from the cell's left edge");
    check(font.advance(' ') == 4.0f, "a blank glyph is four wide");
    check(font.textWidth("Ei") == 6.0f + 4.0f - 1.0f, "no gap after the last character");
    check(font.textWidth("") == 0.0f, "no text, no width");

    // "E i": the space makes no quad but still moves the cursor.
    std::vector<end_dim::SkinVertex> quads;
    font.appendText(quads, "E i", 100.0f, 20.0f, 2.0f, 400, 200, 1.0f, 1.0f, 1.0f);
    check(quads.size() == 12u, "two visible characters make two quads");
    // First quad: starts at pixel x = 100 -> clip x = 100*2/400 - 1 = -0.5.
    float leftmost = 1.0f;
    float rightmost = -1.0f;
    for (std::size_t i = 0; i < 6; ++i) {
        leftmost = std::min(leftmost, quads[i].x);
        rightmost = std::max(rightmost, quads[i].x);
    }
    check(std::fabs(leftmost - (-0.5f)) < 1.0e-4f, "the text starts where it was asked to");
    // 'E' ink is 5 units * 2 px = 10 px wide = 0.05 in clip space.
    check(std::fabs((rightmost - leftmost) - 0.05f) < 1.0e-4f, "the glyph is cropped to its ink");
    // 'E' = code 69: column 5, row 4 -> u starts at 5/16.
    float smallestU = 1.0f;
    for (std::size_t i = 0; i < 6; ++i) smallestU = std::min(smallestU, quads[i].u);
    check(std::fabs(smallestU - 5.0f / 16.0f) < 1.0e-4f, "the glyph comes from the right cell of the sheet");
    // Top of the quad: pixel y = 20 -> clip y = 1 - 20*2/200 = 0.8.
    float highest = -2.0f;
    for (std::size_t i = 0; i < 6; ++i) highest = std::max(highest, quads[i].y);
    check(std::fabs(highest - 0.8f) < 1.0e-4f, "the text hangs from the requested height");
    // The 'i' quad starts after 'E' (6) and the space (4): 10 units * 2 px = 20 px further.
    float iLeft = 1.0f;
    for (std::size_t i = 6; i < 12; ++i) iLeft = std::min(iLeft, quads[i].x);
    check(std::fabs(iLeft - (-0.5f + 20.0f * 2.0f / 400.0f)) < 1.0e-4f, "the space moves the cursor");

    if (failures == 0) std::cout << "End font tests passed\n";
    return failures == 0 ? 0 : 1;
}
