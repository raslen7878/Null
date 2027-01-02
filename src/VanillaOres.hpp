#pragma once

// VANILLA_ORES: counts, heights and vein sizes from Minecraft's placed_feature and
// feature data, with heights rescaled to this world (bottom to bottom, sea to sea).

#include "Chunk.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace vanillaores {

struct Rng {
    std::uint64_t state;
    std::uint64_t next() { // splitmix64
        std::uint64_t z = (state += 0x9E3779B97F4A7C15ULL);
        z = (z ^ (z >> 30U)) * 0xBF58476D1CE4E5B9ULL;
        z = (z ^ (z >> 27U)) * 0x94D049BB133111EBULL;
        return z ^ (z >> 31U);
    }
    float unit() {
        return static_cast<float>(next() >> 40U) / 16777216.0f;
    }
    int range(int count) { // 0 .. count-1
        return static_cast<int>(next() % static_cast<std::uint64_t>(count));
    }
};

struct Ore {
    int count;     // attempts per chunk
    int rarity;    // 1 = every chunk, 9 = one chunk in nine
    int minY;      // Minecraft heights
    int maxY;
    bool triangle; // "trapezoid" without a plateau
    int size;
    Block inStone;
    Block inDeepslate;
};

// count -1 means "0 or 1".
inline constexpr Ore Ores[] = {
    {30, 1, 136, 319, false, 17, Block::CoalOre, Block::DeepslateCoalOre},
    {20, 1, 0, 192, true, 17, Block::CoalOre, Block::DeepslateCoalOre},
    {90, 1, 80, 384, true, 9, Block::IronOre, Block::DeepslateIronOre},
    {10, 1, -24, 56, true, 9, Block::IronOre, Block::DeepslateIronOre},
    {10, 1, -64, 72, false, 4, Block::IronOre, Block::DeepslateIronOre},
    {16, 1, -16, 112, true, 10, Block::CopperOre, Block::DeepslateCopperOre},
    {4, 1, -64, 32, true, 9, Block::GoldOre, Block::DeepslateGoldOre},
    {-1, 1, -64, -48, false, 9, Block::GoldOre, Block::DeepslateGoldOre},
    {4, 1, -64, 15, false, 8, Block::RedstoneOre, Block::DeepslateRedstoneOre},
    {8, 1, -96, -32, true, 8, Block::RedstoneOre, Block::DeepslateRedstoneOre},
    {2, 1, -32, 32, true, 7, Block::LapisOre, Block::DeepslateLapisOre},
    {4, 1, -64, 64, false, 7, Block::LapisOre, Block::DeepslateLapisOre},
    {7, 1, -144, 16, true, 4, Block::DiamondOre, Block::DeepslateDiamondOre},
    {2, 1, -64, -4, false, 8, Block::DiamondOre, Block::DeepslateDiamondOre},
    {1, 9, -144, 16, true, 12, Block::DiamondOre, Block::DeepslateDiamondOre},
    {4, 1, -144, 16, true, 8, Block::DiamondOre, Block::DeepslateDiamondOre},
};

// One vein: spheres strung along a short random line (Minecraft's OreFeature).
template <typename ChunkT>
void placeVein(ChunkT& chunk, const Ore& ore, Rng& rng, float x, float y, float z) {
    constexpr float Pi = 3.14159265f;
    const float angle = rng.unit() * Pi;
    const float spread = static_cast<float>(ore.size) / 8.0f;
    const float x0 = x + std::sin(angle) * spread, x1 = x - std::sin(angle) * spread;
    const float z0 = z + std::cos(angle) * spread, z1 = z - std::cos(angle) * spread;
    const float y0 = y + static_cast<float>(rng.range(3) - 2);
    const float y1 = y + static_cast<float>(rng.range(3) - 2);
    const int minX = chunk.x * Chunk::Size, minZ = chunk.z * Chunk::Size;
    for (int i = 0; i < ore.size; ++i) {
        const float t = static_cast<float>(i) / static_cast<float>(ore.size);
        const float thick = rng.unit() * static_cast<float>(ore.size) / 16.0f;
        const float radius = ((std::sin(Pi * t) + 1.0f) * thick + 1.0f) * 0.5f;
        const float cx = x0 + (x1 - x0) * t, cy = y0 + (y1 - y0) * t, cz = z0 + (z1 - z0) * t;
        for (int wx = static_cast<int>(std::floor(cx - radius));
             wx <= static_cast<int>(std::floor(cx + radius)); ++wx) {
            const int lx = wx - minX;
            if (lx < 0 || lx >= Chunk::Size)
                continue;
            for (int wz = static_cast<int>(std::floor(cz - radius));
                 wz <= static_cast<int>(std::floor(cz + radius)); ++wz) {
                const int lz = wz - minZ;
                if (lz < 0 || lz >= Chunk::Size)
                    continue;
                for (int wy = std::max(0, static_cast<int>(std::floor(cy - radius)));
                     wy <= std::min(Chunk::Height - 1, static_cast<int>(std::floor(cy + radius)));
                     ++wy) {
                    const float dx = static_cast<float>(wx) + 0.5f - cx;
                    const float dy = static_cast<float>(wy) + 0.5f - cy;
                    const float dz = static_cast<float>(wz) + 0.5f - cz;
                    if (dx * dx + dy * dy + dz * dz >= radius * radius)
                        continue;
                    const Block host = chunk.get(lx, wy, lz);
                    if (host == Block::Stone || host == Block::Granite || host == Block::Diorite ||
                        host == Block::Andesite)
                        chunk.set(lx, wy, lz, ore.inStone);
                    else if (host == Block::Deepslate || host == Block::Tuff)
                        chunk.set(lx, wy, lz, ore.inDeepslate);
                }
            }
        }
    }
}

// seaY is the stored y of the sea surface (Minecraft's y = 63).
template <typename ChunkT> void place(ChunkT& chunk, std::uint64_t seed, int seaY) {
    const float below = static_cast<float>(seaY) / 127.0f;                  // -64..63
    const float above = static_cast<float>(Chunk::Height - seaY) / 257.0f;  // 63..320
    // Veins of the eight neighbours can reach into this chunk.
    for (int cz = chunk.z - 1; cz <= chunk.z + 1; ++cz) {
        for (int cx = chunk.x - 1; cx <= chunk.x + 1; ++cx) {
            std::uint64_t index = 0;
            for (const Ore& ore : Ores) {
                Rng rng{seed ^ (static_cast<std::uint64_t>(static_cast<std::uint32_t>(cx)) << 32U) ^
                        static_cast<std::uint32_t>(cz) ^ (++index * 0xD1B54A32D192ED03ULL)};
                rng.state = rng.next();
                if (rng.range(ore.rarity) != 0)
                    continue;
                const int count = ore.count < 0 ? rng.range(2) : ore.count;
                for (int attempt = 0; attempt < count; ++attempt) {
                    Rng vein{rng.next()};
                    const float x = static_cast<float>(cx * Chunk::Size + vein.range(Chunk::Size));
                    const float z = static_cast<float>(cz * Chunk::Size + vein.range(Chunk::Size));
                    const float span = static_cast<float>(ore.maxY - ore.minY);
                    const float pick =
                        ore.triangle ? (vein.unit() + vein.unit()) * 0.5f : vein.unit();
                    const float mcY = static_cast<float>(ore.minY) + span * pick;
                    if (mcY < -64.0f || mcY > 319.0f)
                        continue;
                    // Above the sea this world is much shorter: drop attempts so the
                    // number of veins per block stays as in Minecraft.
                    if (mcY > 63.0f && vein.unit() >= above)
                        continue;
                    const float y = mcY <= 63.0f ? (mcY + 64.0f) * below
                                                 : static_cast<float>(seaY) + (mcY - 63.0f) * above;
                    placeVein(chunk, ore, vein, x, y, z);
                }
            }
        }
    }
}

} // namespace vanillaores
