#include "entities/mobs/passive/sheep/Sheep.hpp"

#include "entities/mobs/passive/sheep/SheepModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float WanderSpeed = 1.0f;
constexpr float FleeSpeed = 4.2f;
constexpr float StrollModifier = WanderSpeed / FleeSpeed;
constexpr float FleeSeconds = 5.0f;
constexpr float EyeHeight = 1.1f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 270.0f; // degrees per second

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

} // namespace

Sheep::Sheep(Vec3 feetPosition, bool baby) : PassiveMob(feetPosition, 0.9f, 1.3f, 8.0f) {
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

void Sheep::registerGoals() {
    addPassiveGoals(StrollModifier, true);
}

void Sheep::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::SheepDeath : MobSound::SheepHurt);
    if (died) {
        if (!isBaby()) {
            static std::mt19937 lootRandom{std::random_device{}()};
            const int count = std::uniform_int_distribution<int>(1, 2)(lootRandom);
            pendingDrops.push_back({Block::Air, count, ToolType::None, 0, CraftItem::RawMutton});
            if (!sheared) {
                pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::Wool});
            }
        }
        return;
    }
    startPanic(FleeSeconds);
}

bool Sheep::shear() {
    if (dying || isBaby() || sheared)
        return false;
    static std::mt19937 shearRandom{std::random_device{}()};
    sheared = true;
    woolRegrowTimer = randomRange(150.0f, 240.0f);
    const int count = std::uniform_int_distribution<int>(1, 3)(shearRandom);
    pendingDrops.push_back({Block::Air, count, ToolType::None, 0, CraftItem::Wool});
    pendingSounds.push_back(MobSound::SheepSay);
    return true;
}

// DYES
bool Sheep::dye(DyeColor newColor) {
    if (dying || sheared || color == newColor)
        return false;
    color = newColor;
    return true;
}

void Sheep::frameStart(World& world, float deltaTime) {
    (void)world;
    advanceGrowth(deltaTime);
    if (sheared) {
        // Grazing (head down) makes the wool grow back much faster.
        woolRegrowTimer -= deltaTime * (graze.grazing ? 6.0f : 1.0f);
        if (woolRegrowTimer <= 0.0f)
            sheared = false;
    }
}

void Sheep::afterPhysics(float deltaTime) {
    if (animate(deltaTime, 4.0f))
        pendingSounds.push_back(MobSound::SheepStep);
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::SheepSay);
        sayTimer = randomRange(8.0f, 20.0f);
    }
}

void Sheep::draw(GLuint shaderProgram) const {
    const bool baby = isBaby();
    const SkinModel* skin = SheepModel::skin(baby);
    if (skin == nullptr)
        return;
    const SkinModel* wool = SheepModel::wool(baby, color); // DYES
    const SkinModel* undercoat = baby ? nullptr : SheepModel::undercoat(color);

    std::array<float, SheepModel::PartCount> angles{};
    std::array<float, SheepModel::PartCount> yawAngles{};
    angles[SheepModel::Body] = 90.0f; // lays the 8x16x6 box along the animal's length

    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 45.0f * blend;
    angles[SheepModel::RightFrontLeg] = swing; // diagonal pairs move together
    angles[SheepModel::LeftHindLeg] = swing;
    angles[SheepModel::LeftFrontLeg] = -swing;
    angles[SheepModel::RightHindLeg] = -swing;

    // Positive angle tips the head forward and down. Chewing wobble while grazing, otherwise
    // the head follows the LookControl. (the skin and both wool layers use the same angles)
    angles[SheepModel::Head] = headPitchAngle(50.0f + std::sin(animTime * 8.0f) * 5.0f);
    yawAngles[SheepModel::Head] = headYawAngle();

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;

    const float scale = modelScale();
    const Vec3 bodyScale{scale, scale, scale};
    skin->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
               yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
               bodyScale);
    if (undercoat != nullptr && !sheared) {
        undercoat->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                        yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                        Vec3{0.0f, 0.0f, 0.0f}, bodyScale);
    }
    if (wool != nullptr && !sheared) {
        wool->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                   yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                   bodyScale);
    }
}
