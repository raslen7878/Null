#include "entities/mobs/hostile/pillager/Pillager.hpp"

#include "Player.hpp"
#include "World.hpp"
#include "entities/ai/goal/AttackGolemGoal.hpp"
#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/target/TargetGoals.hpp"
#include "entities/mobs/hostile/skeleton/Arrow.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

// Vanilla attribute 0.35 is about 5 blocks/second here (zombie 0.23 -> 3.4, skeleton 0.25 -> 3.6).
constexpr float ChaseSpeed = 5.0f;
constexpr float WanderSpeed = 1.2f;
constexpr float StrollModifier = WanderSpeed / ChaseSpeed;
constexpr float FollowRange = 32.0f; // vanilla value
constexpr float EyeHeight = 1.62f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 360.0f;
constexpr float AttackRadius = 8.0f;  // RangedCrossbowAttackGoal(this, 1.0, 8.0F)
constexpr int ChargeTicks = 25;       // vanilla crossbow charge time
constexpr float Pi = 3.14159265f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

// PILLAGER: port of Minecraft's RangedCrossbowAttackGoal. Walks into range, stops, loads for
// 25 ticks, waits 20-40 ticks and shoots while it can see the player.
class CrossbowAttackGoal : public Goal {
  public:
    explicit CrossbowAttackGoal(Pillager& owner) : mob(owner) {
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
        resetState();
        seeTime = 0;
        pathCooldown = 0;
    }

    void stop() override {
        mob.setAggressive(false);
        mob.navigation.stop();
        resetState();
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
        if (sees != (seeTime > 0))
            seeTime = 0;
        seeTime += sees ? 1 : -1;
        mob.lookControl.setLookAt(target.x, target.y + Player::EyeHeight, target.z, 30.0f, 30.0f);

        // Keep walking while the target is too far or not seen yet (and nothing is loaded).
        const bool needsToMove =
            (distanceSqr > AttackRadius * AttackRadius || seeTime < 5) && attackDelay == 0;
        if (needsToMove) {
            if (--pathCooldown <= 0) {
                pathCooldown = 20 + AiMath::randomInt(20);
                // It runs while the crossbow is empty and walks at half speed while loading.
                mob.navigation.moveTo(target, 2, state == State::Uncharged ? 1.0f : 0.5f);
            }
        } else {
            pathCooldown = 0;
            mob.navigation.stop();
        }

        switch (state) {
        case State::Uncharged:
            if (!needsToMove) {
                state = State::Charging;
                chargeTicks = 0;
            }
            break;
        case State::Charging:
            ++chargeTicks;
            // PILLAGER_CROSSBOW: like Minecraft, the start click at 20% and the middle at 50%.
            if (chargeTicks == ChargeTicks / 5)
                mob.pendingSounds.push_back(MobSound::PillagerCrossbowLoadStart);
            if (chargeTicks == (ChargeTicks + 1) / 2)
                mob.pendingSounds.push_back(MobSound::PillagerCrossbowLoadMiddle);
            if (chargeTicks >= ChargeTicks) {
                state = State::Charged;
                attackDelay = 20 + AiMath::randomInt(20);
                mob.pendingSounds.push_back(MobSound::PillagerCrossbowLoadEnd);
            }
            break;
        case State::Charged:
            if (--attackDelay <= 0)
                state = State::ReadyToAttack;
            break;
        case State::ReadyToAttack:
            if (sees) {
                mob.shootAt(target);
                resetState();
            }
            break;
        }
        mob.crossbowChargeTicks = state == State::Charging ? chargeTicks : 0;
        mob.crossbowCharged = state == State::Charged || state == State::ReadyToAttack;
    }

  private:
    enum class State { Uncharged, Charging, Charged, ReadyToAttack };

    void resetState() {
        state = State::Uncharged;
        chargeTicks = 0;
        attackDelay = 0;
        mob.crossbowChargeTicks = 0;
        mob.crossbowCharged = false;
    }

    Pillager& mob;
    State state{State::Uncharged};
    int chargeTicks{0};
    int attackDelay{0};
    int pathCooldown{0};
    int seeTime{0};
};

// RAID: the evoker keeps its distance and casts fangs, and now and then vexes.
class EvokerSpellGoal : public Goal {
  public:
    explicit EvokerSpellGoal(Pillager& owner) : mob(owner) {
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
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }
    void tick() override {
        if (!mob.hasTarget())
            return;
        const Vec3 target = mob.targetFeet();
        mob.lookControl.setLookAt(target.x, target.y + Player::EyeHeight, target.z, 30.0f, 30.0f);
        const float distance = AiMath::distanceSqr(mob.position, target);
        if (distance < 64.0f && --pathDelay <= 0) { // too close: back away
            pathDelay = 20;
            mob.navigation.moveTo({2.0f * mob.position.x - target.x, mob.position.y,
                                   2.0f * mob.position.z - target.z},
                                  0, 0.6f);
        } else if (distance > 144.0f && --pathDelay <= 0) {
            pathDelay = 20;
            mob.navigation.moveTo(target, 8, 0.6f);
        }
        ++ticks;
        if (ticks % 340 == 40)
            mob.castSpell(true);
        else if (ticks % 100 == 0)
            mob.castSpell(false);
    }

  private:
    Pillager& mob;
    int ticks{0};
    int pathDelay{0};
};

} // namespace

Pillager::Pillager(Vec3 feetPosition, bool isVindicatorFlag, bool isEvokerFlag)
    : Mob(feetPosition, 0.6f, 1.95f, 24.0f), vindicator(isVindicatorFlag), evoker(isEvokerFlag) {
    movementSpeed = ChaseSpeed;
    followRange = FollowRange;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    sayTimer = randomRange(2.0f, 7.0f);
    registerGoals();
}

// The pillager's brain (lower number = more important).
void Pillager::registerGoals() {
    if (evoker) {
        goalSelector.add<EvokerSpellGoal>(3, *this);
    } else if (vindicator) {
        goalSelector.add<MeleeAttackGoal>(3, *this, 1.0f, true);
    } else {
        goalSelector.add<CrossbowAttackGoal>(3, *this);
        goalSelector.add<AttackGolemGoal>( // GOLEM_COMBAT: shoots at golems
            4, *this, 1.0f, 3.0f, 12.0f, [this](Mob& golem) { shootAt(golem.position); });
    }
    goalSelector.add<RandomStrollGoal>(5, *this, StrollModifier);
    goalSelector.add<LookAtPlayerGoal>(8, *this, 15.0f);
    goalSelector.add<RandomLookAroundGoal>(8, *this);

    targetSelector.add<HurtByTargetGoal>(1, *this)->setAlertOthers();
    targetSelector.add<NearestAttackablePlayerGoal>(2, *this, true);
}

void Pillager::shootAt(Vec3 targetFeet) {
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
    const float spread = 0.02f * ArrowPhysics::Speed; // a crossbow is more accurate than a bow
    shotVelocity = {dx / flightTime + randomRange(-spread, spread),
                    dy / flightTime + 0.5f * ArrowPhysics::Gravity * flightTime +
                        randomRange(-spread, spread),
                    dz / flightTime + randomRange(-spread, spread)};
    shotPending = true;
    pendingSounds.push_back(MobSound::PillagerCrossbowShoot); // PILLAGER_CROSSBOW
}

bool Pillager::takeShot(Vec3& origin, Vec3& velocityOut) {
    if (!shotPending)
        return false;
    shotPending = false;
    origin = shotOrigin;
    velocityOut = shotVelocity;
    return true;
}

bool Pillager::attackPlayer(Vec3) {
    if (!takeAttack() || dying || dead)
        return false;
    attackSwing = 1.0f;
    return isWithinMeleeAttackRange();
}

void Pillager::onHurt(bool died) {
    if (evoker) {
        pendingSounds.push_back(died ? MobSound::EvokerDeath : MobSound::EvokerHurt);
        if (died)
            pendingDrops.push_back(
                {Block::Air, 1, ToolType::None, 0, CraftItem::TotemOfUndying});
        return;
    }
    if (vindicator) {
        pendingSounds.push_back(died ? MobSound::VindicatorDeath : MobSound::VindicatorHurt);
        static std::mt19937 loot{std::random_device{}()};
        if (died && std::uniform_int_distribution<int>(0, 1)(loot) == 1)
            pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::Emerald});
        return;
    }
    pendingSounds.push_back(died ? MobSound::PillagerDeath : MobSound::PillagerHurt);
    if (died) {
        // PILLAGER_DROPS: 5 to 8 arrows, like the skeleton's drops.
        static std::mt19937 lootRandom{std::random_device{}()};
        const int arrows = std::uniform_int_distribution<int>(5, 8)(lootRandom);
        if (arrows > 0)
            pendingDrops.push_back({Block::Air, arrows, ToolType::None, 0, CraftItem::Arrow});
    }
}

void Pillager::afterPhysics(float deltaTime) {
    const bool moving = isMoving();
    animTime += deltaTime;
    attackSwing = std::max(0.0f, attackSwing - 3.0f * deltaTime);
    castPose = std::max(0.0f, castPose - deltaTime);
    // EVOKER_ANIM: release the spell after 1 s of wind-up, ease the arms up and down.
    if (spellPending && castPose <= 1.0f) {
        (castingVex ? vexSpell : fangSpell) = true;
        spellPending = false;
    }
    castBlend += ((castPose > 0.0f ? 1.0f : 0.0f) - castBlend) * std::min(1.0f, 7.0f * deltaTime);
    // CROSSBOW_ANIM: ease into the loading pose when the charge starts and out when it ends.
    chargePose += ((crossbowChargeTicks > 0 ? 1.0f : 0.0f) - chargePose) *
                  std::min(1.0f, 12.0f * deltaTime);
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);
    walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 4.0f;

    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(evoker ? MobSound::EvokerIdle
                               : vindicator ? MobSound::VindicatorIdle : MobSound::PillagerIdle);
        sayTimer = hasTarget() ? randomRange(3.0f, 7.0f) : randomRange(6.0f, 16.0f);
    }
}

void Pillager::drawVindicator(GLuint shaderProgram) const {
    const SkinModel* model = PillagerModel::getVindicator();
    if (model == nullptr)
        return;
    std::array<float, PillagerModel::PartCount> angles{};
    std::array<float, PillagerModel::PartCount> yawAngles{};
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 45.0f * blend;
    angles[PillagerModel::RightLeg] = swing;
    angles[PillagerModel::LeftLeg] = -swing;
    // hunting: the axe is raised, and chops on each hit
    const bool hunting = !dying && hasTarget();
    angles[PillagerModel::RightArm] = hunting ? -148.0f + 108.0f * attackSwing : -swing * 0.6f;
    angles[PillagerModel::LeftArm] = hunting ? -20.0f : swing * 0.6f;
    angles[PillagerModel::CrossbowTurn] = 45.0f; // AXE_POSE
    angles[PillagerModel::Head] = dying ? 0.0f : modelHeadPitch();
    yawAngles[PillagerModel::Head] = dying ? 0.0f : relativeHeadYaw();
    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), nullptr);
}

void Pillager::draw(GLuint shaderProgram) const {
    if (evoker) {
        const SkinModel* robe = PillagerModel::getEvoker();
        if (robe == nullptr)
            return;
        std::array<float, PillagerModel::PartCount> angles{};
        std::array<float, PillagerModel::PartCount> yawAngles{};
        const float swing = std::sin(walkPhase) * 45.0f * (dying ? 0.0f : walkBlend);
        angles[PillagerModel::RightLeg] = swing;
        angles[PillagerModel::LeftLeg] = -swing;
        // EVOKER_ANIM: arms spread up and out, hands drawing small circles.
        std::array<float, PillagerModel::PartCount> rollAngles{};
        const float cast = dying ? 0.0f : castBlend;
        const float wave = std::sin(animTime * 13.0f);
        const float circle = std::cos(animTime * 13.0f);
        const float walkArm = swing * 0.6f * (1.0f - cast);
        angles[PillagerModel::RightArm] = -walkArm + cast * 20.0f * circle;
        angles[PillagerModel::LeftArm] = walkArm - cast * 20.0f * circle;
        rollAngles[PillagerModel::RightArm] = -cast * (125.0f + 12.0f * wave);
        rollAngles[PillagerModel::LeftArm] = cast * (125.0f + 12.0f * wave);
        angles[PillagerModel::Head] = dying ? 0.0f : modelHeadPitch() - 8.0f * cast;
        yawAngles[PillagerModel::Head] = dying ? 0.0f : relativeHeadYaw();
        const float fallen = deathProgress();
        robe->draw(shaderProgram, position, yaw, angles.data(), angles.size(),
                   dying ? 0.3f + 0.7f * (1.0f - fallen) : hurtTimer / Entity::HurtDuration,
                   -90.0f * std::sqrt(std::min(1.0f, fallen * 1.6f)), yawAngles.data(),
                   rollAngles.data());
        return;
    }
    if (vindicator) {
        drawVindicator(shaderProgram);
        return;
    }
    // CROSSBOW: standby, the three loading looks (Minecraft: pulling_1 from 58% and pulling_2
    // at 100% of the charge) and loaded with an arrow.
    int crossbowFrame = PillagerModel::Standby;
    if (!dying) {
        if (crossbowCharged) {
            crossbowFrame = PillagerModel::Loaded;
        } else if (crossbowChargeTicks > 0) {
            const float charge = static_cast<float>(crossbowChargeTicks) / 25.0f;
            crossbowFrame = charge >= 1.0f ? PillagerModel::Pulling2
                                           : (charge >= 0.58f ? PillagerModel::Pulling1
                                                              : PillagerModel::Pulling0);
        }
    }
    const SkinModel* model = PillagerModel::get(crossbowFrame);
    if (model == nullptr)
        return;

    std::array<float, PillagerModel::PartCount> angles{};
    std::array<float, PillagerModel::PartCount> yawAngles{};
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 45.0f * blend;
    angles[PillagerModel::RightLeg] = swing;
    angles[PillagerModel::LeftLeg] = -swing;

    // A pillager always carries its crossbow up: Minecraft's crossbow hold pose (yaw signs
    // flipped for our engine). CROSSBOW_ANIM: while loading, the arms swing into Minecraft's
    // animateCrossbowCharge pose: the right arm lowers across the chest holding the crossbow and
    // the left arm reaches forward as the string is pulled (pull = 0..1 over the 25 ticks).
    const float pitch = dying ? 0.0f : modelHeadPitch();
    const float pose = dying ? 0.0f : chargePose;
    const float pull = std::clamp(static_cast<float>(crossbowChargeTicks) / 25.0f, 0.0f, 1.0f);
    const float holdRightX = -84.3f + pitch;
    const float holdLeftX = -86.0f + pitch;
    const float chargeRightX = -55.6f;
    const float chargeLeftX = -55.6f + (-90.0f + 55.6f) * pull;
    const float chargeLeftYaw = -22.9f + (-48.7f + 22.9f) * pull;
    angles[PillagerModel::RightArm] = holdRightX + (chargeRightX - holdRightX) * pose;
    angles[PillagerModel::LeftArm] = holdLeftX + (chargeLeftX - holdLeftX) * pose;
    yawAngles[PillagerModel::RightArm] = 17.2f + (45.8f - 17.2f) * pose;
    yawAngles[PillagerModel::LeftArm] = -34.4f + (chargeLeftYaw + 34.4f) * pose;
    // The crossbow follows the right arm: pitched around the shoulders (and swung in with the
    // arm while loading), laid flat and pointed forward by the CrossbowTurn node.
    angles[PillagerModel::CrossbowAim] = pitch + PillagerModel::CrossbowTiltDegrees +
                                         (angles[PillagerModel::RightArm] - holdRightX);
    yawAngles[PillagerModel::CrossbowAim] = yawAngles[PillagerModel::RightArm] - 17.2f;
    yawAngles[PillagerModel::CrossbowTurn] = PillagerModel::CrossbowTurnDegrees;
    angles[PillagerModel::Head] = pitch;
    yawAngles[PillagerModel::Head] = dying ? 0.0f : relativeHeadYaw();

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), nullptr);
}
