#include "entities/mobs/passive/llama/Llama.hpp"

#include "entities/mobs/passive/llama/LlamaSpit.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float Width = 1.0f;
constexpr float Height = 1.9f;
// Speeds in blocks/second. movementSpeed = the running speed; strolling is a fraction of it.
constexpr float WanderSpeed = 1.2f;
constexpr float FleeSpeed = 4.6f;
constexpr float StrollModifier = WanderSpeed / FleeSpeed;
constexpr float FleeSeconds = 4.0f;
constexpr float EyeHeight = 1.6f;
constexpr float TurnSpeed = 180.0f;
constexpr float JumpSpeed = 9.0f;    // enough to hop up a one-block step
constexpr float AngryChance = 0.35f; // share of non-fatal hits that sound angry
constexpr float SpitChance = 0.65f;  // share of non-fatal hits answered with a spit
constexpr float SpitRange = 18.0f;   // blocks
constexpr float SpitCooldownSeconds = 2.5f;
constexpr float HeadTilt = 5.0f;   // resting pitch of the neck
constexpr float GrazeTilt = 55.0f; // extra pitch while grazing

// Foals use their own model. Set this to false to draw the adult model smaller instead.
constexpr bool UseFoalModel = true;
constexpr float FoalNeckTilt = 8.0f;
constexpr float FoalGrazeTilt = 60.0f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

} // namespace

// Health units are vanilla hit points; a llama has 15 to 30.
Llama::Llama(Vec3 feetPosition, bool baby, LlamaModel::Variant variant)
    : HerdMob(feetPosition, Width, Height, randomRange(15.0f, 30.0f)), skinVariant(variant) {
    if (baby)
        startAsBaby();
    movementSpeed = FleeSpeed;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    herdFleeSeconds = FleeSeconds;
    yaw = randomRange(-180.0f, 180.0f);
    sayTimer = randomRange(6.0f, 16.0f);
    registerGoals();
}

void Llama::registerGoals() {
    addHerdGoals(StrollModifier, MobSound::LlamaEat);
}

void Llama::onHurt(bool died) {
    if (died) {
        herdAlarm = true;
        herdAlarmDirection = normalize(Vec3{knockback.x, 0.0f, knockback.z});
        pendingSounds.push_back(MobSound::LlamaDeath);
        return;
    }
    // Now and then it makes an angry sound instead of the plain hurt sound.
    pendingSounds.push_back(randomRange(0.0f, 1.0f) < AngryChance ? MobSound::LlamaAngry
                                                                  : MobSound::LlamaHurt);
    herdHurtReaction(); // run away + HERD_FLEE: the rest of the herd runs too
    // LLAMA_SPIT: a grown-up llama answers a hit by spitting at the player.
    if (!isBaby() && randomRange(0.0f, 1.0f) < SpitChance) {
        spitDelay = randomRange(0.25f, 0.6f);
    }
}

void Llama::prepareSpit() {
    const Vec3 player = playerFeet();
    const float dx = player.x - position.x;
    const float dz = player.z - position.z;
    const float horizontal = std::sqrt(dx * dx + dz * dz);
    if (spitCooldown > 0.0f || horizontal < 1.0f || horizontal > SpitRange)
        return;
    const float forwardX = dx / horizontal;
    const float forwardZ = dz / horizontal;
    // The spit leaves from the head, towards the player.
    spitOrigin = {position.x + forwardX * 0.7f, position.y + 1.7f * modelScale(),
                  position.z + forwardZ * 0.7f};
    const float dy = player.y + 1.0f - spitOrigin.y;
    const float distance = std::sqrt(horizontal * horizontal + dy * dy);
    const float time = distance / LlamaSpitPhysics::Speed;
    // Aim with the arc: the vertical speed makes up for gravity over the flight time.
    spitVelocity = {forwardX * horizontal / time,
                    dy / time + 0.5f * LlamaSpitPhysics::Gravity * time,
                    forwardZ * horizontal / time};
    spitReady = true;
    spitCooldown = SpitCooldownSeconds;
    pendingSounds.push_back(MobSound::LlamaSpit);
}

bool Llama::takeSpit(Vec3& origin, Vec3& velocity) {
    if (!spitReady)
        return false;
    spitReady = false;
    origin = spitOrigin;
    velocity = spitVelocity;
    return true;
}

void Llama::frameStart(World& world, float deltaTime) {
    (void)world;
    if (farFromPlayer())
        dead = true;
    advanceGrowth(deltaTime);

    // LLAMA_SPIT: spit once the delay after a hit is over.
    spitCooldown = std::max(0.0f, spitCooldown - deltaTime);
    if (spitDelay >= 0.0f) {
        spitDelay -= deltaTime;
        if (spitDelay < 0.0f)
            prepareSpit();
    }
}

void Llama::afterPhysics(float deltaTime) {
    if (animate(deltaTime, 2.6f))
        pendingSounds.push_back(MobSound::LlamaStep);
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::LlamaSay);
        sayTimer = randomRange(12.0f, 28.0f);
    }
}

void Llama::drawFoal(GLuint shaderProgram, const SkinModel& model) const {
    std::array<float, LlamaModel::FoalPartCount> angles{};
    std::array<float, LlamaModel::FoalPartCount> yawAngles{};
    const float amplitude = isRunning() ? 44.0f : 28.0f;
    const float swing = std::sin(walkPhase) * amplitude * walkBlend;
    angles[LlamaModel::FoalLeftFrontLeg] = swing;
    angles[LlamaModel::FoalRightHindLeg] = swing;
    angles[LlamaModel::FoalRightFrontLeg] = -swing;
    angles[LlamaModel::FoalLeftHindLeg] = -swing;

    // Neck, muzzle and ears share one pivot and one angle.
    const float neckAngle = FoalNeckTilt + headPitchAngle(FoalGrazeTilt) +
                            std::sin(walkPhase * 0.5f) * 3.0f * walkBlend;
    const float headYaw = headYawAngle();
    for (const LlamaModel::FoalPart part : {LlamaModel::FoalNeck, LlamaModel::FoalMuzzle,
                                            LlamaModel::FoalLeftEar, LlamaModel::FoalRightEar}) {
        angles[part] = neckAngle;
        yawAngles[part] = headYaw;
    }

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    // The foal model is already a baby: grow it from 85% to 100% while it matures.
    const float scale = 0.85f + 0.3f * (modelScale() - 0.5f);
    model.draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
               yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
               Vec3{scale, scale, scale});
}

void Llama::draw(GLuint shaderProgram) const {
    if (UseFoalModel && isBaby()) {
        if (const SkinModel* foal = LlamaModel::getFoal(skinVariant)) {
            drawFoal(shaderProgram, *foal);
            return;
        }
    }
    const SkinModel* model = LlamaModel::get(skinVariant);
    if (model == nullptr)
        return;

    std::array<float, LlamaModel::PartCount> angles{};
    std::array<float, LlamaModel::PartCount> yawAngles{};
    angles[LlamaModel::Body] = LlamaModel::BodyRotation; // the body box is turned 90 degrees
    const float amplitude = isRunning() ? 40.0f : 26.0f;
    const float swing = std::sin(walkPhase) * amplitude * walkBlend;
    // Diagonal pairs move together, like a real trot.
    angles[LlamaModel::LeftFrontLeg] = swing;
    angles[LlamaModel::RightHindLeg] = swing;
    angles[LlamaModel::RightFrontLeg] = -swing;
    angles[LlamaModel::LeftHindLeg] = -swing;

    // Neck, muzzle and ears share one pivot, one pitch and one yaw.
    const float headAngle =
        HeadTilt + headPitchAngle(GrazeTilt) + std::sin(walkPhase * 0.5f) * 3.0f * walkBlend;
    const float headYaw = headYawAngle();
    for (const LlamaModel::Part part :
         {LlamaModel::Neck, LlamaModel::Muzzle, LlamaModel::LeftEar, LlamaModel::RightEar}) {
        angles[part] = headAngle;
        yawAngles[part] = headYaw;
    }

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    const float scale = modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{scale, scale, scale});
}
