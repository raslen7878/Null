#include "NetherGhastModel.hpp"

#include "../../../entities/NetherPose.hpp"
#include "../../../entities/NetherSkinModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>

namespace nether {
namespace {

constexpr SkinSheet Sheet{64, 32};
constexpr float Scale = 4.5f;   // the original draws the model 4.5 times bigger

constexpr SkinBox BodyBox{-8, -8, -8, 16, 16, 16, 0, 0, false};

// Java's java.util.Random, so the nine tentacles get the original lengths.
class JavaRandom {
public:
    explicit JavaRandom(std::int64_t seed)
        : state((static_cast<std::uint64_t>(seed) ^ 0x5DEECE66DULL) & Mask) {}

    int nextInt(int bound) {
        if ((bound & -bound) == bound) {
            return static_cast<int>((static_cast<std::int64_t>(bound)
                                     * static_cast<std::int64_t>(next(31))) >> 31);
        }
        int bits = 0;
        int value = 0;
        do {
            bits = next(31);
            value = bits % bound;
        } while (static_cast<std::int64_t>(bits) - value + (bound - 1) >= (1LL << 31));
        return value;
    }

private:
    static constexpr std::uint64_t Mask = (1ULL << 48) - 1;
    int next(int bits) {
        state = (state * 0x5DEECE66DULL + 0xBULL) & Mask;
        return static_cast<int>(state >> (48 - bits));
    }
    std::uint64_t state;
};

struct Tentacle {
    float x;
    float z;
    int length;
};

const std::array<Tentacle, 9>& tentacles() {
    static const std::array<Tentacle, 9> list = [] {
        std::array<Tentacle, 9> result{};
        JavaRandom random(1660);
        for (int i = 0; i < 9; ++i) {
            const float x = (static_cast<float>(i % 3) - static_cast<float>(i / 3 % 2) * 0.5f
                             + 0.25f - 1.0f) * 5.0f;
            const float z = (static_cast<float>(i / 3) - 1.0f) * 5.0f;
            result[static_cast<std::size_t>(i)] = {x, z, random.nextInt(7) + 8};
        }
        return result;
    }();
    return list;
}

} // namespace

std::vector<MobVertex> NetherGhastModel::buildVertices(const GhastPose& p) {
    std::vector<MobVertex> out;
    out.reserve(10 * 36);

    float r = 1.0f;
    float g = 1.0f;
    float b = 1.0f;
    const float flash = std::clamp(p.hurtFlash, 0.0f, 1.0f);
    g *= 1.0f - 0.65f * flash;
    b *= 1.0f - 0.65f * flash;
    const float dead = std::clamp(p.dying, 0.0f, 1.0f);
    r *= 1.0f - 0.5f * dead;
    g *= 1.0f - 0.5f * dead;
    b *= 1.0f - 0.5f * dead;

    // The model's origin is 1.501 (original blocks, scaled) above the feet, y points down.
    const Pose root = entityPose(p.position, p.heading, 0.0f, 0.0f)
        * Pose::translation(Vec3{0.0f, 1.501f * Scale, 0.0f})
        * Pose::rotationZ(ModelPi);

    appendSkinBox(out, BodyBox,
                  root * Pose::part(Vec3{0.0f, 17.6f * Scale, 0.0f}, 0.0f, 0.0f, 0.0f),
                  Sheet, r, g, b, Scale);

    const float ticks = p.time * 20.0f;
    const float flail = 1.0f + 1.5f * dead;
    int index = 0;
    for (const Tentacle& t : tentacles()) {
        const SkinBox box{-1, 0, -1, 2, static_cast<float>(t.length), 2, 0, 0, false};
        const float sway = (0.2f * std::sin(ticks * 0.3f + static_cast<float>(index)) * flail) + 0.4f;
        appendSkinBox(out, box,
                      root * Pose::part(Vec3{t.x * Scale, 24.6f * Scale, t.z * Scale},
                                        sway, 0.0f, 0.0f),
                      Sheet, r, g, b, Scale);
        ++index;
    }
    return out;
}

} // namespace nether
