#include "EndEntity.hpp"

#include <algorithm>

namespace end_dim {

Entity::Entity(Vec3 feetPosition, float entityWidth, float entityHeight, float maxHealth)
    : position(feetPosition), width(entityWidth), height(entityHeight), health(maxHealth) {}

void Entity::hurt(float damage, Vec3 impulse) {
    if (dead || dying) return;
    health -= damage;
    knockback = {impulse.x, 0.0f, impulse.z};
    velocity.y = impulse.y;
    grounded = false;
    hurtTimer = HurtDuration;
    const bool died = health <= 0.0f;
    if (died) {
        dying = true;
        deathTimer = DeathDuration;
    }
    onHurt(died);
}

void Entity::tickTimers(float deltaTime) {
    hurtTimer = std::max(0.0f, hurtTimer - deltaTime);
    if (!dying) return;
    deathTimer -= deltaTime;
    if (deathTimer <= 0.0f) dead = true;
}

}
