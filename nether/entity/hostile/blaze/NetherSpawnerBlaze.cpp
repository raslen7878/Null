#include "NetherSpawnerBlaze.hpp"

#include <cmath>

namespace nether {

NetherSpawnerBlaze::NetherSpawnerBlaze(Vec3 feet) : NetherEntity(feet) {
    entityWidth = 0.5f;
    entityHeight = 0.5f;
}

void NetherSpawnerBlaze::update(float deltaTime, Vec3 playerPosition) {
    (void)playerPosition;
    if (std::isfinite(deltaTime) && deltaTime > 0.0f) lifeTime += deltaTime;
}

void NetherSpawnerBlaze::think(float deltaTime, const EntityContext& context) {
    update(deltaTime, context.playerPosition);
    // Safety net: the game removes it with its spawner, but never leave one behind.
    const float dx = context.playerPosition.x - feetPosition.x;
    const float dz = context.playerPosition.z - feetPosition.z;
    if (dx * dx + dz * dz > 48.0f * 48.0f) kill();
}

BlazePose NetherSpawnerBlaze::pose() const {
    BlazePose p;
    p.position = feetPosition;
    p.heading = lifeTime * 1.2f;     // it turns slowly
    p.time = lifeTime;
    p.spin = lifeTime * 0.9f;        // its rods orbit
    p.charge = 0.35f;                // always a little hot
    p.scale = Scale;
    return p;
}

} // namespace nether
