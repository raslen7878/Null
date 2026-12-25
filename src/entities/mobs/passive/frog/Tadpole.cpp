#include "entities/mobs/passive/frog/Tadpole.hpp"

#include "World.hpp"
#include "biomes/Biome.hpp"
#include "entities/core/EntityPhysics.hpp"
#include "entities/mobs/passive/frog/TadpoleModel.hpp"

#include <GL/glew.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float Pi = 3.14159265f;
constexpr float RadToDeg = 57.29577951f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

bool submergedAt(const World& world, Vec3 position, float height) {
    const int x = static_cast<int>(std::floor(position.x));
    const int z = static_cast<int>(std::floor(position.z));
    Block foot = Block::Air;
    Block head = Block::Air;
    return world.tryGetBlockAtWorld(x, static_cast<int>(std::floor(position.y + 0.05f)), z, foot) &&
           world.tryGetBlockAtWorld(x, static_cast<int>(std::floor(position.y + height * 0.8f)), z,
                                    head) &&
           isWaterBlock(foot) && isWaterBlock(head);
}

} // namespace

Tadpole::Tadpole(Vec3 feetPosition, FrogModel::Variant variant, bool climate, float startAge)
    : Entity(feetPosition, 0.4f, 0.3f, 6.0f), frogVariant(variant), followClimate(climate),
      age(startAge), directionTimer(randomRange(0.5f, 2.0f)), flopTimer(randomRange(0.2f, 0.8f)) {
    yaw = randomRange(-180.0f, 180.0f);
}

void Tadpole::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::TadpoleDeath : MobSound::TadpoleHurt);
    if (!died)
        fleeTimer = 3.0f; // panics for a moment
}

bool Tadpole::takeGrowth() {
    if (grown || age < GrowSeconds || dying || dead)
        return false;
    grown = true;
    dead = true;
    return true;
}

void Tadpole::update(World& world, Vec3 playerPosition, float deltaTime) {
    const float dx = position.x - playerPosition.x;
    const float dz = position.z - playerPosition.z;
    if (dx * dx + dz * dz > 80.0f * 80.0f) {
        dead = true;
        return;
    }
    if (dying) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    age += deltaTime;
    climateTimer -= deltaTime;
    if (followClimate && climateTimer <= 0.0f) {
        climateTimer = 2.0f;
        const int bx = static_cast<int>(std::floor(position.x));
        const int bz = static_cast<int>(std::floor(position.z));
        if (world.isChunkLoadedAt(bx, bz)) {
            switch (world.biomeAtWorld(bx, bz)) {
            case BiomeType::Desert:
            case BiomeType::Savanna:
            case BiomeType::Badlands:
            case BiomeType::Jungle:
                frogVariant = FrogModel::Variant::Warm;
                break;
            case BiomeType::SnowyPlains:
            case BiomeType::Taiga:
            case BiomeType::SnowyTaiga:
            case BiomeType::IceSpikes:
            case BiomeType::Grove:
            case BiomeType::SnowySlopes:
            case BiomeType::FrozenPeaks:
            case BiomeType::JaggedPeaks:
            case BiomeType::FrozenRiver:
                frogVariant = FrogModel::Variant::Cold;
                break;
            default:
                frogVariant = FrogModel::Variant::Temperate;
                break;
            }
        }
    }
    fleeTimer = std::max(0.0f, fleeTimer - deltaTime);

    if (!submergedAt(world, position, height)) { // out of the water it only flops about
        inWater = false;
        velocity.x *= 0.94f;
        velocity.z *= 0.94f;
        flopTimer -= deltaTime;
        if (grounded && flopTimer <= 0.0f) {
            velocity.y = 3.0f;
            velocity.x = randomRange(-1.0f, 1.0f);
            velocity.z = randomRange(-1.0f, 1.0f);
            flopTimer = randomRange(0.55f, 1.0f);
        }
        EntityPhysics::step(world, *this, deltaTime);
        animationPhase += deltaTime * 6.0f * 1.5f;
        return;
    }
    inWater = true;

    directionTimer -= deltaTime;
    if (directionTimer <= 0.0f) {
        const float angle = randomRange(-Pi, Pi);
        swimDirection = {std::sin(angle), randomRange(-0.3f, 0.3f), std::cos(angle)};
        const float length =
            std::sqrt(swimDirection.x * swimDirection.x + swimDirection.y * swimDirection.y +
                      swimDirection.z * swimDirection.z);
        swimDirection = {swimDirection.x / length, swimDirection.y / length,
                         swimDirection.z / length};
        directionTimer = randomRange(1.0f, 3.0f);
    }
    const float speed = fleeTimer > 0.0f ? 1.6f : 0.7f;
    const float blend = std::min(1.0f, deltaTime * 2.5f);
    velocity.x += (swimDirection.x * speed - velocity.x) * blend;
    velocity.y += (swimDirection.y * speed - velocity.y) * blend;
    velocity.z += (swimDirection.z * speed - velocity.z) * blend;

    const Vec3 previous = position;
    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
    EntityPhysics::moveAxis(world, position, 0, velocity.x * dt, width, height);
    EntityPhysics::moveAxis(world, position, 1, velocity.y * dt, width, height);
    EntityPhysics::moveAxis(world, position, 2, velocity.z * dt, width, height);
    if (!submergedAt(world, position, height)) { // do not leave the water: turn round
        position = previous;
        swimDirection = {-swimDirection.x, -swimDirection.y, -swimDirection.z};
        velocity = {swimDirection.x * speed, swimDirection.y * speed, swimDirection.z * speed};
        directionTimer = 0.4f;
    }
    if (velocity.x * velocity.x + velocity.z * velocity.z > 0.0004f) {
        const float targetYaw = std::atan2(velocity.x, velocity.z) * RadToDeg;
        float difference = targetYaw - yaw;
        while (difference > 180.0f)
            difference -= 360.0f;
        while (difference < -180.0f)
            difference += 360.0f;
        yaw += difference * std::min(1.0f, deltaTime * 8.0f);
    }
    animationPhase += deltaTime * 6.0f; // vanilla: sin(0.3 * ageInTicks)
}

void Tadpole::draw(GLuint shaderProgram) const {
    const SkinModel* model = TadpoleModel::get();
    if (model == nullptr)
        return;
    std::array<float, TadpoleModel::PartCount> angles{};
    std::array<float, TadpoleModel::PartCount> partYaw{};
    std::array<float, TadpoleModel::PartCount> partRoll{};
    const float amplitude = inWater ? 1.0f : 1.5f;
    partYaw[TadpoleModel::Tail] =
        -amplitude * 0.25f * RadToDeg * std::sin(animationPhase) * (dying ? 0.0f : 1.0f);
    const float pitch = std::clamp(-velocity.y * 12.0f, -25.0f, 25.0f);
    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                partYaw.data(), partRoll.data(), pitch, Vec3{0.0f, 0.1f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{1.0f, 1.0f, 1.0f});
}
