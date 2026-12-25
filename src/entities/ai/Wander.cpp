#include "entities/ai/Wander.hpp"

#include <cmath>
#include <random>

namespace {

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

} // namespace

Vec3 Wander::update(float deltaTime) {
    timer -= deltaTime;
    if (timer <= 0.0f) {
        if (randomRange(0.0f, 1.0f) < 0.4f) {
            direction = {0.0f, 0.0f, 0.0f}; // stand still for a bit
            timer = randomRange(1.0f, 3.0f);
        } else {
            const float angle = randomRange(0.0f, 6.2831853f);
            direction = {std::sin(angle), 0.0f, std::cos(angle)};
            timer = randomRange(2.0f, 5.0f);
        }
    }
    return direction;
}

void Wander::turnAround() {
    const float away = std::atan2(direction.x, direction.z) + 3.14159265f;
    const float angle = away + randomRange(-1.0f, 1.0f);
    direction = {std::sin(angle), 0.0f, std::cos(angle)};
    timer = randomRange(1.5f, 4.0f);
}
