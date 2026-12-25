#include "entities/mobs/passive/frog/Frogspawn.hpp"

#include "World.hpp"
#include "entities/mobs/passive/frog/TadpoleModel.hpp"

#include <GL/glew.h>

#include <array>
#include <random>

namespace {

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

} // namespace

Frogspawn::Frogspawn(Vec3 surfacePosition, FrogModel::Variant variant, float hatchSeconds)
    : Entity(surfacePosition, 0.9f, 0.15f, 1.0f), frogVariant(variant),
      hatchTimer(hatchSeconds > 0.0f ? hatchSeconds : randomRange(8.0f, 15.0f)) {
    yaw = randomRange(-180.0f, 180.0f);
}

void Frogspawn::onHurt(bool /*died*/) {}

int Frogspawn::takeHatchCount() {
    if (hatched || hatchTimer > 0.0f || dying || dead)
        return 0;
    hatched = true;
    dead = true;
    return 2 + static_cast<int>(randomRange(0.0f, 4.999f));
}

void Frogspawn::update(World& world, Vec3 playerPosition, float deltaTime) {
    (void)world;
    const float dx = position.x - playerPosition.x;
    const float dz = position.z - playerPosition.z;
    if (dx * dx + dz * dz > 100.0f * 100.0f) {
        dead = true;
        return;
    }
    if (dying)
        return;
    hatchTimer -= deltaTime; // it floats: no gravity, no movement
}

void Frogspawn::draw(GLuint shaderProgram) const {
    const SkinModel* model = TadpoleModel::getSpawn();
    if (model == nullptr || (dying && deathProgress() > 0.3f))
        return;
    std::array<float, 1> angles{};
    const float flash = dying ? 0.5f : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, 0.0f, nullptr,
                nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{1.0f, 1.0f, 1.0f});
}
