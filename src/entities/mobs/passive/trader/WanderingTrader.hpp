#pragma once

#include "entities/core/PassiveMob.hpp"
#include "entities/mobs/passive/villager/VillagerTrades.hpp"

// WANDERING_TRADER: walks around, sells a few things for emeralds and leaves after 40 minutes.
// Uses the villager trading screen. It is not saved with the world.
class WanderingTrader : public PassiveMob {
  public:
    explicit WanderingTrader(Vec3 feetPosition);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    // Runs away from a zombie or an illager standing at `danger`.
    void flee(Vec3 danger);
    // True once after he was hurt: his llamas then spit.
    bool takeAttacked() {
        const bool result = attacked;
        attacked = false;
        return result;
    }
    MobType mobType() const override {
        return MobType::WanderingTrader;
    }

    villager_trades::TraderState& trader() {
        return state;
    }
    void setTrading(bool value) {
        trading = value;
    }

  protected:
    void frameStart(World& world, float deltaTime) override;
    void afterPhysics(float deltaTime) override;
    bool isAiFrozen() const override {
        return trading && !dying; // stands still while the screen is open
    }

  private:
    void registerGoals() override;

    villager_trades::TraderState state;
    float lifetime{40.0f * 60.0f};
    bool trading{false};
    float sayTimer{6.0f};
    Vec3 home{0.0f, 0.0f, 0.0f}; // he does not wander far from where he appeared
    float homeTimer{0.0f};
    bool invisible{false}; // drinks an invisibility potion at night, milk in the morning
    bool attacked{false};
};
