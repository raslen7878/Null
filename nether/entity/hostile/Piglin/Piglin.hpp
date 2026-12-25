#pragma once

#include "entities/ai/ChasePlayer.hpp"
#include "entities/ai/Wander.hpp"
#include "entities/core/Entity.hpp"

class Player;
class Piglin : public Entity {
public:
    explicit Piglin(Vec3 feetPosition);

    MobType mobType() const override {
        return MobType::Unknown; // يمكنك لاحقاً إضافته لعداد MobType إذا أردت
    }

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    bool attackPlayer(Vec3 playerPosition);

    // التحقق مما إذا كان اللاعب يرتدي درع ذهبي (لتجنب العدائية التلقائية)
    bool isPlayerWearingGold(const Player& player) const;

    bool isAngered() const { return angered; }
    void setAngered(bool value) { angered = value; }

private:
    Wander wander;
    ChasePlayer chase;
    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float animTime{0.0f};
    float attackCooldown{0.0f};
    bool angered{false};
};
