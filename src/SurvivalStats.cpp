#include "SurvivalStats.hpp"

#include <algorithm>
#include <cmath>
#include <limits>

namespace {

constexpr float ExhaustionPerHungerPoint = 4.0f;
constexpr float RegenerationInterval = 4.0f;
constexpr float StarvationInterval = 4.0f;
constexpr float HurtFlashDuration = 0.5f;

float foodSaturation(CraftItem food) {
    switch (food) {
    case CraftItem::RawBeef:
    case CraftItem::RawPorkchop:
        return 1.8f;
    case CraftItem::CookedBeef:
    case CraftItem::CookedPorkchop:
        return 12.8f;
    case CraftItem::RawChicken:
    case CraftItem::RawMutton:
        return 1.2f;
    case CraftItem::CookedChicken:
        return 7.2f;
    case CraftItem::CookedMutton:
        return 9.6f;
    case CraftItem::RawRabbit:
        return 1.8f;
    case CraftItem::CookedRabbit:
        return 6.0f;
    case CraftItem::RottenFlesh:
        return 0.8f;
    case CraftItem::Apple:
        return 2.4f;
    case CraftItem::MelonSlice:
        return 1.2f;
    case CraftItem::Beetroot:
        return 1.2f; // BEETROOT_FOOD
    case CraftItem::Carrot:
        return 3.6f;
    case CraftItem::SpiderEye:
        return 3.2f; // SPIDER_LOOT
    case CraftItem::GoldenApple:
        return 9.6f; // GOLDEN_APPLE
    case CraftItem::GoldenCarrot:
        return 14.4f; // GOLDEN_CARROT
    case CraftItem::Bread:
    case CraftItem::BakedPotato:
        return 6.0f;
    case CraftItem::PoisonousPotato:
        return 1.2f;
    case CraftItem::Potato:
        return 0.6f;
    case CraftItem::SweetBerries:
        return 0.4f;
    case CraftItem::Cookie:
        return 0.4f; // COCOA_RECIPES
    case CraftItem::GlowBerries:
        return 0.4f; // LUSH_GLOW_EAT
    case CraftItem::RawCod:
        return 0.4f; // FISH_ITEMS
    case CraftItem::RawSalmon:
        return 0.4f;            // FISH_ITEMS
    case CraftItem::Pufferfish: // FOOD_EFFECTS
    case CraftItem::TropicalFish:
        return 0.2f; // FISH_ITEMS
    case CraftItem::CookedCod:
        return 6.0f; // FISH_ITEMS
    case CraftItem::CookedSalmon:
        return 9.6f; // FISH_ITEMS
    case CraftItem::DriedKelp:
        return 0.6f;
    case CraftItem::HoneyBottle:
        return 1.2f; // HONEY_BOTTLE
    default:
        return 0.0f;
    }
}

} // namespace

int foodNutrition(CraftItem food) {
    switch (food) {
    case CraftItem::RawBeef:
        return 3;
    case CraftItem::CookedBeef:
        return 8;
    case CraftItem::RawMutton:
        return 2;
    case CraftItem::CookedMutton:
        return 6;
    case CraftItem::RawPorkchop:
        return 3;
    case CraftItem::CookedPorkchop:
        return 8;
    case CraftItem::RawChicken:
        return 2;
    case CraftItem::CookedChicken:
        return 6;
    case CraftItem::RawRabbit:
        return 3;
    case CraftItem::CookedRabbit:
        return 5;
    case CraftItem::RottenFlesh:
        return 4;
    case CraftItem::Apple:
        return 4;
    case CraftItem::MelonSlice:
        return 2;
    case CraftItem::Beetroot:
        return 1; // BEETROOT_FOOD
    case CraftItem::Carrot:
        return 3;
    case CraftItem::SpiderEye:
        return 2; // SPIDER_LOOT
    case CraftItem::GoldenApple:
        return 4; // GOLDEN_APPLE
    case CraftItem::GoldenCarrot:
        return 6; // GOLDEN_CARROT
    case CraftItem::Bread:
    case CraftItem::BakedPotato:
        return 5;
    case CraftItem::PoisonousPotato:
        return 2;
    case CraftItem::Potato:
        return 1;
    case CraftItem::SweetBerries:
        return 2;
    case CraftItem::Cookie:
        return 2; // COCOA_RECIPES
    case CraftItem::GlowBerries:
        return 2; // LUSH_GLOW_EAT
    case CraftItem::RawCod:
        return 2; // FISH_ITEMS
    case CraftItem::RawSalmon:
        return 2;               // FISH_ITEMS
    case CraftItem::Pufferfish: // FOOD_EFFECTS
    case CraftItem::TropicalFish:
        return 1; // FISH_ITEMS
    case CraftItem::CookedCod:
        return 5; // FISH_ITEMS
    case CraftItem::CookedSalmon:
        return 6; // FISH_ITEMS
    case CraftItem::DriedKelp:
        return 1;
    case CraftItem::HoneyBottle:
        return 6; // HONEY_BOTTLE
    default:
        return 0;
    }
}

// Eating takes 32 ticks (1.6 s); dried kelp is half that.
float foodEatSeconds(CraftItem food) {
    return food == CraftItem::DriedKelp     ? 0.8f
           : food == CraftItem::HoneyBottle ? 2.0f
                                            : 1.6f; // HONEY_BOTTLE: drinking takes 40 ticks
}

// GOLDEN_APPLE: foods that can be eaten even with a full hunger bar.
bool foodAlwaysEdible(CraftItem food) {
    return food == CraftItem::GoldenApple;
}

bool SurvivalStats::damage(float amount, int armorPoints) {
    if (!std::isfinite(amount) || amount <= 0.0f || currentHealth <= 0.0f) {
        return false;
    }
    const float protection = std::clamp(static_cast<float>(armorPoints) * 0.04f, 0.0f, 0.8f);
    const float applied = amount * (1.0f - protection);
    if (applied <= 0.0f)
        return false;
    // ABSORPTION: the extra golden hearts take the damage first.
    const float soaked = std::min(currentAbsorption, applied);
    currentAbsorption -= soaked;
    currentHealth = std::max(0.0f, currentHealth - (applied - soaked));
    if (currentHealth <= 0.0f && totemReady) {
        currentHealth = 1.0f;
        totemReady = false;
        totemUsed = true;
    }
    hurtFlashRemaining = HurtFlashDuration;
    regenerationTimer = 0.0f;
    return true;
}

bool SurvivalStats::damage(float amount, int armorPoints, float armorToughness,
                           float enchantmentProtection) {
    if (!std::isfinite(amount) || amount <= 0.0f || currentHealth <= 0.0f ||
        !std::isfinite(armorToughness) || armorToughness < 0.0f) {
        return false;
    }
    const float armor = static_cast<float>(std::clamp(armorPoints, 0, 20));
    const float effectiveArmor =
        std::clamp(armor - amount / (2.0f + armorToughness / 4.0f), armor * 0.2f, 20.0f);
    float applied = amount * (1.0f - effectiveArmor / 25.0f);
    // ENCHANT_PROTECTION: after the armor, 4 % per point of Protection (at most 80 %)
    if (std::isfinite(enchantmentProtection)) {
        applied *= 1.0f - std::clamp(enchantmentProtection, 0.0f, 20.0f) / 25.0f;
    }
    if (applied <= 0.0f)
        return false;
    // ABSORPTION: the extra golden hearts take the damage first.
    const float soaked = std::min(currentAbsorption, applied);
    currentAbsorption -= soaked;
    currentHealth = std::max(0.0f, currentHealth - (applied - soaked));
    if (currentHealth <= 0.0f && totemReady) {
        currentHealth = 1.0f;
        totemReady = false;
        totemUsed = true;
    }
    hurtFlashRemaining = HurtFlashDuration;
    regenerationTimer = 0.0f;
    return true;
}

bool SurvivalStats::damage(float amount, Inventory& inventory) {
    const int points = armorProtectionPoints(inventory);
    if (!damage(amount, points, armorToughnessPoints(inventory),
                armorEnchantmentProtection(inventory)))
        return false; // ENCHANT_PROTECTION
    const int durabilityLoss =
        static_cast<int>(std::clamp(std::floor(static_cast<double>(amount) / 4.0), 1.0,
                                    static_cast<double>(std::numeric_limits<int>::max())));
    inventory.damageEquippedArmor(durabilityLoss);
    return true;
}

bool SurvivalStats::eat(CraftItem food) {
    const int nutrition = foodNutrition(food);
    if (nutrition <= 0 || (currentHunger >= MaximumHunger && !foodAlwaysEdible(food)))
        return false;
    currentHunger = std::min(MaximumHunger, currentHunger + static_cast<float>(nutrition));
    currentSaturation = std::min(currentHunger, currentSaturation + foodSaturation(food));
    starvationTimer = 0.0f;
    if (food == CraftItem::GoldenApple) { // ABSORPTION I: 4 extra health
        currentAbsorption = std::max(currentAbsorption, 4.0f);
    }
    return true;
}

float SurvivalStats::heal(float amount) {
    if (!std::isfinite(amount) || amount <= 0.0f)
        return 0.0f;
    const float previousHealth = currentHealth;
    currentHealth = std::min(MaximumHealth, currentHealth + amount);
    return currentHealth - previousHealth;
}

bool SurvivalStats::consumeFood(Inventory& inventory, std::size_t slot) {
    if (slot >= Inventory::SlotCount)
        return false;
    const ItemStack& stack = inventory.slot(slot);
    if (!stack.isCraftItem() || foodNutrition(stack.craftItem) <= 0)
        return false;
    const CraftItem food = stack.craftItem;
    if (currentHunger >= MaximumHunger && !foodAlwaysEdible(food))
        return false;
    if (!inventory.remove(slot, 1))
        return false;
    if (eat(food))
        return true;
    inventory.add(food, 1);
    return false;
}

void SurvivalStats::addExhaustion(float amount) {
    if (std::isfinite(amount) && amount > 0.0f) {
        exhaustion = std::min(exhaustion + amount, 40.0f);
    }
}

SurvivalTickResult SurvivalStats::update(float deltaTime) {
    SurvivalTickResult result;
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f)
        return result;
    const float dt = std::min(deltaTime, 0.25f);
    hurtFlashRemaining = std::max(0.0f, hurtFlashRemaining - dt);

    while (exhaustion >= ExhaustionPerHungerPoint) {
        exhaustion -= ExhaustionPerHungerPoint;
        if (currentSaturation > 0.0f) {
            currentSaturation = std::max(0.0f, currentSaturation - 1.0f);
        } else if (currentHunger > 0.0f) {
            currentHunger = std::max(0.0f, currentHunger - 1.0f);
        }
    }

    if (currentHunger >= 18.0f && currentHealth < MaximumHealth) {
        // Saturation boost (full hunger bar): every 0.5 s, up to 6 saturation is
        // turned into health at 1.5 saturation per health point.
        const bool saturationBoost = currentHunger >= MaximumHunger && currentSaturation > 0.0f;
        const float interval = saturationBoost ? 0.5f : RegenerationInterval;
        regenerationTimer += dt;
        if (regenerationTimer >= interval) {
            regenerationTimer -= interval;
            if (saturationBoost) {
                const float spent = std::min(currentSaturation, 6.0f);
                currentHealth = std::min(MaximumHealth, currentHealth + spent / 6.0f);
                addExhaustion(spent);
            } else {
                currentHealth = std::min(MaximumHealth, currentHealth + 1.0f);
                addExhaustion(6.0f);
            }
            result.healed = true;
        }
    } else {
        regenerationTimer = 0.0f;
    }

    if (currentHunger <= 0.0f && currentHealth > 1.0f) {
        starvationTimer += dt;
        if (starvationTimer >= StarvationInterval) {
            starvationTimer -= StarvationInterval;
            currentHealth = std::max(1.0f, currentHealth - 1.0f);
            hurtFlashRemaining = HurtFlashDuration;
            result.starvationDamage = true;
        }
    } else {
        starvationTimer = 0.0f;
    }
    return result;
}

AirTickResult SurvivalStats::updateAir(float deltaTime, bool headUnderwater, int respiration) {
    AirTickResult result;
    submerged = headUnderwater;
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f)
        return result;
    const float ticks = std::min(deltaTime, 0.25f) * 20.0f;
    if (headUnderwater) {
        currentAir -= ticks / static_cast<float>(1 + std::max(0, respiration)); // RESPIRATION
        while (currentAir <= -20.0f) { // vanilla: out of air for one second = one hit
            currentAir += 20.0f;
            if (damage(2.0f, 0))
                result.drowned = true;
        }
    } else {
        currentAir = std::min(MaximumAir, std::max(currentAir, 0.0f) + 4.0f * ticks);
    }
    const int bubbles =
        std::clamp(static_cast<int>(std::ceil((currentAir - 2.0f) * 10.0f / MaximumAir)), 0, 10);
    if (bubbles < visibleBubbles)
        result.bubbleLost = true;
    visibleBubbles = bubbles;
    return result;
}

bool SurvivalStats::restore(float health, float hunger, float saturation) {
    if (!std::isfinite(health) || !std::isfinite(hunger) || !std::isfinite(saturation) ||
        health < 0.0f || health > MaximumHealth || hunger < 0.0f || hunger > MaximumHunger ||
        saturation < 0.0f || saturation > MaximumSaturation || saturation > hunger) {
        return false;
    }
    currentHealth = health;
    currentHunger = hunger;
    currentSaturation = saturation;
    exhaustion = 0.0f;
    regenerationTimer = 0.0f;
    starvationTimer = 0.0f;
    hurtFlashRemaining = 0.0f;
    return true;
}

int armorProtectionPoints(const Inventory& inventory) {
    int points = 0;
    for (const ItemStack& stack : inventory.equippedArmorView()) {
        if (!stack.isArmor() || stack.durability <= 0)
            continue;
        points += armorProtection(stack.armor);
    }
    return points;
}

float armorToughnessPoints(const Inventory& inventory) {
    float toughness = 0.0f;
    for (const ItemStack& stack : inventory.equippedArmorView()) {
        if (!stack.isArmor() || stack.durability <= 0)
            continue;
        toughness += armorToughness(stack.armor);
    }
    return toughness;
}

// ENCHANT_PROTECTION: every level of Protection on a worn piece (with durability left)
// counts as one point.
float armorEnchantmentProtection(const Inventory& inventory) {
    float points = 0.0f;
    for (const ItemStack& stack : inventory.equippedArmorView()) {
        if (!stack.isArmor() || stack.durability <= 0)
            continue;
        points += static_cast<float>(
            stack.extraEnchantments[enchantmentIndex(EnchantmentId::Protection)]);
    }
    return points;
}

int SurvivalStats::pointsForNextLevel(int level) {
    if (level <= 14)
        return 2 * level + 7;
    if (level <= 29)
        return 5 * level - 38;
    return 9 * level - 158;
}

float SurvivalStats::experienceProgress() const {
    const int needed = pointsForNextLevel(currentLevel);
    if (needed <= 0)
        return 0.0f;
    return std::clamp(static_cast<float>(levelPoints) / static_cast<float>(needed), 0.0f, 1.0f);
}

void SurvivalStats::addExperience(int points) {
    if (points <= 0)
        return;
    levelPoints += points;
    while (currentLevel < MaximumLevel) {
        const int needed = pointsForNextLevel(currentLevel);
        if (levelPoints < needed)
            break;
        levelPoints -= needed;
        ++currentLevel;
    }
    if (currentLevel >= MaximumLevel) {
        levelPoints = std::min(levelPoints, pointsForNextLevel(currentLevel) - 1);
    }
}

void SurvivalStats::addExperience(int points, Inventory& inventory) {
    if (points <= 0)
        return;
    const int spent = inventory.repairMendingItems(points);
    addExperience(points - spent);
}

void SurvivalStats::removeExperienceLevels(int levels) {
    if (levels <= 0)
        return;
    const float progress = experienceProgress();
    currentLevel = std::max(0, currentLevel - levels);
    levelPoints = static_cast<int>(
        std::lround(progress * static_cast<float>(pointsForNextLevel(currentLevel))));
}

bool SurvivalStats::restoreExperience(int level, int points) {
    if (level < 0 || level > MaximumLevel || points < 0 || points >= pointsForNextLevel(level)) {
        return false;
    }
    currentLevel = level;
    levelPoints = points;
    return true;
}
