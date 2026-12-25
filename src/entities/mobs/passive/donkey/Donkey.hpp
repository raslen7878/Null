#pragma once

#include "entities/core/HerdMob.hpp"
#include "entities/mobs/passive/donkey/DonkeyModel.hpp"

// Goal-based donkey (MOBAI-FRAMEWORK): same brain as the horse (strolls, grazes, stays with
// its herd, runs when hurt).
class Donkey : public HerdMob {
  public:
    // muleVariant: the sterile horse-donkey cross (same brain, own skins and size).
    explicit Donkey(Vec3 feetPosition, bool baby = false, bool muleVariant = false);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override {
        return mule ? MobType::Mule : MobType::Donkey;
    }
    bool isMule() const {
        return mule;
    }

  protected:
    void frameStart(World& world, float deltaTime) override;
    void afterPhysics(float deltaTime) override;

  private:
    void registerGoals() override;
    void drawFoal(GLuint shaderProgram, const SkinModel& model) const;
    bool isGalloping() const {
        return panicGoal != nullptr && panicGoal->isPanicking();
    }

    float sayTimer{10.0f};
    bool mule{false};
};
