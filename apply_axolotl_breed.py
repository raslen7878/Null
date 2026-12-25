#!/usr/bin/env python3
"""apply_axolotl_breed.py  (AXOLOTL, part 3: breeding)

Run AFTER apply_axolotl.py, from the project root (before or after apply_turtle_egg.py):
    python3 apply_axolotl_breed.py

Breeding for axolotls, using the existing Breeding module:
  * right click an adult axolotl with a TROPICAL FISH (item) -> it falls in love (hearts, 30 s)
  * two axolotls in love swim to each other and a BABY axolotl is born (no egg)
  * the baby gets the colour of one of its parents; 1 in 1200 it is a blue one
  * a tropical fish on a baby makes it grow up faster; parents wait 5 minutes (cooldown)

(Vanilla uses a bucket of tropical fish. This game has no fish buckets, so the plain
 tropical fish item is the food and it is used up.)

Files: src/entities/core/Breeding.cpp and
       src/entities/mobs/passive/axolotl/Axolotl.cpp (swims to its partner).
Each changed file first gets a copy named <file>.before_axolotl_breed. Nothing is written
unless ALL anchors are found. Running it twice is safe.
"""
import os
import shutil
import sys

ROOT = os.getcwd()
BREEDING = "src/entities/core/Breeding.cpp"
AXOLOTL_CPP = "src/entities/mobs/passive/axolotl/Axolotl.cpp"

HELPER = '''// AXOLOTL_BREED: a baby axolotl takes the colour of one parent; 1 in 1200 it is blue.
namespace {

std::unique_ptr<Entity> makeAxolotlBaby(Entity& parentA, Entity& parentB, Vec3 position) {
    static std::mt19937 axolotlRandom{std::random_device{}()};
    std::uniform_real_distribution<float> roll(0.0f, 1.0f);
    const AxolotlModel::Variant a = static_cast<Axolotl&>(parentA).variant();
    const AxolotlModel::Variant b = static_cast<Axolotl&>(parentB).variant();
    AxolotlModel::Variant variant = roll(axolotlRandom) < 0.5f ? a : b;
    if (roll(axolotlRandom) < 1.0f / 1200.0f) variant = AxolotlModel::Variant::Blue;
    return std::make_unique<Axolotl>(position, variant, true);
}

}

'''

UPDATE_SIGNATURE = ("void update(std::vector<std::unique_ptr<Entity>>& list, World& world, float deltaTime,\n"
                    "            const BabyFactory& factory) {\n")

PATCHES = [
    (BREEDING,
     '#include "World.hpp"\n',
     '#include "World.hpp"\n'
     '#include "entities/mobs/passive/axolotl/Axolotl.hpp"   // AXOLOTL_BREED\n'
     '#include <memory>\n#include <random>\n'),

    (BREEDING,
     "    case MobType::Nautilus:   // BREED_NAUTILUS\n",
     "    case MobType::Nautilus:   // BREED_NAUTILUS\n"
     "    case MobType::Axolotl:   // AXOLOTL_BREED (tropical fish; the baby is born at once)\n"),

    (BREEDING,
     "    case MobType::Wolf: return Wolf::isFood(item);   // WOLF_TAME\n",
     "    case MobType::Wolf: return Wolf::isFood(item);   // WOLF_TAME\n"
     "    case MobType::Axolotl: return item == CraftItem::TropicalFish;   // AXOLOTL_BREED\n"),

    (BREEDING,
     UPDATE_SIGNATURE,
     HELPER + UPDATE_SIGNATURE),

    (BREEDING,
     "                std::unique_ptr<Entity> baby = factory(entity->mobType(), middle, world);\n",
     "                std::unique_ptr<Entity> baby = entity->mobType() == MobType::Axolotl   // AXOLOTL_BREED\n"
     "                    ? makeAxolotlBaby(*entity, *partner, middle)\n"
     "                    : factory(entity->mobType(), middle, world);\n"),

    (AXOLOTL_CPP,
     "    const bool hunting = preyTimer > 0.0f && panicTimer <= 0.0f;\n",
     "    // AXOLOTL_BREED: Breeding sets hasMate / matePosition: swim to the partner.\n"
     "    if (hasMate && panicTimer <= 0.0f) {\n"
     "        const float mateX = matePosition.x - position.x;\n"
     "        const float mateY = std::clamp(matePosition.y - position.y, -1.0f, 1.0f) * 0.3f;\n"
     "        const float mateZ = matePosition.z - position.z;\n"
     "        if (mateX * mateX + mateZ * mateZ > 0.09f) {\n"
     "            swimDirection = Vec3{mateX, mateY, mateZ};\n"
     "            normalise(swimDirection);\n"
     "            directionTimer = 0.5f;\n"
     "        }\n"
     "    }\n"
     "    const bool hunting = preyTimer > 0.0f && panicTimer <= 0.0f;\n"),
]


def read(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return handle.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def main():
    if not os.path.isdir(os.path.join(ROOT, "src")):
        print("Run this script from the project root (the folder that contains src/).")
        return 1
    if not os.path.exists(os.path.join(ROOT, AXOLOTL_CPP)):
        print("Run apply_axolotl.py first (Axolotl.cpp not found).")
        return 1
    texts = {}
    errors = []
    for path, old, new in PATCHES:
        full = os.path.join(ROOT, path)
        if path not in texts:
            if not os.path.exists(full):
                errors.append("missing file: " + path)
                continue
            texts[path] = read(full)
        text = texts[path]
        if new in text:
            continue   # already applied
        count = text.count(old)
        if count != 1:
            errors.append("%s: anchor found %d times (expected 1): %r" % (path, count, old[:70]))
            continue
        texts[path] = text.replace(old, new, 1)
    if errors:
        print("Nothing was changed. Problems:")
        for error in errors:
            print("  - " + error)
        return 1
    changed = []
    for path, text in texts.items():
        full = os.path.join(ROOT, path)
        if read(full) == text:
            continue
        backup = full + ".before_axolotl_breed"
        if not os.path.exists(backup):
            shutil.copy2(full, backup)
        write(full, text)
        changed.append(path)
    print("Axolotl breeding applied. Files written:" if changed else "Already applied.")
    for path in changed:
        print("  " + path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
