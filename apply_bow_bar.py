#!/usr/bin/env python3
"""BOW_BAR: durability bar under the bow icon (hotbar, inventory, crafting) and the "Durability: n/384" tooltip.
Needs apply_bow_pickup_durability.py. Run from the project root: python3 apply_bow_bar.py [--dry-run], then cbuild.
Idempotent (marker BOW_BAR), backup InventoryUI.cpp.before_bow_bar. Nothing is written unless every edit applies."""
import shutil, sys
from pathlib import Path

MARK = "BOW_BAR"
dry = "--dry-run" in sys.argv
def die(m): sys.exit(f"{MARK}: {m} Nothing changed.")

c = [Path("src/InventoryUI.cpp")] if Path("src/InventoryUI.cpp").exists() else \
    [h for h in Path(".").rglob("InventoryUI.cpp") if h.parts[0] not in ("build", "build_asan")]
if len(c) != 1: die(f"InventoryUI.cpp: expected one file, found {len(c)} - run from the project root.")
p = c[0]; t = p.read_text(encoding="utf-8")
if MARK in t: die("already applied.")

def edit(old, new, expected=1):
    global t
    n = t.count(old)
    if n != expected: die(f"anchor found {n} times (expected {expected}): {old.strip()[:70]!r}")
    t = t.replace(old, new)

edit("    } else if (item.isCraftItem() && item.craftItem == CraftItem::FlintAndSteel) {\n        maximum = 64;\n",
     "    } else if (item.isCraftItem() && item.craftItem == CraftItem::FlintAndSteel) {\n        maximum = 64;\n"
     f"    }} else if (item.isCraftItem() && item.craftItem == CraftItem::Bow) {{   // {MARK}\n        maximum = 384;\n")
edit("    if (item == CraftItem::FlintAndSteel && durability > 0 && durability < 64) {\n"
     "        const float fraction = static_cast<float>(durability) / 64.0f;\n",
     f"    const int barMaximum = item == CraftItem::Bow ? 384 : 64;   // {MARK}\n"
     "    if ((item == CraftItem::FlintAndSteel || item == CraftItem::Bow)\n"
     "        && durability > 0 && durability < barMaximum) {\n"
     "        const float fraction = static_cast<float>(durability) / static_cast<float>(barMaximum);\n")
edit("            || hovered.craftItem == CraftItem::FlintAndSteel) {\n",
     f"            || hovered.craftItem == CraftItem::FlintAndSteel\n            || hovered.craftItem == CraftItem::Bow) {{   // {MARK}\n", 4)
print(f"{MARK}: ok" + (" (dry run)" if dry else ""))
if not dry:
    shutil.copy2(p, str(p) + ".before_bow_bar"); p.write_text(t, encoding="utf-8"); print("  patched", p)
