#include "entities/mobs/hostile/phantom/Phantom.hpp"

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
constexpr float MaxSpeed = 1.8f; // blocks per tick, like vanilla
constexpr float FlapDegreesPerTick = 7.448451f;
constexpr float ModelWidth = 0.9f;
constexpr float ModelHeight = 0.5f;

// The vanilla goal selector runs every 2nd tick, so its tick delays are halved.
int reduced(int ticks) {
    return (ticks + 1) / 2;
}

float approachValue(float current, float target, float step) {
    return current < target ? std::min(current + step, target) : std::max(current - step, target);
}

float approachDegrees(float current, float target, float step) {
    return current + std::clamp(AiMath::wrapDegrees(target - current), -step, step);
}

} // namespace

Phantom::Phantom(Vec3 feetPosition) : Entity(feetPosition, ModelWidth, ModelHeight, 20.0f) {
    heading = AiMath::randomRange(-180.0f, 180.0f);
    yaw = 90.0f - heading;
    renderYaw = yaw;
    flapOffset = AiMath::randomInt(200) * 3;
    anchor = {feetPosition.x, feetPosition.y + 5.0f, feetPosition.z}; // vanilla: 5 above the spawn
    nextScan = reduced(20);
    tickParity = AiMath::randomInt(2);
}

void Phantom::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::PhantomDeath
                                 : MobSound::PhantomHurt); // REDSTONE_MOB_SOUNDS
    // The hit pushes it a little; it keeps flying (no gravity).
    flight.x += knockback.x * 0.02f;
    flight.z += knockback.z * 0.02f;
    flight.y += velocity.y * 0.02f;
    knockback = {0.0f, 0.0f, 0.0f};
    velocity = {0.0f, 0.0f, 0.0f};
    if (died)
        flight = {0.0f, 0.0f, 0.0f};
    if (died && AiMath::randomInt(2) > 0) // REDSTONE_SLOW_FALLING: 0-1 phantom membrane
        pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::PhantomMembrane});
}

bool Phantom::emptyBlock(int x, int y, int z) const {
    Block block = Block::Air;
    return !worldPointer->tryGetBlockAtWorld(x, y, z, block) || block == Block::Air;
}

bool Phantom::skyExposed() const {
    const int x = static_cast<int>(std::floor(position.x));
    const int z = static_cast<int>(std::floor(position.z));
    for (int y = static_cast<int>(std::floor(position.y)) + 1; y < Chunk::Height; ++y) {
        if (worldPointer->isSolidAtBlock(x, y, z))
            return false;
    }
    return true;
}

// Its hitbox grown by 0.2 touches the player's hitbox.
bool Phantom::overlapsPlayer() const {
    const float half = width * 0.5f + 0.2f;
    const float playerHalf = Player::Width * 0.5f;
    return position.x - half < playerFeet.x + playerHalf &&
           position.x + half > playerFeet.x - playerHalf &&
           position.z - half < playerFeet.z + playerHalf &&
           position.z + half > playerFeet.z - playerHalf &&
           position.y - 0.2f < playerFeet.y + Player::Height &&
           position.y + height + 0.2f > playerFeet.y;
}

void Phantom::update(World& level, Vec3 playerPosition, float deltaTime) {
    worldPointer = &level;
    playerFeet = playerPosition;
    pendingHit = false;

    const float dx = playerPosition.x - position.x;
    const float dz = playerPosition.z - position.z;
    if (dx * dx + dz * dz > 100.0f * 100.0f) { // far away: gone
        dead = true;
        return;
    }
    ageSeconds += deltaTime;
    if (!initialised) {
        initialised = true;
        selectNext();
    }

    if (dying) { // it just drops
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
            if (dying)
                return;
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
    if (steps == 5)
        accumulator = 0.0f;

    // Move by the flight velocity (blocks per tick) every frame, with block collisions.
    const float perFrame = deltaTime / TickSeconds;
    bool blockedHorizontally = false;
    const float steps3[3] = {flight.x * perFrame, flight.y * perFrame, flight.z * perFrame};
    for (int axis = 0; axis < 3; ++axis) {
        float distance = steps3[axis];
        if (distance == 0.0f)
            continue;
        if (EntityPhysics::moveAxis(level, position, axis, distance, width, height)) {
            if (axis == 0)
                flight.x = 0.0f;
            if (axis == 1)
                flight.y = 0.0f;
            if (axis == 2)
                flight.z = 0.0f;
            if (axis != 1)
                blockedHorizontally = true;
        }
    }
    collidedHorizontally = blockedHorizontally;

    // The body only follows the 20 Hz decisions smoothly.
    yaw = 90.0f - heading;
    renderYaw = AiMath::approachAngle(renderYaw, yaw, 540.0f * deltaTime);
    renderPitch += std::clamp(-pitchUp - renderPitch, -120.0f * deltaTime, 120.0f * deltaTime);
}

void Phantom::aiTick() {
    if (--idleSoundTicks <= 0) { // REDSTONE_MOB_SOUNDS
        pendingSounds.push_back(MobSound::PhantomIdle);
        idleSoundTicks = 100 + AiMath::randomInt(200); // every 5-15 s
    }
    if ((++tickParity & 1) == 0)
        goalStep();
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
    if (std::abs(sd) <= 1.0e-5f)
        return;
    const float yRelativeScale = 1.0f - std::abs(tdy * 0.7f) / sd;
    tdx *= yRelativeScale;
    tdz *= yRelativeScale;
    sd = std::sqrt(tdx * tdx + tdz * tdz);
    const float sd2 = std::sqrt(tdx * tdx + tdz * tdz + tdy * tdy);
    if (sd2 < 1.0e-6f)
        return;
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
    const bool playerValid = Mob::PlayerTargetable; // false in creative mode

    // Target goal: every 3 s look for the player (16 blocks around, 64 above and below).
    if (targeting) {
        if (!playerValid)
            targeting = false;
    } else if (nextScan > 0) {
        --nextScan;
    } else {
        nextScan = reduced(60);
        const float reach = 64.0f * Mob::PlayerDetectionScale;
        const float dx = playerFeet.x - position.x;
        const float dy = playerFeet.y - position.y;
        const float dz = playerFeet.z - position.z;
        if (playerValid && std::abs(dx) <= 16.5f && std::abs(dz) <= 16.5f &&
            std::abs(dy) <= 64.0f && dx * dx + dy * dy + dz * dz <= reach * reach) {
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
        strategyOn = false; // back to cruising height above the ground
        const int ax = static_cast<int>(std::floor(anchor.x));
        const int az = static_cast<int>(std::floor(anchor.z));
        if (worldPointer->isChunkLoadedAt(ax, az)) {
            anchor.y = static_cast<float>(worldPointer->terrainHeightAt(ax, az) + 10 +
                                          AiMath::randomInt(20));
        }
    }
    if (strategyOn && phase == Phase::Circle && --nextSweepTick <= 0) {
        phase = Phase::Swoop;
        pendingSounds.push_back(MobSound::PhantomSwoop);
        setAnchorAboveTarget();
        nextSweepTick = reduced((8 + AiMath::randomInt(4)) * 20);
    }

    // Sweep attack goal (priority 2).
    const bool swooping = targeting && phase == Phase::Swoop;
    if (sweepOn && (!swooping || !playerValid)) {
        sweepOn = false; // vanilla stop(): the target is dropped and it circles again
        targeting = false;
        phase = Phase::Circle;
    } else if (!sweepOn && swooping) {
        sweepOn = true;
    }
    if (sweepOn) {
        moveTarget = {playerFeet.x, playerFeet.y + 0.9f, playerFeet.z};
        if (overlapsPlayer()) {
            pendingHit = true;
            pendingSounds.push_back(MobSound::PhantomBite);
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
    if (!circleOn)
        return;

    if (AiMath::randomInt(reduced(350)) == 0)
        circleHeight = -4.0f + AiMath::randomFloat() * 9.0f;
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
    if (tx * tx + ty * ty + tz * tz < 4.0f)
        selectNext(); // reached it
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
    if (model == nullptr)
        return;

    std::array<float, PhantomModel::PartCount> angles{};
    std::array<float, PhantomModel::PartCount> rolls{};
    // Vanilla PhantomModel.setupAnim: both wings flap together, the tail wags twice as fast.
    const float flap =
        (static_cast<float>(flapOffset) + ageSeconds * 20.0f) * FlapDegreesPerTick * Rad;
    const float wing = std::cos(flap) * 16.0f;
    const float tail = -(5.0f + std::cos(flap * 2.0f) * 5.0f);
    angles[PhantomModel::Body] = -0.1f * Deg; // resting pose of the vanilla model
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
    model->draw(shaderProgram, position, renderYaw, angles.data(), angles.size(), flash, roll,
                nullptr, rolls.data(), pitch, pitchPivot, noOffset, unitScale, hurtTint);

    if (const SkinModel* eyes = PhantomModel::getEyes()) { // the glowing eyes, on top
        const GLint emissiveLocation =
            glGetUniformLocation(shaderProgram, "emissive"); // REDSTONE_EMISSIVE
        glUniform1f(emissiveLocation, 1.0f);
        eyes->draw(shaderProgram, position, renderYaw, angles.data(), angles.size(), 0.0f, roll,
                   nullptr, rolls.data(), pitch, pitchPivot, noOffset, unitScale, hurtTint);
        glUniform1f(emissiveLocation, 0.0f);
    }
}
