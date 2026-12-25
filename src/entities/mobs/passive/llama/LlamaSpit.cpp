#include "entities/mobs/passive/llama/LlamaSpit.hpp"

#include "World.hpp"
#include "entities/mobs/passive/llama/LlamaModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>

namespace {
constexpr float PlayerRadius = 0.5f; // a little generous
constexpr float PlayerReach = 1.9f;  // vertical window around the player's position
constexpr float StepLength = 0.25f;  // the flight is simulated in steps this long
} // namespace

LlamaSpit::LlamaSpit(Vec3 center, Vec3 launchVelocity) : Entity(center, 0.25f, 0.25f, 1.0f) {
    velocity = launchVelocity;
}

void LlamaSpit::update(World& world, Vec3 playerPosition, float deltaTime) {
    age += deltaTime;
    spin += deltaTime * 540.0f;
    if (hit) {
        // Wait a moment so the caller can read the hit, then disappear.
        if (age - hitAge > 0.5f)
            dead = true;
        return;
    }
    if (age > LlamaSpitPhysics::Lifetime) {
        dead = true;
        return;
    }

    const float speed =
        std::sqrt(velocity.x * velocity.x + velocity.y * velocity.y + velocity.z * velocity.z);
    const int steps = std::max(1, static_cast<int>(std::ceil(speed * deltaTime / StepLength)));
    const float stepTime = deltaTime / static_cast<float>(steps);
    for (int step = 0; step < steps; ++step) {
        velocity.y -= LlamaSpitPhysics::Gravity * stepTime;
        const Vec3 next{position.x + velocity.x * stepTime, position.y + velocity.y * stepTime,
                        position.z + velocity.z * stepTime};
        const float dx = next.x - playerPosition.x;
        const float dz = next.z - playerPosition.z;
        if (dx * dx + dz * dz < PlayerRadius * PlayerRadius &&
            next.y > playerPosition.y - PlayerReach && next.y < playerPosition.y + PlayerReach) {
            position = next;
            hit = true;
            hitAge = age;
            return;
        }
        if (world.isSolidAtBlock(static_cast<int>(std::floor(next.x)),
                                 static_cast<int>(std::floor(next.y)),
                                 static_cast<int>(std::floor(next.z)))) {
            dead = true;
            return;
        }
        position = next;
    }
}

bool LlamaSpit::takeHit() {
    if (!hit || hitTaken)
        return false;
    hitTaken = true;
    dead = true;
    return true;
}

void LlamaSpit::draw(GLuint shaderProgram) const {
    const SkinModel* model = LlamaModel::getSpit();
    if (model == nullptr || hit)
        return;
    std::array<float, LlamaModel::SpitPartCount> angles{};
    model->draw(shaderProgram, position, spin, angles.data(), angles.size());
}
