#include "FoodEffects.hpp"
#include "SurvivalSave.hpp"

#include <cmath>
#include <filesystem>
#include <iostream>
#include <string>

namespace {

bool expect(bool condition, const char* message) {
    if (!condition) std::cerr << "FAIL: " << message << '\n';
    return condition;
}

}

int main() {
    bool passed = true;
    SurvivalStats stats;
    passed &= expect(stats.health() == 20.0f && stats.hunger() == 20.0f,
                     "survival stats begin at full health and hunger");
    passed &= expect(stats.damage(5.0f, 20) && std::abs(stats.health() - 19.0f) < 0.001f,
                     "full diamond armor reduces incoming damage by 80 percent");
    passed &= expect(stats.eat(CraftItem::CookedBeef) == false,
                     "food is not consumed while hunger is full");
    passed &= expect(stats.restore(10.0f, 8.0f, 2.0f),
                     "valid player survival values can be restored");
    passed &= expect(stats.eat(CraftItem::CookedBeef) && stats.hunger() == 16.0f,
                     "cooked beef restores hunger");
    passed &= expect(stats.eat(CraftItem::Apple) && stats.hunger() == 20.0f,
                     "an apple restores four hunger points");
    passed &= expect(!stats.restore(21.0f, 5.0f, 1.0f),
                     "out-of-range values are rejected");
    Inventory foodInventory;
    foodInventory.add(CraftItem::RawMutton, 2);
    passed &= expect(stats.restore(10.0f, 20.0f, 5.0f)
                     && !stats.consumeFood(foodInventory, 0)
                     && foodInventory.count(CraftItem::RawMutton) == 2,
                     "food is preserved when the hunger bar is already full");
    passed &= expect(stats.restore(10.0f, 8.0f, 2.0f)
                     && stats.consumeFood(foodInventory, 0)
                     && foodInventory.count(CraftItem::RawMutton) == 1
                     && stats.hunger() == 10.0f,
                     "consuming selected food removes exactly one item and restores hunger");
    SurvivalStats rottenFleshStats;
    passed &= expect(rottenFleshStats.restore(12.0f, 8.0f, 2.0f)
                     && rottenFleshStats.eat(CraftItem::RottenFlesh)
                     && rottenFleshStats.hunger() == 12.0f
                     && std::abs(rottenFleshStats.saturation() - 2.8f) < 0.001f,
                     "rotten flesh restores hunger without applying an extra status effect");
    SurvivalStats goldenCarrotStats;
    passed &= expect(goldenCarrotStats.restore(10.0f, 8.0f, 2.0f)
                     && goldenCarrotStats.eat(CraftItem::GoldenCarrot)
                     && goldenCarrotStats.hunger() == 14.0f
                     && std::abs(goldenCarrotStats.saturation() - 14.0f) < 0.001f,
                     "a golden carrot restores six hunger and fills saturation up to hunger");
    passed &= expect(foodNutrition(CraftItem::Wheat) == 0
                     && foodNutrition(CraftItem::MelonSlice) == 2,
                     "wheat is not edible and a melon slice restores two hunger");
    passed &= expect(foodEatSeconds(CraftItem::DriedKelp) == 0.8f
                     && foodEatSeconds(CraftItem::GoldenCarrot) == 1.6f,
                     "dried kelp is eaten twice as fast as other food");
    passed &= expect(foodNutrition(CraftItem::Pufferfish) == 1,
                     "a pufferfish restores one hunger point");
    {
        StatusEffects effects;
        applyFoodEffects(CraftItem::RottenFlesh, effects, [] { return 0.5f; });
        passed &= expect(effects.active(EffectType::Hunger)
                         && effects.secondsLeft(EffectType::Hunger) == 30.0f,
                         "rotten flesh gives Hunger for 30 seconds (80 percent chance)");
        StatusEffects lucky;
        applyFoodEffects(CraftItem::RottenFlesh, lucky, [] { return 0.9f; });
        passed &= expect(!lucky.active(EffectType::Hunger),
                         "rotten flesh sometimes gives no effect");
        StatusEffects chicken;
        applyFoodEffects(CraftItem::RawChicken, chicken, [] { return 0.4f; });
        passed &= expect(!chicken.active(EffectType::Hunger),
                         "raw chicken gives Hunger only 30 percent of the time");
        StatusEffects eye;
        applyFoodEffects(CraftItem::SpiderEye, eye, [] { return 0.99f; });
        passed &= expect(eye.active(EffectType::Poison) && eye.secondsLeft(EffectType::Poison) == 5.0f
                         && foodNutrition(CraftItem::SpiderEye) == 2,
                         "a spider eye restores two hunger and always poisons for 5 seconds");
        StatusEffects puffer;
        applyFoodEffects(CraftItem::Pufferfish, puffer, [] { return 0.99f; });
        passed &= expect(puffer.active(EffectType::Hunger) && puffer.amplifier(EffectType::Hunger) == 2
                         && puffer.active(EffectType::Nausea)
                         && puffer.secondsLeft(EffectType::Poison) == 60.0f
                         && puffer.amplifier(EffectType::Poison) == 1,
                         "pufferfish always gives Hunger III, Nausea and Poison II");
    }
    SurvivalStats zeroHealth;
    passed &= expect(zeroHealth.damage(40.0f) && zeroHealth.health() == 0.0f
                     && !zeroHealth.damage(1.0f) && zeroHealth.health() == 0.0f,
                     "zero health remains unchanged without adding a respawn/game-over flow");

    SurvivalStats exhaustion;
    exhaustion.addExhaustion(4.0f);
    exhaustion.update(0.1f);
    passed &= expect(exhaustion.saturation() == 4.0f,
                     "exhaustion depletes saturation before hunger");

    SurvivalStats starvation;
    passed &= expect(starvation.restore(3.0f, 0.0f, 0.0f),
                     "zero hunger can be restored for starvation test");
    bool starved = false;
    for (int i = 0; i < 16; ++i) {
        starved = starvation.update(0.25f).starvationDamage || starved;
    }
    passed &= expect(starved && starvation.health() == 2.0f,
                     "starvation damages on an interval and leaves at least one health");

    const auto testDirectory = std::filesystem::temp_directory_path()
        / "mini_voxel_survival_stats_test";
    std::error_code ec;
    std::filesystem::remove(testDirectory / "player_survival.dat", ec);
    std::filesystem::remove(testDirectory, ec);
    std::string error;
    passed &= expect(saveSurvivalStats(testDirectory, stats, error),
                     "survival state saves to an independent file");
    SurvivalStats loaded;
    passed &= expect(loadSurvivalStats(testDirectory, loaded, error)
                     && std::abs(loaded.health() - stats.health()) < 0.001f
                     && std::abs(loaded.hunger() - stats.hunger()) < 0.001f
                     && std::abs(loaded.saturation() - stats.saturation()) < 0.001f,
                     "survival state round-trips");
    std::filesystem::remove(testDirectory / "player_survival.dat", ec);
    std::filesystem::remove(testDirectory, ec);

    Inventory inventory;
    inventory.setEquippedArmor(ArmorSlot::Chestplate,
        {Block::Air, 1, ToolType::None, 0, CraftItem::None, ArmorType::IronChestplate});
    passed &= expect(armorProtectionPoints(inventory) == 6,
                     "equipped armor contributes the expected protection points");
    return passed ? 0 : 1;
}
