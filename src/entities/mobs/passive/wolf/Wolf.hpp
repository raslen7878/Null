#pragma once

#include "entities/core/Mob.hpp"
#include "entities/mobs/passive/wolf/WolfModel.hpp"

// Goal-based wolf (MOBAI-FRAMEWORK). Neutral: it wanders and ignores you until it is hit by
// the player; then it (and the pack around it) hunts the player for 20-39 seconds, leaping
// and biting. Pups never fight.
class Wolf : public Mob {
  public:
    explicit Wolf(Vec3 feetPosition, bool baby = false,
                  WolfModel::Variant variant = WolfModel::Variant::Woods);

    MobType mobType() const override {
        return MobType::Wolf;
    }
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    // main calls this every frame: true when the wolf bit the player since the last call.
    bool attackPlayer(Vec3 playerPosition) {
        (void)playerPosition;
        return takeAttack();
    }
    // Angry = it has the player as target (a texture with angry eyes can be chosen with this).
    bool isAngry() const {
        return hasTarget();
    }

    // WOLF_TAME: taming. One player, so the owner is always him.
    static constexpr float WildHealth = 8.0f;
    static constexpr float TamedHealth = 40.0f;
    bool isTamed() const {
        return tamed;
    }
    bool isSitting() const {
        return sitting;
    }
    float maxHealthValue() const {
        return tamed ? TamedHealth : WildHealth;
    }
    // A tamed wolf has full health, never hunts and (by default) starts sitting.
    void tame(bool sit = true) {
        tamed = true;
        sitting = sit;
        health = TamedHealth;
        angerTicks = 0;
        clearTarget();
    }
    void toggleSit() {
        if (tamed)
            sitting = !sitting;
    }
    // Meat and fish: heal a tamed wolf and put it in love.
    static bool isFood(CraftItem item);
    bool breedingBlocked() const override {
        return !tamed;
    }
    // WOLF_BEG_SHAKE: main sets these every frame from the item in the player's hand
    static inline bool playerHoldsBone = false;
    static inline bool playerHoldsTreat = false;
    // WOLF_COLLAR_DYE: collar colour = index in the DyeColor order (14 = red, the default)
    int collarColor() const {
        return collar;
    }
    void setCollarColor(int color) {
        if (color >= 0 && color < 16)
            collar = color;
    }

  protected:
    void frameStart(World& world, float deltaTime) override;
    void customAiStep() override;
    void afterPhysics(float deltaTime) override;

  private:
    void registerGoals() override;

    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float soundTimer{5.0f};
    int lastStepIndex{0};
    int angerTicks{0}; // AI ticks left before the wolf calms down
    bool tamed{false};
    bool sitting{false};
    float beggingBlend{0.0f}; // WOLF_BEG_SHAKE: 0 = head straight, 1 = tilted
    bool wet{false};          // WOLF_BEG_SHAKE
    float shakeTime{-1.0f};   // WOLF_BEG_SHAKE: seconds of shaking, -1 = not shaking
    int collar{14};           // WOLF_COLLAR_DYE
    WolfModel::Variant variant{WolfModel::Variant::Woods};
};
