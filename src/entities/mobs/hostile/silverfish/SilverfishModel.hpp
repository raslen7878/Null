#pragma once

// SILVERFISH / ENDERMITE models (header-only). Vanilla layouts (64 x 32 skins) converted to the
// engine convention (y up with the feet on y = 0, front = +z; vanilla z' = centre - z).
// Both mobs are chains of small boxes; Silverfish::draw wiggles them with yaw + sideways offsets.

#include "entities/render/SkinModel.hpp"

#include <array>
#include <initializer_list>
#include <iostream>
#include <memory>
#include <vector>

namespace SilverfishModel {

constexpr std::size_t SilverfishSegments = 7;
constexpr std::size_t EndermiteSegments = 4;
// Silverfish: parts 0..6 are the body, 7..9 the three plates (they follow segments 2, 4 and 1).
constexpr std::size_t SilverfishPartCount = 10;
constexpr std::size_t EndermitePartCount = 4;

inline constexpr float PixelScale = 1.0f / 16.0f;
inline std::unique_ptr<SkinModel> silverfishModel;
inline std::unique_ptr<SkinModel> endermiteModel;

inline std::vector<ModelPart> makeSilverfishParts() {
    constexpr std::array<std::array<float, 3>, 7> Sizes{{{3, 2, 2}, {4, 3, 2}, {6, 4, 3}, {3, 3, 3},
                                                          {2, 2, 3}, {2, 1, 2}, {1, 1, 2}}};
    constexpr std::array<std::array<int, 2>, 7> Uv{
        {{0, 0}, {0, 4}, {0, 9}, {0, 16}, {0, 22}, {11, 0}, {13, 4}}};
    std::array<float, 7> z{}; // vanilla segment centres, then centred around 0 and mirrored
    float placement = -3.5f;
    float sum = 0.0f;
    for (std::size_t i = 0; i < 7; ++i) {
        z[i] = placement;
        sum += placement;
        if (i < 6)
            placement += (Sizes[i][2] + Sizes[i + 1][2]) * 0.5f;
    }
    const float centre = sum / 7.0f;
    std::vector<ModelPart> parts(SilverfishPartCount);
    for (std::size_t i = 0; i < 7; ++i) {
        const float x = Sizes[i][0] * 0.5f;
        const float h = Sizes[i][1];
        const float d = Sizes[i][2] * 0.5f;
        z[i] = centre - z[i];
        parts[i] = {{0.0f, h, z[i]}, {-x, -h, -d}, {x, 0.0f, d}, Uv[i][0], Uv[i][1]};
    }
    parts[7] = {{0.0f, 8.0f, z[2]}, {-5.0f, -8.0f, -1.5f}, {5.0f, 0.0f, 1.5f}, 20, 0};
    parts[8] = {{0.0f, 4.0f, z[4]}, {-3.0f, -4.0f, -1.5f}, {3.0f, 0.0f, 1.5f}, 20, 11};
    parts[9] = {{0.0f, 5.0f, z[1]}, {-3.0f, -5.0f, -1.0f}, {3.0f, 0.0f, 1.0f}, 20, 18};
    return parts;
}

inline std::vector<ModelPart> makeEndermiteParts() {
    constexpr std::array<std::array<float, 3>, 4> Sizes{{{4, 3, 2}, {6, 4, 5}, {3, 3, 1}, {1, 2, 1}}};
    constexpr std::array<std::array<int, 2>, 4> Uv{{{0, 0}, {0, 5}, {0, 14}, {0, 18}}};
    std::array<float, 4> z{};
    float placement = -3.5f;
    float sum = 0.0f;
    for (std::size_t i = 0; i < 4; ++i) {
        z[i] = placement;
        sum += placement;
        if (i < 3)
            placement += (Sizes[i][2] + Sizes[i + 1][2]) * 0.5f;
    }
    const float centre = sum / 4.0f;
    std::vector<ModelPart> parts(EndermitePartCount);
    for (std::size_t i = 0; i < 4; ++i) {
        const float x = Sizes[i][0] * 0.5f;
        const float h = Sizes[i][1];
        const float d = Sizes[i][2] * 0.5f;
        parts[i] = {{0.0f, h, centre - z[i]}, {-x, -h, -d}, {x, 0.0f, d}, Uv[i][0], Uv[i][1]};
    }
    return parts;
}

inline std::unique_ptr<SkinModel> tryLoad(std::initializer_list<const char*> paths,
                                          const std::vector<ModelPart>& parts) {
    for (const char* path : paths) {
        auto model = std::make_unique<SkinModel>(path, parts, PixelScale);
        if (model->isValid())
            return model;
    }
    return nullptr;
}

inline void shutdown() {
    silverfishModel.reset();
    endermiteModel.reset();
}

// Call while the OpenGL context is current. Each skin is optional (that mob is then invisible).
inline bool initialize() {
    shutdown();
    silverfishModel = tryLoad({"assets/textures/entity/silverfish/silverfish.png",
                               "assets/textures/entity/silverfish.png"},
                              makeSilverfishParts());
    if (silverfishModel == nullptr)
        std::cerr << "Could not load the silverfish skin\n";
    endermiteModel = tryLoad({"assets/textures/entity/endermite/endermite.png",
                              "assets/textures/entity/endermite.png"},
                             makeEndermiteParts());
    if (endermiteModel == nullptr)
        std::cerr << "Could not load the endermite skin\n";
    return silverfishModel != nullptr || endermiteModel != nullptr;
}

inline const SkinModel* get(bool endermite) {
    return endermite ? endermiteModel.get() : silverfishModel.get();
}

} // namespace SilverfishModel
