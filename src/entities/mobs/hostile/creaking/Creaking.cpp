#include "entities/mobs/hostile/creaking/Creaking.hpp"

#include "Player.hpp"
#include "World.hpp"
#include "entities/ai/Vision.hpp"
#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/target/TargetGoals.hpp"
#include "entities/mobs/hostile/creaking/CreakingModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>

namespace {

constexpr float ChaseSpeed = 5.0f; // blocks per second (a zombie walks 3.4)
constexpr float FollowRange = 32.0f;
constexpr float EyeHeight = 2.2f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 300.0f;
constexpr float HugeHealth = 1.0e6f; // hitting it does nothing

} // namespace

Creaking::Creaking(Vec3 feetPosition) : Mob(feetPosition, 0.9f, 2.7f, HugeHealth) {
    movementSpeed = ChaseSpeed;
    followRange = FollowRange;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    attackIntervalTicks = 25;
    attackReach = 1.0f;
    registerGoals();
    pendingSounds.push_back(MobSound::CreakingSpawn); // CREAKING_SOUNDS
    pendingSounds.push_back(MobSound::CreakingActivate);
}

// The brain: go after the player and hit; it never wanders (it stays near its heart).
void Creaking::registerGoals() {
    goalSelector.add<MeleeAttackGoal>(2, *this, 1.0f, true);
    goalSelector.add<LookAtPlayerGoal>(8, *this, 16.0f);

    targetSelector.add<NearestAttackablePlayerGoal>(2, *this, false);
}

void Creaking::onHurt(bool died) {
    // CREAKING_SOUNDS: a twitch when it is hit, a death sound when it collapses
    pendingSounds.push_back(died ? MobSound::CreakingDeath : MobSound::CreakingTwitch);
}

void Creaking::collapse() {
    if (dying || dead)
        return;
    pendingSounds.push_back(MobSound::CreakingDeactivate); // CREAKING_SOUNDS
    hurt(2.0f * HugeHealth, {0.0f, 0.0f, 0.0f});
}

// Is a player looking at it: in range, with the Creaking inside a cone around the view direction
// and a clear line of sight between the eyes and the Creaking's chest.
bool Creaking::isBeingWatched() const {
    if (!viewerKnown || !Mob::PlayerTargetable)
        return false;
    const Vec3 chest{position.x, position.y + height * 0.6f, position.z};
    const Vec3 toCreaking = chest - viewerEye;
    const float distanceSqr = dot(toCreaking, toCreaking);
    if (distanceSqr > WatchRange * WatchRange)
        return false;
    if (distanceSqr < 1.0e-4f)
        return true;
    if (dot(normalize(toCreaking), viewerDirection) < GazeCosine)
        return false;
    return Vision::canSee(world(), chest, viewerEye);
}

// While watched (and standing on the ground) the whole mob stops: no AI, no physics, no animation.
bool Creaking::isAiFrozen() const {
    frozen = !dying && !dead && isBeingWatched() && grounded;
    // CREAKING_SOUNDS: a sound when it freezes / unfreezes (at most twice a second). This function
    // is const (it runs before the update); the Creaking is not a const object, so the queue can be
    // written.
    if (soundDelay > 0)
        --soundDelay;
    if (frozen != wasFrozen) {
        if (soundDelay == 0 && !dying) {
            const_cast<Creaking*>(this)->pendingSounds.push_back(
                frozen ? MobSound::CreakingFreeze : MobSound::CreakingUnfreeze);
            soundDelay = 30;
        }
        wasFrozen = frozen;
    }
    return frozen;
}

void Creaking::afterPhysics(float deltaTime) {
    const bool moving = isMoving();
    animTime += deltaTime;
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);
    walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 3.2f;
    // CREAKING_SOUNDS: one step for each stride, a creak or a sway now and then.
    constexpr float Pi = 3.14159265f;
    const int stepIndex = static_cast<int>(walkPhase / Pi);
    if (stepIndex != lastStepIndex) {
        lastStepIndex = stepIndex;
        if (grounded && moving)
            pendingSounds.push_back(MobSound::CreakingStep);
    }
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(AiMath::randomFloat() < 0.3f ? MobSound::CreakingSway
                                                             : MobSound::CreakingSay);
        sayTimer = 4.0f + 6.0f * AiMath::randomFloat();
    }
}

void Creaking::draw(GLuint shaderProgram) const {
    const SkinModel* model = CreakingModel::get();
    if (model == nullptr)
        return;

    using namespace CreakingModel;
    std::array<float, PartCount> angles{};
    std::array<float, PartCount> yawAngles{};
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 36.0f * blend;
    angles[LeftLeg] = swing;
    angles[RightLeg] = -swing;
    // Arms hang long and swing against the legs, with a slow sway even when standing.
    const float sway = std::sin(animTime * 1.1f) * 2.5f;
    angles[RightArm] = swing * 0.8f + sway;
    angles[LeftArm] = -swing * 0.8f - sway;
    angles[UpperBody] = std::sin(animTime * 0.8f) * 1.2f;
    angles[Head] = dying ? 0.0f : modelHeadPitch();
    yawAngles[Head] = dying ? 0.0f : relativeHeadYaw();

    // Falling apart: it topples over, then lies still until removed.
    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), nullptr);
}
