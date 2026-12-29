#include "entities/mobs/passive/squid/Squid.hpp"

#include "World.hpp"
#include "entities/core/EntityPhysics.hpp"
#include "entities/mobs/passive/squid/SquidModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float Pi = 3.14159265f;
constexpr float TwoPi = 6.28318531f;
constexpr float RadToDeg = 57.29577951f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

bool submergedAt(const World& world, Vec3 position, float height) {
    const int x = static_cast<int>(std::floor(position.x));
    const int z = static_cast<int>(std::floor(position.z));
    const int footY = static_cast<int>(std::floor(position.y + 0.08f));
    const int headY = static_cast<int>(std::floor(position.y + height * 0.85f));
    Block foot = Block::Air;
    Block head = Block::Air;
    return world.tryGetBlockAtWorld(x, footY, z, foot) &&
           world.tryGetBlockAtWorld(x, headY, z, head) && isWaterBlock(foot) && isWaterBlock(head);
}

} // namespace

Squid::Squid(Vec3 feetPosition, bool baby, bool glow) // GLOW_SQUID
    : Entity(feetPosition, 0.95f, 1.5f, 10.0f), directionTimer(randomRange(0.5f, 2.0f)),
      soundTimer(randomRange(4.0f, 8.0f)) {
    glowing = glow; // GLOW_SQUID
    if (baby)
        startAsBaby();
    yaw = randomRange(-180.0f, 180.0f);
    tentacleMovement = randomRange(0.0f, TwoPi);
    tentacleSpeed = 0.2f / (randomRange(0.0f, 1.0f) + 1.0f);
}

void Squid::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::SquidDeath : MobSound::SquidHurt);
    if (died && !isBaby()) { // FISH_ITEMS: 1-3 ink sacs (GLOW_SQUID: glow ink sacs)
        ItemStack drop;
        drop.craftItem = glowing ? CraftItem::GlowInkSac : CraftItem::InkSac;
        drop.count = static_cast<int>(randomRange(1.0f, 3.999f));
        pendingDrops.push_back(drop);
    }
}

void Squid::update(World& world, Vec3 playerPosition, float deltaTime) {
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
    advanceGrowth(deltaTime);

    if (!submergedAt(world, position, height)) {
        outOfWaterTimer += deltaTime;
        velocity.x *= 0.9f;
        velocity.z *= 0.9f;
        tentacleAngle = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        if (outOfWaterTimer > 5.0f)
            dead = true;
        return;
    }
    outOfWaterTimer = 0.0f;
    soundTimer -= deltaTime;
    if (soundTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::SquidSwim);
        soundTimer = randomRange(4.0f, 8.0f);
    }

    directionTimer -= deltaTime;
    if (directionTimer <= 0.0f) {
        const float angle = randomRange(-Pi, Pi);
        swimDirection = {std::sin(angle), randomRange(-0.3f, 0.3f), std::cos(angle)};
        const float length =
            std::sqrt(swimDirection.x * swimDirection.x + swimDirection.y * swimDirection.y +
                      swimDirection.z * swimDirection.z);
        swimDirection.x /= length;
        swimDirection.y /= length;
        swimDirection.z /= length;
        directionTimer = randomRange(3.0f, 8.0f);
    }

    // ---- Minecraft's squid pulse (Squid.aiStep) ----
    const float ticks = deltaTime * 20.0f;
    tentacleMovement += tentacleSpeed * ticks;
    if (tentacleMovement >= TwoPi) {
        tentacleMovement -= TwoPi;
        tentacleSpeed = 0.2f / (randomRange(0.0f, 1.0f) + 1.0f);
    }
    if (tentacleMovement < Pi) {
        const float phase = tentacleMovement / Pi;
        tentacleAngle = std::sin(phase * phase * Pi) * Pi * 0.25f;
        if (phase > 0.75f) {
            thrust = 1.0f;
        } else {
            thrust *= std::pow(0.8f, ticks);
        }
    } else {
        tentacleAngle = 0.0f;
        thrust *= std::pow(0.9f, ticks);
    }

    constexpr float PeakSpeed = 2.2f; // blocks per second at full thrust
    const float speed = thrust * PeakSpeed;
    velocity.x = swimDirection.x * speed;
    velocity.y = swimDirection.y * speed;
    velocity.z = swimDirection.z * speed;

    const Vec3 previous = position;
    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
    EntityPhysics::moveAxis(world, position, 0, velocity.x * dt, width, height);
    EntityPhysics::moveAxis(world, position, 1, velocity.y * dt, width, height);
    EntityPhysics::moveAxis(world, position, 2, velocity.z * dt, width, height);
    if (!submergedAt(world, position, height)) {
        position = previous;
        swimDirection = {-swimDirection.x, -swimDirection.y, -swimDirection.z};
        directionTimer = randomRange(1.0f, 3.0f);
    }

    // Face the swimming direction smoothly, and lean forward while pushing
    // (Minecraft tilts the body towards its movement).
    const float targetYaw = std::atan2(swimDirection.x, swimDirection.z) * RadToDeg;
    float difference = targetYaw - yaw;
    while (difference > 180.0f)
        difference -= 360.0f;
    while (difference < -180.0f)
        difference += 360.0f;
    yaw += difference * std::min(1.0f, deltaTime * 3.0f);

    const float horizontal =
        std::sqrt(swimDirection.x * swimDirection.x + swimDirection.z * swimDirection.z);
    const float lean = std::min(100.0f, std::atan2(horizontal, swimDirection.y) * RadToDeg);
    const float targetPitch = lean * std::clamp(thrust * 3.0f, 0.0f, 1.0f);
    bodyPitch += (targetPitch - bodyPitch) * std::min(1.0f, deltaTime * 2.0f);
    animationPhase += deltaTime * 5.0f;
}

void Squid::draw(GLuint shaderProgram) const {
    const SkinModel* model = SquidModel::get(isBaby(), glowing); // GLOW_SQUID
    if (model == nullptr)
        return;

    std::array<float, SquidModel::PartCount> angles{};
    std::array<float, SquidModel::PartCount> partYaw{};
    // If the tentacles lean INTO the body instead of out, change this to +1.0f.
    constexpr float OutwardSign = -1.0f;
    for (std::size_t leg = 0; leg < 8; ++leg) {
        // Each tentacle is yawed so its local +Z points away from the body centre.
        // Minecraft gives every tentacle the same swing angle.
        partYaw[SquidModel::Tentacle0 + leg] = 90.0f - static_cast<float>(leg) * 45.0f;
        angles[SquidModel::Tentacle0 + leg] = OutwardSign * tentacleAngle * RadToDeg;
    }

    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    // The baby model is already built at baby size.
    const float scale = isBaby() ? 1.0f : modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                partYaw.data(), nullptr, bodyPitch, Vec3{0.0f, isBaby() ? 0.6f : 1.25f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}
