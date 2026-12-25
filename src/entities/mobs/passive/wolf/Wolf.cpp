#include "entities/mobs/passive/wolf/Wolf.hpp"

#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/target/TargetGoals.hpp"
#include "entities/mobs/passive/wolf/WolfModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {
constexpr float Pi = 3.14159265f;

// Speeds in blocks/second. The brain asks for a fraction of ChaseSpeed:
// hunting = 1.0, strolling = WanderSpeed / ChaseSpeed.
constexpr float ChaseSpeed = 4.4f;
constexpr float WanderSpeed = 1.45f;
constexpr float StrollModifier = WanderSpeed / ChaseSpeed;
constexpr float FollowRange = 16.0f;
constexpr float EyeHeight = 0.68f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 280.0f; // degrees per second (as before)
constexpr float LeapUpSpeed = 6.0f;
constexpr int LeapCooldownTicks = 20;
// Anger lasts 20-39 seconds (AI ticks), like vanilla persistent anger.
constexpr int AngerMinTicks = 400;
constexpr int AngerMaxTicks = 780;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}
} // namespace

// WOLF_TAME: the goals of a tamed wolf.
namespace {

// Sitting: it stays where it is (vanilla: not in water).
class WolfSitGoal : public Goal {
  public:
    explicit WolfSitGoal(Wolf& owner) : wolf(owner) {
        setFlags(Flag::Move | Flag::Jump);
    }
    bool canUse() override {
        return wolf.isTamed() && wolf.isSitting() && !wolf.dying;
    }
    void start() override {
        wolf.navigation.stop();
    }
    void tick() override {
        wolf.navigation.stop();
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }

  private:
    Wolf& wolf;
};

// Standing tamed wolf: walks to the player when he is 10 blocks away, stops at 2, and appears next
// to him when he is 14 or more blocks away.
class WolfFollowOwnerGoal : public Goal {
  public:
    explicit WolfFollowOwnerGoal(Wolf& owner) : wolf(owner) {
        setFlags(Flag::Move | Flag::Look);
    }
    bool canUse() override {
        return wolf.isTamed() && !wolf.isSitting() && !wolf.dying && !wolf.hasTarget() &&
               AiMath::distanceSqr(wolf.position, wolf.playerFeet()) >
                   StartDistance * StartDistance;
    }
    bool canContinueToUse() override {
        return wolf.isTamed() && !wolf.isSitting() && !wolf.dying &&
               AiMath::distanceSqr(wolf.position, wolf.playerFeet()) > StopDistance * StopDistance;
    }
    void start() override {
        recalc = 0;
    }
    void stop() override {
        wolf.navigation.stop();
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }
    void tick() override {
        const Vec3 player = wolf.playerFeet();
        wolf.lookControl.setLookAt(player.x, player.y + 1.0f, player.z, 10.0f, 30.0f);
        if (--recalc > 0)
            return;
        recalc = 10;
        if (AiMath::distanceSqr(wolf.position, player) >= TeleportDistance * TeleportDistance) {
            wolf.position = player; // the player's own spot is always free to stand on
            wolf.velocity = Vec3{0.0f, 0.0f, 0.0f};
            wolf.navigation.stop();
            return;
        }
        wolf.navigation.moveTo(player, 2, 1.0f);
    }

  private:
    static constexpr float StartDistance = 10.0f;
    static constexpr float StopDistance = 2.0f;
    static constexpr float TeleportDistance = 14.0f;
    Wolf& wolf;
    int recalc{0};
};

// In love: walks to its partner (Breeding fills hasMate / matePosition and turns the wolf towards
// it).
class WolfMateGoal : public Goal {
  public:
    explicit WolfMateGoal(Wolf& owner) : wolf(owner) {
        setFlags(Flag::Move | Flag::Look);
    }
    bool canUse() override {
        return wolf.isTamed() && !wolf.isSitting() && wolf.hasMate && wolf.loveTimer > 0.0f &&
               !wolf.dying;
    }
    void stop() override {
        wolf.navigation.stop();
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }
    void tick() override {
        if (--recalc > 0)
            return;
        recalc = 6;
        if (AiMath::distanceSqr(wolf.position, wolf.matePosition) > 1.2f * 1.2f) {
            wolf.navigation.moveTo(wolf.matePosition, 1, 1.0f);
        } else {
            wolf.navigation.stop();
        }
    }

  private:
    Wolf& wolf;
    int recalc{0};
};

// WOLF_DEFEND: a standing tamed wolf attacks the hostile mobs that are hunting the player
// (zombie, spider, skeleton; never a creeper). It runs to them and bites for 4 damage.
class WolfDefendOwnerGoal : public Goal {
  public:
    explicit WolfDefendOwnerGoal(Wolf& owner) : wolf(owner) {
        setFlags(Flag::Move | Flag::Look);
    }
    bool canUse() override {
        if (!wolf.isTamed() || wolf.isSitting() || wolf.isBaby() || wolf.dying)
            return false;
        if (--searchDelay > 0)
            return false;
        searchDelay = 5;
        current = findThreat();
        return current != nullptr;
    }
    bool canContinueToUse() override {
        if (!wolf.isTamed() || wolf.isSitting() || wolf.dying)
            return false;
        if (!stillValid(current))
            return false;
        if (!current->hasTarget())
            return false;
        return AiMath::distanceSqr(current->position, wolf.playerFeet()) <= 16.0f * 16.0f;
    }
    void start() override {
        recalc = 0;
        cooldown = 0;
    }
    void stop() override {
        current = nullptr;
        wolf.navigation.stop();
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }
    void tick() override {
        if (current == nullptr)
            return;
        wolf.lookControl.setLookAt(current->position.x, current->position.y + 0.6f,
                                   current->position.z, 30.0f, 30.0f);
        if (cooldown > 0)
            --cooldown;
        const float dx = current->position.x - wolf.position.x;
        const float dz = current->position.z - wolf.position.z;
        const float reach = (wolf.width + current->width) * 0.5f + 0.9f;
        const bool close = dx * dx + dz * dz <= reach * reach &&
                           std::abs(current->position.y - wolf.position.y) < 1.6f;
        if (close) {
            wolf.navigation.stop();
            if (cooldown <= 0) {
                cooldown = 20;
                const float length = std::sqrt(dx * dx + dz * dz);
                const float nx = length > 0.001f ? dx / length : 0.0f;
                const float nz = length > 0.001f ? dz / length : 0.0f;
                current->hurt(4.0f, Vec3{nx * 3.0f, 2.0f, nz * 3.0f});
            }
            return;
        }
        if (--recalc > 0)
            return;
        recalc = 5;
        wolf.navigation.moveTo(current->position, 1, 1.0f);
    }

  private:
    static bool isDefendTarget(const Mob* mob) {
        const MobType type = mob->mobType();
        return type == MobType::Zombie || type == MobType::Spider || type == MobType::Skeleton;
    }
    // The pointer may belong to a mob that was removed: only trust it while it is registered.
    static bool stillValid(const Mob* mob) {
        if (mob == nullptr)
            return false;
        for (const Mob* other : Mob::registry()) {
            if (other == mob)
                return !mob->dying && !mob->dead;
        }
        return false;
    }
    Mob* findThreat() const {
        Mob* best = nullptr;
        float bestDistance = 20.0f * 20.0f;
        for (Mob* mob : Mob::registry()) {
            if (mob == &wolf || mob->dying || mob->dead || !mob->hasTarget() ||
                !isDefendTarget(mob)) {
                continue;
            }
            if (AiMath::distanceSqr(mob->position, wolf.playerFeet()) > 14.0f * 14.0f)
                continue;
            if (std::abs(mob->position.y - wolf.position.y) > 8.0f)
                continue;
            const float distance = AiMath::distanceSqr(mob->position, wolf.position);
            if (distance < bestDistance) {
                bestDistance = distance;
                best = mob;
            }
        }
        return best;
    }

    Wolf& wolf;
    Mob* current{nullptr};
    int searchDelay{0};
    int recalc{0};
    int cooldown{0};
};

} // namespace

bool Wolf::isFood(CraftItem item) {
    switch (item) {
    case CraftItem::RawBeef:
    case CraftItem::CookedBeef:
    case CraftItem::RawMutton:
    case CraftItem::CookedMutton:
    case CraftItem::RawPorkchop:
    case CraftItem::CookedPorkchop:
    case CraftItem::RawChicken:
    case CraftItem::CookedChicken:
    case CraftItem::RawRabbit:
    case CraftItem::CookedRabbit:
    case CraftItem::RawCod:
    case CraftItem::CookedCod:
    case CraftItem::RawSalmon:
    case CraftItem::CookedSalmon:
    case CraftItem::RottenFlesh:
        return true;
    default:
        return false;
    }
}

Wolf::Wolf(Vec3 feetPosition, bool baby, WolfModel::Variant wolfVariant)
    : Mob(feetPosition, 0.7f, 0.85f, 8.0f) {
    variant = wolfVariant;
    if (baby)
        startAsBaby();
    movementSpeed = ChaseSpeed;
    followRange = FollowRange;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    yaw = randomRange(-180.0f, 180.0f);
    soundTimer = randomRange(5.0f, 13.0f);
    registerGoals();
}

// The wolf's brain (vanilla priorities, minus taming/begging/breeding which do not exist here).
// Pups only wander and look around: they never hunt.
void Wolf::registerGoals() {
    goalSelector.add<FloatGoal>(1, *this);
    goalSelector.add<WolfSitGoal>(2, *this); // WOLF_TAME
    if (!isBaby()) {
        goalSelector.add<LeapAtTargetGoal>(4, *this, LeapUpSpeed, 2.0f, 4.0f, LeapCooldownTicks);
        goalSelector.add<MeleeAttackGoal>(5, *this, 1.0f, true);
    }
    goalSelector.add<WolfDefendOwnerGoal>(3, *this); // WOLF_DEFEND
    goalSelector.add<WolfFollowOwnerGoal>(6, *this); // WOLF_TAME
    goalSelector.add<WolfMateGoal>(7, *this);        // WOLF_TAME
    goalSelector.add<RandomStrollGoal>(8, *this, StrollModifier);
    goalSelector.add<LookAtPlayerGoal>(10, *this, 8.0f);
    goalSelector.add<RandomLookAroundGoal>(10, *this);

    // Hit by the player -> hunt him and call the wolves nearby.
    if (!isBaby())
        targetSelector.add<HurtByTargetGoal>(3, *this)->setAlertOthers();
}

void Wolf::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::WolfDeath : MobSound::WolfHurt);
    if (!died && tamed)
        sitting = false; // WOLF_TAME: hurt, it stands up
}

void Wolf::frameStart(World& world, float deltaTime) {
    (void)world;
    advanceGrowth(deltaTime);
}

// Per AI tick: the anger timer. It starts when the wolf gets the player as target (hit, or
// alerted by the pack) and calms the wolf down after 20-39 seconds.
void Wolf::customAiStep() {
    Mob::customAiStep();
    if (isBaby() || tamed) { // pups never fight; WOLF_TAME: a tamed wolf never hunts the player
        clearTarget();
        angerTicks = 0;
        return;
    }
    if (!hasTarget()) {
        angerTicks = 0;
        return;
    }
    if (angerTicks <= 0) {
        angerTicks = AngerMinTicks + AiMath::randomInt(AngerMaxTicks - AngerMinTicks + 1);
        pendingSounds.push_back(MobSound::WolfGrowl); // WOLF_VOICES: it just turned angry
    } else if (--angerTicks <= 0) {
        clearTarget();
    }
}

void Wolf::afterPhysics(float deltaTime) {
    const bool moving = isMoving();
    { // WOLF_BEG_SHAKE
        const bool interested = !isBaby() && !dying && !hasTarget() &&
                                AiMath::distanceSqr(playerFeet(), position) < 8.0f * 8.0f &&
                                (tamed ? playerHoldsTreat : playerHoldsBone);
        beggingBlend +=
            ((interested ? 1.0f : 0.0f) - beggingBlend) * std::min(1.0f, 8.0f * deltaTime);
        if (isInWater()) {
            wet = true;
            shakeTime = -1.0f;
        } else if (wet && shakeTime < 0.0f && grounded && !moving && !dying) {
            shakeTime = 0.0f;
            pendingSounds.push_back(MobSound::WolfShake); // WOLF_SHAKE_SOUND
        }
        if (shakeTime >= 0.0f) {
            shakeTime += deltaTime;
            if (shakeTime >= 2.0f) {
                wet = false;
                shakeTime = -1.0f;
            }
        }
    }
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);
    walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 4.0f;
    const int step = static_cast<int>(walkPhase / Pi);
    if (step != lastStepIndex) {
        lastStepIndex = step;
        if (grounded && moving)
            pendingSounds.push_back(MobSound::WolfStep);
    }
    soundTimer -= deltaTime;
    if (soundTimer <= 0.0f) {
        // WOLF_VOICES: vanilla: angry = growl; else 1 in 3 pant (a hurt tamed wolf whines); else
        // bark
        if (isAngry() && !tamed) {
            pendingSounds.push_back(MobSound::WolfGrowl);
        } else if (AiMath::randomInt(3) == 0) {
            pendingSounds.push_back(tamed && health < TamedHealth * 0.5f ? MobSound::WolfWhine
                                                                         : MobSound::WolfPant);
        } else {
            pendingSounds.push_back(MobSound::WolfSay);
        }
        soundTimer = isAngry() && !tamed ? randomRange(2.5f, 6.0f) : randomRange(8.0f, 20.0f);
    }
}

void Wolf::draw(GLuint shaderProgram) const {
    // الجرو = جسم بنصف الحجم + رأس بحجم كامل (BABY_TRANSFORMER في ماين كرافت)
    const SkinModel* babyHead =
        isBaby() ? WolfModel::babyHead(variant, tamed, collar) : nullptr; // WOLF_COLLAR_DYE
                                                                          // WOLF_TAME
    const bool baby = babyHead != nullptr;
    // WOLF_TAME: tame skin with the collar, and the sitting model
    const SkinModel* model =
        WolfModel::get(baby, variant, isAngry() && !tamed, tamed, tamed && sitting,
                       collar); // WOLF_COLLAR_DYE
    if (model == nullptr)
        return;
    std::array<float, WolfModel::PartCount> angles{};
    const float swing = std::sin(walkPhase) * 35.0f * (dying ? 0.0f : walkBlend);
    angles[WolfModel::RightFrontLeg] = swing;
    angles[WolfModel::LeftHindLeg] = swing;
    angles[WolfModel::LeftFrontLeg] = -swing;
    angles[WolfModel::RightHindLeg] = -swing;
    angles[WolfModel::Body] = 90.0f; // الجسم والفراء مخزّنان واقفين
    angles[WolfModel::Mane] = 90.0f;
    angles[WolfModel::Tail] = 36.0f + std::sin(walkPhase * 0.5f) * 16.0f * walkBlend;
    if (tamed) { // WOLF_TAME: the tail goes up with the health (vanilla: (0.55 - 0.02 * missing) *
                 // pi)
        angles[WolfModel::Tail] =
            (0.55f - (TamedHealth - std::clamp(health, 0.0f, TamedHealth)) * 0.02f) * 180.0f +
            std::sin(walkPhase * 0.5f) * 16.0f * walkBlend;
    }
    if (tamed && sitting) { // vanilla sitting pose (the sitting model has the matching pivots)
        angles[WolfModel::Body] = 45.0f;
        angles[WolfModel::Mane] = 72.0f;
        angles[WolfModel::RightHindLeg] = 270.0f;
        angles[WolfModel::LeftHindLeg] = 270.0f;
        angles[WolfModel::RightFrontLeg] = 333.0f;
        angles[WolfModel::LeftFrontLeg] = 333.0f;
    }

    const float* partYaw = nullptr;
    // The head is four parts sharing one pivot (head, nose, ears): turn them together.
    std::array<float, WolfModel::PartCount> headYawAngles{};
    if (!baby) {
        const float headPitchAngle = dying ? 0.0f : modelHeadPitch();
        const float headYawAngle = dying ? 0.0f : relativeHeadYaw();
        for (const WolfModel::Part part :
             {WolfModel::Head, WolfModel::Nose, WolfModel::RightEar, WolfModel::LeftEar}) {
            angles[part] = headPitchAngle;
            headYawAngles[part] = headYawAngle;
        }
        partYaw = headYawAngles.data();
    }

    // WOLF_BEG_SHAKE: per-part roll: the body shakes after the water, the head tilts when begging
    // (vanilla formulas)
    std::array<float, WolfModel::PartCount> rolls{};
    if (shakeTime >= 0.0f) {
        const auto shakeAngle = [this](float offset) {
            const float f = std::clamp((shakeTime + offset) / 1.8f, 0.0f, 1.0f);
            return std::sin(f * Pi) * std::sin(f * Pi * 11.0f) * 27.0f;
        };
        rolls[WolfModel::Mane] = shakeAngle(-0.08f);
        rolls[WolfModel::Body] = shakeAngle(-0.16f);
    }
    if (!baby && beggingBlend > 0.001f) {
        for (const WolfModel::Part part :
             {WolfModel::Head, WolfModel::Nose, WolfModel::RightEar, WolfModel::LeftEar}) {
            rolls[part] = beggingBlend * 27.0f;
        }
    }
    const float progress = deathProgress();
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    const float scale = baby ? 1.0f : modelScale(); // الجرو لا يُصغَّر مرة ثانية
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const std::size_t count =
        baby ? static_cast<std::size_t>(WolfModel::BodyPartCount) : angles.size();
    model->draw(shaderProgram, position, yaw, angles.data(), count, flash, roll, partYaw,
                rolls.data(), 0.0f, {}, {}, {scale, scale, scale});
    if (baby) {
        babyHead->draw(shaderProgram, position, yaw, nullptr, 0, flash, roll, nullptr, nullptr,
                       0.0f, {}, {}, {scale, scale, scale});
    }
}
