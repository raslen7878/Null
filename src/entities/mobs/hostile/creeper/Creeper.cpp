#include "entities/mobs/hostile/creeper/Creeper.hpp"

#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/target/TargetGoals.hpp"
#include "entities/mobs/hostile/creeper/CreeperModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float ChaseSpeed = 3.6f;
constexpr float WanderSpeed = 1.2f;
constexpr float StrollModifier = WanderSpeed / ChaseSpeed;
constexpr float FollowRange = 16.0f;
constexpr float EyeHeight = 1.45f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 360.0f; // degrees per second

constexpr int MaxSwell = 30;              // AI ticks: 1.5 s from the first hiss to the blast
constexpr float IgniteDistanceSqr = 9.0f; // the fuse starts this close (3 blocks)
constexpr float KeepDistanceSqr = 49.0f;  // farther than 7 blocks the fuse goes back down

constexpr float StepsPerBlock = 4.5f; // walk-cycle radians per block walked
constexpr float LegSwingDegrees = 55.0f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

// Vanilla SwellGoal: light the fuse while the target is close and visible, stand still.
class SwellGoal : public Goal {
  public:
    explicit SwellGoal(Creeper& owner) : creeper(owner) {
        setFlags(Flag::Move);
    }

    bool canUse() override {
        return creeper.swellDirection() > 0 ||
               (creeper.hasTarget() &&
                AiMath::distanceSqr(creeper.position, creeper.targetFeet()) < IgniteDistanceSqr);
    }
    void start() override {
        creeper.navigation.stop();
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }
    void tick() override {
        if (!creeper.hasTarget() ||
            AiMath::distanceSqr(creeper.position, creeper.targetFeet()) > KeepDistanceSqr ||
            !creeper.hasLineOfSightToPlayer()) {
            creeper.setSwellDirection(-1);
            return;
        }
        creeper.setSwellDirection(1);
    }

  private:
    Creeper& creeper;
};

} // namespace

Creeper::Creeper(Vec3 feetPosition) : Mob(feetPosition, 0.6f, 1.7f, 20.0f) {
    movementSpeed = ChaseSpeed;
    followRange = FollowRange;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    yaw = randomRange(-180.0f, 180.0f);
    registerGoals();
}

// The creeper's brain (vanilla priorities).
void Creeper::registerGoals() {
    goalSelector.add<FloatGoal>(1, *this);
    goalSelector.add<SwellGoal>(2, *this);
    goalSelector.add<MeleeAttackGoal>(4, *this, 1.0f, false); // only used to walk up to you
    goalSelector.add<RandomStrollGoal>(5, *this, StrollModifier);
    goalSelector.add<LookAtPlayerGoal>(6, *this, 8.0f);
    goalSelector.add<RandomLookAroundGoal>(6, *this);

    targetSelector.add<NearestAttackablePlayerGoal>(1, *this, true);
    targetSelector.add<HurtByTargetGoal>(2, *this);
}

void Creeper::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::CreeperDeath : MobSound::CreeperHurt);
}

bool Creeper::takeExplosion() {
    if (!exploded || explosionTaken || dying || dead)
        return false;
    explosionTaken = true;
    return true;
}

// Vanilla Creeper.tick(): runs every AI tick (20 Hz).
void Creeper::customAiStep() {
    Mob::customAiStep();
    if (swellDir > 0 && swell == 0)
        pendingSounds.push_back(MobSound::CreeperFuse);
    swell += swellDir;
    if (swell < 0)
        swell = 0;
    if (swell >= MaxSwell) {
        swell = MaxSwell;
        exploded = true;
    }
}

void Creeper::whileDying(float deltaTime) {
    (void)deltaTime;
    swell = 0;
    swellDir = -1;
}

// CREEPER_FEAR: runs away from an ocelot, unless the fuse is burning (vanilla: the swell
// goal has priority over the avoid goal).
void Creeper::beforePhysics(float deltaTime) {
    if (!afraid || dying || dead || exploded || swellDir > 0)
        return;
    float dx = position.x - fearFrom.x;
    float dz = position.z - fearFrom.z;
    float length = std::sqrt(dx * dx + dz * dz);
    if (length < 0.01f) {
        dx = 1.0f;
        dz = 0.0f;
        length = 1.0f;
    }
    dx /= length;
    dz /= length;
    const float speed = length < 3.0f ? ChaseSpeed * 1.2f : ChaseSpeed; // sprints when it is close
    velocity.x = dx * speed;
    velocity.z = dz * speed;
    if (grounded && collidedHorizontally)
        velocity.y = JumpSpeed;
    float difference = std::atan2(dx, dz) * 57.29577951f - yaw;
    while (difference > 180.0f)
        difference -= 360.0f;
    while (difference < -180.0f)
        difference += 360.0f;
    const float maxTurn = TurnSpeed * deltaTime;
    yaw += std::clamp(difference, -maxTurn, maxTurn);
}

void Creeper::afterPhysics(float deltaTime) {
    // Walk animation follows the distance really walked.
    float moved = 0.0f;
    if (hasLastPosition) {
        moved = std::min(1.0f, std::hypot(position.x - lastX, position.z - lastZ));
    }
    lastX = position.x;
    lastZ = position.z;
    hasLastPosition = true;
    const bool walking = deltaTime > 0.0f && moved / deltaTime > 0.15f;
    walkBlend += ((walking ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);
    if (walking)
        walkPhase += moved * StepsPerBlock;
}

void Creeper::draw(GLuint shaderProgram) const {
    const SkinModel* model = CreeperModel::get();
    if (model == nullptr)
        return;

    // Diagonal legs move together.
    std::array<float, CreeperModel::PartCount> angles{};
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::cos(walkPhase) * LegSwingDegrees * blend;
    angles[CreeperModel::BackRightLeg] = swing;
    angles[CreeperModel::FrontLeftLeg] = swing;
    angles[CreeperModel::FrontRightLeg] = -swing;
    angles[CreeperModel::BackLeftLeg] = -swing;

    const float* partYaw = nullptr;
    std::array<float, CreeperModel::PartCount> headYawAngles{};
    angles[CreeperModel::Head] = dying ? 0.0f : modelHeadPitch();
    headYawAngles[CreeperModel::Head] = dying ? 0.0f : relativeHeadYaw();
    partYaw = headYawAngles.data();

    // Swelling like vanilla: wider and a little taller, wobbling, flashing white.
    // (the fuse counter is smoothed with the time into the current AI tick)
    const float fuseTime =
        dying
            ? 0.0f
            : std::clamp((static_cast<float>(swell) + static_cast<float>(swellDir) * aiPartial()) *
                             Mob::AiTickSeconds,
                         0.0f, FuseDuration);
    const float f = dying ? 0.0f : std::min(1.0f, fuseTime / (FuseDuration - 0.1f));
    const float wobble = 1.0f + std::sin(f * 100.0f) * f * 0.01f;
    const float growth = f * f * f * f;
    const float widthScale = (1.0f + growth * 0.4f) * wobble;
    const float heightScale = (1.0f + growth * 0.1f) / wobble;
    const bool whiteFlash = f > 0.0f && static_cast<int>(f * 10.0f) % 2 == 1;

    // Death: fall over sideways quickly, then lie still until removal.
    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float redFlash =
        dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;

    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(),
                whiteFlash ? 1.0f : redFlash, roll, partYaw, nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{widthScale, heightScale, widthScale},
                whiteFlash ? Vec3{1.0f, 1.0f, 1.0f} : Vec3{1.0f, 0.1f, 0.1f});
}
