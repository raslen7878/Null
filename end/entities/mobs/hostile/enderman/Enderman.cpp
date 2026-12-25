#include "Enderman.hpp"

#include "Pose.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace {

float hash01(std::uint32_t value) {
    value ^= value >> 16U;
    value *= 0x7feb352dU;
    value ^= value >> 15U;
    value *= 0x846ca68bU;
    value ^= value >> 16U;
    return static_cast<float>(value & 0x00ffffffU) / 16777216.0f;
}

}

Enderman::Enderman(Vec3 feet, std::uint64_t seed) : brain(seed) {
    body.position = feet;
    body.width = Width;
    body.height = Height;
    body.yaw = static_cast<float>(seed % 628U) / 100.0f - Pi;
    pos = feet;
    puffSeed = static_cast<std::uint32_t>(seed) * 2654435761U + 17U;
}

void Enderman::burstPortalParticles(Vec3 at) {
    for (int i = 0; i < 28; ++i) {
        const std::uint32_t h = puffSeed += 0x9e3779b9U;
        const float angle = hash01(h) * 2.0f * Pi;
        const float reach = 0.2f + hash01(h + 1U) * 0.5f;
        portalPuffs.push_back({Vec3{at.x + std::cos(angle) * reach,
                                    at.y + hash01(h + 2U) * 2.8f,
                                    at.z + std::sin(angle) * reach},
                               Vec3{std::cos(angle) * 0.4f, 0.3f + hash01(h + 3U) * 0.6f,
                                    std::sin(angle) * 0.4f},
                               0.0f, 0.6f + hash01(h + 4U) * 0.5f, 0.6f});
    }
}

bool Enderman::damage(float amount) {
    if (currentHealth <= 0.0f || hurtTimer > 0.0f || !(amount > 0.0f)) return false;
    currentHealth = std::max(0.0f, currentHealth - amount);
    hurtTimer = HurtDuration;
    events.hurt = true;
    if (currentHealth <= 0.0f) {
        brain.die();
        events.death = true;
        burstPortalParticles(body.position);
    } else {
        brain.hurt();
    }
    return true;
}

EndermanEvents Enderman::takeEvents() {
    const EndermanEvents result = events;
    events = EndermanEvents{};
    return result;
}

void Enderman::update(float deltaTime, const EntityContext& context) {
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f) return;
    const float dt = std::min(deltaTime, 0.05f);
    hurtTimer = std::max(0.0f, hurtTimer - dt);

    for (Puff& puff : portalPuffs) {
        puff.age += dt;
        puff.position.x += puff.velocity.x * dt;
        puff.position.y += puff.velocity.y * dt;
        puff.position.z += puff.velocity.z * dt;
    }
    portalPuffs.erase(std::remove_if(portalPuffs.begin(), portalPuffs.end(),
                                     [](const Puff& puff) { return puff.age >= puff.life; }),
                      portalPuffs.end());

    if (dying()) {
        dyingTime += dt;
        walkStrength = 0.0f;
        pos = body.position;
        return;
    }

    animClock += dt;
    const Vec3 before = body.position;
    brain.update(body, dt, context);

    Vec3 from;
    Vec3 to;
    if (brain.takeTeleport(from, to)) {
        events.teleport = true;
        events.from = from;
        events.to = to;
        burstPortalParticles(from);
        burstPortalParticles(to);
        appear = 0.35f;   // it materialises squashed and stretches up
    }
    if (brain.takeStare()) events.stare = true;
    if (brain.takeScream()) events.scream = true;
    if (brain.takeIdle()) events.idle = true;

    // Walking animation follows the distance really walked (not a teleport).
    const float moved = std::sqrt((body.position.x - before.x) * (body.position.x - before.x)
                                  + (body.position.z - before.z) * (body.position.z - before.z));
    const bool teleported = events.teleport && events.to.x == body.position.x
        && events.to.z == body.position.z;
    const float walked = teleported ? 0.0f : moved;
    walkAngle += walked * 2.4f;
    walkStrength += (std::min(1.0f, walked / dt / 3.0f) - walkStrength) * std::min(1.0f, 8.0f * dt);

    // The head tips up or down towards the player once it has noticed them.
    float wantedPitch = 0.0f;
    if (brain.mouthOpen()) {
        const float dx = context.playerPosition.x - body.position.x;
        const float dz = context.playerPosition.z - body.position.z;
        const float dy = context.playerEye.y - (body.position.y + 2.55f);
        wantedPitch = std::clamp(std::atan2(dy, std::max(0.5f, std::sqrt(dx * dx + dz * dz))),
                                 -0.6f, 0.6f);
    }
    lookPitch += (wantedPitch - lookPitch) * std::min(1.0f, 8.0f * dt);

    // Body language: glances about while strolling, cocks its head when it
    // stares, shakes with rage, and flings its arms up when it is on you.
    const EndermanState state = brain.state();
    const float wantedGlance = (state == EndermanState::Wandering && walkStrength < 0.2f)
        ? 0.5f * std::sin(animClock * 0.8f) : 0.0f;
    glance += (wantedGlance - glance) * std::min(1.0f, 4.0f * dt);
    const float wantedTilt = state == EndermanState::Staring ? 0.35f : 0.0f;
    tilt += (wantedTilt - tilt) * std::min(1.0f, 6.0f * dt);
    const float toX = context.playerPosition.x - body.position.x;
    const float toZ = context.playerPosition.z - body.position.z;
    const bool closeToPlayer = std::sqrt(toX * toX + toZ * toZ) < 2.6f;
    const float wantedAttack = (state == EndermanState::Angry && closeToPlayer) ? 1.0f : 0.0f;
    attackAmount += (wantedAttack - attackAmount) * std::min(1.0f, 10.0f * dt);
    if (brain.mouthOpen()) {
        jitterSeed = jitterSeed * 1664525U + 1013904223U;
        jitterX = (hash01(jitterSeed) - 0.5f) * 0.05f;
        jitterZ = (hash01(jitterSeed + 77U) - 0.5f) * 0.05f;
    } else {
        jitterX = 0.0f;
        jitterZ = 0.0f;
    }
    appear += (1.0f - appear) * std::min(1.0f, 9.0f * dt);
    pos = body.position;
}

bool Enderman::raycast(Vec3 origin, Vec3 direction, float maxDistance, float& hitDistance) const {
    if (dying()) return false;
    const float half = Width * 0.5f;
    float t = 0.0f;
    if (!rayIntersectsBox(origin, direction,
                          Vec3{body.position.x - half, body.position.y, body.position.z - half},
                          Vec3{body.position.x + half, body.position.y + Height,
                               body.position.z + half}, t)
        || t > maxDistance) {
        return false;
    }
    hitDistance = t;
    return true;
}

}
