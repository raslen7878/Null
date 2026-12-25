#pragma once

#include "NetherBlazeModel.hpp"
#include "../../../entities/NetherEntity.hpp"

namespace nether {

// A Blaze: a flying fire spirit of the Nether Fortress. It drifts about; when it
// sees you it circles around you, heats up and shoots bursts of small fireballs
// aimed where you are going. Below half health it is enraged.
class NetherBlaze final : public NetherEntity {
public:
    static constexpr float MaxHealth = 20.0f;
    static constexpr float Width = 0.6f;
    static constexpr float Height = 1.8f;

    explicit NetherBlaze(Vec3 feetPosition = {});

    EntityType type() const override { return EntityType::Blaze; }

    // World-less fallback: just looks at the player.
    void update(float deltaTime, Vec3 playerPosition) override;
    void think(float deltaTime, const EntityContext& context) override;
    bool hurt(float damage, Vec3 impulse) override;

    bool affectedByGravity() const override { return false; }

    float health() const { return currentHealth; }
    bool dying() const { return isDying; }
    // Below half health: bursts of 5, shorter pauses, faster circling.
    bool enraged() const { return currentHealth <= MaxHealth * 0.5f; }
    // From the start of the wind-up to the last fireball of the burst.
    bool shooting() const { return windUp > 0.0f || burstShotsLeft > 0; }
    // 0 calm .. 1 glowing hot.
    float charge() const { return heat; }
    BlazePose pose() const;

    // Where to aim a fireball so it meets a player who keeps moving: their eye plus
    // their velocity times (a bit less than) the time the fireball needs to get there.
    static Vec3 aimPoint(Vec3 from, Vec3 playerEye, Vec3 playerVelocity, float projectileSpeed);

private:
    static constexpr float HurtDuration = 0.4f;
    static constexpr float DeathDuration = 1.0f;

    void pickTarget(const EntityContext& context);
    bool pathClear(const EntityContext& context, Vec3 from, Vec3 to) const;
    void turnTowards(float targetHeading, float deltaTime);
    Vec3 center() const { return {feetPosition.x, feetPosition.y + Height * 0.5f, feetPosition.z}; }

    float heading{0.0f};
    float currentHealth{MaxHealth};
    float lifeTime{0.0f};
    float spinTime{0.0f};
    float hurtTimer{0.0f};
    bool isDying{false};
    float deathTime{0.0f};

    // Wandering.
    Vec3 target{};
    bool hasTarget{false};
    float targetTimer{0.0f};
    float stuckTimer{0.0f};
    Vec3 lastPosition{};

    // The player: what it has seen of their movement.
    bool sawPlayer{false};
    bool havePlayerSample{false};
    Vec3 lastPlayerPosition{};
    Vec3 playerVelocity{};

    // Circling.
    float orbitAngle{0.0f};
    float orbitDirection{1.0f};
    float orbitSpeed{0.5f};
    float orbitRadius{7.0f};
    float orbitTimer{0.0f};
    float flipCooldown{0.0f};
    float fleeTimer{0.0f};

    // Shooting.
    float windUp{0.0f};
    int burstShotsLeft{0};
    float shotTimer{0.0f};
    float cooldown{2.0f};
    float heat{0.0f};

    float idleTimer{6.0f};
};

} // namespace nether
