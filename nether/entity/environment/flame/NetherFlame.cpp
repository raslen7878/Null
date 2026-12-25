#include "NetherFlame.hpp"

#include "../../projectile_fwd.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace nether {

std::unique_ptr<NetherEntity> makeFlame(Vec3 feet) {
    return std::make_unique<NetherFlame>(feet);
}

NetherFlame::NetherFlame(Vec3 feet) : NetherEntity(feet) {
    entityWidth = 0.8f;
    entityHeight = 1.0f;

    // Every flame burns a little differently long (10 to 16 seconds).
    std::uint32_t seed = static_cast<std::uint32_t>(static_cast<std::int32_t>(std::floor(feet.x * 17.0f))) * 73856093U
        ^ static_cast<std::uint32_t>(static_cast<std::int32_t>(std::floor(feet.z * 17.0f))) * 19349663U
        ^ static_cast<std::uint32_t>(static_cast<std::int32_t>(std::floor(feet.y * 17.0f))) * 83492791U;
    seed ^= seed >> 13U;
    seed *= 0x5bd1e995U;
    seed ^= seed >> 15U;
    life = 10.0f + 6.0f * static_cast<float>(seed & 0xffffU) / 65536.0f;
    age = 0.0f;
    burnTimer = 0.5f;
}

void NetherFlame::update(float deltaTime, Vec3 playerPosition) {
    (void)playerPosition;
    if (std::isfinite(deltaTime) && deltaTime > 0.0f) {
        age += deltaTime;
        if (age >= life) kill();
    }
}

FlamePose NetherFlame::pose() const {
    FlamePose p;
    p.position = feetPosition;
    p.time = age;
    // The original alternates the two textures by (x + y + z) of the block.
    const int parity = static_cast<int>(std::floor(feetPosition.x))
        + static_cast<int>(std::floor(feetPosition.y + 0.1f))
        + static_cast<int>(std::floor(feetPosition.z));
    p.variant = (parity & 1) != 0 ? 1 : 0;
    p.size = 1.0f;   // full size until the moment it goes out
    return p;
}

void NetherFlame::think(float rawDelta, const EntityContext& context) {
    if (!std::isfinite(rawDelta) || rawDelta <= 0.0f) return;
    const float dt = std::min(rawDelta, 0.05f);
    age += dt;
    if (age >= life) {
        kill();
        return;
    }

    // Lava put it out, and so does a block that appeared inside it.
    const int cellX = static_cast<int>(std::floor(feetPosition.x));
    const int cellY = static_cast<int>(std::floor(feetPosition.y + 0.1f));
    const int cellZ = static_cast<int>(std::floor(feetPosition.z));
    if ((context.liquidAt && context.liquidAt(cellX, cellY, cellZ))
        || (context.solidAt && context.solidAt(cellX, cellY, cellZ))) {
        kill();
        return;
    }

    // Standing in the fire hurts, twice a second.
    burnTimer -= dt;
    if (burnTimer > 0.0f || !context.damagePlayer) return;
    const float dx = std::abs(context.playerPosition.x - feetPosition.x);
    const float dz = std::abs(context.playerPosition.z - feetPosition.z);
    const bool insideX = dx < 0.4f + Player::Width * 0.5f - 0.1f;
    const bool insideZ = dz < 0.4f + Player::Width * 0.5f - 0.1f;
    const bool insideY = context.playerPosition.y < feetPosition.y + 1.0f
        && context.playerPosition.y + Player::Height > feetPosition.y;
    if (insideX && insideZ && insideY) {
        burnTimer = 0.5f;
        context.damagePlayer(1.0f, Vec3{});
    } else {
        burnTimer = 0.0f;
    }
}

} // namespace nether
