#include "entities/mobs/passive/dolphin/Dolphin.hpp"

#include "World.hpp"
#include "entities/core/EntityPhysics.hpp"
#include "entities/mobs/passive/dolphin/DolphinModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float Pi = 3.14159265f;
constexpr float RadToDeg = 57.29577951f;
constexpr float Gravity = 24.0f;  // same as EntityPhysics
constexpr float SwimSpeed = 2.4f; // blocks per second
constexpr float PanicSpeed = 4.5f;
constexpr float ChaseSpeed = 5.5f; // an angry dolphin
constexpr float AngrySeconds = 20.0f;
constexpr float BiteCooldown = 1.0f;
constexpr float MaxHealth = 10.0f; // keep equal to the Entity constructor argument
constexpr float FishHeal = 4.0f;
constexpr float DryOutSeconds = 120.0f; // vanilla: 2400 ticks of moisture
// Minecraft's model space is y-down / faces -Z, this engine is y-up / faces +Z, so a Z roll
// flips sign (an X pitch does not, like the pig body). If the side fins point INTO the body
// instead of drooping outwards, change this to +1.0f.
constexpr float FinRollSign = -1.0f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

bool submergedAt(const World& world, Vec3 position, float height) {
    const int x = static_cast<int>(std::floor(position.x));
    const int z = static_cast<int>(std::floor(position.z));
    const int footY = static_cast<int>(std::floor(position.y + 0.08f));
    const int headY = static_cast<int>(std::floor(position.y + height * 0.85f));
    Block foot = Block::Air;
    Block head = Block::Air;
    return world.tryGetBlockAtWorld(x, footY, z, foot) &&
           world.tryGetBlockAtWorld(x, headY, z, head) && isWaterBlock(foot) && isWaterBlock(head);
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

} // namespace

Dolphin::Dolphin(Vec3 feetPosition, bool baby)
    : Entity(feetPosition, 0.9f, 0.6f, 10.0f), directionTimer(randomRange(0.5f, 2.0f)),
      soundTimer(randomRange(4.0f, 9.0f)), swimSoundTimer(randomRange(5.0f, 10.0f)),
      jumpTimer(randomRange(6.0f, 16.0f)) {
    if (baby)
        startAsBaby();
    yaw = randomRange(-180.0f, 180.0f);
    const float angle = yaw / RadToDeg;
    swimDirection = Vec3{std::sin(angle), 0.0f, std::cos(angle)};
}

void Dolphin::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::DolphinDeath : MobSound::DolphinHurt);
    if (died) { // vanilla: 0-1 raw cod (adults only here, like the squid's ink)
        if (!isBaby() && randomRange(0.0f, 1.0f) < 0.5f) {
            ItemStack drop;
            drop.craftItem = CraftItem::RawCod;
            drop.count = 1;
            pendingDrops.push_back(drop);
        }
        return;
    }
    panicTimer = 4.0f;
    directionTimer = 4.0f;
    const float length = std::sqrt(knockback.x * knockback.x + knockback.z * knockback.z);
    if (length > 0.001f) { // swim away from the attacker
        swimDirection = Vec3{knockback.x / length, -0.1f, knockback.z / length};
        normalise(swimDirection);
    }
}

bool Dolphin::tryFeed(CraftItem item) {
    if (dying || dead)
        return false;
    if (item != CraftItem::RawCod && item != CraftItem::RawSalmon)
        return false;
    pendingSounds.push_back(MobSound::DolphinEat);
    health = std::min(MaxHealth, health + FishHeal);
    angryTimer = 0.0f; // a fed dolphin calms down
    panicTimer = 0.0f;
    return true;
}

bool Dolphin::attackPlayer(Vec3 playerPosition) {
    if (dying || dead || angryTimer <= 0.0f || attackCooldown > 0.0f)
        return false;
    const float dx = playerPosition.x - position.x;
    const float dz = playerPosition.z - position.z;
    const float dy = (playerPosition.y + 0.9f) - (position.y + height * 0.5f);
    if (dx * dx + dz * dz > 1.5f * 1.5f || std::abs(dy) > 1.5f)
        return false;
    attackCooldown = BiteCooldown;
    const float length = std::sqrt(dx * dx + dz * dz);
    lungeDirection =
        length > 0.001f ? Vec3{dx / length, 0.0f, dz / length} : Vec3{0.0f, 0.0f, 1.0f};
    pendingSounds.push_back(MobSound::DolphinAttack);
    return true;
}

void Dolphin::chooseDirection(Vec3 playerPosition) {
    const float dx = playerPosition.x - position.x;
    const float dz = playerPosition.z - position.z;
    const float distanceSquared = dx * dx + dz * dz;
    const bool curious = panicTimer <= 0.0f && distanceSquared < 16.0f * 16.0f &&
                         distanceSquared > 4.0f * 4.0f && randomRange(0.0f, 1.0f) < 0.4f;
    if (curious) { // swim over to the player
        const float dy = std::clamp(playerPosition.y + 0.5f - position.y, -3.0f, 3.0f);
        swimDirection = Vec3{dx, dy * 0.3f, dz};
        normalise(swimDirection);
        directionTimer = randomRange(2.0f, 4.0f);
        if (randomRange(0.0f, 1.0f) < 0.25f)
            pendingSounds.push_back(MobSound::DolphinPlay);
        return;
    }
    const float angle = randomRange(-Pi, Pi);
    swimDirection = Vec3{std::sin(angle), randomRange(-0.3f, 0.3f), std::cos(angle)};
    normalise(swimDirection);
    directionTimer = randomRange(3.0f, 8.0f);
}

// Leaps when the water surface is within 3 blocks above; otherwise it swims upwards a bit and
// tries again a second later.
bool Dolphin::tryLeap(const World& world) {
    const int x = static_cast<int>(std::floor(position.x));
    const int z = static_cast<int>(std::floor(position.z));
    const int startY = static_cast<int>(std::floor(position.y + height));
    int surfaceDistance = -1;
    for (int d = 0; d <= 3; ++d) {
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, startY + d, z, block))
            break;
        if (isWaterBlock(block))
            continue;
        Block above = Block::Air;
        if (block == Block::Air && world.tryGetBlockAtWorld(x, startY + d + 1, z, above) &&
            above == Block::Air) {
            surfaceDistance = d;
        }
        break;
    }
    if (surfaceDistance < 0) {
        ++jumpAttempts;
        if (jumpAttempts > 8) { // could not reach the surface: forget it for a while
            jumpAttempts = 0;
            jumpTimer = randomRange(10.0f, 20.0f);
        } else {
            swimDirection.y = 0.6f;
            normalise(swimDirection);
            directionTimer = 1.5f;
            jumpTimer = 1.0f;
        }
        return false;
    }

    const float surfaceY = static_cast<float>(startY + surfaceDistance);
    const float rise = (surfaceY - position.y) + 1.2f; // feet end up ~1.2 blocks above the water
    const float upSpeed = std::clamp(std::sqrt(2.0f * Gravity * rise), 7.0f, 12.0f);
    float hx = swimDirection.x;
    float hz = swimDirection.z;
    const float hl = std::sqrt(hx * hx + hz * hz);
    if (hl < 0.01f) {
        hx = std::sin(yaw / RadToDeg);
        hz = std::cos(yaw / RadToDeg);
    } else {
        hx /= hl;
        hz /= hl;
    }
    velocity = Vec3{hx * 3.2f, upSpeed, hz * 3.2f};
    grounded = false;
    leaping = true;
    leapTime = 0.0f;
    jumpAttempts = 0;
    jumpTimer = randomRange(12.0f, 28.0f);
    pendingSounds.push_back(MobSound::DolphinJump);
    if (randomRange(0.0f, 1.0f) < 0.5f)
        pendingSounds.push_back(MobSound::DolphinBlowhole);
    return true;
}

void Dolphin::turnTowardsVelocity(float deltaTime, float rate) {
    const float horizontalSquared = velocity.x * velocity.x + velocity.z * velocity.z;
    moving = horizontalSquared > 0.09f;
    if (horizontalSquared > 0.0004f) {
        const float targetYaw = std::atan2(velocity.x, velocity.z) * RadToDeg;
        float difference = targetYaw - yaw;
        while (difference > 180.0f)
            difference -= 360.0f;
        while (difference < -180.0f)
            difference += 360.0f;
        yaw += difference * std::min(1.0f, deltaTime * rate);
    }
    const float horizontal = std::max(std::sqrt(horizontalSquared), 0.3f);
    const float targetPitch =
        std::clamp(std::atan2(-velocity.y, horizontal) * RadToDeg, -60.0f, 60.0f);
    pitchDegrees += (targetPitch - pitchDegrees) * std::min(1.0f, deltaTime * 5.0f);
}

void Dolphin::updateLeap(World& world, float deltaTime) {
    EntityPhysics::step(world, *this, deltaTime); // gravity + collisions
    leapTime += deltaTime;
    animationPhase += deltaTime * 6.0f;
    turnTowardsVelocity(deltaTime, 8.0f);
    if (velocity.y < 0.0f && submergedAt(world, position, height)) { // splash down
        leaping = false;
        pendingSounds.push_back(MobSound::DolphinSplash);
        const float hl =
            std::max(std::sqrt(velocity.x * velocity.x + velocity.z * velocity.z), 0.001f);
        swimDirection = Vec3{velocity.x / hl, -0.3f, velocity.z / hl};
        normalise(swimDirection);
        directionTimer = 1.5f;
        velocity.x *= 0.5f;
        velocity.y *= 0.25f;
        velocity.z *= 0.5f;
    } else if (grounded || leapTime > 6.0f) { // landed on the shore
        leaping = false;
    }
}

void Dolphin::update(World& world, Vec3 playerPosition, float deltaTime) {
    const float dx = position.x - playerPosition.x;
    const float dz = position.z - playerPosition.z;
    if (dx * dx + dz * dz > 80.0f * 80.0f) {
        dead = true;
        return;
    }
    if (dying) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    advanceGrowth(deltaTime);

    // Hit by the player: an adult fights back (neutral mob), a baby just flees (panic).
    if (hurtByPlayerStamp != lastHurtStamp) {
        lastHurtStamp = hurtByPlayerStamp;
        if (!isBaby()) {
            angryTimer = AngrySeconds;
            panicTimer = 0.0f;
        }
    }
    angryTimer = std::max(0.0f, angryTimer - deltaTime);
    attackCooldown = std::max(0.0f, attackCooldown - deltaTime);

    if (leaping) {
        updateLeap(world, deltaTime);
        return;
    }

    if (!submergedAt(world, position, height)) {
        // Out of the water: it slides, groans, and slowly dries out.
        outOfWaterTimer += deltaTime;
        velocity.x *= 0.9f;
        velocity.z *= 0.9f;
        EntityPhysics::step(world, *this, deltaTime);
        moving = false;
        pitchDegrees += (0.0f - pitchDegrees) * std::min(1.0f, deltaTime * 4.0f);
        soundTimer -= deltaTime;
        if (soundTimer <= 0.0f) {
            pendingSounds.push_back(MobSound::DolphinIdle);
            soundTimer = randomRange(3.0f, 6.0f);
        }
        if (outOfWaterTimer > DryOutSeconds) {
            damageTimer -= deltaTime;
            if (damageTimer <= 0.0f) {
                damageTimer = 1.5f;
                hurt(1.0f, Vec3{0.0f, 0.0f, 0.0f});
            }
        }
        return;
    }
    outOfWaterTimer = 0.0f;
    damageTimer = 0.0f;

    panicTimer = std::max(0.0f, panicTimer - deltaTime);
    directionTimer -= deltaTime;
    if (directionTimer <= 0.0f)
        chooseDirection(playerPosition);
    if (angryTimer > 0.0f) { // swim straight at the player (chest height)
        swimDirection = Vec3{playerPosition.x - position.x,
                             playerPosition.y + 0.9f - (position.y + height * 0.5f),
                             playerPosition.z - position.z};
        normalise(swimDirection);
        directionTimer = 0.3f;
    }
    jumpTimer -= deltaTime;
    if (jumpTimer <= 0.0f && panicTimer <= 0.0f && angryTimer <= 0.0f) {
        tryLeap(world);
        if (leaping)
            return; // next frame updateLeap() takes over
    }

    const float speed =
        angryTimer > 0.0f ? ChaseSpeed : (panicTimer > 0.0f ? PanicSpeed : SwimSpeed);
    const float blend = std::min(1.0f, deltaTime * 2.5f);
    velocity.x += (swimDirection.x * speed - velocity.x) * blend;
    velocity.y += (swimDirection.y * speed - velocity.y) * blend;
    velocity.z += (swimDirection.z * speed - velocity.z) * blend;

    const Vec3 previous = position;
    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
    EntityPhysics::moveAxis(world, position, 0, (velocity.x + knockback.x) * dt, width, height);
    const bool hitVertical =
        EntityPhysics::moveAxis(world, position, 1, velocity.y * dt, width, height);
    EntityPhysics::moveAxis(world, position, 2, (velocity.z + knockback.z) * dt, width, height);
    const float decay = std::exp(-6.0f * dt);
    knockback.x *= decay;
    knockback.z *= decay;
    if (hitVertical) { // touched the sea floor: go the other way
        swimDirection.y = -swimDirection.y;
        velocity.y = 0.0f;
    }
    if (!submergedAt(world, position, height)) { // about to leave the water: turn back
        position = previous;
        swimDirection = Vec3{-swimDirection.x, -swimDirection.y, -swimDirection.z};
        velocity = Vec3{swimDirection.x * speed, swimDirection.y * speed, swimDirection.z * speed};
        directionTimer = 0.6f;
    }

    turnTowardsVelocity(deltaTime, 5.0f);
    // Minecraft: cos(0.3 * ageInTicks) with 20 ticks per second = 6 rad/s.
    animationPhase += deltaTime * 6.0f;

    soundTimer -= deltaTime;
    if (soundTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::DolphinIdleWater);
        soundTimer = randomRange(5.0f, 12.0f);
    }
    swimSoundTimer -= deltaTime;
    if (swimSoundTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::DolphinSwim);
        swimSoundTimer = randomRange(7.0f, 14.0f);
    }
}

void Dolphin::draw(GLuint shaderProgram) const {
    const SkinModel* model = DolphinModel::get(isBaby());
    if (model == nullptr)
        return;

    std::array<float, DolphinModel::PartCount> angles{};
    std::array<float, DolphinModel::PartCount> partYaw{};
    std::array<float, DolphinModel::PartCount> partRoll{};

    // Minecraft (DolphinModel.setupAnim): while it moves the body, tail and tail fin wave.
    const float wave = dying || !moving ? 0.0f : std::cos(animationPhase);
    angles[DolphinModel::Body] =
        pitchDegrees + (dying || !moving ? 0.0f : (-0.05f - 0.05f * wave) * RadToDeg);
    angles[DolphinModel::Tail] = moving && !dying ? -0.1f * wave * RadToDeg : -6.0f;
    angles[DolphinModel::TailFin] = -0.2f * wave * RadToDeg;
    // Fixed poses from the model definition (PI/3 = 60 deg, 2.0944 rad = 120 deg).
    angles[DolphinModel::BackFin] = 60.0f;
    angles[DolphinModel::LeftFin] = 60.0f;
    angles[DolphinModel::RightFin] = 60.0f;
    partRoll[DolphinModel::LeftFin] = 120.0f * FinRollSign;
    partRoll[DolphinModel::RightFin] = -120.0f * FinRollSign;

    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    const float scale = modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                partYaw.data(), partRoll.data(), 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}
