#include "entities/mobs/hostile/slime/Slime.hpp"

#include "Player.hpp"
#include "entities/core/EntityPhysics.hpp"

#include <GL/glew.h>

#include <algorithm>
#include <cmath>
#include <random>

namespace {

constexpr float Pi = 3.14159265f;
constexpr float HopVelocity = 8.0f; // upward speed of a hop
constexpr float ChaseRange = 16.0f; // the player this close is hunted
constexpr float DespawnDistance = 100.0f;
constexpr float AttackReach = 0.25f; // gap between the two hit boxes
constexpr float AttackCooldownSeconds = 0.9f;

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

int clampSize(int size) {
    return size >= 4 ? 4 : (size >= 2 ? 2 : 1);
}

} // namespace

Slime::Slime(Vec3 feetPosition, int size)
    : Entity(feetPosition, 0.52f * static_cast<float>(clampSize(size)),
             0.52f * static_cast<float>(clampSize(size)),
             static_cast<float>(clampSize(size) * clampSize(size))),
      slimeSize(clampSize(size)) {
    yaw = randomRange(-180.0f, 180.0f);
    jumpTimer = randomRange(0.3f, 1.6f);
}

void Slime::onHurt(bool died) {
    pendingSounds.push_back(slimeSize > 1 ? MobSound::SlimeBig : MobSound::SlimeSmall);
    if (died && slimeSize > 1) {
        splitCount = 2 + static_cast<int>(randomRange(0.0f, 2.999f));
    }
    // SLIME_LOOT: a size-1 slime drops 0-2 slime balls
    if (died && slimeSize == 1) {
        const int balls = static_cast<int>(randomRange(0.0f, 2.999f));
        if (balls > 0) {
            ItemStack drop;
            drop.craftItem = CraftItem::SlimeBall;
            drop.count = balls;
            pendingDrops.push_back(drop);
        }
    }
}

int Slime::takeSplitCount() {
    const int count = splitCount;
    splitCount = 0;
    return count;
}

bool Slime::attackPlayer(Vec3 playerPosition) {
    if (dying || dead || slimeSize <= 1 || attackCooldown > 0.0f)
        return false;
    const float dx =
        std::max(0.0f, std::abs(position.x - playerPosition.x) - (width + Player::Width) * 0.5f);
    const float dz =
        std::max(0.0f, std::abs(position.z - playerPosition.z) - (width + Player::Width) * 0.5f);
    const float verticalGap = std::max({0.0f, playerPosition.y - (position.y + height),
                                        position.y - (playerPosition.y + Player::Height)});
    if (dx * dx + dz * dz > AttackReach * AttackReach || verticalGap > 0.4f)
        return false;
    attackCooldown = AttackCooldownSeconds;
    return true;
}

void Slime::update(World& world, Vec3 playerPosition, float deltaTime) {
    const float dxToPlayer = playerPosition.x - position.x;
    const float dzToPlayer = playerPosition.z - position.z;
    const float horizontalToPlayer = std::sqrt(dxToPlayer * dxToPlayer + dzToPlayer * dzToPlayer);
    if (horizontalToPlayer > DespawnDistance) {
        dead = true;
        return;
    }
    if (dying) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    attackCooldown = std::max(0.0f, attackCooldown - deltaTime);
    const bool chasing =
        horizontalToPlayer < ChaseRange && std::abs(playerPosition.y - position.y) < 6.0f;

    if (grounded) {
        if (!wasGrounded) { // just landed: squash
            stretch = -0.3f;
            jumpTimer = chasing ? randomRange(0.35f, 0.8f) : randomRange(0.7f, 2.0f);
        }
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        jumpTimer -= deltaTime;
        if (jumpTimer <= 0.0f) {
            bool hop = true;
            if (chasing && horizontalToPlayer > 0.05f) {
                hopDirection = {dxToPlayer / horizontalToPlayer, 0.0f,
                                dzToPlayer / horizontalToPlayer};
            } else if (randomRange(0.0f, 1.0f) < 0.75f) {
                const float angle = randomRange(-Pi, Pi);
                hopDirection = {std::sin(angle), 0.0f, std::cos(angle)};
            } else {
                hop = false; // rest a little longer
                jumpTimer = randomRange(0.6f, 1.6f);
            }
            if (hop) {
                hopSpeed = 2.0f + 0.35f * static_cast<float>(slimeSize);
                velocity.x = hopDirection.x * hopSpeed;
                velocity.z = hopDirection.z * hopSpeed;
                velocity.y = HopVelocity;
                stretch = 0.25f;
                pendingSounds.push_back(slimeSize > 1 ? MobSound::SlimeBig : MobSound::SlimeSmall);
            }
        }
    } else {
        velocity.x = hopDirection.x * hopSpeed;
        velocity.z = hopDirection.z * hopSpeed;
    }
    if (hopDirection.x != 0.0f || hopDirection.z != 0.0f) {
        const float target = std::atan2(hopDirection.x, hopDirection.z) * 57.29577951f;
        const float maxTurn = 360.0f * deltaTime;
        yaw = wrapDegrees(yaw + std::clamp(wrapDegrees(target - yaw), -maxTurn, maxTurn));
    }

    EntityPhysics::step(world, *this, deltaTime);
    wasGrounded = grounded;
    const float target = grounded ? 0.0f : 0.2f;
    stretch += (target - stretch) * std::min(1.0f, 12.0f * deltaTime);
}

void Slime::draw(GLuint shaderProgram) const {
    const SkinModel* inner = SlimeModel::inner();
    const SkinModel* outer = SlimeModel::outer();
    if (inner == nullptr || outer == nullptr)
        return;
    const float progress = deathProgress();
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    const float size = static_cast<float>(slimeSize);
    const float shrink = 1.0f - 0.85f * progress;
    const float scaleY = size * (1.0f + stretch) * shrink;
    const float scaleXZ = size / (1.0f + stretch * 0.5f) * shrink;
    const Vec3 scale{scaleXZ, scaleY, scaleXZ};
    inner->draw(shaderProgram, position, yaw, nullptr, 0, flash, 0.0f, nullptr, nullptr, 0.0f,
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f}, scale);
    // The outer shell is semi transparent (alpha 180 in the skin).
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
    outer->draw(shaderProgram, position, yaw, nullptr, 0, flash, 0.0f, nullptr, nullptr, 0.0f,
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f}, scale);
    glDisable(GL_BLEND);
}
