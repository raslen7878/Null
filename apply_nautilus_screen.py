#!/usr/bin/env python3
"""apply_nautilus_screen.py - the nautilus screen (saddle slot) and the saddle on its body.

Run from the project root after apply_nautilus_ride.py and apply_sit.py:
    python3 apply_nautilus_screen.py

1. SADDLE ON THE BODY. A saddled nautilus is drawn with assets/textures/entity/nautilus/
   saddle.png: the same shell box, slightly inflated, so the orange pad and the two small
   straps sit on top of the shell (same UV layout as nautilus.png). Adults only.

2. THE SCREEN. Sneak (Left Shift) + right click on a TAMED adult nautilus opens it, with
   your assets/textures/gui/nautilus.png as the background and your inventory below:
     * saddle slot (left of the black square): accepts a Saddle and gives it back; a saddle
       placed here equips it, taking it out removes it from the nautilus. Right clicking
       with a Saddle in the hand still equips it directly; right click (without Shift) on a
       saddled one still mounts it.
     * armor slot below it: shown (dimmed) but it accepts nothing yet.
     * the black square stays black (no 3D preview of the nautilus in the screen).
   The screen reuses the furnace screen (all clicking, dragging and shift clicking work as
   in a furnace): while it is open a dummy furnace far away holds the slots; it is removed
   when the screen closes. If the nautilus dies or leaves, the screen closes.

Patched (backups *.before_nautilus_screen):
    NautilusModel.hpp/.cpp, Nautilus.hpp/.cpp, Furnace.hpp/.cpp, InventoryUI.hpp/.cpp, main.cpp
Nothing is written unless every edit can be applied.
"""
import shutil
import sys
from pathlib import Path

SKIP_DIRS = {"savanna_pack", "tests", "tools", ".git", "__pycache__", "node_modules"}


def find_one(name, marker):
    hits = []
    for p in Path(".").rglob(name):
        if set(p.parts[:-1]) & SKIP_DIRS:
            continue
        if any(part.startswith("build") for part in p.parts[:-1]):
            continue
        try:
            if marker in p.read_text(encoding="utf-8", errors="ignore"):
                hits.append(p)
        except OSError:
            pass
    if len(hits) != 1:
        sys.exit("Expected exactly one %s containing '%s', found %d: %s"
                 % (name, marker, len(hits), [str(h) for h in hits]))
    return hits[0]


def replace_once(text, old, new, label):
    if text.count(old) != 1:
        sys.exit('%s: anchor found %d times (expected 1):\n%s' % (label, text.count(old), old))
    return text.replace(old, new)


# ------------------------------------------------------------ NautilusModel

MODEL_HPP_OLD = 'const SkinModel* getBaby();\n'
MODEL_HPP_NEW = MODEL_HPP_OLD + ('// The saddle layer (saddle.png on the shell); nullptr if the skin is missing.\n'
                                 'const SkinModel* getSaddle();\n')

MODEL_CPP_MEMBER_OLD = 'std::unique_ptr<SkinModel> babyModel;\n'
MODEL_CPP_MEMBER_NEW = MODEL_CPP_MEMBER_OLD + 'std::unique_ptr<SkinModel> saddleModel;\n'

MODEL_CPP_PARTS_OLD = '}\n\nnamespace NautilusModel {\n'
MODEL_CPP_PARTS_NEW = '''
// The saddle is drawn with saddle.png on the same shell box, grown a little so it does not
// flicker against the shell (same UV layout: the pad is on top, the straps on the sides).
std::vector<ModelPart> saddleParts() {
    std::vector<ModelPart> parts(1);
    parts[0] = adultParts()[NautilusModel::ShellUpper];
    parts[0].inflate += 0.25f;
    return parts;
}

}

namespace NautilusModel {
'''

MODEL_CPP_TAIL_OLD = '''    return ok;
}

void shutdown() {
    adultModel.reset();
    babyModel.reset();
}
'''
MODEL_CPP_TAIL_NEW = '''    constexpr const char* SaddlePath = "assets/textures/entity/nautilus/saddle.png";
    saddleModel = std::make_unique<SkinModel>(SaddlePath, saddleParts(), PixelScale);
    if (!saddleModel->isValid()) {
        std::cerr << "Could not load nautilus saddle skin '" << SaddlePath << "'\\n";
        saddleModel.reset();
    }
    return ok;
}

void shutdown() {
    adultModel.reset();
    babyModel.reset();
    saddleModel.reset();
}

const SkinModel* getSaddle() { return saddleModel.get(); }
'''

# ------------------------------------------------------------ Nautilus

NAUTILUS_HPP_OLD = '    bool isSaddled() const { return saddled; }\n'
NAUTILUS_HPP_NEW = NAUTILUS_HPP_OLD + '    void setSaddled(bool value) { saddled = value; }   // the nautilus screen\n'

NAUTILUS_DRAW_OLD = '                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});\n}\n'
NAUTILUS_DRAW_NEW = '''                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});

    // The saddle: the saddle skin drawn over the shell.
    if (saddled && !isBaby()) {
        if (const SkinModel* saddleModel = NautilusModel::getSaddle()) {
            const float noAngle = 0.0f;
            saddleModel->draw(shaderProgram, position, yaw, &noAngle, 1, flash, roll,
                              nullptr, nullptr, bodyPitch, Vec3{0.0f, 0.45f * scale, 0.0f},
                              Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
        }
    }
}
'''

# ------------------------------------------------------------ Furnace (mode flag)

FURNACE_HPP_OLD = 'float furnaceFuelSeconds(const ItemStack& stack);\n'
FURNACE_HPP_NEW = ('// NAUTILUS_SCREEN: while the nautilus screen is open (it reuses the furnace screen) the\n'
                   '// first slot accepts only a Saddle and the second slot accepts nothing.\n'
                   'extern bool furnaceNautilusMode;\n' + FURNACE_HPP_OLD)

FURNACE_FUEL_OLD = 'float furnaceFuelSeconds(const ItemStack& stack) {\n'
FURNACE_FUEL_NEW = ('bool furnaceNautilusMode = false;\n\n' + FURNACE_FUEL_OLD
                    + '    if (furnaceNautilusMode) return 0.0f;   // the armor slot accepts nothing yet\n')
FURNACE_SMELT_OLD = 'bool furnaceCanSmelt(const ItemStack& stack) {\n'
FURNACE_SMELT_NEW = (FURNACE_SMELT_OLD
                     + '    if (furnaceNautilusMode) {\n'
                       '        return stack.isCraftItem() && stack.craftItem == CraftItem::Saddle;\n'
                       '    }\n')

# ------------------------------------------------------------ InventoryUI

UI_HPP_API_OLD = '    int furnaceSlotAt(int width, int height, double cursorX, double cursorY) const;\n'
UI_HPP_API_NEW = UI_HPP_API_OLD + '''    // NAUTILUS_SCREEN: while on, the furnace slots are the saddle (0) and armor (1) slots.
    void setNautilusMode(bool value) { nautilusMode = value; }
    void drawNautilus(int width, int height, const Inventory& inventory,
                      const ItemStack& carried, double cursorX, double cursorY,
                      const FurnaceState& slots, GLuint atlas, GLuint uiAtlas);
'''
UI_HPP_MEMBER_OLD = '    const UiAssets* assets{nullptr};\n'
UI_HPP_MEMBER_NEW = UI_HPP_MEMBER_OLD + '''    bool nautilusMode{false};          // NAUTILUS_SCREEN
    GLuint nautilusPanel{0};
    bool nautilusPanelTried{false};
'''

UI_CPP_CLEAR_OLD = 'void InventoryUI::clear() {\n'
UI_CPP_CLEAR_NEW = UI_CPP_CLEAR_OLD + '''    if (nautilusPanel != 0) {
        glDeleteTextures(1, &nautilusPanel);
        nautilusPanel = 0;
    }
    nautilusPanelTried = false;
'''
UI_CPP_SLOT_OLD = '        if (furnaceSlotRect(layout, index).contains(x, y)) return index;\n'
UI_CPP_SLOT_NEW = '''        if (nautilusMode) {
            // The nautilus screen: 0 = saddle slot, 1 = armor slot, nothing else.
            if (index < 2 && guiRect(layout, 7.0f, index == 0 ? 17.0f : 35.0f,
                                     18.0f, 18.0f).contains(x, y)) {
                return index;
            }
            continue;
        }
        if (furnaceSlotRect(layout, index).contains(x, y)) return index;
'''

UI_CPP_DRAW = r'''

// NAUTILUS_SCREEN: the nautilus screen (background assets/textures/gui/nautilus.png). The
// saddle and armor slots are not part of the background (as in the game): they are drawn here.
void InventoryUI::drawNautilus(int width, int height, const Inventory& inventory,
                               const ItemStack& carried, double cursorX, double cursorY,
                               const FurnaceState& slots, GLuint atlas, GLuint uiAtlas) {
    if (width <= 0 || height <= 0 || program == 0) return;
    blockAtlas = atlas;
    iconAlpha = 1.0f;
    vertices.clear();
    blockVertices.clear();

    if (!nautilusPanelTried) {
        nautilusPanelTried = true;
        LoadedImage image;
        if (loadPngRgba("assets/textures/gui/nautilus.png", image)) {
            nautilusPanel = createTexture(image);
        }
    }

    const Layout layout = makeLayout(width, height, false);
    const float s = layout.s;
    const float slotBox = 18.0f * s;
    const float cursorPixelX = static_cast<float>(cursorX);
    const float cursorPixelY = static_cast<float>(cursorY);
    const int hoverSlot = slotAt(width, height, cursorX, cursorY, true, false);
    const int hoverNautilus = furnaceSlotAt(width, height, cursorX, cursorY);
    const Rect saddleRect = guiRect(layout, 7.0f, 17.0f, 18.0f, 18.0f);
    const Rect armorRect = guiRect(layout, 7.0f, 35.0f, 18.0f, 18.0f);

    addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height),
            0.06f, 0.06f, 0.06f, 0.72f, false);
    if (nautilusPanel != 0) {
        drawVertices(width, height, uiAtlas);
        addQuad(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height,
                1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f, 176.0f / 256.0f, 166.0f / 256.0f);
        drawVertices(width, height, nautilusPanel);
    } else {
        addPanel(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, s);
        for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
            const Rect r = mainSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
            const Rect r = hotbarSlotRect(layout, column);
            addInsetSlot(r.x, r.y, slotBox);
        }
    }
    // The two nautilus slots. The armor slot is dimmed: it accepts nothing yet.
    addInsetSlot(saddleRect.x, saddleRect.y, slotBox);
    addInsetSlot(armorRect.x, armorRect.y, slotBox);
    addQuad(armorRect.x + s, armorRect.y + s, slotBox - 2.0f * s, slotBox - 2.0f * s,
            0.0f, 0.0f, 0.0f, 0.45f, false);

    const float titleR = 0.25f;
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 6.0f * s, "Nautilus", s,
            titleR, titleR, titleR, false);
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 72.0f * s, "Inventory", s,
            titleR, titleR, titleR, false);

    if (hoverSlot >= 0) {
        const Rect r = hoverSlot < static_cast<int>(Inventory::MainSlotCount)
            ? mainSlotRect(layout, hoverSlot)
            : hotbarSlotRect(layout, hoverSlot - static_cast<int>(Inventory::MainSlotCount));
        addSlotHover(r.x, r.y, slotBox);
    }
    if (hoverNautilus == 0) addSlotHover(saddleRect.x, saddleRect.y, slotBox);
    drawVertices(width, height, uiAtlas);

    // Items.
    vertices.clear();
    const auto drawItem = [&](const Rect& r, const ItemStack& stack) {
        if (stack.empty()) return;
        const float pad = 1.0f * s;
        const float size = r.width - 2.0f * pad;
        if (stack.isTool()) addToolIcon(r.x + pad, r.y + pad, size, stack);
        else if (stack.isArmor()) addArmorIcon(r.x + pad, r.y + pad, size,
                                               stack.armor, stack.durability);
        else if (stack.isCraftItem()) addCraftItemIcon(r.x + pad, r.y + pad, size,
                                                       stack.craftItem, stack.durability);
        else addBlockIcon(r.x + pad, r.y + pad, size, stack.type);
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawItem(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawItem(hotbarSlotRect(layout, column),
                 inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawItem(saddleRect, slots.input);
    if (slots.input.empty() && carried.empty()) {
        // An empty saddle slot shows a faint saddle, like the game's slot hint.
        iconAlpha = 0.3f;
        addCraftItemIcon(saddleRect.x + s, saddleRect.y + s, slotBox - 2.0f * s,
                         CraftItem::Saddle);
        iconAlpha = 1.0f;
    }
    drawVertices(width, height, uiAtlas);

    // Stack counts.
    vertices.clear();
    const auto drawCount = [&](const Rect& r, const ItemStack& stack) {
        if (!stack.empty() && shouldDisplayStackCount(stack.count)) {
            addStackCount(r.x, r.y, s, stack.count);
        }
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawCount(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawCount(hotbarSlotRect(layout, column),
                  inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawVertices(width, height, uiAtlas);

    // Tooltip (only while the cursor is empty).
    vertices.clear();
    ItemStack hovered{};
    if (hoverSlot >= 0) hovered = inventory.slot(static_cast<std::size_t>(hoverSlot));
    else if (hoverNautilus == 0) hovered = slots.input;
    if (carried.empty() && !hovered.empty()) {
        std::string first = itemDisplayName(hovered);
        std::string second;
        if (hovered.isTool() || hovered.isArmor()
            || hovered.craftItem == CraftItem::FlintAndSteel) {
            second = durabilityTooltip(hovered);
        }
        const float lineAdvance = 10.0f * s;
        const float tooltipTextWidth = std::max(textWidth(first, s), textWidth(second, s));
        const float boxWidth = tooltipTextWidth + 8.0f * s;
        const float boxHeight = (second.empty() ? 1.0f : 2.0f) * lineAdvance + 4.0f * s;
        const float boxX = std::clamp(cursorPixelX + 6.0f * s, 2.0f,
            std::max(2.0f, static_cast<float>(width) - boxWidth - 2.0f));
        const float boxY = std::clamp(cursorPixelY - 6.0f * s - boxHeight, 2.0f,
            std::max(2.0f, static_cast<float>(height) - boxHeight - 2.0f));
        addQuad(boxX - s, boxY - s, boxWidth + 2.0f * s, boxHeight + 2.0f * s,
                0.063f, 0.0f, 0.063f, 0.94f, false);
        addQuad(boxX, boxY, boxWidth, boxHeight, 0.16f, 0.0f, 0.39f, 0.94f, false);
        addQuad(boxX + s, boxY + s, boxWidth - 2.0f * s, boxHeight - 2.0f * s,
                0.063f, 0.0f, 0.063f, 0.94f, false);
        addText(boxX + 4.0f * s, boxY + 3.0f * s, first.c_str(), s);
        if (!second.empty()) {
            addText(boxX + 4.0f * s, boxY + 3.0f * s + lineAdvance, second.c_str(), s,
                    0.67f, 0.67f, 0.67f);
        }
    }
    drawVertices(width, height, uiAtlas);

    // Carried stack follows the cursor.
    if (!carried.empty()) {
        const Rect hand{cursorPixelX - slotBox * 0.5f, cursorPixelY - slotBox * 0.5f,
                        slotBox, slotBox};
        vertices.clear();
        drawItem(hand, carried);
        drawVertices(width, height, uiAtlas);
        vertices.clear();
        drawCount(hand, carried);
        drawVertices(width, height, uiAtlas);
    }
}
'''

# ------------------------------------------------------------ main.cpp

MAIN_STATE_OLD = '    bool nautilusDashKeyWasDown = false;\n'
MAIN_STATE_NEW = MAIN_STATE_OLD + '    Nautilus* nautilusScreen = nullptr;   // NAUTILUS_SCREEN: the nautilus whose screen is open\n'

MAIN_CLOSE_OLD = '        furnaceOpen = false;\n'
MAIN_CLOSE_NEW = r'''        if (nautilusScreen != nullptr) {
            // NAUTILUS_SCREEN: last sync of the saddle slot, then remove the dummy furnace
            // that held the slots (the saddle stays on the nautilus).
            bool screenNautilusAlive = false;
            for (const auto& entity : entityManager.entities()) {
                if (entity.get() == nautilusScreen && !entity->dying && !entity->dead) {
                    screenNautilusAlive = true;
                    break;
                }
            }
            FurnaceState* screenSlots = furnaces.find(furnaceX, furnaceY, furnaceZ);
            if (screenNautilusAlive && screenSlots != nullptr) {
                nautilusScreen->setSaddled(!screenSlots->input.empty()
                                           && screenSlots->input.craftItem == CraftItem::Saddle);
            }
            if (screenSlots != nullptr) *screenSlots = FurnaceState{};
            furnaces.release(furnaceX, furnaceY, furnaceZ, inventory);
            nautilusScreen = nullptr;
            furnaceNautilusMode = false;
            inventoryUI.setNautilusMode(false);
        }
        furnaceOpen = false;
'''

# The anchor stops before the closing ') {': BREED_NAUTILUS added a second condition line after it,
# so the shorter text matches both the old one-line form and the current multi-line form.
MAIN_OPEN_OLD = '            } else if (nautilus->isTamed() && nautilus->isSaddled() && !nautilus->isBaby()'
MAIN_OPEN_NEW = r'''            } else if (nautilus->isTamed() && !nautilus->isBaby()
                       && glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS) {
                // NAUTILUS_SCREEN: sneak + right click opens the nautilus screen (saddle slot).
                // It reuses the furnace screen, with a dummy furnace far away as its slots.
                nautilusScreen = nautilus;
                furnaceX = 1000000;
                furnaceY = 64;
                furnaceZ = 1000000;
                FurnaceState& screenSlots = furnaces.open(furnaceX, furnaceY, furnaceZ);
                screenSlots = FurnaceState{};
                if (nautilus->isSaddled()) {
                    screenSlots.input = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::Saddle};
                }
                furnaceNautilusMode = true;
                inventoryUI.setNautilusMode(true);
                furnaceOpen = true;
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
                shearedSheep = true;
''' + MAIN_OPEN_OLD

MAIN_SYNC_OLD = '        // NAUTILUS: a calm nautilus follows a player holding a fish; the rider steers.\n'
MAIN_SYNC_NEW = r'''        // NAUTILUS_SCREEN: while its screen is open the saddle slot and the nautilus follow
        // each other; the screen closes if the nautilus is gone.
        if (nautilusScreen != nullptr) {
            bool screenNautilusAlive = false;
            for (const auto& entity : entityManager.entities()) {
                if (entity.get() == nautilusScreen && !entity->dying && !entity->dead) {
                    screenNautilusAlive = true;
                    break;
                }
            }
            FurnaceState* screenSlots = furnaces.find(furnaceX, furnaceY, furnaceZ);
            if (!screenNautilusAlive || screenSlots == nullptr || !furnaceOpen) {
                closeScreens();
            } else {
                if (screenSlots->input.count > 1) {
                    // The slot holds a single saddle: the rest goes back to the inventory.
                    ItemStack extraSaddles = screenSlots->input;
                    extraSaddles.count -= 1;
                    screenSlots->input.count = 1;
                    insertStack(inventory, extraSaddles);
                }
                nautilusScreen->setSaddled(!screenSlots->input.empty()
                                           && screenSlots->input.craftItem == CraftItem::Saddle);
            }
        }
''' + MAIN_SYNC_OLD

MAIN_DRAW_OLD = '''                inventoryUI.drawFurnace(width, height, inventory, carried, cursorX, cursorY,
                                        shownFurnace != nullptr ? *shownFurnace : emptyFurnace,
                                        textureAtlas, uiAtlas);
'''
MAIN_DRAW_NEW = '''                if (nautilusScreen != nullptr) {
                    inventoryUI.drawNautilus(width, height, inventory, carried, cursorX, cursorY,
                                             shownFurnace != nullptr ? *shownFurnace : emptyFurnace,
                                             textureAtlas, uiAtlas);
                } else {
                    inventoryUI.drawFurnace(width, height, inventory, carried, cursorX, cursorY,
                                            shownFurnace != nullptr ? *shownFurnace : emptyFurnace,
                                            textureAtlas, uiAtlas);
                }
'''


def main():
    nautilus = [p for p in Path('.').rglob('entities/mobs/passive/nautilus/Nautilus.cpp')
                if not (set(p.parts) & SKIP_DIRS)]
    if len(nautilus) > 1:
        preferred = [p for p in nautilus if p.parts[0] == 'src']
        if len(preferred) == 1:
            nautilus = preferred
    if len(nautilus) != 1:
        sys.exit('Nautilus.cpp not found (or several copies) - run apply_nautilus.py first')
    folder = nautilus[0].parent

    paths = {
        'model_h': folder / 'NautilusModel.hpp',
        'model_cpp': folder / 'NautilusModel.cpp',
        'nautilus_h': folder / 'Nautilus.hpp',
        'nautilus_cpp': folder / 'Nautilus.cpp',
        'furnace_h': find_one('Furnace.hpp', 'furnaceFuelSeconds'),
        'furnace_cpp': find_one('Furnace.cpp', 'bool furnaceCanSmelt'),
        'ui_h': find_one('InventoryUI.hpp', 'furnaceSlotAt'),
        'ui_cpp': find_one('InventoryUI.cpp', 'InventoryUI::drawFurnace'),
        'main': find_one('main.cpp', 'riddenNautilus'),
    }
    for key in ('model_h', 'model_cpp', 'nautilus_h', 'nautilus_cpp'):
        if not paths[key].exists():
            sys.exit('%s not found - run apply_nautilus.py first' % paths[key])
    texts = {key: path.read_text(encoding='utf-8') for key, path in paths.items()}
    if 'ShellUpper' not in texts['model_h']:
        sys.exit('Run apply_nautilus_exact.py first; nothing changed.')
    if 'isSaddled' not in texts['nautilus_h']:
        sys.exit('Run apply_nautilus_ride.py first; nothing changed.')
    if 'getSaddle' in texts['model_h'] or 'nautilusScreen' in texts['main']:
        sys.exit('The nautilus screen was already applied; nothing changed.')

    texts['model_h'] = replace_once(texts['model_h'], MODEL_HPP_OLD, MODEL_HPP_NEW, 'NautilusModel.hpp')
    texts['model_cpp'] = replace_once(texts['model_cpp'], MODEL_CPP_MEMBER_OLD, MODEL_CPP_MEMBER_NEW,
                                      'NautilusModel.cpp')
    texts['model_cpp'] = replace_once(texts['model_cpp'], MODEL_CPP_PARTS_OLD, MODEL_CPP_PARTS_NEW,
                                      'NautilusModel.cpp')
    texts['model_cpp'] = replace_once(texts['model_cpp'], MODEL_CPP_TAIL_OLD, MODEL_CPP_TAIL_NEW,
                                      'NautilusModel.cpp')
    texts['nautilus_h'] = replace_once(texts['nautilus_h'], NAUTILUS_HPP_OLD, NAUTILUS_HPP_NEW,
                                       'Nautilus.hpp')
    texts['nautilus_cpp'] = replace_once(texts['nautilus_cpp'], NAUTILUS_DRAW_OLD, NAUTILUS_DRAW_NEW,
                                         'Nautilus.cpp')
    texts['furnace_h'] = replace_once(texts['furnace_h'], FURNACE_HPP_OLD, FURNACE_HPP_NEW,
                                      'Furnace.hpp')
    texts['furnace_cpp'] = replace_once(texts['furnace_cpp'], FURNACE_FUEL_OLD, FURNACE_FUEL_NEW,
                                        'Furnace.cpp')
    texts['furnace_cpp'] = replace_once(texts['furnace_cpp'], FURNACE_SMELT_OLD, FURNACE_SMELT_NEW,
                                        'Furnace.cpp')
    texts['ui_h'] = replace_once(texts['ui_h'], UI_HPP_API_OLD, UI_HPP_API_NEW, 'InventoryUI.hpp')
    texts['ui_h'] = replace_once(texts['ui_h'], UI_HPP_MEMBER_OLD, UI_HPP_MEMBER_NEW,
                                 'InventoryUI.hpp')
    texts['ui_cpp'] = replace_once(texts['ui_cpp'], UI_CPP_CLEAR_OLD, UI_CPP_CLEAR_NEW,
                                   'InventoryUI.cpp')
    texts['ui_cpp'] = replace_once(texts['ui_cpp'], UI_CPP_SLOT_OLD, UI_CPP_SLOT_NEW,
                                   'InventoryUI.cpp')
    texts['ui_cpp'] = texts['ui_cpp'].rstrip('\n') + '\n' + UI_CPP_DRAW
    texts['main'] = replace_once(texts['main'], MAIN_STATE_OLD, MAIN_STATE_NEW, 'main.cpp')
    texts['main'] = replace_once(texts['main'], MAIN_CLOSE_OLD, MAIN_CLOSE_NEW, 'main.cpp')
    texts['main'] = replace_once(texts['main'], MAIN_OPEN_OLD, MAIN_OPEN_NEW, 'main.cpp')
    texts['main'] = replace_once(texts['main'], MAIN_SYNC_OLD, MAIN_SYNC_NEW, 'main.cpp')
    texts['main'] = replace_once(texts['main'], MAIN_DRAW_OLD, MAIN_DRAW_NEW, 'main.cpp')

    for path in paths.values():
        shutil.copy2(path, str(path) + '.before_nautilus_screen')
    for key, path in paths.items():
        path.write_text(texts[key], encoding='utf-8')
    print('Patched:', *paths.values())
    print('Rebuild:  cmake --build build -j')
    print('Tame a nautilus, then Shift + right click it to open its screen (saddle slot).')


if __name__ == '__main__':
    main()
