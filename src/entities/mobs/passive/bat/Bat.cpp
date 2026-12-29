#include "entities/mobs/passive/bat/Bat.hpp"

#include "World.hpp"
#include "entities/core/EntityPhysics.hpp"
#include "entities/render/SkinModel.hpp"

#include <array>
#include <cmath>
#include <iostream>
#include <memory>
#include <random>
#include <vector>

namespace {

std::unique_ptr<SkinModel> batModel;
enum Part { Head, Body, Feet, RightEar, LeftEar, RightWing, RightTip, LeftWing, LeftTip, PartCount };

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

bool blockAt(const World& world, float x, float y, float z, Block& block) {
    return world.tryGetBlockAtWorld(static_cast<int>(std::floor(x)),
                                    static_cast<int>(std::floor(y)),
                                    static_cast<int>(std::floor(z)), block);
}

bool airAt(const World& world, float x, float y, float z) {
    Block block = Block::Air;
    return blockAt(world, x, y, z, block) && block == Block::Air;
}

} // namespace

bool Bat::initialize() {
    // Pixel boxes and skin positions of the 32x32 bat.png. The wing tips share the pivot of
    // their wing, so they flap as one piece.
    std::vector<ModelPart> parts(PartCount);
    const auto set = [&](Part part, Vec3 pivot, Vec3 low, Vec3 high, int u, int v) {
        parts[part] = {pivot, low, high, u, v};
    };
    set(Head, {0.0f, 7.0f, 0.0f}, {-2.0f, 0.0f, -1.0f}, {2.0f, 3.0f, 1.0f}, 0, 7);
    set(Body, {0.0f, 7.0f, 0.0f}, {-1.5f, -5.0f, -1.0f}, {1.5f, 0.0f, 1.0f}, 0, 0);
    set(Feet, {0.0f, 2.0f, 0.0f}, {-1.5f, -2.0f, 0.0f}, {1.5f, 0.0f, 0.0f}, 16, 16);
    set(RightEar, {-1.5f, 9.0f, 0.0f}, {-2.5f, -1.0f, 0.0f}, {0.5f, 4.0f, 0.0f}, 1, 15);
    set(LeftEar, {1.1f, 10.0f, 0.0f}, {-0.1f, -2.0f, 0.0f}, {2.9f, 3.0f, 0.0f}, 8, 15);
    set(RightWing, {-1.5f, 7.0f, 0.0f}, {-2.0f, -5.0f, 0.0f}, {0.0f, 2.0f, 0.0f}, 12, 0);
    set(RightTip, {-1.5f, 7.0f, 0.0f}, {-8.0f, -6.0f, 0.0f}, {-2.0f, 2.0f, 0.0f}, 16, 0);
    set(LeftWing, {1.5f, 7.0f, 0.0f}, {0.0f, -5.0f, 0.0f}, {2.0f, 2.0f, 0.0f}, 12, 7);
    set(LeftTip, {1.5f, 7.0f, 0.0f}, {2.0f, -6.0f, 0.0f}, {8.0f, 2.0f, 0.0f}, 16, 8);
    batModel = std::make_unique<SkinModel>("assets/textures/entity/bat/bat.png", parts,
                                           1.0f / 16.0f);
    if (!batModel->isValid()) {
        std::cerr << "Could not load 'assets/textures/entity/bat/bat.png'\n";
        batModel.reset();
    }
    return batModel != nullptr;
}

void Bat::shutdown() {
    batModel.reset();
}

Bat::Bat(Vec3 feetPosition) : Entity(feetPosition, 0.5f, 0.9f, 6.0f) {
    yaw = randomRange(-180.0f, 180.0f);
}

void Bat::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::BatDeath : MobSound::BatHurt);
}

void Bat::update(World& world, Vec3 playerPosition, float deltaTime) {
    const float dx = position.x - playerPosition.x;
    const float dy = position.y - playerPosition.y;
    const float dz = position.z - playerPosition.z;
    if (dx * dx + dz * dz > 80.0f * 80.0f) {
        dead = true;
        return;
    }
    if (dying) {
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    soundTimer -= deltaTime;
    if (soundTimer <= 0.0f) {
        soundTimer = randomRange(4.0f, 10.0f);
        if (!hanging) // a sleeping bat is quiet
            pendingSounds.push_back(MobSound::BatIdle);
    }
    Block above = Block::Air;
    const bool ceiling = blockAt(world, position.x, position.y + height + 0.15f, position.z, above) &&
                         above != Block::Air && !isWaterBlock(above);
    if (hanging) {
        // Wakes up when the player comes close, when hit, or when the ceiling is gone.
        if (!ceiling || hurtTimer > 0.0f || dx * dx + dy * dy + dz * dz < 16.0f) {
            hanging = false;
            pendingSounds.push_back(MobSound::BatTakeoff);
            turnTimer = 0.0f;
        }
        return;
    }
    if (ceiling && hurtTimer <= 0.0f && dx * dx + dy * dy + dz * dz > 36.0f &&
        randomRange(0.0f, 1.0f) < deltaTime * 0.6f) {
        hanging = true;
        position.y = std::floor(position.y + height + 0.15f) - height;
        return;
    }

    turnTimer -= deltaTime;
    if (turnTimer <= 0.0f) {
        turnTimer = randomRange(0.4f, 1.2f);
        flight = Vec3{randomRange(-3.0f, 3.0f), randomRange(-1.2f, 1.5f), randomRange(-3.0f, 3.0f)};
        yaw = std::atan2(flight.x, flight.z) * 57.29577951f;
    }
    // One axis at a time, so a wall only stops the movement towards it.
    const auto fits = [&](float x, float y, float z) {
        return airAt(world, x, y + 0.05f, z) && airAt(world, x, y + height, z);
    };
    const float step = std::min(deltaTime, 0.05f);
    if (fits(position.x + flight.x * step, position.y, position.z))
        position.x += flight.x * step;
    else
        flight.x = -flight.x;
    if (fits(position.x, position.y + flight.y * step, position.z))
        position.y += flight.y * step;
    else
        flight.y = -flight.y;
    if (fits(position.x, position.y, position.z + flight.z * step))
        position.z += flight.z * step;
    else
        flight.z = -flight.z;
    wingPhase += deltaTime * 25.0f;
}

void Bat::draw(GLuint shaderProgram) const {
    if (batModel == nullptr)
        return;
    std::array<float, PartCount> angles{};
    std::array<float, PartCount> partYaw{};
    const float flap = hanging ? 75.0f : std::sin(wingPhase) * 55.0f;
    partYaw[RightWing] = partYaw[RightTip] = flap;
    partYaw[LeftWing] = partYaw[LeftTip] = -flap;
    const float flash = hurtTimer / Entity::HurtDuration;
    // Hanging: the whole body is turned upside down around its middle.
    batModel->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, 0.0f,
                   partYaw.data(), nullptr, hanging ? 180.0f : 35.0f, Vec3{0.0f, 0.55f, 0.0f});
}
