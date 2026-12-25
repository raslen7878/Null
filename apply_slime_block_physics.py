#!/usr/bin/env python3
"""SLIME_BLOCK: the slime block bounces, and it can be crafted.

 * Player: landing on a slime block (falling faster than ~4 blocks/s) throws you back up with 95%
   of the speed, with no fall damage; the bounces die out by themselves. Walking on it is 20% slower.
 * Entities (EntityPhysics): mobs that land on it bounce too (70%).
 * Crafting: 9 slime balls -> 1 Slime Block, 1 Slime Block -> 9 slime balls (also in the recipe book).

Run it AFTER apply_slime_loot.py. Patches src/Player.cpp, src/entities/core/EntityPhysics.cpp,
src/Crafting.hpp, src/Crafting.cpp, src/RecipeBook.cpp. Marker SLIME_BLOCK, backups
<file>.before_slime_block. Run from the project root; --dry-run only checks. Then cmake --build build.
"""
import sys
from pathlib import Path

MARK = "SLIME_BLOCK"
BACKUP = ".before_slime_block"
FILES = {
    "Player.cpp": "src/Player.cpp",
    "EntityPhysics.cpp": "src/entities/core/EntityPhysics.cpp",
    "Crafting.hpp": "src/Crafting.hpp",
    "Crafting.cpp": "src/Crafting.cpp",
    "RecipeBook.cpp": "src/RecipeBook.cpp",
}


def once(text, anchor, label):
    if text.count(anchor) != 1:
        raise ValueError(f"anchor '{label}' found {text.count(anchor)} times (expected 1)")


def rep(text, old, new, label):
    once(text, old, label)
    return text.replace(old, new, 1)


HELPER = '''// SLIME_BLOCK: is there a slime block under a box whose feet are at `feet`?
bool slimeBlockUnder(const World& world, Vec3 feet, float halfWidth) {
    const int y = static_cast<int>(std::floor(feet.y - 0.05f));
    const float offsets[3] = {-halfWidth * 0.9f, 0.0f, halfWidth * 0.9f};
    for (const float dx : offsets) {
        for (const float dz : offsets) {
            Block block = Block::Air;
            if (world.tryGetBlockAtWorld(static_cast<int>(std::floor(feet.x + dx)), y,
                                         static_cast<int>(std::floor(feet.z + dz)), block)
                && block == Block::SlimeBlock) {
                return true;
            }
        }
    }
    return false;
}

'''


def t_player(t):
    t = rep(t, "}\n\nPlayer::Player(Vec3 initialFeetPosition) : feetPosition(initialFeetPosition) {}\n",
            HELPER + "}\n\nPlayer::Player(Vec3 initialFeetPosition) : feetPosition(initialFeetPosition) {}\n",
            "Player constructor")
    t = rep(t, "        * speedMultiplier;\n",
            "        * speedMultiplier\n"
            f"        * (grounded && slimeBlockUnder(world, feetPosition, Width * 0.5f) ? 0.8f : 1.0f);   // {MARK}\n",
            "walk speed")
    old = ("    if (verticalCollision) {\n"
           "        if (verticalMove < 0.0f) {\n"
           "            landingDistance = fallDistance;\n"
           "            fallDistance = 0.0f;\n"
           "        }\n"
           "        movementVelocity.y = 0.0f;\n"
           "        grounded = verticalMove < 0.0f;\n"
           "    } else {\n")
    new = ("    if (verticalCollision) {\n"
           "        const float impactSpeed = -movementVelocity.y;\n"
           "        if (verticalMove < 0.0f) {\n"
           "            landingDistance = fallDistance;\n"
           "            fallDistance = 0.0f;\n"
           "        }\n"
           f"        if (verticalMove < 0.0f && impactSpeed > 4.0f && !inWaterFlag\n"
           f"            && slimeBlockUnder(world, feetPosition, Width * 0.5f)) {{   // {MARK}\n"
           "            movementVelocity.y = impactSpeed * 0.95f;   // the bounce, and no fall damage\n"
           "            landingDistance = 0.0f;\n"
           "            grounded = false;\n"
           "        } else {\n"
           "            movementVelocity.y = 0.0f;\n"
           "            grounded = verticalMove < 0.0f;\n"
           "        }\n"
           "    } else {\n")
    return rep(t, old, new, "vertical collision")


def t_physics(t):
    t = rep(t, "constexpr float CollisionEpsilon = 0.0001f;\n\n}\n",
            "constexpr float CollisionEpsilon = 0.0001f;\n\n" + HELPER + "}\n", "namespace end")
    old = ("    if (verticalCollision) {\n"
           "        entity.velocity.y = 0.0f;\n"
           "        entity.grounded = verticalMove < 0.0f;\n"
           "    } else {\n")
    new = ("    if (verticalCollision) {\n"
           "        const float impactSpeed = -entity.velocity.y;\n"
           f"        if (verticalMove < 0.0f && impactSpeed > 5.0f\n"
           f"            && slimeBlockUnder(world, feet, entity.width * 0.5f)) {{   // {MARK}\n"
           "            entity.velocity.y = impactSpeed * 0.7f;\n"
           "            entity.grounded = false;\n"
           "        } else {\n"
           "            entity.velocity.y = 0.0f;\n"
           "            entity.grounded = verticalMove < 0.0f;\n"
           "        }\n"
           "    } else {\n")
    return rep(t, old, new, "entity vertical collision")


def t_crafting_hpp(t):
    start = t.index("enum class CraftRecipeId")
    end = t.index("\nCount\n};", start)
    return t[:end] + f"\n    SlimeBlock,   // {MARK}\n    SlimeBallsFromBlock," + t[end:]


def t_crafting_cpp(t):
    t = rep(t, "constexpr RecipeIngredient CoalBlockItem{Block::CoalBlock, CraftItem::None, 1};\n",
            "constexpr RecipeIngredient CoalBlockItem{Block::CoalBlock, CraftItem::None, 1};\n"
            f"constexpr RecipeIngredient SlimeBallItem{{Block::Air, CraftItem::SlimeBall, 1}};   // {MARK}\n"
            "constexpr RecipeIngredient SlimeBlockItem{Block::SlimeBlock, CraftItem::None, 1};\n",
            "ingredient constants")
    t = rep(t, "     {Block::Air, CraftItem::MelonSlice, 1}, CraftItem::GlisteringMelonSlice,\n"
               "     ToolType::None, 1}\n}};\n",
            "     {Block::Air, CraftItem::MelonSlice, 1}, CraftItem::GlisteringMelonSlice,\n"
            "     ToolType::None, 1},\n"
            f"    // {MARK}\n"
            "    {CraftRecipeId::SlimeBlock, \"Slime Block\",\n"
            "     {Block::Air, CraftItem::SlimeBall, 9}, {}, CraftItem::None, ToolType::None, 1,\n"
            "     ArmorType::None, {}, Block::SlimeBlock},\n"
            "    {CraftRecipeId::SlimeBallsFromBlock, \"Slime Ball\",\n"
            "     {Block::SlimeBlock, CraftItem::None, 1}, {}, CraftItem::SlimeBall, ToolType::None, 9}\n"
            "}};\n", "recipes")
    return rep(t, "      GoldNuggetItem, {Block::Air, CraftItem::MelonSlice, 1}, GoldNuggetItem,\n"
                  "      GoldNuggetItem, GoldNuggetItem, GoldNuggetItem}}\n}};\n",
               "      GoldNuggetItem, {Block::Air, CraftItem::MelonSlice, 1}, GoldNuggetItem,\n"
               "      GoldNuggetItem, GoldNuggetItem, GoldNuggetItem}},\n"
               f"    // {MARK}: nine slime balls make a slime block, and back\n"
               "    {3, 3, false, true,\n"
               "     {SlimeBallItem, SlimeBallItem, SlimeBallItem,\n"
               "      SlimeBallItem, SlimeBallItem, SlimeBallItem,\n"
               "      SlimeBallItem, SlimeBallItem, SlimeBallItem}},\n"
               "    {1, 1, false, true, {SlimeBlockItem}}\n}};\n", "patterns")


def t_recipebook(t):
    return rep(t, "    case CraftRecipeId::CoalFromBlock:\n",
               "    case CraftRecipeId::CoalFromBlock:\n"
               f"    case CraftRecipeId::SlimeBlock:   // {MARK}\n"
               "    case CraftRecipeId::SlimeBallsFromBlock:\n", "recipe tab")


TRANSFORMS = {"Player.cpp": t_player, "EntityPhysics.cpp": t_physics, "Crafting.hpp": t_crafting_hpp,
              "Crafting.cpp": t_crafting_cpp, "RecipeBook.cpp": t_recipebook}


def main():
    dry = "--dry-run" in sys.argv
    chunk = Path("src/Chunk.hpp")
    if not chunk.exists():
        sys.exit("src/Chunk.hpp not found - run from the project root")
    if "SlimeBlock" not in chunk.read_text(encoding="utf-8") or "SlimeBall" not in Path("src/Inventory.hpp").read_text(encoding="utf-8"):
        sys.exit(f"{MARK}: nothing changed. Run apply_slime_loot.py first (it adds the slime block and ball).")
    plan = []
    for name, rel in FILES.items():
        path = Path(rel)
        if not path.exists():
            sys.exit(f"{MARK}: nothing changed. {rel} not found")
        old = path.read_text(encoding="utf-8")
        if MARK in old:
            print(f"  {rel}: already patched")
            continue
        try:
            plan.append((path, old, TRANSFORMS[name](old)))
        except ValueError as error:
            sys.exit(f"{MARK}: nothing changed. {rel}: {error}\nThe file was edited? Send it to me.")
    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} file(s) would be patched.")
        return
    for path, old, new in plan:
        backup = path.with_name(path.name + BACKUP)
        if not backup.exists():
            backup.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"  {path}: patched")
    print(f"{MARK}: done. Rebuild: cmake --build build")


main()
