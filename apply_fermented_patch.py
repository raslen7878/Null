#!/usr/bin/env python3
"""Fermented Spider Eye and the potions it makes (Weakness, Slowness, Harming).

  * Craft: spider eye + brown mushroom + sugar, in any order (3x3 or the 2x2 grid).
  * Brewing: it needs a bottle of the right kind, and each bottle is converted:
        water bottle -> Weakness, Speed / Jump Boost / Fire Resistance -> Slowness,
        Healing / Water Breathing -> Harming.  (Night Vision -> Invisibility later.)
  * Weakness 1:30: your melee hits do 4 damage less. Slowness 1:30: 15% slower.
    Harming: instant 6 damage (armor does not help). Both timed ones show in the HUD's
    second (harmful) row, and the POTION_FX colour table now has 11 effects.
  * New items: Fermented Spider Eye 171, Slowness 172, Harming 173, Weakness 174;
    icon tiles 217-220 (the atlas still has room: it holds tiles up to 221).
  * generate_atlas.py also makes slowness_potion.png, harming_potion.png and
    weakness_potion.png with the project's own tint code.

Run it from the project root:

    python3 apply_fermented_patch.py --dry-run
    python3 apply_fermented_patch.py
    python3 assets/textures/generate_atlas.py     (then cbuild)

Needs assets/textures/items/fermented_spider_eye.png and gui/slowness.png, weakness.png.
Backups: <name>.before_fermented
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

BACKUP_SUFFIX = ".before_fermented"

PATCHES = {
    'src/main.cpp': r'''--- a/src/main.cpp
+++ b/src/main.cpp
@@ -1100,7 +1100,8 @@
                 || item.craftItem == CraftItem::GoldenCarrot   // night vision
                 || item.craftItem == CraftItem::GoldNugget   // regeneration (TEMPORARY: stands in for Ghast Tear)
                 || item.craftItem == CraftItem::Pufferfish   // water breathing
-                || item.craftItem == CraftItem::RabbitFoot);   // jump boost (leaping)
+                || item.craftItem == CraftItem::RabbitFoot   // jump boost (leaping)
+                || item.craftItem == CraftItem::FermentedSpiderEye);   // corrupts a potion
     };
     // Brewing stands use five position-keyed container slots: three bottles, plank fuel,
     // and a Nether Wart ingredient. The existing save path keeps them persistent.
@@ -1226,14 +1227,31 @@
         default:
             break;
         }
-        if (inputPotion == CraftItem::None || outputPotion == CraftItem::None) {
+        // FERMENTED_SPIDER_EYE: it turns a finished potion into its opposite instead of
+        // improving an Awkward Potion, so each bottle is converted by its own kind.
+        const bool corrupts = reagent == CraftItem::FermentedSpiderEye;
+        const auto brewed = [&](CraftItem bottleItem) -> CraftItem {
+            if (corrupts) {
+                switch (bottleItem) {
+                case CraftItem::WaterBottle: return CraftItem::WeaknessPotion;
+                case CraftItem::SpeedPotion:
+                case CraftItem::JumpBoostPotion:
+                case CraftItem::FireResistancePotion: return CraftItem::SlownessPotion;
+                case CraftItem::HealingPotion:
+                case CraftItem::WaterBreathingPotion: return CraftItem::HarmingPotion;
+                default: return CraftItem::None;   // Night Vision -> Invisibility comes later
+                }
+            }
+            return bottleItem == inputPotion ? outputPotion : CraftItem::None;
+        };
+        if (!corrupts && (inputPotion == CraftItem::None || outputPotion == CraftItem::None)) {
             progress = 0.0f;
             return false;
         }
         bool hasInputPotion = false;
         for (std::size_t index = 0; index < 3; ++index) {
             const ItemStack& bottle = state.slots[index];
-            hasInputPotion |= bottle.isCraftItem() && bottle.craftItem == inputPotion;
+            hasInputPotion |= bottle.isCraftItem() && brewed(bottle.craftItem) != CraftItem::None;
         }
         if (!hasInputPotion) {
             progress = 0.0f;
@@ -1243,8 +1261,9 @@
         if (progress < 1.0f) return false;
         for (std::size_t index = 0; index < 3; ++index) {
             ItemStack& bottle = state.slots[index];
-            if (bottle.isCraftItem() && bottle.craftItem == inputPotion) {
-                bottle.craftItem = outputPotion;
+            if (bottle.isCraftItem()) {
+                const CraftItem result = brewed(bottle.craftItem);
+                if (result != CraftItem::None) bottle.craftItem = result;
             }
         }
         ingredient = {};
@@ -1615,9 +1634,9 @@
         // POTION_FX: swirls around the player while a potion effect is active (the colour is the
         // average of the active effects, like vanilla).
         {
-            static_assert(StatusEffects::TypeCount == 9,
+            static_assert(StatusEffects::TypeCount == 11,
                           "POTION_FX: add a colour for the new effect to EffectColors");
-            static constexpr float EffectColors[9][3] = {
+            static constexpr float EffectColors[11][3] = {
                 {0.20f, 0.92f, 1.00f},   // Speed
                 {0.89f, 0.60f, 0.23f},   // Fire Resistance
                 {0.12f, 0.12f, 0.63f},   // Night Vision
@@ -1627,6 +1646,8 @@
                 {0.35f, 0.46f, 0.33f},   // Hunger
                 {0.31f, 0.58f, 0.19f},   // Poison
                 {0.33f, 0.11f, 0.29f},   // Nausea
+                {0.35f, 0.42f, 0.51f},   // Slowness
+                {0.28f, 0.30f, 0.28f},   // Weakness
             };
             float swirlRed = 0.0f;
             float swirlGreen = 0.0f;
@@ -4570,7 +4591,8 @@
                     meleeTarget->position.y + meleeTarget->height * 0.6f,
                     meleeTarget->position.z});
             }
-const float damage = toolAttackDamage(heldTool, meleeTarget->mobType())
+const float damage = std::max(0.0f, toolAttackDamage(heldTool, meleeTarget->mobType())
+    - statusEffects.weaknessPenalty())   // FERMENTED_SPIDER_EYE: Weakness
     * (criticalHit ? 1.5f : 1.0f);   // CRIT_DAMAGE: vanilla critical = 1.5x
 const float knockbackPower = toolKnockback(heldTool);
             // SWEEP_FX: a sword hit that is not critical, on the ground, not sprinting.
@@ -5673,6 +5695,15 @@
                             statusEffects.add(EffectType::WaterBreathing, 180.0f);
                         } else if (heldPotion.craftItem == CraftItem::JumpBoostPotion) {
                             statusEffects.add(EffectType::JumpBoost, 180.0f);
+                        } else if (heldPotion.craftItem == CraftItem::SlownessPotion) {
+                            statusEffects.add(EffectType::Slowness, 90.0f);   // FERMENTED_SPIDER_EYE
+                        } else if (heldPotion.craftItem == CraftItem::WeaknessPotion) {
+                            statusEffects.add(EffectType::Weakness, 90.0f);
+                        } else if (heldPotion.craftItem == CraftItem::HarmingPotion) {
+                            // Harming is instant magic damage: armor does not help.
+                            if (survival.damage(6.0f, 0)) soundManager.playGlobalSound(MobSound::PlayerHurt);
+                            ambientParticles.spawnPotionBurst(
+                                player.position(), 0.40f, 0.05f, 0.07f);   // POTION_FX
                         } else if (heldPotion.craftItem == CraftItem::MilkBucket) {
                             statusEffects.clear();   // MILK_BUCKET: milk cures every effect
                         } else {
''',
    'src/Inventory.hpp': r'''--- a/src/Inventory.hpp
+++ b/src/Inventory.hpp
@@ -297,7 +297,11 @@
     Arrow = 168,   // SKELETON
     String = 169,   // SPIDER_LOOT
     SpiderEye = 170,   // SPIDER_LOOT
-    Count = 171
+    FermentedSpiderEye = 171,   // FERMENTED_SPIDER_EYE
+    SlownessPotion = 172,   // FERMENTED_SPIDER_EYE
+    HarmingPotion = 173,   // FERMENTED_SPIDER_EYE
+    WeaknessPotion = 174,   // FERMENTED_SPIDER_EYE
+    Count = 175
 };
 
 inline bool isValidCraftItem(CraftItem item) {
@@ -317,7 +321,10 @@
         || item == CraftItem::NightVisionPotion
         || item == CraftItem::RegenerationPotion
         || item == CraftItem::WaterBreathingPotion
-        || item == CraftItem::JumpBoostPotion;
+        || item == CraftItem::JumpBoostPotion
+        || item == CraftItem::SlownessPotion
+        || item == CraftItem::HarmingPotion
+        || item == CraftItem::WeaknessPotion;
 }
 // ...and everything that fits in a brewing stand's three bottle slots.
 inline bool isBrewingBottle(CraftItem item) {
''',
    'src/Inventory.cpp': r'''--- a/src/Inventory.cpp
+++ b/src/Inventory.cpp
@@ -1129,6 +1129,10 @@
     case CraftItem::Arrow: return "Arrow";   // SKELETON
     case CraftItem::String: return "String";   // SPIDER_LOOT
     case CraftItem::SpiderEye: return "Spider Eye";   // SPIDER_LOOT
+    case CraftItem::FermentedSpiderEye: return "Fermented Spider Eye";   // FERMENTED_SPIDER_EYE
+    case CraftItem::SlownessPotion: return "Potion of Slowness";   // FERMENTED_SPIDER_EYE
+    case CraftItem::HarmingPotion: return "Potion of Harming";   // FERMENTED_SPIDER_EYE
+    case CraftItem::WeaknessPotion: return "Potion of Weakness";   // FERMENTED_SPIDER_EYE
     case CraftItem::SlimeBall: return "Slime Ball";   // SLIME_LOOT
     case CraftItem::RawCod: return "Raw Cod";   // FISH_ITEMS
     case CraftItem::RawSalmon: return "Raw Salmon";   // FISH_ITEMS
''',
    'src/TextureAtlas.hpp': r'''--- a/src/TextureAtlas.hpp
+++ b/src/TextureAtlas.hpp
@@ -180,6 +180,10 @@
     Arrow,   // SKELETON
     String,   // SPIDER_LOOT: tile 215
     SpiderEye,   // SPIDER_LOOT: tile 216 (UiRows raised to 37 = 222 tiles)
+    FermentedSpiderEye,   // FERMENTED_SPIDER_EYE: tile 217
+    SlownessPotion,   // FERMENTED_SPIDER_EYE: tile 218
+    HarmingPotion,   // FERMENTED_SPIDER_EYE: tile 219
+    WeaknessPotion,   // FERMENTED_SPIDER_EYE: tile 220 (the atlas has tiles up to 221)
 };
 
 struct LoadedImage {
''',
    'src/TextureAtlas.cpp': r'''--- a/src/TextureAtlas.cpp
+++ b/src/TextureAtlas.cpp
@@ -126,6 +126,11 @@
                   && static_cast<int>(UiTextureTile::SpiderEye)
                       < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
               "String / spider eye tiles must fit the UI atlas (raise UiRows first)");
+static_assert(static_cast<int>(UiTextureTile::FermentedSpiderEye) == 217
+                  && static_cast<int>(UiTextureTile::WeaknessPotion) == 220
+                  && static_cast<int>(UiTextureTile::WeaknessPotion)
+                      < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
+              "Fermented spider eye tiles must fit the UI atlas (raise UiRows first)");
 static_assert(static_cast<int>(UiTextureTile::MelonSlice) == 165
                   && static_cast<int>(UiTextureTile::GoldNugget) == 166
                   && static_cast<int>(UiTextureTile::GlisteringMelonSlice) == 167,
@@ -885,6 +890,7 @@
         {static_cast<int>(UiTextureTile::Arrow), "arrow.png"},
         {static_cast<int>(UiTextureTile::String), "string.png"},       // SPIDER_LOOT
         {static_cast<int>(UiTextureTile::SpiderEye), "spider_eye.png"},   // SPIDER_LOOT
+        {static_cast<int>(UiTextureTile::FermentedSpiderEye), "fermented_spider_eye.png"},   // FERMENTED_SPIDER_EYE
     };
     for (const SkeletonIcon& entry : skeletonIcons) {
         LoadedImage icon;
@@ -896,6 +902,30 @@
             std::cerr << "Could not add item texture '" << iconPath << "'\n";
         }
     }
+    // FERMENTED_SPIDER_EYE: the three potions it makes. A missing png falls back to a
+    // similar potion so they are never invisible.
+    struct FermentedPotionIcon {
+        int tile;
+        const char* file;
+        const char* fallback;
+    };
+    const FermentedPotionIcon fermentedPotions[] = {
+        {static_cast<int>(UiTextureTile::SlownessPotion), "slowness_potion.png", "speed_potion.png"},
+        {static_cast<int>(UiTextureTile::HarmingPotion), "harming_potion.png", "healing_potion.png"},
+        {static_cast<int>(UiTextureTile::WeaknessPotion), "weakness_potion.png", "speed_potion.png"},
+    };
+    for (const FermentedPotionIcon& entry : fermentedPotions) {
+        LoadedImage icon;
+        const std::filesystem::path iconPath = directory / "items" / entry.file;
+        if (!loadPngRgba(iconPath.string(), icon)) {
+            std::cerr << "Using " << entry.fallback << " instead of '" << iconPath << "'\n";
+            (void)loadPngRgba((directory / "items" / entry.fallback).string(), icon);
+        }
+        if (!copyAtlasTile(atlas, icon, entry.tile, TextureAtlasLayout::UiTileSize,
+                           TextureAtlasLayout::UiPadding, TextureAtlasLayout::UiColumns)) {
+            std::cerr << "Could not add potion item texture '" << iconPath << "'\n";
+        }
+    }
     return true;
 }
 
''',
    'src/DroppedItems.cpp': r'''--- a/src/DroppedItems.cpp
+++ b/src/DroppedItems.cpp
@@ -52,6 +52,10 @@
     case CraftItem::MilkBucket: return static_cast<int>(UiTextureTile::MilkBucket);   // MILK_BUCKET
     case CraftItem::String: return static_cast<int>(UiTextureTile::String);   // SPIDER_LOOT
     case CraftItem::SpiderEye: return static_cast<int>(UiTextureTile::SpiderEye);   // SPIDER_LOOT
+    case CraftItem::FermentedSpiderEye: return static_cast<int>(UiTextureTile::FermentedSpiderEye);   // FERMENTED_SPIDER_EYE
+    case CraftItem::SlownessPotion: return static_cast<int>(UiTextureTile::SlownessPotion);   // FERMENTED_SPIDER_EYE
+    case CraftItem::HarmingPotion: return static_cast<int>(UiTextureTile::HarmingPotion);   // FERMENTED_SPIDER_EYE
+    case CraftItem::WeaknessPotion: return static_cast<int>(UiTextureTile::WeaknessPotion);   // FERMENTED_SPIDER_EYE
     case CraftItem::HorseArmorLeather: return static_cast<int>(UiTextureTile::HorseArmorLeather);
     case CraftItem::HorseArmorCopper: return static_cast<int>(UiTextureTile::HorseArmorCopper);
     case CraftItem::HorseArmorIron: return static_cast<int>(UiTextureTile::HorseArmorIron);
@@ -1168,6 +1172,10 @@
             {CraftItem::MilkBucket, {"milk_bucket", "water_bucket"}},
             {CraftItem::String, {"string"}},
             {CraftItem::SpiderEye, {"spider_eye"}},
+            {CraftItem::FermentedSpiderEye, {"fermented_spider_eye"}},
+            {CraftItem::SlownessPotion, {"slowness_potion", "speed_potion"}},
+            {CraftItem::HarmingPotion, {"harming_potion", "healing_potion"}},
+            {CraftItem::WeaknessPotion, {"weakness_potion", "speed_potion"}},
         };
         for (const IconModel& entry : overrides) {
             VoxelModel& model = craftVoxels[static_cast<std::size_t>(entry.item)];
''',
    'src/HandRenderer.hpp': r'''--- a/src/HandRenderer.hpp
+++ b/src/HandRenderer.hpp
@@ -370,6 +370,10 @@
             case CraftItem::MilkBucket: return static_cast<int>(UiTextureTile::MilkBucket);   // MILK_BUCKET
             case CraftItem::String: return static_cast<int>(UiTextureTile::String);   // SPIDER_LOOT
             case CraftItem::SpiderEye: return static_cast<int>(UiTextureTile::SpiderEye);   // SPIDER_LOOT
+            case CraftItem::FermentedSpiderEye: return static_cast<int>(UiTextureTile::FermentedSpiderEye);   // FERMENTED_SPIDER_EYE
+            case CraftItem::SlownessPotion: return static_cast<int>(UiTextureTile::SlownessPotion);   // FERMENTED_SPIDER_EYE
+            case CraftItem::HarmingPotion: return static_cast<int>(UiTextureTile::HarmingPotion);   // FERMENTED_SPIDER_EYE
+            case CraftItem::WeaknessPotion: return static_cast<int>(UiTextureTile::WeaknessPotion);   // FERMENTED_SPIDER_EYE
             case CraftItem::RawCod: return static_cast<int>(UiTextureTile::RawCod);   // FISH_ITEMS
             case CraftItem::RawSalmon: return static_cast<int>(UiTextureTile::RawSalmon);   // FISH_ITEMS
             case CraftItem::TropicalFish: return static_cast<int>(UiTextureTile::TropicalFish);   // FISH_ITEMS
''',
    'src/InventoryUI.cpp': r'''--- a/src/InventoryUI.cpp
+++ b/src/InventoryUI.cpp
@@ -1077,6 +1077,10 @@
            || item == CraftItem::MilkBucket   // MILK_BUCKET
            || item == CraftItem::String   // SPIDER_LOOT
            || item == CraftItem::SpiderEye
+           || item == CraftItem::FermentedSpiderEye   // FERMENTED_SPIDER_EYE
+           || item == CraftItem::SlownessPotion
+           || item == CraftItem::HarmingPotion
+           || item == CraftItem::WeaknessPotion
            || item == CraftItem::FireResistancePotion) {
         // Sugar and sugar cane use their item sprites from the same atlas.
 
@@ -1141,6 +1145,10 @@
         : item == CraftItem::MilkBucket ? UiTextureTile::MilkBucket   // MILK_BUCKET
         : item == CraftItem::String ? UiTextureTile::String   // SPIDER_LOOT
         : item == CraftItem::SpiderEye ? UiTextureTile::SpiderEye
+        : item == CraftItem::FermentedSpiderEye ? UiTextureTile::FermentedSpiderEye   // FERMENTED_SPIDER_EYE
+        : item == CraftItem::SlownessPotion ? UiTextureTile::SlownessPotion
+        : item == CraftItem::HarmingPotion ? UiTextureTile::HarmingPotion
+        : item == CraftItem::WeaknessPotion ? UiTextureTile::WeaknessPotion
         : item == CraftItem::HorseArmorLeather ? UiTextureTile::HorseArmorLeather
         : item == CraftItem::HorseArmorCopper ? UiTextureTile::HorseArmorCopper
         : item == CraftItem::HorseArmorIron ? UiTextureTile::HorseArmorIron
@@ -2056,6 +2064,8 @@
         case EffectType::Hunger: return assets.hungerEffectIcon;
         case EffectType::Poison: return assets.poisonEffectIcon;
         case EffectType::Nausea: return assets.nauseaEffectIcon;
+        case EffectType::Slowness: return assets.slownessEffectIcon;
+        case EffectType::Weakness: return assets.weaknessEffectIcon;
         default: return 0;
     }
 }
''',
    'src/UiAssets.hpp': r'''--- a/src/UiAssets.hpp
+++ b/src/UiAssets.hpp
@@ -85,6 +85,8 @@
     GLuint hungerEffectIcon{0};          // gui/hunger.png
     GLuint poisonEffectIcon{0};          // gui/poison.png
     GLuint nauseaEffectIcon{0};          // gui/nausea.png
+    GLuint slownessEffectIcon{0};        // gui/slowness.png
+    GLuint weaknessEffectIcon{0};        // gui/weakness.png
 
     bool hasFont() const { return font != 0; }
 };
''',
    'src/UiAssets.cpp': r'''--- a/src/UiAssets.cpp
+++ b/src/UiAssets.cpp
@@ -311,6 +311,10 @@
         directory + "/gui/poison.png"});
     assets.nauseaEffectIcon = loadFirstTexture("nausea.png", {
         directory + "/gui/nausea.png"});
+    assets.slownessEffectIcon = loadFirstTexture("slowness.png", {
+        directory + "/gui/slowness.png"});
+    assets.weaknessEffectIcon = loadFirstTexture("weakness.png", {
+        directory + "/gui/weakness.png"});
     LoadedImage chest;
     if (loadPngRgba(directory + "/entity/chest/normal.png", chest)
         && chest.width == 64 && chest.height == 64) {
@@ -391,7 +395,8 @@
                                assets.waterBreathingEffectIcon,
                                assets.jumpBoostEffectIcon,
                                assets.hungerEffectIcon, assets.poisonEffectIcon,
-                               assets.nauseaEffectIcon};
+                               assets.nauseaEffectIcon, assets.slownessEffectIcon,
+                               assets.weaknessEffectIcon};
     for (GLuint texture : textures) {
         if (texture != 0) glDeleteTextures(1, &texture);
     }
''',
    'src/StatusEffects.hpp': r'''--- a/src/StatusEffects.hpp
+++ b/src/StatusEffects.hpp
@@ -20,6 +20,8 @@
     Hunger,
     Poison,
     Nausea,
+    Slowness,
+    Weakness,
     Count
 };
 
@@ -39,6 +41,8 @@
         case EffectType::Hunger: return {"Hunger", false};
         case EffectType::Poison: return {"Poison", false};
         case EffectType::Nausea: return {"Nausea", false};
+        case EffectType::Slowness: return {"Slowness", false};
+        case EffectType::Weakness: return {"Weakness", false};
         default: return {"", true};
     }
 }
@@ -79,10 +83,22 @@
     int amplifier(EffectType type) const { return entries_[index(type)].amplifier; }
 
     // ---- What the effects do (gameplay hooks) ----
-    // Speed: +20% movement per level (Speed II = +40%).
+    // Speed: +20% movement per level, Slowness: -15% per level. They add up like in
+    // vanilla (Speed I + Slowness I = +5%) and never go below 10%.
     float speedMultiplier() const {
-        return active(EffectType::Speed)
-            ? 1.0f + 0.2f * static_cast<float>(amplifier(EffectType::Speed) + 1) : 1.0f;
+        float change = 0.0f;
+        if (active(EffectType::Speed)) {
+            change += 0.2f * static_cast<float>(amplifier(EffectType::Speed) + 1);
+        }
+        if (active(EffectType::Slowness)) {
+            change -= 0.15f * static_cast<float>(amplifier(EffectType::Slowness) + 1);
+        }
+        return std::max(0.1f, 1.0f + change);
+    }
+    // Weakness: your melee hits do 4 damage less per level (never below 0).
+    float weaknessPenalty() const {
+        return active(EffectType::Weakness)
+            ? 4.0f * static_cast<float>(amplifier(EffectType::Weakness) + 1) : 0.0f;
     }
     // Fire Resistance: no burn damage.
     bool fireImmune() const { return active(EffectType::FireResistance); }
''',
    'src/Crafting.hpp': r'''--- a/src/Crafting.hpp
+++ b/src/Crafting.hpp
@@ -208,6 +208,7 @@
     HorseArmorIron,
     HorseArmorGold,
     HorseArmorDiamond,
+    FermentedSpiderEye,   // FERMENTED_SPIDER_EYE
 Count
 };
 
''',
    'src/Crafting.cpp': r'''--- a/src/Crafting.cpp
+++ b/src/Crafting.cpp
@@ -697,7 +697,12 @@
     {CraftRecipeId::HorseArmorGold, "Golden Horse Armor",
      {Block::Air, CraftItem::GoldIngot, 7}, {}, CraftItem::HorseArmorGold, ToolType::None, 1},
     {CraftRecipeId::HorseArmorDiamond, "Diamond Horse Armor",
-     {Block::Air, CraftItem::Diamond, 7}, {}, CraftItem::HorseArmorDiamond, ToolType::None, 1}
+     {Block::Air, CraftItem::Diamond, 7}, {}, CraftItem::HorseArmorDiamond, ToolType::None, 1},
+    // FERMENTED_SPIDER_EYE: spider eye + brown mushroom + sugar, in any order.
+    {CraftRecipeId::FermentedSpiderEye, "Fermented Spider Eye",
+     {Block::Air, CraftItem::SpiderEye, 1}, {Block::BrownMushroom, CraftItem::None, 1},
+     CraftItem::FermentedSpiderEye, ToolType::None, 1, ArmorType::None,
+     {Block::Air, CraftItem::Sugar, 1}}
 }};
 
 #undef CONCRETE_POWDER_RECIPE
@@ -1429,7 +1434,11 @@
                          GoldIngotMaterial, {}, GoldIngotMaterial}},
     {3, 3, false, true, {DiamondItemMaterial, {}, DiamondItemMaterial,
                          DiamondItemMaterial, DiamondItemMaterial, DiamondItemMaterial,
-                         DiamondItemMaterial, {}, DiamondItemMaterial}}
+                         DiamondItemMaterial, {}, DiamondItemMaterial}},
+    // FERMENTED_SPIDER_EYE: shapeless, three ingredients.
+    {3, 1, true, true, {{Block::Air, CraftItem::SpiderEye, 1},
+                        {Block::BrownMushroom, CraftItem::None, 1},
+                        {Block::Air, CraftItem::Sugar, 1}}}
 }};
 
 constexpr CraftPattern InvalidPattern{};
''',
    '*/generate_atlas.py': r'''--- a/*/generate_atlas.py
+++ b/*/generate_atlas.py
@@ -759,6 +759,18 @@
     generate_tinted_potion(source_dir, "jump_boost_potion.png", (70, 235, 90))
 
 
+def generate_slowness_potion(source_dir):
+    generate_tinted_potion(source_dir, "slowness_potion.png", (115, 135, 170))
+
+
+def generate_harming_potion(source_dir):
+    generate_tinted_potion(source_dir, "harming_potion.png", (160, 30, 50))
+
+
+def generate_weakness_potion(source_dir):
+    generate_tinted_potion(source_dir, "weakness_potion.png", (135, 145, 135))
+
+
 def generate_tinted_potion(source_dir, output_name, color):
     source_dir = Path(source_dir)
     bottle_path = resolve_tile_path(source_dir, "items/potion.png")
@@ -1172,6 +1184,9 @@
     generate_regeneration_potion(source_dir)
     generate_water_breathing_potion(source_dir)
     generate_jump_boost_potion(source_dir)
+    generate_slowness_potion(source_dir)
+    generate_harming_potion(source_dir)
+    generate_weakness_potion(source_dir)
     specifications = (
         (BLOCK_TILES, BLOCK_TILE_SIZE, BLOCK_COLUMNS, BLOCK_ROWS, "atlas.png"),
         (UI_TILES, UI_TILE_SIZE, UI_COLUMNS, UI_ROWS, "ui_atlas.png"),
''',
}

FULL_FILES = {}


def split_hunks(patch_text):
    header, hunks, current = [], [], None
    for line in patch_text.splitlines(keepends=True):
        if line.startswith("@@ "):
            current = [line]
            hunks.append(current)
        elif current is None:
            header.append(line)
        else:
            current.append(line)
    return "".join(header), ["".join(hunk) for hunk in hunks]


def run_patch(target, patch_text, extra, fuzz="2"):
    with tempfile.NamedTemporaryFile("w", suffix=".patch", delete=False,
                                     encoding="utf-8", newline="\n") as handle:
        handle.write(patch_text)
        patch_file = handle.name
    try:
        return subprocess.run(
            ["patch", "-l", "-F" + fuzz, "--no-backup-if-mismatch", "-r", os.devnull,
             "-i", patch_file] + extra + [target],
            capture_output=True, text=True, stdin=subprocess.DEVNULL)
    finally:
        os.unlink(patch_file)


def describe(hunk):
    lines = hunk.splitlines()
    changed = [l for l in lines[1:] if l[:1] in "+-" and l[1:].strip()]
    return "%s   e.g. %s" % (lines[0].split("@@")[1].strip(),
                             changed[0][:90] if changed else "")


def patch_file(full_path, patch_text, work_dir):
    """Applies every hunk to a temporary copy. Returns (work_copy, results, failed)."""
    header, hunks = split_hunks(patch_text)
    work = os.path.join(work_dir, os.path.basename(full_path))
    shutil.copyfile(full_path, work)
    results, failed = [], []
    for number, hunk in enumerate(hunks, 1):
        text = header + hunk
        # Looser matching here: a hunk whose new lines are already in the file counts as
        # applied even if you edited its surrounding lines.
        if run_patch(work, text, ["-R", "--dry-run"], fuzz="3").returncode == 0:
            results.append("already")
        elif run_patch(work, text, ["-N"]).returncode == 0:
            results.append("applied")
        else:
            results.append("failed")
            failed.append((number, hunk))
    return work, results, failed


def locate(root, path, chosen):
    """A path starting with */ is searched for in the whole project."""
    if not path.startswith("*/"):
        return os.path.join(root, path)
    if chosen:
        return os.path.abspath(chosen)
    name = path[2:]
    preferred = os.path.join(root, "assets", "textures", name)   # where the game's generator lives
    if os.path.isfile(preferred):
        return preferred
    found = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (".git", "build", "node_modules", "__pycache__")]
        if name in files:
            found.append(os.path.join(folder, name))
    if len(found) > 1:
        print("[SEVERAL ] %s exists %d times: %s" % (name, len(found),
              ", ".join(os.path.relpath(p, root) for p in found)))
        print("             run again with --generator <the one your build uses>")
        return None
    return found[0] if found else None


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=".", help="project root (default: current folder)")
    parser.add_argument("--dry-run", action="store_true", help="change nothing, only report")
    parser.add_argument("--partial", action="store_true",
                        help="apply the hunks that fit even if others fail (writes .rej files)")
    parser.add_argument("--generator", help="path of generate_atlas.py if there are several copies")
    args = parser.parse_args()
    root = os.path.abspath(args.root)

    if shutil.which("patch") is None:
        sys.exit("The 'patch' program is missing. Install it with: sudo apt install patch")
    if not os.path.isfile(os.path.join(root, "src", "main.cpp")):
        sys.exit("src/main.cpp not found: run this from the project root or pass --root.")

    problems = changed = 0
    with tempfile.TemporaryDirectory() as work_dir:
        for path, patch_text in PATCHES.items():
            full_path = locate(root, path, args.generator)
            if full_path is None or not os.path.isfile(full_path):
                if path in FULL_FILES:
                    print("[new     ] %s (file did not exist)" % path)
                    if not args.dry_run:
                        with open(full_path, "w", encoding="utf-8", newline="\n") as handle:
                            handle.write(FULL_FILES[path])
                        changed += 1
                else:
                    print("[MISSING ] %s: file not found, skipped" % path)
                    problems += 1
                continue

            work, results, failed = patch_file(full_path, patch_text, work_dir)
            applied = results.count("applied")
            already = results.count("already")
            if failed and not args.partial:
                print("[CONFLICT] %s: left untouched, %d hunk(s) do not fit your version:"
                      % (path, len(failed)))
                for number, hunk in failed:
                    print("             hunk %d: %s" % (number, describe(hunk)))
                problems += 1
                continue
            if applied == 0 and not failed:
                print("[done    ] %s: already contains the changes" % path)
                continue
            summary = "%d hunk(s) applied, %d already there" % (applied, already)
            if args.dry_run:
                print("[would   ] %s: %s%s" % (path, summary,
                      ", %d would go to .rej" % len(failed) if failed else ""))
                continue
            backup = full_path + BACKUP_SUFFIX
            if not os.path.exists(backup):
                shutil.copy2(full_path, backup)
            shutil.copyfile(work, full_path)
            if failed:
                header = split_hunks(patch_text)[0]
                with open(full_path + ".rej", "w", encoding="utf-8") as handle:
                    handle.write(header + "".join(hunk for _, hunk in failed))
                print("[PARTIAL ] %s: %s; %d hunk(s) saved in %s.rej"
                      % (path, summary, len(failed), path))
                problems += 1
            else:
                print("[patched ] %s: %s" % (path, summary))
            changed += 1

    print()
    if args.dry_run:
        print("Dry run finished: nothing was changed.")
    else:
        print("%d file(s) changed. Backups end with %s" % (changed, BACKUP_SUFFIX))
    if problems:
        print("%d file(s) need attention (see above); send me those lines and I will fix them."
              % problems)
        sys.exit(1)
    print("Now run your build (cbuild).")


if __name__ == "__main__":
    main()
