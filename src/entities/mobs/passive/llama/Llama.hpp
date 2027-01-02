#pragma once

#include "entities/core/HerdMob.hpp"
#include "entities/mobs/passive/llama/LlamaModel.hpp"

// Goal-based llama (MOBAI-FRAMEWORK): the same herd brain as the horse, plus the spit: a
// grown-up llama that is hit answers (65 %) by spitting at the player. main.cpp collects the
// spit with takeSpit() and spawns a LlamaSpit (that code is unchanged).
class Llama : public HerdMob {
  public:
    explicit Llama(Vec3 feetPosition, bool baby = false,
                   LlamaModel::Variant variant = LlamaModel::Variant::White);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override {
        return MobType::Llama;
    }

    // LLAMA_SPIT: true once when the llama wants to spit; main.cpp then spawns a LlamaSpit.
    bool takeSpit(Vec3& origin, Vec3& velocity);
    // WANDERING_TRADER: spit at the player shortly (the trader was attacked).
    void defend() {
        if (spitDelay < 0.0f)
            spitDelay = 0.4f;
    }

  protected:
    void frameStart(World& world, float deltaTime) override;
    void afterPhysics(float deltaTime) override;

  private:
    void registerGoals() override;
    void drawFoal(GLuint shaderProgram, const SkinModel& model) const;
    void prepareSpit();
    bool isRunning() const {
        return panicGoal != nullptr && panicGoal->isPanicking();
    }

    LlamaModel::Variant skinVariant{LlamaModel::Variant::White};
    float sayTimer{10.0f};
    float spitDelay{-1.0f}; // >= 0: counting down to a spit after being hurt
    float spitCooldown{0.0f};
    bool spitReady{false};
    Vec3 spitOrigin{0.0f, 0.0f, 0.0f};
    Vec3 spitVelocity{0.0f, 0.0f, 0.0f};
};
