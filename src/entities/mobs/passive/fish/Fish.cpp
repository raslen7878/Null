#include "entities/mobs/passive/fish/Fish.hpp"

#include "World.hpp"
#include "entities/core/EntityPhysics.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float Pi = 3.14159265f;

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

Fish::Fish(Vec3 feetPosition, FishModel::Variant fishVariant)
    : Entity(feetPosition, fishVariant == FishModel::Variant::Pufferfish ? 0.7f : 0.55f,
             fishVariant == FishModel::Variant::Pufferfish ? 0.65f : 0.45f, 3.0f),
      variant(fishVariant), directionTimer(randomRange(0.5f, 2.5f)),
      soundTimer(randomRange(3.0f, 7.0f)), flopTimer(randomRange(0.2f, 0.8f)) {
    yaw = randomRange(-180.0f, 180.0f);
}

void Fish::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::FishDeath : MobSound::FishHurt);
    if (died) { // FISH_ITEMS: a dead fish drops itself (pufferfish: nothing)
        ItemStack drop;
        drop.count = 1;
        if (variant == FishModel::Variant::Salmon)
            drop.craftItem = CraftItem::RawSalmon;
        else if (variant == FishModel::Variant::Pufferfish)
            drop.craftItem = CraftItem::Pufferfish;
        else if (variant >= FishModel::Variant::TropicalA1)
            drop.craftItem = CraftItem::TropicalFish;
        else
            drop.craftItem = CraftItem::RawCod;
        if (drop.count > 0)
            pendingDrops.push_back(drop);
    }
}

void Fish::update(World& world, Vec3 playerPosition, float deltaTime) {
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

    const bool submerged = submergedAt(world, position, height);
    if (!submerged) {
        velocity.x *= 0.94f;
        velocity.z *= 0.94f;
        flopTimer -= deltaTime;
        if (grounded && flopTimer <= 0.0f) {
            velocity.y = 3.2f;
            velocity.x = randomRange(-1.3f, 1.3f);
            velocity.z = randomRange(-1.3f, 1.3f);
            flopTimer = randomRange(0.55f, 1.0f);
            pendingSounds.push_back(MobSound::FishFlop);
        }
        EntityPhysics::step(world, *this, deltaTime);
        inWater = false;
        animationPhase += deltaTime * 12.0f * 1.7f;
        return;
    }
    inWater = true;

    directionTimer -= deltaTime;
    const float distanceSquared = dx * dx + dz * dz;
    if (directionTimer <= 0.0f || distanceSquared < 25.0f) {
        if (distanceSquared < 25.0f) {
            const float distance = std::max(std::sqrt(distanceSquared), 0.001f);
            swimDirection = {dx / distance, randomRange(-0.2f, 0.2f), dz / distance};
        } else {
            const float angle = randomRange(-Pi, Pi);
            swimDirection = {std::sin(angle), randomRange(-0.35f, 0.35f), std::cos(angle)};
        }
        const float length =
            std::sqrt(swimDirection.x * swimDirection.x + swimDirection.y * swimDirection.y +
                      swimDirection.z * swimDirection.z);
        swimDirection.x /= length;
        swimDirection.y /= length;
        swimDirection.z /= length;
        directionTimer = randomRange(1.0f, 3.0f);
    }

    const float speed = variant == FishModel::Variant::Salmon ? 1.15f : 0.9f;
    const float blend = std::min(1.0f, deltaTime * 2.5f);
    velocity.x += (swimDirection.x * speed - velocity.x) * blend;
    velocity.y += (swimDirection.y * speed - velocity.y) * blend;
    velocity.z += (swimDirection.z * speed - velocity.z) * blend;

    const Vec3 previous = position;
    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
    EntityPhysics::moveAxis(world, position, 0, velocity.x * dt, width, height);
    EntityPhysics::moveAxis(world, position, 1, velocity.y * dt, width, height);
    EntityPhysics::moveAxis(world, position, 2, velocity.z * dt, width, height);
    if (!submergedAt(world, position, height)) {
        position = previous;
        swimDirection = {-swimDirection.x, -swimDirection.y, -swimDirection.z};
        velocity.x = swimDirection.x * speed;
        velocity.y = swimDirection.y * speed;
        velocity.z = swimDirection.z * speed;
        directionTimer = 0.4f;
    }
    // Turn smoothly towards the swimming direction instead of snapping.
    if (velocity.x * velocity.x + velocity.z * velocity.z > 0.0004f) {
        const float targetYaw = std::atan2(velocity.x, velocity.z) * 57.29577951f;
        float difference = targetYaw - yaw;
        while (difference > 180.0f)
            difference -= 360.0f;
        while (difference < -180.0f)
            difference += 360.0f;
        yaw += difference * std::min(1.0f, deltaTime * 8.0f);
    }
    // Minecraft: sin(0.6 * ageInTicks) with 20 ticks per second = 12 rad/s.
    animationPhase += deltaTime * 12.0f;
    swimBlend = 1.0f;

    soundTimer -= deltaTime;
    if (soundTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::FishSwim);
        soundTimer = randomRange(6.0f, 11.0f);
    }
    if (variant == FishModel::Variant::Pufferfish) {
        const float targetPuff = distanceSquared < 36.0f ? 1.0f : 0.0f;
        puffAmount += (targetPuff - puffAmount) * std::min(1.0f, deltaTime * 2.0f);
    }
}

void Fish::draw(GLuint shaderProgram) const {
    const bool puffer = variant == FishModel::Variant::Pufferfish;
    const bool salmon = variant == FishModel::Variant::Salmon;
    const bool tropical = variant >= FishModel::Variant::TropicalA1;
    const int puffState = puffAmount > 0.66f ? 2 : (puffAmount > 0.33f ? 1 : 0);
    const SkinModel* model = puffer ? FishModel::getPuffer(puffState) : FishModel::get(variant);
    if (model == nullptr)
        return;

    constexpr float RadToDeg = 57.29577951f;
    // If the side fins point INTO the body instead of drooping outwards, flip FinRoll
    // (cod/salmon/puffer) or FinSplay (tropical) to a negative number.
    constexpr float FinRoll = 45.0f;
    constexpr float FinSplay = 40.0f;

    std::array<float, FishModel::PartCount> angles{};
    std::array<float, FishModel::PartCount> partYaw{};
    std::array<float, FishModel::PartCount> partRoll{};
    const float animate = dying ? 0.0f : 1.0f;
    const float phase = animationPhase;

    if (salmon) {
        // Minecraft: bodyBack.yRot = -f * 0.25 * sin(f1 * 0.6 * age); the tail and the
        // dorsal fin are children of the back body and follow it.
        const float amplitude = inWater ? 1.0f : 1.3f;
        const float rate = inWater ? 1.0f : 1.7f;
        partYaw[FishModel::BodyBack] =
            -amplitude * 0.25f * RadToDeg * std::sin(rate * phase) * animate;
        partRoll[FishModel::SideFinRight] = FinRoll;
        partRoll[FishModel::SideFinLeft] = -FinRoll;
    } else if (puffer) {
        // Minecraft: fin.zRot = -0.2 + 0.4 * sin(0.2 * age); 0.2 rad per tick = 4 rad/s.
        const float flap = (-0.2f + 0.4f * std::sin(phase / 3.0f)) * RadToDeg * animate;
        partRoll[FishModel::SideFinRight] = FinRoll * 0.5f + flap;
        partRoll[FishModel::SideFinLeft] = -FinRoll * 0.5f - flap;
    } else {
        // Minecraft: tail.yRot = -f * 0.45 * sin(0.6 * age), f = 1.5 out of water.
        const float amplitude = inWater ? 1.0f : 1.5f;
        partYaw[FishModel::Tail] = -amplitude * 0.45f * RadToDeg * std::sin(phase) * animate;
        if (tropical) {
            partYaw[FishModel::SideFinLeft] = -FinSplay;
            partYaw[FishModel::SideFinRight] = FinSplay;
        } else {
            partRoll[FishModel::SideFinRight] = FinRoll;
            partRoll[FishModel::SideFinLeft] = -FinRoll;
        }
    }

    // Minecraft also yaws the whole fish by 4.3 * sin(0.6 * age) while it swims.
    const float wiggle = puffer ? 0.0f : 4.3f * std::sin(phase) * animate;
    const float pitch = std::clamp(-velocity.y * 12.0f, -25.0f, 25.0f);
    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw + wiggle, angles.data(), angles.size(), flash, roll,
                partYaw.data(), partRoll.data(), pitch, Vec3{0.0f, 0.15f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{1.0f, 1.0f, 1.0f});
}
