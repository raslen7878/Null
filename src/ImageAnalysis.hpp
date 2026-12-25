#pragma once

#include <array>
#include <cstddef>

// Pure helpers for reading vanilla UI textures. They work on tightly packed RGBA8
// pixels so they can be unit-tested without OpenGL or libpng.

// Vanilla `font/ascii.png`: a 16x16 grid of square cells, one glyph per cell,
// indexed by character code. The advance is the glyph's rightmost opaque column
// plus one, plus one pixel of spacing, expressed in 8-pixel-cell units so
// high-resolution packs give the same layout. Space is 4 wide. Cells that hold no
// glyph (other than space) get an advance of 0.
bool computeGlyphAdvances(const unsigned char* rgba, int width, int height,
                          std::array<float, 256>& advance);

struct PixelOrigin {
    int x{0};
    int y{0};
};

// Top-left corner of the opaque area (alpha > 0). False if nothing is opaque.
bool findOpaqueOrigin(const unsigned char* rgba, int width, int height, PixelOrigin& origin);

// Share of pixels with alpha > 0 inside the rectangle; 0 when it leaves the image.
float opaqueFraction(const unsigned char* rgba, int width, int height, int x, int y, int rectWidth,
                     int rectHeight);
