#include "entities/mobs/passive/bee/Bee.hpp"

#include "World.hpp"
#include "entities/mobs/passive/bee/BeeModel.hpp"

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
} // namespace

Bee::Bee(Vec3 feetPosition) : Entity(feetPosition, 0.45f, 0.45f, 10.0f) {
    directionTimer = randomRange(0.3f, 1.5f);
    soundTimer = randomRange(2.0f, 5.0f);
    yaw = randomRange(-180.0f, 180.0f);
    seenAlarm = alarmSerial; // BEE_ALARM: a new bee ignores alarms from before it existed
}

void Bee::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::BeeDeath : MobSound::BeeHurt);
    if (!died)
        angryTimer = 12.0f;
    if (!stingDeath) { // BEE_STING_DEATH: a bee dying of its sting does not alarm the others
        ++alarmSerial; // BEE_ALARM: the other bees around come for the player
        alarmPosition = position;
    }
}

// BEE_ANGER
void Bee::anger(float seconds) {
    if (dying || dead || hasStung)
        return; // BEE_STING_DEATH: a stung bee has no stinger left
    if (angryTimer <= 0.0f)
        pendingSounds.push_back(MobSound::BeeAngry);
    angryTimer = std::max(angryTimer, seconds);
}

void Bee::update(World&, Vec3 playerPosition, float deltaTime) {
    const float dx = playerPosition.x - position.x;
    const float dz = playerPosition.z - position.z;
    const float distanceSquared = dx * dx + dz * dz;
    if (distanceSquared > 80.0f * 80.0f) {
        dead = true;
        return;
    }
    if (dying)
        return;
    if (seenAlarm != alarmSerial) { // BEE_ALARM
        seenAlarm = alarmSerial;
        const float ax = alarmPosition.x - position.x;
        const float ay = alarmPosition.y - position.y;
        const float az = alarmPosition.z - position.z;
        if (ax * ax + ay * ay + az * az < 16.0f * 16.0f)
            anger(40.0f);
    }
    if (hasStung) { // BEE_STING_DEATH: it dies a little after stinging
        stungTimer -= deltaTime;
        if (stungTimer <= 0.0f) {
            stingDeath = true;
            hurt(1000.0f, Vec3{0.0f, 0.0f, 0.0f});
            stingDeath = false;
            return;
        }
    }
    angryTimer = std::max(0.0f, angryTimer - deltaTime);
    stingCooldown = std::max(0.0f, stingCooldown - deltaTime);
    directionTimer -= deltaTime;
    if (angryTimer > 0.0f && distanceSquared < 18.0f * 18.0f) {
        const float distance = std::max(0.001f, std::sqrt(distanceSquared));
        flightDirection = {dx / distance,
                           std::clamp((playerPosition.y + 0.8f - position.y) * 0.5f, -0.45f, 0.45f),
                           dz / distance};
    } else if (directionTimer <= 0.0f) {
        const float angle = randomRange(-Pi, Pi);
        flightDirection = {std::sin(angle), randomRange(-0.28f, 0.28f), std::cos(angle)};
        directionTimer = randomRange(0.7f, 2.2f);
    }
    const float speed = angryTimer > 0.0f ? 3.6f : 1.65f;
    position.x += flightDirection.x * speed * deltaTime;
    position.y += flightDirection.y * speed * deltaTime;
    position.z += flightDirection.z * speed * deltaTime;
    if (position.y < 2.0f) {
        position.y = 2.0f;
        flightDirection.y = std::abs(flightDirection.y);
    }
    yaw = std::atan2(flightDirection.x, flightDirection.z) * 57.29577951f;
    wingPhase += deltaTime * (angryTimer > 0.0f ? 42.0f : 28.0f);
    soundTimer -= deltaTime;
    if (soundTimer <= 0.0f) {
        pendingSounds.push_back(angryTimer > 0.0f ? MobSound::BeeAngry : MobSound::BeeLoop);
        soundTimer = randomRange(3.0f, 7.0f);
    }
}

bool Bee::attackPlayer(Vec3 playerPosition) {
    if (dying || dead || hasStung || angryTimer <= 0.0f || stingCooldown > 0.0f)
        return false; // BEE_STING_DEATH
    const float dx = playerPosition.x - position.x;
    const float dy = (playerPosition.y + 0.8f) - position.y;
    const float dz = playerPosition.z - position.z;
    if (dx * dx + dy * dy + dz * dz > 1.1f * 1.1f)
        return false;
    pendingSounds.push_back(MobSound::BeeSting);
    stingCooldown = 1.0f;
    angryTimer = 0.0f;
    hasStung = true; // BEE_STING_DEATH: the stinger stays in the player; the bee dies soon
    stungTimer = randomRange(8.0f, 25.0f);
    return true;
}

void Bee::draw(GLuint shaderProgram) const {
    const SkinModel* model = BeeModel::get(angryTimer > 0.0f);
    if (model == nullptr)
        return;
    std::array<float, BeeModel::PartCount> angles{};
    std::array<float, BeeModel::PartCount> rolls{};
    rolls[BeeModel::RightWing] = 40.0f + std::sin(wingPhase) * 42.0f;
    rolls[BeeModel::LeftWing] = -40.0f - std::sin(wingPhase) * 42.0f;
    const float progress = deathProgress();
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash,
                -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f)), nullptr, rolls.data(), 0.0f,
                {}, {}, {1.0f, 1.0f, 1.0f});
}
