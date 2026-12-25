#include "entities/mobs/passive/panda/Panda.hpp"

#include "Player.hpp"
#include "entities/core/EntityPhysics.hpp"
#include "entities/render/SkinModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <iostream>
#include <memory>
#include <random>
#include <string>
#include <vector>

namespace {

constexpr float Pi = 3.14159265f;
constexpr float SneezeSeconds = 1.4f;
constexpr float RollSeconds = 1.6f;
constexpr float HoldDistance = 1.1f;
constexpr float AttackReach = 0.6f;

std::mt19937& generator() {
    static std::mt19937 engine{std::random_device{}()};
    return engine;
}

float randomRange(float low, float high) {
    return std::uniform_real_distribution<float>(low, high)(generator());
}

bool chance(float probability) {
    return randomRange(0.0f, 1.0f) < probability;
}

float wrapDegrees(float angle) {
    while (angle > 180.0f)
        angle -= 360.0f;
    while (angle < -180.0f)
        angle += 360.0f;
    return angle;
}

enum Part {
    Body,
    Head,
    Nose,
    LeftEar,
    RightEar,
    LeftHind,
    RightHind,
    LeftFront,
    RightFront,
    Count
};

// Adult (vanilla layout, 64 x 64): y up, front = +z. The body box is stored upright and
// turned by 90 degrees when drawn.
std::vector<ModelPart> makeAdultParts() {
    const Vec3 head{0.0f, 12.5f, 17.0f};
    std::vector<ModelPart> p(Count);
    p[Body] = {{0.0f, 14.0f, 0.0f}, {-9.5f, -13.0f, -6.5f}, {9.5f, 13.0f, 6.5f}, 0, 25};
    p[Head] = {head, {-6.5f, -5.0f, -5.0f}, {6.5f, 5.0f, 4.0f}, 0, 6};
    p[Nose] = {head, {-3.5f, -5.0f, 4.0f}, {3.5f, 0.0f, 6.0f}, 45, 16};
    p[LeftEar] = {head, {3.5f, 4.0f, 0.0f}, {8.5f, 8.0f, 1.0f}, 52, 25};
    p[RightEar] = {head, {-8.5f, 4.0f, 0.0f}, {-3.5f, 8.0f, 1.0f}, 52, 25};
    const Vec3 lo{-3.0f, -9.0f, -3.0f}, hi{3.0f, 0.0f, 3.0f};
    p[LeftHind] = {{5.5f, 9.0f, -9.0f}, lo, hi, 40, 0};
    p[RightHind] = {{-5.5f, 9.0f, -9.0f}, lo, hi, 40, 0};
    p[LeftFront] = {{5.5f, 9.0f, 9.0f}, lo, hi, 40, 0};
    p[RightFront] = {{-5.5f, 9.0f, 9.0f}, lo, hi, 40, 0};
    return p;
}

// Cub skin (64 x 64), measured from panda_baby.png:
//   head 7x6x5 at (0,0)   ears 3x3x1 at (24,0) and (33,0)   nose 4x2x1 at (24,6)
//   body 9x7x11 at (0,11) (not turned)   legs 3x2x3 at (0,29) (12,29) (0,34) (12,34)
// Sizes and UVs come from the skin; where each box sits is my own design.
std::vector<ModelPart> makeCubParts() {
    const Vec3 head{0.0f, 6.0f, 6.5f};
    std::vector<ModelPart> p(Count);
    p[Body] = {{0.0f, 5.5f, 0.0f}, {-4.5f, -3.5f, -5.5f}, {4.5f, 3.5f, 5.5f}, 0, 11};
    p[Head] = {head, {-3.5f, -3.0f, -2.5f}, {3.5f, 3.0f, 2.5f}, 0, 0};
    p[Nose] = {head, {-2.0f, -2.0f, 2.5f}, {2.0f, 0.0f, 3.5f}, 24, 6};
    p[LeftEar] = {head, {0.5f, 3.0f, -0.5f}, {3.5f, 6.0f, 0.5f}, 24, 0};
    p[RightEar] = {head, {-3.5f, 3.0f, -0.5f}, {-0.5f, 6.0f, 0.5f}, 33, 0};
    const Vec3 lo{-1.5f, -2.0f, -1.5f}, hi{1.5f, 0.0f, 1.5f};
    p[LeftHind] = {{3.0f, 2.0f, -4.0f}, lo, hi, 0, 29};
    p[RightHind] = {{-3.0f, 2.0f, -4.0f}, lo, hi, 12, 29};
    p[LeftFront] = {{3.0f, 2.0f, 4.0f}, lo, hi, 0, 34};
    p[RightFront] = {{-3.0f, 2.0f, 4.0f}, lo, hi, 12, 34};
    return p;
}

// Skins per variant. Worried has no skin of its own: it uses the normal one.
const char* adultSkin(int variant) {
    static const char* names[] = {"panda.png",           "panda_lazy.png",  "panda.png",
                                  "panda_playful.png",   "panda_brown.png", "panda_weak.png",
                                  "panda_aggressive.png"};
    return names[variant];
}

const char* cubSkin(int variant) {
    switch (static_cast<Panda::Variant>(variant)) {
    case Panda::Variant::Lazy:
        return "lazy_panda_baby.png";
    case Panda::Variant::Brown:
        return "brown_panda_baby.png";
    case Panda::Variant::Aggressive:
        return "aggressive_panda_baby.png";
    default:
        return "panda_baby.png";
    }
}

constexpr int VariantCount = static_cast<int>(Panda::Variant::Count);
std::array<std::unique_ptr<SkinModel>, VariantCount> adultModels;
std::array<std::unique_ptr<SkinModel>, VariantCount> cubModels;

std::unique_ptr<SkinModel> load(const char* file, std::vector<ModelPart> parts) {
    const std::string path = std::string("assets/textures/entity/panda/") + file;
    auto skin = std::make_unique<SkinModel>(path, std::move(parts), 1.0f / 16.0f);
    if (!skin->isValid()) {
        std::cerr << "Could not load panda skin '" << path << "'\n";
        return nullptr;
    }
    return skin;
}

} // namespace

namespace PandaModel {

bool initialize() {
    shutdown();
    for (int variant = 0; variant < VariantCount; ++variant) {
        adultModels[static_cast<std::size_t>(variant)] = load(adultSkin(variant), makeAdultParts());
        cubModels[static_cast<std::size_t>(variant)] = load(cubSkin(variant), makeCubParts());
    }
    return adultModels[0] != nullptr;
}

void shutdown() {
    for (auto& model : adultModels)
        model.reset();
    for (auto& model : cubModels)
        model.reset();
}

const SkinModel* get(int variant, bool baby) {
    if (variant < 0 || variant >= VariantCount)
        variant = 0;
    auto& list = baby ? cubModels : adultModels;
    const SkinModel* model = list[static_cast<std::size_t>(variant)].get();
    return model != nullptr ? model : list[0].get(); // missing skin: the normal one
}

} // namespace PandaModel

Panda::Variant Panda::randomVariant() {
    // normal, lazy, worried, playful, brown, weak, aggressive
    static const std::array<int, VariantCount> weights{40, 12, 12, 12, 6, 6, 12};
    std::discrete_distribution<int> pick(weights.begin(), weights.end());
    return static_cast<Variant>(pick(generator()));
}

Panda::Panda(Vec3 feetPosition, bool baby, Variant variant)
    : Entity(feetPosition, 1.3f, 1.25f, variant == Variant::Weak ? 10.0f : 20.0f),
      personality(variant) {
    if (baby)
        startAsBaby();
    yaw = randomRange(-180.0f, 180.0f);
    nextSit = randomRange(8.0f, 20.0f);
    sayTimer = randomRange(6.0f, 16.0f);
}

void Panda::say() {
    if (sitTimer > 0.0f && chance(0.5f)) {
        pendingSounds.push_back(MobSound::PandaNoseBreath);
        return;
    }
    switch (personality) {
    case Variant::Worried:
        pendingSounds.push_back(MobSound::PandaWorriedSay);
        break;
    case Variant::Aggressive:
        pendingSounds.push_back(MobSound::PandaAggressiveSay);
        break;
    case Variant::Playful:
        pendingSounds.push_back(chance(0.5f) ? MobSound::PandaPant : MobSound::PandaSay);
        break;
    default:
        pendingSounds.push_back(MobSound::PandaSay);
        break;
    }
}

void Panda::onHurt(bool died) {
    const bool byPlayer = hurtByPlayerStamp != seenHurtStamp;
    seenHurtStamp = hurtByPlayerStamp;
    sitTimer = 0.0f;
    sneezeTimer = 0.0f;
    rollTimer = 0.0f;
    if (died) {
        pendingSounds.push_back(MobSound::PandaDeath);
        if (!isBaby())
            bambooDrop = static_cast<int>(randomRange(0.0f, 2.99f));
        return;
    }
    pendingSounds.push_back(MobSound::PandaHurt);
    if (personality == Variant::Aggressive && !isBaby() && byPlayer) {
        angerTimer = 20.0f;
        return;
    }
    const float angle = randomRange(0.0f, 6.2831853f);
    fleeDirection = {std::cos(angle), 0.0f, std::sin(angle)};
    fleeTimer = 4.0f;
}

bool Panda::attackPlayer(Vec3 playerPosition) {
    if (isBaby() || dying || dead || angerTimer <= 0.0f || attackCooldown > 0.0f)
        return false;
    const float dx =
        std::max(0.0f, std::abs(position.x - playerPosition.x) - (width + Player::Width) * 0.5f);
    const float dz =
        std::max(0.0f, std::abs(position.z - playerPosition.z) - (width + Player::Width) * 0.5f);
    const float verticalGap = std::max({0.0f, playerPosition.y - (position.y + height),
                                        position.y - (playerPosition.y + Player::Height)});
    if (dx * dx + dz * dz > AttackReach * AttackReach || verticalGap > 0.5f)
        return false;
    attackCooldown = 1.2f;
    pendingSounds.push_back(MobSound::PandaBite);
    return true;
}

void Panda::update(World& world, Vec3 playerPosition, float deltaTime) {
    const float dxToPlayer = playerPosition.x - position.x;
    const float dzToPlayer = playerPosition.z - position.z;
    const float distance = std::sqrt(dxToPlayer * dxToPlayer + dzToPlayer * dzToPlayer);
    if (distance > 100.0f) {
        dead = true;
        return;
    }
    if (dying) {
        velocity.x = velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    advanceGrowth(deltaTime);
    fleeTimer = std::max(0.0f, fleeTimer - deltaTime);
    sitTimer = std::max(0.0f, sitTimer - deltaTime);
    angerTimer = std::max(0.0f, angerTimer - deltaTime);
    attackCooldown = std::max(0.0f, attackCooldown - deltaTime);
    rollTimer = std::max(0.0f, rollTimer - deltaTime);
    if (angerTimer > 0.0f && distance > 28.0f)
        angerTimer = 0.0f;

    // Sneezing: freezes for a moment; a cub may drop a slime ball.
    if (sneezeTimer > 0.0f) {
        sneezeTimer = std::max(0.0f, sneezeTimer - deltaTime);
        if (!sneezeFired && sneezeTimer <= 0.4f) {
            sneezeFired = true;
            pendingSounds.push_back(MobSound::PandaSneeze);
            if (isBaby() && chance(0.2f)) {
                ItemStack slime;
                slime.craftItem = CraftItem::SlimeBall;
                slime.count = 1;
                pendingDrops.push_back(slime);
            }
        }
    } else if (grounded && rollTimer <= 0.0f && angerTimer <= 0.0f) {
        const float rate = isBaby()                       ? 1.0f / 45.0f
                           : personality == Variant::Weak ? 1.0f / 30.0f
                                                          : 1.0f / 160.0f;
        if (chance(rate * deltaTime)) {
            sneezeTimer = SneezeSeconds;
            sneezeFired = false;
            sitTimer = 0.0f;
            pendingSounds.push_back(MobSound::PandaPreSneeze);
        }
    }
    const bool sneezing = sneezeTimer > 0.0f;

    Vec3 direction{0.0f, 0.0f, 0.0f};
    float speed = personality == Variant::Lazy ? 0.5f : 0.9f;
    bool chasing = false;
    if (sneezing) {
        // stand still
    } else if (angerTimer > 0.0f) {
        chasing = true;
        speed = 4.2f;
        if (distance > HoldDistance)
            direction = {dxToPlayer / distance, 0.0f, dzToPlayer / distance};
    } else if (fleeTimer > 0.0f) {
        direction = fleeDirection;
        speed = 3.0f;
    } else if (holdsBamboo && distance < 10.0f && personality != Variant::Worried) {
        sitTimer = 0.0f;
        if (distance > 2.5f)
            direction = {dxToPlayer / distance, 0.0f, dzToPlayer / distance};
        speed = 1.8f;
    } else if (personality == Variant::Worried && distance < 7.0f) {
        sitTimer = 0.0f;
        direction = {-dxToPlayer / std::max(distance, 0.1f), 0.0f,
                     -dzToPlayer / std::max(distance, 0.1f)};
        speed = 2.4f;
    } else if (rollTimer > 0.0f) {
        direction = {std::sin(yaw / 57.29577951f), 0.0f, std::cos(yaw / 57.29577951f)};
        speed = 1.6f;
    } else if (sitTimer <= 0.0f) {
        nextSit -= deltaTime;
        if (nextSit <= 0.0f && grounded) {
            sitTimer = randomRange(6.0f, 14.0f) * (personality == Variant::Lazy ? 2.0f : 1.0f);
            nextSit = randomRange(12.0f, 30.0f) * (personality == Variant::Lazy ? 0.5f : 1.0f);
        } else if (grounded && chance((personality == Variant::Playful ? 1.0f / 25.0f
                                       : isBaby()                      ? 1.0f / 90.0f
                                                                       : 0.0f) *
                                      deltaTime)) {
            rollTimer = RollSeconds;
            velocity.y = 5.0f;
        } else {
            direction = wander.update(deltaTime);
        }
    }

    const bool moving = direction.x != 0.0f || direction.z != 0.0f;
    velocity.x = direction.x * speed;
    velocity.z = direction.z * speed;
    if (moving && grounded && collidedHorizontally)
        velocity.y = 8.5f;
    Vec3 facing = direction;
    if (chasing && !moving)
        facing = {dxToPlayer, 0.0f, dzToPlayer};
    if (facing.x != 0.0f || facing.z != 0.0f) {
        const float target = std::atan2(facing.x, facing.z) * 57.29577951f;
        const float maxTurn = 240.0f * deltaTime;
        yaw = wrapDegrees(yaw + std::clamp(wrapDegrees(target - yaw), -maxTurn, maxTurn));
    }
    if (moving)
        walkPhase += speed * deltaTime * 2.4f;
    EntityPhysics::step(world, *this, deltaTime);

    const float blend = std::min(1.0f, 6.0f * deltaTime);
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * blend;
    sitBlend += ((sitTimer > 0.0f ? 1.0f : 0.0f) - sitBlend) * blend;
    chewPhase += deltaTime * 9.0f;

    // Sounds: footsteps, chewing while sitting, now and then a voice.
    const int stepIndex = static_cast<int>(walkPhase / Pi);
    if (stepIndex != lastStepIndex) {
        lastStepIndex = stepIndex;
        if (grounded && moving)
            pendingSounds.push_back(MobSound::PandaStep);
    }
    if (sitBlend > 0.8f) {
        eatTimer -= deltaTime;
        if (eatTimer <= 0.0f) {
            eatTimer = randomRange(0.9f, 1.4f);
            pendingSounds.push_back(MobSound::PandaEat);
        }
    }
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        sayTimer = isBaby() ? randomRange(6.0f, 14.0f) : randomRange(12.0f, 28.0f);
        say();
    }
}

void Panda::draw(GLuint shaderProgram) const {
    const SkinModel* skin = PandaModel::get(static_cast<int>(personality), isBaby());
    if (skin == nullptr)
        return;
    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    const float s = sitBlend;
    const bool running = angerTimer > 0.0f || fleeTimer > 0.0f;
    const float swing = std::sin(walkPhase) * (running ? 40.0f : 30.0f) * walkBlend;
    float chew = std::sin(chewPhase) * 6.0f * s;
    // Sneeze: the head goes back during the build-up, then snaps forward.
    float sneeze = 0.0f;
    if (sneezeTimer > 0.4f) {
        sneeze = -22.0f * (1.0f - (sneezeTimer - 0.4f) / (SneezeSeconds - 0.4f));
    } else if (sneezeTimer > 0.0f) {
        sneeze = 18.0f * (sneezeTimer / 0.4f);
    }

    std::array<float, Count> angles{};
    std::array<Vec3, Count> offsets{}; // skin pixels
    float bodyPitch = 0.0f;
    if (rollTimer > 0.0f)
        bodyPitch = 360.0f * (1.0f - rollTimer / RollSeconds);

    if (!isBaby()) {
        angles[Body] = 90.0f - 70.0f * s; // lying on its belly -> sitting upright
        for (int part : {Head, Nose, LeftEar, RightEar}) {
            angles[part] = chew + sneeze;
            offsets[part] = {0.0f, 15.5f * s, -12.0f * s};
        }
        angles[LeftHind] = swing * (1.0f - s) - 90.0f * s;
        angles[RightHind] = -swing * (1.0f - s) - 90.0f * s;
        angles[LeftFront] = -swing * (1.0f - s) - 60.0f * s;
        angles[RightFront] = swing * (1.0f - s) - 60.0f * s;
        offsets[LeftHind] = offsets[RightHind] = {0.0f, -6.0f * s, 7.0f * s};
        offsets[LeftFront] = offsets[RightFront] = {0.0f, 9.0f * s, -2.0f * s};
    } else {
        angles[Body] = -45.0f * s;
        offsets[Body] = {0.0f, 1.0f * s, 0.0f};
        for (int part : {Head, Nose, LeftEar, RightEar}) {
            angles[part] = chew + sneeze;
            offsets[part] = {0.0f, 6.0f * s, -4.0f * s};
        }
        angles[LeftHind] = swing * (1.0f - s) - 80.0f * s;
        angles[RightHind] = -swing * (1.0f - s) - 80.0f * s;
        angles[LeftFront] = -swing * (1.0f - s) - 20.0f * s;
        angles[RightFront] = swing * (1.0f - s) - 20.0f * s;
        offsets[LeftHind] = offsets[RightHind] = {0.0f, -0.5f * s, 1.5f * s};
        offsets[LeftFront] = offsets[RightFront] = {0.0f, 3.0f * s, -2.0f * s};
    }
    // The cub model is already small: it grows from 100% to 120% while it matures.
    const float scale = isBaby() ? 1.0f + 0.4f * (modelScale() - 0.5f) : modelScale();
    skin->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll, nullptr,
               nullptr, bodyPitch, Vec3{0.0f, 0.6f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
               Vec3{scale, scale, scale}, Vec3{1.0f, 0.1f, 0.1f}, offsets.data());
}
