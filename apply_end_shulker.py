#!/usr/bin/env python3
"""apply_end_shulker.py - adds the Shulker (and its bullet) to the End.

    python3 apply_end_shulker.py

* New files in end/entities/mobs/hostile/shulker/: Shulker, ShulkerBullet, ShulkerModel.
* Shulkers stand where the End Cities have their Sentry spots (they appear when you get near a
  city; a killed one comes back next time, nothing about them is saved yet). Each sticks to the
  wall / floor / ceiling next to its cell.
* Closed it is almost immune (takes 30% damage); it opens when it sees you (18 blocks, clear
  line), looks at you and shoots a slow homing bullet every 2.5 - 4 seconds.
* A bullet that hits you makes you float up for 2.5 seconds (1.2 blocks/s, so about 3 blocks), then you fall.
  (the End has no health bar yet, so the bullet does no damage.)
* Sounds: end/assets/audio/shulker/ (ambient, hurt, hurt_closed, open, close, death, shoot).
* Textures: end/assets/textures/entity/shulker/shulker.png and spark.png.

Patches end/EndSound.hpp, end/EndSound.cpp, end/EndGame.cpp, end/CMakeLists.txt
(backups: *.before_end_shulker). Then re-run cmake and rebuild mini_end.
"""
import re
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

private:
    static constexpr float HurtDuration = 0.5f;

    int cx;
    int cy;
    int cz;
    int stuck;
    float currentHealth{MaxHealth};
    float hurtTimer{0.0f};
    float dyingTime{0.0f};
    float peekAmount{0.0f};
    float clock{0.0f};
    float lostTime{9.0f};
    float shootTimer{1.2f};
    float ambientTimer{4.0f};
    float headYawValue{0.0f};
    float headPitchValue{0.0f};
    bool wantOpen{false};
    std::uint32_t randomState;
    ShulkerEvents events;

    float random01();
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
    const Vec3 anchor{cellCentre.x + d.x * 0.5f, cellCentre.y + d.y * 0.5f, cellCentre.z + d.z * 0.5f};
    return Pose::translation(anchor) * attachRotation(attach)
        * Pose::translation(Vec3{0.0f, 24.0f / 16.0f, 0.0f}) * Pose::rotationZ(Pi);
}

Vec3 shulkerLidDirection(int attach) {
    const Vec3 d = supportDirection(attach);
    return Vec3{-d.x, -d.y, -d.z};
}

Shulker::Shulker(int cellX, int cellY, int cellZ, int attach, std::uint64_t seed)
    : cx(cellX), cy(cellY), cz(cellZ), stuck(std::clamp(attach, 0, 5)),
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
    } else {
        (shut ? events.hurtClosed : events.hurt) = true;
        wantOpen = true;   // being hit makes it look out
        lostTime = 0.0f;
    }
    return true;
}

bool Shulker::raycast(Vec3 origin, Vec3 direction, float maxDistance, float& hitDistance) const {
    if (dying()) return false;
    const Vec3 c = centre();
    const float lo[3] = {c.x - 0.47f, c.y - 0.47f, c.z - 0.47f};
    const float hi[3] = {c.x + 0.47f, c.y + 0.47f, c.z + 0.47f};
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
    if (seen) wantOpen = true;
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
    "ShulkerModel.hpp": r"""#pragma once

#include "Shulker.hpp"
#include "ShulkerBullet.hpp"
#include "SkinModel.hpp"

#include <vector>

namespace end_dim {

// The 64x64 shulker.png layout the model's texture coordinates follow.
constexpr SkinSheet ShulkerSheet{64, 64};
// The 64x32 spark.png layout of the bullet.
constexpr SkinSheet ShulkerBulletSheet{64, 32};

// Appends the shell (base, lid, head) in world space. With `textured` false the parts get a purple colour.
void buildShulkerVertices(const Shulker& shulker, bool textured, std::vector<SkinVertex>& out);
// Appends the bullet: three crossed boxes that spin.
void buildShulkerBulletVertices(const ShulkerBullet& bullet, bool textured, std::vector<SkinVertex>& out);

}
""",
    "ShulkerModel.cpp": r"""#include "ShulkerModel.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace {

// The original shulker model (y down, feet at y = 24).
constexpr SkinBox Base{-8, -8, -8, 16, 8, 16, 0, 28, false};
constexpr SkinBox Lid{-8, -16, -8, 16, 12, 16, 0, 0, false};
constexpr SkinBox Head{-3, 0, -3, 6, 6, 6, 0, 52, false};

}

void buildShulkerVertices(const Shulker& shulker, bool textured, std::vector<SkinVertex>& out) {
    float r = textured ? 1.0f : 0.59f;
    float g = textured ? 1.0f : 0.42f;
    float b = textured ? 1.0f : 0.61f;
    const float flash = shulker.hurtFlash();
    g *= 1.0f - 0.65f * flash;
    b *= 1.0f - 0.65f * flash;

    const std::size_t firstVertex = out.size();
    const Vec3 centre = shulker.position();
    const Pose root = shulkerRootPose(shulker.attach(), centre);

    // The lid rises and turns as it opens, and bobs a little once it is wide open.
    const float peek = shulker.peek();
    const float f1 = (0.5f + peek) * Pi;
    const float f2 = -1.0f + std::sin(f1);
    const float bob = f1 > Pi ? std::sin(shulker.animationTime() * 2.0f) * 0.7f : 0.0f;
    const float lidY = 16.0f + std::sin(f1) * 8.0f + bob;
    const float lidTurn = peek > 0.3f ? f2 * f2 * f2 * f2 * Pi * 0.125f : 0.0f;

    const auto put = [&](const Pose& pose, const SkinBox& box) {
        appendSkinBox(out, box, pose, ShulkerSheet, r, g, b);
    };
    put(root * Pose::part(Vec3{0.0f, 24.0f, 0.0f}, 0.0f, 0.0f, 0.0f), Base);
    put(root * Pose::part(Vec3{0.0f, lidY, 0.0f}, 0.0f, lidTurn, 0.0f), Lid);
    put(root * Pose::part(Vec3{0.0f, 12.0f, 0.0f}, shulker.headPitch(), shulker.headYaw(), 0.0f), Head);

    // Dying: it squashes down onto its wall.
    const float progress = shulker.dyingProgress();
    if (progress > 0.0f) {
        const float scale = std::max(0.0f, 1.0f - progress);
        const Vec3 lid = shulkerLidDirection(shulker.attach());
        const Vec3 wall{centre.x - lid.x * 0.5f, centre.y - lid.y * 0.5f, centre.z - lid.z * 0.5f};
        for (std::size_t i = firstVertex; i < out.size(); ++i) {
            out[i].x = wall.x + (out[i].x - wall.x) * scale;
            out[i].y = wall.y + (out[i].y - wall.y) * scale;
            out[i].z = wall.z + (out[i].z - wall.z) * scale;
        }
    }
}

void buildShulkerBulletVertices(const ShulkerBullet& bullet, bool textured, std::vector<SkinVertex>& out) {
    const float r = textured ? 1.0f : 0.85f;
    const float g = textured ? 1.0f : 0.8f;
    const float b = textured ? 1.0f : 0.95f;
    constexpr SkinBox PlaneZ{-4, -4, -1, 8, 8, 2, 0, 0, false};
    constexpr SkinBox PlaneX{-1, -4, -4, 2, 8, 8, 0, 10, false};
    constexpr SkinBox PlaneY{-4, -1, -4, 8, 2, 8, 20, 0, false};
    const std::size_t firstVertex = out.size();
    const Vec3 centre = bullet.position();
    const float spin = bullet.age();
    const Pose root = Pose::translation(centre) * Pose::rotationY(spin * 3.0f) * Pose::rotationX(spin * 2.2f);
    appendSkinBox(out, PlaneZ, root, ShulkerBulletSheet, r, g, b);
    appendSkinBox(out, PlaneX, root, ShulkerBulletSheet, r, g, b);
    appendSkinBox(out, PlaneY, root, ShulkerBulletSheet, r, g, b);
    // The original draws it at half size.
    for (std::size_t i = firstVertex; i < out.size(); ++i) {
        out[i].x = centre.x + (out[i].x - centre.x) * 0.6f;
        out[i].y = centre.y + (out[i].y - centre.y) * 0.6f;
        out[i].z = centre.z + (out[i].z - centre.z) * 0.6f;
    }
}

}
""",
}


def read(path):
    return path.read_text(encoding="utf-8")


def write(path, text):
    if path.exists():
        backup = path.with_name(path.name + ".before_end_shulker")
        if not backup.exists():
            shutil.copy2(path, backup)
    path.write_text(text, encoding="utf-8")
    print(f"patched {path}")


def once(text, old, new, what):
    if text.count(old) != 1:
        raise SystemExit(f"{what}: expected exactly one match, found {text.count(old)} - nothing written")
    return text.replace(old, new, 1)


def write_new_files():
    SHULKER_DIR.mkdir(parents=True, exist_ok=True)
    for name, body in NEW_FILES.items():
        write(SHULKER_DIR / name, body)


def patch_sound():
    hpp = END / "EndSound.hpp"
    text = read(hpp)
    if "ShulkerAmbient" not in text:
        text = once(text, "    EndermanPortal,     // portal*.ogg (teleporting)\n    Count\n",
                    "    EndermanPortal,     // portal*.ogg (teleporting)\n"
                    "    ShulkerAmbient,     // assets/audio/shulker/ambient*.ogg\n"
                    "    ShulkerHurt,        // hurt*.ogg\n"
                    "    ShulkerHurtClosed,  // hurt_closed*.ogg\n"
                    "    ShulkerOpen,        // open*.ogg\n"
                    "    ShulkerClose,       // close*.ogg\n"
                    "    ShulkerDeath,       // death*.ogg\n"
                    "    ShulkerShoot,       // shoot*.ogg\n"
                    "    Count\n", "EndSound.hpp")
        write(hpp, text)
    cpp = END / "EndSound.cpp"
    text = read(cpp)
    if "ShulkerAmbient" not in text:
        text = once(text, '        {Sound::EndermanPortal, "enderman", "portal"},\n',
                    '        {Sound::EndermanPortal, "enderman", "portal"},\n'
                    '        {Sound::ShulkerAmbient, "shulker", "ambient"},\n'
                    '        {Sound::ShulkerHurt, "shulker", "hurt"},\n'
                    '        {Sound::ShulkerHurtClosed, "shulker", "hurt_closed"},\n'
                    '        {Sound::ShulkerOpen, "shulker", "open"},\n'
                    '        {Sound::ShulkerClose, "shulker", "close"},\n'
                    '        {Sound::ShulkerDeath, "shulker", "death"},\n'
                    '        {Sound::ShulkerShoot, "shulker", "shoot"},\n', "EndSound.cpp sources")
        # "hurt" must not also pick up hurt_closed1.ogg: after the prefix comes a digit or the dot.
        text = once(text,
                    "        if (name.size() >= prefix.size() + 4 && name.compare(0, prefix.size(), prefix) == 0\n"
                    "            && entry.path().extension() == \".ogg\") {\n",
                    "        if (name.size() >= prefix.size() + 4 && name.compare(0, prefix.size(), prefix) == 0\n"
                    "            && entry.path().extension() == \".ogg\"\n"
                    "            && (std::isdigit(static_cast<unsigned char>(name[prefix.size()]))\n"
                    "                || name[prefix.size()] == '.')) {\n", "EndSound.cpp prefix")
        text = once(text, "#include <algorithm>\n", "#include <algorithm>\n#include <cctype>\n", "EndSound.cpp include")
        write(cpp, text)


def patch_cmake():
    path = END / "CMakeLists.txt"
    text = read(path)
    if "shulker" in text:
        return
    text = once(text, "    entities/mobs/hostile/enderman/EndermanModel.cpp\n)",
                "    entities/mobs/hostile/enderman/EndermanModel.cpp\n"
                "    entities/mobs/hostile/shulker/Shulker.cpp\n"
                "    entities/mobs/hostile/shulker/ShulkerBullet.cpp\n"
                "    entities/mobs/hostile/shulker/ShulkerModel.cpp\n)", "cmake sources")
    text = once(text, '    "${CMAKE_CURRENT_SOURCE_DIR}/entities/mobs/hostile/enderman"\n)',
                '    "${CMAKE_CURRENT_SOURCE_DIR}/entities/mobs/hostile/enderman"\n'
                '    "${CMAKE_CURRENT_SOURCE_DIR}/entities/mobs/hostile/shulker"\n)', "cmake includes")
    text = once(text, '    END_ENDERMAN_TEXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/entity/enderman"\n',
                '    END_ENDERMAN_TEXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/entity/enderman"\n'
                '    END_SHULKER_TEXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/entity/shulker"\n',
                "cmake define")
    write(path, text)


TEXTURES = '''    // Shulker skin and its bullet (optional).
    const std::string shulkerDirectory = END_SHULKER_TEXTURE_DIR;
    const GLuint shulkerTexture = ed::loadPngTexture((shulkerDirectory + "/shulker.png").c_str());
    const GLuint sparkTexture = ed::loadPngTexture((shulkerDirectory + "/spark.png").c_str());
    if (shulkerTexture == 0) std::cerr << "Shulkers will be drawn without a texture\\n";

'''

STATE = '''    ed::EntityManager entities;
    // Shulkers: the Sentry spots of the cities near the player wait here until their chunk exists.
    std::vector<std::array<int, 3>> pendingShulkers;
    std::set<std::pair<int, int>> shulkerCities;
    float shulkerScanTimer = 0.0f;
    // A shulker bullet makes you float for a short while.
    constexpr float LevitationSeconds = 2.5f;
    constexpr float LevitationSpeed = 1.2f;   // blocks per second
    float levitationTime = 0.0f;
'''

FRAME = '''        entities.update(deltaTime, context);

        // Shulkers appear at the Sentry spots of the End Cities you come near.
        shulkerScanTimer -= deltaTime;
        if (shulkerScanTimer <= 0.0f) {
            shulkerScanTimer = 1.5f;
            const int playerX = static_cast<int>(std::floor(feet.x));
            const int playerZ = static_cast<int>(std::floor(feet.z));
            if (static_cast<long long>(playerX) * playerX + static_cast<long long>(playerZ) * playerZ
                >= 900LL * 900LL) {
                const int cellX = floorDivide(playerX, ed::EndCity::CellSize);
                const int cellZ = floorDivide(playerZ, ed::EndCity::CellSize);
                for (int dz = -1; dz <= 1; ++dz) {
                    for (int dx = -1; dx <= 1; ++dx) {
                        const auto plan = ed::EndCity::planInCell(cellX + dx, cellZ + dz, Seed);
                        if (!plan || shulkerCities.count({cellX + dx, cellZ + dz}) > 0) continue;
                        if (playerX < plan->minX - 96 || playerX > plan->maxX + 96
                            || playerZ < plan->minZ - 96 || playerZ > plan->maxZ + 96) {
                            continue;
                        }
                        shulkerCities.insert({cellX + dx, cellZ + dz});
                        for (const ed::EndCityMarkerWorld& marker : ed::EndCity::markers(*plan)) {
                            if (marker.kind == ed::MarkerSentry) {
                                pendingShulkers.push_back({marker.x, marker.y, marker.z});
                            }
                        }
                    }
                }
            }
        }
        for (std::size_t i = 0; i < pendingShulkers.size();) {
            const std::array<int, 3> spot = pendingShulkers[i];
            if (chunks.find({floorDivide(spot[0], ed::Chunk::Size),
                             floorDivide(spot[2], ed::Chunk::Size)}) == chunks.end()) {
                ++i;
                continue;
            }
            const auto realSolid = [&](int x, int y, int z) {
                return ed::isSolidBlock(blockAt(chunks, x, y, z));
            };
            if (!realSolid(spot[0], spot[1], spot[2])) {
                entities.spawn<ed::Shulker>(spot[0], spot[1], spot[2],
                                            ed::Shulker::chooseAttach(realSolid, spot[0], spot[1], spot[2]),
                                            Seed);
            }
            pendingShulkers.erase(pendingShulkers.begin() + static_cast<std::ptrdiff_t>(i));
        }

        // Shulker sounds (quieter the farther away) and bullets that reached the player.
        entities.forEach<ed::Shulker>([&](ed::Shulker& shell) {
            const ed::ShulkerEvents shulkerEvents = shell.takeEvents();
            const ed::Vec3 at = shell.position();
            const float away = std::sqrt((at.x - eye.x) * (at.x - eye.x) + (at.y - eye.y) * (at.y - eye.y)
                                         + (at.z - eye.z) * (at.z - eye.z));
            const float hearing = std::clamp(1.0f - away / 40.0f, 0.0f, 1.0f);
            if (shulkerEvents.open) sounds.play(ed::Sound::ShulkerOpen, hearing);
            if (shulkerEvents.close) sounds.play(ed::Sound::ShulkerClose, hearing);
            if (shulkerEvents.shoot) sounds.play(ed::Sound::ShulkerShoot, hearing);
            if (shulkerEvents.ambient) sounds.play(ed::Sound::ShulkerAmbient, hearing);
            if (shulkerEvents.hurt) sounds.play(ed::Sound::ShulkerHurt, std::max(0.4f, hearing));
            if (shulkerEvents.hurtClosed) sounds.play(ed::Sound::ShulkerHurtClosed, std::max(0.4f, hearing));
            if (shulkerEvents.death) sounds.play(ed::Sound::ShulkerDeath, std::max(0.4f, hearing));
        });
        entities.forEach<ed::ShulkerBullet>([&](ed::ShulkerBullet& bullet) {
            if (bullet.takeHit()) {
                levitationTime = LevitationSeconds;
                lootMessage = "Levitation";
                lootMessageTimer = 1.5f;
            }
        });
        if (levitationTime > 0.0f && !flying) {
            levitationTime = std::max(0.0f, levitationTime - deltaTime);
            ed::Vec3 risen = player.position();
            risen.y += LevitationSpeed * deltaTime;
            if (ed::boxFree(risen, ed::Player::Width, ed::Player::Height, solidAt)) {
                player.teleport(risen);
            } else {
                levitationTime = 0.0f;   // the head hit a ceiling
            }
        }
'''

AIM = '''        // Shulkers: hold the button to hit the one in front of everything else.
        {
            ed::Shulker* aimedShell = nullptr;
            float shellDistance = DragonReach + 1.0f;
            entities.forEach<ed::Shulker>([&](ed::Shulker& shell) {
                float hit = 0.0f;
                if (shell.raycast(eye, viewDirection, DragonReach, hit) && hit < shellDistance) {
                    shellDistance = hit;
                    aimedShell = &shell;
                }
            });
            if (aimedShell != nullptr && shellDistance < blockDistance
                && (aimedCrystal < 0 || shellDistance < crystalDistance)) {
                hasAimedBlock = false;
                if (breakButtonDown && aimedShell->damage(3.0f)) {
                    const ed::Vec3 spot{eye.x + viewDirection.x * shellDistance,
                                        eye.y + viewDirection.y * shellDistance,
                                        eye.z + viewDirection.z * shellDistance};
                    spawnBurst(bursts, spot, ++explosionCounter, 10U);
                }
            }
        }

        // The dragon: hold the button to hit it while it is in front of everything else.
'''

RENDER = '''        // Shulkers (own skin) and their bullets (translucent sparks).
        shulkerVertices.clear();
        entities.forEach<ed::Shulker>([&](ed::Shulker& shell) {
            ed::buildShulkerVertices(shell, shulkerTexture != 0, shulkerVertices);
        });
        if (!shulkerVertices.empty()) {
            if (!uploadChunk(shulkerMesh, shulkerVertices)) {
                std::cerr << "Could not upload the shulkers\\n";
                failed = true;
                break;
            }
            glUniform1i(glGetUniformLocation(program, "useTexture"), shulkerTexture != 0 ? 1 : 0);
            if (shulkerTexture != 0) glBindTexture(GL_TEXTURE_2D, shulkerTexture);
            glBindVertexArray(shulkerMesh.vao);
            glDrawArrays(GL_TRIANGLES, 0, shulkerMesh.vertexCount);
        }
        bulletVertices.clear();
        entities.forEach<ed::ShulkerBullet>([&](ed::ShulkerBullet& bullet) {
            ed::buildShulkerBulletVertices(bullet, sparkTexture != 0, bulletVertices);
        });
        if (!bulletVertices.empty()) {
            if (!uploadChunk(bulletMesh, bulletVertices)) {
                std::cerr << "Could not upload the shulker bullets\\n";
                failed = true;
                break;
            }
            glUniform1i(glGetUniformLocation(program, "useTexture"), sparkTexture != 0 ? 1 : 0);
            if (sparkTexture != 0) glBindTexture(GL_TEXTURE_2D, sparkTexture);
            glEnable(GL_BLEND);
            glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
            glDepthMask(GL_FALSE);
            glBindVertexArray(bulletMesh.vao);
            glDrawArrays(GL_TRIANGLES, 0, bulletMesh.vertexCount);
            glDepthMask(GL_TRUE);
            glDisable(GL_BLEND);
        }

        // Death: beams of light burst out of the dragon (additive, no depth writes).
'''


def patch_game():
    path = END / "EndGame.cpp"
    text = read(path)
    if "buildShulkerVertices" in text:
        raise SystemExit("EndGame.cpp already has the shulker")
    text = once(text, '#include "EndermanModel.hpp"\n',
                '#include "EndermanModel.hpp"\n#include "ShulkerBullet.hpp"\n#include "Shulker.hpp"\n#include "ShulkerModel.hpp"\n',
                "includes")
    text = once(text, "#include <algorithm>\n", "#include <algorithm>\n#include <array>\n", "include array")
    text = once(text, "#ifndef END_AUDIO_DIR\n",
                '#ifndef END_SHULKER_TEXTURE_DIR\n#define END_SHULKER_TEXTURE_DIR "assets/textures/entity/shulker"\n#endif\n'
                "#ifndef END_AUDIO_DIR\n", "define")
    text = once(text, "    // Enderman skin and glowing eyes (optional).\n",
                TEXTURES + "    // Enderman skin and glowing eyes (optional).\n", "textures")
    text = once(text, "    RenderChunk endermanMesh;\n",
                "    RenderChunk endermanMesh;\n    RenderChunk shulkerMesh;\n    RenderChunk bulletMesh;\n"
                "    std::vector<Vertex> shulkerVertices;\n    std::vector<Vertex> bulletVertices;\n", "meshes")
    text = once(text, "    ed::EntityManager entities;\n", STATE, "state")
    text = once(text, "        entities.update(deltaTime, context);\n", FRAME, "frame")
    text = once(text, "        // The dragon: hold the button to hit it while it is in front of everything else.\n",
                AIM, "aim")
    text = once(text, "        // Death: beams of light burst out of the dragon (additive, no depth writes).\n",
                RENDER, "render")
    text = once(text, "    destroyMesh(endermanMesh);\n",
                "    destroyMesh(endermanMesh);\n    destroyMesh(shulkerMesh);\n    destroyMesh(bulletMesh);\n", "cleanup mesh")
    text = once(text, "    if (endermanTexture != 0) glDeleteTextures(1, &endermanTexture);\n",
                "    if (endermanTexture != 0) glDeleteTextures(1, &endermanTexture);\n"
                "    if (shulkerTexture != 0) glDeleteTextures(1, &shulkerTexture);\n"
                "    if (sparkTexture != 0) glDeleteTextures(1, &sparkTexture);\n", "cleanup texture")
    write(path, text)


def check_assets():
    textures = END / "assets" / "textures" / "entity" / "shulker"
    for name in ("shulker.png", "spark.png"):
        if not (textures / name).is_file():
            print(f"note: {textures / name} is missing (shulkers will be drawn without it)")
    sounds = END / "assets" / "audio" / "shulker"
    if not sounds.is_dir():
        print(f"note: put the shulker .ogg files in {sounds} (ambient*, hurt*, hurt_closed*, open*, close*, death*, shoot*)")


if __name__ == "__main__":
    write_new_files()
    patch_sound()
    patch_cmake()
    patch_game()
    check_assets()
    print("done: re-run cmake and rebuild mini_end")
