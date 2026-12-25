#include "entities/mobs/passive/goat/Goat.hpp"

#include "entities/core/EntityPhysics.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float WanderSpeed = 1.2f;
constexpr float FleeSpeed = 4.5f;
constexpr float FleeSeconds = 4.0f;
constexpr float RamSpeed = 7.5f;
constexpr float HopSpeed = 9.5f;    // the random jumps
constexpr float StepUpSpeed = 8.5f; // jumping onto a block while walking
constexpr float TurnSpeed = 280.0f;
constexpr float SeeRange = 10.0f; // how far a goat notices a standing player
constexpr float MinRamDistance = 2.5f;
constexpr float StandStillSeconds = 1.0f;
constexpr float StillSpeed = 0.6f; // blocks per second: slower than this = standing
constexpr float PreRamSeconds = 1.0f;
constexpr float ChargeSeconds = 1.6f;
constexpr float RecoverSeconds = 1.5f;
constexpr float HitRange = 1.4f;
constexpr float Pi = 3.14159265f;
constexpr float RadToDeg = 57.29577951f;

float wrapDegrees(float angle) {
    while (angle > 180.0f)
        angle -= 360.0f;
    while (angle < -180.0f)
        angle += 360.0f;
    return angle;
}

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

bool chance(float probability) {
    static std::mt19937 generator{std::random_device{}()};
    return std::bernoulli_distribution(probability)(generator);
}

} // namespace

Goat::Goat(Vec3 feetPosition, bool baby)
    : Entity(feetPosition, 0.9f, 1.3f, 10.0f), screaming(chance(0.02f)) {
    if (baby)
        startAsBaby();
    sayTimer = randomRange(4.0f, 12.0f);
    jumpTimer = randomRange(1.0f, 4.0f);
    ramCooldown = randomRange(2.0f, 8.0f);
    yaw = randomRange(-180.0f, 180.0f);
}

void Goat::onHurt(bool died) {
    if (died) {
        pendingSounds.push_back(screaming ? MobSound::GoatScreamDeath : MobSound::GoatDeath);
        return; // goats drop nothing for now
    }
    pendingSounds.push_back(screaming ? MobSound::GoatScreamHurt : MobSound::GoatHurt);
    state = State::Roam;
    flee.start(normalize({knockback.x, 0.0f, knockback.z}), FleeSeconds);
}

bool Goat::attackPlayer(Vec3 playerPosition) {
    if (dying || state != State::Charge || hitThisRam)
        return false;
    const float dx = playerPosition.x - position.x;
    const float dz = playerPosition.z - position.z;
    const float dy = playerPosition.y - position.y;
    if (dx * dx + dz * dz > HitRange * HitRange || std::abs(dy) > 3.0f)
        return false;
    hitThisRam = true;
    state = State::Recover;
    stateTimer = RecoverSeconds;
    ramCooldown = randomRange(8.0f, 15.0f);
    pendingSounds.push_back(MobSound::GoatImpact);
    return true;
}

void Goat::update(World& world, Vec3 playerPosition, float deltaTime) {
    if (dying) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    advanceGrowth(deltaTime);

    // Is the player standing still?
    if (hasLastPlayer && deltaTime > 0.0f) {
        const float mx = playerPosition.x - lastPlayerPosition.x;
        const float mz = playerPosition.z - lastPlayerPosition.z;
        const float playerSpeed = std::sqrt(mx * mx + mz * mz) / deltaTime;
        standingSeconds = playerSpeed < StillSpeed ? standingSeconds + deltaTime : 0.0f;
    }
    lastPlayerPosition = playerPosition;
    hasLastPlayer = true;

    const float dxToPlayer = playerPosition.x - position.x;
    const float dzToPlayer = playerPosition.z - position.z;
    const float distanceToPlayer = std::sqrt(dxToPlayer * dxToPlayer + dzToPlayer * dzToPlayer);
    ramCooldown = std::max(0.0f, ramCooldown - deltaTime);
    stateTimer -= deltaTime;

    Vec3 direction{0.0f, 0.0f, 0.0f};
    float speed = WanderSpeed;
    float faceYaw = yaw;
    bool facing = false; // true: turn towards faceYaw even without moving

    switch (state) {
    case State::Roam:
        if (flee.active()) {
            direction = flee.update(deltaTime);
            speed = FleeSpeed;
        } else {
            direction = wander.update(deltaTime);
            if (!isBaby() && ramCooldown <= 0.0f && standingSeconds >= StandStillSeconds &&
                distanceToPlayer < SeeRange && distanceToPlayer > MinRamDistance) {
                state = State::PreRam;
                stateTimer = PreRamSeconds;
                hitThisRam = false;
                pendingSounds.push_back(screaming ? MobSound::GoatScreamPreRam
                                                  : MobSound::GoatPreRam);
                direction = {0.0f, 0.0f, 0.0f};
            }
        }
        break;
    case State::PreRam:
        faceYaw = std::atan2(dxToPlayer, dzToPlayer) * RadToDeg;
        facing = true;
        if (stateTimer <= 0.0f) {
            // Aim at where the player stands now and charge in a straight line.
            const float length = std::max(0.001f, distanceToPlayer);
            ramDir = {dxToPlayer / length, 0.0f, dzToPlayer / length};
            state = State::Charge;
            stateTimer = ChargeSeconds;
            blockedSeconds = 0.0f;
        }
        break;
    case State::Charge:
        direction = ramDir;
        speed = RamSpeed;
        blockedSeconds = collidedHorizontally ? blockedSeconds + deltaTime : 0.0f;
        if (stateTimer <= 0.0f || blockedSeconds > 0.6f) {
            state = State::Recover;
            stateTimer = RecoverSeconds;
            ramCooldown = randomRange(8.0f, 15.0f);
        }
        break;
    case State::Recover:
        if (stateTimer <= 0.0f)
            state = State::Roam;
        break;
    }

    const bool moving = direction.x != 0.0f || direction.z != 0.0f;
    velocity.x = direction.x * speed;
    velocity.z = direction.z * speed;
    if (moving) {
        faceYaw = std::atan2(direction.x, direction.z) * RadToDeg;
        facing = true;
    }
    if (facing) {
        const float maxTurn = TurnSpeed * deltaTime;
        yaw = wrapDegrees(yaw + std::clamp(wrapDegrees(faceYaw - yaw), -maxTurn, maxTurn));
    }
    if (moving && grounded && collidedHorizontally)
        velocity.y = StepUpSpeed;

    // Goats keep hopping around.
    if (state == State::Roam && !flee.active()) {
        jumpTimer -= deltaTime;
        if (jumpTimer <= 0.0f && grounded) {
            velocity.y = HopSpeed;
            jumpTimer = isBaby() ? randomRange(1.0f, 3.5f) : randomRange(2.0f, 6.0f);
            pendingSounds.push_back(MobSound::GoatJump);
        }
    }

    EntityPhysics::step(world, *this, deltaTime);
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);
    walkPhase += (moving ? speed : 0.0f) * deltaTime * 3.0f;

    const float pitchTarget = state == State::PreRam    ? 25.0f
                              : state == State::Charge  ? 35.0f
                              : state == State::Recover ? 8.0f
                                                        : 0.0f;
    headPitch += (pitchTarget - headPitch) * std::min(1.0f, 8.0f * deltaTime);

    const int stepIndex = static_cast<int>(walkPhase / Pi);
    if (stepIndex != lastStepIndex) {
        lastStepIndex = stepIndex;
        if (grounded && moving)
            pendingSounds.push_back(MobSound::GoatStep);
    }

    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(screaming ? MobSound::GoatScream : MobSound::GoatSay);
        sayTimer = screaming ? randomRange(3.0f, 9.0f) : randomRange(8.0f, 20.0f);
    }
}

void Goat::draw(GLuint shaderProgram) const {
    const SkinModel* babyModel = isBaby() ? GoatModel::getBaby() : nullptr;
    const SkinModel* model = babyModel != nullptr ? babyModel : GoatModel::get();
    if (model == nullptr)
        return;

    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 35.0f * blend;
    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;

    if (babyModel != nullptr) {
        std::array<float, GoatModel::BabyPartCount> angles{};
        angles[GoatModel::BabyRightFrontLeg] = swing;
        angles[GoatModel::BabyLeftHindLeg] = swing;
        angles[GoatModel::BabyLeftFrontLeg] = -swing;
        angles[GoatModel::BabyRightHindLeg] = -swing;
        angles[GoatModel::BabyHead] = headPitch;
        angles[GoatModel::BabyHornL] = headPitch;
        angles[GoatModel::BabyHornR] = headPitch;
        angles[GoatModel::BabyBeard] = headPitch;
        // The baby model is half the adult's size: 1x at birth, 2x when grown.
        const float scale = modelScale() * 2.0f;
        model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                    nullptr, nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                    Vec3{scale, scale, scale});
        return;
    }

    std::array<float, GoatModel::PartCount> angles{};
    angles[GoatModel::RightFrontLeg] = swing;
    angles[GoatModel::LeftHindLeg] = swing;
    angles[GoatModel::LeftFrontLeg] = -swing;
    angles[GoatModel::RightHindLeg] = -swing;
    // The head hangs 55 degrees down; lowering it more is the ram pose.
    angles[GoatModel::Head] = 55.0f + headPitch;
    angles[GoatModel::HornL] = headPitch;
    angles[GoatModel::HornR] = headPitch;
    angles[GoatModel::EarL] = headPitch;
    angles[GoatModel::EarR] = headPitch;
    angles[GoatModel::Goatee] = headPitch;
    const float scale = modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll, nullptr,
                nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{scale, scale, scale});
}
