#include "entities/mobs/passive/villager/Villager.hpp"

#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/PassiveGoals.hpp"
#include "entities/mobs/passive/villager/VillagerGoals.hpp"
#include "entities/mobs/passive/villager/VillagerTradeGoal.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {
// Sign of X rotations. If the folded arms point BACKWARDS in game (or the farmer's hat
// brim ends up inside the head), set this to -1.0f: it flips all three poses at once.
constexpr float AngleSign = 1.0f;
constexpr float AdultArmsTilt = -43.0f * AngleSign; // vanilla -0.75 rad
constexpr float BabyArmsTilt = -60.0f * AngleSign;  // vanilla -1.0472 rad
constexpr float HatRimTilt = -90.0f * AngleSign;    // vanilla -pi/2

// Speeds are goal multipliers: blocks/second = movementSpeed (3.0) x multiplier.
constexpr float StrollSpeed = 0.6f; // 1.8 blocks/s
constexpr float PanicSpeed = 1.0f;  // 3.0 blocks/s
constexpr float WorkSpeed = 0.8f;   // 2.4 blocks/s: walking to a job site or a crop
} // namespace

// REDSTONE_VILLAGER_SOUNDS
namespace {
float villagerRandom(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}
} // namespace

Villager::Villager(Vec3 position, bool baby, VillagerModel::Profession profession)
    : Mob(position, 0.6f, 1.95f, 20.0f), isBabyFlag(baby),
      professionValue(baby ? VillagerModel::Profession::None : profession) {
    movementSpeed = 3.0f; // blocks/second at speed modifier 1.0 (0.5 was ~0.25 b/s)
    eyeHeight = 1.62f;

    if (baby) {
        startAsBaby(2400.0f, 0.5f);
    }

    traderState.assign(professionValue); // spawned with a job: offers from the start
    registerGoals();
}

void Villager::onHurt(bool died) { // REDSTONE_VILLAGER_SOUNDS
    traderState.reputation = std::max(traderState.reputation - 25, -100);
    pendingSounds.push_back(died ? MobSound::VillagerDeath : MobSound::VillagerHurt);
}

void Villager::afterPhysics(float deltaTime) {
    if (!dying && (idleSoundSeconds -= deltaTime) <= 0.0f) {
        pendingSounds.push_back(MobSound::VillagerIdle);
        idleSoundSeconds = villagerRandom(8.0f, 20.0f);
    }
    traderState.tick(deltaTime); // restock cooldown
    if (dying) {
        leaveJobSite();
    } else if ((jobCheckSeconds -= deltaTime) <= 0.0f) {
        jobCheckSeconds = villagerRandom(2.0f, 4.0f);
        villager_jobs::maintainJobSite(*this);
    }
    const bool moving = isMoving();
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);
    walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 4.0f;
    animTime += deltaTime;
}

void Villager::draw(GLuint shaderProgram) const {
    const SkinModel* model =
        isBabyFlag ? VillagerModel::getBaby() : VillagerModel::get(professionValue, traderState.level);
    if (model == nullptr)
        return;

    std::array<float, VillagerModel::PartCount> angles{};
    std::array<float, VillagerModel::PartCount> yawAngles{};
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 40.0f * blend;
    angles[VillagerModel::RightLeg] = swing;
    angles[VillagerModel::LeftLeg] = -swing;
    // Folded arms: the three arm cuboids share one pose, tilted forward.
    const float armsTilt = isBabyFlag ? BabyArmsTilt : AdultArmsTilt;
    angles[VillagerModel::Arms] = armsTilt;
    angles[VillagerModel::RightArm] = armsTilt;
    angles[VillagerModel::LeftArm] = armsTilt;
    angles[VillagerModel::Head] = dying ? 0.0f : modelHeadPitch();
    angles[VillagerModel::Hat] = angles[VillagerModel::Head];
    angles[VillagerModel::HatRim] = HatRimTilt; // child of the hat, lies flat
    yawAngles[VillagerModel::Head] = dying ? 0.0f : relativeHeadYaw();
    yawAngles[VillagerModel::Hat] = yawAngles[VillagerModel::Head];

    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data());
}

void Villager::registerGoals() {
    goalSelector.add<FloatGoal>(0, *this);
    goalSelector.add<PanicGoal>(1, *this, PanicSpeed);
    goalSelector.add<TradeWithPlayerGoal>(1, *this);   // stand still while trading
    goalSelector.add<AcquireJobGoal>(2, *this, WorkSpeed); // composter -> farmer
    goalSelector.add<RestockGoal>(2, *this, WorkSpeed);    // refill offers at the job site
    goalSelector.add<FarmWorkGoal>(2, *this, WorkSpeed);   // harvest + replant
    goalSelector.add<RandomStrollGoal>(3, *this, StrollSpeed);
    goalSelector.add<LookAtPlayerGoal>(3, *this, 6.0f);
    goalSelector.add<RandomLookAroundGoal>(4, *this);
}
