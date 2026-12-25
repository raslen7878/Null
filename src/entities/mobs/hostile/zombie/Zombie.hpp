#pragma once

#include "entities/core/Mob.hpp"
#include "entities/mobs/hostile/zombie/ZombieModel.hpp"

// Goal-based zombie (MOBAI-FRAMEWORK). Brain: see registerGoals() in Zombie.cpp.
class Zombie : public Mob {
  public:
    explicit Zombie(Vec3 feetPosition, ZombieModel::Skin skin = ZombieModel::Skin::Automatic);

    MobType mobType() const override {
        return MobType::Zombie;
    }

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    // main calls this every frame: true when the zombie landed a hit since the last call.
    // (the position is not needed any more: the attack goal checks the reach itself)
    bool attackPlayer(Vec3 playerPosition) {
        (void)playerPosition;
        return takeAttack();
    }
    void updateSunExposure(const World& world, bool daytime, float deltaTime);
    // REDSTONE_DROWNED_TRIDENT
    bool holdsTrident() const {
        return hasTrident;
    }
    void throwTridentAt(Vec3 targetFeet);
    bool takeThrow(Vec3& origin, Vec3& velocity);
    bool isDrowned() const { // REDSTONE_DROWNED
        return skin == ZombieModel::Skin::Drowned;
    }
    bool isHusk() const { // REDSTONE_HUSK_HUNGER
        return skin == ZombieModel::Skin::Husk;
    }

  protected:
    void frameStart(World& world, float deltaTime) override;
    void beforePhysics(float deltaTime) override; // REDSTONE_DROWNED
    void afterPhysics(float deltaTime) override;

  private:
    void registerGoals() override;

    float walkPhase{0.0f};
    float walkBlend{0.0f}; // 0 = standing, 1 = full walk swing
    float animTime{0.0f};
    float sayTimer{4.0f};
    int lastStepIndex{0};
    float sunCheckTimer{0.25f};
    float sunExposureTime{0.0f};
    bool useEnvironmentSkin{true};
    ZombieModel::Skin skin{ZombieModel::Skin::Zombie};
    bool hasTrident{false}; // REDSTONE_DROWNED_TRIDENT
    bool throwPending{false};
    Vec3 throwOrigin{0.0f, 0.0f, 0.0f};
    Vec3 throwVelocity{0.0f, 0.0f, 0.0f};
};
