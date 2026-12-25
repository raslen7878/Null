#!/usr/bin/env python3
"""BREEDING: feed two animals and they have a baby.

New files : src/entities/core/Breeding.{hpp,cpp}
Patched   : Entity.hpp (loveTimer, breedCooldown, heartBurst), EntityManager.hpp/.cpp (baby
            factory + breeding update), AmbientParticles.hpp (heart particle, uses
            assets/textures/particle/heart.png), main.cpp (feeding, baby factory, hearts, test key).
Animals   : cow, sheep, goat (wheat) - pig (carrot / potato) - chicken (wheat seeds)
            fox (sweet berries) - rabbit (carrot).
How       : right click an adult with its food: it falls in love for 30 s (hearts). Two animals
            in love of the same kind within 10 blocks walk to each other; the baby is born
            between them (variant from the biome), both wait 5 minutes. Feeding a baby with the
            food makes it grow 30 s faster.
Test key  : Y = every adult breedable animal within 12 blocks falls in love at once.

Idempotent (marker BREEDING). Backups <file>.before_breeding. Run from the project root,
then rebuild: cmake --build build   (re-run cmake first so Breeding.cpp is picked up).
"""
import sys
from pathlib import Path

MARK = "BREEDING"
BACKUP = ".before_breeding"

NEW_FILES = {
    "entities/core/Breeding.hpp": r'''#pragma once

#include "entities/core/Entity.hpp"

#include <functional>
#include <memory>
#include <vector>

class World;

// BREEDING: feed two adult animals of the same kind and they fall in love (hearts), walk to each
// other and a baby is born. Feeding a baby makes it grow faster.
//   cow, sheep, goat : wheat      pig : carrot or potato     chicken : wheat seeds
//   fox : sweet berries           rabbit : carrot
namespace Breeding {

constexpr float LoveSeconds = 30.0f;       // vanilla: 600 ticks
constexpr float CooldownSeconds = 300.0f;  // vanilla: 6000 ticks
constexpr float GrowthBoostSeconds = 30.0f;  // a fed baby grows 10 % of the baby time faster

using BabyFactory = std::function<std::unique_ptr<Entity>(MobType, Vec3, World&)>;

bool isBreedable(MobType type);
bool isBreedingFood(MobType type, CraftItem item);
// True (and the item must be used up) when `item` was accepted by the animal.
bool tryFeed(Entity& animal, CraftItem item);
// Puts a ready adult in love at once (used by the test key).
bool makeLove(Entity& animal);
// Call once per frame before the entities update.
void update(std::vector<std::unique_ptr<Entity>>& list, World& world, float deltaTime,
            const BabyFactory& factory);

}
''',
    "entities/core/Breeding.cpp": r'''#include "entities/core/Breeding.hpp"

#include <algorithm>
#include <cmath>

namespace Breeding {

bool isBreedable(MobType type) {
    switch (type) {
    case MobType::Cow: case MobType::Sheep: case MobType::Goat: case MobType::Pig:
    case MobType::Chicken: case MobType::Fox: case MobType::Rabbit:
        return true;
    default:
        return false;
    }
}

bool isBreedingFood(MobType type, CraftItem item) {
    switch (type) {
    case MobType::Cow: case MobType::Sheep: case MobType::Goat: return item == CraftItem::Wheat;
    case MobType::Pig: return item == CraftItem::Carrot || item == CraftItem::Potato;
    case MobType::Chicken: return item == CraftItem::WheatSeeds;
    case MobType::Fox: return item == CraftItem::SweetBerries;
    case MobType::Rabbit: return item == CraftItem::Carrot;
    default: return false;
    }
}

bool makeLove(Entity& animal) {
    if (!isBreedable(animal.mobType()) || animal.dying || animal.dead || animal.isBaby()
        || animal.loveTimer > 0.0f || animal.breedCooldown > 0.0f) {
        return false;
    }
    animal.loveTimer = LoveSeconds;
    animal.heartBurst = 7;
    return true;
}

bool tryFeed(Entity& animal, CraftItem item) {
    if (animal.dying || animal.dead || !isBreedingFood(animal.mobType(), item)) return false;
    if (animal.isBaby()) {
        animal.advanceGrowth(GrowthBoostSeconds);
        animal.heartBurst = 3;
        return true;
    }
    return makeLove(animal);
}

void update(std::vector<std::unique_ptr<Entity>>& list, World& world, float deltaTime,
            const BabyFactory& factory) {
    constexpr float SeekRange = 10.0f;
    constexpr float MeetDistance = 1.3f;
    constexpr float WalkSpeed = 1.6f;
    for (const auto& entity : list) {
        entity->loveTimer = std::max(0.0f, entity->loveTimer - deltaTime);
        entity->breedCooldown = std::max(0.0f, entity->breedCooldown - deltaTime);
    }
    std::vector<std::unique_ptr<Entity>> born;
    for (const auto& entity : list) {
        if (entity->loveTimer <= 0.0f || entity->dying || entity->dead || entity->isBaby()) {
            continue;
        }
        Entity* partner = nullptr;
        float best = SeekRange * SeekRange;
        for (const auto& other : list) {
            if (other.get() == entity.get() || other->mobType() != entity->mobType()
                || other->loveTimer <= 0.0f || other->dying || other->dead || other->isBaby()) {
                continue;
            }
            const float dx = other->position.x - entity->position.x;
            const float dz = other->position.z - entity->position.z;
            const float distance = dx * dx + dz * dz;
            if (distance < best) {
                best = distance;
                partner = other.get();
            }
        }
        if (partner == nullptr) continue;
        const float distance = std::sqrt(best);
        if (distance <= MeetDistance) {
            const Vec3 middle{(entity->position.x + partner->position.x) * 0.5f,
                              std::max(entity->position.y, partner->position.y),
                              (entity->position.z + partner->position.z) * 0.5f};
            if (factory) {
                std::unique_ptr<Entity> baby = factory(entity->mobType(), middle, world);
                if (baby) born.push_back(std::move(baby));
            }
            entity->loveTimer = partner->loveTimer = 0.0f;
            entity->breedCooldown = partner->breedCooldown = CooldownSeconds;
            entity->heartBurst = partner->heartBurst = 7;
        } else {
            const float dx = (partner->position.x - entity->position.x) / distance;
            const float dz = (partner->position.z - entity->position.z) / distance;
            entity->knockback.x = dx * WalkSpeed;   // walks towards its partner
            entity->knockback.z = dz * WalkSpeed;
        }
    }
    for (auto& baby : born) list.push_back(std::move(baby));
}

}
'''
}

FACTORY = """    // BREEDING: how a baby of each species is made (variant from the biome it is born in).
    entityManager.setBabyFactory([](MobType type, Vec3 position, World& babyWorld)
                                     -> std::unique_ptr<Entity> {
        const BiomeType biome = babyWorld.biomeAtWorld(static_cast<int>(std::floor(position.x)),
                                                       static_cast<int>(std::floor(position.z)));
        switch (type) {
        case MobType::Cow:
            return std::make_unique<Cow>(position, CowModel::variantForBiome(biome), true);
        case MobType::Sheep: return std::make_unique<Sheep>(position, true);
        case MobType::Pig:
            return std::make_unique<Pig>(position, PigModel::variantForBiome(biome), true);
        case MobType::Chicken:
            return std::make_unique<Chicken>(position, true, ChickenModel::variantForBiome(biome));
        case MobType::Goat: return std::make_unique<Goat>(position, true);
        case MobType::Fox:
            return std::make_unique<Fox>(position, true, FoxModel::variantForBiome(biome));
        case MobType::Rabbit:
            return std::make_unique<Rabbit>(position, true, RabbitModel::variantForBiome(biome, 0.5f));
        default: return nullptr;
        }
    });
"""

FEED = """        // BREEDING: the right food on an animal puts an adult in love (a baby grows faster).
        bool fedAnimal = false;
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen
            && !worldMouseBlockedUntilRelease && meleeTarget != nullptr && !meleeTarget->dying) {
            const std::size_t feedSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& feedHeld = inventory.slot(feedSlot);
            if (feedHeld.isCraftItem() && feedHeld.count > 0
                && Breeding::tryFeed(*meleeTarget, feedHeld.craftItem)
                && inventory.remove(feedSlot, 1)) {
                fedAnimal = true;
                shearedSheep = true;   // the click is used up
            }
        }
"""

HEARTS = """            // BREEDING: hearts above animals in love, and a burst when fed or after a birth.
            for (const auto& breeder : entityManager.entities()) {
                if (breeder->dead || (breeder->loveTimer <= 0.0f && breeder->heartBurst <= 0)) {
                    continue;
                }
                breeder->heartEmitTimer -= deltaTime;
                if (breeder->heartBurst <= 0 && breeder->heartEmitTimer > 0.0f) continue;
                std::uniform_real_distribution<float> breedJitter(-0.3f, 0.3f);
                const int hearts = breeder->heartBurst > 0 ? breeder->heartBurst : 1;
                for (int heart = 0; heart < hearts; ++heart) {
                    ambientParticles.spawn(
                        AmbientParticleKind::Heart,
                        Vec3{breeder->position.x + breedJitter(naturalMobSpawnRandom),
                             breeder->position.y + breeder->height + 0.2f
                                 + breedJitter(naturalMobSpawnRandom) * 0.5f,
                             breeder->position.z + breedJitter(naturalMobSpawnRandom)},
                        Vec3{0.0f, 0.5f, 0.0f}, 1.0f, 0.2f, 0.3f, 0.25f, 1.1f);
                }
                breeder->heartBurst = 0;
                breeder->heartEmitTimer = 0.6f;
            }
"""

KEY = """        // BREEDING: Y = every adult breedable animal within 12 blocks falls in love.
        static bool breedKeyWasDown = false;
        const bool breedKeyDown = glfwGetKey(window, GLFW_KEY_Y) == GLFW_PRESS;
        if (breedKeyDown && !breedKeyWasDown && !inventoryOpen && !craftingOpen) {
            const Vec3 breedCenter = player.position();
            for (const auto& animal : entityManager.entities()) {
                const float bx = animal->position.x - breedCenter.x;
                const float bz = animal->position.z - breedCenter.z;
                if (bx * bx + bz * bz <= 12.0f * 12.0f) Breeding::makeLove(*animal);
            }
        }
        breedKeyWasDown = breedKeyDown;
"""


def find_root():
    here = Path(__file__).resolve().parent
    for c in (Path.cwd(), here, here.parent):
        if (c / "src" / "main.cpp").exists():
            return c
    sys.exit("src/main.cpp not found - run this from the project root.")


def locate(root, name, preferred):
    for rel in preferred:
        if (root / rel).exists():
            return root / rel
    hits = [h for h in (root / "src").rglob(name) if "build" not in h.parts]
    if len(hits) == 1:
        return hits[0]
    sys.exit(f"{MARK}: nothing changed. {name}: cannot find it ({len(hits)} candidates).")


def particle_edits_for(text):
    """The heart sprite is appended after the existing sprites (index = old SpriteCount)."""
    import re
    m = re.search(r"static constexpr int SpriteCount = (\d+);[^\n]*", text)
    if m is None:
        sys.exit(f"{MARK}: nothing changed. AmbientParticles.hpp: SpriteCount not found.")
    old = int(m.group(1))
    e = re.search(r"enum class AmbientParticleKind : int \{(.*?)\n\};", text, re.S)
    if e is None:
        sys.exit(f"{MARK}: nothing changed. AmbientParticles.hpp: kind enum not found.")
    names = re.findall(r"([A-Za-z]+)\s*=\s*(\d+)", e.group(1))
    heart_id = max(int(v) for _, v in names) + 1
    last = names[-1]
    names_re = re.search(r'(\n(\s*)("[a-z_0-9]+\.png",?\s*)+)\n\s*\};', text)
    last_png = re.findall(r'"[a-z_0-9]+\.png"', text[text.index("names[SpriteCount]"):])[-1]
    return [
        (f"{last[0]} = {last[1]}\n}};", f"{last[0]} = {last[1]},\n    Heart = {heart_id}   // BREEDING\n}};"),
        (last_png + "\n        };", last_png + ", \"heart.png\"   // BREEDING\n        };"),
        (m.group(0), f"static constexpr int SpriteCount = {old + 1};  // BREEDING: heart is the last sprite"),
        ("            case AmbientParticleKind::Pop:\n                break;\n            }\n",
         "            case AmbientParticleKind::Pop:\n                break;\n"
         "            case AmbientParticleKind::Heart:\n"
         "                particle.velocity.x = std::sin(particle.age * 3.0f + phase) * 0.2f;\n"
         "                break;\n            }\n"),
        ("            case AmbientParticleKind::Smoke:\n                alpha = 0.55f * (1.0f - t);\n",
         "            case AmbientParticleKind::Heart:   // BREEDING\n"
         "                alpha = 1.0f - smooth(0.7f, 1.0f, t);\n"
         f"                sprite = {old};\n                break;\n"
         "            case AmbientParticleKind::Smoke:\n                alpha = 0.55f * (1.0f - t);\n"),
    ]


def patches():
    return [
        ("Entity.hpp", ["src/entities/core/Entity.hpp"], [
            ("    Vec3 herdAlarmDirection{0.0f, 0.0f, 0.0f};\n};",
             "    Vec3 herdAlarmDirection{0.0f, 0.0f, 0.0f};\n\n"
             "    // BREEDING: seconds left in love, seconds before it can breed again, hearts to\n"
             "    // show (drained by main), timer between heart puffs.\n"
             "    float loveTimer{0.0f};\n    float breedCooldown{0.0f};\n"
             "    int heartBurst{0};\n    float heartEmitTimer{0.0f};\n};")]),
        ("EntityManager.hpp", ["src/entities/core/EntityManager.hpp"], [
            ('#include "entities/core/Entity.hpp"\n',
             '#include "entities/core/Breeding.hpp"   // BREEDING\n#include "entities/core/Entity.hpp"\n'),
            ("    const std::vector<std::unique_ptr<Entity>>& entities() const { return list; }\n",
             "    const std::vector<std::unique_ptr<Entity>>& entities() const { return list; }\n"
             "    // BREEDING: makes the baby of a species when two animals mate.\n"
             "    void setBabyFactory(Breeding::BabyFactory factory) { babyFactory = std::move(factory); }\n"),
            ("    std::vector<std::unique_ptr<Entity>> list;\n};",
             "    std::vector<std::unique_ptr<Entity>> list;\n    Breeding::BabyFactory babyFactory;   // BREEDING\n};")]),
        ("EntityManager.cpp", ["src/entities/core/EntityManager.cpp"], [
            ("    updateHerdMates(list);   // HERD\n",
             "    Breeding::update(list, world, deltaTime, babyFactory);   // BREEDING\n"
             "    updateHerdMates(list);   // HERD\n")]),
        ("AmbientParticles.hpp", ["src/AmbientParticles.hpp"], None),
        ("main.cpp", ["src/main.cpp"], [
            ('#include "entities/core/EntityManager.hpp"\n',
             '#include "entities/core/EntityManager.hpp"\n#include "entities/core/Breeding.hpp"   // BREEDING\n'),
            ("    EntityManager entityManager;\n", "    EntityManager entityManager;\n" + FACTORY),
            ("        bool ateFood = false;\n        // HOLD_TO_EAT:",
             FEED + "        bool ateFood = false;\n        // HOLD_TO_EAT:"),
            ("rightClicked && !fedWolf) {   // FISH_WORLD",
             "rightClicked && !fedWolf && !fedAnimal) {   // FISH_WORLD"),
            ("            ambientParticles.update(deltaTime, isWaterAt, isSolidAt);\n",
             HEARTS + "            ambientParticles.update(deltaTime, isWaterAt, isSolidAt);\n"),
            ("        static bool spawnGoatKeyWasDown = false;\n",
             KEY + "        static bool spawnGoatKeyWasDown = false;\n")]),
    ]


def main():
    root = find_root()
    dry = "--dry-run" in sys.argv
    plan = []
    for name, pref, edits in patches():
        path = locate(root, name, pref)
        text = path.read_text(encoding="utf-8")
        if edits is None:
            edits = particle_edits_for(text) if MARK not in text else []
        if MARK in text:
            print(f"  {path.relative_to(root)}: already patched")
            continue
        for anchor, _ in edits:
            n = text.count(anchor)
            if n != 1:
                sys.exit(f"{MARK}: nothing changed. {path.relative_to(root)}: anchor found {n} times "
                         f"(expected 1):\n{anchor[:160]!r}\nThe file was edited? Send it to me.")
        new = text
        for anchor, repl in edits:
            new = new.replace(anchor, repl, 1)
        plan.append((path, text, new))
    if not (root / "assets/textures/particle/heart.png").exists():
        print("  note: assets/textures/particle/heart.png not found - hearts will be plain red squares.")
    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} file(s) would be patched, {len(NEW_FILES)} new file(s).")
        return
    for rel, content in NEW_FILES.items():
        target = root / "src" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            current = target.read_text(encoding="utf-8")
            if current == content:
                print(f"  src/{rel}: up to date")
                continue
            bak = target.with_name(target.name + BACKUP)
            if not bak.exists():
                bak.write_text(current, encoding="utf-8")
        target.write_text(content, encoding="utf-8")
        print(f"  src/{rel}: written")
    for path, old, new in plan:
        backup = path.with_name(path.name + BACKUP)
        if not backup.exists():
            backup.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"  {path.relative_to(root)}: patched")
    print(f"{MARK}: done. Re-run cmake, then: cmake --build build")


main()
