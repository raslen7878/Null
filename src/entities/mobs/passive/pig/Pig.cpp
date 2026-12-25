#include "entities/mobs/passive/pig/Pig.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float WanderSpeed = 1.0f;
constexpr float FleeSpeed = 4.0f;
constexpr float StrollModifier = WanderSpeed / FleeSpeed;
constexpr float FleeSeconds = 4.5f;
constexpr float EyeHeight = 0.75f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 250.0f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

} // namespace

Pig::Pig(Vec3 feetPosition, PigModel::Variant pigVariant, bool baby)
    : PassiveMob(feetPosition, 0.9f, 0.9f, 10.0f), variant(pigVariant) {
    if (baby)
        startAsBaby();
    movementSpeed = FleeSpeed;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    sayTimer = randomRange(3.0f, 10.0f);
    yaw = randomRange(-180.0f, 180.0f);
    registerGoals();
}

void Pig::registerGoals() {
    addPassiveGoals(StrollModifier, false);
}

void Pig::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::PigDeath : MobSound::PigHurt);
    if (died) {
        if (isBaby())
            return;
        static std::mt19937 lootRandom{std::random_device{}()};
        const int count = std::uniform_int_distribution<int>(1, 3)(lootRandom);
        pendingDrops.push_back({Block::Air, count, ToolType::None, 0, CraftItem::RawPorkchop});
        return;
    }
    startPanic(FleeSeconds);
}

void Pig::frameStart(World& world, float deltaTime) {
    (void)world;
    advanceGrowth(deltaTime);
}

void Pig::afterPhysics(float deltaTime) {
    if (animate(deltaTime, 4.0f))
        pendingSounds.push_back(MobSound::PigStep);
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::PigSay);
        sayTimer = randomRange(8.0f, 20.0f);
    }
}

void Pig::draw(GLuint shaderProgram) const {
    const SkinModel* model = PigModel::get(variant, isBaby());
    if (model == nullptr)
        return;

    std::array<float, PigModel::PartCount> angles{};
    std::array<float, PigModel::PartCount> yawAngles{};
    angles[PigModel::Body] = 90.0f;
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 40.0f * blend;
    angles[PigModel::RightFrontLeg] = swing;
    angles[PigModel::LeftHindLeg] = swing;
    angles[PigModel::LeftFrontLeg] = -swing;
    angles[PigModel::RightHindLeg] = -swing;

    // Head and snout share a pivot: they turn together.
    for (const PigModel::Part part : {PigModel::Head, PigModel::Snout}) {
        angles[part] = headPitchAngle(0.0f);
        yawAngles[part] = headYawAngle();
    }

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    const float scale = modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{scale, scale, scale});
}
