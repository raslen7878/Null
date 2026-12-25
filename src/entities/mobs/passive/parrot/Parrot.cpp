#include "entities/mobs/passive/parrot/Parrot.hpp"

#include "World.hpp"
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
constexpr float Gravity = 24.0f; // same as EntityPhysics: used to hold a flying parrot up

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
    while (angle > 180.0f) angle -= 360.0f;
    while (angle < -180.0f) angle += 360.0f;
    return angle;
}

// Height of the ground below p (the top of the first solid block), or p.y - 16 over a drop.
float groundBelow(const World& world, Vec3 p) {
    const int x = static_cast<int>(std::floor(p.x));
    const int z = static_cast<int>(std::floor(p.z));
    const int top = static_cast<int>(std::floor(p.y));
    for (int y = top; y > top - 16; --y) {
        if (world.isSolidAtBlock(x, y, z)) return static_cast<float>(y) + 1.0f;
    }
    return p.y - 16.0f;
}

// What a parrot says when it copies a mob.
bool mimicSound(MobType type, MobSound& sound) {
    switch (type) {
    case MobType::Zombie:   sound = MobSound::ZombieSay; return true;
    case MobType::Skeleton: sound = MobSound::SkeletonSay; return true;
    case MobType::Spider:   sound = MobSound::SpiderSay; return true;
    case MobType::Creeper:  sound = MobSound::CreeperFuse; return true;
    case MobType::Phantom:  sound = MobSound::PhantomIdle; return true;
    case MobType::Enderman: sound = MobSound::EndermanIdle; return true;
    case MobType::Slime:    sound = MobSound::SlimeSmall; return true;
    case MobType::Creaking: sound = MobSound::ParrotImitateCreaking; return true;
    default: return false;
    }
}

enum Part {
    Body, Tail, LeftWing, RightWing, Head, Crest, Beak1, Beak2, Feather, LeftLeg, RightLeg,
    PartCount
};

// Vanilla parrot (skin 32 x 32) converted with (x, y, z) -> (x, 24 - y, -z): y up, front = +z.
// Boxes and skin positions are measured on the skin (checked against parrot_red_blue.png):
//   head 2x3x2 (2,2)   crest 2x1x4 (10,0)   beaks 1x2x1 (11,7) and (16,7)   feather 0x5x4 (2,18)
//   body 3x6x3 (2,8)   tail 3x4x1 (22,1)   wings 1x5x3 (19,8)   legs 1x2x1 (14,18)
// The head parts follow the head (parent).
std::vector<ModelPart> makeParts() {
    std::vector<ModelPart> p(PartCount);
    const Vec3 headPivot{0.0f, 8.31f, 2.76f};
    p[Body] = {{0.0f, 7.5f, 3.0f}, {-1.5f, -6.0f, -1.5f}, {1.5f, 0.0f, 1.5f}, 2, 8};
    p[Tail] = {{0.0f, 2.93f, -1.16f}, {-1.5f, -3.0f, 0.0f}, {1.5f, 1.0f, 1.0f}, 22, 1};
    p[LeftWing] = {{1.5f, 7.06f, 2.76f}, {-0.5f, -5.0f, -1.5f}, {0.5f, 0.0f, 1.5f}, 19, 8};
    p[RightWing] = {{-1.5f, 7.06f, 2.76f}, {-0.5f, -5.0f, -1.5f}, {0.5f, 0.0f, 1.5f}, 19, 8};
    p[Head] = {headPivot, {-1.0f, -1.5f, -1.0f}, {1.0f, 1.5f, 1.0f}, 2, 2};
    p[Crest] = {{0.0f, 10.31f, 3.76f}, {-1.0f, -0.5f, -2.0f}, {1.0f, 0.5f, 2.0f}, 10, 0};
    p[Beak1] = {{0.0f, 8.81f, 4.26f}, {-0.5f, -1.0f, -0.5f}, {0.5f, 1.0f, 0.5f}, 11, 7};
    p[Beak2] = {{0.0f, 10.06f, 5.21f}, {-0.5f, -2.0f, -0.5f}, {0.5f, 0.0f, 0.5f}, 16, 7};
    p[Feather] = {{0.0f, 10.46f, 2.61f}, {0.0f, -1.0f, -2.0f}, {0.0f, 4.0f, 2.0f}, 2, 18};
    for (int child : {Crest, Beak1, Beak2, Feather}) p[child].parent = Head;
    p[LeftLeg] = {{1.0f, 2.0f, 1.05f}, {-0.5f, -2.0f, -0.5f}, {0.5f, 0.0f, 0.5f}, 14, 18};
    p[RightLeg] = {{-1.0f, 2.0f, 1.05f}, {-0.5f, -2.0f, -0.5f}, {0.5f, 0.0f, 0.5f}, 14, 18};
    return p;
}

const char* skinName(int variant) {
    static const char* names[] = {"parrot_red_blue.png", "parrot_blue.png", "parrot_green.png",
                                  "parrot_yellow_blue.png", "parrot_grey.png"};
    return names[variant];
}

std::array<std::unique_ptr<SkinModel>, static_cast<std::size_t>(Parrot::Variant::Count)> models;

} // namespace

namespace ParrotModel {

bool initialize() {
    shutdown();
    for (std::size_t variant = 0; variant < models.size(); ++variant) {
        const std::string path =
            std::string("assets/textures/entity/parrot/") + skinName(static_cast<int>(variant));
        auto skin = std::make_unique<SkinModel>(path, makeParts(), 1.0f / 16.0f);
        if (skin->isValid()) {
            models[variant] = std::move(skin);
        } else {
            std::cerr << "Could not load parrot skin '" << path << "'\n";
        }
    }
    return models[0] != nullptr;
}

void shutdown() {
    for (auto& model : models) model.reset();
}

const SkinModel* get(int variant) {
    if (variant < 0 || variant >= static_cast<int>(models.size())) variant = 0;
    const SkinModel* model = models[static_cast<std::size_t>(variant)].get();
    return model != nullptr ? model : models[0].get();
}

} // namespace ParrotModel

Parrot::Variant Parrot::randomVariant() {
    return static_cast<Variant>(
        std::uniform_int_distribution<int>(0, static_cast<int>(Variant::Count) - 1)(generator()));
}

bool Parrot::isSeed(CraftItem item) {
    return item == CraftItem::WheatSeeds || item == CraftItem::BeetrootSeeds ||
           item == CraftItem::MelonSeeds || item == CraftItem::PumpkinSeeds;
}

Parrot::Parrot(Vec3 feetPosition, Variant variantKind)
    : Entity(feetPosition, 0.5f, 0.9f, 6.0f), variant(variantKind) {
    yaw = randomRange(-180.0f, 180.0f);
    heading = randomRange(0.0f, 2.0f * Pi);
    flying = chance(0.7f);
    sayTimer = randomRange(4.0f, 12.0f);
}

bool Parrot::feedSeed() {
    if (tamed || dying || dead) return false;
    pendingSounds.push_back(MobSound::ParrotEat);
    if (chance(1.0f / 3.0f)) {
        tamed = true;
        heartBurst = 7;
    }
    return true;
}

void Parrot::poison() {
    if (dying || dead) return;
    pendingSounds.push_back(MobSound::ParrotEat);
    hurt(1000.0f, Vec3{0.0f, 2.0f, 0.0f});
}

void Parrot::onHurt(bool died) {
    perched = false;
    perchCooldown = 8.0f;
    if (died) {
        pendingSounds.push_back(MobSound::ParrotDeath);
        ItemStack feather;
        feather.craftItem = CraftItem::Feather;
        feather.count = 1 + (chance(0.5f) ? 1 : 0);
        pendingDrops.push_back(feather);
        return;
    }
    pendingSounds.push_back(MobSound::ParrotHurt);
    flying = true;
    modeTimer = randomRange(5.0f, 10.0f);
    heading = randomRange(0.0f, 2.0f * Pi);
}

void Parrot::say() {
    MobSound sound{};
    if (mimic != MobType::Unknown && chance(0.85f) && mimicSound(mimic, sound)) {
        pendingSounds.push_back(sound);
    } else {
        pendingSounds.push_back(MobSound::ParrotSay);
    }
}

// Where a perched parrot sits: by the player's right shoulder (the camera looks along
// (cos yaw, sin yaw), so the right-hand side is (-sin yaw, cos yaw)).
Vec3 Parrot::shoulderPosition(Vec3 playerFeet) const {
    const float angle = playerYaw * Pi / 180.0f;
    return {playerFeet.x - std::sin(angle) * 0.4f, playerFeet.y + 1.3f,
            playerFeet.z + std::cos(angle) * 0.4f};
}

void Parrot::update(World& world, Vec3 playerPosition, float deltaTime) {
    const float dxToPlayer = playerPosition.x - position.x;
    const float dzToPlayer = playerPosition.z - position.z;
    const float horizontalToPlayer = std::sqrt(dxToPlayer * dxToPlayer + dzToPlayer * dzToPlayer);
    if (!tamed && horizontalToPlayer > 100.0f) {
        dead = true;
        return;
    }
    if (dying) {
        velocity.x = velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    perchCooldown = std::max(0.0f, perchCooldown - deltaTime);
    if (haveLastPlayer && deltaTime > 0.0f) {
        // how fast the player moves: a tamed parrot flies with him instead of trailing behind
        Vec3 raw{(playerPosition.x - lastPlayerPosition.x) / deltaTime,
                 (playerPosition.y - lastPlayerPosition.y) / deltaTime,
                 (playerPosition.z - lastPlayerPosition.z) / deltaTime};
        const float rawSpeed = std::sqrt(raw.x * raw.x + raw.y * raw.y + raw.z * raw.z);
        if (rawSpeed > 14.0f) raw = {0.0f, 0.0f, 0.0f}; // a teleport is not movement
        const float blend = std::min(1.0f, deltaTime * 12.0f);
        playerVelocity.x += (raw.x - playerVelocity.x) * blend;
        playerVelocity.y += (raw.y - playerVelocity.y) * blend;
        playerVelocity.z += (raw.z - playerVelocity.z) * blend;
    }
    lastPlayerPosition = playerPosition;
    haveLastPlayer = true;
    sneakHeld = playerSneaking ? sneakHeld + deltaTime : 0.0f;
    const Vec3 shoulder = shoulderPosition(playerPosition);

    // A tamed parrot far away comes back to its player.
    if (tamed && !perched && horizontalToPlayer > 24.0f) {
        position = shoulder;
        velocity = {0.0f, 0.0f, 0.0f};
    }

    if (perched) {
        // Sitting on the shoulder: it moves with the player. Sneaking sends it flying.
        position = shoulder;
        velocity = {0.0f, 0.0f, 0.0f};
        yaw = 90.0f - playerYaw;
        if (sneakHeld > 0.3f) {
            perched = false;
            perchCooldown = 6.0f;
            flying = true;
            velocity.y = 3.0f;
        }
    } else {
        Vec3 direction{0.0f, 0.0f, 0.0f};
        float speed = 0.0f;
        float climb = 0.0f;
        bool hold = false; // true: hold the parrot up against gravity

        if (tamed) {
            const float dy = shoulder.y - position.y;
            const float dx = shoulder.x - position.x;
            const float dz = shoulder.z - position.z;
            const float horizontal = std::sqrt(dx * dx + dz * dz);
            const float distance = std::sqrt(horizontal * horizontal + dy * dy);
            flying = true;
            hold = true;
            if (distance < 0.5f && perchCooldown <= 0.0f && !playerSneaking) {
                perched = true;
            } else {
                // the player's own speed plus a pull towards the shoulder
                const float wantX = playerVelocity.x + dx * 3.0f;
                const float wantZ = playerVelocity.z + dz * 3.0f;
                const float want = std::sqrt(wantX * wantX + wantZ * wantZ);
                if (want > 0.02f) {
                    direction = {wantX / want, 0.0f, wantZ / want};
                    speed = std::min(6.5f, want);
                }
            }
            climb = std::clamp(playerVelocity.y + dy * 3.0f, -4.0f, 4.0f);
        } else {
            modeTimer -= deltaTime;
            if (modeTimer <= 0.0f) {
                flying = !flying;
                modeTimer = flying ? randomRange(8.0f, 20.0f) : randomRange(4.0f, 10.0f);
                targetHeight = randomRange(2.0f, 5.0f);
                heading = randomRange(0.0f, 2.0f * Pi);
            }
            if (flying) {
                hold = true;
                headingTimer -= deltaTime;
                if (headingTimer <= 0.0f) {
                    heading += randomRange(-1.2f, 1.2f);
                    headingTimer = randomRange(2.0f, 5.0f);
                }
                if (collidedHorizontally) heading += Pi + randomRange(-0.8f, 0.8f);
                direction = {std::sin(heading), 0.0f, std::cos(heading)};
                speed = 2.2f;
                const float wanted = groundBelow(world, position) + targetHeight;
                climb = std::clamp((wanted - position.y) * 1.2f, -1.5f, 1.5f);
                if (grounded) climb = 2.5f;
            } else if (!grounded) {
                hold = true; // fluttering down to the ground
                direction = {std::sin(heading), 0.0f, std::cos(heading)};
                speed = 0.6f;
                climb = -2.0f;
            } else {
                direction = wander.update(deltaTime);
                speed = 0.8f;
                if (collidedHorizontally) wander.turnAround();
            }
        }

        if (perched) {
            velocity = {0.0f, 0.0f, 0.0f};
        } else {
            velocity.x = direction.x * speed;
            velocity.z = direction.z * speed;
            if (hold) velocity.y = climb + Gravity * std::min(deltaTime, 0.05f);
            if (direction.x != 0.0f || direction.z != 0.0f) {
                const float target = std::atan2(direction.x, direction.z) * 57.29577951f;
                const float maxTurn = 300.0f * deltaTime;
                yaw = wrapDegrees(yaw + std::clamp(wrapDegrees(target - yaw), -maxTurn, maxTurn));
            }
            EntityPhysics::step(world, *this, deltaTime);
        }
    }

    // animation phases and sounds
    const bool airborne = !perched && !grounded;
    if (airborne) {
        flapPhase += deltaTime * 22.0f;
        flapSound -= deltaTime;
        if (flapSound <= 0.0f) {
            flapSound = randomRange(0.7f, 1.1f);
            pendingSounds.push_back(MobSound::ParrotFly);
        }
    } else if (!perched && (velocity.x != 0.0f || velocity.z != 0.0f)) {
        walkPhase += deltaTime * 7.0f;
        const int stepIndex = static_cast<int>(walkPhase / Pi);
        if (stepIndex != lastStepIndex) {
            lastStepIndex = stepIndex;
            pendingSounds.push_back(MobSound::ParrotStep);
        }
    }
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        sayTimer = mimic != MobType::Unknown ? randomRange(3.0f, 8.0f) : randomRange(6.0f, 16.0f);
        say();
    }
}

void Parrot::draw(GLuint shaderProgram) const {
    const SkinModel* skin = ParrotModel::get(static_cast<int>(variant));
    if (skin == nullptr) return;
    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    const bool airborne = !perched && !grounded && !dying;
    const float walking = (!perched && grounded) ? std::sin(walkPhase) : 0.0f;

    std::array<float, PartCount> angles{};
    std::array<float, PartCount> rolls{};
    angles[Body] = 28.3f;
    angles[Tail] = 58.2f;
    angles[LeftWing] = -40.0f;
    angles[RightWing] = -40.0f;
    angles[Feather] = -12.7f;
    angles[LeftLeg] = walking * 25.0f;
    angles[RightLeg] = -walking * 25.0f;
    float bodyPitch = 0.0f;
    if (airborne) {
        // flying: nearly horizontal, wings out and beating, legs tucked
        const float flap = std::sin(flapPhase);
        bodyPitch = 50.0f;
        angles[Head] = -35.0f;
        angles[Tail] = 30.0f;
        angles[LeftWing] = -10.0f;
        angles[RightWing] = -10.0f;
        rolls[LeftWing] = 45.0f + 40.0f * flap;
        rolls[RightWing] = -(45.0f + 40.0f * flap);
        angles[LeftLeg] = 50.0f;
        angles[RightLeg] = 50.0f;
    } else {
        rolls[LeftWing] = 5.0f;
        rolls[RightWing] = -5.0f;
        angles[Head] = perched ? std::sin(walkPhase * 0.3f + flapPhase * 0.05f) * 4.0f : 0.0f;
    }
    skin->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll, nullptr,
               rolls.data(), bodyPitch, Vec3{0.0f, 0.45f, 0.15f}, Vec3{0.0f, 0.0f, 0.0f});
}
