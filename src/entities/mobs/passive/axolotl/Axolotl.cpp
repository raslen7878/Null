#include "entities/mobs/passive/axolotl/Axolotl.hpp"

#include "World.hpp"
#include "entities/core/EntityPhysics.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float Pi = 3.14159265f;
constexpr float RadToDeg = 57.29577951f;
constexpr float Width = 0.75f;
constexpr float Height = 0.42f;
constexpr float MaxHealth = 14.0f;
constexpr float SwimSpeed = 1.1f; // blocks per second
constexpr float PanicSpeed = 2.2f;
constexpr float HuntSpeed = 2.6f;
constexpr float LandSpeed = 0.6f;
constexpr float LandPanicSpeed = 1.3f;
constexpr float BiteCooldownSeconds = 1.2f;
constexpr float BiteReach = 1.1f;        // blocks (horizontal, between body centres)
constexpr float PlayDeadSeconds = 10.0f; // vanilla: 200 ticks
constexpr float PlayDeadChance = 0.34f;  // vanilla: 1 in 3
constexpr float PlayDeadHealPerSecond = 1.0f;
constexpr float DryOutSeconds = 300.0f; // vanilla: 6000 ticks of air out of the water
constexpr float BabyGrowthSeconds = 1200.0f;
constexpr float BabyScale = 0.5f;
// Minecraft's model space is y-down / faces -Z, this engine is y-up / faces +Z, so a Z roll
// flips sign (an X pitch does not, like the pig body). If the legs / gills point INTO the body
// instead of out to the sides, flip these two to +1.0f.
constexpr float LegRollSign = -1.0f;
constexpr float GillYawSign = 1.0f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

bool waterAt(const World& world, int x, int y, int z) {
    Block block = Block::Air;
    return world.tryGetBlockAtWorld(x, y, z, block) && isWaterBlock(block);
}

bool submergedAt(const World& world, Vec3 position, float height) {
    const int x = static_cast<int>(std::floor(position.x));
    const int z = static_cast<int>(std::floor(position.z));
    return waterAt(world, x, static_cast<int>(std::floor(position.y + 0.08f)), z) &&
           waterAt(world, x, static_cast<int>(std::floor(position.y + height * 0.85f)), z);
}

void normalise(Vec3& v) {
    const float length = std::sqrt(v.x * v.x + v.y * v.y + v.z * v.z);
    if (length < 1.0e-5f) {
        v = Vec3{0.0f, 0.0f, 1.0f};
        return;
    }
    v.x /= length;
    v.y /= length;
    v.z /= length;
}

float wrapDegrees(float angle) {
    while (angle > 180.0f)
        angle -= 360.0f;
    while (angle < -180.0f)
        angle += 360.0f;
    return angle;
}

} // namespace

Axolotl::Axolotl(Vec3 feetPosition, AxolotlModel::Variant variant, bool baby)
    : Entity(feetPosition, Width, Height, MaxHealth), skin(variant),
      directionTimer(randomRange(0.5f, 3.0f)), landTimer(randomRange(0.5f, 2.0f)),
      soundTimer(randomRange(6.0f, 14.0f)) {
    if (baby)
        startAsBaby(BabyGrowthSeconds, BabyScale);
    yaw = randomRange(-180.0f, 180.0f);
    const float angle = yaw / RadToDeg;
    swimDirection = Vec3{std::sin(angle), 0.0f, std::cos(angle)};
    landHeading = swimDirection;
}

void Axolotl::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::AxolotlDeath : MobSound::AxolotlHurt);
    if (died)
        return; // vanilla: no drops
    panicTimer = 5.0f;
    directionTimer = 5.0f;
    landTimer = 5.0f;
    const float length = std::sqrt(knockback.x * knockback.x + knockback.z * knockback.z);
    if (length > 0.001f) { // swim / walk away from the attacker
        swimDirection = Vec3{knockback.x / length, -0.1f, knockback.z / length};
        normalise(swimDirection);
        landHeading = Vec3{knockback.x / length, 0.0f, knockback.z / length};
    }
    if (playDeadTimer <= 0.0f && randomRange(0.0f, 1.0f) < PlayDeadChance) {
        playDeadTimer = PlayDeadSeconds; // lies on its side and slowly heals
    }
}

void Axolotl::setPrey(Vec3 bodyCentre) {
    preyPosition = bodyCentre;
    preyTimer = 0.3f;
}

bool Axolotl::tryBite(Vec3 preyBodyCentre) {
    if (dying || dead || playDeadTimer > 0.0f || biteCooldown > 0.0f || !inWater)
        return false;
    const float dx = preyBodyCentre.x - position.x;
    const float dz = preyBodyCentre.z - position.z;
    const float dy = preyBodyCentre.y - (position.y + height * 0.5f);
    if (dx * dx + dz * dz > BiteReach * BiteReach || std::abs(dy) > 1.0f)
        return false;
    biteCooldown = BiteCooldownSeconds;
    pendingSounds.push_back(MobSound::AxolotlAttack);
    return true;
}

void Axolotl::chooseDirection() {
    const float angle = randomRange(-Pi, Pi);
    swimDirection = Vec3{std::sin(angle), randomRange(-0.3f, 0.25f), std::cos(angle)};
    normalise(swimDirection);
    directionTimer = randomRange(3.0f, 8.0f);
}

// Looks for water within 10 blocks (16 directions, 4 distances).
bool Axolotl::findWaterDirection(const World& world, Vec3& direction) const {
    const int footY = static_cast<int>(std::floor(position.y + 0.1f));
    const int firstDirection = static_cast<int>(randomRange(0.0f, 16.0f));
    for (const float radius : {2.0f, 4.0f, 7.0f, 10.0f}) {
        for (int k = 0; k < 16; ++k) {
            const float angle = static_cast<float>((k + firstDirection) % 16) * (Pi / 8.0f);
            const float sx = std::sin(angle);
            const float sz = std::cos(angle);
            const int x = static_cast<int>(std::floor(position.x + sx * radius));
            const int z = static_cast<int>(std::floor(position.z + sz * radius));
            for (int y = footY + 1; y >= footY - 3; --y) {
                if (waterAt(world, x, y, z)) {
                    direction = Vec3{sx, 0.0f, sz};
                    return true;
                }
            }
        }
    }
    return false;
}

void Axolotl::chooseLandHeading(const World& world) {
    landTimer = randomRange(2.0f, 5.0f);
    Vec3 towardsWater{0.0f, 0.0f, 1.0f};
    if (findWaterDirection(world, towardsWater)) { // it wants back into the water
        landHeading = towardsWater;
        wantsToWalk = true;
        return;
    }
    if (randomRange(0.0f, 1.0f) < 0.3f) {
        wantsToWalk = false;
        return;
    }
    wantsToWalk = true;
    const float angle = randomRange(-Pi, Pi);
    landHeading = Vec3{std::sin(angle), 0.0f, std::cos(angle)};
}

void Axolotl::turnTowardsVelocity(float deltaTime, float rate) {
    const float horizontalSquared = velocity.x * velocity.x + velocity.z * velocity.z;
    moving = horizontalSquared > 0.04f;
    if (horizontalSquared > 0.0004f) {
        const float targetYaw = std::atan2(velocity.x, velocity.z) * RadToDeg;
        yaw = wrapDegrees(yaw + wrapDegrees(targetYaw - yaw) * std::min(1.0f, deltaTime * rate));
    }
    const float horizontal = std::max(std::sqrt(horizontalSquared), 0.3f);
    const float targetPitch =
        inWater ? std::clamp(std::atan2(-velocity.y, horizontal) * RadToDeg, -45.0f, 45.0f) : 0.0f;
    pitchDegrees += (targetPitch - pitchDegrees) * std::min(1.0f, deltaTime * 4.0f);
}

void Axolotl::update(World& world, Vec3 playerPosition, float deltaTime) {
    const float farX = position.x - playerPosition.x;
    const float farZ = position.z - playerPosition.z;
    if (farX * farX + farZ * farZ > 80.0f * 80.0f) {
        dead = true;
        return;
    }
    if (dying) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    const float dt = std::min(deltaTime, 0.1f);
    advanceGrowth(dt);
    biteCooldown = std::max(0.0f, biteCooldown - dt);
    preyTimer = std::max(0.0f, preyTimer - dt);
    panicTimer = std::max(0.0f, panicTimer - dt);
    inWater = submergedAt(world, position, height);

    // Playing dead: lies on its side, does not move and heals.
    const bool playingDead = playDeadTimer > 0.0f;
    playDeadBlend += ((playingDead ? 1.0f : 0.0f) - playDeadBlend) * std::min(1.0f, dt * 6.0f);
    if (playingDead) {
        playDeadTimer = std::max(0.0f, playDeadTimer - dt);
        health = std::min(MaxHealth, health + PlayDeadHealPerSecond * dt);
        velocity.x *= 0.8f;
        velocity.z *= 0.8f;
        EntityPhysics::step(world, *this, deltaTime);
        moving = false;
        limbAmount += (0.0f - limbAmount) * std::min(1.0f, dt * 8.0f);
        return;
    }

    if (!inWater) {
        // On land: it walks (slowly) towards the nearest water and dries out after 5 minutes.
        outOfWaterTimer += dt;
        landTimer -= dt;
        if (landTimer <= 0.0f)
            chooseLandHeading(world);
        const bool fleeing = panicTimer > 0.0f;
        const float speed =
            (wantsToWalk || fleeing) ? (fleeing ? LandPanicSpeed : LandSpeed) : 0.0f;
        const float blend = std::min(1.0f, dt * 6.0f);
        velocity.x += (landHeading.x * speed - velocity.x) * blend;
        velocity.z += (landHeading.z * speed - velocity.z) * blend;
        if (collidedHorizontally && grounded && speed > 0.0f)
            velocity.y = 6.0f; // up a step
        EntityPhysics::step(world, *this, deltaTime);
        turnTowardsVelocity(dt, 6.0f);
        const float horizontalSpeed = std::sqrt(velocity.x * velocity.x + velocity.z * velocity.z);
        limbAmount +=
            (std::min(1.0f, horizontalSpeed / LandSpeed) - limbAmount) * std::min(1.0f, dt * 8.0f);
        animationPhase += horizontalSpeed * 9.0f * dt;
        soundTimer -= dt;
        if (soundTimer <= 0.0f) {
            pendingSounds.push_back(MobSound::AxolotlIdleAir);
            soundTimer = randomRange(4.0f, 9.0f);
        }
        if (outOfWaterTimer > DryOutSeconds) {
            damageTimer -= dt;
            if (damageTimer <= 0.0f) {
                damageTimer = 1.5f;
                hurt(1.0f, Vec3{0.0f, 0.0f, 0.0f});
            }
        }
        return;
    }
    outOfWaterTimer = 0.0f;
    damageTimer = 0.0f;
    landTimer = 0.5f;

    directionTimer -= dt;
    if (directionTimer <= 0.0f)
        chooseDirection();
    const bool hunting = preyTimer > 0.0f && panicTimer <= 0.0f;
    if (hunting) { // swim straight at the prey
        swimDirection =
            Vec3{preyPosition.x - position.x, preyPosition.y - (position.y + height * 0.5f),
                 preyPosition.z - position.z};
        normalise(swimDirection);
        directionTimer = 0.3f;
    }
    const float speed = hunting ? HuntSpeed : (panicTimer > 0.0f ? PanicSpeed : SwimSpeed);
    const float blend = std::min(1.0f, dt * 2.5f);
    velocity.x += (swimDirection.x * speed - velocity.x) * blend;
    velocity.y += (swimDirection.y * speed - velocity.y) * blend;
    velocity.z += (swimDirection.z * speed - velocity.z) * blend;

    const Vec3 previous = position;
    const float step = std::clamp(deltaTime, 0.0f, 0.05f);
    EntityPhysics::moveAxis(world, position, 0, (velocity.x + knockback.x) * step, width, height);
    const bool hitVertical =
        EntityPhysics::moveAxis(world, position, 1, velocity.y * step, width, height);
    EntityPhysics::moveAxis(world, position, 2, (velocity.z + knockback.z) * step, width, height);
    const float decay = std::exp(-6.0f * step);
    knockback.x *= decay;
    knockback.z *= decay;
    if (hitVertical) { // touched the floor or the ceiling: go the other way
        swimDirection.y = -swimDirection.y;
        velocity.y = 0.0f;
    }
    if (!submergedAt(world, position, height)) { // about to leave the water: turn back
        position = previous;
        swimDirection = Vec3{-swimDirection.x, -swimDirection.y, -swimDirection.z};
        velocity = Vec3{swimDirection.x * speed, swimDirection.y * speed, swimDirection.z * speed};
        directionTimer = 0.6f;
    }

    turnTowardsVelocity(dt, 5.0f);
    limbAmount += ((moving ? 1.0f : 0.3f) - limbAmount) * std::min(1.0f, dt * 6.0f);
    animationPhase += dt * (moving ? 6.0f : 2.0f);

    soundTimer -= dt;
    if (soundTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::AxolotlIdle);
        soundTimer = randomRange(8.0f, 20.0f);
    }
}

void Axolotl::draw(GLuint shaderProgram) const {
    const SkinModel* model = AxolotlModel::get(skin);
    if (model == nullptr)
        return;

    std::array<float, AxolotlModel::PartCount> angles{};
    std::array<float, AxolotlModel::PartCount> partYaw{};
    std::array<float, AxolotlModel::PartCount> partRoll{};
    using namespace AxolotlModel;

    const float amount = dying ? 0.0f : limbAmount;
    const float wave = std::sin(animationPhase);
    const float counterWave = std::sin(animationPhase + Pi);
    angles[Body] = dying ? 0.0f : pitchDegrees;
    partYaw[Tail] = wave * 22.0f * (0.4f + 0.6f * amount); // the tail sways side to side
    partYaw[Head] = -wave * 6.0f * amount;
    // The gills flutter a little all the time (Minecraft: they follow the breathing).
    const float flutter = std::sin(animationPhase * 1.7f) * 10.0f;
    partYaw[LeftGills] = GillYawSign * (-25.0f + flutter);
    partYaw[RightGills] = GillYawSign * (25.0f - flutter);
    angles[TopGills] = 12.0f + flutter * 0.5f;
    if (inWater) { // legs stick out to the sides and paddle
        partRoll[RightHindLeg] = LegRollSign * 45.0f;
        partRoll[LeftHindLeg] = -LegRollSign * 45.0f;
        partRoll[RightFrontLeg] = LegRollSign * 45.0f;
        partRoll[LeftFrontLeg] = -LegRollSign * 45.0f;
        angles[RightHindLeg] = wave * 20.0f * amount;
        angles[LeftHindLeg] = counterWave * 20.0f * amount;
        angles[RightFrontLeg] = counterWave * 20.0f * amount;
        angles[LeftFrontLeg] = wave * 20.0f * amount;
    } else { // walking on land: legs swing back and forth
        partRoll[RightHindLeg] = LegRollSign * 15.0f;
        partRoll[LeftHindLeg] = -LegRollSign * 15.0f;
        partRoll[RightFrontLeg] = LegRollSign * 15.0f;
        partRoll[LeftFrontLeg] = -LegRollSign * 15.0f;
        angles[RightHindLeg] = wave * 35.0f * amount;
        angles[LeftHindLeg] = counterWave * 35.0f * amount;
        angles[RightFrontLeg] = counterWave * 35.0f * amount;
        angles[LeftFrontLeg] = wave * 35.0f * amount;
    }

    const float progress = deathProgress();
    const float roll =
        dying ? -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f)) : -90.0f * playDeadBlend;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    const float scale = modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                partYaw.data(), partRoll.data(), 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}
