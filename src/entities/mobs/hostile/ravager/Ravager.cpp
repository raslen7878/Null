#include "entities/mobs/hostile/ravager/Ravager.hpp"

#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/target/TargetGoals.hpp"
#include "entities/render/SkinModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <iostream>
#include <memory>
#include <random>
#include <vector>

namespace {

enum Part {
    Neck,
    Head,
    Nose,
    RightHorn,
    LeftHorn,
    Mouth,
    Body,
    Belly,
    RightHindLeg,
    LeftHindLeg,
    RightFrontLeg,
    LeftFrontLeg,
    PartCount
};

constexpr float PixelScale = 1.0f / 16.0f;
constexpr float HornTilt = 63.0f;  // vanilla 1.0995574 rad
constexpr float BodyTilt = 90.0f;  // vanilla pi/2

std::unique_ptr<SkinModel> ravagerModel;

// Vanilla RavagerModel (Y down, faces -Z) converted to Y up, +Z forward.
std::vector<ModelPart> ravagerParts() {
    std::vector<ModelPart> parts(PartCount);
    const auto child = [&parts](Part part, ModelPart value, Part parent) {
        value.parent = parent;
        parts[part] = value;
    };
    parts[Neck] = {{0, 31, -5.5f}, {-5, -9, 0}, {5, 1, 18}, 68, 73};
    child(Head, {{0, 15, 11.5f}, {-8, 0, -2}, {8, 20, 14}, 0, 0}, Neck);
    child(Nose, {{0, 15, 11.5f}, {-2, -2, 14}, {2, 6, 18}, 0, 0}, Head);
    child(RightHorn, {{-10, 29, 19.5f}, {0, 0, -2}, {2, 14, 2}, 74, 55}, Head);
    child(LeftHorn, {{8, 29, 19.5f}, {0, 0, -2}, {2, 14, 2}, 74, 55}, Head);
    child(Mouth, {{0, 17, 9.5f}, {-8, -3, 0}, {8, 0, 16}, 0, 36}, Head);
    parts[Body] = {{0, 23, -2}, {-7, -6, -13}, {7, 10, 7}, 0, 55};
    child(Belly, {{0, 23, -2}, {-6, -19, -11}, {6, -6, 7}, 0, 91}, Body);
    parts[RightHindLeg] = {{-8, 37, -18}, {-4, -37, -4}, {4, 0, 4}, 96, 0};
    parts[LeftHindLeg] = {{8, 37, -18}, {-4, -37, -4}, {4, 0, 4}, 96, 0};
    parts[RightFrontLeg] = {{-8, 37, 5}, {-4, -37, -4}, {4, 0, 4}, 64, 0};
    parts[LeftFrontLeg] = {{8, 37, 5}, {-4, -37, -4}, {4, 0, 4}, 64, 0};
    return parts;
}

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

} // namespace

namespace RavagerModel {

bool initialize() {
    ravagerModel = std::make_unique<SkinModel>("assets/textures/entity/illager/ravager.png",
                                               ravagerParts(), PixelScale);
    if (!ravagerModel->isValid()) {
        ravagerModel.reset();
        return false;
    }
    return true;
}

void shutdown() {
    ravagerModel.reset();
}

} // namespace RavagerModel

Ravager::Ravager(Vec3 feetPosition) : Mob(feetPosition, 1.95f, 2.2f, 100.0f) {
    movementSpeed = 4.5f;
    followRange = 32.0f;
    eyeHeight = 1.9f;
    jumpSpeed = 8.5f;
    turnSpeed = 180.0f;
    registerGoals();
}

void Ravager::registerGoals() {
    goalSelector.add<MeleeAttackGoal>(3, *this, 1.0f, true);
    goalSelector.add<RandomStrollGoal>(5, *this, 0.4f);
    goalSelector.add<LookAtPlayerGoal>(8, *this, 8.0f);
    goalSelector.add<RandomLookAroundGoal>(8, *this);
    targetSelector.add<HurtByTargetGoal>(1, *this);
    targetSelector.add<NearestAttackablePlayerGoal>(2, *this, true);
}

bool Ravager::attackPlayer(Vec3) {
    if (!takeAttack() || dying || dead)
        return false;
    bite = 1.0f;
    pendingSounds.push_back(MobSound::RavagerBite);
    return isWithinMeleeAttackRange();
}

void Ravager::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::RavagerDeath : MobSound::RavagerHurt);
    if (died)
        pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::Saddle});
}

void Ravager::afterPhysics(float deltaTime) {
    const bool moving = isMoving();
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 8.0f * deltaTime);
    walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 2.0f;
    bite = std::max(0.0f, bite - 2.5f * deltaTime);
    if ((sayTimer -= deltaTime) <= 0.0f) {
        pendingSounds.push_back(MobSound::RavagerIdle);
        sayTimer = randomRange(5.0f, 10.0f);
    }
}

void Ravager::draw(GLuint shaderProgram) const {
    if (!ravagerModel)
        return;
    std::array<float, PartCount> angles{};
    std::array<float, PartCount> yawAngles{};
    const float swing = std::sin(walkPhase) * 30.0f * (dying ? 0.0f : walkBlend);
    angles[RightHindLeg] = swing;
    angles[LeftHindLeg] = -swing;
    angles[RightFrontLeg] = -swing;
    angles[LeftFrontLeg] = swing;
    angles[Body] = BodyTilt;
    angles[RightHorn] = HornTilt;
    angles[LeftHorn] = HornTilt;
    const float lunge = std::sin(bite * 3.14159265f);
    angles[Neck] = 20.0f * lunge;
    angles[Head] = dying ? 0.0f : modelHeadPitch() * 0.5f;
    yawAngles[Neck] = dying ? 0.0f : std::clamp(relativeHeadYaw(), -45.0f, 45.0f);
    angles[Mouth] = 35.0f * lunge;

    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    ravagerModel->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                       yawAngles.data(), nullptr);
}
