#include "entities/mobs/passive/turtle/Turtle.hpp"

#include "World.hpp"
#include "entities/core/EntityPhysics.hpp"
#include "entities/mobs/passive/turtle/TurtleModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

// TURTLE_SCUTE: a baby that grows up drops one turtle scute in vanilla. The item itself
// (CraftItem::TurtleScute with assets/textures/items/turtle_scute.png) is not registered in
// the project yet. After adding it, set this to 1.
#define TURTLE_SCUTE_ITEM 1

namespace {

constexpr float Pi = 3.14159265f;
constexpr float RadToDeg = 57.29577951f;
constexpr float Gravity = 24.0f;  // same as EntityPhysics
constexpr float LandSpeed = 0.7f; // blocks per second on the beach (slow)
constexpr float SwimSpeed = 1.6f; // blocks per second in the sea (fast)
constexpr float FleeLandSpeed = 1.6f;
constexpr float FleeSwimSpeed = 3.0f;
constexpr float SinkSpeed = 0.3f; // turtles are not buoyant
constexpr float HopSpeed = 7.5f;  // up a 1-block step
constexpr float MaxHealth = 30.0f;
constexpr float BabyGrowthSeconds = 1200.0f;  // vanilla: one Minecraft day
constexpr float BabyScale = 0.3f;             // vanilla baby hitbox 0.36 x 0.12
constexpr float SeagrassGrowthBoost = 120.0f; // 10% of the growth time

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

Turtle::Turtle(Vec3 feetPosition, bool baby)
    : Entity(feetPosition, 1.2f, 0.4f, MaxHealth), directionTimer(randomRange(0.5f, 3.0f)),
      soundTimer(randomRange(6.0f, 16.0f)) {
    homePos = feetPosition; // TURTLE_EGGS
    if (baby)
        startAsBaby(BabyGrowthSeconds, BabyScale);
    yaw = randomRange(-180.0f, 180.0f);
    const float angle = yaw / RadToDeg;
    heading = Vec3{std::sin(angle), 0.0f, std::cos(angle)};
}

void Turtle::onHurt(bool died) {
    if (isBaby()) {
        pendingSounds.push_back(died ? MobSound::TurtleBabyDeath : MobSound::TurtleBabyHurt);
    } else {
        pendingSounds.push_back(died ? MobSound::TurtleDeath : MobSound::TurtleHurt);
    }
    if (died) {
        // Vanilla: 0-2 seagrass (adults only, a baby drops nothing).
        if (!isBaby()) {
            const int count = static_cast<int>(randomRange(0.0f, 3.0f));
            if (count > 0) {
                pendingDrops.push_back(
                    {Block::Seagrass, std::min(count, 2), ToolType::None, 0, CraftItem::None});
            }
        }
        return;
    }
    panicTimer = 6.0f;
    directionTimer = 6.0f;
    wantsToMove = true;
    const float length = std::sqrt(knockback.x * knockback.x + knockback.z * knockback.z);
    if (length > 0.001f) { // run away from the attacker
        heading = Vec3{knockback.x / length, inWater ? -0.1f : 0.0f, knockback.z / length};
        normalise(heading);
    }
}

bool Turtle::tryFeedSeagrass() {
    if (!isBaby() || dying || dead)
        return false;
    advanceGrowth(SeagrassGrowthBoost);
    heartBurst = 3;
    return true;
}

void Turtle::onGrownUp() {
#if TURTLE_SCUTE_ITEM
    pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::TurtleScute});
#endif
}

// Looks for water within 12 blocks (16 directions, 4 distances). Used so that a turtle on the
// beach sometimes heads back to the sea.
bool Turtle::findWaterDirection(const World& world, Vec3& direction) const {
    const int footY = static_cast<int>(std::floor(position.y + 0.1f));
    const int firstDirection = static_cast<int>(randomRange(0.0f, 16.0f));
    for (const float radius : {3.0f, 6.0f, 9.0f, 12.0f}) {
        for (int k = 0; k < 16; ++k) {
            const float angle = static_cast<float>((k + firstDirection) % 16) * (Pi / 8.0f);
            const float sx = std::sin(angle);
            const float sz = std::cos(angle);
            const int x = static_cast<int>(std::floor(position.x + sx * radius));
            const int z = static_cast<int>(std::floor(position.z + sz * radius));
            for (int y = footY; y >= footY - 2; --y) {
                if (waterAt(world, x, y, z)) {
                    direction = Vec3{sx, 0.0f, sz};
                    return true;
                }
            }
        }
    }
    return false;
}

void Turtle::chooseHeading(const World& world) {
    directionTimer = randomRange(3.0f, 8.0f);
    if (inWater) {
        const float angle = randomRange(-Pi, Pi);
        heading = Vec3{std::sin(angle), randomRange(-0.25f, 0.1f), std::cos(angle)};
        normalise(heading);
        wantsToMove = randomRange(0.0f, 1.0f) < 0.85f;
        return;
    }
    if (randomRange(0.0f, 1.0f) < 0.3f) { // stand still for a while
        wantsToMove = false;
        directionTimer = randomRange(2.0f, 6.0f);
        return;
    }
    wantsToMove = true;
    Vec3 towardsWater{0.0f, 0.0f, 1.0f};
    if (randomRange(0.0f, 1.0f) < 0.45f && findWaterDirection(world, towardsWater)) {
        heading = towardsWater;
        return;
    }
    const float angle = randomRange(-Pi, Pi);
    heading = Vec3{std::sin(angle), 0.0f, std::cos(angle)};
}

void Turtle::update(World& world, Vec3 playerPosition, float deltaTime) {
    const float dt = std::min(deltaTime, 0.1f);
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

    const bool wasBaby = isBaby();
    advanceGrowth(dt);
    if (wasBaby && !isBaby())
        onGrownUp();

    inWater = submergedAt(world, position, height);
    panicTimer = std::max(0.0f, panicTimer - dt);
    hopTimer = std::max(0.0f, hopTimer - dt);
    directionTimer -= dt;

    // Following a player with seagrass (not while fleeing).
    const float toPlayerX = playerPosition.x - position.x;
    const float toPlayerZ = playerPosition.z - position.z;
    const float playerDistanceSquared = toPlayerX * toPlayerX + toPlayerZ * toPlayerZ;
    if (panicTimer <= 0.0f && playerHoldsSeagrass && playerDistanceSquared < 12.0f * 12.0f) {
        if (playerDistanceSquared > 2.0f * 2.0f) {
            const float dy =
                inWater ? std::clamp(playerPosition.y + 0.3f - position.y, -2.0f, 2.0f) * 0.4f
                        : 0.0f;
            heading = Vec3{toPlayerX, dy, toPlayerZ};
            normalise(heading);
            wantsToMove = true;
        } else {
            wantsToMove = false;
        }
        directionTimer = 0.0f; // choose a new heading as soon as the seagrass is gone
    } else if (directionTimer <= 0.0f) {
        chooseHeading(world);
    }

    // TURTLE_EGGS: Breeding sets hasMate/matePosition: the partner (love) or the egg spot.
    if (hasMate && panicTimer <= 0.0f) {
        const float mateX = matePosition.x - position.x;
        const float mateZ = matePosition.z - position.z;
        const float mateDistance = std::sqrt(mateX * mateX + mateZ * mateZ);
        if (mateDistance > 0.5f) {
            const float mateY =
                inWater ? std::clamp(matePosition.y - position.y, -1.0f, 1.0f) * 0.4f : 0.0f;
            heading = Vec3{mateX, mateY, mateZ};
            normalise(heading);
            wantsToMove = true;
            directionTimer = 1.0f;
        } else {
            wantsToMove = false;
        }
    }

    const bool fleeing = panicTimer > 0.0f;
    if (inWater) {
        const float speed = wantsToMove ? (fleeing ? FleeSwimSpeed : SwimSpeed) : 0.0f;
        Vec3 want = heading;
        // Do not breach the surface: the turtle only swims up while there is water above it.
        const int x = static_cast<int>(std::floor(position.x));
        const int z = static_cast<int>(std::floor(position.z));
        if (!waterAt(world, x, static_cast<int>(std::floor(position.y + height + 0.2f)), z)) {
            want.y = std::min(want.y, -0.05f);
        }
        const float blend = std::min(1.0f, dt * 3.0f);
        velocity.x += (want.x * speed - velocity.x) * blend;
        velocity.z += (want.z * speed - velocity.z) * blend;
        if (hopTimer <= 0.0f) {
            // EntityPhysics adds gravity every frame: cancel it so the turtle sinks slowly
            // and at the same speed whatever the frame rate.
            velocity.y = want.y * speed - SinkSpeed + Gravity * deltaTime;
        }
        if (collidedHorizontally && grounded && wantsToMove && hopTimer <= 0.0f) {
            velocity.y = HopSpeed; // up the slope of the beach
            hopTimer = 0.4f;
        }
    } else {
        const float speed = wantsToMove ? (fleeing ? FleeLandSpeed : LandSpeed) : 0.0f;
        const float blend = std::min(1.0f, dt * 6.0f);
        velocity.x += (heading.x * speed - velocity.x) * blend;
        velocity.z += (heading.z * speed - velocity.z) * blend;
        if (collidedHorizontally && grounded && wantsToMove)
            velocity.y = HopSpeed;
    }
    EntityPhysics::step(world, *this, deltaTime);

    const float horizontalSpeed = std::sqrt(velocity.x * velocity.x + velocity.z * velocity.z);
    if (horizontalSpeed > 0.05f) {
        const float targetYaw = std::atan2(velocity.x, velocity.z) * RadToDeg;
        const float rate = (inWater ? 140.0f : 90.0f) * dt;
        yaw = wrapDegrees(yaw + std::clamp(wrapDegrees(targetYaw - yaw), -rate, rate));
    }
    const float targetPitch = inWater ? std::clamp(-velocity.y * 14.0f, -35.0f, 35.0f) : 0.0f;
    pitchDegrees += (targetPitch - pitchDegrees) * std::min(1.0f, dt * 5.0f);

    const float targetAmount =
        inWater ? (wantsToMove ? 1.0f : 0.25f) : std::min(1.0f, horizontalSpeed / LandSpeed);
    limbAmount += (targetAmount - limbAmount) * std::min(1.0f, dt * 8.0f);
    limbPhase += (inWater ? 5.0f : horizontalSpeed * 7.0f) * dt;

    if (!inWater && grounded && horizontalSpeed > 0.15f) {
        stepTimer -= dt;
        if (stepTimer <= 0.0f) {
            pendingSounds.push_back(isBaby() ? MobSound::TurtleBabyWalk : MobSound::TurtleWalk);
            stepTimer = isBaby() ? 0.35f : 0.55f;
        }
    }
    soundTimer -= dt;
    if (soundTimer <= 0.0f) {
        if (!inWater && !isBaby())
            pendingSounds.push_back(MobSound::TurtleIdle);
        soundTimer = randomRange(10.0f, 25.0f);
    }
    if (inWater && wantsToMove) { // splashing flippers now and then
        swimSoundTimer -= dt;
        if (swimSoundTimer <= 0.0f) {
            pendingSounds.push_back(MobSound::TurtleSwim);
            swimSoundTimer = randomRange(4.0f, 9.0f);
        }
    }
}

void Turtle::draw(GLuint shaderProgram) const {
    const SkinModel* model = TurtleModel::get();
    if (model == nullptr)
        return;

    std::array<float, TurtleModel::PartCount> angles{};
    std::array<float, TurtleModel::PartCount> partYaw{};
    std::array<float, TurtleModel::PartCount> partRoll{};
    angles[TurtleModel::Shell] = 90.0f;
    angles[TurtleModel::Belly] = 90.0f;

    // Minecraft TurtleModel.setupAnim (angles converted to degrees). In the water the hind
    // legs paddle and the front flippers flap; on land the legs sweep sideways instead.
    const float amount = dying ? 0.0f : limbAmount;
    const float a = std::cos(limbPhase);
    const float b = std::cos(limbPhase + Pi);
    if (inWater || !grounded) {
        angles[TurtleModel::RightHindLeg] = a * 28.6f * amount;
        angles[TurtleModel::LeftHindLeg] = b * 28.6f * amount;
        partRoll[TurtleModel::RightFrontLeg] = b * 35.0f * amount;
        partRoll[TurtleModel::LeftFrontLeg] = a * 35.0f * amount;
    } else {
        partYaw[TurtleModel::RightFrontLeg] = b * 40.0f * amount;
        partYaw[TurtleModel::LeftFrontLeg] = a * 40.0f * amount;
        partYaw[TurtleModel::RightHindLeg] = b * 15.0f * amount;
        partYaw[TurtleModel::LeftHindLeg] = a * 15.0f * amount;
    }

    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    const float scale = modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                partYaw.data(), partRoll.data(), dying ? 0.0f : pitchDegrees,
                Vec3{0.0f, 0.2f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}
