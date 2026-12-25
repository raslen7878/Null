#!/usr/bin/env python3
"""FISH_WORLD: fish in every ocean + feeding wolves cooked fish.

 1. Fish now also spawn in the plain water biomes (River, Ocean, Cold/Lukewarm/Warm Ocean and the
    deep versions), not only in rivers and frozen oceans. Which fish lives where (roughly vanilla):
      Ocean / Deep Ocean            cod
      Cold / Deep Cold Ocean        salmon (80%) and cod (20%)
      Lukewarm / Deep Lukewarm      cod 45%, tropical fish 35%, pufferfish 20%
      Warm Ocean                    tropical fish 65%, pufferfish 35%
      River                         salmon (rivers, frozen rivers and frozen oceans were already salmon)
 2. Right click a HURT wolf with cooked cod (heals 10) or cooked salmon (heals 12): the wolf
    recovers (wild wolves have 8 health, so it is a full heal) and one fish is used up. A wolf at
    full health ignores the fish, and the click then does what it did before.

Files: src/main.cpp, src/entities/mobs/passive/fish/FishModel.cpp.
Needs apply_fish_items.py (cooked fish items). Marker FISH_WORLD, backups <file>.before_fish_world.
Run from the project root; --dry-run only checks.
"""
import sys
from pathlib import Path

MARK = "FISH_WORLD"


def find(root, name, preferred):
    for rel in preferred:
        if (root / rel).exists():
            return root / rel
    hits = [h for h in root.rglob(name) if "build" not in h.parts and ".git" not in h.parts]
    if len(hits) != 1:
        sys.exit(f"{name}: {len(hits)} candidates - nothing changed.")
    return hits[0]


def once(t, anchor, label):
    n = t.count(anchor)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {anchor[:80]!r}")


SPAWN_OLD = """                    if (!world.riverAtWorld(centerX, centerZ)
                        && biome != BiomeType::FrozenRiver
                        && biome != BiomeType::FrozenOcean
                        && biome != BiomeType::DeepFrozenOcean) continue;
"""
SPAWN_NEW = """                    // FISH_WORLD: fish live in every river and ocean biome.
                    const bool fishWater = biome == BiomeType::FrozenRiver
                        || biome == BiomeType::FrozenOcean || biome == BiomeType::DeepFrozenOcean
                        || biome == BiomeType::River || biome == BiomeType::Ocean
                        || biome == BiomeType::ColdOcean || biome == BiomeType::LukewarmOcean
                        || biome == BiomeType::WarmOcean || biome == BiomeType::DeepOcean
                        || biome == BiomeType::DeepColdOcean
                        || biome == BiomeType::DeepLukewarmOcean;
                    if (!world.riverAtWorld(centerX, centerZ) && !fishWater) continue;
"""

WOLF = """        // WOLF_FEED (FISH_WORLD): cooked cod / cooked salmon heal a hurt wolf.
        bool fedWolf = false;
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen
            && !worldMouseBlockedUntilRelease && meleeTarget != nullptr
            && meleeTarget->mobType() == MobType::Wolf && !meleeTarget->dying
            && meleeTarget->health < 8.0f) {
            const std::size_t wolfSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& wolfHeld = inventory.slot(wolfSlot);
            if (wolfHeld.isCraftItem() && wolfHeld.count > 0
                && (wolfHeld.craftItem == CraftItem::CookedCod
                    || wolfHeld.craftItem == CraftItem::CookedSalmon)) {
                const float heal = wolfHeld.craftItem == CraftItem::CookedCod ? 10.0f : 12.0f;
                if (inventory.remove(wolfSlot, 1)) {
                    meleeTarget->health = std::min(8.0f, meleeTarget->health + heal);
                    meleeTarget->pendingSounds.push_back(MobSound::WolfSay);
                    fedWolf = true;
                    shearedSheep = true;   // the click is used up
                }
            }
        }
"""
EAT_OLD = "            if (canEat && eatTimer < 0.0f && rightClicked) {\n"
EAT_NEW = "            if (canEat && eatTimer < 0.0f && rightClicked && !fedWolf) {   // FISH_WORLD\n"


def t_main(t):
    once(t, SPAWN_OLD, "fish spawn biome check")
    once(t, "        bool ateFood = false;\n", "ateFood")
    once(t, EAT_OLD, "eat start")
    t = t.replace(SPAWN_OLD, SPAWN_NEW, 1)
    t = t.replace("        bool ateFood = false;\n", WOLF + "        bool ateFood = false;\n", 1)
    return t.replace(EAT_OLD, EAT_NEW, 1)


BIOME_OLD = "Variant variantForBiome(BiomeType biome, std::mt19937& random, bool river) {\n"
BIOME_NEW = BIOME_OLD + """    // FISH_WORLD: the plain water biomes (roughly vanilla).
    if (!river) {
        const int roll = std::uniform_int_distribution<int>(0, 99)(random);
        const auto tropical = [&random]() {
            return static_cast<Variant>(static_cast<std::size_t>(Variant::TropicalA1)
                + std::uniform_int_distribution<int>(0, 11)(random));
        };
        switch (biome) {
        case BiomeType::Ocean:
        case BiomeType::DeepOcean:
            return Variant::Cod;
        case BiomeType::ColdOcean:
        case BiomeType::DeepColdOcean:
            return roll < 80 ? Variant::Salmon : Variant::Cod;
        case BiomeType::LukewarmOcean:
        case BiomeType::DeepLukewarmOcean:
            return roll < 45 ? Variant::Cod : (roll < 80 ? tropical() : Variant::Pufferfish);
        case BiomeType::WarmOcean:
            return roll < 65 ? tropical() : Variant::Pufferfish;
        case BiomeType::River:
            return Variant::Salmon;
        default:
            break;
        }
    }
"""


def t_fish_model(t):
    once(t, BIOME_OLD, "variantForBiome")
    return t.replace(BIOME_OLD, BIOME_NEW, 1)


def main():
    root = Path.cwd()
    dry = "--dry-run" in sys.argv
    plan = []
    for name, pref, fn in (
        ("main.cpp", ["src/main.cpp"], t_main),
        ("FishModel.cpp", ["src/entities/mobs/passive/fish/FishModel.cpp"], t_fish_model),
    ):
        path = find(root, name, pref)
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
        backup = path.with_name(path.name + ".before_fish_world")
        if not backup.exists():
            backup.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"  {path.relative_to(root)}: patched")
    print(f"{MARK}: done. Rebuild: cmake --build build")


main()
