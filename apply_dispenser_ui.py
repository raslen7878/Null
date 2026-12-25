#!/usr/bin/env python3
"""REDSTONE_DISPENSER_UI: right-click a dispenser / dropper opens a 3x3 storage screen (9 slots), breaking it hands the
contents to the player. It reuses the hopper screen (HOPPER_UI): the same ChestManager storage, drawing, drag and
shift-click code, with a "grid" mode (3x3 slots in the middle of the panel, title "Dispenser" / "Dropper").
 * Chest.hpp/.cpp: DispenserSlotCount = 9, dispenserQuickMoveIn.
 * InventoryUI.hpp/.cpp: setDispenserMode(on, dropper), dispenserScreen(); hopperSlotRect/hopperSlotAt/drawHopper
   know the grid mode.
 * main.cpp: right-click opens it, shift-click uses 9 slots, closing resets the mode, breaking releases the contents.
Needs apply_dispenser_block.py. Run from the project root. --dry-run supported.
Idempotent (marker REDSTONE_DISPENSER_UI). Backups: *.before_dispenser_ui"""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_DISPENSER_UI"
DRY = "--dry-run" in sys.argv


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


def locate(name, folder="src"):
    hits = [h for h in Path.cwd().rglob(name)
            if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts
            and ".before" not in h.name and "nether" not in h.parts and h.parent.name.lower() == folder]
    if len(hits) != 1:
        die(f"{name}: {len(hits)} candidates (expected 1) - run from the project root.")
    return hits[0]


def rep(t, old, new, label):
    n = t.count(old)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {old.strip()[:80]!r}")
    return t.replace(old, new, 1)


def t_chest_hpp(t):
    t = rep(t, "constexpr std::size_t HopperSlotCount = 5;\n",
            "constexpr std::size_t HopperSlotCount = 5;\n"
            f"constexpr std::size_t DispenserSlotCount = 9;   // {MARK}: a dispenser / dropper uses the first 9 slots\n",
            "slot count")
    return rep(t, "bool hopperQuickMoveIn(ChestState& chest, Inventory& inventory, std::size_t slotIndex);\n",
               "bool hopperQuickMoveIn(ChestState& chest, Inventory& inventory, std::size_t slotIndex);\n"
               f"bool dispenserQuickMoveIn(ChestState& chest, Inventory& inventory, std::size_t slotIndex);   // {MARK}\n",
               "quick move declaration")


def t_chest_cpp(t):
    old = ("bool hopperQuickMoveIn(ChestState& chest, Inventory& inventory, std::size_t slotIndex) {\n"
           "    return quickMoveIntoSlots(chest, inventory, slotIndex, HopperSlotCount);\n}\n")
    return rep(t, old, old + f"\n// {MARK}\nbool dispenserQuickMoveIn(ChestState& chest, Inventory& inventory, std::size_t slotIndex) {{\n"
               "    return quickMoveIntoSlots(chest, inventory, slotIndex, DispenserSlotCount);\n}\n", "quick move")


def t_ui_hpp(t):
    t = rep(t, "    void setHopperMode(bool value) { hopperMode = value; }\n",
            "    void setHopperMode(bool value) { hopperMode = value; }\n"
            f"    // {MARK}: the hopper screen as a 3x3 dispenser / dropper screen\n"
            "    void setDispenserMode(bool on, bool dropper = false) { dispenserMode = on; dropperMode = dropper; }\n"
            "    bool dispenserScreen() const { return dispenserMode; }\n", "setHopperMode")
    return rep(t, "    bool hopperMode{false};   // HOPPER_UI\n",
               "    bool hopperMode{false};   // HOPPER_UI\n"
               f"    bool dispenserMode{{false}};   // {MARK}\n    bool dropperMode{{false}};\n", "hopperMode member")


RECT_OLD = ("static Rect hopperSlotRect(const Layout& layout, int index) {\n"
            "    const float s = layout.s;\n"
            "    return Rect{layout.panel.x + (43.0f + 18.0f * static_cast<float>(index)) * s,\n"
            "                layout.panel.y + 52.0f * s, 18.0f * s, 18.0f * s};\n}\n")
RECT_NEW = (f"// {MARK}: grid = true gives the 3x3 slots of a dispenser / dropper (panel is the whole 166 high one).\n"
            "static Rect hopperSlotRect(const Layout& layout, int index, bool grid = false) {\n"
            "    const float s = layout.s;\n"
            "    if (grid) {\n"
            "        return Rect{layout.panel.x + (61.0f + 18.0f * static_cast<float>(index % 3)) * s,\n"
            "                    layout.panel.y + (16.0f + 18.0f * static_cast<float>(index / 3)) * s, 18.0f * s, 18.0f * s};\n"
            "    }\n"
            "    return Rect{layout.panel.x + (43.0f + 18.0f * static_cast<float>(index)) * s,\n"
            "                layout.panel.y + 52.0f * s, 18.0f * s, 18.0f * s};\n}\n")
COUNT = "(dispenserMode ? static_cast<int>(DispenserSlotCount) : static_cast<int>(HopperSlotCount))"


def t_ui_cpp(t):
    t = rep(t, RECT_OLD, RECT_NEW, "hopperSlotRect")
    t, n = re.subn(r"hopperSlotRect\(layout, (\w+)\)", r"hopperSlotRect(layout, \1, dispenserMode)", t)
    if n < 3:
        raise ValueError(f"hopperSlotRect calls: found {n} (expected at least 3)")
    n = t.count("static_cast<int>(HopperSlotCount)")
    if n != 2:
        raise ValueError(f"static_cast<int>(HopperSlotCount) found {n} times (expected 2)")
    t = t.replace("static_cast<int>(HopperSlotCount)", COUNT)
    t = rep(t, "    addPanel(layout.panel.x, layout.panel.y + 33.0f * s, layout.panel.width, 133.0f * s, s);\n    for (int index = 0; index < hopperSlots;",
            "    if (dispenserMode) addPanel(layout.panel.x, layout.panel.y, layout.panel.width, 166.0f * s, s);   // " + MARK + "\n"
            "    else addPanel(layout.panel.x, layout.panel.y + 33.0f * s, layout.panel.width, 133.0f * s, s);\n"
            "    for (int index = 0; index < hopperSlots;", "panel")
    return rep(t, 'addText(layout.panel.x + 8.0f * s, layout.panel.y + 39.0f * s, "Hopper", s,',
               'addText(layout.panel.x + 8.0f * s, layout.panel.y + (dispenserMode ? 6.0f : 39.0f) * s,\n'
               '            dispenserMode ? (dropperMode ? "Dropper" : "Dispenser") : "Hopper", s,', "title")


OPEN = f'''            }} else if (redstone::isDispenser(target.blockType)) {{   // {MARK}
                chestX = target.block.x;
                chestY = target.block.y;
                chestZ = target.block.z;
                chests.open(chestX, chestY, chestZ);
                barrelBlockOpened = false;
                hopperScreenOpen = true;
                inventoryUI.setHopperMode(true);
                inventoryUI.setDispenserMode(true, redstone::dispenserIsDropper(target.blockType));
                chestOpen = true;
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
'''


def t_main(t):
    t = rep(t, "            } else if (redstone::isHopper(target.blockType)) {   // HOPPER_UI\n",
            OPEN + "            } else if (redstone::isHopper(target.blockType)) {   // HOPPER_UI\n", "open")
    t = rep(t, "if (hopperScreenOpen) hopperQuickMoveIn(chest, inventory, index);   // HOPPER_UI",
            "if (hopperScreenOpen) {   // HOPPER_UI\n"
            f"                            if (inventoryUI.dispenserScreen()) dispenserQuickMoveIn(chest, inventory, index);   // {MARK}\n"
            "                            else hopperQuickMoveIn(chest, inventory, index);\n"
            "                        }", "quick move")
    t = rep(t, "        inventoryUI.setHopperMode(false);\n",
            f"        inventoryUI.setHopperMode(false);\n        inventoryUI.setDispenserMode(false);   // {MARK}\n", "close")
    return rep(t, "                    || redstone::isHopper(target.blockType);   // HOPPER_BLOCK\n",
               "                    || redstone::isHopper(target.blockType)   // HOPPER_BLOCK\n"
               f"                    || redstone::isDispenser(target.blockType);   // {MARK}: contents go to the player\n",
               "release")


def main():
    plan = [(locate("Chest.hpp"), t_chest_hpp), (locate("Chest.cpp"), t_chest_cpp),
            (locate("InventoryUI.hpp"), t_ui_hpp), (locate("InventoryUI.cpp"), t_ui_cpp),
            (locate("main.cpp"), t_main)]
    new, done = {}, 0
    for path, fn in plan:
        text = path.read_text(encoding="utf-8")
        if MARK in text:
            done += 1
            continue
        if path.name == "main.cpp" and "REDSTONE_DISPENSER" not in text:
            die("apply_dispenser_block.py has not been applied (main.cpp).")
        try:
            new[path] = fn(text)
        except ValueError as e:
            die(f"{path.name}: {e}")
    if done == len(plan):
        print(f"{MARK}: already applied, nothing to do.")
        return
    if done:
        die("Partly applied already - restore the *.before_dispenser_ui files first.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_dispenser_ui")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Now run cbuild.")


main()
