#pragma once

#include "NetherGhastModel.hpp"
#include "../../../entities/NetherEntity.hpp"

namespace nether {

// A floating Ghast: drifts around open caves, and when it sees you it opens
// its mouth, charges for a second and throws a fireball, every few seconds.
class NetherGhast final : public NetherEntity {
public:
    static constexpr float MaxHealth = 10.0f;
    static constexpr float Size = 4.0f;

    explicit NetherGhast(Vec3 feetPosition = {});

    EntityType type() const override { return EntityType::Ghast; }

    // World-less fallback: just looks at the player.
    void update(float deltaTime, Vec3 playerPosition) override;
    void think(float deltaTime, const EntityContext& context) override;
    bool hurt(float damage, Vec3 impulse) override;

    bool affectedByGravity() const override { return false; }

    float health() const { return currentHealth; }
    bool dying() const { return isDying; }
    // True while the mouth is open (the shooting texture).
    bool charging() const { return chargeTime > 0.5f; }
    GhastPose pose() const;

private:
    static constexpr float HurtDuration = 0.4f;
    static constexpr float DeathDuration = 1.5f;

    void pickTarget(const EntityContext& context);
    bool pathClear(const EntityContext& context, Vec3 from, Vec3 to) const;
    void turnTowards(float targetHeading, float deltaTime);
    Vec3 center() const { return {feetPosition.x, feetPosition.y + Size * 0.5f, feetPosition.z}; }

    float heading{0.0f};
    float currentHealth{MaxHealth};
    float lifeTime{0.0f};
    float hurtTimer{0.0f};
    bool isDying{false};
    float deathTime{0.0f};

    Vec3 target{};
    bool hasTarget{false};
    float targetTimer{0.0f};
    float stuckTimer{0.0f};
    Vec3 lastPosition{};

    bool sawPlayer{false};
    float chargeTime{0.0f};
    float cooldown{2.0f};
    bool chargeSoundPlayed{false};
    float idleTimer{6.0f};
};

} // namespace nether
