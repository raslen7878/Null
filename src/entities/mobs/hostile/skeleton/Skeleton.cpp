#include "entities/mobs/hostile/skeleton/Skeleton.hpp"

#include "Player.hpp"
#include "World.hpp"
#include "biomes/Biome.hpp" // REDSTONE_STRAY
#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/AttackGolemGoal.hpp" // GOLEM_COMBAT
#include "entities/ai/goal/target/TargetGoals.hpp"
#include "entities/mobs/hostile/skeleton/Arrow.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float ChaseSpeed = 3.6f; // blocks/second at speed modifier 1.0
constexpr float WanderSpeed = 1.2f;
constexpr float StrollModifier = WanderSpeed / ChaseSpeed;
constexpr float FollowRange = 16.0f; // vanilla value
constexpr float EyeHeight = 1.74f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 360.0f;
constexpr float AttackRadius = 15.0f; // shoots from up to this far away
constexpr int ShotIntervalTicks =
    20; // AI ticks (20 per second) between the end of a shot and the next draw
constexpr int SeenTicksBeforeStanding =
    20; // must have seen the player for 1 s before it stands and strafes
constexpr float Pi = 3.14159265f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

// SKELETON_AI: port of Minecraft's RangedBowAttackGoal. Walks into range, then stands, strafes and
// shoots.
class BowAttackGoal : public Goal {
  public:
    explicit BowAttackGoal(Skeleton& owner) : mob(owner) {
        setFlags(Flag::Move | Flag::Look);
    }

    bool canUse() override {
        return mob.hasTarget();
    }
    bool canContinueToUse() override {
        return mob.hasTarget();
    }

    void start() override {
        mob.setAggressive(true);
        cooldown = 20;
        pathCooldown = 0;
        seeTime = 0;
        strafingTime = -1;
        drawTicks = -1;
        mob.bowPullTicks = 0;
        mob.setStrafe(false, 0.0f, 0.0f);
    }

    void stop() override {
        mob.setAggressive(false);
        mob.navigation.stop();
        seeTime = 0;
        strafingTime = -1;
        drawTicks = -1;
        mob.bowPullTicks = 0;
        mob.setStrafe(false, 0.0f, 0.0f);
    }

    bool requiresUpdateEveryTick() const override {
        return true;
    }

    void tick() override {
        if (!mob.hasTarget())
            return;
        const Vec3 target = mob.targetFeet();
        const float dx = target.x - mob.position.x;
        const float dz = target.z - mob.position.z;
        const float distanceSqr = AiMath::distanceSqr(mob.position, target);
        const bool sees = mob.hasLineOfSightToPlayer();
        if (sees != (seeTime > 0))
            seeTime = 0;
        seeTime += sees ? 1 : -1;
        mob.lookControl.setLookAt(target.x, target.y + Player::EyeHeight, target.z, 30.0f, 30.0f);

        const bool inRange = distanceSqr <= AttackRadius * AttackRadius;
        if (inRange && seeTime >= SeenTicksBeforeStanding) {
            mob.navigation.stop(); // stands, and strafes below
            ++strafingTime;
        } else {
            strafingTime = -1;
            if (--pathCooldown <= 0) {
                pathCooldown = 6 + AiMath::randomInt(6);
                mob.navigation.moveTo(target, 2, 1.0f);
            }
        }

        if (strafingTime >= 20) {
            if (randomRange(0.0f, 1.0f) < 0.3f)
                clockwise = !clockwise;
            if (randomRange(0.0f, 1.0f) < 0.3f)
                backwards = !backwards;
            strafingTime = 0;
        }
        if (strafingTime > -1) {
            const float distance = std::sqrt(distanceSqr);
            if (distance > AttackRadius * 0.75f) {
                backwards = false;
            } else if (distance < AttackRadius * 0.25f) {
                backwards = true;
            }
            if (mob.takeStrafeBlocked())
                clockwise = !clockwise; // a wall: the other way
            const float length = std::max(std::sqrt(dx * dx + dz * dz), 0.001f);
            const float tx = dx / length;
            const float tz = dz / length;
            const float forward = backwards ? -0.5f : 0.5f;
            const float side = clockwise ? 0.5f : -0.5f;
            mob.setStrafe(true, (tx * forward + tz * side) * ChaseSpeed,
                          (tz * forward - tx * side) * ChaseSpeed);
        } else {
            mob.setStrafe(false, 0.0f, 0.0f);
        }

        if (drawTicks >= 0) {
            ++drawTicks;
            if (!sees && seeTime < -60) {
                drawTicks = -1; // lost sight for 3 seconds: lowers the bow
            } else if (sees && drawTicks >= 20) {
                drawTicks = -1;
                mob.shootAt(target);
                cooldown = ShotIntervalTicks;
            }
        } else if (--cooldown <= 0 && seeTime >= -60) {
            drawTicks = 0;
        }
        mob.bowPullTicks = drawTicks > 0 ? drawTicks : 0; // the bow's drawing frames
    }

  private:
    Skeleton& mob;
    int cooldown{20};
    int pathCooldown{0};
    int seeTime{0};
    int strafingTime{-1};
    int drawTicks{-1};
    bool clockwise{false};
    bool backwards{false};
};

} // namespace

Skeleton::Skeleton(Vec3 feetPosition) : Mob(feetPosition, 0.6f, 1.99f, 20.0f) {
    movementSpeed = ChaseSpeed;
    followRange = FollowRange;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    sayTimer = randomRange(2.0f, 7.0f);
    registerGoals();
}

// The skeleton's brain (lower number = more important).
void Skeleton::registerGoals() {
    goalSelector.add<BowAttackGoal>(4, *this);
    goalSelector.add<AttackGolemGoal>( // GOLEM_COMBAT: shoots at golems
        4, *this, 1.0f, 3.0f, 12.0f, [this](Mob& golem) { shootAt(golem.position); });
    goalSelector.add<RandomStrollGoal>(5, *this, StrollModifier);
    goalSelector.add<LookAtPlayerGoal>(6, *this, 8.0f);
    goalSelector.add<RandomLookAroundGoal>(6, *this);

    targetSelector.add<HurtByTargetGoal>(1, *this);
    targetSelector.add<NearestAttackablePlayerGoal>(2, *this, true);
}

void Skeleton::shootAt(Vec3 targetFeet) {
    // From just in front of the face, aimed at the player's chest with the arc worked out.
    const float yawRadians = yaw / 57.29577951f;
    const Vec3 eye = eyePosition();
    shotOrigin = {eye.x + std::sin(yawRadians) * 0.5f, eye.y - 0.15f,
                  eye.z + std::cos(yawRadians) * 0.5f};
    const float dx = targetFeet.x - shotOrigin.x;
    const float dy = targetFeet.y + 1.2f - shotOrigin.y;
    const float dz = targetFeet.z - shotOrigin.z;
    const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
    const float flightTime = std::max(0.12f, distance / ArrowPhysics::Speed);
    const float spread = 0.035f * ArrowPhysics::Speed; // a little inaccuracy
    shotVelocity = {dx / flightTime + randomRange(-spread, spread),
                    dy / flightTime + 0.5f * ArrowPhysics::Gravity * flightTime +
                        randomRange(-spread, spread),
                    dz / flightTime + randomRange(-spread, spread)};
    shotPending = true;
    pendingSounds.push_back(MobSound::BowShoot);
}

bool Skeleton::takeShot(Vec3& origin, Vec3& velocityOut) {
    if (!shotPending)
        return false;
    shotPending = false;
    origin = shotOrigin;
    velocityOut = shotVelocity;
    return true;
}

void Skeleton::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::SkeletonDeath : MobSound::SkeletonHurt);
    if (died) {
        static std::mt19937 lootRandom{std::random_device{}()};
        const int bones = std::uniform_int_distribution<int>(0, 2)(lootRandom);
        const int arrows = std::uniform_int_distribution<int>(0, 2)(lootRandom);
        if (bones > 0) {
            pendingDrops.push_back({Block::Air, bones, ToolType::None, 0, CraftItem::Bone});
        }
        if (arrows > 0) {
            pendingDrops.push_back({Block::Air, arrows, ToolType::None, 0, CraftItem::Arrow});
        }
        if (std::uniform_int_distribution<int>(0, 11)(lootRandom) == 0) { // PLAYER_BOW
            pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::Bow});
        }
    }
}

// Same as the zombie: standing in the open sky in daylight burns 2 hit points every 0.5 s.
void Skeleton::updateSunExposure(const World& world, bool daytime, float deltaTime) {
    if (!daytime || dying || dead) {
        sunCheckTimer = 0.25f;
        sunExposureTime = 0.0f;
        return;
    }
    sunCheckTimer -= deltaTime;
    if (sunCheckTimer > 0.0f)
        return;
    constexpr float ExposureCheckInterval = 0.25f;
    sunCheckTimer = ExposureCheckInterval;

    const int blockX = static_cast<int>(std::floor(position.x));
    const int blockZ = static_cast<int>(std::floor(position.z));
    const int firstBlockY = static_cast<int>(std::floor(position.y + height));
    bool exposedToSun = world.isChunkLoadedAt(blockX, blockZ);
    for (int y = firstBlockY; exposedToSun && y < Chunk::Height; ++y) {
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(blockX, y, blockZ, block) || block != Block::Air) {
            exposedToSun = false;
        }
    }
    if (!exposedToSun) {
        sunExposureTime = 0.0f;
        return;
    }
    sunExposureTime += ExposureCheckInterval;
    constexpr float SunDamageInterval = 0.5f;
    while (sunExposureTime >= SunDamageInterval) {
        sunExposureTime -= SunDamageInterval;
        hurt(2.0f, {0.0f, 0.0f, 0.0f});
        if (dying) {
            sunExposureTime = 0.0f;
            break;
        }
    }
}

// REDSTONE_STRAY: in a snowy biome the skeleton is a stray (own skin), like husk / drowned for the
// zombie.
void Skeleton::frameStart(World& world, float deltaTime) {
    (void)deltaTime;
    const int blockX = static_cast<int>(std::floor(position.x));
    const int blockZ = static_cast<int>(std::floor(position.z));
    switch (world.biomeAtWorld(blockX, blockZ)) {
    case BiomeType::SnowyPlains:
    case BiomeType::SnowyTaiga:
    case BiomeType::IceSpikes:
    case BiomeType::FrozenRiver:
    case BiomeType::FrozenOcean:
    case BiomeType::DeepFrozenOcean:
    case BiomeType::SnowySlopes:
    case BiomeType::FrozenPeaks:
    case BiomeType::Grove:
    case BiomeType::SnowyBeach:
        stray = true;
        break;
    default:
        stray = false;
        break;
    }
}

// SKELETON_AI: strafing - the body keeps facing the player while it slides sideways / back and
// forth.
void Skeleton::beforePhysics(float deltaTime) {
    if (!strafing || !hasTarget())
        return;
    if (collidedHorizontally)
        strafeBlocked = true;
    const Vec3 target = targetFeet();
    yaw =
        AiMath::approachAngle(yaw, AiMath::yawTowards(target.x - position.x, target.z - position.z),
                              turnSpeed * deltaTime);
    if (grounded) {
        velocity.x = strafeVelX;
        velocity.z = strafeVelZ;
    }
}

void Skeleton::afterPhysics(float deltaTime) {
    // SKELETON_AI: strafing also animates the legs
    const float stride =
        isMoving() ? moveSpeed : (strafing ? std::hypot(strafeVelX, strafeVelZ) : 0.0f);
    const bool moving = stride > 0.0001f;
    animTime += deltaTime;
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);
    walkPhase += stride * deltaTime * 4.0f;

    const int stepIndex = static_cast<int>(walkPhase / Pi);
    if (stepIndex != lastStepIndex) {
        lastStepIndex = stepIndex;
        if (grounded && moving)
            pendingSounds.push_back(MobSound::SkeletonStep);
    }

    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::SkeletonSay);
        sayTimer = hasTarget() ? randomRange(3.0f, 6.0f) : randomRange(5.0f, 14.0f);
    }
}

void Skeleton::draw(GLuint shaderProgram) const {
    // SKELETON_PULL: bow frame like Minecraft's (0 idle, then pulling_0, from 13 ticks pulling_1,
    // from 18 pulling_2)
    int bowFrame = 0;
    if (isAggressive() && hasTarget() && bowPullTicks > 0) {
        bowFrame = bowPullTicks >= 18 ? 3 : (bowPullTicks >= 13 ? 2 : 1);
    }
    const SkinModel* model = SkeletonModel::get(bowFrame, stray); // REDSTONE_STRAY
    if (model == nullptr)
        return;

    std::array<float, SkeletonModel::PartCount> angles{};
    std::array<float, SkeletonModel::PartCount> yawAngles{};
    std::array<float, SkeletonModel::PartCount> rollAngles{};
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 50.0f * blend;
    angles[SkeletonModel::RightLeg] = swing;
    angles[SkeletonModel::LeftLeg] = -swing;

    const float pitch = dying ? 0.0f : modelHeadPitch();
    if (isAggressive() && hasTarget() && !dying) {
        // Holding the bow up: both arms point where the head looks.
        angles[SkeletonModel::RightArm] = -90.0f + pitch;
        angles[SkeletonModel::LeftArm] = -90.0f + pitch;
        // SKELETON_ARMS: Minecraft BOW_AND_ARROW values (-0.1 rad right, +0.5 rad left, sign
        // flipped for our engine)
        yawAngles[SkeletonModel::RightArm] = 5.7f;
        yawAngles[SkeletonModel::LeftArm] = -28.6f;
    } else {
        angles[SkeletonModel::RightArm] = -swing * 0.8f + std::sin(animTime * 1.6f) * 2.0f;
        angles[SkeletonModel::LeftArm] = swing * 0.8f - std::sin(animTime * 1.6f) * 2.0f;
    }
    angles[SkeletonModel::Head] = pitch;
    // SKELETON_BOW: keep the bow upright in the hand whatever the arm does (the arm pose and the
    // bow's own turn add up to a fixed -225 degrees around X).
    // SKELETON_BOW_MC: fixed rotation of the bow inside the hand (from Minecraft's item
    // transforms). BowYaw: if the bow leans the wrong way sideways, flip its sign.
    constexpr float BowPitch = 50.15f;
    constexpr float BowYaw = -9.85f;
    constexpr float BowRoll = 178.25f;
    angles[SkeletonModel::Bow] = BowPitch;
    yawAngles[SkeletonModel::Bow] = BowYaw;
    rollAngles[SkeletonModel::Bow] = BowRoll;
    yawAngles[SkeletonModel::Head] = dying ? 0.0f : relativeHeadYaw();

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), rollAngles.data());
}
