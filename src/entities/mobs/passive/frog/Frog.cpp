#include "entities/mobs/passive/frog/Frog.hpp"

#include "entities/core/EntityPhysics.hpp"

#include <GL/glew.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float Pi = 3.14159265f;
constexpr float LongJumpVelocity = 7.5f;
constexpr float LongJumpSpeed = 5.0f;
constexpr float StepVelocity = 4.5f;
constexpr float StepSpeed = 1.6f;
constexpr float HuntVelocity = 5.0f;
constexpr float HuntSpeed = 2.6f;
constexpr float FleeVelocity = 7.0f;
constexpr float FleeSpeed = 4.2f;
constexpr float TongueReach = 1.75f;   // ShootTongue.EATING_DISTANCE
constexpr float TongueDuration = 0.3f; // 6 ticks between the tongue and the bite
constexpr float DespawnDistance = 100.0f;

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

} // namespace

Frog::Frog(Vec3 feetPosition, FrogModel::Variant variant)
    : Entity(feetPosition, 0.5f, 0.5f, 10.0f), frogVariant(variant) {
    yaw = randomRange(-180.0f, 180.0f);
    jumpTimer = randomRange(0.5f, 2.5f);
    longJumpTimer = randomRange(3.0f, 7.0f); // TIME_BETWEEN_LONG_JUMPS 100-140 ticks
    sayTimer = randomRange(6.0f, 16.0f);
}

void Frog::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::FrogDeath : MobSound::FrogHurt);
    if (!died) { // AnimalPanic: run away
        const float length = std::sqrt(knockback.x * knockback.x + knockback.z * knockback.z);
        if (length > 0.01f) {
            hopDirection = {knockback.x / length, 0.0f, knockback.z / length};
        } else {
            const float angle = randomRange(-Pi, Pi);
            hopDirection = {std::sin(angle), 0.0f, std::cos(angle)};
        }
        fleeTimer = 3.0f;
        jumpTimer = 0.0f;
        tongueTimer = 0.0f;
    }
}

void Frog::update(World& world, Vec3 playerPosition, float deltaTime) {
    const float dxToPlayer = playerPosition.x - position.x;
    const float dzToPlayer = playerPosition.z - position.z;
    if (dxToPlayer * dxToPlayer + dzToPlayer * dzToPlayer > DespawnDistance * DespawnDistance) {
        dead = true;
        return;
    }
    if (dying) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    eatCooldown = std::max(0.0f, eatCooldown - deltaTime);
    fleeTimer = std::max(0.0f, fleeTimer - deltaTime);
    longJumpTimer -= deltaTime;

    const bool preyValid = prey != nullptr && !prey->dying && !prey->dead && fleeTimer <= 0.0f;
    float preyDx = 0.0f;
    float preyDz = 0.0f;
    float preyDistance = 0.0f;
    if (preyValid) {
        preyDx = prey->position.x - position.x;
        preyDz = prey->position.z - position.z;
        preyDistance = std::sqrt(preyDx * preyDx + preyDz * preyDz);
    }

    if (tongueTimer > 0.0f) {
        // The tongue is out: the frog stays still, the slime is pulled in, then eaten.
        tongueTimer -= deltaTime;
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        if (preyValid && preyDistance > 0.05f) {
            prey->knockback =
                Vec3{-preyDx / preyDistance * 6.0f, 0.0f, -preyDz / preyDistance * 6.0f};
            yaw = wrapDegrees(std::atan2(preyDx, preyDz) * 57.29577951f);
        }
        if (tongueTimer <= 0.0f) {
            pendingSounds.push_back(MobSound::FrogEat);
            if (preyValid && preyDistance < TongueReach + 0.6f) {
                prey->hurt(10.0f, Vec3{0.0f, 0.0f, 0.0f});
                { // SLIME_LOOT: the frog leaves a froglight by its variant
                    ItemStack light;
                    light.type = frogVariant == FrogModel::Variant::Cold ? Block::VerdantFroglight
                                 : frogVariant == FrogModel::Variant::Warm
                                     ? Block::PearlescentFroglight
                                     : Block::OchreFroglight;
                    light.count = 1;
                    pendingDrops.push_back(light);
                }
            }
            eatCooldown = 1.0f;
            prey = nullptr;
        }
    } else if (grounded) {
        if (!wasGrounded) { // landed
            pendingSounds.push_back(MobSound::FrogStep);
            jumpTimer = (preyValid ? randomRange(0.15f, 0.4f) : randomRange(0.8f, 2.6f));
        }
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        if (preyValid && preyDistance < TongueReach && eatCooldown <= 0.0f) {
            pendingSounds.push_back(MobSound::FrogTongue);
            tongueTimer = TongueDuration;
        } else {
            jumpTimer -= deltaTime;
            if (jumpTimer <= 0.0f) {
                bool hop = true;
                float jumpVelocity = StepVelocity;
                if (fleeTimer > 0.0f) {
                    hopSpeed = FleeSpeed; // direction was set when it got hurt
                    jumpVelocity = FleeVelocity;
                    jumpAmount = 1.0f;
                } else if (preyValid && preyDistance > 0.05f) {
                    hopDirection = {preyDx / preyDistance, 0.0f, preyDz / preyDistance};
                    hopSpeed = HuntSpeed;
                    jumpVelocity = HuntVelocity;
                    jumpAmount = 0.6f;
                } else if (longJumpTimer <= 0.0f) {
                    const float angle = randomRange(-Pi, Pi);
                    hopDirection = {std::sin(angle), 0.0f, std::cos(angle)};
                    hopSpeed = LongJumpSpeed;
                    jumpVelocity = LongJumpVelocity;
                    jumpAmount = 1.0f;
                    longJumpTimer = randomRange(5.0f, 7.0f);
                    pendingSounds.push_back(MobSound::FrogJump);
                } else if (randomRange(0.0f, 1.0f) < 0.5f) {
                    const float angle = randomRange(-Pi, Pi);
                    hopDirection = {std::sin(angle), 0.0f, std::cos(angle)};
                    hopSpeed = StepSpeed;
                    jumpAmount = 0.4f;
                } else {
                    hop = false;
                    jumpTimer = randomRange(0.8f, 2.5f);
                }
                if (hop) {
                    velocity.x = hopDirection.x * hopSpeed;
                    velocity.z = hopDirection.z * hopSpeed;
                    velocity.y = jumpVelocity;
                    yaw = wrapDegrees(std::atan2(hopDirection.x, hopDirection.z) * 57.29577951f);
                }
            }
        }
    } else {
        velocity.x = hopDirection.x * hopSpeed;
        velocity.z = hopDirection.z * hopSpeed;
    }

    EntityPhysics::step(world, *this, deltaTime);
    wasGrounded = grounded;
    airBlend += ((grounded ? 0.0f : 1.0f) - airBlend) * std::min(1.0f, 16.0f * deltaTime);

    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::FrogSay);
        sayTimer = randomRange(8.0f, 22.0f);
    }
}

void Frog::draw(GLuint shaderProgram) const {
    const SkinModel* model = FrogModel::get(frogVariant);
    if (model == nullptr)
        return;
    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    // FROG_JUMP pose of the vanilla animation: the body (with head and arms) tilts back 22.5
    // degrees, the arms reach forwards 56 degrees and the legs kick back 45 degrees.
    const float pose = airBlend * jumpAmount;
    std::array<float, FrogModel::PartCount> angles{};
    angles[FrogModel::Body] = -22.5f * pose;
    angles[FrogModel::RightArm] = -56.14f * pose;
    angles[FrogModel::LeftArm] = -56.14f * pose;
    angles[FrogModel::RightLeg] = 45.0f * pose;
    angles[FrogModel::LeftLeg] = 45.0f * pose;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll, nullptr,
                nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{1.0f, 1.0f, 1.0f});
}
