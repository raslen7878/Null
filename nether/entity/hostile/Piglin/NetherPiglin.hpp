#pragma once

#include "NetherPiglinModel.hpp"
#include "../../../entities/NetherAI.hpp"
#include "../../../entities/NetherEntity.hpp"

namespace nether {

// What happened to a Piglin since the last look (for sounds).
struct PiglinEvents {
    bool hurt{false};
    bool death{false};
    bool angry{false};   // noticed the player / swung at them
    bool idle{false};
    bool step{false};
};

class NetherPiglin : public NetherEntity {
public:
    static constexpr float MaxHealth = 16.0f;
    static constexpr float AttackDamage = 5.0f;

    explicit NetherPiglin(Vec3 feetPosition = {});

    EntityType type() const override {
        return EntityType::Piglin;
    }

    // World-less fallback: just looks at the player.
    void update(float deltaTime, Vec3 playerPosition) override;
    void think(float deltaTime, const EntityContext& context) override;
    bool hurt(float damage, Vec3 impulse) override;

    float walkPhase() const { return walkAngle; }
    float animationPhase() const override { return walkAngle; }

    float health() const { return currentHealth; }
    bool dying() const { return isDying; }
    bool angered() const { return angerTimer > 0.0f; }
    PiglinPose pose() const;
    // PIGLIN_BARTER
    bool wantsBarter() const { return !isDying && !angered() && admireTimer <= 0.0f && !rewardDue; }
    void startAdmiring() { admireTimer = 6.0f; }
    bool takeBarterReward() {
        const bool due = rewardDue;
        rewardDue = false;
        return due;
    }
    PiglinEvents takeEvents();

protected:
    // ZOMBIFIED_PIGLIN: what a subclass may change.
    virtual bool keepsHunting() const { return true; }
    virtual float attackDamage() const { return AttackDamage; }
    float currentHealth{MaxHealth};
    float angerTimer{0.0f};
    bool alertPending{false};

private:
    static constexpr float HurtDuration = 0.4f;
    static constexpr float AttackDuration = 0.45f;
    static constexpr float DeathDuration = 1.0f;

    void turnTowards(float targetHeading, float deltaTime);
    bool inReach(Vec3 playerFeet) const;

    ai::Wander wander;
    ai::Chase chase;

    float heading{0.0f};
    float lifeTime{0.0f};
    float hurtTimer{0.0f};
    float knockbackTimer{0.0f};
    float attackCooldown{0.0f};
    float attackTimer{0.0f};
    bool hitPending{false};
    bool chaseActive{false};
    bool isDying{false};
    float deathTime{0.0f};

    Vec3 lastPosition{};
    float walkAngle{0.0f};
    float walkAmount{0.0f};
    int lastStepIndex{0};
    float blockedTime{0.0f};
    float idleTimer{3.0f};

    float headYaw{0.0f};
    float headPitch{0.0f};

    PiglinEvents events;
    float admireTimer{0.0f}; // PIGLIN_BARTER
    bool rewardDue{false};
};

} // namespace nether
