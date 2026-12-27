#!/usr/bin/env python3
"""REDSTONE_TEST_KIT2: the backslash test kit also gives what is needed to try the portals and the
grindstone: 20 obsidian, flint and steel, 2 grindstones, an enchanted diamond pickaxe
(Efficiency IV, Unbreaking III, Mending) and a bucket-less safe start. These are put first so the
full kit never pushes them out of the inventory. Edits src/main.cpp. --dry-run supported."""
import sys, shutil
from pathlib import Path
MARK = "REDSTONE_TEST_KIT2"
p = Path("src/main.cpp")
if not p.exists():
    print(f"{MARK}: nothing changed. src/main.cpp not found (run from the project root)."); sys.exit(1)
t = p.read_text(encoding="utf-8")
if MARK in t:
    print(f"{MARK}: already applied."); sys.exit(0)
a = "            (void)inventory.add(CraftItem::Bow, 1);\n            (void)inventory.add(CraftItem::Arrow, 64);\n"
if t.count(a) != 1:
    print(f"{MARK}: nothing changed. kit anchor found {t.count(a)} times (expected 1)."); sys.exit(1)
b = f'''            {{ // {MARK}: portal + grindstone test items (first, so the kit never pushes them out)
                (void)inventory.add(Block::Obsidian, 20);
                (void)inventory.addFlintAndSteel();
                (void)inventory.add(Block::Grindstone, 2);
                if (inventory.addTool(ToolType::DiamondPickaxe)) {{
                    for (std::size_t slot = Inventory::SlotCount; slot-- > 0;) {{
                        const ItemStack& s = inventory.slot(slot);
                        if (s.tool == ToolType::DiamondPickaxe && !stackHasEnchantmentsForKit(s)) {{
                            (void)inventory.setEnchantments(slot, 3, true);
                            (void)inventory.setEfficiencyLevel(slot, 4);
                            break;
                        }}
                    }}
                }}
            }}
'''
t = t.replace(a, b + a, 1)
# tiny helper before main()
h = "int main("
if t.count("\nint main(") != 1:
    print(f"{MARK}: nothing changed. 'int main(' found {t.count(chr(10)+'int main(')} times (expected 1)."); sys.exit(1)
helper = f'''// {MARK}
static bool stackHasEnchantmentsForKit(const ItemStack& s) {{
    if (s.unbreakingLevel != 0 || s.efficiencyLevel != 0 || s.mending)
        return true;
    for (std::uint8_t level : s.extraEnchantments)
        if (level != 0)
            return true;
    return false;
}}

'''
t = t.replace("\nint main(", "\n" + helper + "int main(", 1)
if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK."); sys.exit(0)
shutil.copy2(p, str(p) + ".before_test_kit2")
p.write_text(t, encoding="utf-8")
print(f"{MARK}: done. cbuild, then press backslash (\\) in game: you get obsidian, flint and steel, 2 grindstones, an enchanted pickaxe.")
