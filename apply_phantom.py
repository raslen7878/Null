#!/usr/bin/env python3
"""REDSTONE_PHANTOM: the phantom (night flyer that comes when you have not slept for 3 days).

Run from the project root:   python3 apply_phantom.py [--dry-run]
New files (src/entities/mobs/hostile/phantom/): Phantom.hpp/.cpp, PhantomModel.hpp/.cpp
  - flies (no gravity), 0.9 x 0.5, 20 hp, flaps its wings, glowing eyes layer
  - the vanilla flight AI: circles around an anchor point, then swoops at you and bites (6)
    and goes back to circling; it burns in daylight under open sky; it never touches creative players
  - spawns like vanilla's PhantomSpawner: every 60-120 s, at night, if you stand under open
    sky and have not slept for 3 days (3 day cycles = 1800 s), 1-3 phantoms come 20-35 blocks
    above you. Sleeping in a bed resets the counter. Phantom::Insomnia = false turns it off.
  - 5 xp like the zombie; F2 puts one in the sky where you look
Edits: Entity.hpp (MobType::Phantom), main.cpp (include, model init/shutdown, daylight, attack,
xp, spawner, sleep reset, debug key). CMakeLists is globbed.
Not included: phantom membrane (no use for it yet), sounds (no audio files yet), cats scaring it.
Backups: *.before_phantom. Writes nothing unless every anchor is found.
"""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_PHANTOM"
DRY = "--dry-run" in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


def find(name, hint=None):
    if hint and (Path(hint) / name).is_file():
        return Path(hint) / name
    hits = [h for h in Path(".").rglob(name) if ".before" not in h.name and "build" not in h.parts]
    if hint:
        hits = [h for h in hits if hint.replace("\\", "/") in h.as_posix()] or hits
    return hits[0] if len(hits) == 1 else None


entity_p = find("Entity.hpp", "src/entities/core")
main_p = find("main.cpp", "src")
if not entity_p or not main_p:
    die("Entity.hpp or main.cpp not found. Run from the project root.")

DIR = Path("src/entities/mobs/hostile/phantom")
NEW_FILES = {}

NEW_FILES["PhantomModel.hpp"] = r'''#pragma once
// REDSTONE_PHANTOM
#include "entities/render/SkinModel.hpp"

namespace PhantomModel {

// The skin is the vanilla 64 x 64 phantom. Wing tips follow the wing bases, the tail tip the tail.
enum Part : std::size_t {
    Body, Head, TailBase, TailTip, LeftWingBase, LeftWingTip, RightWingBase, RightWingTip, PartCount
};

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
const SkinModel* get();
const SkinModel* getEyes();   // the same parts with the glowing eyes picture (may be null)

}
'''

NEW_FILES["PhantomModel.cpp"] = r'''#include "entities/mobs/hostile/phantom/PhantomModel.hpp"

// REDSTONE_PHANTOM
#include <iostream>
#include <memory>
#include <utility>
#include <vector>

namespace {

constexpr float PixelScale = 1.0f / 16.0f;
constexpr const char* SkinPath = "assets/textures/entity/phantom/phantom.png";
constexpr const char* EyesPath = "assets/textures/entity/phantom/phantom_eyes.png";

std::unique_ptr<SkinModel> bodyModel;
std::unique_ptr<SkinModel> eyesModel;

// Vanilla PhantomModel written in this game's axes (x stays, y up, z forward): a vanilla
// (x, y, z) box corner becomes (x, -y, -z). The model root is 3 px above the feet.
std::vector<ModelPart> makeParts(float inflate) {
    using namespace PhantomModel;
    std::vector<ModelPart> parts(PartCount);
    parts[Body] = {{0.0f, 3.0f, 0.0f}, {-3.0f, -1.0f, -1.0f}, {2.0f, 2.0f, 8.0f}, 0, 8};
    parts[Head] = {{0.0f, 2.0f, 7.0f}, {-4.0f, -1.0f, 0.0f}, {3.0f, 2.0f, 5.0f}, 0, 0};
    parts[Head].parent = Body;
    parts[TailBase] = {{0.0f, 5.0f, -1.0f}, {-2.0f, -2.0f, -6.0f}, {1.0f, 0.0f, 0.0f}, 3, 20};
    parts[TailBase].parent = Body;
    parts[TailTip] = {{0.0f, 4.5f, -7.0f}, {-1.0f, -1.0f, -6.0f}, {0.0f, 0.0f, 0.0f}, 4, 29};
    parts[TailTip].parent = TailBase;
    parts[LeftWingBase] = {{2.0f, 5.0f, 8.0f}, {0.0f, -2.0f, -9.0f}, {6.0f, 0.0f, 0.0f}, 23, 12};
    parts[LeftWingBase].parent = Body;
    parts[LeftWingTip] = {{8.0f, 5.0f, 8.0f}, {0.0f, -1.0f, -9.0f}, {13.0f, 0.0f, 0.0f}, 16, 24};
    parts[LeftWingTip].parent = LeftWingBase;
    parts[RightWingBase] = {{-3.0f, 5.0f, 8.0f}, {-6.0f, -2.0f, -9.0f}, {0.0f, 0.0f, 0.0f}, 23, 12};
    parts[RightWingBase].parent = Body;
    parts[RightWingTip] = {{-9.0f, 5.0f, 8.0f}, {-13.0f, -1.0f, -9.0f}, {0.0f, 0.0f, 0.0f}, 16, 24};
    parts[RightWingTip].parent = RightWingBase;
    for (ModelPart& part : parts) part.inflate = inflate;
    return parts;
}

}

namespace PhantomModel {

bool initialize() {
    shutdown();
    bodyModel = std::make_unique<SkinModel>(SkinPath, makeParts(0.0f), PixelScale);
    if (!bodyModel->isValid()) {
        std::cerr << "Could not load the phantom skin '" << SkinPath << "'\n";
        bodyModel.reset();
        return false;
    }
    eyesModel = std::make_unique<SkinModel>(EyesPath, makeParts(0.03f), PixelScale);
    if (!eyesModel->isValid()) {
        std::cerr << "Phantom eyes unavailable ('" << EyesPath << "')\n";
        eyesModel.reset();
    }
    return true;
}

void shutdown() {
    bodyModel.reset();
    eyesModel.reset();
}

const SkinModel* get() { return bodyModel.get(); }
const SkinModel* getEyes() { return eyesModel.get(); }

}
'''

NEW_FILES["Phantom.hpp"] = r'''#pragma once
// REDSTONE_PHANTOM

#include "entities/core/Entity.hpp"
#include "entities/mobs/hostile/phantom/PhantomModel.hpp"

// The vanilla phantom: no gravity, no pathfinding. It circles around an anchor point high above
// its prey (CIRCLE), then dives at the player (SWOOP), bites once and starts over.
class Phantom : public Entity {
public:
    // false: no natural phantoms (vanilla gamerule doInsomnia / spawn_phantoms)
    static inline bool Insomnia{true};
    // Seconds since the player last slept; main adds the time and a bed sets it to 0.
    static inline float timeSinceRest{0.0f};
    // 3 day cycles without sleep before they start to come.
    static constexpr float RestSeconds = 1800.0f;

    explicit Phantom(Vec3 feetPosition);

    MobType mobType() const override { return MobType::Phantom; }

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    // main calls this every frame: true when it bit the player since the last call.
    bool attackPlayer(Vec3 playerPosition) {
        (void)playerPosition;
        const bool value = pendingHit;
        pendingHit = false;
        return value;
    }

    // main tells every phantom whether it is day (they burn under open sky).
    static void setDaylight(bool value) { daylight = value; }

private:
    enum class Phase { Circle, Swoop };

    static inline bool daylight{false};

    World* worldPointer{nullptr};
    Vec3 playerFeet{0.0f, 0.0f, 0.0f};
    Vec3 moveTarget{0.0f, 0.0f, 0.0f};
    Vec3 anchor{0.0f, 0.0f, 0.0f};
    Vec3 flight{0.0f, 0.0f, 0.0f};   // blocks per AI tick
    Phase phase{Phase::Circle};
    float heading{0.0f};             // degrees, direction (cos, sin) in (x, z)
    float speed{0.1f};
    float pitchUp{0.0f};             // degrees, + = climbing
    float renderYaw{0.0f};
    float renderPitch{0.0f};
    float accumulator{0.0f};
    float ageSeconds{0.0f};
    float burnTimer{0.0f};
    int flapOffset{0};
    int tickParity{0};
    bool initialised{false};
    bool pendingHit{false};

    // the goals of vanilla Phantom, written as one small state machine
    bool targeting{false};
    int nextScan{10};
    bool strategyOn{false};
    bool sweepOn{false};
    bool circleOn{false};
    int nextSweepTick{0};
    float circleAngle{0.0f};
    float circleDistance{8.0f};
    float circleHeight{0.0f};
    float circleClockwise{1.0f};

    void aiTick();
    void goalStep();
    void moveControlTick();
    void setAnchorAboveTarget();
    void selectNext();
    bool skyExposed() const;
    bool overlapsPlayer() const;
    bool emptyBlock(int x, int y, int z) const;
};
'''

NEW_FILES["Phantom.cpp"] = r'''#include "entities/mobs/hostile/phantom/Phantom.hpp"

// REDSTONE_PHANTOM
#include "Player.hpp"
#include "World.hpp"
#include "entities/ai/AiMath.hpp"
#include "entities/core/EntityPhysics.hpp"
#include "entities/core/Mob.hpp"

#include <algorithm>
#include <array>
#include <cmath>

namespace {

constexpr float Pi = 3.14159265f;
constexpr float Deg = 57.29577951f;
constexpr float Rad = 0.01745329252f;
constexpr float TickSeconds = 0.05f;
constexpr float MaxSpeed = 1.8f;                 // blocks per tick, like vanilla
constexpr float FlapDegreesPerTick = 7.448451f;
constexpr float ModelWidth = 0.9f;
constexpr float ModelHeight = 0.5f;

// The vanilla goal selector runs every 2nd tick, so its tick delays are halved.
int reduced(int ticks) { return (ticks + 1) / 2; }

float approachValue(float current, float target, float step) {
    return current < target ? std::min(current + step, target) : std::max(current - step, target);
}

float approachDegrees(float current, float target, float step) {
    return current + std::clamp(AiMath::wrapDegrees(target - current), -step, step);
}

}

Phantom::Phantom(Vec3 feetPosition)
    : Entity(feetPosition, ModelWidth, ModelHeight, 20.0f) {
    heading = AiMath::randomRange(-180.0f, 180.0f);
    yaw = 90.0f - heading;
    renderYaw = yaw;
    flapOffset = AiMath::randomInt(200) * 3;
    anchor = {feetPosition.x, feetPosition.y + 5.0f, feetPosition.z};   // vanilla: 5 above the spawn
    nextScan = reduced(20);
    tickParity = AiMath::randomInt(2);
}

void Phantom::onHurt(bool died) {
    // The hit pushes it a little; it keeps flying (no gravity).
    flight.x += knockback.x * 0.02f;
    flight.z += knockback.z * 0.02f;
    flight.y += velocity.y * 0.02f;
    knockback = {0.0f, 0.0f, 0.0f};
    velocity = {0.0f, 0.0f, 0.0f};
    if (died) flight = {0.0f, 0.0f, 0.0f};
}

bool Phantom::emptyBlock(int x, int y, int z) const {
    Block block = Block::Air;
    return !worldPointer->tryGetBlockAtWorld(x, y, z, block) || block == Block::Air;
}

bool Phantom::skyExposed() const {
    const int x = static_cast<int>(std::floor(position.x));
    const int z = static_cast<int>(std::floor(position.z));
    for (int y = static_cast<int>(std::floor(position.y)) + 1; y < Chunk::Height; ++y) {
        if (worldPointer->isSolidAtBlock(x, y, z)) return false;
    }
    return true;
}

// Its hitbox grown by 0.2 touches the player's hitbox.
bool Phantom::overlapsPlayer() const {
    const float half = width * 0.5f + 0.2f;
    const float playerHalf = Player::Width * 0.5f;
    return position.x - half < playerFeet.x + playerHalf && position.x + half > playerFeet.x - playerHalf
        && position.z - half < playerFeet.z + playerHalf && position.z + half > playerFeet.z - playerHalf
        && position.y - 0.2f < playerFeet.y + Player::Height && position.y + height + 0.2f > playerFeet.y;
}

void Phantom::update(World& level, Vec3 playerPosition, float deltaTime) {
    worldPointer = &level;
    playerFeet = playerPosition;
    pendingHit = false;

    const float dx = playerPosition.x - position.x;
    const float dz = playerPosition.z - position.z;
    if (dx * dx + dz * dz > 100.0f * 100.0f) {   // far away: gone
        dead = true;
        return;
    }
    ageSeconds += deltaTime;
    if (!initialised) {
        initialised = true;
        selectNext();
    }

    if (dying) {   // it just drops
        float drop = -4.0f * deltaTime;
        EntityPhysics::moveAxis(level, position, 1, drop, width, height);
        return;
    }

    // Burns in daylight under open sky (vanilla sets it on fire; here 1 hp per second).
    if (daylight && skyExposed()) {
        burnTimer += deltaTime;
        if (burnTimer >= 1.0f) {
            burnTimer = 0.0f;
            hurt(1.0f, Vec3{0.0f, 0.0f, 0.0f});
            if (dying) return;
        }
    } else {
        burnTimer = 0.0f;
    }

    accumulator += std::min(deltaTime, 0.25f);
    int steps = 0;
    while (accumulator >= TickSeconds && steps < 5) {
        accumulator -= TickSeconds;
        ++steps;
        aiTick();
    }
    if (steps == 5) accumulator = 0.0f;

    // Move by the flight velocity (blocks per tick) every frame, with block collisions.
    const float perFrame = deltaTime / TickSeconds;
    bool blockedHorizontally = false;
    const float steps3[3] = {flight.x * perFrame, flight.y * perFrame, flight.z * perFrame};
    for (int axis = 0; axis < 3; ++axis) {
        float distance = steps3[axis];
        if (distance == 0.0f) continue;
        if (EntityPhysics::moveAxis(level, position, axis, distance, width, height)) {
            if (axis == 0) flight.x = 0.0f;
            if (axis == 1) flight.y = 0.0f;
            if (axis == 2) flight.z = 0.0f;
            if (axis != 1) blockedHorizontally = true;
        }
    }
    collidedHorizontally = blockedHorizontally;

    // The body only follows the 20 Hz decisions smoothly.
    yaw = 90.0f - heading;
    renderYaw = AiMath::approachAngle(renderYaw, yaw, 540.0f * deltaTime);
    renderPitch += std::clamp(-pitchUp - renderPitch, -120.0f * deltaTime, 120.0f * deltaTime);
}

void Phantom::aiTick() {
    if ((++tickParity & 1) == 0) goalStep();
    moveControlTick();
}

// ---- vanilla PhantomMoveControl ------------------------------------------------------------
void Phantom::moveControlTick() {
    if (collidedHorizontally) {
        heading = AiMath::wrapDegrees(heading + 180.0f);
        speed = 0.1f;
        collidedHorizontally = false;
    }
    float tdx = moveTarget.x - position.x;
    const float tdy = moveTarget.y - position.y;
    float tdz = moveTarget.z - position.z;
    float sd = std::sqrt(tdx * tdx + tdz * tdz);
    if (std::abs(sd) <= 1.0e-5f) return;
    const float yRelativeScale = 1.0f - std::abs(tdy * 0.7f) / sd;
    tdx *= yRelativeScale;
    tdz *= yRelativeScale;
    sd = std::sqrt(tdx * tdx + tdz * tdz);
    const float sd2 = std::sqrt(tdx * tdx + tdz * tdz + tdy * tdy);
    if (sd2 < 1.0e-6f) return;
    const float previous = heading;
    const float wanted = std::atan2(tdz, tdx) * Deg;
    heading = approachDegrees(AiMath::wrapDegrees(heading), AiMath::wrapDegrees(wanted), 4.0f);
    const float turned = std::abs(AiMath::wrapDegrees(heading - previous));
    speed = turned < 3.0f ? approachValue(speed, MaxSpeed, 0.005f * (MaxSpeed / speed))
                          : approachValue(speed, 0.2f, 0.025f);
    pitchUp = std::atan2(tdy, sd) * Deg;
    const float moveX = speed * std::cos(heading * Rad) * std::abs(tdx / sd2);
    const float moveZ = speed * std::sin(heading * Rad) * std::abs(tdz / sd2);
    const float moveY = speed * std::sin(pitchUp * Rad) * std::abs(tdy / sd2);
    flight.x += (moveX - flight.x) * 0.2f;
    flight.y += (moveY - flight.y) * 0.2f;
    flight.z += (moveZ - flight.z) * 0.2f;
}

// ---- the vanilla goals: PhantomAttackPlayerTargetGoal, AttackStrategy, SweepAttack, Circle --
void Phantom::setAnchorAboveTarget() {
    anchor = {std::floor(playerFeet.x),
              std::floor(playerFeet.y) + static_cast<float>(20 + AiMath::randomInt(20)),
              std::floor(playerFeet.z)};
}

void Phantom::selectNext() {
    circleAngle += circleClockwise * 15.0f * Rad;
    moveTarget = {anchor.x + circleDistance * std::cos(circleAngle), anchor.y - 4.0f + circleHeight,
                  anchor.z + circleDistance * std::sin(circleAngle)};
}

void Phantom::goalStep() {
    const bool playerValid = Mob::PlayerTargetable;   // false in creative mode

    // Target goal: every 3 s look for the player (16 blocks around, 64 above and below).
    if (targeting) {
        if (!playerValid) targeting = false;
    } else if (nextScan > 0) {
        --nextScan;
    } else {
        nextScan = reduced(60);
        const float reach = 64.0f * Mob::PlayerDetectionScale;
        const float dx = playerFeet.x - position.x;
        const float dy = playerFeet.y - position.y;
        const float dz = playerFeet.z - position.z;
        if (playerValid && std::abs(dx) <= 16.5f && std::abs(dz) <= 16.5f && std::abs(dy) <= 64.0f
            && dx * dx + dy * dy + dz * dz <= reach * reach) {
            targeting = true;
        }
    }

    // Attack strategy goal: circle high above the player, then swoop.
    if (targeting && !strategyOn) {
        strategyOn = true;
        nextSweepTick = reduced(10);
        phase = Phase::Circle;
        setAnchorAboveTarget();
    } else if (!targeting && strategyOn) {
        strategyOn = false;   // back to cruising height above the ground
        const int ax = static_cast<int>(std::floor(anchor.x));
        const int az = static_cast<int>(std::floor(anchor.z));
        if (worldPointer->isChunkLoadedAt(ax, az)) {
            anchor.y = static_cast<float>(worldPointer->terrainHeightAt(ax, az) + 10 + AiMath::randomInt(20));
        }
    }
    if (strategyOn && phase == Phase::Circle && --nextSweepTick <= 0) {
        phase = Phase::Swoop;
        setAnchorAboveTarget();
        nextSweepTick = reduced((8 + AiMath::randomInt(4)) * 20);
    }

    // Sweep attack goal (priority 2).
    const bool swooping = targeting && phase == Phase::Swoop;
    if (sweepOn && (!swooping || !playerValid)) {
        sweepOn = false;   // vanilla stop(): the target is dropped and it circles again
        targeting = false;
        phase = Phase::Circle;
    } else if (!sweepOn && swooping) {
        sweepOn = true;
    }
    if (sweepOn) {
        moveTarget = {playerFeet.x, playerFeet.y + 0.9f, playerFeet.z};
        if (overlapsPlayer()) {
            pendingHit = true;
            phase = Phase::Circle;
        } else if (collidedHorizontally || hurtTimer > 0.0f) {
            phase = Phase::Circle;
        }
    }

    // Circle around the anchor goal (priority 3, same MOVE flag: only when not sweeping).
    const bool wantsCircle = !sweepOn && (!targeting || phase == Phase::Circle);
    if (wantsCircle && !circleOn) {
        circleDistance = 5.0f + AiMath::randomFloat() * 10.0f;
        circleHeight = -4.0f + AiMath::randomFloat() * 9.0f;
        circleClockwise = AiMath::randomInt(2) == 0 ? 1.0f : -1.0f;
        selectNext();
    }
    circleOn = wantsCircle;
    if (!circleOn) return;

    if (AiMath::randomInt(reduced(350)) == 0) circleHeight = -4.0f + AiMath::randomFloat() * 9.0f;
    if (AiMath::randomInt(reduced(250)) == 0) {
        circleDistance += 1.0f;
        if (circleDistance > 15.0f) {
            circleDistance = 5.0f;
            circleClockwise = -circleClockwise;
        }
    }
    if (AiMath::randomInt(reduced(450)) == 0) {
        circleAngle = AiMath::randomFloat() * 2.0f * Pi;
        selectNext();
    }
    const float tx = moveTarget.x - position.x;
    const float ty = moveTarget.y - position.y;
    const float tz = moveTarget.z - position.z;
    if (tx * tx + ty * ty + tz * tz < 4.0f) selectNext();   // reached it
    const int bx = static_cast<int>(std::floor(position.x));
    const int by = static_cast<int>(std::floor(position.y));
    const int bz = static_cast<int>(std::floor(position.z));
    if (moveTarget.y < position.y && !emptyBlock(bx, by - 1, bz)) {
        circleHeight = std::max(1.0f, circleHeight);
        selectNext();
    }
    if (moveTarget.y > position.y && !emptyBlock(bx, by + 1, bz)) {
        circleHeight = std::min(-1.0f, circleHeight);
        selectNext();
    }
}

void Phantom::draw(GLuint shaderProgram) const {
    const SkinModel* model = PhantomModel::get();
    if (model == nullptr) return;

    std::array<float, PhantomModel::PartCount> angles{};
    std::array<float, PhantomModel::PartCount> rolls{};
    // Vanilla PhantomModel.setupAnim: both wings flap together, the tail wags twice as fast.
    const float flap = (static_cast<float>(flapOffset) + ageSeconds * 20.0f) * FlapDegreesPerTick * Rad;
    const float wing = std::cos(flap) * 16.0f;
    const float tail = -(5.0f + std::cos(flap * 2.0f) * 5.0f);
    angles[PhantomModel::Body] = -0.1f * Deg;   // resting pose of the vanilla model
    angles[PhantomModel::Head] = 0.2f * Deg;
    angles[PhantomModel::TailBase] = tail;
    angles[PhantomModel::TailTip] = tail;
    rolls[PhantomModel::LeftWingBase] = wing;
    rolls[PhantomModel::LeftWingTip] = wing;
    rolls[PhantomModel::RightWingBase] = -wing;
    rolls[PhantomModel::RightWingTip] = -wing;

    const float progress = deathProgress();
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float pitch = dying ? 0.0f : renderPitch;
    const Vec3 noOffset{0.0f, 0.0f, 0.0f};
    const Vec3 unitScale{1.0f, 1.0f, 1.0f};
    const Vec3 hurtTint{1.0f, 0.1f, 0.1f};
    const Vec3 pitchPivot{0.0f, 0.19f, 0.0f};
    model->draw(shaderProgram, position, renderYaw, angles.data(), angles.size(), flash, roll, nullptr,
                rolls.data(), pitch, pitchPivot, noOffset, unitScale, hurtTint);

    if (const SkinModel* eyes = PhantomModel::getEyes()) {   // the glowing eyes, on top
        const GLint emissiveLocation = glGetUniformLocation(shaderProgram, "emissive");   // REDSTONE_EMISSIVE
        glUniform1f(emissiveLocation, 1.0f);
        eyes->draw(shaderProgram, position, renderYaw, angles.data(), angles.size(), 0.0f, roll, nullptr,
                   rolls.data(), pitch, pitchPivot, noOffset, unitScale, hurtTint);
        glUniform1f(emissiveLocation, 0.0f);
    }
}
'''

# ---- read the files that change --------------------------------------------------------
texts = {entity_p: entity_p.read_text(encoding="utf-8"), main_p: main_p.read_text(encoding="utf-8")}
if MARK in texts[main_p] or (DIR / "Phantom.cpp").exists():
    print(f"{MARK}: already applied.")
    sys.exit(0)


def rep(p, old, new, label):
    if texts[p].count(old) != 1:
        die(f"anchor not found exactly once in {p.name}: {label}")
    texts[p] = texts[p].replace(old, new, 1)


rep(entity_p, "    Unknown\n};", "    Phantom,   // REDSTONE_PHANTOM\n    Unknown\n};", "MobType enum")

rep(main_p, '#include "entities/mobs/hostile/creeper/Creeper.hpp"\n',
    '#include "entities/mobs/hostile/creeper/Creeper.hpp"\n'
    '#include "entities/mobs/hostile/phantom/Phantom.hpp"   // REDSTONE_PHANTOM\n', "include")
rep(main_p, '    if (!CreeperModel::initialize()) std::cerr << "Creeper model unavailable\\n";\n',
    '    if (!CreeperModel::initialize()) std::cerr << "Creeper model unavailable\\n";\n'
    '    if (!PhantomModel::initialize()) std::cerr << "Phantom model unavailable\\n";   // REDSTONE_PHANTOM\n',
    "model initialize")
rep(main_p, "    CreeperModel::shutdown();\n",
    "    CreeperModel::shutdown();\n    PhantomModel::shutdown();   // REDSTONE_PHANTOM\n", "model shutdown")
rep(main_p, "        Creaking::setViewer(camera.position, camera.forward());\n",
    "        Creaking::setViewer(camera.position, camera.forward());\n"
    "        Phantom::setDaylight(!dayNight.isNight());   // REDSTONE_PHANTOM\n", "daylight")
rep(main_p, "            if (entity->mobType() == MobType::Creaking   // CREAKING: hits for 3\n",
    "            if (entity->mobType() == MobType::Phantom   // REDSTONE_PHANTOM: bites for 6\n"
    "                && static_cast<Phantom*>(entity.get())->attackPlayer(player.position())) {\n"
    "                hurtPlayerFrom(entity->position, 6.0f);\n"
    "            }\n"
    "            if (entity->mobType() == MobType::Creaking   // CREAKING: hits for 3\n", "attack")

# xp: the enderman script (if applied) already extended these two chains; otherwise use the creeper / skeleton end
if "|| struck->mobType() == MobType::Enderman;   // REDSTONE_ENDERMAN\n" in texts[main_p]:
    rep(main_p, "                || struck->mobType() == MobType::Enderman;   // REDSTONE_ENDERMAN\n",
        "                || struck->mobType() == MobType::Enderman   // REDSTONE_ENDERMAN\n"
        "                || struck->mobType() == MobType::Phantom;   // REDSTONE_PHANTOM\n", "xp arrow")
else:
    rep(main_p, "                || struck->mobType() == MobType::Skeleton || struck->mobType() == MobType::Creeper;\n",
        "                || struck->mobType() == MobType::Skeleton || struck->mobType() == MobType::Creeper\n"
        "                || struck->mobType() == MobType::Phantom;   // REDSTONE_PHANTOM\n", "xp arrow")
if "    || meleeTarget->mobType() == MobType::Enderman   // REDSTONE_ENDERMAN\n" in texts[main_p]:
    rep(main_p, "    || meleeTarget->mobType() == MobType::Enderman   // REDSTONE_ENDERMAN\n",
        "    || meleeTarget->mobType() == MobType::Enderman   // REDSTONE_ENDERMAN\n"
        "    || meleeTarget->mobType() == MobType::Phantom   // REDSTONE_PHANTOM\n", "xp melee")
else:
    rep(main_p, "    || meleeTarget->mobType() == MobType::Skeleton   // SKELETON: 5 xp like the zombie\n",
        "    || meleeTarget->mobType() == MobType::Skeleton   // SKELETON: 5 xp like the zombie\n"
        "    || meleeTarget->mobType() == MobType::Phantom   // REDSTONE_PHANTOM\n", "xp melee")

# sleeping in a bed resets the counter
rep(main_p, "                        sleepTimer = 0.0f;\n                        sleepSkipped = false;\n",
    "                        sleepTimer = 0.0f;\n                        sleepSkipped = false;\n"
    "                        Phantom::timeSinceRest = 0.0f;   // REDSTONE_PHANTOM\n", "sleep reset")

SPAWN = '''        // REDSTONE_PHANTOM: insomnia. After 3 day cycles without sleeping, at night under open
        // sky, 1-3 phantoms appear 20-35 blocks above the player (checked every 60-120 s).
        {
            static float phantomSpawnTimer = 90.0f;
            Phantom::timeSinceRest += deltaTime;
            phantomSpawnTimer -= deltaTime;
            if (phantomSpawnTimer <= 0.0f) {
                std::uniform_real_distribution<float> nextPhantomDelay(60.0f, 120.0f);
                phantomSpawnTimer = nextPhantomDelay(naturalMobSpawnRandom);
                const Vec3 phantomPlayer = player.position();
                const int playerX = static_cast<int>(std::floor(phantomPlayer.x));
                const int playerZ = static_cast<int>(std::floor(phantomPlayer.z));
                bool openSky = true;
                for (int y = static_cast<int>(std::floor(phantomPlayer.y)) + 2; y < Chunk::Height; ++y) {
                    if (world.isSolidAtBlock(playerX, y, playerZ)) {
                        openSky = false;
                        break;
                    }
                }
                int phantomCount = 0;
                for (const auto& entity : entityManager.entities()) {
                    if (entity->mobType() == MobType::Phantom) ++phantomCount;
                }
                const int restSeconds = std::max(1, static_cast<int>(Phantom::timeSinceRest));
                if (Phantom::Insomnia && Mob::PlayerTargetable && dayNight.isNight() && openSky
                    && phantomCount < 8
                    && std::uniform_int_distribution<int>(0, restSeconds - 1)(naturalMobSpawnRandom)
                        >= static_cast<int>(Phantom::RestSeconds)) {
                    const int spawnX = playerX + std::uniform_int_distribution<int>(-10, 10)(naturalMobSpawnRandom);
                    const int spawnZ = playerZ + std::uniform_int_distribution<int>(-10, 10)(naturalMobSpawnRandom);
                    const int spawnY = static_cast<int>(std::floor(phantomPlayer.y))
                        + std::uniform_int_distribution<int>(20, 34)(naturalMobSpawnRandom);
                    Block spawnBlock = Block::Air;
                    if (spawnY < Chunk::Height - 2 && world.isChunkLoadedAt(spawnX, spawnZ)
                        && world.tryGetBlockAtWorld(spawnX, spawnY, spawnZ, spawnBlock)
                        && spawnBlock == Block::Air) {
                        const int groupSize = std::uniform_int_distribution<int>(1, 3)(naturalMobSpawnRandom);
                        for (int index = 0; index < groupSize; ++index) {
                            entityManager.spawn(std::make_unique<Phantom>(
                                Vec3{static_cast<float>(spawnX) + 0.5f + static_cast<float>(index) * 1.5f,
                                     static_cast<float>(spawnY), static_cast<float>(spawnZ) + 0.5f}));
                        }
                    }
                }
            }
        }
'''
rep(main_p, "        spiderSpawnTimer -= deltaTime;\n", SPAWN + "        spiderSpawnTimer -= deltaTime;\n",
    "spawner (before the spider timer)")
rep(main_p, "            spawnSkeletonKeyWasDown = spawnSkeletonKeyDown;\n        }\n",
    "            spawnSkeletonKeyWasDown = spawnSkeletonKeyDown;\n        }\n"
    "        // REDSTONE_PHANTOM: F2 puts a phantom 8 blocks above where you look.\n"
    "        {\n"
    "            static bool spawnPhantomKeyWasDown = false;\n"
    "            const bool spawnPhantomKeyDown = glfwGetKey(window, GLFW_KEY_F2) == GLFW_PRESS;\n"
    "            if (spawnPhantomKeyDown && !spawnPhantomKeyWasDown && hasTarget\n"
    "                && !inventoryOpen && !craftingOpen && !signEditorOpen) {\n"
    "                Vec3 phantomPoint = spawnPoint();\n"
    "                phantomPoint.y += 8.0f;\n"
    "                entityManager.spawn(std::make_unique<Phantom>(phantomPoint));\n"
    "            }\n"
    "            spawnPhantomKeyWasDown = spawnPhantomKeyDown;\n"
    "        }\n", "debug key")

if DRY:
    print(f"{MARK}: would create {', '.join(NEW_FILES)} in {DIR} and patch {entity_p}, {main_p}. "
          "CMakeLists.txt: sources are globbed.")
    sys.exit(0)

DIR.mkdir(parents=True, exist_ok=True)
for name, content in NEW_FILES.items():
    (DIR / name).write_text(content, encoding="utf-8")
for p, t in texts.items():
    bk = p.with_name(p.name + ".before_phantom")
    if not bk.exists():
        bk.write_bytes(p.read_bytes())
    p.write_text(t, encoding="utf-8")
print(f"{MARK}: done. Now run cbuild. F2 puts a phantom in the sky where you look; "
      "set Phantom::Insomnia = false to stop natural spawns.")
