#pragma once

#include "NetherWitherSkeletonModel.hpp"
#include "../../../entities/NetherAI.hpp"
#include "../../../entities/NetherEntity.hpp"

namespace nether {

// A Wither Skeleton: a tall skeleton of the Nether Fortress. It wanders; when it
// notices the player it hunts them along a path, raises its arms and chops.
class NetherWitherSkeleton final : public NetherEntity {
public:
    static constexpr float MaxHealth = 20.0f;
    static constexpr float AttackDamage = 8.0f;
    static constexpr float Width = 0.7f;
    static constexpr float Height = 2.4f;

    explicit NetherWitherSkeleton(Vec3 feetPosition = {});

    EntityType type() const override { return EntityType::WitherSkeleton; }

    // World-less fallback: just looks at the player.
    void update(float deltaTime, Vec3 playerPosition) override;
    void think(float deltaTime, const EntityContext& context) override;
    bool hurt(float damage, Vec3 impulse) override;

    float animationPhase() const override { return walkAngle; }

    float health() const { return currentHealth; }
    bool dying() const { return isDying; }
    bool hunting() const { return chaseActive; }
    WitherSkeletonPose pose() const;

private:
    static constexpr float HurtDuration = 0.4f;
    static constexpr float AttackDuration = 0.5f;
    static constexpr float DeathDuration = 1.0f;

    void turnTowards(float targetHeading, float deltaTime);
    bool inReach(Vec3 playerFeet) const;

    ai::Wander wander;
    ai::Chase chase;

    float heading{0.0f};
    float currentHealth{MaxHealth};
    float lifeTime{0.0f};
    float hurtTimer{0.0f};
    float knockbackTimer{0.0f};
    float attackCooldown{0.0f};
    float attackTimer{0.0f};
    bool hitPending{false};
    bool alertPending{false};
    bool chaseActive{false};
    bool isDying{false};
    float deathTime{0.0f};

    Vec3 lastPosition{};
    float walkAngle{0.0f};
    float walkAmount{0.0f};
    int lastStepIndex{0};
    float blockedTime{0.0f};
    float idleTimer{3.0f};
    float aggression{0.0f};

    float headYaw{0.0f};
    float headPitch{0.0f};
};

} // namespace nether
