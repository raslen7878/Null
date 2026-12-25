#include "entities/mobs/passive/bee/BeeModel.hpp"

#include <array>
#include <iostream>
#include <memory>
#include <vector>

namespace {
constexpr float PixelScale = 1.0f / 16.0f;
std::array<std::unique_ptr<SkinModel>, 2> models;

std::vector<ModelPart> makeParts() {
    std::vector<ModelPart> parts(BeeModel::PartCount);
    // Vanilla-like 7 x 7 x 10 body, facing +Z. Wings are deliberately flat.
    parts[BeeModel::Body] = {{0.0f, 6.0f, 0.0f}, {-3.5f, -3.5f, -5.0f}, {3.5f, 3.5f, 5.0f}, 0, 0};
    parts[BeeModel::Stinger] = {
        {0.0f, 6.0f, -5.0f}, {-1.0f, -1.0f, -2.0f}, {1.0f, 1.0f, 0.0f}, 26, 7};
    parts[BeeModel::RightWing] = {
        {-3.5f, 8.0f, 0.0f}, {-6.0f, 0.0f, -4.0f}, {0.0f, 0.0f, 4.0f}, 0, 18};
    parts[BeeModel::LeftWing] = {
        {3.5f, 8.0f, 0.0f}, {0.0f, 0.0f, -4.0f}, {6.0f, 0.0f, 4.0f}, 0, 18};
    return parts;
}
} // namespace

namespace BeeModel {
bool initialize() {
    shutdown();
    constexpr std::array<const char*, 2> Paths{
        {"assets/textures/entity/bee/bee.png", "assets/textures/entity/bee/bee_angry.png"}};
    for (std::size_t i = 0; i < models.size(); ++i) {
        models[i] = std::make_unique<SkinModel>(Paths[i], makeParts(), PixelScale);
        if (!models[i]->isValid()) {
            std::cerr << "Could not load bee skin\n";
            models[i].reset();
        }
    }
    return models[0] != nullptr;
}
void shutdown() {
    for (auto& model : models)
        model.reset();
}
const SkinModel* get(bool angry) {
    const auto& selected = models[angry ? 1 : 0];
    return selected != nullptr ? selected.get() : models[0].get();
}
} // namespace BeeModel
