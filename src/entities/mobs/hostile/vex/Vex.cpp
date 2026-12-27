#include "entities/mobs/hostile/vex/Vex.hpp"

#include "entities/render/SkinModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <memory>
#include <vector>

namespace {

enum Part { Head, Body, Robe, RightArm, LeftArm, RightWing, LeftWing, PartCount };

std::unique_ptr<SkinModel> normalModel;
std::unique_ptr<SkinModel> chargingModel;

// Skin 32 x 32, Y up, +Z forward.
std::vector<ModelPart> vexParts() {
    std::vector<ModelPart> parts(PartCount);
    parts[Head] = {{0, 6, 0}, {-2.5f, 0, -2.5f}, {2.5f, 5, 2.5f}, 0, 0};
    parts[Body] = {{0, 6, 0}, {-1.5f, -4, -1}, {1.5f, 0, 1}, 0, 10};
    parts[Robe] = {{0, 6, 0}, {-1.5f, -6, -1}, {1.5f, -1, 1}, 0, 16, -0.2f};
    parts[RightArm] = {{-1.75f, 5.75f, 0}, {-1.25f, -3.5f, -1}, {0.75f, 0.5f, 1}, 23, 0};
    parts[LeftArm] = {{1.75f, 5.75f, 0}, {-0.75f, -3.5f, -1}, {1.25f, 0.5f, 1}, 23, 6};
    parts[RightWing] = {{-0.5f, 5, -1}, {0, -5, -8}, {0, 0, 0}, 16, 14};
    parts[LeftWing] = {{0.5f, 5, -1}, {0, -5, -8}, {0, 0, 0}, 16, 14};
    return parts;
}

std::unique_ptr<SkinModel> load(const char* path) {
    auto model = std::make_unique<SkinModel>(path, vexParts(), 1.0f / 16.0f);
    return model->isValid() ? std::move(model) : nullptr;
}

} // namespace

namespace VexModel {

bool initialize() {
    normalModel = load("assets/textures/entity/illager/vex.png");
    chargingModel = load("assets/textures/entity/illager/vex_charging.png");
    return normalModel != nullptr;
}

void shutdown() {
    normalModel.reset();
    chargingModel.reset();
}

} // namespace VexModel

Vex::Vex(Vec3 feetPosition) : Mob(feetPosition, 0.4f, 0.8f, 14.0f), flight(feetPosition) {}

bool Vex::hunt(Vec3 playerPosition, float deltaTime) {
    if (dying || dead)
        return false;
    if ((life -= deltaTime) <= 0.0f) {
        dead = true;
        return false;
    }
    if ((sayTimer -= deltaTime) <= 0.0f) {
        pendingSounds.push_back(MobSound::VexIdle);
        sayTimer = 5.0f;
    }
    Vec3 goal{playerPosition.x, playerPosition.y + 1.0f, playerPosition.z};
    if (!Mob::PlayerTargetable) {
        charging = false;
        goal = flight;
    } else if ((rest -= deltaTime) > 0.0f) { // circle above the player
        charging = false;
        goal.x += std::cos(animation * 1.5f) * 3.0f;
        goal.y += 2.0f;
        goal.z += std::sin(animation * 1.5f) * 3.0f;
    } else if (!charging) {
        charging = true;
        pendingSounds.push_back(MobSound::VexCharge);
    }
    const float dx = goal.x - flight.x;
    const float dy = goal.y - flight.y;
    const float dz = goal.z - flight.z;
    const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
    if (distance > 0.05f) {
        const float step = std::min(distance, (charging ? 7.0f : 3.0f) * deltaTime) / distance;
        flight.x += dx * step;
        flight.y += dy * step;
        flight.z += dz * step;
        yaw = std::atan2(dx, dz) * 57.29577951f;
    }
    if (charging && distance < 0.8f) {
        charging = false;
        rest = 2.5f;
        return true;
    }
    return false;
}

void Vex::afterPhysics(float deltaTime) {
    animation += deltaTime;
    position = flight; // no gravity, no walls
    velocity = {0.0f, 0.0f, 0.0f};
}

void Vex::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::VexDeath : MobSound::VexHurt);
}

void Vex::draw(GLuint shaderProgram) const {
    const SkinModel* model = charging && chargingModel ? chargingModel.get() : normalModel.get();
    if (model == nullptr)
        return;
    std::array<float, PartCount> angles{};
    std::array<float, PartCount> yawAngles{};
    const float flap = std::sin(animation * 30.0f) * 25.0f;
    yawAngles[RightWing] = 30.0f + flap;
    yawAngles[LeftWing] = -30.0f - flap;
    angles[RightArm] = charging ? -100.0f : 0.0f;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - deathProgress())
                              : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, 0.0f,
                yawAngles.data(), nullptr);
}
