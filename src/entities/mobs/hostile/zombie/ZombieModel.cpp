#include "entities/mobs/hostile/zombie/ZombieModel.hpp"

#include <array>
#include <iostream>
#include <memory>
#include <vector>

namespace {

std::array<std::unique_ptr<SkinModel>, 3> models;
constexpr float PixelScale = 0.9375f / 16.0f; // same proportions as Minecraft

std::vector<ModelPart> zombieParts() {
    std::vector<ModelPart> parts(ZombieModel::PartCount);
    parts[ZombieModel::Head] = {
        {0.0f, 24.0f, 0.0f}, {-4.0f, 0.0f, -4.0f}, {4.0f, 8.0f, 4.0f}, 0, 0};
    parts[ZombieModel::Body] = {
        {0.0f, 12.0f, 0.0f}, {-4.0f, 0.0f, -2.0f}, {4.0f, 12.0f, 2.0f}, 16, 16};
    parts[ZombieModel::RightArm] = {
        {-6.0f, 22.0f, 0.0f}, {-2.0f, -10.0f, -2.0f}, {2.0f, 2.0f, 2.0f}, 40, 16};
    parts[ZombieModel::LeftArm] = {
        {6.0f, 22.0f, 0.0f}, {-2.0f, -10.0f, -2.0f}, {2.0f, 2.0f, 2.0f}, 40, 16};
    parts[ZombieModel::RightLeg] = {
        {-2.0f, 12.0f, 0.0f}, {-2.0f, -12.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 16};
    parts[ZombieModel::LeftLeg] = {
        {2.0f, 12.0f, 0.0f}, {-2.0f, -12.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 16};
    return parts;
}

} // namespace

namespace ZombieModel {

bool initialize() {
    constexpr std::array<const char*, 3> paths{"assets/textures/entity/zombie/zombie.png",
                                               "assets/textures/entity/zombie/husk.png",
                                               "assets/textures/entity/zombie/drowned.png"};
    for (std::size_t index = 0; index < paths.size(); ++index) {
        models[index] = std::make_unique<SkinModel>(paths[index], zombieParts(), PixelScale);
        if (!models[index]->isValid()) {
            std::cerr << "Could not load zombie skin '" << paths[index] << "'\n";
            shutdown();
            return false;
        }
    }
    return true;
}

void shutdown() {
    for (auto& model : models)
        model.reset();
}

const SkinModel* get(Skin skin) {
    const auto index = static_cast<std::size_t>(skin);
    return index < models.size() ? models[index].get() : nullptr;
}

} // namespace ZombieModel
