#include "entities/ai/Flee.hpp"

#include <cmath>
#include <random>

namespace {

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

} // namespace

void Flee::start(Vec3 awayDirection, float seconds) {
    timer = seconds;
    if (awayDirection.x != 0.0f || awayDirection.z != 0.0f) {
        baseAngle = std::atan2(awayDirection.x, awayDirection.z);
    } else {
        baseAngle = randomRange(0.0f, 6.2831853f);
    }
    wobble = 0.0f;
    wobbleTimer = 0.0f;
}

Vec3 Flee::update(float deltaTime) {
    if (timer <= 0.0f)
        return {0.0f, 0.0f, 0.0f};
    timer -= deltaTime;
    wobbleTimer -= deltaTime;
    if (wobbleTimer <= 0.0f) {
        wobble = randomRange(-0.7f, 0.7f);
        wobbleTimer = randomRange(0.6f, 1.2f);
    }
    const float angle = baseAngle + wobble;
    return {std::sin(angle), 0.0f, std::cos(angle)};
}
