#pragma once

#include "EndermanBrain.hpp"
#include "Entity.hpp"
#include "EntityPhysics.hpp"
#include "Puff.hpp"

#include <cstdint>
#include <vector>

namespace end_dim {

// What happened to an Enderman since the last look (for sounds).
struct EndermanEvents {
    bool stare{false};
    bool scream{false};
    bool idle{false};
    bool hurt{false};
    bool death{false};
    bool teleport{false};
    Vec3 from{};
    Vec3 to{};
};

class Enderman : public Entity {
public:
    static constexpr float MaxHealth = 40.0f;
    static constexpr float Width = 0.6f;
    static constexpr float Height = 2.9f;
    static constexpr float DeathDuration = 1.2f;

    Enderman(Vec3 feet, std::uint64_t seed);

    void update(float deltaTime, const EntityContext& context) override;
    bool removable() const override { return dyingTime >= DeathDuration && portalPuffs.empty(); }

    // False while it is still invulnerable from the last hit, or dying.
    bool damage(float amount);
    bool raycast(Vec3 origin, Vec3 direction, float maxDistance, float& hitDistance) const;

    float health() const { return currentHealth; }
    bool dying() const { return brain.state() == EndermanState::Dying; }
    EndermanState state() const { return brain.state(); }
    EndermanEvents takeEvents();

    // --- for drawing ---------------------------------------------------
    float bodyYaw() const { return body.yaw; }
    float headPitch() const { return lookPitch; }
    float walkPhase() const { return walkAngle; }
    float walkAmount() const { return walkStrength; }
    bool mouthOpen() const { return brain.mouthOpen(); }
    float hurtFlash() const { return hurtTimer > 0.0f ? hurtTimer / HurtDuration : 0.0f; }
    // 0 standing .. 1 lying on its side.
    float fallen() const { return std::min(1.0f, dyingTime / 0.8f); }
    const std::vector<Puff>& portalParticles() const { return portalPuffs; }
    // Animation state.
    float animationTime() const { return animClock; }                // seconds
    float lookAround() const { return glance; }                      // head turn while strolling, radians
    float headTilt() const { return tilt; }                          // head cocked while staring, radians
    float armRaise() const { return attackAmount; }                  // 0..1 arms flung forward to attack
    float shakeX() const { return jitterX; }                         // angry trembling, blocks
    float shakeZ() const { return jitterZ; }
    float appearScale() const { return appear; }                     // < 1 right after a teleport

private:
    static constexpr float HurtDuration = 0.5f;

    WalkBody body;
    EndermanBrain brain;
    float currentHealth{MaxHealth};
    float hurtTimer{0.0f};
    float dyingTime{0.0f};
    float walkAngle{0.0f};
    float walkStrength{0.0f};
    float lookPitch{0.0f};
    bool hurtPending{false};
    float animClock{0.0f};
    float glance{0.0f};
    float tilt{0.0f};
    float attackAmount{0.0f};
    float jitterX{0.0f};
    float jitterZ{0.0f};
    float appear{1.0f};
    std::uint32_t jitterSeed{5};
    EndermanEvents events;
    std::vector<Puff> portalPuffs;
    std::uint32_t puffSeed{1};

    void burstPortalParticles(Vec3 at);
};

}
