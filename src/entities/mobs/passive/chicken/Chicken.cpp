#include "entities/mobs/passive/chicken/Chicken.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float WanderSpeed = 1.0f;
constexpr float FleeSpeed = 3.5f;
constexpr float StrollModifier = WanderSpeed / FleeSpeed;
constexpr float FleeSeconds = 3.5f;
constexpr float EyeHeight = 0.55f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 300.0f;
constexpr float RadToDeg = 57.29577951f;
// If the wings flap INWARD instead of outward, change this to -1.0f.
constexpr float WingFlapSign = 1.0f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

} // namespace

Chicken::Chicken(Vec3 feetPosition, bool baby, ChickenModel::Variant variant)
    : PassiveMob(feetPosition, 0.5f, 0.8f, 4.0f), skinVariant(variant) {
    if (baby)
        startAsBaby();
    movementSpeed = FleeSpeed;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    sayTimer = randomRange(3.0f, 10.0f);
    yaw = randomRange(-180.0f, 180.0f);
    eggTimer = randomRange(300.0f, 600.0f);
    registerGoals();
}

void Chicken::registerGoals() {
    addPassiveGoals(StrollModifier, false);
}

void Chicken::onHurt(bool died) {
    const bool young = isBaby();
    if (died) {
        pendingSounds.push_back(young ? MobSound::ChickenBabyDeath : MobSound::ChickenDeath);
        if (young)
            return;
        static std::mt19937 lootRandom{std::random_device{}()};
        const int feathers = std::uniform_int_distribution<int>(0, 2)(lootRandom);
        if (feathers > 0) {
            pendingDrops.push_back({Block::Air, feathers, ToolType::None, 0, CraftItem::Feather});
        }
        pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::RawChicken});
        return;
    }
    pendingSounds.push_back(young ? MobSound::ChickenBabyHurt : MobSound::ChickenHurt);
    startPanic(FleeSeconds);
}

void Chicken::frameStart(World& world, float deltaTime) {
    (void)world;
    advanceGrowth(deltaTime);
}

// Chickens flap their wings and glide down slowly.
void Chicken::beforePhysics(float deltaTime) {
    if (!grounded && velocity.y < 0.0f) {
        velocity.y *= std::pow(0.6f, deltaTime * 20.0f);
    }
}

void Chicken::afterPhysics(float deltaTime) {
    if (animate(deltaTime, 6.0f)) {
        pendingSounds.push_back(isBaby() ? MobSound::ChickenBabyStep : MobSound::ChickenStep);
    }
    flapAmount += ((grounded ? 0.0f : 1.0f) - flapAmount) * std::min(1.0f, 8.0f * deltaTime);
    flapPhase += deltaTime * 28.0f;

    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(isBaby() ? MobSound::ChickenBabySay : MobSound::ChickenSay);
        sayTimer = randomRange(6.0f, 16.0f);
    }

    if (!isBaby()) {
        // Vanilla: an egg every 5 to 10 minutes (6000-12000 ticks).
        eggTimer -= deltaTime;
        if (eggTimer <= 0.0f) {
            eggTimer = randomRange(300.0f, 600.0f);
            pendingSounds.push_back(MobSound::ChickenPlop);
            pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::Egg});
        }
    }
}

void Chicken::draw(GLuint shaderProgram) const {
    if (isBaby()) {
        const SkinModel* babyModel = ChickenModel::get(skinVariant, true);
        if (babyModel != nullptr) {
            std::array<float, ChickenModel::BabyPartCount> babyAngles{};
            const float babyBlend = dying ? 0.0f : walkBlend;
            const float babySwing = std::sin(walkPhase) * 45.0f * babyBlend;
            babyAngles[ChickenModel::BabyRightLeg] = babySwing;
            babyAngles[ChickenModel::BabyLeftLeg] = -babySwing;
            const float babyProgress = deathProgress();
            const float babyFall = std::sqrt(std::min(1.0f, babyProgress * 1.6f));
            const float babyFlash =
                dying ? 0.3f + 0.7f * (1.0f - babyProgress) : hurtTimer / Entity::HurtDuration;
            // modelScale() runs 0.5 -> 1.0 while growing; the baby model is already
            // chick-sized, so it is drawn at 1x at birth and 2x just before adulthood.
            const float babyScale = modelScale() * 2.0f;
            babyModel->draw(shaderProgram, position, yaw, babyAngles.data(), babyAngles.size(),
                            babyFlash, -90.0f * babyFall, nullptr, nullptr, 0.0f,
                            Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                            Vec3{babyScale, babyScale, babyScale});
            return;
        }
    }
    const SkinModel* model = ChickenModel::get(skinVariant, isBaby());
    if (model == nullptr)
        return;

    std::array<float, ChickenModel::PartCount> angles{};
    std::array<float, ChickenModel::PartCount> yawAngles{};
    std::array<float, ChickenModel::PartCount> rolls{};
    angles[ChickenModel::Body] = 90.0f;
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 45.0f * blend;
    angles[ChickenModel::RightLeg] = swing;
    angles[ChickenModel::LeftLeg] = -swing;

    // Head, beak and wattle share a pivot: they turn together toward what it looks at.
    for (const ChickenModel::Part part :
         {ChickenModel::Head, ChickenModel::Beak, ChickenModel::Wattle}) {
        angles[part] = headPitchAngle(0.0f);
        yawAngles[part] = headYawAngle();
    }

    const float flap = dying ? 0.0f : (std::sin(flapPhase) + 1.0f) * flapAmount * RadToDeg * 0.9f;
    rolls[ChickenModel::RightWing] = -flap * WingFlapSign;
    rolls[ChickenModel::LeftWing] = flap * WingFlapSign;

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    const float scale = modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), rolls.data(), 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}
