#pragma once

#include "NetherFireballModel.hpp"
#include "../../../entities/NetherEntity.hpp"

namespace nether {

// A Blaze's small fireball. It flies straight, sets the ground on fire where it
// lands, and hurts the player or a mob it hits. Hitting it sends it back.
class NetherBlazeFireball final : public NetherEntity {
public:
    static constexpr float Size = 0.5f;
    static constexpr float ReflectedSpeed = 14.0f;
    static constexpr float Damage = 5.0f;

    // feet = bottom of the ball; velocity in blocks per second.
    NetherBlazeFireball(Vec3 feet, Vec3 velocity);

    EntityType type() const override { return EntityType::BlazeFireball; }

    void update(float deltaTime, Vec3 playerPosition) override;
    void think(float deltaTime, const EntityContext& context) override;
    bool hurt(float damage, Vec3 impulse) override;

    bool affectedByGravity() const override { return false; }
    bool usesPhysics() const override { return false; }

    bool reflected() const { return wasReflected; }
    FireballPose pose() const;

private:
    // Sets the ground on fire at the last free cell the ball passed through.
    void land(const EntityContext& context);

    float lifeLeft{6.0f};
    float spinTime{0.0f};
    bool wasReflected{false};
};

} // namespace nether
