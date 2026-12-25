#pragma once

#include "entities/core/Entity.hpp"
#include "entities/mobs/passive/fish/FishModel.hpp"

class Fish : public Entity {
  public:
    explicit Fish(Vec3 feetPosition, FishModel::Variant fishVariant);

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override {
        return MobType::Fish;
    }
    FishModel::Variant fishVariant() const {
        return variant;
    } // FISH_BUCKET

  private:
    FishModel::Variant variant;
    Vec3 swimDirection{0.0f, 0.0f, 1.0f};
    float directionTimer{0.0f};
    float soundTimer{0.0f};
    float animationPhase{0.0f};
    float swimBlend{0.0f};
    float puffAmount{0.0f};
    float flopTimer{0.0f};
    bool inWater{true};
};
