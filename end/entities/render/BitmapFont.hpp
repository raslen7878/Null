#pragma once

#include "SkinModel.hpp"

#include <array>
#include <string>
#include <vector>

namespace end_dim {

// The classic bitmap font: ascii.png is a 16x16 grid of glyph cells (8x8 px in
// the original), the character with code c sitting at column c % 16, row c / 16.
// Each glyph is as wide as its rightmost lit pixel, plus one pixel of gap.
class BitmapFont {
public:
    // `rgba` is the picture (alpha > 0 where the letters are). False when it is
    // not made of 16x16 equal cells.
    bool build(const std::vector<unsigned char>& rgba, int width, int height);
    bool ready() const { return cell > 0; }

    // Widths in font units (1 unit = one pixel of an 8x8 glyph).
    float advance(unsigned char character) const;
    float textWidth(const std::string& text) const;

    // Adds one textured quad per visible character (6 vertices each), in clip
    // space. (x, y) is the top-left corner in pixels from the top-left of a
    // screenWidth x screenHeight screen; pixelScale is the number of screen pixels
    // per font unit (the GUI scale).
    void appendText(std::vector<SkinVertex>& out, const std::string& text, float x, float y,
                    float pixelScale, int screenWidth, int screenHeight, float r, float g,
                    float b) const;

private:
    int cell{0};          // size of one glyph cell in the picture, in pixels
    int sheetWidth{0};
    int sheetHeight{0};
    std::array<float, 256> advances{};   // font units
    std::array<float, 256> inkWidths{};  // font units, without the gap
};

}
