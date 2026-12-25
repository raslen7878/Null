#include "NetherBlazeFireball.hpp"

#include "../../projectile_fwd.hpp"

#include <algorithm>
#include <cmath>

namespace nether {

std::unique_ptr<NetherEntity> makeBlazeFireball(Vec3 feet, Vec3 velocity) {
    return std::make_unique<NetherBlazeFireball>(feet, velocity);
}

NetherBlazeFireball::NetherBlazeFireball(Vec3 feet, Vec3 velocity) : NetherEntity(feet) {
    entityWidth = Size;
    entityHeight = Size;
    velocityVector = velocity;
}

void NetherBlazeFireball::update(float deltaTime, Vec3 playerPosition) {
    (void)playerPosition;
    if (std::isfinite(deltaTime) && deltaTime > 0.0f) spinTime += deltaTime;
}

bool NetherBlazeFireball::hurt(float damage, Vec3 impulse) {
    (void)damage;
    const float length = std::sqrt(impulse.x * impulse.x + impulse.y * impulse.y
                                   + impulse.z * impulse.z);
    if (length < 0.1f) return false;

    // Knocked back along the blow, faster than it came.
    velocityVector = Vec3{impulse.x / length * ReflectedSpeed,
                          impulse.y / length * ReflectedSpeed,
                          impulse.z / length * ReflectedSpeed};
    wasReflected = true;
    lifeLeft = 6.0f;
    return true;
}

FireballPose NetherBlazeFireball::pose() const {
    FireballPose p;
    p.center = Vec3{feetPosition.x, feetPosition.y + Size * 0.5f, feetPosition.z};
    p.spin = spinTime * 7.0f;
    p.scale = 0.4f;   // a small sprite next to the Ghast's fireball
    return p;
}

void NetherBlazeFireball::land(const EntityContext& context) {
    if (!context.spawn || !context.solidAt) return;
    const int x = static_cast<int>(std::floor(feetPosition.x));
    const int z = static_cast<int>(std::floor(feetPosition.z));
    const int y = static_cast<int>(std::floor(feetPosition.y + Size * 0.5f));
    for (int drop = 0; drop <= 1; ++drop) {
        const int cellY = y - drop;
        if (context.solidAt(x, cellY, z) || !context.solidAt(x, cellY - 1, z)) continue;
        if (context.liquidAt && context.liquidAt(x, cellY, z)) continue;
        context.spawn(makeFlame(Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(cellY),
                                     static_cast<float>(z) + 0.5f}));
        return;
    }
}

void NetherBlazeFireball::think(float rawDelta, const EntityContext& context) {
    if (!std::isfinite(rawDelta) || rawDelta <= 0.0f) return;
    const float dt = std::min(rawDelta, 0.05f);
    spinTime += dt;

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

        // A block stops it: it burns where it was.
        if (context.solidAt
            && context.solidAt(static_cast<int>(std::floor(center.x)),
                               static_cast<int>(std::floor(center.y)),
                               static_cast<int>(std::floor(center.z)))) {
            land(context);
            kill();
            return;
        }

        const float reach = Size * 0.5f;

        // The player (a reflected ball passes through them).
        if (!wasReflected) {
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
            if (px * px + py * py + pz * pz <= reach * reach) {
                if (context.damagePlayer) {
                    const float flat = std::sqrt(velocityVector.x * velocityVector.x
                                                 + velocityVector.z * velocityVector.z);
                    const Vec3 away = flat > 0.001f
                        ? Vec3{velocityVector.x / flat, 0.0f, velocityVector.z / flat} : Vec3{};
                    context.damagePlayer(Damage, away);
                }
                feetPosition = next;
                kill();
                return;
            }
        }

        // Mobs: a Blaze's ball spares Blazes; a reflected one hits anything and
        // a Blaze it hits dies at once.
        if (context.damageMobsNear) {
            const int hit = wasReflected
                ? context.damageMobsNear(center, reach, 1000.0f, -1)
                : context.damageMobsNear(center, reach, Damage, static_cast<int>(EntityType::Blaze));
            if (hit > 0) {
                feetPosition = next;
                kill();
                return;
            }
        }

        feetPosition = next;
    }
}

} // namespace nether
