#pragma once

#include "Entity.hpp"
#include "Puff.hpp"

#include <cstdint>
#include <random>
#include <vector>

namespace end_dim {

// The dragon's fireball: flies straight to where the player was when it was
// shot, trailing puffs, and bursts into a breath cloud on the first block.
class DragonFireball : public Entity {
public:
    static constexpr float Speed = 18.0f;        // blocks per second
    static constexpr float MaxFlightTime = 8.0f;

    DragonFireball(Vec3 start, Vec3 target);

    void update(float deltaTime, const EntityContext& context) override;
    bool removable() const override { return exploded && puffs.empty(); }

    bool flying() const { return !exploded; }
    // True once, right after the fireball hit something; `where` is the spot.
    bool takeImpact(Vec3& where);
    const std::vector<Puff>& trail() const { return puffs; }

private:
    Vec3 direction{};
    bool exploded{false};
    bool impactPending{false};
    Vec3 impactAt{};
    float age{0.0f};
    float trailTimer{0.0f};
    std::vector<Puff> puffs;
};

// The lingering cloud a fireball leaves where it lands: it bursts out, then
// keeps puffing for twenty seconds. (It does no damage yet: the player has no
// health in this game so far.)
class DragonBreathCloud : public Entity {
public:
    static constexpr float Lifetime = 20.0f;
    static constexpr float Radius = 3.0f;

    DragonBreathCloud(Vec3 centre, std::uint32_t seed);

    void update(float deltaTime, const EntityContext& context) override;
    bool removable() const override { return age >= Lifetime && puffs.empty(); }

    const std::vector<Puff>& cloud() const { return puffs; }

private:
    float age{0.0f};
    float spawnTimer{0.0f};
    std::mt19937 random;
    std::vector<Puff> puffs;

    float uniform(float low, float high);
    void addPuff(float spread, float up, float life, float size, float outward);
};

}
