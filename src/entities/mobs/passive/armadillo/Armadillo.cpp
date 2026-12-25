#include "entities/mobs/passive/armadillo/Armadillo.hpp"

#include "entities/ai/goal/CommonGoals.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float Width = 0.75f;
constexpr float Height = 0.7f;
// Vanilla armadillo has 12 HP. Rabbit passes 6.0f for 3 HP in vanilla, so if
// the engine counts double, change this to 24.0f (compare with Pig.cpp).
constexpr float MaxHealth = 12.0f;
constexpr float WanderSpeed = 1.0f;
constexpr float TurnSpeed = 180.0f;
constexpr float EyeHeight = 0.5f;
constexpr float TailTilt = 29.0f;  // flip the sign if the tail points down
constexpr float HeadTilt = -22.5f; // the head hangs down, a negative pitch pushes the snout forward

// Roll-up behaviour
constexpr float MovingScareDistance = 5.0f; // a moving player this close scares it
constexpr float CloseScareDistance = 2.5f;  // anyone this close scares it
constexpr float CalmDistance = 7.0f;        // stays rolled while the player is this close
constexpr float PlayerMovingSpeed = 0.8f;   // blocks per second
constexpr float MinimumRollSeconds = 3.0f;
constexpr float HurtRollSeconds = 6.0f;
constexpr float SettleDuration = 0.25f;
constexpr float UnrollSeconds = 0.5f;        // between unroll_start and unroll_finish
constexpr float PeekSeconds = 0.8f;          // it peeks out before it starts to unroll
constexpr float LandingSpeed = 6.0f;         // downward speed that makes a landing sound
constexpr float BrushCooldownSeconds = 1.0f; // pause between two brushings
constexpr float DespawnDistance = 80.0f;
constexpr float Pi = 3.14159265f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

// While rolled up the armadillo does not walk, look around or jump: this goal holds all of
// that (priority 1, above strolling and looking).
class RolledUpGoal : public Goal {
  public:
    explicit RolledUpGoal(Armadillo& owner) : armadillo(owner) {
        setFlags(Flag::Move | Flag::Look | Flag::Jump);
    }
    bool canUse() override {
        return armadillo.isRolledUp();
    }
    bool canContinueToUse() override {
        return armadillo.isRolledUp();
    }
    void start() override {
        armadillo.navigation.stop();
    }

  private:
    Armadillo& armadillo;
};

} // namespace

Armadillo::Armadillo(Vec3 feetPosition, bool baby) : Mob(feetPosition, Width, Height, MaxHealth) {
    if (baby)
        startAsBaby();
    movementSpeed = WanderSpeed;
    eyeHeight = EyeHeight;
    turnSpeed = TurnSpeed;
    autoJumpOnCollision = false; // it never hopped at walls
    yaw = randomRange(-180.0f, 180.0f);
    sayTimer = randomRange(5.0f, 12.0f);
    registerGoals();
}

// 0 float, 1 rolled up (holds everything), 6 stroll, 7 look at the player, 8 look around.
void Armadillo::registerGoals() {
    goalSelector.add<FloatGoal>(0, *this);
    goalSelector.add<RolledUpGoal>(1, *this);
    goalSelector.add<RandomStrollGoal>(6, *this, 1.0f);
    goalSelector.add<LookAtPlayerGoal>(7, *this, 6.0f);
    goalSelector.add<RandomLookAroundGoal>(8, *this);
}

void Armadillo::rollUp(float seconds) {
    unrolling = false; // being scared again cancels an unroll in progress
    if (!rolled) {
        rolled = true;
        settleTimer = SettleDuration;
        walkBlend = 0.0f;
        navigation.stop();
        moveControl.setWait();
        pendingSounds.push_back(MobSound::ArmadilloRoll);
    }
    rollHoldTimer = std::max(rollHoldTimer, seconds);
}

void Armadillo::unroll() {
    pendingSounds.push_back(MobSound::ArmadilloUnrollFinish);
    rolled = false;
    unrolling = false;
    sayTimer = std::max(sayTimer, 2.0f);
    settleTimer = SettleDuration;
    rollHoldTimer = 0.0f;
}

bool Armadillo::brush() {
    // Only a calm, grown-up armadillo that is not curled up lets itself be brushed.
    if (dying || isBaby() || rolled || unrolling || brushCooldown > 0.0f)
        return false;
    brushCooldown = BrushCooldownSeconds;
    pendingSounds.push_back(MobSound::ArmadilloBrush);
    pendingSounds.push_back(MobSound::ArmadilloScuteDrop);
    pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::ArmadilloScute});
    return true;
}

void Armadillo::onHurt(bool died) {
    // Vanilla armadillos drop nothing when killed.
    if (died) {
        pendingSounds.push_back(MobSound::ArmadilloDeath);
        return;
    }
    // A rolled-up armadillo makes a duller "reduced" hurt sound.
    pendingSounds.push_back(rolled ? MobSound::ArmadilloHurtReduced : MobSound::ArmadilloHurt);
    rollUp(HurtRollSeconds);
}

// Per frame: squash and brush timers (smooth), and the old "far from the player" removal.
void Armadillo::frameStart(World& world, float deltaTime) {
    (void)world;
    if (AiMath::horizontalDistanceSqr(position, playerFeet()) > DespawnDistance * DespawnDistance) {
        dead = true;
    }
    advanceGrowth(deltaTime);
    settleTimer = std::max(0.0f, settleTimer - deltaTime);
    brushCooldown = std::max(0.0f, brushCooldown - deltaTime);
}

void Armadillo::customAiStep() {
    Mob::customAiStep();
    updateCurlState(AiTickSeconds);
}

// The roll-up state machine (unchanged), now stepped once per AI tick.
void Armadillo::updateCurlState(float deltaTime) {
    const Vec3 playerPosition = playerFeet();
    const float dxToPlayer = position.x - playerPosition.x;
    const float dzToPlayer = position.z - playerPosition.z;
    const float playerDistanceSquared = dxToPlayer * dxToPlayer + dzToPlayer * dzToPlayer;

    // How fast is the player moving (horizontally)?
    float playerSpeed = 0.0f;
    if (hasLastPlayerPosition && deltaTime > 0.0f) {
        const float mx = playerPosition.x - lastPlayerPosition.x;
        const float mz = playerPosition.z - lastPlayerPosition.z;
        playerSpeed = std::sqrt(mx * mx + mz * mz) / deltaTime;
    }
    lastPlayerPosition = playerPosition;
    hasLastPlayerPosition = true;

    const bool scared = playerDistanceSquared < CloseScareDistance * CloseScareDistance ||
                        (playerDistanceSquared < MovingScareDistance * MovingScareDistance &&
                         playerSpeed > PlayerMovingSpeed);

    if (!rolled) {
        if (scared)
            rollUp(MinimumRollSeconds);
    } else {
        if (unrolling) {
            if (scared) {
                rollUp(MinimumRollSeconds); // cancels the unroll
            } else {
                unrollDelay -= deltaTime;
                if (!unrollStartPlayed && unrollDelay <= UnrollSeconds) {
                    unrollStartPlayed = true;
                    pendingSounds.push_back(MobSound::ArmadilloUnrollStart);
                }
                if (unrollDelay <= 0.0f)
                    unroll();
            }
        } else {
            // Keep the ball closed while the player hangs around.
            if (playerDistanceSquared < CalmDistance * CalmDistance) {
                rollHoldTimer = std::max(rollHoldTimer, scared ? MinimumRollSeconds : 1.0f);
            }
            rollHoldTimer -= deltaTime;
            if (rollHoldTimer <= 0.0f) {
                unrolling = true;
                unrollStartPlayed = false;
                unrollDelay = PeekSeconds + UnrollSeconds;
                pendingSounds.push_back(MobSound::ArmadilloPeek);
            }
        }
    }
}

void Armadillo::beforePhysics(float deltaTime) {
    (void)deltaTime;
    wasGroundedBeforePhysics = grounded;
    fallSpeedBeforePhysics = velocity.y;
}

void Armadillo::afterPhysics(float deltaTime) {
    if (!wasGroundedBeforePhysics && grounded && fallSpeedBeforePhysics < -LandingSpeed) {
        pendingSounds.push_back(MobSound::ArmadilloLand);
    }
    const bool moving = isMoving() && !rolled;
    walkPhase += deltaTime * (moving ? 7.0f : 1.5f);
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);

    const int stepIndex = static_cast<int>(walkPhase / Pi);
    if (stepIndex != lastStepIndex) {
        lastStepIndex = stepIndex;
        if (grounded && moving)
            pendingSounds.push_back(MobSound::ArmadilloStep);
    }

    if (!rolled) {
        sayTimer -= deltaTime;
        if (sayTimer <= 0.0f) {
            pendingSounds.push_back(MobSound::ArmadilloSay);
            sayTimer = randomRange(10.0f, 24.0f);
        }
    }
}

void Armadillo::draw(GLuint shaderProgram) const {
    const SkinModel* model = rolled ? ArmadilloModel::getBall() : ArmadilloModel::get();
    if (model == nullptr)
        model = ArmadilloModel::get();
    if (model == nullptr)
        return;

    std::array<float, ArmadilloModel::PartCount> angles{};
    std::array<float, ArmadilloModel::PartCount> yawAngles{};
    if (!rolled) {
        const float swing = std::sin(walkPhase) * 32.0f * walkBlend;
        angles[ArmadilloModel::LeftHindLeg] = swing;
        angles[ArmadilloModel::RightHindLeg] = -swing;
        angles[ArmadilloModel::LeftFrontLeg] = -swing;
        angles[ArmadilloModel::RightFrontLeg] = swing;
        angles[ArmadilloModel::Head] = HeadTilt + std::sin(walkPhase * 0.5f) * 4.0f * walkBlend +
                                       (dying ? 0.0f : modelHeadPitch());
        angles[ArmadilloModel::Tail] = TailTilt + std::sin(walkPhase) * 6.0f * walkBlend;
        // The head turns toward what the armadillo looks at; the ears sit next to it.
        const float headYaw = dying ? 0.0f : relativeHeadYaw();
        yawAngles[ArmadilloModel::Head] = headYaw;
        yawAngles[ArmadilloModel::LeftEar] = headYaw;
        yawAngles[ArmadilloModel::RightEar] = headYaw;
    }
    // The ball model has only one part, so only the first angle is read.
    const std::size_t angleCount = rolled && model == ArmadilloModel::getBall()
                                       ? static_cast<std::size_t>(ArmadilloModel::BallPartCount)
                                       : angles.size();

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    // Small squash when it rolls up or unrolls.
    const float squash = settleTimer / SettleDuration;
    const float scale = modelScale();
    const float scaleY = scale * (1.0f - 0.25f * squash);
    const float scaleXZ = scale * (1.0f + 0.08f * squash);
    model->draw(shaderProgram, position, yaw, angles.data(), angleCount, flash, roll,
                yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{scaleXZ, scaleY, scaleXZ});
}
