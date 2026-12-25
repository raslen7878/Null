#pragma once

// IRON_GOLEM model (header-only). Vanilla iron golem, 128x128 skin, converted to the engine
// convention (y up with the feet on y = 0, front = +z; vanilla y' = 24 - y, z' = -z).
// Skins: [0] healthy, [1..3] cracked (low / medium / high), generated from the crackiness
// overlays by apply_iron_golem.py. A missing damaged skin falls back to the healthy one.

#include "entities/render/SkinModel.hpp"

#include <array>
#include <iostream>
#include <memory>
#include <vector>

namespace IronGolemModel {

enum Part { Head, Nose, Body, Waist, RightArm, LeftArm, RightLeg, LeftLeg, PartCount };

inline constexpr float PixelScale = 1.0f / 16.0f;
inline std::array<std::unique_ptr<SkinModel>, 4> models;

inline std::vector<ModelPart> makeParts() {
    std::vector<ModelPart> parts(PartCount);
    const Vec3 headPivot{0.0f, 31.0f, 2.0f};
    const Vec3 bodyPivot{0.0f, 31.0f, 0.0f};
    parts[Head] = {headPivot, {-4.0f, 2.0f, -2.5f}, {4.0f, 12.0f, 5.5f}, 0, 0};
    // The nose follows the head (same pivot, parent = Head).
    parts[Nose] = {headPivot, {-1.0f, 1.0f, 5.5f}, {1.0f, 5.0f, 7.5f}, 24, 0, 0.0f, false, 1.0f, Head};
    parts[Body] = {bodyPivot, {-9.0f, -10.0f, -5.0f}, {9.0f, 2.0f, 6.0f}, 0, 40};
    parts[Waist] = {bodyPivot, {-4.5f, -15.0f, -3.0f}, {4.5f, -10.0f, 3.0f}, 0, 70, 0.5f};
    parts[RightArm] = {bodyPivot, {-13.0f, -27.5f, -3.0f}, {-9.0f, 2.5f, 3.0f}, 60, 21};
    parts[LeftArm] = {bodyPivot, {9.0f, -27.5f, -3.0f}, {13.0f, 2.5f, 3.0f}, 60, 58};
    parts[RightLeg] = {{-4.0f, 13.0f, 0.0f}, {-3.5f, -13.0f, -2.0f}, {2.5f, 3.0f, 3.0f}, 37, 0};
    parts[LeftLeg] = {{5.0f, 13.0f, 0.0f}, {-3.5f, -13.0f, -2.0f}, {2.5f, 3.0f, 3.0f}, 60, 0};
    return parts;
}

inline void shutdown() {
    for (auto& model : models)
        model.reset();
}

// Call while the OpenGL context is current.
inline bool initialize() {
    shutdown();
    constexpr std::array<const char*, 4> paths{
        "assets/textures/entity/iron_golem/iron_golem.png",
        "assets/textures/entity/iron_golem/iron_golem_damaged_1.png",
        "assets/textures/entity/iron_golem/iron_golem_damaged_2.png",
        "assets/textures/entity/iron_golem/iron_golem_damaged_3.png"};
    models[0] = std::make_unique<SkinModel>(paths[0], makeParts(), PixelScale);
    if (!models[0]->isValid()) {
        std::cerr << "Could not load the iron golem skin '" << paths[0] << "'\n";
        models[0].reset();
        return false;
    }
    for (std::size_t index = 1; index < paths.size(); ++index) {
        models[index] = std::make_unique<SkinModel>(paths[index], makeParts(), PixelScale);
        if (!models[index]->isValid())
            models[index].reset(); // optional: the healthy skin is used instead
    }
    return true;
}

// crackLevel: 0 = healthy ... 3 = very damaged.
inline const SkinModel* get(int crackLevel) {
    const std::size_t index = static_cast<std::size_t>(crackLevel < 0 ? 0 : crackLevel > 3 ? 3 : crackLevel);
    return models[index] != nullptr ? models[index].get() : models[0].get();
}

} // namespace IronGolemModel
