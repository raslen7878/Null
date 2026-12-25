#pragma once

#include "entities/core/Mob.hpp"
#include "entities/mobs/hostile/witch/WitchModel.hpp"

// REDSTONE_WITCH: lives in swamps. 26 hp. Throws splash potions (harming, slowness when you are
// far, weakness when you are close) from up to 10 blocks every 3 s, and drinks potions to help
// itself (healing when hurt, swiftness when you are far, fire resistance when burning, water
// breathing in water). It does not move while it drinks. Port of Minecraft's Witch.
class Witch : public Mob {
  public:
    // main sets these every frame so the witch picks the vanilla potion.
    static inline bool PlayerSlowed{false};
    static inline bool PlayerWeakened{false};
    static inline bool PlayerPoisoned{false};   // REDSTONE_POISON_POTION
    static inline float PlayerHealth{20.0f};

    explicit Witch(Vec3 feetPosition);

    MobType mobType() const override {
        return MobType::Witch;
    }
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;

    // The attack goal calls this; main collects the potion with takeThrow() and launches it.
    void throwPotionAt(Vec3 targetFeet);
    bool takeThrow(Vec3& origin, Vec3& velocity, CraftItem& potion);
    bool isDrinking() const {
        return drinkTicks > 0;
    }

  protected:
    void customAiStep() override;
    void afterPhysics(float deltaTime) override;

  private:
    enum class Drink { None, WaterBreathing, FireResistance, Healing, Swiftness };

    void registerGoals() override;
    void finishDrinking();

    Drink drinkKind{Drink::None};
    int drinkTicks{0};
    int speedTicks{0};
    int fireResistTicks{0};
    bool throwPending{false};
    Vec3 throwOrigin{0.0f, 0.0f, 0.0f};
    Vec3 throwVelocity{0.0f, 0.0f, 0.0f};
    CraftItem throwItem{CraftItem::None};

    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float ageSeconds{0.0f};
    float noseSpeed{0.0f};
    float idleSoundTimer{6.0f};
};
