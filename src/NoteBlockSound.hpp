#pragma once
// REDSTONE_NOTE_DAYLIGHT: which note block instrument a block underneath selects.
#include "Chunk.hpp"
#include "SoundManager.hpp"

inline int noteInstrumentFor(Block below) {
    if (below == Block::Clay)
        return 5; // flute
    if (below == Block::PackedIce || below == Block::BlueIce)
        return 8; // chime
    if (below == Block::IronBlock)
        return 10; // iron xylophone
    if (below == Block::HayBlock)
        return 14; // banjo
    if (below == Block::Pumpkin)
        return 12; // didgeridoo
    SoundCategory category{};
    if (!soundCategoryForBlock(below, category))
        return 0;
    switch (category) {
    case SoundCategory::Stone:
    case SoundCategory::Deepslate:
        return 1; // bass drum
    case SoundCategory::Sand:
    case SoundCategory::Gravel:
        return 2; // snare
    case SoundCategory::Glass:
        return 3; // hat
    case SoundCategory::Wood:
        return 4; // bass
    case SoundCategory::Wool:
        return 7; // guitar
    case SoundCategory::Copper:
        return 10; // iron xylophone
    default:
        return 0; // harp
    }
}
