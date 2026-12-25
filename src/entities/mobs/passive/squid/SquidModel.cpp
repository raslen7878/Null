#include "entities/mobs/passive/squid/SquidModel.hpp"

#include <array>
#include <cmath>
#include <iostream>
#include <memory>
#include <vector>

namespace {

std::unique_ptr<SkinModel> adultModel;
std::unique_ptr<SkinModel> babyModel;
std::unique_ptr<SkinModel> glowAdultModel; // GLOW_SQUID
std::unique_ptr<SkinModel> glowBabyModel;
constexpr float PixelScale = 1.0f / 16.0f;

std::vector<ModelPart> makeParts(bool baby) {
    // Adult skin is 64x32: body 12x16x12 at (0,0), tentacles 2x18x2 at (48,0).
    // Baby skin is 32x32:  body 8x8x8 at (0,0),    tentacles 2x6x2 at (0,18).
    // Y is up and pivots are relative to the feet. Tentacles hang down from the body.
    const float bodyHalf = baby ? 4.0f : 6.0f;
    const float bodyHalfHeight = baby ? 4.0f : 8.0f;
    const float tentacleLength = baby ? 6.0f : 18.0f;
    const float ring = baby ? 3.0f : 5.0f;
    const float tentaclePivotY = baby ? 6.0f : 12.0f;
    const float bodyPivotY = tentaclePivotY + (baby ? 4.0f : 8.0f);

    std::vector<ModelPart> parts(SquidModel::PartCount);
    parts[SquidModel::Body] = {{0.0f, bodyPivotY, 0.0f},
                               {-bodyHalf, -bodyHalfHeight, -bodyHalf},
                               {bodyHalf, bodyHalfHeight, bodyHalf},
                               0,
                               0};
    for (std::size_t index = 0; index < 8; ++index) {
        const float angle = static_cast<float>(index) * 6.28318530718f / 8.0f;
        parts[SquidModel::Tentacle0 + index] = {
            {std::cos(angle) * ring, tentaclePivotY, std::sin(angle) * ring},
            {-1.0f, -tentacleLength, -1.0f},
            {1.0f, 0.0f, 1.0f},
            baby ? 0 : 48,
            baby ? 18 : 0};
    }
    return parts;
}

} // namespace

namespace SquidModel {

bool initialize() {
    shutdown();
    adultModel = std::make_unique<SkinModel>("assets/textures/entity/squid/squid.png",
                                             makeParts(false), PixelScale);
    if (!adultModel->isValid()) {
        std::cerr << "Could not load squid skin 'assets/textures/entity/squid/squid.png'\n";
        adultModel.reset();
    }
    babyModel = std::make_unique<SkinModel>("assets/textures/entity/squid/squid_baby.png",
                                            makeParts(true), PixelScale);
    if (!babyModel->isValid()) {
        std::cerr << "Could not load baby squid skin "
                     "'assets/textures/entity/squid/squid_baby.png'\n";
        babyModel.reset();
    }
    // GLOW_SQUID: same model, other skins (a missing skin falls back to the normal squid).
    glowAdultModel = std::make_unique<SkinModel>("assets/textures/entity/squid/glow_squid.png",
                                                 makeParts(false), PixelScale);
    if (!glowAdultModel->isValid()) {
        std::cerr
            << "Could not load glow squid skin 'assets/textures/entity/squid/glow_squid.png'\n";
        glowAdultModel.reset();
    }
    glowBabyModel = std::make_unique<SkinModel>("assets/textures/entity/squid/glow_squid_baby.png",
                                                makeParts(true), PixelScale);
    if (!glowBabyModel->isValid()) {
        std::cerr << "Could not load baby glow squid skin "
                     "'assets/textures/entity/squid/glow_squid_baby.png'\n";
        glowBabyModel.reset();
    }
    return adultModel != nullptr;
}

void shutdown() {
    adultModel.reset();
    babyModel.reset();
    glowAdultModel.reset(); // GLOW_SQUID
    glowBabyModel.reset();
}

const SkinModel* get(bool baby, bool glow) { // GLOW_SQUID
    if (glow) {
        if (baby && glowBabyModel != nullptr)
            return glowBabyModel.get();
        if (glowAdultModel != nullptr)
            return glowAdultModel.get();
    }
    if (baby && babyModel != nullptr)
        return babyModel.get();
    return adultModel.get();
}

} // namespace SquidModel
