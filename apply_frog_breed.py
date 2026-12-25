#!/usr/bin/env python3
"""FROG_BREED: (1) animals look at each other when they mate, (2) frogs breed with slime balls.

(1) An animal in love now turns towards its partner (and the baby is only born when both heads
    point at each other, within 45 degrees).
(2) Feed two frogs a slime ball: no baby, but one of them becomes pregnant, walks to the nearest
    water (within 16 blocks, up to 2 minutes) and lays frogspawn on its surface. The frogspawn
    keeps the frog's variant and hatches into tadpoles (apply_tadpole.py).

Needs apply_breeding.py, apply_tadpole.py and apply_slime_loot.py (slime ball) applied first.
Rewrites src/entities/core/Breeding.{hpp,cpp}; patches Entity.hpp and EntityManager.cpp.
Idempotent (marker FROG_BREED). Backups <file>.before_frog_breed. --dry-run only checks.
Run from the project root, then: cmake --build build
"""
import sys
from pathlib import Path

MARK = "FROG_BREED"
BACKUP = ".before_frog_breed"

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
//   frog : slime ball - no baby: one of the pair becomes pregnant, walks to the nearest water
//          and lays frogspawn on its surface (which hatches into tadpoles)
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
// Afterwards call faceMates() so animals in love look at their partner.
void update(std::vector<std::unique_ptr<Entity>>& list, World& world, float deltaTime,
            const BabyFactory& factory);

// Call once per frame after the entities updated: turns animals towards their partner / water.
void faceMates(const std::vector<std::unique_ptr<Entity>>& list);

}
''',
    "entities/core/Breeding.cpp": r'''#include "entities/core/Breeding.hpp"

#include "World.hpp"
#include "entities/mobs/passive/frog/Frog.hpp"
#include "entities/mobs/passive/frog/Frogspawn.hpp"

#include <algorithm>
#include <cmath>

namespace Breeding {

namespace {

constexpr float RadToDeg = 57.29577951f;

float wrapDegrees(float degrees) {
    while (degrees > 180.0f) degrees -= 360.0f;
    while (degrees < -180.0f) degrees += 360.0f;
    return degrees;
}

float bearingTo(const Entity& from, Vec3 target) {
    return std::atan2(target.x - from.position.x, target.z - from.position.z) * RadToDeg;
}

// Nearest water surface (a water block with no water above it) within 16 blocks.
bool findWater(World& world, Vec3 from, Vec3& out) {
    const int centerX = static_cast<int>(std::floor(from.x));
    const int centerZ = static_cast<int>(std::floor(from.z));
    const int top = static_cast<int>(std::floor(from.y)) + 2;
    int best = 17 * 17 * 2;
    bool found = false;
    for (int dz = -16; dz <= 16; ++dz) {
        for (int dx = -16; dx <= 16; ++dx) {
            const int distance = dx * dx + dz * dz;
            if (distance >= best || !world.isChunkLoadedAt(centerX + dx, centerZ + dz)) continue;
            for (int y = top; y >= top - 9; --y) {
                Block here = Block::Air;
                Block above = Block::Air;
                if (world.tryGetBlockAtWorld(centerX + dx, y, centerZ + dz, here) && isWaterBlock(here)
                    && world.tryGetBlockAtWorld(centerX + dx, y + 1, centerZ + dz, above)
                    && !isWaterBlock(above)) {
                    best = distance;
                    out = Vec3{static_cast<float>(centerX + dx) + 0.5f,
                               static_cast<float>(y) + 14.0f / 16.0f,
                               static_cast<float>(centerZ + dz) + 0.5f};
                    found = true;
                    break;
                }
            }
        }
    }
    return found;
}

}

bool isBreedable(MobType type) {
    switch (type) {
    case MobType::Cow: case MobType::Sheep: case MobType::Goat: case MobType::Pig:
    case MobType::Chicken: case MobType::Fox: case MobType::Rabbit: case MobType::Frog:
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
    case MobType::Frog: return item == CraftItem::SlimeBall;
    default: return false;
    }
}

bool makeLove(Entity& animal) {
    if (!isBreedable(animal.mobType()) || animal.dying || animal.dead || animal.isBaby()
        || animal.loveTimer > 0.0f || animal.breedCooldown > 0.0f || animal.pregnantTimer > 0.0f) {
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
    constexpr float FacingTolerance = 45.0f;   // degrees: heads must point at each other
    constexpr float PregnantSeconds = 120.0f;
    std::vector<std::unique_ptr<Entity>> born;
    for (const auto& entity : list) {
        entity->hasMate = false;
        entity->loveTimer = std::max(0.0f, entity->loveTimer - deltaTime);
        entity->breedCooldown = std::max(0.0f, entity->breedCooldown - deltaTime);
        if (entity->pregnantTimer <= 0.0f) continue;
        // A pregnant frog walks to the nearest water and lays its frogspawn there.
        entity->pregnantTimer -= deltaTime;
        entity->pregnantSearch -= deltaTime;
        if (entity->dying || entity->dead) {
            entity->pregnantTimer = 0.0f;
            continue;
        }
        if (!entity->hasSpawnTarget && entity->pregnantSearch <= 0.0f) {
            entity->pregnantSearch = 3.0f;
            entity->hasSpawnTarget = findWater(world, entity->position, entity->spawnTarget);
        }
        if (entity->hasSpawnTarget) {
            const float dx = entity->spawnTarget.x - entity->position.x;
            const float dz = entity->spawnTarget.z - entity->position.z;
            const float distance = std::sqrt(dx * dx + dz * dz);
            if (distance <= 1.2f) {
                if (entity->mobType() == MobType::Frog) {
                    born.push_back(std::make_unique<Frogspawn>(
                        entity->spawnTarget, static_cast<Frog*>(entity.get())->variant()));
                }
                entity->pregnantTimer = 0.0f;
                entity->hasSpawnTarget = false;
                entity->heartBurst = 5;
            } else {
                entity->knockback.x = dx / distance * WalkSpeed;
                entity->knockback.z = dz / distance * WalkSpeed;
                entity->hasMate = true;
                entity->matePosition = entity->spawnTarget;
            }
        }
        if (entity->pregnantTimer <= 0.0f) entity->hasSpawnTarget = false;
    }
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
        entity->hasMate = true;
        entity->matePosition = partner->position;
        const bool facing =
            std::fabs(wrapDegrees(bearingTo(*entity, partner->position) - entity->yaw)) <= FacingTolerance
            && std::fabs(wrapDegrees(bearingTo(*partner, entity->position) - partner->yaw)) <= FacingTolerance;
        if (distance <= MeetDistance && facing) {
            const Vec3 middle{(entity->position.x + partner->position.x) * 0.5f,
                              std::max(entity->position.y, partner->position.y),
                              (entity->position.z + partner->position.z) * 0.5f};
            if (entity->mobType() == MobType::Frog) {
                entity->pregnantTimer = PregnantSeconds;   // no baby: it will lay frogspawn
                entity->pregnantSearch = 0.0f;
                entity->hasSpawnTarget = false;
            } else if (factory) {
                std::unique_ptr<Entity> baby = factory(entity->mobType(), middle, world);
                if (baby) born.push_back(std::move(baby));
            }
            entity->loveTimer = partner->loveTimer = 0.0f;
            entity->breedCooldown = partner->breedCooldown = CooldownSeconds;
            entity->heartBurst = partner->heartBurst = 7;
        } else if (distance > 1.0f) {
            const float dx = (partner->position.x - entity->position.x) / distance;
            const float dz = (partner->position.z - entity->position.z) / distance;
            entity->knockback.x = dx * WalkSpeed;   // walks towards its partner
            entity->knockback.z = dz * WalkSpeed;
        }
    }
    for (auto& baby : born) list.push_back(std::move(baby));
}

void faceMates(const std::vector<std::unique_ptr<Entity>>& list) {
    for (const auto& entity : list) {
        if (entity->hasMate && !entity->dying && !entity->dead) {
            entity->yaw = bearingTo(*entity, entity->matePosition);
        }
    }
}

}
'''
}

EDITS = {
    "src/entities/core/Entity.hpp": [
        ("    float heartEmitTimer{0.0f};\n};",
         "    float heartEmitTimer{0.0f};\n\n"
         "    // FROG_BREED: face this point after the update (partner / water), and the pregnancy\n"
         "    // of a frog that must lay frogspawn.\n"
         "    bool hasMate{false};\n    Vec3 matePosition{0.0f, 0.0f, 0.0f};\n"
         "    float pregnantTimer{0.0f};\n    float pregnantSearch{0.0f};\n"
         "    bool hasSpawnTarget{false};\n    Vec3 spawnTarget{0.0f, 0.0f, 0.0f};\n};")],
    "src/entities/core/EntityManager.cpp": [
        ("    spawnSlimeSplits(list);   // SLIME_FROG\n",
         "    Breeding::faceMates(list);   // FROG_BREED\n    spawnSlimeSplits(list);   // SLIME_FROG\n")],
}


def find_root():
    here = Path(__file__).resolve().parent
    for c in (Path.cwd(), here, here.parent):
        if (c / "src" / "main.cpp").exists():
            return c
    sys.exit("src/main.cpp not found - run this from the project root.")


def main():
    root = find_root()
    dry = "--dry-run" in sys.argv
    need = [("src/entities/core/Breeding.cpp", "apply_breeding.py"),
            ("src/entities/mobs/passive/frog/Frogspawn.cpp", "apply_tadpole.py")]
    for rel, script in need:
        if not (root / rel).exists():
            sys.exit(f"{MARK}: nothing changed. {rel} is missing - apply {script} first.")
    inventory = root / "src" / "Inventory.hpp"
    if not inventory.exists() or "SlimeBall" not in inventory.read_text(encoding="utf-8"):
        sys.exit(f"{MARK}: nothing changed. CraftItem::SlimeBall not found - apply apply_slime_loot.py first.")
    plan = []
    for rel, edits in EDITS.items():
        path = root / rel
        text = path.read_text(encoding="utf-8")
        if MARK in text:
            print(f"  {rel}: already patched")
            continue
        for anchor, _ in edits:
            n = text.count(anchor)
            if n != 1:
                sys.exit(f"{MARK}: nothing changed. {rel}: anchor found {n} times (expected 1):\n"
                         f"{anchor[:160]!r}\nThe file was edited? Send it to me.")
        new = text
        for anchor, repl in edits:
            new = new.replace(anchor, repl, 1)
        plan.append((path, text, new))
    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} file(s) would be patched, {len(NEW_FILES)} rewritten.")
        return
    for rel, content in NEW_FILES.items():
        target = root / "src" / rel
        current = target.read_text(encoding="utf-8")
        if current == content:
            print(f"  src/{rel}: up to date")
            continue
        bak = target.with_name(target.name + BACKUP)
        if not bak.exists():
            bak.write_text(current, encoding="utf-8")
        target.write_text(content, encoding="utf-8")
        print(f"  src/{rel}: updated")
    for path, old, new in plan:
        backup = path.with_name(path.name + BACKUP)
        if not backup.exists():
            backup.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"  {path.relative_to(root)}: patched")
    print(f"{MARK}: done. Rebuild: cmake --build build")


main()
