#include "entities/vehicles/Boat.hpp"

#include "BoatTypes.hpp"
#include "World.hpp"
#include "entities/render/SkinModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <iostream>
#include <memory>
#include <string>
#include <vector>

namespace BoatModel {
namespace {
std::array<std::unique_ptr<SkinModel>, BoatTypes.size()> models;
std::array<std::unique_ptr<SkinModel>, BoatTypes.size()> chestModels; // 128x128 skins
} // namespace
bool initialize() {
    // Vanilla boat boxes; +Z is the driving direction. Order: floor, front, back, right, left.
    std::vector<ModelPart> parts{
        ModelPart{{0, 1.5f, 0}, {-14, -8, -1.5f}, {14, 8, 1.5f}, 0, 0},
        ModelPart{{0, 6, 14}, {-8, -3, -1}, {8, 3, 1}, 0, 27},
        ModelPart{{0, 6, -14}, {-9, -3, -1}, {9, 3, 1}, 0, 19},
        ModelPart{{9, 6, 0}, {-14, -3, -1}, {14, 3, 1}, 0, 35},
        ModelPart{{-9, 6, 0}, {-14, -3, -1}, {14, 3, 1}, 0, 43}};
    std::vector<ModelPart> chestParts = parts;
    chestParts.push_back(ModelPart{{0, 7, -7}, {-6, -4, -6}, {6, 4, 6}, 0, 76}); // chest
    chestParts.push_back(ModelPart{{0, 13, -7}, {-6, -2, -6}, {6, 2, 6}, 0, 59}); // lid
    bool complete = true;
    const auto load = [&](const std::string& path, const std::vector<ModelPart>& boxes) {
        auto skin = std::make_unique<SkinModel>(path, boxes, 1.0f / 16.0f);
        if (!skin->isValid()) {
            std::cerr << "Could not load boat entity texture '" << path << "'\n";
            skin.reset();
            complete = false;
        }
        return skin;
    };
    for (std::size_t i = 0; i < BoatTypes.size(); ++i) {
        const std::string file = std::string(BoatTypes[i].file) + ".png";
        models[i] = load("assets/textures/entity/boat/" + file, parts);
        if (BoatTypes[i].chestBoat != CraftItem::None)
            chestModels[i] = load("assets/textures/entity/chest_boat/" + file, chestParts);
    }
    return complete;
}
void shutdown() {
    for (auto& skin : models)
        skin.reset();
    for (auto& skin : chestModels)
        skin.reset();
}
} // namespace BoatModel

Boat::Boat(Vec3 feet, float yawDegrees) : Entity(feet, 1.375f, 0.56f, 4.0f) {
    yaw = yawDegrees;
}

void Boat::onHurt(bool died) {
    wobble = 0.6f;
    if (died) {
        pendingDrops.push_back(
            ItemStack{Block::Air, 1, ToolType::None, 0,
                      hasChest ? BoatTypes[static_cast<std::size_t>(wood)].chestBoat
                               : BoatTypes[static_cast<std::size_t>(wood)].boat});
        for (const ItemStack& stack : cargo.slots)
            if (!stack.empty())
                pendingDrops.push_back(stack);
        cargo = {};
    }
}

void Boat::update(World& world, Vec3, float deltaTime) {
    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
    const auto cellOf = [](float value) { return static_cast<int>(std::floor(value)); };
    if (!world.isChunkLoadedAt(cellOf(position.x), cellOf(position.z)))
        return;
    wobble = std::max(0.0f, wobble - dt);
    const auto waterAt = [&](int y) {
        Block block = Block::Air;
        return world.tryGetBlockAtWorld(cellOf(position.x), y, cellOf(position.z), block) &&
               isWaterBlock(block);
    };

    // Vertical: rise when submerged, rest slightly below the surface, otherwise fall.
    bool floating = false;
    const int cell = cellOf(position.y + 0.4f);
    if (waterAt(cell)) {
        floating = true;
        velocity.y = 0.0f;
        position.y += 1.5f * dt;
    } else if (waterAt(cell - 1)) {
        floating = true;
        velocity.y = 0.0f;
        const float rest = static_cast<float>(cell - 1) + 0.7f;
        position.y += std::clamp(rest - position.y, -2.0f * dt, 2.0f * dt);
    } else {
        velocity.y -= 18.0f * dt;
        const float next = position.y + velocity.y * dt;
        if (world.isSolidAtBlock(cellOf(position.x), cellOf(next), cellOf(position.z))) {
            position.y = static_cast<float>(cellOf(next)) + 1.0f;
            velocity.y = 0.0f;
        } else {
            position.y = next;
        }
    }

    yaw -= turn * 90.0f * dt;
    speed += throttle * (throttle > 0.0f ? 6.0f : 3.0f) * dt;
    speed *= std::pow(floating ? 0.5f : 0.02f, dt);
    speed = std::clamp(speed, -2.0f, floating ? 8.0f : 0.6f);

    const float dx = std::sin(yaw / 57.2957795f);
    const float dz = std::cos(yaw / 57.2957795f);
    velocity.x = dx * speed;
    velocity.z = dz * speed;
    const float reach = speed >= 0.0f ? 0.9f : -0.9f; // bow or stern
    const float nextX = position.x + velocity.x * dt;
    const float nextZ = position.z + velocity.z * dt;
    if (world.isSolidAtBlock(cellOf(nextX + dx * reach), cellOf(position.y + 0.35f),
                             cellOf(nextZ + dz * reach))) {
        speed = 0.0f;
        velocity.x = 0.0f;
        velocity.z = 0.0f;
    } else {
        position.x = nextX;
        position.z = nextZ;
    }
}

void Boat::draw(GLuint shaderProgram) const {
    const auto& skins = hasChest ? BoatModel::chestModels : BoatModel::models;
    const SkinModel* skin = skins[static_cast<std::size_t>(wood)].get();
    if (!skin)
        return;
    constexpr std::array<float, 7> angles{90.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f};
    constexpr std::array<float, 7> turns{90.0f, 180.0f, 0.0f, -90.0f, 90.0f, 0.0f, 0.0f};
    const float roll = 20.0f * wobble * std::sin((0.6f - wobble) * 30.0f);
    skin->draw(shaderProgram, position, yaw, angles.data(), hasChest ? 7 : 5, 0.0f, roll,
               turns.data(), nullptr, 0.0f);
}
