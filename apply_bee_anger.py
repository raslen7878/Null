#!/usr/bin/env python3
"""BEE_ANGER: bees get angry, and their sting poisons.

  * Bee::anger(seconds): an angry bee chases you (your Bee class already does that for 12 s after you
    hurt one) and stings when it reaches you.
  * Taking honey from a nest (glass bottle on a full nest) or breaking a nest angers every bee within
    16 blocks of the nest for 40 seconds.
  * A sting does 2 damage as before and now also poisons you for 10 seconds (the poison hurts but never kills).
  * Not yet: bees dying after they sting, calming them with a campfire, hurting one bee angering its friends.

Run from the project root, AFTER apply_bee_nest_honey.py:   python3 apply_bee_anger.py [--root DIR]
All-or-nothing. Backups: <file>.before_bee_anger.
"""
import argparse
import pathlib
import shutil
import sys

TAG = "BEE_ANGER"
EDITS = {}


def fail(message):
    raise SystemExit("apply_bee_anger.py: " + message + "\nNothing was changed.")


def edit(name, old, new, expected=1):
    def apply(text):
        found = text.count(old)
        if found != expected:
            fail(f"{name}: anchor expected {expected}x, found {found}x:\n{old}")
        return text.replace(old, new)
    EDITS.setdefault(name, []).append(apply)


edit("Bee.hpp",
     "    bool attackPlayer(Vec3 playerPosition);\n",
     "    bool attackPlayer(Vec3 playerPosition);\n"
     "    // BEE_ANGER: the bee chases and stings the player for `seconds` (never shortens an anger it already has)\n"
     "    void anger(float seconds);\n")
edit("Bee.cpp",
     "void Bee::update(World&, Vec3 playerPosition, float deltaTime) {\n",
     "// BEE_ANGER\n"
     "void Bee::anger(float seconds) {\n"
     "    if (dying || dead) return;\n"
     "    if (angryTimer <= 0.0f) pendingSounds.push_back(MobSound::BeeAngry);\n"
     "    angryTimer = std::max(angryTimer, seconds);\n"
     "}\n\n"
     "void Bee::update(World&, Vec3 playerPosition, float deltaTime) {\n")

edit("main.cpp",
     "int main() {\n",
     "// BEE_ANGER: every bee within `radius` blocks of `center` turns on the player for `seconds`.\n"
     "static void angerBeesAround(EntityManager& manager, Vec3 center, float radius, float seconds) {\n"
     "    for (const auto& entity : manager.entities()) {\n"
     "        if (entity->mobType() != MobType::Bee) continue;\n"
     "        const float dx = entity->position.x - center.x;\n"
     "        const float dy = entity->position.y - center.y;\n"
     "        const float dz = entity->position.z - center.z;\n"
     "        if (dx * dx + dy * dy + dz * dz > radius * radius) continue;\n"
     "        static_cast<Bee*>(entity.get())->anger(seconds);\n"
     "    }\n"
     "}\n\n"
     "int main() {\n")
edit("main.cpp",
     "                                  InteractionDistance, hasTarget ? &target : nullptr);\n"
     "            // TADPOLE_BUCKET: the Bucket of Tadpole was emptied: the tadpole swims out.\n",
     "                                  InteractionDistance, hasTarget ? &target : nullptr);\n"
     "            if (usedGlassBottle && hasTarget && redstone::isBeeNest(target.blockType)) {   // BEE_ANGER: honey taken\n"
     "                angerBeesAround(entityManager,\n"
     "                                {target.block.x + 0.5f, target.block.y + 0.5f, target.block.z + 0.5f},\n"
     "                                16.0f, 40.0f);\n"
     "            }\n"
     "            // TADPOLE_BUCKET: the Bucket of Tadpole was emptied: the tadpole swims out.\n")
edit("main.cpp",
     "                    if (furnaceTarget) {\n"
     "                        furnaces.release(target.block.x, target.block.y,\n"
     "                                         target.block.z, inventory);\n"
     "                    }\n",
     "                    if (redstone::isBeeNest(target.blockType)) {   // BEE_ANGER: the nest was broken\n"
     "                        angerBeesAround(entityManager,\n"
     "                                        {target.block.x + 0.5f, target.block.y + 0.5f, target.block.z + 0.5f},\n"
     "                                        16.0f, 40.0f);\n"
     "                    }\n"
     "                    if (furnaceTarget) {\n"
     "                        furnaces.release(target.block.x, target.block.y,\n"
     "                                         target.block.z, inventory);\n"
     "                    }\n")
edit("main.cpp",
     "            if (entity->mobType() == MobType::Bee\n"
     "                && static_cast<Bee*>(entity.get())->attackPlayer(player.position())) {\n"
     "                hurtPlayerFrom(entity->position, 2.0f);\n"
     "            }\n",
     "            if (entity->mobType() == MobType::Bee\n"
     "                && static_cast<Bee*>(entity.get())->attackPlayer(player.position())) {\n"
     "                hurtPlayerFrom(entity->position, 2.0f);\n"
     "                statusEffects.add(EffectType::Poison, 10.0f);   // BEE_ANGER: the sting poisons\n"
     "            }\n")


def find_file(root, name):
    direct = root / "src" / name
    if direct.is_file():
        return direct
    hits = [p for p in root.rglob(name) if p.is_file()
            and not any(part in ("tests", "tools", "build", "build_asan", "end", "nether", ".git")
                        for part in p.parts)]
    if len(hits) == 1:
        return hits[0]
    fail(f"could not find a unique {name} under {root} (found {len(hits)})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    root = pathlib.Path(parser.parse_args().root).resolve()
    if "BEE_NEST_HONEY" not in find_file(root, "main.cpp").read_text(encoding="utf-8"):
        fail("main.cpp has no BEE_NEST_HONEY: run apply_bee_nest_honey.py first")
    results = {}
    for name, functions in EDITS.items():
        path = find_file(root, name)
        text = path.read_text(encoding="utf-8")
        if TAG in text:
            print(f"{path}: already patched, skipping")
            continue
        for function in functions:
            text = function(text)
        results[path] = text
    for path, text in results.items():
        backup = path.with_name(path.name + ".before_bee_anger")
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"patched {path}")
    print("Done. Rebuild: take honey or break a nest and the bees around it come for you.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
