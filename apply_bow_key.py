#!/usr/bin/env python3
# BOW_KEY: press the backslash key (above Enter on a US keyboard) in the world to empty your
# inventory and get a bow (selected) and 64 arrows, to test the third-person bow.
# No environment variable needed, nothing changes at launch.
# (The saved inventory of the world is replaced when the game saves: use a test world.)
# Run from the project root:  python3 apply_bow_key.py
# Backup: main.cpp.bak_bow_key
import os
import shutil
import sys

SKIP_DIRS = {".git", "build", "assets", "decompiled", "node_modules", "__pycache__"}
DECL_OLD = "    bool cameraKeyWasDown = false;\n"
DECL_NEW = DECL_OLD + "    bool bowKitKeyWasDown = false; // BOW_KEY\n"
USE_OLD = "        cameraKeyWasDown = cameraKeyDown;\n"
USE_NEW = USE_OLD + '''        // BOW_KEY: backslash key = empty inventory + one bow (selected) + 64 arrows (test kit).
        const bool bowKitKeyDown = glfwGetKey(window, GLFW_KEY_BACKSLASH) == GLFW_PRESS;
        if (bowKitKeyDown && !bowKitKeyWasDown && !inventoryOpen && !craftingOpen &&
            !chestOpen && !furnaceOpen && !brewingStandOpen && !signEditorOpen &&
            !typingSearch) {
            for (std::size_t slot = 0; slot < Inventory::SlotCount; ++slot) {
                (void)inventory.setSlot(slot, ItemStack{});
            }
            carried = {};
            (void)inventory.add(CraftItem::Bow, 1);
            (void)inventory.add(CraftItem::Arrow, 64);
            (void)inventory.selectHotbar(0);
            std::cout << "Bow kit: inventory emptied, 1 bow and 64 arrows given\\n";
        }
        bowKitKeyWasDown = bowKitKeyDown;
'''

hits = []
for folder, dirs, files in os.walk("."):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
    if "main.cpp" in files:
        path = os.path.join(folder, "main.cpp")
        text = open(path, encoding="utf-8").read()
        if DECL_OLD in text and USE_OLD in text:
            hits.append(path)
if len(hits) != 1:
    print("ERROR: expected exactly one main.cpp with the F5 camera key code, found", hits)
    sys.exit(1)
path = hits[0]
text = open(path, encoding="utf-8").read()
if "bowKitKeyWasDown" in text:
    print("already patched:", path)
    sys.exit(0)
if text.count(DECL_OLD) != 1 or text.count(USE_OLD) != 1:
    print("ERROR: anchors not found exactly once, nothing changed.")
    sys.exit(1)
shutil.copy2(path, path + ".bak_bow_key")
text = text.replace(DECL_OLD, DECL_NEW).replace(USE_OLD, USE_NEW)
open(path, "w", encoding="utf-8", newline="\n").write(text)
print("patched", path)
print("In the world press \\ (backslash): inventory emptied, bow + 64 arrows. Then F5 (third person) and hold right mouse.")
