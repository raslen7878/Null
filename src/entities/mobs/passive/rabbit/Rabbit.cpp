#include "entities/mobs/passive/rabbit/Rabbit.hpp"

#include "entities/mobs/passive/rabbit/RabbitModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

// Speeds in blocks/second. movementSpeed = the panic speed; strolling is a fraction of it.
constexpr float WanderSpeed = 1.3f;
constexpr float FleeSpeed = 5.0f;
constexpr float StrollModifier = WanderSpeed / FleeSpeed;
constexpr float FleeSeconds = 3.0f;
constexpr float PlayerFearRange = 6.0f;
constexpr float HopSpeed = 10.2f; // upward speed of a normal hop
constexpr float FleeHopSpeed = 11.0f;
constexpr float EyeHeight = 0.7f;
constexpr float TurnSpeed = 300.0f;
constexpr float DespawnDistance = 80.0f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

} // namespace

Rabbit::Rabbit(Vec3 feetPosition, bool baby, RabbitModel::Variant variant)
    : PassiveMob(feetPosition, 0.65f, 1.0f, 6.0f), skinVariant(variant) {
    if (baby)
        startAsBaby();
    movementSpeed = FleeSpeed;
    eyeHeight = EyeHeight;
    jumpSpeed = HopSpeed;
    turnSpeed = TurnSpeed;
    hopTimer = randomRange(0.3f, 1.5f);
    soundTimer = randomRange(3.0f, 7.0f);
    yaw = randomRange(-180.0f, 180.0f);
    registerGoals();
}

void Rabbit::registerGoals() {
    addPassiveGoals(StrollModifier, false);
}

void Rabbit::onHurt(bool died) {
    if (!died) {
        pendingSounds.push_back(MobSound::RabbitHurt);
        startPanic(FleeSeconds);
        return;
    }
    pendingSounds.push_back(MobSound::RabbitDeath);
    if (!isBaby()) {
        static std::mt19937 lootRandom{std::random_device{}()};
        const int count = std::uniform_int_distribution<int>(1, 2)(lootRandom);
        pendingDrops.push_back({Block::Air, count, ToolType::None, 0, CraftItem::RawRabbit});
        if (std::bernoulli_distribution(0.10)(lootRandom)) {
            pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::RabbitFoot});
        }
    }
}

void Rabbit::frameStart(World& world, float deltaTime) {
    (void)world;
    // (the same removal rule as before: a rabbit far from the player disappears)
    if (AiMath::horizontalDistanceSqr(position, playerFeet()) > DespawnDistance * DespawnDistance) {
        dead = true;
    }
    advanceGrowth(deltaTime);
    soundTimer -= deltaTime;
    if (soundTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::RabbitSay);
        soundTimer = randomRange(3.0f, 7.0f);
    }
}

// Skittish: when the player comes within 6 blocks the rabbit runs away from him.
void Rabbit::customAiStep() {
    PassiveMob::customAiStep();
    const Vec3 player = playerFeet();
    const float dx = position.x - player.x;
    const float dz = position.z - player.z;
    if (panicGoal != nullptr && !panicGoal->isPanicking() &&
        dx * dx + dz * dz < PlayerFearRange * PlayerFearRange) {
        const Vec3 away = normalize(Vec3{dx, 0.0f, dz});
        panicGoal->trigger(away.x, away.z, static_cast<int>(FleeSeconds * 20.0f));
    }
}

// Rabbits move in hops: while walking, jump now and then (faster when fleeing).
void Rabbit::beforePhysics(float deltaTime) {
    hopTimer -= deltaTime;
    if (isMoving() && grounded && hopTimer <= 0.0f) {
        const bool fleeing = isFleeing();
        velocity.y = fleeing ? FleeHopSpeed : HopSpeed;
        grounded = false;
        hopTimer = fleeing ? 0.45f : randomRange(0.8f, 1.8f);
        pendingSounds.push_back(MobSound::RabbitStep);
    }
}

void Rabbit::afterPhysics(float deltaTime) {
    animate(deltaTime, 0.0f); // walkBlend only: the hop cycle has its own phase
    hopPhase += deltaTime * (isMoving() ? (isFleeing() ? 15.0f : 9.0f) : 2.0f);
}

void Rabbit::draw(GLuint shaderProgram) const {
    const SkinModel* model = RabbitModel::get(skinVariant, isBaby());
    if (model == nullptr)
        return;

    std::array<float, RabbitModel::PartCount> angles{};
    std::array<float, RabbitModel::PartCount> yawAngles{};
    const float swing = std::sin(hopPhase) * 26.0f * walkBlend;
    const float airborne = std::clamp(std::abs(velocity.y) / 5.0f, 0.0f, 1.0f);
    const float tuck = airborne * 42.0f;
    angles[RabbitModel::Body] = std::clamp(-velocity.y * 1.8f, -18.0f, 18.0f);
    angles[RabbitModel::Head] =
        -angles[RabbitModel::Body] * 0.45f + (dying ? 0.0f : modelHeadPitch());
    angles[RabbitModel::LeftHindLeg] = -swing - tuck;
    angles[RabbitModel::RightHindLeg] = swing - tuck;
    angles[RabbitModel::LeftFrontLeg] = swing + tuck * 0.55f;
    angles[RabbitModel::RightFrontLeg] = -swing + tuck * 0.55f;
    const float earFlop = std::sin(hopPhase * 0.5f) * (8.0f * walkBlend + 3.0f) + airborne * 10.0f;
    angles[RabbitModel::LeftEar] = earFlop;
    angles[RabbitModel::RightEar] = -earFlop;
    // The head turns toward what the rabbit looks at; the ears sit next to it and turn too.
    const float headYaw = dying ? 0.0f : relativeHeadYaw();
    yawAngles[RabbitModel::Head] = headYaw;
    yawAngles[RabbitModel::LeftEar] = headYaw;
    yawAngles[RabbitModel::RightEar] = headYaw;

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    const float scale = modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{scale, scale, scale});
}
