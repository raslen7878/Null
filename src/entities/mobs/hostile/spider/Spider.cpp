#include "entities/mobs/hostile/spider/Spider.hpp"

#include "Player.hpp"
#include "World.hpp"
#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/AttackGolemGoal.hpp" // GOLEM_COMBAT
#include "entities/ai/goal/target/TargetGoals.hpp"
#include "entities/mobs/hostile/spider/SpiderModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

// Speeds in blocks/second; the brain asks for a fraction of ChaseSpeed.
constexpr float ChaseSpeed = 3.2f;
constexpr float WanderSpeed = 1.0f;
constexpr float StrollModifier = WanderSpeed / ChaseSpeed;
constexpr float FollowRange = 16.0f;
constexpr float EyeHeight = 0.55f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 360.0f;
constexpr float Pi = 3.14159265f;

// Leap attack (LeapAtTargetGoal): pounce when the player is 2-4 blocks away.
constexpr float LeapUpSpeed = 6.5f;
constexpr int LeapCooldownTicks = 24; // 1.2 s between leaps

// Wall climbing (blocks per second).
constexpr float ClimbSpeed = 3.5f;

// Legs. If the legs point UP instead of down, set LegRollSign to -1.0f.
// If the front legs point backwards, set LegYawSign to -1.0f.
constexpr float LegRollSign = 1.0f;
constexpr float LegYawSign = 1.0f;
constexpr float StepsPerBlock = 3.9f;    // walk-cycle radians per block walked
constexpr float LegSwingDegrees = 23.0f; // vanilla: 0.4 rad

// Climbing pose: the body turns belly-to-wall and all eight legs grip the wall.
// If the spider's head points DOWN while climbing, set ClimbPitchSign to -1.0f.
constexpr float ClimbPitchSign = 1.0f;
constexpr float ClimbPitchDegrees = 90.0f;
constexpr float ClimbSwingDegrees = 30.0f; // wider leg swing on the wall
constexpr float ClimbExtraRoll = 10.0f;    // legs press harder against the wall
constexpr float ClimbPoseDelay = 0.3f;     // short step-ups do not tilt the body
constexpr float ClimbPoseHold = 0.2f;      // keep the pose a moment at the top

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

// If the spider is pushing against a solid block on one of its four sides, returns true
// and the yaw (degrees) that faces that wall squarely.
bool wallYawAt(const World& world, Vec3 position, float dirX, float dirZ, float& outYaw) {
    struct Side {
        int dx;
        int dz;
    };
    constexpr std::array<Side, 4> Sides{{{1, 0}, {-1, 0}, {0, 1}, {0, -1}}};
    float bestDot = 0.05f;
    bool found = false;
    for (const Side& side : Sides) {
        const float alignment =
            static_cast<float>(side.dx) * dirX + static_cast<float>(side.dz) * dirZ;
        if (alignment <= bestDot)
            continue;
        const int blockX =
            static_cast<int>(std::floor(position.x + static_cast<float>(side.dx) * 0.85f));
        const int blockZ =
            static_cast<int>(std::floor(position.z + static_cast<float>(side.dz) * 0.85f));
        // Three heights (just above the feet, middle, top): a low step counts, and the
        // wall still counts until the feet are above its top edge.
        bool solidAhead = false;
        for (const float rise : {0.02f, 0.45f, 0.85f}) {
            const int blockY = static_cast<int>(std::floor(position.y + rise));
            if (world.isSolidAtBlock(blockX, blockY, blockZ)) {
                solidAhead = true;
                break;
            }
        }
        if (solidAhead) {
            bestDot = alignment;
            outYaw =
                std::atan2(static_cast<float>(side.dx), static_cast<float>(side.dz)) * 57.29577951f;
            found = true;
        }
    }
    return found;
}

// Vanilla spider legs. Angles are for the RIGHT leg; the left leg mirrors them.
// restYaw: + sweeps the tip forward, - backward. restRoll: how far the leg tilts down.
struct LegSetup {
    SpiderModel::Part right;
    SpiderModel::Part left;
    float restYaw;
    float restRoll;
    float phase;
};

constexpr std::array<LegSetup, 4> Legs{{
    {SpiderModel::FrontRightLeg, SpiderModel::FrontLeftLeg, 45.0f, 45.0f, 1.5f * Pi},
    {SpiderModel::MidFrontRightLeg, SpiderModel::MidFrontLeftLeg, 22.5f, 33.3f, 0.5f * Pi},
    {SpiderModel::MidBackRightLeg, SpiderModel::MidBackLeftLeg, -22.5f, 33.3f, Pi},
    {SpiderModel::BackRightLeg, SpiderModel::BackLeftLeg, -45.0f, 45.0f, 0.0f},
}};

void poseLegs(float walkPhase, float amount, float climb, float* yaw, float* roll) {
    const float swingDegrees = LegSwingDegrees + (ClimbSwingDegrees - LegSwingDegrees) * climb;
    for (const LegSetup& leg : Legs) {
        const float swing = std::cos(walkPhase * 2.0f + leg.phase) * swingDegrees * amount;
        const float lift = std::abs(std::sin(walkPhase + leg.phase)) * swingDegrees * amount;
        const float legYaw = (leg.restYaw + swing) * LegYawSign;
        const float legRoll = (leg.restRoll + ClimbExtraRoll * climb - lift) * LegRollSign;
        yaw[leg.right] = legYaw;
        roll[leg.right] = legRoll;
        yaw[leg.left] = -legYaw;
        roll[leg.left] = -legRoll;
    }
}

// Vanilla SpiderTargetGoal: no new target while it is light (here: daytime).
class SpiderTargetGoal : public NearestAttackablePlayerGoal {
  public:
    explicit SpiderTargetGoal(Spider& owner)
        : NearestAttackablePlayerGoal(owner, true), spider(owner) {}
    bool canUse() override {
        if (!spider.isNighttimeActive())
            return false;
        return NearestAttackablePlayerGoal::canUse();
    }

  private:
    Spider& spider;
};

// Vanilla SpiderAttackGoal: keeps hunting even without seeing the player, but in daylight
// it gives up after a while (1 % per selector tick).
class SpiderAttackGoal : public MeleeAttackGoal {
  public:
    explicit SpiderAttackGoal(Spider& owner) : MeleeAttackGoal(owner, 1.0f, true), spider(owner) {}
    bool canContinueToUse() override {
        if (!spider.isNighttimeActive() && AiMath::randomInt(100) == 0) {
            mob.clearTarget();
            return false;
        }
        return MeleeAttackGoal::canContinueToUse();
    }

  private:
    Spider& spider;
};

} // namespace

Spider::Spider(Vec3 feetPosition, bool caveVariant)
    : Mob(feetPosition, caveVariant ? 0.7f : 1.4f, caveVariant ? 0.5f : 0.9f,
          caveVariant ? 12.0f : 16.0f),
      caveSpider(caveVariant) {
    movementSpeed = ChaseSpeed;
    followRange = FollowRange;
    eyeHeight = caveSpider ? EyeHeight * 0.7f : EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    wideBody = !caveSpider;             // 1.4 blocks wide: keep its paths off the walls
    autoJumpOnCollision = false; // it climbs instead of hopping at walls
    nighttimeActive = caveSpider; // cave spiders live in the dark: always hostile
    yaw = randomRange(-180.0f, 180.0f);
    sayTimer = randomRange(3.0f, 7.0f);
    registerGoals();
}

// The spider's brain (vanilla priorities).
void Spider::registerGoals() {
    goalSelector.add<FloatGoal>(1, *this);
    goalSelector.add<LeapAtTargetGoal>(3, *this, LeapUpSpeed, 2.0f, 4.0f, LeapCooldownTicks);
    goalSelector.add<SpiderAttackGoal>(4, *this);
    goalSelector.add<AttackGolemGoal>(4, *this, 1.0f, 2.0f); // GOLEM_COMBAT
    goalSelector.add<RandomStrollGoal>(5, *this, StrollModifier);
    goalSelector.add<LookAtPlayerGoal>(6, *this, 8.0f);
    goalSelector.add<RandomLookAroundGoal>(6, *this);

    targetSelector.add<HurtByTargetGoal>(1, *this);
    targetSelector.add<SpiderTargetGoal>(2, *this);
}

void Spider::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::SpiderDeath : MobSound::SpiderHurt);
}

// Per AI tick: does the hunt need the spider to go UP (a higher path node, or a player
// standing higher than it)?
void Spider::customAiStep() {
    Mob::customAiStep();
    const bool playerAbove = hasTarget() && targetFeet().y > position.y + 0.6f;
    wantsClimb = hasTarget() && (navigation.nextNodeIsAbove(0.5f) || playerAbove);

    // The A* path cannot go up a wall: when it ends (or there is none) and the player is
    // higher, walk straight at the player so the spider presses against the wall and climbs.
    if (playerAbove && navigation.isDone() && !leaping) {
        const Vec3 target = targetFeet();
        moveControl.setWantedPosition(target.x, position.y, target.z, 1.0f);
    }
}

// Per frame, right before physics: wall climbing and the climbing pose.
void Spider::beforePhysics(float deltaTime) {
    const bool moving = isMoving();
    const bool leapingNow = leaping;

    if (leapingNow && (std::abs(velocity.x) + std::abs(velocity.z)) > 0.1f) {
        yaw = AiMath::approachAngle(yaw, AiMath::yawTowards(velocity.x, velocity.z),
                                    TurnSpeed * deltaTime);
    }

    // Climb only when there really is a solid block in front of the spider and the hunt
    // needs height: a wide spider scraping along a wall must not start climbing it.
    float wallYaw = 0.0f;
    const bool wallAhead =
        !leapingNow && moving && wallYawAt(world(), position, moveDirX, moveDirZ, wallYaw);
    climbing = !leapingNow && moving && collidedHorizontally && wantsClimb && wallAhead;

    // Pose: belly to the wall, all legs gripping.
    if (climbing) {
        climbHold = ClimbPoseHold;
        climbTimer += deltaTime;
        if (wallAhead)
            yaw = AiMath::approachAngle(yaw, wallYaw, TurnSpeed * deltaTime);
    } else {
        climbHold = std::max(0.0f, climbHold - deltaTime);
        if (climbHold <= 0.0f || leapingNow) {
            climbHold = 0.0f;
            climbTimer = 0.0f;
        }
    }
    const bool climbPose = climbHold > 0.0f && climbTimer > ClimbPoseDelay;
    climbBlend += ((climbPose ? 1.0f : 0.0f) - climbBlend) * std::min(1.0f, 8.0f * deltaTime);

    if (climbing)
        velocity.y = std::max(velocity.y, ClimbSpeed);
}

void Spider::afterPhysics(float deltaTime) {
    // Walk animation follows the distance really walked.
    float moved = 0.0f;
    if (hasLastPosition) {
        moved = std::min(1.0f, std::hypot(position.x - lastX, position.z - lastZ));
    }
    lastX = position.x;
    lastZ = position.z;
    hasLastPosition = true;
    if (climbing)
        moved = std::max(moved, ClimbSpeed * deltaTime);
    const bool walking = deltaTime > 0.0f && moved / deltaTime > 0.15f;
    walkBlend += ((walking ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);
    if (walking)
        walkPhase += moved * StepsPerBlock * (climbing ? 0.6f : 1.0f);

    const int stepIndex = static_cast<int>(walkPhase / Pi);
    if (stepIndex != lastStepIndex) {
        lastStepIndex = stepIndex;
        if (grounded && walking)
            pendingSounds.push_back(MobSound::SpiderStep);
    }
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::SpiderSay);
        sayTimer = hasTarget() ? randomRange(3.0f, 6.0f) : randomRange(7.0f, 14.0f);
    }
}

void Spider::draw(GLuint shaderProgram) const {
    const SkinModel* model = SpiderModel::get(caveSpider);
    if (model == nullptr)
        return;

    std::array<float, SpiderModel::PartCount> pitch{};
    std::array<float, SpiderModel::PartCount> legYaw{};
    std::array<float, SpiderModel::PartCount> legRoll{};
    const float pitchBlend = dying ? 0.0f : climbBlend;
    // In the air the legs stay almost still, spread out - but not while climbing.
    const float legAmount = grounded ? 1.0f : 0.35f + 0.65f * pitchBlend;
    poseLegs(walkPhase, walkBlend * legAmount, pitchBlend, legYaw.data(), legRoll.data());

    // Head follows the LookControl (the leg poses do not touch the head entries).
    pitch[SpiderModel::Head] = dying ? 0.0f : modelHeadPitch();
    legYaw[SpiderModel::Head] = dying ? 0.0f : relativeHeadYaw();

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    // Climbing: tilt the body around its middle (thorax height, a little behind it), lift
    // it so the abdomen does not sink into the floor and push it toward the wall.
    model->draw(shaderProgram, position, yaw, pitch.data(), pitch.size(), flash, roll,
                legYaw.data(), legRoll.data(), -ClimbPitchDegrees * ClimbPitchSign * pitchBlend,
                Vec3{0.0f, 9.0f / 16.0f, -2.0f / 16.0f},
                Vec3{0.0f, 0.4f * pitchBlend, 0.15f * pitchBlend},
                caveSpider ? Vec3{0.7f, 0.7f, 0.7f} : Vec3{1.0f, 1.0f, 1.0f});
}
