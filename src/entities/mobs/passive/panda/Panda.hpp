#pragma once

#include "entities/ai/Wander.hpp"
#include "entities/core/Entity.hpp"

class SkinModel;

// PANDA_V2: adults and cubs, 7 personalities, sounds, sneezing, rolling.
namespace PandaModel {
bool initialize();
void shutdown();
// variant = Panda::Variant as int. Cubs have their own skin layout.
const SkinModel* get(int variant, bool baby);
} // namespace PandaModel

class Panda final : public Entity {
  public:
    enum class Variant : int { Normal, Lazy, Worried, Playful, Brown, Weak, Aggressive, Count };

    explicit Panda(Vec3 feetPosition, bool baby = false, Variant variant = Variant::Normal);

    static Variant randomVariant();
    Variant variant() const {
        return personality;
    }

    MobType mobType() const override {
        return MobType::Panda;
    }
    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;

    void setPlayerHoldsBamboo(bool value) {
        holdsBamboo = value;
    }
    // Bamboo to drop, returned once after death.
    int takeBambooDrop() {
        const int value = bambooDrop;
        bambooDrop = 0;
        return value;
    }
    // True once when an angry adult is within reach of the player (main hurts the player).
    bool attackPlayer(Vec3 playerPosition);
    bool isAngry() const {
        return angerTimer > 0.0f;
    }

  private:
    void say();

    Variant personality;
    Wander wander;
    Vec3 fleeDirection{0.0f, 0.0f, 0.0f};
    float fleeTimer{0.0f};
    float angerTimer{0.0f};
    float attackCooldown{0.0f};
    float sitTimer{0.0f};
    float nextSit{10.0f};
    float sitBlend{0.0f};
    float sneezeTimer{0.0f};
    bool sneezeFired{false};
    float rollTimer{0.0f};
    float eatTimer{0.0f};
    float sayTimer{8.0f};
    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float chewPhase{0.0f};
    int lastStepIndex{0};
    unsigned seenHurtStamp{0};
    int bambooDrop{0};
    bool holdsBamboo{false};
};
