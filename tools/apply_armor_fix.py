#!/usr/bin/env python3
"""
Armor equip fix for the Null/mini_voxel project.

Usage (from the project root, the folder that contains src/):
    python3 apply_armor_fix.py            # patches ./src
    python3 apply_armor_fix.py path/to/src

Patches: Inventory.hpp, Inventory.cpp, InventoryUI.hpp, InventoryUI.cpp, main.cpp
Each file is backed up as <file>.before_armor_equip first. Every edit is checked
to match exactly once; if anything does not match, NOTHING is written.
"""
import shutil
import sys
from pathlib import Path

src = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("src")

EDITS = {}

# ---------------------------------------------------------------- Inventory.hpp
EDITS["Inventory.hpp"] = [(
"""    bool setEquippedArmor(ArmorSlot slot, ItemStack stack);
""",
"""    bool setEquippedArmor(ArmorSlot slot, ItemStack stack);
    // Left/right click on an armor slot while holding `carried`:
    //  - empty hand: take the equipped piece into the hand
    //  - matching armor piece in hand: equip it (swap if the slot is occupied)
    bool equipCarried(ArmorSlot slot, ItemStack& carried);
    // Shift/right click on an armor item in the inventory: equip it (swaps with
    // the piece already worn). Returns false if the slot does not hold armor.
    bool quickEquip(std::size_t slotIndex);
    // Shift click on an armor slot: move the worn piece back into the inventory.
    bool quickUnequip(ArmorSlot slot);
""")]

# ---------------------------------------------------------------- Inventory.cpp
EDITS["Inventory.cpp"] = [(
"""int Inventory::add(Block type, int count) {""",
"""bool Inventory::equipCarried(ArmorSlot slot, ItemStack& carried) {
    const auto index = static_cast<std::size_t>(slot);
    if (index >= ArmorSlotCount) return false;

    if (carried.empty()) {
        if (equipped[index].empty()) return false;
        carried = equipped[index];
        equipped[index] = {};
        return true;
    }

    if (!carried.isArmor() || !isValidArmorType(carried.armor)
        || armorSlotFor(carried.armor) != slot) {
        return false;
    }

    std::swap(equipped[index], carried);
    return true;
}

bool Inventory::quickEquip(std::size_t slotIndex) {
    if (slotIndex >= SlotCount) return false;
    ItemStack& from = slots[slotIndex];
    if (!from.isArmor() || !isValidArmorType(from.armor)) return false;

    const auto index = static_cast<std::size_t>(armorSlotFor(from.armor));
    std::swap(equipped[index], from);
    return true;
}

bool Inventory::quickUnequip(ArmorSlot slot) {
    const auto index = static_cast<std::size_t>(slot);
    if (index >= ArmorSlotCount || equipped[index].empty()) return false;

    ItemStack piece = equipped[index];
    if (!insertStack(*this, piece)) return false;  // inventory full
    equipped[index] = {};
    return true;
}

int Inventory::add(Block type, int count) {""")]

# -------------------------------------------------------------- InventoryUI.hpp
EDITS["InventoryUI.hpp"] = [(
"""    bool craftingOutputAt(int width, int height, double cursorX, double cursorY,
                          int craftingGridSize, bool recipeBookOpen = false) const;
""",
"""    bool craftingOutputAt(int width, int height, double cursorX, double cursorY,
                          int craftingGridSize, bool recipeBookOpen = false) const;
    // 0..3 = helmet, chestplate, leggings, boots (survival inventory only), or -1.
    int armorSlotAt(int width, int height, double cursorX, double cursorY,
                    bool inventoryOpen, bool recipeBookOpen = false) const;
""")]

# -------------------------------------------------------------- InventoryUI.cpp
EDITS["InventoryUI.cpp"] = [
# 1) armor rect helper
("""Rect hotbarSlotRect(const Layout& layout, int column) {""",
"""Rect armorSlotRect(const Layout& layout, int index) {
    return guiRect(layout, 7.0f, 7.0f + 18.0f * static_cast<float>(index),
                   18.0f, 18.0f);
}

Rect hotbarSlotRect(const Layout& layout, int column) {"""),
# 2) hit test
("""bool InventoryUI::panelContains(int width, int height, double cursorX,""",
"""int InventoryUI::armorSlotAt(int width, int height, double cursorX, double cursorY,
                             bool inventoryOpen, bool recipeBookOpen) const {
    if (width <= 0 || height <= 0 || !inventoryOpen) return -1;
    const Layout layout = makeLayout(width, height, recipeBookOpen);
    const float x = static_cast<float>(cursorX);
    const float y = static_cast<float>(cursorY);
    for (int index = 0; index < static_cast<int>(ArmorSlotCount); ++index) {
        if (armorSlotRect(layout, index).contains(x, y)) return index;
    }
    return -1;
}

bool InventoryUI::panelContains(int width, int height, double cursorX,"""),
# 3) hide the empty-slot silhouette when a piece is worn
("""            for (int armor = 0; armor < 4; ++armor) {
                icon(armor, 8.0f, 8.0f + 18.0f * static_cast<float>(armor));
            }""",
"""            for (int armor = 0; armor < 4; ++armor) {
                if (!inventory.equippedArmor(static_cast<ArmorSlot>(armor)).empty()) {
                    continue;  // a worn piece covers the silhouette
                }
                icon(armor, 8.0f, 8.0f + 18.0f * static_cast<float>(armor));
            }"""),
# 4) hover highlight
("""        if (hoverSlot == static_cast<int>(Inventory::MainSlotCount) + column) {
            addSlotHover(r.x, r.y, slotBox);
        }
    }
""",
"""        if (hoverSlot == static_cast<int>(Inventory::MainSlotCount) + column) {
            addSlotHover(r.x, r.y, slotBox);
        }
    }
    if (!table) {
        const int hoverArmor = armorSlotAt(width, height, cursorX, cursorY, true, bookOpen);
        if (hoverArmor >= 0) {
            const Rect r = armorSlotRect(layout, hoverArmor);
            addSlotHover(r.x, r.y, slotBox);
        }
    }
"""),
# 5) draw the worn pieces
("""    for (int row = 0; row < gridSize; ++row) {
        for (int column = 0; column < gridSize; ++column) {
            const int cell = row * gridSize + column;
            const Rect r = gridCellRect(layout, gridSize, row, column);
            const ItemStack& stack = craftingGrid[static_cast<std::size_t>(cell)];
            drawItem(r, stack);""",
"""    if (!table) {
        for (int armor = 0; armor < static_cast<int>(ArmorSlotCount); ++armor) {
            drawItem(armorSlotRect(layout, armor),
                     inventory.equippedArmor(static_cast<ArmorSlot>(armor)));
        }
    }
    for (int row = 0; row < gridSize; ++row) {
        for (int column = 0; column < gridSize; ++column) {
            const int cell = row * gridSize + column;
            const Rect r = gridCellRect(layout, gridSize, row, column);
            const ItemStack& stack = craftingGrid[static_cast<std::size_t>(cell)];
            drawItem(r, stack);"""),
]

# ---------------------------------------------------------------------- main.cpp
EDITS["main.cpp"] = [
("""                if (bookControl) {
                    // handled above
                } else if (recipeIndex >= 0) {""",
"""                const int armorSlot = inventoryUI.armorSlotAt(
                    framebufferWidth, framebufferHeight, cursorX, cursorY,
                    inventoryOpen && !craftingOpen, recipeBook.open);
                if (bookControl) {
                    // handled above
                } else if (recipeIndex >= 0) {"""),
("""                } else if (slot >= 0) {
                    const std::size_t index = static_cast<std::size_t>(slot);
                    const double clickTime = glfwGetTime();
                    if (shiftDown) {
                        inventory.quickMove(index);
                        lastSlotClickIndex = -1;
                    } else if""",
"""                } else if (armorSlot >= 0) {
                    const ArmorSlot worn = static_cast<ArmorSlot>(armorSlot);
                    if (shiftDown) inventory.quickUnequip(worn);
                    else inventory.equipCarried(worn, carried);
                    lastSlotClickIndex = -1;
                } else if (slot >= 0) {
                    const std::size_t index = static_cast<std::size_t>(slot);
                    const double clickTime = glfwGetTime();
                    if (inventory.slot(index).isArmor() && carried.empty()
                        && (shiftDown || rightClicked)) {
                        inventory.quickEquip(index);
                        lastSlotClickIndex = -1;
                    } else if (shiftDown) {
                        inventory.quickMove(index);
                        lastSlotClickIndex = -1;
                    } else if"""),
]

# ------------------------------------------------------------------ apply
texts = {}
for name, edits in EDITS.items():
    path = src / name
    if not path.is_file():
        sys.exit(f"ERROR: {path} not found (run from the project root or pass the src path)")
    text = path.read_text(encoding="utf-8")
    for old, new in edits:
        n = text.count(old)
        if n != 1:
            sys.exit(f"ERROR: in {name} an anchor matched {n} times (expected 1):\n{old[:140]}...\n"
                     "Nothing was changed. Send me this file again.")
        text = text.replace(old, new)
    texts[name] = text

for name, text in texts.items():
    path = src / name
    shutil.copy2(path, str(path) + ".before_armor_equip")
    path.write_text(text, encoding="utf-8")
    print("patched", path)
print("Done. Rebuild: cmake --build build")
