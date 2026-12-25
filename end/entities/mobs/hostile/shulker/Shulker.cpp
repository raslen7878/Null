#include "Shulker.hpp"

#include "ShulkerBullet.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace {

// The direction from the cell towards the block the shell is stuck to.
Vec3 supportDirection(int attach) {
    switch (attach) {
    case 1: return Vec3{0.0f, 1.0f, 0.0f};
    case 2: return Vec3{0.0f, 0.0f, -1.0f};
    case 3: return Vec3{0.0f, 0.0f, 1.0f};
    case 4: return Vec3{-1.0f, 0.0f, 0.0f};
    case 5: return Vec3{1.0f, 0.0f, 0.0f};
    default: return Vec3{0.0f, -1.0f, 0.0f};
    }
}

// Turns the model's "up" (+y) to point away from the wall.
Pose attachRotation(int attach) {
    switch (attach) {
    case 1: return Pose::rotationX(Pi);
    case 2: return Pose::rotationX(Pi * 0.5f);
    case 3: return Pose::rotationX(-Pi * 0.5f);
    case 4: return Pose::rotationZ(-Pi * 0.5f);
    case 5: return Pose::rotationZ(Pi * 0.5f);
    default: return Pose{};
    }
}

bool lineClear(Vec3 from, Vec3 to, const std::function<bool(int, int, int)>& isSolid) {
    if (!isSolid) return true;
    const float dx = to.x - from.x;
    const float dy = to.y - from.y;
    const float dz = to.z - from.z;
    const float length = std::sqrt(dx * dx + dy * dy + dz * dz);
    const int steps = std::max(1, static_cast<int>(std::ceil(length / 0.25f)));
    for (int i = 1; i < steps; ++i) {
        const float t = static_cast<float>(i) / static_cast<float>(steps);
        if (isSolid(static_cast<int>(std::floor(from.x + dx * t)),
                    static_cast<int>(std::floor(from.y + dy * t)),
                    static_cast<int>(std::floor(from.z + dz * t)))) {
            return false;
        }
    }
    return true;
}

}

Pose shulkerRootPose(int attach, Vec3 cellCentre) {
    const Vec3 d = supportDirection(attach);
    // 0.495, not 0.5: the shell stands a hair in front of the wall, so its back face does not flicker with it.
    const Vec3 anchor{cellCentre.x + d.x * 0.495f, cellCentre.y + d.y * 0.495f, cellCentre.z + d.z * 0.495f};
    return Pose::translation(anchor) * attachRotation(attach)
        * Pose::translation(Vec3{0.0f, 24.0f / 16.0f, 0.0f}) * Pose::rotationZ(Pi);
}

Vec3 shulkerLidDirection(int attach) {
    const Vec3 d = supportDirection(attach);
    return Vec3{-d.x, -d.y, -d.z};
}

Shulker::Shulker(int cellX, int cellY, int cellZ, int attach, std::uint64_t seed)
    : cx(cellX), cy(cellY), cz(cellZ), stuck(std::clamp(attach, 0, 5)), hx(cellX), hy(cellY), hz(cellZ),
      randomState(static_cast<std::uint32_t>(seed) * 2654435761U
                  + static_cast<std::uint32_t>(cellX) * 73856093U
                  + static_cast<std::uint32_t>(cellY) * 19349663U
                  + static_cast<std::uint32_t>(cellZ) * 83492791U + 7U) {
    pos = centre();
    ambientTimer = 3.0f + random01() * 6.0f;
}

int Shulker::chooseAttach(const std::function<bool(int, int, int)>& isSolid, int x, int y, int z) {
    if (!isSolid) return 0;
    if (isSolid(x, y - 1, z)) return 0;
    if (isSolid(x, y, z - 1)) return 2;
    if (isSolid(x, y, z + 1)) return 3;
    if (isSolid(x - 1, y, z)) return 4;
    if (isSolid(x + 1, y, z)) return 5;
    if (isSolid(x, y + 1, z)) return 1;
    return 0;
}

float Shulker::random01() {
    randomState = randomState * 1664525U + 1013904223U;
    return static_cast<float>((randomState >> 8U) & 0xffffU) / 65536.0f;
}

ShulkerEvents Shulker::takeEvents() {
    const ShulkerEvents result = events;
    events = ShulkerEvents{};
    return result;
}

bool Shulker::damage(float amount) {
    if (currentHealth <= 0.0f || hurtTimer > 0.0f || !(amount > 0.0f)) return false;
    const bool shut = peekAmount < 0.3f;
    currentHealth = std::max(0.0f, currentHealth - amount * (shut ? 0.3f : 1.0f));
    hurtTimer = HurtDuration;
    if (currentHealth <= 0.0f) {
        events.death = true;
        return true;
    }
    if (shut) {
        events.hurtClosed = true;
        wantOpen = true;   // being hit makes it look out
        lostTime = 0.0f;
    } else {
        events.hurt = true;
        flinchTime = 1.2f;   // it slams its lid shut for a moment
        wantOpen = false;
    }
    // Badly hurt, it may hop to another wall (like the original).
    if (currentHealth < MaxHealth * 0.5f && random01() < 0.5f) teleportPending = true;
    return true;
}

bool Shulker::raycast(Vec3 origin, Vec3 direction, float maxDistance, float& hitDistance) const {
    if (dying()) return false;
    const Vec3 c = centre();
    const Vec3 lid = shulkerLidDirection(stuck);
    // Open, the lid rises up to a block above the shell: that part can be hit too.
    const float extra = peekAmount * 1.0f;
    float lo[3] = {c.x - 0.47f, c.y - 0.47f, c.z - 0.47f};
    float hi[3] = {c.x + 0.47f, c.y + 0.47f, c.z + 0.47f};
    const float up[3] = {lid.x, lid.y, lid.z};
    for (int axis = 0; axis < 3; ++axis) {
        if (up[axis] > 0.5f) hi[axis] += extra;
        if (up[axis] < -0.5f) lo[axis] -= extra;
    }
    const float o[3] = {origin.x, origin.y, origin.z};
    const float d[3] = {direction.x, direction.y, direction.z};
    float tNear = 0.0f;
    float tFar = maxDistance;
    for (int axis = 0; axis < 3; ++axis) {
        if (std::fabs(d[axis]) < 1e-6f) {
            if (o[axis] < lo[axis] || o[axis] > hi[axis]) return false;
            continue;
        }
        float t0 = (lo[axis] - o[axis]) / d[axis];
        float t1 = (hi[axis] - o[axis]) / d[axis];
        if (t0 > t1) std::swap(t0, t1);
        tNear = std::max(tNear, t0);
        tFar = std::min(tFar, t1);
        if (tNear > tFar) return false;
    }
    hitDistance = tNear;
    return true;
}

// Looks for another wall within 8 blocks (empty cell, solid block next to it) and moves there.
bool Shulker::tryTeleport(const EntityContext& context) {
    if (!context.isSolid) return false;
    for (int attempt = 0; attempt < 24; ++attempt) {
        const int x = cx + static_cast<int>(std::floor(random01() * 17.0f)) - 8;
        const int y = cy + static_cast<int>(std::floor(random01() * 17.0f)) - 8;
        const int z = cz + static_cast<int>(std::floor(random01() * 17.0f)) - 8;
        if (x == cx && y == cy && z == cz) continue;
        if (context.isSolid(x, y, z)) continue;
        const int wall = chooseAttach(context.isSolid, x, y, z);
        const Vec3 d = supportDirection(wall);
        if (!context.isSolid(x + static_cast<int>(d.x), y + static_cast<int>(d.y), z + static_cast<int>(d.z))) continue;
        // Not far from the player, so it stays in the fight.
        const float dx = context.playerEye.x - (static_cast<float>(x) + 0.5f);
        const float dy = context.playerEye.y - (static_cast<float>(y) + 0.5f);
        const float dz = context.playerEye.z - (static_cast<float>(z) + 0.5f);
        const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
        if (distance < 3.0f || distance > SightRange) continue;
        cx = x;
        cy = y;
        cz = z;
        stuck = wall;
        pos = centre();
        peekAmount = 0.0f;
        wantOpen = false;
        lostTime = 9.0f;
        shootTimer = 1.5f;
        events.teleport = true;
        return true;
    }
    return false;
}

void Shulker::update(float deltaTime, const EntityContext& context) {
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f) return;
    const float dt = std::min(deltaTime, 0.05f);
    hurtTimer = std::max(0.0f, hurtTimer - dt);
    pos = centre();

    if (dying()) {
        dyingTime += dt;
        peekAmount = std::max(0.0f, peekAmount - 2.0f * dt);
        return;
    }
    clock += dt;
    flinchTime = std::max(0.0f, flinchTime - dt);
    if (teleportPending) {
        teleportPending = false;
        tryTeleport(context);
    }

    // Does it see the player? Within range, in front of the wall, with nothing in between.
    const Vec3 here = centre();
    const Vec3 lid = shulkerLidDirection(stuck);
    const Vec3 eye = context.playerEye;
    const Vec3 start{here.x + lid.x * 0.45f, here.y + lid.y * 0.45f, here.z + lid.z * 0.45f};
    const float dx = eye.x - here.x;
    const float dy = eye.y - here.y;
    const float dz = eye.z - here.z;
    const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
    const bool inFront = distance < 0.001f || (dx * lid.x + dy * lid.y + dz * lid.z) / distance > -0.2f;
    const bool seen = distance < SightRange && inFront && lineClear(start, eye, context.isSolid);
    lostTime = seen ? 0.0f : lostTime + dt;

    const bool wasOpen = wantOpen;
    if (flinchTime > 0.0f) wantOpen = false;   // shut after a hit, opens again afterwards
    else if (seen) wantOpen = true;
    else if (lostTime > 2.0f) wantOpen = false;
    if (wantOpen && !wasOpen) events.open = true;
    if (!wantOpen && wasOpen) events.close = true;

    // The lid opens and shuts smoothly.
    const float step = 1.6f * dt;
    const float wanted = wantOpen ? 1.0f : 0.0f;
    peekAmount += std::clamp(wanted - peekAmount, -step, step);

    // A bullet every few seconds while it is wide open and sees you.
    if (wantOpen && peekAmount > 0.9f && seen) {
        shootTimer -= dt;
        if (shootTimer <= 0.0f) {
            shootTimer = 2.5f + random01() * 1.5f;
            events.shoot = true;
            emit(std::make_unique<ShulkerBullet>(start, context.playerPosition));
        }
    } else {
        shootTimer = std::max(shootTimer, 1.0f);
    }

    // Now and then it makes a noise while it is open.
    if (peekAmount > 0.5f) {
        ambientTimer -= dt;
        if (ambientTimer <= 0.0f) {
            ambientTimer = 5.0f + random01() * 8.0f;
            events.ambient = true;
        }
    }

    // The head turns to the player (in the model's own frame, so it works on any wall).
    float wantedYaw = 0.0f;
    float wantedPitch = 0.0f;
    if (peekAmount > 0.05f) {
        const Pose root = shulkerRootPose(stuck, here);
        const Vec3 d{eye.x - root.t.x, eye.y - root.t.y, eye.z - root.t.z};
        const float lx = root.m[0][0] * d.x + root.m[1][0] * d.y + root.m[2][0] * d.z;
        const float ly = root.m[0][1] * d.x + root.m[1][1] * d.y + root.m[2][1] * d.z;
        const float lz = root.m[0][2] * d.x + root.m[1][2] * d.y + root.m[2][2] * d.z;
        const float hx = lx;
        const float hy = ly - 12.0f / 16.0f;
        const float hz = lz;
        const float horizontal = std::sqrt(hx * hx + hz * hz);
        if (horizontal > 0.01f) wantedYaw = std::atan2(-hx, -hz);
        wantedPitch = std::clamp(std::atan2(hy, std::max(0.05f, horizontal)), -0.8f, 0.8f);
    }
    const float follow = std::min(1.0f, 6.0f * dt);
    headYawValue = wrapAngle(headYawValue + wrapAngle(wantedYaw - headYawValue) * follow);
    headPitchValue += (wantedPitch - headPitchValue) * follow;
}

}
