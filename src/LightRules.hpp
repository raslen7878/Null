#pragma once
// LIGHT_ENGINE: how much each block stops light (opacity) and how much it gives (emission).
//   opacity 0  = clear (air, plants, glass, doors, fences): light passes, sky light goes straight
//   down opacity 1  = leaves, water, lava: light passes but loses one more level opacity 15 =
//   everything else (stone, slabs, stairs ...)
#include "Chunk.hpp"

#include <algorithm>
#include <array>
#include <cmath>

namespace lightrules {

inline unsigned char computeOpacity(Block block) {
    const float passes = skyLightAfterBlock(block, 1.0f);
    if (passes >= 1.0f || block == Block::Glass)
        return 0;
    if (passes > 0.0f)
        return 1;
    return 15;
}

inline unsigned char computeEmission(Block block) {
    // LIGHT_VALUES: Minecraft's levels where the game had none, or another one.
    switch (block) {
    case Block::Lantern:
    case Block::OxidizedCopperLantern:
    case Block::JackOLantern:
    case Block::Fire:
        return 15;
    case Block::LitFurnace:
    case Block::LitBlastFurnace:
    case Block::LitSmoker:
        return 13;
    case Block::NetherPortalX:
    case Block::NetherPortalZ:
        return 11;
    case Block::CryingObsidian:
        return 10;
    case Block::EnchantingTable:
        return 7;
    case Block::AmethystCluster:
        return 5;
    case Block::LargeAmethystBud:
        return 4;
    case Block::MediumAmethystBud:
        return 2;
    case Block::SmallAmethystBud:
    case Block::BrewingStand:
        return 1;
    case Block::FireflyBush:
        return 2;
    case Block::OpenEyeblossom:
        return 4;
    case Block::CaveVinesLit:
    case Block::CaveVinesPlantLit:
        return 14;
    default:
        break;
    }
    if (redstone::isRedstoneTorch(block) && redstone::redstoneTorchLit(block))
        return 7;
    if (isCandleLit(block))
        return 3; // one candle; Minecraft gives 3 per candle
    const int level = static_cast<int>(std::lround(blockLightEmission(block) * 15.0f));
    return static_cast<unsigned char>(std::clamp(level, 0, 15));
}

inline unsigned char opacity(Block block) {
    static const std::array<unsigned char, BlockCount> table = [] {
        std::array<unsigned char, BlockCount> result{};
        for (std::size_t id = 0; id < BlockCount; ++id)
            result[id] = computeOpacity(static_cast<Block>(id));
        return result;
    }();
    return table[static_cast<std::size_t>(block)];
}

inline unsigned char emission(Block block) {
    static const std::array<unsigned char, BlockCount> table = [] {
        std::array<unsigned char, BlockCount> result{};
        for (std::size_t id = 0; id < BlockCount; ++id)
            result[id] = computeEmission(static_cast<Block>(id));
        return result;
    }();
    return table[static_cast<std::size_t>(block)];
}

} // namespace lightrules
