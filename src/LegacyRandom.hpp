#pragma once

#include <cstdint>

// java.util.Random / Minecraft's LegacyRandomSource: a 48-bit linear congruential
// generator. Using the same generator keeps costs, enchantments, the galactic words and
// the book animation identical to the game for the same seed.
class LegacyRandom {
  public:
    LegacyRandom() = default;
    explicit LegacyRandom(std::int64_t seed) {
        setSeed(seed);
    }

    void setSeed(std::int64_t seed) {
        state = (static_cast<std::uint64_t>(seed) ^ Multiplier) & Mask;
    }
    int next(int bits) {
        state = (state * Multiplier + 0xBULL) & Mask;
        return static_cast<int>(static_cast<std::uint32_t>(state >> (48 - bits)));
    }
    int nextInt(int bound) {
        if (bound <= 0)
            return 0;
        if ((bound & -bound) == bound) {
            return static_cast<int>((static_cast<std::int64_t>(bound) * next(31)) >> 31);
        }
        int bits = 0;
        int value = 0;
        do {
            bits = next(31);
            value = bits % bound;
        } while (static_cast<std::int64_t>(bits) - value + (bound - 1) > 0x7FFFFFFFLL);
        return value;
    }
    float nextFloat() {
        return static_cast<float>(next(24)) / 16777216.0f;
    }

  private:
    static constexpr std::uint64_t Multiplier = 0x5DEECE66DULL;
    static constexpr std::uint64_t Mask = (1ULL << 48) - 1ULL;
    std::uint64_t state{0};
};
