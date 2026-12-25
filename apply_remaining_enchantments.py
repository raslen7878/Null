#!/usr/bin/env python3
"""
apply_remaining_enchantments.py   (run after apply_more_enchantments.py)

Adds Protection, Fire Aspect and Silk Touch to the enchanting table AND makes them work.

  Protection  (SurvivalStats)   each level of every worn piece counts 1 point; the total
              (max 20) takes 4 % per point off the damage that is left after armor, like the game.
              Only damage that already used armor (mob hits) is reduced; drowning, hunger,
              fall damage and the like call damage() without the inventory and are not.
  Fire Aspect (Entity, EntityManager, main)  a hit sets the creature alight for 4 s per level:
              1 damage per second without knockback, put out by water. Killing it while it
              burns gives experience as usual (6 s window).
  Silk Touch  (BlockInteraction)  stone, ores (coal, iron, copper, gold, lapis, redstone,
              diamond), gravel, clay, snow, bookshelves and melons drop the block itself.
              Fortune and Silk Touch never meet on one tool.

Needs EnchantingTable.hpp / EnchantingTable.cpp from the folder of this script (copied into src/).
Files are found anywhere under src/ by name. Usage: python apply_remaining_enchantments.py [src] [--dry-run]
Backups: *.bak_remaining_enchant. Safe to run twice.
"""
import shutil
import sys
from pathlib import Path

NEW_FILES = ["EnchantingTable.hpp", "EnchantingTable.cpp"]


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"[FAIL] {label}: expected 1 match, found {count}")
    return text.replace(old, new, 1)


# ------------------------------------------------------------------ Protection
def patch_survival_hpp(text):
    if "ENCHANT_PROTECTION" in text:
        return text
    text = replace_once(
        text, "    bool damage(float amount, int armorPoints, float armorToughness);\n",
        "    // ENCHANT_PROTECTION: enchantmentProtection = Protection points of the worn armor (max 20)\n"
        "    bool damage(float amount, int armorPoints, float armorToughness,\n"
        "                float enchantmentProtection = 0.0f);\n", "SurvivalStats.hpp damage")
    return replace_once(
        text, "float armorToughnessPoints(const Inventory& inventory);\n",
        "float armorToughnessPoints(const Inventory& inventory);\n"
        "// ENCHANT_PROTECTION: the Protection levels of the worn armor, added up.\n"
        "float armorEnchantmentProtection(const Inventory& inventory);\n", "SurvivalStats.hpp function")


def patch_survival_cpp(text):
    if "ENCHANT_PROTECTION" in text:
        return text
    text = replace_once(
        text, "bool SurvivalStats::damage(float amount, int armorPoints, float armorToughness) {\n",
        "bool SurvivalStats::damage(float amount, int armorPoints, float armorToughness,\n"
        "                           float enchantmentProtection) {\n", "SurvivalStats.cpp signature")
    text = replace_once(
        text,
        "    const float applied = amount * (1.0f - effectiveArmor / 25.0f);\n"
        "    if (applied <= 0.0f) return false;\n",
        "    float applied = amount * (1.0f - effectiveArmor / 25.0f);\n"
        "    // ENCHANT_PROTECTION: after the armor, 4 % per point of Protection (at most 80 %)\n"
        "    if (std::isfinite(enchantmentProtection)) {\n"
        "        applied *= 1.0f - std::clamp(enchantmentProtection, 0.0f, 20.0f) / 25.0f;\n"
        "    }\n"
        "    if (applied <= 0.0f) return false;\n", "SurvivalStats.cpp reduction")
    text = replace_once(
        text, "    if (!damage(amount, points, armorToughnessPoints(inventory))) return false;\n",
        "    if (!damage(amount, points, armorToughnessPoints(inventory),\n"
        "                armorEnchantmentProtection(inventory))) return false;   // ENCHANT_PROTECTION\n",
        "SurvivalStats.cpp inventory overload")
    return replace_once(
        text, "int SurvivalStats::pointsForNextLevel(int level) {\n",
        "// ENCHANT_PROTECTION: every level of Protection on a worn piece (with durability left)\n"
        "// counts as one point.\n"
        "float armorEnchantmentProtection(const Inventory& inventory) {\n"
        "    float points = 0.0f;\n"
        "    for (const ItemStack& stack : inventory.equippedArmorView()) {\n"
        "        if (!stack.isArmor() || stack.durability <= 0) continue;\n"
        "        points += static_cast<float>(\n"
        "            stack.extraEnchantments[enchantmentIndex(EnchantmentId::Protection)]);\n"
        "    }\n"
        "    return points;\n"
        "}\n\n"
        "int SurvivalStats::pointsForNextLevel(int level) {\n", "SurvivalStats.cpp function")


# ------------------------------------------------------------------ Fire Aspect
def patch_entity_hpp(text):
    if "ENCHANT_FIRE" in text:
        return text
    return replace_once(
        text, "    bool dead{false};\n\nprivate:\n",
        "    bool dead{false};\n\n"
        "    // ENCHANT_FIRE: Fire Aspect sets a creature alight: 1 damage every second, no knockback.\n"
        "    float burnTimer{0.0f};   // seconds of fire left\n"
        "    float burnTick{0.0f};\n"
        "    void ignite(float seconds) {\n"
        "        if (dead || dying) return;\n"
        "        if (seconds > burnTimer) burnTimer = seconds;\n"
        "    }\n"
        "    bool burning() const { return burnTimer > 0.0f; }\n"
        "    void burnDamage(float damage);\n"
        "    void tickBurning(float deltaTime);\n\n"
        "private:\n", "Entity.hpp")


BURN_CPP = r'''
// ENCHANT_FIRE: fire hurts without pushing the creature (hurt() would reset its velocity).
void Entity::burnDamage(float damage) {
    if (dead || dying) return;
    health -= damage;
    hurtTimer = HurtDuration;
    const bool died = health <= 0.0f;
    if (died) {
        dying = true;
        deathTimer = DeathDuration;
    }
    onHurt(died);
}

// One damage per second while burnTimer lasts; it stops when the creature dies.
void Entity::tickBurning(float deltaTime) {
    if (burnTimer <= 0.0f) return;
    if (dying || dead) {
        burnTimer = 0.0f;
        return;
    }
    burnTimer = std::max(0.0f, burnTimer - deltaTime);
    burnTick += deltaTime;
    while (burnTick >= 0.9999f) {
        burnTick -= 1.0f;
        burnDamage(1.0f);
        if (dying) {
            burnTimer = 0.0f;
            break;
        }
    }
    if (burnTimer <= 0.0f) burnTick = 0.0f;
}
'''


def patch_entity_cpp(text):
    if "ENCHANT_FIRE" in text:
        return text
    return text.rstrip("\n") + "\n" + BURN_CPP


def patch_manager_cpp(text):
    if "ENCHANT_FIRE" in text:
        return text
    text = replace_once(
        text, '#include "entities/core/EntityManager.hpp"\n',
        '#include "entities/core/EntityManager.hpp"\n#include "World.hpp"   // ENCHANT_FIRE\n',
        "EntityManager.cpp include")
    text = replace_once(
        text, "constexpr float HitPadding = 0.1f;  // slightly generous hitbox\n",
        "constexpr float HitPadding = 0.1f;  // slightly generous hitbox\n\n"
        "// ENCHANT_FIRE: a creature standing in water puts the fire out.\n"
        "bool entityInWater(World& world, const Entity& entity) {\n"
        "    const int x = static_cast<int>(std::floor(entity.position.x));\n"
        "    const int z = static_cast<int>(std::floor(entity.position.z));\n"
        "    const float fractions[2] = {0.1f, 0.5f};\n"
        "    for (const float fraction : fractions) {\n"
        "        Block block = Block::Air;\n"
        "        const int y = static_cast<int>(std::floor(entity.position.y + entity.height * fraction));\n"
        "        if (world.tryGetBlockAtWorld(x, y, z, block) && block == Block::Water) return true;\n"
        "    }\n"
        "    return false;\n"
        "}\n", "EntityManager.cpp helper")
    return replace_once(
        text,
        "        entity->tickTimers(deltaTime);\n"
        "        entity->update(world, playerPosition, deltaTime);\n",
        "        entity->tickTimers(deltaTime);\n"
        "        if (entity->burning() && entityInWater(world, *entity)) entity->burnTimer = 0.0f;   // ENCHANT_FIRE\n"
        "        entity->tickBurning(deltaTime);\n"
        "        entity->update(world, playerPosition, deltaTime);\n", "EntityManager.cpp loop")


def patch_main(text):
    if "ENCHANT_FIRE" in text:
        return text
    text = replace_once(
        text,
        "const float knockbackPower = toolKnockback(heldTool)\n"
        "    + 5.0f * static_cast<float>(knockbackLevel);\n",
        "const float knockbackPower = toolKnockback(heldTool)\n"
        "    + 5.0f * static_cast<float>(knockbackLevel);\n"
        "const int fireAspectLevel = enchantedWeapon.isTool()   // ENCHANT_FIRE\n"
        "    ? enchantedWeapon.extraEnchantments[enchantmentIndex(EnchantmentId::FireAspect)] : 0;\n",
        "main.cpp fire level")
    return replace_once(
        text,
        "            meleeTarget->hurt(damage, {dx * knockbackPower, 2.0f, dz * knockbackPower}, true);\n",
        "            meleeTarget->hurt(damage, {dx * knockbackPower, 2.0f, dz * knockbackPower}, true);\n"
        "            if (fireAspectLevel > 0) {   // ENCHANT_FIRE: 4 s of fire per level, 1 damage per second\n"
        "                meleeTarget->ignite(4.0f * static_cast<float>(fireAspectLevel));\n"
        "            }\n", "main.cpp ignite")


# ------------------------------------------------------------------ Silk Touch
def patch_block_cpp(text):
    if "ENCHANT_SILK_TOUCH" in text:
        return text
    text = replace_once(
        text,
        "    // Like Minecraft: stone drops cobblestone.\n"
        "    const Block dropped = actual == Block::Stone ? Block::Cobblestone\n",
        "    // ENCHANT_SILK_TOUCH: stone, ores, gravel, clay, snow, bookshelves and melons drop the\n"
        "    // block itself instead of cobblestone / items.\n"
        "    const bool silkTouch = toolStack.isTool()\n"
        "        && toolStack.extraEnchantments[enchantmentIndex(EnchantmentId::SilkTouch)] > 0;\n"
        "    // Like Minecraft: stone drops cobblestone (stone itself with Silk Touch).\n"
        "    const Block dropped = (actual == Block::Stone && !silkTouch) ? Block::Cobblestone\n",
        "BlockInteraction dropped")
    text = replace_once(
        text,
        "        && isShovelTool(toolStack.tool);\n"
        "    const bool clayBallDrop = actual == Block::Clay;\n",
        "        && isShovelTool(toolStack.tool) && !silkTouch;\n"
        "    const bool clayBallDrop = actual == Block::Clay && !silkTouch;\n", "snow / clay")
    text = replace_once(
        text, "    const bool bookshelfBooksDrop = actual == Block::Bookshelf;\n",
        "    const bool bookshelfBooksDrop = actual == Block::Bookshelf && !silkTouch;\n", "bookshelf")
    text = replace_once(
        text, "    const bool melonSliceDrop = actual == Block::Melon;\n",
        "    const bool melonSliceDrop = actual == Block::Melon && !silkTouch;\n", "melon")
    return replace_once(
        text,
        "    if (oreItem != CraftItem::None && oreItem != CraftItem::Flint\n"
        "        && toolStack.isTool()) {\n"
        "        const int fortune = toolStack.extraEnchantments[\n",
        "    // ENCHANT_SILK_TOUCH: no raw ore / dust / flint: the ore block (or gravel) itself drops\n"
        "    if (silkTouch && oreItem != CraftItem::None) oreItem = CraftItem::None;\n\n"
        "    if (oreItem != CraftItem::None && oreItem != CraftItem::Flint\n"
        "        && toolStack.isTool()) {\n"
        "        const int fortune = toolStack.extraEnchantments[\n", "ores")


# ------------------------------------------------------------------ clue names
def patch_ui(text):
    if "EnchantingChoice::SilkTouch" in text:
        return text
    return replace_once(
        text,
        '        case EnchantingChoice::Power: return "Power";\n'
        "        }\n"
        '        return "Enchantment";\n',
        '        case EnchantingChoice::Power: return "Power";\n'
        '        case EnchantingChoice::Protection: return "Protection";\n'
        '        case EnchantingChoice::FireAspect: return "Fire Aspect";\n'
        '        case EnchantingChoice::SilkTouch: return "Silk Touch";\n'
        "        }\n"
        '        return "Enchantment";\n', "offerName")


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
    jobs = [("SurvivalStats.hpp", patch_survival_hpp), ("SurvivalStats.cpp", patch_survival_cpp),
            ("Entity.hpp", patch_entity_hpp), ("Entity.cpp", patch_entity_cpp),
            ("EntityManager.cpp", patch_manager_cpp), ("main.cpp", patch_main),
            ("BlockInteraction.cpp", patch_block_cpp), ("InventoryUI.cpp", patch_ui)]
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
        shutil.copyfile(path, str(path) + ".bak_remaining_enchant")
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
        shutil.copyfile(target, str(target) + ".bak_remaining_enchant")
        shutil.copyfile(here / name, target)
        print(f"[ok] copied {name} -> {target}")
    if not dry:
        print("Done. Rebuild. Try: armor with Protection, a sword with Fire Aspect, a pickaxe with Silk Touch.")


if __name__ == "__main__":
    main()
