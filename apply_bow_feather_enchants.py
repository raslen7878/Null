#!/usr/bin/env python3
"""
apply_bow_feather_enchants.py   (run after apply_remaining_enchantments.py)

Adds Flame, Infinity, Punch and Feather Falling (the table, the effects, the saves) and FIXES
a bug of the earlier bow support.

  Flame           an arrow of a Flame bow sets the creature it hits alight for 5 s.
  Infinity        shooting does not use the arrow, and that arrow cannot be picked up again.
                  Never offered to a bow with Mending.
  Punch           more knockback when the arrow hits (+4.5 horizontal speed per level).
  Feather Falling boots only. Fall damage is reduced like Protection: 3 points per level plus
                  the Protection points, at most 20 (4 % each).

SAVES: the files keep their layout. Every item still stores 7 bytes of enchantments; the new
enchantments live in the high half of those bytes (Enchantments.hpp: packEnchantments), so
worlds saved before this load unchanged. Chest.cpp, InventorySave.cpp, DroppedItems.cpp.

BUG FIX: the inventory and chest validators did not know that a bow can be enchanted or has
durability. An enchanted (or damaged) bow made loadInventory / loadChests fail, and the game
then started with an EMPTY inventory. Both validators now accept a bow (durability 0..384).

Needs Enchantments.hpp, EnchantingTable.hpp, EnchantingTable.cpp from the folder of this script.
Usage: python apply_bow_feather_enchants.py [src] [--dry-run]    Backups: *.bak_bow_feather
"""
import re
import shutil
import sys
from pathlib import Path

NEW_FILES = ["Enchantments.hpp", "EnchantingTable.hpp", "EnchantingTable.cpp"]

# ---- formatting independent matching: code is compared token by token ----
_GAP = r"(?:\s|//[^\n]*\n)*"
_GAP_REQUIRED = r"(?:\s|//[^\n]*\n)+"
_TOKEN = re.compile(r'[A-Za-z_]\w*|\d[\w.]*|"(?:\\.|[^"\\])*"|[^\s\w]')


def _pattern(anchor):
    anchor = re.sub(r"//[^\n]*", "", anchor)
    tokens = _TOKEN.findall(anchor)
    parts = []
    for index, token in enumerate(tokens):
        if index:
            previous = tokens[index - 1]
            word_before = previous[-1].isalnum() or previous[-1] == "_"
            word_after = token[0].isalnum() or token[0] == "_"
            parts.append(_GAP_REQUIRED if word_before and word_after else _GAP)
        parts.append(re.escape(token))
    return "".join(parts)


def _regex(anchor):
    return re.compile(r"(?m)^[ \t]*" + _pattern(anchor))


def find_one(text, anchor, label):
    matches = list(_regex(anchor).finditer(text))
    if len(matches) != 1:
        raise SystemExit(f"[FAIL] {label}: expected 1 match, found {len(matches)}")
    return matches[0]


def replace_once(text, old, new, label):
    match = find_one(text, old, label)
    if new.endswith("\n") and text[match.end():match.end() + 1] == "\n":
        new = new[:-1]
    return text[:match.start()] + new + text[match.end():]


def insert_before(text, anchor, new, label):
    match = find_one(text, anchor, label)
    return text[:match.start()] + new + text[match.start():]


# ------------------------------------------------------------------ saves
def _patch_save(text, kind, label):
    """kind: 'chest' | 'inventory' | 'dropped'"""
    if "SAVED_ENCHANTMENTS" in text:
        return text
    buf = "bytes" if kind == "dropped" else "data"
    text = replace_once(
        text,
        f"{buf}.insert({buf}.end(), item.extraEnchantments.begin(), item.extraEnchantments.end());",
        "    const auto savedEnchantments = packEnchantments(item.extraEnchantments);   // SAVED_ENCHANTMENTS\n"
        f"    {buf}.insert({buf}.end(), savedEnchantments.begin(), savedEnchantments.end());\n",
        f"{label} write")
    if kind == "dropped":
        text = replace_once(text, "if (offset + EnchantmentCount > bytes.size()) {",
                            "if (offset + SavedEnchantmentBytes > bytes.size()) {", f"{label} read size")
        text = replace_once(
            text, "for (std::uint8_t& level : item.extraEnchantments) level = bytes[offset++];",
            "item.extraEnchantments = unpackEnchantments(&bytes[offset]);\n"
            "            offset += SavedEnchantmentBytes;\n", f"{label} read")
    else:
        text = replace_once(text, "if (offset + EnchantmentCount > data.size())",
                            "if (offset + SavedEnchantmentBytes > data.size())", f"{label} read size")
        new_read = ("{\n            item.extraEnchantments = unpackEnchantments(&data[offset]);\n"
                    "            offset += SavedEnchantmentBytes;\n        }\n")
        try:   # the loop body may or may not have braces, depending on the file
            text = replace_once(
                text, "for (std::uint8_t& level : item.extraEnchantments) { level = data[offset++]; }",
                new_read, f"{label} read")
        except SystemExit:
            text = replace_once(
                text, "for (std::uint8_t& level : item.extraEnchantments) level = data[offset++];",
                new_read, f"{label} read")
        text = replace_once(
            text,
            "(item.isCraftItem() && item.craftItem == CraftItem::FlintAndSteel) ||",
            "(item.isCraftItem() && item.craftItem == CraftItem::FlintAndSteel) ||\n"
            "                            (item.isCraftItem() && item.craftItem == CraftItem::Bow) ||   // a bow can be enchanted\n",
            f"{label} canEnchant")
        text = replace_once(
            text,
            ": (item.craftItem == CraftItem::FilledMap ? item.durability > 0 : item.durability == 0))",
            ": (item.craftItem == CraftItem::Bow   // a bow has durability (0 .. 384)\n"
            "                           ? (item.durability >= 0 && item.durability <= 384)\n"
            "                           : (item.craftItem == CraftItem::FilledMap   // MAPS\n"
            "                                  ? item.durability > 0 : item.durability == 0)))",
            f"{label} craft durability")
        if kind == "chest":
            text = replace_once(
                text, "item.craftItem == CraftItem::FilledMap)))) {",
                "item.craftItem == CraftItem::FilledMap ||\n"
                "                                  item.craftItem == CraftItem::Bow)))) {   // a bow keeps its durability\n",
                f"{label} durability gate")
    text = re.sub(r"EnchantmentCount\b", "SavedEnchantmentBytes", text)   # the sizes of the entries
    # the pass above also turns `constexpr ... = BlockIdItemSize + EnchantmentCount` into the saved size
    return text


def patch_chest(text):
    return _patch_save(text, "chest", "Chest.cpp")


def patch_inventory_save(text):
    return _patch_save(text, "inventory", "InventorySave.cpp")


def patch_dropped(text):
    return _patch_save(text, "dropped", "DroppedItems.cpp")


# ------------------------------------------------------------------ SurvivalStats (fall damage)
def patch_survival_hpp(text):
    if "ENCHANT_FALL" in text:
        return text
    return replace_once(
        text, "float armorEnchantmentProtection(const Inventory& inventory);\n",
        "float armorEnchantmentProtection(const Inventory& inventory);\n"
        "// ENCHANT_FALL: against falling, Protection counts 1 per level and Feather Falling 3 per level.\n"
        "float armorFallProtection(const Inventory& inventory);\n", "SurvivalStats.hpp")


def patch_survival_cpp(text):
    if "ENCHANT_FALL" in text:
        return text
    return insert_before(
        text, "int SurvivalStats::pointsForNextLevel(int level) {",
        "// ENCHANT_FALL: Protection levels plus 3 per Feather Falling level of the worn armor.\n"
        "float armorFallProtection(const Inventory& inventory) {\n"
        "    float points = 0.0f;\n"
        "    for (const ItemStack& stack : inventory.equippedArmorView()) {\n"
        "        if (!stack.isArmor() || stack.durability <= 0) continue;\n"
        "        points += static_cast<float>(\n"
        "                      stack.extraEnchantments[enchantmentIndex(EnchantmentId::Protection)])\n"
        "            + 3.0f * static_cast<float>(\n"
        "                         stack.extraEnchantments[enchantmentIndex(EnchantmentId::FeatherFalling)]);\n"
        "    }\n"
        "    return points;\n"
        "}\n\n", "SurvivalStats.cpp")


# ------------------------------------------------------------------ Arrow
def patch_arrow_hpp(text):
    if "ENCHANT_BOW" in text:
        return text
    text = replace_once(
        text, "return playerShot && stuck && !dead && age - endAge > 0.3f;",
        "return playerShot && stuck && !dead && !noPickup && age - endAge > 0.3f;   // ENCHANT_BOW: Infinity\n",
        "Arrow pickable")
    text = insert_before(
        text, "Vec3 previousPosition{0.0f, 0.0f, 0.0f};",
        "    // ENCHANT_BOW: what the bow that shot this arrow was enchanted with.\n"
        "    void setBowEnchantments(int flameLevel, int punchStrength, bool infiniteArrow) {\n"
        "        flame = flameLevel > 0;\n"
        "        punch = punchStrength;\n"
        "        noPickup = infiniteArrow;   // an Infinity arrow cannot be picked up again\n"
        "    }\n"
        "    float flameSeconds() const { return flame ? 5.0f : 0.0f; }   // fire it gives the creature it hits\n"
        "    int punchLevel() const { return punch; }\n", "Arrow methods")
    return replace_once(text, "bool slowing{false};",
                        "bool slowing{false};\n    bool flame{false};     // ENCHANT_BOW\n"
                        "    int punch{0};\n    bool noPickup{false};\n", "Arrow members")


# ------------------------------------------------------------------ main.cpp
def patch_main(text):
    if "ENCHANT_BOW" in text:
        return text
    # Infinity: the arrow is not used up
    text = insert_before(
        text,
        "for (std::size_t arrowSlot = 0; arrowSlot < Inventory::SlotCount && !paid; ++arrowSlot) {",
        "                    // ENCHANT_BOW: Infinity keeps the arrow (one is still needed to shoot)\n"
        "                    const bool infinityBow =\n"
        "                        bowHeld.extraEnchantments[enchantmentIndex(EnchantmentId::Infinity)] > 0;\n",
        "main infinity variable")
    text = replace_once(
        text,
        "if (stack.isCraftItem() && stack.craftItem == CraftItem::Arrow && stack.count > 0) { paid = inventory.remove(arrowSlot, 1); }",
        "if (stack.isCraftItem() && stack.craftItem == CraftItem::Arrow && stack.count > 0) {\n"
        "                            paid = infinityBow || inventory.remove(arrowSlot, 1);   // ENCHANT_BOW\n"
        "                        }\n", "main infinity payment")
    # Flame / Punch / Infinity are given to the arrow
    text = replace_once(
        text,
        "entityManager.spawn(std::make_unique<Arrow>("
        " Vec3{camera.position.x + f.x * 0.6f, camera.position.y - 0.1f + f.y * 0.6f,"
        " camera.position.z + f.z * 0.6f}, Vec3{f.x * speed, f.y * speed, f.z * speed}, true, shotDamage));",
        "auto playerArrow = std::make_unique<Arrow>(\n"
        "                            Vec3{camera.position.x + f.x * 0.6f,\n"
        "                                 camera.position.y - 0.1f + f.y * 0.6f,\n"
        "                                 camera.position.z + f.z * 0.6f},\n"
        "                            Vec3{f.x * speed, f.y * speed, f.z * speed}, true, shotDamage);\n"
        "                        // ENCHANT_BOW: Flame and Punch act when the arrow hits, Infinity arrows stay\n"
        "                        playerArrow->setBowEnchantments(\n"
        "                            bowHeld.extraEnchantments[enchantmentIndex(EnchantmentId::Flame)],\n"
        "                            bowHeld.extraEnchantments[enchantmentIndex(EnchantmentId::Punch)],\n"
        "                            infinityBow);\n"
        "                        entityManager.spawn(std::move(playerArrow));\n", "main arrow spawn")
    # what the arrow does when it hits
    text = replace_once(
        text,
        "struck->hurt(arrowDamage, {pushX * 3.0f, 2.0f, pushZ * 3.0f}, true);",
        "// ENCHANT_BOW: Punch pushes harder (+4.5 per level), Flame sets the creature alight (5 s)\n"
        "                const float arrowPush = 3.0f + 4.5f * static_cast<float>(shot->punchLevel());\n"
        "                struck->hurt(arrowDamage, {pushX * arrowPush, 2.0f, pushZ * arrowPush}, true);\n"
        "                if (shot->flameSeconds() > 0.0f) struck->ignite(shot->flameSeconds());\n",
        "main arrow hit")
    # Feather Falling + Protection against falling
    return replace_once(
        text, "if (survival.damage(fallDamage)) {",
        "if (survival.damage(fallDamage, 0, 0.0f, armorFallProtection(inventory))) {   // ENCHANT_FALL\n",
        "main fall damage")


# ------------------------------------------------------------------ InventoryUI.cpp
def patch_ui(text):
    if "EnchantingChoice::FeatherFalling" in text:
        return text
    text = replace_once(
        text,
        'case EnchantingChoice::SilkTouch: return "Silk Touch"; } return "Enchantment";',
        '        case EnchantingChoice::SilkTouch: return "Silk Touch";\n'
        '        case EnchantingChoice::FeatherFalling: return "Feather Falling";\n'
        '        case EnchantingChoice::Flame: return "Flame";\n'
        '        case EnchantingChoice::Infinity: return "Infinity";\n'
        '        case EnchantingChoice::Punch: return "Punch";\n'
        "        }\n"
        '        return "Enchantment";\n', "offerName")
    # one-level enchantments have no numeral: "Silk Touch . . . ?"
    text = replace_once(
        text,
        'tooltipLines.push_back({std::string(offerName(offer.choice)) + " " + roman(offer.enchantmentLevel) + " . . . ?", 1.0f, 1.0f, 1.0f});',
        "        const bool singleLevel = offer.choice == EnchantingChoice::SilkTouch\n"
        "            || offer.choice == EnchantingChoice::Flame || offer.choice == EnchantingChoice::Infinity;\n"
        "        tooltipLines.push_back({std::string(offerName(offer.choice))\n"
        '            + (singleLevel ? std::string() : std::string(" ") + roman(offer.enchantmentLevel))\n'
        '            + " . . . ?", 1.0f, 1.0f, 1.0f});\n', "clue text")
    text = replace_once(
        text,
        'static constexpr const char* EnchantmentNames[] = { "Fortune", "Silk Touch", "Sharpness", "Protection", "Power", "Fire Aspect", "Knockback" };',
        "    static constexpr const char* EnchantmentNames[] = {\n"
        '        "Fortune", "Silk Touch", "Sharpness", "Protection", "Power",\n'
        '        "Fire Aspect", "Knockback", "Feather Falling", "Flame", "Infinity", "Punch"\n'
        "    };\n", "tooltip names")
    return replace_once(
        text,
        "enchantment(EnchantmentNames[index], item.extraEnchantments[index]);",
        "const int enchantmentLevel = item.extraEnchantments[index];\n"
        "        if (enchantmentLevel > 0 && EnchantmentMaximumLevels[index] == 1) {\n"
        "            addLine(EnchantmentNames[index]);   // Silk Touch, Flame, Infinity: no numeral\n"
        "        } else {\n"
        "            enchantment(EnchantmentNames[index], enchantmentLevel);\n"
        "        }\n", "tooltip loop")


def find_unique(src, name):
    matches = [p for p in src.rglob(name) if p.is_file() and not p.name.endswith(".bak")]
    if len(matches) != 1:
        raise SystemExit(f"[FAIL] expected exactly one {name} under {src}, found {len(matches)}")
    return matches[0]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    src = Path(args[0]) if args else Path("src")
    here = Path(__file__).resolve().parent
    for name in NEW_FILES:
        if not (here / name).is_file():
            raise SystemExit(f"[FAIL] {name} must be next to this script")
    jobs = [("Chest.cpp", patch_chest), ("InventorySave.cpp", patch_inventory_save),
            ("DroppedItems.cpp", patch_dropped), ("SurvivalStats.hpp", patch_survival_hpp),
            ("SurvivalStats.cpp", patch_survival_cpp), ("Arrow.hpp", patch_arrow_hpp),
            ("main.cpp", patch_main), ("InventoryUI.cpp", patch_ui)]
    results = {}
    for name, fn in jobs:
        path = find_unique(src, name)
        original = path.read_text(encoding="utf-8")
        patched = fn(original)               # raises before anything is written
        if patched == original:
            print(f"[skip] {name}: already patched")
        else:
            results[path] = (original, patched)
    for path, (original, patched) in results.items():
        if dry:
            print(f"[dry-run] {path}: OK")
            continue
        shutil.copyfile(path, str(path) + ".bak_bow_feather")
        path.write_text(patched, encoding="utf-8")
        print(f"[ok] patched {path}")
    for name in NEW_FILES:
        target = find_unique(src, name)
        if dry:
            print(f"[dry-run] would copy {name}")
            continue
        if target.read_bytes() == (here / name).read_bytes():
            print(f"[skip] {name}: unchanged")
            continue
        shutil.copyfile(target, str(target) + ".bak_bow_feather")
        shutil.copyfile(here / name, target)
        print(f"[ok] copied {name} -> {target}")
    if not dry:
        print("Done. Rebuild. Everything that includes Enchantments.hpp is recompiled (the array grew).")


if __name__ == "__main__":
    main()
