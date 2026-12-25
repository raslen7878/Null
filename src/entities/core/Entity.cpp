#include "entities/core/Entity.hpp"

#include <algorithm>

Entity::Entity(Vec3 feetPosition, float entityWidth, float entityHeight, float maxHealth)
    : position(feetPosition), width(entityWidth), height(entityHeight), health(maxHealth),
      adultWidth(entityWidth), adultHeight(entityHeight) {}

void Entity::startAsBaby(float growthSeconds, float initialScale) {
    if (growthSeconds <= 0.0f || initialScale <= 0.0f || initialScale >= 1.0f)
        return;
    baby = true;
    growthDuration = growthSeconds;
    growthElapsed = 0.0f;
    initialBabyScale = initialScale;
    currentScale = initialBabyScale;
    width = adultWidth * currentScale;
    height = adultHeight * currentScale;
}

void Entity::advanceGrowth(float deltaTime) {
    if (!baby)
        return;
    growthElapsed = std::min(growthDuration, growthElapsed + std::max(0.0f, deltaTime));
    const float progress = growthElapsed / growthDuration;
    currentScale = initialBabyScale + (1.0f - initialBabyScale) * progress;
    width = adultWidth * currentScale;
    height = adultHeight * currentScale;
    if (growthElapsed >= growthDuration) {
        baby = false;
        currentScale = 1.0f;
    }
}

void Entity::hurt(float damage, Vec3 impulse) {
    hurt(damage, impulse, false);
}

void Entity::hurt(float damage, Vec3 impulse, bool byPlayer) {
    if (dead || dying)
        return;
    if (byPlayer)
        ++hurtByPlayerStamp;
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
    if (dying) {
        deathTimer -= deltaTime;
        if (deathTimer <= 0.0f)
            dead = true;
    }
}

// ENCHANT_FIRE: fire hurts without pushing the creature (hurt() would reset its velocity).
void Entity::burnDamage(float damage) {
    if (dead || dying)
        return;
    health -= damage;
    hurtTimer = HurtDuration;
    const bool died = health <= 0.0f;
    if (died) {
        dying = true;
        deathTimer = DeathDuration;
    }
    onHurt(died);
}

// One damage per second while burnTimer lasts; it stops when the creature dies.
void Entity::tickBurning(float deltaTime) {
    if (burnTimer <= 0.0f)
        return;
    if (dying || dead) {
        burnTimer = 0.0f;
        return;
    }
    burnTimer = std::max(0.0f, burnTimer - deltaTime);
    burnTick += deltaTime;
    while (burnTick >= 0.9999f) {
        burnTick -= 1.0f;
        burnDamage(1.0f);
        if (dying) {
            burnTimer = 0.0f;
            break;
        }
    }
    if (burnTimer <= 0.0f)
        burnTick = 0.0f;
}
