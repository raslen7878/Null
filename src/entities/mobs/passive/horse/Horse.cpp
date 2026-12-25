#include "entities/mobs/passive/horse/Horse.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float Width = 1.4f;
constexpr float Height = 1.7f;
// Speeds in blocks/second. movementSpeed = the gallop speed; strolling is a fraction of it.
constexpr float WanderSpeed = 1.4f;
constexpr float FleeSpeed = 6.0f;
constexpr float StrollModifier = WanderSpeed / FleeSpeed;
constexpr float FleeSeconds = 4.0f;
constexpr float EyeHeight = 1.5f;
constexpr float TurnSpeed = 200.0f;
constexpr float AngryChance = 0.35f; // share of non-fatal hits that sound angry
constexpr float JumpSpeed = 9.0f;    // enough to hop up a one-block step
constexpr float HeadTilt = 30.0f;    // vanilla resting pitch of the neck
constexpr float GrazeTilt = 80.0f;   // extra pitch while grazing
constexpr float TailTilt = 30.0f;    // vanilla resting pitch of the tail

// Foals use their own model. Set this to false to draw the adult model smaller instead.
constexpr bool UseFoalModel = true;
constexpr float FoalNeckTilt = 12.0f;
constexpr float FoalGrazeTilt = 65.0f;
constexpr float FoalTailTilt = -15.0f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

} // namespace

// Health units are vanilla hit points (Camel uses 32); a horse has 15 to 30.
Horse::Horse(Vec3 feetPosition, bool baby, HorseModel::Variant variant)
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

void Horse::registerGoals() {
    addHerdGoals(StrollModifier, MobSound::HorseEat);
}

void Horse::onHurt(bool died) {
    if (died) {
        herdAlarm = true;
        herdAlarmDirection = normalize(Vec3{knockback.x, 0.0f, knockback.z});
        pendingSounds.push_back(MobSound::HorseDeath);
        return;
    }
    // Now and then it whinnies angrily instead of the plain hurt sound.
    pendingSounds.push_back(randomRange(0.0f, 1.0f) < AngryChance ? MobSound::HorseAngry
                                                                  : MobSound::HorseHurt);
    herdHurtReaction(); // run away + HERD_FLEE: the rest of the herd runs too
}

void Horse::frameStart(World& world, float deltaTime) {
    (void)world;
    if (farFromPlayer())
        dead = true;
    advanceGrowth(deltaTime);
}

void Horse::afterPhysics(float deltaTime) {
    if (animate(deltaTime, 2.4f)) {
        pendingSounds.push_back(isGalloping() ? MobSound::HorseGallop : MobSound::HorseStep);
    }
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::HorseSay);
        sayTimer = randomRange(12.0f, 28.0f);
    }
}

void Horse::drawFoal(GLuint shaderProgram, const SkinModel& model) const {
    std::array<float, HorseModel::FoalPartCount> angles{};
    std::array<float, HorseModel::FoalPartCount> yawAngles{};
    const float amplitude = isGalloping() ? 46.0f : 30.0f;
    const float swing = std::sin(walkPhase) * amplitude * walkBlend;
    angles[HorseModel::FoalLeftFrontLeg] = swing;
    angles[HorseModel::FoalRightHindLeg] = swing;
    angles[HorseModel::FoalRightFrontLeg] = -swing;
    angles[HorseModel::FoalLeftHindLeg] = -swing;

    // Neck, head and ears share one pivot and one angle: grazing pulls them down, otherwise
    // they follow what the animal looks at.
    const float neckAngle = FoalNeckTilt + headPitchAngle(FoalGrazeTilt) +
                            std::sin(walkPhase * 0.5f) * 4.0f * walkBlend;
    const float headYaw = headYawAngle();
    for (const HorseModel::FoalPart part : {HorseModel::FoalNeck, HorseModel::FoalHead,
                                            HorseModel::FoalLeftEar, HorseModel::FoalRightEar}) {
        angles[part] = neckAngle;
        yawAngles[part] = headYaw;
    }
    angles[HorseModel::FoalTail] = FoalTailTilt + std::sin(walkPhase * 0.6f) * 10.0f * walkBlend;

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    // The foal model is already a baby: grow it from 60% to 100% while it matures.
    const float scale = 0.6f + 0.8f * (modelScale() - 0.5f);
    model.draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
               yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
               Vec3{scale, scale, scale});
}

void Horse::draw(GLuint shaderProgram) const {
    if (UseFoalModel && isBaby()) {
        if (const SkinModel* foal = HorseModel::getFoal(skinVariant)) {
            drawFoal(shaderProgram, *foal);
            return;
        }
    }
    const SkinModel* model = HorseModel::get(skinVariant);
    if (model == nullptr)
        return;

    std::array<float, HorseModel::PartCount> angles{};
    std::array<float, HorseModel::PartCount> yawAngles{};
    const float amplitude = isGalloping() ? 42.0f : 26.0f;
    const float swing = std::sin(walkPhase) * amplitude * walkBlend;
    // Diagonal pairs move together, like a real trot.
    angles[HorseModel::LeftFrontLeg] = swing;
    angles[HorseModel::RightHindLeg] = swing;
    angles[HorseModel::RightFrontLeg] = -swing;
    angles[HorseModel::LeftHindLeg] = -swing;

    // The whole head group shares one pivot, one pitch and one yaw.
    const float headAngle =
        HeadTilt + headPitchAngle(GrazeTilt) + std::sin(walkPhase * 0.5f) * 4.0f * walkBlend;
    const float headYaw = headYawAngle();
    for (const HorseModel::Part part :
         {HorseModel::Neck, HorseModel::Head, HorseModel::Mouth, HorseModel::Mane,
          HorseModel::LeftEar, HorseModel::RightEar}) {
        angles[part] = headAngle;
        yawAngles[part] = headYaw;
    }
    angles[HorseModel::Tail] = TailTilt + std::sin(walkPhase * 0.6f) * 8.0f * walkBlend;

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    const float scale = modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{scale, scale, scale});
}
