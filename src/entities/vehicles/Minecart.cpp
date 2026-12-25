#include "entities/vehicles/Minecart.hpp"

#include "World.hpp"
#include "entities/render/SkinModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <iostream>
#include <memory>
#include <vector>

namespace MinecartModel {
namespace {
std::unique_ptr<SkinModel> model;
std::unique_ptr<SkinModel> chestModel; // CHEST_MINECART
ModelPart part(Vec3 pivot, Vec3 lo, Vec3 hi, int u, int v) {
    return ModelPart{pivot, lo, hi, u, v};
}
std::vector<ModelPart> makeParts() {
    // MINECART_MODEL: floor (laid flat in draw) and four walls; +Z is the driving direction.
    // Part order: floor, front, back, right (+X), left (-X).
    return {part({0, 2, 0}, {-10, -8, -1}, {10, 8, 1}, 0, 10),
            part({0, 7, 9}, {-8, -4, -1}, {8, 4, 1}, 0, 0),
            part({0, 7, -9}, {-8, -4, -1}, {8, 4, 1}, 0, 0),
            part({7, 7, 0}, {-8, -4, -1}, {8, 4, 1}, 0, 0),
            part({-7, 7, 0}, {-8, -4, -1}, {8, 4, 1}, 0, 0)};
}
} // namespace
bool initialize() {
    shutdown();
    model = std::make_unique<SkinModel>("assets/textures/entity/minecart/minecart.png", makeParts(),
                                        1.0f / 16.0f);
    if (!model->isValid()) {
        std::cerr << "Could not load minecart entity texture\n";
        model.reset();
    }
    chestModel = std::make_unique<SkinModel>(
        "assets/textures/entity/chest/normal_cart.png",
        // CHEST_SIZE: 3/4 of a chest, its bottom 3.5 pixels above the cart's floor.
        std::vector<ModelPart>{part({0, 4.7f, 0}, {-7, 0, -7}, {7, 10, 7}, 0, 19),
                               part({0, 4.7f, 0}, {-7, 10, -7}, {7, 15, 7}, 0, 0)},
        0.75f / 16.0f);
    if (!chestModel->isValid())
        chestModel.reset();
    return model != nullptr;
}
void shutdown() {
    model.reset();
    chestModel.reset();
}
const SkinModel* get() {
    return model.get();
}
const SkinModel* chest() {
    return chestModel.get();
}
} // namespace MinecartModel

Minecart::Minecart(Vec3 feet, Vec3 direction) : Entity(feet, 0.98f, 0.7f, 6.0f) {
    // Placed carts stand still; yaw remembers which way they face.
    yaw = std::atan2(direction.x, direction.z) * 57.2957795f;
}

void Minecart::onHurt(bool died) {
    wobble = 0.6f; // MINECART_WOBBLE
    wobbleSide = -wobbleSide;
    if (died) {
        pendingDrops.push_back(
            ItemStack{Block::Air, 1, ToolType::None, 0,
                      hasChest ? CraftItem::ChestMinecart : CraftItem::Minecart});
        for (const ItemStack& stack : cargo.slots)
            if (!stack.empty())
                pendingDrops.push_back(stack);
        cargo = {};
    }
}

void Minecart::update(World& world, Vec3, float deltaTime) {
    constexpr float MaxSpeed = 8.0f; // blocks per second
    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
    // MINECART_NO_DESPAWN: wait while the chunk under the cart is not loaded.
    if (!world.isChunkLoadedAt(static_cast<int>(std::floor(position.x)),
                               static_cast<int>(std::floor(position.z)))) {
        return;
    }
    wobble = std::max(0.0f, wobble - dt);
    int x = static_cast<int>(std::floor(position.x));
    int z = static_cast<int>(std::floor(position.z));
    int y = static_cast<int>(std::floor(position.y));
    Block track = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y, z, track) || !isRailBlock(track)) {
        if (world.tryGetBlockAtWorld(x, y - 1, z, track) && isRailBlock(track))
            --y;
        else {
            // MINECART_JUMP: move sideways first (stop at a wall), then fall.
            const float nextX = position.x + velocity.x * dt;
            const float nextZ = position.z + velocity.z * dt;
            if (world.isSolidAtBlock(static_cast<int>(std::floor(nextX)),
                                     static_cast<int>(std::floor(position.y + 0.01f)),
                                     static_cast<int>(std::floor(nextZ)))) {
                velocity.x = 0.0f;
                velocity.z = 0.0f;
            } else {
                position.x = nextX;
                position.z = nextZ;
            }
            slopePitch = 0.0f;
            velocity.y -= 18.0f * dt;
            position.y += velocity.y * dt;
            const int cell = static_cast<int>(std::floor(position.y));
            if (world.isSolidAtBlock(static_cast<int>(std::floor(position.x)), cell,
                                     static_cast<int>(std::floor(position.z)))) {
                position.y = static_cast<float>(cell) + 1.0f;
                velocity.y = 0.0f;
                const float friction = std::pow(0.05f, dt);
                velocity.x *= friction;
                velocity.z *= friction;
            }
            return;
        }
    }
    velocity.y = 0.0f;
    const int shape = railShape(track);
    slopePitch = 0.0f;
    float speed = std::sqrt(velocity.x * velocity.x + velocity.z * velocity.z);
    float dx = std::sin(yaw / 57.2957795f);
    float dz = std::cos(yaw / 57.2957795f);
    if (speed > 0.01f) {
        dx = velocity.x / speed;
        dz = velocity.z / speed;
    } else if (throttle > 0.0f) {
        dx = riderForward.x;
        dz = riderForward.z;
    }

    if (shape == 0 || shape == 4 || shape == 5) { // north-south
        dx = 0.0f;
        dz = dz < 0.0f ? -1.0f : 1.0f;
        position.x = x + 0.5f;
    } else if (shape == 1 || shape == 2 || shape == 3) { // east-west
        dx = dx < 0.0f ? -1.0f : 1.0f;
        dz = 0.0f;
        position.z = z + 0.5f;
    } else { // corners 6..9
        const float exitX = (shape == 6 || shape == 9) ? 1.0f : -1.0f;
        const float exitZ = (shape == 6 || shape == 7) ? 1.0f : -1.0f;
        bool useX = dx * exitX > 0.9f;     // already leaving along x
        if (!useX && dz * exitZ <= 0.9f) { // just entered: turn
            useX = std::fabs(dz) > std::fabs(dx);
            position.x = x + 0.5f;
            position.z = z + 0.5f;
        }
        dx = useX ? exitX : 0.0f;
        dz = useX ? 0.0f : exitZ;
    }

    speed += throttle * (throttle > 0.0f ? 3.0f : 8.0f) * dt;
    if (railKind(track) == RailKind::Powered) {
        if (!railPowered(track))
            speed *= std::pow(0.02f, dt);
        else if (speed > 0.05f)
            speed += 8.0f * dt;
    }
    speed *= std::pow(0.8f, dt);

    // Slopes: shapes 2..5 rise toward +x, -x, -z, +z.
    float uphill = 0.0f;
    if (shape == 2)
        uphill = dx;
    else if (shape == 3)
        uphill = -dx;
    else if (shape == 4)
        uphill = -dz;
    else if (shape == 5)
        uphill = dz;
    speed -= uphill * 5.0f * dt;
    if (speed < 0.0f) {
        if (uphill > 0.0f) { // roll back down
            dx = -dx;
            dz = -dz;
            speed = -speed;
        } else
            speed = 0.0f;
    }
    speed = std::min(speed, MaxSpeed);

    velocity.x = dx * speed;
    velocity.z = dz * speed;
    position.x += velocity.x * dt;
    position.z += velocity.z * dt;
    float t = 0.0f;
    if (shape == 2)
        t = position.x - x;
    else if (shape == 3)
        t = 1.0f - (position.x - x);
    else if (shape == 4)
        t = 1.0f - (position.z - z);
    else if (shape == 5)
        t = position.z - z;
    position.y = y + 0.08f + std::clamp(t, 0.0f, 1.0f);
    // RAIL_ICON_FIX: 45 degrees on slopes (negative = nose up).
    const float rise = shape == 2   ? dx
                       : shape == 3 ? -dx
                       : shape == 4 ? -dz
                       : shape == 5 ? dz
                                    : 0.0f;
    slopePitch = -45.0f * rise;
    yaw = std::atan2(dx, dz) * 57.2957795f;
}

void Minecart::draw(GLuint shaderProgram) const {
    const SkinModel* skin = MinecartModel::get();
    if (!skin)
        return;
    // MINECART_MODEL: the floor is pitched flat; the yaw turns every part into place.
    constexpr std::array<float, 5> angles{90.0f, 0.0f, 0.0f, 0.0f, 0.0f};
    constexpr std::array<float, 5> turns{90.0f, 180.0f, 0.0f, -90.0f, 90.0f};
    // MINECART_WOBBLE: a fast side to side roll that dies out.
    const float roll = wobbleSide * 25.0f * wobble * std::sin((0.6f - wobble) * 30.0f);
    skin->draw(shaderProgram, position, yaw, angles.data(), angles.size(), 0.0f, roll, turns.data(),
               nullptr, slopePitch);
    if (const SkinModel* box = MinecartModel::chest(); hasChest && box) {
        constexpr std::array<float, 2> still{};
        box->draw(shaderProgram, position, yaw, still.data(), still.size(), 0.0f, roll, nullptr,
                  nullptr, slopePitch);
    }
}
