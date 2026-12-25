#pragma once

#include "Entity.hpp"

namespace end_dim {

// A shulker's bullet: slow, homing, spinning. It bursts on a wall or on you.
class ShulkerBullet : public Entity {
public:
    static constexpr float Speed = 3.2f;       // blocks per second
    static constexpr float Lifetime = 9.0f;

    ShulkerBullet(Vec3 start, Vec3 target);

    void update(float deltaTime, const EntityContext& context) override;
    bool removable() const override { return finished; }

    // True once, when the bullet reaches the player.
    bool takeHit() {
        const bool hit = hitPending;
        hitPending = false;
        return hit;
    }
    float age() const { return ageSeconds; }
    // The player can knock it out of the air: a ray (unit direction) against a ball of 0.3 blocks.
    bool raycast(Vec3 origin, Vec3 direction, float maxDistance, float& hitDistance) const;
    void pop() { finished = true; }

private:
    Vec3 direction{0.0f, 0.0f, 1.0f};
    float ageSeconds{0.0f};
    bool finished{false};
    bool hitPending{false};
};

}
