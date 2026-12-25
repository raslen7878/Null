#include "entities/mobs/passive/camel/Camel.hpp"

#include "entities/mobs/passive/camel/CamelModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

// Speeds in blocks/second. movementSpeed = the panic speed; strolling is a fraction of it.
constexpr float WanderSpeed = 0.8f;
constexpr float FleeSpeed = 3.2f;
constexpr float StrollModifier = WanderSpeed / FleeSpeed;
constexpr float FleeSeconds = 4.0f;
constexpr float EyeHeight = 2.3f;
constexpr float JumpSpeed = 7.5f;
constexpr float TurnSpeed = 180.0f;

// Pose timing (Minecraft: 40 ticks to sit down, 52 ticks to stand up).
constexpr int SitDownTicks = 40;
constexpr int StandUpTicks = 52;
// How long it stays in a pose before changing (vanilla: at least 20 s). These were 4-9 s
// standing / 5-10 s sitting before; lower them if you want a livelier camel.
constexpr int StandMinTicks = 400;   // 20 s
constexpr int StandExtraTicks = 300; // + up to 15 s
constexpr int SitHoldMinTicks = 400;
constexpr int SitHoldExtraTicks = 300;

// The final sitting pose (in skin pixels, y up, +z forward): the body drops ~20 px so it rests
// on the ground and every leg folds forward (-90 degrees) and splays outward.
constexpr float BodyDrop = 19.9f;
constexpr float LegDrop = 20.6f;
constexpr float FrontLegBack = 12.0f; // front legs slide back under the body
constexpr float HindLegBack = 5.0f;
constexpr float HindLegOut = 1.0f;
constexpr float FrontLegSplay = 10.0f; // degrees
constexpr float HindLegSplay = 15.0f;
constexpr float Pi = 3.14159265f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

float smoothstep(float from, float to, float value) {
    const float t = std::clamp((value - from) / (to - from), 0.0f, 1.0f);
    return t * t * (3.0f - 2.0f * t);
}

// Sit down when the camel has been standing for a while; stand up again after a long rest.
class CamelSitGoal : public Goal {
  public:
    explicit CamelSitGoal(Camel& owner) : camel(owner) {
        setFlags(Flag::Move | Flag::Look | Flag::Jump);
    }
    bool canUse() override {
        return camel.currentPose() == Camel::Pose::Standing && camel.sitCooldown() <= 0 &&
               camel.grounded && !camel.isInWater();
    }
    bool canContinueToUse() override {
        return camel.currentPose() != Camel::Pose::Standing;
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }
    void start() override {
        camel.navigation.stop();
        camel.sitDown();
        holdTicks = SitHoldMinTicks + AiMath::randomInt(SitHoldExtraTicks + 1);
    }
    void tick() override {
        if (camel.currentPose() == Camel::Pose::Sitting && camel.poseTicks() >= holdTicks) {
            camel.standUp();
        }
    }
    void stop() override {
        camel.setSitCooldown(StandMinTicks + AiMath::randomInt(StandExtraTicks + 1));
    }

  private:
    Camel& camel;
    int holdTicks{0};
};

} // namespace

Camel::Camel(Vec3 feetPosition, bool baby) : PassiveMob(feetPosition, 1.7f, 2.9f, 32.0f) {
    if (baby)
        startAsBaby();
    movementSpeed = FleeSpeed;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    yaw = randomRange(-180.0f, 180.0f);
    sitCooldownTicks = 40 + AiMath::randomInt(81); // first sit after 2-6 s
    jumpTimer = randomRange(1.5f, 3.5f);
    sayTimer = randomRange(5.0f, 10.0f);
    registerGoals();
}

// 0 float, 1 panic, 5 sit, 6 stroll, 7 look at the player, 8 look around.
void Camel::registerGoals() {
    addPassiveGoals(StrollModifier, false);
    goalSelector.add<CamelSitGoal>(5, *this);
}

void Camel::sitDown() {
    if (pose != Pose::Standing)
        return;
    pose = Pose::SittingDown;
    poseTick = 0;
    pendingSounds.push_back(MobSound::CamelSit);
}

void Camel::standUp() {
    if (pose != Pose::Sitting)
        return;
    pose = Pose::StandingUp;
    poseTick = 0;
    pendingSounds.push_back(MobSound::CamelStand);
}

void Camel::standUpInstantly() {
    if (pose == Pose::Standing)
        return;
    pose = Pose::Standing;
    poseTick = 0;
    pendingSounds.push_back(MobSound::CamelStand);
}

void Camel::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::CamelDeath : MobSound::CamelHurt);
    if (died)
        return;
    standUpInstantly();
    sitCooldownTicks = 100 + AiMath::randomInt(81); // stays up for 5-9 s after being hurt
    startPanic(FleeSeconds);
}

void Camel::frameStart(World& world, float deltaTime) {
    (void)world;
    advanceGrowth(deltaTime);
}

void Camel::customAiStep() {
    PassiveMob::customAiStep();
    ++poseTick;
    if (pose == Pose::SittingDown && poseTick >= SitDownTicks) {
        pose = Pose::Sitting;
        poseTick = 0;
    } else if (pose == Pose::StandingUp && poseTick >= StandUpTicks) {
        pose = Pose::Standing;
        poseTick = 0;
    }
    if (pose == Pose::Standing && sitCooldownTicks > 0)
        --sitCooldownTicks;
}

// The camel hops over obstacles now and then while it walks (as it always did).
void Camel::beforePhysics(float deltaTime) {
    jumpTimer -= deltaTime;
    if (isMoving() && grounded && jumpTimer <= 0.0f) {
        velocity.y = JumpSpeed;
        grounded = false;
        jumpTimer = randomRange(2.0f, 4.0f);
    }
}

void Camel::afterPhysics(float deltaTime) {
    if (animate(deltaTime, 3.0f))
        pendingSounds.push_back(MobSound::CamelStep);
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::CamelSay);
        sayTimer = randomRange(10.0f, 22.0f);
    }
}

void Camel::draw(GLuint shaderProgram) const {
    const float scale = modelScale();
    const SkinModel* model = CamelModel::get(isBaby());
    if (model == nullptr)
        return;

    // ---- how far into the sitting cycle are we? ----
    // fold: legs folded (0..1), drop: body lowered (0..1), tilt: body tips forward (degrees),
    // headBump: the head lifts while the camel kneels.
    const float seconds = (static_cast<float>(poseTick) + aiPartial()) * Mob::AiTickSeconds;
    float fold = 0.0f;
    float drop = 0.0f;
    float tilt = 0.0f;
    float headBump = 0.0f;
    if (!dying) {
        switch (pose) {
        case Pose::Standing:
            break;
        case Pose::SittingDown: {
            const float u = std::clamp(seconds / (SitDownTicks * Mob::AiTickSeconds), 0.0f, 1.0f);
            fold = smoothstep(0.2f, 1.0f, u);
            drop = smoothstep(0.55f, 1.0f, u);
            tilt = 30.0f * smoothstep(0.0f, 0.65f, u) * (1.0f - smoothstep(0.65f, 1.0f, u));
            headBump = -27.5f * std::sin(Pi * u);
            break;
        }
        case Pose::Sitting:
            fold = 1.0f;
            drop = 1.0f;
            break;
        case Pose::StandingUp: {
            const float u = std::clamp(seconds / (StandUpTicks * Mob::AiTickSeconds), 0.0f, 1.0f);
            fold = 1.0f - smoothstep(0.35f, 0.95f, u);
            drop = 1.0f - smoothstep(0.0f, 0.6f, u);
            tilt = -17.5f * std::sin(Pi * std::clamp(u / 0.7f, 0.0f, 1.0f));
            headBump = 8.0f * std::sin(Pi * u);
            break;
        }
        }
    }
    const float standing = 1.0f - fold;

    std::array<float, CamelModel::PartCount> angles{};
    std::array<float, CamelModel::PartCount> yawAngles{};
    std::array<Vec3, CamelModel::PartCount> offsets{};

    // Walking only while upright.
    const float walkSwing = std::sin(walkPhase) * 28.0f * walkBlend * standing;
    angles[CamelModel::RightFrontLeg] = walkSwing;
    angles[CamelModel::LeftFrontLeg] = -walkSwing;
    angles[CamelModel::RightHindLeg] = -walkSwing;
    angles[CamelModel::LeftHindLeg] = walkSwing;

    // Folding legs: rotate -90 degrees (pointing forward), splay outward, slide back + down.
    angles[CamelModel::RightFrontLeg] += -90.0f * fold;
    angles[CamelModel::LeftFrontLeg] += -90.0f * fold;
    angles[CamelModel::RightHindLeg] += -90.0f * fold;
    angles[CamelModel::LeftHindLeg] += -90.0f * fold;
    yawAngles[CamelModel::RightFrontLeg] = -FrontLegSplay * fold; // the camel's right is -X
    yawAngles[CamelModel::LeftFrontLeg] = FrontLegSplay * fold;
    yawAngles[CamelModel::RightHindLeg] = -HindLegSplay * fold;
    yawAngles[CamelModel::LeftHindLeg] = HindLegSplay * fold;
    offsets[CamelModel::RightFrontLeg] = {0.0f, -LegDrop * drop, -FrontLegBack * fold};
    offsets[CamelModel::LeftFrontLeg] = {0.0f, -LegDrop * drop, -FrontLegBack * fold};
    offsets[CamelModel::RightHindLeg] = {-HindLegOut * fold, -(LegDrop - 0.1f) * drop,
                                         -HindLegBack * fold};
    offsets[CamelModel::LeftHindLeg] = {HindLegOut * fold, -(LegDrop - 0.1f) * drop,
                                        -HindLegBack * fold};

    // The body carries the hump, head and tail (the model parents them to it).
    angles[CamelModel::Body] = tilt;
    offsets[CamelModel::Body] = {0.0f, -BodyDrop * drop, 0.0f};

    // Head, neck and muzzle share a pivot: they turn together toward what the camel looks at.
    const float lookPitch = (dying ? 0.0f : modelHeadPitch()) * standing;
    const float lookYaw = (dying ? 0.0f : relativeHeadYaw()) * standing;
    const float sway = std::sin(walkPhase * 0.5f) * walkBlend * standing;
    angles[CamelModel::Neck] = sway * 3.0f + headBump + lookPitch;
    angles[CamelModel::Head] = sway * 2.0f + headBump + lookPitch;
    angles[CamelModel::Muzzle] = headBump + lookPitch;
    for (const CamelModel::Part part : {CamelModel::Neck, CamelModel::Head, CamelModel::Muzzle}) {
        yawAngles[part] = lookYaw;
    }
    angles[CamelModel::LeftEar] = sway * 3.0f;
    angles[CamelModel::RightEar] = -angles[CamelModel::LeftEar];
    angles[CamelModel::Tail] = std::sin(walkPhase * 0.6f) * walkBlend * 10.0f * standing;

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{scale, scale, scale}, Vec3{1.0f, 0.1f, 0.1f}, offsets.data());
}
