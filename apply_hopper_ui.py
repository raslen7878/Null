#!/usr/bin/env python3
"""HOPPER_UI (patch 2 of 3): right-click a hopper to open a 5-slot screen.

Design: the hopper reuses the chest screen logic in main.cpp (click, shift-click, drag, drop)
and the chest storage (ChestManager, so chests.dat already saves it and breaking the hopper already
hands the items back). Only the first 5 of the 27 ChestState slots are used:
  * Chest.hpp / Chest.cpp      : HopperSlotCount = 5 and hopperQuickMoveIn (shift-click from the
                                 inventory only fills those 5 slots)
  * InventoryUI.hpp / .cpp     : hopper mode (chestSlotAt returns 0..4), hopperSlotAt, drawHopper
                                 (the usual panel; gui/hopper.png can replace it later)
  * main.cpp                   : right-click opens it, closing it, shift-click, drawing

Run from the project root, AFTER apply_hopper_block.py:  python3 apply_hopper_ui.py [--root DIR]
All-or-nothing. Backups: <file>.before_hopper_ui.
"""
import argparse
import pathlib
import shutil
import sys

TAG = "HOPPER_UI"
EDITS = {}


def fail(message):
    raise SystemExit("apply_hopper_ui.py: " + message + "\nNothing was changed.")


def edit(name, old, new, expected=1):
    def apply(text):
        found = text.count(old)
        if found != expected:
            fail(f"{name}: anchor expected {expected}x, found {found}x:\n{old}")
        return text.replace(old, new)
    EDITS.setdefault(name, []).append(apply)


# ================================================================================ Chest.hpp
edit("Chest.hpp",
     "constexpr std::size_t ChestSlotCount = 27;\n",
     "constexpr std::size_t ChestSlotCount = 27;\n"
     "// HOPPER_UI: a hopper keeps its items in the first 5 slots of a ChestState.\n"
     "constexpr std::size_t HopperSlotCount = 5;\n")
edit("Chest.hpp",
     "bool chestQuickMoveIn(ChestState& chest, Inventory& inventory, std::size_t slotIndex);\n",
     "bool chestQuickMoveIn(ChestState& chest, Inventory& inventory, std::size_t slotIndex);\n"
     "// HOPPER_UI: the same, but only the first HopperSlotCount slots are used.\n"
     "bool hopperQuickMoveIn(ChestState& chest, Inventory& inventory, std::size_t slotIndex);\n")

# ================================================================================ Chest.cpp
edit("Chest.cpp",
     "bool chestQuickMoveIn(ChestState& chest, Inventory& inventory, std::size_t slotIndex) {\n"
     "    if (slotIndex >= Inventory::SlotCount) return false;\n",
     "// HOPPER_UI: shared by the chest (27 slots) and the hopper (the first 5).\n"
     "static bool quickMoveIntoSlots(ChestState& chest, Inventory& inventory,\n"
     "                               std::size_t slotIndex, std::size_t usableSlots) {\n"
     "    if (slotIndex >= Inventory::SlotCount) return false;\n")
edit("Chest.cpp",
     "        for (ItemStack& target : chest.slots) {\n"
     "            if (stack.empty()) break;\n"
     "            if (target.empty() || !stacksMerge(target, stack)) continue;\n",
     "        for (std::size_t slotNumber = 0; slotNumber < usableSlots; ++slotNumber) {\n"
     "            ItemStack& target = chest.slots[slotNumber];\n"
     "            if (stack.empty()) break;\n"
     "            if (target.empty() || !stacksMerge(target, stack)) continue;\n")
edit("Chest.cpp",
     "    for (ItemStack& target : chest.slots) {\n"
     "        if (stack.empty()) break;\n"
     "        if (!target.empty()) continue;\n",
     "    for (std::size_t slotNumber = 0; slotNumber < usableSlots; ++slotNumber) {\n"
     "        ItemStack& target = chest.slots[slotNumber];\n"
     "        if (stack.empty()) break;\n"
     "        if (!target.empty()) continue;\n")
edit("Chest.cpp",
     "    if (!stack.empty() && stack.count == original) return false;  // chest is full\n"
     "    return inventory.setSlot(slotIndex, stack);\n}\n",
     "    if (!stack.empty() && stack.count == original) return false;  // chest is full\n"
     "    return inventory.setSlot(slotIndex, stack);\n}\n\n"
     "bool chestQuickMoveIn(ChestState& chest, Inventory& inventory, std::size_t slotIndex) {\n"
     "    return quickMoveIntoSlots(chest, inventory, slotIndex, ChestSlotCount);\n}\n\n"
     "bool hopperQuickMoveIn(ChestState& chest, Inventory& inventory, std::size_t slotIndex) {\n"
     "    return quickMoveIntoSlots(chest, inventory, slotIndex, HopperSlotCount);\n}\n")

# ============================================================================ InventoryUI.hpp
edit("InventoryUI.hpp",
     "    void setNautilusMode(bool value) { nautilusMode = value; }\n",
     "    void setNautilusMode(bool value) { nautilusMode = value; }\n"
     "    // HOPPER_UI: while on, the chest screen is a hopper: chestSlotAt returns 0..4 only.\n"
     "    void setHopperMode(bool value) { hopperMode = value; }\n"
     "    int hopperSlotAt(int width, int height, double cursorX, double cursorY) const;\n"
     "    void drawHopper(int width, int height, const Inventory& inventory,\n"
     "                    const ItemStack& carried, double cursorX, double cursorY,\n"
     "                    const ChestState& hopper, GLuint atlas, GLuint uiAtlas);\n")
edit("InventoryUI.hpp",
     "    bool nautilusMode{false};",
     "    bool hopperMode{false};   // HOPPER_UI\n    bool nautilusMode{false};")

# ============================================================================ InventoryUI.cpp
HOPPER_DRAW = r'''// HOPPER_UI: the hopper screen. Its 5 slots are the first 5 of a ChestState. The panel is
// vanilla's 176 x 133 hopper panel: its 96 px inventory part sits where every other screen has it,
// so the hopper panel fills the bottom 133 px of the usual 166 px panel.
static Rect hopperSlotRect(const Layout& layout, int index) {
    const float s = layout.s;
    return Rect{layout.panel.x + (43.0f + 18.0f * static_cast<float>(index)) * s,
                layout.panel.y + 52.0f * s, 18.0f * s, 18.0f * s};
}

int InventoryUI::hopperSlotAt(int width, int height, double cursorX, double cursorY) const {
    if (width <= 0 || height <= 0) return -1;
    const Layout layout = makeLayout(width, height, false);
    const float x = static_cast<float>(cursorX);
    const float y = static_cast<float>(cursorY);
    for (int index = 0; index < static_cast<int>(HopperSlotCount); ++index) {
        if (hopperSlotRect(layout, index).contains(x, y)) return index;
    }
    return -1;
}

void InventoryUI::drawHopper(int width, int height, const Inventory& inventory,
                             const ItemStack& carried, double cursorX, double cursorY,
                             const ChestState& hopper, GLuint atlas, GLuint uiAtlas) {
    if (width <= 0 || height <= 0 || program == 0) return;
    blockAtlas = atlas;
    iconAlpha = 1.0f;
    vertices.clear();
    blockVertices.clear();

    const Layout layout = makeLayout(width, height, false);
    const float s = layout.s;
    const float slotBox = 18.0f * s;
    const float cursorPixelX = static_cast<float>(cursorX);
    const float cursorPixelY = static_cast<float>(cursorY);
    const int hoverSlot = slotAt(width, height, cursorX, cursorY, true, false);
    const int hoverHopper = hopperSlotAt(width, height, cursorX, cursorY);
    const int hopperSlots = static_cast<int>(HopperSlotCount);

    addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height),
            0.06f, 0.06f, 0.06f, 0.72f, false);
    addPanel(layout.panel.x, layout.panel.y + 33.0f * s, layout.panel.width, 133.0f * s, s);
    for (int index = 0; index < hopperSlots; ++index) {
        const Rect r = hopperSlotRect(layout, index);
        addInsetSlot(r.x, r.y, slotBox);
    }
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        const Rect r = mainSlotRect(layout, index);
        addInsetSlot(r.x, r.y, slotBox);
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        const Rect r = hotbarSlotRect(layout, column);
        addInsetSlot(r.x, r.y, slotBox);
    }

    const float titleR = 0.25f;
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 39.0f * s, "Hopper", s,
            titleR, titleR, titleR, false);
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 72.0f * s, "Inventory", s,
            titleR, titleR, titleR, false);

    if (hoverSlot >= 0) {
        const Rect r = hoverSlot < static_cast<int>(Inventory::MainSlotCount)
            ? mainSlotRect(layout, hoverSlot)
            : hotbarSlotRect(layout, hoverSlot - static_cast<int>(Inventory::MainSlotCount));
        addSlotHover(r.x, r.y, slotBox);
    }
    if (hoverHopper >= 0) {
        const Rect r = hopperSlotRect(layout, hoverHopper);
        addSlotHover(r.x, r.y, slotBox);
    }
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
    for (int index = 0; index < hopperSlots; ++index) {
        drawItem(hopperSlotRect(layout, index), hopper.slots[static_cast<std::size_t>(index)]);
    }
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawItem(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawItem(hotbarSlotRect(layout, column),
                 inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawVertices(width, height, uiAtlas);

    // Stack counts.
    vertices.clear();
    const auto drawCount = [&](const Rect& r, const ItemStack& stack) {
        if (!stack.empty() && shouldDisplayStackCount(stack.count)) {
            addStackCount(r.x, r.y, s, stack.count);
        }
    };
    for (int index = 0; index < hopperSlots; ++index) {
        drawCount(hopperSlotRect(layout, index), hopper.slots[static_cast<std::size_t>(index)]);
    }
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
    else if (hoverHopper >= 0) hovered = hopper.slots[static_cast<std::size_t>(hoverHopper)];
    if (carried.empty() && !hovered.empty()) {
        std::string first = itemDisplayName(hovered);
        std::string second;
        if (hovered.isTool() || hovered.isArmor()
            || hovered.craftItem == CraftItem::FlintAndSteel
            || hovered.craftItem == CraftItem::Bow) {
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
DRAW_CHEST_HEAD = ("void InventoryUI::drawChest(int width, int height, const Inventory& inventory,\n"
                   "                            const ItemStack& carried, double cursorX, double cursorY,\n"
                   "                            const ChestState& chest, GLuint atlas, GLuint uiAtlas,\n"
                   "                            const char* containerName) {\n")
edit("InventoryUI.cpp", DRAW_CHEST_HEAD, HOPPER_DRAW + DRAW_CHEST_HEAD)
edit("InventoryUI.cpp",
     "int InventoryUI::chestSlotAt(int width, int height, double cursorX,\n"
     "                             double cursorY) const {\n"
     "    if (width <= 0 || height <= 0) return -1;\n",
     "int InventoryUI::chestSlotAt(int width, int height, double cursorX,\n"
     "                             double cursorY) const {\n"
     "    if (width <= 0 || height <= 0) return -1;\n"
     "    if (hopperMode) return hopperSlotAt(width, height, cursorX, cursorY);   // HOPPER_UI\n")

# ================================================================================== main.cpp
edit("main.cpp",
     "    bool barrelBlockOpened = false;\n",
     "    bool barrelBlockOpened = false;\n"
     "    bool hopperScreenOpen = false;   // HOPPER_UI: the chest screen shows a hopper (5 slots)\n")
edit("main.cpp",
     "        if (chestOpen) {\n"
     "            if (barrelBlockOpened) soundManager.playBarrel(false);\n",
     "        if (chestOpen && !hopperScreenOpen) {   // HOPPER_UI: no chest sound for a hopper\n"
     "            if (barrelBlockOpened) soundManager.playBarrel(false);\n")
edit("main.cpp",
     "        chestOpen = false;\n"
     "        brewingStandOpen = false;\n"
     "        stonecutterOpen = false;\n",
     "        chestOpen = false;\n"
     "        hopperScreenOpen = false;   // HOPPER_UI\n"
     "        inventoryUI.setHopperMode(false);\n"
     "        brewingStandOpen = false;\n"
     "        stonecutterOpen = false;\n")
edit("main.cpp",
     "                        chestQuickMoveIn(chest, inventory, index);\n",
     "                        if (hopperScreenOpen) hopperQuickMoveIn(chest, inventory, index);   // HOPPER_UI\n"
     "                        else chestQuickMoveIn(chest, inventory, index);\n")
edit("main.cpp",
     "            } else if (target.blockType == Block::Chest\n"
     "                       || isBarrelBlock(target.blockType)) {\n",
     "            } else if (redstone::isHopper(target.blockType)) {   // HOPPER_UI\n"
     "                chestX = target.block.x;\n"
     "                chestY = target.block.y;\n"
     "                chestZ = target.block.z;\n"
     "                chests.open(chestX, chestY, chestZ);\n"
     "                barrelBlockOpened = false;\n"
     "                hopperScreenOpen = true;\n"
     "                inventoryUI.setHopperMode(true);\n"
     "                chestOpen = true;\n"
     "                craftingOpen = true;\n"
     "                craftingGridSize = 3;\n"
     "                recipeBook.close();\n"
     "                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);\n"
     "                firstMouse = true;\n"
     "            } else if (target.blockType == Block::Chest\n"
     "                       || isBarrelBlock(target.blockType)) {\n")
edit("main.cpp",
     "                inventoryUI.drawChest(width, height, inventory, carried, cursorX, cursorY,\n"
     "                                      shownChest != nullptr ? *shownChest : emptyChest,\n"
     "                                      textureAtlas, uiAtlas,\n"
     "                                      barrelBlockOpened ? \"Barrel\" : \"Chest\");\n",
     "                if (hopperScreenOpen) {   // HOPPER_UI\n"
     "                    inventoryUI.drawHopper(width, height, inventory, carried, cursorX, cursorY,\n"
     "                                           shownChest != nullptr ? *shownChest : emptyChest,\n"
     "                                           textureAtlas, uiAtlas);\n"
     "                } else {\n"
     "                inventoryUI.drawChest(width, height, inventory, carried, cursorX, cursorY,\n"
     "                                      shownChest != nullptr ? *shownChest : emptyChest,\n"
     "                                      textureAtlas, uiAtlas,\n"
     "                                      barrelBlockOpened ? \"Barrel\" : \"Chest\");\n"
     "                }\n")


def find_file(root, name):
    direct = root / "src" / name
    if direct.is_file():
        return direct
    hits = [p for p in root.rglob(name) if p.is_file()
            and not any(part in ("tests", "tools", "build", "build_asan", "end", "nether", ".git")
                        for part in p.parts)]
    if len(hits) == 1:
        return hits[0]
    fail(f"could not find a unique {name} under {root} (found {len(hits)})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    root = pathlib.Path(parser.parse_args().root).resolve()
    if "isHopper" not in find_file(root, "BlockStates.hpp").read_text(encoding="utf-8"):
        fail("BlockStates.hpp has no isHopper: run apply_hopper_block.py first")
    results = {}
    for name, functions in EDITS.items():
        path = find_file(root, name)
        text = path.read_text(encoding="utf-8")
        if TAG in text:
            print(f"{path}: already patched, skipping")
            continue
        for function in functions:
            text = function(text)
        results[path] = text
    for path, text in results.items():
        backup = path.with_name(path.name + ".before_hopper_ui")
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"patched {path}")
    print("Done. Rebuild: right-click a hopper to open it.")


if __name__ == "__main__":
    sys.exit(main())
