#include "entities/mobs/hostile/witch/Witch.hpp"

#include "Player.hpp"
#include "World.hpp"
#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/target/TargetGoals.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

// REDSTONE_WITCH
namespace {

constexpr float WalkSpeed = 3.6f; // blocks/second at speed modifier 1.0 (vanilla attribute 0.25)
constexpr float StrollModifier = 0.55f;
constexpr float FollowRange = 16.0f;
constexpr float EyeHeightValue = 1.62f;
constexpr float MaxHealthValue = 26.0f;
constexpr int DrinkDurationTicks = 32;       // vanilla: a potion takes 32 ticks to drink
constexpr float AttackRadius = 10.0f;        // vanilla RangedAttackGoal(1.0, 60, 10)
constexpr int AttackIntervalTicks = 60;
constexpr float Deg = 57.29577951f;

std::mt19937& randomEngine() {
    static std::mt19937 generator{std::random_device{}()};
    return generator;
}
float randomRange(float low, float high) {
    return std::uniform_real_distribution<float>(low, high)(randomEngine());
}
float chance() {
    return randomRange(0.0f, 1.0f);
}
float gaussian() {
    return std::normal_distribution<float>(0.0f, 1.0f)(randomEngine());
}

// Port of vanilla RangedAttackGoal: walks to within 10 blocks (and sight), stands, throws.
class WitchAttackGoal : public Goal {
  public:
    explicit WitchAttackGoal(Witch& owner) : mob(owner) {
        setFlags(Flag::Move | Flag::Look);
    }

    bool canUse() override {
        return mob.hasTarget();
    }
    bool canContinueToUse() override {
        return mob.hasTarget();
    }
    void stop() override {
        mob.navigation.stop();
        seeTime = 0;
        attackTime = -1;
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
        seeTime = sees ? seeTime + 1 : 0;

        if (distanceSqr > AttackRadius * AttackRadius || seeTime < 5) {
            if (--pathCooldown <= 0) {
                pathCooldown = 4 + AiMath::randomInt(4);
                mob.navigation.moveTo(target, 2, 1.0f);
            }
        } else {
            mob.navigation.stop();
        }
        mob.lookControl.setLookAt(target.x, target.y + Player::EyeHeight, target.z, 30.0f, 30.0f);

        if (--attackTime == 0) {
            if (!sees)
                return;
            if (mob.isDrinking()) { // finish the drink first
                attackTime = 1;
                return;
            }
            mob.throwPotionAt(target);
            attackTime = AttackIntervalTicks;
        } else if (attackTime < 0) {
            attackTime = AttackIntervalTicks;
        }
    }

  private:
    Witch& mob;
    int seeTime{0};
    int attackTime{-1};
    int pathCooldown{0};
};

} // namespace

Witch::Witch(Vec3 feetPosition) : Mob(feetPosition, 0.6f, 1.95f, MaxHealthValue) {
    movementSpeed = WalkSpeed;
    followRange = FollowRange;
    eyeHeight = EyeHeightValue;
    noseSpeed = 0.01f * static_cast<float>(AiMath::randomInt(10));
    idleSoundTimer = randomRange(4.0f, 12.0f);
    registerGoals();
}

void Witch::registerGoals() {
    goalSelector.add<FloatGoal>(1, *this);
    goalSelector.add<WitchAttackGoal>(2, *this);
    goalSelector.add<RandomStrollGoal>(3, *this, StrollModifier);
    goalSelector.add<LookAtPlayerGoal>(4, *this, 8.0f);
    goalSelector.add<RandomLookAroundGoal>(4, *this);

    targetSelector.add<HurtByTargetGoal>(1, *this);
    targetSelector.add<NearestAttackablePlayerGoal>(2, *this, true);
}

// ---- throwing -----------------------------------------------------------------------------
void Witch::throwPotionAt(Vec3 targetFeet) {
    const float dx0 = targetFeet.x - position.x;
    const float dz0 = targetFeet.z - position.z;
    const float horizontal = std::sqrt(dx0 * dx0 + dz0 * dz0);

    // Vanilla choice: harming by default, slowness from afar, weakness up close (poison: there is
    // no poison potion in this game yet).
    CraftItem item = CraftItem::SplashHarmingPotion;
    if (horizontal >= 8.0f && !PlayerSlowed) {
        item = CraftItem::SplashSlownessPotion;
    } else if (PlayerHealth >= 8.0f && !PlayerPoisoned) { // REDSTONE_POISON_POTION: vanilla order
        item = CraftItem::SplashPoisonPotion;
    } else if (horizontal <= 3.0f && !PlayerWeakened && chance() < 0.25f) {
        item = CraftItem::SplashWeaknessPotion;
    }

    // Starts a little in front of the body so it does not hit the witch itself.
    const float ux = horizontal > 0.001f ? dx0 / horizontal : 0.0f;
    const float uz = horizontal > 0.001f ? dz0 / horizontal : 1.0f;
    throwOrigin = {position.x + ux * 0.9f, position.y + eyeHeight - 0.2f, position.z + uz * 0.9f};

    const float xd = targetFeet.x - throwOrigin.x;
    const float zd = targetFeet.z - throwOrigin.z;
    const float yd = (targetFeet.y + Player::EyeHeight - 1.1f) - throwOrigin.y;
    const float flat = std::sqrt(xd * xd + zd * zd);
    float dirX = xd;
    float dirY = yd + flat * 0.2f; // vanilla lobs it a bit higher the farther the target is
    float dirZ = zd;
    const float length = std::max(std::sqrt(dirX * dirX + dirY * dirY + dirZ * dirZ), 0.001f);
    const float speed = horizontal <= 2.0f ? 9.0f : 15.0f; // vanilla 0.45 / 0.75 blocks per tick
    const float noise = 1.2f;                              // vanilla inaccuracy 8
    throwVelocity = {dirX / length * speed + gaussian() * noise,
                     dirY / length * speed + gaussian() * noise,
                     dirZ / length * speed + gaussian() * noise};
    throwItem = item;
    throwPending = true;
        pendingSounds.push_back(MobSound::WitchThrow);
}

bool Witch::takeThrow(Vec3& origin, Vec3& velocityOut, CraftItem& potion) {
    if (!throwPending)
        return false;
    throwPending = false;
    origin = throwOrigin;
    velocityOut = throwVelocity;
    potion = throwItem;
    return true;
}

// ---- drinking (vanilla Witch.aiStep) --------------------------------------------------------
void Witch::customAiStep() {
    Mob::customAiStep();
    if (dying || dead)
        return;

    if (fireResistTicks > 0) {
        --fireResistTicks;
        burnTimer = 0.0f; // immune to fire
    }
    if (speedTicks > 0)
        --speedTicks;

    if (drinkTicks > 0) {
        --drinkTicks;
        if (drinkTicks > 0 && drinkTicks % 8 == 0) {
        pendingSounds.push_back(MobSound::WitchDrink);
        }
        if (drinkTicks == 0)
            finishDrinking();
    } else {
        Drink pick = Drink::None;
        if (isInWater() && chance() < 0.15f) {
            pick = Drink::WaterBreathing;
        } else if (burning() && fireResistTicks <= 0 && chance() < 0.15f) {
            pick = Drink::FireResistance;
        } else if (health < MaxHealthValue && chance() < 0.05f) {
            pick = Drink::Healing;
        } else if (hasTarget() && speedTicks <= 0 && chance() < 0.5f &&
                   AiMath::distanceSqr(position, targetFeet()) > 121.0f) {
            pick = Drink::Swiftness;
        }
        if (pick != Drink::None) {
            drinkKind = pick;
            drinkTicks = DrinkDurationTicks;
        pendingSounds.push_back(MobSound::WitchDrink);
        }
    }
    // It stands still while drinking; swiftness makes it 20% faster.
    movementSpeed = drinkTicks > 0 ? 0.0f : WalkSpeed * (speedTicks > 0 ? 1.2f : 1.0f);
}

void Witch::finishDrinking() {
    switch (drinkKind) {
    case Drink::Healing:
        health = std::min(MaxHealthValue, health + 4.0f);
        break;
    case Drink::Swiftness:
        speedTicks = 3600;
        break;
    case Drink::FireResistance:
        fireResistTicks = 3600;
        break;
    default:
        break; // water breathing: nothing to breathe here
    }
    drinkKind = Drink::None;
}

void Witch::onHurt(bool died) {
        pendingSounds.push_back(MobSound::WitchHurt);
    if (!died)
        return;
    drinkTicks = 0;
    // A few of: glowstone dust, gunpowder, redstone, spider eye, sugar, glass bottle.
    for (int roll = 0; roll < 3; ++roll) {
        CraftItem item = CraftItem::GlowstoneDust;
        int count = 1 + AiMath::randomInt(2);
        switch (AiMath::randomInt(6)) {
        case 0: item = CraftItem::GlowstoneDust; break;
        case 1: item = CraftItem::Gunpowder; break;
        case 2: item = CraftItem::RedstoneDust; count = 2 + AiMath::randomInt(4); break;
        case 3: item = CraftItem::SpiderEye; break;
        case 4: item = CraftItem::Sugar; break;
        default: item = CraftItem::EmptyGlassBottle; break;
        }
        pendingDrops.push_back({Block::Air, count, ToolType::None, 0, item});
    }
}

void Witch::afterPhysics(float deltaTime) {
    ageSeconds += deltaTime;
    const bool moving = isMoving();
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);
    walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 4.0f;

    idleSoundTimer -= deltaTime;
    if (idleSoundTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::WitchIdle);
        idleSoundTimer = randomRange(6.0f, 18.0f);
    }
}

void Witch::draw(GLuint shaderProgram) const {
    // REDSTONE_WITCH_POTION: while drinking, the model that holds that potion (Drink enum: 1..4)
    const SkinModel* model = WitchModel::get(drinkTicks > 0 ? static_cast<int>(drinkKind) : 0);
    if (model == nullptr)
        return;

    std::array<float, WitchModel::PartCount> angles{};
    std::array<float, WitchModel::PartCount> yawAngles{};
    std::array<float, WitchModel::PartCount> rolls{};
    std::array<Vec3, WitchModel::PartCount> offsets{};

    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 40.0f * blend;
    angles[WitchModel::RightLeg] = swing;
    angles[WitchModel::LeftLeg] = -swing;
    // Folded arms, like the villager.
    constexpr float ArmsTilt = -43.0f;
    angles[WitchModel::Arms] = ArmsTilt;
    angles[WitchModel::RightArm] = ArmsTilt;
    angles[WitchModel::LeftArm] = ArmsTilt;

    angles[WitchModel::Head] = dying ? 0.0f : modelHeadPitch();
    yawAngles[WitchModel::Head] = dying ? 0.0f : relativeHeadYaw();

    // The bent hat: small fixed tilts (vanilla values, Z signs flipped by the axis conversion).
    angles[WitchModel::Hat2] = -3.0f;
    rolls[WitchModel::Hat2] = -1.5f;
    angles[WitchModel::Hat3] = -6.0f;
    rolls[WitchModel::Hat3] = -3.0f;
    angles[WitchModel::Hat4] = -12.0f;
    rolls[WitchModel::Hat4] = -6.0f;

    // The nose wiggles; it lifts while the witch drinks (vanilla).
    const float ageTicks = ageSeconds * 20.0f;
    angles[WitchModel::Nose] = std::sin(ageTicks * noseSpeed) * 4.5f;
    rolls[WitchModel::Nose] = -std::cos(ageTicks * noseSpeed) * 2.5f;
    if (drinkTicks > 0) {
        offsets[WitchModel::Nose] = {0.0f, -3.0f, 1.5f};
        angles[WitchModel::Nose] = -0.9f * Deg;
        rolls[WitchModel::Nose] = 0.0f;
    }

    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    const Vec3 noOffset{0.0f, 0.0f, 0.0f};
    const Vec3 unitScale{1.0f, 1.0f, 1.0f};
    const Vec3 hurtTint{1.0f, 0.1f, 0.1f};
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), rolls.data(), 0.0f, noOffset, noOffset, unitScale, hurtTint,
                offsets.data());
}
