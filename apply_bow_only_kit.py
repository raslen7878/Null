#!/usr/bin/env python3
# BOW_ONLY_KIT: MINI_VOXEL_BOW_ONLY=1 ./build/mini_voxel starts with an EMPTY inventory and only
# a bow (hotbar slot 1, selected) and 64 arrows, to test the third-person bow animation.
# Same pattern as MINI_VOXEL_ENCHANT_ONLY / MINI_VOXEL_CRAFTER_ONLY: without the variable nothing
# changes. The saved inventory of the world is replaced when the game saves, so use a test world.
# Run from the project root:  python3 apply_bow_only_kit.py
# Backup: main.cpp.bak_bow_only
import os
import shutil
import sys

SKIP_DIRS = {".git", "build", "assets", "decompiled", "node_modules", "__pycache__"}
ANCHOR = '    player.syncCamera(camera);\n    std::cout << "Biome preview: O Frozen Ocean'
BLOCK = '''    // BOW_ONLY_KIT: MINI_VOXEL_BOW_ONLY=1 ./mini_voxel starts with an empty inventory, one bow
    // (selected) and 64 arrows, to try the bow. Without the variable: no change.
    if (const char* bowOnly = std::getenv("MINI_VOXEL_BOW_ONLY");
        bowOnly != nullptr && bowOnly[0] != '\\0' && bowOnly[0] != '0') {
        for (std::size_t slot = 0; slot < Inventory::SlotCount; ++slot) {
            (void)inventory.setSlot(slot, ItemStack{});
        }
        carried = {};
        (void)inventory.add(CraftItem::Bow, 1);
        (void)inventory.add(CraftItem::Arrow, 64);
        (void)inventory.selectHotbar(0);
    }
'''

hits = []
for folder, dirs, files in os.walk("."):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
    if "main.cpp" in files:
        path = os.path.join(folder, "main.cpp")
        if ANCHOR in open(path, encoding="utf-8").read():
            hits.append(path)
if len(hits) != 1:
    print("ERROR: expected exactly one main.cpp with the Biome preview line, found", hits)
    sys.exit(1)
path = hits[0]
text = open(path, encoding="utf-8").read()
if "MINI_VOXEL_BOW_ONLY" in text:
    print("already patched:", path)
    sys.exit(0)
if text.count(ANCHOR) != 1:
    print("ERROR: anchor not found exactly once, nothing changed.")
    sys.exit(1)
shutil.copy2(path, path + ".bak_bow_only")
open(path, "w", encoding="utf-8", newline="\n").write(text.replace(ANCHOR, BLOCK + ANCHOR))
print("patched", path)
print("Run with:  MINI_VOXEL_BOW_ONLY=1 ./build/mini_voxel   (use a test world)")
