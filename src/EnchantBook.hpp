#pragma once

#include "LegacyRandom.hpp"

#include <cstdint>
#include <vector>

// The 3D book of the enchanting screen: EnchantmentScreen.tickBook (animation),
// BookModel (geometry) and GuiBookModelRenderer (camera). It needs no OpenGL: build()
// returns textured triangles in GUI pixels that the caller draws with the book texture
// (entity/enchantment/enchanting_table_book.png, 64x32).
struct BookVertex {
    float x{0.0f};
    float y{0.0f};
    float u{0.0f}; // 0..1, v = 0 at the top of the image
    float v{0.0f};
    float depth{0.0f}; // larger = nearer the viewer (used by the tests)
};

struct BookTriangle {
    BookVertex vertex[3];
    float shade{1.0f};
};

class EnchantBook {
  public:
    // The book is drawn inside a 38 x 31 box at (14, 14) of the 176 x 166 panel.
    static constexpr float BoxLeft = 14.0f;
    static constexpr float BoxTop = 14.0f;
    static constexpr float BoxWidth = 38.0f;
    static constexpr float BoxHeight = 31.0f;

    EnchantBook();

    // `itemKey` identifies the item in the enchanting slot (0 = empty); `anyOffer` is true
    // while at least one button has a cost. Call every frame with a steady clock: the
    // animation advances in 20 Hz game ticks like the game.
    void update(double seconds, std::uint64_t itemKey, bool anyOffer);
    void tick(std::uint64_t itemKey, bool anyOffer);
    void reset();

    // Triangles for the current state, in pixels relative to the top-left of the box, for
    // `guiScale` pixels per GUI unit. Far to near, so drawing them in order is enough.
    void build(float guiScale, std::vector<BookTriangle>& out) const {
        build(guiScale, open, oOpen, flip, oFlip, partial, out);
    }
    // The pure model: open / flip are already interpolated when partial is 0.
    static void build(float guiScale, float open, float oOpen, float flip, float oFlip,
                      float partialTick, std::vector<BookTriangle>& out);

    // Software render of build() with a depth buffer: `texture` is the book image as
    // RGBA8 (top row first), `out` receives width * height RGBA8 pixels (alpha 0 where the
    // book is not drawn). Sampling is nearest, like the game.
    static void rasterize(const std::vector<BookTriangle>& triangles, const std::uint8_t* texture,
                          int textureWidth, int textureHeight, int width, int height,
                          std::vector<std::uint8_t>& out);

    float open{0.0f}, oOpen{0.0f}, flip{0.0f}, oFlip{0.0f}, flipT{0.0f}, flipA{0.0f};

  private:
    LegacyRandom random;
    std::uint64_t lastKey{0};
    double lastSeconds{-1.0};
    double tickClock{0.0};
    float partial{0.0f};
};
