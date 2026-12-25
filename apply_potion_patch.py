#!/usr/bin/env python3
"""Applies the Golden Carrot / potions / effect-system changes to the project.

Run it from the project root (the folder that contains src/ and tests/):

    python3 apply_potion_patch.py --dry-run     # only report what would happen
    python3 apply_potion_patch.py               # apply

How it stays safe:
  * Every change is a small context-based hunk, applied one by one with `patch`,
    so only the lines that need to change are touched; your own edits elsewhere
    stay exactly as they are.
  * A hunk that is already in your file is detected and skipped, so the script
    can be run again at any time.
  * If a hunk cannot be placed (you edited those exact lines), the whole file is
    left untouched and the failing hunks are listed. --partial applies the hunks
    that fit anyway and writes the others to <file>.rej.
  * Before the first change, every file is copied to <name>.before_potion_patch.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

BACKUP_SUFFIX = ".before_potion_patch"

PATCHES = {
    'src/main.cpp': r'''--- a/src/main.cpp
+++ b/src/main.cpp
@@ -15,6 +15,7 @@
 #include "CelestialRenderer.hpp"
 #include "Furnace.hpp"
 #include "Chest.hpp"
+#include "StatusEffects.hpp"
 #include "entities/core/EntityManager.hpp"
 #include "entities/mobs/PassiveMobSpawnRules.hpp"
 #include "entities/mobs/hostile/zombie/Zombie.hpp"
@@ -792,9 +793,7 @@
     int brewingStandY = 0;
     int brewingStandZ = 0;
     float brewingProgress = 0.0f;
-    float speedEffectSeconds = 0.0f;
-    float fireResistanceEffectSeconds = 0.0f;
-    bool healingEffectActive = false;
+    StatusEffects statusEffects;
     {
         std::string furnaceLoadError;
         if (!loadFurnaces(worldDirectory, furnaces, furnaceLoadError)) {
@@ -870,12 +869,16 @@
     };
     float fireBurnTimer = 0.0f;
     // HOLD_TO_EAT: hold the right mouse button with food in hand, like Minecraft.
-    constexpr float EatSeconds = 1.6f;       // 32 ticks
     constexpr float EatFirstBiteSeconds = 0.35f;
     constexpr float EatBiteInterval = 0.2f;  // a bite every 4 ticks
     float eatTimer = -1.0f;                  // seconds eaten so far, -1 = not eating
     float eatBiteTimer = 0.0f;
     std::size_t eatSlot = 0;
+    // HOLD_TO_DRINK: potions are drunk like food: hold the right mouse button.
+    constexpr float DrinkSeconds = 1.6f;     // 32 ticks, same as vanilla
+    float drinkTimer = -1.0f;                // seconds drunk so far, -1 = not drinking
+    float drinkSoundTimer = 0.0f;
+    std::size_t drinkSlot = 0;
     float fireDamageCooldown = 0.0f;
     float sleepTimer = -1.0f;        // BED: -1 = awake
     bool sleepSkipped = false;
@@ -958,20 +961,16 @@
     };
     const auto brewingSlotAccepts = [&](int slot, const ItemStack& item) {
         if (slot >= 0 && slot < 3) {
-            return item.isCraftItem()
-                && (item.craftItem == CraftItem::EmptyGlassBottle
-                    || item.craftItem == CraftItem::WaterBottle
-                    || item.craftItem == CraftItem::AwkwardPotion
-                    || item.craftItem == CraftItem::SpeedPotion
-                    || item.craftItem == CraftItem::HealingPotion
-                    || item.craftItem == CraftItem::FireResistancePotion);
+            return item.isCraftItem() && isBrewingBottle(item.craftItem);
         }
         if (slot == 3) return isBrewingFuel(item);
         return slot == 4 && item.isCraftItem()
             && (item.craftItem == CraftItem::NetherWart
                 || item.craftItem == CraftItem::Sugar
                 || item.craftItem == CraftItem::GlisteringMelonSlice
-                || item.craftItem == CraftItem::MagmaCream);
+                || item.craftItem == CraftItem::MagmaCream
+                || item.craftItem == CraftItem::GoldenCarrot   // night vision
+                || item.craftItem == CraftItem::GoldNugget);   // regeneration (TEMPORARY: stands in for Ghast Tear)
     };
     // Brewing stands use five position-keyed container slots: three bottles, plank fuel,
     // and a Nether Wart ingredient. The existing save path keeps them persistent.
@@ -1058,19 +1057,37 @@
             return false;
         }
         const CraftItem reagent = ingredient.craftItem;
-        const CraftItem inputPotion = reagent == CraftItem::NetherWart
-            ? CraftItem::WaterBottle
-            : (reagent == CraftItem::Sugar
-                || reagent == CraftItem::GlisteringMelonSlice
-                || reagent == CraftItem::MagmaCream)
-                ? CraftItem::AwkwardPotion : CraftItem::None;
-        const CraftItem outputPotion = reagent == CraftItem::NetherWart
-            ? CraftItem::AwkwardPotion
-            : reagent == CraftItem::Sugar ? CraftItem::SpeedPotion
-            : reagent == CraftItem::GlisteringMelonSlice
-                ? CraftItem::HealingPotion
-            : reagent == CraftItem::MagmaCream
-                ? CraftItem::FireResistancePotion : CraftItem::None;
+        // reagent -> the bottle it needs and the bottle it makes
+        CraftItem inputPotion = CraftItem::None;
+        CraftItem outputPotion = CraftItem::None;
+        switch (reagent) {
+        case CraftItem::NetherWart:
+            inputPotion = CraftItem::WaterBottle;
+            outputPotion = CraftItem::AwkwardPotion;
+            break;
+        case CraftItem::Sugar:
+            inputPotion = CraftItem::AwkwardPotion;
+            outputPotion = CraftItem::SpeedPotion;
+            break;
+        case CraftItem::GlisteringMelonSlice:
+            inputPotion = CraftItem::AwkwardPotion;
+            outputPotion = CraftItem::HealingPotion;
+            break;
+        case CraftItem::MagmaCream:
+            inputPotion = CraftItem::AwkwardPotion;
+            outputPotion = CraftItem::FireResistancePotion;
+            break;
+        case CraftItem::GoldenCarrot:
+            inputPotion = CraftItem::AwkwardPotion;
+            outputPotion = CraftItem::NightVisionPotion;
+            break;
+        case CraftItem::GoldNugget:   // TEMPORARY: stands in for the Ghast Tear
+            inputPotion = CraftItem::AwkwardPotion;
+            outputPotion = CraftItem::RegenerationPotion;
+            break;
+        default:
+            break;
+        }
         if (inputPotion == CraftItem::None || outputPotion == CraftItem::None) {
             progress = 0.0f;
             return false;
@@ -1397,9 +1414,8 @@
     while (!glfwWindowShouldClose(window)) {
         const double now = glfwGetTime();
         const float deltaTime = std::min(static_cast<float>(now - lastTime), 0.05f);
-        speedEffectSeconds = std::max(0.0f, speedEffectSeconds - deltaTime);
-        fireResistanceEffectSeconds = std::max(
-            0.0f, fireResistanceEffectSeconds - deltaTime);
+        statusEffects.update(deltaTime);
+        (void)survival.heal(statusEffects.regenerationHealing(deltaTime));
         lastTime = now;
         dayNight.update(deltaTime);
         // BED: the fade-out / time jump / fade-in sequence.
@@ -1583,7 +1599,7 @@
         if (!inventoryOpen && !craftingOpen && sleepTimer < 0.0f
             && world.isChunkLoadedAt(static_cast<int>(std::floor(player.position().x)),
                                   static_cast<int>(std::floor(player.position().z)))) {
-            player.setSpeedMultiplier(speedEffectSeconds > 0.0f ? 1.2f : 1.0f);
+            player.setSpeedMultiplier(statusEffects.speedMultiplier());
             player.update(window, world, camera, deltaTime);
             playerUpdated = true;
         }
@@ -1713,7 +1729,7 @@
         if (player.inWater()) fireBurnTimer = 0.0f;   // WATER_FLOW
         if (fireBurnTimer > 0.0f) {
             fireBurnTimer -= deltaTime;
-            if (fireResistanceEffectSeconds <= 0.0f && fireDamageCooldown <= 0.0f
+            if (!statusEffects.fireImmune() && fireDamageCooldown <= 0.0f
                 && survival.damage(1.0f, inventory)) {
                 soundManager.playGlobalSound(MobSound::PlayerHurt);
                 survival.addExhaustion(0.1f);
@@ -4732,27 +4748,48 @@
                         ? MobSound::WaterBucketFill : MobSound::WaterBucketEmpty);
             }
         }
-        if (!inventoryOpen && !craftingOpen && !worldMouseBlockedUntilRelease
-            && rightClicked && !usedBucket && !usedGlassBottle) {
-            const std::size_t potionSlot =
-                Inventory::MainSlotCount + inventory.selectedHotbar();
-            const ItemStack& heldPotion = inventory.slot(potionSlot);
-            if (heldPotion.isCraftItem()
-                && (heldPotion.craftItem == CraftItem::SpeedPotion
-                    || heldPotion.craftItem == CraftItem::HealingPotion
-                    || heldPotion.craftItem == CraftItem::FireResistancePotion)
-                && inventory.remove(potionSlot, 1)) {
-                if (heldPotion.craftItem == CraftItem::SpeedPotion) {
-                    speedEffectSeconds = 180.0f;
-                } else if (heldPotion.craftItem == CraftItem::FireResistancePotion) {
-                    fireResistanceEffectSeconds = 180.0f;
-                } else {
-                    (void)survival.heal(8.0f);
-                    healingEffectActive = true;
+        // HOLD_TO_DRINK: hold the right mouse button for DrinkSeconds. The hand reuses
+        // the eating animation; the effect only starts when the drink is finished.
+        {
+            const std::size_t selected = Inventory::MainSlotCount + inventory.selectedHotbar();
+            const ItemStack heldPotion = inventory.slot(selected);   // copy: remove() may empty the slot
+            const bool potionInHand = heldPotion.isCraftItem()
+                && isDrinkablePotion(heldPotion.craftItem);
+            const bool canDrink = potionInHand && rightMouseDown && !inventoryOpen
+                && !craftingOpen && !worldMouseBlockedUntilRelease;
+            if (drinkTimer >= 0.0f && (!canDrink || selected != drinkSlot)) {
+                drinkTimer = -1.0f;   // released, switched slot or opened a screen
+            }
+            if (canDrink && drinkTimer < 0.0f && rightClicked
+                && !usedBucket && !usedGlassBottle) {
+                drinkTimer = 0.0f;
+                drinkSlot = selected;
+                drinkSoundTimer = EatFirstBiteSeconds;
+                drankPotion = true;   // this click starts drinking: no other right-click action
+            } else if (canDrink && drinkTimer >= 0.0f) {
+                drinkTimer += deltaTime;
+                drinkSoundTimer -= deltaTime;
+                if (drinkTimer >= DrinkSeconds) {
+                    drinkTimer = -1.0f;
+                    if (inventory.remove(selected, 1)) {
+                        if (heldPotion.craftItem == CraftItem::SpeedPotion) {
+                            statusEffects.add(EffectType::Speed, 180.0f);
+                        } else if (heldPotion.craftItem == CraftItem::FireResistancePotion) {
+                            statusEffects.add(EffectType::FireResistance, 180.0f);
+                        } else if (heldPotion.craftItem == CraftItem::NightVisionPotion) {
+                            statusEffects.add(EffectType::NightVision, 180.0f);
+                        } else if (heldPotion.craftItem == CraftItem::RegenerationPotion) {
+                            statusEffects.add(EffectType::Regeneration, 45.0f);
+                        } else {
+                            (void)survival.heal(8.0f);   // Healing is instant, not a timed effect
+                        }
+                        (void)inventory.add(CraftItem::EmptyGlassBottle, 1);
+                        drankPotion = true;
+                    }
+                } else if (drinkSoundTimer <= 0.0f) {
+                    soundManager.playGlobalSound(MobSound::PlayerEat);
+                    drinkSoundTimer += EatBiteInterval;
                 }
-                (void)inventory.add(CraftItem::EmptyGlassBottle, 1);
-                drankPotion = true;
-                soundManager.playGlobalSound(MobSound::PlayerEat);
             }
         }
         // BRUSH: brushing a calm armadillo drops a scute and wears the brush down.
@@ -4812,7 +4849,7 @@
             }
         }
         bool ateFood = false;
-        // HOLD_TO_EAT: hold the right mouse button for EatSeconds, a bite every 0.2 s.
+        // HOLD_TO_EAT: hold the right mouse button for foodEatSeconds(), a bite every 0.2 s.
         {
             const std::size_t selected = Inventory::MainSlotCount + inventory.selectedHotbar();
             const ItemStack& held = inventory.slot(selected);
@@ -4845,7 +4882,7 @@
             } else if (canEat && eatTimer >= 0.0f) {
                 eatTimer += deltaTime;
                 eatBiteTimer -= deltaTime;
-                if (eatTimer >= EatSeconds) {
+                if (eatTimer >= foodEatSeconds(held.craftItem)) {
                     ateFood = survival.consumeFood(inventory, selected);
                     eatTimer = -1.0f;
                 } else if (eatBiteTimer <= 0.0f) {
@@ -5357,7 +5394,8 @@
             glUniform1f(glGetUniformLocation(program, "daylight"),
                         lighting.brightness);
             glUniform1f(glGetUniformLocation(program, "nightVision"),
-                        nightVision ? 1.0f : 0.0f);   // NIGHT_VISION
+                        std::max(nightVision ? 1.0f : 0.0f,
+                                 statusEffects.nightVisionScale()));   // NIGHT_VISION
             glUniform1f(glGetUniformLocation(program, "windTime"),
                         static_cast<float>(glfwGetTime()));   // WIND_SWAY
             glUniform3f(glGetUniformLocation(program, "fogColor"),
@@ -5478,14 +5516,18 @@
                 handFrame.aspect = aspectRatio;
                 handFrame.fieldOfView = BaseFieldOfView;
                 handFrame.light = lighting.brightness * (0.30f + 0.70f * handExposure);
-                if (nightVision) handFrame.light = std::max(handFrame.light, 0.85f);   // NIGHT_VISION
+                if (nightVision || statusEffects.active(EffectType::NightVision)) {
+                    handFrame.light = std::max(handFrame.light, 0.85f);
+                }   // NIGHT_VISION
                 const bool handBusy = inventoryOpen || craftingOpen || chestOpen
                     || furnaceOpen || brewingStandOpen || worldMouseBlockedUntilRelease;
                 handFrame.swingHeld = leftMouseDown && !handBusy;
                 handFrame.swingNow = rightClicked && !handBusy && !shieldReady
-                    && eatTimer < 0.0f;  // HOLD_TO_EAT: eating has its own animation
+                    && eatTimer < 0.0f && drinkTimer < 0.0f;  // HOLD_TO_EAT/DRINK: own animation
                 handFrame.blocking = shieldReady;
-                handFrame.eatProgress = eatTimer >= 0.0f ? eatTimer / EatSeconds : -1.0f;  // HOLD_TO_EAT
+                handFrame.eatProgress = eatTimer >= 0.0f
+                    ? eatTimer / foodEatSeconds(inventory.slot(eatSlot).craftItem)
+                    : drinkTimer >= 0.0f ? drinkTimer / DrinkSeconds : -1.0f;  // HOLD_TO_EAT/DRINK
                 // THIRD_PERSON: the hand paddles while swimming.
                 const bool handSwims = player.inWater() && !player.isGrounded();
                 swimHandBlend += ((handSwims ? 1.0f : 0.0f) - swimHandBlend)
@@ -5547,8 +5589,7 @@
                                  recipeBook, drawRecipes,
                                  textureAtlas, uiAtlas, program, droppedItems,
                                  survival, armorProtectionPoints(inventory),
-                                 speedEffectSeconds > 0.0f, healingEffectActive,
-                                 fireResistanceEffectSeconds > 0.0f);
+                                 statusEffects);
             }
             // BED: fade to black while sleeping, and the "cannot sleep" message.
             {
@@ -5654,7 +5695,8 @@
                     static_cast<unsigned long long>(waterFlow.pending())));
                 debugLeft.push_back(DebugOverlay::format(
                     "Camera: %s   Night vision: %s", thirdPerson ? "third person" : "first person",
-                    nightVision ? "on" : "off"));
+                    (nightVision || statusEffects.active(EffectType::NightVision))
+                        ? "on" : "off"));
                 debugLeft.push_back(DebugOverlay::format(
                     "Seed: %llu", static_cast<unsigned long long>(world.seed())));
                 const auto glText = [](GLenum name) {
''',
    'src/InventoryUI.cpp': r'''--- a/src/InventoryUI.cpp
+++ b/src/InventoryUI.cpp
@@ -1032,6 +1032,9 @@
            || item == CraftItem::GlisteringMelonSlice
            || item == CraftItem::HealingPotion
            || item == CraftItem::MagmaCream
+           || item == CraftItem::GoldenCarrot   // GOLDEN_CARROT
+           || item == CraftItem::NightVisionPotion   // POTIONS_2
+           || item == CraftItem::RegenerationPotion
            || item == CraftItem::FireResistancePotion) {
         // Sugar and sugar cane use their item sprites from the same atlas.
 
@@ -1088,6 +1091,9 @@
         : item == CraftItem::HealingPotion ? UiTextureTile::HealingPotion
         : item == CraftItem::MagmaCream ? UiTextureTile::MagmaCream
         : item == CraftItem::FireResistancePotion ? UiTextureTile::FireResistancePotion
+        : item == CraftItem::GoldenCarrot ? UiTextureTile::GoldenCarrot   // GOLDEN_CARROT
+        : item == CraftItem::NightVisionPotion ? UiTextureTile::NightVisionPotion   // POTIONS_2
+        : item == CraftItem::RegenerationPotion ? UiTextureTile::RegenerationPotion
         : UiTextureTile::Stick;
         const AtlasUvRect uv = TextureAtlasLayout::uiTileUv(static_cast<int>(tile));
         addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, 1.0f, true,
@@ -1308,8 +1314,7 @@
                        const std::vector<CraftRecipeId>& recipes,
                        GLuint atlas, GLuint uiAtlas, GLuint modelProgram,
                        const DroppedItems& models, const SurvivalStats& survival,
-                       int armorPoints, bool speedEffectActive,
-                       bool healingEffectActive, bool fireResistanceEffectActive) {
+                       int armorPoints, const StatusEffects& effects) {
     if (width <= 0 || height <= 0 || program == 0) return;
     (void)modelProgram;  // blocks are no longer drawn through the 3D model path
     (void)models;
@@ -1410,8 +1415,7 @@
         }
         drawVertices(width, height, uiAtlas);
         drawSurvivalHud(width, height, survival, armorPoints, uiAtlas);
-        drawStatusEffects(width, height, false, speedEffectActive,
-                          healingEffectActive, fireResistanceEffectActive, uiAtlas);
+        drawStatusEffects(width, height, false, effects, uiAtlas);
         return;
     }
 
@@ -1949,65 +1953,165 @@
         drawCount(hand, carried);
         drawVertices(width, height, uiAtlas);
     }
-    drawStatusEffects(width, height, true, speedEffectActive,
-                      healingEffectActive, fireResistanceEffectActive, uiAtlas);
+    drawStatusEffects(width, height, true, effects, uiAtlas,
+                      layout.panel.x + layout.panel.width, layout.panel.y, layout.s);
 }
 
+namespace {
+
+// "3:00" style time, like vanilla's effect duration text.
+std::string formatEffectTime(float seconds) {
+    const int total = std::max(0, static_cast<int>(std::ceil(seconds)));
+    const int secs = total % 60;
+    return std::to_string(total / 60) + ":" + (secs < 10 ? "0" : "") + std::to_string(secs);
+}
+
+// Vanilla: the HUD icon starts flickering during the last 10 seconds.
+float effectBlinkAlpha(float seconds) {
+    const float ticks = seconds * 20.0f;
+    if (ticks > 200.0f) return 1.0f;
+    const float k = static_cast<float>(10 - static_cast<int>(ticks / 20.0f));
+    float alpha = std::clamp(ticks / 10.0f / 5.0f * 0.5f, 0.0f, 0.5f);
+    alpha += std::cos(ticks * 3.14159265f / 5.0f)
+             * std::clamp(k / 10.0f * 0.25f, 0.0f, 0.25f);
+    return std::clamp(alpha, 0.0f, 1.0f);
+}
+
+// Stretches a small bordered texture (corners stay sharp) over any size.
+void appendNineSlice(std::vector<float>& out, float x, float y, float w, float h,
+                     float border, float borderUv) {
+    const float xs[4] = {x, x + border, x + w - border, x + w};
+    const float ys[4] = {y, y + border, y + h - border, y + h};
+    const float us[4] = {0.0f, borderUv, 1.0f - borderUv, 1.0f};
+    for (int row = 0; row < 3; ++row) {
+        for (int col = 0; col < 3; ++col) {
+            appendQuad(out, xs[col], ys[row], xs[col + 1] - xs[col], ys[row + 1] - ys[row],
+                       1.0f, 1.0f, 1.0f, 1.0f, true,
+                       us[col], us[row], us[col + 1], us[row + 1]);
+        }
+    }
+}
+
+GLuint effectIcon(const UiAssets& assets, EffectType type) {
+    switch (type) {
+        case EffectType::Speed: return assets.speedEffectIcon;
+        case EffectType::FireResistance: return assets.fireResistanceEffectIcon;
+        case EffectType::NightVision: return assets.nightVisionEffectIcon;
+        case EffectType::Regeneration: return assets.regenerationEffectIcon;
+        default: return 0;
+    }
+}
+
+// Level shown after the name, like vanilla ("Speed II").
+std::string effectLevelSuffix(int amplifier) {
+    static const char* const numerals[] = {"", " II", " III", " IV", " V",
+                                           " VI", " VII", " VIII", " IX", " X"};
+    return (amplifier >= 0 && amplifier < 10) ? numerals[amplifier]
+                                              : " " + std::to_string(amplifier + 1);
+}
+
+// false = vanilla (HUD shows only the icon; the time is in the inventory screen).
+// true  = also draw the remaining time under each HUD icon.
+constexpr bool ShowTimeUnderHudIcons = false;
+// Border of the background texture in source pixels (24x24 texture).
+constexpr float EffectBackgroundBorder = 3.0f;
+constexpr float EffectBackgroundSize = 24.0f;
+
+}  // namespace
+
 void InventoryUI::drawStatusEffects(int width, int height, bool inventoryOpen,
-                                    bool speedActive, bool healingActive,
-                                    bool fireResistanceActive, GLuint uiAtlas) {
-    if (assets == nullptr || width <= 0 || height <= 0
-        || (!speedActive && !healingActive && !fireResistanceActive)) return;
-    struct EffectEntry { const char* name; GLuint icon; };
-    std::array<EffectEntry, 3> effects{};
+                                    const StatusEffects& statusEffects, GLuint uiAtlas,
+                                    float panelRight, float panelTop, float panelScale) {
+    if (assets == nullptr || width <= 0 || height <= 0) return;
+    struct EffectEntry { std::string name; GLuint icon; float seconds; };
+    std::array<EffectEntry, StatusEffects::TypeCount> effects{};
     int count = 0;
-    if (speedActive) effects[static_cast<std::size_t>(count++)] = {
-        "Speed", assets->speedEffectIcon};
-    if (healingActive) effects[static_cast<std::size_t>(count++)] = {
-        "Instant Health", assets->healingEffectIcon};
-    if (fireResistanceActive) effects[static_cast<std::size_t>(count++)] = {
-        "Fire Resistance", assets->fireResistanceEffectIcon};
-    const float scale = std::max(1.0f, std::floor(static_cast<float>(height) / 360.0f));
-    const float panelWidth = 124.0f * scale;
-    const float panelHeight = 32.0f * scale;
-    const float gap = 2.0f * scale;
-    const float right = static_cast<float>(width) - 4.0f * scale;
-    const float x = inventoryOpen
-        ? std::min(right - panelWidth,
-                   static_cast<float>(width) * 0.5f + 96.0f * scale)
-        : right - panelWidth;
-    const float y = inventoryOpen
-        ? std::max(4.0f * scale,
-                   (static_cast<float>(height) -
-                    (static_cast<float>(count) * panelHeight + (count - 1) * gap)) * 0.5f)
-        : 8.0f * scale;
+    for (std::size_t i = 0; i < StatusEffects::TypeCount; ++i) {
+        const EffectType type = static_cast<EffectType>(i);
+        if (!statusEffects.active(type)) continue;
+        effects[static_cast<std::size_t>(count++)] = {
+            std::string(effectInfo(type).name)
+                + effectLevelSuffix(statusEffects.amplifier(type)),
+            effectIcon(*assets, type), statusEffects.secondsLeft(type)};
+    }
+    if (count == 0) return;
     const GLuint background = assets->effectBackground != 0
         ? assets->effectBackground : assets->effectBackgroundAmbient;
+
+    const auto drawIcon = [&](GLuint icon, float x, float y, float size, float alpha) {
+        if (icon == 0) return;
+        std::vector<float> quad;
+        appendQuad(quad, x, y, size, size, 1.0f, 1.0f, 1.0f, alpha, true,
+                   0.0f, 0.0f, 1.0f, 1.0f);
+        flush(quad, icon, width, height);
+    };
+
+    if (!inventoryOpen) {
+        // ---- In-game HUD: 24x24 boxes, top-right, one row growing to the left ----
+        const float unit = static_cast<float>(gameHotbarSlotSize(width, height)) / 18.0f;
+        const float box = 24.0f * unit;
+        const float step = 25.0f * unit;
+        for (int index = 0; index < count; ++index) {
+            const EffectEntry& effect = effects[static_cast<std::size_t>(index)];
+            const float x = static_cast<float>(width) - step * static_cast<float>(index + 1);
+            const float y = unit;
+            const float alpha = effectBlinkAlpha(effect.seconds);
+            if (background != 0) {
+                std::vector<float> quad;
+                appendQuad(quad, x, y, box, box, 1.0f, 1.0f, 1.0f, alpha, true,
+                           0.0f, 0.0f, 1.0f, 1.0f);
+                flush(quad, background, width, height);
+            } else {
+                vertices.clear();
+                addQuad(x, y, box, box, 0.12f, 0.12f, 0.12f, 0.88f * alpha, false);
+                drawVertices(width, height, uiAtlas);
+            }
+            drawIcon(effect.icon, x + 3.0f * unit, y + 3.0f * unit, 18.0f * unit, alpha);
+            if (ShowTimeUnderHudIcons) {
+                const std::string time = formatEffectTime(effect.seconds);
+                vertices.clear();
+                addText(x + (box - textWidth(time, unit)) * 0.5f, y + box + unit,
+                        time.c_str(), unit, 1.0f, 1.0f, 1.0f, true);
+                drawVertices(width, height, uiAtlas);
+            }
+        }
+        return;
+    }
+
+    // ---- Inventory screen: list to the right of the panel (like vanilla) ----
+    // 120x32 rows with name + time when there is room, else 32x32 icon-only boxes.
+    const float s = std::max(1.0f, panelScale);
+    const float x = panelRight + 2.0f * s;
+    const float space = static_cast<float>(width) - x;
+    if (space < 32.0f * s) return;
+    const bool wide = space >= 120.0f * s;
+    const float rowWidth = (wide ? 120.0f : 32.0f) * s;
+    const float rowHeight = 32.0f * s;
+    float step = 33.0f * s;
+    if (count > 5) step = 132.0f * s / static_cast<float>(count - 1);
     for (int index = 0; index < count; ++index) {
-        const float rowY = y + static_cast<float>(index) * (panelHeight + gap);
-        std::vector<float> row;
+        const EffectEntry& effect = effects[static_cast<std::size_t>(index)];
+        const float y = panelTop + static_cast<float>(index) * step;
         if (background != 0) {
-            appendQuad(row, x, rowY, panelWidth, panelHeight,
-                       1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f, 1.0f, 1.0f);
+            std::vector<float> row;
+            appendNineSlice(row, x, y, rowWidth, rowHeight, EffectBackgroundBorder * s,
+                            EffectBackgroundBorder / EffectBackgroundSize);
             flush(row, background, width, height);
         } else {
-            addQuad(x, rowY, panelWidth, panelHeight,
-                    0.12f, 0.12f, 0.12f, 0.88f, false);
-        }
-        const float iconSize = 24.0f * scale;
-        const float iconX = x + 4.0f * scale;
-        const float iconY = rowY + (panelHeight - iconSize) * 0.5f;
-        if (effects[static_cast<std::size_t>(index)].icon != 0) {
-            std::vector<float> icon;
-            appendQuad(icon, iconX, iconY, iconSize, iconSize,
-                       1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f, 1.0f, 1.0f);
-            flush(icon, effects[static_cast<std::size_t>(index)].icon, width, height);
+            vertices.clear();
+            addQuad(x, y, rowWidth, rowHeight, 0.12f, 0.12f, 0.12f, 0.88f, false);
+            drawVertices(width, height, uiAtlas);
         }
+        drawIcon(effect.icon, x + (wide ? 6.0f : 7.0f) * s, y + 7.0f * s, 18.0f * s, 1.0f);
+        if (!wide) continue;
+        std::string name = effect.name;
+        const float maxTextWidth = rowWidth - 32.0f * s;
+        while (name.size() > 1 && textWidth(name, s) > maxTextWidth) name.pop_back();
+        const std::string time = formatEffectTime(effect.seconds);
         vertices.clear();
-        addText(iconX + iconSize + 4.0f * scale,
-                rowY + (panelHeight - 8.0f * scale) * 0.5f,
-                effects[static_cast<std::size_t>(index)].name, scale,
-                1.0f, 1.0f, 1.0f, true);
+        addText(x + 28.0f * s, y + 6.0f * s, name.c_str(), s, 1.0f, 1.0f, 1.0f, true);
+        addText(x + 28.0f * s, y + 16.0f * s, time.c_str(), s,
+                0.498f, 0.498f, 0.498f, true);
         drawVertices(width, height, uiAtlas);
     }
 }
@@ -2552,12 +2656,7 @@
         const Rect slot = brewingStandSlotRect(layout, index);
         const ItemStack& item = state.slots[static_cast<std::size_t>(index)];
         if (index < 3 && item.isCraftItem()
-            && (item.craftItem == CraftItem::EmptyGlassBottle
-                || item.craftItem == CraftItem::WaterBottle
-                || item.craftItem == CraftItem::AwkwardPotion
-                || item.craftItem == CraftItem::SpeedPotion
-                || item.craftItem == CraftItem::HealingPotion
-                || item.craftItem == CraftItem::FireResistancePotion)) {
+            && isBrewingBottle(item.craftItem)) {
             // Keep the 16px bottle sprite inside the 18px well; this preserves
             // its glass silhouette instead of enlarging the colored liquid.
             addCraftItemIcon(slot.x + s, slot.y + s, 16.0f * s, item.craftItem,
''',
    'src/InventoryUI.hpp': r'''--- a/src/InventoryUI.hpp
+++ b/src/InventoryUI.hpp
@@ -7,6 +7,7 @@
 #include "Furnace.hpp"
 #include "Chest.hpp"
 #include "SurvivalStats.hpp"
+#include "StatusEffects.hpp"
 
 #include <GL/glew.h>
 
@@ -31,8 +32,7 @@
               const std::vector<CraftRecipeId>& recipes,
               GLuint atlas, GLuint uiAtlas, GLuint modelProgram,
               const DroppedItems& models, const SurvivalStats& survival,
-              int armorPoints, bool speedEffectActive, bool healingEffectActive,
-              bool fireResistanceEffectActive);
+              int armorPoints, const StatusEffects& effects);
     // The inventory panel re-centres when the recipe book opens, so every
     // hit-test needs to know whether the book is open.
     bool panelContains(int width, int height, double cursorX, double cursorY,
@@ -114,8 +114,9 @@
     void drawSurvivalHud(int width, int height, const SurvivalStats& survival,
                          int armorPoints, GLuint uiAtlas);
     void drawStatusEffects(int width, int height, bool inventoryOpen,
-                           bool speedActive, bool healingActive,
-                           bool fireResistanceActive, GLuint uiAtlas);
+                           const StatusEffects& statusEffects, GLuint uiAtlas,
+                           float panelRight = 0.0f, float panelTop = 0.0f,
+                           float panelScale = 1.0f);
     void drawVertices(int width, int height, GLuint atlas);
     void flush(const std::vector<float>& data, GLuint texture, int width, int height);
     float textWidth(const std::string& text, float scale) const;
''',
    'src/StatusEffects.hpp': r'''--- a/src/StatusEffects.hpp
+++ b/src/StatusEffects.hpp
@@ -2,6 +2,7 @@
 
 #include <algorithm>
 #include <array>
+#include <cmath>
 #include <cstddef>
 
 // Every timed status effect in the game. To add a new one:
@@ -12,6 +13,8 @@
 enum class EffectType : std::size_t {
     Speed = 0,
     FireResistance,
+    NightVision,
+    Regeneration,
     Count
 };
 
@@ -24,6 +27,8 @@
     switch (type) {
         case EffectType::Speed: return {"Speed", true};
         case EffectType::FireResistance: return {"Fire Resistance", true};
+        case EffectType::NightVision: return {"Night Vision", true};
+        case EffectType::Regeneration: return {"Regeneration", true};
         default: return {"", true};
     }
 }
@@ -52,7 +57,10 @@
     }
 
     // Removes every effect (call this on death, or when drinking milk).
-    void clear() { entries_ = {}; }
+    void clear() {
+        entries_ = {};
+        regenerationTimer_ = 0.0f;
+    }
     void remove(EffectType type) { entries_[index(type)] = {}; }
 
     bool active(EffectType type) const { return entries_[index(type)].seconds > 0.0f; }
@@ -67,6 +75,31 @@
     }
     // Fire Resistance: no burn damage.
     bool fireImmune() const { return active(EffectType::FireResistance); }
+    // Night Vision: 0..1 brightness boost for the shader. During the last 10
+    // seconds it flickers, like vanilla.
+    float nightVisionScale() const {
+        if (!active(EffectType::NightVision)) return 0.0f;
+        const float seconds = secondsLeft(EffectType::NightVision);
+        if (seconds > 10.0f) return 1.0f;
+        return 0.7f + std::sin(seconds * 12.566371f) * 0.3f;
+    }
+    // Regeneration: one health point every 2.5 s at level I (halved per level).
+    // Returns the health to give this frame; call it once per frame after update().
+    float regenerationHealing(float deltaTime) {
+        if (!active(EffectType::Regeneration)) {
+            regenerationTimer_ = 0.0f;
+            return 0.0f;
+        }
+        const float interval =
+            2.5f / static_cast<float>(1 << std::min(amplifier(EffectType::Regeneration), 4));
+        regenerationTimer_ += deltaTime;
+        float healed = 0.0f;
+        while (regenerationTimer_ >= interval) {
+            regenerationTimer_ -= interval;
+            healed += 1.0f;
+        }
+        return healed;
+    }
 
 private:
     struct Entry {
@@ -74,6 +107,7 @@
         int amplifier{0};
     };
     std::array<Entry, TypeCount> entries_{};
+    float regenerationTimer_{0.0f};
 
     static std::size_t index(EffectType type) { return static_cast<std::size_t>(type); }
 };
''',
    'src/Inventory.hpp': r'''--- a/src/Inventory.hpp
+++ b/src/Inventory.hpp
@@ -279,7 +279,10 @@
     FireResistancePotion = 150,
     NautilusShell = 151,
     SlimeBall = 152,   // SLIME_LOOT
-    Count = 153
+    GoldenCarrot = 153,   // GOLDEN_CARROT
+    NightVisionPotion = 154,   // POTIONS_2
+    RegenerationPotion = 155,   // POTIONS_2
+    Count = 156
 };
 
 inline bool isValidCraftItem(CraftItem item) {
@@ -287,6 +290,19 @@
         && item < CraftItem::Count;
 }
 
+// POTIONS: filled bottles that can be drunk...
+inline bool isDrinkablePotion(CraftItem item) {
+    return item == CraftItem::SpeedPotion || item == CraftItem::HealingPotion
+        || item == CraftItem::FireResistancePotion
+        || item == CraftItem::NightVisionPotion
+        || item == CraftItem::RegenerationPotion;
+}
+// ...and everything that fits in a brewing stand's three bottle slots.
+inline bool isBrewingBottle(CraftItem item) {
+    return item == CraftItem::EmptyGlassBottle || item == CraftItem::WaterBottle
+        || item == CraftItem::AwkwardPotion || isDrinkablePotion(item);
+}
+
 // DYES
 inline bool isDyeItem(CraftItem item) {
     return item >= CraftItem::WhiteDye && item <= CraftItem::BlackDye;
''',
    'src/Inventory.cpp': r'''--- a/src/Inventory.cpp
+++ b/src/Inventory.cpp
@@ -1177,6 +1177,9 @@
     case CraftItem::Feather: return "Feather";
     case CraftItem::Egg: return "Egg";
     case CraftItem::NautilusShell: return "Nautilus shell";
+    case CraftItem::GoldenCarrot: return "Golden Carrot";   // GOLDEN_CARROT
+    case CraftItem::NightVisionPotion: return "Potion of Night Vision";   // POTIONS_2
+    case CraftItem::RegenerationPotion: return "Potion of Regeneration";   // POTIONS_2
     case CraftItem::None: return "";
     case CraftItem::Count: break;
     }
''',
    'src/TextureAtlas.hpp': r'''--- a/src/TextureAtlas.hpp
+++ b/src/TextureAtlas.hpp
@@ -154,6 +154,9 @@
 
     NautilusShell,
     SlimeBall,   // SLIME_LOOT
+    GoldenCarrot,   // GOLDEN_CARROT: tile 173
+    NightVisionPotion,   // POTIONS_2: tile 174
+    RegenerationPotion,   // POTIONS_2: tile 175 (UiRows raised to 30)
 };
 
 struct LoadedImage {
''',
    'src/TextureAtlas.cpp': r'''--- a/src/TextureAtlas.cpp
+++ b/src/TextureAtlas.cpp
@@ -76,6 +76,15 @@
                   && static_cast<int>(UiTextureTile::FireResistancePotion)
                       < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
               "Fire resistance potion tile must match generate_atlas.py and fit the UI atlas");
+static_assert(static_cast<int>(UiTextureTile::GoldenCarrot) == 173
+                  && static_cast<int>(UiTextureTile::GoldenCarrot)
+                      < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
+              "Golden carrot tile must fit the UI atlas");
+static_assert(static_cast<int>(UiTextureTile::NightVisionPotion) == 174
+                  && static_cast<int>(UiTextureTile::RegenerationPotion) == 175
+                  && static_cast<int>(UiTextureTile::RegenerationPotion)
+                      < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
+              "Potion tiles must fit the UI atlas (raise UiRows before adding more tiles)");
 static_assert(static_cast<int>(UiTextureTile::MelonSlice) == 165
                   && static_cast<int>(UiTextureTile::GoldNugget) == 166
                   && static_cast<int>(UiTextureTile::GlisteringMelonSlice) == 167,
@@ -636,6 +645,35 @@
             std::cerr << "Could not add slime ball item texture '" << iconPath << "'\n";
         }
     }
+    // GOLDEN_CARROT: golden carrot icon, by enum index.
+    {
+        LoadedImage icon;
+        const std::filesystem::path iconPath = directory / "items" / "golden_carrot.png";
+        if (!loadPngRgba(iconPath.string(), icon)
+            || !copyAtlasTile(atlas, icon, static_cast<int>(UiTextureTile::GoldenCarrot),
+                              TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
+                              TextureAtlasLayout::UiColumns)) {
+            std::cerr << "Could not add golden carrot item texture '" << iconPath << "'\n";
+        }
+    }
+    // POTIONS_2: night vision and regeneration potion icons. A missing file falls
+    // back to the speed potion icon so the potion is never invisible.
+    constexpr const char* extraPotionIcons[] = {
+        "night_vision_potion.png", "regeneration_potion.png"};
+    for (std::size_t index = 0; index < std::size(extraPotionIcons); ++index) {
+        LoadedImage icon;
+        const std::filesystem::path iconPath = directory / "items" / extraPotionIcons[index];
+        if (!loadPngRgba(iconPath.string(), icon)) {
+            std::cerr << "Using the speed potion icon instead of '" << iconPath << "'\n";
+            (void)loadPngRgba((directory / "items" / "speed_potion.png").string(), icon);
+        }
+        if (!copyAtlasTile(atlas, icon,
+                static_cast<int>(UiTextureTile::NightVisionPotion) + static_cast<int>(index),
+                TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
+                TextureAtlasLayout::UiColumns)) {
+            std::cerr << "Could not add potion item texture '" << iconPath << "'\n";
+        }
+    }
     return true;
 }
 
''',
    'src/TextureAtlasLayout.hpp': r'''--- a/src/TextureAtlasLayout.hpp
+++ b/src/TextureAtlasLayout.hpp
@@ -21,7 +21,7 @@
 constexpr int UiTileSize = 18;
 constexpr int UiPadding = 2;
 constexpr int UiColumns = 6;
-constexpr int UiRows = 29;
+constexpr int UiRows = 30;   // POTIONS_2 (was 29)
 constexpr int UiCellSize = UiTileSize + UiPadding * 2;
 constexpr int UiWidth = UiColumns * UiCellSize;
 constexpr int UiHeight = UiRows * UiCellSize;
''',
    'src/UiAssets.hpp': r'''--- a/src/UiAssets.hpp
+++ b/src/UiAssets.hpp
@@ -71,6 +71,8 @@
     GLuint speedEffectIcon{0};           // gui/speed.png
     GLuint healingEffectIcon{0};         // gui/instant_health.png
     GLuint fireResistanceEffectIcon{0};  // gui/fire_resistance.png
+    GLuint nightVisionEffectIcon{0};     // gui/night_vision.png
+    GLuint regenerationEffectIcon{0};    // gui/regeneration.png
 
     bool hasFont() const { return font != 0; }
 };
''',
    'src/UiAssets.cpp': r'''--- a/src/UiAssets.cpp
+++ b/src/UiAssets.cpp
@@ -270,6 +270,10 @@
         directory + "/gui/instant_health.png"});
     assets.fireResistanceEffectIcon = loadFirstTexture("fire_resistance.png", {
         directory + "/gui/fire_resistance.png"});
+    assets.nightVisionEffectIcon = loadFirstTexture("night_vision.png", {
+        directory + "/gui/night_vision.png"});
+    assets.regenerationEffectIcon = loadFirstTexture("regeneration.png", {
+        directory + "/gui/regeneration.png"});
     LoadedImage chest;
     if (loadPngRgba(directory + "/entity/chest/normal.png", chest)
         && chest.width == 64 && chest.height == 64) {
@@ -336,7 +340,12 @@
                                assets.airFull, assets.airBursting, assets.airEmpty,
                                assets.hotbar, assets.hotbarSelection,
                                assets.experienceBackground,
-                               assets.experienceProgress, assets.crosshair};
+                               assets.experienceProgress, assets.crosshair,
+                               assets.effectBackground, assets.effectBackgroundAmbient,
+                               assets.speedEffectIcon, assets.healingEffectIcon,
+                               assets.fireResistanceEffectIcon,
+                               assets.nightVisionEffectIcon,
+                               assets.regenerationEffectIcon};
     for (GLuint texture : textures) {
         if (texture != 0) glDeleteTextures(1, &texture);
     }
''',
    'src/DroppedItems.cpp': r'''--- a/src/DroppedItems.cpp
+++ b/src/DroppedItems.cpp
@@ -42,6 +42,9 @@
     case CraftItem::PoplarPlanks: return static_cast<int>(UiTextureTile::PoplarPlanks);
     case CraftItem::SweetBerries: return static_cast<int>(UiTextureTile::SweetBerries);
     case CraftItem::SlimeBall: return static_cast<int>(UiTextureTile::SlimeBall);   // SLIME_LOOT
+    case CraftItem::GoldenCarrot: return static_cast<int>(UiTextureTile::GoldenCarrot);   // GOLDEN_CARROT
+    case CraftItem::NightVisionPotion: return static_cast<int>(UiTextureTile::NightVisionPotion);   // POTIONS_2
+    case CraftItem::RegenerationPotion: return static_cast<int>(UiTextureTile::RegenerationPotion);   // POTIONS_2
     case CraftItem::RawCod: return static_cast<int>(UiTextureTile::RawCod);   // FISH_ITEMS
     case CraftItem::RawSalmon: return static_cast<int>(UiTextureTile::RawSalmon);   // FISH_ITEMS
     case CraftItem::TropicalFish: return static_cast<int>(UiTextureTile::TropicalFish);   // FISH_ITEMS
''',
    'src/HandRenderer.hpp': r'''--- a/src/HandRenderer.hpp
+++ b/src/HandRenderer.hpp
@@ -355,6 +355,9 @@
             case CraftItem::PoplarPlanks: return static_cast<int>(UiTextureTile::PoplarPlanks);
             case CraftItem::SweetBerries: return static_cast<int>(UiTextureTile::SweetBerries);
             case CraftItem::SlimeBall: return static_cast<int>(UiTextureTile::SlimeBall);   // SLIME_LOOT
+            case CraftItem::GoldenCarrot: return static_cast<int>(UiTextureTile::GoldenCarrot);   // GOLDEN_CARROT
+            case CraftItem::NightVisionPotion: return static_cast<int>(UiTextureTile::NightVisionPotion);   // POTIONS_2
+            case CraftItem::RegenerationPotion: return static_cast<int>(UiTextureTile::RegenerationPotion);   // POTIONS_2
             case CraftItem::RawCod: return static_cast<int>(UiTextureTile::RawCod);   // FISH_ITEMS
             case CraftItem::RawSalmon: return static_cast<int>(UiTextureTile::RawSalmon);   // FISH_ITEMS
             case CraftItem::TropicalFish: return static_cast<int>(UiTextureTile::TropicalFish);   // FISH_ITEMS
''',
    'src/Crafting.hpp': r'''--- a/src/Crafting.hpp
+++ b/src/Crafting.hpp
@@ -185,6 +185,7 @@
     GlisteringMelonSlice,
     SlimeBlock,   // SLIME_BLOCK
     SlimeBallsFromBlock,
+    GoldenCarrot,   // GOLDEN_CARROT
 Count
 };
 
''',
    'src/Crafting.cpp': r'''--- a/src/Crafting.cpp
+++ b/src/Crafting.cpp
@@ -577,7 +577,12 @@
      {Block::Air, CraftItem::SlimeBall, 9}, {}, CraftItem::None, ToolType::None, 1,
      ArmorType::None, {}, Block::SlimeBlock},
     {CraftRecipeId::SlimeBallsFromBlock, "Slime Ball",
-     {Block::SlimeBlock, CraftItem::None, 1}, {}, CraftItem::SlimeBall, ToolType::None, 9}
+     {Block::SlimeBlock, CraftItem::None, 1}, {}, CraftItem::SlimeBall, ToolType::None, 9},
+    // GOLDEN_CARROT: one carrot surrounded by eight gold nuggets
+    {CraftRecipeId::GoldenCarrot, "Golden Carrot",
+     {Block::Air, CraftItem::GoldNugget, 8},
+     {Block::Air, CraftItem::Carrot, 1}, CraftItem::GoldenCarrot,
+     ToolType::None, 1}
 }};
 
 #undef CONCRETE_POWDER_RECIPE
@@ -1220,7 +1225,12 @@
      {SlimeBallItem, SlimeBallItem, SlimeBallItem,
       SlimeBallItem, SlimeBallItem, SlimeBallItem,
       SlimeBallItem, SlimeBallItem, SlimeBallItem}},
-    {1, 1, false, true, {SlimeBlockItem}}
+    {1, 1, false, true, {SlimeBlockItem}},
+    // GOLDEN_CARROT: gold nuggets surround one carrot.
+    {3, 3, false, true,
+     {GoldNuggetItem, GoldNuggetItem, GoldNuggetItem,
+      GoldNuggetItem, {Block::Air, CraftItem::Carrot, 1}, GoldNuggetItem,
+      GoldNuggetItem, GoldNuggetItem, GoldNuggetItem}}
 }};
 
 constexpr CraftPattern InvalidPattern{};
''',
    'src/SurvivalStats.hpp': r'''--- a/src/SurvivalStats.hpp
+++ b/src/SurvivalStats.hpp
@@ -68,3 +68,5 @@
 int armorProtectionPoints(const Inventory& inventory);
 float armorToughnessPoints(const Inventory& inventory);
 int foodNutrition(CraftItem food);
+// Seconds of holding the use button needed to finish eating this food.
+float foodEatSeconds(CraftItem food);
''',
    'src/SurvivalStats.cpp': r'''--- a/src/SurvivalStats.cpp
+++ b/src/SurvivalStats.cpp
@@ -23,10 +23,11 @@
     case CraftItem::CookedMutton: return 9.6f;
     case CraftItem::RawRabbit: return 1.8f;
     case CraftItem::CookedRabbit: return 6.0f;
-    case CraftItem::RottenFlesh: return 0.4f;
+    case CraftItem::RottenFlesh: return 0.8f;
     case CraftItem::Apple: return 2.4f;
-    case CraftItem::Wheat: return 0.6f;
+    case CraftItem::MelonSlice: return 1.2f;
     case CraftItem::Carrot: return 3.6f;
+    case CraftItem::GoldenCarrot: return 14.4f;   // GOLDEN_CARROT
     case CraftItem::Potato: return 0.6f;
     case CraftItem::SweetBerries: return 0.4f;
     case CraftItem::RawCod: return 0.4f;   // FISH_ITEMS
@@ -55,8 +56,9 @@
     case CraftItem::CookedRabbit: return 5;
     case CraftItem::RottenFlesh: return 4;
     case CraftItem::Apple: return 4;
-    case CraftItem::Wheat: return 2;
+    case CraftItem::MelonSlice: return 2;
     case CraftItem::Carrot: return 3;
+    case CraftItem::GoldenCarrot: return 6;   // GOLDEN_CARROT
     case CraftItem::Potato: return 1;
     case CraftItem::SweetBerries: return 2;
     case CraftItem::RawCod: return 2;   // FISH_ITEMS
@@ -69,6 +71,11 @@
     }
 }
 
+// Eating takes 32 ticks (1.6 s); dried kelp is half that.
+float foodEatSeconds(CraftItem food) {
+    return food == CraftItem::DriedKelp ? 0.8f : 1.6f;
+}
+
 bool SurvivalStats::damage(float amount, int armorPoints) {
     if (!std::isfinite(amount) || amount <= 0.0f || currentHealth <= 0.0f) {
         return false;
@@ -161,13 +168,21 @@
     }
 
     if (currentHunger >= 18.0f && currentHealth < MaximumHealth) {
-        const float interval = currentHunger >= MaximumHunger && currentSaturation > 0.0f
-            ? 0.5f : RegenerationInterval;
+        // Saturation boost (full hunger bar): every 0.5 s, up to 6 saturation is
+        // turned into health at 1.5 saturation per health point.
+        const bool saturationBoost = currentHunger >= MaximumHunger && currentSaturation > 0.0f;
+        const float interval = saturationBoost ? 0.5f : RegenerationInterval;
         regenerationTimer += dt;
         if (regenerationTimer >= interval) {
             regenerationTimer -= interval;
-            currentHealth = std::min(MaximumHealth, currentHealth + 1.0f);
-            addExhaustion(6.0f);
+            if (saturationBoost) {
+                const float spent = std::min(currentSaturation, 6.0f);
+                currentHealth = std::min(MaximumHealth, currentHealth + spent / 6.0f);
+                addExhaustion(spent);
+            } else {
+                currentHealth = std::min(MaximumHealth, currentHealth + 1.0f);
+                addExhaustion(6.0f);
+            }
             result.healed = true;
         }
     } else {
''',
    'tests/SurvivalStatsTests.cpp': r'''--- a/tests/SurvivalStatsTests.cpp
+++ b/tests/SurvivalStatsTests.cpp
@@ -46,8 +46,20 @@
     passed &= expect(rottenFleshStats.restore(12.0f, 8.0f, 2.0f)
                      && rottenFleshStats.eat(CraftItem::RottenFlesh)
                      && rottenFleshStats.hunger() == 12.0f
-                     && std::abs(rottenFleshStats.saturation() - 2.4f) < 0.001f,
+                     && std::abs(rottenFleshStats.saturation() - 2.8f) < 0.001f,
                      "rotten flesh restores hunger without applying an extra status effect");
+    SurvivalStats goldenCarrotStats;
+    passed &= expect(goldenCarrotStats.restore(10.0f, 8.0f, 2.0f)
+                     && goldenCarrotStats.eat(CraftItem::GoldenCarrot)
+                     && goldenCarrotStats.hunger() == 14.0f
+                     && std::abs(goldenCarrotStats.saturation() - 14.0f) < 0.001f,
+                     "a golden carrot restores six hunger and fills saturation up to hunger");
+    passed &= expect(foodNutrition(CraftItem::Wheat) == 0
+                     && foodNutrition(CraftItem::MelonSlice) == 2,
+                     "wheat is not edible and a melon slice restores two hunger");
+    passed &= expect(foodEatSeconds(CraftItem::DriedKelp) == 0.8f
+                     && foodEatSeconds(CraftItem::GoldenCarrot) == 1.6f,
+                     "dried kelp is eaten twice as fast as other food");
     SurvivalStats zeroHealth;
     passed &= expect(zeroHealth.damage(40.0f) && zeroHealth.health() == 0.0f
                      && !zeroHealth.damage(1.0f) && zeroHealth.health() == 0.0f,
''',
}

# Written as a whole file only if it does not exist yet.
FULL_FILES = {
    'src/StatusEffects.hpp': r'''#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>

// Every timed status effect in the game. To add a new one:
//   1. add it here (before Count) and give it a name in effectInfo(),
//   2. give it an icon in effectIcon() (InventoryUI.cpp),
//   3. read it where it matters, e.g. statusEffects.active(EffectType::X).
// Instant potions (Healing) are not effects: they act once when drunk.
enum class EffectType : std::size_t {
    Speed = 0,
    FireResistance,
    NightVision,
    Regeneration,
    Count
};

struct EffectInfo {
    const char* name;
    bool beneficial;
};

constexpr EffectInfo effectInfo(EffectType type) {
    switch (type) {
        case EffectType::Speed: return {"Speed", true};
        case EffectType::FireResistance: return {"Fire Resistance", true};
        case EffectType::NightVision: return {"Night Vision", true};
        case EffectType::Regeneration: return {"Regeneration", true};
        default: return {"", true};
    }
}

class StatusEffects {
public:
    static constexpr std::size_t TypeCount = static_cast<std::size_t>(EffectType::Count);

    // Vanilla rule: a stronger (or, at equal strength, longer) effect replaces
    // the current one; a weaker one is ignored. amplifier 0 = level I.
    void add(EffectType type, float seconds, int amplifier = 0) {
        Entry& entry = entries_[index(type)];
        const bool replace = entry.seconds <= 0.0f || amplifier > entry.amplifier
            || (amplifier == entry.amplifier && seconds > entry.seconds);
        if (replace) {
            entry.seconds = seconds;
            entry.amplifier = amplifier;
        }
    }

    void update(float deltaTime) {
        for (Entry& entry : entries_) {
            entry.seconds = std::max(0.0f, entry.seconds - deltaTime);
            if (entry.seconds <= 0.0f) entry.amplifier = 0;
        }
    }

    // Removes every effect (call this on death, or when drinking milk).
    void clear() {
        entries_ = {};
        regenerationTimer_ = 0.0f;
    }
    void remove(EffectType type) { entries_[index(type)] = {}; }

    bool active(EffectType type) const { return entries_[index(type)].seconds > 0.0f; }
    float secondsLeft(EffectType type) const { return entries_[index(type)].seconds; }
    int amplifier(EffectType type) const { return entries_[index(type)].amplifier; }

    // ---- What the effects do (gameplay hooks) ----
    // Speed: +20% movement per level (Speed II = +40%).
    float speedMultiplier() const {
        return active(EffectType::Speed)
            ? 1.0f + 0.2f * static_cast<float>(amplifier(EffectType::Speed) + 1) : 1.0f;
    }
    // Fire Resistance: no burn damage.
    bool fireImmune() const { return active(EffectType::FireResistance); }
    // Night Vision: 0..1 brightness boost for the shader. During the last 10
    // seconds it flickers, like vanilla.
    float nightVisionScale() const {
        if (!active(EffectType::NightVision)) return 0.0f;
        const float seconds = secondsLeft(EffectType::NightVision);
        if (seconds > 10.0f) return 1.0f;
        return 0.7f + std::sin(seconds * 12.566371f) * 0.3f;
    }
    // Regeneration: one health point every 2.5 s at level I (halved per level).
    // Returns the health to give this frame; call it once per frame after update().
    float regenerationHealing(float deltaTime) {
        if (!active(EffectType::Regeneration)) {
            regenerationTimer_ = 0.0f;
            return 0.0f;
        }
        const float interval =
            2.5f / static_cast<float>(1 << std::min(amplifier(EffectType::Regeneration), 4));
        regenerationTimer_ += deltaTime;
        float healed = 0.0f;
        while (regenerationTimer_ >= interval) {
            regenerationTimer_ -= interval;
            healed += 1.0f;
        }
        return healed;
    }

private:
    struct Entry {
        float seconds{0.0f};
        int amplifier{0};
    };
    std::array<Entry, TypeCount> entries_{};
    float regenerationTimer_{0.0f};

    static std::size_t index(EffectType type) { return static_cast<std::size_t>(type); }
};
''',
}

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


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=".", help="project root (default: current folder)")
    parser.add_argument("--dry-run", action="store_true", help="change nothing, only report")
    parser.add_argument("--partial", action="store_true",
                        help="apply the hunks that fit even if others fail (writes .rej files)")
    args = parser.parse_args()
    root = os.path.abspath(args.root)

    if shutil.which("patch") is None:
        sys.exit("The 'patch' program is missing. Install it with: sudo apt install patch")
    if not os.path.isfile(os.path.join(root, "src", "main.cpp")):
        sys.exit("src/main.cpp not found: run this from the project root or pass --root.")

    problems = changed = 0
    with tempfile.TemporaryDirectory() as work_dir:
        for path, patch_text in PATCHES.items():
            full_path = os.path.join(root, path)
            if not os.path.isfile(full_path):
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
