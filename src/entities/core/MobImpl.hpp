// MOBAI-FRAMEWORK
// Inline bodies for Mob, MoveControl, LookControl, JumpControl and PathNavigation.
// Included at the bottom of Mob.hpp (header-only: no CMake change needed).
#pragma once

#include "entities/core/Mob.hpp"

#include "Player.hpp"
#include "World.hpp"
#include "entities/ai/Pathfinder.hpp"
#include "entities/ai/Vision.hpp"
#include "entities/core/EntityPhysics.hpp"

#include <algorithm>
#include <cmath>

// ======================================================================================
// Mob
// ======================================================================================

inline Mob::Mob(Vec3 feetPosition, float entityWidth, float entityHeight, float maxHealth)
    : Entity(feetPosition, entityWidth, entityHeight, maxHealth), moveControl(*this),
      lookControl(*this), jumpControl(*this), navigation(*this) {
    registry().push_back(this);
}

inline Mob::~Mob() {
    auto& list = registry();
    list.erase(std::remove(list.begin(), list.end(), this), list.end());
}

inline void Mob::update(World& world, Vec3 playerPosition, float deltaTime) {
    worldPointer = &world;
    playerFeetPosition = playerPosition;
    pendingAttack = false; // an attack not collected by main during the last frame is stale

    if (!rotationsInitialised) {
        rotationsInitialised = true;
        headYaw = yaw;
        wantedHeadYaw = yaw;
        aiOffset = AiMath::randomInt(2);
    }
    if (isAiFrozen())
        return;

    inWaterCached = computeInWater();

    if (dying) { // no AI while dying; knockback still slides the body
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        whileDying(deltaTime);
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }

    frameStart(world, deltaTime);

    aiAccumulator += std::min(deltaTime, 0.25f);
    int steps = 0;
    while (aiAccumulator >= AiTickSeconds && steps < 5) {
        aiAccumulator -= AiTickSeconds;
        ++steps;
        serverAiStep();
    }
    if (steps == 5)
        aiAccumulator = 0.0f; // fell far behind: do not spiral

    updateRotations(deltaTime);
    applyLocomotion(deltaTime);
    beforePhysics(deltaTime);
    EntityPhysics::step(world, *this, deltaTime);
    afterPhysics(deltaTime);
}

// Same order as vanilla Mob.serverAiStep: target goals, goals, navigation, controls.
// The full selector pass runs every 2nd tick, the other ticks only update goals that ask
// for it. Each mob starts on a random phase so mobs do not all think in the same frame.
inline void Mob::serverAiStep() {
    ++aiTickCount;
    if (((aiTickCount + aiOffset) & 1) == 0) {
        targetSelector.tick();
        goalSelector.tick();
    } else {
        targetSelector.tickRunningGoals(false);
        goalSelector.tickRunningGoals(false);
    }
    navigation.tick();
    customAiStep();
    moveControl.tick();
    lookControl.tick();
    jumpControl.tick();
}

inline void Mob::customAiStep() {
    // A target that ran far away (e.g. one set by an alert) is forgotten.
    if (targeting) {
        const float limit = followRange * 1.5f;
        if (AiMath::distanceSqr(position, playerFeetPosition) > limit * limit)
            targeting = false;
    }
}

inline bool Mob::computeInWater() const {
    if (worldPointer == nullptr)
        return false;
    const int x = static_cast<int>(std::floor(position.x));
    const int z = static_cast<int>(std::floor(position.z));
    const int y = static_cast<int>(std::floor(position.y + std::min(0.4f, height * 0.5f)));
    Block block = Block::Air;
    return worldPointer->tryGetBlockAtWorld(x, y, z, block) && isWaterBlock(block);
}

inline void Mob::updateRotations(float deltaTime) {
    const bool moving = isMoving();
    if (moving) {
        yaw = AiMath::approachAngle(yaw, AiMath::yawTowards(moveDirX, moveDirZ),
                                    turnSpeed * deltaTime);
    }
    headYaw = AiMath::approachAngle(headYaw, wantedHeadYaw, headYawSpeed * deltaTime);
    const float pitchStep = headPitchSpeed * deltaTime;
    headPitch += std::clamp(wantedHeadPitch - headPitch, -pitchStep, pitchStep);

    // Walking: the head may not twist too far from the body. Standing: the body follows.
    const float delta = AiMath::wrapDegrees(headYaw - yaw);
    const float clamped = std::clamp(delta, -MaxHeadYawFromBody, MaxHeadYawFromBody);
    if (moving) {
        headYaw = AiMath::wrapDegrees(yaw + clamped);
    } else if (delta != clamped) {
        yaw = AiMath::wrapDegrees(yaw + (delta - clamped));
    }
}

inline void Mob::applyLocomotion(float deltaTime) {
    (void)deltaTime;
    const bool water = inWaterCached;
    if (isMoving()) {
        const float speed = moveSpeed * (water ? 0.5f : 1.0f);
        velocity.x = moveDirX * speed;
        velocity.z = moveDirZ * speed;
    } else if (grounded || water) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
    }
    // (in the air with no input the horizontal momentum is kept: leaps, knock-offs)

    if (jumping) {
        if (water) {
            velocity.y = std::max(velocity.y, 2.5f); // swim up
        } else if (grounded) {
            velocity.y = jumpSpeed;
            grounded = false;
        }
    } else if (water) {
        velocity.y = std::max(velocity.y, -1.5f); // sink slowly
    }

    if (autoJumpOnCollision && isMoving() && grounded && collidedHorizontally) {
        velocity.y = jumpSpeed;
        grounded = false;
    }
}

inline bool Mob::hasLineOfSightToPlayer() {
    if (losCacheTick == aiTickCount)
        return losCache;
    losCacheTick = aiTickCount;
    losCache = worldPointer != nullptr &&
               Vision::canSee(*worldPointer, eyePosition(),
                              Vec3{playerFeetPosition.x, playerFeetPosition.y + Player::EyeHeight,
                                   playerFeetPosition.z});
    return losCache;
}

// Vanilla melee range: the mob's hitbox grown by `attackReach` horizontally must touch the
// target's hitbox (vertically the two boxes must overlap).
inline bool Mob::isWithinMeleeAttackRange() const {
    const float half = width * 0.5f + attackReach;
    const float playerHalf = Player::Width * 0.5f;
    const Vec3 p = playerFeetPosition;
    return position.x - half < p.x + playerHalf && position.x + half > p.x - playerHalf &&
           position.z - half < p.z + playerHalf && position.z + half > p.z - playerHalf &&
           position.y < p.y + Player::Height && position.y + height > p.y;
}

inline float Mob::relativeHeadYaw() const {
    return std::clamp(AiMath::wrapDegrees(headYaw - yaw), -MaxHeadYawFromBody, MaxHeadYawFromBody);
}

inline float Mob::modelHeadPitch() const {
    return std::clamp(headPitch, -MaxHeadPitch, MaxHeadPitch);
}

// ======================================================================================
// Controls
// ======================================================================================

inline void MoveControl::tick() {
    if (operation == Operation::MoveTo) {
        operation = Operation::Wait;
        const float xd = wantedX - mob.position.x;
        const float zd = wantedZ - mob.position.z;
        const float yd = wantedY - mob.position.y;
        if (xd * xd + yd * yd + zd * zd < 2.5e-7f) {
            mob.moveSpeed = 0.0f;
            return;
        }
        const float horizontalSqr = xd * xd + zd * zd;
        if (horizontalSqr > 1.0e-8f) {
            const float horizontal = std::sqrt(horizontalSqr);
            mob.moveDirX = xd / horizontal;
            mob.moveDirZ = zd / horizontal;
        }
        mob.moveSpeed = speedMod * mob.movementSpeed;
        const float reach = std::max(1.0f, mob.width);
        if (yd > Mob::MaxUpStep && horizontalSqr < reach * reach) {
            mob.jumpControl.jump();
            operation = Operation::Jumping;
        }
    } else if (operation == Operation::Jumping) {
        mob.moveSpeed = speedMod * mob.movementSpeed;
        if (mob.grounded || mob.isInWater())
            operation = Operation::Wait;
    } else {
        mob.moveSpeed = 0.0f;
    }
}

inline void LookControl::tick() {
    if (lookAtCooldown > 0) {
        --lookAtCooldown;
        const float xd = wantedX - mob.position.x;
        const float yd = wantedY - (mob.position.y + mob.eyeHeight);
        const float zd = wantedZ - mob.position.z;
        const float horizontal = std::sqrt(xd * xd + zd * zd);
        if (horizontal > 1.0e-5f)
            mob.wantedHeadYaw = AiMath::yawTowards(xd, zd);
        if (horizontal > 1.0e-5f || std::abs(yd) > 1.0e-5f) {
            mob.wantedHeadPitch = std::clamp(-std::atan2(yd, horizontal) * AiMath::RadToDeg,
                                             -Mob::MaxHeadPitch, Mob::MaxHeadPitch);
        }
        mob.headYawSpeed = yRotSpeed * 20.0f;
        mob.headPitchSpeed = xRotSpeed * 20.0f;
    } else {
        mob.wantedHeadYaw = mob.yaw; // back to looking where the body looks
        mob.wantedHeadPitch = 0.0f;
        mob.headYawSpeed = 200.0f;
        mob.headPitchSpeed = 200.0f;
    }
}

inline void JumpControl::tick() {
    mob.jumping = wantsJump;
    wantsJump = false;
}

// ======================================================================================
// PathNavigation
// ======================================================================================

inline bool PathNavigation::canUpdatePath() const {
    return mob.grounded || mob.isInWater();
}

inline std::optional<NavPath> PathNavigation::createPath(Vec3 target, int reachRange) {
    if (!canUpdatePath())
        return std::nullopt;
    const auto cell = [](float value) { return static_cast<int>(std::floor(value)); };

    // Same target cell as the path being followed: keep it (and its progress).
    if (path && !path->isDone() && cell(path->target.x) == cell(target.x) &&
        cell(path->target.y + 0.1f) == cell(target.y + 0.1f) &&
        cell(path->target.z) == cell(target.z)) {
        return path;
    }

    std::vector<Vec3> nodes =
        Pathfinder::findPath(mob.world(), mob.position, target, MaxExpansions, mob.wideBody);
    if (nodes.empty())
        return std::nullopt;

    if (reachRange > 0) {
        const int tx = cell(target.x);
        const int ty = cell(target.y + 0.1f);
        const int tz = cell(target.z);
        for (std::size_t index = 0; index < nodes.size(); ++index) {
            const int manhattan = std::abs(cell(nodes[index].x) - tx) +
                                  std::abs(cell(nodes[index].y + 0.1f) - ty) +
                                  std::abs(cell(nodes[index].z) - tz);
            if (manhattan <= reachRange) {
                nodes.resize(index + 1);
                break;
            }
        }
    }

    NavPath result;
    result.nodes = std::move(nodes);
    result.target = target;
    return result;
}

inline bool PathNavigation::moveTo(std::optional<NavPath> newPath, float speed) {
    if (!newPath) {
        path.reset();
        return false;
    }
    if (!path || !path->sameAs(*newPath))
        path = std::move(newPath);
    if (path->isDone())
        return false;
    speedModifier = speed;
    lastStuckCheck = tickCount;
    lastStuckPosition = mob.position;
    timeoutNode = static_cast<std::size_t>(-1);
    timeoutTimer = 0;
    return true;
}

inline bool PathNavigation::nextNodeIsAbove(float minimumRise) const {
    return path && !path->isDone() && path->nodes[path->next].y > mob.position.y + minimumRise;
}

inline void PathNavigation::tick() {
    ++tickCount;
    if (isDone())
        return;

    if (canUpdatePath()) {
        followThePath();
    } else {
        // In the air: skip a node we have already flown past.
        const Vec3& node = path->nodes[path->next];
        if (mob.position.y > node.y && !mob.grounded &&
            std::floor(mob.position.x) == std::floor(node.x) &&
            std::floor(mob.position.z) == std::floor(node.z)) {
            ++path->next;
        }
    }
    if (isDone())
        return;

    const Vec3& next = path->nodes[path->next];
    mob.moveControl.setWantedPosition(next.x, next.y, next.z, speedModifier);
}

inline void PathNavigation::followThePath() {
    const Vec3 mobPosition = mob.position;
    const float maxDistance = mob.width > 0.75f ? mob.width * 0.5f : 0.75f - mob.width * 0.5f;
    const Vec3& node = path->nodes[path->next];
    const bool close = std::abs(mobPosition.x - node.x) < maxDistance &&
                       std::abs(mobPosition.z - node.z) < maxDistance &&
                       std::abs(mobPosition.y - node.y) < 1.0f;
    if (close || shouldTargetNextNodeInDirection(mobPosition))
        ++path->next;
    doStuckDetection(mobPosition);
}

// Corner cutting: skip the current node when the mob is already past it on the way to the
// next one.
inline bool PathNavigation::shouldTargetNextNodeInDirection(Vec3 mobPosition) const {
    if (path->next + 1 >= path->nodes.size())
        return false;
    const Vec3 current = path->nodes[path->next];
    if (AiMath::distanceSqr(mobPosition, current) >= 4.0f)
        return false;
    const Vec3 next = path->nodes[path->next + 1];
    const Vec3 toCurrent = current - mobPosition;
    const Vec3 toNext = next - mobPosition;
    const float currentSqr = AiMath::lengthSqr(toCurrent);
    const float nextSqr = AiMath::lengthSqr(toNext);
    if (nextSqr < currentSqr || currentSqr < 0.5f) {
        return dot(normalize(toNext), normalize(toCurrent)) < 0.0f;
    }
    return false;
}

inline void PathNavigation::doStuckDetection(Vec3 mobPosition) {
    if (isDone())
        return;
    const float speedBlocksPerSecond = mob.movementSpeed * speedModifier;

    // Every 100 ticks (5 s): if the mob barely moved, give up on the path.
    if (tickCount - lastStuckCheck > 100) {
        const float threshold = std::max(0.4f, speedBlocksPerSecond * 5.0f * 0.06f);
        if (AiMath::distanceSqr(mobPosition, lastStuckPosition) < threshold * threshold) {
            stop();
        }
        lastStuckCheck = tickCount;
        lastStuckPosition = mobPosition;
        if (isDone())
            return;
    }

    // Spending far too long on the same node also cancels the path.
    const std::size_t index = path->next;
    if (index == timeoutNode) {
        timeoutTimer += tickCount - lastTimeoutCheck;
    } else {
        timeoutNode = index;
        timeoutTimer = 0;
        const float distance = AiMath::distance(mobPosition, path->nodes[index]);
        timeoutLimit = speedBlocksPerSecond > 0.0f
                           ? static_cast<double>(distance) / speedBlocksPerSecond * 20.0 * 18.7
                           : 0.0;
    }
    lastTimeoutCheck = tickCount;
    if (timeoutLimit > 0.0 && static_cast<double>(timeoutTimer) > timeoutLimit * 3.0) {
        timeoutNode = static_cast<std::size_t>(-1);
        timeoutTimer = 0;
        timeoutLimit = 0.0;
        stop();
    }
}
