#!/usr/bin/env python3
"""apply_end_shulker_ai.py - a smarter shulker and better hits.

    python3 apply_end_shulker_ai.py

* Hit while its lid is open: it slams the lid shut for 1.2 s (a flinch), then looks out again.
  Hit while shut (30% damage): it opens to look at you, as before.
* Badly hurt (under half its health) it can hop to another wall within 8 blocks, still near you
  (the teleport sound is the enderman's portal sound for now). It keeps the city spot it came
  from, so a killed shulker stays killed (the save uses that spot).
* The target box grows with the lid: open, you can hit the lid and the head, not only the shell.
* Its bullets can be knocked out of the air: aim at one and hit.
* It starts shooting 0.8 s after it opens (was 1.2 s).

Rewrites end/entities/mobs/hostile/shulker/Shulker.hpp, Shulker.cpp, ShulkerBullet.hpp,
ShulkerBullet.cpp and patches end/EndGame.cpp (backups: *.before_end_shulker_ai).
Run it after apply_end_shulker.py (and its fixes). Then rebuild mini_end.
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "end").is_dir() else ROOT.parent
END = ROOT / "end"
SHULKER_DIR = END / "entities" / "mobs" / "hostile" / "shulker"

NEW_FILES = {
    "Shulker.hpp": r"""#pragma once

#include "Entity.hpp"
#include "Pose.hpp"

#include <cstdint>
#include <functional>

namespace end_dim {

// What happened to a shulker since the last look (for sounds).
struct ShulkerEvents {
    bool open{false};
    bool close{false};
    bool shoot{false};
    bool ambient{false};
    bool hurt{false};         // hit while the lid is open
    bool hurtClosed{false};   // hit while it is shut (a dull sound)
    bool death{false};
    bool teleport{false};     // it hopped to another wall
};

// Where the shell is stuck: 0 floor, 1 ceiling, 2 wall at -z, 3 wall at +z, 4 wall at -x, 5 wall at +x.
// Puts the model (drawn like the Enderman's: y down, flipped upright) with its feet on that face of the cell.
Pose shulkerRootPose(int attach, Vec3 cellCentre);
// The way the lid opens: a unit vector pointing away from the wall.
Vec3 shulkerLidDirection(int attach);

class Shulker : public Entity {
public:
    static constexpr float MaxHealth = 30.0f;
    static constexpr float DeathDuration = 0.9f;
    static constexpr float SightRange = 18.0f;

    Shulker(int cellX, int cellY, int cellZ, int attach, std::uint64_t seed);

    // The wall a shulker in this cell sticks to (the floor when there is a choice).
    static int chooseAttach(const std::function<bool(int, int, int)>& isSolid, int x, int y, int z);

    void update(float deltaTime, const EntityContext& context) override;
    bool removable() const override { return dyingTime >= DeathDuration; }

    // False while it is still invulnerable from the last hit, or dying. A shut shell takes much less.
    bool damage(float amount);
    bool raycast(Vec3 origin, Vec3 direction, float maxDistance, float& hitDistance) const;

    ShulkerEvents takeEvents();
    bool dying() const { return currentHealth <= 0.0f; }
    float health() const { return currentHealth; }

    // --- for drawing ---------------------------------------------------
    int attach() const { return stuck; }
    float peek() const { return peekAmount; }                       // 0 shut .. 1 wide open
    float hurtFlash() const { return hurtTimer > 0.0f ? hurtTimer / HurtDuration : 0.0f; }
    float headYaw() const { return headYawValue; }
    float headPitch() const { return headPitchValue; }
    float animationTime() const { return clock; }
    float dyingProgress() const { return std::min(1.0f, dyingTime / DeathDuration); }
    // The cell it was placed in by the city (it keeps this when it hops to another wall).
    int homeX() const { return hx; }
    int homeY() const { return hy; }
    int homeZ() const { return hz; }

private:
    static constexpr float HurtDuration = 0.5f;

    int cx;
    int cy;
    int cz;
    int stuck;
    int hx;
    int hy;
    int hz;
    float currentHealth{MaxHealth};
    float hurtTimer{0.0f};
    float dyingTime{0.0f};
    float peekAmount{0.0f};
    float clock{0.0f};
    float lostTime{9.0f};
    float shootTimer{0.8f};
    float flinchTime{0.0f};
    float ambientTimer{4.0f};
    float headYawValue{0.0f};
    float headPitchValue{0.0f};
    bool wantOpen{false};
    bool teleportPending{false};
    std::uint32_t randomState;
    ShulkerEvents events;

    float random01();
    bool tryTeleport(const EntityContext& context);
    Vec3 centre() const {
        return Vec3{static_cast<float>(cx) + 0.5f, static_cast<float>(cy) + 0.5f,
                    static_cast<float>(cz) + 0.5f};
    }
};

}
""",
    "Shulker.cpp": r"""#include "Shulker.hpp"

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
""",
    "ShulkerBullet.hpp": r"""#pragma once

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
""",
    "ShulkerBullet.cpp": r"""#include "ShulkerBullet.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace {

Vec3 normalised(Vec3 v, Vec3 fallback) {
    const float length = std::sqrt(v.x * v.x + v.y * v.y + v.z * v.z);
    if (!(length > 1e-5f)) return fallback;
    return Vec3{v.x / length, v.y / length, v.z / length};
}

}

ShulkerBullet::ShulkerBullet(Vec3 start, Vec3 target) {
    pos = start;
    direction = normalised(Vec3{target.x - start.x, target.y - start.y, target.z - start.z},
                           Vec3{0.0f, 1.0f, 0.0f});
}

bool ShulkerBullet::raycast(Vec3 origin, Vec3 direction, float maxDistance, float& hitDistance) const {
    if (finished) return false;
    constexpr float Radius = 0.3f;
    const float cx = pos.x - origin.x;
    const float cy = pos.y - origin.y;
    const float cz = pos.z - origin.z;
    const float along = cx * direction.x + cy * direction.y + cz * direction.z;
    if (along < 0.0f || along > maxDistance) return false;
    const float missSquared = cx * cx + cy * cy + cz * cz - along * along;
    if (missSquared > Radius * Radius) return false;
    hitDistance = std::max(0.0f, along - std::sqrt(Radius * Radius - missSquared));
    return true;
}

void ShulkerBullet::update(float deltaTime, const EntityContext& context) {
    if (finished || !std::isfinite(deltaTime) || deltaTime <= 0.0f) return;
    const float dt = std::min(deltaTime, 0.05f);
    ageSeconds += dt;
    if (ageSeconds >= Lifetime) {
        finished = true;
        return;
    }

    // It homes in a little: it turns towards the player, but only slowly.
    const Vec3 wanted = normalised(Vec3{context.playerPosition.x - pos.x,
                                        context.playerPosition.y - pos.y,
                                        context.playerPosition.z - pos.z}, direction);
    const float turn = std::min(1.0f, 1.6f * dt);
    direction = normalised(Vec3{direction.x + (wanted.x - direction.x) * turn,
                                direction.y + (wanted.y - direction.y) * turn,
                                direction.z + (wanted.z - direction.z) * turn}, direction);
    pos.x += direction.x * Speed * dt;
    pos.y += direction.y * Speed * dt;
    pos.z += direction.z * Speed * dt;

    if (ageSeconds > 0.15f && context.isSolid
        && context.isSolid(static_cast<int>(std::floor(pos.x)), static_cast<int>(std::floor(pos.y)),
                           static_cast<int>(std::floor(pos.z)))) {
        finished = true;
        return;
    }
    const float dx = pos.x - context.playerPosition.x;
    const float dy = pos.y - context.playerPosition.y;
    const float dz = pos.z - context.playerPosition.z;
    if (std::fabs(dx) < 0.55f && std::fabs(dz) < 0.55f && std::fabs(dy) < 1.0f) {
        hitPending = true;
        finished = true;
    }
}

}
""",
}


def write(path, text):
    if path.exists():
        backup = path.with_name(path.name + ".before_end_shulker_ai")
        if not backup.exists():
            shutil.copy2(path, backup)
    path.write_text(text, encoding="utf-8")
    print(f"patched {path}")


def once(text, old, new, what):
    if text.count(old) != 1:
        raise SystemExit(f"{what}: expected exactly one match, found {text.count(old)} - nothing written")
    return text.replace(old, new, 1)


BULLETS = '''        // Shulker bullets can be knocked out of the air.
        if (breakButtonDown) {
            ed::ShulkerBullet* knocked = nullptr;
            float knockedDistance = DragonReach + 1.0f;
            entities.forEach<ed::ShulkerBullet>([&](ed::ShulkerBullet& bullet) {
                float hit = 0.0f;
                if (bullet.raycast(eye, viewDirection, DragonReach, hit) && hit < knockedDistance) {
                    knockedDistance = hit;
                    knocked = &bullet;
                }
            });
            if (knocked != nullptr && knockedDistance < blockDistance) {
                const ed::Vec3 spot{eye.x + viewDirection.x * knockedDistance,
                                    eye.y + viewDirection.y * knockedDistance,
                                    eye.z + viewDirection.z * knockedDistance};
                knocked->pop();
                spawnBurst(bursts, spot, ++explosionCounter, 6U);
            }
        }

'''


def patch_game():
    path = END / "EndGame.cpp"
    text = path.read_text(encoding="utf-8")
    if "knocked out of the air" in text:
        raise SystemExit("EndGame.cpp already patched")
    if "ShulkerBullet" not in text:
        raise SystemExit("run apply_end_shulker.py first")
    text = once(text, "        // The dragon: hold the button to hit it while it is in front of everything else.\n",
                BULLETS + "        // The dragon: hold the button to hit it while it is in front of everything else.\n", "bullets")
    text = once(text, "            if (shulkerEvents.open) sounds.play(ed::Sound::ShulkerOpen, hearing);\n",
                "            if (shulkerEvents.teleport) sounds.play(ed::Sound::EndermanPortal, std::max(0.3f, hearing));\n"
                "            if (shulkerEvents.open) sounds.play(ed::Sound::ShulkerOpen, hearing);\n", "teleport sound")
    old = ("                killedShulkers.insert({static_cast<int>(std::floor(at.x)),\n"
           "                                       static_cast<int>(std::floor(at.y)),\n"
           "                                       static_cast<int>(std::floor(at.z))});\n")
    if old in text:
        text = text.replace(old, "                killedShulkers.insert({shell.homeX(), shell.homeY(), shell.homeZ()});\n", 1)
        print("kills are saved with the city spot")
    write(path, text)


if __name__ == "__main__":
    if not SHULKER_DIR.is_dir():
        raise SystemExit("run apply_end_shulker.py first")
    for name, body in NEW_FILES.items():
        write(SHULKER_DIR / name, body)
    patch_game()
    print("done: rebuild mini_end")
