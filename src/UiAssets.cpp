#include "UiAssets.hpp"

#include "ImageAnalysis.hpp"
#include "TextureAtlas.hpp"

#include <algorithm>
#include <cstring>
#include <filesystem>
#include <initializer_list>
#include <iostream>

namespace {

// Finds a width x height panel inside a 256x256 vanilla GUI texture. The panel's
// position is detected from the first opaque pixel, so the exact offset does not
// have to be hard-coded.
bool loadPanel(const std::string& path, int width, int height, UiBackground& out) {
    LoadedImage image;
    if (!loadPngRgba(path, image))
        return false;
    PixelOrigin origin;
    if (!findOpaqueOrigin(image.rgba.data(), image.width, image.height, origin) ||
        opaqueFraction(image.rgba.data(), image.width, image.height, origin.x, origin.y, width,
                       height) < 0.9f) {
        std::cerr << "Texture '" << path << "' does not contain a " << width << 'x' << height
                  << " panel; using the built-in panel instead\n";
        return false;
    }
    const GLuint texture = createTexture(image);
    if (texture == 0)
        return false;
    const float w = static_cast<float>(image.width);
    const float h = static_cast<float>(image.height);
    out.texture = texture;
    out.u0 = static_cast<float>(origin.x) / w;
    out.v0 = static_cast<float>(origin.y) / h;
    out.u1 = static_cast<float>(origin.x + width) / w;
    out.v1 = static_cast<float>(origin.y + height) / h;
    return true;
}

GLuint loadSlotIconStrip(const std::string& directory) {
    constexpr int Icons = 5;
    constexpr int Size = 16;
    const char* names[Icons] = {"helmet", "chestplate", "leggings", "boots", "shield"};
    LoadedImage strip;
    strip.width = Icons * Size;
    strip.height = Size;
    strip.rgba.assign(static_cast<std::size_t>(strip.width) * Size * 4, 0);
    for (int icon = 0; icon < Icons; ++icon) {
        LoadedImage image;
        if (!loadPngRgba(directory + "/gui/" + names[icon] + ".png", image) ||
            image.width != Size || image.height != Size) {
            return 0;
        }
        for (int row = 0; row < Size; ++row) {
            std::memcpy(&strip.rgba[(static_cast<std::size_t>(row) * strip.width +
                                     static_cast<std::size_t>(icon) * Size) *
                                    4],
                        &image.rgba[static_cast<std::size_t>(row) * Size * 4], Size * 4);
        }
    }
    return createTexture(strip);
}

} // namespace

// Loads the first of `paths` that exists (the gui folder layout differs between
// setups) and says which one it used, or where it looked.
static GLuint loadFirstTexture(const char* label, std::initializer_list<std::string> paths) {
    for (const std::string& path : paths) {
        std::error_code ignored;
        if (!std::filesystem::exists(path, ignored))
            continue;
        LoadedImage image;
        if (!loadPngRgba(path, image))
            continue;
        const GLuint texture = createTexture(image);
        if (texture != 0) {
            std::cout << "Loaded " << label << " from '" << path << "'\n";
            return texture;
        }
    }
    std::cerr << "Could not find " << label << "; looked in:\n";
    for (const std::string& path : paths)
        std::cerr << "  " << path << '\n';
    return 0;
}

static GLuint loadWhiteOutlineTexture(const char* label, std::initializer_list<std::string> paths) {
    for (const std::string& path : paths) {
        std::error_code ignored;
        if (!std::filesystem::exists(path, ignored))
            continue;
        LoadedImage source;
        if (!loadPngRgba(path, source))
            continue;
        if (source.width <= 0 || source.height <= 0)
            return 0;

        LoadedImage outline;
        outline.width = source.width + 2;
        outline.height = source.height + 2;
        outline.rgba.assign(static_cast<std::size_t>(outline.width) * outline.height * 4, 0);
        const auto sourceAlpha = [&source](int x, int y) -> unsigned char {
            if (x < 0 || y < 0 || x >= source.width || y >= source.height)
                return 0;
            return source.rgba[(static_cast<std::size_t>(y) * source.width + x) * 4 + 3];
        };
        for (int y = 0; y < source.height; ++y) {
            for (int x = 0; x < source.width; ++x) {
                if (sourceAlpha(x, y) == 0)
                    continue;
                for (int dy = -1; dy <= 1; ++dy) {
                    for (int dx = -1; dx <= 1; ++dx) {
                        if (dx == 0 && dy == 0)
                            continue;
                        if (sourceAlpha(x + dx, y + dy) != 0)
                            continue;
                        const std::size_t pixel =
                            (static_cast<std::size_t>(y + dy + 1) * outline.width + x + dx + 1) * 4;
                        outline.rgba[pixel] = 204;
                        outline.rgba[pixel + 1] = 204;
                        outline.rgba[pixel + 2] = 204;
                        outline.rgba[pixel + 3] = 224;
                    }
                }
            }
        }
        const GLuint texture = createTexture(outline);
        if (texture != 0) {
            std::cout << "Generated white pixel outline for " << label << " from '" << path
                      << "'\n";
            return texture;
        }
    }
    std::cerr << "Could not generate white pixel outline for " << label << '\n';
    return 0;
}

UiAssets loadUiAssets(const std::string& directory) {
    UiAssets assets;

    LoadedImage font;
    if (loadPngRgba(directory + "/font/ascii.png", font) &&
        computeGlyphAdvances(font.rgba.data(), font.width, font.height, assets.advance)) {
        assets.font = createTexture(font);
    }
    loadPanel(directory + "/gui/inventory.png", 176, 166, assets.inventory);
    loadPanel(directory + "/gui/crafting_table.png", 176, 166, assets.craftingTable);
    loadPanel(directory + "/gui/recipe_book.png", 147, 166, assets.recipeBook);
    loadPanel(directory + "/gui/furnace.png", 176, 166, assets.furnace);
    loadPanel(directory + "/gui/blast_furnace/blast_furnace.png", 176, 166, assets.blastFurnace);
    loadPanel(directory + "/gui/smoker/smoker.png", 176, 166, assets.smoker);
    loadPanel(directory + "/gui/brewing_stand.png", 176, 166, assets.brewingStand);
    loadPanel(directory + "/gui/stonecutter.png", 176, 166, assets.stonecutter);
    loadPanel(directory + "/gui/enchanting_table/enchanting_table.png", 176, 166,
              assets.enchantingTable);
    assets.enchantmentSlot = loadFirstTexture(
        "enchantment slot", {directory + "/gui/enchanting_table/enchantment_slot.png"});
    assets.enchantmentSlotDisabled =
        loadFirstTexture("disabled enchantment slot",
                         {directory + "/gui/enchanting_table/enchantment_slot_disabled.png"});
    assets.enchantmentSlotHighlighted =
        loadFirstTexture("highlighted enchantment slot",
                         {directory + "/gui/enchanting_table/enchantment_slot_highlighted.png"});
    assets.crafterDisabledSlot =
        loadFirstTexture("disabled crafter slot", {directory + "/gui/crafter/disabled_slot.png"});
    assets.crafterPoweredRedstone = loadFirstTexture(
        "powered crafter indicator", {directory + "/gui/crafter/powered_redstone.png"});
    assets.crafterUnpoweredRedstone = loadFirstTexture(
        "unpowered crafter indicator", {directory + "/gui/crafter/unpowered_redstone.png"});
    // ENCHANT_UI_FIX: lapis-cost icons drawn on the three offer buttons
    for (int level = 1; level <= 3; ++level) {
        const std::string base = directory + "/gui/enchanting_table/level_" + std::to_string(level);
        assets.enchantLevelIcons[static_cast<std::size_t>(level - 1)] =
            loadFirstTexture("enchantment level icon", {base + ".png"});
        assets.enchantLevelIconsDisabled[static_cast<std::size_t>(level - 1)] =
            loadFirstTexture("disabled enchantment level icon", {base + "_disabled.png"});
    }
    // ENCHANT_UI_V2
    assets.lapisSlotIcon = loadFirstTexture(
        "empty lapis slot icon", {directory + "/gui/enchanting_table/lapis_lazuli.png",
                                  directory + "/gui/sprites/container/slot/lapis_lazuli.png"});
    {
        LoadedImage galactic;
        if (loadPngRgba(directory + "/font/ascii_sga.png", galactic) &&
            computeGlyphAdvances(galactic.rgba.data(), galactic.width, galactic.height,
                                 assets.altAdvance)) {
            assets.altFont = createTexture(galactic);
        } else {
            std::cerr << "Could not load " << directory
                      << "/font/ascii_sga.png; "
                         "the enchanting buttons will use the normal font.\n";
        }
        for (const char* relative :
             {"/entity/enchantment/enchanting_table_book.png", "/entity/enchanting_table_book.png",
              "/blocks/enchanting_table_book.png"}) {
            LoadedImage book;
            if (!loadPngRgba(directory + relative, book) || book.width <= 0 || book.height <= 0)
                continue;
            assets.enchantBookPixels.assign(book.rgba.begin(), book.rgba.end());
            assets.enchantBookWidth = book.width;
            assets.enchantBookHeight = book.height;
            std::cout << "Loaded enchanting book texture from '" << directory << relative << "'\n";
            break;
        }
        if (assets.enchantBookPixels.empty()) {
            std::cerr << "Could not find enchanting_table_book.png under " << directory
                      << "/entity/enchantment/; the enchanting screen will show a flat book.\n";
        }
    }
    assets.enchantedGlintItem = loadFirstTexture(
        "enchanted item glint", {directory + "/particle/enchanted_glint_item.png"});
    assets.enchantedGlintArmor = loadFirstTexture(
        "enchanted armor glint", {directory + "/particle/enchanted_glint_armor.png"});
    // STONECUTTER_GRID: recipe cells and the scroll bar of the stonecutter screen
    assets.stonecutterRecipe = loadFirstTexture(
        "recipe.png", {directory + "/gui/recipe.png", directory + "/gui/stonecutter/recipe.png",
                       directory + "/gui/sprites/container/stonecutter/recipe.png"});
    assets.stonecutterRecipeHighlighted =
        loadFirstTexture("recipe_highlighted.png",
                         {directory + "/gui/recipe_highlighted.png",
                          directory + "/gui/stonecutter/recipe_highlighted.png",
                          directory + "/gui/sprites/container/stonecutter/recipe_highlighted.png"});
    assets.stonecutterRecipeSelected = loadFirstTexture(
        "recipe_selected.png",
        {directory + "/gui/recipe_selected.png", directory + "/gui/stonecutter/recipe_selected.png",
         directory + "/gui/sprites/container/stonecutter/recipe_selected.png"});
    assets.stonecutterScroller = loadFirstTexture(
        "scroller.png",
        {directory + "/gui/scroller.png", directory + "/gui/stonecutter/scroller.png",
         directory + "/gui/sprites/container/stonecutter/scroller.png"});
    assets.stonecutterScrollerDisabled =
        loadFirstTexture("scroller_disabled.png",
                         {directory + "/gui/scroller_disabled.png",
                          directory + "/gui/stonecutter/scroller_disabled.png",
                          directory + "/gui/sprites/container/stonecutter/scroller_disabled.png"});
    LoadedImage stonecutterSaw;
    if (loadPngRgba(directory + "/blocks/stonecutter_saw.png", stonecutterSaw) &&
        stonecutterSaw.width == 16 && stonecutterSaw.height == 48) {
        assets.stonecutterSawAnimation = createTexture(stonecutterSaw);
    }
    assets.brewingFuel =
        loadFirstTexture("brewing fuel indicator", {directory + "/gui/brewing_fuel.png"});
    assets.brewingPotionSlot =
        loadFirstTexture("brewing bottle slot", {directory + "/gui/potion.png"});
    assets.brewProgress =
        loadFirstTexture("brewing progress", {directory + "/gui/brew_progress.png"});
    for (const char* candidate : {"/gui/generic_54.png", "/gui/container/generic_54.png"}) {
        std::error_code ignored;
        if (std::filesystem::exists(directory + candidate, ignored) &&
            loadPanel(directory + candidate, 176, 222, assets.chestPanel)) {
            break;
        }
    }

    LoadedImage skin;
    if (loadPngRgba(directory + "/entity/player/wide/steve.png", skin) && skin.width == 64 &&
        (skin.height == 64 || skin.height == 32)) {
        assets.skin = createTexture(skin);
        assets.skinHeight = skin.height;
    }
    assets.slotIcons = loadSlotIconStrip(directory);
    assets.recipeSlotCraftable = loadFirstTexture(
        "slot_craftable.png",
        {directory + "/gui/slot_craftable.png", directory + "/gui/recipe_book/slot_craftable.png",
         directory + "/slot_craftable.png", directory + "/../gui/slot_craftable.png"});
    assets.recipeSlotUncraftable = loadFirstTexture(
        "slot_uncraftable.png",
        {directory + "/gui/slot_uncraftable.png",
         directory + "/gui/recipe_book/slot_uncraftable.png", directory + "/slot_uncraftable.png",
         directory + "/../gui/slot_uncraftable.png"});
    assets.pageForward =
        loadFirstTexture("page_forward.png", {directory + "/gui/page_forward.png",
                                              directory + "/gui/recipe_book/page_forward.png"});
    assets.pageForwardHighlighted =
        loadFirstTexture("page_forward_highlighted.png",
                         {directory + "/gui/page_forward_highlighted.png",
                          directory + "/gui/recipe_book/page_forward_highlighted.png"});
    assets.pageBackward =
        loadFirstTexture("page_backward.png", {directory + "/gui/page_backward.png",
                                               directory + "/gui/recipe_book/page_backward.png"});
    assets.pageBackwardHighlighted =
        loadFirstTexture("page_backward_highlighted.png",
                         {directory + "/gui/page_backward_highlighted.png",
                          directory + "/gui/recipe_book/page_backward_highlighted.png"});
    assets.bookButton = loadFirstTexture(
        "button.png", {directory + "/gui/button.png", directory + "/gui/recipe_book/button.png"});
    assets.bookButtonHighlighted = loadFirstTexture(
        "button_highlighted.png", {directory + "/gui/button_highlighted.png",
                                   directory + "/gui/recipe_book/button_highlighted.png"});
    assets.litProgress =
        loadFirstTexture("lit_progress.png", {directory + "/gui/lit_progress.png",
                                              directory + "/gui/recipe_book/lit_progress.png"});
    assets.burnProgress =
        loadFirstTexture("burn_progress.png", {directory + "/gui/burn_progress.png",
                                               directory + "/gui/recipe_book/burn_progress.png"});
    assets.heartFull = loadFirstTexture("full_heart.png", {directory + "/gui/full_heart.png",
                                                           directory + "/gui/hud/full_heart.png"});
    assets.heartHalf = loadFirstTexture("half_heart.png", {directory + "/gui/half_heart.png",
                                                           directory + "/gui/hud/half_heart.png"});
    assets.heartEmpty =
        loadFirstTexture("heart_container.png", {directory + "/gui/heart_container.png",
                                                 directory + "/gui/heart/container.png"});
    assets.heartOutlines = {
        {loadWhiteOutlineTexture("full heart", {directory + "/gui/full_heart.png"}),
         loadWhiteOutlineTexture("half heart", {directory + "/gui/half_heart.png"}),
         loadWhiteOutlineTexture("empty heart", {directory + "/gui/heart_container.png",
                                                 directory + "/gui/heart/container.png"})}};
    assets.heartFullBlinking = loadFirstTexture("full_heart_blinking.png",
                                                {directory + "/gui/full_heart_blinking.png",
                                                 directory + "/gui/hud/full_heart_blinking.png"});
    assets.heartHalfBlinking = loadFirstTexture("half_heart_blinking.png",
                                                {directory + "/gui/half_heart_blinking.png",
                                                 directory + "/gui/hud/half_heart_blinking.png"});
    assets.hungerFull = loadFirstTexture(
        "food_full.png", {directory + "/gui/food_full.png", directory + "/gui/hud/food_full.png"});
    assets.hungerHalf = loadFirstTexture(
        "food_half.png", {directory + "/gui/food_half.png", directory + "/gui/hud/food_half.png"});
    assets.hungerEmpty =
        loadFirstTexture("food_empty.png", {directory + "/gui/food_empty.png",
                                            directory + "/gui/hud/food_empty.png"});
    assets.hungerOutlines = {
        {loadWhiteOutlineTexture("full hunger icon", {directory + "/gui/food_full.png",
                                                      directory + "/gui/hud/food_full.png"}),
         loadWhiteOutlineTexture("half hunger icon", {directory + "/gui/food_half.png",
                                                      directory + "/gui/hud/food_half.png"}),
         loadWhiteOutlineTexture("empty hunger icon", {directory + "/gui/food_empty.png",
                                                       directory + "/gui/hud/food_empty.png"})}};
    assets.armorFull = loadFirstTexture("armor_full.png", {directory + "/gui/armor_full.png",
                                                           directory + "/gui/hud/armor_full.png"});
    assets.armorHalf = loadFirstTexture("armor_half.png", {directory + "/gui/armor_half.png",
                                                           directory + "/gui/hud/armor_half.png"});
    assets.armorEmpty =
        loadFirstTexture("armor_empty.png", {directory + "/gui/armor_empty.png",
                                             directory + "/gui/hud/armor_empty.png"});
    assets.airFull =
        loadFirstTexture("air.png", {directory + "/gui/air.png", directory + "/gui/hud/air.png"});
    assets.airBursting =
        loadFirstTexture("air_bursting.png", {directory + "/gui/air_bursting.png",
                                              directory + "/gui/hud/air_bursting.png"});
    assets.airEmpty = loadFirstTexture(
        "air_empty.png", {directory + "/gui/air_empty.png", directory + "/gui/hud/air_empty.png"});
    assets.hotbar = loadFirstTexture(
        "hotbar.png", {directory + "/gui/hotbar.png", directory + "/gui/hud/hotbar.png"});
    assets.hotbarSelection =
        loadFirstTexture("hotbar_selection.png", {directory + "/gui/hotbar_selection.png",
                                                  directory + "/gui/hud/hotbar_selection.png"});
    assets.experienceBackground = loadFirstTexture(
        "experience_bar_background.png", {directory + "/gui/experience_bar_background.png",
                                          directory + "/gui/hud/experience_bar_background.png"});
    assets.experienceProgress = loadFirstTexture(
        "experience_bar_progress.png", {directory + "/gui/experience_bar_progress.png",
                                        directory + "/gui/hud/experience_bar_progress.png"});
    assets.crosshair = loadFirstTexture(
        "crosshair.png", {directory + "/gui/crosshair.png", directory + "/gui/hud/crosshair.png"});
    assets.effectBackground =
        loadFirstTexture("effect_background.png", {directory + "/gui/effect_background.png"});
    assets.effectBackgroundAmbient = loadFirstTexture(
        "effect_background_ambient.png", {directory + "/gui/effect_background_ambient.png"});
    assets.speedEffectIcon = loadFirstTexture("speed.png", {directory + "/gui/speed.png"});
    assets.healingEffectIcon =
        loadFirstTexture("instant_health.png", {directory + "/gui/instant_health.png"});
    assets.fireResistanceEffectIcon =
        loadFirstTexture("fire_resistance.png", {directory + "/gui/fire_resistance.png"});
    assets.nightVisionEffectIcon =
        loadFirstTexture("night_vision.png", {directory + "/gui/night_vision.png"});
    assets.regenerationEffectIcon =
        loadFirstTexture("regeneration.png", {directory + "/gui/regeneration.png"});
    assets.waterBreathingEffectIcon =
        loadFirstTexture("water_breathing.png", {directory + "/gui/water_breathing.png"});
    assets.jumpBoostEffectIcon = loadFirstTexture(
        "jump_boost.png", {directory + "/gui/jump_boost.png", directory + "/gui/jump.png"});
    assets.hungerEffectIcon = loadFirstTexture("hunger.png", {directory + "/gui/hunger.png"});
    assets.poisonEffectIcon = loadFirstTexture("poison.png", {directory + "/gui/poison.png"});
    assets.nauseaEffectIcon = loadFirstTexture("nausea.png", {directory + "/gui/nausea.png"});
    assets.absorptionEffectIcon =
        loadFirstTexture("absorption.png", {directory + "/gui/absorption.png"});
    assets.absorptionHeartFull =
        loadFirstTexture("goldheart_2.png", {directory + "/gui/goldheart_2.png"});
    assets.absorptionHeartHalf =
        loadFirstTexture("goldheart_1.png", {directory + "/gui/goldheart_1.png"});
    assets.slownessEffectIcon = loadFirstTexture("slowness.png", {directory + "/gui/slowness.png"});
    assets.weaknessEffectIcon = loadFirstTexture("weakness.png", {directory + "/gui/weakness.png"});
    assets.invisibilityEffectIcon =
        loadFirstTexture("invisibility.png", {directory + "/gui/invisibility.png"});
    assets.dolphinsGraceEffectIcon =
        loadFirstTexture("dolphins_grace.png", {directory + "/gui/dolphins_grace.png"});
    assets.slowFallingEffectIcon = // REDSTONE_SLOW_FALLING
        loadFirstTexture("slow_falling.png", {directory + "/gui/slow_falling.png"});
    assets.strengthEffectIcon = // REDSTONE_STRENGTH_POTION
        loadFirstTexture("strength.png", {directory + "/gui/strength.png"});
    LoadedImage chest;
    if (loadPngRgba(directory + "/entity/chest/normal.png", chest) && chest.width == 64 &&
        chest.height == 64) {
        assets.chest = createTexture(chest);
    }
    LoadedImage shieldBase;
    if (loadPngRgba(directory + "/items/shield_base_nopattern.png", shieldBase) &&
        shieldBase.width == 64 && shieldBase.height == 64) {
        assets.shieldBase = createTexture(shieldBase);
    }
    const char* armorNames[] = {"",
                                "iron_helmet",
                                "iron_chestplate",
                                "iron_leggings",
                                "iron_boots",
                                "diamond_helmet",
                                "diamond_chestplate",
                                "diamond_leggings",
                                "diamond_boots",
                                "leather_helmet",
                                "leather_chestplate",
                                "leather_leggings",
                                "leather_boots",
                                "golden_helmet",
                                "golden_chestplate",
                                "golden_leggings",
                                "golden_boots",
                                "chainmail_helmet",
                                "chainmail_chestplate",
                                "chainmail_leggings",
                                "chainmail_boots",
                                "netherite_helmet",
                                "netherite_chestplate",
                                "netherite_leggings",
                                "netherite_boots",
                                "turtle_helmet",
                                "copper_helmet",
                                "copper_chestplate",
                                "copper_leggings",
                                "copper_boots"};

    for (std::size_t i = 1; i < sizeof(armorNames) / sizeof(armorNames[0]); ++i) {
        if (armorNames[i][0] == '\0')
            continue;
        const std::string path = directory + "/items/" + armorNames[i] + ".png";
        LoadedImage leather;
        if (std::string(armorNames[i]).rfind("leather_", 0) == 0 && loadPngRgba(path, leather)) {
            constexpr int brown[3] = {0xA0, 0x65, 0x40}; // the file is grey
            for (std::size_t p = 0; p + 3 < leather.rgba.size(); p += 4) {
                for (std::size_t c = 0; c < 3; ++c)
                    leather.rgba[p + c] =
                        static_cast<unsigned char>(leather.rgba[p + c] * brown[c] / 255);
            }
            assets.armorItems[i] = createTexture(leather);
        } else {
            assets.armorItems[i] = loadFirstTexture(armorNames[i], {path});
        }
    }
    return assets;
}

void releaseUiAssets(UiAssets& assets) {
    const GLuint textures[] = {assets.font,
                               assets.inventory.texture,
                               assets.craftingTable.texture,
                               assets.recipeBook.texture,
                               assets.skin,
                               assets.slotIcons,
                               assets.chest,
                               assets.enchantedGlintItem,
                               assets.enchantedGlintArmor,
                               assets.shieldBase,
                               assets.recipeSlotUncraftable,
                               assets.recipeSlotCraftable,
                               assets.pageForward,
                               assets.pageForwardHighlighted,
                               assets.pageBackward,
                               assets.pageBackwardHighlighted,
                               assets.bookButton,
                               assets.bookButtonHighlighted,
                               assets.furnace.texture,
                               assets.blastFurnace.texture,
                               assets.smoker.texture,
                               assets.brewingStand.texture,
                               assets.stonecutter.texture,
                               assets.enchantingTable.texture,
                               assets.enchantmentSlot,
                               assets.enchantmentSlotDisabled,
                               assets.enchantmentSlotHighlighted,
                               assets.stonecutterSawAnimation,
                               assets.stonecutterRecipe,
                               assets.stonecutterRecipeHighlighted,
                               assets.stonecutterRecipeSelected,
                               assets.stonecutterScroller,
                               assets.stonecutterScrollerDisabled,
                               assets.brewingFuel,
                               assets.brewingPotionSlot,
                               assets.brewProgress,
                               assets.litProgress,
                               assets.burnProgress,
                               assets.chestPanel.texture,
                               assets.absorptionEffectIcon,
                               assets.absorptionHeartFull,
                               assets.absorptionHeartHalf,
                               assets.heartFull,
                               assets.heartHalf,
                               assets.heartEmpty,
                               assets.heartFullBlinking,
                               assets.heartHalfBlinking,
                               assets.hungerFull,
                               assets.hungerHalf,
                               assets.hungerEmpty,
                               assets.armorFull,
                               assets.armorHalf,
                               assets.armorEmpty,
                               assets.airFull,
                               assets.airBursting,
                               assets.airEmpty,
                               assets.hotbar,
                               assets.hotbarSelection,
                               assets.experienceBackground,
                               assets.experienceProgress,
                               assets.crosshair,
                               assets.effectBackground,
                               assets.effectBackgroundAmbient,
                               assets.speedEffectIcon,
                               assets.healingEffectIcon,
                               assets.fireResistanceEffectIcon,
                               assets.nightVisionEffectIcon,
                               assets.regenerationEffectIcon,
                               assets.waterBreathingEffectIcon,
                               assets.jumpBoostEffectIcon,
                               assets.hungerEffectIcon,
                               assets.poisonEffectIcon,
                               assets.nauseaEffectIcon,
                               assets.slownessEffectIcon,
                               assets.weaknessEffectIcon,
                               assets.invisibilityEffectIcon,
                               assets.dolphinsGraceEffectIcon};
    for (GLuint texture : textures) {
        if (texture != 0)
            glDeleteTextures(1, &texture);
    }
    for (const auto* outlines : {&assets.heartOutlines, &assets.hungerOutlines}) {
        for (GLuint texture : *outlines) {
            if (texture != 0)
                glDeleteTextures(1, &texture);
        }
    }
    for (GLuint texture : assets.armorItems) {
        if (texture != 0) {
            glDeleteTextures(1, &texture);
        }
    }
    // ENCHANT_UI_FIX
    for (const auto* icons : {&assets.enchantLevelIcons, &assets.enchantLevelIconsDisabled}) {
        for (GLuint texture : *icons) {
            if (texture != 0)
                glDeleteTextures(1, &texture);
        }
    }
    // ENCHANT_UI_V2
    for (GLuint texture : {assets.lapisSlotIcon, assets.altFont, assets.crafterDisabledSlot,
                           assets.crafterPoweredRedstone, assets.crafterUnpoweredRedstone}) {
        if (texture != 0)
            glDeleteTextures(1, &texture);
    }
    assets = UiAssets{};
}
