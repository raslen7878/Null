#include "entities/mobs/passive/donkey/Donkey.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float Width = 1.2f;
constexpr float Height = 1.5f;
constexpr float ModelSize = 0.87f; // a donkey is a bit smaller than a horse
constexpr float MuleModelSize = 0.92f; // a mule is a little bigger than a donkey
// Speeds in blocks/second. movementSpeed = the gallop speed; strolling is a fraction of it.
constexpr float WanderSpeed = 1.3f;
constexpr float FleeSpeed = 5.2f;
constexpr float StrollModifier = WanderSpeed / FleeSpeed;
constexpr float FleeSeconds = 4.0f;
constexpr float EyeHeight = 1.3f;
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

// Health units are vanilla hit points; a donkey has 15 to 30.
Donkey::Donkey(Vec3 feetPosition, bool baby, bool muleVariant)
    : HerdMob(feetPosition, muleVariant ? 1.3f : Width, muleVariant ? 1.6f : Height,
              randomRange(15.0f, 30.0f)),
      mule(muleVariant) {
    if (baby)
        startAsBaby();
    movementSpeed = FleeSpeed;
    eyeHeight = mule ? EyeHeight * 1.06f : EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    herdFleeSeconds = FleeSeconds;
    yaw = randomRange(-180.0f, 180.0f);
    sayTimer = randomRange(6.0f, 16.0f);
    registerGoals();
}

void Donkey::registerGoals() {
    addHerdGoals(StrollModifier, MobSound::HorseEat);
}

void Donkey::onHurt(bool died) {
    if (died) {
        herdAlarm = true;
        herdAlarmDirection = normalize(Vec3{knockback.x, 0.0f, knockback.z});
        pendingSounds.push_back(MobSound::DonkeyDeath);
        return;
    }
    // Now and then it whinnies angrily instead of the plain hurt sound.
    pendingSounds.push_back(randomRange(0.0f, 1.0f) < AngryChance ? MobSound::DonkeyAngry
                                                                  : MobSound::DonkeyHurt);
    herdHurtReaction(); // run away + HERD_FLEE: the rest of the herd runs too
}

void Donkey::frameStart(World& world, float deltaTime) {
    (void)world;
    if (farFromPlayer())
        dead = true;
    advanceGrowth(deltaTime);
}

void Donkey::afterPhysics(float deltaTime) {
    if (animate(deltaTime, 2.6f)) {
        // Donkeys share the horse's hoof sounds.
        pendingSounds.push_back(isGalloping() ? MobSound::HorseGallop : MobSound::HorseStep);
    }
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::DonkeySay);
        sayTimer = randomRange(12.0f, 28.0f);
    }
}

void Donkey::drawFoal(GLuint shaderProgram, const SkinModel& model) const {
    std::array<float, DonkeyModel::FoalPartCount> angles{};
    std::array<float, DonkeyModel::FoalPartCount> yawAngles{};
    const float amplitude = isGalloping() ? 46.0f : 30.0f;
    const float swing = std::sin(walkPhase) * amplitude * walkBlend;
    angles[DonkeyModel::FoalLeftFrontLeg] = swing;
    angles[DonkeyModel::FoalRightHindLeg] = swing;
    angles[DonkeyModel::FoalRightFrontLeg] = -swing;
    angles[DonkeyModel::FoalLeftHindLeg] = -swing;

    // Neck, head and ears share one pivot and one angle.
    const float neckAngle = FoalNeckTilt + headPitchAngle(FoalGrazeTilt) +
                            std::sin(walkPhase * 0.5f) * 4.0f * walkBlend;
    const float headYaw = headYawAngle();
    for (const DonkeyModel::FoalPart part : {DonkeyModel::FoalNeck, DonkeyModel::FoalHead,
                                             DonkeyModel::FoalLeftEar, DonkeyModel::FoalRightEar}) {
        angles[part] = neckAngle;
        yawAngles[part] = headYaw;
    }
    angles[DonkeyModel::FoalTail] = FoalTailTilt + std::sin(walkPhase * 0.6f) * 10.0f * walkBlend;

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

void Donkey::draw(GLuint shaderProgram) const {
    if (UseFoalModel && isBaby()) {
        if (const SkinModel* foal = DonkeyModel::getFoal(mule)) {
            drawFoal(shaderProgram, *foal);
            return;
        }
    }
    const SkinModel* model = DonkeyModel::get(mule);
    if (model == nullptr)
        return;

    std::array<float, DonkeyModel::PartCount> angles{};
    std::array<float, DonkeyModel::PartCount> yawAngles{};
    const float amplitude = isGalloping() ? 42.0f : 26.0f;
    const float swing = std::sin(walkPhase) * amplitude * walkBlend;
    // Diagonal pairs move together, like a real trot.
    angles[DonkeyModel::LeftFrontLeg] = swing;
    angles[DonkeyModel::RightHindLeg] = swing;
    angles[DonkeyModel::RightFrontLeg] = -swing;
    angles[DonkeyModel::LeftHindLeg] = -swing;

    // The whole head group shares one pivot, one pitch and one yaw.
    const float headAngle =
        HeadTilt + headPitchAngle(GrazeTilt) + std::sin(walkPhase * 0.5f) * 4.0f * walkBlend;
    const float headYaw = headYawAngle();
    for (const DonkeyModel::Part part : {DonkeyModel::Neck, DonkeyModel::Head, DonkeyModel::Mouth,
                                         DonkeyModel::LeftEar, DonkeyModel::RightEar}) {
        angles[part] = headAngle;
        yawAngles[part] = headYaw;
    }
    angles[DonkeyModel::Tail] = TailTilt + std::sin(walkPhase * 0.6f) * 8.0f * walkBlend;

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    const float scale = modelScale() * (mule ? MuleModelSize : ModelSize);
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{scale, scale, scale});
}
