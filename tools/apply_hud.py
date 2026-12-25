#!/usr/bin/env python3
"""
apply_hud.py - Minecraft-style HUD: hotbar texture, XP bar + level number,
crosshair, vanilla heart/food/armor layout, and a real experience system.

Run from the project root (the folder that contains src/):

    python3 apply_hud.py            # apply
    python3 apply_hud.py --revert   # restore the original files

Needs these files in assets/textures/gui/ (you already have them):
    hotbar.png  hotbar_selection.png  crosshair.png
    experience_bar_background.png  experience_bar_progress.png
(a copy under assets/textures/gui/hud/ is also accepted)

What changes
  * Hotbar is drawn from hotbar.png / hotbar_selection.png, at Minecraft's
    integer GUI scale (the old procedural slots are used if the files are missing).
  * The hotbar sits on the bottom edge of the screen like the original.
  * Hearts / hunger / armor use vanilla positions: hearts overlap by 1 px,
    hunger fills from the right, and the icons are no longer tinted.
  * XP bar (182x5) above the hotbar and the green level number.
  * Crosshair in the centre of the screen.
  * Experience system: SurvivalStats gets level + progress (vanilla level
    curve). XP comes from killing mobs (zombie 5, animals 1-3) and from
    mining coal (0-2) and diamond (3-7) ore with a pickaxe.
  * XP is saved in worlds/<world>/player_experience.dat (a new file, so your
    existing saves are untouched).

Nothing is written unless EVERY patch matches. Originals go to .hud_backup/.
"""
import pathlib
import shutil
import sys

ROOT = pathlib.Path(".")
SRC = ROOT / "src"
BACKUP = ROOT / ".hud_backup"
FILES = ["main.cpp", "InventoryUI.cpp", "UiAssets.hpp", "UiAssets.cpp",
         "SurvivalStats.hpp", "SurvivalStats.cpp"]
NEW_FILE = "ExperienceSave.hpp"


class PatchError(Exception):
    pass


def sub(text, old, new, name):
    found = text.count(old)
    if found != 1:
        first = old.strip().splitlines()[0][:90]
        raise PatchError(f"{name}: expected 1 match but found {found} for:\n    {first}")
    return text.replace(old, new)


def sub_after(text, anchor, old, new, name):
    """Replace the first `old` that appears after `anchor`."""
    start = text.find(anchor)
    if start < 0 or text.count(anchor) != 1:
        raise PatchError(f"{name}: anchor not found (or not unique): {anchor.strip()[:80]}")
    at = text.find(old, start)
    if at < 0:
        raise PatchError(f"{name}: `{old.strip()[:70]}` not found after anchor")
    return text[:at] + new + text[at + len(old):]


# =========================================================================
# ExperienceSave.hpp (new file)
# =========================================================================
EXPERIENCE_HPP = r'''#pragma once

// Experience persistence and rewards. Header only.
// Saved to <world>/player_experience.dat as "level points" (plain text), so the
// existing survival / inventory saves are not touched.

#include "Chunk.hpp"
#include "Inventory.hpp"
#include "SurvivalStats.hpp"

#include <filesystem>
#include <fstream>
#include <random>
#include <string>
#include <system_error>

inline bool loadExperience(const std::filesystem::path& worldDirectory,
                           SurvivalStats& survival) {
    std::ifstream file(worldDirectory / "player_experience.dat");
    int level = 0;
    int points = 0;
    if (!(file >> level >> points)) return false;
    return survival.restoreExperience(level, points);
}

inline bool saveExperience(const std::filesystem::path& worldDirectory,
                           const SurvivalStats& survival, std::string& error) {
    std::error_code ignored;
    std::filesystem::create_directories(worldDirectory, ignored);
    const std::filesystem::path finalPath = worldDirectory / "player_experience.dat";
    const std::filesystem::path tempPath = worldDirectory / "player_experience.dat.tmp";
    {
        std::ofstream file(tempPath, std::ios::trunc);
        if (!file) {
            error = "cannot open " + tempPath.string();
            return false;
        }
        file << survival.experienceLevel() << ' ' << survival.experiencePoints() << '\n';
        if (!file) {
            error = "cannot write " + tempPath.string();
            return false;
        }
    }
    std::error_code renameError;
    std::filesystem::rename(tempPath, finalPath, renameError);
    if (renameError) {
        error = renameError.message();
        return false;
    }
    return true;
}

// Experience for breaking a block: only ores mined with a suitable pickaxe.
inline int experienceForBlock(Block block, ToolType tool, std::mt19937& random) {
    const bool anyPickaxe = tool == ToolType::WoodenPickaxe || tool == ToolType::StonePickaxe
        || tool == ToolType::IronPickaxe || tool == ToolType::DiamondPickaxe;
    if (!anyPickaxe) return 0;
    switch (block) {
    case Block::CoalOre:
    case Block::DeepslateCoalOre:
        return static_cast<int>(random() % 3U);       // 0..2
    case Block::DiamondOre:
    case Block::DeepslateDiamondOre:
        if (tool != ToolType::IronPickaxe && tool != ToolType::DiamondPickaxe) return 0;
        return 3 + static_cast<int>(random() % 5U);   // 3..7
    default:
        return 0;
    }
}
'''

# =========================================================================
# SurvivalStats
# =========================================================================
SS_HPP_PUBLIC_OLD = "    bool restore(float health, float hunger, float saturation);\n"
SS_HPP_PUBLIC_NEW = '''    bool restore(float health, float hunger, float saturation);

    // Experience: vanilla level curve.
    static constexpr int MaximumLevel = 999;
    int experienceLevel() const { return currentLevel; }
    int experiencePoints() const { return levelPoints; }   // inside the current level
    float experienceProgress() const;                      // 0..1 inside the current level
    static int pointsForNextLevel(int level);
    void addExperience(int points);
    bool restoreExperience(int level, int points);
'''
SS_HPP_PRIVATE_OLD = "    float hurtFlashRemaining{0.0f};\n};\n"
SS_HPP_PRIVATE_NEW = "    float hurtFlashRemaining{0.0f};\n    int currentLevel{0};\n    int levelPoints{0};\n};\n"

SS_CPP_APPEND = '''
int SurvivalStats::pointsForNextLevel(int level) {
    if (level <= 14) return 2 * level + 7;
    if (level <= 29) return 5 * level - 38;
    return 9 * level - 158;
}

float SurvivalStats::experienceProgress() const {
    const int needed = pointsForNextLevel(currentLevel);
    if (needed <= 0) return 0.0f;
    return std::clamp(static_cast<float>(levelPoints) / static_cast<float>(needed),
                      0.0f, 1.0f);
}

void SurvivalStats::addExperience(int points) {
    if (points <= 0) return;
    levelPoints += points;
    while (currentLevel < MaximumLevel) {
        const int needed = pointsForNextLevel(currentLevel);
        if (levelPoints < needed) break;
        levelPoints -= needed;
        ++currentLevel;
    }
    if (currentLevel >= MaximumLevel) {
        levelPoints = std::min(levelPoints, pointsForNextLevel(currentLevel) - 1);
    }
}

bool SurvivalStats::restoreExperience(int level, int points) {
    if (level < 0 || level > MaximumLevel || points < 0
        || points >= pointsForNextLevel(level)) {
        return false;
    }
    currentLevel = level;
    levelPoints = points;
    return true;
}
'''

# =========================================================================
# UiAssets
# =========================================================================
UA_HPP_OLD = "    GLuint armorEmpty{0};\n"
UA_HPP_NEW = '''    GLuint armorEmpty{0};
    GLuint hotbar{0};                    // gui/hotbar.png (182x22)
    GLuint hotbarSelection{0};           // gui/hotbar_selection.png (24x24)
    GLuint experienceBackground{0};      // gui/experience_bar_background.png (182x5)
    GLuint experienceProgress{0};        // gui/experience_bar_progress.png (182x5)
    GLuint crosshair{0};                 // gui/crosshair.png (15x15)
'''

UA_CPP_LOAD_ANCHOR = '''    assets.armorEmpty = loadFirstTexture("armor_empty.png", {
        directory + "/gui/armor_empty.png", directory + "/gui/hud/armor_empty.png"});
'''
UA_CPP_LOAD_NEW = UA_CPP_LOAD_ANCHOR + '''    assets.hotbar = loadFirstTexture("hotbar.png", {
        directory + "/gui/hotbar.png", directory + "/gui/hud/hotbar.png"});
    assets.hotbarSelection = loadFirstTexture("hotbar_selection.png", {
        directory + "/gui/hotbar_selection.png", directory + "/gui/hud/hotbar_selection.png"});
    assets.experienceBackground = loadFirstTexture("experience_bar_background.png", {
        directory + "/gui/experience_bar_background.png",
        directory + "/gui/hud/experience_bar_background.png"});
    assets.experienceProgress = loadFirstTexture("experience_bar_progress.png", {
        directory + "/gui/experience_bar_progress.png",
        directory + "/gui/hud/experience_bar_progress.png"});
    assets.crosshair = loadFirstTexture("crosshair.png", {
        directory + "/gui/crosshair.png", directory + "/gui/hud/crosshair.png"});
'''
UA_CPP_REL_OLD = "                               assets.armorFull, assets.armorHalf, assets.armorEmpty};\n"
UA_CPP_REL_NEW = ("                               assets.armorFull, assets.armorHalf, assets.armorEmpty,\n"
                  "                               assets.hotbar, assets.hotbarSelection,\n"
                  "                               assets.experienceBackground,\n"
                  "                               assets.experienceProgress, assets.crosshair};\n")

# =========================================================================
# InventoryUI.cpp
# =========================================================================
IU_SIZE_OLD = '''    const int baseSize = slotSize(width, height);
    return std::clamp(static_cast<int>(std::lround(baseSize * 1.12f)), 8, 54);
'''
IU_SIZE_NEW = '''    // Minecraft's integer GUI scale: the biggest one that leaves 320x240 units.
    const int guiScale = std::max(1, std::min(width / 320, height / 240));
    return 18 * guiScale;
'''
IU_HOTY_OLD = "    return static_cast<float>(height - size - 22);\n"
IU_HOTY_NEW = ("    // The hotbar texture touches the bottom edge: slot box = 2 units above it.\n"
               "    return static_cast<float>(height) - static_cast<float>(size) * (20.0f / 18.0f);\n")

IU_GAP_OLD = "        const float gap = 5.0f;\n"
IU_GAP_NEW = "        const float gap = static_cast<float>(size) * (2.0f / 18.0f);\n"

IU_SLOTLOOP_OLD = '''        for (int slotIndex = 0; slotIndex < static_cast<int>(Inventory::HotbarSlotCount);
             ++slotIndex) {
            addSlot(left + static_cast<float>(slotIndex) * (size + gap), hotY,
                    static_cast<float>(size),
                    static_cast<std::size_t>(slotIndex) == inventory.selectedHotbar());
        }
'''
IU_SLOTLOOP_NEW = '''        if (assets != nullptr && assets->hotbar != 0) {
            // Vanilla hotbar texture (182x22) and the white selection frame (24x24).
            const float unit = static_cast<float>(size) / 18.0f;
            const float textureX = left - 2.0f * unit;
            const float textureY = hotY - 2.0f * unit;
            std::vector<float> backdrop;
            appendQuad(backdrop, textureX, textureY, 182.0f * unit, 22.0f * unit,
                       1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f, 1.0f, 1.0f);
            flush(backdrop, assets->hotbar, width, height);
            if (assets->hotbarSelection != 0) {
                std::vector<float> frame;
                appendQuad(frame,
                           textureX + 20.0f * unit * static_cast<float>(inventory.selectedHotbar())
                               - unit,
                           textureY - unit, 24.0f * unit, 24.0f * unit,
                           1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f, 1.0f, 1.0f);
                flush(frame, assets->hotbarSelection, width, height);
            }
        } else {
            for (int slotIndex = 0; slotIndex < static_cast<int>(Inventory::HotbarSlotCount);
                 ++slotIndex) {
                addSlot(left + static_cast<float>(slotIndex) * (size + gap), hotY,
                        static_cast<float>(size),
                        static_cast<std::size_t>(slotIndex) == inventory.selectedHotbar());
            }
        }
'''
IU_LABEL_OLD = "            const float healthRowY = hotY - hudIconSize - 2.0f * hudUnit;\n"
IU_LABEL_NEW = "            const float healthRowY = hotY - 19.0f * hudUnit;\n"

IU_HUD_GEOM_OLD = '''    const float gap = 5.0f;
    const float hotbarWidth = 9.0f * size + 8.0f * gap;
    const float left = (static_cast<float>(width) - hotbarWidth) * 0.5f + 2.0f;
'''
IU_HUD_GEOM_NEW = '''    // Vanilla: everything lines up with the 182-unit-wide hotbar texture.
    const float hotbarWidth = 182.0f * unit;
    const float left = std::floor((static_cast<float>(width) - hotbarWidth) * 0.5f);
'''
IU_ICONGAP_OLD = "    const float iconGap = unit;\n"
IU_ICONGAP_NEW = "    const float iconGap = -unit;  // vanilla icons overlap by one unit\n"
IU_FOODX_OLD = "    const float foodX = left + hotbarWidth - rowWidth - 2.0f;\n"
IU_FOODX_NEW = "    const float foodX = left + hotbarWidth - rowWidth;\n"
IU_ROWY_OLD = "    const float rowY = hotY - iconSize - 2.0f * unit;\n"
IU_ROWY_NEW = "    const float rowY = hotY - 19.0f * unit;\n"
IU_DARK_OLD = "    constexpr float Dark = 0.28f;\n"
IU_TINT_OLD = '''            const float tintRed = kind == 2 ? Dark : fullRed;
            const float tintGreen = kind == 2 ? Dark : fullGreen;
            const float tintBlue = kind == 2 ? Dark : fullBlue;
'''
IU_TINT_NEW = '''            // The vanilla icons are already coloured: no tint.
            const float tintRed = 1.0f;
            const float tintGreen = 1.0f;
            const float tintBlue = 1.0f;
'''
IU_LAMBDA_OLD = "                             GLuint blinkingFull = 0, GLuint blinkingHalf = 0) {\n"
IU_LAMBDA_NEW = ("                             GLuint blinkingFull = 0, GLuint blinkingHalf = 0,\n"
                 "                             bool reversed = false) {\n")
IU_ICONX_OLD = "            const float iconX = x + static_cast<float>(index) * (iconSize + iconGap);\n"
IU_ICONX_NEW = ("            const float iconX = x + static_cast<float>(reversed ? 9 - index : index)\n"
                "                * (iconSize + iconGap);\n")
IU_FOODCALL_OLD = '''            assets == nullptr ? std::array<GLuint, 3>{} : assets->hungerOutlines,
            0.76f, 0.69f, 0.54f);
'''
IU_FOODCALL_NEW = '''            assets == nullptr ? std::array<GLuint, 3>{} : assets->hungerOutlines,
            0.76f, 0.69f, 0.54f, 0, 0, true);
'''
IU_HEARTCALL_ANCHOR = "    drawBar(healthX, rowY, survival.health(),\n"
IU_XP_NEW = '''    // ---- experience bar, level number and crosshair ----
    if (assets != nullptr) {
        const float barX = left;
        const float barY = hotY - 9.0f * unit;
        if (assets->experienceBackground != 0) {
            std::vector<float> back;
            appendQuad(back, barX, barY, 182.0f * unit, 5.0f * unit, 1.0f, 1.0f, 1.0f, 1.0f,
                       true, 0.0f, 0.0f, 1.0f, 1.0f);
            flush(back, assets->experienceBackground, width, height);
        }
        const int filled = static_cast<int>(survival.experienceProgress() * 182.0f);
        if (assets->experienceProgress != 0 && filled > 0) {
            std::vector<float> bar;
            appendQuad(bar, barX, barY, static_cast<float>(filled) * unit, 5.0f * unit,
                       1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f,
                       static_cast<float>(filled) / 182.0f, 1.0f);
            flush(bar, assets->experienceProgress, width, height);
        }
        if (survival.experienceLevel() > 0 && assets->hasFont()) {
            const std::string levelText = std::to_string(survival.experienceLevel());
            const float textX = std::floor(
                (static_cast<float>(width) - textWidth(levelText, unit)) * 0.5f);
            const float textY = hotY - 15.0f * unit;
            const float offsets[4][2] = {{1.0f, 0.0f}, {-1.0f, 0.0f}, {0.0f, 1.0f}, {0.0f, -1.0f}};
            for (const auto& offset : offsets) {
                addText(textX + offset[0] * unit, textY + offset[1] * unit, levelText.c_str(),
                        unit, 0.0f, 0.0f, 0.0f, false);
            }
            addText(textX, textY, levelText.c_str(), unit, 0.5f, 1.0f, 0.125f, false);
            drawVertices(width, height, uiAtlas);
        }
        if (assets->crosshair != 0) {
            const float crossSize = 15.0f * unit;
            std::vector<float> cross;
            appendQuad(cross, std::floor((static_cast<float>(width) - crossSize) * 0.5f),
                       std::floor((static_cast<float>(height) - crossSize) * 0.5f),
                       crossSize, crossSize, 1.0f, 1.0f, 1.0f, 1.0f, true,
                       0.0f, 0.0f, 1.0f, 1.0f);
            flush(cross, assets->crosshair, width, height);
        }
    }

'''

# =========================================================================
# main.cpp
# =========================================================================
M_INCLUDE_OLD = '#include "SurvivalStats.hpp"\n'
M_INCLUDE_NEW = '#include "SurvivalStats.hpp"\n#include "ExperienceSave.hpp"\n'
M_LOAD_OLD = "    // MINI_VOXEL_KIT=1 ./build/mini_voxel  tops up a test kit"
M_LOAD_NEW = ("    loadExperience(worldDirectory, survival);  // missing file = level 0\n"
              + M_LOAD_OLD)
M_STATE_OLD = "    float meleeCooldown = 0.0f;\n"
M_STATE_NEW = '''    float meleeCooldown = 0.0f;
    Entity* lastHitMob = nullptr;     // for kill experience
    bool lastHitWasZombie = false;
    double lastHitTime = -10.0;
'''
M_HIT_OLD = "meleeCooldown = toolAttackCooldown(heldTool);\n"
M_HIT_NEW = '''meleeCooldown = toolAttackCooldown(heldTool);
lastHitMob = meleeTarget;
lastHitWasZombie = meleeTarget->mobType() == MobType::Zombie;
lastHitTime = glfwGetTime();
'''
M_KILL_ANCHOR = '''        for (const auto& entity : entityManager.entities()) {
            for (const ItemStack& drop : entity->pendingDrops) {
'''
M_KILL_NEW = '''        if (lastHitMob != nullptr) {
            // A mob we hit that is gone from the world was killed: give experience.
            bool stillThere = false;
            for (const auto& entity : entityManager.entities()) {
                if (entity.get() == lastHitMob) {
                    stillThere = true;
                    break;
                }
            }
            const double sinceHit = glfwGetTime() - lastHitTime;
            if (!stillThere) {
                if (sinceHit < 6.0) {
                    survival.addExperience(
                        lastHitWasZombie
                            ? 5 : 1 + static_cast<int>(naturalMobSpawnRandom() % 3U));
                }
                lastHitMob = nullptr;
            } else if (sinceHit >= 6.0) {
                lastHitMob = nullptr;
            }
        }
''' + M_KILL_ANCHOR
M_BREAK_OLD = '''                    soundManager.playBreak(isPlantBlock(target.blockType)
                                               ? Block::Grass : target.blockType);
'''
M_BREAK_NEW = M_BREAK_OLD + '''                    survival.addExperience(experienceForBlock(
                        target.blockType, miningTool, naturalMobSpawnRandom));
'''
M_SAVE_OLD = "    outline.clear();\n    entityManager.clear();\n"
M_SAVE_NEW = '''    {
        std::string experienceSaveError;
        if (!saveExperience(worldDirectory, survival, experienceSaveError)) {
            std::cerr << "Could not save experience: " << experienceSaveError << '\\n';
        }
    }
''' + M_SAVE_OLD


def build():
    texts = {}
    for name in FILES:
        path = SRC / name
        if not path.exists():
            raise PatchError(f"src/{name} not found - run this from the project root.")
        texts[name] = path.read_text(encoding="utf-8")
    if (SRC / NEW_FILE).exists():
        raise PatchError(f"src/{NEW_FILE} already exists - the patch looks already applied.")

    t = texts["SurvivalStats.hpp"]
    t = sub(t, SS_HPP_PUBLIC_OLD, SS_HPP_PUBLIC_NEW, "SurvivalStats.hpp")
    t = sub(t, SS_HPP_PRIVATE_OLD, SS_HPP_PRIVATE_NEW, "SurvivalStats.hpp")
    texts["SurvivalStats.hpp"] = t
    texts["SurvivalStats.cpp"] = texts["SurvivalStats.cpp"].rstrip("\n") + "\n" + SS_CPP_APPEND

    t = texts["UiAssets.hpp"]
    texts["UiAssets.hpp"] = sub(t, UA_HPP_OLD, UA_HPP_NEW, "UiAssets.hpp")
    t = texts["UiAssets.cpp"]
    t = sub(t, UA_CPP_LOAD_ANCHOR, UA_CPP_LOAD_NEW, "UiAssets.cpp")
    t = sub(t, UA_CPP_REL_OLD, UA_CPP_REL_NEW, "UiAssets.cpp")
    texts["UiAssets.cpp"] = t

    t = texts["InventoryUI.cpp"]
    n = "InventoryUI.cpp"
    t = sub(t, IU_SIZE_OLD, IU_SIZE_NEW, n)
    t = sub(t, IU_HOTY_OLD, IU_HOTY_NEW, n)
    t = sub_after(t, "int InventoryUI::slotAt(", IU_GAP_OLD, IU_GAP_NEW, n)
    t = sub_after(t, "        // In-game hotbar.\n", IU_GAP_OLD, IU_GAP_NEW, n)
    t = sub(t, IU_SLOTLOOP_OLD, IU_SLOTLOOP_NEW, n)
    t = sub(t, IU_LABEL_OLD, IU_LABEL_NEW, n)
    t = sub(t, IU_HUD_GEOM_OLD, IU_HUD_GEOM_NEW, n)
    t = sub(t, IU_ICONGAP_OLD, IU_ICONGAP_NEW, n)
    t = sub(t, IU_FOODX_OLD, IU_FOODX_NEW, n)
    t = sub(t, IU_ROWY_OLD, IU_ROWY_NEW, n)
    t = sub(t, IU_DARK_OLD, "", n)
    t = sub(t, IU_TINT_OLD, IU_TINT_NEW, n)
    t = sub(t, IU_LAMBDA_OLD, IU_LAMBDA_NEW, n)
    t = sub(t, IU_ICONX_OLD, IU_ICONX_NEW, n)
    t = sub(t, IU_FOODCALL_OLD, IU_FOODCALL_NEW, n)
    t = sub(t, IU_HEARTCALL_ANCHOR, IU_XP_NEW + IU_HEARTCALL_ANCHOR, n)
    texts["InventoryUI.cpp"] = t

    t = texts["main.cpp"]
    n = "main.cpp"
    t = sub(t, M_INCLUDE_OLD, M_INCLUDE_NEW, n)
    t = sub(t, M_LOAD_OLD, M_LOAD_NEW, n)
    t = sub(t, M_STATE_OLD, M_STATE_NEW, n)
    t = sub(t, M_HIT_OLD, M_HIT_NEW, n)
    t = sub(t, M_KILL_ANCHOR, M_KILL_NEW, n)
    t = sub(t, M_BREAK_OLD, M_BREAK_NEW, n)
    t = sub(t, M_SAVE_OLD, M_SAVE_NEW, n)
    texts["main.cpp"] = t
    return texts


def revert():
    if not BACKUP.exists():
        print("No .hud_backup/ folder - nothing to revert.")
        return 1
    for name in FILES:
        saved = BACKUP / name
        if saved.exists():
            shutil.copy2(saved, SRC / name)
            print(f"restored  src/{name}")
    target = SRC / NEW_FILE
    if target.exists():
        target.unlink()
        print(f"removed   src/{NEW_FILE}")
    print("Done. Rebuild the project.")
    return 0


def apply():
    if not SRC.is_dir():
        print("Run this from the project root (the folder that contains src/).")
        return 1
    try:
        texts = build()
    except PatchError as error:
        print("PATCH ABORTED - no file was changed.\n" + str(error))
        print("\nA file differs from what this script expects; send me that file.")
        return 1
    BACKUP.mkdir(exist_ok=True)
    for name in FILES:
        shutil.copy2(SRC / name, BACKUP / name)
        (SRC / name).write_text(texts[name], encoding="utf-8")
        print(f"patched   src/{name}")
    (SRC / NEW_FILE).write_text(EXPERIENCE_HPP, encoding="utf-8")
    print(f"created   src/{NEW_FILE}")
    needed = ["hotbar.png", "hotbar_selection.png", "crosshair.png",
              "experience_bar_background.png", "experience_bar_progress.png"]
    gui = ROOT / "assets" / "textures" / "gui"
    missing = [n for n in needed
               if not (gui / n).exists() and not (gui / "hud" / n).exists()]
    if missing:
        print("\nnote: these textures were not found in assets/textures/gui/: "
              + ", ".join(missing))
    print("\nDone. Rebuild the project (CMake picks up the new header automatically).")
    return 0


if __name__ == "__main__":
    sys.exit(revert() if "--revert" in sys.argv else apply())
