#!/usr/bin/env python3
"""BOW_PICKUP_DURABILITY: (1) arrows the player shot that stick in a block can be picked up again by walking
close to them (they stay 60 s instead of 3 s); (2) the bow has durability (384 uses, one lost per shot, it
breaks at 0, Unbreaking/Mending work like on Flint and Steel, it does not stack, saves/drops keep the value).
Needs apply_player_bow.py (and apply_bow_recipes.py) applied first.
Run from the project root:   python3 apply_bow_pickup_durability.py [--dry-run]   then cbuild.
Idempotent (marker BOW_PICKUP_DURABILITY), backups <file>.before_bow_pickup_durability.
Nothing is written unless every edit applies."""
import shutil, sys
from pathlib import Path

MARK = "BOW_PICKUP_DURABILITY"
dry = "--dry-run" in sys.argv


def die(msg):
    sys.exit(f"{MARK}: {msg} Nothing changed.")


def find(name, must):
    cands = [Path("src") / name] if (Path("src") / name).exists() else []
    if not cands:
        cands = [h for h in Path(".").rglob(name) if h.parts[0] not in ("build", "build_asan")
                 and ".before" not in h.name and must in h.read_text(encoding="utf-8", errors="ignore")]
    if len(cands) != 1:
        die(f"{name}: expected one file, found {len(cands)} - run from the project root.")
    return cands[0]


files = {
    "Inventory.hpp": find("Inventory.hpp", "damageFlintAndSteel"),
    "Inventory.cpp": find("Inventory.cpp", "damageFlintAndSteel"),
    "DroppedItems.cpp": find("DroppedItems.cpp", "collectDroppedItem"),
    "Crafting.cpp": find("Crafting.cpp", "makeOutput"),
    "Arrow.hpp": find("Arrow.hpp", "PLAYER_BOW"),
    "Arrow.cpp": find("Arrow.cpp", "PLAYER_BOW"),
    "main.cpp": find("main.cpp", "PLAYER_BOW"),
}
text = {k: p.read_text(encoding="utf-8") for k, p in files.items()}
if any(MARK in t for t in text.values()):
    die("already applied.")


def edit(key, old, new, label):
    n = text[key].count(old)
    if n != 1:
        die(f"{key} ({label}): anchor found {n} times (expected 1): {old.strip()[:70]!r}")
    text[key] = text[key].replace(old, new)


T = f"// {MARK}"
# ---------------- Inventory.hpp
edit("Inventory.hpp", "    bool damageFlintAndSteel(std::size_t index);\n",
     "    bool damageFlintAndSteel(std::size_t index);\n"
     f"    bool addBow(int durability = 384);   {T}\n"
     f"    bool damageBow(std::size_t index);   {T}\n", "decl")

# ---------------- Inventory.cpp
edit("Inventory.cpp",
     "            && stack.count == 1 && stack.durability >= 0 && stack.durability <= 64;\n",
     "            && stack.count == 1 && stack.durability >= 0 && stack.durability <= 64;\n"
     f"        {T}: a bow is valid with 0..384 (a lone bow) or with 0 (an old stack)\n"
     "        const bool durableBow = stack.craftItem == CraftItem::Bow\n"
     "            && ((stack.count == 1 && stack.durability >= 0 && stack.durability <= 384)\n"
     "                || stack.durability == 0);\n", "valid1")
edit("Inventory.cpp",
     "                ? durableFlintAndSteel : stack.durability == 0)\n",
     "                ? durableFlintAndSteel\n"
     "                : (stack.craftItem == CraftItem::Bow ? durableBow : stack.durability == 0))\n", "valid2")
edit("Inventory.cpp",
     "        stack.durability = 64;\n    }\n    slots[index] = stack;\n",
     "        stack.durability = 64;\n    }\n"
     f"    if (stack.isCraftItem() && stack.craftItem == CraftItem::Bow   {T}\n"
     "        && stack.count == 1 && stack.durability == 0) {\n"
     "        stack.durability = 384;\n    }\n    slots[index] = stack;\n", "setSlot")
edit("Inventory.cpp",
     "    if (type == CraftItem::FlintAndSteel) {\n        int remaining = count;\n",
     f"    if (type == CraftItem::Bow) {{   {T}: every bow is its own stack with durability\n"
     "        int remainingBows = count;\n"
     "        while (remainingBows > 0 && addBow()) {\n            --remainingBows;\n        }\n"
     "        return remainingBows;\n    }\n"
     "    if (type == CraftItem::FlintAndSteel) {\n        int remaining = count;\n", "add")
edit("Inventory.cpp", "bool Inventory::addArmor(ArmorType armor) {\n",
     f"bool Inventory::addBow(int durability) {{   {T}\n"
     "    if (durability <= 0 || durability > 384) return false;\n"
     "    for (ItemStack& stack : slots) {\n        if (!stack.empty()) continue;\n"
     "        stack = {Block::Air, 1, ToolType::None, durability, CraftItem::Bow};\n        return true;\n    }\n"
     "    return false;\n}\n\n"
     f"bool Inventory::damageBow(std::size_t index) {{   {T}\n"
     "    if (index >= SlotCount || !slots[index].isCraftItem()\n"
     "        || slots[index].craftItem != CraftItem::Bow || slots[index].count < 1) {\n        return false;\n    }\n"
     "    if (slots[index].count > 1) return true;   // an old stack of bows: no wear\n"
     "    if (slots[index].durability <= 0) slots[index].durability = 384;   // an old bow: full\n"
     "    if (losesDurability(slots[index].unbreakingLevel)\n"
     "        && --slots[index].durability == 0) {\n        slots[index] = {};\n    }\n    return true;\n}\n\n"
     "bool Inventory::addArmor(ArmorType armor) {\n", "funcs")
edit("Inventory.cpp", "            repair(stack, 64);\n",
     "            repair(stack, 64);\n"
     f"        }} else if (stack.isCraftItem() && stack.craftItem == CraftItem::Bow) {{   {T}\n"
     "            repair(stack, 384);\n", "mending")
edit("Inventory.cpp", "        && b.craftItem != CraftItem::FlintAndSteel\n",
     "        && b.craftItem != CraftItem::FlintAndSteel\n"
     f"        && a.craftItem != CraftItem::Bow && b.craftItem != CraftItem::Bow   {T}\n", "merge")
edit("Inventory.cpp",
     "    if (stack.isCraftItem() && stack.craftItem == CraftItem::FlintAndSteel) {\n"
     "        if (!inventory.addFlintAndSteel(stack.durability)) return false;\n",
     f"    if (stack.isCraftItem() && stack.craftItem == CraftItem::Bow\n"
     f"        && stack.count == 1 && stack.durability > 0) {{   {T}\n"
     "        if (!inventory.addBow(stack.durability)) return false;\n        stack = {};\n        return true;\n    }\n"
     "    if (stack.isCraftItem() && stack.craftItem == CraftItem::FlintAndSteel) {\n"
     "        if (!inventory.addFlintAndSteel(stack.durability)) return false;\n", "insert")

# ---------------- DroppedItems.cpp
edit("DroppedItems.cpp", "    const bool validOrdinaryItem = (validBlock || validCraftItem)\n",
     f"    {T}: a dropped bow keeps its durability\n"
     "    const bool validBow = item.type == Block::Air && item.craftItem == CraftItem::Bow\n"
     "        && item.tool == ToolType::None && item.armor == ArmorType::None\n"
     "        && item.count == 1 && item.durability > 0 && item.durability <= 384\n"
     "        && item.unbreakingLevel <= 3 && item.efficiencyLevel == 0;\n"
     "    const bool validOrdinaryItem = (validBlock || validCraftItem)\n", "dvalid1")
edit("DroppedItems.cpp", "    return (validOrdinaryItem || validTool || validArmor) && item.count > 0\n",
     "    return (validOrdinaryItem || validTool || validArmor || validBow) && item.count > 0\n", "dvalid2")
edit("DroppedItems.cpp",
     "    if (item.tool != ToolType::None || item.armor != ArmorType::None) {\n        const ItemStack equipment{",
     f"    if (item.tool != ToolType::None || item.armor != ArmorType::None\n"
     f"        || (item.craftItem == CraftItem::Bow && item.durability > 0)) {{   {T}\n        const ItemStack equipment{{",
     "collect")

# ---------------- Crafting.cpp
edit("Crafting.cpp", "            item == CraftItem::FlintAndSteel ? 64 : 0, item};",
     f"            item == CraftItem::FlintAndSteel ? 64 : (item == CraftItem::Bow ? 384 : 0), item}};   {T}", "output")

# ---------------- Arrow
edit("Arrow.hpp", "    void impact();   // the arrow reached a mob: it disappears\n",
     "    void impact();   // the arrow reached a mob: it disappears\n"
     f"    {T}: a player's arrow stuck in a block can be picked up again\n"
     "    bool pickable() const { return playerShot && stuck && !dead && age - endAge > 0.3f; }\n"
     "    void collect() { dead = true; }\n", "arrow.hpp")
edit("Arrow.cpp", "        if (age - endAge > ArrowPhysics::StuckSeconds) dead = true;\n",
     f"        if (age - endAge > (playerShot ? 60.0f : ArrowPhysics::StuckSeconds)) dead = true;   {T}\n", "arrow.cpp")

# ---------------- main.cpp
edit("main.cpp", "                        soundManager.playGlobalSound(MobSound::BowShoot);\n",
     "                        soundManager.playGlobalSound(MobSound::BowShoot);\n"
     f"                        inventory.damageBow(bowSlot);   {T}: one use per shot\n", "shoot")
edit("main.cpp", "        // PLAYER_BOW: arrows shot by the player hurt the first mob they pass through.\n",
     f"        // {MARK}: walk close to an arrow stuck in a block to pick it up again.\n"
     "        if (!inventoryOpen && !craftingOpen) {\n"
     "            for (const auto& stuckEntity : entityManager.entities()) {\n"
     "                if (stuckEntity->mobType() != MobType::Arrow) continue;\n"
     "                Arrow* stuckArrow = static_cast<Arrow*>(stuckEntity.get());\n"
     "                if (!stuckArrow->pickable()) continue;\n"
     "                const float adx = stuckArrow->position.x - camera.position.x;\n"
     "                const float adz = stuckArrow->position.z - camera.position.z;\n"
     "                const float ady = stuckArrow->position.y - (camera.position.y - 0.8f);\n"
     "                if (adx * adx + adz * adz + ady * ady > 2.0f * 2.0f) continue;\n"
     "                if (inventory.add(CraftItem::Arrow, 1) == 0) {\n"
     "                    stuckArrow->collect();\n"
     "                    soundManager.playGlobalSound(MobSound::ItemPickup);\n"
     "                }\n"
     "            }\n"
     "        }\n"
     "        // PLAYER_BOW: arrows shot by the player hurt the first mob they pass through.\n", "pickup")

print(f"{MARK}: all {len(files)} files ok" + (" (dry run, nothing written)" if dry else ""))
if not dry:
    for key, p in files.items():
        shutil.copy2(p, str(p) + ".before_bow_pickup_durability")
        p.write_text(text[key], encoding="utf-8")
        print("  patched", p)
