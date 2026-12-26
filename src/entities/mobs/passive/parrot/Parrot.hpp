#pragma once

#include "entities/ai/Wander.hpp"
#include "entities/core/Entity.hpp"

class SkinModel;

// PARROT_V1: a jungle bird. Wild parrots fly around, land and walk. Seeds tame them (1 in 3);
// a tamed parrot follows the player and perches by his right shoulder. A parrot copies the
// voice of a hostile mob nearby. A cookie kills it.
namespace ParrotModel {
bool initialize();
void shutdown();
const SkinModel* get(int variant);
} // namespace ParrotModel

class Parrot final : public Entity {
  public:
    enum class Variant : int { RedBlue, Blue, Green, YellowBlue, Grey, Count };

    explicit Parrot(Vec3 feetPosition, Variant variant = Variant::RedBlue);

    static Variant randomVariant();
    static bool isSeed(CraftItem item);

    MobType mobType() const override {
        return MobType::Parrot;
    }
    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;

    bool isTamed() const {
        return tamed;
    }
    Variant coat() const { // PET-SAVE
        return variant;
    }
    void restoreTamed() {
        tamed = true;
    }
    bool isPerched() const {
        return perched;
    }
    // A seed in the hand: true when the seed is used up (a wild parrot may become tame).
    bool feedSeed();
    // A cookie: the parrot dies.
    void poison();
    // Set by EntityManager every frame: the kind of the nearest hostile mob (Unknown = none).
    void setMimic(MobType type) {
        mimic = type;
    }

    // Set by main every frame (camera yaw in degrees, sneak key).
    static inline float playerYaw = 0.0f;
    static inline bool playerSneaking = false;

  private:
    void say();
    Vec3 shoulderPosition(Vec3 playerFeet) const;

    Variant variant;
    Wander wander;
    MobType mimic{MobType::Unknown};
    bool tamed{false};
    bool perched{false};
    bool flying{true};
    float modeTimer{6.0f};
    float heading{0.0f};
    float headingTimer{3.0f};
    float targetHeight{3.0f};
    float perchCooldown{0.0f};
    float sneakHeld{0.0f};
    float flapPhase{0.0f};
    float walkPhase{0.0f};
    float flapSound{0.0f};
    float sayTimer{6.0f};
    int lastStepIndex{0};
    Vec3 lastPlayerPosition{0.0f, 0.0f, 0.0f};
    Vec3 playerVelocity{0.0f, 0.0f, 0.0f}; // estimated from the player's movement
    bool haveLastPlayer{false};
};
