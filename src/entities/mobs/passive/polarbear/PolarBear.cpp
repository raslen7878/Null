#include "entities/mobs/passive/polarbear/PolarBear.hpp"

#include "Player.hpp"
#include "entities/core/EntityPhysics.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float Width = 1.4f;
constexpr float Height = 1.4f;
constexpr float WanderSpeed = 1.0f;
constexpr float ChaseSpeed = 4.6f;
constexpr float FleeSpeed = 3.6f;
constexpr float FollowSpeed = 2.0f;    // a cub catching up with its mother
constexpr float FollowDistance = 4.0f; // ...when it is farther away than this
constexpr float FleeSeconds = 4.0f;
constexpr float AngrySeconds = 20.0f;   // how long a hit adult keeps hunting
constexpr float ProtectSeconds = 5.0f;  // anger kept up while the player is near a cub
constexpr float GiveUpDistance = 28.0f; // an angry bear loses the player beyond this
constexpr float HoldDistance = 1.1f;    // stops here (centre to centre) and bites
constexpr float AttackReach = 0.6f;     // gap between the two hit boxes
constexpr float AttackCooldownSeconds = 1.6f;
constexpr float TurnSpeed = 240.0f;
constexpr float JumpSpeed = 8.5f;
constexpr float Pi = 3.14159265f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

float wrapDegrees(float angle) {
    while (angle > 180.0f)
        angle -= 360.0f;
    while (angle < -180.0f)
        angle += 360.0f;
    return angle;
}

Vec3 awayDirection(Vec3 knockback) {
    const float length = std::sqrt(knockback.x * knockback.x + knockback.z * knockback.z);
    if (length < 0.01f) {
        const float angle = randomRange(0.0f, 6.28318530718f);
        return {std::cos(angle), 0.0f, std::sin(angle)};
    }
    return {knockback.x / length, 0.0f, knockback.z / length};
}

} // namespace

// Health units are vanilla hit points (a polar bear has 30).
PolarBear::PolarBear(Vec3 feetPosition, bool baby) : Entity(feetPosition, Width, Height, 30.0f) {
    if (baby)
        startAsBaby();
    yaw = randomRange(-180.0f, 180.0f);
    stateTimer = randomRange(3.0f, 10.0f);
    sayTimer = randomRange(6.0f, 16.0f);
}

void PolarBear::makeAngry(float seconds) {
    if (isBaby())
        return;
    if (angerTimer <= 0.0f)
        pendingSounds.push_back(MobSound::PolarBearWarning);
    angerTimer = std::max(angerTimer, seconds);
}

void PolarBear::onHurt(bool died) {
    if (isBaby()) {
        // A hurt (or killed) cub makes the adults around it angry.
        herdAlarm = true;
        herdAlarmDirection = awayDirection(knockback);
    }
    if (died) {
        pendingSounds.push_back(MobSound::PolarBearDeath);
        { // FISH_ITEMS + POLAR_CUB_DROP: adult 0-2, cub 0-1 raw cod or salmon (3 cod : 1 salmon)
            static unsigned counter = 0x9e3779b9u;
            counter = counter * 1664525u + 1013904223u + static_cast<unsigned>(position.x * 131.0f);
            const int amount = static_cast<int>((counter >> 16) % (isBaby() ? 2U : 3U));
            if (amount > 0) {
                ItemStack drop;
                drop.craftItem =
                    ((counter >> 8) % 4U) == 0U ? CraftItem::RawSalmon : CraftItem::RawCod;
                drop.count = amount;
                pendingDrops.push_back(drop);
            }
        }
        return;
    }
    pendingSounds.push_back(MobSound::PolarBearHurt);
    if (isBaby()) {
        flee.start(awayDirection(knockback), FleeSeconds);
    } else {
        makeAngry(AngrySeconds);
    }
}

void PolarBear::onHerdAlarm(Vec3 awayDirection) {
    (void)awayDirection;
    if (dying || dead)
        return;
    makeAngry(AngrySeconds); // only adults react; only cubs raise the alarm
}

bool PolarBear::attackPlayer(Vec3 playerPosition) {
    if (isBaby() || dying || dead || angerTimer <= 0.0f || attackCooldown > 0.0f)
        return false;
    const float dx =
        std::max(0.0f, std::abs(position.x - playerPosition.x) - (width + Player::Width) * 0.5f);
    const float dz =
        std::max(0.0f, std::abs(position.z - playerPosition.z) - (width + Player::Width) * 0.5f);
    const float verticalGap = std::max({0.0f, playerPosition.y - (position.y + height),
                                        position.y - (playerPosition.y + Player::Height)});
    if (dx * dx + dz * dz > AttackReach * AttackReach || verticalGap > 0.5f)
        return false;
    attackCooldown = AttackCooldownSeconds;
    pendingSounds.push_back(MobSound::PolarBearWarning);
    return true;
}

void PolarBear::update(World& world, Vec3 playerPosition, float deltaTime) {
    const float dxToPlayer = playerPosition.x - position.x;
    const float dzToPlayer = playerPosition.z - position.z;
    const float horizontalToPlayer = std::sqrt(dxToPlayer * dxToPlayer + dzToPlayer * dzToPlayer);
    if (horizontalToPlayer > 100.0f) {
        dead = true;
        return;
    }
    if (dying) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    advanceGrowth(deltaTime);
    attackCooldown = std::max(0.0f, attackCooldown - deltaTime);
    angerTimer = std::max(0.0f, angerTimer - deltaTime);
    const bool adult = !isBaby();
    if (adult && protectingCub)
        makeAngry(ProtectSeconds);
    if (angerTimer > 0.0f && horizontalToPlayer > GiveUpDistance)
        angerTimer = 0.0f;

    Vec3 direction{0.0f, 0.0f, 0.0f};
    float speed = WanderSpeed;
    const bool chasing = adult && angerTimer > 0.0f;
    if (chasing) {
        speed = ChaseSpeed;
        if (horizontalToPlayer > HoldDistance) {
            direction = {dxToPlayer / horizontalToPlayer, 0.0f, dzToPlayer / horizontalToPlayer};
        }
    } else if (flee.active()) {
        direction = flee.update(deltaTime);
        speed = FleeSpeed;
    } else if (!adult && hasMother) {
        const float dx = motherPosition.x - position.x;
        const float dz = motherPosition.z - position.z;
        if (dx * dx + dz * dz > FollowDistance * FollowDistance) {
            direction = normalize({dx, 0.0f, dz});
            speed = FollowSpeed;
        } else {
            direction = wander.update(deltaTime);
        }
    } else {
        direction = wander.update(deltaTime);
    }

    const bool moving = direction.x != 0.0f || direction.z != 0.0f;
    velocity.x = direction.x * speed;
    velocity.z = direction.z * speed;
    if (moving && grounded && collidedHorizontally)
        velocity.y = JumpSpeed;

    Vec3 facing = direction;
    if (chasing && !moving)
        facing = {dxToPlayer, 0.0f, dzToPlayer};
    if (facing.x != 0.0f || facing.z != 0.0f) {
        const float targetYaw = std::atan2(facing.x, facing.z) * 57.29577951f;
        const float maxTurn = TurnSpeed * deltaTime;
        yaw = wrapDegrees(yaw + std::clamp(wrapDegrees(targetYaw - yaw), -maxTurn, maxTurn));
    }

    EntityPhysics::step(world, *this, deltaTime);
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 8.0f * deltaTime);
    if (moving)
        walkPhase += speed * deltaTime * 2.4f;

    const int stepIndex = static_cast<int>(walkPhase / Pi);
    if (stepIndex != lastStepIndex) {
        lastStepIndex = stepIndex;
        if (grounded && moving)
            pendingSounds.push_back(MobSound::PolarBearStep);
    }

    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(adult ? MobSound::PolarBearSay : MobSound::PolarBearBabySay);
        sayTimer = adult ? randomRange(12.0f, 28.0f) : randomRange(6.0f, 14.0f);
    }
}

void PolarBear::draw(GLuint shaderProgram) const {
    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    const bool running = angerTimer > 0.0f || flee.active();
    const float swing = std::sin(walkPhase) * (running ? 42.0f : 28.0f) * walkBlend;
    const float headAngle = std::sin(walkPhase * 0.5f) * 3.0f * walkBlend;

    if (isBaby()) {
        const SkinModel* cub = PolarBearModel::getCub();
        if (cub == nullptr)
            return;
        std::array<float, PolarBearModel::CubPartCount> angles{};
        angles[PolarBearModel::CubLeftFrontLeg] = swing;
        angles[PolarBearModel::CubRightHindLeg] = swing;
        angles[PolarBearModel::CubRightFrontLeg] = -swing;
        angles[PolarBearModel::CubLeftHindLeg] = -swing;
        angles[PolarBearModel::CubHead] = headAngle;
        angles[PolarBearModel::CubMuzzle] = headAngle;
        angles[PolarBearModel::CubLeftEar] = headAngle;
        angles[PolarBearModel::CubRightEar] = headAngle;
        // The cub model is already small: grow it from 100% to 120% while it matures.
        const float scale = 1.0f + 0.4f * (modelScale() - 0.5f);
        cub->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll, nullptr,
                  nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                  Vec3{scale, scale, scale});
        return;
    }

    const SkinModel* model = PolarBearModel::get();
    if (model == nullptr)
        return;
    std::array<float, PolarBearModel::PartCount> angles{};
    angles[PolarBearModel::BodyRear] = PolarBearModel::BodyRotation;
    angles[PolarBearModel::BodyFront] = PolarBearModel::BodyRotation;
    angles[PolarBearModel::LeftFrontLeg] = swing;
    angles[PolarBearModel::RightHindLeg] = swing;
    angles[PolarBearModel::RightFrontLeg] = -swing;
    angles[PolarBearModel::LeftHindLeg] = -swing;
    angles[PolarBearModel::Head] = headAngle;
    angles[PolarBearModel::Mouth] = headAngle;
    angles[PolarBearModel::LeftEar] = headAngle;
    angles[PolarBearModel::RightEar] = headAngle;
    const float scale = modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll, nullptr,
                nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{scale, scale, scale});
}
