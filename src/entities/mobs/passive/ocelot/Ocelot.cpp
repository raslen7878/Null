#include "entities/mobs/passive/ocelot/Ocelot.hpp"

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

std::mt19937& generator() {
    static std::mt19937 engine{std::random_device{}()};
    return engine;
}

float randomRange(float low, float high) {
    return std::uniform_real_distribution<float>(low, high)(generator());
}

float wrapDegrees(float angle) {
    while (angle > 180.0f) angle -= 360.0f;
    while (angle < -180.0f) angle += 360.0f;
    return angle;
}

enum Part {
    Body, Head, Nose, RightEar, LeftEar,
    BackRightLeg, BackLeftLeg, FrontRightLeg, FrontLeftLeg,
    Tail1, Tail2, PartCount
};

// Adult (64 x 32), vanilla layout converted with (x, y, z) -> (x, 24 - y, -z): y up, front
// = +z. The body box is stored upright and turned by 90 degrees when drawn.
//   head 5x5x5 at (0,0)  nose 3x2x2 at (0,24)  ears 1x1x2 at (0,10) and (6,10)
//   body 4x16x6 at (20,0)  tails 1x8x1 at (0,15) and (4,15)
//   back legs 2x6x2 at (8,13)  front legs 2x10x2 at (40,0)
std::vector<ModelPart> makeAdultParts() {
    const Vec3 head{0.0f, 9.0f, 9.0f};
    const Vec3 tailLo{-0.5f, -8.0f, -1.0f}, tailHi{0.5f, 0.0f, 0.0f};
    std::vector<ModelPart> p(PartCount);
    p[Body] = {{0.0f, 12.0f, 10.0f}, {-2.0f, -19.0f, 2.0f}, {2.0f, -3.0f, 8.0f}, 20, 0};
    p[Head] = {head, {-2.5f, -2.5f, -2.0f}, {2.5f, 2.5f, 3.0f}, 0, 0};
    p[Nose] = {head, {-1.5f, -2.0f, 2.0f}, {1.5f, 0.0f, 4.0f}, 0, 24};
    p[RightEar] = {head, {-2.0f, 2.0f, -2.0f}, {-1.0f, 3.0f, 0.0f}, 0, 10};
    p[LeftEar] = {head, {1.0f, 2.0f, -2.0f}, {2.0f, 3.0f, 0.0f}, 6, 10};
    const Vec3 backLo{-1.0f, -6.0f, -3.0f}, backHi{1.0f, 0.0f, -1.0f};
    p[BackRightLeg] = {{-1.1f, 6.0f, -5.0f}, backLo, backHi, 8, 13};
    p[BackLeftLeg] = {{1.1f, 6.0f, -5.0f}, backLo, backHi, 8, 13};
    const Vec3 frontLo{-1.0f, -10.0f, -2.0f}, frontHi{1.0f, 0.0f, 0.0f};
    p[FrontRightLeg] = {{-1.2f, 9.9f, 5.0f}, frontLo, frontHi, 40, 0};
    p[FrontLeftLeg] = {{1.2f, 9.9f, 5.0f}, frontLo, frontHi, 40, 0};
    p[Tail1] = {{0.0f, 9.0f, -8.0f}, tailLo, tailHi, 0, 15};
    p[Tail2] = {{0.0f, 4.0f, -14.0f}, tailLo, tailHi, 4, 15};
    return p;
}

// Cub (32 x 32), measured from ocelot_baby.png:
//   head 5x4x4 at (0,0)  nose 3x2x1 at (18,3)  ears 1x1x2 at (18,0) and (24,0)
//   body 4x3x7 at (0,8) (not turned)  legs 1x2x2 at (12,18) (18,18) (12,22) (18,22)
//   tail 1x1x5 at (0,18), lying along the back
// Sizes and UVs come from the skin; where each box sits is my own design. Same part order
// as the adult, without the second tail.
std::vector<ModelPart> makeCubParts() {
    const Vec3 head{0.0f, 5.0f, 4.5f};
    std::vector<ModelPart> p(PartCount - 1);
    p[Body] = {{0.0f, 3.5f, 0.0f}, {-2.0f, -1.5f, -3.5f}, {2.0f, 1.5f, 3.5f}, 0, 8};
    p[Head] = {head, {-2.5f, -2.0f, -2.0f}, {2.5f, 2.0f, 2.0f}, 0, 0};
    p[Nose] = {head, {-1.5f, -1.5f, 2.0f}, {1.5f, 0.5f, 3.0f}, 18, 3};
    p[RightEar] = {head, {-2.0f, 2.0f, -1.0f}, {-1.0f, 3.0f, 1.0f}, 18, 0};
    p[LeftEar] = {head, {1.0f, 2.0f, -1.0f}, {2.0f, 3.0f, 1.0f}, 24, 0};
    const Vec3 lo{-0.5f, -2.0f, -1.0f}, hi{0.5f, 0.0f, 1.0f};
    p[BackRightLeg] = {{-1.5f, 2.0f, -2.5f}, lo, hi, 12, 18};
    p[BackLeftLeg] = {{1.5f, 2.0f, -2.5f}, lo, hi, 18, 18};
    p[FrontRightLeg] = {{-1.5f, 2.0f, 2.5f}, lo, hi, 12, 22};
    p[FrontLeftLeg] = {{1.5f, 2.0f, 2.5f}, lo, hi, 18, 22};
    p[Tail1] = {{0.0f, 4.5f, -3.5f}, {-0.5f, -0.5f, -5.0f}, {0.5f, 0.5f, 0.0f}, 0, 18};
    return p;
}

std::unique_ptr<SkinModel> adultModel;
std::unique_ptr<SkinModel> cubModel;

std::unique_ptr<SkinModel> load(const char* file, std::vector<ModelPart> parts) {
    const std::string path = std::string("assets/textures/entity/cat/") + file;
    auto skin = std::make_unique<SkinModel>(path, std::move(parts), 1.0f / 16.0f);
    if (!skin->isValid()) {
        std::cerr << "Could not load ocelot skin '" << path << "'\n";
        return nullptr;
    }
    return skin;
}

} // namespace

namespace OcelotModel {

bool initialize() {
    shutdown();
    adultModel = load("ocelot.png", makeAdultParts());
    cubModel = load("ocelot_baby.png", makeCubParts());
    return adultModel != nullptr;
}

void shutdown() {
    adultModel.reset();
    cubModel.reset();
}

const SkinModel* get(bool baby) {
    const SkinModel* model = baby ? cubModel.get() : adultModel.get();
    return model != nullptr ? model : adultModel.get();
}

} // namespace OcelotModel

Ocelot::Ocelot(Vec3 feetPosition, bool baby) : Entity(feetPosition, 0.6f, 0.7f, 10.0f) {
    if (baby) startAsBaby();
    yaw = randomRange(-180.0f, 180.0f);
}

void Ocelot::tryTrust() {
    if (trusted) return;
    if (std::uniform_int_distribution<int>(0, 2)(generator()) == 0) {
        trusted = true;
        heartBurst = 7;
        fleeTimer = 0.0f;
    }
}

void Ocelot::onHurt(bool died) {
    if (died) {   // OCELOT_SOUNDS
        pendingSounds.push_back(MobSound::OcelotDeath);
        return;
    }
    pendingSounds.push_back(MobSound::OcelotHurt);
    const float angle = randomRange(0.0f, 6.2831853f);
    fleeDirection = {std::cos(angle), 0.0f, std::sin(angle)};
    fleeTimer = 4.0f;
}

void Ocelot::update(World& world, Vec3 playerPosition, float deltaTime) {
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
    biteCooldown = std::max(0.0f, biteCooldown - deltaTime);
    hissTimer = std::max(0.0f, hissTimer - deltaTime);   // OCELOT_SOUNDS
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        sayTimer = isBaby() ? randomRange(6.0f, 14.0f) : randomRange(10.0f, 26.0f);
        pendingSounds.push_back(MobSound::OcelotSay);
    }

    Vec3 direction{0.0f, 0.0f, 0.0f};
    float speed = 1.2f;
    const bool preyValid = prey != nullptr && !prey->dying && !prey->dead && !isBaby();
    float preyDistance = 0.0f;
    Vec3 toPrey{0.0f, 0.0f, 0.0f};
    if (preyValid) {
        toPrey = {prey->position.x - position.x, 0.0f, prey->position.z - position.z};
        preyDistance = std::sqrt(toPrey.x * toPrey.x + toPrey.z * toPrey.z);
    }

    if (fleeTimer > 0.0f) {
        direction = fleeDirection;
        speed = 4.8f;
    } else if (!trusted && distance < 8.0f) {
        // A wild ocelot keeps away from the player.
        if (hissTimer <= 0.0f) {
            hissTimer = 6.0f;
            pendingSounds.push_back(MobSound::OcelotHiss);
        }
        direction = {-dxToPlayer / std::max(distance, 0.1f), 0.0f, -dzToPlayer / std::max(distance, 0.1f)};
        speed = 4.8f;
    } else if (preyValid && preyDistance < 12.0f) {
        if (preyDistance > 1.1f) direction = {toPrey.x / preyDistance, 0.0f, toPrey.z / preyDistance};
        speed = 4.6f;
        if (preyDistance < 1.6f && biteCooldown <= 0.0f) {
            biteCooldown = 1.0f;
            prey->hurt(3.0f, Vec3{toPrey.x * 2.0f, 2.0f, toPrey.z * 2.0f});
        }
    } else if (trusted && playerHoldsFish && distance < 12.0f) {
        if (distance > 2.5f) direction = {dxToPlayer / distance, 0.0f, dzToPlayer / distance};
        speed = 2.4f;
    } else {
        direction = wander.update(deltaTime);
    }

    const bool moving = direction.x != 0.0f || direction.z != 0.0f;
    velocity.x = direction.x * speed;
    velocity.z = direction.z * speed;
    if (moving && grounded && collidedHorizontally) velocity.y = 8.5f;
    Vec3 facing = direction;
    if (!moving && preyValid && preyDistance < 1.6f) facing = toPrey;
    if (facing.x != 0.0f || facing.z != 0.0f) {
        const float target = std::atan2(facing.x, facing.z) * 57.29577951f;
        const float maxTurn = 300.0f * deltaTime;
        yaw = wrapDegrees(yaw + std::clamp(wrapDegrees(target - yaw), -maxTurn, maxTurn));
    }
    if (moving) walkPhase += speed * deltaTime * 2.6f;
    EntityPhysics::step(world, *this, deltaTime);
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 8.0f * deltaTime);
}

void Ocelot::draw(GLuint shaderProgram) const {
    const SkinModel* skin = OcelotModel::get(isBaby());
    if (skin == nullptr) return;
    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    const bool running = fleeTimer > 0.0f || (!trusted && !isBaby());
    const float swing = std::sin(walkPhase) * (running ? 45.0f : 32.0f) * walkBlend;

    std::array<float, PartCount> angles{};
    if (!isBaby()) angles[Body] = 90.0f;
    angles[FrontLeftLeg] = swing;
    angles[BackRightLeg] = swing;
    angles[FrontRightLeg] = -swing;
    angles[BackLeftLeg] = -swing;
    angles[Tail1] = isBaby() ? 0.0f : 51.6f + std::sin(walkPhase * 0.5f) * 6.0f * walkBlend;
    angles[Tail2] = 90.0f + std::sin(walkPhase * 0.5f + 1.0f) * 8.0f * walkBlend;

    // The cub model is already small: it grows from 100% to 120% while it matures.
    const float scale = isBaby() ? 1.0f + 0.4f * (modelScale() - 0.5f) : modelScale();
    skin->draw(shaderProgram, position, yaw, angles.data(), isBaby() ? PartCount - 1 : PartCount,
               flash, roll, nullptr, nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
               Vec3{scale, scale, scale});
}
