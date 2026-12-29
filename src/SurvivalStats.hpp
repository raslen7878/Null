#pragma once

#include <cstdint>

#include "Inventory.hpp"

enum class CraftItem : std::uint16_t;

struct SurvivalTickResult {
    bool healed{false};
    bool starvationDamage{false};
};

struct AirTickResult {
    bool drowned{false};    // took drowning damage this frame
    bool bubbleLost{false}; // a bubble of the air meter just burst
};

class SurvivalStats {
  public:
    static constexpr float MaximumHealth = 20.0f;
    static constexpr float MaximumHunger = 20.0f;
    static constexpr float MaximumSaturation = 20.0f;

    float health() const {
        return currentHealth;
    }
    float hunger() const {
        return currentHunger;
    }
    float saturation() const {
        return currentSaturation;
    }
    // ABSORPTION: extra golden hearts; they take damage before health does.
    float absorption() const {
        return currentAbsorption;
    }
    void setAbsorption(float amount) {
        currentAbsorption = amount > 0.0f ? amount : 0.0f;
    }
    float hurtFlash() const {
        return hurtFlashRemaining;
    }

    // RAID, Totem of Undying: main sets totemReady while one is held; a deadly hit then
    // leaves half a heart and sets totemUsed.
    bool totemReady{false};
    bool totemUsed{false};

    bool damage(float amount, int armorPoints = 0);
    // ENCHANT_PROTECTION: enchantmentProtection = Protection points of the worn armor (max 20)
    bool damage(float amount, int armorPoints, float armorToughness,
                float enchantmentProtection = 0.0f);
    bool damage(float amount, Inventory& inventory);
    float heal(float amount);
    bool eat(CraftItem food);
    bool consumeFood(Inventory& inventory, std::size_t slot);
    void addExhaustion(float amount);
    SurvivalTickResult update(float deltaTime);
    // Air supply in ticks (20 per second): 300 = 15 s, like vanilla.
    static constexpr float MaximumAir = 300.0f;
    float airSupply() const {
        return currentAir;
    }
    bool headSubmerged() const {
        return submerged;
    }
    AirTickResult updateAir(float deltaTime, bool headUnderwater, int respiration = 0);
    bool restore(float health, float hunger, float saturation);

    // Experience: vanilla level curve.
    static constexpr int MaximumLevel = 999;
    int experienceLevel() const {
        return currentLevel;
    }
    int experiencePoints() const {
        return levelPoints;
    } // inside the current level
    float experienceProgress() const; // 0..1 inside the current level
    static int pointsForNextLevel(int level);
    void addExperience(int points);
    void addExperience(int points, Inventory& inventory);
    void removeExperienceLevels(int levels);
    bool restoreExperience(int level, int points);

  private:
    float currentHealth{MaximumHealth};
    float currentHunger{MaximumHunger};
    float currentSaturation{5.0f};
    float currentAbsorption{0.0f}; // ABSORPTION
    float exhaustion{0.0f};
    float regenerationTimer{0.0f};
    float starvationTimer{0.0f};
    float hurtFlashRemaining{0.0f};
    float currentAir{MaximumAir};
    int visibleBubbles{10};
    bool submerged{false};
    int currentLevel{0};
    int levelPoints{0};
};

int armorProtectionPoints(const Inventory& inventory);
float armorToughnessPoints(const Inventory& inventory);
// ENCHANT_PROTECTION: the Protection levels of the worn armor, added up.
float armorEnchantmentProtection(const Inventory& inventory);
int foodNutrition(CraftItem food);
// Foods that can be eaten even with a full hunger bar (the golden apple).
bool foodAlwaysEdible(CraftItem food);
// Seconds of holding the use button needed to finish eating this food.
float foodEatSeconds(CraftItem food);
