#!/usr/bin/env python3
"""
apply_enchant_only_kit.py

Adds an opt-in start mode to main.cpp:

    MINI_VOXEL_ENCHANT_ONLY=1 ./mini_voxel

empties the inventory (after every other test kit has run) and gives only what is needed
to try the enchanting table: 1 enchanting table, 15 bookshelves, 64 lapis lazuli, 1 book,
1 diamond pickaxe, 1 diamond sword, 1 diamond chestplate. Without the variable nothing changes.

Usage:  python apply_enchant_only_kit.py [path/to/src/main.cpp] [--dry-run]
Backup: main.cpp.bak_enchant_only. Safe to run twice.
"""
import shutil
import sys
from pathlib import Path

MARKER = "ENCHANT_ONLY_KIT"
ANCHOR = ("    player.syncCamera(camera);\n"
          "    std::cout << \"Biome preview: O Frozen Ocean, P Deep Frozen Ocean, \"\n")
BLOCK = r'''    // ENCHANT_ONLY_KIT: MINI_VOXEL_ENCHANT_ONLY=1 ./mini_voxel starts with an empty inventory
    // and only what is needed to try the enchanting table (the saved inventory of this world
    // is replaced when the game saves, so use a test world). Without the variable: no change.
    if (const char* enchantOnly = std::getenv("MINI_VOXEL_ENCHANT_ONLY");
        enchantOnly != nullptr && enchantOnly[0] != '\0' && enchantOnly[0] != '0') {
        for (std::size_t slot = 0; slot < Inventory::SlotCount; ++slot) {
            (void)inventory.setSlot(slot, ItemStack{});
        }
        (void)inventory.add(Block::EnchantingTable, 1);
        (void)inventory.add(Block::Bookshelf, 15);
        (void)inventory.add(CraftItem::LapisLazuli, 64);
        (void)inventory.add(CraftItem::Book, 1);
        inventory.addTool(ToolType::DiamondPickaxe);
        inventory.addTool(ToolType::DiamondSword);
        inventory.addArmor(ArmorType::DiamondChestplate);
    }
'''


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    path = Path(args[0]) if args else Path("src/main.cpp")
    if not path.is_file():
        raise SystemExit(f"[FAIL] not found: {path}")
    text = path.read_text(encoding="utf-8")
    if MARKER in text:
        print("[skip] already patched")
        return
    if text.count(ANCHOR) != 1:
        raise SystemExit(f"[FAIL] anchor found {text.count(ANCHOR)} times (expected 1)")
    patched = text.replace(ANCHOR, BLOCK + ANCHOR, 1)
    if dry:
        print("[dry-run] OK")
        return
    shutil.copyfile(path, str(path) + ".bak_enchant_only")
    path.write_text(patched, encoding="utf-8")
    print(f"[ok] patched {path}")
    print("Run with:  MINI_VOXEL_ENCHANT_ONLY=1 ./mini_voxel")


if __name__ == "__main__":
    main()
