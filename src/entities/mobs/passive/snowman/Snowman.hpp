#pragma once

// SNOWMAN (MOBAI-FRAMEWORK, header-only): a small snow golem that guards you with snowballs.
//   * peaceful toward the player; 4 health; wanders and looks at the player
//   * throws a snowball every second at the nearest monster within 10 blocks. A snowball is an Arrow
//     with setSnowball(true): main spawns it (takeThrow), ProjectileRules lets it hit monsters, it
//     deals no damage but knocks them back
//   * leaves a layer of snow behind it; melts (1 damage per second) in water or in a desert

#include "biomes/Biome.hpp"
#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/core/Mob.hpp"
#include "entities/mobs/hostile/skeleton/Arrow.hpp" // ArrowPhysics
#include "entities/mobs/passive/snowman/SnowmanModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <vector>

// Monsters the snowman throws at.
inline bool isSnowmanTarget(MobType kind) {
    return kind == MobType::Zombie || kind == MobType::Skeleton || kind == MobType::Spider ||
           kind == MobType::Slime || kind == MobType::Witch || kind == MobType::Creeper ||
           kind == MobType::Pillager ||
           kind == MobType::CaveSpider ||
           kind == MobType::Silverfish ||
           kind == MobType::Endermite;
}

class Snowman : public Mob {
  public:
    static constexpr float BallSpeed = 18.0f; // blocks per second

    explicit Snowman(Vec3 feetPosition) : Mob(feetPosition, 0.6f, 1.7f, 4.0f) {
        movementSpeed = 3.2f;
        followRange = 12.0f;
        eyeHeight = 1.5f;
        jumpSpeed = 7.5f;
        turnSpeed = 240.0f;
        yaw = AiMath::randomRange(-180.0f, 180.0f);
        registerGoals();
    }

    MobType mobType() const override {
        return MobType::Snowman;
    }

    // The attack goal calls this; main collects the snowball with takeThrow() and spawns it.
    void throwAt(Vec3 targetFeet, float aimHeight) {
        const float yawRadians = yaw / 57.29577951f;
        const Vec3 eye = eyePosition();
        shotOrigin = {eye.x + std::sin(yawRadians) * 0.4f, eye.y - 0.1f,
                      eye.z + std::cos(yawRadians) * 0.4f};
        const float dx = targetFeet.x - shotOrigin.x;
        const float dy = targetFeet.y + aimHeight - shotOrigin.y;
        const float dz = targetFeet.z - shotOrigin.z;
        const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
        const float flightTime = std::max(0.1f, distance / BallSpeed);
        const float spread = 0.03f * BallSpeed;
        shotVelocity = {dx / flightTime + AiMath::randomRange(-spread, spread),
                        dy / flightTime + 0.5f * ArrowPhysics::Gravity * flightTime +
                            AiMath::randomRange(-spread, spread),
                        dz / flightTime + AiMath::randomRange(-spread, spread)};
        shotPending = true;
        throwAnim = 0.4f;
        pendingSounds.push_back(MobSound::SnowmanThrow);
    }
    bool takeThrow(Vec3& origin, Vec3& velocityOut) {
        if (!shotPending)
            return false;
        shotPending = false;
        origin = shotOrigin;
        velocityOut = shotVelocity;
        return true;
    }

    void onHurt(bool died) override {
        pendingSounds.push_back(died ? MobSound::SnowmanDeath : MobSound::SnowmanHurt);
    }

    void draw(GLuint shaderProgram) const override {
        const SkinModel* skin = SnowmanModel::get();
        if (skin == nullptr)
            return;
        std::array<float, SnowmanModel::PartCount> angles{};
        std::array<float, SnowmanModel::PartCount> yawAngles{};
        std::array<float, SnowmanModel::PartCount> rollAngles{};
        const float blend = dying ? 0.0f : walkBlend;
        const float swing = std::sin(walkPhase) * 12.0f * blend;
        // arms hang out sideways like sticks (roll), swing a little while walking
        rollAngles[SnowmanModel::RightArm] = -38.0f;
        rollAngles[SnowmanModel::LeftArm] = 38.0f;
        angles[SnowmanModel::RightArm] = swing;
        angles[SnowmanModel::LeftArm] = -swing;
        if (throwAnim > 0.0f) { // the right arm flings forward and up
            const float progress = throwAnim / 0.4f; // 1 -> 0
            angles[SnowmanModel::RightArm] = -100.0f * std::sin(progress * 3.14159265f);
        }
        angles[SnowmanModel::Head] = dying ? 0.0f : modelHeadPitch();
        yawAngles[SnowmanModel::Head] = dying ? 0.0f : relativeHeadYaw();

        const float progress = deathProgress();
        const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
        const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
        constexpr float Scale = 1.25f;
        skin->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                   yawAngles.data(), rollAngles.data(), 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                   Vec3{0.0f, 0.0f, 0.0f}, Vec3{Scale, Scale, Scale});
    }

  protected:
    void frameStart(World& world, float deltaTime) override {
        // melting: water or a desert hurts it once per second
        const int blockX = static_cast<int>(std::floor(position.x));
        const int blockZ = static_cast<int>(std::floor(position.z));
        const bool desert = world.biomeAtWorld(blockX, blockZ) == BiomeType::Desert;
        if (isInWater() || desert) {
            meltTimer += deltaTime;
            if (meltTimer >= 1.0f) {
                meltTimer -= 1.0f;
                hurt(1.0f, {0.0f, 0.0f, 0.0f});
            }
        } else {
            meltTimer = 0.0f;
        }
        // the snow trail
        trailTimer -= deltaTime;
        if (trailTimer <= 0.0f && !dying && !desert) {
            trailTimer = 0.3f;
            leaveSnow(world);
        }
    }

    void afterPhysics(float deltaTime) override {
        const bool moving = isMoving();
        walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 8.0f * deltaTime);
        walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 3.0f;
        throwAnim = std::max(0.0f, throwAnim - deltaTime);
    }

  private:
    void registerGoals() override; // below, after the goal

    void leaveSnow(World& world) {
        if (!grounded)
            return;
        const int x = static_cast<int>(std::floor(position.x));
        const int y = static_cast<int>(std::floor(position.y + 0.05f));
        const int z = static_cast<int>(std::floor(position.z));
        Block here = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, here) || here != Block::Air)
            return;
        Block below = Block::Air;
        if (!world.isSolidAtBlock(x, y - 1, z) || !world.tryGetBlockAtWorld(x, y - 1, z, below) ||
            isWaterBlock(below) || below == Block::SnowLayer)
            return;
        world.setBlockAtWorld(x, y, z, Block::SnowLayer);
    }

    float meltTimer{0.0f};
    float trailTimer{0.5f};
    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float throwAnim{0.0f};
    bool shotPending{false};
    Vec3 shotOrigin{0.0f, 0.0f, 0.0f};
    Vec3 shotVelocity{0.0f, 0.0f, 0.0f};
};

// Throws a snowball at the nearest monster (10 blocks) every second; comes closer when it is
// farther than 7 blocks.
class SnowballAttackGoal : public Goal {
  public:
    SnowballAttackGoal(Snowman& owner, float speed, float range)
        : snowman(owner), speedModifier(speed), attackRange(range) {
        setFlags(Flag::Move | Flag::Look);
    }

    bool canUse() override {
        if (snowman.aiTime() < nextSearch)
            return false;
        nextSearch = snowman.aiTime() + 10 + AiMath::randomInt(10);
        target = findTarget();
        return target != nullptr;
    }
    bool canContinueToUse() override {
        return isValid(target, attackRange * 1.3f);
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }
    void start() override {
        cooldown = 10;
        repathIn = 0;
    }
    void stop() override {
        snowman.navigation.stop();
        target = nullptr;
    }
    void tick() override {
        if (!isValid(target, attackRange * 1.3f))
            return;
        snowman.lookControl.setLookAt(target->position.x, target->position.y + target->height * 0.6f,
                                      target->position.z, 30.0f, 30.0f);
        const float distanceSqr = AiMath::horizontalDistanceSqr(snowman.position, target->position);
        if (distanceSqr > 7.0f * 7.0f) {
            if (--repathIn <= 0) {
                repathIn = 8;
                snowman.navigation.moveTo(target->position, 4, speedModifier);
            }
        } else {
            snowman.navigation.stop();
        }
        cooldown = std::max(cooldown - 1, 0);
        if (cooldown <= 0 && distanceSqr <= attackRange * attackRange) {
            snowman.throwAt(target->position, target->height * 0.6f);
            cooldown = 20;
        }
    }

  private:
    Snowman& snowman;
    float speedModifier;
    float attackRange;
    Mob* target{nullptr};
    long nextSearch{0};
    int repathIn{0};
    int cooldown{0};

    // The registry only holds living Mob objects, so it doubles as a "still exists" check.
    bool isValid(const Mob* other, float range) const {
        if (other == nullptr)
            return false;
        const auto& list = Mob::registry();
        if (std::find(list.begin(), list.end(), other) == list.end())
            return false;
        if (other->dying || other->dead)
            return false;
        return AiMath::horizontalDistanceSqr(snowman.position, other->position) <= range * range &&
               std::abs(other->position.y - snowman.position.y) < 6.0f;
    }

    Mob* findTarget() const {
        Mob* best = nullptr;
        float bestDistance = attackRange * attackRange;
        for (Mob* other : Mob::registry()) {
            if (other == &snowman || !isSnowmanTarget(other->mobType()) ||
                !isValid(other, attackRange))
                continue;
            const float distance = AiMath::horizontalDistanceSqr(snowman.position, other->position);
            if (distance < bestDistance) {
                bestDistance = distance;
                best = other;
            }
        }
        return best;
    }
};

inline void Snowman::registerGoals() {
    constexpr float StrollModifier = 1.0f / 3.2f;
    goalSelector.add<SnowballAttackGoal>(2, *this, 1.0f, 10.0f);
    goalSelector.add<RandomStrollGoal>(5, *this, StrollModifier);
    goalSelector.add<LookAtPlayerGoal>(6, *this, 6.0f);
    goalSelector.add<RandomLookAroundGoal>(7, *this);
}
