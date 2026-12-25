#include "DragonBreath.hpp"

#include "Pose.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace {

void advance(std::vector<Puff>& puffs, float dt) {
    for (Puff& puff : puffs) {
        puff.age += dt;
        puff.position.x += puff.velocity.x * dt;
        puff.position.y += puff.velocity.y * dt;
        puff.position.z += puff.velocity.z * dt;
    }
    puffs.erase(std::remove_if(puffs.begin(), puffs.end(),
                               [](const Puff& puff) { return puff.age >= puff.life; }),
                puffs.end());
}

}

// ---- fireball ---------------------------------------------------------------

DragonFireball::DragonFireball(Vec3 start, Vec3 target) {
    pos = start;
    const float dx = target.x - start.x;
    const float dy = target.y - start.y;
    const float dz = target.z - start.z;
    const float length = std::sqrt(dx * dx + dy * dy + dz * dz);
    direction = length > 0.001f ? Vec3{dx / length, dy / length, dz / length} : Vec3{0.0f, -1.0f, 0.0f};
}

bool DragonFireball::takeImpact(Vec3& where) {
    if (!impactPending) return false;
    impactPending = false;
    where = impactAt;
    return true;
}

void DragonFireball::update(float deltaTime, const EntityContext& context) {
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f) return;
    const float dt = std::min(deltaTime, 0.05f);
    age += dt;
    advance(puffs, dt);
    if (exploded) return;

    // A puff behind the fireball every 0.04 s.
    trailTimer += dt;
    while (trailTimer >= 0.04f) {
        trailTimer -= 0.04f;
        puffs.push_back({pos, Vec3{0.0f, 0.3f, 0.0f}, 0.0f, 0.7f, 0.9f});
    }

    // Move in short steps so it cannot slip through a block.
    const float distance = Speed * dt;
    const int steps = std::max(1, static_cast<int>(std::ceil(distance / 0.4f)));
    const float step = distance / static_cast<float>(steps);
    for (int i = 0; i < steps && !exploded; ++i) {
        const Vec3 next{pos.x + direction.x * step, pos.y + direction.y * step,
                        pos.z + direction.z * step};
        const bool hitsBlock = context.isSolid
            && context.isSolid(static_cast<int>(std::floor(next.x)),
                               static_cast<int>(std::floor(next.y)),
                               static_cast<int>(std::floor(next.z)));
        const float px = next.x - context.playerPosition.x;
        const float py = next.y - context.playerPosition.y;
        const float pz = next.z - context.playerPosition.z;
        const bool hitsPlayer = px * px + py * py + pz * pz < 1.2f * 1.2f;
        if (hitsBlock || hitsPlayer) {
            exploded = true;
            impactPending = true;
            impactAt = pos;   // the last free spot, just above the block
            if (hitsBlock) {
                emit(std::make_unique<DragonBreathCloud>(
                    Vec3{pos.x, pos.y + 0.2f, pos.z}, static_cast<std::uint32_t>(age * 1000.0f) + 7U));
            }
        } else {
            pos = next;
        }
    }
    if (!exploded && age > MaxFlightTime) {
        exploded = true;   // it flew off into the void: it just fizzles out
    }
}

// ---- cloud ------------------------------------------------------------------

DragonBreathCloud::DragonBreathCloud(Vec3 centre, std::uint32_t seed) : random(seed) {
    pos = centre;
    // The burst on impact: a ring of big puffs thrown outwards.
    for (int i = 0; i < 50; ++i) {
        addPuff(Radius * 0.8f, 0.6f, uniform(1.0f, 1.8f), 1.4f, 1.6f);
    }
}

float DragonBreathCloud::uniform(float low, float high) {
    return std::uniform_real_distribution<float>(low, high)(random);
}

void DragonBreathCloud::addPuff(float spread, float up, float life, float size, float outward) {
    const float angle = uniform(0.0f, 2.0f * Pi);
    const float radius = std::sqrt(uniform(0.0f, 1.0f)) * spread;
    const float cx = std::cos(angle);
    const float cz = std::sin(angle);
    puffs.push_back({Vec3{pos.x + cx * radius, pos.y + uniform(0.0f, 0.4f), pos.z + cz * radius},
                     Vec3{cx * outward, up, cz * outward}, 0.0f, life, size});
}

void DragonBreathCloud::update(float deltaTime, const EntityContext&) {
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f) return;
    const float dt = std::min(deltaTime, 0.05f);
    age += dt;
    advance(puffs, dt);
    if (age < Lifetime) {
        // Thirty puffs a second keep the cloud alive, rising slowly.
        spawnTimer += dt;
        while (spawnTimer >= 1.0f / 30.0f) {
            spawnTimer -= 1.0f / 30.0f;
            if (puffs.size() < 400) addPuff(Radius, 0.5f, uniform(1.2f, 2.0f), 1.2f, 0.0f);
        }
    }
}

}
