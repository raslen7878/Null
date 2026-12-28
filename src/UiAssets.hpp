#pragma once

#include <GL/glew.h>

#include <array>
#include <cstdint>
#include <string>
#include <vector>

// A rectangular region of a texture (normalised UVs, v = 0 at the image top).
struct UiBackground {
    GLuint texture{0};
    float u0{0.0f};
    float v0{0.0f};
    float u1{1.0f};
    float v1{1.0f};
    bool valid() const {
        return texture != 0;
    }
};

// Vanilla textures used by the inventory screens. Every member is optional: when
// one is missing the matching part of the UI is drawn procedurally instead.
struct UiAssets {
    GLuint font{0};
    std::array<float, 256> advance{}; // pixels in an 8-pixel cell, incl. spacing
    UiBackground inventory;           // gui/container/inventory.png      (176x166)
    UiBackground craftingTable;       // gui/container/crafting_table.png (176x166)
    UiBackground recipeBook;          // gui/recipe_book.png              (147x166)
    GLuint skin{0};                   // entity/player/wide/steve.png (64x64)
    int skinHeight{0};
    GLuint slotIcons{0};           // 80x16 strip: helmet, chestplate, leggings, boots, shield
    GLuint chest{0};               // entity/chest/normal.png (64x64)
    GLuint enchantedGlintItem{0};  // particle/enchanted_glint_item.png
    GLuint enchantedGlintArmor{0}; // particle/enchanted_glint_armor.png
    std::array<GLuint, 30> armorItems{};
    GLuint shieldBase{0};                 // items/shield_base_nopattern.png (64x64 UV map)
    GLuint recipeSlotCraftable{0};        // slot_craftable.png (recipe book slot)
    GLuint recipeSlotUncraftable{0};      // slot_uncraftable.png (recipe book slot)
    GLuint pageForward{0};                // page_forward.png (12x17)
    GLuint pageForwardHighlighted{0};     // page_forward_highlighted.png
    GLuint pageBackward{0};               // page_backward.png
    GLuint pageBackwardHighlighted{0};    // page_backward_highlighted.png
    GLuint bookButton{0};                 // button.png (recipe book toggle, 20x18)
    GLuint bookButtonHighlighted{0};      // button_highlighted.png
    UiBackground furnace;                 // gui/furnace.png (176x166 panel)
    UiBackground blastFurnace;            // gui/blast_furnace/blast_furnace.png
    UiBackground smoker;                  // gui/smoker/smoker.png
    UiBackground brewingStand;            // gui/brewing_stand.png (176x166 panel)
    UiBackground stonecutter;             // gui/stonecutter.png (176x166 panel)
    UiBackground enchantingTable;         // gui/enchanting_table/enchanting_table.png
    GLuint enchantmentSlot{0};            // gui/enchanting_table/enchantment_slot.png
    GLuint enchantmentSlotDisabled{0};    // gui/enchanting_table/enchantment_slot_disabled.png
    GLuint enchantmentSlotHighlighted{0}; // gui/enchanting_table/enchantment_slot_highlighted.png
    GLuint crafterDisabledSlot{0};        // gui/crafter/disabled_slot.png
    GLuint crafterPoweredRedstone{0};     // gui/crafter/powered_redstone.png
    GLuint crafterUnpoweredRedstone{0};   // gui/crafter/unpowered_redstone.png
    // ENCHANT_UI_FIX: gui/enchanting_table/level_1..3(.png / _disabled.png), 16x16
    std::array<GLuint, 3> enchantLevelIcons{};
    std::array<GLuint, 3> enchantLevelIconsDisabled{};
    // ENCHANT_UI_V2
    GLuint lapisSlotIcon{0}; // gui/enchanting_table/lapis_lazuli.png
    GLuint altFont{0};       // font/ascii_sga.png (galactic alphabet)
    std::array<float, 256> altAdvance{};
    std::vector<std::uint8_t>
        enchantBookPixels; // entity/enchantment/enchanting_table_book.png (RGBA)
    int enchantBookWidth{0};
    int enchantBookHeight{0};
    GLuint stonecutterSawAnimation{0};      // blocks/stonecutter_saw.png (three 16x16 frames)
    GLuint stonecutterRecipe{0};            // gui/recipe.png (16x18)   STONECUTTER_GRID
    GLuint stonecutterRecipeHighlighted{0}; // gui/recipe_highlighted.png
    GLuint stonecutterRecipeSelected{0};    // gui/recipe_selected.png
    GLuint stonecutterScroller{0};          // gui/scroller.png (12x15)
    GLuint stonecutterScrollerDisabled{0};  // gui/scroller_disabled.png
    GLuint brewingFuel{0};                  // gui/brewing_fuel.png
    GLuint brewingPotionSlot{0};            // gui/potion.png
    GLuint brewProgress{0};                 // gui/brew_progress.png
    GLuint litProgress{0};                  // lit_progress.png (flame, 14x14)
    GLuint burnProgress{0};                 // burn_progress.png (arrow, 24x16)
    UiBackground chestPanel;                // gui/generic_54.png (176x222), optional
    GLuint heartFull{0};
    GLuint heartHalf{0};
    GLuint heartEmpty{0};
    std::array<GLuint, 3> heartOutlines{};
    GLuint heartFullBlinking{0};
    GLuint heartHalfBlinking{0};
    GLuint hungerFull{0};
    GLuint hungerHalf{0};
    GLuint hungerEmpty{0};
    std::array<GLuint, 3> hungerOutlines{};
    GLuint armorFull{0};
    GLuint armorHalf{0};
    GLuint armorEmpty{0};
    GLuint airFull{0};                  // gui/air.png (9x9)
    GLuint airBursting{0};              // gui/air_bursting.png
    GLuint airEmpty{0};                 // gui/air_empty.png
    GLuint hotbar{0};                   // gui/hotbar.png (182x22)
    GLuint hotbarSelection{0};          // gui/hotbar_selection.png (24x24)
    GLuint experienceBackground{0};     // gui/experience_bar_background.png (182x5)
    GLuint experienceProgress{0};       // gui/experience_bar_progress.png (182x5)
    GLuint crosshair{0};                // gui/crosshair.png (15x15)
    GLuint effectBackground{0};         // gui/effect_background.png
    GLuint effectBackgroundAmbient{0};  // gui/effect_background_ambient.png
    GLuint speedEffectIcon{0};          // gui/speed.png
    GLuint healingEffectIcon{0};        // gui/instant_health.png
    GLuint fireResistanceEffectIcon{0}; // gui/fire_resistance.png
    GLuint nightVisionEffectIcon{0};    // gui/night_vision.png
    GLuint regenerationEffectIcon{0};   // gui/regeneration.png
    GLuint waterBreathingEffectIcon{0}; // gui/water_breathing.png
    GLuint jumpBoostEffectIcon{0};      // gui/jump_boost.png (or gui/jump.png)
    GLuint hungerEffectIcon{0};         // gui/hunger.png
    GLuint poisonEffectIcon{0};         // gui/poison.png
    GLuint nauseaEffectIcon{0};         // gui/nausea.png
    GLuint absorptionEffectIcon{0};     // gui/absorption.png
    GLuint absorptionHeartFull{0};      // gui/goldheart_2.png
    GLuint absorptionHeartHalf{0};      // gui/goldheart_1.png
    GLuint slownessEffectIcon{0};       // gui/slowness.png
    GLuint weaknessEffectIcon{0};       // gui/weakness.png
    GLuint invisibilityEffectIcon{0};   // gui/invisibility.png
    GLuint dolphinsGraceEffectIcon{0};  // gui/dolphins_grace.png
    GLuint slowFallingEffectIcon{0};    // gui/slow_falling.png (REDSTONE_SLOW_FALLING)
    GLuint strengthEffectIcon{0};       // gui/strength.png (REDSTONE_STRENGTH_POTION)

    bool hasFont() const {
        return font != 0;
    }
};

// `directory` is the texture root, e.g. "assets/textures".
UiAssets loadUiAssets(const std::string& directory);
void releaseUiAssets(UiAssets& assets);
