#include "EndWander.hpp"

#include <cmath>
#include <random>

namespace end_dim {
namespace {

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

Vec3 directionAt(float angle) {
    return {std::sin(angle), 0.0f, std::cos(angle)};
}

}

Vec3 Wander::update(float deltaTime) {
    timer -= deltaTime;
    if (timer <= 0.0f) {
        if (randomRange(0.0f, 1.0f) < 0.4f) {
            direction = {};
            timer = randomRange(1.0f, 3.0f);
        } else {
            direction = directionAt(randomRange(0.0f, 6.2831853f));
            timer = randomRange(2.0f, 5.0f);
        }
    }
    return direction;
}

void Wander::turnAround() {
    const float away = std::atan2(direction.x, direction.z) + 3.14159265f;
    direction = directionAt(away + randomRange(-1.0f, 1.0f));
    timer = randomRange(1.5f, 4.0f);
}

}
