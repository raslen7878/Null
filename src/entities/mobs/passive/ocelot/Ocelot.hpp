#pragma once

#include "entities/ai/Wander.hpp"
#include "entities/core/Entity.hpp"

class SkinModel;

// OCELOT: a shy jungle cat. A wild ocelot runs away from the player; raw cod or salmon
// (1 in 3) wins its trust, and a trusting ocelot stays around, follows a player holding
// fish and can breed. It hunts chickens.
namespace OcelotModel {
bool initialize();
void shutdown();
const SkinModel* get(bool baby);
} // namespace OcelotModel

class Ocelot final : public Entity {
  public:
    explicit Ocelot(Vec3 feetPosition, bool baby = false);

    MobType mobType() const override {
        return MobType::Ocelot;
    }
    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    bool breedingBlocked() const override {
        return !trusted && !isBaby();
    }

    bool isTrusted() const {
        return trusted;
    }
    // Raw fish offered to an untrusting ocelot: a 1 in 3 chance to win its trust.
    void tryTrust();
    // Set by EntityManager every frame (nearest chicken or nullptr).
    void setPrey(Entity* target) {
        prey = target;
    }

    // main sets this every frame from the item in the player's hand.
    static inline bool playerHoldsFish = false;

  private:
    Wander wander;
    Entity* prey{nullptr};
    Vec3 fleeDirection{0.0f, 0.0f, 0.0f};
    float fleeTimer{0.0f};
    float biteCooldown{0.0f};
    float hissTimer{0.0f};   // OCELOT_SOUNDS
    float sayTimer{8.0f};
    float walkPhase{0.0f};
    float walkBlend{0.0f};
    bool trusted{false};
};
