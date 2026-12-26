#include "entities/mobs/hostile/zombie/Zombie.hpp"

#include "Player.hpp"
#include "DroppedItems.hpp" // REDSTONE_DROWNED_HOLD
#include "World.hpp"
#include "biomes/Biome.hpp"
#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/AttackGolemGoal.hpp" // GOLEM_COMBAT
#include "entities/ai/goal/target/TargetGoals.hpp"
#include "entities/mobs/hostile/zombie/ZombieModel.hpp"
#include "entities/mobs/hostile/skeleton/Arrow.hpp" // REDSTONE_DROWNED_TRIDENT

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

// Speeds in blocks/second. The brain asks for a fraction of ChaseSpeed:
// chasing = 1.0, strolling = WanderSpeed / ChaseSpeed.
constexpr float ChaseSpeed = 3.4f;
constexpr float WanderSpeed = 1.2f;
constexpr float StrollModifier = WanderSpeed / ChaseSpeed;
constexpr float FollowRange = 28.0f; // vanilla 35; the A* search radius is 28
constexpr float EyeHeight = 1.7f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 360.0f; // degrees per second
constexpr float Pi = 3.14159265f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

// REDSTONE_DROWNED_TRIDENT: a drowned with a trident keeps its distance and throws it (port of DrownedTridentAttackGoal).
constexpr float ThrowRange = 10.0f;
constexpr int ThrowIntervalTicks = 40; // AI ticks (20 per second)

class TridentThrowGoal : public Goal {
  public:
    explicit TridentThrowGoal(Zombie& owner) : mob(owner) {
        setFlags(Goal::Move | Goal::Look);
    }
    bool canUse() override {
        return mob.hasTarget() && mob.holdsTrident();
    }
    void start() override {
        mob.setAggressive(true);
        cooldown = 20;
        pathCooldown = 0;
        seeTime = 0;
    }
    void stop() override {
        mob.setAggressive(false);
        mob.navigation.stop();
        seeTime = 0;
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }
    void tick() override {
        if (!mob.hasTarget())
            return;
        const Vec3 target = mob.targetFeet();
        const float distanceSqr = AiMath::distanceSqr(mob.position, target);
        const bool sees = mob.hasLineOfSightToPlayer();
        seeTime = sees ? std::min(seeTime + 1, 100) : 0;
        mob.lookControl.setLookAt(target.x, target.y + Player::EyeHeight, target.z, 30.0f, 30.0f);
        const bool inRange = distanceSqr <= ThrowRange * ThrowRange;
        if (inRange && seeTime >= 5) {
            mob.navigation.stop();
        } else if (--pathCooldown <= 0) {
            pathCooldown = 6 + AiMath::randomInt(6);
            mob.navigation.moveTo(target, 2, 1.0f);
        }
        if (--cooldown <= 0 && sees && inRange) {
            mob.throwTridentAt(target);
            cooldown = ThrowIntervalTicks;
        }
    }

  private:
    Zombie& mob;
    int cooldown{20};
    int pathCooldown{0};
    int seeTime{0};
};

} // namespace

Zombie::Zombie(Vec3 feetPosition, ZombieModel::Skin initialSkin)
    : Mob(feetPosition, 0.6f, 1.95f, 20.0f),
      useEnvironmentSkin(initialSkin == ZombieModel::Skin::Automatic),
      skin(useEnvironmentSkin ? ZombieModel::Skin::Zombie : initialSkin) {
    movementSpeed = ChaseSpeed;
    followRange = FollowRange;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    sayTimer = randomRange(2.0f, 7.0f);
    registerGoals();
}

// The zombie's brain (vanilla priorities; lower number = more important).
void Zombie::registerGoals() {
    if (skin == ZombieModel::Skin::Drowned && randomRange(0.0f, 1.0f) < 0.15f) { // REDSTONE_DROWNED_TRIDENT
        hasTrident = true;
        goalSelector.add<TridentThrowGoal>(2, *this);
    }
    goalSelector.add<MeleeAttackGoal>(3, *this, 1.0f, false);
    goalSelector.add<AttackGolemGoal>(4, *this, 1.0f, 3.0f); // GOLEM_COMBAT
    goalSelector.add<RandomStrollGoal>(7, *this, StrollModifier);
    goalSelector.add<LookAtPlayerGoal>(8, *this, 8.0f);
    goalSelector.add<RandomLookAroundGoal>(8, *this);

    targetSelector.add<HurtByTargetGoal>(1, *this)->setAlertOthers();
    targetSelector.add<NearestAttackablePlayerGoal>(2, *this, true);
}

// REDSTONE_DROWNED_TRIDENT
void Zombie::throwTridentAt(Vec3 targetFeet) {
    const float yawRadians = yaw / 57.29577951f;
    const Vec3 eye = eyePosition();
    throwOrigin = {eye.x + std::sin(yawRadians) * 0.5f, eye.y - 0.15f, eye.z + std::cos(yawRadians) * 0.5f};
    const float dx = targetFeet.x - throwOrigin.x;
    const float dy = targetFeet.y + 1.2f - throwOrigin.y;
    const float dz = targetFeet.z - throwOrigin.z;
    const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
    const float flightTime = std::max(0.12f, distance / ArrowPhysics::Speed);
    const float spread = 0.05f * ArrowPhysics::Speed;
    throwVelocity = {dx / flightTime + randomRange(-spread, spread),
                     dy / flightTime + 0.5f * ArrowPhysics::Gravity * flightTime +
                         randomRange(-spread, spread),
                     dz / flightTime + randomRange(-spread, spread)};
    throwPending = true;
    pendingSounds.push_back(MobSound::TridentThrow); /* REDSTONE_TRIDENT_SOUNDS */
}

bool Zombie::takeThrow(Vec3& origin, Vec3& velocityOut) {
    if (!throwPending)
        return false;
    throwPending = false;
    origin = throwOrigin;
    velocityOut = throwVelocity;
    return true;
}

void Zombie::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::ZombieDeath : MobSound::ZombieHurt);
    if (died) {
        static std::mt19937 lootRandom{std::random_device{}()};
        // REDSTONE_DROWNED_HOLD: a Drowned that carried a trident may drop it
        if (hasTrident && std::uniform_real_distribution<float>(0.0f, 1.0f)(lootRandom) < 0.35f) // DROP_CHANCE
            pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::Trident});
        const int count = std::uniform_int_distribution<int>(0, 2)(lootRandom);
        if (count > 0) {
            pendingDrops.push_back({Block::Air, count, ToolType::None, 0, CraftItem::RottenFlesh});
        }
    }
}

void Zombie::updateSunExposure(const World& world, bool daytime, float deltaTime) {
    if (skin == ZombieModel::Skin::Husk) { // REDSTONE_HUSK_SUN: husks do not burn in the sun
        sunCheckTimer = 0.25f;
        sunExposureTime = 0.0f;
        return;
    }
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

// Skin follows the environment (water -> drowned, desert -> husk).
void Zombie::frameStart(World& world, float deltaTime) {
    (void)deltaTime;
    if (!useEnvironmentSkin)
        return;
    const int blockX = static_cast<int>(std::floor(position.x));
    const int blockZ = static_cast<int>(std::floor(position.z));
    bool inWater = false;
    const int firstBlockY = static_cast<int>(std::floor(position.y + 0.1f));
    const int lastBlockY = static_cast<int>(std::floor(position.y + height - 0.1f));
    for (int y = firstBlockY; y <= lastBlockY && !inWater; ++y) {
        Block block = Block::Air;
        inWater = world.tryGetBlockAtWorld(blockX, y, blockZ, block) && isWaterBlock(block);
    }
    if (inWater) {
        skin = ZombieModel::Skin::Drowned;
    } else if (world.biomeAtWorld(blockX, blockZ) == BiomeType::Desert) {
        skin = ZombieModel::Skin::Husk;
    } else {
        skin = ZombieModel::Skin::Zombie;
    }
}

void Zombie::afterPhysics(float deltaTime) {
    const bool moving = isMoving();
    animTime += deltaTime;
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);
    walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 4.0f;

    // One footstep each time a leg passes the middle of its swing.
    const int stepIndex = static_cast<int>(walkPhase / Pi);
    if (stepIndex != lastStepIndex) {
        lastStepIndex = stepIndex;
        if (grounded && moving)
            pendingSounds.push_back(MobSound::ZombieStep);
    }

    // Random groan, more often while hunting.
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::ZombieSay);
        sayTimer = hasTarget() ? randomRange(2.5f, 5.0f) : randomRange(5.0f, 12.0f);
    }
}

// REDSTONE_DROWNED: the mob framework halves every mob's speed in water; a drowned swims at full speed.
void Zombie::beforePhysics(float deltaTime) {
    (void)deltaTime;
    if (skin == ZombieModel::Skin::Drowned && isInWater() && isMoving()) {
        velocity.x *= 2.0f;
        velocity.z *= 2.0f;
    }
}

void Zombie::draw(GLuint shaderProgram) const {
    const SkinModel* model = ZombieModel::get(skin);
    if (model == nullptr)
        return;

    std::array<float, ZombieModel::PartCount> angles{};
    std::array<float, ZombieModel::PartCount> yawAngles{};
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 50.0f * blend;
    angles[ZombieModel::RightLeg] = swing;
    angles[ZombieModel::LeftLeg] = -swing;

    // Arms stay stretched forward, with a slow sway plus a small swing while walking.
    const float armSway = std::sin(animTime * 1.6f) * 3.0f + std::sin(walkPhase) * 6.0f * blend;
    angles[ZombieModel::RightArm] = -90.0f + armSway;
    angles[ZombieModel::LeftArm] = -90.0f - armSway;
    const bool raisedTrident = hasTrident && hasTarget() && !dying; // REDSTONE_DROWNED_HOLD
    if (raisedTrident) // vanilla THROW_SPEAR: the right arm goes straight up
        angles[ZombieModel::RightArm] = -170.0f + armSway * 0.3f;
    // Head: idle breathing + looking at what the LookControl wants.
    angles[ZombieModel::Head] =
        std::sin(animTime * 1.2f) * 2.0f + (dying ? 0.0f : modelHeadPitch());
    yawAngles[ZombieModel::Head] = dying ? 0.0f : relativeHeadYaw();

    // Death: fall over sideways quickly, then lie still until removal.
    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    std::vector<Mat4> mobPartModels; // REDSTONE_DROWNED_HOLD
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{1.0f, 1.0f, 1.0f}, Vec3{1.0f, 0.1f, 0.1f}, nullptr,
                &mobPartModels);
    if (hasTrident && !dying && mobPartModels.size() > static_cast<std::size_t>(ZombieModel::RightArm)) { // REDSTONE_DROWNED_HOLD
        // the zombie's arm is 0.9375 of the player's; the hand sits 1 px in, 10 px down, 2 px forward
        Mat4 armScale = Mat4::identity();
        armScale.value[0] = 0.9375f;
        armScale.value[5] = 0.9375f;
        armScale.value[10] = 0.9375f;
        Mat4 itemToArm{};
        itemToArm.value = {-1.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 1.0f, 0.0f,
                           0.0f, 1.0f, 0.0f, 0.0f, -1.0f / 16.0f, -10.0f / 16.0f, 2.0f / 16.0f, 1.0f};
        const float flip = raisedTrident ? 180.0f : 0.0f;
        const Mat4 handModel = mobPartModels[ZombieModel::RightArm] * armScale * itemToArm *
                               rotationXMatrix(flip) *
                               Mat4::translationYaw(Vec3{0.0f, 0.0f, 0.0f}, 60.0f) *
                               translationMatrix(Vec3{0.0f, 10.0f / 16.0f, 0.0f});
        drawHeldTridentModel(shaderProgram, handModel);
    }
}
