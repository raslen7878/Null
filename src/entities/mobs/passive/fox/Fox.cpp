#include "entities/mobs/passive/fox/Fox.hpp"

#include "entities/ai/Vision.hpp"
#include "entities/mobs/passive/fox/FoxModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <optional>
#include <random>

namespace {

// Speeds in blocks/second. movementSpeed = the panic speed; walking and hunting are fractions.
constexpr float WanderSpeed = 1.4f;
constexpr float FleeSpeed = 5.5f;
constexpr float HuntSpeed = 4.2f; // was 3.4: a chicken flees at 3.5, so the fox must be faster
constexpr float StrollModifier = WanderSpeed / FleeSpeed;
constexpr float HuntModifier = HuntSpeed / FleeSpeed;
constexpr float FleeSeconds = 4.0f;
constexpr float PlayerFearRange = 7.0f;
constexpr int SleepAfterIdleTicks = 80; // 4 s standing still by day
constexpr float BiteReach = 0.6f;       // gap between the hitboxes
constexpr float AttackDamage = 2.0f;
constexpr int AttackCooldownTicks = 20; // 1 s
constexpr float PounceUpSpeed = 6.0f;
constexpr int PounceCooldownTicks = 40;
constexpr float EyeHeight = 0.55f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 300.0f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

bool preyIsValid(const Entity* prey) {
    return prey != nullptr && !prey->dying && !prey->dead;
}

// ---- SleepGoal: by day, after standing still for a while, sleep until night / danger ----
class SleepGoal : public Goal {
  public:
    explicit SleepGoal(Fox& owner) : fox(owner) {
        setFlags(Flag::Move | Flag::Look | Flag::Jump);
    }
    bool canUse() override {
        return !fox.isNighttime() && fox.grounded && !fox.isInWater() &&
               fox.idleTicks() >= SleepAfterIdleTicks;
    }
    bool canContinueToUse() override {
        return !fox.isNighttime() && fox.grounded;
    }
    void start() override {
        fox.navigation.stop();
        fox.setSleeping(true);
    }
    void stop() override {
        fox.setSleeping(false);
    }

  private:
    Fox& fox;
};

// ---- HuntGoal: at night, run the prey down and bite it ----
class HuntGoal : public Goal {
  public:
    explicit HuntGoal(Fox& owner) : fox(owner) {
        setFlags(Flag::Move | Flag::Look);
    }

    bool canUse() override {
        return active();
    }
    bool canContinueToUse() override {
        return active();
    }
    void start() override {
        recalcTicks = 0;
        hasPathedTarget = false;
    }
    void stop() override {
        fox.navigation.stop();
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }

    void tick() override {
        Entity* prey = fox.currentPrey();
        if (!preyIsValid(prey))
            return;
        fox.lookControl.setLookAt(prey->position.x, prey->position.y + prey->height * 0.5f,
                                  prey->position.z, 30.0f, 30.0f);

        recalcTicks = std::max(recalcTicks - 1, 0);
        if (recalcTicks <= 0 &&
            (!hasPathedTarget || AiMath::distanceSqr(prey->position, pathedTarget) >= 1.0f ||
             AiMath::randomFloat() < 0.05f)) {
            pathedTarget = prey->position;
            hasPathedTarget = true;
            recalcTicks = 4 + AiMath::randomInt(7);
            if (!fox.navigation.moveTo(prey->position, 1, HuntModifier))
                recalcTicks += 15;
        }
        // No path (or it ended early) but the prey is close: run straight at it.
        const float dx = prey->position.x - fox.position.x;
        const float dz = prey->position.z - fox.position.z;
        const float distanceSqr = dx * dx + dz * dz;
        if (fox.navigation.isDone() && distanceSqr > 0.81f && distanceSqr < 16.0f) {
            fox.moveControl.setWantedPosition(prey->position.x, fox.position.y, prey->position.z,
                                              HuntModifier);
        }

        cooldown = std::max(cooldown - 1, 0);
        if (cooldown <= 0 && withinBiteRange(*prey)) {
            const float distance = std::sqrt(distanceSqr);
            const float nx = distance > 0.001f ? dx / distance : 0.0f;
            const float nz = distance > 0.001f ? dz / distance : 1.0f;
            prey->hurt(AttackDamage, Vec3{nx * 3.0f, 4.0f, nz * 3.0f});
            cooldown = AttackCooldownTicks;
            fox.pendingSounds.push_back(MobSound::FoxBite);
        }
    }

  private:
    Fox& fox;
    Vec3 pathedTarget{0.0f, 0.0f, 0.0f};
    bool hasPathedTarget{false};
    int recalcTicks{0};
    int cooldown{0};

    bool active() const {
        return fox.isNighttime() && !fox.isBaby() && !fox.isSleeping() &&
               preyIsValid(fox.currentPrey());
    }

    // The hitboxes are at most BiteReach apart horizontally and overlap vertically.
    bool withinBiteRange(const Entity& prey) const {
        const float gapX = std::max(0.0f, std::abs(prey.position.x - fox.position.x) -
                                              (prey.width + fox.width) * 0.5f);
        const float gapZ = std::max(0.0f, std::abs(prey.position.z - fox.position.z) -
                                              (prey.width + fox.width) * 0.5f);
        const bool verticalOverlap = fox.position.y < prey.position.y + prey.height + 0.3f &&
                                     fox.position.y + fox.height > prey.position.y - 0.3f;
        return gapX <= BiteReach && gapZ <= BiteReach && verticalOverlap;
    }
};

// ---- PounceGoal: leap at the prey from 2-4 blocks (the speed makes the leap land on it) ----
class PounceGoal : public Goal {
  public:
    explicit PounceGoal(Fox& owner) : fox(owner) {
        setFlags(Flag::Move | Flag::Jump);
    }

    bool canUse() override {
        Entity* prey = fox.currentPrey();
        if (!fox.isNighttime() || fox.isBaby() || fox.isSleeping() || !fox.grounded ||
            !preyIsValid(prey) || fox.aiTime() < nextAllowedTick) {
            return false;
        }
        const float distanceSqr = AiMath::distanceSqr(fox.position, prey->position);
        if (distanceSqr < 4.0f || distanceSqr > 16.0f)
            return false;
        if (std::abs(prey->position.y - fox.position.y) >= 1.2f)
            return false;
        if (!Vision::canSee(
                fox.world(), fox.eyePosition(),
                Vec3{prey->position.x, prey->position.y + prey->height * 0.5f, prey->position.z})) {
            return false;
        }
        return AiMath::randomInt(reducedTickDelay(5)) == 0;
    }
    bool canContinueToUse() override {
        return !fox.grounded;
    }

    void start() override {
        Entity* prey = fox.currentPrey();
        if (preyIsValid(prey)) {
            const float dx = prey->position.x - fox.position.x;
            const float dz = prey->position.z - fox.position.z;
            const float distance = std::sqrt(dx * dx + dz * dz);
            if (distance > 1.0e-4f) {
                constexpr float Gravity = 24.0f;
                const float flightTime = 2.0f * PounceUpSpeed / Gravity;
                const float speed = std::clamp((distance - 0.4f) / flightTime, 3.0f, 7.5f);
                fox.velocity.x = dx / distance * speed;
                fox.velocity.z = dz / distance * speed;
            }
        }
        fox.velocity.y = PounceUpSpeed;
        fox.grounded = false;
        fox.leaping = true;
        nextAllowedTick = fox.aiTime() + PounceCooldownTicks;
    }
    void stop() override {
        fox.leaping = false;
    }

  private:
    Fox& fox;
    long nextAllowedTick{0};
};

} // namespace

Fox::Fox(Vec3 feetPosition, bool baby, FoxModel::Variant skinVariant)
    : PassiveMob(feetPosition, 0.6f, 0.7f, 10.0f), variant(skinVariant) {
    if (baby)
        startAsBaby();
    movementSpeed = FleeSpeed;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    sayTimer = randomRange(5.0f, 15.0f);
    sleepSoundTimer = randomRange(6.0f, 15.0f);
    yaw = randomRange(-180.0f, 180.0f);
    registerGoals();
}

// The fox's brain: 0 float, 1 panic, 2 sleep (day), 3 pounce, 4 hunt (night), 6 stroll,
// 7 look at the player, 8 look around.
void Fox::registerGoals() {
    addPassiveGoals(StrollModifier, false);
    goalSelector.add<SleepGoal>(2, *this);
    goalSelector.add<PounceGoal>(3, *this);
    goalSelector.add<HuntGoal>(4, *this);
}

void Fox::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::FoxDeath : MobSound::FoxHurt);
    sleeping = false;
    idleCount = 0;
    if (died)
        return; // a fox drops nothing
    startPanic(FleeSeconds);
}

void Fox::frameStart(World& world, float deltaTime) {
    (void)world;
    advanceGrowth(deltaTime);
}

// Per AI tick: count the time standing still (-> sleep by day) and be skittish: when the
// player comes within 7 blocks the fox runs away from him (this also wakes it up).
void Fox::customAiStep() {
    PassiveMob::customAiStep();
    idleCount = isMoving() ? 0 : idleCount + 1;

    const Vec3 player = playerFeet();
    const float dx = position.x - player.x;
    const float dz = position.z - player.z;
    if (panicGoal != nullptr && !panicGoal->isPanicking() &&
        dx * dx + dz * dz < PlayerFearRange * PlayerFearRange) {
        const Vec3 away = normalize(Vec3{dx, 0.0f, dz});
        panicGoal->trigger(away.x, away.z, static_cast<int>(FleeSeconds * 20.0f));
        sleeping = false;
    }
}

void Fox::whileDying(float deltaTime) {
    (void)deltaTime;
    prey = nullptr;
}

void Fox::afterPhysics(float deltaTime) {
    animate(deltaTime, 3.5f);
    sleepBlend += ((sleeping ? 1.0f : 0.0f) - sleepBlend) * std::min(1.0f, 6.0f * deltaTime);

    if (sleeping) {
        sleepSoundTimer -= deltaTime;
        if (sleepSoundTimer <= 0.0f) {
            pendingSounds.push_back(MobSound::FoxSleep);
            sleepSoundTimer = randomRange(10.0f, 25.0f);
        }
    } else {
        sayTimer -= deltaTime;
        if (sayTimer <= 0.0f) {
            pendingSounds.push_back(MobSound::FoxSay);
            sayTimer = randomRange(10.0f, 25.0f);
        }
    }
    prey = nullptr; // the pointer was only valid for this frame
}

void Fox::draw(GLuint shaderProgram) const {
    const bool sleepSkin = sleepBlend > 0.5f;
    const SkinModel* babyModel = isBaby() ? FoxModel::getBaby(variant, sleepSkin) : nullptr;
    const SkinModel* model = babyModel != nullptr ? babyModel : FoxModel::get(variant, sleepSkin);
    if (model == nullptr)
        return;

    std::array<float, FoxModel::PartCount> angles{};
    std::array<float, FoxModel::PartCount> yawAngles{};
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 40.0f * blend;
    angles[FoxModel::RightFrontLeg] = swing;
    angles[FoxModel::LeftHindLeg] = swing;
    angles[FoxModel::LeftFrontLeg] = -swing;
    angles[FoxModel::RightHindLeg] = -swing;
    // Sleeping: the head tilts down. Awake: it follows what the fox looks at. The ears and
    // the nose share the head's pivot, so they turn with it.
    const float lookPitch = dying ? 0.0f : modelHeadPitch();
    const float lookYaw = dying ? 0.0f : relativeHeadYaw();
    const float headTilt = 20.0f * sleepBlend + (1.0f - sleepBlend) * lookPitch;
    const float headYaw = (1.0f - sleepBlend) * lookYaw;
    for (const FoxModel::Part part :
         {FoxModel::Head, FoxModel::EarA, FoxModel::EarB, FoxModel::Nose}) {
        angles[part] = headTilt;
        yawAngles[part] = headYaw;
    }

    float scale = modelScale();
    float lowering = 0.18f;
    if (babyModel != nullptr) {
        // The baby model is already baby-sized. modelScale() runs 0.5 -> 1.0 while
        // growing, which maps to 1.0x -> 1.2x here (about the adult's size).
        angles[FoxModel::Tail] = std::sin(walkPhase) * 6.0f * blend;
        scale = 1.0f + (modelScale() - 0.5f) * 0.4f;
        lowering = 0.07f;
    } else {
        angles[FoxModel::Body] = 90.0f;
        angles[FoxModel::Tail] = 87.0f + std::sin(walkPhase) * 5.0f * blend;
    }

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{0.0f, -lowering * sleepBlend * scale, 0.0f}, Vec3{scale, scale, scale});
}
