#include "NetherFireball.hpp"

#include "../../projectile_fwd.hpp"

#include <algorithm>
#include <cmath>

namespace nether {

std::unique_ptr<NetherEntity> makeGhastFireball(Vec3 feet, Vec3 velocity) {
    return std::make_unique<NetherFireball>(feet, velocity);
}

NetherFireball::NetherFireball(Vec3 feet, Vec3 velocity) : NetherEntity(feet) {
    entityWidth = Size;
    entityHeight = Size;
    velocityVector = velocity;
}

void NetherFireball::update(float deltaTime, Vec3 playerPosition) {
    (void)playerPosition;
    if (std::isfinite(deltaTime) && deltaTime > 0.0f) spinTime += deltaTime;
}

bool NetherFireball::hurt(float damage, Vec3 impulse) {
    (void)damage;
    if (exploded) return false;
    const float length = std::sqrt(impulse.x * impulse.x + impulse.y * impulse.y
                                   + impulse.z * impulse.z);
    if (length < 0.1f) return false;

    // Knocked back along the blow, faster than it came.
    velocityVector = Vec3{impulse.x / length * ReflectedSpeed,
                          impulse.y / length * ReflectedSpeed,
                          impulse.z / length * ReflectedSpeed};
    wasReflected = true;
    lifeLeft = 8.0f;
    return true;
}

FireballPose NetherFireball::pose() const {
    FireballPose p;
    p.center = exploded ? blastCenter
                        : Vec3{feetPosition.x, feetPosition.y + Size * 0.5f, feetPosition.z};
    p.spin = spinTime * 5.0f;
    p.exploding = exploded;
    p.explosion = exploded ? blastTime / BlastDuration : 0.0f;
    return p;
}

void NetherFireball::explode(Vec3 at, const EntityContext& context) {
    exploded = true;
    blastTime = 0.0f;
    blastCenter = at;
    velocityVector = Vec3{};
    queueSound(MobSound::Explode);

    // The player is hurt more the closer the blast.
    const Vec3 body{context.playerPosition.x, context.playerPosition.y + 0.9f,
                    context.playerPosition.z};
    const float dx = body.x - at.x;
    const float dy = body.y - at.y;
    const float dz = body.z - at.z;
    const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
    if (distance < BlastRadius && context.damagePlayer) {
        const float flat = std::sqrt(dx * dx + dz * dz);
        const Vec3 away = flat > 0.001f ? Vec3{dx / flat, 0.0f, dz / flat} : Vec3{};
        context.damagePlayer(std::max(1.0f, 6.0f * (1.0f - distance / BlastRadius)), away);
    }

    // The blast breaks the blocks around it and starts a few fires.
    if (context.explodeBlocks) {
        const std::vector<Vec3> fires = context.explodeBlocks(at, 2.4f);
        if (context.spawn) {
            for (const Vec3& place : fires) context.spawn(makeFlame(place));
        }
    }

    // Mobs nearby are hurt too, except Ghasts hit by their own fireball.
    if (context.damageMobsNear) {
        context.damageMobsNear(at, 3.0f, 6.0f,
                               wasReflected ? -1 : static_cast<int>(EntityType::Ghast));
    }
}

void NetherFireball::think(float rawDelta, const EntityContext& context) {
    if (!std::isfinite(rawDelta) || rawDelta <= 0.0f) return;
    const float dt = std::min(rawDelta, 0.05f);
    spinTime += dt;

    if (exploded) {
        blastTime += dt;
        if (blastTime >= BlastDuration) kill();
        return;
    }

    lifeLeft -= dt;
    if (lifeLeft <= 0.0f) {
        kill();
        return;
    }

    // Fly in small steps so nothing is skipped over.
    const float speed = std::sqrt(velocityVector.x * velocityVector.x
                                  + velocityVector.y * velocityVector.y
                                  + velocityVector.z * velocityVector.z);
    const int steps = std::max(1, static_cast<int>(std::ceil(speed * dt / 0.25f)));
    const float stepTime = dt / static_cast<float>(steps);

    for (int i = 0; i < steps; ++i) {
        Vec3 next = feetPosition;
        next.x += velocityVector.x * stepTime;
        next.y += velocityVector.y * stepTime;
        next.z += velocityVector.z * stepTime;
        const Vec3 center{next.x, next.y + Size * 0.5f, next.z};

        // A block stops it: it blows up where it was.
        if (context.solidAt
            && context.solidAt(static_cast<int>(std::floor(center.x)),
                               static_cast<int>(std::floor(center.y)),
                               static_cast<int>(std::floor(center.z)))) {
            explode(Vec3{feetPosition.x, feetPosition.y + Size * 0.5f, feetPosition.z}, context);
            return;
        }

        // The player: closest point of their body to the ball.
        const float halfPlayer = Player::Width * 0.5f;
        const float nearestX = std::clamp(center.x, context.playerPosition.x - halfPlayer,
                                          context.playerPosition.x + halfPlayer);
        const float nearestY = std::clamp(center.y, context.playerPosition.y,
                                          context.playerPosition.y + Player::Height);
        const float nearestZ = std::clamp(center.z, context.playerPosition.z - halfPlayer,
                                          context.playerPosition.z + halfPlayer);
        const float px = center.x - nearestX;
        const float py = center.y - nearestY;
        const float pz = center.z - nearestZ;
        const float reach = Size * 0.5f;
        if (px * px + py * py + pz * pz <= reach * reach) {
            feetPosition = next;
            explode(center, context);
            return;
        }

        // Mobs: a Ghast fireball bursts on any mob but a Ghast; a reflected one
        // bursts on anything, and a Ghast it hits dies at once.
        if (context.damageMobsNear) {
            const int hit = wasReflected
                ? context.damageMobsNear(center, reach, 1000.0f, -1)
                : context.damageMobsNear(center, reach, 6.0f, static_cast<int>(EntityType::Ghast));
            if (hit > 0) {
                feetPosition = next;
                explode(center, context);
                return;
            }
        }

        feetPosition = next;
    }
}

} // namespace nether
