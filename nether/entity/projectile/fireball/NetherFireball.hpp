#pragma once

#include "NetherFireballModel.hpp"
#include "../../../entities/NetherEntity.hpp"

namespace nether {

// A Ghast's fireball. It flies straight, blows up on a block, the player or
// (once reflected) a mob. Hitting it sends it back where you look.
class NetherFireball final : public NetherEntity {
public:
    static constexpr float Size = 1.0f;
    static constexpr float ReflectedSpeed = 14.0f;

    // feet = bottom of the ball; velocity in blocks per second.
    NetherFireball(Vec3 feet, Vec3 velocity);

    EntityType type() const override { return EntityType::Fireball; }

    void update(float deltaTime, Vec3 playerPosition) override;
    void think(float deltaTime, const EntityContext& context) override;
    bool hurt(float damage, Vec3 impulse) override;

    bool affectedByGravity() const override { return false; }
    bool usesPhysics() const override { return false; }

    bool reflected() const { return wasReflected; }
    bool exploding() const { return exploded; }
    FireballPose pose() const;

private:
    static constexpr float BlastDuration = 0.3f;
    static constexpr float BlastRadius = 4.5f;

    void explode(Vec3 at, const EntityContext& context);

    float lifeLeft{12.0f};
    float spinTime{0.0f};
    float blastTime{0.0f};
    bool exploded{false};
    bool wasReflected{false};
    Vec3 blastCenter{};
};

} // namespace nether
