#!/usr/bin/env python3
"""REDSTONE_TRIDENT_ENCHANTS: Loyalty (I-III) and Impaling (I-V) on the trident.
 * enchanting table + anvil + tooltips know the two enchantments; only a trident can get them
 * Loyalty: a trident stuck in the ground flies back into the inventory after 0.7 - 1.7 s
 * Impaling: +2.5 damage per level on Drowned and on any mob standing in water
 * the thrown trident keeps its enchantments (back to the inventory with them)
 * trident stacks to 1 (like the vanilla game) so enchanted ones never merge
Also repairs two things that were already wrong with 11 enchantments:
 * InventoryUI's name table had only 7 names (out-of-range read for Feather Falling, Flame, ...)
 * dropped-item saves wrote EnchantmentCount bytes but expected 7 (file could not be loaded)
Files: Enchantments.hpp EnchantingTable.hpp EnchantingTable.cpp Anvil.cpp InventoryUI.cpp
       Inventory.hpp Inventory.cpp DroppedItems.cpp Arrow.hpp main.cpp   (all under src/)
Needs the trident scripts + apply_fix_enchant_ids.py applied first. Run from the project root.
--dry-run supported. All-or-nothing: if one anchor is missing nothing is written."""
import pathlib, re, sys

MARK = "REDSTONE_TRIDENT_ENCHANTS"
DRY = "--dry-run" in sys.argv
NAMES = ["Enchantments.hpp", "EnchantingTable.hpp", "EnchantingTable.cpp", "Anvil.cpp", "InventoryUI.cpp",
         "Inventory.hpp", "Inventory.cpp", "DroppedItems.cpp", "Arrow.hpp", "main.cpp"]

def find(name):
    found = [p for p in pathlib.Path("src").rglob(name) if p.is_file()]
    if len(found) != 1:
        print(f"{MARK}: nothing changed. {name} found {len(found)} times under src/ (expected 1)."); sys.exit(1)
    return found[0]

paths = {n: find(n) for n in NAMES}
old = {n: p.read_text(encoding="utf-8") for n, p in paths.items()}
have = [MARK in old[n] for n in NAMES]
if all(have):
    print(f"{MARK}: already applied, nothing to do."); sys.exit(0)
if any(have):
    print(f"{MARK}: nothing changed. applied in only some files ({[n for n, h in zip(NAMES, have) if h]}); "
          "restore the .before_tridentenchants backups first."); sys.exit(1)
new = dict(old)

def sub(name, pattern, repl, what, flags=re.M, count=1):
    found = list(re.finditer(pattern, new[name], flags))
    if len(found) != count:
        print(f"{MARK}: nothing changed. anchor '{what}' found {len(found)} times in {name} (expected {count})."); sys.exit(1)
    m = found[0]
    new[name] = new[name][:m.start()] + (repl(m) if callable(repl) else repl) + new[name][m.end():]

C = f"/* {MARK} */"

# ---------------------------------------------------------------- Enchantments.hpp
sub("Enchantments.hpp", r"(\bPunch,[^\n]*\n)([ \t]*)(Count\b)",
    lambda m: m.group(1) + f"{m.group(2)}Loyalty,   // {MARK}\n{m.group(2)}Impaling,   // {MARK}\n{m.group(2)}{m.group(3)}", "enum Punch/Count")
def levels(m):
    nums = [n.strip() for n in m.group(2).split(",") if n.strip()]
    if len(nums) != 11:
        print(f"{MARK}: nothing changed. EnchantmentMaximumLevels has {len(nums)} values (expected 11)."); sys.exit(1)
    return m.group(1) + m.group(2).rstrip() + f", 3, 5{m.group(3)} {C}"
sub("Enchantments.hpp", r"(EnchantmentMaximumLevels\{\{)([^}]*)(\}\};)", levels, "maximum levels")

# ---------------------------------------------------------------- EnchantingTable.hpp
sub("EnchantingTable.hpp", r"\bInfinity,\s*Punch\b(?!,)", f"Infinity, Punch, Loyalty, Impaling {C}", "choice enum")

# ---------------------------------------------------------------- EnchantingTable.cpp
T = "EnchantingTable.cpp"
sub(T, r"(\{EnchantingChoice::Punch,[^}]*\})(\s*\n\};)",
    lambda m: m.group(1) + f",\n    // {MARK} Loyalty: weight 5, cost 12 + 7 per level (to 50).  Impaling: weight 2, cost 1 + 8 per level (+20).\n"
              "    {EnchantingChoice::Loyalty, 3, 5, 12, 7, 50, 0},\n    {EnchantingChoice::Impaling, 5, 2, 1, 8, 21, 8}" + m.group(2),
    "Definitions Punch")
sub(T, r"(bool isBow\(const ItemStack& item\) \{[^}]*\}\n)",
    lambda m: m.group(1) + f"\nbool isTrident(const ItemStack& item) {{   // {MARK}\n    return item.isCraftItem() && item.craftItem == CraftItem::Trident;\n}}\n", "isBow")
sub(T, r"if \(isBook\(item\) \|\| isBow\(item\)\) return 1;", f"if (isBook(item) || isBow(item) || isTrident(item)) return 1; {C}", "enchantability")
sub(T, r"(case EnchantingChoice::Punch:\s*\n\s*return isBow\(item\);)",
    lambda m: m.group(1) + f"\n    case EnchantingChoice::Loyalty:   // {MARK}\n    case EnchantingChoice::Impaling:\n        return isTrident(item);", "supports")
sub(T, r"(case EnchantingChoice::Punch:\s*\n\s*return item\.extraEnchantments\[enchantmentIndex\(EnchantmentId::Punch\)\];)",
    lambda m: m.group(1) + f"\n    case EnchantingChoice::Loyalty:   // {MARK}\n        return item.extraEnchantments[enchantmentIndex(EnchantmentId::Loyalty)];\n"
              "    case EnchantingChoice::Impaling:\n        return item.extraEnchantments[enchantmentIndex(EnchantmentId::Impaling)];", "currentLevel")
sub(T, r"(item\.extraEnchantments\[enchantmentIndex\(EnchantmentId::Punch\)\] = level;\s*\n\s*break;)",
    lambda m: m.group(1) + f"\n    case EnchantingChoice::Loyalty:   // {MARK}\n        item.extraEnchantments[enchantmentIndex(EnchantmentId::Loyalty)] = level;\n        break;\n"
              "    case EnchantingChoice::Impaling:\n        item.extraEnchantments[enchantmentIndex(EnchantmentId::Impaling)] = level;\n        break;", "setEnchantmentLevel")
sub(T, r"&& !isBook\(item\) && !isBow\(item\)\)\) return offers;", f"&& !isBook(item) && !isBow(item) && !isTrident(item))) return offers; {C}", "offers guard")
sub(T, r"([ \t]*)if \(pendingCount == 0\) return false;\n",
    lambda m: m.group(0) + f"{m.group(1)}if (isTrident(item) && item.count != 1) return false;   // {MARK}: one trident per stack\n", "pendingCount")
sub(T, r"(EnchantingChoice::Infinity,\s*EnchantingChoice::Punch,)",
    lambda m: m.group(1) + f" EnchantingChoice::Loyalty, EnchantingChoice::Impaling, {C}", "anvil order")

# ---------------------------------------------------------------- Anvil.cpp
sub("Anvil.cpp", r"(Multiplier\{\{)((?:\s*\d+\s*,){10}\s*\d+)((?:\s*,\s*\d+){3})\}\}",
    lambda m: f"{m.group(1)}{m.group(2)}, 2, 4{m.group(3)}}}}}" + f" /* {MARK}: Loyalty 2, Impaling 4 */", "anvil multipliers")

# ---------------------------------------------------------------- InventoryUI.cpp
U = "InventoryUI.cpp"
sub(U, r'("Fortune", "Silk Touch", "Sharpness", "Protection", "Power", "Fire Aspect", "Knockback")\};',
    lambda m: m.group(1) + f',\n        "Feather Falling", "Flame", "Infinity", "Punch", "Loyalty", "Impaling"}}; // {MARK}', "name table")
sub(U, r"for \(std::size_t index = 0; index < item\.extraEnchantments\.size\(\); \+\+index\) \{(\s*)enchantment\(EnchantmentNames\[index\]",
    lambda m: "for (std::size_t index = 0; index < item.extraEnchantments.size() &&\n"
              f"         index < sizeof(EnchantmentNames) / sizeof(EnchantmentNames[0]); ++index) {{ // {MARK}"
              + m.group(1) + "enchantment(EnchantmentNames[index]", "name loop")
sub(U, r'(case EnchantingChoice::SilkTouch:\s*return "Silk Touch";)',
    lambda m: m.group(1) + f'\n        case EnchantingChoice::FeatherFalling:   // {MARK}\n            return "Feather Falling";\n'
              '        case EnchantingChoice::Flame:\n            return "Flame";\n        case EnchantingChoice::Infinity:\n            return "Infinity";\n'
              '        case EnchantingChoice::Punch:\n            return "Punch";\n        case EnchantingChoice::Loyalty:\n            return "Loyalty";\n'
              '        case EnchantingChoice::Impaling:\n            return "Impaling";', "offerName")

# ---------------------------------------------------------------- Inventory.hpp / .cpp
sub("Inventory.hpp", r"item == CraftItem::EnchantedBook(?=\s*\?\s*1\s*:\s*64)", f"item == CraftItem::EnchantedBook || item == CraftItem::Trident {C}", "stack limit")
sub("Inventory.cpp", r"(bool enchantableStack\(const ItemStack& stack\) \{\s*return stack\.isTool\(\) \|\| stack\.isArmor\(\))",
    lambda m: m.group(1) + f"\n        || (stack.isCraftItem() && (stack.craftItem == CraftItem::Trident || stack.craftItem == CraftItem::Bow)) {C}",
    "enchantableStack")

# ---------------------------------------------------------------- DroppedItems.cpp: save format
D = "DroppedItems.cpp"
sub(D, r"constexpr std::uint32_t Version = 6;",
    f"constexpr std::uint32_t LegacyEnchantVersion = 6;   // {MARK}: 7 (or 11) enchantment bytes\nconstexpr std::uint32_t Version = 7;   // {MARK}: EnchantmentCount bytes", "Version")
sub(D, r"version != DimensionVersion && version != Version\)",
    f"version != DimensionVersion && version != LegacyEnchantVersion && version != Version) {C}", "version check")
sub(D, r"(\?\s*46U\s*):\s*53U\)\)\s*\{",
    lambda m: m.group(1) + ": version == LegacyEnchantVersion\n"
              "                                                                           ? (bytes.size() == 16U + static_cast<std::size_t>(count) * 57U ? 57U : 53U)\n"
              f"                                                                           : 46U + static_cast<unsigned>(EnchantmentCount))) {{ {C}", "record size")
sub(D, r"if \(version >= Version\) \{\s*if \(offset \+ EnchantmentCount > bytes\.size\(\)\) \{(.*?)\}\s*for \(std::uint8_t& level : item\.extraEnchantments\)\s*level = bytes\[offset\+\+\];\s*\}",
    lambda m: ("if (version >= LegacyEnchantVersion) { // " + MARK + "\n"
               "            const std::size_t savedEnchantments =\n"
               "                version == Version ? EnchantmentCount\n"
               "                                   : (bytes.size() == 16U + static_cast<std::size_t>(count) * 57U ? 11U : 7U);\n"
               "            if (offset + savedEnchantments > bytes.size()) {" + m.group(1) + "}\n"
               "            for (std::size_t slot = 0; slot < savedEnchantments; ++slot) {\n"
               "                const std::uint8_t level = bytes[offset++];\n"
               "                if (slot < item.extraEnchantments.size())\n"
               "                    item.extraEnchantments[slot] = level;\n"
               "            }\n        }"), "enchantment bytes read", flags=re.S)

# ---------------------------------------------------------------- Arrow.hpp
sub("Arrow.hpp", r"([ \t]*)bool isTrident\(\) const \{\s*return trident;\s*\}\n",
    lambda m: m.group(0) + f"{m.group(1)}// {MARK}\n{m.group(1)}void setTridentEnchants(int loyalty, int impaling) {{\n"
              f"{m.group(1)}    loyalty_ = static_cast<std::uint8_t>(loyalty);\n{m.group(1)}    impaling_ = static_cast<std::uint8_t>(impaling);\n{m.group(1)}}}\n"
              f"{m.group(1)}int loyaltyLevel() const {{\n{m.group(1)}    return loyalty_;\n{m.group(1)}}}\n"
              f"{m.group(1)}int impalingLevel() const {{\n{m.group(1)}    return impaling_;\n{m.group(1)}}}\n"
              f"{m.group(1)}float stuckSeconds{{0.0f}}; // seconds a Loyalty trident has been lying still\n", "isTrident accessor")
sub("Arrow.hpp", r"([ \t]*)bool trident\{false\};[^\n]*\n",
    lambda m: m.group(0) + f"{m.group(1)}std::uint8_t loyalty_{{0}}; // {MARK}\n{m.group(1)}std::uint8_t impaling_{{0}};\n", "trident member")
if "<cstdint>" not in new["Arrow.hpp"]:
    sub("Arrow.hpp", r"^#pragma once\n", "#pragma once\n#include <cstdint> // " + MARK + "\n", "pragma once")

# ---------------------------------------------------------------- main.cpp
M = "main.cpp"
sub(M, r"^int main\(",
    f"""// {MARK}: gives a trident back, with its enchantments (the plain one stacks like any item).
static bool returnTridentToPlayer(Inventory& inventory, int loyalty, int impaling) {{
    if (loyalty <= 0 && impaling <= 0)
        return inventory.add(CraftItem::Trident, 1) == 0;
    for (std::size_t slotIndex = 0; slotIndex < Inventory::SlotCount; ++slotIndex) {{
        if (!inventory.slot(slotIndex).empty())
            continue;
        ItemStack stack{{Block::Air, 1, ToolType::None, 0, CraftItem::Trident}};
        stack.extraEnchantments[enchantmentIndex(EnchantmentId::Loyalty)] = static_cast<std::uint8_t>(loyalty);
        stack.extraEnchantments[enchantmentIndex(EnchantmentId::Impaling)] = static_cast<std::uint8_t>(impaling);
        return inventory.setSlot(slotIndex, stack);
    }}
    return false;
}}

int main(""", "int main(")
# the enchanting table accepts a trident (two places)
sub(M, r"stack\.craftItem == CraftItem::Bow\)\); // ENCHANT_EFFECTS",
    f"stack.craftItem == CraftItem::Bow ||\n                                     stack.craftItem == CraftItem::Trident)); // ENCHANT_EFFECTS {C}", "table accepted")
sub(M, r"(stack\.craftItem == CraftItem::Book \|\|\s*stack\.craftItem == CraftItem::Bow)\)\);",
    lambda m: m.group(1) + f" ||\n                                                         stack.craftItem == CraftItem::Trident)); {C}", "table shift")
# throwing keeps the enchantments
sub(M, r"([ \t]*)if \(tridentUsable && tridentChargeSeconds >= 0\.5f && inventory\.remove\(tridentSlot, 1\)\) \{",
    lambda m: (f"{m.group(1)}const int thrownLoyalty = tridentHeld.extraEnchantments[enchantmentIndex(EnchantmentId::Loyalty)]; // {MARK}\n"
               f"{m.group(1)}const int thrownImpaling = tridentHeld.extraEnchantments[enchantmentIndex(EnchantmentId::Impaling)];\n") + m.group(0), "throw")
sub(M, r"([ \t]*)thrownTrident->setTrident\(true\);\n",
    lambda m: m.group(0) + f"{m.group(1)}thrownTrident->setTridentEnchants(thrownLoyalty, thrownImpaling); // {MARK}\n", "setTrident")
# hit: Impaling and the trident comes back with its enchantments
sub(M, r"([ \t]*)const float arrowDamage = shot->damage\(\);\n",
    lambda m: (f"{m.group(1)}float arrowDamage = shot->damage();\n"
               f"{m.group(1)}if (shot->isTrident() && shot->impalingLevel() > 0) {{ // {MARK}: +2.5 per level on aquatic targets\n"
               f"{m.group(1)}    const Zombie* struckZombie = dynamic_cast<const Zombie*>(struck);\n"
               f"{m.group(1)}    const Mob* struckMob = dynamic_cast<const Mob*>(struck);\n"
               f"{m.group(1)}    if ((struckZombie != nullptr && struckZombie->isDrowned()) ||\n"
               f"{m.group(1)}        (struckMob != nullptr && struckMob->isInWater()))\n"
               f"{m.group(1)}        arrowDamage += 2.5f * static_cast<float>(shot->impalingLevel());\n"
               f"{m.group(1)}}}\n"), "arrow damage")
sub(M, r"(if \(shot->isTrident\(\)[^\n]*\n\s*)\(void\)inventory\.add\(CraftItem::Trident, 1\);",
    lambda m: m.group(1) + f"(void)returnTridentToPlayer(inventory, shot->loyaltyLevel(), shot->impalingLevel()); {C}", "hit returns")
# pickup + Loyalty recall
sub(M, r"([ \t]*)if \(adx \* adx \+ adz \* adz \+ ady \* ady > 2\.0f \* 2\.0f\)\s*\n\s*continue;\n",
    lambda m: (f"{m.group(1)}bool loyaltyRecall = false; // {MARK}: a Loyalty trident flies back by itself\n"
               f"{m.group(1)}if (stuckArrow->isTrident() && stuckArrow->loyaltyLevel() > 0) {{\n"
               f"{m.group(1)}    stuckArrow->stuckSeconds += deltaTime;\n"
               f"{m.group(1)}    loyaltyRecall = stuckArrow->stuckSeconds >= 2.2f - 0.5f * static_cast<float>(stuckArrow->loyaltyLevel());\n"
               f"{m.group(1)}}}\n"
               f"{m.group(1)}if (!loyaltyRecall && adx * adx + adz * adz + ady * ady > 2.0f * 2.0f)\n"
               f"{m.group(1)}    continue;\n"), "pickup distance")
sub(M, r"if \(inventory\.add\(stuckArrow->isTrident\(\) \? CraftItem::Trident : CraftItem::Arrow, 1\) == 0\) \{",
    "if ((stuckArrow->isTrident()\n                         ? returnTridentToPlayer(inventory, stuckArrow->loyaltyLevel(), stuckArrow->impalingLevel())\n"
    f"                         : inventory.add(CraftItem::Arrow, 1) == 0)) {{ {C}", "pickup add")

if DRY:
    print(f"{MARK}: dry-run OK."); sys.exit(0)
for n in NAMES:
    if new[n] != old[n]:
        b = paths[n].parent / (paths[n].name + ".before_tridentenchants")
        if not b.exists():
            b.write_text(old[n], encoding="utf-8")
        paths[n].write_text(new[n], encoding="utf-8")
print(f"{MARK}: done. Next: cd build && cmake .. && cbuild   (no new files, plain cbuild is enough)")
