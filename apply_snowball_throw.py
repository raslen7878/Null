#!/usr/bin/env python3
"""SNOWBALL_THROW: throw snowballs with the right mouse button + Snow Block recipe.

 - Right click with a snowball in hand: throws it (arc, gravity, vanishes on a block).
   A snowball that reaches a mob does no damage but hurts it (flash, knockback, sound);
   an angry-able mob (polar bear, wolf...) reacts through its normal onHurt.
 - The flying snowball is a DroppedItem flagged `projectile` (drawn by the existing voxel
   item renderer, small), so no new renderer is needed.
 - Recipe: 4 snowballs (2x2) -> 1 Snow block (appears in the Building tab).

Run from the project root:  python3 apply_snowball_throw.py   (--dry-run to only check)
Backups: <file>.before_snowball_throw
"""
import sys
from pathlib import Path

MARK = "SNOWBALL_THROW"


def find(root, name):
    for p in (root / "src" / name, root / name):
        if p.exists():
            return p
    hits = [h for h in root.rglob(name) if "build" not in h.parts]
    return hits[0] if hits else None


def once(t, old, new, what):
    n = t.count(old)
    if n != 1:
        raise ValueError(f"{what}: anchor found {n} times (expected 1)")
    return t.replace(old, new, 1)


# ---------------------------------------------------------------- DroppedItems.hpp
def t_dropped_hpp(t):
    t = once(t, "#include <filesystem>\n", "#include <filesystem>\n#include <functional>\n", "hpp include")
    t = once(t, "    std::uint8_t efficiencyLevel{0};\n};\n\nclass DroppedItems {",
             "    std::uint8_t efficiencyLevel{0};\n"
             "    bool projectile{false};   // SNOWBALL_THROW: a thrown snowball in flight (not saved)\n"
             "};\n\nclass DroppedItems {", "hpp struct")
    t = once(t, "    void removeLast();\n",
             "    void removeLast();\n"
             "    // SNOWBALL_THROW\n"
             "    void spawnSnowballProjectile(Vec3 position, Vec3 velocity);\n"
             "    // hitEntity(position, velocity) returns true when the snowball hit a mob.\n"
             "    void updateProjectiles(const World& world, float deltaTime,\n"
             "                           const std::function<bool(Vec3, Vec3)>& hitEntity);\n", "hpp methods")
    return t


# ---------------------------------------------------------------- DroppedItems.cpp
PROJ_CPP = '''
// SNOWBALL_THROW
void DroppedItems::spawnSnowballProjectile(Vec3 position, Vec3 velocity) {
    DroppedItem item;
    item.craftItem = CraftItem::Snowball;
    item.count = 1;
    item.position = position;
    item.velocity = velocity;
    item.pickupDelay = 1000.0f;
    item.projectile = true;
    dropped.push_back(item);
}

void DroppedItems::updateProjectiles(const World& world, float deltaTime,
                                     const std::function<bool(Vec3, Vec3)>& hitEntity) {
    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
    for (std::size_t index = 0; index < dropped.size();) {
        DroppedItem& item = dropped[index];
        if (!item.projectile) {
            ++index;
            continue;
        }
        item.age += dt;
        item.velocity.y -= 12.0f * dt;
        const Vec3 movement = item.velocity * dt;
        const float maxDistance = std::max({std::abs(movement.x), std::abs(movement.y),
                                            std::abs(movement.z)});
        const int steps = std::max(1, static_cast<int>(std::ceil(maxDistance / 0.1f)));
        const Vec3 step = movement * (1.0f / static_cast<float>(steps));
        bool finished = item.age > 6.0f;
        for (int i = 0; i < steps && !finished; ++i) {
            item.position.x += step.x;
            item.position.y += step.y;
            item.position.z += step.z;
            if (collides(world, item.position)) {
                finished = true;
            } else if (hitEntity && hitEntity(item.position, item.velocity)) {
                finished = true;
            }
        }
        if (finished) {
            dropped.erase(dropped.begin() + static_cast<std::ptrdiff_t>(index));
            continue;
        }
        ++index;
    }
}
'''


def t_dropped_cpp(t):
    t = once(t, "void DroppedItems::removeLast() {\n    if (!dropped.empty()) dropped.pop_back();\n}\n",
             "void DroppedItems::removeLast() {\n    if (!dropped.empty()) dropped.pop_back();\n}\n" + PROJ_CPP,
             "cpp removeLast")
    # the normal item physics must ignore projectiles
    t = once(t, "        DroppedItem& item = dropped[index];\n        item.age += dt;\n"
                "        item.pickupDelay = std::max(0.0f, item.pickupDelay - dt);\n",
             "        DroppedItem& item = dropped[index];\n"
             "        if (item.projectile) {   // SNOWBALL_THROW: moved by updateProjectiles\n"
             "            ++index;\n            continue;\n        }\n"
             "        item.age += dt;\n"
             "        item.pickupDelay = std::max(0.0f, item.pickupDelay - dt);\n", "cpp update")
    t = once(t, "const float voxelScale = equipment ? 0.62f : 0.50f;",
             "const float voxelScale = item.projectile ? 0.28f   // SNOWBALL_THROW\n"
             "                                                    : (equipment ? 0.62f : 0.50f);",
             "cpp scale")
    return t


# ---------------------------------------------------------------- main.cpp
UPDATE_MAIN = '''        // SNOWBALL_THROW: thrown snowballs fly; one that reaches a mob hurts it (no damage).
        droppedItems.updateProjectiles(world, deltaTime, [&](Vec3 at, Vec3 flight) {
            for (const auto& entity : entityManager.entities()) {
                if (entity->dead || entity->dying) continue;
                if (entity->mobType() == MobType::LlamaSpit) continue;
                const float half = entity->width * 0.5f + 0.12f;
                if (std::abs(at.x - entity->position.x) > half
                    || std::abs(at.z - entity->position.z) > half
                    || at.y < entity->position.y - 0.12f
                    || at.y > entity->position.y + entity->height + 0.12f) {
                    continue;
                }
                const float length = std::sqrt(flight.x * flight.x + flight.z * flight.z);
                const float dx = length > 0.001f ? flight.x / length : 0.0f;
                const float dz = length > 0.001f ? flight.z / length : 0.0f;
                entity->hurt(0.0f, Vec3{dx * 3.0f, 2.5f, dz * 3.0f});
                soundManager.playBreak(Block::Snow);
                return true;
            }
            return false;
        });
'''

THROW_MAIN = '''        // SNOWBALL_THROW: right click with a snowball in hand throws it.
        bool threwSnowball = false;
        if (rightClicked && !inventoryOpen && !craftingOpen && !worldMouseBlockedUntilRelease) {
            const std::size_t snowSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& snowHeld = inventory.slot(snowSlot);
            if (snowHeld.isCraftItem() && snowHeld.craftItem == CraftItem::Snowball
                && snowHeld.count > 0 && inventory.remove(snowSlot, 1)) {
                const Vec3 f = camera.forward();
                droppedItems.spawnSnowballProjectile(
                    Vec3{camera.position.x + f.x * 0.5f, camera.position.y - 0.12f + f.y * 0.5f,
                         camera.position.z + f.z * 0.5f},
                    Vec3{f.x * 22.0f, f.y * 22.0f + 1.0f, f.z * 22.0f});
                soundManager.playBreak(Block::Snow);
                threwSnowball = true;
            }
        }
'''


def t_main(t):
    t = once(t, "        if (droppedItems.update(world, inventory, player.position(), deltaTime)) {\n",
             UPDATE_MAIN + "        if (droppedItems.update(world, inventory, player.position(), deltaTime)) {\n",
             "main update")
    t = once(t, "        bool ateFood = false;\n", THROW_MAIN + "        bool ateFood = false;\n", "main throw")
    t = once(t, "if (!ateFood && !usedBucket && !shearedSheep && !inventoryOpen",
             "if (!ateFood && !usedBucket && !shearedSheep && !threwSnowball && !inventoryOpen",
             "main right-click chain")
    return t


# ---------------------------------------------------------------- Crafting
def t_crafting_hpp(t):
    t = once(t, "\tBrush,\nCount\n};", "\tBrush,\nSnowBlock,   // SNOWBALL_THROW\nCount\n};", "enum") \
        if "\tBrush,\nCount\n};" in t else once(t, "Brush,\nCount\n};", "Brush,\nSnowBlock,   // SNOWBALL_THROW\nCount\n};", "enum")
    t = once(t, "    RecipeIngredient third{};\n};",
             "    RecipeIngredient third{};\n    // SNOWBALL_THROW: a recipe may output a placeable block (outputItem stays None).\n"
             "    Block outputBlock{Block::Air};\n};", "struct")
    return t


def t_crafting_cpp(t):
    t = once(t, "     {Block::Air, CraftItem::Stick, 1}}\n}};",
             "     {Block::Air, CraftItem::Stick, 1}},\n"
             "    // SNOWBALL_THROW: 2x2 snowballs make a snow block.\n"
             "    {CraftRecipeId::SnowBlock, \"Snow Block\",\n"
             "     {Block::Air, CraftItem::Snowball, 4}, {}, CraftItem::None, ToolType::None, 1,\n"
             "     ArmorType::None, {}, Block::Snow}\n}};", "recipe")
    t = once(t, "constexpr RecipeIngredient LeatherItem{Block::Air, CraftItem::Leather, 1};\n",
             "constexpr RecipeIngredient LeatherItem{Block::Air, CraftItem::Leather, 1};\n"
             "constexpr RecipeIngredient SnowballItem{Block::Air, CraftItem::Snowball, 1};   // SNOWBALL_THROW\n",
             "ingredient")
    t = once(t, "    {1, 3, false, true, {LeatherItem, CopperItem, Stick}}\n}};",
             "    {1, 3, false, true, {LeatherItem, CopperItem, Stick}},\n"
             "    // Snow block: 2x2 snowballs\n"
             "    {2, 2, false, true, {SnowballItem, SnowballItem, SnowballItem, SnowballItem}}\n}};", "pattern")
    t = once(t, "    return candidate.add(recipe.outputItem, recipe.outputQuantity) == 0;\n}",
             "    if (recipe.outputBlock != Block::Air) {   // SNOWBALL_THROW\n"
             "        return candidate.add(recipe.outputBlock, recipe.outputQuantity) == 0;\n    }\n"
             "    return candidate.add(recipe.outputItem, recipe.outputQuantity) == 0;\n}", "canCraft")
    t = once(t, "    } else if (candidate.add(recipe.outputItem, recipe.outputQuantity) != 0) {\n        return false;\n    }\n\n    inventory = candidate;",
             "    } else if (recipe.outputBlock != Block::Air) {   // SNOWBALL_THROW\n"
             "        if (candidate.add(recipe.outputBlock, recipe.outputQuantity) != 0) return false;\n"
             "    } else if (candidate.add(recipe.outputItem, recipe.outputQuantity) != 0) {\n        return false;\n    }\n\n    inventory = candidate;",
             "craftRecipe")
    t = once(t, "        return makeToolOutput(recipe.outputTool);\n        if (recipe.outputArmor != ArmorType::None) return makeArmorOutput(recipe.outputArmor);\n        return makeOutput",
             "        return makeToolOutput(recipe.outputTool);\n        if (recipe.outputArmor != ArmorType::None) return makeArmorOutput(recipe.outputArmor);\n"
             "        if (recipe.outputBlock != Block::Air) {   // SNOWBALL_THROW\n"
             "            return ItemStack{recipe.outputBlock, recipe.outputQuantity};\n        }\n        return makeOutput",
             "result") if False else t
    return t


def t_crafting_cpp_result(t):
    old = "        if (recipe.outputArmor != ArmorType::None) return makeArmorOutput(recipe.outputArmor);\n        return makeOutput(recipe.outputItem, recipe.outputQuantity);"
    new = ("        if (recipe.outputArmor != ArmorType::None) return makeArmorOutput(recipe.outputArmor);\n"
           "        if (recipe.outputBlock != Block::Air) {   // SNOWBALL_THROW\n"
           "            return ItemStack{recipe.outputBlock, recipe.outputQuantity};\n        }\n"
           "        return makeOutput(recipe.outputItem, recipe.outputQuantity);")
    return once(t, old, new, "craftingGridResult")


def t_recipe_book(t):
    return once(t, "    case CraftRecipeId::Bed:\n        return RecipeTab::Building;",
                "    case CraftRecipeId::Bed:\n    case CraftRecipeId::SnowBlock:   // SNOWBALL_THROW\n        return RecipeTab::Building;",
                "recipe tab")


FILES = [
    ("DroppedItems.hpp", t_dropped_hpp),
    ("DroppedItems.cpp", t_dropped_cpp),
    ("main.cpp", t_main),
    ("Crafting.hpp", t_crafting_hpp),
    ("Crafting.cpp", lambda t: t_crafting_cpp_result(t_crafting_cpp(t))),
    ("RecipeBook.cpp", t_recipe_book),
]


def main():
    dry = "--dry-run" in sys.argv
    root = Path.cwd()
    plan = []
    for name, fn in FILES:
        path = find(root, name)
        if path is None:
            sys.exit(f"{MARK}: {name} not found - run from the project root.")
        old = path.read_text(encoding="utf-8")
        if MARK in old:
            print(f"  {path.relative_to(root)}: already patched")
            continue
        try:
            new = fn(old)
        except ValueError as error:
            sys.exit(f"{MARK}: nothing changed. {name}: {error}\nThe file was edited? Send it to me.")
        plan.append((path, old, new))
    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} file(s) would be patched.")
        return
    for path, old, new in plan:
        backup = path.with_name(path.name + ".before_snowball_throw")
        if not backup.exists():
            backup.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"  {path.relative_to(root)}: patched")
    print(f"{MARK}: done. Rebuild: cmake --build build")


if __name__ == "__main__":
    main()
