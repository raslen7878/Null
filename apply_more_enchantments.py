#!/usr/bin/env python3
"""
apply_more_enchantments.py

Adds Sharpness, Knockback and Power to the enchanting table AND makes them work:
  * Sharpness: +0.5 * level + 0.5 melee damage (added after the critical multiplier, as in
    the game).  Knockback: +5 horizontal speed per level (the game's 0.5 strength in this
    game's units, where a normal hit is about 4).  Both read the item in the player's hand.
  * Power: bow damage x (1 + 0.25 * (level + 1))   (Power I = +50%, Power V = +150%).
  * Bows can be put in the enchanting table (they get Power and Unbreaking).
  * The button clue names the new enchantments.

Needs the new EnchantingTable.hpp / EnchantingTable.cpp from the same folder as this script
(they hold the table rules: who can get what, weights and costs). Copied into src/.

Not done (they need files that were not uploaded, so they would be offered without effect):
Protection (SurvivalStats), Fire Aspect (entity burning), Silk Touch (block drops).

Usage: python apply_more_enchantments.py [path/to/src] [--dry-run]
Backups: *.bak_more_enchant. Safe to run twice.
"""
import shutil
import sys
from pathlib import Path

MARKER = "ENCHANT_EFFECTS"
NEW_FILES = ["EnchantingTable.hpp", "EnchantingTable.cpp"]


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"[FAIL] {label}: expected 1 match, found {count}")
    return text.replace(old, new, 1)


def patch_main(text):
    if MARKER in text:
        return text
    # bows can be placed in the enchanting slot
    text = replace_once(
        text,
        "                            return stack.isTool() || stack.isArmor()\n"
        "                                || (stack.isCraftItem() && stack.craftItem == CraftItem::Book);\n",
        "                            return stack.isTool() || stack.isArmor()\n"
        "                                || (stack.isCraftItem() && (stack.craftItem == CraftItem::Book\n"
        "                                    || stack.craftItem == CraftItem::Bow));   // ENCHANT_EFFECTS\n",
        "enchanting slot accepts bows")
    # melee: Sharpness + Knockback
    text = replace_once(
        text,
        "const float damage = std::max(0.0f, toolAttackDamage(heldTool, meleeTarget->mobType())\n"
        "    - statusEffects.weaknessPenalty())   // FERMENTED_SPIDER_EYE: Weakness\n"
        "    * (criticalHit ? 1.5f : 1.0f);   // CRIT_DAMAGE: vanilla critical = 1.5x\n"
        "const float knockbackPower = toolKnockback(heldTool);\n",
        "// ENCHANT_EFFECTS: Sharpness adds 0.5 * level + 0.5 damage after the critical multiplier;\n"
        "// Knockback adds 5 horizontal speed per level (0.5 strength in the game; a normal hit is about 4 here).\n"
        "const ItemStack& enchantedWeapon = inventory.selectedStack();\n"
        "const int sharpnessLevel = enchantedWeapon.isTool()\n"
        "    ? enchantedWeapon.extraEnchantments[enchantmentIndex(EnchantmentId::Sharpness)] : 0;\n"
        "const int knockbackLevel = enchantedWeapon.isTool()\n"
        "    ? enchantedWeapon.extraEnchantments[enchantmentIndex(EnchantmentId::Knockback)] : 0;\n"
        "const float damage = std::max(0.0f, toolAttackDamage(heldTool, meleeTarget->mobType())\n"
        "    - statusEffects.weaknessPenalty())   // FERMENTED_SPIDER_EYE: Weakness\n"
        "    * (criticalHit ? 1.5f : 1.0f)   // CRIT_DAMAGE: vanilla critical = 1.5x\n"
        "    + (sharpnessLevel > 0 ? 0.5f * static_cast<float>(sharpnessLevel) + 0.5f : 0.0f);\n"
        "const float knockbackPower = toolKnockback(heldTool)\n"
        "    + 5.0f * static_cast<float>(knockbackLevel);\n",
        "melee damage")
    # bow: Power
    return replace_once(
        text,
        "                        const float shotDamage = power >= 1.0f ? 9.0f : std::ceil(6.0f * power);\n",
        "                        // ENCHANT_EFFECTS: Power I = +50% damage ... Power V = +150%\n"
        "                        const int powerLevel =\n"
        "                            bowHeld.extraEnchantments[enchantmentIndex(EnchantmentId::Power)];\n"
        "                        const float baseShotDamage = power >= 1.0f ? 9.0f : std::ceil(6.0f * power);\n"
        "                        const float shotDamage = powerLevel > 0\n"
        "                            ? baseShotDamage * (1.0f + 0.25f * static_cast<float>(powerLevel + 1))\n"
        "                            : baseShotDamage;\n",
        "bow damage")


def patch_ui(text):
    if "EnchantingChoice::Sharpness" in text:
        return text
    return replace_once(
        text,
        '        case EnchantingChoice::Fortune: return "Fortune";\n'
        "        }\n"
        '        return "Enchantment";\n',
        '        case EnchantingChoice::Fortune: return "Fortune";\n'
        '        case EnchantingChoice::Sharpness: return "Sharpness";\n'
        '        case EnchantingChoice::Knockback: return "Knockback";\n'
        '        case EnchantingChoice::Power: return "Power";\n'
        "        }\n"
        '        return "Enchantment";\n',
        "offerName")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    src = Path(args[0]) if args else Path("src")
    here = Path(__file__).resolve().parent
    for name in NEW_FILES:
        if not (here / name).is_file():
            raise SystemExit(f"[FAIL] {name} must be next to this script")
    jobs = [("main.cpp", patch_main), ("InventoryUI.cpp", patch_ui)]
    results = {}
    for name, fn in jobs:
        path = src / name
        if not path.is_file():
            raise SystemExit(f"[FAIL] not found: {path}")
        original = path.read_text(encoding="utf-8")
        patched = fn(original)
        if patched == original:
            print(f"[skip] {name}: already patched")
        else:
            results[path] = (original, patched)
    for path, (original, patched) in results.items():
        if dry:
            print(f"[dry-run] {path.name}: OK")
            continue
        shutil.copyfile(path, str(path) + ".bak_more_enchant")
        path.write_text(patched, encoding="utf-8")
        print(f"[ok] patched {path}")
    for name in NEW_FILES:
        target = src / name
        if dry:
            print(f"[dry-run] would copy {name}")
            continue
        if target.exists() and target.read_bytes() == (here / name).read_bytes():
            print(f"[skip] {name}: unchanged")
            continue
        if target.exists():
            shutil.copyfile(target, str(target) + ".bak_more_enchant")
        shutil.copyfile(here / name, target)
        print(f"[ok] copied {name} -> {target}")
    if not dry:
        print("Done. Rebuild. Try: a sword at the table (Sharpness/Knockback), a bow (Power).")


if __name__ == "__main__":
    main()
