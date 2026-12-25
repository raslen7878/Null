#include "entities/mobs/passive/cow/Cow.hpp"

#include "entities/mobs/passive/cow/CowModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

// Speeds in blocks/second. movementSpeed = the panic speed; strolling is a fraction of it.
constexpr float WanderSpeed = 0.9f;
constexpr float FleeSpeed = 3.6f;
constexpr float StrollModifier = WanderSpeed / FleeSpeed;
constexpr float FleeSeconds = 4.0f;
constexpr float EyeHeight = 1.2f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 220.0f; // degrees per second

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

} // namespace

Cow::Cow(Vec3 feetPosition, CowModel::Variant cowVariant, bool baby)
    : PassiveMob(feetPosition, 0.9f, 1.4f, 10.0f), variant(cowVariant) {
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

void Cow::registerGoals() {
    addPassiveGoals(StrollModifier, true);
}

void Cow::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::CowDeath : MobSound::CowHurt);
    if (died) {
        if (isBaby())
            return;
        static std::mt19937 lootRandom{std::random_device{}()};
        const int count = std::uniform_int_distribution<int>(1, 3)(lootRandom);
        pendingDrops.push_back({Block::Air, count, ToolType::None, 0, CraftItem::RawBeef});
        const int leather = std::uniform_int_distribution<int>(0, 2)(lootRandom);
        if (leather > 0) {
            pendingDrops.push_back({Block::Air, leather, ToolType::None, 0, CraftItem::Leather});
        }
        return;
    }
    startPanic(FleeSeconds);
}

void Cow::frameStart(World& world, float deltaTime) {
    (void)world;
    advanceGrowth(deltaTime);
}

void Cow::afterPhysics(float deltaTime) {
    if (animate(deltaTime, 4.0f))
        pendingSounds.push_back(MobSound::CowStep);
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::CowSay);
        sayTimer = randomRange(8.0f, 20.0f);
    }
}

void Cow::draw(GLuint shaderProgram) const {
    const SkinModel* model = CowModel::get(variant, isBaby());
    if (model == nullptr)
        return;

    std::array<float, CowModel::PartCount> angles{};
    std::array<float, CowModel::PartCount> yawAngles{};
    angles[CowModel::Body] = 90.0f;  // lays the body box along the animal's length
    angles[CowModel::Udder] = 90.0f; // the udder is attached to the body

    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 40.0f * blend;
    angles[CowModel::RightFrontLeg] = swing; // diagonal pairs move together
    angles[CowModel::LeftHindLeg] = swing;
    angles[CowModel::LeftFrontLeg] = -swing;
    angles[CowModel::RightHindLeg] = -swing;

    // Head and horns move as one piece (they share a pivot): grazing = head down with a
    // chewing wobble, otherwise it turns toward what the animal looks at.
    const float headPitch = headPitchAngle(45.0f + std::sin(animTime * 7.0f) * 4.0f);
    const float headYaw = headYawAngle();
    for (const CowModel::Part part :
         {CowModel::Head, CowModel::HornRight, CowModel::HornLeft, CowModel::Snout}) {
        angles[part] = headPitch;
        yawAngles[part] = headYaw;
    }

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;

    const Vec3 scale{modelScale(), modelScale(), modelScale()};
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                scale);
    // MOO_PLANTS: Mooshrooms carry mushroom plants on their back (not the babies). Drawn
    // with the cow's own transform, so they follow it and fall over with the roll.
    if (!isBaby()) {
        if (const SkinModel* mushrooms = CowModel::mushrooms(variant)) {
            const std::array<float, CowModel::MushroomPartCount> mushroomAngles{}; // all 0
            mushrooms->draw(shaderProgram, position, yaw, mushroomAngles.data(),
                            mushroomAngles.size(), flash, roll, nullptr, nullptr, 0.0f,
                            Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f}, scale);
        }
    }
}
