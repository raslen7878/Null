#include "Piglin.hpp"
#include "PiglinModel.hpp"
#include "entities/core/EntityPhysics.hpp"
#include "World.hpp"

#include <algorithm>
#include <cmath>

namespace {
constexpr float WanderSpeed = 1.2f;
constexpr float TurnSpeed = 360.0f;

float wrapDegrees(float angle) {
    while (angle > 180.0f) angle -= 360.0f;
    while (angle < -180.0f) angle += 360.0f;
    return angle;
}
}

Piglin::Piglin(Vec3 feetPosition) : Entity(feetPosition, 0.6f, 1.95f, 16.0f) {}

void Piglin::update(World& world, Vec3 /*playerPosition*/, float deltaTime) {
    if (dying) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }

    // حركة تجوال بسيطة مع توجيه الـ Yaw
    Vec3 direction = wander.update(deltaTime);
    const bool moving = (direction.x != 0.0f || direction.z != 0.0f);

    velocity.x = direction.x * WanderSpeed;
    velocity.z = direction.z * WanderSpeed;

    if (moving) {
        const float targetYaw = std::atan2(direction.x, direction.z) * 57.29577951f;
        const float maxTurn = TurnSpeed * deltaTime;
        yaw = wrapDegrees(yaw + std::clamp(wrapDegrees(targetYaw - yaw), -maxTurn, maxTurn));
    }

    if (moving && grounded && collidedHorizontally) {
        velocity.y = 8.5f; // القفز التلقائي عند الاصطدام بحافة أو كتل
    }

    EntityPhysics::step(world, *this, deltaTime);

    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);
    walkPhase += (moving ? WanderSpeed : 0.0f) * deltaTime * 4.0f;
}

void Piglin::onHurt(bool died) {
    pendingSounds.push_back(
        died ? MobSound::PiglinDeath : MobSound::PiglinHurt
    );
}

void Piglin::draw(GLuint shaderProgram) const {
    const SkinModel* model = PiglinModel::get();
    if (model == nullptr) return;

    // تفعيل الـ Texture الخاص بالبغلن قبل الرسم
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, PiglinModel::getTextureID());

    std::array<float, PiglinModel::PartCount> angles{};
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 40.0f * blend;

    angles[PiglinModel::RightLeg] = swing;
    angles[PiglinModel::LeftLeg] = -swing;
    angles[PiglinModel::RightArm] = -swing;
    angles[PiglinModel::LeftArm] = swing;

    const float flash = dying ? 0.3f + 0.7f * (1.0f - deathProgress()) : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, 0.0f);
}
