#include "BellShape.hpp"
#include "entities/mobs/hostile/skeleton/Arrow.hpp"

#include "World.hpp"
#include "entities/mobs/hostile/skeleton/SkeletonModel.hpp"
#include "entities/render/SkinModel.hpp" // REDSTONE_TRIDENT_MODEL
#include <iostream>
#include <memory>
#include <vector>
#include "redstone/BlockStates.hpp"

#include <algorithm>
#include <array>
#include <cmath>

namespace {
constexpr float PlayerRadius = 0.5f; // a little generous
constexpr float PlayerReach = 1.9f;  // vertical window around the player's position
constexpr float StepLength = 0.25f;  // the flight is simulated in steps this long
constexpr float RadToDeg = 57.29577951f;
} // namespace

Arrow::Arrow(Vec3 center, Vec3 launchVelocity, bool shotByPlayer, float hitDamage)
    : Entity(center, 0.25f, 0.25f, 1.0f) { // PLAYER_BOW
    velocity = launchVelocity;
    playerShot = shotByPlayer;
    shotDamage = hitDamage;
    previousPosition = center;
}

void Arrow::impact() { // PLAYER_BOW
    if (hit)
        return;
    hit = true;
    if (!playerShot)
        hitTaken = true; // PROJECTILE_RULES: it hit a mob, takeHit() must not hurt the player
    endAge = age;
    pendingSounds.push_back(MobSound::BowHit);
}

void Arrow::update(World& world, Vec3 playerPosition, float deltaTime) {
    updateFlight(world, playerPosition, deltaTime);
    if (snowball) { // SNOWMAN: a snowball melts where it lands and makes no bow sounds
        pendingSounds.clear();
        if (stuck && !hit) {
            hit = true;
            hitTaken = true;
            endAge = age;
        }
    }
}

void Arrow::updateFlight(World& world, Vec3 playerPosition, float deltaTime) {
    previousPosition = position; // PLAYER_BOW
    age += deltaTime;
    if (hit) {
        // Wait a moment so main can read the hit (and play its sound), then disappear.
        if (age - endAge > 0.5f)
            dead = true;
        return;
    }
    if (stuck) {
        if (age - endAge > (playerShot ? 60.0f : ArrowPhysics::StuckSeconds))
            dead = true; // BOW_PICKUP_DURABILITY
        return;
    }
    if (age > ArrowPhysics::Lifetime) {
        dead = true;
        return;
    }

    const float speed =
        std::sqrt(velocity.x * velocity.x + velocity.y * velocity.y + velocity.z * velocity.z);
    const int steps = std::max(1, static_cast<int>(std::ceil(speed * deltaTime / StepLength)));
    const float stepTime = deltaTime / static_cast<float>(steps);
    for (int step = 0; step < steps; ++step) {
        velocity.y -= ArrowPhysics::Gravity * stepTime;
        const Vec3 next{position.x + velocity.x * stepTime, position.y + velocity.y * stepTime,
                        position.z + velocity.z * stepTime};
        const float dx = next.x - playerPosition.x;
        const float dz = next.z - playerPosition.z;
        if (!playerShot && !snowball // PLAYER_BOW
            && dx * dx + dz * dz < PlayerRadius * PlayerRadius &&
            next.y > playerPosition.y - PlayerReach && next.y < playerPosition.y + PlayerReach) {
            position = next;
            hit = true;
            endAge = age;
            pendingSounds.push_back(MobSound::BowHit);
            return;
        }
        // Wooden buttons can be struck by arrows. Keep this in the existing projectile
        // collision pass so button timing uses World's shared Redstone scheduler.
        const int blockX = static_cast<int>(std::floor(next.x));
        const int blockY = static_cast<int>(std::floor(next.y));
        const int blockZ = static_cast<int>(std::floor(next.z));
        Block hitBlock = Block::Air;
        if (world.tryGetBlockAtWorld(blockX, blockY, blockZ, hitBlock) && isBellBlock(hitBlock)) {
            position = next; // BELL
            bellHitQueue().push_back({blockX, blockY, blockZ});
            stuck = true;
            endAge = age;
            return;
        }
        if (world.tryGetBlockAtWorld(blockX, blockY, blockZ, hitBlock) &&
            redstone::isRedstoneButton(hitBlock) &&
            redstone::isRedstoneWoodButton(redstone::buttonVariant(hitBlock))) {
            position = next;
            world.activateRedstoneButton(blockX, blockY, blockZ);
            stuck = true;
            endAge = age;
            pendingSounds.push_back(MobSound::BowHit);
            return;
        }
        // REDSTONE_OBSERVER_TARGET: an arrow that flies into a target block powers it (more power
        // near the middle of the face)
        if (redstone::isTargetBlock(hitBlock)) {
            const float offsetX = std::fabs(next.x - (static_cast<float>(blockX) + 0.5f));
            const float offsetY = std::fabs(next.y - (static_cast<float>(blockY) + 0.5f));
            const float offsetZ = std::fabs(next.z - (static_cast<float>(blockZ) + 0.5f));
            float fromCenter = 0.0f; // distance from the middle of the face it came through
            if (offsetX >= offsetY && offsetX >= offsetZ)
                fromCenter = std::max(offsetY, offsetZ);
            else if (offsetY >= offsetZ)
                fromCenter = std::max(offsetX, offsetZ);
            else
                fromCenter = std::max(offsetX, offsetY);
            const int targetPowerHit = std::max(
                1, std::min(15, static_cast<int>(std::ceil(15.0f * (1.0f - fromCenter / 0.5f)))));
            position = next;
            world.hitRedstoneTarget(blockX, blockY, blockZ, targetPowerHit, 20);
            stuck = true;
            endAge = age;
            pendingSounds.push_back(MobSound::BowHit);
            return;
        }
        if (world.isSolidAtBlock(static_cast<int>(std::floor(next.x)), blockY, blockZ)) {
            stuck = true; // stays where it is, pointing the way it flew
            endAge = age;
            pendingSounds.push_back(MobSound::BowHit);
            return;
        }
        position = next;
    }
}

bool Arrow::takeHit() {
    if (playerShot || !hit || hitTaken)
        return false; // PLAYER_BOW
    hitTaken = true;
    return true;
}

// REDSTONE_TRIDENT_MODEL: vanilla trident model (texture 32 x 32). The long axis is +Y with the prongs on top.
namespace {
std::unique_ptr<SkinModel> tridentModel;
bool tridentModelTried = false;
std::unique_ptr<SkinModel> snowballModel; // SNOWMAN
bool snowballModelTried = false;

const SkinModel* getTridentModel() {
    if (!tridentModelTried) {
        tridentModelTried = true;
        std::vector<ModelPart> parts(5);
        // {pivot}, {min}, {max}, u, v, inflate, flipTopBottomV
        parts[0] = {{0.0f, 0.0f, 0.0f}, {-0.5f, -27.0f, -0.5f}, {0.5f, -2.0f, 0.5f}, 0, 6, 0.0f, true};   // shaft
        parts[1] = {{0.0f, 0.0f, 0.0f}, {-1.5f, -2.0f, -0.5f}, {1.5f, 0.0f, 0.5f}, 4, 0, 0.0f, true};     // base
        parts[2] = {{0.0f, 0.0f, 0.0f}, {-2.5f, -1.0f, -0.5f}, {-1.5f, 3.0f, 0.5f}, 4, 3, 0.0f, true};    // left prong
        parts[3] = {{0.0f, 0.0f, 0.0f}, {-0.5f, 0.0f, -0.5f}, {0.5f, 4.0f, 0.5f}, 0, 0, 0.0f, true};      // middle prong
        parts[4] = {{0.0f, 0.0f, 0.0f}, {1.5f, -1.0f, -0.5f}, {2.5f, 3.0f, 0.5f}, 4, 3, 0.0f, true};      // right prong
        const char* path = "assets/textures/entity/trident/trident.png";
        while (glGetError() != GL_NO_ERROR) { // REDSTONE_TRIDENT_MODEL_FIX: forget old errors of this frame
        }
        auto model = std::make_unique<SkinModel>(path, parts, 1.0f / 16.0f);
        if (model->isValid())
            tridentModel = std::move(model);
        else
            std::cerr << "Could not load trident skin '" << path << "'\n";
    }
    return tridentModel.get();
}

// SNOWMAN: a 3 x 3 x 3 white cube (texture 32 x 32)
const SkinModel* getSnowballModel() {
    if (!snowballModelTried) {
        snowballModelTried = true;
        std::vector<ModelPart> parts(1);
        parts[0] = {{0.0f, 0.0f, 0.0f}, {-1.5f, -1.5f, -1.5f}, {1.5f, 1.5f, 1.5f}, 0, 0};
        const char* path = "assets/textures/entity/snowman/snowball.png";
        auto model = std::make_unique<SkinModel>(path, parts, 1.0f / 16.0f);
        if (model->isValid())
            snowballModel = std::move(model);
        else
            std::cerr << "Could not load the snowball skin '" << path << "'\n";
    }
    return snowballModel.get();
}
} // namespace

void Arrow::releaseTridentModel() {
    tridentModel.reset();
    snowballModel.reset(); // SNOWMAN
    snowballModelTried = false;
}

void Arrow::draw(GLuint shaderProgram) const {
    if (snowball) { // SNOWMAN
        if (hit)
            return;
        if (const SkinModel* ball = getSnowballModel()) {
            std::array<float, 1> ballAngles{};
            ball->draw(shaderProgram, position, 0.0f, ballAngles.data(), ballAngles.size());
        }
        return;
    }
    if (trident && !hit) { // REDSTONE_TRIDENT_MODEL
        if (const SkinModel* tridentSkin = getTridentModel()) {
            const float flatSpeed = std::sqrt(velocity.x * velocity.x + velocity.z * velocity.z);
            const float flightYaw = std::atan2(velocity.x, velocity.z) * RadToDeg;
            const float flightPitch = std::atan2(velocity.y, flatSpeed) * RadToDeg;
            std::array<float, 5> tridentAngles{};
            // The model points up (+Y); 90 - pitch turns the prongs along the flight direction.
            tridentSkin->draw(shaderProgram, position, flightYaw, tridentAngles.data(),
                              tridentAngles.size(), 0.0f, 0.0f, nullptr, nullptr,
                              90.0f - flightPitch);
            return;
        }
    }
    const SkinModel* model = SkeletonModel::getArrow();
    if (model == nullptr || hit)
        return;
    const float horizontal = std::sqrt(velocity.x * velocity.x + velocity.z * velocity.z);
    const float yaw = std::atan2(velocity.x, velocity.z) * RadToDeg;
    const float pitch = std::atan2(velocity.y, horizontal) * RadToDeg;
    std::array<float, 1> angles{};
    // A positive body pitch tips the nose DOWN, so an arrow flying up gets a negative one.
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), 0.0f, 0.0f, nullptr,
                nullptr, -pitch);
}
